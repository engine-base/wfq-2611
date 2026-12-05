"""切る段の枝 c/<版> にも、作る段 → 段の枝と同じ列を使う（2026-12-05 代表 answer=e975067eb134「順番に流して、入っている物を考慮して入れる
決まりがあるのに、なんで機械的になってないの」・R-243・設定 cut.lanes: true のとき）。

  書く所      書き手・直し手・精査の直しは自分の係の枝 c/<版>-<名前>（設定 cut.lane_rx の形・最新の c/<版> から切る）と自分の作業場所で書く。
              c/<版> へ担当が直にコミットしたら git のフック（cut_guard.py）が止める（共有の作業場所でのコミットも止まる）
  入れる所    merge.py --queue が、c/<版> より先に進んだ係の枝を来た順（c/<版> に無い最初のコミットの時刻）に 1 本ずつ、今の先頭に合わせ直して
              入れる（mergeq.build_tree：係の枝に今の c/<版> を取り込んだ合わせ・段の枝と本線の合わせと同じ作り）。入れる前に関門 COMMIT
              （持ち主の無い本線の md の替え）を流す。ぶつかったら入れずに、書いた人が自分の係の枝で git merge c/<版> を流して解く
  記録        cut-review --report は係の枝でも c/<版> でも、葉の持ち物の印が同じなら台の結果を使う（cutstage.ci_result）
"""
from __future__ import annotations

from common import Ctx, FlowError, git


def lanes(c: Ctx) -> dict[str, list[str]]:
    """{c/<版>: [係の枝…]}（c/<版> の枝が在る物だけ）"""
    import cutstage  # noqa: PLC0415
    refs = git(c.root, "for-each-ref", "--format=%(refname:short)", "refs/heads/c/").split()
    out: dict[str, list[str]] = {}
    for r in refs:
        base = "c/" + cutstage.lane_base(c, r[2:])
        if base != r and base in refs:
            out.setdefault(base, []).append(r)
    return out


def arrived(c: Ctx, lane: str, base: str) -> str:
    """係の枝の c/<版> に無い最初のコミットの時刻（来た順）"""
    ts = git(c.root, "log", "--reverse", "--format=%cI", f"{base}..{lane}", check=False).split()
    return ts[0] if ts else ""


def enter_all(c: Ctx, problems: dict) -> list[str]:
    """係の枝を来た順に c/<版> に入れる。入れた係の枝の並び（入れられない物は problems に訳）"""
    if not (c.cfg.get("cut") or {}).get("lanes"):
        return []
    import gate  # noqa: PLC0415
    import merge as merge_mod  # noqa: PLC0415
    import mergeq  # noqa: PLC0415
    import stageq  # noqa: PLC0415
    done = []
    for base, ls in sorted(lanes(c).items()):
        for lane in sorted((x for x in ls if arrived(c, x, base)), key=lambda x: arrived(c, x, base)):
            tip = git(c.root, "rev-parse", base)
            try:
                new = mergeq.build_tree(c, lane.replace("/", "-"), lane, tip, tag="l", who=base)
                if not mergeq.has(c, tip, new):
                    raise FlowError(f"合わせた版が {base} の今の先頭を含まない")
                gate.commit_guard(c, new)
            except merge_mod.Clash as e:
                problems[lane] = (f"係の枝 {lane} を {base} に入れるとぶつかる：{', '.join(getattr(e, 'files', []) or [])[:300]}。"
                                  f"書いた人が自分の係の枝で git merge {base} を流して解き、コミットする（次の merge.py --queue で入る）")
                continue
            except FlowError as e:
                problems[lane] = f"係の枝 {lane} を {base} に入れない：{e}"
                continue
            stageq.set_ref(c, base, new)
            done.append(lane)
            print(f"係の枝 {lane} を {base} に入れた（来た順・今の先頭に合わせ直して）", flush=True)
    return done
