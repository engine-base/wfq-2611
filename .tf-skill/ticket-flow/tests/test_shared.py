#!/usr/bin/env python3
"""段の設計図を机に全部置く（scripts/shared.py・design.md「段の設計図は机に全部置く」）の試験。土台は test_e2e.py の E2E（本物の git）。

どの試験も、直す前の形（葉の作業場所＝本線＋その葉の carry: だけ・carry: の決定ログが精査の記録に入る・持ち込み直しの元が分かれ目）では赤になる。

  python3 tests/test_shared.py
"""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
from test_e2e import S, ticket  # noqa: E402
from test_returns import Returns, test_file  # noqa: E402

SHARED = 'cut:\n  shared: ["decisions.md", "answers.jsonl", "arch/er.md", "tickets/*.md"]\n'
LOG0 = "# 決定ログ\n\n## 1. はじめ\nA\n"

# Kaname の cut_take と同じ形の台本：分かれ目を元に 3 方向で写し、分かれ目に無く両方で違えば止める（K-872 で止まった形）
TAKE = """\
import re, subprocess, sys
tid, ref = sys.argv[1:3]
def show(rev, f):
    r = subprocess.run(['git', 'show', f'{rev}:{f}'], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None
md = show(ref, f'tickets/{tid}.md')
def lst(key):
    m = re.search(rf'^{key}:\\s*\\[(.*?)\\]', md, re.M)
    return [x.strip() for x in m.group(1).split(',') if x.strip()] if m else []
fork = subprocess.run(['git', 'merge-base', 'HEAD', ref], capture_output=True, text=True).stdout.strip()
for f in [f'tickets/{tid}.md', *lst('tests'), *lst('carry')]:
    base, ours, theirs = show(fork, f), show('HEAD', f), show(ref, f)
    if ours is not None and ours != theirs and base is None:
        sys.exit(f'止めた — {f} が本線と切る段の両方で新しく作られていて合わせられない')
    import pathlib
    pathlib.Path(f).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(f).write_text(theirs)
"""


def tkd(tid: str, rows: list[str], tests: list[str], deps: list[str] | None = None, carry: list[str] | None = None) -> str:
    md = ticket(tid, rows, tests, deps=deps, changes=["src/app.py" if tid == "K-131" else f"src/{tid.lower().replace('-', '')}.py"])
    return md.replace("---\n## テスト", f"carry: [{', '.join(carry)}]\n---\n## テスト", 1) if carry else md


