"""切る段の口（references/design.md「切る段の進め方」・2026-12-02 決める人とすり合わせた形）。

  cmd_cut_review  flow.py cut-review <ID>... --cut <枝> --report <精査の報告>... [--confirm <確認の報告>...]
                  切る段の機械の検査（関門の一覧 gate.py の全部）を流し、緑で報告の形も合う葉だけを記録する。
                  --check なら記録せずに同じ検査だけを流す（書き手・直し手が書いた直後に自分で流す）。赤は全部まとめて出す
  cmd_freeze      flow.py freeze <版>：版の範囲を固めた印。固めた後に設計図へ足したチケットと、設計図に無いチケットは止める（次の版へ）
  cmd_blueprint   flow.py blueprint <設計図.yaml>：切る段の設計図の形・依存の輪・依存で結ばれていない葉どうしの重なり・書き手の受け持ちの数を
                  書く前に出す。固めた版なら、最初の設計図でチケットの並びを固める

報告の形（機械が見るのは形だけ。中身の正しさは精査が見る）：
  精査（1 回目）  判定: 合格|差し戻し ／ 対象: <ID>... ／ ## 見た行（行の表の行 ID を全部）／ ## 指摘（- F1: …）
  確認（2 回目）  判定: 合格 ／ 対象: <ID>... ／ ## 確認（1 回目の指摘の番号ごとに - F1: 直った）／ ## 直して壊れた所（無ければ「無し」）
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess

from common import FlowError, git, now

FID = re.compile(r"^\s*[-・]\s*(F\d+)\s*[:：]\s*(.*)$", re.M)
NONE_WORDS = {"", "無し", "なし", "-", "—"}
CONFIRM_HEADS = {"確認", "直して壊れた所"}
BP_KEYS = ("id", "title", "source", "mock", "touches", "writer")


def _read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8")


def section(text: str, heading: str) -> str | None:
    m = re.search(rf"^##\s*{re.escape(heading)}\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    return m.group(1).strip() if m else None


def targets(text: str) -> set[str]:
    return {w for ln in re.findall(r"^対象\s*[:：](.*)$", text, re.M) for w in re.split(r"[\s,、]+", ln) if w}


def pick(paths: list[pathlib.Path], tid: str) -> pathlib.Path | None:
    """その葉の報告：「対象:」に ID がある物。報告が 1 つだけなら、それ"""
    hit = [p for p in paths if tid in targets(_read(p))]
    if len(hit) > 1:
        raise FlowError(f"{tid} を対象に持つ報告が 2 つある：{', '.join(map(str, hit))}")
    return hit[0] if hit else (paths[0] if len(paths) == 1 else None)


def seen_problems(text: str, t: dict) -> list[str]:
    """精査の報告の「## 見た行」に、行の表の行 ID（judge-skip の行も）が全部在るか"""
    sec = section(text, "見た行")
    if sec is None:
        return ["精査の報告に「## 見た行」（行の表の行 ID を全部）が無い"]
    need = sorted({*t.get("rows", []), *t.get("judge_skip", [])})
    lack = [r for r in need if not re.search(rf"(?<![\w-]){re.escape(r)}(?![\w-])", sec)]
    return [f"「## 見た行」に無い行：{', '.join(lack[:12])}{' …' if len(lack) > 12 else ''}（全部を見て書き足す）"] if lack else []


