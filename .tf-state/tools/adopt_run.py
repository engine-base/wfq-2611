"""PM の道具：止まった取り込みの列が出した CI の回を、終わるのを待って記録にする（流し直さない）
使い方: python3 adopt_run.py <ID> <run_id> <ref q/ID>"""
import sys, json, time, subprocess, pathlib, tempfile, shutil
sys.path.insert(0, str(pathlib.Path.home() / ".claude/skills/ticket-flow/scripts"))
import ci as ci_mod
from common import Ctx
tid, rid, ref = sys.argv[1:4]
c = Ctx(".")
while True:
    v = json.loads(subprocess.run(["gh", "run", "view", rid, "--json", "status,conclusion,url,headSha"], capture_output=True, text=True).stdout)
    if v["status"] == "completed": break
    time.sleep(30)
x = c.load()["tickets"][tid]; wt = pathlib.Path(x["worktree"]); t = c.ticket(tid, wt)
now_rows, deferred = ci_mod.split_rows(c, t["rows"], wt, t.get("tests") or [])
d = pathlib.Path(tempfile.mkdtemp())
subprocess.run(["gh", "run", "download", rid, "-n", c.cfg["ci"]["artifact"], "-D", str(d)], capture_output=True)
try:
    rows, probs = ci_mod.judge(d, now_rows)
except Exception as e:
    rows, probs = {}, [str(e)]
shutil.rmtree(d, ignore_errors=True)
ok = v["conclusion"] == "success" and not probs
sha = v["headSha"]; tree = ci_mod.tree_of(c.root, sha)
base = subprocess.run(["git", "rev-parse", f"{sha}^1"], capture_output=True, text=True).stdout.strip()
rec = {"tree": tree, "sha": sha, "ticket": tid, "scope": "ticket", "ok": ok, "url": v["url"], "rows": rows,
       "reason": " ／ ".join(([] if v["conclusion"] == "success" else [f"CI が {v['conclusion']}"]) + probs),
       "at": ci_mod.now() if hasattr(ci_mod, "now") else "", "web": False, "base": base, "ref": ref, "deferred": deferred}
ci_mod.record_path(c, tree).write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
print(tid, "記録した", "緑" if ok else "赤：" + rec["reason"])
