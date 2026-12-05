"""葉を 1 本ずつ見ると正しいのに、版の葉を合わせると壊れる物を切る段で止める（2026-12-04 代表「徹底して・汎用で」・v1.0.4 の段の CI の赤の大半）。
どれも関門の一覧（gate.py）から呼ぶ。命令と欄の名前は設定（decided.py の表：無ければ止める・持たないなら答えの番号つきで外す）。

  owners       版の中で口・試験・部品・トークンの持ち主は 1 本：設定 cut.owned_fields の頭の欄の値を、版のほかの葉と照らす（依存でも二重は赤・R-228）
  integration  版の全部の葉を合わせた下書きの木（切る段の枝＝本線＋版の全部の葉のチケット・試験・契約の断片）で、設定 cut.integration_check の
               命令（プロジェクトの作り手と照らし：生成の名前・連番・正本に無い値）を 1 回流す。同じ版の結果は使い回す（R-229）
  big_files    変えるファイルが上限（設定 cut.big_file_lines・既定 700 行）を超えるのに「## 分ける手順」（cut.split_heading）が無ければ赤。
               数えるのは書くコードだけ：生成物（changes_ignore）・錠（cut.lock_files）・足すだけの台帳（catch_up.union）・チケットの md・
               設定 cut.big_file_skip（glob。プロジェクトの 800 行の検査が外す物と同じ並びを書く）は数えない
  owner_lines  flow.py report：版の全部で持ち主の二重を類として数える（⑧）
"""
from __future__ import annotations

import pathlib
import re
import subprocess

from common import FlowError, git, header_list, header_scalar, now


DATA = ["*.md", "*.json", "*.jsonl", "*.csv", "*.tsv", "*.yaml", "*.yml", "*.txt", "*.lock", "*.svg"]   # 書くコードでないデータ・文書・台帳（言語に依らない形式・既定で数えない）


def _vals(md: str, key: str) -> list[str]:
    v = header_list(md, key)
    if v is not None:
        return [x for x in v if x]
    s = header_scalar(md, key)
    return [s] if s else []


def clashes(c, ref: str) -> list[tuple[str, str, list[str]]]:
    """版 ref の葉（本線に入っていない・済んでいない）で、cut.owned_fields の同じ値を持つ葉が 2 本以上：(欄, 値, [葉])"""
    import cutcheck  # noqa: PLC0415
    fields = (c.cfg.get("cut") or {}).get("owned_fields") or []
    leaves = cutcheck.siblings_in(c, ref, "")
    out = []
    for f in fields:
        own: dict[str, list[str]] = {}
        for tid, (md, _t) in sorted(leaves.items()):
            for v in _vals(md, f):
                own.setdefault(v, []).append(tid)
        out += [(f, v, ts) for v, ts in sorted(own.items()) if len(ts) > 1]
    return out


def owners(c, tid: str, ref: str) -> None:
    import decided  # noqa: PLC0415
    if not decided.need(c, "R-228"):
        return
    mine = [(f, v, ts) for f, v, ts in clashes(c, ref) if tid in ts]
    if mine:
        raise FlowError(f"{tid} は版の中で持ち主が二重（R-228）：" + " ／ ".join(f"{f}: {v}（{', '.join(ts)}）" for f, v, ts in mine[:12])
                        + "。持ち主を 1 本に決め、ほかの葉は依存にして頭の欄から外す（切る段で）")


def integration(c, ref: str) -> None:
    """版の下書きの木で cut.integration_check を流す（同じ版の結果は使い回す・赤も）"""
    import decided  # noqa: PLC0415
    if not decided.need(c, "R-229"):
        return
    import cutcheck  # noqa: PLC0415
    cmd = str((c.cfg.get("cut") or {}).get("integration_check"))
    sha = git(c.root, "rev-parse", ref)
    key = f"{sha}|{cmd}"
    st = c.load()
    rec = (st.get("cut_integration") or {}).get(ref)
    if not rec or rec.get("key") != key:
        with cutcheck.cut_tree(c, ref) as tree:
            r = subprocess.run(cmd.replace("{ref}", ref), shell=True, cwd=tree, capture_output=True, text=True, errors="replace")
        rec = {"key": key, "ok": r.returncode == 0, "tail": "\n".join((r.stdout + r.stderr).strip().splitlines()[-15:]), "at": now()}
        with c.locked() as s2:
            s2.setdefault("cut_integration", {})[ref] = rec
    if not rec["ok"]:
        raise FlowError(f"版 {ref}（{sha[:8]}）の全部の葉を合わせた下書きの木で、cut.integration_check が赤（R-229・生成の名前・連番・正本に無い値は"
                        f"この木で出た物だけを書く）：\n  {rec['tail']}")


def big_files(c, tid: str, ref: str, md: str, t: dict) -> None:
    cc = c.cfg.get("cut") or {}
    lim = int(cc.get("big_file_lines") or 700)
    heading = cc.get("split_heading") or "分ける手順"
    if re.search(rf"^#+\s*{re.escape(heading)}\s*$\n+\s*\S", md, re.M):
        return
    import cutcheck  # noqa: PLC0415
    from common import path_hits  # noqa: PLC0415
    skip = [*DATA, *(cc.get("big_file_skip") or []), *(c.cfg.get("changes_ignore") or []), *cutcheck.lock_files(c),
            *((c.cfg.get("catch_up") or {}).get("union") or []), c.cfg["tickets"]["dir"].rstrip("/") + "/**"]
    big = []
    for f in [*(t.get("changes") or []), *(t.get("tests") or [])]:
        if any(path_hits(f, g) or pathlib.PurePosixPath(f).name == g for g in skip):
            continue                                  # 書くコードでない物（生成物・錠・足すだけの台帳・チケットの md・設定 cut.big_file_skip）は数えない
        r = subprocess.run(["git", "-C", str(c.root), "show", f"{ref}:{f}"], capture_output=True)
        n = r.stdout.count(b"\n") if r.returncode == 0 else 0
        if n > lim:
            big.append(f"{f}（{n} 行）")
    if big:
        raise FlowError(f"{tid} が変えるファイルが {lim} 行を超える：{', '.join(big[:8])}。「## {heading}」に分け方（どこを別のファイルに移すか）を書く"
                        "（作る段の 800 行の決まりで初めて止まらないように・切る段で）")


def owner_lines(c) -> list[str]:
    """report：版ごとの持ち主の二重（類として数える）"""
    if not (c.cfg.get("cut") or {}).get("owned_fields"):
        return []
    out = []
    for ref in git(c.root, "for-each-ref", "--format=%(refname:short)", "refs/heads/c/").split():
        cl = clashes(c, ref)
        if cl:
            out.append(f"版 {ref[2:]} の持ち主の二重 {len(cl)} 件：" + " ／ ".join(f"{f}: {v}（{', '.join(ts)}）" for f, v, ts in cl[:10]))
    return out
