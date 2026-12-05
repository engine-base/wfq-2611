#!/bin/bash
# 統合の枝 int/m1128 を進める唯一の道（2026-11-28 01:15・PM）。新しいコミットが今の先頭を含むときだけ、鍵の中で進める。
#   bash .ticket-flow/tools/int_put.sh <自分のコミット>
# 0：入った ／ 2：今の先頭を含まない（作業場所で `git merge --no-ff int/m1128` をして、もう一度）／ 1：そのほかの誤り
set -u
new=$(git rev-parse --verify "$1^{commit}") || exit 1   # 呼んだ作業場所で読む（HEAD を渡されても担当の版になる）
cd "$(dirname "$0")/../.."
exec 9>.ticket-flow/int.lock
flock 9 2>/dev/null || { python3 -c "import fcntl,os;fcntl.flock(9,fcntl.LOCK_EX)" 9>&9; }
head=$(git rev-parse refs/heads/int/m1128)
if ! git merge-base --is-ancestor "$head" "$new"; then
  echo "入れていない：今の先頭 ${head:0:10} を含まない。作業場所で git merge --no-ff int/m1128 をして、もう一度"
  exit 2
fi
bad=$(git log --format='%h %s' "$head..$new" | grep -vE '^[0-9a-f]+ K-[0-9]+' || true)
if [ -n "$bad" ]; then
  echo "入れていない：件名が K-<番号> で始まらないコミットがある（G55 で赤になる）。件名を直してから、もう一度："; echo "$bad"
  exit 1
fi
git update-ref refs/heads/int/m1128 "$new" "$head" || exit 1
echo "$(date '+%H:%M:%S') $new ← $head" >> .ticket-flow/out/int/put.log
echo "入った：${new:0:10}"
