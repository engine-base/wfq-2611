#!/usr/bin/env python3
"""フック（PostToolUse・AskUserQuestion）：決める人への問い合わせと答えを記録する（追記だけ）。
置き場は設定 answers（既定 .ticket-flow/answers.jsonl）。記録の番号（answer=…）を AI に返し、決定の記録に書かせる。"""
import hashlib
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))


def main() -> int:
    try:
        ev = json.load(sys.stdin)
    except ValueError:
        return 0
    try:
        from common import Ctx, now  # noqa: PLC0415
        c = Ctx(ev.get("cwd") or ".")
    except Exception:
        return 0
    out = c.root / (c.cfg.get("answers") or ".ticket-flow/answers.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)
    resp = ev.get("tool_response") or {}
    rec = {"at": now(), "tool": ev.get("tool_name"), "session": ev.get("session_id"),
           "questions": [q.get("question") for q in (ev.get("tool_input") or {}).get("questions", [])],
           "answers": resp.get("answers", resp)}
    rec["id"] = hashlib.sha1(json.dumps(rec, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]
    with open(out, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    msg = f"決める人の答えを記録した：answer={rec['id']}（{out}）。決定を記録するときは answer={rec['id']} を書く"
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": msg}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
