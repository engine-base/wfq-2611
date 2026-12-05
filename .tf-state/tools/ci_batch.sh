#!/bin/bash
# 統合の側の CI を、同時に N 本まで順に流す（2026-11-21・PM）
# 由来：pm_ci.sh を 12 本一度に起こすと、手元の検査（出す前の速い組）がこの Mac で重なって負荷が上限（ci.max_load）を超え、
# CI を出すのも待ちになった。CI の箱は 4 台で、1 回の CI は 9 つほどの組に分かれるので、同時に意味があるのは 2〜3 本。
# 使い方：.ticket-flow/tools/ci_batch.sh [-n 3] K-400 K-401 ...（並べた順に出す。Q の報告があれば pm_ci.sh に渡す）
set -uo pipefail
cd "$(dirname "$0")/../.."
n=3
[ "${1:-}" = "-n" ] && { n=$2; shift 2; }
for id in "$@"; do echo "$id"; done | xargs -P "$n" -I{} bash -c '
  id={}; q=""
  for f in .ticket-flow/out/$id/Q.md .ticket-flow/out/$id/Q2.md; do [ -f "$f" ] && q=$f; done
  .ticket-flow/tools/pm_ci.sh "$id" $q > ".ticket-flow/out/$id/pm-ci-run.txt" 2>&1
  echo "$id: $(tail -1 .ticket-flow/out/$id/pm-ci-run.txt)"'
