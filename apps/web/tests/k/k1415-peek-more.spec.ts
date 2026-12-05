// K-1415「右の窓（①）の頭の「…」（ほかの操作）を、詳細の頁の「…」と同じ並びでつなぐ（answer=202d095f085f）」の画面の試験（実 Chrome・実装より先に積む）。
//   「…」の中身は詳細の頁と同じ部品（features/F4/detail-more の DetailMore と、段 8 の差し込み口 F7.MoreMenuSlot の「消す」）。
//   窓の中の詳細（TicketDetailSide）が、窓の頭の「…」の置き場（peek-host が渡す）に差し込む。② 中央の窓には「…」を出さない（下絵どおり）。
//   口は網の手前で差し替える（tests/k/list-mock.ts）。テストはチケットを作る人が書き、実装する人は変えない（D-128.125）
import { expect, test, type Locator, type Page, type Route } from "@playwright/test";
import { idOf, item, items, mockList, ok, open } from "./list-mock";
import { PLAIN, undoBtn } from "./delete-mock";
import { mockMine, SALES } from "./f7-list-mock";
import { expandBtn, expectClosed, expectPeek, moreBtn, peek, rectOf } from "./peek-kit";
import { MATCH_WIDTHS, matchMock } from "./stage2-match";
import type { FidelityPair } from "../../../../scripts/ci/fidelity_compare.mjs";
import { expectArrived } from "../_lib/arrive";

const ALL = "/tickets?view=all";
// K-1454（v1.0.4）：窓の中に題名の h2 のほか本文の区画・確認項目・やり取りの h2 が入った。題名は h2#ticket-side-title.k-ntitle（K-1454.md 当て所の表）
const peekTitle = (page: Page) => peek(page).locator("h2#ticket-side-title");
const rowLink = (page: Page, i: number) =>
  page
    .locator('table.k-list-table[aria-label="チケットの一覧"] tbody tr[data-ticket]')
    .nth(i - 1)
    .getByRole("link", { name: `チケット ${i}`, includeHidden: true });

/** その要素の真ん中でいちばん上の要素が、sel の中か（窓の裏に隠れていないか） */
async function onTop(page: Page, l: Locator, sel: string): Promise<boolean> {
  const r = await rectOf(l);
  return page.evaluate(([x, y, s]) => !!document.elementFromPoint(Number(x), Number(y))?.closest(String(s)), [
    r.x + r.w / 2,
    r.y + r.h / 2,
    sel,
  ] as const);
}

async function openPeek(page: Page): Promise<void> {
  await mockList(page, { list: () => ok(items(3), { next_cursor: null }) });
  await open(page, ALL);
  await rowLink(page, 1).click();
  await expectPeek(page, "side");
  await expect(peekTitle(page)).toHaveText("チケット 1");
}

test("K1415-UI-001 ① の「…」を押す：詳細の頁と同じ並び（複製する・ひな形にする・リンクをコピー・版と差分を見る・実行の記録を見る・消す）の箱が、窓の頭の「…」の下に窓より上で開く。「…」は窓の頭に 1 つだけ（中身の側に 2 つ目を出さない）", async ({
  page,
}) => {
  await openPeek(page);
  await expect(peek(page).getByRole("button", { name: "ほかの操作", exact: true })).toHaveCount(1);
  await expect(moreBtn(page)).not.toHaveAttribute("aria-disabled", "true");
  await moreBtn(page).click();
  const menu = page.getByRole("menu");
  await expect(menu).toBeVisible();
  await expect(menu.getByRole("menuitem")).toHaveText([
    // 「ほかのグループへ移す」「種別を変える」は v1.0.4 の K-1458 で詳細の属性の欄へ移したので外した（決める人の答え answer=05455cb71c77・D-128.205）
    /複製する/,
    /ひな形にする/,
    /リンクをコピー/,
    /版と差分を見る/,
    /実行の記録を見る/,
    /消す/,
  ]);
  const r = await rectOf(menu.getByRole("menuitem", { name: /複製する/ }));
  expect(
    await page.evaluate(
      ([x, y]) => !!document.elementFromPoint(x!, y!)?.closest('[role="menu"]'),
      [r.x + r.w / 2, r.y + r.h / 2],
    ),
  ).toBe(true);
  const b = await rectOf(moreBtn(page));
  expect(r.y).toBeGreaterThanOrEqual(b.bottom - 1);
});

