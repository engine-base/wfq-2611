#!/usr/bin/env python3
"""flow.py plan（切る段の最後に全体の時間を出す）の試験。土台は test_e2e.py の E2E と同じ（本物の git）。

  python3 tests/test_plan.py
"""
from __future__ import annotations

import pathlib
import subprocess
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_e2e import E2E, ticket  # noqa: E402


class Plan(E2E):
    def test_36_plan_builds_all_leaves_at_once_and_suggests_merging_tiny_ones(self):
        def tk(tid, deps, hours, changes):
            return ticket(tid, [f"{tid.replace('-', '')}-API-001"], [], deps, changes=changes).replace("---\n## テスト", f"estimate_hours: {hours}\n---\n## テスト", 1)
        self.git(self.repo, "branch", "c/P", "work")
        cut = self.tmp / "cutP"
        self.git(self.repo, "worktree", "add", "-q", str(cut), "c/P")
        self.write(cut, {"tickets/K-40.md": tk("K-40", [], 1, ["src/K-40.py"]), "tickets/K-41.md": tk("K-41", ["K-40"], 1, ["src/K-41.py"]),
                         "tickets/K-42.md": tk("K-42", ["K-41"], 0.1, ["src/shared.py"]), "tickets/K-43.md": tk("K-43", ["K-42"], 0.1, ["src/shared.py"])})
        self.git(cut, "add", "-A")
        subprocess.run(["git", "-C", str(cut), "commit", "-qm", "P cut: 切る"], env=self.env, check=True)
        out = self.flow("plan", "--ref", "c/P", "--wip", "4", "--ci-min", "12", "--merge-min", "1")
        self.assertEqual(out.returncode, 0)                                # 依存の理由が無くても止めない（依存では待たない）
        self.assertIn("全体 0 時間 33 分", out.stdout)                      # 作る 5（実測が無いので plan.build_min・書き手の見込みは使わない）＋レビュー 15＋全部の CI 12＋取り込み 1
        self.assertIn("書き手の見込みは使わない", out.stdout)
        self.assertIn("いちばん長い葉：K-40", out.stdout)
        self.assertIn("まとめる候補：K-42 と K-43", out.stdout)              # 小さい葉が依存で結ばれ同じファイルを触る
        self.assertNotIn("鎖", out.stdout)
        out = self.flow("plan", "--ref", "c/P", "--wip", "1", "--ci-min", "12", "--merge-min", "1")
        self.assertIn("全体 0 時間 48 分", out.stdout)                      # 同時 1 本なら作る時間の合計（4×5）＋15＋12＋1


def load_tests(loader, tests, pattern):
    return unittest.TestSuite([Plan("test_36_plan_builds_all_leaves_at_once_and_suggests_merging_tiny_ones")])


if __name__ == "__main__":
    unittest.main(verbosity=2)
