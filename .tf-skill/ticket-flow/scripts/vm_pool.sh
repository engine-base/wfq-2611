#!/usr/bin/env bash
# CI の組を、組ごとに使い捨ての Linux の VM（Tart）で流す待ち受け（GitHub の台と同じ形：組ごとにまっさらな機械を出して捨てる）。
#   vm_pool.sh <owner/repo> <ラベル> <元の像> <台数> <登録に使う gh のアカウント>
# 1 枠ごとに：元の像を複製 → 起こす → docker を待つ → GitHub の 1 回限りの登録（JIT）で runner を 1 組だけ動かす → VM ごと消す、を繰り返す。
# 登録の鍵は画面にもファイルにも出さず、VM へ標準入力で渡す。launchd から動かす（setup.py install-vm-pool）。
set -uo pipefail
repo=$1; label=$2; golden=$3; slots=$4; account=$5
log() { echo "$(date '+%F %T') $*"; }
labelhash=$(( $(printf '%s' "$repo-$label" | cksum | cut -d' ' -f1) % 256 ))   # 名札の真ん中（リポジトリと印ごとに変える）
pre="tf-job-$(echo "$repo" | tr '/' '-' | tr '[:upper:]' '[:lower:]')-$label"   # VM と登録の名前（repo を入れて別プロジェクトとぶつけない）
# 前に落ちた回の VM を片付ける
for v in $(tart list 2>/dev/null | awk -v p="$pre-" 'index($2,p)==1{print $2}'); do tart stop "$v" >/dev/null 2>&1; tart delete "$v" >/dev/null 2>&1; log "残っていた VM を消した：$v"; done
# 前に止めた回の登録（待ち受けのまま VM を止めると offline で残る）を消す
GH_TOKEN=$(gh auth token -u "$account" 2>/dev/null) gh api "repos/$repo/actions/runners?per_page=100" \
  --jq ".runners[]|select(.status==\"offline\" and (.name|startswith(\"$pre-\")))|.id" 2>/dev/null | while read -r id; do
  GH_TOKEN=$(gh auth token -u "$account" 2>/dev/null) gh api -X DELETE "repos/$repo/actions/runners/$id" >/dev/null 2>&1 && log "残っていた登録を消した：$id"
