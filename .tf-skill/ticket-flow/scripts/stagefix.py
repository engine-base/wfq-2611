"""段の枝に入れるときのぶつかりと、段の CI の前に読む物（references/design.md「4 つの決め」）。stageq が使う。

  flow.py fixed <ID> --by <名前>        作った人：段の側の使い捨ての作業場所（fix の呼びに出る）で直した。コミットしない
  flow.py fixed <段> --by <名前>        段リーダー：段の枝と本線（統合の枝を使うなら統合の枝）のぶつかりを段の側で直した
  flow.py stage-read <段> [--by <名前> --report <報告>]   別の目：段の全部の CI の前に読む物（直した所）

- 葉は段の枝を取り込まない。ぶつかりは段の側で直す：機械が葉の版から使い捨ての作業場所を作り、段の枝の先頭を合わせ（持ち物だけ・
  記録した解き方を当てる）、残ったぶつかりを置く。あとから入ろうとした葉の作った人がそこで直し、fixed で解き方を記録して入れる
- 直した所は、段の全部の CI の前に別の目がまとめて 1 回読む（軸 A3）。ぶつかったファイルは控え（.ticket-flow/clashes.jsonl）に残す
"""
from __future__ import annotations

import collections
import json
import os
import pathlib
import re
import subprocess

from common import Ctx, FlowError, git, now, path_hits, record, remove_worktree
import pmcall

ME = pathlib.Path(__file__).with_name("flow.py")


def _cut_name(cut: str) -> str:
    return cut[2:] if cut.startswith("c/") else cut


# ── ぶつかりの控え（7） ──

def log_clash(c: Ctx, cut: str, tid: str, files: list[str], kind: str) -> None:
    """kind：fix（機械で解けず直しに回した）／auto（機械が合わせた）"""
    if not files:
        return
    p = c.state_path.parent / "clashes.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"at": now(), "cut": cut, "id": tid, "files": sorted(set(files)), "kind": kind}, ensure_ascii=False) + "\n")


def seconds(a: str | None, b: str | None) -> float:
    import datetime as dt  # noqa: PLC0415
    try:
        return round((dt.datetime.fromisoformat(b) - dt.datetime.fromisoformat(a)).total_seconds(), 1) if a and b else 0.0
    except ValueError:
        return 0.0


def log_entry(c: Ctx, cut: str, tid: str, timing: dict) -> None:
    """1 本ずつの入れた時間（.ticket-flow/entries.jsonl）：来た時・入れた時・機械の合わせの秒・ぶつかりを解くのを待った秒"""
    p = c.state_path.parent / "entries.jsonl"
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"at": now(), "cut": cut, "id": tid, **timing}, ensure_ascii=False) + "\n")


def entry_lines(c: Ctx) -> list[str]:
    """report：段ごとの入れた本数と、目標（設定 stage.entry_min・既定 2 分）を超えた本（機械の合わせ＋ぶつかりを解く待ち）"""
    p = c.state_path.parent / "entries.jsonl"
    rows = [json.loads(x) for x in (p.read_text(encoding="utf-8").splitlines() if p.is_file() else []) if x.strip()]
    if not rows:
        return []
    lim = float((c.cfg.get("stage") or {}).get("entry_min", 2)) * 60
    out = []
    for cut in sorted({r["cut"] for r in rows}):
        mine = [r for r in rows if r["cut"] == cut]
        over = [r for r in mine if r.get("took_s", 0) + r.get("fix_wait_s", 0) > lim]
        say = [f"{r['id']} 合わせ {r.get('took_s', 0):.0f} 秒・解く待ち {r.get('fix_wait_s', 0):.0f} 秒" for r in over[:8]]
        out.append(f"段 {_cut_name(cut)} の段の枝に入れた：{len(mine)} 本・{lim / 60:g} 分を超えた本 {len(over)}" + (f"（{', '.join(say)}）" if say else ""))
    return out


