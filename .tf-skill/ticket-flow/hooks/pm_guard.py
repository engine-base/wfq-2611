#!/usr/bin/env python3
"""フック（PreToolUse：Agent|Task|SendMessage|Edit|Write|MultiEdit・SubagentStop）：PM の進め方を機械で止める。
ticket-flow.yaml のあるプロジェクトの中だけで働く（利用者の設定 ~/.claude/settings.json に setup.py install-hooks が入れる）。
止めるときは終わり方 2（理由がそのまま直し方）。SubagentStop の差し戻しは 1 回だけ（stop_hook_active なら通す）。
数（agents_max・context_cap・context_window）は設定 pm: で変えられる。ほかの数の上限は足さない（R-223）。"""
from __future__ import annotations

import json
import os
import pathlib
import re
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))

DEFAULTS = {"agents_max": 50, "context_cap": 60, "context_window": 1_000_000}
RULE_DOCS = re.compile(r"CLAUDE\.md|\.claude/rules|HANDOFF\.md|AGENTS\.md")
SQUEEZE = re.compile(r"[1一] ?(人|組)に(まとめ|積)(?!ない|ず)|\d+ ?組に(絞|まとめ)(?!らない|ない|ず)|max-parallel(?! ?を(付け|書か)ない)")
HALT = re.compile(r"スキル[^\n。]{0,30}(?:待ち|待って|待つ|が入るまで|ができるまで|を入れるまで)(?![^\n。]{0,30}(?:止めない|待たない|止めず|待たず))")
TICKET_ID = re.compile(r"\b[A-Z][A-Z0-9]*-\d+\b")
STALE = 12 * 3600


def state_file(ev: dict) -> pathlib.Path:
    d = pathlib.Path(os.environ.get("TF_PM_STATE") or pathlib.Path.home() / ".claude" / "ticket-flow-state")
    d.mkdir(parents=True, exist_ok=True)
    return d / f"agents-{ev.get('session_id') or 'none'}.json"


def running(ev: dict, add: int = 0) -> int:
    """動いている担当の数（起こした時刻の並び）。add=1 で 1 つ足し、-1 で古い方から 1 つ消す"""
    f = state_file(ev)
    now = time.time()
    xs = [t for t in (json.loads(f.read_text()) if f.is_file() else []) if now - t < STALE]
    xs = xs + [now] if add > 0 else (xs[1:] if add < 0 else xs)
    f.write_text(json.dumps(xs))
    return len(xs)


def context_pct(ev: dict, window: int) -> float:
    """transcript の最後の usage から、PM の文脈の割合を出す（末尾 4MB だけ読む）"""
    p = pathlib.Path(ev.get("transcript_path") or "")
    if not p.is_file():
        return 0.0
    with p.open("rb") as fh:
        fh.seek(max(0, p.stat().st_size - 4_000_000))
        lines = fh.read().decode("utf-8", "replace").splitlines()
    for line in reversed(lines):
        try:
            u = (json.loads(line).get("message") or {}).get("usage")
        except (ValueError, AttributeError):
            continue
        if isinstance(u, dict) and "input_tokens" in u:
            used = u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0)
            return 100.0 * used / window
    return 0.0


def written(ti: dict) -> str:
    return "\n".join([ti.get("content") or "", ti.get("new_string") or ""] + [e.get("new_string") or "" for e in ti.get("edits") or []])


def on_agent(ev: dict, ti: dict, pm: dict) -> str | None:
    if ev.get("agent_id"):
        return "担当は自分では担当を起こさない（R-087・R-172）。決められない物は結果のファイルに書き、PM に 1 行で上げて終わる"
    prompt = ti.get("prompt") or ""
    if (ti.get("model") or "opus") != "opus":
        return f"担当は全部 Opus で起こす（R-171・R-186）。model「{ti.get('model')}」を外すか opus にして起こし直す"
    m = RULE_DOCS.search(prompt)
    if m:
        return (f"担当への指示に決まりの文書（{m.group(0)}）を読ませる道がある（R-222）。カード（roles.md）とカードが名指すファイルだけを渡す。"
                "決まりは機械が止める。要る中身はチケットか指摘のファイルに書いて、その道を渡す")
    if "ticket-flow の直し手" in prompt:
        own = re.search(r"受け持ち([^。\n]*)", prompt)
        ids = sorted(set(TICKET_ID.findall(own.group(1) if own else "")))
        if len(ids) > 1:
            return (f"直し手 1 人に葉を {len(ids)} 本積んでいる（{', '.join(ids)}・R-224）。赤の元ごと（葉ごと）に直し手を分け、"
                    "同じ返事の中で全部同時に起こす")
    pct = context_pct(ev, int(pm["context_window"]))
    if pct > float(pm["context_cap"]):
        return (f"PM の文脈が {pct:.0f}%（上限 {pm['context_cap']}%・R-222）。新しい担当は起こさない。HANDOFF.md の一番上を書き直して交代する"
                "（新しい PM が読むのは INDEX・SKILL.md・roles.md の PM のカード・HANDOFF の一番上だけ）")
    n = running(ev)
    if n >= int(pm["agents_max"]):
        return (f"同時の担当が {n}（上限 {pm['agents_max']}・R-194）。終わりの知らせを待つか、同じ段の葉を 1 担当にまとめる。"
                "待つ間は担当の要らない仕事を進める")
    running(ev, +1)
    return None


