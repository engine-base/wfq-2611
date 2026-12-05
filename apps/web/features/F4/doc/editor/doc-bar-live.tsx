"use client";
// 浮く帯（『選んだ字の道具』・K-1451）の中身：字の道具のボタンと区切りの並び（包む div は無い）。並びと印は bar-tools.tsx の BUBBLE_GROUPS。
//   帯そのもの（role="toolbar"・名前・class k-bubble・キーの扱い）は doc-editor-live.tsx の BubbleMenu（@tiptap/react/menus）が作る浮く div で、
//   この部品はその中へ portal で入る。表の中にカーソルが在るときだけ最後に『表』（メニュー table-menu.tsx）を足す。
//   K-567 が動かす：戻す・やり直す・太字・斜体・下線・取り消し線・行の中のコード・リンク。
//   K-587 が動かす：上付き・下付き・寄せ（K-1451 で 4 つを 1 つのメニュー『寄せ』にまとめた・押せない形は canSetTextAlign）。
//   K-568 が動かす：文字の色・背景の色（小さな画面 color-popover.tsx を帯の中・帯の下に開く）・表。
//   置けない場所では押せない形（aria-disabled・D-145.9）。Tab の停止点は 1 つ（最初は『太字』・押した後は最後にいた道具）で、
//   ← → Home End で隣の道具へ移る（roving tabindex・moveInBubble）。押された道具は aria-pressed
import { Fragment, useCallback, useEffect, useState, type MouseEvent, type ReactNode, type RefObject } from "react";
import type { Editor } from "@tiptap/react";
import type { EditorState } from "@tiptap/pm/state";
import { ChevronDown } from "lucide-react";
import { ALIGN_ITEMS, BUBBLE_GROUPS, TABLE_GROUP, type BarTool } from "../bar-tools";
import { BarMenu, type BarMenuItem } from "./bar-menu";
import { COLOR_TOOL, ColorPopover, type ColorKind } from "./color-popover";
import { TableMenu } from "./table-menu";
import { focusNow } from "./bar/use-block-button";
import { useColorHighlight } from "./bar/use-color-highlight";
import { useEditorTick, useMarkButton, type MarkType } from "./bar/use-mark-button";
import { canSetTextAlign, isTextAlignActive, setTextAlign } from "./bar/use-text-align";
import { useTextColor } from "./bar/use-text-color";
import { useUndoRedo, type UndoRedoAction } from "./bar/use-undo-redo";

const WHY = "まだ使えません";
const MARKS: Record<string, MarkType> = {
  太字: "bold",
  斜体: "italic",
  下線: "underline",
  取り消し線: "strike",
  行の中のコード: "code",
};
const HISTORY: Record<string, UndoRedoAction> = { 戻す: "undo", やり直す: "redo" };
/** 上付き・下付きは同時に付かない：付けるときにもう片方を外す */
const SCRIPTS: Record<string, readonly [MarkType, MarkType]> = {
  上付き: ["superscript", "subscript"],
  下付き: ["subscript", "superscript"],
};
const COLORS: Record<string, ColorKind> = { [COLOR_TOOL.text]: "text", [COLOR_TOOL.background]: "background" };
const TABLE = "表";
const ALIGN = "寄せ";
const LINK = "リンク";
export const FIRST_STOP = "太字";
/** 帯の道具（帯の直下の data-tool を持つ物。開いた小さな画面の中のボタンは入らない） */
const TOOLS = ":scope > [data-tool]";

/** 選びが表の中か */
export function inTable(state: EditorState): boolean {
  const { $from } = state.selection;
  for (let d = $from.depth; d > 0; d--) if ($from.node(d).type.name === "table") return true;
  return false;
}

/** 浮く帯の中で ← → Home End を押したとき、隣の道具（最初・最後）へ焦点を移す。扱ったら true。
 *  受けるのは浮く div に直に付けた native の keydown（doc-editor-live.tsx）で、currentTarget はその div */
export function moveInBubble(e: globalThis.KeyboardEvent): boolean {
  if (e.key !== "ArrowRight" && e.key !== "ArrowLeft" && e.key !== "Home" && e.key !== "End") return false;
  const root = e.currentTarget;
  if (!(root instanceof HTMLElement)) return false;
  const tools = Array.from(root.querySelectorAll<HTMLElement>(TOOLS));
  // 帯の道具の上のキーだけ（小さな画面の入力の中の ← → は字の上を動く）
  const at = tools.findIndex((t) => t === e.target);
  if (at < 0) return false;
  e.preventDefault();
  const last = tools.length - 1;
  const next =
    e.key === "Home"
      ? 0
      : e.key === "End"
        ? last
        : e.key === "ArrowRight"
          ? (at + 1) % tools.length
          : (at - 1 + tools.length) % tools.length;
  tools[next]?.focus();
  return true;
}

