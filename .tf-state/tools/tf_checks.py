#!/usr/bin/env python3
"""ticket-flow の設定から呼ぶ Kaname の検査（2026-12-04 v104-cfg・スキル v1.0.4 の版を入れたときの設定 R-230・R-232・R-236）。

  tf_checks.py copy  <sha> [files…]   stage.copy_cmd（R-230）：<sha> の木で写しの検出（ci/dup_check.py）。<sha>^（段の枝の前の先頭）に
                                       無かった赤だけを数える（前からある写しで全部の葉を止めない）。根（主の作業場所）で流れる
  tf_checks.py types <sha> [files…]   stage.entry_check（R-236）：<sha> の木で CI と同じ型の検査（pnpm type-check の 2 つ＋画面の
                                       next typegen ＋ tsc・v3-gate.yml の 115・210 行）。<sha>^ に無かった赤だけを数える（<sha>^ の結果は覚えて使う）
  tf_checks.py self [K-番号]          build.self_checks（R-232）：葉の作業場所（cwd）の持ち物（changes:・tests:・carry:）の変え（本線との分かれ目
                                       から・まだコミットしていない物も）を、3 方向で、段の枝の今の先頭＋まだ段の枝に入っていない依存の葉の物の上に置いた一時の木で、
                                       作り手（regen）と CI と同じ型を流し、置く前の同じ木に無かった赤だけを数える（前からの赤・依存の
                                       作りかけでは止めない）。prettier --check は葉の試験でないファイルだけ（試験は作る人が変えられない）

終わり方：0 緑 ／ 1 赤（訳を出す）／ 2 使い方・準備の誤り。木は .ticket-flow/wt/tf-entry（使い回す・鍵つき）と一時の展開だけ。根の作業場所は書かない。
"""
from __future__ import annotations

import collections
import fcntl
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
MAINLINE = "claude/modest-lamport-77ue02"
NODE = f"{pathlib.Path.home()}/.nvm/versions/node/v22.23.2/bin:/opt/homebrew/bin"
ENV = {**os.environ, "PATH": f"{NODE}:{os.environ.get('PATH', '')}"}
WT = ROOT / ".ticket-flow" / "wt" / "tf-entry"
CACHE = ROOT / ".ticket-flow" / "wt" / "tf-entry-cache"
TESTS = re.compile(r"(^|/)(tests?|__tests__)/|\.(test|spec)\.(m|c)?(ts|tsx|js|jsx)$|(^|/)test_[^/]+\.py$|_test\.py$")   # ticket-flow.yaml の tests_pattern
TS_ERR = re.compile(r"^(?P<f>\S.*?)\((?P<l>\d+),\d+\): error (?P<code>TS\d+): (?P<msg>.*)$")   # 道に ( ) を持つ物（app/(dev)/…）も読む


def sh(cmd: list[str], cwd: pathlib.Path, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env or ENV)


def git(*a: str, cwd: pathlib.Path = ROOT) -> str:
    r = sh(["git", *a], cwd)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(a)} が落ちた：{r.stderr.strip()[-300:]}") from None
    return r.stdout.strip()


# ── 写し ──

def copy_reds(sha: str) -> list[str]:
    with tempfile.TemporaryDirectory(prefix="tf-copy-") as d:
        cfg = json.loads(git("show", f"{sha}:ci/dup-check.json"))
        tops = sorted({g.split("/")[0] for g in cfg["include"]} | {"ci"})
        tops = [t for t in tops if sh(["git", "cat-file", "-e", f"{sha}:{t}"], ROOT).returncode == 0]
        a = subprocess.Popen(["git", "archive", sha, *tops], cwd=ROOT, stdout=subprocess.PIPE)
        subprocess.run(["tar", "-x", "-C", d], stdin=a.stdout, check=True)
        a.wait()
        r = sh([sys.executable, f"{d}/ci/dup_check.py", "--root", d], ROOT)
        if r.returncode not in (0, 1):
            raise SystemExit(f"写しの検出が {r.returncode} で終わった：{r.stdout.strip()[-400:]}")
        return [ln.strip() for ln in r.stdout.splitlines() if ln.startswith("  ")]


def norm_copy(line: str) -> str:
    return re.sub(r"（\d+ 行）|:\d[\d,\-]*", "", line)


def cmd_copy(sha: str, files: list[str]) -> int:
    now, base = copy_reds(sha), {norm_copy(x) for x in copy_reds(f"{sha}^")}
    new = [x for x in now if norm_copy(x) not in base]
    for x in new:
        print(f"写しの赤（この葉で増えた）：{x}")
    print(f"写しの検出：{len(now)} 件の赤のうち、この葉で増えた物 {len(new)} 件（葉のファイル {len(files)} 本）")
    return 1 if new else 0


# ── 型 ──

