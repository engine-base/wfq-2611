"""プロジェクトごとに設定で決める物（2026-12-03 決める人・台帳 R-084・R-085・R-169）。setup.py check と leaf_rules（R-169）から使う。

  ci.place        CI の置き場（visibility: public／private）と台（runner: github／vm）と訳（why）。書いていなければ赤（R-084・R-085）。
                  private なら、本線の repo と CI の置き場の repo が公開になっていれば setup.py check が赤
  commit.pattern  自分のコミットの件名の形（正規表現・{id} はチケットの番号）。合わない件名は作り手の確かめ（leaf_rules の R-169）が赤。
                  書いていなければ leaf_rules の既定の形（[<番号> ]<type>: <中身>）。読めない・{id} が無ければ setup.py check が赤
決まりを外すのは設定 rules_off（project_rules）。
"""
from __future__ import annotations

import re

VISIBILITY = ("public", "private")
RUNNER = ("github", "vm")


def _off(cfg: dict, rid: str) -> bool:
    v = cfg.get("rules_off") or {}
    return isinstance(v, dict) and rid in v


def place(cfg: dict) -> dict:
    v = (cfg.get("ci") or {}).get("place")
    return v if isinstance(v, dict) else {}


def place_problems(cfg: dict) -> list[str]:
    if _off(cfg, "R-084") and _off(cfg, "R-085"):
        return []
    p = place(cfg)
    if not p:
        return ["設定 ci.place（CI の置き場と台：{visibility: public|private, runner: github|vm, why: <訳>}）が無い。"
                "プロジェクトごとに決めて書く（R-084・R-085・2026-12-03 決める人）"]
    probs = []
    if p.get("visibility") not in VISIBILITY:
        probs.append(f"ci.place.visibility が {p.get('visibility')!r}（public か private）")
    if p.get("runner") not in RUNNER:
        probs.append(f"ci.place.runner が {p.get('runner')!r}（github か vm）")
    if len(str(p.get("why") or "").strip()) < 4:
        probs.append("ci.place.why（そう決めた訳・決めた人と日）が無い")
    return probs


def pattern(cfg: dict) -> str | None:
    v = (cfg.get("commit") or {}).get("pattern")
    return str(v) if v else None


def commit_rx(cfg: dict, tid: str) -> re.Pattern | None:
    """設定の形（無ければ None＝leaf_rules の既定の形）"""
    pat = pattern(cfg)
    return re.compile(pat.replace("{id}", re.escape(tid))) if pat else None


def commit_problems(cfg: dict) -> list[str]:
    if _off(cfg, "R-169"):
        return []
    pat = pattern(cfg)
    if pat is None:
        return []
    if "{id}" not in pat:
        return [f"commit.pattern {pat!r} に {{id}}（チケットの番号）が無い（No Ticket, No Commit）"]
    try:
        commit_rx(cfg, "K-1")
    except re.error as e:
        return [f"commit.pattern {pat!r} が正規表現として読めない：{e}"]
    return []


def config_problems(cfg: dict) -> list[str]:
    return place_problems(cfg) + commit_problems(cfg)


def public_ok(cfg: dict) -> bool:
    """公開のリポジトリで CI を流してよいか（設定 ci.place.visibility: public）"""
    return place(cfg).get("visibility") == "public"


def place_line(cfg: dict) -> str:
    p = place(cfg)
    return f"CI の置き場：{p.get('visibility')}・台：{p.get('runner')}（設定 ci.place・{p.get('why')}）" if p else ""
