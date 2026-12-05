"use client";
// 作る面の状態と節目の選択肢（K-1442・D-128.198・D-128.199）。会社の状態のマスタ（listTicketStages・K-705）と会社の節目（listTicketMilestones・K-1490）を読む。
//   作る面の最初の段（tickets-page.tsx の loadChoices）で種別・人と同時に先読みし、欄はそのキャッシュを読む（直列の段を増やさない・K-235）。
//   読めなくても作る面は止めない（欄ごとに押せない形と「もう一度読む」）。自動で読み直さない：retry: false・失敗のキャッシュを描いたときに読み直さない。
//   読み直すのは「もう一度読む」と、作る口の 409 E-CONF-040 の後（状態のマスタ）だけ
import { useQuery, type QueryClient } from "@tanstack/react-query";
import { call } from "@/lib/api/call";
import { me } from "@/lib/auth/ext";
import { rolesOfRoleId } from "@/lib/auth/role";
import { ONCE } from "./ticket-shell";

export const CREATE_STAGES_KEY = ["create", "ticket_stages"] as const;
export const CREATE_MILESTONES_KEY = ["create", "ticket_milestones"] as const;

/** 状態のマスタの 1 段（口の答えのうち、作る面が読む所） */
export interface StageChoice {
  id: string;
  key: string | null;
  name: string;
  lock: string | null;
}
/** 会社の節目の 1 つ（口の答えのうち、作る面が読む所） */
export interface MilestoneChoice {
  id: string;
  name: string;
  due_on: string;
}
export type MasterState = "loading" | "ok" | "error";

class MasterError extends Error {
  constructor(
    readonly what: string,
    readonly status: number,
  ) {
    super(`${what} ${status}`);
  }
}

type StageRow = { id: string; key?: string | null; name: string; position?: number; lock?: string | null };

async function readStages(): Promise<StageChoice[]> {
  const r = await call("listTicketStages", { screenId: "tickets" });
  if (!r.ok) throw new MasterError("ticket_stages", r.status);
  return [...(r.data as unknown as StageRow[])]
    .sort((a, b) => (a.position ?? 0) - (b.position ?? 0))
    .map((s) => ({ id: s.id, key: s.key ?? null, name: s.name, lock: s.lock ?? null }));
}

async function readMilestones(): Promise<MilestoneChoice[]> {
  // 口の名前は CS-H の milestones-plan.md（K-1490）。並びは答えのまま
  const r = await call("listTicketMilestones", { screenId: "tickets" });
  if (!r.ok) throw new MasterError("ticket_milestones", r.status);
  return (r.data as unknown as MilestoneChoice[]).map((m) => ({ id: m.id, name: m.name, due_on: m.due_on }));
}

/** 失敗を自分から読み直さない（アプリの既定 retry: 1 に任せない・描いたときにも読み直さない） */
const NO_AUTO = { retry: false, retryOnMount: false, refetchOnMount: false, staleTime: Infinity } as const;

/** 作る面の最初の段で 2 本を先読みする（失敗は投げない＝作る面ごと止めない） */
export function prefetchCreateMasters(qc: QueryClient): Promise<unknown> {
  qc.setQueryDefaults(CREATE_STAGES_KEY, NO_AUTO);
  qc.setQueryDefaults(CREATE_MILESTONES_KEY, NO_AUTO);
  return Promise.all([
    qc.prefetchQuery({ queryKey: CREATE_STAGES_KEY, queryFn: readStages, retry: false }),
    qc.prefetchQuery({ queryKey: CREATE_MILESTONES_KEY, queryFn: readMilestones, retry: false }),
  ]);
}

const stateOf = (q: { isError: boolean; data: unknown }): MasterState =>
  q.isError ? "error" : q.data ? "ok" : "loading";

/** 状態のマスタ（position 順）。retry は「もう一度読む」と 409 E-CONF-040 の後だけ */
export function useCreateStages() {
  const q = useQuery({ queryKey: CREATE_STAGES_KEY, queryFn: readStages, ...NO_AUTO });
  return { stages: q.data ?? [], state: stateOf(q), retry: () => void q.refetch() };
}

/** 会社の節目（答えの並びのまま）。retry は「もう一度読む」だけ */
export function useCreateMilestones() {
  const q = useQuery({ queryKey: CREATE_MILESTONES_KEY, queryFn: readMilestones, ...NO_AUTO });
  return { milestones: q.data ?? [], state: stateOf(q), retry: () => void q.refetch() };
}

/** 作るときに選べない段（仕組みの段・完了・保留。K-1488 の 409 E-CONF-040 と同じ決まり） */
export const notCreatable = (s: StageChoice): boolean => s.lock === "system" || s.lock === "end" || s.key === "hold";

/** 期日 YYYY-MM-DD → MM/DD（節目の顔の期日） */
export const monthDay = (ymd: string): string => ymd.slice(5, 10).replace("-", "/");

/** 節目を作れる役（チケットの設定を開ける管理者・K-1493 の設定の頁と同じ見分け・D-128.213） */
const ADMIN_ROLES = ["R1", "R2"];

/**
 * 節目を作れるか。作る面の入口（loadChoices）が先に読んだ本人（外枠と同じ鍵 ["me"]）の role_id から決める。
 * session（/api/auth/get-session）は読まない：作る面の口の台帳に無い口を増やさない（K235・K237）。読めるまでは作れない形
 */
export function useCanMakeMilestone(): boolean {
  const who = useQuery({ queryKey: ["me"], queryFn: me, ...ONCE, retryOnMount: false });
  if (!who.isSuccess) return false;
  return rolesOfRoleId(who.data?.role_id).some((r) => ADMIN_ROLES.includes(r));
}
