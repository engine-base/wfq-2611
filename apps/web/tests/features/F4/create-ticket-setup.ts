// K-60「チケットを作る」の画面の試験（create-ticket.spec.ts・create-ticket-draft.spec.ts・create-ticket-edge.spec.ts）の共通の準備。
//   1192 行の create-ticket.spec.ts を 800 行以下に分けるときに、3 つの試験のファイルの頭にあった準備をここへ動かした（中身は替えていない・K-1470）。
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import type { BrowserContext, Page, Request, Route } from "@playwright/test";
import { expect, rowsOf } from "../../_lib/row";
import { TEMPLATE_ISSUE, TEMPLATE_TASK, fillDue, writeBody } from "../../k/create-mock";
import { shellData } from "../../k/shell-answer";
import { prioritiesTaka } from "../../k/priorities-mock";

export const SPEC = join(dirname(fileURLToPath(import.meta.url)), "../../../../../07_qa/test-specs/k/create-ticket.md");
export const ROWS = rowsOf(SPEC);
export const R = Object.fromEntries(ROWS.map((r) => [r.id, r]));
export const API_RE = /\/api\/(v1|auth-ext|auth)\//;
export const WS_A = "aaaaaaaa-0000-4000-8000-000000000001";
export const WS_B = "bbbbbbbb-0000-4000-8000-000000000002";
export const ID = "0193c5a0-0000-7000-8000-00000000c060";
export const ME = "11111111-0000-4000-8000-000000000001";
export const MATE = "11111111-0000-4000-8000-000000000002";
export const BOSS = "11111111-0000-4000-8000-000000000003";
export const STOPPED = "11111111-0000-4000-8000-000000000004";
export const SCOPE = "22222222-0000-4000-8000-000000000001";
export const VIEW_ONLY_SCOPE = "22222222-0000-4000-8000-000000000002";
export const DEV_SCOPE = "22222222-0000-4000-8000-000000000003";
export const TASK = "44444444-0000-4000-8000-000000000001";
export const ISSUE = "44444444-0000-4000-8000-000000000002";
// 種別の答え（K-560：body_template を足した。sections は K-575 まで残るので空の並び）。ひな形は create-mock.ts の物と同じ（薄い字の節）
export const KINDS = [
  { id: TASK, name: "タスク", sections: [], body_template: TEMPLATE_TASK },
  { id: ISSUE, name: "課題", sections: [], body_template: TEMPLATE_ISSUE },
];
export const MEMBERS = [
  { id: ME, display_name: "高本", kind_id: "human", deleted_at: null, suspended_at: null },
  { id: MATE, display_name: "山田", kind_id: "human", deleted_at: null, suspended_at: null },
  { id: BOSS, display_name: "佐藤", kind_id: "human", deleted_at: null, suspended_at: null },
  {
    id: STOPPED,
    display_name: "止められた人",
    kind_id: "human",
    deleted_at: null,
    suspended_at: "2026-11-01T00:00:00Z",
  },
];
/** 段落 1 つの文書の木（K-561 の形） */
export const P = (text: string) => ({ type: "doc", content: [{ type: "paragraph", content: [{ type: "text", text }] }] });
export const jst = (days = 0) => new Date(Date.now() + 9 * 3600_000 + days * 86400_000).toISOString().slice(0, 10);

