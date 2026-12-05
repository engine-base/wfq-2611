// K-1455「属性の値をその場で直す（R15・answer=995d11b3a16a）」の画面の試験（実 Chrome・実装より先に積む）。
//   正の絵：/dev/mock/v104-notion の v104-notion-prop-stage（状態を押して開いた＝KSelect の色の札の一覧）・v104-notion-prop-due（期限を押して開いた＝DateField）。代表は両方を OK（PM の決め・2026-12-02）。
//   状態＝属性の「状態」の行の選ぶ欄 KSelect（combobox「状態」・K-1435）。選んだ後の動きは段ごとに今のまま：未着手・作業中は updateTicket の段の組を 1 回／保留は今の小窓「保留にします」／
//     完了（作業中のときだけ押せる）は F5 の完了の流れの小窓「完了にする」／完了の段で作業中を選ぶと開き直す。前のメニューの訳の字（理由を書く・確かめて完了にする…）は、選んだ後に開く小窓が受ける／
//   優先度＝K-1427 のマスタの顔（理由が要る段は理由の小窓）／
//   期限＝日付の欄 DateField（K-1436・今日より前は選べない）で日を選ぶと、口は呼ばずに今の「期限を変える」の小窓がその日を選んだ形で開き、理由を書いて送る（理由が必須の決まりは変えない・D-151.11）／
//   開始日＝選べば送る（理由は要らない・なくせる）／担当者＝直に書き換えない（D-148.3・D-128.202：今の段 9 の入口の小窓のまま）。
//   口は網の手前で差し替える（tests/k/notion-detail-mock.ts・優先度のマスタは tests/k/priorities-mock.ts）。選ぶ欄の道具は K-1435 の tests/_lib/kselect.ts。
//   テストはチケットを作る人が書き、実装する人は変えない（D-128.125）
import { expect, test, type Locator, type Page } from "@playwright/test";
import { errorText } from "../../components/k/error-of";
import { expectDisabled } from "../_lib/hydrated";
import { kList, kPick } from "../_lib/kselect";
import { mockPriorities } from "./priorities-mock";
import { mockList } from "./list-mock";
import { expectPeek, peek } from "./peek-kit";
import { ME, err, mockNotion, ok, openNotion, propValue, props, ticketPart } from "./notion-detail-mock";

const JST = 9 * 3_600_000;
const todayJst = (): string => new Date(Date.now() + JST).toISOString().slice(0, 10);
const addDays = (ymd: string, n: number): string =>
  new Date(Date.parse(`${ymd}T00:00:00Z`) + n * 86_400_000).toISOString().slice(0, 10);
/** ymd の次の月の 15 日 */
const next15 = (ymd: string): string => {
  const [y, m] = ymd.split("-").map(Number) as [number, number];
  const ny = m === 12 ? y + 1 : y;
  const nm = m === 12 ? 1 : m + 1;
  return `${ny}-${String(nm).padStart(2, "0")}-15`;
};
const md = (ymd: string): string => `${ymd.slice(5, 7)}/${ymd.slice(8, 10)}`;
const combo = (scope: Page | Locator, name: string) => props(scope).getByRole("combobox", { name, exact: true });
/** 属性の「状態」の行の選ぶ欄（KSelect・combobox「状態」） */
const stageBox = (scope: Page | Locator) => combo(scope, "状態");
const option = (page: Page, name: string) => kList(page).getByRole("option", { name, exact: true });
/** 選ぶ欄を開いて、項目の名前を上から並べる（開いたまま返す） */
async function openStage(page: Page): Promise<string[]> {
  await stageBox(page).click();
  await expect(kList(page)).toBeVisible();
  return (await kList(page).getByRole("option").allInnerTexts()).map((s) => s.trim());
}
/** 日付の欄（DateField の引き金） */
const dateBox = (scope: Page | Locator, row: "期限" | "開始日") =>
  propValue(scope, row).locator(".k-datefield-trigger");