def ts_errors(out: str, prefix: str = "") -> list[tuple[str, int, str, str]]:
    errs = []
    for ln in out.splitlines():
        m = TS_ERR.match(ln.strip())
        if m:
            errs.append((prefix + m["f"].strip(), int(m["l"]), m["code"], m["msg"].strip()))
    return errs


def type_check(tree: pathlib.Path) -> list[tuple[str, int, str, str]] | str:
    """CI と同じ型の検査を全部流し、赤を全部返す（1 つ落ちても残りを流す）。準備が落ちたら訳の字"""
    if sh(["pnpm", "install", "--frozen-lockfile", "--offline", "--silent"], tree).returncode != 0:
        r = sh(["pnpm", "install", "--frozen-lockfile", "--silent"], tree)
        if r.returncode != 0:
            return f"pnpm install --frozen-lockfile が落ちた（lock の食い違い）：{(r.stdout + r.stderr).strip()[-400:]}"
    errs = []
    for cmd in (["pnpm", "exec", "tsc", "-b", "tsconfig.json"], ["pnpm", "exec", "tsc", "--noEmit", "-p", "apps/e2e/tsconfig.json"]):
        errs += ts_errors((r := sh(cmd, tree)).stdout + r.stderr)
    web = {**ENV, "NEXT_DIST_DIR": ".next-prod"}
    r = sh(["pnpm", "--filter", "@kaname/web", "exec", "next", "typegen"], tree, web)
    if r.returncode != 0:
        return f"next typegen が落ちた：{(r.stdout + r.stderr).strip()[-400:]}"
    r = sh(["pnpm", "--filter", "@kaname/web", "exec", "tsc", "--noEmit"], tree, web)   # --incremental は付けない（道の型 link.d.ts だけ変わった時に前の結果を使い、typedRoutes の赤を見落とした・実測）
    return errs + ts_errors(r.stdout + r.stderr, "apps/web/")


def at(sha: str) -> list[tuple[str, int, str, str]] | str:
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f"{sha}.json"
    if f.is_file():
        return [tuple(x) for x in json.loads(f.read_text())]
    if not WT.exists():
        git("worktree", "add", "-q", "--detach", str(WT), sha)
    git("checkout", "-q", "--detach", "--force", sha, cwd=WT)
    got = type_check(WT)
    if isinstance(got, list):
        f.write_text(json.dumps(got, ensure_ascii=False))
    return got


def diff_errs(base: list, now: list) -> list:
    """now のうち base に無い赤（行の番号は葉の変えでずれるので数えない・同じ物は数で引く）"""
    key = lambda e: (e[0], e[2], e[3])  # noqa: E731
    left = collections.Counter(map(key, base))
    new = []
    for e in now:
        if left[key(e)] > 0:
            left[key(e)] -= 1
        else:
            new.append(e)
    return new


