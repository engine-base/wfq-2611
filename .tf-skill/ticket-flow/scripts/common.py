"""ticket-flow の共通部分：設定・git・チケット・状態の読み書き（ここ 1 か所だけが読む・書く）。

どの部品も、設定・チケット・状態を自分で読まずに、ここを使う（前のスキルは読み方が 8 か所に散ってずれた）。
"""
from __future__ import annotations

import contextlib
import datetime as dt
import fcntl
import fnmatch
import json
import os
import pathlib
import re
import subprocess
import time
import sys

STAGES = ["write", "review", "build", "verify", "merge", "done"]
# 進める道（前へ）と戻る道。ここに無い動きはしない
FORWARD = {"write": "review", "review": "build", "build": "verify", "verify": "merge", "merge": "done"}
BACK = {"review": {"write"}, "build": {"write"}, "verify": {"build"}, "merge": {"verify"}}   # merge → verify：取り込みの前に版が変わったとき

DEFAULTS = {
    "remote": "origin",
    "weight": {"groups": {}, "max": 0},   # 重い組（例 web: [apps/web/**]・db: [packages/db/**]）と 1 本が触ってよい数
    "changes_ignore": [],
    # 切る段（cutcheck.py・design.md「作る段からの戻りを切る段で無くす」）。どれも空なら何もしない
    "cut": {"take": "",       # 切る段の枝から 1 本の分を持ち込むプロジェクトの台本（{ticket}・{ref}）。空ならファイルごと写す
            "carry_field": "carry",   # チケットと一緒に運ぶファイルの頭の欄（親のチケット・共有の台帳など）
            "scope_cmd": "", "scope_fields": ["affects", "ci_wide"],   # 運ぶ物（changes:・tests:・carry:）から頭の欄の範囲を出す命令（{files}）と、比べる欄
            "prior_tests_cmd": "", "prior_heading": "前からの試験を替えた所",   # changes: を使う前からの試験を出す命令（{files}）
            "smoke": "", "setup_red": "", "hook_rx": "",
            "steps_heading": "外に影響する手順", "require_steps": False,   # 失敗の道の行（手順ごと・[残る] は後片付けの失敗まで 1 段）
            "fail_rx": "", "cleanup_rx": ""},   # 失敗の行・後片付けの行と見なす言葉（空なら cutcheck.py の既定）   # 新しい試験を本物の DB で流す命令（{tests}・{junit}）と、準備の赤と見なす文
    "test_registries": [],    # 試験の形をした登録先（口を足すと 1 行足す的の一覧など）。作る段でも足せる（試験の確かめ方ではない）
    "touch_rules": [],        # 足す物 → 要る登録先：[{when: {field|changes|tests|rows: …}, needs: [glob…], why: …}]
    "wip": 50,                # 同時に動かす担当の上限（2026-12-03 決める人 answer=6422b6cbb732・台帳 R-091）。設定 wip で変える。依存も重なりも待たない
    "disk_min_gb": 20,        # 葉を取る（next・start）前の空き容量の下限。下回れば取らずに PM を呼ぶ（作業場所 1 つで数 GB 使う）
    "state": ".ticket-flow/state.json",
    "tickets": {"dir": "tickets", "file": "{id}.md", "row_pattern": r"{nodash}-[A-Z0-9]+-\d+",
                "fields": {"tests": "tests", "changes": "changes", "depends_on": "depends_on", "parent": "parent"}},
    "tests_pattern": r"(^|/)(tests?|__tests__|spec)/|\.(test|spec)\.(m|c)?(ts|tsx|js|jsx)$|(^|/)test_[^/]+\.py$|_test\.(py|go|rs)$",
    "ci": {"workflow": "ci.yml", "artifact": "junit", "timeout_min": 30,
           "inputs": {"scope": "scope", "ticket": "ticket", "base": "base"}},
    "notices": {"write": [], "build": []},
    "decider": "決める人",
}


class FlowError(Exception):
    """止める理由（人に見せる文）"""


