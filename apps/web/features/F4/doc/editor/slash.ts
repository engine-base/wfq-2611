// 行の頭の「/」で開く部品の小窓の拡張（K-1452・D-128.201。@tiptap/suggestion）。
//   行の頭（段の字の始まり）の「/」だけで開く（行の途中の「/」は字のまま）。コードの囲みの中は開かない（「/」はコードの字）。
//   打った字で項目を絞る（名前か説明に含む物）。日本語の変換中は絞り直さず、確定した字で絞る（確定の Enter では選ばない）。
//   ↑↓ は押せない項目を飛ばして選ぶ・Enter で選んだ項目を入れる（0 件なら閉じて打った字を残す）・Esc は部品が閉じる（字は残す）。
//   置けない場所（K-584 の置ける親）では項目を押せない形にする（前の帯の can() を使う）。
//   小窓の描き（slash-menu.tsx）は、ここの小さな置き場（editor ごと）を読むだけ。項目の並びと名前は bar-tools.tsx の SLASH_ITEMS
import { Extension, type Editor, type Range } from "@tiptap/core";
import { Suggestion, exitSuggestion, type SuggestionKeyDownProps, type SuggestionProps } from "@tiptap/suggestion";
import type { Node as PMNode } from "@tiptap/pm/model";
import { Plugin, PluginKey, Selection } from "@tiptap/pm/state";
import type { EditorView } from "@tiptap/pm/view";
import { SLASH_ITEMS, type SlashItem, type SlashKind } from "../bar-tools";
import { canSetHeading, setHeading, type HeadingLevel } from "./bar/use-heading";
import { activeListType, canToggleList, toggleList, type ListType } from "./bar/use-list";
import { atDocTop, focusNow, insideAny } from "./bar/use-block-button";

export const SLASH_KEY = new PluginKey("kSlash");
/** 打っている「/」と字を包む印の class（小窓を置く基にする） */
export const SLASH_QUERY_CLASS = "k-slash-q";

export interface SlashEntry {
  item: SlashItem;
  /** いまの場所では押せない */
  off: boolean;
}
export interface SlashSnapshot {
  entries: readonly SlashEntry[];
  /** 選ばれた形の項目の位置（押せる項目が無ければ -1） */
  selected: number;
}
export interface SlashStore {
  get: () => SlashSnapshot | null;
  subscribe: (listener: () => void) => () => void;
}
interface SlashStoreInner extends SlashStore {
  set: (next: SlashSnapshot | null) => void;
}

const stores = new WeakMap<Editor, SlashStoreInner>();

