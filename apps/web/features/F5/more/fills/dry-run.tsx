"use client";
// 差し込み口 DryRunActSlot・DryRunSlot の先（K-730 の器・持ち主の葉は K-747）。
//   K-747 で本物に替えた：カードの［試し打ち（自分宛）］と、承認の帯の箱の直後の試し打ちの帯（features/F5/dry-run）
//   DryRunSlot の先は外から差し替えられる（K-1485・範囲の回 4 回目）：DryRunFillOverride で包んだ中だけ、渡した部品を描く。
//   包まなければ今の本物（DryRunBand）のまま。下絵の置き場が、本物の網に出ない物（useSession を呼ばない物）を差すために使う
import { createContext, useContext, type ComponentType, type ReactNode } from "react";
import { DryRunAct, DryRunBand } from "@/features/F5/dry-run/dry-run";

export interface DryRunActFillProps {
  approvalId?: string;
  ticketId?: string;
}
export interface DryRunFillProps {
  approvalId: string;
  ticketId?: string;
  /** E-RUN-003（承認待ちの成果物が無い）のとき、チケットを読み直す（任意で足した・無ければ詳細の問い合わせを読み直す） */
  onChanged?: () => Promise<void>;
}

/** DryRunSlot の先の差し替え（無ければ本物） */
const DryRunFillContext = createContext<ComponentType<DryRunFillProps> | null>(null);

/** 中の DryRunSlot の先を fill に替える（既定は本物のまま。本番の画面では使わない） */
export function DryRunFillOverride({ fill, children }: { fill: ComponentType<DryRunFillProps>; children: ReactNode }) {
  return <DryRunFillContext.Provider value={fill}>{children}</DryRunFillContext.Provider>;
}

export function DryRunActFill(props: DryRunActFillProps) {
  return <DryRunAct {...props} />;
}

export function DryRunFill(props: DryRunFillProps) {
  const Override = useContext(DryRunFillContext);
  if (Override) return <Override {...props} />;
  return <DryRunBand {...props} />;
}
