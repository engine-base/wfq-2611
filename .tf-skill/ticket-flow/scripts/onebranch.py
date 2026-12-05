"""チケットごとに 1 本の枝（2026-12-05 代表 answer=23deb3c02ec9・b2445cd81048・a498ffa116a7・8151636def88・R-248）。
`flow.py start <ID> --stage <版> --by <書き手>` で始めた葉の決まり。どの段も飛ばしたら機械が赤にする（人が守るだけの段を残さない）：

  始める       版の問いを出し切った記録（flow.py asked <版>）が無い・設計図（flow.py blueprint）にこの葉が無い・固めた範囲の外・
               設計図で触るファイルが重なる依存の葉がまだ段の枝に入っていない → start が赤。葉の枝は段の枝の今の先頭（無ければ本線）から切る
  書く＋検査   この葉の枝で `cut-review <ID> --cut t/<ID> --check [--wait]` を緑にする（関門の一覧を全部・台なら台）。緑の記録（持ち物の印）が
               今の葉の物と同じでないと write → review が赤（書いた後に変えたら検査をやり直す）
  精査・記録   review → build は精査の報告（--report・差し戻しなら --confirm）の形を見て、検査の緑が今の版の物かも見て、その場で記録し
               試験を凍結する（tests_sha）。書き手の受け持ちを外す（作る人は別の担当が start --by で受け持つ）
  作る         記録の無い枝で実装済みにしたら赤（verify --self）
  持ち主       作る段の changes-add で、版のほかの葉が持つファイル（依存で結ばれていない）を足したら赤
"""
from __future__ import annotations

import pathlib

from common import Ctx, FlowError, git, now


def stage_ref(stage: str) -> str:
    return stage if stage.startswith("c/") else f"c/{stage}"


def start_checks(c: Ctx, st: dict, tid: str, stage: str) -> str:
    """始めてよいか。よければ葉の枝を切る元（段の枝の先頭か本線）を返す"""
    import cutstage  # noqa: PLC0415
    import stageq  # noqa: PLC0415
    name = stage[2:] if stage.startswith("c/") else stage
    if not (st.get("asked") or {}).get(name):
        raise FlowError(f"版 {name} の問いを出し切った記録が無い。切る前に決める人に聞くことを全部聞き、flow.py asked {name} --answer <答えの番号…> で記録してから始める")
    bp = (st.get("blueprints") or {}).get(name)
    if not bp or tid not in bp.get("ids", []):
        raise FlowError(f"{tid} は版 {name} の設計図に無い。設計図に行を足して flow.py blueprint <設計図> を通してから始める")
    cutstage.check_frozen(c, st, tid, stage_ref(name))
    rows = {str(x.get("id")): x for x in bp.get("rows") or []}
    me = rows.get(tid) or {}
    import starting  # noqa: PLC0415
    mine = [str(f) for f in me.get("touches") or []]
    for d in [str(x) for x in me.get("depends_on") or []]:
        other = rows.get(d) or {}
        both = starting.overlapping(mine, [str(f) for f in other.get("touches") or []])
        y = (st.get("tickets") or {}).get(d) or {}
        if both and y.get("stage") != "done" and not y.get("staged"):
            raise FlowError(f"{tid} は依存の葉 {d} と同じファイルを触る（{', '.join(both[:6])}）。{d} が段の枝に入ってから、その後の最新から始める（持ち主は 1 本ずつ）")
    ib = stageq.branch_of(stage_ref(name))
    return ib if git(c.root, "rev-parse", "-q", "--verify", f"refs/heads/{ib}", check=False) else c.mainline


def blobs_now(c: Ctx, tid: str, x: dict) -> dict:
    import cutcheck  # noqa: PLC0415
    return cutcheck.cut_blobs(c, tid, x["branch"])[0]


def need_checked(c: Ctx, st: dict, tid: str, x: dict) -> dict:
    """検査（cut-review --check）の緑の記録が、今の葉の持ち物と同じ物か"""
    rec = (st.get("checked") or {}).get(tid)
    if not rec or rec.get("blobs") != blobs_now(c, tid, x):
        raise FlowError(f"{tid} の検査の緑の記録が今の葉の物でない（書いた・直した後に流していない）。"
                        f"flow.py cut-review {tid} --cut {x['branch']} --check --wait を緑にしてから進める")
    return rec


def record_checked(c: Ctx, tid: str, ref: str, blobs: dict, checks: dict) -> None:
    """--check が緑のとき（手元でも台の結果でも）に呼ぶ：この葉の持ち物の印で緑を残す"""
    with c.locked() as st:
        st.setdefault("checked", {})[tid] = {"ref": ref, "blobs": blobs, "checks": checks, "at": now()}


def review_to_build(c: Ctx, st: dict, tid: str, x: dict, rep: pathlib.Path | None, conf: pathlib.Path | None) -> None:
    """精査の報告の形と検査の緑を見て、その場で記録する（記録は葉の枝の版 1 か所）"""
    import cutstage  # noqa: PLC0415
    if not rep:
        raise FlowError(f"{tid} は精査の報告（--report・差し戻しなら --confirm も）が要る。精査は書いた後・実装の前に、この枝の差分で 1 回")
    rec = need_checked(c, st, tid, x)
    path, cpath, verdict = cutstage.report_problems(c, tid, x["branch"], [rep], [conf] if conf else [])
    st.setdefault("cut_reviews", {})[tid] = {"ref": x["branch"], "sha": git(c.root, "rev-parse", x["branch"]), "path": str(path), "verdict": verdict,
                                             "confirm": str(cpath) if cpath else "", "blobs": rec["blobs"], "skipped": [],
                                             "checks": rec.get("checks") or {}, "at": now()}
    x.pop("making", None)                           # 書き手の受け持ちはここまで（作る人は別の担当が start --by で受け持つ）


def need_record(st: dict, tid: str, x: dict) -> None:
    if x.get("one") and tid not in (st.get("cut_reviews") or {}):
        raise FlowError(f"{tid} は精査の記録の無い枝で実装済みにしようとした。review → build で精査の報告を渡して記録してから作る")


def changes_add_owner(c: Ctx, st: dict, tid: str, files: list[str]) -> None:
    """版のほかの葉（依存で結ばれていない）が持つファイルを changes-add で足したら赤（持ち主は 1 本・設計図の後から重なるのを止める）"""
    import starting  # noqa: PLC0415
    import stageq  # noqa: PLC0415
    x = st["tickets"][tid]
    mine_stage = stageq.stage_of(tid, x)
    deps = set((c.ticket(tid, pathlib.Path(x["worktree"])).get("depends_on") or [])) if x.get("worktree") else set()
    hits = []
    for k, y in st["tickets"].items():
        if k == tid or y.get("stage") == "done" or stageq.stage_of(k, y) != mine_stage or k in deps:
            continue
        theirs = starting.active_touch(c, k, y)
        if tid in set(c.ticket(k, pathlib.Path(y["worktree"])).get("depends_on") or []) if y.get("worktree") else False:
            continue
        both = starting.overlapping(files, theirs)
        if both:
            hits.append(f"{k}（{', '.join(both[:6])}）")
    if hits:
        raise FlowError(f"{tid} が足そうとしたファイルは版のほかの葉が持つ：{' ／ '.join(hits)}。その葉への depends_on にするか、ファイルを分ける葉を先に入れる"
                        "（持ち主は 1 本・R-248）")
