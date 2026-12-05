#!/usr/bin/env python3
"""新しいプロジェクトの CI を素早く正しく組む部分の試験（init_ci.py・ci/ticket_scope.py・ci.py trial）。

  python3 tests/test_init_ci.py

本物の git の上で、作り物の GitHub（tests/fake_gh.py）を使う。言語の道具（pytest・vitest など）は流さず、組の見分け・作る workflow・
範囲の決め方・流す命令・お試しの流れを確かめる。本物の台で流す確かめは、見本のプロジェクトで ci.py trial を流して行う。
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import unittest

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_e2e as base  # noqa: E402

S = base.S

SAMPLE = {
    "pyproject.toml": "[project]\nname = 'x'\nrequires-python = '>=3.11'\n",
    "requirements.txt": "pytest==8.3.3\n",
    "tests/test_a.py": "def test_a():\n    assert True\n",
    "package.json": json.dumps({"name": "x", "devDependencies": {"vitest": "^3.2.0", "@playwright/test": "^1.56.0"}}),
    "pnpm-lock.yaml": "lockfileVersion: '9.0'\n",
    ".nvmrc": "22\n",
    "src/a.test.ts": "import { test } from 'vitest';\ntest('a', () => {});\n",
    "playwright.config.ts": "export default { testDir: './e2e' };\n",
    "e2e/home.spec.ts": "import { test } from '@playwright/test';\ntest('home', async () => {});\n",
    "go.mod": "module example.com/x\n\ngo 1.22\n",
    "pkg/a_test.go": "package pkg\nimport \"testing\"\nfunc TestA(t *testing.T) {}\n",
}


class InitCI(base.E2E):
    def init(self, *a, ok=True):
        return self.sh([sys.executable, str(S / "init_ci.py"), "--root", str(self.repo), *a], ok=ok)

    def scope(self, *a, env=None, ok=True):
        p = subprocess.run([sys.executable, str(self.repo / "ci" / "ticket_scope.py"), *a], cwd=self.repo,
                           env={**self.env, **(env or {})}, capture_output=True, text=True)
        if ok:
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p

    def commit_main(self, msg):
        """本線への土台づくりのコミット（本線の守りのフックを、通しの試験と同じく取り込みの印で通す）"""
        self.git(self.repo, "add", "-A")
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", msg], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True,
                       capture_output=True)

    def sample(self):
        self.write(self.repo, SAMPLE)
        self.commit_main("chore: 見本")

    # ── CI を自動で作る ──
    def test_24_init_ci_detects_stacks_and_writes_workflow(self):
        self.sample()
        out = self.init().stdout
        cfg = json.loads((self.repo / "ci/ticket-ci.json").read_text())
        st = {s["name"]: s for s in cfg["stacks"]}
        self.assertEqual(set(st), {"python", "vitest", "playwright", "go"}, out)
        self.assertIn("e2e/**/*.spec.ts", st["playwright"]["tests"])
        self.assertIn("e2e/**", st["vitest"].get("exclude", []), "画面の試験の置き場は vitest から外す")
        self.assertIn("pnpm", " ".join(st["vitest"]["setup"]), "lockfile から部品の入れ方を決める")
        self.assertEqual(st["go"]["version"], "1.22")
        self.assertEqual(st["vitest"]["version"], "22")
        for s in st.values():
            self.assertIn("{junit}", s["run"] + s["full"], s["name"])
        self.assertTrue((self.repo / "ci/ticket_scope.py").is_file(), "範囲の台本をプロジェクトに置く（CI の台にスキルは無い）")
        wf = yaml.safe_load((self.repo / ".github/workflows/ticket-ci.yml").read_text())
        on = wf.get("on", wf.get(True))
        self.assertEqual(set(on["workflow_dispatch"]["inputs"]), {"scope", "ticket", "base", "leaves"})
        self.assertIn("tf-trial/**", on["push"]["branches"], "お試しは push で動く（本線に入れる前に試せる）")
        jobs = wf["jobs"]
        for name, j in jobs.items():
            self.assertEqual(j["runs-on"], ["self-hosted", "linux-vm"], name)
        for s in st:
            j = jobs[s]
            self.assertIn("scope", j["needs"])
            up = [x for x in j["steps"] if "upload-artifact" in str(x.get("uses", ""))]
            self.assertEqual(len(up), 1, s)
            self.assertEqual(up[0].get("if"), "always()")
            self.assertEqual(up[0]["with"]["name"], f"junit-{s}")
        self.assertEqual(set(jobs["junit"]["needs"]), set(st) | {"copies"})
        # 写しの検出（速い段 copies）：台本・設定・台帳を置き、設定に copy_check を書き、作った設定で流すと読んで緑
        self.assertNotIn("needs", jobs["copies"], "写しの検出は何も待たない（速い段）")
        self.assertIn("ci/dup_check.py", str(jobs["copies"]["steps"]))
        dup = json.loads((self.repo / "ci/dup-check.json").read_text())
        self.assertIn("**/*.py", dup["include"])
        self.assertIn("**/*.go", dup["include"])
        self.assertTrue(any("test_" in g for g in dup["exclude"]), "試験は既定で読まない（準備の形が似る）")
        self.assertTrue((self.repo / "ci/dup-ledger.md").is_file())
        self.assertIn("copy_check: ci/dup-check.json", (self.repo / "ticket-flow.yaml").read_text())
        r = subprocess.run([sys.executable, str(self.repo / "ci/dup_check.py"), "--root", str(self.repo)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("緑", r.stdout)
        self.assertIn("always()", str(jobs["junit"]["if"]))
        self.assertIn("ticket-ci.yml", (self.repo / "ticket-flow.yaml").read_text(), "ticket-flow の設定の workflow を合わせる")
        sys.path.insert(0, str(S))
        import common  # noqa: PLC0415
        import setup as setup_mod  # noqa: PLC0415
        self.assertEqual(setup_mod.workflow_problems(self.repo, common.Ctx(self.repo).cfg), [], "作った workflow は setup.py check の契約の検査を通る")
        cfg = common.Ctx(self.repo).cfg                                    # ci.inputs に書いた入力が workflow に無ければ、直し方つきで赤（K-1305）
        cfg["ci"]["inputs"] = {**cfg["ci"]["inputs"], "leaves": "stage_leaves"}
        bad = [p for p in setup_mod.workflow_problems(self.repo, cfg) if "stage_leaves" in p]
        self.assertTrue(bad and "on.workflow_dispatch.inputs に stage_leaves を足すか" in bad[0], bad)
        before = {p: (self.repo / p).read_text() for p in ("ci/ticket-ci.json", ".github/workflows/ticket-ci.yml", "ci/dup-check.json", "ticket-flow.yaml")}
        self.init()
        self.assertEqual(before, {p: (self.repo / p).read_text() for p in before}, "2 回流しても変わらない（人が直した設定を消さない）")

    def test_24_init_ci_unknown_project_stops_with_template(self):
        self.write(self.repo, {"Makefile": "test:\n\techo ok\n"})
        out = self.init(ok=False)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("ci/ticket-ci.json", out.stdout + out.stderr, "見分けられないときは、書く所を言って止める")
        cfg = json.loads((self.repo / "ci/ticket-ci.json").read_text())
        self.assertEqual(cfg["stacks"][0]["kind"], "custom", "雛形を置く")

    # ── 範囲の最初の形 ──
    def test_25_ticket_scope_plan_and_exec(self):
        self.sample()
        self.init()
        self.commit_main("chore: CI")
        base_sha = self.git(self.repo, "rev-parse", "HEAD")
        self.write(self.repo, {"tickets/K-40.md": "---\nid: K-40\ntests: [tests/test_k40.py]\n---\n| K40-API-001 | 動く |\n",
                               "tests/test_k40.py": "def test_K40_API_001():\n    assert True\n",
                               "src/b.test.ts": "import { test } from 'vitest';\ntest('b', () => {});\n",
                               "src/app.ts": "export const a = 1;\n"})
        self.commit_main("K-40 test: 試験")
        env = {"TF_SCOPE": "ticket", "TF_TICKET": "K-40", "TF_BASE": base_sha}
        plan = json.loads(self.scope("plan", env=env).stdout)
        self.assertEqual(plan["python"], {"run": True, "tests": ["tests/test_k40.py"]})
        self.assertEqual(plan["vitest"], {"run": True, "tests": ["src/app.ts", "src/b.test.ts"]}, "変えた試験と、関係する試験を道具が選ぶための変えたファイル")
        self.assertFalse(plan["playwright"]["run"])
        self.assertFalse(plan["go"]["run"])
        full = json.loads(self.scope("plan", env={"TF_SCOPE": "full"}).stdout)
        self.assertTrue(all(v == {"run": True, "tests": "ALL"} for k, v in full.items() if k != "base"), full)
        red_sha = self.git(self.repo, "rev-parse", "HEAD")                         # 赤を直した 2 回目も全部（前の形の入力が来ても絞らない）
        again = json.loads(self.scope("plan", env={"TF_SCOPE": "full", "TF_RERUN": "K40-API-001", "TF_SINCE": red_sha}).stdout)
        self.assertEqual(again, full)
        r = self.scope("plan", env={**env, "TF_TICKET": "K-41"}, ok=False)
        self.assertNotEqual(r.returncode, 0, "チケットが無ければ止める")
        self.write(self.repo, {"tickets/K-42.md": "---\nid: K-42\ntests: [docs/x.md]\n---\n"})
        self.commit_main("K-42 docs")
        r = self.scope("plan", env={**env, "TF_TICKET": "K-42"}, ok=False)
        self.assertIn("どの組", r.stdout + r.stderr, "tests: がどの組の試験にも当たらなければ止める（全部に倒さない）")
        # お試しの枝（push で動く）：枝の名前からチケット・既定の枝との分かれ目から比べる元
        self.git(self.repo, "push", "-q", "origin", "HEAD:refs/heads/tf-trial/K-40")
        self.git(self.repo, "fetch", "-q", "origin")
        push = json.loads(self.scope("plan", env={"TF_SCOPE": "", "GITHUB_REF_NAME": "tf-trial/K-40", "TF_DEFAULT": "main"}).stdout)
        self.assertTrue(push["python"]["run"])
        # 流す命令
        cmd = self.scope("exec", "python", "--dry-run", env={"TF_TESTS": json.dumps(["tests/test_k40.py"]), "GITHUB_WORKSPACE": "/w"}).stdout
        self.assertIn("tests/test_k40.py", cmd)
        self.assertIn("/w/junit/python.xml", cmd)
        allc = self.scope("exec", "python", "--dry-run", env={"TF_TESTS": "ALL", "GITHUB_WORKSPACE": "/w"}).stdout
        self.assertNotIn("tests/test_k40.py", allc)
        goc = self.scope("exec", "go", "--dry-run", env={"TF_TESTS": json.dumps(["pkg/a_test.go"]), "GITHUB_WORKSPACE": "/w"}).stdout
        self.assertIn("./pkg", goc, "Go はファイルでなくパッケージの置き場で流す")

    # ── お試しの CI ──
    def test_26_trial_pushes_branch_judges_each_stack_and_cleans_up(self):
        self.sample()
        self.init()   # 作った CI はまだコミットしない（手順：お試しが緑なら最初のチケットで本線に入れる）
        main_before = self.git(self.repo, "rev-parse", "work")
        out = self.ci("trial")
        text = out.stdout + out.stderr
        for s in ("python", "vitest", "playwright", "go"):
            self.assertIn(f"{s}：OK", text)
        self.assertEqual(self.git(self.repo, "rev-parse", "work"), main_before, "本線は動かない")
        heads = self.sh(["git", "--git-dir", str(self.remote), "for-each-ref", "--format=%(refname)", "refs/heads/tf-trial"]).stdout.strip()
        self.assertEqual(heads, "", "お試しの枝は消す")
        self.assertEqual(self.dispatches(), [], "お試しは push で動く（workflow を本線に入れる前でも試せる）")
        pushed = (self.fake_state / "pushed-files.txt").read_text()
        self.assertIn("ci/ticket_scope.py", pushed, "まだコミットしていない CI のファイルを、お試しの枝に持ち込む")
        self.assertIn(".github/workflows/ticket-ci.yml", pushed)
        self.assertTrue((self.repo / "ci/ticket-ci.json").is_file(), "作業ツリーの CI のファイルは残す")
        # 落ちる組があれば、その組の名前を出して赤。--adopt でも本線には入れない
        (self.fake_state / "fail_rows").write_text("TF1-VITEST-001\n")
        out = self.ci("trial", "--adopt", ok=False)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("vitest", out.stdout + out.stderr)
        self.assertEqual(self.git(self.repo, "rev-parse", "work"), main_before, "赤なら本線に入れない")
        # 緑なら --adopt で、確かめたのと同じ CI のファイルを本線に入れて上げる（最初のチケットの前の土台・作業場所は片付く）
        (self.fake_state / "fail_rows").unlink()
        self.ci("trial", "--adopt")
        self.assertNotEqual(self.git(self.repo, "rev-parse", "work"), main_before)
        files = self.git(self.repo, "show", "--name-only", "--format=", "work").split()
        for f in ("ci/ticket-ci.json", "ci/ticket_scope.py", ".github/workflows/ticket-ci.yml", "ticket-flow.yaml"):
            self.assertIn(f, files)
        self.assertNotIn("tickets/TF-1.md", files, "お試しのチケットと試験は入れない")
        self.assertEqual(self.git(self.repo, "status", "--porcelain", "--", "ci", ".github", "ticket-flow.yaml"), "", "作業場所は片付く")
        remote_main = self.sh(["git", "--git-dir", str(self.remote), "rev-parse", "main"]).stdout.strip()
        self.assertEqual(remote_main, self.git(self.repo, "rev-parse", "work"), "GitHub の本線にも上げる")

    # ── 各道具の元からある「関係する試験」の選び方（調べもの 2026-11-12・本物の vitest／Playwright で選ばれ方を確かめた） ──
    def test_27_native_related_selection(self):
        self.sample()
        self.init()
        st = {s["name"]: s for s in json.loads((self.repo / "ci/ticket-ci.json").read_text())["stacks"]}
        self.assertEqual(st["vitest"]["select"], "vitest-related")
        self.assertEqual(st["playwright"]["select"], "playwright-only-changed")
        self.assertEqual(st["python"].get("select", "files"), "files", "Python・Go は試験のファイルで選ぶ（testmon は合否に向かない）")
        self.commit_main("chore: CI")
        base_sha = self.git(self.repo, "rev-parse", "HEAD")
        self.write(self.repo, {"tickets/K-50.md": "---\nid: K-50\ntests: [src/k50.test.ts]\n---\n| K50-UNIT-001 | 動く |\n",
                               "src/k50.test.ts": "import { test } from 'vitest';\ntest('K50-UNIT-001', () => {});\n",
                               "src/lib.ts": "export const x = 2;\n", "package.json": json.dumps({"name": "x", "devDependencies": {"vitest": "^3.2.0", "@playwright/test": "^1.56.0"}, "v": 2}),
                               "e2e/helper.ts": "export const h = 2;\n"})
        self.commit_main("K-50 test: 試験")
        env = {"TF_SCOPE": "ticket", "TF_TICKET": "K-50", "TF_BASE": base_sha}
        plan = json.loads(self.scope("plan", env=env).stdout)
        self.assertTrue(plan["vitest"]["run"], "試験でない変更（src/lib.ts）でも、vitest の組は道具に関係する試験を選ばせる")
        self.assertEqual(sorted(plan["vitest"]["tests"]), ["src/k50.test.ts", "src/lib.ts"], "設定・lockfile（package.json）は渡さない（渡すと道具が全部に倒す）")
        self.assertTrue(plan["playwright"]["run"], "画面の試験の置き場の共通部品を変えた")
        self.assertEqual(plan["base"], base_sha, "流す段が --only-changed に使う比べる元")
        v = self.scope("exec", "vitest", "--dry-run", env={"TF_TESTS": json.dumps(plan["vitest"]["tests"]), "TF_BASE": base_sha, "GITHUB_WORKSPACE": "/w"}).stdout
        self.assertIn("vitest related", v)
        self.assertIn("--exclude", v)
        self.assertIn("e2e/**", v, "画面の試験の置き場は vitest から外す")
        self.assertIn("--passWithNoTests", v, "関係する試験が 0 本でも、チケットの試験の判定は記録で行う")
        pw = self.scope("exec", "playwright", "--dry-run", env={"TF_TESTS": json.dumps(plan["playwright"]["tests"]), "TF_BASE": base_sha, "GITHUB_WORKSPACE": "/w"}).stdout
        self.assertIn(f"--only-changed={base_sha}", pw)
        self.assertIn("--list", pw, "先に一覧を取り、チケットの試験と合わせてから流す（一緒に指定すると両方を満たす物だけになる）")

    def test_28_github_account_is_used_for_gh_and_git(self):
        """gh のアカウントを使い分ける人：プロジェクトの設定 github_account のアカウントで gh も git の上げ下ろしも動く"""
        cfg = self.repo / "ticket-flow.yaml"
        cfg.write_text(cfg.read_text() + "github_account: other-account\n")
        sys.path.insert(0, str(S))
        import common  # noqa: PLC0415
        env = dict(os.environ)
        try:
            os.environ["PATH"] = self.env["PATH"]
            os.environ["FAKE_GH_DIR"] = self.env["FAKE_GH_DIR"]
            os.environ.pop("GH_TOKEN", None)
            common.Ctx(self.repo)
            self.assertEqual(os.environ.get("GH_TOKEN"), "token-for-other-account", "gh と git（gh の資格の受け渡し）が同じアカウントで動く")
        finally:
            os.environ.clear()
            os.environ.update(env)
        (self.fake_state / "no_account").write_text("1")
        try:
            os.environ["PATH"] = self.env["PATH"]
            os.environ["FAKE_GH_DIR"] = self.env["FAKE_GH_DIR"]
            os.environ.pop("GH_TOKEN", None)
            with self.assertRaises(common.FlowError) as e:
                common.Ctx(self.repo)
            self.assertIn("other-account", str(e.exception), "そのアカウントでログインしていなければ止める（gh auth login -h github.com で足す）")
        finally:
            os.environ.clear()
            os.environ.update(env)


for _n in [n for n in dir(base.E2E) if n.startswith("test_")]:   # 通しの試験は test_e2e.py が流す（ここでは流し直さない）
    setattr(InitCI, _n, None)

if __name__ == "__main__":
    unittest.main(verbosity=2)
