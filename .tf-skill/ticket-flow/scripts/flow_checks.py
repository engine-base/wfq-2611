"""ticket-flow の段の進め方：強制の検査（試験の凍結・changes: の外・自分のコミット。F1・重さは関門の一覧 gate.py）（flow.py の一部）

flow.py から分けた（1 ファイル 800 行まで・台帳 R-208・2026-12-03）。振る舞いは変えていない。flow.py がここの名前を全部持ち直すので、
外からは今までどおり flow.<名前> で使える。
"""
from __future__ import annotations

import datetime as dt
import os
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import Ctx, FlowError, git, path_hits, tree_of  # noqa: E402
import old_stack  # noqa: E402


def _t(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s)


def worktree(x: dict) -> pathlib.Path:
    wt = pathlib.Path(x["worktree"])
    if not wt.is_dir():
        raise FlowError(f"作業場所 {wt} が無い")
    return wt


def dirty(wt: pathlib.Path) -> list[str]:
    out = git(wt, "status", "--porcelain", "--untracked-files=no")
    return [l[3:] for l in out.splitlines() if l.strip()]


def run_notices(c: Ctx, tid: str, wt: pathlib.Path, when: str) -> None:
    """知らせる検査（止めない）。同じ木の結果は使い回す（A4）"""
    cmds = c.cfg["notices"].get(when) or []
    if not cmds:
        return
    tree = tree_of(wt)
    out = c.out_dir(tid) / f"notices-{when}-{tree[:12]}.txt"
    if out.exists():
        print(f"知らせる検査（{when}）：同じ版の結果を使う → {out}")
        return
    changed = git(wt, "diff", "--name-only", "--diff-filter=d", old_stack.diff_from(c, (c.load().get("tickets") or {}).get(tid))).splitlines()
    import shlex  # noqa: PLC0415
    lines = []
    for cmd in cmds:
        if "{changed}" in cmd:
            if not changed:
                continue
            cmd = cmd.replace("{changed}", " ".join(shlex.quote(f) for f in changed))
        r = subprocess.run(cmd, shell=True, cwd=wt, capture_output=True, text=True, encoding="utf-8", errors="replace")
        mark = "OK" if r.returncode == 0 else "赤"
        lines.append(f"## {mark} {cmd}\n{(r.stdout + r.stderr)[-3000:]}\n")
        print(f"知らせる検査（{when}）{mark}：{cmd}")
    out.write_text("".join(lines), encoding="utf-8")
    print(f"  結果 → {out}（止めない。別の目が読む）")


# ── 強制の検査 ──

