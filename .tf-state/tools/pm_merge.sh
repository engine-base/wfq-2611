#!/usr/bin/env bash
# PM が本線に入れる 1 本の手順（2026-11-19）。merge の段のチケットを、取り込みの列（merge.py --queue）で入れる。
#   bash .ticket-flow/tools/pm_merge.sh            # merge の段にいるチケットを列で入れる
# 決める人の答えの記録 01_hearing/decider-answers.jsonl は、フックがいつでも足すので作業ツリーで変わっている。
# 取り込みの間だけ本線の版に戻し、終わったら和を戻す（答えを 1 行も落とさない）。
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$HOME/.nvm/versions/node/v22.23.2/bin:/opt/homebrew/bin:$PATH"
F="$HOME/.claude/skills/ticket-flow/scripts"
A=01_hearing/decider-answers.jsonl
P=.ticket-flow/decider-answers.pending.jsonl
touch "$P"
cat "$A" "$P" | awk '!s[$0]++' > "$P.new" && mv "$P.new" "$P"
git show HEAD:"$A" > "$A"
rc=0
python3 "$F/merge.py" --queue --depth "${DEPTH:-1}" || rc=$?
cat "$A" "$P" | awk '!s[$0]++' > "$P.new" && cp "$P.new" "$A" && rm "$P.new"
git log --oneline -1
exit $rc
