#!/usr/bin/env python3
# 使い方：python3 .ticket-flow/tools/tf_add_config.py .ticket-flow/local.yaml（v104-cfg・2026-12-04。前の local.yaml は自分で控えてから）
"""local.yaml に 8 つの設定を足す（ci:・cut:・stage: の塊の頭の次の行に差し込み、start:・build: は末尾に足す）。同じ鍵が既にあれば止める"""
import pathlib, sys, yaml
p = pathlib.Path(sys.argv[1]); text = p.read_text(encoding="utf-8")
T = "/Users/masato0420/Downloads/受託開発/自社事業/kaname/.ticket-flow/tools/tf_checks.py"
NODE = 'export PATH="$HOME/.nvm/versions/node/v22.23.2/bin:/opt/homebrew/bin:$PATH"; '
DW = ("python3 -c \"import subprocess,sys;fs=set(sys.argv[1:]);r=subprocess.run([sys.executable,'scripts/ci/disabled_wait.py','--root','.'],"
      "capture_output=True,text=True);bad=[l for l in r.stdout.splitlines() if l.split(':',1)[0] in fs];"
      "print(chr(10).join(bad) if bad else 'disabled_wait: 葉の試験 %d 本に赤なし' % len(fs));print(r.stderr.strip()) if r.returncode>1 else None;"
      "sys.exit(1 if bad or r.returncode>1 else 0)\" {files}")
add = {
 "ci": [("stage_range_scope", "stage", "R-004：範囲の回 → 緑なら全部。workflow（v3-gate.yml）の scope に stage がある版（K-1500）でだけ回が出る")],
 "cut": [("owned_fields", ["apis", "tests"], "R-228：口と試験の持ち主は版の中で 1 本（screens・mock・acts は葉どうしで分け持つので入れない）"),
         ("integration_check", NODE + "python3 scripts/ci/build_registries.py && python3 scripts/tickets/regen_all.py", "R-229：版の全部の葉を合わせた下書きの木で作り手を全部流す（.d の断片の鍵の二重・番号の重なりで赤）"),
         ("test_shape_checks", [DW], "R-235：葉の試験（{files}）に出た disabled_wait の赤だけ（木の全部は見ない）")],
 "stage": [("copy_cmd", f'python3 "{T}" copy {{sha}} {{files}}', "R-230：入れた後の版で写しの検出。前の先頭に無かった写しだけ赤"),
           ("entry_check", f'python3 "{T}" types {{sha}} {{files}}', "R-236：入れた後の版で CI と同じ型（tsc -b・e2e・next typegen＋web の tsc）。前の先頭に無かった赤だけ")],
}
tail = {"start": [("prepare", NODE + "pnpm install --frozen-lockfile --offline --silent || pnpm install --frozen-lockfile --silent", "R-231：葉の作業場所に部品を置く（置けなければ始めない）")],
        "build": [("self_checks", [f'python3 "{T}" self'], "R-232：葉の持ち物の変えを段の枝の先頭＋まだ入っていない依存の上に 3 方向で置き、増えた型の赤と prettier --check（前からの赤・依存の作りかけでは止めない）")]}
cur = yaml.safe_load(text) or {}
def dump(k, v, c, ind):
    return f"{ind}# {c}\n" + "".join(f"{ind}{l}\n" for l in yaml.safe_dump({k: v}, allow_unicode=True, width=10**6, default_flow_style=False).splitlines())
lines = text.splitlines(keepends=True)
for top, items in add.items():
    if top not in cur:
        tail[top] = items; continue
    for k, _v, _c in items:
        if k in (cur[top] or {}): sys.exit(f"{top}.{k} は既にある")
    i = next(n for n, l in enumerate(lines) if l.startswith(f"{top}:"))
    lines.insert(i + 1, "".join(dump(k, v, c, "  ") for k, v, c in items))
for top, items in tail.items():
    if top in cur: sys.exit(f"{top}: は既にある（中に足す形にする）")
    lines.append(f"\n{top}:\n" + "".join(dump(k, v, c, "  ") for k, v, c in items))
new = "".join(lines)
after = yaml.safe_load(new)
for top in cur:   # 前からの鍵が消えていない
    assert all(k in after[top] for k in (cur[top] or {})) if isinstance(cur[top], dict) else after[top] == cur[top], top
p.write_text(new, encoding="utf-8"); print("足した")
