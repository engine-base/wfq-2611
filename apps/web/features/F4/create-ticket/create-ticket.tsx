"use client";
// チケットを作る面（K-60 → K-442 → K-1460 で Notion の頁の作法に・下絵 v104-notion-create）。1 列の並び：親の入口 → 題名（見出しの字の欄・縁なし）→
//   属性の並び（項目の表 look="props"・K-1454 の行・種別とグループも行に）→ ひな形の注 → 本文（編集の部品だけ）→ 確認項目（本文の列・K-450）→
//   つながり → ファイルを置く枠（押せない）→ 知らせる人。やり取りは出さない。頭（create-head）の右に「下書きのまま閉じる」と「作る」。
//   必須は 題名・種別・担当者・期限 と会社が必須にした項目・理由が必須の優先度の段の理由（K-1427：段は会社の優先度のマスタ）。本文は空でも作れる（D-150.49）。期限は今日より前は不可。
//   ブラウザ標準の検証は使わない（noValidate・G-01）。断りは create-errors の決めで欄の下か赤い箱に出し、書いた物は残す。
//   本文の持ち方は create-body、下書きの形は draft-shape、親・期限・つながりは差し込み口（create-slots・中身は K-443・K-444・K-580）
//   作り方「AI と話して作る」（道 how=ai）のときは、欄の右に AI との会話（features/F5/room/create-talk-aside・K-767）。作ったら会話をチケットへ移して詳細の AI のタブへ
//   会話の AI の案（K-777）：［全部使う］［選んで使う］で題名・本文・確認項目に入れる（題名・本文は案の字に替え・本文のひな形の薄い節は消す・確認項目は後ろに足す）。
//   入れた欄の名前の横に「AI の案」、その後に人が直すと「直しました」（印は画面の中だけ・作る口に送らない）
//   下書き（K-1470・D-128.180）：書いている間は残さない。「下書きのまま閉じる」を押したときだけ書きかけを 1 回残す（残せなければ留まって知らせる）。
//   「作る」はいつも空から始め、続きは下書きから開いたとき（?new=1&draft=<id>）だけ出す
//   頭の［下書き N］（K-1472・drafts-button）：一覧は最初は先読みの答え（choices.drafts）、作り直したとき（tickets-page が drafts を渡さない）は読み直す。
//   ［開く］は K-1471 の requestLeave を通して /tickets?new=1&draft=<id> へ。下書きの id は K-1470 の draftId（作る口・閉じると同じ 1 つの ref）を描くたびに読んで currentId に渡し、いま開いている下書きを消したらその同じ id を newDraftId() に替える（欄はそのまま・消した下書きを生き返らせない・別の state は持たない）
//   書きかけ（開いたときから欄を変えた・AI と話した）のまま離れるときは確かめる（K-1471・D-128.181・useLeaveGuard）。作れた後・閉じた後は外してから移る
import "./create-ticket.css";
import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { isUuid, type Doc } from "@kaname/contracts";
import { CATALOG } from "@kaname/errors/catalog";
import {
  Button,
  Callout,
  DateField,
  KSelect,
  Loading,
  TextField,
  useLeaveGuard,
  type KOption,
} from "@/components/k";
import { PAGE_ERROR } from "@/components/k/error-of";
import { call, type CallErr } from "@/lib/api/call";
import { requestLeave } from "@/lib/leave-guard-state";
import { DocEditor } from "@/features/F4/doc/editor";
import { ItemsTable, personOptions } from "@/features/F4/items/items-table";
import { toLinksPayload } from "@/features/F4/links/create-links-model";
import {
  checkFields,
  priorityKeyOf,
  reasonStageOf,
  toPayload,
  type FieldValue,
  type PriorityChoice,
} from "@/features/F4/items/field-values";
import { priorityStateOf } from "@/features/F4/items/items-table";
import { useTicketFields, useTicketKinds } from "@/features/F4/items/use-ticket-fields";
import { useTicketPriorities } from "@/features/F9/settings/use-priorities";
import { SpecsItem } from "@/features/F4/specs/specs-item";
import {
  bodyOnKindChange,
  dismissTemplate,
  hasGhost,
  initialBody,
  onBodyEdit,
  toCreateBody,
  type BodyState,
} from "./create-body";
import { STAGE_NOT_CREATABLE, placeCreateError } from "./create-errors";
import { monthDay, notCreatable, useCanMakeMilestone, useCreateMilestones, useCreateStages } from "./create-masters";
import {
  CreateNotes,
  DropOff,
  FieldMark,
  FORM_ID,
  GONE_NOTE,
  MasterRetry,
  MilestoneFoot,
  TOO_LARGE,
  checkForm,
  docOfText,
  focusTargetOf,
  markKey,
  toMinutes,
  todayJst,
  type Fields,
  type KeepNote,
} from "./create-parts";
export { checkForm } from "./create-parts";
import { CreateHead } from "./create-head";
import { LinksSlot, ParentSlot } from "./create-slots";
import {
  clearOldCreateCopies,
  newDraftId,
  openDraft,
  readDraftList,
  saveDraft,
  type DraftBody,
  type DraftList,
  type OpenResult,
} from "./draft";
import { DraftsButton } from "./drafts-button";
import { NotifyPicker } from "./notify-picker";
import { CreateTalkFrame, type ApplyProposal } from "@/features/F5/room/create-talk-aside";
import { draftOf, type DraftKey, type DraftNow } from "@/features/F5/room/draft-words";
import { useDraftTalk } from "@/features/F5/room/use-draft-talk";

