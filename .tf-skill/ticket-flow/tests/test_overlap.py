#!/usr/bin/env python3
"""同時に作る（依存も重なりも待たない・2026-11-24 決める人）の通しの試験。重なりは知らせるだけ・依存のある葉は依存が作りかけでも
始まり、レビュー → 段の枝まで進む・葉の CI は出ない・段の全部の CI 1 回。土台は test_queue.py（本物の git・作り物の gh）。

  python3 tests/test_overlap.py
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_e2e import E2E, S, ticket  # noqa: E402
from test_queue import Queue  # noqa: E402


class Overlap(E2E):
    local = Queue.local
    state = Queue.state
    mergeq = Queue.mergeq
    cut_branch = Queue.cut_branch
    set_cut = Queue.set_cut
    to_merge_stage = Queue.to_merge_stage

    def on_mainline(self, files: dict) -> None:
        """本線にチケットや設定を置く（切る段で切ったチケットが本線に在る形）"""
        self.write(self.repo, files)
        subprocess.run(["git", "-C", str(self.repo), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "chore: チケットを置く"],
                       env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)

    def put(self, tid: str, changes: list[str], deps=None, extra_head: str = "") -> None:
        rows = [f"{tid.replace('-', '')}-API-001"]
        md = ticket(tid, rows, [f"tests/test_{tid.replace('-', '_').lower()}.py"], deps, changes=changes)
        if extra_head:
            md = md.replace("depends_on:", extra_head + "\ndepends_on:", 1)
        self.on_mainline({f"tickets/{tid}.md": md})
        self.flow("queue", "add", tid)

    def leaf(self, tid: str, changes: list[str], deps=None) -> pathlib.Path:
        """本線ではなく葉の枝にチケットを書いて始める（切る段の枝の葉：md が本線に無い形）"""
        self.flow("queue", "add", tid)
        wt = self.start(tid)
        self.write(wt, {f"tickets/{tid}.md": ticket(tid, [f"{tid.replace('-', '')}-API-001"], [f"tests/test_{tid.replace('-', '_').lower()}.py"], deps, changes=changes)})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", f"{tid} docs: チケット")
        return wt

    def start(self, tid: str, *a, ok=True):
        out = self.flow("start", tid, *a, ok=ok)
        if not ok:
            return out
        return pathlib.Path(out.stdout.strip().splitlines()[-1].split("：", 1)[-1].strip())

    def implement(self, tid: str, wt: pathlib.Path, files: dict) -> None:
        """書く段の試験をコミット → 作る → 作り手の報告で実装済み（CI は待たない）"""
        r = f"{tid.replace('-', '')}-API-001"
        self.write(wt, {f"tests/test_{tid.replace('-', '_').lower()}.py": f"def test_{r.replace('-', '_')}():\n    assert True  # {r}\n"})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", f"{tid} test: 試験")
        self.to_build(tid, wt)
        self.write(wt, files)
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", f"{tid} feat: 作る")
        self.done_build(tid, wt)

    # ── 重なり：知らせるだけで止めない（ぶつかりは段の枝で 1 回） ──
    def test_o1_overlapping_start_warns_and_starts(self):
        self.local("wip: 3\n")
        self.put("K-61", ["src/shared.py", "src/a.py"])
        self.put("K-62", ["src/shared.py", "src/b.py"], extra_head="carry: [docs/ledger.md]")
        self.put("K-63", ["src/"])                                       # フォルダの指定は中のファイル全部に当たる
        self.start("K-61")
        out = self.flow("start", "K-62")
        self.assertIn("注意", out.stderr)
        self.assertIn("K-61", out.stderr)
        self.assertIn("src/shared.py", out.stderr)
        self.assertIn("止めない", out.stderr)
        self.assertIn("K-61", self.flow("start", "K-63").stderr)
        self.assertEqual([self.state()["tickets"][t]["stage"] for t in ("K-61", "K-62", "K-63")], ["write"] * 3)   # 全部同時に始まる

    def test_o2_generated_and_union_ledgers_are_not_counted(self):
        self.local("wip: 3\n")
        self.on_mainline({"ticket-flow.yaml": (self.repo / "ticket-flow.yaml").read_text()
                          + "changes_ignore: ['gen/**']\ncatch_up: {union: [docs/errors.md]}\n"})
        self.put("K-64", ["src/a.py", "gen/api.json", "docs/errors.md"])
        self.put("K-65", ["src/b.py", "gen/api.json", "docs/errors.md"])
        self.start("K-64")
        self.assertNotIn("注意", self.flow("start", "K-65").stderr)       # 重なるのは生成物と足すだけの台帳だけ

    def test_o5_paused_ticket_does_not_count_for_wip(self):
        self.local("wip: 1\n")
        self.put("K-81", ["src/shared.py"])
        self.put("K-82", ["src/shared.py"])
        self.start("K-81")
        self.assertIn("上限", self.start("K-82", ok=False).stderr)        # 同時に走る本数の上限（人数・使用量。依存とは別）
        self.flow("pause", "K-81", "--note", "後の直しを先に入れる")
        self.start("K-82")                                               # 止めた物は上限に数えない
        self.assertIn("止めている", self.flow("status").stdout)
        out = self.flow("advance", "K-81", "review", ok=False)
        self.assertIn("止めている", out.stderr)
        out = self.flow("resume", "K-81", ok=False)                      # 上限に達しているので再開できない
        self.assertIn("上限", out.stderr)

    def test_o6_overlap_ok_files_are_not_counted(self):
        self.local("wip: 3\noverlap_ok: ['tickets/K-80.md']\n")
        self.put("K-83", ["src/a.py", "tickets/K-80.md"])                  # 子が親のチケットから自分の行を外す
        self.put("K-84", ["src/b.py", "tickets/K-80.md"])
        self.start("K-83")
        self.assertNotIn("注意", self.flow("start", "K-84").stderr)

    # ── 依存のある葉：待たない・重ねない・合わせない。統合は段の枝で 1 回だけ（2026-11-24 決める人） ──
    def test_s1_leaf_starts_from_mainline_even_when_dependency_is_in_progress(self):
        self.local("wip: 6\n")
        self.put("K-71", ["src/shared.py"])
        self.put("K-72", ["src/b.py"], deps=["K-71"])
        self.put("K-73", ["src/c.py"], deps=["K-72"])
        self.put("K-74", ["src/d.py"], deps=["K-71"])
        wt71 = self.start("K-71")
        self.implement("K-71", wt71, {"src/shared.py": "V = 71\n"})     # 依存は実装済み（まだ本線に入っていない）
        wt72 = self.start("K-72")
        self.assertFalse((wt72 / "src/shared.py").exists())               # 依存の枝ではなく本線から
        self.assertEqual(self.git(wt72, "rev-parse", "HEAD"), self.git(self.repo, "rev-parse", "work"))
        self.assertTrue((wt72 / "tickets" / "K-71.md").is_file())         # 依存のチケットの文は置く（名前どおりに書く）
        wt73 = self.start("K-73")                                        # 依存が書く段でも待たない・重ねない
        self.assertEqual(self.git(wt73, "rev-parse", "HEAD"), self.git(self.repo, "rev-parse", "work"))
        out = self.flow("start", "K-74", "--stack-on", "K-71", ok=False)  # 重ねる指定は無い
        self.assertIn("--stack-on", out.stderr)
        self.assertNotIn("K-74", self.state()["tickets"])

    def test_s3_old_shapes_are_gone(self):
        """古い形（重ねる・合わせる・依存待ち・葉の CI）に戻すと赤：状態の欄・枝・台本の名前のどれにも残らない"""
        self.local(Queue.STAGED)
        self.put("K-96", ["src/e.py"], deps=["K-97"])
        wt = self.start("K-96")
        self.implement("K-96", wt, {"src/e.py": "E = 1\n"})
        x = self.state()["tickets"]["K-96"]
        for k in ("stack_on", "stack_also", "stack_base", "deps_later", "ci_base"):
            self.assertNotIn(k, x)
        self.assertNotIn("待ち", self.flow("lane").stdout)                  # 依存で待ちにしない
        self.assertEqual(self.sh(["git", "--git-dir", str(self.remote), "for-each-ref", "--format=%(refname:short)", "refs/heads/b/", "refs/heads/t/"]).stdout.strip(), "")
        for f in sorted(S.glob("*.py")):
            if f.name == "old_stack.py":   # 前の形で重ねて始めた葉だけの扱い（読むだけ）。全部 done になったら消す（2026-11-24）
                continue
            text = f.read_text(encoding="utf-8")
            for name in ("stack_on", "stack_also", "stack_base", "deps_later", "pending_deps", "sync_deps", "dep_head", "early_reserve",
                         "green_before_merges", "start_overlap", "stage_branches", "web_defer", "queue_depth"):
                hits = re.findall(rf"(?<![\w.]){name}\b|ci\.{name}\b", text)
                quoted = len(re.findall(rf'"(?:ci\.)?{name}"', text)) if f.name == "setup.py" else 0   # 無くなった設定の一覧（GONE_FLOW）だけは名前を持つ
                if len(hits) > quoted:
                    self.fail(f"{f.name} に古い形の名前 {name} が残っている")
        self.assertFalse((S / "feed.py").exists())
        self.assertNotEqual(self.sh([sys.executable, str(S / "ci.py"), "ticket", "K-96"], ok=False).returncode, 0)   # 葉の CI の口は無い

    # ── plan：依存も重なりも待たずに全部同時に作る ──
    def test_p1_plan_builds_dependent_and_overlapping_leaves_together(self):
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
        import plan  # noqa: PLC0415
        t = {"A": {"min": 60.0, "deps": [], "changes": ["src/x.py"]}, "B": {"min": 60.0, "deps": ["A"], "changes": ["src/"]}}
        self.assertEqual(plan.simulate(t, 2, 15.0, 30.0, 1.0), 106.0)     # 60（同時）＋レビュー 15＋段の全部の CI 30＋取り込み 1
        self.assertEqual(plan.simulate(t, 1, 15.0, 30.0, 1.0), 166.0)     # 同時 1 本なら作る時間だけ延びる（依存では延びない）


def load_tests(loader, tests, pattern):
    """この表の試験だけ（土台の E2E・Queue の試験は持ち主の表で流れる）"""
    mine = [n for n in vars(Overlap) if n.startswith("test_")]
    return loader.loadTestsFromNames([f"{Overlap.__name__}.{n}" for n in mine], sys.modules[__name__])


if __name__ == "__main__":
    unittest.main(verbosity=2)
