#!/usr/bin/env python3
"""下絵の頁（1 枚の HTML・絵は data URI）を、代表に出す形にする（2026-11-22・PM）：
絵を img/ のファイルに分け、「代表に聞くこと」の節を外す（聞くことは問い合わせで 1 つずつ聞く・代表の決め）。
  python3 mock_page.py <元.html> <出す先のフォルダ>"""
import base64, pathlib, re, sys
src, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
(out / "img").mkdir(parents=True, exist_ok=True)
s = src.read_text(encoding="utf8")
s = re.sub(r'(<h2[^>]*>[^<]*代表に聞くこと.*?)(?=<h2)', '', s, count=1, flags=re.S)
n = [0]
def rep(m):
    n[0] += 1; name = f"img/{n[0]:03d}.jpg"
    (out / name).write_bytes(base64.b64decode(m.group(2))); return f'src="{name}"'
s = re.sub(r'src="data:image/(jpeg|png);base64,([^"]+)"', rep, s)
s = re.sub(r'^\s*<!doctype html>', '<!DOCTYPE html>', s, flags=re.I)
if not s.lstrip().startswith("<!DOCTYPE"): s = "<!DOCTYPE html>" + s
(out / "index.html").write_text(s, encoding="utf8")
print(n[0], "枚", len(s), "字", "代表に聞くこと" in s)