export interface KindChoice {
  id: string;
  name: string;
  body_template?: Doc | null;
  sections?: unknown[];
}
export interface Choices {
  /** 本人の会社の id（グループが 1 つも無くても決まる） */
  workspace: string;
  /** 本人（member の id） */
  member: string;
  /** 最初の読み込みで先に呼んでおいた下書きの一覧の口（件数の先読み・K-1472。作る面は下書きから開くときだけ使う） */
  drafts?: Promise<DraftList>;
  /** 書けるグループ（略号 ticket_prefix は選ぶ欄の顔の補足・K-1442） */
  scopes: { id: string; name: string; ticket_prefix: string | null }[];
  kinds: KindChoice[];
  members: { id: string; display_name: string }[];
}
/** 道の印で開いたときの初期値（/tickets?new=1&title=…・&parent=<uuid>） */
export interface CreateSeed {
  title?: string;
  parent?: string;
}
/** 誤りの欄にキーボードの場所を移す順（画面の上から：題名 → 属性の並びの行の順・K-1460） */
const FOCUS_ORDER = ["title", "assignee_member_id", "priority_reason", "kind_id", "due_on", "start_on", "scope_id"];
const SPECS_HEAD_ID = "k-create-specs-head";
const BASE: DraftBody = { priority: "mid", notify_member_ids: [], fields: {}, specs: [] };
/** 書きかけかを比べる鍵：空の字・null は無いのと同じ（書いて空に戻したら書きかけでない・K1471-UI-004） */
const draftKey = (v: DraftBody): string =>
  JSON.stringify(v, (_k, x: unknown) => (x === "" || x === null ? undefined : x));

interface CreateTicketProps {
  choices: Choices;
  seed?: CreateSeed;
  onCreated: (id: string) => void;
  onClose: () => void;
  onExpired: () => void;
}

/** 開いた形：下書きを読んでいる・開いた（見つからなかった知らせつき）・読めなかった */
type Opened = { kind: "loading" } | { kind: "ready"; missing: boolean } | { kind: "failed" };

