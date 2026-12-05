"""統合の列（flow.py lane）：実装済みで本線に入っていないチケットを、次に何をするか・誰がするかと一緒に出す。
チケットごとの CI は流さない：実装済み → レビュー → 段の枝 → 段の全部の CI 1 回。段の CI の赤・レビューの差し戻しで作る段に戻った葉は、
作る人が直すまで誰にも見えずに止まる（2026-11-21：赤のまま 18 時間そのままだった）。PM は手を付ける前と区切りごとにこれを流す"""
from __future__ import annotations

import datetime as dt
import pathlib

import subprocess

from common import Ctx, git, parse_ticket

STALE_H = 2   # 作る段に戻ったまま、これより長く動いていなければ ★ を付ける


def step(stage: str, back: str, q: str | None, staged: bool) -> str:
    """このチケットで次にすること（1 つ）と、誰がするか（作る人・レビューの人・機械）。back は作る段に戻した訳（無ければ空）"""
    if stage == "build":
        return f"作る人：直す → advance verify --self（{back[:120]}）"
    if stage == "verify":
        return "同じレビューの人：直した差分を読む → advance merge --report" if q else "レビューの人：レビュー → advance merge --report"
    return "機械：段の締めを待つ（段の葉がそろえば全部の CI 1 回）" if staged else "機械：段の枝に入れる（merge.py --queue）"


def rows(c: Ctx) -> list[dict]:
    st = c.load()
    out = []
    for tid, x in st["tickets"].items():
        h = x.get("history") or [{}]
        back = h[-1].get("note", "") if x["stage"] == "build" and h[-1].get("from") in ("verify", "merge") else ""
        if x.get("paused") or not (x["stage"] in ("verify", "merge") or back):
            continue
        q = (x.get("Q") or {}).get("verdict")
        fx = x.get("fixing")
        do = step(x["stage"], back, q, bool(x.get("staged")))
        if fx:   # 段の枝とのぶつかり：段リーダーが段の側の作業場所で解く（stagefix・葉の枝は変えない）
            do = ("機械：記録した解き方を当てて先に段の枝に入れる" if fx.get("done") else
                  f"{fx.get('by', '段リーダー')}（段 {fx['cut'][2:]}）：作業場所 {fx.get('desk', '')} で段の枝とのぶつかりを解く"
                  f"（{', '.join(fx.get('files', [])[:4])}・コミットしない）→ flow.py fixed {tid} --by <名前>")
        out.append({"id": tid, "at": (fx or {}).get("at") or h[-1].get("at", ""), "back": bool(back) or bool(fx and not fx.get("done")), "do": do})
    return sorted(out, key=lambda r: (not r["back"], r["id"]))


def cmd_lane(c: Ctx, a) -> None:
    rs, now = rows(c), dt.datetime.now().astimezone()
    print(f"統合の列：実装済みで本線に入っていない {len(rs)} 本（作る段に戻した {sum(r['back'] for r in rs)} 本）")
    for r in rs:
        try:
            h = (now - dt.datetime.fromisoformat(r["at"])).total_seconds() / 3600 if r["at"] else 0
        except ValueError:
            h = 0
        mark = "★" if h >= STALE_H and r["back"] else " "
        print(f"{mark} {r['id']:8} {r['do']}" + (f"（{h:.0f} 時間そのまま）" if mark == "★" else ""))
    rts = roots(c)
    if rts:
        print("始めていない葉（後ろに待つ本数の多い順）：")
        for r in rts:
            print(f"  {r['id']:8} 後ろ {r['behind']} 本・{r['why']}")
    for line in stages(c):
        print(line)
    for line in __import__("stageq").round_lines(c):   # 段の CI の回：範囲か全部か・画面の組を流したか（数で）
        print(f"  {line}")
    import stagefix  # noqa: PLC0415
    for cut in sorted((c.load().get("stage_reads") or {})):
        left = stagefix.unread(c.load(), cut)
        if left:
            print(f"★ 段 {cut[2:]}：直した所・自動で合わせた所 {len(left)} 件を、段の全部の CI の前に別の目が読む（flow.py stage-read {cut[2:]}）")
    for line in __import__("stageq").wait_lines(c.load()):   # 段が締めの手前で止まっている訳（取り込みの出力の末尾に埋もれないよう）
        print(f"★ {line}")