test("K1415-UI-002 「版と差分を見る」を押す：/tickets/<id>/versions に移る（窓は無い）", async ({ page }) => {
  await openPeek(page);
  await moreBtn(page).click();
  await page.getByRole("menuitem", { name: /版と差分を見る/ }).click();
  await expectArrived(page, new RegExp(`/tickets/${idOf(1)}/versions$`));
  await expect(page.locator('[role="dialog"].k-peek')).toHaveCount(0);
});

test("K1415-UI-003 「複製する」を押す：複製する の小窓が窓より上に開く。やめて閉じると焦点は窓の頭の「…」へ戻り、窓は開いたまま", async ({
  page,
}) => {
  await openPeek(page);
  await moreBtn(page).click();
  await page.getByRole("menuitem", { name: /複製する/ }).click();
  const dup = page.getByRole("dialog", { name: "複製する", exact: true });
  await expect(dup).toBeVisible();
  expect(await onTop(page, dup, '[role="dialog"]:not(.k-peek)'), "複製の小窓は窓より上").toBe(true);
  await page.keyboard.press("Escape");
  await expect(dup).toHaveCount(0);
  await expectPeek(page, "side");
  await expect.poll(() => moreBtn(page).evaluate((e) => e === document.activeElement)).toBe(true);
});

test("K1415-UI-004 「消す」を押す：消す前の下見の口（GET /tickets/<id>/delete-preview）を 1 回読み、「このチケットを消しますか」の小窓が窓より上に開く。「やめる」で閉じると窓は開いたまま", async ({
  page,
}) => {
  let previews = 0;
  await openPeek(page);
  await page.route(new RegExp(`/api/v1/tickets/${idOf(1)}/delete-preview$`), (route: Route) => {
    previews += 1;
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ data: PLAIN, meta: {} }),
    });
  });
  await moreBtn(page).click();
  await page.getByRole("menuitem", { name: "消す", exact: true }).click();
  const dlg = page.getByRole("dialog", { name: "このチケットを消しますか", exact: true });
  await expect(dlg).toBeVisible();
  await expect.poll(() => previews).toBe(1);
  await dlg.getByRole("button", { name: "やめる", exact: true }).click();
  await expect(dlg).toHaveCount(0);
  await expectPeek(page, "side");
});

test("K1415-UI-005 ② 中央の窓には「…」を出さない（下絵 v104-peek-center どおり）。① に戻した後の直の開き（?open=EG-101）でも ① の「…」は押せる", async ({
  page,
}) => {
  await openPeek(page);
  await expandBtn(page).click();
  await expectPeek(page, "center");
  await expect(peek(page).getByRole("button", { name: "ほかの操作" })).toHaveCount(0);
  await open(page, `${ALL}&open=EG-101`);
  await expectPeek(page, "side");
  await expect(peekTitle(page)).toHaveText("チケット 1");
  await expect(moreBtn(page)).not.toHaveAttribute("aria-disabled", "true");
});