def hot(c: Ctx, top: int = 10) -> list[tuple[str, int]]:
    """ぶつかりの多いファイル（直しに回した・機械が合わせたの両方を数える）"""
    p = c.state_path.parent / "clashes.jsonl"
    n: collections.Counter = collections.Counter()
    for line in (p.read_text(encoding="utf-8").splitlines() if p.is_file() else []):
        try:
            n.update(json.loads(line).get("files") or [])
        except ValueError:
            continue
    return n.most_common(top)


def hot_lines(c: Ctx) -> list[str]:
    hs = hot(c)
    if not hs:
        return []
    return ["段の枝でぶつかりの多いファイル（上位・1 件 1 ファイル（葉ごとの小さなファイル＋作り手でまとめる）に直す候補）："] + \
        [f"  {n} 回 {f}" for f, n in hs]


def hot_notice(c: Ctx, tid: str, touch: list[str]) -> None:
    """切る段の知らせ（止めない）：このチケットが触るファイルが、ぶつかりの多いファイルに当たる"""
    import flow  # noqa: PLC0415
    mn = int((c.cfg.get("stage") or {}).get("hot_min", 3))
    hits = [f"{f}（{n} 回）" for f, n in hot(c, 50) if n >= mn and any(path_hits(f, t) or path_hits(t, f) for t in touch)]
    if hits:
        print(f"注意 — {tid} は、段の枝でぶつかりの多いファイルを触る：{', '.join(hits[:8])}。みんなが足す一覧なら、"
              "1 件 1 ファイル（葉ごとの小さなファイル＋作り手でまとめる）に分けて切る候補（止めない）")


# ── 段の側で解く（1・4） ──

def own_files(c: Ctx, x: dict) -> set[str]:
    """葉が自分で変えたファイル（本線との分かれ目から。機械で解く物・設計図・overlap_ok は除く）"""
    from starting import overlap_ignore  # noqa: PLC0415
    import flow  # noqa: PLC0415
    br = x.get("branch")
    if not br:
        return set()
    base = git(c.root, "merge-base", c.mainline, br, check=False)
    if not base:
        return set()
    ign = overlap_ignore(c)
    return {f for f in git(c.root, "diff", "--name-only", base, br, check=False).splitlines()
            if f.strip() and not any(path_hits(f, g) for g in ign)}


def fix_ready(c: Ctx, y: dict) -> bool:
    """段リーダーが解いて記録した（葉の枝はそのまま）。次の回に記録が当たる（いちばん先に入れる）"""
    fx = y.get("fixing") or {}
    return bool(fx.get("done")) and fx.get("leaf") == git(c.root, "rev-parse", y["branch"], check=False)


def drop_desk(c: Ctx, rec: dict | None) -> None:
    """段の側の使い捨ての作業場所を消す（記録 fixing・stage_fix の desk）"""
    if rec and rec.get("desk"):
        remove_worktree(c.root, rec["desk"], force=True)


def make_desk(c: Ctx, tid: str, branch: str, onto: str, tag: str, keep: bool = False, theirs: str | None = None) -> tuple[str, str, list[str]]:
    """段の側の使い捨ての作業場所 .ticket-flow/wt/<tag>-<ID> を作る（葉の枝は動かさない）。葉なら段の枝の先頭 onto から作って葉の squash を
    合わせ、段の枝なら段の枝の版から作って onto を合わせる。記録した解き方と機械で解ける物は解いて置く。(作業場所, 葉か段の枝の版, 解く物)"""
    import merge as merge_mod  # noqa: PLC0415
    leaf = git(c.root, "rev-parse", branch)
    is_leaf = tid in (c.load().get("tickets") or {})
    desk = c.root / ".ticket-flow" / "wt" / f"{tag}-{tid}"
    remove_worktree(c.root, desk, force=True)
    git(c.root, "worktree", "add", "-q", "--detach", str(desk), onto if is_leaf else leaf)
    bad = merge_mod.prepare(c, tid, desk, theirs or merge_mod.leaf_version(c, tid, branch, onto), leaf=True) if is_leaf else merge_mod.prepare(c, tid, desk, onto)
    if not bad and not keep:
        remove_worktree(c.root, desk, force=True)
    return str(desk), leaf, bad


