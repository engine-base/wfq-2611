#!/usr/bin/env python3
"""新しいプロジェクトの CI を組む（ticket-flow の契約の形で・references/ci-contract.md）。

  init_ci.py [--root .] [--detect] [--dry-run]

1. 組（言語ごとの試験のまとまり）を見分けて ci/ticket-ci.json に書く（既にあれば読む＝人が直した設定を消さない。--detect で見分け直す）
   見分ける物：Python（pytest）・Node（vitest・jest・Playwright。部品の入れ方は lockfile から）・Go
   見分けられなければ、雛形（kind: custom）を置いて止める：試験の命令と記録の置き場を書く
2. 範囲の台本 ci/ticket_scope.py を置く（CI の台にスキルは無いので、プロジェクトに置く）
3. ci/ticket-ci.json から .github/workflows/ticket-ci.yml を作る：入口（scope・ticket・base・target）・お試し（push：tf-trial/**）・
   組ごとの段（使い捨ての Linux の VM・記録 junit-<組>）・記録をまとめる段（artifact junit）
4. ticket-flow.yaml の ci.workflow と ci.inputs（作った workflow の入力）を合わせる
5. 写しの検出（ci/dup_check.py・設定 ci/dup-check.json・台帳 ci/dup-ledger.md）を置き、workflow の速い段 copies に入れる
   （設定と台帳は在れば消さない。ticket-flow.yaml に copy_check が無ければ書く）
作った物の確かめは ci.py trial（お試しのチケット 1 本で入口 → 試験 → 記録 → 判定を通す）。
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import shutil
import sys

SKILL = pathlib.Path(__file__).resolve().parent.parent
WF_NAME = "ticket-ci.yml"
LABEL_DEFAULT = "linux-vm"
UNIT_GLOBS = ["**/*.test.ts", "**/*.test.tsx", "**/*.test.js", "**/*.test.mjs", "**/*.spec.ts", "**/*.spec.tsx", "**/*.spec.js"]
ALWAYS_OUT = ["node_modules/**", "**/node_modules/**", ".tf-venv/**", "dist/**", "build/**"]
SRC_GLOBS = ["**/*.ts", "**/*.tsx", "**/*.js", "**/*.jsx", "**/*.mjs", "**/*.cjs", "**/*.vue", "**/*.svelte"]
# 道具が「全部に倒す」引き金にする物（vitest の forceRerunTriggers・Nx の lockfile など）。チケットの範囲では道具に渡さない（決まり：全部に倒さない）
TRIGGERS = ["package.json", "**/package.json", "pnpm-lock.yaml", "package-lock.json", "yarn.lock", "**/*.config.*", "tsconfig*.json", "**/tsconfig*.json"]


def read(root: pathlib.Path, p: str) -> str:
    f = root / p
    return f.read_text(encoding="utf-8", errors="replace") if f.is_file() else ""


def node_stacks(root: pathlib.Path) -> list[dict]:
    pkg = json.loads(read(root, "package.json") or "{}")
    deps = {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {})}
    if (root / "pnpm-lock.yaml").is_file():
        install = "corepack enable pnpm && pnpm install --frozen-lockfile"
    elif (root / "yarn.lock").is_file():
        install = "corepack enable yarn && yarn install --immutable"
    else:
        install = "npm ci" if (root / "package-lock.json").is_file() else "npm install"
    ver = read(root, ".nvmrc").strip().lstrip("v") or re.sub(r"[^0-9.]", "", str((pkg.get("engines") or {}).get("node", ""))).split(".")[0] or "22"
    out: list[dict] = []
    pw_dir = None
    if "@playwright/test" in deps:
        conf = next((read(root, f) for f in ("playwright.config.ts", "playwright.config.js", "playwright.config.mjs") if read(root, f)), "")
        m = re.search(r"testDir\s*:\s*['\"]\.?/?([^'\"]+?)/?['\"]", conf)
        pw_dir = m.group(1) if m else "tests"
        out.append({"name": "playwright", "kind": "node", "version": ver, "dir": ".", "select": "playwright-only-changed",
                    "watch": [f"{pw_dir}/**"], "triggers": list(TRIGGERS),
                    "tests": [f"{pw_dir}/**/*.spec.ts", f"{pw_dir}/**/*.spec.js", f"{pw_dir}/**/*.test.ts"], "exclude": list(ALWAYS_OUT),
                    "setup": [install, "npx playwright install --with-deps chromium"],
                    "run": "PLAYWRIGHT_JUNIT_OUTPUT_NAME={junit} npx playwright test {tests} --reporter=line,junit",
                    "full": "PLAYWRIGHT_JUNIT_OUTPUT_NAME={junit} npx playwright test --reporter=line,junit"})
    excl = list(ALWAYS_OUT) + ([f"{pw_dir}/**"] if pw_dir else [])
    vx = f" --exclude '{pw_dir}/**'" if pw_dir else ""
    jx = f" --testPathIgnorePatterns '/{pw_dir}/'" if pw_dir else ""
    if "vitest" in deps:
        # vitest related：渡したファイルを直に・間に挟んで import する試験（渡した試験そのものも）を流す
        out.insert(0, {"name": "vitest", "kind": "node", "version": ver, "dir": ".", "select": "vitest-related", "tests": list(UNIT_GLOBS), "exclude": excl,
                       "watch": list(SRC_GLOBS), "triggers": list(TRIGGERS), "setup": [install],
                       "run": "npx vitest related {tests} --run --passWithNoTests" + vx + " --reporter=default --reporter=junit --outputFile.junit={junit}",
                       "full": "npx vitest run" + vx + " --reporter=default --reporter=junit --outputFile.junit={junit}"})
    elif "jest" in deps:
        st = {"name": "jest", "kind": "node", "version": ver, "dir": ".", "select": "jest-related", "tests": list(UNIT_GLOBS), "exclude": excl,
              "watch": list(SRC_GLOBS), "triggers": list(TRIGGERS), "setup": [install],
              "run": "JEST_JUNIT_OUTPUT_FILE={junit} npx jest --findRelatedTests {tests} --passWithNoTests" + jx + " --ci --reporters=default --reporters=jest-junit",
              "full": "JEST_JUNIT_OUTPUT_FILE={junit} npx jest" + jx + " --ci --reporters=default --reporters=jest-junit"}
        if "jest-junit" not in deps:
            st["warning"] = "jest の記録（JUnit）には jest-junit が要る：devDependencies に足す（足すまで ci.py trial で赤になる）"
        out.insert(0, st)
    return out


def python_stack(root: pathlib.Path) -> dict | None:
    if not any((root / f).is_file() for f in ("pyproject.toml", "requirements.txt", "requirements-dev.txt", "setup.py")):
        return None
    reqf = next((f for f in ("requirements-dev.txt", "requirements.txt") if (root / f).is_file()), None)
    setup = ["python -m venv .tf-venv", ". .tf-venv/bin/activate"]
    if reqf:
        setup.append(f"python -m pip install -q -r {reqf}")
    elif (root / "pyproject.toml").is_file():
        setup.append("python -m pip install -q -e .")
    if "pytest" not in (read(root, reqf) if reqf else read(root, "pyproject.toml")):
        setup.append("python -m pip install -q pytest")
    ver = read(root, ".python-version").strip()
    if not ver:
        m = re.search(r"requires-python\s*=\s*['\"][^0-9]*([0-9]+\.[0-9]+)", read(root, "pyproject.toml"))
        ver = m.group(1) if m else "3.12"
    return {"name": "python", "kind": "python", "version": ver, "dir": ".", "tests": ["**/test_*.py", "**/*_test.py"],
            "exclude": list(ALWAYS_OUT), "setup": setup,
            "run": "python -m pytest {tests} --junitxml={junit}", "full": "python -m pytest --junitxml={junit}"}


def go_stack(root: pathlib.Path) -> dict | None:
    mod = read(root, "go.mod")
    if not mod:
        return None
    m = re.search(r"^go\s+([0-9]+\.[0-9]+)", mod, flags=re.M)
    return {"name": "go", "kind": "go", "version": m.group(1) if m else "stable", "dir": ".", "tests": ["**/*_test.go"], "exclude": ["vendor/**"],
            "setup": [], "run": "go run gotest.tools/gotestsum@v1.12.0 --junitfile {junit} -- {dirs}",
            "full": "go run gotest.tools/gotestsum@v1.12.0 --junitfile {junit} -- ./..."}


CUSTOM = {"name": "tests", "kind": "custom", "dir": ".", "tests": ["<試験のファイルの形（例 test/**/*.sh）>"], "exclude": [],
          "setup": ["<部品を入れる命令（無ければ消す）>"], "run": "<試験を流す命令。{tests}＝流す試験・{junit}＝JUnit の記録の置き場>",
          "full": "<全部を流す命令。{junit} に記録を出す>"}


SRC_BY_KIND = {"node": SRC_GLOBS, "python": ["**/*.py"], "go": ["**/*.go"]}
DUP_DOC = ("写しの検出の設定（ci/dup_check.py が読む・init_ci.py が作る・直してよい）。min_lines＝同じ並びと見なす行の数・"
           "include／exclude＝読むファイルの形（glob）・ledger＝わざと分けている写しの理由つきの台帳。試験は既定で読まない（準備の形が似る）")


def dup_config(cfg: dict) -> dict:
    """写しの検出の設定の雛形：組の言語の元のファイルを読み、試験・部品・作った物は読まない"""
    inc = list(dict.fromkeys(g for s in cfg["stacks"] for g in SRC_BY_KIND.get(s.get("kind", ""), [])))
    exc = list(dict.fromkeys([*ALWAYS_OUT, "ci/**", *(g for s in cfg["stacks"] for g in [*s.get("tests", []), *s.get("exclude", [])])]))
    return {"_doc": DUP_DOC, "min_lines": 6, "include": inc or ["<読むファイルの形（例 src/**/*.rb）>"], "exclude": exc,
            "ledger": "ci/dup-ledger.md"}


def detect(root: pathlib.Path) -> list[dict]:
    out = []
    py = python_stack(root)
    if py:
        out.append(py)
    out += node_stacks(root)
    go = go_stack(root)
    if go:
        out.append(go)
    return out


def tickets_cfg(root: pathlib.Path) -> dict:
    text = read(root, "ticket-flow.yaml")
    d = re.search(r"^\s+dir:\s*([^\s#]+)", text, flags=re.M)
    f = re.search(r"^\s+file:\s*['\"]?([^'\"\s#]+)", text, flags=re.M)
    return {"dir": d.group(1) if d else "tickets", "file": f.group(1) if f else "{id}.md"}


def label_of(root: pathlib.Path) -> str:
    m = re.search(r"^\s+label:\s*([^\s#]+)", read(root, "ticket-flow.yaml"), flags=re.M)
    return m.group(1) if m else LABEL_DEFAULT


SETUP_ACTION = {"python": ("actions/setup-python@v5", "python-version"), "node": ("actions/setup-node@v4", "node-version"),
                "go": ("actions/setup-go@v5", "go-version")}


def workflow(cfg: dict, label: str) -> str:
    names = [s["name"] for s in cfg["stacks"]]
    ro = f"[self-hosted, {label}]"
    L = ["# ticket-flow の契約の形の CI（init_ci.py が ci/ticket-ci.json から作る・手で直さず json を直して作り直す）",
         "name: ticket-ci", "on:", "  workflow_dispatch:", "    inputs:",
         "      scope: { description: 'full（段の全部の CI）か ticket（お試しだけ）', required: true, default: full, type: choice, options: [full, ticket] }",
         "      ticket: { description: 'チケットの番号（scope=ticket のとき）', required: false }",
         "      base: { description: '比べる元（本線の先頭の 40 桁）', required: false }",
         "      leaves: { description: '段の葉の番号（空白区切り・scope=full。重ねた葉も入る）', required: false }",
         "  push:", "    branches: ['tf-trial/**']   # お試し（ci.py trial）：本線に入れる前に、この形が通るかを確かめる",
         "jobs:", "  scope:", f"    runs-on: {ro}", "    outputs:"]
    L += ["      base: ${{ steps.plan.outputs.base }}"]
    for n in names:
        L += [f"      {n}_run: ${{{{ steps.plan.outputs.{n}_run }}}}", f"      {n}_tests: ${{{{ steps.plan.outputs.{n}_tests }}}}"]
    L += ["    steps:", "      - uses: actions/checkout@v4", "        with: { fetch-depth: 0 }", "      - id: plan", "        env:",
          "          TF_SCOPE: ${{ inputs.scope }}", "          TF_TICKET: ${{ inputs.ticket }}", "          TF_BASE: ${{ inputs.base }}",
          "          TF_LEAVES: ${{ inputs.leaves }}",
          "          TF_DEFAULT: ${{ github.event.repository.default_branch }}",
          "        run: python3 ci/ticket_scope.py plan --github-output \"$GITHUB_OUTPUT\""]
    for s in cfg["stacks"]:
        n = s["name"]
        L += [f"  {n}:", "    needs: [scope]", f"    if: needs.scope.outputs.{n}_run == 'true'", f"    runs-on: {ro}", "    steps:",
              "      - uses: actions/checkout@v4", "        with: { fetch-depth: 0 }   # --only-changed などが比べる元を読む"]
        act = SETUP_ACTION.get(s.get("kind", ""))
        if act and s.get("version"):
            L += [f"      - uses: {act[0]}", f"        with: {{ {act[1]}: '{s['version']}' }}"]
        L += [f"      - name: 試験（{n}）", "        env:", f"          TF_TESTS: ${{{{ needs.scope.outputs.{n}_tests }}}}",
              "          TF_BASE: ${{ needs.scope.outputs.base }}",
              f"        run: python3 ci/ticket_scope.py exec {n}",
              "      - uses: actions/upload-artifact@v4", "        if: always()",
              f"        with: {{ name: junit-{n}, path: junit/, if-no-files-found: error, retention-days: 7 }}"]
    L += ["  copies:   # 写しの検出（速い段：部品を入れない・ci/dup-check.json の形・理由つきの台帳の物だけ通す）", f"    runs-on: {ro}", "    steps:",
          "      - uses: actions/checkout@v4", "      - name: 写しの検出",
          "        run: python3 ci/dup_check.py --config ci/dup-check.json --junit junit/dup-check.xml",
          "      - uses: actions/upload-artifact@v4", "        if: always()",
          "        with: { name: junit-copies, path: junit/, if-no-files-found: error, retention-days: 7 }"]
    L += ["  junit:", f"    needs: [{', '.join([*names, 'copies'])}]", "    if: ${{ always() }}", f"    runs-on: {ro}", "    steps:",
          "      - uses: actions/upload-artifact/merge@v4", "        with: { name: junit, pattern: junit-*, delete-merged: false }"]
    return "\n".join(L) + "\n"


def set_workflow_name(root: pathlib.Path) -> None:
    f = root / "ticket-flow.yaml"
    if not f.is_file():
        return
    t = f.read_text(encoding="utf-8")
    if re.search(r"^(\s+workflow:\s*)\S+", t, flags=re.M):
        t2 = re.sub(r"^(\s+workflow:\s*)\S+", rf"\g<1>{WF_NAME}", t, count=1, flags=re.M)
    else:
        t2 = t.rstrip("\n") + f"\nci:\n  workflow: {WF_NAME}\n  artifact: junit\n"
    # 作った workflow の入力と同じ物を ci.inputs に書く（段の葉の leaves も・references/ci-contract.md）
    want = "  inputs: {scope: scope, ticket: ticket, base: base, leaves: leaves}"
    if re.search(r"^\s+inputs:", t2, flags=re.M):
        t2 = re.sub(r"^\s+inputs:.*$", want, t2, count=1, flags=re.M)
    else:
        t2 = re.sub(rf"^(\s+workflow:\s*{re.escape(WF_NAME)}.*)$", rf"\g<1>\n{want}", t2, count=1, flags=re.M)
    if not re.search(r"^copy_check:", t2, flags=re.M):   # 写しの検出の設定の置き場（setup.py check が見る）
        t2 = t2.rstrip("\n") + "\ncopy_check: ci/dup-check.json   # 写しの検出（CI の速い段 copies）。使わないなら \"none: <訳>\"\n"
    if t2 != t:
        f.write_text(t2, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(prog="init_ci.py")
    ap.add_argument("--root", default=".")
    ap.add_argument("--detect", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    root = pathlib.Path(a.root).resolve()
    cfgf = root / "ci" / "ticket-ci.json"
    if cfgf.is_file() and not a.detect:
        cfg = json.loads(cfgf.read_text(encoding="utf-8"))
        print(f"組は {cfgf.relative_to(root)} を使う（見分け直すなら --detect）")
    else:
        stacks = detect(root)
        cfg = {"_doc": "ticket-flow の組の定義（init_ci.py が作る・直してよい）。tests/exclude＝試験の形・setup＝部品を入れる命令・"
                       "run＝範囲の回（{tests}・{dirs}・{junit}）・full＝全部の回", "tickets": tickets_cfg(root), "stacks": stacks or [CUSTOM]}
        if not a.dry_run:
            cfgf.parent.mkdir(parents=True, exist_ok=True)
            cfgf.write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        if not stacks:
            print(f"止めた — 組を見分けられない（Python・Node・Go のどれでもない）。{cfgf.relative_to(root)} の雛形（kind: custom）に、"
                  "試験の形・命令・記録の置き場を書いて、もう一度 init_ci.py を流す", file=sys.stderr)
            return 2
    if any(s.get("kind") == "custom" and "<" in s.get("run", "") for s in cfg["stacks"]):
        print(f"止めた — {cfgf.relative_to(root)} の雛形がまだ書かれていない（<…> を埋める）", file=sys.stderr)
        return 2
    for s in cfg["stacks"]:
        print(f"組：{s['name']}（{s.get('kind')}・{s.get('version', '')}）試験の形 {s['tests']}")
        if s.get("warning"):
            print(f"  注意：{s['warning']}")
    wf = workflow(cfg, label_of(root))
    if a.dry_run:
        print(wf)
        return 0
    (root / "ci").mkdir(exist_ok=True)
    shutil.copyfile(SKILL / "assets" / "ci" / "ticket_scope.py", root / "ci" / "ticket_scope.py")
    shutil.copyfile(SKILL / "assets" / "ci" / "ci_pull.py", root / "ci" / "ci_pull.py")   # 重い試験を取りに行く形で流す台本（雛形の screens）
    shutil.copyfile(SKILL / "assets" / "ci" / "dup_check.py", root / "ci" / "dup_check.py")   # 写しの検出（速い段 copies）
    dj = root / "ci" / "dup-check.json"
    if not dj.is_file():   # 人が直した設定と台帳は消さない
        dj.write_text(json.dumps(dup_config(cfg), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    led = root / "ci" / "dup-ledger.md"
    if not led.is_file():
        led.write_text("# わざと分けている写しの台帳（ci/dup_check.py）\n\n1 行 1 組「- <ファイル>, <ファイル> — <訳>」。"
                       "訳の無い行・もう当たらない行は赤。\n", encoding="utf-8")
    wff = root / ".github" / "workflows" / WF_NAME
    wff.parent.mkdir(parents=True, exist_ok=True)
    wff.write_text(wf, encoding="utf-8")
    set_workflow_name(root)
    print(f"作った：ci/ticket-ci.json・ci/ticket_scope.py・ci/dup_check.py（設定 ci/dup-check.json・台帳 ci/dup-ledger.md）・.github/workflows/{WF_NAME}。次は ci.py trial で、この形が台で通るかを確かめる")
    return 0


if __name__ == "__main__":
    sys.exit(main())
