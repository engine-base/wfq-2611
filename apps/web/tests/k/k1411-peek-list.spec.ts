// K-1411「一覧・自分に関わるもの・グループの一覧でチケットを押すと ① 右の窓 → ② 中央の窓 → ③ 詳細の頁（R6・R11）」の画面の試験（実 Chrome・実装より先に積む）。
//   正のモック：/dev/mock/v104-detail の v104-peek-mine・v104-peek-center・v104-list（部品は K-1410 が運ぶ features/F4/ticket-peek）。v104-peek-all の突き合わせは持ち主の K-1415（K1415-UI-013）。
//   ③ の頁の正は /dev/mock/v104-notion の v104-notion-page（K-1454 が突き合わせる）。v104-page（白いカードの ③）は古い形で、ここでは見た目を比べない（2026-12-03 PM の決め）。
//   K-252 の横の詳細（幅 1024 以上で表の右に幅 400・列 5・メニュー 56・1023 以下は /tickets/<id> へ移る・D-128.165・D-128.14）を置き換える：
//   どの幅でも行を押すと移らずに ① が一覧の上に重なり、URL は今の問い合わせに open=<番号>（push）。「中央で開く」で ② は peek=center（replace）。
//   ① は modal でない（answer=202d095f085f）：背の行を押すと中身が替わる（置き換え）・窓の外では閉じない。② は modal。
//   × と Esc（② は窓の外も）で閉じると open と peek だけが外れ、位置・絞り・選んだ列はそのまま。中身は詳細の横の形（ticket-detail.tsx の layout="side"）。
//   口は網の手前で差し替える（tests/k/list-mock.ts）。テストはチケットを作る人が書き、実装する人は変えない（D-128.125）
import { expect, test, type Page } from "@playwright/test";
import { idOf, item, items, mockList, ok, SALES } from "./list-mock";
import {
  closeBtn,
  expandBtn,
  expectClosed,
  expectPeek,
  moveLink,
  overflowX,
  peek,
  queryOf,
  rectOf,
  scrollInside,
} from "./peek-kit";
import { MATCH_WIDTHS, matchMock } from "./stage2-match";
import { expectArrived } from "../_lib/arrive";
import type { FidelityPair } from "../../../../scripts/ci/fidelity_compare.mjs";

const ALL = "/tickets?view=all&sort=-due_on";
/** 幅を替えて開く（高さ 900）。matchMock の中では高さを替えない goTo を使う（モックの高さ 812・900 とそろえる） */
async function open(page: Page, path: string, width = 1440): Promise<void> {
  await page.setViewportSize({ width, height: 900 });
  await goTo(page, path);
}
async function goTo(page: Page, path: string): Promise<void> {
  const res = await page.goto(path);
  expect(res?.status()).toBe(200);
}
const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
// K-1454（v1.0.4）：窓の中に題名の h2 のほか本文の区画・確認項目・やり取りの h2 が入った。題名は h2#ticket-side-title.k-ntitle（K-1454.md 当て所の表）
const title = (page: Page) => peek(page).locator("h2#ticket-side-title");
// ② は modal（Base UI の Dialog）なので、開いている間は背の一覧と外枠に aria-hidden が付き getByRole で取れない（① は付かない）。背を数える所はどちらでも通る CSS の的か includeHidden
const tbl = (page: Page) => page.locator('table.k-list-table[aria-label="チケットの一覧"]');
const rowsOf = (page: Page) => tbl(page).locator("tbody tr[data-ticket]");
const cols = (page: Page) => tbl(page).getByRole("columnheader", { includeHidden: true });
const nav = (page: Page) => page.locator('nav[aria-label="メニュー"]');
const detailCalls = (m: { otherCalls: string[] }, i: number) =>
  m.otherCalls.filter((c) => c === `GET /api/v1/tickets/${idOf(i)}`).length;
const rowLink = (page: Page, i: number) =>
  rowsOf(page)
    .nth(i - 1)
    .getByRole("link", { name: `チケット ${i}`, includeHidden: true });

/** 表の祖先と頁の、縦に回った量（閉じた後に位置が残るかを見る） */
const scrolls = (page: Page) =>
  tbl(page).evaluate((t) => {
    const out: number[] = [(document.scrollingElement ?? document.documentElement).scrollTop];
    for (let e: HTMLElement | null = t.parentElement; e; e = e.parentElement) out.push(e.scrollTop);
    return out;
  });

