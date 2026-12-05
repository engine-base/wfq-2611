#!/usr/bin/env python3
"""git の merge driver：並びの行（apis: [..]・tests: [..] など）の衝突を、元・こちら・あちらの 3 つから
「外した物は外す・足した物は足す」でまとめる。並びの行でない衝突は残して 1 で返す（取り込みが止めて PM を呼ぶ）。
対象は設定 catch_up.lists（機械で解ける衝突の一覧・starting.machine_merged）。setup.py install-hooks が
.git/info/attributes と git config（merge.ticketflow-lists.driver = python3 <この道> %O %A %B）に入れる"""
import re, subprocess, sys

O, A, B = sys.argv[1:4]
LIST = re.compile(r'^([A-Za-z_][\w-]*):\s*\[(.*)\]\s*$')


def items(s):
    return [x.strip() for x in s.split(',') if x.strip()]


def merge_line(o, a, b):
    mo, ma, mb = LIST.match(o or ''), LIST.match(a), LIST.match(b)
    if not (ma and mb) or ma.group(1) != mb.group(1) or (mo and mo.group(1) != ma.group(1)):
        return None
    base = items(mo.group(2)) if mo else []
    la, lb = items(ma.group(2)), items(mb.group(2))
    removed = (set(base) - set(la)) | (set(base) - set(lb))
    out = [x for x in base if x not in removed]
    for x in la + lb:
        if x not in out and x not in removed:
            out.append(x)
    return f"{ma.group(1)}: [{', '.join(out)}]"


r = subprocess.run(['git', 'merge-file', '-p', '--diff3', A, O, B], capture_output=True, text=True)
if r.returncode == 0:
    open(A, 'w').write(r.stdout)
    sys.exit(0)
lines = r.stdout.split('\n')
res, i, ok = [], 0, True
while i < len(lines):
    l = lines[i]
    if not l.startswith('<<<<<<<'):
        res.append(l); i += 1; continue
    ours, base, theirs, part = [], [], [], 'o'
    i += 1
    while i < len(lines) and not lines[i].startswith('>>>>>>>'):
        if lines[i].startswith('|||||||'): part = 'b'
        elif lines[i].startswith('======='): part = 't'
        else: {'o': ours, 'b': base, 't': theirs}[part].append(lines[i])
        i += 1
    i += 1
    merged = None
    if len(ours) == len(theirs) and ours and len(base) in (0, len(ours)):
        merged = []
        for k in range(len(ours)):
            if ours[k] == theirs[k]:
                merged.append(ours[k]); continue
            m = merge_line(base[k] if base else None, ours[k], theirs[k])
            if m is None:
                merged = None; break
            merged.append(m)
    if merged is None:
        ok = False
        res += ['<<<<<<< ours', *ours, '=======', *theirs, '>>>>>>> theirs']
    else:
        res += merged
open(A, 'w').write('\n'.join(res))
sys.exit(0 if ok else 1)
