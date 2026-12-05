"""段の枝と段の締め（references/design.md「4 つの決め」「段の締め」）。mergeq.main（merge.py --queue）から段ごとに呼ぶ。

- 段＝葉を始めた切る段の枝（状態の cut）。段の枝は i/<段>（無ければ本線から作る）。段に属さない葉（--cut なし）は、依存する葉がいる
  いちばん早い段、いなければ PM の段（stage.pm_stage）に入れる（assign_loose）
- merge の段に来た葉は来た順に、持ち物だけを段の枝に入れる（enter・merge._merge_in）。ぶつかった葉は merge の段のまま、作った人が段の側で
  直す（stagefix）。先回り（mergeq.ahead）で次の葉を先に合わせておく
- 段の葉が全部入ったら「本線＋この段」の木で全部の CI を 1 回（毎回全部）。チケットごとに照らし、赤のチケットだけを作る段に戻す。
  依存の葉がほかの段にいれば、その段が本線に入るまで待つ。設定 stage.integration なら、段から本線は統合の枝（integq・葉から段と同じ作り）
- 全部緑なら staging → 人が通す確認（必ず）→ 本線。段を締めた記録を書く
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import time

from common import Ctx, FlowError, git, header_scalar, now, parse_ticket, record, remove_worktree, tree_of
import ci as ci_mod
import merge as merge_mod
import mergeq
import pmcall


def stage_of(tid: str, x: dict) -> str:
    """葉の段：別の段に移した段（stage_to・stage-move）、無ければ始めた切る段の枝（cut）。段に属さない葉（--cut なし）は、段の枝に
    入れたときの段か、run が決めて状態に書いた段（stage_cut・assign_loose）。まだ決まっていなければ空"""
    return x.get("stage_to") or x.get("cut") or (x.get("staged") or {}).get("cut") or x.get("stage_cut") or ""


def pm_stage(c: Ctx) -> str | None:
    """PM の段（設定 stage.pm_stage・1 つ）：依存する葉がどの段にもいない、段に属さない葉を入れる"""
    name = str((c.cfg.get("stage") or {}).get("pm_stage") or "").strip()
    return (name if name.startswith("c/") else f"c/{name}") if name else None


def _order(cut: str) -> list:
    """段の早さ：段の名前の順（数字は数として・段4 は 段13 より早い）"""
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", stage_name(cut))]


def assign_loose(c: Ctx, st: dict) -> tuple[dict[str, str], dict[str, str]]:
    """段に属さない葉（--cut なしで始めた・まだ段の枝に入っていない）の段を決める（2026-11-24 決める人 answer=003e24dc096c）：
    その葉に依存する葉がいる段（依存する葉も段に属さなければ、その葉の段をたどる）のうち、いちばん早い段。
    依存する葉がいなければ PM の段（stage.pm_stage）。(葉 → 段, 葉 → 決められない訳) を返す"""
    tk = st.get("tickets") or {}
    loose = [t for t, y in tk.items() if not y.get("cut") and not y.get("one") and not y.get("staged") and y.get("stage") != "done"]   # 一本の枝は版が決まっている
    if not loose:
        return {}, {}
    tdir, pat = c.cfg["tickets"]["dir"], c.cfg["tickets"]["file"]
    pre, suf = pat.split("{id}", 1)
    in_main = set(git(c.root, "ls-tree", "--name-only", f"{c.mainline}:{tdir}", check=False).split())
    home: dict[str, str] = {}                       # 依存する側の葉 → その段（切る段の葉）
    deps: dict[str, list[str]] = {}
    cuts = {y["cut"] for y in tk.values() if y.get("cut")} | {r.get("ref") for r in (st.get("cut_reviews") or {}).values() if r.get("ref")} \
        | set(git(c.root, "for-each-ref", "--format=%(refname:short)", "refs/heads/c/").split())   # まだ始めていない葉の切る段も
    for cut in sorted(cuts):
        if not exists(c, cut):
            continue
        for n in git(c.root, "ls-tree", "--name-only", f"{cut}:{tdir}", check=False).split():
            if not (n.startswith(pre) and n.endswith(suf)) or n in in_main:
                continue
            t = n[len(pre):len(n) - len(suf)] if suf else n[len(pre):]
            y = tk.get(t)
            if y is not None and (y.get("stage") == "done" or not y.get("cut")):
                continue
            home.setdefault(t, y["cut"] if y is not None else cut)
            deps.setdefault(t, parse_ticket(git(c.root, "show", f"{cut}:{tdir}/{n}", check=False), t, c.cfg).get("depends_on") or [])
    for t, y in tk.items():                         # 段に属さない葉どうしの依存（作業場所の md）
        if not y.get("cut") and y.get("stage") != "done" and y.get("worktree"):
            try:
                deps[t] = c.ticket(t, pathlib.Path(y["worktree"])).get("depends_on") or []
            except (FlowError, OSError):
                deps.setdefault(t, [])
            if y.get("staged"):
                home[t] = stage_of(t, y)
    needers: dict[str, set[str]] = {}
    for who, ds in deps.items():
        for d in ds:
            needers.setdefault(d, set()).add(who)
    memo: dict[str, str | None] = {}

    def find(t: str, seen: frozenset) -> str | None:
        if t in home:
            return home[t]
        if t in memo:
            return memo[t]
        cands = [s for s in (find(w, seen | {t}) for w in sorted(needers.get(t, ())) if w not in seen) if s]
        memo[t] = min(cands, key=_order) if cands else None
        return memo[t]
    out, why = {}, {}
    pm = pm_stage(c)
    for t in loose:
        got = find(t, frozenset()) or pm
        if got:
            out[t] = got
        else:
            why[t] = "段に属さない葉で、依存する葉がどの段にもいない。入れる PM の段の設定 stage.pm_stage が無い（ticket-flow.yaml に書く）"
    return out, why


def branch_of(cut: str) -> str:
    return "i/" + (cut[2:] if cut.startswith("c/") else cut)


def stage_name(cut: str) -> str:
    return cut[2:] if cut.startswith("c/") else cut


def exists(c: Ctx, ref: str) -> bool:
    return subprocess.run(["git", "-C", str(c.root), "rev-parse", "-q", "--verify", f"refs/heads/{ref}"], capture_output=True).returncode == 0


def members(c: Ctx, cut: str) -> list[str]:
    """段の葉：切る段の枝のチケットのうち、子を持つ親と、md が本線にもう在る物（段より前のチケット・入った葉）と、
    ほかの切る段から始めた葉（切る段の枝を別の切る段の枝から切ると、その段の md も写っている）を除いた物。
    まだ始めていない葉の md は本線に無いので取りこぼさない。段に属さない葉で、この段に決まった物（stage_of）も足す"""
    started = c.load().get("tickets", {})
    loose = sorted(t for t, y in started.items() if (not y.get("cut") or y.get("stage_to")) and y.get("stage") != "done" and stage_of(t, y) == cut)
    if not exists(c, cut):
        return loose                                 # 切る段の枝の無い段（PM の段）：決まった葉だけ
    tk = c.cfg["tickets"]
    pre, suf = tk["file"].split("{id}", 1)
    key = (tk.get("fields") or {}).get("parent") or "parent"
    names = git(c.root, "ls-tree", "--name-only", f"{cut}:{tk['dir']}", check=False).split()
    in_main = set(git(c.root, "ls-tree", "--name-only", f"{c.mainline}:{tk['dir']}", check=False).split())
    ids, parents = [], set()
    for n in names:
        if not (n.startswith(pre) and n.endswith(suf)):
            continue
        tid = n[len(pre):len(n) - len(suf)] if suf else n[len(pre):]
        if n not in in_main and (tid not in started or stage_of(tid, started[tid]) == cut):
            ids.append(tid)
        p = header_scalar(git(c.root, "show", f"{cut}:{tk['dir']}/{n}", check=False), key)
        if p:
            parents.add(p)
    return [t for t in ids if t not in parents] + [t for t in loose if t not in ids]


def conflicted(c: Ctx, a: str, b: str) -> list[str]:
    """a と b を git の 3 方向で合わせたときにぶつかるファイル（merge-tree・木は書くが枝は動かさない）"""
    r = subprocess.run(["git", "-C", str(c.root), "merge-tree", "--write-tree", "--name-only", a, b],
                       capture_output=True, text=True)
    lines = r.stdout.splitlines()[1:]
    hit = [] if r.returncode == 0 else ([f for f in lines[:lines.index("")] if f] if "" in lines else [f for f in lines if f])
    # merge driver（.gitattributes の merge=）を持つファイルは、片方を取ってもぶつかりに出ない。両方が変えた物は見る対象に足す
    both = set(git(c.root, "diff", "--name-only", git(c.root, "merge-base", a, b), a).split()) & \
        set(git(c.root, "diff", "--name-only", git(c.root, "merge-base", a, b), b).split())
    if both:
        attr = subprocess.run(["git", "-C", str(c.root), "check-attr", "merge", "--", *sorted(both)],
                              capture_output=True, text=True).stdout.splitlines()
        hit += [ln.split(": merge: ")[0] for ln in attr if ": merge: " in ln and not ln.endswith(("unspecified", "unset"))]
    return sorted(set(hit))


def mb(c: Ctx, a: str, b: str) -> str:
    return git(c.root, "merge-base", a, b)


def dep_state(c: Ctx, st: dict, d: str, wt: pathlib.Path, cut: str) -> str | None:
    """依存 d が、段を本線に入れる妨げか（同じ段の葉か、本線に入っていれば妨げでない）。妨げなら理由"""
    if merge_mod.dep_done(c, st, d, wt):
        return None
    y = st["tickets"].get(d)
    if y is not None and stage_of(d, y) == cut:
        return None                                  # 同じ段の葉：段と一緒に本線へ入る
    return f"依存 {d} がまだ本線に入っていない（段 {stage_of(d, y) if y is not None else '—'}）"


def set_ref(c: Ctx, ref: str, sha: str) -> None:
    subprocess.run(["git", "-C", str(c.root), "update-ref", f"refs/heads/{ref}", sha], check=True,
                   env={**os.environ, "TICKET_FLOW_MERGE": "1"}, capture_output=True)


def drop_branch(st: dict, cut: str, c: Ctx, why: str, by: str = "PM") -> str:
    """段の枝を捨てて組み直す（状態の鍵の中で呼ぶ）。段の葉の staged と直しの記録 fixing を外し（merge の段の葉は次の回で本線から
    入れ直す・持ち物だけが入るので葉は作り直さない）、読んでいない直した所を捨て、訳と古い先頭（refs/ticket-flow/reset/<段>/<n>）を残す"""
    import stagefix  # noqa: PLC0415
    ib = branch_of(cut)
    old = git(c.root, "rev-parse", "-q", "--verify", f"refs/heads/{ib}", check=False)
    mine = [y for t, y in st["tickets"].items() if stage_of(t, y) == cut]
    dropped = len(stagefix.unread(st, cut))
    for y in mine:
        y.pop("staged", None)
        stagefix.drop_desk(c, y.pop("fixing", None))   # 段の側の使い捨ての作業場所も消す（解き方の記録は残る：入れ直すと当たる）
    stagefix.drop_desk(c, (st.get("stage_fix") or {}).pop(cut, None))
    r = (st.get("stage_reads") or {}).get(cut)
    if r:
        r["items"], r["read"] = [], 0
    resets = st.setdefault("stage_resets", {}).setdefault(cut, [])
    resets.append({"at": now(), "by": by, "why": why, "old": old, "unread_dropped": dropped})
    keep = f"refs/ticket-flow/reset/{stage_name(cut)}/{len(resets)}" if old else ""
    if keep:
        git(c.root, "update-ref", keep, old)
    subprocess.run(["git", "-C", str(c.root), "branch", "-D", ib], capture_output=True)
    return keep


def reset(c: Ctx, cut: str, why: str, by: str = "PM") -> None:
    with c.locked() as st:
        keep = drop_branch(st, cut, c, why, by)
    print(f"段の枝 {branch_of(cut)} を組み直す：{why}" + (f"（古い先頭は {keep}）" if keep else ""))


def cmd_stage_reset(c: Ctx, a) -> None:
    """PM：段の枝を本線から組み直す（flow.py stage-reset <段> --why <訳>）。その段の取り込みが流れていれば止める（段の鍵）"""
    cut = a.stage if a.stage.startswith("c/") else f"c/{a.stage}"
    if not (a.why or "").strip():
        raise FlowError("stage-reset には --why <組み直す訳> が要る（記録 stage_resets に残す）")
    import integq  # noqa: PLC0415
    if cut == integq.INTEG:                          # 統合の枝を組み直す（入れた段は元から入れ直す）
        lk = mergeq.stage_lock(c, cut)
        if lk is None:
            raise FlowError("統合の枝の取り込み（merge.py --queue）が流れている。止めてから stage-reset を流す")
        with lk:
            integq.reset(c, a.why.strip())
        return
    st = c.load()
    if not exists(c, branch_of(cut)) and not any(y.get("staged") and stage_of(t, y) == cut for t, y in st["tickets"].items()):
        raise FlowError(f"段 {stage_name(cut)} に段の枝 {branch_of(cut)} も入った葉も無い（組み直す物が無い）")
    lk = mergeq.stage_lock(c, cut)                 # その段の鍵だけ（ほかの段の取り込みは止めない）
    if lk is None:
        raise FlowError(f"段 {stage_name(cut)} の取り込み（merge.py --queue）が流れている。止めてから stage-reset を流し、組み直したらまた流す")
    with lk:
        reset(c, cut, a.why.strip(), (a.by or "PM").strip())
    print("段の葉は merge の段のまま、次の merge.py --queue で本線から入れ直す（葉の持ち物だけが入るので、葉は作り直さない）")


def stale(c: Ctx, st: dict, cut: str) -> str | None:
    """段の枝の中身が状態と合わない（段の枝が消えた・葉の枝が段の枝に入れた版を含まない＝書き換えた）。
    赤で作る段に戻った葉は合わなくない：直して戻れば、段の枝に入れ直す（前の回の赤の行と変えた所だけを流し直すため、段の枝は捨てない）"""
    staged = [(t, y) for t, y in st["tickets"].items() if y.get("staged") and stage_of(t, y) == cut]
    if staged and not exists(c, branch_of(cut)):
        return f"段の枝 {branch_of(cut)} が無い"
    for tid, y in staged:
        if not mergeq.has(c, y["staged"]["leaf"], y["branch"]):
            return f"{tid} の枝が、段の枝に入れた版を含まない（書き換えた）"
    return None


def stage_tree(c: Ctx, tid: str, branch: str, head: str) -> tuple[str, list[str], str, list[str]]:
    """段の枝の先頭 head に葉の持ち物を合わせた木を作る（枝は動かさない・先回りでも同じ・merge._merge_in）。
    (新しい先頭, [], 合わせた葉の版, 記録した解き方で解けたファイル)。解けないぶつかりは merge.Clash"""
    leaf = git(c.root, "rev-parse", branch)
    solved: list[str] = []
    new = mergeq.build_tree(c, tid, leaf, head, solved=solved)
    return new, [], leaf, sorted(solved)


ENTRY = (("R-230", "copy_cmd", "写しの検査", "共通の部品を使うか、共通の部品の葉を依存にして直す"),
         ("R-236", "entry_check", "型の検査", "型の赤を全部直す（1 回で全部の赤を出す命令を先に）"))


def entry_red(c: Ctx, cut: str, onto: str, sha: str) -> str | None:
    """段の枝に入れる前の検査（設定 stage.copy_cmd：速い写しの検査・R-230／stage.entry_check：段の木の型の検査・R-236）。{sha} 入れた後の版・
    {files} 葉が変えたファイル。最初の赤の訳（その葉を CI を待たずに作る段に戻す）"""
    import decided  # noqa: PLC0415
    import shlex  # noqa: PLC0415
    files = [f for f in git(c.root, "diff", "--name-only", "--no-renames", onto, sha).splitlines() if f.strip()]
    for rid, key, what, fix in ENTRY:
        if not decided.need(c, rid):
            continue
        cmd = str((c.cfg.get("stage") or {}).get(key)).replace("{sha}", sha).replace("{files}", " ".join(shlex.quote(f) for f in files))
        r = subprocess.run(cmd, shell=True, cwd=c.root, capture_output=True, text=True, errors="replace")
        if r.returncode != 0:
            return (f"段 {cut} に入れる前の{what}（stage.{key}）が赤：{' ／ '.join((r.stdout + r.stderr).strip().splitlines()[-8:])}。"
                    f"{fix}（CI を待たずに作る段に戻した・{rid}）")
    return None


def put_in(c: Ctx, cut: str, tid: str, sha: str, leaf: str, auto: list[str], solved: list[str], expect: str, took: float = 0.0) -> bool:
    """段の枝を sha に進める（段の枝を進める唯一の所・状態の鍵の中で、段の枝の先頭が expect のままのときだけ）。
    直した所（段リーダーが解いた所・記録した解き方で解けた所）と機械が合わせた所を、段の CI の前に読む物に足す"""
    import stagefix  # noqa: PLC0415
    ib = branch_of(cut)
    with c.locked() as s2:
        if git(c.root, "rev-parse", "-q", "--verify", f"refs/heads/{ib}", check=False) != expect:
            return False                             # 段の枝が外で動いた：次の回で合わせ直す
        y = s2["tickets"][tid]
        fx = y.get("fixing") or {}
        timing = {"arrived": mergeq.arrived_at(y), "took_s": round(took, 1),   # 1 本の入れた時間（機械の合わせ）とぶつかりを解くのを待った時間
                  "fix_wait_s": stagefix.seconds(fx.get("at"), (fx.get("done") or {}).get("at")) if fx else 0}
        stagefix.drop_desk(c, y.pop("fixing", None))
        rs = (s2.get("resolved") or {}).get(tid) or {}
        mine = sorted(set(solved) | (set(rs.get("files") or []) if fx.get("done") else set()))   # 作った人が直した所は、先頭が進んで合わせ直しても読む
        if mine:
            stagefix.add_read(s2, cut, {"kind": "fix", "id": tid, "by": rs.get("by") or "作った人", "files": mine, "to": sha})
        if auto:
            stagefix.add_read(s2, cut, {"kind": "auto", "id": tid, "files": auto, "to": sha})
        y["staged"] = {"branch": ib, "cut": cut, "sha": sha, "leaf": leaf, "at": now()}
        set_ref(c, ib, sha)
    stagefix.log_clash(c, cut, tid, auto, "auto")
    stagefix.log_entry(c, cut, tid, timing)
    return True


def desk(c: Ctx, cuts: list[str], rev: str, leaves: list[str]) -> str:
    """段の全部の CI の前に、段の設計図（cut.shared）を段ごとに切る段の今の版に合わせ（shared.place）、生成物を作り直す
    （catch_up.regen：生成物は CI に出す枝で 1 回だけ作る・決め 1）。置けない・作り直しが落ちたら CI に出さずに止める。先頭（変わらなければ rev）"""
    import shared  # noqa: PLC0415
    have = [x for x in cuts if shared.globs(c) and exists(c, x)]
    if not leaves or not (have or (c.cfg.get("catch_up") or {}).get("regen")):
        return rev
    names = "・".join(stage_name(x) for x in cuts)
    tmp = c.root / ".ticket-flow" / "wt" / f"d-{stage_name(cuts[0])}"
    remove_worktree(c.root, tmp, force=True)
    git(c.root, "worktree", "add", "-q", "--detach", str(tmp), rev)
    try:
        try:
            for x in have:
                shared.place(c, tmp, x)
            why = merge_mod.run_regen(c, tmp)
        except FlowError as e:
            why = str(e)
        if why:
            say = f"段 {names} の全部の CI は出さない（段の設計図・生成物を作れない）：{why}"
            for x in cuts:
                pmcall.raise_call(c, "stage", x, say)
            raise FlowError(say)
        git(tmp, "add", "-A")
        if not git(tmp, "status", "--porcelain"):
            return rev
        subprocess.run(["git", "-C", str(tmp), "commit", "-qm", f"{leaves[0]} docs: 段 {names} の設計図を切る段の今の版に合わせ、生成物を作る（段の全部の CI の前）"],
                       env={**os.environ, "TICKET_FLOW_MERGE": "1"}, check=True, capture_output=True)
        return git(tmp, "rev-parse", "HEAD")
    finally:
        remove_worktree(c.root, tmp, force=True)


def full_ci(c: Ctx, cut: str, ib: str, sha: str, rows_by: dict[str, list[str]], peers: set[str], scope: str = "full") -> dict:
    """木 sha で段の CI を 1 回流し、チケットごとに行を照らす（同じ木・同じ scope の記録があれば流さない）。scope は full（全部）か
    設定 ci.stage_range_scope（段の葉が変えた所だけの範囲の回・settle が全部の前に流す）"""
    tree = tree_of(c.root, sha)
    d = c.root / ".ticket-flow" / "ci"
    p = d / f"{scope}-{tree}.json"
    if p.is_file():
        rec = json.loads(p.read_text(encoding="utf-8"))
        if rec.get("stage") == cut and rec.get("leaves") == sorted(rows_by):
            return {**rec, "reused": True}
    ci_mod.secret_scan(c, f"{c.mainline}..{sha}")          # 上げる前（上げたら漏れる）
    fields = {"scope": scope, "base": git(c.root, "rev-parse", c.mainline),
              **({"leaves": " ".join(sorted(rows_by))} if ci_mod.takes(c, sha, "leaves") else {})}   # 流す木の葉（形から推し量らない）
    allrows = [r for rs in rows_by.values() for r in rs]
    view, jd = ci_mod.dispatch_and_wait(c, ib, sha, fields, web=True, pushes=[(sha, ib)])
    try:
        if view.get("download_error"):
            raise FlowError(f"記録（artifact {c.cfg['ci']['artifact']}）を取り寄せられない：{view['download_error']}")
        rows, _probs, outside = ci_mod.judge(jd, allrows)
        st = c.load()
        web = [r for tid in rows_by for r in ci_mod.web_rows(c, c.ticket(tid, pathlib.Path(st["tickets"][tid]["worktree"])), sha)]
        gaps = ci_mod.record_gaps(c, jd, outside) + ci_mod.web_gap(rows, web)   # 範囲の回にも同じ物差し
        if gaps:   # 記録の一部が欠けた回も行を判定しない（欠けた分の行を「流れていない」で葉の赤にしない）：記録が取れない回と同じ道
            raise FlowError(" ／ ".join(gaps))
    except FlowError as e:
        # 記録が取れない・欠けた（testcase 0・読めない・取り寄せの失敗・ci.record_parts の部分が無い・台の赤 ci.infra_testcase）：行の赤ではないので
        # 葉は戻さない。段の CI の回の失敗として PM と段リーダーを呼ぶ（記録は書かない：直したら同じ木で流し直せる）
        import cifix  # noqa: PLC0415  組み立てが落ちて画面が飛んだ回でも直しは止めない：落ちた組ごとに直しの割り当て
        paper, n = cifix.write(c, cut, round_line(scope, None), view, gaps=[str(e)])
        say = (f"段 {cut} の CI の記録が取れない・欠けた（{round_line(scope, None)}・葉は戻さない・CI の回の失敗）：{e}（{view.get('url', '')}）。"
               f"直しの割り当て {paper}：組 {n} 個。PM は組の数だけ直す人を同時に起こす（roles.md「直す人（段の CI の赤・組ごと）」）。workflow と台の不具合なら直して流し直す")
        pmcall.raise_call(c, "stage", cut, say)
        raise FlowError(say) from None
    finally:
        shutil.rmtree(jd, ignore_errors=True)
    red: dict[str, list[str]] = {}
    for tid, rs in rows_by.items():
        mine = ci_mod.drop_removed(c, tid, {r: rows.get(r, "missing") for r in rs}, sha, peers)
        rows.update(mine)
        bad = [f"{r}：{'流れていない' if v == 'missing' else v}" for r, v in mine.items() if v != "pass" and not v.startswith("removed:")]
        if bad:
            red[tid] = bad
    rec = {"tree": tree, "sha": sha, "scope": scope, "stage": cut, "leaves": sorted(rows_by), "ok": view.get("conclusion") == "success" and not red,
           "conclusion": view.get("conclusion"), "url": view.get("url"), "rows": rows, "red_by": red,
           "outside": outside, "failed_steps": ci_mod.failed_steps(view.get("jobs") or []), "skipped_jobs": ci_mod.skipped_jobs(view.get("jobs") or []), "at": now(),
           "run_seconds": view.get("run_seconds"), "target": view.get("target"),
           "jobs": [{"name": j.get("name"), "conclusion": j.get("conclusion"), "databaseId": j.get("databaseId"),
                     "steps": [{"name": s.get("name"), "conclusion": s.get("conclusion")} for s in j.get("steps") or []]} for j in view.get("jobs") or []],
           "web": {"rows": len(web), "pass": sum(1 for r in web if rows.get(r) == "pass")}, "ref": ib}
    d.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    return rec


def round_line(scope: str, web: dict | None) -> str:
    """段の CI の回を PM に言う形（言い違えない）：範囲か全部か・画面の組を流したか"""
    kind = "全部の回（full）" if scope == "full" else f"範囲の回（{scope}）"
    if not isinstance(web, dict):                    # 前のスキルの記録（web: true）を使い回した回も数えられない形で言う（2026-12-05 v1.0.5 で落ちた）
        return f"{kind}・画面の組：記録が欠けて数えられない"
    return f"{kind}・画面の組：" + ("段の葉に画面の行なし" if not web.get("rows") else f"流した（画面の行 {web.get('pass', 0)}/{web['rows']} 本 pass）")


def round_lines(c: Ctx, cut: str | None = None) -> list[str]:
    """段ごとの最後の範囲の回と全部の回（flow.py lane・report と PM への呼び出し）"""
    last: dict = {}
    for p in sorted((c.root / ".ticket-flow" / "ci").glob("*.json")) if (c.root / ".ticket-flow" / "ci").is_dir() else []:
        try:
            r = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if r.get("stage") and r.get("scope") and (cut is None or r["stage"] == cut) and (r.get("at") or "") >= ((last.get((r["stage"], r["scope"])) or {}).get("at") or ""):
            last[(r["stage"], r["scope"])] = r
    return [f"段 {k[0]} の CI：{round_line(k[1], r.get('web'))}・{'緑' if r.get('ok') else '赤'}（{r.get('url') or ''}）"
            for k, r in sorted(last.items())]


BACK_CMD = ("原因の葉を作る段に戻す：flow.py advance <ID> verify --note '<訳>' → flow.py advance <ID> build --note '<訳>'。"
            "直して advance verify --self → レビュー → merge で段の枝に入れ直す（段の枝に直にコミットしない）。"
            "原因の葉が分からない・どの葉にも属さないなら、段の切る段の枝から直しのチケットを切る")


def staging_ok(c: Ctx, cut: str, ib: str, sha: str, cmd: str) -> None:
    """staging で段の統合テストを 1 回（同じ木の記録があれば流さない）。赤なら止める"""
    tree = tree_of(c.root, sha)
    p = c.root / ".ticket-flow" / "ci" / f"staging-{tree}.json"
    rec = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
    if rec is None:
        r = subprocess.run(cmd.replace("{stage}", stage_name(cut)).replace("{branch}", ib).replace("{sha}", sha), shell=True, cwd=c.root,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        rec = {"tree": tree, "sha": sha, "ok": r.returncode == 0, "tail": (r.stdout + r.stderr).strip()[-1500:], "at": now()}
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    if not rec["ok"]:
        raise FlowError(f"段 {cut} の staging の統合テストが赤。段リーダーが{BACK_CMD}：{rec['tail'][-400:]}")


def staging_skipped(c: Ctx) -> bool:
    """設定 stage.staging: none（代表の決めで staging を使わない）。飛ばしたことは段を締めた記録と report に残す"""
    return str((c.cfg.get("stage") or {}).get("staging", "")).strip().lower() in ("none", "false", "")


def before_main(c: Ctx, cut: str, ib: str, sha: str, leaves: list[str]) -> str | None:
    """段を本線に入れる前の関門（全部の CI が緑の後・2026-11-24 決める人）：staging の統合テスト → 人が通す確認が全部 OK（必ず・飛ばす設定は無い）。
    待つならその訳（段リーダーを呼ぶ）。設定 stage.staging（{stage} {branch} {sha} を渡す命令・使わないなら none。飛ばしたことは記録に残す）"""
    import human  # noqa: PLC0415
    sc = c.cfg.get("stage") or {}
    say = None
    if "staging" not in sc:
        say = "設定 stage.staging が無い（staging で段の統合テストを流す命令。使わないなら stage.staging: none と書く）"
    elif not staging_skipped(c):
        staging_ok(c, cut, ib, sha, str(sc["staging"]))
    if not say:
        group = stage_name(cut)
        path = human.group_path(c, group)
        after = human.when_for(c, group) == "after_main"   # 版の段はいつも本線の前（元の NG を通し直してから入れる）
        mds = human.tickets_at(c, ib)
        if not path.is_file():
            human.write_table(path, f"人が通す確認：{group}", f"段 {group} の葉：{', '.join(leaves)}",
                              human.draft(c, group, mds, leaves, ""))
            say = f"人が通す確認の表 {path.relative_to(c.root)} を作った。手順と期待を書き、--export で決める人に送り、全部 OK で本線へ"
            if after:   # 表は作り、本線に入れた後に通す（待たない）
                pmcall.raise_call(c, "stage", cut, f"段 {cut} は本線に入る（{' ／ '.join(round_lines(c, cut))}）。人が通す確認の表 {path.relative_to(c.root)} を作った。本線に入れた後に通すので、段リーダーが手順と期待を書く（NG は版の段に直しのチケット）")
                say = None
        elif after:
            pmcall.raise_call(c, "stage", cut, f"段 {cut} は全部の CI が緑で本線に入る（{' ／ '.join(round_lines(c, cut))}）。人が通す確認の表 {path.relative_to(c.root)} は本線に入れた後に通す（設定 human_check.when: after_main）。段リーダーが手順と期待を書く（NG は版の段に直しのチケット）")
        else:
            n = human.counted(c, group, path, mds, leaves)
            if not human.all_ok(n):
                say = (f"人が通す確認がまだ（{human.summary(n)}・{path.relative_to(c.root)}）。NG は「→ <原因の葉>」を書き、"
                       f"{BACK_CMD}")
    say = say or __import__("ticket_rules").stage_questions(c, ib, leaves)   # R-117：聞くことが残る葉は本線に入れない
    if say:
        pmcall.raise_call(c, "stage", cut, say, f"段 {cut} は全部の CI が緑（{' ／ '.join(round_lines(c, cut))}）。本線の前に：{say}。段リーダーが受け持つ")
        return f"段 {cut} を本線に入れるのは待つ：{say}"
    return None


def not_ready(c: Ctx, st: dict, leaves: list[str]) -> str | None:
    """段の全部の CI を出す・段を本線に入れる条件（1 つの所）：段の葉が全部 merge の段にいて、段の枝に入れた版がその葉の今の先頭。
    外れた葉があればその訳（段の枝に入れた後で作る段に戻した葉・入れた後に葉の枝が進んだ葉）"""
    tk = st["tickets"]
    bad = [t for t in leaves if not (t in tk and ready(c, t, tk[t], stage_of(t, tk[t])))]
    says = [f"{t}（{(tk.get(t) or {}).get('stage', '—')}）" for t in bad]
    return f"段の枝に今の版で入っていない葉がいる：{', '.join(says)}。直して merge の段に戻り、段の枝に入れ直すのを待つ" if bad else None


def staged_leaves(st: dict, cut: str) -> list[str]:
    return sorted(t for t, y in st["tickets"].items() if stage_of(t, y) == cut and y.get("staged"))


def settle(c: Ctx, key: str, ib: str, cand: str, leaves: list[str], back: dict, early: bool = False) -> dict | None:
    """木 cand で段の CI を流す（full_ci）。設定 ci.stage_range_scope があれば、先に段の葉が変えた所だけの範囲の回を流し、緑のときだけ
    全部を 1 回流す（範囲が緑なら触っていない所の実装は変わらないので、全部はふつう 1 回で緑・2026-12-03 代表）。緑なら記録。赤なら、回の赤を全部（葉の行の赤・行の外の試験の赤・落ちた段）1 回で
    並べて段リーダーに渡し、同時に赤の行を持つ葉を作る段に戻す（段の枝は捨てない）。葉を戻したら None、戻す葉が無ければ止める。
    行の赤の葉だけを戻して行の外の赤を知らせないと、直した 2 回目がまた赤になる（2026-11-29 決める人「なぜ 2 回目でも赤になるのか」）"""
    st = c.load()
    late = not_ready(c, st, leaves)
    if late:                                         # 流す直前に見る（段の枝に入れた後で戻した葉の古い版で流さない・2026-12-02 K-1377）
        raise merge_mod.DepWait(f"段 {key} の全部の CI は出さない：{late}")
    rows_by = {t: c.ticket(t, pathlib.Path(st["tickets"][t]["worktree"]))["rows"] for t in leaves}
    import decided  # noqa: PLC0415  設定が無ければ黙って全部だけに倒さず止める（R-004・2026-12-04 Kaname で素通りした）
    rng = str((c.cfg.get("ci") or {}).get("stage_range_scope") or "") if decided.need(c, "R-004") else ""
    import rangeq  # noqa: PLC0415  範囲の回はまだ今の版で通っていない葉の分だけ（葉がそろう前の回で緑の葉は確定・R-234）
    new = rangeq.todo(c, key, st, leaves)
    rec = None
    for scope in ([rng] if rng and rng != "full" and new else []) + ([] if early else ["full"]):   # 範囲の回が赤なら全部は流さない
        rows = {t: rows_by[t] for t in new} if scope != "full" else rows_by
        rec = full_ci(c, key, ib, cand, rows, set(leaves), scope)   # 行を外したと認めるのは、今作っている葉の md だけ（done の葉は見ない）
        if scope != "full":                          # 範囲の回で行が全部緑の葉は、回が赤でもその版で確定（次の範囲の回で流し直さない）
            rangeq.mark(c, key, [t for t in new if t not in (rec.get("red_by") or {})] if not rec["ok"] else new)
        print(f"段 {key} の CI：{round_line(scope, rec.get('web'))}・{'緑' if rec['ok'] else '赤'}（{rec.get('url') or ''}）", flush=True)
        if not rec["ok"]:
            break
    if rec is None or rec["ok"]:
        return rec
    what = "全部の CI" if rec.get("scope") == "full" else f"範囲の CI（{rec.get('scope')}・全部はまだ流していない）"
    outer = [f"行の外の試験：{x}" for x in (rec.get("outside") or [])[:20]] + [f"落ちた段：{x}" for x in (rec.get("failed_steps") or [])[:20]] + \
        [f"飛ばされた組（前の組の赤で流れていない：workflow の組を前の組の成功につながない・needs には if: ${{{{ !cancelled() }}}}）：{x}" for x in rec.get("skipped_jobs") or []]
    reds = [f"{tid}（作る段に戻した）：{' ／ '.join(bad[:10])}" for tid, bad in rec["red_by"].items()] + outer
    say = (f"段 {key} の{what}が {rec.get('conclusion') or '赤'}（{round_line(rec.get('scope') or 'full', rec.get('web'))}・{rec.get('url', '')}）。赤は全部で：" + (" ／ ".join(reds) or "（記録に赤の行も落ちた段も無い）")
           + f"。行の外の赤（型・検査・前からの試験）は落ちた組の直す人が原因の葉を突き止め、{BACK_CMD}。揺れも流し直さず直す")
    import cifix  # noqa: PLC0415  赤の全体を照らす担当を待たない：落ちた組ごとに直しの割り当て（R-227）
    paper, n = cifix.write(c, key, round_line(rec.get("scope") or "full", rec.get("web")), rec, rec["red_by"], rec.get("outside"))
    say += f"。直しの割り当て {paper}：組 {n} 個。PM は組の数だけ直す人を同時に起こす（roles.md「直す人（段の CI の赤・組ごと）」）"
    pmcall.raise_call(c, "stage", key, say)
    if not rec["red_by"]:
        raise FlowError(say)
    with c.locked() as s2:
        for tid, bad in rec["red_by"].items():
            why = f"段 {key} の{what}で、このチケットの行が赤：{' ／ '.join(bad[:10])}（{rec.get('url', '')}）" + (f"。同じ回の行の外の赤（段リーダーに渡した）：{' ／ '.join(outer)[:1500]}" if outer else "")
            y = s2["tickets"][tid]
            if y.get("stage") == "merge":
                record(y, "merge", "build", "PM", why)
            y["ci_red"] = {"rows": [b.split("：", 1)[0] for b in bad], "scope": rec.get("scope"), "url": rec.get("url")}   # 入れ直す前にこの赤だけを CI で（R-238）
            back[tid] = why
    return None


def land(c: Ctx, cand: str, rec: dict, leaves_by: dict[str, list[str]], merged: list, ok=None) -> bool:
    """本線を cand へ早送りし、段ごとに締めた記録（closed）を書き、葉を done にして段の枝を消し、本線を上げる。
    本線が先に動いて cand が本線を含まない・ok(s2)（状態の鍵の中・本線を動かす前）が False なら False（次の回で組み直す）"""
    import stagefix  # noqa: PLC0415
    leaves = sorted(t for ls in leaves_by.values() for t in ls)
    with c.locked() as s2:
        if not mergeq.has(c, git(c.root, "rev-parse", c.mainline), cand) or (ok and not ok(s2)) or not_ready(c, s2, leaves):
            return False
        sha = merge_mod.fast_forward(c, cand)
        for cut in leaves_by:
            stagefix.drop_desk(c, (s2.get("stage_fix") or {}).pop(cut, None))
            s2.setdefault("closed", {})[stage_name(cut)] = {"at": now(), "full_tree": rec["tree"], "full_url": rec.get("url", ""), "mainline": sha,
                                                             "via": rec.get("ref", ""),
                                                             "staging": "飛ばした（設定 stage.staging: none）" if staging_skipped(c) else "緑"}
        for tid in leaves:
            y = s2["tickets"][tid]
            y.pop("staged", None)
            record(y, "merge", "done", "PM", f"本線 {sha[:8]}（{rec.get('ref', '')}・全部の CI {'記録を使った' if rec.get('reused') else rec.get('url', '')}）")
            y["merged_sha"] = sha
    for cut in leaves_by:
        subprocess.run(["git", "-C", str(c.root), "branch", "-D", branch_of(cut)], capture_output=True)
    for tid in leaves:   # done の葉の作業場所を消す（枝は残す）。消せなければ消さずに PM に知らせる
        why = remove_worktree(c.root, (s2["tickets"][tid].get("worktree") or ""))
        if why:
            say = f"{tid} は done だが作業場所を消せなかった（{why}）。中身を見て片付ける"
            print(say)
            pmcall.raise_call(c, "worktree", tid, say)
    err = merge_mod.push_mainline(c)
    if err:
        raise FlowError(f"本線には入った（{sha[:8]}）が GitHub に上げられなかった：{err}")
    merged.extend(leaves)
    print(f"段 {'・'.join(stage_name(x) for x in leaves_by)} を本線に入れた：{' '.join(leaves)}（全部の CI 1 回・本線 {sha[:8]}）")
    return True


def integrate(c: Ctx, cut: str, st: dict, merged: list, back: dict) -> bool:
    """段の葉が全部入った段を、本線と合わせた木で全部の CI 1 回（赤なら赤の葉だけ戻す）→ staging → 人の確認 → 本線へ。
    依存の葉がほかの段にいれば、その段が本線に入るまで待つ（段どうしを重ねて流すのは統合の枝・integq）。動いたら True"""
    import stagefix  # noqa: PLC0415
    ib = branch_of(cut)
    leaves = staged_leaves(st, cut)
    waiting = []
    for tid in leaves:
        wt = pathlib.Path(st["tickets"][tid]["worktree"])
        waiting += [f"{tid} の{w}" for d in c.ticket(tid, wt)["depends_on"] if (w := dep_state(c, st, d, wt, cut))]
    if waiting:
        raise merge_mod.DepWait(f"段 {cut} を本線に入れるのは待つ：{' ／ '.join(waiting[:4])}")
    w = stagefix.read_wait(c, cut, c.load())       # 直した所・自動で合わせた所を別の目がまとめて読むまで、段の全部の CI を出さない（A3）
    if w:
        raise merge_mod.DepWait(f"段 {cut} の全部の CI は待つ：{w}")
    main = git(c.root, "rev-parse", c.mainline)
    try:
        cand = mergeq.build_tree(c, cut.replace("/", "-"), ib, main, who=leaves[0])   # 段の枝に本線を取り込む（段の側で解いた記録が当たる）
    except merge_mod.Clash as e:
        say = stagefix.stage_ahead(c, cut, main)    # 段の側で解かせる（葉は戻さない）
        if say:
            raise merge_mod.DepWait(f"段 {cut} を本線に入れるのは待つ：{say}") from None
        say = f"段の枝 {ib} に本線を取り込めない（段リーダーが原因の葉を突き止め、{BACK_CMD}）：{e}"
        pmcall.raise_call(c, "stage", cut, say)
        raise FlowError(say) from None
    cand = desk(c, [cut], cand, leaves)            # 段の設計図を切る段の今の版に・生成物を段の枝で 1 回だけ作る（決め 1）
    set_ref(c, ib, cand)
    rec = settle(c, cut, ib, cand, leaves, back)
    if rec is None:
        return True
    wait = before_main(c, cut, ib, cand, leaves)
    if wait:
        raise merge_mod.DepWait(wait)
    return land(c, cand, rec, {cut: leaves}, merged)


def ready(c: Ctx, tid: str, y: dict, cut: str) -> bool:
    """段の枝に今の版で入っていて、merge の段にいる葉。葉が消すと決めた物が段の枝にまだ在れば（後から入った葉が作った・前のスキルで入れた）、
    入っていない葉と同じに扱って入れ直す（merge.pending_removes・design.md「段で作られた物を消す」）"""
    s = y.get("staged")
    if not (s and not s.get("redo") and stage_of(tid, y) == cut and y.get("stage") == "merge" and s["leaf"] == git(c.root, "rev-parse", y["branch"])):
        return False
    ib = git(c.root, "rev-parse", "-q", "--verify", f"refs/heads/{branch_of(cut)}", check=False)
    return not (ib and (merge_mod.pending_removes(c, tid, s["leaf"], ib) or merge_mod.pending_adds(c, tid, s["leaf"], ib)
                        or merge_mod.cut_drift(c, tid, ib)[0]))


def enter(c: Ctx, cut: str, back: dict, problems: dict, waits: dict) -> bool:
    """段の葉を段の枝に入れる（決め 2：来た順に・前提や重ねた元の順番は無し）。動いたら True。
    - 先回り：1 本入れている間に次を「段の枝＋前の葉」の上で合わせておく（mergeq.ahead・深さ stage.ahead）
    - ぶつかった葉は作る段に戻さず、merge の段のまま、その葉の作った人が段の側の使い捨ての作業場所で直す（stagefix.start_fix・葉の枝は変えない）"""
    import stagefix  # noqa: PLC0415
    st = c.load()
    tk = st["tickets"]
    ids = []
    for tid in mergeq.ordered(c, st):
        y = tk[tid]
        if stage_of(tid, y) != cut or tid in problems or tid in back or ready(c, tid, y, cut):
            continue
        if y.get("fixing") and not stagefix.fix_ready(c, y) and y["fixing"].get("leaf") not in (None, git(c.root, "rev-parse", y["branch"], check=False)):
            with c.locked() as s2:                    # 直しの記録の後に葉の枝が動いた：古い記録を捨てて入れ直す（ぶつかればその版で作り直す）
                stagefix.drop_desk(c, s2["tickets"][tid].pop("fixing", None))
            y = c.load()["tickets"][tid]
        if y.get("fixing") and not stagefix.fix_ready(c, y):
            waits[tid] = (f"作った人が段の側の作業場所 {y['fixing'].get('desk', '')} でぶつかりを直している（{', '.join(y['fixing'].get('files', [])[:6]) or '—'}）。"
                          f"直したら flow.py fixed {tid} --by <名前>")
            continue
        try:
            merge_mod.check_enter(c, st, tid)
            ib0 = git(c.root, "rev-parse", "-q", "--verify", f"refs/heads/{branch_of(cut)}", check=False)
            kind, why, _f = merge_mod.cut_drift(c, tid, ib0) if ib0 else ("", "", [])
            if kind == "stop":
                raise FlowError(why)
        except FlowError as e:
            problems[tid] = str(e)
            continue
        ids.append(tid)
    if not ids:
        return False
    ib = branch_of(cut)
    if not exists(c, ib):
        set_ref(c, ib, git(c.root, "rev-parse", c.mainline))
    cur = git(c.root, "rev-parse", ib)
    depth = int((c.cfg.get("stage") or {}).get("ahead", 2))
    moved = False
    spent: dict[str, float] = {}

    def make(t: str, onto: str):                     # 葉ごとの合わせの時間を数える（入れるだけの時間との差が先回りの効き）
        t0 = time.time()
        try:
            return stage_tree(c, t, tk[t]["branch"], onto)
        finally:
            spent[t] = spent.get(t, 0.0) + time.time() - t0
    for tid, new, err in mergeq.ahead(ids, cur, make, depth):
        if isinstance(err, merge_mod.Clash):
            waits[tid] = stagefix.start_fix(c, tid, cut, err)   # merge の段のまま、作った人が段の側で直す
            continue
        if err is not None:
            problems[tid] = str(err)
            continue
        sha, auto, leaf, solved = new
        why = entry_red(c, cut, cur, sha) or __import__("rangeq").reentry_red(c, cut, tid, sha)
        if why:                                      # 写し・型：CI を待たずにその葉を作る段に戻す（先回りの木は捨てて次の回で合わせ直す）
            with c.locked() as s2:
                record(s2["tickets"][tid], "merge", "build", "PM", why)
            back[tid] = why
            break
        if not put_in(c, cut, tid, sha, leaf, auto, solved, cur, spent.get(tid, 0.0)):
            break                                    # 段の枝が外で動いた：先回りは捨てて次の回で合わせ直す
        cur = sha
        moved = True
        print(f"{tid} を段の枝 {ib} に入れた（CI は流していない" + (f"・記録した解き方で解いた：{', '.join(solved[:6])}" if solved else "") + "）", flush=True)
    return moved


def prepare(c: Ctx, problems: dict) -> list[str]:
    """段をまたぐ 1 回分の下ごしらえ（段ごとの回の前に、取り込みの入口が 1 回）：段に属さない葉の段を決め、merge の段を離れた葉の
    直しの記録を捨てる。動かす物のある段（merge の段の葉か段の枝に入った葉を持つ段）を返す"""
    got, why = assign_loose(c, c.load())
    if got or why:
        with c.locked() as s2:
            for t, cut in got.items():
                if t in s2["tickets"] and not s2["tickets"][t].get("staged"):
                    s2["tickets"][t]["stage_cut"] = cut
    for t, w in why.items():
        if (c.load()["tickets"].get(t) or {}).get("stage") == "merge":
            problems[t] = w
    if any(y.get("fixing") and (y.get("stage") != "merge" or not y["fixing"].get("desk")) for y in c.load()["tickets"].values()):
        with c.locked() as s2:                      # merge の段を離れた葉（赤で作る段に戻した等）と、作業場所の無い記録の直しは捨てる
            for y in s2["tickets"].values():
                if y.get("fixing") and (y.get("stage") != "merge" or not y["fixing"].get("desk")):
                    import stagefix  # noqa: PLC0415
                    stagefix.drop_desk(c, y.pop("fixing"))
    st = c.load()
    return sorted({stage_of(t, y) for t, y in st["tickets"].items()
                   if y.get("stage") == "merge" or y.get("staged") or (y.get("one") and y.get("stage") == "verify")} - {""})   # 一本の枝の葉の CI も回す


def run(c: Ctx, cut: str, merged: list, back: dict, problems: dict, waits: dict) -> bool:
    """段 cut の 1 回分（段ごとに独立に回す・mergeq）：段の枝が状態と合わなければ組み直し、merge の段の葉を段の枝に 1 本ずつ入れ、
    葉が全部入ったら段を締める（設定 stage.integration なら、締めは統合の枝が受け持つ・integq）。ほかの段は待たせない
    （段の鍵は mergeq が段ごとに持つ）。動いたら True"""
    import integq  # noqa: PLC0415
    if cut == integq.INTEG:
        return integq.run(c, merged, back, problems, waits)
    why = stale(c, c.load(), cut)
    if why:
        reset(c, cut, why)
    moved = __import__("rangeq").leaf_rounds(c, cut)  # 一本の枝：実装済みの葉の CI（レビューの前・R-249）
    moved = enter(c, cut, back, problems, waits) or moved
    st = c.load()
    tk = st["tickets"]
    left = [m for m in members(c, cut) if not (merge_mod.in_mainline(c, st, m)
                                               or (m in tk and ready(c, m, tk[m], cut)))]
    if left or not any(ready(c, t, y, cut) for t, y in tk.items()):
        if left:
            import rangeq  # noqa: PLC0415  範囲の回は葉がそろうのを待たない（R-234）
            try:
                moved = rangeq.early(c, cut, back) or moved
            except FlowError as e:
                problems[f"段 {cut}"] = str(e)
            waits[f"段 {cut}"] = f"段の葉がまだ段の枝に入っていない：{', '.join(left)}"
        note_wait(c, cut, None)                      # 締めの手前ではない（葉がそろっていない）
        return moved
    if cut in integq.skipped(c, "hold"):            # 設定 stage.hold：葉は段の枝に入れるが、段は本線にも統合の枝にも入れずに置く
        note_wait(c, cut, "設定 stage.hold で置いている（本線にも統合の枝にも入れない）")
        return moved
    if integq.on(c) and cut not in integq.skipped(c):   # 段から本線は統合の枝（読みが済めば integq が来た順に入れる）
        import stagefix  # noqa: PLC0415
        note_wait(c, cut, stagefix.read_wait(c, cut, st))
        return moved
    try:
        moved = integrate(c, cut, st, merged, back) or moved
    except merge_mod.DepWait as e:
        waits[f"段 {cut}"] = str(e)
    except FlowError as e:
        problems[f"段 {cut}"] = str(e)
    note_wait(c, cut, waits.get(f"段 {cut}") or problems.get(f"段 {cut}"))
    return moved


def note_wait(c: Ctx, cut: str, why: str | None) -> None:
    """段が締めの手前で止まっている訳を状態に残す（flow.py lane・report が出す。取り込みの出力の末尾だけでは訳が見えなかった）"""
    with c.locked() as s2:
        w = s2.setdefault("stage_wait", {})
        if why:
            w[cut] = {"at": now(), "why": why[:1500]}
        else:
            w.pop(cut, None)


def wait_lines(st: dict) -> list[str]:
    return [f"段 {stage_name(k)} が締めの手前で止まっている（{v['at']}）：{v['why']}" for k, v in sorted((st.get("stage_wait") or {}).items())]