const calOf = (page: Page, row: "期限" | "開始日") => page.getByRole("dialog", { name: `${row}を選ぶ` });
/** 今の「期限を変える」の小窓 */
const duePop = (page: Page) => page.getByRole("dialog", { name: "期限を変える", exact: true });
/** 日付の欄を開いて、次の月の 15 日を押す */
async function pickNext15(scope: Page | Locator, page: Page, row: "期限" | "開始日"): Promise<void> {
  await dateBox(scope, row).click();
  const cal = calOf(page, row);
  await cal.getByRole("button", { name: "次の月" }).click();
  await cal.getByRole("group", { name: "カレンダー" }).locator(".k-datefield-day").filter({ hasText: /^15$/ }).click();
  await expect(cal).toHaveCount(0);
}

test("K1455-UI-001 状態（書ける人・未着手）：属性の「状態」は選ぶ欄（combobox「状態」）で「未着手」。開くと 未着手（選んだ印）・作業中・保留・完了（押せない）。作業中を選ぶと updateTicket に { stage_key: doing } を 1 回送り、詳細を読み直して欄が「作業中」", async ({
  page,
}) => {
  const m = await mockNotion(page);
  await openNotion(page, 1440);
  await expect(stageBox(page)).toContainText("未着手");
  expect(await openStage(page)).toEqual(["未着手", "作業中", "保留", "完了"]);
  await expect(option(page, "未着手")).toHaveAttribute("aria-selected", "true");
  await expect(option(page, "完了")).toHaveAttribute("aria-disabled", "true");
  await option(page, "作業中").click();
  await expect(kList(page)).toBeHidden();
  await expect.poll(() => m.patches).toEqual([{ stage_key: "doing" }]);
  await expect.poll(() => m.reads).toBe(2);
  await expect(stageBox(page)).toContainText("作業中");
});

test("K1455-UI-002 二度押し：答えが来るまで状態の欄は押せず（disabled）、口は 1 回。答えの後に押せる形に戻る", async ({
  page,
}) => {
  const m = await mockNotion(page);
  await openNotion(page, 1440);
  const open = m.hold();
  await kPick(page, stageBox(page), "作業中");
  await expect.poll(() => m.patches.length).toBe(1);
  await expectDisabled(stageBox(page));
  open();
  await expect(stageBox(page)).toBeEnabled();
  // 落ち着いた後（欄が戻り・網が静まった後）にもう一度見る（答えの後の 2 回目なら落ちる・読むのは K-1379 の決まりで poll）
  await expect(stageBox(page)).toContainText("作業中");
  await page.waitForLoadState("networkidle");
  await expect.poll(() => m.patches.length).toBe(1);
});

test("K1455-UI-003 保留を選ぶ：口は呼ばずに今の小窓「保留にします」が開き、欄は「未着手」のまま。理由と再開の条件を書いて送ると { stage_key: hold, hold_reason, resume_condition } を 1 回", async ({
  page,
}) => {
  const m = await mockNotion(page);
  await openNotion(page, 1440);
  await kPick(page, stageBox(page), "保留");
  const dlg = page.getByRole("dialog", { name: "保留にします" });
  await expect(dlg).toBeVisible();
  expect(m.patches).toEqual([]);
  // 保留の小窓は modal で、開いている間は背の頁が読み上げの木から外れる（role では当たらない）。同じ「状態」の行の選ぶ欄を data-prop と role の属性で当てる
  await expect(page.locator('section.k-props .k-prop-row[data-prop="stage"] [role="combobox"]')).toContainText("未着手");
  // 今の HoldDialog は「保留の理由」が TextArea・「再開の条件」が TextField（k395 と同じ当て方）
  await dlg.getByRole("textbox", { name: /保留の理由/ }).fill("先方の返事待ち");
  await dlg.getByRole("textbox", { name: /再開の条件/ }).fill("返事が来たら");
  await dlg.getByRole("button", { name: "保留にする" }).click();
  await expect
    .poll(() => m.patches)
    .toEqual([{ stage_key: "hold", hold_reason: "先方の返事待ち", resume_condition: "返事が来たら" }]);
});

