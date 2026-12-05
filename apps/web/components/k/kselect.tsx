"use client";
// 選ぶ欄（v1.0.4・K-1435・D-128.191・要望 R3）。全部のプルダウンをこれ 1 つにする（状態・担当者・優先度・種別・節目・グループ・並べ方 …）。
//   見た目：選ぶ物は Face（色の札・人の丸・印）で出し、選んだ形の欄の中にも同じ顔を出す。開いた一覧は白い面・行の高さ 36・選んだ行に ✓。
//   動き：キーボード（↑↓・Enter・Esc・字で飛ぶ）と読み上げは Base UI に任せる。人のように数が多い物は searchable（一覧の上に探す欄）。
//     searchable は Base UI Combobox（探す欄を一覧の中に置く形）、それ以外は Base UI Select。どちらも同じ行の形・同じ見た目
//   複数（multiple）：選んだ物は欄の中に 2 つまで顔を出し、残りは「＋N」。一覧は選んでも閉じない
import { Combobox as C } from "@base-ui/react/combobox";
import { Field } from "@base-ui/react/field";
import { Select as S } from "@base-ui/react/select";
import { Check, ChevronDown, Search } from "lucide-react";
import { useState, type ReactNode } from "react";
import { matchesSearch } from "@/lib/fold-for-search";
import { Avatar, Face, type Look } from "./chip";
import "./kselect.css";

/** 重なる箱と画面の端の間（正本 spacing md・16px） */
const EDGE = 16;

export interface KOption {
  value: string;
  /** 探す欄で比べる字・読み上げの名前 */
  label: string;
  look: Look;
  disabled?: boolean;
}

interface Base {
  label: ReactNode;
  name: string;
  options: readonly KOption[];
  placeholder?: string;
  /** 一覧の上に探す欄を出す（人・数が多い物） */
  searchable?: boolean;
  searchPlaceholder?: string;
  /** field＝作る面・詳細の欄（項目名が上）／bar＝検索条件の帯（項目名が左・低い）／row＝表の行の中（枠を出さず、乗せると枠） */
  size?: "field" | "bar" | "row";
  required?: boolean;
  error?: string | null;
  disabled?: boolean;
  /** 開いた形で描く（下絵） */
  defaultOpen?: boolean;
  /** 項目名を目に見せない（表の行の中など。読み上げの名前には残す） */
  labelHidden?: boolean;
  /** 選べる物が 1 つも無いときに一覧に出す字（無ければ何も出さない・節目が 0 件の会社 など・K-1442） */
  empty?: ReactNode;
  /** 一覧の下の足（「自分だけ」など） */
  foot?: ReactNode;
  /** 欄の下の説明（前の Select の description・K-1441） */
  description?: ReactNode;
}
export type KSelectProps = Base &
  (
    | { multiple?: false; value: string | null; onChange?: (v: string | null) => void }
    | { multiple: true; value: readonly string[]; onChange?: (v: string[]) => void }
  );

const MAX_FACES = 2;

function Shown({ chosen, placeholder }: { chosen: readonly KOption[]; placeholder: string }) {
  if (chosen.length === 0) return <span className="k-kselect-placeholder">{placeholder}</span>;
  // 人を 2 人以上選んだら、丸を重ねて「N 人」（名前が切れて読めない形にしない）
  const people = chosen.flatMap((o) => (o.look.kind === "person" ? [o.look] : []));
  if (chosen.length > 1 && people.length === chosen.length) {
    return (
      <span className="k-kselect-faces">
        <span className="k-kselect-stack">
          {people.slice(0, 2).map((l) => (
            <Avatar key={l.id} id={l.id} name={l.name} size="sm" />
          ))}
        </span>
        <span>{people.length} 人</span>
      </span>
    );
  }
  const rest = chosen.length - MAX_FACES;
  return (
    <span className="k-kselect-faces">
      {chosen.slice(0, MAX_FACES).map((o) => (
        <Face key={o.value} look={o.look} />
      ))}
      {rest > 0 ? <span className="k-kselect-more">＋{rest}</span> : null}
    </span>
  );
}

function Row({ o }: { o: KOption }) {
  return (
    <>
      <span className="k-kselect-face">
        <Face look={o.look} inPick />
      </span>
      <Check className="k-kselect-check" size={16} aria-hidden="true" />
    </>
  );
}

function Trigger({ chosen, placeholder }: { chosen: readonly KOption[]; placeholder: string }) {
  return (
    <>
      <Shown chosen={chosen} placeholder={placeholder} />
      <ChevronDown className="k-kselect-caret" size={16} aria-hidden="true" />
    </>
  );
}

