#!/usr/bin/env python3
"""手で作った統合の枝を、スキルの統合の枝（integq・i/_integration）に組み直さずに引き継ぐ（2026-11-28 PM）。

  python3 .ticket-flow/tools/adopt_int.py --check          確かめるだけ（何も書かない）
  python3 .ticket-flow/tools/adopt_int.py --run            確かめが全部通ったら引き継ぐ（統合の枝の先頭・state・local.yaml）
  python3 .ticket-flow/tools/adopt_int.py --run --queue    引き継いだ後、取り込みを 1 回回す（merge.py --queue：integration: true なので段は本線に直に入らない）

確かめ（どれか 1 つでも落ちれば --run は何も書かない）：
  1 取り込みが流れていない（merge.py --queue の回も段の鍵も無い）  2 入れたスキルが統合の枝と integration_skip・hold・integration_build を持ち、台本 int_build.sh が在る
  3 統合の枝が本線を含む  4 入れる段ごとに：段の枝の先頭が統合の枝に含まれる・入っていない葉が無い・読み待ちが無い
  5 外す段は入れる段に無い
引き継ぎ（--run）：MOVE の葉を stage-move で別の段へ → i/_integration を手の統合の枝の先頭に → state に段ごとの entered（今の段の枝の先頭・葉）を書き、
  その段の古い段と本線の直しの記録（stage_fix）と serial_turn を消す → local.yaml の serial: true を integration: true と
  integration_skip・hold・integration_build（int_build.sh を呼ぶ）に替える → integq.coming で「入れる段も外す段も無い」ことを確かめる
"""
from __future__ import annotations

import argparse
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SKILL = pathlib.Path(os.environ.get("TF_SKILL") or pathlib.Path.home() / ".claude" / "skills" / "ticket-flow" / "scripts")   # 試すときは TF_SKILL=<開発の写しの scripts>
INT_REF = "int/m1128"
STAGES = ["段4", "段5", "段6", "段7", "段8", "段9", "段10", "段11", "段12", "段13", "段1-K63"]
SKIP = ["PM-choice", "PM-sync", "PM-rerun", "段1-デザイン", "段13-別"]
BUILD = f'bash "{ROOT}/.ticket-flow/tools/int_build.sh" {{sha}}'   # 代表の決め（11-28）：段が統合の枝に入るたびに組み立てだけ（型の検査と画面の組み立て）。.ticket-flow は版に入らないので根の絶対の道（検査は版の写しの中で流れる）
HOLD = ["PM-choice", "PM-sync", "PM-rerun", "段1-デザイン", "段13-別"]   # 代表の決め：今は本線にも統合の枝にも入れずに置く（stage.hold・後で本線の最新を取り込み直してから入れる）
MOVE = {"K-1101": "段13-別", "K-1002": "段13-別"}   # 代表の決め：別のチケットとして持つ（人の準備待ち）。--run が flow.py stage-move で移す（K-709 は段10 に残す）

sys.path.insert(0, str(SKILL))
os.chdir(ROOT)


def git(*a: str, ok: bool = False) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True)
    if r.returncode and not ok:
        raise SystemExit(f"git {' '.join(a)} が落ちた：{r.stderr.strip()}")
    return r.stdout.strip()


def anc(a: str, b: str) -> bool:
    return subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor", a, b]).returncode == 0