test("K1455-UI-020 作業中で「完了」を選ぶ（完了にできる人）：updateTicket は呼ばず、F5 の完了の流れの小窓「完了にする」が開く。Esc で閉じると口は 0 回・欄は「作業中」のまま", async ({
  page,
}) => {
  const m = await mockNotion(page, {
    t: {
      stage: { key: "doing", name: "作業中" },
      can: { delegate: false, complete: true, progress: true, actual: true, due: true },
    },
  });
  await openNotion(page, 1440);
  await openStage(page);
  await expect(option(page, "完了")).not.toHaveAttribute("aria-disabled", "true");
  await option(page, "完了").click();
  const dlg = page.getByRole("dialog", { name: "完了にする" });
  await expect(dlg).toBeVisible();
  expect(m.patches).toEqual([]);
  await page.keyboard.press("Escape");
  await expect(dlg).toHaveCount(0);
  await expect(stageBox(page)).toContainText("作業中");
  expect(m.patches).toEqual([]);
});

test("K1455-UI-021 完了の段：開くと 完了（選んだ印）・作業中 の 2 つだけ。作業中を選ぶと開き直して { stage_key: doing } を 1 回", async ({
  page,
}) => {
  const m = await mockNotion(page, { t: { stage: { key: "done", name: "完了" } } });
  await openNotion(page, 1440);
  expect(await openStage(page)).toEqual(["完了", "作業中"]);
  await expect(option(page, "完了")).toHaveAttribute("aria-selected", "true");
  await option(page, "作業中").click();
  await expect.poll(() => m.patches).toEqual([{ stage_key: "doing" }]);
});

test("K1455-UI-004 仕組みの段（承認待ち）：状態は選ぶ欄でなく鍵の印の字の札（title は訳）。口は呼ばない", async ({
  page,
}) => {
  const m = await mockNotion(page, { t: { stage: { key: "awaiting_approval", name: "承認待ち" } } });
  await openNotion(page, 1440);
  await expect(stageBox(page)).toHaveCount(0);
  await expect(propValue(page, "状態").locator(".k-prog-stage-locked")).toHaveAttribute(
    "title",
    "AI が動いている間と承認待ちの間は、状態を変えられません",
  );
  await propValue(page, "状態").click();
  expect(m.patches).toEqual([]);
});

test("K1455-UI-017 書けない人（can.progress・can.actual・can.due が偽）：状態・優先度は選ぶ欄でなく字（未着手・中）。押しても口は呼ばない", async ({
  page,
}) => {
  const m = await mockNotion(page, {
    t: { can: { delegate: false, complete: false, progress: false, actual: false, due: false } },
  });
  await mockPriorities(page);
  await openNotion(page, 1440);
  await expect(stageBox(page)).toHaveCount(0);
  await expect(combo(page, "優先度")).toHaveCount(0);
  await expect(propValue(page, "状態")).toContainText("未着手");
  await expect(propValue(page, "優先度")).toContainText("中");
  await propValue(page, "状態").click();
  await propValue(page, "優先度").click();
  expect(m.patches).toEqual([]);
});

test("K1455-UI-005 状態の口が 409（E-CONF-030・ほかの人が AI に任せた）で断る：帯の入れ物の知らせ（role=alert）に正本の文が出て、詳細を読み直す", async ({
  page,
}) => {
  const m = await mockNotion(page);
  m.reply = () => err(409, "E-CONF-030");
  await openNotion(page, 1440);
  await kPick(page, stageBox(page), "作業中");
  await expect(page.locator('.k-detail-bands [role="alert"]')).toHaveText(
    "AI が動いている間と承認待ちの間は、状態を変えられません",
  );
  await expect.poll(() => m.reads).toBe(2);
});

test("K1455-UI-006 優先度：マスタの並びの顔（高・中・低）で選ぶ。理由の要らない「低」を選ぶと { priority: low } だけを送る（priority_reason を送らない）", async ({
  page,
}) => {
  const m = await mockNotion(page);
  await mockPriorities(page);
  await openNotion(page, 1440);
  await combo(page, "優先度").click();
  await expect(kList(page)).toBeVisible();
  const names = (await kList(page).getByRole("option").allInnerTexts()).map((s) => s.trim());
  expect(names).toEqual(["高", "中", "低"]);
  await option(page, "低").click();
  await expect.poll(() => m.patches).toEqual([{ priority: "low" }]);
  await expect(combo(page, "優先度")).toContainText("低");
});