function createStore(): SlashStoreInner {
  let snap: SlashSnapshot | null = null;
  const listeners = new Set<() => void>();
  return {
    get: () => snap,
    set: (next) => {
      snap = next;
      listeners.forEach((l) => l());
    },
    subscribe: (listener) => {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
  };
}

function storeOf(editor: Editor): SlashStoreInner {
  const found = stores.get(editor);
  if (found) return found;
  const made = createStore();
  stores.set(editor, made);
  return made;
}

/** 小窓の描きが読む置き場（editor ごとに 1 つ） */
export function slashStore(editor: Editor): SlashStore {
  return storeOf(editor);
}

const HEADING: Partial<Record<SlashKind, HeadingLevel>> = { heading2: 2, heading3: 3, heading4: 4 };
const LISTS: readonly SlashKind[] = ["bulletList", "orderedList", "taskList"];
const isListKind = (kind: SlashKind): kind is ListType => LISTS.includes(kind);
const LIST_ITEM: Record<ListType, "listItem" | "taskItem"> = {
  bulletList: "listItem",
  orderedList: "listItem",
  taskList: "taskItem",
};
const CELLS: readonly string[] = ["tableCell", "tableHeader"];

/** 段の部品（表・区切りの線・引用・コードの囲み）を置ける行か：doc の直下の段落・見出し */
function atTopTextLine(editor: Editor): boolean {
  return atDocTop(editor) && !editor.isActive("codeBlock");
}

/** 引用で囲めるか。段落の上で setNode("paragraph") は替える物が無く偽になるので、見出しのときだけ先に段落へ戻す形で確かめる */
function canQuote(editor: Editor): boolean {
  if (editor.isActive("heading")) return editor.can().chain().setNode("paragraph").wrapIn("blockquote").run();
  return editor.can().wrapIn("blockquote");
}

/** 引用で囲む（見出しは先に段落へ戻す） */
function toQuote(editor: Editor): boolean {
  if (editor.isActive("heading")) return editor.chain().focus().setNode("paragraph").wrapIn("blockquote").run();
  return editor.chain().focus().wrapIn("blockquote").run();
}

/** いまの場所で、その種類を押せるか（K-584 の置ける親・前の帯の can()） */
export function canPick(editor: Editor, kind: SlashKind): boolean {
  if (!editor.isEditable) return false;
  const level = HEADING[kind];
  if (level) return canSetHeading(editor, level);
  if (isListKind(kind)) return canToggleList(editor, kind);
  switch (kind) {
    case "paragraph":
      return true;
    case "blockquote":
      return atTopTextLine(editor) && canQuote(editor);
    case "codeBlock":
      return atTopTextLine(editor) && editor.can().setNode("codeBlock");
    case "table":
      return atTopTextLine(editor) && !!editor.schema.nodes["table"];
    case "horizontalRule":
      return atTopTextLine(editor) && !!editor.schema.nodes["horizontalRule"];
    default:
      return false;
  }
}

/** 打った字で絞る（名前か説明に含む物）。押せない形はいまの場所で決める */
function entriesFor(editor: Editor, query: string): SlashEntry[] {
  const q = query.trim();
  return SLASH_ITEMS.filter((it) => q === "" || it.name.includes(q) || it.hint.includes(q)).map((item) => ({
    item,
    off: !!item.off || !canPick(editor, item.kind),
  }));
}

const firstOn = (entries: readonly SlashEntry[]): number => entries.findIndex((e) => !e.off);

/** 押せる項目のうち、いまの次（step 1）・前（step -1）。押せる項目が無ければ -1 */
function stepOn(entries: readonly SlashEntry[], from: number, step: 1 | -1): number {
  const n = entries.length;
  for (let i = 1; i <= n; i += 1) {
    const at = (((from + step * i) % n) + n) % n;
    if (!entries[at]!.off) return at;
  }
  return -1;
}

/** 『本文』：見出しは段落に戻し、並び・引用の中からは外へ出す。段落・表のセルの中では何もしない */
function toBody(editor: Editor): boolean {
  if (editor.isActive("heading")) return editor.chain().focus().setNode("paragraph").run();
  if (insideAny(editor, CELLS)) return true;
  for (let guard = 0; guard < 8; guard += 1) {
    const type = activeListType(editor);
    if (!type || !editor.chain().focus().liftListItem(LIST_ITEM[type]).run()) break;
  }
  if (insideAny(editor, ["blockquote"])) return editor.chain().focus().lift("blockquote").run();
  return true;
}

/** 3 行 × 3 列の表（1 行目は見出しの行） */
function makeTable(editor: Editor): PMNode | null {
  const { table, tableRow, tableHeader, tableCell, paragraph } = editor.schema.nodes;
  if (!table || !tableRow || !tableHeader || !tableCell || !paragraph) return null;
  const row = (cell: typeof tableCell) =>
    tableRow.create(
      null,
      [0, 1, 2].map(() => cell.create(null, paragraph.create())),
    );
  return table.create(null, [row(tableHeader), row(tableCell), row(tableCell)]);
}

/** 表・区切りの線を入れる：空の行ならその行と替え、字のある行ならその行の下に入れる。下に打てる段落が無ければ 1 つ置く */
function insertBlockBelow(editor: Editor, kind: "table" | "horizontalRule"): boolean {
  const node = kind === "table" ? makeTable(editor) : (editor.schema.nodes["horizontalRule"]?.create() ?? null);
  const paragraph = editor.schema.nodes["paragraph"];
  if (!node || !paragraph) return false;
  focusNow(editor);
  return editor
    .chain()
    .focus()
    .command(({ tr, dispatch }) => {
      const { $from } = tr.selection;
      const before = $from.before(1);
      const after = $from.after(1);
      const empty = $from.parent.content.size === 0;
      const at = empty ? before : after;
      if (empty) tr.replaceWith(before, after, node);
      else tr.insert(after, node);
      const end = at + node.nodeSize;
      const next = tr.doc.nodeAt(end);
      if (!next || !next.isTextblock) tr.insert(end, paragraph.create());
      const target = kind === "table" ? at + 1 : end + 1;
      tr.setSelection(Selection.near(tr.doc.resolve(target)));
      if (dispatch) tr.scrollIntoView();
      return true;
    })
    .run();
}

/** その種類の部品をいまの行に入れる（「/」と打った字は先に消してある） */
function applyKind(editor: Editor, kind: SlashKind): boolean {
  const level = HEADING[kind];
  if (level) return setHeading(editor, level);
  if (isListKind(kind)) return activeListType(editor) === kind ? true : toggleList(editor, kind);
  switch (kind) {
    case "paragraph":
      return toBody(editor);
    case "blockquote":
      return toQuote(editor);
    case "codeBlock":
      return editor.isActive("codeBlock") ? true : editor.chain().focus().setNode("codeBlock").run();
    case "table":
    case "horizontalRule":
      return insertBlockBelow(editor, kind);
    default:
      return false;
  }
}

/** 小窓の項目を選ぶ。押せない項目・小窓が開いていないときは何もしない（偽） */
export function pickSlash(editor: Editor, kind: SlashKind): boolean {
  const state = SLASH_KEY.getState(editor.state) as { active: boolean; range: Range } | undefined;
  if (!state?.active) return false;
  const item = SLASH_ITEMS.find((it) => it.kind === kind);
  if (!item || item.off || !canPick(editor, kind)) return false;
  focusNow(editor);
  editor.chain().focus().deleteRange(state.range).run();
  applyKind(editor, kind);
  return true;
}

/** 小窓を閉じる（打った字は残す） */
export function closeSlash(editor: Editor): void {
  if ((SLASH_KEY.getState(editor.state) as { active: boolean } | undefined)?.active)
    exitSuggestion(editor.view, SLASH_KEY);
}

/** 部品の状態から置き場を作り直す。変換中は前の絞りのまま（変換中の字は数えない） */
function refresh(editor: Editor, query: string, keepSelected: boolean): void {
  const store = storeOf(editor);
  const prev = store.get();
  if (editor.view.composing && prev) return;
  const entries = entriesFor(editor, query);
  const kept = keepSelected && prev ? prev.entries[prev.selected]?.item.kind : undefined;
  const keptAt = kept ? entries.findIndex((e) => e.item.kind === kept && !e.off) : -1;
  store.set({ entries, selected: keptAt >= 0 ? keptAt : firstOn(entries) });
}

function onKeyDown(editor: Editor, { event }: SuggestionKeyDownProps): boolean {
  if (event.isComposing || event.keyCode === 229) return false;
  const store = storeOf(editor);
  const snap = store.get();
  if (!snap) return false;
  if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    const from = snap.selected < 0 ? (event.key === "ArrowDown" ? -1 : 0) : snap.selected;
    const next = snap.entries.length === 0 ? -1 : stepOn(snap.entries, from, event.key === "ArrowDown" ? 1 : -1);
    store.set({ ...snap, selected: next < 0 ? snap.selected : next });
    return true;
  }
  if (event.key === "Enter") {
    const entry = snap.entries[snap.selected];
    if (snap.entries.length === 0) closeSlash(editor);
    else if (entry && !entry.off) pickSlash(editor, entry.item.kind);
    return true;
  }
  return false;
}

