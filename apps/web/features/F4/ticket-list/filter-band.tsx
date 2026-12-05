"use client";
// 検索条件の帯の容れ物（K-1446・D-128.195）。URL の絞りの組（extra）と帯の部品（filter-bar.tsx）をつなぐ。一覧・カレンダー（K-1447）・ガント（K-1448）が置く。
//   読む口：人・種別（useListNames・外枠と同じ鍵）・段（札を押したときだけ）・/me（外枠と同じ鍵）・優先度のマスタ（useTicketPriorities・作る面と同じ鍵）・節目のマスタ（useTicketMilestones・K-1495）。どちらも本番の帯だけ。下絵〈onExtra 無し〉は呼ばない＝口 0 回。
//   状態＝すべて→stage_id と done を外す／完了以外→done=false／ほか→段の名前から stage_id。種別・担当者→並びの欄（kind_ids・assignee_ids）。優先度→priority（コンマ）。
//   マスタに無くなった優先度の key は、マスタを読み終えたとき URL から外す（読めなかったときは外さない）。
//   選ぶ物に無い種別・人の id は外さない（口は 0 件で返す・帯は「見つからない」の顔）。名前を読めないときは押せない形と「指定あり」（URL の id は口へ送る）
//   useUrlExtra：URL の問い合わせから組を読み（形の外は cleanBand で落とす・落としたら URL も置き換える）、替えるときは history.replaceState
//   節目（K-1495・D-128.212）：useMilestoneBand が節目のマスタ（useTicketMilestones・K-1493・鍵 MILESTONES_KEY＝作る面・詳細と同じ鍵で口を増やさない）を読み、
//   FilterBar の choices.milestones・milestonesFailed と value.milestone・onChange の節目に渡す。選んだ id は URL の milestone_id（1 つ）。
//   マスタを読めたとき、マスタに無い id は URL から外す（読めないときは外さず口へそのまま送る）
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import type { Tone } from "@/components/k/tone";
import { withParams, without } from "@/features/F7/saved/filter-params";
import { KINDS_KEY, MEMBERS_KEY, useListNames, useStageNames } from "@/features/F7/saved/use-list-names";
import { useTicketMilestones } from "@/features/F9/settings/use-milestones";
import { useTicketPriorities } from "@/features/F9/settings/use-priorities";
import { me } from "@/lib/auth/ext";
import { MILESTONE_KEY, cleanBand, keepKnown, keepMilestone, listOf, withList } from "./band-params";
import {
  FilterBar,
  STAGE_ALL,
  STAGE_NOT_DONE,
  type FilterChoices,
  type FilterPriority,
  type FilterValue,
} from "./filter-bar";
import type { ListExtra } from "./use-ticket-list";

const ONCE = { retry: false, staleTime: Infinity, refetchOnWindowFocus: false, refetchOnReconnect: false } as const;
const sameList = (a: readonly string[], b: readonly string[]): boolean =>
  a.length === b.length && a.every((x, i) => x === b[i]);
const split = (v: string | undefined): string[] => (v ?? "").split(",").filter((s) => s !== "");

/** URL の問い合わせから keys の組を読む（形の外は落とす）。替えるときは URL を replaceState で替える */
export function useUrlExtra(keys: readonly string[]): [ListExtra, (next: ListExtra) => void] {
  const params = useSearchParams();
  const sig = keys.map((k) => `${k}=${encodeURIComponent(params.get(k) ?? "")}`).join("&");
  const raw = useMemo<ListExtra>(() => {
    const now = new URLSearchParams(sig);
    return Object.fromEntries(keys.flatMap((k) => (now.get(k) ? [[k, now.get(k)!]] : [])));
  }, [sig, keys]);
  const extra = useMemo<ListExtra>(() => cleanBand(raw), [raw]);
  const setExtra = useCallback(
    (next: ListExtra) => {
      const u = new URL(window.location.href);
      for (const k of keys) u.searchParams.delete(k);
      for (const k of keys) if (next[k]) u.searchParams.set(k, next[k]);
      window.history.replaceState(null, "", `${u.pathname}${u.search}`);
    },
    [keys],
  );
  // 手で打った形の外を落としたら、URL も落とした形に置き換える（口へは最初から落とした形で送る）
  const dirty =
    Object.keys(raw).length !== Object.keys(extra).length || Object.keys(raw).some((k) => raw[k] !== extra[k]);
  useEffect(() => {
    if (dirty) setExtra(extra);
  }, [dirty, extra, setExtra]);
  return [extra, setExtra];
}

