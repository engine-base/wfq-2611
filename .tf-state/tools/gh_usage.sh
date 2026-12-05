#!/bin/bash
# 2 つの流す用のリポジトリで、いま動いている・待っている組の数を 5 分ごとに記録する（2026-11-22・PM。空きを数で見る）
cd "$(dirname "$0")/../.."
while true; do
  for r in masato214/wfr-2611 engine-base/wfq-2611; do
    n=0; runs=0
    for id in $(GH_PAGER= gh run list -R $r -L 60 --json status,databaseId -q '.[]|select(.status!="completed")|.databaseId'); do
      runs=$((runs+1)); k=$(GH_PAGER= gh run view $id -R $r --json jobs -q '[.jobs[]|select(.status=="in_progress")]|length' 2>/dev/null); n=$((n+${k:-0}))
    done
    echo "$(date '+%m-%d %H:%M') $r 回 $runs 組 $n"
  done
  sleep 300
done
