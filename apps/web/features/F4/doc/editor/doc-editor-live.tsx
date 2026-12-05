"use client";
// 本文を見たまま編集する部品の本体（K-567・Tiptap）。doc-editor.tsx が編集のときだけ遅く読む（next/dynamic）。
//   doc（K-561 を K-584 が広げた文書の木）を受けて編集させ、変えるたびに validateDoc を通った doc だけを onChange に渡す（通らなければ渡さず前のまま）。
//   日本語の変換中（composition）は渡さず、確定したときに渡す。貼った HTML は sanitize-html で掃除してから読む。
//   薄い字（ghost）の段落・見出しに打ち始めると、その節の薄い字を消して打った字だけを普通の字で残す（ghost の attr も外す）。
//   外から渡された doc が変わったときだけ中身を入れ替える（自分の onChange で戻ってきた同じ物では入れ替えない）。口は呼ばない。
//   K-568：text/plain だけの Markdown を貼ると変換する（paste-markdown.ts）。貼れなかったときは本文の箱の下に role="status" で知らせ、
//   次に何かを打つか 5 秒で消す。本文の箱の下の右に案内『Markdown を貼ると変換します』を出す。貼った HTML の中の Markdown の記号は字のまま残す
//   K-1451：固定の帯は出さない（D-128.201）。字の道具は字を選んだときに浮く帯（BubbleMenu・名前『選んだ字の道具』・中身は doc-bar-live.tsx）。
//   出す：編集できる間で、字を選んでいる（TextSelection・AllSelection）か表の中か Alt+F10 で呼んだとき。焦点は本文・帯・帯から開いたメニュー（k-popup-layer）。
//   消す：本文の外への移り（3.32.2 の既定の blurHandler）・本文での Esc・選びが 1 点・打って置き換え・変換を始める（Esc と変換は閉じる印を立てる）。
//   キーボード：本文で Alt+F10 → 帯の停止点。帯で ← → Home End → 道具を移る。帯で Esc → 本文へ（字を選んでいなければ帯は消える）。
//   リンクの小さな入力と色の小さな画面は帯の中（帯の下）に出し、閉じたら焦点を帯の道具に戻す
//   K-1452：行の頭の「/」の小窓（slash.ts・slash-menu.tsx）を本文の箱に置く。見た目は下絵の部品の CSS（notion.css）を読む
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { EditorContent, useEditor, type Editor } from "@tiptap/react";
import { BubbleMenu } from "@tiptap/react/menus";
import type { EditorView } from "@tiptap/pm/view";
import type { Node as PmNode } from "@tiptap/pm/model";
import { AllSelection, PluginKey, TextSelection, type EditorState, type Selection } from "@tiptap/pm/state";
import { validateDoc, type Doc } from "@kaname/contracts";
import { buildExtensions } from "./extensions";
import { fromEditorJson, toEditorContent } from "./convert";
import { sanitizePastedHtml } from "./sanitize-html";
import { DocBarLive, focusBubbleStop, inTable, moveInBubble } from "./doc-bar-live";
import { PasteMarkdown } from "./paste-markdown";
import { LinkDialog } from "./link-dialog";
import { BlockHandle } from "./block-handle";
import { useLinkPopover } from "./bar/use-link-popover";
import { SlashMenu } from "./slash-menu";
import "../doc.css";
import "../extra.css";
import "../notion/notion.css";
import "./editor.css";

const MD_NOTE = "Markdown を貼ると変換します";
const PASTE_FAILED = "貼る文が大きすぎるか入れ子が深すぎるため、貼れませんでした";
/** 貼れなかった知らせを出しておく長さ */
const NOTICE_MS = 5000;
const BUBBLE_NAME = "選んだ字の道具";
const LINK_TOOL = 'button[data-tool="リンク"]';
/** 帯から開いたメニューの置き場（bar-menu.tsx・table-menu.tsx） */
const POPUP_LAYER = ".k-popup-layer";

/** 印：立てた時の選びと文書。選びか文書が変わったら古い印（その選びの間だけ効く） */
interface BubbleMark {
  readonly sel: Selection;
  readonly doc: PmNode;
}