done
one() (   # 1 組を流す（別のシェル：終わったら必ず VM を消す）
  vm="$pre-$1-$(date +%s)"
  trap 'tart stop "$vm" >/dev/null 2>&1; tart delete "$vm" >/dev/null 2>&1' EXIT   # 複製の前に置く（途中で失敗しても残さない）
  tart clone "$golden" "$vm" || { log "★ 複製に失敗：$vm"; sleep 10; exit 0; }
  # 名札（MAC）は枠ごとに固定する：使い捨てのたびに新しい名札だと、Mac の DHCP の番号（約 253 個・貸し出し 1 日）が 1 日で尽きる。
  # 同じ枠の VM は前の VM が消えてから作るので、同じ番号を使い回せる（Tart FAQ の DHCP の項・K-173 の後に見つけた）
  tart set "$vm" --mac "$(printf '7e:7f:%02x:%02x:00:%02x' "$labelhash" "$(( ${1%%-*} ))" 1)" || { log "★ 名札を付けられない：$vm"; exit 0; }
  t0=$(date +%s)
  # TF_VM_BRIDGE=<口>（例 en1）：箱を家のルーターに直につなぐ（台の Mac の通信を見張る道具＝VPN や Cato などを通さない）。空なら台の NAT
  tart run --no-graphics ${TF_VM_BRIDGE:+--net-bridged="$TF_VM_BRIDGE"} --root-disk-opts="caching=cached,sync=none" "$vm" >/dev/null 2>&1 & vmpid=$!   # 使い捨てなので確定を待たない（待つと DB の書き込みが 48 倍遅い）
  for _ in $(seq 1 120); do tart exec "$vm" sudo -u runner docker info >/dev/null 2>&1 && break; sleep 1; done
  tart exec "$vm" sudo -u runner docker info >/dev/null 2>&1 || { log "★ $vm の docker が動かない"; exit 0; }
  # 自動の更新を止める：起動の数分後に unattended-upgrade が動くと、VM の中の受け口（tart-guest-agent）を入れ直し、
  # その下で動いている runner と組が SIGTERM（exit 143）で落ちて、この枠が止まったままになる（2026-11-13 に 2 回・長い組ほど当たる）
  tart exec "$vm" sudo bash -c 'systemctl stop apt-daily.timer apt-daily-upgrade.timer apt-daily.service apt-daily-upgrade.service unattended-upgrades.service packagekit.service; systemctl mask apt-daily.service apt-daily-upgrade.service unattended-upgrades.service packagekit.service; if ! swapon --show | grep -q .; then fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile; fi' >/dev/null 2>&1 \
    || log "★ $vm の下ごしらえ（自動の更新を止める・予備の記憶を足す）が通らない（組の途中で落ちるかもしれない）"
  tok=$(gh auth token -u "$account" 2>/dev/null) || { log "★ gh のアカウント $account の鍵が無い"; sleep 30; exit 0; }
  jit=$(GH_TOKEN="$tok" gh api -X POST "repos/$repo/actions/runners/generate-jitconfig" -f name="$vm" -F runner_group_id=1 \
        -f "labels[]=self-hosted" -f "labels[]=$label" -f work_folder=/home/runner/work --jq .encoded_jit_config 2>/dev/null)
  unset tok
  [ -n "$jit" ] || { log "★ 1 回限りの登録をもらえない（$account に管理の権限が要る）"; sleep 30; exit 0; }
  log "$vm 待ち受け（起動 $(( $(date +%s)-t0 )) 秒）"
  printf '%s\n' "$jit" | tart exec -i "$vm" sudo -u runner bash -c 'read -r c; cd ~/actions-runner && ./run.sh --jitconfig "$c"' 2>&1 | grep -E "Running job|completed with result" | sed "s/^/  $vm /" &
  run=$!
  unset jit
  # 見張り：runner が居なくなったのに上の命令が戻らない（受け口が入れ直された等）なら、VM を止めて枠を空ける（止まったままの枠を作らない）
  miss=0
  while kill -0 "$run" 2>/dev/null; do
    sleep 20
    kill -0 "$run" 2>/dev/null || break
    # 確かめの命令そのものが固まることがある（受け口が落ちた瞬間に出していた問い合わせは戻らない・2026-11-13）。15 秒で切って「居ない」に数える
    tart exec "$vm" pgrep -f "Runner.Listener" >/dev/null 2>&1 & probe=$!
    ( sleep 15; kill "$probe" 2>/dev/null ) >/dev/null 2>&1 & killer=$!
    if wait "$probe" 2>/dev/null; then miss=0; else miss=$((miss+1)); fi
    kill "$killer" 2>/dev/null; wait "$killer" 2>/dev/null
    if [ "$miss" -ge 3 ]; then
      log "★ $vm の runner が居ない（1 分）。VM を止めて枠を空ける"
      tart stop "$vm" >/dev/null 2>&1 & stopper=$!
      ( sleep 20; kill "$stopper" "$vmpid" 2>/dev/null ) >/dev/null 2>&1 &   # 止める命令も固まるなら、この枠が起こした VM のプロセスを番号で止める
      wait "$stopper" 2>/dev/null
      kill $(jobs -p) 2>/dev/null   # この枠が出した命令（VM に張り付いたままの問い合わせ）を番号で放す。ほかの枠・ほかのプロセスには触らない
      stuck=1
      break
    fi
  done
  [ "${stuck:-0}" = 1 ] || wait "$run" 2>/dev/null
  log "$vm 終わり（$(( $(date +%s)-t0 )) 秒）"
)
slot() { local n=0; while :; do n=$((n+1)); one "$1-$n"; done; }
log "待ち受けを始める：$repo ラベル $label 元の像 $golden 台数 $slots"
for i in $(seq 1 "$slots"); do slot "$i" & sleep 2; done
wait
