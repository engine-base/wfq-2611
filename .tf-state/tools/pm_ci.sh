#!/bin/bash
export PATH="$HOME/.nvm/versions/node/v22.23.2/bin:/opt/homebrew/bin:$PATH"   # 2026-11-20：起動し直した後に python3 が 3.9 を指したため、3.14 と Node 22 を先に固定する
# 統合の側（PM）が 1 本の葉の CI を流し、緑なら verify（→ Q の報告があれば merge）に進める
# 2026-11-20：先に実装して後で統合する形（スキル design.md）。画面の無い葉（screens: []）は画面の確かめを「該当なし」で足す。
# 画面のある葉は、CI が緑の版で画面を開いて確かめてから、見た目・押すの 2 行を作り手の報告に足して advance verify を流す。
# 使い方：.ticket-flow/tools/pm_ci.sh <ID> [<Q の報告>]
set -uo pipefail
cd "$(dirname "$0")/../.."
id=$1; q=${2:-}; F=~/.claude/skills/ticket-flow/scripts/flow.py; out=.ticket-flow/out/$id
mkdir -p "$out"; log="$out/ci-pm-$(date +%H%M).log"
python3 ~/.claude/skills/ticket-flow/scripts/ci.py ticket "$id" > "$log" 2>&1; rc=$?
echo "exit=$rc" >> "$log"; tail -3 "$log"
[ $rc -eq 0 ] || { echo "$id：CI 赤（$log）"; exit 1; }
md=.worktrees/$id/11_tickets/$id.md
if grep -qE '^screens:\s*\[\s*\]' "$md" 2>/dev/null && ! grep -q '^- 見た目' "$out/self.md"; then
  printf -- '- 見た目: 該当なし（画面なし・screens: []。統合の側 PM が CI 緑の版で確かめた）\n- 押す: 該当なし（画面なし・操作する物が無い）\n' >> "$out/self.md"
fi
r=$(python3 $F advance "$id" verify --self "$out/self.md" 2>&1); echo "$r" | tail -1
echo "$r" | grep -q "→ verify" || { echo "$id：verify に進めない（上の残りを片付ける）"; exit 2; }
[ -n "$q" ] && [ -f "$q" ] && python3 $F advance "$id" merge --report "$q" 2>&1 | tail -1 || echo "$id：verify まで（レビュー Q を呼ぶ）"
