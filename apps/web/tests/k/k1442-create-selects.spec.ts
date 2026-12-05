// v1.0.4 K-1442（R3）「作る面の選ぶ欄（グループ・種別・状態・担当者・節目）を色の札の共通の選ぶ欄 KSelect にする」の画面の試験（実 Chrome・実装より先に積む）。
//   決め D-128.190・D-128.191・D-128.198（状態はマスタから・K-1488）・D-128.199（節目は会社の節目から・CS-H の K-1490・K-1492）。正の絵は /dev/mock/v104-controls/create・create-group-open・create-kind-open・create-stage-open・create-assignee-open・
//   create-milestone-open・create-errors（写し .ticket-flow/out/v1.0.4/controls/shots/create*）。優先度の欄は K-1427 の受け持ち（ここでは見ない）。
//   口は create-mock.ts の mockCreate と v104-create-kit.ts の下絵の選択肢で網の手前で差し替える。作り物の口の記録は expect.poll で待つ。
//   選ぶ欄の操作は tests/_lib/kselect.ts（K-1435）。固定の待ちは使わない。テストはチケットを作る人が書き、実装する人は変えない（D-128.125）
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test, type Page } from "@playwright/test";
import { kList, kOptions, kPick } from "../_lib/kselect";
import { expectArrived } from "../_lib/arrive";
import { draftRow, form, loaded, mockCreate, openCreate, openDraft } from "./create-mock";
import { MATCH_WIDTHS, matchMock } from "./stage2-match";
import {
  CREATE_PAIRS,
  ISSUE,
  MILESTONES,
  MILESTONE_PAIRS,
  STAGES,
  PEOPLE,
  SCOPE,
  SCOPE_JD,
  openV104Create,
  pick,
  pickDay,
  useV104Choices,
} from "./v104-create-kit";
import { expectDisabled } from "../_lib/hydrated";

const HERE = dirname(fileURLToPath(import.meta.url));
const F4 = join(HERE, "../../features/F4");
const D1 = "0193c5a0-0000-7000-8000-00000000e442";
const TONES = ["teal", "indigo", "lavender", "amber", "coral", "sage"];
const overflowX = (page: Page) =>
  page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
// 下絵の今日は 2026-12-02（水）。節目の期日（v104-create-kit.ts の MILESTONES：12/25・01/15・03/31）は下絵と同じ字の日付なので、
//   頁の時計を 2026-12-02 の日本時間の昼に止めて開く（K-1443 と同じ・K-1397 の DC1：まだ来ていない字の期限は時計を止めた頁で使う）。期限の「N 日後」もその日から数える
const NOON_JST = new Date("2026-12-02T03:00:00Z");
const jst = (days: number) => new Date(NOON_JST.getTime() + 9 * 3600_000 + days * 86400_000).toISOString().slice(0, 10);
test.beforeEach(async ({ page }) => {
  await page.clock.setFixedTime(NOON_JST);
});
const make = (page: Page) => page.getByRole("button", { name: "作る", exact: true });

/** 必須の欄（題名・担当者・期限）を埋める。グループと種別は開いたときの既定のまま */
async function fillMin(page: Page): Promise<void> {
  await form(page).getByRole("textbox", { name: "題名", exact: true }).fill("請求書を送る");
  await kPick(page, pick(page, "担当者"), /高本 聖斗/);
  await pickDay(page, "due_on", jst(3));
}

/** 下絵は担当者が本人・節目が「12 月の締め」で開く。本番の作る面はどちらも空で開くので、先に選んでそろえ、open の欄を開く */
async function together(page: Page, open?: string): Promise<void> {
  await kPick(page, pick(page, "担当者"), /高本 聖斗/);
  await kPick(page, pick(page, "節目"), /12 月の締め/);
  if (open) await pick(page, open).click();
}

/** 下絵の空の形（create-errors）：下書きから、グループ・種別・題名・担当者・期限が空の書きかけを開く */
const EMPTY_DRAFT = {
  title: "",
  scope_id: null,
  kind_id: null,
  priority: "mid",
  notify_member_ids: [],
  fields: {},
  specs: [],
};

