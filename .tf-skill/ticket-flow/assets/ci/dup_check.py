#!/usr/bin/env python3
"""写しの検出（CI の速い段で流す・init_ci.py が ci/dup_check.py に写す・決める人 answer=8d027f9f5b17）。

同じ数行（設定 min_lines・既定 6）が 2 つ以上のファイルにあれば赤にする。わざと分けている物は、理由つきの台帳（設定 ledger）に
書いた物だけ通す。理由の無い行・もう当たらない行（そのファイルの組の写しがもう無い）も赤。何も読まなかったら赤。
言語に依らない：読むファイルは設定 include／exclude の形（glob）で決める。行は前後の空白を落として比べ、字（英数字・かな・漢字）の
無い行（括弧だけ・空の行）は数えない。同じファイルの中の重なりは見ない（ファイルをまたぐ写しだけ）。道具を入れずに Python だけで動く。

  python3 ci/dup_check.py [--config ci/dup-check.json] [--root .] [--junit junit/dup-check.xml]

設定（JSON）：{"min_lines": 6, "include": ["src/**/*.ts"], "exclude": ["**/node_modules/**"], "ledger": "ci/dup-ledger.md"}
台帳（Markdown）：1 行 1 組「- <ファイル>, <ファイル>[, …] — <訳>」。組の全部のファイルが 1 行に入っている写しだけ通す。
終わり方：0 緑・1 写しか台帳の誤り・2 設定の誤り・何も読まなかった
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import subprocess
import sys
from xml.sax.saxutils import escape, quoteattr

DEFAULT_CONFIG = "ci/dup-check.json"
WORD = re.compile(r"\w")
LEDGER_LINE = re.compile(r"^\s*[-*]\s+(.+?)\s*$")


def glob_rx(g: str) -> re.Pattern:
    out, i = "", 0
    while i < len(g):
        if g.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif g.startswith("**", i):
            out, i = out + ".*", i + 2
        elif g[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif g[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(g[i]), i + 1
    return re.compile(f"^{out}$")


def config_problems(cfg) -> list[str]:
    if not isinstance(cfg, dict):
        return ["写しの検出の設定は JSON の {min_lines, include, exclude, ledger} にする"]
    probs = []
    if not isinstance(cfg.get("min_lines", 6), int) or cfg.get("min_lines", 6) < 2:
        probs.append("min_lines は 2 以上の数にする（既定 6）")
    if not cfg.get("include") or not isinstance(cfg["include"], list):
        probs.append("include（読むファイルの形 glob の並び。例 [\"src/**/*.ts\"]）が無い")
    if not isinstance(cfg.get("exclude", []), list):
        probs.append("exclude は glob の並びにする")
    if not cfg.get("ledger"):
        probs.append("ledger（わざと分けている写しの台帳の置き場。例 ci/dup-ledger.md）が無い")
    return probs


def files_of(root: pathlib.Path, cfg: dict) -> list[str]:
    r = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True)
    if r.returncode == 0:
        names = [n for n in r.stdout.decode("utf-8", "replace").split("\0") if n]
    else:
        names = [str(p.relative_to(root)).replace(os.sep, "/") for p in root.rglob("*") if p.is_file()]
    inc = [glob_rx(g) for g in cfg["include"]]
    exc = [glob_rx(g) for g in cfg.get("exclude") or []]
    return sorted(n for n in names if any(x.match(n) for x in inc) and not any(x.match(n) for x in exc) and (root / n).is_file())


def norm_lines(path: pathlib.Path) -> list[tuple[int, str]]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    return [(i, re.sub(r"\s+", " ", ln.strip())) for i, ln in enumerate(text.splitlines(), 1) if WORD.search(ln)]


def find_copies(root: pathlib.Path, files: list[str], n: int) -> list[dict]:
    """ファイルをまたいで同じ n 行の並びがある組：[{files: [..], spans: {file: [(from, to)…]}, lines: 数}]"""
    seen: dict[tuple, list[tuple[str, int, int]]] = {}
    for f in files:
        ls = norm_lines(root / f)
        for k in range(len(ls) - n + 1):
            seen.setdefault(tuple(x for _, x in ls[k:k + n]), []).append((f, ls[k][0], ls[k + n - 1][0]))
    groups: dict[frozenset, dict[str, list[list[int]]]] = {}
    for hits in seen.values():
        fs = frozenset(f for f, _, _ in hits)
        if len(fs) < 2:
            continue
        g = groups.setdefault(fs, {})
        for f, a, b in hits:
            g.setdefault(f, []).append([a, b])
    out = []
    for fs, spans in groups.items():
        merged = {}
        for f, rs in spans.items():
            rs.sort()
            m = [rs[0][:]]
            for a, b in rs[1:]:
                if a <= m[-1][1] + 1:
                    m[-1][1] = max(m[-1][1], b)
                else:
                    m.append([a, b])
            merged[f] = [tuple(x) for x in m]
        out.append({"files": sorted(fs), "spans": merged, "lines": max(b - a + 1 for rs in merged.values() for a, b in rs)})
    return sorted(out, key=lambda g: (-g["lines"], g["files"]))


def read_ledger(path: pathlib.Path) -> list[dict]:
    if not path.is_file():
        return []
    out = []
    for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        m = LEDGER_LINE.match(line)
        if not m:
            continue
        body, _, why = _split(m.group(1))
        out.append({"line": no, "files": sorted({f.strip().strip("`") for f in body.split(",") if f.strip()}), "why": why.strip(), "text": line.strip()})
    return out


def _split(s: str) -> tuple[str, str, str]:
    m = re.search(r"\s+(?:—|--)\s+", s)
    return (s[:m.start()], "—", s[m.end():]) if m else (s, "", "")


def judge(groups: list[dict], ledger: list[dict]) -> tuple[list[str], list[str], int]:
    """(赤の訳, 台帳で通した組, 台帳で通した数)"""
    reds, passed, used = [], [], set()
    for e in ledger:
        if not e["why"]:
            reds.append(f"台帳 {e['line']} 行目に訳が無い（「- <ファイル>, <ファイル> — <訳>」）：{e['text']}")
    for g in groups:
        hit = [e for e in ledger if e["why"] and set(g["files"]) <= set(e["files"])]
        where = "・".join(f"{f}:{','.join(f'{a}-{b}' for a, b in g['spans'][f])}" for f in g["files"])
        if hit:
            used |= {e["line"] for e in hit}
            passed.append(where)
        else:
            reds.append(f"写し（{g['lines']} 行）：{where}。共通の部品にまとめる（わざと分けるなら台帳に「- {', '.join(g['files'])} — <訳>」）")
    for e in ledger:
        if e["why"] and e["line"] not in used:
            reds.append(f"台帳 {e['line']} 行目はもう当たらない（その組の写しが無い）：{e['text']}。台帳から消す")
    return reds, passed, len(used)


def write_junit(path: pathlib.Path, reds: list[str], read: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fail = f"<failure message={quoteattr(reds[0][:200])}>{escape(chr(10).join(reds))}</failure>" if reds else ""
    path.write_text(f'<testsuites><testsuite name="dup-check" tests="1" failures="{1 if reds else 0}">'
                    f'<testcase classname="ci.dup_check" name="写しの検出（{read} ファイル）">{fail}</testcase></testsuite></testsuites>\n',
                    encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="dup_check.py")
    ap.add_argument("--config", default=DEFAULT_CONFIG)
    ap.add_argument("--root", default=".")
    ap.add_argument("--junit", default="")
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root).resolve()
    cp = root / a.config
    try:
        cfg = json.loads(cp.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"赤 — 写しの検出の設定 {a.config} が読めない：{e}")
        return 2
    probs = config_problems(cfg)
    if probs:
        print("赤 — 写しの検出の設定の誤り：" + " ／ ".join(probs))
        return 2
    files = files_of(root, cfg)
    if not files:
        reds = [f"何も読まなかった（include {cfg['include']} に当たるファイルが 0）。設定の形を直す"]
        print("赤 — " + reds[0])
        if a.junit:
            write_junit(root / a.junit, reds, 0)
        return 2
    groups = find_copies(root, files, int(cfg.get("min_lines", 6)))
    reds, passed, _ = judge(groups, read_ledger(root / cfg["ledger"]))
    if a.junit:
        write_junit(root / a.junit, reds, len(files))
    for p in passed:
        print(f"台帳で通した写し：{p}")
    if reds:
        print(f"赤 — 写しの検出（{len(files)} ファイル・{cfg.get('min_lines', 6)} 行から）：")
        for r in reds:
            print(f"  {r}")
        return 1
    print(f"緑 — 写しの検出：{len(files)} ファイルを読んで、ファイルをまたぐ {cfg.get('min_lines', 6)} 行以上の写しは無い"
          + (f"（台帳で通した {len(passed)} 組）" if passed else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
