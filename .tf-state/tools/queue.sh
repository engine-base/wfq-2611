#!/bin/bash
export PATH="$HOME/.nvm/versions/node/v22.23.2/bin:/opt/homebrew/bin:$PATH"   # 2026-11-20：起動し直した後に python3 が 3.9 を指したため、3.14 と Node 22 を先に固定する
# 取り込みの列を流す。答えの記録のフックが主の作業場所に足した行は、控えに和で写して本線の版に戻す。
# 列の途中で記録が足されて「主の作業場所にコミットしていない変更」で止まったら、写し直して流し直す（最大 20 回）（2026-11-20・PM）
set -uo pipefail
cd "$(dirname "$0")/../.."
F=01_hearing/decider-answers.jsonl; P=.ticket-flow/decider-answers.pending.jsonl
stash_answers() {
  [ -n "$(git status --short "$F")" ] || return 0
  python3 - "$F" "$P" <<'PY'
import subprocess,sys,os
f,p=sys.argv[1:]
new=subprocess.run(['git','diff','--no-color',f],capture_output=True,text=True).stdout
add=[l[1:] for l in new.splitlines() if l.startswith('+') and not l.startswith('+++')]
have=set(open(p).read().splitlines()) if os.path.exists(p) else set(); n=0
with open(p,'a') as o:
    for l in add:
        if l and l not in have: o.write(l+'\n'); n+=1
print(f"答えの控えに {n} 行を写した")
PY
  cp "$F" ".ticket-flow/out/decider-answers.wt-$(date +%H%M%S).jsonl"
  git show HEAD:"$F" > "$F"
}
for i in $(seq 1 20); do
  stash_answers
  out=$(.ticket-flow/tools/pm_merge.sh --queue "$@" 2>&1); echo "$out" > .ticket-flow/out/queue-full-last.txt; echo "$out" | tail -8   # 2026-11-27 15:30 全部の出力を残す（段が止まる訳が最後の 8 行に出ないため・PM）
  echo "$out" | grep -q "主の作業場所にコミットしていない変更" || break
  echo "（答えの記録が途中で足された：写し直して流し直す・$i 回目）"
done
