"""段の設計図（切る段の枝にある、コードではない共有の詳細：決定ログ・答えの記録・ER図・チケット・機能の文書など）。

範囲は設定 cut.shared の 1 か所（glob の並び）。試験の形のファイルは範囲に入れない。使わないプロジェクトは `shared: "none: <訳>"`。
置く物はどれもここの 1 つの規則 merge_text で合わせ、止めない（references/design.md「段の設計図は机に全部置く」）：
- 葉を始めるとき（flow.place_all）：作業場所に、自分の段の切る段の枝と、依存と親でたどる前の段の切る段の枝の範囲を置く（たどらない前の段・後の段の物は置かない・sources。入った葉の md は置かない・landed。決定の答えは記録に足す・fill_answers）。葉の carry: に同じ物を書かなくてよい（書いてあっても同じ中身）
- 始めた後は置き直さない：段の枝に入れるときに機械が合わせる（葉は段の枝を取り込まない・実装済みにするとき flow.cut_sync が持ち込むのはその葉の物だけ）
- 段の枝で：葉どうしの範囲のぶつかりはこの規則で解き（merge.catch_up）、段の全部の CI の前に切る段の今の版に合わせて生成物を作り直す（stageq.desk）
精査の記録（cut-review の blobs）は範囲の物を数えない（決定ログが増えても、葉のチケットと試験が同じなら記録は古くならない）。
"""
from __future__ import annotations

import re
import subprocess
import tempfile
from collections import Counter
import pathlib

from common import path_hits

# 範囲に入れない（コード・下絵・画面の作り）。範囲の glob がこれで終わっていたら設定の誤り
CODE_EXT = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".py", ".go", ".rs", ".sql", ".css", ".scss",
            ".html", ".sh", ".java", ".kt", ".swift", ".rb", ".php", ".png", ".svg")


def raw(cfg: dict):
    return (cfg.get("cut") or {}).get("shared")


def globs(c) -> list[str]:
    v = raw(c.cfg)
    return [g for g in v if isinstance(g, str) and g.strip()] if isinstance(v, list) else []


def problems(cfg: dict) -> list[str]:
    """setup check：範囲が無いのを黙って緑にしない"""
    v = raw(cfg)
    if v is None:
        return ["cut.shared（段の設計図の範囲：決定ログ・ER図・チケットの md など、葉の作業場所に全部置くコードではない共有の詳細の glob）が無い。"
                ".ticket-flow/local.yaml か ticket-flow.yaml の cut: に書く。使わないなら shared: \"none: <訳>\""]
    if isinstance(v, str):
        return [] if v.startswith("none:") and v[5:].strip() else ["cut.shared は glob の並びか \"none: <訳>\" にする"]
    if not isinstance(v, list) or not v or not all(isinstance(g, str) and g.strip() for g in v):
        return ["cut.shared は空でない glob の並びにする（使わないなら \"none: <訳>\"）"]
    bad = [g for g in v if g.rstrip("*").endswith(CODE_EXT) or g.endswith("/**") or g in ("**", "*")]
    out = [f"cut.shared にコード・下絵・フォルダ丸ごとの glob がある：{', '.join(bad)}（拡張子まで書く。例 07_functional/**/*.md）"] if bad else []
    a = (cfg.get("cut") or {}).get("answers")
    if a is None:
        out.append("cut.answers（決定が引く答えの記録：{file: <範囲の中の jsonl>, ref: <決定の中の答えの印の正規表現・組 1 が id>, backup: <控え・任意>}）が無い。"
                   "置いた決定の答えが記録に無いまま段の CI に出さないため。決定と答えを分けて持たないなら answers: \"none: <訳>\"")
    elif isinstance(a, str):
        out += [] if a.startswith("none:") and a[5:].strip() else ["cut.answers は {file, ref, backup} か \"none: <訳>\" にする"]
    elif not isinstance(a, dict) or not a.get("file") or not a.get("ref"):
        out.append("cut.answers には file（答えの記録）と ref（答えの印の正規表現）が要る")
    else:
        try:
            if re.compile(a["ref"]).groups < 1:
                out.append("cut.answers.ref に組（id を囲む ( )）が無い")
        except re.error as e:
            out.append(f"cut.answers.ref が正規表現でない：{e}")
        if not any(path_hits(a["file"], g) for g in v):
            out.append(f"cut.answers.file {a['file']} が cut.shared の範囲に無い（置く物でないと足せない）")
    return out


