#!/usr/bin/env python3
"""CI の回を出して記録で判定する部品（references/design.md の §4・軸 A2・A4）。チケットごとの CI は流さない。

  ci.py trial [--adopt]  作った CI の形を、本線に入れる前にお試しのチケット 1 本で確かめる（trial.py）

段の CI（範囲の回 ci.stage_range_scope → 緑なら全部 scope=full）は stageq.full_ci が、ここの dispatch_and_wait・judge で流して照らす。
CI は GitHub Actions（自分の Mac の self-hosted runner）。workflow は workflow_dispatch で scope・baseを受け、
JUnit XML を 1 つの artifact（設定 ci.artifact）で出す（references/ci-contract.md）。
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import Ctx, FlowError, git, prior_changed  # noqa: E402


# 一時の失敗（問い合わせの上限・GitHub の 5xx・網の揺れ）。これで止めると、台が何時間も空いた
# （2026-11-22：同時 24 本の CI の聞き直しで 1 時間 5000 回の上限に当たり、25 本が止まったまま）
_TRANSIENT = ("rate limit", "abuse detection", "HTTP 500", "HTTP 502", "HTTP 503", "HTTP 504", "i/o timeout", "context deadline exceeded", "connection reset",
              "TLS handshake timeout", "could not resolve host")


def _rate_reset_wait() -> float:
    """問い合わせの上限が解けるまでの秒（分からなければ 60 秒）"""
    r = subprocess.run(["gh", "api", "rate_limit", "--jq", ".resources.core | [.remaining, .reset] | @tsv"],
                       capture_output=True, text=True)
    try:
        remaining, reset = (int(x) for x in r.stdout.split())
        return 5.0 if remaining > 0 else max(reset - time.time(), 0) + 5
    except ValueError:
        return 60.0


def gh(*args: str, check: bool = True, repo: str | None = None) -> subprocess.CompletedProcess:
    """gh を呼ぶ（repo を渡せばその置き場のリポジトリへ）。一時の失敗は待って同じ呼び出しを繰り返す
    （上限なら解ける時刻まで・ほかは 15 秒から倍に・合わせて 90 分まで）"""
    give_up, backoff = time.time() + 90 * 60, 15.0
    env = {**os.environ, "GH_REPO": repo} if repo else None
    while True:
        r = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
        err = (r.stderr or "") + ("" if r.returncode == 0 else r.stdout or "")
        if r.returncode == 0 or not any(k.lower() in err.lower() for k in _TRANSIENT) or time.time() > give_up:
            break
        wait = _rate_reset_wait() if "rate limit" in err.lower() or "abuse" in err.lower() else backoff
        backoff = min(backoff * 2, 300.0)
        print(f"GitHub が一時の失敗を返した（{err.strip()[:120]}）。{int(wait)} 秒待って同じ問い合わせを繰り返す", file=sys.stderr, flush=True)
        time.sleep(min(wait, max(give_up - time.time(), 1)))
    if check and r.returncode != 0:
        raise FlowError(f"gh {' '.join(args[:3])}：{(r.stderr or r.stdout).strip()[:400]}")
    return r


def removed_by(c: Ctx, owner: str, row: str, ref: str, peers: set[str]) -> str | None:
    """行が流れず、その行を外した記録が、行の持ち主か段の中で今作っている葉（peers）の md の「## 前からの試験を替えた所」にあるなら、
    その葉が外した（前からの試験を替えた所の決まりどおりの付け替え。2026-11-19：K-316 の行を後の K-317 が外した）。
    記録＝その節に、行 ID か、本線でその行を持つ試験のファイルを「替える」と書いた行。done の葉の md の字の一致では外さない（本当の赤を隠す）"""
    tdir = (c.cfg.get("tickets") or {}).get("dir", "tickets")
    pat = (c.cfg.get("tickets") or {}).get("file", "{id}.md")
    r = subprocess.run(["git", "-C", str(c.root), "grep", "-l", "-F", "-e", row, "-e", row.replace("-", "_"), c.mainline, "--"],
                       capture_output=True, text=True)
    files = {x.split(":", 1)[-1] for x in r.stdout.split() if not x.split(":", 1)[-1].startswith(tdir + "/")}
    for p in sorted(peers | {owner}):
        md = subprocess.run(["git", "-C", str(c.root), "show", f"{ref}:{tdir}/{pat.replace('{id}', p)}"], capture_output=True, text=True).stdout
        if any(prior_changed(c, md, x) for x in (row, *files)):
            return p
    return None


def drop_removed(c: Ctx, owner: str, rows: dict, ref: str, peers: set[str]) -> dict:
    """流れていない行のうち、持ち主か段の葉が外した行を removed:<そのチケット> にした写しを返す"""
    out = dict(rows)
    for rid, v in rows.items():
        by = removed_by(c, owner, rid, ref, peers) if v == "missing" else None
        if by:
            out[rid] = f"removed:{by}"
            print(f"{owner}：{rid} は流れず、{by} の「前からの試験を替えた所」が外したと書いている。赤にしない")
    return out


def _has_id(name: str, rid: str) -> bool:
    """名前が行 ID を語として含む（K1-API-01 は K1-API-010 に当てない）"""
    return re.search(rf"(?<![0-9A-Za-z]){re.escape(rid)}(?![0-9A-Za-z])", name) is not None


def judge(junit_dir: pathlib.Path, rows: list[str]) -> tuple[dict, list[str], list[str]]:
    """JUnit の記録だけで行ごとに判定する（A2）。行 ID を名前に含む testcase が 1 つも無い行は「流れていない」。
    3 つ目は、どの行にも当たらない落ちた testcase（行の外の赤・赤は全部まとめて返すため）"""
    cases = []
    for f in junit_dir.rglob("*.xml"):
        try:
            root = ET.parse(f).getroot()
        except ET.ParseError as e:
            raise FlowError(f"JUnit の記録 {f.name} が読めない：{e}")
        for tc in root.iter("testcase"):
            name = f"{tc.get('classname', '')} {tc.get('name', '')}"
            bad = next((ch.tag for ch in tc if ch.tag in ("failure", "error", "skipped")), None)
            cases.append((name, bad))
    if not cases:
        # 記録が取れない（取り寄せの失敗・workflow が記録を出していない）：行の赤ではない。呼ぶ側は葉を戻さず、CI の回の失敗にする
        raise FlowError("JUnit の記録に testcase が 1 つも無い（取り寄せに失敗したか、workflow が記録を出していない）")
    out, probs = {}, []
    for r in rows:
        # 行 ID は試験の名前に入れる。名前に - を使えない言語（Python など）は _ で書くので、どちらでも当てる
        alt = r.replace("-", "_")
        hit = [bad for name, bad in cases if _has_id(name, r) or _has_id(name, alt)]
        if not hit:
            out[r] = "missing"
            probs.append(f"{r}：流れていない")
        elif any(hit):
            out[r] = next(b for b in hit if b)
            probs.append(f"{r}：{out[r]}")
        else:
            out[r] = "pass"
    alts = [(r, r.replace("-", "_")) for r in rows]
    outside = [f"{name.strip()}：{bad}" for name, bad in cases if bad in ("failure", "error")
               and not any(_has_id(name, r) or _has_id(name, a) for r, a in alts)]
    return out, probs, outside


def web_rows(c: Ctx, t: dict, sha: str) -> list[str]:
    """葉の画面の行（画面・ブラウザの試験・見た目の突き合わせ）：行 ID が ci.web_rows に当たる行と、画面の試験のファイル（ci.web_tests）に
    名前が出てくる行（starting.has_screen と同じ物差し）"""
    ci = c.cfg.get("ci") or {}
    rx = re.compile(ci.get("web_rows") or r"-UI-")
    out = {r for r in t.get("rows") or [] if rx.search(r)}
    for f in [f for f in t.get("tests") or [] if ci.get("web_tests") and re.search(ci["web_tests"], f)]:
        body = subprocess.run(["git", "-C", str(c.root), "show", f"{sha}:{f}"], capture_output=True, text=True, errors="replace").stdout
        out |= {r for r in t.get("rows") or [] if r in body or r.replace("-", "_") in body}
    return sorted(out)


def web_gap(rows: dict, web: list[str]) -> list[str]:
    """画面の行があるのに 1 つも記録に無い回（範囲の回も全部の回も）：画面・ブラウザの組が流れていないか、組み立てが落ちて飛んだ。
    行の赤ではない（葉は戻さない）：欠けた回として止める"""
    if web and all(rows.get(r, "missing") == "missing" for r in web):
        return [f"段の葉の画面の行 {len(web)} 本が記録に 1 つも無い（画面・ブラウザの組が流れていないか、組み立てが落ちて画面の試験が飛んだ）：{', '.join(web[:6])}"]
    return []


def record_gaps(c: Ctx, junit_dir: pathlib.Path, outside: list[str]) -> list[str]:
    """段の全部の CI の記録が欠けた訳（空なら照らしてよい・A2：欠けた記録で行を「流れていない」にしない）。testcase 0 は judge が止める。
    ここは一部が欠けた回：設定 ci.record_parts（記録に必ず在る部分・artifact の中の道の正規表現）に当たり testcase を持つファイルが無い
    （記録を作る組が落ちた・2026-11-30 v1.0.2 で画面のまとめの組が落ち、53 行を葉の赤にした）と、台の赤の testcase（ci.infra_testcase）"""
    ci = c.cfg.get("ci") or {}
    have = [p.relative_to(junit_dir).as_posix() for p in junit_dir.rglob("*.xml") if next(ET.parse(p).getroot().iter("testcase"), None) is not None]
    import decided  # noqa: PLC0415  設定が無ければ黙って部分を見ないに倒さない（R-032）
    parts = ci.get("record_parts") or [] if decided.need(c, "R-032") else []
    gaps = [f"記録の部分 {rx} が無い（その記録を作る組が落ちたか、出していない）" for rx in parts if not any(re.search(rx, h) for h in have)]
    infra = ci.get("infra_testcase")
    return gaps + [f"台の赤の testcase：{x}" for x in outside if infra and re.search(infra, x)][:5]


def dispatch_and_wait(c: Ctx, ref: str, sha: str, fields: dict, web: bool = False,
                      pushes: list | tuple = ()) -> tuple[dict, pathlib.Path]:
    """CI の回は、空きのある置き場（ci.targets）に、組の枠の空きの分だけ出す（ci_slots.py）。とれた置き場の remote へ
    pushes（[(版, 枝)]）を上げ、その置き場の repo へ回を出す。返す view には、流した置き場（target）と組の数（jobs）が入る"""
    import ci_slots  # noqa: PLC0415
    with ci_slots.take(c, web=web, label=f"{fields.get('ticket') or fields.get('scope')}@{ref}") as tg:
        ci = c.cfg.get("ci") or {}
        left = {Pending: int(ci.get("pending_retries", 2)), Lost: int(ci.get("lost_retries", 2))}
        n = 0
        while True:
            # 上げる枝には版の印を付ける（t/<ID>-<sha8>）：GitHub の concurrency の席は枝の名前ごとで、同じ名前の古い回に捕まると
            # 新しい回が pending のまま動かない（2026-11-23）。出し直すときは名前も変える
            run_ref = f"{ref}-{sha[:8]}" + (f"-r{n}" if n else "") if any(d == ref for _s, d in pushes) else ref
            for src, dst in pushes:
                git(c.root, "push", "-q", "--force", tg["remote"], f"{src}:refs/heads/{run_ref if dst == ref else dst}")
            try:
                view, d = _dispatch_and_wait(c, run_ref, sha, fields, repo=tg.get("repo"), on_view=tg["seen"],
                                             redo_lost=left[Lost] > 0)
            except (Pending, Lost) as e:
                if left[type(e)] <= 0:
                    raise FlowError(f"{e}。出し直しても同じだった（{ref}）。GitHub の concurrency の席と台（vm.py status）を見る") from e
                left[type(e)], n = left[type(e)] - 1, n + 1
                print(f"{e}。新しい回で出し直す（残り {left[type(e)]} 回）", flush=True)
                continue
            return {**view, "target": tg["name"], "jobs_used": ci_slots.peak_jobs(view.get("jobs") or [])}, d


class Pending(FlowError):
    """回が pending（組 0）のまま ci.pending_cancel_min を超えた：取り消したので出し直す"""


class Lost(FlowError):
    """台が途中で消えた組（落ちた段が無いのに組が失敗）があった：試験の結果ではないので、新しい回で出し直す。
    回の流し直し（gh run rerun）はしない：GITHUB_RUN_ATTEMPT などの値が変わり、その値を使う試験が落ちる（2026-11-29）。
    落ちた組だけ（--failed）にもしない：通った組の行が記録に入らない（2026-11-22 K-622）"""


def _runs_of(wf: str, sha: str, repo: str | None = None) -> list[dict]:
    """この workflow を手で動かした回のうち、版 sha の回（空き待ち queued も出る。--branch では空き待ちの回が出ないことがある）"""
    return json.loads(gh("run", "list", "--workflow", wf, "--commit", sha, "--event", "workflow_dispatch", "--limit", "20",
                         "--json", "databaseId,status,url", repo=repo).stdout or "[]")


def _dispatch_and_wait(c: Ctx, ref: str, sha: str, fields: dict, repo: str | None = None, on_view=None,
                       redo_lost: bool = False) -> tuple[dict, pathlib.Path]:
    """on_view(view)：聞き直すたびに回の様子を枠（ci_slots.take）に渡す（持つ枠を、まだ終わっていない組の実の数にする）。
    redo_lost：台が途中で消えた組があれば Lost を上げる（呼ぶ側が新しい回で出し直す）"""
    import ci_slots  # noqa: PLC0415
    wf = c.cfg["ci"]["workflow"]
    names = c.cfg["ci"]["inputs"]
    seen = {r["databaseId"] for r in _runs_of(wf, sha, repo)}
    args = ["workflow", "run", wf, "--ref", ref]
    for k, v in fields.items():
        args += ["-f", f"{names.get(k, k)}={v}"]
    t0 = time.time()
    gh(*args, repo=repo)
    # GitHub に聞きに行く間隔。5 秒だと同時に 7 本の CI で 1 時間 5000 回の上限に当たり、
    # 結果が取れずに止まった（2026-11-17）。既定は 30 秒（試験は環境の値で短くする）
    poll = float(os.environ.get("TICKET_FLOW_CI_POLL", "30"))
    limit = time.time() + int(c.cfg["ci"]["timeout_min"]) * 60
    stall = float((c.cfg.get("ci") or {}).get("stall_min", 30)) * 60
    # 出した回を版で見つけ、自分で聞き直して終わりを待つ（gh run watch は GitHub の答えの揺れで途中で抜ける・2026-11-18）。
    # 聞くたびに、1 つの段が stall_min を超えて動いていないかを見る。超えたら回を止めて、止まった組と段を名指しする
    # （2026-11-19：K-326 の CI の 1 段が 1 時間動かず、全体の時間切れ 60 分まで誰も気づかなかった）
    view: dict = {}
    rid = ""
    started = False
    while time.time() < limit:
        if not rid:
            run = next((r for r in _runs_of(wf, sha, repo) if r["databaseId"] not in seen), None)
            if run:
                rid = str(run["databaseId"])
                print(f"CI を流している：{run.get('url', rid)}", flush=True)
        r = gh("run", "view", rid, "--json", "status,conclusion,url,headSha,jobs", check=False, repo=repo) if rid else None
        if r and r.returncode == 0 and r.stdout.strip():
            view = json.loads(r.stdout)
            if on_view:
                on_view(view)
            # 台の空きを待っている間（queued・組がまだ 1 つも動いていない）は時間切れに数えない。
            # 数えると、台の側で待たされただけの回が 60 分で止まり、空きを埋める役がその版を出し直さない（2026-11-22 K-424）
            if not started and ci_slots.started(view):
                started = True
                limit = time.time() + int(c.cfg["ci"]["timeout_min"]) * 60
            elif view.get("status") == "pending" and not view.get("jobs") and \
                    time.time() - t0 >= float((c.cfg.get("ci") or {}).get("pending_cancel_min", 10)) * 60:
                gh("run", "cancel", rid, check=False, repo=repo)   # 台待ち（queued）ではなく席待ち（pending・組 0）：捕まっている
                raise Pending(f"CI の回が pending（組 0）のまま動かない（{view.get('url', rid)}）")
            elif not started:   # 待つのは ci.queue_wait_min（既定 360 分）まで
                limit = max(limit, min(time.time() + 60, t0 + float((c.cfg.get("ci") or {}).get("queue_wait_min", 360)) * 60))
            if view.get("status") == "completed":
                lost = lost_jobs(view.get("jobs") or [])
                if lost and redo_lost:
                    raise Lost(f"台が途中で消えた組があった（{'・'.join(lost)}・{view.get('url', rid)}）")
                break
            stuck = stalled_steps(view.get("jobs") or [], stall)
            if stuck:
                gh("run", "cancel", rid, check=False, repo=repo)
                raise FlowError(f"CI の段が {int(stall // 60)} 分を超えて終わらない（止まったと見て回を止めた・{view.get('url', rid)}）："
                                + " ／ ".join(stuck) + "。台の様子（vm.py status）を見てから、同じ命令で流し直す。"
                                "毎回同じ段で止まるなら、その検査を直すチケットを切る（設定 ci.stall_min）")
        time.sleep(max(poll_gap(c, poll), 1))
    if not rid:
        raise FlowError(f"流した CI が {int(c.cfg['ci']['timeout_min'])} 分で見つからない（{wf}・{ref}・{sha[:8]}）。runner が動いているか setup.py check で確かめる")
    if view.get("status") != "completed":
        raise FlowError(f"CI が {int(c.cfg['ci']['timeout_min'])} 分で終わらなかった（{view.get('url', rid)}）。走っている回は判定しない")
    view["run_seconds"] = round(time.time() - t0)   # 台を待った時間を入れない（plan.py の見込みはこれの中央値）
    d = pathlib.Path(tempfile.mkdtemp(prefix="tf-junit-"))
    dl = gh("run", "download", rid, "-n", c.cfg["ci"]["artifact"], "-D", str(d), check=False, repo=repo)
    if dl.returncode != 0:   # 記録の取り寄せの失敗は行の赤ではない（呼ぶ側が CI の回の失敗にする）
        view["download_error"] = (dl.stderr or dl.stdout or "").strip()[:300] or f"終わりの番号 {dl.returncode}"
    return view, d


def poll_gap(c: Ctx, poll: float) -> float:
    """聞き直す間隔。同時に待っている回の数で、1 時間に聞く回数の予算（ci.api_budget_per_hour・既定 2000。
    GitHub の上限は 1 時間 5000 回で、出す・取り寄せる・ほかの道具の分を残す）を分け合う。
    回が増えるほど 1 回あたりは間を空ける（2026-11-22：40 回が 30 秒ごとに聞いて、上限に 2 回当たった）"""
    if os.environ.get("TICKET_FLOW_CI_POLL"):
        return poll                      # 試験は環境の値のまま
    import ci_slots  # noqa: PLC0415
    budget = float((c.cfg.get("ci") or {}).get("api_budget_per_hour", 2000) or 2000)
    n = max(1, len(ci_slots.marks(c, "held")))
    return max(poll, n * 3600.0 / budget)


def failed_steps(jobs: list[dict]) -> list[str]:
    """落ちた段：「組 › 段」（型・検査など JUnit に出ない赤も、ここには出る）"""
    return [f"{j.get('name') or '?'} › {s.get('name') or '?'}" for j in jobs for s in j.get("steps") or [] if s.get("conclusion") == "failure"]


def skipped_jobs(jobs: list[dict]) -> list[str]:
    """飛ばされた組（前の組の赤で流れていない：赤が後の回で順に出る元・2026-12-05 代表「隠れた赤を後から出さない」）"""
    return [j.get("name") or "?" for j in jobs if j.get("conclusion") == "skipped"]


def lost_jobs(jobs: list[dict]) -> list[str]:
    """失敗した組のうち、落ちた段が 1 つも無い物（台が応答しなくなって組ごと消えた。試験の赤ではない）"""
    return [j.get("name") or "?" for j in jobs
            if j.get("conclusion") == "failure" and not any(s.get("conclusion") == "failure" for s in j.get("steps") or [])]


def stalled_steps(jobs: list[dict], limit_s: float, now_ts: float | None = None) -> list[str]:
    """走っている組の、走っている段のうち limit_s 秒を超えて動いている物：「組 › 段（N 分）」"""
    import datetime as _dt  # noqa: PLC0415
    now_ts = now_ts if now_ts is not None else time.time()
    out = []
    for j in jobs:
        if j.get("status") != "in_progress":
            continue
        for st in j.get("steps") or []:
            t = st.get("startedAt") or ""
            if st.get("status") == "in_progress" and t and not t.startswith("0001"):
                age = now_ts - _dt.datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp()
                if age > limit_s:
                    out.append(f"{j.get('name')} › {st.get('name')}（{int(age // 60)} 分）")
    return out


def takes(c: Ctx, sha: str, *keys: str) -> bool:
    """設定 ci.inputs に keys が在り、流す版の workflow がその入力を持つか（枝ごとに workflow の版が違う。持たない版に渡すと GitHub が回を受けない）"""
    names = c.cfg["ci"].get("inputs") or {}
    text = subprocess.run(["git", "-C", str(c.root), "show", f"{sha}:.github/workflows/{c.cfg['ci']['workflow']}"],
                          capture_output=True, text=True).stdout
    return all(k in names and re.search(rf"^\s+{re.escape(names[k])}\s*:", text, re.M) for k in keys)


def secret_scan(c: Ctx, rng: str) -> None:
    """上げる前に、コミットの範囲 rng の秘密を探す（gitleaks があれば）。見つかったら上げない"""
    if not shutil.which("gitleaks"):
        print("注意：gitleaks が無いので、上げる前の秘密の検査を飛ばした（setup.py check が知らせる）")
        return
    r = subprocess.run(["gitleaks", "git", "--no-banner", "--redact", "--log-opts", rng, str(c.root)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise FlowError(f"上げる前の秘密の検査で見つかった（gitleaks）。上げない：{(r.stdout + r.stderr)[-400:]}")


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    tr = sub.add_parser("trial")   # 作った CI の形を、本線に入れる前にお試しのチケット 1 本で確かめる（trial.py）
    tr.add_argument("--adopt", action="store_true", help="緑なら、確かめたのと同じ CI のファイルを本線に入れて上げる")
    a = ap.parse_args()
    try:
        from trial import run_trial  # noqa: PLC0415
        return run_trial(Ctx("."), adopt=a.adopt)
    except FlowError as e:
        print(f"止めた — {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
