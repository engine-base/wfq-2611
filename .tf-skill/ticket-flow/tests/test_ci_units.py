"""ci.py の小さな部品：後のチケットが外した行・緑の行の使い回し・止まった段・この Mac の負荷の待ち"""
import pathlib, sys, unittest
from unittest import mock
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))


class RemovedRowTest(unittest.TestCase):
    """前からの試験の行をほかのチケットが外したら、段の全部の CI の判定で赤にしない（2026-11-19 K-316 の行を K-317 が外した）"""

    def test_drop_removed_keeps_real_reds(self):
        import ci  # noqa: PLC0415
        orig = ci.removed_by
        try:
            ci.removed_by = lambda c, owner, row, ref, peers: "K-2" if row == "K1-UI-001" and "K-2" in peers else None
            rows = ci.drop_removed(None, "K-1", {"K1-UI-001": "missing", "K1-UI-002": "missing", "K1-API-001": "pass"}, "x", {"K-2"})
        finally:
            ci.removed_by = orig
        self.assertEqual(rows, {"K1-UI-001": "removed:K-2", "K1-UI-002": "missing", "K1-API-001": "pass"})

    def test_row_id_matches_whole_word_only(self):
        import ci  # noqa: PLC0415
        self.assertTrue(ci._has_id("t test_K1_API_01 期待どおり", "K1_API_01"))
        self.assertFalse(ci._has_id("t test_K1-API-010", "K1-API-01"))       # K1-API-01 を K1-API-010 で流れたと数えない

    def test_judge_without_testcases_is_not_a_row_red(self):
        import ci, tempfile  # noqa: PLC0415,E401
        from common import FlowError  # noqa: PLC0415
        with tempfile.TemporaryDirectory() as d:
            pathlib.Path(d, "a.xml").write_text('<?xml version="1.0"?><testsuites/>')
            with self.assertRaises(FlowError):                               # 記録が取れない：葉の赤にしない（呼ぶ側が CI の回の失敗にする）
                ci.judge(pathlib.Path(d), ["K1-API-001"])


class RemovedByRecordTest(unittest.TestCase):
    """行を外したと認めるのは、持ち主か段の中で今作っている葉の「前からの試験を替えた所」の記録だけ（done の葉の md の字の一致では外さない）"""

    def setUp(self):
        import subprocess, tempfile  # noqa: PLC0415,E401
        self.d = pathlib.Path(tempfile.mkdtemp())
        r = self.d
        env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@x", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@x"}
        import os  # noqa: PLC0415
        self.env = {**os.environ, **env}
        run = lambda *a: subprocess.run(["git", "-C", str(r), *a], check=True, capture_output=True, env=self.env)  # noqa: E731
        run("init", "-q", "-b", "work")
        (r / "ticket-flow.yaml").write_text("mainline: work\nremote: origin\ntickets: {dir: tickets, file: \"{id}.md\"}\nci: {workflow: ci.yml, artifact: junit}\n")
        (r / "tests").mkdir()
        (r / "tests/test_old.py").write_text("def test_K1_API_001():\n    pass\n")
        (r / "tickets").mkdir()
        (r / "tickets/K-2.md").write_text("---\nid: K-2\n---\n## 前からの試験を替えた所\n- tests/test_old.py: 替える\n")
        (r / "tickets/K-3.md").write_text("---\nid: K-3\n---\n依存の説明：K1-API-001 を見る\n## 前からの試験を替えた所\n- tests/test_x.py: 替えない — 別の画面\n")
        run("add", "-A")
        run("commit", "-qm", "base")

    def test_only_recorded_removal_counts(self):
        import ci  # noqa: PLC0415
        from common import Ctx  # noqa: PLC0415
        c = Ctx(self.d)
        self.assertEqual(ci.removed_by(c, "K-1", "K1-API-001", "work", {"K-2"}), "K-2")   # 段の葉が替えると書いた試験のファイルが持つ行
        self.assertIsNone(ci.removed_by(c, "K-1", "K1-API-001", "work", {"K-3"}))        # 字が当たるだけ（節の外・替えない）では外さない
        self.assertIsNone(ci.removed_by(c, "K-1", "K1-API-001", "work", set()))          # done の葉は peers に入らない


