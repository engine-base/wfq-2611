// K-60「チケットを作る」の画面の試験（実 Chrome）：/tickets の作る面と、読むだけの詳細 /tickets/[id]。
//   操作要素 1 つ＝仕様の 1 行（07_qa/test-specs/k/create-ticket.md）＝試験 1 本。口（API）は網の手前（page.route）で差し替える。
//   口の振る舞いそのものは apps/api/test/features/F4/create-ticket.test.ts が本物の DB で持つ。テストはチケットを作る人が書き、実装する人は変えない（D-128.125）。
import { controlsOf, expect, missingRows, row } from "../../_lib/row";
import { bodyBox, fillDue, pickDate } from "../../k/create-mock";
import { expectArrived } from "../../_lib/arrive";
import { ROWS, R, WS_A, WS_B, ID, ME, MATE, BOSS, SCOPE, VIEW_ONLY_SCOPE, DEV_SCOPE, TASK, jst, mockApi, open, form, pick, reasonOf, fillAll, create, loaded, titleBox, closeKeep, openDraft, acceptLeave, draftCopies } from "./create-ticket-setup";

row(R["K60-UI-000"], async (page) => {
  await mockApi(page);
  await open(page);
  await expect(form(page)).toBeVisible();
  // 知らせる人（人の数だけ並ぶ）は K60-UI-015 の行が受け持つ。本文は 1 枚の欄（K-442・本文の道具は K-567 の試験が受け持つ）
  const generated = new Set([...MEMBERS.map((x) => x.display_name)]);
  // 外枠（左のメニュー・下のタブ）の要素は外枠の試験が受け持つ（D-143.1）。ここは本文だけを見る。外枠が出ることは K60-UI-031
  // K-442 の新しい作る面で、ほかの葉が受け持つ区画の要素はその葉の試験が見る（Tests-Changed: K-442）：
  //   作り方の 3 つ（.k-create-how・K-442／K-767／複製）・親の入口（.k-f4d-parent・K-443）・本文の箱の中（section.k-f4d-box：
  //   本文の道具は K-567・ひな形を消すは K-442・つながりは K-580・項目の表は K-569・確認項目は K-450）
  const owned = new Set<string>();
  //   K-1460 で項目の表は本文の箱の外（題名の下の属性の並び section.k-props）に、確認項目は本文の列（section.k-detail-specs）に移った（受け持ちは K-569・K-450・K-1460）
  //   ひな形の注（.k-f4d-tplnote・ひな形を消す・K-442）とつながり（.k-f4d-links・K-580）も本文の箱の外へ出た
  //   頭の［下書き N］（data-part="drafts-open"）は K-1472 が受け持つ（K1472-UI-001〜003）。件数が出てから集める（読み込み中は「下書き」）
  await expect(page.locator("[data-part='drafts-open']")).toHaveText(/^下書き \d+$/);
  for (const sel of [
    "[data-part='drafts-open']",
    ".k-create-how",
    ".k-f4d-parent",
    "section.k-f4d-box",
    "section.k-props",
    "section.k-detail-specs",
    ".k-f4d-tplnote",
    ".k-f4d-links",
  ])
    for (const c of await controlsOf(page, sel)) owned.add(`（${c.role}）「${c.name}」`);
  const missing = (await missingRows(page, ROWS, "[data-ticket-shell]")).filter(
    (x) => !generated.has(/「(.+)」/.exec(x)?.[1] ?? "") && !owned.has(x),
  );
  expect(missing).toEqual([]);
});

row(R["K60-UI-001"], async (page) => {
  await mockApi(page);
  await open(page, "");
  // 作る入口は左のメニューの「チケットを作る」（見出しの帯には主ボタンを置かない・K-138）
  await page
    .getByRole("navigation", { name: "メニュー", exact: true })
    .getByRole("button", { name: "チケットを作る" })
    .click();
  await expect(form(page)).toBeVisible();
  await expectArrived(page, /\/tickets\?new=1$/);
  await page.reload();
  await expect(form(page)).toBeVisible();
});

