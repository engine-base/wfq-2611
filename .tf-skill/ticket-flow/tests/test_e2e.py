#!/usr/bin/env python3
"""ticket-flow の通しの試験：本物の git の上で、1 本のチケットを書く → 精査 → 作る → レビュー → 段の枝 → 段の全部の CI → 本線 まで通す。

GitHub は作り物（tests/fake_gh.py）。push の先は手元の空のリポジトリ（bare）。CI の記録は JUnit XML。
軸（references/design.md）を 1 つずつ、止まるべき時に止まり、通るべき時に通ることで確かめる。

  python3 tests/test_e2e.py
"""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import site
import subprocess
import sys
import tempfile
import re
import unittest

SKILL = pathlib.Path(__file__).resolve().parent.parent
S = SKILL / "scripts"
H = SKILL / "hooks"
FAKE_GH = pathlib.Path(__file__).resolve().parent / "fake_gh.py"

CONFIG = """\
mainline: work
disk_min_gb: 1   # 試験の台の空きに左右されない（下限の試験は local.yaml で上げる）
remote: origin
remote_mainline: main
wip: 2
tickets: {dir: tickets, file: "{id}.md"}
ci: {workflow: ci.yml, artifact: junit}
stage: {staging: none, pm_stage: PM}
notices:
  write: ["python3 tools/lint.py"]
  build: ["python3 tools/lint.py"]
rules_off:   # 流れの試験の作り物のチケットは決まりの欄を持たない（決まりの検査は test_rules.py が当てる）
  R-007: 流れの試験の台では runner まで流す setup.py check をしない
  R-208: 流れの試験はスキルの試験を流している最中
  R-054: 作り物のチケットは速さの表を持たない
  R-095: 作り物のチケットは分類を持たない
  R-101: 作り物のチケットは担当を持たない
  R-106: 作り物のチケットは見込みを持たない
  R-117: 作り物のチケットは聞くことの節を持たない
  R-120: 作り物のチケットは G の判定を持たない
  R-132: 作り物の画面の試験は溢れを測らない
  R-142: 作り物のチケットは flow.json を持たない
  R-205: 作り物のチケットは試験の規模を表面積から出さない
  R-021: 流れの試験は、葉が本線・ほかの葉を取り込んだ形を機械がどう扱うかも確かめる（取り込みを止める検査は test_rules.py）
  R-107: 作り物のチケットの検索の囲みは、流れの試験の途中の枝で数を合わせていない（数え直しは test_rules.py）
  R-004: answer=0123456789ab 流れの試験の作り物の workflow は範囲の回を持たない（範囲の回は試験 4s3b が設定して見る）
  R-016: answer=0123456789ab 作り物の台に重い組は無い（重さは設定した試験が見る）
  R-032: answer=0123456789ab 作り物の記録に必ず在る部分は無い（設定した試験が見る）
  R-039: answer=0123456789ab 作り物の台に範囲の道具は無い（設定した試験が見る）
  R-040: answer=0123456789ab 作り物の台に前からの試験の道具は無い（設定した試験が見る）
  R-041: answer=0123456789ab 作り物の台に本物の DB は無い（設定した試験が見る）
  R-228: answer=0123456789ab 作り物の葉に持ち主の欄は無い（設定した試験が見る）
  R-229: answer=0123456789ab 作り物の台に作り手は無い（設定した試験が見る）
  R-230: answer=0123456789ab 作り物の台に写しの検査は無い（設定した試験が見る）
  R-231: answer=0123456789ab 作り物の台に依存は無い（設定した試験が見る）
  R-232: answer=0123456789ab 作り物の台に型と整形の道具は無い（設定した試験が見る）
  R-235: answer=0123456789ab 作り物の台に試験の形の検査は無い（設定した試験が見る）
  R-236: answer=0123456789ab 作り物の台に型の検査は無い（設定した試験が見る）
  R-250: answer=0123456789ab 作り物の台に重い確かめは無い
"""


def ticket(tid: str, rows: list[str], tests: list[str] | None, deps: list[str] | None = None, changes: list[str] | None = None,
           parent: str | None = None) -> str:
    head = ["---", f"id: {tid}"] + ([f"parent: {parent}"] if parent else [])
    if tests is not None:
        head.append(f"tests: [{', '.join(tests)}]")
    head.append(f"changes: [{', '.join(changes or ['src/app.py'])}]")
    head.append(f"depends_on: [{', '.join(deps or [])}]")
    head += ["---", "## テスト仕様", "| 行 | 期待結果 |", "|---|---|"] + [f"| {r} | 動く |" for r in rows]
    return "\n".join(head) + "\n"