def confirm_problems(first: str, conf: str) -> list[str]:
    """確認（2 回目）の形：1 回目の指摘の番号ごとに「直った」。新しい指摘は「直して壊れた所」だけ"""
    fids = [m[0] for m in FID.findall(section(first, "指摘") or "")]
    if not fids:
        return ["差し戻しの精査の「## 指摘」に番号が無い（- F1: ファイル:行・何が・どう直す の形）"]
    out = []
    heads = set(re.findall(r"^##\s*(.+?)\s*$", conf, re.M))
    if heads - CONFIRM_HEADS:
        out.append(f"確認の報告に「## 確認」「## 直して壊れた所」の外の節がある：{', '.join(sorted(heads - CONFIRM_HEADS))}"
                   "（新しい指摘は直して壊れた所だけ。1 回目で見る物は確認で足さない）")
    chk = section(conf, "確認")
    if chk is None:
        return [*out, "確認の報告に「## 確認」（1 回目の指摘の番号ごとに - F1: 直った）が無い"]
    got = {k: v.strip() for k, v in FID.findall(chk)}
    miss = [f for f in fids if f not in got]
    if miss:
        out.append(f"確認に無い指摘：{', '.join(miss)}")
    bad = [f for f in fids if f in got and not got[f].startswith("直った")]
    if bad:
        out.append(f"直っていない指摘：{', '.join(bad)}（直し手が直し、同じ精査の担当がもう 1 回確かめる）")
    extra = sorted(set(got) - set(fids))
    if extra:
        out.append(f"1 回目に無い指摘の番号：{', '.join(extra)}（新しい指摘は「## 直して壊れた所」に）")
    broke = section(conf, "直して壊れた所")
    if broke is None:
        out.append("確認の報告に「## 直して壊れた所」が無い（無ければ「無し」）")
    elif not (broke in NONE_WORDS or (re.match(r"^[\s\-・*]*(無し|なし|ない)", broke) and not FID.search(broke))):   # 「無し」で始まり指摘の番号が無ければ無し（補足は許す・K-1435）
        out.append("直して壊れた所がある（直し手が直し、同じ精査の担当がもう 1 回確かめる）")
    m = re.search(r"^判定[:：]\s*(\S+)", conf, re.M)
    if not m or m.group(1) != "合格":
        out.append("確認の判定が合格でない")
    return out


# ── 固めた版 ──

def lane_base(c, name: str) -> str:
    """係の枝（c/<版>-<係>）の版の名前"""
    rx = (c.cfg.get("cut") or {}).get("lane_rx") or r"-[a-z][a-z0-9]*$"
    return re.sub(rx, "", name)


def frozen_of(c, st: dict, cut: str) -> tuple[str, dict] | None:
    name = cut[2:] if cut.startswith("c/") else cut
    fz = st.get("frozen") or {}
    for v in (name, lane_base(c, name)):
        if v in fz:
            return v, fz[v]
    return None


def check_frozen(c, st: dict, tid: str, cut: str) -> None:
    hit = frozen_of(c, st, cut)
    if not hit:
        return
    v, fz = hit
    if fz.get("ids") is None:
        raise FlowError(f"版 {v} は範囲を固めた。先に切る段の設計図を flow.py blueprint <設計図> で通して、チケットの並びを固める")
    if tid not in fz["ids"]:
        raise FlowError(f"{tid} は、範囲を固めた版 {v} の設計図に無い。固めた後のご要望は次の版の切る段の枝に入れる（今の版は止めずに進める）")


def cmd_freeze(c, a) -> None:
    with c.locked() as st:
        fz = st.setdefault("frozen", {})
        if a.version in fz:
            print(f"版 {a.version} はもう固めてある（{fz[a.version]['at']}）")
            return
        fz[a.version] = {"at": now(), "ids": None, "why": a.why or ""}
    print(f"版 {a.version} の範囲を固めた。設計図（flow.py blueprint）を通すとチケットの並びも固まり、ほかのチケットは cut-review が止める")


# ── 設計図 ──

def load_blueprint(path: pathlib.Path) -> dict:
    from common import _yaml  # noqa: PLC0415
    bp = _yaml(_read(path))
    if not isinstance(bp, dict) or not bp.get("stage") or not isinstance(bp.get("tickets"), list):
        raise FlowError(f"設計図 {path} は stage: <版か段> と tickets: [{{id, title, source, mock, touches, depends_on, writer}}…] の形にする")
    return bp


