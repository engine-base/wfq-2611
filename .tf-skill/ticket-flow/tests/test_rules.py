"""決まりの台帳の決まりを機械で見る検査（ticket_rules・leaf_rules・project_rules）：わざと破った例は赤、正しい例は緑"""
import json
import re
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

S = pathlib.Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(S))
import leaf_rules  # noqa: E402
import project_rules  # noqa: E402
import ticket_rules  # noqa: E402
from common import Ctx, FlowError, parse_ticket  # noqa: E402

CFG = """\
mainline: work
tickets: {dir: tickets, file: "{id}.md"}
ci: {workflow: ci.yml, artifact: junit, web_rows: "-UI-"}
"""
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@example.invalid"}

GOOD = """---
id: K-1
title: 一覧を開く
assignee: 作る人
due: 2026-12-04
estimate_hours: 1.0
estimate_basis: 実測 K-0 の 40 分から
screens: [list]
apis: [listTickets]
tests: [tests/k1.spec.ts]
changes: [src/app.ts]
depends_on: []
---
分類: ZZ

| G | 判定 |
|---|---|
| G-11 | N/A：外の資源を使わない |
| G-12 | 該当 K1-UI-002 |
| G-13 | N/A：組み合わせる機能が無い |
| G-14 | N/A：口座を扱わない |
| G-15 | N/A：外のプロセスを使わない |
| G-16 | N/A：同時に増える資源が無い |

## 決める人に聞くこと

- 無し

## 速さ（今の値と目標の値）

| 何 | 今の値 | 目標の値 |
|---|---|---|
| 一覧の答え | 120ms | 200ms 以内 |

同じ形の所を全部出した：

```search
git grep -n "VALUE" -- src  → 1 件
```

## テストの型（分類 ZZ）

- TP-ZZ-01：K1-UI-001
- 要らない: TP-ZZ-02 この一覧は並べ替えを持たない

## テスト仕様

| 行 | 期待結果 |
|---|---|
| K1-UI-001 | 一覧が出る |
| K1-UI-002 | 開いた直後に押しても出る |
"""
SPEC_GOOD = "test('K1-UI-001', async ({page}) => { expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBe(0) })\n"
PATTERNS_LOCAL = {"categories": {"ZZ": "一覧"}, "patterns": [
    {"id": "TP-ZZ-01", "category": "ZZ", "branch": "空の一覧"}, {"id": "TP-ZZ-02", "category": "ZZ", "branch": "並べ替え"}]}
FLOW = {"screens": [{"id": "list", "acts": ["A01"], "purpose": "チケットの一覧を開いて今の様子を見る（並べて選ぶ）"},
                    {"id": "bare", "acts": [], "purpose": "短い"}]}


