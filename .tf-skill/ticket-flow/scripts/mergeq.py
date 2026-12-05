"""取り込み（merge.py --queue）の入口：merge の段に来た葉を段の枝に 1 本ずつ入れ、段の葉がそろった段を本線へ（scripts/stageq.py）。
references/design.md「4 つの決め」「段の締め」。

  merge.py --queue [--stage <段>] [--show]

- 段ごとに独立に回す（段ごとの鍵・段ごとの回。CI の枠は ci_slots が全部の段で分け合う）。ある段が長くても、ほかの段は待たない
- 葉ごとの CI は流さない。段の枝に入れるのは来た順に、葉の持ち物だけ。ぶつかった葉は戻さず、作った人が段の側で直す（stagefix）
- 先回り（ahead）：1 本入れている間に、次の葉を「段の枝＋前の葉」の上で先に合わせておく（深さ stage.ahead・既定 2）。取り込みの列の先回りはここだけ
- 段ごとに、動く物が無くなるまで stageq.run を繰り返す。止めた・戻した葉は PM を呼ぶ（段の止まりは stageq が段リーダーを呼ぶ）
- 設定 stage.integration なら、統合の枝（integq）も 1 つの段として回す（段の回が済んでから）
"""
from __future__ import annotations

import os
import queue as queue_mod
import re
import subprocess
import threading

from common import Ctx, FlowError, git
import merge as merge_mod
import pmcall


DepWait = merge_mod.DepWait


def arrived_at(x: dict) -> str:
    return next((h["at"] for h in reversed(x.get("history") or []) if h.get("to") == "merge"), "")


def ordered(c: Ctx, st: dict) -> list[str]:
    """merge の段の葉を来た順に"""
    ids = [tid for tid, x in (st.get("tickets") or {}).items() if x.get("stage") == "merge"]
    return sorted(ids, key=lambda tid: (arrived_at(st["tickets"][tid]), tid))


def has(c: Ctx, anc: str, rev: str) -> bool:
    return subprocess.run(["git", "-C", str(c.root), "merge-base", "--is-ancestor", anc, rev]).returncode == 0


def ahead(items: list, onto: str, make, depth: int = 2, skip=None):
    """取り込みの列の先回り（1 つの仕組み）：items を順に、前に入れた物の上に合わせる。make(item, onto) が (次の先頭, …) を返す
    （ぶつかりは merge.Clash）。合わせる作業は後ろの糸で、使う側が前の物を入れている間に、次の物を深さ depth まで先に作る。
    skip(item, entered, clashed) が訳を返す物は合わせない。(item, 先頭か None, 訳か例外か None) を順に出す。
    使う側が途中でやめたら（入れられなかった）、先に作った物は捨てる（次の回で今の先頭から合わせ直す）"""
    q: queue_mod.Queue = queue_mod.Queue(maxsize=max(int(depth), 1))
    stop = threading.Event()
    end = object()

    def put(v) -> bool:
        while not stop.is_set():
            try:
                q.put(v, timeout=0.2)
                return True
            except queue_mod.Full:
                continue
        return False

    def work() -> None:
        base, entered, clashed = onto, [], []
        try:
            for it in items:
                why = skip(it, entered, clashed) if skip else None
                if why:
                    out = (it, None, why)
                else:
                    try:
                        new = make(it, base)
                        base, out = new[0], (it, new, None)
                        entered.append(it)
                    except merge_mod.Clash as e:
                        clashed.append((it, e))
                        out = (it, None, e)
                    except Exception as e:   # noqa: BLE001  使う側が問題として出す（糸の中で落として黙らせない）
                        out = (it, None, e if isinstance(e, FlowError) else FlowError(f"合わせが落ちた：{e!r}"[:500]))
                if not put(out):
                    return
        finally:
            put(end)

    th = threading.Thread(target=work, daemon=True)
    th.start()
    try:
        while (r := q.get()) is not end:
            yield r
    finally:
        stop.set()
        th.join(timeout=600)


