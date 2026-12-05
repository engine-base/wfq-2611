#!/bin/bash
# レビューの人の進みの記録（Q*-progress.txt の「<ID> 合格」）を見て、flow.py advance <ID> merge --report <その人の報告> を流す（2026-11-26・PM）。
# 止めるときはこの台本の PID を kill（名前で止めない）。記録は .ticket-flow/out/auto-advance.txt
cd "$(dirname "$0")/../.."
export PATH="$HOME/.nvm/versions/node/v22.23.2/bin:/opt/homebrew/bin:$PATH"
seen=.ticket-flow/out/auto-advance.seen; touch $seen
while true; do
  for f in .ticket-flow/out/Q112[67]*-progress.txt; do
    tag=$(basename "$f" -progress.txt | sed 's/^Q//')   # 1126c → 報告 Q-1126c.md
    grep -E '^K-[0-9]+ 合格' "$f" 2>/dev/null | while read -r id _; do
      grep -qx "$tag $id" $seen && continue
      echo "$tag $id" >> $seen
      echo "$(date +%H:%M) $(python3 ~/.claude/skills/ticket-flow/scripts/flow.py advance $id merge --report .ticket-flow/out/$id/Q-$tag.md 2>&1 | tail -1)" >> .ticket-flow/out/auto-advance.txt
    done
  done
  sleep 30
done
