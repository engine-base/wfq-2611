#!/usr/bin/env python3
"""チケットの範囲で流す試験を決めて流す（ticket-flow が置く・標準の部品だけ・CI の台にスキルは無いのでプロジェクトに置く）。

  python3 ci/ticket_scope.py plan [--github-output FILE]   組ごとに {run, tests} を出す
  python3 ci/ticket_scope.py exec <組> [--dry-run]         env TF_TESTS（JSON の一覧か ALL）の試験を、その組の命令で流す

入力（env）：TF_SCOPE（ticket／full）・TF_TICKET・TF_BASE（比べる元）。お試しの枝（tf-trial/<チケット>）から push で動いたときは、
枝の名前からチケット、既定の枝（TF_DEFAULT）との分かれ目から比べる元を出す。
決め方：組ごとの select で、各道具の元からある選び方を使う（調べもの 2026-11-12）
  files（Python・Go など）：チケットの tests: と、比べる元から変えた試験のうち、組の試験の形（tests・exclude）に当たる物
  vitest-related／jest-related：チケットの試験と、変えたファイル（watch に当たる物）を道具に渡し、それを直に・間に挟んで import する試験を道具が選ぶ
  playwright-only-changed：--only-changed=<比べる元> の一覧と、チケットの試験を合わせる（一緒に指定すると両方を満たす物だけになるので、先に一覧を取る）
  どれも、道具が「全部に倒す」引き金にする物（triggers：package.json・lockfile・設定）は道具に渡さない（決まり：scope=ticket（お試し）は全部に倒さない）
チケットが無い・tests: がどの組の試験にも当たらない・比べる元が読めない、なら止める（全部に倒さない）。全部（full）は段の全部の CI。
full は毎回全部（赤を直した 2 回目も）。
組の定義は ci/ticket-ci.json（init_ci.py が作る・人が直してよい）。
"""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CFG = os.path.join(HERE, "ticket-ci.json")


def die(msg: str) -> None:
    print(f"★ {msg}", file=sys.stderr)
    sys.exit(1)


def git(*a: str) -> str:
    r = subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True)
    if r.returncode != 0:
        die(f"git {' '.join(a)} が失敗：{r.stderr.strip()}")
    return r.stdout


def match(path: str, pat: str) -> bool:
    rx = "^" + re.escape(pat).replace(r"\*\*/", "(?:.*/)?").replace(r"\*\*", ".*").replace(r"\*", "[^/]*").replace(r"\?", "[^/]") + "$"
    return re.match(rx, path) is not None


def _rel(path: str, st: dict) -> str | None:
    d = st.get("dir", ".").strip("./")
    return path[len(d) + 1:] if d and path.startswith(d + "/") else (path if not d else None)


def watched(path: str, st: dict) -> bool:
    """道具に渡してよい変えたファイル（watch に当たり、exclude・triggers に当たらない）"""
    rel = _rel(path, st)
    if rel is None or "/node_modules/" in "/" + path:
        return False
    return (any(match(rel, p) for p in st.get("watch", [])) and not any(match(rel, p) for p in st.get("exclude", []))
            and not any(match(rel, p) for p in st.get("triggers", [])))


def in_stack(path: str, st: dict) -> bool:
    d = st.get("dir", ".").strip("./")
    rel = path[len(d) + 1:] if d and path.startswith(d + "/") else (path if not d else None)
    if rel is None or "/node_modules/" in "/" + path:
        return False
    return any(match(rel, p) for p in st["tests"]) and not any(match(rel, p) for p in st.get("exclude", []))


def ticket_tests(cfg: dict, tid: str) -> list[str]:
    t = cfg.get("tickets", {})
    path = os.path.join(ROOT, t.get("dir", "tickets"), t.get("file", "{id}.md").replace("{id}", tid))
    if not os.path.isfile(path):
        die(f"チケット {tid} が無い（{os.path.relpath(path, ROOT)}）")
    text = open(path, encoding="utf-8").read()
    m = re.search(r"^tests:\s*\[(.*?)\]\s*$", text, flags=re.M)
    return [x.strip().strip("'\"") for x in m.group(1).split(",") if x.strip()] if m else []


def inputs() -> tuple[str, str, str]:
    scope, tid, base = os.environ.get("TF_SCOPE", ""), os.environ.get("TF_TICKET", ""), os.environ.get("TF_BASE", "")
    ref = os.environ.get("GITHUB_REF_NAME", "")
    if not scope and ref.startswith("tf-trial/"):   # お試しの枝
        scope, tid = "ticket", ref.split("/", 1)[1]
        default = os.environ.get("TF_DEFAULT") or "main"
        base = git("merge-base", "HEAD", f"origin/{default}").strip()
    return scope or "ticket", tid, base


