#!/usr/bin/env python3
"""人が通す確認（段の締め・段をまたぐ通し）の通しの試験。決める人（2026-11-18）「各段ごと？統合ごと？とかで人間が操作して
テストするフローの項目はつくってるよね？」→ 作っていなかった（全部の CI が緑なら段を締めていた）。土台は test_e2e.py の E2E（本物の git）。

1 --init がチケットの印の行（人が確かめる・judge-skip）を集め、流れの行の枠を作る（在れば足りない行だけ足す）
2 空・NG があると human が 0 以外。NG に「→ <チケット>」が無いとそれを言う（段の締めはこの数えで本線の前に止まる・test_queue 4s10）
3 全部 OK なら human が 0 で report に出る
4 --cross の表が report に出る。--export は設定の台本に表を渡す

  python3 tests/test_human.py
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_returns import Returns  # noqa: E402


def md(tid: str, rows: dict[str, str], parent: str | None = None, flow: str | None = None, skip: dict | None = None) -> str:
    head = ["---", f"id: {tid}"] + ([f"parent: {parent}"] if parent else []) + ([f"flow: {flow}"] if flow else [])
    head += ["tests: []", "changes: [src/app.py]", "depends_on: []", "---", "## テスト仕様", "| 行 | 期待結果 |", "|---|---|"]
    body = "\n".join(head + [f"| {r} | {v} |" for r, v in rows.items()]) + "\n"
    if skip:
        body += "\n```judge-skip\n" + "".join(f"- {r}: {v}\n" for r, v in skip.items()) + "```\n"
    return body


TICKETS = {
    "tickets/S2.md": md("S2", {}),
    "tickets/K-80.md": md("K-80", {"K80-API-001": "200 を返す", "K80-UI-002": "人が確かめる：ログイン画面に「ようこそ」と出る"},
                          parent="S2", flow="登録してログインする"),
    "tickets/K-81.md": md("K-81", {"K81-API-001": "200 を返す"}, parent="K-80", flow="登録してログインする",
                          skip={"K81-MAIL-002": "本物のメールは staging でだけ届く"}),
    "tickets/K-82.md": md("K-82", {"K82-API-001": "人が確かめる：招待のメールが届く"}, parent="S2", flow="人を招く"),
    "tickets/K-90.md": md("K-90", {"K90-API-001": "人が確かめる：別の段の物"}),
}


class Human(Returns):
    def setUp(self):
        super().setUp()
        self.set_config("", TICKETS)
        self.table = self.repo / ".ticket-flow" / "human" / "S2.md"

    def fill(self, path: pathlib.Path, result: str = "OK", memo: dict | None = None, results: dict | None = None):
        """下書きの埋め草を手順と期待で埋め、結果を付ける（人が通した形）"""
        out = []
        text = path.read_text(encoding="utf-8")
        points = [i for i in re.findall(r"^\|\s*([A-Z]+-\d+)\s*\|", text, re.M) if not re.match(r"[FC]-", i)]
        for line in text.splitlines():
            m = re.match(r"\|\s*([A-Z]+-\d+)\s*\|", line)
            if m:
                cs = re.split(r"(?<!\\)\|", line)[1:-1]
                cs = [c.strip() for c in cs]
                cs[2] = "画面を開いて押す" if "（書く" in cs[2] else cs[2]
                cs[3] = "画面に結果が出る" if "（書く" in cs[3] else cs[3]
                cs[4] = (results or {}).get(cs[0], result)
                cs[5] = (memo or {}).get(cs[0], cs[5])
                if re.match(r"[FC]-", cs[0]) and points:   # 人が通す流れが、観点を全部通す（観点の ID を書く）
                    cs[5] = f"{cs[5]} 観点 {' '.join(points)}".strip()
                line = "| " + " | ".join(cs) + " |"
            out.append(line)
        path.write_text("\n".join(out) + "\n", encoding="utf-8")

    # ── 1 下書き ──
    def test_h1_init_collects_marked_rows_and_flow_frames(self):
        out = self.flow("human", "S2", "--init")
        self.assertIn("作った", out.stdout)
        text = self.table.read_text(encoding="utf-8")
        for rid in ("K80-UI-002", "K81-MAIL-002", "K82-API-001"):         # 印の行（人が確かめる・judge-skip）
            self.assertIn(rid, text)
        self.assertIn("本物のメールは staging でだけ届く", text)
        self.assertNotIn("K80-API-001", text)                               # 機械で確かめる行は入れない
        self.assertNotIn("K90", text)                                       # 別の大分類のチケット
        self.assertIn("| F-01 | 登録してログインする |", text)            # 利用者の用事ごとに流れの行の枠
        self.assertIn("| F-02 | 人を招く |", text)
        for k in ("V-01", "M-01", "X-01"):                                  # 見た目・メール・外のつなぎ
            self.assertIn(f"| {k} |", text)
        # もう一度流しても重ねない。チケットに印の行が増えたら、その行だけ足す
        self.assertIn("0 行", self.flow("human", "S2", "--init").stdout)
        self.set_config("", {"tickets/K-82.md": md("K-82", {"K82-API-001": "人が確かめる：招待のメールが届く",
                                                            "K82-UI-003": "人が確かめる：招待の画面に名前が出る"}, parent="S2", flow="人を招く")})
        self.assertIn("1 行", self.flow("human", "S2", "--init").stdout)
        text2 = self.table.read_text(encoding="utf-8")
        self.assertTrue(text2.startswith(text.rstrip("\n")))
        self.assertEqual(text2.count("K82-API-001"), 1)
        self.assertIn("K82-UI-003", text2)
        # 大分類のチケットが無い ID は止める
        self.assertIn("チケットが無い", self.flow("human", "S9", "--init", ok=False).stderr)

    # ── 2 空・NG で止まる ──
    def test_h2_empty_or_ng_stops_human(self):
        self.flow("human", "S2", "--init")
        out = self.flow("human", "S2", ok=False)                           # 下書きのまま：未記入・空
        self.assertIn("未記入", out.stdout)
        self.fill(self.table, results={"F-01": ""})
        self.assertIn("空 1", self.flow("human", "S2", ok=False).stdout)
        self.fill(self.table, results={"F-01": "NG"})
        self.assertIn("直しのチケットに結んでいない NG F-01", self.flow("human", "S2", ok=False).stdout)
        self.fill(self.table, results={"F-01": "NG"}, memo={"F-01": "→ K-99 で直す"})   # 結んでも、NG が残る間は通らない
        out = self.flow("human", "S2", ok=False).stdout
        self.assertNotIn("結んでいない", out)
        self.assertIn("NG の行 F-01", out)

    # ── 3 全部 OK ──
    def test_h3_all_ok_passes_and_is_reported(self):
        self.flow("human", "S2", "--init")
        self.fill(self.table)
        self.assertEqual(self.flow("human", "S2").returncode, 0)
        self.assertIn("人の確認 S2：OK", self.flow("report").stdout)

    # ── 4 段をまたぐ通し・外の表 ──
    def test_h4_cross_table_in_report_and_export(self):
        out = self.flow("human", "--cross", "start", "S2", "K-90")
        self.assertIn("作った", out.stdout)
        path = self.repo / ".ticket-flow" / "human" / "cross-start.md"
        text = path.read_text(encoding="utf-8")
        self.assertIn("| C-01 | 登録してログインする |", text)
        self.assertIn("K-90", text)
        self.assertIn("段をまたぐ通し start：OK 0/", self.flow("report").stdout)
        self.fill(path)
        self.assertEqual(self.flow("human", "--cross", "start").returncode, 0)
        self.assertRegex(self.flow("report").stdout, r"段をまたぐ通し start：OK (\d+)/\1")
        self.flow("human", "S2", "--init")
        # 外の表：設定が無ければ止める。在れば {file} を渡して流す
        self.assertIn("human_check.export", self.flow("human", "S2", "--export", ok=False).stderr)
        self.set_config("human_check:\n  export: \"python3 tools/export.py {file}\"\n",
                        {"tools/export.py": "import sys, pathlib\npathlib.Path('exported.txt').write_text(sys.argv[1])\n"})
        self.flow("human", "S2", "--export")
        self.assertTrue((self.repo / "exported.txt").read_text().endswith("S2.md"))


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromNames([f"{Human.__name__}.{n}" for n in dir(Human) if n.startswith("test_h")], sys.modules[__name__])



class FlowsTest(unittest.TestCase):
    """人が通すのは少ない流れ。観点は全部、どれかの流れが ID で通す（2026-11-19 決める人：100 行は多すぎる）"""

    def test_points_must_be_covered_and_flows_capped(self):
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
        import human  # noqa: PLC0415
        rows = [{"id": "F-01", "steps": "入る（H2-001 H2-002）", "expect": "中の画面", "result": "OK", "memo": ""},
                {"id": "H2-001", "steps": "a", "expect": "b", "result": "", "memo": ""},
                {"id": "H2-002", "steps": "a", "expect": "b", "result": "", "memo": ""},
                {"id": "H2-003", "steps": "a", "expect": "b", "result": "", "memo": ""}]
        n = human.count(rows)
        self.assertEqual((n["rows"], n["ok"], n["points"]), (1, 1, 3))
        self.assertEqual(n["uncovered"], ["H2-003"])
        self.assertFalse(human.all_ok(n))
        rows[0]["memo"] = "観点 H2-003"
        self.assertTrue(human.all_ok(human.count(rows)))
        many = [{"id": f"H2-{i:03d}", "steps": "a", "expect": "b", "result": "OK", "memo": ""} for i in range(20)]
        self.assertTrue(human.count(many, max_flows=15)["too_many"])   # 流れにまとめていない 20 行は締めない


class SheetTest(unittest.TestCase):
    """人に渡す表は 1 行 1 手順（2026-11-19 決める人：文字を詰めた 1 行の流れは読めない）"""

    def test_steps_split_but_not_inside_parens(self):
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
        import human_sheet  # noqa: PLC0415
        s = human_sheet.split_numbered("① 登録する（段1 の F-01 ③〜⑤）→「続ける」（H2-023） ② 開く ③ 押す")
        self.assertEqual([n for n, _ in s], ["①", "②", "③"])
        do, ids = human_sheet.pull_points(s[0][1])
        self.assertEqual(ids, ["H2-023"])
        self.assertNotIn("H2-023", do)

if __name__ == "__main__":
    unittest.main(verbosity=2)
