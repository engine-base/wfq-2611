"use client";
// 段 5 の下絵 v2 に足した状態の描き分け（2026-11-22・葉を書く途中で出た「下絵に無い小さな画面」）。持っていない id は null を返す。
//   本物と同じ部品（components/k・features/F4/doc）に決めた値を渡して並べるだけ。口は呼ばない。状態の一覧は ./mocks.tsx の MOCKS
import { Bot } from "lucide-react";
import type { ReactNode } from "react";
import type { Theme } from "@/lib/theme";
import { Button } from "@/components/k";
import { Frame, Toast } from "../f4/frame";
import { NotionDetailPage } from "@/features/F4/doc/notion/notion-parts";
import "@/features/F4/body-edit/body-edit.css";
import { InertButton } from "@/features/F4/create-ticket/detail-head";
import { MoreMenu } from "@/features/F4/detail-more/views";
import { BodyView, CreateForm, FreeDoc, SPEC_DETAIL, SPEC_LINES } from "@/features/F4/doc/views";
import { DetailPage, VersionsHead, VersionsView } from "@/features/F4/doc/detail-views";
import { EditorDemo, type EditorPiece } from "@/features/F4/doc/editor-views";
import { CreateHeadFull, GroupField, RequiredTypes } from "@/features/F4/doc/create-views";
import { CHOSEN_LINKS, LinksView, NotionCreateForm } from "./notion-create";
import {
  ConflictBand,
  DiscardDialog,
  EditBandMark,
  EnterButton,
  FailBox,
  SessionLostBand,
  SpecAddErrorDialog,
  SpecsItemV3,
  itemOverrides,
} from "@/features/F4/doc/detail-extra";

const FILLED = "セイコー商事の 11 月分の請求書を送る";
const CRUMBS = [{ label: "チケット", href: "/tickets" }, { label: "チケットを作る" }];
const EDITORS: Record<string, EditorPiece> = {
  "f4v2-editor-image-off": "base",
  "f4v2-editor-link": "link",
  "f4v2-editor-link-error": "link-error",
  "f4v2-editor-color": "color",
  "f4v2-editor-table": "table",
  "f4v2-editor-paste-fail": "paste-fail",
};

function create(theme: Theme, props: Partial<Parameters<typeof CreateForm>[0]> = {}, dialog?: ReactNode): ReactNode {
  return (
    <Frame theme={theme} crumbs={CRUMBS} dialog={dialog}>
      <div className="k-root">
        <CreateForm titleValue={FILLED} body="free" specs={SPEC_LINES} head={<CreateHeadFull />} {...props} />
      </div>
    </Frame>
  );
}

/** K-1460 の作る面（頭・会話の無い器・欄）。器の並びは本番の作る面と同じ（.k-create-page の中に頭と section.k-create-wrap） */
function notionCreate(theme: Theme, links: ReactNode): ReactNode {
  return (
    <Frame theme={theme} crumbs={CRUMBS}>
      <div className="k-root k-create-page">
        <CreateHeadFull />
        <section className="k-create-wrap" aria-label="チケットを作る">
          <NotionCreateForm title={FILLED} links={links} />
        </section>
      </div>
    </Frame>
  );
}

const DETAIL_ACTS = (
  <>
    <InertButton>複製</InertButton>
    <InertButton>版と差分</InertButton>
    <InertButton>
      <Bot size={13} aria-hidden="true" />
      AI に任せる
    </InertButton>
    <Button className="k-f4d-done">完了にする</Button>
  </>
);

interface DetailOpts {
  theme: Theme;
  dialog?: ReactNode;
  acts?: ReactNode;
  panel?: Parameters<typeof DetailPage>[0]["panel"];
  open?: boolean;
  body?: ReactNode;
  /** 本文の上に並べる帯・箱 */
  above?: ReactNode;
  writing?: boolean;
  enter?: ReactNode;
  empty?: boolean;
}

function detail(o: DetailOpts): ReactNode {
  const { theme, dialog, acts, panel, open = false, body, above, writing = false, enter, empty = false } = o;
  return (
    <DetailPage
      theme={theme}
      specs={SPEC_DETAIL}
      specsOpen={open}
      {...(dialog ? { dialog } : {})}
      {...(acts ? { acts } : {})}
      {...(panel ? { panel } : {})}
    >
      {above}
      <BodyView writing={writing} {...(enter ? { enter } : {})}>
        {empty ? <p className="k-f4d-hint">本文はまだ書かれていません</p> : (body ?? <FreeDoc writing={writing} />)}
      </BodyView>
    </DetailPage>
  );
}

/** 本文を直す形（K-447）：本番と同じ K-1454 の詳細の器（NotionDetailPage・帯・確かめの箱は列の中・本文の上）に、本文の場所だけ差し込む
 *  （K-1454 の範囲の回 4 回目・PM の決め：下絵の詳細の枠を本番の形に）。直している間は上の行の操作を引っ込める（本番の body-edit.css） */
