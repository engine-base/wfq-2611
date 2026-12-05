// K-1471「書きかけのまま離れるときに確かめる」の画面の試験（実 Chrome・口は網の手前で差し替え・tests/k/create-mock.ts）。
//   決め（D-128.181・answer=a5f380fed8c8）：書きかけ（開いたときから欄を変えた・AI と話した）のまま、頁の中で別の頁に移る（左のメニュー・パンくず・戻る・リンク・
//   探す欄の候補・ログアウト・過去のチケットから複製）ときは Kaname の確かめの小窓。再読み込み・タブを閉じるときはブラウザの決まった小窓（beforeunload）。
//   書きかけでなければ聞かない。作れたあと・下書きのまま閉じたあと・ログイン切れ・同意し直しの門では聞かない。
//   正の絵：/dev/mock/v104-controls/create-leave-confirm（D2 の下絵・題「この頁から移りますか」・説明「書いた内容は全て失われます。よろしいですか？」・
//   左に線の［移る（書いた内容を捨てる）］・右に主の［戻って書き続ける］。写し .ticket-flow/out/v1.0.4/controls/shots/create-leave-confirm-1440-light.png・-375-light.png）。
//   Chrome は頁が一度も押されていないと beforeunload の小窓を出さないので、書く前に欄を押す（openWriting）。
//   固定の待ちは使わない。行 ID は 11_tickets/K-1471.md の表。テストはチケットを作る人が書き、実装する人は変えない（D-128.125）
import { expect, test, type Dialog, type Page } from "@playwright/test";
import type { FidelityPair } from "../../../../scripts/ci/fidelity_compare.mjs";
import { expectArrived } from "../_lib/arrive";
import {
  draftRow,
  fillRequired,
  form,
  holdCreate,
  loaded,
  mockCreate,
  openCreate,
  openDraft,
  overflowX,
  settledDetail,
} from "./create-mock";
import { CT_SAY, DCONV, chatBox, chatSend, chatSide, howAi, mockCreateTalk } from "./create-talk-mock";
import { mockSearch } from "./f7-shell-mock";
import { KYOTO_ID, me as meAnswer } from "./f10-ops-kit";
import { incidentBand, noticesTaka, statusTaka } from "./help-mock";
import { shellData } from "./shell-answer";
import { matchMock } from "./stage2-match";

const TITLE = "この頁から移りますか";
const DESC = "書いた内容は全て失われます。よろしいですか？";
const LEAVE = "移る（書いた内容を捨てる）";
const STAY = "戻って書き続ける";
const D1 = "0193c5a0-0000-7000-8000-00000000e472";
const P1 = "0193c5a0-0000-7000-8000-00000000e473";
const titleBox = (page: Page) => page.getByRole("textbox", { name: "題名", exact: true });
const leaveDlg = (page: Page) => page.getByRole("alertdialog", { name: TITLE });
const stay = (page: Page) => leaveDlg(page).getByRole("button", { name: STAY, exact: true });
const leave = (page: Page) => leaveDlg(page).getByRole("button", { name: LEAVE, exact: true });
const menu = (page: Page) => page.getByRole("navigation", { name: "メニュー", exact: true });
const toApprovals = (page: Page) =>
  menu(page)
    .getByRole("link", { name: /^承認待ち/ })
    .first();
const createBtn = (page: Page) => menu(page).getByRole("button", { name: "チケットを作る" });
const dupBtn = (page: Page) =>
  page.locator(".k-create-how").getByRole("button", { name: "過去のチケットから複製", exact: true });
