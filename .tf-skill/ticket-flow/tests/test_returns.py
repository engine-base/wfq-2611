#!/usr/bin/env python3
"""作る段からの戻りを無くす直し（design.md「作る段からの戻りを切る段で無くす」）の通しの試験。土台は test_e2e.py の E2E（本物の git）。

どの試験も、直す前の形（changes-add・test_registries・touch_rules・cut.* が無い・頭の欄だけで精査をやり直す・carry: を運ばない）では赤になる。

  python3 tests/test_returns.py
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_e2e import CONFIG, E2E, H, ticket  # noqa: E402


def tk(tid: str, rows: list[str], tests: list[str], changes: list[str], head: list[str] | None = None, body: str = "") -> str:
    md = ticket(tid, rows, tests, changes=changes)
    if head:
        md = md.replace("---\n## テスト", "\n".join(head) + "\n---\n## テスト", 1)
    return md + body


def test_file(rows: list[str], extra: str = "") -> str:
    return "".join(f"def test_{r.replace('-', '_')}():\n    assert True  # {r}{extra}\n" for r in rows)


SMOKE = """\
import pathlib, re, sys
from xml.sax.saxutils import escape, quoteattr
out, files = sys.argv[1], sys.argv[2:]
pathlib.Path(out + '.files').write_text(' '.join(files))
cases = []
for f in files:
    s = pathlib.Path(f).read_text()
    if 'NO_JUNIT' in s:
        sys.exit(3)
    if 'SETUP_BAD' in s:
        cases.append(('test_setup', 'relation "auth_users" does not exist'))
    elif 'HOOK_BAD' in s:
        cases.append(('beforeAll hook', 'boom'))
    elif 'PER_TEST' in s:   # 試験の関数ごとに 1 つ（行に RED があれば本体の赤）
        cases += [(m.group(1), 'expected 200, got 501' if 'RED' in m.group(0) else None) for m in re.finditer(r'def (test_\w+).*', s)]
    elif 'PASSES' in s:
        cases.append(('test_ok', None))
    else:
        cases.append(('test_body', 'expected 200, got 501'))
xml = '<testsuites><testsuite name="s">' + ''.join(
    f'<testcase classname="c" name="{escape(n)}">' + (f'<failure message={quoteattr(m)}/>' if m else '') + '</testcase>' for n, m in cases) + '</testsuite></testsuites>'
