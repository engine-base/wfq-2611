#!/usr/bin/env python3
"""本線に入った後の直し（design.md「本線に入った後の直し」・決める人 answer=8a71fd030939）と、写しを作らせない 3 つ
（design.md「写しを作らせない」・answer=c851f3b6fcee・answer=8d027f9f5b17）の通しの試験。土台は test_e2e.py の E2E（本物の git）。

1 after_main の段が本線に入る → 人の確認で NG → 「→ <done の葉>」は止まる → 版の段 c/v1.0.1 に直しのチケットを切る
  （4 つの節が無いと cut-review が止める）→ 「→ <直しのチケット>」は通る → 版の段は元の NG を通し直す行を持ち、本線の前に通す
2 版の段でない枝の直しのチケット・改修の答えの無いチケットは止まる
3 切る段：「<ID> と同じ形」「<ID> を写す」は cut-review が止める（search の囲みの中と「同じ形の所」は止めない）。試験の止める形（cut.shapes の files）も
4 CI の写しの検出：写しの例で赤・台帳の例で緑・訳の無い台帳とあたらない台帳で赤・何も読まない例で赤
5 setup.py check：fix と copy_check が無ければ赤

  python3 tests/test_fix_after_main.py
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_returns as tr  # noqa: E402  （名前で取り込むと Returns の試験までこのファイルで流れる）
from test_e2e import S, SKILL, ticket  # noqa: E402

test_file = tr.test_file

FIX = "human_check: {when: after_main}\nfix: {stage_rx: '^v\\d+\\.\\d+\\.\\d+$'}\n"
TABLE = "| ID | 流れ | 手順 | 期待 | 結果 | メモ |\n|---|---|---|---|---|---|\n"


def fix_md(tid: str, kind: str = "バグ", what: str = "- NG: H/F-01（登録を押しても「登録できた」と出ない）", search: bool = True,
           why: bool = True, ask: bool = True, head: list[str] | None = None) -> str:
    row = f"{tid.replace('-', '')}-API-001"
    out = ["---", f"id: {tid}"] + ([f"fix_kind: {kind}"] if kind else []) + (head or [])
    out += [f"tests: [tests/test_{tid.replace('-', '_').lower()}.py]", f"changes: [src/{tid.replace('-', '_').lower()}.py]", "depends_on: []", "---",
            "## テスト仕様", "| 行 | 期待結果 |", "|---|---|", f"| {row} | 登録すると「登録できた」と出る |", ""]
    if what:
        out += ["## 何が起きたか", what, ""]
    if search:
        out += ["## 同じ形の所", "```search", "git grep -n '登録できた' -- src  → 1 件", "```", ""]
    if why:
        out += ["## CI が拾わなかった訳", f"登録の答えの文を見る試験が無かった。次は {row} が拾う。", ""]
    if ask:
        out += ["## 決める人に聞くこと", "無し", ""]
    return "\n".join(out) + "\n"


class FixAfterMain(tr.Returns):
    auto_human = False

    def local(self, text: str) -> None:
        (self.repo / ".ticket-flow").mkdir(exist_ok=True)
        (self.repo / ".ticket-flow" / "local.yaml").write_text(text)

    def mergeq(self, ok=True):
        return self.sh([sys.executable, str(S / "merge.py"), "--queue"], ok=ok)

    def set_cut(self, tid: str, name: str) -> None:
        p = self.repo / ".ticket-flow" / "state.json"
        st = json.loads(p.read_text())
        st["tickets"][tid]["cut"] = f"c/{name}"
        p.write_text(json.dumps(st, ensure_ascii=False))

    def leaf_through(self, tid: str, wt: pathlib.Path) -> None:
        """始めた葉を実装済み → レビュー合格で merge まで"""
        self.flow("advance", tid, "review", cwd=wt)
        self.flow("advance", tid, "build", cwd=wt)
        self.commit(wt, f"{tid} feat: 作る", {f"src/{tid.replace('-', '_').lower()}.py": "V = 1\n"})
        self.done_build(tid, wt)
        self.flow("advance", tid, "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q.md"), cwd=wt)

    def human_table(self, name: str) -> pathlib.Path:
        return self.repo / ".ticket-flow" / "human" / f"{name}.md"

    # ── 1 本線の後の NG → 版の段の直しのチケット → 版の段を本線の前に通す ──
    def test_f1_after_main_ng_goes_to_a_version_stage_ticket_not_back_to_the_done_leaf(self):
        self.set_config(FIX)
        rows = ["K181-API-001"]
        self.cut("H", {"tickets/K-181.md": ticket("K-181", rows, ["tests/test_k_181.py"], changes=["src/k_181.py"]),
                       "tests/test_k_181.py": test_file(rows)})
        self.flow("queue", "add", "K-181")
        self.cut_review("K-181", "H")
        self.leaf_through("K-181", self.start_cut("K-181", "H"))
        self.mergeq()
        self.assertEqual(self.state()["tickets"]["K-181"]["stage"], "done")             # after_main：人の確認を待たずに本線へ
        table = self.human_table("H")
        self.assertTrue(table.is_file())
        # 本線に入った後に人が通して NG。done の葉を指すと止まる（戻せない）
        table.write_text(TABLE + "| F-01 | 登録 | 画面で登録を押す | 登録できたと出る | NG | → K-181 |\n")
        out = self.flow("human", "H", ok=False).stdout
        self.assertIn("K-181 は本線に入った葉（done）で戻せない", out)
        self.flow("advance", "K-181", "build", "--note", "戻す", ok=False)            # done の葉は戻る道が無い
        # 版の段に直しのチケットを切る。4 つの節のどれかが無ければ cut-review が止める
        for broken, want in ((fix_md("K-190", what=""), "何が起きたか"), (fix_md("K-190", search=False), "検索の命令と件数"),
                             (fix_md("K-190", why=False), "CI が拾わなかった訳"), (fix_md("K-190", ask=False), "決める人に聞くこと"),
                             (fix_md("K-190", kind=""), "fix_kind"),
                             (fix_md("K-190", what="- NG: H/F-09（無い行）"), "H/F-09 が表")):
            self.cut("v1.0.1", {"tickets/K-190.md": broken, "tests/test_k_190.py": test_file(["K190-API-001"])})
            self.assertIn(want, self.cut_review("K-190", "v1.0.1", ok=False).stderr)
        self.cut("v1.0.1", {"tickets/K-190.md": fix_md("K-190")})
        self.flow("queue", "add", "K-190")
        self.assertIn("fix", self.cut_review("K-190", "v1.0.1").stdout)
        # 版の段の直しのチケットを指せば、行き先の誤りは出ない（NG が残る間は通らない）
        table.write_text(TABLE + "| F-01 | 登録 | 画面で登録を押す | 登録できたと出る | NG | → K-190 |\n")
        out = self.flow("human", "H", ok=False).stdout
        self.assertNotIn("行き先の誤り", out)
        self.assertIn("NG の行 F-01", out)
        # 版の段も同じ締め。人の確認は after_main でも本線の前で、元の NG の行（H/F-01）を通し直す行を持つ
        self.leaf_through("K-190", self.start_cut("K-190", "v1.0.1"))
        main0 = self.git(self.repo, "rev-parse", "work")
        self.mergeq(ok=False)
        vt = self.human_table("v1.0.1")
        text = vt.read_text(encoding="utf-8")
        self.assertIn("通し直し：登録 | 画面で登録を押す | 登録できたと出る |", text)       # 元の行の手順と期待のまま
        self.assertIn("元 H/F-01 の NG・直し K-190", text)
        self.assertEqual((self.state()["tickets"]["K-190"]["stage"], self.git(self.repo, "rev-parse", "work")), ("merge", main0))
        vt.write_text(TABLE + "| F-01 | 登録 | 画面で登録を押す | 登録できたと出る | OK | 直しを確かめた |\n")
        self.assertIn("H/F-01", self.mergeq(ok=False).stdout)                          # 元の NG を通し直していない
        vt.write_text(TABLE + "| F-01 | 登録 | 画面で登録を押す | 登録できたと出る | OK | 元 H/F-01 を通し直した |\n")
        self.mergeq()
        self.assertEqual(self.state()["tickets"]["K-190"]["stage"], "done")
        self.assertNotEqual(self.git(self.repo, "rev-parse", "work"), main0)

    # ── 2 版の段でない直しのチケット・答えの無い改修 ──
    def test_f2_fix_ticket_outside_version_stage_and_redesign_without_answer_stop(self):
        self.set_config(FIX)
        self.human_table("H").parent.mkdir(parents=True, exist_ok=True)
        self.human_table("H").write_text(TABLE + "| F-01 | 登録 | 押す | 出る | NG | → K-191 |\n")
        self.cut("S", {"tickets/K-191.md": fix_md("K-191"), "tests/test_k_191.py": test_file(["K191-API-001"])})
        self.assertIn("版の段でない枝", self.cut_review("K-191", "S", ok=False).stderr)
        self.cut("v1.0.2", {"tickets/K-192.md": fix_md("K-192", kind="改修"), "tests/test_k_192.py": test_file(["K192-API-001"])})
        self.assertIn("改修は決める人の答えが要る", self.cut_review("K-192", "v1.0.2", ok=False).stderr)
        self.cut("v1.0.2", {"tickets/K-192.md": fix_md("K-192", kind="改修", head=["answer: 0123456789ab"])})
        self.assertIn("答えの記録に無い", self.cut_review("K-192", "v1.0.2", ok=False).stderr)
        (self.repo / ".ticket-flow" / "answers.jsonl").write_text(json.dumps({"id": "0123456789ab", "answers": {"変える？": "変える"}}) + "\n")
        self.cut_review("K-192", "v1.0.2")
        # 使っていて見つけた不具合（NG の行が無い）は、不具合の文と再現の手順で書く
        self.cut("v1.0.2", {"tickets/K-193.md": fix_md("K-193", what="保存を 2 回押すと 2 件できる。"), "tests/test_k_193.py": test_file(["K193-API-001"])})
        self.assertIn("再現の手順", self.cut_review("K-193", "v1.0.2", ok=False).stderr)
        self.cut("v1.0.2", {"tickets/K-193.md": fix_md("K-193", what="保存を 2 回押すと 2 件できる。\n再現の手順\n1. 保存を 2 回押す\n2. 一覧に 2 件出る")})
        self.cut_review("K-193", "v1.0.2")

    # ── 3 写しの言い回し ──
    def test_f3_copy_phrases_stop_cut_review(self):
        self.set_config("fix: \"none: 試験\"\n")
        rows = ["K200-API-001"]
        base = ticket("K-200", rows, ["tests/test_k_200.py"], changes=["src/k_200.py"])
        for body in ("\nK-181 と同じ形で本人確認の小窓を出す。\n", "\nK-181 の確かめの動きを写す。\n", "\n同じ形で作る。\n"):
            self.cut("C", {"tickets/K-200.md": base + body, "tests/test_k_200.py": test_file(rows)})
            out = self.cut_review("K-200", "C", ok=False).stderr
            self.assertIn("写しの言い回し", out)
            self.assertIn("共通の部品", out)
        self.cut("C", {"tickets/K-200.md": base + "\n共通の部品 ConfirmDialog を使う（動きの決まりは部品の決まりにある）。\n"
                       "同じ形の所を全部出す：\n```search\ngit grep -n 'K-181 と同じ形' -- tickets  → 0 件\n```\n"})
        self.cut_review("K-200", "C")
        self.set_config("fix: \"none: 試験\"\ncut: {shapes: [{rx: '流用する', why: 写しの言い回し}]}\n")   # 言い回しは設定で足せる（files 無し＝チケットの md）
        self.cut("C", {"tickets/K-200.md": base + "\n前の画面の処理を流用する。\n"})
        self.assertIn("流用する", self.cut_review("K-200", "C", ok=False).stderr)

    # ── 3b 試験の止める形（cut.shapes の files・道具ごと）：画面に見えた物から裏の終わりを推す試験は記録しない ──
    def test_f3b_test_shapes_stop_cut_review(self):
        shapes = ("cut: {shapes: [{files: 'tests/**', rx: 'toBeVisible\\(\\)[^\\n]*\\n[^\\n]*toHaveCount', why: 見えた直後に数えない（口の答えか状態の変わりを待つ）}]}\n")
        self.set_config("fix: \"none: 試験\"\n" + shapes)
        rows = ["K201-API-001"]
        md = ticket("K-201", rows, ["tests/test_k_201.py"], changes=["src/k_201.py"])
        bad = test_file(rows, "\n# await expect(row).toBeVisible()\n# await expect(list).toHaveCount(3)\n")
        self.cut("C", {"tickets/K-201.md": md, "tests/test_k_201.py": bad})
        out = self.cut_review("K-201", "C", ok=False).stderr
        self.assertIn("tests/test_k_201.py:", out)
        self.assertIn("見えた直後に数えない", out)
        st = self.repo / ".ticket-flow" / "state.json"
        self.assertNotIn("K-201", (self.state().get("cut_reviews") or {}) if st.exists() else {})   # 当たった試験を持つチケットには記録が付かない
        self.cut("C", {"tests/test_k_201.py": test_file(rows, "\n# await expect.poll(() => count()).toBe(3)\n")})
        self.cut_review("K-201", "C")
        self.assertIn("K-201", self.state()["cut_reviews"])
        self.set_config("fix: \"none: 試験\"\ncut: {shapes: [{files: 'tests/**', rx: '('}], copy_phrases: []}\n")   # 形の誤りと古い欄は setup check が赤
        out = self.sh([sys.executable, str(S / "setup.py"), "check", "--root", str(self.repo), "--no-runner"], ok=False).stdout
        self.assertIn("cut.shapes[0]", out)
        self.assertIn("cut.copy_phrases は cut.shapes に移す", out)

    # ── 3c 止める形の files は glob そのものだけに当てる（2026-11-30：tests/*.spec.ts が「* の前」の tests/ の下を全部当て、形の違う物まで止めた） ──
    def test_f3c_shape_glob_matches_glob_only(self):
        shapes = "cut: {shapes: [{files: 'tests/*_spec.py', rx: 'sleep\\(', why: 固定の待ちを書かない}]}\n"
        self.set_config("fix: \"none: 試験\"\n" + shapes)
        rows = ["K202-API-001"]
        md = ticket("K-202", rows, ["tests/test_k_202.py"], changes=["src/k_202.py"])
        self.cut("C", {"tickets/K-202.md": md, "tests/test_k_202.py": test_file(rows, "\n# sleep(3)\n")})
        self.cut_review("K-202", "C")                                        # 直す前：glob の前の tests/ の下を全部当てて止めた
        md = ticket("K-203", ["K203-API-001"], ["tests/k_203_spec.py"], changes=["src/k_203.py"])
        self.cut("C", {"tickets/K-203.md": md, "tests/k_203_spec.py": test_file(["K203-API-001"], "\n# sleep(3)\n")})
        self.assertIn("固定の待ちを書かない", self.cut_review("K-203", "C", ok=False).stderr)   # glob に当たる試験は止める

    # ── 5 setup.py check：新しい設定の抜けは赤 ──
    def test_f5_setup_check_requires_fix_and_copy_check(self):
        out = self.sh([sys.executable, str(S / "setup.py"), "check", "--root", str(self.repo), "--no-runner"], ok=False).stdout
        self.assertIn("設定 fix", out)
        self.assertIn("設定 copy_check", out)
        self.set_config("fix: \"none: 版の段を使わない\"\ncopy_check: \"none: 写しの検出を使わない\"\n")
        out = self.sh([sys.executable, str(S / "setup.py"), "check", "--root", str(self.repo), "--no-runner"], ok=False).stdout
        self.assertNotIn("設定 fix", out)
        self.assertNotIn("設定 copy_check", out)
        self.set_config("fix: {stage_rx: '('}\ncopy_check: ci/dup-check.json\n")
        out = self.sh([sys.executable, str(S / "setup.py"), "check", "--root", str(self.repo), "--no-runner"], ok=False).stdout
        self.assertIn("fix.stage_rx が正規表現でない", out)
        self.assertIn("copy_check の設定 ci/dup-check.json が無い", out)


class DupCheck(unittest.TestCase):
    """CI の写しの検出（assets/ci/dup_check.py）。プロジェクトの ci/ に写して流す形のまま、手元の git の木で流す"""

    BLOCK = "".join(f"def step_{i}(x):\n    return x + {i}\n" for i in range(4))   # 8 行（字のある行）

    def setUp(self):
        import tempfile, shutil  # noqa: E401,PLC0415
        self.root = pathlib.Path(tempfile.mkdtemp(prefix="tf-dup-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.write({"ci/dup-check.json": json.dumps({"min_lines": 6, "include": ["src/**/*.py"], "exclude": ["src/gen/**"],
                                                     "ledger": "ci/dup-ledger.md"}),
                    "src/a.py": "A = 1\n" + self.BLOCK, "src/b.py": "B = 2\n\n" + self.BLOCK.replace("    ", "  "),
                    "src/c.py": "C = 3\n", "src/gen/d.py": self.BLOCK})

    def write(self, files: dict):
        for k, v in files.items():
            p = self.root / k
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(v, encoding="utf-8")
        subprocess.run(["git", "-C", str(self.root), "add", "-A"], check=True)

    def run_dup(self, *a):
        return subprocess.run([sys.executable, str(SKILL / "assets" / "ci" / "dup_check.py"), "--root", str(self.root), *a],
                              capture_output=True, text=True, encoding="utf-8")

    def test_d1_copy_is_red_and_ledger_lets_it_through(self):
        r = self.run_dup("--junit", "junit/dup.xml")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("src/a.py:2-9・src/b.py:3-10", r.stdout)                 # 空白の違いは同じ・作った物（exclude）は読まない
        self.assertNotIn("gen/d.py", r.stdout)
        self.assertIn("<failure", (self.root / "junit/dup.xml").read_text())
        self.write({"ci/dup-ledger.md": "# 台帳\n- src/a.py, src/b.py — 段ごとに別の版で持つと決めた（answer=0123456789ab）\n"})
        r = self.run_dup("--junit", "junit/dup.xml")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("台帳で通した", r.stdout)
        self.assertNotIn("<failure", (self.root / "junit/dup.xml").read_text())

    def test_d2_ledger_without_reason_or_stale_is_red(self):
        self.write({"ci/dup-ledger.md": "- src/a.py, src/b.py\n"})
        r = self.run_dup()
        self.assertEqual(r.returncode, 1)
        self.assertIn("訳が無い", r.stdout)
        self.write({"src/b.py": "B = 2\n", "ci/dup-ledger.md": "- src/a.py, src/b.py — 前は分けていた\n"})
        r = self.run_dup()
        self.assertEqual(r.returncode, 1)
        self.assertIn("もう当たらない", r.stdout)
        self.write({"ci/dup-ledger.md": ""})
        self.assertEqual(self.run_dup().returncode, 0)

    def test_d3_reading_nothing_or_bad_config_is_red(self):
        self.write({"ci/dup-check.json": json.dumps({"min_lines": 6, "include": ["lib/**/*.rb"], "ledger": "ci/dup-ledger.md"})})
        r = self.run_dup("--junit", "junit/dup.xml")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("何も読まなかった", r.stdout)
        self.assertIn("<failure", (self.root / "junit/dup.xml").read_text())
        self.write({"ci/dup-check.json": json.dumps({"min_lines": 1, "include": []})})
        r = self.run_dup()
        self.assertEqual(r.returncode, 2)
        self.assertIn("include", r.stdout)


class PathHits(unittest.TestCase):
    """道と glob の当て方は common.path_hits の 1 つ（設定の glob を読む台本は全部これを使う）"""

    def test_g1_path_hits(self):
        sys.path.insert(0, str(S))
        from common import path_hits  # noqa: PLC0415
        yes = [("web/tests/k/a.spec.ts", "web/tests/*.spec.ts"), ("web/tests/a.spec.ts", "web/tests/[!_]*.spec.ts"),
               ("db/migrations/1.sql", "db/migrations/**"), ("db/migrations", "db/migrations/**"), ("src/a/b.py", "src"),
               ("src", "src/a/b.py"), ("web/tests", "web/tests/*.spec.ts"), ("07_f/x/a.md", "07_f/**/*.md"),
               ("app/(dev)/mock/[id]/page.tsx", "app/(dev)/mock/[id]/page.tsx"), ("app/(dev)/mock/[id]/page.tsx", "app/(dev)/mock/[id]"),   # [ ] を字に持つ道は字のまま先に（2026-12-04 K-1408）
               ("app/[slug]", "app/[slug]/page.tsx")]
        no = [("web/tests/_helpers/x.ts", "web/tests/*.spec.ts"), ("web/tests/_a.spec.ts", "web/tests/[!_]*.spec.ts"),
              ("07_f/x/mock.html", "07_f/**/*.md"), ("srcx/a.py", "src"), ("web/testsuite/a.spec.ts", "web/tests/*.spec.ts"),
              ("web", "api/*.ts"), ("app/mock/i/page.tsx", "app/mock/[id]/x.tsx")]
        for p, g in yes:
            self.assertTrue(path_hits(p, g), f"{p} は {g} に当たる")
        for p, g in no:
            self.assertFalse(path_hits(p, g), f"{p} は {g} に当たらない")
        for f in sorted([*S.glob("*.py"), *(S.parent / "hooks").glob("*.py")]):   # fnmatch を直に使う所・別の当て方（_hits）を残さない
            text = f.read_text(encoding="utf-8")
            if f.name != "common.py":
                self.assertNotIn("fnmatch", text, f.name)
            self.assertNotRegex(text, r"(?<!path)_hits\(", f.name)


    def test_g2_carried_red_counts_only_changed_units(self):
        """運ぶ前からの試験の本体の赤は、替えた単位の名前（vitest の >・playwright の ›・pytest の [ とクラス・名前の ${} の前）に当たる物だけ"""
        import tempfile  # noqa: PLC0415
        sys.path.insert(0, str(S))
        from cutcheck import UNIT_RX, reds  # noqa: PLC0415
        self.assertEqual([g for g in UNIT_RX.match("  test(`K1-UI-001 ${a}`, async () => {").groups()[1:] if g], ["K1-UI-001 ${a}"])
        self.assertIsNone(UNIT_RX.match('  await test.step("押す", async () => {'))
        cases = [("G-14 退会 > セッションが消える", "c"), ("G-16 負荷 > 50 同時", "c"), ("k.spec.ts › K1-UI-001 見る", "c"),
                 ("test_wait[2]", "tests.test_old"), ("test_a", "tests.test_old.TestFoo")]
        xml = "<testsuite name='s'>" + "".join(f"<testcase classname='{k}' name='{n}'><failure message='boom'/></testcase>" for n, k in cases) + "</testsuite>"
        with tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False) as f:
            f.write(xml)
        _, body = reds(pathlib.Path(f.name), "", "", {"セッションが消える", "K1-UI-001 *", "test_wait", "TestFoo"})
        self.assertEqual([b.split("：")[0] for b in body], ["G-14 退会 > セッションが消える", "k.spec.ts › K1-UI-001 見る", "test_wait[2]", "test_a"])

def load_tests(loader, tests, pattern):   # 受け継いだ E2E・Returns の試験は流さない（それぞれのファイルで流れる）
    suite = unittest.TestSuite()
    for cls, pre in ((FixAfterMain, "test_f"), (DupCheck, "test_d"), (PathHits, "test_g")):
        suite.addTests(cls(n) for n in sorted(dir(cls)) if n.startswith(pre))
    return suite


if __name__ == "__main__":
    unittest.main(verbosity=2)
