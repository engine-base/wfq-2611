"""統合の枝（設定 stage.integration・references/design.md「段から本線は統合の枝」）。葉を段の枝に入れる作りと同じ作りを、段と本線の間に置く。

- 段の葉が全部段の枝に入り、直した所の読み（stage-read）が済んだ段を、来た順に統合の枝 i/_integration に入れる（前提・依存の順は無し）。
  入れ方は葉と同じ：段の持ち物（段の枝と本線の分かれ目からの差。入れ直しは前に入れた段の版からの差＝直した分だけ）を、統合の枝の先頭に
  3 方向で合わせた 1 つのコミット（親は統合の枝の先頭だけ）
- ぶつかったら段の側の作業場所（.ticket-flow/wt/g-<段>）で、その段の段リーダーが直す（flow.py fixed <段>）。直し方は resolutions.json に
  組ごとに残る。直している間もほかの段は入れ続ける。直した所は統合の枝の読む物に入り、別の目が読む（flow.py stage-read _integration）
- 段が入るたびに、設定 stage.integration_build（組み立てだけの検査・全部の CI ではない）を統合の枝の版で 1 回流す。赤ならその段は入れず、
  ぶつかりと同じ道（g-<段>・fixed・stage-read）で段リーダーが直す（直した形は同じ段の版を入れ直すときに当てる）。全部の CI は今の版で緑のときだけ
- 段ごとの CI は流さない。入れた段が全部今の版で、読みも済んだら、統合の枝で全部の CI を 1 回（stageq.settle：赤の行の葉を作る段に戻す）。
  葉が戻った段は外して組み直し（ほかの段は待たずに入れ直す）、直って段の枝に入り直したら次の回に入れる。CI の間に段の枝が動いたら本線に入れず入れ直す
- 緑なら staging → 人の確認（human_check.when）→ 本線を統合の枝の先頭へ早送り。入れられない段（葉が残る）は待たずに外す（次の回で）
"""
from __future__ import annotations

import pathlib
import subprocess

from common import Ctx, FlowError, git, now
import merge as merge_mod
import mergeq
import pmcall
import stagefix
import stageq

INTEG = "c/_integration"
IB = "i/_integration"                                 # stageq.branch_of(INTEG)
ME = pathlib.Path(__file__).with_name("flow.py")


def on(c: Ctx) -> bool:
    return bool((c.cfg.get("stage") or {}).get("integration"))


def skipped(c: Ctx, key: str = "integration_skip") -> set[str]:
    """統合の枝に入れず、段ごとに本線へ入れる段（設定 stage.integration_skip）。key="hold" なら、本線にも統合の枝にも入れずに置く段"""
    return {x if x.startswith("c/") else f"c/{x}" for x in (c.cfg.get("stage") or {}).get(key) or []}


def entered(st: dict) -> dict:
    return (st.get("integration") or {}).get("entered") or {}


def _arrived(st: dict, cut: str) -> str:
    """段が来た時：段の最後の葉が段の枝に入った時"""
    return max([(y.get("staged") or {}).get("at", "") for t, y in st["tickets"].items() if stageq.stage_of(t, y) == cut] or [""])


def _left(c: Ctx, st: dict, cut: str) -> list[str]:
    tk = st["tickets"]
    return [m for m in stageq.members(c, cut) if not (merge_mod.in_mainline(c, st, m)
                                                    or (m in tk and stageq.ready(c, m, tk[m], cut)))]


def coming(c: Ctx, st: dict) -> tuple[list[str], dict[str, str], list[str]]:
    """統合の枝に入れる段（来た順）・全部の CI を待たせる段の訳・入れたのに葉が残る段（外して組み直す）。
    入れた段の葉が merge の段で段の枝に入るところ（ぶつかりを直している等）か読み待ちなら待つ。葉が作る段に戻った・まだ来ていないなら外す"""
    ent = entered(st)
    tk = st["tickets"]
    cuts = sorted(({stageq.stage_of(t, y) for t, y in tk.items() if y.get("staged")} | set(ent)) - {"", INTEG} - skipped(c) - skipped(c, "hold"))
    go, wait, out = [], {}, []
    for cut in cuts:
        left = _left(c, st, cut)
        if any((tk.get(m) or {}).get("stage") != "merge" for m in left):
            out += [cut] if cut in ent else []
            continue
        if left or stagefix.unread(st, cut):
            if cut in ent:
                wait[cut] = f"段の葉 {', '.join(left[:6])} が段の枝に入るのを待つ" if left else "段の直した所の読みを待つ"
            continue
        head = git(c.root, "rev-parse", "-q", "--verify", f"refs/heads/{stageq.branch_of(cut)}", check=False)
        if head and (ent.get(cut) or {}).get("head") != head:
            go.append(cut)
    return sorted(go, key=lambda x: (_arrived(st, x), x)), wait, out


