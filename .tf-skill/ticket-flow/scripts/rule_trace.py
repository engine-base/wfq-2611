#!/usr/bin/env python3
"""決まりの台帳と守らせる所を双方向で照らす（漏れを止める機械の検査）。

  python3 rule_trace.py [--registry <台帳>] [--root 名前=道 ...] [--list todo|conflict] [--json]

赤（終わりの番号 1）にする物：
  台帳  … id の形・重なり／中身・出どころが無い／出どころのファイルが無い／守らせる所が無い／
          守らせる所の種類が machine・review・card・history のどれでもない／history をほかと併せた
  machine … 道が無い・印の字が道の中に無い
  review  … 見る表に項目が無い・項目にこの id が無い
  card    … roles.md に見出しが無い・その見出しの中にこの id が無い
  逆向き  … 見る表・カードの 〔R-…〕 が台帳に無い／台帳がその項目・カードを守らせる所に挙げていない／
          id を持たない見る表の項目
  todo   … todo_machine: true が残っている（機械で見られるのに見ていない決まり＝漏れ）
  answer … 決める人の答えの番号（answer: [12 桁の 16 進]）の形が違う
  exception … 決まりを守れない間の例外（exception: {until: YYYY-MM-DD, reason: 訳}）に期限か訳が無い・期限を過ぎた
台帳の書き方は台帳の頭の説明（~/.claude/rules/registry.yaml）。
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import re
import sys

import yaml

DEFAULT_REGISTRY = pathlib.Path.home() / ".claude" / "rules" / "registry.yaml"
KINDS = ("machine", "review", "card", "history")
RID = re.compile(r"R-\d{3}")
RID_FULL = re.compile(r"^R-\d{3}$")
TAG = re.compile(r"〔(R-\d{3})〕")
ITEM = re.compile(r"^- ((?:CR|BR|MR)-\d{2})\b")
ANSWER = re.compile(r"^[0-9a-f]{12}$")
MACHINE = re.compile(r"^(?P<name>.+?) @ (?P<root>[a-z]+):(?P<path>[^#]+)#(?P<anchor>.+)$")


def resolve(roots: dict, ref: str) -> pathlib.Path | None:
    """<root>:<道>[ §…] の道を開く。root が知らない物なら None"""
    head = ref.split(" ", 1)[0]
    if ":" not in head:
        return None
    root, rel = head.split(":", 1)
    if root not in roots:
        return None
    return pathlib.Path(os.path.expanduser(roots[root])) / rel


def load(path: pathlib.Path, overrides: dict) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    roots = dict(data.get("roots") or {})
    roots.update(overrides)
    data["roots"] = roots
    return data


def checklist_items(text: str) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for line in text.splitlines():
        m = ITEM.match(line)
        if m:
            out[m.group(1)] = set(TAG.findall(line))
    return out


def card_sections(text: str) -> list[tuple[str, set[str]]]:
    """見出し（# の後の字）ごとに、その下（次の見出しまで）の 〔R-…〕"""
    out: list[tuple[str, set[str]]] = []
    cur: tuple[str, set[str]] | None = None
    in_fence = False
    for line in text.splitlines():
        if line.startswith("```"):
            in_fence = not in_fence
        if not in_fence and line.startswith("#"):
            cur = (line.lstrip("#").strip(), set())
            out.append(cur)
            continue
        if cur is not None:
            cur[1].update(TAG.findall(line))
    return out


def find_card(sections, name: str):
    hit = [s for s in sections if s[0].startswith(name)]
    return hit[0] if len(hit) == 1 else (None if not hit else "many")


def exception_problems(rid: str, e) -> list[str]:
    """決まりを守れない間の例外：期限（until）と訳（reason）が要る。期限を過ぎたら赤（直すか、決める人に決め直してもらう）"""
    if not isinstance(e, dict):
        return [f"{rid}：exception の形が違う（{{until: YYYY-MM-DD, reason: 訳}}）"]
    out = []
    try:
        until = dt.date.fromisoformat(str(e.get("until")))
    except ValueError:
        out.append(f"{rid}：exception の期限（until: YYYY-MM-DD）が無い・読めない：{e.get('until')!r}")
        until = None
    if len(str(e.get("reason") or "").strip()) < 4:
        out.append(f"{rid}：exception の訳（reason）が無い")
    if until and until < dt.date.today():
        out.append(f"{rid}：exception の期限 {until} を過ぎた（例外の元を直すか、決める人に期限を決め直してもらう）")
    return out