row(R["K60-UI-002"], async (page) => {
  const m = await mockApi(page);
  await open(page);
  await fillAll(page);
  await create(page).click();
  await expectArrived(page, new RegExp(`/tickets/${ID}$`));
  await expect.poll(() => m.creates).toHaveLength(1);
  await expect
    .poll(() => m.creates[0])
    .toMatchObject({
      scope_id: SCOPE,
      kind_id: TASK,
      title: "請求書を送る",
      assignee_member_id: MATE,
      due_on: jst(3),
      priority: "mid",
      notify_member_ids: [],
    });
  // 本文は 1 枚の文書の木（body.doc）で送る：打った字が入り、薄いひな形の節は入らず、素の文字 text も区画の入力 sections も送らない
  const sentBody = () => m.creates[0]?.["body"] as { doc: unknown; text?: unknown } | undefined;
  await expect.poll(() => JSON.stringify(sentBody()?.doc)).toContain("月末の請求を出す");
  expect(JSON.stringify(sentBody()?.doc)).not.toContain('"ghost":true');
  expect(sentBody()).not.toHaveProperty("text");
  expect(m.creates[0]).not.toHaveProperty("sections");
  await expect.poll(() => String(m.creates[0]?.["draft_id"])).toMatch(/^[0-9a-f-]{36}$/);
  await expect(page.getByRole("heading", { level: 1, name: "請求書を送る" })).toBeVisible();
  // 番号は外枠の帯のいまの場所にも出る（K-138）。ここは本文の詳細を見る
  const main = page.locator("#k-main");
  await expect(main.getByText("EG-133")).toBeVisible();
  await expect(main.getByText("未着手")).toBeVisible();
  await expect(main.getByText("月末の請求を出す")).toBeVisible();
});

row(R["K60-UI-003"], async (page) => {
  const m = await mockApi(page);
  m.on.list = () => ({ status: 200, body: { data: [], meta: { limit: 50 } } });
  await open(page, "");
  await page.locator('[data-state="empty"]').getByRole("button", { name: "＋ チケットを作る" }).click();
  await expect(form(page)).toBeVisible();
});

row(R["K60-UI-004"], async (page) => {
  await mockApi(page);
  await open(page);
  await page.getByRole("button", { name: "閉じる" }).click();
  await expect(form(page)).toHaveCount(0);
  await expectArrived(page, /\/tickets$/);
});

row(R["K60-UI-005"], async (page) => {
  const m = await mockApi(page);
  await open(page);
  await fillAll(page, { title: "" });
  await create(page).click();
  await expect.poll(() => reasonOf(page, "題名")).toContain("題名を入れてください");
  await page.getByRole("textbox", { name: "題名", exact: true }).fill("あ".repeat(201));
  await create(page).click();
  await expect.poll(() => reasonOf(page, "題名")).toContain("200 文字まで");
  expect(m.creates).toHaveLength(0);
});

row(R["K60-UI-006"], async (page) => {
  await mockApi(page);
  await open(page);
  await expect(page.getByRole("combobox", { name: "種別" })).toContainText("タスク");
  // 種別を選ぶと、その種別のひな形（薄い字の見出しと説明）が本文に入る。まだ書いていなければ入れ替わる（K-442）
  await expect(bodyBox(page)).toContainText("目的");
  await pick(page, "種別", "課題");
  await expect(bodyBox(page)).toContainText("起きていること");
  await expect(bodyBox(page)).toContainText("影響");
  await expect(bodyBox(page)).not.toContainText("目的");
});

row(R["K60-UI-007"], async (page) => {
  const m = await mockApi(page);
  // K-442：書けるグループが 1 つなら欄を出さない（そのグループで作る・K442-UI-021）。書ける 2 つと見るだけ 1 つの形で、見るだけは選べないことを見る（Tests-Changed: K-442）
  m.on.scopes = () => ({
    status: 200,
    body: {
      data: [
        { id: SCOPE, name: "営業", tenant_id: WS_A },
        { id: DEV_SCOPE, name: "受託開発", tenant_id: WS_A },
        { id: VIEW_ONLY_SCOPE, name: "経理（見るだけ）", tenant_id: WS_A },
      ],
      meta: { limit: 200, writable: [SCOPE, DEV_SCOPE] },
    },
  });
  await open(page);
  await page.getByRole("combobox", { name: "グループ" }).click();
  await expect(page.getByRole("option", { name: "営業" })).toBeVisible();
  await expect(page.getByRole("option", { name: "経理（見るだけ）" })).toHaveCount(0);
});

row(R["K60-UI-008"], async (page) => {
  await mockApi(page);
  await open(page);
  await page.getByRole("combobox", { name: "担当者" }).click();
  await expect(page.getByRole("option", { name: "山田" })).toBeVisible();
  await expect(page.getByRole("option", { name: "止められた人" })).toHaveCount(0);
});

