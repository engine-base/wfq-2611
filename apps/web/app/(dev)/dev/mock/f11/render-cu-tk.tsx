"use client";
// 会社の側のチケットの詳細の下絵の描き手（ゲストに見せる）。値は features/F11/share/ の部品へ渡すだけ。
//   チケットは普通のチケット。違いは「ゲストに見せる」の区画とやり取りの印だけ（2026-11-23 代表の決め answer=6ba09f587792）。
//   K-1454（v1.0.4・answer=995d11b3a16a）で詳細は Notion の頁の形（下絵 v104-notion-page の NotionDetailPage）になり、
//   「ゲストに見せる」の区画は右のパネルから左の列の本文の後（本番は確認項目の後・頁だけ）へ移った（K-1454.md「置き場所を移す表」）。
//   やり取りの印（ChatPanel）は右のパネルのタブ「やり取り」の中に置く。小窓は Shell の外に置く
import type { ReactNode } from "react";
import { Shell, Toaster } from "@/components/k";
import { NotionDetailPage } from "@/features/F4/doc/notion/notion-parts";
import { ChatPanel, SharePanel, ShareDialog, UnshareConfirm } from "@/features/F11/share/views";
import type { Theme } from "@/lib/theme";

const SEIKO = "セイコー株式会社（ゲスト）";
const ME = "高本 聖斗";

function Frame({
  theme,
  share,
  talk,
  dialog,
}: {
  theme: Theme;
  share: ReactNode;
  talk: ReactNode;
  dialog?: ReactNode;
}) {
  return (
    <Toaster>
      <Shell
        role="R1"
        screen="tickets"
        crumbs={[{ label: "EG 営業", href: "/tickets" }, { label: "一覧", href: "/tickets" }, { label: "EG-128" }]}
        workspace={{ name: "ENGINE BASE", initial: "E" }}
        member={{ name: ME, initial: "高" }}
        bridgeConnected
        theme={theme}
      >
        <NotionDetailPage extra={share} talk={talk} />
      </Shell>
      {dialog}
    </Toaster>
  );
}

export function renderTk(id: string, theme: Theme): ReactNode | null {
  const shown = (canChange = true, dialog?: ReactNode) => (
    <Frame
      theme={theme}
      share={<SharePanel shown={[SEIKO]} canChange={canChange} />}
      talk={<ChatPanel shared />}
      dialog={dialog}
    />
  );
  const priv = (dialog?: ReactNode) => (
    <Frame theme={theme} share={<SharePanel />} talk={<ChatPanel />} dialog={dialog} />
  );
  switch (id) {
    case "tk-private":
      return priv();
    case "tk-share":
      return priv(<ShareDialog />);
    case "tk-share-empty":
      return priv(<ShareDialog phase="none" picked={[]} />);
    case "tk-share-saving":
      return priv(<ShareDialog phase="saving" />);
    case "tk-share-failed":
      return priv(<ShareDialog phase="failed" />);
    case "tk-shown":
      return shown();
    case "tk-shown-readonly":
      return shown(false);
    case "tk-unshare":
      return shown(true, <UnshareConfirm />);
    case "tk-from-request":
      return (
        <Frame
          theme={theme}
          share={<SharePanel shown={[SEIKO]} />}
          talk={<ChatPanel shared fromRequest />}
        />
      );
    default:
      return null;
  }
}