class E2E(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="tf-e2e-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.remote = self.tmp / "remote.git"
        self.run_ok(["git", "init", "-q", "--bare", "-b", "main", str(self.remote)])
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.fake_state = self.tmp / "fake-gh"
        self.fake_state.mkdir()
        bindir = self.tmp / "bin"
        bindir.mkdir()
        (bindir / "gh").write_text(f"#!/bin/sh\nexec {sys.executable} {FAKE_GH} \"$@\"\n")
        (bindir / "gh").chmod(0o755)
        (bindir / "gitleaks").write_text('#!/bin/sh\ntest ! -e "$FAKE_GH_DIR/leak" || { echo "leak found"; exit 1; }\n')   # 上げる前の秘密の検査（作り物）
        (bindir / "gitleaks").chmod(0o755)
        self.env = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}", "FAKE_GH_DIR": str(self.fake_state),
                    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
                    "TICKET_FLOW_CI_POLL": "0", "TICKET_FLOW_MAX_LOAD": "100000",
                    "TICKET_FLOW_USER_SETTINGS": str(self.tmp / "user-settings.json"),   # 本物の ~/.claude/settings.json を触らない
                    # HOME を仮の場所に替える試験でも、ユーザーの場所に入れた部品（PyYAML など）が見えるように固定する
                    "PYTHONUSERBASE": os.environ.get("PYTHONUSERBASE") or site.getuserbase()}
        self.env.pop("TICKET_FLOW_MERGE", None)
        r = self.repo
        self.git(r, "init", "-q", "-b", "work")
        self.write(r, {"ticket-flow.yaml": CONFIG, "src/app.py": "VALUE = 1\n", "tools/lint.py": "print('lint ok')\n",
                       ".gitignore": ".ticket-flow/\n.worktrees/\n.ticket-flow-out/\n"})
        self.git(r, "add", "-A")
        self.git(r, "commit", "-qm", "chore: 土台")
        self.git(r, "remote", "add", "origin", str(self.remote))
        self.git(r, "push", "-q", "origin", "work:main")
        self.run_ok([sys.executable, str(S / "setup.py"), "install-hooks", "--root", str(r)], cwd=r)

    # ── 道具 ──
    def sh(self, cmd, cwd=None, ok=True):
        p = subprocess.run(cmd, cwd=cwd or getattr(self, "repo", self.tmp), env=getattr(self, "env", os.environ), capture_output=True, text=True, encoding="utf-8", errors="replace")
        if ok:
            self.assertEqual(p.returncode, 0, f"{cmd}\n{p.stdout}\n{p.stderr}")
        return p

    def run_ok(self, cmd, cwd=None):
        return self.sh(cmd, cwd=cwd)

    def git(self, root, *a):
        return self.sh(["git", "-C", str(root), *a]).stdout.strip()

    def write(self, root, files: dict):
        for k, v in files.items():
            p = pathlib.Path(root, k)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(v, encoding="utf-8")

    def flow(self, *a, cwd=None, ok=True):
        return self.sh([sys.executable, str(S / "flow.py"), *a], cwd=cwd, ok=ok)

    def ci(self, *a, cwd=None, ok=True):
        return self.sh([sys.executable, str(S / "ci.py"), *a], cwd=cwd, ok=ok)

    auto_human = True   # 人が通す確認（必ず通す）を、試験では決める人が OK を付けた表として先に置く。表を見る試験は False にする

    def human_ok(self, names=None):
        """段ごとの人が通す確認の表を、全部 OK で置く（無い段だけ）"""
        sp = self.repo / ".ticket-flow" / "state.json"
        st = json.loads(sp.read_text()) if sp.is_file() else {}
        cuts = {"PM"} | set(names or [])
        for x in (st.get("tickets") or {}).values():
            for k in (x.get("cut"), x.get("stage_cut"), (x.get("staged") or {}).get("cut")):
                if k:
                    cuts.add(k[2:] if k.startswith("c/") else k)
        for n in cuts:
            t = self.repo / ".ticket-flow" / "human" / f"{n}.md"
            if not t.is_file():
                t.parent.mkdir(parents=True, exist_ok=True)
                t.write_text("| ID | 流れ | 手順 | 期待 | 結果 | メモ |\n|---|---|---|---|---|---|\n"
                             "| F-01 | 登録 | 画面で登録を押す | 登録できたと出る | OK | |\n")

    def merge(self, *a, ok=True):
        """取り込み（merge.py --queue）：段の枝に入れ、段の葉がそろえば段の全部の CI 1 回で本線へ。葉の番号は読むだけ（名前のため）"""
        if self.auto_human:
            self.human_ok()
        return self.sh([sys.executable, str(S / "merge.py"), "--queue"], ok=ok)

    def self_report(self, wt: pathlib.Path, name: str = "self.md") -> str:
        """作り手の報告（roles.md の作る人の型：行・決定・検査）"""
        p = wt / ".ticket-flow-out" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("- 行: 行は全部試験に当てて作った\n- 決定: チケットの決定どおりに作った\n- 検査: 整形と型だけを流した\n", encoding="utf-8")
        return str(p)

    def done_build(self, tid: str, wt: pathlib.Path, ok: bool = True):
        """実装済みにする（作り手の報告を記録して verify へ・CI は待たない）"""
        return self.flow("advance", tid, "verify", "--self", self.self_report(wt), cwd=wt, ok=ok)

    def report(self, path: pathlib.Path, verdict: str = "合格") -> str:
        path.parent.mkdir(parents=True, exist_ok=True)
        head = subprocess.run(["git", "-C", str(path.parent), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        path.write_text(f"判定: {verdict}\n" + (f"対象: - 先頭 {head}\n" if head else "")   # Q の型：読んだ版（合格も差し戻しも）
                        + ("\n## 指摘\n- src/app.py:1 直す — 直す所: このチケット\n" if verdict != "合格" and head else "指摘: なし\n"), encoding="utf-8")
        return str(path)

    def cut_report(self, path: pathlib.Path, cut: str, tid: str, verdict: str = "合格") -> str:
        """切る段の精査の報告：対象と「## 見た行」（切る段の枝のチケットの行 ID を全部）"""
        md = subprocess.run(["git", "-C", str(self.repo), "show", f"{cut}:tickets/{tid}.md"], capture_output=True, text=True).stdout
        rows = sorted(set(re.findall(r"\b[A-Za-z]\w*-[A-Z]+-\d+\b", md)))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"判定: {verdict}\n対象: {tid}\n\n## 見た行\n" + "\n".join(f"- {r}" for r in rows)
                        + ("\n\n## 指摘\n- F1: src/app.py:1 直す\n" if verdict != "合格" else "\n"), encoding="utf-8")
        return str(path)

    def dispatches(self) -> list[dict]:
        f = self.fake_state / "dispatches.jsonl"
        return [json.loads(l) for l in f.read_text().splitlines()] if f.exists() else []

    def new_ticket(self, tid: str, rows=None, tests=True, deps=None, parent=None, extra=None):
        """列に入れて始め、作業場所に チケット と 試験 を書いて試験を先にコミットする（write 段の終わりまで）"""
        rows = rows or [f"{tid.replace('-', '')}-API-001"]
        self.flow("queue", "add", tid)
        out = self.flow("start", tid).stdout
        wt = pathlib.Path(out.strip().splitlines()[-1].split("：", 1)[-1].strip())
        self.assertTrue(wt.is_dir(), out)
        tpath = f"tests/test_{tid.replace('-', '_').lower()}.py"
        self.write(wt, {**(extra or {}), f"tickets/{tid}.md": ticket(tid, rows, [tpath] if tests else None, deps, parent=parent),
                        tpath: "".join(f"def test_{r.replace('-', '_')}():\n    assert True  # {r}\n" for r in rows)})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", f"{tid} test: チケットと試験")
        return wt

    def to_build(self, tid, wt):
        self.flow("advance", tid, "review", cwd=wt)
        self.flow("advance", tid, "build", "--report", self.report(wt / ".ticket-flow-out" / "R.md"), cwd=wt)

    def implement(self, wt, tid, value="2"):
        self.write(wt, {"src/app.py": f"VALUE = {value}\n"})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", f"{tid} feat: 作る")

    # ── 1 本を最初から最後まで ──
    def test_01_one_ticket_through(self):
        wt = self.new_ticket("K-1")
        self.to_build("K-1", wt)
        self.implement(wt, "K-1")
        self.done_build("K-1", wt)                                        # 実装済み：CI を待たずに verify へ
        self.assertEqual(self.dispatches(), [])                           # 葉の CI は出ない
        self.flow("advance", "K-1", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q.md"), cwd=wt)
        self.merge("K-1")
        st = json.loads((self.repo / ".ticket-flow" / "state.json").read_text())
        self.assertEqual(st["tickets"]["K-1"]["stage"], "done")
        leaf = self.git(self.repo, "rev-parse", "t/K-1^{tree}")
        self.assertEqual(self.git(self.repo, "rev-parse", "work^{tree}"), leaf)   # 葉の持ち物が 1 つのコミットで入る（中身は葉と同じ）
        self.assertEqual(self.git(self.remote, "rev-parse", "main"), self.git(self.repo, "rev-parse", "work"))  # GitHub に上がった
        self.assertFalse(wt.exists())                                     # done の葉の作業場所は機械が消す（枝 t/K-1 は残す）
        self.assertEqual([d["scope"] for d in self.dispatches()], ["full"])                             # CI は段の全部の 1 回だけ
        rep = self.flow("report").stdout
        for stage in ("write", "review", "build", "verify", "merge"):
            self.assertIn(stage, rep)

    def test_01b_done_worktree_kept_and_pm_called_when_not_clean(self):
        """消せない作業場所（コミットしていないファイルがある）は消さず、PM に 1 行知らせる"""
        wt = self.new_ticket("K-1")
        self.to_build("K-1", wt)
        self.implement(wt, "K-1")
        self.done_build("K-1", wt)
        self.flow("advance", "K-1", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q.md"), cwd=wt)
        self.write(wt, {"notes/memo.txt": "残したい物\n"})                  # 版に入れていないファイル
        out = self.merge("K-1").stdout
        st = json.loads((self.repo / ".ticket-flow" / "state.json").read_text())
        self.assertEqual(st["tickets"]["K-1"]["stage"], "done")
        self.assertTrue((wt / "notes" / "memo.txt").is_file())              # 消していない
        self.assertIn("K-1 は done だが作業場所を消せなかった", out)
        calls = (self.repo / ".ticket-flow" / "pm-call.jsonl").read_text(encoding="utf-8")
        self.assertIn("worktree:K-1", calls)

    def test_01c_low_disk_stops_next_and_start_before_taking(self):
        """空き容量が下限（disk_min_gb）を下回れば、next も start も葉を取らずに止まり PM を呼ぶ（3 でない値で終わる）"""
        r = self.repo
        (r / ".ticket-flow").mkdir(exist_ok=True)
        (r / ".ticket-flow" / "local.yaml").write_text("disk_min_gb: 100000000\n")
        self.flow("queue", "add", "K-1")
        for cmd in (("start", "K-1"), ("next", "--by", "TS-a")):
            p = self.flow(*cmd, ok=False)
            self.assertNotIn(p.returncode, (0, 3), p.stderr)
            self.assertIn("空き容量", p.stderr)
        st = json.loads((r / ".ticket-flow" / "state.json").read_text())
        self.assertEqual(st["queue"], ["K-1"])                              # 取っていない
        self.assertNotIn("K-1", st.get("tickets") or {})
        self.assertFalse((r / ".worktrees" / "K-1").exists())
        self.assertIn("disk:", (r / ".ticket-flow" / "pm-call.jsonl").read_text(encoding="utf-8"))

    # ── F1 チケットの形 ──
    def test_02_ticket_without_tests_field_cannot_go_to_review(self):
        wt = self.new_ticket("K-2", tests=False)
        out = self.flow("advance", "K-2", "review", cwd=wt, ok=False)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("tests", out.stderr)

    def test_03_tests_must_be_committed_before_review(self):
        self.flow("queue", "add", "K-3")
        wt = pathlib.Path(self.flow("start", "K-3").stdout.strip().splitlines()[-1].split("：", 1)[-1].strip())
        self.write(wt, {"tickets/K-3.md": ticket("K-3", ["K3-API-001"], ["tests/test_k3.py"])})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", "K-3 docs: チケットだけ")
        out = self.flow("advance", "K-3", "review", cwd=wt, ok=False)
        self.assertIn("tests/test_k3.py", out.stderr)                    # 書くと言った試験がコミットに無い

    # ── A1 試験を実装中に変えない ──
    def test_04_hook_blocks_test_edit_during_build_and_merge_catches_it(self):
        wt = self.new_ticket("K-4")
        tfile = str(wt / "tests" / "test_k_4.py")
        hook = lambda: subprocess.run([sys.executable, str(H / "tests_lock.py")], cwd=wt, env=self.env, capture_output=True,
                                      text=True, input=json.dumps({"tool_name": "Edit", "tool_input": {"file_path": tfile},
                                                                   "cwd": str(wt)}))
        self.assertEqual(hook().returncode, 0, "書く段では試験を直してよい")
        self.to_build("K-4", wt)
        self.assertEqual(hook().returncode, 2, "作る段では試験を書き換えさせない")
        # フックを通らずに書き換えても、実装済みにする前に止まる（F2 は作る段の間も・段の枝に入れるときと同じ検査）
        self.write(wt, {"tests/test_k_4.py": "def test_K4_API_001():\n    pass  # K4-API-001 弱めた\n"})
        self.implement(wt, "K-4")
        out = self.done_build("K-4", wt, ok=False)
        self.assertIn("tests/test_k_4.py", out.stderr)
        self.assertNotEqual(self.git(self.repo, "rev-parse", "work"), self.git(wt, "rev-parse", "HEAD"))

    # ── A2 できたは CI の記録だけ ──
    def through_to_merge(self, tid: str, wt: pathlib.Path, value: str = "2") -> None:
        self.to_build(tid, wt)
        self.implement(wt, tid, value)
        self.done_build(tid, wt)
        self.flow("advance", tid, "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q.md"), cwd=wt)

    def test_05_red_row_in_stage_ci_sends_only_that_leaf_back(self):
        wt = self.new_ticket("K-5", rows=["K5-API-001", "K5-API-002"])
        self.through_to_merge("K-5", wt)
        (self.fake_state / "fail_rows").write_text("K5-API-002\n")
        main0 = self.git(self.repo, "rev-parse", "work")
        out = self.merge("K-5", ok=False)
        self.assertIn("K-5 を作る段に戻した", out.stdout)
        st = json.loads((self.repo / ".ticket-flow" / "state.json").read_text())["tickets"]["K-5"]
        self.assertEqual(st["stage"], "build")
        self.assertIn("K5-API-002", st["history"][-1]["note"])
        self.assertNotIn("K5-API-001", st["history"][-1]["note"])                 # 緑の行は赤に数えない
        self.assertEqual(self.git(self.repo, "rev-parse", "work"), main0)         # 本線は動かない
    def test_06_row_not_in_record_is_red(self):
        wt = self.new_ticket("K-6", rows=["K6-API-001", "K6-API-002"])
        self.through_to_merge("K-6", wt)
        (self.fake_state / "missing_rows").write_text("K6-API-001\n")
        self.merge("K-6", ok=False)
        note = json.loads((self.repo / ".ticket-flow" / "state.json").read_text())["tickets"]["K-6"]["history"][-1]["note"]
        self.assertIn("K6-API-001：流れていない", note)

    def test_06b_no_record_calls_pm_and_keeps_leaf(self):
        """記録が取れない（testcase 0・取り寄せの失敗）：葉は戻さず、段の CI の回の失敗として PM と段リーダーを呼ぶ。記録は書かない"""
        wt = self.new_ticket("K-16", rows=["K16-API-001"])
        self.through_to_merge("K-16", wt)
        (self.fake_state / "missing_rows").write_text("K16-API-001\n")             # testcase が 1 つも出ない
        out = self.merge("K-16", ok=False)
        st = json.loads((self.repo / ".ticket-flow" / "state.json").read_text())
        self.assertEqual(st["tickets"]["K-16"]["stage"], "merge")                  # 作る人には直せないので戻さない
        self.assertIn("記録が取れない", out.stdout)
        self.assertEqual(list((self.repo / ".ticket-flow" / "ci").glob("full-*.json")), [])   # 直したら同じ木で流し直せる
        calls = (self.repo / ".ticket-flow" / "pm-call.jsonl").read_text(encoding="utf-8")
        self.assertIn('"key": "stage:c/PM"', calls)                                # 段の CI の回の失敗として呼ぶ
        self.assertIn("記録が取れない", calls)

    # ── A4 チケットの CI はチケットの範囲だけ・同じ木は使い回す・全部は full だけ ──
    def test_07_no_leaf_ci_and_one_full_ci_per_stage(self):
        wt = self.new_ticket("K-7")
        self.through_to_merge("K-7", wt)
        self.assertEqual(self.dispatches(), [])                           # 葉ごとの CI は出ない
        self.assertNotEqual(self.ci("ticket", "K-7", cwd=wt, ok=False).returncode, 0)   # 葉の CI の口は無い
        self.merge("K-7")
        d = self.dispatches()
        self.assertEqual([x["scope"] for x in d], ["full"])
        self.assertTrue(d[0]["ref"].startswith("i/PM-"), d)                # 段の枝（--cut なしで依存する葉もいない葉は PM の段）
        self.merge("K-7")
        self.assertEqual(len(self.dispatches()), 1)                       # 流し直さない

    # ── F4 依存・本線の取り込み ──
    def test_08_dependency_and_stale_branch(self):
        wt = self.new_ticket("K-8", deps=["K-9"])
        self.through_to_merge("K-8", wt)                                   # 依存が無くても作り、レビューまで進む
        out = self.merge("K-8")
        self.assertIn("K-9", out.stdout)                                  # 段を本線に入れるのは、依存先が本線か同じ段に入ってから（段が待つ）
        self.assertTrue(json.loads((self.repo / ".ticket-flow" / "state.json").read_text())["tickets"]["K-8"].get("staged"))
        # 本線が先に進んでいても、作る人は本線を追いかけない（段の枝に入れるときに取り込む）
        wt2 = self.new_ticket("K-9")                                      # 依存先：依存する K-8 の段（PM の段）に入る
        self.to_build("K-9", wt2)
        self.write(wt2, {"src/k9.py": "K9 = 1\n"})
        self.git(wt2, "add", "-A")
        self.git(wt2, "commit", "-qm", "K-9 feat: 作る")
        self.flow("changes-add", "K-9", "src/k9.py", "--why", "依存先の実装")
        self.write(self.repo, {"README.md": "先に入った\n"})
        self.git(self.repo, "add", "-A")
        env = {**self.env, "TICKET_FLOW_MERGE": "1"}
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "K-0 docs: 先に入った"], env=env, check=True)
        self.done_build("K-9", wt2)
        self.flow("advance", "K-9", "merge", "--report", self.report(wt2 / ".ticket-flow-out" / "Q.md"), cwd=wt2)
        self.merge("K-9")
        st = json.loads((self.repo / ".ticket-flow" / "state.json").read_text())["tickets"]
        self.assertEqual((st["K-8"]["stage"], st["K-9"]["stage"]), ("done", "done"))   # 同じ段の全部の CI でまとめて
        self.assertEqual((self.repo / "README.md").read_text(), "先に入った\n")
        self.assertEqual((self.repo / "src/app.py").read_text(), "VALUE = 2\n")
        self.assertEqual([d["scope"] for d in self.dispatches()], ["full"])   # 段の 1 回だけ（K-8 だけのときは依存待ちで CI の前に止まる）
        self.assertEqual(self.git(self.remote, "rev-parse", "main"), self.git(self.repo, "rev-parse", "work"))

    def test_08b_mainline_moved_on_same_file_does_not_stop_build(self):
        """本線が同じファイルを先に変えても、作る段から verify へは止めない（取り込みは段の枝で 1 回）"""
        wt = self.new_ticket("K-12")
        self.to_build("K-12", wt)
        self.implement(wt, "K-12", value="3")
        self.write(self.repo, {"src/app.py": "VALUE = 1\nOTHER = 1\n"})
        self.git(self.repo, "add", "-A")
        env = {**self.env, "TICKET_FLOW_MERGE": "1"}
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "K-0 feat: 同じファイルが先に入った"], env=env, check=True)
        self.done_build("K-12", wt)


    def test_08d_parent_dependency_counts_when_all_children_merged(self):
        """子に分かれた親（自分のコミットを持たない）への依存は、子が全部取り込まれたら済み。子が 1 つでも残っていれば待つ"""
        env = {**self.env, "TICKET_FLOW_MERGE": "1"}
        self.write(self.repo, {"tickets/K-20.md": "---\nid: K-20\ntests: []\nchanges: []\ndepends_on: []\n---\n親\n",
                               "tickets/K-22.md": "---\nid: K-22\nparent: K-20\ntests: []\nchanges: []\ndepends_on: []\n---\n子（まだ）\n"})
        self.git(self.repo, "add", "-A")
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "docs: 親と子のチケット"], env=env, check=True)
        self.git(self.repo, "push", "-q", "origin", "work:main")
        wt1 = self.new_ticket("K-21", parent="K-20")
        self.to_build("K-21", wt1)
        self.implement(wt1, "K-21")
        self.done_build("K-21", wt1)
        self.flow("advance", "K-21", "merge", "--report", self.report(wt1 / ".ticket-flow-out" / "Q.md"), cwd=wt1)
        self.merge("K-21")
        wt = self.new_ticket("K-23", deps=["K-20"])
        self.to_build("K-23", wt)
        self.implement(wt, "K-23", value="9")
        self.done_build("K-23", wt)
        self.flow("advance", "K-23", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q.md"), cwd=wt)
        out = self.merge("K-23")
        self.assertIn("K-20", out.stdout)                                 # 子 K-22 がまだなので、親はそろっていない（段が待つ）
        subprocess.run(["git", "-C", str(self.repo), "commit", "-q", "--allow-empty", "-m", "K-22 feat: 子を作った"], env=env, check=True)
        self.git(self.repo, "push", "-q", "origin", "work:main")
        self.merge("K-23")                                                # 子が全部入ったので親は済み
        self.assertEqual(json.loads((self.repo / ".ticket-flow" / "state.json").read_text())["tickets"]["K-23"]["stage"], "done")

    def test_08e_external_done_counts_as_dependency(self):
        """人がする準備など、流れの外で済んだチケットは、PM が訳つきで「済み」と記録すると依存の済みに数える。訳が無い・無い番号は断る"""
        env = {**self.env, "TICKET_FLOW_MERGE": "1"}
        self.write(self.repo, {"tickets/K-30.md": "---\nid: K-30\ntests: []\nchanges: []\ndepends_on: []\n---\n人の準備\n"})
        self.git(self.repo, "add", "-A")
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "docs: 人の準備のチケット"], env=env, check=True)
        self.git(self.repo, "push", "-q", "origin", "work:main")
        wt = self.new_ticket("K-31", deps=["K-30"])
        self.to_build("K-31", wt)
        self.implement(wt, "K-31", value="7")
        self.done_build("K-31", wt)
        self.flow("advance", "K-31", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q.md"), cwd=wt)
        self.assertIn("K-30", self.merge("K-31").stdout)
        self.assertIn("note", self.flow("external", "K-30", ok=False).stderr)            # 訳が無い
        self.assertNotEqual(self.flow("external", "K-99", "--note", "x", ok=False).returncode, 0)   # 無い番号
        self.flow("queue", "add", "K-30")
        self.flow("external", "K-30", "--note", "代表が画面で済ませた（確かめ：Ready）")
        self.assertNotIn("K-30", json.loads((self.repo / ".ticket-flow" / "state.json").read_text())["queue"])   # 済んだ葉は列に残さない
        self.merge("K-31")
        st = json.loads((self.repo / ".ticket-flow" / "state.json").read_text())
        self.assertTrue(st["tickets"]["K-30"]["external"])
        self.assertIn("代表", st["tickets"]["K-30"]["history"][0]["note"])

    # ── A3 別の目は 1 回 ──
    def test_09_reviews_once_unless_tests_changed(self):
        wt = self.new_ticket("K-11")
        self.flow("advance", "K-11", "review", cwd=wt)
        out = self.flow("advance", "K-11", "build", cwd=wt, ok=False)   # 精査の報告が無いと作れない
        self.assertIn("精査", out.stderr)
        self.flow("advance", "K-11", "build", "--report", self.report(wt / ".ticket-flow-out" / "R.md"), cwd=wt)
        # レビューの指摘で作る段に戻っても、もう一度レビューは要らない
        self.implement(wt, "K-11")
        self.done_build("K-11", wt)
        self.flow("advance", "K-11", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q.md", "差し戻し"), cwd=wt, ok=False)
        self.flow("advance", "K-11", "build", "--note", "レビューの指摘 1 件", cwd=wt)
        self.implement(wt, "K-11", value="5")
        self.done_build("K-11", wt)
        self.flow("advance", "K-11", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q2.md"), cwd=wt)   # 同じ Q が直した差分だけ読む
        # 試験が誤りで書く段に戻した：試験の確かめ方を変えるので、精査をもう 1 回だけ。作る段で先に試験を変えてから戻っても数える
        wt2 = self.new_ticket("K-12")
        self.to_build("K-12", wt2)
        self.write(wt2, {"tests/test_k_12.py": "def test_K12_API_001():\n    assert 1 == 1  # K12-API-001 期待を直した\n"})
        self.git(wt2, "commit", "-qam", "K-12 test: 試験の期待を直す")
        self.flow("advance", "K-12", "write", "--note", "試験の期待が誤り", cwd=wt2)
        self.flow("advance", "K-12", "review", cwd=wt2)
        out = self.flow("advance", "K-12", "build", cwd=wt2, ok=False)
        self.assertIn("精査", out.stderr)
        self.flow("advance", "K-12", "build", "--report", self.report(wt2 / ".ticket-flow-out" / "R2.md"), cwd=wt2)

    # ── 同時に走る数・本線を守る ──
    def test_10_wip_limit_and_mainline_guard(self):
        self.new_ticket("K-13")
        self.new_ticket("K-14")
        self.flow("queue", "add", "K-15")
        out = self.flow("start", "K-15", ok=False)
        self.assertIn("上限", out.stderr)
        p = subprocess.run(["git", "-C", str(self.repo), "commit", "-q", "--allow-empty", "-m", "K-0 chore: 手で"],
                           env=self.env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertNotEqual(p.returncode, 0, "本線を手で進められた")
        self.assertIn("merge.py", p.stderr)
        p = subprocess.run(["git", "-C", str(self.repo), "branch", "i/S", "work"], env=self.env, capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0, "段の枝を手で作れた（直しは葉を通す）")
        self.assertIn("段の枝", p.stderr)

    def test_10b_returned_leaf_needs_self_report_again(self):
        """戻った葉の build → verify も作り手の報告（--self）が要る（前の報告は使わない）"""
        wt = self.new_ticket("K-26")
        self.through_to_merge("K-26", wt)
        self.flow("advance", "K-26", "verify", "--note", "staging が赤", cwd=wt)
        self.flow("advance", "K-26", "build", "--note", "staging が赤：原因の葉", cwd=wt)
        self.implement(wt, "K-26", value="9")
        out = self.flow("advance", "K-26", "verify", cwd=wt, ok=False)
        self.assertIn("--self", out.stderr)
        self.done_build("K-26", wt)

    def test_10c_setup_check_rejects_skipping_human_check(self):
        """人の確認を飛ばす設定（stage.human）は無い：書いてあれば setup.py check が赤"""
        self.write(self.repo, {"ticket-flow.yaml": CONFIG.replace("pm_stage: PM}", "pm_stage: PM, human: false}")})
        out = self.sh([sys.executable, str(S / "setup.py"), "check", "--root", str(self.repo), "--no-runner"], ok=False)
        self.assertIn("stage.human", out.stdout + out.stderr)

    def test_11_answers_are_recorded(self):
        payload = {"tool_name": "AskUserQuestion", "cwd": str(self.repo),
                   "tool_input": {"questions": [{"question": "どれにする？"}]},
                   "tool_response": {"answers": {"どれにする？": "A"}}}
        p = subprocess.run([sys.executable, str(H / "decider_log.py")], cwd=self.repo, env=self.env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", input=json.dumps(payload))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("answer=", p.stdout)
        rows = (self.repo / ".ticket-flow" / "answers.jsonl").read_text().splitlines()
        self.assertEqual(json.loads(rows[-1])["answers"], {"どれにする？": "A"})

    def test_12_setup_check_names_missing_pieces(self):
        out = self.sh([sys.executable, str(S / "setup.py"), "check", "--root", str(self.repo), "--no-runner"], ok=False)
        self.assertIn("workflow", out.stdout + out.stderr)               # ci.yml が無い（入口が無い）

    def test_13_setup_check_flags_public_repo_and_missing_runner(self):
        (self.fake_state / "visibility").write_text("PUBLIC")
        out = self.sh([sys.executable, str(S / "setup.py"), "check", "--root", str(self.repo)], ok=False)
        text = out.stdout + out.stderr
        self.assertIn("公開", text)
        self.assertIn("runner", text)
        dry = self.sh([sys.executable, str(S / "setup.py"), "install-runner", "--root", str(self.repo), "--dry-run"])
        self.assertIn("登録", dry.stdout)

    def test_14_install_hooks_is_idempotent_and_replaces_old_skill_hooks(self):
        sp = self.repo / ".claude" / "settings.json"
        sp.write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Agent", "hooks": [{"type": "command",
                      "command": "python3 $HOME/.claude/skills/ai-team-delivery/scripts/gates/brief_gate.py"}]}]}}))
        for _ in range(2):
            self.sh([sys.executable, str(S / "setup.py"), "install-hooks", "--root", str(self.repo)])
        d = json.loads(sp.read_text())
        cmds = [x["command"] for arr in d["hooks"].values() for h in arr for x in h["hooks"]]
        self.assertFalse(any("ai-team-delivery" in c for c in cmds), cmds)
        self.assertEqual(sum("tests_lock.py" in c for c in cmds), 1)
        self.assertEqual(sum("decider_log.py" in c for c in cmds), 1)
        u = json.loads((self.tmp / "user-settings.json").read_text())   # PM を止めるフックは利用者の設定に 1 つずつ（R-222）
        ucmds = [(ev, x["command"]) for ev, arr in u["hooks"].items() for h in arr for x in h["hooks"]]
        self.assertEqual(sorted(ev for ev, c in ucmds if "pm_guard.py" in c), ["PreToolUse", "Stop", "SubagentStop"])

    def test_25_notices_get_non_ascii_and_spaced_names_as_is(self):
        wt = self.new_ticket("K-25")
        self.write(wt, {"docs/決定 ログ.md": "x\n"})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", "K-25 docs: 日本語と空白の名前")
        sys.path.insert(0, str(SKILL / "scripts"))
        import common
        names = common.git(wt, "diff", "--name-only", "work...HEAD").splitlines()
        self.assertIn("docs/決定 ログ.md", names)                      # 引用符・\ の付いた名前で渡さない

    def test_15_notices_get_changed_files_and_never_block(self):
        cfg = (self.repo / "ticket-flow.yaml").read_text().replace('write: ["python3 tools/lint.py"]',
                                                                   'write: ["python3 tools/lint.py {changed}", "false"]')
        (self.repo / "ticket-flow.yaml").write_text(cfg)
        env = {**self.env, "TICKET_FLOW_MERGE": "1"}
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qam", "K-0 chore: 設定"], env=env, check=True)
        self.write(self.repo, {"tools/lint.py": "import sys\nprint('files:', ' '.join(sys.argv[1:]))\n"})
        wt = self.new_ticket("K-16")
        out = self.flow("advance", "K-16", "review", cwd=wt)              # 知らせる検査が赤（false）でも止めない
        self.assertIn("赤", out.stdout)
        rep = next((self.repo / ".ticket-flow" / "out" / "K-16").glob("notices-write-*.txt")).read_text()
        self.assertIn("tickets/K-16.md", rep)
    def test_16_row_id_in_python_style_name(self):
        wt = self.new_ticket("K-17", rows=["K17-API-001"])
        self.through_to_merge("K-17", wt)
        (self.fake_state / "underscore").write_text("1")                 # 試験の名前が test_K17_API_001（- を使えない）
        self.merge("K-17")
        self.assertEqual(json.loads((self.repo / ".ticket-flow" / "state.json").read_text())["tickets"]["K-17"]["stage"], "done")


    # ── 穴の直し（2026-11-12 の K-172 で踏んだもの） ──
    def test_17_back_from_verify_needs_review_report_if_not_recorded(self):
        wt = self.new_ticket("K-18")
        self.to_build("K-18", wt)
        self.implement(wt, "K-18")
        self.done_build("K-18", wt)
        out = self.flow("advance", "K-18", "build", "--note", "レビューの指摘", cwd=wt, ok=False)   # Q をまだ記録していない
        self.assertIn("レビュー", out.stderr)
        self.flow("advance", "K-18", "build", "--note", "レビューの指摘", "--report",
                  self.report(wt / ".ticket-flow-out" / "Q.md", "差し戻し"), cwd=wt)
        self.implement(wt, "K-18", value="7")
        self.done_build("K-18", wt)
        out = self.flow("advance", "K-18", "merge", cwd=wt, ok=False)   # 差し戻しのままでは進まない
        self.assertIn("同じ Q に直した差分を見せて", out.stderr)
        self.flow("advance", "K-18", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q2.md"), cwd=wt)   # 直した差分を同じ Q が読み、今の先頭で合格
    def test_18_back_from_merge_to_verify_with_note(self):
        wt = self.new_ticket("K-19")
        self.through_to_merge("K-19", wt)
        out = self.flow("advance", "K-19", "verify", cwd=wt, ok=False)
        self.assertIn("--note", out.stderr)
        self.flow("advance", "K-19", "verify", "--note", "取り込みの前に版が変わった", cwd=wt)
        self.implement(wt, "K-19", value="8")
        self.flow("advance", "K-19", "merge", cwd=wt, ok=False)   # 古い版の Q の合格では進まない
        self.flow("advance", "K-19", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q2.md"), cwd=wt)
    def test_19_nothing_runs_locally_and_secret_red_stops_before_push(self):
        """手元では試験も workflow の組も流さない（赤は段の全部の CI が返す）。上げる前に秘密が見つかったら段の枝を上げない"""
        mark = self.tmp / "ran-locally"
        self.write(self.repo, {".github/workflows/ci.yml": f"jobs:\n  static:\n    steps:\n      - name: G1\n        run: touch {mark}; false\n",
                               "ticket-flow.yaml": CONFIG + f"preflight: ['touch {mark}; false']\npreflight_jobs: [static]\nrecheck_jobs: [static]\n"})   # 無くなった設定を書いても流れない
        self.git(self.repo, "add", "-A")
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "chore: CI の定義"], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)
        self.git(self.repo, "push", "-q", "origin", "work:main")
        wt = self.new_ticket("K-20")
        self.through_to_merge("K-20", wt)
        (self.fake_state / "leak").write_text("1")
        out = self.merge("K-20", ok=False)
        self.assertIn("秘密", out.stdout)
        self.assertEqual(self.dispatches(), [], "秘密の検査が赤なら GitHub に出さない")
        self.assertEqual(self.sh(["git", "--git-dir", str(self.remote), "branch", "--list", "i/*"]).stdout.strip(), "", "枝も上げない")
        (self.fake_state / "leak").unlink()
        self.merge("K-20")
        self.assertEqual(len(self.dispatches()), 1)
        self.assertFalse(mark.exists(), "workflow の組か設定の命令を手元で流している")
        for f in sorted(S.glob("*.py")):   # 台本の中に、workflow の run: を手元で流す道が無い（無くなった名前は setup.py の GONE の行だけ）
            hits = [l for l in f.read_text(encoding="utf-8").splitlines() if re.search(r"preflight|\brecheck|local_jobs", l) and "GONE" not in l]
            self.assertEqual(hits, [], f"{f.name} に手元の検査の道が残っている")
        self.assertFalse((S / "local_jobs.py").exists())
        chk = self.sh([sys.executable, str(S / "setup.py"), "check", "--no-runner"], ok=False).stdout   # 書いたら止まる（戻らないように）
        self.assertIn("設定 preflight, preflight_jobs, recheck_jobs は無くなった", chk)



    def test_20_vm_config_is_checked_and_pool_plist_is_built(self):
        self.env = {**self.env, "HOME": str(self.tmp / "home")}   # この Mac の本物の待ち受け（Mac 全体で数える）を数えない
        def vm(*a, ok=True):
            return self.sh([sys.executable, str(S / "vm.py"), *a], ok=ok)
        cfg = self.repo / "ticket-flow.yaml"
        base = cfg.read_text(encoding="utf-8")
        out = vm("plan", ok=False)
        self.assertIn("vm.account", out.stderr, "登録に使うアカウントが無ければ止める")
        cfg.write_text(base + "vm: {account: someone, slots: 50, cpu: 4}\n", encoding="utf-8")
        out = vm("plan", ok=False)
        self.assertIn("コア数", out.stderr, "コアの合計が台を超えたら止める（取り合って遅くなる）")
        cfg.write_text(base + "vm: {account: someone, slots: 2, cpu: 2, label: my-vm, image: my-img}\n", encoding="utf-8")
        out = vm("install-pool", "--dry-run").stdout
        for want in ("vm_pool.sh", "test/repo", "my-vm", "my-img", "<string>2</string>", "someone"):
            self.assertIn(want, out)

    def test_22_runner_hash_is_the_linux_arm64_one(self):
        r = self.sh([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import vm; print(*vm.latest_runner(None))", str(S)])
        ver, h = r.stdout.split()
        self.assertEqual(ver, "2.330.0")
        self.assertEqual(h, b"linuxarm64".hex().ljust(64, "0")[:64], "公式の本文の印の linux-arm64 の版の値（ほかの版の値を拾わない）")

    def test_23_dependency_merged_before_ticket_flow_counts(self):
        """スキルを入れる前（状態の記録の外）に本線へ入ったチケットも、取り込み済みとして数える"""
        env = {**self.env, "TICKET_FLOW_MERGE": "1"}
        self.write(self.repo, {"src/old.py": "OLD = 1\n"})
        self.git(self.repo, "add", "-A")
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "K-30 feat: 前の進め方で入った実装"], env=env, check=True)
        wt = self.new_ticket("K-31", deps=["K-30"])
        self.to_build("K-31", wt)
        self.implement(wt, "K-31")
        self.done_build("K-31", wt)
        self.flow("advance", "K-31", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q.md"), cwd=wt)
        self.merge("K-31")                                                    # K-30 は本線の履歴にあるので通る
        # 番号の一部が同じだけ（K-3 と K-30）では数えない
        wt2 = self.new_ticket("K-32", deps=["K-3"])
        self.to_build("K-32", wt2)
        self.implement(wt2, "K-32", value="4")
        self.done_build("K-32", wt2)
        self.flow("advance", "K-32", "merge", "--report", self.report(wt2 / ".ticket-flow-out" / "Q.md"), cwd=wt2)
        out = self.merge("K-32")
        self.assertIn("依存 K-3 がまだ本線に入っていない", out.stdout)


    # ── 親・子・孫：子や孫は祖先の行 ID の表を分けて持つ ──
    def test_24_grandchild_owns_ancestor_rows(self):
        parents = {"tickets/K-40.md": ticket("K-40", ["K40-API-001", "K40-API-002"], []),
                   "tickets/K-41.md": ticket("K-41", [], [], parent="K-40")}
        wt = self.new_ticket("K-42", rows=["K40-API-001", "K42-UI-001"], parent="K-41", extra=parents)
        # 兄弟の行は番号を付けずに書く（K-43 の API-002）→ 自分の行に数えない
        self.write(wt, {"tickets/K-42.md": (wt / "tickets/K-42.md").read_text() + "| K-43 の API-002 | 兄弟が持つ |\n"})
        self.git(wt, "commit", "-qam", "K-42 test: 兄弟の行を書き足す")
        self.through_to_merge("K-42", wt)
        (self.fake_state / "fail_rows").write_text("K40-API-001\nK40-API-002\n")
        self.merge("K-42", ok=False)                                       # 祖先の番号の行も自分の行として判定する
        note = json.loads((self.repo / ".ticket-flow" / "state.json").read_text())["tickets"]["K-42"]["history"][-1]["note"]
        self.assertIn("K40-API-001", note)
        self.assertNotIn("K40-API-002", note)

    # ── 赤を直した回は、前の回で赤だった行と変えた所に関わる行だけを流し、緑だった行は前の記録を使う（2026-11-24 決める人） ──
    def fix_and_land(self, tid: str, wt: pathlib.Path, value: str, q: str = "Q2.md") -> None:
        """段の CI の赤で作る段に戻った葉を直し、実装済み → 同じレビューの人が直した差分を読んで合格 → 段の枝へ"""
        self.implement(wt, tid, value)
        self.done_build(tid, wt)
        self.flow("advance", tid, "merge", "--report", self.report(wt / ".ticket-flow-out" / q), cwd=wt)
        self.merge(tid)

    # ── 段の全部の CI に段の葉の番号を渡す（ci.inputs に leaves があり、流す版の workflow が受けるときだけ・2026-11-26 重ねた葉を範囲の台本が見落とした） ──
    def test_24l_stage_ci_gets_leaves_only_when_workflow_takes_it(self):
        wt0 = self.new_ticket("K-47")                                                   # 設定にも workflow にも無い：渡さない（入力の無い workflow で落ちない）
        self.through_to_merge("K-47", wt0)
        self.merge("K-47")
        self.assertNotIn("leaves", self.dispatches()[-1])
        (self.repo / ".ticket-flow").mkdir(exist_ok=True)
        (self.repo / ".ticket-flow" / "local.yaml").write_text("wip: 3\nci: {inputs: {scope: scope, ticket: ticket, base: base, leaves: stage_leaves}}\n")
        self.write(self.repo, {".github/workflows/ci.yml": "on:\n  workflow_dispatch:\n    inputs:\n      scope: {}\n      ticket: {}\n      base: {}\n      stage_leaves: {}\n"})
        self.git(self.repo, "add", "-A")
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "K-0 chore: leaves を受ける workflow"], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)
        wt = self.new_ticket("K-46")
        self.through_to_merge("K-46", wt, "3")
        self.merge("K-46")
        d = self.dispatches()[-1]
        self.assertEqual((d["scope"], d.get("stage_leaves")), ("full", "K-46"))         # 入力の名前は ci.inputs のとおり・段の葉の番号

    def test_24r_stage_ci_runs_everything_again_after_red_is_fixed(self):
        """段の全部の CI は毎回全部（赤を直した 2 回目も絞らない・前の回の緑を使い回さない・決める人 answer=2ee8100d1ce1）"""
        wt = self.new_ticket("K-44", rows=["K44-API-001", "K44-API-002"])
        self.through_to_merge("K-44", wt)
        (self.fake_state / "fail_rows").write_text("K44-API-002\n")
        self.merge("K-44", ok=False)
        (self.fake_state / "fail_rows").write_text("")
        self.fix_and_land("K-44", wt, "3")
        d = self.dispatches()[-1]
        self.assertEqual((d["scope"], d.get("rerun"), d.get("since")), ("full", None, None))   # 2 回目も全部
        rec = json.loads(next(p for p in (self.repo / ".ticket-flow" / "ci").glob("full-*.json")
                              if json.loads(p.read_text()).get("sha") == d["sha"]).read_text())
        self.assertEqual(rec["rows"], {"K44-API-001": "pass", "K44-API-002": "pass"})   # どちらの行もこの回で流れた
        self.assertNotIn("carried", rec)
        self.assertEqual(json.loads((self.repo / ".ticket-flow" / "state.json").read_text())["tickets"]["K-44"]["stage"], "done")

    # ── 古い枝から写したコミットは受けない（本線から作り直す） ──
    def test_26_copied_commit_from_old_branch_is_refused(self):
        wt = self.new_ticket("K-26")
        env = {**self.env, "GIT_AUTHOR_DATE": "2020-01-01T00:00:00+09:00"}
        self.write(wt, {"src/app.py": "VALUE = 9\n"})
        self.git(wt, "add", "-A")
        subprocess.run(["git", "-C", str(wt), "commit", "-qm", "K-26 feat: 古い枝から写した"], env=env, check=True)
        out = self.flow("advance", "K-26", "review", cwd=wt, ok=False)
        self.assertIn("始める前", out.stderr)
        self.assertIn("本線から作り直す", out.stderr)

    # ── 重すぎるチケットは書く段で止める（組ごとに分けて切る） ──
    def test_27_heavy_ticket_is_stopped_at_write(self):
        self.write(self.repo, {"ticket-flow.yaml": CONFIG + "weight:\n  groups: {web: ['web/**'], db: ['db/**']}\n  max: 1\n"})
        wt = self.new_ticket("K-27")
        md = (wt / "tickets/K-27.md").read_text().replace("changes: [src/app.py]", "changes: [web/page.tsx, db/0001.sql]")
        self.write(wt, {"tickets/K-27.md": md})
        self.git(wt, "commit", "-qam", "K-27 test: 画面と DB を 1 本で")
        out = self.flow("advance", "K-27", "review", cwd=wt, ok=False)
        self.assertIn("重すぎる", out.stderr)
        self.assertIn("db, web", out.stderr)

    # ── changes: の外を触ったら作る段で止める ──
    def test_28_change_outside_changes_is_stopped(self):
        wt = self.new_ticket("K-28")
        self.to_build("K-28", wt)
        self.write(wt, {"src/app.py": "VALUE = 2\n", "src/other.py": "X = 1\n"})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", "K-28 feat: 作る")
        out = self.done_build("K-28", wt, ok=False)                    # 実装済みにする前に止める
        self.assertIn("src/other.py", out.stderr)
        self.assertIn("changes: の外", out.stderr)
        self.assertEqual(self.dispatches(), [])

    # ── 切る段：大分類ごとにまとめて切った枝から、実装の段はそのチケットの分だけを持ってきて始める ──
    def test_30n_next_takes_leaves_by_chain_length_without_duplicates(self):
        """担当が自分で次の葉を取る：後ろに待つ葉が多い順に 1 本ずつ。同じ葉を 2 回取らない。取れる葉が無ければ 3"""
        r = self.repo
        (r / ".ticket-flow").mkdir(exist_ok=True)
        (r / ".ticket-flow" / "local.yaml").write_text("wip: 6\n")
        self.git(r, "branch", "c/N", "work")
        cut = self.tmp / "cutn"
        self.git(r, "worktree", "add", "-q", str(cut), "c/N")
        self.write(cut, {"tickets/K-41.md": ticket("K-41", ["K41-API-001"], ["tests/test_k_41.py"], changes=["src/k41.py"]),
                         "tests/test_k_41.py": "def test_K41_API_001():\n    assert True  # K41-API-001\n",
                         "tickets/K-42.md": ticket("K-42", ["K42-API-001"], ["tests/test_k_42.py"], changes=["src/k42.py"]),
                         "tests/test_k_42.py": "def test_K42_API_001():\n    assert True  # K42-API-001\n",
                         "tickets/K-43.md": ticket("K-43", ["K43-API-001"], ["tests/test_k_43.py"], deps=["K-42"], changes=["src/k43.py"]),
                         "tests/test_k_43.py": "def test_K43_API_001():\n    assert True  # K43-API-001\n"})
        self.git(cut, "add", "-A")
        subprocess.run(["git", "-C", str(cut), "commit", "-qm", "N cut: 切る"], env=self.env, check=True)
        self.flow("queue", "add", "K-41", "K-42", "K-43")
        for t in ("K-41", "K-42", "K-43"):
            self.flow("cut-review", t, "--cut", "c/N", "--report", self.cut_report(self.tmp / f"R-{t}.md", "c/N", t))
        self.assertIn("取った：K-42", self.flow("next", "--by", "TS-a").stdout)   # 後ろに K-43 が待つ K-42 が先
        def took(by: str) -> str:
            return re.search(r"取った：(K-\d+)", self.flow("next", "--by", by).stdout).group(1)
        taken = {took("TS-b"), took("TS-c")}
        self.assertEqual(taken, {"K-41", "K-43"})                               # 残りを 1 本ずつ・被らない
        st = json.loads((r / ".ticket-flow" / "state.json").read_text())
        self.assertEqual(st["tickets"]["K-42"]["taken_by"], "TS-a")
        self.assertEqual(self.flow("next", ok=False).returncode, 3)            # 取れる葉が無い

    def test_30p_pair_takes_up_to_two_leaves_and_reviewer_takes_partners_built_leaf(self):
        """1 組＝作る人とレビューの人。作る人は 1〜2 本（team.leaves_per_pair）まで取る。レビューの人は相手の葉のうち実装済みの物を取る
        （CI は待たない・自分の葉は取らない）"""
        r = self.repo
        (r / ".ticket-flow").mkdir(exist_ok=True)
        (r / ".ticket-flow" / "local.yaml").write_text("wip: 6\nteam: {leaves_per_pair: 2}\n")
        self.git(r, "branch", "c/P", "work")
        cut = self.tmp / "cutp"
        self.git(r, "worktree", "add", "-q", str(cut), "c/P")
        files = {}
        for n in (51, 52, 53):
            files[f"tickets/K-{n}.md"] = ticket(f"K-{n}", [f"K{n}-API-001"], [f"tests/test_k_{n}.py"], changes=[f"src/k{n}.py"])
            files[f"tests/test_k_{n}.py"] = f"def test_K{n}_API_001():\n    assert True  # K{n}-API-001\n"
        self.write(cut, files)
        self.git(cut, "add", "-A")
        subprocess.run(["git", "-C", str(cut), "commit", "-qm", "P cut: 切る"], env=self.env, check=True)
        self.flow("queue", "add", "K-51", "K-52", "K-53")
        for t in ("K-51", "K-52", "K-53"):
            self.flow("cut-review", t, "--cut", "c/P", "--report", self.cut_report(self.tmp / f"R-{t}.md", "c/P", t))
        first = re.search(r"取った：(K-\d+)", self.flow("next", "--by", "M1", "--stage", "P").stdout).group(1)
        self.flow("next", "--by", "M1", "--stage", "P")
        out = self.flow("next", "--by", "M1", ok=False)
        self.assertEqual(out.returncode, 3)
        self.assertIn("受け持ち 2 本", out.stdout)                                   # 3 本目は取らない（次の組が取る）
        self.assertEqual(self.flow("next", "--review", "--by", "R1", "--for", "M1", ok=False).returncode, 3)   # まだ実装済みの葉が無い
        wt = r / ".worktrees" / first
        self.flow("advance", first, "review", cwd=wt)
        self.flow("advance", first, "build", cwd=wt)
        n = first.split("-")[1]
        self.write(wt, {f"src/k{n}.py": "V = 1\n"})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", f"{first} feat: 作る")
        sf = self.tmp / "selfp.md"
        sf.write_text("- 行: 行を全部読んで確かめた\n- 決定: 決定と違う所は無い\n- 検査: 該当なし（検査を足していない）\n")
        self.flow("advance", first, "verify", "--self", str(sf), cwd=wt)
        self.assertEqual(self.dispatches(), [])                                     # CI を待たずにレビューを取れる
        self.assertEqual(self.flow("next", "--review", "--by", "M1", "--for", "M1", ok=False).returncode, 3)   # 自分の葉は取らない
        self.assertIn(f"レビューを取った：{first}", self.flow("next", "--review", "--by", "R1", "--for", "M1").stdout)
        st = json.loads((r / ".ticket-flow" / "state.json").read_text())
        self.assertEqual(st["tickets"][first]["review_by"], "R1")

    def test_30q_named_people_keep_to_their_leaf(self):
        """名指しのレビューの人は next を流しても名指しの葉が返り、受け持ちを見終えたら新しい葉を取らない。
        始めた葉に 2 人目の作る人は入れない（手を離れた葉だけ、名指しの作る人が start --by で受け持つ）・2026-11-27"""
        r = self.repo
        (r / ".ticket-flow").mkdir(exist_ok=True)
        (r / ".ticket-flow" / "local.yaml").write_text("wip: 6\nteam: {leaves_per_pair: 1}\n")
        self.git(r, "branch", "c/Q", "work")
        cut = self.tmp / "cutq"
        self.git(r, "worktree", "add", "-q", str(cut), "c/Q")
        files = {}
        for n in (61, 62):
            files[f"tickets/K-{n}.md"] = ticket(f"K-{n}", [f"K{n}-API-001"], [f"tests/test_k_{n}.py"], changes=[f"src/k{n}.py"])
            files[f"tests/test_k_{n}.py"] = f"def test_K{n}_API_001():\n    assert True  # K{n}-API-001\n"
        self.write(cut, files)
        self.git(cut, "add", "-A")
        subprocess.run(["git", "-C", str(cut), "commit", "-qm", "Q cut: 切る"], env=self.env, check=True)
        self.flow("queue", "add", "K-61", "K-62")
        for t in ("K-61", "K-62"):
            self.flow("cut-review", t, "--cut", "c/Q", "--report", self.cut_report(self.tmp / f"R-{t}.md", "c/Q", t))
        a = re.search(r"取った：(K-\d+)", self.flow("next", "--by", "M1").stdout).group(1)
        b = re.search(r"取った：(K-\d+)", self.flow("next", "--by", "M2").stdout).group(1)
        out = self.flow("start", a, "--by", "M9", ok=False)                         # M1 が作っている葉に 2 人目は入らない
        self.assertIn(f"{a} は M1 が作っている", out.stderr)
        self.assertIn("--by", self.flow("start", a, ok=False).stderr)               # 名前の無い start は受け持ち方を言って止まる

        def build(t: str, v: str) -> pathlib.Path:
            wt = r / ".worktrees" / t
            if self.state_of(t)["stage"] == "write":
                self.flow("advance", t, "review", cwd=wt)
                self.flow("advance", t, "build", cwd=wt)
            self.write(wt, {f"src/k{t[2:]}.py": f"V = {v}\n"})
            self.git(wt, "add", "-A")
            self.git(wt, "commit", "-qm", f"{t} feat: 作る")
            self.done_build(t, wt)
            return wt
        wa = build(a, "1")
        build(b, "1")
        self.assertIn(f"レビューを取った：{a}", self.flow("next", "--review", "--by", "R1").stdout)
        self.flow("advance", a, "build", "--note", "レビューの指摘", "--report", self.report(wa / ".ticket-flow-out" / "Q.md", "差し戻し"), cwd=wa)
        self.assertIn(f"{a} を受け持った", self.flow("start", a, "--by", "M3").stdout)   # 手を離れて戻った葉は、名指しの作る人が受け持つ
        self.assertIn(f"{a} は M3 が作っている", self.flow("start", a, "--by", "M4", ok=False).stderr)
        build(a, "2")
        self.assertIn(f"レビューを取った：{a}", self.flow("next", "--review", "--by", "R1").stdout)   # 名指しの葉が返る（b は取らない）
        self.flow("advance", a, "merge", "--report", self.report(wa / ".ticket-flow-out" / "Q2.md"), cwd=wa)
        out = self.flow("next", "--review", "--by", "R1", ok=False)                # 受け持ちを見終えた：新しい葉に印を付けない
        self.assertEqual(out.returncode, 3)
        self.assertIsNone(self.state_of(b).get("review_by"))
        self.assertIn(f"レビューを取った：{b}", self.flow("next", "--review", "--by", "R2").stdout)

    def state_of(self, tid: str) -> dict:
        return json.loads((self.repo / ".ticket-flow" / "state.json").read_text())["tickets"][tid]

    def test_30_start_from_cut_branch_takes_only_that_ticket(self):
        r = self.repo
        self.git(r, "branch", "c/F9", "work")
        cut = self.tmp / "cut"
        self.git(r, "worktree", "add", "-q", str(cut), "c/F9")
        self.write(cut, {"tickets/K-31.md": ticket("K-31", ["K31-API-001"], ["tests/test_k_31.py"]),
                         "tests/test_k_31.py": "def test_K31_API_001():\n    assert True  # K31-API-001\n",
                         "tickets/K-32.md": ticket("K-32", ["K32-API-001"], ["tests/test_k_32.py"], changes=["src/k32.py"]),   # K-31 と重ならない（同時に作る）
                         "tests/test_k_32.py": "def test_K32_API_001():\n    assert True  # K32-API-001\n",
                         "docs/spec.md": "仕様の表\n"})
        self.git(cut, "add", "-A")
        subprocess.run(["git", "-C", str(cut), "commit", "-qm", "F9 cut: 大分類のチケットと試験をまとめて切る"], env=self.env, check=True)
        self.flow("queue", "add", "K-31")
        self.write(r, {".ticket-flow/local.yaml": "cut:\n  shared: [docs/*.md]\n"})   # 段の設計図の範囲（机に全部置く・--with は消した）
        # 切る段の精査の記録が無いチケットは始められない（作り始めてから試験の誤りで戻らないため）
        out = self.flow("start", "K-31", "--cut", "c/F9", ok=False)
        self.assertIn("切る段の精査の記録が無い", out.stderr)
        self.assertFalse((r / ".worktrees" / "K-31").exists())               # 止めたときは作業場所を作らない
        bad = self.cut_report(self.tmp / "R-K-31.md", "c/F9", "K-31", "差し戻し")
        out = self.flow("cut-review", "K-31", "--cut", "c/F9", "--report", bad, ok=False)
        self.assertIn("--confirm", out.stderr)                               # 差し戻しは、同じ精査の担当の確認が無いと記録できない
        conf = self.tmp / "R2c-K-31.md"
        conf.write_text("判定: 合格\n対象: K-31\n\n## 確認\n- F1: 直った\n\n## 直して壊れた所\n無し\n", encoding="utf-8")
        self.flow("cut-review", "K-31", "--cut", "c/F9", "--report", bad, "--confirm", str(conf))
        # 記録の後に試験を変えたら、始められない（変えた差分を精査に見せて記録し直す）
        self.write(cut, {"tests/test_k_31.py": "def test_K31_API_001():\n    assert 1 == 1  # K31-API-001\n"})
        self.git(cut, "add", "-A")
        subprocess.run(["git", "-C", str(cut), "commit", "-qm", "K-31 test: 精査の後に変えた"], env=self.env, check=True)
        out = self.flow("start", "K-31", "--cut", "c/F9", ok=False)
        self.assertIn("精査の記録の後に、チケットか試験が変わっている", out.stderr)
        self.assertIn("tests/test_k_31.py", out.stderr)
        self.flow("cut-review", "K-31", "--cut", "c/F9", "--report", self.cut_report(self.tmp / "R2-K-31.md", "c/F9", "K-31"))
        out = self.flow("start", "K-31", "--cut", "c/F9").stdout
        wt = pathlib.Path(out.strip().splitlines()[-1].split("：", 1)[-1].strip())
        self.assertTrue((wt / "tickets/K-31.md").is_file())
        self.assertTrue((wt / "tests/test_k_31.py").is_file())
        self.assertTrue((wt / "docs/spec.md").is_file())
        self.assertFalse((wt / "tickets/K-32.md").exists())                # ほかのチケットの分は持ってこない
        self.assertIn("K-31 test:", self.git(wt, "log", "-1", "--format=%s"))
        self.flow("advance", "K-31", "review", cwd=wt)                      # 写したコミットでなく、この枝で書いたコミット（F1 も通る）
        self.flow("advance", "K-31", "build", cwd=wt)                       # 精査は切る段で済んでいるので、報告を出し直さずに進める
        # 机に置いた段の設計図は、changes: の外として止めない（持ち込みのコミットは精査を通った物）
        self.write(wt, {"src/app.py": "VALUE = 31\n"})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", "K-31 feat: 実装")
        self.done_build("K-31", wt)
        self.flow("queue", "add", "K-33")
        out = self.flow("cut-review", "K-33", "--cut", "c/F9", "--report", self.cut_report(self.tmp / "R-K-33.md", "c/F9", "K-33"), ok=False)
        self.assertIn("切る段の枝 c/F9 に", out.stderr)                      # 切っていないチケットは記録できない
        # 始めた後に書く段で試験を変えたら、変えた差分の精査の報告が要る
        # 精査の後に、当たる決めごとが変わったら始めない（控え帳・設定 drift）。精査をやり直せば始められる
        (r / ".ticket-flow" / "local.yaml").write_text("drift: .ticket-flow/drift.md\n")
        dr = r / ".ticket-flow" / "drift.md"
        self.env["TICKET_FLOW_NOW"] = "2026-01-01T09:00:00+09:00"
        self.flow("cut-review", "K-32", "--cut", "c/F9", "--report", self.cut_report(self.tmp / "R-K-32.md", "c/F9", "K-32"))
        self.flow("queue", "add", "K-32")
        dr.write_text("- 2026-02-01 D-9 | 値の名前を変えた | test_k_32 | 直す\n")
        out = self.flow("start", "K-32", "--cut", "c/F9", ok=False)
        self.assertIn("当たる決めごとが変わった", out.stderr)
        self.assertIn("D-9", out.stderr)
        self.env["TICKET_FLOW_NOW"] = "2026-03-01T09:00:00+09:00"
        self.flow("cut-review", "K-32", "--cut", "c/F9", "--report", self.cut_report(self.tmp / "R2-K-32.md", "c/F9", "K-32"))
        out = self.flow("start", "K-32", "--cut", "c/F9").stdout
        wt2 = pathlib.Path(out.strip().splitlines()[-1].split("：", 1)[-1].strip())
        self.write(wt2, {"tests/test_k_32.py": "def test_K32_API_001():\n    assert 2 == 2  # K32-API-001\n"})
        self.git(wt2, "add", "-A")
        self.git(wt2, "commit", "-qm", "K-32 test: 書く段で試験を直した")
        self.flow("advance", "K-32", "review", cwd=wt2)
        out = self.flow("advance", "K-32", "build", cwd=wt2, ok=False)
        self.assertIn("精査（R）の報告が要る", out.stderr)
        self.flow("advance", "K-32", "build", "--report", self.report(self.tmp / "R3-K-32.md"), cwd=wt2)
        # 作り手は実装だけ（重い確かめはしない）。報告（行・決定・検査）で実装済みにし、試験と画面は段の全部の CI と人の確認
        self.write(wt2, {"src/k32.py": "VALUE = 32\n"})
        self.git(wt2, "add", "-A")
        self.git(wt2, "commit", "-qm", "K-32 feat: 実装")
        sf = self.tmp / "self-K-32.md"
        sf.write_text("- 行: 行を 1 つずつ実物で確かめた\n- 決定: 決定と違う所は無い\n")
        out = self.flow("advance", "K-32", "verify", "--self", str(sf), cwd=wt2, ok=False)
        self.assertIn("検査", out.stderr)                                    # 項目が 1 つ欠けても止める
        dr.write_text(dr.read_text() + "- 2026-04-01 D-10 | 値を変えた | VALUE = 32 | 直す\n")
        sf.write_text(sf.read_text() + "- 検査: 該当なし（検査を足していない）\n")
        out = self.flow("advance", "K-32", "verify", "--self", str(sf), cwd=wt2, ok=False)
        self.assertIn("作り手が直す物", out.stderr)                          # 始めた後に変わった決めごとが当たる
        self.assertIn("D-10", out.stderr)
        sf.write_text(sf.read_text() + "- D-10: 値は決めごとどおり\n")
        out = self.flow("advance", "K-32", "verify", "--self", str(sf), cwd=wt2).stdout
        self.assertIn("build → verify", out)                                 # 実装済み：CI を待たずにレビューへ
        self.assertIn("レビュー 1 回", self.flow("status").stdout)

    # ── changes: に実装の対象として書いた、名前が試験の形の物（検査の台本）は、作る段で変えてよい ──
    def test_31_declared_change_with_test_like_name_is_not_frozen(self):
        wt = self.new_ticket("K-34")
        md = (wt / "tickets/K-34.md").read_text().replace("changes: [src/app.py]", "changes: [src/app.py, tools/check_test.py]")
        self.write(wt, {"tickets/K-34.md": md, "tools/check_test.py": "X = 1\n"})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", "K-34 test: 検査の台本を changes に")
        self.to_build("K-34", wt)
        self.write(wt, {"tools/check_test.py": "X = 2\n", "src/app.py": "VALUE = 2\n"})
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", "K-34 feat: 検査の台本を直す")
        self.done_build("K-34", wt)
        self.flow("advance", "K-34", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q.md"), cwd=wt)
        self.merge("K-34")

    # ── F1：行 ID が tests: の試験のどれにも出てこなければ止める（試験が無い・ほかのチケットの行を数えている） ──
    def test_32_row_not_in_tests_is_stopped_at_write(self):
        wt = self.new_ticket("K-35", rows=["K35-API-001"])
        md = (wt / "tickets/K-35.md").read_text() + "| K35-API-002 | 試験の無い行 |\n"
        self.write(wt, {"tickets/K-35.md": md})
        self.git(wt, "commit", "-qam", "K-35 test: 試験の無い行を足す")
        out = self.flow("advance", "K-35", "review", cwd=wt, ok=False)
        self.assertIn("K35-API-002", out.stderr)
        self.assertIn("試験のどれにも出てこない", out.stderr)
        self.assertNotIn("K35-API-001,", out.stderr)

    # ── 切る段の持ち込みを、プロジェクトの台本（cut.take）に任せられる ──
    def test_34_cut_take_hook_is_used(self):
        self.write(self.repo, {"ticket-flow.yaml": CONFIG + "cut:\n  take: \"python3 tools/take.py {ticket} {ref}\"\n",
                               "tools/take.py": "import sys, pathlib\nt, ref = sys.argv[1:3]\n"
                               "pathlib.Path('tickets').mkdir(exist_ok=True)\n"
                               "pathlib.Path(f'tickets/{t}.md').write_text(f'from {ref}\\n')\n"})
        subprocess.run(["git", "-C", str(self.repo), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "chore: take"], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)
        self.git(self.repo, "branch", "c/F8", "work")
        cut = self.tmp / "cut8"                                              # 精査の記録は、切る段の枝に在るチケットに付ける
        self.git(self.repo, "worktree", "add", "-q", str(cut), "c/F8")
        self.write(cut, {"tickets/K-36.md": ticket("K-36", ["K36-API-001"], ["tests/test_k_36.py"]), "tests/test_k_36.py": "def test_K36_API_001(): pass  # K36-API-001\n"})
        self.git(cut, "add", "-A")
        subprocess.run(["git", "-C", str(cut), "commit", "-qm", "F8 cut: 切る"], env=self.env, check=True)
        self.flow("queue", "add", "K-36")
        self.flow("cut-review", "K-36", "--cut", "c/F8", "--report", self.cut_report(self.tmp / "R-K-36.md", "c/F8", "K-36"))
        out = self.flow("start", "K-36", "--cut", "c/F8").stdout
        wt = pathlib.Path(out.strip().splitlines()[-1].split("：", 1)[-1].strip())
        self.assertEqual((wt / "tickets/K-36.md").read_text(), "from c/F8\n")
        self.assertIn("K-36 test:", self.git(wt, "log", "-1", "--format=%s"))

    def test_34b_screen_ticket_needs_decider_seen_before_start(self):
        """画面を持つチケットは、切る段の枝の下絵と決めを決める人が見た記録（seen）が無ければ始まらない。画面の無いチケットは止めない"""
        self.git(self.repo, "branch", "c/F7", "work")
        cut = self.tmp / "cut7"
        self.git(self.repo, "worktree", "add", "-q", str(cut), "c/F7")
        self.write(cut, {"tickets/K-41.md": ticket("K-41", ["K41-UI-001"], ["tests/test_k_41.py"]), "tests/test_k_41.py": "def test_K41_UI_001(): pass  # K41-UI-001\n",
                         "tickets/K-42.md": ticket("K-42", ["K42-API-001"], ["tests/test_k_42.py"], changes=["src/api.py"]), "tests/test_k_42.py": "def test_K42_API_001(): pass  # K42-API-001\n"})
        self.git(cut, "add", "-A")
        subprocess.run(["git", "-C", str(cut), "commit", "-qm", "F7 cut: 切る"], env=self.env, check=True)
        self.flow("queue", "add", "K-41", "K-42")
        for t in ("K-41", "K-42"):
            self.flow("cut-review", t, "--cut", "c/F7", "--report", self.cut_report(self.tmp / f"R-{t}.md", "c/F7", t))
        out = self.flow("start", "K-41", "--cut", "c/F7", ok=False)
        self.assertIn("決める人がまだ見ていない", out.stderr)
        self.flow("start", "K-42", "--cut", "c/F7")                           # 画面の無いチケットは止めない
        self.assertIn("--answer", self.flow("seen", "c/F7", ok=False).stderr)  # 答えの無い記録は書けない
        self.flow("seen", "c/F7", "--answer", "answer=abc123 下絵 OK", "--page", "docs/mock.html")
        self.flow("start", "K-41", "--cut", "c/F7")

    def test_34c_screen_is_judged_by_things_not_row_names(self):
        """画面を持つかは行の名前だけで決めない：行が -UI- でなくても、変えるファイルが画面の置き場（weight.groups.web）なら画面のチケット"""
        self.write(self.repo, {"ticket-flow.yaml": CONFIG + "weight:\n  groups:\n    web: [\"web/**\"]\n  max: 0\n"})
        subprocess.run(["git", "-C", str(self.repo), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "chore: groups"], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)
        self.git(self.repo, "branch", "c/F6", "work")
        cut = self.tmp / "cut6"
        self.git(self.repo, "worktree", "add", "-q", str(cut), "c/F6")
        self.write(cut, {"tickets/K-43.md": ticket("K-43", ["K43-API-001"], ["tests/test_k_43.py"], changes=["web/page.tsx"]), "tests/test_k_43.py": "def test_K43_API_001(): pass  # K43-API-001\n"})
        self.git(cut, "add", "-A")
        subprocess.run(["git", "-C", str(cut), "commit", "-qm", "F6 cut: 切る"], env=self.env, check=True)
        self.flow("queue", "add", "K-43")
        self.flow("cut-review", "K-43", "--cut", "c/F6", "--report", self.cut_report(self.tmp / "R-K-43.md", "c/F6", "K-43"))
        self.assertIn("決める人がまだ見ていない", self.flow("start", "K-43", "--cut", "c/F6", ok=False).stderr)
class JudgeSkip(unittest.TestCase):
    def test_judge_skip_rows_are_not_judged(self):
        import sys
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
        import common
        cfg = {"tickets": {"row_pattern": "{nodash}-[A-Z]+-\\d+", "fields": {"tests": "tests", "changes": "changes", "depends_on": "depends_on"}}}
        md = "| K9-API-001 | a |\n| K9-STG-01 | b |\n| K9-STG-02 | c |\n```judge-skip\n- K9-STG-01: 取り込みの後の回で決める\n- K9-STG-02:\n- K8-STG-01: よそ\n```\n"
        t = common.parse_ticket(md, "K-9", cfg)
        self.assertEqual(t["rows"], ["K9-API-001", "K9-STG-02"])  # 訳の無い行は外さない
        self.assertEqual(t["judge_skip"], ["K9-STG-01"])

if __name__ == "__main__":
    unittest.main(verbosity=2)