test("K1455-UI-007 理由の要る「高」：口は呼ばずに小窓「高にする理由」が開き、理由が空（空白だけ）の間は「高にする」を押せない。書いて押すと { priority: high, priority_reason } を 1 回", async ({
  page,
}) => {
  const m = await mockNotion(page);
  await mockPriorities(page);
  await openNotion(page, 1440);
  await kPick(page, combo(page, "優先度"), "高");
  const dlg = page.getByRole("dialog", { name: "高にする理由" });
  await expect(dlg).toBeVisible();
  const go = dlg.getByRole("button", { name: "高にする" });
  await dlg.locator("textarea").fill("　 ");
  await expectDisabled(go);
  await dlg.locator("textarea").fill("先方の締めが早まった");
  await go.click();
  await expect.poll(() => m.patches).toEqual([{ priority: "high", priority_reason: "先方の締めが早まった" }]);
});

test("K1455-UI-008 理由の小窓を「やめる」か Esc で閉じる：口は呼ばず、優先度は「中」のまま", async ({ page }) => {
  const m = await mockNotion(page);
  await mockPriorities(page);
  await openNotion(page, 1440);
  for (const close of ["button", "esc"] as const) {
    await kPick(page, combo(page, "優先度"), "高");
    const dlg = page.getByRole("dialog", { name: "高にする理由" });
    await expect(dlg).toBeVisible();
    if (close === "button") await dlg.getByRole("button", { name: "やめる" }).click();
    else await page.keyboard.press("Escape");
    await expect(dlg).toHaveCount(0);
    await expect(combo(page, "優先度")).toContainText("中");
  }
  expect(m.patches).toEqual([]);
});

test("K1455-UI-009 優先度の口が 403：知らせ「この操作をする権限がありません…」が出て、値は「中」に戻る", async ({
  page,
}) => {
  const m = await mockNotion(page);
  await mockPriorities(page);
  m.reply = () => err(403, "FORBIDDEN");
  await openNotion(page, 1440);
  await kPick(page, combo(page, "優先度"), "低");
  await expect(page.getByText(/この操作をする権限がありません/)).toBeVisible();
  await expect(combo(page, "優先度")).toContainText("中");
});

test("K1455-UI-010 期限：属性の「期限」は日付の欄（DateField）。次の月の 15 日を選ぶと欄は閉じ、口は呼ばずに今の小窓「期限を変える」がその日を選んだ形（「MM/DD にする」）で開く。理由を書いて送ると { due_on, due_reason, expected_due_on } を 1 回", async ({
  page,
}) => {
  const due = addDays(todayJst(), 3);
  const m = await mockNotion(page, { t: { ticket: { ...ticketPart().ticket, due_on: due } } });
  await openNotion(page, 1440);
  const to = next15(due);
  await expect(dateBox(page, "期限")).toContainText(md(due));
  await pickNext15(page, page, "期限");
  const pop = duePop(page);
  await expect(pop).toBeVisible();
  expect(m.patches).toEqual([]);
  await pop.locator("textarea[name='due-reason']").fill("先方の都合で延ばす");
  await pop.getByRole("button", { name: `${md(to)} にする` }).click();
  await expect.poll(() => m.patches).toEqual([{ due_on: to, due_reason: "先方の都合で延ばす", expected_due_on: due }]);
});

test("K1455-UI-011 期限：日を選んで開いた小窓を Esc で閉じると口は呼ばず、期限の値は元の日のまま・焦点は日付の欄に戻る", async ({
  page,
}) => {
  const due = addDays(todayJst(), 3);
  const m = await mockNotion(page, { t: { ticket: { ...ticketPart().ticket, due_on: due } } });
  await openNotion(page, 1440);
  await pickNext15(page, page, "期限");
  const pop = duePop(page);
  await expect(pop).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(pop).toHaveCount(0);
  await expect(dateBox(page, "期限")).toBeFocused();
  await expect(dateBox(page, "期限")).toContainText(md(due));
  expect(m.patches).toEqual([]);
});