/** 浮く帯の停止点（tabindex が 0 の道具）に焦点を移す（Alt+F10）。移せたら true */
export function focusBubbleStop(root: HTMLElement | null): boolean {
  const tool = root?.querySelector<HTMLElement>(`${TOOLS}[tabindex="0"]`) ?? root?.querySelector<HTMLElement>(TOOLS);
  if (!tool) return false;
  tool.focus();
  return true;
}

interface ToolProps {
  tool: BarTool;
  stop: string;
  onFocusTool: (name: string) => void;
  children?: ReactNode;
}

function Chev({ tool }: { tool: BarTool }) {
  return tool.pop ? <ChevronDown size={12} aria-hidden="true" /> : null;
}

/** 道具のボタン。編集の選びを崩さないよう押し下げでは焦点を移さない。キーボードで押したときは焦点を道具に残す（← → で続けて動けるように） */
function ToolButton({
  tool,
  stop,
  onFocusTool,
  off,
  pressed,
  extra,
  onAct,
}: ToolProps & { off: boolean; pressed?: boolean; extra?: Record<string, unknown>; onAct?: () => void }) {
  const onClick = (e: MouseEvent<HTMLButtonElement>): void => {
    if (off || !onAct) return;
    const el = e.currentTarget;
    const byKey = e.detail === 0;
    onAct();
    if (!byKey) return;
    el.focus();
    // 命令の focus()（Tiptap）は次の描画の前に編集欄へ焦点を移す（requestAnimationFrame）。その後で道具に戻す（← → で続けて動けるように）
    requestAnimationFrame(() => el.focus());
  };
  return (
    <button
      type="button"
      className={tool.name === COLOR_TOOL.text ? "k-bubble-btn k-bubble-color" : "k-bubble-btn"}
      aria-label={tool.name}
      title={off && !onAct ? WHY : tool.name}
      tabIndex={tool.name === stop ? 0 : -1}
      data-tool={tool.name}
      {...(tool.pop ? { "aria-haspopup": tool.pop } : {})}
      {...(off ? { "aria-disabled": true } : {})}
      {...(pressed === undefined ? {} : { "aria-pressed": pressed })}
      {...extra}
      onMouseDown={(e) => e.preventDefault()}
      onFocus={() => onFocusTool(tool.name)}
      onClick={onClick}
    >
      {tool.label}
      <Chev tool={tool} />
    </button>
  );
}

function MarkTool(p: ToolProps & { editor: Editor | null; type: MarkType }) {
  const m = useMarkButton(p.editor, p.type);
  return <ToolButton {...p} off={!m.canToggle} pressed={m.isActive} onAct={m.handleMark} />;
}
function HistoryTool(p: ToolProps & { editor: Editor | null; action: UndoRedoAction }) {
  const h = useUndoRedo(p.editor, p.action);
  return <ToolButton {...p} off={!h.canExecute} onAct={h.handleAction} />;
}
function ScriptTool(p: ToolProps & { editor: Editor | null; type: MarkType; other: MarkType }) {
  const { editor, type, other } = p;
  const m = useMarkButton(editor, type);
  const act = (): void => {
    if (!editor || !m.canToggle) return;
    focusNow(editor);
    editor.chain().focus().unsetMark(other).toggleMark(type).run();
  };
  return <ToolButton {...p} off={!m.canToggle} pressed={m.isActive} onAct={act} />;
}

/** 『寄せ』のメニュー：左寄せ・中央・右寄せ・両端（ひとつだけ選ぶ形）。マウスで選んだら焦点を本文へ（続けて打てる）、キーボードなら『寄せ』に残す */
function AlignTool({ tool, stop, onFocusTool, editor }: ToolProps & { editor: Editor | null }) {
  useEditorTick(editor);
  const items = ALIGN_ITEMS.map(({ name, align }): BarMenuItem => ({
    name,
    role: "menuitemradio",
    checked: isTextAlignActive(editor, align),
    disabled: !canSetTextAlign(editor, align),
    onSelect: (byKey) => {
      if (!byKey) {
        setTextAlign(editor, align);
        // 箱を閉じる手（Base UI）が終わった後にも本文に焦点を置く（ToolButton と同じく次の描画の前）
        requestAnimationFrame(() => editor && focusNow(editor));
        return;
      }
      if (editor && canSetTextAlign(editor, align)) editor.chain().setTextAlign(align).run();
    },
  }));
  return (
    <BarMenu
      label={tool.name}
      className="k-bubble-btn"
      items={items}
      disabled={ALIGN_ITEMS.every(({ align }) => !canSetTextAlign(editor, align))}
      tabIndex={tool.name === stop ? 0 : -1}
      onFocusTool={() => onFocusTool(tool.name)}
    >
      {tool.label}
      <Chev tool={tool} />
    </BarMenu>
  );
}

