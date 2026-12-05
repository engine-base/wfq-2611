"""決まりの台帳の照らし：守らせる所の無い決まり・実在しない道・台帳に無い id を赤にする"""
import pathlib
import sys
import tempfile
import textwrap
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import rule_trace  # noqa: E402

CHECKLIST = """# 見る表
## 切る段の精査
- CR-01 期待結果は起きる結果 〔R-001〕
"""
CARDS = """# 役のカード
## 作る人（段の葉）
```
1. 試験は変えない 〔R-002〕
```
## レビューの人
読むだけ
"""


class Fixture:
    def __init__(self, rules: str, checklist: str = CHECKLIST, cards: str = CARDS):
        self.d = pathlib.Path(tempfile.mkdtemp(prefix="tf-rule-trace-"))
        (self.d / "src.md").write_text("出どころ\n", encoding="utf-8")
        (self.d / "gate.py").write_text("def check_x():\n    pass\n", encoding="utf-8")
        (self.d / "checklist.md").write_text(checklist, encoding="utf-8")
        (self.d / "roles.md").write_text(cards, encoding="utf-8")
        head = textwrap.dedent(f"""\
            roots:
              t: {self.d}
            files:
              checklist: t:checklist.md
              cards: t:roles.md
            rules:
            """)
        (self.d / "registry.yaml").write_text(head + textwrap.dedent(rules), encoding="utf-8")

    def run(self):
        return rule_trace.check(rule_trace.load(self.d / "registry.yaml", {}))


GOOD = """\
- id: R-001
  text: 期待結果は起きる結果で書く
  source: ['t:src.md §1']
  enforce:
    - review: CR-01
- id: R-002
  text: 試験を変えない
  source: ['t:src.md']
  enforce:
    - machine: 'x の検査 @ t:gate.py#def check_x'
    - card: 作る人
- id: R-003
  text: 由来の話
  source: ['t:src.md']
  enforce:
    - history: 決まりではない
"""