/** 状態の札：押している札の名前（URL の stage_id は段の名前が分かったときだけ押した形） */
function stageOf(extra: ListExtra, stages: readonly { id: string; name: string }[] | null): string {
  const id = extra["stage_id"];
  if (id) return stages?.find((s) => s.id === id)?.name ?? "";
  if (extra["done"] === "false") return STAGE_NOT_DONE;
  return extra["done"] ? "" : STAGE_ALL;
}

/** 状態の札を押す：すべて・完了以外は段の口を読まない。ほかは段の名前から id を引く（まだなら読んでから） */
function useStagePick(extra: ListExtra, onExtra: (next: ListExtra) => void, live: boolean) {
  const names = useStageNames(false);
  const [wanted, setWanted] = useState<string | null>(null);
  const stages = names.stages;
  useEffect(() => {
    if (wanted === null || stages === null) return;
    setWanted(null);
    const hit = stages.find((s) => s.name === wanted);
    if (hit) onExtra(withParams(extra, { stage_id: hit.id, done: null }));
  }, [wanted, stages, extra, onExtra]);
  const pick = (stage: string) => {
    if (!live) return;
    if (stage === STAGE_ALL) return onExtra(without(extra, ["stage_id", "done"]));
    if (stage === STAGE_NOT_DONE) return onExtra(withParams(extra, { stage_id: null, done: "false" }));
    if (stages === null) names.load();
    setWanted(stage);
  };
  return { stages, pick };
}

interface PriorityAnswerLike {
  key?: unknown;
  name?: unknown;
  color_key?: unknown;
  dir?: unknown;
}
const DIRS = new Set(["up2", "up", "flat", "down"]);
function prioritiesOf(data: unknown): FilterPriority[] {
  if (!Array.isArray(data)) return [];
  return (data as PriorityAnswerLike[]).map((p) => ({
    key: String(p.key ?? ""),
    name: String(p.name ?? ""),
    ...(typeof p.color_key === "string" ? { tone: p.color_key as Tone } : {}),
    ...(typeof p.dir === "string" && DIRS.has(p.dir) ? { dir: p.dir as FilterPriority["dir"] } : {}),
  }));
}

interface PriorityBand {
  master: FilterPriority[];
  failed: boolean;
  chosen: string[];
}

/** 優先度のマスタ（作る面・詳細と同じ鍵）と、マスタに無くなった key を URL から外す。本番の帯（onExtra あり）だけが呼ぶ */
function usePriorityChoices(extra: ListExtra, onExtra: (next: ListExtra) => void): PriorityBand {
  const q = useTicketPriorities("tickets");
  const master = useMemo(() => prioritiesOf(q.data), [q.data]);
  const chosen = split(extra["priority"]);
  const known = q.isSuccess ? keepKnown(chosen, master) : chosen;
  const stale = q.isSuccess && !sameList(known, chosen);
  useEffect(() => {
    if (stale) onExtra(withParams(extra, { priority: known.join(",") || null }));
  }, [stale, known, extra, onExtra]);
  return { master, failed: q.isError, chosen: known };
}

/** 下絵（onExtra 無し）の優先度：マスタの口を呼ばない（下絵の頁は口 0 回）。選んだ key は URL のまま */
const sketchPriorities = (extra: ListExtra): PriorityBand => ({
  master: [],
  failed: false,
  chosen: split(extra["priority"]),
});

export interface MilestoneChoice {
  id: string;
  name: string;
  /** 期日の「MM/DD」 */
  due: string;
}

export interface MilestoneBand {
  /** FilterChoices の節目の所 */
  choices: { milestones: MilestoneChoice[]; milestonesFailed: boolean };
  /** FilterValue.milestone */
  value: string | null;
  /** 選んだ節目（null＝すべて）を URL に置く */
  onChange: (id: string | null) => void;
}

const NOOP = () => undefined;

const mmdd = (ymd: string): string => `${ymd.slice(5, 7)}/${ymd.slice(8, 10)}`;

/** 節目のマスタ（作る面・詳細と同じ鍵）・URL の milestone_id・マスタに無くなった id を URL から外す（K-1495）。本番の帯（onExtra あり）だけが呼ぶ */
export function useMilestoneBand(extra: ListExtra, onExtra: (next: ListExtra) => void): MilestoneBand {
  const q = useTicketMilestones("tickets");
  const rows = q.data;
  const state = q.isSuccess ? "ok" : q.isError ? "error" : "loading";
  const value = extra[MILESTONE_KEY] ?? null;
  const kept = keepMilestone(value, rows ?? [], state);
  // マスタを読み終えて、選んだ id がマスタに無ければ URL から外す（優先度の無い key を外す所と同じ時点）
  useEffect(() => {
    if (value !== null && kept === null) onExtra(without(extra, [MILESTONE_KEY]));
  }, [value, kept, extra, onExtra]);
  return {
    choices: {
      // 答えの並び（position・id の順）のまま
      milestones: (rows ?? []).map((m) => ({ id: m.id, name: m.name, due: mmdd(m.due_on) })),
      // 読めた答えが無い（読む前と失敗の両方）
      milestonesFailed: !q.isSuccess,
    },
    value,
    onChange: (id) => onExtra(withParams(extra, { [MILESTONE_KEY]: id })),
  };
}

