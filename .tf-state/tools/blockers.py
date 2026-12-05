#!/usr/bin/env python3
"""止まっている物を全部出す（2026-11-27 22:55・PM）。担当が要る物を種類ごとに 1 行ずつ。
  python3 .ticket-flow/tools/blockers.py
種類：直し（ぶつかり・段の側の作業場所）／段と本線の直し／段の CI の赤・待ち／段の読む物（stage-read）／作り中（書く・精査・作る・レビュー）
担当の割り当ては PM が持つ .ticket-flow/out/assign.json（{"<鍵>": "<担当>"}）と照らし、担当の無い物に ★ を付ける"""
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
st = json.loads((ROOT / ".ticket-flow/state.json").read_text())
tk = st["tickets"]
assign_p = ROOT / ".ticket-flow/out/assign.json"
assign = json.loads(assign_p.read_text()) if assign_p.is_file() else {}
rows = []


def add(kind, key, text):
    rows.append((kind, key, text, assign.get(key, "")))


for t, y in sorted(tk.items()):
    fx = y.get("fixing") or {}
    if y.get("stage") == "merge" and not y.get("staged") and fx and not fx.get("done"):
        add("直し", f"fix:{t}", f"{t} {fx.get('cut','')} {','.join(fx.get('files', [])[:3])}")
    if y.get("stage") in ("write", "review", "build", "verify") and t not in ("K-1101", "K-1002"):
        add("作り中", f"{y['stage']}:{t}", f"{t} {y.get('cut') or ''} {y['stage']}")
for cut, r in (st.get("stage_fix") or {}).items():
    if not r.get("done"):
        add("段と本線の直し", f"stagefix:{cut}", f"{cut} {','.join(r.get('files', [])[:3])}")
for cut, w in (st.get("stage_wait") or {}).items():
    why = w.get("why", "")
    if "葉の行も赤でない" in why or "failure" in why or "作れない" in why:
        add("段の CI の赤", f"ci:{cut}", f"{cut} {why[:90]}")
for cut, r in (st.get("stage_reads") or {}).items():
    n = len(r.get("items", [])) - r.get("read", 0)
    if n > 0:
        add("段の読む物", f"read:{cut}", f"{cut} 読む物 {n} 件")
last = ROOT / ".ticket-flow/out/queue-full-last.txt"
if last.is_file():
    for ln in last.read_text().splitlines():
        m = re.match(r"止めた — (K-\d+) を段の枝に入れていない：(.*)", ln)
        if m and "ぶつかりを直している" not in m.group(2):
            add("取り込みの止まり", f"stop:{m.group(1)}", f"{m.group(1)} {m.group(2)[:90]}")
free = [r for r in rows if not r[3]]
for kind in dict.fromkeys(r[0] for r in rows):
    sub = [r for r in rows if r[0] == kind]
    print(f"== {kind} {len(sub)}（担当なし {sum(1 for r in sub if not r[3])}）")
    for _k, key, text, who in sub:
        print(f"  {'★' if not who else ' '} {text}  {('← ' + who) if who else ''}")
print(f"担当なし 合計 {len(free)}")
sys.exit(0)