class RuleTrace(unittest.TestCase):
    def errs(self, rules, **kw):
        return Fixture(rules, **kw).run()["errors"]

    def test_green_when_every_rule_has_a_place_and_ids_match_both_ways(self):
        res = Fixture(GOOD).run()
        self.assertEqual(res["errors"], [])
        self.assertEqual(res["rules"], 3)
        self.assertEqual(res["counts"], {"machine": 1, "review": 1, "card": 1, "history": 1})

    def test_rule_without_enforcement_is_red(self):
        e = self.errs(GOOD + "- id: R-004\n  text: 文だけ\n  source: ['t:src.md']\n")
        self.assertTrue(any("R-004：守らせる所が無い" in x for x in e), e)

    def test_unknown_kind_is_red(self):
        e = self.errs(GOOD + "- id: R-004\n  text: x\n  source: ['t:src.md']\n  enforce:\n    - memo: 覚えておく\n")
        self.assertTrue(any("R-004：守らせる所の形が違う" in x for x in e), e)

    def test_machine_path_missing_is_red(self):
        e = self.errs(GOOD.replace("t:gate.py#def check_x", "t:nope.py#def check_x"))
        self.assertTrue(any("machine の道が無い" in x for x in e), e)

    def test_machine_anchor_missing_is_red(self):
        e = self.errs(GOOD.replace("#def check_x", "#def check_gone"))
        self.assertTrue(any("印「def check_gone」" in x for x in e), e)

    def test_machine_without_anchor_is_red(self):
        e = self.errs(GOOD.replace("t:gate.py#def check_x", "t:gate.py"))
        self.assertTrue(any("machine の形が違う" in x for x in e), e)

    def test_source_file_missing_is_red(self):
        e = self.errs(GOOD.replace("'t:src.md §1'", "'t:moved-away.md §1'"))
        self.assertTrue(any("出どころのファイルが無い" in x for x in e), e)

    def test_review_item_missing_or_without_id_is_red(self):
        e = self.errs(GOOD.replace("review: CR-01", "review: CR-09"))
        self.assertTrue(any("見る表に項目 CR-09 が無い" in x for x in e), e)
        e = self.errs(GOOD, checklist=CHECKLIST.replace(" 〔R-001〕", ""))
        self.assertTrue(any("CR-01 に 〔R-001〕 が無い" in x for x in e), e)
        self.assertTrue(any("見る表の CR-01 に台帳の id が無い" in x for x in e), e)

    def test_card_missing_or_without_id_is_red(self):
        e = self.errs(GOOD.replace("card: 作る人", "card: 段リーダー"))
        self.assertTrue(any("「段リーダー」が roles.md に無い" in x for x in e), e)
        e = self.errs(GOOD, cards=CARDS.replace(" 〔R-002〕", ""))
        self.assertTrue(any("「作る人」に 〔R-002〕 が無い" in x for x in e), e)

    def test_ids_in_checklist_and_cards_must_exist_in_registry(self):
        e = self.errs(GOOD, checklist=CHECKLIST + "- CR-02 何か 〔R-777〕\n")
        self.assertTrue(any("CR-02 の 〔R-777〕 が台帳に無い" in x for x in e), e)
        e = self.errs(GOOD, cards=CARDS + "- 足した行 〔R-888〕\n")
        self.assertTrue(any("〔R-888〕 が台帳に無い" in x for x in e), e)

    def test_id_in_card_that_registry_does_not_name_is_red(self):
        e = self.errs(GOOD, cards=CARDS.replace("読むだけ", "読むだけ 〔R-001〕"))
        self.assertTrue(any("台帳の R-001 がこのカードを守らせる所に挙げていない" in x for x in e), e)

    def test_history_cannot_be_combined(self):
        e = self.errs(GOOD.replace("    - history: 決まりではない", "    - history: 決まりではない\n    - review: CR-01"))
        self.assertTrue(any("R-003：history はほかの守らせる所と併せない" in x for x in e), e)

    def test_duplicate_and_malformed_ids_are_red(self):
        e = self.errs(GOOD + "- id: R-001\n  text: x\n  source: ['t:src.md']\n  enforce:\n    - review: CR-01\n")
        self.assertTrue(any("R-001：id が重なっている" in x for x in e), e)
        e = self.errs(GOOD + "- id: R-1\n  text: x\n")
        self.assertTrue(any("id の形が違う" in x for x in e), e)

    def test_empty_registry_is_red(self):
        e = self.errs("")
        self.assertTrue(any("1 つも無い" in x for x in e), e)

    def test_todo_and_conflict_are_listed(self):
        res = Fixture(GOOD.replace("  text: 試験を変えない\n", "  text: 試験を変えない\n  todo_machine: true\n  conflict: 別の文書と逆\n")).run()
        self.assertEqual([t["id"] for t in res["todo_machine"]], ["R-002"])
        self.assertEqual(res["conflict"][0]["conflict"], "別の文書と逆")
        self.assertTrue(any("R-002：todo_machine が残っている" in x for x in res["errors"]), "機械で見られるのに見ていない決まりは赤")

    def test_no_todo_is_green(self):
        res = Fixture(GOOD).run()
        self.assertFalse([x for x in res["errors"] if "todo_machine" in x])

    def test_main_exit_code(self):
        f = Fixture(GOOD)
        self.assertEqual(rule_trace.main(["--registry", str(f.d / "registry.yaml")]), 0)
        f = Fixture(GOOD + "- id: R-004\n  text: 文だけ\n  source: ['t:src.md']\n")
        self.assertEqual(rule_trace.main(["--registry", str(f.d / "registry.yaml")]), 1)


@unittest.skipUnless(rule_trace.DEFAULT_REGISTRY.is_file(), "このPCに台帳が無い")
class RealRegistry(unittest.TestCase):
    def test_real_registry_is_green(self):
        data = rule_trace.load(rule_trace.DEFAULT_REGISTRY, {})
        roots_ok = all(pathlib.Path(rule_trace.os.path.expanduser(v)).exists() for v in data["roots"].values())
        if not roots_ok:
            self.skipTest("台帳の roots の一部がこの PC に無い")
        self.assertEqual(rule_trace.check(data)["errors"], [])


if __name__ == "__main__":
    unittest.main()