class Shared(Returns):
    def stages(self, take: bool = False, carry: list[str] | None = None):
        """本線に決定ログ。c/S12 が §155・ER図、c/S13 が §156 を足す。K-131（S13）は K-121（S12）に依存する"""
        extra = SHARED + ("  take: 'python3 tools/take.py {ticket} {ref}'\n" if take else "")
        self.set_config(extra, {"decisions.md": LOG0, "answers.jsonl": '{"a": 0}\n', **({"tools/take.py": TAKE} if take else {})})
        r12, r13 = ["K121-API-001"], ["K131-API-001"]
        self.cut("S12", {"decisions.md": LOG0 + "\n## 155. 段12\nD-155.1 ゲスト\n", "answers.jsonl": '{"a": 0}\n{"a": 155}\n',
                         "arch/er.md": "| guest_groups |\n", "tickets/K-121.md": tkd("K-121", r12, ["tests/test_k_121.py"]),
                         "tickets/K-122.md": tkd("K-122", ["K122-API-001"], ["tests/test_k_122.py"]),
                         "tests/test_k_121.py": test_file(r12), "tests/test_k_122.py": test_file(["K122-API-001"])})
        self.cut("S13", {"decisions.md": LOG0 + "\n## 156. 段13\nD-156.1 運営\n",
                         "tickets/K-131.md": tkd("K-131", r13, ["tests/test_k_131.py"], deps=["K-121"], carry=carry),
                         "tickets/K-132.md": tkd("K-132", ["K132-API-001"], ["tests/test_k_132.py"]),
                         "tests/test_k_131.py": test_file(r13), "tests/test_k_132.py": test_file(["K132-API-001"])})
        self.flow("queue", "add", "K-121", "K-131")
        self.cut_review("K-131", "S13")

    def built(self, wt: pathlib.Path) -> None:
        self.flow("advance", "K-131", "review", cwd=wt)
        self.flow("advance", "K-131", "build", cwd=wt)
        self.commit(wt, "K-131 feat: 作る", {"src/app.py": "VALUE = 131\n"})

    # ── 1. 机には、本線にまだ入っていない全部の段の設計図を合わせて置く。チケットの md は自分の段の物と依存だけ ──
    def test_s1_desk_has_every_open_stage_design(self):
        self.stages()
        wt = self.start_cut("K-131", "S13")
        log = (wt / "decisions.md").read_text()
        for mark in ("## 1. はじめ", "D-155.1", "D-156.1"):                 # 段12 の決定（依存の先の葉が使う）も、自分の段の決定も
            self.assertIn(mark, log)
        self.assertLess(log.index("## 155."), log.index("## 156."))         # 段の順に節を並べる（重なった所は節ごとの和）
        self.assertIn('{"a": 155}', (wt / "answers.jsonl").read_text())
        self.assertEqual((wt / "arch/er.md").read_text(), "| guest_groups |\n")
        self.assertTrue((wt / "tickets/K-132.md").is_file())                # 同じ段のほかの葉のチケット
        self.assertTrue((wt / "tickets/K-121.md").is_file())                # 依存のチケット（ほかの段）
        self.assertFalse((wt / "tickets/K-122.md").exists())                # ほかの段の、依存でない葉の md は運ばない
        self.assertFalse((wt / "tests/test_k_132.py").exists())             # 試験・コードは置かない
        subj = self.git(wt, "log", "--format=%s", "-2").splitlines()
        self.assertTrue(subj[1].startswith("K-131 docs: 読むだけの写し"), subj)  # 読むだけの写しのコミット → チケットと試験のコミット
        self.built(wt)
        self.done_build("K-131", wt)                                        # 置いた設計図は changes: の外に数えない

    # ── 1b. 依存がほかの段の孫なら、その親・親の親も置く（置く集まり＝依存と親でたどって閉じた集まり。親の無い孫はプロジェクトの一覧の作り手が赤にする） ──
    def test_s1b_desk_has_parents_of_dependency_in_another_stage(self):
        self.stages()
        cwt = self.repo.parent / "cut-S12"
        par = lambda t, p: tkd(t, [], []).replace("---\n", f"---\nparent: {p}\n", 1) if p else tkd(t, [], [])  # noqa: E731
        self.commit(cwt, "K-121 docs: 孫にする", {"tickets/K-121.md": par("K-121", "K-120").replace("depends_on: []", "depends_on: [K-123]"),
                                                 "tickets/K-120.md": par("K-120", "K-12"), "tickets/K-12.md": par("K-12", None),
                                                 "tickets/K-123.md": par("K-123", "K-124"), "tickets/K-124.md": par("K-124", None)})
        wt = self.start_cut("K-131", "S13")
        for t in ("K-121", "K-120", "K-12", "K-123", "K-124"):             # 依存・その親・親の親・依存の依存・その親
            self.assertTrue((wt / f"tickets/{t}.md").is_file(), t)
        self.assertFalse((wt / "tickets/K-122.md").exists())                # たどらない葉は置かない

    # ── 1c. 置くのは自分の段とそれより前の段まで（後の段のまだ作っていない設計図は置かない）。数の無い段（PM の段）は自分の枝だけ
    #       （2026-11-26 段 PM-shard の全部の CI の前の desk が段10〜13 の切り方・決定ログを持ち込み、G40・G54・G60 が赤） ──
    def test_s1c_desk_takes_own_and_earlier_stages_only(self):
        self.set_config(SHARED, {"decisions.md": LOG0, "answers.jsonl": '{"a": 0}\n'})
        for name, n, tid in (("段9", 9, "K-901"), ("段10", 10, "K-1001"), ("PM-shard", 99, "K-1304")):
            self.cut(name, {"decisions.md": LOG0 + f"\n## {n}. {name}\nD-{n}.1\n", "answers.jsonl": f'{{"a": 0}}\n{{"a": {n}}}\n',
                            "arch/er.md": f"| t{n} |\n", f"tickets/{tid}.md": tkd(tid, [], []), f"tests/test_{n}.py": test_file([])})
            self.flow("queue", "add", tid)
        import common  # noqa: PLC0415
        import shared  # noqa: PLC0415
        import stageq  # noqa: PLC0415
        c = common.Ctx(self.repo)
        self.assertEqual(shared.sources(c, self.repo, "c/段10"), ["c/段10"])               # 前の段でも、たどらない枝は置かない（2026-11-27）
        self.assertEqual(shared.sources(c, self.repo, "c/段9"), ["c/段9"])                 # 後の段は置かない
        self.assertEqual(shared.sources(c, self.repo, "c/PM-shard"), ["c/PM-shard"])       # 数の無い段は自分の枝だけ
        for cut, have, lack in (("c/段9", ["D-9.1"], ["D-10.1", "D-99.1"]), ("c/PM-shard", ["D-99.1"], ["D-9.1", "D-10.1"]),
                                ("c/段10", ["D-10.1"], ["D-9.1", "D-99.1"])):
            sha = stageq.desk(c, [cut], self.git(self.repo, "rev-parse", c.mainline), ["K-1"])
            log, er = self.git(self.repo, "show", f"{sha}:decisions.md"), self.git(self.repo, "show", f"{sha}:arch/er.md")
            for m in have:
                self.assertIn(m, log, cut)
            for m in lack:                                                                # 和の文書も、後の段の節・行を持ち込まない
                self.assertNotIn(m, log, cut)
                self.assertNotIn(f"| t{m[2:-2]} |", er, cut)
            self.assertIn("## 1. はじめ", log)                                              # 本線の物は今まで通り
            if cut != "c/段10":
                self.assertNotIn("tickets/K-1001.md", self.git(self.repo, "ls-tree", "-r", "--name-only", sha))   # 後の段の葉の md も
        self.cut("段10", {"tickets/K-1002.md": tkd("K-1002", [], [], deps=["K-901"])})   # 段10 の葉が段9 の葉に依存すれば、段9 の設計図を置く
        self.assertEqual(shared.sources(c, self.repo, "c/段10"), ["c/段9", "c/段10"])

    # ── 2. 精査の記録は葉の物だけ：carry: に決定ログを書いた前からの葉も、決定ログが増えただけでは記録が古くならない ──
    def test_s2_review_record_ignores_design_even_if_carried(self):
        self.stages(take=True, carry=["decisions.md"])
        rec = self.state()["cut_reviews"]["K-131"]["blobs"]
        self.assertNotIn("decisions.md", rec)
        self.cut("S13", {"decisions.md": LOG0 + "\n## 156. 段13\nD-156.1 運営\nD-156.2 足した\n"})
        wt = self.start_cut("K-131", "S13")                                 # 直す前：carry: の決定ログが変わった → cut-review のやり直しで止まった
        log = (wt / "decisions.md").read_text()
        self.assertIn("D-155.1", log)                                       # 持ち込みの台本が carry: の決定ログを自分の段の版で上書きしない
        self.assertIn("D-156.2", log)
        self.assertIn("carry: [decisions.md]", (wt / "tickets/K-131.md").read_text())   # チケットは切る段の版そのもの

    # ── 3. 一度持ち込んだ葉への持ち込み直し：元は前に置いた版（分かれ目ではない）。両方で新しく作られた、で止まらない（K-872） ──
    def test_s3_retake_after_cut_fix_uses_previous_placement_as_base(self):
        self.stages(take=True)
        wt = self.start_cut("K-131", "S13")
        self.built(wt)
        self.cut("S13", {"tests/test_k_131.py": test_file(["K131-API-001"], "  # 切る段で直した")})
        self.cut_review("K-131", "S13")
        sf = self.self_report(wt)
        out = self.flow("advance", "K-131", "verify", "--self", sf, cwd=wt, ok=False)
        self.assertNotIn("両方で新しく作られ", out.stderr)
        self.assertIn("切る段でチケットか試験が変わった", out.stderr)
        self.assertIn("切る段で直した", (wt / "tests/test_k_131.py").read_text())
        self.assertEqual((wt / "src/app.py").read_text(), "VALUE = 131\n")   # 作る人の実装は残る
        self.flow("advance", "K-131", "verify", "--self", sf, cwd=wt)

    # ── 3c. 置き直しのぶつかりを手で入れた試験は、中身が切る段の版と同じなら F2（作る段で試験を変えた）に数えない（K-929・K-721） ──
    def test_s3c_hand_applied_cut_version_of_test_is_not_a_test_change(self):
        self.stages(take=True)
        wt = self.start_cut("K-131", "S13")
        self.built(wt)
        side = self.tmp / "side"                                           # 段の枝の取り込み（合わせのコミット）で、試験が切る段の前の版と違う形になった
        self.git(self.repo, "worktree", "add", "-q", "-b", "side", str(side), self.git(wt, "rev-parse", "HEAD"))
        self.commit(side, "K-131 test: 段の枝の版", {"tests/test_k_131.py": test_file(["K131-API-001"], "  # 段の枝の版")})
        self.git(wt, "merge", "-q", "--no-ff", "side", "-m", "K-131 merge: 段の枝を取り込む")
        cut_ver = test_file(["K131-API-001"], "  # 切る段で直した")
        self.cut("S13", {"tests/test_k_131.py": cut_ver})
        self.cut_review("K-131", "S13")
        sf = self.self_report(wt)
        out = self.flow("advance", "K-131", "verify", "--self", sf, cwd=wt, ok=False)
        self.assertIn("手で入れてコミット", out.stderr)
        self.commit(wt, "K-131 test: 切る段の版を手で入れた", {"tests/test_k_131.py": cut_ver})
        out = self.flow("advance", "K-131", "verify", "--self", sf, cwd=wt, ok=False)
        self.assertNotIn("試験のファイルを変えた", out.stdout + out.stderr)
        self.flow("advance", "K-131", "verify", "--self", sf, cwd=wt)      # 差分を入れた後は進む
        self.assertEqual(self.state()["tickets"]["K-131"]["stage"], "verify")

    # ── 3d. 前の形で依存の葉に重ねた葉（stack_base）も、置き直しの机は本線の上に作る（重ねた葉の古い試験が「両方で新しく作られた」にならない・K-721） ──
    def test_s3d_stacked_leaf_rebuilds_desk_on_mainline(self):
        import json  # noqa: PLC0415
        self.stages(take=True)
        wt = self.start_cut("K-131", "S13")
        self.built(wt)
        x = self.state()["tickets"]["K-131"]
        m0, cur = x["placed"]["pre"], (wt / "tests/test_k_131.py").read_text()
        dep = self.tmp / "dep"                                            # 依存の葉の枝：同じ試験（その時の切る段の版）と自分のコード
        self.git(self.repo, "worktree", "add", "-q", "-b", "t/dep", str(dep), m0)
        self.commit(dep, "K-121 feat: 依存の葉", {"src/dep.py": "DEP = 1\n", "tests/test_k_131.py": cur})
        d = self.git(dep, "rev-parse", "HEAD")
        for sha in x["placed"]["commits"]:                                  # 前の形：机をその枝の上に置いた
            self.git(dep, "cherry-pick", "--allow-empty", "--keep-redundant-commits", sha)
        self.git(wt, "merge", "-q", "--no-ff", d, "-m", "K-131 merge: 重ねた依存の葉")
        sp = self.repo / ".ticket-flow" / "state.json"
        st = json.loads(sp.read_text())
        st["tickets"]["K-131"].update(stack_base=d, stack_on="K-121", placed={**x["placed"], "pre": d, "tip": self.git(dep, "rev-parse", "HEAD")})
        sp.write_text(json.dumps(st, ensure_ascii=False))
        new = test_file(["K131-API-001"], "  # 切る段で直した")
        self.cut("S13", {"tests/test_k_131.py": new})
        self.cut_review("K-131", "S13")
        out = self.flow("advance", "K-131", "verify", "--self", self.self_report(wt), cwd=wt, ok=False)
        self.assertNotIn("両方で新しく作られ", out.stdout + out.stderr)
        self.assertIn("切る段でチケットか試験が変わった", out.stderr)
        self.assertEqual((wt / "tests/test_k_131.py").read_text(), new)
        self.assertEqual((wt / "src/dep.py").read_text(), "DEP = 1\n")       # 重ねた依存の葉の物は消さない

    # ── 3b. 前に置いた版に無い物は、切る段の版が正（K-926：葉にほかの葉の版が入っていても、両方で新しく作られた、で止めない） ──
    def test_s3b_retake_of_file_missing_from_previous_placement_takes_cut_version(self):
        self.stages(take=True)
        wt = self.start_cut("K-131", "S13")
        self.built(wt)
        side = self.tmp / "side"                                             # 別の葉の版が合わせで入った（K-711 の版）
        self.git(self.repo, "worktree", "add", "-q", "-b", "side", str(side), "work")
        self.commit(side, "K-711 test: 前からの試験", {"tests/test_old.py": "def test_x():\n    assert 1  # 別の葉の版\n"})
        self.git(wt, "merge", "-q", "--no-edit", "side")
        md = tkd("K-131", ["K131-API-001"], ["tests/test_k_131.py"], deps=["K-121"], carry=["tests/test_old.py"])
        self.cut("S13", {"tickets/K-131.md": md, "tests/test_old.py": "def test_x():\n    assert True  # 切る段の版\n"})
        self.cut_review("K-131", "S13")
        out = self.flow("advance", "K-131", "verify", "--self", self.self_report(wt), cwd=wt, ok=False)
        self.assertNotIn("ぶつかる", out.stderr)
        self.assertIn("切る段でチケットか試験が変わった", out.stderr)
        self.assertIn("切る段の版", (wt / "tests/test_old.py").read_text())

    # ── 4. 始めた後、実装済みにするときに段の設計図は置かない（start だけが置き、その後は段の枝の取り込みで来る・K-709・K-771・K-911） ──
    def test_s4_design_change_after_start_is_not_placed(self):
        self.stages()
        wt = self.start_cut("K-131", "S13")
        self.built(wt)
        head = self.git(wt, "rev-parse", "HEAD")
        self.cut("S12", {"decisions.md": LOG0 + "\n## 155. 段12\nD-155.1 ゲスト\nD-155.2 後から\n"})
        self.flow("advance", "K-131", "verify", "--self", self.self_report(wt), cwd=wt)
        self.assertNotIn("D-155.2", (wt / "decisions.md").read_text())
        self.assertEqual(self.git(wt, "rev-parse", "HEAD"), head)            # 机にコミットを足さない
        self.assertEqual(self.state()["tickets"]["K-131"]["stage"], "verify")

    # ── 4b. その葉の物を持ち込み直しても、段の枝で進んだほかの葉の md・ER図の行は消さない・古い版に戻さない（K-709・K-771） ──
    def test_s4b_retake_touches_only_the_leafs_own_files(self):
        self.stages()
        wt = self.start_cut("K-131", "S13")
        self.built(wt)
        other = (wt / "tickets/K-132.md").read_text().replace("## テスト", "段の枝で進んだ行\n\n## テスト", 1)
        er = "| guest_groups |\n| hosts |\n| guests |\n"
        side = self.tmp / "side"                                           # 段の枝（i/段N）で進んだ設計図を取り込んだ形
        self.git(self.repo, "worktree", "add", "-q", "-b", "side", str(side), self.git(wt, "rev-parse", "HEAD"))
        self.commit(side, "K-132 docs: 段の枝で進んだ", {"tickets/K-132.md": other, "arch/er.md": er})
        self.git(wt, "merge", "-q", "--no-ff", "side", "-m", "K-131 merge: 段の枝を取り込む")
        self.cut("S12", {"arch/er.md": "| guest_groups |\n| hosts |\n"})   # 切る段の版は段の枝より古い
        self.cut("S13", {"tests/test_k_131.py": test_file(["K131-API-001"], "  # 切る段で直した")})
        self.cut_review("K-131", "S13")
        sf = self.self_report(wt)
        out = self.flow("advance", "K-131", "verify", "--self", sf, cwd=wt, ok=False)
        self.assertIn("切る段でチケットか試験が変わった", out.stderr)
        self.assertIn("切る段で直した", (wt / "tests/test_k_131.py").read_text())
        self.assertEqual((wt / "tickets/K-132.md").read_text(), other)
        self.assertEqual((wt / "arch/er.md").read_text(), er)
        self.assertEqual(self.git(wt, "show", "--name-only", "--format=", "HEAD").split(), ["tests/test_k_131.py"])
        self.flow("advance", "K-131", "verify", "--self", sf, cwd=wt)

    # ── 4c. 作る段に入った後に試験が変わっても、中身が切る段の枝の今の版と同じなら止めない。違う版なら止める（K-709 の k709-settings-fields） ──
    def test_s4c_test_equal_to_cut_branch_is_not_a_test_change(self):
        self.stages()
        wt = self.start_cut("K-131", "S13")
        self.built(wt)
        cut_ver = test_file(["K131-API-001"], "  # 切る段の今の版")
        self.cut("S13", {"tests/test_k_131.py": cut_ver})
        sf = self.self_report(wt)
        self.commit(wt, "K-131 test: 作る人が書いた版", {"tests/test_k_131.py": test_file(["K131-API-001"], "  # 作る人の版")})
        out = self.flow("advance", "K-131", "verify", "--self", sf, cwd=wt, ok=False)
        self.assertIn("試験のファイルを変えた", out.stderr)
        self.commit(wt, "K-131 test: 切る段の版に戻す", {"tests/test_k_131.py": cut_ver})
        self.flow("advance", "K-131", "verify", "--self", sf, cwd=wt)
        self.assertEqual(self.state()["tickets"]["K-131"]["stage"], "verify")

    # ── 5. 範囲の設定が無いのを黙って緑にしない ──
    def test_s5_setup_check_requires_shared(self):
        out = self.sh([sys.executable, str(S / "setup.py"), "check", "--root", str(self.repo), "--no-runner"], ok=False)
        self.assertIn("cut.shared", out.stdout + out.stderr)
        self.set_config('cut:\n  shared: ["src/**"]\n')
        out = self.sh([sys.executable, str(S / "setup.py"), "check", "--root", str(self.repo), "--no-runner"], ok=False)
        self.assertIn("フォルダ丸ごと", out.stdout + out.stderr)