def desk_tree(desk: str) -> str:
    """作業場所の今の木（索引は触らない：ぶつかりの形の索引を残す）"""
    import tempfile  # noqa: PLC0415
    with tempfile.TemporaryDirectory() as d:
        env = {**os.environ, "GIT_INDEX_FILE": str(pathlib.Path(d) / "index")}
        run = lambda *a: subprocess.run(["git", "-C", desk, *a], env=env, capture_output=True, text=True, check=True).stdout.strip()  # noqa: E731
        run("read-tree", "HEAD")
        run("add", "-A")
        return run("write-tree")


def _how_to_fix(c: Ctx, tid: str, desk: str, files: list[str], then: str) -> str:
    return (f"段の側の作業場所 {desk} で、ぶつかった所（{', '.join(files[:8]) or '—'}）を解く（-X は使わない・試験は変えない・"
            f"コミットしない・葉の枝は変わらない）→ python3 {ME} fixed {tid} --by <名前>（{then}）")


def start_fix(c: Ctx, tid: str, cut: str, err: Exception) -> str:
    """ぶつかった葉を merge の段のまま「直す」にする（決め 2）。段の側の使い捨ての作業場所を作り、あとから入ろうとしたこの葉の作った人
    （居なければ同じ段の作る人）に直させる（PM を呼ぶ）。葉の枝は変えない。待つ訳を返す"""
    import merge as merge_mod  # noqa: PLC0415
    import stageq  # noqa: PLC0415
    ib = stageq.branch_of(cut)
    onto = git(c.root, "rev-parse", ib)
    y = c.load()["tickets"][tid]
    theirs = merge_mod.leaf_version(c, tid, y["branch"], onto)   # 前に直していれば、その直した木の上で今の先頭と合わせる
    drop_desk(c, y.get("fixing"))
    desk, leaf, bad = make_desk(c, tid, y["branch"], onto, "f", keep=True, theirs=theirs)
    files = sorted({*(getattr(err, "files", []) or []), *bad})
    who = y.get("taken_by") or "同じ段の作る人"
    with c.locked() as s2:
        s2["tickets"][tid]["fixing"] = {"cut": cut, "at": now(), "why": str(err)[:1500], "files": files, "by": who,
                                        "desk": desk, "leaf": leaf, "onto": onto, "theirs": theirs, "prepared": desk_tree(desk)}
    log_clash(c, cut, tid, files, "fix")
    say = (f"{tid} を段の枝 {ib} に入れるとぶつかった：{err}。この葉の作った人 {who}（居なければ段 {_cut_name(cut)} の作る人）が、"
           + _how_to_fix(c, tid, desk, files, "解き方を記録し、段の枝に入れる"))
    pmcall.raise_call(c, "fix", tid, ",".join(files) + str(err)[:200], say)
    return say


def _touched(c: Ctx, desk: str, leaf: str, onto: str, prepared: str | None = None) -> list[str]:
    """段リーダーが作業場所で変えたファイル（機械が置いた木 prepared との差。機械が解いた所は段リーダーの手に数えない：
    数えると、機械が合わせた試験のファイルを「試験を変えて解いた」と止めた・K-694。記録の無い前の形は git の 3 方向の木との差）"""
    auto = prepared or subprocess.run(["git", "-C", str(c.root), "merge-tree", "--write-tree", leaf, onto],
                                      capture_output=True, text=True).stdout.split("\n", 1)[0].strip()
    git(desk, "add", "-A")
    now_tree = git(desk, "write-tree")
    return [f for f in git(c.root, "diff", "--name-only", auto, now_tree).splitlines() if f.strip()]