const pickDlg = (page: Page) => page.getByRole("dialog", { name: /複製/ });
/** ブラウザの決まった小窓（beforeunload）を数える。受け方（accept / dismiss）は試験ごとに渡す */
function watchUnload(page: Page, answer: "accept" | "dismiss" = "accept"): Dialog[] {
  const seen: Dialog[] = [];
  page.on("dialog", (d) => {
    if (d.type() !== "beforeunload") return;
    seen.push(d);
    void (answer === "accept" ? d.accept() : d.dismiss());
  });
  return seen;
}
/** 幅 375：下のタブの［メニュー］で引き出し（#k-sheet）を開き、［承認待ち］を押す（K-1341 と同じ的） */
async function drawerApprovals(page: Page) {
  await page.locator('nav[aria-label="下のタブ"]').getByRole("button", { name: "メニュー", exact: true }).click();
  await expect(page.locator("#k-sheet")).toBeVisible();
  await page
    .locator("#k-sheet")
    .getByRole("link", { name: /^承認待ち/ })
    .first()
    .click();
}
/** 作る面を開いて題名を書く（Chrome が beforeunload を出すよう、書く前に欄を押す） */
async function openWriting(page: Page, width = 1440) {
  const m = await mockCreate(page);
  await openCreate(page, width);
  await loaded(page);
  await titleBox(page).click();
  await titleBox(page).fill("書きかけの題名");
  return m;
}
/** /approvals から左のメニューの［チケットを作る］で作る面へ（router.push で前の履歴が積まれる） */
async function createFromApprovals(page: Page) {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/approvals");
  await createBtn(page).click();
  await expect(form(page)).toBeVisible();
  await loaded(page);
  await expectArrived(page, /\/tickets\?new=1$/);
}

test("K1471-UI-001 書きかけで左のメニューの［承認待ち］を押す：確かめの小窓（role=alertdialog・題「この頁から移りますか」・説明「書いた内容は全て失われます。よろしいですか？」・左に線の［移る（書いた内容を捨てる）］・右に主の［戻って書き続ける］）が出て、まだ移らない（道は /tickets?new=1 のまま・書いた題名もそのまま）", async ({
  page,
}) => {
  await openWriting(page);
  await toApprovals(page).click();
  await expect(leaveDlg(page)).toBeVisible();
  await expect(leaveDlg(page)).toContainText(DESC);
  await expect(leave(page)).toHaveAttribute("data-variant", "outlined");
  await expect(stay(page)).toHaveAttribute("data-variant", "primary");
  const order = await leaveDlg(page)
    .locator(".k-dialog-actions button")
    .evaluateAll((bs) => bs.map((b) => b.textContent?.trim()));
  expect(order).toEqual([LEAVE, STAY]);
  await expectArrived(page, /\/tickets\?new=1$/);
  // 確かめの小窓は模態（role=alertdialog）で、開いている間は背の欄が読み上げから隠れる。隠れた欄も含めて引き、書いた題名が残るかを見る
  await expect(page.getByRole("textbox", { name: "題名", exact: true, includeHidden: true })).toHaveValue(
    "書きかけの題名",
  );
});

test("K1471-UI-002 ［戻って書き続ける］・Esc：小窓が閉じ、移らない。書いた題名はそのまま。焦点は押した［承認待ち］に戻る", async ({
  page,
}) => {
  await openWriting(page);
  await toApprovals(page).click();
  await stay(page).click();
  await expect(leaveDlg(page)).toHaveCount(0);
  await expectArrived(page, /\/tickets\?new=1$/);
  await expect(titleBox(page)).toHaveValue("書きかけの題名");
  await toApprovals(page).click();
  await expect(leaveDlg(page)).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(leaveDlg(page)).toHaveCount(0);
  await expectArrived(page, /\/tickets\?new=1$/);
  await expect(toApprovals(page)).toBeFocused();
});

test("K1471-UI-003 ［移る（書いた内容を捨てる）］：押した先（/approvals）へ移る。頁を読み直さず（外枠の左のメニューは同じ要素のまま）、ブラウザの決まった小窓は出ない", async ({
  page,
}) => {
  const unload = watchUnload(page);
  await openWriting(page);
  const nav = await menu(page).elementHandle();
  await toApprovals(page).click();
  await leave(page).click();
  await expectArrived(page, /\/approvals$/);
  expect(await nav!.evaluate((el) => el.isConnected)).toBe(true);
  expect(unload).toHaveLength(0);
});

