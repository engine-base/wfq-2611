#!/usr/bin/env python3
"""2026-11-23 に PM の回し方で起きた穴の試験（1 つの穴に 1 つ以上・直しを外すと赤になる形）。土台は test_queue.py。

  python3 tests/test_holes.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import unittest

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from test_e2e import S, ticket  # noqa: E402
from test_queue import Queue  # noqa: E402

sys.path.insert(0, str(S))

class Holes(Queue):
    # ── 1 段の枝に入れるときは CI を流さない ──
    def test_h1c_stage_branch_takes_leaves_without_ci(self):
        """段の枝に入れるときに CI を流さない（段の葉がそろったら段の全部の CI 1 回がチケットごとに照らす）"""
        self.local(self.STAGED)
        self.shared_base()
        self.cut_branch("S", ["K-15", "K-16", "K-17"])
        for tid, line in (("K-15", 3), ("K-16", 9)):
            self.shared_leaf(tid, line)
            self.set_cut(tid, "S")
        self.mergeq()
        self.assertEqual(self.dispatches(), [])
        self.assertTrue(self.state()["tickets"]["K-16"].get("staged"))

    # ── 2 設定の容量は上限：GitHub の側の台待ちを数える ──
    def test_h2_setup_check_counts_waiting_runs(self):
        self.local("ci: {parallel: 3}\n")
        held = self.repo / ".ticket-flow" / "ci-slots" / "held"
        held.mkdir(parents=True, exist_ok=True)
        (held / "mine.json").write_text(json.dumps({"pid": os.getpid(), "weight": 1, "target": "ci", "waiting_since": time.time()}))
        out = self.sh([sys.executable, str(S / "setup.py"), "check", "--no-runner", "--root", str(self.repo)], ok=False).stdout
        self.assertIn("台待ちの回が 1", out)                              # 容量と実の同時数のずれを出す

    # ── 3 PM を呼ぶのは 1 か所：鍵は種類＋葉＋訳・続いたら 1 回・本線が進まないと 1 回 ──
    def test_h3_call_key_repeat_and_mainline_stall(self):
        self.local("ci: {call_repeat: 3, mainline_call_min: 0, watch_min: 0.005}\n")
        import pmcall  # noqa: PLC0415
        c = self._ctx()
        log = self.repo / ".ticket-flow" / "pm-call.jsonl"
        self.assertTrue(pmcall.raise_call(c, "queue", "K-1", "赤"))
        self.assertFalse(pmcall.raise_call(c, "queue", "K-1", "赤"))         # 同じ鍵・同じ訳：呼ばない
        self.assertTrue(pmcall.raise_call(c, "queue", "K-1", "赤"))           # 3 回目：続いたと 1 回呼ぶ
        self.assertIn("同じ止まりが 3 回続いた", log.read_text())
        self.assertFalse(pmcall.raise_call(c, "queue", "K-1", "赤"))
        self.assertTrue(pmcall.raise_call(c, "queue", "K-1", "ぶつかった"))   # 訳が変われば呼ぶ
        self.assertTrue(pmcall.raise_call(c, "queue", "K-2", "赤"))           # 葉が違えば呼ぶ
        r = subprocess.run([sys.executable, str(S / "flow.py"), "wait", "--timeout", "1"], cwd=self.repo, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        self.to_merge_stage("K-3")                                           # 作っている葉があるのに本線が進まない
        r = subprocess.run([sys.executable, str(S / "flow.py"), "wait", "--timeout", "2"], cwd=self.repo, env=self.env, capture_output=True, text=True)
        self.assertIn("本線が 0 分進んでいない", r.stdout)

    # ── 4 始めていない葉を lane に後ろの本数の多い順で ──
    def test_h4_roots_blocking_others_are_listed(self):
        cut = self.tmp / "cut-S"
        self.git(self.repo, "worktree", "add", "-q", "-b", "c/S", str(cut), "work")
        self.write(cut, {"tickets/K-41.md": ticket("K-41", ["K41-API-001"], [], []),
                         "tickets/K-42.md": ticket("K-42", ["K42-API-001"], [], ["K-41"]),
                         "tickets/K-43.md": ticket("K-43", ["K43-API-001"], [], ["K-42"])})
        self.git(cut, "add", "-A")
        subprocess.run(["git", "-C", str(cut), "commit", "-qm", "S cut: 切る"], env=self.env, check=True)
        self.flow("queue", "add", "K-41", "K-42", "K-43")
        out = self.flow("lane").stdout
        self.assertIn("始めていない葉", out)
        self.assertRegex(out, r"K-41\s+後ろ 2 本・切る段の精査の記録が無い")
        self.assertLess(out.index("K-41 "), out.index("K-42 "))             # 後ろの多い順
        import lane  # noqa: PLC0415
        self.assertEqual([r["id"] for r in lane.roots(self._ctx())], ["K-41", "K-42", "K-43"])   # 後ろが 0 本の葉も出す（始められる葉を隠さない）

    def test_h4b_watch_calls_pm_when_a_leaf_can_start(self):
        """依存の済んだ葉が列にあれば、見張りがすぐ PM を呼ぶ（PM が気づくまで置いておかない）"""
        cut = self.tmp / "cut-T"
        self.git(self.repo, "worktree", "add", "-q", "-b", "c/T", str(cut), "work")
        self.write(cut, {"tickets/K-44.md": ticket("K-44", ["K44-API-001"], [], [])})
        self.git(cut, "add", "-A")
        subprocess.run(["git", "-C", str(cut), "commit", "-qm", "T cut: 切る"], env=self.env, check=True)
        self.flow("queue", "add", "K-44")
        c = self._ctx()
        st = c.load(); st.setdefault("cut_reviews", {})["K-44"] = {"cut": "c/T"}
        c.state_path.write_text(json.dumps(st, ensure_ascii=False))
        import pmcall  # noqa: PLC0415
        pmcall.watch(c)
        log = (c.state_path.parent / "pm-call.jsonl").read_text(encoding="utf-8")
        self.assertIn("始められる葉がある", log)
        self.assertIn("K-44", log)

    def test_h4d_watch_calls_pm_when_a_leaf_is_built_for_review(self):
        """作る人は実装が済んだら止まる。実装済みになった葉は、見張りが PM を呼んでレビューの人を起こさせる（CI は待たない・2026-11-24 決める人）"""
        wt = self.new_ticket("K-46")
        self.to_build("K-46", wt)
        self.implement(wt, "K-46")
        self.done_build("K-46", wt)
        c = self._ctx()
        import pmcall  # noqa: PLC0415
        pmcall.watch(c)
        log = (c.state_path.parent / "pm-call.jsonl").read_text(encoding="utf-8")
        self.assertIn("レビューを始められる葉", log)
        self.assertIn("K-46", log)
        self.assertEqual(self.dispatches(), [])

    # ── 5 段ごとの切る段の数 ──
    def test_h5_lane_counts_cut_stage(self):
        self.local("cut: {plan_cmd: \"printf 'K-51\\nK-52\\nK-53\\n'\"}\n")
        self.cut_branch("S", ["K-51", "K-52"])
        out = self.flow("lane").stdout
        self.assertIn("★ 段 S：案 3・詳細 2・精査 0・始めた 0・済み 0", out)

    # ── 6 Q の関門：差し戻しや古い版の合格では入れない ──
    def test_h6_q_gate_blocks_old_or_returned_review(self):
        self.local("wip: 4\nci: {parallel: 3}\n")
        wt = self.new_ticket("K-61")
        self.to_build("K-61", wt)
        self.implement(wt, "K-61")
        self.done_build("K-61", wt)
        rep = self.report(wt / ".ticket-flow-out" / "Q.md")                  # この版で合格
        self.write(wt, {"src/app.py": "VALUE = 3\n"})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", "K-61 feat: 合格の後に足した")
        out = self.flow("advance", "K-61", "merge", "--report", rep, cwd=wt, ok=False)
        self.assertIn("Q が読んだ版", out.stdout + out.stderr)               # 古い版の合格では進まない
        self.to_merge_stage("K-62")
        p = self.repo / ".ticket-flow" / "state.json"
        st = json.loads(p.read_text())
        st["tickets"]["K-62"]["Q"].update(verdict="差し戻し", here=1)          # 差し戻しのまま取り込みの段にいる
        p.write_text(json.dumps(st, ensure_ascii=False))
        out = self.mergeq(ok=False)
        self.assertEqual(self.state()["tickets"]["K-62"]["stage"], "merge")
        self.assertIn("指摘", out.stdout)

    # ── 7 版の印つきの枝・席に捕まった回は取り消して出し直す ──
    def test_h7_stuck_pending_run_is_cancelled_and_redispatched(self):
        self.local("ci: {pending_cancel_min: 0}\nstage: {staging: none, pm_stage: PM}\n")
        (self.fake_state / "pending_once").write_text("1")
        self.to_merge_stage("K-71")
        self.mergeq()
        refs = [d["ref"] for d in self.dispatches()]
        self.assertEqual(len(refs), 2, refs)
        self.assertRegex(refs[0], r"^i/PM-[0-9a-f]{8}$")                   # 枝の名前に版の印
        self.assertEqual(refs[1], refs[0] + "-r1")                           # 出し直しは名前も変える
        self.assertEqual(len((self.fake_state / "cancelled.txt").read_text().split()), 1)
        self.assertEqual(self.state()["tickets"]["K-71"]["stage"], "done")

    # ── 9 作る段で試験を変えた・足した（changes: に足しても）なら止める ──
    def test_h9_test_added_in_build_is_stopped_before_verify(self):
        wt = self.new_ticket("K-91")
        self.to_build("K-91", wt)
        md = (wt / "tickets/K-91.md").read_text().replace("changes: [src/app.py]", "changes: [src/app.py, tests/test_extra.py]")
        self.write(wt, {"src/app.py": "VALUE = 9\n", "tests/test_extra.py": "def test_x():\n    assert True\n", "tickets/K-91.md": md})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", "K-91 feat: 作る（試験も足した）")
        sf = self.tmp / "self.md"
        sf.write_text("- 行: 行を全部読んで確かめた\n- 決定: 決定と違う所は無い\n- 検査: 該当なし（検査を足していない）\n")
        out = self.flow("advance", "K-91", "verify", "--self", str(sf), cwd=wt, ok=False)
        self.assertIn("tests/test_extra.py", out.stdout + out.stderr)
        self.assertIn("試験のファイルを変えた・足した", out.stdout + out.stderr)

    # ── 10 葉ごとの CI は出さない ──
    def test_h10_no_leaf_ci_before_or_after_self_report(self):
        """葉ごとの CI は出さない：作り手の報告の前も後も CI は流れず、作る人の型にも CI を待つ手順が無い"""
        self.local("wip: 4\nci: {parallel: 3}\n")
        wt = self.new_ticket("K-95")
        self.to_build("K-95", wt)
        self.implement(wt, "K-95")
        self.done_build("K-95", wt)
        self.assertEqual(self.dispatches(), [])
        self.assertEqual(self.state()["tickets"]["K-95"]["stage"], "verify")
        roles = (S.parent / "references" / "roles.md").read_text()
        self.assertNotIn("ci.py feed", roles)
        self.assertNotIn("ci.py ticket", roles)
        self.assertIn("CI を待たない", roles)

    # ── 11 段を本線に入れたら、staging が配る元の枝にも同じ版を上げる（2026-11-30：本線の上げ先と staging の元が違い、2 つの版が staging に出なかった） ──
    def test_h11_landing_pushes_staging_branch_too(self):
        out = self.sh([sys.executable, str(S / "setup.py"), "check", "--no-runner", "--root", str(self.repo)], ok=False).stdout
        self.assertIn("stage.staging_branch", out)                          # 名指しが無ければ赤（黙って本線の上げ先だけにしない）
        self.local("wip: 4\nci: {parallel: 3}\nstage: {staging_branch: deploy}\n")
        out = self.sh([sys.executable, str(S / "setup.py"), "check", "--no-runner", "--root", str(self.repo)], ok=False).stdout
        self.assertNotIn("stage.staging_branch", out)
        self.to_merge_stage("K-97")
        self.mergeq()
        head = self.git(self.repo, "rev-parse", "work")
        self.assertEqual(self.state()["tickets"]["K-97"]["stage"], "done")
        self.assertEqual(self.git(self.remote, "rev-parse", "main"), head)
        self.assertEqual(self.git(self.remote, "rev-parse", "deploy"), head)   # staging の元の枝にも同じ版
        self.local("wip: 4\nci: {parallel: 3}\nstage: {staging_branch: none}\n")   # staging を配らないプロジェクトは none
        out = self.sh([sys.executable, str(S / "setup.py"), "check", "--no-runner", "--root", str(self.repo)], ok=False).stdout
        self.assertNotIn("stage.staging_branch", out)


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(Holes(n) for n in sorted(vars(Holes)) if n.startswith("test_h"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
