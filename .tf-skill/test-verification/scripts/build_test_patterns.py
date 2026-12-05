#!/usr/bin/env python3
"""テストの型のナレッジ（references/test-patterns/patterns.json）から、分類ごとの表（人が読む版）を作る。手で表を直さない。

  python3 <skill>/scripts/build_test_patterns.py [--local <プロジェクトの test-patterns.local.json>] [--out <置き場>]
既定はスキルの references/test-patterns/ に書く。--local を付けると、プロジェクトの足し分も合わせた表を --out に書く。
"""
from __future__ import annotations
import json, os, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(HERE, "references/test-patterns/patterns.json")


def load(local: str | None) -> dict:
    d = json.load(open(BASE, encoding="utf-8"))
    if local and os.path.exists(local):
        L = json.load(open(local, encoding="utf-8"))
        d["categories"].update(L.get("categories") or {})
        ids = {p["id"] for p in d["patterns"]}
        for p in L.get("patterns") or []:
            if p["id"] in ids:
                sys.exit(f"足し分の型 {p['id']} がスキルの型と同じ ID（別の ID にする）")
            d["patterns"].append({**p, "local": True})
    return d


def main() -> int:
    local = sys.argv[sys.argv.index("--local") + 1] if "--local" in sys.argv else None
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.dirname(BASE)
    d = load(local)
    os.makedirs(out, exist_ok=True)
    idx = ["# テストの型（分類ごと）", "", "> 生成物（scripts/build_test_patterns.py ← patterns.json）。手で直さない。型を足すときは patterns.json（プロジェクトなら test-patterns.local.json）に足す。", "",
           "| 分類 | 型の数 | 表 |", "|---|---|---|"]
    for c, name in d["categories"].items():
        ps = [p for p in d["patterns"] if p["category"] == c]
        if not ps:
            continue
        L = [f"# {name}（{c}）", "", "> 生成物。手で直さない。", "", "| ID | 観点 | 分岐 | 期待する結果 | 段 | 出典 |", "|---|---|---|---|---|---|"]
        L += [f"| {p['id']}{'（足し分）' if p.get('local') else ''} | {p['axis']} | {p['branch']} | {p['expect']} | {p['levels']} | {p['source']} |" for p in ps]
        open(os.path.join(out, f"{c}.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
        idx.append(f"| {name}（{c}） | {len(ps)} | [{c}.md]({c}.md) |")
    open(os.path.join(out, "README.md"), "w", encoding="utf-8").write("\n".join(idx) + "\n")
    print(f"型 {len(d['patterns'])}・分類 {len(d['categories'])} → {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