const PAIRS: FidelityPair[] = [
  ["peek", ".k-peek", ["width", "height", "x", "y", "background-color", "border-top-left-radius"]],
  ["backdrop", ".k-peek-backdrop", ["width", "height", "background-color"]],
  ["head", ".k-peek-head", ["width", "height", "x", "y", "border-bottom-color"]],
  ["act", ".k-peek-head .k-peek-act", ["x", "y", "height", "font-size", "color", "texts"]],
  ["close", '.k-peek-head .k-peek-icon[aria-label="閉じる"]', ["x", "y", "width", "height", "color"]],
  // 「…」は置き場と大きさだけ比べる（押せるかの見た目は「…」をつなぐ K-1415 が比べる）
  ["more", '.k-peek-head [aria-label="ほかの操作"]', ["x", "y", "width", "height"]],
  ["title", ".k-peek .k-list-detail-title", ["x", "font-size", "font-weight", "line-height"]],
].map(([role, sel, props]) => ({
  name: String(role),
  role: String(role),
  canvas: String(sel),
  app: String(sel),
  props: props as string[],
}));
// 窓の中の詳細のチケット 1 枚は縁と地を描かない（箱の中に箱を作らない）。K-1454（v1.0.4・R15）で本番は白いカード .k-detail-card から
//   Notion の作法の article.k-nticket に替わった（2026-12-05 範囲の回 4 回目の直しで下絵 v104-detail の窓の中身も同じ article.k-nticket に替えた）。
//   地と縁の線だけを比べる（幅と位置は K-1454 の列の決まり）
PAIRS.push({
  name: "card",
  role: "card",
  canvas: ".k-peek .k-nticket",
  app: ".k-peek .k-nticket",
  props: ["background-color", "border-top-width"],
});

// ---- ① 右の窓（入口ごと） ----

for (const [row, path, label] of [
  ["K1411-UI-001", ALL, "一覧"],
  ["K1411-UI-002", "/tickets", "自分に関わるもの"],
  ["K1411-UI-003", `/tickets?scope=${SALES}`, "グループの一覧"],
] as const)
  test(`${row} ${label}（${path}）で幅 1440 の行の題名を押す：移らずに ① 右の窓が一覧の上に重なる・URL は元の問い合わせに open=EG-101・表の列とメニューの幅は変わらない・h1 は一覧の 1 つ・窓の h2 は題名`, async ({
    page,
  }) => {
    await mockList(page);
    await open(page, path);
    await expect(rowsOf(page)).toHaveCount(3);
    const n = await cols(page).count();
    expect(n).toBeGreaterThan(0);
    const navW = (await rectOf(nav(page))).w;
    await rowLink(page, 1).click();
    await expectArrived(page, new RegExp(`${esc(path)}${path.includes("?") ? "&" : "\\?"}open=EG-101$`));
    await expectPeek(page, "side");
    await expect(title(page)).toHaveText("チケット 1");
    expect(await cols(page).count()).toBe(n);
    expect((await rectOf(nav(page))).w).toBe(navW);
    await expect(page.locator("h1")).toHaveCount(1);
    if (path === "/tickets") await expect(page.locator("aside.k-list-side")).toHaveCount(1);
  });

test("K1411-UI-004 幅 375・768・1023 で行を押す：/tickets/<id> へ移らず、同じ ① 右の窓（375 は全幅）が開く。番号のリンクを押しても同じ", async ({
  page,
}) => {
  await mockList(page);
  for (const w of [375, 768, 1023] as const) {
    await open(page, ALL, w);
    await rowsOf(page).first().getByRole("link", { name: "EG-101" }).click();
    await expectArrived(page, new RegExp(`${esc(ALL)}&open=EG-101$`));
    await expectPeek(page, "side");
    if (w === 375) expect(Math.round((await rectOf(peek(page))).w)).toBe(375);
  }
});

// ---- ② 中央の窓 → ③ 詳細の頁 ----

test("K1411-UI-005 ① の「中央で開く」：② 中央の窓に替わり URL に peek=center（積まない：戻る 1 回で一覧に戻る）。詳細の口は開いた時の 1 回のまま。「このチケットに移動する」は /tickets/<id>", async ({
  page,
}) => {
  const m = await mockList(page);
  await open(page, ALL);
  await rowLink(page, 1).click();
  await expect(title(page)).toHaveText("チケット 1");
  await expandBtn(page).click();
  await expectPeek(page, "center");
  await expectArrived(page, new RegExp(`${esc(ALL)}&open=EG-101&peek=center$`));
  await expect(title(page)).toHaveText("チケット 1");
  await expect.poll(() => detailCalls(m, 1)).toBe(1);
  await expect(moveLink(page)).toHaveAttribute("href", `/tickets/${idOf(1)}`);
  await page.goBack();
  await expectArrived(page, new RegExp(`${esc(ALL)}$`));
  await expectClosed(page);
});

