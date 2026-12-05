#!/usr/bin/env python3
"""試験用の作り物の gh（GitHub の CLI）。ticket-flow が使う口だけを持つ。

- workflow run：手で動かした CI を記録し（dispatches.jsonl）、その版のチケットの行を JUnit にした結果を作る
  （queued_once を置くと、回は 1 回目の run view まで空き待ち。空き待ちの回は run list --branch に出ない）
  （fail_rows に書いた行は落ちる・missing_rows に書いた行は記録に出ない）
- run list / run view / run watch / run download：作った結果を返す
- repo view：取り込み先の情報

状態は環境 FAKE_GH_DIR の中。push の先（bare のリポジトリ）は git remote get-url origin で知る。
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import sys

D = pathlib.Path(os.environ["FAKE_GH_DIR"])



def ticket_rows(md: str, tid: str, sha: str = "") -> list[str]:
    """本物の CI と同じく、試験の名前に入っている行（自分か祖先の番号を頭に持つ）"""
    heads, cur = [tid.replace("-", "")], md
    while (m := re.search(r"^parent:[ \t]*(\S+)[ \t]*$", cur, re.M)) and m.group(1).replace("-", "") not in heads:
        heads.append(m.group(1).replace("-", ""))
        cur = subprocess.run(["git", "--git-dir", remote(), "show", f"{sha}:tickets/{m.group(1)}.md"], capture_output=True, text=True).stdout
    return sorted(set(re.findall(r"\b(?:" + "|".join(map(re.escape, heads)) + r")-[A-Z0-9]+-\d+\b", md)))

def remote() -> str:
    """CI の回を出す先のリポジトリ。GH_REPO が決まっていれば（設定 ci.repo）、その名前の remote を見る（無ければ origin）"""
    name = (os.environ.get("GH_REPO") or "").split("/")[-1] or "origin"
    r = subprocess.run(["git", "remote", "get-url", name], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else subprocess.run(["git", "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()


def lines(name: str) -> set[str]:
    p = D / name
    return {x.strip() for x in p.read_text().splitlines() if x.strip()} if p.exists() else set()


def runs() -> list[dict]:
    p = D / "runs.json"
    return json.loads(p.read_text()) if p.exists() else []


def save_runs(r: list[dict]) -> None:
    (D / "runs.json").write_text(json.dumps(r))


def opt(args: list[str], name: str) -> str | None:
    return args[args.index(name) + 1] if name in args else None


def workflow_run(args: list[str]) -> int:
    wf = args[0]
    ref = opt(args, "--ref")
    fields = dict(args[i + 1].split("=", 1) for i, a in enumerate(args) if a in ("-f", "--field", "--raw-field"))
    sha = subprocess.run(["git", "--git-dir", remote(), "rev-parse", f"refs/heads/{ref}"], capture_output=True, text=True).stdout.strip()
    if not sha:
        print(f"could not find ref {ref}", file=sys.stderr)
        return 1
    with open(D / "dispatches.jsonl", "a") as f:
        f.write(json.dumps({"wf": wf, "ref": ref, "sha": sha, **fields}) + "\n")
    tid = fields.get("ticket", "")
    rows: list[str] = []
    if tid:
        md = subprocess.run(["git", "--git-dir", remote(), "show", f"{sha}:tickets/{tid}.md"], capture_output=True, text=True).stdout
        rows = ticket_rows(md, tid, sha)
    elif fields.get("scope") in ("full", "stage"):                         # 全部の回・段の範囲の回は段の葉の行を流す（範囲の回は行の外の試験を流さない）
        names = subprocess.run(["git", "--git-dir", remote(), "ls-tree", "--name-only", f"{sha}:tickets"], capture_output=True, text=True).stdout.split()
        for n in names:
            if n.endswith(".md"):
                md = subprocess.run(["git", "--git-dir", remote(), "show", f"{sha}:tickets/{n}"], capture_output=True, text=True).stdout
                rows += ticket_rows(md, n[:-3], sha)
    fail, missing = lines("fail_rows"), lines("missing_rows")
    cases = []
    for r in rows:
        if r in missing or (fields.get("web") == "defer" and "-UI-" in r):   # web=defer の回は画面の組を流さない
            continue
        body = f'<failure message="落ちた">{r}</failure>' if r in fail else ""
        nm = r.replace("-", "_") if r.endswith("1") and (D / "underscore").exists() else r   # Python の試験の名前の形
        cases.append(f'<testcase classname="t" name="test_{nm} 期待どおり">{body}</testcase>')
    outside = lines("outside_fail") if fields.get("scope") == "full" else []   # outside_fail：どの行にも当たらない落ちる試験（行の外の赤）
    cases += [f'<testcase classname="t" name="{n}"><failure message="落ちた"/></testcase>' for n in outside]
    if not rows:
        cases.append('<testcase classname="t" name="全部の試験"/>')
    junit = f'<?xml version="1.0"?><testsuites><testsuite name="s">{"".join(cases)}</testsuite></testsuites>'
    rs = runs()
    rid = len(rs) + 1
    ok = not any(r in fail for r in rows) and not outside
    (D / f"run-{rid}.xml").write_text(junit)
    rs.append({"databaseId": rid, "headSha": sha, "headBranch": ref, "event": "workflow_dispatch", "workflowName": wf,
               "status": "pending" if (D / "pending_once").exists() else "queued" if (D / "queued_once").exists() else "completed", "conclusion": "success" if ok else "failure", "url": f"https://example.invalid/runs/{rid}",
               "createdAt": "2026-11-12T00:00:00Z"})
    save_runs(rs)
    (D / "pending_once").unlink(missing_ok=True)   # pending_once：最初の回だけ席に捕まって pending のまま（取り消されるまで）
    return 0


def push_run(branch: str) -> None:
    """tf-trial/** への push で動く CI（ci.py trial）：まだ回の無い版なら 1 回作る"""
    sha = subprocess.run(["git", "--git-dir", remote(), "rev-parse", f"refs/heads/{branch}"], capture_output=True, text=True).stdout.strip()
    if not sha or any(r["headSha"] == sha and r["headBranch"] == branch for r in runs()):
        return
    tid = branch.split("/", 1)[1]
    md = subprocess.run(["git", "--git-dir", remote(), "show", f"{sha}:tickets/{tid}.md"], capture_output=True, text=True).stdout
    rows = ticket_rows(md, tid, sha)
    fail = lines("fail_rows")
    cases = "".join(f'<testcase classname="t" name="{r} 動く">' + ('<failure message="落ちた"/>' if r in fail else "") + "</testcase>" for r in rows)
    rs = runs()
    rid = len(rs) + 1
    (D / f"run-{rid}.xml").write_text(f'<?xml version="1.0"?><testsuites><testsuite name="s">{cases}</testsuite></testsuites>')
    tree = subprocess.run(["git", "--git-dir", remote(), "ls-tree", "-r", "--name-only", sha], capture_output=True, text=True).stdout
    (D / "pushed-files.txt").write_text(tree)   # 上がってきた版のファイル（試験が確かめる）
    rs.append({"databaseId": rid, "headSha": sha, "headBranch": branch, "event": "push", "workflowName": "ticket-ci",
               "status": "completed", "conclusion": "failure" if any(r in fail for r in rows) else "success",
               "url": f"https://example.invalid/runs/{rid}", "createdAt": "2026-11-12T00:00:00Z"})
    save_runs(rs)


def locked(fn, *args):
    """同時に出した CI（スレッド・別のプロセス）が runs.json を壊さないように"""
    import fcntl  # noqa: PLC0415
    with open(D / "gh.lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        return fn(*args)


def watch(rid: int) -> None:
    """watch_sleep に秒を書くと、その間「走っている」ことにして、走った時刻を watch.jsonl に残す（台の数え方の試験）"""
    import time  # noqa: PLC0415
    p = D / "watch_sleep"
    if not p.exists():
        return
    t0 = time.time()
    time.sleep(float(p.read_text().strip() or 0))
    r = next(x for x in runs() if x["databaseId"] == rid)
    with open(D / "watch.jsonl", "a") as f:
        f.write(json.dumps({"rid": rid, "ref": r["headBranch"], "start": t0, "end": time.time()}) + "\n")


def main() -> int:
    a = sys.argv[1:]
    if a[:2] == ["workflow", "run"]:
        return locked(workflow_run, a[2:])
    if a[:2] == ["run", "list"]:
        br = opt(a, "--branch")
        if br and br.startswith("tf-trial/"):
            push_run(br)
        sha, ev, status = opt(a, "--commit"), opt(a, "--event"), opt(a, "--status")
        # 空き待ち（queued）の回は --branch では出ない（本物の GitHub で起きた形）。--commit（版）では出る
        out = [r for r in runs() if (not br or (r["headBranch"] == br and r["status"] != "queued"))
               and (not sha or r["headSha"] == sha) and (not ev or r["event"] == ev) and (not status or r["status"] == status)]
        print(json.dumps(list(reversed(out))[: int(opt(a, "--limit") or 20)]))
        return 0
    if a[:2] == ["run", "view"] and "--log-failed" in a:   # 落ちた組のログ（直しの割り当てが紙の隣に置く）
        print(f"組 {opt(a, '--job')} の落ちたログ：error TS2322")
        return 0
    if a[:2] == ["run", "view"]:
        rid = int(a[2])
        rs = runs()
        r = dict(next(x for x in rs if x["databaseId"] == rid))
        if r["status"] == "pending":   # 席に捕まった回：取り消されるまで pending・組 0
            r["jobs"] = []
        elif r["status"] == "queued":   # queued_once：1 回目は空き待ちと答え、次から終わった回にする
            next(x for x in rs if x["databaseId"] == rid)["status"] = "completed"
            save_runs(rs)
        p = D / "watch_sleep"
        if p.exists():   # watch_sleep の秒の間は「走っている」と答え、終わったら走った時刻を watch.jsonl に残す（台の数え方の試験）
            import time  # noqa: PLC0415
            st = D / f"view-{rid}.start"
            if not st.exists():
                st.write_text(str(time.time()))
            t0 = float(st.read_text())
            if time.time() - t0 < float(p.read_text().strip() or 0):
                r["status"] = "in_progress"
            elif not (D / f"view-{rid}.done").exists():
                (D / f"view-{rid}.done").write_text("1")
                with open(D / "watch.jsonl", "a") as f:
                    f.write(json.dumps({"rid": rid, "ref": r["headBranch"], "start": t0, "end": time.time()}) + "\n")
        slow = D / "slow_ref"   # slow_ref に枝の頭を書くと、その枝の回は消すまで「走っている」（段ごとに独立に回る試験）
        if slow.exists() and r["headBranch"].startswith(slow.read_text().strip()):
            r["status"], r["jobs"] = "in_progress", [{"name": "spec", "status": "in_progress", "conclusion": "", "steps": []}]
        r.setdefault("jobs", [])
        if (D / "jobs.json").exists() and r["status"] == "completed" and r.get("conclusion") == "failure":   # 落ちた組の形（直しの割り当ての試験）
            r["jobs"] = json.loads((D / "jobs.json").read_text())
        if (D / "lost_once").exists() and r["status"] == "completed":
            (D / "lost_once").rename(D / f"lost-{rid}")   # lost_once：終わった最初の回だけ、台が途中で消えた組を持つ赤
        if (D / f"lost-{rid}").exists():                   # （落ちた段が無い失敗）と答える。新しく出し直した回は本当の結果
            r["conclusion"], r["jobs"] = "failure", [{"name": "spec", "conclusion": "failure", "steps": [{"name": "準備", "conclusion": "success"}]}]
        print(json.dumps(r))
        return 0
    if a[:2] == ["run", "rerun"]:   # 回の流し直しは使わない（GITHUB_RUN_ATTEMPT が変わる）：呼ばれたら試験で分かるように残す
        (D / "rerun.txt").open("a").write(" ".join(a[2:]) + "\n")
        return 0
    if a[:2] == ["run", "cancel"]:
        rs = runs()
        for x in rs:
            if x["databaseId"] == int(a[2]) and x["status"] != "completed":
                x["status"], x["conclusion"] = "completed", "cancelled"
        save_runs(rs)
        (D / "cancelled.txt").open("a").write(a[2] + "\n")
        return 0
    if a[:2] == ["run", "watch"]:
        rid = int(a[2])
        watch(rid)
        r = next(x for x in runs() if x["databaseId"] == rid)
        return 0 if r["conclusion"] == "success" or "--exit-status" not in a else 1
    if a[:2] == ["run", "download"]:
        rid = int(a[2])
        d = pathlib.Path(opt(a, "-D") or ".")
        d.mkdir(parents=True, exist_ok=True)
        (d / "junit.xml").write_text((D / f"run-{rid}.xml").read_text())
        return 0
    if a[:2] == ["repo", "view"]:
        vis = (D / "visibility").read_text().strip() if (D / "visibility").exists() else "PRIVATE"
        info = {"nameWithOwner": "test/repo", "visibility": vis, "defaultBranchRef": {"name": "main"}}
        q = opt(a, "-q")
        print(info["nameWithOwner"] if q == ".nameWithOwner" else info["visibility"] if q == ".visibility" else json.dumps(info))
        return 0
    if a[:1] == ["api"]:
        if "releases/latest" in " ".join(a):
            body = "curl -O -L https://example.invalid/actions-runner-linux-arm64-2.330.0.tar.gz\n" + "".join(
                f"- actions-runner-{o}-{c}-2.330.0.tar.gz <!-- BEGIN SHA {o}-{c} -->{(o + c).encode().hex().ljust(64, '0')[:64]}<!-- END SHA {o}-{c} -->\n"
                for o in ("osx", "linux") for c in ("x64", "arm64"))
            print(json.dumps({"tag_name": "v2.330.0", "body": body,
                              "assets": [{"name": f"actions-runner-{o}-{c}-2.330.0.tar.gz", "browser_download_url": f"https://example.invalid/{o}-{c}.tgz"}
                                         for o in ("osx", "linux") for c in ("arm64", "x64")]}))
        else:
            print(json.dumps({"total_count": 0, "runners": []}))
        return 0
    if a[:2] == ["auth", "token"]:
        if (D / "no_account").exists():
            print("no account", file=sys.stderr)
            return 1
        print(f"token-for-{opt(a, '-u') or 'default'}")
        return 0
    if a[:2] == ["auth", "status"]:
        print("Logged in")
        return 0
    print(f"fake gh：知らない命令 {a}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
