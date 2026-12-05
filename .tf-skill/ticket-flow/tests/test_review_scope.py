#!/usr/bin/env python3
"""2026-11-18 の直し（決める人「レビューの直しはそのチケットで」「失敗の後の後片付けの失敗まで、行き過ぎない形で」「切りすぎない」）の通しの試験。
土台は test_e2e.py の E2E（本物の git・作り物の gh）。

1 レビューの指摘はそのチケットの中で直す（直す所の欄・別にするのは理由 a〜c だけ・直さずに取り込めない）
2 切る段：「## 外に影響する手順」の手順ごとの失敗の行と、[残る] の手順の後片付けの失敗の行（1 段まで）
3 flow.py plan：決まって掛かる時間より小さい葉が依存で結ばれ同じファイルを触れば「まとめる候補」

  python3 tests/test_review_scope.py
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_e2e import E2E, ticket  # noqa: E402
from test_returns import Returns, test_file, tk  # noqa: E402


class ReviewScope(Returns):
    def q_report(self, name: str, body: str, wt: pathlib.Path) -> str:
        """Q の型の差し戻し：読んだ版（対象）と「## 指摘」の節"""
        p = self.tmp / name
        p.write_text(f"判定: 差し戻し\n対象: - 先頭 {self.git(wt, 'rev-parse', 'HEAD')}\n\n## 指摘\n" + body, encoding="utf-8")
        return str(p)

    def to_verify(self, tid: str) -> pathlib.Path:
        wt = self.new_ticket(tid)
        self.to_build(tid, wt)
        self.implement(wt, tid)
        self.done_build(tid, wt)
        return wt

    # ── 1 レビューの指摘は、そのチケットの中で直す ──
    def test_rs1_review_findings_are_fixed_in_the_same_ticket(self):
        wt = self.to_verify("K-61")
        # 直す所の欄が無い指摘・理由の無い「別のチケット」は記録しない
        out = self.flow("advance", "K-61", "merge", "--report", self.q_report("Q0.md", "- src/app.py:1 守りの穴\n", wt), cwd=wt, ok=False)
        self.assertIn("直す所", out.stderr)
        out = self.flow("advance", "K-61", "merge", "--report",
                        self.q_report("Q1.md", "- src/app.py:1 守りの穴 — 直す所: 別のチケット\n", wt), cwd=wt, ok=False)
        self.assertIn("理由が無い", out.stderr)
        self.assertNotIn("Q", self.state()["tickets"]["K-61"])
        # このチケットで直す指摘がある：直さずに取り込みへは進めない（PM の「先に入れて後で別チケット」を止める）
        rep = self.q_report("Q2.md", "- src/app.py:1 守りの穴 1 — 直す所: このチケット\n"
                                     "- src/app.py:2 守りの穴 2 — 直す所: このチケット\n"
                                     "- api/other.py:9 別の流れの口の名前 — 直す所: 別のチケット（a: 別の流れ J-3 の口）\n", wt)
        out = self.flow("advance", "K-61", "merge", "--report", rep, cwd=wt, ok=False)
        self.assertIn("このチケットで直す 2 件", out.stderr)
        self.assertIn("先に入れて後で別のチケットにはしない", out.stderr)
        q = self.state()["tickets"]["K-61"]["Q"]
        self.assertEqual((q["here"], [e["why"] for e in q["split"]]), (2, ["a"]))
        shown = self.flow("show", "K-61").stdout
        self.assertIn("このチケットで直す 2 件・別のチケットに切る 1 件", shown)
        self.assertIn("別の流れ J-3 の口", shown)
        # 状態を手で merge にしても、取り込みの台本が止める（二重の守り）
        st = self.state()
        st["tickets"]["K-61"]["stage"] = "merge"
        (self.repo / ".ticket-flow" / "state.json").write_text(json.dumps(st, ensure_ascii=False))
        out = self.sh([sys.executable, str(pathlib.Path(__file__).resolve().parent.parent / "scripts" / "merge.py"), "--queue"], ok=False)
        self.assertIn("このチケットで直す", out.stdout + out.stderr)
        st["tickets"]["K-61"]["stage"] = "verify"
        (self.repo / ".ticket-flow" / "state.json").write_text(json.dumps(st, ensure_ascii=False))
        # 作る段で直す → verify → merge（同じ Q が直した差分を読む）
        self.flow("advance", "K-61", "build", "--note", "レビューの指摘 2 件を直す", cwd=wt)
        self.write(wt, {"src/app.py": "VALUE = 3\n"})                          # 直しだけをコミット（手元の検査の出力は入れない）
        self.git(wt, "commit", "-qm", "K-61 fix: レビューの指摘を直す", "src/app.py")
        self.done_build("K-61", wt)
        self.flow("advance", "K-61", "merge", cwd=wt, ok=False)                 # 差し戻しのままでは進まない
        rep = self.q_report("Q2.md", "- 別の流れ J-3 の口 — 直す所: 別のチケット（a: 別の流れ J-3 の口）\n", wt)   # 同じ Q が直した差分を読む
        out = self.flow("advance", "K-61", "merge", "--report", rep, cwd=wt)
        self.assertIn("別のチケットに切る指摘 1 件", out.stdout)
        self.merge("K-61")
        self.assertEqual(self.state()["tickets"]["K-61"]["stage"], "done")
        self.assertIn("K-61（a：別の流れ J-3 の口）", self.flow("report").stdout)
        # 指摘が全部「別のチケット」（理由つき）なら、このチケットは直さずに入れてよい
        wt2 = self.to_verify("K-62")
        rep = self.q_report("Q3.md", "- lib/old.py:5 前からの漏れ — 直す所: 別のチケット（c: 前からある別の場所の問題）\n"
                                     "- src/app.py 全体の作り直し — 直す所: 別のチケット（b: 直しが葉の上限 30 行を超える）\n", wt2)
        self.flow("advance", "K-62", "merge", "--report", rep, cwd=wt2)
        self.merge("K-62")

    def test_rs4_new_report_is_recorded_again(self):
        wt = self.to_verify("K-65")                                        # 差し戻しを記録した後に、レビューを合格で出し直した
        self.flow("advance", "K-65", "merge", "--report", self.q_report("Q4.md", "- src/app.py:1 穴 — 直す所: このチケット\n", wt),
                  cwd=wt, ok=False)
        self.flow("advance", "K-65", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q5.md"), cwd=wt)
        self.assertEqual(self.state()["tickets"]["K-65"]["Q"]["verdict"], "合格")

    # ── 2 失敗の道の行（切る段・1 段まで） ──
    def test_rs2_failure_rows_per_step_and_one_level_of_cleanup(self):
        rows = ["K63-API-001", "K63-API-002", "K63-API-003"]
        steps = ("\n## 外に影響する手順\n- S1: DB に書く（users に 1 行）[残る]\n- S2: 外の口を呼ぶ\n- S3: 後片付け（S1 の行を消す）[残る]\n")
        table = {"K63-API-001": "S1 の書き込みが失敗したら 500 を返す", "K63-API-002": "動く", "K63-API-003": "動く"}

        def md(t: dict) -> str:
            base = tk("K-63", rows, ["tests/test_k_63.py"], ["src/app.py"], body=steps)
            for r, v in t.items():
                base = base.replace(f"| {r} | 動く |", f"| {r} | {v} |")
            return base
        self.cut("T63", {"tickets/K-63.md": md(table), "tests/test_k_63.py": test_file(rows)})
        self.flow("queue", "add", "K-63")
        out = self.cut_review("K-63", "T63", ok=False)
        self.assertIn("手順「S2 外の口を呼ぶ」の失敗の行が無い", out.stderr)
        self.assertIn("[残る] の手順「S1 DB に書く」の後片付けが失敗したときの行が無い", out.stderr)
        self.assertNotIn("S3 後片付け」の後片付け", out.stderr)            # 後片付けの後片付けは求めない（行き過ぎない）
        self.assertIn("手順「S3 後片付け」の失敗の行が無い", out.stderr)
        half = {**table, "K63-API-002": "S2 の外の口が時間切れなら 502 を返し、S1 の行を消す"}
        self.cut("T63", {"tickets/K-63.md": md(half)})
        out = self.cut_review("K-63", "T63", ok=False)                       # S1 の行を消す（後片付け）は在るが、その失敗の行が無い
        self.assertIn("[残る] の手順「S1 DB に書く」の後片付けが失敗したときの行が無い", out.stderr)
        self.assertNotIn("S2 外の口を呼ぶ", out.stderr)
        self.cut("T63", {"tickets/K-63.md": md({**half, "K63-API-003": "S1 の行を消す後片付け（S3）が失敗したら記録に残し、次の起動で消す"})})
        self.cut_review("K-63", "T63")                                       # S3 の行は S1 の後片付けの失敗も兼ねる
        self.assertEqual(self.state()["cut_reviews"]["K-63"]["checks"]["steps"], {"ok": True, "steps": 3, "stays": 2})
        self.start_cut("K-63", "T63")
        # 節が無いチケット：既定では見ない・require_steps なら止める（「- なし — 訳」で通る）
        rows2 = ["K64-API-001"]
        self.cut("T64", {"tickets/K-64.md": tk("K-64", rows2, ["tests/test_k_64.py"], ["src/k64.py"]), "tests/test_k_64.py": test_file(rows2)})
        self.flow("queue", "add", "K-64")
        self.cut_review("K-64", "T64")
        self.set_config("cut:\n  require_steps: true\n")
        out = self.start_cut("K-64", "T64", ok=False)
        self.assertIn("外に影響する手順", out.stderr)
        self.cut("T64", {"tickets/K-64.md": tk("K-64", rows2, ["tests/test_k_64.py"], ["src/k64.py"],
                                               body="\n## 外に影響する手順\n- なし — 値を足すだけで外に書かない\n")})
        self.cut_review("K-64", "T64")
        self.start_cut("K-64", "T64")

    # ── 3 葉を細かく切りすぎない（plan のまとめる候補） ──
    def test_rs3_plan_suggests_merging_tiny_dependent_leaves(self):
        def leaf(tid, deps, hours, changes, why=""):
            md = ticket(tid, [f"{tid.replace('-', '')}-API-001"], [], deps, changes=changes)
            return md.replace("---\n## テスト", f"estimate_hours: {hours}\n---\n## テスト", 1) + (f"\n## 依存の理由\n{why}\n" if why else "")
        self.cut("PL", {"tickets/K-70.md": leaf("K-70", [], 0.2, ["src/form.py"]),
                        "tickets/K-71.md": leaf("K-71", ["K-70"], 0.25, ["src/form.py", "src/x.py"], "- K-70: 要る — 同じファイル src/form.py"),
                        "tickets/K-72.md": leaf("K-72", ["K-71"], 2, ["src/form.py"], "- K-71: 要る — 同じファイル src/form.py"),
                        "tickets/K-73.md": leaf("K-73", [], 0.1, ["src/a.py"]),
                        "tickets/K-74.md": leaf("K-74", ["K-73"], 0.1, ["src/b.py"], "- K-73: 要る — 製品の決まり")})
        out = self.flow("plan", "--ref", "c/PL", "--wip", "3", "--ci-min", "12", "--merge-min", "1")
        self.assertEqual(out.returncode, 0)                                  # 知らせるだけで止めない
        self.assertIn("まとめる候補：K-70 と K-71", out.stdout)
        self.assertIn("1 本ごとに決まって掛かる 16 分より小さく", out.stdout)   # レビュー 15＋取り込み 1（葉ごとの CI は無い）
        self.assertIn("src/form.py", out.stdout)
        # 作る時間は書き手の見込みでなく実測（全部の葉で同じ）から出す：見込みの大小では候補を分けない（2026-12-05 代表・R-106）
        self.assertNotIn("K-73 と K-74", out.stdout)                          # 触るファイルが重ならない
        self.set_config("plan: {review_min: 0}\n")                           # 決まって掛かる時間が 1 分なら K-70（12 分）も小さくない
        out = self.flow("plan", "--ref", "c/PL", "--wip", "3", "--ci-min", "12", "--merge-min", "1")
        self.assertNotIn("まとめる候補", out.stdout)


class ReviewReport(unittest.TestCase):
    """Q の報告の読み方：指摘は「## 指摘」の節だけ・直したかはレビューが読んだ版の後のコミットで見る"""

    def setUp(self):
        import os, tempfile  # noqa: E401
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
        self.d = pathlib.Path(tempfile.mkdtemp())
        self.env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@x", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@x"}
        subprocess.run(["git", "init", "-q", str(self.d)], check=True)
        self.a = self.commit("1", "K-1 feat: a")

    def commit(self, v: str, msg: str) -> str:
        (self.d / "a").write_text(v)
        subprocess.run(["git", "-C", str(self.d), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(self.d), "commit", "-qm", msg], check=True, env=self.env)
        return subprocess.run(["git", "-C", str(self.d), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()

    def rep(self, body: str, sha: str | None = None) -> pathlib.Path:
        p = self.d / "Q.md"
        p.write_text(f"判定: 差し戻し\n対象: K-1 先頭 {sha or self.a}\n\n" + body, encoding="utf-8")
        return p

    def test_only_the_findings_section_is_read(self):
        import flow  # noqa: PLC0415
        r = flow.review_findings(self.rep("## 指摘\n- 記録が無い — 直す所: このチケット\n\n## 見た所（指摘にしなかった物）\n"
                                          "- 期待を弱めていない\n\n## 問題が無かった所\n- セキュリティ：変更なし\n"))
        self.assertEqual((len(r["here"]), r["bad"]), (1, []))
        self.assertIn("「## 指摘」の節に指摘の行（「- 」）が無い", flow.review_findings(self.rep("- 記録が無い — 直す所: このチケット\n"))["bad"])

    def test_fixed_means_a_commit_after_the_reviewed_version(self):
        import flow  # noqa: PLC0415
        x = {"worktree": str(self.d), "history": []}
        flow.record_q(x, self.rep("## 指摘\n- 直す — 直す所: このチケット\n"))
        self.assertIn("このチケットで直す 1 件", flow.review_open(x))   # 差し戻しのまま
        b = self.commit("2", "K-1 fix: 直す")
        self.assertIn("このチケットで直す 1 件", flow.review_open(x))   # 直してコミットしても、Q が判定し直すまで入れない
        ok = self.d / "Q3.md"
        ok.write_text(f"判定: 合格\n対象: K-1 先頭 {self.a}\n", encoding="utf-8")
        flow.record_q(x, ok)
        self.assertIn("コミットが 1 本ある", flow.review_open(x))      # 古い版の合格
        ok.write_text(f"判定: 合格\n対象: K-1 先頭 {b}\n", encoding="utf-8")
        flow.record_q(x, ok)
        self.assertIsNone(flow.review_open(x))                        # 今の先頭で合格
        bare = self.d / "Q2.md"
        bare.write_text("判定: 合格\n", encoding="utf-8")
        with self.assertRaises(flow.FlowError):
            flow.record_q(x, bare)                         # 読んだ版（対象）の行が無い報告は記録しない（合格も）


def load_tests(loader, tests, pattern):
    names = [f"{ReviewScope.__name__}.{n}" for n in dir(ReviewScope) if n.startswith("test_rs")]
    names += [f"{ReviewReport.__name__}.{n}" for n in dir(ReviewReport) if n.startswith("test_")]
    return loader.loadTestsFromNames(names, sys.modules[__name__])


if __name__ == "__main__":
    unittest.main(verbosity=2)
