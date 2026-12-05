#!/usr/bin/env python3
"""台をそろえる（references/design.md の §6・references/setup.md）。どの PC・どのアカウントでも同じ手順。

  setup.py check [--root <リポジトリ>] [--no-runner]
        その PC で流せるかを全部確かめ、足りない物と直し方を出す。足りない物があれば終わり方 1
  setup.py install-hooks [--root <リポジトリ>]
        フック 3 つを入れる（試験を変えさせない・答えの記録・本線を守る）。何度流しても同じ結果
  setup.py install-runner [--root <リポジトリ>] [--name <名前>] [--dir <置き場>] [--dry-run]
        GitHub から登録の鍵をもらい、self-hosted runner を落として、このリポジトリに登録し、常に動くサービスにする
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import platform
import re
import shutil
import subprocess
import sys

SKILL = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
from common import Ctx, FlowError, git  # noqa: E402

GONE = ("preflight", "preflight_jobs", "preflight_skip", "recheck_jobs")   # 無くなった設定（書いてあれば check が赤）
GONE_FLOW = ("start_overlap", "ci.web_defer", "ci.queue_depth", "ci.stage_branches", "ci.stage_ci_each", "ci.early_reserve",
             "ci.idle_call_jobs", "ci.foreign_red_jobs",
             "stage.human")   # チケットごとの CI・依存の待ち・段の枝を使わない形・人の確認を飛ばす設定（2026-11-24 に無くなった）
USER_SETTINGS = lambda: pathlib.Path(os.environ.get("TICKET_FLOW_USER_SETTINGS") or pathlib.Path.home() / ".claude" / "settings.json")  # noqa: E731
HOOK_DIR = '"$HOME/.claude/skills/ticket-flow/hooks"'


def sh(*cmd: str) -> subprocess.CompletedProcess:
    return subprocess.run(list(cmd), capture_output=True, text=True, encoding="utf-8", errors="replace")


def repo_slug(root: pathlib.Path) -> str | None:
    r = sh("gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner")
    if r.returncode == 0 and r.stdout.strip():
        return r.stdout.strip().splitlines()[0]
    url = git(root, "remote", "get-url", "origin", check=False)
    m = re.search(r"github\.com[:/](.+?)(\.git)?$", url)
    return m.group(1) if m else None


def workflow_problems(root: pathlib.Path, cfg: dict) -> list[str]:
    wf = root / ".github" / "workflows" / cfg["ci"]["workflow"]
    if not wf.is_file():
        return [f"workflow {wf.relative_to(root)} が無い（references/ci-contract.md の形で置く）"]
    text = wf.read_text(encoding="utf-8")
    probs = []
    if "workflow_dispatch" not in text:
        probs.append(f"workflow {wf.name} に手で動かす口（workflow_dispatch）が無い")
    try:   # YAML として読む（1 行の書き方 `ticket: { … }` も読む）。読めなければ行の形で
        import yaml  # noqa: PLC0415
        d = yaml.safe_load(text) or {}
        on = d.get("on", d.get(True)) or {}
        inputs = set(((on.get("workflow_dispatch") or {}).get("inputs") or {}))
    except Exception:  # noqa: BLE001
        inputs = set(re.findall(r"^\s+([A-Za-z_][\w-]*):", text, re.M))
    for k, name in cfg["ci"]["inputs"].items():
        if name not in inputs:
            probs.append(f"workflow {wf.name} の入力に {name}（{k}）が無い（ci.inputs の入力は全部 dispatch で渡すので、渡すと回が落ちる）："
                         f"on.workflow_dispatch.inputs に {name} を足すか、ci.inputs から {k} を外す（references/ci-contract.md「入口」）")
    for w in sorted((root / ".github" / "workflows").glob("*.y*ml")):   # 同時の数を勝手に絞らない（R-223）
        if "max-parallel" in w.read_text(encoding="utf-8"):
            probs.append(f"workflow {w.name} に max-parallel がある（R-223）。外して、同時の数は台の空きに任せる")
    if "self-hosted" not in text:
        probs.append(f"workflow {wf.name} が self-hosted の台を使っていない（runs-on: [self-hosted, …]）")
    if cfg["ci"]["artifact"] not in text:
        probs.append(f"workflow {wf.name} が JUnit の記録を artifact「{cfg['ci']['artifact']}」で出していない")
    return probs


def config_problems(c) -> list[str]:
    """設定の後から足した鍵（重さ・切る段）が、その台で使える形か。無くなった設定が書かれていれば赤"""
    probs, cfg = [], c.cfg
    gone = [k for k in GONE if k in cfg]
    if gone:   # 消えた設定を黙って読み飛ばさない（書けば戻せると思わせない）
        probs.append(f"設定 {', '.join(gone)} は無くなった（CI と同じ検査を手元で流さない・2026-11-22 決める人）。ticket-flow.yaml から消す。"
                     "出来は切る段の詳細で決まり、赤は段の全部の CI が全部返す")
    gone = [k for k in GONE_FLOW if (((cfg.get(k.split(".", 1)[0]) or {}).get(k.split(".", 1)[1])) if "." in k else cfg.get(k)) is not None]
    if gone:
        probs.append(f"設定 {', '.join(gone)} は無くなった（チケットごとの CI は流さない・依存も重なりも待たない・葉は全部段の枝を通る・人の確認は必ず通す・"
                     "2026-11-24 決める人）。ticket-flow.yaml から消す")
    w = cfg.get("weight") or {}
    if (w.get("groups") or {}) and not isinstance(w.get("max"), int):
        probs.append("weight.groups があるのに weight.max（1 本が触ってよい重い組の数）が数でない")
    take = (cfg.get("cut") or {}).get("take") or ""
    for tok in take.split():
        if tok.endswith((".py", ".sh", ".mjs", ".js")) and not (c.root / tok).is_file():
            probs.append(f"cut.take の台本 {tok} が無い")
    if "staging_branch" not in (cfg.get("stage") or {}):   # 本線に入れた版を staging に配る枝（本線の上げ先と違えば黙って配りが漏れる）
        probs.append("設定 stage.staging_branch（staging が配る元の remote の枝。本線に入れたら remote_mainline と一緒に同じ版を上げる）が無い。"
                     "本線の上げ先と同じならその名前、staging を配らないなら none")
    import cutcheck  # noqa: PLC0415  切る段の検査（touch_rules・test_registries・cut.scope_cmd／prior_tests_cmd／smoke）の形
    probs += cutcheck.config_problems(cfg)
    import fixflow  # noqa: PLC0415  本線に入った後の直し（版の段）
    probs += fixflow.config_problems(cfg)
    import ci_place  # noqa: PLC0415  CI の置き場と台・コミットの文の形はプロジェクトの設定で決める（R-084・R-085・R-169）
    return probs + copy_check_problems(c) + ci_place.config_problems(cfg)


def copy_check_problems(c) -> list[str]:
    """写しの検出（assets/ci/dup_check.py を写した ci の台本）：設定 copy_check が無い・読めない・workflow が流していなければ赤"""
    v = c.cfg.get("copy_check")
    if v is None:
        return ["設定 copy_check（写しの検出の設定の JSON の置き場。init_ci.py が ci/dup-check.json を作る）が無い。"
                "使わないなら copy_check: \"none: <訳>\"（design.md「写しを作らせない」）"]
    if isinstance(v, str) and v.startswith("none:"):
        return [] if v[5:].strip() else ["copy_check: \"none: <訳>\" の訳が空"]
    f = c.root / str(v)
    if not f.is_file():
        return [f"copy_check の設定 {v} が無い（init_ci.py が作る・形は assets/ci/dup_check.py の頭）"]
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("dup_check", SKILL / "assets" / "ci" / "dup_check.py")
    dup = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dup)
    try:
        probs = [f"copy_check {v}：{x}" for x in dup.config_problems(json.loads(f.read_text(encoding="utf-8")))]
    except ValueError as e:
        return [f"copy_check の設定 {v} が JSON でない：{e}"]
    wf = c.root / ".github" / "workflows" / c.cfg["ci"]["workflow"]
    if wf.is_file() and "dup_check.py" not in wf.read_text(encoding="utf-8"):
        probs.append(f"workflow {wf.name} が写しの検出（python3 ci/dup_check.py）を流していない（速い段に入れる・init_ci.py か雛形の check）")
    if not (c.root / "ci" / "dup_check.py").is_file():
        probs.append("ci/dup_check.py が無い（init_ci.py が写す・CI の台にスキルは無い）")
    return probs


def cmd_check(a) -> int:
    root = pathlib.Path(a.root).resolve()
    bad, ok = [], []
    for tool, why in (("git", "git"), ("gh", "GitHub の CLI（brew install gh）"), ("docker", "試験の DB を立てる（Docker Desktop など）")):
        (ok if shutil.which(tool) else bad).append(f"{tool}" + ("" if shutil.which(tool) else f" が無い：{why}"))
    if shutil.which("gitleaks"):
        ok.append("gitleaks（上げる前の秘密の検査）")
    else:
        bad.append("gitleaks が無い：上げる前に秘密を探せない（brew install gitleaks）")
    try:
        import yaml  # noqa: F401,PLC0415
    except ImportError:
        bad.append("PyYAML が無い（pip install pyyaml）")
    if shutil.which("gh") and sh("gh", "auth", "status").returncode != 0:
        bad.append("GitHub にログインしていない（gh auth login）")
    try:
        c = Ctx(root)
        ok.append("ticket-flow.yaml")
        bad += workflow_problems(c.root, c.cfg)
        bad += config_problems(c)
        import project_rules  # noqa: PLC0415  決まりの台帳の決まりのうち台で見る物（R-114・R-138・R-183・R-208）と外した決まり
        bad += project_rules.problems(c)
        ok += project_rules.off_lines(c)
        hooks = git(c.root, "rev-parse", "--path-format=absolute", "--git-common-dir") + "/hooks/reference-transaction"
        if not pathlib.Path(hooks).is_file() or pathlib.Path(hooks).read_text() != (SKILL / "hooks" / "mainline_guard.sh").read_text():
            bad.append("本線を守る・送り手に知らせるフックが入っていないか古い（setup.py install-hooks）")
        settings = c.root / ".claude" / "settings.json"
        st_text = settings.read_text() if settings.is_file() else ""
        if not ("ticket-flow/hooks" in st_text and "tests_lock.py" in st_text and "decider_log.py" in st_text):
            bad.append("試験を変えさせないフックが入っていない（setup.py install-hooks）")
        if "pm_guard.py" not in (USER_SETTINGS().read_text() if USER_SETTINGS().is_file() else ""):
            bad.append(f"PM の進め方を止めるフック（pm_guard.py）が {USER_SETTINGS()} に入っていない（setup.py install-hooks）")
        lists = (c.cfg.get("catch_up") or {}).get("lists") or []
        if lists and "merge_lists.py" not in git(c.root, "config", "--get", "merge.ticketflow-lists.driver", check=False):
            bad.append("並びの行の merge driver（catch_up.lists）が入っていない（setup.py install-hooks）")
        import ci_slots  # noqa: PLC0415  設定の容量と実の同時数のずれ（自分の出した回が GitHub の側で台を待てば、容量は実より多い）
        for t in c.ci_targets:
            q = ci_slots.waiting_runs(c, t)
            ok.append(f"置き場 {t['name']}：容量 {t['capacity']} 組" + (f"・★GitHub の側で台待ちの回が {q} ある（容量が実の同時数より多い。"
                      "送り手は台待ちがあれば空き 0 と数える。ci.targets の capacity を下げる）" if q else "・台待ちなし"))
    except FlowError as e:
        bad.append(str(e))
        c = None
    if c and not a.no_runner:
        slug = repo_slug(c.root)
        if not slug:
            bad.append("GitHub のリポジトリが分からない（git remote get-url origin）")
        else:
            import ci_place  # noqa: PLC0415
            if ci_place.public_ok(c.cfg):   # 公開の置き場はプロジェクトの決め（設定 ci.place・R-084）
                ok.append(ci_place.place_line(c.cfg))
            else:
                for s in [slug, *[t["repo"] for t in c.ci_targets if t.get("repo")]]:
                    v = sh("gh", "repo", "view", s, "--json", "visibility", "-q", ".visibility").stdout.strip()
                    if v == "PUBLIC":
                        bad.append(f"{s} が公開になっている。設定 ci.place.visibility は private（公開だと他人の変更が自分の PC で流れる）")
            r = sh("gh", "api", f"repos/{slug}/actions/runners")
            runners = json.loads(r.stdout or "{}").get("runners", []) if r.returncode == 0 else None
            online = [x["name"] for x in runners or [] if x.get("status") == "online"]
            if runners is None:
                ok.append(f"runner の一覧はこのアカウントでは見られない（管理の権限が要る）。登録した PC で "
                          f"~/actions-runner/{slug.replace('/', '-')}/svc.sh status を見る")
            elif online:
                ok.append(f"runner が動いている：{', '.join(online)}")
            else:
                bad.append(f"{slug} に動いている self-hosted runner が無い（setup.py install-runner）")
    if c and c.cfg.get("github_account"):   # アカウントを使い分ける：git の上げ下ろしも gh の資格（GH_TOKEN）で動くか
        helpers = sh("git", "config", "--get-all", "credential.https://github.com.helper").stdout
        if "gh auth git-credential" in helpers:
            ok.append(f"git の github.com の資格は gh（github_account {c.cfg['github_account']} の鍵で上げ下ろしする）")
        else:
            bad.append("git の github.com の資格が gh でない（gh auth setup-git）。github_account のアカウントで上げ下ろしできない")
    if c and (c.cfg.get("vm") or {}).get("account"):   # CI の台：組ごとの Linux の VM（scripts/vm.py）
        vmc = c.cfg["vm"]
        if not shutil.which("tart"):
            bad.append("Tart が無い（references/setup.md §6・公式のリリースから入れる）")
        else:
            names = {x.get("Name") for x in json.loads(sh("tart", "list", "--format", "json").stdout or "[]")}
            img = vmc.get("image", "tf-golden")
            (ok if img in names else bad).append(f"VM の元の像 {img}：" + ("ある" if img in names else "無い（vm.py build-image）"))
            label = f"com.ticketflow.vmpool.{c.root.name.lower().replace(' ', '-')}"
            up = sh("launchctl", "print", f"gui/{os.getuid()}/{label}").returncode == 0
            (ok if up else bad).append(f"VM の待ち受け {label}：" + ("動いている" if up else "動いていない（vm.py install-pool）"))
    for x in ok:
        print(f"OK  {x}")
    for x in bad:
        print(f"NG  {x}")
    print("全部そろっている" if not bad else f"足りない物 {len(bad)} 件（上の NG を直す）")
    if c and not bad and not a.no_runner:   # R-007：全部 OK の記録（start・next はこれが今の設定とスキルに合うときだけ葉を取る）
        project_rules.write_setup_ok(c)
    return 1 if bad else 0


def cmd_install_hooks(a) -> int:
    c = Ctx(pathlib.Path(a.root).resolve())
    # git：並びの行の衝突を機械で解く（設定 catch_up.lists・merge_lists.py）
    lists = (c.cfg.get("catch_up") or {}).get("lists") or []
    if lists:
        attr = pathlib.Path(git(c.root, "rev-parse", "--path-format=absolute", "--git-common-dir")) / "info" / "attributes"
        attr.parent.mkdir(parents=True, exist_ok=True)
        keep = [l for l in (attr.read_text().splitlines() if attr.is_file() else []) if "merge=ticketflow-lists" not in l]
        attr.write_text("\n".join(keep + [f"{g} merge=ticketflow-lists" for g in lists]) + "\n")
        git(c.root, "config", "merge.ticketflow-lists.name", "ticket-flow: 並びの行を 3 つからまとめる")
        git(c.root, "config", "merge.ticketflow-lists.driver", f"python3 {pathlib.Path(__file__).resolve().parent / 'merge_lists.py'} %O %A %B")
    # git：本線を守る
    hooks_dir = pathlib.Path(git(c.root, "config", "--get", "core.hooksPath", check=False) or
                             git(c.root, "rev-parse", "--path-format=absolute", "--git-common-dir") + "/hooks")
    hooks_dir.mkdir(parents=True, exist_ok=True)
    dst = hooks_dir / "reference-transaction"
    if dst.is_file() and "ticket-flow" not in dst.read_text():
        dst.rename(dst.with_suffix(".bak-before-ticket-flow"))
        print(f"前のフックを {dst.with_suffix('.bak-before-ticket-flow').name} に移した")
    shutil.copy(SKILL / "hooks" / "mainline_guard.sh", dst)
    dst.chmod(0o755)
    git(c.root, "config", "ticketflow.mainline", c.mainline)
    git(c.root, "config", "ticketflow.skill", str(SKILL))   # フックが切る段の枝の持ち主を確かめる台本の置き場（cut_guard.py）
    # Claude Code：試験を変えさせない・答えの記録
    sp = c.root / ".claude" / "settings.json"
    sp.parent.mkdir(parents=True, exist_ok=True)
    d = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else {}
    hooks = d.setdefault("hooks", {})

    def put(event: str, matcher: str, script: str) -> None:
        arr = [h for h in hooks.get(event, []) if not any(script in x.get("command", "") or "ai-team-delivery" in x.get("command", "")
                                                          for x in h.get("hooks", []))]
        arr.append({"matcher": matcher, "hooks": [{"type": "command", "command": f"python3 {HOOK_DIR}/{script}"}]})
        hooks[event] = arr

    put("PreToolUse", "Edit|Write|MultiEdit|NotebookEdit", "tests_lock.py")
    put("PostToolUse", "AskUserQuestion", "decider_log.py")
    sp.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # Claude Code（利用者の設定）：PM の進め方を止める（pm_guard.py・ticket-flow のプロジェクトの中だけで働く・版に入った設定を触らない）
    up = USER_SETTINGS()
    up.parent.mkdir(parents=True, exist_ok=True)
    d = json.loads(up.read_text(encoding="utf-8")) if up.is_file() else {}
    hooks = d.setdefault("hooks", {})
    put("PreToolUse", "Agent|Task|SendMessage|Edit|Write|MultiEdit|Bash", "pm_guard.py")
    put("SubagentStop", "", "pm_guard.py")
    put("Stop", "", "pm_guard.py")   # PM の返事：答え待ちを文だけで流さない（R-233）
    up.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"フックを入れた：{dst}・{sp}・{up}")
    return 0


def runner_asset() -> tuple[str, str]:
    osn = {"Darwin": "osx", "Linux": "linux"}.get(platform.system())
    arch = {"arm64": "arm64", "aarch64": "arm64", "x86_64": "x64", "AMD64": "x64"}.get(platform.machine())
    if not osn or not arch:
        raise FlowError(f"この台（{platform.system()} {platform.machine()}）の runner は自動で入れられない")
    return osn, arch


def cmd_install_runner(a) -> int:
    c = Ctx(pathlib.Path(a.root).resolve())
    slug = repo_slug(c.root)
    if not slug:
        raise FlowError("GitHub のリポジトリが分からない")
    osn, arch = runner_asset()
    d = pathlib.Path(a.dir or (pathlib.Path.home() / "actions-runner" / slug.replace("/", "-"))).expanduser()
    name = a.name or f"{platform.node().split('.')[0]}-{slug.split('/')[-1]}"
    rel = json.loads(sh("gh", "api", "repos/actions/runner/releases/latest").stdout or "{}")
    asset = next((x for x in rel.get("assets", []) if x["name"].startswith(f"actions-runner-{osn}-{arch}-") and x["name"].endswith(".tar.gz")), None)
    steps = [f"置き場 {d}", f"落とす {asset['browser_download_url'] if asset else '(版が分からない)'}",
             f"登録 {slug}（名前 {name}・ラベル self-hosted,{osn},{arch}）", "サービスにする（svc.sh install・start）"]
    if a.dry_run:
        print("\n".join(steps))
        return 0
    if not asset:
        raise FlowError("runner の版が取れない（gh api repos/actions/runner/releases/latest）")
    d.mkdir(parents=True, exist_ok=True)
    tgz = d / asset["name"]
    if not (d / "config.sh").is_file():
        subprocess.run(["curl", "-fsSL", "-o", str(tgz), asset["browser_download_url"]], check=True)
        subprocess.run(["tar", "xzf", str(tgz), "-C", str(d)], check=True)
        tgz.unlink(missing_ok=True)
    tok = json.loads(sh("gh", "api", "-X", "POST", f"repos/{slug}/actions/runners/registration-token").stdout or "{}").get("token")
    if not tok:
        perm = json.loads(sh("gh", "api", f"repos/{slug}", "--jq", ".permissions").stdout or "{}")
        who = sh("gh", "api", "user", "--jq", ".login").stdout.strip()
        if not perm.get("admin"):
            raise FlowError(f"アカウント {who} に {slug} の管理（admin）の権限が無い。runner の登録には管理の権限が要る："
                            f"GitHub の {slug} → Settings → Collaborators and teams で {who} を Admin にするか、管理の権限があるアカウントで gh auth login してから流す")
        raise FlowError("登録の鍵が取れない（gh api repos/<repo>/actions/runners/registration-token）")
    if not (d / ".runner").is_file():
        subprocess.run(["./config.sh", "--unattended", "--url", f"https://github.com/{slug}", "--token", tok, "--name", name,
                        "--labels", f"self-hosted,{osn},{arch}", "--replace"], cwd=d, check=True)
    subprocess.run(["./svc.sh", "install"], cwd=d, check=False)
    subprocess.run(["./svc.sh", "start"], cwd=d, check=True)
    print(f"runner を入れて動かした：{name}（{d}）。setup.py check で確かめる")
    return 0


IMPACT = """
import json, pathlib, sys
sys.path.insert(0, sys.argv[1])
from common import Ctx, FlowError
import gate
c = Ctx(pathlib.Path(sys.argv[2]))
st = c.load()
reds = {}
for tid, x in sorted((st.get("tickets") or {}).items()):
    if x.get("stage") not in ("write", "review", "build", "verify", "merge") or not x.get("worktree") or not pathlib.Path(x["worktree"]).is_dir():
        continue
    try:
        gate.run(c, tid, gate.leaf_ref(c, tid, pathlib.Path(x["worktree"]), x.get("cut")), stage=x.get("cut"), at_cut=False,
                 record=(st.get("cut_reviews") or {}).get(tid) if x.get("cut") else None)
    except FlowError as e:
        reds[tid] = sorted({ln.strip() for ln in str(e).splitlines() if ln.strip()})
