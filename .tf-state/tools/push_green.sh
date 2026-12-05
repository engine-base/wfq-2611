#!/bin/bash
# 緑の葉を段の分だけ進める（PM・2026-11-23）。build → verify は self.md で、verify → merge は最新の Q*.md が「判定: 合格」のときだけ。
# 合格の Q が無い葉は verify で止まる（PM が Q を呼ぶ）。
cd "$(dirname "$0")/../.."
F=~/.claude/skills/ticket-flow/scripts/flow.py
for t in "$@"; do
  st=$(python3 $F show $t | head -1 | awk '{print $3}')
  if [ "$st" = build ]; then
    python3 $F advance $t verify --self .ticket-flow/out/$t/self.md 2>&1 | grep -v 知らせる | tail -1
    st=$(python3 $F show $t | head -1 | awk '{print $3}')
  fi
  if [ "$st" = verify ]; then
    q=$(ls -t .ticket-flow/out/$t/Q*.md 2>/dev/null | head -1)
    qs=$(sed -n '2p' "$q" 2>/dev/null | grep -oE '[0-9a-f]{7,40}' | head -1)
    br=$(python3 $F show $t | head -1 | awk '{print $5}')
    newc=""
    if [ -n "$qs" ]; then newc=$(git log --no-merges --format=%s "$qs..$br" 2>/dev/null | grep -c "^$t "); fi
    if [ -n "$q" ] && head -1 "$q" | grep -q "合格" && [ -n "$qs" ] && [ "${newc:-1}" = 0 ]; then
      python3 $F advance $t merge --report "$q" 2>&1 | tail -1
    else
      echo "$t：verify（合格の Q が無いか、Q の版の後にこの葉のコミットがある（${newc:-?} 本）→ Q を呼ぶ）"
    fi
  else
    echo "$t：段 $st"
  fi
done
