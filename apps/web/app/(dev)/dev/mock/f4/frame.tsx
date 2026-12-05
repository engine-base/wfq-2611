"use client";
// 段 5 の下絵の共通の枠と見本の値（作る面・詳細の両方が使う）。今の本線の外枠（Shell）をここで組む。
//   詳細（DetailFrame）は K-1454 の本番の詳細（ticket-detail.tsx・Notion の頁の作法）と同じ器の NotionDetailPage に、
//   上の行の操作・本文・子チケットとつながりのカードを差し込む（K-1454 の範囲の回 4 回目・PM の決め：下絵の詳細の枠を本番の形に）
import { useEffect, type ReactNode } from "react";
import { Prose, Shell, Toaster, useNotify, type Crumb, type Group } from "@/components/k";
import { InertButton } from "@/features/F4/create-ticket/detail-head";
import { NotionDetailPage } from "@/features/F4/doc/notion/notion-parts";
import { NotionBody } from "../f5/states/notion-frame";
import "@/features/F4/create-ticket/create-ticket.css";
import "@/features/F4/create-ticket/ticket-detail.css";
import type { Theme } from "@/lib/theme";

// ---------------------------------------------------------------- 見本の値（全部の状態で同じ人・同じチケットにそろえる）
export const ME = { id: "taka", name: "高本", full: "高本 聖斗", initial: "高" } as const;
export const TICKET = {
  number: "EG-119",
  title: "問い合わせ（山田様）に一次返信する",
  created_at: "2026-11-20T00:40:00Z",
  start_on: "2026-11-20",
  due_on: "2026-11-27",
};
export const KIND = { name: "タスク", color: "#22345C" };
export const STAGE = { key: "doing", name: "作業中" };
export const GROUPS: Group[] = [
  { code: "EG", name: "営業", href: "/tickets?scope=eg", pending: true, tone: "teal" },
  { code: "JD", name: "受託開発", href: "/tickets?scope=jd", pending: true, tone: "plum" },
];
/** 詳細の見本の区画（種別タスクの先頭 2 つ＋実施事項） */
export const SECTIONS = [
  { key: "goal", label: "目的", text: "山田様の問い合わせ（保守の範囲）に、今日中に一次返信する" },
  { key: "done", label: "完了の条件", text: "山田様に一次返信のメールが届いている\n詳しい回答の期日を伝えている" },
];

// ---------------------------------------------------------------- 画面の組み立て
export function Frame({
  theme,
  crumbs,
  children,
  dialog,
}: {
  theme: Theme;
  crumbs: Crumb[];
  children: ReactNode;
  dialog?: ReactNode;
}) {
  return (
    <Toaster>
      <Shell
        role="R1"
        screen="tickets"
        crumbs={crumbs}
        workspace={{ name: "ENGINE BASE", initial: "E" }}
        member={{ name: ME.name, initial: ME.initial, id: "taka" }}
        groups={GROUPS}
        badges={{}}
        bridgeConnected={false}
        theme={theme}
      >
        {children}
      </Shell>
      {dialog}
    </Toaster>
  );
}

/** 小さな知らせ。開いたときに 1 回出す */
export function Toast({ title }: { title: string }) {
  const notify = useNotify();
  useEffect(() => {
    notify(title);
  }, [notify, title]);
  return null;
}

export interface DetailFrameProps {
  theme: Theme;
  /** 本文の区画の並び（無ければ見本の 2 区画を読むだけで出す） */
  doc?: ReactNode;
  /** 上の行の「…」の差し込み（無ければ押せない「…」） */
  more?: ReactNode;
  /** 上の行の「…」の左の入口（more も無ければ本番の並び：複製・版と差分・AI に任せる・完了にする・…） */
  headActs?: ReactNode;
  /** 子・つながりの区画（無ければ押せない 2 つのボタン） */
  links?: ReactNode;
  dialog?: ReactNode;
  toast?: string;
}

/** チケットの詳細（本番 ticket-detail.tsx と同じ器：左の列に上の行・題名・属性・本文、列の後に子チケット・つながり、右にパネル） */
export function DetailFrame({ theme, doc, more, headActs, links, dialog, toast }: DetailFrameProps) {
  return (
    <Frame
      theme={theme}
      crumbs={[{ label: "チケット", href: "/tickets" }, { label: TICKET.number }]}
      dialog={
        <>
          {dialog}
          {toast ? <Toast title={toast} /> : null}
        </>
      }
    >
      <NotionDetailPage
        title={TICKET.title}
        slots={{
          // 入口か「…」を差し込む状態だけ上の行の操作を替える（無ければ NotionDetailPage の本番の並び）
          ...(headActs || more
            ? {
                acts: (
                  <>
                    {headActs}
                    {more ?? (
                      <InertButton label="ほかの操作" size="sm" className="k-detail-more">
                        …
                      </InertButton>
                    )}
                  </>
                ),
              }
            : {}),
          doc: (
            <NotionBody>
              {doc ??
                SECTIONS.map((s) => (
                  <section key={s.key} className="k-section" aria-label={s.label}>
                    <h2 id={`sec-${s.key}`}>{s.label}</h2>
                    <Prose>{s.text}</Prose>
                  </section>
                ))}
            </NotionBody>
          ),
          after: links ?? (
            <section className="k-detail-links" aria-label="子チケット・つながり">
              <div className="k-detail-links-head">
                <h2>子チケット・つながり</h2>
                <InertButton size="sm">子を足す</InertButton>
                <InertButton size="sm">つながりを足す</InertButton>
              </div>
            </section>
          ),
        }}
      />
    </Frame>
  );
}
