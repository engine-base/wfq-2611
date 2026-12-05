// K-60「チケットを作る」の画面の試験（実 Chrome）：/tickets の作る面と、読むだけの詳細 /tickets/[id]。
//   操作要素 1 つ＝仕様の 1 行（07_qa/test-specs/k/create-ticket.md）＝試験 1 本。口（API）は網の手前（page.route）で差し替える。
//   口の振る舞いそのものは apps/api/test/features/F4/create-ticket.test.ts が本物の DB で持つ。テストはチケットを作る人が書き、実装する人は変えない（D-128.125）。
import { expect, row } from "../../_lib/row";
import { bodyBox, writeBody } from "../../k/create-mock";
import { expectArrived } from "../../_lib/arrive";
import { R, WS_A, ID, ME, MATE, jst, gate, tokenOf, mockApi, open, form, fillAll, create, loaded, titleBox, closeKeep, openDraft, acceptLeave, draftPostsOf, draftCopies } from "./create-ticket-setup";

row(R["K60-UI-032"], async (page) => {
  // 共有の PC：A（高本）が下書きを残してログアウトし、同じタブで同じワークスペースの B（山田）が入る。鍵は最初の 1 回だけ A のものを置く
  //   （ログアウトで鍵が消えた後に、開き直しで A の鍵を置き直さない）
  await page.addInitScript((t) => {
    if (window.localStorage.getItem("k60.seeded")) return;
    window.localStorage.setItem("k60.seeded", "1");
    window.localStorage.setItem("kaname.token", t);
  }, tokenOf(WS_A));
  const m = await mockApi(page, { token: false });
  await open(page);
  await loaded(page);
  await titleBox(page).fill("A の書きかけ");
  await writeBody(page, "A の本文");
  await closeKeep(page).click();
  await expectArrived(page, /\/tickets$/);
  const aId = [...(m.drafts.get(WS_A)?.keys() ?? [])][0]!;
  await expect.poll(() => JSON.stringify([...(m.drafts.get(WS_A)?.values() ?? [])])).toContain("A の本文");
  expect(
    (await draftCopies(page)).filter((c) => !c.key.includes(".body.")),
    "この PC に写しは無い",
  ).toEqual([]);
  // A がログアウトする（鍵が消える）→ ログインへ
  await page.evaluate(() => window.localStorage.removeItem("kaname.token"));
  await page.goto("/tickets?new=1");
  await expect(page).toHaveURL(/\/login\?next=/);
  // 同じタブで B が入る。作る面は空。A の下書きの id で開いても A の中身は出ない
  await page.evaluate((t) => window.localStorage.setItem("kaname.token", t), tokenOf(WS_A, MATE));
  await open(page);
  await loaded(page);
  await expect(titleBox(page)).toHaveValue("");
  await openDraft(page, aId);
  await loaded(page);
  await expect(page.getByText("この下書きは見つかりませんでした")).toBeVisible();
  await expect(titleBox(page)).toHaveValue("");
  await expect(bodyBox(page)).not.toContainText("A の本文");
  // B が書いて閉じる。B の下書きは B のところにだけ残り、A の中身は混ざらない（新しい id で残す）
  await titleBox(page).fill("B の書きかけ");
  await closeKeep(page).click();
  await expectArrived(page, /\/tickets$/);
  const bKey = `${WS_A}~${MATE}`;
  await expect.poll(() => JSON.stringify([...(m.drafts.get(bKey)?.values() ?? [])])).toContain("B の書きかけ");
  expect(JSON.stringify([...(m.drafts.get(bKey)?.values() ?? [])])).not.toContain("A の");
  expect([...(m.drafts.get(bKey)?.keys() ?? [])]).not.toContain(aId);
  expect(JSON.stringify([...(m.drafts.get(WS_A)?.values() ?? [])])).not.toContain("B の");
});

