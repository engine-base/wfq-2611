// K-60「チケットを作る」の画面の試験（実 Chrome）：/tickets の作る面と、読むだけの詳細 /tickets/[id]。
//   操作要素 1 つ＝仕様の 1 行（07_qa/test-specs/k/create-ticket.md）＝試験 1 本。口（API）は網の手前（page.route）で差し替える。
//   口の振る舞いそのものは apps/api/test/features/F4/create-ticket.test.ts が本物の DB で持つ。テストはチケットを作る人が書き、実装する人は変えない（D-128.125）。
import { expect, row } from "../../_lib/row";
import { WIDTHS } from "../../_lib/api";
import { bodyBox } from "../../k/create-mock";
import { shellData } from "../../k/shell-answer";
import { expectDisabled } from "../../_lib/hydrated";
import { expectArrived } from "../../_lib/arrive";
import { R, WS_A, ID, KINDS, P, gate, mockApi, open, form, fillAll, create, loaded, titleBox, closeKeep, openDraft, acceptLeave } from "./create-ticket-setup";

row(R["K60-UI-021"], async (page) => {
  const m = await mockApi(page);
  // 選べなくなった（種別・担当者・知らせる人）は DB の中身で決まる断りなので 404 の E-PAGE-001 で、欄は特定できない
  //   （field・details を付けない＝在るかを漏らさない・控え帳 K-385・K-401）。欄ごとの理由は 422 の形の誤り（欄つき）だけ。
  //   画面は 1 つの文（E-PAGE-001 の正本の文）を赤い箱に出し、書いたものは残す
  m.on.create = () => ({ status: 404, body: { error: "not_found", code: "E-PAGE-001" } });
  await open(page);
  await fillAll(page);
  await create(page).click();
  const box = page.locator('[data-state="error"][data-code="E-PAGE-001"]');
  await expect(box).toBeVisible();
  await expect(box).toContainText("見つかりませんでした");
  await expect(page.getByRole("textbox", { name: "題名", exact: true })).toHaveValue("請求書を送る");
});

row(R["K60-UI-022"], async (page) => {
  const m = await mockApi(page);
  m.on.create = () => ({ status: 403, body: { error: "forbidden", code: "FORBIDDEN" } });
  await open(page);
  await fillAll(page);
  await create(page).click();
  // 作る口の 403 は操作の断りの文（E-SEC-006・K-452 と同じ。決める人 answer=13cf83d4f60d）
  await expect(page.getByText(/この操作をする権限がありません/)).toBeVisible();
  await expect(bodyBox(page)).toContainText("月末の請求を出す");
});

row(R["K60-UI-023"], async (page) => {
  const m = await mockApi(page);
  m.drafts.set(
    WS_A,
    new Map([
      [
        ID,
        {
          body: { title: "読めなくても消えない題名", body: { doc: P("本文"), edited: true, dismissed: false } },
          saved_at: "2026-12-02T01:42:00Z",
        },
      ],
    ]),
  );
  let fail = true;
  m.on.kinds = () =>
    fail ? { status: 500, body: { error: "internal", code: null } } : { status: 200, body: { data: KINDS } };
  await openDraft(page, ID);
  await expect(page.getByText(/読み込めませんでした/)).toBeVisible();
  fail = false;
  await page.getByRole("button", { name: "もう一度" }).click();
  await expect(titleBox(page)).toHaveValue("読めなくても消えない題名");
  await expect(bodyBox(page)).toContainText("本文");
});

row(R["K60-UI-024"], async (page) => {
  const m = await mockApi(page);
  await open(page);
  await fillAll(page);
  m.hold = gate(); // 1 回目の答えを返す前に 2 回目を押す
  await create(page).dblclick();
  await expect.poll(() => m.creates.length).toBe(1);
  await expectDisabled(create(page));
  m.hold.open();
  await expectArrived(page, new RegExp(`/tickets/${ID}$`));
  await expect.poll(() => m.creates).toHaveLength(1);
});

