#!/usr/bin/env python3
"""フック（PreToolUse・Edit|Write|MultiEdit|NotebookEdit）：作る段から先（build・verify・merge）のチケットの
作業場所では、試験のファイルを書き換えさせない（軸 A1）。
設定 test_registries の登録先（試験の形をした 1 行足す台帳）は鍵の外（試験の確かめ方ではないため）。試験が誤りなら書く段に戻す（flow.py advance <ID> write --note）。
止めるときは終わり方 2（Claude Code が理由を AI に返す）。設定が無い所・チケットの作業場所の外では何もしない。"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))


def main() -> int:
    try:
        ev = json.load(sys.stdin)
    except ValueError:
        return 0
    ti = ev.get("tool_input") or {}
    fp = ti.get("file_path") or ti.get("notebook_path")
    if not fp:
        return 0
    path = pathlib.Path(fp)
    if not path.is_absolute():
        path = pathlib.Path(ev.get("cwd") or ".") / path
    try:
        from common import Ctx, FlowError, path_hits  # noqa: PLC0415
        c = Ctx(path.parent if path.parent.exists() else ev.get("cwd") or ".")
    except Exception:
        return 0
    for tid, x in c.load().get("tickets", {}).items():
        wt = pathlib.Path(x.get("worktree", ""))
        try:
            rel = path.resolve().relative_to(wt.resolve())
        except ValueError:
            continue
        if x.get("stage") in ("build", "verify", "merge") and c.frozen_test(str(rel)):   # 試験の形の登録先（test_registries）は鍵の外
            try:   # チケットが changes: に実装の対象として書いた物（名前が試験の形の検査の台本など）は書き換えてよい
                if any(path_hits(str(rel), ch) for ch in (c.ticket(tid, wt).get("changes") or [])):
                    continue
            except Exception:  # noqa: BLE001
                pass
            print(f"{tid} は作る段より先（{x['stage']}）：試験 {rel} は書き換えない（軸 A1）。"
                  f"試験が誤りなら flow.py advance {tid} write --note '<理由>' で書く段に戻し、精査を 1 回通す", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