for (const [id, drive] of [
  ["create", async (p: Page) => together(p)],
  ["create-group-open", async (p: Page) => together(p, "グループ")],
  ["create-kind-open", async (p: Page) => together(p, "種別")],
  ["create-stage-open", async (p: Page) => together(p, "状態")],
  ["create-assignee-open", async (p: Page) => together(p, "担当者")],
  ["create-milestone-open", async (p: Page) => together(p, "節目")],
  // 節目が 0 件の会社（下の drive の前に openV104Create の milestones を空で開く）：担当者を本人にして節目の欄を開く
  [
    "create-milestone-empty",
    async (p: Page) => {
      await kPick(p, pick(p, "担当者"), /高本 聖斗/);
      await pick(p, "節目").click();
    },
  ],
  ["create-errors", async (p: Page) => make(p).click()],
] as const) {
  for (const w of MATCH_WIDTHS) {
    test(`K1442-UI-001 ${id} 幅 ${w}：作る面の選ぶ欄（グループの顔・人の顔・節目の顔・種別と状態の色の札・開いた一覧の行と字と札・選んだ行・探す欄・誤りの字と縁）が下絵と同じ（matchMock の bad が 0）`, async ({
      browser,
    }) => {
      const { bad } = await matchMock(
        browser,
        id,
        w,
        async (page) => {
          await page.clock.setFixedTime(NOON_JST);
          if (id === "create-errors") {
            await mockCreate(page, { drafts: [draftRow(D1, EMPTY_DRAFT)] });
            await useV104Choices(page);
            await openDraft(page, D1, w);
            await expect(pick(page, "種別")).toBeVisible();
          } else await openV104Create(page, w, {}, 2, id === "create-milestone-empty" ? [] : MILESTONES);
          await page.evaluate(() => window.scrollTo(0, 0));
          await drive(page);
          if (id.endsWith("-open")) await expect(kList(page)).toBeVisible();
        },
        // 位置は比べない（作る面の上の段の並びが下絵と違う・v104-create-kit.ts）。日付の小窓の中は K-1443 が見る
        { pairs: [...CREATE_PAIRS, ...MILESTONE_PAIRS], base: "/dev/mock/v104-controls", blur: true },
      );
      expect(bad, bad.join("\n")).toEqual([]);
    });
  }
}

test("K1442-UI-002 グループが 2 つ：グループの欄は顔「営業」＋略号「EG」（色なしの札）、開くと 営業 EG・受託開発 JD の 2 行。受託開発を選んで作ると、作る口の scope_id は受託開発", async ({
  page,
}) => {
  const m = await openV104Create(page);
  await expect(pick(page, "グループ")).toContainText("営業");
  await expect(pick(page, "グループ").locator(".k-face-sub")).toHaveText("EG");
  expect((await kOptions(page, pick(page, "グループ"))).map((s) => s.replace(/\s+/g, " "))).toEqual([
    "営業 EG",
    "受託開発 JD",
  ]);
  await kPick(page, pick(page, "グループ"), /受託開発/);
  await expect(pick(page, "グループ").locator(".k-face-sub")).toHaveText("JD");
  await fillMin(page);
  await make(page).click();
  await expect.poll(() => m.creates[0]?.scope_id).toBe(SCOPE_JD);
});

test("K1442-UI-003 グループが 1 つ：グループの欄は出ない（前のまま）・種別の欄は出る。作る口の scope_id は営業", async ({
  page,
}) => {
  const m = await openV104Create(page, 1440, {}, 1);
  await expect(pick(page, "グループ")).toHaveCount(0);
  await expect(pick(page, "種別")).toBeVisible();
  await fillMin(page);
  await make(page).click();
  await expect.poll(() => m.creates[0]?.scope_id).toBe(SCOPE);
});

