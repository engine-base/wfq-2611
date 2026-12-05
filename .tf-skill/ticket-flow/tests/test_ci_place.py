"""プロジェクトごとに設定で決める物（ci.place・commit.pattern・2026-12-03）と、台帳の answer・exception の照らし"""
import datetime as dt
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import ci_place  # noqa: E402
from test_rule_trace import GOOD, Fixture  # noqa: E402

PLACE = {"visibility": "public", "runner": "github", "why": "2026-11-24 代表の決め"}


class CiPlace(unittest.TestCase):
    def test_missing_place_is_red(self):
        self.assertTrue(any("ci.place" in p for p in ci_place.config_problems({})))

    def test_written_place_is_green(self):
        self.assertEqual(ci_place.config_problems({"ci": {"place": PLACE}}), [])

    def test_bad_values_and_empty_reason_are_red(self):
        probs = ci_place.config_problems({"ci": {"place": {"visibility": "open", "runner": "cloud", "why": ""}}})
        self.assertEqual(len(probs), 3, probs)

    def test_rules_off_skips_place(self):
        self.assertEqual(ci_place.config_problems({"rules_off": {"R-084": "訳あり", "R-085": "訳あり"}}), [])

    def test_public_ok_only_when_written_public(self):
        self.assertTrue(ci_place.public_ok({"ci": {"place": PLACE}}))
        self.assertFalse(ci_place.public_ok({"ci": {"place": {**PLACE, "visibility": "private"}}}))
        self.assertFalse(ci_place.public_ok({}))

    def test_commit_pattern_matches_with_ticket_id(self):
        cfg = {"ci": {"place": PLACE}, "commit": {"pattern": r"^{id} [a-z]+(\([^)]*\))?: "}}
        rx = ci_place.commit_rx(cfg, "K-12")
        self.assertTrue(rx.match("K-12 docs: 説明"))
        self.assertFalse(rx.match("K-13 docs: 説明"))
        self.assertFalse(rx.match("docs: 説明"))
        self.assertEqual(ci_place.config_problems(cfg), [])

    def test_commit_pattern_unset_falls_back(self):
        self.assertIsNone(ci_place.commit_rx({}, "K-1"))

    def test_commit_pattern_without_id_or_broken_is_red(self):
        self.assertTrue(ci_place.commit_problems({"commit": {"pattern": "^[a-z]+: "}}))
        self.assertTrue(ci_place.commit_problems({"commit": {"pattern": "^{id} ("}}))


class RegistryAnswerException(unittest.TestCase):
    def errs(self, extra: str):
        return Fixture(GOOD.replace("- id: R-003\n", extra + "- id: R-003\n")).run()["errors"]

    def rule(self, body: str) -> str:
        return "- id: R-009\n  text: 例\n  source: ['t:src.md']\n" + body + "  enforce:\n    - machine: 'x @ t:gate.py#def check_x'\n"

    def test_answer_and_future_exception_are_green(self):
        until = (dt.date.today() + dt.timedelta(days=10)).isoformat()
        e = self.errs(self.rule(f"  answer: ['6422b6cbb732']\n  exception: {{until: {until}, reason: '作るまでの間の例外'}}\n"))
        self.assertEqual(e, [])

    def test_bad_answer_is_red(self):
        e = self.errs(self.rule("  answer: ['xyz']\n"))
        self.assertTrue(any("answer の形" in x for x in e), e)

    def test_exception_needs_until_and_reason(self):
        e = self.errs(self.rule("  exception: {reason: ''}\n"))
        self.assertTrue(any("期限" in x for x in e) and any("訳" in x for x in e), e)

    def test_expired_exception_is_red(self):
        e = self.errs(self.rule("  exception: {until: 2020-01-01, reason: '古い例外の訳'}\n"))
        self.assertTrue(any("過ぎた" in x for x in e), e)


if __name__ == "__main__":
    unittest.main()
