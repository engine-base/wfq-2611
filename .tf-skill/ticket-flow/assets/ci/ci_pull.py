#!/usr/bin/env python3
"""重い試験を「取りに行く形」で流す（ticket-flow が置く・標準の部品だけ・CI の台にスキルは無いのでプロジェクトに置く）。

組を前もって決めない。台を N 台立て、どの台も「まだ流していない試験のファイル」を 1 本ずつ取りに行って流す（過去の時間が無くても偏らない）。

  python3 ci/ci_pull.py take   --list <並び> --part <台の名前>   次に流す 1 行を出して 0。もう無ければ 1（while の条件に使う）
  python3 ci/ci_pull.py done   --list <並び> --part <台> --item <行> --rc <番号> --out <置き場>   流した結果の印を置く
  python3 ci/ci_pull.py check  --list <並び> --out <置き場>   どの行にも結果がちょうど 1 つか（落ちも二重も無い）。無ければ 1
  python3 ci/ci_pull.py release --list <並び>                 この回の取り台の印を消す

並び：1 行 1 本の試験のファイル（どの台も同じ版から同じ並びを作る。重そうな物を上に置くと終わりが揃う）。
取り台：CI の置き場の git の印 refs/tf-claim/<回>-<試み>-<並びの印>/<番号> を「無いときだけ作る」push で取る。サーバーが印の鍵を取って作るので、
  同じ番号を 2 つの台が取ることは無い。押し込む物は台ごとに別のコミット（同じ物だと「もう同じ」で緑に見える）。
  台の組は `permissions: { contents: write }`（actions/checkout の印で push する）。GitHub の台でも自分の VM の台でも同じ。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time

NS = "refs/tf-claim"
TRIES = 3


def git(*args: str, check: bool = True, env: dict | None = None) -> subprocess.CompletedProcess:
    r = subprocess.run(["git", *args], capture_output=True, text=True, env=env)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} → {r.returncode}: {r.stderr.strip()[-400:]}")
    return r


def read_list(path: str) -> tuple[list[str], str]:
    items = [ln.strip() for ln in open(path, encoding="utf-8") if ln.strip()]
    return items, hashlib.sha256("\n".join(items).encode()).hexdigest()[:12]


def namespace(h: str) -> str:
    return f"{NS}/{os.environ.get('GITHUB_RUN_ID', 'local')}-{os.environ.get('GITHUB_RUN_ATTEMPT', '1')}-{h}"


def claimed(ns: str) -> set[int]:
    out = git("ls-remote", "origin", f"{ns}/*").stdout
    return {int(ln.rsplit("/", 1)[1]) for ln in out.splitlines() if re.search(r"/\d+$", ln)}


def claim(ns: str, i: int, part: str) -> bool:
    """番号 i を取る。取れたら True・ほかの台が先なら False。網の誤りが続けば RuntimeError"""
    ref = f"{ns}/{i}"
    tree = git("rev-parse", "HEAD^{tree}").stdout.strip()
    idt = {k: v for k, v in os.environ.items()}
    idt.update(GIT_AUTHOR_NAME="tf-claim", GIT_AUTHOR_EMAIL="tf-claim@invalid", GIT_COMMITTER_NAME="tf-claim", GIT_COMMITTER_EMAIL="tf-claim@invalid")
    sha = git("commit-tree", tree, "-m", f"tf-claim {part} {i} {time.time_ns()}", env=idt).stdout.strip()
    last = ""
    for k in range(TRIES):
        r = git("push", "--porcelain", "origin", f"--force-with-lease={ref}:", f"{sha}:{ref}", check=False)
        last = (r.stdout + r.stderr).strip()[-400:]
        # 取れたかは push の答えの文で決めない（作れたのに誤りが返る・答えの形が違う、で 1 本が誰にも流されずに落ちた）。
        #   置き場の印が今どのコミットを指すかを見て決める：自分のコミットなら取れた・ほかのコミットならほかの台が先・無ければ試し直す
        now = git("ls-remote", "origin", ref, check=False)
        if now.returncode == 0:
            got = now.stdout.split("\t", 1)[0].strip()
            if got:
                return got == sha
        time.sleep(2 * (k + 1))
    raise RuntimeError(f"取り台に押し込めない（{ref}）：{last}")


def take(items: list[str], h: str, part: str) -> int | None:
    ns = namespace(h)
    known: set[int] = set()
    while True:
        known |= claimed(ns)
        todo = [i for i in range(len(items)) if i not in known]
        if not todo:
            return None
        m = re.search(r"(\d+)$", part)
        i = todo[(int(m.group(1)) if m else 0) % len(todo)]   # 台ごとに残りの前のほうの別の 1 本（全部の台が同じ 1 本を取り合うと、取れない台が待つ）
        if claim(ns, i, part):
            return i
        known.add(i)


def check(items: list[str], h: str, out: str) -> list[str]:
    got: dict[int, list[dict]] = {}
    for f in sorted(os.listdir(out)) if os.path.isdir(out) else []:
        if f.endswith(".json"):
            r = json.load(open(os.path.join(out, f), encoding="utf-8"))
            got.setdefault(int(r["i"]), []).append(r)
    bad = []
    for i, it in enumerate(items):
        rs = got.get(i, [])
        if not rs:
            bad.append(f"[{i}] {it} の結果が無い（落ちた）")
        elif len(rs) > 1:
            bad.append(f"[{i}] {it} を {len(rs)} 回流した")
        elif (rs[0]["item"], rs[0]["hash"]) != (it, h):
            bad.append(f"[{i}] 並びが違う（台は {rs[0]['item']}・印 {rs[0]['hash']}）")
    bad += [f"[{i}] 並びに無い番号の結果がある" for i in sorted(set(got) - set(range(len(items))))]
    return bad


def release(h: str) -> int:
    refs = [ln.split("\t", 1)[1] for ln in git("ls-remote", "origin", f"{namespace(h)}/*").stdout.splitlines() if "\t" in ln]
    for k in range(0, len(refs), 500):
        git("push", "origin", "--delete", *refs[k:k + 500], check=False)
    return len(refs)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["take", "done", "check", "release"])
    ap.add_argument("--list", required=True)
    ap.add_argument("--part", default="")
    ap.add_argument("--item", default="")
    ap.add_argument("--rc", type=int, default=0)
    ap.add_argument("--out", default="pull-results")
    a = ap.parse_args()
    items, h = read_list(a.list)
    if a.cmd == "take":
        try:
            i = take(items, h, a.part)
        except RuntimeError as e:
            print(f"★ {e}", file=sys.stderr)
            return 2
        if i is None:
            return 1
        print(items[i])
        return 0
    if a.cmd == "done":
        os.makedirs(a.out, exist_ok=True)
        i = items.index(a.item)
        with open(os.path.join(a.out, f"{i}-{a.part}.json"), "w", encoding="utf-8") as f:
            json.dump({"i": i, "item": a.item, "part": a.part, "rc": a.rc, "hash": h}, f, ensure_ascii=False)
        return 0
    if a.cmd == "check":
        bad = check(items, h, a.out)
        for b in bad:
            print(f"★ {b}")
        print(f"並び {len(items)} 本・問題 {len(bad)}（並びの印 {h}）")
        return 1 if bad else 0
    print(f"取り台の印を消した：{release(h)} 本")
    return 0


if __name__ == "__main__":
    sys.exit(main())
