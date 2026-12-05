# 台をそろえる（新しい PC・新しいプロジェクト・新しいアカウント）

上から順に。各段のあとで `python3 ~/.claude/skills/ticket-flow/scripts/setup.py check` を流し、OK になったことを確かめる。

## 1. 道具を入れる（PC ごとに 1 回）

| 道具 | なぜ | 入れ方（macOS の例） |
|---|---|---|
| git・Python 3.10 以上・PyYAML | 台本が使う | `brew install git python` → `pip3 install pyyaml` |
| gh（GitHub の CLI） | CI を動かし、結果を取る | `brew install gh` → `gh auth login`（リポジトリの管理の権限があるアカウントで） |
| Docker（Docker Desktop など） | 試験の DB を立てる（workflow が使うとき） | 割り当ては DB が動く分で足りる（CI の本体は Docker の外で動く） |
| gitleaks | GitHub に上げる前に秘密を探す | `brew install gitleaks` |

## 2. リポジトリを非公開にする

自分の PC を CI の台にするので、**公開のリポジトリでは使わない**（他人の変更が自分の PC で流れる）。CI の置き場（公開・非公開）と台（GitHub の台か自分の Mac の VM か）はプロジェクトごとに設定 `ci.place: {visibility: public|private, runner: github|vm, why: <訳>}` に書く（書いていなければ `setup.py check` が赤・2026-12-03 決める人）。private なら `setup.py check` が公開のリポジトリを NG にする。

## 3. プロジェクトの設定を置く

`assets/ticket-flow.example.yaml` を `ticket-flow.yaml`（リポジトリの根）に写して書き換える：本線の枝・GitHub に上げる先・チケットの置き場と形・試験のファイルの形・workflow の名前・知らせる検査の命令・重さの上限（weight）。
`.ticket-flow/` と `.worktrees/` は版に入れない（.gitignore に足す）。

## 4. CI を作る（新しいプロジェクトは自動・既にあるなら契約の形に）

```bash
python3 ~/.claude/skills/ticket-flow/scripts/init_ci.py          # 組を見分けて ci/ticket-ci.json・ci/ticket_scope.py・写しの検出 ci/dup_check.py（設定 ci/dup-check.json・台帳 ci/dup-ledger.md）・.github/workflows/ticket-ci.yml を作る
python3 ~/.claude/skills/ticket-flow/scripts/ci.py trial         # お試しのチケット 1 本で、この形が台で通るかを確かめる（本線は動かさない）
```

- 見分けられない組（Python・Node・Go 以外）は、ci/ticket-ci.json の雛形に「試験の形・部品を入れる命令・流す命令（{tests}・{junit}）」を書いて、もう一度 init_ci.py
- 組の定義を直したら init_ci.py で workflow を作り直し、ci.py trial をもう一度（workflow を手で直さない）
- お試しが緑なら、ci/ と .github/workflows/ticket-ci.yml を最初のチケットで本線に入れる
- 既にある workflow を使うなら references/ci-contract.md の形（入口・JUnit の記録・行 ID）に合わせる

## 5. フックを入れる（リポジトリごとに 1 回）

```bash
python3 ~/.claude/skills/ticket-flow/scripts/setup.py install-hooks
```

試験を実装中に変えさせない（Claude Code のフック）・決める人の答えの記録・本線を merge.py 以外で進めさせない（git のフック）。

## 6. CI の台を用意する（PC × リポジトリごとに 1 回）

組ごとにまっさらな Linux の VM を出して捨てる（GitHub の台と同じ形）。道具は Tart（Apple Silicon の Mac・公式のリリースから入れる）。

```bash
# Tart（公式のリリース・版の値と署名を確かめる。Homebrew の cirruslabs の置き場には今は無い）
gh release download -R openai/tart -p 'tart.tar.gz' -p '*checksums.txt' && shasum -a 256 -c *checksums.txt
tar xzf tart.tar.gz && mv tart.app ~/Applications/ && ln -sf ~/Applications/tart.app/Contents/MacOS/tart /opt/homebrew/bin/tart

python3 ~/.claude/skills/ticket-flow/scripts/vm.py plan          # 設定（ticket-flow.yaml の vm:）を確かめる
python3 ~/.claude/skills/ticket-flow/scripts/vm.py build-image   # 元の像を作る（10〜20 分・1 回）
python3 ~/.claude/skills/ticket-flow/scripts/vm.py install-pool  # 待ち受けを launchd で動かす
python3 ~/.claude/skills/ticket-flow/scripts/vm.py status
```

- 登録に使う gh のアカウント（`vm.account`）は、リポジトリの管理の権限が要る（1 回限りの登録の鍵をもらうため）。`gh auth login` で入っていればよく、切り替えなくてよい（台本が鍵だけを借りる）
- workflow の組は `runs-on: [self-hosted, <vm.label>]`。Python・Node は `actions/setup-python`・`actions/setup-node` で版を決める（像の道具の置き場から使われ、毎回取りに行かない）
- 部品の一覧（lockfile・requirements）が大きく変わったら `vm.py build-image` で温め直す（遅くなるだけで、赤にはならない）
- `vm.slots × vm.cpu` は台のコア数まで（16GB・10 コアの Mac で 3 台×3 コア：全体 約 3 分・流れている約 40 秒は CPU をほぼ使い切る）
- PC がスリープしている間は CI が流れない
- 設定の `ci.parallel` は、この置き場で同時に流せる組（job）の数（`vm.slots × 台の Mac の数`）。CI の置き場（回を出すリポジトリ・台の組）が 2 つ以上あるなら `ci.targets` に並べる（`- {name, remote, repo, capacity}`・design.md「CI の置き場と同時の本数」）。置き場ごとに、その remote を `git remote add` し、workflow を本線ごと上げておく

## 7. 担当の定義（共通の決まりの文書を読まずに始める）

担当（書き手・精査の担当・直し手・下絵の係・作る人・レビューの人）は、カード（roles.md）とカードが名指すファイルだけを読む。
決まりの文書（CLAUDE.md・rules）は担当を起こすたびに約 12 万 tokens 入り、毎回の呼び出しで読み直される（design.md「切る段の進め方」の実測）。

- プロジェクトの `.claude/agents/<役>.md` に担当の定義を置き、頭に `omitClaudeMd: true` を書く（Claude Code の担当の定義の鍵。利用者・プロジェクト・手元の CLAUDE.md を読まずに始める。会社の管理の文書は残る）。Agent SDK では `AgentDefinition.omitClaudeMd`
- 本文はカードの型をそのまま置き、`<…>` は起こすときの指示で埋める。道具（tools）は役に要る物だけにする（精査・レビューは読むだけ）
- 限り：`omitClaudeMd` が `~/.claude/rules/` の決まりまで外すかは文書に無い。入れたら 1 つ起こして、最初の呼び出しの文脈の大きさ（約 19 万なら外れていない）で確かめる。外れなければ、読み込まない型（読むだけの担当なら Explore）を使うか、rules をプロジェクトごとに分ける
- プロジェクトに固有の物（作業場所・見る表・紙の置き場・決定ログの道）は ticket-flow.yaml と起こすときの指示で渡し、定義には書かない

## 8. 最後に

`setup.py check` が「全部そろっている」になったら、チケットを始める。
