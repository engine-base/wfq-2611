#!/usr/bin/env python3
"""切る段の枝（c/*）への持ち主の無い変更を、コミットの時点で止める（git の reference-transaction フック mainline_guard.sh から・2026-12-04 PM7）。

前は、本線に在るチケットの md（例 11_tickets/K-444.md）をどの葉の changes: にも書かずに切る段の枝へコミットでき、版のほかの全部の葉の
cut-review の記録が止まった（関門の check_landed_md は枝の全体を見る・v1.0.4 で 4 本が 15 分）。同じ決まり（関門の一覧 gate.py の COMMIT＝check_landed_md）を、
枝を進める時点で流し、コミットした人のところで止める（直すコミット＝運ぶ葉の changes: に書くか本線の版に戻す、は通る）。

  python3 cut_guard.py <ref> <new>   赤なら終わり方 1（理由がそのまま直し方）
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import Ctx, FlowError  # noqa: E402


def main() -> int:
    ref, new = sys.argv[1:3]
    try:
        c = Ctx(pathlib.Path(".").resolve())
        import cutstage  # noqa: PLC0415
        from common import git  # noqa: PLC0415
        name = ref[2:] if ref.startswith("c/") else ref
        base = cutstage.lane_base(c, name)
        parts = name.split("-")
        if base != name and not git(c.root, "rev-parse", "-q", "--verify", f"refs/heads/c/{base}", check=False) and any(
                git(c.root, "rev-parse", "-q", "--verify", f"refs/heads/c/{'-'.join(parts[:i])}", check=False) for i in range(1, len(parts) - 1)):
            raise FlowError(f"係の枝 {ref} の名前に - が 2 つ以上ある（版の名前 {base} がずれる）。係の枝は c/<版>-<名前> で、<名前> は英小文字と数字だけ")
        if (c.cfg.get("cut") or {}).get("lanes") and cutstage.lane_base(c, name) == name:
            raise FlowError(f"切る段の枝 {ref} に直にコミットしない（共有の作業場所でも）。自分の係の枝 {ref}-<名前>（最新の {ref} から切る）と"
                            f"自分の作業場所で書く。{ref} へは merge.py --queue が来た順に今の先頭に合わせ直して入れる（R-243）")
        import gate  # noqa: PLC0415
        gate.commit_guard(c, new)
    except FlowError as e:
        print(f"止めた — {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
