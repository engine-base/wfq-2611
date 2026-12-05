#!/usr/bin/env python3
"""段の CI の回（2026-12-04 代表）。土台は test_queue.py（本物の git・作り物の gh）。

4s3c 範囲の回の設定が無ければ黙って全部だけに倒さず止める（decided.py・答えの番号つきの外しだけ通す）
4s3d 範囲の回でも画面の行が記録に無ければ欠けた回・lane と report に範囲か全部か・画面の行の pass の数
4s3e 赤の回は落ちた組ごとの直しの割り当てを作り、PM への呼び出しに組の数と紙の道（R-227）
4s3f 段の枝に入れる前の写しの検査が赤なら CI を待たずに葉を戻す（R-230）
4s3g 範囲の回は葉がそろうのを待たない（R-234）
4s3h 段の枝に入れる直後の型の検査が赤なら CI を待たずに戻す（R-236）
4s3i 戻して直した葉は、その葉の赤だけを CI で流して緑なら入れる（R-238）

  python3 tests/test_stage_ci.py
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_e2e import S  # noqa: E402
from test_queue import Queue  # noqa: E402


class StageCI(Queue):
    def test_4s3c_no_range_setting_stops_instead_of_full_only(self):
        # 決めがあるのに設定が無いと黙って前の形（全部だけ）に倒れない：止めて PM を呼ぶ。持たないなら答えの番号つきの外し（decided.py・2026-12-04）
        import re as re_  # noqa: PLC0415
        sys.path.insert(0, str(S))
        import decided  # noqa: PLC0415
        from common import Ctx  # noqa: PLC0415
        cfg = (self.repo / "ticket-flow.yaml").read_text()
        self.write(self.repo, {"ticket-flow.yaml": re_.sub(r"^  R-004: .*\n", "", cfg, flags=re_.M)})
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qam", "chore: 範囲の回の外しを消す"], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)
        self.local(self.STAGED)
        self.cut_branch("S", ["K-119"])
        self.to_merge_stage("K-119")
        self.set_cut("K-119", "S")
        n0 = len(self.dispatches())
        out = self.mergeq(ok=False)
        self.assertEqual(self.dispatches()[n0:], [])                                        # 全部の回を黙って出さない
        self.assertIn("ci.stage_range_scope が無い", out.stdout + out.stderr)
        calls = (self.repo / ".ticket-flow" / "pm-call.jsonl").read_text()
        self.assertIn("ci.stage_range_scope", calls)                                       # PM を呼ぶ
        c = Ctx(self.repo)
        self.assertTrue(any("ci.stage_range_scope" in x for x in decided.problems(c)))      # setup.py check も同じ表で赤
        self.local(self.STAGED.replace("ci: {parallel: 3}", "ci: {parallel: 3, stage_range_scope: full}"))
        self.assertTrue(any("ci.stage_range_scope" in x for x in decided.problems(Ctx(self.repo))))   # 「全部」と書くのは持たないのと同じ
        self.local(self.STAGED + "rules_off: {R-004: answer=fedcba987654 範囲の回を持たない}\n")
        self.assertTrue(any("答えの番号" in x for x in decided.problems(Ctx(self.repo))))  # 答えの記録に無い番号は外しにならない
        (self.repo / ".ticket-flow" / "answers.jsonl").write_text('{"id": "fedcba987654", "answer": "範囲の回を持たない"}\n')
        self.assertFalse([x for x in decided.problems(Ctx(self.repo)) if "R-004" in x])
        self.mergeq()
        self.assertEqual([d["scope"] for d in self.dispatches()[n0:]], ["full"])            # 答えつきで外したときだけ全部だけ

    def test_4s3d_range_round_must_carry_screen_rows_and_says_which_round(self):
        # 範囲の回でも、段の葉に画面の行があれば記録に入ったかを機械が見る：1 つも無ければ欠けた回として止め PM を呼ぶ（葉は戻さない）。
        # 緑なら画面の行の pass の数を lane・report に、PM への呼び出しには範囲か全部か・画面の組を流したかを書く（2026-12-04 代表）
        self.local(self.STAGED.replace("ci: {parallel: 3}", "ci: {parallel: 3, stage_range_scope: stage}"))
        self.cut_branch("S", ["K-131", "K-132"])
        self.to_merge_stage("K-131", rows=["K131-UI-001", "K131-API-001"])
        self.to_merge_stage("K-132")
        for t in ("K-131", "K-132"):
            self.set_cut(t, "S")
        (self.fake_state / "missing_rows").write_text("K131-UI-001\n")                  # 画面の組が流れなかった回
        n0 = len(self.dispatches())
        self.mergeq(ok=False)
        self.assertEqual({d["scope"] for d in self.dispatches()[n0:]}, {"stage"})          # 欠けた範囲の回で全部に進まない
        self.assertFalse(list((self.repo / ".ticket-flow" / "ci").glob("stage-*.json")))   # 欠けた回は記録しない
        st = self.state()["tickets"]
        self.assertEqual([st[t]["stage"] for t in ("K-131", "K-132")], ["merge", "merge"])   # 葉は戻さない
        calls = (self.repo / ".ticket-flow" / "pm-call.jsonl").read_text()
        self.assertIn("画面の行 1 本が記録に 1 つも無い", calls)
        self.assertIn("範囲の回（stage）", calls)                                          # どの回かを言い違えない
        self.assertIn("直しの割り当て", calls)                                              # 欠けた回でも直しは止めない（R-227）
        (self.fake_state / "missing_rows").unlink()
        n1 = len(self.dispatches())
        self.mergeq()
        self.assertEqual([d["scope"] for d in self.dispatches()[n1:]], ["stage", "full"])
        import stageq  # noqa: PLC0415
        self.assertIn("数えられない", stageq.round_line("stage", True))                    # 前のスキルの記録（web: true）でも落ちない（v1.0.5）
        lane = self.flow("lane").stdout + self.flow("report").stdout
        self.assertIn("範囲の回（stage）・画面の組：流した（画面の行 1/1 本 pass）", lane)
        self.assertIn("全部の回（full）・画面の組：流した（画面の行 1/1 本 pass）", lane)

    def test_4s3e_red_round_writes_fix_assignment_per_failed_job(self):
        # 段の CI が赤なら照らしの担当を待たず、落ちた組ごとの直しの割り当てを作り、PM への呼び出しに組の数と紙の道を書く（R-227・2026-12-04 代表）
        self.local(self.STAGED.replace("ci: {parallel: 3}", "ci: {parallel: 3, stage_range_scope: stage, fix_groups: {web: '^web'}}"))
        self.cut_branch("S", ["K-141"])
        self.to_merge_stage("K-141")
        self.set_cut("K-141", "S")
        (self.fake_state / "fail_rows").write_text("K141-API-001\n")
        (self.fake_state / "jobs.json").write_text(json.dumps([
            {"name": "typecheck", "conclusion": "failure", "databaseId": 11, "steps": [{"name": "tsc", "conclusion": "failure"}]},
            {"name": "web (1/2)", "conclusion": "failure", "databaseId": 12, "steps": [{"name": "playwright", "conclusion": "failure"}]},
            {"name": "web (2/2)", "conclusion": "failure", "databaseId": 13, "steps": [{"name": "playwright", "conclusion": "failure"}]},
            {"name": "lint", "conclusion": "success", "databaseId": 14, "steps": []},
            {"name": "e2e", "conclusion": "skipped", "databaseId": 15, "steps": []}]))
        self.mergeq(ok=False)
        call = [json.loads(l) for l in (self.repo / ".ticket-flow" / "pm-call.jsonl").read_text().splitlines() if '"stage:' in l][-1]["text"]
        self.assertIn("組 2 個", call)                                                     # typecheck と web（設定でまとめた 2 つ）
        paper = self.repo / call.split("直しの割り当て ", 1)[1].split("：", 1)[0]
        text = paper.read_text()
        self.assertIn("## 組 1：typecheck", text)
        self.assertIn("## 組 2：web", text)
        self.assertIn("web (2/2) › playwright", text)
        self.assertIn("K-141：K141-API-001", text)                                        # 機械が戻した葉の行の赤
        self.assertIn("## 飛ばされた組", text)                                             # 前の組の赤で流れていない組を隠さない
        self.assertIn("飛ばされた組（前の組の赤で流れていない", call)
        logs = sorted(p.name for p in paper.parent.glob("*.log"))
        self.assertEqual(len(logs), 3)                                                      # 落ちた組ごとのログを紙の隣に
        self.assertIn("error TS2322", (paper.parent / logs[0]).read_text())
        self.assertEqual(self.state()["tickets"]["K-141"]["stage"], "build")               # 行の赤の葉は今までどおり戻す


    def test_4s3f_copy_check_sends_leaf_back_before_ci(self):
        # 段の枝に入れる前の速い写しの検査（stage.copy_cmd）が赤なら、CI を待たずにその葉を作る段に戻す（R-230）
        self.local(self.STAGED.replace("ci: {parallel: 3}", "ci: {parallel: 3, stage_range_scope: stage}")
                   + "stage: {staging: none, pm_stage: PM, copy_cmd: '! echo {files} | grep -q dup'}\n")
        self.cut_branch("S", ["K-151", "K-152"])
        self.to_merge_stage("K-151", src="src/k151.py")
        self.to_merge_stage("K-152", src="src/dup_k152.py")
        for t in ("K-151", "K-152"):
            self.set_cut(t, "S")
        n0 = len(self.dispatches())
        self.mergeq(ok=False)
        st = self.state()["tickets"]
        self.assertEqual(st["K-152"]["stage"], "build")
        self.assertIn("写しの検査（stage.copy_cmd）が赤", st["K-152"]["history"][-1]["note"])
        self.assertTrue(st["K-151"].get("staged"))
        self.assertNotIn("full", [d["scope"] for d in self.dispatches()[n0:]])            # 写しの葉は CI を待たずに戻した（全部の回は出していない）

    def test_4s3h_entry_type_check_sends_leaf_back_before_ci(self):
        # 段の枝に入れる直後の型の検査（stage.entry_check）が赤なら CI を待たずに戻す（R-236）
        self.local(self.STAGED.replace("ci: {parallel: 3}", "ci: {parallel: 3, stage_range_scope: stage}")
                   + "stage: {staging: none, pm_stage: PM, entry_check: '! git show {sha}:src/k_172.py | grep -q TYPE_ERROR'}\n")
        self.cut_branch("S", ["K-171", "K-172"])
        self.to_merge_stage("K-171")
        self.to_merge_stage("K-172", text="V = TYPE_ERROR\n")
        for t in ("K-171", "K-172"):
            self.set_cut(t, "S")
        n0 = len(self.dispatches())
        self.mergeq(ok=False)
        st = self.state()["tickets"]
        self.assertEqual(st["K-172"]["stage"], "build")
        self.assertIn("型の検査（stage.entry_check）が赤", st["K-172"]["history"][-1]["note"])
        self.assertEqual({d["scope"] for d in self.dispatches()[n0:]} - {"stage"}, set())   # 全部の回は出していない

    def test_4s3i_fixed_leaf_runs_only_its_red_on_ci_before_entering(self):
        # 段の CI の赤で戻して直した葉は、段の枝に入れる前にその葉の赤だった行だけを CI で流し、緑の葉だけを入れる（R-238・answer=6cf15873c20b）
        self.local(self.STAGED.replace("ci: {parallel: 3}", "ci: {parallel: 3, stage_range_scope: stage}"))
        self.cut_branch("S", ["K-181", "K-182"])
        wt = self.to_merge_stage("K-181")
        self.set_cut("K-181", "S")
        (self.fake_state / "fail_rows").write_text("K181-API-001\n")
        self.mergeq(ok=False)                                                             # K-182 を待たない範囲の回で K-181 が赤
        st = self.state()["tickets"]["K-181"]
        self.assertEqual((st["stage"], st["ci_red"]["rows"]), ("build", ["K181-API-001"]))
        staged = st["staged"]["sha"]
        self.to_merge_stage("K-182")
        self.set_cut("K-182", "S")
        n0 = len(self.dispatches())
        self.mergeq()
        self.assertEqual(self.dispatches()[n0:], [])                                     # 赤の直しが段に入るまで、範囲の回を出さない

        def land(v: str, q: str):
            self.write(wt, {"src/k_181.py": f"V = {v}\n"})
            self.git(wt, "add", "-A")
            self.git(wt, "commit", "-qm", "K-181 fix: 直す")
            self.done_build("K-181", wt)
            self.flow("advance", "K-181", "merge", "--report", self.report(wt / ".ticket-flow-out" / q), cwd=wt)
        land("3", "Q2.md")                                                                # 直したつもり（まだ赤）
        n1 = len(self.dispatches())
        self.mergeq(ok=False)
        self.assertEqual([d["scope"] for d in self.dispatches()[n1:]], ["stage"])        # その葉の赤だけを CI で
        st = self.state()["tickets"]["K-181"]
        self.assertEqual((st["stage"], st["staged"]["sha"]), ("build", staged))          # 段の枝に入れずに戻した
        self.assertIn("前の回の赤が CI で赤", st["history"][-1]["note"])
        (self.fake_state / "fail_rows").unlink()
        land("4", "Q3.md")
        n2 = len(self.dispatches())
        self.mergeq()
        self.assertEqual([d["scope"] for d in self.dispatches()[n2:]], ["stage", "stage", "full"])  # 赤だけの CI が緑 → 入れる → K-182 の範囲 → 全部 1 回
        self.assertNotIn("ci_red", self.state()["tickets"]["K-181"])

    def test_4s3g_range_round_does_not_wait_for_all_leaves(self):
        # 範囲の回は段の葉がそろうのを待たない：入った葉の分を先に流して確定し、後から入った葉の分だけを次の範囲の回で、全部はそろってから 1 回（R-234）
        self.local(self.STAGED.replace("ci: {parallel: 3}", "ci: {parallel: 3, stage_range_scope: stage}"))
        self.cut_branch("S", ["K-161", "K-162"])
        self.to_merge_stage("K-161")
        self.set_cut("K-161", "S")
        n0 = len(self.dispatches())
        self.mergeq()
        self.assertEqual([d["scope"] for d in self.dispatches()[n0:]], ["stage"])        # K-162 を待たずに範囲の回
        self.assertIn("K-161", self.state()["range_proven"]["c/S"])
        self.to_merge_stage("K-162")
        self.set_cut("K-162", "S")
        n1 = len(self.dispatches())
        self.mergeq()
        self.assertEqual([d["scope"] for d in self.dispatches()[n1:]], ["stage", "full"])  # 後から入った葉の範囲 → そろったので全部 1 回
        self.assertEqual(sorted(self.state()["range_proven"]["c/S"]), ["K-161", "K-162"])
        self.assertEqual([self.state()["tickets"][t]["stage"] for t in ("K-161", "K-162")], ["done", "done"])


def load_tests(loader, _tests, _pattern):   # 土台の試験は流し直さない（この形の試験だけ）
    return unittest.TestSuite(StageCI(n) for n in loader.getTestCaseNames(StageCI) if n.startswith(("test_4s3c", "test_4s3d", "test_4s3e", "test_4s3f", "test_4s3g", "test_4s3h", "test_4s3i")))


if __name__ == "__main__":
    unittest.main()