test("K1455-UI-022 過ぎた期限（今日の 3 日前）：行に炎「期限切れ」と「3 日過ぎ」。日付の欄を開くと今の期限の日は押せない（aria-disabled）。早見の「今日」を押すと小窓が「今日の MM/DD にする」で開き、理由を書いて送ると { due_on: 今日, due_reason, expected_due_on: 今の期限 } を 1 回", async ({
  page,
}) => {
  const today = todayJst();
  const due = addDays(today, -3);
  const m = await mockNotion(page, { t: { ticket: { ...ticketPart().ticket, due_on: due } } });
  await openNotion(page, 1440);
  await expect(propValue(page, "期限").getByRole("img", { name: "期限切れ", exact: true })).toBeVisible();
  await expect(propValue(page, "期限")).toContainText("3 日過ぎ");
  await dateBox(page, "期限").click();
  const cal = calOf(page, "期限");
  await expect(cal.locator('.k-datefield-day[aria-pressed="true"]')).toHaveAttribute("aria-disabled", "true");
  await cal.getByRole("group", { name: "すぐ決める" }).getByRole("button", { name: /^今日/ }).click();
  const pop = duePop(page);
  await expect(pop).toBeVisible();
  await pop.locator("textarea[name='due-reason']").fill("今日で締める");
  await pop.getByRole("button", { name: `${md(today)} にする` }).click();
  await expect.poll(() => m.patches).toEqual([{ due_on: today, due_reason: "今日で締める", expected_due_on: due }]);
});

test("K1455-UI-023 期限：今の期限と同じ日を選ぶと日付の欄は閉じるだけで、小窓は開かず口も呼ばない", async ({
  page,
}) => {
  const due = addDays(todayJst(), 3);
  const m = await mockNotion(page, { t: { ticket: { ...ticketPart().ticket, due_on: due } } });
  await openNotion(page, 1440);
  await dateBox(page, "期限").click();
  const cal = calOf(page, "期限");
  await cal.locator('.k-datefield-day[aria-pressed="true"]').click();
  await expect(cal).toHaveCount(0);
  await expect(duePop(page)).toHaveCount(0);
  await expect(dateBox(page, "期限")).toContainText(md(due));
  expect(m.patches).toEqual([]);
});

test("K1455-UI-012 開始日：日を選ぶと理由なしで { start_on, expected_start_on } を 1 回送り、読み直した値が出る。「日付をなくす」は { start_on: null, expected_start_on }", async ({
  page,
}) => {
  const due = addDays(todayJst(), 60);
  const start = addDays(todayJst(), 1);
  const m = await mockNotion(page, { t: { ticket: { ...ticketPart().ticket, due_on: due, start_on: start } } });
  await openNotion(page, 1440);
  const to = next15(start);
  await pickNext15(page, page, "開始日");
  await expect.poll(() => m.patches).toEqual([{ start_on: to, expected_start_on: start }]);
  await expect(dateBox(page, "開始日")).toContainText(md(to));
  await dateBox(page, "開始日").click();
  await calOf(page, "開始日").getByRole("button", { name: "日付をなくす" }).click();
  await expect.poll(() => m.patches.length).toBe(2);
  await expect.poll(() => m.patches[1]).toEqual({ start_on: null, expected_start_on: to });
});

test("K1455-UI-013 開始日の口が 422 E-VAL-028（期限より後）：開始日の欄の下に正本の文が出て、値は元の日に戻る", async ({
  page,
}) => {
  const start = addDays(todayJst(), 1);
  const m = await mockNotion(page, {
    t: { ticket: { ...ticketPart().ticket, due_on: addDays(todayJst(), 60), start_on: start } },
  });
  m.reply = () => err(422, "E-VAL-028", [{ field: "start_on", message: "開始は期限より前の日にしてください" }]);
  await openNotion(page, 1440);
  await pickNext15(page, page, "開始日");
  await expect(propValue(page, "開始日").locator(".k-err")).toHaveText(errorText("E-VAL-028").entry.message);
  await expect(dateBox(page, "開始日")).toContainText(md(start));
});

test("K1455-UI-014 期限・開始日を変えられない人（can.due が偽）：期限と開始日の日付の欄は出ず字だけ。押しても小窓は開かず口を呼ばない", async ({
  page,
}) => {
  const m = await mockNotion(page, {
    t: { can: { delegate: false, complete: false, progress: true, actual: true, due: false } },
  });
  await openNotion(page, 1440);
  await expect(dateBox(page, "期限")).toHaveCount(0);
  await expect(propValue(page, "期限")).toContainText("12/01");
  await expect(dateBox(page, "開始日")).toHaveCount(0);
  await propValue(page, "期限").click();
  await expect(calOf(page, "期限")).toHaveCount(0);
  await expect(duePop(page)).toHaveCount(0);
  expect(m.patches).toEqual([]);
});

