#!/usr/bin/env python3
"""人の確認の表（Markdown）を、人が上から順に押していける表計算（xlsx）にする（2026-11-19 決める人：
文字を詰めた 1 行の流れは読めない。1 行 1 手順・する事と確かめる事を横に並べ、流れごとに区切る）。

  python3 human_sheet.py <表.md> <出力.xlsx> [--title <題>]

- 「## その前に」の箇条書き → 先頭の「準備」の行（1 行 1 つ）
- 流れの行（F-01 など）→ 帯の行（流れの名前）と、手順ごとの行（①②… で分ける）
    列：番号 ｜ すること ｜ 確かめること ｜ 結果 ｜ メモ ｜ 観点
    すること・確かめることの中の観点の ID（H2-001 など）は、右端の「観点」の列に移す（本文を読みやすく）
    期待が ①②… で分かれていれば同じ番号の手順の横に、分かれていなければ最後の手順の横に置く
- 観点の行 → 2 枚目のシート「観点」（流れの中で通る物・結果は付けない）
外の表（Google スプレッドシートなど）への写しは、この xlsx を上げて写す（プロジェクトの台本・設定 human_check.export）
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import human  # noqa: E402

CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳㉑㉒㉓㉔㉕㉖㉗㉘㉙㉚"
POINT = re.compile(r"[（(]\s*((?:[A-Z]+\d*-\d+[\s・,、]*)+)[)）]")


def split_numbered(text: str) -> list[tuple[str, str]]:
    """「① a ② b」→ [("①", "a"), ("②", "b")]。かっこの中の番号（「段 1 の F-01 ③〜⑤」など）では分けない。
    番号が無ければ [("", text)]"""
    out: list[tuple[str, str]] = []
    depth, cur, num = 0, [], ""
    for i, ch in enumerate(text):
        if ch in "（(「":
            depth += 1
        elif ch in "）)」":
            depth = max(depth - 1, 0)
        if ch in CIRCLED and depth == 0 and (i == 0 or text[i - 1] in " 　\n"):
            if cur and "".join(cur).strip() or num:
                out.append((num, "".join(cur).strip()))
            num, cur = ch, []
            continue
        cur.append(ch)
    out.append((num, "".join(cur).strip()))
    out = [(n, t) for n, t in out if n or t]
    if len(out) > 1 and not out[0][0]:   # 先頭の番号の無い前置きは、1 つ目の手順に付ける
        out = [(out[1][0], f"{out[0][1]} {out[1][1]}".strip()), *out[2:]]
    return out or [("", text.strip())]


def pull_points(text: str) -> tuple[str, list[str]]:
    """本文の中の「（H2-001・H2-002）」を外し、ID の一覧を返す"""
    ids: list[str] = []

    def take(m: re.Match) -> str:
        ids.extend(re.findall(r"[A-Z]+\d*-\d+", m.group(1)))
        return ""
    clean = POINT.sub(take, text)
    clean = re.sub(r"(\S+?)\.md\b", r"\1", clean)   # 「段1.md の F-01」→「段1 の F-01」（表を読む人にファイル名は要らない）
    return re.sub(r"\s+", " ", clean).strip(" 　"), ids


def setup_lines(md: str) -> list[str]:
    m = re.search(r"^## その前に\s*\n(.*?)(?=^## |\Z)", md, re.M | re.S)
    if not m:
        return []
    return [re.sub(r"^\s*[-*]\s*", "", ln).replace("**", "").strip() for ln in m.group(1).splitlines() if ln.strip().startswith(("-", "*"))]


def build(md_path: pathlib.Path, out: pathlib.Path, title: str) -> dict:
    from openpyxl import Workbook  # noqa: PLC0415
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: PLC0415
    md = md_path.read_text(encoding="utf-8")
    flows, points = human.split_kinds(human.read_table(md_path))
    wb = Workbook()
    ws = wb.active
    ws.title = "流れ"
    wrap = Alignment(wrap_text=True, vertical="top")
    band = PatternFill("solid", fgColor="1F3A5F")
    head_fill = PatternFill("solid", fgColor="E8EEF5")
    thin = Border(bottom=Side(style="thin", color="D0D7E2"))
    widths = {"A": 7, "B": 60, "C": 60, "D": 9, "E": 30, "F": 16}
    for k, w in widths.items():
        ws.column_dimensions[k].width = w
    r = 1
    ws.cell(r, 1, title).font = Font(bold=True, size=16)
    r += 1
    ws.cell(r, 1, "上の「準備」をしてから、流れを上から 1 行ずつ通す。1 行やったら「結果」に OK か NG。NG はメモに、画面に何と出たかを 1 行。"
                  "右端の「観点」は確かめの元の番号（読まなくてよい）").alignment = wrap
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=6)
    ws.row_dimensions[r].height = 32
    r += 2
    steps_n = 0
    prep = setup_lines(md)
    if prep:
        ws.cell(r, 1, "準備").font = Font(bold=True, size=13, color="FFFFFF")
        for c in range(1, 7):
            ws.cell(r, c).fill = band
        r += 1
        for i, line in enumerate(prep, 1):
            ws.cell(r, 1, f"{i}")
            ws.cell(r, 2, line).alignment = wrap
            ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=6)
            r += 1
        r += 1
    flow_rows: dict[str, list[int]] = {}
    for f in flows:
        ws.cell(r, 1, f["id"]).font = Font(bold=True, color="FFFFFF")
        ws.cell(r, 2, f["flow"]).font = Font(bold=True, size=13, color="FFFFFF")
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=6)
        for c in range(1, 7):
            ws.cell(r, c).fill = band
        r += 1
        for c, h in enumerate(["番号", "すること", "確かめること", "結果", "メモ", "観点"], 1):
            cell = ws.cell(r, c, h)
            cell.font = Font(bold=True)
            cell.fill = head_fill
        r += 1
        steps = split_numbered(f["steps"])
        expects = dict(split_numbered(f["expect"]))
        flow_rows[f["id"]] = []
        for i, (num, text) in enumerate(steps):
            exp = expects.get(num, "") if num else ""
            if not num or (i == len(steps) - 1 and "" in expects):
                exp = (exp + " " + expects.get("", "")).strip()
            do, ids1 = pull_points(text)
            chk, ids2 = pull_points(exp)
            vals = [num or str(i + 1), do, chk, "", "", "・".join(dict.fromkeys(ids1 + ids2))]
            for c, v in enumerate(vals, 1):
                cell = ws.cell(r, c, v)
                cell.alignment = wrap
                cell.border = thin
            ws.cell(r, 6).font = Font(size=9, color="888888")
            if f["result"].upper() == "OK":
                ws.cell(r, 4, "OK")
            flow_rows[f["id"]].append(r)
            steps_n += 1
            r += 1
        if f["memo"] and not f["memo"].startswith("観点"):
            ws.cell(r, 2, f"メモ：{f['memo']}").font = Font(size=9, color="666666")
            r += 1
        r += 1
    ws.freeze_panes = "A4"
    pv = wb.create_sheet("観点")
    for k, w in {"A": 10, "B": 30, "C": 60, "D": 60, "E": 30}.items():
        pv.column_dimensions[k].width = w
    pv.append(["観点（流れの中で通る物・結果は付けない）"])
    pv["A1"].font = Font(bold=True, size=13)
    pv.append(["ID", "観点", "手順", "期待", "メモ"])
    for c in range(1, 6):
        pv.cell(2, c).font = Font(bold=True)
        pv.cell(2, c).fill = head_fill
    for p in points:
        pv.append([p["id"], p["flow"], p["steps"], p["expect"], p["memo"]])
    for row in pv.iter_rows(min_row=3):
        for cell in row:
            cell.alignment = wrap
    wb.save(out)
    return {"flows": len(flows), "steps": steps_n, "points": len(points), "prep": len(prep), "rows": flow_rows}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("md")
    ap.add_argument("out")
    ap.add_argument("--title", default="人が触って確かめる表")
    a = ap.parse_args()
    n = build(pathlib.Path(a.md), pathlib.Path(a.out), a.title)
    print(f"{a.out}：準備 {n['prep']}・流れ {n['flows']}・手順 {n['steps']}・観点 {n['points']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
