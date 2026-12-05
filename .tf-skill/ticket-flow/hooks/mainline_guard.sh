#!/bin/sh
# ticket-flow の git の reference-transaction フック（setup.py install-hooks が入れる）。
# 本線（git config ticketflow.mainline）と段の枝（i/<段>）を進めるのは merge.py だけ。merge.py は TICKET_FLOW_MERGE=1 を付けて進める。それ以外は止める。
# 段の枝に直にコミットしない（直しは葉を通す：レビューと試験の凍結の検査を通る）。段の枝を消すのは止めない（組み直し）
# 切る段の枝（c/*）は、本線に在るチケットの md の替えに持ち主（葉の changes:）が無ければ止める（scripts/cut_guard.py）
main=$(git config --get ticketflow.mainline) || exit 0
[ "$1" = "prepared" ] || { cat >/dev/null; exit 0; }
[ "${TICKET_FLOW_MERGE:-}" = "1" ] && { cat >/dev/null; exit 0; }
zero=0000000000000000000000000000000000000000
cat | while read -r old new ref; do
  if [ "$ref" = "refs/heads/$main" ] && [ "$old" != "$new" ]; then
    echo "止めた — 本線（$main）を進めるのは ticket-flow の merge.py だけ（手で commit・merge・reset しない）" >&2
    exit 1
  fi
  case "$ref" in
    refs/heads/c/*)
      skill=$(git config --get ticketflow.skill) || skill=""
      if [ -n "$skill" ] && [ "$old" != "$zero" ] && [ "$new" != "$zero" ] && [ "$old" != "$new" ]; then
        python3 "$skill/scripts/cut_guard.py" "${ref#refs/heads/}" "$new" || exit 1   # 持ち主の無い本線の md の替えを、コミットした所で止める
      fi ;;
    refs/heads/i/*)
      if [ "$old" != "$new" ] && [ "$new" != "$zero" ]; then
        echo "止めた — 段の枝（${ref#refs/heads/}）を進めるのは ticket-flow の merge.py だけ。直しは葉を通す（原因の葉を作る段に戻すか、直しのチケットを切る）" >&2
        exit 1
      fi ;;
  esac
done