row(R["K60-UI-009"], async (page) => {
  const m = await mockApi(page);
  await open(page);
  await fillAll(page, { due: "" });
  await create(page).click();
  await expect.poll(() => reasonOf(page, "期限")).toContain("期限を入れてください");
  // v1.0.4 K-1443：期限の日付の欄は今日より前の日を押せない形（aria-disabled）。押しても値は入らず、作る口へは行かない
  //   （昨日が前の月なら今月の格子に昨日は無いので押さない）
  await form(page)
    .locator(".k-datefield")
    .filter({ has: page.locator("#due_on-label") })
    .locator(".k-datefield-trigger")
    .click();
  const pop = page.locator(".k-datefield-pop");
  await expect(pop).toBeVisible();
  const [yy, mo, dd] = jst(-1).split("-").map(Number) as [number, number, number];
  const week = "日月火水木金土"[new Date(Date.UTC(yy, mo - 1, dd)).getUTCDay()];
  const past = pop.getByRole("button", { name: `${mo}月${dd}日（${week}）`, exact: true });
  if (await past.count()) {
    await expect(past).toHaveAttribute("aria-disabled", "true");
    await past.click({ force: true });
    await expect(pop).toBeVisible();
  }
  await page.keyboard.press("Escape");
  await expect(pop).toBeHidden();
  await create(page).click();
  await expect.poll(() => reasonOf(page, "期限")).toContain("期限を入れてください");
  expect(m.creates).toHaveLength(0);
});

row(R["K60-UI-010"], async (page) => {
  const m = await mockApi(page);
  await open(page);
  await fillAll(page);
  // v1.0.4 K-1443：開始日は共通の日付の欄 DateField
  await pickDate(page, "start_on", jst(10));
  await create(page).click();
  await expect.poll(() => reasonOf(page, "開始日")).toContain("開始は期限より前の日にしてください");
  expect(m.creates).toHaveLength(0);
  await pickDate(page, "start_on", jst(-30));
  await create(page).click();
  await expect.poll(() => m.creates.length).toBe(1);
  await expect.poll(() => m.creates[0]).toMatchObject({ start_on: jst(-30) });
});

row(R["K60-UI-011"], async (page) => {
  const m = await mockApi(page);
  await open(page);
  await fillAll(page);
  await expect(page.getByRole("combobox", { name: "優先度" })).toContainText("中");
  await pick(page, "優先度", "高");
  await create(page).click();
  await expect.poll(() => reasonOf(page, "高にする理由")).toContain("優先度を高にする理由を書いてください");
  expect(m.creates).toHaveLength(0);
});

row(R["K60-UI-012"], async (page) => {
  const m = await mockApi(page);
  await open(page);
  await fillAll(page);
  await pick(page, "優先度", "高");
  await page.getByRole("textbox", { name: "高にする理由", exact: true }).fill("先方の締めが早い");
  await create(page).click();
  await expect.poll(() => m.creates.length).toBe(1);
  await expect.poll(() => m.creates[0]).toMatchObject({ priority: "high", priority_reason: "先方の締めが早い" });
});

row(R["K60-UI-014"], async (page) => {
  // 必須の区画は無くなった（D-150.49）：本文は空でも作れる。止めるのは 題名・種別・担当者・期限だけ（K-442）
  const m = await mockApi(page);
  await open(page);
  await expect(form(page)).toBeVisible();
  await page.getByRole("textbox", { name: "題名", exact: true }).fill("本文なしで作る");
  await pick(page, "担当者", "山田");
  await fillDue(page, jst(3));
  await create(page).click();
  await expect.poll(() => m.creates.length).toBe(1);
  expect(m.creates[0]).not.toHaveProperty("sections");
  expect(JSON.stringify(m.creates[0]!["body"] ?? { doc: { content: [] } })).not.toContain("ghost");
});

row(R["K60-UI-015"], async (page) => {
  const m = await mockApi(page);
  await open(page);
  await fillAll(page);
  await page.getByRole("checkbox", { name: "佐藤" }).check();
  await page.getByRole("checkbox", { name: "高本" }).check();
  await create(page).click();
  await expect.poll(() => m.creates.length).toBe(1);
  await expect
    .poll(() => [...((m.creates[0]?.["notify_member_ids"] as string[] | undefined) ?? [])].sort())
    .toEqual([ME, BOSS].sort());
});

row(R["K60-UI-016"], async (page) => {
  await mockApi(page, { token: false });
  await page.goto("/tickets?new=1");
  await expect(page).toHaveURL(/\/login\?next=%2Ftickets%3Fnew%3D1$/);
});

