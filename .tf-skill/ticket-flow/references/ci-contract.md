# CI の契約（workflow が守ること）

ticket-flow はプロジェクトの workflow をそのまま流す。workflow は次を守る。言語・道具は workflow の中に書く（スキルには書かない）。

## 入口

```yaml
on:
  workflow_dispatch:
    inputs:
      scope:  { description: "full（段の全部の CI）か ticket（お試しだけ）", required: true, default: full }
      ticket: { description: "チケットの番号（scope=ticket のとき）", required: false }
      base:   { description: "比べる元（本線の先頭の 40 桁）", required: false }
      leaves: { description: "段の葉の番号（空白区切り・scope=full。重ねた葉も入る。段の枝の形から推し量らない）", required: false }
```

入力の名前は ticket-flow.yaml の `ci.inputs` で変えられる。leaves は、`ci.inputs` に書いてあり流す版の workflow が持つときだけ渡す（ci.takes）。

## 作り方（新しいプロジェクト）

`scripts/init_ci.py` が組（Python・Node の vitest／jest／Playwright・Go）を見分けて ci/ticket-ci.json に書き、そこから
`.github/workflows/ticket-ci.yml` と範囲の台本 `ci/ticket_scope.py` を作る。見分けられない組は雛形（kind: custom）に命令を書く。
作ったら、本線に入れる前に `ci.py trial`（お試しのチケット 1 本・枝 tf-trial/<番号> への push で動く）で、入口 → 範囲 → 試験 → 記録 → 判定が通るかを確かめる。
写しの検出の速い段 `copies`（`ci/dup_check.py`・設定 `ci/dup-check.json`・台帳 `ci/dup-ledger.md`・記録 junit-copies）も作る（design.md「写しを作らせない」）。
既にある workflow を使うときも、下の契約を守れば ticket-flow はそのまま流す。既にある workflow には、組み立てを待たない段に `python3 ci/dup_check.py --config ci/dup-check.json --junit junit/dup-check.xml` を足す（無ければ setup.py check が赤）。

## 台

全部の組を `runs-on: [self-hosted, <vm.label>]`（組ごとに使い捨ての Linux の VM・scripts/vm.py）にする。GitHub の台（ubuntu-latest など）にしない（お金がかかる）。
VM の中は GitHub の台と同じく、DB は `services:` でも段の中の `docker run` でもよく、`localhost` で届く。

## 段の全部の CI（scope=full）

- ticket-flow が流す CI はこれだけ（チケットごとの CI は流さない）。段の葉が全部段の枝に入ったら、段の枝の木で全部の試験と検査（画面とブラウザの試験も）を流す
- ticket-flow は JUnit の記録でチケットごとに、そのチケットの行が全部流れて全部 pass かを照らし、赤の行を持つチケットだけを作る段に戻す

## お試しの範囲（scope=ticket・ci.py trial だけ）

- 流すのは**お試しのチケットの中身だけ**：チケットの tests: の試験と、base から変えたファイルに関係する試験と検査（関係の決め方はプロジェクトの台本：例 Nx affected・Turborepo --filter・自前の地図）
- init_ci.py が作る範囲の台本（ci/ticket_scope.py）は、各道具の元からある選び方を使う（組の select）：
  vitest は `vitest related`、jest は `--findRelatedTests`（渡したファイルを直に・間に挟んで import する試験）、
  Playwright は `--only-changed=<base> --list` の一覧＋チケットの試験、Python・Go は試験のファイル（pytest-testmon は前の回の記録で選ぶ試験が変わるので合否に使わない）。
  道具が全部に倒す引き金（package.json・lockfile・設定）は道具に渡さない
- **全部に倒す道を作らない**。範囲を決められない（比べる元が読めない・地図に無い 等）ときは、赤で止めて理由を出す

## 段の CI は範囲の回 → 全部 1 回（2026-12-03 代表）

- 設定 `ci.stage_range_scope`（例 `stage`）で、先に段の葉が変えた所だけの範囲の回を流す（無ければ段の CI を出さずに止める・持たないなら rules_off に答えの番号つき・decided.py）。workflow はその scope を受け、段の葉（入力 `leaves`）が変えた所に関わる試験だけを選ぶ（選べない種類の変更は全部に広げる）
- 範囲の回が赤なら全部は流さない。赤を全部直し、範囲の回をもう 1 回（ふつう範囲の回は 2 回）。範囲が緑なら全部（scope=full）を 1 回。範囲が緑なら触っていない所の実装は変わらないので、全部はふつう 1 回で緑
- 全部の回で赤が出たら選び方の漏れ。直したら範囲の回 → 全部をもう 1 回。全部の回は前の回の緑を使い回さない。同じ木・同じ scope の記録があれば流し直さない
- 設定が無いプロジェクトは全部だけを流す（前と同じ）

## 記録

- 試験の結果を **JUnit XML** で出し、1 つの artifact（名前は ticket-flow.yaml の `ci.artifact`・既定 junit）に入れる
- チケットの行 ID（例 K12-API-003）を、その行を確かめる試験の名前に含める（名前に - を使えない言語は _ で：test_K12_API_003）。ci.py はそれで行ごとに判定する（含む testcase が無い行は「流れていない」で赤）
- 失敗した段があっても、記録は出す（`if: always()` の upload）
- 試験のためにサーバー（口・画面）を立てる組は、赤の時だけ（`if: failure()`）そのサーバーの記録も別の artifact に残す（junit の artifact に混ぜない・照らしには使わない）。CI でだけ出る赤（セッションが切れた・画面が固まった）の訳は、試験の報告だけでは分からない

## 速さ（目安）

- 重い試験（画面の試験など）は組を前もって決めない（ファイルの数で分けると、一番重い組が全体を決める）。台を N 台（置き場の変数）立て、
  どの台も「まだ流していない試験のファイル」を 1 本ずつ取りに行って流す（`assets/ci/ci_pull.py`・init_ci.py が ci/ に置く）。取り台は CI の置き場の
  git の印を「無いときだけ作る」push（サーバーが印の鍵を取って作るので同じ 1 本を 2 台が取らない・外の仕組みは要らない）。
  まとめの組が、並びのどの行にも結果がちょうど 1 つ（落ちも二重も無い）かを確かめ、取り台の印を消す
- 赤の試験が待ち時間いっぱい待たないようにする：押す・入れるの待ち（例 Playwright の actionTimeout）は、確かめの待ち（expect）と同じ長さにする。
  試験の時間の上限・画面の移りの待ちは変えない（緑の試験の意味を変えない）
- 組み立て（型の検査・画面の組み立て）は最初の組 build で 1 回だけ。画面の組は `needs: build` でその成果物（artifact）を使い、組み立て直さない。組み立てが赤なら画面の組は始まらずにすぐ止まる（記録はまとめの組が `if: always()` で出す）

- 道具と部品は台に残す（setup-* の toolcache・部品の置き場は前の回のものを使う）。毎回ゼロから入れない
- 組は並べて走らせる（`needs:` は本当に要る所だけ）

## CI を別のリポジトリで流す

設定 `ci.remote`（CI の枝を上げる git の remote）と `ci.repo`（回を出す先の owner/name）を書くと、段の CI の枝と回はそのリポジトリに出る。本線を上げる先（`remote`）は変わらない。取り込みのたびに、本線は両方に上がる（別のリポジトリは workflow と範囲の元を持つため）。workflow は両方で同じ物が動く形にする（台の違いはリポジトリの変数で渡す）。 置き場を 2 つ以上にするなら `ci.targets` に並べる（design.md「CI の置き場と同時の本数」）。
