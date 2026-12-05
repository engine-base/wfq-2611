#!/usr/bin/env python3
"""ticket-flow の段の進め方（references/design.md の §2）。

  flow.py queue add <ID>...           やる順の列の後ろに足す（順は決める人とやり取りして決める）
  flow.py queue list
  flow.py start <ID> [--cut <枝>]   列から始める（本線から 枝 t/<ID>・作業場所 .worktrees/<ID>）。依存も重なりも待たない
  flow.py advance <ID> <段> [--report <報告>] [--note <理由>] [--by <誰>]
  flow.py changes-add <ID> <ファイル>... --why <訳>   作る段・確かめの段で、changes: の外の試験でないファイルを足す（書く段に戻さない・Q が見る）
  flow.py show <ID>                   段・changes:・作る段で足した物とその訳・変えた登録先・切る段の検査（Q が見る一覧）
  flow.py cut-review <ID>... --cut <枝> --report <精査の報告>... [--confirm <確認の報告>...]   切る段の検査を流し、緑で報告の形も合う葉を記録する（cutstage.py）
  flow.py cut-review <ID>... --cut <枝> --check   記録せずに同じ検査だけ（書き手・直し手が書いた直後に流す・赤は全部まとめて）
  flow.py freeze <版> [--why <訳>]     版の範囲を固める（固めた後に足したチケットは次の版へ）
  flow.py blueprint <設計図.yaml>      切る段の設計図の形・依存の輪・重なり・書き手の受け持ちを書く前に出す
  flow.py status                      いまの段と、次にすること
  flow.py report                      段ごとの時間（実測）と、切る段で漏れた登録先（changes-add の類）
  flow.py plan [<ID>...] --ref <枝>    切る段の最後：全部の葉を同時に作り、段の全部の CI 1 回で回した全体の時間（plan.py）
  flow.py human <大分類> [--init [--ref <枝>]|--export]   人が通す確認の表（下書き・数える・外の表に写す・human.py）
  flow.py human --cross <名前> <大分類>...   段をまたぐ通しの表（close は求めない・report に出す）
  flow.py fixed <ID> --by <名前>       段リーダー：段の枝とのぶつかりを段の側の作業場所で解いた（記録して段の枝に入れる・stagefix.py）
  flow.py stage-read <段> [--by <名前> --report <報告>]   別の目：段の全部の CI の前に、直した所・自動で合わせた所をまとめて読む
  flow.py stage-move <ID> <段> --why <訳>   PM：段の枝に入っていない葉を別の段に移す（元の段はその葉を待たずに締める）
  flow.py stage-reset <段> --why <訳> [--by <名前>]   PM：段の枝を本線から組み直す（取り込みを止めてから・段の葉は 1 本ずつ入れ直す・_integration なら統合の枝・stageq.py）
  flow.py wait [--stage <段>]          呼ばれるまで待つ（PM は全部・段リーダーはその段あて）

段：write → review → build → verify → merge → done（merge → done は merge.py --queue だけ）。戻り：review → write・build → write・verify → build・merge → verify
チケットごとの CI は流さない：作る人の報告（build → verify）→ レビュー（verify → merge）→ 段の枝 → 段の全部の CI 1 回（stageq.py）
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import pathlib
import re
import shutil
import subprocess
import sys
import types

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import BACK, Ctx, FORWARD, FlowError, git, now, parse_ticket, path_hits, record, remove_worktree, tree_of  # noqa: E402
from starting import check_seen, has_screen, cmd_seen, overlapping, touch_set, warn_overlap  # noqa: E402,F401
import old_stack  # noqa: E402  前の形で重ねて始めた葉だけ。全部 done になったら消す（2026-11-24）
from flow_checks import (  # noqa: E402,F401  分けた先（R-208）。外からは flow.<名前> のまま
    worktree, dirty, run_notices, need_clean, leaf_cmds, net_changed, held_tests, cut_reviewed, stale_held, test_changes, changed_tests, own_commits, own_changes, merge_files, check_origin, placed_commits, added_changes, check_frozen, check_changes, _t)
from flow_review import (  # noqa: E402,F401  分けた先（R-208）。外からは flow.<名前> のまま
    verdict, SPLIT_WHY, _FINDING, _HEADING, _WHERE, _SPLIT, review_findings, _TARGET, record_q, review_open, SELF_TS, self_missing, build_left)
from flow_take import (  # noqa: E402,F401  分けた先（R-208）。外からは flow.<名前> のまま
    check_cut_review, own_files, cut_held, own_diff, take_cut, take_ref, take, place_all, own_revised, retake_own, cut_sync)

ACTIVE = {"write", "review", "build", "verify", "merge"}


# ── 命令 ──

def cmd_queue(c: Ctx, a) -> None:
    with c.locked() as st:
        if a.op == "add":
            for tid in [t for arg in a.ids for t in arg.split()]:   # 空白でつないだ 1 つの引数も葉ごとに分ける（1 つの名前として列に入り、送り手が落ちた・2026-11-24）
                if tid in st["queue"] or tid in st["tickets"]:
                    raise FlowError(f"{tid} はもう列にあるか、始まっている")
                st["queue"].append(tid)
            print(f"列：{' → '.join(st['queue'])}")
        else:
            print(f"列：{' → '.join(st['queue']) or '（空）'}")


def cmd_drop(c: Ctx, a) -> None:
    """やめる：本線に入れずに作業場所と枝を捨てる（切り直すとき）。理由を記録に残す"""
    if not a.note:
        raise FlowError("drop には --note に理由が要る")
    with c.locked() as st:
        x = st["tickets"].get(a.id)
        if not x or x["stage"] == "done":
            raise FlowError(f"{a.id} は走っていない（取り込み済みはやめられない）")
        if x.get("staged"):   # 段の枝に入っていた葉：段の枝を捨てて組み直す（やめた葉の中身を段に残さない）
            import stageq  # noqa: PLC0415
            stageq.drop_branch(st, stageq.stage_of(a.id, x), c, f"{a.id} をやめた：{a.note}")
        remove_worktree(c.root, x["worktree"], force=True)
        git(c.root, "branch", "-D", x["branch"], check=False)
        st.setdefault("log", []).append({"at": now(), "drop": a.id, "stage": x["stage"], "note": a.note})
        del st["tickets"][a.id]
    print(f"{a.id} をやめた（{a.note}）。切り直すなら queue add からやり直す")


def cmd_stage_move(c: Ctx, a) -> None:
    """PM：葉を別の段に移す（別のチケットとして持つ・人の準備待ちなど）。元の段はその葉を待たずに締められる。段の枝に入った葉は
    中身が元の段の枝にあるので移さない（先に stage-reset）。切る段の枝（cut）は変えない（チケットの md の元はそのまま）"""
    if not (a.why or "").strip():
        raise FlowError("stage-move には --why <訳> が要る")
    to = a.stage if a.stage.startswith("c/") else f"c/{a.stage}"
    with c.locked() as st:
        x = st["tickets"].get(a.id)
        if not x or x["stage"] == "done":
            raise FlowError(f"{a.id} は走っていない")
        if x.get("staged"):
            raise FlowError(f"{a.id} は段の枝に入っている（中身が元の段の枝にある）。移すなら先に stage-reset で段の枝を組み直す")
        import stagefix  # noqa: PLC0415
        stagefix.drop_desk(c, x.pop("fixing", None))
        x["stage_to"] = to
        x["history"].append({"at": now(), "from": x["stage"], "to": x["stage"], "by": a.by or "PM", "note": f"段を {to} に移した：{a.why}"})
    print(f"{a.id} を段 {to[2:]} に移した（{a.why}）")


def cmd_external(c: Ctx, a) -> None:
    """流れの外で済んだチケット（人がする準備・スキルを入れる前の物）を、PM が「済み」と記録する。依存の済みに数える。
    実装のコミットを持たないチケットを依存に書けるようにする口。だれが・なぜ済みと見たかを必ず残す（--note）"""
    if not a.note:
        raise FlowError("external には --note に訳（だれが・いつ・何で確かめたか）が要る")
    c.ticket(a.id)   # チケットが本線に実在すること（無い番号を済みにしない）
    with c.locked() as st:
        x = st["tickets"].get(a.id)
        if x and x["stage"] != "done":
            raise FlowError(f"{a.id} は流れの中で走っている（{x['stage']}）。流れの外の済みにはできない")
        if x:
            raise FlowError(f"{a.id} はもう済み")
        st["tickets"][a.id] = {"stage": "done", "external": True, "branch": "", "worktree": "",
                               "history": [{"at": now(), "from": "", "to": "done", "by": "PM", "note": f"流れの外で済み：{a.note}"}]}
        if a.id in st["queue"]:
            st["queue"].remove(a.id)   # 済んだ葉を列に残さない（残ると lane が「始められる」と出す）
        st.setdefault("log", []).append({"at": now(), "external": a.id, "note": a.note})
    print(f"{a.id} を流れの外で済みと記録した（{a.note}）")


# ── 始める（依存も重なりも待たない） ──

def start_ticket(c: Ctx, tid: str, cut: str | None) -> tuple[str | None, dict | None]:
    """始めるチケットの md（切る段の枝か、本線の置き場から。まだ無ければ None）"""
    if cut:
        import cutcheck  # noqa: PLC0415
        return cutcheck.ticket_at(c, tid, cut)
    p = c.ticket_path(tid)
    if not p.is_file():
        return None, None
    md = p.read_text(encoding="utf-8")
    return md, parse_ticket(md, tid, c.cfg)


def need_disk(c: Ctx) -> None:
    """葉を取る前の空き容量（設定 disk_min_gb）。下回れば取らずに PM を呼んで止める（作業場所を作ってから溢れさせない）"""
    __import__("project_rules").need_setup_ok(c)   # R-007：setup.py check が全部 OK の記録が今の設定とスキルに在るときだけ取る
    low, free = float(c.cfg.get("disk_min_gb") or 0), shutil.disk_usage(c.root).free / 1e9
    if free < low:
        say = f"空き容量が {free:.1f}GB で下限 {low:g}GB（設定 disk_min_gb）を下回った。葉は取らない：PM が空きを作る（done の作業場所・古い枝の掃除など）"
        __import__("pmcall").raise_call(c, "disk", "", say)
        raise FlowError(say)


def cmd_start(c: Ctx, a) -> None:
    """始める。状態の鍵を持つのは、確かめて列から外す所と、最後に書く所だけ。作業場所を作る・切る段から持ち込む
    重い所は鍵の外（鍵の中でしていたので、40 人が同時に取ると 1 本の持ち込みの間ずっと全員が待った・2026-11-24）。
    鍵の外にいる間も、葉は状態に段 write・starting として載せておく（同じ葉の取り合いに数える）"""
    need_disk(c)
    start_finish(c, a, start_reserve(c, a))


def start_reserve(c: Ctx, a) -> dict:
    """始めてよいかの確かめ（精査の記録・下絵）は鍵の外で読んだ状態で済ませ、鍵の中では列から外して作りかけ（starting）を
    書くだけにする（2026-11-24：確かめを鍵の中で 1 人ずつしていたので、55 人が同時に取ると鍵の前で 15 分並んだ）。
    同じ葉を 2 人が取ろうとしても、後の人は鍵の中の「列に無い」で落ちる。依存は待たない・重なりは知らせるだけ（2026-11-24 決める人）"""
    tid = a.id
    st = c.load()
    if tid in st["tickets"] and tid not in st["queue"]:
        return {"tid": tid, "resume": claim(c, tid, getattr(a, "by", "") or "", getattr(a, "take_over", "") or "", getattr(a, "why", "") or "")}
    if tid not in st["queue"]:
        raise FlowError(f"{tid} は列に無い（queue add で足す）")
    cr = check_cut_review(c, st, tid, a.cut) if a.cut else None
    one = getattr(a, "stage", None)
    base0 = __import__("onebranch").start_checks(c, st, tid, one) if one else None   # 一本の枝：問い・設計図・固めた範囲・重なる依存（R-248）
    md, t = start_ticket(c, tid, a.cut)
    warn_overlap(c, st, tid, md, t)
    branch = f"t/{tid}"
    wt = c.root / ".worktrees" / tid
    with c.locked() as st:
        if tid not in st["queue"]:
            raise FlowError(f"{tid} は列に無い（queue add で足す）")
        active = [k for k, x in st["tickets"].items() if x["stage"] in ACTIVE and not x.get("paused")]
        if len(active) >= int(c.cfg["wip"]):
            raise FlowError(f"同時に走るチケットの上限 {c.cfg['wip']} に達している（{', '.join(active)}）。先に終わらせる")
        base = base0 or c.mainline                   # 一本の枝は段の枝の今の先頭から切る
        st["queue"].remove(tid)
        st["tickets"][tid] = {"stage": "write", "starting": True, "branch": branch, "worktree": str(wt), **({"cut": a.cut} if a.cut else {}),
                              **({"taken_by": a.by, "making": a.by} if getattr(a, "by", "") else {}),
                              **({"one": one[2:] if one.startswith("c/") else one, "stage_cut": __import__("onebranch").stage_ref(one)} if one else {}),
                              "history": [{"at": now(), "from": "", "to": "write", "by": "PM", "note": ""}]}
    return {"tid": tid, "branch": branch, "wt": wt, "base": base, "cr": cr}


def claim(c: Ctx, tid: str, by: str, take_over: str = "", why: str = "") -> str:
    """もう始めた葉を start したとき：作っている人（making）がほかにいれば止める（同じ葉に 2 人が入って書き合った・2026-11-27）。
    手を離れた葉（実装済みの後に戻った葉）なら、名指しされた作る人 by が受け持つ。作業場所を返す（新しく作らない）"""
    with c.locked() as st:
        x = st["tickets"][tid]
        who, wt = x.get("making"), x.get("worktree", "")
        if x.get("stage") not in ("write", "review", "build") or x.get("starting"):
            raise FlowError(f"{tid} はもう始めた葉で、作る段にいない（段 {x.get('stage')}）。作業場所 {wt} に入らない")
        if not by:
            raise FlowError(f"{tid} はもう始めた葉（作る人 {who or '—'}・作業場所 {wt}）。受け持つなら start {tid} --by <名前>（ほかの人が作っていれば止まる）")
        if who and who != by:
            if take_over != who or len(why.strip()) < 4:   # 止まった前の担当から付け替えるのは PM が名指しで・訳つき（記録に残す・2026-12-04 K-1463）
                raise FlowError(f"{tid} は {who} が作っている（作業場所 {wt}）。入らない（書き合いになる）。前の担当が止まっているなら PM が "
                                f"start {tid} --by {by} --take-over {who} --why '<訳>' で付け替える")
            record(x, x["stage"], x["stage"], "PM", f"受け持ちを {who} から {by} に付け替えた：{why.strip()}")
        x["making"] = x["taken_by"] = by
    return wt


def start_finish(c: Ctx, a, r: dict) -> None:
    """鍵の外で作業場所を作り、終わったら鍵の中で書く。落ちたら作りかけを消して列の頭に戻す"""
    if "resume" in r:
        print(f"{r['tid']} を受け持った（{a.by}・作業場所はそのまま）")
        print(f"作業場所：{r['resume']}")
        return
    tid, branch, wt, base, cr = r["tid"], r["branch"], r["wt"], r["base"], r["cr"]
    try:
        f = start_build(c, a, tid, branch, wt, base)
    except BaseException:
        remove_worktree(c.root, wt, force=True)
        subprocess.run(["git", "-C", str(c.root), "branch", "-D", branch], capture_output=True)
        with c.locked() as st:   # 作りかけを残さず列に戻す（直して同じ命令を流せる）
            st["tickets"].pop(tid, None)
            if tid not in st["queue"]:
                st["queue"].insert(0, tid)
        raise
    with c.locked() as st:
        x = st["tickets"][tid]
        x.pop("starting", None)
        x.update(f)
        if a.cut:
            x["cut"] = a.cut
            x["R"] = {"path": cr["path"], "verdict": cr["verdict"], "at": now(), "cut": True}   # 精査は切る段で済んでいる
            x["cut_files"] = sorted(cr["blobs"])
            x["cut_blobs"] = cr["blobs"]   # 持ち込んだ版（実装済みにするとき、切る段で精査し直した版と比べる・cut_sync）
            x["cut_review_sha"] = cr.get("sha")   # 持ち込んだときの精査の記録（cut_sync は、これと違う精査し直しだけを見る）
    print(f"{tid} を始めた（段 write・枝 {branch}）")
    print(f"作業場所：{wt}")


def start_build(c: Ctx, a, tid: str, branch: str, wt: pathlib.Path, base: str) -> dict:
    """start の重い所（鍵の外）：作業場所（本線から）と机（place_all）。状態に足す欄を返す。
    ほかの葉の枝は取り込まない（統合は段の枝で 1 回だけ）。依存は待たない：依存のチケットに書いた表・口・型の名前どおりに書く"""
    git(c.root, "worktree", "add", "-q", "-b", branch, str(wt), base)
    if not a.cut:
        import shared  # noqa: PLC0415
        shared.need_md(c, wt, tid, None)
        leaf_cmds(c, tid, wt, "R-231")        # 依存を置けなければ始めない（落ちたら作りかけを消して列に戻す）
        return {}
    p = place_all(c, tid, wt, a.cut)
    leaf_cmds(c, tid, wt, "R-231")
    return {"cut_take_sha": p["tip"], "placed": p}


def entry_gate(c: Ctx, st: dict, tid: str, wt: pathlib.Path, x: dict) -> None:
    """作る段の入口：切る段と同じ関門の一覧（gate.py）を、葉の今の物で全部流す"""
    import gate  # noqa: PLC0415
    need_clean(tid, wt)
    cut = x.get("cut")
    gate.run(c, tid, gate.leaf_ref(c, tid, wt, cut), stage=cut, at_cut=False, record=(st.get("cut_reviews") or {}).get(tid) if cut else None)


def cmd_advance(c: Ctx, a) -> None:
    tid, to = a.id, a.to
    refuse = None                           # 報告は記録してから止める（記録を捨てない）
    if to == "verify" and getattr(a, "self_", None):
        cut_sync(c, tid)
        y = (c.load().get("tickets") or {}).get(tid) or {}
        if y.get("stage") == "build" and y.get("worktree"):
            leaf_cmds(c, tid, worktree(y), "R-232")   # 型と整形が通ったときだけ実装済みに（鍵の外で流す）
    with c.locked() as st:
        x = st["tickets"].get(tid)
        if not x:
            raise FlowError(f"{tid} は始まっていない")
        cur = x["stage"]
        if x.get("paused"):
            raise FlowError(f"{tid} は止めている（flow.py resume {tid} で再開してから）")
        if to == "done" or (cur == "merge" and to != "verify"):   # merge から先は merge.py だけ（戻りは verify へ）
            raise FlowError("取り込み（merge → done）は merge.py だけ")
        back = to in BACK.get(cur, set())
        if FORWARD.get(cur) != to and not back:
            raise FlowError(f"{cur} → {to} には進めない（前へは {FORWARD.get(cur)}・戻りは {sorted(BACK.get(cur, set()))}）")
        wt = worktree(x)
        rep = pathlib.Path(a.report).resolve() if a.report else None
        if back:
            if cur in ("build", "verify", "merge") and not a.note:
                raise FlowError(f"{cur} → {to} には --note に理由が要る")
            if cur == "verify" and (rep or not x.get("Q")):   # レビューの差し戻しで戻る：報告を記録してから（記録しないと後で直したと認められない）
                if not rep:
                    raise FlowError("verify → build にはレビュー（Q）の報告が要る（--report）。レビューは 1 回だけ")
                record_q(x, rep)
            if cur == "build" and to == "write":
                x["back_sha"] = x.get("tests_sha") or git(wt, "rev-parse", "HEAD")   # 作る段に入った版から試験を変えたら、その差分だけ精査を 1 回（作る段で変えた分も数える・A1・A3）
            record(x, cur, to, a.by, a.note or "")
            print(f"{tid}：{cur} → {to}（{a.note or ''}）")
            return
        if cur == "write":
            if x.get("one"):
                __import__("onebranch").need_checked(c, st, tid, x)   # 検査（台なら台）が今の葉の物で緑（R-248）
            entry_gate(c, st, tid, wt, x)
            check_origin(c, tid, wt, x)
            run_notices(c, tid, wt, "write")
        elif cur == "review" and x.get("one"):
            conf = pathlib.Path(a.confirm).resolve() if getattr(a, "confirm", None) else None
            __import__("onebranch").review_to_build(c, st, tid, x, rep, conf)   # 精査の報告の形と検査の緑を見てその場で記録（R-248）
            x["R"] = {"path": str(rep), "verdict": verdict(rep), "at": now(), "cut": True}
            entry_gate(c, st, tid, wt, x)
            x["tests_sha"] = git(wt, "rev-parse", "HEAD")   # A1：ここから先、試験は変えない
        elif cur == "review":
            mark = x.get("back_sha") or ((x.get("R") or {}).get("cut") and x.get("cut_take_sha"))
            changed = changed_tests(c, wt, mark, tid) if mark else []
            if changed:
                x["retest"] = True          # 精査の後に試験のファイルを変えた：変えた差分を精査にもう 1 回（頭の欄だけなら求めない）
            if not x.get("R") or x.get("retest"):
                if not rep:
                    raise FlowError("精査（R）の報告が要る（--report）。精査は 1 回だけ（試験のファイルを変えたときだけ、その差分をもう 1 回"
                                    + (f"：{', '.join(changed[:6])}" if changed else "") + "）")
                x["R"] = {"path": str(rep), "verdict": verdict(rep), "at": now(), "cut": (x.get("R") or {}).get("cut", False)}
                x["retest"] = False
            elif mark:
                print("この枝で試験のファイル（tests:・carry: とも）は変わっていない：精査は呼び直さない（切る段の枝で直した物は、精査し直した記録があるときだけ実装済みにする前に持ち込む・cut_sync）")
            x.pop("back_sha", None)
            entry_gate(c, st, tid, wt, x)   # 精査の指摘を直した後も関門は全部緑
            x["tests_sha"] = git(wt, "rev-parse", "HEAD")   # A1：ここから先、試験は変えない
        elif cur == "build":
            __import__("onebranch").need_record(st, tid, x)   # 記録の無い枝で実装済みにしない（R-248）
            if not a.self_:                 # 戻った葉も必ず作り手の報告から（切る段で直したチケットと試験の持ち込み・生成物の作り直しを飛ばさない）
                raise FlowError(f"build → verify には作り手の確かめの報告が要る（--self）。前の報告は使わない：advance {tid} verify --self <報告>")
            if a.self_:                     # 作り手の報告＝実装済みの印。CI は待たない（段の全部の CI が見る）
                sp = pathlib.Path(a.self_).resolve()
                miss = self_missing(sp, SELF_TS)
                if miss:
                    raise FlowError(f"作り手の確かめの報告 {sp} に、次の項目の行が無いか短すぎる：{'・'.join(miss)}（roles.md の作る人の型）")
                x["self"] = {"path": str(sp), "at": now()}
            mine = build_left(c, tid, wt, x)
            if mine:
                if a.self_:                 # 作り手の直しが残る間は、実装済みにしない
                    x.pop("self")
                refuse = "作り手が直す物：" + " ／ ".join(mine)
            else:
                run_notices(c, tid, wt, "build")
                x.pop("making", None)       # 実装済み：作る人の手を離れる（戻ったら、名指しされた作る人が start --by で受け持つ）
        elif cur == "verify":
            if dirty(wt):
                raise FlowError(f"コミットしていない変更がある：{', '.join(dirty(wt))[:200]}")
            if not rep and not x.get("Q"):
                raise FlowError("レビュー（Q）の報告が要る（--report）。レビューは 1 回だけ")
            q = record_q(x, rep) if rep else x["Q"]
            refuse = review_open(x, c)
            if not refuse and q.get("split"):
                print(f"別のチケットに切る指摘 {len(q['split'])} 件（PM が切る・flow.py show {tid}）：" + " ／ ".join(
                    f"{e['finding'][:40]}（{e['why']} {SPLIT_WHY[e['why']]}）" for e in q["split"]))
        if not refuse:
            record(x, cur, to, a.by, a.note or "")
    if refuse:
        raise FlowError(refuse)
    print(f"{tid}：{cur} → {to}")


def cmd_asked(c: Ctx, a) -> None:
    """版の問いを切る前に出し切った記録（決める人の答えの番号・一本の枝の start が見る・R-248）"""
    if not (a.answer or "").strip():
        raise FlowError("asked には --answer <決める人の答えの番号…（無ければ「無し」と、そう決めた答えの番号）> が要る")
    with c.locked() as st:
        st.setdefault("asked", {})[a.version] = {"answer": a.answer.strip(), "at": now()}
    print(f"版 {a.version}：切る前の問いを出し切った、を記録した")


def cmd_changes_add(c: Ctx, a) -> None:
    """作る段で changes: の外の試験でないファイルが要ったとき、書く段に戻さずに足す（訳つき・レビュー Q が show で見る）。
    試験のファイルは足せない（軸 A1：試験の確かめ方を変えるなら書く段に戻して精査を 1 回）"""
    if not a.why or len(a.why.strip()) < 4:
        raise FlowError("changes-add には --why に訳が要る（なぜこのファイルを変えるか・レビューが読む）")
    with c.locked() as st:
        x = st["tickets"].get(a.id)
        if not x or x["stage"] not in ("build", "verify"):
            raise FlowError(f"{a.id} は作る段（build）か確かめの段（verify）にいない。切る段・書く段なら changes: に書く")
        wt = worktree(x)
        files = []
        for f in a.files:
            p = pathlib.Path(f)
            if p.is_absolute():
                try:
                    p = p.resolve().relative_to(wt.resolve())
                except ValueError:
                    raise FlowError(f"{f} は {a.id} の作業場所の外")
            files.append(p.as_posix().removeprefix("./"))
        if x.get("one"):
            __import__("onebranch").changes_add_owner(c, st, a.id, files)   # 版のほかの葉が持つファイルは足せない（持ち主は 1 本・R-248）
        bad = [f for f in files if c.frozen_test(f)]
        if bad:
            raise FlowError(f"試験のファイル {', '.join(bad)} は作る段で足せない（軸 A1）。試験の形の登録先なら設定 test_registries に載せる。"
                            f"試験の確かめ方を変えるなら advance {a.id} write --note で書く段に戻す")
        import cutcheck  # noqa: PLC0415
        x.setdefault("changes_added", []).append({"files": files, "why": a.why.strip(), "at": now(), "stage": x["stage"], "by": a.by,
                                                  "rule": [cutcheck.rule_of(c, f) for f in files]})
    print(f"{a.id}：changes: に足した（{', '.join(files)}）— {a.why.strip()}。レビュー（Q）が flow.py show {a.id} で見る")


def cmd_show(c: Ctx, a) -> None:
    """1 本の一覧（レビュー Q が見る）：段・changes:・作る段で足した物とその訳・変えた登録先・切る段の検査"""
    st = c.load()
    x = st["tickets"].get(a.id)
    if not x:
        raise FlowError(f"{a.id} は始まっていない")
    print(f"{a.id}  段 {x['stage']}  枝 {x.get('branch', '')}")
    wt = pathlib.Path(x.get("worktree") or "")
    if wt.is_dir():
        t = c.ticket(a.id, wt)
        print(f"changes:（チケット）{', '.join(t['changes'] or []) or '（空）'}")
        print(f"読む差分：git diff {old_stack.diff_from(c, x)}")
        since = x.get("tests_sha") or x.get("cut_take_sha")
        if since and c.cfg.get("test_registries"):
            out = git(wt, "log", "--first-parent", "--no-merges", "--name-only", "--format=", f"{since}..HEAD")
            regs = sorted({f for f in out.splitlines() if f.strip() and c.is_registry(f)})
            print("作る段で変えた試験の形の登録先（test_registries）：" + (", ".join(regs) or "なし"))
    added = x.get("changes_added") or []
    print("作る段で足した物（changes-add）：" + ("" if added else "なし"))
    for e in added:
        print(f"  - {', '.join(e['files'])} — {e['why']}（{e['stage']}・{e['at']}）")
    q = x.get("Q")
    if q:
        print(f"レビュー：{q['verdict']}（このチケットで直す {q.get('here', 0)} 件・別のチケットに切る {len(q.get('split') or [])} 件）")
        for e in q.get("split") or []:
            print(f"  - 別のチケット（{e['why']} {SPLIT_WHY.get(e['why'], '')}：{e['note']}）— {e['finding']}")
    cr = (st.get("cut_reviews") or {}).get(a.id)
    if cr:
        print(f"切る段の精査：{cr['verdict']}（{cr['ref']}）・検査 {', '.join(k for k in (cr.get('checks') or {})) or 'なし'}")


def cmd_pause(c: Ctx, a) -> None:
    """止める（作業場所と枝は残す）。止めている間は、同時の上限と重なりの検査に数えない（ほかのチケットを止めない）。
    再開（resume）したら 作る人が本線を取り込み、変わった所に合わせてから続ける"""
    with c.locked() as st:
        x = st["tickets"].get(a.id)
        if not x or x["stage"] not in ACTIVE:
            raise FlowError(f"{a.id} は作っている途中でない")
        if a.cmd == "pause":
            x["paused"] = {"at": now(), "note": a.note or ""}
        else:
            if not x.get("paused"):
                raise FlowError(f"{a.id} は止めていない")
            active = [k for k, y in st["tickets"].items() if y["stage"] in ACTIVE and not y.get("paused")]
            if len(active) >= int(c.cfg["wip"]):
                raise FlowError(f"同時に走るチケットの上限 {c.cfg['wip']} に達している（{', '.join(active)}）")
            x.pop("paused")
        x["history"].append({"at": now(), "from": x["stage"], "to": x["stage"], "by": "PM", "note": f"{a.cmd} {a.note or ''}".strip()})
    print(f"{a.id} を{'止めた（上限と重なりに数えない）' if a.cmd == 'pause' else '再開した：作る人 は本線を取り込んでから続ける'}")


def cmd_next(c: Ctx, a) -> None:
    """担当が自分で次の葉を取る（取りに行く型・2026-11-24・決める人 answer=599a466bce1c「担当は終わったら次の葉を自分で取る。被りが無いよう徹底」）。
    列の葉のうち切る段の精査が済んだ物を、後ろに待つ葉が多い順に並べ（優先だけ・依存では待たせない）、上から start を試して最初に始められた 1 本を取る。
    同じ葉を 2 回取らないのは start と同じ関門（状態の鍵の中で列から外す）が守る。1 人ずつの鍵（next.lock）は持たない
    （持ったまま作業場所づくりまでしていたので、60 人が一列に並び 1 回が 10 分を超えた・2026-11-24）。取れる葉が無ければ 3 で終わる"""
    import lane  # noqa: PLC0415
    if a.review:
        return next_review(c, a)
    need_disk(c)
    st = c.load()
    tk, reviews = st["tickets"], st.get("cut_reviews") or {}
    per = int((c.cfg.get("team") or {}).get("leaves_per_pair", 2))
    mine = [t for t, x in tk.items() if x.get("taken_by") == a.by]
    if len(mine) >= per:   # 1 組が持つのは 1〜2 本（設定 team.leaves_per_pair）。受け持ちを終えた担当は終わり、次の組を PM が起こす
        print(f"{a.by} の受け持ち {per} 本を取った（{', '.join(mine)}）。返ってきた物を直したら終わる")
        sys.exit(3)
    queued = [t for t in st.get("queue") or [] if t not in tk and t in reviews
              and (not a.stage or reviews[t]["ref"] in (a.stage, f"c/{a.stage}"))]
    deps: dict[str, list[str]] = {}
    for tid, x in tk.items():
        if x.get("stage") != "done":
            p = c.ticket_path(tid, pathlib.Path(x.get("worktree") or c.root))
            deps[tid] = parse_ticket(p.read_text(encoding="utf-8"), tid, c.cfg)["depends_on"] if p.is_file() else []
    for tid in queued:
        md = lane._md(c, st, tid)[0]
        deps[tid] = parse_ticket(md, tid, c.cfg)["depends_on"] if md else []
    cand = list(queued)   # 依存を待たない：葉は全部本線から同時に始める（決める人 2026-11-24）。並びは後ろの多い順（待たせはしない）
    kids: dict[str, set] = {}
    for k, ds in deps.items():
        for d in ds:
            kids.setdefault(d, set()).add(k)

    def behind(tid: str) -> int:
        out, todo = set(), [tid]
        while todo:
            for k in kids.get(todo.pop(), ()):
                if k not in out:
                    out.add(k)
                    todo.append(k)
        return len(out)
    fails = st.get("start_fail") or {}

    def cut_sha(tid: str) -> str:
        return git(c.root, "rev-parse", reviews[tid]["ref"])
    # 前に始められなかった葉は、切る段の枝が動くまで試さない（持ち込みで落ちる葉を毎回試して 1 回が何十分にもなった・2026-11-24）
    cand = [t for t in cand if (fails.get(t) or {}).get("cut_sha") != cut_sha(t)]
    order = sorted(cand, key=lambda t: (-behind(t), t))
    for tid in order[: int(getattr(a, "tries", 0) or 30)]:
        sa = types.SimpleNamespace(id=tid, cut=reviews[tid]["ref"], by=a.by)
        try:
            start_finish(c, sa, start_reserve(c, sa))
        except FlowError as e:
            if "列に無い" in str(e):   # ほかの担当が先に取った
                continue
            print(f"{tid} は取れなかった：{str(e)[:200]}", file=sys.stderr)
            if "上限" not in str(e):   # 上限は時間で解ける。持ち込みの失敗などは枝が動くまで覚える
                with c.locked() as s3:
                    s3.setdefault("start_fail", {})[tid] = {"cut_sha": cut_sha(tid), "why": str(e)[:300], "at": now()}
            continue
        with c.locked() as s2:
            s2["tickets"][tid]["taken_by"] = a.by
        print(f"取った：{tid}（後ろに待つ葉 {behind(tid)} 本）")
        return
    print("取れる葉が無い（始められる葉が無いか、全部ほかの担当が取った）")
    sys.exit(3)


def review_ready(c: Ctx, st: dict, tid: str) -> bool:
    """レビューを始めてよい葉：実装済み（作り手の報告を記録して verify に来た）で、今の先頭でまだ合格していない。CI は待たない"""
    x = st["tickets"][tid]
    if x.get("paused") or x.get("stage") != "verify" or not x.get("self"):
        return False
    if x.get("one") and (x.get("leaf_ci") or {}).get("leaf") != git(c.root, "rev-parse", x["branch"]):
        return False                                  # 一本の枝：葉の CI が今の先頭で済むまでレビューに取らない（作る → 葉の CI → レビュー）
    return review_open(x, c) is not None


def next_review(c: Ctx, a) -> None:
    """組のレビューの人が、相手（--for）の葉のうちレビューを始めてよい物を 1 本取る（自分の葉は取らない）。
    --wait なら、取れる葉が出るか、相手の葉が全部レビューの先へ進むまで待つ（見回りを担当にさせない）"""
    import time  # noqa: PLC0415
    if getattr(a, "id", ""):                         # PM が名指しで起こしたレビューの人を記録する（動いている人を数える・idle.py・R-242）
        with c.locked() as st:
            x = st["tickets"].get(a.id) or {}
            if x.get("stage") != "verify" or x.get("review_by") not in (None, a.by):
                raise FlowError(f"{a.id} はレビューを待っていないか、ほかの人（{x.get('review_by')}）が受け持っている（段 {x.get('stage')}）")
            x["review_by"] = a.by
        print(f"レビューを受け持った：{a.id}（{a.by}・作業場所 {x['worktree']}）")
        return
    gap, limit = 60.0, float(a.wait or 0) * 60
    per = int((c.cfg.get("team") or {}).get("leaves_per_pair", 2))
    t0 = time.time()
    while True:
        with c.locked() as st:
            tk = st["tickets"]
            ours = [t for t, x in tk.items() if x.get("taken_by") == a.for_ and x.get("stage") != "done"] if a.for_ else []
            named = [t for t, x in tk.items() if x.get("review_by") == a.by and review_ready(c, st, t)]
            had = [t for t, x in tk.items() if x.get("review_by") == a.by]
            # 名指しされた葉（差し戻した・赤を直した葉は同じ人が直した所を見る・A3）があればそれを返し、新しい葉は取らない。
            # 受け持ち（team.leaves_per_pair）を見終えた人も新しい葉を取らない（名指しで起こした人が next を流して、
            # ほかの人の葉に印を付けた・2026-11-27 3 件）
            pick = named or ([] if len(had) >= per else
                             [t for t in (ours if a.for_ else tk) if tk[t].get("taken_by") != a.by and tk[t].get("review_by") is None and review_ready(c, st, t)])
            if pick:
                tk[pick[0]]["review_by"] = a.by
        if not pick and len(had) >= per and not named:
            print(f"{a.by} はレビューの受け持ち {per} 本を見た（{', '.join(had)}）。新しい葉は取らない（名指しされた葉は PM が伝える）")
            sys.exit(3)
        if pick:
            print(f"レビューを取った：{pick[0]}（作業場所 {tk[pick[0]]['worktree']}）")
            return
        left = [t for t in ours if tk[t].get("stage") in ("write", "review", "build", "verify")]
        if (a.for_ and not left) or time.time() - t0 >= limit:
            print("レビューを取れる葉が無い" + (f"（{a.for_} の葉は全部レビューの先・{', '.join(ours) or 'なし'}）" if a.for_ else ""))
            sys.exit(3)
        time.sleep(gap)


def cmd_status(c: Ctx, a) -> None:
    st = c.load()
    nxt = {"write": "チケットと試験を書いて試験を先にコミット → advance review", "review": "精査 1 回 → 指摘を直す → advance build --report",
           "build": "実装（重い確かめはしない）→ advance verify --self で実装済みにする", "verify": "レビュー 1 回 → advance merge --report（指摘があれば build に戻して直す）",
           "merge": "機械が段の枝に入れる（merge.py --queue）。段の葉がそろえば段の全部の CI 1 回", "done": "—"}
    for tid, x in st["tickets"].items():
        if x["stage"] != "done":
            print(f"{tid:8} {x['stage']:7} " + ("止めている（resume で再開）" if x.get("paused") else nxt[x["stage"]]))
    print(f"列：{' → '.join(st['queue']) or '（空）'}")


def cmd_report(c: Ctx, a) -> None:
    st = c.load()
    for tid, x in st["tickets"].items():
        h = x["history"]
        per: dict[str, float] = {}
        for p, q in zip(h, h[1:]):
            per[p["to"]] = per.get(p["to"], 0) + (_t(q["at"]) - _t(p["at"])).total_seconds() / 60
        if x["stage"] != "done" and h:
            per[x["stage"]] = per.get(x["stage"], 0) + (_t(now()) - _t(h[-1]["at"])).total_seconds() / 60
        total = sum(per.values())
        backs = sum(1 for e in h if e["from"] and e["to"] in BACK.get(e["from"], set()))
        parts = "・".join(f"{k} {v:.0f} 分" for k, v in per.items())
        print(f"{tid}：合計 {total:.0f} 分（戻り {backs} 回）{parts}")
    # 作る段で changes-add が出た＝切る段で漏れた登録先。類（touch_rules の名前）ごとに数え、PM が touch_rules に足す材料にする
    kinds: dict[str, list[str]] = {}
    for tid, x in st["tickets"].items():
        for e in x.get("changes_added") or []:
            for f, r in zip(e["files"], e.get("rule") or [None] * len(e["files"])):
                kinds.setdefault(r or "touch_rules に無い（足す候補）", []).append(f"{tid}:{f}")
    splits = [(tid, e) for tid, x in st["tickets"].items() for e in ((x.get("Q") or {}).get("split") or [])]
    if splits:
        print("レビューで別のチケットに切った指摘（PM が切る・理由 a 別の区画／b 葉を超える／c 前からある別の場所）：")
        for tid, e in splits:
            print(f"  {tid}（{e['why']}：{e['note']}）— {e['finding'][:60]}")
    if kinds:
        print("切る段で漏れた登録先（作る段の changes-add）：")
        for k, v in sorted(kinds.items(), key=lambda kv: -len(kv[1])):
            print(f"  {len(v)} 件 {k}：{', '.join(v[:8])}{' …' if len(v) > 8 else ''}")
    for g, e in sorted((st.get("closed") or {}).items()):   # 段を締めた記録（staging を飛ばした段も残す）
        print(f"段 {g} を締めた：{e.get('at', '')}・本線 {str(e.get('mainline', ''))[:8]}・staging {e.get('staging', '—')}")
    import stagefix  # noqa: PLC0415
    for line in [*__import__("stageq").wait_lines(st), *__import__("stageq").round_lines(c), *__import__("versioncheck").owner_lines(c), *stagefix.entry_lines(c), *stagefix.hot_lines(c)]:   # 段の CI の回（範囲か全部か・画面の組を数で）   # 段の枝に入れた時間（目標を超えた本）・ぶつかりの多いファイル
        print(line)
    import human  # noqa: PLC0415
    for line in human.report_lines(c):    # 人が通す確認（大分類ごと・段をまたぐ通し）の OK の数
        print(line)


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("queue"); q.add_argument("op", choices=["add", "list"]); q.add_argument("ids", nargs="*")
    s = sub.add_parser("start"); s.add_argument("id"); s.add_argument("--by", default="", help="作る人の名前（もう始めた葉は、ほかの人が作っていれば止まる）"); s.add_argument("--take-over", default="", help="止まった前の担当の名前（PM が付け替える・--why が要る）"); s.add_argument("--why", default="")
    s.add_argument("--cut", help="切る段の枝：チケットと試験をそこから持ってくる")
    s.add_argument("--stage", help="一本の枝：この版の葉として段の枝の今の先頭から始める（問い・設計図を見る）")
    nx = sub.add_parser("next", help="担当が次の葉を自分で取って始める（鎖の長い順・被らない）／--review で組の相手の葉のレビューを取る"); nx.add_argument("--by", default="TS")
    nx.add_argument("--stage", default="", help="この段の葉だけ取る（段リーダーの組）"); nx.add_argument("--review", action="store_true")
    nx.add_argument("--for", dest="for_", default="", help="--review：組の作る人の名前"); nx.add_argument("--wait", type=float, default=0, help="--review：取れるまで待つ分"); nx.add_argument("--id", default="", help="--review：PM が名指しで起こしたレビューの人をこの葉に記録する")
    v = sub.add_parser("advance"); v.add_argument("id"); v.add_argument("to")
    v.add_argument("--report"); v.add_argument("--note"); v.add_argument("--by", default="TS")
    v.add_argument("--self", dest="self_", help="作り手の確かめの報告（build → verify・切る段を通ったチケット）")
    v.add_argument("--confirm", help="精査の確認の報告（一本の枝の review → build・差し戻しのとき）")
    for name in ("pause", "resume"):
        pz = sub.add_parser(name); pz.add_argument("id"); pz.add_argument("--note")
    d = sub.add_parser("drop"); d.add_argument("id"); d.add_argument("--note")
    e = sub.add_parser("external"); e.add_argument("id"); e.add_argument("--note")
    sm = sub.add_parser("stage-move"); sm.add_argument("id"); sm.add_argument("stage"); sm.add_argument("--why"); sm.add_argument("--by")
    cr = sub.add_parser("cut-review"); cr.add_argument("ids", nargs="+"); cr.add_argument("--cut"); cr.add_argument("--check", action="store_true"); cr.add_argument("--wait", action="store_true", help="--check を台に出した後、結果を待って OK／RED を出す")
    cr.add_argument("--report", nargs="+"); cr.add_argument("--confirm", nargs="+")
    fz = sub.add_parser("freeze"); fz.add_argument("version"); fz.add_argument("--why")
    bp = sub.add_parser("blueprint"); bp.add_argument("file")
    ca = sub.add_parser("changes-add"); ca.add_argument("id"); ca.add_argument("files", nargs="+"); ca.add_argument("--why")
    ca.add_argument("--by", default="TS")
    sh = sub.add_parser("show"); sh.add_argument("id")
    sub.add_parser("status"); sub.add_parser("report")
    pl = sub.add_parser("plan"); pl.add_argument("ids", nargs="*"); pl.add_argument("--ref")
    pl.add_argument("--wip", type=int)
    pl.add_argument("--ci-min", type=float); pl.add_argument("--merge-min", type=float)
    hu = sub.add_parser("human"); hu.add_argument("args", nargs="*"); hu.add_argument("--init", action="store_true")
    hu.add_argument("--export", action="store_true"); hu.add_argument("--cross"); hu.add_argument("--ref")
    se = sub.add_parser("seen"); se.add_argument("ref"); se.add_argument("--answer"); se.add_argument("--page"); sub.add_parser("lane")
    ak = sub.add_parser("asked", help="版の問いを出し切った記録（一本の枝の start が見る）"); ak.add_argument("version"); ak.add_argument("--answer")
    wt_ = sub.add_parser("wait")   # 呼ばれるまで待つ（pmcall.py・PM はいつも後ろで動かしておく）
    wt_.add_argument("--timeout", type=float, help="試験のため：この秒数で呼ばれなければ 2 で終わる")
    wt_.add_argument("--stage", default="", help="段リーダー：その段あての呼び出しだけを待つ")
    fx = sub.add_parser("fixed"); fx.add_argument("id"); fx.add_argument("--by")   # 段リーダーが段の枝とのぶつかりを段の側で解いた（stagefix.py）
    sr = sub.add_parser("stage-read"); sr.add_argument("stage"); sr.add_argument("--by"); sr.add_argument("--report")
    rs = sub.add_parser("stage-reset"); rs.add_argument("stage"); rs.add_argument("--why"); rs.add_argument("--by")   # PM：段の枝を本線から組み直す（stageq.py）
    a = ap.parse_args()
    try:
        c = Ctx(".")
        if a.cmd == "plan":
            import plan as plan_mod  # noqa: PLC0415
            return plan_mod.cmd_plan(c, a)
        if a.cmd == "wait":
            import pmcall  # noqa: PLC0415
            return pmcall.wait(c, a.timeout, a.stage)
        if a.cmd == "human":
            import human  # noqa: PLC0415
            return human.cmd_human(c, a)
        import stagefix  # noqa: PLC0415
        {"asked": cmd_asked, "fixed": stagefix.cmd_fixed, "stage-read": stagefix.cmd_stage_read, "stage-reset": lambda c, a: __import__("stageq").cmd_stage_reset(c, a), "queue": cmd_queue, "start": cmd_start, "drop": cmd_drop, "external": cmd_external, "stage-move": cmd_stage_move, "cut-review": lambda c, a: __import__("cutstage").cmd_cut_review(c, a), "freeze": lambda c, a: __import__("cutstage").cmd_freeze(c, a), "blueprint": lambda c, a: __import__("cutstage").cmd_blueprint(c, a), "seen": cmd_seen, "lane": lambda c, a: __import__("lane").cmd_lane(c, a), "changes-add": cmd_changes_add, "show": cmd_show, "pause": cmd_pause, "resume": cmd_pause, "advance": cmd_advance, "next": cmd_next, "status": cmd_status, "report": cmd_report}[a.cmd](c, a)
    except FlowError as e:
        print(f"止めた — {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
