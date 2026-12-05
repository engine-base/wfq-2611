// K-1406「請求書・プランの 1 行・PC・預けたログイン情報・承認待ち・AI の部屋・カレンダー・ガント・概要の読み込み中も、見出し・タブ・道具の帯を出したまま、
//   データの所だけ棒」の画面の試験（実 Chrome）。
//   正の絵：/dev/mock/v104-pages の v104-pages-billing・plan・credentials・ai-done・calendar・gantt（置き場は K-1409 が運ぶ）。
//   ログインと外枠は本物か前からの差し替え（billing-mock・room-mock・done-mock・f7-list-mock）。読み込み中を作るため、その上にここで口を止める道を足す
//   （放すと前の差し替えか本物に渡す・status を渡せばその誤り）。時計は止めない（答えの描きは expect の待ちで見る）。
//   行 ID は 11_tickets/K-1406.md の表と 1 対 1。テストはチケットを切る人が書き、実装する人は変えない（D-128.125）。実装の前に流して赤を確かめない（D-128.143）
import { expect, test, type Page } from "@playwright/test";
import { setupStep, signupViaApi } from "../_lib/api";
import { expectArrived } from "../_lib/arrive";
import { mockBilling } from "./billing-mock";
import { DONE_ROWS, mockDone } from "./done-mock";
import { WS_NAME, openAt, overflowX } from "./f10-kit";
import { SALES, mockMine, todayJst } from "./f7-list-mock";
import { open as openList } from "./list-mock";
import { mockRoom } from "./room-mock";

const loadingBody = (page: Page) => page.locator('.k-page-loading-body[aria-busy="true"]');
const boxes = (page: Page) => loadingBody(page).locator(".k-skel-box");
const main = (page: Page) => page.locator("#k-main");
const calTools = (page: Page) => page.getByRole("group", { name: "カレンダーの道具", exact: true });
const ganttTools = (page: Page) => page.getByRole("group", { name: "ガントの道具", exact: true });
const doneChips = (page: Page) => page.getByRole("group", { name: "やったことの絞り込み", exact: true });
const card = (page: Page, name: string) => page.getByRole("region", { name, exact: true });
const doneRows = (page: Page) => main(page).locator("li.k-room-act:not(.k-room-more)");
/** 読み込み中に押せない形（ネイティブの disabled）にし、答えで押せる形に替えるカレンダーのボタン（「週」は前から押せない形なので入れない） */
const CAL_TOOLS = ["前の月", "次の月", "今日", "月"] as const;
/** 同じく、カレンダーの選ぶ欄（KSelect の引き金 combobox の名前）。担当者は K-1447 で頭の道具から検索条件の帯に移ったので入れない（K-1447 が運んで替えた） */
const CAL_PICKS = ["並べる日付"] as const;
/** ガントのボタン（「表示設定」は前から押せない形なので入れない。目盛りは別に全部見る） */
const GANTT_TOOLS = ["今日", "前へ", "次へ"] as const;
/** ガントの選ぶ欄（KSelect の引き金 combobox の名前）。担当者は K-1448 で帯に移ったので入れない（K-1448 が運んで替えた） */
const GANTT_PICKS = ["まとめ方"] as const;
const calButton = (page: Page, name: string) => calTools(page).getByRole("button", { name, exact: true });
const calPick = (page: Page, name: string) => calTools(page).getByRole("combobox", { name, exact: true });
const ganttPick = (page: Page, name: string) => ganttTools(page).getByRole("combobox", { name, exact: true });
/** 読み込み中に押す札（done.tsx の FILTERS の 2 つ目・DONE_ROWS に 2 行ある種類） */
const PICK = { kind: "ran", label: "実行した" } as const;
/** 行の中の棒の最小の幅（skeleton.css の min-width＝--k-s-sm）。これより大きければ親の幅に頼らず長さを持つ */
const BAR_MIN = 8;
const LIST_RE = /\/api\/v1\/tickets(\?|$)/;
const MOCK = (id: string) => `/dev/mock/v104-pages/${id}`;
/** 下絵の置き場のこの葉の状態（mocks.tsx の MOCKS の id） */
const STATES = [
  "v104-pages-billing",
  "v104-pages-plan",
  "v104-pages-credentials",
  "v104-pages-ai-done",
  "v104-pages-calendar",
  "v104-pages-gantt",
  "v104-pages-approvals",
] as const;

