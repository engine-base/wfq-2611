"use client";
// 作る面（create-ticket.tsx）の小さな部品と決め（K-1471 で create-ticket.tsx から分けた・ふるまいは同じ）。
//   入口と同じ形の確かめ（checkForm）・誤りの欄の焦点の先・AI の案の印・ファイルを置く枠・状態と節目の読み直し・作る／閉じるの答えの知らせ
import type { DragEvent } from "react";
import { Plus } from "lucide-react";
import type { Doc } from "@kaname/contracts";
import { Badge, Button, Callout, ErrorState } from "@/components/k";
import { errorText } from "@/components/k/error-of";
import { parseNumber } from "@/features/F4/items/field-values";
import type { DraftBody } from "./draft";
import type { DraftKey, DraftNow } from "@/features/F5/room/draft-words";

export type Fields = Record<string, string>;
const TITLE_MAX = 200;
/** 送る内容が 1MB を超えたときの文（入口の 413 の message と同じ・D-130.1・D-130.5） */
export const TOO_LARGE = "送る内容が大きすぎます";
export const FORM_ID = "k-create-form";
/** 共通の選ぶ欄（KSelect）の欄の鍵 → 項目名（誤りの欄の引き金を label の id と aria-labelledby で探す・K-1442） */
const KSELECT_LABEL: Readonly<Record<string, string>> = {
  scope_id: "グループ",
  kind_id: "種別",
  assignee_member_id: "担当者",
  stage_id: "状態",
  milestone_id: "節目",
};
export const GONE_NOTE = {
  stage: "選んでいた状態は消されたため、既定に戻しました",
  milestone: "選んでいた節目は消されたため、既定に戻しました",
} as const;
export const todayJst = () => new Date(Date.now() + 9 * 3600_000).toISOString().slice(0, 10);

/** 入口と同じ形の確かめ（画面でも先に止める。サーバーが最後の砦）。優先度の理由・予定時間・会社の項目は K-569 の checkFields が見る */
export function checkForm(d: DraftBody, today = todayJst()): Fields {
  const f: Fields = {};
  const title = (d.title ?? "").normalize("NFKC").trim();
  if (!title) f["title"] = "題名を入れてください";
  else if ([...title].length > TITLE_MAX) f["title"] = `題名は ${TITLE_MAX} 文字までです`;
  if (!d.scope_id) f["scope_id"] = "グループを選んでください";
  if (!d.kind_id) f["kind_id"] = "種別を選んでください";
  if (!d.assignee_member_id) f["assignee_member_id"] = "担当者を選んでください";
  if (!d.due_on) f["due_on"] = "期限を入れてください";
  else if (d.due_on < today) f["due_on"] = errorText("E-VAL-012").entry.message;
  if (d.start_on && d.due_on && d.start_on > d.due_on) f["start_on"] = "開始は期限より前の日にしてください";
  return f;
}

/** 予定時間（時間の字）を作る口の分に直す。空・数でなければ送らない */
export const toMinutes = (h: string | undefined): number | null => {
  const n = h ? parseNumber(h) : null;
  return n === null ? null : Math.round(n * 60);
};

/** 本文の字を、段落ごとの文書の木に（空の行は空の段落）。薄い節は持たない */
export function docOfText(text: string): Doc {
  return {
    type: "doc",
    content: text
      .split("\n")
      .map((line) => (line ? { type: "paragraph", content: [{ type: "text", text: line }] } : { type: "paragraph" })),
  } as unknown as Doc;
}

/** 誤りの欄の、キーボードの場所を移す先。KSelect は項目名の label の id を aria-labelledby に持つ引き金、
 *  日付は DateField の引き金（K-1443）、どちらも無い鍵だけ名前の付いた入力 */
export function focusTargetOf(key: string): HTMLElement | null {
  const form = document.getElementById(FORM_ID);
  if (!form) return null;
  const label = KSELECT_LABEL[key];
  if (label) {
    for (const box of form.querySelectorAll<HTMLElement>(".k-kselect")) {
      const l = box.querySelector<HTMLElement>(".k-label");
      if (!l?.id || !(l.textContent ?? "").trim().startsWith(label)) continue;
      const hit = [...box.querySelectorAll<HTMLElement>('[role="combobox"], .k-kselect-trigger')].find((el) =>
        (el.getAttribute("aria-labelledby") ?? "").split(/\s+/).includes(l.id),
      );
      if (hit) return hit;
    }
  }
  const date = form.querySelector<HTMLElement>(`.k-datefield:has(#${key}-label) .k-datefield-trigger`);
  return date ?? form.querySelector<HTMLElement>(`[name="${key}"]:not([aria-hidden="true"])`);
}