test("K1415-UI-006 中身がまだ使えない間は「…」は押せない形（aria-disabled）：一覧に無い番号（?open=EG-999）・詳細の口の答えを止めた間・詳細の口が 500。読めたら押せる", async ({
  page,
}) => {
  await mockList(page, {
    list: (q) => (q.get("q") === "EG-999" ? ok([], { next_cursor: null }) : ok(items(3), { next_cursor: null })),
  });
  await open(page, `${ALL}&open=EG-999`);
  await expectPeek(page, "side");
  await expect(peek(page).getByRole("heading", { level: 2, name: /見つかりませんでした/ })).toBeVisible();
  await expect(moreBtn(page)).toHaveAttribute("aria-disabled", "true");
  // 詳細の口の答えを止めた間
  let release!: () => void;
  const held = new Promise<void>((r) => (release = r));
  let fail = false;
  await page.route(new RegExp(`/api/v1/tickets/${idOf(1)}$`), async (route: Route) => {
    if (fail)
      return route.fulfill({
        status: 500,
        contentType: "application/json",
        body: JSON.stringify({ error: "server_error", code: "INTERNAL" }),
      });
    await held;
    return route.fallback();
  });
  await open(page, ALL);
  await rowLink(page, 1).click();
  await expectPeek(page, "side");
  await expect(moreBtn(page)).toHaveAttribute("aria-disabled", "true");
  release();
  await expect(peekTitle(page)).toHaveText("チケット 1");
  await expect(moreBtn(page)).not.toHaveAttribute("aria-disabled", "true");
  // 詳細の口が 500
  fail = true;
  await open(page, ALL);
  await rowLink(page, 1).click();
  await expect(peek(page).locator('[data-code="E-PAGE-007"]')).toBeVisible();
  await expect(moreBtn(page)).toHaveAttribute("aria-disabled", "true");
});

test("K1415-UI-007 ① を開いたまま背の 2 行目を押して中身を替えた後の「…」は、新しいチケットに効く：「版と差分を見る」で /tickets/<2 行目の id>/versions", async ({
  page,
}) => {
  await openPeek(page);
  await rowLink(page, 2).click();
  await expect(peekTitle(page)).toHaveText("チケット 2");
  await moreBtn(page).click();
  await page.getByRole("menuitem", { name: /版と差分を見る/ }).click();
  await expectArrived(page, new RegExp(`/tickets/${idOf(2)}/versions$`));
});

test("K1415-UI-008 窓から「消す」を確定する：窓は閉じ、URL は元の一覧（view=all のまま・open なし）、背の一覧を読み直して消した行は無い・「EG-101 を消しました」の知らせ。戻るで消したチケットの窓は開き直らない", async ({
  page,
}) => {
  let gone = false;
  const m = await mockList(page, {
    list: () => ok(gone ? items(2, 2) : items(3), { next_cursor: null }),
  });
  await open(page, ALL);
  await page.route(new RegExp(`/api/v1/tickets/${idOf(1)}/delete-preview$`), (route: Route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ data: PLAIN, meta: {} }) }),
  );
  await page.route(new RegExp(`/api/v1/tickets/${idOf(1)}(\\?.*)?$`), (route: Route) => {
    if (route.request().method() !== "DELETE") return route.fallback();
    gone = true;
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        data: {
          id: idOf(1),
          deleted_count: 1,
          withdrawn_approvals: 0,
          stopped_runs: 0,
          restorable_until: "2026-12-31T00:00:00Z",
        },
      }),
    });
  });
  await rowLink(page, 1).click();
  await expectPeek(page, "side");
  await expect(peekTitle(page)).toHaveText("チケット 1");
  const lists = m.listCalls.length;
  await moreBtn(page).click();
  await page.getByRole("menuitem", { name: "消す", exact: true }).click();
  const dlg = page.getByRole("dialog", { name: "このチケットを消しますか", exact: true });
  await expect(dlg).toBeVisible();
  await dlg.getByRole("button", { name: "消す", exact: true }).click();
  await expectClosed(page);
  await expectArrived(
    page,
    (u) => u.pathname === "/tickets" && u.searchParams.get("view") === "all" && !u.searchParams.has("open"),
  );
  await expect(page.getByText("EG-101 を消しました")).toBeVisible();
  await expect.poll(() => m.listCalls.length).toBeGreaterThan(lists);
  await expect(page.locator("table.k-list-table tbody tr[data-ticket]").filter({ hasText: "チケット 1" })).toHaveCount(
    0,
  );
  await page.goBack();
  await expectClosed(page);
});