def check(data: dict) -> dict:
    roots = data["roots"]
    errs: list[str] = []
    files = data.get("files") or {}
    cl_path = resolve(roots, files.get("checklist", ""))
    cd_path = resolve(roots, files.get("cards", ""))
    if not cl_path or not cl_path.is_file():
        errs.append(f"見る表が無い：{files.get('checklist')}")
        items = {}
    else:
        items = checklist_items(cl_path.read_text(encoding="utf-8"))
    if not cd_path or not cd_path.is_file():
        errs.append(f"役のカードが無い：{files.get('cards')}")
        sections = []
    else:
        sections = card_sections(cd_path.read_text(encoding="utf-8"))

    rules = data.get("rules") or []
    if not rules:
        errs.append("台帳に決まりが 1 つも無い（何も読まなければ赤）")
    seen: dict[str, dict] = {}
    want_review: dict[str, set[str]] = {}
    want_card: dict[str, set[str]] = {}
    counts = {k: 0 for k in KINDS}
    file_cache: dict[pathlib.Path, str] = {}

    def read(p: pathlib.Path) -> str:
        if p not in file_cache:
            file_cache[p] = p.read_text(encoding="utf-8", errors="replace")
        return file_cache[p]

    for r in rules:
        rid = str(r.get("id", ""))
        if not RID_FULL.match(rid):
            errs.append(f"id の形が違う：{rid!r}")
            continue
        if rid in seen:
            errs.append(f"{rid}：id が重なっている")
            continue
        seen[rid] = r
        if not str(r.get("text") or "").strip():
            errs.append(f"{rid}：中身（text）が無い")
        src = r.get("source") or []
        if not src:
            errs.append(f"{rid}：出どころ（source）が無い")
        for s in src:
            p = resolve(roots, str(s))
            if p is None:
                errs.append(f"{rid}：出どころの root が分からない：{s}")
            elif not p.exists():
                errs.append(f"{rid}：出どころのファイルが無い：{s}（{p}）")
        enf = r.get("enforce") or []
        if not enf:
            errs.append(f"{rid}：守らせる所が無い")
            continue
        kinds_here = []
        for e in enf:
            if not isinstance(e, dict) or len(e) != 1 or next(iter(e)) not in KINDS:
                errs.append(f"{rid}：守らせる所の形が違う（machine・review・card・history のどれか 1 つ）：{e!r}")
                continue
            kind, val = next(iter(e.items()))
            val = str(val or "").strip()
            kinds_here.append(kind)
            counts[kind] += 1
            if not val:
                errs.append(f"{rid}：{kind} の中身が空")
            elif kind == "machine":
                m = MACHINE.match(val)
                if not m:
                    errs.append(f"{rid}：machine の形が違う（<名前> @ <root>:<道>#<印>）：{val}")
                    continue
                p = resolve(roots, f"{m['root']}:{m['path']}")
                if p is None:
                    errs.append(f"{rid}：machine の root が分からない：{val}")
                elif not p.is_file():
                    errs.append(f"{rid}：machine の道が無い：{p}")
                elif m["anchor"] not in read(p):
                    errs.append(f"{rid}：machine の印「{m['anchor']}」が {p} に無い")
            elif kind == "review":
                want_review.setdefault(val, set()).add(rid)
                if val not in items:
                    errs.append(f"{rid}：見る表に項目 {val} が無い")
                elif rid not in items[val]:
                    errs.append(f"{rid}：見る表の {val} に 〔{rid}〕 が無い")
            elif kind == "card":
                want_card.setdefault(val, set()).add(rid)
                sec = find_card(sections, val)
                if sec is None:
                    errs.append(f"{rid}：役のカード「{val}」が roles.md に無い")
                elif sec == "many":
                    errs.append(f"{rid}：役のカード「{val}」が roles.md に 2 つ以上ある（名前を長くする）")
                elif rid not in sec[1]:
                    errs.append(f"{rid}：役のカード「{val}」に 〔{rid}〕 が無い")
        if "history" in kinds_here and len(kinds_here) > 1:
            errs.append(f"{rid}：history はほかの守らせる所と併せない（由来の話だけの物）")

    # 逆向き：見る表・カードにあって台帳に無い／台帳がそこを挙げていない
    for item, ids in items.items():
        if not ids:
            errs.append(f"見る表の {item} に台帳の id が無い")
        for x in sorted(ids):
            if x not in seen:
                errs.append(f"見る表の {item} の 〔{x}〕 が台帳に無い")
            elif x not in want_review.get(item, set()):
                errs.append(f"見る表の {item} の 〔{x}〕：台帳の {x} が {item} を守らせる所に挙げていない")
    for name, ids in sections:
        for x in sorted(ids):
            if x not in seen:
                errs.append(f"カード「{name}」の 〔{x}〕 が台帳に無い")
                continue
            owners = [c for c, rs in want_card.items() if x in rs and name.startswith(c)]
            if not owners:
                errs.append(f"カード「{name}」の 〔{x}〕：台帳の {x} がこのカードを守らせる所に挙げていない")

    todo = [{"id": k, "text": v.get("text")} for k, v in seen.items() if v.get("todo_machine")]
    for t in todo:   # 機械で見られるのに見ていない決まりは漏れ（検査を作るか、見られない訳を台帳に書いて review・card に回す）
        errs.append(f"{t['id']}：todo_machine が残っている（機械で見られるのに見ていない。検査を作って machine に書くか、"
                    "見られない訳を台帳に書いて todo_machine を外す）")
    conflict = [{"id": k, "text": v.get("text"), "conflict": v.get("conflict")} for k, v in seen.items() if v.get("conflict")]
    exceptions = []
    for k, v in seen.items():
        ans = v.get("answer")
        if ans is not None and (not isinstance(ans, list) or not ans or not all(ANSWER.match(str(x)) for x in ans)):
            errs.append(f"{k}：answer の形が違う（決める人の答えの番号 12 桁の 16 進の並び）：{ans!r}")
        if "exception" in v:
            errs += exception_problems(k, v["exception"])
            exceptions.append({"id": k, "text": v.get("text"), **(v["exception"] if isinstance(v["exception"], dict) else {})})
    return {"rules": len(seen), "counts": counts, "errors": errs, "todo_machine": todo, "conflict": conflict, "exception": exceptions,
            "checklist_items": len(items)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--registry", default=str(DEFAULT_REGISTRY))
    ap.add_argument("--root", action="append", default=[], help="名前=道（台帳の roots を上書き）")
    ap.add_argument("--list", choices=("todo", "conflict", "exception"))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    overrides = dict(x.split("=", 1) for x in a.root)
    path = pathlib.Path(os.path.expanduser(a.registry))
    if not path.is_file():
        print(f"止めた — 台帳が無い：{path}")
        return 1
    res = check(load(path, overrides))
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 1 if res["errors"] else 0
    if a.list == "todo":
        for t in res["todo_machine"]:
            print(f"{t['id']}  {t['text']}")
    elif a.list == "conflict":
        for t in res["conflict"]:
            print(f"{t['id']}  {t['text']}\n      ↔ {t['conflict']}")
    elif a.list == "exception":
        for t in res["exception"]:
            print(f"{t['id']}  {t['text']}\n      例外 {t.get('until')} まで：{t.get('reason')}")
    c = res["counts"]
    print(f"決まり {res['rules']}・守らせる所 machine {c['machine']}／review {c['review']}／card {c['card']}／history {c['history']}"
          f"・見る表の項目 {res['checklist_items']}・todo_machine {len(res['todo_machine'])}・conflict {len(res['conflict'])}・例外 {len(res['exception'])}")
    if res["errors"]:
        for e in res["errors"]:
            print(f"赤 — {e}")
        print(f"止めた — 赤 {len(res['errors'])} 件")
        return 1
    print("緑 — 全部の決まりに守らせる所があり、見る表とカードの id が台帳と合う")
    return 0


if __name__ == "__main__":
    sys.exit(main())