def _squash(c: Ctx, st: dict, cut: str) -> tuple[str, str]:
    """(段の持ち物を 1 つにしたコミット, 読んだ段の枝の先頭)。親＝3 方向の元：前に入れた段の版か、段の枝と本線の分かれ目。
    段の側で直していれば直した木"""
    head = git(c.root, "rev-parse", stageq.branch_of(cut))
    fx = (st.get("stage_fix") or {}).get(cut) or {}
    if fx.get("kind") == "integration" and fx.get("done") and fx.get("head") == head:
        return fx["done"]["sha"], head
    redo = cut in ((st.get("integration") or {}).get("redo") or [])
    ent = {} if redo else (entered(st).get(cut) or {})
    fork = git(c.root, "merge-base", c.mainline, head)
    base = ent.get("head") or fork
    if ent.get("head"):                               # 前に入れた版を元にするのは、前の入れで統合の枝に運んだ物だけ（merge.prev_held）
        moved = [f for f in git(c.root, "diff", "--name-only", "--no-renames", fork, base).splitlines() if f.strip()]
        again = merge_mod.prev_held(c, base, ent["sha"], moved)
        lost = [f for f in moved if f not in again]
        if lost:
            base = git(c.root, "commit-tree", _tree_with(c, base, fork, lost), "-p", base, "-m", f"段 {stageq.stage_name(cut)} squash: 元（統合の枝に入った版）")
    return git(c.root, "commit-tree", f"{head}^{{tree}}", "-p", base, "-m", f"段 {stageq.stage_name(cut)} squash: 段の持ち物"), head


def _tree_with(c: Ctx, rev: str, other: str, files: list[str]) -> str:
    """rev の木のうち files だけ other の版（無ければ消す）にした木"""
    import os  # noqa: PLC0415
    import tempfile  # noqa: PLC0415
    with tempfile.TemporaryDirectory() as d:
        env = {**os.environ, "GIT_INDEX_FILE": str(pathlib.Path(d) / "index")}
        run = lambda *a: subprocess.run(["git", "-C", str(c.root), *a], env=env, capture_output=True, text=True, check=True).stdout  # noqa: E731
        run("read-tree", rev)
        for f in files:
            ent = run("ls-tree", other, "--", f).split()
            run(*(["update-index", "--add", "--cacheinfo", f"{ent[0]},{ent[2]},{f}"] if ent else ["update-index", "--force-remove", "--", f]))
        return run("write-tree").strip()


def build_red(c: Ctx, rev: str) -> str:
    """設定 stage.integration_build（組み立てだけの検査。手元か CI かは命令しだい・{sha} が版）を rev の木で流す。赤なら訳、緑と設定無しは ''。
    緑の木は覚えて流し直さない"""
    cmd = (c.cfg.get("stage") or {}).get("integration_build")
    tree = git(c.root, "rev-parse", f"{rev}^{{tree}}")
    if not cmd or tree in ((c.load().get("integration") or {}).get("built") or []):
        return ""
    wt = c.root / ".ticket-flow" / "wt" / "gi-build"
    stagefix.drop_desk(c, {"desk": str(wt)})
    git(c.root, "worktree", "add", "-q", "--detach", str(wt), rev)
    try:
        r = subprocess.run(cmd.replace("{sha}", rev), shell=True, cwd=wt, capture_output=True, text=True, encoding="utf-8", errors="replace")
    finally:
        stagefix.drop_desk(c, {"desk": str(wt)})
    if r.returncode:
        return f"組み立ての検査（stage.integration_build）が {rev[:8]} で赤：{(r.stdout + r.stderr).strip()[-600:]}"
    with c.locked() as s2:
        b = s2.setdefault("integration", {}).setdefault("built", [])
        b[:] = [*b, tree][-20:]
    return ""