test("K1442-UI-004 種別：顔は種別の色の札（タスク teal・課題 warning・QA danger・会議 tertiary）。課題を選ぶと本文が課題のひな形（「起きていること」）に替わり、作る口の kind_id は課題", async ({
  page,
}) => {
  const m = await openV104Create(page);
  await expect(pick(page, "種別").locator(".k-chip")).toHaveAttribute("data-f7-tone", "teal");
  await pick(page, "種別").click();
  const tones = await kList(page)
    .locator(".k-kselect-item .k-chip")
    .evaluateAll((els) => els.map((e) => `${e.textContent?.trim()}:${e.getAttribute("data-f7-tone")}`));
  expect(tones).toEqual(["タスク:teal", "課題:warning", "QA:danger", "会議:tertiary"]);
  await kList(page).getByRole("option", { name: "課題", exact: true }).click();
  await expect(kList(page)).toBeHidden();
  await expect(pick(page, "種別").locator(".k-chip")).toHaveAttribute("data-f7-tone", "warning");
  await expect(page.getByRole("textbox", { name: "本文", exact: true })).toContainText("起きていること");
  await fillMin(page);
  await make(page).click();
  await expect.poll(() => m.creates[0]?.kind_id).toBe(ISSUE);
});

test("K1442-UI-005 担当者：開くと上に探す欄、7 人が人の色の丸（6 色のどれか）と名前で並び、本人は「自分」。「佐 藤」と打つと（空白は同じとみなす）佐藤 美咲の 1 行だけ。選ぶと欄に丸と名前", async ({
  page,
}) => {
  await openV104Create(page);
  await pick(page, "担当者").click();
  const list = kList(page);
  await expect(list).toBeVisible();
  await expect(list.getByRole("option")).toHaveCount(PEOPLE.length);
  const tones = await list
    .locator(".k-kselect-item .k-person-avatar")
    .evaluateAll((els) => els.map((e) => e.getAttribute("data-f7-tone") ?? ""));
  expect(tones).toHaveLength(PEOPLE.length);
  for (const t of tones) expect(TONES).toContain(t);
  await expect(list.getByRole("option", { name: /高本 聖斗/ })).toContainText("自分");
  await list.getByRole("combobox").fill("佐 藤");
  await expect(list.getByRole("option")).toHaveCount(1);
  await list.getByRole("option", { name: /佐藤 美咲/ }).click();
  await expect(list).toBeHidden();
  await expect(pick(page, "担当者")).toContainText("佐藤 美咲");
  await expect(pick(page, "担当者").locator(".k-person-avatar")).toHaveCount(1);
});

test("K1442-UI-006 「私が担当」：押すと担当者の欄が本人（高本 聖斗・丸つき）になり、作る口の assignee_member_id は本人", async ({
  page,
}) => {
  const m = await openV104Create(page);
  await form(page).getByRole("button", { name: "私が担当", exact: true }).click();
  await expect(pick(page, "担当者")).toContainText("高本 聖斗");
  await form(page).getByRole("textbox", { name: "題名", exact: true }).fill("請求書を送る");
  await pickDay(page, "due_on", jst(3));
  await make(page).click();
  await expect.poll(() => m.creates[0]?.assignee_member_id).toBe(PEOPLE[0].id);
});

test("K1442-UI-007 状態（下絵 create-stage-open）：会社の状態のマスタの 7 つ（本物の既定の並び：未着手・作業中・保留・確認中・承認待ち・実行中・完了）を色の札で並べ、既定はマスタの先頭（未着手）。作るときに選べない段（保留・確認中・承認待ち・実行中・完了）は押せない形（aria-disabled）。作業中を選んで作ると、作る口の stage_id は作業中の id（K-1488・送るのは人が選んだ段だけ。触らないときは UI-013）", async ({
  page,
}) => {
  const m = await openV104Create(page);
  await expect(pick(page, "状態").locator(".k-chip")).toHaveText("未着手");
  await pick(page, "状態").click();
  const rows = await kList(page)
    .getByRole("option")
    .evaluateAll((els) =>
      els.map((e) => `${e.textContent?.trim()}:${e.getAttribute("aria-disabled") === "true" ? "×" : "○"}`),
    );
  expect(rows).toEqual(["未着手:○", "作業中:○", "保留:×", "確認中:×", "承認待ち:×", "実行中:×", "完了:×"]);
  await kList(page).getByRole("option", { name: "完了", exact: true }).click({ force: true });
  await expect(kList(page)).toBeVisible();
  await kList(page).getByRole("option", { name: "作業中", exact: true }).click();
  await expect(kList(page)).toBeHidden();
  await expect(pick(page, "状態").locator(".k-chip")).toHaveText("作業中");
  await fillMin(page);
  await make(page).click();
  await expect.poll(() => m.creates[0]?.stage_id).toBe(STAGES[1].id);
});