def leaf_cmds(c: Ctx, tid: str, wt: pathlib.Path, rid: str) -> None:
    """作る人の環境（2026-12-04 代表・R-231・R-232）：設定 start.prepare（葉の作業場所に依存を置く命令）と build.self_checks（型と整形の命令の並び）を
    葉の作業場所で流し、赤なら止める（置けない・通らないまま進めない）。設定が無く答えつきで外してもいなければ止める（decided.py）"""
    import decided  # noqa: PLC0415
    if not decided.need(c, rid):
        return
    v = decided.value(c.cfg, decided.DECIDED[rid][0])
    for cmd in [v] if isinstance(v, str) else list(v):
        r = subprocess.run(str(cmd), shell=True, cwd=wt, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            tail = "\n  ".join((r.stdout + r.stderr).strip().splitlines()[-12:])
            raise FlowError(f"{tid}：{decided.DECIDED[rid][0]} の命令が赤（{cmd}・{rid}）。直してから同じ命令を流す：\n  {tail}")


def need_clean(tid: str, wt: pathlib.Path) -> None:
    """関門（gate.py）は葉のコミットを見る：コミットしていない変更があれば止める"""
    if dirty(wt):
        raise FlowError(f"{tid}：コミットしていない変更がある：{', '.join(dirty(wt))[:200]}")


def net_changed(c: Ctx, wt: pathlib.Path, files, head: str = "HEAD", fork: str | None = None) -> set[str]:
    """files のうち、葉が分かれ目（本線との merge-base）から実際に変えた物（分かれ目の版と葉の版が違う物）だけ。決め 4 の「変更」は
    これ 1 つで数える（squash・試験の凍結・changes: の外）。分かれ目の版に戻した物は、触ったコミットがあっても変えていない：
    持ち物の一覧にあっても段の枝に入れず、凍結にも changes: の外にも数えない（段の枝の新しい設計図を古い版に戻した・2026-11-29 K-642）"""
    fork = fork or git(wt, "merge-base", c.mainline, head)
    diff = set(git(wt, "diff", "--name-only", "--no-renames", fork, head).splitlines())
    return {f for f in files if f in diff}


def held_tests(c: Ctx, wt: pathlib.Path, tid: str) -> set[str]:
    """葉の持ち物の試験（tests:・carry: の試験の形のファイル）。これだけは分かれ目でなく精査を通った版と比べる：分かれ目の版に戻しても
    変更に数える（数えないと、精査を通った前からの試験の直しが凍結にも段の枝にも引っかからずに黙って落ちる・A1）"""
    import cutcheck  # noqa: PLC0415
    p = c.ticket_path(tid, wt)
    md = p.read_text(encoding="utf-8") if p.is_file() else ""
    return {f for f in [*(c.ticket(tid, wt).get("tests") or []), *cutcheck.carry_of(c, md)] if c.frozen_test(f)} if md else set()


def cut_reviewed(c: Ctx, st: dict, cut: str | None, f: str) -> str | None:
    """切る段の枝 cut の今の f の版（blob）が、どれかの葉の精査の記録（cut_reviews）に在ればその版。無ければ（切る段で直している途中・
    切る段が無い）None。持ち物の試験が段の枝に入る版はこれ：2 つの葉が同じ試験を運んでも同じ版が入り、古い版で戻さない（2026-11-29 K-642・K-1314）"""
    b = git(c.root, "rev-parse", "-q", "--verify", f"{cut}:{f}", check=False) if cut else ""
    return b if b and any((r.get("blobs") or {}).get(f) == b for r in (st.get("cut_reviews") or {}).values()) else None


def stale_held(c: Ctx, st: dict, tid: str, f: str, have: str) -> bool:
    """持ち物の試験 f の葉の版 have が、切る段から持ってきた版のまま（書く段で書き直していない）で、切る段の今の精査済みの版がそれより新しい"""
    x = (st.get("tickets") or {}).get(tid) or {}
    rv = cut_reviewed(c, st, x.get("cut"), f)
    return bool(rv) and have != rv and have == (x.get("cut_blobs") or {}).get(f)


def test_changes(c: Ctx, wt: pathlib.Path, tid: str, files) -> set[str]:
    """変えた試験の候補：持ち物の試験は触ったら全部（比べるのは呼ぶ側が精査を通った版と）、ほかは分かれ目から実際に変えた物だけ"""
    held, files = held_tests(c, wt, tid), {f for f in files if f.strip()}
    return net_changed(c, wt, files - held) | (files & held)


def changed_tests(c: Ctx, wt: pathlib.Path, since: str, tid: str) -> list[str]:
    """since の後に、この枝の自分のコミットが変えた試験のファイル（登録先・生成物・本線の取り込みは数えない）"""
    out = git(wt, "log", "--first-parent", "--no-merges", "--name-only", "--format=", f"{since}..HEAD")
    gen = c.cfg.get("changes_ignore") or []
    return sorted(f for f in test_changes(c, wt, tid, out.splitlines()) if c.frozen_test(f) and not any(path_hits(f, g) for g in gen)
                  and git(wt, "rev-parse", "-q", "--verify", f"HEAD:{f}", check=False) != git(wt, "rev-parse", "-q", "--verify", f"{since}:{f}", check=False))


def own_commits(c: Ctx, wt: pathlib.Path, x: dict | None = None) -> list[tuple[str, str, str]]:
    """この枝の自分のコミット（本線・段の枝の取り込みを除く）：(sha, 書いた時刻, 件名)"""
    out = git(wt, "log", "--first-parent", "--no-merges", "--format=%H%x09%aI%x09%s", f"{c.mainline}..HEAD", *old_stack.excl(x))
    return [tuple(l.split("\t", 2)) for l in out.splitlines() if l.strip()]


def own_changes(wt: pathlib.Path, rng: str, excl: list[str] | tuple = (), merges: bool = False) -> set[str]:
    """枝の自分の線（first-parent）のコミットが、それぞれ自分で変えたファイル。ふつうのコミットは親との差、合わせのコミットは機械の
    3 方向の合わせとの差（--remerge-diff：解いた所と、合わせの中で書き換えた所）。取り込んだほかの枝が運んだ物は数えない。
    コミットの種類で落とさない唯一の所（合わせのコミットの中の書き換えが持ち物に数えられず、段の枝に入らなかった・2026-12-02 K-1366）"""
    out = git(wt, "log", "--first-parent", "--no-renames", "--diff-merges=remerge", "--format=", "--name-only",
              *(["--merges"] if merges else []), rng, *excl)
    return {f for f in out.splitlines() if f.strip()}


def merge_files(c: Ctx, wt: pathlib.Path, rng: str, excl: list[str] | tuple = ()) -> list[str]:
    """この枝の自分の合わせのコミット（段の枝の今の中身と合わせて解いた・first-parent の merge）が、機械の 3 方向の合わせから
    変えたファイル（own_changes の合わせの分）。機械で解ける物（changes_ignore の生成物・catch_up.union の台帳）は数えない。
    --no-merges で見落とさないための所（changes・試験の凍結・レビューの関門が使う）"""
    import shared  # noqa: PLC0415
    ign = [*(c.cfg.get("changes_ignore") or []), *((c.cfg.get("catch_up") or {}).get("union") or []), *shared.globs(c)]   # 設計図は machine が合わせる
    return sorted(f for f in own_changes(wt, rng, excl, merges=True) if not any(path_hits(f, g) for g in ign))


def check_origin(c: Ctx, tid: str, wt: pathlib.Path, x: dict) -> None:
    """自分のコミットは、このチケットを始めた後に、この枝で書いたものだけ（他の枝から写したコミットは本線と合わない）"""
    started = x["history"][0]["at"]
    probs = []
    for sha, at, subj in own_commits(c, wt, x):
        if not subj.startswith(f"{tid} "):
            probs.append(f"{sha[:8]} の件名が「{tid} 」で始まらない：{subj[:60]}")
        if _t(at) < _t(started):
            probs.append(f"{sha[:8]} は始める前（{at}）に書かれたコミット（他の枝から写したもの）：{subj[:60]}")
    if probs:
        raise FlowError(f"{tid} の枝に、このチケットとして書いていないコミットがある。古い枝から写さず、本線から作り直す：\n  "
                        + "\n  ".join(probs))


def merged_in(c: Ctx, wt: pathlib.Path, x: dict | None, files: list[str]) -> set[str]:
    """files のうち、今の版が、この枝の自分の合わせのコミット（first-parent の merge）が取り込んだ側（2 つ目からの親）の版と同じ物
    ＝ほかの葉・段の枝が運んだ版のまま（この葉が足した物でない）"""
    if not files:
        return set()
    blob = lambda ref, f: git(wt, "rev-parse", "-q", "--verify", f"{ref}:{f}", check=False)  # noqa: E731
    merges = git(wt, "log", "--first-parent", "--merges", "--format=%P", f"{c.mainline}..HEAD", *old_stack.excl(x)).splitlines()
    theirs = [p for ln in merges for p in ln.split()[1:]]
    return {f for f in files if any(blob(p, f) == blob("HEAD", f) for p in theirs)}


def placed_commits(x: dict | None) -> set[str]:
    """机を置いたコミット（place_all・retake_own）"""
    x = x or {}
    return {*(((x.get("placed") or {}).get("commits")) or []), *([x["cut_take_sha"]] if x.get("cut_take_sha") else [])}


def added_changes(x: dict | None) -> list[str]:
    """作る段で changes-add が足した物"""
    return [f for e in (x or {}).get("changes_added") or [] for f in e["files"]]


def cut_held_changed(c: Ctx, tid: str, wt: pathlib.Path, x: dict) -> list[str]:
    """切る段の持ち物（チケットの md。試験は下の凍結が見る・flow_take.cut_held）の正本は切る段の精査済みの版だけ
    （2026-12-04 代表「古いなんとかが何度も出る」・R-241）。葉の枝の版が、持ち込んだ版にも今の精査済みの版にも無い物（葉で変えた）"""
    st = c.load()
    cr = (st.get("cut_reviews") or {}).get(tid) or {}
    if not (x.get("cut") and cr.get("blobs")):
        return []
    import flow_take  # noqa: PLC0415
    taken = x.get("cut_blobs") or {}
    out = []
    for f in flow_take.cut_held(c, tid, cr["blobs"]):
        if c.is_test(f):                              # 試験は下の凍結が見る
            continue
        have = git(wt, "rev-parse", "-q", "--verify", f"HEAD:{f}", check=False)
        if have and have not in (taken.get(f), cr["blobs"].get(f)):
            out.append(f)
    return out


def check_frozen(c: Ctx, tid: str, wt: pathlib.Path, x: dict, cut_now: bool = True) -> None:
    """F2（A1）を作る段の間も：作る段に入った後に試験を変えた・足したら止める（取り込みと同じ merge.own_test_changes）。
    切る段の持ち物（チケットの md）を葉で変えたら止める（正本は切る段だけ・R-241・carry: の作りのファイルは止めない）"""
    import merge as merge_mod  # noqa: PLC0415
    held = cut_held_changed(c, tid, wt, x)
    if held:
        raise FlowError(f"切る段の持ち物を葉の枝で変えた：{', '.join(held[:8])}。正本は切る段の枝だけ：切る段で直して cut-review を通し、"
                        f"葉は持ち込む（実装済みにするとき cut_sync が持ち込む）。葉の変えは戻す（git checkout {x.get('cut')} -- <ファイル>）")
    changed = merge_mod.own_test_changes(c, wt, x["tests_sha"], tid, cut_now=cut_now) if x.get("tests_sha") else []
    if changed:
        cut = x.get("cut")
        raise FlowError(f"作る段に入った後に試験のファイルを変えた・足した、か持ち物の試験が切る段の精査済みの版と違う：{', '.join(changed[:8])}。"
                        "試験が誤り・足りないなら書く段に戻して（advance write --note）精査を 1 回通す"
                        + (f"。切る段の版が新しいだけなら、git checkout {cut} -- <ファイル> で持ち込み直してコミットする" if cut else ""))


def check_changes(c: Ctx, tid: str, wt: pathlib.Path, t: dict, x: dict | None = None) -> None:
    """変えたファイルは、チケットの changes: と作る段で足した物（changes-add）の中だけ（試験・登録先 test_registries・changes_ignore を除く）。
    外を触ったなら changes-add で足す（書く段に戻さない・レビューが一覧を見る）"""
    ign = [*(c.cfg.get("changes_ignore") or []), c.cfg["tickets"]["dir"] + "/**", ".ticket-flow*/**"]   # チケット自身と流れの記録は数えない
    files = set()
    x = x if x is not None else (c.load().get("tickets") or {}).get(tid) or {}
    allowed = [*(t["changes"] or []), *added_changes(x)]
    placed = placed_commits(x)   # 机を置いたコミット（切る段から持ち込んだ・精査を通った物と段の設計図）は数えない
    for sha, _at, _s in own_commits(c, wt, x):
        if sha in placed:
            continue
        files.update(f for f in git(wt, "show", "--name-only", "--format=", sha).splitlines() if f.strip())
    files.update(merge_files(c, wt, f"{c.mainline}..HEAD", old_stack.excl(x)))   # 合わせのコミットで解いた所も数える
    mine = net_changed(c, wt, files)
    union = (c.cfg.get("catch_up") or {}).get("union") or []
    import cutcheck  # noqa: PLC0415
    made = [*(c.cfg.get("changes_ignore") or []), *cutcheck.lock_files(c)]   # 生成物と錠（入れる列が段で作り直す）
    gen = sorted(f for f in mine if any(path_hits(f, g) or pathlib.PurePosixPath(f).name == g for g in made) and not any(path_hits(f, u) for u in union)
                 and f not in (t.get("tests") or []) and not c.is_test(f))   # 生成の試験（tests: に書いた物）は葉の持ち物
    gen = [f for f in gen if f not in merged_in(c, wt, x, gen)]   # 段の枝を合わせて入った版のままの生成物は葉の物でない（2026-12-05 PM11・K-1422）
    frag = sorted(f for f in mine if any(path_hits(f, g) for g in c.cfg.get("fragment_only") or []))
    if gen or frag:                                   # 入れる列が段で作り直す物・皆で書き足す本体は葉の持ち物にしない（2026-12-05 代表・R-246）
        raise FlowError(f"{tid} が" + (f"生成物をコミットしている：{', '.join(gen[:10])}（入れる列が段の枝で作り直す。葉では作り直さずコミットから外す）" if gen else "")
                        + ("・" if gen and frag else "") + (f"断片で書く本体に直に書いている：{', '.join(frag[:10])}（設定 fragment_only。"
                        "自分の断片のファイルに書き、本体は作り直しに任せる）" if frag else ""))
    out = sorted(f for f in mine if not c.is_test(f) and not c.is_registry(f) and not any(path_hits(f, g) for g in ign)
                 and not any(path_hits(f, ch) for ch in allowed))
    if out:
        raise FlowError(f"{tid} が changes: の外のファイルを変えている：{', '.join(out[:10])}" + (" …" if len(out) > 10 else "")
                        + f"。要る物なら python3 {pathlib.Path(__file__)} changes-add {tid} <ファイル>... --why '<訳>' で足す"
                        "（書く段に戻さない・レビューが一覧を見る）。要らない物なら変更を戻す")