class MergeText(unittest.TestCase):
    """1 つの規則 merge_text：葉ごとに違う時に置いた設計図を、段の枝で止めずに合わせる"""

    def setUp(self):
        import shared  # noqa: PLC0415
        self.m = shared.merge_text

    def test_m1_two_snapshots_of_a_growing_log_take_the_newer(self):
        base, old, new = b"a\n", b"a\nb\n", b"a\nb\nc\n"
        self.assertEqual(self.m(base, old, new, path="d.md"), (new, "older"))
        self.assertEqual(self.m(base, new, old, path="d.md"), (new, "older"))

    def test_m2_sections_from_two_stages_are_both_kept_once(self):
        base = b"# log\n## 1\nA\n"
        a, b = base + b"## 155\nX\n", base + b"## 155\nX\n## 156\nY\n"
        c = base + b"## 154\nZ\n"
        out, how = self.m(base, b, c, path="d.md")
        self.assertEqual(out.count(b"## 155"), 1)
        self.assertIn(b"## 154\nZ\n", out)
        self.assertIn(b"## 156\nY\n", out)
        out2, _ = self.m(base, a, b, path="d.md")
        self.assertEqual(out2, b)

    def test_m4_union_drops_the_old_line_one_side_rewrote(self):
        base = b"# er\n| t | a |\n| u | x |\n"
        ours, theirs = b"# er\n| t | a b |\n| u | x |\n", b"# er\n| t | a |\n| u | y |\n"   # 同じ節の隣の行を両方で変えた
        out, _how = self.m(base, ours, theirs, path="er.md")
        self.assertEqual(out.count(b"| t |"), 1)                            # 古い行と新しい行が両方残らない（K-924 の ticket_handovers）
        self.assertIn(b"| t | a b |", out)

    def test_m3_outside_the_design_a_clash_stays_a_clash(self):
        self.assertEqual(self.m(b"a\n", b"b\n", b"c\n", fallback=False)[1], "clash")


