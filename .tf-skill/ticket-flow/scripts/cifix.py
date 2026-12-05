"""段の CI の赤の直しの割り当て（2026-12-04 代表「赤の全体を照らす担当を待たない・組ごとに直す人を同時に」・台帳 R-227）。

段の CI の回（範囲の回でも全部の回でも）が赤か、記録が欠けて返ったら、stageq がここで「直しの割り当て」の紙を作る：
回の落ちた組ごとに 1 節（落ちた段・ログの道）、ほかに機械が作る段に戻した葉の行の赤と、行の外の試験の赤。PM への呼び出しには組の数と紙の道を書く。
PM は紙の組の数だけ「直す人（段の CI の赤・組ごと）」（roles.md）を同時に起こす。段リーダーの照らしを前置きにしない。

  組の分け方   既定は落ちた組（job）ごと。設定 ci.fix_groups: {<名前>: <組の名前の正規表現>} で、当たる組を 1 つにまとめる
  ログ         落ちた組のログ（gh run view <回> --log-failed --job <組>）を紙の隣に置く。取れなければ取り方の命令を書く
"""
from __future__ import annotations

import pathlib
import re
import subprocess

from common import Ctx, now


def _run_id(url: str) -> str:
    m = re.search(r"/runs/(\d+)", url or "")
    return m.group(1) if m else ""


def groups(c: Ctx, jobs: list[dict]) -> dict[str, list[dict]]:
    """落ちた組を設定 ci.fix_groups でまとめる（当たらない組はその名前で 1 つ）"""
    rules = (c.cfg.get("ci") or {}).get("fix_groups") or {}
    out: dict[str, list[dict]] = {}
    for j in jobs:
        if j.get("conclusion") != "failure":
            continue
        name = next((g for g, rx in rules.items() if re.search(str(rx), j.get("name") or "")), j.get("name") or "?")
        out.setdefault(name, []).append(j)
    return out


def _log(c: Ctx, d: pathlib.Path, rid: str, repo: str, job: dict) -> str:
    jid = str(job.get("databaseId") or "")
    cmd = ["gh", "run", "view", rid, "--log-failed", *(["--job", jid] if jid else []), *(["-R", repo] if repo else [])]
    if rid:
        r = subprocess.run(cmd, cwd=c.root, capture_output=True, text=True, errors="replace")
        if r.returncode == 0 and r.stdout.strip():
            p = d / f"{re.sub(r'[^0-9A-Za-z_.-]+', '_', job.get('name') or 'job')}-{jid or 'x'}.log"
            p.write_text(r.stdout, encoding="utf-8")
            return str(p.relative_to(c.root))
    return "取れなかった：" + " ".join(cmd)


def write(c: Ctx, key: str, line: str, view: dict, red_by: dict | None = None, outside: list[str] | None = None,
          gaps: list[str] | None = None) -> tuple[str, int]:
    """直しの割り当ての紙を書き、(紙の道, 組の数) を返す。組の数は落ちた組のまとまりの数（無くて赤があれば 1）"""
    url = view.get("url") or ""
    rid = _run_id(url)
    repo = next((t.get("repo") or "" for t in c.ci_targets if t.get("name") == view.get("target")), "") if view.get("target") else ""
    d = c.root / ".ticket-flow" / "ci-fix" / f"{key.replace('/', '-')}-{rid or now()[:19].replace(':', '')}"
    d.mkdir(parents=True, exist_ok=True)
    gs = groups(c, view.get("jobs") or [])
    body = [f"# 段 {key} の CI の赤の直しの割り当て", "", f"回：{line}・{url}", ""]
    if gaps:
        body += ["記録が欠けた回（行の判定はしない・葉は戻していない）：" + " ／ ".join(gaps), ""]
    n = len(gs) or (1 if (red_by or outside or gaps) else 0)
    body += [f"組 {n} 個。PM はこの組の数だけ「直す人（段の CI の赤・組ごと）」（roles.md）を同時に起こし、受け持ちの組を 1 つずつ渡す。"
             "段リーダーの照らしを待たない", ""]
    for i, (g, js) in enumerate(gs.items(), 1):
        steps = [f"{j.get('name') or '?'} › {s.get('name') or '?'}" for j in js for s in j.get("steps") or [] if s.get("conclusion") == "failure"]
        body += [f"## 組 {i}：{g}", f"- 落ちた段：{' ／ '.join(steps) or '（段の記録なし：組ごと落ちた）'}",
                 *[f"- ログ：{_log(c, d, rid, repo, j)}" for j in js], ""]
    if not gs and n:
        body += ["## 組 1：試験の赤（落ちた組の記録が無い）", ""]
    if red_by:
        body += ["## 行の赤（機械が作る段に戻した葉・その葉を直す人が受け持つ）",
                 *[f"- {tid}：{' ／ '.join(bad[:10])}" for tid, bad in red_by.items()], ""]
    skipped = [j.get("name") or "?" for j in view.get("jobs") or [] if j.get("conclusion") == "skipped"]
    if skipped:
        body += ["## 飛ばされた組（前の組の赤で流れていない・この回では赤が隠れている。workflow の組を前の組の成功につながない）",
                 *[f"- {x}" for x in skipped], ""]
    if outside:
        body += ["## 行の外の試験の赤（落ちた組の直す人が原因の葉を突き止める）", *[f"- {x}" for x in outside[:40]], ""]
    p = d / "割り当て.md"
    p.write_text("\n".join(body), encoding="utf-8")
    return str(p.relative_to(c.root)), n