test("K1471-UI-004 書きかけでない：開いただけ・道の印（?title=・?parent=）で入った値のままでは、左のメニューで聞かずに移る。書いてから空に戻したときも聞かず、ブラウザの［戻る］は 1 回で前の頁（/approvals）に戻る（積んだ履歴が残らない）", async ({
  page,
}) => {
  const unload = watchUnload(page);
  await mockCreate(page);
  await openCreate(page);
  await loaded(page);
  await titleBox(page).click();
  await toApprovals(page).click();
  await expectArrived(page, /\/approvals$/);
  for (const q of [`title=${encodeURIComponent("道の印の題名")}`, `parent=${P1}`]) {
    await page.goto(`/tickets?new=1&${q}`);
    await loaded(page);
    await titleBox(page).click();
    await toApprovals(page).click();
    await expectArrived(page, /\/approvals$/, { message: q });
  }
  await createBtn(page).click();
  await loaded(page);
  await titleBox(page).click();
  await titleBox(page).fill("一度書いた");
  await titleBox(page).fill("");
  await page.goBack();
  await expectArrived(page, /\/approvals$/);
  await expect(leaveDlg(page)).toHaveCount(0);
  expect(unload).toHaveLength(0);
});

test("K1471-UI-005 上の帯のいまの場所（パンくず）の「チケット」：書きかけなら同じ小窓。［移る］で /tickets（作る面が消えて一覧）", async ({
  page,
}) => {
  await openWriting(page);
  await page
    .getByRole("navigation", { name: "いまの場所" })
    .getByRole("link", { name: "チケット", exact: true })
    .click();
  await expect(leaveDlg(page)).toBeVisible();
  await leave(page).click();
  await expectArrived(page, /\/tickets$/);
  await expect(form(page)).toHaveCount(0);
});

test("K1471-UI-006 ブラウザの［戻る］：/approvals → 左のメニューの［チケットを作る］→ 書く → 戻る で小窓。道は /tickets?new=1 のまま（［戻って書き続ける］で書いたまま）。もう一度［戻る］も聞き、［移る］で /approvals に戻る", async ({
  page,
}) => {
  await mockCreate(page);
  await createFromApprovals(page);
  await titleBox(page).click();
  await titleBox(page).fill("戻る前の題名");
  await page.goBack();
  await expect(leaveDlg(page)).toBeVisible();
  await expectArrived(page, /\/tickets\?new=1$/);
  await stay(page).click();
  await expect(titleBox(page)).toHaveValue("戻る前の題名");
  await page.goBack();
  await expect(leaveDlg(page)).toBeVisible();
  await leave(page).click();
  await expectArrived(page, /\/approvals$/);
  await expect(form(page)).toHaveCount(0);
});

test("K1471-UI-007 再読み込み（書きかけ）：ブラウザの決まった小窓（beforeunload）が出る。とどまる（dismiss）と書いた題名のまま・離れる（accept）と空の作る面で開き直す。Kaname の小窓は出さない", async ({
  page,
}) => {
  await openWriting(page);
  const first = page.waitForEvent("dialog");
  void page.evaluate(() => window.location.reload());
  const d = await first;
  expect(d.type()).toBe("beforeunload");
  await d.dismiss();
  await expect(titleBox(page)).toHaveValue("書きかけの題名");
  await expect(leaveDlg(page)).toHaveCount(0);
  const unload = watchUnload(page, "accept");
  await page.reload();
  await loaded(page);
  await expect(titleBox(page)).toHaveValue("");
  expect(unload).toHaveLength(1);
});

test("K1471-UI-008 書きかけでなければ（欄を押しただけ）、再読み込み・別の道へ goto でブラウザの小窓は出ない", async ({
  page,
}) => {
  const unload = watchUnload(page);
  await mockCreate(page);
  await openCreate(page);
  await loaded(page);
  await titleBox(page).click();
  await page.reload();
  await loaded(page);
  await titleBox(page).click();
  await page.goto("/approvals");
  expect(unload).toHaveLength(0);
});

