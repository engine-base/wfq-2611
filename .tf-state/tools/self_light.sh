#!/usr/bin/env bash
# build.self_checks の軽い形（PM9 2026-12-05）：手元で重い物を流さない（代表 12-05 08:2x）。
# 葉で変えたファイルの prettier だけを手元で見る。型・試験は台（段の CI・葉の回）で見る。
set -uo pipefail
ROOT=/Users/masato0420/Downloads/受託開発/自社事業/kaname
BASE=$(git merge-base HEAD claude/modest-lamport-77ue02)
# PM11 12-05：この葉のコミット（件名が「<ID> 」で始まる・merge でない）で触ったファイルだけ。段の枝から入った他の葉の物（件名が別の ID）は見ない
ID=$(git rev-parse --abbrev-ref HEAD | sed -n 's#^t/##p')
F=$(git log --no-merges --format='%H %s' "$BASE"..HEAD | awk -v id="$ID" 'id=="" || index($2,id)==1 {print $1}' | while read -r c; do git diff-tree --no-commit-id --name-only -r "$c" -- '*.ts' '*.tsx' '*.css' '*.mjs' '*.js'; done | sort -u | while read -r f; do [ -f "$f" ] && echo "$f"; done)
# 切る段 c/<版> と同じ中身のファイル（切る段から持ち込んだ試験など＝切る段の持ち物）は見ない
CUT=${TF_CUT:-c/v1.0.4}; STG=${TF_STAGE:-i/v1.0.4}; K=""   # PM11 12-05：段の枝 i/<版> と同じ中身（段の枝を合わせて入った他の葉の物）も見ない
GEN=$(git show HEAD:scripts/ci/generated.json 2>/dev/null)   # PM10 12-05：生成物（生成器が作る・手で直さない）は見ない（代表の決め：生成物は列が作り直す）
for f in $F; do if printf '%s' "$GEN" | grep -qF "\"$f\""; then continue; fi; if git cat-file -e "$CUT:$f" 2>/dev/null && [ "$(git hash-object "$f" 2>/dev/null)" = "$(git rev-parse "$CUT:$f")" ]; then continue; fi; if git cat-file -e "$STG:$f" 2>/dev/null && [ "$(git hash-object "$f" 2>/dev/null)" = "$(git rev-parse "$STG:$f")" ]; then continue; fi; K="$K
$f"; done; F=$(printf '%s' "$K" | sed '/^$/d')
[ -z "$F" ] && { echo "整形の確かめ：作る段で変えたファイル 0"; exit 0; }
printf '%s\n' "$F" | tr '\n' '\0' | xargs -0 "$ROOT/node_modules/.bin/prettier" --check
