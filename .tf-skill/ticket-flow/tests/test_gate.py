#!/usr/bin/env python3
"""関門の検査の唯一の一覧（scripts/gate.py）。切る段と作る段の入口が同じ物を全部流す（2026-12-04・v1.0.4 K-1461・K-1499）。土台は test_returns.py（本物の git）。

g1 F1（行が tests: の試験に出てこない）は切る段の cut-review --check で赤（前は作る段の入口で初めて赤）
g2 重さ（weight.max を超える）は切る段の cut-review --check で赤（前は作る段の入口で初めて赤）
g3 start --cut は関門の一覧を全部流す（記録の後に増えた重さの設定でも止める。前は登録先・形・手順・版の段の形だけ）
g4 作る段の入口（write → review）も同じ一覧（書く段で changes: を変えて登録先が抜けたら止める。前は F1 と重さだけ）
g6 check_on: ci の記録は、新しい順に今の版の artifact を選び、手元の記録と同じ関門の結果を書く（start --cut が重い検査の結果で止まらない）。
   重い検査の結果が台の結果に無ければ記録しない（記録の道と始める道が gate.heavy_missing の同じ物を見る・K-1499・K-1442）
g5 片方にだけ検査がある形を赤にする：gate.py の表の検査を gate.py の外から呼ばない・入口は gate.run だけを呼ぶ

  python3 tests/test_gate.py
"""
from __future__ import annotations

import ast
import pathlib
import subprocess
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_returns  # noqa: E402
from test_returns import test_file, tk  # noqa: E402

S = pathlib.Path(__file__).resolve().parents[1] / "scripts"
WEIGHT = "weight:\n  groups: {web: ['web/**'], db: ['db/**']}\n  max: 1\n"


