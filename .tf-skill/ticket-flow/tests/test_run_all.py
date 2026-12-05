"""run_all.py の範囲の回の選び方：変わった台本を使う試験だけ・たどれない物は全部（2026-12-03 代表）"""
import pathlib
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_all  # noqa: E402

TESTS = sorted(HERE.glob("test_*.py"))


class Pick(unittest.TestCase):
    def names(self, changed):
        files, why = run_all.pick(changed, TESTS)
        return {f.name for f in files}, why

    def test_edge_script_picks_its_users_only(self):
        got, why = self.names(["scripts/rule_trace.py"])
        self.assertEqual(why, "")
        self.assertIn("test_rule_trace.py", got)
        self.assertLess(len(got), len(TESTS))                 # 端の台本なら全部にはならない

    def test_user_of_changed_script_is_followed(self):
        got, _ = self.names(["scripts/ticket_rules.py"])
        self.assertIn("test_rules.py", got)
        self.assertIn("test_cut_stage.py", got)               # cutcheck → ticket_rules をたどって、切る段の流れの試験も

    def test_untraceable_change_runs_all(self):
        got, why = self.names(["hooks/mainline_guard.sh"])
        self.assertEqual(len(got), len(TESTS))
        self.assertIn("たどれない", why)

    def test_changed_test_file_runs_itself(self):
        got, _ = self.names(["tests/test_holes.py"])
        self.assertIn("test_holes.py", got)


if __name__ == "__main__":
    unittest.main()