class StallTest(unittest.TestCase):
    """CI の 1 段が長く動かないのを気づく（2026-11-19 K-326 の 1 段が 1 時間止まった）"""

    def test_stalled_step_is_named(self):
        import ci  # noqa: PLC0415
        jobs = [{"name": "spec-2", "status": "in_progress", "steps": [
                    {"name": "G55", "status": "completed", "startedAt": "2026-11-19T00:00:00Z"},
                    {"name": "G56 取り込む順", "status": "in_progress", "startedAt": "2026-11-19T00:00:00Z"}]},
                {"name": "spec", "status": "in_progress", "steps": [
                    {"name": "G38", "status": "in_progress", "startedAt": "2026-11-19T00:25:00Z"}]}]
        import datetime as dt
        now = dt.datetime(2026, 11, 19, 0, 30, tzinfo=dt.timezone.utc).timestamp()
        self.assertEqual(ci.stalled_steps(jobs, 20 * 60, now), ["spec-2 › G56 取り込む順（30 分）"])


class LoadGateTest(unittest.TestCase):
    """この Mac の負荷が上限を超えている間は新しい CI を出さない（2026-11-19 負荷 17〜19 で時間切れ・70 分止まり）"""

    def test_load_gate(self):
        import os, ci_slots  # noqa: E401,PLC0415

        class C:
            cfg = {"ci": {"max_load": 1}}
        old = os.environ.pop("TICKET_FLOW_MAX_LOAD", None)
        try:
            real = os.getloadavg
            os.getloadavg = lambda: (5.0, 0, 0)
            self.assertFalse(ci_slots.load_ok(C()))
            C.cfg = {"ci": {"max_load": 10}}
            self.assertTrue(ci_slots.load_ok(C()))
        finally:
            os.getloadavg = real
            if old is not None:
                os.environ["TICKET_FLOW_MAX_LOAD"] = old


class PushRetryTest(unittest.TestCase):
    """push が「同時の上げで一時的に断られた」文で落ちたら、間を空けて上げ直す（2026-11-22）"""

    def test_push_retries_transient_rejects(self):
        import common
        calls = []

        class R:
            def __init__(self, rc, err): self.returncode, self.stderr, self.stdout = rc, err, ""

        def fake(cmd, **kw):
            calls.append(cmd)
            return R(1, "remote: fatal: unable to rename temporary '*.pack' file") if len(calls) < 3 else R(0, "")
        with mock.patch.object(common.subprocess, "run", fake), mock.patch.object(common.time, "sleep", lambda s: None):
            common.git(pathlib.Path("."), "push", "-q", "ci", "HEAD:refs/heads/t/K-1")
        self.assertEqual(len(calls), 3)

    def test_other_git_errors_not_retried(self):
        import common
        calls = []

        class R:
            returncode, stderr, stdout = 1, "fatal: bad revision", ""
        with mock.patch.object(common.subprocess, "run", lambda cmd, **kw: calls.append(cmd) or R()):
            with self.assertRaises(common.FlowError):
                common.git(pathlib.Path("."), "rev-parse", "nope")
        self.assertEqual(len(calls), 1)


class GhRetryTest(unittest.TestCase):
    """問い合わせの上限で止めず、解けるまで待って同じ問い合わせを繰り返す（2026-11-22：25 本が止まったまま台が空いた）"""

    def _run(self, answers):
        import ci
        calls, slept = [], []

        class R:
            def __init__(self, rc, err="", out=""):
                self.returncode, self.stderr, self.stdout = rc, err, out

        it = iter(answers)

        def fake(cmd, **kw):
            calls.append(cmd)
            if cmd[:3] == ["gh", "api", "rate_limit"]:
                return R(0, out="0\t0")
            return R(*next(it))
        with mock.patch.object(ci.subprocess, "run", fake), mock.patch.object(ci.time, "sleep", slept.append):
            r = ci.gh("run", "list", check=False)
        return r, [c for c in calls if c[:3] != ["gh", "api", "rate_limit"]], slept

    def test_rate_limit_then_ok(self):
        r, calls, slept = self._run([(1, "HTTP 403: API rate limit exceeded for user ID 1"), (0, "", "[]")])
        self.assertEqual(r.returncode, 0)
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(slept), 1)

    def test_5xx_then_ok(self):
        r, calls, _ = self._run([(1, "HTTP 502: Bad Gateway"), (1, "HTTP 503"), (0, "", "{}")])
        self.assertEqual((r.returncode, len(calls)), (0, 3))

    def test_real_error_not_retried(self):
        r, calls, slept = self._run([(1, "HTTP 404: Not Found")])
        self.assertEqual((r.returncode, len(calls), len(slept)), (1, 1, 0))


