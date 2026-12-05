// 下絵（モック）の崩れを機械で数える検査（2026-11-22・段 12 で作った・どの段の下絵にも使う）。
//   node mock_audit.mjs --index <索引の URL> --design <DESIGN.md> --out <出す場所> [--widths 375,768,1440] [--only id1,id2]
//     [--gap-token sm] [--inner-token xs] [--edge-token md] [--short 16] [--ignore "<セレクタ>"]
//   --ignore：その段が描いていない共通の部品（例：共通のシェルの左のメニュー・上の帯・下のタブ）。① と ⑧ はそれも含めて見る
//   Playwright は立てた側（apps/web）から読むので、apps/web の中で流す。
//   索引の頁にある「索引の道/<id>」のリンクを全部の状態とみなし、幅ごとに開いて 8 つを数える。どれも 0 で緑（終わりの値 0）。
//   ① over   横のはみ出し（scrollWidth − clientWidth）
//   ② cut    右端（画面か、はみ出しを隠す親）で切れた字・箱（横に送る箱の中は除く）
//   ③ vfold  字が 1 字ずつ縦に折れた（箱の幅が字 2 つ分未満で 2 行以上）
//   ④ touch  くっつき：枠か背景を持つ箱・字の塊どうしの上下の間が gap-token 未満（横の間・枠の内側は inner-token 未満）
//   ⑤ edge   画面の左右の端との余白が edge-token 未満（端から端までの帯は除く。帯の中の字は見る）
//   ⑥ bfold  ボタン・札・リンクの短い字（short 字以下）が 2 行に折れた（後ろの印が次の行に落ちたのも含む）
//   ⑦ align  丸／四角の選択の中心と、字の 1 行目の中心のずれが 1px 超
//            （測る関数は apps/web/tests/_lib/choice-align.mjs が在ればそれ（--choice-align で道を渡してもよい）。無ければこの中の同じ測り方）
//   ⑧ fixed  固定の帯（上・下）と中身の重なり（いちばん上・いちばん下まで送ったとき）
//   閾値は正本（DESIGN.md の spacing:）のトークンから読む。決め打ちしない。
import { mkdirSync, writeFileSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";

const args = Object.fromEntries(
  process.argv.slice(2).reduce((acc, a, i, all) => (a.startsWith("--") ? [...acc, [a.slice(2), all[i + 1]]] : acc), []),
);
if (!args.index || !args.design || !args.out) {
  console.error("使い方: node mock_audit.mjs --index <索引の URL> --design <DESIGN.md> --out <出す場所>");
  process.exit(2);
}
const { chromium } = createRequire(`${process.cwd()}/package.json`)("@playwright/test");

// 正本の余白の段（spacing: の下の「  名前: Npx」）
function readSpacing(path) {
  const lines = readFileSync(path, "utf8").split("\n");
  const at = lines.findIndex((l) => /^spacing:\s*$/.test(l));
  if (at < 0) throw new Error(`${path} に spacing: が無い`);
  const out = {};
  for (const l of lines.slice(at + 1)) {
    const m = l.match(/^\s+([\w-]+):\s*(\d+(?:\.\d+)?)px/);
    if (!m) break;
    out[m[1]] = Number(m[2]);
  }
  return out;
}
const SP = readSpacing(args.design);
const pick = (name) => {
  if (!(name in SP)) throw new Error(`spacing に ${name} が無い（${Object.keys(SP).join(",")}）`);
  return SP[name];
};
const TH = {
  gap: pick(args["gap-token"] ?? "sm"),
  inner: pick(args["inner-token"] ?? "xs"),
  edge: pick(args["edge-token"] ?? "md"),
  short: Number(args.short ?? 16),
  ignore: args.ignore ?? "",
};
// ⑦ の測る関数（在れば共通の物を使う）
import { existsSync } from "node:fs";
import { pathToFileURL } from "node:url";
const caPath = args["choice-align"] ?? `${process.cwd()}/tests/_lib/choice-align.mjs`;
const CA = existsSync(caPath) ? await import(pathToFileURL(caPath).href) : null;
console.error(CA ? `⑦ は ${caPath} で測る` : "⑦ はこの中の測り方で測る（choice-align.mjs が無い）");
const widths = (args.widths ?? "375,768,1440").split(",").map(Number);
mkdirSync(args.out, { recursive: true });

const b = await chromium.launch();
const idx = await b.newPage();
await idx.goto(args.index, { waitUntil: "load", timeout: 180000 });
const base = new URL(args.index).pathname.replace(/\/$/, "");
let ids = await idx.$$eval(
  "a[href]",
  (as, base) =>
    as
      .map((a) => new URL(a.href).pathname)
      .filter((p) => p.startsWith(`${base}/`))
      .map((p) => p.slice(base.length + 1)),
  base,
);
ids = [...new Set(ids)];
if (args.only) ids = ids.filter((id) => args.only.split(",").includes(id));
await idx.close();

// 頁の中で数える（ブラウザの中で動く）
function audit(TH) {
  const vw = document.documentElement.clientWidth;
  const vh = innerHeight;
  const res = { over: [], cut: [], vfold: [], touch: [], edge: [], bfold: [], align: [], fixed: [] };
  const name = (el) => {
    if (!el || el.nodeType !== 1) return "?";
    const cls = [...el.classList].slice(0, 2).join(".");
    const t = (el.innerText || el.getAttribute("aria-label") || "").trim().replace(/\s+/g, " ").slice(0, 24);
    return `${el.tagName.toLowerCase()}${cls ? `.${cls}` : ""}${t ? `「${t}」` : ""}`;
  };
  const cs = (el) => getComputedStyle(el);
  const ignored = (el) => !!(TH.ignore && el.closest(TH.ignore));
  const shown = (el) => {
    // 閉じた <details> の中身（summary の外）は見えていない
    const det = el.closest("details:not([open])");
    if (det && !el.closest("summary")) return false;
    for (let e = el; e && e.nodeType === 1; e = e.parentElement) {
      const s = cs(e);
      if (s.display === "none" || s.visibility === "hidden" || Number(s.opacity) === 0) return false;
      if (s.clip !== "auto" && s.position === "absolute") return false;
    }
    const r = el.getBoundingClientRect();
    return r.width > 1 && r.height > 1 && r.bottom > 0 && r.right > 0;
  };
  const fixedOf = (el) => {
    for (let e = el; e && e.nodeType === 1; e = e.parentElement) {
      const p = cs(e).position;
      if (p === "fixed" || p === "sticky") return e;
    }
    return null;
  };
  const scrollerOf = (el) => {
    for (let e = el.parentElement; e && e !== document.body; e = e.parentElement) {
      const o = cs(e).overflowX;
      if ((o === "auto" || o === "scroll") && e.scrollWidth > e.clientWidth + 1) return e;
    }
    return null;
  };
  // 縦に送る箱（小窓の中身など）。その中で箱の外に切れている物は、送れば見える物なので外の物と比べない
  const vScrollerOf = (el) => {
    for (let e = el.parentElement; e && e !== document.body && e !== document.documentElement; e = e.parentElement) {
      const o = cs(e).overflowY;
      if ((o === "auto" || o === "scroll" || o === "hidden") && e.scrollHeight > e.clientHeight + 1) return e;
    }
    return null;
  };
  const clippedIn = (it) => {
    const sc = vScrollerOf(it.el);
    if (!sc) return null;
    const r = sc.getBoundingClientRect();
    return it.r.top < r.top - 0.5 || it.r.bottom > r.bottom + 0.5 ? sc : null;
  };
  const transparent = (c) => c === "transparent" || /rgba\([^)]*,\s*0\)$/.test(c);
  // 後ろに見える色（背景を持つ一番近い祖先）
  const backOf = (el) => {
    for (let e = el.parentElement; e; e = e.parentElement) {
      const c = cs(e).backgroundColor;
      if (!transparent(c)) return c;
    }
    return "rgb(255, 255, 255)";
  };
  const borders = (s) =>
    ["Top", "Right", "Bottom", "Left"].map(
      (k) => parseFloat(s[`border${k}Width`]) > 0 && s[`border${k}Style`] !== "none" && !transparent(s[`border${k}Color`]),
    );
  // 枠か背景を持つ箱：周りの 3 辺以上に線・後ろと違う背景・影
  const framed = (el) => {
    const s = cs(el);
    if (s.boxShadow !== "none") return true;
    if (borders(s).filter(Boolean).length >= 3) return true;
    const bg = s.backgroundColor;
    return !transparent(bg) && bg !== backOf(el);
  };
  const lineDivider = (el) => borders(cs(el)).some(Boolean);
  const radius = (s) => parseFloat(s.borderTopLeftRadius) + parseFloat(s.borderBottomRightRadius);
  // 帯：入っている箱（親）の左右いっぱいで、角を丸めていない背景の箱
  const band = (el) => {
    const r = el.getBoundingClientRect();
    const p = el.parentElement?.getBoundingClientRect();
    if (!p) return true;
    const flush = Math.abs(r.left - p.left) <= 1 || Math.abs(r.right - p.right) <= 1;
    return flush && radius(cs(el)) < 2;
  };
  const inTable = (el) => !!el.closest("tr, thead, tbody, tfoot");
  const all = [...document.body.querySelectorAll("*")].filter(
    (el) => !["SCRIPT", "STYLE", "NEXTJS-PORTAL", "svg", "path"].includes(el.tagName) && !(el instanceof SVGElement),
  );
  const vis = all.filter((el) => shown(el) && !ignored(el));

  // 字の行（text node ごと・行ごとの箱）
  const lines = [];
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = tw.nextNode(); n; n = tw.nextNode()) {
    const txt = n.textContent;
    if (!txt.trim() || !n.parentElement || !shown(n.parentElement) || ignored(n.parentElement)) continue;
    if (n.parentElement.closest("script,style,nextjs-portal,[aria-hidden='true']")) continue;
    const chars = [];
    const rg = document.createRange();
    for (let i = 0; i < txt.length; i++) {
      if (!txt[i].trim()) continue;
      rg.setStart(n, i);
      rg.setEnd(n, i + 1);
      const rr = rg.getBoundingClientRect();
      if (rr.width > 0 && rr.height > 0) chars.push(rr);
    }
    if (!chars.length) continue;
    const rows = [];
    for (const c of chars) {
      const row = rows.find((r) => Math.abs(r.mid - (c.top + c.height / 2)) < c.height / 2);
      if (row) {
        row.n++;
        row.left = Math.min(row.left, c.left);
        row.right = Math.max(row.right, c.right);
        row.top = Math.min(row.top, c.top);
        row.bottom = Math.max(row.bottom, c.bottom);
      } else rows.push({ mid: c.top + c.height / 2, n: 1, left: c.left, right: c.right, top: c.top, bottom: c.bottom });
    }
    lines.push({ node: n, el: n.parentElement, rows, chars: chars.length, fs: parseFloat(cs(n.parentElement).fontSize) });
  }

  // ① はみ出し
  const over = document.documentElement.scrollWidth - document.documentElement.clientWidth;
  if (over > 0) res.over.push({ px: over });

  // ② 右端で切れた
  const clipOf = (el) => {
    for (let e = el.parentElement; e && e !== document.body; e = e.parentElement) {
      const s = cs(e);
      if (s.overflowX === "hidden" || s.overflowX === "clip") return e;
    }
    return null;
  };
  for (const L of lines) {
    if (scrollerOf(L.el) || cs(L.el).textOverflow === "ellipsis") continue;
    const right = Math.max(...L.rows.map((r) => r.right));
    const clip = clipOf(L.el);
    const lim = clip ? Math.min(clip.getBoundingClientRect().right, vw) : vw;
    if (right > lim + 1) res.cut.push({ el: name(L.el), px: Math.round(right - lim) });
  }

  // ③ 字が 1 字ずつ縦に折れた
  for (const L of lines) {
    if (L.chars < 2 || L.rows.length < 2) continue;
    const w = L.el.getBoundingClientRect().width;
    if (w < L.fs * 2 || L.rows.every((r) => r.n <= 1)) res.vfold.push({ el: name(L.el), rows: L.rows.length, w: Math.round(w) });
  }

  // ⑥ 短い字の折れ（ボタン・札・リンク・枠のある小さな箱）
  const controlOf = (el) => {
    for (let e = el, i = 0; e && i < 4; e = e.parentElement, i++) {
      if (e.matches("button,a,[role=button],[role=tab],[role=link],label,summary") || (framed(e) && e.getBoundingClientRect().height < 48))
        return e;
    }
    return null;
  };
  const seenCtl = new Set();
  for (const L of lines) {
    const ctl = controlOf(L.el);
    if (!ctl || seenCtl.has(ctl)) continue;
    const text = (ctl.innerText || "").replace(/\s+/g, "");
    if (!text || text.length > TH.short) continue;
    seenCtl.add(ctl);
    // 字の行と、字の流れの中の印（svg）の行をまとめて数える（並べる箱（flex・grid）の子は別の行に並べてよいので、字の text node ごと）
    const own = lines.filter((x) => ctl.contains(x.el));
    if (own.some((x) => x.rows.length >= 2)) {
      res.bfold.push({ el: name(ctl), text });
      continue;
    }
    // 字と、同じ字の流れ（並べる箱でない親）の中の印（svg）が別の行に分かれた＝後ろの印が次の行に落ちた
    for (const x of own) {
      const d = cs(x.el).display;
      if (d.includes("flex") || d.includes("grid")) continue;
      const rows = [...x.rows];
      for (const sv of x.el.querySelectorAll(":scope > svg")) {
        const r = sv.getBoundingClientRect();
        if (r.width > 0) rows.push({ top: r.top, bottom: r.bottom });
      }
      if (rows.length < 2) continue;
      const minB = Math.min(...rows.map((r) => r.bottom));
      if (rows.some((r) => r.top >= minB - 1)) {
        res.bfold.push({ el: name(ctl), text, why: "印が次の行" });
        break;
      }
    }
  }

  // ④ くっつき・⑤ 端の余白：箱（枠か背景）と字の塊を集める
  const items = [];
  for (const el of vis) {
    if (fixedOf(el) && cs(fixedOf(el)).position === "fixed" && fixedOf(el) !== el && !el.closest("[role=dialog],[role=alertdialog]")) {
      // 固定の帯の中も見る（端の余白）。くっつきは帯の中どうしで見る
    }
    if (el.matches("td,th,tr,thead,tbody,tfoot,table,caption") || (inTable(el) && !framed(el))) continue;
    if (!framed(el)) continue;
    // 回して見せる物（読み込み中の輪など）は、回す前の箱で測る（回すと外接の箱が広がる）
    let r = el.getBoundingClientRect();
    if (cs(el).transform !== "none" && el instanceof HTMLElement) {
      const cx = (r.left + r.right) / 2;
      const cy = (r.top + r.bottom) / 2;
      const w = el.offsetWidth / 2;
      const h = el.offsetHeight / 2;
      r = { left: cx - w, right: cx + w, top: cy - h, bottom: cy + h, width: w * 2, height: h * 2 };
    }
    items.push({ kind: "box", el, r, band: band(el) });
  }
  const boxEls = new Set(items.map((x) => x.el));
  // 字の持ち主：字を囲む一番近い枠の箱（無ければ null）。持ち主のある字は、持ち主の箱が外と比べられる
  const ownerOf = (el) => {
    for (let e = el; e && e !== document.body; e = e.parentElement) if (boxEls.has(e)) return e;
    return null;
  };
  for (const L of lines) for (const row of L.rows) items.push({ kind: "text", el: L.el, r: row, band: false, owner: ownerOf(L.el) });
  const anc = (a, b) => a.el === b.el || a.el.contains(b.el) || b.el.contains(a.el);
  // 重なりの層：固定の帯・小窓・浮いて出る物（選ぶ欄の一覧・メニュー＝絶対の位置で重なり順を持つ）。層が違う物どうしは比べない
  const layer = (el) => {
    for (let e = el; e && e !== document.body; e = e.parentElement) {
      const s = cs(e);
      if (s.position === "fixed" || s.position === "sticky") return e;
      if (s.position === "absolute" && s.zIndex !== "auto") return e;
      if (e.matches("[role=dialog],[role=alertdialog],[role=listbox],[role=menu],[popover]")) return e;
    }
    return document.body;
  };
  // 共通の祖先が横に並べて折り返す箱（札の並び・見出しの帯）なら、行の間は小さな間（inner）でよい
  const rowWrap = (a, b) => {
    let p = a.el.parentElement;
    while (p && !p.contains(b.el)) p = p.parentElement;
    if (!p) return false;
    const s = cs(p);
    return s.display.includes("flex") && !s.flexDirection.startsWith("column") && s.flexWrap !== "nowrap";
  };
  const seenT = new Set();
  for (let i = 0; i < items.length; i++) {
    const a = items[i];
    for (let j = i + 1; j < items.length; j++) {
      const c = items[j];
      if (a.kind === "text" && c.kind === "text") continue;
      if (anc(a, c) || layer(a.el) !== layer(c.el)) continue;
      if ((a.owner && !a.owner.contains(c.el)) || (c.owner && !c.owner.contains(a.el))) continue;
      const ca = clippedIn(a);
      const cc = clippedIn(c);
      if ((ca && !ca.contains(c.el)) || (cc && !cc.contains(a.el))) continue;
      if (a.band && c.band) continue;
      if (inTable(a.el) && inTable(c.el) && a.el.closest("table") === c.el.closest("table")) {
        if (a.kind === "box" && c.kind === "box" && a.el.closest("tr") !== c.el.closest("tr")) {
          // 別の行の箱どうし（行の間）も見る
        } else if (a.el.closest("td,th") === c.el.closest("td,th")) {
          // 同じ枡の中は下で見る
        } else continue;
      }
      const ox = Math.min(a.r.right, c.r.right) - Math.max(a.r.left, c.r.left);
      const oy = Math.min(a.r.bottom, c.r.bottom) - Math.max(a.r.top, c.r.top);
      let gap = null;
      let dir = "";
      if (ox > 1 && oy <= 0) {
        gap = -oy;
        dir = "上下";
      } else if (oy > 1 && ox <= 0) {
        gap = -ox;
        dir = "左右";
      } else continue;
      // 同じ横の広がりで接している箱は 1 つの箱の段（見出しの段と中身の段）
      if (a.kind === "box" && c.kind === "box" && gap <= 1) {
        const sameX = Math.abs(a.r.left - c.r.left) <= 1 && Math.abs(a.r.right - c.r.right) <= 1;
        const sameY = Math.abs(a.r.top - c.r.top) <= 1 && Math.abs(a.r.bottom - c.r.bottom) <= 1;
        if ((dir === "上下" && sameX) || (dir === "左右" && sameY)) continue;
      }
      // 箱と箱は gap、字と箱（見出し・札の字とその下の欄など）・横の並び・折り返す並びの行の間は inner
      const min = dir === "左右" || rowWrap(a, c) || a.kind === "text" || c.kind === "text" ? TH.inner : TH.gap;
      if (gap < min - 0.5) {
        const key = [name(a.el), name(c.el)].sort().join("|");
        if (seenT.has(key)) continue;
        seenT.add(key);
        res.touch.push({ a: name(a.el), b: name(c.el), dir, gap: Math.round(gap * 10) / 10, min });
      }
    }
  }
  // ④ の内側：枠のある箱・字が、外の枠（線か背景）の内側の辺に inner 未満で付いている
  const frameAnc = (el) => {
    for (let e = el.parentElement; e && e !== document.body; e = e.parentElement) if (framed(e) || (lineDivider(e) && e.matches("td,th,tr,li"))) return e;
    return null;
  };
  const seenI = new Set();
  for (const it of items) {
    if (it.band) continue;
    const f = frameAnc(it.el);
    if (!f || it.el === f) continue;
    const sc = clippedIn(it);
    if (sc && f.contains(sc)) continue; // 送る箱の中で切れている物は、外の枠と比べない
    const fr = f.getBoundingClientRect();
    if (fr.width >= vw * 0.9 && fr.height >= vh * 0.9) continue; // 頁そのものの地（シェルの外枠）は箱ではない
    const fs = cs(f);
    const bd = borders(fs);
    const full = framed(f);
    const r = it.r;
    const segX = r.width >= (fr.width - 2) * 0.9;
    const segY = r.height >= (fr.height - 2) * 0.9;
    const sides = [
      ["上", r.top - fr.top - parseFloat(fs.borderTopWidth), full || bd[0], !segX || it.kind === "text"],
      ["下", fr.bottom - parseFloat(fs.borderBottomWidth) - r.bottom, full || bd[2], !segX || it.kind === "text"],
      ["左", r.left - fr.left - parseFloat(fs.borderLeftWidth), full || bd[3], !segY || it.kind === "text"],
      ["右", fr.right - parseFloat(fs.borderRightWidth) - r.right, full || bd[1], !segY || it.kind === "text"],
    ];
    for (const [side, d, has, check] of sides) {
      if (!has || !check || d < -0.5) continue;
      if (it.kind === "box" && d <= 0.5 && (side === "上" || side === "下" ? segX : segY)) continue;
      if (d < TH.inner - 0.5) {
        const key = `${name(it.el)}|${name(f)}|${side}`;
        if (seenI.has(key)) continue;
        seenI.add(key);
        res.touch.push({ a: name(it.el), b: name(f), dir: `内側の${side}`, gap: Math.round(d * 10) / 10, min: TH.inner });
      }
    }
  }
  // ⑤ 端の余白
  const seenE = new Set();
  for (const it of items) {
    if (scrollerOf(it.el)) continue;
    if (it.kind === "box" && (it.band || (it.r.left <= 0.5 && it.r.right >= vw - 0.5 && radius(cs(it.el)) < 2))) continue;
    if (it.kind === "box" && it.r.height >= vh * 0.9) continue; // 縦いっぱいの柱（左のメニュー）
    // 字は、はみ出しを隠す箱（… で切る題など）の外に描かれない分を数えない
    let right = it.r.right;
    if (it.kind === "text") {
      for (let e = it.el; e && e !== document.body; e = e.parentElement) {
        const o = cs(e).overflowX;
        if (o === "hidden" || o === "clip") {
          right = Math.min(right, e.getBoundingClientRect().right);
          break;
        }
      }
    }
    const l = it.r.left;
    const rr = vw - right;
    if (l < TH.edge - 0.5 || rr < TH.edge - 0.5) {
      const key = name(it.el);
      if (seenE.has(key)) continue;
      seenE.add(key);
      res.edge.push({ el: key, left: Math.round(l), right: Math.round(rr), min: TH.edge });
    }
  }
  // ⑦ 選択の丸と字の 1 行目
  for (const inp of document.querySelectorAll("input[type=radio], input[type=checkbox]")) {
    if (!shown(inp)) continue;
    const lab = inp.closest("label") || (inp.id && document.querySelector(`label[for="${inp.id}"]`));
    if (!lab) continue;
    const L = lines.find((x) => lab.contains(x.el));
    if (!L) continue;
    const ir = inp.getBoundingClientRect();
    const first = L.rows.reduce((m, r) => (r.top < m.top ? r : m));
    const d = ir.top + ir.height / 2 - (first.top + first.bottom) / 2;
    if (Math.abs(d) > 1) res.align.push({ el: name(lab), dy: Math.round(d * 10) / 10 });
  }
  return res;
}