def _first(st: dict, cut: str) -> str:
    return (stageq.staged_leaves(st, cut) or [stageq.stage_name(cut)])[0]


def _put(c: Ctx, cut: str, onto: str) -> tuple[str, list[str], str]:
    """統合の枝の先頭 onto に段の持ち物を合わせたコミット・解けたファイル・合わせた段の枝の先頭（枝は動かさない）。解けないぶつかりは merge.Clash"""
    st = c.load()
    sq, head = _squash(c, st, cut)
    redo = cut in ((st.get("integration") or {}).get("redo") or [])
    tmp = c.root / ".ticket-flow" / "wt" / f"gi-{stageq.stage_name(cut)}"
    stagefix.drop_desk(c, {"desk": str(tmp)})
    git(c.root, "worktree", "add", "-q", "--detach", str(tmp), onto)
    try:
        bad, solved = merge_mod.merge_leaf(c, tmp, sq, use_known=not redo)
        if bad:
            raise merge_mod.Clash(f"統合の枝 {onto[:8]} と合わせると同じ所がぶつかる：{', '.join(bad[:8])}", bad)
        git(tmp, "add", "-A")
        msg = f"{_first(st, cut)} merge: 段 {stageq.stage_name(cut)} の持ち物を統合の枝に入れる"
        sha = merge_mod.commit_one(c, tmp, onto, msg)
        bf = ((st.get("integration") or {}).get("build_fix") or {}).get(cut) or {}
        if bf.get("head") == head and not redo:       # 同じ段の版で段リーダーが直した組み立ての直しを当てる（当たらなければ当てずに検査が見る）
            if merge_mod.merge_leaf(c, tmp, bf["fix"], use_known=False)[0]:
                git(tmp, "read-tree", "--reset", "-u", sha)
            else:
                git(tmp, "add", "-A")
                sha = merge_mod.commit_one(c, tmp, onto, msg)
        return sha, solved, head
    finally:
        stagefix.drop_desk(c, {"desk": str(tmp)})


def _record(c: Ctx, cut: str, sha: str, expect: str, solved: list[str], head: str) -> bool:
    """統合の枝を sha に進める（統合の枝を進める唯一の所・統合の枝の先頭が expect、段の枝の先頭が合わせた head のままのときだけ。
    段の枝が動いていれば、その版はまだ入っていないので次の回に入れ直す）。直した所を統合の枝の読む物に足す"""
    with c.locked() as s2:
        if git(c.root, "rev-parse", "-q", "--verify", f"refs/heads/{IB}", check=False) != expect or \
                git(c.root, "rev-parse", "-q", "--verify", f"refs/heads/{stageq.branch_of(cut)}", check=False) != head:
            return False
        fx = (s2.get("stage_fix") or {}).pop(cut, None) or {}
        stagefix.drop_desk(c, fx)
        files = sorted(set(solved) | (set(fx.get("files") or []) if fx.get("done") else set()))
        if files:
            stagefix.add_read(s2, INTEG, {"kind": "fix", "id": _first(s2, cut), "stage": cut, "files": files, "to": sha,
                                          "by": (fx.get("done") or {}).get("by") or "記録した解き方"})
        g = s2.setdefault("integration", {})
        if fx.get("build") and fx.get("done"):        # 組み立ての直し（直す前の木 → 直した木）を、同じ段の版を入れ直すときのために残す
            pre = git(c.root, "commit-tree", fx["prepared"], "-p", fx["onto"], "-m", "直す前")
            done = git(c.root, "rev-parse", f"{fx['done']['sha']}^{{tree}}")
            g.setdefault("build_fix", {})[cut] = {"head": head, "fix": git(c.root, "commit-tree", done, "-p", pre, "-m", "組み立ての直し")}
        g.setdefault("entered", {})[cut] = {"head": head, "sha": sha, "at": now(),
                                            "leaves": stageq.staged_leaves(s2, cut)}
        g["redo"] = [x for x in g.get("redo") or [] if x != cut]
        stageq.set_ref(c, IB, sha)
    stagefix.log_clash(c, INTEG, stageq.stage_name(cut), solved, "auto")
    return True