pathlib.Path(out).write_text(xml)
sys.exit(1 if any(m for _, m in cases) else 0)
"""


class Returns(E2E):
    # ── 道具 ──
    def set_config(self, extra: str, files: dict | None = None):
        self.write(self.repo, {"ticket-flow.yaml": CONFIG + extra, **(files or {})})
        subprocess.run(["git", "-C", str(self.repo), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-qm", "chore: 設定"], env={**self.env, "TICKET_FLOW_MERGE": "1"}, check=True)

    def cut(self, name: str, files: dict) -> pathlib.Path:
        p = self.tmp / f"cut-{name}"
        if not p.exists():
            self.git(self.repo, "branch", f"c/{name}", "work")
            self.git(self.repo, "worktree", "add", "-q", str(p), f"c/{name}")
        self.write(p, files)
        self.git(p, "add", "-A")
        subprocess.run(["git", "-C", str(p), "commit", "-qm", f"{name} cut: 切る"], env=self.env, check=True)
        return p

    def cut_review(self, tid: str, name: str, ok=True):
        return self.flow("cut-review", tid, "--cut", f"c/{name}", "--report", self.cut_report(self.tmp / f"R-{tid}.md", f"c/{name}", tid), ok=ok)

    def start_cut(self, tid: str, name: str, ok=True):
        out = self.flow("start", tid, "--cut", f"c/{name}", ok=ok)
        if not ok:
            return out
        return pathlib.Path(out.stdout.strip().splitlines()[-1].split("：", 1)[-1].strip())

    def commit(self, wt, msg, files):
        self.write(wt, files)
        self.git(wt, "add", "-A")
        self.git(wt, "commit", "-qm", msg)

    def state(self) -> dict:
        return json.loads((self.repo / ".ticket-flow" / "state.json").read_text())

    # ── 1. 作る段で changes: の外の試験でないファイルが要ったら、書く段に戻さずに足す ──
    def test_r1_changes_add_keeps_ticket_in_build_and_is_listed_for_review(self):
        wt = self.new_ticket("K-51")
        self.to_build("K-51", wt)
        self.commit(wt, "K-51 feat: 作る", {"src/app.py": "VALUE = 2\n", "src/registry.txt": "K-51\n"})
        out = self.done_build("K-51", wt, ok=False)                          # 直す前：ここで書く段に戻すしかなかった
        self.assertIn("changes-add", out.stderr)
        out = self.flow("changes-add", "K-51", "tests/test_k_51.py", "--why", "試験も足したい", ok=False)
        self.assertIn("試験のファイル", out.stderr)                           # 試験は足せない（軸 A1）
        out = self.flow("changes-add", "K-51", "src/registry.txt", ok=False)
        self.assertIn("--why", out.stderr)
        self.flow("changes-add", "K-51", str(wt / "src/registry.txt"), "--why", "口の台帳に 1 行足す")
        self.done_build("K-51", wt)
        shown = self.flow("show", "K-51").stdout                             # レビューが見る一覧
        self.assertIn("src/registry.txt — 口の台帳に 1 行足す", shown)
        self.flow("advance", "K-51", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q.md"), cwd=wt)
        self.merge("K-51")
        h = self.state()["tickets"]["K-51"]["history"]
        self.assertFalse([e for e in h if e["to"] == "write" and e["from"]])  # 書く段に戻っていない
        rep = self.flow("report").stdout
        self.assertIn("切る段で漏れた登録先", rep)
        self.assertIn("touch_rules に無い（足す候補）：K-51:src/registry.txt", rep)

    # ── 2. 試験の形をした登録先は、作る段でもフックの鍵の外で足せる・取り込みの凍結に数えない ──
    def test_r2_test_registries_are_outside_the_lock(self):
        self.set_config("test_registries: [tests/registry/**]\n", {"tests/registry/targets.py": "TARGETS = []\n"})
        wt = self.new_ticket("K-52")
        self.to_build("K-52", wt)
        hook = lambda f: subprocess.run([sys.executable, str(H / "tests_lock.py")], cwd=wt, env=self.env, capture_output=True, text=True,
                                        input=json.dumps({"tool_name": "Edit", "tool_input": {"file_path": str(wt / f)}, "cwd": str(wt)}))
        self.assertEqual(hook("tests/registry/targets.py").returncode, 0, "登録先は作る段でも書ける")
        self.assertEqual(hook("tests/test_k_52.py").returncode, 2, "試験は今までどおり鍵")
        self.commit(wt, "K-52 feat: 作る・的に 1 行", {"src/app.py": "VALUE = 2\n", "tests/registry/targets.py": "TARGETS = ['k52']\n"})
        self.done_build("K-52", wt)
        self.assertIn("tests/registry/targets.py", self.flow("show", "K-52").stdout)
        self.flow("advance", "K-52", "merge", "--report", self.report(wt / ".ticket-flow-out" / "Q.md"), cwd=wt)
        self.merge("K-52")                                                  # F2（試験の凍結）に数えない
        self.assertEqual(self.state()["tickets"]["K-52"]["stage"], "done")

    # ── 3. 切る段：足す物 → 要る登録先（touch_rules）。作る段で足した物は report が類で数える ──
    def test_r3_touch_rules_stop_cut_review_until_registry_is_in_changes(self):
        self.set_config("touch_rules:\n"
                        "  - {when: {field: apis}, needs: [api/registry.txt], why: 新しい口 → 口の台帳}\n"
                        "  - {when: {changes: 'db/migrations/**'}, needs: [db/index.txt], why: migration → 一覧}\n")
        rows = ["K53-API-001"]
        p = self.cut("T3", {"tickets/K-53.md": tk("K-53", rows, ["tests/test_k_53.py"], ["src/app.py", "db/migrations/0001.sql"],
                                                   ["apis: [POST /x]"]),
                            "tests/test_k_53.py": test_file(rows)})
        self.flow("queue", "add", "K-53")
        out = self.cut_review("K-53", "T3", ok=False)
        self.assertIn("新しい口 → 口の台帳", out.stderr)
        self.assertIn("api/registry.txt", out.stderr)
        self.assertIn("db/index.txt", out.stderr)
        self.assertNotIn("K-53", self.state().get("cut_reviews", {}))         # 赤なら記録しない → start --cut も止まる
        self.cut("T3", {"tickets/K-53.md": tk("K-53", rows, ["tests/test_k_53.py"], ["src/app.py", "db/migrations/0001.sql", "api/**"],
                                              ["apis: [POST /x]"])})
        out = self.cut_review("K-53", "T3", ok=False)
        self.assertNotIn("口の台帳", out.stderr)                               # api/** は api/registry.txt を含む
        self.assertIn("db/index.txt", out.stderr)
        # 作る段で足した登録先は、どの規則の漏れかを report が数える
        self.set_config("touch_rules:\n  - {when: {field: apis}, needs: [api/registry.txt], why: 新しい口 → 口の台帳}\n"
                        "  - {when: {field: never}, needs: [db/index.txt], why: migration → 一覧}\n")
        self.cut_review("K-53", "T3")
        wt = self.start_cut("K-53", "T3")
        self.flow("advance", "K-53", "review", cwd=wt)
        self.flow("advance", "K-53", "build", cwd=wt)
        self.commit(wt, "K-53 feat: 作る", {"src/app.py": "VALUE = 53\n", "db/index.txt": "0001\n"})
        self.flow("changes-add", "K-53", "db/index.txt", "--why", "migration の一覧に 1 行")
        self.assertIn("1 件 migration → 一覧：K-53:db/index.txt", self.flow("report").stdout)

    # ── 3b. ぶつかりの元：同じ切る段の、依存で結ばれていない葉が同じファイルを変えると、切る段で止める ──
    def test_r3b_hotspot_between_unlinked_leaves_stops_cut_review(self):
        r1, r2 = ["K61-API-001"], ["K62-API-001"]
        self.cut("T3b", {"tickets/K-61.md": tk("K-61", r1, ["tests/test_k_61.py"], ["src/a.py", "src/gates.py"]),
                         "tests/test_k_61.py": test_file(r1),
                         "tickets/K-62.md": tk("K-62", r2, ["tests/test_k_62.py"], ["src/b.py", "src/gates.py"]),
                         "tests/test_k_62.py": test_file(r2)})
        self.flow("queue", "add", "K-61")
        out = self.cut_review("K-61", "T3b", ok=False)
        self.assertIn("K-62", out.stderr)
        self.assertIn("src/gates.py", out.stderr)
        self.assertIn("切る段で 1 つに決める", out.stderr)
        self.set_config("overlap_ok: [src/gates.py]\n")                     # 別々の所を直すだけと決めた
        self.cut_review("K-61", "T3b")

    def test_r3c_overlap_between_linked_leaves_only_notifies(self):
        """依存で結ばれた葉どうしの重なりは止めない（知らせるだけ・段の枝でぶつかれば後から入る葉の作る人が解く）"""
        r1, r2 = ["K65-API-001"], ["K66-API-001"]
        self.cut("T3c", {"tickets/K-65.md": tk("K-65", r1, ["tests/test_k_65.py"], ["src/a.py", "src/gates.py"]),
                         "tests/test_k_65.py": test_file(r1),
                         "tickets/K-66.md": tk("K-66", r2, ["tests/test_k_66.py"], ["src/b.py", "src/gates.py"]).replace("depends_on: []", "depends_on: [K-65]"),
                         "tests/test_k_66.py": test_file(r2)})
        self.flow("queue", "add", "K-66")
        out = self.cut_review("K-66", "T3c")
        self.assertIn("依存で結ばれた葉と変えるファイルが重なる", out.stdout)
        self.assertIn("K-65", out.stdout)

    # ── 4. 切る段で頭の欄の範囲を機械で出す（cut.scope_cmd） ──
    def test_r4_scope_cmd_fills_affects_and_ci_wide_at_cut(self):
        self.set_config("cut:\n  scope_cmd: 'python3 tools/scope.py {files}'\n",
                        {"tools/scope.py": "import json, sys\nf = sys.argv[1:]\n"
                         "db = any(x.startswith('db/') for x in f)\n"
                         "print('範囲を出す')\nprint(json.dumps({'affects': ['@app/db'] if db else [], 'ci_wide': ['db'] if db else []}))\n"})
        rows = ["K54-API-001"]
        self.cut("T4", {"tickets/K-54.md": tk("K-54", rows, ["tests/test_k_54.py"], ["db/x.sql"], ["affects: []"]),
                        "tests/test_k_54.py": test_file(rows)})
        self.flow("queue", "add", "K-54")
        out = self.cut_review("K-54", "T4", ok=False)
        self.assertIn("affects: に @app/db", out.stderr)
        self.assertIn("ci_wide: に db", out.stderr)
        self.cut("T4", {"tickets/K-54.md": tk("K-54", rows, ["tests/test_k_54.py"], ["db/x.sql"], ["affects: [@app/db]", "ci_wide: [db]"])})
        out = self.cut_review("K-54", "T4")
        self.assertIn("scope", out.stdout)
        self.assertEqual(self.state()["cut_reviews"]["K-54"]["checks"]["scope"]["scope"]["ci_wide"], ["db"])
        self.start_cut("K-54", "T4")

    # ── 4b. 範囲の検査の仮の差分は、チケットが運ぶ物の全部（changes:・tests:・carry:）。運ぶ前からの試験・道具の部品も切る段で出す ──
    def test_r4b_scope_cmd_sees_tests_and_carried_files(self):
        self.set_config("cut:\n  scope_cmd: 'python3 tools/scope.py {files}'\n",
                        {"tools/scope.py": "import json, sys\npk = {'src': '@app/core', 'e2e': '@app/e2e', 'web': '@app/web', 'qa': '@app/qa'}\n"
                         "print(json.dumps({'affects': sorted({pk[f.split('/')[0]] for f in sys.argv[1:] if f.split('/')[0] in pk}), 'ci_wide': []}))\n",
                         "e2e/journeys/test_j01.py": "def test_j01():\n    assert True\n", "web/tests/_lib/api.py": "URL = '/old'\n"})
        rows = ["K64-API-001"]
        carry = "carry: [e2e/journeys/test_j01.py, web/tests/_lib/api.py, tickets/K-50.md]"
        files = {"qa/tests/test_k_64.py": test_file(rows), "e2e/journeys/test_j01.py": "def test_j01():\n    assert True  # 替えた\n",
                 "web/tests/_lib/api.py": "URL = '/new'\n", "tickets/K-50.md": "親（子の行を外した版）\n"}
        self.cut("T4b", {**files, "tickets/K-64.md": tk("K-64", rows, ["qa/tests/test_k_64.py"], ["src/app.py"], [carry, "affects: [@app/core]"])})
        self.flow("queue", "add", "K-64")
        out = self.cut_review("K-64", "T4b", ok=False)                       # 直す前：changes: だけを見て緑になり、作る段の CI の前で止まった
        self.assertIn("affects: に @app/e2e, @app/qa, @app/web", out.stderr)
        self.assertNotIn("K-64", self.state().get("cut_reviews", {}))
        self.cut("T4b", {"tickets/K-64.md": tk("K-64", rows, ["qa/tests/test_k_64.py"], ["src/app.py"],
                                               [carry, "affects: [@app/core, @app/e2e, @app/qa, @app/web]"])})
        self.cut_review("K-64", "T4b")
        self.assertEqual(self.state()["cut_reviews"]["K-64"]["checks"]["scope"]["files"],   # 何を仮の差分にしたかを記録に残す
                         ["src/app.py", "qa/tests/test_k_64.py", "e2e/journeys/test_j01.py", "web/tests/_lib/api.py", "tickets/K-50.md"])
        self.start_cut("K-64", "T4b")

    # ── 5. 切る段の試験の準備の確かめ（cut.smoke）：準備・フックの赤だけを止め、本体の赤は見ない ──
    def test_r5_smoke_stops_only_setup_reds(self):
        self.set_config("", {"tools/smoke.py": SMOKE})                       # 道具は本線に在る（切る段の枝は本線から切る）
        rows = ["K55-API-001"]
        self.cut("T5", {"tickets/K-55.md": tk("K-55", rows, ["tests/test_k_55.py"], ["src/app.py"]),
                        "tests/test_k_55.py": test_file(rows)})
        self.flow("queue", "add", "K-55")
        self.cut_review("K-55", "T5")                                        # 設定が無いときは流さない
        self.set_config("cut:\n  smoke: 'python3 tools/smoke.py {junit} {tests}'\n  setup_red: 'does not exist|duplicate key'\n")
        out = self.start_cut("K-55", "T5", ok=False)                         # 記録の後に検査が増えた → やり直し
        self.assertIn("smoke", out.stderr)
        out = self.cut_review("K-55", "T5")                                  # 本体の赤（501）だけ → 止めない
        self.assertTrue(self.state()["cut_smoke"]["K-55"]["ok"])
        for mark, expect in (("SETUP_BAD", "auth_users"), ("HOOK_BAD", "beforeAll hook"), ("NO_JUNIT", "JUnit の記録が出なかった")):
            self.cut("T5", {"tests/test_k_55.py": test_file(rows, f"  {mark}")})
            out = self.cut_review("K-55", "T5", ok=False)
            self.assertIn("準備・後片付けが赤", out.stderr)
            self.assertIn(expect, out.stderr)
            self.assertFalse(self.state()["cut_smoke"]["K-55"]["ok"])        # 結果は赤でも記録に残す
        out = self.start_cut("K-55", "T5", ok=False)                         # 精査の記録の後に試験が変わった
        self.assertIn("精査の記録の後", out.stderr)
        self.cut("T5", {"tests/test_k_55.py": test_file(rows)})
        self.cut_review("K-55", "T5")
        self.start_cut("K-55", "T5")

    # ── 5b. 試験の準備の確かめは、carry: で運ぶ前からの試験（試験の形のファイルだけ）も流す。準備の赤は新しい試験と同じく止める ──
    def test_r5b_smoke_runs_carried_prior_tests_too(self):
        self.set_config("test_registries: [tests/registry/**]\n"
                        "cut:\n  smoke: 'python3 tools/smoke.py {junit} {tests}'\n  setup_red: 'does not exist|duplicate key'\n",
                        {"tools/smoke.py": SMOKE, "tests/test_old.py": "def test_old():\n    assert True\n",
                         "tests/registry/targets.py": "TARGETS = []\n", "shared/ledger.txt": "\n"})
        rows = ["K65-API-001"]
        carry = "carry: [tests/test_old.py, tests/registry/targets.py, tickets/K-50.md, shared/ledger.txt]"
        self.cut("T5b", {"tickets/K-65.md": tk("K-65", rows, ["tests/test_k_65.py"], ["src/app.py"], [carry]),
                         "tests/test_k_65.py": test_file(rows), "tests/test_old.py": "def test_old():\n    assert True  # 替えた SETUP_BAD\n",
                         "tests/registry/targets.py": "TARGETS = ['k65']\n", "tickets/K-50.md": "親（子の行を外した版）\n", "shared/ledger.txt": "K-65\n"})
        self.flow("queue", "add", "K-65")
        out = self.cut_review("K-65", "T5b", ok=False)                       # 直す前：新しい試験だけを流して緑になり、運んだ試験の準備の誤りが作る段で出た
        self.assertIn("準備・後片付けが赤", out.stderr)
        self.assertIn("auth_users", out.stderr)
        self.assertIn("tests/test_old.py", out.stderr)                       # 運ぶ前からの試験も流したことを言う
        out_dir = self.repo / ".ticket-flow" / "out" / "K-65"
        self.assertEqual((out_dir / "cut-smoke.xml.files").read_text().split(), ["tests/test_k_65.py"])
        self.assertEqual((out_dir / "cut-smoke-carried.xml.files").read_text().split(), ["tests/test_old.py"])   # 親のチケット・台帳・試験の形の登録先は流さない
        sm = self.state()["cut_smoke"]["K-65"]
        self.assertFalse(sm["ok"])
        self.assertEqual(sm["carried"], ["tests/test_old.py"])
        self.assertNotIn("K-65", self.state().get("cut_reviews", {}))
        self.cut("T5b", {"tests/test_old.py": "def test_old():\n    assert True  # 替えた PASSES\n"})
        self.cut_review("K-65", "T5b")                                       # 運ぶ前からの試験が本体まで緑なら通す
        self.assertTrue(self.state()["cut_smoke"]["K-65"]["ok"])
        self.start_cut("K-65", "T5b")

    # ── 5d. carry: で運ぶ前からの試験は実装がもう在るので、切る段で替えた試験の単位の本体の赤も止める（2026-11-30：待ちを書き替えた
    #        前からの試験を流さずに精査へ出した）。触っていない単位の赤は数えない（K-1364：同じファイルの負荷の試験が手元の DB で赤）。
    #        この葉の実装を待つ前からの試験（「## 前からの試験を替えた所」に替えると書いた物）は新しい試験と同じく本体を見ない ──
    def test_r5d_smoke_stops_body_reds_of_changed_units_in_carried_tests(self):
        old = "import os  # PER_TEST\n\ndef test_load():  # RED（手元の DB の負荷で揺れる）\n    assert True\n\ndef test_wait():\n    assert True\n"
        self.set_config("cut:\n  smoke: 'python3 tools/smoke.py {junit} {tests}'\n  setup_red: 'does not exist|duplicate key'\n",
                        {"tools/smoke.py": SMOKE, "tests/test_old.py": old})
        rows = ["K66-API-001"]
        md = tk("K-66", rows, ["tests/test_k_66.py"], ["src/app.py"], ["carry: [tests/test_old.py]"])
        bad = old.replace("def test_wait():", "def test_wait():  # RED 待ちを替えた")
        self.cut("T5d", {"tickets/K-66.md": md, "tests/test_k_66.py": test_file(rows), "tests/test_old.py": bad})
        self.flow("queue", "add", "K-66")
        out = self.cut_review("K-66", "T5d", ok=False)                       # 直す前：本体の赤（501）を見ずに記録した
        self.assertIn("test_wait：expected 200, got 501", out.stderr)
        self.assertNotIn("test_load", out.stderr)                            # 触っていない単位の赤は数えない
        sm = self.state()["cut_smoke"]["K-66"]
        self.assertEqual((sm["ok"], sm["checked"], sm["units"]), (False, ["tests/test_old.py"], ["test_wait"]))
        self.assertNotIn("K-66", self.state().get("cut_reviews", {}))
        sect = "\n## 前からの試験を替えた所\n- tests/test_old.py: 替える（この葉の実装の後の答えを期待する）\n"
        self.cut("T5d", {"tickets/K-66.md": md + sect})
        self.cut_review("K-66", "T5d")                                       # この葉の実装を待つと書いた前からの試験は本体を見ない
        self.assertEqual(self.state()["cut_smoke"]["K-66"]["checked"], [])
        good = old.replace("import os", "import os, sys").replace("def test_wait():\n    assert True", "def test_wait():\n    assert True  # 待ちを替えた")
        self.cut("T5d", {"tickets/K-66.md": md, "tests/test_old.py": good})
        self.cut_review("K-66", "T5d")                                       # 替えた単位が緑なら、同じファイルの触っていない赤では止めない
        self.assertEqual(self.state()["cut_smoke"]["K-66"]["units"], ["test_wait"])   # import の行は単位の外
        self.start_cut("K-66", "T5d")

    # ── 5c. 試験の準備の確かめは、同じ段の依存の葉が作った物（まだ本線に無い migration など）を置いてから流す（K-993） ──
    def test_r5c_smoke_places_dependency_leaves_material(self):
        need = SMOKE.replace("    if 'SETUP_BAD' in s:", "    if any(not pathlib.Path(l.split('NEEDS ', 1)[1].strip()).is_file() for l in s.splitlines() if 'NEEDS ' in l):")
        self.set_config("cut:\n  smoke: 'python3 tools/smoke.py {junit} {tests}'\n  setup_red: 'does not exist|duplicate key'\n",
                        {"tools/smoke.py": need})
        r67, r68 = ["K67-API-001"], ["K68-API-001"]
        self.cut("T5c", {"tickets/K-67.md": tk("K-67", r67, ["tests/test_k_67.py"], ["db/k67.sql"]), "tests/test_k_67.py": test_file(r67),
                         "tickets/K-68.md": ticket("K-68", r68, ["tests/test_k_68.py"], ["K-67"], changes=["src/k68.py"]),
                         "tests/test_k_68.py": test_file(r68, "  # NEEDS db/k67.sql")})
        self.flow("queue", "add", "K-67", "K-68")
        out = self.cut_review("K-68", "T5c", ok=False)                       # 依存の葉がまだ作っていない：表が無いのは準備の赤
        self.assertIn("auth_users", out.stderr)
        self.cut_review("K-67", "T5c")
        wt = self.start_cut("K-67", "T5c")
        self.commit(wt, "K-67 feat: 表を作る", {"db/k67.sql": "create table k67 ();\n"})   # 依存の葉が作った（本線にはまだ無い）
        self.cut_review("K-68", "T5c")                                       # 依存の葉の版を置いて流す
        sm = self.state()["cut_smoke"]["K-68"]
        self.assertTrue(sm["ok"])
        self.assertEqual(sm["deps"], ["K-67（t/K-67）"])
        self.assertFalse((self.repo / "db" / "k67.sql").exists())            # 置くのは写しの中だけ

    # ── 5d・5e. 依存の葉の物を写しに置くなら、錠と連れ（設定 cut.lock_files）も同じ元から置く（言語の違う 2 つの作り物で同じ結果・K-1442） ──
    def lock_case(self, name: str, manifest: str, locks: list[str]):
        check = " or ".join(f"'k77' not in pathlib.Path('{l}').read_text()" for l in locks)
        lock = SMOKE.replace("    if 'SETUP_BAD' in s:", f"    if 'LOCKMATCH' in s and ({check}):")
        self.set_config(f"cut:\n  smoke: 'python3 tools/smoke.py {{junit}} {{tests}}'\n  setup_red: 'does not exist|duplicate key'\n  lock_files: [{', '.join(locks)}]\n",
                        {"tools/smoke.py": lock, manifest: "0\n", **{l: "0\n" for l in locks}})
        r77, r78 = ["K77-API-001"], ["K78-API-001"]
        self.cut(name, {"tickets/K-77.md": tk("K-77", r77, ["tests/test_k_77.py"], [manifest]), "tests/test_k_77.py": test_file(r77),
                        "tickets/K-78.md": ticket("K-78", r78, ["tests/test_k_78.py"], ["K-77"], changes=["src/k78.py"]),
                        "tests/test_k_78.py": test_file(r78, "  # LOCKMATCH PASSES")})
        self.flow("queue", "add", "K-77", "K-78")
        self.cut_review("K-77", name)
        wt = self.start_cut("K-77", name)
        self.commit(wt, "K-77 feat: 部品を足す", {manifest: "k77\n", **{l: "k77\n" for l in locks}})   # 錠と連れは持ち物でなくても同じ元から
        self.cut_review("K-78", name)
        self.assertTrue(self.state()["cut_smoke"]["K-78"]["ok"])

    def test_r5d_smoke_places_lock_with_manifest_js_like(self):
        self.lock_case("T5d", "package.json", ["pnpm-lock.yaml", "pnpm-workspace.yaml"])

    def test_r5e_smoke_places_lock_with_manifest_py_like(self):
        self.lock_case("T5e", "pyproject.toml", ["poetry.lock"])

    # ── 6. 書く段に戻った後の精査：試験のファイルが変わったときだけ ──
    def test_r6_retest_only_when_test_files_change(self):
        wt = self.new_ticket("K-56")
        self.to_build("K-56", wt)
        self.flow("advance", "K-56", "write", "--note", "changes: の抜け", cwd=wt)
        md = (wt / "tickets/K-56.md").read_text().replace("changes: [src/app.py]", "changes: [src/app.py, src/extra.py]")
        self.commit(wt, "K-56 docs: 頭の欄だけ直す", {"tickets/K-56.md": md})
        self.flow("advance", "K-56", "review", cwd=wt)
        out = self.flow("advance", "K-56", "build", cwd=wt)                  # 直す前：ここで精査の報告を求めていた
        self.assertIn("呼び直さない", out.stdout)
        self.flow("advance", "K-56", "write", "--note", "試験の期待が誤り", cwd=wt)
        self.commit(wt, "K-56 test: 期待を直す", {"tests/test_k_56.py": test_file(["K56-API-001"], " 直した")})
        self.flow("advance", "K-56", "review", cwd=wt)
        out = self.flow("advance", "K-56", "build", cwd=wt, ok=False)
        self.assertIn("tests/test_k_56.py", out.stderr)
        self.flow("advance", "K-56", "build", "--report", self.report(self.tmp / "R2-K-56.md"), cwd=wt)
        # 切る段を通ったチケット：始めた後に頭の欄だけを変えても、精査は呼び直さない
        rows = ["K57-API-001"]
        self.cut("T6", {"tickets/K-57.md": tk("K-57", rows, ["tests/test_k_57.py"], ["src/k57.py"]), "tests/test_k_57.py": test_file(rows)})
        self.flow("queue", "add", "K-57")
        self.cut_review("K-57", "T6")
        wt2 = self.start_cut("K-57", "T6")
        md = (wt2 / "tickets/K-57.md").read_text().replace("changes: [src/k57.py]", "changes: [src/k57.py, src/b.py]")
        self.commit(wt2, "K-57 docs: 頭の欄", {"tickets/K-57.md": md})
        self.flow("advance", "K-57", "review", cwd=wt2)
        self.flow("advance", "K-57", "build", cwd=wt2)
        # carry: で運ぶ前からの試験（試験の形のファイル）を書く段で直したら、tests: と同じく差分の精査を求める（A1・A3）
        self.flow("advance", "K-57", "write", "--note", "前からの試験の待ちが足りない", cwd=wt2)
        self.commit(wt2, "K-57 test: 前からの試験を直す", {"tickets/K-57.md": md.replace("changes:", "carry: [tests/test_old.py]\nchanges:", 1),
                                                          "tests/test_old.py": "def test_old():\n    assert True\n"})
        self.flow("advance", "K-57", "review", cwd=wt2)
        self.assertIn("tests/test_old.py", self.flow("advance", "K-57", "build", cwd=wt2, ok=False).stderr)

    # ── 7. start --cut が carry: の物も写す・精査の後に変わったら止める ──
    def test_r7_start_cut_carries_files(self):
        rows = ["K58-API-001"]
        files = {"tickets/K-58.md": tk("K-58", rows, ["tests/test_k_58.py"], ["src/app.py"], ["carry: [tickets/K-50.md, shared/ledger.txt]"]),
                 "tests/test_k_58.py": test_file(rows), "tickets/K-50.md": "親（子の行を外した版）\n", "shared/ledger.txt": "K-58\n"}
        self.cut("T7", files)
        self.flow("queue", "add", "K-58")
        self.cut_review("K-58", "T7")
        self.cut("T7", {"shared/ledger.txt": "K-58 変えた\n"})
        out = self.start_cut("K-58", "T7", ok=False)
        self.assertIn("shared/ledger.txt", out.stderr)                       # carry: も精査の後に変わっていないかを見る
        self.cut_review("K-58", "T7")
        wt = self.start_cut("K-58", "T7")
        self.assertEqual((wt / "shared/ledger.txt").read_text(), "K-58 変えた\n")
        self.assertTrue((wt / "tickets/K-50.md").is_file())
        self.assertEqual(self.git(wt, "show", "--name-only", "--format=", "HEAD").splitlines(),
                         ["shared/ledger.txt", "tests/test_k_58.py", "tickets/K-50.md", "tickets/K-58.md"])   # 1 つのコミット
        self.flow("advance", "K-58", "review", cwd=wt)
        self.flow("advance", "K-58", "build", cwd=wt)
        self.commit(wt, "K-58 feat: 作る", {"src/app.py": "VALUE = 58\n"})
        self.done_build("K-58", wt)                                          # 運んだ物は changes: の外に数えない

    # ── 7c. 始めた後に切る段で直して精査し直したら、実装済みにするときに新しい版を持ち込んで差分を出して止める ──
    def test_r7c_cut_change_after_start_is_brought_in_before_self(self):
        rows = ["K59-API-001"]
        self.cut("T7c", {"tickets/K-59.md": tk("K-59", rows, ["tests/test_k_59.py"], ["src/app.py"]), "tests/test_k_59.py": test_file(rows)})
        self.flow("queue", "add", "K-59")
        self.cut_review("K-59", "T7c")
        wt = self.start_cut("K-59", "T7c")
        self.flow("advance", "K-59", "review", cwd=wt)
        self.flow("advance", "K-59", "build", cwd=wt)
        self.commit(wt, "K-59 feat: 作る", {"src/app.py": "VALUE = 59\n"})
        self.cut("T7c", {"tests/test_k_59.py": test_file(rows, "  # 切る段で直した")})
        self.cut_review("K-59", "T7c")                                       # 精査し直した版が正
        sf = self.tmp / "self59.md"
        sf.write_text("- 行: 行を全部読んで確かめた\n- 決定: 決定と違う所は無い\n- 検査: 該当なし（検査を足していない）\n")
        out = self.flow("advance", "K-59", "verify", "--self", str(sf), cwd=wt, ok=False)
        self.assertIn("切る段でチケットか試験が変わった", out.stderr)
        self.assertIn("tests/test_k_59.py", out.stderr)
        self.assertIn("切る段で直した", (wt / "tests/test_k_59.py").read_text())   # 新しい版が作業場所に入った
        self.flow("advance", "K-59", "verify", "--self", str(sf), cwd=wt)      # 差分を入れた後は通る

    # ── 7b. tests: のうち生成物（changes_ignore）は、切る段の枝に在れば印を取り、無ければ飛ばして記録に名前を残す ──
    def test_r7b_cut_review_skips_generated_tests_not_on_the_cut_branch(self):
        take = ("import pathlib, subprocess, sys\ntid, ref = sys.argv[1:3]\nn = tid.replace('-', '_').lower()\n"
                "for f in (f'tickets/{tid}.md', f'tests/test_{n}.py'):\n"
                "    pathlib.Path(f).parent.mkdir(parents=True, exist_ok=True)\n"
                "    pathlib.Path(f).write_bytes(subprocess.run(['git', 'show', f'{ref}:{f}'], capture_output=True, check=True).stdout)\n"
                "g = pathlib.Path(f'tests/generated/test_{n}_route.py')\ng.parent.mkdir(parents=True, exist_ok=True)\n"
                "g.write_text('def test_route():\\n    assert True\\n')\n")       # プロジェクトの持ち込みの台本が、生成の試験を作り手で作る
        self.set_config("changes_ignore: [tests/generated/**]\ncut:\n  take: 'python3 tools/take.py {ticket} {ref}'\n", {"tools/take.py": take})
        rows = ["K66-API-001"]
        gen = "tests/generated/test_k_66_route.py"
        self.cut("T7b", {"tickets/K-66.md": tk("K-66", rows, ["tests/test_k_66.py", gen, "tests/test_missing.py"], ["src/app.py"]),
                         "tests/test_k_66.py": test_file(rows)})
        self.flow("queue", "add", "K-66")
        out = self.cut_review("K-66", "T7b", ok=False)                       # 生成物でない試験が無いのは、今までどおり止める
        self.assertIn("tests/test_missing.py が無い", out.stderr)
        self.cut("T7b", {"tickets/K-66.md": tk("K-66", rows, ["tests/test_k_66.py", gen], ["src/app.py"])})
        out = self.cut_review("K-66", "T7b")                                 # 直す前：「切る段の枝に … が無い」で記録できなかった
        self.assertIn(f"飛ばした：{gen}", out.stdout)
        cr = self.state()["cut_reviews"]["K-66"]
        self.assertEqual(cr["skipped"], [gen])                               # 飛ばした物は記録に名前を残す
        self.assertEqual(sorted(cr["blobs"]), ["tests/test_k_66.py", "tickets/K-66.md"])
        wt = self.start_cut("K-66", "T7b")                                   # 飛ばしたままなら、記録の後に変わったとは見ない
        self.assertTrue((wt / gen).is_file())
        # 枝に在る生成の試験は印を取る（精査の後に変わったら止める）
        rows = ["K67-API-001"]
        gen = "tests/generated/test_k_67_route.py"
        self.cut("T7b", {"tickets/K-67.md": tk("K-67", rows, ["tests/test_k_67.py", gen], ["src/k67.py"]),
                         "tests/test_k_67.py": test_file(rows), gen: "def test_route():\n    assert True\n"})
        self.flow("queue", "add", "K-67")
        self.assertNotIn("飛ばした", self.cut_review("K-67", "T7b").stdout)
        cr = self.state()["cut_reviews"]["K-67"]
        self.assertEqual(cr["skipped"], [])
        self.assertIn(gen, cr["blobs"])
        self.cut("T7b", {gen: "def test_route():\n    assert True  # 変えた\n"})
        self.assertIn(gen, self.start_cut("K-67", "T7b", ok=False).stderr)

    # ── 8. 前からの試験の書き替え（cut.prior_tests_cmd） ──
    def test_r8_prior_tests_need_a_decision_each(self):
        self.set_config("cut:\n  prior_tests_cmd: 'python3 tools/prior.py {files}'\n",
                        {"tools/prior.py": "import sys\nif 'src/app.py' in sys.argv[1:]:\n"
                                           "    print('tests/test_old.py')\n    print('tests/test_k_59.py')\n",
                         "tests/test_old.py": "def test_old():\n    assert True\n"})
        rows = ["K59-API-001"]
        base = {"tests/test_k_59.py": test_file(rows)}
        self.cut("T8", {**base, "tickets/K-59.md": tk("K-59", rows, ["tests/test_k_59.py"], ["src/app.py"])})
        self.flow("queue", "add", "K-59")
        out = self.cut_review("K-59", "T8", ok=False)
        self.assertIn("前からの試験を替えた所", out.stderr)
        self.assertIn("tests/test_old.py", out.stderr)
        self.assertNotIn("tests/test_k_59.py の行", out.stderr)              # 自分の試験は数えない
        for line, expect in (("- tests/test_old.py: 替えない", "訳が無い"), ("- tests/test_old.py: 替える", "tests: にも carry: にも無い"),
                             ("- tests/test_old.py: 替える — 行 X を替えた（ほかの行は替えない）", "tests: にも carry: にも無い")):   # 訳の中の「替えない」で読まない（K-1408）
            self.cut("T8", {"tickets/K-59.md": tk("K-59", rows, ["tests/test_k_59.py"], ["src/app.py"],
                                                  body=f"\n## 前からの試験を替えた所\n{line}\n")})
            self.assertIn(expect, self.cut_review("K-59", "T8", ok=False).stderr)
        self.cut("T8", {"tickets/K-59.md": tk("K-59", rows, ["tests/test_k_59.py"], ["src/app.py"],
                                              body="\n## 前からの試験を替えた所\n- tests/test_old.py: 替えない — VALUE を読まない\n")})
        self.cut_review("K-59", "T8")
        self.assertEqual(self.state()["cut_reviews"]["K-59"]["checks"]["prior"]["found"], ["tests/test_old.py"])
        self.start_cut("K-59", "T8")

    def test_r9_setup_check_flags_bad_cut_config(self):
        self.set_config("touch_rules:\n  - {when: {apis: x}, needs: [a]}\n  - {needs: [b]}\ncut:\n  smoke: 'run-tests'\n")
        sys.path.insert(0, str(H.parent / "scripts"))
        import cutcheck
        import common
        probs = cutcheck.config_problems(common.Ctx(self.repo).cfg)
        self.assertTrue(any("知らない鍵 apis" in p for p in probs), probs)
        self.assertTrue(any("touch_rules[1]" in p for p in probs), probs)
        self.assertTrue(any("cut.smoke に {tests}" in p for p in probs), probs)


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromNames([f"{Returns.__name__}.{n}" for n in dir(Returns) if n.startswith("test_r")], sys.modules[__name__])


if __name__ == "__main__":
    unittest.main(verbosity=2)