export type Reply = { status: number; body: unknown };
/** 手で開ける待ち（時間で待たない）。open() するまで、作る口の答えを返さない */
export interface Gate {
  wait: Promise<void>;
  open: () => void;
}
export const gate = (): Gate => {
  let open = () => undefined as void;
  const wait = new Promise<void>((r) => (open = r));
  return { wait, open };
};
export interface Mock {
  creates: Record<string, unknown>[];
  /** 下書きの置き場。鍵は「ワークスペース」（高本）か「ワークスペース~人の id」（同じワークスペースの別の人） */
  drafts: Map<string, Map<string, { body: unknown; saved_at: string }>>;
  draftSaves: Record<string, unknown>[];
  /** 作る口の答えを止めておく（2 回押し・作った後に届く保存を確かめる）。null なら止めない */
  hold: Gate | null;
  /** 次に届いた下書きの保存を 1 本だけ止めておく（作る前に出した保存が、作った後にサーバーで処理される）。止めたら null に戻る */
  holdSave: Gate | null;
  /** 止めて届いた保存の数・処理を終えた数 */
  heldSaves: { arrived: number; done: number };
  /** 作るときに使った下書きの id（本物と同じく、作った後にその id へ保存が来ても残さない） */
  usedDrafts: Set<string>;
  on: {
    create: () => Reply;
    kinds: () => Reply;
    scopes: () => Reply;
    list: () => Reply;
    detail: () => Reply;
    /** 下書きを残す口の答えを差し替える（null ならふつうに残す） */
    saveDraft: () => Reply | null;
  };
}
/** 鍵（Bearer tok-<ワークスペース>[~<人の id>]）から、どのワークスペースの誰か。人の id が無ければ高本（ME） */
export const whoOf = (authorization: string | undefined, ws: string) => {
  const t = (authorization ?? "").replace("Bearer tok-", "");
  const [w, member] = t ? t.split("~") : [ws, undefined];
  return { ws: w || ws, member: member || ME, key: member && member !== ME ? `${w}~${member}` : w || ws };
};
export const tokenOf = (ws: string, member = ME) => (member === ME ? `tok-${ws}` : `tok-${ws}~${member}`);
export async function mockApi(page: Page | BrowserContext, o: { ws?: string; token?: boolean; m?: Mock } = {}): Promise<Mock> {
  const ws = o.ws ?? WS_A;
  const m: Mock = o.m ?? {
    creates: [],
    drafts: new Map(),
    draftSaves: [],
    hold: null,
    holdSave: null,
    heldSaves: { arrived: 0, done: 0 },
    usedDrafts: new Set(),
    on: {
      create: () => ({ status: 201, body: { data: { id: ID, number: "EG-133", title: "請求書を送る" } } }),
      kinds: () => ({ status: 200, body: { data: KINDS, meta: { limit: 2 } } }),
      scopes: () => ({
        status: 200,
        body: {
          data: [
            { id: SCOPE, name: "営業", tenant_id: ws },
            { id: VIEW_ONLY_SCOPE, name: "経理（見るだけ）", tenant_id: ws },
          ],
          meta: { limit: 200, writable: [SCOPE] },
        },
      }),
      // 一覧の口（listTickets）は K-92 が作る（D-128.152）。K-60 の時点では作っていない＝ 501。作る面の親の候補と一覧の並びは K-92 の試験が見る
      list: () => ({ status: 501, body: { error: "not_implemented", code: "NOT_IMPLEMENTED" } }),
      detail: () => ({
        status: 200,
        body: {
          data: {
            ticket: {
              id: ID,
              number: "EG-133",
              title: "請求書を送る",
              due_on: jst(3),
              start_on: null,
              priority: "mid",
            },
            sections: [],
            body: { doc: P("月末の請求を出す"), text: "月末の請求を出す", version: 1 },
            fields: [],
            spec_count: 0,
            spec_unchecked: 0,
            no_spec_reason: null,
            parent: null,
            child_count: 0,
            link_count: 0,
            results: {},
            kind: { name: "タスク" },
            stage: { name: "未着手" },
            assignee: { display_name: "山田" },
          },
        },
      }),
      saveDraft: () => null,
    },
  };
  if (o.token !== false) await page.addInitScript((t) => window.localStorage.setItem("kaname.token", t), `tok-${ws}`);
  await page.route(API_RE, async (route: Route, req: Request) => {
    const u = new URL(req.url());
    const p = u.pathname;
    const auth = req.headers()["authorization"];
    const who = whoOf(auth, ws);
    let reply: Reply = { status: 404, body: { error: "not_found", code: "NOT_FOUND" } };
    // 本物と同じく、鍵の人のセッションと役を返す（鍵が無ければ入っていない）
    if (p === "/api/auth/get-session")
      reply = auth
        ? {
            status: 200,
            body: {
              session: { id: `s-${who.member}`, userId: who.member, token: "t", expiresAt: "2099-01-01T00:00:00Z" },
              user: { id: who.member, email: `${who.member}@example.com`, name: "人", emailVerified: true },
            },
          }
        : { status: 200, body: null };
    else if (p === "/api/auth-ext/me")
      reply = auth
        ? {
            status: 200,
            body: {
              data: {
                member_id: who.member,
                tenant_id: who.ws,
                display_name: MEMBERS.find((x) => x.id === who.member)?.display_name ?? "人",
                role_id: "staff",
              },
            },
          }
        : { status: 401, body: { error: "unauthenticated", code: "UNAUTHENTICATED" } };
    else if (p === "/api/v1/shell") {
      // 外枠は getShell 1 本（K-466）。グループの口の答えを写す（認証が無ければ 401・失敗は同じ答え）
      const sc = m.on.scopes();
      if (!auth) reply = { status: 401, body: { error: "unauthenticated", code: "UNAUTHENTICATED" } };
      else if (sc.status !== 200) reply = sc;
      else {
        const b = sc.body as {
          data: { id: string; name: string; ticket_prefix?: string | null }[];
          meta?: { writable?: string[] };
        };
        const can = new Set(b.meta?.writable ?? []);
        const data = shellData({
          roleId: "staff",
          name: MEMBERS.find((x) => x.id === who.member)?.display_name ?? "人",
          groups: b.data.map((g) => ({
            id: g.id,
            name: g.name,
            ticket_prefix: g.ticket_prefix ?? null,
            writable: can.has(g.id),
            open_count: 0,
          })),
        });
        reply = { status: 200, body: { data, meta: {} } };
      }
    } else if (p === "/api/v1/scopes") reply = m.on.scopes();
    else if (p === "/api/v1/ticket_kinds") reply = m.on.kinds();
    else if (p === "/api/v1/members") reply = { status: 200, body: { data: MEMBERS, meta: { limit: 200 } } };
    // 会社の項目のマスタ（K-563・K-569 が種別ごとに読む）。この試験は会社の項目を持たない（0 件）
    else if (p === "/api/v1/ticket-fields") reply = { status: 200, body: { data: [], meta: { limit: 200 } } };
    else if (p === "/api/v1/tickets" && req.method() === "GET") reply = m.on.list();
    else if (p === "/api/v1/tickets" && req.method() === "POST") {
      const b = req.postDataJSON() as Record<string, unknown>;
      m.creates.push(b);
      reply = m.on.create();
      // 本物と同じく、作れたら同じ処理で、このタブの下書きと、続きとして出した元の下書き（source_draft_id）を消す
      if (reply.status === 201) {
        const mine = m.drafts.get(who.key);
        for (const k of ["draft_id", "source_draft_id"])
          if (typeof b[k] === "string") {
            mine?.delete(b[k] as string);
            m.usedDrafts.add(`${who.key}|${b[k] as string}`);
          }
      }
      if (m.hold) await m.hold.wait; // 答えを返すのは試験が開けてから
    } else if (p === `/api/v1/tickets/${ID}`) reply = m.on.detail();
    else if (p === "/api/v1/me/ticket-drafts") {
      const mine = m.drafts.get(who.key) ?? new Map();
      m.drafts.set(who.key, mine);
      const failed = req.method() === "POST" ? m.on.saveDraft() : null;
      if (failed) reply = failed;
      else if (req.method() === "POST") {
        const b = req.postDataJSON() as { draft_id: string; body?: unknown; discard?: boolean };
        const held = m.holdSave;
        if (held) {
          m.holdSave = null;
          m.heldSaves.arrived += 1;
          await held.wait; // サーバーで処理されるのは試験が開けてから（その間に作る）
        }
        m.draftSaves.push({ ...b, by: who.key });
        if (held) m.heldSaves.done += 1;
        if (!b.discard && m.usedDrafts.has(`${who.key}|${b.draft_id}`))
          // 本物と同じく、作るときに使った id の保存は残さず、黙って捨てる（201・body と saved_at が null・K-60.md の H2b）
          reply = { status: 201, body: { data: { draft_id: b.draft_id, body: null, saved_at: null } } };
        else {
          if (b.discard) mine.delete(b.draft_id);
          else mine.set(b.draft_id, { body: b.body ?? {}, saved_at: new Date().toISOString() });
          reply = {
            status: 201,
            body: { data: { draft_id: b.draft_id, body: b.body ?? {}, saved_at: new Date().toISOString() } },
          };
        }
      } else
        reply = {
          status: 200,
          body: {
            data: [...mine.entries()].reverse().map(([draft_id, v]) => ({ draft_id, ...v })),
            meta: { limit: mine.size },
          },
        };
    }
    // 止めていた保存は、答える前に画面が移って要求が取り消されていることがある（サーバーでは処理済み・答える先が無い）
    await route
      .fulfill({ status: reply.status, contentType: "application/json", body: JSON.stringify(reply.body) })
      .catch((e: unknown) => {
        if (!/abort|cancel|closed|handled/i.test(String(e))) throw e;
      });
  });
  // v1.0.4 K-1427：優先度の選ぶ欄は会社の優先度のマスタ（listTicketPriorities）を読む。既定の 高・中・低 で答える（後に足した差し替えが先に効く）
  await page.route(/\/api\/v1\/ticket_priorities(\?|$)/, (route: Route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ data: prioritiesTaka(), meta: { limit: 50 } }),
    }),
  );
  return m;
}
export const open = async (page: Page, q = "?new=1", width = 1440) => {
  await page.setViewportSize({ width, height: 1000 });
  const res = await page.goto(`/tickets${q}`);
  expect(res?.status()).toBe(200);
};
export const form = (page: Page) => page.getByRole("region", { name: "チケットを作る" });
export const pick = async (page: Page, label: string, option: string) => {
  await page.getByRole("combobox", { name: label }).click();
  await page.getByRole("option", { name: option, exact: true }).click();
};
export const reasonOf = async (page: Page, label: string) => {
  // v1.0.4 K-1443：開始日・期限は共通の日付の欄 DateField（引き金は button）。理由は欄の下の .k-err の字
  const date = form(page)
    .locator(".k-datefield")
    .filter({ has: page.locator(".k-label", { hasText: label }) });
  if ((await date.count()) > 0) return (await date.locator(".k-err").allInnerTexts()).join(" ");
  const el = page
    .getByRole("textbox", { name: label, exact: true })
    .or(page.getByLabel(label, { exact: true }))
    .first();
  const ids = (await el.getAttribute("aria-describedby")) ?? "";
  const texts = await Promise.all(
    ids
      .split(/\s+/)
      .filter(Boolean)
      .map((id) => page.locator(`[id="${id}"]`).innerText()),
  );
  return texts.join(" ");
};
export const fillAll = async (page: Page, o: { title?: string; due?: string } = {}) => {
  await expect(form(page)).toBeVisible();
  await page.getByRole("textbox", { name: "題名", exact: true }).fill(o.title ?? "請求書を送る");
  await pick(page, "担当者", "山田");
  await fillDue(page, o.due ?? jst(3));
  await writeBody(page, "月末の請求を出す");
};
export const create = (page: Page) => page.getByRole("button", { name: "作る", exact: true });
/** 続きの下書きを読み終えた（読み終えると種別に既定のタスクが入る）。空であることを確かめる前に待つ */
export const loaded = (page: Page) => expect(page.getByRole("combobox", { name: "種別" })).toContainText(/タスク|課題/);
export const titleBox = (page: Page) => page.getByRole("textbox", { name: "題名", exact: true });
/** 「下書きのまま閉じる」（K-1470：下書きはこれを押したときだけ残す） */
export const closeKeep = (page: Page) => page.getByRole("button", { name: "下書きのまま閉じる", exact: true });
/** 下書きから開く（K-1470：続きは /tickets?new=1&draft=<id> で開いたときだけ） */
export const openDraft = (page: Page, id: string) => open(page, `?new=1&draft=${id}`);
/** 書きかけのまま再読み込み・移るときのブラウザの決まった小窓（beforeunload・K-1471）は「離れる」で受ける */
export const acceptLeave = (page: Page) =>
  page.on("dialog", (d) => {
    if (d.type() === "beforeunload") void d.accept();
  });
/** 下書きを残す口（POST /me/ticket-drafts）を数える */
export const draftPostsOf = (page: Page) => {
  const posts: string[] = [];
  page.on("request", (r) => {
    if (r.method() === "POST" && /\/api\/v1\/me\/ticket-drafts$/.test(r.url())) posts.push(r.postData() ?? "");
  });
  return posts;
};
/** この PC に置いた下書きの写しと、タブの下書きの id（kaname.ticket-draft で始まる鍵） */
export const draftCopies = (page: Page) =>
  page.evaluate(() => {
    const out: { store: "local" | "session"; key: string; value: string }[] = [];
    for (const [store, s] of [
      ["local", window.localStorage],
      ["session", window.sessionStorage],
    ] as const)
      for (let i = 0; i < s.length; i++) {
        const key = s.key(i) ?? "";
        if (key.startsWith("kaname.ticket-draft")) out.push({ store, key, value: s.getItem(key) ?? "" });
      }
    return out;
  });