class QueuedNotTimedOutTest(unittest.TestCase):
    """台の空きを待つ間（queued）は時間切れに数えない（2026-11-22 K-424：待たされただけで 60 分で止まった）"""

    def test_queued_then_runs_then_completes(self):
        import ci, json as _j
        clock = [0.0]
        views = iter([{"status": "queued", "jobs": [{"status": "queued"}]}] * 5
                     + [{"status": "in_progress", "jobs": [{"status": "in_progress", "steps": []}]},
                        {"status": "completed", "conclusion": "success", "attempt": 1, "url": "u", "headSha": "s", "jobs": []}])

        class R:
            def __init__(self, out): self.returncode, self.stdout, self.stderr = 0, out, ""

        def fake_gh(*a, check=True):
            if a[:2] == ("run", "list"):
                return R(_j.dumps([{"databaseId": 7, "status": "queued", "url": "u"}]))
            if a[:2] == ("run", "view"):
                return R(_j.dumps(next(views)))
            return R("")

        class C:
            cfg = {"ci": {"workflow": "w", "inputs": {}, "timeout_min": 1, "artifact": "a"}}
        seen = {"n": 0}

        def runs(wf, sha):
            seen["n"] += 1
            return [] if seen["n"] == 1 else [{"databaseId": 7, "url": "u"}]

        def sleep(sec): clock[0] += 50   # 1 回 50 秒。queued の 5 回（250 秒）で、数えていれば 60 秒の時間切れを超える
        with mock.patch.object(ci, "gh", fake_gh), mock.patch.object(ci, "_runs_of", runs), \
                mock.patch.object(ci.time, "sleep", sleep), mock.patch.object(ci.time, "time", lambda: clock[0]), \
                mock.patch.object(ci, "lost_jobs", lambda j: []), mock.patch.object(ci, "stalled_steps", lambda j, s: []):
            try:
                ci._dispatch_and_wait(C(), "r", "s", {})
            except ci.FlowError as e:
                self.assertNotIn("終わらなかった", str(e))
            except Exception:
                pass   # 結果の取り寄せ（download）以降はこの試験の外


class PeakJobsTest(unittest.TestCase):
    """1 回の組の数は合計ではなく同時に動いた最大で数える（2026-11-22：合計で数えて置き場が空いた）"""

    def test_peak_not_total(self):
        import ci_slots
        jobs = [{"startedAt": "T01", "completedAt": "T05"},
                {"startedAt": "T05", "completedAt": "T09"}, {"startedAt": "T05", "completedAt": "T08"},
                {"startedAt": "T06", "completedAt": "T09"}, {"conclusion": "skipped", "startedAt": "T06", "completedAt": "T06"}]
        self.assertEqual(ci_slots.peak_jobs(jobs), 3)

    def test_workflow_width(self):
        import ci_slots, tempfile, pathlib as pl
        d = pl.Path(tempfile.mkdtemp())
        (d / ".github" / "workflows").mkdir(parents=True)
        (d / ".github" / "workflows" / "ci.yml").write_text(
            "jobs:\n  a: {}\n  b: {needs: a}\n  c: {needs: a}\n  d: {needs: [a]}\n  e: {needs: [b, c]}\n")

        class C:
            root, cfg = d, {"ci": {"workflow": "ci.yml"}}
        self.assertEqual(ci_slots.workflow_jobs(C()), 3)