/** 口を止める（放すと前の差し替えか本物に渡す。status を渡せばその誤りで答える）。止めた数と最後の問い合わせを持つ */
async function holdApi(
  page: Page,
  rx: RegExp,
): Promise<{ release: (status?: number) => void; count: () => number; last: () => URL | null }> {
  let go!: (status?: number) => void;
  const held = new Promise<number | undefined>((r) => (go = r));
  let n = 0;
  let last: URL | null = null;
  await page.route(rx, async (route) => {
    if (route.request().method() !== "GET") return route.fallback();
    n += 1;
    last = new URL(route.request().url());
    const status = await held;
    if (status === undefined) return route.fallback();
    return route.fulfill({
      status,
      contentType: "application/json",
      body: JSON.stringify({ code: "E-PAGE-003", message: "調子が悪い" }),
    });
  });
  return { release: (status) => go(status), count: () => n, last: () => last };
}
/** 本人の Bridge（38617）に飛ばない */
const noBridge = (page: Page) => page.route(/127\.0\.0\.1:38617/, (r) => r.fulfill({ status: 404, body: "" }));
/** mockMine（list-mock の mockList）は知らない口を 404 で返すので、はじめの設定の進み具合を「通し終わり」で答える
 *  （beforeAll の setupStep(owner, 6) と同じ前提を偽の人にも置く・room-mock.ts と同じ答え）。無いと app/(app)/ の RequireSetup が頁を描かない */
const setupDone = (page: Page) =>
  page.route(/\/api\/auth-ext\/setup-state$/, (r) =>
    r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ data: { step: 6, total: 6 } }) }),
  );
/** 月の字（「2026年 11月」）。shift は今月から何か月先か */
const monthText = (shift = 0): string => {
  const [y, m] = todayJst().split("-").map(Number) as [number, number];
  const d = new Date(Date.UTC(y, m - 1 + shift, 1));
  return `${d.getUTCFullYear()}年 ${d.getUTCMonth() + 1}月`;
};

/** 読み込み中のカレンダーの形（月の字は日付で替わるので比べない） */
const calendarShape = async (page: Page) => ({
  buttons: await calTools(page).getByRole("button").allInnerTexts(),
  tables: await page.locator("table.k-f7-calendar-table").count(),
  boxes: await boxes(page).count(),
  rows: await boxes(page).locator(".k-skel-row").count(),
});
/** 読み込み中のやったことの形 */
const doneShape = async (page: Page) => ({
  chips: await doneChips(page).getByRole("button").allInnerTexts(),
  pressed: await doneChips(page).locator('button[aria-pressed="true"]').allInnerTexts(),
  period: await main(page).locator(".k-room-tools-end button").allInnerTexts(),
  boxes: await boxes(page).count(),
});

let owner: Awaited<ReturnType<typeof signupViaApi>>;
test.beforeAll(async () => {
  owner = await signupViaApi(WS_NAME);
  // 登録の口は始めの手順の段を進めない（段 0）。/settings/credentials は RequireSetup で /setup/bridge へ戻されるので、段を通し終えた人にする
  await setupStep(owner.memberId, 6);
});

/** 棒の幅（px） */
const barWidth = async (page: Page, sel: string): Promise<number> =>
  (await page.locator(sel).boundingBox())?.width ?? 0;