def is_shared(c, path: str) -> bool:
    """範囲の物か。試験の形と生成物（changes_ignore。足すだけの台帳 catch_up.union は生成物でないので数える）は入れない"""
    if not path or c.is_test(path) or not any(path_hits(path, g) for g in globs(c)):
        return False
    union = (c.cfg.get("catch_up") or {}).get("union") or []
    return not any(path_hits(path, g) for g in c.cfg.get("changes_ignore") or []) or any(path_hits(path, g) for g in union)


def show(root: pathlib.Path, rev: str | None, path: str) -> bytes | None:
    if not rev:
        return None
    r = subprocess.run(["git", "-C", str(root), "show", f"{rev}:{path}"], capture_output=True)
    return r.stdout if r.returncode == 0 else None


def paths_at(c, root: pathlib.Path, rev: str) -> list[str]:
    if not globs(c):
        return []
    out = subprocess.run(["git", "-C", str(root), "-c", "core.quotepath=off", "ls-tree", "-r", "--name-only", rev],
                         capture_output=True, text=True, encoding="utf-8").stdout
    return [p for p in out.splitlines() if is_shared(c, p)]


def _lines(b: bytes | None) -> Counter:
    return Counter((b or b"").splitlines())


def _older(base: bytes | None, side: bytes, other: bytes) -> bool:
    """side が base に足した行が、全部 other に在る（side は other の古い写し）"""
    have = _lines(other)
    return all(have[ln] >= n for ln, n in (_lines(side) - _lines(base)).items())


def _merge_file(base: bytes | None, ours: bytes, theirs: bytes, union: bool) -> tuple[bytes, bool]:
    with tempfile.TemporaryDirectory() as d:
        t = pathlib.Path(d)
        for n, body in (("o", ours), ("b", base or b""), ("t", theirs)):
            (t / n).write_bytes(body)
        r = subprocess.run(["git", "merge-file", "-p", *(["--union"] if union else []), str(t / "o"), str(t / "b"), str(t / "t")],
                           capture_output=True)
    return r.stdout, r.returncode == 0


def _union(base: bytes | None, ours: bytes, theirs: bytes) -> bytes:
    """両方の行を残す。ただし片方が変えた・消した元の行は残さない（1 行ずつ数える：残す数＝ours＋theirs−base）。
    元の行を片方が書き足し・片方がそのままだと、git の union は古い行と新しい行を両方残した（ER図の ticket_handovers が 2 行・K-924）"""
    out = _merge_file(base, ours, theirs, True)[0].splitlines(keepends=True)
    b, o, t = _lines(base), _lines(ours), _lines(theirs)
    have = _lines(b"".join(out))
    extra = {ln: n for ln in have if (n := have[ln] - max(o[ln] + t[ln] - b[ln], 0)) > 0}
    keep = []
    for ln in reversed(out):
        k = ln.rstrip(b"\r\n")
        if extra.get(k, 0) > 0:
            extra[k] -= 1
            continue
        keep.append(ln)
    return b"".join(reversed(keep))


_HEAD = re.compile(rb"^#{1,2} ")


def _sections(b: bytes) -> list[tuple[bytes, bytes]]:
    """md を見出し（# と ##）ごとに分ける：[(見出しの行, 中身)]。先頭の見出しの前は鍵 b"" """
    out: list[tuple[bytes, bytes]] = [(b"", b"")]
    for ln in b.splitlines(keepends=True):
        if _HEAD.match(ln):
            out.append((ln.rstrip(b"\r\n"), ln))
        else:
            out[-1] = (out[-1][0], out[-1][1] + ln)
    return out


