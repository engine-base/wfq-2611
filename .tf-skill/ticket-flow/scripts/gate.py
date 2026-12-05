"""関門の検査の唯一の一覧（切る段と作る段の入口が同じ物を流す・2026-12-04 決める人「切る段で全部通らないと赤にしているはずなのに、通していなかった」）。

前は作る段の入口（advance write → review）でだけ F1（行が試験に出てくるか）と重さを見て、切る段（cut-review）では見ていなかった。
切る段で合格した葉が作る段の入口で初めて赤になった（v1.0.4 K-1461・K-1499）。検査をここの表にだけ置き、呼ぶ所は run だけにする：

  切る段      cut-review の --check・記録（--report）・CI の台の --check（check_on: ci）→ cutstage.red_of → run(at_cut=True)
  作る段の入口 start --cut（flow_take.check_cut_review）・advance write → review・review → build → run(at_cut=False)

表は 3 つ。どの検査も、どちらの入口でも扱いが決まっている（片方にだけ足す所が無い）：
  TICKET  チケットの中身（md・tests:・carry: の試験）を見る。両方の入口で毎回全部流す
  BRANCH  切る段の枝の全体を見る（版を固めた範囲・本線に在る md の運び・依存で結ばれていない葉との重なり）。切る段で流す。
          作る段の入口は、切る段の記録（その葉の物の印が今と同じ・flow_take.check_cut_review）で受ける
  HEAVY   切る段の枝の写しで流す重い検査（範囲・前からの試験・試験の準備）。切る段で流して記録する。作る段の入口は記録に結果が在るかを見る
赤は全部まとめて出す（1 つ目で止めない）。
"""
from __future__ import annotations

import contextlib
import dataclasses
import os
import pathlib
import re
import subprocess
import tempfile

from common import FlowError, git, path_hits