/** 窓から消す口（消す前の下見・DELETE）と元に戻す口（POST restore）を i の行に差し替える。消した・戻したを on で知らせる */
async function routeDelete(
  page: Page,
  i: number,
  on: { deleted: () => void; restored?: () => void },
): Promise<{ restores: () => number }> {
  let restores = 0;
  await page.route(new RegExp(`/api/v1/tickets/${idOf(i)}/delete-preview$`), (route: Route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ data: PLAIN, meta: {} }) }),
  );
  await page.route(new RegExp(`/api/v1/tickets/${idOf(i)}/restore$`), (route: Route) => {
    if (route.request().method() !== "POST") return route.fallback();
    restores += 1;
    on.restored?.();
    return route.fulfill({
      status: 201,
      contentType: "application/json",
      body: JSON.stringify({ data: { id: idOf(i), restored_count: 1 } }),
    });
  });
  await page.route(new RegExp(`/api/v1/tickets/${idOf(i)}(\\?.*)?$`), (route: Route) => {
    if (route.request().method() !== "DELETE") return route.fallback();
    on.deleted();
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        data: {
          id: idOf(i),
          deleted_count: 1,
          withdrawn_approvals: 0,
          stopped_runs: 0,
          restorable_until: "2026-12-31T00:00:00Z",
        },
      }),
    });
  });
  return { restores: () => restores };
}

/** 窓の頭の「…」→「消す」→ 確かめの小窓の「消す」 */
async function deleteFromPeek(page: Page): Promise<void> {
  await moreBtn(page).click();
  await page.getByRole("menuitem", { name: "消す", exact: true }).click();
  const dlg = page.getByRole("dialog", { name: "このチケットを消しますか", exact: true });
  await expect(dlg).toBeVisible();
  await dlg.getByRole("button", { name: "消す", exact: true }).click();
}

// カレンダー・ガントの行（K-1412 の試験と同じ形・時計は 2026-11-02 10:00 日本時間）
const NOW = "2026-11-02T10:00:00+09:00";
const VIEW_ROWS = (gone: boolean) =>
  [
    item(5, { number: "EG-105", title: "チケット 5", due_on: "2026-11-05", start_on: "2026-11-03" }),
    item(9, { number: "EG-109", title: "チケット 9", due_on: "2026-11-20", start_on: "2026-11-16" }),
  ].filter((r) => !(gone && r.number === "EG-105"));
const VIEWS = [
  {
    view: "calendar",
    ready: (p: Page) => p.getByRole("table", { name: "2026年 11月", exact: true, includeHidden: true }),
    target: (p: Page) =>
      p
        .getByRole("table", { name: "2026年 11月", exact: true, includeHidden: true })
        .getByRole("link", { name: /EG-105/, includeHidden: true }),
  },
  {
    view: "gantt",
    ready: (p: Page) => p.locator(".wx-bar").filter({ hasText: "EG-109" }),
    target: (p: Page) => p.locator(".wx-bar").filter({ hasText: "EG-105" }),
  },
] as const;

test.describe("カレンダー・ガントの窓から消す", () => {
  test.use({ timezoneId: "Asia/Tokyo" });
  for (const v of VIEWS)
    test(`K1415-UI-011 ${v.view} の ① の窓から「消す」を確定する：窓は閉じ、URL は元の見え方（view=${v.view}・scope のまま・open なし）、今の見え方を読み直して消した EG-105 は無い・「EG-105 を消しました」（決める人の答え answer=7089daddfb52 F4-1・D-128.187）`, async ({
      page,
    }) => {
      let gone = false;
      const m = await mockMine(page, {
        reply: (q) => ok(q.get("due") === "none" ? [] : VIEW_ROWS(gone), { next_cursor: null }),
      });
      await page.clock.setFixedTime(new Date(NOW));
      await routeDelete(page, 5, { deleted: () => (gone = true) });
      await open(page, `/tickets?view=${v.view}&scope=${SALES}`);
      await expect(v.ready(page)).toBeVisible();
      await v.target(page).click();
      await expectPeek(page, "side");
      await expect(peekTitle(page)).toHaveText("チケット 5");
      const lists = m.listCalls.length;
      await deleteFromPeek(page);
      await expectClosed(page);
      await expectArrived(
        page,
        (u) =>
          u.pathname === "/tickets" &&
          u.searchParams.get("view") === v.view &&
          u.searchParams.get("scope") === SALES &&
          !u.searchParams.has("open"),
      );
      await expect(page.getByText("EG-105 を消しました")).toBeVisible();
      await expect.poll(() => m.listCalls.length).toBeGreaterThan(lists);
      await expect(v.ready(page)).toBeVisible();
      await expect(v.target(page)).toHaveCount(0);
    });
});

