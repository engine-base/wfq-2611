"""範囲の回は段の葉がそろうのを待たない（2026-12-04 代表・R-234）。

段の枝に新しく入った葉があれば、残りの葉（直し中・ぶつかり中）を待たずに、今の段の枝で範囲の回を出す（範囲は入った葉の分）。
緑の葉はその版（段の枝に入れた葉の版）で確定にし、後から入った葉・入れ直した葉の分だけを次の範囲の回で流す。赤はその場で
段の CI の赤と同じ道（赤の行の葉を戻し、落ちた組ごとの直しの割り当て・stageq.settle）。全部の回は、段の葉が全部そろい、全部の葉の範囲が
今の版で緑のときだけ 1 回（stageq.settle）。CI の台の空きは ci_slots（ci.dispatch_and_wait）が見る。PM の待ちの判断に頼らず merge.py --queue が出す。
"""
from __future__ import annotations

from common import Ctx, git, now


def proven(c: Ctx, key: str, st: dict | None = None) -> dict:
    """範囲の回で緑を確かめた葉：{葉: その時の葉の版}"""
    return ((st or c.load()).get("range_proven") or {}).get(key) or {}


def todo(c: Ctx, key: str, st: dict, leaves: list[str]) -> list[str]:
    """まだ今の版で範囲の回を通っていない葉"""
    pv = proven(c, key, st)
    return [t for t in leaves if pv.get(t) != ((st["tickets"][t].get("staged") or {}).get("leaf"))]


def mark(c: Ctx, key: str, leaves: list[str]) -> None:
    with c.locked() as st:
        pv = st.setdefault("range_proven", {}).setdefault(key, {})
        for t in leaves:
            pv[t] = (st["tickets"][t].get("staged") or {}).get("leaf")


def early(c: Ctx, cut: str, back: dict) -> bool:
    """段の葉がそろう前の範囲の回（入った葉のうち、まだ今の版で通っていない葉があれば）。出したら True"""
    import decided  # noqa: PLC0415
    import stageq  # noqa: PLC0415
    rng = str((c.cfg.get("ci") or {}).get("stage_range_scope") or "") if decided.need(c, "R-004") else ""
    if not rng or rng == "full":
        return False
    st = c.load()
    if any(y.get("ci_red") and stageq.stage_of(t, y) == cut for t, y in st["tickets"].items()):
        return False                                 # 前の回の赤を持つ葉の直しがまだ段の枝に入っていない：同じ赤をもう一度出さない（R-238）
    import stagefix  # noqa: PLC0415
    if stagefix.read_wait(c, cut, st):
        return False                                 # 段の側で解いた直しを読む前は範囲の回も出さない（全部の回と同じ・R-249）
    import merge as merge_mod  # noqa: PLC0415
    tip = git(c.root, "rev-parse", "-q", "--verify", f"refs/heads/{stageq.branch_of(cut)}", check=False)
    if tip and any(merge_mod.cut_drift(c, t, tip)[0] for t in stageq.staged_leaves(st, cut)):
        return False                                 # 段の枝と切る段の持ち物に差がある：入れ直すまで回を出さない（R-241）
    ready = [t for t in stageq.staged_leaves(st, cut) if stageq.ready(c, t, st["tickets"][t], cut)]
    if not todo(c, cut, st, ready):
        return False
    ib = stageq.branch_of(cut)
    tip = git(c.root, "rev-parse", ib)
    cand = stageq.desk(c, [cut], tip, ready)          # 生成物は段の枝で 1 回だけ作る（全部の回の前と同じ）
    if cand != tip:
        stageq.set_ref(c, ib, cand)
    print(f"段 {cut}：葉がそろう前の範囲の回（入った葉 {len(ready)} 本のうち、まだ通っていない分）", flush=True)
    stageq.settle(c, cut, ib, cand, ready, back, early=True)
    return True