def die(msg: str, code: int = 1):
    print(f"止めた — {msg}", file=sys.stderr)
    sys.exit(code)


def now() -> str:
    t = os.environ.get("TICKET_FLOW_NOW")
    return t or dt.datetime.now().astimezone().isoformat(timespec="seconds")


GLOB_CHAR = re.compile(r"[*?\[]")


def path_hits(path: str, pat: str) -> bool:
    """道（ファイルかフォルダ）が設定の glob に当たるか（当て方はここ 1 つ・design.md「段の設計図は机に全部置く」）。まず字のままで
    それ自身・その下・その上のフォルダ（[id]・[slug] など [ ] を字に持つ道が、glob として読まれて自分に当たらず持ち物から落ちた・2026-12-04 v1.0.4
    K-1404・K-1408・K-1409）。当たらなければ glob の字のある pat を glob 全体（* は / もまたぐ）か、glob の字より前のフォルダとその上だけで見る"""
    p, g = path.rstrip("/"), pat.rstrip("/")
    if p == g or p.startswith(g + "/") or g.startswith(p + "/"):
        return True
    m = GLOB_CHAR.search(g)
    if not m:
        return False
    if fnmatch.fnmatchcase(p, g):
        return True
    head = g[:m.start()].rpartition("/")[0]
    return bool(head) and (p == head or head.startswith(p + "/"))


def prior_section(c, md: str) -> str:
    """チケットの「## 前からの試験を替えた所」（設定 cut.prior_heading）の中身"""
    heading = (c.cfg.get("cut") or {}).get("prior_heading") or "前からの試験を替えた所"
    m = re.search(rf"^#+\s*{re.escape(heading)}\s*$(.*?)(?=^#|\Z)", md, re.M | re.S)
    return m.group(1) if m else ""


PRIOR_WORD = re.compile(r"^[\s`*）)」]*[:：]?\s*(替えない|替える)")


def prior_verdict(c, md: str, name: str) -> tuple[str | None, str]:
    """「## 前からの試験を替えた所」の name（ファイルか行 ID）の行の判定：name の直後（区切りの後）の最初の語だけで「替える／替えない」を決め、
    訳の中の字は見ない（「…ほかの行は替えない」を替えないと読んで止めた・2026-12-04 K-1408）。(判定か None, その後の字)"""
    for line in prior_section(c, md).splitlines():
        if name in line:
            rest = line.split(name, 1)[1]
            m = PRIOR_WORD.match(rest)
            return (m.group(1), rest[m.end():]) if m else (None, rest)
    return None, ""


def prior_changed(c, md: str, name: str) -> bool:
    """「## 前からの試験を替えた所」に name を「替える」と書いた行がある＝この葉の実装に合わせて替えた前からの試験"""
    return prior_verdict(c, md, name)[0] == "替える"


def _merge(a: dict, b: dict) -> dict:
    out = dict(a)
    for k, v in (b or {}).items():
        out[k] = _merge(a[k], v) if isinstance(v, dict) and isinstance(a.get(k), dict) else v
    return out


def _yaml(text: str) -> dict:
    try:
        import yaml  # noqa: PLC0415
    except ImportError:
        raise FlowError("PyYAML が要る（pip install pyyaml）")
    return yaml.safe_load(text) or {}


# 上げる先が同時の push を一時的に断る文（並べて上げると出る・2026-11-22 GitHub で実測）。当たれば間を空けて上げ直す
PUSH_RETRY = re.compile(r"cannot lock ref|unable to rename temporary|remote rejected|failed to push some refs|RPC failed|Connection reset|timed out", re.I)