row(R["K60-UI-025"], async (page) => {
  const m = await mockApi(page.context());
  await open(page);
  const other = await page.context().newPage();
  await other.setViewportSize({ width: 1440, height: 1000 });
  await other.goto("/tickets?new=1");
  await titleBox(page).fill("タブ A");
  await titleBox(other).fill("タブ B");
  expect(m.draftSaves, "書いている間は残さない").toEqual([]);
  await closeKeep(page).click();
  await closeKeep(other).click();
  await expect.poll(() => m.drafts.get(WS_A)?.size ?? 0).toBe(2);
  await expect
    .poll(() => [...(m.drafts.get(WS_A)?.values() ?? [])].map((d) => (d.body as { title: string }).title).sort())
    .toEqual(["タブ A", "タブ B"]);
  await other.close();
});

row(R["K60-UI-026"], async (page) => {
  acceptLeave(page);
  const m = await mockApi(page);
  await open(page);
  await loaded(page);
  await titleBox(page).fill("途中の題名");
  await page.reload();
  await loaded(page);
  await expect(titleBox(page)).toHaveValue("");
  expect(m.draftSaves).toEqual([]);
});

row(R["K60-UI-027"], async (page) => {
  const m = await mockApi(page);
  m.on.create = () => ({ status: 429, body: { error: "rate_limited", code: "RATE_LIMITED", retry_after_sec: 60 } });
  await open(page);
  await fillAll(page);
  await create(page).click();
  await expect(page.getByText(/60 秒たってから/)).toBeVisible();
  await expect(page.getByRole("textbox", { name: "題名", exact: true })).toHaveValue("請求書を送る");
});