/** 文字の色・背景の色：押すと小さな画面を開く・閉じる。色を付けられない場所（コードの囲みの中など）では押せない形 */
function ColorTool(p: ToolProps & { editor: Editor | null; kind: ColorKind; open: boolean; onToggle: () => void }) {
  const text = useTextColor(p.editor);
  const background = useColorHighlight(p.editor);
  const canSet = (p.kind === "text" ? text : background).canSet;
  return <ToolButton {...p} off={!canSet} extra={{ "aria-expanded": p.open }} onAct={p.onToggle} />;
}
function TableTool({ tool, stop, onFocusTool, editor }: ToolProps & { editor: Editor | null }) {
  return (
    <TableMenu
      label={tool.name}
      className="k-bubble-btn"
      editor={editor}
      tabIndex={tool.name === stop ? 0 : -1}
      onFocusTool={() => onFocusTool(tool.name)}
    >
      {tool.label}
      <Chev tool={tool} />
    </TableMenu>
  );
}

export interface DocBarLiveProps {
  editor: Editor | null;
  /** 浮く帯の div（BubbleMenu の浮く div）。小さな画面を閉じたときに焦点を戻す道具を探す */
  root: RefObject<HTMLDivElement | null>;
  /** リンクの小さな入力を開く・閉じる */
  onLink: () => void;
  linkOpen: boolean;
  linkActive: boolean;
}

export function DocBarLive({ editor, root, onLink, linkOpen, linkActive }: DocBarLiveProps) {
  useEditorTick(editor);
  const [stopName, setStop] = useState(FIRST_STOP);
  const [color, setColor] = useState<ColorKind | null>(null);
  const onFocusTool = useCallback((name: string) => setStop(name), []);
  const groups = editor && inTable(editor.state) ? [...BUBBLE_GROUPS, TABLE_GROUP] : BUBBLE_GROUPS;
  // 最後にいた道具が今の帯に無い（表の外に出た『表』）なら最初の道具
  const stop = groups.some((g) => g.some((t) => t.name === stopName)) ? stopName : FIRST_STOP;
  // リンクの小さな入力と色の小さな画面は同時に開かない
  useEffect(() => {
    if (linkOpen) setColor(null);
  }, [linkOpen]);
  const toggleColor = (kind: ColorKind): void => {
    if (linkOpen) onLink();
    setColor((now) => (now === kind ? null : kind));
  };
  const closeColor = useCallback(
    (toTool: boolean) => {
      if (toTool && color)
        root.current?.querySelector<HTMLButtonElement>(`button[data-tool="${COLOR_TOOL[color]}"]`)?.focus();
      setColor(null);
    },
    [color, root],
  );
  const render = (t: BarTool): ReactNode => {
    const common = { tool: t, stop, onFocusTool };
    const mark = MARKS[t.name];
    if (mark) return <MarkTool key={t.name} {...common} editor={editor} type={mark} />;
    const action = HISTORY[t.name];
    if (action) return <HistoryTool key={t.name} {...common} editor={editor} action={action} />;
    const script = SCRIPTS[t.name];
    if (script) return <ScriptTool key={t.name} {...common} editor={editor} type={script[0]} other={script[1]} />;
    if (t.name === ALIGN) return <AlignTool key={t.name} {...common} editor={editor} />;
    if (t.name === TABLE) return <TableTool key={t.name} {...common} editor={editor} />;
    const kind = COLORS[t.name];
    if (kind)
      return (
        <ColorTool
          key={t.name}
          {...common}
          editor={editor}
          kind={kind}
          open={color === kind}
          onToggle={() => toggleColor(kind)}
        />
      );
    if (t.name === LINK)
      return (
        <ToolButton
          key={t.name}
          {...common}
          off={!editor}
          pressed={linkActive}
          extra={{ "aria-haspopup": "dialog", "aria-expanded": linkOpen }}
          onAct={onLink}
        />
      );
    return <ToolButton key={t.name} {...common} off />;
  };
  return (
    <>
      {groups.map((group, gi) => (
        <Fragment key={group[0]?.name ?? gi}>
          {gi > 0 ? <span className="k-bubble-sep" aria-hidden="true" /> : null}
          {group.map(render)}
        </Fragment>
      ))}
      {editor && color ? <ColorPopover key={color} kind={color} editor={editor} onClose={closeColor} /> : null}
    </>
  );
}
