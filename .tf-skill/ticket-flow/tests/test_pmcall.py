#!/usr/bin/env python3
"""PM を呼ぶ口（pmcall.py）と、段の全部の CI の赤で葉を作る段に戻したときに PM を呼ぶことの試験。

  python3 tests/test_pmcall.py
"""
from __future__ import annotations

import subprocess
import sys
import threading
import time
import unittest

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from test_e2e import S  # noqa: E402
from test_queue import Queue  # noqa: E402

sys.path.insert(0, str(S))


class PmCall(Queue):
    def wait(self, timeout="5"):
        return subprocess.run([sys.executable, str(S / "flow.py"), "wait", "--timeout", timeout],
                              cwd=self.repo, env=self.env, capture_output=True, text=True)

    def ctx(self):
        import common  # noqa: PLC0415
        return common.Ctx(str(self.repo))

    def test_p1_call_before_wait_is_not_lost(self):
        import pmcall  # noqa: PLC0415
        self.assertTrue(pmcall.raise_call(self.ctx(), "a", "", "赤 K-1"))
        r = self.wait()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("赤 K-1", r.stdout)
        self.assertEqual(self.wait("0.5").returncode, 2)          # 読んだ呼び出しは繰り返さない

    def test_p2_wait_sleeps_until_called(self):
        import pmcall  # noqa: PLC0415
        t0 = time.time()
        threading.Timer(1.0, lambda: pmcall.raise_call(self.ctx(), "b", "", "止まった K-2")).start()
        r = self.wait("10")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("止まった K-2", r.stdout)
        self.assertLess(time.time() - t0, 5)

    def test_p3_same_key_is_not_repeated(self):
        import pmcall  # noqa: PLC0415
        c = self.ctx()
        self.assertTrue(pmcall.raise_call(c, "k", "K-1", "x"))
        self.assertFalse(pmcall.raise_call(c, "k", "K-1", "x"))
        self.assertTrue(pmcall.raise_call(c, "j", "K-1", "x"))              # 種類が違えば呼ぶ

    def test_p4_red_leaf_in_stage_ci_calls_pm(self):
        self.to_merge_stage("K-301")
        (self.fake_state / "fail_rows").write_text("K301-API-001\n")
        self.mergeq(ok=False)
        r = self.wait("2")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("K-301 を作る段に戻した", r.stdout)                  # 赤の葉だけを作る人に直させる（PM が作る人を起こす）
        self.assertIn("K301-API-001", r.stdout)


def load_tests(loader, tests, pattern):
    import unittest as u  # noqa: PLC0415
    return u.TestSuite(PmCall(n) for n in sorted(vars(PmCall)) if n.startswith("test_p"))


if __name__ == "__main__":
    unittest.main()
