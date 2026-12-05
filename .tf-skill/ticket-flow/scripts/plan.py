#!/usr/bin/env python3
"""切る段の最後に、全体の時間を機械で出す（references/design.md「全体の時間と葉の大きさ」）。

  flow.py plan [<ID>...] [--ref <切る段の枝>] [--wip N] [--ci-min 分] [--merge-min 分]

全部の葉は依存を待たずに同時に作る（同時の本数 wip まで・見込みの長い葉から）→ 葉ごとにレビュー 1 回（設定 plan.review_min・既定 15 分）
→ 段の葉が全部そろったら段の全部の CI 1 回 → 取り込み（plan.merge_min・既定 1 分）。チケットごとの CI は流さない。
1 回の全部の CI の時間は、段の全部の CI の記録（.ticket-flow/ci/full-*.json）の実測の中央値（記録が plan.min_samples より少なければ
設定 plan.ci_min・既定 30 分）。出すもの：
  - 全体の時間と、いちばん長い葉（同時の本数を増やしても、全体はこれより縮まない）
  - まとめる候補（止めない）：見込みが 1 本ごとに決まって掛かる時間（レビュー＋取り込み）より小さい葉どうしが、
    依存で結ばれ changes: が重なるなら「まとめる候補：K-a と K-b（訳）」（葉を細かく切りすぎない）
見込みは過去の遅れを足さない（これから先の時間で出す）。
"""
from __future__ import annotations

import heapq
import json
import re
import subprocess

from common import Ctx, FlowError, header_scalar, parse_ticket, path_hits