def build_tree(c: Ctx, tid: str, branch: str, onto: str, tag: str = "i", solved: list | None = None, who: str | None = None) -> str:
    """葉（tid が状態にある）：段の枝の先頭 onto に、葉の持ち物の変更だけを 1 つのコミットとして入れた先頭（親は onto だけ・決め 4）。
    段の枝・本線：枝 branch に onto を取り込んだ合わせのコミット（branch が onto を含んでいれば branch の先頭）。
    記録した解き方で解けたファイルを solved に足す"""
    leaf = tid in (c.load().get("tickets") or {})
    head = git(c.root, "rev-parse", branch)
    if not leaf and has(c, onto, head):
        return head
    tmp = c.root / ".ticket-flow" / "wt" / f"{tag}-{tid}"
    if tmp.exists():
        git(c.root, "worktree", "remove", "--force", str(tmp), check=False)
    git(c.root, "worktree", "add", "-q", "--detach", str(tmp), onto if leaf else head)
    try:
        got = merge_mod.enter_leaf(c, tid, tmp, onto, merge_mod.leaf_version(c, tid, branch, onto)) if leaf else merge_mod.catch_up(c, who or tid, tmp, onto)   # 合わせのコミットの件名はチケットの番号（who・No Ticket, No Commit）
        if solved is not None:
            solved.extend(got)
        return git(tmp, "rev-parse", "HEAD")
    finally:
        git(c.root, "worktree", "remove", "--force", str(tmp), check=False)


def _call_pm(c: Ctx, problems: dict, back: dict) -> None:
    """段の枝に入れられない葉・作る段に戻した葉ごとに PM を呼ぶ（pmcall の鍵：種類＋葉＋訳）"""
    for kind, items in (("queue", problems), ("back", back)):
        for t, w in items.items():
            pmcall.raise_call(c, kind, t, w, f"取り込みで止まった：{t} を{'段の枝に入れていない' if kind == 'queue' else '作る段に戻した'}：{w}"[:3000])


def stage_lock(c: Ctx, cut: str):
    """段の鍵（段ごとに 1 つ・終わるまで持つ）。取れたら開いたファイル、ほかが持っていれば None"""
    import fcntl  # noqa: PLC0415
    name = re.sub(r"[^\w.-]", "_", cut[2:] if cut.startswith("c/") else cut)
    lk = open(c.state_path.with_name(f"{c.state_path.stem}.queue.{name}.lock"), "a")
    try:
        fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lk.close()
        return None
    return lk


def run_stage(c: Ctx, cut: str, out: dict) -> None:
    """段 cut を、動く物が無くなるまで回す（段の鍵を持つ間だけ）。結果は out に（ほかの段の回とは別の入れ物）"""
    import stageq  # noqa: PLC0415
    lk = stage_lock(c, cut)
    if lk is None:
        out["busy"] = True
        return
    main0 = git(c.root, "rev-parse", c.mainline)
    try:
        while True:
            out["waits"].clear()
            try:
                if not stageq.run(c, cut, out["merged"], out["back"], out["problems"], out["waits"]):
                    break
            except FlowError as e:
                out["problems"][f"段 {cut}"] = str(e)
                break
            except Exception as e:   # noqa: BLE001  1 つの段が落ちても、ほかの段は回し続ける
                out["problems"][f"段 {cut}"] = f"取り込みの回が落ちた：{e!r}"[:500]
                break
            out["moved"] = True
    finally:
        out["main_moved"] = git(c.root, "rev-parse", c.mainline) != main0
        lk.close()


