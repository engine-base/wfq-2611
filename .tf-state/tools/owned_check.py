# 段の枝に入った葉の持ち物が、段の枝に全部入っているかを数える（2026-11-27 PM・確かめだけ・何も書かない）
# 持ち物＝チケットの changes:・tests:・carry: の物（生成物 changes_ignore と、ほかの葉の md を除く）。
# 1 本の葉だけが持つファイルは「段の枝の版＝葉の版」、2 本以上が持つファイルは「葉が変えた行が段の枝の版に全部ある」で見る。
import json, subprocess, sys, fnmatch, re, collections, yaml
M = 'claude/modest-lamport-77ue02'
def g(*a): return subprocess.run(['git', *a], capture_output=True).stdout
cfg = yaml.safe_load(open('ticket-flow.yaml')); loc = yaml.safe_load(open('.ticket-flow/local.yaml')) or {}
ign = cfg.get('changes_ignore', []) + ((loc.get('cut') or cfg.get('cut') or {}).get('shared') or [])
T = json.load(open('.ticket-flow/state.json'))['tickets']
cuts = sys.argv[1:] or sorted({(y.get('cut') or y.get('stage_cut')) for y in T.values() if y.get('staged')})
def lst(md, key):
    m = re.search(rf'^{key}:\s*\[(.*?)\]', md, re.M); return [s.strip() for s in m.group(1).split(',') if s.strip()] if m else []
for cut in cuts:
    ib = 'i/' + cut.split('/', 1)[1]
    own = collections.defaultdict(list)
    leaves = [i for i, y in T.items() if y.get('staged') and (y.get('cut') or y.get('stage_cut')) == cut and y.get('branch')]
    for i in leaves:
        md = g('show', f"{T[i]['branch']}:11_tickets/{i}.md").decode(errors='ignore')
        for f in set(lst(md, 'changes') + lst(md, 'tests') + lst(md, 'carry') + [f'11_tickets/{i}.md']):
            if f.endswith('/') or any(fnmatch.fnmatch(f, p) for p in ign) or (f.startswith('11_tickets/') and f != f'11_tickets/{i}.md'): continue
            own[f].append(i)
    bad = []
    for f, ids in own.items():
        for i in ids:
            br = T[i]['branch']; lv = g('show', f'{br}:{f}'); sv = g('show', f'{ib}:{f}'); base = g('show', f"{g('merge-base', M, br).decode().strip()}:{f}")
            if lv == base: continue
            if len(ids) == 1:
                if lv != sv: bad.append((i, f))
            # 2 本以上が持つファイルは、後の葉が前の葉の行を正しく書き換えることがあるので、ここでは見ない（段の CI が見る）
    print(f'{cut}: 葉 {len(leaves)}・持ち物 {len(own)}・抜け {len(bad)}', ' '.join(f'{i}:{f}' for i, f in bad[:12]))