def checks(c, int_ref: str) -> tuple[list[str], dict]:
    import integq
    import mergeq
    import stagefix
    import stageq
    bad, plan = [], {}
    pids = subprocess.run(["pgrep", "-f", "merge.py --queue"], capture_output=True, text=True).stdout.split()
    here = [pid for pid in pids if f"n{ROOT}" in subprocess.run(["lsof", "-a", "-p", pid, "-d", "cwd", "-Fn"], capture_output=True, text=True).stdout.splitlines()]
    if here:                                        # このリポジトリで流れている回だけ（ほかの場所の試験の回は数えない）
        bad.append(f"1 merge.py --queue がこのリポジトリで流れている（pid {', '.join(here)}）。止めてから")
    held = []
    for name in [*STAGES, *SKIP, "_integration"]:
        lk = mergeq.stage_lock(c, f"c/{name}")
        held += [] if lk else [name]
        if lk:
            lk.close()
    if held:
        bad.append(f"1 段の鍵をほかの回が持っている：{', '.join(held)}")
    if not hasattr(integq, "skipped") or "ok" not in stageq.land.__code__.co_varnames:
        bad.append(f"2 入れたスキル（{SKILL}）が統合の枝と integration_skip を持たない。2799b96 より後の版を入れる")
        return bad, plan
    head = git("rev-parse", "-q", "--verify", int_ref, ok=True)
    if not head:
        return bad + [f"3 手の統合の枝 {int_ref} が無い"], plan
    if not anc(c.mainline, head):
        bad.append(f"3 {int_ref} が本線 {c.mainline} を含まない（本線が進んだ：本線を取り込んでから）")
    st = c.load()
    for name in STAGES:
        cut = f"c/{name}"
        sh = git("rev-parse", "-q", "--verify", f"refs/heads/{stageq.branch_of(cut)}", ok=True)
        if not sh:
            bad.append(f"4 段 {name}：段の枝 {stageq.branch_of(cut)} が無い")
            continue
        if not anc(sh, head):
            bad.append(f"4 段 {name}：段の枝の今の先頭 {sh[:10]} が {int_ref} に入っていない（int_put で入れてから）")
        left = [m for m in integq._left(c, st, cut) if m not in MOVE]   # 移す葉は数えない（--run が先に移す）
        away = [m for m in left if (st["tickets"].get(m) or {}).get("stage") != "merge"]
        if away:                                    # 作る段にいる・まだ始めていない葉が残ると、入れ済みの段が外れて統合の枝を組み直す
            bad.append(f"4 段 {name}：段の枝に入っていない葉 {', '.join(away[:8])}（merge まで進めるか flow.py stage-move で外す）")
        n = len(stagefix.unread(st, cut))
        plan[cut] = {"head": sh, "leaves": stageq.staged_leaves(st, cut), "coming": [m for m in left if m not in away], "unread": n,
                     "old_fix": bool((st.get("stage_fix") or {}).get(cut))}
    if not (ROOT / ".ticket-flow" / "tools" / "int_build.sh").is_file():
        bad.append("2 組み立ての検査の台本 .ticket-flow/tools/int_build.sh が無い（stage.integration_build が呼ぶ）")
    if not hasattr(integq, "build_red"):
        bad.append(f"2 入れたスキル（{SKILL}）が stage.integration_build を持たない。9495e6c より後の版を入れる")
    if not hasattr(stageq, "note_wait") or "hold" not in stageq.run.__code__.co_consts.__repr__():
        bad.append(f"2 入れたスキル（{SKILL}）が stage.hold を持たない。置く段が本線に入る")
    for name in [n for n in SKIP if n not in HOLD]:   # 置かない外す段で、中身がもう手の統合の枝にある段は、締める前に段の枝を組み直す
        sh = git("rev-parse", "-q", "--verify", f"refs/heads/i/{name}", ok=True)
        if sh and anc(sh, head) and not integq._left(c, st, f"c/{name}"):
            bad.append(f"5 外す段 {name} はそろっていて、段の枝の中身が {int_ref} に入っている。段ごとに本線へ入ると中身が消える："
                       f"先に flow.py stage-reset {name} --why '<訳>'")
    both = set(STAGES) & set(SKIP)
    if both:
        bad.append(f"5 入れる段と外す段に同じ段：{', '.join(sorted(both))}")
    if stagefix.unread(st, integq.INTEG):
        bad.append("4 統合の枝の読み待ちが残っている（flow.py stage-read _integration）")
    ib = git("rev-parse", "-q", "--verify", f"refs/heads/{integq.IB}", ok=True)
    if ib and ib != head:
        bad.append(f"3 {integq.IB} がもう在り {int_ref} と違う（{ib[:10]}）。中身を確かめて消してから")
    return bad, plan