/** 行の頭の「/」の小窓 */
export const Slash = Extension.create({
  name: "kSlash",
  // 小窓が開いている間の Enter・↑↓ を、改行・並びの Enter などより先に見る（部品の Mention と同じ考え）
  priority: 300,
  addProseMirrorPlugins() {
    const editor = this.editor;
    const lastQuery = { value: "" };
    return [
      Suggestion({
        editor,
        pluginKey: SLASH_KEY,
        char: "/",
        startOfLine: true,
        allowedPrefixes: null,
        decorationClass: SLASH_QUERY_CLASS,
        // 段の字の始まりだけ（印で字が分かれていても行の途中では開かない）・コードの囲みの中は開かない
        allow: ({ state, range }) => {
          const $at = state.doc.resolve(range.from);
          return $at.parent.type.name !== "codeBlock" && range.from === $at.start();
        },
        render: () => ({
          onStart: (props: SuggestionProps) => {
            lastQuery.value = props.query;
            storeOf(editor).set(null);
            refresh(editor, props.query, false);
          },
          onUpdate: (props: SuggestionProps) => {
            const same = props.query === lastQuery.value;
            lastQuery.value = props.query;
            refresh(editor, props.query, same);
          },
          onKeyDown: (props: SuggestionKeyDownProps) => onKeyDown(editor, props),
          onExit: () => storeOf(editor).set(null),
        }),
      }),
      // 確定の後に、確定した字で絞り直す（変換中の取引では絞らないため）
      new Plugin({
        props: {
          handleDOMEvents: {
            compositionend: (view: EditorView) => {
              window.setTimeout(() => {
                const state = SLASH_KEY.getState(view.state) as { active: boolean; query: string | null } | undefined;
                if (!state?.active || view.composing) return;
                lastQuery.value = state.query ?? "";
                refresh(editor, state.query ?? "", false);
              }, 0);
              return false;
            },
          },
        },
      }),
    ];
  },
});