test("K1415-UI-012 窓から消した後の知らせの「元に戻す」：戻す口を 1 回呼び、詳細の頁へは移らず元の一覧（view=all・open なし）に居たまま一覧を読み直し、EG-101 がまた出る・「EG-101 を元に戻しました」（決める人の答え answer=7089daddfb52 F4-2）", async ({
  page,
}) => {
  let gone = false;
  const m = await mockList(page, {
    list: () => ok(gone ? items(2, 2) : items(3), { next_cursor: null }),
  });
  const d = await routeDelete(page, 1, { deleted: () => (gone = true), restored: () => (gone = false) });
  await open(page, ALL);
  await rowLink(page, 1).click();
  await expectPeek(page, "side");
  await expect(peekTitle(page)).toHaveText("チケット 1");
  await deleteFromPeek(page);
  await expectClosed(page);
  await expect(page.getByText("EG-101 を消しました")).toBeVisible();
  const row1 = page.locator("table.k-list-table tbody tr[data-ticket]").filter({ hasText: "チケット 1" });
  await expect(row1).toHaveCount(0);
  const lists = m.listCalls.length;
  await undoBtn(page).click();
  await expect.poll(() => d.restores()).toBe(1);
  await expect(page.getByText("EG-101 を元に戻しました")).toBeVisible();
  await expectArrived(
    page,
    (u) => u.pathname === "/tickets" && u.searchParams.get("view") === "all" && !u.searchParams.has("open"),
  );
  await expect.poll(() => m.listCalls.length).toBeGreaterThan(lists);
  await expect(row1).toHaveCount(1);
  await expectClosed(page);
});

for (const w of [375, 768, 1440] as const)
  test(`K1415-UI-010 幅 ${w}：?open=EG-101 を直に開き、頭の「…」の箱を開いた形で横溢れ 0（document の scrollWidth − clientWidth）・「…」と箱の項目は画面の中`, async ({
    page,
  }) => {
    await mockList(page, {
      list: (q) =>
        q.get("q") === "EG-101" ? ok(items(1), { next_cursor: null }) : ok(items(3), { next_cursor: null }),
    });
    await open(page, `${ALL}&open=EG-101`, w);
    await expect(peekTitle(page)).toHaveText("チケット 1");
    const overflow = () =>
      page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(await overflow(), `幅 ${w}：窓を開いた形`).toBe(0);
    await moreBtn(page).click();
    const menu = page.getByRole("menu");
    await expect(menu).toBeVisible();
    expect(await overflow(), `幅 ${w}：箱を開いた形`).toBe(0);
    const bad: string[] = [];
    for (const l of [moreBtn(page), ...(await menu.getByRole("menuitem").all())]) {
      const r = await rectOf(l);
      if (r.x < 0 || r.right > w) bad.push(`幅 ${w}：${await l.innerText()} ${JSON.stringify(r)}`);
    }
    expect(bad, bad.join("\n")).toEqual([]);
  });

const PAIRS: FidelityPair[] = [
  [
    "more",
    '.k-peek-head [aria-label="ほかの操作"]',
    ["x", "y", "width", "height", "color", "opacity", "background-color", "border-top-width"],
  ],
  ["head", ".k-peek-head", ["width", "height", "x", "y"]],
].map(([role, sel, props]) => ({
  name: String(role),
  role: String(role),
  canvas: String(sel),
  app: String(sel),
  props: props as string[],
}));

