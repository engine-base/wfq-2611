"""本線に入った後の直し（references/design.md「本線に入った後の直し」・決める人 answer=8a71fd030939）。

本線に入る前の赤・NG は、その葉を作る段に戻す（今のとおり）。本線に入った後に見つかった物（human_check.when: after_main の NG・
使っていて見つかった不具合）は、done の葉を戻せないので、リリースの版の段（設定 fix.stage_rx・例 v1.0.1）に新しいチケットを切る。
版の段も同じ段の締め（全部の CI → staging → 人の確認 → 本線）を通す。人の確認は本線の前に通す（元の NG を通し直してから入れる）。

  check_ticket   cut-review と start --cut：版の段のチケットが、種類（バグ・改修・改善）と 4 つの節（何が起きたか・同じ形の所の検索・
                 CI が拾わなかった訳と次は拾う行・決める人に聞くこと）を持つか。改修は決める人の答えの番号が記録に在るか
  link_problems  人の確認の NG の「→ <ID>」：done の葉を指したら止める。after_main の段では版の段の直しのチケットだけを指す
  ng_refs        直しのチケットの「何が起きたか」の NG: <段>/<行ID>（版の段の人の確認が、その行と流れを通し直す行を持つ）
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess

from common import FlowError, git, header_scalar

KINDS = {"バグ": "決めどおりに動かない", "改修": "決めを変えて直す（決める人の答えが要る）", "改善": "決めの範囲で良くする"}
HEADINGS = {"what": "何が起きたか", "why_ci": "CI が拾わなかった訳", "ask": "決める人に聞くこと"}
DEFAULTS = {"stage_rx": r"^v\d+\.\d+\.\d+$", "kind_field": "fix_kind", "answer_field": "answer", "headings": HEADINGS}
NG_REF = re.compile(r"NG\s*[:：]\s*([^\s/|]+)/([A-Za-z][\w]*-\d+)")
SEARCH = re.compile(r"^```search[ \t]*\n(.*?)^```", re.M | re.S)
SEARCH_LINE = re.compile(r"^\s*(git grep|grep|rg)\b.*?(\d+)\s*件", re.M)


def cfg(c) -> dict | None:
    """設定 fix（無い・none なら None）"""
    v = c.cfg.get("fix")
    if not isinstance(v, dict):
        return None
    return {**DEFAULTS, **v, "headings": {**HEADINGS, **(v.get("headings") or {})}}


def is_version(c, stage: str) -> bool:
    f = cfg(c)
    name = stage[2:] if stage.startswith("c/") else stage
    if not (f and name):
        return False
    import cutstage  # noqa: PLC0415  係の枝 c/<版>-<係> も版の段（設定 cut.lane_rx）
    return any(re.search(f["stage_rx"], n) for n in (name, cutstage.lane_base(c, name)))


def section(md: str, heading: str) -> str | None:
    """「## <heading>」の中身（次の ## まで）。節が無ければ None"""
    m = re.search(rf"^##\s*{re.escape(heading)}\s*$(.*?)(?=^##\s|\Z)", md, re.M | re.S)
    return m.group(1).strip() if m else None


def ng_refs(c, md: str) -> list[str]:
    f = cfg(c)
    what = section(md, f["headings"]["what"]) if f else None
    return [f"{a}/{b}" for a, b in NG_REF.findall(what or "")]


def answer_ids(c, ref: str | None) -> set[str]:
    """決める人の答えの番号：手元の記録（設定 answers）と、設定 cut.answers の記録（切る段の枝の版）"""
    texts = []
    p = c.root / (c.cfg.get("answers") or ".ticket-flow/answers.jsonl")
    if p.is_file():
        texts.append((p.read_text(encoding="utf-8", errors="replace"), "id"))
    a = (c.cfg.get("cut") or {}).get("answers")
    if isinstance(a, dict) and a.get("file") and ref:
        r = subprocess.run(["git", "-C", str(c.root), "show", f"{ref}:{a['file']}"], capture_output=True, text=True, encoding="utf-8")
        texts.append((r.stdout if r.returncode == 0 else "", a.get("key") or "id"))
    out: set[str] = set()
    for text, key in texts:
        for ln in text.splitlines():
            try:
                out.add(str(json.loads(ln).get(key)))
            except (ValueError, AttributeError):
                continue
    return out