print(json.dumps(reds, ensure_ascii=False))
"""


def cmd_impact(a) -> int:
    """スキルを入れる前に（新しいスキルの置き場の setup.py で流す）：今作っている葉（write〜merge）に、今入っているスキル（--against・既定
    ~/.claude/skills/ticket-flow）とこのスキルの関門の一覧を当てて比べ、新しく赤になる葉と訳だけを出す（段の締めの途中で前からの葉を黙って
    赤にしない・2026-12-05 代表・R-244）。新しい赤が 0 なら 0 で終わる"""
    root = pathlib.Path(a.root).resolve()
    def reds(skill: pathlib.Path) -> dict:
        r = subprocess.run([sys.executable, "-c", IMPACT, str(skill / "scripts"), str(root)], capture_output=True, text=True, cwd=root)
        if r.returncode != 0:
            raise FlowError(f"{skill} の関門を当てられない：{(r.stderr or r.stdout).strip()[-300:]}")
        return json.loads(r.stdout.strip().splitlines()[-1] or "{}")
    old = reds(pathlib.Path(a.against).expanduser()) if pathlib.Path(a.against).expanduser().is_dir() else {}
    new = reds(SKILL)
    grown = {t: [ln for ln in ls if ln not in set(old.get(t) or [])] for t, ls in new.items()}
    grown = {t: ls for t, ls in grown.items() if ls}
    for tid, ls in grown.items():
        print(f"赤 {tid}：" + " ／ ".join(ls[:3])[:400])
    print(f"このスキルを入れると新しく赤になる葉 {len(grown)} 本（今入っているスキルで赤の葉 {len(old)} 本・このスキルで {len(new)} 本）。"
          + ("入れるなら、直し手を葉ごとに同時に起こす見込みを PM が決めて報告に書く" if grown else "入れてよい"))
    return 1 if grown else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("check", "install-hooks", "install-runner", "impact"):
        p = sub.add_parser(n)
        p.add_argument("--root", default=".")
        if n == "check":
            p.add_argument("--no-runner", action="store_true", help="GitHub の runner と公開の確かめを飛ばす（試験用）")
        if n == "impact":
            p.add_argument("--against", default=str(pathlib.Path.home() / ".claude" / "skills" / "ticket-flow"), help="今入っているスキルの置き場")
        if n == "install-runner":
            p.add_argument("--name"); p.add_argument("--dir"); p.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    try:
        return {"check": cmd_check, "install-hooks": cmd_install_hooks, "install-runner": cmd_install_runner, "impact": cmd_impact}[a.cmd](a)
    except FlowError as e:
        print(f"止めた — {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