test("K1442-UI-008 節目（下絵 create-milestone-open）：会社の節目 3 つが旗の印と期日（12/25・01/15・03/31）で並び、既定は空（「選ぶ」）。「保守契約の更新」を選ぶと欄に名前と期日、作る口の milestone_id はその id。選ばずに作ると milestone_id を送らない（K-1492）", async ({
  page,
}) => {
  const m = await openV104Create(page);
  await expect(pick(page, "節目")).toContainText("選ぶ");
  await pick(page, "節目").click();
  const rows = await kList(page)
    .getByRole("option")
    .evaluateAll((els) => els.map((e) => (e.textContent ?? "").replace(/\s+/g, "")));
  expect(rows).toEqual(["12月の締め12/25", "保守契約の更新01/15", "新年度の準備03/31"]);
  await expect(kList(page).locator(".k-kselect-item .lucide-flag")).toHaveCount(3);
  await kList(page)
    .getByRole("option", { name: /保守契約の更新/ })
    .click();
  await expect(kList(page)).toBeHidden();
  await expect(pick(page, "節目")).toContainText("保守契約の更新");
  await expect(pick(page, "節目")).toContainText("01/15");
  await fillMin(page);
  await make(page).click();
  await expect.poll(() => m.creates[0]?.milestone_id).toBe(MILESTONES[1].id);
});

test("K1442-UI-013 状態と節目に触らずに作る・会社に節目が 0 件：状態にも節目にも触らなければ、作る口の体に stage_id も milestone_id も無い（送るのは人が選んだ段と節目だけ・D-128.213）。節目が 0 件の会社（下絵 create-milestone-empty）では、節目の欄を開くと項目 0・空の知らせ「節目がありません」・一覧の足に「節目を作る」が出て、作るのは止まらない", async ({
  page,
}) => {
  const m = await openV104Create(page);
  await fillMin(page);
  await make(page).click();
  await expect
    .poll(() =>
      m.creates[0] ? Object.keys(m.creates[0]).filter((k) => k === "stage_id" || k === "milestone_id") : null,
    )
    .toEqual([]);
  await page.unrouteAll({ behavior: "ignoreErrors" });
  const m2 = await openV104Create(page, 1440, {}, 2, []);
  await pick(page, "節目").click();
  await expect(kList(page)).toBeVisible();
  await expect(kList(page).getByRole("option")).toHaveCount(0);
  await expect(kList(page).locator(".k-kselect-empty")).toHaveText("節目がありません");
  await expect(kList(page).getByRole("button", { name: "節目を作る", exact: true })).toBeVisible();
  await page.keyboard.press("Escape");
  await fillMin(page);
  await make(page).click();
  await expect.poll(() => m2.creates.length).toBe(1);
});

test("K1442-UI-017 節目の一覧の足の「節目を作る」：押すとチケットの設定の節目のタブ（/workspace/ticket-settings?tab=milestones・K-1493）へ移る。節目がある会社でも足に出る（下絵 create-milestone-open）", async ({
  page,
}) => {
  await openV104Create(page);
  await pick(page, "節目").click();
  await expect(kList(page).getByRole("option")).toHaveCount(3);
  await kList(page).getByRole("button", { name: "節目を作る", exact: true }).click();
  await expectArrived(page, /\/workspace\/ticket-settings\?tab=milestones$/);
});

test("K1442-UI-014 状態のマスタの口（listTicketStages）が 503：状態の欄は押せない形（ネイティブの disabled）・欄の下に「状態を読めませんでした」と「もう一度読む」。作る面はほかの欄が使え、そのまま作ると作る口の体に stage_id が無い（先頭の段で作る）。読み直しは UI-015 と同じ部品の「もう一度読む」", async ({
  page,
}) => {
  const m = await mockCreate(page);
  await useV104Choices(page);
  let reads = 0;
  await page.route(/\/api\/v1\/ticket_stages(\?|$)/, (r) => {
    reads += 1;
    return reads === 1
      ? r.fulfill({
          status: 503,
          contentType: "application/json",
          body: JSON.stringify({ error: "unavailable", code: "E-PAGE-003" }),
        })
      : r.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({ data: STAGES, meta: { limit: 50 } }),
        });
  });
  await openCreate(page);
  await loaded(page);
  // K-1460 の後の作る面の属性の行（data-prop）
  const row = form(page).locator('.k-prop-row[data-prop="stage"]');
  await expectDisabled(pick(page, "状態"));
  await expect(row).toContainText("状態を読めませんでした");
  await fillMin(page);
  await make(page).click();
  await expect.poll(() => (m.creates[0] ? Object.keys(m.creates[0]).includes("stage_id") : null)).toBe(false);
});

