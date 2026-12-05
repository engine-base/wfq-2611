"""PM を呼ぶ唯一の口（references/design.md「止まったら PM を呼ぶ」）。PM は見回らない。

  flow.py wait     呼ばれるまで待つ（PM はいつも後ろで動かしておく。終わったら＝呼ばれた。中身を読んで動き、また流す）
  flow.py wait --stage <段>   段リーダーが待つ：その段あての呼び出し（ぶつかりの直し・取り込みの知らせ）だけ（PM の wait にも全部出る）

- 呼ぶ（raise_call）：鍵は「止まりの種類＋葉＋訳」。同じ種類と葉で訳が変わらなければ呼ばない。同じ止まりが ci.call_repeat 回
  （既定 5）続いたら 1 回だけ「続いている」と呼ぶ。控え（pm-call.jsonl）に 1 行足し、待っている wait を管（pm-call.fifo）で起こす
- 待つ（wait）：読んでいない呼び出しがあれば出して終わる。無ければ管が書かれるまで眠り、その間 ci.watch_min ごと（既定 5 分）に
  見張る：始められる葉・レビューを始められる葉・本線が ci.mainline_call_min 分（既定 120）進んでいないか（見張りは呼び出しで知らせる）
"""
from __future__ import annotations

import errno
import fcntl
import json
import os
import pathlib
import select
import time

from common import Ctx


def _paths(c: Ctx, to: str = "") -> tuple[pathlib.Path, pathlib.Path, pathlib.Path]:
    """控え（全部の呼び出し・1 つ）と、聞き手ごとの管と読んだ印（PM は to なし・段リーダーは段の名前）"""
    d = c.state_path.parent
    sfx = "." + to.replace("/", "_") if to else ""
    return d / "pm-call.jsonl", d / f"pm-call{sfx}.fifo", d / f"pm-call.read{sfx}"


def _fifo(p: pathlib.Path) -> None:
    if not p.exists():
        try:
            os.mkfifo(p)
        except FileExistsError:
            pass


def _calls(log: pathlib.Path) -> list[dict]:
    if not log.exists():
        return []
    out = []
    for line in log.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def raise_call(c: Ctx, kind: str, subject: str, why: str, text: str | None = None, to: str = "") -> bool:
    """PM を呼ぶ（to に段の名前を渡すと、その段リーダーにも：同じ道で）。鍵は 種類（kind）＋葉（subject）＋訳（why）。呼んだら True"""
    log, _, _ = _paths(c)
    log.parent.mkdir(parents=True, exist_ok=True)
    sp = log.with_name("pm-call-state.json")
    key, text = f"{kind}:{subject}", text or why
    with open(sp.with_suffix(".lock"), "a") as lk:   # 段ごとの取り込みが同時に呼ぶ：数えを取り合わない
        fcntl.flock(lk, fcntl.LOCK_EX)
        seen = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {}
        old = seen.get(key) or {}
        n = old.get("n", 0) + 1 if old.get("why") == why else 1
        seen[key] = {"why": why, "n": n}
        sp.write_text(json.dumps(seen, ensure_ascii=False), encoding="utf-8")
    m = int((c.cfg.get("ci") or {}).get("call_repeat", 5))
    if n > 1 and n != m:
        return False
    if n > 1:
        text = f"同じ止まりが {m} 回続いた：{text}"
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "key": key, "text": text, **({"to": to} if to else {})},
                            ensure_ascii=False) + "\n")
    for who in ("", to) if to else ("",):
        fifo = _paths(c, who)[1]
        _fifo(fifo)
        try:
            fd = os.open(fifo, os.O_WRONLY | os.O_NONBLOCK)
        except OSError as e:
            if e.errno not in (errno.ENXIO, errno.ENOENT):
                raise
            continue                                  # 待っている wait が居ない：控えに残る（次の wait がすぐ出す）
        try:
            os.write(fd, b"c")
        finally:
            os.close(fd)
    return True


def watch(c: Ctx) -> None:
    """wait の見張り：始められる葉・レビューを始められる葉・本線が長く進んでいない、を呼び出しにする"""
    import subprocess  # noqa: PLC0415
    try:
        import lane  # noqa: PLC0415
        ready = [r for r in lane.roots(c) if r["why"].startswith("始められる")]
    except Exception:   # noqa: BLE001  見張りは止めない（lane が読めないときは次の回に見る）
        ready = []
    if ready:   # 始められる葉を PM が気づくまで置いておかない（すぐ start と担当を起こす）
        ids = " ".join(r["id"] for r in ready)
        said = "、".join("{}（後ろ {} 本）".format(r["id"], r["behind"]) for r in ready)
        raise_call(c, "startable", "", ids, f"始められる葉がある（後ろに待つ多い順）：{said}。flow.py start <葉> --cut <切る段の枝> で始めて担当を起こす")
    st = c.load()
    try:   # 実装済みになった葉は、その時にレビューの人を起こす（CI は待たない・作る人は実装が済んだら止めている・2026-11-24 決める人）
        import flow  # noqa: PLC0415
        rev = sorted(t for t, x in st["tickets"].items() if not x.get("review_by") and flow.review_ready(c, st, t))
    except Exception:   # noqa: BLE001
        rev = []
    if rev:
        raise_call(c, "review", "", " ".join(rev), f"レビューを始められる葉（実装済み・まだ誰も見ていない）：{' '.join(rev)}。"
                   "1〜2 本ずつレビューの人を起こす（references/roles.md のレビューの人の型）")
    mins = float((c.cfg.get("ci") or {}).get("mainline_call_min", 120))
    live = [t for t, x in st["tickets"].items() if x.get("stage") not in ("done", None) and not x.get("paused")]
    r = subprocess.run(["git", "-C", str(c.root), "log", "-1", "--format=%H %ct", c.mainline], capture_output=True, text=True).stdout.split()
    if live and len(r) == 2 and time.time() - int(r[1]) >= mins * 60:
        raise_call(c, "mainline", "", r[0], f"本線が {int(mins)} 分進んでいない（先頭 {r[0][:8]}・作っている葉 {len(live)} 本）。flow.py lane で止まりと始められない根を見る")


def wait(c: Ctx, timeout: float | None = None, stage: str = "") -> int:
    """読んでいない呼び出しを出して終わる。無ければ呼ばれるまで眠る（timeout は試験のため）。stage を渡すと、その段あての物だけ"""
    log, fifo, mark = _paths(c, stage)
    log.parent.mkdir(parents=True, exist_ok=True)
    _fifo(fifo)
    fd = os.open(fifo, os.O_RDWR | os.O_NONBLOCK)    # 自分も書き手として開くので、書き手が居なくても眠れる
    every = float((c.cfg.get("ci") or {}).get("watch_min", 5)) * 60
    end = None if timeout is None else time.time() + timeout
    try:
        while True:
            seen = int(mark.read_text() or 0) if mark.exists() else 0
            calls = [x for x in _calls(log) if not stage or x.get("to") == stage]
            if len(calls) > seen:
                for x in calls[seen:]:
                    print(f"{x.get('at', '')} PM を呼んだ：{x.get('text', '')}", flush=True)
                mark.write_text(str(len(calls)))
                return 0
            left = every if end is None else min(every, end - time.time())
            if left <= 0:
                return 2
            r, _, _ = select.select([fd], [], [], left)
            if not r:
                if not stage:
                    watch(c)                          # 眠っている間も ci.watch_min ごとに見張る（PM の wait だけ）
                continue
            try:
                os.read(fd, 4096)
            except BlockingIOError:
                pass
    finally:
        os.close(fd)
