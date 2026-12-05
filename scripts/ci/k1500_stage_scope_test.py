#!/usr/bin/env python3
"""K-1500 の試験：段の範囲の回（scripts/ci/ci_scope.py の scope=stage・scripts/ci/ci_scope_stage.py と、v3-gate.yml の入力 scope の stage）。

  python3 scripts/ci/k1500_stage_scope_test.py        全部の行（行 ID は K1500-SS-NNN。チケット 11_tickets/K-1500.md の表と 1 対 1）

  作りものの git の写し・決まり・部品（Base・Repo など）は前からの試験 scripts/ci/ci_scope_test.py のものを読み込んで使う。
  vitest で試験を出す所（list_tests）は差し替える（渡したファイルごとの答え）。CI の定義と設定の行は本物のファイルを読む。
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import unittest

import yaml

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ci_scope  # noqa: E402
from ci_scope_test import ROOT, RULES, Base, git, parse_gh_output, ticket, write  # noqa: E402

# 作り手の目録（本物の scripts/ci/generated.json と同じ形）：作り手の台本 05_flow/gen.py・生成物 .github/workflows/gen.yml と 07_qa/out.json
GENERATED = {"generators": [{"name": "試し", "run": "python3 05_flow/gen.py", "outputs": [".github/workflows/gen.yml", "07_qa/out.json"]}]}
STOPPED = {"unit": False, "database": False, "web": False}
# 画面の組の写し（K1500-SS-010・015〜018）：G48＝apps/web/package.json の e2e:k の tests/k・G59＝apps/web/tests/skeleton
WEB_G48 = ["apps/web/tests/k/k1.spec.ts", "apps/web/tests/k/k3.spec.ts", "apps/web/tests/k/k9.spec.ts", "apps/web/tests/k/other.spec.ts"]
WEB_G59 = ["apps/web/tests/skeleton/s2.spec.ts", "apps/web/tests/skeleton/s9.spec.ts"]
WEB_SELECT = {"registry": ["11_tickets/**", "07_qa/**", "scripts/ci/ci_scope.json", ".github/**"], "all_on": ["apps/web/playwright.config.ts", "apps/web/package.json"],
              "web_own": ["apps/web/app/**"], "web_tests": ["apps/web/tests/**"],
              "gates": {"70": {"tests": ["apps/web/tests/fidelity/fidelity.spec.ts"], "on": ["04_design/fidelity.json"], "always_when_enrolled": True}}}
WEB_RULES = {**RULES, "jobs": {**RULES["jobs"], "web": {"packages": ["w", "web"], "paths": ["07_qa/specs/web/**"]}}, "web_select": WEB_SELECT}


class StageScopeTest(Base):
    """K-1500（2026-12-03・代表の決め）：段の CI は範囲の回（段の葉が変えた所に関わる試験だけ）→ 緑なら全部 1 回。
    範囲の回は入力 leaves の葉ごとの tests:・ci_scope.d・changes に関わる試験の和。選べない種類の変更は全部に倒す。葉の一覧が無い・葉の md が無いは止める"""

    LT = {"apps/x/src/main.ts": ["apps/x/test/main.test.ts"], "apps/w/src/page.ts": ["apps/w/test/page.test.ts"],
          "packages/b/src/index.ts": ["packages/b/test/b.test.ts", "apps/w/test/page.test.ts"]}

    def setUp(self) -> None:
        super().setUp()
        write(self.r.dir, "scripts/ci/generated.json", json.dumps(GENERATED))
        write(self.r.dir, "05_flow/gen.py", "print('gen')\n")
        write(self.r.dir, ".github/workflows/gen.yml", "name: gen\n")
        write(self.r.dir, "07_qa/out.json", "{}\n")
        write(self.r.dir, "scripts/ci/tool.py", "print('tool')\n")
        self.r.base = self.r.commit("K-0 chore: 作り手の目録")
        self.calls: list[list[str]] = []

    def go(self, leaves: str | None = "K-1 K-2", lt=None, base: str | None = None) -> dict:
        def default_lt(files: list[str]) -> dict[str, list[str]]:
            self.calls.append(sorted(files))
            return {f: list(self.LT.get(f, [])) for f in files}
        return ci_scope.plan(str(self.r.dir), base or self.r.base, "HEAD", "stage", rules=RULES, tickets_dir=str(self.r.dir / "11_tickets"),
                             list_tests=lt or default_lt, db_tests=lambda: ["packages/a/test/rows.test.ts"], leaves=leaves)

    def leaves_two(self, k1: dict | None = None, k2: dict | None = None) -> None:
        """葉 K-1（x の main.ts を変える・tests: main.test.ts）と葉 K-2（b の index.ts を変える・tests: なし）を別のコミットで"""
        self.r.commit("K-1 feat: x", apps__x__src__main_ts="export const x = 5;\n",
                      **{"11_tickets__K-1.md": ticket("K-1", ["x"], [], **{"tests": "[apps/x/test/main.test.ts]", **(k1 or {})})})
        self.r.commit("K-2 feat: b", packages__b__src__index_ts="export const b = 9;\n",
                      **{"11_tickets__K-2.md": ticket("K-2", ["b"], [], **{"tests": "[]", **(k2 or {})})})

    def assert_stop(self, p: dict, needle: str) -> None:
        self.assertEqual(p["mode"], "scoped", p["reasons"])          # 全部に倒さない
        self.assertTrue(any(needle in e and "全部には倒さず止める" in e for e in p["errors"]), p["errors"])
        self.assertEqual(p["jobs"], STOPPED)
        self.assertEqual(p["unit_shards"], 0)
        self.assertEqual(p["unit_files"], [])

    def assert_full(self, p: dict, kind: str) -> None:
        self.assertEqual(p["mode"], "full", p["reasons"])
        self.assertIn(kind, {c for c, _ in p["full_reasons"]}, p["full_reasons"])
        self.assertEqual(p["jobs"], {"unit": True, "database": True, "web": True})
        self.assertEqual(p["unit_shards"], 6)
        self.assertEqual(p["unit_files"], [])
        self.assertEqual(p["errors"], [])
        self.assertTrue(any(r.startswith("段の範囲の回：全部に倒す") for r in p["reasons"]), p["reasons"])

    def test_K1500_SS_001_union_of_leaves(self) -> None:
        self.leaves_two()
        p = self.go()
        self.assertEqual(p["mode"], "scoped", p["reasons"])
        self.assertEqual(p["errors"], [])
        self.assertEqual(p["mismatches"], [])
        self.assertEqual(p["unit_files"], ["apps/w/test/page.test.ts", "apps/x/test/main.test.ts", "packages/b/test/b.test.ts"])
        self.assertNotIn("apps/x/test/plan.test.ts", p["unit_files"])   # 関わらない所は流さない
        self.assertEqual(p["tickets"], ["K-1", "K-2"])                   # 件名の番号が 2 本でも止めない
        self.assertEqual(p["full_reasons"], [])
        self.assertEqual(p["unit_shards"], 1)
        self.assertEqual(p["coverage_args"], ["--coverage.enabled=false"])
        self.assertFalse(p["db_range"])
        self.assertEqual(p["migration_files"], [])

    def test_K1500_SS_002_leaf_scope_map(self) -> None:
        link = {"data_links": [{"paths": ["07_qa/nothing.json"], "tests": ["apps/x/test/plan.test.ts"]}]}
        self.leaves_two()
        self.r.commit("K-2 chore: 地図", **{"scripts__ci__ci_scope.d__K-2.json": json.dumps(link)})
        p = self.go()
        self.assertEqual(p["mode"], "scoped", p["reasons"])
        self.assertIn("apps/x/test/plan.test.ts", p["unit_files"])       # 葉の ci_scope.d の試験（道が変わっていなくても）
        self.assertEqual(p["full_reasons"], [])                         # 葉の地図は CI の設定に数えない
        self.assertEqual(p["errors"], [])

    def test_K1500_SS_003_leaf_changes(self) -> None:
        self.leaves_two(k1={"changes": "[apps/x/src/main.ts, apps/w/src/page.ts]"})
        p = self.go()
        self.assertEqual(p["mode"], "scoped", p["reasons"])
        self.assertIn("apps/w/src/page.ts", self.calls[0])               # 葉の changes: も使い手の選び方に渡す
        self.assertIn("apps/w/test/page.test.ts", p["unit_files"])

    def test_K1500_SS_004_bad_leaves_stop(self) -> None:
        self.leaves_two()
        for label, leaves, needle in (("空", "", "入力 leaves"), ("無い", None, "入力 leaves"), ("形でない", "K-1 $(x)", "$(x)"),
                                      ("md が無い", "K-1 K-99", "K-99")):
            with self.subTest(label):
                self.assert_stop(self.go(leaves=leaves), needle)

    def test_K1500_SS_005_full_kinds(self) -> None:
        cases = {
            "lockfile": {"pnpm_lock_yaml": "lockfileVersion: '9.0'\n# 版\n"},
            "ci": {".github__workflows__gate.yml": "name: gate\n"},
            "ci-script": {"scripts__ci__tool.py": "print('tool2')\n"},
            "shared": {"packages__a__src__more_ts": "export const m = 1;\n"},
            "design": {"04_design__tokens.json": "{}\n"},
            "design-css": {"apps__x__src__styles__main.css": "a{}\n"},
            "db": {"packages__a__migrations__0002_sql": "select 2;\n"},
            "generator": {"05_flow__gen.py": "print('gen2')\n"},
            "generator-tickets": {"scripts__tickets__build.py": "print(1)\n"},
            "unmapped": {"foo.cfg": "x\n"},
        }
        kinds = {"ci-script": "ci", "design-css": "design", "generator-tickets": "generator"}
        start = git(self.r.dir, "rev-parse", "HEAD")
        for label, files in cases.items():
            with self.subTest(label):
                git(self.r.dir, "reset", "-q", "--hard", start)
                self.leaves_two(k1={"tests": "[apps/x/test/main.test.ts, scripts/ci/x_test.py]"})
                write(self.r.dir, "scripts/ci/x_test.py", "print(1)\n")
                self.r.commit("K-2 feat: 広い", **files)
                p = self.go()
                self.assert_full(p, kinds.get(label, label))
                self.assertEqual(p["py_tests"], ["scripts/ci/x_test.py"])   # 全部の回でも段の葉の .py は照らしに載る（K-1305）
                if label == "db":
                    self.assertEqual(p["migration_files"], ["packages/a/migrations/0002.sql"])

    def test_K1500_SS_006_generated_and_leaf_wiring_not_full(self) -> None:
        self.leaves_two(k1={"tests": "[apps/x/test/main.test.ts, scripts/ci/k1_test.py]"})
        self.r.commit("K-1 chore: 結線", **{".github__workflows__gen.yml": "name: gen2\n", "07_qa__out.json": '{"a": 1}\n',
                                          "scripts__ci__g65.d__K-1.txt": "python3 scripts/ci/k1_test.py\n",
                                          "scripts__ci__k1_test.py": "print(1)\n"})
        p = self.go()
        self.assertEqual(p["mode"], "scoped", p["reasons"])
        self.assertEqual(p["full_reasons"], [])
        self.assertEqual(p["py_tests"], ["scripts/ci/k1_test.py"])
        self.assertEqual(p["errors"], [])
        # 段の葉でない番号の結線は CI の設定：全部に倒す
        self.r.commit("K-2 chore: 他の結線", **{"scripts__ci__g65.d__K-7.txt": "python3 scripts/ci/tool.py\n"})
        self.assert_full(self.go(), "ci")

    def test_K1500_SS_007_unit_selection_by_importers(self) -> None:
        self.leaves_two()
        p = self.go()
        self.assertEqual(self.calls, [["apps/x/src/main.ts", "packages/b/src/index.ts"]])   # 変えたパッケージのファイルだけを vitest に渡す
        self.assertEqual(set(p["changed_packages"]), {"b", "x"})
        self.assertEqual(set(p["affected"]), {"b", "w", "x"})            # 使い手まで（pnpm --filter "...b" と同じ）
        self.assertTrue(p["jobs"]["web"])                                # 使い手 w の組
        # 消したファイル：持ち主と使い手の試験を全部
        self.r.commit("K-2 refactor: 消す", packages__b__src__index_ts=None)
        p2 = self.go()
        for f in ("packages/b/test/b.test.ts", "apps/w/test/page.test.ts", "apps/w/test/flow.test.ts"):
            self.assertIn(f, p2["unit_files"])

    def test_K1500_SS_008_main_output(self) -> None:
        self.leaves_two()
        rules = self.r.dir / "rules.json"
        rules.write_text(json.dumps(RULES), encoding="utf-8")
        for leaves, rc, full in (("K-1 K-2", 0, "false"), ("", 1, "false")):
            with self.subTest(leaves=leaves):
                out = self.r.dir / f"gh_output_{rc}.txt"
                got = ci_scope.main(["--repo", str(self.r.dir), "--base", self.r.base, "--scope", "stage", "--leaves", leaves, "--rules", str(rules),
                                     "--tickets", str(self.r.dir / "11_tickets"), "--no-vitest", "--github-output", str(out)])
                self.assertEqual(got, rc)
                kv = parse_gh_output(out.read_text(encoding="utf-8"))
                self.assertEqual(kv["full"], full)
                self.assertEqual(kv["base"], self.r.base)
                if rc == 0:
                    self.assertIn("apps/x/test/main.test.ts", json.loads(kv["unit_files"]))
                else:
                    self.assertEqual((kv["unit"], kv["database"], kv["web"], kv["unit_shards"]), ("false", "false", "false", "0"))

    def test_K1500_SS_009_workflow_and_config(self) -> None:
        wf = (ROOT / ".github" / "workflows" / "v3-gate.yml").read_text(encoding="utf-8")
        gen = (ROOT / "05_flow" / "build_testplan.py").read_text(encoding="utf-8")
        for text in (wf, gen):
            m = re.search(r"\n      scope:\n        description: \"([^\"]*)\"\n        type: choice\n        options: \[([^\]]*)\]", text)
            self.assertIsNotNone(m)
            self.assertEqual({o.strip() for o in m.group(2).split(",")}, {"ticket", "stage", "full"})
            self.assertIn("stage＝", m.group(1))
        cfg = (ROOT / "ticket-flow.yaml").read_text(encoding="utf-8")
        self.assertRegex(cfg, r"\n  stage_range_scope: stage\n")
        self.assertRegex(cfg, r"\n    leaves: leaves\n")                    # stageq が leaves を渡す名前
        # 範囲の回でも画面の組み立ては飛ばさない・組み立てが赤なら回は赤（代表の決め：画面の組み立てが落ちたら緑と見なさない）
        jobs = yaml.safe_load(wf)["jobs"]
        build, web = jobs["web-build"], jobs["web"]
        self.assertNotIn("inputs.scope", json.dumps(build, ensure_ascii=False))          # web-build の if・段に scope の条件が無い
        self.assertNotIn(build.get("continue-on-error"), (True, "true"))
        self.assertIn("web-build", web.get("needs") or [])
        self.assertIn("needs.web-build.result == 'success'", str(web.get("if")))        # web の組は組み立てが緑のときだけ
        self.assertNotIn("always()", str(web.get("if")))
        self.assertTrue({"web_g48", "web_g59", "web_gates"} <= set(jobs["static"]["outputs"]))   # 範囲の回の画面の試験の出力
        lines = (HERE / "ci_scope_stage.py").read_text(encoding="utf-8").count("\n")
        self.assertLessEqual(lines, 800)

    def web_base(self, enrolled: bool = False) -> None:
        """画面の組の写し：apps/web（e2e:k は tests/k＝G48）・apps/web/tests/skeleton（G59）・専用の段 70（突き合わせ・always_when_enrolled）と
        それを流す CI の定義の段。enrolled なら 04_design/fidelity.json に入れた組。全部を比べる元に入れる（変えた物に数えない）"""
        files = {"apps/web/package.json": json.dumps({"name": "web", "version": "0.0.0", "scripts": {"e2e:k": "playwright test tests/k"}}),
                 "apps/web/app/k3/page.tsx": "export default function P() { return null; }\n",
                 "apps/web/components/k/Button.tsx": "export const B = 1;\n",
                 "apps/web/tests/fidelity/fidelity.spec.ts": "// 突き合わせ\n",
                 "apps/web/tests/screens/x.spec.ts": "// どの一覧にも無い画面の試験\n",
                 ".github/workflows/v3-gate.yml": "jobs:\n  web:\n    steps:\n      - run: python3 scripts/ci/web_run.py gate 70\n",
                 "11_tickets/K-3.md": ticket("K-3", ["web"], [], changes="[apps/web/app/k3/page.tsx]", tests="[apps/web/tests/k/k3.spec.ts]")}
        files.update({s: "// 画面の試験\n" for s in WEB_G48 + WEB_G59})
        if enrolled:
            files["04_design/fidelity.json"] = json.dumps({"groups": [{"id": "g", "enrolled": True}]})
        for rel, text in files.items():
            write(self.r.dir, rel, text)
        self.r.base = self.r.commit("K-0 chore: 画面の組の写し")

    def go_web(self, leaves: str = "K-1 K-2") -> dict:
        return ci_scope.plan(str(self.r.dir), self.r.base, "HEAD", "stage", rules=WEB_RULES, tickets_dir=str(self.r.dir / "11_tickets"),
                             list_tests=lambda fs: {f: list(self.LT.get(f, [])) for f in fs}, db_tests=lambda: [], leaves=leaves)

    def main_web(self, leaves: str = "K-1 K-2") -> tuple[int, dict]:
        rules = self.r.dir / "rules_web.json"
        rules.write_text(json.dumps(WEB_RULES), encoding="utf-8")
        out = self.r.dir / "gh_output_web.txt"
        rc = ci_scope.main(["--repo", str(self.r.dir), "--base", self.r.base, "--scope", "stage", "--leaves", leaves, "--rules", str(rules),
                            "--tickets", str(self.r.dir / "11_tickets"), "--no-vitest", "--github-output", str(out)])
        return rc, parse_gh_output(out.read_text(encoding="utf-8"))

    def test_K1500_SS_010_web_tests_of_leaf_to_g48_g59(self) -> None:
        self.web_base()
        self.leaves_two(k1={"tests": "[apps/x/test/main.test.ts, apps/web/tests/k/k1.spec.ts]"},
                        k2={"tests": "[apps/web/tests/skeleton/s2.spec.ts]"})
        p = self.go_web()
        self.assertEqual(p["mode"], "scoped", p["reasons"])
        self.assertEqual(p["errors"], [])
        self.assertTrue(p["jobs"]["web"])
        self.assertEqual(p["web_g48"], ["apps/web/tests/k/k1.spec.ts"])           # ちょうどそれ（k/other.spec.ts・k3.spec.ts は流さない）
        self.assertEqual(p["web_g59"], ["apps/web/tests/skeleton/s2.spec.ts"])
        self.assertNotIn("apps/web/tests/k/k1.spec.ts", p["unit_files"])
        rc, kv = self.main_web()                                                   # CI の定義が読む出力（static の outputs の web_g48・web_g59）
        self.assertEqual(rc, 0, kv)
        self.assertEqual((kv["web"], kv["full"]), ("true", "false"))
        self.assertEqual(json.loads(kv["web_g48"]), ["apps/web/tests/k/k1.spec.ts"])
        self.assertEqual(json.loads(kv["web_g59"]), ["apps/web/tests/skeleton/s2.spec.ts"])

    def test_K1500_SS_011_tool_failure_stops(self) -> None:
        self.leaves_two()

        def boom(_files: list[str]) -> dict:
            raise ci_scope.ToolError("vitest_related.mjs が 1 で終わった")
        self.assert_stop(self.go(lt=boom), "tool")

    def test_K1500_SS_012_bad_base_stops(self) -> None:
        self.leaves_two()
        self.assert_stop(self.go(base="0" * 40), "base")

    def test_K1500_SS_013_leaf_tests_glob_without_match(self) -> None:
        self.leaves_two(k2={"tests": "[apps/x/test/nai*.test.ts]"})
        p = self.go()
        self.assertEqual(p["mode"], "scoped", p["reasons"])
        self.assertEqual(p["errors"], [])                                # 止めない：その葉の行だけが照らしで赤（全部の回と同じ）
        self.assertTrue(any("K-2" in r and "nai*.test.ts" in r for r in p["reasons"]), p["reasons"])

    def test_K1500_SS_014_integration_of_leaf(self) -> None:
        self.leaves_two()
        self.r.commit("K-9 test: 中間", **{"11_tickets__K-9.md": ticket("K-9", [], kind="QA", depends_on="[K-1]", tests="[apps/w/test/flow.test.ts]")})
        p = self.go()
        self.assertIn("apps/w/test/flow.test.ts", p["unit_files"])       # 葉で依存がそろう中間・統合の試験
        self.assertIn("K-9", p["integration"])

    def test_K1500_SS_015_web_tests_outside_lists_stop(self) -> None:
        self.web_base()
        self.leaves_two(k1={"tests": "[apps/x/test/main.test.ts, apps/web/tests/screens/x.spec.ts]"})
        p = self.go_web()
        self.assertEqual(p["mode"], "scoped", p["reasons"])                       # 全部に倒さない
        self.assertTrue(any(e.startswith("web の組を流すはずの変更なのに") for e in p["errors"]), p["errors"])
        self.assertEqual(p["jobs"], STOPPED)                                       # 黙って飛ばさず止める
        self.assertEqual((p["web_g48"], p["web_g59"]), ([], []))
        rc, kv = self.main_web()
        self.assertEqual(rc, 1)
        self.assertEqual(kv["web"], "false")

    def test_K1500_SS_016_web_code_changed_by_leaf(self) -> None:
        self.web_base()
        self.leaves_two()
        self.r.commit("K-2 feat: 画面", **{"apps__web__app__k3__page.tsx": "export default function P() { return 1; }\n"})
        p = self.go_web()
        self.assertEqual(p["mode"], "scoped", p["reasons"])
        self.assertEqual(p["errors"], [])
        self.assertTrue(p["jobs"]["web"])
        self.assertEqual(p["web_g48"], ["apps/web/tests/k/k3.spec.ts"])           # その道を changes: に持つチケット（K-3）の試験だけ
        self.assertEqual(p["web_g59"], [])
        # 画面の共通の道（app/・tests/ の外）を変える：どの画面が使うか決められないので G48・G59 を全部
        self.r.commit("K-2 feat: 部品", **{"apps__web__components__k__Button.tsx": "export const B = 2;\n"})
        p2 = self.go_web()
        self.assertEqual(p2["mode"], "scoped", p2["reasons"])
        self.assertEqual(p2["errors"], [])
        self.assertEqual((p2["web_g48"], p2["web_g59"]), (sorted(WEB_G48), sorted(WEB_G59)))

    def test_K1500_SS_017_fidelity_gate_when_web_runs(self) -> None:
        self.web_base(enrolled=True)
        self.leaves_two(k1={"tests": "[apps/x/test/main.test.ts, apps/web/tests/k/k1.spec.ts]"})
        p = self.go_web()
        self.assertEqual(p["errors"], [])
        self.assertTrue(p["jobs"]["web"])
        self.assertEqual(p["web_gates"], {"70": ["apps/web/tests/fidelity/fidelity.spec.ts"]})   # 見た目の突き合わせは web の組が起きる回に必ず
        rc, kv = self.main_web()
        self.assertEqual(rc, 0, kv)
        self.assertEqual(json.loads(kv["web_gates"]), {"70": ["apps/web/tests/fidelity/fidelity.spec.ts"]})

    def test_K1500_SS_018_integration_and_link_web_tests(self) -> None:
        self.web_base()
        self.leaves_two(k1={"tests": "[apps/x/test/main.test.ts, apps/web/tests/k/k1.spec.ts]"})
        link = {"data_links": [{"paths": ["07_qa/nothing.json"], "tests": ["apps/web/tests/skeleton/s9.spec.ts"]}]}
        self.r.commit("K-9 test: 中間", **{"11_tickets__K-9.md": ticket("K-9", [], kind="QA", depends_on="[K-1]", tests="[apps/web/tests/k/k9.spec.ts]"),
                                         "scripts__ci__ci_scope.d__K-2.json": json.dumps(link)})
        p = self.go_web()
        self.assertEqual(p["errors"], [])
        self.assertIn("K-9", p["integration"])
        self.assertEqual(p["web_g48"], ["apps/web/tests/k/k1.spec.ts", "apps/web/tests/k/k9.spec.ts"])   # 中間・統合の画面の試験も（葉でなくても）
        self.assertEqual(p["web_g59"], ["apps/web/tests/skeleton/s9.spec.ts"])   # 葉の ci_scope.d の data_links の画面の試験
        rc, kv = self.main_web()
        self.assertEqual(rc, 0, kv)
        self.assertIn("apps/web/tests/k/k9.spec.ts", json.loads(kv["web_g48"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
