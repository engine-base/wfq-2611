#!/usr/bin/env python3
"""取り込みと CI まわりの通しの試験。土台は test_e2e.py の E2E と同じ（本物の git・作り物の gh）。

1 取り込み（merge.py --queue）：段の枝に依存の順を見ずに入れ、段の葉がそろったら段の全部の CI 1 回 → チケットごとに照らす
2 台を VM で数える・列の回から出す  4 plan.py の全部の CI の時間を実測から  5 vm.py が Mac 全体でコアと記憶を数える

  python3 tests/test_queue.py
"""
from __future__ import annotations

import json
import os
import pathlib
import plistlib
import subprocess
import sys
import threading
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_e2e import E2E, S, ticket  # noqa: E402


class Queue(E2E):
    # ── 道具 ──
    def local(self, text: str) -> None:
        (self.repo / ".ticket-flow").mkdir(exist_ok=True)
        (self.repo / ".ticket-flow" / "local.yaml").write_text(text)

    def to_merge_stage(self, tid: str, rows=None, deps=None, value="1", src=None, text=None) -> pathlib.Path:
        """チケットごとに別のファイル（src/<番号>.py）を変え、実装済み → レビュー合格で取り込みの段（merge）まで進める（CI は流さない）"""
        rows = rows or [f"{tid.replace('-', '')}-API-001"]
        src = src or f"src/{tid.replace('-', '_').lower()}.py"
        self.flow("queue", "add", tid)
        wt = pathlib.Path(self.flow("start", tid).stdout.strip().splitlines()[-1].split("：", 1)[-1].strip())
        tpath = f"tests/test_{tid.replace('-', '_').lower()}.py"
        self.write(wt, {f"tickets/{tid}.md": ticket(tid, rows, [tpath], deps, changes=[src]),
                        tpath: "".join(f"def test_{r.replace('-', '_')}():\n    assert True  # {r}\n" for r in rows)})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", f"{tid} test: チケットと試験")
        self.to_build(tid, wt)
        self.write(wt, {src: text or f"V = {value}\n"})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", f"{tid} feat: 作る")
        self.done_build(tid, wt)
        self.flow("advance", tid, "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q.md"), cwd=wt)
        return wt

    def shared_base(self) -> None:
        """離れた行を葉ごとに変える共有のファイル（git は自分で合わせる・取り込みでは重なりとして数える）"""
        self.write(self.repo, {"src/shared.py": "".join(f"x{i} = 0\n" for i in range(30))})
        self.git(self.repo, "add", "-A")
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "K-0 chore: 共有のファイル"], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)
        self.git(self.repo, "push", "-q", "origin", "work:main")

    def shared_leaf(self, tid: str, line: int) -> pathlib.Path:
        text = "".join(f"x{i} = {tid!r}\n" if i == line else f"x{i} = 0\n" for i in range(30))
        return self.to_merge_stage(tid, src="src/shared.py", text=text)

    def state(self) -> dict:
        return json.loads((self.repo / ".ticket-flow" / "state.json").read_text())

    def mergeq(self, *a, ok=True):
        if self.auto_human:
            self.human_ok()
        return self.sh([sys.executable, str(S / "merge.py"), "--queue", *a], ok=ok)

    def test_48_ci_finds_queued_run_by_its_commit(self):
        (self.fake_state / "queued_once").write_text("1")                 # 台の空き待ち（queued）の回：run list --branch には出ない
        self.to_merge_stage("K-48")
        self.mergeq()                                                      # 版（--commit）で見つけ、終わるまで待って緑
        self.assertEqual(self.state()["tickets"]["K-48"]["stage"], "done")

    def test_50_lost_runner_job_is_redispatched_not_judged_red(self):
        (self.fake_state / "lost_once").write_text("1")                    # 台が途中で消えた組（落ちた段なし）：新しい回で出し直す
        self.to_merge_stage("K-50")
        self.mergeq()
        self.assertEqual(self.state()["tickets"]["K-50"]["stage"], "done")   # 赤にせず、出し直した回の結果（緑）で進む
        self.assertEqual(len(list(self.fake_state.glob("lost-*"))), 1)      # 消えた組を持つ回は 1 つだけ（2 つ目は別の回）
        self.assertFalse((self.fake_state / "rerun.txt").exists())          # 回の流し直し（rerun）はしない：GITHUB_RUN_ATTEMPT が変わる

    def test_51_merge_leaf_with_only_its_subject_on_mainline_still_enters_stage(self):
        # 段を統合の枝へ入れて本線から戻した（中身は消えた）コミットの件名だけが本線の履歴に残っている（2026-11-29 K-642）
        subprocess.run(["git", "-C", str(self.repo), "commit", "-q", "--allow-empty", "-m", "K-51 merge: 統合の枝に入れて戻した"],
                       env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)
        self.git(self.repo, "push", "-q", "origin", "work:main")
        self.to_merge_stage("K-51")
        sys.path.insert(0, str(S))
        import merge as merge_mod  # noqa: PLC0415
        from common import Ctx  # noqa: PLC0415
        c = Ctx(self.repo)
        self.assertFalse(merge_mod.in_mainline(c, c.load(), "K-51"))          # 状態にあるチケットは状態（merge）で決める
        self.assertTrue(merge_mod.in_mainline(c, {"tickets": {}}, "K-51"))    # 状態に無いチケットだけ件名で数える
        self.mergeq()
        self.assertEqual(self.state()["tickets"]["K-51"]["stage"], "done")    # 段の枝に入り、段の全部の CI を通って本線へ

    def test_52_ci_runs_in_another_repository(self):
        ci_remote = self.tmp / "ci.git"                                    # CI を回すためだけの別のリポジトリ
        self.run_ok(["git", "init", "-q", "--bare", "-b", "main", str(ci_remote)])
        self.git(self.repo, "remote", "add", "ci", str(ci_remote))
        self.git(self.repo, "push", "-q", "ci", "work:main")
        self.local("ci: {remote: ci, repo: test/ci}\n")
        self.to_merge_stage("K-52")
        self.mergeq()                                                       # 段の全部の CI は別のリポジトリに出て緑
        def heads(repo):   # CI の枝は版の印つき（i/<段>-<sha8>）：頭の部分で比べる
            return [h.rsplit("-", 1)[0] for h in self.run_ok(["git", "--git-dir", str(repo), "for-each-ref", "--format=%(refname:short)", "refs/heads"]).stdout.split()]
        self.assertIn("i/PM", heads(ci_remote))                             # CI の枝は別のリポジトリへ
        self.assertNotIn("i/PM", heads(self.remote))                      # 本線を上げる先には CI の枝を上げない
        self.assertEqual(self.state()["tickets"]["K-52"]["stage"], "done")
        tip = self.git(self.repo, "rev-parse", "work")
        for repo in (self.remote, ci_remote):                               # 本線は両方に上がる（別のリポジトリは workflow と範囲の元のため）
            self.assertEqual(self.run_ok(["git", "--git-dir", str(repo), "rev-parse", "main"]).stdout.strip(), tip)

    def test_49_one_queue_per_stage_at_a_time(self):
        """取り込みは段ごとに 1 つ（段の鍵）。ほかの取り込みが持つ段には触らない"""
        import fcntl  # noqa: PLC0415
        self.to_merge_stage("K-49")
        with open(self.repo / ".ticket-flow" / "state.queue.PM.lock", "a") as lk:   # 別の取り込みが段 PM を流している間
            fcntl.flock(lk, fcntl.LOCK_EX)
            out = self.mergeq()
            self.assertIn("段 c/PM は別の取り込み（merge.py --queue）が流している", out.stdout)
            self.assertEqual(self.state()["tickets"]["K-49"]["stage"], "merge")      # 何も動かさない
            out = self.mergeq("--stage", "PM", ok=False)                            # その段だけを流す回は止まった扱い
            self.assertIn("段 c/PM は別の取り込み", out.stdout)
        self.mergeq()                                                                # 空けば流れる
        self.assertEqual(self.state()["tickets"]["K-49"]["stage"], "done")

    def test_49b_a_long_stage_does_not_hold_other_stages(self):
        """段ごとに独立に回す（2026-11-27：段の確かめが長いと、ほかの段が全部待った）。段 A の全部の CI が終わらない間に、段 B は本線まで入る（CI の枠は 2 つの段の分：画面ありは 1 回 2 組）"""
        self.local(self.STAGED.replace("parallel: 3", "parallel: 4"))
        self.cut_branch("A", ["K-61"])
        self.cut_branch("B", ["K-62"])
        self.to_merge_stage("K-61")
        self.set_cut("K-61", "A")
        self.to_merge_stage("K-62")
        self.set_cut("K-62", "B")
        (self.fake_state / "slow_ref").write_text("i/A")                             # 段 A の CI の回だけ長く終わらない
        th = threading.Thread(target=lambda: self.mergeq(), daemon=True)
        th.start()
        self.addCleanup(lambda: (self.fake_state / "slow_ref").unlink(missing_ok=True))
        t0 = time.time()
        while time.time() - t0 < 60 and self.state()["tickets"]["K-62"]["stage"] != "done":
            time.sleep(0.5)
        st = self.state()["tickets"]
        self.assertEqual(st["K-62"]["stage"], "done")                                # 段 B は待たずに本線へ
        self.assertEqual(st["K-61"]["stage"], "merge")                               # 段 A はまだ CI を待っている
        (self.fake_state / "slow_ref").unlink()
        th.join(120)
        self.assertEqual(self.state()["tickets"]["K-61"]["stage"], "done")

    # ── 1 取り込みの列 ──
    def test_40_leaves_outside_cut_stages_go_through_pm_stage_together(self):
        """--cut なしで始めた葉で依存する葉がいない物は、PM の段（i/<pm_stage>）にまとめて入り、段の全部の CI 1 回 → 本線。葉の CI は出ない"""
        self.local("wip: 4\nci: {parallel: 3}\n")
        for tid in ("K-51", "K-52", "K-53"):
            self.to_merge_stage(tid)
        main0 = self.git(self.repo, "rev-parse", "work")
        self.assertIn("K-51 → K-52 → K-53", self.mergeq("--show").stdout)          # 来た順
        self.assertEqual(self.dispatches(), [])
        self.mergeq()
        st = self.state()
        self.assertEqual([st["tickets"][t]["stage"] for t in ("K-51", "K-52", "K-53")], ["done"] * 3)
        self.assertEqual([d["ref"].rsplit("-", 1)[0] for d in self.dispatches()], ["i/PM"])
        self.assertEqual({d["scope"] for d in self.dispatches()}, {"full"})
        head = self.git(self.repo, "rev-parse", "work")
        self.assertEqual(self.git(self.remote, "rev-parse", "main"), head)
        for f in ("src/k_51.py", "src/k_52.py", "src/k_53.py"):
            self.assertTrue((self.repo / f).is_file(), f)
        self.assertNotEqual(main0, head)
        self.assertEqual(st["closed"]["PM"]["staging"], "飛ばした（設定 stage.staging: none）")   # staging を飛ばしたことは記録に残る
        self.assertIn("staging 飛ばした", self.flow("report").stdout)

    def test_40d_appended_ledger_in_main_worktree_does_not_stop_fast_forward(self):
        """足されるだけの台帳（catch_up.union・例：決める人の答えの記録）が主の作業場所で足されていても、
        早送りの直前に本線の版へ戻して進め、足された行は後で戻す（2026-11-23 に 2 時間止まった）。
        ほかのファイルが変わっていれば今までどおり止める"""
        self.write(self.repo, {"answers.jsonl": "a1\n", "notes.txt": "n\n"})
        self.git(self.repo, "add", "-A")
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "K-0 docs: 台帳"], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)
        self.local("wip: 4\nci: {parallel: 3}\ncatch_up: {union: [answers.jsonl]}\n")
        self.to_merge_stage("K-54")
        (self.repo / "answers.jsonl").write_text("a1\na2\n")                        # フックが足した 1 行
        self.mergeq()
        self.assertEqual(self.state()["tickets"]["K-54"]["stage"], "done")
        self.assertEqual((self.repo / "answers.jsonl").read_text(), "a1\na2\n")     # 足された行は残る
        self.to_merge_stage("K-55")
        (self.repo / "notes.txt").write_text("手で触った\n")                         # 台帳でない変更
        out = self.mergeq(ok=False)
        self.assertIn("コミットしていない変更", out.stdout + out.stderr)
        self.assertEqual(self.state()["tickets"]["K-55"]["stage"], "merge")
        self.assertEqual((self.repo / "answers.jsonl").read_text(), "a1\na2\n")

    def test_42_stage_waits_for_dependency_in_another_stage_then_both_go_in(self):
        """依存先が別の段（ここでは葉 1 本の段）の葉なら、段を本線に入れるのは依存先が入った後。作る人もレビューの人も待たない"""
        self.local("wip: 4\nci: {parallel: 3}\n")
        self.to_merge_stage("K-71", deps=["K-72"])                                  # 依存がまだ作られていなくても作ってレビューまで済む
        self.to_merge_stage("K-72")
        self.mergeq()
        st = self.state()
        self.assertEqual(st["tickets"]["K-72"]["stage"], "done")
        self.assertEqual(st["tickets"]["K-71"]["stage"], "done")                    # 依存が入った後の回で入る
        self.run_ok(["git", "-C", str(self.repo), "merge-base", "--is-ancestor", st["tickets"]["K-72"]["merged_sha"], st["tickets"]["K-71"]["merged_sha"]])

    STAGED = "wip: 8\nci: {parallel: 3}\nstage: {staging: none, pm_stage: PM}\n"
    GATED = "wip: 8\nci: {parallel: 3}\nstage: {staging: 'test -f staging-ok', pm_stage: PM}\n"

    def cut_branch(self, name: str, tids: list[str], deps: dict | None = None) -> None:
        """切る段の枝 c/<段>：段の葉のチケットだけを置く（start --cut そのものは test_30 が見る）"""
        cut = self.tmp / f"cut-{name}"
        self.git(self.repo, "worktree", "add", "-q", "-b", f"c/{name}", str(cut), "work")
        self.write(cut, {f"tickets/{t}.md": ticket(t, [f"{t.replace('-', '')}-API-001"], [], (deps or {}).get(t, [])) for t in tids})
        self.git(cut, "add", "-A")
        subprocess.run(["git", "-C", str(cut), "commit", "-qm", f"{name} cut: 切る"], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)   # 作り物の切る段（持ち主の確かめは test_gate g9）

    def set_cut(self, tid: str, name: str | None) -> None:
        """葉を始めた切る段を状態に書く（start --cut が書く物と同じ欄）"""
        p = self.repo / ".ticket-flow" / "state.json"
        st = json.loads(p.read_text())
        if name:
            st["tickets"][tid]["cut"] = f"c/{name}"
        else:
            st["tickets"][tid].pop("cut", None)
        p.write_text(json.dumps(st, ensure_ascii=False))

    def full_records(self) -> list[dict]:
        recs = [json.loads(p.read_text()) for p in (self.repo / ".ticket-flow" / "ci").glob("full-*.json")]
        return sorted(recs, key=lambda r: r["at"])

    def fulls(self, n0: int) -> list[dict]:
        return [d for d in self.dispatches()[n0:] if d.get("scope") == "full"]

    def files_at(self, ref: str) -> list[str]:
        return self.git(self.repo, "ls-tree", "-r", "--name-only", ref).split()

    def test_4s1_leaves_wait_in_stage_branch_then_one_full_ci_moves_mainline(self):
        self.local(self.STAGED)
        self.cut_branch("S", ["K-101", "K-102"])
        self.to_merge_stage("K-101")
        self.set_cut("K-101", "S")
        main0, n0 = self.git(self.repo, "rev-parse", "work"), len(self.dispatches())
        self.mergeq()
        st = self.state()["tickets"]["K-101"]
        self.assertEqual((st["stage"], st["staged"]["branch"]), ("merge", "i/S"))         # 段の枝に入り、本線は動かない
        self.assertEqual(self.git(self.repo, "rev-parse", "work"), main0)
        self.assertIn("src/k_101.py", self.files_at("i/S"))
        self.assertEqual(len(self.dispatches()), n0)                                      # 段の枝に入れるときは CI を流し直さない
        self.to_merge_stage("K-102")
        self.set_cut("K-102", "S")
        n1 = len(self.dispatches())
        self.mergeq()
        st = self.state()["tickets"]
        self.assertEqual([st[t]["stage"] for t in ("K-101", "K-102")], ["done", "done"])
        q = self.dispatches()[n1:]
        self.assertEqual([d["scope"] for d in q], ["full"])                               # 段の全部が入ると、全部の CI 1 回だけ
        head = self.git(self.repo, "rev-parse", "work")
        self.assertEqual(head, q[0]["sha"])                                               # 本線はその木へ早送り
        self.assertEqual(self.git(self.remote, "rev-parse", "main"), head)
        for f in ("src/k_101.py", "src/k_102.py"):
            self.assertIn(f, self.files_at("work"))

    def test_4s7_old_tickets_already_in_mainline_are_not_stage_leaves(self):
        # 仕組みより前のチケット（状態に無く、本線に「番号 」で始まるコミットも無い）の md が本線にあり、切る段の枝にも写っている
        self.local(self.STAGED)
        self.write(self.repo, {"tickets/K-90.md": ticket("K-90", ["K90-API-001"], [], [])})
        self.git(self.repo, "add", "-A")
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "chore: 前からのチケット"], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)
        self.git(self.repo, "push", "-q", "origin", "work:main")
        self.cut_branch("S", ["K-121"])
        self.to_merge_stage("K-121")
        self.set_cut("K-121", "S")
        self.mergeq()
        st = self.state()["tickets"]
        self.assertEqual(st["K-121"]["stage"], "done")                                    # 前からの K-90 を待たずに段が本線へ
        self.assertNotIn("K-90", st)

    def test_4s8_leaves_started_from_another_cut_are_not_this_stages_leaves(self):
        # 切る段の枝 c/T を c/S から切った：c/T にも S の葉 K-141 の md が写っている。K-141 は S から始めた葉
        self.local(self.STAGED)
        self.cut_branch("S", ["K-141"])
        cut_t = self.tmp / "cut-T"
        self.git(self.repo, "worktree", "add", "-q", "-b", "c/T", str(cut_t), "c/S")
        self.write(cut_t, {"tickets/K-142.md": ticket("K-142", ["K142-API-001"], [], [])})
        self.git(cut_t, "add", "-A")
        subprocess.run(["git", "-C", str(cut_t), "commit", "-qm", "T cut: 切る"], env=self.env, check=True)
        cut_s = self.tmp / "cut-S"                                                        # T を切った後に S へ K-143 を足す（始めない：段 S は閉じない）
        self.write(cut_s, {"tickets/K-143.md": ticket("K-143", ["K143-API-001"], [], [])})
        self.git(cut_s, "add", "-A")
        subprocess.run(["git", "-C", str(cut_s), "commit", "-qm", "S cut: 足す"], env=self.env, check=True)
        self.to_merge_stage("K-141")
        self.set_cut("K-141", "S")
        self.to_merge_stage("K-142")
        self.set_cut("K-142", "T")
        self.mergeq()
        st = self.state()["tickets"]
        self.assertEqual(st["K-142"]["stage"], "done")                                    # S の葉 K-141 を待たずに段 T が本線へ
        self.assertEqual((st["K-141"]["stage"], st["K-141"]["staged"]["branch"]), ("merge", "i/S"))   # S は K-143 を待つ

    def test_4s3_all_reds_of_the_run_go_out_at_once_with_the_leaf_sent_back(self):
        # 葉の行の赤と同じ回の、行の外の赤（前からの試験）を 1 回で段リーダーに渡す（2026-11-29「なぜ 2 回目でも赤になるのか」）
        self.local(self.STAGED)
        self.cut_branch("S", ["K-114", "K-115"])
        for t in ("K-114", "K-115"):
            self.to_merge_stage(t)
            self.set_cut(t, "S")
        (self.fake_state / "fail_rows").write_text("K115-API-001\n")
        (self.fake_state / "outside_fail").write_text("test_old_screen 前からの試験\n")
        self.mergeq(ok=False)
        st = self.state()["tickets"]
        self.assertEqual([st[t]["stage"] for t in ("K-114", "K-115")], ["merge", "build"])     # 赤の行を持つ葉は戻す
        self.assertIn("test_old_screen", st["K-115"]["history"][-1]["note"])                      # 戻した葉にも同じ回の赤を全部
        calls = [json.loads(l) for l in (self.repo / ".ticket-flow" / "pm-call.jsonl").read_text().splitlines()]
        say = next(x for x in calls if x["key"].startswith("stage:"))
        self.assertIn("K115-API-001", json.dumps(say, ensure_ascii=False))                         # 段リーダーには行の赤と
        self.assertIn("行の外の試験：t test_old_screen", json.dumps(say, ensure_ascii=False))     # 行の外の赤を同じ 1 回で

    def test_4s3b_range_round_first_then_one_full_round(self):
        # 設定 ci.stage_range_scope：段の葉が変えた所だけの範囲の回を先に流し、緑のときだけ全部を 1 回（2026-12-03 代表）
        self.local(self.STAGED.replace("ci: {parallel: 3}", "ci: {parallel: 3, stage_range_scope: stage}"))
        self.cut_branch("S", ["K-117", "K-118"])
        wts = {}
        for t in ("K-117", "K-118"):
            wts[t] = self.to_merge_stage(t)
            self.set_cut(t, "S")
        n0 = len(self.dispatches())
        (self.fake_state / "fail_rows").write_text("K118-API-001\n")
        self.mergeq(ok=False)
        self.assertEqual([d["scope"] for d in self.dispatches()[n0:]], ["stage"])          # 範囲の回が赤なら全部は流さない
        st = self.state()["tickets"]
        self.assertEqual([st[t]["stage"] for t in ("K-117", "K-118")], ["merge", "build"])
        self.assertIn("範囲の CI", st["K-118"]["history"][-1]["note"])
        (self.fake_state / "fail_rows").unlink()
        wt = wts["K-118"]
        self.write(wt, {"src/k_118.py": "V = 2\n"})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", "K-118 fix: 直す")
        self.done_build("K-118", wt)
        self.flow("advance", "K-118", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q2.md"), cwd=wt)
        n1 = len(self.dispatches())
        self.mergeq()
        self.assertEqual([d["scope"] for d in self.dispatches()[n1:]], ["stage", "full"])  # 直した後：範囲の回 → 緑なら全部 1 回
        self.assertEqual([self.state()["tickets"][t]["stage"] for t in ("K-117", "K-118")], ["done", "done"])

    def test_4s4_infra_red_testcase_is_a_run_failure_and_no_leaf_goes_back(self):
        # 台の赤の testcase（設定 ci.infra_testcase）がある回は、流れなかった行を葉の赤にせず、CI の回の失敗として呼ぶ
        self.local(self.STAGED.replace("ci: {parallel: 3}", "ci: {parallel: 3, infra_testcase: 'web-infra-'}"))
        self.cut_branch("S", ["K-116"])
        self.to_merge_stage("K-116")
        self.set_cut("K-116", "S")
        (self.fake_state / "missing_rows").write_text("K116-API-001\n")                     # 台が落ちて行が流れなかった
        (self.fake_state / "outside_fail").write_text("web-infra-db 台が起きなかった\n")
        self.mergeq(ok=False)
        self.assertEqual(self.state()["tickets"]["K-116"]["stage"], "merge")                   # 葉は戻さない
        calls = [json.loads(l) for l in (self.repo / ".ticket-flow" / "pm-call.jsonl").read_text().splitlines()]
        say = json.dumps([x for x in calls if x["key"].startswith("stage:")], ensure_ascii=False)
        self.assertIn("web-infra-db", say)
        self.assertIn("葉は戻さない", say)
        self.assertFalse(list((self.repo / ".ticket-flow" / "ci").glob("full-*.json")))         # 記録は書かない（直したら同じ木で流し直せる）
        (self.fake_state / "missing_rows").unlink()
        (self.fake_state / "outside_fail").unlink()
        self.mergeq()                                                                           # 台が直れば同じ木で流して進む
        self.assertEqual(self.state()["tickets"]["K-116"]["stage"], "done")

    def test_4s5_record_with_a_missing_part_is_a_run_failure_and_no_leaf_goes_back(self):
        # 記録の一部が欠けた回（設定 ci.record_parts の部分が無い：記録を作る組が落ちた）は、欠けた分の行を葉の赤にせず CI の回の失敗にする（2026-11-30）
        self.local(self.STAGED.replace("ci: {parallel: 3}", "ci: {parallel: 3, record_parts: ['(^|/)web\\.xml$']}"))
        self.cut_branch("S", ["K-117"])
        self.to_merge_stage("K-117")
        self.set_cut("K-117", "S")                                                              # 作り物の CI の記録は junit.xml だけ（web.xml が無い）
        self.mergeq(ok=False)
        self.assertEqual(self.state()["tickets"]["K-117"]["stage"], "merge")                   # 葉は戻さない
        calls = [json.loads(l) for l in (self.repo / ".ticket-flow" / "pm-call.jsonl").read_text().splitlines()]
        say = json.dumps([x for x in calls if x["key"].startswith("stage:")], ensure_ascii=False)
        self.assertIn("web", say)
        self.assertIn("葉は戻さない", say)
        self.assertFalse(list((self.repo / ".ticket-flow" / "ci").glob("full-*.json")))         # 記録は書かない

    def test_4s6_leaf_changing_ci_scripts_does_not_share_a_stage_with_leaves_it_judges(self):
        # CI の台本を変える葉は、それで判定されるほかの葉と同じ段に入れない（測る道具を測られる段の中で直さない・2026-11-30）
        self.local(self.STAGED.replace("ci: {parallel: 3}", "ci: {parallel: 3, scripts: ['ci/*', '!ci/*.d/*']}"))
        self.cut_branch("S", ["K-118", "K-119"])
        self.to_merge_stage("K-118", src="ci/gate.py")
        self.set_cut("K-118", "S")
        self.to_merge_stage("K-119")
        self.set_cut("K-119", "S")
        out = self.mergeq(ok=False)
        st = self.state()["tickets"]
        self.assertFalse(st["K-118"].get("staged"))                                             # 台本を変える葉は段の枝に入れない
        self.assertIn("CI の台本を変える", out.stdout + out.stderr + (self.repo / ".ticket-flow" / "pm-call.jsonl").read_text())
        self.flow("stage-move", "K-118", "CIS", "--why", "CI の台本を変える葉を先に本線へ")
        self.human_ok(["CIS"])                                                                  # 移した先の段の人の確認
        out = self.mergeq()
        st = self.state()["tickets"]
        self.assertEqual([st[t]["stage"] for t in ("K-118", "K-119")], ["done", "done"], out.stdout + out.stderr)         # 台本の段を移せば両方とも進む

    def test_4s2_stage_ci_is_judged_per_ticket_and_only_red_leaves_go_back(self):
        self.local(self.STAGED)
        self.cut_branch("S", ["K-111", "K-112", "K-113"])
        wts = {}
        for t in ("K-111", "K-112", "K-113"):
            wts[t] = self.to_merge_stage(t)
            self.set_cut(t, "S")
        main0, n0 = self.git(self.repo, "rev-parse", "work"), len(self.dispatches())
        (self.fake_state / "fail_rows").write_text("K112-API-001\nK113-API-001\n")
        out = self.mergeq(ok=False)
        st = self.state()["tickets"]
        self.assertEqual([st[t]["stage"] for t in ("K-111", "K-112", "K-113")], ["merge", "build", "build"])   # 赤の行を持つ葉だけ作る段へ
        self.assertIn("K112-API-001", st["K-112"]["history"][-1]["note"])
        self.assertNotIn("K113-API-001", st["K-112"]["history"][-1]["note"])                                # 葉ごとに自分の行だけ
        self.assertEqual(self.git(self.repo, "rev-parse", "work"), main0)                 # 段の葉がそろうまで本線は動かない
        self.assertEqual(len(self.fulls(n0)), 1)                                          # 全部の CI は 1 回（原因を探して流し直さない）
        self.assertIn("K-112 を作る段に戻した", out.stdout)
        self.assertIn("src/k_112.py", self.files_at("i/S"))                               # 段の枝は捨てない（直したら入れ直す）
        (self.fake_state / "fail_rows").unlink()
        for t, v in (("K-112", "2"), ("K-113", "3")):                                     # 直して戻ってくる（同じレビューの人が直した差分を読む）
            wt = wts[t]
            self.write(wt, {f"src/{t.replace('-', '_').lower()}.py": f"V = {v}\n"})
            self.git(wt, "add", "-A")
            self.git(wt, "commit", "-qm", f"{t} fix: 直す")
            self.done_build(t, wt)
            self.flow("advance", t, "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q2.md"), cwd=wt)
        self.mergeq()
        st = self.state()["tickets"]
        self.assertEqual([st[t]["stage"] for t in ("K-111", "K-112", "K-113")], ["done"] * 3)
        self.assertEqual(len(self.fulls(n0)), 2)
        self.assertEqual(self.git(self.repo, "show", "work:src/k_112.py"), "V = 2")

    def test_4s11_human_check_after_main_does_not_hold_the_stage(self):
        """設定 human_check.when: after_main なら、表は作り、人の確認を待たずに本線へ入れる（2026-11-28 決める人：仕様書だけ作って本線の後に確かめる）"""
        self.auto_human = False
        self.local(self.STAGED + "human_check: {when: after_main}\n")
        self.cut_branch("H", ["K-181"])
        self.to_merge_stage("K-181")
        self.set_cut("K-181", "H")
        self.mergeq()
        self.assertEqual(self.state()["tickets"]["K-181"]["stage"], "done")             # 人の確認を待たずに本線へ
        self.assertTrue((self.repo / ".ticket-flow" / "human" / "H.md").is_file())       # 表は作る（本線の後に通す）

    def test_4s10_stage_waits_for_staging_and_human_check_before_mainline(self):
        """段の全部の CI が緑でも、staging の統合テストと人が通す確認が全部 OK になるまで本線に入れない（2026-11-24 決める人）"""
        self.auto_human = False                                                           # 表を作って待つところを見る
        self.local(self.GATED)
        self.cut_branch("G", ["K-171"])
        self.to_merge_stage("K-171")
        self.set_cut("K-171", "G")
        main0, n0 = self.git(self.repo, "rev-parse", "work"), len(self.dispatches())
        self.assertIn("staging の統合テストが赤", self.mergeq(ok=False).stdout)
        self.assertEqual(len(self.fulls(n0)), 1)                                           # 全部の CI は流れる
        self.assertEqual(self.git(self.repo, "rev-parse", "work"), main0)                 # staging が赤：本線に入れない
        self.assertEqual(self.state()["tickets"]["K-171"]["stage"], "merge")
        (self.repo / "staging-ok").write_text("")
        for f in (self.repo / ".ticket-flow" / "ci").glob("staging-*.json"):
            f.unlink()                                                                    # 直した後に流し直す
        self.mergeq()
        table = self.repo / ".ticket-flow" / "human" / "G.md"
        self.assertTrue(table.is_file())                                                  # 人の確認の表を作って待つ
        self.assertEqual(self.git(self.repo, "rev-parse", "work"), main0)
        table.write_text("| ID | 流れ | 手順 | 期待 | 結果 | メモ |\n|---|---|---|---|---|---|\n"
                         "| F-01 | 登録 | 画面で登録を押す | 登録できたと出る | OK | |\n")
        self.mergeq()
        st = self.state()
        self.assertEqual(st["tickets"]["K-171"]["stage"], "done")                         # 全部 OK で本線へ
        self.assertNotEqual(self.git(self.repo, "rev-parse", "work"), main0)
        self.assertIn("G", st.get("closed", {}))                                          # 段を締めた記録

    def test_4s3_cross_stage_dependency_waits_until_its_stage_is_in_mainline(self):
        self.local(self.STAGED)
        self.cut_branch("S", ["K-121", "K-122"])
        self.cut_branch("T", ["K-131"])
        self.to_merge_stage("K-121")
        self.set_cut("K-121", "S")
        self.to_merge_stage("K-131", deps=["K-121"])                                      # 別の段の葉に重ねて作る
        self.set_cut("K-131", "T")
        main0, n0 = self.git(self.repo, "rev-parse", "work"), len(self.dispatches())
        self.mergeq()
        st = self.state()["tickets"]
        self.assertEqual(st["K-131"]["staged"]["branch"], "i/T")                           # 自分の段の枝には入る
        self.assertEqual(self.git(self.repo, "rev-parse", "work"), main0)                 # 依存先の段が入るまで本線に入れない
        self.assertEqual(self.fulls(n0), [])                                              # 依存の段を重ねた木では流さない（重ねるのは統合の枝）
        self.to_merge_stage("K-122")
        self.set_cut("K-122", "S")
        self.mergeq()
        st = self.state()["tickets"]
        self.assertEqual([st[t]["stage"] for t in ("K-121", "K-122", "K-131")], ["done"] * 3)
        a, b = st["K-121"]["merged_sha"], st["K-131"]["merged_sha"]
        self.assertNotEqual(a, b)
        self.run_ok(["git", "-C", str(self.repo), "merge-base", "--is-ancestor", a, b])     # 段 S が先、段 T が後
        self.assertEqual([d["ref"].rsplit("-", 1)[0] for d in self.fulls(n0)], ["i/S", "i/T"])   # 段 S が本線に入ってから、本線の上で段 T を 1 回

    def _shared(self, driver: str | None) -> None:
        files = {"src/shared.py": "A = 0\n"}
        if driver:
            files[".gitattributes"] = "src/shared.py merge=pick\n"
            self.git(self.repo, "config", "merge.pick.driver", driver)
        self.write(self.repo, files)
        self.git(self.repo, "add", "-A")
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "K-0 chore: 共有のファイル"], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)
        self.git(self.repo, "push", "-q", "origin", "work:main")
        self.local(self.STAGED)
        self.cut_branch("S", ["K-141", "K-142"])
        for t, v in (("K-141", "1"), ("K-142", "2")):
            self.to_merge_stage(t, value=v, src="src/shared.py")
            self.set_cut(t, "S")

    def test_4s5_code_conflict_is_fixed_in_place_by_stage_leader_and_read_before_stage_ci(self):
        """機械で解けないぶつかり（2026-11-27）：葉は作る段に戻さず、merge の段で次の番を持ったまま段リーダーが段の側の作業場所で解く（葉の枝は変えない）。
        直した所は試験の凍結と changes の検査が見て、段の全部の CI の前に別の目がまとめて読む（直した人は読まない）"""
        self._shared(None)
        n0 = len(self.dispatches())
        self.mergeq()
        st = self.state()["tickets"]
        self.assertTrue(st["K-141"].get("staged"))
        self.assertFalse(st["K-142"].get("staged"))
        self.assertEqual(st["K-142"]["stage"], "merge")                                   # 作る段に戻さない
        self.assertEqual(st["K-142"]["fixing"]["files"], ["src/shared.py"])
        calls = [json.loads(l) for l in (self.repo / ".ticket-flow" / "pm-call.jsonl").read_text().splitlines()]
        fix = [x for x in calls if x["key"] == "fix:K-142"]
        self.assertNotIn("to", fix[0])                                                    # 段リーダーではなく、作った人を PM が起こす
        self.assertIn("段の側の作業場所", fix[0]["text"])                                  # 葉の作業場所では解かない
        self.assertIn("段の枝とのぶつかりを解く", self.flow("lane").stdout)                  # 誰がどこで解くかを表に出す
        wt = pathlib.Path(st["K-142"]["worktree"])
        leaf = self.git(wt, "rev-parse", "HEAD")
        desk = pathlib.Path(st["K-142"]["fixing"]["desk"])
        self.write(desk, {"src/shared.py": "V = 1\nV2 = 2\n", "tests/test_k_142.py": "def test_K142_API_001():\n    assert 1  # K142-API-001\n"})
        out = self.flow("fixed", "K-142", "--by", "L", ok=False)                          # ぶつかった所の外（試験）は変えさせない
        self.assertIn("ぶつかった所の外を変えた", out.stderr)
        self.write(desk, {"tests/test_k_142.py": self.git(self.repo, "show", "t/K-142:tests/test_k_142.py") + "\n"})   # 葉の版に戻す
        self.flow("fixed", "K-142", "--by", "L")
        self.assertEqual(self.git(wt, "rev-parse", "HEAD"), leaf)                          # 葉の枝は変わらない
        out = self.mergeq().stdout
        st = self.state()["tickets"]
        self.assertTrue(st["K-142"].get("staged"))                                        # 直した版を Q に読み直させずに入れる
        self.assertNotIn("fixing", st["K-142"])
        self.assertEqual(st["K-142"]["stage"], "merge")
        self.assertEqual(self.fulls(n0), [])                                              # 読むまで段の全部の CI を出さない
        self.assertIn("別の目がまとめて読む", out)
        listing = self.flow("stage-read", "S").stdout
        self.assertIn("--remerge-diff", listing)
        rep = self.report(wt / ".ticket-flow-out" / "read.md")
        self.assertIn("直した人", self.flow("stage-read", "S", "--by", "L", "--report", rep, ok=False).stderr)   # 直した人は読まない
        self.flow("stage-read", "S", "--by", "R2", "--report", rep)
        self.mergeq()
        st = self.state()["tickets"]
        self.assertEqual((st["K-141"]["stage"], st["K-142"]["stage"]), ("done", "done"))
        self.assertIn("V2 = 2", self.git(self.repo, "show", "work:src/shared.py"))
        self.assertFalse([h for h in st["K-142"]["history"] if h["from"] == "merge" and h["to"] == "build"])   # 1 往復で入った
        self.assertIn("src/shared.py", self.flow("report").stdout)                         # ぶつかりの多い場所に出る

    def test_4s6_leaf_outside_cut_stages_goes_to_pm_stage(self):
        """段に属さない葉（--cut なし）で、依存する葉がどの段にもいない物は PM の段（stage.pm_stage）に入る（1 本の段は作らない）"""
        self.local(self.STAGED)
        self.cut_branch("S", ["K-152", "K-153"])
        self.to_merge_stage("K-151")
        self.to_merge_stage("K-152")
        self.set_cut("K-152", "S")
        n0 = len(self.dispatches())
        self.mergeq()
        st = self.state()
        self.assertEqual(st["tickets"]["K-151"]["stage"], "done")
        self.assertIn("src/k_151.py", self.files_at("work"))
        self.assertNotIn("src/k_152.py", self.files_at("work"))
        self.assertEqual((st["tickets"]["K-152"]["stage"], st["tickets"]["K-152"]["staged"]["branch"]), ("merge", "i/S"))
        self.assertEqual([d["ref"].rsplit("-", 1)[0] for d in self.fulls(n0)], ["i/PM"])        # PM の段の全部の CI だけ
        self.assertIn("PM", st["closed"])

    def test_4s6b_leaf_outside_cut_stages_goes_into_earliest_stage_of_its_dependents(self):
        """段に属さない葉は、その葉に依存する葉がいる段の枝に入り、その段の全部の CI でまとめて確かめる（複数の段ならいちばん早い段）"""
        self.local(self.STAGED)
        self.cut_branch("S10", ["K-158"], deps={"K-158": ["K-157"]})
        self.cut_branch("S2", ["K-159"], deps={"K-159": ["K-157"]})
        self.to_merge_stage("K-157")
        n0 = len(self.dispatches())
        self.mergeq()
        st = self.state()["tickets"]
        self.assertEqual(st["K-157"]["stage_cut"], "c/S2")                                # S2 は S10 より早い
        self.assertEqual((st["K-157"]["stage"], st["K-157"]["staged"]["branch"]), ("merge", "i/S2"))
        self.assertEqual(self.fulls(n0), [])                                              # S2 の葉 K-159 がまだ：1 本で流さない
        self.to_merge_stage("K-159", deps=["K-157"])
        self.set_cut("K-159", "S2")
        self.mergeq()
        st = self.state()["tickets"]
        self.assertEqual((st["K-157"]["stage"], st["K-159"]["stage"]), ("done", "done"))
        fulls = self.fulls(n0)
        self.assertEqual([d["ref"].rsplit("-", 1)[0] for d in fulls], ["i/S2"])           # 段の全部の CI 1 回でまとめて
        self.assertIn("K157-API-001", json.dumps(sorted(self.full_records()[-1]["rows"])))

    # ── 2 台を VM で数える ──
    def test_44_web_runs_take_two_vms_and_waiters_go_in_order(self):
        self.local("ci: {parallel: 2, web_weight: 2}\n")
        sys.path.insert(0, str(S))
        os.environ["TICKET_FLOW_CI_POLL"] = "0"
        os.environ["TICKET_FLOW_MAX_LOAD"] = "100000"
        old = os.getcwd()
        os.chdir(self.repo)
        try:
            import ci_slots  # noqa: PLC0415
            from common import Ctx  # noqa: PLC0415
            c = Ctx(self.repo)
            got: list[str] = []
            gate = threading.Event()

            def hold():
                with ci_slots.take(c, web=True, label="holder"):   # 画面ありの回が台 2 つを全部使う
                    gate.set()
                    time.sleep(0.8)

            def wait(name: str):
                with ci_slots.take(c, web=False, label=name):
                    got.append(name)
                    time.sleep(0.3)

            th = [threading.Thread(target=hold)]
            th[0].start()
            gate.wait(5)
            for name in ("first", "second"):
                th.append(threading.Thread(target=wait, args=(name,)))
                th[-1].start()
                time.sleep(0.2)
            for t in th:
                t.join(10)
            self.assertEqual(got[0], "first")                              # 先に待った回から出す
            both: list[float] = []

            def run1():
                with ci_slots.take(c, web=False, label="a"):
                    both.append(time.time())
                    time.sleep(0.4)
            ts = [threading.Thread(target=run1) for _ in range(2)]
            for t in ts:
                t.start()
            for t in ts:
                t.join(10)
            self.assertLess(abs(both[0] - both[1]), 0.3)                   # 画面なしの 2 回は 1 台ずつなので同時に走れる
        finally:
            os.chdir(old)

    # ── 2b 置き場（ci.targets）を複数に：組で数え、空いている置き場へ出す ──
    def _ctx(self):
        sys.path.insert(0, str(S))
        os.environ["TICKET_FLOW_CI_POLL"] = "0"
        os.environ["TICKET_FLOW_MAX_LOAD"] = "100000"
        from common import Ctx  # noqa: PLC0415
        return Ctx(self.repo)

    def test_54_old_single_target_config_reads_as_one_target(self):
        self.local("ci: {remote: ci, repo: test/ci, parallel: 3, queue_remote: ci2, queue_repo: test/ci2}\n")
        ts = self._ctx().ci_targets
        self.assertEqual([(t["name"], t["remote"], t["repo"], t["capacity"], t["queue"]) for t in ts],
                         [("ci", "ci", "test/ci", 3, False), ("queue", "ci2", "test/ci2", 3, True)])
        self.local("ci: {parallel: 2}\n")
        self.assertEqual([(t["remote"], t["capacity"], t["queue"]) for t in self._ctx().ci_targets], [("origin", 2, False)])

    # ── 4 plan.py：1 回の CI の時間を実測から・台を VM で ──
    def test_46_plan_uses_measured_full_ci_minutes_and_builds_all_at_once(self):
        def tk(tid, hours, deps=()):
            return ticket(tid, [f"{tid.replace('-', '')}-API-001"], [], list(deps), changes=[f"src/{tid}.py"]).replace(
                "---\n## テスト", f"estimate_hours: {hours}\n---\n## テスト", 1)
        self.git(self.repo, "branch", "c/W", "work")
        cut = self.tmp / "cutW"
        self.git(self.repo, "worktree", "add", "-q", str(cut), "c/W")
        self.write(cut, {"tickets/K-31.md": tk("K-31", 1), "tickets/K-32.md": tk("K-32", 1, ["K-31"]),   # 依存があっても同時に作る
                         "tickets/K-33.md": tk("K-33", 0.5, ["K-32"])})
        self.git(cut, "add", "-A")
        subprocess.run(["git", "-C", str(cut), "commit", "-qm", "W cut: 切る"], env=self.env, check=True)
        self.local("plan: {review_min: 10}\n")
        out = self.flow("plan", "--ref", "c/W", "--wip", "3", "--merge-min", "1").stdout
        self.assertIn("決め打ち", out)                                        # 記録がまだ無い（plan.ci_min 既定 30 分）
        self.assertIn("全体 0 時間 46 分", out)                                # 作る 5（plan.build_min）＋10＋30＋1
        d = self.repo / ".ticket-flow" / "ci"
        d.mkdir(parents=True, exist_ok=True)
        for i in range(3):
            (d / f"full-{i}.json").write_text(json.dumps({"scope": "full", "ok": True, "run_seconds": 1200 + i}))
        (d / "full-rerun.json").write_text(json.dumps({"scope": "full", "ok": True, "run_seconds": 60, "rerun_of": "x"}))   # 一部だけ流した回は数えない
        out = self.flow("plan", "--ref", "c/W", "--wip", "1", "--merge-min", "1").stdout
        self.assertIn("20.0 分（実測 3 回の中央値）", out)
        self.assertIn("全体 0 時間 46 分", out)                                # 同時 1 本：5×3（作る）＋10＋20＋1

    # ── 5 vm.py：Mac 全体でコアと記憶を数える ──
    def test_47_vm_counts_all_pools_on_the_mac(self):
        home = self.tmp / "home"
        la = home / "Library" / "LaunchAgents"
        la.mkdir(parents=True)
        (home / "Library" / "Logs").mkdir(parents=True)
        bindir = self.tmp / "bin"
        (bindir / "sysctl").write_text("#!/bin/sh\ncase \"$2\" in hw.ncpu) echo 10;; hw.memsize) echo 17179869184;; esac\n")
        (bindir / "tart").write_text("#!/bin/sh\ncase \"$1\" in get) echo '{\"CPU\": 3, \"Memory\": 4096}';; list) echo '[]';; esac\n")
        (bindir / "launchctl").write_text("#!/bin/sh\n[ \"$1\" = print ] && exit 1\nexit 0\n")
        for f in ("sysctl", "tart", "launchctl"):
            (bindir / f).chmod(0o755)
        # ほかのリポジトリの待ち受け（見本 2 つ：2 台×3 コア（設定に書いてある）と 1 台（コアは像から読む））
        (la / "com.ticketflow.vmpool.sample-node.plist").write_bytes(plistlib.dumps(
            {"Label": "x", "ProgramArguments": ["/bin/bash", "vm_pool.sh", "o/a", "l", "img-a", "2", "acc"],
             "EnvironmentVariables": {"TF_VM_CPU": "3", "TF_VM_MEMORY": "4096"}}))
        (la / "com.ticketflow.vmpool.sample-python.plist").write_bytes(plistlib.dumps(
            {"Label": "y", "ProgramArguments": ["/bin/bash", "vm_pool.sh", "o/b", "l", "img-b", "1", "acc"]}))
        env = {**self.env, "HOME": str(home)}
        self.local("vm: {account: acc, slots: 2, cpu: 3, memory: 4096}\n")
        def vm(*a):
            return subprocess.run([sys.executable, str(S / "vm.py"), *a], cwd=self.repo, env=env, capture_output=True, text=True)
        out = vm("status")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("コア 15／10", out.stdout)                                  # 2×3 ＋ 1×3 ＋ このリポジトリ 2×3
        self.assertIn("記憶 20480／16384 MB", out.stdout)
        self.assertIn("★", out.stdout)
        out = vm("install-pool", "--dry-run")
        self.assertNotEqual(out.returncode, 0)                                      # Mac 全体で超えるので入れない
        self.assertIn("この Mac のコア数 10", out.stderr)
        (la / "com.ticketflow.vmpool.sample-node.plist").unlink()                   # 見本の待ち受けを 1 つ止めた
        self.local("vm: {account: acc, slots: 2, cpu: 3, memory: 4096}\n")
        out = vm("install-pool", "--dry-run")
        self.assertEqual(out.returncode, 0, out.stderr)                             # 1×3 ＋ 2×3 ＝ 9 ≦ 10
        self.assertIn("TF_VM_CPU", out.stdout)


def load_tests(loader, tests, pattern):
    names = [n for n in dir(Queue) if n.startswith(("test_4", "test_52"))]
    return unittest.TestSuite([Queue(n) for n in names])


if __name__ == "__main__":
    unittest.main(verbosity=2)