def check_ticket(c, tid: str, md: str, t: dict, ref: str) -> dict | None:
    """版の段のチケットの形。版の段でないチケットが種類を持てば止める（直しは版の段に入れる）。当たらないなら None"""
    f = cfg(c)
    if not f:
        return None
    kind = header_scalar(md, f["kind_field"])
    if not is_version(c, ref):
        if kind:
            raise FlowError(f"{tid} は直しのチケット（{f['kind_field']}: {kind}）なのに版の段でない枝 {ref} にある。"
                            f"本線に入った後の直しは版の段（名前の形 {f['stage_rx']}・切る段の枝 c/<版>）に切る")
        return None
    h = f["headings"]
    probs = []
    if kind not in KINDS:
        probs.append(f"頭の欄 {f['kind_field']} が無いか形に合わない（{'／'.join(f'{k}＝{v}' for k, v in KINDS.items())}）")
    if kind == "改修":
        ans = header_scalar(md, f["answer_field"])
        if not ans:
            probs.append(f"改修は決める人の答えが要る：頭の欄 {f['answer_field']} に答えの番号を書く")
        elif ans not in answer_ids(c, ref):
            probs.append(f"頭の欄 {f['answer_field']} の答え {ans} が答えの記録に無い")
    what = section(md, h["what"])
    refs = NG_REF.findall(what or "")
    if not what:
        probs.append(f"「## {h['what']}」が無い（人の確認の NG なら「- NG: <段>/<行ID>」、使っていて見つけたなら不具合の文と「再現の手順」）")
    elif not refs and not re.search(r"再現.*?\n\s*(?:[-*]|\d+[.)．])\s*\S", what, re.S):
        probs.append(f"「## {h['what']}」に NG の行（- NG: <段>/<行ID>）も再現の手順（「再現の手順」の後に 1 行ずつ）も無い")
    for stage, row in refs:
        probs += ng_row_problems(c, stage, row)
    blocks = SEARCH.findall(md)
    if not any(SEARCH_LINE.search(b) for b in blocks):
        probs.append("同じ形の所を全部出す検索の命令と件数が無い（```search の囲みに「git grep -n '<…>' -- <範囲>  → <N> 件」。精査が数え直す）")
    why = section(md, h["why_ci"])
    rows = t.get("rows") or []
    if not why:
        probs.append(f"「## {h['why_ci']}」が無い（CI が拾わなかった訳と、次は拾う試験の行）")
    elif not rows or not any(r in why for r in rows):
        probs.append(f"「## {h['why_ci']}」に、次は拾う試験の行 ID（行の表の行）が無い。行の表に 1 行以上足し、その ID を書く")
    if not section(md, h["ask"]):
        probs.append(f"「## {h['ask']}」が無いか空（無ければ「無し」と書く）")
    if probs:
        raise FlowError(f"{tid} は版の段（{ref}）の直しのチケットの形に足りない：" + " ／ ".join(probs))
    return {"ok": True, "kind": kind, "ng": [f"{a}/{b}" for a, b in refs]}


def ng_row_problems(c, stage: str, row: str) -> list[str]:
    import human  # noqa: PLC0415
    path = human.group_path(c, stage)
    if not path.is_file():
        return [f"NG の行 {stage}/{row}：人の確認の表 {path.relative_to(c.root)} が無い"]
    hit = [r for r in human.read_table(path) if r["id"] == row]
    if not hit:
        return [f"NG の行 {stage}/{row} が表 {path.relative_to(c.root)} に無い"]
    if hit[0]["result"].upper() != "NG":
        return [f"{stage}/{row} は NG でない（結果 {hit[0]['result'] or '空'}）"]
    return []


def version_cut(c, tid: str) -> str | None:
    """チケットの md がある版の段の切る段の枝（c/<版>）。無ければ None"""
    md_path = c.ticket_path(tid, pathlib.Path(".")).as_posix()
    for ref in git(c.root, "for-each-ref", "--format=%(refname:short)", "refs/heads/c/").split():
        if is_version(c, ref) and subprocess.run(["git", "-C", str(c.root), "cat-file", "-e", f"{ref}:{md_path}"],
                                                 capture_output=True).returncode == 0:
            return ref
    return None


def link_problems(c, group: str, rows: list[dict], when: str) -> list[str]:
    """NG の行の「→ <ID>」の行き先：done の葉は戻せない。after_main の段では版の段の直しのチケットだけ"""
    import human  # noqa: PLC0415
    tk = c.load().get("tickets") or {}
    out = []
    for r in rows:
        if r["result"].upper() != "NG":
            continue
        for tid in human.LINK.findall(r["memo"]):
            if (tk.get(tid) or {}).get("stage") == "done":
                out.append(f"{r['id']} → {tid} は本線に入った葉（done）で戻せない。版の段に直しのチケットを切り「→ <その ID>」にする")
            elif when == "after_main" and not version_cut(c, tid):
                out.append(f"{r['id']} → {tid} は版の段の直しのチケットでない（本線に入った後の NG は版の段 c/<版> に切ったチケットを指す）")
    return out


def stage_tickets(c, group: str) -> dict[str, str]:
    """版の段のチケット：切る段の枝 c/<版> にあり、頭の欄に種類を持つ物（無ければ本線）"""
    import human  # noqa: PLC0415
    f = cfg(c)
    ref = f"c/{group}"
    have = subprocess.run(["git", "-C", str(c.root), "rev-parse", "-q", "--verify", f"refs/heads/{ref}"], capture_output=True).returncode == 0
    mds = human.tickets_at(c, ref if have else c.mainline)
    return {t: m for t, m in mds.items() if header_scalar(m, f["kind_field"])}


def config_problems(cfg_all: dict) -> list[str]:
    v = cfg_all.get("fix")
    if v is None:
        return ["設定 fix（本線に入った後の直し：版の段の名前の形 stage_rx・種類の頭の欄 kind_field・改修の答えの頭の欄 answer_field）が無い。"
                "使わないなら fix: \"none: <訳>\"（design.md「本線に入った後の直し」）"]
    if isinstance(v, str):
        return [] if v.startswith("none:") and v[5:].strip() else ["fix は {stage_rx, kind_field, answer_field} か \"none: <訳>\" にする"]
    if not isinstance(v, dict):
        return ["fix は {stage_rx, kind_field, answer_field} か \"none: <訳>\" にする"]
    try:
        re.compile(v.get("stage_rx") or DEFAULTS["stage_rx"])
    except re.error as e:
        return [f"fix.stage_rx が正規表現でない：{e}"]
    return []