test("K1471-UI-009 「作る」で作れたあとは聞かない：作る口が断った（422）ときは書きかけのまま（左のメニューで聞く）。直して作る → 詳細へ移る間に Kaname の小窓もブラウザの小窓も出ない", async ({
  page,
}) => {
  const unload = watchUnload(page);
  const m = await mockCreate(page);
  await openCreate(page);
  await loaded(page);
  m.createReplies.push({
    status: 422,
    body: {
      error: "validation_failed",
      code: "VALIDATION_ERROR",
      details: [{ field: "title", message: "題名を直してください" }],
    },
  });
  await titleBox(page).click();
  await fillRequired(page, "作る前の題名", "本文");
  await page.getByRole("button", { name: "作る", exact: true }).click();
  await expect.poll(() => m.creates.length).toBe(1);
  await toApprovals(page).click();
  await expect(leaveDlg(page)).toBeVisible();
  await stay(page).click();
  await page.getByRole("button", { name: "作る", exact: true }).click();
  await settledDetail(page);
  await expect(leaveDlg(page)).toHaveCount(0);
  expect(unload).toHaveLength(0);
});

test("K1471-UI-010 「下書きのまま閉じる」のあとは聞かない：残せなかった（500）ときは作る面に留まり書きかけのまま（左のメニューで聞く）。直って閉じると一覧へ移り、その後に左のメニューで移っても小窓は出ない。閉じた後の［戻る］で空の作る面が開き直さない（前の /approvals へ戻る）", async ({
  page,
}) => {
  const unload = watchUnload(page);
  const m = await mockCreate(page);
  await createFromApprovals(page);
  await titleBox(page).click();
  await titleBox(page).fill("書きかけの題名");
  m.draftSaveStatus = 500;
  await page.getByRole("button", { name: "下書きのまま閉じる", exact: true }).click();
  await expect.poll(() => m.draftSaves.length).toBe(1);
  await toApprovals(page).click();
  await expect(leaveDlg(page)).toBeVisible();
  await stay(page).click();
  m.draftSaveStatus = 201;
  await page.getByRole("button", { name: "下書きのまま閉じる", exact: true }).click();
  await expectArrived(page, /\/tickets$/);
  await page.goBack();
  await expectArrived(page, /\/approvals$/);
  await expect(form(page)).toHaveCount(0);
  await createBtn(page).click();
  await loaded(page);
  await toApprovals(page).click();
  await expectArrived(page, /\/approvals$/);
  await expect(leaveDlg(page)).toHaveCount(0);
  expect(unload).toHaveLength(0);
});

test("K1471-UI-011 作り方の切り替え（自分で書く ↔ AI と話して作る）は同じ作る面の中なので聞かない。書いた題名はそのまま", async ({
  page,
}) => {
  await mockCreateTalk(page);
  await openCreate(page);
  await loaded(page);
  await titleBox(page).fill("切り替えても残る");
  await howAi(page).click();
  await expect(chatSide(page)).toBeVisible();
  await expect(leaveDlg(page)).toHaveCount(0);
  await page.locator(".k-create-how").getByRole("button", { name: "自分で書く", exact: true }).click();
  await expect(leaveDlg(page)).toHaveCount(0);
  await expect(titleBox(page)).toHaveValue("切り替えても残る");
});

test("K1471-UI-012 AI と話した（言う口が 201）だけでも書きかけ：欄を変えていなくても、AI に 1 回言った後に左のメニューを押すと小窓。言う前（書く欄に字を打っただけ）は聞かない。話した後に複製で［移る］と会話も始める前に戻り、その後は聞かない", async ({
  page,
}) => {
  const t = await mockCreateTalk(page);
  await openCreate(page);
  await loaded(page);
  await howAi(page).click();
  await chatBox(page).fill(CT_SAY);
  await toApprovals(page).click();
  await expectArrived(page, /\/approvals$/);
  await openCreate(page);
  await loaded(page);
  await howAi(page).click();
  await chatBox(page).fill(CT_SAY);
  await chatSend(page).click();
  await expect.poll(() => t.says.length).toBe(1);
  await expect.poll(() => t.says[0]?.id).toBe(DCONV);
  await toApprovals(page).click();
  await expect(leaveDlg(page)).toBeVisible();
  await stay(page).click();
  await dupBtn(page).click();
  await leave(page).click();
  await expect(pickDlg(page)).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(pickDlg(page)).toHaveCount(0);
  await toApprovals(page).click();
  await expectArrived(page, /\/approvals$/);
});

