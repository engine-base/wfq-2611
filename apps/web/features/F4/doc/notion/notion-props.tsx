"use client";
// 詳細の属性の並び（notion-parts.tsx から分けた・K-1454 の範囲の回 4 回目。notion-parts.tsx が同じ名前で書き出す）。
//   PropRow：属性の 1 行（左に印と名前・右に値）。PropList：下絵の見本の並び（値を押すとその場で KSelect・DateField が開く・D2 の部品）。
//   前の段の下絵の枠（f4・f7・f8）は values で担当者・期限などの値を、className と after で期限の小窓の重ね先を差し込む（既定は見本の欄のまま）
import { Building2, CalendarDays, CircleDot, Flag, Milestone, Tag, User, Users, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { DateField, KSelect, type KOption } from "@/components/k";

export interface PropRowProps {
  icon: LucideIcon;
  name: string;
  children: ReactNode;
  /** 必須の項目：名前の字の後に印「*」（読み上げない・K-1454） */
  required?: boolean;
  /** 全幅の行：名前を上・値を下（長い字の会社の項目・K-1454） */
  full?: boolean;
  /** 行の鍵（data-prop。試験とほかの葉の当て所・K-1454） */
  propKey?: string;
}
/** 属性の 1 行：左に印と名前・右に値（値の部品が押して開く） */
export function PropRow({ icon: Icon, name, children, required = false, full = false, propKey }: PropRowProps) {
  return (
    <div className="k-prop-row" data-prop={propKey} data-required={required || undefined} data-full={full || undefined}>
      <span className="k-prop-name">
        <Icon size={14} aria-hidden="true" />
        {name}
        {required ? (
          <span className="k-prop-req" aria-hidden="true">
            *
          </span>
        ) : null}
      </span>
      <span className="k-prop-value">{children}</span>
    </div>
  );
}

const STAGES: KOption[] = ["未着手", "作業中", "確認中", "承認待ち", "実行中", "完了"].map((n) => ({
  value: n,
  label: n,
  look: { kind: "stage", name: n },
}));
const PEOPLE: KOption[] = [
  { id: "m-takamoto", name: "高本" },
  { id: "m-sato", name: "佐藤" },
  { id: "m-suzuki", name: "鈴木" },
  { id: "m-tanaka", name: "田中" },
].map((p) => ({ value: p.id, label: p.name, look: { kind: "person", id: p.id, name: p.name } }));
const PRIORITIES: KOption[] = [
  { key: "high", name: "高" },
  { key: "mid", name: "中" },
  { key: "low", name: "低" },
].map((p) => ({ value: p.key, label: p.name, look: { kind: "priority", key: p.key, name: p.name } }));
const KINDS: KOption[] = ["タスク", "依頼", "問い合わせ"].map((n) => ({
  value: n,
  label: n,
  look: { kind: "kind", name: n },
}));
const MILESTONES: KOption[] = [
  { value: "m11", label: "11月 締め", look: { kind: "milestone", name: "11月 締め", due: "11/30" } },
  { value: "m12", label: "12月 締め", look: { kind: "milestone", name: "12月 締め", due: "12/31" } },
];
const GROUPS: KOption[] = [
  { value: "eg", label: "営業", look: { kind: "plain", name: "営業" } },
  { value: "jd", label: "受託開発", look: { kind: "plain", name: "受託開発" } },
  { value: "kr", label: "経理", look: { kind: "plain", name: "経理" } },
];

/** 属性の並びで開いた形にする欄（下絵） */
export type OpenProp = "stage" | "due" | "kind" | null;

/** 下絵の今日（時計は読まない） */
const TODAY = "2026-12-02";

/** 属性の行の鍵（値の差し替えの口・PropList の values） */
export type PropKey = "stage" | "assignee" | "priority" | "kind" | "due" | "start" | "milestone" | "group" | "pj";
/** 行の値の差し替え（鍵を持つ行だけ差し替える。null も差し替え＝空の値） */
export type PropValues = Partial<Record<PropKey, ReactNode>>;

export interface PropListProps {
  open?: OpenProp;
  /** 行の値の差し替え（前の段の下絵の枠が本番と同じ行に担当者・期限などを置く・K-1454）。無ければ見本の欄 */
  values?: PropValues;
  /** 並びに足す class（期限の小窓の重ね先 k-f7-due-anchor・K-599） */
  className?: string;
  /** 並びの終わりに置く物（重ね先に開いた期限の小窓など） */
  after?: ReactNode;
}

export function PropList({ open = null, values = {}, className, after }: PropListProps) {
  const v = (key: PropKey, fallback: ReactNode): ReactNode => (key in values ? values[key] : fallback);
  return (
    <section className={className ? `k-props ${className}` : "k-props"} aria-label="属性">
      <PropRow icon={CircleDot} name="状態">
        {v(
          "stage",
          <KSelect
            label="状態"
            labelHidden
            name="prop-stage"
            size="row"
            options={STAGES}
            value="作業中"
            {...(open === "stage" ? { defaultOpen: true } : {})}
          />,
        )}
      </PropRow>
      <PropRow icon={User} name="担当者">
        {v(
          "assignee",
          <KSelect
            label="担当者"
            labelHidden
            name="prop-assignee"
            size="row"
            options={PEOPLE}
            value="m-takamoto"
            searchable
          />,
        )}
      </PropRow>
      <PropRow icon={Flag} name="優先度">
        {v(
          "priority",
          <KSelect label="優先度" labelHidden name="prop-priority" size="row" options={PRIORITIES} value="mid" />,
        )}
      </PropRow>
      <PropRow icon={Tag} name="種別">
        {v(
          "kind",
          <KSelect
            label="種別"
            labelHidden
            name="prop-kind"
            size="row"
            options={KINDS}
            value="タスク"
            {...(open === "kind" ? { defaultOpen: true } : {})}
          />,
        )}
      </PropRow>
      <PropRow icon={CalendarDays} name="期限">
        {v(
          "due",
          <DateField
            label="期限"
            name="prop-due"
            value="2026-12-10"
            today={TODAY}
            min={TODAY}
            other={{ ymd: "2026-12-01", role: "start" }}
            {...(open === "due" ? { defaultOpen: true } : {})}
          />,
        )}
      </PropRow>
      <PropRow icon={CalendarDays} name="開始日">
        {v(
          "start",
          <DateField
            label="開始日"
            name="prop-start"
            value="2026-12-01"
            today={TODAY}
            clearable
            other={{ ymd: "2026-12-10", role: "due" }}
          />,
        )}
      </PropRow>
      <PropRow icon={Milestone} name="節目">
        {v(
          "milestone",
          <KSelect label="節目" labelHidden name="prop-milestone" size="row" options={MILESTONES} value="m12" />,
        )}
      </PropRow>
      <PropRow icon={Users} name="グループ">
        {v("group", <KSelect label="グループ" labelHidden name="prop-group" size="row" options={GROUPS} value="eg" />)}
      </PropRow>
      <PropRow icon={Building2} name="PJコード">
        {v(
          "pj",
          <span
            className="k-prop-text"
            contentEditable
            suppressContentEditableWarning
            role="textbox"
            aria-label="PJコード"
          >
            SK-2026-12
          </span>,
        )}
      </PropRow>
      {after}
    </section>
  );
}