test("K1411-UI-006 ② の「このチケットに移動する」を押す：/tickets/<id> に移り、詳細の頁の h1 は題名・窓は無い", async ({
  page,
}) => {
  await mockList(page);
  await open(page, ALL);
  await rowLink(page, 1).click();
  await expandBtn(page).click();
  await expectPeek(page, "center");
  await moveLink(page).click();
  await expectArrived(page, new RegExp(`/tickets/${idOf(1)}$`));
  await expect(page.locator("h1")).toHaveCount(1);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("チケット 1");
  await expect(page.getByText("このチケットに移動する", { exact: true })).toHaveCount(0);
  await expectClosed(page);
});

test("K1411-UI-022 ③ の頁からブラウザの戻る：② が開き直り（URL は &open=EG-101&peek=center・中身はチケット 1）、そこで × を押すと元の一覧（open も peek も無い）", async ({
  page,
}) => {
  await mockList(page);
  await open(page, ALL);
  await rowLink(page, 1).click();
  await expandBtn(page).click();
  await expectPeek(page, "center");
  await moveLink(page).click();
  await expectArrived(page, new RegExp(`/tickets/${idOf(1)}$`));
  await page.goBack();
  await expectArrived(page, new RegExp(`${esc(ALL)}&open=EG-101&peek=center$`));
  await expectPeek(page, "center");
  await expect(title(page)).toHaveText("チケット 1");
  await closeBtn(page).click();
  await expectClosed(page);
  await expectArrived(page, new RegExp(`${esc(ALL)}$`));
});

// ---- 閉じる ----

for (const [row, how] of [
  ["K1411-UI-007", "×"],
  ["K1411-UI-007", "Esc"],
  ["K1411-UI-009", "窓の外"],
] as const)
  test(`${row} ${how} で閉じる（${how === "窓の外" ? "② だけ。① は modal でないので窓の外では閉じない・下の別の UI-009" : "① と ②"}）：URL は open と peek だけが外れて元の問い合わせに戻り、一覧の縦の位置はそのまま・焦点は押した行の題名へ。閉じた後に戻るを押しても窓は開き直らない`, async ({
    page,
  }) => {
    await mockList(page, { list: () => ok(items(50), { next_cursor: null }) });
    for (const center of how === "窓の外" ? [true] : [false, true]) {
      await open(page, ALL);
      await rowsOf(page).nth(29).scrollIntoViewIfNeeded();
      const before = await scrolls(page);
      await rowLink(page, 30).click();
      await expectPeek(page, "side");
      if (center) {
        await expandBtn(page).click();
        await expectPeek(page, "center");
      }
      if (how === "×") await closeBtn(page).click();
      else if (how === "Esc") await page.keyboard.press("Escape");
      else await page.mouse.click(5, 450);
      await expectClosed(page);
      await expectArrived(page, new RegExp(`${esc(ALL)}$`));
      expect(await scrolls(page)).toEqual(before);
      await expect.poll(() => rowLink(page, 30).evaluate((e) => e === document.activeElement)).toBe(true);
      await page.goBack();
      await expectClosed(page);
    }
  });

test("K1411-UI-008 ① を開いたまま背の「題名か番号で絞る」に打つ：窓は開いたまま（URL の open も同じ）・一覧は打った字で読み直す。× で閉じると open だけが外れ、打った字と一覧は残る。① を開いたまま見え方のタブ（自分に関わるもの）を押すと、その頁に移り窓は閉じる", async ({
  page,
}) => {
  const m = await mockList(page);
  await open(page, ALL);
  await rowLink(page, 1).click();
  await expectPeek(page, "side");
  const box = page.getByRole("searchbox", { name: "題名か番号で絞る" });
  await box.fill("チケット");
  await expect.poll(() => m.listCalls.some((q) => q.get("q") === "チケット")).toBe(true);
  await expectPeek(page, "side");
  expect(new URL(page.url()).searchParams.get("open")).toBe("EG-101");
  await closeBtn(page).click();
  await expectClosed(page);
  await expectArrived(page, new RegExp(`${esc(ALL)}$`));
  await expect(box).toHaveValue("チケット");
  await rowLink(page, 2).click();
  await expectPeek(page, "side");
  await page
    .getByRole("navigation", { name: "チケットの見え方" })
    .getByRole("link", { name: "自分に関わるもの" })
    .click();
  await expectArrived(
    page,
    (u) => u.pathname === "/tickets" && !u.searchParams.has("open") && !u.searchParams.has("view"),
  );
  await expectClosed(page);
});