test("K1471-UI-013 過去のチケットから複製（書きかけ）：元を選ぶ小窓を開く前に同じ確かめの小窓。［戻って書き続ける］なら元を選ぶ小窓は開かず書いたまま。［移る］なら作る面が開いたときの中身（空）に戻り、元を選ぶ小窓が開く。閉じてまた書くと、左のメニューでまた聞く。書きかけでなければ聞かずに開く", async ({
  page,
}) => {
  await openWriting(page);
  await dupBtn(page).click();
  await expect(leaveDlg(page)).toBeVisible();
  await stay(page).click();
  await expect(pickDlg(page)).toHaveCount(0);
  await expect(titleBox(page)).toHaveValue("書きかけの題名");
  await dupBtn(page).click();
  await leave(page).click();
  await expect(pickDlg(page)).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(pickDlg(page)).toHaveCount(0);
  await expect(titleBox(page)).toHaveValue("");
  await dupBtn(page).click();
  await expect(leaveDlg(page)).toHaveCount(0);
  await expect(pickDlg(page)).toBeVisible();
  await page.keyboard.press("Escape");
  await titleBox(page).fill("また書いた");
  await toApprovals(page).click();
  await expect(leaveDlg(page)).toBeVisible();
});

test("K1471-UI-014 ログアウト（自分のメニュー）を書きかけで押す：同じ小窓。［戻って書き続ける］ならログアウトの口を呼ばず作る面のまま。［移る］ならログアウトの口を 1 回呼んで /login へ（ブラウザの小窓は出ない）", async ({
  page,
}) => {
  const unload = watchUnload(page);
  await openWriting(page);
  const outs: string[] = [];
  page.on("request", (r) => {
    if (r.method() === "POST" && /\/auth\/sign-out$/.test(r.url())) outs.push(r.url());
  });
  // ログアウトの口を呼んだ後は、本物のサーバーと同じく session は無い（作り物の get-session が本人を返し続けると /login が入口へ送り返す）
  await page.route(/\/api\/auth\/get-session(\?|$)/, (route) =>
    outs.length > 0
      ? route.fulfill({ status: 200, contentType: "application/json", body: "null" })
      : route.fallback(),
  );
  await page.getByRole("button", { name: "自分のメニュー" }).click();
  await page.getByRole("menuitem", { name: "ログアウト" }).click();
  await expect(leaveDlg(page)).toBeVisible();
  await stay(page).click();
  expect(outs).toEqual([]);
  await expect(titleBox(page)).toHaveValue("書きかけの題名");
  await page.getByRole("button", { name: "自分のメニュー" }).click();
  await page.getByRole("menuitem", { name: "ログアウト" }).click();
  await leave(page).click();
  await expectArrived(page, /\/login/);
  await expect.poll(() => outs.length).toBe(1);
  expect(unload).toHaveLength(0);
});

test("K1471-UI-015 キーボード：小窓が開くと［戻って書き続ける］に焦点・Tab は小窓の中を回る（外の要素に出ない）・Enter で［戻って書き続ける］を押すと閉じる", async ({
  page,
}) => {
  await openWriting(page);
  await toApprovals(page).focus();
  await page.keyboard.press("Enter");
  await expect(leaveDlg(page)).toBeVisible();
  await expect(stay(page)).toBeFocused();
  for (let i = 0; i < 4; i++) {
    await page.keyboard.press("Tab");
    expect(await leaveDlg(page).evaluate((el) => el.contains(document.activeElement))).toBe(true);
  }
  await stay(page).focus();
  await page.keyboard.press("Enter");
  await expect(leaveDlg(page)).toHaveCount(0);
  await expectArrived(page, /\/tickets\?new=1$/);
});

