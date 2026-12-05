"""実装済みにする前（build → verify・flow.build_left から）に、作る人が書いた物を決まりの台帳の決まりに照らす。
見るのは自分のコミット（このチケットの番号で始まる・机を置いたコミットを除く）と、その差分で足した行だけ。生成物（changes_ignore）は見ない。
決まりはプロジェクトで外せる（設定 rules_off・project_rules）。名前の違いは設定 code で受ける。

  R-021 取り込まない   本線を取り込んでいない（本線との分かれ目が、葉の枝を作った時の版から進んでいない）。
                       ほかの葉の枝（t/…）のコミットを合わせのコミットで取り込んでいない
  R-161 ファイルの大きさ 自分が変えたコードのファイルが code.file_lines（800）行を超えたまま増えた・新しく超えた
  R-163 黙って飲み込まない 足した行に、空の catch・.catch(() => {})・except: pass が無い（訳の注釈を中に書けば空でない）
  R-169 コミットの文   自分のコミットの件名が設定 commit.pattern の形（無ければ「[<番号> ]<type>[(…)]: <中身>」・type は code.commit_types）
  R-178 ミドルウェア   変えた middleware.* が認証サーバを毎回呼ばない（getUser）。認証を見るなら matcher で api を外す
  R-182 転送の IP・国  足した行で転送の頭（x-forwarded-for・x-real-ip・cf-connecting-ip など）を読むのは code.trusted_ip_files だけ
  R-183 SRI           足した行の外の <script src="https://…"> に integrity が付いている
"""
from __future__ import annotations

import pathlib
import re

from common import git, path_hits

CODE = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".go", ".rs", ".java", ".kt", ".swift", ".rb", ".php", ".cs", ".cpp", ".cc",
        ".c", ".h", ".hpp", ".vue", ".svelte", ".css", ".scss", ".sh", ".dart", ".scala"}
TYPES = ["feat", "fix", "refactor", "docs", "test", "chore", "perf", "ci", "merge", "style", "build", "revert"]
SWALLOW = [(re.compile(r"\bcatch\s*(?:\([^)]*\))?\s*\{\s*\}"), "空の catch"),
           (re.compile(r"\.catch\(\s*(?:\(\s*\w*\s*\)|\w+)\s*=>\s*(?:\{\s*\}|undefined|null|void 0)\s*\)"), ".catch で黙って捨てる"),
           (re.compile(r"\bexcept\b[^\n:]*:\s*(?:pass|\.\.\.)\s*$", re.M), "except: pass"),
           (re.compile(r"\bexcept\b[^\n:]*:\s*\n\s*(?:pass|\.\.\.)\s*$", re.M), "except: pass"),
           (re.compile(r"\bif\s+err\s*!=\s*nil\s*\{\s*\}"), "空の if err != nil")]
FWD = re.compile(r"""(?i)(?:get|header|headers?\[)\s*\(?\s*['"](x-forwarded-for|x-real-ip|cf-connecting-ip|true-client-ip|x-client-ip|"""
                 r"""x-forwarded|forwarded|x-vercel-ip-country|cf-ipcountry|x-vercel-forwarded-for)['"]""")


def _code(c) -> dict:
    return c.cfg.get("code") or {}


def own_subjects(c, wt: pathlib.Path, x: dict) -> list[tuple[str, str]]:
    import flow  # noqa: PLC0415
    placed = flow.placed_commits(x)
    return [(s, sub) for s, _a, sub in flow.own_commits(c, wt, x) if s not in placed]


def added(c, wt: pathlib.Path, shas: list[str]) -> dict[str, str]:
    """ファイルごとの足した行（自分のコミットの差分・生成物と試験でない物を見る前の全部）"""
    ign = c.cfg.get("changes_ignore") or []
    out: dict[str, list[str]] = {}
    for sha in shas:
        cur = None
        for ln in git(wt, "show", "--no-renames", "-U0", "--format=", sha).splitlines():
            if ln.startswith("+++ "):
                f = ln[6:] if ln.startswith("+++ b/") else None
                cur = f if f and not any(path_hits(f, g) for g in ign) else None
            elif cur and ln.startswith("+") and not ln.startswith("+++"):
                out.setdefault(cur, []).append(ln[1:])
    return {f: "\n".join(v) for f, v in out.items()}


def no_pull(c, wt: pathlib.Path, tid: str, x: dict) -> list[str]:
    if __import__("old_stack").excl(x):   # 前の形で重ねて始めた葉は見ない
        return []
    log = git(wt, "reflog", "show", "--format=%H", f"refs/heads/t/{tid}", check=False).split()
    start = log[-1] if log else ""
    out = []
    mb = git(wt, "merge-base", c.mainline, "HEAD", check=False)
    if start and mb and not _anc(wt, mb, start):
        out.append(f"R-021 葉の枝が本線を取り込んでいる（作った時の版 {start[:10]} の後の本線 {mb[:10]} を持つ）。本線は取り込まない（段の枝で 1 回だけ合わせる）")
    others = [b for b in git(wt, "for-each-ref", "--format=%(refname:short)", "refs/heads/t/", check=False).split() if b != f"t/{tid}"]
    for m in git(wt, "rev-list", "--merges", f"{c.mainline}..HEAD", check=False).split():
        for p in git(wt, "rev-list", "--parents", "-n", "1", m).split()[2:]:
            hit = [b for b in others if _anc(wt, p, b) and not (start and _anc(wt, p, start))]
            if hit:
                out.append(f"R-021 合わせのコミット {m[:10]} がほかの葉の枝 {', '.join(hit[:3])} を取り込んでいる（ほかの葉は取り込まない）")
    return out