def check_desk(c: Ctx, desk: str, head: str, files: list[str], leaf: str, onto: str, prepared: str | None, also=()) -> list[str]:
    """段の側の作業場所で直した物を確かめる（葉・段どちらも）：コミットしていない・ぶつかりの印が無い・変えたのはぶつかったファイルだけ。
    変えたファイルを返す"""
    if git(desk, "rev-parse", "HEAD") != head:
        raise FlowError(f"作業場所 {desk} でコミットしない（fixed が解き方を記録してからコミットを作る）")
    if git(desk, "config", "--get", "rerere.enabled", check=False).strip() == "true":   # R-063：前の解き方を黙って当てない
        raise FlowError("git rerere が入っている（rerere.enabled）。ぶつかりは毎回読んで解く：git config --unset rerere.enabled（--global も）してから直し直す")
    marked = [f for f in files if (pathlib.Path(desk) / f).is_file() and re.search(rb"^(<{7}|>{7})( |$)", (pathlib.Path(desk) / f).read_bytes(), re.M)]
    if marked:
        raise FlowError(f"ぶつかりの印（<<<<<<< / >>>>>>>）が残っている：{', '.join(marked[:8])}")
    touched = _touched(c, desk, leaf, onto, prepared)
    out = [f for f in touched if f not in {*files, *also}]
    if out:
        raise FlowError(f"ぶつかった所の外を変えた：{', '.join(out[:8])}。直すのはぶつかったファイルだけ")
    return touched


def cmd_fixed(c: Ctx, a) -> None:
    """作った人が段の側の作業場所で直した：葉の枝が動いていない・コミットしていない・ぶつかりの印が無い・変えたのはぶつかったファイル
    だけ、を確かめ、解き方を記録し、段の枝の先頭がぶつかった時のままならその木を段の枝に入れる（変わっていれば次の回に
    記録が当たる）。直した所は段の全部の CI の前に別の目が読む。段の枝と本線のぶつかり（段の名を渡す）は fixed_stage"""
    import merge as merge_mod  # noqa: PLC0415
    import stageq  # noqa: PLC0415
    by = (a.by or "").strip()
    if not by:
        raise FlowError("fixed には --by <直した人の名前> が要る（直した所を読む別の目と分けるため）")
    st = c.load()
    x = st["tickets"].get(a.id) or {}
    cut = a.id if a.id.startswith("c/") else f"c/{a.id}"
    if not x and ((st.get("stage_fix") or {}).get(cut) or {}).get("desk") and not st["stage_fix"][cut].get("done"):
        return fixed_stage(c, cut, by)
    rec = x.get("fixing") if x.get("stage") == "merge" else None
    if not rec:
        raise FlowError(f"{a.id} は段の側で直すのを待っていない（fixing の記録が無い）")
    desk, leaf, onto, cut = rec["desk"], rec["leaf"], rec["onto"], rec["cut"]
    if git(c.root, "rev-parse", x["branch"]) != leaf:
        raise FlowError(f"{a.id} の葉の枝が、作業場所を作った後に動いた（{leaf[:8]} → 今）。次の merge.py --queue が作り直す")
    touched = check_desk(c, desk, onto, rec["files"], leaf, onto, rec.get("prepared"))
    sq = rec.get("theirs") or merge_mod.squash(c, a.id, x["branch"], onto)   # 直した形を、ぶつかりの組ごとに残す（組がそっくり同じときだけ次の回に当たる）
    merge_mod.remember(c, pathlib.Path(desk), {f: merge_mod.choice_key(pathlib.Path(desk), f"{sq}^", sq, f) for f in rec["files"]})
    mine = sorted(set(touched) | set(rec["files"]))
    with c.locked() as s2:
        s2.setdefault("resolved", {})[a.id] = {"by": by, "files": mine, "at": now()}
    for f in merge_mod.pending_removes(c, a.id, leaf, onto):   # 葉が消すと決めた物は、直した木でも消す（入れる道と同じ 1 つの決まり・作業場所を前のスキルで作っても）
        (pathlib.Path(desk) / f).unlink(missing_ok=True)
    git(desk, "add", "-A")
    sha = merge_mod.commit_one(c, pathlib.Path(desk), onto, f"{a.id} merge: 葉の持ち物を段の枝に入れる（ぶつかりを {by} が直した）")
    with c.locked() as s2:                           # 段の枝が先に進んでいたら、次の回にこの直した木を今の先頭と 3 方向で合わせる（leaf_version）
        s2["tickets"][a.id]["fixing"]["done"] = {"by": by, "at": now(), "sha": sha}
    if not stageq.put_in(c, cut, a.id, sha, leaf, [], mine, onto):
        print(f"{a.id}：直した（{by}）。段の枝が先に進んでいたので、次の merge.py --queue が直した木を今の先頭と合わせて入れる")
        return
    print(f"{a.id}：段の側で直した木を段の枝 {stageq.branch_of(cut)} に入れた（{by}・解き方を記録した）。"
          "直した所は段の全部の CI の前に別の目がまとめて読む（flow.py stage-read）")


