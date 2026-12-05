#!/usr/bin/env python3
"""チケットごとに 1 本の枝（scripts/onebranch.py・R-248）：どの段も飛ばしたら機械が赤。土台は test_returns.py（本物の git）。

o1 始める：問いを出し切った記録が無い・設計図に無い・触るファイルが重なる依存の葉がまだ段に入っていない → start が赤。葉の枝は段の枝の先頭から
o2 書く＋検査：検査の緑の記録が今の葉の物でないと write → review が赤。精査の報告なし・検査の後に変えた → review → build が赤。
   報告の形が合えばその場で記録・凍結し、書き手の受け持ちを外す
o3 持ち主：版のほかの葉が持つファイルを changes-add で足したら赤

  python3 tests/test_one_branch.py
"""
from __future__ import annotations

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_returns  # noqa: E402
from test_returns import test_file, tk  # noqa: E402


class OneBranch(test_returns.Returns):
    def blueprint(self, rows: list[dict]) -> None:
        p = self.tmp / "bp.yaml"
        body = "stage: v9\ntickets:\n" + "".join(
            f"  - {{id: {r['id']}, title: 題, source: 要望, mock: なし, touches: [{', '.join(r['touches'])}], writer: W, depends_on: [{', '.join(r.get('deps', []))}]}}\n"
            for r in rows)
        p.write_text(body, encoding="utf-8")
        self.flow("blueprint", str(p))

    def write_leaf(self, tid: str, changes: list[str]) -> pathlib.Path:
        n = tid.split("-")[1]
        row = f"K{n}-API-001"
        wt = pathlib.Path(self.flow("start", tid, "--stage", "v9", "--by", "W").stdout.strip().splitlines()[-1].split("：", 1)[-1].strip())
        self.commit(wt, f"{tid} test: チケットと試験", {f"tickets/{tid}.md": tk(tid, [row], [f"tests/test_k_{n}.py"], changes),
                                                       f"tests/test_k_{n}.py": test_file([row])})
        return wt

    def to_build(self, tid: str, wt: pathlib.Path) -> None:   # 書き手の段を全部通す
        self.flow("cut-review", tid, "--cut", f"t/{tid}", "--check")
        self.flow("advance", tid, "review", cwd=wt)
        self.flow("advance", tid, "build", "--report", self.cut_report(self.tmp / f"R-{tid}.md", f"t/{tid}", tid), cwd=wt)

    def test_o1_start_needs_questions_blueprint_and_staged_overlapping_dependency(self):
        self.flow("queue", "add", "K-601", "K-602")
        self.assertIn("問いを出し切った記録が無い", self.flow("start", "K-601", "--stage", "v9", ok=False).stderr)
        self.flow("asked", "v9", "--answer", "abcdef012345")
        self.assertIn("設計図に無い", self.flow("start", "K-601", "--stage", "v9", ok=False).stderr)
        self.blueprint([{"id": "K-601", "touches": ["src/601.py"]}, {"id": "K-602", "touches": ["src/601.py"], "deps": ["K-601"]}])
        self.flow("start", "K-601", "--stage", "v9", "--by", "W")
        out = self.flow("start", "K-602", "--stage", "v9", ok=False)
        self.assertIn("段の枝に入ってから", out.stderr)                                 # 持ち主は 1 本ずつ：先の葉が段に入ってから
        y = self.state()["tickets"]["K-601"]
        self.assertEqual((y["one"], y["stage_cut"]), ("v9", "c/v9"))

    def test_o2_write_check_review_record_in_order(self):
        self.flow("queue", "add", "K-611")
        self.flow("asked", "v9", "--answer", "abcdef012345")
        self.blueprint([{"id": "K-611", "touches": ["src/611.py"]}])
        wt = self.write_leaf("K-611", ["src/611.py"])
        self.assertIn("検査の緑の記録が今の葉の物でない", self.flow("advance", "K-611", "review", cwd=wt, ok=False).stderr)
        self.flow("cut-review", "K-611", "--cut", "t/K-611", "--check")
        self.flow("advance", "K-611", "review", cwd=wt)
        self.assertIn("精査の報告", self.flow("advance", "K-611", "build", cwd=wt, ok=False).stderr)
        self.commit(wt, "K-611 test: 精査の指摘を直す", {"tests/test_k_611.py": test_file(["K611-API-001"], " 直した")})
        rep = self.cut_report(self.tmp / "R.md", "t/K-611", "K-611")
        self.assertIn("検査の緑の記録が今の葉の物でない", self.flow("advance", "K-611", "build", "--report", rep, cwd=wt, ok=False).stderr)   # 直した後に検査をやり直していない
        self.flow("cut-review", "K-611", "--cut", "t/K-611", "--check")
        bad = self.tmp / "bad.md"
        bad.write_text("判定: 合格\n対象: K-611\n\n## 見た行\n- 無し\n", encoding="utf-8")
        self.assertIn("見た行", self.flow("advance", "K-611", "build", "--report", str(bad), cwd=wt, ok=False).stderr)
        self.flow("advance", "K-611", "build", "--report", rep, cwd=wt)
        st = self.state()
        y = st["tickets"]["K-611"]
        self.assertEqual((y["stage"], st["cut_reviews"]["K-611"]["ref"]), ("build", "t/K-611"))   # 記録は葉の枝の版 1 か所
        self.assertTrue(y.get("tests_sha"))                                               # 試験の凍結
        self.assertNotIn("making", y)                                                     # 作る人は別の担当が受け持つ
        self.flow("start", "K-611", "--by", "M")

    def test_o3_changes_add_of_a_file_another_leaf_owns_is_red(self):
        self.flow("queue", "add", "K-621", "K-622")
        self.flow("asked", "v9", "--answer", "abcdef012345")
        self.blueprint([{"id": "K-621", "touches": ["src/621.py"]}, {"id": "K-622", "touches": ["src/622.py"]}])
        w1, w2 = self.write_leaf("K-621", ["src/621.py"]), self.write_leaf("K-622", ["src/622.py"])
        self.to_build("K-621", w1)
        self.to_build("K-622", w2)
        out = self.flow("changes-add", "K-621", "src/622.py", "--why", "相手の物も直したい", ok=False)
        self.assertIn("版のほかの葉が持つ：K-622（src/622.py）", out.stderr)
        self.flow("changes-add", "K-621", "src/new621.py", "--why", "自分の新しい物")

    def test_o4_leaf_ci_before_one_review_and_machine_checks_all_fixed(self):
        # 作る → 葉の CI（段の先頭＋葉の差）→ レビューが CI の赤と読みの指摘を全部まとめて 1 回 → 作る人が直す → 機械が全部直ったかを確かめる（R-249）
        self.flow("queue", "add", "K-631")
        self.flow("asked", "v9", "--answer", "abcdef012345")
        self.blueprint([{"id": "K-631", "touches": ["src/631.py"]}])
        wt = self.write_leaf("K-631", ["src/631.py"])
        self.to_build("K-631", wt)
        self.flow("start", "K-631", "--by", "M")
        self.commit(wt, "K-631 feat: 作る", {"src/631.py": "V = 1\n"})
        self.done_build("K-631", wt)
        self.assertNotEqual(self.flow("next", "--review", "--by", "Q", ok=False).returncode, 0)   # 葉の CI の前はレビューに取れない
        (self.fake_state / "fail_rows").write_text("K631-API-001\n")
        self.merge(ok=False)                                                              # 機械が葉の CI を出す
        lc = self.state()["tickets"]["K-631"]["leaf_ci"]
        self.assertEqual((lc["ok"], lc["rows"]), (False, ["K631-API-001"]))
        q_ok = self.report(wt / ".ticket-flow-out" / "Q.md")
        self.assertIn("CI の赤を全部指摘に書く", self.flow("advance", "K-631", "merge", "--report", q_ok, cwd=wt, ok=False).stderr)
        back = wt / ".ticket-flow-out" / "Q2.md"
        head = self.git(wt, "rev-parse", "HEAD")
        back.write_text(f"判定: 差し戻し\n対象: - 先頭 {head}\n\n## 指摘\n- src/631.py:1 K631-API-001 が赤 — 直す所: このチケット\n", encoding="utf-8")
        self.flow("advance", "K-631", "build", "--report", str(back), "--note", "CI の赤と指摘", cwd=wt)
        (self.fake_state / "fail_rows").unlink()
        self.commit(wt, "K-631 fix: 直す", {"src/631.py": "V = 2\n"})
        self.done_build("K-631", wt)
        self.assertIn("葉の CI", self.flow("advance", "K-631", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q3.md"), cwd=wt, ok=False).stderr)
        self.merge(ok=False)                                                              # 直した版で葉の CI をもう 1 回
        self.assertTrue(self.state()["tickets"]["K-631"]["leaf_ci"]["ok"])
        self.flow("advance", "K-631", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q4.md"), cwd=wt)


def load_tests(loader, _tests, _pattern):   # 土台の試験は流し直さない（この形の試験だけ）
    return unittest.TestSuite(OneBranch(n) for n in loader.getTestCaseNames(OneBranch) if n.startswith("test_o"))


if __name__ == "__main__":
    unittest.main()
