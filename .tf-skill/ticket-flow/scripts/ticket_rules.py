"""切る段で、チケットの md と試験を決まりの台帳（~/.claude/rules/registry.yaml）の決まりに照らす（cut-review・--check・cutcheck.run_all から）。
赤は全部まとめて出す。プロジェクトで当たらない決まりは設定 rules_off に {R-…: 訳} で外す（project_rules）。名前の違いは設定で受ける：

  R-052 葉の大きさ      行 ID の数 ≤ cut.max_rows（30）・触るファイル（changes:）の数 ≤ cut.max_changes（15）。見込みの時間は書き手に
                        書かせない（作る時間は plan が状態の履歴の実測から出す・2026-12-05 代表）
  R-054 速さの表        画面か口を変える（頭の欄 screens・apis に値）なら、本文に「今の値」「目標の値」（cut.perf_words）
  R-094 状態の表        状態の列（cut.state_columns：expires_at・used_at・revoked_at・deleted_at…）が出てくるなら「状態 × 入口 × 利用者の状態」の表。
                        表のマスに空き（空・—・-・未定・TBD）が無い
  R-095 分類と型        「分類:」と、その分類の型（test-verification の patterns.json・リポジトリの test-patterns.local.json）を全部受けるか要らない訳
  R-100 人の準備        題名が cut.prep_rx（環境をそろえる・人の準備）なら、8 項目（cut.prep_items）を 1 つずつ「該当」か「要らない＋訳」で
  R-101 担当            頭の欄 assignee が空でなく、AI のセッションや道具の名前でない
  R-107 検索の命令と件数 「全文検索」「同じ類」などを書いたら ```search の囲み。囲みの行は「<命令> → <数> 件」で、命令を切る段の枝の写しで
                        流し直して数が合う（git grep・grep・rg・find と、| の先の grep・wc・sort・uniq・cut・head・tail・tr だけ。
                        cut.prior_tests_cmd・cut.scope_cmd と同じ命令はほかの機械が見るので数え直さない。cut.search_tools に書いた
                        プロジェクトの読むだけの道具の頭で始まる命令は、流して出た行を数える）
  R-117 聞くこと        「## 決める人に聞くこと」（cut.ask_heading）があり、「無し」か、項目ごとに答えの記録（設定 answers・cut.answers）に在る番号
  R-120 G-11〜G-16      6 つを 1 つずつ「N/A・要らない・対象外・該当」か行 ID で判定している
  R-142・R-143 画面の出どころ  頭の欄 screens の画面が flow.json（cut.flow_json・無ければ枝の中の flow.json）に在り、acts が空でなく purpose が 15 字以上
  R-205 試験の規模      行 ID の数 ≥ 画面と口の数（screens・apis）・試験の表の 1 行に → が 4 つ以上（1 行 1 操作でない）が無い
  試験のファイル（tests:・carry: の試験）：
  R-132 画面の葉（画面の行か画面の試験を持つ葉）は、試験のどれかが scrollWidth で横の溢れを数で測る
  R-133 見た目の比べ（toHaveScreenshot・toMatchSnapshot）をする試験は、幅 320・768・1024・1440 と明暗の両方（dark・light）を持つ
  R-136 試験で pkill・killall・docker の stop／kill／rm／compose down をしない
  R-137 試験が名前に test を持たない DB（postgres://…/<名前> など）につながない
"""
from __future__ import annotations

import json
import pathlib
import re
import shlex
import subprocess

from common import FlowError, header_list, header_scalar, parse_ticket

USES = ("test-verification",)   # 決まりが使うほかのスキル（台に載せる枝 cutstage.ci_branch も載せる）
ID_RX = r"[A-Za-z][\w]*-\d+"
EMPTY = {"", "-", "—", "–", "?", "？", "未定", "TBD", "tbd"}
AI_NAME = re.compile(r"(?i)claude|gpt|codex|copilot|cursor|gemini|devin|\bagent\b|\bbot\b|セッション|エージェント|^(?:TS|CS|R|Q)[-_]?\w*$")
STATE_COLS = ["expires_at", "used_at", "revoked_at", "deleted_at", "archived_at", "suspended_at", "cancelled_at", "canceled_at", "closed_at"]
PREP_ITEMS = ["アカウント", "支払い", "鍵", "ドメイン", "運営の情報", "専門家", "CI の台", "本番"]
SEARCH_WORDS = r"全文検索|同じ類|同じ形の(?:所|箇所)|洗い出した"
FIRST_OK = {"grep", "rg", "find"}
PIPE_OK = {"grep", "wc", "sort", "uniq", "cut", "head", "tail", "tr"}
FIND_BAD = {"-exec", "-execdir", "-delete", "-ok", "-okdir", "-fprint", "-fprintf", "-fls"}