def blueprint_problems(c, bp: dict) -> list[str]:
    import starting  # noqa: PLC0415
    tk = bp["tickets"]
    out, ids = [], [str(x.get("id", "")) for x in tk if isinstance(x, dict)]
    for i, x in enumerate(tk):
        lack = [k for k in BP_KEYS if not isinstance(x, dict) or x.get(k) in (None, "", [])]
        if lack:
            out.append(f"tickets[{i}]（{(x or {}).get('id', '?') if isinstance(x, dict) else '?'}）に {', '.join(lack)} が無い")
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        out.append(f"同じ番号が 2 回：{', '.join(dup)}")
    deps = {str(x["id"]): {str(d) for d in (x.get("depends_on") or [])} for x in tk if isinstance(x, dict) and x.get("id")}
    for cyc in cycles(deps):
        out.append(f"依存の輪：{' → '.join(cyc)}")
    per = int((c.cfg.get("cut") or {}).get("per_writer") or 2)
    load: dict[str, list[str]] = {}
    for x in tk:
        if isinstance(x, dict) and x.get("writer"):
            load.setdefault(str(x["writer"]), []).append(str(x.get("id")))
    for w, its in sorted(load.items()):
        if len(its) > per:
            out.append(f"書き手 {w} の受け持ちが {len(its)} 本（{', '.join(its)}）。1 人 {per} 本まで")
    touch = {str(x["id"]): starting.touch_set(c, None, {"changes": list(x.get("touches") or [])}) for x in tk if isinstance(x, dict) and x.get("id")}
    keys = sorted(touch)
    for i, a_ in enumerate(keys):
        for b in keys[i + 1:]:
            both = starting.overlapping(touch[a_], touch[b])
            if both and not (reach(deps, a_, b) or reach(deps, b, a_)):
                out.append(f"{a_} と {b} は依存で結ばれずに同じファイルを触る：{', '.join(both[:6])}（ファイルを葉ごとに分ける／"
                           "足すだけの一覧なら catch_up.union・別々の所を直すだけなら overlap_ok／依存にする）")
    return out


def reach(deps: dict, a: str, b: str) -> bool:
    """a から依存をたどって b に着くか"""
    seen, todo = set(), list(deps.get(a, ()))
    while todo:
        x = todo.pop()
        if x == b:
            return True
        if x not in seen:
            seen.add(x)
            todo.extend(deps.get(x, ()))
    return False


def cycles(deps: dict) -> list[list[str]]:
    out, color, stack = [], {}, []

    def visit(n: str) -> None:
        color[n] = 1
        stack.append(n)
        for d in sorted(deps.get(n, ())):
            if d not in deps:
                continue
            if color.get(d) == 1:
                out.append([*stack[stack.index(d):], d])
            elif not color.get(d):
                visit(d)
        stack.pop()
        color[n] = 2
    for n in sorted(deps):
        if not color.get(n):
            visit(n)
    return out


def cmd_blueprint(c, a) -> None:
    path = pathlib.Path(a.file).resolve()
    bp = load_blueprint(path)
    probs = blueprint_problems(c, bp)
    ids = [str(x.get("id")) for x in bp["tickets"] if isinstance(x, dict)]
    with c.locked() as st:
        hit = (st.get("frozen") or {}).get(str(bp["stage"]))
        if hit and hit.get("ids") is not None:
            late = [i for i in ids if i not in hit["ids"]]
            if late:
                probs.append(f"範囲を固めた版 {bp['stage']} に、固めた後のチケットがある：{', '.join(late)}（次の版の設計図に入れる）")
        if probs:
            raise FlowError(f"設計図 {path} の赤（{len(probs)} 件）：\n  " + "\n  ".join(probs))
        if hit is not None and hit.get("ids") is None:
            hit["ids"] = ids
            hit["blueprint"] = str(path)
        st.setdefault("blueprints", {})[str(bp["stage"])] = {"ids": ids, "path": str(path), "at": now(),   # 一本の枝の start が見る（R-248）
                                                             "rows": [{"id": str(x.get("id")), "touches": x.get("touches") or [], "depends_on": x.get("depends_on") or []}
                                                                      for x in bp["tickets"] if isinstance(x, dict)]}
    known = {*ids, *(st.get("tickets") or {})}
    outside = sorted({str(d) for x in bp["tickets"] if isinstance(x, dict) for d in (x.get("depends_on") or []) if str(d) not in known})
    print(f"設計図 {path.name}：{len(ids)} 本・重なりと依存の輪なし" + (f"・版 {bp['stage']} のチケットの並びを固めた" if hit is not None else "")
          + (f"\n注意 — 設計図の外の依存（本線か前の段に在ることを確かめる）：{', '.join(outside)}" if outside else ""))


# ── cut-review ──