export function CreateTicket({ choices, seed, onCreated, onClose, onExpired }: CreateTicketProps) {
  /** 下書きから開く id（道の ?draft=）。無ければ空から */
  const draftParam = useSearchParams().get("draft");
  const [d, setD] = useState<DraftBody>(BASE);
  const [opened, setOpened] = useState<Opened>(draftParam ? { kind: "loading" } : { kind: "ready", missing: false });
  /** 開いたとき（読み終えた後）の中身。今の中身と違えば書きかけ（閉じるで残す・K-1471 が離れるときの確かめに使う） */
  const [base, setBase] = useState<DraftBody | null>(null);
  /** この作る面の下書きの id（作る口と残す口の両方に使う）。下書きから開いて読めたらその id */
  const draftId = useRef<string>("");
  if (!draftId.current) draftId.current = newDraftId();
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  /** 作る口を呼んでいる間（2 回押しを、描き直しを待たずに止める） */
  const sending = useRef(false);
  /** 残す口を呼んでいる間（閉じるの二度押しと、閉じる間の作るを止める・K1470-UI-009） */
  const keeping = useRef(false);
  const [closing, setClosing] = useState(false);
  const [keepNote, setKeepNote] = useState<KeepNote>(null);
  const [errors, setErrors] = useState<Fields>({});
  const [box, setBox] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [wait, setWait] = useState<number | null>(null);
  /** 作る口が 413（送る内容が 1MB を超えた・D-130.1）を返したときの答えの文。書いたものは残す */
  const [tooLarge, setTooLarge] = useState<string | null>(null);
  /** 開き終えたか。下書きから開くときは読み終えるまで欄を出さない（読み終えた中身で、先に書いた欄を上書きしない・K-60） */
  const ready = opened.kind === "ready";
  const dirty = base !== null && draftKey(d) !== draftKey(base);
  const { kinds: kindFields } = useTicketKinds();
  // 状態のマスタと節目（作る面の最初の段で先読みしたキャッシュ・K-1442）。読めなければ欄ごとに押せない形
  const { stages, state: stageState, retry: retryStages } = useCreateStages();
  const { milestones, state: milestoneState, retry: retryMilestones } = useCreateMilestones();
  const canMakeMilestone = useCanMakeMilestone();
  /** 下書きに残した状態・節目が開くまでに消されていた（既定に戻した知らせ。欄を選び直すと消える） */
  const [gone, setGone] = useState<{ stage: boolean; milestone: boolean }>({ stage: false, milestone: false });
  const { fields: master, state: customState, retry } = useTicketFields(d.kind_id ?? null);
  // 優先度のマスタ（作る面の入口 loadChoices が先に読み始めたキャッシュを読む・K-1427）。読めていなければ段は null
  const prios = useTicketPriorities("tickets");
  const prioState = priorityStateOf(prios);
  const prioRows: readonly PriorityChoice[] | null = prioState === "ok" ? (prios.data ?? null) : null;
  /** 使う段の key（下書きに残った段が今のマスタに無ければ既定・読めていなければ mid） */
  const priority = priorityKeyOf(d.priority, prioRows);
  const kindOf = useCallback(
    (id: string | null | undefined) => choices.kinds.find((k) => k.id === id),
    [choices.kinds],
  );
  const kind = kindOf(d.kind_id);
  const body: BodyState = d.body ?? initialBody(kind);
  /** 右の AI との会話（K-767）。言うたびに渡すのは、その時の欄の中身 */
  const talk = useDraftTalk();
  /** 書きかけ（欄を変えた・AI と話した）のまま離れるときの確かめ（K-1471） */
  const guard = useLeaveGuard(dirty || talk.started);
  const now = useRef(d);
  now.current = d;
  // AI に渡す本文は作る口と同じく薄い節（種別のひな形の注）を落とした中身（何も書いていなければ空・K767-UI-002）
  const draftNow = useCallback(() => {
    const cur = now.current;
    const form = cur.body ? { ...cur, body: toCreateBody(cur.body).doc } : cur;
    return draftOf(form as unknown as Parameters<typeof draftOf>[0]);
  }, []);
  const router = useRouter();
  /** 頭の［下書き N］の一覧（K-1472）：最初に開いたときは先読みの答え、作り直したとき（drafts が無い）は読み直す */
  const draftsList = useMemo(() => choices.drafts ?? readDraftList(), [choices.drafts]);
  /** AI の案を入れた欄と、入れたときの中身（K-777・印を出す元。画面の中だけ） */
  const [applied, setApplied] = useState<Partial<Record<DraftKey, string>>>({});

  /** 開いた中身を欄に置く。既定（種別はタスク・グループは書ける最初のグループ）に下書きの中身を重ね、道の印の題名と親を足す */
  const place = useCallback(
    (got: DraftBody | null) => {
      const task = choices.kinds.find((k) => k.name === "タスク") ?? choices.kinds[0];
      const merged: DraftBody = {
        ...BASE,
        kind_id: task?.id ?? null,
        scope_id: choices.scopes[0]?.id ?? null,
        ...(got ?? {}),
      };
      const seedTitle = seed?.title?.normalize("NFKC").trim();
      const titled = seedTitle && !(merged.title ?? "").trim() ? { ...merged, title: seedTitle } : merged;
      const parented = seed?.parent ? { ...titled, parent_ticket_id: seed.parent } : titled;
      const next = {
        ...parented,
        body: parented.body ?? initialBody(choices.kinds.find((k) => k.id === parented.kind_id)),
      };
      setD(next);
      setBase(next);
    },
    [choices.kinds, choices.scopes, seed?.title, seed?.parent],
  );
  /** 下書きを読んだ答えで開く。ok はその id で、ほかは新しい id で（見つからなければ知らせつきの空・読めなければ欄を出さない） */
  const settle = useCallback(
    (got: OpenResult) => {
      if (got.kind === "failed") return setOpened({ kind: "failed" });
      draftId.current = got.kind === "ok" && draftParam ? draftParam : newDraftId();
      place(got.kind === "ok" ? got.body : null);
      setOpened({ kind: "ready", missing: got.kind === "missing" });
    },
    [draftParam, place],
  );

  // 開く：前の形の写しを消し（D-128.182）、道に draft があれば下書きから（一覧の口は先読みの答えを使う）、無ければ読まずにすぐ空から
  useEffect(() => {
    let on = true;
    clearOldCreateCopies();
    if (!draftParam) {
      place(null);
      setOpened({ kind: "ready", missing: false });
      return;
    }
    setOpened({ kind: "loading" });
    void openDraft(draftParam, choices.drafts)
      .catch((): OpenResult => ({ kind: "failed" }))
      .then((got) => {
        if (on) settle(got);
      });
    return () => {
      on = false;
    };
  }, [draftParam, choices.drafts, place, settle]);

  // 下書きから戻した状態・節目を、読めたマスタと照らす。無ければ既定（状態は先頭の段・節目なし）に戻して知らせる。
  //   読めない間は照らさず値を持ったまま（送らない）。読み直して読めたらここで照らす
  useEffect(() => {
    if (!ready) return;
    const lostStage = stageState === "ok" && !!d.stage_id && !stages.some((s) => s.id === d.stage_id);
    const lostMilestone =
      milestoneState === "ok" && !!d.milestone_id && !milestones.some((m) => m.id === d.milestone_id);
    if (!lostStage && !lostMilestone) return;
    setGone((g) => ({ stage: g.stage || lostStage, milestone: g.milestone || lostMilestone }));
    setD((cur) => ({
      ...cur,
      ...(lostStage ? { stage_id: null } : {}),
      ...(lostMilestone ? { milestone_id: null } : {}),
    }));
  }, [ready, stageState, stages, d.stage_id, milestoneState, milestones, d.milestone_id]);

  /** 読めなかった下書きをもう一度読む（一覧の口を毎回読み直す。先読みの答えを使い回さない・K1470-UI-019） */
  const retryOpen = () => {
    if (!draftParam) return;
    setOpened({ kind: "loading" });
    void openDraft(draftParam)
      .catch((): OpenResult => ({ kind: "failed" }))
      .then((got) => {
        if (alive.current) settle(got);
      });
  };

  /** 書いた中身を替える（残さない・D-128.180） */
  const update = (fn: (cur: DraftBody) => DraftBody) => setD(fn);
  const set = (patch: Partial<DraftBody>) => update((cur) => ({ ...cur, ...patch }));
  const clearError = (key: string) =>
    setErrors((cur) => (key in cur ? Object.fromEntries(Object.entries(cur).filter(([k]) => k !== key)) : cur));

  const changeKind = (id: string | null) =>
    update((cur) => {
      // 出なくなった項目の入力は消す（新しい種別の項目だけ残す）
      const keep = new Set((kindFields.find((k) => k.id === id)?.fields ?? []).map((f) => f.id));
      const fields = Object.fromEntries(Object.entries(cur.fields ?? {}).filter(([k]) => keep.has(k)));
      return {
        ...cur,
        kind_id: id,
        fields,
        body: bodyOnKindChange(cur.body ?? initialBody(kindOf(cur.kind_id)), kindOf(id)),
      };
    });

  /** 項目の表の値（既定の行の優先度・理由・予定時間と、会社の項目） */
  const values: Record<string, FieldValue> = {
    ...(d.fields ?? {}),
    priority,
    priority_reason: d.priority_reason ?? "",
    estimate: d.estimate ?? "",
  };
  const onItem = (key: string, v: FieldValue) => {
    clearError(key);
    if (key === "priority") return set({ priority: typeof v === "string" ? v : priority });
    if (key === "priority_reason" || key === "estimate") return set({ [key]: typeof v === "string" ? v : "" });
    update((cur) => ({ ...cur, fields: { ...(cur.fields ?? {}), [key]: v } }));
  };

  const fromServer = (r: CallErr) => {
    if (r.kind === "unauthenticated") return onExpired();
    if (r.kind === "rate_limited") return setWait(r.retryAfterSec ?? 60);
    if (r.kind === "too_large") return setTooLarge(r.message ?? TOO_LARGE);
    // 作る口の 403 は作る操作の断り（E-SEC-006・K-452 と同じ操作の文。決める人 answer=13cf83d4f60d）
    if (r.kind === "forbidden") return setBox("E-SEC-006");
    if (r.status === 409 || r.status === 404 || r.status === 422) {
      const placed = placeCreateError(r, { master, values: d.fields ?? {} });
      setErrors(placed.fields);
      // 選んだ状態が作るときに選べない段になった：状態のマスタを読み直す（K-1442・K-1488）
      if (r.code === STAGE_NOT_CREATABLE) retryStages();
      return setBox(placed.box && placed.box in CATALOG ? placed.box : placed.box ? PAGE_ERROR.loadFailed : null);
    }
    setBox(PAGE_ERROR.loadFailed);
  };

  const focusFirst = (f: Fields) => {
    const key = FOCUS_ORDER.find((k) => f[k]) ?? Object.keys(f)[0];
    if (!key) return;
    focusTargetOf(key)?.focus();
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (sending.current || keeping.current) return;
    setBox(null);
    setKeepNote(null);
    setWait(null);
    setTooLarge(null);
    const f = {
      ...checkForm(d),
      ...checkFields(master, d.fields ?? {}, {
        priority,
        priority_reason: d.priority_reason ?? "",
        estimate: d.estimate ?? "",
        priorities: prioRows,
      }),
    };
    setErrors(f);
    if (Object.keys(f).length) return focusFirst(f);
    sending.current = true;
    setBusy(true);
    try {
      const minutes = toMinutes(d.estimate);
      const sendStage = stageState === "ok" && stages.some((s) => s.id === d.stage_id) ? d.stage_id : null;
      const sendMilestone =
        milestoneState === "ok" && milestones.some((m) => m.id === d.milestone_id) ? d.milestone_id : null;
      const links = toLinksPayload(d.links ?? []);
      const r = await call("createTicket", {
        body: {
          scope_id: d.scope_id!,
          kind_id: d.kind_id!,
          title: (d.title ?? "").trim(),
          assignee_member_id: d.assignee_member_id!,
          due_on: d.due_on!,
          ...(d.start_on ? { start_on: d.start_on } : {}),
          priority,
          // 理由は選んだ段が必須のときだけ（必須でない段に理由を送らない・K-1424 の 409 E-CONF-042）
          ...(reasonStageOf(priority, prioRows) ? { priority_reason: d.priority_reason ?? "" } : {}),
          ...(d.parent_ticket_id ? { parent_ticket_id: d.parent_ticket_id } : {}),
          // 状態・節目は人が選んだ物だけ（読めない間・マスタに無い値は送らない＝口の既定・K-1488・K-1492）
          ...(sendStage ? { stage_id: sendStage } : {}),
          ...(sendMilestone ? { milestone_id: sendMilestone } : {}),
          ...(minutes !== null ? { estimate_minutes: minutes } : {}),
          body: toCreateBody(body) as unknown as Record<string, unknown>,
          fields: toPayload(master, d.fields ?? {}),
          specs: d.specs ?? [],
          notify_member_ids: d.notify_member_ids ?? [],
          draft_id: draftId.current,
          // 作るときにつなぐ相手（K-580・口は K-581）。契約の生成した型は links を string[] とするが、口は [{ kind, other_ticket_id }] を受ける
          ...(links ? { links: links as unknown as string[] } : {}),
        },
        screenId: "tickets",
      });
      if (!r.ok) return fromServer(r);
      const id = String((r.data as { id: string }).id);
      // 作る時の会話があれば、このチケットへ移して右のパネルの AI のタブで開く（無ければ今までどおり・K-767・D-153.36）
      const adopted = await talk.adopt(id);
      // 作れたので確かめを外してから移る（開いていた確かめの小窓も閉じる・K1471-UI-022）
      guard.release(() => {
        if (adopted.kind === "none") return onCreated(id);
        window.location.assign(`/tickets/${id}?ai=1${adopted.kind === "failed" ? "&adopt=failed" : ""}`);
      });
    } finally {
      sending.current = false;
      setBusy(false);
    }
  };

  /** 下書きのまま閉じる：書きかけなら 1 回残して答えを待ち、残せたら閉じる。残せなければ留まって知らせる（書いたものは画面に残す） */
  const closeKeep = async () => {
    if (keeping.current || sending.current) return;
    if (!dirty) return guard.release(onClose);
    keeping.current = true;
    setClosing(true);
    setKeepNote(null);
    setTooLarge(null);
    setBox(null);
    setWait(null);
    try {
      const r = await saveDraft(draftId.current, d);
      if (!alive.current) return;
      if (r.kind === "saved") return guard.release(onClose);
      if (r.kind === "expired") return onExpired();
      if (r.kind === "too_large") return setTooLarge(r.message ?? TOO_LARGE);
      // もうチケットになった下書き（別のタブで作った・D-129.13）：次に押したら新しい id で残す
      if (r.kind === "used") draftId.current = newDraftId();
      setKeepNote({ kind: r.kind });
    } finally {
      keeping.current = false;
      if (alive.current) setClosing(false);
    }
  };

  /** AI の案を欄に入れる（K-777）：題名・本文は案の字に替え（本文のひな形の薄い節も消す）・確認項目は案が足した後の並び。口は呼ばない */
  const applyProposal: ApplyProposal = (next, keys) => {
    const pick = new Set(keys);
    const cur = now.current;
    const nextD: DraftBody = {
      ...cur,
      ...(pick.has("title") ? { title: next.title } : {}),
      ...(pick.has("body") ? { body: { doc: docOfText(next.body), edited: true, dismissed: true } } : {}),
      ...(pick.has("checks") ? { specs: [...next.checks] } : {}),
    };
    for (const k of keys) clearError(k === "checks" ? "specs" : k);
    update(() => nextD);
    now.current = nextD;
    const passed: DraftNow = draftOf(nextD as unknown as Parameters<typeof draftOf>[0]);
    const patch: Partial<DraftNow> = {};
    const marks: Partial<Record<DraftKey, string>> = {};
    for (const k of keys) {
      if (k === "title") patch.title = passed.title;
      if (k === "body") patch.body = passed.body;
      if (k === "checks") patch.checks = passed.checks;
      marks[k] = markKey(passed, k);
    }
    // 案のままの欄は edited に入れない（次に言うとき、入れた後に人が直した欄だけが渡る・K777-UI-008・009）
    talk.rebase(patch);
    setApplied((m) => ({ ...m, ...marks }));
  };
  /** 「過去のチケットから複製」の前：書きかけなら確かめ、［移る］で欄と会話を開いたときに戻してから元を選ぶ小窓を開く（K1471-UI-012・013） */
  const beforeDuplicate = (open: () => void) =>
    guard.confirmLeave(() => {
      if (base) {
        setD(base);
        now.current = base;
      }
      setApplied({});
      setErrors({});
      talk.reset();
      open();
    });
  const nowDraft = draftOf(d as unknown as Parameters<typeof draftOf>[0]);

  const people = choices.members;
  const showNote = !body.dismissed && Boolean(kind?.body_template) && hasGhost(body.doc);
  const parentProps = {
    value: d.parent_ticket_id ?? null,
    onChange: (id: string | null) => set({ parent_ticket_id: id }),
    onCopy: (id: string) => set({ assignee_member_id: id }),
    due: d.due_on ?? null,
    ...(errors["parent_ticket_id"] ? { error: errors["parent_ticket_id"] } : {}),
  };
  const scopeOptions: KOption[] = choices.scopes.map((s) => ({
    value: s.id,
    label: s.ticket_prefix ? `${s.name}（${s.ticket_prefix}）` : s.name,
    look: { kind: "plain", name: s.name, ...(s.ticket_prefix ? { sub: s.ticket_prefix } : {}) },
  }));
  const kindOptions: KOption[] = choices.kinds.map((k) => ({
    value: k.id,
    label: k.name,
    look: { kind: "kind", name: k.name },
  }));
  const stageOptions: KOption[] = stages.map((s) => ({
    value: s.id,
    label: s.name,
    look: { kind: "stage", name: s.name, ...(s.key ? { key: s.key } : {}) },
    ...(notCreatable(s) ? { disabled: true } : {}),
  }));
  const milestoneOptions: KOption[] = milestones.map((m) => ({
    value: m.id,
    label: m.name,
    look: { kind: "milestone", name: m.name, due: monthDay(m.due_on) },
  }));
  // 属性の行の中の選ぶ欄は項目名を読み上げだけに残し（labelHidden）、行の形（size="row"）で置く（名前は行の名前の列が持つ・K-1460）
  const kindSelect = (
    <KSelect
      label="種別"
      name="kind_id"
      required
      labelHidden
      size="row"
      value={d.kind_id ?? null}
      options={kindOptions}
      onChange={(v) => {
        clearError("kind_id");
        changeKind(v);
      }}
      error={errors["kind_id"] ?? null}
    />
  );
  // グループ：書けるグループが 2 つ以上なら選ぶ欄、1 つならその名前の字だけ（作る口の scope_id はそのグループ・K442-UI-021）
  const groupSlot =
    choices.scopes.length >= 2 ? (
      <KSelect
        label="グループ"
        name="scope_id"
        required
        labelHidden
        size="row"
        value={d.scope_id ?? null}
        options={scopeOptions}
        onChange={(v) => {
          clearError("scope_id");
          set({ scope_id: v });
        }}
        error={errors["scope_id"] ?? null}
      />
    ) : (
      <>
        <span>{choices.scopes[0]?.name ?? ""}</span>
        {errors["scope_id"] ? <p className="k-err">{errors["scope_id"]}</p> : null}
      </>
    );

  return (
    <>
      {guard.dialog}
      <CreateHead
        beforeDuplicate={beforeDuplicate}
        drafts={
          <DraftsButton
            list={draftsList}
            currentId={draftId.current}
            onOpen={(id) => requestLeave(() => router.push(`/tickets?new=1&draft=${encodeURIComponent(id)}`))}
            onDeletedCurrent={() => {
              draftId.current = newDraftId();
            }}
            onExpired={onExpired}
          />
        }
        action={
          <>
            <Button
              variant="outlined"
              type="button"
              onClick={() => void closeKeep()}
              loading={closing}
              disabled={busy || !ready}
            >
              下書きのまま閉じる
            </Button>
            <Button type="submit" form={FORM_ID} loading={busy} disabled={!ready || closing}>
              作る
            </Button>
          </>
        }
      />
      <CreateTalkFrame talk={talk} draft={draftNow} onApply={applyProposal}>
        <section className="k-create-wrap" aria-label="チケットを作る">
          {opened.kind === "loading" ? <Loading label="書きかけを読み込んでいます…" /> : null}
          {opened.kind === "failed" ? (
            <Callout tone="danger" title="下書きを読み込めませんでした">
              <Button variant="outlined" size="sm" type="button" onClick={retryOpen}>
                もう一度
              </Button>
            </Callout>
          ) : null}
          {opened.kind === "ready" && opened.missing ? (
            <Callout tone="info" title="この下書きは見つかりませんでした">
              消したか、もうチケットになっています
            </Callout>
          ) : null}
          <form id={FORM_ID} className="k-f4d-page" noValidate onSubmit={(e) => void submit(e)} hidden={!ready}>
            <div className="k-f4d-parent">
              <ParentSlot place="top" {...parentProps} />
            </div>
            <div className="k-create-title">
              <TextField
                label="題名"
                name="title"
                /* 項目名は読み上げだけ（見えない）なので必須の印 * は付けず aria-required で必須を伝える：隠れた物も読む名前でも「題名」のまま（K-1471 UI-001） */
                aria-required
                className="k-ntitle"
                placeholder="題名"
                value={d.title ?? ""}
                onChange={(e) => {
                  clearError("title");
                  set({ title: e.target.value });
                }}
                error={errors["title"]}
              />
              <FieldMark applied={applied.title} now={markKey(nowDraft, "title")} />
            </div>
            <ItemsTable
              mode="create"
              look="props"
              fields={master}
              values={values}
              errors={errors}
              onChange={onItem}
              people={people}
              me={choices.member}
              customState={customState}
              onRetry={retry}
              priorities={prioRows}
              prioritiesState={prioState}
              onRetryPriorities={() => void prios.refetch()}
              slots={{
                assignee: (
                  <div className="k-f4d-inline">
                    <KSelect
                      label="担当者"
                      name="assignee_member_id"
                      required
                      searchable
                      labelHidden
                      size="row"
                      value={d.assignee_member_id ?? null}
                      options={personOptions(people, choices.member)}
                      onChange={(v) => {
                        clearError("assignee_member_id");
                        set({ assignee_member_id: v });
                      }}
                      error={errors["assignee_member_id"] ?? null}
                    />
                    <Button
                      variant="outlined"
                      size="sm"
                      type="button"
                      onClick={() => {
                        clearError("assignee_member_id");
                        set({ assignee_member_id: choices.member });
                      }}
                    >
                      私が担当
                    </Button>
                  </div>
                ),
                stage: (
                  <>
                    <KSelect
                      label="状態"
                      labelHidden
                      size="row"
                      name="stage_id"
                      value={d.stage_id ?? stages[0]?.id ?? null}
                      options={stageOptions}
                      disabled={stageState !== "ok"}
                      onChange={(v) => {
                        clearError("stage_id");
                        setGone((g) => ({ ...g, stage: false }));
                        set({ stage_id: v });
                      }}
                      error={errors["stage_id"]}
                      {...(gone.stage ? { description: GONE_NOTE.stage } : {})}
                    />
                    {stageState === "error" ? <MasterRetry what="状態" onRetry={retryStages} /> : null}
                  </>
                ),
                milestone: (
                  <>
                    <KSelect
                      label="節目"
                      labelHidden
                      size="row"
                      name="milestone_id"
                      placeholder="選ぶ"
                      value={d.milestone_id ?? null}
                      options={milestoneOptions}
                      empty="節目がありません"
                      disabled={milestoneState !== "ok"}
                      {...(canMakeMilestone ? { foot: <MilestoneFoot /> } : {})}
                      onChange={(v) => {
                        setGone((g) => ({ ...g, milestone: false }));
                        set({ milestone_id: v });
                      }}
                      {...(gone.milestone ? { description: GONE_NOTE.milestone } : {})}
                    />
                    {milestoneState === "error" ? <MasterRetry what="節目" onRetry={retryMilestones} /> : null}
                  </>
                ),
                kind: kindSelect,
                start: (
                  <DateField
                    key={ready ? "ready" : "loading"}
                    label="開始日"
                    name="start_on"
                    value={d.start_on || null}
                    today={todayJst()}
                    clearable
                    {...(d.due_on ? { other: { ymd: d.due_on, role: "due" as const } } : {})}
                    {...(errors["start_on"] ? { error: errors["start_on"] } : {})}
                    onChange={(ymd) => {
                      clearError("start_on");
                      set({ start_on: ymd ?? "" });
                    }}
                  />
                ),
                due: (
                  <DateField
                    key={ready ? "ready" : "loading"}
                    label="期限"
                    name="due_on"
                    required
                    value={d.due_on || null}
                    today={todayJst()}
                    min={todayJst()}
                    {...(d.start_on ? { other: { ymd: d.start_on, role: "start" as const } } : {})}
                    {...(errors["due_on"] ? { error: errors["due_on"] } : {})}
                    onChange={(ymd) => {
                      clearError("due_on");
                      set({ due_on: ymd ?? "" });
                    }}
                  />
                ),
                group: groupSlot,
                parent: <ParentSlot place="row" {...parentProps} />,
              }}
            />
            {showNote ? (
              <div className="k-f4d-tplnote">
                <span>{`種別「${kind?.name ?? ""}」のひな形が入っています。消しても、自由に書き換えても構いません`}</span>
                <Button variant="ghost" size="sm" type="button" onClick={() => set({ body: dismissTemplate(body) })}>
                  ひな形を消す
                </Button>
              </div>
            ) : null}
            {applied.body !== undefined ? (
              <p className="k-create-marked">
                本文
                <FieldMark applied={applied.body} now={markKey(nowDraft, "body")} />
              </p>
            ) : null}
            <section className="k-f4d-box" aria-label="本文">
              <DocEditor
                doc={body.doc}
                onChange={(doc) => update((cur) => ({ ...cur, body: onBodyEdit(cur.body ?? body, doc) }))}
              />
            </section>
            <section className="k-detail-specs" aria-labelledby={SPECS_HEAD_ID}>
              <h2 id={SPECS_HEAD_ID}>確認項目</h2>
              <FieldMark applied={applied.checks} now={markKey(nowDraft, "checks")} />
              <SpecsItem mode="create" lines={d.specs ?? []} onChange={(specs) => set({ specs })} />
            </section>
            <div className="k-f4d-links">
              <LinksSlot value={d.links ?? []} onChange={(links) => set({ links })} busy={busy} title={d.title ?? ""} />
            </div>
            <DropOff />
            <NotifyPicker
              people={people}
              chosen={d.notify_member_ids ?? []}
              onChange={(ids) => set({ notify_member_ids: ids })}
            />
            <CreateNotes wait={wait} tooLarge={tooLarge} keepNote={keepNote} box={box} />
          </form>
        </section>
      </CreateTalkFrame>
    </>
  );
}

/** 道の印（?parent=）の親の id：uuid の形のときだけ（形が違う・空は捨てる） */
export const seedParent = (values: readonly string[]): string | undefined =>
  values.length === 1 && isUuid(values[0]!) ? values[0] : undefined;