def _md_merge(base: bytes | None, ours: bytes, theirs: bytes) -> tuple[bytes, str]:
    """節ごとの和：同じ見出しの節は中身を合わせ（行の規則）、片方にしか無い節は、相手の並びで前にある節の後ろに足す"""
    bs, os_, ts = dict(_sections(base or b"")), _sections(ours), _sections(theirs)
    out, how = list(os_), "sections"
    keys = [k for k, _ in out]
    tkeys = [k for k, _ in ts]
    for j, (k, body) in enumerate(ts):
        if k in keys:
            i = keys.index(k)
            if out[i][1] != body:
                merged, h = merge_text(bs.get(k), out[i][1], body, path="")
                out[i] = (k, merged or b"")
                how = "union" if h == "union" else how
        else:   # 相手の並びで後ろにある節のうち、こちらにも在る最初の節の前に。無ければ最後に（段の順に足す）
            nxt = next((keys.index(n) for n in tkeys[j + 1:] if n in keys), len(out))
            out.insert(nxt, (k, body))
            keys.insert(nxt, k)
    text = b"".join(body for _, body in out)
    return text, how


def merge_text(base: bytes | None, ours: bytes | None, theirs: bytes | None, fallback: bool = True, path: str = "") -> tuple[bytes | None, str]:
    """1 つの規則：(中身（None は消す）, どう合わせたか)。どう＝"" ふつう／"older" 片方が古い写し／"sections" md の節ごとの和／
    "union" 両方の行を残した／"clash" 合わせられない。fallback=False（範囲の外の物）は古い写し・節・両方の行を使わず、ぶつかれば clash"""
    if ours == theirs or theirs == base:
        return ours, ""
    if ours == base:
        return theirs, ""
    if theirs is None or ours is None:      # 片方が消し、片方が変えた：変えた方を残す
        return (ours if theirs is None else theirs), ""
    out, ok = _merge_file(base, ours, theirs, False)
    if ok:
        return out, ""
    if not fallback:
        return None, "clash"
    if _older(base, ours, theirs):
        return theirs, "older"
    if _older(base, theirs, ours):
        return ours, "older"
    if path.endswith(".md"):
        return _md_merge(base, ours, theirs)
    return _union(base, ours, theirs), "union"


def is_ticket_md(c, path: str) -> bool:
    tk = c.cfg["tickets"]
    pre, suf = tk["file"].split("{id}", 1)
    d, _, name = path.rpartition("/")
    return d == tk["dir"].rstrip("/") and name.startswith(pre) and name.endswith(suf)


def leaf_files(c, wt: pathlib.Path, tid: str) -> list[str]:
    """葉が changes: に書いて自分で変える物（ほかのチケットの md・ER図など）。その葉の物：持ち主の版や机の版で上書きせず 3 方向で合わせる"""
    from common import parse_ticket  # noqa: PLC0415
    body = show(wt, "HEAD", c.ticket_path(tid, pathlib.Path(".")).as_posix())
    return list(parse_ticket(body.decode("utf-8", "replace"), tid, c.cfg)["changes"] or []) if body else []


def owns(mine, path: str) -> bool:
    return any(path_hits(path, g) for g in mine)


def merge_path(c, path: str, base: bytes | None, ours: bytes | None, theirs: bytes | None, mine: list | tuple = ()) -> tuple[bytes | None, str]:
    """範囲の 1 つのファイルを合わせる：チケットの md は theirs（持ち主の版）を丸ごと（行や節の和にしない：頭の欄や表の行が 2 回入る）。
    ただし葉が changes: に書いて変える md（mine）は葉の物：3 方向で、ぶつかれば "clash"。足すだけの台帳（catch_up.union）は行の和、ほかは merge_text"""
    if is_ticket_md(c, path):
        return merge_text(base, ours, theirs, fallback=False, path=path) if owns(mine, path) else (theirs, "")
    union = (c.cfg.get("catch_up") or {}).get("union") or []
    if ours is not None and theirs is not None and any(path_hits(path, g) for g in union):
        have = set(ours.splitlines())
        add = [ln for ln in theirs.splitlines() if ln not in have]
        return (ours + (b"" if ours.endswith(b"\n") or not ours else b"\n") + b"".join(ln + b"\n" for ln in add)) if add else ours, ""
    return merge_text(base, ours, theirs, path=path)


