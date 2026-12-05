#!/usr/bin/env bash
# 段の枝が進むたびに、段の木で型の検査と写しの検査を流す（スキル ③⑭ が入るまでの PM の手の見張り・PM7 2026-12-04 21:5x）
# 赤なら 1 行ずつ出す（Monitor が拾う）。段の枝は変えない。
ROOT="/Users/masato0420/Downloads/受託開発/自社事業/kaname"; cd "$ROOT"
STAGE="${1:-v1.0.4}"; IB="i/$STAGE"; LAST=""
W="$ROOT/.ticket-flow/wt/entry-check"
export PATH="$HOME/.nvm/versions/node/v22.23.2/bin:$PATH"
[ -d "$W" ] || git worktree add -q --detach "$W" "$IB"
while true; do
  H=$(git rev-parse "$IB")
  if [ "$H" != "$LAST" ]; then
    LAST=$H
    git -C "$W" checkout -q --detach --force "$H"
    ( cd "$W" && pnpm install --frozen-lockfile >/dev/null 2>&1 ) || echo "入口の検査 ${H:0:8}：pnpm install が赤（lock の食い違い）"
    OUT=$( cd "$W" && timeout 900 pnpm -s type-check 2>&1 | grep -E 'error TS' | head -40 )
    N=$(printf '%s' "$OUT" | grep -c 'error TS')
    if [ "$N" -gt 0 ]; then echo "入口の検査 ${H:0:8}（$(git log -1 --format=%s "$H" | cut -c1-40)）：型の赤 $N 件"; printf '%s\n' "$OUT" | sed 's/^/  /' | head -15; else echo "入口の検査 ${H:0:8}：型 緑"; fi
    D=$( cd "$W" && python3 ci/dup_check.py --config ci/dup-check.json 2>&1 | grep -E '写し（' | head -10 )
    [ -n "$D" ] && { echo "入口の検査 ${H:0:8}：写しの赤"; printf '%s\n' "$D" | sed 's/^/  /'; }
  fi
  sleep 60
done
