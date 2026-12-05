"""始められるのに誰も動いていない仕事を数える（2026-12-05 代表「担当に余りがあり動かしていない物があれば動かすように機械で」・R-242）。
PM が手を止める（Stop）ときに hooks/pm_guard.py が呼び、1 つでもあって同時の担当の上限（R-194）に空きがあれば止まらせずに一覧を出す。
担当が起きたことは flow.py の記録で数える（start --by の making・レビューの review_by・止めた葉 paused は数えない）。"""
from __future__ import annotations

from common import Ctx


def startable(c: Ctx) -> list[str]:
    st = c.load()
    tk = st.get("tickets") or {}
    out = []
    make = sorted(t for t, x in tk.items() if x.get("stage") in ("write", "review", "build") and not x.get("making")
                  and not x.get("paused") and not x.get("starting"))
    if make:
        out.append(f"作る人がいない葉 {len(make)} 本（start <ID> --by <名前>）：{', '.join(make[:12])}")
    rev = sorted(t for t, x in tk.items() if x.get("stage") == "verify" and not x.get("review_by") and not x.get("paused"))
    if rev:
        out.append(f"レビューの人がいない実装済みの葉 {len(rev)} 本（起こして flow.py next --review --id <ID> --by <名前> で記録）：{', '.join(rev[:12])}")
    import subprocess  # noqa: PLC0415
    fail = st.get("start_fail") or {}
    live = sorted({x["cut"] for x in tk.values() if x.get("cut") and x.get("stage") != "done"}
                  | {v if str(v).startswith("c/") else f"c/{v}" for v in (st.get("frozen") or {})})   # 今の版の切る段：作っている葉か固めた版の枝
    go, rec = [], []
    for tid in st.get("queue") or []:
        if tid in tk or tid in fail:                  # 始めた葉・始められずに止めた葉（start_fail：PM が直すまで呼ばない）は数えない
            continue
        path = c.ticket_path(tid, c.root).relative_to(c.root).as_posix()
        if subprocess.run(["git", "-C", str(c.root), "cat-file", "-e", f"{c.mainline}:{path}"], capture_output=True).returncode == 0:
            continue                                  # 本線に md が在る＝前に入った葉（列に残っていても数えない）
        ref = next((r for r in live if subprocess.run(["git", "-C", str(c.root), "cat-file", "-e", f"{r}:{path}"], capture_output=True).returncode == 0), None)
        if not ref:                                   # 今の版の切る段に無い（前の段で本線に入った・別の版の）葉は数えない
            continue
        (go if ((st.get("cut_reviews") or {}).get(tid) or {}).get("ref") == ref else rec).append(tid)
    if go:
        out.append(f"列にあって始められる葉 {len(go)} 本（start <ID> --cut <枝> --by <名前>）：{', '.join(go[:12])}")
    if rec:
        out.append(f"切る段の記録待ちの葉 {len(rec)} 本（書き手・精査の担当・cut-review）：{', '.join(rec[:12])}")
    return out
