"""ticket-flow の段の進め方：レビュー（Q）の報告の読み・記録と、作り手の報告の確かめ（flow.py の一部）

flow.py から分けた（1 ファイル 800 行まで・台帳 R-208・2026-12-03）。振る舞いは変えていない。flow.py がここの名前を全部持ち直すので、
外からは今までどおり flow.<名前> で使える。
"""
from __future__ import annotations

import datetime as dt
import os
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import Ctx, FlowError, now  # noqa: E402
from starting import has_screen  # noqa: E402
from flow_checks import check_changes, check_frozen, check_origin, dirty, merge_files, own_commits, placed_commits  # noqa: E402
import old_stack  # noqa: E402


def verdict(path: pathlib.Path) -> str:
    m = re.search(r"^判定[:：]\s*(\S+)", path.read_text(encoding="utf-8"), re.M)
    if not m:
        raise FlowError(f"報告 {path} に「判定: 合格／差し戻し」の行が無い")
    return m.group(1)


# レビュー（Q）の指摘の「直す所」（design.md「レビューの指摘はそのチケットの中で直す」）
SPLIT_WHY = {"a": "別の区画・別の流れの物", "b": "直しが 1 枚の葉の大きさを超える", "c": "前からある別の場所の問題"}
_FINDING = re.compile(r"^\s*[-・]\s*(\S.*)$")
_HEADING = re.compile(r"^#+\s*(.*?)\s*$")
_WHERE = re.compile(r"直す所\s*[:：]\s*(このチケット|別のチケット)(.*)$")
_SPLIT = re.compile(r"^\s*[（(]\s*([abc])\s*[:：—–\-]\s*([^）)]{2,})")


def review_findings(path: pathlib.Path) -> dict:
    """レビュー（Q）の差し戻しの指摘を「このチケットで直す／別のチケットに切る」に分ける。
    指摘は、見出しがちょうど「指摘」の節（## 指摘）の箇条書き（「- 」の行）だけ。ほかの節（見た所など）は読まない。
    指摘ごとに「直す所: このチケット」か「直す所: 別のチケット（<a|b|c>: <訳>）」を持つ。
    別のチケットに切ってよいのは a 別の区画・別の流れの物／b 直しが葉の大きさ（設定の葉の上限）を超える／c 前からある別の場所の問題 だけ"""
    here, split, bad = [], [], []
    in_findings = False
    for line in path.read_text(encoding="utf-8").splitlines():
        h = _HEADING.match(line)
        if h:
            in_findings = h.group(1) == "指摘"
            continue
        f = _FINDING.match(line)
        if not f or not in_findings:
            continue
        body = f.group(1).strip()
        w = _WHERE.search(body)
        if not w:
            bad.append(f"「{body[:40]}」に「直す所: このチケット／別のチケット（<a|b|c>: <訳>）」が無い")
        elif w.group(1) == "このチケット":
            here.append(body)
        else:
            s = _SPLIT.match(w.group(2))
            if not s:
                bad.append(f"「{body[:40]}」は別のチケットにする理由が無い（a 別の区画・別の流れ／b 葉の大きさを超える／c 前からある別の場所。"
                           "どれでもなければ、このチケットの作る段で直す）")
            else:
                split.append({"finding": body[:w.start()].rstrip(" 　・—-"), "why": s.group(1), "note": s.group(2).strip()})
    if not here and not split and not bad:
        bad.append("「## 指摘」の節に指摘の行（「- 」）が無い")
    return {"here": here, "split": split, "bad": bad}


_TARGET = re.compile(r"^対象[:：]\s*\S+\s+先頭\s+([0-9a-f]{7,40})\b", re.M)


