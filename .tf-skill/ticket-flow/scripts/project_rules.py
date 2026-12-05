"""決まりの台帳（~/.claude/rules/registry.yaml）のうち、プロジェクトの台で見る物と、決まりを外す設定（setup.py check・start から）。

  rules_off      設定 rules_off: {R-…: 訳}。その決まりの検査を外す（訳が 4 字に満たない・形の違う外しは setup.py check が赤）。
                 外した物は setup.py check がいつも出す（黙って外れない）
  R-007 始める前の台の確かめ   setup.py check が全部 OK（runner まで）なら印を .ticket-flow/setup-ok.json に書く。start は、
                 今の設定とスキルの中身の印が合う記録が無ければ止める（設定かスキルが変わったら check をやり直す）
  R-114 検査の置き場とつなぎ   .github/workflows のほかの CI の置き場（.gitlab-ci.yml など）が無い。workflow の run: で、検査を ; でつながない
                 （; の前が set・echo・mkdir -p など検査でない物と、; の後が exit の失敗の道は除く）
  R-138 試験の台の版         プロジェクトが書いた版（package.json の engines・.nvmrc・.node-version・.python-version・pyproject の requires-python）と、
                 CI の台の版（vm.tools・workflow の node-version／python-version）が合う。使う言語の版が CI の台に無ければ赤
  R-183 本番の頭             画面を持つプロジェクト（設定 ci.web_rows）は、CSP に nonce と HSTS の頭をどこかで付けている
  決めのある設定（R-004・R-016・R-032・R-039〜R-041）  無ければ赤・外すなら答えの番号つき（decided.py の 1 つの表）
  R-208 スキルの試験         スキルの中身（scripts・hooks・assets・tests）の印が、全部の試験を緑で流した記録（tests/run_all.py が書く）と合う
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re

from common import FlowError, git

SKILL = pathlib.Path(__file__).resolve().parent.parent
TESTED = SKILL / ".tested.json"
RID = re.compile(r"^R-\d{3}$")
OTHER_CI = (".gitlab-ci.yml", ".circleci", "Jenkinsfile", "azure-pipelines.yml", ".travis.yml", "bitbucket-pipelines.yml",
            ".drone.yml", ".buildkite", "appveyor.yml", ".woodpecker.yml")
NOT_CHECK = re.compile(r"^(set|echo|printf|export|unset|mkdir\s+-p|cd|true|:|shift|exit|trap|ulimit|umask|source|\.)(\s|$)")
SHELL_KW = re.compile(r"^(then|do|done|fi|else|elif|esac|in|\}|\{)(\s|$)")


# ── 決まりを外す設定 ──

def rules_off(cfg: dict) -> dict:
    v = cfg.get("rules_off") or {}
    return v if isinstance(v, dict) else {}


def off(c, rid: str) -> bool:
    return rid in rules_off(c.cfg)


def off_problems(cfg: dict) -> list[str]:
    v = cfg.get("rules_off")
    if v is None:
        return []
    if not isinstance(v, dict):
        return ["rules_off は {R-…: 訳} の形にする（決まりの台帳の id と、外す訳）"]
    out = []
    for k, why in v.items():
        if not RID.match(str(k)):
            out.append(f"rules_off の {k} は決まりの台帳の id（R-…）でない")
        elif len(str(why or "").strip()) < 4:
            out.append(f"rules_off の {k} に訳が無い（外す訳を書く。訳の無い外しは決まりを黙って外すのと同じ）")
    return out


# ── 中身の印 ──

def skill_hash() -> str:
    """スキルの中身の印（scripts・hooks・assets・tests の .py・.sh・.yml・.yaml・.json・.mjs）"""
    h = hashlib.sha256()
    for d in ("scripts", "hooks", "assets", "tests"):
        for p in sorted((SKILL / d).rglob("*")):
            if p.is_file() and p.suffix in (".py", ".sh", ".yml", ".yaml", ".json", ".mjs") and "__pycache__" not in p.parts:
                h.update(str(p.relative_to(SKILL)).encode())
                h.update(p.read_bytes())
    return h.hexdigest()


def setup_key(c) -> str:
    return hashlib.sha256((json.dumps(c.cfg, sort_keys=True, ensure_ascii=False, default=str) + skill_hash()).encode()).hexdigest()


def stamp_path(c) -> pathlib.Path:
    return c.root / ".ticket-flow" / "setup-ok.json"


def write_setup_ok(c) -> None:
    p = stamp_path(c)
    p.parent.mkdir(parents=True, exist_ok=True)
    from common import now  # noqa: PLC0415
    p.write_text(json.dumps({"key": setup_key(c), "at": now()}, ensure_ascii=False) + "\n", encoding="utf-8")


def need_setup_ok(c) -> None:
    """R-007：setup.py check が全部 OK になってから始める（設定かスキルが変わったら check をやり直す）"""
    if off(c, "R-007"):
        return
    p = stamp_path(c)
    try:
        rec = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except ValueError:
        rec = {}
    if rec.get("key") != setup_key(c):
        why = "記録が無い" if not rec else "記録の後に設定かスキルが変わった"
        raise FlowError(f"setup.py check が全部 OK の記録が今の設定とスキルに無い（{why}・R-007）。"
                        f"python3 {SKILL / 'scripts' / 'setup.py'} check を流して全部 OK にしてから始める")


# ── R-114 ──

def _run_blocks(text: str) -> list[tuple[int, str]]:
    """workflow の run: の中身（行の番号と中身）"""
    out, lines, i = [], text.splitlines(), 0
    while i < len(lines):
        m = re.match(r"^(\s*)(?:-\s+)?run:\s*(.*)$", lines[i])
        if not m:
            i += 1
            continue
        ind, rest = len(m.group(1)), m.group(2).strip()
        if rest in ("|", "|-", ">", ">-", "|+", ">+"):
            j = i + 1
            while j < len(lines) and (not lines[j].strip() or len(lines[j]) - len(lines[j].lstrip()) > ind):
                out.append((j + 1, lines[j].strip()))
                j += 1
            i = j
            continue
        if len(rest) > 1 and rest[0] == rest[-1] and rest[0] in "\"'":
            rest = rest[1:-1].replace('\\"', '"')
        out.append((i + 1, rest))
        i += 1
    return out


def _split_semis(cmd: str) -> list[str]:
    """; で分けた並び（引用・{ } の中・$( ) の中は分けない）"""
    parts, cur, q, depth = [], "", "", 0
    k = 0
    while k < len(cmd):
        ch = cmd[k]
        if q:
            if ch == "\\" and q == '"':
                cur += cmd[k:k + 2]
                k += 2
                continue
            if ch == q:
                q = ""
        elif ch in "\"'":
            q = ch
        elif ch in "({":
            depth += 1
        elif ch in ")}":
            depth = max(0, depth - 1)
        elif ch == ";" and depth == 0:
            if cmd[k:k + 2] == ";;":
                cur += ";;"
                k += 2
                continue
            parts.append(cur)
            cur = ""
            k += 1
            continue
        cur += ch
        k += 1
    return [p.strip() for p in parts + [cur]]


def semicolon_problems(name: str, text: str) -> list[str]:
    out = []
    for ln, body in _run_blocks(text):
        if body.startswith("#"):
            continue
        segs = _split_semis(body)
        for a, b in zip(segs, segs[1:]):
            if not a or not b or NOT_CHECK.match(a) or re.match(r"^(exit|return)\b", b) or SHELL_KW.match(b) or SHELL_KW.match(a) or re.match(r"^(if|for|while|until|case)\b", a):
                continue
            out.append(f"{name}:{ln} 検査を ; でつないでいる（前の失敗が流れる）：「{a[:60]} ; {b[:40]}」。&& でつなぐ（R-114）")
    return out


def ci_problems(root: pathlib.Path) -> list[str]:
    out = [f"CI の置き場が .github/workflows のほかにある：{n}（検査は .github/workflows だけに書く・R-114）" for n in OTHER_CI if (root / n).exists()]
    wf = root / ".github" / "workflows"
    for p in sorted(wf.glob("*.y*ml")) if wf.is_dir() else []:
        out += semicolon_problems(p.name, p.read_text(encoding="utf-8", errors="replace"))
    return out


# ── R-138 ──

def _major_minor(v: str) -> str | None:
    m = re.search(r"(\d+)(?:\.(\d+))?", str(v))
    return (m.group(1) + (f".{m.group(2)}" if m.group(2) else "")) if m else None


def declared_versions(root: pathlib.Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    pj = root / "package.json"
    if pj.is_file():
        try:
            eng = (json.loads(pj.read_text(encoding="utf-8")).get("engines") or {}).get("node")
        except ValueError:
            eng = None
        if eng:
            out.setdefault("node", []).append(str(eng))
    for f, lang in ((".nvmrc", "node"), (".node-version", "node"), (".python-version", "python")):
        if (root / f).is_file():
            out.setdefault(lang, []).append((root / f).read_text(encoding="utf-8").strip())
    pp = root / "pyproject.toml"
    if pp.is_file():
        m = re.search(r'^requires-python\s*=\s*"([^"]+)"', pp.read_text(encoding="utf-8"), re.M)
        if m:
            out.setdefault("python", []).append(m.group(1))
    return out


def ci_versions(root: pathlib.Path, cfg: dict) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for lang, vs in (((cfg.get("vm") or {}).get("tools")) or {}).items():
        out.setdefault(lang, []).extend(str(v) for v in (vs if isinstance(vs, list) else [vs]))
    wf = root / ".github" / "workflows"
    for p in sorted(wf.glob("*.y*ml")) if wf.is_dir() else []:
        t = p.read_text(encoding="utf-8", errors="replace")
        for lang in ("node", "python"):
            out.setdefault(lang, []).extend(v for v in re.findall(rf"{lang}-version:\s*['\"]?([0-9][0-9.x]*)", t))
    return {k: v for k, v in out.items() if v}


def _fits(want: str, have: str) -> bool:
    """want（>=22・^3.14・22・3.14.x）に have（22・3.14）が合うか"""
    hv = _major_minor(have)
    if not hv:
        return False
    for part in re.split(r"\s*(?:\|\||,)\s*", want):
        m = re.match(r"^\s*(>=|>|<=|<|\^|~|==|=)?\s*v?(\d+(?:\.\d+)?)", part)
        if not m:
            continue
        op, wv = m.group(1) or "", m.group(2)
        key = lambda s: tuple(int(x) for x in s.split("."))  # noqa: E731
        a, b = key(hv), key(wv)
        if op in (">=",) and a < b[:len(a)] or op == ">" and a <= b[:len(a)] or op == "<" and a >= b[:len(a)] or op == "<=" and a > b[:len(a)]:
            return False
        if op in ("", "=", "==", "^", "~") and a[:len(b)] != b[:len(a)]:
            return False
    return True


def version_problems(root: pathlib.Path, cfg: dict) -> list[str]:
    dec, ci = declared_versions(root), ci_versions(root, cfg)
    out = []
    for lang, wants in dec.items():
        if lang not in ci:
            out.append(f"{lang} の版をプロジェクトが書いている（{', '.join(wants)}）のに、CI の台の版（vm.tools か workflow の {lang}-version）が無い（R-138）")
            continue
        bad = [f"{w} ↔ {h}" for w in wants for h in ci[lang] if not _fits(w, h)]
        if bad:
            out.append(f"{lang} の版がプロジェクトと CI の台で合わない：{', '.join(bad)}（R-138）")
    return out


# ── R-183 ──

def header_problems(root: pathlib.Path, cfg: dict) -> list[str]:
    if not (cfg.get("ci") or {}).get("web_rows"):
        return []
    found = lambda rx: bool(git(root, "grep", "-l", "-I", "-E", rx, "HEAD", "--", ".", ":!*test*", ":!*.md", check=False).strip())  # noqa: E731
    out = []
    if not (found("Content-Security-Policy") and found("nonce-")):
        out.append("画面を持つのに、CSP の頭に nonce を付ける所が無い（Content-Security-Policy と nonce-・R-183）")
    if not found("Strict-Transport-Security"):
        out.append("画面を持つのに、HSTS の頭（Strict-Transport-Security）を付ける所が無い（R-183）")
    return out


# ── R-247 ──

def chain_problems(root: pathlib.Path, cfg: dict) -> list[str]:
    """段の CI の workflow の組を、前の組の成功につながない（前の組の赤で後ろの組が飛ばされ、直すと次の赤が出た・2026-12-05 代表）。
    根の組（needs の無い組＝組み立て・範囲の割り出し）につなぐのはよい。ほかの組につなぐ組は if に !cancelled() か always() を書くか、設定 ci.needs_ok に名前を書く"""
    ci = cfg.get("ci") or {}
    wf = root / ".github" / "workflows" / str(ci.get("workflow") or "")
    if not wf.is_file():
        return []
    try:
        import yaml  # noqa: PLC0415
        jobs = (yaml.safe_load(wf.read_text(encoding="utf-8")) or {}).get("jobs") or {}
    except Exception as e:  # noqa: BLE001
        return [f"workflow {wf.name} が読めない：{e}"]
    ok = set(ci.get("needs_ok") or [])
    roots = {n for n, j in jobs.items() if isinstance(j, dict) and not j.get("needs")}   # 根の組（組み立て・範囲の割り出し）につなぐのはよい
    need = lambda j: [j["needs"]] if isinstance(j.get("needs"), str) else list(j.get("needs") or [])  # noqa: E731
    bad = sorted(name for name, j in jobs.items() if isinstance(j, dict) and name not in ok and any(n not in roots for n in need(j))
                 and not re.search(r"!\s*cancelled\(\)|always\(\)", str(j.get("if") or "")))
    return [f"workflow {wf.name} の組 {', '.join(bad)} が前の組の成功につながっている（前の組の赤で飛ばされる）。if: ${{{{ !cancelled() }}}} を書くか、"
            "成果物が要る組なら設定 ci.needs_ok に名前を書く（R-247）"] if bad else []


# ── R-250 ──

LOCAL_FIELDS = ("stage.entry_check", "stage.copy_cmd", "build.self_checks", "start.prepare", "catch_up.regen")
CUT_FIELDS = ("cut.test_shape_checks", "cut.integration_check", "cut.scope_cmd", "cut.prior_tests_cmd", "cut.smoke")


def heavy(cfg: dict, cmd: str) -> str | None:
    """命令が設定 local_heavy の重い命令の形に当たれば、その形"""
    for rx in cfg.get("local_heavy") or []:
        if re.search(str(rx), cmd):
            return str(rx)
    return None


def heavy_problems(cfg: dict) -> list[str]:
    """手元で流れる設定の欄（段の入口・作り手の確かめ・依存の置き場・作り直し・check_on: ci でなければ切る段の検査）に、重い確かめ
    （設定 local_heavy）が入っていたら赤（CI の台の上では許す・2026-12-05 代表 answer=20f21e2b6951）"""
    import decided  # noqa: PLC0415
    if os.environ.get("GITHUB_ACTIONS"):
        return []
    fields = [*LOCAL_FIELDS, *(CUT_FIELDS if (cfg.get("cut") or {}).get("check_on") != "ci" else ())]
    out = []
    for f in fields:
        v = decided.value(cfg, f)
        for cmd in ([v] if isinstance(v, str) else list(v or [])):
            rx = heavy(cfg, str(cmd))
            if rx:
                out.append(f"設定 {f} の命令 {str(cmd)[:80]} は重い確かめ（local_heavy の {rx}）。手元では流さず、段の CI か台に任せる（R-250）")
    return out


# ── R-208 ──

def tested_problems() -> list[str]:
    try:
        rec = json.loads(TESTED.read_text(encoding="utf-8")) if TESTED.is_file() else {}
    except ValueError:
        rec = {}
    if rec.get("hash") == skill_hash() and rec.get("ok"):
        return []
    why = "記録が無い" if not rec else ("前の記録が赤" if not rec.get("ok") else "記録の後にスキルの中身が変わった")
    return [f"スキル ticket-flow の試験を全部緑で流した記録が今の中身に無い（{why}・R-208）。python3 {SKILL / 'tests' / 'run_all.py'} を流す"]


def problems(c) -> list[str]:
    """setup.py check で見る決まり（外した物は見ない）"""
    import decided  # noqa: PLC0415  決めがあるのに設定が無いと黙って前の形に倒れる所（1 つの表）
    out = off_problems(c.cfg) + decided.problems(c)
    for rid, fn in (("R-114", lambda: ci_problems(c.root)), ("R-138", lambda: version_problems(c.root, c.cfg)),
                    ("R-183", lambda: header_problems(c.root, c.cfg)), ("R-247", lambda: chain_problems(c.root, c.cfg)),
                    ("R-250", lambda: heavy_problems(c.cfg)), ("R-208", tested_problems)):
        if not off(c, rid):
            out += fn()
    return out


def off_lines(c) -> list[str]:
    return [f"決まり {k} を外している：{v}" for k, v in rules_off(c.cfg).items()]