for (const w of MATCH_WIDTHS)
  test(`K1415-UI-009 v104-peek-all とモックが同じ（頭の「…」の置き場・大きさ・色・押せる形・幅 ${w}）`, async ({
    browser,
  }) => {
    const { bad } = await matchMock(
      browser,
      "v104-peek-all",
      w,
      async (page) => {
        await mockList(page, {
          list: (q) =>
            q.get("q") === "EG-101" ? ok(items(1), { next_cursor: null }) : ok(items(3), { next_cursor: null }),
        });
        expect((await page.goto(`${ALL}&open=EG-101`))?.status()).toBe(200);
        await expect(peekTitle(page)).toHaveText("チケット 1");
      },
      { base: "/dev/mock/v104-detail", pairs: PAIRS },
    );
    expect(bad, bad.join("\n")).toEqual([]);
  });

// 一覧から開いた ① の窓の全体（窓・被せ・頭・「中央で開く」・× ・「…」の置き場と大きさ・題名・中のカード）を下絵 v104-peek-all と突き合わせる。
//   K-1411 の K1411-UI-019 から移した（2026-12-04 PM の決め：下絵の持ち主の葉が持つ・K-1411 の行の上限 30）。中身は移す前と同じ。
//   行 ID は取り込みで UI-011 から UI-013 に付け直した（UI-011・012 は K-1414 K-1415 の精査 R2 の直しが先に使った）。
//   「…」は置き場と大きさだけ（押せる見た目は UI-009）。中のカードは窓の中で縁と地を描かない：K-1454 の後の本番は article.k-nticket で、
//   下絵 v104-detail の窓の中身も 2026-12-05 範囲の回 4 回目の直しで同じ article.k-nticket に替えた。両側の .k-peek .k-nticket の地と縁の線だけを比べる
const PEEK_PAIRS: FidelityPair[] = [
  ["peek", ".k-peek", ["width", "height", "x", "y", "background-color", "border-top-left-radius"]],
  ["backdrop", ".k-peek-backdrop", ["width", "height", "background-color"]],
  ["head", ".k-peek-head", ["width", "height", "x", "y", "border-bottom-color"]],
  ["act", ".k-peek-head .k-peek-act", ["x", "y", "height", "font-size", "color", "texts"]],
  ["close", '.k-peek-head .k-peek-icon[aria-label="閉じる"]', ["x", "y", "width", "height", "color"]],
  ["more", '.k-peek-head [aria-label="ほかの操作"]', ["x", "y", "width", "height"]],
  ["title", ".k-peek .k-list-detail-title", ["x", "font-size", "font-weight", "line-height"]],
].map(([role, sel, props]) => ({
  name: String(role),
  role: String(role),
  canvas: String(sel),
  app: String(sel),
  props: props as string[],
}));
PEEK_PAIRS.push({
  name: "card",
  role: "card",
  canvas: ".k-peek .k-nticket",
  app: ".k-peek .k-nticket",
  props: ["background-color", "border-top-width"],
});

for (const w of MATCH_WIDTHS)
  test(`K1415-UI-013 v104-peek-all とモックが同じ（窓・被せ・頭・題名・幅 ${w}）`, async ({ browser }) => {
    const { bad } = await matchMock(
      browser,
      "v104-peek-all",
      w,
      async (page) => {
        await mockList(page, {
          list: (q) =>
            q.get("q") === "EG-101" ? ok([item(1)], { next_cursor: null }) : ok(items(3), { next_cursor: null }),
        });
        expect((await page.goto("/tickets?view=all&sort=-due_on&open=EG-101"))?.status()).toBe(200);
        await expect(peekTitle(page)).toHaveText("チケット 1");
      },
      { base: "/dev/mock/v104-detail", pairs: PEEK_PAIRS },
    );
    expect(bad, bad.join("\n")).toEqual([]);
  });
