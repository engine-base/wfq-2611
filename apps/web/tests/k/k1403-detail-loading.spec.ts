// K-1403「チケットの詳細の頁を読み込んでいる間：外枠は出したまま、中身の所を詳細と同じ並びの棒（DetailSkeleton）にする」の画面の試験（実 Chrome）。
//   正の絵：/dev/mock/v104-loading/v104-page-loading（棒の並びは K-1482 で Notion の作法の並びに替えた・/dev/mock/v104-notion/v104-notion-loading）。口は detail-body-mock.ts が網の手前で差し替え、詳細の口だけここで止める。
//   行 ID は 11_tickets/K-1403.md の表と 1 対 1。テストはチケットを切る人が書き、実装する人は変えない（D-128.125）。実装の前に流して赤を確かめない（D-128.143）
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test, type Page } from "@playwright/test";
import { TID, mockDetail } from "./detail-body-mock";
import { item, ok } from "./list-mock";
import { expandBtn, expectPeek, moveLink } from "./peek-kit";

const WEB = join(dirname(fileURLToPath(import.meta.url)), "../..");

const TITLE = "セイコー商事の 11 月分の請求書を送る";
const skel = (page: Page) => page.locator('.k-detail[aria-busy="true"]');

/** 詳細の口（/api/v1/tickets/<id>）の答えを止める */
async function holdDetail(page: Page): Promise<() => void> {
  let go!: () => void;
  const gate = new Promise<void>((r) => (go = r));
  await page.route(new RegExp(`/api/v1/tickets/${TID}$`), async (route) => {
    await gate;
    await route.fallback();
  });
  return go;
}
async function goto(page: Page, width = 1440): Promise<void> {
  await page.setViewportSize({ width, height: width === 375 ? 812 : 900 });
  expect((await page.goto(`/tickets/${TID}`))?.status()).toBe(200);
}

test("K1403-UI-001 詳細の口を待つ間：外枠（左のメニュー）は出たまま、中身は時計を進めずに詳細と同じ並びの棒（頭の行・題名・本文 2 つ・右のパネル）・読み上げ「読み込んでいます…」1 回・積み石なし。答えが来たら題名が出て棒は消える", async ({
  page,
}) => {
  await mockDetail(page);
  const release = await holdDetail(page);
  await goto(page);
  await expect(page.locator(".k-shell")).toBeVisible();
  await expect(skel(page)).toBeVisible();
  await expect(skel(page).locator(".k-skel-ticket .k-skel-title")).toHaveCount(1);
  await expect(skel(page).locator(".k-skel-ticket .k-skel-block")).toHaveCount(2);
  await expect(skel(page).locator(".k-skel-panel")).toBeVisible();
  await expect(skel(page).getByRole("status")).toHaveText("読み込んでいます…");
  await expect(page.locator(".k-brand-loading")).toHaveCount(0);
  release();
  await expect(page.getByRole("heading", { level: 1, name: TITLE })).toBeVisible();
  await expect(skel(page)).toHaveCount(0);
});

for (const w of [375, 768, 1440] as const) {
  test(`K1403-UI-002 幅 ${w}：棒は画面の中に収まり横溢れ 0（scrollWidth - clientWidth・375 は右のパネルの棒が詳細と同じく本文の下）`, async ({
    page,
  }) => {
    await mockDetail(page);
    await holdDetail(page);
    await goto(page, w);
    await expect(skel(page)).toBeVisible();
    const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(over).toBe(0);
  });
}

test("K1403-UI-003 詳細が見つからない（404）：棒は残らず、今の「見つからない」の箱（見出し h1）と［一覧へ］", async ({
  page,
}) => {
  await mockDetail(page, { status: 404 });
  await goto(page);
  await expect(page.locator('[data-state="error"]')).toBeVisible();
  await expect(skel(page)).toHaveCount(0);
});