def red_of(c, tid: str, cut: str) -> tuple[dict, list[str], dict]:
    """1 本ぶんの切る段の機械の検査（関門の一覧 gate.py を全部）。赤なら FlowError"""
    import cutcheck  # noqa: PLC0415
    import gate  # noqa: PLC0415
    blobs, skipped = cutcheck.cut_blobs(c, tid, cut)
    return blobs, skipped, gate.run(c, tid, cut, stage=cut, at_cut=True)


def report_problems(c, tid: str, cut: str, reports: list[pathlib.Path], confirms: list[pathlib.Path]) -> tuple[pathlib.Path, pathlib.Path | None, str]:
    import cutcheck  # noqa: PLC0415
    import flow  # noqa: PLC0415
    rep = pick(reports, tid)
    if not rep:
        raise FlowError(f"{tid} の精査の報告が無い（報告の「対象:」に {tid} を書く）")
    _md, t = cutcheck.ticket_at(c, tid, cut)
    first = _read(rep)
    probs = seen_problems(first, t)
    v = flow.verdict(rep)
    conf = None
    if v != "合格":
        conf = pick(confirms, tid) if confirms else None
        if not conf:
            probs.append("精査が差し戻し。赤の元ごと（葉ごと）に新しい直し手を同時に起こして直し、同じ精査の担当が確かめた報告を --confirm に渡す")
        else:
            probs += confirm_problems(first, _read(conf))
    if probs:
        raise FlowError(f"{tid} の報告の形：" + "／".join(probs))
    return rep, conf, v


def cmd_cut_review(c, a) -> None:
    ids = [t for arg in a.ids for t in arg.split()]
    if not ids or not a.cut:
        raise FlowError("cut-review には <ID>... と --cut <切る段の枝> が要る（記録するなら --report <精査の報告> も）")
    if a.check:
        return check_only(c, ids, a.cut, getattr(a, "wait", False))
    if not a.report:
        raise FlowError("記録には --report <精査の報告> が要る（記録せずに検査だけなら --check）")
    reports = [pathlib.Path(p).resolve() for p in a.report]
    confirms = [pathlib.Path(p).resolve() for p in (a.confirm or [])]
    reds: dict[str, str] = {}
    for tid in ids:
        msgs = []
        try:
            blobs, skipped, checks = (ci_red_of if on_ci(c) else red_of)(c, tid, a.cut)      # 機械の検査を先に（check_on: ci なら台の結果）（赤は報告の形の赤と一緒に出す）
        except FlowError as e:
            msgs.append(str(e))
        try:
            rep, conf, v = report_problems(c, tid, a.cut, reports, confirms)
        except FlowError as e:
            msgs.append(str(e))
        if msgs:
            reds[tid] = "\n    ".join(msgs)
            continue
        with c.locked() as st:
            st.setdefault("cut_reviews", {})[tid] = {"ref": a.cut, "sha": git(c.root, "rev-parse", a.cut), "path": str(rep), "verdict": v,
                                                     "confirm": str(conf) if conf else "", "blobs": blobs, "skipped": skipped,
                                                     "checks": checks, "at": now()}
        done = "・".join(k for k in ("steps", "fix", "scope", "prior", "smoke") if k in checks)
        print(f"{tid}：切る段の精査を記録した（{v}{'→確認' if conf else ''}・{a.cut}）" + (f"・切る段の検査 {done} 緑" if done else "")
              + (f"・枝に無い生成の試験は飛ばした：{', '.join(skipped)}" if skipped else ""))
    if reds:
        raise FlowError(f"{len(reds)} 本は記録していない（{len(ids) - len(reds)} 本は記録した）：\n" + "\n".join(f"  {k}: {v}" for k, v in reds.items()))


def on_ci(c) -> bool:
    """設定 cut.check_on: ci で、CI の台の外（手元）にいる"""
    return (c.cfg.get("cut") or {}).get("check_on") == "ci" and not os.environ.get("GITHUB_ACTIONS")


def ci_place(c) -> dict:
    """--check を出す置き場：設定 ci.targets のうち容量（capacity）の一番大きい物（R-223）"""
    return max(c.ci_targets, key=lambda t: t["capacity"])


STATE_KEYS = ("tickets", "cut_reviews", "stage_fix", "integration", "closed", "seen", "queue", "frozen", "blueprints", "asked", "checked")


