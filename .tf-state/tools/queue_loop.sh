#!/bin/bash
# 取り込みの列を絶えず流す（2026-11-22・PM）。merge の段の葉があれば queue.sh を流し、無ければ 60 秒待つ。列は同時に 1 つだけ（queue.sh が走っていれば終わるまで待つ）。
# 止めるときは、この台本の PID を kill（名前で止めない）。記録は .ticket-flow/out/queue-loop.txt
cd "$(dirname "$0")/../.."
export PATH="$HOME/.nvm/versions/node/v22.23.2/bin:/opt/homebrew/bin:$PATH"
export DEPTH=${DEPTH:-3}   # 2026-11-22：取り込みの列を先回りで 3 本同時に流す（GitHub の台は余っている）
while true; do
  while pgrep -f "tools/queue.sh" >/dev/null; do sleep 30; done
  if python3 ~/.claude/skills/ticket-flow/scripts/merge.py --queue --show 2>&1 | grep -q "→\|列（来た順）：K-"; then
    echo "== $(date '+%m-%d %H:%M') 列を流す"; .ticket-flow/tools/queue.sh; echo "== $(date '+%H:%M') 本線 $(git rev-parse --short claude/modest-lamport-77ue02)"
  fi
  sleep 60
done