def reentry_red(c: Ctx, cut: str, tid: str, sha: str) -> str | None:
    """段の CI の赤で作る段に戻して直した葉は、段の枝に入れる前に、その葉の赤だった行だけを CI で流す（入れた後の木 sha・その葉の範囲）。
    緑なら印を消して None（段の枝に入れる）、赤なら訳（作る段に戻す）。初めて作る葉は流さない（葉ごとの CI は無し・2026-12-04 代表
    answer=6cf15873c20b・R-238）"""
    import stageq  # noqa: PLC0415
    red = ((c.load().get("tickets") or {}).get(tid) or {}).get("ci_red")
    if not red:
        return None
    rng = str((c.cfg.get("ci") or {}).get("stage_range_scope") or "")
    if not rng or rng == "full":                     # 範囲の回を持たない（答えの番号つきで外した）台：その葉の範囲で流せないので次の全部の回が見る
        with c.locked() as st:
            st["tickets"][tid].pop("ci_red", None)
        return None
    scope = rng
    rec = stageq.full_ci(c, cut, stageq.branch_of(cut), sha, {tid: red["rows"]}, {tid}, scope)
    if rec["ok"]:
        with c.locked() as st:
            y = st["tickets"][tid]
            y.pop("ci_red", None)
            if scope != "full":                      # この葉の範囲は今の版で通った（入れた後の範囲の回で流し直さない）
                st.setdefault("range_proven", {}).setdefault(cut, {})[tid] = git(c.root, "rev-parse", y["branch"])
        print(f"{tid}：前の回の赤（{', '.join(red['rows'][:6])}）が CI で緑。段の枝に入れる", flush=True)
        return None
    return (f"直した後も前の回の赤が CI で赤（{scope}・{rec.get('url', '')}）："
            + " ／ ".join(b for bad in (rec.get("red_by") or {}).values() for b in bad[:10]) + "（段の枝に入れずに作る段に戻した・R-238）")


def leaf_rounds(c: Ctx, cut: str) -> bool:
    """一本の枝の実装済みの葉（verify・今の先頭で葉の CI が無い）に、段の先頭＋葉の差の木でその葉の範囲の CI を出して記録する。
    レビューはこの記録が今の先頭に在る葉だけを取り、赤なら CI の赤を全部指摘に書いて差し戻す（作る → 葉の CI → レビュー 1 回・R-249）。出したら True"""
    import merge as merge_mod  # noqa: PLC0415
    import mergeq  # noqa: PLC0415
    import stageq  # noqa: PLC0415
    st = c.load()
    moved = False
    for tid, y in sorted(st["tickets"].items()):
        if not y.get("one") or stageq.stage_of(tid, y) != cut or y.get("stage") != "verify" or not y.get("self"):
            continue
        tip = git(c.root, "rev-parse", y["branch"])
        if (y.get("leaf_ci") or {}).get("leaf") == tip:
            continue
        ib = stageq.branch_of(cut)
        onto = git(c.root, "rev-parse", "-q", "--verify", f"refs/heads/{ib}", check=False) or git(c.root, "rev-parse", c.mainline)
        rows = c.ticket(tid, __import__("pathlib").Path(y["worktree"]))["rows"]
        try:
            sha = mergeq.build_tree(c, tid, y["branch"], onto, tag="v")
        except merge_mod.Clash as e:
            rec = {"ok": False, "url": "", "red_by": {tid: [f"段の先頭と合わせるとぶつかる：{e}"]}, "outside": [], "failed_steps": []}
        else:
            rng = str((c.cfg.get("ci") or {}).get("stage_range_scope") or "")
            rec = stageq.full_ci(c, cut, ib, sha, {tid: rows}, {tid}, rng if rng and rng != "full" else "full")
        bad = [*(rec.get("red_by") or {}).get(tid, []), *(rec.get("outside") or []), *(rec.get("failed_steps") or [])]
        with c.locked() as s2:
            s2["tickets"][tid]["leaf_ci"] = {"leaf": tip, "ok": bool(rec.get("ok")), "url": rec.get("url", ""), "reds": bad[:40],
                                             "rows": sorted({b.split("：", 1)[0] for b in (rec.get("red_by") or {}).get(tid, [])}), "at": now()}
        print(f"{tid}：葉の CI {'緑' if rec.get('ok') else '赤'}（{rec.get('url', '')}）。レビューに取れる", flush=True)
        moved = True
    return moved