def _anc(wt: pathlib.Path, a: str, b: str) -> bool:
    import subprocess  # noqa: PLC0415
    return subprocess.run(["git", "-C", str(wt), "merge-base", "--is-ancestor", a, b], capture_output=True).returncode == 0


def sizes(c, wt: pathlib.Path, base: str, files: list[str]) -> list[str]:
    lim = int(_code(c).get("file_lines") or 800)
    out = []
    for f in files:
        p = wt / f
        if pathlib.PurePosixPath(f).suffix not in CODE or not p.is_file():
            continue
        n = len(p.read_text(encoding="utf-8", errors="replace").splitlines())
        if n <= lim:
            continue
        old = git(wt, "show", f"{base}:{f}", check=False)
        was = len(old.splitlines()) if old else 0
        if n > was:
            out.append(f"R-161 {f} が {n} 行（上限 {lim}・前は {was or '無し'}）。分ける")
    return out


def code_shapes(c, adds: dict[str, str]) -> list[str]:
    trusted = _code(c).get("trusted_ip_files") or []
    out = []
    for f, text in adds.items():
        if pathlib.PurePosixPath(f).suffix not in CODE:
            continue
        for rx, what in SWALLOW:
            if rx.search(text):
                out.append(f"R-163 {f} に {what}（黙って飲み込まない：扱うか、飲み込む訳を中に書く）")
                break
        m = FWD.search(text)
        if m and not c.is_test(f) and not any(path_hits(f, g) for g in trusted):
            out.append(f"R-182 {f} が転送の頭 {m.group(1)} を読む（信じてよいのは code.trusted_ip_files の 1 か所だけ）")
        for tag in re.findall(r"<script\b[^>]*\bsrc\s*=\s*['\"]https?://[^>]*>", text):
            if "integrity" not in tag:
                out.append(f"R-183 {f} の外のスクリプトに integrity（SRI）が無い：{tag[:60]}")
    return out


def middleware(wt: pathlib.Path, files: list[str]) -> list[str]:
    out = []
    for f in files:
        if not re.search(r"(^|/)middleware\.(ts|js|mjs)$", f) or not (wt / f).is_file():
            continue
        t = (wt / f).read_text(encoding="utf-8", errors="replace")
        if re.search(r"\.getUser\s*\(", t):
            out.append(f"R-178 {f} が認証サーバを毎回呼ぶ（getUser）。手元で読める物（getSession・getClaims）にし、守る頁だけで確かめる")
        if re.search(r"\b(getSession|getClaims|getUser|auth)\s*\(", t):
            mt = re.search(r"matcher\s*:\s*(\[[^\]]*\]|['\"][^'\"]*['\"])", t, re.S)
            if mt and not re.search(r"\?!\s*[^)]*\bapi\b", mt.group(1)):
                out.append(f"R-178 {f} は認証を見るのに matcher で /api を外していない（(?!api|…) を入れる）")
    return out


def subjects(c, tid: str, subs: list[tuple[str, str]]) -> list[str]:
    """設定 commit.pattern（ci_place.commit_rx・{id} がチケットの番号）があればその形、無ければ「[<番号> ]<type>: <中身>」"""
    import ci_place  # noqa: PLC0415
    types = _code(c).get("commit_types") or TYPES
    rx = ci_place.commit_rx(c.cfg, tid) or re.compile(rf"^(?:[A-Za-z][\w]*-\d+\s+)?(?:{'|'.join(map(re.escape, types))})(?:\([^)]*\))?!?: \S")
    bad = [f"{s[:10]}「{sub[:40]}」" for s, sub in subs if not rx.search(sub)]
    return [f"R-169 コミットの件名が決めた形（{rx.pattern[:60]}）でない：{', '.join(bad[:4])}"] if bad else []


def problems(c, tid: str, wt: pathlib.Path, x: dict, base: str) -> list[str]:
    import project_rules  # noqa: PLC0415
    on = lambda r: not project_rules.off(c, r)  # noqa: E731
    subs = own_subjects(c, wt, x)
    shas = [s for s, _ in subs]
    adds = added(c, wt, shas)
    files = sorted(adds)
    out: list[str] = []
    if on("R-021"):
        out += no_pull(c, wt, tid, x)
    if on("R-161"):
        out += sizes(c, wt, base, files)
    out += [p for p in code_shapes(c, adds) if on(p.split(" ", 1)[0])]
    if on("R-178"):
        out += middleware(wt, files)
    if on("R-169"):
        out += subjects(c, tid, subs)
    return out