DISPATCH = re.compile(r"\bgh\s+workflow\s+run\b|\bgh\s+api\b[^\n]*/dispatches\b")


def hand_dispatch(ev: dict, cmd: str, cfg: dict) -> str | None:
    """手の台本で CI の台へ直に出す（gh workflow run・dispatches・CI の置き場の remote への git push）のを止める（段を飛ばせた元・2026-12-05 代表・
    R-245）。スキルの命令（cut-review --check --wait・merge.py --queue）の中の subprocess はこの道具を通らないので止まらない。
    命令が台本（.sh・.py）を流すなら、その台本の中身も見る"""
    remotes = {str(t.get("remote")) for t in (cfg.get("ci") or {}).get("targets") or [] if t.get("remote")} - {str(cfg.get("remote") or "origin")}
    push = re.compile(r"\bgit\s+push\s+(?:-\S+\s+)*(" + "|".join(map(re.escape, sorted(remotes))) + r")\b") if remotes else None
    texts = [cmd]
    for tok in re.findall(r"[\w./~-]+\.(?:sh|py)\b", cmd):
        p = pathlib.Path(os.path.expanduser(tok))
        p = p if p.is_absolute() else pathlib.Path(ev.get("cwd") or ".") / p
        if p.is_file() and "skills/ticket-flow" not in str(p.resolve()):
            texts.append(p.read_text(encoding="utf-8", errors="replace"))
    for t in texts:
        m = DISPATCH.search(t) or (push.search(t) if push else None)
        if m:
            return (f"CI の台へ手で直に出さない（「{m.group(0)}」・R-245）。台の --check は flow.py cut-review --check --wait、段の回は merge.py --queue が出す"
                    "（関門と記録を通る道だけ）。足りない口があれば PM に 1 行（スキルの直し）")
    return None


def on_pre(ev: dict, pm: dict, cfg: dict | None = None) -> str | None:
    tool, ti = ev.get("tool_name"), ev.get("tool_input") or {}
    if tool == "Bash":
        cmd = str(ti.get("command") or "")
        rx = next((r for r in (cfg or {}).get("local_heavy") or [] if re.search(str(r), cmd)), None)
        if rx and not os.environ.get("GITHUB_ACTIONS"):   # 手元で重い確かめを流さない（PM も担当も・段の CI か台に任せる・R-250）
            return (f"この台で重い確かめを流さない（「{rx}」に当たる・R-250）。手元は整形と変えたファイルの軽い検査だけ。"
                    "型・試験・組み立ては段の CI（merge.py --queue）か台（cut-review --check --wait）が流す")
        return hand_dispatch(ev, cmd, cfg or {})
    if tool in ("Agent", "Task"):
        return on_agent(ev, ti, pm)
    if tool == "SendMessage" and not ev.get("agent_id") and re.match(r"^a[0-9a-f]{6,}", str(ti.get("to") or "")):
        return ("動いている担当に次の仕事を送らない（R-012・R-214）。担当は 1 つの仕事で使い切る。次の仕事は新しい担当を起こし、"
                "前の担当の結果のファイルの道を渡す")
    if tool in ("Edit", "Write", "MultiEdit"):
        fp, text = str(ti.get("file_path") or ""), written(ti)
        if "/.github/workflows/" in fp and "max-parallel" in text:
            return "workflow に max-parallel を書かない（R-223）。同時の数は台の空き（GitHub のプランの上限・ci.parallel）に任せる"
        if fp.endswith("HANDOFF.md") or "/.ticket-flow/" in fp:
            h = HALT.search(text)
            if h:
                return (f"スキルの直しを待って流れを止めない（「{h.group(0)}」・R-006・2026-12-04 代表）。スキルの直しは別のセッションで写しに作り、"
                        "入るまでは PM が機械の足りない所を自分の指示で補って、作る段・段の枝・範囲の回・全部の回・人の確認・統合・STG・本線を流し続ける")
            m = SQUEEZE.search(text)
            if m:
                return (f"決まりに無い絞り（「{m.group(0)}」）を書かない（R-223）。同時の数は台の空きと決まり（R-194 の 50・R-218 の書き手 1〜2 本）だけ。"
                        "赤は元ごと（葉ごと）に分けて同時に直す（R-224）")
    return None


def on_stop(ev: dict) -> dict | None:
    msg = (ev.get("last_assistant_message") or "").strip()
    lines = [x for x in msg.splitlines() if x.strip()]
    if not ev.get("stop_hook_active") and (len(lines) > 1 or len(msg) > 300):
        return {"decision": "block", "reason": "PM への報告は 1 行（R-214・R-222）。中身は結果のファイルに書き、"
                "「終わった・結果のファイル・決められなかった物」だけを 1 行で返し直す"}
    running(ev, -1)
    return None


