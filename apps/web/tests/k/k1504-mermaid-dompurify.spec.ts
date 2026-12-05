// K-1504「mermaid が使う DOMPurify を、弱点 GHSA-hrxw-jjj6-2g2j の直った 3.5 系に上げる」の試験（実 Chrome・実装より先に積む）。
//   届く道：apps/web/components/ai/markdown.tsx の Mermaid は import("mermaid") → mermaid/dist/mermaid.core.mjs が素の名前 "dompurify" を import し、
//   束ねる道具は mermaid の置き場から dompurify を解く。だからこの試験も apps/web → mermaid → dompurify の順で同じ物を解き、その purify.min.js を実ブラウザで流す。
//   画面と口（API）は開かない（page.setContent だけ・網に出ない）。
//   テストはチケットを作る人が書き、実装する人は変えない（D-128.125）
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test, type Page } from "@playwright/test";

const HERE = dirname(fileURLToPath(import.meta.url));
const WEB = join(HERE, "../..");
const ROOT = join(WEB, "../..");

/** apps/web から mermaid を、mermaid の置き場から dompurify を解く（束ねる道具と同じ順）。
 *  dompurify の exports に ./package.json が無いので、exports に在る dist/purify.min.js で解き、package.json はファイルとして読む */
function purifyOfMermaid(): { version: string; dir: string } {
  const fromWeb = createRequire(join(WEB, "package.json"));
  const mermaidPkg = fromWeb.resolve("mermaid/package.json");
  const fromMermaid = createRequire(mermaidPkg);
  const minJs = fromMermaid.resolve("dompurify/dist/purify.min.js"); // exports に在る道
  const dir = dirname(dirname(minJs)); // <pkg>/dist/purify.min.js → <pkg>
  const version = (JSON.parse(readFileSync(join(dir, "package.json"), "utf8")) as { version: string }).version;
  return { version, dir };
}

/** "3.5.1" → [3, 5, 1]。形が違えば投げる（黙って通さない） */
function parts(v: string): [number, number, number] {
  const m = /^(\d+)\.(\d+)\.(\d+)/.exec(v);
  if (!m) throw new Error(`版の形が違う: ${v}`);
  return [Number(m[1]), Number(m[2]), Number(m[3])];
}
const atLeast350 = (v: string): boolean => {
  const [a, b] = parts(v);
  return a > 3 || (a === 3 && b >= 5);
};

/** 空の頁に、mermaid が使う DOMPurify を読み込む */
async function loadPurify(page: Page): Promise<void> {
  const { dir } = purifyOfMermaid();
  await page.setContent("<!doctype html><html><body></body></html>");
  await page.addScriptTag({ content: readFileSync(join(dir, "dist/purify.min.js"), "utf8") });
  await expect
    .poll(() => page.evaluate(() => typeof (window as unknown as { DOMPurify?: unknown }).DOMPurify))
    .toBe("object");
}

test("K1504-WEB-001 mermaid が解く dompurify は 3.5.0 以上で、lockfile の dompurify はどれも 3.5.0 以上", () => {
  const { version } = purifyOfMermaid();
  expect(atLeast350(version), `mermaid が解く dompurify の版 ${version}`).toBe(true);
  const lock = readFileSync(join(ROOT, "pnpm-lock.yaml"), "utf8");
  const found = [...lock.matchAll(/^ {2}dompurify@(\d+\.\d+\.\d+):/gm)].map((m) => m[1]!);
  expect(found.length, "lockfile に dompurify の行が在る（空で緑にしない）").toBeGreaterThan(0);
  expect(
    found.filter((v) => !atLeast350(v)),
    "3.5.0 より古い dompurify が lockfile に残らない",
  ).toEqual([]);
});

test("K1504-WEB-002 SAFE_FOR_TEMPLATES で入れ子の form を通した字を、もう一度 innerHTML に入れても {{ }} の式に戻らない（GHSA-hrxw-jjj6-2g2j）", async ({
  page,
}) => {
  await loadPurify(page);
  const out = await page.evaluate(() => {
    const P = (window as unknown as { DOMPurify: { sanitize: (s: string, c: object) => string } }).DOMPurify;
    const dirty = "<form><div>{</form><form>{constructor.constructor('alert(1)')()}</form>}";
    const clean = P.sanitize(dirty, { SAFE_FOR_TEMPLATES: true });
    const box = document.createElement("div");
    box.innerHTML = clean; // 受け取る側がもう一度読む（弱点の再現の手順 3）
    return { clean, reparsed: box.textContent ?? "" };
  });
  expect(out.clean, "消毒した字そのものに {{ }} は無い").not.toMatch(/\{\{|\}\}/);
  expect(out.reparsed, "もう一度読んでも {{ }} の式に戻らない").not.toMatch(/\{\{|\}\}/);
});

test("K1504-WEB-003 mermaid の strict と同じ既定の消毒で、ラベルに入れた img の onerror と script は消え、字は残る", async ({
  page,
}) => {
  await loadPurify(page);
  const out = await page.evaluate(() => {
    const P = (window as unknown as { DOMPurify: { sanitize: (s: string) => string } }).DOMPurify;
    const clean = P.sanitize('台帳<img src=x onerror="alert(1)"><script>alert(2)</script>を読む');
    const box = document.createElement("div");
    box.innerHTML = clean;
    return {
      clean,
      onerror: box.querySelectorAll("[onerror]").length,
      script: box.querySelectorAll("script").length,
      img: box.querySelectorAll("img").length,
      text: box.textContent ?? "",
    };
  });
  expect(out.onerror, "onerror の付いた要素は 0").toBe(0);
  expect(out.script, "script は 0").toBe(0);
  expect(out.clean).not.toContain("alert(");
  expect(out.img, "img そのものは残る（消毒は属性だけを外す）").toBe(1);
  expect(out.text, "ラベルの字は残る").toBe("台帳を読む");
});