class Repo(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="tf-rules-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.r = self.tmp / "repo"
        self.r.mkdir()
        self.git("init", "-q", "-b", "work")
        self.write({"ticket-flow.yaml": CFG, "src/app.ts": "export const VALUE = 1\n", "flow.json": json.dumps(FLOW, ensure_ascii=False),
                    "test-patterns.local.json": json.dumps(PATTERNS_LOCAL, ensure_ascii=False)})
        self.commit("chore: 土台")

    def git(self, *a, cwd=None):
        r = subprocess.run(["git", "-C", str(cwd or self.r), *a], capture_output=True, text=True, env=ENV)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def write(self, files: dict, root=None):
        for k, v in files.items():
            p = (root or self.r) / k
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(v, encoding="utf-8")

    def commit(self, msg: str, root=None):
        self.git("add", "-A", cwd=root)
        self.git("commit", "-qm", msg, cwd=root)

    def ctx(self, extra: str = "") -> Ctx:
        if extra:
            (self.r / "ticket-flow.yaml").write_text(CFG + extra, encoding="utf-8")
        return Ctx(self.r)


class TicketRules(Repo):
    def cut(self, md: str, spec: str = SPEC_GOOD, extra: str = "") -> list[str]:
        self.write({"tickets/K-1.md": md, "tests/k1.spec.ts": spec})
        self.commit("K-1 test: チケットと試験")
        c = self.ctx(extra)
        t = parse_ticket(md, "K-1", c.cfg)
        probs = ticket_rules.check(c, "K-1", md, t, "HEAD")
        return probs + ticket_rules.search_recount(c, md, self.r)

    def red(self, probs, rid, word=""):
        self.assertTrue(any(p.startswith(rid) and word in p for p in probs), f"{rid} {word} が赤にならない：{probs}")

    def test_good_ticket_is_green(self):
        self.assertEqual(self.cut(GOOD), [])

    def test_r052_too_many_rows_or_changes(self):
        rows = "".join(f"| K1-UI-{i:03d} | 出る |\n" for i in range(3, 33))
        self.red(self.cut(GOOD + rows), "R-052", "行が 32")
        many = ", ".join(f"src/f{i}.ts" for i in range(16))
        self.red(self.cut(re.sub(r"^changes: \[.*\]$", f"changes: [{many}]", GOOD, flags=re.M)), "R-052", "触るファイルが 16")   # 分け方は触るファイルの数で機械が（見込みの時間では分けない）
        self.assertFalse([x for x in self.cut(GOOD.replace("estimate_hours: 1.0", "estimate_hours: 9")) if x.startswith("R-052")])   # 書き手の見込みは見ない
        with self.ctx().locked() as st:                                                  # 精査を記録した葉は記録の時の決まりで見る（触るファイルの上限は新しく切る葉だけ）
            st.setdefault("cut_reviews", {})["K-1"] = {"ref": "HEAD"}
        self.assertFalse([x for x in self.cut(re.sub(r"^changes: \[.*\]$", f"changes: [{many}]", GOOD, flags=re.M)) if x.startswith("R-052")])

    def test_r054_perf_table(self):
        self.red(self.cut(GOOD.replace("今の値", "いま").replace("目標の値", "めあて")), "R-054")
        self.assertFalse([p for p in self.cut(GOOD.replace("screens: [list]", "screens: []").replace("apis: [listTickets]", "apis: []")
                                               .replace("今の値", "いま")) if p.startswith("R-054")])

    def test_r094_state_table(self):
        md = GOOD + "\n列 expires_at を見る\n"
        self.red(self.cut(md), "R-094", "表が無い")
        md2 = md + "\n### 状態 × 入口 × 利用者の状態\n\n| 状態 | 入口 | 結果 |\n|---|---|---|\n| 期限切れ | 画面 |  |\n"
        self.red(self.cut(md2), "R-094", "空きマス")
        md3 = md + "\n### 状態 × 入口 × 利用者の状態\n\n| 状態 | 入口 | 結果 |\n|---|---|---|\n| 期限切れ | 画面 | K1-UI-002 |\n"
        self.assertFalse([p for p in self.cut(md3) if p.startswith("R-094")])

    def test_r095_patterns(self):
        self.red(self.cut(GOOD.replace("- 要らない: TP-ZZ-02 この一覧は並べ替えを持たない\n", "")), "R-095", "TP-ZZ-02")
        self.red(self.cut(GOOD.replace("分類: ZZ", "")), "R-095", "分類")

    def test_r100_prep_items(self):
        md = GOOD.replace("title: 一覧を開く", "title: 開発の環境をそろえる")
        self.red(self.cut(md), "R-100", "アカウント")
        items = "".join(f"- {x}：要らない — この版では外の申し込みが無い\n" for x in ticket_rules.PREP_ITEMS)
        self.assertFalse([p for p in self.cut(md + items) if p.startswith("R-100")])

    def test_r101_assignee(self):
        self.red(self.cut(GOOD.replace("assignee: 作る人", "assignee: claude-session-3")), "R-101", "AI")
        self.red(self.cut(GOOD.replace("assignee: 作る人\n", "")), "R-101", "無い")

    def test_r107_search_fence_and_recount(self):
        self.red(self.cut(GOOD.replace("→ 1 件", "→ 5 件")), "R-107", "書いたのは 5 件")
        self.red(self.cut(GOOD.replace("```search\ngit grep -n \"VALUE\" -- src  → 1 件\n```\n", "")), "R-107", "囲み")
        self.red(self.cut(GOOD.replace('git grep -n "VALUE" -- src  → 1 件', 'git grep -n VALUE -- src; rm -rf src  → 1 件')), "R-107", "数え直せない")
        self.red(self.cut(GOOD.replace("→ 1 件", "→ たくさん")), "R-107", "<数> 件")
        self.assertFalse([p for p in self.cut(GOOD.replace('git grep -n "VALUE" -- src  → 1 件', 'git grep -n "VALUE" -- src | wc -l  → 1 件'))
                          if p.startswith("R-107")])
        self.assertTrue((self.r / "src" / "app.ts").is_file(), "流さない命令は流れていない")

    def test_r117_open_question(self):
        self.red(self.cut(GOOD.replace("- 無し", "- 一覧に消した物を出すか")), "R-117", "残っている")
        self.red(self.cut(GOOD.replace("## 決める人に聞くこと\n\n- 無し\n", "")), "R-117", "無い")
        (self.r / ".ticket-flow").mkdir(exist_ok=True)
        (self.r / ".ticket-flow" / "answers.jsonl").write_text('{"id": "0123456789ab", "answer": "出さない"}\n')
        self.assertFalse([p for p in self.cut(GOOD.replace("- 無し", "- 一覧に消した物を出すか → 出さない answer=0123456789ab")) if p.startswith("R-117")])

    def test_r117_stage_blocks_open_questions(self):
        self.cut(GOOD.replace("- 無し", "- 一覧に消した物を出すか"))
        self.assertIn("K-1", ticket_rules.stage_questions(self.ctx(), "HEAD", ["K-1"]) or "")
        self.cut(GOOD)
        self.assertIsNone(ticket_rules.stage_questions(self.ctx(), "HEAD", ["K-1"]))

    def test_r120_g_items(self):
        self.red(self.cut(GOOD.replace("| G-14 | N/A：口座を扱わない |\n", "")), "R-120", "G-14")
        self.red(self.cut(GOOD.replace("| G-16 | N/A：同時に増える資源が無い |", "| G-16 |  |")), "R-120", "G-16")

    def test_r142_r143_screens_from_flow(self):
        self.red(self.cut(GOOD.replace("screens: [list]", "screens: [nowhere]")), "R-142", "nowhere")
        p = self.cut(GOOD.replace("screens: [list]", "screens: [bare]"))
        self.red(p, "R-142", "行為")
        self.red(p, "R-143", "purpose")

    def test_r205_surface_and_one_op_per_row(self):
        self.red(self.cut(GOOD.replace("screens: [list]", "screens: [list, a, b, c]").replace("今の値", "今の値")), "R-205", "画面と口")
        self.red(self.cut(GOOD.replace("| K1-UI-002 | 開いた直後に押しても出る |", "| K1-UI-002 | 開く → 押す → 閉じる → 開く → 消す |")), "R-205", "4 つ")

    def test_test_file_shapes(self):
        self.red(self.cut(GOOD, SPEC_GOOD.replace("scrollWidth", "offsetWidth")), "R-132")
        fn_only = GOOD.replace("K1-UI-", "K1-FS-").replace("screens: [list]", "screens: []")
        spec = SPEC_GOOD.replace("scrollWidth", "offsetWidth").replace("K1-UI-", "K1-FS-")
        self.assertFalse([x for x in self.cut(fn_only, spec) if x.startswith("R-132")])
        self.assertFalse([x for x in self.cut(fn_only, spec + "// a\n", extra="ci: {workflow: ci.yml, web_tests: '\\.spec\\.ts$'}\n") if x.startswith("R-132")])   # 試験の名前では画面の葉にしない（K-1504）
        self.red(self.cut(fn_only.replace("screens: []", "screens: []\nmock: [v104-a]"), spec), "R-132")   # 下絵（mock:）を持つ葉は画面の葉
        self.red(self.cut(GOOD, SPEC_GOOD + "execSync('pkill -f bridge')\n"), "R-136")
        self.red(self.cut(GOOD, SPEC_GOOD + "const url = 'postgres://u:p@localhost:5432/kaname_dev'\n"), "R-137")
        self.assertFalse([p for p in self.cut(GOOD, SPEC_GOOD + "const url = 'postgres://u:p@localhost:5432/kaname_test'\n") if p.startswith("R-137")])
        shot = SPEC_GOOD + "await expect(page).toHaveScreenshot('a.png') // 320 768 1024 dark\n"
        self.red(self.cut(GOOD, shot), "R-133", "1440")
        self.assertFalse([p for p in self.cut(GOOD, shot.replace("dark", "dark light 1440")) if p.startswith("R-133")])

    def test_rules_off_needs_reason_and_skips(self):
        md = GOOD.replace("assignee: 作る人\n", "")
        self.assertFalse([p for p in self.cut(md, extra="rules_off: {R-101: この台では担当を外の表で持つ}\n") if p.startswith("R-101")])
        self.assertTrue(project_rules.off_problems({"rules_off": {"R-101": ""}}))
        self.assertTrue(project_rules.off_problems({"rules_off": {"X-1": "訳を書いた"}}))
        self.assertFalse(project_rules.off_problems({"rules_off": {"R-101": "この台では担当を外の表で持つ"}}))


class LeafRules(Repo):
    def leaf(self, files: dict, msg: str = "K-1 feat: 作る") -> tuple[Ctx, pathlib.Path]:
        wt = self.tmp / "wt"
        if not wt.exists():
            self.git("worktree", "add", "-q", "-b", "t/K-1", str(wt), "work")
        self.write(files, wt)
        self.commit(msg, wt)
        return self.ctx(), wt

    def probs(self, c, wt):
        return leaf_rules.problems(c, "K-1", wt, {}, self.git("merge-base", "work", "HEAD", cwd=wt))

    def test_clean_leaf_is_green(self):
        c, wt = self.leaf({"src/app.ts": "export const VALUE = 2\ntry { go() } catch (e) { report(e) }\n"})
        self.assertEqual(self.probs(c, wt), [])

    def test_r163_swallowed_errors(self):
        c, wt = self.leaf({"src/app.ts": "try { go() } catch {}\n", "src/b.py": "try:\n    go()\nexcept Exception:\n    pass\n"})
        p = self.probs(c, wt)
        self.assertTrue(any("R-163 src/app.ts" in x for x in p) and any("R-163 src/b.py" in x for x in p), p)
        c, wt = self.leaf({"src/app.ts": "try { go() } catch { /* 置き場が使えない台では何もしない（読む側が null を扱う） */ }\n"})
        self.assertFalse([x for x in self.probs(c, wt) if "R-163 src/app.ts" in x and "catch {}" in x])

    def test_r169_commit_subject(self):
        c, wt = self.leaf({"src/app.ts": "export const VALUE = 3\n"}, msg="作った")
        self.assertTrue(any(x.startswith("R-169") for x in self.probs(c, wt)))
        (self.r / "ticket-flow.yaml").write_text(CFG + "commit: {pattern: '^{id} [a-z]+: '}\n", encoding="utf-8")
        self.write({"src/app.ts": "export const VALUE = 4\n"}, wt)
        self.commit("feat: 番号が無い", wt)
        self.assertTrue(any("R-169" in x and "番号が無い" in x for x in self.probs(Ctx(self.r), wt)), "設定の形（番号が先）で照らす")

    def test_r161_file_grew_past_limit(self):
        c, wt = self.leaf({"src/big.ts": "".join(f"export const a{i} = {i}\n" for i in range(801))})
        self.assertTrue(any(x.startswith("R-161 src/big.ts") for x in self.probs(c, wt)))

    def test_r021_pulled_mainline_or_other_leaf(self):
        c, wt = self.leaf({"src/app.ts": "export const VALUE = 2\n"})
        self.write({"src/other.ts": "export const B = 1\n"})
        self.commit("K-9 feat: 本線が進む")
        self.git("merge", "-q", "--no-edit", "work", cwd=wt)
        self.assertTrue(any(x.startswith("R-021") and "本線" in x for x in self.probs(c, wt)))

    def test_r021_other_leaf_branch(self):
        self.git("branch", "t/K-2", "work")
        w2 = self.tmp / "w2"
        self.git("worktree", "add", "-q", str(w2), "t/K-2")
        self.write({"src/two.ts": "export const T = 2\n"}, w2)
        self.commit("K-2 feat: ほかの葉", w2)
        c, wt = self.leaf({"src/app.ts": "export const VALUE = 2\n"})
        self.git("merge", "-q", "--no-edit", "t/K-2", cwd=wt)
        self.assertTrue(any(x.startswith("R-021") and "t/K-2" in x for x in self.probs(c, wt)))

    def test_r178_middleware(self):
        c, wt = self.leaf({"apps/web/middleware.ts": "export async function middleware(r){ await supabase.auth.getUser() }\n"
                                                    "export const config = { matcher: ['/((?!_next).*)'] }\n"})
        p = self.probs(c, wt)
        self.assertTrue(any("R-178" in x and "getUser" in x for x in p) and any("R-178" in x and "api" in x for x in p), p)
        c, wt = self.leaf({"apps/web/middleware.ts": "export async function middleware(r){ await getClaims() }\n"
                                                    "export const config = { matcher: ['/((?!api|_next).*)'] }\n"})
        self.assertFalse([x for x in self.probs(c, wt) if x.startswith("R-178")])

    def test_r182_r183_headers_and_sri(self):
        c, wt = self.leaf({"src/ip.ts": "const ip = req.headers.get('x-forwarded-for')\n",
                           "src/page.html": "<html></html>\n", "src/inject.ts": "const s = '<script src=\"https://cdn.example/x.js\"></script>'\n"})
        p = self.probs(c, wt)
        self.assertTrue(any(x.startswith("R-182 src/ip.ts") for x in p) and any(x.startswith("R-183 src/inject.ts") for x in p), p)
        c, wt = self.leaf({"src/ip.ts": "const ip = req.headers.get('x-forwarded-for') // 入口で 1 回だけ読む\n"})
        (self.r / "ticket-flow.yaml").write_text(CFG + "code: {trusted_ip_files: [src/ip.ts]}\n", encoding="utf-8")
        self.assertFalse([x for x in self.probs(Ctx(self.r), wt) if x.startswith("R-182 src/ip.ts")])


class ProjectRules(Repo):
    def test_r114_semicolons_and_other_ci(self):
        wf = 'jobs:\n  a:\n    steps:\n      - run: python3 lint.py ; python3 test.py\n      - run: |\n          set -e; mkdir -p out\n' \
             '          python3 a.py || { echo bad; exit 1; }\n          for f in a b; do echo $f; done\n'
        self.assertEqual(len(project_rules.semicolon_problems("ci.yml", wf)), 1)
        self.assertEqual(project_rules.semicolon_problems("ci.yml", wf.replace("lint.py ; python3", "lint.py && python3")), [])
        (self.r / ".gitlab-ci.yml").write_text("x: 1\n")
        self.assertTrue(any(".gitlab-ci.yml" in x for x in project_rules.ci_problems(self.r)))

    def test_r138_versions(self):
        self.write({"package.json": '{"engines": {"node": ">=22"}}', ".python-version": "3.14\n"})
        self.assertEqual(project_rules.version_problems(self.r, {"vm": {"tools": {"node": ["22"], "python": ["3.14"]}}}), [])
        self.assertTrue(project_rules.version_problems(self.r, {"vm": {"tools": {"node": ["20"], "python": ["3.14"]}}}))
        self.assertTrue(project_rules.version_problems(self.r, {"vm": {"tools": {"node": ["22"]}}}), "python の版が CI の台に無い")

    def test_r004_range_scope_required_whatever_the_workflow_takes(self):
        # 範囲の回の設定は workflow が範囲を受けるかに依らず要る（無ければ赤・decided.py・2026-12-04 代表）
        import decided  # noqa: PLC0415
        self.write({".github/workflows/ci.yml": "on:\n  workflow_dispatch:\n    inputs:\n      scope:\n        options: [full]\n"})
        self.assertTrue(any("ci.stage_range_scope" in x for x in decided.problems(self.ctx("ci: {workflow: ci.yml}\n"))))
        self.assertFalse(any("ci.stage_range_scope" in x for x in decided.problems(self.ctx("ci: {workflow: ci.yml, stage_range_scope: stage}\n"))))

    def test_r247_jobs_do_not_chain_on_success(self):
        wf = ("jobs:\n  build: {runs-on: x}\n  unit: {runs-on: x, needs: build}\n  web: {runs-on: x, needs: unit}\n"
              "  e2e: {runs-on: x, needs: [unit, web], if: '${{ !cancelled() }}'}\n")   # 根の組につなぐ unit はよい・テストの組につなぐ web は赤
        self.write({".github/workflows/ci.yml": wf})
        cfg = {"ci": {"workflow": "ci.yml"}}
        self.assertIn("の組 web が前の組の成功", " ".join(project_rules.chain_problems(self.r, cfg)))
        self.assertEqual(project_rules.chain_problems(self.r, {"ci": {"workflow": "ci.yml", "needs_ok": ["web"]}}), [])

    def test_r250_heavy_commands_not_on_the_local_machine(self):
        cfg = {"local_heavy": [r"\btsc\b", r"\bplaywright\b"], "stage": {"entry_check": "pnpm -C web exec tsc --noEmit"},
               "build": {"self_checks": ["prettier --check {files}"]}, "cut": {"check_on": "ci", "smoke": "playwright test {tests}"}}
        probs = project_rules.heavy_problems(cfg)
        self.assertTrue(any("stage.entry_check" in p for p in probs))
        self.assertFalse(any("cut.smoke" in p or "self_checks" in p for p in probs))   # 台で流す切る段の検査・軽い整形はよい
        cfg["cut"]["check_on"] = "local"
        self.assertTrue(any("cut.smoke" in p for p in project_rules.heavy_problems(cfg)))

    def test_r183_csp_hsts(self):
        cfg = {"ci": {"web_rows": "-UI-"}}
        self.assertEqual(len(project_rules.header_problems(self.r, cfg)), 2)
        self.write({"src/headers.ts": "h['Content-Security-Policy'] = `script-src 'nonce-${n}'`\nh['Strict-Transport-Security'] = 'max-age=63072000'\n"})
        self.commit("feat: 頭")
        self.assertEqual(project_rules.header_problems(self.r, cfg), [])

    def test_r007_start_needs_setup_ok(self):
        c = self.ctx()
        with self.assertRaises(FlowError):
            project_rules.need_setup_ok(c)
        project_rules.write_setup_ok(c)
        project_rules.need_setup_ok(c)
        c2 = self.ctx("wip: 9\n")
        with self.assertRaises(FlowError, msg="設定が変わったら check をやり直す"):
            project_rules.need_setup_ok(c2)
        project_rules.need_setup_ok(self.ctx("wip: 9\nrules_off: {R-007: この台は試験の作り物}\n"))

    def test_r208_tested_stamp(self):
        real = project_rules.TESTED
        project_rules.TESTED = self.tmp / "tested.json"
        self.addCleanup(setattr, project_rules, "TESTED", real)
        self.assertTrue(project_rules.tested_problems())
        project_rules.TESTED.write_text(json.dumps({"hash": project_rules.skill_hash(), "ok": True}))
        self.assertEqual(project_rules.tested_problems(), [])
        project_rules.TESTED.write_text(json.dumps({"hash": "0" * 64, "ok": True}))
        self.assertTrue(project_rules.tested_problems())

    def test_r208_skill_files_within_limit(self):
        """1 ファイル 800 行まで"""
        over: dict[str, int] = {}
        for p in sorted(S.glob("*.py")):
            n = len(p.read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(n, over.get(p.name, 800), f"{p.name} が {n} 行")


if __name__ == "__main__":
    unittest.main()