WAITING = re.compile(r"答え待ち|答えを待|決めてほしい|決めてください|お決めください|ご判断ください|判断を待")
AWAY = re.compile(r"寝る|寝ます|おやすみ|席を外|離れ|外出|出かけ")


def _turn(ev: dict) -> tuple[list[str], list[str]]:
    """transcript の末尾から、今の回（最後の人の文の後）に使った道具の名前と、人の文の並び（新しい順に 5 つ）"""
    p = pathlib.Path(ev.get("transcript_path") or "")
    if not p.is_file():
        return [], []
    with p.open("rb") as f:
        f.seek(max(0, p.stat().st_size - 4_000_000))
        lines = f.read().decode("utf-8", "replace").splitlines()
    tools, users = [], []
    for ln in reversed(lines):
        try:
            e = json.loads(ln)
        except ValueError:
            continue
        content = (e.get("message") or {}).get("content")
        parts = content if isinstance(content, list) else [{"type": "text", "text": content}] if isinstance(content, str) else []
        if e.get("type") == "user" and not any(x.get("type") == "tool_result" for x in parts if isinstance(x, dict)):
            users.append(" ".join(str(x.get("text") or "") for x in parts if isinstance(x, dict)))
            if len(users) >= 5:
                break
        elif e.get("type") == "assistant" and not users:
            tools += [x.get("name") or "" for x in parts if isinstance(x, dict) and x.get("type") == "tool_use"]
    return tools, users


def idle_stop(ev: dict) -> dict | None:
    """始められるのに誰も動いていない仕事があり、同時の担当の上限に空きがあれば止まらせない（R-242・scripts/idle.py）。
    担当を起こしたことのあるセッション（PM・担当の数の記録がある）だけ（作る人・別の用のセッションは止めない）"""
    if not state_file(ev).is_file():
        return None
    try:
        from common import Ctx  # noqa: PLC0415
        import idle  # noqa: PLC0415
        c = Ctx(ev.get("cwd") or ".")
        items = idle.startable(c)
    except Exception:  # noqa: BLE001  数えられないときは止めない（PM の手を塞がない）
        return None
    pm = {**DEFAULTS, **(c.cfg.get("pm") or {})}
    cap = int(pm["agents_max"])
    now = running(ev)
    if not items or now >= cap:
        return None
    pct = context_pct(ev, int(pm["context_window"]))
    if pct > float(pm["context_cap"]):             # 担当を起こせない PM（R-222）には余りの一覧を出さず、交代を 1 回だけ言う
        told = state_file(ev).with_suffix(".handoff")
        if told.is_file():
            return None
        told.write_text(str(time.time()))
        return {"decision": "block", "reason": f"PM の文脈が {pct:.0f}%（上限 {pm['context_cap']}%・R-222）で担当を起こせない。始められる仕事がある（"
                + " ／ ".join(items) + "）。HANDOFF.md の一番上に書き、次の PM に替わって起こしてもらう（この知らせは 1 回だけ）"}
    return {"decision": "block", "reason": f"止まらない：始められるのに誰も動いていない仕事がある（動いている担当 {now}／上限 {cap}・R-242）："
            + " ／ ".join(items) + "。空きの数まで担当を同時に起こしてから止まる（roles.md のカードをそのまま使う）"}


def on_pm_stop(ev: dict) -> dict | None:
    """PM の返事に「答え待ち・決めてほしい」があるのに、同じ回に問い合わせ（AskUserQuestion）を出していなければ止める（決める人に届かない・
    2026-12-04 K-1451 で 20 分止まった・R-233）。決める人が寝る・席を外すと言った後は文で聞いて待たずに進める（R-190）ので止めない"""
    msg = ev.get("last_assistant_message") or ""
    if ev.get("stop_hook_active") or not state_file(ev).is_file():   # 担当を起こしたことのあるセッション（PM）だけ（作る人・別の用のセッションの説明の字で止めない）
        return None
    if not WAITING.search(msg):
        return idle_stop(ev)
    tools, users = _turn(ev)
    if "AskUserQuestion" in tools or any(AWAY.search(u) for u in users):
        return None
    return {"decision": "block", "reason": "返事に決める人の答え待ちを書いたのに、問い合わせ（AskUserQuestion）を出していない（文だけでは決める人に届かない・R-233）。"
            "問い 1 つずつを問い合わせの画面で出す（実例と勧めつき・R-189）か、PM が決めてよい進め方なら決めて報告に 1 行（R-104）"}


def main() -> int:
    try:
        ev = json.load(sys.stdin)
    except ValueError:
        return 0
    try:
        from common import Ctx  # noqa: PLC0415
        cfg = Ctx(ev.get("cwd") or ".").cfg
    except Exception:  # noqa: BLE001  ticket-flow のプロジェクトの外では何もしない
        return 0
    pm = {**DEFAULTS, **(cfg.get("pm") or {})}
    if ev.get("hook_event_name") in ("SubagentStop", "Stop"):
        out = on_stop(ev) if ev["hook_event_name"] == "SubagentStop" else on_pm_stop(ev)
        if out:
            print(json.dumps(out, ensure_ascii=False))
        return 0
    why = on_pre(ev, pm, cfg)
    if why:
        print(why, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