def git(root: pathlib.Path, *args: str, check: bool = True) -> str:
    for n in range(4 if args[:1] == ("push",) else 1):
        with _worktree_lock(root, args):
            r = subprocess.run(["git", "-C", str(root), "-c", "core.quotepath=off", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode == 0 or not PUSH_RETRY.search(r.stderr):
            break
        time.sleep(5 * (n + 1))
    if check and r.returncode != 0:
        raise FlowError(f"git {' '.join(args)}：{r.stderr.strip()[:300]}")
    return r.stdout.strip()


@contextlib.contextmanager
def _worktree_lock(root: pathlib.Path, args: tuple):
    """git worktree の足す・消す・片付けを、同じリポジトリの中で 1 つずつにする（段ごとの取り込みが同時に回る。片方が消している
    作業場所の記録を、もう片方の add が読みに行って落ちた：failed to read .git/worktrees/<名>/commondir）。worktree の命令は全部 git() を通す"""
    if args[:1] != ("worktree",):
        yield
        return
    common = subprocess.run(["git", "-C", str(root), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                            capture_output=True, text=True).stdout.strip() or str(root)
    with open(pathlib.Path(common) / "ticket-flow-worktree.lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        yield


def repo_root(start: str | os.PathLike = ".") -> pathlib.Path:
    """主の作業場所（作業場所の枝からでも、同じ状態ファイルを指すため）"""
    common = git(pathlib.Path(start), "rev-parse", "--path-format=absolute", "--git-common-dir")
    return pathlib.Path(common).parent


def use_account(account: str | None) -> None:
    """gh のアカウントを使い分ける人：このプロジェクトでは github_account のアカウントで gh も git の上げ下ろしも動かす。
    鍵（token）はこの命令の間だけ環境に置き、画面にもファイルにも出さない（git は gh の資格の受け渡しで同じ鍵を使う）"""
    if not account or os.environ.get("GH_TOKEN"):
        return
    r = subprocess.run(["gh", "auth", "token", "-u", account], capture_output=True, text=True)
    tok = r.stdout.strip()
    if r.returncode != 0 or not tok:
        raise FlowError(f"gh のアカウント {account}（設定 github_account）でログインしていない。gh auth login -h github.com で足す")
    os.environ["GH_TOKEN"] = tok


class Ctx:
    """設定・状態・チケットの読み書き。config は主の作業場所の ticket-flow.yaml"""

    def __init__(self, start: str | os.PathLike = "."):
        self.root = repo_root(start)
        path = self.root / "ticket-flow.yaml"
        if not path.is_file():
            raise FlowError(f"設定 {path} が無い。references/setup.md の手順で置く（assets/ticket-flow.example.yaml が雛形）")
        self.cfg = _merge(DEFAULTS, _yaml(path.read_text(encoding="utf-8")))
        local = self.root / pathlib.Path(self.cfg.get("state") or ".ticket-flow/state.json").parent / "local.yaml"
        if local.is_file():   # この台だけの上書き（同時の本数など）。版に入れない置き場（状態と同じ所）に置く
            self.cfg = _merge(self.cfg, _yaml(local.read_text(encoding="utf-8")))
        if not self.cfg.get("mainline"):
            raise FlowError("設定に mainline（取り込む先の枝）が無い")
        self.mainline = self.cfg["mainline"]
        self.state_path = self.root / self.cfg["state"]
        use_account(self.cfg.get("github_account"))
        self.tests_rx = re.compile(self.cfg["tests_pattern"])
        # CI を別のリポジトリで流す（設定 ci.remote＝CI の枝を上げる先の git の remote・ci.repo＝回を出す先 owner/name）。
        # 無ければ本線を上げる先（remote）と同じ。本線を上げる先は変えない
        ci = self.cfg.get("ci") or {}
        self.ci_remote = ci.get("remote") or self.cfg.get("remote")
        # 前の設定 ci.queue_remote・ci.queue_repo は、置き場をもう 1 つ足す書き方として読む
        self.queue_remote = ci.get("queue_remote") or self.ci_remote
        self.queue_repo = ci.get("queue_repo")
        self.ci_targets = ci_targets(ci, self.ci_remote, self.queue_remote, self.queue_repo)
        if ci.get("repo") or self.ci_targets[0].get("repo"):
            os.environ["GH_REPO"] = ci.get("repo") or self.ci_targets[0]["repo"]

    # ── 状態 ──
    @contextlib.contextmanager
    def locked(self):
        """状態を読んで書く間だけ鍵を持つ（同時に動く TS と PM が壊さないように）"""
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.state_path.with_suffix(".lock"), "a") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            st = self.load()
            yield st
            self.save(st)

    def load(self) -> dict:
        if not self.state_path.is_file():
            return {"tickets": {}, "queue": [], "log": []}
        return json.loads(self.state_path.read_text(encoding="utf-8"))

    def save(self, st: dict) -> None:
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.state_path)

    # ── チケット ──
    def ticket_path(self, tid: str, root: pathlib.Path | None = None) -> pathlib.Path:
        t = self.cfg["tickets"]
        return (root or self.root) / t["dir"] / t["file"].format(id=tid)

    def ticket(self, tid: str, root: pathlib.Path | None = None) -> dict:
        p = self.ticket_path(tid, root)
        if not p.is_file():
            raise FlowError(f"チケット {p} が無い")
        md = p.read_text(encoding="utf-8")
        return parse_ticket(md, tid, self.cfg, self.ancestors(md, root))

    def ancestors(self, md: str, root: pathlib.Path | None = None) -> list[str]:
        """親・祖父…の ID（子や孫のチケットは、祖先の行 ID の表を分けて持つことがある）"""
        key = {**DEFAULTS["tickets"]["fields"], **self.cfg["tickets"].get("fields", {})}["parent"]
        out: list[str] = []
        while (pid := header_scalar(md, key)) and pid not in out and len(out) < 10:
            out.append(pid)
            pp = self.ticket_path(pid, root)
            md = pp.read_text(encoding="utf-8") if pp.is_file() else ""
        return out

    def is_test(self, path: str) -> bool:
        return bool(self.tests_rx.search(path))

    def is_registry(self, path: str) -> bool:
        """試験の形をした登録先（設定 test_registries）。作る段でも足せる・F2 の試験の凍結に数えない"""
        return any(path_hits(path, g) for g in self.cfg.get("test_registries") or [])

    def is_ci_script(self, path: str) -> bool:
        """段の全部の CI の物差し（CI の台本・検査）：流す workflow（ci.workflow）と設定 ci.scripts の形（path_hits・! で外す）。
        試験・登録先・生成物（changes_ignore：葉の持ち物でなく段の枝で作り直す）は物差しに数えない（design.md「測る道具を測られる段の中で直さない」）"""
        pats = [f".github/workflows/{self.cfg['ci']['workflow']}", *((self.cfg.get("ci") or {}).get("scripts") or [])]
        pats += ["!" + g for g in self.cfg.get("changes_ignore") or []]
        hit = any(path_hits(path, g) for g in pats if not g.startswith("!"))
        return hit and not any(path_hits(path, g[1:]) for g in pats if g.startswith("!")) and not self.is_test(path) and not self.is_registry(path)

    def frozen_test(self, path: str) -> bool:
        """作る段から先で変えてはいけない試験のファイル（試験の形で、登録先でない）"""
        return self.is_test(path) and not self.is_registry(path)

    def out_dir(self, tid: str) -> pathlib.Path:
        d = self.root / ".ticket-flow" / "out" / tid
        d.mkdir(parents=True, exist_ok=True)
        return d


def ci_targets(ci: dict, ci_remote: str, queue_remote: str, queue_repo: str | None) -> list[dict]:
    """CI の置き場の並び（design.md「CI の置き場」）：[{name, remote, repo, capacity, queue}]。capacity は同時に流せる組（job）の数。
    設定 ci.targets が無ければ、今の ci.remote・ci.repo・ci.parallel を 1 つの置き場として読む（並びの長さ 1 の場合）。
    前の設定の置き場（ci.queue_remote・ci.queue_repo）が並びに無ければ足す（並びの最後・印 queue は前の設定の名残で、使う順には効かない）"""
    cap = int(ci.get("parallel") or 1)
    raw = ci.get("targets") or [{"name": "ci", "remote": ci_remote, "repo": ci.get("repo"), "capacity": cap}]
    out = []
    for i, t in enumerate(raw):
        t = t or {}
        out.append({"name": str(t.get("name") or t.get("remote") or f"ci{i}"), "remote": t.get("remote") or ci_remote,
                    "repo": t.get("repo") or None, "capacity": max(1, int(t.get("capacity") or cap)), "queue": bool(t.get("queue"))})
    if (ci.get("queue_remote") or queue_repo) and not any(t["queue"] or (t["remote"], t["repo"]) == (queue_remote, queue_repo) for t in out):
        out.append({"name": "queue", "remote": queue_remote, "repo": queue_repo, "capacity": cap, "queue": True})
    for t in out:
        t["queue"] = bool(t["queue"] or ((ci.get("queue_remote") or queue_repo) and (t["remote"], t["repo"]) == (queue_remote, queue_repo)))
    if len({t["name"] for t in out}) != len(out):
        raise FlowError("設定 ci.targets の name が重なっている（置き場ごとに別の名前にする）")
    return out


def header_list(md: str, key: str) -> list[str] | None:
    m = re.search(rf"^{re.escape(key)}:\s*\[(.*?)\]\s*$", md, re.M)
    if not m:
        return None
    return [x.strip().strip("'\"") for x in m.group(1).split(",") if x.strip().strip("'\"")]


def header_scalar(md: str, key: str) -> str | None:
    m = re.search(rf"^{re.escape(key)}:[ \t]*([^\s\[\]#]+)[ \t]*$", md, re.M)
    return m.group(1).strip("'\"") if m else None


def parse_ticket(md: str, tid: str, cfg: dict, ancestors: list[str] | tuple = ()) -> dict:
    """行 ID は自分の番号か祖先の番号を頭に持つもの（孫は親の表の行を分けて持つ）"""
    f = cfg["tickets"]["fields"]
    heads = "|".join(re.escape(x.replace("-", "")) for x in [tid, *ancestors])
    rx = re.compile(r"\b" + cfg["tickets"]["row_pattern"].replace("{nodash}", f"(?:{heads})") + r"\b")
    rows = sorted(set(rx.findall(md)))
    # ```judge-skip の囲みに「- <行>: <訳>」と書いた行は、段の CI では判定しない（その CI では流せない行。訳が無い行は外さない）
    skipped: set[str] = set()
    for block in re.findall(r"^```judge-skip[ \t]*\n(.*?)^```", md, re.M | re.S):
        for line in block.splitlines():
            m = re.match(r"\s*-\s*(\S+?)\s*[:：]\s*(\S.*)$", line)
            if m and rx.fullmatch(m.group(1)):
                skipped.add(m.group(1))
    rows = [r for r in rows if r not in skipped]
    return {"id": tid, "rows": rows, "judge_skip": sorted(skipped), "tests": header_list(md, f["tests"]), "changes": header_list(md, f["changes"]),
            "depends_on": header_list(md, f["depends_on"]) or [], "ancestors": list(ancestors), "text": md}


def record(x: dict, frm: str, to: str, by: str, note: str = "") -> None:
    x.setdefault("history", []).append({"at": now(), "from": frm, "to": to, "by": by, "note": note})
    x["stage"] = to


def remove_worktree(root: pathlib.Path, wt: str | os.PathLike | None, force: bool = False) -> str:
    """作業場所を消す（枝は残す・作業場所を消すのはここだけ）。消せなければ git の訳を返す（消えた・無かったら空）"""
    if wt and pathlib.Path(wt).is_dir():
        try:
            git(root, "worktree", "remove", *(["--force"] if force else []), str(wt))
        except FlowError as e:
            return str(e)[:300]
    git(root, "worktree", "prune", check=False)
    return ""


def tree_of(root: pathlib.Path, rev: str = "HEAD") -> str:
    return git(root, "rev-parse", f"{rev}^{{tree}}")
