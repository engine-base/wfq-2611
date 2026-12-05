- 2026-11-12 K-172：知らせる検査に {ticket}（そのチケットの .md）が無く、分類の型の検査を全部のチケットに当てた（設定 notices.write）。直す：run_notices に {ticket} を足す
- 2026-11-12 K-172：行 ID を試験の名前の - のままでしか探さず、Python の試験（名前に - を使えない）を判定できなかった。直した：_ でも当てる（契約 ci-contract.md にも書く）
- 2026-11-12 K-172：workflow の書き方の誤り（組の env に runner.temp）が GitHub に出すまで分からなかった。setup.py check と知らせる検査に actionlint を足す候補

## 2026-11-12 K-172：レビュー（Q）の報告を verify → build で記録しない道がある
- 起きたこと：Q が差し戻したとき、PM が `advance K-172 build --note` を --report なしで流せた。Q は状態に残らず、後で verify → merge に報告を付けたら記録の時刻が今になり、「Q の後に直した」と認められず止まった。
- その場の対処：state.json の Q.at を Q.md の更新時刻（13:25:03）に手で正した（理由を note に）。
- 直し方の案（決める人に出す）：verify → build は、Q がまだ記録されていなければ --report を必須にする。

## 2026-11-12 K-172：取り込みの段（merge）から戻る道が無い
- 起きたこと：merge.py が「主の作業場所に変更がある」で止まり、その変更（ticket-flow の設定）を枝に入れたら木が変わった。CI を流し直したいが ci.py は build／verify でしか流さず、merge から戻る命令も無い。
- その場の対処：state.json に merge → verify の履歴を手で足し、段を verify に戻した。
- 直し方の案：BACK に merge → verify を足す（--note 必須）。あわせて start の時点で主の作業場所が空かを見る。
- 2026-11-12 直した：BACK に merge → verify（--note 必須）・verify → build は Q を記録していなければ --report 必須・vm.py（試験 17〜21）

## 2026-11-12 K-173：組ごとの Linux VM（Tart）は、そのままでは Mac の runner の約 2.7 倍遅い（827 秒 対 約 300 秒）
- 毎回の準備：pnpm install 110 秒・setup-python 161 秒・venv 66 秒（元の像に入れていない）
- 計算：G12 34 秒（Mac 5 秒）・G33 48 秒（Mac 8 秒）。VM 3 台×4 コア＋Docker Desktop 6 コアで 10 コアを取り合っている疑い。未確定
- 待ち受け（launchd com.ticketflow.vmpool.kaname）は止めた。plist は ~/Library/LaunchAgents に残っている

## 2026-11-12 直したこと（スキルの試験 21 本・全部緑）
- レビューの差し戻し：verify → build は、Q がまだ記録されていなければ --report 必須（試験 17）
- 取り込みの段から戻る：merge → verify（--note 必須）（試験 18）
- CI の台：vm.py（元の像・待ち受け・status）と vm_pool.sh。遅さの 3 つの原因（ディスクの確定・道具の準備・コアの取り合い）を直した（試験 20）。3 台×3 コアで約 3 分
- 未：精査・レビューの役（code-reviewer）は報告のファイルを書けないことがある → PM が返答を写す。役の指示を「返答の 1 行目に判定」に寄せるかは次に決める

## 2026-11-12 Mac の DHCP の番号が尽きかけた（その日に 140 個／約 253 個）
- 原因：使い捨ての VM ごとに新しい MAC → bootpd が新しい番号を貸す（貸し出し 1 日）。Tart FAQ に同じ注意
- 直した：vm_pool.sh で枠ごとに MAC を固定（tart set --mac）。止めた VM の次も同じ番号（192.168.64.142）を確かめた。システムの設定は変えていない
- 調べもの（2026-11-12）：VM の待ち受けは runscaler／gha-outrunner（GitHub 公式 actions/scaleset の上）に置き換えられる。像は Packer の tart の部品。範囲の決め方は vitest related・jest --changedSince・Playwright --only-changed

## 2026-11-12 見本のプロジェクト（engine-base/tf-sample-python・tf-sample-node・非公開）で、新しいプロジェクトの始め方を最初から最後まで確かめた
- 手順：見本の土台 → install-hooks → init_ci.py → vm.py install-pool → setup.py check → ci.py trial --adopt → チケット K-1（書く → 精査 → 作る → CI → レビュー → 取り込み）
- 結果：お試しの CI は 2 つとも 1 回で緑（88・79 秒）。K-1 のチケットの CI も 1 回で緑（85・131 秒）。K-1 は各 4 分・戻り 0 回
- 途中で見つけて直した穴（どれも Kaname だけでは出なかった）：お試しが未コミットの CI のファイルを持ち込めない・待ち受けの命令が今の gh のアカウントに権限の無いリポジトリを見つけられない・setup.py check が 1 行の入口を読めない・gh のアカウントの使い分け（github_account）・お試しが緑なら本線に入れる（--adopt）