test("K1411-UI-026 ① を開いたまま背の一覧の別の行（チケット 2）を押す：移らずに ① の中身がチケット 2 に替わる（URL は open=EG-102・積まない：戻る 1 回で一覧）", async ({
  page,
}) => {
  await mockList(page);
  await open(page, ALL);
  await rowLink(page, 1).click();
  await expectPeek(page, "side");
  await expect(title(page)).toHaveText("チケット 1");
  await rowLink(page, 2).click();
  await expectArrived(page, new RegExp(`${esc(ALL)}&open=EG-102$`));
  await expectPeek(page, "side");
  await expect(title(page)).toHaveText("チケット 2");
  await expect(peek(page)).toHaveCount(1);
  await page.goBack();
  await expectArrived(page, new RegExp(`${esc(ALL)}$`));
  await expectClosed(page);
});

test("K1411-UI-009 ① は窓の外（背の空いた所・表の下の本文の地）を押しても閉じない（modal でない・② は窓の外で閉じる）", async ({
  page,
}) => {
  await mockList(page);
  await open(page, ALL);
  await rowLink(page, 1).click();
  await expectPeek(page, "side");
  const t = await rectOf(tbl(page));
  await page.mouse.click(t.x + 20, Math.min(t.bottom + 40, 880));
  await expectPeek(page, "side");
  await expectArrived(page, new RegExp(`${esc(ALL)}&open=EG-101$`));
});

test("K1411-UI-010 ブラウザの戻る：① を開いた後の戻るで窓が閉じて元の一覧（open なし）・進むで ① がまた開く", async ({
  page,
}) => {
  await mockList(page);
  await open(page, ALL);
  await rowLink(page, 1).click();
  await expectPeek(page, "side");
  await page.goBack();
  await expectArrived(page, new RegExp(`${esc(ALL)}$`));
  await expectClosed(page);
  await page.goForward();
  await expectArrived(page, new RegExp(`${esc(ALL)}&open=EG-101$`));
  await expectPeek(page, "side");
  await expect(title(page)).toHaveText("チケット 1");
});

// ---- 直に開く・見つからない ----

test("K1411-UI-011 ?open=EG-101 を直に開く（1440・375）：一覧の口を q=EG-101・view=all で引いて ① が開く。&peek=center つきなら ②。× で閉じると URL から open と peek が外れる（置き換え）", async ({
  page,
}) => {
  const m = await mockList(page, {
    list: (q) => (q.get("q") === "EG-101" ? ok([item(1)], { next_cursor: null }) : ok(items(3), { next_cursor: null })),
  });
  for (const w of [1440, 375] as const) {
    await open(page, `${ALL}&open=EG-101`, w);
    await expectArrived(page, new RegExp(`${esc(ALL)}&open=EG-101$`));
    await expectPeek(page, "side");
    await expect(title(page)).toHaveText("チケット 1");
    await expect.poll(() => m.listCalls.some((q) => q.get("q") === "EG-101" && q.get("view") === "all")).toBe(true);
    await closeBtn(page).click();
    await expectClosed(page);
    await expectArrived(page, new RegExp(`${esc(ALL)}$`));
    // 置き換え：積んでいれば戻るで &open=EG-101 が開き直る
    await page.goBack();
    await expectClosed(page);
    expect(page.url()).not.toContain("open=EG-101");
  }
  await open(page, `${ALL}&open=EG-101&peek=center`);
  await expectPeek(page, "center");
  await expect(title(page)).toHaveText("チケット 1");
});

