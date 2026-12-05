"""ticket-flow の段の進め方：切る段の記録の確かめと、切る段の枝から葉の机に持ち込む（flow.py の一部）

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
from common import Ctx, FlowError, git  # noqa: E402
from starting import check_seen, has_screen  # noqa: E402
from flow_checks import check_frozen  # noqa: E402


def check_cut_review(c: Ctx, st: dict, tid: str, ref: str) -> dict:
    """start --cut の前：切る段の精査の記録が在り、その後にチケットと試験が変わっていない"""
    cr = (st.get("cut_reviews") or {}).get(tid)
    me = pathlib.Path(__file__)
    if not cr:
        raise FlowError(f"{tid} は切る段の精査の記録が無い。切る段で精査（R）を 1 回通して指摘を直し、"
                        f"python3 {me} cut-review {tid} --cut {ref} --report <精査の報告> [--confirm <確認の報告>] で記録してから始める")
    import cutcheck  # noqa: PLC0415
    now_blobs, _ = cutcheck.cut_blobs(c, tid, ref)
    diff = own_diff(c, tid, cr["blobs"], now_blobs)
    if diff:
        raise FlowError(f"{tid} は切る段の精査の記録の後に、チケットか試験が変わっている：{', '.join(diff[:8])}。"
                        "変えた差分を精査に見せ、cut-review をやり直してから始める")
    md, _t = cutcheck.ticket_at(c, tid, ref); check_seen(c, st, tid, ref, md)   # noqa: E702
    import drift  # noqa: PLC0415
    late = drift.hits(c, cr["at"], md + "".join(git(c.root, "show", f"{ref}:{f}") for f in own_files(c, tid, cr["blobs"])), has_screen(c, md, tid))
    if late:   # 精査の後に決めごとが変わった：前の前提のまま作り始めない
        raise FlowError(f"{tid} は切る段の精査の後に、当たる決めごとが変わった：{drift.say(late)}。切る段で直して cut-review をやり直してから始める")
    import gate  # noqa: PLC0415
    gate.run(c, tid, ref, stage=ref, at_cut=False, record=cr)   # 関門の一覧を全部（設定が後から増えても持ち込まない・切る段と同じ物）
    return cr


def own_files(c: Ctx, tid: str, blobs: dict) -> list[str]:
    """精査の記録の物のうち、その葉の物：チケットの md・試験・段の設計図（cut.shared）でない carry:（前の記録は決定ログなどを carry: で持っていた）"""
    import shared  # noqa: PLC0415
    md_path = c.ticket_path(tid, pathlib.Path(".")).as_posix()
    return [f for f in blobs if f == md_path or c.is_test(f) or not shared.is_shared(c, f)]


def cut_held(c: Ctx, tid: str, blobs: dict) -> list[str]:
    """切る段の持ち物（正本は切る段だけ・R-241）：その葉のチケットの md と試験（tests:・carry: の試験の形）。carry: の作りのファイル（依存の作り・
    部品・下絵の頁）は作る段で変えてよい物なので入れない（作りのファイルまで止めた・2026-12-05 v1.0.4 K-1434 ほか）"""
    md_path = c.ticket_path(tid, pathlib.Path(".")).as_posix()
    return [f for f in own_files(c, tid, blobs) if f == md_path or c.is_test(f)]


def own_diff(c: Ctx, tid: str, old: dict, new: dict) -> list[str]:
    """2 つの精査の記録（か、記録と今）の、その葉の物の違い"""
    keep = set(own_files(c, tid, old)) | set(own_files(c, tid, new))
    return sorted(f for f in keep if old.get(f) != new.get(f))


def take_cut(c: Ctx, tid: str, wt: pathlib.Path, ref: str) -> None:
    """持ち込みの台本が無いとき：切る段の枝 ref から、チケットの md・その tests: の試験・carry: の物を写す（コミットは place_all）。
    carry: のうち段の設計図（cut.shared）は place_all が全部の段を合わせて置いたので写さない（写すと他の段の節を消す）"""
    import cutcheck  # noqa: PLC0415
    import shared  # noqa: PLC0415
    md, t = cutcheck.ticket_at(c, tid, ref)
    md_path = c.ticket_path(tid, pathlib.Path(".")).as_posix()
    own = [md_path, *(t.get("tests") or [])]
    for f in dict.fromkeys([*own, *(f for f in cutcheck.carry_of(c, md) if not shared.is_shared(c, f))]):
        b = subprocess.run(["git", "-C", str(wt), "show", f"{ref}:{f}"], capture_output=True)
        if b.returncode != 0:
            raise FlowError(f"切る段の枝 {ref} に {f} が無い")
        dst = wt / f
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(b.stdout)


def take_ref(c: Ctx, tid: str, wt: pathlib.Path, ref: str) -> str:
    """持ち込みの台本に渡す枝：チケットの carry: に段の設計図（cut.shared）が書いてあれば、それを外したチケットを載せた一時のコミット
    （親は ref・木は ref と同じでチケットの md だけ違う）。台本が設計図を自分の段の版で上書きしない（前から carry: に決定ログを書いた葉も同じに動く）"""
    import cutcheck  # noqa: PLC0415
    import shared  # noqa: PLC0415
    md, t = cutcheck.ticket_at(c, tid, ref)
    md_path = c.ticket_path(tid, pathlib.Path(".")).as_posix()
    carry = cutcheck.carry_of(c, md)
    keep = [f for f in carry if f == md_path or f in (t.get("tests") or []) or not shared.is_shared(c, f)]
    key = (c.cfg.get("cut") or {}).get("carry_field") or "carry"
    head, sep, rest = md.partition("\n---")
    line = re.compile(rf"^{re.escape(key)}:.*$", re.M)
    if keep == carry or not line.search(head):
        return ref
    md2 = line.sub(f"{key}: [{', '.join(keep)}]", head, count=1) + sep + rest
    blob = subprocess.run(["git", "-C", str(wt), "hash-object", "-w", "--stdin"], input=md2.encode(), capture_output=True, check=True).stdout.decode().strip()
    import tempfile  # noqa: PLC0415
    with tempfile.TemporaryDirectory() as d:
        env = {**os.environ, "GIT_INDEX_FILE": str(pathlib.Path(d) / "index")}
        run = lambda *a: subprocess.run(["git", "-C", str(wt), *a], env=env, capture_output=True, text=True, check=True).stdout.strip()  # noqa: E731
        run("read-tree", ref)
        run("update-index", "--cacheinfo", f"100644,{blob},{md_path}")
        tree = run("write-tree")
        return run("commit-tree", tree, "-p", ref, "-m", f"{tid} 持ち込み用：carry: から段の設計図を外したチケット")


def take(c: Ctx, tid: str, wt: pathlib.Path, ref: str) -> None:
    """切る段の枝 ref から、このチケットの分（md・試験・carry:）を作業場所に置く（台本 cut.take か、ファイルごと写す）。コミットはしない"""
    cmd = (c.cfg.get("cut") or {}).get("take")
    if not cmd:
        take_cut(c, tid, wt, ref)
        return
    import shlex  # noqa: PLC0415
    use = take_ref(c, tid, wt, ref)
    r = subprocess.run(cmd.replace("{ticket}", shlex.quote(tid)).replace("{ref}", shlex.quote(use)), shell=True, cwd=wt,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise FlowError(f"切る段からの持ち込み（cut.take）が失敗：{(r.stdout + r.stderr).strip()[-400:]}")
    if use != ref:   # チケットの md は切る段の版そのもの（carry: を外した一時の版を残さない）
        md_path = c.ticket_path(tid, pathlib.Path(".")).as_posix()
        (wt / md_path).write_bytes(subprocess.run(["git", "-C", str(wt), "show", f"{ref}:{md_path}"], capture_output=True, check=True).stdout)


def place_all(c: Ctx, tid: str, wt: pathlib.Path, cut: str) -> dict:
    """葉の机を作る 1 つの手順（始めるときだけ。始めた後の設計図は段の枝の取り込みで来る）：
    ① 段の設計図（cut.shared）を、本線にまだ入っていない自分の段とそれより前の段の切る段の枝から合わせて置き、1 つのコミットにする（shared.place）
    ② 依存と親をたどってチケットの文を置く（shared.need_md）③ このチケットの md・試験・carry: を置き、1 つのコミットにする（take）。
    ほかの葉のコードの枝は取り込まない。(置く前の版・作ったコミット・先頭・設計図の印) を返す"""
    import shared  # noqa: PLC0415
    pre, commits = git(wt, "rev-parse", "HEAD"), []
    shared.place(c, wt, cut, skip=[c.ticket_path(tid, pathlib.Path(".")).as_posix()])   # 読むだけの写し（持ち物でないので段の枝に入らない・決め 4）
    shared.need_md(c, wt, tid, cut)
    if git(wt, "status", "--porcelain"):
        git(wt, "add", "-A")
        git(wt, "commit", "-qm", f"{tid} docs: 読むだけの写し（段の設計図・依存のチケットの文）を置く")
        commits.append(git(wt, "rev-parse", "HEAD"))
    take(c, tid, wt, cut)
    git(wt, "add", "-A")
    git(wt, "commit", "-qm", f"{tid} test: 切る段（{cut}）のチケットと試験")
    commits.append(git(wt, "rev-parse", "HEAD"))
    return {"pre": pre, "commits": commits, "tip": commits[-1]}


def own_revised(c: Ctx, tid: str, x: dict, cr: dict | None) -> list[str]:
    """始めた後に切る段でその葉の物（md・試験・carry:。設計図は除く）が変わり、精査し直された物"""
    old = x.get("cut_blobs")
    if not (cr and old):
        return []
    if "cut_review_sha" in x:
        if cr.get("sha") == x["cut_review_sha"]:
            return []   # 持ち込んだ後に精査し直されていない（記録の版のずれだけでは持ち込み直さない・K-682）
    elif (cr.get("at") or "") <= ((x.get("history") or [{}])[0].get("at") or ""):
        return []       # 記録を持たない前からの葉：始めた時より前の精査なら持ち込み直さない
    return own_diff(c, tid, old, cr["blobs"])


def retake_own(c: Ctx, tid: str, wt: pathlib.Path, old: dict, new: dict, files: list[str]) -> tuple[list[str], list[str]]:
    """その葉の物（md・試験・設計図でない carry:）だけを、持ち込んだ版 old を元に、切る段で精査し直した版 new へ 3 方向で重ねる
    （作る人が変えた所は残る。前に持ち込んでいない物は切る段の版が正・K-926）。ぶつかれば何も書かない。(入れた物, ぶつかった物) を返す"""
    import shared  # noqa: PLC0415
    blob = lambda sha: subprocess.run(["git", "-C", str(c.root), "cat-file", "blob", sha], capture_output=True, check=True).stdout if sha else None  # noqa: E731
    out, clash = {}, []
    for f in files:
        base, ours, theirs = blob(old.get(f)), shared.show(wt, "HEAD", f), blob(new.get(f))
        body, how = (theirs, "") if base is None else shared.merge_text(base, ours, theirs, fallback=False, path=f)
        if how == "clash":
            clash.append(f)
        elif body != ours:
            out[f] = body
    for f, body in ({} if clash else out).items():
        dst = wt / f
        if body is None:
            dst.unlink(missing_ok=True)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(body)
    if out and not clash:
        git(wt, "add", "-A", "--", *out)
        git(wt, "commit", "-qm", f"{tid} test: 切る段で精査し直したその葉の物を持ち込む")
    return sorted(out), clash


def cut_sync(c: Ctx, tid: str) -> None:
    """実装済みにする前：始めた後に切る段でその葉の物（md・試験・設計図でない carry:）が変わって精査し直されたら、新しい版を持ち込み、
    差分を出して止める（担当は差分を実装に入れてから、もう一度実装済みにする）。変わったことを人が伝えなくても、実装の側が必ず新しい版で終わる。
    段の設計図とほかの葉の md はここで置かない：start だけが置き、その後は段の枝に入れるときに機械が合わせる（葉は段の枝を取り込まない）
    （ここで置き直すと、段の枝で進んだ行を消し・古い版に戻した・K-709・K-771・K-911）"""
    st = c.load()
    x = st["tickets"].get(tid) or {}
    if not (x.get("cut") and x.get("cut_take_sha") and x.get("worktree")):
        return
    cr = (st.get("cut_reviews") or {}).get(tid)
    diff = own_revised(c, tid, x, cr)
    if not diff:
        return
    wt = pathlib.Path(x["worktree"])
    if x.get("tests_sha"):
        check_frozen(c, tid, wt, x, cut_now=False)   # 担当が試験を変えていないかは、新しい版を入れる前に見る（入れた後は精査し直した版が試験の元。切る段の今の版との違いは持ち込んだ後に見る）
    old, new = x.get("cut_blobs") or {}, cr["blobs"]
    wrote, clash = retake_own(c, tid, wt, old, new, diff)
    shown = "\n".join(f"  git diff {old[f]} {new[f]}   # {f}" if f in old and f in new else f"  {f}（{'足された' if f in new else '消えた'}）" for f in diff)
    if clash:
        raise FlowError(f"{tid}：切る段で精査し直した版を持ち込むと、作業場所で変えた所と同じ行がぶつかる：{', '.join(clash[:8])}。"
                        f"次の違いを手で入れてコミットし、もう一度 verify --self：\n{shown}")
    with c.locked() as s2:
        y = s2["tickets"][tid]
        y["cut_blobs"] = new
        y["cut_review_sha"] = cr.get("sha")
        if wrote:
            y["placed"] = {**(y.get("placed") or {}), "commits": [*((y.get("placed") or {}).get("commits") or []), git(wt, "rev-parse", "HEAD")]}
        if y.get("tests_sha"):
            y["tests_sha"] = git(wt, "rev-parse", "HEAD")
    raise FlowError(f"{tid} は始めた後に、切る段でチケットか試験が変わった（精査し直し済み）。新しい版を持ち込んでコミットした。"
                    f"差分を読んで実装に入れてから、もう一度 advance {tid} verify --self：\n{shown}")
