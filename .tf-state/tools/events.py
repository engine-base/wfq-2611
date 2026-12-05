#!/usr/bin/env python3
"""取り込みの出来事を 1 行ずつ知らせる（2026-11-27 23:30・PM）。PM が見に行かず、起きたら届く形にする。
  python3 .ticket-flow/tools/events.py      # 止めるまで流れ続ける（Monitor で見る）
知らせる物：
  呼び出し   … .ticket-flow/pm-call.jsonl に足された行（ぶつかり fix・段の CI の赤・止まり）
  段の CI    … .ticket-flow/ci/full-*.json が新しく出た（段・緑か赤・回）
  本線       … 本線の先頭が進んだ（段が本線に入った）
  担当なし   … blockers.py の ★（担当の居ない止まり）が新しく出た
"""
import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
MAIN = "claude/modest-lamport-77ue02"


def out(msg: str) -> None:
    print(msg, flush=True)


def head() -> str:
    return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", MAIN], capture_output=True, text=True).stdout.strip()


def calls() -> list[str]:
    p = ROOT / ".ticket-flow/pm-call.jsonl"
    return p.read_text(encoding="utf-8").splitlines() if p.is_file() else []


def fulls() -> set[str]:
    return {p.name for p in (ROOT / ".ticket-flow/ci").glob("full-*.json")}


def free() -> set[str]:
    r = subprocess.run([sys.executable, str(ROOT / ".ticket-flow/tools/blockers.py")], capture_output=True, text=True)
    return {ln.strip() for ln in r.stdout.splitlines() if "★" in ln}


seen_calls, seen_full, seen_head, seen_free = len(calls()), fulls(), head(), free()
while True:
    time.sleep(20)
    try:
        cs = calls()
        for ln in cs[seen_calls:]:
            try:
                d = json.loads(ln)
                out(f"呼び出し {d.get('key','')}：{d.get('text','')[:140]}")
            except ValueError:
                pass
        seen_calls = len(cs)
        fs = fulls()
        for name in sorted(fs - seen_full):
            try:
                d = json.loads((ROOT / ".ticket-flow/ci" / name).read_text())
                out(f"段の CI {d.get('stage','')} {'緑' if d.get('ok') else '赤'} {d.get('url') or d.get('run') or name}")
            except (ValueError, OSError):
                out(f"段の CI {name}")
        seen_full = fs
        h = head()
        if h and h != seen_head:
            msg = subprocess.run(["git", "-C", str(ROOT), "log", "--format=%h %s", f"{seen_head}..{h}"], capture_output=True, text=True).stdout
            out(f"本線が進んだ {seen_head}→{h}：{' / '.join(x[:80] for x in msg.splitlines()[:3])}")
            seen_head = h
        fr = free()
        for x in sorted(fr - seen_free):
            out(f"担当なし {x}")
        seen_free = fr
    except Exception as e:  # noqa: BLE001  1 回の失敗で見張りを止めない
        out(f"見張りの失敗 {e!r}"[:200])
