"use client";
// v1.0.4 の下絵（代表の要望 R6・R7・R10・R11）。部品先行（design-system §8）：本番の部品だけを並べる。K-1410 が本線に運ぶ。
//   R6・R11：チケットを押すと ① 右の窓 → ② 中央の窓 → ③ 全画面の頁（features/F4/ticket-peek）。入口は自分に関わるもの・一覧・カレンダー・ガントの 4 つ。
//     自分に関わるもの・カレンダー・ガントの入口は段 8 の下絵（/dev/mock/f7 の f7-mine・f7-calendar・f7-gantt）をそのまま背に敷く。
//   R10：ホバーの面（一覧の行・窓の頭）。R7：概要でグループを選んでいない（features/F7/overview/pick-group・作れる役には「＋ グループを作る」・answer=c7917e261133）。
//   読み込み中（R9・R13）の状態は別の置き場 /dev/mock/v104-loading（CS-A の葉が運ぶ）。
//   1 つの id ＝ 1 つの状態。状態の並びは { id, screen, label, ticket, leaf } の順と引用符を崩さない（機械が読む）
import { Bot } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { Button, Shell, Toaster, type Crumb } from "@/components/k";
import { DetailMeta, DetailTop, InertButton } from "@/features/F4/create-ticket/detail-head";
import "@/features/F4/create-ticket/create-ticket.css";
import "@/features/F4/create-ticket/ticket-detail.css";
import { MoreMenu } from "@/features/F4/detail-more/views";
import { ItemsPanel } from "@/features/F4/doc/detail-views";
import { InlineTitle } from "@/features/F4/doc/notion/notion-parts";
import { BodyView, FreeDoc, SPEC_DETAIL } from "@/features/F4/doc/views";
import { ListSearch } from "@/features/F4/ticket-list/list-filter";
import { ListTable } from "@/features/F4/ticket-list/list-table";
import { ListViews } from "@/features/F4/ticket-list/list-views";
import "@/features/F4/ticket-list/ticket-list.css";
import type { ListItem } from "@/features/F4/ticket-list/use-ticket-list";
import { TicketPeek, type PeekPlace } from "@/features/F4/ticket-peek/ticket-peek";
import { OverviewPickGroup } from "@/features/F7/overview/pick-group";
import { COLUMNS, GROUPS, GROUP_ROWS, NOOP } from "@/features/F7/saved/sample";
import type { Theme } from "@/lib/theme";
import { MOCKS as F7_MOCKS } from "../f7/mocks";

export interface MockEntry {
  id: string;
  screen: "tickets";
  label: string;
  ticket: string;
  leaf: string;
}

// prettier-ignore
export const MOCKS: readonly MockEntry[] = [
  { id: "v104-peek-mine", screen: "tickets", label: "① 右の窓：自分に関わるものから開いた", ticket: "K-1411", leaf: "K-1411" },
  { id: "v104-peek-all", screen: "tickets", label: "① 右の窓：一覧から開いた", ticket: "K-1415", leaf: "K-1415" },
  { id: "v104-peek-calendar", screen: "tickets", label: "① 右の窓：カレンダーから開いた", ticket: "K-1412", leaf: "K-1412" },
  { id: "v104-peek-gantt", screen: "tickets", label: "① 右の窓：ガントから開いた", ticket: "K-1412", leaf: "K-1412" },
  { id: "v104-peek-center", screen: "tickets", label: "② 中央の窓（① の「中央で開く」の後）", ticket: "K-1411", leaf: "K-1411" },
  { id: "v104-page", screen: "tickets", label: "③ 全画面の詳細（② の「このチケットに移動する」の後）", ticket: "K-1410", leaf: "K-1410" },
  { id: "v104-list", screen: "tickets", label: "一覧（右の窓を閉じた後）", ticket: "K-1411", leaf: "K-1411" },
  { id: "v104-hover-list", screen: "tickets", label: "ホバー：一覧の行（面を行の線と端から離す）", ticket: "K-1413", leaf: "K-1413" },
  { id: "v104-hover-peek", screen: "tickets", label: "ホバー：右の窓の頭の ×", ticket: "K-1413", leaf: "K-1413" },
  { id: "v104-hover-center", screen: "tickets", label: "ホバー：中央の窓の「このチケットに移動する」", ticket: "K-1413", leaf: "K-1413" },
  { id: "v104-overview-empty", screen: "tickets", label: "概要：グループを選んでいない（作れる役）", ticket: "K-1414", leaf: "K-1414" },
  { id: "v104-overview-none", screen: "tickets", label: "概要：会社にグループが 1 つも無い（作れる役）", ticket: "K-1414", leaf: "K-1414" },
];

const BASE = "/dev/mock/v104-detail";
const at = (id: string): string => `${BASE}/${id}`;

/** 見本のチケット（本文の見本 FreeDoc と右のパネルの見本にそろえる） */
const TITLE = "セイコー商事の 11 月分の請求書を送る";
const TICKET = {
  number: "EG-128",
  title: TITLE,
  created_at: "2026-11-20T08:44:00Z",
  start_on: "2026-11-21",
  due_on: "2026-12-01",
};
const KIND = { name: "タスク", color: "#22345C" };
const STAGE = { key: "doing", name: "作業中" };