test("K1442-UI-015 節目の口（listTicketMilestones）が 503：節目の欄は押せない形・欄の下に「節目を読めませんでした」と「もう一度読む」。作る面は止まらない。「もう一度読む」を押すと口が 2 回目に呼ばれ、節目 3 つから選べる", async ({
  page,
}) => {
  await mockCreate(page);
  await useV104Choices(page);
  let reads = 0;
  await page.route(/\/api\/v1\/ticket_milestones(\?|$)/, (r) => {
    reads += 1;
    return reads === 1
      ? r.fulfill({
          status: 503,
          contentType: "application/json",
          body: JSON.stringify({ error: "unavailable", code: "E-PAGE-003" }),
        })
      : r.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({ data: MILESTONES, meta: { limit: 200 } }),
        });
  });
  await openCreate(page);
  await loaded(page);
  const row = form(page).locator('.k-prop-row[data-prop="milestone"]');
  await expectDisabled(pick(page, "節目"));
  await expect(row).toContainText("節目を読めませんでした");
  await row.getByRole("button", { name: "もう一度読む", exact: true }).click();
  await expect.poll(() => reads).toBe(2);
  await expect(pick(page, "節目")).toBeEnabled();
  await expect(row).not.toContainText("節目を読めませんでした");
  await pick(page, "節目").click();
  await expect(kList(page).getByRole("option")).toHaveCount(3);
});

test("K1442-UI-016 作る口が 409 E-CONF-040（書いている間に選んだ状態が作るときに選べない段になった）：状態の欄の下に正本の字「作るときは、この状態を選べません」・書いた題名は残る・作る口は 1 回・状態のマスタの口をもう一度読む", async ({
  page,
}) => {
  const m = await mockCreate(page, {
    createReplies: [{ status: 409, body: { error: "conflict", code: "E-CONF-040" } }],
  });
  await useV104Choices(page);
  let reads = 0;
  await page.route(/\/api\/v1\/ticket_stages(\?|$)/, (r) => {
    reads += 1;
    return r.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ data: STAGES, meta: { limit: 50 } }),
    });
  });
  await openCreate(page);
  await loaded(page);
  await expect.poll(() => reads).toBe(1);
  await kPick(page, pick(page, "状態"), "作業中");
  await fillMin(page);
  await make(page).click();
  await expect.poll(() => m.creates.length).toBe(1);
  await expect(
    form(page)
      .locator(".k-kselect")
      .filter({ has: page.getByRole("combobox", { name: "状態", exact: true }) })
      .locator(".k-err"),
  ).toHaveText("作るときは、この状態を選べません");
  await expect(form(page).getByRole("textbox", { name: "題名", exact: true })).toHaveValue("請求書を送る");
  await expect.poll(() => reads).toBe(2);
});

test("K1442-UI-018 下書きから開く：残した状態（作業中）と節目（保守契約の更新）が戻る（D-128.213・answer=f16048bff176）", async ({
  page,
}) => {
  await mockCreate(page, {
    drafts: [
      draftRow(D1, {
        title: "続き",
        stage_id: STAGES[1].id,
        milestone_id: MILESTONES[1].id,
        priority: "mid",
        notify_member_ids: [],
        fields: {},
        specs: [],
      }),
    ],
  });
  await useV104Choices(page);
  await openDraft(page, D1);
  await loaded(page);
  await expect(form(page).getByRole("textbox", { name: "題名", exact: true })).toHaveValue("続き");
  await expect(pick(page, "状態").locator(".k-chip")).toHaveText("作業中");
  await expect(pick(page, "節目")).toContainText("保守契約の更新");
  await expect(form(page).getByText(/消されたため、既定に戻しました/)).toHaveCount(0);
});

