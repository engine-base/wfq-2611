#!/usr/bin/env python3
"""CI の組を、組ごとに使い捨ての Linux の VM（Tart）で流す台の用意（GitHub の台と同じ形・無料）。

  vm.py plan                 設定から、作る像と待ち受けの中身を出す（何も変えない）
  vm.py build-image          元の像を作る：Ubuntu の像を複製 → docker・runner の利用者・runner 本体（版の値を照らす）・
                             道具の置き場（/opt/hostedtoolcache に Python と Node）・温める命令（部品の置き場・venv）→ 正しく電源を切る
  vm.py install-pool         待ち受けを launchd に入れて動かす（scripts/vm_pool.sh・台数・印・登録に使うアカウント）
  vm.py status               像・待ち受け・VM の数

設定は ticket-flow.yaml の vm:（assets/ticket-flow.example.yaml）。決め打ちの値を持たない。
なぜこの形か（references/design.md §6）：1 台の Mac を全部の組で使い回すと、置き場の取り合い・パスのずれ・残るプロセスで
GitHub の台では起きない赤が出る。組ごとにまっさらな機械を出して捨てれば同じになる。
速さのために：VM はディスクの確定を待たない（sync=none・使い捨てなので）・道具は像に入れておく・
コアと記憶の合計は Mac 全体（ほかのリポジトリの待ち受けも足す）で、Mac のコア・記憶まで（install-pool が止める・status が出す）。
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import plistlib
import shlex
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import Ctx, FlowError  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
VM_DEFAULTS = {
    "label": "linux-vm", "image": "tf-golden", "base": "ghcr.io/cirruslabs/ubuntu:latest",
    "slots": 3, "cpu": 3, "memory": 4096, "account": "",
    "runner": "", "tools": {"python": [], "node": []}, "warm": [],
}


def vm_cfg(c: Ctx) -> dict:
    v = {**VM_DEFAULTS, **(c.cfg.get("vm") or {})}
    v["tools"] = {**VM_DEFAULTS["tools"], **(v.get("tools") or {})}
    if not v["account"]:
        raise FlowError("設定 vm.account（runner の登録に使う gh のアカウント・リポジトリの管理の権限が要る）が無い")
    return v


def _sysctl(name: str) -> int:
    out = subprocess.run(["sysctl", "-n", name], capture_output=True, text=True).stdout.strip()
    return int(out) if out.isdigit() else 0


def _image_size(image: str) -> tuple[int, int]:
    """元の像の 1 台のコアと記憶（MB）。tart get で読めなければ 0"""
    r = subprocess.run(["tart", "get", image, "--format", "json"], capture_output=True, text=True)
    try:
        j = json.loads(r.stdout) if r.returncode == 0 else {}
    except ValueError:
        j = {}
    return int(j.get("CPU") or 0), int(j.get("Memory") or 0)


def pools(c: Ctx, v: dict) -> list[dict]:
    """この Mac に vm.py が入れた待ち受け（launchd の com.ticketflow.vmpool.*・ほかのリポジトリの分も）。
    このリポジトリの分は今の設定（vm:）で数える"""
    own = plist_path(c)
    out = []
    for p in sorted((pathlib.Path.home() / "Library" / "LaunchAgents").glob("com.ticketflow.vmpool.*.plist")):
        if p == own:
            continue
        try:
            body = plistlib.loads(p.read_bytes())
        except (OSError, plistlib.InvalidFileException, ValueError):
            continue
        args = body.get("ProgramArguments") or []
        env = body.get("EnvironmentVariables") or {}
        slots = int(args[5]) if len(args) > 5 and str(args[5]).isdigit() else 0
        image = args[4] if len(args) > 4 else ""
        cpu, mem = int(env.get("TF_VM_CPU") or 0), int(env.get("TF_VM_MEMORY") or 0)
        if not cpu or not mem:
            icpu, imem = _image_size(image)
            cpu, mem = cpu or icpu, mem or imem
        out.append({"label": p.stem, "slots": slots, "cpu": cpu, "memory": mem, "own": False})
    out.append({"label": own.stem, "slots": int(v["slots"]), "cpu": int(v["cpu"]), "memory": int(v["memory"]), "own": True})
    return out


def mac_budget(c: Ctx, v: dict) -> tuple[list[dict], int, int, int, int, list[str]]:
    """Mac 全体：待ち受け全部の 台数×コア・台数×記憶 の合計と、Mac のコア・記憶（MB）。超えた物を probs に"""
    ps = pools(c, v)
    cores, mem = _sysctl("hw.ncpu"), _sysctl("hw.memsize") // (1024 * 1024)
    used_c = sum(p["slots"] * p["cpu"] for p in ps)
    used_m = sum(p["slots"] * p["memory"] for p in ps)
    probs = []
    if cores and used_c > cores:
        probs.append(f"待ち受け全部の 台数×コア の合計 {used_c} が、この Mac のコア数 {cores} を超える")
    if mem and used_m > mem:
        probs.append(f"待ち受け全部の 台数×記憶 の合計 {used_m} MB が、この Mac の記憶の量 {mem} MB を超える")
    return ps, used_c, used_m, cores, mem, probs


def budget_lines(ps: list[dict]) -> str:
    return "\n".join(f"  {p['label']}{'（このリポジトリ）' if p['own'] else ''}：{p['slots']} 台 × {p['cpu']} コア・{p['memory']} MB" for p in ps)


def sh(*a: str, check: bool = True, **kw) -> subprocess.CompletedProcess:
    r = subprocess.run(list(a), capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    if check and r.returncode != 0:
        raise FlowError(f"{' '.join(a[:3])}… が失敗：{(r.stderr or r.stdout).strip()[-400:]}")
    return r


def vexec(vm: str, script: str, user: str = "root", stdin: bytes | None = None) -> str:
    cmd = ["tart", "exec"] + (["-i"] if stdin is not None else []) + [vm, "sudo", "-u", user, "bash", "-c", script]
    r = subprocess.run(cmd, input=stdin, capture_output=True)
    out = (r.stdout + r.stderr).decode("utf-8", "replace")
    if r.returncode != 0:
        raise FlowError(f"VM の中で失敗：{script[:80]}…\n{out[-600:]}")
    return out


def latest_runner(c: Ctx) -> tuple[str, str]:
    """runner の版と linux-arm64 の版の値（公式のリリースの本文から）"""
    r = json.loads(sh("gh", "api", "repos/actions/runner/releases/latest").stdout)
    ver = r["tag_name"].lstrip("v")
    import re
    m = re.search(r"<!-- BEGIN SHA linux-arm64 -->([0-9a-f]{64})<!-- END SHA linux-arm64 -->", r.get("body", ""))   # 公式の本文の印（ほかの版の値を拾わない）
    if not m:
        raise FlowError(f"runner {ver} の linux-arm64 の版の値がリリースの本文に無い")
    return ver, m.group(1)


def tool_url(repo: str, ver: str, plat: str) -> str:
    import base64
    m = json.loads(base64.b64decode(json.loads(sh("gh", "api", f"repos/{repo}/contents/versions-manifest.json").stdout)["content"]))
    for v in m:
        if v["version"] == ver or (v["version"].startswith(ver + ".") and v.get("stable")):
            for f in v["files"]:
                if f["platform"] == "linux" and f["arch"] == "arm64" and (plat == "" or f.get("platform_version") == plat):
                    return v["version"], f["download_url"]
    raise FlowError(f"{repo} に {ver} の linux arm64 が無い")


def cmd_plan(c: Ctx, a) -> None:
    v = vm_cfg(c)
    ps, used_c, used_m, cores, mem, probs = mac_budget(c, v)
    if probs:
        raise FlowError("・".join(probs) + "（取り合って組が遅くなる）：\n" + budget_lines(ps))
    print(json.dumps({k: v[k] for k in ("label", "image", "base", "slots", "cpu", "memory", "account", "tools", "warm")}, ensure_ascii=False, indent=2))


def wait_vm(vm: str, docker: bool = True) -> None:
    for _ in range(120):
        probe = "docker info >/dev/null 2>&1" if docker else "true"
        if subprocess.run(["tart", "exec", vm, "sudo", "bash", "-c", probe], capture_output=True).returncode == 0:
            return
        time.sleep(1)
    raise FlowError(f"VM {vm} が 120 秒で立ち上がらない")


def cmd_build_image(c: Ctx, a) -> None:
    v = vm_cfg(c)
    img, tmp = v["image"], v["image"] + "-build"
    names = sh("tart", "list", "--format", "json").stdout
    if any(x.get("Name") == tmp for x in json.loads(names or "[]")):
        sh("tart", "delete", tmp)
    print(f"元の像を複製：{v['base']} → {tmp}")
    sh("tart", "clone", v["base"], tmp, check=True)
    sh("tart", "set", tmp, "--cpu", str(v["cpu"]), "--memory", str(v["memory"]))
    proc = subprocess.Popen(["tart", "run", "--no-graphics", tmp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait_vm(tmp, docker=False)
        print("docker・runner の利用者を入れる")
        print("IPv6 を切る（VM の NAT には IPv6 の道が無く、Node は IPv6 を先に試して 30 秒止まる：Playwright のブラウザの取得が時間切れになった・K-175）")
        vexec(tmp, "printf 'net.ipv6.conf.all.disable_ipv6=1\\nnet.ipv6.conf.default.disable_ipv6=1\\n' > /etc/sysctl.d/99-no-ipv6.conf && sysctl -q --system")
        vexec(tmp, """set -e
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq && apt-get install -y -qq ca-certificates curl gnupg python3-venv jq unzip zip lsof >/dev/null
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc && chmod a+r /etc/apt/keyrings/docker.asc
. /etc/os-release
echo "deb [arch=arm64 signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $VERSION_CODENAME stable" > /etc/apt/sources.list.d/docker.list
apt-get update -qq && apt-get install -y -qq docker-ce docker-ce-cli containerd.io docker-buildx-plugin >/dev/null
id runner >/dev/null 2>&1 || useradd -m -s /bin/bash runner
usermod -aG docker runner && echo 'runner ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/runner
mkdir -p /opt/hostedtoolcache && chown runner:runner /opt/hostedtoolcache
# 自動の更新を入れない（組の途中で VM の受け口を入れ直して runner を落とす・vm_pool.sh にも同じ守り）
systemctl disable --now apt-daily.timer apt-daily-upgrade.timer >/dev/null 2>&1 || true
systemctl mask apt-daily.service apt-daily-upgrade.service unattended-upgrades.service packagekit.service >/dev/null 2>&1 || true""")
        ver, want = (v["runner"], None) if v["runner"] else latest_runner(c)
        if want is None:
            raise FlowError("vm.runner に版を書くなら、版の値も照らせるよう空にして最新を使う（照らさずに入れない）")
        print(f"runner {ver} を入れる（版の値 {want[:12]}… を照らす）")
        url = f"https://github.com/actions/runner/releases/download/v{ver}/actions-runner-linux-arm64-{ver}.tar.gz"
        vexec(tmp, f"""set -e