def skill_files(c) -> dict[str, bytes]:
    """台に載せるスキルの写し：このスキル（ticket-flow）と、決まりが使うほかのスキル（ticket_rules.USES・設定 cut.ci_skills）。
    手元でも台の中でも同じ所（このスキルの dir・~/.claude/skills/<名前>）から読む"""
    import ticket_rules  # noqa: PLC0415
    skill = pathlib.Path(__file__).resolve().parent.parent
    others = dict.fromkeys([*ticket_rules.USES, *((c.cfg.get("cut") or {}).get("ci_skills") or [])])   # 設定 cut.ci_skills で足せる
    put: dict[str, bytes] = {}
    for name, root in [("ticket-flow", skill), *((n, pathlib.Path.home() / ".claude" / "skills" / n) for n in others)]:
        if not root.is_dir():
            raise FlowError(f"台に載せるスキル {name} が {root} に無い（決まりが使う・設定 cut.ci_skills）")
        for p in sorted(root.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and ".git" not in p.parts:
                put[f".tf-skill/{name}/{p.relative_to(root).as_posix()}"] = p.read_bytes()
    return put


def skill_mark(c) -> str:
    """スキルの写しの印。台の回の結果（「スキル <印>」）が今のスキルで流した物かを見る（スキルを直した後に、直す前の赤を使い回さない・2026-12-05 PM11）"""
    import hashlib  # noqa: PLC0415
    h = hashlib.sha256()
    for k, v in sorted(skill_files(c).items()):
        h.update(k.encode() + b"\0" + hashlib.sha256(v).digest())
    return h.hexdigest()[:16]


def ci_branch(c, cut: str) -> str | None:
    """台に載せる枝 cc/<切る段の版の 8 桁> をスキルが作って上げる（手の台本で作らない・2026-12-05 PM10・R-245）：切る段の版に、
    スキルの写し（.tf-skill/ticket-flow）・状態の要る鍵と .ticket-flow の控え（.tf-state）・設定 cut.ci_root_files の根のファイル（.tf-root）・
    設定 cut.ci_workflow の workflow（.github/workflows/<名前>）を載せた 1 つのコミット。置き場の remote に、この枝と切る段の枝と本線を上げる。
    設定 cut.ci_workflow が無ければ作らない（None）"""
    import json  # noqa: PLC0415
    import tempfile  # noqa: PLC0415
    cc = c.cfg.get("cut") or {}
    wf = cc.get("ci_workflow")
    if not wf:
        return None
    st = c.load()
    put: dict[str, bytes] = dict(skill_files(c))
    put[".tf-state/state.json"] = json.dumps({**{k: st[k] for k in STATE_KEYS if k in st}, "log": []}, ensure_ascii=False, indent=1).encode()
    sd = c.state_path.parent
    for n in ("local.yaml", "drift.md", "entries.jsonl", "clashes.jsonl", "answers.jsonl"):
        if (sd / n).is_file():
            put[f".tf-state/{n}"] = (sd / n).read_bytes()
    for f in cc.get("ci_root_files") or []:
        if (c.root / f).is_file():
            put[f".tf-root/{f}"] = (c.root / f).read_bytes()
    src = c.root / str(wf)
    if not src.is_file():
        raise FlowError(f"設定 cut.ci_workflow の {wf} が無い（台で切る段の検査を流す workflow）")
    put[f".github/workflows/{src.name}"] = src.read_bytes()
    with tempfile.TemporaryDirectory() as d:
        env = {**os.environ, "GIT_INDEX_FILE": str(pathlib.Path(d) / "index"), "TICKET_FLOW_MERGE": "1"}
        run = lambda *a, inp=None: subprocess.run(["git", "-C", str(c.root), *a], env=env, input=inp, capture_output=True, check=True).stdout.decode().strip()  # noqa: E731
        run("read-tree", cut)
        for path, body in put.items():
            run("update-index", "--add", "--cacheinfo", f"100644,{run('hash-object', '-w', '--stdin', inp=body)},{path}")
        sha = run("commit-tree", run("write-tree"), "-p", cut, "-m", f"台の切る段の検査（{cut}）")
    name = f"cc/{git(c.root, 'rev-parse', '--short=8', cut)}"
    t = ci_place(c)
    remote = t.get("remote") or c.cfg.get("remote") or "origin"
    refs = [f"{sha}:refs/heads/{name}", f"{cut}:refs/heads/{cut}", f"{c.mainline}:refs/heads/{c.mainline}"]
    r = subprocess.run(["git", "-C", str(c.root), "push", "-q", "--force", remote, *refs], capture_output=True, text=True,
                       env={**os.environ, "TICKET_FLOW_MERGE": "1"})
    if r.returncode != 0:
        raise FlowError(f"台に載せる枝 {name} を {remote} に上げられない：{(r.stderr or r.stdout).strip()[-300:]}")
    print(f"台に載せる枝 {name} を {remote} に上げた（切る段 {cut}・スキルと状態の写し）")
    return name


def check_on_ci(c, ids: list[str], cut: str) -> None:
    """手元では流さず CI の台へ出す。組の数＝min(置き場の容量, 本数)・1 組の本数＝本数 ÷ 組の数の切り上げ（R-223）。
    少なく絞るのも細かく割るのもここだけで決まる（2026-12-04 実測：14 組×6 本 3 分 04 秒・84 組×1 本 8 分 13 秒・1 組の 97 秒のうち検査 9 秒）"""
    import concurrent.futures as cf  # noqa: PLC0415
    import shlex  # noqa: PLC0415
    cmd = str((c.cfg.get("cut") or {}).get("check_cmd") or "")
    if "{ids}" not in cmd:
        raise FlowError("cut.check_on: ci には cut.check_cmd（1 組を CI の台で流す命令・{ids}・{cut}・{repo}）が要る。ticket-flow.yaml か local.yaml に書く")
    import cutcheck  # noqa: PLC0415
    have = [x for x in ids if ci_result(c, x, cut, cutcheck.cut_blobs(c, x, cut)[0])[0]]
    if have:                                          # 同じ持ち物の結果がもう在る葉は出さない（その結果を待つ・使う・2026-12-05）
        print(f"同じ持ち物の台の結果がある（出さない）：{', '.join(have)}")
    ids = [x for x in ids if x not in have]
    if not ids:
        return
    ci_branch(c, cut)                                # 台に載せる枝を作って上げてから出す（手の台本で作らない）
    t = ci_place(c)
    n = min(t["capacity"], len(ids))
    per = -(-len(ids) // n)
    groups = [ids[i:i + per] for i in range(0, len(ids), per)]
    print(f"置き場 {t['name']}（容量 {t['capacity']}）へ {len(groups)} 組・1 組 {per} 本")

    def one(g):
        r = subprocess.run(cmd.format(ids=shlex.quote(" ".join(g)), cut=shlex.quote(cut), repo=shlex.quote(str(t["repo"] or ""))),
                           shell=True, cwd=c.root, capture_output=True, text=True)
        return " ".join(g), r.returncode, (r.stdout + r.stderr).strip().splitlines()[-1:] or [""]
    with cf.ThreadPoolExecutor(max_workers=len(groups)) as ex:
        res = list(ex.map(one, groups))
    for g, rc, last in res:
        print(f"{'CI に出した' if rc == 0 else '出せなかった'} {g}: {last[0]}")
    bad = [g for g, rc, _ in res if rc]
    if bad:
        raise FlowError(f"{len(bad)}/{len(groups)} 組を CI に出せなかった：{' / '.join(bad)}（cut.check_cmd の出力を見て直し、その組だけ出し直す）")


def ci_result(c, tid: str, cut: str, blobs: dict) -> tuple[str | None, dict | None, str]:
    """台の回の結果のうち、この葉に使える物（新しい順）：今のスキルの写しで流した（スキル <印>）物で、今の版（版 <枝> <sha>）か、
    この葉の持ち物の印（印 <ID> {…}）が今と同じ物。スキルを直したら、直す前の結果（赤も緑も）は使わない（2026-12-05 PM11）。
    ほかの人のコミットで切る段の枝の先頭が進んでも、この葉の持ち物が同じなら受ける（2026-12-05 代表・R-225）。(本文, artifact, "repo 名前"／訳)"""
    import io  # noqa: PLC0415
    import json  # noqa: PLC0415
    import zipfile  # noqa: PLC0415
    cr = (c.cfg.get("cut") or {}).get("check_result") or {}
    repo, name = ci_place(c)["repo"], str(cr.get("artifact") or "cutcheck-{id}").format(id=tid)
    gh = lambda *x: subprocess.run(["gh", "api", *x], cwd=c.root, capture_output=True)  # noqa: E731
    r = gh(f"repos/{repo}/actions/artifacts?name={name}&per_page=100")
    arts = json.loads(r.stdout or b"{}").get("artifacts") or [] if r.returncode == 0 else []
    arts = sorted((x for x in arts if not x.get("expired")), key=lambda x: x.get("created_at") or "", reverse=True)
    if not arts:
        return None, None, f"台の回の結果（{repo} の artifact {name}）が無い"
    sha = git(c.root, "rev-parse", cut)
    mine = f"スキル {skill_mark(c)}"
    old = 0
    for art in arts:
        z = gh(f"repos/{repo}/actions/artifacts/{art['id']}/zip")
        try:
            text = zipfile.ZipFile(io.BytesIO(z.stdout)).read(str(cr.get("file") or "cutcheck-{id}.txt").format(id=tid)).decode("utf-8", "replace")
        except (zipfile.BadZipFile, KeyError) as e:
            raise FlowError(f"{tid}：台の回の結果を読めない（{e}）。cut.check_result の artifact・file を確かめる") from e
        if not re.search(rf"^{mine}$", text, re.M):
            old += 1
            continue
        m = re.search(rf"^印 {re.escape(tid)} (\{{.*\}})$", text, re.M)
        if f"版 {cut} {sha}" in text or (m and json.loads(m.group(1)) == blobs):
            return text, art, f"{repo} {name}"
    return None, None, f"台の回の結果が今の版（{cut} {sha[:10]}）の物でも、この葉の持ち物が今と同じ物でもない（{len(arts)} 個を見た・うち {old} 個は前のスキルで流した物）"


def wait_ci(c, ids: list[str], cut: str) -> None:
    """--check --wait：台に出した後、葉ごとに使える結果が出るまで待ち、OK／RED を手元に出す（直した人がその場で赤を受け取る・待つのは
    cut.check_wait_min 分まで・2026-12-05 代表）"""
    import time  # noqa: PLC0415
    import cutcheck  # noqa: PLC0415
    limit = time.time() + float((c.cfg.get("cut") or {}).get("check_wait_min", 30)) * 60
    left, reds = list(ids), {}
    while left and time.time() < limit:
        for tid in list(left):
            blobs = cutcheck.cut_blobs(c, tid, cut)[0]
            text, _art, _w = ci_result(c, tid, cut, blobs)
            if text:
                left.remove(tid)
                red = [ln for ln in text.splitlines() if ln.startswith(f"RED {tid}")]
                m = re.search(rf"^結果 {re.escape(tid)} (\{{.*\}})$", text, re.M)
                if not red and m:
                    __import__("onebranch").record_checked(c, tid, cut, blobs, json.loads(m.group(1)))
                print(f"{'RED' if red else 'OK '} {tid}" + (f"：{red[0][len(f'RED {tid}: '):][:600]}" if red else ""), flush=True)
                if red:
                    reds[tid] = red[0]
        if left:
            time.sleep(float(os.environ.get("TICKET_FLOW_CI_POLL", "20")))
    if left:
        raise FlowError(f"{len(left)} 本の台の結果が {(c.cfg.get('cut') or {}).get('check_wait_min', 30)} 分で出なかった：{', '.join(left)}")
    if reds:
        raise FlowError(f"{len(reds)}/{len(ids)} 本が赤：{', '.join(reds)}。全部直してから同じ命令を流し直す")


def ci_red_of(c, tid: str, cut: str) -> tuple[dict, list[str], dict]:
    """記録（--report）を台の回の結果で書く：今の版（sha）で OK の出力と関門の結果（「結果 <ID> {…}」）が無ければ止める。
    手元では検査を流し直さない（R-225）。同じ名前の artifact が幾つあっても、新しい順に見て今の版の物を使う（古い版を拾った・K-1442）。
    記録の checks は手元の記録と同じ形（関門の結果＋台の印）：重い検査の結果が無ければ gate.heavy_missing が止める（始める道と同じ物・K-1499）"""
    import cutcheck  # noqa: PLC0415
    import gate  # noqa: PLC0415
    gate.state_only(c, tid, cut)                     # 台は PM の状態を持たない（固めた版）
    blobs, skipped = cutcheck.cut_blobs(c, tid, cut)
    text, mark, where = ci_result(c, tid, cut, blobs)
    if not text:
        raise FlowError(f"{tid}：{where}。flow.py cut-review {tid} --cut {cut} --check（--wait で結果まで待つ）で台に出し直し、緑を待って記録し直す")
    repo, name = where.split(" ", 1)
    if not re.search(rf"^OK  {re.escape(tid)}$", text, re.M):
        raise FlowError(f"{tid}：台の回の結果が赤（または {tid} の行が無い）。赤を直して --check で台に出し直す")
    m = re.search(rf"^結果 {re.escape(tid)} (\{{.*\}})$", text, re.M)
    if not m:
        raise FlowError(f"{tid}：台の回の結果に関門の結果（結果 {tid} {{…}}）が無い（前のスキルで流した台）。--check で台に出し直す")
    checks = {**json.loads(m.group(1)), "ci": f"{repo} {name} {mark['id']}"}
    lack = gate.heavy_missing(c, checks)
    if lack:
        raise FlowError(f"{tid}：台の回の結果に、切る段の検査 {', '.join(lack)} の結果が無い（台の設定が手元と違う）。台の設定を合わせて --check で出し直す")
    return blobs, skipped, checks


def reentry_files(c, tid: str, blobs: dict) -> list[str]:
    """段の枝に入った葉で、記録すると持ち込んだ版と違う切る段の持ち物（md・試験）があり入れ直しになる物"""
    import flow_take  # noqa: PLC0415
    x = ((c.load().get("tickets") or {}).get(tid)) or {}
    if not x.get("staged"):
        return []
    taken = x.get("cut_blobs") or {}
    return sorted(f for f in flow_take.cut_held(c, tid, blobs) if taken.get(f) != blobs.get(f))


def check_only(c, ids: list[str], cut: str, wait: bool = False) -> None:
    """記録せずに cut-review と同じ機械の検査だけを流す。赤は全部まとめて出す。
    設定 cut.check_on: ci なら手元では流さず CI の台へ出す（CI の台の中＝GITHUB_ACTIONS では流す）。記録（--report）は台の結果で書く"""
    if on_ci(c):
        check_on_ci(c, ids, cut)
        return wait_ci(c, ids, cut) if wait else None
    print(f"版 {cut} {git(c.root, 'rev-parse', cut)}")   # 台の回の出力に残し、記録が同じ版かを見る（ci_red_of）
    print(f"スキル {skill_mark(c)}")                   # 流したスキルの写しの印（ci_result が今のスキルの物だけを使う）
    reds: dict = {}
    reentry: dict = {}
    for tid in ids:
        try:
            blobs, _sk, res = red_of(c, tid, cut)
            __import__("onebranch").record_checked(c, tid, cut, blobs, res)   # 葉の持ち物の印で緑を残す（一本の枝の write → review が見る）
            print(f"OK  {tid}")
            print(f"印 {tid} {json.dumps(blobs, ensure_ascii=False)}")   # この葉の持ち物の印（先頭が進んでも同じ物なら記録に使える・ci_result）
            print(f"結果 {tid} {json.dumps(res, ensure_ascii=False)}")   # 台の回の記録（ci_red_of）が手元の記録と同じ checks を書く
            again = reentry_files(c, tid, blobs)
            if again:
                reentry[tid] = again
        except FlowError as e:
            reds[tid] = str(e)
            print(f"RED {tid}: {e}")
    if reentry:                                       # 記録（--report）すると段の枝で入れ直しになる葉（書き直す前に数える・2026-12-05 PM10）
        print(f"記録すると段の枝で入れ直しになる葉 {len(reentry)} 本：" + " ／ ".join(f"{t}（{', '.join(fs[:4])}）" for t, fs in reentry.items()))
    if reds:
        raise FlowError(f"{len(reds)}/{len(ids)} 本が赤：{', '.join(reds)}。全部直してから同じ命令を流し直す")
