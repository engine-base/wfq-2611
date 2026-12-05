# 取り込みの段の葉を、来た順に 1 本ずつ merge.py <ID> で入れる（CI を流し直さない道・PM・2026-11-23）。
# 入らなかった葉は訳を出す（重なり・依存・CI の記録が無い 等）。答えの記録は merge.py の早送りが和で扱う。
import json,subprocess,os,sys
sys.path.insert(0,os.path.expanduser('~/.claude/skills/ticket-flow/scripts'))
from common import Ctx
import mergeq
F=os.path.expanduser('~/.claude/skills/ticket-flow/scripts/merge.py')
c=Ctx('.')
done=set()
for rnd in range(6):
    st=c.load(); ids=[i for i in mergeq.ordered(c,st) if i not in done]
    prog=False; why={}
    for t in ids:
        r=subprocess.run(['python3',F,t],capture_output=True,text=True)
        if r.returncode==0:
            print('入れた',t,(r.stdout.strip().splitlines() or [''])[0][:120],flush=True); done.add(t); prog=True
        else: why[t]=(r.stderr or r.stdout).strip().replace('\n',' ')[:220]
    if not prog: break
print('--- 入らなかった',len(why))
for t,w in why.items(): print(t,w)