// ⑧ 固定の帯と中身の重なり（いちばん上・いちばん下）
function fixedOverlap(which) {
  const out = [];
  const cs = (el) => getComputedStyle(el);
  const bars = [...document.querySelectorAll("body *")].filter((el) => {
    const s = cs(el);
    if (s.position !== "fixed" || s.display === "none" || s.visibility === "hidden") return false;
    if (el.closest("[role=dialog],[role=alertdialog]") || el.matches("[role=dialog],[role=alertdialog]")) return false;
    const r = el.getBoundingClientRect();
    // いちばん上では上の帯だけ、いちばん下では下の帯だけを見る（途中で中身が帯の下を通るのは送っているだけ）
    const at = which === "top" ? r.top <= 1 : r.bottom >= innerHeight - 1;
    return r.width >= innerWidth * 0.6 && r.height > 0 && r.height < innerHeight * 0.4 && at;
  });
  if (!bars.length) return out;
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const rg = document.createRange();
  for (let n = tw.nextNode(); n; n = tw.nextNode()) {
    const el = n.parentElement;
    if (!n.textContent.trim() || !el || bars.some((b) => b.contains(el))) continue;
    let fixed = false;
    for (let e = el; e; e = e.parentElement) if (["fixed", "sticky"].includes(cs(e).position)) fixed = true;
    if (fixed) continue;
    const s = cs(el);
    if (s.visibility === "hidden" || s.display === "none") continue;
    rg.selectNodeContents(n);
    for (const r of rg.getClientRects()) {
      if (r.width < 1) continue;
      for (const bar of bars) {
        const b = bar.getBoundingClientRect();
        if (r.bottom > b.top + 1 && r.top < b.bottom - 1 && r.right > b.left && r.left < b.right && r.top < innerHeight && r.bottom > 0)
          out.push({ text: n.textContent.trim().slice(0, 20), bar: bar.className.toString().slice(0, 30) });
      }
    }
  }
  return out;
}

