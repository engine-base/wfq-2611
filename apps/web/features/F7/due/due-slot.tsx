"use client";
// 詳細の属性の「期限」の行の値（K-599 が置き・K-484 が本物にし・K-1455 が日付の欄にした・D-151.11・下絵 v104-notion-prop-due）。
//   期限が今日より前で完了でなければ炎（LateMark・読み上げ「期限切れ」）。炎は読むだけの印なので書けない人にも出す。
//   getTicket の can.due が真のときだけ日付の欄 DateField（K-1436・今日より前は選べない・なくせない）。偽・無しなら今の字（children）のまま。
//   日を選ぶと欄は閉じ、口は呼ばずに今の小窓 DuePopover がその日を選んだ形で開いて理由を求める（理由が必須の決まりは変えない）。
//   今の期限と同じ日なら開かない。小窓は属性の並び（.k-f7-due-anchor）の直下に重ねる。閉じ方は Esc（右の窓の中でも小窓だけ）・外を押す・やめる。
//   閉じると書きかけは捨て、焦点は日付の欄に戻る。頁と右の窓の両方で同じ
import { useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { DateField } from "@/components/k";
import type { SlotTicket } from "@/features/F4/create-ticket/detail-slots";
import { jstToday } from "./due-dates";
import { useDueChange } from "./use-due-change";
import { DuePopover, LateMark } from "./views";

/** 本物にする葉（K-484）が true にする */
export const READY = true;

export interface DueSlotProps {
  ticket: SlotTicket;
  children: ReactNode;
}

interface DueDetail {
  ticket?: { due_on?: string | null; start_on?: string | null };
  stage?: { key?: string | null } | null;
  can?: { due?: boolean };
  approval?: { approver_name?: string | null } | null;
  assignee?: { display_name?: string | null } | null;
}

export function DueSlot({ ticket, children }: DueSlotProps): ReactNode {
  const d = ticket.detail as DueDetail;
  const due = d.ticket?.due_on ?? null;
  const done = d.stage?.key === "done";
  const late = due !== null && !done && due < jstToday(new Date());
  return (
    <>
      {late ? <LateMark /> : null}
      {d.can?.due === true ? (
        <DueChanger
          id={ticket.id}
          due={due}
          start={d.ticket?.start_on ?? null}
          approver={d.approval?.approver_name || d.assignee?.display_name || ""}
          reload={ticket.reload}
        />
      ) : (
        children
      )}
    </>
  );
}

interface ChangerProps {
  id: string;
  due: string | null;
  start: string | null;
  approver: string;
  reload: () => Promise<void>;
}

function DueChanger(p: ChangerProps) {
  const c = useDueChange(p);
  /** 日付の欄の直前の目印（欄の箱を属性の値の直下に保つため包まない。目印から欄の引き金と小窓の重ね先を引く） */
  const mark = useRef<HTMLSpanElement>(null);
  const pop = useRef<HTMLDivElement>(null);
  const [anchor, setAnchor] = useState<Element | null>(null);
  const { open, close } = c;
  const today = jstToday(new Date());

  useEffect(() => {
    setAnchor(mark.current?.closest(".k-f7-due-anchor") ?? null);
  }, []);

  useEffect(() => {
    if (!open) return;
    const trigger = () => mark.current?.nextElementSibling?.querySelector<HTMLElement>(".k-datefield-trigger") ?? null;
    const shut = () => {
      close();
      trigger()?.focus();
    };
    // Esc はこの小窓だけを閉じる。右の窓（ticket-peek・Base UI の Dialog）は document の泡の段で Esc を聞いて窓ごと閉じるので、
    //   先に捕まえの段で受けて先へ流さない（K1455-UI-019・窓の中で小窓を Esc で閉じても窓は開いたまま）。書きかけの変換中は受けない
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape" || e.isComposing) return;
      e.stopPropagation();
      shut();
    };
    const onDown = (e: PointerEvent) => {
      const t = e.target as Node | null;
      if (t && (pop.current?.contains(t) || trigger()?.contains(t))) return;
      shut();
    };
    document.addEventListener("keydown", onKey, true);
    document.addEventListener("pointerdown", onDown);
    return () => {
      document.removeEventListener("keydown", onKey, true);
      document.removeEventListener("pointerdown", onDown);
    };
  }, [open, close]);

  const pick = (day: string | null) => {
    if (day === null || day === p.due) return;
    c.openAt(day);
  };
  const box = open ? (
    <div ref={pop}>
      <DuePopover {...c.pop} />
    </div>
  ) : null;
  return (
    <>
      <span ref={mark} hidden />
      <DateField
        label="期限"
        name="prop-due"
        value={p.due}
        today={today}
        min={today}
        other={p.start ? { ymd: p.start, role: "start" } : null}
        onChange={pick}
      />
      {box ? (anchor ? createPortal(box, anchor) : box) : null}
    </>
  );
}