/** 欄の中身を比べる鍵（印を出す元・K-777） */
export function markKey(v: DraftNow, k: DraftKey): string {
  return k === "checks" ? JSON.stringify(v.checks) : v[k];
}

/** 状態・節目の口が読めなかったときの欄の下の知らせ（作る面は止めない・K-1442） */
export function MasterRetry({ what, onRetry }: { what: string; onRetry: () => void }) {
  return (
    <Callout tone="danger">
      {what}を読めませんでした
      <Button variant="outlined" size="sm" type="button" onClick={onRetry}>
        もう一度読む
      </Button>
    </Callout>
  );
}

/** 節目を作る所（チケットの設定の節目のタブ・K-1493） */
const MILESTONE_SETTINGS = "/workspace/ticket-settings?tab=milestones";

/** 節目の一覧の足の「節目を作る」（節目を作れる役のときだけ出す・D-128.213） */
export function MilestoneFoot() {
  return (
    <Button
      variant="ghost"
      size="sm"
      type="button"
      icon={<Plus size={14} />}
      onClick={() => window.location.assign(MILESTONE_SETTINGS)}
    >
      節目を作る
    </Button>
  );
}

/** AI の案を入れた欄の印：入れたときの中身と今の中身が同じなら「AI の案」・違えば「直しました」（K-777） */
export function FieldMark({ applied, now }: { applied: string | undefined; now: string }) {
  if (applied === undefined) return null;
  const ai = applied === now;
  return <Badge tone={ai ? "ai" : "neutral"}>{ai ? "AI の案" : "直しました"}</Badge>;
}

/** ファイルを置く枠（まだ使えない・D-145.7）。落としてもブラウザがファイルを開いて画面を離れないよう、既定の動きだけ止める */
export function DropOff() {
  const stop = (e: DragEvent) => e.preventDefault();
  return (
    <div
      className="k-create-drop"
      role="group"
      aria-label="ファイルを置く"
      aria-disabled="true"
      onDragOver={stop}
      onDrop={stop}
    >
      ファイルをここに置くか、貼り付ける
      <Button variant="outlined" size="sm" disabled title="ファイルを選ぶ（まだ使えません）">
        ファイルを選ぶ
      </Button>
    </div>
  );
}

/** 「下書きのまま閉じる」の答えの知らせ（もう一度押すと前の知らせは消す・K1470-UI-011） */
export type KeepNote = { kind: "failed" } | { kind: "used" } | null;

interface CreateNotesProps {
  wait: number | null;
  tooLarge: string | null;
  keepNote: KeepNote;
  box: string | null;
}

/** 作る・下書きのまま閉じるの答えの知らせ（form の終わり・書いたものは残す） */
export function CreateNotes({ wait, tooLarge, keepNote, box }: CreateNotesProps) {
  return (
    <>
      {wait !== null ? (
        <Callout tone="warn" title="少し待ってください">
          続けて作りました。{wait} 秒たってから、もう一度押してください。書いたものは残っています。
        </Callout>
      ) : null}
      {tooLarge !== null ? (
        <Callout tone="danger" title={tooLarge}>
          書いたものはこの画面に残っています。本文を短くしてから、もう一度「作る」を押してください。
        </Callout>
      ) : null}
      {keepNote?.kind === "failed" ? (
        <Callout tone="danger" title="下書きを残せませんでした">
          書いたものはこの画面に残っています。もう一度「下書きのまま閉じる」を押してください。
        </Callout>
      ) : null}
      {keepNote?.kind === "used" ? (
        <Callout tone="warn" title="この下書きは別のタブでチケットになりました">
          もう一度「下書きのまま閉じる」を押すと、新しい下書きとして残します。
        </Callout>
      ) : null}
      {box ? <ErrorState code={box} /> : null}
    </>
  );
}