/** 下絵（onExtra 無し）の節目：マスタの口を呼ばない（下絵の頁は口 0 回）。選ぶ物は無し＝読めない形・選んだ id は URL のまま（K-1495） */
const sketchMilestones = (extra: ListExtra): MilestoneBand => ({
  choices: { milestones: [], milestonesFailed: true },
  value: extra[MILESTONE_KEY] ?? null,
  onChange: NOOP,
});

export interface FilterBandProps {
  where: "一覧" | "カレンダー" | "ガント";
  extra: ListExtra;
  /** 渡さないとき（下絵）は押しても何も起きない */
  onExtra?: (next: ListExtra) => void;
  /** 言葉の欄の初めの字（URL に載せない） */
  query?: string;
  onQuery: (q: string) => void;
  head?: ReactNode;
  groups?: ReactNode;
}

/** 本番の帯（onExtra あり）は優先度・節目のマスタを読む。下絵は読まない（口 0 回） */
export function FilterBand(props: FilterBandProps) {
  const { onExtra, extra } = props;
  return onExtra ? (
    <LiveBand {...props} onExtra={onExtra} />
  ) : (
    <BandBody {...props} prio={sketchPriorities(extra)} ms={sketchMilestones(extra)} />
  );
}

function LiveBand(props: FilterBandProps & { onExtra: (next: ListExtra) => void }) {
  const prio = usePriorityChoices(props.extra, props.onExtra);
  const ms = useMilestoneBand(props.extra, props.onExtra);
  return <BandBody {...props} prio={prio} ms={ms} />;
}

function BandBody({
  where,
  extra,
  onExtra,
  query = "",
  onQuery,
  head,
  groups,
  prio,
  ms,
}: FilterBandProps & { prio: PriorityBand; ms: MilestoneBand }) {
  const live = onExtra !== undefined;
  const set = onExtra ?? NOOP;
  const [q, setQ] = useState(query);
  const qc = useQueryClient();
  const { people, kinds } = useListNames(live);
  const who = useQuery({ queryKey: ["me"], queryFn: me, enabled: live, ...ONCE, retryOnMount: false });
  const stage = useStagePick(extra, set, live);
  const value: FilterValue = {
    stage: stageOf(extra, stage.stages),
    kinds: listOf(extra, "kind_ids", "kind_id"),
    priorities: prio.chosen,
    milestone: ms.value,
    assignees: listOf(extra, "assignee_ids", "assignee_id"),
    delegated: extra["delegated"] ?? null,
    q,
  };
  // 名前の口は useListNames が読む（同じ鍵）。読めた答えが無い間（読み中・失敗）は押せない形
  const choices: FilterChoices = {
    me: { id: who.data?.member_id ?? "", name: who.data?.display_name ?? "" },
    people,
    kinds,
    priorities: prio.master,
    prioritiesFailed: prio.failed,
    peopleFailed: live && qc.getQueryData(MEMBERS_KEY) === undefined,
    kindsFailed: live && qc.getQueryData(KINDS_KEY) === undefined,
    milestones: ms.choices.milestones,
    milestonesFailed: ms.choices.milestonesFailed,
  };
  const onChange = (next: FilterValue) => {
    if (next.q !== value.q) {
      setQ(next.q);
      onQuery(next.q);
      return;
    }
    if (next.stage !== value.stage) return stage.pick(next.stage);
    if (!live) return;
    const assignees = next.assignees.filter((id) => id !== "");
    if (!sameList(next.kinds, value.kinds)) return set(withList(extra, "kind_ids", "kind_id", next.kinds));
    if (!sameList(assignees, value.assignees)) return set(withList(extra, "assignee_ids", "assignee_id", assignees));
    if (!sameList(next.priorities, value.priorities))
      return set(withParams(extra, { priority: next.priorities.join(",") || null }));
    if (next.delegated !== value.delegated) return set(withParams(extra, { delegated: next.delegated }));
    if (next.milestone !== value.milestone) return ms.onChange(next.milestone);
  };
  return <FilterBar where={where} value={value} choices={choices} onChange={onChange} head={head} groups={groups} />;
}