row(R["K60-UI-033"], async (page) => {
  // 作る前も作った後も下書きを残す口は呼ばない（自動の保存が無い・K-1470）
  const m = await mockApi(page.context());
  await page.clock.install();
  await open(page);
  await fillAll(page);
  await page.clock.pauseAt(new Date(Date.now() + 60_000));
  await bodyBox(page).press("End");
  await bodyBox(page).pressSequentially("。");
  m.hold = gate();
  await create(page).click();
  await expect.poll(() => m.creates.length).toBe(1);
  await page.clock.runFor(10_000);
  m.hold.open();
  await page.clock.resume();
  await expectArrived(page, new RegExp(`/tickets/${ID}$`));
  expect(m.draftSaves, "下書きを残す口は 0 本").toEqual([]);
  expect(m.drafts.get(WS_A)?.size ?? 0).toBe(0);
  // 次に開くと作る面は空
  const next = await page.context().newPage();
  await open(next);
  await loaded(next);
  await expect(titleBox(next)).toHaveValue("");
});

row(R["K60-UI-034"], async (page) => {
  // 「下書きのまま閉じる」で残せなかったら、作る面に留まって知らせる（何が起きたか・書いたものは消えないこと）。残せたら一覧へ移る（K-1470）
  const m = await mockApi(page);
  let fail = true;
  m.on.saveDraft = () => (fail ? { status: 500, body: { error: "internal", code: null } } : null);
  await open(page);
  await loaded(page);
  await titleBox(page).fill("残せない題名");
  await closeKeep(page).click();
  const notice = page.getByRole("alert").filter({ hasText: "下書きを残せませんでした" });
  await expect(notice).toBeVisible();
  await expect(page.getByText(/書いたものは.*残っています/).first()).toBeVisible();
  await expectArrived(page, /\/tickets\?new=1$/);
  await expect(titleBox(page)).toHaveValue("残せない題名");
  fail = false;
  await closeKeep(page).click();
  await expectArrived(page, /\/tickets$/);
  await expect.poll(() => JSON.stringify([...(m.drafts.get(WS_A)?.values() ?? [])])).toContain("残せない題名");
});

row(R["K60-UI-035"], async (page) => {
  // この PC に前の形の写しが残っていても（読めない JSON・形の違う中身・null・題名入りの正しい形）、作る面は空で開いて書ける。写しの鍵は消える（K-1470）
  acceptLeave(page);
  await mockApi(page);
  for (const bad of [
    "{壊れた",
    JSON.stringify({ id: 1, body: "文字" }),
    "null",
    JSON.stringify({ id: ID, body: { title: "写しの題名" } }),
  ]) {
    await open(page);
    await page.evaluate(
      ([v, ws, me]) => {
        window.localStorage.setItem(`kaname.ticket-draft:${ws}:${me}`, v!);
        window.sessionStorage.setItem(`kaname.ticket-draft-id:${ws}:${me}`, "0193c5a0-0000-7000-8000-00000000c060");
      },
      [bad, WS_A, ME],
    );
    await page.reload();
    await expect(form(page), bad).toBeVisible();
    await loaded(page);
    await expect(titleBox(page), bad).toHaveValue("");
    await expect.poll(async () => (await draftCopies(page)).filter((c) => !c.key.includes(".body.")), bad).toEqual([]);
    await titleBox(page).fill(`前の写しの後 ${bad.length}`);
    await expect(titleBox(page)).toHaveValue(`前の写しの後 ${bad.length}`);
  }
});

row(R["K60-UI-038"], async (page) => {
  // 作る前に今の中身を下書きに残す保存は無い：下書きを残す口の答えを止めてあっても、作る口だけが 1 回呼ばれて詳細へ移る（K-1470）
  const m = await mockApi(page.context());
  const held = gate();
  m.holdSave = held;
  const posts = draftPostsOf(page);
  await open(page);
  await loaded(page);
  await fillAll(page);
  await create(page).click();
  await expectArrived(page, new RegExp(`/tickets/${ID}$`));
  await expect.poll(() => m.creates).toHaveLength(1);
  expect(posts).toEqual([]);
  expect(m.heldSaves.arrived).toBe(0);
  held.open();
});