class Gate(test_returns.Returns):
    def one(self, name: str, tid: str, rows: list[str], changes: list[str], test_rows: list[str] | None = None):
        n = tid.split("-")[1]
        self.cut(name, {f"tickets/{tid}.md": tk(tid, rows, [f"tests/test_k_{n}.py"], changes),
                        f"tests/test_k_{n}.py": test_file(rows if test_rows is None else test_rows)})
        self.flow("queue", "add", tid)

    # ── g1 ──
    def test_g1_row_missing_from_tests_is_red_at_cut(self):
        self.one("G1", "K-401", ["K401-API-001", "K401-API-002"], ["src/a.py"], test_rows=["K401-API-001"])
        out = self.flow("cut-review", "K-401", "--cut", "c/G1", "--check", ok=False)
        self.assertIn("RED K-401", out.stdout)
        self.assertIn("K401-API-002", out.stdout)
        self.assertIn("試験のどれにも出てこない", out.stdout)
        self.assertNotIn("K-401", self.cut_review("K-401", "G1", ok=False).stdout)   # 記録もしない
        self.assertNotIn("K-401", self.state().get("cut_reviews", {}))

    # ── g2 ──
    def test_g2_heavy_ticket_is_red_at_cut(self):
        self.set_config(WEIGHT)
        self.one("G2", "K-402", ["K402-API-001"], ["web/page.tsx", "db/0001.sql"])
        out = self.flow("cut-review", "K-402", "--cut", "c/G2", "--check", ok=False)
        self.assertIn("RED K-402", out.stdout)
        self.assertIn("重すぎる", out.stdout)
        self.assertIn("db, web", out.stdout)

    # ── g3 ──
    def test_g3_start_cut_runs_the_whole_gate(self):
        self.one("G3", "K-403", ["K403-API-001"], ["web/page.tsx", "db/0001.sql"])
        self.cut_review("K-403", "G3")                                        # 重さの設定が無いうちに記録した
        self.set_config(WEIGHT)
        self.flow("seen", "c/G3", "--answer", "見た")                         # 画面の置き場を触る葉（下絵の確かめは別の関門）
        out = self.start_cut("K-403", "G3", ok=False)
        self.assertIn("重すぎる", out.stderr)
        self.assertNotIn("K-403", self.state().get("tickets", {}))            # 始めていない（列に戻る）

    # ── g4 ──
    def test_g4_build_entry_runs_the_same_gate_on_the_leaf(self):
        self.set_config("touch_rules:\n  - {when: {changes: 'db/migrations/**'}, needs: [db/index.txt], why: migration → 一覧}\n")
        self.one("G4", "K-404", ["K404-API-001"], ["src/app.py"])
        self.cut_review("K-404", "G4")
        wt = self.start_cut("K-404", "G4")
        md = (wt / "tickets/K-404.md").read_text().replace("changes: [src/app.py]", "changes: [src/app.py, db/migrations/0001.sql]")
        self.commit(wt, "K-404 test: 書く段で changes: を変えた", {"tickets/K-404.md": md})
        out = self.flow("advance", "K-404", "review", cwd=wt, ok=False)
        self.assertIn("migration → 一覧", out.stderr)
        self.assertIn("db/index.txt", out.stderr)
        md = md.replace("db/migrations/0001.sql]", "db/migrations/0001.sql, db/index.txt]")
        self.commit(wt, "K-404 test: 登録先を足す", {"tickets/K-404.md": md})
        self.flow("advance", "K-404", "review", cwd=wt)

    # ── g6 ──
    def test_g6_ci_record_uses_newest_artifact_of_this_version_and_same_checks(self):
        import json  # noqa: PLC0415
        import os  # noqa: PLC0415
        import zipfile  # noqa: PLC0415
        rows = {"K-411": ["K411-API-001"], "K-412": ["K412-API-001"]}
        self.cut("G6", {**{f"tickets/{k}.md": tk(k, r, [f"tests/test_k_{k[2:]}.py"], [f"src/{k[2:]}.py"]) for k, r in rows.items()},
                        **{f"tests/test_k_{k[2:]}.py": test_file(r) for k, r in rows.items()}})
        self.flow("queue", "add", "K-411", "K-412")
        z, gh = self.tmp / "arts", self.tmp / "ghbin"
        z.mkdir()
        gh.mkdir()
        (gh / "gh").write_text("#!/usr/bin/env python3\nimport sys,os,re,pathlib\nu=sys.argv[-1]\nz=pathlib.Path(os.environ['Z'])\n"
                               "m=re.search(r'name=([\\w-]+)',u)\n"
                               "if m:\n  f=z/(m.group(1)+'.json'); print(f.read_text() if f.exists() else '{\"artifacts\":[]}')\n"
                               "else:\n  sys.stdout.buffer.write((z/u.split('/')[-2]).read_bytes())\n")
        (gh / "gh").chmod(0o755)
        self.env = {**self.env, "PATH": f"{gh}:{self.env['PATH']}", "Z": str(z)}
        (self.repo / ".ticket-flow").mkdir(exist_ok=True)
        (self.repo / ".ticket-flow" / "local.yaml").write_text(
            "ci: {targets: [{name: big, remote: origin, repo: o/big, capacity: 4}]}\n"
            "cut: {check_on: ci, check_cmd: 'true {ids}', smoke: 'true {tests}'}\n")
        sha = os.popen(f"git -C {self.repo} rev-parse c/G6").read().strip()
        smoke = {"smoke": {"ok": True, "at": "x", "carried": [], "checked": []}}
        sys.path.insert(0, str(S))
        import cutstage  # noqa: PLC0415
        from common import Ctx  # noqa: PLC0415
        mark = cutstage.skill_mark(Ctx(self.repo))                                       # 今のスキルで流した結果（ci_result が見る）

        def art(aid: str, tid: str, ver: str, res: dict | None) -> dict:
            with zipfile.ZipFile(z / aid, "w") as f:
                f.writestr(f"cutcheck-{tid}.txt", f"版 c/G6 {ver}\nスキル {mark}\nOK  {tid}\n" + (f"結果 {tid} {json.dumps(res, ensure_ascii=False)}\n" if res is not None else ""))
            return {"id": aid, "created_at": f"2026-12-0{1 if ver != sha else 4}T00:00:00Z", "expired": False}
        # 古い版の物が先に並んでも、新しい順で今の版の物を使う
        (z / "cutcheck-K-411.json").write_text(json.dumps({"artifacts": [art("old411", "K-411", "0" * 40, {}), art("new411", "K-411", sha, {"touch": [], **smoke})]}))
        (z / "cutcheck-K-412.json").write_text(json.dumps({"artifacts": [art("new412", "K-412", sha, {"touch": []})]}))   # 重い検査の結果が無い
        out = self.flow("cut-review", "K-411", "K-412", "--cut", "c/G6", "--report", self.cut_report(self.tmp / "R6.md", "c/G6", "K-411"),
                        self.cut_report(self.tmp / "R6b.md", "c/G6", "K-412"), ok=False)
        self.assertIn("K-412：台の回の結果に、切る段の検査 smoke の結果が無い", out.stderr)
        checks = self.state()["cut_reviews"]["K-411"]["checks"]
        self.assertEqual((checks["smoke"]["ok"], checks["ci"]), (True, "o/big cutcheck-K-411 new411"))
        self.assertNotIn("K-412", self.state()["cut_reviews"])
        self.start_cut("K-411", "G6")                                         # 始める道も同じ物（heavy_missing）を見て通る

    # ── g7 葉を合わせると壊れる物を切る段で止める（持ち主の二重・下書きの木の作り手・大きすぎるファイル）──
    def test_g7_version_wide_checks_at_cut(self):
        self.set_config("cut: {owned_fields: [apis], integration_check: 'test ! -f gen/BAD'}\n")
        self.cut("G7", {"tickets/K-421.md": tk("K-421", ["K421-API-001"], ["tests/test_k_421.py"], ["src/a.py"], ["apis: [POST /x]"]),
                        "tests/test_k_421.py": test_file(["K421-API-001"]),
                        "tickets/K-422.md": tk("K-422", ["K422-API-001"], ["tests/test_k_422.py"], ["src/b.py"], ["apis: [POST /x, GET /y]"]),
                        "tests/test_k_422.py": test_file(["K422-API-001"]), "gen/BAD": "x\n", "src/b.py": "x = 1\n" * 710})
        self.flow("queue", "add", "K-421", "K-422")
        out = self.flow("cut-review", "K-421", "K-422", "--cut", "c/G7", "--check", ok=False).stdout
        self.assertIn("持ち主が二重（R-228）：apis: POST /x（K-421, K-422）", out)
        self.assertIn("cut.integration_check が赤", out)
        self.assertIn("src/b.py（710 行）", out)
        self.cut("G7", {"tickets/K-422.md": tk("K-422", ["K422-API-001"], ["tests/test_k_422.py"], ["src/b.py"], ["apis: [GET /y]"],
                                               body="\n## 分ける手順\n- 読む所を src/b_read.py に移す\n")})
        self.git(self.tmp / "cut-G7", "rm", "-q", "gen/BAD")
        self.git(self.tmp / "cut-G7", "commit", "-qm", "G7 cut: 直す")
        self.flow("cut-review", "K-421", "K-422", "--cut", "c/G7", "--check")
        self.assertNotIn("持ち主の二重", self.flow("report").stdout)

    # ── g8 作る人の環境：start は依存を置けなければ始めない・verify --self は型と整形が通ったときだけ ──
    def test_g8_leaf_environment_is_required(self):
        self.one("G8", "K-431", ["K431-API-001"], ["src/app.py"])
        self.cut_review("K-431", "G8")
        self.set_config("start: {prepare: 'false'}\nbuild: {self_checks: ['true', 'test -f .ticket-flow-out/READY']}\n")
        out = self.start_cut("K-431", "G8", ok=False)
        self.assertIn("start.prepare の命令が赤", out.stderr)
        self.assertIn("K-431", self.state()["queue"])                                   # 作りかけを消して列に戻した
        self.set_config("start: {prepare: 'mkdir -p .ticket-flow-out && touch .ticket-flow-out/deps'}\nbuild: {self_checks: ['true', 'test -f .ticket-flow-out/READY']}\n")
        wt = self.start_cut("K-431", "G8")
        self.assertTrue((wt / ".ticket-flow-out" / "deps").is_file())   # 依存の置き場（作り物：gitignore の中）
        self.flow("advance", "K-431", "review", cwd=wt)
        self.flow("advance", "K-431", "build", cwd=wt)
        self.commit(wt, "K-431 feat: 作る", {"src/app.py": "VALUE = 31\n"})
        out = self.done_build("K-431", wt, ok=False)
        self.assertIn("build.self_checks の命令が赤（test -f .ticket-flow-out/READY", out.stderr)
        (wt / ".ticket-flow-out" / "READY").write_text("1")
        self.done_build("K-431", wt)

    # ── g9 切る段の枝へ、本線に在るチケットの md を持ち主（葉の changes:）無しに替えるコミットはフックが止める ──
    def test_g9_cut_commit_without_owner_is_stopped_by_hook(self):
        self.write(self.repo, {"tickets/K-440.md": tk("K-440", ["K440-API-001"], ["tests/test_k_440.py"], ["src/x.py"])})
        subprocess.run(["git", "-C", str(self.repo), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "K-440 chore: 本線に在るチケット"], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)
        self.one("G9", "K-441", ["K441-API-001"], ["src/app.py"])
        p = self.tmp / "cut-G9"
        self.write(p, {"tickets/K-440.md": tk("K-440", ["K440-API-001"], ["tests/test_k_440.py"], ["src/x.py", "src/y.py"])})
        self.git(p, "add", "-A")
        r = subprocess.run(["git", "-C", str(p), "commit", "-qm", "G9 cut: K-440 を替える"], env=self.env, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("tickets/K-440.md", r.stderr)                                       # 持ち主の無い替えはコミットした所で止まる
        self.write(p, {"tickets/K-441.md": tk("K-441", ["K441-API-001"], ["tests/test_k_441.py"], ["src/app.py", "tickets/K-440.md"])})
        self.git(p, "add", "-A")
        subprocess.run(["git", "-C", str(p), "commit", "-qm", "G9 cut: K-441 が K-440 の替えを運ぶ"], env=self.env, check=True)

    # ── g10 切る段で書いた試験にプロジェクトの試験の形の検査を流す（R-235）──
    def test_g10_test_shape_checks_run_at_cut(self):
        self.set_config("cut: {test_shape_checks: ['! grep -n waitForTimeout {files}']}\n")
        self.one("G10", "K-451", ["K451-API-001"], ["src/a.py"])
        self.cut("G10", {"tests/test_k_451.py": test_file(["K451-API-001"], extra=" waitForTimeout(500)")})
        out = self.flow("cut-review", "K-451", "--cut", "c/G10", "--check", ok=False).stdout
        self.assertIn("試験の形の検査に合わない（R-235", out)
        self.assertIn("waitForTimeout", out)
        self.cut("G10", {"tests/test_k_451.py": test_file(["K451-API-001"])})
        self.flow("cut-review", "K-451", "--cut", "c/G10", "--check")

    # ── g11 止まった前の担当の受け持ちを PM が名指しで付け替える（記録に残す・K-1463）──
    def test_g11_take_over_a_stalled_maker(self):
        self.one("G11", "K-461", ["K461-API-001"], ["src/app.py"])
        self.cut_review("K-461", "G11")
        self.flow("start", "K-461", "--cut", "c/G11", "--by", "old-maker")
        out = self.flow("start", "K-461", "--by", "new-maker", ok=False)
        self.assertIn("--take-over old-maker", out.stderr)
        self.assertIn("--why", self.flow("start", "K-461", "--by", "new-maker", "--take-over", "old-maker", ok=False).stderr)
        self.flow("start", "K-461", "--by", "new-maker", "--take-over", "old-maker", "--why", "前の PM の担当が止まった")
        y = self.state()["tickets"]["K-461"]
        self.assertEqual((y["making"], y["taken_by"]), ("new-maker", "new-maker"))
        self.assertIn("old-maker から new-maker に付け替えた：前の PM の担当が止まった", y["history"][-1]["note"])

    # ── g12 直した人が台に --check を出して結果を待つ（--wait）・先頭が進んでもこの葉の持ち物が同じなら記録に使う（2026-12-05 代表）──
    def test_g12_wait_for_ci_check_and_accept_same_holdings(self):
        import json  # noqa: PLC0415
        import sys  # noqa: PLC0415
        import zipfile  # noqa: PLC0415
        rows = ["K471-API-001"]
        self.cut("G12", {"tickets/K-471.md": tk("K-471", rows, ["tests/test_k_471.py"], ["src/471.py"]), "tests/test_k_471.py": test_file(rows)})
        self.flow("queue", "add", "K-471")
        z, gh = self.tmp / "arts", self.tmp / "ghbin"
        z.mkdir()
        gh.mkdir()
        (gh / "gh").write_text("#!/usr/bin/env python3\nimport sys,os,re,pathlib\nu=sys.argv[-1]\nz=pathlib.Path(os.environ['Z'])\n"
                               "m=re.search(r'name=([\\w-]+)',u)\n"
                               "if m:\n  f=z/(m.group(1)+'.json'); print(f.read_text() if f.exists() else '{\"artifacts\":[]}')\n"
                               "else:\n  sys.stdout.buffer.write((z/u.split('/')[-2]).read_bytes())\n")
        (gh / "gh").chmod(0o755)
        self.env = {**self.env, "PATH": f"{gh}:{self.env['PATH']}", "Z": str(z), "TICKET_FLOW_CI_POLL": "0"}
        (self.repo / ".ticket-flow").mkdir(exist_ok=True)
        (self.repo / ".ticket-flow" / "local.yaml").write_text(
            "ci: {targets: [{name: big, remote: origin, repo: o/big, capacity: 4}]}\n"
            f"cut: {{check_on: ci, check_cmd: 'python3 {z}/put.py {{ids}}', check_wait_min: 1}}\n")
        sys.path.insert(0, str(S))
        import cutcheck  # noqa: PLC0415
        import cutstage  # noqa: PLC0415
        from common import Ctx  # noqa: PLC0415
        blobs = cutcheck.cut_blobs(Ctx(self.repo), "K-471", "c/G12")[0]
        mark = cutstage.skill_mark(Ctx(self.repo))
        # 台の作り物：出されたら、古い版の行と今の持ち物の印を持つ結果を置く（ほかの人のコミットで先頭が進んだ形）。
        # もっと新しい a0 は同じ持ち物でも前のスキルで流した赤：使い回さない（2026-12-05 PM11）
        (z / "put.py").write_text("import json, zipfile, pathlib, sys\nz = pathlib.Path(__file__).parent\n"
                                  f"blobs = {json.dumps(blobs)!r}\nmark = {mark!r}\n"
                                  "for a, m, r in (('a1', mark, 'OK  K-471'), ('a0', '0' * 16, 'RED K-471: R-095 前のスキル')):\n"
                                  "    with zipfile.ZipFile(z / a, 'w') as f:\n"
                                  "        f.writestr('cutcheck-K-471.txt', '版 c/G12 ' + '0' * 40 + '\\nスキル ' + m + '\\n' + r + '\\n印 K-471 ' + blobs + '\\n結果 K-471 {\"touch\": []}\\n')\n"
                                  "(z / 'cutcheck-K-471.json').write_text(json.dumps({'artifacts': [{'id': 'a0', 'created_at': 'y', 'expired': False},\n"
                                  "                                                                {'id': 'a1', 'created_at': 'x', 'expired': False}]}))\n")
        out = self.flow("cut-review", "K-471", "--cut", "c/G12", "--check", "--wait")
        self.assertIn("OK  K-471", out.stdout)                                           # 結果まで待って手元に出す
        self.flow("cut-review", "K-471", "--cut", "c/G12", "--report", self.cut_report(self.tmp / "R12.md", "c/G12", "K-471"))
        self.assertEqual(self.state()["cut_reviews"]["K-471"]["checks"]["ci"], "o/big cutcheck-K-471 a1")   # 先頭が進んでも同じ持ち物なら記録

    # ── g13 PM が名指しで起こしたレビューの人を記録する（動いている人として数える・R-242）──
    def test_g13_named_reviewer_is_recorded(self):
        wt = self.new_ticket("K-481")
        self.to_build("K-481", wt)
        self.implement(wt, "K-481")
        self.done_build("K-481", wt)
        self.flow("next", "--review", "--id", "K-481", "--by", "R1")
        self.assertEqual(self.state()["tickets"]["K-481"]["review_by"], "R1")
        self.assertIn("R1", self.flow("next", "--review", "--id", "K-481", "--by", "R2", ok=False).stderr)   # ほかの人が受け持っている

    # ── g14 大きすぎるファイルは書くコードだけ数える（錠・生成物・設定 cut.big_file_skip は数えない）──
    def test_g14_big_files_count_only_code(self):
        self.set_config("cut: {big_file_skip: ['docs/**', '*.csv']}\nchanges_ignore: [gen/**]\n")
        rows = ["K491-API-001"]
        big = "x\n" * 710
        self.cut("G14", {"tickets/K-491.md": tk("K-491", rows, ["tests/test_k_491.py"],
                                                ["pnpm-lock.yaml", "gen/out.json", "docs/design.md", "data/t.csv", "src/c.py"]),
                         "tests/test_k_491.py": test_file(rows), "pnpm-lock.yaml": big, "gen/out.json": big,
                         "docs/design.md": big, "data/t.csv": big, "src/c.py": big})
        self.flow("queue", "add", "K-491")
        out = self.flow("cut-review", "K-491", "--cut", "c/G14", "--check", ok=False).stdout
        self.assertIn("src/c.py（710 行）", out)
        for f in ("pnpm-lock.yaml", "gen/out.json", "docs/design.md", "data/t.csv"):
            self.assertNotIn(f"{f}（", out)

    # ── g15 切る段も同じ列：係の枝で書き、c/<版> には来た順に今の先頭に合わせ直して入れる・c/<版> への直のコミットは止める（R-243）──
    def test_g15_cut_lanes_enter_in_order(self):
        rows = ["K501-API-001"]
        self.cut("G15", {"tickets/K-501.md": tk("K-501", rows, ["tests/test_k_501.py"], ["src/501.py"]), "tests/test_k_501.py": test_file(rows)})
        self.set_config("cut: {lanes: true}\n")
        base = self.tmp / "cut-G15"
        self.write(base, {"notes.txt": "直\n"})
        self.git(base, "add", "-A")
        r = subprocess.run(["git", "-C", str(base), "commit", "-qm", "G15 cut: 直に"], env=self.env, capture_output=True, text=True)
        self.assertIn("係の枝", r.stderr)                                                  # c/<版> と共有の作業場所への直のコミットは止まる
        self.git(base, "reset", "-q", "--hard")

        def lane(name: str, files: dict) -> pathlib.Path:
            w = self.tmp / f"lane-{name}"
            self.git(self.repo, "worktree", "add", "-q", "-b", f"c/G15-{name}", str(w), "c/G15")
            self.write(w, files)
            self.git(w, "add", "-A")
            subprocess.run(["git", "-C", str(w), "commit", "-qm", f"G15 cut: {name}"], env=self.env, check=True)
            return w
        wx = self.tmp / "lane-bad"                                                        # <名前> に - があると版の名前がずれる：コミットで止まる
        self.git(self.repo, "worktree", "add", "-q", "-b", "c/G15-pm10-x1", str(wx), "c/G15")
        self.write(wx, {"x.txt": "1\n"})
        self.git(wx, "add", "-A")
        r = subprocess.run(["git", "-C", str(wx), "commit", "-qm", "G15 cut: x"], env=self.env, capture_output=True, text=True)
        self.assertIn("英小文字と数字だけ", r.stderr)
        r2, r3 = ["K502-API-001"], ["K503-API-001"]
        lane("w1", {"tickets/K-502.md": tk("K-502", r2, ["tests/test_k_502.py"], ["src/502.py"]), "tests/test_k_502.py": test_file(r2),
                    "shared.txt": "w1\n"})
        w2 = lane("w2", {"tickets/K-503.md": tk("K-503", r3, ["tests/test_k_503.py"], ["src/503.py"]), "tests/test_k_503.py": test_file(r3),
                         "shared.txt": "w2\n"})
        out = self.merge(ok=False)                                                        # 来た順：w1 が入り、w2 は同じ所でぶつかる
        files = self.git(self.repo, "ls-tree", "-r", "--name-only", "c/G15").split()
        self.assertIn("tickets/K-502.md", files)
        self.assertNotIn("tickets/K-503.md", files)
        self.assertIn("係の枝 c/G15-w2 を c/G15 に入れるとぶつかる", out.stdout + out.stderr)
        m = subprocess.run(["git", "-C", str(w2), "merge", "-q", "c/G15"], env=self.env, capture_output=True, text=True)
        self.assertNotEqual(m.returncode, 0)
        self.write(w2, {"shared.txt": "w1\nw2\n"})                                        # 書いた人が自分の係の枝で解く
        self.git(w2, "add", "-A")
        subprocess.run(["git", "-C", str(w2), "commit", "-qm", "G15 cut: c/G15 を取り込んで解く"], env=self.env, check=True)
        self.merge()
        files = self.git(self.repo, "ls-tree", "-r", "--name-only", "c/G15").split()
        self.assertIn("tickets/K-503.md", files)
        self.assertEqual(self.git(self.repo, "show", "c/G15:shared.txt"), "w1\nw2")

    # ── g16 入れる前に、今入っているスキルとの差で新しく赤になる葉を数える（setup.py impact・R-244）──
    def test_g16_impact_counts_only_new_reds(self):
        self.new_ticket("K-521")
        self.set_config("touch_rules:\n  - {when: {changes: 'src/**'}, needs: [reg.txt], why: 台帳}\n")
        impact = lambda against: subprocess.run([sys.executable, str(S / "setup.py"), "impact", "--root", str(self.repo), "--against", str(against)],  # noqa: E731
                                                cwd=self.repo, env=self.env, capture_output=True, text=True)
        r = impact(self.tmp / "none")                                                     # 今入っているスキルが無い形：全部が新しい赤
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("赤 K-521", r.stdout)
        self.assertIn("新しく赤になる葉 1 本", r.stdout)
        r = impact(S.parent)                                                              # 同じスキルなら新しい赤は 0
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("新しく赤になる葉 0 本", r.stdout)

    # ── g17 葉は生成物をコミットしない・断片で書く本体に直に書かない（入れる列が段で作り直す・R-246）──
    def test_g17_leaf_must_not_commit_generated_lock_or_fragment_body_kaname_clashes_495_to_0(self):
        self.set_config("changes_ignore: [gen/**]\nfragment_only: [docs/errors.md]\ncut: {lock_files: [deps.lock]}\n")
        wt = self.new_ticket("K-531")
        self.to_build("K-531", wt)
        self.commit(wt, "K-531 feat: 作る", {"src/app.py": "VALUE = 31\n", "gen/out.ts": "x\n", "docs/errors.md": "E-1\n", "deps.lock": "x\n"})
        out = self.done_build("K-531", wt, ok=False)
        self.assertIn("生成物をコミットしている：deps.lock, gen/out.ts", out.stderr)
        self.assertIn("断片で書く本体に直に書いている：docs/errors.md", out.stderr)
        self.git(wt, "rm", "-q", "gen/out.ts", "docs/errors.md", "deps.lock")
        self.git(wt, "commit", "-qm", "K-531 fix: 生成物と本体を外す")
        # 段の枝（ほかの葉が作り直した生成物）を合わせても、その版のままなら葉の物でない（2026-12-05 PM11・K-1422）
        self.git(wt, "checkout", "-qb", "side-531")
        self.commit(wt, "K-599 docs: 段の枝で生成物を作り直す", {"gen/out.ts": "made by stage\n"})
        self.git(wt, "checkout", "-q", "-")
        self.git(wt, "merge", "-q", "--no-ff", "-m", "K-531 merge: 段の枝の今の先頭と合わせる", "side-531")
        self.done_build("K-531", wt)

    # ── g18 台に載せる枝をスキルが作って上げてから --check を出す（手の台本で作らない・PM10・R-245）──
    def test_g18_ci_branch_is_built_and_pushed_by_the_skill(self):
        rows = ["K541-API-001"]
        self.cut("G18", {"tickets/K-541.md": tk("K-541", rows, ["tests/test_k_541.py"], ["src/541.py"]), "tests/test_k_541.py": test_file(rows),
                         "ci/cutcheck.yml": "on: push\n"})
        self.flow("queue", "add", "K-541")
        (self.repo / "answers.jsonl").write_text('{"id": "abcdef012345"}\n')
        (self.repo / ".ticket-flow").mkdir(exist_ok=True)
        (self.repo / ".ticket-flow" / "local.yaml").write_text(
            "ci: {targets: [{name: big, remote: origin, repo: o/big, capacity: 4}]}\n"
            "cut: {check_on: ci, check_cmd: 'true {ids}', ci_workflow: ci/cutcheck.yml, ci_root_files: [answers.jsonl]}\n")
        self.write(self.repo, {"ci/cutcheck.yml": "on: push\n"})
        self.flow("cut-review", "K-541", "--cut", "c/G18", "--check")
        name = "cc/" + self.git(self.repo, "rev-parse", "--short=8", "c/G18")
        files = self.sh(["git", "--git-dir", str(self.remote), "ls-tree", "-r", "--name-only", name]).stdout.split()
        self.assertIn(".github/workflows/cutcheck.yml", files)
        self.assertIn(".tf-skill/ticket-flow/scripts/flow.py", files)
        self.assertIn(".tf-skill/test-verification/scripts/pattern_gate.py", files)   # 決まりが使うほかのスキルも載せる（台で R-095 が赤になった）
        self.assertIn(".tf-state/state.json", files)
        self.assertIn(".tf-root/answers.jsonl", files)
        self.assertIn("tickets/K-541.md", files)                                          # 切る段の版の上に載せた
        self.assertTrue(self.sh(["git", "--git-dir", str(self.remote), "rev-parse", "--verify", "refs/heads/c/G18"]).stdout.strip())

    # ── g19 持ち込みだけのコミットではレビューをやり直させない・記録で入れ直しになる葉を --check が先に出す（2026-12-05 PM10）──
    def test_g19_carried_only_skips_rereview_and_check_counts_reentry(self):
        import json  # noqa: PLC0415
        rows = ["K551-API-001"]
        self.cut("G19", {"tickets/K-551.md": tk("K-551", rows, ["tests/test_k_551.py"], ["src/551.py"]), "tests/test_k_551.py": test_file(rows)})
        self.flow("queue", "add", "K-551")
        self.cut_review("K-551", "G19")
        wt = self.start_cut("K-551", "G19")
        reviewed = self.git(wt, "rev-parse", "HEAD")
        sp = self.repo / ".ticket-flow" / "state.json"
        st = json.loads(sp.read_text())
        st["tickets"]["K-551"]["staged"] = {"leaf": reviewed, "sha": reviewed}             # 段に入った葉として
        sp.write_text(json.dumps(st, ensure_ascii=False))
        self.cut("G19", {"tests/test_k_551.py": test_file(rows, " 切る段で直した")})
        out = self.flow("cut-review", "K-551", "--cut", "c/G19", "--check").stdout
        self.assertIn("記録すると段の枝で入れ直しになる葉 1 本：K-551（tests/test_k_551.py）", out)
        self.cut_review("K-551", "G19")                                                    # 精査し直して記録
        self.git(wt, "checkout", "c/G19", "--", "tests/test_k_551.py")
        self.git(wt, "commit", "-qm", "K-551 test: 切る段で精査し直した版を持ち込む")
        sys.path.insert(0, str(S))
        import flow_review  # noqa: PLC0415
        from common import Ctx  # noqa: PLC0415
        x = {**json.loads(sp.read_text())["tickets"]["K-551"]}
        self.assertTrue(flow_review.carried_only(Ctx(self.repo), x, reviewed))           # 持ち込みだけ：レビューをやり直さない
        self.commit(wt, "K-551 feat: 作る", {"src/551.py": "A = 1\n"})
        self.assertFalse(flow_review.carried_only(Ctx(self.repo), x, reviewed))          # 実装のファイルが変われば今どおり

    # ── g5 ──
    def test_g5_checks_live_only_in_the_gate_table(self):
        gate = (S / "gate.py").read_text(encoding="utf-8")
        tree = ast.parse(gate)
        tables = {n.targets[0].id for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
                  and n.targets[0].id in ("TICKET", "BRANCH", "HEAVY", "STATE", "COMMIT")}
        self.assertEqual(tables, {"TICKET", "BRANCH", "HEAVY", "STATE", "COMMIT"})
        entries = {fn.id for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in tables
                   for fn in ast.walk(n.value) if isinstance(fn, ast.Name) and fn.id not in tables}
        defs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        self.assertTrue({"f1", "weight", "touch", "rules", "landed", "hotspots", "smoke"} <= entries)
        inner = {c.func.attr for e in entries for c in ast.walk(defs[e]) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                 and isinstance(c.func.value, ast.Name) and c.func.value.id in ("cutcheck", "fixflow", "ticket_rules", "cutstage")}
        inner -= {"cut_tree", "raise_all", "needs_tree", "load", "locked", "test_files"}   # 道具（検査でない）
        self.assertTrue({"check_touch", "check_shapes", "check_ticket", "check_steps", "check", "search_recount", "check_landed_md",
                         "check_hotspots", "check_frozen", "check_scope", "check_prior", "run_smoke"} <= inner, inner)
        # 表の検査を gate.py の外から呼ぶ所があれば、片方の入口にだけ検査がある形（赤）
        outside = []
        for p in sorted(S.glob("*.py")):
            if p.name == "gate.py":
                continue
            for c in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
                if not isinstance(c, ast.Call):
                    continue
                f = c.func
                name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
                owner = f.value.id if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) else p.stem
                if name in inner and not (name == "check" and owner != "ticket_rules") and not (name == "check_frozen" and p.stem != "cutstage"):
                    outside.append(f"{p.name}:{c.lineno} {owner}.{name}")
                if name in entries and owner == "gate":
                    outside.append(f"{p.name}:{c.lineno} gate.{name}")
        self.assertEqual(outside, [], "関門の検査は gate.py の表だけから呼ぶ（入口は gate.run・gate.state_only）")
        # 入口はどれも gate.run を呼ぶ
        for mod, fn in (("cutstage", "red_of"), ("flow_take", "check_cut_review"), ("flow", "entry_gate")):
            body = next(n for n in ast.parse((S / f"{mod}.py").read_text(encoding="utf-8")).body if isinstance(n, ast.FunctionDef) and n.name == fn)
            calls = {f"{c.func.value.id}.{c.func.attr}" for c in ast.walk(body) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                     and isinstance(c.func.value, ast.Name)}
            self.assertIn("gate.run", calls, f"{mod}.{fn} が gate.run を呼ばない")
        adv = (S / "flow.py").read_text(encoding="utf-8")
        adv = adv[adv.index("def cmd_advance("):adv.index("def cmd_changes_add(")]
        self.assertEqual(len(re.findall(r"^\s+entry_gate\(c, st, tid, wt, x\)", adv, re.M)), 3, "write → review と review → build（前の形と一本の枝）の全部")


def load_tests(loader, _tests, _pattern):   # 土台の E2E の試験は流し直さない（この形の試験だけ）
    return unittest.TestSuite(Gate(n) for n in loader.getTestCaseNames(Gate) if n.startswith("test_g"))


if __name__ == "__main__":
    unittest.main()