export function editDetail(o: {
  theme: Theme;
  dialog?: ReactNode;
  above?: ReactNode;
  writing?: boolean;
  enter?: ReactNode;
}): ReactNode {
  const { theme, dialog, above, writing = false, enter } = o;
  return (
    <Frame theme={theme} crumbs={[{ label: "チケット", href: "/tickets" }, { label: "EG-119" }]} dialog={dialog}>
      <NotionDetailPage
        slots={{
          ...(writing ? { acts: <></> } : {}),
          doc: (
            <div className="k-f4d-bodyedit">
              {above}
              <BodyView writing={writing} {...(enter ? { enter } : {})}>
                <FreeDoc writing={writing} />
              </BodyView>
            </div>
          ),
        }}
      />
    </Frame>
  );
}

const SPEC_EDIT_PANEL = {
  specsSlot: (
    <SpecsItemV3
      mode="detail"
      lines={SPEC_DETAIL}
      editing="送る前に文面を目で見る"
      editText="送る前に文面を目で見て、宛先を確かめる"
      compact
    />
  ),
};

export function renderMore(id: string, theme: Theme): ReactNode | null {
  const piece = EDITORS[id];
  if (piece) return create(theme, { editor: <EditorDemo piece={piece} /> });
  switch (id) {
    case "f4v2-create-head":
      return create(theme);
    case "f4v2-create-group":
      return create(theme, { group: <GroupField /> });
    case "f4v2-create-specs":
      return create(theme, { specsSlot: <SpecsItemV3 mode="create" lines={SPEC_LINES} /> });
    case "f4v2-create-missing-types":
      return create(theme, {
        titleValue: "",
        body: "template",
        specs: [],
        customSlot: <RequiredTypes />,
        errors: { title: "題名を書いてください" },
      });
    // つながりの 2 つは K-1460 の作る面（Notion の形・answer=f5333bdd04b5）で描く：つながりは本文の箱の外の .k-f4d-links（./notion-create.tsx）
    case "f4v2-create-links":
      return notionCreate(theme, <LinksView rows={CHOSEN_LINKS} />);
    case "f4v2-create-link-add":
      // 足した行は無し・候補は「保守」に当たる 2 件（2026-11-28 決める人 answer=13cf83d4f60d）
      return notionCreate(theme, <LinksView rows={[]} adding={FILLED} />);
    case "f4v2-detail-item-edit":
      return detail({ theme, panel: { overrides: itemOverrides("edit") } });
    case "f4v2-detail-item-error":
      return detail({ theme, panel: { overrides: itemOverrides("error") } });
    case "f4v2-spec-edit":
      return detail({ theme, open: true, panel: SPEC_EDIT_PANEL });
    case "f4v2-spec-add-error":
      return detail({
        theme,
        open: true,
        dialog: <SpecAddErrorDialog />,
        panel: { specsSlot: <SpecsItemV3 mode="detail" lines={SPEC_DETAIL} compact /> },
      });
    case "f4v2-detail-more":
      return detail({
        theme,
        panel: { group: true },
        acts: (
          <>
            {DETAIL_ACTS}
            <MoreMenu defaultOpen />
          </>
        ),
      });
    case "f4v2-body-read":
      return detail({ theme, body: <FreeDoc long /> });
    case "f4v2-detail-empty":
      return detail({ theme, empty: true, enter: <EnterButton /> });
    case "f4v2-detail-edit-enter":
      return editDetail({ theme, enter: <EnterButton /> });
    case "f4v2-detail-edit-discard":
      return editDetail({ theme, writing: true, above: <EditBandMark />, dialog: <DiscardDialog /> });
    case "f4v2-detail-edit-conflict":
      return editDetail({
        theme,
        writing: true,
        above: (
          <>
            <EditBandMark />
            <ConflictBand />
          </>
        ),
      });
    case "f4v2-detail-edit-session":
      return editDetail({
        theme,
        writing: true,
        above: (
          <>
            <EditBandMark />
            <SessionLostBand />
          </>
        ),
      });
    case "f4v2-detail-edit-failed":
      return editDetail({
        theme,
        writing: true,
        above: (
          <>
            <EditBandMark failed />
            <FailBox />
          </>
        ),
      });
    case "f4v2-versions-items-restored":
      return (
        <Frame
          theme={theme}
          crumbs={[{ label: "チケット", href: "/tickets" }, { label: "EG-119" }, { label: "版と差分" }]}
          dialog={<Toast title="項目の変更を版 2 の形に戻しました" />}
        >
          <div className="k-root k-page">
            <VersionsHead />
            <VersionsView field="項目の変更" restored />
          </div>
        </Frame>
      );
    default:
      return null;
  }
}