row(R["K60-UI-028"], async (page) => {
  const m = await mockApi(page);
  const evil = '<script>window.__k60 = 1</script><img src=x onerror="window.__k60 = 2">';
  m.on.detail = () => ({
    status: 200,
    body: {
      data: {
        ticket: { id: ID, number: "EG-1", title: evil, due_on: null, start_on: null, priority: "mid" },
        sections: [],
        body: { doc: P(evil), text: evil, version: 1 },
        fields: [],
        spec_count: 0,
        spec_unchecked: 0,
        no_spec_reason: null,
        parent: null,
        child_count: 0,
        link_count: 0,
        results: {},
        kind: null,
        stage: null,
        assignee: null,
      },
    },
  });
  await page.goto(`/tickets/${ID}`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(evil);
  expect(await page.evaluate(() => (window as unknown as { __k60?: number }).__k60)).toBeUndefined();
});

row(R["K60-UI-029"], async (page) => {
  await mockApi(page);
  for (const w of WIDTHS) {
    await open(page, "?new=1", w);
    await expect(form(page)).toBeVisible();
    const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(over, `幅 ${w} の横溢れ`).toBe(0);
  }
});

// K-144（D-129.42）：入口は正式な uuid でない道の値に 422 を返す。画面は入口と同じ基準で先に確かめ、口を呼ばずに「見つからない」にする
row(R["K144-UI-001"], async (page) => {
  await mockApi(page);
  const asked: string[] = [];
  // 本物の入口と同じく、詳細の口は uuid でない道の値に 422（この差し替えが先に効く）
  await page.route(/\/api\/v1\/tickets\/[^/?]+$/, (route) => {
    asked.push(new URL(route.request().url()).pathname);
    return route.fulfill({
      status: 422,
      contentType: "application/json",
      body: JSON.stringify({
        error: "validation_failed",
        code: "VALIDATION_ERROR",
        details: [{ field: "id", message: "uuid" }],
      }),
    });
  });
  for (const bad of ["3fa85f64-5717-0562-b3fc-2c963f66afa6", "------------------------------------", "not-a-uuid"]) {
    await page.goto(`/tickets/${bad}`);
    const err = page.locator('[data-state="error"]');
    await expect(err, bad).toHaveAttribute("data-code", "E-PAGE-001");
    await expect(err.getByText("見つかりませんでした", { exact: false }), bad).toBeVisible();
  }
  expect(asked, "uuid でない道の値で詳細の口を呼んだ").toEqual([]);
});

row(R["K144-UI-002"], async (page) => {
  const m = await mockApi(page);
  // 送る量の守り（D-130.1）：作る口が 413 を返す
  m.on.create = () => ({
    status: 413,
    body: { error: "payload_too_large", code: "PAYLOAD_TOO_LARGE", message: "送る内容が大きすぎます" },
  });
  await open(page);
  await fillAll(page);
  await create(page).click();
  await expect(page.getByText("送る内容が大きすぎます").first()).toBeVisible();
  await expect(page.getByText(/読み込めません/)).toHaveCount(0);
  await expect(page.getByRole("textbox", { name: "題名", exact: true })).toHaveValue("請求書を送る");
  await expect(bodyBox(page)).toContainText("月末の請求を出す");
});

row(R["K144-UI-003"], async (page) => {
  // 「下書きのまま閉じる」で送る量が 1MB を超えた（D-130.5）：作るときと同じ「送る内容が大きすぎます」を出し、作る面に留まって書いたものは残す。小さくして残せたら一覧へ（K-1470）
  const m = await mockApi(page);
  let big = true;
  m.on.saveDraft = () =>
    big
      ? {
          status: 413,
          body: { error: "payload_too_large", code: "PAYLOAD_TOO_LARGE", message: "送る内容が大きすぎます" },
        }
      : null;
  await open(page);
  await loaded(page);
  await titleBox(page).fill("大きすぎる下書き");
  await closeKeep(page).click();
  const notice = page.getByText("送る内容が大きすぎます").first();
  await expect(notice).toBeVisible();
  await expect(page.getByText(/読み込めません/)).toHaveCount(0);
  await expect(titleBox(page)).toHaveValue("大きすぎる下書き");
  big = false;
  await titleBox(page).fill("小さくした下書き");
  await closeKeep(page).click();
  await expectArrived(page, /\/tickets$/);
  await expect.poll(() => JSON.stringify([...(m.drafts.get(WS_A)?.values() ?? [])])).toContain("小さくした下書き");
});

row(R["K60-UI-030"], async (page) => {
  await mockApi(page);
  await page.goto(`/tickets/${ID}`);
  // K-226：本文の「チケットへ戻る」をやめ、上の帯のいまの場所（キャンバス TicketDetail）の「チケット」で戻る
  await expect(page.getByRole("heading", { level: 1, name: "請求書を送る" })).toBeVisible();
  await expect(page.getByRole("link", { name: "チケットへ戻る" })).toHaveCount(0);
  await page
    .getByRole("navigation", { name: "いまの場所" })
    .getByRole("link", { name: "チケット", exact: true })
    .click();
  await expectArrived(page, /\/tickets$/);
});

row(R["K60-UI-031"], async (page) => {
  await mockApi(page);
  // 役と名前は前からある口（/api/auth-ext/me・useMyRoles）で読む（D-128.151 の役の部分）。後から足した route が先に効く
  const me: string[] = [];
  await page.route(/\/api\/auth\/get-session/, (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        session: { id: "s1", userId: "u1", token: "t", expiresAt: new Date(Date.now() + 3_600_000).toISOString() },
        user: { id: "u1", email: "yamada@example.com", name: "山田", emailVerified: true },
      }),
    }),
  );
  await page.route(/\/api\/auth-ext\/me$/, (route) => {
    me.push(route.request().url());
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        data: { member_id: "m1", tenant_id: WS_A, display_name: "山田", role_id: "viewer" },
      }),
    });
  });
  // 外枠は役を getShell の member.role_id から読む（K-466）。閲覧のみ（viewer）の答えを外枠の口にも返す（Tests-Changed: K-442 の回の直し）
  await page.route(/\/api\/v1\/shell$/, (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ data: shellData({ roleId: "viewer", name: "山田" }), meta: {} }),
    }),
  );
  for (const path of ["", `/${ID}`]) {
    await page.setViewportSize({ width: 1440, height: 1000 });
    const res = await page.goto(`/tickets${path}`);
    expect(res?.status()).toBe(200);
    // 新しい外枠（components/k の Shell・D-143.1）。役は閲覧のみ（R4）として読まれ、左のメニューは R4 の主ナビ（クライアントの場所）になる
    const side = page.getByRole("navigation", { name: "メニュー", exact: true });
    await expect(side).toBeVisible();
    await expect(side.locator(".k-nav-item", { hasText: "クライアントの場所" })).toHaveCount(1);
    await expect(side.locator(".k-nav-item", { hasText: "承認待ち" })).toHaveCount(0);
    // 下のタブは狭い幅だけで見える（1440 では隠れているので、隠れた物も含めて探す）
    await expect(page.getByRole("navigation", { name: "下のタブ", includeHidden: true })).toBeAttached();
    await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
  }
  await expect.poll(() => me.length).toBeGreaterThan(0);
});
