#!/usr/bin/env python3
"""切る段の新しい形（design.md「切る段の進め方」・2026-12-02）。土台は test_returns.py（本物の git）。

c1 cut-review --check：記録せずに同じ検査を何本もまとめて流し、赤を全部出す
c2 精査の報告に「## 見た行」が無い・行が欠ければ記録しない
c3 差し戻しは確認（2 回目）の形：指摘の番号ごとに直った・新しい指摘は直して壊れた所だけ
c4 freeze と設計図：固めた版は設計図に無いチケットを止める（係の枝 c/<版>-<係> も）・固めた後に足したチケットは設計図が止める
c5 設計図の重なり・依存の輪・書き手の受け持ちの数

  python3 tests/test_cut_stage.py
"""
from __future__ import annotations

import json
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_returns  # noqa: E402
from test_returns import test_file, tk  # noqa: E402


class CutStage(test_returns.Returns):
    def two(self, name: str, bad: bool = False):
        body = "\n実装は K-301 と同じ形で作る\n" if bad else ""
        return self.cut(name, {"tickets/K-301.md": tk("K-301", ["K301-API-001", "K301-API-002"], ["tests/test_k_301.py"], ["src/a.py"]),
                               "tests/test_k_301.py": test_file(["K301-API-001", "K301-API-002"]),
                               "tickets/K-302.md": tk("K-302", ["K302-API-001"], ["tests/test_k_302.py"], ["src/b.py"], body=body),
                               "tests/test_k_302.py": test_file(["K302-API-001"])})

    def rep(self, name: str, text: str) -> str:
        p = self.tmp / name
        p.write_text(text, encoding="utf-8")
        return str(p)

    def test_c1_check_runs_many_without_recording_and_lists_all_reds(self):
        self.two("S", bad=True)
        out = self.flow("cut-review", "K-301", "K-302", "--cut", "c/S", "--check", ok=False)
        self.assertIn("OK  K-301", out.stdout)
        self.assertIn("RED K-302", out.stdout)
        self.assertIn("1/2 本が赤", out.stderr)
        sf = self.repo / ".ticket-flow" / "state.json"
        self.assertFalse(sf.is_file() and json.loads(sf.read_text()).get("cut_reviews"))   # 記録しない

    def test_c1b_check_on_ci_groups_by_capacity_and_records_from_ci_result(self):
        import os, zipfile  # noqa: E401, PLC0415
        self.two("S", bad=True)
        sent, gh = self.tmp / "sent.txt", self.tmp / "ghbin"
        gh.mkdir()
        (gh / "gh").write_text("#!/usr/bin/env python3\nimport sys,os,re\nu=sys.argv[-1]\nm=re.search(r'name=cutcheck-([\\w-]+)',u)\n"
                               "if m:\n  print('{\"artifacts\":[{\"id\":\"'+m.group(1)+'\"}]}' if os.path.exists(os.environ['Z']+'/'+m.group(1)) else '{}')\n"
                               "else:\n  sys.stdout.buffer.write(open(os.environ['Z']+'/'+u.split('/')[-2],'rb').read())\n")
        (gh / "gh").chmod(0o755)
        self.env = {**self.env, "PATH": f"{gh}:{self.env['PATH']}", "Z": str(self.tmp)}
        (self.repo / ".ticket-flow").mkdir(exist_ok=True)
        (self.repo / ".ticket-flow" / "local.yaml").write_text(
            "ci: {targets: [{name: small, remote: origin, repo: o/small, capacity: 1}, {name: big, remote: origin, repo: o/big, capacity: 1}]}\n"
            f"cut: {{check_on: ci, check_cmd: 'echo {{repo}} {{ids}} >> {sent}'}}\n")
        out = self.flow("cut-review", "K-301", "K-302", "--cut", "c/S", "--check")   # 手元では流さない（K-302 の赤は出ない）
        self.assertEqual(sent.read_text(), "o/small K-301 K-302\n")   # 容量 1 → 1 組に 2 本（R-223）
        self.assertIn("1 組・1 組 2 本", out.stdout)
        sha = os.popen(f"git -C {self.repo} rev-parse c/S").read().strip()
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
        import cutstage  # noqa: PLC0415
        from common import Ctx  # noqa: PLC0415
        mark = cutstage.skill_mark(Ctx(self.repo))
        for tid, body in (("K-301", f"版 c/S {sha}\nスキル {mark}\nOK  K-301\n"), ("K-302", f"版 c/S 0000\nスキル {mark}\nOK  K-302\n")):
            with zipfile.ZipFile(self.tmp / tid, "w") as z:
                z.writestr(f"cutcheck-{tid}.txt", body)
        r = self.rep("R.md", "x")
        out = self.flow("cut-review", "K-301", "K-302", "--cut", "c/S", "--report", r, ok=False)   # 記録は台の結果で（R-225）
        self.assertIn("今の版", out.stderr)            # K-302 は版がずれている
        self.assertNotIn("台の回の結果が無い", out.stderr)

    def test_c2_report_must_list_every_row_seen(self):
        self.two("S")
        short = self.rep("R.md", "判定: 合格\n対象: K-301\n\n## 見た行\n- K301-API-001\n")
        out = self.flow("cut-review", "K-301", "--cut", "c/S", "--report", short, ok=False)
        self.assertIn("K301-API-002", out.stderr)
        none = self.rep("R0.md", "判定: 合格\n対象: K-301\n")
        self.assertIn("## 見た行", self.flow("cut-review", "K-301", "--cut", "c/S", "--report", none, ok=False).stderr)
        # 2 本を 1 回で：報告は「対象:」で葉ごとに選ぶ
        r1 = self.rep("R1.md", "判定: 合格\n対象: K-301\n\n## 見た行\n- K301-API-001\n- K301-API-002\n")
        r2 = self.rep("R2.md", "判定: 合格\n対象: K-302\n\n## 見た行\n- K302-API-001\n")
        self.flow("cut-review", "K-301", "K-302", "--cut", "c/S", "--report", r1, r2)
        self.assertEqual(set(self.state()["cut_reviews"]), {"K-301", "K-302"})

    def test_c3_confirm_is_per_finding_and_new_findings_only_as_breakage(self):
        self.two("S")
        first = self.rep("R.md", "判定: 差し戻し\n対象: K-302\n\n## 見た行\n- K302-API-001\n\n## 指摘\n- F1: tests/test_k_302.py:1 期待を直す\n- F2: tickets/K-302.md:5 行を足す\n")
        bad = [("判定: 合格\n対象: K-302\n\n## 確認\n- F1: 直った\n\n## 直して壊れた所\n無し\n", "確認に無い指摘：F2"),
               ("判定: 合格\n対象: K-302\n\n## 確認\n- F1: 直った\n- F2: 直っていない\n\n## 直して壊れた所\n無し\n", "直っていない指摘：F2"),
               ("判定: 合格\n対象: K-302\n\n## 確認\n- F1: 直った\n- F2: 直った\n- F3: 直った\n\n## 直して壊れた所\n無し\n", "1 回目に無い指摘の番号：F3"),
               ("判定: 合格\n対象: K-302\n\n## 確認\n- F1: 直った\n- F2: 直った\n\n## 指摘\n- 別の物\n\n## 直して壊れた所\n無し\n", "外の節"),
               ("判定: 差し戻し\n対象: K-302\n\n## 確認\n- F1: 直った\n- F2: 直った\n\n## 直して壊れた所\n- src/b.py:3 壊れた\n", "直して壊れた所がある")]
        for i, (text, want) in enumerate(bad):
            out = self.flow("cut-review", "K-302", "--cut", "c/S", "--report", first, "--confirm", self.rep(f"C{i}.md", text), ok=False)
            self.assertIn(want, out.stderr)
        ok = self.rep("C.md", "判定: 合格\n対象: K-302\n\n## 確認\n- F1: 直った\n- F2: 直った（行を足した）\n\n## 直して壊れた所\n無し（直した 2 か所の周りを読んだ・K-1435 の形）\n")
        self.flow("cut-review", "K-302", "--cut", "c/S", "--report", first, "--confirm", ok)
        self.assertTrue(self.state()["cut_reviews"]["K-302"]["confirm"].endswith("C.md"))
        nofid = self.rep("Rn.md", "判定: 差し戻し\n対象: K-301\n\n## 見た行\n- K301-API-001\n- K301-API-002\n\n## 指摘\n- 期待を直す\n")
        out = self.flow("cut-review", "K-301", "--cut", "c/S", "--report", nofid, "--confirm", ok, ok=False)
        self.assertIn("番号が無い", out.stderr)

    def test_c4_frozen_version_stops_tickets_outside_blueprint(self):
        self.two("v1.0.5")
        self.flow("freeze", "v1.0.5", "--why", "範囲を固めた")
        r = self.rep("R.md", "判定: 合格\n対象: K-301\n\n## 見た行\n- K301-API-001\n- K301-API-002\n")
        self.assertIn("flow.py blueprint", self.flow("cut-review", "K-301", "--cut", "c/v1.0.5", "--check", ok=False).stdout)
        bp = self.rep("bp.yaml", "stage: v1.0.5\ntickets:\n"
                      "  - {id: K-301, title: 一, source: 要望1, mock: なし, touches: [src/a.py], writer: W1}\n")
        self.assertIn("チケットの並びを固めた", self.flow("blueprint", bp).stdout)
        self.flow("cut-review", "K-301", "--cut", "c/v1.0.5", "--report", r)
        self.git(self.repo, "branch", "c/v1.0.5-b", "c/v1.0.5")               # 係の枝も同じ版
        out = self.flow("cut-review", "K-302", "--cut", "c/v1.0.5-b", "--check", ok=False)
        self.assertIn("次の版", out.stdout)
        bp2 = self.rep("bp2.yaml", "stage: v1.0.5\ntickets:\n"
                       "  - {id: K-301, title: 一, source: 要望1, mock: なし, touches: [src/a.py], writer: W1}\n"
                       "  - {id: K-302, title: 二, source: 要望2, mock: なし, touches: [src/b.py], writer: W1}\n")
        self.assertIn("固めた後のチケット", self.flow("blueprint", bp2, ok=False).stderr)

    def test_c5_blueprint_finds_overlap_cycle_and_writer_load(self):
        bp = self.rep("bp.yaml", "stage: S\ntickets:\n"
                      "  - {id: K-1, title: a, source: s, mock: なし, touches: [src/x.py], writer: W1}\n"
                      "  - {id: K-2, title: b, source: s, mock: なし, touches: [src/x.py], writer: W1}\n"
                      "  - {id: K-3, title: c, source: s, mock: なし, touches: [src/y.py], depends_on: [K-4], writer: W1}\n"
                      "  - {id: K-4, title: d, source: s, mock: なし, touches: [src/y.py], depends_on: [K-3], writer: W2}\n"
                      "  - {id: K-5, title: e, source: s, touches: [src/z.py], writer: W2}\n")
        err = self.flow("blueprint", bp, ok=False).stderr
        self.assertIn("K-1 と K-2 は依存で結ばれずに同じファイルを触る", err)
        self.assertIn("依存の輪", err)
        self.assertIn("書き手 W1 の受け持ちが 3 本", err)
        self.assertIn("mock", err)
        self.assertNotIn("K-3 と K-4 は", err)                                # 依存で結ばれた重なりは止めない
        good = self.rep("ok.yaml", "stage: S\ntickets:\n"
                        "  - {id: K-1, title: a, source: s, mock: なし, touches: [src/x.py], writer: W1}\n"
                        "  - {id: K-2, title: b, source: s, mock: なし, touches: [src/x.py], depends_on: [K-1], writer: W1}\n")
        self.assertIn("重なりと依存の輪なし", self.flow("blueprint", good).stdout)
        self.assertNotIn("frozen", json.dumps(self.state()))                  # 固めていない段は記録しない


def load_tests(loader, _tests, _pattern):   # 土台の E2E の試験は流し直さない（この形の試験だけ）
    return unittest.TestSuite(CutStage(n) for n in loader.getTestCaseNames(CutStage) if n.startswith("test_c"))


if __name__ == "__main__":
    unittest.main()