test.describe("K-1406 請求・設定のプラン", () => {
  test("K1406-UI-001 /billing で請求の口を待つ間：見出し「請求書」・補足の所に棒・「設定に戻る」は出たまま、棒の箱 1。答えで振込先・棒 0", async ({
    page,
  }) => {
    await mockBilling(page);
    const b = await holdApi(page, /\/api\/v1\/workspace\/billing$/);
    await openAt(page, owner.token, "/billing");
    await expect(page.getByRole("heading", { name: "請求書", level: 1, exact: true })).toBeVisible();
    await expect(page.locator("header.k-page-head .k-skel-bar")).toBeVisible();
    expect(await barWidth(page, "header.k-page-head .k-skel-bar")).toBeGreaterThan(BAR_MIN);
    await expect(page.getByRole("link", { name: "設定に戻る", exact: true })).toBeVisible();
    await expect(boxes(page)).toHaveCount(1);
    b.release();
    await expect(page.getByText("振込先", { exact: true })).toBeVisible();
    await expect(loadingBody(page)).toHaveCount(0);
  });

  test("K1406-UI-002 /settings/company でプランの口を待つ間：「プランと支払い」の区画に棒・［プランを変える］と「請求書」は押せない形。答えで棒 0", async ({
    page,
  }) => {
    await mockBilling(page);
    const p = await holdApi(page, /\/api\/v1\/workspace\/plans$/);
    await openAt(page, owner.token, "/settings/company");
    const plan = card(page, "プランと支払い");
    await expect(plan.locator(".k-ub-setting .k-skel-bar")).toBeVisible();
    expect((await plan.locator(".k-ub-setting .k-skel-bar").boundingBox())?.width ?? 0).toBeGreaterThan(BAR_MIN);
    await expect(plan.getByRole("button", { name: "プランを変える", exact: true })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    await expect(plan.locator('.k-ub-inert[aria-disabled="true"]')).toHaveText("請求書");
    p.release();
    await expect(plan.locator(".k-ub-setting .k-skel-bar")).toHaveCount(0);
  });
});

test.describe("K-1406 PC と預けたログイン情報", () => {
  test("K1406-UI-003 /setup/bridge で PC の口を待つ間：見出し「PC と使った量」と第 2 ナビ（今は「PC と使った量」）は出たまま、棒の箱 3。答えで棒 0", async ({
    page,
  }) => {
    await noBridge(page);
    const d = await holdApi(page, /\/api\/v1\/bridge\/devices$/);
    await openAt(page, owner.token, "/setup/bridge");
    await expect(page.getByRole("heading", { name: "PC と使った量", level: 1, exact: true })).toBeVisible();
    const meSub = page.getByRole("complementary", { name: "自分の設定の中", exact: true });
    await expect(meSub).toBeVisible();
    await expect(meSub.locator('a[aria-current="page"]')).toHaveText("PC と使った量");
    await expect(boxes(page)).toHaveCount(3);
    await expect.poll(() => d.count()).toBeGreaterThan(0);
    d.release();
    await expect(loadingBody(page)).toHaveCount(0);
  });

  test("K1406-UI-004 /settings/credentials で一覧の口を待つ間：見出し・タブ 2 つは出たまま、パネルに棒の箱 1・下の注は無い。「自分だけ」を押すと選ばれて棒のまま。答えで棒 0", async ({
    page,
  }) => {
    const c = await holdApi(page, /\/api\/v1\/credentials(\?|$)/);
    await openAt(page, owner.token, "/settings/credentials");
    await expect(page.getByRole("heading", { name: "預けたログイン情報", level: 1, exact: true })).toBeVisible();
    await expect(page.getByRole("tab")).toHaveText(["ワークスペース", "自分だけ"]);
    await expect(page.getByRole("tabpanel").locator(".k-skel-box")).toHaveCount(1);
    await expect(page.getByText("ワークスペース（", { exact: false })).toHaveCount(0);
    await page.getByRole("tab", { name: "自分だけ", exact: true }).click();
    await expect(page.getByRole("tab", { name: "自分だけ", exact: true })).toHaveAttribute("aria-selected", "true");
    await expect(page.getByRole("tabpanel").locator(".k-skel-box")).toHaveCount(1);
    c.release();
    await expect(loadingBody(page)).toHaveCount(0);
  });
});

test.describe("K-1406 承認待ちと AI の部屋", () => {
  test("K1406-UI-005 /approvals で承認待ちの口を待つ間：見出し「承認待ち」・補足「あなたが決めるもの」と棒が同じ 1 行・棒の幅は点でない・棒の箱 1。答えで補足に「N 件」・棒 0", async ({
    page,
  }) => {
    const q = await holdApi(page, /\/api\/v1\/approvals\/queue/);
    await openAt(page, owner.token, "/approvals");
    await expect(page.getByRole("heading", { name: "承認待ち", level: 1, exact: true })).toBeVisible();
    const note = page.locator("header.k-ap-head .k-page-sub");
    await expect(note).toContainText("あなたが決めるもの");
    const bar = note.locator(".k-skel-bar");
    await expect(bar).toBeVisible();
    const nb = await note.boundingBox();
    const bb = await bar.boundingBox();
    expect(bb?.width ?? 0).toBeGreaterThan(BAR_MIN);
    // 字と棒が同じ 1 行：棒の上端と補足の上端の差が棒の高さ（1 行）未満（棒が次の行に落ちていない）
    expect((bb?.y ?? 0) - (nb?.y ?? 0)).toBeLessThan(bb?.height ?? 0);
    await expect(boxes(page)).toHaveCount(1);
    q.release();
    await expect(note).toContainText(/\d+ 件/);
    await expect(loadingBody(page)).toHaveCount(0);
  });

  test("K1406-UI-015 承認待ちの口が 503：読めない旨と［もう一度］・補足「あなたが決めるもの」は無く、本文の棒 0", async ({
    page,
  }) => {
    const q = await holdApi(page, /\/api\/v1\/approvals\/queue/);
    await openAt(page, owner.token, "/approvals");
    await expect(page.locator("header.k-ap-head .k-page-sub .k-skel-bar")).toBeVisible();
    q.release(503);
    await expect(
      page.getByText("承認待ちを読み込めませんでした。もう一度お試しください", { exact: true }),
    ).toBeVisible();
    await expect(main(page).getByRole("button", { name: "もう一度", exact: true })).toBeVisible();
    await expect(main(page).getByText("あなたが決めるもの", { exact: false })).toHaveCount(0);
    await expect(main(page).locator(".k-skel-bar")).toHaveCount(0);
  });

  test("K1406-UI-006 /ai で部屋のようすの口を待つ間：部屋の見出しとタブは出たまま、棒の箱 3。答えで棒 0", async ({
    page,
  }) => {
    await mockRoom(page);
    const now = await holdApi(page, /\/api\/v1\/clones\/me\/now$/);
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/ai");
    await expect(page.getByRole("heading", { level: 1, name: "高本のAI", exact: true })).toBeVisible();
    await expect(page.getByRole("navigation", { name: "部屋のタブ", exact: true })).toBeVisible();
    await expect(boxes(page)).toHaveCount(3);
    now.release();
    await expect(loadingBody(page)).toHaveCount(0);
  });

  test("K1406-UI-007 /ai/done でやったことの口を待つ間（決める人の答え answer=d467f54b07d4・案 B）：札（「すべて」が押された形）と期間のボタンは見えて押せない形（ネイティブの disabled）・読み上げ「やったことを読んでいます…」・棒の箱 3。読み込み中に札［実行した］を押しても、答えの後に「すべて」が押された形のまま・道に kind が無く・kind=ran の問い合わせも無い。答えで札と期間は押せる形になり、［実行した］を押すとその札で読んで押された形・その札の行・棒 0", async ({
    page,
  }) => {
    const d = await mockDone(page);
    const act = await holdApi(page, /\/api\/v1\/clones\/me\/activity/);
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/ai/done");
    await expect(doneChips(page).getByRole("button", { name: "すべて", exact: true })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await expect(main(page).getByRole("button", { name: "期間：この 1 週間 ▾", exact: true })).toBeVisible();
    await expect(page.getByRole("status").filter({ hasText: "やったことを読んでいます…" })).toHaveCount(1);
    await expect(boxes(page)).toHaveCount(3);
    await expect.poll(() => act.count()).toBeGreaterThan(0);
    const pick = doneChips(page).getByRole("button", { name: PICK.label, exact: true });
    const period = main(page).getByRole("button", { name: "期間：この 1 週間 ▾", exact: true });
    await expect(pick).toHaveJSProperty("disabled", true);
    await expect(period).toHaveJSProperty("disabled", true);
    // ネイティブの disabled は押しても click が出ない。押す操作そのものを試し、答えの後の決まった時点で道と問い合わせを見る
    await pick.click({ force: true });
    act.release();
    await expect(pick).toHaveJSProperty("disabled", false);
    await expect(period).toHaveJSProperty("disabled", false);
    await expect(loadingBody(page)).toHaveCount(0);
    await expect(doneChips(page).getByRole("button", { name: "すべて", exact: true })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(new URL(page.url()).searchParams.get("kind")).toBeNull();
    expect(d.queries.some((q) => q["kind"] === PICK.kind)).toBe(false);
    await pick.click();
    await expectArrived(page, new RegExp(`[?&]kind=${PICK.kind}(&|$)`));
    await expect(doneChips(page).getByRole("button", { name: PICK.label, exact: true })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await expect(loadingBody(page)).toHaveCount(0);
    await expect(doneRows(page)).toHaveCount(DONE_ROWS().filter((r) => r["kind"] === PICK.kind).length);
    expect(d.queries.some((q) => q["kind"] === PICK.kind)).toBe(true);
  });
});

test.describe("K-1406 カレンダー・ガント・概要", () => {
  test("K1406-UI-008 カレンダーでチケットの口を待つ間（案 B・answer=d467f54b07d4）：道具の帯（月の字・前の月・次の月・今日・月か週か・並べる日付）は見えて、前の月・次の月・今日・月・並べる日付（KSelect の引き金）は押せない形（ネイティブの disabled）・道具に担当者の選びは無い（K-1447 で帯へ）。表 0・棒の箱 1。読み込み中に［次の月］を押しても、答えの後の表は今月のまま。答えで押せる形になり、［次の月］で月の字が替わる", async ({
    page,
  }) => {
    await mockMine(page);
    const l = await holdApi(page, LIST_RE);
    await openList(page, `/tickets?view=calendar&scope=${SALES}`);
    await expect(calTools(page)).toBeVisible();
    await expect(calTools(page).locator("b")).toHaveText(monthText());
    for (const name of ["前の月", "次の月", "今日"])
      await expect(calTools(page).getByRole("button", { name, exact: true }), name).toBeVisible();
    await expect(page.locator("table.k-f7-calendar-table")).toHaveCount(0);
    await expect(boxes(page)).toHaveCount(1);
    for (const name of CAL_TOOLS) await expect(calButton(page, name), name).toHaveJSProperty("disabled", true);
    for (const name of CAL_PICKS) await expect(calPick(page, name), name).toHaveJSProperty("disabled", true);
    await expect(calTools(page).getByRole("combobox", { name: "担当者" })).toHaveCount(0);
    await expect(calTools(page).locator("select")).toHaveCount(0);
    await calButton(page, "次の月").click({ force: true });
    l.release();
    await expect(page.getByRole("table", { name: monthText(), exact: true })).toBeVisible();
    await expect(loadingBody(page)).toHaveCount(0);
    await expect(calTools(page).locator("b")).toHaveText(monthText());
    for (const name of CAL_TOOLS) await expect(calButton(page, name), name).toHaveJSProperty("disabled", false);
    for (const name of CAL_PICKS) await expect(calPick(page, name), name).toHaveJSProperty("disabled", false);
    await calTools(page).getByRole("button", { name: "次の月", exact: true }).click();
    await expect(calTools(page).locator("b")).toHaveText(monthText(1));
  });

  test("K1406-UI-009 ガントでチケットの口を待つ間（案 B・answer=d467f54b07d4）：道具の帯（今日・前へ・次へ・目盛り・まとめ方）は見えて押せない形（ネイティブの disabled・まとめ方は KSelect の引き金）・道具に担当者の選びは無い（K-1448 で帯へ）、［開始・期限が無い］は数なしで押せない形・棒の箱 1・ガントの棒 0。答えで棒の箱 0・今日・前へ・次へ・目盛り・まとめ方は押せる形", async ({
    page,
  }) => {
    await mockMine(page);
    const l = await holdApi(page, LIST_RE);
    await openList(page, `/tickets?view=gantt&scope=${SALES}`);
    await expect(ganttTools(page)).toBeVisible();
    await expect(ganttTools(page).getByRole("button", { name: "今日", exact: true })).toBeVisible();
    await expect(ganttTools(page).getByRole("group", { name: "目盛り", exact: true })).toBeVisible();
    const noDate = ganttTools(page).getByRole("button", { name: /^開始・期限が無い/ });
    await expect(noDate).toHaveText("開始・期限が無い");
    await expect(noDate).toHaveJSProperty("disabled", true);
    await expect(boxes(page)).toHaveCount(1);
    await expect(page.locator(".wx-bar")).toHaveCount(0);
    const nav = GANTT_TOOLS.map((name) => ganttTools(page).getByRole("button", { name, exact: true }));
    const picks = GANTT_PICKS.map((name) => ganttPick(page, name));
    const scale = ganttTools(page).getByRole("group", { name: "目盛り", exact: true }).getByRole("button");
    expect(await scale.count()).toBeGreaterThan(0);
    const all = [...nav, ...picks, ...(await scale.all())];
    for (const b of all) await expect(b).toHaveJSProperty("disabled", true);
    await expect(ganttTools(page).getByRole("combobox", { name: "担当者" })).toHaveCount(0);
    await expect(ganttTools(page).locator("select")).toHaveCount(0);
    l.release();
    await expect(loadingBody(page)).toHaveCount(0);
    for (const b of all) await expect(b).toHaveJSProperty("disabled", false);
  });

  test("K1406-UI-010 概要で概要の口を待つ間：一覧の見出しと見え方のタブは出たまま、棒の箱 3。答え（503）で読めない旨・棒 0", async ({
    page,
  }) => {
    await mockMine(page);
    const o = await holdApi(page, /\/api\/v1\/scopes\/[^/]+\/overview$/);
    await openList(page, `/tickets?view=overview&scope=${SALES}`);
    await expect(page.locator("header.k-page-head h1")).toBeVisible();
    await expect(page.getByRole("navigation", { name: "チケットの見え方" })).toBeVisible();
    await expect(boxes(page)).toHaveCount(3);
    o.release(503);
    await expect(page.locator('[data-state="error"]')).toBeVisible();
    await expect(loadingBody(page)).toHaveCount(0);
  });

  test("K1406-UI-011 幅 375 で請求書・預けたログイン情報・カレンダーの口を待つ間：棒の箱が見え、横溢れ 0", async ({
    page,
  }) => {
    await mockBilling(page);
    await mockMine(page);
    await setupDone(page);
    await holdApi(page, /\/api\/v1\/workspace\/billing$/);
    await holdApi(page, /\/api\/v1\/credentials(\?|$)/);
    await holdApi(page, LIST_RE);
    for (const path of ["/billing", "/settings/credentials"]) {
      await openAt(page, owner.token, path, 375);
      await expect(loadingBody(page).first(), path).toBeVisible();
      expect(await overflowX(page), path).toBeLessThanOrEqual(0);
    }
    await openList(page, `/tickets?view=calendar&scope=${SALES}`, 375);
    await expect(loadingBody(page).first()).toBeVisible();
    expect(await overflowX(page), "カレンダー").toBeLessThanOrEqual(0);
  });

  for (const width of [375, 768, 1440]) {
    test(`K1406-UI-016 幅 ${width} で請求書・預けたログイン情報・承認待ち・カレンダーの口を待つ間：棒の箱が見え、横の溢れ（scrollWidth − clientWidth）が 0`, async ({
      page,
    }) => {
      /** 頁の横の溢れ（px）。0 なら横に揺れない */
      const spill = () =>
        page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      await mockBilling(page);
      await mockMine(page);
      await setupDone(page);
      await holdApi(page, /\/api\/v1\/workspace\/billing$/);
      await holdApi(page, /\/api\/v1\/credentials(\?|$)/);
      await holdApi(page, /\/api\/v1\/approvals\/queue/);
      await holdApi(page, LIST_RE);
      for (const path of ["/billing", "/settings/credentials", "/approvals"]) {
        await openAt(page, owner.token, path, width);
        await expect(loadingBody(page).first(), path).toBeVisible();
        expect(await spill(), `${path} 幅 ${width}`).toBe(0);
      }
      await openList(page, `/tickets?view=calendar&scope=${SALES}`, width);
      await expect(loadingBody(page).first()).toBeVisible();
      expect(await spill(), `カレンダー 幅 ${width}`).toBe(0);
    });
  }
});

test.describe("K-1406 下絵の置き場", () => {
  test("K1406-UI-012 下絵の置き場 /dev/mock/v104-pages のこの葉の 7 つの状態が幅 1440 と 375 で開け、「この状態はまだありません」が出ず、棒の箱が見え、横溢れ 0", async ({
    page,
  }) => {
    for (const width of [1440, 375]) {
      await page.setViewportSize({ width, height: 900 });
      for (const id of STATES) {
        expect((await page.goto(MOCK(id)))?.status(), id).toBe(200);
        await expect(page.locator(`[data-mock="${id}"]`), id).toBeVisible();
        await expect(page.getByText("この状態はまだありません", { exact: false }), id).toHaveCount(0);
        await expect(page.locator(".k-page-loading-body, .k-ub-setting .k-skel-bar").first(), id).toBeVisible();
        expect(await overflowX(page), `${id} 幅 ${width}`).toBeLessThanOrEqual(0);
      }
    }
  });

  test("K1406-UI-013 カレンダーの読み込み中：下絵 v104-pages-calendar と本番（チケットの口を待つ間）で、道具の帯のボタンの字・表の数・棒の箱と行の数が同じ", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(MOCK("v104-pages-calendar"));
    await expect(loadingBody(page)).toBeVisible();
    const drawn = await calendarShape(page);
    await mockMine(page);
    await holdApi(page, LIST_RE);
    await openList(page, `/tickets?view=calendar&scope=${SALES}`);
    await expect(calTools(page)).toBeVisible();
    await expect(loadingBody(page)).toBeVisible();
    expect(await calendarShape(page)).toEqual(drawn);
  });

  test("K1406-UI-014 やったことの読み込み中：下絵 v104-pages-ai-done と本番の /ai/done（頁がやったことの口を呼び、答えを待つ間）で、札の字・押された札・期間のボタンの字・棒の箱の数が同じ", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(MOCK("v104-pages-ai-done"));
    await expect(loadingBody(page)).toBeVisible();
    const drawn = await doneShape(page);
    await mockDone(page);
    const act = await holdApi(page, /\/api\/v1\/clones\/me\/activity/);
    await openRoomLoading(page);
    // 頁（RoomDoneView）がやったことの口を呼んだ後の形を比べる（app/(work)/ai/done の待ちの形＝引数なしの DoneLoading と比べない）
    await expect.poll(() => act.count()).toBeGreaterThan(0);
    expect(await doneShape(page)).toEqual(drawn);
  });
});

/** /ai/done を開き、やったことの棒が出るまで待つ（room-mock の openRoom は答えの後まで待つので使わない） */
async function openRoomLoading(page: Page): Promise<void> {
  await page.goto("/ai/done");
  await expect(page.getByRole("heading", { level: 1, name: "高本のAI", exact: true })).toBeVisible();
  await expect(loadingBody(page)).toBeVisible();
}
