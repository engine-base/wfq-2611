"""控え帳（設定 drift: <道>）：決めごとが変わったら 1 行ずつ書く台帳。行の形
`- <YYYY-MM-DD[ HH:MM]> <決定の印> | <何が・どう変わったか> | <探す言葉> | <当たったらどうするか>`
探す言葉は `正規表現` を 1 つ以上（` の中の | は区切りにしない）。` が無ければ、、か , で区切った言葉そのもの。
**探す言葉は「名前の決まった物」で書く**：決定の番号（D-128.28 など）・表や列・口の名前・ファイルの道・エラーの番号・部品の名前。
ふつうの言葉は言い換えで漏れるので受け付けない（英数字 3 字以上の名前を含まない式は止める）。
画面に出す字そのものを変える行だけ、式の頭に `字:` を付けて日本語の式を書ける（その字が探す物そのものなので言い換えが無い）。
式が全部 `字:` の行は、画面を持つチケットにだけ当てる（画面の無いチケットの説明や試験の名前の字は、画面に出ない）。
切った後・作り始めた後に決めごとが変わると、精査の記録や実装は前の前提のまま残り、ファイルも重ならないので機械が止めない
（design.md「先に実装して後で統合する」）。行の後に精査・始めたチケットに探す言葉が当たれば、止めて直させる"""
from __future__ import annotations

import re

from common import Ctx, FlowError, git, path_hits

HEAD = re.compile(r"^\s*-\s*(\d{4}-\d{2}-\d{2})(?:[ T](\d{2}:\d{2}))?\s+(.*)$")


def _fields(s: str) -> list[str]:
    """| で分ける（` の中の | は分けない）"""
    out, cur, code = [], "", False
    for ch in s:
        if ch == "`":
            code = not code
        if ch == "|" and not code:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    return out + [cur.strip()]


def entries(c: Ctx) -> list[dict]:
    path = c.cfg.get("drift")
    p = c.root / path if path else None
    if not p or not p.is_file():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        m = HEAD.match(line)
        f = _fields(m[3]) if m else []
        if len(f) < 3:
            continue
        rx = re.findall(r"`([^`]+)`", f[2]) or [re.escape(w.strip()) for w in re.split(r"[、,]", f[2]) if w.strip()]
        mark = next((w for w in f[0].split() if re.search(r"\d", w)), f[0])   # 報告に書かせる印（数字を含む最初の語）
        weak = [r for r in rx if not r.startswith("字:") and not re.search(r"[A-Za-z0-9_]{3,}", r)]
        if weak:
            raise FlowError(f"控え帳 {path} の行「{mark}」の探す言葉 {'・'.join(weak)} は、言い換えで漏れる。決定の番号・表・口・ファイルの道・エラーの番号など"
                            "名前の決まった物で書く。画面に出す字そのものなら式の頭に 字: を付ける")
        screen = all(r.startswith("字:") for r in rx)
        rx = [r[2:] if r.startswith("字:") else r for r in rx]
        # 時刻の無い行はその日の終わりと見なす（同じ日に始めたチケットも見る側に倒す）
        out.append({"at": f"{m[1]}T{m[2] or '23:59'}", "mark": mark, "what": f[1], "rx": rx, "screen": screen, "do": f[3] if len(f) > 3 else ""})
    return out


def hits(c: Ctx, since: str, text: str, screen: bool = True) -> list[dict]:
    """since（ISO）より後の行のうち、探す言葉が text に 1 つでも当たる物。screen が偽（画面を持たないチケット）なら、字: だけの行は見ない"""
    return [e for e in entries(c) if e["at"] > since[:16] and (screen or not e["screen"]) and any(re.search(r, text) for r in e["rx"])]


def authored_diff(c: Ctx, wt, base: str, shas: list[str] | None = None) -> str:
    """作り手が書いた差分（作り手が作り直す生成物＝設定 changes_ignore は見ない：決定の番号の並びなどが全部の葉に当たるため）。
    shas を渡したら、そのコミット（このチケットの番号で始まる自分のコミット）の差分だけ。取り込み（本線・段の枝）は数えない"""
    ign = c.cfg.get("changes_ignore") or []

    def own(names: str) -> list[str]:   # 生成物を外す当て方は台本の全部と同じ path_hits（git の glob と当て方をずらさない）
        return [f for f in names.splitlines() if f and not any(path_hits(f, g) for g in ign)]
    if shas is None:
        files = own(git(wt, "diff", "--no-renames", "--name-only", base, "HEAD"))
        return git(wt, "diff", "--no-renames", base, "HEAD", "--", *files) if files else ""
    out = []
    for sha in shas:
        files = own(git(wt, "show", "--no-renames", "--name-only", "--format=", sha))
        out.append(git(wt, "show", "--no-renames", "--format=", sha, "--", *files) if files else "")
    return "\n".join(out)


def say(es: list[dict]) -> str:
    return " ／ ".join(f"{e['mark']}（{e['what'][:80]}・当たったら：{e['do'][:80] or '直す'}）" for e in es)