row(R["K60-UI-039"], async (page) => {
  // 下書きを残す口が 429・500・通信の失敗（fetch が例外）・答えない、のどれでも「作る」でチケットはでき、詳細へ移る（作る口は 1 回）。
  //   下書きの口は呼ばないので「下書きを残せませんでした」は出ない（K-1470）
  for (const how of ["429", "500", "network", "hang"] as const) {
    const ctx = await page.context().browser()!.newContext();
    try {
      const tab = await ctx.newPage();
      const m = await mockApi(tab);
      if (how === "429")
        m.on.saveDraft = () => ({
          status: 429,
          body: { error: "rate_limited", code: "RATE_LIMITED", retry_after_sec: 60 },
        });
      if (how === "500") m.on.saveDraft = () => ({ status: 500, body: { error: "internal", code: null } });
      if (how === "network")
        await tab.route(/\/api\/v1\/me\/ticket-drafts$/, (route) =>
          route.request().method() === "POST" ? route.abort("failed") : route.fallback(),
        );
      if (how === "hang")
        await tab.route(/\/api\/v1\/me\/ticket-drafts$/, (route) =>
          route.request().method() === "POST" ? new Promise<void>(() => undefined) : route.fallback(),
        );
      const posts = draftPostsOf(tab);
      await open(tab);
      await loaded(tab);
      await fillAll(tab);
      await create(tab).click();
      await expectArrived(tab, new RegExp(`/tickets/${ID}$`), { message: how });
      await expect.poll(() => m.creates, how).toHaveLength(1);
      expect(posts, how).toEqual([]);
      await expect(tab.getByText(/下書きを.*残せませんでした/), how).toHaveCount(0);
    } finally {
      await ctx.close();
    }
  }
});

row(R["K60-UI-040"], async (page) => {
  // 下書きから開いたとき：一覧の答えを止めている間は欄を出さない（手で開ける・時間で待たない）。?new=1 は待たない（K-1470）
  // ?new=1 は頭の［下書き N］の件数のために一覧の口を 1 回読む（K-1472・D-128.183）。止めるのは下書きから開いた後の読みだけ
  const m = await mockApi(page);
  m.drafts.set(WS_A, new Map([[ID, { body: { title: "下書きの題名" }, saved_at: "2026-12-02T01:42:00Z" }]]));
  const slow = gate();
  let gets = 0;
  let hold = false;
  await page.route(/\/api\/v1\/me\/ticket-drafts$/, async (route) => {
    if (route.request().method() === "GET") {
      gets += 1;
      if (hold) await slow.wait;
    }
    await route.fallback();
  });
  await open(page);
  await loaded(page);
  await expect.poll(() => gets, "?new=1 は頭の件数のために一覧の口を 1 回だけ読む").toBe(1);
  hold = true;
  await openDraft(page, ID);
  await expect(titleBox(page), "読み終えるまで欄を出さない").toHaveCount(0);
  slow.open();
  await loaded(page);
  await expect(titleBox(page)).toHaveValue("下書きの題名");
  await fillAll(page, { title: "読み終えた後に書いた題名" });
  await expect(titleBox(page)).toHaveValue("読み終えた後に書いた題名");
  await create(page).click();
  await expectArrived(page, new RegExp(`/tickets/${ID}$`));
  await expect
    .poll(() => m.creates[0])
    .toMatchObject({
      title: "読み終えた後に書いた題名",
      assignee_member_id: MATE,
      due_on: jst(3),
    });
});

row(R["K60-UI-041"], async (page) => {
  // 下書きから開くとき一覧の口が通信の失敗で落ちる：「下書きを読み込めませんでした」と「もう一度」。この PC の前の形の写しの中身は出さない（K-1470）
  await mockApi(page);
  await page.addInitScript(
    ([ws, me, id]) =>
      window.localStorage.setItem(
        `kaname.ticket-draft:${ws}:${me}`,
        JSON.stringify({ id, body: { title: "写しにある題名" } }),
      ),
    [WS_A, ME, ID],
  );
  await page.route(/\/api\/v1\/me\/ticket-drafts$/, (route) =>
    route.request().method() === "GET" ? route.abort("failed") : route.fallback(),
  );
  await openDraft(page, ID);
  await expect(page.getByText("下書きを読み込めませんでした")).toBeVisible();
  await expect(page.getByRole("button", { name: "もう一度", exact: true })).toBeVisible();
  await expect(page.getByText("写しにある題名")).toHaveCount(0);
  await expect(titleBox(page)).toHaveCount(0);
});