type BubbleShouldShow = (p: { editor: Editor; element: HTMLElement; view: EditorView; state: EditorState }) => boolean;

/** 字を選んでいるか（TextSelection か ⌘A の AllSelection で、選んだ中に字が在る） */
function hasText(state: EditorState): boolean {
  const sel = state.selection;
  if (sel.empty || !(sel instanceof TextSelection || sel instanceof AllSelection)) return false;
  return state.doc.textBetween(sel.from, sel.to).length > 0;
}

/** 焦点が本文・帯の中・帯から開いたメニューの中に在るか */
function focusNear(view: EditorView, element: HTMLElement): boolean {
  const active = document.activeElement;
  return view.hasFocus() || element.contains(active) || !!active?.closest(POPUP_LAYER);
}

/** 焦点が帯の中か帯から開いたメニューの中に在るか（本文は含めない） */
function focusInBubble(element: HTMLElement | null, to: EventTarget | null = document.activeElement): boolean {
  if (!(to instanceof Element)) return false;
  return !!element?.contains(to) || !!to.closest(POPUP_LAYER);
}

function markOf(state: EditorState): BubbleMark {
  return { sel: state.selection, doc: state.doc };
}

/** 印が今の選びと文書のときに立てた物か */
function markHolds(mark: BubbleMark | null, state: EditorState): boolean {
  return !!mark && mark.doc === state.doc && mark.sel.eq(state.selection);
}

export interface DocEditorLiveProps {
  doc: Doc;
  onChange: (doc: Doc) => void;
  ariaLabel?: string;
}

/** 薄い字の節に打ち始めたら、その節の字を打った字だけにして ghost を外す。扱ったら true */
function typeIntoGhost(view: EditorView, from: number, to: number, text: string): boolean {
  const $from = view.state.doc.resolve(from);
  const node = $from.parent;
  if (!node.isTextblock || node.attrs["ghost"] !== true) return false;
  if (to > $from.end()) return false;
  const start = $from.start();
  const tr = view.state.tr
    .replaceWith(start, $from.end(), view.state.schema.text(text))
    .setNodeMarkup($from.before(), undefined, { ...node.attrs, ghost: null });
  tr.setSelection(TextSelection.create(tr.doc, start + text.length));
  view.dispatch(tr.scrollIntoView());
  return true;
}

/** 空の文書（content が空）は、編集の部品には空の段落 1 つで渡す。段が 1 つも無いと選びが段の外（深さ 0）になり、
 *  本文に入っても帯の道具（表を入れる・太字 など）が押せない。出すときは fromEditorJson が空の段落 1 つを content の空に戻す */
function editorContent(doc: Doc): ReturnType<typeof toEditorContent> {
  return doc.content.length === 0 ? { type: "doc", content: [{ type: "paragraph" }] } : toEditorContent(doc);
}