def record_q(x: dict, rep: pathlib.Path) -> dict:
    """レビューの報告を記録する（渡されたら毎回記録し直す）。合格も差し戻しも、読んだ版「対象: <ID> 先頭 <sha>」が要る。
    差し戻しは指摘ごとの「直す所」も要る。欠けた・理由の無い「別のチケット」は記録しない"""
    v = verdict(rep)
    q = {"path": str(rep), "verdict": v, "at": now(), "here": 0, "split": []}
    f = review_findings(rep) if v != "合格" else {"here": [], "split": [], "bad": []}
    m = _TARGET.search(rep.read_text(encoding="utf-8"))
    if not m:
        f["bad"].append("読んだ版の行「対象: <ID> 先頭 <sha>」が無い")
    if f["bad"]:
        raise FlowError("レビューの報告の形が足りない（roles.md のレビューの人の型）：" + " ／ ".join(f["bad"][:6]))
    r = subprocess.run(["git", "-C", str(x["worktree"]), "rev-parse", "--verify", "-q", m.group(1) + "^{commit}"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise FlowError(f"レビューの報告の「対象」の版 {m.group(1)} が {x['worktree']} に無い")
    q.update(here=len(f["here"]), split=f["split"], reviewed=r.stdout.strip())
    lc = x.get("leaf_ci") or {}
    if x.get("one") and lc and not lc.get("ok"):     # 葉の CI の赤と読みの指摘を全部まとめて 1 回（R-249・answer=a498ffa116a7）
        text = rep.read_text(encoding="utf-8")
        lost = [r_ for r_ in lc.get("rows") or [] if r_ not in text]
        if v == "合格" or lost:
            raise FlowError("葉の CI が赤（" + (lc.get("url") or "") + "）。レビューの報告は差し戻しにし、CI の赤を全部指摘に書く"
                            + (f"（無い行：{', '.join(lost[:10])}）" if lost else ""))
    x["Q"] = q
    return q


def carried_only(c: Ctx, x: dict, reviewed: str) -> bool:
    """レビューが読んだ版の後の差分の全部のファイルが、切る段の精査済みの版（cut_reviews の印）と同じ（持ち込みだけ）か"""
    tid = str(x.get("branch") or "").split("/", 1)[-1]
    blobs = ((c.load().get("cut_reviews") or {}).get(tid) or {}).get("blobs") or {}
    wt = str(x["worktree"])
    files = [f for f in subprocess.run(["git", "-C", wt, "diff", "--name-only", "--no-renames", reviewed, "HEAD"], capture_output=True,
                                       text=True).stdout.splitlines() if f.strip()]
    head = lambda f: subprocess.run(["git", "-C", wt, "rev-parse", "-q", "--verify", f"HEAD:{f}"], capture_output=True, text=True).stdout.strip()  # noqa: E731
    return bool(files) and bool(blobs) and all(f in blobs and head(f) == blobs[f] for f in files)


def review_open(x: dict, c: Ctx | None = None) -> str | None:
    """verify → merge と取り込み（merge.py・列・段の枝）の唯一の関門（A3）。入れてよいのは、状態の Q が合格（か、指摘が全部
    理由つきの「別のチケット」）で、Q が読んだ版の後にこの枝の自分のコミットが無いときだけ。入れない理由を返す"""
    q = x.get("Q")
    if not q or not q.get("reviewed"):
        return "レビュー（Q）の記録（判定と「対象: <ID> 先頭 <sha>」）が無い"
    if q.get("verdict") != "合格" and q.get("here"):
        return (f"レビューの指摘（このチケットで直す {q['here']} 件）が残っている。作る段で直し、同じ Q に直した差分を見せて"
                "合格（今の先頭を対象に）をもらう。先に入れて後で別のチケットにはしない（別にするのは理由 a〜c のときだけ）")
    if x.get("one"):                                  # 一本の枝：今の先頭で葉の CI が緑（機械が全部直ったかを確かめる・R-249）
        lc = x.get("leaf_ci") or {}
        tip = subprocess.run(["git", "-C", str(x["worktree"]), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        if lc.get("leaf") != tip or not lc.get("ok"):
            return "葉の CI（段の先頭＋この葉の差・merge.py --queue が出す）が今の先頭で緑でない" + (f"（{lc.get('url')}）" if lc.get("url") else "")
    upto = "HEAD"   # 段の枝とのぶつかりは段の側で解く（葉の枝は変わらない・stagefix）
    r = subprocess.run(["git", "-C", str(x["worktree"]), "rev-list", "--count", "--first-parent", "--no-merges",
                        f"{q['reviewed']}..{upto}"], capture_output=True, text=True)
    n = int(r.stdout.strip() or 0) if r.returncode == 0 else 1
    if n and c and carried_only(c, x, q["reviewed"]):
        n = 0                                         # 前のレビューの後は切る段の精査済みの版を持ち込んだだけ：レビューをやり直さない（2026-12-05 PM10）
    if n:
        return f"Q が読んだ版 {q['reviewed'][:8]} の後に、この枝のコミットが {n} 本ある。その差分を同じ Q に見せて、今の先頭で合格をもらう"
    solved = merge_files(c, pathlib.Path(x["worktree"]), f"{q['reviewed']}..{upto}") if c else []
    if solved:
        return (f"Q が読んだ版 {q['reviewed'][:8]} の後に、段の枝と合わせて解いたコミットがある（{', '.join(solved[:8])}）。"
                f"解いた所を同じ Q に見せて（git log -p --first-parent --diff-merges=remerge {q['reviewed'][:8]}..HEAD）、今の先頭で合格をもらう")
    return None


SELF_TS = ("行", "決定", "検査")   # 作り手（実装の担当）が読んで確かめる 3 つ。重い確かめはしない（画面と試験は段の全部の CI と人の確認）


def self_missing(path: pathlib.Path, items: tuple) -> list[str]:
    """作り手の確かめの報告で、「- <項目>: <中身か、該当なしとその訳>」の行が無い項目"""
    text = path.read_text(encoding="utf-8")
    return [k for k in items if not re.search(rf"^\s*[-・]\s*{k}\s*[:：]\s*\S.{{5,}}", text, re.M)]


def build_left(c: Ctx, tid: str, wt: pathlib.Path, x: dict) -> list[str]:
    """build → verify の前に作り手が直す物を全部（1 回で出す）。CI は待たない（チケットごとの CI は流さない）"""
    import drift  # noqa: PLC0415
    sp = pathlib.Path((x.get("self") or {}).get("path") or "/nonexistent")
    if not sp.is_file():
        return ["作り手の確かめの報告（--self・行・決定・検査）が無い"]
    base = old_stack.base(c, wt, x)
    mine = __import__("leaf_rules").problems(c, tid, wt, x, base)   # 決まりの台帳の決まり（R-021・R-161・R-163・R-169 ほか・leaf_rules.py の頭）
    tp = c.ticket_path(tid, wt)
    said, tmd = sp.read_text(encoding="utf-8") if sp.is_file() else "", tp.read_text(encoding="utf-8") if tp.is_file() else ""
    mine_shas = [sha for sha, _at, subj in own_commits(c, wt, x) if subj.startswith(f"{tid} ") and sha not in placed_commits(x)]
    late = [e for e in drift.hits(c, x["history"][0]["at"], drift.authored_diff(c, wt, base, mine_shas) + tmd, has_screen(c, tmd, tid))
            if e["mark"] not in said]
    if late:
        mine.append(f"始めた後に変わった決めごとが当たる：{drift.say(late)}。直して、作り手の報告に印ごとに直した所か当たらない訳を書く")
    for chk in (lambda: check_origin(c, tid, wt, x), lambda: check_changes(c, tid, wt, c.ticket(tid, wt), x),
                lambda: check_frozen(c, tid, wt, x)):
        try:
            chk()
        except FlowError as e:
            mine.append(str(e))
    if dirty(wt):
        mine.append(f"コミットしていない変更がある：{', '.join(dirty(wt))[:200]}")
    return mine