# ── どの枝から置くか：本線にまだ入っていない、自分の段とそれより前の段の切る段の枝 ──

def _git(root: pathlib.Path, *a: str) -> str:
    r = subprocess.run(["git", "-C", str(root), "-c", "core.quotepath=off", *a], capture_output=True, text=True, encoding="utf-8")
    return r.stdout.strip() if r.returncode == 0 else ""


def _ticket_ids(c, root: pathlib.Path, rev: str) -> set[str]:
    tk = c.cfg["tickets"]
    pre, suf = tk["file"].split("{id}", 1)
    names = _git(root, "ls-tree", "--name-only", f"{rev}:{tk['dir']}").split("\n")
    return {n[len(pre):len(n) - len(suf)] if suf else n[len(pre):] for n in names if n.startswith(pre) and n.endswith(suf) and n}


def _tid(c, path: str) -> str:
    tk = c.cfg["tickets"]
    pre, suf = tk["file"].split("{id}", 1)
    name = path.rpartition("/")[2]
    return name[len(pre):len(name) - len(suf)] if suf else name[len(pre):]


def _walk(c, start, read):
    """チケットから依存と親をたどって閉じた集まり：{番号: md}。read(番号) が md（無ければ None・たどらない）"""
    todo, out = list(start), {}
    while todo:
        d = todo.pop()
        if d in out:
            continue
        body = read(d)
        out[d] = body
        if body is not None:
            todo += _links(c, body.decode("utf-8", "replace"), d)
    return out


def sources(c, root: pathlib.Path, own: str | None, st: dict | None = None) -> list[str]:
    """置く元の枝：自分の段の切る段の枝と、自分の段のチケットが依存と親でたどる先（本線に無い物）を持つ、それより前の段の切る段の枝。
    前の段でも、たどる先に無い枝の設計は置かない：本線にまだ入っていない前の段の決めは、それを使う葉の md と一緒に前の段が本線に
    入るまで持ち込まない（2026-11-27 段9 の段の全部の CI：たどらない段1 の §190 が入り、決定のトレースが「導出物の無い決め」で赤）。
    後の段の物は置かない（2026-11-26 段 PM-shard に段10〜13 の切り方が入り G40・G54 が赤）。数の無い段（PM の段）は自分の枝だけ。
    たどる先の持ち主の枝＝状態の cut か精査の記録の枝、無ければその md を持つ最初の枝。段の順に、自分の段を最後に"""
    from stageq import _order  # noqa: PLC0415
    if not own:
        return []
    st = st if st is not None else c.load()
    mine = _order(own)
    ranked = lambda o: any(isinstance(t, int) for t in o)   # noqa: E731
    if not ranked(mine):
        return [own]
    cands = [b for b in _git(root, "for-each-ref", "--format=%(refname:short)", "refs/heads/c/").split()
             if b != own and ranked(_order(b)) and _order(b) <= mine]
    main = _ticket_ids(c, root, "HEAD")
    refs = [own, *cands]
    found: dict[str, str] = {}

    def read(t: str) -> bytes | None:
        if t in main:
            return None
        rel = c.ticket_path(t, pathlib.Path(".")).as_posix()
        for r in refs:
            body = show(root, r, rel)
            if body is not None:
                found[t] = r
                return body
        return None
    _walk(c, _ticket_ids(c, root, own) - main, read)
    need = {((st.get("tickets") or {}).get(t) or {}).get("cut") or ((st.get("cut_reviews") or {}).get(t) or {}).get("ref") or r
            for t, r in found.items()}
    return sorted((b for b in cands if b in need), key=_order) + [own]