def start_fix(c: Ctx, cut: str, onto: str, err: Exception, build: str = "") -> str:
    """ぶつかった段（build：組み立てが赤の段）を、段の側の使い捨ての作業場所 g-<段> で段リーダーに直させる（統合の枝も段の枝も動かさない）。
    組み立ての直しで変えてよいのは統合の枝が本線に足す物だけ。待つ訳"""
    st = c.load()
    sq, head = _squash(c, st, cut)
    name = stageq.stage_name(cut)
    desk = c.root / ".ticket-flow" / "wt" / f"g-{name}"
    stagefix.drop_desk(c, (st.get("stage_fix") or {}).get(cut) or {"desk": str(desk)})
    git(c.root, "worktree", "add", "-q", "--detach", str(desk), onto)
    redo = cut in ((st.get("integration") or {}).get("redo") or [])
    bad = merge_mod.merge_leaf(c, desk, sq, use_known=not redo)[0]
    files = sorted({*(getattr(err, "files", []) or []), *bad})
    also = git(c.root, "diff", "--name-only", c.mainline, stagefix.desk_tree(str(desk))).splitlines() if build else []
    with c.locked() as s2:
        s2.setdefault("stage_fix", {})[cut] = {"kind": "integration", "desk": str(desk), "head": head, "build": build, "also": also,
                                               "onto": onto, "theirs": sq, "files": files, "at": now(), "prepared": stagefix.desk_tree(str(desk))}
    stagefix.log_clash(c, INTEG, f"段 {name}", files, "fix")
    what = (f"組み立てが赤になった：{build}。段 {name} の段リーダーが、段の側の作業場所 {desk} で、統合の枝が本線に足す物の中で直す"
            if build else f"ぶつかった：{err}。段 {name} の段リーダーが、段の側の作業場所 {desk} でぶつかった所（{', '.join(files[:8]) or '—'}）を解く")
    say = (f"段 {name} を統合の枝 {IB} に入れると{what}（-X は使わない・試験は変えない・コミットしない）→ python3 {ME} fixed {name} --by <名前>"
           "（ほかの段は入れ続ける・直した所は統合の枝の全部の CI の前に別の目が読む）")
    pmcall.raise_call(c, "fix", cut, ",".join(files) + str(err)[:200], say, to=name)
    return say


def fixed(c: Ctx, cut: str, by: str) -> None:
    """段リーダーが g-<段> で直した：確かめて解き方を組ごとに記録し、直した木を統合の枝に入れる（先頭が進んでいれば次の回に 3 方向で合わせる）"""
    rec = (c.load().get("stage_fix") or {})[cut]
    desk, onto, sq = rec["desk"], rec["onto"], rec["theirs"]
    touched = stagefix.check_desk(c, desk, onto, rec["files"], sq, onto, rec.get("prepared"), also=rec.get("also") or ())
    git(desk, "add", "-A")
    red = rec.get("build") and build_red(c, git(desk, "commit-tree", git(desk, "write-tree"), "-p", onto, "-m", "組み立ての確かめ"))
    if red:
        raise FlowError(f"段 {stageq.stage_name(cut)}：まだ{red}。作業場所 {desk} でそのまま直して、もう一度 fixed")
    merge_mod.remember(c, pathlib.Path(desk), {f: merge_mod.choice_key(pathlib.Path(desk), f"{sq}^", sq, f) for f in rec["files"]})
    st = c.load()
    sha = merge_mod.commit_one(c, pathlib.Path(desk), onto, f"{_first(st, cut)} merge: 段 {stageq.stage_name(cut)} を統合の枝に入れる（ぶつかりを {by} が直した）")
    with c.locked() as s2:
        s2["stage_fix"][cut]["done"] = {"by": by, "at": now(), "sha": sha}
        s2["stage_fix"][cut]["files"] = sorted(set(touched) | set(rec["files"]))
    if _record(c, cut, sha, onto, [], rec["head"]):
        print(f"段 {stageq.stage_name(cut)}：直した木を統合の枝 {IB} に入れた（{by}・解き方を記録した）。直した所は別の目が読む（flow.py stage-read _integration）")
    else:
        print(f"段 {stageq.stage_name(cut)}：直した（{by}）。統合の枝か段の枝が先に進んでいたので、次の merge.py --queue が今の先頭と合わせて入れる")