export function KSelect(p: KSelectProps) {
  const size = p.size ?? "field";
  const placeholder = p.placeholder ?? "選ぶ";
  const values = p.multiple ? p.value : p.value === null ? [] : [p.value];
  const chosen = p.options.filter((o) => values.includes(o.value));
  // 探す欄つきの一覧（Combobox）は開いた瞬間に選んだ行へ自動で焦点を置く（理由 none）。その焦点は地を塗らず、
  //   キーボード（↑↓）かポインタで動かした焦点だけ地を塗る（下絵 create-assignee-open：選んだ行は ✓ だけ・K-1442）
  const [quiet, setQuiet] = useState(true);
  const emit = (v: unknown) => {
    if (p.multiple) p.onChange?.(((v as KOption[] | string[]) ?? []).map((x) => (typeof x === "string" ? x : x.value)));
    else p.onChange?.(v == null ? null : typeof v === "string" ? v : (v as KOption).value);
  };
  const body = p.searchable ? (
    <C.Root
      items={p.options}
      multiple={p.multiple ?? false}
      value={(p.multiple ? chosen : (chosen[0] ?? null)) as never}
      onValueChange={(v) => emit(v)}
      itemToStringLabel={(o: KOption) => o.label}
      isItemEqualToValue={(a: KOption, b: KOption) => a.value === b.value}
      filter={(o: KOption, q: string) => matchesSearch([o.label], q)}
      onItemHighlighted={(_v, d) => setQuiet(d.reason === "none")}
      defaultOpen={p.defaultOpen ?? false}
      disabled={p.disabled ?? false}
    >
      <C.Trigger className="k-kselect-trigger" data-size={size}>
        <Trigger chosen={chosen} placeholder={placeholder} />
      </C.Trigger>
      <C.Portal>
        <C.Positioner className="k-popup-layer" sideOffset={4} collisionPadding={EDGE} align="start">
          <C.Popup className="k-kselect-popup k-select-field" data-quiet={quiet ? "" : undefined}>
            <div className="k-kselect-search">
              <Search size={14} aria-hidden="true" />
              <C.Input className="k-kselect-search-input" placeholder={p.searchPlaceholder ?? "名前で探す"} />
            </div>
            <C.Empty className="k-kselect-empty">合う物がありません</C.Empty>
            <C.List className="k-kselect-list">
              {(o: KOption) => (
                <C.Item key={o.value} value={o} disabled={o.disabled ?? false} className="k-kselect-item">
                  <Row o={o} />
                </C.Item>
              )}
            </C.List>
            {p.foot ? <div className="k-kselect-foot">{p.foot}</div> : null}
          </C.Popup>
        </C.Positioner>
      </C.Portal>
    </C.Root>
  ) : (
    <S.Root
      multiple={p.multiple ?? false}
      value={(p.multiple ? [...p.value] : p.value) as never}
      onValueChange={(v) => emit(v)}
      defaultOpen={p.defaultOpen ?? false}
      disabled={p.disabled ?? false}
      required={p.required ?? false}
      name={p.name}
    >
      <S.Trigger className="k-kselect-trigger" data-size={size}>
        <Trigger chosen={chosen} placeholder={placeholder} />
      </S.Trigger>
      <S.Portal>
        <S.Positioner
          className="k-popup-layer"
          sideOffset={4}
          collisionPadding={EDGE}
          align="start"
          alignItemWithTrigger={false}
        >
          <S.Popup className="k-kselect-popup k-select-field">
            {p.options.length === 0 && p.empty ? <div className="k-kselect-empty">{p.empty}</div> : null}
            <S.List className="k-kselect-list">
              {p.options.map((o) => (
                <S.Item
                  key={o.value}
                  value={o.value}
                  label={o.label}
                  disabled={o.disabled ?? false}
                  className="k-kselect-item"
                >
                  <Row o={o} />
                </S.Item>
              ))}
            </S.List>
            {p.foot ? <div className="k-kselect-foot">{p.foot}</div> : null}
          </S.Popup>
        </S.Positioner>
      </S.Portal>
    </S.Root>
  );
  return (
    <Field.Root className="k-field k-kselect" data-size={size} name={p.name} invalid={Boolean(p.error)}>
      <Field.Label className={p.labelHidden ? "k-label k-kselect-sr" : "k-label"} nativeLabel={false} render={<div />}>
        {p.label}
        {p.required ? (
          <span className="k-req" aria-hidden="true">
            *
          </span>
        ) : null}
      </Field.Label>
      {body}
      {p.description ? <Field.Description className="k-desc">{p.description}</Field.Description> : null}
      {p.error ? (
        <Field.Error className="k-err" match>
          {p.error}
        </Field.Error>
      ) : null}
    </Field.Root>
  );
}
