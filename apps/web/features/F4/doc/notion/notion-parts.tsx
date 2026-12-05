"use client";
// チケットの詳細を Notion の頁の作法に寄せた部品（v1.0.4 の下絵・代表の要望）。真似るのは作法だけで、色・字・部品は正本のトークンと Kaname の部品。
//   ・頭に大きな題名：そのまま押して直せる（欄の箱に見せない）
//   ・題名の下に属性の並び：左に名前・右に値。値を押すとその場で KSelect・DateField が開く（D2 の部品）
//   ・本文：固定の道具の帯は出さない。行の頭で「/」→ 部品の小窓（SlashMenu）。字を選ぶ → 浮く小さな帯（BubbleBar）。
//     行にホバー → 左に「＋」と「⋮⋮（動かす）」（BlockRow）。確認項目も本文の中のチェックの行
//   ・やり取り・更新の記録は本文の下
//   下絵では「開いた形」を props で渡す（本番は TipTap の BubbleMenu・Suggestion・DragHandle が出す。報告の「変えるファイル」）
import {
  Bold,
  Bot,
  Building2,
  CalendarDays,
  ChevronDown,
  CircleDot,
  Code,
  Copy,
  Flag,
  GripVertical,
  Heading1,
  Heading2,
  Heading3,
  Highlighter,
  Image as ImageIcon,
  Italic,
  Link as LinkIcon,
  List,
  ListChecks,
  ListOrdered,
  Milestone,
  Minus,
  PanelRight,
  Pilcrow,
  Plus,
  Quote,
  Redo2,
  Strikethrough,
  Subscript,
  Superscript,
  Table,
  Tag,
  TextAlignStart,
  Underline,
  Undo2,
  User,
  Users,
  type LucideIcon,
} from "lucide-react";
import {
  Fragment,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type ClipboardEvent,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { Button, Checkbox, DateField, KSelect, type KOption } from "@/components/k";
import { InertButton } from "@/features/F4/create-ticket/detail-head";
import { BillTable, Img } from "../views";
import { TalkBody } from "../thread-views";
import "@/features/F4/create-ticket/ticket-detail.css";
import "../doc.css";
import "../thread.css";
import "./notion.css";

// ---------------------------------------------------------------- 題名
/** 題名を確かめて送った結果（K-1458）。ok＝閉じる（text があれば欄の字をそれにする）・field＝欄は書いた字のまま開いて下に文・revert＝元の字に戻す */
export type CommitResult = { kind: "ok"; text?: string } | { kind: "field"; text: string } | { kind: "revert" };

interface InlineTitleProps {
  value: string;
  placeholder?: string;
  /** 下絵：直している最中の形（欄に面と入力の印・K-1458 の v104-notion-title-edit） */
  editing?: boolean;
  /** 見出しの段（既定 1＝頁。窓の中は 2） */
  level?: 1 | 2;
  /** 直せるか（偽なら欄を出さず字だけ・既定 真） */
  editable?: boolean;
  /** Enter か外へ焦点が移ったときに書いた字を渡す（無ければ下絵の形：押しても送らない） */
  onCommit?: (text: string) => Promise<CommitResult>;
  /** 見出しの id（区画の aria-labelledby が指す） */
  id?: string;
  /** 見出しに足すクラス（窓の h2 の k-list-detail-title など） */
  className?: string;
}

/** 題名：見出しの大きさの字のまま押して直す（欄の箱・縁を出さない）。見出しの役のまま（名前は題名の字）、
 *  中に「題名」の欄（span role="textbox"）を置く。空のときは欄に薄い字の案内（data-placeholder）。
 *  見出しの段は頁で h1・窓（compact）の中で h2（頁の h1 は 1 つ・K-1411 の窓の h2・K-1454 の h2.k-ntitle と同じ）。字の大きさは .k-ntitle（h1）、窓の h2 は k-list-detail-title で正本 list-detail-side-title（notion.css・answer=15c84a69a962）。
 *  本物（onCommit あり・K-1458）：焦点がある間だけ欄に data-editing。Enter・外で送る・Esc で戻す・変換の Enter と Shift+Enter は何もしない・貼り付けは字だけ */
export function InlineTitle(p: InlineTitleProps) {
  const Heading = p.level === 2 ? "h2" : "h1";
  if (p.editable === false) {
    return (
      <Heading id={p.id} className={p.className ? `k-ntitle ${p.className}` : "k-ntitle"}>
        {p.value}
      </Heading>
    );
  }
  if (!p.onCommit) {
    const editing = p.editing ?? false;
    return (
      <Heading id={p.id} className={p.className ? `k-ntitle ${p.className}` : "k-ntitle"}>
        <span
          className="k-ntitle-input"
          contentEditable
          suppressContentEditableWarning
          role="textbox"
          aria-label="題名"
          data-placeholder={p.placeholder ?? "題名"}
          data-empty={p.value ? undefined : ""}
          data-editing={editing ? "" : undefined}
        >
          {p.value}
          {editing ? <span className="k-ncaret" aria-hidden="true" /> : null}
        </span>
      </Heading>
    );
  }
  return <LiveTitle {...p} onCommit={p.onCommit} Heading={Heading} />;
}

/** 欄の字（書式・改行を持たない） */
const textOfBox = (el: HTMLElement): string => (el.textContent ?? "").replace(/[\r\n]+/g, " ");

/** 今の選びの場所に字だけを入れる（選びが欄の外なら終わりに足す） */
function insertPlain(el: HTMLElement, text: string): void {
  const sel = window.getSelection();
  const range = sel && sel.rangeCount > 0 ? sel.getRangeAt(0) : null;
  const node = document.createTextNode(text);
  if (range && el.contains(range.commonAncestorContainer)) {
    range.deleteContents();
    range.insertNode(node);
  } else {
    el.append(node);
  }
  el.normalize();
  const after = document.createRange();
  after.setStartAfter(node.isConnected ? node : el);
  after.collapse(true);
  sel?.removeAllRanges();
  sel?.addRange(after);
}

function LiveTitle({
  value,
  placeholder = "題名",
  onCommit,
  id,
  Heading,
  className,
}: InlineTitleProps & { onCommit: (text: string) => Promise<CommitResult>; Heading: "h1" | "h2" }) {
  const box = useRef<HTMLSpanElement>(null);
  const sending = useRef(false);
  const [focused, setFocused] = useState(false);
  const [empty, setEmpty] = useState(value === "");
  const [error, setError] = useState<string | null>(null);
  const errId = useId();
  const put = (text: string) => {
    if (box.current) box.current.textContent = text;
    setEmpty(text === "");
  };
  // 欄の字は React に描かせない（打った字の上に描き直さない）。値が替わったら、直していない間だけ入れ直す
  useLayoutEffect(() => {
    const el = box.current;
    if (el && document.activeElement !== el) {
      el.textContent = value;
      setEmpty(value === "");
    }
  }, [value]);
  const commit = async (how: "enter" | "blur") => {
    const el = box.current;
    if (!el || sending.current) return;
    sending.current = true;
    try {
      const r = await onCommit(textOfBox(el));
      if (r.kind === "field") {
        setError(r.text);
        return;
      }
      setError(null);
      put(r.kind === "ok" ? (r.text ?? textOfBox(el)) : value);
      if (how === "enter") el.blur();
    } finally {
      sending.current = false;
    }
  };
  const onKeyDown = (e: KeyboardEvent<HTMLSpanElement>) => {
    if (e.key === "Escape") {
      e.preventDefault();
      if (sending.current) return;
      setError(null);
      put(value);
      box.current?.blur();
      return;
    }
    if (e.key !== "Enter") return;
    // 変換を確定する Enter は捨てる（保存せず開いたまま・components/ai/composer.tsx と同じ形）
    if (e.nativeEvent.isComposing || e.keyCode === 229) return;
    e.preventDefault();
    if (e.shiftKey) return; // 題名は 1 行：改行を入れず保存もしない
    void commit("enter");
  };
  const onPaste = (e: ClipboardEvent<HTMLSpanElement>) => {
    e.preventDefault();
    const el = box.current;
    if (!el) return;
    insertPlain(el, e.clipboardData.getData("text/plain").replace(/\r\n|\r|\n/g, " "));
    setEmpty(textOfBox(el) === "");
  };
  const onInput = () => {
    const el = box.current;
    if (!el) return;
    // 欄の中に要素（改行の br など）が入ったら字だけに戻す
    if (el.querySelector("*")) {
      el.textContent = textOfBox(el);
      const sel = window.getSelection();
      sel?.selectAllChildren(el);
      sel?.collapseToEnd();
    }
    setEmpty(textOfBox(el) === "");
  };
  return (
    <>
      <Heading id={id} className={className ? `k-ntitle ${className}` : "k-ntitle"}>
        <span
          ref={box}
          className="k-ntitle-input"
          contentEditable="plaintext-only"
          suppressContentEditableWarning
          role="textbox"
          aria-label="題名"
          aria-describedby={error ? errId : undefined}
          aria-invalid={error ? true : undefined}
          data-placeholder={placeholder}
          data-empty={empty ? "" : undefined}
          data-editing={focused || undefined}
          onFocus={() => setFocused(true)}
          onBlur={() => {
            setFocused(false);
            void commit("blur");
          }}
          onKeyDown={onKeyDown}
          onPaste={onPaste}
          onInput={onInput}
        />
      </Heading>
      {error ? (
        <p id={errId} className="k-ntitle-err" role="alert">
          {error}
        </p>
      ) : null}
    </>
  );
}

// ---------------------------------------------------------------- 属性の並び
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

export function PropList({ open = null }: { open?: OpenProp }) {
  return (
    <section className="k-props" aria-label="属性">
      <PropRow icon={CircleDot} name="状態">
        <KSelect
          label="状態"
          labelHidden
          name="prop-stage"
          size="row"
          options={STAGES}
          value="作業中"
          {...(open === "stage" ? { defaultOpen: true } : {})}
        />
      </PropRow>
      <PropRow icon={User} name="担当者">
        <KSelect
          label="担当者"
          labelHidden
          name="prop-assignee"
          size="row"
          options={PEOPLE}
          value="m-takamoto"
          searchable
        />
      </PropRow>
      <PropRow icon={Flag} name="優先度">
        <KSelect label="優先度" labelHidden name="prop-priority" size="row" options={PRIORITIES} value="mid" />
      </PropRow>
      <PropRow icon={Tag} name="種別">
        <KSelect
          label="種別"
          labelHidden
          name="prop-kind"
          size="row"
          options={KINDS}
          value="タスク"
          {...(open === "kind" ? { defaultOpen: true } : {})}
        />
      </PropRow>
      <PropRow icon={CalendarDays} name="期限">
        <DateField
          label="期限"
          name="prop-due"
          value="2026-12-10"
          today={TODAY}
          min={TODAY}
          other={{ ymd: "2026-12-01", role: "start" }}
          {...(open === "due" ? { defaultOpen: true } : {})}
        />
      </PropRow>
      <PropRow icon={CalendarDays} name="開始日">
        <DateField
          label="開始日"
          name="prop-start"
          value="2026-12-01"
          today={TODAY}
          clearable
          other={{ ymd: "2026-12-10", role: "due" }}
        />
      </PropRow>
      <PropRow icon={Milestone} name="節目">
        <KSelect label="節目" labelHidden name="prop-milestone" size="row" options={MILESTONES} value="m12" />
      </PropRow>
      <PropRow icon={Users} name="グループ">
        <KSelect label="グループ" labelHidden name="prop-group" size="row" options={GROUPS} value="eg" />
      </PropRow>
      <PropRow icon={Building2} name="PJコード">
        <span
          className="k-prop-text"
          contentEditable
          suppressContentEditableWarning
          role="textbox"
          aria-label="PJコード"
        >
          SK-2026-12
        </span>
      </PropRow>
    </section>
  );
}

// ---------------------------------------------------------------- 本文の行
/** 本文の 1 行（部品 1 つ）。ホバーで左に「＋」（下に足す・「/」の小窓）と「⋮⋮」（つかんで動かす・メニュー） */
export function BlockRow({
  children,
  hover = false,
  after,
}: {
  children: ReactNode;
  hover?: boolean;
  after?: ReactNode;
}) {
  return (
    <div className="k-nblock" data-hover={hover || undefined}>
      <span className="k-nblock-handle">
        <button type="button" className="k-nblock-btn" aria-label="下に部品を足す" title="下に部品を足す">
          <Plus size={14} aria-hidden="true" />
        </button>
        <button
          type="button"
          className="k-nblock-btn"
          aria-label="動かす・ほかの操作"
          title="つかんで動かす（押すとメニュー）"
        >
          <GripVertical size={14} aria-hidden="true" />
        </button>
      </span>
      <div className="k-nblock-body">{children}</div>
      {after}
    </div>
  );
}

// 項目の並びと名前は本物の小窓（bar-tools.tsx の SLASH_ITEMS・K-1452）と同じ 12 個（D-128.207・answer=05455cb71c77：今の道具を全部残す）
const SLASH_ITEMS: readonly { icon: LucideIcon; name: string; hint: string; off?: boolean }[] = [
  { icon: Heading1, name: "見出し 1", hint: "大きな見出し" },
  { icon: Heading2, name: "見出し 2", hint: "中くらいの見出し" },
  { icon: Heading3, name: "見出し 3", hint: "小さな見出し" },
  { icon: Pilcrow, name: "本文", hint: "普通の段落に戻す" },
  { icon: List, name: "箇条書き", hint: "点の並び" },
  { icon: ListOrdered, name: "番号つき", hint: "番号の並び" },
  { icon: ListChecks, name: "チェック", hint: "確認項目・やること" },
  { icon: Table, name: "表", hint: "行と列・3 行 × 3 列" },
  { icon: Quote, name: "引用", hint: "人の言葉・メール" },
  { icon: Code, name: "コードの囲み", hint: "等幅の囲み" },
  { icon: Minus, name: "区切りの線", hint: "横の線" },
  { icon: ImageIcon, name: "画像", hint: "まだ使えません", off: true },
];

/** 「/」の小窓：行の頭で「/」を打つと行の下に開く。打った字で絞る・↑↓ と Enter で選ぶ・Esc で閉じる */
export function SlashMenu({ query = "" }: { query?: string }) {
  return (
    <div className="k-slash" role="listbox" aria-label="部品を入れる">
      <p className="k-slash-head">部品{query ? `（「${query}」で絞る）` : ""}</p>
      {SLASH_ITEMS.map((it, i) => (
        <div
          key={it.name}
          className="k-slash-item"
          role="option"
          aria-selected={i === 0}
          aria-disabled={it.off ? true : undefined}
        >
          <span className="k-slash-icon">
            <it.icon size={16} aria-hidden="true" />
          </span>
          <span className="k-slash-text">
            <b>{it.name}</b>
            <span>{it.hint}</span>
          </span>
        </div>
      ))}
    </div>
  );
}

interface BubbleTool {
  /** 印（「A」の字の印の道具は持たない） */
  icon?: LucideIcon;
  name: string;
  on?: boolean;
  /** 押すと開く物（▾ を付ける）：文字の色・背景の色・寄せ */
  pop?: boolean;
  /** 「A」の字の印（文字の色） */
  ink?: boolean;
}
// 並びは本物の浮く帯（bar-tools.tsx の BUBBLE_GROUPS・K-1451）と同じ 13 個・4 つの組（D-128.207・answer=05455cb71c77：今の道具を全部残す）
const BUBBLE_GROUPS: readonly (readonly BubbleTool[])[] = [
  [
    { icon: Bold, name: "太字", on: true },
    { icon: Italic, name: "斜体" },
    { icon: Underline, name: "下線" },
    { icon: Strikethrough, name: "取り消し線" },
    { icon: Code, name: "行の中のコード" },
    { icon: LinkIcon, name: "リンク" },
  ],
  [
    { name: "文字の色", pop: true, ink: true },
    { icon: Highlighter, name: "背景の色", pop: true },
  ],
  [
    { icon: Superscript, name: "上付き" },
    { icon: Subscript, name: "下付き" },
    { icon: TextAlignStart, name: "寄せ", pop: true },
  ],
  [
    { icon: Undo2, name: "戻す" },
    { icon: Redo2, name: "やり直す" },
  ],
];

function BubbleButton({ t }: { t: BubbleTool }) {
  return (
    <button
      type="button"
      className={t.ink ? "k-bubble-btn k-bubble-color" : "k-bubble-btn"}
      aria-label={t.name}
      title={t.name}
      aria-pressed={t.pop ? undefined : (t.on ?? false)}
      aria-haspopup={t.pop ? "menu" : undefined}
    >
      {t.icon ? (
        <t.icon size={15} aria-hidden="true" />
      ) : (
        <span className="k-bubble-a" aria-hidden="true">
          A
        </span>
      )}
      {t.pop ? <ChevronDown size={12} aria-hidden="true" /> : null}
    </button>
  );
}

/** 字を選んだときに上に浮く小さな帯（字の飾り・色・上下付きと寄せ・戻す／やり直す）。狭い幅では折り返す */
export function BubbleBar() {
  return (
    <div className="k-bubble" role="toolbar" aria-label="選んだ字の道具">
      {BUBBLE_GROUPS.map((g, i) => (
        <Fragment key={g[0]?.name}>
          {i > 0 ? <span className="k-bubble-sep" aria-hidden="true" /> : null}
          {g.map((t) => (
            <BubbleButton key={t.name} t={t} />
          ))}
        </Fragment>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------- 確認項目の足した直後（下絵・K-1459 の v104-notion-specs）
/** 確認項目の欄の終わり：足した直後の行（ホバーで「＋」「⋮⋮」）と「＋ 確認項目を足す」「AI の案を出す」（押せない形） */
function SpecsTail() {
  return (
    <>
      <BlockRow hover>
        <CheckRow text={ADDED_SPEC} done={false} />
      </BlockRow>
      <BlockRow>
        <div className="k-f4d-spec-acts">
          <Button variant="outlined" size="sm">
            ＋ 確認項目を足す
          </Button>
          <InertButton size="sm">AI の案を出す</InertButton>
        </div>
      </BlockRow>
    </>
  );
}

// ---------------------------------------------------------------- 本文（見本）
export type DocMode = "read" | "slash" | "bubble" | "hover" | "empty" | "specs";

/** 下絵：足した直後の確認項目（v104-notion-specs） */
const ADDED_SPEC = "宛先のメールアドレスを確かめる";

const SPECS = [
  { text: "金額が見積の月額と一致している", done: true },
  { text: "請求書の宛名が「セイコー商事 株式会社 御中」", done: true },
  { text: "支払期日が 12/15 になっている", done: false },
  { text: "送る前に PDF を目で見る", done: false },
];

function CheckRow({ text, done }: { text: string; done: boolean }) {
  return (
    <div className="k-ncheck" data-done={done || undefined}>
      <Checkbox defaultChecked={done} data-choice="notion-check">
        {text}
      </Checkbox>
    </div>
  );
}

/** 本文の見本（目的・完了の条件・確認項目・前提と制約・参考）。mode で開いた形を 1 つ出す */
export function NotionDoc({ mode = "read" }: { mode?: DocMode }) {
  if (mode === "empty")
    return (
      <div className="k-f4d-doc k-ndoc">
        <BlockRow>
          <p className="k-nempty">「/」で見出し・チェック・表などを入れる。そのまま書いてもよい</p>
        </BlockRow>
      </div>
    );
  return (
    <div className="k-f4d-doc k-ndoc">
      <BlockRow>
        <h2>目的</h2>
      </BlockRow>
      <BlockRow>
        {mode === "bubble" ? (
          <p className="k-nbubble-anchor">
            セイコー商事に <span className="k-nsel">11 月分の請求を間違いなく</span>届ける。
            <BubbleBar />
          </p>
        ) : (
          <p>セイコー商事に 11 月分の請求を間違いなく届ける。</p>
        )}
      </BlockRow>
      {mode === "slash" ? (
        <BlockRow hover after={<SlashMenu />}>
          <p>
            /<span className="k-ncaret" aria-hidden="true" />
          </p>
        </BlockRow>
      ) : null}
      <BlockRow>
        <h2>確認項目</h2>
      </BlockRow>
      {SPECS.map((s, i) => (
        <BlockRow key={s.text} hover={mode === "hover" && i === 2}>
          <CheckRow {...s} />
        </BlockRow>
      ))}
      {mode === "specs" ? <SpecsTail /> : null}
      <BlockRow>
        <h2>前提と制約</h2>
      </BlockRow>
      <BlockRow>
        <p>
          <b>支払期日は 12/15</b>。月末の締めを過ぎると翌月分になるので、今週中に送る。
        </p>
      </BlockRow>
      <BlockRow>
        <BillTable />
      </BlockRow>
      <BlockRow>
        <h2>参考</h2>
      </BlockRow>
      <BlockRow>
        <blockquote className="k-f4d-quote">先月と同じ書式でお願いします（セイコー商事・経理）</blockquote>
      </BlockRow>
      <BlockRow>
        <Img caption="先月の請求書の見本.png" />
      </BlockRow>
    </div>
  );
}

// ---------------------------------------------------------------- 右のパネル（広い画面の詳細の頁だけ）
/** 右のパネルの頭の「パネルを閉じる」（下絵の詳細 detail-views.tsx の ItemsPanel もこれを読む・1 か所） */
export function PanelClose() {
  return (
    <button type="button" className="k-detail-panel-close" aria-label="パネルを閉じる" title="パネルを閉じる">
      <PanelRight size={16} aria-hidden="true" />
    </button>
  );
}

/** 右のパネル：今の詳細の右のパネルの形のまま、やり取りと AI だけを持つ（属性は題名の下へ移した・answer=995d11b3a16a）。
 *  1023 以下は今の詳細と同じく本文の下に回る（ticket-detail.css の .k-detail の決まり） */
export function NotionPanel() {
  return (
    <aside aria-label="チケットのパネル" className="k-detail-panel">
      <PanelClose />
      <nav aria-label="パネルのタブ" className="k-detail-tabs">
        <button type="button" aria-current="page">
          やり取り
        </button>
        <button type="button" aria-disabled="true" tabIndex={-1} title="まだ使えません">
          <Bot size={14} aria-hidden="true" />
          高本のAI
        </button>
      </nav>
      <TalkBody />
    </aside>
  );
}

/** 詳細の頁（広い画面は 2 列：左に題名・属性・本文、右にやり取りと AI のパネル。1023 以下は 1 列でパネルが本文の下） */
export function NotionDetailPage({
  mode = "read",
  open = null,
  titleEditing = false,
}: {
  mode?: DocMode;
  open?: OpenProp;
  titleEditing?: boolean;
}) {
  return (
    <div className="k-detail k-nsplit">
      <section className="k-root k-nsplit-main" aria-label="チケットの本文">
        <NotionTicket mode={mode} open={open} activity={false} titleEditing={titleEditing} />
      </section>
      <NotionPanel />
    </div>
  );
}

// ---------------------------------------------------------------- 頁の組み立て
/** 頁の上の行：番号と操作（題名の上・小さく）。操作は今の詳細と同じ並び */
export function PageTop({ compact = false }: { compact?: boolean }) {
  return (
    <div className="k-ntop">
      <span className="k-ntop-id">
        <span className="k-ntop-number">EG-128</span>
        <button type="button" className="k-nblock-btn" aria-label="番号をコピー" title="番号をコピー">
          <Copy size={12} aria-hidden="true" />
        </button>
        <span className="k-ntop-dim">作成 11/20 17:44 ・ 高本</span>
      </span>
      {compact ? null : (
        <span className="k-ntop-acts">
          <InertButton size="sm">複製</InertButton>
          <InertButton size="sm">版と差分</InertButton>
          <InertButton size="sm">
            <Bot size={13} aria-hidden="true" />
            AI に任せる
          </InertButton>
          <Button size="sm" className="k-f4d-done">
            完了にする
          </Button>
          <InertButton size="sm" label="ほかの操作" className="k-detail-more">
            …
          </InertButton>
        </span>
      )}
    </div>
  );
}

export const TITLE = "セイコー商事の 11 月分の請求書を送る";
/** 下絵：題名を直している最中の字（v104-notion-title-edit） */
const EDITING_TITLE = "セイコー商事の 11 月分と 12 月分の請求書を送る";

/** チケット 1 枚（頁・右の窓・中央の窓で同じ物）。compact は窓の中（頭の操作は窓の頭が持つ・題名は h2）。
 *  やり取りの区画は region「やり取り」（K-1454 の本番の窓の TalkSection と同じ名前）で、見出しは「やり取り・更新の記録」 */
export function NotionTicket({
  mode = "read",
  open = null,
  compact = false,
  title = TITLE,
  activity = true,
  creating = false,
  titleEditing = false,
  foot,
}: {
  mode?: DocMode;
  open?: OpenProp;
  compact?: boolean;
  title?: string;
  activity?: boolean;
  /** 作る画面（番号・作成・操作の行は出さない） */
  creating?: boolean;
  /** 列の下の足（作る画面の「作る」など） */
  foot?: ReactNode;
  /** 下絵：題名を直している最中の形 */
  titleEditing?: boolean;
}) {
  return (
    <article className="k-nticket" data-compact={compact || undefined}>
      {creating ? null : <PageTop compact={compact} />}
      <InlineTitle
        value={titleEditing ? EDITING_TITLE : title}
        editing={titleEditing}
        level={compact ? 2 : 1}
        {...(compact ? { className: "k-list-detail-title" } : {})}
      />
      <PropList open={open} />
      <NotionDoc mode={mode} />
      {activity ? (
        <section className="k-nactivity" aria-label="やり取り">
          <h2 className="k-nactivity-title">やり取り・更新の記録</h2>
          <TalkBody />
        </section>
      ) : null}
      {foot ? <div className="k-ncreate-foot">{foot}</div> : null}
    </article>
  );
}
