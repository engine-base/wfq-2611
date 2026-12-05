#!/usr/bin/env python3
"""切る段の係が、コミットの後・精査の前に流す自己検査（PM・2026-12-02）。

flow.py cut-review が記録の前に流す機械の検査（登録先・形・版の段の形・手順・範囲・前からの試験・試験の準備・
依存で結ばれていない葉との重なり）を、記録せずに同じ物だけ流す。赤があれば 1 を返す。

使い方（作業場所の根で・先に c/v1.0.4 を自分の枝に取り込んでおく。重なりはほかの係の葉と比べるため）:
  python3 .ticket-flow/tools/cut_precheck.py --cut <自分の切る段の枝> K-1234 K-1235 ...
"""
from __future__ import annotations

import argparse
import os
import sys

SKILL = os.path.expanduser("~/.claude/skills/ticket-flow/scripts")
sys.path.insert(0, SKILL)

import cutcheck  # noqa: E402
import fixflow  # noqa: E402
import flow  # noqa: E402
import re  # noqa: E402

# 係の枝（c/v1.0.4-a など）は版の段 c/v1.0.4 の一部として見る（版の段の形の検査だけ・中身は係の枝から読む）
_is_version = fixflow.is_version
fixflow.is_version = lambda c, stage: _is_version(c, re.sub(r"-[a-z]+$", "", stage))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cut", required=True)
    ap.add_argument("ids", nargs="+")
    a = ap.parse_args()
    c = flow.Ctx(".")
    bad = 0
    for tid in a.ids:
        try:
            cutcheck.run_all(c, tid, a.cut)
            md, t = cutcheck.ticket_at(c, tid, a.cut)
            cutcheck.check_hotspots(c, tid, a.cut, md, t)
            print(f"OK  {tid}")
        except Exception as e:  # FlowError ほか：赤の文をそのまま出す
            bad += 1
            print(f"RED {tid}: {e}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