def main(c: Ctx, argv: list[str]) -> int:
    """段ごとに独立に回す（2026-11-27：1 本の流れだと、ある段の作り直し・後片付け・確かめが長いと、ほかの段が全部待った）。
    段ごとに鍵と回を持ち（--stage <段> ならその段だけ）、段の中は 1 本ずつ・前提が先。CI の枠は今の数え方で全部の段が分け合う（ci_slots）。
    ある段が本線を進めたら、ほかの段も回し直す（依存の待ちがほどける）"""
    import integq  # noqa: PLC0415
    import stageq  # noqa: PLC0415
    if "--show" in argv:
        ids = ordered(c, c.load())
        print("段の枝に入れる葉（来た順）：" + (" → ".join(ids) if ids else "なし"))
        return 0
    only = argv[argv.index("--stage") + 1] if "--stage" in argv and argv.index("--stage") + 1 < len(argv) else None
    only = (only if only.startswith("c/") else f"c/{only}") if only else None
    merged: list[str] = []
    back: dict[str, str] = {}
    problems: dict[str, str] = {}
    waits: dict[str, str] = {}
    __import__("cutlane").enter_all(c, problems)    # 切る段の係の枝も同じ列で c/<版> に入れる（来た順・今の先頭に合わせ直して・R-243）
    busy: list[str] = []
    done_q: queue_mod.Queue = queue_mod.Queue()
    running: dict[str, threading.Thread] = {}
    dirty: set[str] = set()                         # 回し直す段（本線が進んだ後・葉が来た・直しが済んだ）
    seen: set[str] = set()                          # 一度回した段（はじめて出た段は回す）
    sigs: dict[str, tuple] = {}                     # 段の葉の様子（回した時）。変わった段だけ回し直す

    def sig(cut: str) -> tuple:
        st = c.load()
        integ = cut == integq.INTEG                   # 統合の枝：全部の段の入った版・直し・読み
        mine = tuple(sorted((t, y.get("stage"), (y.get("staged") or {}).get("sha"), ((y.get("fixing") or {}).get("done") or {}).get("at"),
                             (y.get("history") or [{}])[-1].get("at")) for t, y in st["tickets"].items()
                            if (y.get("staged") if integ else stageq.stage_of(t, y) == cut)))
        return mine + (tuple(sorted((k, bool(v.get("done"))) for k, v in (st.get("stage_fix") or {}).items())) +
                       tuple(sorted((k, v.get("read"), len(v.get("items") or [])) for k, v in (st.get("stage_reads") or {}).items())) if integ else ())
    while True:
        cuts = [x for x in stageq.prepare(c, problems) if not only or x == only]
        if integq.on(c) and (not only or only == integq.INTEG) and (any(y.get("staged") for y in c.load()["tickets"].values()) or integq.entered(c.load())):
            cuts.append(integq.INTEG)
        todo = [x for x in cuts if x not in running and (x in dirty or x not in seen)]
        if integq.INTEG in todo and (len(todo) > 1 or running):   # 統合の枝は段の回が済んでから（来た葉が段の枝に入ってから段を見る）
            todo.remove(integq.INTEG)
            dirty.add(integq.INTEG)
        dirty -= set(todo)
        seen |= set(todo)
        for cut in todo:
            sigs[cut] = sig(cut)
            out = {"merged": [], "back": {}, "problems": {}, "waits": {}, "moved": False}
            def work(cut: str = cut, out: dict = out) -> None:
                try:
                    run_stage(c, cut, out)
                except Exception as e:   # noqa: BLE001  落ちても入口を待たせない
                    out["problems"][f"段 {cut}"] = f"取り込みの回が落ちた：{e!r}"[:500]
                finally:
                    done_q.put((cut, out))
            th = threading.Thread(target=work, daemon=True)
            running[cut] = th
            th.start()
        if not running:
            break
        try:                                          # ある段が CI を待っていても、ほかの段は葉が来たら・直しが済んだらすぐ回し直す
            cut, out = done_q.get(timeout=float(os.environ.get("TICKET_FLOW_QUEUE_POLL", "20")))
        except queue_mod.Empty:
            dirty |= {x for x in cuts if x not in running and sig(x) != sigs.get(x)}
            continue
        running.pop(cut).join()
        dirty |= {x for x in cuts if x not in running and sig(x) != sigs.get(x)}   # 回している間に葉が来た・直しが済んだ・段が統合の枝に入れる形になった
        if out.get("busy"):
            busy.append(cut)
            continue
        merged += out["merged"]
        back.update(out["back"])
        problems.update(out["problems"])
        waits.update(out["waits"])
        if out.get("main_moved"):
            dirty |= set(cuts) - {cut}               # 本線が進んだ：ほかの段の依存の待ちがほどけたかもしれない
    _call_pm(c, problems, back)
    for cut in busy:
        print(f"段 {cut} は別の取り込み（merge.py --queue）が流している。この回では触らない")
    for tid, why in back.items():
        print(f"{tid} を作る段に戻した：{why}")
    for tid, why in problems.items():
        print(f"止めた — {tid} を段の枝に入れていない：{why}")
    for tid, why in waits.items():
        print(f"{tid} は待つ：{why}")
    print(f"取り込んだ：{' '.join(merged) if merged else 'なし'}")
    return 1 if back or problems or (only and busy) else 0