# ── 段の枝と本線のぶつかり（統合の枝を使わないとき：段の締めで本線を取り込む） ──

def stage_ahead(c: Ctx, cut: str, onto: str) -> str | None:
    """段 cut の段の枝を onto（本線）の上で、段の側の使い捨ての作業場所 .ticket-flow/wt/s-<段>
    に合わせる（記録した解き方と機械の規則で解ける物は解く）。解けない所が残れば段リーダーに知らせ、fixed <段> で解き方を記録
    させる（コミットは本線に入れない・葉の枝も段の枝も変えない）。次の回は記録が当たって入るだけになる。待つ訳か None"""
    import mergeq  # noqa: PLC0415
    import stageq  # noqa: PLC0415
    ib = stageq.branch_of(cut)
    if not stageq.exists(c, ib):
        return None
    lk = mergeq.stage_lock(c, f"desk-{_cut_name(cut)}")   # 同じ段の側の作業場所を 2 つの回が同時に作らない（段4・段7 が段8 の作業場所でぶつかった）
    if lk is None:
        return f"段 {_cut_name(cut)} の段の側の作業場所を、ほかの回が作っている。次の回に見る"
    try:
        return _stage_ahead(c, cut, onto, ib)
    finally:
        lk.close()


def _stage_ahead(c: Ctx, cut: str, onto: str, ib: str) -> str | None:
    import stageq  # noqa: PLC0415
    head = git(c.root, "rev-parse", ib)
    st = c.load()
    rec = (st.get("stage_fix") or {}).get(cut)
    if rec and rec.get("head") == head and not rec.get("done"):
        return f"段リーダーが段 {_cut_name(cut)} と本線のぶつかりを作業場所 {rec['desk']} で解いている（{', '.join(rec['files'][:6])}）。解いたら python3 {ME} fixed {_cut_name(cut)} --by <名前>"
    if rec and rec.get("head") == head and rec.get("onto") == onto:
        return None
    if not stageq.conflicted(c, head, onto):
        return None
    name = _cut_name(cut)
    desk, _leaf, bad = make_desk(c, f"stage-{name}", ib, onto, "s", keep=True)
    if not bad:
        drop_desk(c, {"desk": desk})
        return None
    with c.locked() as s2:
        old = (s2.get("stage_fix") or {}).get(cut)
        if old and old.get("desk") != desk:
            drop_desk(c, old)
        s2.setdefault("stage_fix", {})[cut] = {"desk": desk, "head": head, "onto": onto, "files": bad, "at": now(), "prepared": desk_tree(desk)}
    log_clash(c, cut, f"段 {name}", bad, "fix")
    say = (f"段 {name} の段の枝を、本線の上で合わせるとぶつかる。段リーダー（段 {name}）が、"
           + _how_to_fix(c, name, desk, bad, "解き方を記録するだけ・次の回に機械が当てる"))
    pmcall.raise_call(c, "fix", cut, ",".join(bad), say, to=name)
    return say


