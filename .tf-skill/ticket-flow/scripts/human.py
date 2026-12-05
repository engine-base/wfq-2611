#!/usr/bin/env python3
"""人が通す確認（段の締め・段をまたぐ通し）。design.md「人が通す確認」。flow.py から呼ぶ。

  flow.py human <大分類> --init [--ref <枝>]   チケットから表の下書きを作る（印の行を集め、流れの行の枠を作る。在れば足りない行だけ足す）
  flow.py human <大分類>                       数える（行・OK・NG・空）。全部 OK でなければ 0 以外で終わる
  flow.py human <大分類> --export              表を外の表に写す（設定 human_check.export・{file}）
  flow.py human --cross <名前> <大分類>...      段をまたぐ通しの表 cross-<名前>.md を作る（在れば数える）

表は Markdown（大分類ごとに 1 ファイル <大分類>.md）。行の形：
  | ID | 流れ | 手順 | 期待 | 結果 | メモ |      結果は OK／NG／空。NG の行はメモに「→ <ID>」：本線の前は原因の葉（done でない）、
                                               本線に入った後（after_main）は版の段の直しのチケット（fixflow.py）
版の段（設定 fix.stage_rx）の表は、直しのチケットの「NG: <段>/<行ID>」の行とその流れを通し直す行を持ち、本線の前に通す
"""
from __future__ import annotations

import pathlib
import re
import shlex
import subprocess

from common import Ctx, FlowError, git, header_scalar

HEAD = "| ID | 流れ | 手順（画面で押す物・入れる物を順に） | 期待（画面に出る文・届くメール・DB の変化など起きる結果） | 結果 | メモ |"
SEP = "|---|---|---|---|---|---|"
TODO = "（書く"                      # 下書きの埋め草。残っている行は「未記入」で、OK にできない
LINK = re.compile(r"→\s*([A-Za-z][\w]*-\d+)")
DEFAULTS = {"dir": ".ticket-flow/human", "row_marker": ["人が確かめる", "judge-skip"], "flow_field": "flow",
            "group_field": "", "export": "", "flow_id": r"^[FC]\d*-\d+$", "max_flows": 15, "when": "before_main"}
FRAMES = [("V", "見た目", "正の絵と画面を同じ幅で見比べる（決めた全部の幅）"),
          ("M", "メール", "届いたメールの宛先・件名・本文・リンクを開いた先"),
          ("X", "外のつなぎ", "外のサービス（支払い・認証・保存先など）の画面と記録")]


def cfg(c: Ctx) -> dict:
    return {**DEFAULTS, **(c.cfg.get("human_check") or {})}


def table_dir(c: Ctx) -> pathlib.Path:
    return c.root / cfg(c)["dir"]


def group_path(c: Ctx, group: str) -> pathlib.Path:
    return table_dir(c) / f"{group}.md"


def cross_path(c: Ctx, name: str) -> pathlib.Path:
    return table_dir(c) / f"cross-{name}.md"


def cell(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("|", "\\|")).strip()


def split_row(line: str) -> list[str]:
    parts = re.split(r"(?<!\\)\|", line.strip())
    return [p.strip() for p in parts[1:-1]]


def read_table(path: pathlib.Path) -> list[dict]:
    """表の行（見出しと区切りを除く）。6 列に満たない行も、在る列だけで読む"""
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cs = split_row(line)
        if not cs or cs[0] in ("ID", "") or set(cs[0]) <= set("-: "):
            continue
        cs += [""] * (6 - len(cs))
        rows.append({"id": cs[0], "flow": cs[1], "steps": cs[2], "expect": cs[3], "result": cs[4], "memo": cs[5]})
    return rows


def split_kinds(rows: list[dict], flow_id: str = DEFAULTS["flow_id"]) -> tuple[list[dict], list[dict]]:
    """人が通す流れの行（ID が flow_id に当たる）と、観点の行（それ以外）。観点は流れの中で通す（2026-11-19 決める人：
    100 行を 1 行ずつ人に通させない。観点は全部残し、人が通すのは少ない流れにまとめる）"""
    rx = re.compile(flow_id)
    flows = [r for r in rows if rx.match(r["id"])]
    return flows, [r for r in rows if not rx.match(r["id"])]


