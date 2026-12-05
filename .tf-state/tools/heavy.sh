#!/bin/bash
# 重い手元の検査（playwright・next build・tsc・vitest の全体・cut の smoke・使い捨て DB の試験）を、この Mac で同時に N 本までにする錠（2026-11-20・PM）。
# 2026-11-20 18:10：作る担当が 19 人になり 1 本ずつでは順番待ちが 10 本を超えたので、N（既定 3・HEAVY_SLOTS で変える）本まで同時に。
# 終わらない物（next dev・next start・サーバーの立ち上げ）と ci.py ticket・web は包まない（錠を握ったまま他を止めるため）。
set -euo pipefail
# 2026-11-22：ci.py ticket --preflight（手元で全部の組を流す・出さない）は重いので錠で包む
case " $* " in
  *"--preflight"*) ;;
  *"ci.py ticket "*|*"ci.py web "*) echo "heavy.sh：ci.py ticket・ci.py web は包まない（錠なしで直に流す）" >&2; exit 2;;
  *"next dev"*|*"next start"*|*"start-api"*|*"serve "*) echo "heavy.sh：サーバー（終わらない物）は包まない。錠なしで立て、使い終えたら PID で止める" >&2; exit 2;;
esac
DIR="$(cd "$(dirname "$0")/.." && pwd)"
exec python3 - "$DIR" "${HEAVY_SLOTS:-3}" "$@" <<'PY'
import fcntl, os, sys, time, subprocess
d, n, cmd = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
paths = [os.path.join(d, "heavy.lock")] + [os.path.join(d, f"heavy.lock.{i}") for i in range(1, n)]
t0 = time.time(); said = False; fd = None
while fd is None:
    for p in paths:
        f = os.open(p, os.O_CREAT | os.O_RDWR, 0o644)
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); fd = f; break
        except BlockingIOError:
            os.close(f)
    if fd is None:
        if not said:
            print(f"重い検査の順番待ち（{n} 本とも使用中）", file=sys.stderr, flush=True); said = True
        time.sleep(5)
if said: print(f"順番が来た（{int(time.time()-t0)} 秒待った）", file=sys.stderr, flush=True)
os.ftruncate(fd, 0); os.write(fd, f"{os.getpid()} {' '.join(cmd)[:200]}\n".encode())
sys.exit(subprocess.call(cmd))
PY