def cmd_types(sha: str, files: list[str]) -> int:
    with open(ROOT / ".ticket-flow" / "wt" / "tf-entry.lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        base, now = at(f"{sha}^"), at(sha)
    if isinstance(now, str):
        print(f"型の検査の準備が赤：{now}")
        return 1
    if isinstance(base, str):
        base = []
    new = diff_errs(base, now)
    for f, ln, code, msg in new[:60]:
        print(f"型の赤（この葉で増えた）：{f}:{ln} {code} {msg[:200]}")
    print(f"型の検査（CI と同じ 3 つ）：赤 {len(now)} 件のうち、段の枝の前の先頭に無かった物 {len(new)} 件（葉のファイル {len(files)} 本）")
    return 1 if new else 0


# ── 作る人の確かめ ──

REGEN = "python3 scripts/ci/build_registries.py && python3 scripts/tickets/regen_all.py"   # catch_up.regen と同じ作り手


def skill_common():
    """ticket-flow の当て方（common.header_list・path_hits）をそのまま使う（[id] を字に持つ道も同じ当て方）"""
    d = (os.environ.get("TF_SKILL") or sh(["git", "config", "--get", "ticketflow.skill"], ROOT).stdout.strip()
         or str(pathlib.Path.home() / ".claude/skills/ticket-flow"))   # TF_SKILL は試しだけ（入れる前の写しで流す）
    sys.path.insert(0, f"{d}/scripts")
    import common  # noqa: PLC0415
    return common


def header_list(md: str, key: str) -> list[str]:
    return skill_common().header_list(md, key) or []


def owned(md: str, tid: str, files: set[str]) -> set[str]:
    """files のうち葉の持ち物（changes:・tests:・carry: とチケットの md）だけ。段の枝に入るのはこれだけ（ほかは切る段の机の写し）"""
    hits = skill_common().path_hits
    pats = [*header_list(md, "changes"), *header_list(md, "tests"), *header_list(md, "carry"), f"11_tickets/{tid}.md"]
    return {f for f in files if any(hits(f, g) for g in pats)}


def changed(top: pathlib.Path, fork: str, rev: str | None) -> tuple[set[str], set[str]]:
    """分かれ目 fork から変えたファイル（rev が None なら作業場所＝まだコミットしていない物と新しいファイルも）。(在る物, 消した物)"""
    args = ["diff", "--name-status", "--no-renames", fork] + ([rev] if rev else [])
    keep, gone = set(), set()
    for ln in git(*args, cwd=top).splitlines():
        st, f = ln.split("\t", 1)
        (gone if st.startswith("D") else keep).add(f)
    if rev is None:
        keep |= set(git("ls-files", "--others", "--exclude-standard", cwd=top).splitlines())
    return {f for f in keep if f}, gone


def deps_of(tid: str, cut: str | None, md: str, state: dict) -> list[str]:
    """依存の葉（依存の依存も）のうち、まだ段の枝に入っていない物（入った物は段の枝の先頭に在る）"""
    out, todo, seen = [], header_list(md, "depends_on"), set()
    while todo:
        d = todo.pop()
        if d in seen or d == tid:
            continue
        seen.add(d)
        y = (state.get("tickets") or {}).get(d) or {}
        if y.get("staged") or y.get("stage") == "done" or not y.get("branch"):
            continue
        out.append(d)
        dmd = sh(["git", "show", f"{cut}:11_tickets/{d}.md"], ROOT).stdout if cut else ""
        todo += header_list(dmd, "depends_on")
    return sorted(out)


def overlay(tree: pathlib.Path, top: pathlib.Path, fork: str, rev: str | None, keep: set[str], gone: set[str]) -> list[str]:
    """fork から rev（None なら top の作業場所）への変えを、3 方向で tree に当てる（ファイルを丸ごと置かない：段の枝でほかの葉が
    同じファイルに足した物を古い版で消さない・ticket-flow の入れ方と同じ）。新しいファイルは葉の版を置く。ぶつかるファイルは
    段の枝の版のままにして、その名前を返す"""
    tracked = sorted(f for f in keep if sh(["git", "cat-file", "-e", f"{fork}:{f}"], top).returncode == 0) + sorted(gone)
    patch = subprocess.run(["git", "diff", "--binary", "--no-renames", fork, *([rev] if rev else []), "--", *tracked],
                           cwd=top, capture_output=True, check=True).stdout if tracked else b""
    whole = sorted(set(keep) - set(tracked))
    if patch:
        r = subprocess.run(["git", "apply", "--3way", "--whitespace=nowarn"], cwd=tree, input=patch, capture_output=True)
        bad = set(git("diff", "--name-only", "--diff-filter=U", cwd=tree).splitlines())
        if r.returncode != 0 and not bad:   # 3 方向にもできない（元の版が無いなど）：1 本ずつ当て、当たらない物は段の枝の版のまま
            bad = set()
            for f in tracked:
                one = subprocess.run(["git", "diff", "--binary", "--no-renames", fork, *([rev] if rev else []), "--", f], cwd=top, capture_output=True).stdout
                if one and subprocess.run(["git", "apply", "--3way", "--whitespace=nowarn"], cwd=tree, input=one, capture_output=True).returncode != 0:
                    bad.add(f)
            bad |= set(git("diff", "--name-only", "--diff-filter=U", cwd=tree).splitlines())
        if bad:   # ぶつかる所は段の枝の版のまま（葉の古い版で、ほかの葉が足した物を消して偽の赤を出さない・入れるときに作った人が解く）
            git("reset", "-q", "--", *sorted(bad), cwd=tree)
            for f in sorted(bad):
                if sh(["git", "cat-file", "-e", f"HEAD:{f}"], tree).returncode == 0:
                    git("checkout", "-q", "HEAD", "--", f, cwd=tree)
                else:
                    (tree / f).unlink(missing_ok=True)
        clash = sorted(bad)
    else:
        clash = []
    for f in whole:
        dst = tree / f
        mine = (top / f).read_bytes() if rev is None else subprocess.run(["git", "show", f"{rev}:{f}"], cwd=top, capture_output=True, check=True).stdout
        if dst.is_file() and dst.read_bytes() != mine:   # 元に無く、段の枝に別の版がある（ほかの葉も足した）：段の枝の版のまま
            clash.append(f)
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(mine)
    return sorted(clash)


def regen_and_check(tree: pathlib.Path) -> list[tuple[str, int, str, str]] | str:
    r = subprocess.run(REGEN, shell=True, cwd=tree, capture_output=True, text=True, errors="replace", env=ENV)
    if r.returncode != 0:
        return f"作り手（{REGEN}）が落ちた：{(r.stdout + r.stderr).strip().splitlines()[-1:]}"
    return type_check(tree)


def cmd_self(tid: str | None) -> int:
    """葉の作業場所（cwd）の変えを、段の枝の今の先頭＋まだ入っていない依存の葉の物の上に置いた一時の木で、作り手と CI と同じ型を流す。
    葉を置く前の同じ木に無かった赤だけを数える（前からの赤・依存の作りかけでは止めない）。prettier は葉の試験でないファイルだけ"""
    top = pathlib.Path(git("rev-parse", "--show-toplevel", cwd=pathlib.Path.cwd()))
    tid = tid or re.sub(r"^t/", "", git("branch", "--show-current", cwd=top))
    state = json.loads((ROOT / ".ticket-flow" / "state.json").read_text(encoding="utf-8"))
    y = (state.get("tickets") or {}).get(tid)
    if not re.fullmatch(r"K-\d+", tid or "") or y is None:
        print(f"葉の番号が分からない（枝 t/K-<番号> の作業場所で流す・今：{tid}）")
        return 2
    cut = y.get("cut") or y.get("stage_cut")
    ib = f"i/{cut.split('/', 1)[1]}" if cut else ""
    base_rev = ib if ib and sh(["git", "rev-parse", "-q", "--verify", f"refs/heads/{ib}"], ROOT).returncode == 0 else MAINLINE
    md = (top / "11_tickets" / f"{tid}.md").read_text(encoding="utf-8") if (top / "11_tickets" / f"{tid}.md").is_file() else ""
    deps = deps_of(tid, cut, md, state)
    fork = git("merge-base", "HEAD", MAINLINE, cwd=top)
    put = (y.get("staged") or {}).get("leaf") if (y.get("staged") or {}).get("branch") == base_rev else None
    if put and sh(["git", "cat-file", "-e", f"{put}^{{commit}}"], top).returncode == 0:
        fork = put   # もう段の枝に入った葉：元は前に入れた葉の版（その後の変えだけを当てる・ticket-flow の入れ直しと同じ）
    mine, mine_gone = changed(top, fork, None)
    mine, mine_gone = owned(md, tid, mine), owned(md, tid, mine_gone)
    with tempfile.TemporaryDirectory(prefix=f"tf-self-{tid}-") as d:
        tree = pathlib.Path(d) / "tree"
        git("worktree", "add", "-q", "--detach", str(tree), base_rev)
        try:
            for dep in deps:
                br = state["tickets"][dep]["branch"]
                fk = git("merge-base", br, MAINLINE)
                dmd = sh(["git", "show", f"{br}:11_tickets/{dep}.md"], ROOT).stdout
                k, g = changed(ROOT, fk, br)
                overlay(tree, ROOT, fk, br, owned(dmd, dep, k), owned(dmd, dep, g))
            base = regen_and_check(tree)
            clash = overlay(tree, top, fork, None, mine, mine_gone)
            now = regen_and_check(tree)
            if isinstance(now, str):
                print(f"型の検査の準備が赤：{now}")
                return 1
            new = diff_errs(base if isinstance(base, list) else [], now)
            fmt = sorted(f for f in mine if not TESTS.search(f) and re.search(r"\.(ts|tsx|mjs|js|json|ya?ml|md|css)$", f))
            pr = sh(["pnpm", "exec", "prettier", "--check", "--ignore-unknown", *fmt], tree) if fmt else None
        finally:
            git("worktree", "remove", "--force", str(tree))
    for f, ln, code, msg in new[:60]:
        print(f"型の赤（この葉で増えた）：{f}:{ln} {code} {msg[:200]}")
    if clash:
        print(f"注意：段の枝の今の版と 3 方向で合わず、段の枝の版のまま見たファイル {len(clash)} 本（入れるときにぶつかる所）：{' '.join(clash[:10])}")
    if pr and pr.returncode != 0:
        print("prettier --check が赤（pnpm exec prettier --write <ファイル> で直す）：\n" + "\n".join((pr.stdout + pr.stderr).strip().splitlines()[-30:]))
    print(f"作る人の確かめ（{base_rev} の先頭＋まだ入っていない依存 {len(deps)} 本{'（' + ' '.join(deps) + '）' if deps else ''}の上）："
          f"葉が変えたファイル {len(mine)} 本・型の赤 この葉で増えた物 {len(new)} 件（木の全部 {len(now)} 件）・prettier {len(fmt)} 本 "
          + ("緑" if not pr or pr.returncode == 0 else "赤"))
    return 1 if new or (pr and pr.returncode != 0) else 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["self"] and len(argv) <= 2:
        return cmd_self(argv[1] if len(argv) == 2 else None)
    if len(argv) >= 2 and argv[0] in ("copy", "types"):
        sha = git("rev-parse", "--verify", f"{argv[1]}^{{commit}}")
        return (cmd_copy if argv[0] == "copy" else cmd_types)(sha, argv[2:])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