test("K1471-UI-016 今と同じ道（左のメニューの［チケットを作る］・道 /tickets?new=1）と、本文へ飛ぶリンク（#k-main）と、新しいタブで開く（⌘／Ctrl＋クリック）は聞かず、書いた中身はそのまま", async ({
  page,
  context,
}) => {
  await openWriting(page);
  await createBtn(page).click();
  await expect(leaveDlg(page)).toHaveCount(0);
  await expect(titleBox(page)).toHaveValue("書きかけの題名");
  await page.evaluate(() => (document.querySelector("a.k-skip") as HTMLAnchorElement | null)?.click());
  await expect(leaveDlg(page)).toHaveCount(0);
  const popup = context.waitForEvent("page");
  await toApprovals(page).click({ modifiers: [process.platform === "darwin" ? "Meta" : "Control"] });
  const other = await popup;
  await expect(leaveDlg(page)).toHaveCount(0);
  await expectArrived(page, /\/tickets\?new=1/);
  await expect(titleBox(page)).toHaveValue("書きかけの題名");
  await other.close();
});

test("K1471-UI-017 下書きから開いた面：開いたときから欄を変えていなければ聞かずに移る。変えたら聞く", async ({
  page,
}) => {
  await mockCreate(page, { drafts: [draftRow(D1, { title: "下書きの題名", notify_member_ids: [] })] });
  await openDraft(page, D1);
  await loaded(page);
  await expect(titleBox(page)).toHaveValue("下書きの題名");
  await toApprovals(page).click();
  await expectArrived(page, /\/approvals$/);
  await openDraft(page, D1);
  await loaded(page);
  await titleBox(page).fill("下書きの題名を直す");
  await toApprovals(page).click();
  await expect(leaveDlg(page)).toBeVisible();
});

test("K1471-UI-018 幅 375：下のタブの［メニュー］の引き出しの［承認待ち］を押すと同じ小窓。小窓は画面の中に収まり横溢れ 0・2 つのボタンは画面の中で押せる（高さは下絵どおりの共通の Confirm の大きさ・UI-019 が下絵と比べる）。［移る］で /approvals へ移った後、引き出しは閉じている（リンクの持ち主の動きも走る）", async ({
  page,
}) => {
  await openWriting(page, 375);
  await drawerApprovals(page);
  await expect(leaveDlg(page)).toBeVisible();
  expect(await overflowX(page)).toBe(0);
  const box = await leaveDlg(page).boundingBox();
  expect(box!.x).toBeGreaterThanOrEqual(0);
  expect(box!.x + box!.width).toBeLessThanOrEqual(375);
  for (const b of [stay(page), leave(page)]) {
    const bb = (await b.boundingBox())!;
    expect(bb.x).toBeGreaterThanOrEqual(0);
    expect(bb.x + bb.width).toBeLessThanOrEqual(375);
    await expect(b).toBeEnabled();
  }
  await leave(page).click();
  await expectArrived(page, /\/approvals$/);
  await expect(page.locator("#k-sheet")).toHaveCount(0);
});

test("K1471-UI-026 幅 375・768・1440：書きかけで［過去のチケットから複製］を押して確かめの小窓を開いた状態で、頁の横の溢れ（document.documentElement.scrollWidth − clientWidth）を数で測ると、どの幅でも 0。小窓は画面の幅の中に収まる", async ({
  page,
}) => {
  // 2 つ目からの幅は書きかけの頁から goto するので、ブラウザの決まった小窓を受けて移る
  watchUnload(page, "accept");
  for (const w of [375, 768, 1440]) {
    await openWriting(page, w);
    await dupBtn(page).click();
    await expect(leaveDlg(page)).toBeVisible();
    const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(over, `幅 ${w}`).toBe(0);
    const box = (await leaveDlg(page).boundingBox())!;
    expect(box.x, `幅 ${w}`).toBeGreaterThanOrEqual(0);
    expect(box.x + box.width, `幅 ${w}`).toBeLessThanOrEqual(w);
    await stay(page).click();
    await expect(leaveDlg(page)).toHaveCount(0);
  }
});

