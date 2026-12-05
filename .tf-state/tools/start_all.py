import subprocess,os,time
F=os.path.expanduser('~/.claude/skills/ticket-flow/scripts/flow.py')
st={'c/段4':[357,358,367,370,371,373,374,375,427],'c/段7':[382,386,389,391,392,393,394,395,396,397,398,399],
    'c/段9':[400,402,403,404,405,406,407,408,409,410,411,412,413,414,415,416,417,418,420,421,422,423]}
R={c:f'.ticket-flow/side-notes/段{c[-1]}-精査/ドリフト/R.md' for c in st}
todo=[(f'K-{n}',c) for c,ns in st.items() for n in ns]
rerec=set(); last={}
def run(*a): return subprocess.run(['python3',F,*a],capture_output=True,text=True)
for p in range(8):
    prog=False
    for tid,c in list(todo):
        r=run('start',tid,'--cut',c)
        if r.returncode!=0 and '当たる決めごとが変わった' in r.stderr and tid not in rerec:
            rerec.add(tid); t0=time.time()
            q=run('cut-review',tid,'--cut',c,'--report',R[c])
            print('再記録',tid,'ok' if q.returncode==0 else 'NG '+q.stderr.strip()[:300],f'{time.time()-t0:.0f}s',flush=True)
            r=run('start',tid,'--cut',c)
        if r.returncode==0:
            wt=r.stdout.strip().splitlines()[-1].split('：',1)[-1].strip()
            print('OK',tid,wt,' '.join(l for l in r.stdout.splitlines() if '重ね' in l),flush=True); todo.remove((tid,c)); prog=True
        else: last[tid]=r.stderr.strip()[:400]
    if not prog: break
print('--- 始まらなかった',len(todo),flush=True)
for tid,c in todo: print(tid,last[tid],flush=True)