/** 一覧の行：先頭の 1 行を見本のチケットに合わせる（元の見本は変えずに写しを作る） */
const ROWS: ListItem[] = GROUP_ROWS.map((r, i) =>
  i === 0
    ? {
        ...r,
        title: TITLE,
        stage: { id: "stage-doing", name: STAGE.name, key: STAGE.key },
        due_on: TICKET.due_on,
        overdue: true,
      }
    : r,
);

function Frame({
  theme,
  crumbs,
  children,
  groups = GROUPS,
}: {
  theme: Theme;
  crumbs: Crumb[];
  children: ReactNode;
  /** 左のメニューのグループ（会社にグループが無い形は []） */
  groups?: typeof GROUPS;
}) {
  return (
    <Toaster>
      <Shell
        role="R1"
        workspace={{ name: "ENGINE BASE", initial: "E" }}
        member={{ name: "高本", initial: "高" }}
        groups={groups}
        badges={{ approvals: 2 }}
        notices={3}
        onCreate={NOOP}
        screen="tickets"
        crumbs={crumbs}
        bridgeConnected
        theme={theme}
      >
        {children}
      </Shell>
    </Toaster>
  );
}

/** 一覧の頭（今の list-page.tsx の ListHead と同じクラスと並び） */
function ListHead({ view, scoped }: { view: "all" | "overview"; scoped: boolean }) {
  return (
    <header className="k-page-head k-list-head">
      <div className="k-list-head-row">
        {scoped ? (
          <span className="k-list-scope-mark" data-tone="teal" aria-hidden="true">
            EG
          </span>
        ) : null}
        <h1 id="tickets-title">{scoped ? "営業" : "チケット"}</h1>
        <span className="k-list-dim">{scoped ? "（EG）" : "すべてのグループ"}</span>
      </div>
      <ListViews view={view} />
    </header>
  );
}

function ListPage({ theme, openRow = false }: { theme: Theme; openRow?: boolean }) {
  return (
    <Frame theme={theme} crumbs={[{ label: "営業", href: "/tickets?scope=eg" }, { label: "一覧" }]}>
      <div className="k-root k-list-page">
        <ListHead view="all" scoped />
        <div className="k-list-body">
          <section className="k-list-main" aria-labelledby="tickets-title">
            <ListSearch onQuery={NOOP} />
            <div className="k-list-panel">
              <div className="k-list-filter" role="group" aria-label="一覧の道具">
                <span className="k-list-dim" data-value />
                <span className="k-list-tools">
                  <span className="k-list-tool" aria-disabled="true" title="まとめて操作（準備中）">
                    まとめて操作
                  </span>
                  <span className="k-list-tool" aria-disabled="true" title="CSV で取り込む（準備中）">
                    CSV で取り込む
                  </span>
                  <button type="button" className="k-list-tool">
                    表示設定
                  </button>
                </span>
              </div>
              <ListTable
                rows={ROWS}
                columns={COLUMNS}
                sections={false}
                selectable
                openId={openRow ? (ROWS[0]?.id ?? null) : null}
                hasMore={false}
                loadingMore={false}
                moreError={null}
                onMore={NOOP}
              />
            </div>
          </section>
        </div>
      </div>
    </Frame>
  );
}

/** 窓の中身：本番の窓（ticket-detail.tsx の layout="side"・K-1454 の Notion の作法）と同じ器と部品。
 *  div.k-detail.k-detail-side ＞ section.k-root ＞ article.k-nticket に、上の行 DetailTop（窓では操作なし）→ 題名 h2.k-ntitle.k-list-detail-title → 本文 */
function PeekContent() {
  return (
    <div className="k-detail k-detail-side">
      <section className="k-root" aria-labelledby="ticket-side-title">
        <article className="k-nticket">
          <DetailTop number={TICKET.number} createdAt={TICKET.created_at} />
          <InlineTitle
            id="ticket-side-title"
            value={TITLE}
            level={2}
            editable={false}
            className="k-list-detail-title"
          />
          <BodyView>
            <FreeDoc />
          </BodyView>
        </article>
      </section>
    </div>
  );
}

function Peek({ place, closeTo }: { place: PeekPlace; closeTo: string }) {
  const router = useRouter();
  return (
    <TicketPeek
      place={place}
      open
      onOpenChange={(o) => {
        if (!o) router.push(closeTo as never);
      }}
      onExpand={() => router.push(at("v104-peek-center") as never)}
      pageHref={at("v104-page")}
      label={`${TICKET.number} ${TITLE}`}
      // 「…」は詳細の頁と同じ並び（answer=202d095f085f）。下絵は押しても何も起きない
      more={<MoreMenu onDuplicate={NOOP} onVersions={NOOP} />}
    >
      <PeekContent />
    </TicketPeek>
  );
}

