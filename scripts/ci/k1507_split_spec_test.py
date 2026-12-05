#!/usr/bin/env python3
"""K-1507：段 v1.0.4 の試験 k395-progress.spec.ts（996 行）・k478-filter.spec.ts（901 行）を 800 行以下に分け（R-161）、
押せないことを手当て（hydration）の後に読む形にする（DW1 の 2 か所・K-1505 から移した・answer=52b776e169cf）。
分けるのは行を動かすだけで、試験の期待・行 ID・試験の名前は替えない。
  CI-001 6 本（2 本・分けた先の 2 本・共通の取り出しの 2 本）が在り、どれも 800 行以下
  CI-002 試験の塊（列の頭の test( か for ( から、列の頭の }); か } まで）が決まったファイルにちょうど在り、
         塊の字（空白を除く）の指紋が前の版（段の枝 i/v1.0.4 の 2 本に DW1 の直しを当てた物）と同じ。前の版に無い塊は無い
  CI-003 6 本に直の `.toBeDisabled(` が 0。DW1 の 2 か所（K395-UI-024・K478-UI-017）を持つ分けた先は道具 ../_lib/hydrated から
         expectDisabled を取り込み、持たない元の 2 本は取り込まない。4 本の spec はどれも test.use の日本時間と共通の取り出しを持つ
  CI-004 CI の組：分けた先の 2 本は web の組（G48 の e2e:k の tests/k・Playwright の testDir）が拾う名前（.spec.ts）で、
         共通の取り出しは拾わない名前。範囲の地図 ci_scope.json は、元の 2 本を起こす data_links の道で分けた先も起こし、
         元の 2 本を道に持つ data_links の試験を分けた先と共通の取り出しでも起こし、共通の取り出しは両方の spec を起こす
  CI-005 6 本に eslint（--max-warnings 0）と prettier --check が緑（道具は木の node_modules/.bin。無ければ FileNotFoundError で赤）
  CI-006 見分け：使い捨ての置き場で、801 行・字を 1 つ替えた塊・抜けた塊・直の toBeDisabled を赤にし、正しい形を緑にする
テストはチケットを切る人が書き、実装する人は変えない（D-128.125）"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
BIN = ROOT / "node_modules" / ".bin"
K = "apps/web/tests/k/"
LIMIT = 800

SPLIT = {
    "k395": {"main": K + "k395-progress.spec.ts", "more": K + "k395-progress-more.spec.ts", "kit": K + "k395-progress-kit.ts"},
    "k478": {"main": K + "k478-filter.spec.ts", "more": K + "k478-filter-more.spec.ts", "kit": K + "k478-filter-kit.ts"},
}
ALL = [f for s in SPLIT.values() for f in s.values()]
SPECS = [f for s in SPLIT.values() for k, f in s.items() if k != "kit"]

# 塊の指紋（空白を除いた字の sha256 の頭 16 字）。前の版＝段の枝 i/v1.0.4（45b3ebcb81）の 2 本に DW1 の直しを当てた物
# （k395:881 `await expectDisabled(stageBtn(page));`・k478:439 `await expectDisabled(it, t);`・前の葉の枝 t/K-1505 c651550d3a と同じ字）
# K395-UI-001 だけは、K-1440 の足し（ac5f344ff7・K-1440.md:236）を K-1484 の取り込み 59cbd3a2e4 が段の枝へ運んだ `blur: d.blur` を受けた字（段の枝 i/v1.0.4 2bbd4f401d の版）
BLOCKS: dict[str, dict[str, str]] = {
    SPLIT["k395"]["main"]: {
        "K395-UI-001": "f9f1d2f9013c92ab", "K395-UI-002": "061b7bce4f83724a", "K395-UI-003": "4841cabf5bbc19b0",
        "K395-UI-004": "0b2981271805e007", "K395-UI-005": "de3f6e1a7d102d08", "K395-UI-006": "5e06b083472183ff",
        "K395-UI-007": "5cfa9c633983955a", "K395-UI-008": "d8328101c27c2335", "K395-UI-009": "ccb8782c4ef1f63b",
        "K395-UI-010": "9908a5cee91a2e7e", "K395-UI-011": "deb4ead72974c162", "K395-UI-012": "64f94f53c9f8512e",
        "K395-UI-013": "84cfe73a7bc3713d",
    },
    SPLIT["k395"]["more"]: {
        "K395-UI-014": "70e1d6206077f516", "K395-UI-015": "fb5ecff30ec9c577", "K395-UI-016": "60d2ec4eb3dc8913",
        "K395-UI-017": "795fcfca2936ff92", "K395-UI-018": "497bd746fd5ec98b", "K395-UI-019": "f5c5ee163a3058fe",
        "K395-UI-020": "28360fb5e99ae737", "K395-UI-021": "92bfe25ba54355fe", "K395-UI-022": "8ec67153f52bba4b",
        "K395-UI-023": "72613b271360e16e", "K395-UI-024": "daffa30e58a5e9b6", "K395-UI-025": "3377b108d79fe9cf",
        "K395-UI-026": "d9a72340ffa9fce1", "K395-UI-027": "0723a086ae977eae",
    },
    SPLIT["k478"]["main"]: {
        "K478-UI-001": "a557f09b80376558", "K478-UI-002": "37d4ea5b08eaa3e3", "K478-UI-003": "87094fc265499329",
        "K478-UI-004": "eb97d846d42dfe76", "K478-UI-005": "19b7aa11ed6804b3", "K478-UI-006": "b7d757c332d5cbe7",
        "K478-UI-007": "2786282095b1d8c3", "K478-UI-008": "b068fe20915480c6", "K478-UI-009": "78eeb2ef2a67ca24",
        "K478-UI-010": "a24299da77ce10dc", "K478-UI-011": "2309506486722666", "K478-UI-012": "448a00d2c6ae9810",
        "K478-UI-013": "a92c9f48d3f2d7ce", "K478-UI-014": "3ac49cf1ce15e722", "K478-UI-015": "974b54c7dd4d7390",
    },
    SPLIT["k478"]["more"]: {
        "K478-UI-016": "7a7584a4e62eb2d7", "K478-UI-017": "e11ba356b8d1b7a0", "K478-UI-018": "45c5f05d8d86370e",
        "K478-UI-019": "f0325ada7d885015", "K478-UI-020": "57da0229ff2d1f5c", "K478-UI-021": "9fbf2f66cac415f8",
        "K478-UI-022": "0fc8330f8665442f", "K478-UI-023": "9052da3885a7f11b", "K478-UI-024": "5dc37e57c3848f2b",
        "K478-UI-025": "bb92315a9a4a5b3a", "K478-UI-026": "93af10da167e3fe7", "K478-UI-027": "41ef74ae9f7d5ffa",
        "K478-UI-028": "611903653380b47f", "K478-UI-029": "ee9095b6d6dfdae9", "K478-UI-030": "79dcb914b0711563",
    },
}
# DW1 の 2 か所（K-1505 から移した）を持つ分けた先・持たない元
DW1 = {SPLIT["k395"]["more"]: "await expectDisabled(stageBtn(page));", SPLIT["k478"]["more"]: "await expectDisabled(it, t);"}
NO_DW1 = [SPLIT["k395"]["main"], SPLIT["k478"]["main"]]
KIT_IMPORT = {s["main"]: s["kit"] for s in SPLIT.values()} | {s["more"]: s["kit"] for s in SPLIT.values()}
TZ = 'test.use({ timezoneId: "Asia/Tokyo" });'

START = re.compile(r"^(test|for) ?\(")
ROW = re.compile(r"K(?:395|478)-UI-\d{3}")
RAW = re.compile(r"\.toBeDisabled\(")
HELPER_IMPORT = re.compile(r'import\s*\{([^}]*)\}\s*from\s*"\.\./_lib/hydrated";')


def blocks(text: str) -> dict[str, list[str]]:
    """列の頭の test( か for ( から、列の頭の }); か } までを 1 つの塊にする。行 ID → 指紋の並び（同じ ID が 2 つなら 2 つ）"""
    out: dict[str, list[str]] = {}
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        if not START.match(lines[i]):
            i += 1
            continue
        j = i + 1
        while j < len(lines) and lines[j] not in ("});", "}"):
            j += 1
        body = "\n".join(lines[i : j + 1])
        m = ROW.search(body)
        key = m.group(0) if m else f"(行 ID の無い塊 {i + 1} 行)"
        out.setdefault(key, []).append(hashlib.sha256(re.sub(r"\s+", "", body).encode("utf-8")).hexdigest()[:16])
        i = j + 1
    return out


def blocks_red(text: str, want: dict[str, str]) -> list[str]:
    got = blocks(text)
    reds = [f"{k} が無い" for k in want if k not in got]
    reds += [f"{k} は前の版に無い塊（またはこのファイルの物でない）" for k in got if k not in want]
    reds += [f"{k} が {len(v)} つ" for k, v in got.items() if k in want and len(v) != 1]
    reds += [f"{k} の字が前の版と違う（{v[0]} ≠ {want[k]}）" for k, v in got.items() if k in want and len(v) == 1 and v[0] != want[k]]
    return reds


def too_long(text: str) -> int | None:
    n = len(text.splitlines())
    return n if n > LIMIT else None


def imported(text: str) -> set[str]:
    out: set[str] = set()
    for m in HELPER_IMPORT.finditer(text):
        out |= {re.sub(r"\s+", " ", x.strip()) for x in m.group(1).split(",") if x.strip()}
    return out


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def tool(name: str) -> pathlib.Path:
    p = BIN / name
    if not p.exists():
        raise FileNotFoundError(f"{p} が無い（pnpm install の後に流す・流さずに緑にしない）")
    return p


def links_red(links: list[dict], orig: str, more: str, kit: str) -> list[str]:
    """元を起こす data_links の道で分けた先も起き、元を道に持つ data_links の試験を分けた先・共通の取り出しでも起こす"""
    reds: list[str] = []
    for e in links:
        paths, tests = set(e.get("paths") or []), set(e.get("tests") or [])
        if orig in tests and not any(paths <= set(f.get("paths") or []) and more in (f.get("tests") or []) for f in links):
            reds.append(f"{sorted(paths)[:2]}… で {orig} は起きるが {more} が起きない")
        if orig in paths and not any({more, kit} <= set(f.get("paths") or []) and tests <= set(f.get("tests") or []) for f in links):
            reds.append(f"{orig} を変えると {sorted(tests)} が起きるが、{more}・{kit} を変えても起きない")
    return reds


class K1507SplitSpec(unittest.TestCase):
    def test_K1507_CI_001_files_exist_and_within_limit(self) -> None:
        """K1507-CI-001 6 本が在り、どれも 800 行以下（R-161）"""
        over = {f: n for f in ALL if (n := too_long(read(f)))}
        self.assertEqual(over, {}, "800 行を超える")

    def test_K1507_CI_002_blocks_moved_unchanged(self) -> None:
        """K1507-CI-002 試験の塊が決まったファイルにちょうど在り、字（空白を除く）が前の版と同じ（27＋30 の塊）"""
        self.assertEqual(sum(len(v) for v in BLOCKS.values()), 57)
        reds = {f: r for f, want in BLOCKS.items() if (r := blocks_red(read(f), want))}
        self.assertEqual(reds, {})

    def test_K1507_CI_003_dw1_and_shared_parts(self) -> None:
        """K1507-CI-003 直の toBeDisabled が 0・DW1 の 2 か所は分けた先で道具を取り込み・元は取り込まない・日本時間と共通の取り出し"""
        raw = [f for f in ALL if RAW.search(read(f))]
        self.assertEqual(raw, [], "直の .toBeDisabled( が残る")
        dw1 = {f: "読む式か取り込みが無い" for f, line in DW1.items() if line not in read(f) or "expectDisabled" not in imported(read(f))}
        self.assertEqual(dw1, {})
        extra = [f for f in NO_DW1 if "expectDisabled" in imported(read(f))]
        self.assertEqual(extra, [], "使わない expectDisabled を取り込む（K-1503 が残した k478:16 の 1 件）")
        tz = [f for f in SPECS if TZ not in read(f)]
        self.assertEqual(tz, [], "test.use の日本時間が無い")
        kit = [f for f, k in KIT_IMPORT.items() if f'from "./{pathlib.Path(k).stem}";' not in read(f)]
        self.assertEqual(kit, [], "共通の取り出しを取り込まない（写した）")

    def test_K1507_CI_004_ci_group_picks_new_files(self) -> None:
        """K1507-CI-004 分けた先は web の組（G48 の e2e:k）が拾い、範囲の地図（ci_scope.json の data_links）でも元と同じ時に起きる"""
        script = json.loads(read("apps/web/package.json"))["scripts"]["e2e:k"].split()
        self.assertIn("tests/k", script, "G48 の e2e:k が tests/k を流す")
        cfg = read("apps/web/playwright.config.ts")
        self.assertIn('testDir: "./tests"', cfg)
        self.assertNotRegex(cfg, r"testMatch|testIgnore", "既定の拾い方（*.spec.ts）を替えていない")
        for s in SPLIT.values():
            self.assertTrue(s["more"].startswith(K) and s["more"].endswith(".spec.ts"), s["more"])
            self.assertFalse(re.search(r"\.(spec|test)\.[cm]?[jt]sx?$", s["kit"]), f"{s['kit']} を試験として拾わない")
        links = json.loads(read("scripts/ci/ci_scope.json"))["data_links"]
        reds = [r for s in SPLIT.values() for r in links_red(links, s["main"], s["more"], s["kit"])]
        reds += [f"{s['kit']} を変えても両方の spec が起きない" for s in SPLIT.values()
                 if not any(s["kit"] in (e.get("paths") or []) and {s["main"], s["more"]} <= set(e.get("tests") or []) for e in links)]
        self.assertEqual(reds, [])

    def test_K1507_CI_005_eslint_and_prettier(self) -> None:
        """K1507-CI-005 6 本に eslint（--max-warnings 0）と prettier --check が緑"""
        e = subprocess.run([str(tool("eslint")), "--max-warnings", "0", *ALL], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(e.returncode, 0, e.stdout + e.stderr)
        p = subprocess.run([str(tool("prettier")), "--check", *ALL], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_K1507_CI_006_tells_apart(self) -> None:
        """K1507-CI-006 見分け：801 行・字を 1 つ替えた塊・抜けた塊・直の toBeDisabled は赤、正しい形は緑"""
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "x.spec.ts"
            p.write_text("x\n" * (LIMIT + 1), encoding="utf-8")
            self.assertEqual(too_long(p.read_text(encoding="utf-8")), LIMIT + 1)
            self.assertIsNone(too_long("x\n" * LIMIT))
        good = 'test("K395-UI-099 a", async () => {\n  await expectDisabled(b);\n});\n'
        want = {"K395-UI-099": blocks(good)["K395-UI-099"][0]}
        self.assertEqual(blocks_red(good, want), [])
        self.assertEqual(blocks_red(good.replace("  await", "    await"), want), [], "空白だけの違い（整形）は同じ")
        self.assertTrue(blocks_red(good.replace("(b)", "(c)"), want), "字を 1 つ替えた塊")
        self.assertTrue(blocks_red("", want), "抜けた塊")
        self.assertTrue(blocks_red(good + good, want), "同じ塊が 2 つ")
        self.assertTrue(RAW.search("  await expect(b).toBeDisabled();\n"))
        links = [{"paths": ["a.tsx"], "tests": ["o.spec.ts"]}, {"paths": ["o.spec.ts"], "tests": ["g.spec.ts"]}]
        self.assertEqual(len(links_red(links, "o.spec.ts", "m.spec.ts", "k.ts")), 2)
        links += [{"paths": ["a.tsx"], "tests": ["m.spec.ts"]}, {"paths": ["m.spec.ts", "k.ts"], "tests": ["g.spec.ts"]}]
        self.assertEqual(links_red(links, "o.spec.ts", "m.spec.ts", "k.ts"), [])


if __name__ == "__main__":
    unittest.main()
