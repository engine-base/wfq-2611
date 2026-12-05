#!/usr/bin/env bash
# 直した葉 1 本の回を PM が手で出す（2026-12-04 PM8・代表 answer=6cf15873c20b・スキル ⑲ が入るまでの手の補い）。
# 23:3x 改め（代表「1 本に 15〜25 分は遅い」）：範囲の回の形（scope=stage・段の全部の組）をやめ、v3-gate の scope=ticket（その葉の中身だけ）で出す。
# 前の回の赤の行が分かっていれば rerun=<行 ID…> since=<前の回の版> も渡す（赤だった行を持つ試験だけになる）。
# 使い方：leaf_ci.sh <ID> [<赤だった行 ID…（空白区切りを 1 つの引数で）> <前の回の版 40 桁>]
set -euo pipefail
ID="${1:?葉の ID}"; RERUN="${2:-}"; SINCE="${3:-}"
cd /Users/masato0420/Downloads/受託開発/自社事業/kaname
BASE=$(git rev-parse claude/modest-lamport-77ue02)
SHA=$(git rev-parse "t/${ID}")
BR="r/${ID}-tk-${SHA:0:8}"
for n in 1 2 3; do git push -q ci3 "${SHA}:refs/heads/${BR}" && break; sleep $((n*3)); done
ARGS=(-f scope=ticket -f ticket="${ID}" -f base="${BASE}")
[ -n "${RERUN}" ] && [ -n "${SINCE}" ] && ARGS+=(-f rerun="${RERUN}" -f since="${SINCE}")
gh workflow run v3-gate.yml -R engine-base-ci/wfe-2611 --ref "${BR}" "${ARGS[@]}"
sleep 5; gh run list -R engine-base-ci/wfe-2611 --branch "${BR}" -L 1