test("K1411-UI-012 一覧に無い番号（?open=EG-999）：窓に「見つかりませんでした」（h2）・② にしても「このチケットに移動する」は出ない・詳細の口は呼ばない・背の一覧は 3 件", async ({
  page,
}) => {
  const m = await mockList(page, {
    list: (q) => (q.get("q") === "EG-999" ? ok([], { next_cursor: null }) : ok(items(3), { next_cursor: null })),
  });
  await open(page, `${ALL}&open=EG-999`);
  await expectPeek(page, "side");
  await expect(peek(page).getByRole("heading", { level: 2, name: /見つかりませんでした/ })).toBeVisible();
  await expandBtn(page).click();
  await expectPeek(page, "center");
  await expect(moveLink(page)).toHaveCount(0);
  expect(m.otherCalls.filter((c) => c.startsWith("GET /api/v1/tickets/"))).toEqual([]);
  await expect(rowsOf(page)).toHaveCount(3);
});

test("K1411-UI-013 一覧の口が uuid でない id を返した行を押す：窓に「見つかりませんでした」（h2）・h1 は一覧の 1 つ・詳細の口は呼ばない（D-129.42）", async ({
  page,
}) => {
  const m = await mockList(page, { list: () => ok([item(1, { id: "not-a-uuid" })], { next_cursor: null }) });
  await open(page, ALL);
  await rowLink(page, 1).click();
  await expect(peek(page).getByRole("heading", { level: 2, name: /見つかりませんでした/ })).toBeVisible();
  await expect(page.locator("h1")).toHaveCount(1);
  await expandBtn(page).click();
  await expectPeek(page, "center");
  await expect(moveLink(page)).toHaveCount(0);
  expect(m.otherCalls.filter((c) => c.includes("/api/v1/tickets/"))).toEqual([]);
});

test("K1411-UI-023 直に開いた ?open=EG-101 で番号を引く一覧の口が 500：窓に「読み込めませんでした」（data-code E-PAGE-007）と「もう一度」・「このチケットに移動する」は出ない。「もう一度」で引き直して中身「チケット 1」", async ({
  page,
}) => {
  let fail = true;
  await mockList(page, {
    list: (q) =>
      q.get("q") === "EG-101"
        ? fail
          ? { status: 500, body: { error: "server_error", code: "INTERNAL" } }
          : ok([item(1)], { next_cursor: null })
        : ok(items(3), { next_cursor: null }),
  });
  await open(page, `${ALL}&open=EG-101`);
  await expectPeek(page, "side");
  const err = peek(page).locator('[data-code="E-PAGE-007"]');
  await expect(err).toBeVisible();
  await expect(err).toContainText("読み込めませんでした");
  await expandBtn(page).click();
  await expect(moveLink(page)).toHaveCount(0);
  fail = false;
  await peek(page).getByRole("button", { name: "もう一度" }).click();
  await expect(title(page)).toHaveText("チケット 1");
});

test("K1411-UI-024 窓の中で詳細の口が 500：窓に「読み込めませんでした」（data-code E-PAGE-007）・背の一覧は 3 行のまま・閉じられる", async ({
  page,
}) => {
  await mockList(page);
  await page.route(new RegExp(`/api/v1/tickets/${idOf(1)}$`), (route) =>
    route.fulfill({
      status: 500,
      contentType: "application/json",
      body: JSON.stringify({ error: "server_error", code: "INTERNAL" }),
    }),
  );
  await open(page, ALL);
  await rowLink(page, 1).click();
  await expectPeek(page, "side");
  await expect(peek(page).locator('[data-code="E-PAGE-007"]')).toBeVisible();
  await expect(rowsOf(page)).toHaveCount(3);
  await closeBtn(page).click();
  await expectClosed(page);
});

test("K1411-UI-025 Control を押しながら題名を押す：窓は開かず、ブラウザが別のタブで /tickets/<id> を開く（今の頁の URL に open は付かない）", async ({
  page,
  context,
}) => {
  await mockList(page);
  await open(page, ALL);
  const before = page.url();
  const opened = context.waitForEvent("page");
  await rowLink(page, 1).click({ modifiers: ["Control"] });
  const tab = await opened;
  await expect.poll(() => tab.url()).toContain(`/tickets/${idOf(1)}`);
  await tab.close();
  await expectClosed(page);
  expect(page.url()).toBe(before);
});

// ---- 揺れ・守り ----

