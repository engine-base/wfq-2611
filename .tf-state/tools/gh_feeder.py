#!/usr/bin/env python3
"""CI の台を空けないように、実装済みの葉のチケットの CI を出し続ける（2026-11-22・PM・今回だけの道具）。
見に行かない形：出した CI（pm_ci.sh）が終わったら、その場ですぐ次を出す（concurrent.futures の FIRST_COMPLETED）。
出せる葉が無いときだけ、CI が 1 本終わるか 60 秒のどちらか早い方で詰め直す（取り込みで次が出せるようになるため）。
出す直前に bulk_sync.py で重ねた元（か本線）の今の先頭を取り込む。外す葉は out/gh-feeder.skip。同時の数は環境変数 N（既定 24）"""
import concurrent.futures as cf, json, os, pathlib, re, subprocess, time
ROOT = pathlib.Path(__file__).resolve().parents[2]; os.chdir(ROOT)
ENV = dict(os.environ, PATH=f"{pathlib.Path.home()}/.nvm/versions/node/v22.23.2/bin:/opt/homebrew/bin:" + os.environ.get("PATH", ""))
N = int(os.environ.get("N", "24")); OUT = ROOT / ".ticket-flow/out"; FLOW = str(pathlib.Path.home() / ".claude/skills/ticket-flow/scripts/flow.py")
def log(s): print(f"{time.strftime('%H:%M')} {s}", flush=True)
def sh(*a): return subprocess.run(list(a), capture_output=True, text=True, env=ENV)
def candidates():
    lane = sh("python3", FLOW, "lane").stdout.splitlines()[1:]
    ids = [m.group(0) for l in lane if (m := re.search(r"K-\d+", l))]
    skip = set((OUT / "gh-feeder.skip").read_text().split()) if (OUT / "gh-feeder.skip").exists() else set()
    st = json.load(open(".ticket-flow/state.json"))["tickets"]
    for i in dict.fromkeys(ids):
        x = st.get(i) or {}
        if i in skip or not (ROOT / ".worktrees" / i).is_dir(): continue
        if x.get("stage") == "build" or (x.get("stage") == "verify" and (OUT / i / "needs-ci").exists()): yield i
def run(i):
    r = sh("python3", ".ticket-flow/tools/bulk_sync.py", i).stdout.strip().splitlines()
    last = r[-1] if r else ""
    if re.search("ぶつかり|赤|止めた|できない", last): return i, f"取り込みで止まった：{last}"
    head = sh("git", "-C", f".worktrees/{i}", "rev-parse", "HEAD").stdout.strip()
    (OUT / i / "fed-head").write_text(head)
    q = [str(p) for p in (OUT / i / "Q.md", OUT / i / "Q2.md") if p.exists()][-1:]
    p = subprocess.run([".ticket-flow/tools/pm_ci.sh", i, *q], capture_output=True, text=True, env=ENV)
    (OUT / i / "pm-ci-run.txt").write_text(p.stdout + p.stderr)
    res = (p.stdout.strip().splitlines() or [""])[-1]
    logs = sorted((OUT / i).glob("ci-pm-*.log"), key=lambda f: f.stat().st_mtime)
    txt = logs[-1].read_text(errors="replace") if logs else ""
    if re.search(r"本線に入ってから流す|cannot lock ref|remote rejected|60 分で終わらなかった", txt): (OUT / i / "fed-head").unlink(missing_ok=True)   # 次の周で出し直す
    return i, res
running = {}
with cf.ThreadPoolExecutor(max_workers=N) as ex:
    while True:
        busy = set(running.values())
        for i in candidates():
            if len(running) >= N: break
            if i in busy: continue
            head = sh("git", "-C", f".worktrees/{i}", "rev-parse", "HEAD").stdout.strip()
            fed = OUT / i / "fed-head"
            if fed.exists() and fed.read_text().strip() == head: continue
            log(f"出す {i} {head[:9]}"); running[ex.submit(run, i)] = i; busy.add(i)
        done, _ = cf.wait(list(running), timeout=60, return_when=cf.FIRST_COMPLETED)
        for f in done:
            i = running.pop(f)
            try: log(f"{i}：{f.result()[1]}")
            except Exception as e: log(f"{i}：道具の誤り {e}")
