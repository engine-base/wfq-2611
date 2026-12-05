"""前の形で重ねて始めた葉だけ。全部 done になったら消す（2026-11-24）。

状態に stack_base を持つ葉（前の形で依存の葉の枝に重ねて始めた葉）の移り変わりの扱い。新しく重ねて始める道は無く、欄は読むだけで書かない。
- 自分のコミットは stack_base から下（依存の葉のコミット）を除いて数える（excl・base）
- 重ねた元（stack_on・stack_also の葉）は段の枝に入れる前提（origins）。前提が入ってから 1 本ずつ入る（一斉に入れない・stageq.prereqs）
"""
from __future__ import annotations

import pathlib

from common import Ctx, git


def excl(x: dict | None) -> list[str]:
    """git log・rev-list に足す除き（stack_base から下を数えない）"""
    return [f"^{x['stack_base']}"] if x and x.get("stack_base") else []


def base(c: Ctx, wt: pathlib.Path, x: dict | None) -> str:
    """自分の差分の元：stack_base（無ければ本線との分かれ目）"""
    return (x or {}).get("stack_base") or git(wt, "merge-base", c.mainline, "HEAD")


def diff_from(c: Ctx, x: dict | None) -> str:
    """自分の差分を読む範囲（git diff に渡す）：重ねた葉は stack_base..HEAD、ほかは 本線...HEAD"""
    return f"{x['stack_base']}..HEAD" if x and x.get("stack_base") else f"{c.mainline}...HEAD"