test("K1442-UI-019 下書きに残した状態と節目が開くまでに消されていた：状態はマスタの先頭（未着手）・節目は空（「選ぶ」）に戻し、欄の下に「選んでいた状態は消されたため、既定に戻しました」「選んでいた節目は消されたため、既定に戻しました」。そのまま作ると stage_id・milestone_id を送らない", async ({
  page,
}) => {
  const m = await mockCreate(page, {
    drafts: [
      draftRow(D1, {
        title: "続き",
        stage_id: "55555555-0000-4000-8000-0000000000ff",
        milestone_id: "66666666-0000-4000-8000-0000000000ff",
        priority: "mid",
        notify_member_ids: [],
        fields: {},
        specs: [],
      }),
    ],
  });
  await useV104Choices(page);
  await openDraft(page, D1);
  await loaded(page);
  await expect(pick(page, "状態").locator(".k-chip")).toHaveText("未着手");
  await expect(pick(page, "節目")).toContainText("選ぶ");
  await expect(form(page).locator('.k-prop-row[data-prop="stage"]')).toContainText(
    "選んでいた状態は消されたため、既定に戻しました",
  );
  await expect(form(page).locator('.k-prop-row[data-prop="milestone"]')).toContainText(
    "選んでいた節目は消されたため、既定に戻しました",
  );
  await kPick(page, pick(page, "担当者"), /高本 聖斗/);
  await pickDay(page, "due_on", jst(3));
  await make(page).click();
  await expect
    .poll(() =>
      m.creates[0] ? Object.keys(m.creates[0]).filter((k) => k === "stage_id" || k === "milestone_id") : null,
    )
    .toEqual([]);
});

test("K1442-UI-020 下書きのまま閉じる：選んだ状態（作業中）と節目（12 月の締め）を下書きの中身 stage_id・milestone_id に残す（K-1470 の saveDraft の体 { draft_id, body }）", async ({
  page,
}) => {
  const m = await openV104Create(page);
  await form(page).getByRole("textbox", { name: "題名", exact: true }).fill("残す");
  await kPick(page, pick(page, "状態"), "作業中");
  await kPick(page, pick(page, "節目"), /12 月の締め/);
  await page.getByRole("button", { name: "下書きのまま閉じる", exact: true }).click();
  await expect
    .poll(() => {
      const b = m.draftSaves.find((x) => !x["discard"])?.["body"] as Record<string, unknown> | undefined;
      return b ? [b["stage_id"], b["milestone_id"]] : null;
    })
    .toEqual([STAGES[1].id, MILESTONES[0].id]);
});

test("K1442-UI-021 節目を作れない役（メンバー・role_id staff）：節目の一覧の足に「節目を作る」が無い（作れる役＝チケットの設定を開ける管理者だけ・K-1493 と同じ見分け・D-128.213）。節目は選べる", async ({
  page,
}) => {
  await mockCreate(page);
  await useV104Choices(page);
  await page.route(/\/api\/auth-ext\/me$/, (r) =>
    r.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        data: {
          member_id: PEOPLE[0].id,
          tenant_id: "aaaaaaaa-0000-4000-8000-000000000001",
          display_name: "高本 聖斗",
          role_id: "staff",
          scope_id: null,
        },
        meta: {},
      }),
    }),
  );
  await openCreate(page);
  await loaded(page);
  await pick(page, "節目").click();
  await expect(kList(page).getByRole("option")).toHaveCount(3);
  await expect(kList(page).getByRole("button", { name: "節目を作る", exact: true })).toHaveCount(0);
});