const LEAVE_PAIRS: FidelityPair[] = [
  {
    name: "dialog",
    role: "dialog",
    canvas: ".k-dialog[data-size='confirm']",
    app: ".k-dialog[data-size='confirm']",
    props: ["width", "x", "y", "background-color", "border-top-left-radius"],
  },
  {
    name: "title",
    role: "title",
    canvas: ".k-dialog .k-dialog-title",
    app: ".k-dialog .k-dialog-title",
    props: ["font-size", "font-weight", "color", "texts"],
  },
  {
    name: "desc",
    role: "desc",
    canvas: ".k-dialog .k-dialog-desc",
    app: ".k-dialog .k-dialog-desc",
    props: ["font-size", "color", "texts"],
  },
  {
    name: "acts",
    role: "acts",
    canvas: ".k-dialog .k-dialog-actions button",
    app: ".k-dialog .k-dialog-actions button",
    props: ["height", "font-size", "color", "background-color", "texts"],
  },
];
for (const w of [375, 1440] as const)
  test(`K1471-UI-019 下絵との突き合わせ（幅 ${w}）：確かめの小窓の箱・題・説明・2 つのボタンの値が下絵 /dev/mock/v104-controls/create-leave-confirm と同じ（写し create-leave-confirm-${w}-light.png）`, async ({
    browser,
  }) => {
    const { rows, bad } = await matchMock(
      browser,
      "create-leave-confirm",
      w,
      async (page) => {
        await openWriting(page, w);
        if (w === 375) await drawerApprovals(page);
        else await toApprovals(page).click();
        await expect(leaveDlg(page)).toBeVisible();
      },
      { base: "/dev/mock/v104-controls", pairs: LEAVE_PAIRS, blur: true },
    );
    expect(rows.length, `幅 ${w}：比べた値が 0 件`).toBeGreaterThan(0);
    expect(bad, bad.join("\n")).toEqual([]);
  });

test("K1471-UI-020 同意し直しの門（作る口が 403・E-AUTH-010）と 2 段階の確認の門（作る口が 403・MFA_REQUIRED）：書きかけでも聞かずに門の画面（/login?step=terms・/mfa-setup）へ移る。Kaname の小窓もブラウザの小窓も出ない（利用者が選んで離れるのではない・欄を押した後なので、外していなければブラウザの小窓が数えられる）", async ({
  browser,
}) => {
  for (const [code, to] of [
    ["E-AUTH-010", /\/login\?step=terms/],
    ["MFA_REQUIRED", /\/mfa-setup/],
  ] as const) {
    const ctx = await browser.newContext();
    try {
      const page = await ctx.newPage();
      const unload = watchUnload(page, "dismiss");
      const m = await mockCreate(page);
      await openCreate(page);
      await loaded(page);
      m.createReplies.push({
        status: 403,
        body: { error: "forbidden", code, message: "続ける前に確かめてください" },
      });
      await titleBox(page).click();
      await fillRequired(page, "門の前の題名");
      await page.getByRole("button", { name: "作る", exact: true }).click();
      await expectArrived(page, to, { message: code });
      await expect(leaveDlg(page), code).toHaveCount(0);
      expect(unload, code).toHaveLength(0);
    } finally {
      await ctx.close();
    }
  }
});

test("K1471-UI-021 上の帯の探す欄の候補を書きかけで押す：同じ小窓。［戻って書き続ける］なら移らず書いたまま。［移る］で候補の行き先（/approvals）へ", async ({
  page,
}) => {
  await openWriting(page);
  const sm = await mockSearch(page, [
    { kind: "knowledge", id: "k1471-hit", title: "承認の決まり", snippet: "承認待ちの見方", url: "/approvals" },
  ]);
  await page.locator("header.k-bar").locator('input[name="q"]').fill("承認");
  await expect.poll(() => sm.calls.length).toBeGreaterThanOrEqual(1);
  const hit = page.locator("section.k-f7-search .k-f7-hit");
  await expect(hit).toHaveCount(1);
  await hit.click();
  await expect(leaveDlg(page)).toBeVisible();
  await stay(page).click();
  await expectArrived(page, /\/tickets\?new=1$/);
  await expect(titleBox(page)).toHaveValue("書きかけの題名");
  await page.locator("header.k-bar").locator('input[name="q"]').fill("承認 ");
  await expect(hit).toHaveCount(1);
  await hit.click();
  await leave(page).click();
  await expectArrived(page, /\/approvals$/);
});