class Desk(Shared):
    """段の全部の CI の前の置き直し（stageq.desk → shared.place）：2026-11-27 段9 の実測。どれも直す前の形では赤"""

    def staged(self, wt: pathlib.Path) -> str:
        """K-131 を作る段で直し（チケットの md の頭の欄を作る段のレビューで直した形）、段の枝に入れたことにする。直した先頭を返す"""
        self.built(wt)
        md = (wt / "tickets/K-131.md").read_text()
        self.commit(wt, "K-131 fix: レビューの指摘で頭の欄を直す", {"tickets/K-131.md": md.replace("---\n## テスト", "gate: C1\n---\n## テスト", 1)})
        import common  # noqa: PLC0415
        head = self.git(wt, "rev-parse", "HEAD")
        with common.Ctx(self.repo).locked() as st:
            st["tickets"]["K-131"]["staged"] = {"branch": "i/S13", "cut": "c/S13", "sha": head, "leaf": head, "at": "t"}
        return head

    # ── 1. 入った葉のチケットの md は作る段の版のまま（切る段の古い版で上書きしない）。入っていない葉・親は切る段の版 ──
    def test_d1_landed_leaf_md_keeps_build_version(self):
        self.stages()
        wt = self.start_cut("K-131", "S13")
        head = self.staged(wt)
        self.cut("S13", {"tickets/K-132.md": tkd("K-132", ["K132-API-001", "K132-API-002"], ["tests/test_k_132.py"])})
        import common  # noqa: PLC0415
        import stageq  # noqa: PLC0415
        c = common.Ctx(self.repo)
        sha = stageq.desk(c, ["c/S13"], head, ["K-131"])
        self.assertIn("gate: C1", self.git(self.repo, "show", f"{sha}:tickets/K-131.md"))       # 直す前：関門の宣言が消えた
        self.assertIn("K132-API-002", self.git(self.repo, "show", f"{sha}:tickets/K-132.md"))    # まだ入っていない葉は切る段の今の版

    # ── 3. 置く決定が引く答えが記録に無ければ控えから足す。控えにも無ければ置かずに止めて一覧を出す ──
    def answers(self, ref: str, backup: str | None):
        extra = SHARED + '  answers: {file: answers.jsonl, ref: "answer=([0-9a-f]{6})", backup: .ticket-flow/answers.backup.jsonl}\n'
        self.set_config(extra, {"decisions.md": LOG0, "answers.jsonl": '{"id": "000000"}\n'})
        if backup:
            (self.repo / ".ticket-flow").mkdir(exist_ok=True)
            (self.repo / ".ticket-flow/answers.backup.jsonl").write_text(backup)
        self.cut("S13", {"decisions.md": LOG0 + f"\n## 156. 段13\nD-156.1 運営（answer={ref}）\n",
                         "tickets/K-131.md": tkd("K-131", ["K131-API-001"], ["tests/test_k_131.py"]),
                         "tests/test_k_131.py": test_file(["K131-API-001"])})
        self.flow("queue", "add", "K-131")
        self.cut_review("K-131", "S13")

    def test_d3_answer_of_placed_decision_is_added_from_backup(self):
        self.answers("abc123", '{"id": "abc123", "q": "決める人の答え"}\n{"id": "fff999"}\n')
        wt = self.start_cut("K-131", "S13")
        rec = (wt / "answers.jsonl").read_text()
        self.assertIn('"abc123"', rec)                     # 直す前：決定だけが入り、答えとの結びつきが赤
        self.assertNotIn("fff999", rec)                    # 足すのは引かれた答えだけ
        self.assertIn('"000000"', rec)

    def test_d3b_missing_answer_stops_before_placing(self):
        self.answers("abc123", '{"id": "fff999"}\n')
        out = self.start_cut("K-131", "S13", ok=False)
        self.assertIn("abc123", out.stderr + out.stdout)
        import common  # noqa: PLC0415
        import shared  # noqa: PLC0415
        cfg = {**common.Ctx(self.repo).cfg}
        self.assertEqual(shared.problems({**cfg, "cut": {"shared": ["a.md"]}})[-1][:11], "cut.answers")   # 書くまで setup check が赤

    # ── 4. 置いた後に生成物を作り直してから CI に出す。作り直しが落ちたら出さずに止める ──
    def test_d4_desk_regenerates_and_stops_when_regen_fails(self):
        self.stages()
        regen = "import pathlib\npathlib.Path('gen.txt').write_text(str(pathlib.Path('decisions.md').read_text().count('##')))\n"
        self.set_config(SHARED + "catch_up:\n  regen: python3 tools/regen.py\n", {"gen.txt": "1", "tools/regen.py": regen})
        wt = self.start_cut("K-131", "S13")
        head = self.staged(wt)
        self.cut("S13", {"decisions.md": LOG0 + "\n## 156. 段13\nD-156.1 運営\n\n## 157. 足した\nD-157.1\n"})
        import common  # noqa: PLC0415
        import stageq  # noqa: PLC0415
        c = common.Ctx(self.repo)
        sha = stageq.desk(c, ["c/S13"], head, ["K-131"])
        log = self.git(self.repo, "show", f"{sha}:decisions.md")
        self.assertIn("D-157.1", log)
        self.assertEqual(self.git(self.repo, "show", f"{sha}:gen.txt"), str(log.count("##")))    # 直す前：生成物が古いまま
        c.cfg["catch_up"]["regen"] = ["python3 tools/regen.py", "exit 3"]                 # 命令の並びも 1 つずつ流し、落ちたら止める
        with self.assertRaises(common.FlowError) as e:
            stageq.desk(c, ["c/S13"], head, ["K-131"])
        self.assertIn("exit 3", str(e.exception))