def plan(cfg: dict) -> dict:
    scope, tid, base = inputs()
    stacks = cfg["stacks"]
    if scope == "full":                               # 段の全部の CI は毎回全部（赤を直した 2 回目も）
        return {**{s["name"]: {"run": True, "tests": "ALL"} for s in stacks}, "base": ""}
    if scope != "ticket":
        die(f"scope は ticket か full（{scope!r}）")
    files = set(git("ls-files").split())
    if not tid:
        die("チケットの番号（TF_TICKET）が無い")
    if not re.fullmatch(r"[0-9a-f]{40}", base or ""):
        die(f"比べる元（TF_BASE）がコミットでない：{base!r}")
    tt = ticket_tests(cfg, tid)
    changed = [p for p in git("diff", "--name-only", f"{base}..HEAD").split() if p in files]
    want = [p for p in dict.fromkeys(tt + changed) if p in files]
    out: dict = {s["name"]: {"run": False, "tests": []} for s in stacks}
    hit_ticket = set()
    for s in stacks:
        mine = [p for p in tt if p in files and in_stack(p, s)]
        hit_ticket |= set(mine)
        sel = s.get("select", "files")
        if sel in ("vitest-related", "jest-related"):
            got = sorted(set(mine) | {p for p in changed if in_stack(p, s) or watched(p, s)})
            out[s["name"]] = {"run": bool(got), "tests": got}
        elif sel == "playwright-only-changed":
            touched = any(in_stack(p, s) or watched(p, s) for p in changed)
            out[s["name"]] = {"run": bool(mine) or touched, "tests": sorted(set(mine) | {p for p in changed if in_stack(p, s)})}
        else:
            got = [p for p in want if in_stack(p, s)]
            out[s["name"]] = {"run": bool(got), "tests": got}
    out["base"] = base
    miss = [p for p in tt if p not in hit_ticket]
    if scope == "ticket" and tt and not hit_ticket:
        die(f"{tid} の tests: {miss} がどの組の試験の形にも当たらない（ci/ticket-ci.json の tests を直すか、tests: を直す）")
    return out


def _pw_listed(st: dict, cmd: str, d: str) -> list[str]:
    """--only-changed の --list の出力から spec のファイル（組の置き場からの道）を取る"""
    setup = " && ".join(st.get("setup", []) + [cmd])
    r = subprocess.run(["bash", "-ec", setup], cwd=os.path.join(ROOT, d) if d else ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        die(f"playwright の一覧が取れない：{(r.stderr or r.stdout)[-400:]}")
    test_dir = st["tests"][0].split("/**")[0]
    got = set()
    for line in r.stdout.splitlines():
        m = re.search(r"([\w./-]+\.(?:spec|test)\.[cm]?[jt]sx?):\d+", line)
        if m:
            f = m.group(1)
            got.add(f if f.startswith(test_dir + "/") else f"{test_dir}/{f}")
    pre = (d + "/") if d else ""
    return [pre + f for f in got]


def exec_stack(cfg: dict, name: str, dry: bool) -> int:
    st = next((s for s in cfg["stacks"] if s["name"] == name), None)
    if st is None:
        die(f"組 {name} が ci/ticket-ci.json に無い")
    raw = os.environ.get("TF_TESTS", "")
    ws = os.environ.get("GITHUB_WORKSPACE", ROOT)
    junit = os.path.join(ws, "junit", f"{name}.xml")
    d = st.get("dir", ".").strip("./")
    pre_list = ""
    if raw == "ALL":
        cmd = st["full"]
    else:
        tests = json.loads(raw or "[]")
        if st.get("select") == "playwright-only-changed":
            base = os.environ.get("TF_BASE", "")
            if not re.fullmatch(r"[0-9a-f]{40}", base):
                die(f"{name}：比べる元（TF_BASE）がコミットでない：{base!r}")
            pre_list = f"npx playwright test --only-changed={base} --list"
            if not dry:
                tests = sorted(set(tests) | set(_pw_listed(st, pre_list, d)))
                if not tests:
                    os.makedirs(os.path.dirname(junit), exist_ok=True)
                    open(junit, "w").write('<?xml version="1.0"?><testsuites name="playwright"/>\n')
                    print(f"{name}：関係する画面の試験は無い（流さない）")
                    return 0
        elif not tests:
            die(f"{name}：流す試験の一覧が空（scope の段の出力が渡っていない）")
        rel = [t[len(d) + 1:] if d and t.startswith(d + "/") else t for t in tests]
        dirs = sorted({"./" + (os.path.dirname(t) or ".") for t in rel})
        cmd = st["run"].replace("{tests}", " ".join(shlex.quote(t) for t in rel)).replace("{dirs}", " ".join(shlex.quote(x) for x in dirs))
    cmd = cmd.replace("{junit}", shlex.quote(junit))
    script = " && ".join([f"mkdir -p {shlex.quote(os.path.dirname(junit))}", *st.get("setup", []), cmd])
    if dry:
        if pre_list:
            print(f"# 一覧：{pre_list}（＋ チケットの試験 {json.loads(raw or '[]')}）")
        print(script)
        return 0
    print(f"$ {script}", flush=True)
    return subprocess.run(["bash", "-ec", script], cwd=os.path.join(ROOT, d) if d else ROOT).returncode


def main() -> int:
    a = sys.argv[1:]
    cfg = json.load(open(CFG, encoding="utf-8"))
    if a[:1] == ["plan"]:
        p = plan(cfg)
        print(json.dumps(p, ensure_ascii=False))
        if "--github-output" in a:
            with open(a[a.index("--github-output") + 1], "a", encoding="utf-8") as f:
                f.write(f"base={p.get('base', '')}\n")
                for k, v in p.items():
                    if k == "base":
                        continue
                    f.write(f"{k}_run={'true' if v['run'] else 'false'}\n")
                    f.write(f"{k}_tests={json.dumps(v['tests'], ensure_ascii=False)}\n")
        return 0
    if a[:1] == ["exec"] and len(a) >= 2:
        return exec_stack(cfg, a[1], "--dry-run" in a)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