class PollBudgetTest(unittest.TestCase):
    """待っている回が多いほど聞き直す間を空け、1 時間の予算に収める（2026-11-22：上限に 2 回当たった）"""

    def test_gap_scales(self):
        import ci, os as _os
        class C:
            cfg = {"ci": {"api_budget_per_hour": 2000}}
        old = _os.environ.pop("TICKET_FLOW_CI_POLL", None)
        try:
            with mock.patch("ci_slots.marks", lambda c, k: [{}] * 40):
                self.assertAlmostEqual(ci.poll_gap(C(), 30), 72.0)
            with mock.patch("ci_slots.marks", lambda c, k: [{}] * 5):
                self.assertEqual(ci.poll_gap(C(), 30), 30)
        finally:
            if old is not None:
                _os.environ["TICKET_FLOW_CI_POLL"] = old


class LiveSlotsTest(unittest.TestCase):
    """1 回が持つ枠は、終わるまで見積もりの重さのままにしない。組が動いたら、まだ終わっていない組の実の数だけ持つ
    （2026-11-23：最後の 1 組だけ動いている回も 10 組と数え、40 組の台で実際に動いていたのは 13 組だった）"""

    def ctx(self, **ci):
        import json as _j, tempfile, pathlib as pl
        d = pl.Path(tempfile.mkdtemp())
        (d / ".ticket-flow" / "ci").mkdir(parents=True)
        (d / ".ticket-flow" / "ci" / "r.json").write_text(_j.dumps({"target": "ci", "jobs": 3, "at": "1"}))   # 1 回の見積もり 3 組

        class C:
            root, state_path = d, d / ".ticket-flow" / "state.json"
            cfg = {"ci": ci}
            ci_targets = [{"name": "ci", "remote": "ci", "repo": None, "capacity": 4, "queue": False}]
        return C()

    @staticmethod
    def free_locks(c) -> int:
        import fcntl
        n = 0
        for p in (c.state_path.parent / "ci-slots" / "ci").glob("job-*.lock"):
            with open(p, "a") as fh:
                try:
                    fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    n += 1
                except OSError:
                    pass
        return n

    def test_slots_follow_unfinished_jobs(self):
        import ci_slots
        c = self.ctx()
        with ci_slots.take(c) as tg:
            self.assertEqual((tg["weight"], self.free_locks(c)), (3, 1))
            tg["seen"]({"status": "in_progress", "jobs": [{"status": "completed"}, {"status": "completed"}, {"status": "in_progress"}]})
            self.assertEqual(self.free_locks(c), 3)                                   # 終わった 2 組の枠は返した
            self.assertEqual([e["weight"] for e in ci_slots.marks(c, "held")], [1])   # 送り手が数える重さも実の数

    def test_waiting_counts_only_own_recent_runs(self):
        """台待ちは自分の出した回だけ・ci.pending_cancel_min より古い物は数えない（2026-11-23：11-22 からの幽霊の queued 1 本で置き場ごと止まった）"""
        import ci, ci_slots
        c = self.ctx(pending_cancel_min=10)
        t = c.ci_targets[0]
        with mock.patch.object(ci, "gh", lambda *a, **k: self.fail("GitHub の回の一覧は聞かない（ほかの人・古い回が混ざる）")):
            with ci_slots.take(c) as tg:
                self.assertEqual(ci_slots.waiting_runs(c, t), 0)
                tg["seen"]({"status": "queued", "jobs": [{"status": "queued"}]})
                self.assertEqual(ci_slots.waiting_runs(c, t), 1)
                c.cfg["ci"]["pending_cancel_min"] = 0
                self.assertEqual(ci_slots.waiting_runs(c, t), 0)                    # 古い待ちは数えない
                c.cfg["ci"]["pending_cancel_min"] = 10
                tg["seen"]({"status": "in_progress", "jobs": [{"status": "in_progress"}]})
                self.assertEqual(ci_slots.waiting_runs(c, t), 0)                    # 動き始めたら待ちではない