const report = [];
for (const w of widths) {
  const p = await b.newPage({ viewport: { width: w, height: w <= 480 ? 812 : 900 } });
  for (const id of ids) {
    await p.goto(`${args.index.replace(/\/$/, "")}/${id}`, { waitUntil: "load", timeout: 180000 });
    await p.addStyleTag({ content: "nextjs-portal{display:none!important}" });
    await p.waitForTimeout(400);
    const r = await p.evaluate(audit, TH);
    if (CA) {
      await p.evaluate(() => document.fonts.ready);
      const ca = await p.evaluate(CA.measureChoiceAlign, CA.CHOICE_ALIGN_LIMIT_PX ?? 1);
      r.align = ca.bad.map((x) => ({ el: x.where, dy: x.diff }));
    }
    await p.evaluate(() => scrollTo(0, 0));
    const top = await p.evaluate(fixedOverlap, "top");
    await p.evaluate(() => scrollTo(0, document.documentElement.scrollHeight));
    await p.waitForTimeout(100);
    const bottom = await p.evaluate(fixedOverlap, "bottom");
    r.fixed = [...top, ...bottom];
    report.push({ id, w, ...r });
  }
  await p.close();
}
await b.close();

const KINDS = ["over", "cut", "vfold", "touch", "edge", "bfold", "align", "fixed"];
const totals = Object.fromEntries(KINDS.map((k) => [k, report.reduce((s, r) => s + r[k].length, 0)]));
const bad = report.filter((r) => KINDS.some((k) => r[k].length));
writeFileSync(
  `${args.out}/audit.json`,
  JSON.stringify({ thresholds: TH, spacing: SP, states: ids.length, widths, totals, bad }, null, 1),
);
console.log(`状態 ${ids.length} × 幅 ${widths.join("/")}（間 ${TH.gap}px・内側と横 ${TH.inner}px・端 ${TH.edge}px）`);
console.log(`| ${KINDS.join(" | ")} |\n|${KINDS.map(() => "---").join("|")}|\n| ${KINDS.map((k) => totals[k]).join(" | ")} |`);
for (const r of bad.slice(0, Number(args.list ?? 60)))
  console.log(`${r.id}@${r.w}: ${KINDS.filter((k) => r[k].length).map((k) => `${k}=${r[k].length}`).join(" ")}`);
process.exit(Object.values(totals).some((n) => n) ? 1 : 0);