test("K1442-UI-009 必須が空のまま「作る」（下絵 create-errors）：グループ・種別・担当者の欄の下に「グループを選んでください」「種別を選んでください」「担当者を選んでください」、縁は正本 error の色。焦点は題名の欄（v1.0.4 K-1460 の属性の並びで、題名が最初の誤りの欄になる）。作る口は呼ばない", async ({
  page,
}) => {
  const m = await mockCreate(page, { drafts: [draftRow(D1, EMPTY_DRAFT)] });
  await useV104Choices(page);
  await openDraft(page, D1);
  await expect(pick(page, "グループ")).toBeVisible();
  await make(page).click();
  for (const [name, msg] of [
    ["グループ", "グループを選んでください"],
    ["種別", "種別を選んでください"],
    ["担当者", "担当者を選んでください"],
  ] as const)
    await expect(
      form(page)
        .locator(".k-kselect")
        .filter({ has: page.getByRole("combobox", { name, exact: true }) })
        .locator(".k-err"),
    ).toHaveText(msg);
  const err = await page.evaluate(() => {
    const p = document.createElement("span");
    p.style.backgroundColor = "var(--k-error)";
    document.body.append(p);
    const v = getComputedStyle(p).backgroundColor;
    p.remove();
    return v;
  });
  // 縁の色は全部品共通の移ろい（globals.css の transition・--dur）で透明から替わるので、落ち着くまで待って読む
  await expect.poll(() => pick(page, "グループ").evaluate((el) => getComputedStyle(el).borderTopColor)).toBe(err);
  await expect(form(page).getByRole("textbox", { name: "題名", exact: true })).toBeFocused();
  expect(m.creates).toHaveLength(0);
});

test("K1442-UI-010 誤りの後に選ぶと消える・焦点は担当者の引き金：題名と期限を入れ、担当者だけ空で「作る」→ 焦点は担当者の引き金。担当者を選ぶと「担当者を選んでください」が消える", async ({
  page,
}) => {
  await openV104Create(page);
  await form(page).getByRole("textbox", { name: "題名", exact: true }).fill("請求書を送る");
  await pickDay(page, "due_on", jst(3));
  await make(page).click();
  await expect(pick(page, "担当者")).toBeFocused();
  const err = form(page)
    .locator(".k-kselect")
    .filter({ has: page.getByRole("combobox", { name: "担当者", exact: true }) })
    .locator(".k-err");
  await expect(err).toHaveText("担当者を選んでください");
  await kPick(page, pick(page, "担当者"), /鈴木 一郎/);
  await expect(err).toHaveCount(0);
});

test("K1442-UI-011 キーボードで選ぶ：種別の一覧を Enter で開いた後、↓ と Enter で課題が選ばれ一覧が閉じる", async ({
  page,
}) => {
  await openV104Create(page);
  await pick(page, "種別").focus();
  await page.keyboard.press("Enter");
  await expect(kList(page)).toBeVisible();
  // 開きの動きが済み、選んだ行（タスク）に焦点が置かれてから ↓ を押す（K1435-UI-004・K1441-UI-003 と同じ待ち）
  const hi = kList(page).locator('[role="option"][data-highlighted]');
  await expect(hi).toHaveText(/タスク/);
  await page.keyboard.press("ArrowDown");
  await expect(hi).toHaveText(/課題/);
  await page.keyboard.press("Enter");
  await expect(kList(page)).toBeHidden();
  await expect(pick(page, "種別")).toContainText("課題");
});

test("K1442-UI-022 キーボードで閉じる：グループの一覧を Enter で開いた後、Esc は選ばずに閉じ、営業のまま", async ({
  page,
}) => {
  await openV104Create(page);
  await pick(page, "グループ").focus();
  await page.keyboard.press("Enter");
  await expect(kList(page)).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(kList(page)).toBeHidden();
  await expect(pick(page, "グループ")).toContainText("営業");
});

for (const w of [375, 768, 1440]) {
  test(`K1442-UI-012 幅 ${w}：グループ・種別・状態・担当者・節目の一覧を開いても頁が横にはみ出さない（scrollWidth − clientWidth が 0）`, async ({
    page,
  }) => {
    await openV104Create(page, w);
    for (const name of ["グループ", "種別", "状態", "担当者", "節目"]) {
      await pick(page, name).click();
      await expect(kList(page)).toBeVisible();
      expect(await overflowX(page), name).toBe(0);
      await page.keyboard.press("Escape");
      await expect(kList(page)).toBeHidden();
    }
  });
}

test("K1442-MK-001 作る面のコード：create-ticket.tsx と items-table.tsx に前の選ぶ部品（<Select）が残っていない（優先度の欄は K-1427）。選ぶ欄は KSelect", async () => {
  for (const f of ["create-ticket/create-ticket.tsx", "items/items-table.tsx"]) {
    const src = readFileSync(join(F4, f), "utf8");
    expect(src, f).not.toMatch(/<Select\b/);
    expect(src, f).toMatch(/<KSelect\b/);
  }
});