test("K1455-UI-015 担当者：直に書き換える選ぶ欄は無い（combobox「担当者」が無い）。担当者本人には「担当者 高本（担当者を変える）」の入口があり、押すと段 9 の渡す小窓が開く。updateTicket に担当者を送らない", async ({
  page,
}) => {
  const m = await mockNotion(page, { t: { handover_kinds: ["pass"], assignee: { id: ME, display_name: "高本" } } });
  await openNotion(page, 1440);
  await expect(combo(page, "担当者")).toHaveCount(0);
  await propValue(page, "担当者").getByRole("button", { name: "担当者 高本（担当者を変える）" }).click();
  await expect(page.getByRole("dialog").first()).toBeVisible();
  expect(m.patches.filter((b) => "assignee_member_id" in b)).toEqual([]);
});

/** 一覧から ① を開いた窓の詳細の答え（一覧の道具の詳細の答えには段の鍵と can が無いので、この試験の詳細の口だけ答えを替える・後に付けた物が先に当たる） */
async function routePeekDetail(page: Page, sent: unknown[], due?: string): Promise<void> {
  await page.route(/\/api\/v1\/tickets\/[^/?]+$/, async (route, req) => {
    const id = new URL(req.url()).pathname.split("/").pop() ?? "";
    if (req.method() === "PATCH") {
      sent.push(req.postDataJSON());
      return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(ok({}).body) });
    }
    if (req.method() !== "GET") return route.fallback();
    const t = ticketPart();
    const n = Number(id.slice(-12));
    const body = ok({
      ...t,
      ticket: { ...t.ticket, id, number: `EG-${100 + n}`, title: `チケット ${n}`, ...(due ? { due_on: due } : {}) },
      sections: [],
    }).body;
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) });
  });
}
async function openPeek(page: Page): Promise<Locator> {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/tickets?view=all&sort=-due_on");
  await page.getByRole("link", { name: "EG-101" }).first().click();
  await expectPeek(page, "side");
  return peek(page);
}

test("K1455-UI-016 右の窓の中でも同じ欄で直せる：一覧から ① を開き、窓の属性の「状態」の選ぶ欄で作業中にすると updateTicket に { stage_key: doing } を 1 回", async ({
  page,
}) => {
  await mockList(page);
  const sent: unknown[] = [];
  await routePeekDetail(page, sent);
  const w = await openPeek(page);
  await kPick(page, stageBox(w), "作業中");
  await expect.poll(() => sent).toEqual([{ stage_key: "doing" }]);
});

test("K1455-UI-019 右の窓の中でも期限と優先度を直せる：窓の属性の「期限」の日付の欄で日を選ぶと今の小窓「期限を変える」が開く（Esc で閉じて口は 0）。優先度は選ぶ欄（窓でもマスタを詳細と同時に読む・K-1427）", async ({
  page,
}) => {
  await mockList(page);
  await mockPriorities(page);
  const sent: unknown[] = [];
  await routePeekDetail(page, sent, addDays(todayJst(), 3));
  const w = await openPeek(page);
  await pickNext15(w, page, "期限");
  await expect(duePop(page)).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(duePop(page)).toHaveCount(0);
  await expect(combo(w, "優先度")).toBeVisible();
  expect(sent).toEqual([]);
});

const DOWN = { status: 503, body: { error: "unavailable", code: "E-PAGE-003" } };
// 読めない間の答えは十分な数を積む（決めは自動で読み直さない＝K-1427 の retry: false で 1 回だが、読み直しが数を超えても既定の 200 が返って欄が押せる形にならないように）
const DOWNS = Array.from({ length: 10 }, () => DOWN);

