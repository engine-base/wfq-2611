"""CI の枠：同時に出す CI を、置き場（ci.targets）ごとに「組（job）」で数える（references/design.md「CI の置き場と同時の本数」）。

- 置き場の並び＝common.ci_targets（無ければ ci.remote・ci.repo・ci.parallel の 1 つ）。枠の数＝置き場ごとの capacity（同時に流せる組の数。
  PC の台なら組ごとの VM の台の数・GitHub の台なら同時の job の上限）
- 1 回が使う組の数＝その置き場の最近の回で同時に動いた組の数の最大の中央値（CI の記録の jobs）。記録が無ければ workflow の段のいちばん広い幅、
  それも読めなければ 1（画面ありは ci.web_weight）。置き場の capacity より多くは数えない。これは出す前の見積もりで、
  回の組が動き始めたら、まだ終わっていない組の実の数だけ枠を持つ（take が渡す seen。終わった組の枠は返す）
- 流す CI は段の全部の CI だけ。置き場は並びの順に使い、空きを待っている回は先に待った回から出す
- 枠は置き場ごと・組ごとのファイルの鍵（flock）。別のプロセス・別のスレッドの回とも取り合える。待っている回・枠を持っている回は印のファイルを置く
"""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
import pathlib
import statistics
import time
import uuid

from common import Ctx


def targets(c: Ctx) -> list[dict]:
    """使う順の置き場（設定の並びの順）"""
    return list(c.ci_targets)


def capacity(c: Ctx) -> int:
    """置き場全部の組の数の合計"""
    return sum(t["capacity"] for t in c.ci_targets)


WAITING = ("queued", "waiting", "pending", "requested")   # GitHub の側で台を待っている回・組の様子


def started(view: dict) -> bool:
    """回の組が 1 つでも動き始めたか（それまでは GitHub の側で台を待っている）"""
    return view.get("status") not in WAITING and any((j.get("status") or "") not in WAITING for j in view.get("jobs") or [])


def waiting_runs(c: Ctx, t: dict) -> int:
    """置き場で、自分の出した回のうち GitHub の側で台を待っている回の数（枠を持つ回が take の seen で印に書く）。
    設定の容量は上限で、これが 1 つでもあれば実の空きは 0（2026-11-23：容量 60 と書いた置き場に出し過ぎ、もう片方が空いていた）。
    ほかの人の回・ci.pending_cancel_min より前から待つ回は数えない（2026-11-23：11-22 からの幽霊の queued 1 本で置き場ごと止まった）"""
    lim = float((c.cfg.get("ci") or {}).get("pending_cancel_min", 10)) * 60
    return sum(1 for e in marks(c, "held") if e.get("target") == t["name"] and e.get("waiting_since")
               and time.time() - float(e["waiting_since"]) < lim)


def peak_jobs(jobs: list[dict]) -> int:
    """1 回の中で同時に動いた組の数の最大（飛ばした組は数えない）。組は needs で段ごとに順に動くので、
    合計で数えると枠を何倍も使ったことになり、置き場が空いたまま出さなくなる（2026-11-22：合計 16 組と数えて 20 組の置き場に 2 回、実際は 2 組）"""
    ev = []
    for j in jobs:
        a, b = j.get("startedAt") or "", j.get("completedAt") or ""
        if j.get("conclusion") == "skipped" or not a or a.startswith("0001"):
            continue
        ev += [(a, 1), (b if b and not b.startswith("0001") else "9999", -1)]
    peak = cur = 0
    for _t, d in sorted(ev, key=lambda e: (e[0], e[1])):
        cur += d
        peak = max(peak, cur)
    return peak