row(R["K60-UI-017"], async (page) => {
  const m = await mockApi(page);
  m.on.create = () => ({ status: 401, body: { error: "unauthenticated", code: "UNAUTHENTICATED" } });
  await open(page);
  await fillAll(page, { title: "切れる前に書いた題名" });
  await create(page).click();
  await expectArrived(page, /\/login\?next=%2Ftickets%3Fnew%3D1$/);
  // この PC に作る面の写しは無い（K-1470：写しはもう書かない）。作る前に下書きも残さない
  await expect.poll(async () => (await draftCopies(page)).filter((c) => !c.key.includes(".body."))).toEqual([]);
  expect(m.draftSaves).toEqual([]);
  // 入り直した（鍵が戻った）後、作る面を開くと空（続きは出ない・聞くこと Q2 の答えで替わりうる）
  await page.evaluate((t) => window.localStorage.setItem("kaname.token", t), `tok-${WS_A}`);
  await page.goto("/tickets?new=1");
  await loaded(page);
  await expect(titleBox(page)).toHaveValue("");
});

row(R["K60-UI-018"], async (page) => {
  const m = await mockApi(page);
  m.on.scopes = () => ({
    status: 200,
    body: { data: [{ id: SCOPE, name: "営業", tenant_id: WS_A }], meta: { limit: 200, writable: [] } },
  });
  m.on.list = () => ({ status: 200, body: { data: [], meta: { limit: 50 } } });
  await open(page, "");
  await expect(page.getByRole("heading", { level: 1, name: "チケット" })).toBeVisible();
  await expect(page.getByText("まだチケットはありません")).toBeVisible();
  await expect(page.getByRole("button", { name: /チケットを作る/ })).toHaveCount(0); // 本文の空の箱にも左のメニューにも出ない
});

row(R["K60-UI-019"], async (page) => {
  acceptLeave(page);
  // 鍵は最初の 1 回だけ会社 A のものを置く（切り替えた後の鍵を、開き直すたびに上書きしない）
  await page.addInitScript((t) => {
    if (!window.localStorage.getItem("kaname.token")) window.localStorage.setItem("kaname.token", t);
  }, `tok-${WS_A}`);
  const m = await mockApi(page.context(), { ws: WS_A, token: false });
  await open(page);
  await titleBox(page).fill("会社 A の書きかけ");
  expect(m.draftSaves, "書いている間は残さない（K-1470）").toEqual([]);
  // 会社 B に切り替える（鍵が会社 B のもの）
  await page.evaluate((t) => window.localStorage.setItem("kaname.token", t), `tok-${WS_B}`);
  await page.unrouteAll({ behavior: "ignoreErrors" });
  await page.context().unrouteAll({ behavior: "ignoreErrors" });
  await mockApi(page, { ws: WS_B, token: false, m });
  m.on.scopes = () => ({
    status: 200,
    body: { data: [{ id: SCOPE, name: "営業", tenant_id: WS_B }], meta: { limit: 200, writable: [SCOPE] } },
  });
  await page.goto("/tickets?new=1");
  await expect(form(page)).toBeVisible();
  await expect(titleBox(page)).toHaveValue("");
});

row(R["K60-UI-020"], async (page) => {
  const context = page.context();
  const m = await mockApi(context);
  // 前のタブで書いて「下書きのまま閉じる」で残す（タブは閉じずに置いておく。行の道具が最後にこのタブを撮る）
  await open(page);
  await loaded(page);
  await titleBox(page).fill("前のタブの書きかけ");
  await closeKeep(page).click();
  await expectArrived(page, /\/tickets$/);
  const id = [...(m.drafts.get(WS_A)?.keys() ?? [])][0]!;
  // 新しいタブで ?new=1 を開くと空。下書きから開くと続きが出る。書き足して作る
  const tab = await context.newPage();
  await open(tab);
  await loaded(tab);
  await expect(titleBox(tab)).toHaveValue("");
  await openDraft(tab, id);
  await loaded(tab);
  await expect(titleBox(tab)).toHaveValue("前のタブの書きかけ");
  await fillAll(tab);
  await create(tab).click();
  await expectArrived(tab, new RegExp(`/tickets/${ID}$`));
  await expect.poll(() => m.creates[0]!["draft_id"]).toBe(id);
  // 開いた下書きは、作った同じ処理でサーバーから消えている
  expect(m.drafts.get(WS_A)?.size ?? 0).toBe(0);
  // 再読み込み・戻る：二重にできない。戻ると作る面は開いた下書きが無いので「見つかりませんでした」で空
  await tab.reload();
  await expect(tab.getByRole("heading", { level: 1, name: "請求書を送る" })).toBeVisible();
  await tab.goBack();
  await expect(form(tab)).toBeVisible();
  await expect(titleBox(tab)).toHaveValue("");
  // 次に（別のタブで）開いても、作る面は空
  const next = await context.newPage();
  await open(next);
  await expect(form(next)).toBeVisible();
  await loaded(next);
  await expect(titleBox(next)).toHaveValue("");
  await expect.poll(() => m.creates).toHaveLength(1);
});