export default function DocEditorLive({ doc, onChange, ariaLabel = "本文" }: DocEditorLiveProps) {
  const sent = useRef<string>(JSON.stringify(doc));
  const changeRef = useRef(onChange);
  changeRef.current = onChange;
  const [linkOpen, setLinkOpen] = useState(false);
  const [linkBad, setLinkBad] = useState(false);
  // 貼れなかった回数（0 は知らせなし）。続けて貼れなかったら、消すまでの時間を数え直す
  const [pasteFailed, setPasteFailed] = useState(0);
  // 浮く帯：部品ごとの鍵・浮く div・閉じる印（Esc・変換を始めた時の選び）・Alt+F10 で呼んだ印（呼んだ時の選び）
  const [bubbleKey] = useState(() => new PluginKey("kBubble"));
  const menuRef = useRef<HTMLDivElement>(null);
  const closedAt = useRef<BubbleMark | null>(null);
  const calledAt = useRef<BubbleMark | null>(null);
  const tellBubble = useCallback(
    (view: EditorView, what: "show" | "hide" | "updatePosition") =>
      view.dispatch(view.state.tr.setMeta(bubbleKey, what)),
    [bubbleKey],
  );
  /** 帯を閉じる印を立てて消す（選んだ字はそのまま） */
  const closeBubble = useCallback(
    (view: EditorView) => {
      closedAt.current = markOf(view.state);
      calledAt.current = null;
      tellBubble(view, "hide");
    },
    [tellBubble],
  );
  /** Alt+F10：カーソルの所に帯を出して停止点へ */
  const callBubble = useCallback(
    (view: EditorView) => {
      closedAt.current = null;
      calledAt.current = markOf(view.state);
      tellBubble(view, "show");
      tellBubble(view, "updatePosition");
      focusBubbleStop(menuRef.current);
    },
    [tellBubble],
  );
  useEffect(() => {
    if (pasteFailed === 0) return;
    const timer = window.setTimeout(() => setPasteFailed(0), NOTICE_MS);
    return () => window.clearTimeout(timer);
  }, [pasteFailed]);

  const emit = useCallback((editor: Editor) => {
    if (editor.view.composing) return;
    const next = fromEditorJson(editor.getJSON());
    const key = JSON.stringify(next);
    if (key === sent.current || !validateDoc(next).ok) return;
    sent.current = key;
    changeRef.current(next);
  }, []);

  const editor = useEditor({
    extensions: [...buildExtensions(), PasteMarkdown.configure({ onNotice: () => setPasteFailed((n) => n + 1) })],
    content: editorContent(doc),
    immediatelyRender: false,
    // 部品の印の貼り付けの決まり（**a** を太字にする など）は、貼った HTML の中の字にも効いてしまう（html は Markdown と読まない・K-568）。
    //   Markdown は text/plain だけのときに paste-markdown.ts が変換するので、部品の決まりは使わない（打つときの決まりは残す）
    enablePasteRules: false,
    editorProps: {
      attributes: {
        role: "textbox",
        "aria-label": ariaLabel,
        "aria-multiline": "true",
        class: "k-f4d-pm",
      },
      transformPastedHTML: sanitizePastedHtml,
      handleTextInput: (view, from, to, text) => typeIntoGhost(view, from, to, text),
      handleKeyDown: (view, event) => {
        if (event.key === "F10" && event.altKey) {
          event.preventDefault();
          callBubble(view);
          return true;
        }
        // 本文での Esc は帯を閉じるだけ（ほかの Esc の使い手のために扱ったことにしない）
        if (event.key === "Escape") closeBubble(view);
        return false;
      },
      handleDOMEvents: {
        // 本文と帯の外から本文へ戻ったら、前に Alt+F10 で呼んだ印は古い（同じ所にカーソルを置いても帯は出さない）
        focus: (_view, event) => {
          if (!focusInBubble(menuRef.current, event.relatedTarget)) calledAt.current = null;
          return false;
        },
        compositionstart: (view) => {
          closeBubble(view);
          return false;
        },
        compositionend: (view) => {
          // 確定の取引が終わってから渡す
          window.setTimeout(() => {
            if (editor && !view.composing) emit(editor);
          }, 0);
          return false;
        },
      },
    },
    onUpdate: ({ editor: e }) => {
      setPasteFailed(0);
      emit(e);
    },
  });

  // 外から渡された doc が変わったときだけ入れ替える
  useEffect(() => {
    if (!editor) return;
    const key = JSON.stringify(doc);
    if (key === sent.current) return;
    sent.current = key;
    editor.commands.setContent(editorContent(doc), { emitUpdate: false });
  }, [doc, editor]);

  const link = useLinkPopover(editor);
  const { refresh, setLink, removeLink } = link;
  const toggleLink = useCallback(() => {
    setLinkBad(false);
    if (!linkOpen) refresh();
    setLinkOpen((o) => !o);
  }, [linkOpen, refresh]);
  /** 帯の『リンク』に焦点を戻す。命令の focus()（Tiptap・requestAnimationFrame）が編集欄へ移した後にも戻す */
  const toLinkTool = useCallback(() => {
    const focus = (): void => menuRef.current?.querySelector<HTMLButtonElement>(LINK_TOOL)?.focus();
    focus();
    requestAnimationFrame(focus);
  }, []);
  const closeLink = useCallback(() => {
    setLinkOpen(false);
    setLinkBad(false);
    toLinkTool();
  }, [toLinkTool]);
  const apply = useCallback(() => {
    if (!setLink()) {
      setLinkBad(true);
      return;
    }
    closeLink();
  }, [setLink, closeLink]);
  const remove = useCallback(() => {
    removeLink();
    closeLink();
  }, [removeLink, closeLink]);

  // 出す決め（閉じる印・呼んだ印は ref で見る。props の形が変わると部品が取引を出し直すので、一度だけ作る）
  //   印はその選びの間だけ効く：選びか文書が変わったら閉じる印を外す。呼んだ印は、焦点が帯の中（メニューを含む）に無ければ同じく外す
  const shouldShow = useCallback<BubbleShouldShow>(({ editor: e, element, view, state }) => {
    if (!markHolds(closedAt.current, state)) closedAt.current = null;
    if (!markHolds(calledAt.current, state) && !focusInBubble(element)) calledAt.current = null;
    if (!e.isEditable || view.composing || !focusNear(view, element)) return false;
    if (closedAt.current) return false;
    if (calledAt.current) return true;
    return hasText(state) || inTable(state);
  }, []);
  // 帯の上のキー：← → Home End で道具を移る・Esc で本文へ（小さな画面の中の Esc は小さな画面が閉じる）
  const onBubbleKey = useCallback(
    (e: globalThis.KeyboardEvent) => {
      if (moveInBubble(e) || e.key !== "Escape" || e.defaultPrevented || !editor) return;
      if (e.target instanceof Element && e.target.closest('[role="dialog"]')) return;
      e.preventDefault();
      calledAt.current = null;
      editor.view.focus();
      if (!hasText(editor.state)) closeBubble(editor.view);
    },
    [editor, closeBubble],
  );
  // 帯の名前・役割とキーの受け手は浮く div に直に付ける（部品に渡すのは class だけ）。@tiptap/react/menus は props を浮く div に写すが（useMenuElementProps）、
  //   - 本番の組み立ての縮め（minify）が写す関数のうち属性と style の 2 つを「副作用なし」として消す（`(/* @__PURE__ */ new Set(...)).forEach` の形）。
  //     role・aria-label が付かず、帯が名前『選んだ字の道具』の toolbar にならない（範囲の回 47477324012）
  //   - onKeyDown は Object.create(native の事件) で作った偽の事件で呼ぶので、key・defaultPrevented を読むと Illegal invocation で落ち、
  //     ← → Home End・Esc が効かない（葉の CI 47486547608 の K1451-UI-007・017 の trace の pageerror）
  useLayoutEffect(() => {
    const el = menuRef.current;
    if (!editor || !el) return;
    el.setAttribute("role", "toolbar");
    el.setAttribute("aria-label", BUBBLE_NAME);
    el.addEventListener("keydown", onBubbleKey);
    return () => el.removeEventListener("keydown", onBubbleKey);
  }, [editor, onBubbleKey]);

  return (
    <div className="k-f4d-ed2">
      <div className="k-f4d-editor" data-writing="true">
        <EditorContent editor={editor} className="k-f4d-doc k-f4d-big" />
        {/* 行の左の「＋」「⋮⋮」（K-1453）。置き場は本文の部品の箱（.k-f4d-ed2） */}
        <BlockHandle editor={editor} />
        {editor ? (
          <BubbleMenu editor={editor} pluginKey={bubbleKey} shouldShow={shouldShow} ref={menuRef} className="k-bubble">
            <DocBarLive
              editor={editor}
              root={menuRef}
              onLink={toggleLink}
              linkOpen={linkOpen}
              linkActive={link.isActive}
            />
            {linkOpen ? (
              <LinkDialog
                url={link.url}
                error={linkBad}
                onUrl={(u) => {
                  link.setUrl(u);
                  setLinkBad(false);
                }}
                onApply={apply}
                onRemove={remove}
                onClose={closeLink}
              />
            ) : null}
          </BubbleMenu>
        ) : null}
        <SlashMenu editor={editor} />
        <p className="k-f4d-md-note">{MD_NOTE}</p>
        {pasteFailed > 0 ? (
          <p role="status" className="k-f4d-editnote">
            {PASTE_FAILED}
          </p>
        ) : null}
      </div>
    </div>
  );
}
