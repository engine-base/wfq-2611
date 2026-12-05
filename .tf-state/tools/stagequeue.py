#!/usr/bin/env python3
"""段の列（merge.py --queue）を GitHub の台で回す PM の手の形（PM11 12-05・代表「列も GitHub の台で・この Mac では流さない」）。
スキルの側の形（stage.queue_on: ci）は tf-gate-unify が別に作っている。

  手元：
    stagequeue.py push [--stage v1.0.4] [--dry-run]   台に載せる枝 sq/<8 桁> を作って置き場 wfq（ci.targets の queue: true）へ上げる。
                                                    葉の枝 t/K-*・c/*・i/*・本線も同じ置き場へ上げる。手元では重い物を流さない
    stagequeue.py read [--name sq/<8 桁>]            回の終わりを待ち、artifact stagequeue-state を取り、状態を手元に当て、
                                                    台で動いた枝を早送りだけで手元に進める（早送りでなければ止める）
  台（stagequeue.yml から）：
    stagequeue.py prep --stage v1.0.4               枝をローカルに置き、葉の作業場所（11_tickets だけ）を作る
    stagequeue.py collect                           動いた枝を置き場に上げ、状態と控えを sq-out/ に集める
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time

SKILL = pathlib.Path.home() / ".claude/skills/ticket-flow/scripts"
sys.path.insert(0, str(SKILL))
from common import Ctx, FlowError, git  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
WF = ROOT / ".ticket-flow/ci/stagequeue.yml"
STATE_FILES = ("state.json", "local.yaml", "drift.md", "entries.jsonl", "clashes.jsonl", "resolutions.json",
               "pm-call-state.json", "pm-call.jsonl", "decider-answers.pending.jsonl")
ENV = {**os.environ, "TICKET_FLOW_MERGE": "1"}


def log(msg: str) -> None:
    print(msg, flush=True)
    p = ROOT / ".ticket-flow/out/v1.0.4/gq-log.md"
    if not p.parent.is_dir():
        return
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(f"- {time.strftime('%H:%M')} {msg}\n")


def queue_target(c: Ctx) -> dict:
    t = next((t for t in c.ci_targets if t.get("queue")), None)
    if not t:
        raise FlowError("ci.targets に queue: true の置き場が無い（local.yaml）")
    return t


def sq_dir(name: str) -> pathlib.Path:
    return ROOT / ".ticket-flow/out/v1.0.4/sq" / name.replace("/", "-")


def heads(root: pathlib.Path) -> dict[str, str]:
    return dict(line.rsplit(" ", 1) for line in
                git(root, "for-each-ref", "--format=%(refname:strip=2) %(objectname)", "refs/heads/").splitlines())


# ── 手元：出す ──
def branches_to_send(c: Ctx) -> list[str]:
    st = c.load()
    have = heads(c.root)
    want = {c.mainline} | {b for b in have if b.startswith(("c/", "i/"))}
    for y in st["tickets"].values():
        b = y.get("branch")
        if b and y.get("stage") != "done" and b in have:
            want.add(b)
    return sorted(want)


def cmd_push(c: Ctx, a) -> None:
    import cutstage  # noqa: PLC0415  スキルの写しは切る段の台の枝と同じ物
    put: dict[str, bytes] = dict(cutstage.skill_files(c))
    sd = c.state_path.parent
    for n in STATE_FILES:
        if (sd / n).is_file():
            put[f".tf-state/{n}"] = (sd / n).read_bytes()
    for p in sorted((sd / "tools").glob("*")):
        if p.is_file():
            put[f".tf-state/tools/{p.name}"] = p.read_bytes()
    for p in sorted((sd / "ci").glob("*.json")):
        put[f".tf-state/ci/{p.name}"] = p.read_bytes()
    for f in (c.cfg.get("cut") or {}).get("ci_root_files") or []:
        if (c.root / f).is_file():
            put[f".tf-root/{f}"] = (c.root / f).read_bytes()
    put[".github/workflows/stagequeue.yml"] = WF.read_bytes()
    put[".tf-ci/stage.txt"] = (a.stage + "\n").encode()
    base = c.mainline
    with tempfile.TemporaryDirectory() as d:
        env = {**ENV, "GIT_INDEX_FILE": str(pathlib.Path(d) / "index")}

        def run(*args, inp=None):
            return subprocess.run(["git", "-C", str(c.root), *args], env=env, input=inp, capture_output=True, check=True).stdout.decode().strip()
        run("read-tree", base)
        for path, body in put.items():
            run("update-index", "--add", "--cacheinfo", f"100644,{run('hash-object', '-w', '--stdin', inp=body)},{path}")
        sha = run("commit-tree", run("write-tree"), "-p", base, "-m", f"台の段の列（{a.stage}）")
    name = f"sq/{sha[:8]}"
    t = queue_target(c)
    sends = branches_to_send(c)
    out = sq_dir(name)
    out.mkdir(parents=True, exist_ok=True)
    (out / "state.sent.json").write_bytes(put[".tf-state/state.json"])
    meta = {"name": name, "sha": sha, "stage": a.stage, "remote": t["remote"], "repo": t["repo"], "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "sent": {b: git(c.root, "rev-parse", b) for b in sends}, "dry_run": a.dry_run}
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"台の枝 {name}（{sha[:10]}・ファイル {len(put)}・枝 {len(sends)} 本：本線・c/{a.stage}・i/{a.stage}・係と他の段 {sum(b.startswith(('c/', 'i/')) for b in sends)}・葉 {sum(b.startswith('t/') for b in sends)} 本）を作った"
        + ("（dry-run：上げない）" if a.dry_run else f"。{t['remote']}（{t['repo']}）へ上げる"))
    if a.dry_run:
        print(json.dumps({"files": len(put), "top": sorted({p.split('/')[0] for p in put}), "branches": len(sends)}, ensure_ascii=False))
        return
    refs = [f"refs/heads/{b}:refs/heads/{b}" for b in sends]
    for i in range(0, len(refs), 150):                 # 葉・段・本線の枝を先に上げる（一度に上げる参照を区切る）
        r = subprocess.run(["git", "-C", str(c.root), "push", "-q", "--force", t["remote"], *refs[i:i + 150]], capture_output=True, text=True, env=ENV)
        if r.returncode != 0:
            raise FlowError(f"{t['remote']} に枝を上げられない：{(r.stderr or r.stdout).strip()[-400:]}")
    r = subprocess.run(["git", "-C", str(c.root), "push", "-q", "--force", t["remote"], f"{sha}:refs/heads/{name}"], capture_output=True, text=True, env=ENV)
    if r.returncode != 0:                              # 台の枝は最後（workflow は sq/** の push で動く）
        raise FlowError(f"{t['remote']} に {name} を上げられない：{(r.stderr or r.stdout).strip()[-400:]}")
    log(f"{name} を上げた（https://github.com/{t['repo']}/actions/workflows/stagequeue.yml）")


# ── 台：下ごしらえ ──
def cmd_prep(c: Ctx, a) -> None:
    import stageq  # noqa: PLC0415
    me = git(c.root, "rev-parse", "--abbrev-ref", "HEAD")
    for line in git(c.root, "for-each-ref", "--format=%(refname:strip=3) %(objectname)", "refs/remotes/origin/").splitlines():
        b, sha = line.rsplit(" ", 1)
        if b == "HEAD" or b.startswith("sq/") or b == me:
            continue
        subprocess.run(["git", "-C", str(c.root), "update-ref", f"refs/heads/{b}", sha], check=True)
    st = c.load()
    cut = f"c/{a.stage}"
    full, sparse = [], []
    for tid, y in st["tickets"].items():
        wt, b = y.get("worktree"), y.get("branch")
        if not wt or not b or y.get("stage") == "done" or pathlib.Path(wt).exists():
            continue
        if subprocess.run(["git", "-C", str(c.root), "rev-parse", "-q", "--verify", f"refs/heads/{b}"], capture_output=True).returncode:
            continue
        if y.get("stage") == "merge" and stageq.stage_of(tid, y) == cut and not stageq.ready(c, tid, y, cut):
            git(c.root, "worktree", "add", "-q", wt, b)            # まだ段の枝に入っていない葉：関門が中を見るので全部
            full.append(tid)
        else:
            git(c.root, "worktree", "add", "-q", "--no-checkout", wt, b)   # チケットの md を読むだけ
            git(pathlib.Path(wt), "sparse-checkout", "set", "--no-cone", "/11_tickets/")
            git(pathlib.Path(wt), "read-tree", "-mu", "HEAD")
            sparse.append(tid)
    out = c.root / "sq-out"
    out.mkdir(exist_ok=True)
    (out / "before.json").write_text(json.dumps(heads(c.root), ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "t0").write_text(str(time.time()), encoding="utf-8")
    print(f"作業場所：全部 {len(full)}（{' '.join(full)}）・md だけ {len(sparse)}")


# ── 台：集める ──
def cmd_collect(c: Ctx, a) -> None:
    out = c.root / "sq-out"
    before = json.loads((out / "before.json").read_text(encoding="utf-8"))
    t0 = float((out / "t0").read_text())
    now = heads(c.root)
    moved = {b: {"before": before.get(b), "after": s} for b, s in now.items() if before.get(b) != s and not b.startswith("sq/")}
    gone = sorted(b for b in before if b not in now)
    pushed, failed = [], {}
    for b, v in moved.items():
        r = subprocess.run(["git", "-C", str(c.root), "push", "-q", "--force", "origin", f"{v['after']}:refs/heads/{b}"], capture_output=True, text=True)
        if r.returncode == 0:
            pushed.append(b)
        else:
            failed[b] = (r.stderr or r.stdout).strip()[-300:]
    (out / "moved.json").write_text(json.dumps({"moved": moved, "gone": gone, "pushed": pushed, "push_failed": failed},
                                               ensure_ascii=False, indent=1), encoding="utf-8")
    sd = c.state_path.parent
    keep = out / "tf"
    for p in sd.rglob("*"):
        rel = p.relative_to(sd)
        if not p.is_file() or rel.parts[0] in ("wt", "tools", "ci-slots") or p.name.endswith((".lock", ".fifo")):
            continue
        if p.stat().st_mtime >= t0 or rel.as_posix() == "state.json":
            dst = keep / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dst)
    print(json.dumps({"moved": {b: f"{(v['before'] or '-')[:10]}→{v['after'][:10]}" for b, v in moved.items()}, "gone": gone, "push_failed": failed},
                     ensure_ascii=False, indent=1))


# ── 手元：読む ──
def find_run(repo: str, name: str) -> dict | None:
    r = subprocess.run(["gh", "run", "list", "-R", repo, "--workflow", "stagequeue.yml", "--branch", name, "--limit", "5",
                        "--json", "databaseId,status,conclusion,url,headSha"], capture_output=True, text=True)
    runs = json.loads(r.stdout or "[]") if r.returncode == 0 else []
    return runs[0] if runs else None


def merge3(base, mine, theirs, path="", notes=None):
    """状態の 3 方向：手元が出した後に変わっていなければ台の物・台が変えていなければ手元・両方が変えたら手元を残して控える"""
    if theirs == base or mine == theirs:
        return mine
    if mine == base:
        return theirs
    if isinstance(base, dict) and isinstance(mine, dict) and isinstance(theirs, dict):
        out = {}
        for k in list(mine.keys()) + [k for k in theirs if k not in mine]:
            if k not in mine:
                if k not in base:
                    out[k] = theirs[k]              # 台が足した（手元が消した物は戻さない）
            elif k not in theirs:
                if not (k in base and mine[k] == base[k]):
                    out[k] = mine[k]                # 台が消した物は、手元が変えていなければ消す
            else:
                out[k] = merge3(base.get(k), mine[k], theirs[k], f"{path}/{k}", notes)
        return out
    if isinstance(base, list) and isinstance(mine, list) and isinstance(theirs, list) and mine[:len(base)] == base and theirs[:len(base)] == base:
        return mine + theirs[len(base):]           # 足されるだけの並び（log・history）
    if notes is not None:
        notes.append(path)
    return mine


def cmd_read(c: Ctx, a) -> None:
    root = ROOT / ".ticket-flow/out/v1.0.4/sq"
    name = a.name or json.loads(max(root.glob("*/meta.json"), key=lambda p: p.stat().st_mtime).read_text())["name"]
    d = sq_dir(name)
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    repo = meta["repo"]
    run = None
    deadline = time.time() + a.wait_min * 60
    while time.time() < deadline:
        run = find_run(repo, name)
        if run and run["status"] == "completed":
            break
        time.sleep(30)
    if not run or run["status"] != "completed":
        raise FlowError(f"{name} の回が {a.wait_min} 分で終わらない（{(run or {}).get('url', '回がまだ無い')}）")
    log(f"{name} の回が終わった：{run['conclusion']}（{run['url']}）")
    got = d / "got"
    shutil.rmtree(got, ignore_errors=True)
    r = subprocess.run(["gh", "run", "download", str(run["databaseId"]), "-R", repo, "-n", "stagequeue-state", "-D", str(got)], capture_output=True, text=True)
    if r.returncode != 0:
        raise FlowError(f"artifact stagequeue-state を取れない：{r.stderr.strip()[-300:]}")
    mv = json.loads((got / "moved.json").read_text(encoding="utf-8"))
    tf = got / "tf"
    # 1. 状態
    base = json.loads((d / "state.sent.json").read_text(encoding="utf-8"))
    theirs = json.loads((tf / "state.json").read_text(encoding="utf-8"))
    notes: list[str] = []
    if theirs == base:
        log("台の状態は出した時と同じ（当てる物なし）")
    else:
        with c.locked() as st:
            changed_local = sorted(t for t in st["tickets"] if st["tickets"][t] != base["tickets"].get(t))
            merged = merge3(base, json.loads(json.dumps(st)), theirs, "", notes)
            st.clear()
            st.update(merged)
        took = sorted(t for t in theirs["tickets"] if theirs["tickets"][t] != base["tickets"].get(t))
        other = sorted(k for k in theirs if k != "tickets" and theirs.get(k) != base.get(k))
        log(f"台の状態を当てた：台で変わった葉 {len(took)}（{' '.join(took[:30])}）・葉の外の鍵 {' '.join(other)}・出した後に手元で変わった葉 {len(changed_local)}"
            + (f"・両方で変わった所は手元を残した {len(notes)}（{' '.join(notes[:15])}）" if notes else "・両方で変わった所なし"))
    # 2. 控え（無い物は置く・jsonl は無い行を足す・ほかは手元を残す）
    sd = c.state_path.parent
    kept = []
    for p in tf.rglob("*"):
        rel = p.relative_to(tf)
        if not p.is_file() or rel.as_posix() == "state.json":
            continue
        dst = sd / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dst)
        elif p.suffix == ".jsonl":
            have = set(dst.read_text(encoding="utf-8").splitlines())
            extra = [ln for ln in p.read_text(encoding="utf-8").splitlines() if ln and ln not in have]
            with open(dst, "a", encoding="utf-8") as fh:
                fh.writelines(ln + "\n" for ln in extra)
        elif dst.read_bytes() != p.read_bytes():
            kept.append(rel.as_posix())
    if kept:
        log(f"台の控えで手元と違う物は手元を残した：{' '.join(kept[:20])}")
    # 3. 枝（早送りだけ）
    if mv.get("push_failed"):
        log(f"止めた — 台で動いた枝を置き場に上げられなかった：{mv['push_failed']}")
    busy = {}
    for blk in git(c.root, "worktree", "list", "--porcelain").split("\n\n"):
        kv = dict(ln.split(" ", 1) for ln in blk.splitlines() if " " in ln)
        if kv.get("branch", "").startswith("refs/heads/"):
            busy[kv["branch"][11:]] = kv.get("worktree")
    stops = []
    for b, v in mv["moved"].items():
        if b in (mv.get("push_failed") or {}):
            continue
        if b.startswith("t/") and not a.leaves:
            stops.append(f"{b}：葉の枝は手元を動かさない（台で {v['after'][:10]}）")
            continue
        subprocess.run(["git", "-C", str(c.root), "fetch", "-q", meta["remote"], f"+refs/heads/{b}:refs/remotes/{meta['remote']}/{b}"], check=True, env=ENV)
        cur = git(c.root, "rev-parse", "-q", "--verify", f"refs/heads/{b}", check=False)
        if cur == v["after"]:
            continue
        if b == c.mainline:
            stops.append(f"{b}：本線が台で動いた（{v['after'][:10]}）。手元は動かさない・PM が見る")
        elif cur and subprocess.run(["git", "-C", str(c.root), "merge-base", "--is-ancestor", cur, v["after"]]).returncode:
            stops.append(f"{b}：早送りにならない（手元 {cur[:10]}・台 {v['after'][:10]}）")
        elif b in busy:
            stops.append(f"{b}：作業場所 {busy[b]} が開いている（手元 {cur[:10] if cur else '-'} → 台 {v['after'][:10]}）。PM が見る")
        else:
            subprocess.run(["git", "-C", str(c.root), "update-ref", f"refs/heads/{b}", v["after"], cur or ""], check=True, env=ENV)
            log(f"{b} を早送りした：{(cur or '-')[:10]} → {v['after'][:10]}")
    if mv.get("gone"):
        log(f"台で消えた枝（手元は消さない）：{' '.join(mv['gone'][:20])}")
    for s in stops:
        log(f"止めた — {s}")
    if any("早送りにならない" in s or "本線" in s for s in stops):
        raise FlowError("早送りにならない枝がある（PM に返す）")


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("push")
    p.add_argument("--stage", default="v1.0.4")
    p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("prep")
    p.add_argument("--stage", default="v1.0.4")
    sub.add_parser("collect")
    p = sub.add_parser("read")
    p.add_argument("--name")
    p.add_argument("--wait-min", type=int, default=240)
    p.add_argument("--leaves", action="store_true", help="台で動いた葉の枝 t/K-* も早送りする")
    a = ap.parse_args()
    c = Ctx(".")
    try:
        {"push": cmd_push, "prep": cmd_prep, "collect": cmd_collect, "read": cmd_read}[a.cmd](c, a)
    except FlowError as e:
        print(f"止めた — {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