@dataclasses.dataclass
class At:
    """検査する物：ref はチケットと試験を読む版（切る段の枝・作る段は葉の物を重ねた一時の版）。stage は段の名前（版の段か・答えの記録の枝）"""
    c: object
    tid: str
    ref: str
    stage: str
    md: str
    t: dict
    stack: contextlib.ExitStack
    _tree: pathlib.Path | None = None

    def tree(self) -> pathlib.Path:
        """ref の写し（数え直し・重い検査が使う）。1 回だけ作る"""
        if self._tree is None:
            import cutcheck  # noqa: PLC0415
            self._tree = self.stack.enter_context(cutcheck.cut_tree(self.c, self.ref))
        return self._tree

    def show(self, f: str) -> str | None:
        r = subprocess.run(["git", "-C", str(self.c.root), "show", f"{self.ref}:{f}"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        return r.stdout if r.returncode == 0 else None


# ── チケットの中身（TICKET）──

def f1(a: At) -> None:
    """F1 チケットの形：行の表・tests:・changes: があり、tests: の試験が版に在り、行 ID が試験のどれかに出てくる。
    tests: のうち生成物（設定 changes_ignore）は、版に無ければ飛ばす（作り手が後で作る・cutcheck.cut_blobs と同じ）"""
    c, t = a.c, a.t
    probs = []
    if not t["rows"]:
        probs.append("試験の行（行 ID）が 1 つも無い")
    if not t["tests"]:
        probs.append(f"頭の欄 {c.cfg['tickets']['fields']['tests']}: が無いか空")
    if t["changes"] is None:
        probs.append(f"頭の欄 {c.cfg['tickets']['fields']['changes']}: が無い")
    gen, seen = c.cfg.get("changes_ignore") or [], ""
    for f in t["tests"] or []:
        body = a.show(f)
        if body is not None:
            seen += body
        elif not any(path_hits(f, g) for g in gen):
            probs.append(f"試験 {f} がコミットに無い（試験は実装より先にコミットする）")
    # 行 ID は試験の名前に入れる（A2 の判定がそれで引く）。試験に出てこない行は、試験が無いか、ほかのチケットの行を自分の行に数えている
    norm = lambda x: re.sub(r"[-_]", "", x)   # noqa: E731  名前の決まりで - が _ になる言語もある
    lost = [r for r in t["rows"] if r not in seen and norm(r) not in norm(seen)]
    if lost and t["tests"]:
        probs.append(f"行 {', '.join(lost[:8])}{' …' if len(lost) > 8 else ''} が tests: の試験のどれにも出てこない"
                     "（試験を書くか、ほかのチケットの行なら番号の頭を付けずに書く：「K-14 の API-002」）")
    if probs:
        raise FlowError(f"{a.tid} のチケットの形（F1）：" + " ／ ".join(probs))


def weight(a: At) -> None:
    """重さ：1 本が触る重い組（設定 weight.groups）が weight.max を超えたら、分けて切り直す（CI 1 回を軽く保つ）"""
    import decided  # noqa: PLC0415  設定が無ければ黙って見ないに倒さない（R-016）
    if not decided.need(a.c, "R-016"):
        return
    w = a.c.cfg.get("weight") or {}
    groups, mx = w.get("groups") or {}, int(w.get("max", 0) or 0)
    if not groups or not mx:
        return
    hit = sorted(g for g, pats in groups.items() if any(path_hits(ch, pat) for ch in a.t["changes"] or [] for pat in pats))
    if len(hit) > mx:
        raise FlowError(f"{a.tid} は重すぎる：触る重い組が {len(hit)}（{', '.join(hit)}）で上限 {mx} を超える。"
                        f"組ごとにチケットを分けて切り直す（例：{' と '.join(hit)} を別のチケットに）")


def removes(a: At) -> None:
    """消す決め（頭の欄 removes:・merge.pending_removes）：消す物は changes: にも書く（持ち物）。1 つずつのファイルで書き、glob・フォルダ・試験は書かない
    （段の枝で消すのは、この葉がはっきり名指した物だけ・design.md「段で作られた物を消す」）"""
    import merge  # noqa: PLC0415
    from common import header_list  # noqa: PLC0415
    key = merge.removes_field(a.c)
    want = header_list(a.md, key) or []
    changes = a.t.get("changes") or []
    probs = [f"{f}（changes: に無い）" for f in want if f not in changes]
    probs += [f"{f}（1 つのファイルで書く）" for f in want if any(ch in f for ch in "*?") or f.endswith("/")]   # [id] などの [ ] は字のままの道（common.path_hits）
    probs += [f"{f}（試験は消す決めにしない：試験の凍結の外になる）" for f in want if a.c.is_test(f)]
    if probs:
        raise FlowError(f"{a.tid} の消す決め（{key}:）の形：" + " ／ ".join(probs))


def touch(a: At):
    import cutcheck  # noqa: PLC0415
    return cutcheck.check_touch(a.c, a.tid, a.md, a.t)


def shapes(a: At):
    import cutcheck  # noqa: PLC0415
    return cutcheck.check_shapes(a.c, a.tid, a.ref, a.md, a.t)


def fix(a: At):
    import fixflow  # noqa: PLC0415
    return fixflow.check_ticket(a.c, a.tid, a.md, a.t, a.stage)


def steps(a: At):
    import cutcheck  # noqa: PLC0415
    return cutcheck.check_steps(a.c, a.tid, a.md, a.t)


def rules(a: At) -> None:
    """決まりの台帳の決まり（ticket_rules.py の頭）。検索の囲みの数え直しは版の写しで"""
    import ticket_rules  # noqa: PLC0415
    probs = ticket_rules.check(a.c, a.tid, a.md, a.t, a.ref)
    if ticket_rules.needs_tree(a.c, a.md):
        probs += ticket_rules.search_recount(a.c, a.md, a.tree())
    ticket_rules.raise_all(a.tid, probs)


def big(a: At) -> None:
    import versioncheck  # noqa: PLC0415
    versioncheck.big_files(a.c, a.tid, a.ref, a.md, a.t)


def testshape(a: At) -> None:
    """切る段で書いた試験（tests:・carry: の試験の形のファイル）に、プロジェクトの試験の形の検査（設定 cut.test_shape_checks の命令の並び・
    {files}）を版の写しで流す。赤なら止める（段の CI で初めて赤にしない・2026-12-04 v1.0.4 で 35 件・R-235）"""
    import decided  # noqa: PLC0415
    import shlex  # noqa: PLC0415
    import ticket_rules  # noqa: PLC0415
    if not decided.need(a.c, "R-235"):
        return
    files = [f for f in ticket_rules.test_files(a.c, a.md, a.t) if a.show(f) is not None]
    if not files:
        return
    v = decided.value(a.c.cfg, "cut.test_shape_checks")
    reds = []
    for cmd in [v] if isinstance(v, str) else list(v):
        r = subprocess.run(str(cmd).replace("{files}", " ".join(shlex.quote(f) for f in files)), shell=True, cwd=a.tree(),
                           capture_output=True, text=True, errors="replace")
        if r.returncode != 0:
            reds.append(f"{cmd}：" + " ／ ".join((r.stdout + r.stderr).strip().splitlines()[-8:]))
    if reds:
        raise FlowError(f"{a.tid} の試験が試験の形の検査に合わない（R-235・切る段で直す）：\n  " + "\n  ".join(reds))


# ── 切る段の枝の全体（BRANCH）──

def frozen(a: At) -> None:
    import cutstage  # noqa: PLC0415
    cutstage.check_frozen(a.c, a.c.load(), a.tid, a.ref)


def landed(a: At) -> None:
    import cutcheck  # noqa: PLC0415
    cutcheck.check_landed_md(a.c, a.ref)


def owners(a: At) -> None:
    import versioncheck  # noqa: PLC0415
    versioncheck.owners(a.c, a.tid, a.ref)


def integration(a: At) -> None:
    import versioncheck  # noqa: PLC0415
    versioncheck.integration(a.c, a.ref)


def hotspots(a: At) -> None:
    import cutcheck  # noqa: PLC0415
    cutcheck.check_hotspots(a.c, a.tid, a.ref, a.md, a.t)


# ── 重い検査（HEAVY）：設定の鍵があるときだけ ──

def scope(a: At):
    import cutcheck  # noqa: PLC0415
    return cutcheck.check_scope(a.c, a.tid, a.ref, a.md, a.t, a.tree())


def prior(a: At):
    import cutcheck  # noqa: PLC0415
    return cutcheck.check_prior(a.c, a.tid, a.ref, a.md, a.t, a.tree())


def smoke(a: At) -> dict:
    import cutcheck  # noqa: PLC0415
    sm = cutcheck.run_smoke(a.c, a.tid, a.ref, a.md, a.t, a.tree())
    with a.c.locked() as st:
        st.setdefault("cut_smoke", {})[a.tid] = sm
    if not sm["ok"]:
        say = [h + "\n  ".join(["", *sm[k][:10]]) for k, h in (
            ("setup_red", "試験の準備・後片付けが赤（新しい試験の本体の赤は見ていない）："),
            ("body_red", "運ぶ前からの試験（carry:・実装がもう在るので本体も見る。この葉の実装に合わせて替えた物なら「## 前からの試験を替えた所」に替えると書く）が赤：")) if sm[k]]
        raise FlowError(f"{a.tid} の" + "\n".join(say)
                        + (f"\n一緒に流した運ぶ前からの試験（carry:）：{', '.join(sm['carried'])}" if sm["carried"] else "")
                        + (f"\n置いた依存の葉の物：{', '.join(sm['deps'])}" if sm.get("deps") else "")
                        + f"\n記録 {', '.join(sm['junit'])}。試験を直して cut-review をやり直す")
    return {"ok": True, "at": sm["at"], "carried": sm["carried"], "checked": sm["checked"]}


TICKET = (("f1", f1), ("weight", weight), ("removes", removes), ("touch", touch), ("shapes", shapes), ("fix", fix), ("steps", steps), ("rules", rules), ("big", big), ("testshape", testshape))
STATE = (("frozen", frozen),)          # PM の状態（固めた版）を読む：CI の台には無いので、台の結果で記録するときも手元で流す（state_only）
BRANCH = (*STATE, ("landed", landed), ("hotspots", hotspots), ("owners", owners), ("integration", integration))
HEAVY = (("scope", "R-039", scope), ("prior", "R-040", prior), ("smoke", "R-041", smoke))   # 設定の道は decided.DECIDED


def heavy_on(c) -> list[str]:
    """設定で入っている重い検査の名前（切る段の記録に結果が要る物）。設定が無く答えつきで外してもいなければ止める（decided）"""
    import decided  # noqa: PLC0415
    return [name for name, rid, _fn in HEAVY if decided.need(c, rid)]


def heavy_missing(c, checks: dict | None) -> list[str]:
    """記録の checks に結果が無い重い検査（記録の道＝cutstage.ci_red_of と始める道＝run(at_cut=False) が同じ物で見る）"""
    return [k for k in heavy_on(c) if k not in (checks or {})]


def run(c, tid: str, ref: str, *, stage: str | None, at_cut: bool, record: dict | None = None) -> dict:
    """関門を全部流す。at_cut：切る段（TICKET・BRANCH・HEAVY を流す）／作る段の入口（TICKET を流し、HEAVY は切る段の記録 record に
    結果が在るか）。赤は全部まとめて FlowError。緑なら結果（記録に書く物）を返す"""
    import cutcheck  # noqa: PLC0415
    md, t = cutcheck.ticket_at(c, tid, ref)
    res: dict = {}
    reds: list[str] = []
    with contextlib.ExitStack() as stack:
        a = At(c, tid, ref, stage or "", md, t, stack)

        def each(table) -> None:
            for name, fn in table:
                try:
                    out = fn(a)
                except FlowError as e:
                    reds.append(str(e))
                    continue
                if out is not None:
                    res[name] = out
        each(BRANCH if at_cut else ())
        each(TICKET)
        if at_cut and not reds:          # 重い検査（本物の DB など）は、軽い検査が全部緑のときだけ
            on = heavy_on(c)
            each([(name, fn) for name, _rid, fn in HEAVY if name in on])
        elif not at_cut and record is not None:
            lack = heavy_missing(c, record.get("checks"))
            if lack:
                reds.append(f"{tid} の精査の記録に、切る段の検査 {', '.join(lack)} の結果が無い（記録の後に設定が増えた）。cut-review をやり直してから始める")
    if reds:
        raise FlowError("\n".join(reds))
    return res


def state_only(c, tid: str, ref: str) -> None:
    """check_on: ci の記録（cutstage.ci_red_of）：台が流さない STATE だけを手元で流す（ほかは台の結果で受ける）"""
    import cutcheck  # noqa: PLC0415
    md, t = cutcheck.ticket_at(c, tid, ref)
    with contextlib.ExitStack() as stack:
        a = At(c, tid, ref, ref, md, t, stack)
        for _name, fn in STATE:
            fn(a)


COMMIT = (("landed", landed),)   # 切る段の枝を進める時点（git のフック・cut_guard.py）：持ち主の無い本線の md の替え


def commit_guard(c, ref: str) -> None:
    """切る段の枝を進めるコミットの時点で COMMIT を流す（版のほかの葉の cut-review を止める前に、コミットした人のところで止める）"""
    with contextlib.ExitStack() as stack:
        a = At(c, "", ref, ref, "", {}, stack)
        for _name, fn in COMMIT:
            fn(a)


def leaf_ref(c, tid: str, wt: pathlib.Path, cut: str | None) -> str:
    """作る段の入口で検査する版：切る段から始めた葉は、切る段の枝の今の木に、葉の物（チケットの md・tests:・段の設計図でない carry:）だけを
    葉の今の版で重ねた一時のコミット（段の名前・答えの記録・flow.json は切る段の枝と同じに見える）。切る段の無い葉は葉の HEAD"""
    head = git(wt, "rev-parse", "HEAD")
    if not cut or not git(wt, "rev-parse", "-q", "--verify", f"{cut}^{{commit}}", check=False):   # 切る段の枝を消した後は葉の HEAD
        return head
    import cutcheck  # noqa: PLC0415
    import shared  # noqa: PLC0415
    md_path = c.ticket_path(tid, pathlib.Path(".")).as_posix()
    md = subprocess.run(["git", "-C", str(wt), "show", f"HEAD:{md_path}"], capture_output=True, text=True, encoding="utf-8").stdout
    t = c.ticket(tid, wt) if md else {}
    own = dict.fromkeys([md_path, *(t.get("tests") or []), *(f for f in cutcheck.carry_of(c, md) if not shared.is_shared(c, f))])
    with tempfile.TemporaryDirectory() as d:
        env = {**os.environ, "GIT_INDEX_FILE": str(pathlib.Path(d) / "index")}
        run_ = lambda *x: subprocess.run(["git", "-C", str(wt), *x], env=env, capture_output=True, text=True, check=True).stdout.strip()  # noqa: E731
        run_("read-tree", cut)
        for f in own:
            b = git(wt, "rev-parse", "-q", "--verify", f"HEAD:{f}", check=False)
            if b:
                mode = git(wt, "ls-tree", "HEAD", "--", f).split(" ", 1)[0] or "100644"
                run_("update-index", "--add", "--cacheinfo", f"{mode},{b},{f}")
            else:
                run_("update-index", "--force-remove", "--", f)
        return run_("commit-tree", run_("write-tree"), "-p", cut, "-m", f"{tid} 関門を見る版：切る段の枝に葉の物を重ねた")