def edit_yaml() -> None:
    p = ROOT / ".ticket-flow" / "local.yaml"
    text = p.read_text(encoding="utf-8")
    new, n = re.subn(r"(?m)^(\s+)serial:\s*true\b.*$",
                     lambda m: f"{m.group(1)}integration: true   # 2026-11-28 PM：段から本線は統合の枝（adopt_int.py で {INT_REF} を引き継いだ）\n"
                               f"{m.group(1)}integration_skip: [{', '.join(SKIP)}]   # 統合の枝に入れず段ごとに本線へ（別に持つ段）\n"
                     f"{m.group(1)}integration_build: '{BUILD}'   # 段が統合の枝に入るたびに組み立てだけの検査（赤ならその段の段リーダーが段の側で直す）\n"
                     f"{m.group(1)}hold: [{', '.join(HOLD)}]   # 代表の決め：今は本線にも統合の枝にも入れずに置く。入れるときはここから外す", text)
    if n != 1:
        raise SystemExit("local.yaml の stage.serial: true が 1 行で見つからない。手で直す")
    p.write_text(new, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true")
    g.add_argument("--run", action="store_true")
    ap.add_argument("--queue", action="store_true", help="引き継いだ後、取り込みを 1 回回す")
    ap.add_argument("--int", default=INT_REF)
    a = ap.parse_args()
    from common import Ctx, now
    import integq
    import stagefix
    import stageq
    c = Ctx(ROOT)
    bad, plan = checks(c, a.int)
    for cut, p in plan.items():
        print(f"段 {cut[2:]}：先頭 {p['head'][:10]}・葉 {len(p['leaves'])} 本" + ("・古い直しの記録を消す" if p["old_fix"] else "")
              + (f"・あとから段の枝に入る葉 {', '.join(p['coming'])}（統合の枝はそれを待ち、入った差だけ入れ直す）" if p["coming"] else "")
              + (f"・読み待ち {p['unread']} 件（統合の枝は読みを待つ）" if p["unread"] else ""))
    for b in bad:
        print(f"止める — {b}")
    print(f"置いておく段（本線にも統合の枝にも入れない・stage.hold）：{', '.join(HOLD)}")
    if bad:
        return 1
    print("確かめは全部通った")
    if a.check:
        return 0
    for tid, to in MOVE.items():                    # 別に持つ葉を段から外す（段の枝に入っていない葉だけ・stage-move が確かめる）
        if (c.load()["tickets"].get(tid) or {}).get("stage_to") != f"c/{to}":
            subprocess.run([sys.executable, str(SKILL / "flow.py"), "stage-move", tid, to, "--why", "代表の決め：別のチケットとして持つ（人の準備待ち・adopt_int.py）"],
                           cwd=ROOT, check=True)
    head = git("rev-parse", a.int)
    subprocess.run(["git", "-C", str(ROOT), "update-ref", f"refs/heads/{integq.IB}", head],
                   env={**os.environ, "TICKET_FLOW_MERGE": "1"}, check=True)
    with c.locked() as st:
        g = st.setdefault("integration", {})
        ent = g.setdefault("entered", {})
        for i, (cut, p) in enumerate(plan.items()):
            ent[cut] = {"head": p["head"], "sha": head, "at": f"{now()}#{i:02d}", "leaves": p["leaves"], "adopted": a.int}
            stagefix.drop_desk(c, (st.get("stage_fix") or {}).pop(cut, None))
        st.pop("serial_turn", None)
        st.setdefault("log", []).append({"at": now(), "adopt_int": a.int, "head": head, "stages": list(plan)})
    edit_yaml()
    c = Ctx(ROOT)
    go, wait, out = integq.coming(c, c.load())
    print(f"{integq.IB} を {a.int}（{head[:10]}）にし、{len(plan)} 段を入れ済みと書いた。local.yaml を integration: true にした")
    if go or out:
        print(f"止める — 引き継いだ後に入れる段 {go}・外す段 {out} が出た（組み直しになる）。merge.py を流す前に見る")
        return 1
    for k, v in sorted(wait.items()):
        print(f"統合の枝は待つ — 段 {k[2:]}：{v}")
    print("次は取り込みを回す（段の枝に残りの葉を入れ、入った差だけを統合の枝に入れ直し、そろったら統合の枝で全部の CI 1 回）："
          "python3 ~/.claude/skills/ticket-flow/scripts/merge.py --queue")
    if a.queue:
        return subprocess.run([sys.executable, str(SKILL / "merge.py"), "--queue"], cwd=ROOT).returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
