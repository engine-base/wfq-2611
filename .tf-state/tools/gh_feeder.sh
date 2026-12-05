#!/opt/homebrew/bin/bash
# GitHub の台（流す用 2 つ）を空けないように、実装済みの葉のチケットの CI を絶えず出す（2026-11-22・PM）。
# 対象：flow.py lane に出る葉のうち、枝の CI の定義が新しい形（CI_RUNNER を読む）で、いま誰も pm_ci を流していない物。
# 同時に N 本（既定 8）。ci.py が止める物（依存が本線待ち・同じ木で赤）は数秒で返るので、次の周でまた見る。
# 止めるときはこの台本の PID を kill（記録 .ticket-flow/out/gh-feeder.txt）
cd "$(dirname "$0")/../.."
export PATH="$HOME/.nvm/versions/node/v22.23.2/bin:/opt/homebrew/bin:$PATH"
N=${N:-8}
while true; do
  for id in $(python3 ~/.claude/skills/ticket-flow/scripts/flow.py lane 2>/dev/null | awk 'NR>1{for(i=1;i<=NF;i++) if($i ~ /^K-[0-9]+$/){print $i; break}}'); do
    grep -qx "$id" .ticket-flow/out/gh-feeder.skip 2>/dev/null && continue   # 担当が受け持っている葉は担当が出す
    wt=.worktrees/$id
    [ -d "$wt" ] || continue
    st=$(python3 -c "import json;print(json.load(open('.ticket-flow/state.json'))['tickets']['$id']['stage'])")
    [ "$st" = build ] || [ "$st" = verify ] || continue
    [ "$st" = verify ] && [ ! -f .ticket-flow/out/$id/needs-ci ] && continue
        pgrep -f "pm_ci.sh $id\$|ci.py ticket $id\$|ci.py ticket $id " >/dev/null && continue
    # 出す直前に、重ねた元（か本線）の今の先頭を取り込む（元が後から進むと、範囲に元のコミットが入って G0 が止める・K-388 で実測）
    sync=$(python3 .ticket-flow/tools/bulk_sync.py "$id" 2>&1 | tail -1)
    case "$sync" in *ぶつかり*|*赤*|*止めた*|*できない*) echo "$(date '+%H:%M') $id 取り込みで止まった：$sync"; continue;; esac
    head=$(git -C "$wt" rev-parse HEAD)
    [ "$(cat .ticket-flow/out/$id/fed-head 2>/dev/null)" = "$head" ] && continue   # この版はもう出した（直したら版が変わる）
    while [ "$(jobs -rp | wc -l)" -ge "$N" ]; do wait -n; done   # 台が埋まっていれば、どれかの CI が終わるまで待つ（終わったらすぐ次へ）
    echo "$head" > .ticket-flow/out/$id/fed-head
    q=""; for f in .ticket-flow/out/$id/Q.md .ticket-flow/out/$id/Q2.md; do [ -f "$f" ] && q=$f; done
    echo "== $(date '+%H:%M') $id ${head:0:9}"
    ( .ticket-flow/tools/pm_ci.sh "$id" $q > ".ticket-flow/out/$id/pm-ci-run.txt" 2>&1; grep -q "止めた — .*本線に入ってから\|cannot lock ref\|remote rejected" ".ticket-flow/out/$id/pm-ci-run.txt" ".ticket-flow/out/$id"/ci-pm-$(date +%H)*.log 2>/dev/null && rm -f ".ticket-flow/out/$id/fed-head"; echo "$(date '+%H:%M') $id: $(tail -1 .ticket-flow/out/$id/pm-ci-run.txt)" ) &
    sleep 3
  done
  # 出せる葉が無いとき：どれかの CI が終わる（取り込みで次が出せる）か、60 秒のどちらか早い方で詰め直す
  sleep 60 & wait -n
done