test("K1455-UI-025 優先度のマスタを読んでいる間・読めない（503）間：combobox「優先度」は押せない形（disabled）で開かず口 0。顔は K-1427 の詳細の決め（既定の 3 段の key mid は既定の名前「中」と顔・会社が足した key は空で「高・中・低」の字を出さない）。読み中の答えが来れば押せ、開くと 高・中・低", async ({
  page,
}) => {
  for (const [key, want] of [
    ["mid", "中"],
    ["p-top", null],
  ] as const) {
    // 優先度の口の差し替えは mockNotion の後に足す（後に足した route が先に当たる・mockDetail の受け皿は知らない道を 404 で取る）
    const m = await mockNotion(page, { t: { ticket: { ...ticketPart().ticket, priority: key } } });
    const mk = await mockPriorities(page);
    mk.script("list", ...DOWNS);
    await openNotion(page, 1440);
    const box = combo(page, "優先度");
    await expectDisabled(box);
    if (want) await expect(box.locator(".k-face", { hasText: want })).toBeVisible();
    else {
      await expect(box.locator(".k-face")).toHaveCount(0);
      await expect(box).not.toContainText(/高|中|低/);
    }
    await box.click({ force: true });
    await expect(kList(page)).toHaveCount(0);
    expect(m.patches).toEqual([]);
    await page.unrouteAll({ behavior: "ignoreErrors" });
  }
  // 読み中（答えを止めた間）
  await mockNotion(page);
  const mk = await mockPriorities(page);
  const open = mk.hold("list");
  await openNotion(page, 1440);
  const box = combo(page, "優先度");
  await expectDisabled(box);
  await expect(box).toContainText("中");
  open();
  await expect(box).toBeEnabled();
  await box.click();
  await expect(kList(page)).toBeVisible();
  expect((await kList(page).getByRole("option").allInnerTexts()).map((x) => x.trim())).toEqual(["高", "中", "低"]);
});

test("K1455-UI-026 会社が足した段（鍵が null）：欄の字は今の段の名前。開くと 今の段（先頭・選んだ印）・未着手・作業中・保留・完了（押せない）。作業中を選ぶと { stage_key: doing } を 1 回", async ({
  page,
}) => {
  const m = await mockNotion(page, { t: { stage: { key: null, name: "先方確認" } } });
  await openNotion(page, 1440);
  await expect(stageBox(page)).toContainText("先方確認");
  expect(await openStage(page)).toEqual(["先方確認", "未着手", "作業中", "保留", "完了"]);
  await expect(option(page, "先方確認")).toHaveAttribute("aria-selected", "true");
  await expect(option(page, "完了")).toHaveAttribute("aria-disabled", "true");
  await option(page, "作業中").click();
  await expect.poll(() => m.patches).toEqual([{ stage_key: "doing" }]);
});

test("K1455-UI-027 今の段と同じ項目（未着手で「未着手」）を選ぶ：一覧は閉じ、口は呼ばず詳細も読み直さない・欄は「未着手」のまま", async ({
  page,
}) => {
  const m = await mockNotion(page);
  await openNotion(page, 1440);
  await kPick(page, stageBox(page), "未着手");
  await page.waitForLoadState("networkidle");
  expect(m.patches).toEqual([]);
  await expect.poll(() => m.reads).toBe(1);
  await expect(stageBox(page)).toContainText("未着手");
});

test("K1455-UI-028 今の段が保留：欄の字は「保留」。開くと 未着手・作業中・保留（選んだ印）・完了（押せない）", async ({
  page,
}) => {
  await mockNotion(page, { t: { stage: { key: "hold", name: "保留" } } });
  await openNotion(page, 1440);
  await expect(stageBox(page)).toContainText("保留");
  expect(await openStage(page)).toEqual(["未着手", "作業中", "保留", "完了"]);
  await expect(option(page, "保留")).toHaveAttribute("aria-selected", "true");
  await expect(option(page, "完了")).toHaveAttribute("aria-disabled", "true");
});