def count(rows: list[dict], flow_id: str = DEFAULTS["flow_id"], max_flows: int = DEFAULTS["max_flows"], need: list[str] = ()) -> dict:
    """数えるのは流れの行だけ。観点の行は、どれかの流れの行（手順・期待・メモ）がその ID を書いていれば通る。need（版の段の
    通し直す NG の行 <段>/<行ID>）も同じ：どれかの流れの行が書いていなければ通らない。
    流れの行が 1 つも無い表は、全部の行を数える（前の形）が、max_flows を超えたら「まとめていない」として締めさせない"""
    flows, points = split_kinds(rows, flow_id)
    if not flows:
        flows, points = rows, []
    text = " ".join(f"{r['steps']} {r['expect']} {r['memo']}" for r in flows)
    ids = [p["id"] for p in points] + list(need)
    out = {"rows": len(flows), "ok": 0, "ng": [], "empty": [], "todo": [], "unlinked": [], "points": len(ids), "badlink": [],
           "uncovered": [i for i in ids if not re.search(rf"(?<![\w-]){re.escape(i)}(?![\w-])", text)],
           "too_many": len(flows) > max_flows}
    rows = flows
    for r in rows:
        if TODO in r["steps"] or TODO in r["expect"] or not r["steps"] or not r["expect"]:
            out["todo"].append(r["id"])
        res = r["result"].upper()
        if res == "OK" and r["id"] not in out["todo"]:
            out["ok"] += 1
        elif res == "NG":
            out["ng"].append(r["id"])
            if not LINK.search(r["memo"]):
                out["unlinked"].append(r["id"])
        elif res != "OK":
            out["empty"].append(r["id"])
    return out


def all_ok(n: dict) -> bool:
    return n["rows"] > 0 and n["ok"] == n["rows"] and not n["uncovered"] and not n["too_many"] and not n.get("badlink")


def summary(n: dict) -> str:
    s = f"流れ {n['rows']}・OK {n['ok']}・NG {len(n['ng'])}・空 {len(n['empty'])}"
    if n["points"]:
        s += f"・観点 {n['points']}（流れが通さない観点 {len(n['uncovered'])}）"
    if n["uncovered"]:
        s += f"・通さない観点 {', '.join(n['uncovered'][:10])}（どれかの流れの手順・期待・メモにその ID を書く）"
    if n["too_many"]:
        s += "・人が通す行が多すぎる（観点は残し、流れの行 F-xx にまとめる・設定 human_check.max_flows）"
    if n["todo"]:
        s += f"・未記入 {len(n['todo'])}（{', '.join(n['todo'][:8])}）"
    if n["ng"]:
        s += f"・NG の行 {', '.join(n['ng'][:8])}"
    if n["unlinked"]:
        s += f"・直しのチケットに結んでいない NG {', '.join(n['unlinked'][:8])}（メモに「→ <ID>」）"
    if n.get("badlink"):
        s += "・NG の行き先の誤り：" + " ／ ".join(n["badlink"][:8])
    return s


def when_for(c: Ctx, group: str) -> str:
    """人が通す時点。版の段は元の NG を通し直してから本線に入れるので、いつも本線の前（before_main）"""
    import fixflow  # noqa: PLC0415
    return "before_main" if fixflow.is_version(c, group) else cfg(c)["when"]


def need_refs(c: Ctx, group: str, mds: dict[str, str], tids: list[str]) -> list[str]:
    """版の段の表が通し直す NG の行（直しのチケットの「NG: <段>/<行ID>」）"""
    import fixflow  # noqa: PLC0415
    if not fixflow.is_version(c, group):
        return []
    return list(dict.fromkeys(r for t in tids for r in fixflow.ng_refs(c, mds.get(t, ""))))


def counted(c: Ctx, group: str, path: pathlib.Path, mds: dict[str, str], tids: list[str]) -> dict:
    """表を数え、NG の行き先（done の葉・after_main は版の段の直しのチケットだけ）を見る。段の締めと flow.py human が同じ数えを使う"""
    import fixflow  # noqa: PLC0415
    rows = read_table(path)
    n = count(rows, cfg(c)["flow_id"], int(cfg(c)["max_flows"]), need_refs(c, group, mds, tids))
    n["badlink"] = fixflow.link_problems(c, group, split_kinds(rows, cfg(c)["flow_id"])[0] or rows, when_for(c, group))
    return n


# ── チケットを読む（大分類に属する物） ──

def tickets_at(c: Ctx, ref: str) -> dict[str, str]:
    """ref のチケットの置き場にある全部の md：{ID: 中身}"""
    t = c.cfg["tickets"]
    pat = re.compile("^" + re.escape(t["file"]).replace(re.escape("{id}"), "(.+?)") + "$")
    out = {}
    for f in git(c.root, "ls-tree", "-r", "--name-only", ref, "--", t["dir"]).splitlines():
        m = pat.match(pathlib.PurePosixPath(f).name)
        if m:
            out[m.group(1)] = git(c.root, "show", f"{ref}:{f}")
    return out