def workflow_jobs(c: Ctx) -> int:
    """記録が無いときの見積もり：workflow の組を needs で段に並べ、いちばん幅の広い段の組の数（読めなければ 0）"""
    p = c.root / ".github" / "workflows" / (c.cfg.get("ci") or {}).get("workflow", "ci.yml")
    try:
        import yaml  # noqa: PLC0415
        jobs = (yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("jobs") or {}
    except Exception:   # noqa: BLE001  無い・読めない・形の崩れた workflow は数えない
        return 0
    level: dict = {}

    def lv(k: str, seen: tuple = ()) -> int:
        if k not in level:
            needs = (jobs.get(k) or {}).get("needs") or []
            needs = [needs] if isinstance(needs, str) else needs
            level[k] = 1 + max((lv(n, seen + (k,)) for n in needs if n in jobs and n not in seen), default=-1)
        return level[k]
    widths: dict = {}
    for k in jobs:
        widths[lv(k)] = widths.get(lv(k), 0) + 1
    return max(widths.values(), default=0)


def job_estimates(c: Ctx, last: int = 9) -> dict:
    """置き場ごと（と画面あり／なしごと）の、最近の回で同時に動いた組の数の最大の中央値：{(置き場, web): n, (置き場, None): n}"""
    d = c.root / ".ticket-flow" / "ci"
    seen: dict = {}
    for p in d.glob("*.json") if d.is_dir() else []:
        try:
            r = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(r, dict) and r.get("target") and int(r.get("jobs") or 0) > 0:
            for k in ((r["target"], bool(r.get("web"))), (r["target"], None)):
                seen.setdefault(k, []).append((r.get("at", ""), int(r["jobs"])))
    return {k: statistics.median(n for _a, n in sorted(v)[-last:]) for k, v in seen.items()}


def weight_of(c: Ctx, web: bool, target: dict | None = None, est: dict | None = None) -> int:
    """その回が置き場 target で使う組の数（置き場の capacity より多くは数えない）"""
    t = target or targets(c)[0]
    est = job_estimates(c) if est is None else est
    n = est.get((t["name"], bool(web))) or est.get((t["name"], None)) or workflow_jobs(c) \
        or (int((c.cfg.get("ci") or {}).get("web_weight", 2) or 1) if web else 1)
    return max(1, min(int(round(n)), t["capacity"]))


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def slots_dir(c: Ctx) -> pathlib.Path:
    return c.state_path.parent / "ci-slots"


def marks(c: Ctx, kind: str) -> list[dict]:
    """待っている回（wait）か、台を持っている回（held）の印。落ちたプロセスの印は消す"""
    d = slots_dir(c) / kind
    return _waiting(d) if d.is_dir() else []


def _waiting(wd: pathlib.Path) -> list[dict]:
    out = []
    for p in wd.glob("*.json"):
        try:
            e = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not _alive(int(e.get("pid", 0))):
            p.unlink(missing_ok=True)          # 落ちたプロセスの待ちの印は消す
            continue
        e["file"] = p.name
        out.append(e)
    return out


def load_ok(c: Ctx) -> bool:
    """この台の重さ（1 分の平均の負荷）が設定 ci.max_load 以下か（既定：コアの数）。超えている間は新しい CI を出さない。
    2026-11-19：同じ Mac で CI 3 本と手元の試験が重なり、負荷 17〜19（10 コア）で口の試験が時間切れ・画面の組が 70 分止まった"""
    try:
        lim = float(os.environ.get("TICKET_FLOW_MAX_LOAD") or (c.cfg.get("ci") or {}).get("max_load") or (os.cpu_count() or 4))
        return os.getloadavg()[0] <= lim
    except OSError:
        return True


@contextlib.contextmanager
def take(c: Ctx, web: bool = False, label: str = ""):
    """空きのある置き場で、組の枠を weight_of 個とる（とれるまで待つ）。置き場（weight つき）を渡し、抜けたら返す"""
    order = targets(c)
    est = job_estimates(c)
    ws = {t["name"]: weight_of(c, web, t, est) for t in order}
    d = slots_dir(c)
    wd = d / "wait"
    wd.mkdir(parents=True, exist_ok=True)
    me = wd / f"{os.getpid()}-{uuid.uuid4().hex[:8]}.json"
    me.write_text(json.dumps({"pid": os.getpid(), "since": time.time(), "label": label,
                              "weight": min(ws.values())}), encoding="utf-8")
    fhs = {}
    for t in order:
        (d / t["name"]).mkdir(parents=True, exist_ok=True)
        fhs[t["name"]] = [open(d / t["name"] / f"job-{i}.lock", "w") for i in range(t["capacity"])]
    held: list = []
    got: dict | None = None
    poll = max(float(os.environ.get("TICKET_FLOW_CI_POLL", "5")), 0.05)
    said = False
    try:
        while got is None:
            q = _waiting(wd)
            best = min(q, key=lambda e: e.get("since", 0.0), default=None)
            if (best is None or best["file"] == me.name) and load_ok(c):
                for t in order:
                    locks = fhs[t["name"]]
                    for fh in locks:
                        try:
                            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                            held.append(fh)
                        except OSError:
                            continue
                        if len(held) == ws[t["name"]]:
                            break
                    if len(held) == ws[t["name"]]:
                        got = t
                        break
                    for fh in held:
                        fcntl.flock(fh, fcntl.LOCK_UN)
                    held = []
            if got is not None:
                break
            if not said:
                print(f"CI の枠の空きを待つ（{label}・組 " + "・".join(f"{t['name']} {ws[t['name']]}/{t['capacity']}" for t in order)
                      + f"。先に待った回から出す・この Mac の負荷 {os.getloadavg()[0]:.1f}）", flush=True)
                said = True
            time.sleep(poll)
        me.unlink(missing_ok=True)
        hd = d / "held"
        hd.mkdir(parents=True, exist_ok=True)
        w = ws[got["name"]]
        mark = {"pid": os.getpid(), "label": label, "weight": w, "target": got["name"]}
        (hd / me.name).write_text(json.dumps(mark), encoding="utf-8")
        mine = fhs[got["name"]]

        def seen(view: dict) -> None:
            """回の今の様子で枠を持ち直す：組が動いたら、まだ終わっていない組の実の数だけ持つ（終わった組の枠は返す）"""
            jobs = [j for j in view.get("jobs") or [] if j.get("conclusion") != "skipped"]
            n = max(1, sum(j.get("status") != "completed" for j in jobs)) if jobs else len(held)   # 組がまだ無い：見積もりのまま
            before = dict(mark)
            if started(view):
                mark.pop("waiting_since", None)
            else:
                mark.setdefault("waiting_since", time.time())   # GitHub の側で台を待っている（waiting_runs が数える）
            while len(held) > n:
                fcntl.flock(held.pop(), fcntl.LOCK_UN)
            for fh in (f for f in mine if f not in held and len(held) < n):
                with contextlib.suppress(OSError):
                    fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    held.append(fh)
            mark["weight"] = len(held)
            if mark != before:
                (hd / me.name).write_text(json.dumps(mark), encoding="utf-8")
        yield {**got, "weight": w, "seen": seen}
    finally:
        me.unlink(missing_ok=True)
        (d / "held" / me.name).unlink(missing_ok=True)
        for hs in fhs.values():
            for fh in hs:
                fh.close()
