#!/bin/bash
# 統合の枝に段が入るたびに流す、組み立てだけの検査（設定 stage.integration_build・2026-11-28 代表の決め・adopt_int.py が書く）。
#   bash .ticket-flow/tools/int_build.sh <sha>
# <sha> の写しの作業場所 .ticket-flow/wt/ib-<短い sha> で、根の node_modules を使って
#   pnpm type-check と pnpm --filter @kaname/web build:test を流し、終わったら作業場所を片付ける。
# 組み立てだけ：サーバーを立てない・本人の Bridge・3011 などのポートに触れない・根の作業場所と node_modules は書き換えない。
# 部品の一覧（pnpm-lock.yaml）が根と違う版は、根の node_modules が合わないので、作業場所で pnpm install --offline だけをする。
# 0：緑 ／ 1：赤（出力の最後に訳）／ 2：使い方の誤り
set -uo pipefail
[ $# -eq 1 ] || { echo "使い方：int_build.sh <sha>"; exit 2; }
export PATH="$HOME/.nvm/versions/node/v22.23.2/bin:/opt/homebrew/bin:$PATH"
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
sha=$(git -C "$ROOT" rev-parse --verify "$1^{commit}") || { echo "版が読めない：$1"; exit 2; }
WT="$ROOT/.ticket-flow/wt/ib-${sha:0:10}"

cleanup() {
  git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || rm -rf "$WT"
  git -C "$ROOT" worktree prune >/dev/null 2>&1
}
trap cleanup EXIT
cleanup
git -C "$ROOT" worktree add -q --detach "$WT" "$sha" || exit 1
cd "$WT" || exit 1

link_modules() {      # 根の node_modules を使う：部品は根の物へ、@kaname/* はこの写しの packages へ
  ln -s "$ROOT/node_modules" node_modules
  for d in apps/* packages/*; do
    [ -d "$ROOT/$d/node_modules" ] && [ -d "$d" ] || continue
    mkdir -p "$d/node_modules"
    for e in "$ROOT/$d/node_modules"/* "$ROOT/$d/node_modules"/.bin; do
      [ -e "$e" ] || continue
      n=$(basename "$e")
      [ "$n" = "@kaname" ] && continue
      ln -s "$e" "$d/node_modules/$n"
    done
    if [ -d "$ROOT/$d/node_modules/@kaname" ]; then
      mkdir -p "$d/node_modules/@kaname"
      for e in "$ROOT/$d/node_modules/@kaname"/*; do
        n=$(basename "$e")
        [ -d "packages/$n" ] && ln -s "$WT/packages/$n" "$d/node_modules/@kaname/$n"
      done
    fi
  done
}

if cmp -s pnpm-lock.yaml "$ROOT/pnpm-lock.yaml"; then
  link_modules
else
  echo "部品の一覧が根と違う：作業場所で pnpm install --offline --frozen-lockfile"
  pnpm install --offline --frozen-lockfile --silent || { echo "赤：部品を入れられない（根の置き場に無い部品がある）"; exit 1; }
fi

pnpm type-check || { echo "赤：pnpm type-check（${sha:0:10}）"; exit 1; }
pnpm --filter @kaname/web build:test || { echo "赤：pnpm --filter @kaname/web build:test（${sha:0:10}）"; exit 1; }
echo "緑：組み立て（${sha:0:10}）"
