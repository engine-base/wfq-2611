#!/usr/bin/env python3
"""ci.py feed の「終わった」を受けて、統合の側の次を機械でする（2026-11-22・PM・プロジェクトの道具）。見に行かない：feed の記録を tail -F で読み、行が来たときだけ動く。
- 緑：画面の無い葉（screens: []）は、作り手の報告に画面の確かめ「該当なし」を足して advance verify。Q の報告が今の版の後にあれば advance merge
- 画面のある葉の緑・赤・止めた：.ticket-flow/out/needs-pm.txt に 1 行足す（PM が担当に回す）"""
import os, pathlib, re, subprocess, time
ROOT = pathlib.Path(__file__).resolve().parents[2]; os.chdir(ROOT)
ENV = dict(os.environ, PATH=f"{pathlib.Path.home()}/.nvm/versions/node/v22.23.2/bin:/opt/homebrew/bin:" + os.environ.get("PATH", ""))
FLOW = str(pathlib.Path.home() / ".claude/skills/ticket-flow/scripts/flow.py"); OUT = ROOT / ".ticket-flow/out"
def note(s):
    with open(OUT / "needs-pm.txt", "a") as f: f.write(f"{time.strftime('%m-%d %H:%M')} {s}\n")
    print(s, flush=True)
def flow(*a): return subprocess.run(["python3", FLOW, *a], capture_output=True, text=True, env=ENV)
def handle(tid, ok, tail):
    if not ok: note(f"{tid} 赤か止めた：{tail}"); return
    md = ROOT / ".worktrees" / tid / "11_tickets" / f"{tid}.md"
    selfmd = OUT / tid / "self.md"
    noscreen = md.exists() and re.search(r"^screens:\s*\[\s*\]", md.read_text(errors="replace"), re.M)
    if noscreen and selfmd.exists() and "- 見た目" not in selfmd.read_text(errors="replace"):
        with open(selfmd, "a") as f:
            f.write("- 見た目: 該当なし（画面なし・screens: []。統合の側が CI 緑の版で確かめた）\n- 押す: 該当なし（画面なし・操作する物が無い）\n")
    if not noscreen: note(f"{tid} 緑・画面の確かめが要る"); return
    r = flow("advance", tid, "verify", "--self", str(selfmd))
    if "→ verify" not in r.stdout + r.stderr and "verify" not in (r.stdout.splitlines() or [""])[-1]:
        note(f"{tid} 緑だが verify に進めない：{(r.stdout + r.stderr).strip().splitlines()[-1][:200]}"); return
    q = [p for p in (OUT / tid / "Q2.md", OUT / tid / "Q.md") if p.exists() and p.stat().st_mtime > selfmd.stat().st_mtime]
    if q:
        m = flow("advance", tid, "merge", "--report", str(q[0]))
        note(f"{tid} 緑 → merge：{(m.stdout + m.stderr).strip().splitlines()[-1][:150]}")
    else:
        note(f"{tid} 緑 → verify：レビュー Q を呼ぶ")
p = subprocess.Popen(["tail", "-n", "0", "-F", str(OUT / "feed.txt")], stdout=subprocess.PIPE, text=True)
for line in p.stdout:
    m = re.match(r"終わった：(K-\d+)（(緑|赤か止めた)）(.*)", line.strip())
    if m:
        try: handle(m.group(1), m.group(2) == "緑", m.group(3)[:200])
        except Exception as e: note(f"{m.group(1)} 道具の誤り {e}")