def drop(s2: dict, c: Ctx, why: str) -> None:
    """統合の枝を捨てて組み直す（状態の鍵の中で）。入れた段は次の回に元から入れ直す（記録した解き方は当たる）"""
    g = s2.setdefault("integration", {})
    g["entered"] = {}
    for cut, rec in list((s2.get("stage_fix") or {}).items()):
        if rec.get("kind") == "integration":
            stagefix.drop_desk(c, s2["stage_fix"].pop(cut))
    r = (s2.get("stage_reads") or {}).get(INTEG)
    if r:
        r["items"], r["read"] = [], 0
    old = git(c.root, "rev-parse", "-q", "--verify", f"refs/heads/{IB}", check=False)
    g.setdefault("resets", []).append({"at": now(), "why": why, "old": old})
    if old:
        git(c.root, "update-ref", f"refs/ticket-flow/reset/_integration/{len(g['resets'])}", old)
    subprocess.run(["git", "-C", str(c.root), "branch", "-D", IB], capture_output=True)


def redo(s2: dict, c: Ctx, cut: str, why: str) -> None:
    """読む人が直した所を差し戻した段：統合の枝を組み直し、その段は前の直し方を当てずに入れ直す（ぶつかりがもう一度出る）"""
    g = s2.setdefault("integration", {})
    g["redo"] = sorted(set(g.get("redo") or []) | {cut})
    drop(s2, c, why)


def run(c: Ctx, merged: list, back: dict, problems: dict, waits: dict) -> bool:
    """統合の枝の 1 回分：来た段を入れ、入れた段が全部今の版で読みも済んだら全部の CI → staging → 人の確認 → 本線。動いたら True"""
    main = git(c.root, "rev-parse", c.mainline)
    if stageq.exists(c, IB) and not mergeq.has(c, main, IB):   # 本線が統合の枝の外で進んだ（統合の枝に入れない段が入った）：本線を取り込む
        head, ent = git(c.root, "rev-parse", IB), entered(c.load())
        try:
            cand = mergeq.build_tree(c, "_integration", IB, main, who=_first(c.load(), next(iter(ent)))) if ent else main
        except merge_mod.Clash as e:
            cand = None
            with c.locked() as s2:
                drop(s2, c, f"本線を統合の枝に取り込めない（{e}）")
        if cand:
            with c.locked():
                if git(c.root, "rev-parse", IB) == head:
                    stageq.set_ref(c, IB, cand)
    if not stageq.exists(c, IB):
        stageq.set_ref(c, IB, main)
    go, wait, out = coming(c, c.load())
    if out:                                           # 入れた段の葉が戻った：その段を外して組み直す（ほかの段は待たずに入れ直す）
        with c.locked() as s2:
            drop(s2, c, f"段 {'・'.join(stageq.stage_name(x) for x in out)} の葉が段の枝から出た（外して組み直す）")
        stageq.set_ref(c, IB, main)
        go, wait, _ = coming(c, c.load())
    cur, moved = git(c.root, "rev-parse", IB), False
    for cut in go:
        fx = (c.load().get("stage_fix") or {}).get(cut) or {}
        if fx.get("kind") == "integration" and not fx.get("done"):
            if fx.get("head") == git(c.root, "rev-parse", stageq.branch_of(cut)):
                what = f"組み立てが赤の所を直している（{fx['build'][:200]}）" if fx.get("build") else f"統合の枝とのぶつかりを直している（{', '.join(fx['files'][:6])}）"
                wait[cut] = f"段リーダーが作業場所 {fx['desk']} で{what}。直したら flow.py fixed {stageq.stage_name(cut)} --by <名前>"
                continue
            with c.locked() as s2:                    # 直している間に段の枝が動いた：古い作業場所を捨てて今の版で入れ直す
                stagefix.drop_desk(c, s2["stage_fix"].pop(cut))
        try:
            sha, solved, head = _put(c, cut, cur)
        except merge_mod.Clash as e:
            wait[cut] = start_fix(c, cut, cur, e)
            continue
        red = build_red(c, sha)
        if red:                                       # 入れた直後に組み立てが赤：その段は入れず、段リーダーが段の側で直す
            wait[cut] = start_fix(c, cut, cur, merge_mod.Clash(red, []), red)
            continue
        if not _record(c, cut, sha, cur, solved, head):
            break                                     # 統合の枝か段の枝が外で動いた：次の回で合わせ直す
        cur, moved = sha, True
        print(f"段 {stageq.stage_name(cut)} を統合の枝 {IB} に入れた（CI は流していない）", flush=True)
    try:
        return close(c, wait, merged, back) or moved
    except merge_mod.DepWait as e:
        waits[f"段 {INTEG}"] = str(e)
    except FlowError as e:
        problems[f"段 {INTEG}"] = str(e)
    finally:
        stageq.note_wait(c, INTEG, waits.get(f"段 {INTEG}") or problems.get(f"段 {INTEG}"))
    return moved