def fixed_stage(c: Ctx, cut: str, by: str) -> None:
    """段リーダーが段の側（s-<段>）で、段の枝と本線のぶつかりを解いた（統合の枝のぶつかりは integq.fixed）：確かめて解き方を記録し、解いた木を読む物に足す"""
    import merge as merge_mod  # noqa: PLC0415
    import stageq  # noqa: PLC0415
    rec = (c.load().get("stage_fix") or {})[cut]
    if rec.get("kind") == "integration":            # 統合の枝に入れるときのぶつかり（integq）
        import integq  # noqa: PLC0415
        return integq.fixed(c, cut, by)
    desk, head, onto = rec["desk"], rec["head"], rec["onto"]
    touched = check_desk(c, desk, head, rec["files"], head, onto, rec.get("prepared"), stageq.conflicted(c, head, onto))
    base = git(c.root, "merge-base", head, onto)    # 解いた形を組（元・段の枝・相手の版）ごとに残す。次の回に同じ組にだけ当たる
    merge_mod.remember(c, pathlib.Path(desk), {f: merge_mod.choice_key(pathlib.Path(desk), base, onto, f) for f in sorted(set(touched) | set(rec["files"]))})
    st = c.load()
    first = sorted(t for t, y in st["tickets"].items() if y.get("staged") and stageq.stage_of(t, y) == cut)[:1] or [_cut_name(cut)]
    git(desk, "add", "-A")
    subprocess.run(["git", "-C", desk, "commit", "-qm", f"{first[0]} merge: 段 {_cut_name(cut)} と {onto[:8]} のぶつかりを段リーダー {by} が解く（読む物）"],
                   capture_output=True, env={**os.environ, "TICKET_FLOW_MERGE": "1"}, check=True)
    sha = git(desk, "rev-parse", "HEAD")
    git(c.root, "update-ref", f"refs/ticket-flow/stagefix/{_cut_name(cut)}", sha)   # 読む人が開けるよう残す（本線にも段の枝にも入れない）
    with c.locked() as s2:
        s2["stage_fix"][cut]["done"] = {"by": by, "at": now()}
        add_read(s2, cut, {"kind": "fix", "id": first[0], "by": by, "files": sorted(set(touched) | set(rec["files"])), "to": sha})
    drop_desk(c, rec)
    print(f"段 {_cut_name(cut)}：本線とのぶつかりの解き方を記録した（{by}）。次の回に機械が当てる")


# ── 直した所・自動で合わせた所を、段の CI の前にまとめて読む（6） ──

def add_read(st: dict, cut: str, item: dict) -> None:
    """状態の鍵の中で：読む物を 1 つ足す"""
    r = st.setdefault("stage_reads", {}).setdefault(cut, {"items": [], "read": 0, "reports": []})
    r["items"].append({**item, "at": now()})


def unread(st: dict, cut: str) -> list[dict]:
    r = (st.get("stage_reads") or {}).get(cut) or {}
    return (r.get("items") or [])[r.get("read", 0):]


def how_to_read(it: dict) -> str:
    who = f"{it['by']} が直した" if it["kind"] == "fix" else "機械が自動で合わせた"
    files = it.get("files") or []
    return f"{it['id']}（{who}：{', '.join(files[:8]) or '—'}）：git show --remerge-diff {it['to'][:12]}" + (f" -- {' '.join(files[:8])}" if files else "")


def read_wait(c: Ctx, cut: str, st: dict) -> str | None:
    """段の全部の CI の前：読んでいない物があれば待つ訳（別の目を起こすよう PM を呼ぶ）"""
    left = unread(st, cut)
    if not left:
        return None
    name = _cut_name(cut)
    say = (f"段 {name} の全部の CI の前に、直した所・自動で合わせた所 {len(left)} 件を別の目がまとめて読む（直した人は読まない）："
           + " ／ ".join(how_to_read(i) for i in left[:12])
           + f"。読んだら python3 {ME} stage-read {name} --by <名前> --report <報告>（1 行目 判定: 合格／差し戻し。差し戻しは ## 指摘 に「- <ID>: …」）")
    pmcall.raise_call(c, "stageread", cut, str(len(left)) + left[-1]["at"], say)
    return say