test("K1411-UI-014 題名を続けて 2 回押す（同じ描きの間に click が 2 つ届く）：窓は 1 つ・URL の open は 1 つ・積んだ履歴も 1 つ（戻る 1 回で一覧）。閉じて別の行を押すと窓の中身と open はその行（EG-102）に替わる", async ({
  page,
}) => {
  await mockList(page);
  await open(page, ALL);
  await rowLink(page, 1).evaluate((e) => {
    (e as HTMLElement).click();
    (e as HTMLElement).click();
  });
  await expectPeek(page, "side");
  await expect(peek(page)).toHaveCount(1);
  expect(queryOf(page).getAll("open")).toEqual(["EG-101"]);
  await page.goBack();
  await expectArrived(page, new RegExp(`${esc(ALL)}$`));
  await expectClosed(page);
  await rowLink(page, 2).click();
  await expect(title(page)).toHaveText("チケット 2");
  expect(queryOf(page).get("open")).toBe("EG-102");
});

test("K1411-UI-015 窓の中だけがスクロールする（実の一覧・① と ②）：本文を下へ回すと窓の中が動き、頁と背の一覧は動かない", async ({
  page,
}) => {
  await mockList(page, { list: () => ok(items(50), { next_cursor: null }) });
  await page.route(new RegExp(`/api/v1/tickets/${idOf(1)}$`), (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        data: {
          ticket: { id: idOf(1), number: "EG-101", title: "チケット 1", due_on: null, start_on: null, priority: "mid" },
          sections: [{ key: "purpose", label: "目的", body: { text: "長い本文の行\n".repeat(120) }, version: 1 }],
          kind: { name: "タスク" },
          stage: { name: "未着手" },
          assignee: { display_name: "高本" },
        },
      }),
    }),
  );
  await open(page, ALL);
  for (const center of [false, true]) {
    await rowLink(page, 1).click();
    if (center) await expandBtn(page).click();
    await expect(title(page)).toHaveText("チケット 1");
    const before = await scrolls(page);
    const s = await scrollInside(page);
    expect(s.inner).toBeGreaterThan(0);
    expect(await scrolls(page)).toEqual(before);
    expect(Math.round(s.headY1)).toBe(Math.round(s.headY0));
    await page.keyboard.press("Escape");
    await expectClosed(page);
  }
});

test("K1411-UI-016 幅 320・375・768・1024・1440 で ① と ② を開く：横溢れ 0・窓は画面の中", async ({ page }) => {
  test.setTimeout(120_000);
  await mockList(page, {
    list: (q) =>
      q.get("q") === "EG-101" ? ok([item(1)], { next_cursor: null }) : ok(items(10), { next_cursor: null }),
  });
  const bad: string[] = [];
  for (const w of [320, 375, 768, 1024, 1440] as const)
    for (const path of [`${ALL}&open=EG-101`, `${ALL}&open=EG-101&peek=center`]) {
      await open(page, path, w);
      await expect(title(page)).toHaveText("チケット 1");
      const o = await overflowX(page);
      if (o > 0) bad.push(`${path} 幅 ${w}：溢れ ${o}px`);
      const r = await rectOf(peek(page));
      if (r.x < 0 || r.right > w + 0.5) bad.push(`${path} 幅 ${w}：窓 ${r.x}〜${r.right}`);
    }
  expect(bad, bad.join("\n")).toEqual([]);
});

test("K1411-UI-017 口の数：行を押して ① を開くと詳細の口 1 回・実行の口 1 回。② にしても足さない。閉じても一覧の口を読み直さない", async ({
  page,
}) => {
  const m = await mockList(page);
  await open(page, ALL);
  await expect(rowsOf(page)).toHaveCount(3);
  const lists = m.listCalls.length;
  await rowLink(page, 1).click();
  await expect(title(page)).toHaveText("チケット 1");
  await expandBtn(page).click();
  await expectPeek(page, "center");
  await page.keyboard.press("Escape");
  await expectClosed(page);
  await expectArrived(page, new RegExp(`${esc(ALL)}$`));
  await expect.poll(() => detailCalls(m, 1)).toBe(1);
  await expect.poll(() => m.otherCalls.filter((c) => c === `GET /api/v1/tickets/${idOf(1)}/runs`)).toHaveLength(1);
  await expect.poll(() => m.listCalls.length).toBe(lists);
});

test("K1411-UI-018 前の横の詳細の形は残っていない：幅 1200 で行を押しても本文は分かれず（data-split なし・aside「チケットの詳細」なし）、表は 9 列のまま、左のメニューは畳まない（data-railed なし）", async ({
  page,
}) => {
  await mockList(page);
  await open(page, ALL, 1200);
  await rowLink(page, 1).click();
  await expectPeek(page, "side");
  await expect(page.locator(".k-list-body[data-split]")).toHaveCount(0);
  await expect(page.locator('[aria-label="チケットの詳細"]')).toHaveCount(0);
  await expect(cols(page)).toHaveCount(9);
  await expect(page.locator(".k-shell[data-railed]")).toHaveCount(0);
});