def landed(wt: pathlib.Path, st: dict, tid: str) -> bool:
    """その葉の作った版がもう wt の先頭に入っている（段の枝に入れた葉・本線に入った葉）。入った葉のチケットの md は作る段で直した版が正：
    切る段の版で上書きしない（2026-11-27 段9 の段の CI：作る段のレビューで直した頭の欄・行の表・関門の宣言が古い版に戻った）"""
    y = (st.get("tickets") or {}).get(tid) or {}
    return any(s and subprocess.run(["git", "-C", str(wt), "merge-base", "--is-ancestor", s, "HEAD"], capture_output=True).returncode == 0
               for s in (y.get("merged_sha"), (y.get("staged") or {}).get("leaf")))


def _owner(c, root: pathlib.Path, path: str, changers: list[str], st: dict) -> str:
    """チケットの md を 2 つ以上の枝が変えていたら、持ち主の版だけを使う：始めた段（状態の cut）・切る段の精査の記録の枝・
    どちらも無ければ、その md をいちばん新しく変えた枝"""
    tid = _tid(c, path)
    for ref in (((st.get("tickets") or {}).get(tid) or {}).get("cut"), ((st.get("cut_reviews") or {}).get(tid) or {}).get("ref")):
        if ref in changers:
            return ref
    return max(changers, key=lambda b: int(_git(root, "log", "-1", "--format=%ct", b, "--", path) or 0))


def place(c, wt: pathlib.Path, cut: str | None, skip: tuple | list = ()) -> tuple[list[str], list[str]]:
    """作業場所 wt（コミット済みの先頭）に、置く元の枝（sources）の範囲を全部合わせて置く（書くだけ・コミットは呼んだ側）。
    枝ごとに、その枝が分かれ目から変えた物だけを、分かれ目を元に merge_text で重ねる。決定ログ・答えの記録・ER図などはそれらの枝の和、
    チケットの md は自分の段の枝に在る物を持ち主の版で（持ち主＝始めた段・精査の記録の枝・無ければいちばん新しく変えた枝）。
    skip は置かない物（葉の自分のチケット：持ち込みが置く）。(書いた物, 節ごと・両方の行で合わせた物) を返す"""
    if not globs(c):
        return [], []
    st = c.load()
    srcs = sources(c, wt, cut, st)
    forks = {b: _git(wt, "merge-base", "HEAD", b) or None for b in srcs}
    touched: dict[str, list[str]] = {}
    for b in srcs:
        names = _git(wt, "diff", "--name-only", "--no-renames", forks[b] or EMPTY, b).split("\n") if forks[b] else \
            paths_at(c, wt, b)
        for p in names:
            if p and is_shared(c, p) and p not in skip:
                touched.setdefault(p, []).append(b)
    tdir = c.cfg["tickets"]["dir"].rstrip("/") + "/"
    out, mixed = {}, []
    for p, changers in sorted(touched.items()):
        if p.startswith(tdir):   # チケットの md は自分の段の枝に在る物だけ（ほかの段の葉の md を本線へ運ばない。依存の md は need_md）。版は持ち主の物。
            if cut not in changers or landed(wt, st, _tid(c, p)):   # 作った版がもう入った葉の md は置かない（作る段で直した版が正）
                continue
            changers = [_owner(c, wt, p, changers, st)] if len(changers) > 1 else changers
        ours = cur = show(wt, "HEAD", p)
        for b in changers:
            cur, how = merge_path(c, p, show(wt, forks[b], p), cur, show(wt, b, p))
            if how in ("union", "sections") and p not in mixed:
                mixed.append(p)
        if cur != ours:
            out[p] = cur
    fill_answers(c, wt, out)
    for p, cur in out.items():
        dst = wt / p
        if cur is None:
            dst.unlink(missing_ok=True)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(cur)
    return list(out), mixed


