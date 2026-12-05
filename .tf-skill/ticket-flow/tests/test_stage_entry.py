#!/usr/bin/env python3
"""段の枝と本線の 4 つの決め（design.md「4 つの決め」・2026-11-27 決める人）。土台は test_queue.py と同じ（本物の git・作り物の gh）。

3 先回り（mergeq.ahead）  7 ぶつかりの多い場所  8 段リーダーは自分の段あての呼び出しを待つ  10・11 ぶつかりは作った人が段の側で直し、
記録した解き方が組み直した後も当たる  12 直している間に段の枝が進んでも直しを捨てない  16 元の無い両方の足しはつながない  21 依存の段が本線に入るまで待つ  30 4 つの決めの通し
40〜48 統合の枝（段から本線を、葉から段と同じ作りで）  60・61 段で作られた物を消す（removes:・fixed の道も）  62 [ ] を字に持つ道  63 分かれ目に戻した変えを段の枝でも戻す  64 段の枝に無い持ち物を入れ直す  65 切る段で精査し直した md を段の枝にも  66 carry: の作りのファイルは切る段の持ち物でない

  python3 tests/test_stage_entry.py
"""
from __future__ import annotations

import io
import json
import os
import pathlib
import subprocess
import sys
import threading
import time
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_e2e import S, ticket  # noqa: E402
from test_queue import Queue  # noqa: E402

sys.path.insert(0, str(S))


