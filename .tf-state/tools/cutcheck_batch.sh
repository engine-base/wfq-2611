#!/usr/bin/env bash
# 切る段の記録の台の回を PM がまとめて出す（2026-12-04 PM8）。gh-cutcheck.md の手順そのまま。違いは台本の写し：
# 本物のスキルに入るまで（⑯ lock・⑱ 画面の葉の見分け）、台に載せる台本を ~/.claude/skills-staging/ticket-flow から取る（スキル待ちで流れを止めない）。
# 使い方：cutcheck_batch.sh "K-1405 K-1408 ..."   → 回を出し、終わるまで待って RED の行を出す（緑で 0・赤で 1）。直す人が自分で緑まで回す。緑の後 PM が flow.py cut-review <ID> --cut c/v1.0.4 --report …
set -euo pipefail
IDS="${1:?ID の並び}"
CUT="${CUT:-c/v1.0.4}"   # PM10 12-05：係の枝 c/v1.0.4-px<ID> も出せるように（check_cmd は cc/<sha8> を上げない・スキルの直しが入るまでの埋め）
# 錠（PM9 12-05）：作業場所 cc-gh を 1 人ずつ使う。直す人が自分で出せるように。push まで持ち、回の番号を取ったら外す
LOCK=/Users/masato0420/Downloads/受託開発/自社事業/kaname/.ticket-flow/cutcheck.lock.d
until mkdir "$LOCK" 2>/dev/null; do sleep 5; done; trap 'rmdir "$LOCK" 2>/dev/null' EXIT
SRC="${TF_SKILL_SRC:-$HOME/.claude/skills/ticket-flow}"   # PM9 12-05：㉒ を本物に入れたので本物を載せる（前は /tmp の重ね）   # 本物＋写しの cutcheck.py・ticket_rules.py・common.py（写しを丸ごと載せると新しい設定が無く全部赤・PM8 08:2x）
cd /Users/masato0420/Downloads/受託開発/自社事業/kaname
SHA8=$(git rev-parse --short=8 "$CUT")
git push -q ci3 "$CUT:refs/heads/$CUT" claude/modest-lamport-77ue02:refs/heads/claude/modest-lamport-77ue02 --force 2>&1 | grep -v '^remote' || true
W=.claude/worktrees/cc-gh
git -C $W checkout -q -f --detach "$CUT"
git -C $W clean -qfd .tf-state .tf-root .tf-skill .tf-ci 2>/dev/null || true
git -C $W checkout -q 4dccd653ad -- .github/workflows/cutcheck.yml .tf-ci .tf-skill
sed -i '' "s|^  CUT: .*|  CUT: $CUT|" $W/.github/workflows/cutcheck.yml   # PM10：台で読む枝を今の枝に
mkdir -p $W/.tf-state $W/.tf-root/01_hearing
python3 -c "import json;s=json.load(open('.ticket-flow/state.json'));json.dump({k:s[k] for k in ['tickets','cut_reviews','stage_fix','integration','closed','seen','queue','frozen'] if k in s}|{'log':[]},open('$W/.tf-state/state.json','w'),ensure_ascii=False,indent=1)"
cp .ticket-flow/local.yaml .ticket-flow/drift.md .ticket-flow/entries.jsonl .ticket-flow/clashes.jsonl $W/.tf-state/
cp 01_hearing/decider-answers.jsonl $W/.tf-root/01_hearing/
rsync -a --delete --exclude __pycache__ "$SRC"/{SKILL.md,.tested.json,scripts,hooks,assets,references,tests} $W/.tf-skill/ticket-flow/ 2>/dev/null || rsync -a --exclude __pycache__ "$SRC"/ $W/.tf-skill/ticket-flow/
echo "$IDS" > $W/.tf-ci/ids.txt
for d in .tf-root .tf-skill; do gitleaks dir $W/$d --no-banner >/dev/null 2>&1 || { echo "止めた — $d に秘密の形"; exit 1; }; done
git -C $W add -A .github .tf-ci .tf-skill .tf-state .tf-root
git -C $W -c core.hooksPath=/dev/null commit -q -m "chore: cutcheck $IDS（$CUT $SHA8・台本 $(basename $(dirname $SRC))）"
for n in 1 2 3; do git -C $W push -q ci3 HEAD:refs/heads/cc/$SHA8 --force 2>&1 | grep -v '^remote' && true; break; done
sleep 10; RUN=$(gh run list -R engine-base-ci/wfe-2611 -w cutcheck -b cc/$SHA8 -L 1 --json databaseId -q '.[0].databaseId')
rmdir "$LOCK" 2>/dev/null; trap - EXIT
echo "回 $RUN（$CUT $SHA8）— 終わるまで待つ"
until S=$(gh run view $RUN -R engine-base-ci/wfe-2611 --json status,conclusion -q '.status+" "+.conclusion' 2>/dev/null) && [[ $S == completed* ]]; do sleep 20; done
echo "回 $RUN：$S"
gh run view $RUN -R engine-base-ci/wfe-2611 --log 2>/dev/null | grep -E "RED |OK K-|止めた" | sed -E 's/^.*[0-9]Z //' | head -40 || true
[[ $S == "completed success" ]]
