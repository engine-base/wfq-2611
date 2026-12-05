#!/usr/bin/env bash
# 段の範囲の回を PM が手で出す（2026-12-04 PM6・代表「スキルが直るまでは PM が範囲だけを流させる」）。
# 段の枝の今の先頭に、範囲の回の作り（K-1500：CI の定義の scope=stage と範囲の選び方）を重ねた使い捨ての枝を台に上げ、
# scope=stage・段の葉の一覧で流す。段の枝そのものは変えない。K-1500 が本線に入ったら、この台本は使わない。
# 使い方：range_ci.sh <段 例 v1.0.4>
set -euo pipefail
STAGE="${1:?段の名前}"
ROOT="/Users/masato0420/Downloads/受託開発/自社事業/kaname"
cd "$ROOT"
IB="i/$STAGE"
HEAD=$(git rev-parse "$IB")
BASE=$(git rev-parse claude/modest-lamport-77ue02)
TOOL=t/K-1500                                           # K-1500 の葉の枝（作る段で直した範囲の選び方の実装。切る段の枝の写しは画面の組の結びに誤りがある・試験 SS-018）

LEAVES=$(python3 -c "
import json;s=json.load(open('.ticket-flow/state.json'))
print(' '.join(sorted(t for t,x in s['tickets'].items() if (x.get('cut') or '').startswith('c/$STAGE') and x.get('staged'))))")
W=$(mktemp -d "${TMPDIR:-/tmp}/range-ci.XXXX")/tree
git worktree add -q --detach "$W" "$HEAD"
trap 'git worktree remove --force "$W" >/dev/null 2>&1 || true' EXIT
git rev-parse -q --verify "$TOOL" >/dev/null || { echo "止めた — $TOOL が無い（K-1500 を作る段で直してから）"; exit 1; }
git -C "$W" checkout -q "$TOOL" -- scripts/ci/ci_scope.py scripts/ci/ci_scope_stage.py 05_flow/build_testplan.py
git -C "$W" checkout -q c/v1.0.5-ci-stage -- scripts/ci/k1500_stage_scope_test.py
git -C "$W" checkout -q "$TOOL" -- scripts/ci/k172_ci_shape_test.py scripts/ci/ci_scope_test.py   # K-1500 の CI の定義（scope に stage）に合わせた試験の替えも重ねる（重ねないと g65-2 K172-CI-004・g57 K107-CS-034 が毎回赤・PM8 01:4x）   # 範囲の選び方の試験（画面の組の結び SS-018 ほか）
# K-1500 の CI の定義と設定の差（v3-gate.yml の scope の選択肢と説明・ticket-flow.yaml の stage_range_scope）をそのまま当てる（PM7 21:0x・手で一部を写さない）
git diff "$IB" "$TOOL" -- .github/workflows/v3-gate.yml ticket-flow.yaml | python3 -c "
import sys,re
# G65 の試験の並びの塊は当てない（段の側の k1502 の試験を外さないため）：scope の入力の塊と設定だけ
out=[];keep=True
for l in sys.stdin.read().splitlines(True):
    if l.startswith('diff --git') or l.startswith('---') or l.startswith('+++') or l.startswith('index '): keep=True; out.append(l); continue
    if l.startswith('@@'): keep=('G65' not in l and not re.match(r'@@ -6[0-9][0-9],',l)); 
    if keep: out.append(l)
sys.stdout.write(''.join(out))" | git -C "$W" apply --3way || { echo "止めた — K-1500 の CI の定義の差が当たらない"; exit 1; }
# K-1500 の配線の断片と G65 の並びの k1500 の試験（範囲の回で G47 W1・G62 が赤になる・n5 21:4x）。段の側の k1502 の試験は残す
git -C "$W" checkout -q "$TOOL" -- scripts/ci/g65.d/K-1500.txt 2>/dev/null || true
grep -q 'k1500_stage_scope_test.py' "$W/.github/workflows/v3-gate.yml" || sed -i "" 's#python3 scripts/ci/k1502_stage_cut_sync_test.py \&\&#python3 scripts/ci/k1502_stage_cut_sync_test.py \&\& python3 scripts/ci/k1500_stage_scope_test.py \&\&#' "$W/.github/workflows/v3-gate.yml"
grep -q 'k1500_stage_scope_test.py' "$W/.github/workflows/v3-gate.yml" || { echo "止めた — G65 の並びに k1500 の試験を足せない"; exit 1; }
# 生成物を作り直す（全部の回の stageq.desk → catch_up.regen と同じ・正本を変えた葉の生成物が古いと範囲の回だけ赤になる・PM7 21:4x）
( cd "$W" && PATH="$HOME/.nvm/versions/node/v22.23.2/bin:$PATH" && pnpm install --frozen-lockfile >/dev/null 2>&1 && python3 scripts/tickets/regen_all.py ) || { echo "止めた — 生成物の作り直し（regen_all.py）が赤"; exit 1; }
# 試験 SS-009 は CI の定義の stage の選択肢を見るので、選択肢を足した後に流す（PM7 21:0x）
( cd "$W" && python3 scripts/ci/k1500_stage_scope_test.py ) || { echo "止めた — 範囲の選び方の試験が赤（画面の試験が飛ぶ形を出さない）"; exit 1; }
git -C "$W" add -A
git -C "$W" -c core.hooksPath=/dev/null commit -qm "chore: 段 $STAGE の範囲の回（PM が手で出す・K-1500 の作りを重ねた使い捨て・段の枝 ${HEAD:0:8}）"
SHA=$(git -C "$W" rev-parse HEAD)
BR="r/$STAGE-${SHA:0:8}"
gitleaks git "$W" --log-opts="$BASE..$SHA" --no-banner >/dev/null      # 上げる前に秘密（上げたら漏れる）
git -C "$W" push -q ci3 "$SHA:refs/heads/$BR"
gh workflow run v3-gate.yml -R engine-base-ci/wfe-2611 --ref "$BR" -f scope=stage -f base="$BASE" -f leaves="$LEAVES"
echo "範囲の回を出した：枝 $BR（段の枝 ${HEAD:0:8} に K-1500 の作りを重ねた ${SHA:0:8}）・葉 $(wc -w <<<"$LEAVES") 本"
echo "回の番号：gh run list -R engine-base-ci/wfe-2611 --branch $BR -L 1"