class StageMerge(Shared):
    """段の枝で：違う時に始めた 2 本の葉の設計図はぶつからず、段の全部の CI の前に切る段の今の版に寄る"""

    def test_g1_catch_up_merges_design_of_two_leaves(self):
        self.stages()
        wt = self.start_cut("K-131", "S13")
        self.cut("S13", {"decisions.md": LOG0 + "\n## 156. 段13\nD-156.1 運営\nD-156.9 後\n",
                         "tickets/K-133.md": tkd("K-133", ["K133-API-001"], ["tests/test_k_133.py"]),
                         "tests/test_k_133.py": test_file(["K133-API-001"])})
        self.flow("queue", "add", "K-133")
        self.cut_review("K-133", "S13")
        wt2 = self.start_cut("K-133", "S13")
        import common  # noqa: PLC0415
        import merge as merge_mod  # noqa: PLC0415
        c = common.Ctx(self.repo)
        tmp = self.tmp / "m"
        self.git(self.repo, "worktree", "add", "-q", "--detach", str(tmp), self.git(wt, "rev-parse", "HEAD"))
        os.environ.pop("GH_REPO", None)
        merge_mod.catch_up(c, "K-131", tmp, self.git(wt2, "rev-parse", "HEAD"), label="t")   # 直す前：decisions.md がぶつかって止まった
        log = (tmp / "decisions.md").read_text()
        self.assertEqual(log.count("## 156."), 1)
        self.assertIn("D-156.9", log)
        self.assertIn("D-155.1", log)


def load_tests(loader, tests, pattern):   # 土台の Returns・E2E の試験は流し直さない
    mod = sys.modules[__name__]
    names = [f"Shared.{n}" for n in dir(Shared) if n.startswith("test_s")] + [f"MergeText.{n}" for n in dir(MergeText) if n.startswith("test_m")] \
        + [f"StageMerge.{n}" for n in dir(StageMerge) if n.startswith("test_g")] + [f"Desk.{n}" for n in dir(Desk) if n.startswith("test_d")]
    return loader.loadTestsFromNames(names, mod)


if __name__ == "__main__":
    unittest.main(verbosity=2)