def _show(c: Ctx, ref: str, path: str) -> str | None:
    r = subprocess.run(["git", "-C", str(c.root), "show", f"{ref}:{path}"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def _ids_on(c: Ctx, ref: str) -> list[str]:
    t = c.cfg["tickets"]
    r = subprocess.run(["git", "-C", str(c.root), "ls-tree", "--name-only", f"{ref}:{t['dir']}"], capture_output=True, text=True)
    if r.returncode != 0:
        raise FlowError(f"{ref} にチケットの置き場 {t['dir']} が無い")
    rx = re.compile("^" + re.escape(t["file"]).replace(re.escape("{id}"), "(.+)") + "$")
    return sorted(m.group(1) for n in r.stdout.split() if (m := rx.match(n)))


def build_minutes(c: Ctx) -> tuple[float, str]:
    """作る 1 回の時間（分）：状態の履歴の実測（段 build に入ってから verify に移るまで）の中央値。書き手に見込みを書かせない
    （紙の上で積んだ見込みが実測と大きくずれた・2026-12-05 代表・R-052）。実測が plan.min_samples より少なければ設定 plan.build_min（決め打ち）"""
    import datetime as dt  # noqa: PLC0415
    pc = c.cfg.get("plan") or {}
    got = []
    for x in (c.load().get("tickets") or {}).values():
        h, start = x.get("history") or [], None
        for e in h:
            if e.get("to") == "build":
                start = e.get("at")
            elif e.get("to") == "verify" and start:
                try:
                    got.append((dt.datetime.fromisoformat(e["at"]) - dt.datetime.fromisoformat(start)).total_seconds() / 60)
                except (ValueError, TypeError):
                    pass
                start = None
    need = int(pc.get("min_samples", 3))
    if len(got) >= need:
        return _median(got), f"実測の中央値（{len(got)} 回）"
    return float(pc.get("build_min", 5)), f"決め打ち（設定 plan.build_min・実測が {len(got)} 回で {need} 回に足りない）"


def load(c: Ctx, ids: list[str], ref: str) -> dict[str, dict]:
    m, _how = build_minutes(c)
    out = {}
    for tid in ids:
        md = _show(c, ref, c.ticket_path(tid, c.root).relative_to(c.root).as_posix())
        if md is None:
            raise FlowError(f"{ref} に {tid} のチケットが無い")
        pt = parse_ticket(md, tid, c.cfg)
        out[tid] = {"min": m, "deps": pt["depends_on"], "changes": pt.get("changes") or []}
    return out


def simulate(t: dict[str, dict], wip: int, review_min: float, ci_min: float, merge_min: float) -> float:
    """全部の葉を依存を待たずに作る（同時 wip 本まで・見込みの長い葉から）→ 葉ごとにレビュー → そろったら全部の CI 1 回 → 取り込み"""
    free = [0.0] * max(wip, 1)
    ready = 0.0
    for x in sorted(t, key=lambda k: (-t[k]["min"], k)):
        start = heapq.heappop(free)
        heapq.heappush(free, start + t[x]["min"])
        ready = max(ready, start + t[x]["min"] + review_min)
    return ready + ci_min + merge_min if t else 0.0


def _median(xs: list[float]) -> float:
    xs = sorted(xs)
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def ci_minutes(c: Ctx) -> tuple[float, str]:
    """段の全部の CI 1 回の時間（分）：記録の実測の中央値。記録が plan.min_samples（既定 3）より少なければ設定 plan.ci_min（決め打ち）"""
    pc = c.cfg.get("plan") or {}
    need = int(pc.get("min_samples", 3))
    got = []
    for p in (c.root / ".ticket-flow" / "ci").glob("full-*.json"):
        try:
            r = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if r.get("run_seconds") and not r.get("rerun_of"):        # 前の形で一部だけ流した回は数えない
            got.append(float(r["run_seconds"]) / 60)
    if len(got) >= need:
        return _median(got), f"実測 {len(got)} 回の中央値"
    return float(pc.get("ci_min", 30)), f"決め打ち（設定 plan.ci_min・実測が {len(got)} 回で {need} 回に足りない）"


def merge_candidates(t: dict[str, dict], fixed: float) -> list[tuple[str, str, str]]:
    """葉を細かく切りすぎていないか：見込みが「1 本ごとに決まって掛かる時間」（レビュー＋取り込み）より小さい葉どうしが、
    依存で結ばれ、触るファイル（changes:）が重なるなら、まとめる候補（止めない・知らせる）"""
    out = []
    for x in sorted(t):
        for d in t[x]["deps"]:
            if d not in t or t[d]["min"] >= fixed or t[x]["min"] >= fixed:
                continue
            both = sorted({a for a in t[d]["changes"] for b in t[x]["changes"] if path_hits(a, b) or path_hits(b, a)})
            if both:
                out.append((d, x, f"見込み {t[d]['min']:.0f} 分・{t[x]['min']:.0f} 分が、1 本ごとに決まって掛かる {fixed:.0f} 分より小さく、"
                                  f"{x} が {d} に依り、同じファイルを触る：{', '.join(both[:4])}"))
    return out


def hm(m: float) -> str:
    return f"{int(m // 60)} 時間 {int(round(m % 60))} 分"


def cmd_plan(c: Ctx, a) -> int:
    ref = a.ref or "HEAD"
    pc = c.cfg.get("plan") or {}
    wip = a.wip or int(c.cfg.get("wip") or 1)
    ci_min, how = (a.ci_min, "決め打ち（--ci-min）") if a.ci_min is not None else ci_minutes(c)
    merge_min = a.merge_min if a.merge_min is not None else float(pc.get("merge_min", 1))
    review_min = float(pc.get("review_min", 15))
    t = load(c, a.ids or _ids_on(c, ref), ref)
    total = simulate(t, wip, review_min, ci_min, merge_min)
    longest = min(t, key=lambda k: (-t[k]["min"], k)) if t else None
    print(f"段の全部の CI 1 回：{ci_min:.1f} 分（{how}）")
    print(f"作る 1 回：{build_minutes(c)[0]:.0f} 分（{build_minutes(c)[1]}・書き手の見込みは使わない）")
    print(f"{len(t)} 本・作業の合計 {hm(sum(x['min'] for x in t.values()))}（依存を待たずに全部同時・1 本ごとにレビュー {review_min:.0f} 分）")
    print(f"同時 {wip} 本で作り、段の全部の CI 1 回と取り込み {merge_min:.0f} 分で：全体 {hm(total)}")
    if longest:
        print(f"いちばん長い葉：{longest}（{hm(t[longest]['min'])}）。同時の本数を増やしても全体はこれ＋レビュー＋全部の CI より縮まない")
    for a_, b_, why in merge_candidates(t, review_min + merge_min):
        print(f"まとめる候補：{a_} と {b_}（{why}）。1 枚の葉にまとめると精査・レビュー・取り込みが 1 回ずつ減る（葉の上限は超えない）")
    return 0