test("K1403-UI-004 組み立てた HTML（JS が動く前）にも同じ棒（.k-detail[aria-busy]）が在る（まっさらにしない）。class の並びに依らない（K-1482 で根が k-detail k-nsplit になった）", async ({
  page,
}) => {
  await mockDetail(page);
  const res = await page.request.get(`/tickets/${TID}`);
  const html = await res.text();
  // class の中に語 k-detail（k-detail-card などは数えない）を持ち、aria-busy="true" を持つ要素
  const word = String.raw`class="(?:[^"]*\s)?k-detail(?:\s[^"]*)?"`;
  expect(html).toMatch(new RegExp(`<[a-z]+[^>]*${word}[^>]*aria-busy="true"|<[a-z]+[^>]*aria-busy="true"[^>]*${word}`));
});

// D-128.185（どの幅でも 3 段の窓・K-1411）の後は、一覧の題名を押すと ① 右の窓が開き、詳細の頁へは ② 中央の窓の「このチケットに移動する」で画面の中で移る
//   （2026-12-05 範囲の回 4 回目の直し：前の「幅 768 は題名で詳細の頁へ移る」の道を ① → ② → ③ に替えた。見る物は同じ）
test("K1403-UI-005 画面の中で移る（幅 768 で一覧の題名 → ① 右の窓 → ②「中央で開く」→「このチケットに移動する」・D-128.185）：詳細の口を待つ間、外枠（左のメニュー）は出たまま、前の画面の表は消え、詳細の形の棒（横並びの .k-detail・Notion の作法のチケット 1 枚 .k-nticket の幅の上限・K-1482 で替えた）。答えが来たら題名", async ({
  page,
}) => {
  await mockDetail(page);
  await page.route(/\/api\/v1\/tickets(\?|$)/, (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(ok([item(1, { id: TID, number: "EG-571", title: TITLE })], { next_cursor: null }).body),
    }),
  );
  const release = await holdDetail(page);
  await page.setViewportSize({ width: 768, height: 900 });
  expect((await page.goto("/tickets?view=all"))?.status()).toBe(200);
  const link = page.getByRole("table", { name: "チケットの一覧" }).getByRole("link", { name: TITLE });
  await link.click();
  await expectPeek(page, "side");
  await expandBtn(page).click();
  await expectPeek(page, "center");
  await moveLink(page).click();
  await page.waitForURL(new RegExp(`/tickets/${TID}$`));
  await expect(page.locator(".k-shell")).toBeVisible();
  await expect(skel(page)).toBeVisible();
  await expect(page.getByRole("table", { name: "チケットの一覧" })).toHaveCount(0);
  expect(await skel(page).evaluate((e) => getComputedStyle(e).display)).toBe("flex");
  // 並べ方の CSS（notion.css）が読まれていれば、チケット 1 枚に幅の上限が付く（読まれていなければ none）
  const maxW = await skel(page)
    .locator("article.k-nticket")
    .evaluate((e) => getComputedStyle(e).maxWidth);
  expect(maxW).not.toBe("none");
  release();
  await expect(page.getByRole("heading", { level: 1, name: TITLE })).toBeVisible();
  await expect(skel(page)).toHaveCount(0);
});

test("K1403-UI-006 形：頁の道を移る間の app/(work)/tickets/[id]/loading.tsx が在り DetailSkeleton を返す。DetailSkeleton は詳細の並べ方の CSS（./ticket-detail.css）を自分で読む（ほかの頁から移っても横並びとカードの地が付く）", () => {
  const loading = readFileSync(join(WEB, "app/(work)/tickets/[id]/loading.tsx"), "utf8");
  expect(loading).toMatch(/export default function \w+\(\)[\s\S]*<DetailSkeleton \/>/);
  const skeleton = readFileSync(join(WEB, "features/F4/create-ticket/detail-skeleton.tsx"), "utf8");
  expect(skeleton).toMatch(/^import "\.\/ticket-detail\.css";$/m);
});