// ---- 見た目（モックと同じ） ----

for (const [row, id, path] of [
  ["K1411-UI-020", "v104-peek-center", `${ALL}&open=EG-101&peek=center`],
  ["K1411-UI-021", "v104-peek-mine", "/tickets?open=EG-101"],
] as const)
  for (const w of MATCH_WIDTHS)
    test(`${row} ${id} とモックが同じ（窓・被せ・頭・題名・幅 ${w}）`, async ({ browser }) => {
      const { bad } = await matchMock(
        browser,
        id,
        w,
        async (page) => {
          await mockList(page, {
            list: (q) =>
              q.get("q") === "EG-101" ? ok([item(1)], { next_cursor: null }) : ok(items(3), { next_cursor: null }),
          });
          await goTo(page, path);
          await expect(title(page)).toHaveText("チケット 1");
        },
        { base: "/dev/mock/v104-detail", pairs: PAIRS },
      );
      expect(bad, bad.join("\n")).toEqual([]);
    });

// 閉じた後の一覧（v104-list）：窓を閉じると一覧が分かれず全幅に戻る形を、見た目の機械で下絵と突き合わせる（2026-12-03 PM の決め・F3）。
//   行の中身（見本の行と口の差し替えの行）は違うので、字は道具の札だけを比べ、表は列の頭と行の高さを比べる。各役は両側ちょうど 1 つ（道具の札は 3 つ）。
//   表の頭の 1 つ目の子は選ぶ印の td.k-list-pick（list-table.tsx の PickCell・下絵も本番も selectable）なので、列の頭は字のある 1 つ目の th（th:first-of-type）で当てる。
//   matchMock は両側 0 件の役を飛ばすので、各役の「当たった数」の行が在り両側が LIST_COUNTS の数であることを先に見る（0 対 0 で通さない）
const LIST_PAIRS: FidelityPair[] = [
  ["main", ".k-list-main", ["x", "width"]],
  ["filter", '.k-list-filter[aria-label="一覧の道具"]', ["x", "width", "height"]],
  ["tools", '.k-list-filter[aria-label="一覧の道具"] .k-list-tool', ["font-size", "color", "texts"]],
  [
    "th",
    "table.k-list-table thead th:first-of-type",
    ["height", "font-size", "font-weight", "color", "background-color"],
  ],
  ["row", "table.k-list-table tbody tr[data-ticket]:first-of-type", ["height"]],
].map(([role, sel, props]) => ({
  name: String(role),
  role: String(role),
  canvas: String(sel),
  app: String(sel),
  props: props as string[],
}));
const LIST_COUNTS: Record<string, number> = { main: 1, filter: 1, tools: 3, th: 1, row: 1 };

for (const w of MATCH_WIDTHS)
  test(`K1411-UI-027 ① を × で閉じた後の一覧と v104-list が同じ（一覧の列・道具の札・表の頭・行の高さ・幅 ${w}）`, async ({
    browser,
  }) => {
    const { rows, bad } = await matchMock(
      browser,
      "v104-list",
      w,
      async (page) => {
        await mockList(page, {
          list: (q) =>
            q.get("q") === "EG-101" ? ok([item(1)], { next_cursor: null }) : ok(items(3), { next_cursor: null }),
        });
        await goTo(page, `${ALL}&open=EG-101`);
        await expect(title(page)).toHaveText("チケット 1");
        await closeBtn(page).click();
        await expectClosed(page);
        await expectArrived(page, new RegExp(`${esc(ALL)}$`));
        await page.mouse.move(0, 0);
      },
      { base: "/dev/mock/v104-detail", pairs: LIST_PAIRS },
    );
    const counts = Object.fromEntries(
      rows.filter((r) => r.prop === "当たった数").map((r) => [r.part, [r.canvas, r.app]]),
    );
    expect(counts, `幅 ${w}：各役の当たった数（下絵・本番）`).toEqual(
      Object.fromEntries(Object.entries(LIST_COUNTS).map(([k, n]) => [k, [n, n]])),
    );
    expect(bad, bad.join("\n")).toEqual([]);
  });