def fill_answers(c, wt: pathlib.Path, out: dict) -> None:
    """置く決定（チケットの md と答えの記録でない範囲の物）が新しく引く答えの印（cut.answers.ref）が、答えの記録（file）に無ければ
    控え（backup：版の外の、答えを受けた時に書く記録）からその行を足す。控えにも無い印があれば置かずに止めて一覧を出す
    （2026-11-27 段9 の段の全部の CI：置いた決定の答えが記録に無く、答えとの結びつきが赤）。out を書き換える"""
    a = (c.cfg.get("cut") or {}).get("answers")
    if not isinstance(a, dict):
        return
    rx, key, rec = re.compile(a["ref"]), a.get("key") or "id", a["file"]
    ids = lambda b: set(rx.findall((b or b"").decode("utf-8", "replace")))   # noqa: E731
    want = set()
    for p, body in out.items():
        if p != rec and not is_ticket_md(c, p):
            want |= ids(body) - ids(show(wt, "HEAD", p))
    if not want:
        return
    import json  # noqa: PLC0415
    cur = out.get(rec, show(wt, "HEAD", rec)) or b""

    def keyed(b: bytes) -> dict:
        got = {}
        for ln in b.splitlines():
            try:
                got.setdefault(str(json.loads(ln).get(key)), ln)
            except (ValueError, AttributeError):
                continue
        return got
    missing = sorted(want - set(keyed(cur)))
    if not missing:
        return
    bp = c.root / a["backup"] if a.get("backup") else None
    spare = keyed(bp.read_bytes()) if bp and bp.is_file() else {}
    lack = [i for i in missing if i not in spare]
    if lack:
        from common import FlowError  # noqa: PLC0415
        raise FlowError(f"置く決定が引く答え {len(lack)} 件が、答えの記録 {rec} にも控え {a.get('backup') or '（設定 cut.answers.backup が無い）'} にも無い："
                        f"{', '.join(lack[:20])}。答えを記録に足してから置き直す（答えの無い決定を段の枝に置かない）")
    out[rec] = cur + (b"" if cur.endswith(b"\n") or not cur else b"\n") + b"".join(spare[i] + b"\n" for i in missing)


EMPTY = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"   # git の空の木


def _links(c, md: str, tid: str) -> list[str]:
    """チケットからたどる先：依存と親（置く集まり＝この 2 つでたどって閉じた集まり）"""
    from common import DEFAULTS, header_scalar, parse_ticket  # noqa: PLC0415
    key = {**DEFAULTS["tickets"]["fields"], **c.cfg["tickets"].get("fields", {})}["parent"]
    return [*parse_ticket(md, tid, c.cfg)["depends_on"], *filter(None, [header_scalar(md, key)])]


def need_md(c, wt: pathlib.Path, me: str, cut: str | None) -> None:
    """作業場所に無いチケットの文を、自分と机に在る全部のチケットから依存と親をたどって閉じるまで全部置く（切る段の枝から）。
    作る人と持ち込みの作り手（一覧の作り手は親の無い孫を赤にする）は依存・その先の依存・それらの親を読むので、まだ始まっていない
    依存があっても待たずに始められる（段の枝で統合するときは同じ中身なのでぶつからない）。自分の文は持ち込みが置く。
    依存がどの段でもたどる（後の段の葉の md でも、作り手が読むので消すと K6 で止まる。チケットの md だけで、決定ログ・ER図は運ばない）"""
    refs = [r for r in [cut, *_git(c.root, "for-each-ref", "--format=%(refname:short)", "refs/heads/c/").split()] if r]
    tk = c.cfg["tickets"]
    pre, suf = tk["file"].split("{id}", 1)
    here = [n.name[len(pre):len(n.name) - len(suf)] for n in (wt / tk["dir"]).glob(tk["file"].replace("{id}", "*")) if n.is_file()]

    def read(d: str) -> bytes | None:   # 机に置いたチケット（同じ段のほかの葉）からもたどる：作り手は全部のチケットを見る（K2・K6）
        p = c.ticket_path(d, wt)
        if p.is_file():
            return p.read_bytes()
        body = next(filter(None, (show(wt, r, p.relative_to(wt).as_posix()) for r in refs)), None)
        if body is not None and d != me:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(body)
        return body
    _walk(c, [me, *here], read)
