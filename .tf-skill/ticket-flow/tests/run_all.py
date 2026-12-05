#!/usr/bin/env python3
"""スキル ticket-flow の試験を流す（R-208：スキルを直したら配る前に全部流す）。

  python3 tests/run_all.py [-j <同時の数>]             全部を流す。全部緑なら中身の印を .tested.json に書く
  python3 tests/run_all.py --changed [-j <同時の数>]   直している途中の範囲の回：前に全部緑だった時から変わったファイルを使う試験だけ

試験のファイルを 1 つずつ別の流れで同時に流す。全部の回は、全部緑で、流す前と後でスキルの中身が変わっていなければ、中身の印と
ファイルごとの印を .tested.json に書く。setup.py check はこの印が今の中身と合わなければ赤（project_rules.tested_problems）。
範囲の回は印を書かない（直し終えたら全部を 1 回流す・プロジェクトの段の CI と同じ「範囲 → 全部 1 回」・2026-12-03 代表）。
範囲の選び方：変わった台本を import か名前（<名前>.py）で使う台本をたどり、それらを使う試験を選ぶ。たどれない物
（scripts・tests の .py の外：hooks・assets・設定の形）が変わった・前の全部の回のファイルごとの印が無いときは全部を流す。
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(SKILL / "scripts"))
import project_rules  # noqa: E402

USE = re.compile(r"^\s*(?:from\s+(\w+)\s+import|import\s+(\w+))|\b(\w+)\.py\b", re.M)


def run(f: pathlib.Path) -> tuple[str, int, str]:
    r = subprocess.run([sys.executable, "-m", "unittest", f.stem], cwd=HERE, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return f.name, r.returncode, r.stderr


def file_marks() -> dict[str, str]:
    """skill_hash と同じ物の、ファイルごとの印"""
    out = {}
    for d in ("scripts", "hooks", "assets", "tests"):
        for p in sorted((SKILL / d).rglob("*")):
            if p.is_file() and p.suffix in (".py", ".sh", ".yml", ".yaml", ".json", ".mjs") and "__pycache__" not in p.parts:
                out[str(p.relative_to(SKILL))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def uses(text: str, names: set[str]) -> set[str]:
    return {n for m in USE.finditer(text) for n in m.groups() if n in names}


def pick(changed: list[str], tests: list[pathlib.Path]) -> tuple[list[pathlib.Path], str]:
    """変わったファイルから流す試験。全部に倒すときは訳を返す"""
    scripts = {p.stem: p for p in (SKILL / "scripts").glob("*.py")}
    helpers = {p.stem: p for p in HERE.glob("*.py") if not p.name.startswith("test_") and p.name != "run_all.py"}
    wide = [f for f in changed if not (f.endswith(".py") and f.startswith(("scripts/", "tests/")))]
    if wide:
        return tests, f"たどれない物が変わった：{', '.join(wide[:5])}"
    names = set(scripts) | set(helpers)
    dep = {n: uses(p.read_text(encoding="utf-8", errors="replace"), names) - {n} for n, p in {**scripts, **helpers}.items()}
    hit = {pathlib.Path(f).stem for f in changed}
    grown = True
    while grown:                                    # 変わった物を使う物を、たどれる所まで足す
        more = {n for n, ds in dep.items() if ds & hit} - hit
        grown, hit = bool(more), hit | more
    out = [t for t in tests if t.stem in hit or uses(t.read_text(encoding="utf-8", errors="replace"), names) & hit]
    return out, ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-j", type=int, default=max(2, (os.cpu_count() or 4) // 2))
    ap.add_argument("--changed", action="store_true", help="前に全部緑だった時から変わったファイルを使う試験だけ（印は書かない）")
    a = ap.parse_args()
    before, t0 = project_rules.skill_hash(), time.time()
    files = sorted(HERE.glob("test_*.py"))
    marks = file_marks()
    if a.changed:
        try:
            last = json.loads(project_rules.TESTED.read_text(encoding="utf-8")).get("files") or {}
        except (OSError, ValueError):
            last = {}
        changed = sorted(f for f in set(marks) | set(last) if marks.get(f) != last.get(f))
        if not last:
            print("範囲の回：前の全部の回のファイルごとの印が無いので全部を流す")
        elif not changed:
            print("範囲の回：前に全部緑だった時から変わったファイルが無い")
            return 0
        else:
            files, why = pick(changed, files)
            print(f"範囲の回：変わった {len(changed)} 個（{', '.join(changed[:8])}）→ 試験 {len(files)} ファイル" + (f"（全部：{why}）" if why else ""))
    bad, total = [], 0
    with cf.ThreadPoolExecutor(a.j) as ex:
        for name, code, err in ex.map(run, files):
            tail = [ln for ln in err.splitlines() if ln.startswith(("Ran ", "OK", "FAILED"))]
            total += sum(int(ln.split()[1]) for ln in tail if ln.startswith("Ran "))
            print(f"{'緑' if code == 0 else '赤'}  {name}  {' '.join(tail)}")
            if code:
                bad.append((name, err))
    for name, err in bad:
        print(f"\n── {name} ──\n{err[-4000:]}")
    after = project_rules.skill_hash()
    ok = not bad and before == after
    if a.changed:
        print(f"\n範囲の回 試験 {total} 本・{time.time() - t0:.0f} 秒・" + ("緑（印は書かない。直し終えたら全部を 1 回流す）" if ok else "赤がある" if bad else
              "流している間にスキルの中身が変わった"))
        return 0 if ok else 1
    if ok:
        project_rules.TESTED.write_text(json.dumps({"hash": after, "ok": True, "tests": total, "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                                    "files": marks}, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\n試験 {total} 本・{time.time() - t0:.0f} 秒・" + ("全部緑（中身の印を書いた）" if ok else
          ("赤がある" if bad else "流している間にスキルの中身が変わった（もう 1 回流す）")))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