mkdir -p ~/actions-runner ~/work && cd ~/actions-runner
curl -fsSL -o r.tgz {shlex.quote(url)}
echo "{want}  r.tgz" | sha256sum -c - >/dev/null
tar xzf r.tgz && rm r.tgz
printf 'AGENT_TOOLSDIRECTORY=/opt/hostedtoolcache\\nRUNNER_TOOL_CACHE=/opt/hostedtoolcache\\n' >> .env""", user="runner")
        vexec(tmp, "cd /home/runner/actions-runner && ./bin/installdependencies.sh >/dev/null 2>&1 || true")
        for py in v["tools"]["python"]:
            full, u = tool_url("actions/python-versions", str(py), "24.04")
            print(f"Python {full} を道具の置き場に")
            vexec(tmp, f"set -e; cd /tmp && curl -fsSL -o py.tgz {shlex.quote(u)} && mkdir -p py && tar xzf py.tgz -C py && cd py && "
                       "AGENT_TOOLSDIRECTORY=/opt/hostedtoolcache RUNNER_TOOL_CACHE=/opt/hostedtoolcache bash ./setup.sh >/dev/null && cd /tmp && rm -rf py py.tgz", user="runner")
        for nd in v["tools"]["node"]:
            full, u = tool_url("actions/node-versions", str(nd), "")
            print(f"Node {full} を道具の置き場に")
            vexec(tmp, f"set -e; d=/opt/hostedtoolcache/node/{full}/arm64; mkdir -p $d && curl -fsSL {shlex.quote(u)} | tar xz -C $d && touch /opt/hostedtoolcache/node/{full}/arm64.complete", user="runner")
        if v["warm"]:
            print("温める命令（本線の中身で）")
            tar = subprocess.run(["git", "-C", str(c.root), "archive", "--format=tar", c.mainline], capture_output=True, check=True).stdout
            vexec(tmp, "rm -rf /tmp/warm && mkdir -p /tmp/warm && tar xf - -C /tmp/warm", user="runner", stdin=tar)
            pre = "export PATH=$(ls -d /opt/hostedtoolcache/node/*/arm64/bin 2>/dev/null | tail -1):$(ls -d /opt/hostedtoolcache/Python/*/arm64/bin 2>/dev/null | tail -1):$HOME/.local/bin:$PATH"
            for w in v["warm"]:
                print(f"  {w}")
                vexec(tmp, f"set -e; {pre}; cd /tmp/warm && {w}", user="runner")
            vexec(tmp, "rm -rf /tmp/warm", user="runner")
        print("正しく電源を切る（docker の記録を壊さない）")
        vexec(tmp, "systemctl stop docker docker.socket containerd; sync")
        subprocess.run(["tart", "exec", tmp, "sudo", "shutdown", "-h", "now"], capture_output=True)
        proc.wait(timeout=120)
    except BaseException:
        proc.terminate()
        raise
    if any(x.get("Name") == img for x in json.loads(sh("tart", "list", "--format", "json").stdout or "[]")):
        sh("tart", "delete", img)
    sh("tart", "rename", tmp, img)
    print(f"元の像ができた：{img}（待ち受けは次の VM から新しい像を使う）")


def plist_path(c: Ctx) -> pathlib.Path:
    slug = c.root.name.lower().replace(" ", "-")
    return pathlib.Path.home() / "Library" / "LaunchAgents" / f"com.ticketflow.vmpool.{slug}.plist"


def cmd_install_pool(c: Ctx, a) -> None:
    v = vm_cfg(c)
    ps, used_c, used_m, cores, mem, probs = mac_budget(c, v)
    if probs:   # 1 つの待ち受けごとでなく Mac 全体で数える（別の見本の待ち受けが起きたままで spec が 2 倍遅くなった・2026-11-17）
        raise FlowError("・".join(probs) + "（取り合って組が遅くなる）。止める待ち受けを決めるか vm.slots／vm.cpu を下げる：\n" + budget_lines(ps))
    import re  # noqa: PLC0415
    url = sh("git", "-C", str(c.root), "remote", "get-url", c.cfg.get("remote", "origin")).stdout.strip()
    m = re.search(r"github\.com[:/](.+?)(?:\.git)?$", url)   # 今の gh のアカウントに権限が無いリポジトリでも、origin から名前を取る
    repo = m.group(1) if m else sh("gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner", cwd=c.root).stdout.strip()
    p = plist_path(c)
    label = p.stem
    log = pathlib.Path.home() / "Library" / "Logs" / f"{label}.log"
    body = {"Label": label,
            "ProgramArguments": ["/bin/bash", str(HERE / "vm_pool.sh"), repo, v["label"], v["image"], str(v["slots"]), v["account"]],
            "EnvironmentVariables": {"PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
                                     "TF_VM_CPU": str(v["cpu"]), "TF_VM_MEMORY": str(v["memory"])},   # ほかのリポジトリの vm.py が Mac 全体を数えるため
            "RunAtLoad": True, "KeepAlive": True, "StandardOutPath": str(log), "StandardErrorPath": str(log)}
    if a.dry_run:
        print(plistlib.dumps(body).decode())
        return
    uid = os.getuid()
    subprocess.run(["launchctl", "bootout", f"gui/{uid}/{label}"], capture_output=True)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(plistlib.dumps(body))
    sh("launchctl", "bootstrap", f"gui/{uid}", str(p))
    print(f"待ち受けを動かした：{label}（{v['slots']} 台・各 {v['cpu']} コア・印 {v['label']}）。記録 {log}")


def cmd_status(c: Ctx, a) -> None:
    v = vm_cfg(c)
    vms = json.loads(sh("tart", "list", "--format", "json").stdout or "[]")
    have = any(x.get("Name") == v["image"] for x in vms)
    running = [x["Name"] for x in vms if x.get("Name", "").startswith("tf-job-") and x.get("State") == "running"]
    p = plist_path(c)
    loaded = subprocess.run(["launchctl", "print", f"gui/{os.getuid()}/{p.stem}"], capture_output=True).returncode == 0
    print(f"元の像 {v['image']}：{'ある' if have else '無い（vm.py build-image）'}")
    print(f"待ち受け {p.stem}：{'動いている' if loaded else '動いていない（vm.py install-pool）'}・VM {len(running)} 台")
    ps, used_c, used_m, cores, mem, probs = mac_budget(c, v)
    print(f"Mac 全体（この Mac の待ち受け {len(ps)} 個）：コア {used_c}／{cores}・記憶 {used_m}／{mem} MB")
    print(budget_lines(ps))
    for x in probs:
        print(f"★ {x}（取り合って組が遅くなる。止める待ち受けを決めるか、台数・コアを下げる）")


def main() -> int:
    ap = argparse.ArgumentParser(prog="vm.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("plan")
    sub.add_parser("build-image")
    ip = sub.add_parser("install-pool"); ip.add_argument("--dry-run", action="store_true")
    sub.add_parser("status")
    a = ap.parse_args()
    try:
        c = Ctx()
        {"plan": cmd_plan, "build-image": cmd_build_image, "install-pool": cmd_install_pool, "status": cmd_status}[a.cmd](c, a)
    except FlowError as e:
        print(f"止めた — {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