/** 撮るための印：描けた後に、ホバーしている形の印を 1 つ付ける（下絵だけ。本番は :hover） */
function HoverMark({ selector }: { selector: string }) {
  useEffect(() => {
    let tries = 0;
    let raf = 0;
    const mark = () => {
      const el = document.querySelector(selector);
      if (el) {
        el.setAttribute("data-hover", "");
        return;
      }
      if (tries++ < 120) raf = requestAnimationFrame(mark);
    };
    raf = requestAnimationFrame(mark);
    return () => cancelAnimationFrame(raf);
  }, [selector]);
  return null;
}

/** 段 8 の下絵の 1 枚を背に敷く（自分に関わるもの・カレンダー・ガント） */
function f7(id: string, theme: Theme): ReactNode {
  const m = F7_MOCKS.find((x) => x.id === id);
  return m ? m.render(theme) : <p>段 8 の下絵が見つかりません：{id}</p>;
}

/** 全画面の詳細（今の本番の /tickets/[id] と同じ並び） */
function FullPage({ theme }: { theme: Theme }) {
  return (
    <Frame theme={theme} crumbs={[{ label: "チケット", href: at("v104-list") }, { label: TICKET.number }]}>
      <div className="k-detail">
        <section className="k-root k-page" aria-labelledby="ticket-title">
          <article className="k-detail-card">
            <DetailMeta ticket={TICKET} kind={KIND} stage={STAGE} />
            <header className="k-page-head">
              <div className="k-detail-title">
                <h1 id="ticket-title" title={TITLE}>
                  {TITLE}
                </h1>
              </div>
              <div className="k-page-acts">
                <InertButton>複製</InertButton>
                <InertButton>版と差分</InertButton>
                <InertButton>
                  <Bot size={13} aria-hidden="true" />
                  AI に任せる
                </InertButton>
                <Button className="k-f4d-done">完了にする</Button>
                <InertButton label="ほかの操作" className="k-detail-more">
                  …
                </InertButton>
              </div>
            </header>
            <BodyView>
              <FreeDoc />
            </BodyView>
          </article>
        </section>
        <ItemsPanel specs={SPEC_DETAIL} specsOpen={false} />
      </div>
    </Frame>
  );
}

function OverviewEmpty({ theme, none = false }: { theme: Theme; none?: boolean }) {
  return (
    <Frame
      theme={theme}
      crumbs={[{ label: "チケット", href: "/tickets" }, { label: "概要" }]}
      groups={none ? [] : GROUPS}
    >
      <div className="k-root k-list-page">
        <ListHead view="overview" scoped={false} />
        <OverviewPickGroup
          groups={
            none
              ? []
              : [
                  { id: "eg", code: "EG", name: "営業", count: 18, tone: "teal" },
                  { id: "jd", code: "JD", name: "受託開発", count: 42, tone: "plum" },
                  { id: "kr", code: "KR", name: "経理", count: 9, tone: "amber" },
                ]
          }
          hrefOf={(id) => `/tickets?view=overview&scope=${id}`}
          createHref="/members?add=group"
        />
      </div>
    </Frame>
  );
}

export function MockView({ id, theme }: { id: string; theme: Theme }) {
  switch (id) {
    case "v104-peek-mine":
      return (
        <>
          {f7("f7-mine", theme)}
          <Peek place="side" closeTo="/dev/mock/f7/f7-mine" />
        </>
      );
    case "v104-peek-all":
      return (
        <>
          <ListPage theme={theme} openRow />
          <Peek place="side" closeTo={at("v104-list")} />
        </>
      );
    case "v104-peek-calendar":
      return (
        <>
          {f7("f7-calendar", theme)}
          <Peek place="side" closeTo="/dev/mock/f7/f7-calendar" />
        </>
      );
    case "v104-peek-gantt":
      return (
        <>
          {f7("f7-gantt", theme)}
          <Peek place="side" closeTo="/dev/mock/f7/f7-gantt" />
        </>
      );
    case "v104-peek-center":
      return (
        <>
          <ListPage theme={theme} openRow />
          <Peek place="center" closeTo={at("v104-list")} />
        </>
      );
    case "v104-page":
      return <FullPage theme={theme} />;
    case "v104-list":
      return <ListPage theme={theme} />;
    case "v104-hover-list":
      return (
        <>
          <ListPage theme={theme} />
          <HoverMark selector=".k-list-table tbody tr[data-ticket]:nth-of-type(3)" />
        </>
      );
    case "v104-hover-peek":
      return (
        <>
          <ListPage theme={theme} openRow />
          <Peek place="side" closeTo={at("v104-list")} />
          <HoverMark selector='.k-peek-head .k-peek-icon[aria-label="閉じる"]' />
        </>
      );
    case "v104-hover-center":
      return (
        <>
          <ListPage theme={theme} openRow />
          <Peek place="center" closeTo={at("v104-list")} />
          <HoverMark selector=".k-peek-head a.k-peek-act" />
        </>
      );
    case "v104-overview-empty":
      return <OverviewEmpty theme={theme} />;
    case "v104-overview-none":
      return <OverviewEmpty theme={theme} none />;
    default:
      return <p>この状態はまだありません：{id}</p>;
  }
}
