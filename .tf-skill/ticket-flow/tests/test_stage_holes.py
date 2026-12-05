#!/usr/bin/env python3
"""段の枝に入る物と段の全部の CI を出す条件の穴（2026-12-02 段 v1.0.3 で段リーダーが見つけた 4 つ）。土台は test_stage_entry.py と同じ。

60 合わせのコミットの中で替えた持ち物も段の枝に入る（コミットの種類で落とさない・K-1366）
61 入れ直しの 3 方向の元：前の版で変えていないファイルは今の分かれ目（本線を取り込んだ葉の carry: が、ほかの葉の替えを消さない・K-1377）
62 段の葉が全部 merge の段にいて、段の枝の版がその葉の今の先頭のときだけ、段の全部の CI を出し本線に入れる（K-1377）
63 切る段の枝で本線に在るチケットの md を替えたら、どれかの葉の changes: に書いてあること（cut-review が止める・v1.0.3 の 7 本の頭）
64 前の入れで運ばなかった持ち物は、入れ直しで分かれ目を元に入る（K-1366 の 2 回目の入れ直しが空のコミット）

  python3 tests/test_stage_holes.py
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_e2e import S, ticket  # noqa: E402
from test_stage_entry import Entry  # noqa: E402

sys.path.insert(0, str(S))


class Holes(Entry):
    def start(self, tid: str, cut: str) -> pathlib.Path:
        self.flow("queue", "add", tid)
        wt = pathlib.Path(self.flow("start", tid, "--by", f"M{tid[2:]}").stdout.strip().splitlines()[-1].split("：", 1)[-1].strip())
        self.set_cut(tid, cut)
        return wt

    def first_commit(self, tid: str, wt: pathlib.Path, changes: list[str], files: dict) -> None:
        tpath, row = f"tests/test_{tid.replace('-', '_').lower()}.py", f"{tid.replace('-', '')}-API-001"
        self.write(wt, {f"tickets/{tid}.md": ticket(tid, [row], [tpath], [], changes=changes),
                        tpath: f"def test_{row.replace('-', '_')}():\n    assert True  # {row}\n"})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", f"{tid} test: チケットと試験")
        self.to_build(tid, wt)
        self.write(wt, files)
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", f"{tid} feat: 作る")

    def to_merge(self, tid: str, wt: pathlib.Path, q: str = "Q") -> None:
        self.done_build(tid, wt)
        self.flow("advance", tid, "merge", "--report", self.report(wt / ".ticket-flow-out" / f"{q}.md"), cwd=wt)

    def back(self, tid: str, wt: pathlib.Path) -> None:
        self.flow("advance", tid, "verify", "--note", "直す", cwd=wt)
        self.flow("advance", tid, "build", "--note", "直す", cwd=wt)

    def main_commit(self, files: dict) -> None:
        self.write(self.repo, files)
        self.git(self.repo, "add", "-A")
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "K-0 chore: 本線が進む"], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)

    def merge_main(self, wt: pathlib.Path, files: dict, msg: str) -> None:
        """葉の枝に本線を取り込み、同じ合わせのコミットの中でファイルを替える"""
        env = {**self.env, "TICKET_FLOW_MERGE": "1"}
        subprocess.run(["git", "-C", str(wt), "merge", "-q", "--no-commit", "--no-ff", "work"], env=env, check=True, capture_output=True)
        self.write(wt, files)
        self.git(wt, "add", "-A")
        subprocess.run(["git", "-C", str(wt), "commit", "-qm", msg], env=env, check=True)

    # ── 60 合わせのコミットの中で替えた持ち物も入る（K-1366：本線を取り込んで道具を流し直し、合わせのコミットの中で md を替えた） ──
    def test_e60_change_made_inside_a_merge_commit_enters(self):
        self.local(self.STAGED)
        self.cut_branch("S", ["K-1201", "K-1202"])                                     # K-1202 は始めない（段を締めずに段の枝を見る）
        wt = self.start("K-1201", "S")
        self.first_commit("K-1201", wt, ["src/k1201.py", "src/k1201b.py"], {"src/k1201.py": "A = 1\n"})
        self.main_commit({"src/other.py": "O = 1\n"})
        self.merge_main(wt, {"src/k1201b.py": "B = 1\n"}, "K-1201 merge: 本線を取り込み、作り直す")
        self.to_merge("K-1201", wt)
        self.mergeq(ok=False)
        self.assertTrue(self.state()["tickets"]["K-1201"].get("staged"))
        self.assertEqual(self.git(self.repo, "show", "i/S:src/k1201.py"), "A = 1")
        self.assertEqual(self.git(self.repo, "show", "i/S:src/k1201b.py"), "B = 1")   # 合わせのコミットの中の替えも入る

    # ── 61 入れ直しの元は、前の版で変えていないファイルなら今の分かれ目（K-1377 の carry: が K-1372 の替えを消した） ──
    def test_e61_reentry_after_taking_mainline_keeps_other_leafs_change(self):
        F = "docs/fid.json"
        old = "".join(f"l{i}\n" for i in range(12))
        new = old.replace("l3\n", "l3\nY\n")                                            # 本線が足した行
        self.base_file({F: old})
        self.local(self.STAGED)
        self.cut_branch("S", ["K-1211", "K-1212", "K-1213"])                           # K-1213 は始めない
        wb = self.start("K-1211", "S")                                                  # 本線が進む前に始めた葉：F を持つが、まだ替えない
        self.first_commit("K-1211", wb, ["src/k1211.py", F], {"src/k1211.py": "B = 1\n"})
        self.main_commit({F: new})
        self.to_merge("K-1211", wb)
        self.mergeq(ok=False)                                                           # 段の枝は今の本線（Y あり）から
        self.assertIn("Y", self.git(self.repo, "show", f"i/S:{F}"))
        wa = self.start("K-1212", "S")                                                  # ほかの葉が Y を消す
        self.first_commit("K-1212", wa, ["src/k1212.py", F], {"src/k1212.py": "A = 1\n", F: old})
        self.to_merge("K-1212", wa)
        self.mergeq(ok=False)
        self.assertNotIn("Y", self.git(self.repo, "show", f"i/S:{F}"))
        self.back("K-1211", wb)                                                         # 戻った葉が本線を取り込み、F の離れた行を替える
        self.merge_main(wb, {}, "K-1211 merge: 本線を取り込む")
        self.write(wb, {F: new.replace("l10\n", "l10 b\n")})
        self.git(wb, "commit", "-qam", "K-1211 fix: F を替える")
        self.to_merge("K-1211", wb, "Q2")
        self.mergeq(ok=False)
        got = self.git(self.repo, "show", f"i/S:{F}")
        self.assertIn("l10 b", got)                                                     # 葉の替えは入る
        self.assertNotIn("Y", got)                                                      # ほかの葉が消した行を戻さない

    # ── 64 前の入れで運ばなかった持ち物は、入れ直しで分かれ目を元に入る（前の葉の版を元にすると「変えていない」に見えて落ちた・K-1366） ──
    def test_e64_reentry_carries_what_the_earlier_entry_did_not_carry(self):
        self.base_file({"src/k1241b.py": "B = 0\n"})                                   # 段の枝がもともと持つファイル（K-1325.md と同じ形）
        self.local(self.STAGED)
        self.cut_branch("S", ["K-1241", "K-1242"])                                     # K-1242 は始めない
        wt = self.leaf_carrying("K-1241", "S", {"src/k1241.py": "A = 1\n", "src/k1241b.py": "B = 1\n"}, {})
        self.mergeq(ok=False)
        st = self.state()
        env = {**self.env, "TICKET_FLOW_MERGE": "1"}
        tmp = self.tmp / "half"                                                            # 前の入れが src/k1241b.py を運ばなかった形
        subprocess.run(["git", "-C", str(self.repo), "worktree", "add", "-q", "--detach", str(tmp), "i/S^"], env=env, check=True)
        self.write(tmp, {"src/k1241.py": "A = 1\n"})
        self.git(tmp, "add", "-A")
        subprocess.run(["git", "-C", str(tmp), "commit", "-qm", "K-1241 merge: 葉の持ち物を段の枝に入れる"], env=env, check=True)
        half = self.git(tmp, "rev-parse", "HEAD")
        subprocess.run(["git", "-C", str(self.repo), "update-ref", "refs/heads/i/S", half], env=env, check=True)
        st["tickets"]["K-1241"]["staged"]["sha"] = half
        (self.repo / ".ticket-flow" / "state.json").write_text(json.dumps(st, ensure_ascii=False))
        self.back("K-1241", wt)
        self.write(wt, {"src/k1241.py": "A = 2\n"})
        self.git(wt, "commit", "-qam", "K-1241 fix: 直す")
        self.to_merge("K-1241", wt, "Q2")
        self.mergeq(ok=False)
        self.assertEqual(self.git(self.repo, "show", "i/S:src/k1241.py"), "A = 2")
        self.assertEqual(self.git(self.repo, "show", "i/S:src/k1241b.py"), "B = 1")      # 運ばなかった替えも入る

    # ── 62 段の葉が全部 merge の段にいて段の枝の版が今の先頭のときだけ、段の全部の CI を出し本線に入れる（K-1377） ──
    def test_e62_returned_leaf_holds_full_ci_and_landing(self):
        import stageq  # noqa: PLC0415
        import merge as merge_mod  # noqa: PLC0415
        from common import Ctx  # noqa: PLC0415
        self.local(self.STAGED.replace("pm_stage: PM}", "pm_stage: PM, hold: [S]}"))
        self.cut_branch("S", ["K-1221", "K-1222"])
        wa = self.leaf_on("K-1221", "src/k1221.py", "A = 1\n")
        self.leaf_on("K-1222", "src/k1222.py", "B = 1\n")
        self.mergeq(ok=False)
        st0 = self.state()
        self.assertTrue(all(st0["tickets"][t].get("staged") for t in ("K-1221", "K-1222")))
        self.back("K-1221", wa)                                                         # 段の枝に入った後で作る段に戻した
        n0 = len(self.dispatches())
        old = os.getcwd()
        os.chdir(self.repo)
        try:
            c = Ctx(self.repo)
            with self.assertRaises(merge_mod.DepWait) as e:                             # 取り込みの回が読んだ古い状態で締めに来ても
                stageq.integrate(c, "c/S", st0, [], {})
            self.assertIn("K-1221", str(e.exception))
            self.assertEqual(self.fulls(n0), [])                                        # 段の全部の CI を出さない
            ib = self.git(self.repo, "rev-parse", "i/S")
            rec = {"tree": self.git(self.repo, "rev-parse", "i/S^{tree}"), "url": "", "ref": "i/S"}
            self.assertFalse(stageq.land(c, ib, rec, {"c/S": ["K-1221", "K-1222"]}, []))   # 本線にも入れない
        finally:
            os.chdir(old)
        self.assertNotEqual(self.git(self.repo, "rev-parse", "work"), ib)

    # ── 63 切る段の枝で本線に在るチケットの md を替えたら、どれかの葉の changes: に書く（cut-review が止める） ──
    def test_e63_cut_review_stops_on_landed_md_changed_without_a_carrier(self):
        self.base_file({"tickets/K-90.md": ticket("K-90", ["K90-API-001"], [], [])})
        self.local(self.STAGED)
        self.git(self.repo, "branch", "c/S", "work")
        cw = self.tmp / "cut-S"
        self.git(self.repo, "worktree", "add", "-q", str(cw), "c/S")
        tp, row = "tests/test_k_1231.py", "K1231-API-001"
        self.write(cw, {"tickets/K-1231.md": ticket("K-1231", [row], [tp], [], changes=["src/k1231.py"]),
                        tp: f"def test_{row.replace('-', '_')}():\n    assert True  # {row}\n",
                        "tickets/K-90.md": ticket("K-90", ["K90-API-001", "K90-API-002"], [], [])})   # 本線に在るチケットの md を切る段の枝で替えた
        self.git(cw, "add", "-A")
        r = subprocess.run(["git", "-C", str(cw), "commit", "-qm", "S cut: 切る"], env=self.env, capture_output=True, text=True)
        self.assertIn("tickets/K-90.md", r.stderr)                                         # コミットした所でフックが止める（cut_guard）
        subprocess.run(["git", "-C", str(cw), "commit", "-qm", "S cut: 切る"], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)   # フックの前に入った形
        self.flow("queue", "add", "K-1231")
        out = self.flow("cut-review", "K-1231", "--cut", "c/S", "--report", self.cut_report(self.tmp / "R.md", "c/S", "K-1231"), ok=False)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("tickets/K-90.md", out.stderr)
        self.write(cw, {"tickets/K-1231.md": ticket("K-1231", [row], [tp], [], changes=["src/k1231.py", "tickets/K-90.md"])})
        subprocess.run(["git", "-C", str(cw), "commit", "-qam", "S cut: K-90.md の替えを運ぶ葉を決める"], env=self.env, check=True)
        self.flow("cut-review", "K-1231", "--cut", "c/S", "--report", self.cut_report(self.tmp / "R2.md", "c/S", "K-1231"))   # 運ぶ葉がいれば記録する
        self.assertIn("K-1231", json.loads((self.repo / ".ticket-flow" / "state.json").read_text())["cut_reviews"])


def load_tests(loader, tests, pattern):
    return unittest.TestSuite([Holes(n) for n in dir(Holes) if n.startswith("test_e6")])


if __name__ == "__main__":
    unittest.main(verbosity=2)
