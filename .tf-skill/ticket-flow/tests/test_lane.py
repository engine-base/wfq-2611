"""統合の列：実装済みのチケットごとに、次にすることと誰がするか（作る人・レビューの人・機械）を 1 つ出す。CI を待つ・依存を待つ形は無い"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import lane  # noqa: E402


class Step(unittest.TestCase):
    def test_order_of_what_comes_next_and_who(self):
        s = lane.step
        self.assertIn("作る人：直す", s("build", "段 c/S の全部の CI で、このチケットの行が赤：K1-API-001", None, False))
        self.assertIn("K1-API-001", s("build", "段 c/S の全部の CI で、このチケットの行が赤：K1-API-001", None, False))
        self.assertEqual(s("verify", "", None, False), "レビューの人：レビュー → advance merge --report")
        self.assertIn("同じレビューの人", s("verify", "", "合格", False))      # 前の版の合格の後に直した（赤・差し戻しの直し）
        self.assertIn("段の枝に入れる", s("merge", "", "合格", False))
        self.assertIn("段の締めを待つ", s("merge", "", "合格", True))
        for st in ("build", "verify", "merge"):
            self.assertNotIn("待ち：", s(st, "x", None, False))           # 依存で待ちにしない
            self.assertNotIn("CI を流す", s(st, "x", None, False))         # 葉の CI は無い


if __name__ == "__main__":
    unittest.main()