_ID_LINE = re.compile(r"^\s*[-・]\s*([A-Za-z][\w-]*-\d+)\b")


def cmd_stage_read(c: Ctx, a) -> None:
    import flow  # noqa: PLC0415
    cut = a.stage if a.stage.startswith("c/") else f"c/{a.stage}"
    st = c.load()
    left = unread(st, cut)
    if not a.report:
        print(f"段 {_cut_name(cut)} の読む物：{len(left)} 件" + "".join(f"\n  {how_to_read(i)}" for i in left))
        return
    if not left:
        raise FlowError(f"段 {_cut_name(cut)} に読んでいない物は無い")
    by = (a.by or "").strip()
    fixers = {i.get("by") for i in left if i["kind"] == "fix"}
    if not by or by in fixers:
        raise FlowError(f"stage-read の --by は直した人（{', '.join(sorted(f for f in fixers if f)) or '—'}）でない別の目の名前にする（軸 A3）")
    owners = {((st.get("tickets") or {}).get(i["id"]) or {}).get("review_by") for i in left if i["kind"] == "fix"} - {None, ""}
    if owners and by not in owners:                   # 段の側で解いた直しは、その葉のいつものレビューの人が読む（別の役を置かない・2026-12-05 代表・R-249）
        raise FlowError(f"段の側で解いた直しは、その葉のレビューの人（{', '.join(sorted(owners))}）が読む（stage-read --by にその名前）")
    rep = pathlib.Path(a.report).resolve()
    v = flow.verdict(rep)
    import stageq  # noqa: PLC0415
    back = []
    of_stage = {t: i["stage"] for i in left if i.get("stage") for t in [i["id"], *stageq.staged_leaves(st, i["stage"])]}   # 統合の枝の直しは段の葉のどれでも
    if v != "合格":
        ids = {i["id"] for i in left} | set(of_stage)
        in_findings = False
        for line in rep.read_text(encoding="utf-8").splitlines():
            h = re.match(r"^#+\s*(.*?)\s*$", line)
            if h:
                in_findings = h.group(1) == "指摘"
                continue
            m = _ID_LINE.match(line) if in_findings else None
            if m and m.group(1) in ids:
                back.append((m.group(1), line.strip()))
        if not back:
            raise FlowError("差し戻しの報告の「## 指摘」に、読む物の葉の番号で始まる行（- <ID>: …）が無い")
    with c.locked() as s2:
        r = s2["stage_reads"][cut]
        r["read"] = len(r["items"])
        r["reports"].append({"by": by, "path": str(rep), "verdict": v, "at": now()})
        for tid, line in back:
            if tid in of_stage:                       # 統合の枝に入れたときの直し：その段を元から入れ直す（前の直し方は当てない・integq）
                import integq  # noqa: PLC0415
                integq.redo(s2, c, of_stage[tid], f"{by} が直した所を差し戻した：{line[:300]}")
                continue
            y = s2["tickets"][tid]
            if y.get("stage") == "merge":
                record(y, "merge", "build", by, f"段の CI の前に読んだ直した所の指摘：{line[:400]}")
                if y.get("staged"):                   # 入れ直すときは本線との分かれ目を元に合わせ直す（前に入れた版を元にすると、直しで落ちた葉の変更が戻らない）
                    y["staged"]["redo"] = True
    print(f"段 {_cut_name(cut)}：直した所・自動で合わせた所 {len(left)} 件を読んだ（{v}・{by}）"
          + (f"。差し戻した：{', '.join(t for t, _ in back)}" if back else "。段の全部の CI に進める"))