class Entry(Queue):
    def base_file(self, files: dict) -> None:
        self.write(self.repo, files)
        self.git(self.repo, "add", "-A")
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "K-0 chore: 共有のファイル"], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)
        self.git(self.repo, "push", "-q", "origin", "work:main")

    def calls(self) -> list[dict]:
        p = self.repo / ".ticket-flow" / "pm-call.jsonl"
        return [json.loads(l) for l in p.read_text().splitlines()] if p.is_file() else []

    def leaf_on(self, tid: str, src: str, text: str, cut: str = "S") -> pathlib.Path:
        wt = self.to_merge_stage(tid, src=src, text=text)
        self.set_cut(tid, cut)
        return wt

    # ── 1 直している間、同じファイルを触る葉は入れず、触らない葉は入れ続ける ──
    def resolve(self, tid: str, files: dict, by: str = "L", kind: str = "fixing") -> pathlib.Path:
        """段リーダーが段の側の作業場所（fix・catchup の呼びに出る）で解き、fixed を流す（コミットしない）"""
        desk = pathlib.Path(self.state()["tickets"][tid][kind]["desk"])
        self.write(desk, files)
        self.flow("fixed", tid, "--by", by)
        return desk

    # ── 3 先回り ──
    def test_e3_ahead_prepares_next_on_top_of_previous_while_one_is_applied(self):
        import merge as merge_mod  # noqa: PLC0415
        import mergeq  # noqa: PLC0415
        seen, started = [], {}

        def make(it, onto):
            started[it] = time.time()
            seen.append((it, onto))
            if it == "b":
                raise merge_mod.Clash("ぶつかった", ["f"])
            return (f"{onto}+{it}",)
        got = []
        for it, new, err in mergeq.ahead(["a", "b", "c", "d"], "H", make, depth=2):
            got.append((it, new[0] if new else None, type(err).__name__ if err else None))
            if it == "a":
                time.sleep(0.3)                                                 # a を入れている間に
                self.assertIn("c", started)                                     # 次を先に合わせている
        self.assertEqual(got, [("a", "H+a", None), ("b", None, "Clash"), ("c", "H+a+c", None), ("d", "H+a+c+d", None)])
        self.assertEqual(dict(seen)["c"], "H+a")                                # ぶつかった b は捨てて、前の葉の上に合わせ直す
        n = []

        def slow(it, onto):
            n.append(it)
            return (onto + it,)
        for it, _new, _err in mergeq.ahead(list("abcdef"), "", slow, depth=1):
            break                                                               # 入れられなかった：先に作った物は捨てる
        time.sleep(0.3)
        self.assertLessEqual(len(n), 3)

    # ── 7 ぶつかりの多い場所 ──
    def test_e7_hot_files_are_counted_and_cut_stage_is_told(self):
        import stagefix  # noqa: PLC0415
        from common import Ctx  # noqa: PLC0415
        old = os.getcwd()
        os.chdir(self.repo)
        try:
            c = Ctx(self.repo)
            for i in range(3):
                stagefix.log_clash(c, "c/S", f"K-{i}", ["src/registry.ts"], "auto")
            stagefix.log_clash(c, "c/S", "K-9", ["src/x.ts"], "fix")
            self.assertEqual(stagefix.hot(c)[0], ("src/registry.ts", 3))
            buf = io.StringIO()
            with redirect_stdout(buf):
                stagefix.hot_notice(c, "K-50", ["src/registry.ts", "src/y.ts"])
                stagefix.hot_notice(c, "K-51", ["src/x.ts"])                    # 1 回だけ：知らせない（stage.hot_min 既定 3）
            self.assertIn("K-50 は、段の枝でぶつかりの多いファイルを触る：src/registry.ts（3 回）", buf.getvalue())
            self.assertNotIn("K-51", buf.getvalue())
        finally:
            os.chdir(old)
        self.assertIn("3 回 src/registry.ts", self.flow("report").stdout)

    # ── 8 段リーダーは自分の段あての呼び出しを待つ ──
    def test_e8_stage_leader_waits_for_calls_to_its_stage(self):
        import pmcall  # noqa: PLC0415
        from common import Ctx  # noqa: PLC0415
        old = os.getcwd()
        os.chdir(self.repo)
        try:
            c = Ctx(self.repo)
            pmcall.raise_call(c, "queue", "K-1", "PM あて")
            self.assertEqual(pmcall.wait(c, 0.2, "S"), 2)                      # 段 S あてではない
            got = {}
            th = threading.Thread(target=lambda: got.setdefault("rc", pmcall.wait(c, 5, "S")))
            th.start()
            time.sleep(0.3)
            pmcall.raise_call(c, "fix", "K-2", "ぶつかった", "直して", to="S")
            th.join(6)
            self.assertEqual(got["rc"], 0)
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(pmcall.wait(c, 0.2), 0)                        # PM の wait には全部出る
            self.assertIn("直して", buf.getvalue())
        finally:
            os.chdir(old)

    # ── 10 ぶつかりは段の側で解く：葉の枝は 1 文字も変わらず、段の枝に合わせが入り、解き方が記録される ──
    def conflict_pair(self, a: str, b: str) -> None:
        self.base_file({"src/shared.py": "A = 0\nB = 0\n"})
        self.local(self.STAGED)
        self.cut_branch("S", [a, b])
        self.leaf_on(a, "src/shared.py", "A = 1\nB = 0\n")
        self.leaf_on(b, "src/shared.py", "A = 2\nB = 0\n")                   # 同じ行を違う形に：本当のぶつかり
        self.mergeq()

    def test_e10_fix_on_stage_side_keeps_leaf_branch_and_enters_merge_commit(self):
        self.conflict_pair("K-401", "K-402")
        st = self.state()["tickets"]
        leaf = self.git(self.repo, "rev-parse", st["K-402"]["branch"])
        fx = st["K-402"]["fixing"]
        self.assertEqual(fx["leaf"], leaf)
        self.assertEqual(fx["onto"], self.git(self.repo, "rev-parse", "i/S"))
        self.assertIn("<<<<<<<", (pathlib.Path(fx["desk"]) / "src/shared.py").read_text())   # 解く所はぶつかった形で置く
        self.assertIn(fx["desk"], self.sh([sys.executable, str(S / "flow.py"), "lane"]).stdout)  # 作業場所と命令は lane に出る
        self.assertIn(fx["desk"], {x["key"]: x for x in self.calls()}["fix:K-402"]["text"])   # 呼び出し（fix）にも出る
        desk = pathlib.Path(fx["desk"])
        self.write(desk, {"src/shared.py": "A = 12\nB = 0\n", "src/other.py": "X = 1\n"})
        self.assertIn("外を変えた", self.flow("fixed", "K-402", "--by", "L", ok=False).stderr)  # 解くのはぶつかったファイルだけ
        (desk / "src/other.py").unlink()
        self.git(desk, "reset", "-q", "--", "src/other.py")
        self.resolve("K-402", {"src/shared.py": "A = 12\nB = 0\n"})
        st = self.state()
        y = st["tickets"]["K-402"]
        self.assertEqual(self.git(self.repo, "rev-parse", y["branch"]), leaf)            # 葉の枝は変わらない
        self.assertNotIn("fixing", y)
        self.assertFalse(desk.exists())                                                  # 使い捨ての作業場所は消す
        head = self.git(self.repo, "rev-parse", "i/S")
        self.assertEqual(y["staged"]["sha"], head)
        self.assertEqual(self.git(self.repo, "rev-list", "--parents", "-n", "1", head).split()[1:], [st["tickets"]["K-401"]["staged"]["sha"]])   # 親は段の枝の先頭だけ（葉の履歴は持ち込まない）
        self.assertEqual(self.git(self.repo, "show", "i/S:src/shared.py"), "A = 12\nB = 0")
        self.assertTrue((self.repo / ".ticket-flow" / "resolutions.json").is_file())    # 直した形の記録（ぶつかりの組ごと）
        self.assertIn("L が直した", self.flow("stage-read", "S").stdout)       # 直した所は段の CI の前に別の目が読む
        self.assertIn("別の目", self.flow("stage-read", "S", "--by", "L", "--report", self.report(self.tmp / "r.md"), ok=False).stderr)
        sp = self.repo / ".ticket-flow" / "state.json"                                    # 葉のレビューの人がいれば、その人が読む（R-249）
        st = json.loads(sp.read_text())
        st["tickets"]["K-402"]["review_by"] = "Q402"
        sp.write_text(json.dumps(st, ensure_ascii=False))
        self.assertIn("その葉のレビューの人（Q402）", self.flow("stage-read", "S", "--by", "R2", "--report", self.report(self.tmp / "r2.md"), ok=False).stderr)
        self.flow("stage-read", "S", "--by", "Q402", "--report", self.report(self.tmp / "r3.md"))

    # ── 12 直している間に段の枝が進んでも、直しは捨てない：直した木を今の先頭と 3 方向で合わせて入れる（同じ段を何人も同時に直す） ──
    def test_e12_fix_survives_stage_moving_ahead_while_fixing(self):
        self.base_file({"src/shared.py": "A = 0\nB = 0\n"})
        self.local(self.STAGED)
        self.cut_branch("S", ["K-421", "K-422", "K-423"])
        self.leaf_on("K-421", "src/shared.py", "A = 1\nB = 0\n")
        self.leaf_on("K-422", "src/shared.py", "A = 2\nB = 0\n")
        self.mergeq()
        self.assertTrue(self.state()["tickets"]["K-422"].get("fixing"))
        self.leaf_on("K-423", "src/k423.py", "Z = 1\n")                             # 直している間に別の葉が入って段の枝が進む
        self.mergeq()
        moved = self.git(self.repo, "rev-parse", "i/S")
        self.assertEqual(self.state()["tickets"]["K-423"]["staged"]["sha"], moved)
        self.resolve("K-422", {"src/shared.py": "A = 12\nB = 0\n"})               # 先頭が進んでいるので、ここでは入らない
        self.assertEqual(self.git(self.repo, "rev-parse", "i/S"), moved)
        self.mergeq()
        y = self.state()["tickets"]["K-422"]
        self.assertTrue(y.get("staged"))
        self.assertNotIn("fixing", y)                                                  # もう一度直しに回さない
        self.assertEqual(self.git(self.repo, "show", "i/S:src/shared.py"), "A = 12\nB = 0")
        self.assertEqual(self.git(self.repo, "show", "i/S:src/k423.py"), "Z = 1")     # 先に入った葉の持ち物は残る
        self.assertNotIn("fix:K-422", [x["key"] for x in self.calls()][1:])             # 呼び出しは最初の 1 回だけ
        self.assertIn("L が直した", self.flow("stage-read", "S").stdout)               # 合わせ直しても直した所は読む物に出る

    # ── 13 直しの記録の後に葉の枝が動いたら、古い記録で待ち続けず、今の葉の版で入れ直す（K-571） ──
    def test_e13_leaf_moved_after_fixing_record_is_retried(self):
        self.conflict_pair("K-451", "K-452")
        y = self.state()["tickets"]["K-452"]
        old = y["fixing"]["leaf"]
        wt = pathlib.Path(y["worktree"])
        self.flow("advance", "K-452", "verify", "--note", "直す", cwd=wt)
        self.flow("advance", "K-452", "build", "--note", "直す", cwd=wt)
        self.write(wt, {"src/shared.py": "A = 1\nB = 2\n"})                              # 葉が段の版に合わせて自分で動いた
        self.git(wt, "commit", "-qam", "K-452 feat: 合わせる")
        self.done_build("K-452", wt)
        self.flow("advance", "K-452", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q2.md"), cwd=wt)
        self.assertNotEqual(self.git(self.repo, "rev-parse", y["branch"]), old)
        self.mergeq()
        y = self.state()["tickets"]["K-452"]
        self.assertTrue(y.get("staged") or (y.get("fixing") or {}).get("leaf") == self.git(self.repo, "rev-parse", y["branch"]))   # 入った・か今の版で直しを作り直した

    # ── 14 段の精査が差し戻した葉は、入れ直すとき本線との分かれ目を元に合わせ直す（直しで落ちた葉の変更が戻る・段10〜13） ──
    def test_e14_stage_read_send_back_reenters_from_fork(self):
        self.conflict_pair("K-461", "K-462")
        self.resolve("K-462", {"src/shared.py": "A = 1\nB = 0\n"})                     # 直す人が段の側を取り、葉の変更（A = 2）を落とした
        self.assertEqual(self.git(self.repo, "show", "i/S:src/shared.py"), "A = 1\nB = 0")
        rep = self.tmp / "sr.md"
        rep.write_text(f"判定: 差し戻し\n対象: S 先頭 {self.git(self.repo, 'rev-parse', 'i/S')}\n\n## 指摘\n- K-462: src/shared.py の葉の変更 A = 2 が落ちた\n", encoding="utf-8")
        self.flow("stage-read", "S", "--by", "R2", "--report", str(rep))
        y = self.state()["tickets"]["K-462"]
        self.assertEqual(y["stage"], "build")
        wt = pathlib.Path(y["worktree"])
        self.done_build("K-462", wt)
        self.flow("advance", "K-462", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q3.md"), cwd=wt)
        out = self.mergeq(ok=False)
        y = self.state()["tickets"]["K-462"]
        self.assertTrue(y.get("fixing"), out.stdout + json.dumps(y, ensure_ascii=False)[:1500])                                                 # 分かれ目を元にすると、落ちた変更がもう一度ぶつかりとして出る（黙って段の版のままにしない）
        self.resolve("K-462", {"src/shared.py": "A = 12\nB = 0\n"})
        self.assertEqual(self.git(self.repo, "show", "i/S:src/shared.py"), "A = 12\nB = 0")

    # ── 11 組み直した後に入れ直すと、記録した解き方が自動で当たる（葉の作り直しは要らない） ──
    def test_e11_after_stage_reset_the_same_conflict_is_solved_by_the_record(self):
        self.conflict_pair("K-411", "K-412")
        leaf = self.git(self.repo, "rev-parse", self.state()["tickets"]["K-412"]["branch"])
        self.resolve("K-412", {"src/shared.py": "A = 12\nB = 0\n"})
        out = self.flow("stage-reset", "S", "--why", "組み直す").stdout
        self.assertNotIn("作る段に戻す）：", out)                                         # 今の形の葉は作り直しが要らない
        out = self.mergeq().stdout
        st = self.state()
        y = st["tickets"]["K-412"]
        self.assertEqual(y["stage"], "merge")
        self.assertTrue(y.get("staged"))
        self.assertNotIn("fixing", y)                                                    # 直しに回さない
        self.assertIn("記録した解き方で解いた：src/shared.py", out)
        self.assertEqual(self.git(self.repo, "rev-parse", y["branch"]), leaf)
        self.assertEqual(self.git(self.repo, "show", "i/S:src/shared.py"), "A = 12\nB = 0")
        self.assertIn("L が直した", self.flow("stage-read", "S").stdout)       # 記録で解いた所も読む物に出る
        self.flow("stage-read", "S", "--by", "R2", "--report", self.report(self.tmp / "r.md"))
        self.mergeq()
        self.assertEqual(self.state()["tickets"]["K-412"]["stage"], "done")

    # ── 16 両方が同じ新しいファイルを違う中身で足した（元が無い）：つないで壊さず段の側で解かせ、組み直した後も記録が当たる（K-850・K-823） ──
    def test_e16_both_added_new_file_without_origin_is_not_concatenated_and_record_applies_again(self):
        self.local(self.STAGED)
        self.cut_branch("S", ["K-851", "K-852"])
        self.leaf_on("K-851", "cfg/ears.json", '{"id": "K-851", "rows": [1]}\n')
        self.leaf_on("K-852", "cfg/ears.json", '{"id": "K-852", "rows": [2]}\n')
        self.mergeq()
        y = self.state()["tickets"]["K-852"]
        self.assertEqual(y["fixing"]["files"], ["cfg/ears.json"])                       # 機械はつながない（壊れた JSON を入れない）
        self.assertNotIn("K-851", self.git(self.repo, "show", "i/S:cfg/ears.json").replace('"id": "K-851"', "", 1))
        self.resolve("K-852", {"cfg/ears.json": '{"id": "K-85x", "rows": [1, 2]}\n'})
        self.assertEqual(self.git(self.repo, "show", "i/S:cfg/ears.json"), '{"id": "K-85x", "rows": [1, 2]}')
        self.flow("stage-reset", "S", "--why", "段の枝が進んだ形を作り直す")
        out = self.mergeq().stdout
        y = self.state()["tickets"]["K-852"]
        self.assertTrue(y.get("staged"))
        self.assertNotIn("fixing", y)                                                    # 記録が当たって、また止まらない
        self.assertIn("記録した解き方で解いた：cfg/ears.json", out)
        self.assertEqual(self.git(self.repo, "show", "i/S:cfg/ears.json"), '{"id": "K-85x", "rows": [1, 2]}')

    # ── 21 依存の葉がほかの段にいる段は、その段が本線に入るまで待ち、本線の上で全部の CI（段を重ねて流すのは統合の枝）。止まりの訳は lane と report に出す ──
    def test_e21_stage_waits_until_dependency_stage_is_in_mainline(self):
        self.local(self.STAGED.replace("parallel: 3", "parallel: 6"))
        self.cut_branch("A", ["K-901"])
        self.cut_branch("B", ["K-902"], {"K-902": ["K-901"]})
        self.to_merge_stage("K-902", deps=["K-901"])
        self.set_cut("K-902", "B")
        self.to_merge_stage("K-901")
        self.set_cut("K-901", "A")
        (self.fake_state / "slow_ref").write_text("i/A")                                 # 段 A の締めが長い
        self.addCleanup(lambda: (self.fake_state / "slow_ref").unlink(missing_ok=True))
        th = threading.Thread(target=lambda: self.mergeq(), daemon=True)
        th.start()
        t0 = time.time()
        while time.time() - t0 < 30 and "c/B" not in (self.state().get("stage_wait") or {}):
            time.sleep(0.5)
        self.assertIn("依存 K-901 がまだ本線に入っていない", self.flow("lane").stdout)   # 止まりの訳を出す
        self.assertIn("段 B が締めの手前で止まっている", self.flow("report").stdout)
        self.assertFalse([r for r in self.full_records() if r["stage"] == "c/B"])      # 依存の段を重ねた木では流さない
        (self.fake_state / "slow_ref").unlink()
        th.join(120)
        self.mergeq()
        st = self.state()
        self.assertEqual([st["tickets"][t]["stage"] for t in ("K-901", "K-902")], ["done", "done"])
        self.assertIn("src/k_901.py", self.files_at([r for r in self.full_records() if r["stage"] == "c/B"][-1]["sha"]))   # 本線（段 A 入り）の上で流した
        self.run_ok(["git", "-C", str(self.repo), "merge-base", "--is-ancestor", st["tickets"]["K-901"]["merged_sha"], st["tickets"]["K-902"]["merged_sha"]])
        self.assertNotIn("c/B", st.get("stage_wait") or {})

    # ── 23 子に分かれた親への依存は、その子が本線に入るのを待つ（親は実装も枝も持たない・親を待ち続けない） ──
    def test_e23_dependency_on_split_parent_follows_its_children(self):
        self.base_file({"tickets/K-920.md": ticket("K-920", [], []), "tickets/K-921.md": ticket("K-921", ["K921-API-001"], [], parent="K-920")})
        self.local(self.STAGED.replace("parallel: 3", "parallel: 6"))
        self.cut_branch("A", ["K-921"])
        self.cut_branch("B", ["K-922"], {"K-922": ["K-920"]})
        self.to_merge_stage("K-922", deps=["K-920"])
        self.set_cut("K-922", "B")
        self.to_merge_stage("K-921")
        self.set_cut("K-921", "A")
        self.mergeq()
        st = self.state()["tickets"]
        self.assertEqual([st[t]["stage"] for t in ("K-921", "K-922")], ["done", "done"])
        self.assertIn("src/k_921.py", self.files_at([r for r in self.full_records() if r["stage"] == "c/B"][-1]["sha"]))

    # ── 24 ある段が段の CI を待っている間も、ほかの段は来た葉をすぐ入れる（回の終わりを待たない） ──
    def test_e24_other_stage_keeps_entering_while_one_stage_waits_on_ci(self):
        self.local(self.STAGED.replace("parallel: 3", "parallel: 6"))
        self.cut_branch("A", ["K-931"])
        self.cut_branch("B", ["K-932", "K-933"])
        self.to_merge_stage("K-931")
        self.set_cut("K-931", "A")
        self.to_merge_stage("K-932")
        self.set_cut("K-932", "B")
        (self.fake_state / "slow_ref").write_text("i/A")                                 # 段 A の締め（段の CI）が長い
        self.addCleanup(lambda: (self.fake_state / "slow_ref").unlink(missing_ok=True))
        env = {**self.env, "TICKET_FLOW_QUEUE_POLL": "1"}
        th = threading.Thread(target=lambda: subprocess.run([sys.executable, str(S / "merge.py"), "--queue"], cwd=self.repo, env=env,
                                                            capture_output=True), daemon=True)
        th.start()
        t0 = time.time()
        while time.time() - t0 < 60 and not self.state()["tickets"]["K-932"].get("staged"):
            time.sleep(0.5)
        self.to_merge_stage("K-933")                                                     # 段 A が CI を待っている間に、段 B に葉が来る
        self.set_cut("K-933", "B")
        t0 = time.time()
        while time.time() - t0 < 30 and not self.state()["tickets"]["K-933"].get("staged"):
            time.sleep(0.5)
        self.assertTrue(self.state()["tickets"]["K-933"].get("staged"))
        self.assertTrue(th.is_alive())                                                   # 同じ回の中で入った（段 A の CI の終わりを待たずに）
        (self.fake_state / "slow_ref").unlink()
        th.join(120)

    # ── 40〜43 統合の枝（設定 stage.integration）：葉を段の枝に入れる作りと同じ作りを、段と本線の間に置く ──
    INTEG = Queue.STAGED.replace("pm_stage: PM}", "pm_stage: PM, integration: true}")

    def integ_fulls(self, n0: int) -> list[dict]:
        return [d for d in self.fulls(n0) if d["ref"].startswith("i/_integration")]

    def test_e40_stages_enter_integration_in_arrival_order_and_one_full_ci_moves_mainline(self):
        self.local(self.INTEG)
        for name, tid in (("A", "K-961"), ("B", "K-962"), ("C", "K-963")):
            self.cut_branch(name, [tid])
            self.leaf_on(tid, f"src/k{tid[2:]}.py", "X = 1\n", cut=name)
        main0, n0 = self.git(self.repo, "rev-parse", "work"), len(self.dispatches())
        self.mergeq()
        st = self.state()
        self.assertEqual([st["tickets"][t]["stage"] for t in ("K-961", "K-962", "K-963")], ["done"] * 3)
        self.assertEqual(len(self.fulls(n0)), 1)                                          # 段ごとの CI は無く、統合の枝の全部の CI 1 回だけ
        self.assertEqual(len(self.integ_fulls(n0)), 1)
        head = self.git(self.repo, "rev-parse", "work")
        self.assertEqual(head, self.fulls(n0)[0]["sha"])
        self.assertEqual(head, self.git(self.repo, "rev-parse", "i/_integration"))       # 本線は統合の枝と同じ
        for f in ("src/k961.py", "src/k962.py", "src/k963.py"):
            self.assertIn(f, self.files_at("work"))
        subj = self.git(self.repo, "log", "--format=%s", "--reverse", "work").splitlines()
        self.assertEqual(len([l for l in subj if "統合の枝に入れる" in l]), 3)            # 段ごとに 1 つのコミット（親は統合の枝の先頭だけ）
        self.assertEqual(self.git(self.repo, "rev-list", "--min-parents=2", "--count", f"{main0}..work"), "0")
        self.assertTrue({"A", "B", "C"} <= set(st["closed"]))
        self.assertEqual(st["integration"]["entered"], {})

    def test_e41_integration_clash_is_fixed_on_stage_side_while_other_stages_keep_entering(self):
        self.base_file({"src/shared.py": "A = 0\nB = 0\n"})
        self.local(self.INTEG)
        self.cut_branch("A", ["K-971"])
        self.cut_branch("B", ["K-972"])
        self.cut_branch("C", ["K-973"])
        self.leaf_on("K-971", "src/shared.py", "A = 1\nB = 0\n", cut="A")
        self.leaf_on("K-972", "src/shared.py", "A = 2\nB = 0\n", cut="B")           # 段 A と B が同じ行を違う形に（葉どうしは別の段なのでぶつからない）
        self.leaf_on("K-973", "src/k973.py", "Z = 1\n", cut="C")
        n0 = len(self.dispatches())
        self.mergeq(ok=False)
        st = self.state()
        fix = {k: v for k, v in (st.get("stage_fix") or {}).items() if v.get("kind") == "integration"}
        self.assertEqual(len(fix), 1, json.dumps(st.get("stage_wait"), ensure_ascii=False))
        cut, rec = next(iter(fix.items()))
        self.assertEqual(rec["files"], ["src/shared.py"])
        self.assertIn("<<<<<<<", (pathlib.Path(rec["desk"]) / "src/shared.py").read_text())
        self.assertEqual(sorted(st["integration"]["entered"]), sorted({"c/A", "c/B", "c/C"} - {cut}))   # 直している間もほかの段は入る
        self.assertIn(f"fix:{cut}", [x["key"] for x in self.calls()])
        self.assertEqual(self.integ_fulls(n0), [])                                        # 直しが済むまで全部の CI は出さない
        self.assertIn("統合の枝の全部の CI は待つ", self.flow("lane").stdout)
        self.write(pathlib.Path(rec["desk"]), {"src/shared.py": "A = 12\nB = 0\n"})
        self.flow("fixed", cut[2:], "--by", "L")
        self.mergeq(ok=False)
        self.assertIn("L が直した", self.flow("stage-read", "_integration").stdout)       # 直した所は統合の枝の読む物に出る
        self.assertIn("別の目", self.flow("stage-read", "_integration", "--by", "L", "--report", self.report(self.tmp / "ri.md"), ok=False).stderr)
        self.flow("stage-read", "_integration", "--by", "R2", "--report", self.report(self.tmp / "ri.md"))
        self.mergeq()
        st = self.state()
        self.assertEqual([st["tickets"][t]["stage"] for t in ("K-971", "K-972", "K-973")], ["done"] * 3)
        self.assertEqual(len(self.integ_fulls(n0)), 1)
        self.assertEqual(self.git(self.repo, "show", "work:src/shared.py"), "A = 12\nB = 0")
        self.assertEqual(self.git(self.repo, "show", "work:src/k973.py"), "Z = 1")
        self.assertTrue((self.repo / ".ticket-flow" / "resolutions.json").is_file())

    def test_e42_integration_red_sends_leaf_back_takes_stage_out_and_others_land(self):
        self.local(self.INTEG)
        self.cut_branch("A", ["K-981"])
        self.cut_branch("B", ["K-982"])
        self.leaf_on("K-981", "src/k981.py", "V = 1\n", cut="A")
        self.leaf_on("K-982", "src/k982.py", "W = 1\n", cut="B")
        main0, n0 = self.git(self.repo, "rev-parse", "work"), len(self.dispatches())
        (self.fake_state / "fail_rows").write_text("K981-API-001\n")
        self.mergeq(ok=False)
        st = self.state()
        self.assertEqual([st["tickets"][t]["stage"] for t in ("K-981", "K-982")], ["build", "done"])   # 赤の行の葉だけ作る段へ。段 A は外して組み直し、段 B は待たずに入る
        self.assertEqual(len(self.integ_fulls(n0)), 2)
        self.assertNotIn("src/k981.py", self.files_at("work"))
        self.assertIn("src/k982.py", self.files_at("work"))
        self.assertEqual(st["integration"]["entered"], {})
        (self.fake_state / "fail_rows").unlink()
        wt = pathlib.Path(st["tickets"]["K-981"]["worktree"])
        self.write(wt, {"src/k981.py": "V = 2\n"})
        self.git(wt, "commit", "-qam", "K-981 fix: 直す")
        self.done_build("K-981", wt)
        self.flow("advance", "K-981", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q2.md"), cwd=wt)
        self.mergeq()
        st = self.state()
        self.assertEqual([st["tickets"][t]["stage"] for t in ("K-981", "K-982")], ["done", "done"])
        self.assertEqual(len(self.integ_fulls(n0)), 3)                                    # 入り直した段 A でもう一度全部の CI
        self.assertEqual(self.git(self.repo, "show", "work:src/k981.py"), "V = 2")
        self.assertEqual(self.git(self.repo, "show", "work:src/k982.py"), "W = 1")      # 先に入った段の物は消えない
        self.assertEqual(self.git(self.repo, "rev-parse", "work"), self.git(self.repo, "rev-parse", "i/_integration"))

    def test_e43_stage_with_leaves_left_is_left_out_and_others_close(self):
        self.local(self.INTEG)
        self.cut_branch("A", ["K-991", "K-992"])                                          # K-992 はまだ始めていない
        self.cut_branch("B", ["K-993"])
        self.leaf_on("K-991", "src/k991.py", "X = 1\n", cut="A")
        self.leaf_on("K-993", "src/k993.py", "Y = 1\n", cut="B")
        self.mergeq()
        st = self.state()
        self.assertEqual(st["tickets"]["K-993"]["stage"], "done")
        self.assertEqual((st["tickets"]["K-991"]["stage"], st["tickets"]["K-991"]["staged"]["branch"]), ("merge", "i/A"))
        self.assertIn("src/k993.py", self.files_at("work"))
        self.assertNotIn("src/k991.py", self.files_at("work"))                            # 待たずに外した段は次の回で
        self.assertIn("B", st["closed"])
        self.assertNotIn("A", st["closed"])
        self.leaf_on("K-992", "src/k992.py", "Z = 1\n", cut="A")                         # 段 A の枝は本線が段 B で進む前に分かれた
        self.mergeq()
        st = self.state()
        self.assertEqual([st["tickets"][t]["stage"] for t in ("K-991", "K-992")], ["done", "done"])
        for f in ("src/k991.py", "src/k992.py", "src/k993.py"):                           # 3 方向の元は分かれ目：段 A の持ち物だけが入り、段 B の物は消えない
            self.assertIn(f, self.files_at("work"))
        self.assertEqual(self.git(self.repo, "show", "work:src/k993.py"), "Y = 1")

    # ── 44 CI の間に段の枝へ葉が入り直したら、本線に入れず、今の版で入れ直してもう一度全部の CI ──
    def test_e44_stage_moved_during_integration_ci_is_not_landed_stale(self):
        self.local(self.INTEG)
        self.cut_branch("A", ["K-1001"])
        self.leaf_on("K-1001", "src/k1001.py", "X = 1\n", cut="A")
        n0 = len(self.dispatches())
        (self.fake_state / "slow_ref").write_text("i/_integration")
        self.addCleanup(lambda: (self.fake_state / "slow_ref").unlink(missing_ok=True))
        th = threading.Thread(target=lambda: self.mergeq(), daemon=True)
        th.start()
        t0 = time.time()
        while time.time() - t0 < 60 and not self.integ_fulls(n0):
            time.sleep(0.3)
        self.assertTrue(self.integ_fulls(n0))
        wt = self.tmp / "move-A"                                                          # CI の間に段の枝が進む（葉が入り直した形）
        env = {**self.env, "TICKET_FLOW_MERGE": "1"}
        subprocess.run(["git", "-C", str(self.repo), "worktree", "add", "-q", "--detach", str(wt), "i/A"], env=env, check=True)
        self.write(wt, {"src/late.py": "L = 1\n"})
        subprocess.run(["git", "-C", str(wt), "add", "-A"], env=env, check=True)
        subprocess.run(["git", "-C", str(wt), "commit", "-qm", "K-1001 merge: 入り直す"], env=env, check=True)
        subprocess.run(["git", "-C", str(self.repo), "update-ref", "refs/heads/i/A", self.git(wt, "rev-parse", "HEAD")], env=env, check=True)
        (self.fake_state / "slow_ref").unlink()
        th.join(120)
        self.assertEqual(self.state()["tickets"]["K-1001"]["stage"], "done")
        self.assertIn("src/late.py", self.files_at("work"))                               # 入り直した版で流し直してから本線へ
        self.assertEqual(len(self.integ_fulls(n0)), 2)

    # ── 45 合わせた後に段の枝が動いたら、入れ済みにしない（次の回に今の版で入れる） ──
    def test_e45_record_refuses_when_stage_moved_after_squash(self):
        import integq  # noqa: PLC0415
        import stageq  # noqa: PLC0415
        from common import Ctx  # noqa: PLC0415
        self.local(self.INTEG)
        self.cut_branch("A", ["K-1011"])
        self.leaf_on("K-1011", "src/k1011.py", "X = 1\n", cut="A")
        self.mergeq("--stage", "A")                                                       # 段の枝にだけ入れる
        old = os.getcwd()
        os.chdir(self.repo)
        try:
            c = Ctx(self.repo)
            main = self.git(self.repo, "rev-parse", "work")
            stageq.set_ref(c, integq.IB, main)
            sha, solved, head = integq._put(c, "c/A", main)
            env = {**self.env, "TICKET_FLOW_MERGE": "1"}
            moved = subprocess.run(["git", "-C", str(self.repo), "commit-tree", "i/A^{tree}", "-p", "i/A", "-m", "K-1011 merge: 動く"],
                                   env=env, capture_output=True, text=True, check=True).stdout.strip()
            stageq.set_ref(c, "i/A", moved)
            self.assertFalse(integq._record(c, "c/A", sha, main, solved, head))
            self.assertNotIn("c/A", integq.entered(c.load()))
            self.assertEqual(self.git(self.repo, "rev-parse", integq.IB), main)
        finally:
            os.chdir(old)

    # ── 46 統合の枝の直しを読む人が段のどの葉の番号で差し戻しても、その段は前の直し方を当てずに入れ直す ──
    def test_e46_send_back_of_integration_fix_by_any_leaf_redoes_without_resolutions(self):
        self.base_file({"src/shared.py": "A = 0\nB = 0\n"})
        self.local(self.INTEG)
        self.cut_branch("A", ["K-1021", "K-1022"])
        self.cut_branch("B", ["K-1023", "K-1024"])
        self.leaf_on("K-1021", "src/shared.py", "A = 1\nB = 0\n", cut="A")
        self.leaf_on("K-1022", "src/k1022.py", "Y = 1\n", cut="A")
        self.leaf_on("K-1023", "src/shared.py", "A = 2\nB = 0\n", cut="B")
        self.leaf_on("K-1024", "src/k1024.py", "Z = 1\n", cut="B")
        self.mergeq(ok=False)

        def pending():
            return next(((k, v) for k, v in (self.state().get("stage_fix") or {}).items() if v.get("kind") == "integration" and not v.get("done")), None)
        cut, rec = pending()
        self.write(pathlib.Path(rec["desk"]), {"src/shared.py": "A = 12\nB = 0\n"})
        self.flow("fixed", cut[2:], "--by", "L")
        self.mergeq(ok=False)
        other = {"c/A": "K-1022", "c/B": "K-1024"}[cut]                                  # 読む物の番号（段の最初の葉）でない、同じ段の葉
        rep = self.tmp / "si.md"
        rep.write_text(f"判定: 差し戻し\n対象: _integration 先頭 {self.git(self.repo, 'rev-parse', 'i/_integration')}\n\n## 指摘\n- {other}: 直し方が違う\n", encoding="utf-8")
        self.flow("stage-read", "_integration", "--by", "R2", "--report", str(rep))
        st = self.state()
        self.assertIn(cut, st["integration"]["redo"])
        self.assertEqual(st["integration"]["entered"], {})                                # 統合の枝を組み直す
        self.mergeq(ok=False)
        again = pending()
        self.assertTrue(again and again[0] == cut)                                        # 記録した直し方を当てず、もう一度直させる
        self.write(pathlib.Path(again[1]["desk"]), {"src/shared.py": "A = 21\nB = 0\n"})
        self.flow("fixed", cut[2:], "--by", "L")
        self.mergeq(ok=False)
        self.flow("stage-read", "_integration", "--by", "R2", "--report", self.report(self.tmp / "ok.md"))
        self.mergeq()
        self.assertEqual(self.git(self.repo, "show", "work:src/shared.py"), "A = 21\nB = 0")
        self.assertNotIn(cut, self.state()["integration"].get("redo") or [])

    # ── 50 葉が自分で変えた物だけが入る（入る向きも落ちる向きも 1 つの決まり）：机に置いた自分の試験・新しいファイル・
    #       はっきり書いた設計図の直しは入り、ほかの枝から取り込んだ古い写しは入らない（K-571・K-1005・K-709・ER図） ──
    def test_e50_only_what_the_leaf_changed_itself_enters(self):
        self.base_file({"src/x/a.py": "A = 0\n", "docs/er.md": "# ER\nt1\n\n\n\nt5\n"})
        self.local(self.STAGED + "cut: {shared: [docs/*.md]}\n")
        self.cut_branch("S", ["K-1061", "K-1062", "K-1063"])                            # K-1063 は始めない（段を締めずに段の枝を見る）
        self.leaf_carrying("K-1061", "S", {"src/x/a.py": "A = 1\n"}, {})
        old = self.git(self.repo, "rev-parse", "t/K-1061")                               # K-1061 の古い版（あとで K-1062 が取り込む）
        self.mergeq()
        wt = pathlib.Path(self.state()["tickets"]["K-1061"]["worktree"])
        self.flow("advance", "K-1061", "verify", "--note", "直す", cwd=wt)
        self.flow("advance", "K-1061", "build", "--note", "直す", cwd=wt)
        self.write(wt, {"src/x/a.py": "A = 2\n"})
        self.git(wt, "commit", "-qam", "K-1061 fix: 新しい版")
        self.done_build("K-1061", wt)
        self.flow("advance", "K-1061", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q2.md"), cwd=wt)
        self.mergeq()
        self.assertEqual(self.git(self.repo, "show", "i/S:src/x/a.py"), "A = 2")
        # K-1062：机に自分の試験とチケットと設計図の写し（start が置く）・changes: は src/x/** と設計図・作る段で新しいファイルと設計図の直し・
        # 葉の枝に K-1061 の古い枝を取り込む（src/x/a.py の古い写しを運ぶ）
        self.flow("queue", "add", "K-1062")
        wt2 = pathlib.Path(self.flow("start", "K-1062", "--by", "M1062").stdout.strip().splitlines()[-1].split("：", 1)[-1].strip())
        self.set_cut("K-1062", "S")
        tpath, row = "tests/test_k_1062.py", "K1062-API-001"
        self.write(wt2, {"tickets/K-1062.md": ticket("K-1062", [row], [tpath], [], changes=["src/x/**", "docs/er.md"]),
                         tpath: f"def test_{row.replace('-', '_')}():\n    assert True  # {row}\n", "docs/er.md": "# ER\nt1\n\n\n\nt5 t9\n"})
        self.git(wt2, "add", "-A")
        self.git(wt2, "commit", "-qm", "K-1062 test: 切る段のチケットと試験")
        sp = self.repo / ".ticket-flow" / "state.json"
        st = json.loads(sp.read_text())
        st["tickets"]["K-1062"]["placed"] = {"commits": [self.git(wt2, "rev-parse", "HEAD")]}   # 机の写し（チケット・試験・設計図）
        sp.write_text(json.dumps(st, ensure_ascii=False))
        self.to_build("K-1062", wt2)
        subprocess.run(["git", "-C", str(wt2), "merge", "-q", "--no-edit", old], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)
        self.write(wt2, {"src/x/new.py": "N = 1\n", "docs/er.md": "# ER\nt1 c2\n\n\n\nt5 t9\n"})
        self.git(wt2, "add", "-A")
        self.git(wt2, "commit", "-qm", "K-1062 feat: 新しいファイルと ER の列")
        self.done_build("K-1062", wt2)
        self.flow("advance", "K-1062", "merge", "--report", self.report(wt2 / ".ticket-flow-out" / "Q.md"), cwd=wt2)
        self.mergeq(ok=False)
        sha = self.state()["tickets"]["K-1062"]["staged"]["sha"]
        show = lambda f: self.git(self.repo, "show", f"{sha}:{f}")                         # noqa: E731
        self.assertEqual(show("src/x/new.py"), "N = 1")                                    # 新しいファイルは入る
        self.assertIn("K1062-API-001", show(tpath))                                         # 机に置いた自分の試験も入る（変えていなくても）
        self.assertIn("K-1062", show("tickets/K-1062.md"))
        self.assertEqual(show("src/x/a.py"), "A = 2")                                      # 取り込んだ古い写しは入らない（新しい版を戻さない）
        self.assertEqual(show("docs/er.md"), "# ER\nt1 c2\n\n\n\nt5")             # 設計図は葉が直した所だけ（机の写しの t9 は入らない）

    # ── 57 持ち物の一覧にあっても、葉が分かれ目の版に戻した物は変更でない（段の枝に入れない・凍結にも changes: の外にも数えない・K-642） ──
    def test_e57_reverted_to_fork_is_not_a_change_even_if_held(self):
        F, D = "# ER\nt1\n", "# ER\nt1 t9\n"
        self.base_file({"docs/er.md": F, "tests/test_k256.py": "def test_old():\n    assert True\n"})
        self.local(self.STAGED + "cut: {shared: [docs/*.md]}\n")
        self.cut_branch("S", ["K-1090", "K-1091", "K-1092"])                            # K-1092 は始めない（段を締めずに段の枝を見る）
        cw = self.tmp / "cut-S"                                                           # 切る段の枝の前からの試験は分かれ目と違う版
        self.write(cw, {"tests/test_k256.py": "def test_old():\n    assert True  # 切る段の版\n"})
        subprocess.run(["git", "-C", str(cw), "commit", "-qam", "S cut: 前からの試験"], env=self.env, check=True)
        self.leaf_carrying("K-1090", "S", {"docs/er.md": D}, {})                          # 段の枝の設計図を新しい版に
        self.mergeq(ok=False)
        self.assertEqual(self.git(self.repo, "show", "i/S:docs/er.md"), D.rstrip("\n"))
        self.flow("queue", "add", "K-1091")
        wt = pathlib.Path(self.flow("start", "K-1091", "--by", "M1091").stdout.strip().splitlines()[-1].split("：", 1)[-1].strip())
        self.set_cut("K-1091", "S")
        tpath, row = "tests/test_k_1091.py", "K1091-API-001"
        self.write(wt, {"docs/er.md": D, "tests/test_k256.py": "def test_old():\n    assert True  # 切る段の版\n",
                        "tickets/K-1091.md": ticket("K-1091", [row], [tpath], [], changes=["src/k1091.py"]),
                        tpath: f"def test_{row.replace('-', '_')}():\n    assert True  # {row}\n"})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", "K-1091 test: 机の写し（設計図・前からの試験）とチケットと試験")
        sp = self.repo / ".ticket-flow" / "state.json"
        st = json.loads(sp.read_text())
        st["tickets"]["K-1091"]["placed"] = {"commits": [self.git(wt, "rev-parse", "HEAD")]}
        sp.write_text(json.dumps(st, ensure_ascii=False))
        self.to_build("K-1091", wt)
        self.flow("changes-add", "K-1091", "docs/er.md", "--why", "古い版に戻す", cwd=wt)      # 持ち物の一覧に残る（K-642 と同じ形）
        self.write(wt, {"src/k1091.py": "V = 1\n", "docs/er.md": F, "tests/test_k256.py": "def test_old():\n    assert True\n"})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", "K-1091 feat: 作る（設計図と前からの試験は分かれ目の版に戻した）")
        self.done_build("K-1091", wt)                                                      # 分かれ目の版に戻した試験は凍結に数えない
        self.flow("advance", "K-1091", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q.md"), cwd=wt)
        self.mergeq(ok=False)
        sha = self.state()["tickets"]["K-1091"]["staged"]["sha"]
        self.assertEqual(self.git(self.repo, "show", f"{sha}:src/k1091.py"), "V = 1")        # 葉が変えた物は入る
        self.assertEqual(self.git(self.repo, "show", f"{sha}:docs/er.md"), D.rstrip("\n"))  # 段の枝の新しい設計図を古い版に戻さない

    # ── 58 持ち物の前からの試験（carry:）は精査を通った版と比べる：作る段で分かれ目の版に戻すと凍結で止まる（黙って落ちる道を残さない・A1） ──
    def test_e58_held_prior_test_reverted_to_fork_is_frozen(self):
        F, T = "def test_old():\n    assert True\n", "def test_old():\n    assert True  # 精査を通った待ち\n"
        self.base_file({"tests/test_k256.py": F})
        self.local(self.STAGED)
        self.cut_branch("S", ["K-1095", "K-1096"])
        self.flow("queue", "add", "K-1095")
        wt = pathlib.Path(self.flow("start", "K-1095", "--by", "M1095").stdout.strip().splitlines()[-1].split("：", 1)[-1].strip())
        self.set_cut("K-1095", "S")
        tpath, row = "tests/test_k_1095.py", "K1095-API-001"
        md = ticket("K-1095", [row], [tpath], [], changes=["src/k1095.py"]).replace("changes:", "carry: [tests/test_k256.py]\nchanges:", 1)
        self.write(wt, {"tickets/K-1095.md": md, "tests/test_k256.py": T, tpath: f"def test_{row.replace('-', '_')}():\n    assert True  # {row}\n"})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", "K-1095 test: チケットと試験・前からの試験の直し（精査を通った版）")
        self.to_build("K-1095", wt)
        self.write(wt, {"src/k1095.py": "V = 1\n", "tests/test_k256.py": F})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", "K-1095 feat: 作る（前からの試験を分かれ目の版に戻した）")
        out = self.done_build("K-1095", wt, ok=False)
        self.assertIn("tests/test_k256.py", out.stderr)                                    # 分かれ目の版に戻しても試験の変更として止める

    # ── 59 2 つの葉が同じ試験を carry: で運ぶ：段の枝に入る版は切る段の今の精査済みの版。古い版の葉は止め、段の枝を戻さない（K-642・K-1314） ──
    def test_e59_shared_carry_enters_as_cut_reviewed_version_and_stale_leaf_stops(self):
        lib, V1, V2 = "tests/lib/choice.py", "def pick():\n    return 1\n", "def pick():\n    return 2  # 切る段が後で直した\n"
        self.base_file({lib: "def pick():\n    return 0\n"})
        self.local(self.STAGED)
        self.git(self.repo, "branch", "c/S", "work")
        cw = self.tmp / "cut-S"
        self.git(self.repo, "worktree", "add", "-q", str(cw), "c/S")
        files = {lib: V1, "tickets/K-1103.md": ticket("K-1103", ["K1103-API-001"], [], [])}   # K-1103 は始めない（段を締めずに見る）
        for t in ("K-1101", "K-1102"):
            tp, row = f"tests/test_{t.replace('-', '_').lower()}.py", f"{t.replace('-', '')}-API-001"
            files[f"tickets/{t}.md"] = ticket(t, [row], [tp], ["K-1102"] if t == "K-1101" else [], changes=[f"src/{t.replace('-', '_').lower()}.py"]).replace("changes:", f"carry: [{lib}]\nchanges:", 1)
            files[tp] = f"def test_{row.replace('-', '_')}():\n    assert True  # {row}\n"
        self.write(cw, files)
        self.git(cw, "add", "-A")
        subprocess.run(["git", "-C", str(cw), "commit", "-qm", "S cut: 切る"], env=self.env, check=True)
        wts = {}
        for t in ("K-1101", "K-1102"):
            self.flow("queue", "add", t)
            self.flow("cut-review", t, "--cut", "c/S", "--report", self.cut_report(self.tmp / f"R-{t}.md", "c/S", t))
            wts[t] = pathlib.Path(self.flow("start", t, "--cut", "c/S").stdout.strip().splitlines()[-1].split("：", 1)[-1].strip())
            self.to_build(t, wts[t])
        self.write(cw, {lib: V2})                                                          # 切る段が共有の試験を直し、K-1102 だけ精査し直す
        subprocess.run(["git", "-C", str(cw), "commit", "-qam", "S cut: 共有の試験を直す"], env=self.env, check=True)
        self.flow("cut-review", "K-1102", "--cut", "c/S", "--report", self.cut_report(self.tmp / "R2-K-1102.md", "c/S", "K-1102"))
        for t in ("K-1102", "K-1101"):
            self.write(wts[t], {f"src/{t.replace('-', '_').lower()}.py": "V = 1\n"})
            self.git(wts[t], "add", "-A")
            self.git(wts[t], "commit", "-qm", f"{t} feat: 作る")
        self.done_build("K-1102", wts["K-1102"], ok=False)                                 # 精査し直した版を持ち込んで止まる
        self.done_build("K-1102", wts["K-1102"])
        self.flow("advance", "K-1102", "merge", "--report", self.report(wts["K-1102"] / ".ticket-flow-out" / "Q.md"), cwd=wts["K-1102"])
        self.mergeq(ok=False)
        self.assertEqual(self.git(self.repo, "show", f"i/S:{lib}"), V2.rstrip("\n"))
        out = self.done_build("K-1101", wts["K-1101"], ok=False)                          # K-1101 は古い版（V1）を持つ：触っていなくても止める
        self.assertIn(lib, out.stderr)
        self.assertIn("git checkout c/S --", out.stderr)
        self.git(wts["K-1101"], "checkout", "c/S", "--", lib)                               # 作る人が切る段の版を持ち込み直す
        self.git(wts["K-1101"], "commit", "-qm", "K-1101 test: 切る段の精査済みの版を持ち込み直す")
        self.done_build("K-1101", wts["K-1101"])
        self.flow("advance", "K-1101", "merge", "--report", self.report(wts["K-1101"] / ".ticket-flow-out" / "Q.md"), cwd=wts["K-1101"])
        self.mergeq(ok=False)
        self.assertTrue(self.state()["tickets"]["K-1101"].get("staged"))
        self.assertEqual(self.git(self.repo, "show", f"i/S:{lib}"), V2.rstrip("\n"))      # 後の葉で段の枝の新しい版を戻さない

    # ── 51 前に入れたときに落ちた物は、入れ直しで戻る（前の版を元にするのは、それが段の枝に入っていた物だけ） ──
    def test_e51_reentry_restores_what_an_earlier_entry_dropped(self):
        self.local(self.STAGED)
        self.cut_branch("S", ["K-1071", "K-1072"])
        wt = self.leaf_carrying("K-1071", "S", {"src/k1071.py": "A = 1\n", "src/k1071b.py": "B = 1\n"}, {})
        self.mergeq()
        st = self.state()
        y = st["tickets"]["K-1071"]
        env = {**self.env, "TICKET_FLOW_MERGE": "1"}
        tmp = self.tmp / "lose"                                                            # 前の入れで src/k1071b.py が落ちた形（入れのコミットが src/k1071.py だけを運んだ）
        subprocess.run(["git", "-C", str(self.repo), "worktree", "add", "-q", "--detach", str(tmp), y["staged"]["sha"] + "^"], env=env, check=True)
        self.write(tmp, {"src/k1071.py": "A = 1\n"})
        self.git(tmp, "add", "-A")
        subprocess.run(["git", "-C", str(tmp), "commit", "-qm", "K-1071 merge: 葉の持ち物を段の枝に入れる"], env=env, check=True)
        lost = self.git(tmp, "rev-parse", "HEAD")
        subprocess.run(["git", "-C", str(self.repo), "update-ref", "refs/heads/i/S", lost], env=env, check=True)
        sp = self.repo / ".ticket-flow" / "state.json"
        st["tickets"]["K-1071"]["staged"]["sha"] = lost
        sp.write_text(json.dumps(st, ensure_ascii=False))
        self.flow("advance", "K-1071", "verify", "--note", "直す", cwd=wt)
        self.flow("advance", "K-1071", "build", "--note", "直す", cwd=wt)
        self.write(wt, {"src/k1071.py": "A = 2\n"})
        self.git(wt, "commit", "-qam", "K-1071 fix: 直す")
        self.done_build("K-1071", wt)
        self.flow("advance", "K-1071", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q2.md"), cwd=wt)
        self.mergeq(ok=False)
        self.assertEqual(self.git(self.repo, "show", "i/S:src/k1071.py"), "A = 2")
        self.assertEqual(self.git(self.repo, "show", "i/S:src/k1071b.py"), "B = 1")      # 落ちていた物が戻る

    # ── 52 統合の枝でも：前に入れたときに落ちた物は、段の入れ直しで戻る ──
    def test_e52_integration_reentry_restores_what_an_earlier_entry_dropped(self):
        self.auto_human = False                                                            # 人の確認の表で待たせ、本線に入れずに統合の枝を見る
        self.local(self.INTEG)
        self.cut_branch("A", ["K-1081"])
        wt = self.leaf_carrying("K-1081", "A", {"src/k1081.py": "A = 1\n", "src/k1081b.py": "B = 1\n"}, {})
        self.mergeq(ok=False)
        st = self.state()
        self.assertIn("c/A", st["integration"]["entered"])
        env = {**self.env, "TICKET_FLOW_MERGE": "1"}
        tmp = self.tmp / "lose-i"                                                          # 前の入れが src/k1081.py だけを運んだ形
        subprocess.run(["git", "-C", str(self.repo), "worktree", "add", "-q", "--detach", str(tmp), st["integration"]["entered"]["c/A"]["sha"] + "^"], env=env, check=True)
        self.write(tmp, {"src/k1081.py": "A = 1\n"})
        self.git(tmp, "add", "-A")
        subprocess.run(["git", "-C", str(tmp), "commit", "-qm", "K-1081 merge: 段 A の持ち物を統合の枝に入れる"], env=env, check=True)
        lost = self.git(tmp, "rev-parse", "HEAD")
        subprocess.run(["git", "-C", str(self.repo), "update-ref", "refs/heads/i/_integration", lost], env=env, check=True)
        sp = self.repo / ".ticket-flow" / "state.json"
        st["integration"]["entered"]["c/A"]["sha"] = lost
        sp.write_text(json.dumps(st, ensure_ascii=False))
        tmp2 = self.tmp / "move-A"                                                         # 段の枝が進む（葉はそろったまま：組み直しにならない）
        subprocess.run(["git", "-C", str(self.repo), "worktree", "add", "-q", "--detach", str(tmp2), "i/A"], env=env, check=True)
        self.write(tmp2, {"src/k1081.py": "A = 2\n"})
        subprocess.run(["git", "-C", str(tmp2), "commit", "-qam", "K-1081 merge: 入り直す"], env=env, check=True)
        subprocess.run(["git", "-C", str(self.repo), "update-ref", "refs/heads/i/A", self.git(tmp2, "rev-parse", "HEAD")], env=env, check=True)
        self.mergeq(ok=False)
        self.assertEqual(self.state()["integration"].get("resets") or [], [])              # 組み直さずに入れ直した
        self.assertEqual(self.git(self.repo, "show", "i/_integration:src/k1081.py"), "A = 2")
        self.assertEqual(self.git(self.repo, "show", "i/_integration:src/k1081b.py"), "B = 1")   # 落ちていた物が戻る

    # ── 53 直した木は、それを作った時の持ち物（squash）が今と同じときだけ使う（持ち物の決まりが変わった後に古い直しで古い写しを入れない・K-709） ──
    def test_e53_finished_fix_is_reused_only_for_the_same_squash(self):
        import merge as merge_mod  # noqa: PLC0415
        from common import Ctx  # noqa: PLC0415
        self.conflict_pair("K-1091", "K-1092")
        desk = pathlib.Path(self.state()["tickets"]["K-1092"]["fixing"]["desk"])
        self.write(desk, {"src/shared.py": "A = 12\nB = 0\n"})
        sp = self.repo / ".ticket-flow" / "state.json"
        old = os.getcwd()
        os.chdir(self.repo)
        try:
            c = Ctx(self.repo)
            fx = c.load()["tickets"]["K-1092"]["fixing"]
            done = {"by": "L", "at": "x", "sha": self.git(self.repo, "rev-parse", "i/S")}
            st = json.loads(sp.read_text())
            st["tickets"]["K-1092"]["fixing"]["done"] = done
            sp.write_text(json.dumps(st, ensure_ascii=False))
            br = st["tickets"]["K-1092"]["branch"]
            self.assertEqual(merge_mod.leaf_version(c, "K-1092", br), done["sha"])        # 同じ持ち物：直した木を使う
            st["tickets"]["K-1092"]["fixing"]["theirs"] = self.git(self.repo, "rev-parse", "i/S")   # 作った時の持ち物が今と違う
            sp.write_text(json.dumps(st, ensure_ascii=False))
            self.assertNotEqual(merge_mod.leaf_version(c, "K-1092", br), done["sha"])     # 直した木は使わず、今の持ち物で合わせ直す
        finally:
            os.chdir(old)
        self.assertTrue(fx.get("theirs"))

    # ── 54 入れ済みの段の葉が merge の段で段の枝に入るところ（ぶつかりを直している）なら、統合の枝は組み直さずに待ち、入った差だけ入れ直す ──
    def test_e54_entered_stage_waits_for_leaf_fixing_its_entry_instead_of_rebuilding(self):
        self.auto_human = False                                                            # 人の確認の表で待たせ、本線に入れずに統合の枝を見る
        self.base_file({"src/shared.py": "A = 0\nB = 0\n"})
        self.local(self.INTEG)
        self.cut_branch("A", ["K-1101", "K-1102"])
        self.leaf_on("K-1101", "src/shared.py", "A = 1\nB = 0\n", cut="A")
        self.mergeq(ok=False)                                                              # K-1102 がまだなので段 A は入らない
        st = self.state()
        self.assertNotIn("c/A", st.get("integration", {}).get("entered") or {})
        self.leaf_on("K-1102", "src/shared.py", "A = 2\nB = 0\n", cut="A")             # 段の枝でぶつかる葉（merge の段で直す）
        self.mergeq(ok=False)
        st = self.state()
        fx = st["tickets"]["K-1102"].get("fixing")
        self.assertTrue(fx)
        sp = self.repo / ".ticket-flow" / "state.json"                                      # 手で作った統合の枝を引き継いだ形：段 A を今の段の枝の先頭で入れ済みにする
        env = {**self.env, "TICKET_FLOW_MERGE": "1"}
        subprocess.run(["git", "-C", str(self.repo), "update-ref", "refs/heads/i/_integration", "i/A"], env=env, check=True)
        st.setdefault("integration", {})["entered"] = {"c/A": {"head": self.git(self.repo, "rev-parse", "i/A"), "sha": self.git(self.repo, "rev-parse", "i/A"),
                                                              "at": "2026-11-28T00:00:00+09:00", "leaves": ["K-1101"]}}
        sp.write_text(json.dumps(st, ensure_ascii=False))
        self.assertIn("段の枝に入るのを待つ", self.mergeq(ok=False).stdout)
        st = self.state()
        self.assertEqual(st["integration"].get("resets") or [], [])                        # 組み直さない（入れ済みのまま待つ）
        self.assertIn("c/A", st["integration"]["entered"])
        self.write(pathlib.Path(fx["desk"]), {"src/shared.py": "A = 12\nB = 0\n"})
        self.flow("fixed", "K-1102", "--by", "L")
        self.flow("stage-read", "A", "--by", "R2", "--report", self.report(self.tmp / "ra.md"))
        self.mergeq(ok=False)
        st = self.state()
        self.assertEqual(st["integration"].get("resets") or [], [])
        self.assertEqual(self.git(self.repo, "show", "i/_integration:src/shared.py"), "A = 12\nB = 0")   # 入った差だけ入れ直した
        self.assertEqual(st["integration"]["entered"]["c/A"]["head"], self.git(self.repo, "rev-parse", "i/A"))

    # ── 55 stage.hold の段は、葉がそろっても本線にも統合の枝にも入れずに置く（外せば次の回から締める） ──
    def test_e55_held_stage_stays_out_of_mainline_and_integration(self):
        self.local(self.INTEG.replace("integration: true}", "integration: true, integration_skip: [H], hold: [H]}"))
        self.cut_branch("H", ["K-1111"])
        self.cut_branch("A", ["K-1112"])
        self.leaf_on("K-1111", "src/k1111.py", "X = 1\n", cut="H")
        self.leaf_on("K-1112", "src/k1112.py", "Y = 1\n", cut="A")
        self.mergeq()
        st = self.state()
        self.assertEqual(st["tickets"]["K-1112"]["stage"], "done")                          # ほかの段は統合の枝で本線へ
        self.assertEqual((st["tickets"]["K-1111"]["stage"], st["tickets"]["K-1111"]["staged"]["branch"]), ("merge", "i/H"))   # 段の枝には入る
        self.assertNotIn("src/k1111.py", self.files_at("work"))                            # 本線にも
        self.assertNotIn("c/H", st["integration"].get("entered") or {})                     # 統合の枝にも入れない
        self.assertIn("stage.hold で置いている", self.flow("lane").stdout)
        self.local(self.INTEG.replace("integration: true}", "integration: true, integration_skip: [H]}"))   # 外せば段ごとに本線へ
        self.mergeq()
        self.assertEqual(self.state()["tickets"]["K-1111"]["stage"], "done")

    # ── 56 段が統合の枝に入るたびに組み立てだけの検査（stage.integration_build）。赤ならその段の段リーダーが段の側で直す ──
    def test_e56_build_red_on_entry_is_fixed_by_that_stage_leader_before_full_ci(self):
        self.local(self.INTEG.replace("integration: true}", 'integration: true, integration_build: "! grep -rq BROKEN src"}'))
        self.cut_branch("A", ["K-1121"])
        self.cut_branch("B", ["K-1122"])
        self.leaf_on("K-1121", "src/k1121.py", "A = 1\n", cut="A")
        self.leaf_on("K-1122", "src/k1122.py", "B = BROKEN\n", cut="B")
        n0 = len(self.dispatches())
        self.mergeq(ok=False)
        st = self.state()
        self.assertEqual(sorted(st["integration"]["entered"]), ["c/A"])                     # 緑の段はそのまま入る
        rec = st["stage_fix"]["c/B"]
        self.assertIn("組み立て", rec["build"])
        self.assertIn("fix:c/B", [x["key"] for x in self.calls()])
        self.assertEqual(self.integ_fulls(n0), [])                                         # 赤の間は全部の CI を出さない
        self.assertIn("組み立てが赤", self.flow("lane").stdout)
        self.assertIn("まだ", self.flow("fixed", "B", "--by", "L", ok=False).stderr)          # 直していなければ入らない
        self.write(pathlib.Path(rec["desk"]), {"src/k1122.py": "B = 2\n"})
        self.flow("fixed", "B", "--by", "L")
        self.mergeq(ok=False)
        self.flow("stage-read", "_integration", "--by", "R2", "--report", self.report(self.tmp / "rb.md"))
        self.flow("stage-reset", "_integration", "--why", "組み直す")                        # 組み直しても、同じ段の版には直した形が当たる
        self.mergeq()
        st = self.state()
        self.assertNotIn("c/B", st.get("stage_fix") or {})
        self.assertEqual([st["tickets"][t]["stage"] for t in ("K-1121", "K-1122")], ["done"] * 2)
        self.assertEqual(len(self.integ_fulls(n0)), 1)
        self.assertEqual(self.git(self.repo, "show", "work:src/k1122.py"), "B = 2")

    # ── 49 integration_skip の段は段ごとに本線へ・統合の枝はその本線を取り込む。stage-move した葉は元の段を止めない ──
    def test_e49_skipped_stage_lands_alone_and_moved_leaf_does_not_hold_its_stage(self):
        self.local(self.INTEG.replace("integration: true}", "integration: true, integration_skip: [P]}"))
        self.cut_branch("A", ["K-1051", "K-1052"])
        self.cut_branch("P", ["K-1053"])
        self.leaf_on("K-1051", "src/k1051.py", "X = 1\n", cut="A")
        self.flow("queue", "add", "K-1052")
        self.flow("start", "K-1052")
        self.set_cut("K-1052", "A")
        self.flow("stage-move", "K-1052", "Later", "--why", "人の準備待ち")
        self.leaf_on("K-1053", "src/k1053.py", "Y = 1\n", cut="P")
        self.mergeq("--stage", "A")
        n0 = len(self.dispatches())
        (self.fake_state / "slow_ref").write_text("i/_integration")                      # 統合の枝の全部の CI の間に
        self.addCleanup(lambda: (self.fake_state / "slow_ref").unlink(missing_ok=True))
        th = threading.Thread(target=lambda: self.mergeq("--stage", "_integration"), daemon=True)
        th.start()
        t0 = time.time()
        while time.time() - t0 < 60 and not self.integ_fulls(n0):
            time.sleep(0.3)
        self.mergeq("--stage", "P")                                                       # 段 P が段ごとに本線へ入る
        self.assertEqual(self.state()["tickets"]["K-1053"]["stage"], "done")
        (self.fake_state / "slow_ref").unlink()
        th.join(120)                                                                      # 統合の枝は本線を取り込み、流し直して締める
        st = self.state()
        self.assertEqual([st["tickets"][t]["stage"] for t in ("K-1051", "K-1053")], ["done", "done"])
        self.assertEqual(st["tickets"]["K-1052"]["stage"], "write")                       # 移した葉は元の段 A を止めない
        self.assertIn("i/P", [d["ref"].rsplit("-", 1)[0] for d in self.fulls(n0)])        # P は段ごと、A は統合の枝
        self.assertEqual(len(self.integ_fulls(n0)), 2)
        self.assertEqual(len([l for l in self.git(self.repo, "log", "--format=%s", "work").splitlines() if "段 A の持ち物を統合の枝に入れる" in l]), 1)   # 組み直さない
        for f in ("src/k1051.py", "src/k1053.py"):
            self.assertIn(f, self.files_at("work"))
        self.assertIn("stage_to", st["tickets"]["K-1052"])

    # ── 47・48 統合の枝でも本線の前に staging と人の確認（before_main）・after_main は待たない ──
    def test_e47_integration_waits_for_staging_and_human_check(self):
        self.auto_human = False
        self.local(self.GATED.replace("pm_stage: PM}", "pm_stage: PM, integration: true}"))
        self.cut_branch("G", ["K-1031"])
        self.leaf_on("K-1031", "src/k1031.py", "X = 1\n", cut="G")
        main0 = self.git(self.repo, "rev-parse", "work")
        self.assertIn("staging の統合テストが赤", self.mergeq(ok=False).stdout)
        self.assertEqual(self.git(self.repo, "rev-parse", "work"), main0)
        (self.repo / "staging-ok").write_text("")
        for f in (self.repo / ".ticket-flow" / "ci").glob("staging-*.json"):
            f.unlink()
        self.mergeq()
        table = self.repo / ".ticket-flow" / "human" / "G.md"
        self.assertTrue(table.is_file())
        self.assertEqual(self.git(self.repo, "rev-parse", "work"), main0)
        head = "| ID | 流れ | 手順 | 期待 | 結果 | メモ |\n|---|---|---|---|---|---|\n"
        table.write_text(head + "| F-01 | 登録 | 画面で登録を押す | 登録できたと出る | NG | → K-1031 |\n")
        self.mergeq()
        self.assertEqual(self.git(self.repo, "rev-parse", "work"), main0)               # NG の間は本線に入れない
        table.write_text(head + "| F-01 | 登録 | 画面で登録を押す | 登録できたと出る | OK | |\n")
        self.mergeq()
        self.assertEqual(self.state()["tickets"]["K-1031"]["stage"], "done")

    def test_e48_integration_after_main_human_check_does_not_hold(self):
        self.auto_human = False
        self.local(self.INTEG + "human_check: {when: after_main}\n")
        self.cut_branch("H", ["K-1041"])
        self.leaf_on("K-1041", "src/k1041.py", "X = 1\n", cut="H")
        self.mergeq()
        self.assertEqual(self.state()["tickets"]["K-1041"]["stage"], "done")
        self.assertTrue((self.repo / ".ticket-flow" / "human" / "H.md").is_file())

    # ── 30 4 つの決めの通し：持ち物だけが入る・来た順・ぶつかりは作った人に・依存の段が本線に入ってから本線の上で段の CI ──
    def leaf_carrying(self, tid: str, cut: str, own: dict, extra: dict, deps=None, changes=None, removes=None) -> pathlib.Path:
        """持ち物（own：changes:）と、持ち物でない物（extra：設計図・ほかの葉の md・生成物の写し）を運ぶ葉を merge の段まで"""
        self.flow("queue", "add", tid)
        wt = pathlib.Path(self.flow("start", tid, "--by", f"M{tid[2:]}").stdout.strip().splitlines()[-1].split("：", 1)[-1].strip())
        self.set_cut(tid, cut)
        tpath, row = f"tests/test_{tid.replace('-', '_').lower()}.py", f"{tid.replace('-', '')}-API-001"
        if extra:                                                                        # start が置く読むだけの写し（机のコミット）
            self.write(wt, extra)
            self.git(wt, "add", "-A")
            self.git(wt, "commit", "-qm", f"{tid} docs: 読むだけの写し")
            sp = self.repo / ".ticket-flow" / "state.json"
            st = json.loads(sp.read_text())
            st["tickets"][tid]["placed"] = {"commits": [self.git(wt, "rev-parse", "HEAD")]}
            sp.write_text(json.dumps(st, ensure_ascii=False))
        md = ticket(tid, [row], [tpath], deps or [], changes=changes or list(own))
        md = md.replace(f"id: {tid}\n", f"id: {tid}\nremoves: [{', '.join(removes)}]\n", 1) if removes else md
        self.write(wt, {f"tickets/{tid}.md": md,
                        tpath: f"def test_{row.replace('-', '_')}():\n    assert True  # {row}\n"})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", f"{tid} test: チケットと試験")
        self.to_build(tid, wt)
        self.write(wt, own)
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", f"{tid} feat: 作る")
        self.done_build(tid, wt)
        self.flow("advance", tid, "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q.md"), cwd=wt)
        return wt

    def test_e30_four_decisions_end_to_end(self):
        self.base_file({"src/shared.py": "X = 0\n", "docs/decisions.md": "# 決定\n本線の版\n"})
        self.local(self.STAGED.replace("parallel: 3", "parallel: 6"))
        self.cut_branch("A", ["K-951", "K-952"])
        self.cut_branch("B", ["K-953"], {"K-953": ["K-951"]})
        # 決め 1・4：K-951 は設計図の古い写しとほかの葉の md を運ぶが、段の枝には持ち物（src/k951.py）だけが入る
        self.leaf_carrying("K-951", "A", {"src/k951.py": "A = 1\n", "src/shared.py": "X = 1\n"},
                           {"docs/decisions.md": "# 決定\n古い写し\n", "tickets/K-952.md": "古い写し\n"})
        # 決め 2：K-952 は K-951 と同じ行を変える（後から来た）・順番の決まりは無く来た順
        self.leaf_carrying("K-952", "A", {"src/shared.py": "X = 2\n"}, {})
        # 決め 3：段 B は段 A に依存。段 A が本線に入ってから、本線の上で段 B の CI
        self.leaf_carrying("K-953", "B", {"src/k953.py": "B = 1\n"}, {}, deps=["K-951"])
        self.mergeq(ok=False)
        st = self.state()
        self.assertTrue(st["tickets"]["K-951"].get("staged"))
        self.assertEqual(self.git(self.repo, "show", "i/A:docs/decisions.md"), "# 決定\n本線の版")         # 持ち物でない物は段の枝の版のまま
        self.assertNotIn("tickets/K-952.md", self.git(self.repo, "show", f"{st['tickets']['K-951']['staged']['sha']}:tickets").split())
        y = st["tickets"]["K-952"]
        self.assertEqual((y["stage"], y["fixing"]["files"], y["fixing"]["by"]), ("merge", ["src/shared.py"], "M952"))   # 作った人に直させる
        call = [x for x in self.calls() if x["key"] == "fix:K-952"][-1]
        self.assertIn("この葉の作った人 M952", call["text"])
        self.assertNotIn("to", call)                                                     # 段リーダーあてではない
        self.resolve("K-952", {"src/shared.py": "X = 12\n"}, by="M952")
        self.flow("stage-read", "A", "--by", "R2", "--report", self.report(self.tmp / "ra.md"))
        n0 = len(self.dispatches())
        self.mergeq()
        st = self.state()
        self.assertEqual([st["tickets"][t]["stage"] for t in ("K-951", "K-952", "K-953")], ["done"] * 3)
        b = [r for r in self.full_records() if r["stage"] == "c/B"]
        self.assertTrue(b and all("src/k951.py" in self.files_at(r["sha"]) for r in b))   # 段 B の CI は段 A を含む木
        self.assertEqual(self.git(self.repo, "show", "work:src/shared.py"), "X = 12")
        self.assertEqual(self.git(self.repo, "show", "work:docs/decisions.md"), "# 決定\n本線の版")
        self.run_ok(["git", "-C", str(self.repo), "merge-base", "--is-ancestor", st["tickets"]["K-951"]["merged_sha"], st["tickets"]["K-953"]["merged_sha"]])
        self.assertGreaterEqual(len(self.dispatches()) - n0, 1)


    # ── 60 段で作られた物を消す：消すと決めた葉（removes:）だけが消せる・入った後に作られても入れ直して消す・決めの無い葉は消さない ──
    def test_e60_leaf_removes_file_made_in_stage_only_when_decided(self):
        self.local(self.STAGED.replace("pm_stage: PM}", "pm_stage: PM, hold: [A]}"))
        self.cut_branch("A", ["K-961", "K-962", "K-963"])
        css = "src/skel.css"
        # K-962 は先に入る（まだ段の枝に css は無い）。K-963 は css を changes: に書くだけ（消す決めは無い）
        self.leaf_carrying("K-962", "A", {"src/k962.py": "A = 2\n"}, {}, changes=["src/k962.py", css], removes=[css])
        self.leaf_carrying("K-963", "A", {"src/k963.py": "A = 3\n"}, {}, changes=["src/k963.py", css])
        self.mergeq()
        self.leaf_carrying("K-961", "A", {css: ".skel {}\n"}, {})                  # 後から入る葉が段で css を作る
        self.mergeq()
        st = self.state()
        self.assertTrue(all(st["tickets"][t].get("staged") for t in ("K-961", "K-962", "K-963")))
        self.assertNotIn(css, self.files_at("i/A"))                                     # 入れ直して消した（命令は足していない）
        self.assertEqual(self.git(self.repo, "log", "-1", "--format=%s", "i/A"), "K-962 merge: 葉の持ち物を段の枝に入れる")
        self.assertIn("src/k963.py", self.files_at("i/A"))
        # 決めの無い葉は消さない：K-963 は css を changes: に持ち木に持たないが、消す物は無い
        import merge as merge_mod  # noqa: PLC0415
        from common import Ctx  # noqa: PLC0415
        c = Ctx(self.repo)
        self.assertEqual(merge_mod.pending_removes(c, "K-963", self.git(self.repo, "rev-parse", "t/K-963"), "i/A"), [])
        # 書き方の守り：changes: に無い・glob は切る段の関門で止める
        cut = self.tmp / "cut-A"
        self.write(cut, {"tickets/K-965.md": ticket("K-965", ["K965-API-001"], ["tests/test_k_965.py"], changes=["src/a.py"]).replace(
            "id: K-965\n", "id: K-965\nremoves: [src/b.css, src/*.css]\n"), "tests/test_k_965.py": "# K965-API-001\n"})
        self.git(cut, "add", "-A")
        subprocess.run(["git", "-C", str(cut), "commit", "-qm", "A cut: K-965"], env=self.env, check=True)
        out = self.flow("cut-review", "K-965", "--cut", "c/A", "--check", ok=False)
        self.assertIn("src/b.css（changes: に無い）", out.stdout)
        self.assertIn("src/*.css（1 つのファイルで書く）", out.stdout)

    # ── 61 段の側の直し（fixed）で入る葉にも同じ消しを当てる：作業場所が消しの前の形（前のスキルで作った）でも 1 回で消える ──
    def test_e61_fixed_entry_applies_the_same_removes(self):
        import stagefix  # noqa: PLC0415
        self.base_file({"src/shared.py": "A = 0\n"})
        self.local(self.STAGED.replace("pm_stage: PM}", "pm_stage: PM, hold: [A]}"))
        self.cut_branch("A", ["K-971", "K-972", "K-973"])
        css = "src/skel.css"
        self.leaf_carrying("K-971", "A", {css: ".skel {}\n", "src/shared.py": "A = 1\n"}, {})
        self.mergeq()
        self.leaf_carrying("K-972", "A", {"src/shared.py": "A = 2\n"}, {}, changes=["src/shared.py", css], removes=[css])
        self.mergeq()
        fx = self.state()["tickets"]["K-972"]["fixing"]
        desk = pathlib.Path(fx["desk"])
        self.assertFalse((desk / css).exists())                                         # 入れる道（squash）は作業場所でも消している
        self.git(desk, "checkout", "i/A", "--", css)                                    # 前のスキルで作った作業場所の形（css が残る）
        sp = self.repo / ".ticket-flow" / "state.json"
        st = json.loads(sp.read_text())
        st["tickets"]["K-972"]["fixing"]["prepared"] = stagefix.desk_tree(str(desk))
        sp.write_text(json.dumps(st, ensure_ascii=False))
        self.resolve("K-972", {"src/shared.py": "A = 12\n"}, by="M972")
        y = self.state()["tickets"]["K-972"]
        self.assertEqual(y["staged"]["sha"], self.git(self.repo, "rev-parse", "i/A"))  # fixed の 1 回で入った
        self.assertNotIn(css, self.files_at("i/A"))                                     # 消しも同じ 1 回で
        self.assertEqual(self.git(self.repo, "show", "i/A:src/shared.py"), "A = 12")
        self.mergeq()
        self.assertEqual(self.state()["tickets"]["K-972"]["staged"]["sha"], y["staged"]["sha"])   # 入れ直さない

    # ── 62 [id] など [ ] を字に持つ道も持ち物として段の枝に入る（glob として読んで落とさない・2026-12-04 v1.0.4 K-1408） ──
    def test_e62_bracket_path_is_held_literally(self):
        self.local(self.STAGED.replace("pm_stage: PM}", "pm_stage: PM, hold: [A]}"))
        self.cut_branch("A", ["K-981"])
        page = "app/(dev)/mock/[id]/page.tsx"
        self.leaf_carrying("K-981", "A", {page: "export default 1\n", "src/k981.py": "A = 1\n"}, {})
        self.mergeq()
        self.assertTrue(self.state()["tickets"]["K-981"].get("staged"))
        self.assertIn(page, self.files_at("i/A"))

    # ── 63 前に段の枝へ入れた変えを、葉が分かれ目の版に戻したら、段の枝でもこの葉の変えだけを戻す（ほかの葉の変えは残す・K-1488） ──
    def test_e63_reverted_change_is_taken_back_on_reentry(self):
        F = "# 口\n本体\n\n終わり\n"
        self.base_file({"docs/api.md": F})
        self.local(self.STAGED.replace("pm_stage: PM}", "pm_stage: PM, hold: [A]}"))
        self.cut_branch("A", ["K-991", "K-992"])
        wt = self.leaf_carrying("K-991", "A", {"docs/api.md": "# 口\n本体\nK-991 の直の足し\n\n終わり\n", "src/k991.py": "A = 1\n"}, {})
        self.mergeq()
        self.leaf_carrying("K-992", "A", {"docs/api.md": "# 口\n本体\n\n終わり\nK-992 の足し\n"}, {})
        self.mergeq()
        self.assertEqual(self.git(self.repo, "show", "i/A:docs/api.md"), "# 口\n本体\nK-991 の直の足し\n\n終わり\nK-992 の足し")
        self.flow("advance", "K-991", "verify", "--note", "直の足しを断片に移す")
        self.flow("advance", "K-991", "build", "--note", "同上")
        self.write(wt, {"docs/api.md": F})                                                # 分かれ目の版に戻す
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", "K-991 fix: 本体への直の足しを戻す")
        self.done_build("K-991", wt)
        self.flow("advance", "K-991", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q2.md"), cwd=wt)
        self.mergeq()
        self.assertEqual(self.git(self.repo, "show", "i/A:docs/api.md"), "# 口\n本体\n\n終わり\nK-992 の足し")   # この葉の変えだけが戻った
        self.assertIn("src/k991.py", self.files_at("i/A"))

    # ── 64 葉が足した持ち物が段の枝に無ければ（前の入れで落ちた）、葉の枝が動かなくても入れ直す（K-1408 の [id]/page.tsx） ──
    def test_e64_missing_held_file_is_entered_again(self):
        self.local(self.STAGED.replace("pm_stage: PM}", "pm_stage: PM, hold: [A]}"))
        self.cut_branch("A", ["K-985"])
        page = "app/mock/k985/page.tsx"
        self.leaf_carrying("K-985", "A", {page: "export default 1\n", "src/k985.py": "A = 1\n"}, {})
        self.mergeq()
        w = self.tmp / "drop"                                                             # 前のスキルの入れで落ちた形を作る（機械の印で段の枝を進める）
        self.git(self.repo, "worktree", "add", "-q", "--detach", str(w), "i/A")
        self.git(w, "rm", "-q", page)
        subprocess.run(["git", "-C", str(w), "commit", "-qm", "K-985 merge: 前の入れ（落ちた）"], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)
        subprocess.run(["git", "-C", str(self.repo), "update-ref", "refs/heads/i/A", self.git(w, "rev-parse", "HEAD")], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)
        sp = self.repo / ".ticket-flow" / "state.json"
        st = json.loads(sp.read_text())
        st["tickets"]["K-985"]["staged"]["sha"] = self.git(w, "rev-parse", "HEAD")
        sp.write_text(json.dumps(st, ensure_ascii=False))
        self.assertNotIn(page, self.files_at("i/A"))
        self.mergeq()
        self.assertIn(page, self.files_at("i/A"))                                         # 葉の枝は動いていないが入れ直した

    # ── 65 段に入った後に切る段で精査し直した md は、段の枝にも入れ直す。段の枝の md にだけ在る行があれば止めて先に切る段へ ──
    def test_e65_revised_cut_md_reaches_stage(self):
        self.local(self.STAGED.replace("pm_stage: PM}", "pm_stage: PM, hold: [A]}"))
        self.git(self.repo, "branch", "c/A", "work")
        cw = self.tmp / "cut-A"
        self.git(self.repo, "worktree", "add", "-q", str(cw), "c/A")
        row, tp, mdp = "K995-API-001", "tests/test_k_995.py", "tickets/K-995.md"
        md0 = ticket("K-995", [row], [tp], [], changes=["src/k995.py"])
        mm = {**self.env, "TICKET_FLOW_MERGE": "1"}

        def cut_commit(md: str, msg: str):
            self.write(cw, {mdp: md, tp: f"def test_{row.replace('-', '_')}():\n    assert True  # {row}\n"})
            self.git(cw, "add", "-A")
            subprocess.run(["git", "-C", str(cw), "commit", "-qm", msg], env=mm, check=True)
            self.flow("cut-review", "K-995", "--cut", "c/A", "--report", self.cut_report(self.tmp / f"R-{msg[-2:]}.md", "c/A", "K-995"))
        cut_commit(md0, "A cut: 切る 01")
        self.flow("queue", "add", "K-995")
        wt = pathlib.Path(self.flow("start", "K-995", "--cut", "c/A", "--by", "M995").stdout.strip().splitlines()[-1].split("：", 1)[-1].strip())
        self.flow("advance", "K-995", "review", cwd=wt)
        self.flow("advance", "K-995", "build", cwd=wt)
        self.write(wt, {"src/k995.py": "A = 1\n", mdp: md0 + "葉が足した行\n"})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", "K-995 feat: 作る")
        self.assertIn("切る段の持ち物を葉の枝で変えた：tickets/K-995.md", self.done_build("K-995", wt, ok=False).stderr)   # 正本は切る段だけ（R-241）
        self.write(wt, {mdp: md0})
        self.git(wt, "commit", "-qam", "K-995 fix: 切る段の md に戻す")
        self.done_build("K-995", wt)
        self.flow("advance", "K-995", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q.md"), cwd=wt)
        self.mergeq()
        w = self.tmp / "old"                                                              # 前のスキルで段の枝に入った、葉が足した行（機械の印で作る）
        self.git(self.repo, "worktree", "add", "-q", "--detach", str(w), "i/A")
        self.write(w, {mdp: md0 + "葉が足した行\n"})
        subprocess.run(["git", "-C", str(w), "commit", "-qam", "K-995 merge: 前の入れ"], env=mm, check=True)
        subprocess.run(["git", "-C", str(self.repo), "update-ref", "refs/heads/i/A", self.git(w, "rev-parse", "HEAD")], env=mm, check=True)
        sp = self.repo / ".ticket-flow" / "state.json"
        st = json.loads(sp.read_text())
        st["tickets"]["K-995"]["staged"]["sha"] = self.git(w, "rev-parse", "HEAD")
        sp.write_text(json.dumps(st, ensure_ascii=False))
        cut_commit(md0 + "切る段の直し\n", "A cut: 直す 02")                              # 入った後に切る段で精査し直した
        out = self.mergeq(ok=False)
        self.assertIn("段の枝にだけ在る行がある", out.stdout + out.stderr)                 # 葉の足した行を消さない：止めて先に切る段へ
        self.assertIn("tickets/K-995.md：1 行", out.stdout + out.stderr)
        self.assertNotIn("切る段の直し", self.git(self.repo, "show", f"i/A:{mdp}"))
        cut_commit(md0 + "葉が足した行\n切る段の直し\n", "A cut: 取り込む 03")
        self.mergeq()
        self.assertEqual(self.git(self.repo, "show", f"i/A:{mdp}"), (md0 + "葉が足した行\n切る段の直し").rstrip("\n"))   # 切る段の版が入った

    # ── 66 carry: の作りのファイルは切る段の持ち物に数えない（作る段で変えてよい・K-1434）──
    def test_e66_carried_work_file_is_not_cut_held(self):
        self.git(self.repo, "branch", "c/B6", "work")
        cw = self.tmp / "cut-B6"
        self.git(self.repo, "worktree", "add", "-q", str(cw), "c/B6")
        row, tp = "K997-API-001", "tests/test_k_997.py"
        md = ticket("K-997", [row], [tp], [], changes=["src/k997.py", "src/tone.ts"]).replace("id: K-997\n", "id: K-997\ncarry: [src/tone.ts]\n")
        self.write(cw, {"tickets/K-997.md": md, tp: f"def test_{row.replace('-', '_')}():\n    assert True  # {row}\n", "src/tone.ts": "export const a = 0\n"})
        self.git(cw, "add", "-A")
        subprocess.run(["git", "-C", str(cw), "commit", "-qm", "B6 cut: 切る"], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)
        self.flow("cut-review", "K-997", "--cut", "c/B6", "--report", self.cut_report(self.tmp / "R-997.md", "c/B6", "K-997"))
        self.flow("queue", "add", "K-997")
        wt = pathlib.Path(self.flow("start", "K-997", "--cut", "c/B6", "--by", "M997").stdout.strip().splitlines()[-1].split("：", 1)[-1].strip())
        self.flow("advance", "K-997", "review", cwd=wt)
        self.flow("advance", "K-997", "build", cwd=wt)
        self.write(wt, {"src/k997.py": "A = 1\n", "src/tone.ts": "export const a = 1\n"})   # 運んだ作りのファイルを作る段で変える
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", "K-997 feat: 作る")
        self.done_build("K-997", wt)                                                     # 切る段の持ち物の変えとは見ない

    # ── 31 持ち物は狭い：生成物・ほかの葉の md・共有の文書は changes: にあっても持ち物でない。葉ごとに足す共有のファイルは持ち物（git が合わせる） ──
    def test_e31_generated_other_md_and_shared_docs_never_clash_on_entry(self):
        self.base_file({"gen/out.ts": "export const N = 0\n", "docs/decisions.md": "# 決定\n", "src/screen_api.py": "A = 0\n\n\n\nB = 0\n"})
        self.local(self.STAGED + "changes_ignore: [gen/out.ts]\ncut: {shared: [docs/*.md]}\n")
        self.cut_branch("S", ["K-961", "K-962", "K-963"])
        desk = lambda me: {"docs/decisions.md": f"# 決定\n{me} の写し\n"}   # noqa: E731  共有の文書の写しは机に置かれる（changes: に書かない）
        self.leaf_carrying("K-961", "S", {"src/screen_api.py": "A = 1\n\n\n\nB = 0\n"}, {**desk("K-961"), "tickets/K-962.md": "K-961 の机の写し\n"})
        self.leaf_carrying("K-962", "S", {"src/screen_api.py": "A = 0\n\n\n\nB = 2\n"}, {**desk("K-962"), "tickets/K-961.md": "K-962 の机の写し\n"})
        self.mergeq()
        st = self.state()["tickets"]
        self.assertTrue(st["K-961"].get("staged") and st["K-962"].get("staged"))
        self.assertNotIn("fixing", st["K-962"])                                          # ぶつかりの呼びは出ない
        self.assertFalse([x for x in self.calls() if x["key"].startswith("fix:")])
        show = lambda f: self.git(self.repo, "show", f"i/S:{f}")                          # noqa: E731
        self.assertEqual(show("gen/out.ts"), "export const N = 0")                         # 生成物は段の枝の版（段の枝で作る・葉はコミットしない＝R-246 は test_gate g17）
        self.assertEqual(show("docs/decisions.md"), "# 決定")                              # 共有の文書は段の枝の版
        self.assertNotIn("机の写し", self.git(self.repo, "show", f"{st['K-961']['staged']['sha']}:tickets/K-961.md"))   # 机の写し（ほかの葉の md）は入らない
        self.assertEqual(show("src/screen_api.py"), "A = 1\n\n\n\nB = 2")             # 葉ごとに足す共有のファイルは両方（git が合わせる）


    # ── 32 葉は持ち物の変更だけを 1 つのコミットで入れる（履歴を持ち込まない）：ほかの葉の履歴にこの葉の古いコミットがあっても中身が入る（段4 の K-358） ──
    def test_e32_squash_entry_keeps_content_of_a_leaf_whose_commit_rode_in_on_another_branch(self):
        self.local(self.STAGED)
        self.cut_branch("S", ["K-971", "K-972", "K-973"])
        wb = self.leaf_carrying("K-972", "S", {"src/k972.py": "B = 1\n", "src/k972_more.py": "B2 = 1\n"}, {})
        self.flow("queue", "add", "K-971")                                              # K-971 は前の形で K-972 の枝に重ねた
        wa = pathlib.Path(self.flow("start", "K-971", "--by", "M971").stdout.strip().splitlines()[-1].split("：", 1)[-1].strip())
        self.set_cut("K-971", "S")
        subprocess.run(["git", "-C", str(wa), "merge", "-q", "--no-edit", "t/K-972"], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)
        sp = self.repo / ".ticket-flow" / "state.json"
        st = json.loads(sp.read_text())
        st["tickets"]["K-971"]["stack_base"] = self.git(wa, "rev-parse", "HEAD")      # 重ねた元（前の形）
        sp.write_text(json.dumps(st, ensure_ascii=False))
        row = "K971-API-001"
        self.write(wa, {"tickets/K-971.md": ticket("K-971", [row], ["tests/test_k_971.py"], [], changes=["src/k971.py"]),
                        "tests/test_k_971.py": f"def test_{row.replace('-', '_')}():\n    assert True  # {row}\n"})
        self.git(wa, "add", "-A")
        self.git(wa, "commit", "-qm", "K-971 test: チケットと試験")
        self.to_build("K-971", wa)
        self.write(wa, {"src/k971.py": "A = 1\n"})
        self.git(wa, "add", "-A")
        self.git(wa, "commit", "-qm", "K-971 feat: 作る")
        self.done_build("K-971", wa)
        self.flow("advance", "K-971", "merge", "--report", self.report(wa / ".ticket-flow-out" / "Q.md"), cwd=wa)
        sp.write_text(json.dumps({**json.loads(sp.read_text())}, ensure_ascii=False))
        st = json.loads(sp.read_text())                                                   # K-971 が先に来た形にする
        st["tickets"]["K-971"]["history"][-1]["at"] = "2000-01-01T00:00:00+09:00"
        sp.write_text(json.dumps(st, ensure_ascii=False))
        self.mergeq()
        st = self.state()["tickets"]
        self.assertTrue(st["K-971"].get("staged") and st["K-972"].get("staged"))
        files = self.files_at("i/S")
        for f in ("src/k971.py", "src/k972.py", "src/k972_more.py"):                     # K-972 の中身も全部入る
            self.assertIn(f, files)
        for sha in (st["K-971"]["staged"]["sha"], st["K-972"]["staged"]["sha"]):           # 段の枝のコミットは親 1 つ（葉の履歴を持ち込まない）
            self.assertEqual(len(self.git(self.repo, "rev-list", "--parents", "-n", "1", sha).split()), 2)
        self.assertFalse(self.run_ok(["git", "-C", str(self.repo), "branch", "--contains", self.git(self.repo, "rev-parse", "t/K-972"), "--list", "i/S"]).stdout.strip())


    # ── 33 元は本線と葉の分かれ目：段の枝の履歴にこの葉の古い版があっても、ぶつかっていない持ち物が段の版に戻らない（K-478） ──
    def test_e33_explicit_fork_base_keeps_untouched_owned_files(self):
        self.local(self.STAGED)
        self.cut_branch("S", ["K-981", "K-982"])
        self.flow("queue", "add", "K-981")
        wt = pathlib.Path(self.flow("start", "K-981", "--by", "M981").stdout.strip().splitlines()[-1].split("：", 1)[-1].strip())
        self.set_cut("K-981", "S")
        row = "K981-API-001"
        self.write(wt, {"tickets/K-981.md": ticket("K-981", [row], ["tests/test_k_981.py"], [], changes=["src/x.py", "src/y.py"]),
                        "tests/test_k_981.py": f"def test_{row.replace('-', '_')}():\n    assert True  # {row}\n"})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", "K-981 test: チケットと試験")
        self.to_build("K-981", wt)
        self.write(wt, {"src/x.py": "X = 1\n"})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", "K-981 feat: x")
        old = self.git(wt, "rev-parse", "HEAD")
        env = {**self.env, "TICKET_FLOW_MERGE": "1"}                                    # 前の形の段の枝：ほかの葉がこの葉の古い版を運び、決め 4 で外した
        side = self.tmp / "side"
        subprocess.run(["git", "-C", str(self.repo), "worktree", "add", "-q", "-b", "i/S", str(side), "work"], env=env, check=True, capture_output=True)
        subprocess.run(["git", "-C", str(side), "merge", "-q", "--no-edit", old], env=env, check=True)
        subprocess.run(["git", "-C", str(side), "rm", "-q", "-r", "src/x.py", "tickets/K-981.md", "tests/test_k_981.py"], env=env, check=True)
        subprocess.run(["git", "-C", str(side), "commit", "-qm", "K-982 merge: 持ち物でない物を外す（前の形）"], env=env, check=True)
        self.write(wt, {"src/y.py": "Y = 1\n"})                                          # x.py は古い版から変えていない
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", "K-981 feat: y")
        self.done_build("K-981", wt)
        self.flow("advance", "K-981", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q.md"), cwd=wt)
        self.mergeq()
        self.assertTrue(self.state()["tickets"]["K-981"].get("staged"))
        self.assertEqual(self.git(self.repo, "show", "i/S:src/x.py"), "X = 1")            # 段の版（無い）に戻らない
        self.assertEqual(self.git(self.repo, "show", "i/S:src/y.py"), "Y = 1")


    # ── 34 消した側と変えた側のぶつかり（印が付かず rerere が記録しない）も、作った人の直した形を次の回に当てる（K-875） ──
    def test_e34_modify_delete_resolution_is_remembered_across_reset(self):
        self.base_file({"src/f.py": "F = 0\n"})
        self.local(self.STAGED)
        self.cut_branch("S", ["K-990", "K-991", "K-992"])
        self.leaf_on("K-990", "src/f.py", "F = 1\n")
        wt = self.leaf_on("K-991", "src/g.py", "G = 1\n")
        self.flow("advance", "K-991", "verify", "--note", "消す", cwd=wt)
        self.flow("advance", "K-991", "build", "--note", "消す", cwd=wt)
        self.flow("changes-add", "K-991", "src/f.py", "--why", "古い道を消す", cwd=wt)
        self.git(wt, "rm", "-q", "src/f.py")
        self.git(wt, "commit", "-qm", "K-991 feat: 消す")
        self.done_build("K-991", wt)
        self.flow("advance", "K-991", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q2.md"), cwd=wt)
        self.mergeq()
        y = self.state()["tickets"]["K-991"]
        self.assertEqual(y["fixing"]["files"], ["src/f.py"])
        self.resolve("K-991", {"src/f.py": "F = 2\n"})
        self.assertEqual(self.git(self.repo, "show", "i/S:src/f.py"), "F = 2")
        self.flow("stage-reset", "S", "--why", "入れ直す")
        self.mergeq()
        y = self.state()["tickets"]["K-991"]
        self.assertTrue(y.get("staged"))
        self.assertNotIn("fixing", y)                                                    # 前に直した形が当たって、また止まらない
        self.assertEqual(self.git(self.repo, "show", "i/S:src/f.py"), "F = 2")


    # ── 36 段の枝と本線のぶつかりを段リーダーが段の側で解くと、本線に入れる番にその形が当たる（組ごとの記録・git rerere は使わない） ──
    def test_e36_stage_vs_mainline_resolution_is_applied_when_stage_enters(self):
        self.base_file({"src/shared.py": "A = 0\nB = 0\n"})
        self.local(self.STAGED)
        self.cut_branch("S", ["K-961", "K-962"])
        self.leaf_on("K-961", "src/shared.py", "A = 1\nB = 0\n")
        self.mergeq()
        self.assertTrue(self.state()["tickets"]["K-961"].get("staged"))                  # K-962 がまだなので段は締めない
        self.base_file({"src/shared.py": "A = 5\nB = 0\n"})                          # その間に本線が同じ行を別の形に進めた
        self.leaf_on("K-962", "src/k962.py", "Z = 1\n")
        self.mergeq(ok=False)
        rec = (self.state().get("stage_fix") or {}).get("c/S")
        self.assertTrue(rec and rec["files"] == ["src/shared.py"])
        desk = pathlib.Path(rec["desk"])
        self.write(desk, {"src/shared.py": "A = 15\nB = 0\n"})
        self.flow("fixed", "S", "--by", "L")
        self.assertFalse(desk.exists())
        self.flow("stage-read", "S", "--by", "R2", "--report", self.report(self.tmp / "r.md"))
        self.mergeq()
        self.assertEqual([self.state()["tickets"][t]["stage"] for t in ("K-961", "K-962")], ["done", "done"])
        self.assertEqual(self.git(self.repo, "show", "work:src/shared.py"), "A = 15\nB = 0")
        subjects = self.git(self.repo, "log", "--format=%s", "work").splitlines()
        self.assertEqual([x for x in subjects if not x.startswith("K-") and x != "chore: 土台"], [])           # 段と本線の合わせのコミットも件名はチケットの番号（No Ticket, No Commit）

    # ── 35 両方が新しく足したファイル（元が無い）には記録した解き方を当てない：ほかの組の直し方が切れ端で当たって構文を壊した（段11 menu.tsx・K-844） ──
    def test_e35_old_rerere_records_are_not_replayed_on_leaf_entry(self):
        self.local(self.STAGED)
        self.cut_branch("S", ["K-1001", "K-1002", "K-1009"])
        env = {**self.env, "TICKET_FLOW_MERGE": "1"}                                    # 前の形で記録された、切れ端の直し方（rerere）
        old = self.tmp / "old"
        sh = lambda *a: subprocess.run(["git", "-C", str(old), *a], env=env, check=False, capture_output=True)   # noqa: E731
        subprocess.run(["git", "-C", str(self.repo), "worktree", "add", "-q", "-b", "old-a", str(old), "work"], env=env, check=True, capture_output=True)
        self.write(old, {"src/x.tsx": "a()\nCOMMON()\n"}); sh("add", "-A"); sh("commit", "-qm", "K-0 a")
        sh("checkout", "-q", "-b", "old-b", "work")
        self.write(old, {"src/x.tsx": "b()\nCOMMON()\n"}); sh("add", "-A"); sh("commit", "-qm", "K-0 b")
        sh("-c", "rerere.enabled=true", "merge", "-q", "old-a")
        self.write(old, {"src/x.tsx": "b()\nCOMMON()\na(\n"})
        sh("-c", "rerere.enabled=true", "rerere")
        sh("add", "-A"); sh("-c", "rerere.enabled=true", "commit", "-qm", "K-0 merge")
        sh("hash-object", "-w", "/dev/null")                                            # 空の版がある台（本物と同じ）
        self.leaf_on("K-1001", "src/x.tsx", "a()\nCOMMON()\n")
        self.leaf_on("K-1002", "src/x.tsx", "b()\nCOMMON()\n")
        self.mergeq()
        y = self.state()["tickets"]["K-1002"]
        self.assertFalse(y.get("staged"), self.git(self.repo, "show", "i/S:src/x.tsx"))   # 古い記録を当てて壊れた形で入らない
        self.assertEqual(y["fixing"]["files"], ["src/x.tsx"])                           # 作った人が今の形で直す

    # ── 36 changes: にはっきり書いたほかの葉の md の直しは持ち物（K-711 が K-69.md を直した） ──
    def test_e36_other_ticket_md_named_in_changes_enters(self):
        self.local(self.STAGED)
        self.cut_branch("S", ["K-1011", "K-1012", "K-1019"])
        self.leaf_carrying("K-1011", "S", {"src/k1011.py": "A = 1\n"}, {})
        self.mergeq()
        base = self.git(self.repo, "show", "i/S:tickets/K-1011.md")
        self.leaf_carrying("K-1012", "S", {"src/k1012.py": "B = 1\n", "tickets/K-1011.md": base + "\n| K1011-API-020 | 取り消す | withdrawn |\n"},
                           {"tickets/K-1011.md": base + "\n"})                              # 机の写しから直した
        self.mergeq()
        self.assertTrue(self.state()["tickets"]["K-1012"].get("staged"))
        self.assertIn("K1011-API-020", self.git(self.repo, "show", "i/S:tickets/K-1011.md"))   # changes: に書いた直しは入る


def load_tests(loader, tests, pattern):
    return unittest.TestSuite([Entry(n) for n in dir(Entry) if n.startswith("test_e")])


if __name__ == "__main__":
    unittest.main(verbosity=2)