def _cc(c) -> dict:
    return c.cfg.get("cut") or {}


def vals(md: str, key: str) -> list[str]:
    v = header_list(md, key)
    if v is not None:
        return [x for x in v if x]
    s = header_scalar(md, key)
    return [s] if s else []


def scalar(md: str, key: str) -> str:
    """頭の欄の 1 行の値（空白を含む字のまま・引用は外す）"""
    m = re.search(rf"^{re.escape(key)}:[ \t]*(.*?)\s*$", md.split("\n---", 1)[0] if md.startswith("---") else md, re.M)
    return m.group(1).strip("'\"") if m else ""


def section(md: str, heading_rx: str) -> str | None:
    m = re.search(rf"^#+\s*(?:{heading_rx})[^\n]*$(.*?)(?=^#{{1,2}}\s|\Z)", md, re.M | re.S)
    return m.group(1) if m else None


def table_cells(body: str) -> list[list[str]]:
    """最初の表の本体の行（見出しと区切りの行を除く）"""
    rows, seen = [], False
    for ln in body.splitlines():
        s = ln.strip()
        if not s.startswith("|"):
            if seen:
                break
            continue
        seen = True
        cells = [x.strip() for x in s.strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", x) for x in cells if x):
            continue
        rows.append(cells)
    return rows[1:] if rows else []


def show(c, ref: str, path: str) -> str | None:
    r = subprocess.run(["git", "-C", str(c.root), "show", f"{ref}:{path}"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout if r.returncode == 0 else None


def files_at(c, ref: str, name: str) -> list[str]:
    r = subprocess.run(["git", "-C", str(c.root), "ls-tree", "-r", "--name-only", ref], capture_output=True, text=True, encoding="utf-8")
    return [f for f in r.stdout.splitlines() if pathlib.PurePosixPath(f).name == name]


# ── チケットの md ──

def size(c, tid: str, md: str, t: dict) -> list[str]:
    cc, out = _cc(c), []
    rows = len(t.get("rows") or []) + len(t.get("judge_skip") or [])
    mx = int(cc.get("max_rows") or 30)
    if rows > mx:
        out.append(f"R-052 行が {rows}（上限 {mx}）。葉を孫に分ける")
    n, mc = len(t.get("changes") or []), int(cc.get("max_changes") or 15)
    done = tid in ((c.load().get("cut_reviews") or {}))   # 精査を記録した葉は記録の時の決まりで見る（作っている途中の葉を分け直さない・2026-12-05 PM11）
    if n > mc and not done:   # 分け方は行と触るファイルの数で機械が決める（見込みの時間は書き手に書かせない・2026-12-05 代表）
        out.append(f"R-052 触るファイルが {n}（上限 {mc}・設定 cut.max_changes）。触るファイルで葉を分ける")
    return out


def assignee(md: str) -> list[str]:
    a = scalar(md, "assignee")
    if not a:
        return ["R-101 担当（assignee）が無い。役か人の名前を書く"]
    return [f"R-101 担当「{a}」は AI のセッションや道具の名前。役か人の名前を書く"] if AI_NAME.search(a) else []


def perf_table(c, md: str) -> list[str]:
    if not (vals(md, "screens") or vals(md, "apis")):
        return []
    words = _cc(c).get("perf_words") or ["今の値", "目標の値"]
    lack = [w for w in words if w not in md]
    return [f"R-054 画面か口を変えるのに、速さの表の「{'」「'.join(lack)}」が無い（切る段で書く）"] if lack else []


def state_table(c, md: str) -> list[str]:
    cols = _cc(c).get("state_columns") or STATE_COLS
    hit = [x for x in cols if re.search(rf"\b{re.escape(x)}\b", md)]
    body = section(md, r"状態\s*[×xX✕]\s*入口")
    if body is None:
        return [f"R-094 状態の列（{', '.join(hit[:4])}）を扱うのに「状態 × 入口 × 利用者の状態」の表が無い"] if hit else []
    rows = table_cells(body)
    if not rows:
        return ["R-094 「状態 × 入口 × 利用者の状態」の節に表が無い"]
    empty = [i + 1 for i, r in enumerate(rows) if any(x in EMPTY for x in r)]
    return [f"R-094 「状態 × 入口 × 利用者の状態」の表に空きマスがある（{', '.join(map(str, empty[:8]))} 行目）。結果・受け持ち・試験を書く"] if empty else []


def patterns(c, md: str, ref: str) -> list[str]:
    import importlib.util  # noqa: PLC0415
    import tempfile  # noqa: PLC0415
    gate = pathlib.Path.home() / ".claude" / "skills" / USES[0] / "scripts" / "pattern_gate.py"
    if not gate.is_file():
        return [f"R-095 型の正本の検査 {gate} が無い（test-verification のスキルを入れる）"]
    spec = importlib.util.spec_from_file_location("pattern_gate", gate)
    pg = importlib.util.module_from_spec(spec)
    import sys  # noqa: PLC0415
    sys.path.insert(0, str(gate.parent))
    spec.loader.exec_module(pg)
    local = _cc(c).get("test_patterns_local") or next(iter(files_at(c, ref, "test-patterns.local.json")), None)
    text = show(c, ref, local) if local else None
    try:
        if text:
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
                f.write(text)
            try:
                d = pg.load(f.name)
            finally:
                pathlib.Path(f.name).unlink(missing_ok=True)
        else:
            d = pg.load(None)
    except SystemExit as e:   # 型の正本・足し分が読めない（同じ ID など）
        return [f"R-095 テストの型が読めない（{local or '正本'}）：{e}"]
    return [f"R-095 {x}" for x in pg.check(md, d)]


def prep(c, md: str) -> list[str]:
    cc = _cc(c)
    if not re.search(cc.get("prep_rx") or r"環境をそろえる|人の準備", scalar(md, "title")):
        return []
    out = []
    for item in cc.get("prep_items") or PREP_ITEMS:
        lines = [ln for ln in md.splitlines() if item in ln]
        ok = any(re.search(r"該当|要らない|不要|N/A", ln) and len(re.sub(r"[\s|*:：・-]", "", ln.replace(item, ""))) >= 6 for ln in lines)
        if not ok:
            out.append(f"R-100 人の準備の「{item}」を「該当」か「要らない＋訳」で書いていない")
    return out


def g_items(md: str) -> list[str]:
    out = []
    for g in ("G-11", "G-12", "G-13", "G-14", "G-15", "G-16"):
        ok = False
        for m in re.finditer(rf"{g}(?![\d〜~])", md):
            seg = re.split(r"G-1[1-6]", md[m.end():].split("\n", 1)[0], maxsplit=1)[0]
            if re.search(r"N/?A|要らない|対象外|該当|無し|なし|" + ID_RX + r"-\w+-\d+|[A-Z0-9]+-[A-Z]+-\d+", seg) and len(seg.strip(" |：:・")) >= 4:
                ok = True
                break
        if not ok:
            out.append(f"R-120 {g} を「該当（行 ID）」か「N/A＋訳」で判定していない")
    return out


def questions(c, md: str, ref: str, need_heading: bool = True) -> list[str]:
    head = _cc(c).get("ask_heading") or "決める人に聞くこと"
    m = re.search(rf"^##\s*{re.escape(head)}\s*$(.*?)(?=^##\s|\Z)", md, re.M | re.S)
    if not m:
        return [f"R-117 「## {head}」が無い（無ければ「無し」と書く）"] if need_heading else []
    body = m.group(1).strip()
    items = [ln.strip()[1:].strip() for ln in body.splitlines() if re.match(r"^\s*[-・*]\s*\S", ln)] or ([body] if body else [])
    if not items:
        return [f"R-117 「## {head}」が空（無ければ「無し」と書く）"]
    import fixflow  # noqa: PLC0415
    known = None
    open_ = []
    for it in items:
        if re.match(r"^(無し|なし|ない)(\b|[ 　—–\-:：。、（(]|$)", it):
            continue
        ids = re.findall(r"\b([0-9a-f]{12})\b", it)
        if ids:
            known = known if known is not None else fixflow.answer_ids(c, ref)
            if all(i in known for i in ids):
                continue
        open_.append(it[:50])
    return [f"R-117 決める人の答えの記録が無い聞くことが残っている（本線に入れない）：{' ／ '.join(open_[:4])}"] if open_ else []


def stage_questions(c, ref: str, leaves: list[str]) -> str | None:
    """R-117 を段から本線に入れる前に：段の枝 ref の葉の md に、答えの記録の無い聞くことが残っていれば、その訳"""
    import project_rules  # noqa: PLC0415
    if project_rules.off(c, "R-117"):
        return None
    left = []
    for tid in leaves:
        md = show(c, ref, c.ticket_path(tid, pathlib.Path(".")).as_posix())
        if md is not None and questions(c, md, ref, need_heading=False):
            left.append(tid)
    return (f"聞くことが残っている葉がある（決める人の答えの記録が無い・R-117）：{', '.join(left)}。答えをもらって記録し、"
            "チケットの「決める人に聞くこと」に答えの番号を書くまで本線に入れない") if left else None


def flow_screens(c, md: str, ref: str) -> list[str]:
    scr = vals(md, "screens")
    if not scr:
        return []
    path = _cc(c).get("flow_json") or next(iter(files_at(c, ref, "flow.json")), None)
    text = show(c, ref, path) if path else None
    if not text:
        return ["R-142 画面を変えるのに、行為から画面を導いた flow.json が無い（設定 cut.flow_json）"]
    try:
        have = {s.get("id"): s for s in json.loads(text).get("screens") or []}
    except ValueError:
        return [f"R-142 {path} が JSON でない"]
    out = []
    for s in scr:
        x = have.get(s)
        if x is None:
            out.append(f"R-142 画面 {s} が {path} に無い（行為から導いていない画面）")
            continue
        if not x.get("acts"):
            out.append(f"R-142 画面 {s} に行為（acts）が無い")
        if len(str(x.get("purpose") or "")) < 15:
            out.append(f"R-143 画面 {s} の purpose が 15 字に満たない")
    return out


def surface(md: str, t: dict) -> list[str]:
    out = []
    n = len(t.get("rows") or []) + len(t.get("judge_skip") or [])
    need = len(set(vals(md, "screens"))) + len(set(vals(md, "apis")))
    if n and n < need:
        out.append(f"R-205 行 {n} が画面と口の数 {need} より少ない（表面積から出す）")
    rx = re.compile(r"\|\s*" + (r"(?:" + "|".join(re.escape(r) for r in t.get("rows") or []) + r")" if t.get("rows") else r"\S+-\w+-\d+") + r"\s*\|")
    many = [ln.split("|")[1].strip() for ln in md.splitlines() if ln.lstrip().startswith("|") and rx.search(ln) and ln.count("→") >= 4]
    if many:
        out.append(f"R-205 1 行に操作が 4 つ以上ある（→ が 4 つ以上）：{', '.join(many[:6])}。1 行 1 操作に分ける")
    return out


# ── 試験のファイル ──

def test_files(c, md: str, t: dict) -> list[str]:
    carry = vals(md, (_cc(c).get("carry_field") or "carry"))
    return list(dict.fromkeys([*(t.get("tests") or []), *(f for f in carry if c.is_test(f))]))


def tests_shapes(c, tid: str, md: str, t: dict, ref: str) -> list[str]:
    files = {f: show(c, ref, f) or "" for f in test_files(c, md, t)}
    out = []
    for f, body in files.items():
        if re.search(r"\b(pkill|killall)\b|docker(?:\s+compose)?\s+(stop|kill|rm|down|restart)\b", body):
            out.append(f"R-136 {f} が名前で止める・Docker を止める（pkill・killall・docker stop など。止めるなら自分で立てた物を PID で）")
        for m in re.finditer(r"(?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?)://[^\s'\"`/]*/([A-Za-z0-9_-]+)", body):
            if "test" not in m.group(1).lower():
                out.append(f"R-137 {f} が試験用でない DB「{m.group(1)}」につなぐ（試験の DB は名前に test を持つ物）")
                break
        if re.search(r"toHaveScreenshot|toMatchSnapshot\(", body):
            lack = [w for w in ("320", "768", "1024", "1440") if not re.search(rf"\b{w}\b", body)] + [w for w in ("dark", "light") if w not in body]
            if lack:
                out.append(f"R-133 {f} は見た目を比べるのに、幅・明暗の {', '.join(lack)} が無い（320・768・1024・1440 と dark・light）")
    if draws_screen(c, md, tid) and not any("scrollWidth" in b for b in files.values()):
        out.append("R-132 画面の葉なのに、横の溢れを数で測る試験（scrollWidth − clientWidth）が無い")
    return out


def draws_screen(c, md: str, tid: str) -> bool:
    """R-132 の「画面の葉」：画面の行（ci.web_rows）か画面の試験（ci.web_tests）を持つ葉。変えるファイルの置き場だけでは見ない
    （apps/web の下の、画面を描かない関数だけの葉に、測れない溢れの試験を求めない・2026-12-03 answer=ba5d8cb827a5）"""
    ci, t = c.cfg.get("ci") or {}, parse_ticket(md, tid, c.cfg)
    if any(re.search(ci.get("web_rows") or r"-UI-", r) for r in t["rows"]):
        return True
    return bool(vals(md, "mock"))   # 下絵（mock:）を持つ葉。試験の名前（ci.web_tests）では決めない（画面を描かない Playwright の試験・2026-12-04 K-1504）


# ── R-107 ──

def search_lines(md: str) -> list[str]:
    return [ln for blk in re.findall(r"^```search[ \t]*\n(.*?)^```", md, re.M | re.S) for ln in blk.splitlines() if ln.strip()]


ERE_ONLY_GNU = re.compile(r"\\[wWbBsSdD<>]")   # Mac の git grep -E（POSIX の ERE）は黙って 0 件にする（Linux では当たる・2026-12-04 K-1457）


def search_static(md: str) -> list[str]:
    if re.search(SEARCH_WORDS, re.sub(r"^```.*?^```", "", md, flags=re.M | re.S)) and not search_lines(md):
        return ["R-107 「全文検索」「同じ類」などを書いたのに ```search の囲み（命令と件数）が無い"]
    return [f"R-107 ```search の grep -E に {m.group(0)} がある（Mac の git grep -E は黙って 0 件・台によって件数が変わる）。"
            f"[[:alnum:]_]・[[:space:]]・[0-9] で書く：{ln[:70]}"
            for ln in search_lines(md) if re.search(r"\bgrep\b.*\s-[A-Za-z]*E", ln) for m in [ERE_ONLY_GNU.search(ln.partition("→")[0])] if m]


def _pipeline(cmd: str) -> list[list[str]] | str:
    lx = shlex.shlex(cmd, posix=True, punctuation_chars="|;&<>()")
    lx.whitespace_split = True
    try:
        toks = list(lx)
    except ValueError as e:
        return f"命令が読めない（{e}）"
    if "`" in cmd or "$(" in cmd:
        return "命令の置き換え（` や $( ）は流さない"
    segs, cur = [], []
    for tk in toks:
        if tk == "|":
            segs.append(cur)
            cur = []
        elif set(tk) <= set(";&<>()"):
            return f"「{tk}」は流さない（| だけでつなぐ）"
        else:
            cur.append(tk)
    segs.append(cur)
    if any(not s for s in segs):
        return "空の命令がある"
    first = segs[0]
    if not (first[0] in FIRST_OK or first[:2] in (["git", "grep"], ["git", "ls-files"])):
        return "数え直せる命令でない（git grep・git ls-files・grep・rg・find）"
    if first[0] == "find" and FIND_BAD & set(first):
        return "find で書き換える・流す命令は流さない"
    if any(s[0] not in PIPE_OK for s in segs[1:]):
        return f"| の先は {'・'.join(sorted(PIPE_OK))} だけ"
    return segs


def _globbed(seg: list[str], tree: pathlib.Path) -> list[str]:
    if seg[0] != "grep":
        return seg
    out, pat_seen = [seg[0]], False
    for tk in seg[1:]:
        if tk.startswith("-") or not pat_seen:
            pat_seen = pat_seen or not tk.startswith("-")
            out.append(tk)
        elif any(ch in tk for ch in "*?["):
            hits = sorted(str(p.relative_to(tree)) for p in tree.glob(tk)) if not tk.startswith("/") else []
            out.extend(hits or [tk])
        else:
            out.append(tk)
    return out


def _run(segs: list[list[str]], tree: pathlib.Path) -> tuple[str, int]:
    data, code = None, 0
    for i, seg in enumerate(segs):
        r = subprocess.run(_globbed(seg, tree), cwd=tree, input=data, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        if r.returncode not in (0, 1) or (r.returncode == 1 and r.stderr.strip()):
            return r.stderr.strip()[:120] or f"終わり方 {r.returncode}", -1
        data, code = r.stdout, r.returncode
    return data or "", code


def _count(segs: list[list[str]], out: str) -> int:
    last = segs[-1]
    if last[0] == "wc" and "-l" in last:
        m = re.search(r"\d+", out)
        return int(m.group()) if m else 0
    if len(segs) == 1 and ("-c" in last or "--count" in last):
        return sum(int(m) for m in re.findall(r"(\d+)\s*$", out, re.M))
    return len([ln for ln in out.splitlines() if ln.strip()])


def search_recount(c, md: str, tree: pathlib.Path) -> list[str]:
    cc = _cc(c)
    skip = [x.split("{", 1)[0].strip() for x in (cc.get("prior_tests_cmd"), cc.get("scope_cmd")) if x]   # ほかの機械が流す命令
    tools = [str(x).strip() for x in cc.get("search_tools") or []]   # プロジェクトの読むだけの道具（流して出た行を数える）
    out = []
    for ln in search_lines(md):
        cmd, _, said = ln.partition("→")
        cmd = cmd.strip().strip("`").strip()
        if any(s and cmd.startswith(s) for s in skip):
            continue
        m = re.match(r"\s*(\d+)\s*件", said)
        if not m:
            out.append(f"R-107 ```search の行に「→ <数> 件」が無い：{ln[:70]}")
            continue
        segs = [shlex.split(cmd)] if any(cmd.startswith(x) for x in tools) else _pipeline(cmd)
        if isinstance(segs, str):
            out.append(f"R-107 ```search の命令を数え直せない（{segs}）：{cmd[:70]}")
            continue
        text, code = _run(segs, tree)
        if code < 0:
            out.append(f"R-107 ```search の命令が流れない（{text}）：{cmd[:70]}")
            continue
        n = _count(segs, text)
        if n != int(m.group(1)):
            out.append(f"R-107 ```search の件数が合わない：書いたのは {m.group(1)} 件・切る段の枝で数え直すと {n} 件：{cmd[:70]}")
    return out


# ── まとめ ──

def check(c, tid: str, md: str, t: dict, ref: str) -> list[str]:
    """木の要らない検査を全部（赤の文の並び）。決まりごとに外せる（rules_off）"""
    import project_rules  # noqa: PLC0415
    on = lambda *rids: not all(project_rules.off(c, r) for r in rids)  # noqa: E731
    out: list[str] = []
    for rids, fn in ((("R-052",), lambda: size(c, tid, md, t)), (("R-101",), lambda: assignee(md)),
                     (("R-054",), lambda: perf_table(c, md)), (("R-094",), lambda: state_table(c, md)),
                     (("R-095",), lambda: patterns(c, md, ref)), (("R-100",), lambda: prep(c, md)), (("R-120",), lambda: g_items(md)),
                     (("R-117",), lambda: questions(c, md, ref)), (("R-142", "R-143"), lambda: flow_screens(c, md, ref)),
                     (("R-205",), lambda: surface(md, t)), (("R-107",), lambda: search_static(md)),
                     (("R-132", "R-133", "R-136", "R-137"), lambda: tests_shapes(c, tid, md, t, ref))):
        if on(*rids):
            out += [p for p in fn() if not project_rules.off(c, p.split(" ", 1)[0])]
    return out


def needs_tree(c, md: str) -> bool:
    import project_rules  # noqa: PLC0415
    return not project_rules.off(c, "R-107") and bool(search_lines(md))


def raise_all(tid: str, probs: list[str]) -> None:
    if probs:
        raise FlowError(f"{tid} が決まりに合わない（切る段で直してから cut-review をやり直す）：\n  " + "\n  ".join(probs))

