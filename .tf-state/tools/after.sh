#!/bin/bash
# 先の仕事（PID）が終わってから命令を流す（2026-11-22・PM）。使い方：.ticket-flow/tools/after.sh <PID> <命令>...
# 例：after.sh 49657 .ticket-flow/tools/ci_batch.sh -n 2 K-421   （手元の検査が同時に 3 本以上にならないよう、束をつなぐ）
cd "$(dirname "$0")/../.."
pid=$1; shift
while kill -0 "$pid" 2>/dev/null; do sleep 20; done
exec "$@"