def close(c: Ctx, wait: dict, merged: list, back: dict) -> bool:
    """入れた段が全部今の版で、ぶつかりの直しも読みも済んだら、統合の枝で全部の CI を 1 回 → 本線"""
    st = c.load()
    ent = entered(st)
    if not ent:
        return False
    if wait:
        raise merge_mod.DepWait("統合の枝の全部の CI は待つ：" + " ／ ".join(f"段 {stageq.stage_name(k)}：{v}" for k, v in sorted(wait.items()))[:1400])
    w = stagefix.read_wait(c, INTEG, st)
    if w:
        raise merge_mod.DepWait(f"統合の枝の全部の CI は待つ：{w}")
    cuts = sorted(ent, key=lambda x: ent[x]["at"])
    leaves_by = {x: stageq.staged_leaves(st, x) for x in cuts}
    leaves = sorted(t for ls in leaves_by.values() for t in ls)
    head = git(c.root, "rev-parse", IB)
    cand = stageq.desk(c, cuts, head, leaves)        # 段ごとの設計図を置き、生成物を統合の枝で 1 回だけ作る（決め 1）
    if cand != head:
        with c.locked():
            if git(c.root, "rev-parse", IB) != head:
                return True                           # 統合の枝が動いた：次の回で
            stageq.set_ref(c, IB, cand)
    red = build_red(c, cand)                         # 全部の CI は、組み立ての検査が今の版で緑のときだけ出す
    if red:
        raise FlowError(f"統合の枝の全部の CI は出さない：{red}（段ごとには緑。本線の取り込みか生成物で赤になった）")
    rec = stageq.settle(c, INTEG, IB, cand, leaves, back)
    if rec is None:
        return True
    for x in cuts:
        wt = stageq.before_main(c, x, IB, cand, leaves_by[x])
        if wt:
            raise merge_mod.DepWait(wt)

    def same(s2: dict) -> bool:                       # CI・staging・人の確認の間に段の枝へ葉が入り直していない（今の版が cand に入っている）
        now_ent = entered(s2)
        if any((now_ent.get(x) or {}).get("head") != ent[x]["head"] or stageq.staged_leaves(s2, x) != leaves_by[x]
               or git(c.root, "rev-parse", "-q", "--verify", f"refs/heads/{stageq.branch_of(x)}", check=False) != ent[x]["head"] for x in cuts):
            return False
        for x in cuts:
            now_ent.pop(x)
        return True
    stageq.land(c, cand, rec, leaves_by, merged, same)   # 入れられなければ次の回に今の版で入れ直して流し直す
    return True


def reset(c: Ctx, why: str) -> None:
    with c.locked() as s2:
        drop(s2, c, why)
    print(f"統合の枝 {IB} を組み直す：{why}。入れた段は次の merge.py --queue で元から入れ直す")
