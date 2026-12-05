#!/usr/bin/env python3
"""実装済みの葉の枝を、まとめて新しい CI の設定（GitHub の台）に合わせる（2026-11-22・PM）。
根（重ねた元が本線に入っている／無い）は本線を、重ねた葉は元の枝を取り込む。依存の順（根から）に流す。
ぶつかりが生成物（ticket-flow.yaml の changes_ignore・catch_up の作り手の出す物）だけなら作り手で作り直してコミット。
ほかのファイルがぶつかったら取り込みをやめ（merge --abort）、一覧に出す（担当に回す）。
  python3 .ticket-flow/tools/bulk_sync.py K-388 K-402 ...   （渡した番号だけ・順は台本が根から並べ直す）"""
import fnmatch, json, subprocess, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
MAIN = "claude/modest-lamport-77ue02"
ENV = {"PATH": f"{pathlib.Path.home()}/.nvm/versions/node/v22.23.2/bin:/opt/homebrew/bin:/usr/bin:/bin", "HOME": str(pathlib.Path.home())}
st = json.load(open(ROOT / ".ticket-flow/state.json"))["tickets"]
import yaml
cfg = yaml.safe_load(open(ROOT / "ticket-flow.yaml"))
GEN = list(cfg.get("changes_ignore") or []) + ["11_tickets/README.md", "packages/db/src/migrations.generated.ts", "*.generated.*", "apps/*/test/generated/*"]
def sh(wt, *a, check=False):
    r = subprocess.run(list(a), cwd=wt, capture_output=True, text=True, env=ENV)
    if check and r.returncode: raise RuntimeError(r.stderr[-800:] + r.stdout[-800:])
    return r
def gen(p): return any(fnmatch.fnmatch(p, g) for g in GEN)
ids = " ".join(sys.argv[1:]).split()
order, seen = [], set()
def visit(i):
    if i in seen or i not in ids: return
    seen.add(i); so = st[i].get("stack_on")
    if so: visit(so)
    order.append(i)
for i in ids: visit(i)
res = {}
for i in order:
    wt = st[i].get("worktree") or str(ROOT / ".worktrees" / i)
    so = st[i].get("stack_on")
    src = MAIN if not so or st.get(so, {}).get("stage") == "done" else st[so]["branch"]
    if sh(wt, "git", "status", "--porcelain", "--untracked-files=no").stdout.strip():
        res[i] = "止めた：作業場所にコミットしていない変更がある"; continue
    if sh(wt, "git", "merge-base", "--is-ancestor", src, "HEAD").returncode == 0:
        res[i] = f"取り込み済み（{src}）"; continue
    r = sh(wt, "git", "merge", "--no-edit", "-m", f"{i} merge: {'本線' if src == MAIN else '重ねた元 ' + so} を取り込む（CI を GitHub の台で流すため）\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>", src)
    if r.returncode:
        conf = [l for l in sh(wt, "git", "diff", "--name-only", "--diff-filter=U").stdout.split() if l]
        hard = [c for c in conf if not gen(c)]
        if hard:
            sh(wt, "git", "merge", "--abort"); res[i] = "ぶつかり（担当へ）：" + ", ".join(hard); continue
        for c in conf:
            data = sh(wt, "git", "show", f"MERGE_HEAD:{c}").stdout
            (pathlib.Path(wt) / c).write_text(data)
        for cmd in (["python3", "scripts/ci/build_registries.py"], ["python3", "scripts/tickets/regen_all.py"]):
            x = sh(wt, *cmd)
            if x.returncode: res[i] = f"作り手が赤：{' '.join(cmd)}"; break
        else:
            sh(wt, "git", "add", "-u"); c2 = sh(wt, "git", "commit", "--no-edit")
            res[i] = "生成物だけぶつかり → 作り直してコミット" if c2.returncode == 0 else "コミットできない：" + c2.stderr[-300:]
        if i not in res: pass
        continue
    # ぶつからなくても生成物が古いことがあるので作り直し、差があればコミット
    for cmd in (["python3", "scripts/ci/build_registries.py"], ["python3", "scripts/tickets/regen_all.py"]):
        sh(wt, *cmd)
    if sh(wt, "git", "status", "--porcelain", "--untracked-files=no").stdout.strip():
        sh(wt, "git", "add", "-u"); sh(wt, "git", "commit", "-m", f"{i} merge: 取り込んだ後の生成物を作り直す\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
    res[i] = f"取り込んだ（{src}）"
for i in order: print(f"{i}\t{res.get(i)}")
