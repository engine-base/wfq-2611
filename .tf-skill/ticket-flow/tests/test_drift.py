"""控え帳の探す言葉：名前の決まった物だけを受け付ける（ふつうの言葉は言い換えで漏れる）"""
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import drift  # noqa: E402
from common import FlowError  # noqa: E402


class C:
    def __init__(self, root, text):
        self.root = pathlib.Path(root)
        (self.root / "drift.md").write_text(text, encoding="utf-8")
        self.cfg = {"drift": "drift.md"}


class DriftWords(unittest.TestCase):
    def mk(self, line):
        d = tempfile.mkdtemp(prefix="tf-drift-")
        return C(d, line + "\n")

    def test_identifier_and_decision_id_hit_regardless_of_wording(self):
        c = self.mk("- 2026-11-21 10:00 D-128.28 | 本文の形を改める | `D-128\\.28\\b` `ticket_sections` | 直す")
        self.assertEqual(len(drift.hits(c, "2026-11-20T00:00", "decisions: [D-128.28]\n言い方を変えた文")), 1)
        self.assertEqual(len(drift.hits(c, "2026-11-20T00:00", "select * from ticket_sections")), 1)
        self.assertEqual(drift.hits(c, "2026-11-20T00:00", "decisions: [D-128.280]"), [])

    def test_plain_words_are_refused(self):
        c = self.mk("- 2026-11-21 10:00 X-1 | 区画をやめる | `区画` | 直す")
        with self.assertRaises(FlowError) as e:
            drift.entries(c)
        self.assertIn("言い換えで漏れる", str(e.exception))

    def test_screen_text_needs_prefix(self):
        c = self.mk("- 2026-11-21 10:00 X-2 | 画面の字 | `字:(?<!お)知らせ(?!る)` | 直す")
        self.assertEqual(len(drift.hits(c, "2026-11-20T00:00", "知らせはまだありません")), 1)
        self.assertEqual(drift.hits(c, "2026-11-20T00:00", "お知らせはまだありません・知らせる人"), [])
        # 画面を持たないチケット（説明や試験の名前の字）には、字: だけの行を当てない。名前の決まった物の行は当てる
        self.assertEqual(drift.hits(c, "2026-11-20T00:00", "知らせはまだありません", screen=False), [])
        c2 = self.mk("- 2026-11-21 10:00 X-3 | 表をやめる | `ticket_sections` | 直す")
        self.assertEqual(len(drift.hits(c2, "2026-11-20T00:00", "ticket_sections", screen=False)), 1)

    def test_generated_files_are_not_searched(self):
        import subprocess  # noqa: PLC0415
        d = pathlib.Path(tempfile.mkdtemp(prefix="tf-drift-git-"))
        def g(*a):
            return subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True, check=True).stdout.strip()
        g("init", "-q"); g("config", "user.email", "t@example.invalid"); g("config", "user.name", "t")   # noqa: E702
        (d / "a.txt").write_text("x\n"); g("add", "-A"); g("commit", "-qm", "base")   # noqa: E702
        base = g("rev-parse", "HEAD")
        (d / "gen").mkdir(); (d / "gen" / "plan.md").write_text("根拠の決定：D-128.28\n")   # noqa: E702  作り手が作り直す生成物
        (d / "a.txt").write_text("自分で書いた行\n"); g("add", "-A"); g("commit", "-qm", "work")   # noqa: E702
        c = C(d, "- 2026-11-21 10:00 D-128.28 | 改める | `D-128\\.28\\b` | 直す")
        c.cfg["changes_ignore"] = ["gen/**"]
        diff = drift.authored_diff(c, d, base)
        self.assertIn("自分で書いた行", diff)
        self.assertEqual(drift.hits(c, "2026-11-20T00:00", diff), [])          # 生成物の中の番号には当たらない
        c.cfg["changes_ignore"] = []
        self.assertEqual(len(drift.hits(c, "2026-11-20T00:00", drift.authored_diff(c, d, base))), 1)



class AuthoredOwnCommitsTest(unittest.TestCase):
    """控え帳の当たりは自分のコミットの差分だけを見る（重ねた元の葉の差分で当たらない・2026-11-22）"""

    def test_only_given_commits(self):
        import subprocess
        d = pathlib.Path(tempfile.mkdtemp(prefix="tf-drift-own-"))
        run = lambda *a: subprocess.run(["git", "-C", str(d), *a], check=True, capture_output=True, text=True).stdout.strip()
        run("init", "-q"); run("config", "user.email", "a@b"); run("config", "user.name", "a")
        (d / "base.txt").write_text("x\n"); run("add", "-A"); run("commit", "-qm", "base")
        base = run("rev-parse", "HEAD")
        (d / "dep.txt").write_text("ticket_sections\n"); run("add", "-A"); run("commit", "-qm", "K-1 dep")
        (d / "mine.txt").write_text("own change\n"); run("add", "-A"); run("commit", "-qm", "K-2 mine")
        mine = run("rev-parse", "HEAD")

        class C:
            cfg = {}
        self.assertIn("ticket_sections", drift.authored_diff(C(), d, base))
        own = drift.authored_diff(C(), d, base, [mine])
        self.assertIn("own change", own)
        self.assertNotIn("ticket_sections", own)


if __name__ == "__main__":
    unittest.main()
