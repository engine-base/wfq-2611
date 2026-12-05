# 切った葉を列に足して、始められる物から始める（PM・2026-11-23）。使い方：python3 start_stage.py c/段6 K-731 K-732 …
import subprocess,os,sys
F=os.path.expanduser('~/.claude/skills/ticket-flow/scripts/flow.py')
cut=sys.argv[1]; todo=sys.argv[2:]; last={}
def run(*a): return subprocess.run(['python3',F,*a],capture_output=True,text=True)
for t in todo: run('queue','add',t)
for p in range(8):
    prog=False
    for t in list(todo):
        r=run('start',t,'--cut',cut)
        if r.returncode==0:
            wt=r.stdout.strip().splitlines()[-1].split('：',1)[-1].strip()
            print('OK',t,wt,' '.join(l for l in r.stdout.splitlines() if '重ね' in l),flush=True); todo.remove(t); prog=True
        else: last[t]=(r.stderr or r.stdout).strip()[:300]
    if not prog: break
print('--- 始まらなかった',len(todo),flush=True)
for t in todo: print(t,last[t],flush=True)