def _md(c: Ctx, st: dict, tid: str) -> tuple[str, str | None]:
    """まだ始めていない葉の md と、その切る段の枝（精査の記録の枝・無ければ c/* の枝を探す・無ければ本線の置き場）"""
    path = c.ticket_path(tid, pathlib.Path(".")).as_posix()
    refs = [((st.get("cut_reviews") or {}).get(tid) or {}).get("ref")] + git(c.root, "for-each-ref", "--format=%(refname:short)", "refs/heads/c/").split()
    for ref in [r for r in refs if r]:
        r = subprocess.run(["git", "-C", str(c.root), "show", f"{ref}:{path}"], capture_output=True, text=True)
        if r.returncode == 0:
            return r.stdout, ref
    p = c.root / path
    return (p.read_text(encoding="utf-8"), None) if p.is_file() else ("", None)


def roots(c: Ctx) -> list[dict]:
    """まだ始めていない葉（列にある葉）：後ろに待つ本数（依存で辿れる、済んでいない葉の数・取る順に使うだけで待たせない）と、始められない訳。多い順"""
    st = c.load()
    tk, deps, mds = st["tickets"], {}, {}
    for tid, x in tk.items():
        if x.get("stage") != "done":
            p = c.ticket_path(tid, pathlib.Path(x.get("worktree") or c.root))
            deps[tid] = parse_ticket(p.read_text(encoding="utf-8"), tid, c.cfg)["depends_on"] if p.is_file() else []
    for tid in st.get("queue") or []:
        if tid in tk:   # 始まった・済んだ葉は列の根ではない（列に残っていても数えない）
            continue
        mds[tid] = _md(c, st, tid)
        deps[tid] = parse_ticket(mds[tid][0], tid, c.cfg)["depends_on"] if mds[tid][0] else []

    def behind(tid: str) -> int:
        out, todo = set(), [tid]
        while todo:
            cur = todo.pop()
            for k, ds in deps.items():
                if cur in ds and k not in out:
                    out.add(k)
                    todo.append(k)
        return len(out)
    rows = []
    for tid, (md, ref) in mds.items():
        why = ("チケットがどこにも無い（切る段で切る）" if not md
               else f"切る段の精査の記録が無い（cut-review・{ref}）" if ref and tid not in (st.get("cut_reviews") or {})
               else "始められる（start を流す）")
        rows.append({"id": tid, "behind": behind(tid), "why": why})
    return sorted(rows, key=lambda r: (-r["behind"], r["id"]))


def stages(c: Ctx) -> list[str]:
    """切る段の枝（c/*）ごとに：切り方の案の葉の数（設定 cut.plan_cmd・{stage} で葉の番号を 1 行 1 つか数を出す命令）・詳細が書かれた数・
    精査の記録が済んだ数・始めた数・済んだ数"""
    from stageq import members  # noqa: PLC0415
    st, out = c.load(), []
    cmd = (c.cfg.get("cut") or {}).get("plan_cmd")
    for ref in git(c.root, "for-each-ref", "--format=%(refname:short)", "refs/heads/c/").split():
        ms = members(c, ref)
        plan = "—"
        if cmd:
            r = subprocess.run(cmd.replace("{stage}", ref[2:]), shell=True, cwd=c.root, capture_output=True, text=True)
            ls = [l for l in r.stdout.split() if l.strip()]
            plan = int(ls[0]) if len(ls) == 1 and ls[0].isdigit() else len(ls)
        rev = sum(1 for m in ms if ((st.get("cut_reviews") or {}).get(m) or {}).get("ref") == ref)
        mine = [x for x in st["tickets"].values() if x.get("cut") == ref]
        done = sum(1 for x in mine if x.get("stage") == "done")
        mark = "★" if (plan != "—" and plan > len(ms)) or rev < len(ms) else " "
        out.append(f"{mark} 段 {ref[2:]}：案 {plan}・詳細 {len(ms)}・精査 {rev}・始めた {len(mine)}・済み {done}")
    return out
