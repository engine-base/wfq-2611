#!/bin/bash
# 11-27 PM：走っている取り込み（PID 81502）が終わったらすぐ段9 を組み直し、取り込みの列を起こし直す
cd /Users/masato0420/Downloads/受託開発/自社事業/kaname
while kill -0 81502 2>/dev/null; do sleep 5; done
echo "== $(date '+%m-%d %H:%M') 段9 stage-reset"
python3 ~/.claude/skills/ticket-flow/scripts/flow.py stage-reset 段9 --by PM --why "1fb86dc より前の規則の置き直し・番号の無い合わせ・行を古く戻した合わせが段の枝に残り段の CI が締まらない"
rc=$?
echo "== stage-reset rc=$rc"
if [ $rc -eq 0 ]; then nohup .ticket-flow/tools/queue_loop.sh >> .ticket-flow/out/queue-loop.txt 2>&1 & echo "== queue_loop 起こした PID $!"; fi
