// 色の札と人の丸（v1.0.4・K-1434・D-128.190）。状態・種別・優先度・節目・人を、どこでも同じ形で出す（選ぶ欄の中・選んだ形・一覧の札）。
//   色は正本の色の段（data-f7-tone → --k-f7-tone・--k-f7-tone-soft・--k-f7-tone-ink）だけ。字を必ず持ち、色だけで伝えない。
//   大きさ・余白は正本の部品 chip・chip-dot・avatar・avatar-sm・person-tag・person-tag-x（chip.css）。口を呼ばない
import { ArrowDown, ArrowUp, ChevronsUp, Flag, Minus } from "lucide-react";
import type { ReactNode } from "react";
import "@/features/F7/overview/tones.css";
import "./chip.css";
import { PRIORITY_LOOK, initialOf, kindTone, personTone, roleTone, stageTone, type Tone } from "./tone";

/** 色の札（淡い面＋濃い字・左に濃い色の小さな丸） */
export function Chip({ tone, children, dot = true }: { tone: Tone; children: ReactNode; dot?: boolean }) {
  return (
    <span className="k-chip" data-f7-tone={tone}>
      {dot ? <span className="k-chip-dot" aria-hidden="true" /> : null}
      <span className="k-chip-text">{children}</span>
    </span>
  );
}

/**
 * 人の丸（頭文字・人の色の塗り・白い字）。
 * inPick：選ぶ欄の一覧の行の中。頭文字を字の中身（textContent）に入れず、chip.css の ::before（data-initial）で描く。
 *   行の字が名前だけになり（K1435-UI-009・018）、見た目の丸と頭文字は同じ。ほかの所では今までどおり字で持つ
 */
export function Avatar({
  id,
  name,
  size = "md",
  inPick = false,
}: {
  id: string;
  name: string;
  size?: "sm" | "md";
  inPick?: boolean;
}) {
  const initial = initialOf(name);
  return (
    <span
      className="k-person-avatar"
      data-size={size}
      data-f7-tone={personTone(id)}
      data-initial={inPick ? initial : undefined}
      aria-hidden="true"
    >
      {inPick ? null : initial}
    </span>
  );
}

/** 選ぶ物の見え方 */
export type Look =
  /** 状態：key（ticket_stages.key）を渡すと既定の鍵の決めが名前より勝つ（tone.ts の stageTone） */
  | { kind: "stage"; name: string; key?: string | null }
  | { kind: "person"; id: string; name: string; sub?: string }
  /** 種別：color（マスタの色の値 #RRGGBB）を渡すと、既定の 4 つの名前に無い種別はその色の段（tone.ts の kindTone） */
  | { kind: "kind"; name: string; color?: string | null }
  | { kind: "role"; name: string }
  /** 優先度：tone・dir を渡すとマスタの色と印（無ければ既定の高・中・低の決め） */
  | { kind: "priority"; key: string; name: string; tone?: Tone; dir?: PriorityDir }
  | { kind: "milestone"; name: string; due?: string }
  | { kind: "plain"; name: string; sub?: string };

export type PriorityDir = "up2" | "up" | "flat" | "down";
const ARROW = { up2: ChevronsUp, up: ArrowUp, flat: Minus, down: ArrowDown } as const;

/**
 * 選ぶ物 1 つの顔（選ぶ欄の行・選んだ形・札で同じ物を使う）。
 * inPick：選ぶ欄の一覧の行の中（KSelect の Row が渡す）。節目の期日・人の添え字（「自分」）・plain の添え字（グループの接頭辞）を目に見せるだけにし、
 *   項目の読み上げの名前を節目・人・グループの名前だけにする（KOption.label＝読み上げの名前・K-1442「顔の字だけの名前」）。人の丸の頭文字は行の字に入れない（Avatar の inPick）。
 *   ほかの所（マスタの表 K-1493・選んだ形ほか）では今までどおり
 */
export function Face({ look, inPick = false }: { look: Look; inPick?: boolean }) {
  switch (look.kind) {
    case "stage":
      return <Chip tone={stageTone(look.name, look.key)}>{look.name}</Chip>;
    case "kind":
      return <Chip tone={kindTone(look.name, look.color)}>{look.name}</Chip>;
    case "role":
      return <Chip tone={roleTone(look.name)}>{look.name}</Chip>;
    case "priority": {
      const base = PRIORITY_LOOK[look.key] ?? { tone: "neutral" as const, dir: "flat" as const };
      const tone = look.tone ?? base.tone;
      const Icon = ARROW[look.dir ?? base.dir];
      return (
        <span className="k-face" data-f7-tone={tone}>
          <Icon className="k-face-icon" size={14} aria-hidden="true" />
          <span className="k-face-text">{look.name}</span>
        </span>
      );
    }
    case "milestone":
      // 期日を読み上げから外すのは選ぶ欄の行の中だけ（inPick）。ほかでは今までどおり読み上げる
      return (
        <span className="k-face" data-f7-tone="indigo">
          <Flag className="k-face-icon" size={14} aria-hidden="true" />
          <span className="k-face-text">{look.name}</span>
          {look.due ? (
            <span className="k-face-sub" aria-hidden={inPick ? "true" : undefined}>
              {look.due}
            </span>
          ) : null}
        </span>
      );
    case "person":
      return (
        <span className="k-face">
          <Avatar id={look.id} name={look.name} size="sm" inPick={inPick} />
          <span className="k-face-text">{look.name}</span>
          {look.sub ? (
            <span className="k-face-sub" aria-hidden={inPick ? "true" : undefined}>
              {look.sub}
            </span>
          ) : null}
        </span>
      );
    default:
      return (
        <span className="k-face">
          <span className="k-face-text">{look.name}</span>
          {look.sub ? (
            <span className="k-face-sub" aria-hidden={inPick ? "true" : undefined}>
              {look.sub}
            </span>
          ) : null}
        </span>
      );
  }
}

/** 人の札（選んだ人・外す「×」つき。地は人の色の淡い面） */
export function PersonTag({ id, name, onRemove }: { id: string; name: string; onRemove?: () => void }) {
  return (
    <span className="k-person-tag" data-f7-tone={personTone(id)}>
      <Avatar id={id} name={name} size="sm" />
      <span className="k-face-text">{name}</span>
      {onRemove ? (
        <button type="button" className="k-person-tag-x" aria-label={`${name} を外す`} onClick={onRemove}>
          <span aria-hidden="true">×</span>
        </button>
      ) : null}
    </span>
  );
}