def members(c: Ctx, group: str, mds: dict[str, str]) -> list[str]:
    """大分類 group に属するチケット：group そのもの・祖先（parent: の鎖）に group を持つ物・設定 group_field の値が group の物"""
    key = c.cfg["tickets"]["fields"].get("parent", "parent")
    gf = cfg(c)["group_field"]
    out = []
    for tid, md in sorted(mds.items()):
        seen, cur = [], md
        while (pid := header_scalar(cur, key)) and pid not in seen and len(seen) < 10:
            seen.append(pid)
            cur = mds.get(pid, "")
        if tid == group or group in seen or (gf and header_scalar(md, gf) == group):
            out.append(tid)
    return out


def marked_rows(c: Ctx, tid: str, md: str) -> list[tuple[str, str]]:
    """機械で確かめない行：(行 ID, 期待)。行の表で印（row_marker）を持つ行と、judge-skip の囲みの行（印に judge-skip があるとき）"""
    marks = [m for m in cfg(c)["row_marker"] if m != "judge-skip"]
    out: list[tuple[str, str]] = []
    if "judge-skip" in cfg(c)["row_marker"]:
        for block in re.findall(r"^```judge-skip[ \t]*\n(.*?)^```", md, re.M | re.S):
            for line in block.splitlines():
                m = re.match(r"\s*-\s*(\S+?)\s*[:：]\s*(\S.*)$", line)
                if m:
                    out.append((m.group(1), f"CI では流さない：{m.group(2)}"))
    for line in md.splitlines():
        if line.lstrip().startswith("|") and any(m in line for m in marks):
            cs = split_row(line)
            if cs and cs[0] not in ("行", "ID") and not set(cs[0]) <= set("-: "):
                out.append((cs[0], " ".join(x for x in cs[1:] if x)))
    seen: dict[str, str] = {}
    for rid, exp in out:
        seen.setdefault(rid, exp)
    return list(seen.items())


# ── 下書き ──

def frame_rows(c: Ctx, mds: dict[str, str], tids: list[str], prefix: str = "F") -> list[str]:
    """流れの行の枠：設定 flow_field の値（利用者の用事）ごとに 1 本。無ければ 1 本の枠"""
    ff = cfg(c)["flow_field"]
    flows = list(dict.fromkeys(v for t in tids if (v := header_scalar(mds.get(t, ""), ff))))
    rows = []
    for i, f in enumerate(flows or ["（流れの名前を書く）"], 1):
        who = ", ".join(t for t in tids if header_scalar(mds.get(t, ""), ff) == f) if flows else ", ".join(tids[:12])
        rows.append(f"| {prefix}-{i:02d} | {cell(f)} | {TODO}：頭から最後まで、画面で押す物・入れる物を順に） | "
                    f"{TODO}：画面に出る文・届くメール・DB の変化） |  | チケット {cell(who)} |")
    return rows


def rerun_rows(c: Ctx, group: str, mds: dict[str, str], tids: list[str], start: int) -> list[str]:
    """版の段：直しのチケットの NG の行を、元の表の手順と期待のまま通し直す流れの行（その行が流れ＝頭から最後まで）"""
    out = []
    for ref in need_refs(c, group, mds, tids):
        stage, rid = ref.split("/", 1)
        src = group_path(c, stage)
        hit = [r for r in read_table(src) if r["id"] == rid] if src.is_file() else []
        r = hit[0] if hit else {"flow": "", "steps": f"{TODO}：元の流れの手順）", "expect": f"{TODO}：元の流れの期待）"}
        who = ", ".join(t for t in tids if ref in need_refs(c, group, mds, [t]))
        out.append(f"| F-{start + len(out):02d} | 通し直し：{cell(r['flow'])} | {cell(r['steps'])} | {cell(r['expect'])} |  | 元 {ref} の NG・直し {who} |")
    return out


def draft(c: Ctx, title: str, mds: dict[str, str], tids: list[str], have: str, cross: bool = False) -> list[str]:
    rows: list[str] = []
    if not have:
        rows += frame_rows(c, mds, tids, "C" if cross else "F")
        if not cross:
            rows += rerun_rows(c, title, mds, tids, len(rows) + 1)
        if not cross:
            rows += [f"| {k}-01 | {w} | {TODO}：{how}） | {TODO}） |  | 当たらないなら行を消す |" for k, w, how in FRAMES]
    if not cross:
        n = len([l for l in have.splitlines() if re.match(r"\|\s*H-\d+", l)])
        for tid in tids:
            for rid, exp in marked_rows(c, tid, mds[tid]):
                if rid in have:
                    continue
                n += 1
                rows.append(f"| H-{n:02d} | {tid} {cell(rid)} | {TODO}：画面で押す物・入れる物を順に） | "
                            f"{cell(exp) or TODO + '）'} |  | 元：{tid} の行 |")
    return rows


