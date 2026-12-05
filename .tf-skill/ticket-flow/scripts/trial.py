"""お試しの CI（ci.py trial）：作った CI の形が台で本当に通るかを、本線に入れる前に確かめる。

1. 本線から作業場所を作り、お試しのチケット（ci.trial_id・既定 TF-1）と、組ごとに 1 本のお試しの試験（行 ID を名前に持つ・必ず通る）を書く
2. 枝 tf-trial/<チケット> に上げる（workflow は push で動く：workflow を本線に入れる前でも試せる）
3. その版の CI を待ち、JUnit の記録で組ごとに行を判定する（入口 → 範囲 → 試験 → 記録 → 判定の全部が通ったか）
4. 枝と作業場所を消す（本線は動かさない）。落ちた組があれば、その組の名前と理由を出して 1
"""
from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import time

from common import Ctx, FlowError, git

SKILL = pathlib.Path(__file__).resolve().parent.parent


def _scope_mod():
    spec = importlib.util.spec_from_file_location("ticket_scope", SKILL / "assets" / "ci" / "ticket_scope.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def canary(st: dict, row: str) -> tuple[str, str]:
    """組ごとのお試しの試験（置き場・中身）。組の試験の形に当たる置き場にする"""
    if st.get("trial"):
        return st["trial"]["path"], st["trial"]["content"].replace("{row}", row)
    n, k = st["name"], st.get("kind")
    d = st.get("dir", ".").strip("./")
    pre = f"{d}/" if d else ""
    if k == "python":
        return f"{pre}tests/test_tftrial.py", f"def test_{row.replace('-', '_')}():\n    assert 1 + 1 == 2\n"
    if k == "go":
        return f"{pre}tftrial/tftrial_test.go", f"package tftrial\n\nimport \"testing\"\n\nfunc Test{row.replace('-', '_')}(t *testing.T) {{}}\n"
    if n == "playwright":
        base = st["tests"][0].split("/**")[0]
        return (f"{pre}{base}/tftrial.spec.ts",
                f"import {{ test, expect }} from '@playwright/test';\ntest('{row} 動く', async () => {{ expect(1 + 1).toBe(2); }});\n")
    if n == "vitest":
        return f"{pre}tftrial.test.ts", f"import {{ test, expect }} from 'vitest';\ntest('{row} 動く', () => {{ expect(1 + 1).toBe(2); }});\n"
    if n == "jest":
        return f"{pre}tftrial.test.js", f"test('{row} 動く', () => {{ expect(1 + 1).toBe(2); }});\n"
    raise FlowError(f"組 {n}（{k}）のお試しの試験を作れない：ci/ticket-ci.json のその組に trial: {{path, content}}（{{row}} が行 ID）を書く")


def runs_on(branch: str) -> list[dict]:
    from ci import gh  # noqa: PLC0415
    return json.loads(gh("run", "list", "--branch", branch, "--limit", "20", "--json", "databaseId,headSha,status,conclusion,url").stdout or "[]")


def wait_push_run(c: Ctx, branch: str, sha: str, seen: set) -> tuple[dict, pathlib.Path]:
    from ci import gh  # noqa: PLC0415
    poll = float(os.environ.get("TICKET_FLOW_CI_POLL", "5"))
    deadline = time.time() + 180
    run = None
    while time.time() < deadline:
        run = next((r for r in runs_on(branch) if r["headSha"] == sha and r["databaseId"] not in seen), None)   # 上げる前からあった回は拾わない
        if run:
            break
        time.sleep(poll)
    if not run:
        raise FlowError(f"お試しの CI が動かない（{branch}）。workflow の on.push.branches に tf-trial/** があるか・runner が動いているか（setup.py check）")
    rid = str(run["databaseId"])
    print(f"お試しの CI を流している：{run.get('url', rid)}")
    subprocess.run(["gh", "run", "watch", rid, "--exit-status", "--interval", str(max(int(poll), 1) if poll else 1)],
                   capture_output=True, text=True, timeout=int(c.cfg["ci"]["timeout_min"]) * 60)
    view = json.loads(gh("run", "view", rid, "--json", "conclusion,url,headSha").stdout)
    d = pathlib.Path(tempfile.mkdtemp(prefix="tf-trial-junit-"))
    gh("run", "download", rid, "-n", c.cfg["ci"]["artifact"], "-D", str(d), check=False)
    return view, d


CARRY = ["ci", "ticket-flow.yaml"]   # お試しに持ち込み、緑なら本線に入れる物（＋ workflow）


def adopt_ci(c: Ctx) -> None:
    """お試しが緑のとき：確かめたのと同じ CI のファイルを本線に入れて、GitHub の本線に上げる（最初のチケットの前の土台）"""
    if git(c.root, "rev-parse", "--abbrev-ref", "HEAD") != c.mainline:
        raise FlowError(f"主の作業場所が本線（{c.mainline}）にいない。本線で流す")
    paths = [p for p in CARRY + [f".github/workflows/{c.cfg['ci']['workflow']}", ".claude/settings.json"] if (c.root / p).exists()]
    git(c.root, "add", "--", *paths)
    if not git(c.root, "diff", "--cached", "--name-only"):
        print("本線に入れる変更は無い（もう入っている）")
        return
    env = {**os.environ, "TICKET_FLOW_MERGE": "1"}
    r = subprocess.run(["git", "-C", str(c.root), "commit", "-qm", "chore: CI を入れる（ticket-flow の init_ci.py・お試しの CI が緑）"],
                       env=env, capture_output=True, text=True)
    if r.returncode != 0:
        raise FlowError(f"本線に入れられない：{(r.stderr or r.stdout).strip()[-300:]}")
    import merge as merge_mod  # noqa: PLC0415  本線を上げる道は 1 つ（本線の上げ先と staging の元の枝）
    err = merge_mod.push_mainline(c)
    if err:
        raise FlowError(f"本線には入れたが GitHub に上げられない（手で git push）：{err}")
    print(f"本線に入れて GitHub に上げた：{', '.join(paths)}")


def run_trial(c: Ctx, adopt: bool = False) -> int:
    from ci import judge  # noqa: PLC0415
    cfgf = c.root / "ci" / "ticket-ci.json"
    if not cfgf.is_file():
        raise FlowError("ci/ticket-ci.json が無い。先に init_ci.py で CI を作る")
    cfg = json.loads(cfgf.read_text(encoding="utf-8"))
    sm = _scope_mod()
    tid = c.cfg.get("ci", {}).get("trial_id", "TF-1")
    nodash = tid.replace("-", "")
    branch = f"tf-trial/{tid}"
    files, rows = {}, {}
    for st in cfg["stacks"]:
        row = f"{nodash}-{st['name'].upper().replace('-', '')}-001"
        path, body = canary(st, row)
        if not sm.in_stack(path, st):
            raise FlowError(f"組 {st['name']} のお試しの試験 {path} が、その組の試験の形 {st['tests']} に当たらない（ci/ticket-ci.json を直す）")
        files[path], rows[st["name"]] = body, row
    t = c.cfg["tickets"]
    tpath = f"{t['dir']}/{t['file'].replace('{id}', tid)}"
    files[tpath] = ("---\n" + f"id: {tid}\ntests: [{', '.join(p for p in files)}]\ntrial_at: {time.time_ns()}\n---\n\n"   # 回ごとに版を変える
                    + "お試しの CI（ticket-flow の ci.py trial が作って消す。本線には入らない）\n\n| 行 | 期待結果 |\n|---|---|\n"
                    + "".join(f"| {r} | 必ず通る |\n" for r in rows.values()))
    wt = c.root / ".worktrees" / "tf-trial"
    if wt.exists():
        git(c.root, "worktree", "remove", "--force", str(wt), check=False)
    git(c.root, "worktree", "add", "-q", "--detach", str(wt), c.mainline)
    remote = c.cfg["remote"]
    t0 = time.time()
    try:
        # まだコミットしていない CI のファイル（init_ci.py が作った物）を持ち込む：お試しが緑なら、最初のチケットで本線に入れる
        wfname = c.cfg["ci"]["workflow"]
        for rel in CARRY + [f".github/workflows/{wfname}"]:
            src = c.root / rel
            if src.is_dir():
                shutil.copytree(src, wt / rel, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
            elif src.is_file():
                (wt / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, wt / rel)
        for p, body in files.items():
            f = wt / p
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(body, encoding="utf-8")
        git(wt, "add", "-A")
        git(wt, "commit", "-qm", f"{tid} test: お試しの CI（ticket-flow・本線に入れない）")
        sha = git(wt, "rev-parse", "HEAD")
        seen = {r["databaseId"] for r in runs_on(branch)}
        git(wt, "push", "-q", "--force", remote, f"HEAD:refs/heads/{branch}")
        view, d = wait_push_run(c, branch, sha, seen)
        try:
            res, probs, _ = judge(d, list(rows.values()))
        except FlowError as e:
            res, probs = {}, [str(e)]
        finally:
            shutil.rmtree(d, ignore_errors=True)
    finally:
        subprocess.run(["git", "-C", str(c.root), "push", "-q", remote, "--delete", branch], capture_output=True)
        git(c.root, "worktree", "remove", "--force", str(wt), check=False)
    bad = 0
    for name, row in rows.items():
        r = res.get(row)
        if r == "pass":
            print(f"{name}：OK（{row}）")
        else:
            bad += 1
            print(f"{name}：NG（{row}：{r or '判定できない'}）")
    for p in probs:
        if not any(row in p for row in rows.values()):
            print(f"  ★ {p}")
    secs = round(time.time() - t0)
    if bad or view.get("conclusion") != "success":
        print(f"お試しの CI が赤（{secs} 秒・{view.get('url')}）。落ちた組の段の記録を読み、ci/ticket-ci.json を直して init_ci.py → ci.py trial")
        return 1
    print(f"お試しの CI が緑（{secs} 秒・組 {len(rows)} つ）：この形で本線に入れてよい")
    if adopt:
        adopt_ci(c)
    else:
        print("本線に入れるなら ci.py trial --adopt（同じ中身を入れて上げる）")
    return 0
