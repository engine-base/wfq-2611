"""重い試験を取りに行く形で流す台本（assets/ci/ci_pull.py）の試験：同じ 1 本を 2 台が取らない・全部取られたら終わる・落ちと二重を見つける・印を消す"""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

PULL = pathlib.Path(__file__).resolve().parents[1] / "assets" / "ci" / "ci_pull.py"


class CiPull(unittest.TestCase):
    def setUp(self) -> None:
        self.t = tempfile.TemporaryDirectory()
        d = pathlib.Path(self.t.name)
        subprocess.run(["git", "init", "-q", "--bare", str(d / "o.git")], check=True)
        self.w = d / "w"
        subprocess.run(["git", "init", "-q", str(self.w)], check=True)
        (self.w / "queue.txt").write_text("".join(f"tests/f{i}.spec.ts\n" for i in range(12)), encoding="utf-8")
        for a in (["add", "-A"], ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "t"], ["remote", "add", "origin", str(d / "o.git")]):
            subprocess.run(["git", *a], cwd=self.w, check=True, capture_output=True)
        self.env = {**os.environ, "GITHUB_RUN_ID": "5", "GITHUB_RUN_ATTEMPT": "1"}

    def tearDown(self) -> None:
        self.t.cleanup()

    def pull(self, *a: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(PULL), *a, "--list", "queue.txt"], cwd=self.w, env=self.env, capture_output=True, text=True)

    def test_workers_take_each_file_exactly_once(self) -> None:
        loop = (f'while f=$("{sys.executable}" "{PULL}" take --list queue.txt --part $P); do '
                f'"{sys.executable}" "{PULL}" done --list queue.txt --part $P --item "$f" --rc 0 --out res; done')
        procs = [subprocess.Popen(["sh", "-c", loop], cwd=self.w, env={**self.env, "P": f"w{k}"}) for k in range(4)]
        self.assertEqual([p.wait() for p in procs], [0, 0, 0, 0], "全部取られたら take が 1 を返し、while が終わる")
        names = sorted(p.name for p in (self.w / "res").iterdir())
        self.assertEqual(sorted(int(n.split("-")[0]) for n in names), list(range(12)), "どのファイルもちょうど 1 台が流した")
        self.assertEqual(self.pull("check", "--out", "res").returncode, 0)
        self.assertEqual(self.pull("take", "--part", "late").returncode, 1, "後から来た台は何も取らない")
        r = self.pull("release")
        self.assertIn("12 本", r.stdout)
        self.assertEqual(subprocess.run(["git", "ls-remote", "origin", "refs/tf-claim/*"], cwd=self.w, capture_output=True, text=True).stdout, "")

    def test_check_finds_missing_and_twice(self) -> None:
        for k, f in enumerate(["tests/f0.spec.ts", "tests/f1.spec.ts", "tests/f1.spec.ts"]):
            self.assertEqual(self.pull("done", "--part", f"w{k}", "--item", f, "--out", "res").returncode, 0)
        r = self.pull("check", "--out", "res")
        self.assertEqual(r.returncode, 1)
        self.assertIn("2 回流した", r.stdout)
        self.assertIn("結果が無い", r.stdout)

    def test_unreachable_origin_is_an_error_not_done(self) -> None:
        subprocess.run(["git", "remote", "set-url", "origin", str(self.w / "nowhere.git")], cwd=self.w, check=True)
        r = self.pull("take", "--part", "w1")
        self.assertEqual(r.returncode, 2, r.stderr)


if __name__ == "__main__":
    unittest.main()