test("K1455-UI-029 優先度の口の断り（K-1424・answer=7089daddfb52 の F1）：404 E-PAGE-001（段が消された）・409 E-CONF-041（理由の必須にされた）・409 E-CONF-042（理由を書けない段）は欄なしで、知らせにその番号の正本の文が出て、優先度の欄の下に文は出ず値は「中」に戻る。503 は知らせに正本の文（E-PAGE-003）", async ({
  page,
}) => {
  // マスタで決まる断りは体が {error, code} だけ（欄・details なし）。画面は番号で振り分け、欄を決めない（K-1427 の作る面の「赤い箱に番号」と同じ決め）
  const cases = [
    { status: 404, code: "E-PAGE-001", body: { error: "not_found", code: "E-PAGE-001" } },
    { status: 409, code: "E-CONF-041", body: { error: "conflict", code: "E-CONF-041" } },
    { status: 409, code: "E-CONF-042", body: { error: "conflict", code: "E-CONF-042" } },
    { status: 503, code: "E-PAGE-003", body: err(503, "E-PAGE-003").body },
  ];
  for (const c of cases) {
    const m = await mockNotion(page);
    await mockPriorities(page);
    m.reply = () => ({ status: c.status, body: c.body });
    await openNotion(page, 1440);
    await kPick(page, combo(page, "優先度"), "低");
    await expect(page.getByText(errorText(c.code).entry.message)).toBeVisible();
    if (c.status !== 503) {
      await expect(propValue(page, "優先度").locator(".k-err"), c.code).toHaveCount(0);
      await expect(combo(page, "優先度"), c.code).toContainText("中");
    }
    await page.unrouteAll({ behavior: "ignoreErrors" });
  }
});

test("K1455-UI-030 開始日の口の断り：403 は知らせ「この操作をする権限がありません…」・E-VAL-028 でない 422 は開始日の欄の下に正本の文（E-FLD-003）。どちらも値は元の日", async ({
  page,
}) => {
  const start = addDays(todayJst(), 1);
  for (const r of [err(403, "FORBIDDEN"), err(422, "E-VAL-012", [{ field: "start_on", message: "bad" }])]) {
    const m = await mockNotion(page, {
      t: { ticket: { ...ticketPart().ticket, due_on: addDays(todayJst(), 60), start_on: start } },
    });
    m.reply = () => r;
    await openNotion(page, 1440);
    await pickNext15(page, page, "開始日");
    if (r.status === 403) await expect(page.getByText(/この操作をする権限がありません/)).toBeVisible();
    else await expect(propValue(page, "開始日").locator(".k-err")).toHaveText(errorText("E-FLD-003").entry.message);
    await expect(dateBox(page, "開始日")).toContainText(md(start));
    await page.unrouteAll({ behavior: "ignoreErrors" });
  }
});

/** 頁の横の溢れ（document の scrollWidth − clientWidth・0 なら溢れていない） */
const overflowX = (page: Page): Promise<number> =>
  page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);

for (const width of [375, 768, 1440]) {
  test(`K1455-UI-024 幅 ${width}：状態の選ぶ欄・優先度の選ぶ欄・期限の日付の欄と選んだ日で開いた小窓「期限を変える」を開いた間も、頁は横に溢れない（scrollWidth − clientWidth が 0）`, async ({
    page,
  }) => {
    const due = addDays(todayJst(), 3);
    const m = await mockNotion(page, { t: { ticket: { ...ticketPart().ticket, due_on: due } } });
    await mockPriorities(page);
    await openNotion(page, width);
    expect(await overflowX(page), "開いた形").toBe(0);
    await openStage(page);
    expect(await overflowX(page), "状態の一覧").toBe(0);
    await page.keyboard.press("Escape");
    await expect(kList(page)).toBeHidden();
    await combo(page, "優先度").click();
    await expect(kList(page)).toBeVisible();
    expect(await overflowX(page), "優先度の一覧").toBe(0);
    await page.keyboard.press("Escape");
    await expect(kList(page)).toBeHidden();
    await dateBox(page, "期限").click();
    await expect(calOf(page, "期限")).toBeVisible();
    expect(await overflowX(page), "期限の暦").toBe(0);
    await page.keyboard.press("Escape");
    await expect(calOf(page, "期限")).toHaveCount(0);
    await pickNext15(page, page, "期限");
    await expect(duePop(page)).toBeVisible();
    expect(await overflowX(page), "期限を変える小窓").toBe(0);
    await page.keyboard.press("Escape");
    await expect(duePop(page)).toHaveCount(0);
    expect(m.patches).toEqual([]);
  });
}