def write_table(path: pathlib.Path, title: str, note: str, rows: list[str]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        if rows:
            path.write_text(path.read_text(encoding="utf-8").rstrip("\n") + "\n" + "\n".join(rows) + "\n", encoding="utf-8")
        return len(rows)
    path.write_text(f"# {title}\n\n{note}\n\n結果は OK／NG／空。NG の行はメモに「→ <直しのチケット>」を書く。"
                    f"「{TODO}」が残る行は OK にできない。\n\n{HEAD}\n{SEP}\n" + "\n".join(rows) + "\n", encoding="utf-8")
    return len(rows)


# ── 命令 ──

def cmd_human(c: Ctx, a) -> int:
    if a.cross:
        return cross(c, a)
    if not a.args:
        raise FlowError("human には大分類の ID が要る（flow.py human <大分類> [--init|--export]）")
    group = a.args[0]
    path = group_path(c, group)
    import fixflow  # noqa: PLC0415
    version = fixflow.is_version(c, group)
    if a.init:
        ref = a.ref or c.mainline
        mds = fixflow.stage_tickets(c, group) if version and not a.ref else tickets_at(c, ref)
        tids = sorted(mds) if version else members(c, group, mds)
        if not tids:
            raise FlowError(f"{ref} に大分類 {group} のチケットが無い（{group} そのもの・parent: の鎖・設定 human_check.group_field で引く。"
                            "切る段の枝なら --ref <枝>）")
        have = path.read_text(encoding="utf-8") if path.is_file() else ""
        added = write_table(path, f"人が通す確認：{group}", f"大分類 {group} のチケット：{', '.join(tids)}",
                            draft(c, group, mds, tids, have))
        print(f"{path}：{'作った' if not have else '足した'}（{added} 行）。手順と期待を書き、人が通して結果を付ける")
        return 0
    if not path.is_file():
        raise FlowError(f"人の確認の表 {path} が無い。flow.py human {group} --init で下書きを作る")
    if a.export:
        return export(c, path)
    mds = fixflow.stage_tickets(c, group) if version else {}
    n = counted(c, group, path, mds, sorted(mds))
    print(f"{group} の人の確認：{summary(n)}")
    return 0 if all_ok(n) else 1


def cross(c: Ctx, a) -> int:
    path = cross_path(c, a.cross)
    if path.is_file() or not a.args:
        if not path.is_file():
            raise FlowError(f"段をまたぐ表 {path} が無い。flow.py human --cross {a.cross} <大分類>... で作る")
        if a.export:
            return export(c, path)
        n = count(read_table(path), cfg(c)['flow_id'], int(cfg(c)['max_flows']))
        print(f"段をまたぐ通し {a.cross}：{summary(n)}")
        return 0 if all_ok(n) else 1
    ref = a.ref or c.mainline
    mds = tickets_at(c, ref)
    tids = [t for g in a.args for t in members(c, g, mds)]
    if not tids:
        raise FlowError(f"{ref} に大分類 {' '.join(a.args)} のチケットが無い")
    added = write_table(path, f"段をまたぐ通し：{a.cross}", f"またぐ大分類：{', '.join(a.args)}（締め（close）には求めない。決める人が別に見る）",
                        draft(c, a.cross, mds, list(dict.fromkeys(tids)), "", cross=True))
    print(f"{path}：作った（{added} 行）。またぐ流れを頭から最後まで書き、人が通して結果を付ける")
    return 0


def export(c: Ctx, path: pathlib.Path) -> int:
    cmd = cfg(c)["export"]
    if not cmd:
        raise FlowError("設定 human_check.export（{file} を渡す命令）が無い。外の表に写す台本はプロジェクトが持つ")
    r = subprocess.run(cmd.replace("{file}", shlex.quote(str(path))), shell=True, cwd=c.root,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    print((r.stdout + r.stderr).strip()[-2000:])
    if r.returncode != 0:
        raise FlowError(f"外の表への写し（human_check.export）が失敗（{r.returncode}）")
    print(f"{path} を外の表に写した")
    return 0


def report_lines(c: Ctx) -> list[str]:
    d = table_dir(c)
    if not d.is_dir():
        return []
    closed = c.load().get("closed") or {}
    out = []
    for p in sorted(d.glob("*.md")):
        n = count(read_table(p), cfg(c)['flow_id'], int(cfg(c)['max_flows']))
        if p.name.startswith("cross-"):
            out.append(f"段をまたぐ通し {p.stem[6:]}：OK {n['ok']}/{n['rows']}（NG {len(n['ng'])}・空 {len(n['empty'])}）")
        else:
            mark = "締め済み" if p.stem in closed else "まだ締めていない"
            out.append(f"人の確認 {p.stem}：OK {n['ok']}/{n['rows']}（NG {len(n['ng'])}・空 {len(n['empty'])}）{mark}")
    return out