test("K1471-UI-022 作る口の答えを待つ間に左のメニューを押す：書きかけなので小窓。小窓を開いている間に作る口が 201 を返すと、小窓は閉じて詳細へ移る（作れたので聞かない）。ブラウザの小窓は出ない", async ({
  page,
}) => {
  const unload = watchUnload(page);
  const m = await mockCreate(page);
  await openCreate(page);
  await loaded(page);
  await titleBox(page).click();
  await fillRequired(page, "待つ間の題名");
  const open = holdCreate(m);
  await page.getByRole("button", { name: "作る", exact: true }).click();
  await expect.poll(() => m.creates.length).toBe(1);
  await toApprovals(page).click();
  await expect(leaveDlg(page)).toBeVisible();
  open();
  await settledDetail(page);
  await expect(leaveDlg(page)).toHaveCount(0);
  expect(unload).toHaveLength(0);
});

test("K1471-UI-023 会社の ▾ から別のワークスペースを書きかけで選ぶ：切り替えの口を呼ぶ前に同じ小窓。［戻って書き続ける］なら切り替えの口を呼ばず今の会社の作る面のまま。［移る］なら切り替えの口を 1 回呼んで /tickets を開き直す", async ({
  page,
}) => {
  const unload = watchUnload(page);
  await openWriting(page);
  const switches: string[] = [];
  await page.route(/\/api\/v1\/me(\?|$)/, (route) =>
    route.request().method() === "GET"
      ? route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ data: meAnswer() }) })
      : route.fallback(),
  );
  await page.route(/\/api\/v1\/me\/(invitations$|workspaces\/[^/]+\/switch$)/, async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith("/invitations"))
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ data: { invitations: [], total: 0 }, meta: { total: 0 } }),
      });
    switches.push(path.split("/").at(-2)!);
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ data: { tenant_id: KYOTO_ID, switched: true } }),
    });
  });
  const pick = async () => {
    await page.getByRole("button", { name: "ワークスペースを切り替える", exact: true }).first().click();
    await page
      .getByRole("menu", { name: "ワークスペースを切り替える", exact: true })
      .getByRole("menuitem", { name: /^京蟻システム株式会社/ })
      .click();
  };
  await pick();
  await expect(leaveDlg(page)).toBeVisible();
  await stay(page).click();
  expect(switches, "とどまったら切り替えの口を呼ばない").toEqual([]);
  await expect(titleBox(page)).toHaveValue("書きかけの題名");
  await pick();
  await leave(page).click();
  await expect.poll(() => switches).toEqual([KYOTO_ID]);
  await expectArrived(page, /\/tickets$/);
  expect(unload).toHaveLength(0);
});

test("K1471-UI-024 障害の帯の［詳しく］を書きかけで押す：同じ小窓。［戻って書き続ける］なら移らない。［移る］で帯の行き先（/notices/<お知らせの id>）へ", async ({
  page,
}) => {
  await mockCreate(page);
  const band = incidentBand();
  await page.route(/\/api\/v1\/shell(\?|$)/, (route) => {
    const data = shellData({
      groups: [
        {
          id: "22222222-0000-4000-8000-000000000001",
          name: "営業",
          ticket_prefix: "EG",
          writable: true,
          open_count: 0,
        },
      ],
    }) as Record<string, unknown>;
    data["service_status"] = { ...statusTaka(), bands: [band] };
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ data, meta: {} }) });
  });
  await page.route(/\/api\/v1\/notices(\?|$)/, (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ data: noticesTaka() }) }),
  );
  await openCreate(page);
  await loaded(page);
  await titleBox(page).click();
  await titleBox(page).fill("書きかけの題名");
  const more = page.getByRole("button", { name: "詳しく", exact: true }).first();
  await more.click();
  await expect(leaveDlg(page)).toBeVisible();
  await stay(page).click();
  await expectArrived(page, /\/tickets\?new=1$/);
  await more.click();
  await leave(page).click();
  await expectArrived(page, new RegExp(`/notices/${band.notice_id}$`));
});
