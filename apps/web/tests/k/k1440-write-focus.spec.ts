// K-1440「書く欄の縁に色を付けない（R2・D-128.193）」の画面の試験（実 Chrome）。
//   決め：書く・直す・作るときに、書く欄（文字の欄・本文の箱・探す欄・確認のコードの箱）の縁・輪・影に焦点で色を付けない。
//   書いている場所は点滅するカーソルと、項目名が濃い字（--k-on-surface）になることで示す（キーボードで来た人にも同じ）。
//   押す物（ボタン・四角・丸・札）はキーボードで来たときだけ今の輪（2px・--k-primary）を出す。
//   正の絵：/dev/mock/v104-controls/create-typing（D2 の下絵・写し .ticket-flow/out/v1.0.4/controls/shots/create-typing-1440-light.png・-375-light.png）。
//   作る画面の題名の欄は K-1460 の Notion の形（input.k-ntitle・縁なし・地は透明）が正で、誤りは題名の下に赤い字で出す（answer=f5333bdd04b5・D-128.219）。
//   本番の作る画面の口は網の手前で差し替える（tests/k/create-mock.ts）。ほかの書く欄は本番の部品で描いた置き場で見る。
//   測る前に動き（transition）を止める（焦点の前と後の色を、切り替わりの途中で読まない）。固定の待ちは使わない。
//   行 ID は 11_tickets/K-1440.md の表。テストはチケットを作る人が書き、実装する人は変えない（D-128.125）
import { expect, test, type Page } from "@playwright/test";
import type { FidelityPair } from "../../../../scripts/ci/fidelity_compare.mjs";
import { loaded, mockCreate, openCreate } from "./create-mock";
import { matchMock } from "./stage2-match";

/** 書く欄（字を打つ所）。四角・丸・隠した値の欄・押せない欄は入れない */
const WRITE =
  'input:not([type="checkbox"]):not([type="radio"]):not([type="hidden"]):not([type="range"]):not([type="color"]):not([type="file"]):not([type="button"]):not([type="submit"]):not([type="reset"]):not([type="image"]), textarea, [contenteditable="true"]';

interface FocusDiff {
  n: number;
  names: string[];
  bad: string[];
}
/**
 * scope の中の見えている書く欄ごとに、欄と祖先 4 段の outline・4 辺の縁の色・影を、焦点の前と後で比べる（違えば bad）。
 * 焦点の後の欄の outline は none か幅 0。動きは止めてから測る。測った欄の数と名前を返す
 */
async function focusDiff(page: Page, scope = "body"): Promise<FocusDiff> {
  await page.addStyleTag({ content: "*,*::before,*::after{transition:none!important;animation:none!important}" });
  return page.evaluate(
    async ({ scope, WRITE }) => {
      const frame = () => new Promise<void>((r) => requestAnimationFrame(() => requestAnimationFrame(() => r())));
      const look = (el: Element) => {
        const out: string[] = [];
        for (let e: Element | null = el, i = 0; e && e !== document.body && i < 5; e = e.parentElement, i++) {
          const c = getComputedStyle(e);
          out.push(
            [
              c.outlineStyle,
              c.outlineWidth,
              c.outlineStyle === "none" ? "" : c.outlineColor,
              c.borderTopColor,
              c.borderRightColor,
              c.borderBottomColor,
              c.borderLeftColor,
              c.boxShadow,
            ].join("|"),
          );
        }
        return out;
      };
      const root = document.querySelector(scope) ?? document.body;
      const fields = [...root.querySelectorAll<HTMLElement>(WRITE)].filter((el) => {
        const r = el.getBoundingClientRect();
        return (
          r.width > 1 &&
          r.height > 1 &&
          !(el as HTMLInputElement).disabled &&
          el.getAttribute("aria-hidden") !== "true" &&
          el.tabIndex >= 0
        );
      });
      const bad: string[] = [];
      const names: string[] = [];
      const nameOf = (el: HTMLElement) =>
        el.getAttribute("aria-label") ||
        el.getAttribute("name") ||
        el.getAttribute("placeholder") ||
        el.className.toString().slice(0, 40);
      /** 焦点の外れた el に焦点を入れ、前と後を比べる。焦点が el に残らなければ、今焦点のある要素を返す（測らない） */
      const measure = async (el: HTMLElement, name: string): Promise<Element | null> => {
        (document.activeElement as HTMLElement | null)?.blur();
        await frame();
        const before = look(el);
        el.focus();
        await frame();
        if (document.activeElement !== el) return document.activeElement;
        const after = look(el);
        const c = getComputedStyle(el);
        if (c.outlineStyle !== "none" && c.outlineWidth !== "0px")
          bad.push(`${name}：焦点で輪（outline ${c.outlineStyle} ${c.outlineWidth} ${c.outlineColor}）`);
        before.forEach((b, i) => {
          if (b !== after[i]) bad.push(`${name}：祖先 ${i} 段の縁・輪・影が焦点で変わる（${b} → ${after[i]}）`);
        });
        return null;
      };
      for (const el of fields) {
        const name = nameOf(el);
        names.push(name);
        const moved = await measure(el, name);
        if (moved === null) {
          el.blur();
          continue;
        }
        // 焦点を受けると別の書く欄へ焦点を渡す欄（広い幅の頭の探す欄 q は開いた探す箱の入力へ渡す・K-471 の決め）は、
        //   渡された先の書く欄（字を打つ所）を同じ物差しで測り、Esc で箱を閉じる。渡した先が書く欄でなければ「焦点が入らない」
        if (!(moved instanceof HTMLElement) || !moved.matches(WRITE)) {
          bad.push(`${name}：焦点が入らない`);
          continue;
        }
        const handed = `${name}→${nameOf(moved)}`;
        names.push(handed);
        if ((await measure(moved, handed)) !== null) bad.push(`${handed}：焦点が入らない`);
        moved.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
        await frame();
        (document.activeElement as HTMLElement | null)?.blur();
      }
      return { n: fields.length, names, bad };
    },
    { scope, WRITE },
  );
}

/** 色の値（CSS 変数）を計算後の rgb にする */
const colorOf = (page: Page, v: string) =>
  page.evaluate((v) => {
    const p = document.createElement("span");
    p.style.color = v;
    document.body.appendChild(p);
    const c = getComputedStyle(p).color;
    p.remove();
    return c;
  }, v);

async function openCreatePage(page: Page, width = 1440) {
  await mockCreate(page);
  await openCreate(page, width);
  await loaded(page);
}
const title = (page: Page) => page.getByRole("textbox", { name: "題名", exact: true });
const titleLabel = (page: Page) => page.locator(".k-field:has(input[name='title']) > .k-label");

test("K1440-UI-001 本番の作る画面（幅 1440）：見えている書く欄（題名・予定時間・実績時間・知らせる人の絞る欄・本文の箱・頭の探す欄 など）の全部で、焦点を入れても欄と祖先 4 段の縁の色・輪・影が変わらず、欄に輪が出ない。測った書く欄は 5 個以上で、題名と本文の箱を含む", async ({
  page,
}) => {
  await openCreatePage(page);
  const r = await focusDiff(page);
  test.info().annotations.push({ type: "測った書く欄", description: r.names.join("・") });
  expect(r.n, r.names.join("・")).toBeGreaterThanOrEqual(5);
  expect(r.names).toContain("title");
  expect(await page.locator('[contenteditable="true"]').count(), "本文の箱（contenteditable）が無い").toBeGreaterThan(
    0,
  );
  expect(r.bad, r.bad.join("\n")).toEqual([]);
});

/** 題名の欄が Notion の形（縁なし・地は透明・影なし・輪なし）のまま（K-1460・answer=f5333bdd04b5） */
async function expectBareTitle(page: Page) {
  for (const side of ["top", "right", "bottom", "left"] as const)
    await expect(title(page)).toHaveCSS(`border-${side}-width`, "0px");
  await expect(title(page)).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
  await expect(title(page)).toHaveCSS("box-shadow", "none");
  await expect(title(page)).toHaveCSS("outline-style", "none");
}

test("K1440-UI-002 題名に焦点（本番・幅 1440）：題名の項目名の字の色が --k-on-surface になり、焦点を外すと --k-c-label-fg に戻る。焦点の間に欄の上にポインタを置いても、題名の欄は縁なし・地は透明・影なし・輪なし（K-1460 の Notion の形）のまま", async ({
  page,
}) => {
  await openCreatePage(page);
  await page.addStyleTag({ content: "*,*::before,*::after{transition:none!important}" });
  const strong = await colorOf(page, "var(--k-on-surface)");
  const normal = await colorOf(page, "var(--k-c-label-fg)");
  expect(strong).not.toBe(normal);
  await expect(titleLabel(page)).toHaveCSS("color", normal);
  await title(page).focus();
  await expect(titleLabel(page)).toHaveCSS("color", strong);
  await expectBareTitle(page);
  await title(page).hover();
  await expectBareTitle(page);
  await title(page).blur();
  await page.mouse.move(0, 0);
  await expect(titleLabel(page)).toHaveCSS("color", normal);
});

test("K1440-UI-003 キーボードで来た押す物は輪のまま（本番・幅 1440）：題名から Tab で進み、最初に来たボタン（button）と、知らせる人の候補の四角に、輪（outline solid・2px・--k-primary の色）が出る", async ({
  page,
}) => {
  await openCreatePage(page);
  const primary = await colorOf(page, "var(--k-primary)");
  await title(page).focus();
  const seen = { button: false, check: false };
  for (let i = 0; i < 120 && !(seen.button && seen.check); i++) {
    await page.keyboard.press("Tab");
    const a = await page.evaluate(() => {
      const el = document.activeElement as HTMLElement | null;
      if (!el) return null;
      const c = getComputedStyle(el);
      return {
        tag: el.tagName,
        role: el.getAttribute("role") ?? "",
        type: el.getAttribute("type") ?? "",
        notify: el.closest('[data-choice="f4-notify-picker"]') !== null,
        style: c.outlineStyle,
        width: c.outlineWidth,
        color: c.outlineColor,
      };
    });
    if (!a) continue;
    const isButton = a.tag === "BUTTON" && a.role !== "combobox";
    const isCheck = a.tag === "INPUT" && a.type === "checkbox" && a.notify;
    if ((isButton && !seen.button) || (isCheck && !seen.check)) {
      expect(a.style, JSON.stringify(a)).toBe("solid");
      expect(a.width, JSON.stringify(a)).toBe("2px");
      expect(a.color, JSON.stringify(a)).toBe(primary);
      if (isButton) seen.button = true;
      if (isCheck) seen.check = true;
    }
  }
  expect(seen, "Tab で ボタン と 知らせる人の四角 に来なかった").toEqual({ button: true, check: true });
});

test("K1440-UI-004 マウスで押した押す物には輪が出ない（本番・幅 1440）：知らせる人の候補の四角をマウスで押すと、四角は入り、焦点は四角にあるが outline は none か幅 0", async ({
  page,
}) => {
  await openCreatePage(page);
  const box = page.getByRole("group", { name: "知らせる人の候補" }).getByRole("checkbox").first();
  await box.click();
  await expect(box).toBeChecked();
  await expect(box).toBeFocused();
  const o = await box.evaluate((el) => {
    const c = getComputedStyle(el);
    return { style: c.outlineStyle, width: c.outlineWidth };
  });
  expect(o.style === "none" || o.width === "0px", JSON.stringify(o)).toBe(true);
});

test("K1440-UI-005 書く欄に Tab で来ても輪は出ない（本番・幅 1440）：題名から Tab で進み、最初に来た題名でない字の欄（.k-input）の outline は none か幅 0 で、縁の色は焦点の無いときの縁（--k-line-strong）のまま", async ({
  page,
}) => {
  await openCreatePage(page);
  await page.addStyleTag({ content: "*,*::before,*::after{transition:none!important}" });
  const line = await colorOf(page, "var(--k-line-strong)");
  await title(page).focus();
  let found = false;
  for (let i = 0; i < 120 && !found; i++) {
    await page.keyboard.press("Tab");
    const a = await page.evaluate(() => {
      const el = document.activeElement as HTMLElement | null;
      if (!el || !el.matches("input.k-input, textarea.k-input") || el.getAttribute("name") === "title") return null;
      const c = getComputedStyle(el);
      return {
        name: el.getAttribute("name") ?? el.getAttribute("aria-label") ?? "",
        style: c.outlineStyle,
        width: c.outlineWidth,
        border: c.borderTopColor,
      };
    });
    if (!a) continue;
    found = true;
    expect(a.style === "none" || a.width === "0px", JSON.stringify(a)).toBe(true);
    expect(a.border, JSON.stringify(a)).toBe(line);
  }
  expect(found, "Tab で題名のほかの字の欄に来なかった").toBe(true);
});

test("K1440-UI-009 字を打たない欄は押す物（本番の作る画面・幅 1440）：題名の欄の後ろに選ぶ欄（select.k-input・F12 の並べ替え・F10 の招く小窓の役割と同じ形）と色の選び方（input type=color・本文の「ほかの色」と同じ形）を置き、題名から Tab で来ると、どちらも輪（outline solid・2px・--k-primary の色）が出る（字の欄の輪を 0 にする規則に当たらない）", async ({
  page,
}) => {
  // 本番で select.k-input（F12 の並べ替え・本番の /ops だけ）と input[type=color]（本文の色の小窓・頁の外の層）が .k-root の中に描かれる置き場が無いので、
  // 作る画面（.k-root の中）の題名の欄の後ろに同じ形の欄を置き、k.css の規則が当たるかを測る
  await openCreatePage(page);
  await page.addStyleTag({ content: "*,*::before,*::after{transition:none!important}" });
  const primary = await colorOf(page, "var(--k-primary)");
  await title(page).evaluate((el) => {
    const field = el.closest(".k-field");
    if (!field) throw new Error("題名の .k-field が無い");
    const box = document.createElement("label");
    box.className = "k-field";
    box.dataset.k1440 = "press";
    box.innerHTML =
      '<span class="k-label">並び</span><select class="k-input" name="k1440_sort"><option>新しい順</option><option>古い順</option></select>' +
      '<input type="color" aria-label="k1440 ほかの色" value="#22345c">';
    field.after(box);
  });
  await expect(page.locator('[data-k1440="press"] select')).toBeVisible();
  await title(page).focus();
  const seen: Record<string, { style: string; width: string; color: string }> = {};
  for (let i = 0; i < 6 && Object.keys(seen).length < 2; i++) {
    await page.keyboard.press("Tab");
    const a = await page.evaluate(() => {
      const el = document.activeElement as HTMLElement | null;
      if (!el || !el.closest('[data-k1440="press"]')) return null;
      const c = getComputedStyle(el);
      return {
        kind: el.tagName === "SELECT" ? "select" : "color",
        style: c.outlineStyle,
        width: c.outlineWidth,
        color: c.outlineColor,
      };
    });
    if (a) seen[a.kind] = { style: a.style, width: a.width, color: a.color };
  }
  expect(Object.keys(seen).sort(), "Tab で 選ぶ欄 と 色の選び方 に来なかった").toEqual(["color", "select"]);
  for (const [kind, o] of Object.entries(seen))
    expect(o, kind).toEqual({ style: "solid", width: "2px", color: primary });
});

test("K1440-UI-008 誤りの出ている欄に焦点（本番・幅 1440）：題名が空のまま「作る」を押すと題名の下に赤い字（--k-error）で「題名を入れてください」が出て、題名の欄に焦点が移る。焦点の間に欄の上にポインタを置いても、題名の欄は縁なし・地は透明・輪なし（K-1460 の Notion の形）のままで、赤い字は題名の下に残る", async ({
  page,
}) => {
  await openCreatePage(page);
  await page.addStyleTag({ content: "*,*::before,*::after{transition:none!important}" });
  const error = await colorOf(page, "var(--k-error)");
  await page.getByRole("button", { name: "作る", exact: true }).click();
  const note = page.locator(".k-field:has(input[name='title']) > .k-err");
  await expect(note).toHaveText("題名を入れてください");
  await expect(note).toBeVisible();
  await expect(note).toHaveCSS("color", error);
  await expect(title(page)).toBeFocused();
  await expect(title(page)).toHaveAttribute("aria-invalid", "true");
  await expectBareTitle(page);
  const t = (await title(page).boundingBox())!;
  const n = (await note.boundingBox())!;
  expect(n.y, "赤い字が題名の欄の下に無い").toBeGreaterThanOrEqual(t.y + t.height - 1);
  await title(page).hover();
  await expectBareTitle(page);
  await expect(note).toBeVisible();
});

/** 本番の部品で描いた置き場の書く欄（探す欄・グループの人を探す欄・やり取りの書く欄・確認のコードの箱） */
const PLACES = [
  { path: "/dev/mock/f10/lg-list", what: "探す欄（SearchField・.k-search-field）", min: 1, scope: "[data-mock]" },
  // gr-add は小窓（共通の Dialog）を開いた形。小窓は body の直下に描かれ [data-mock] の外にあるので、小窓の中を測る
  { path: "/dev/mock/f10/gr-add", what: "グループの人を探す欄（.k-f10m-pick）", min: 1, scope: ".k-dialog" },
  { path: "/dev/mock/f6/talk-list", what: "やり取りの書く欄（.k-talk-box）", min: 1, scope: "[data-mock]" },
  { path: "/dev/mock/f1/login-m", what: "確認のコードの箱（.k-login-code-box）", min: 6, scope: "[data-mock]" },
] as const;
for (const p of PLACES)
  for (const w of [1440, 375] as const)
    test(`K1440-UI-006 ${p.what}（${p.path}・幅 ${w}）：見えている書く欄の全部で、焦点を入れても欄と祖先 4 段の縁の色・輪・影が変わらず、欄に輪が出ない。測った書く欄は ${p.min} 個以上`, async ({
      page,
    }) => {
      await page.route(/127\.0\.0\.1:38617/, (route) => route.fulfill({ status: 404, body: "" }));
      await page.setViewportSize({ width: w, height: w === 375 ? 812 : 900 });
      expect((await page.goto(p.path))?.status()).toBe(200);
      await expect(page.locator("[data-mock]").first()).toBeVisible();
      await page.evaluate(() => document.fonts.ready);
      await expect(page.locator(p.scope).first()).toBeVisible();
      const r = await focusDiff(page, p.scope);
      test.info().annotations.push({ type: "測った書く欄", description: r.names.join("・") });
      expect(r.n, r.names.join("・")).toBeGreaterThanOrEqual(p.min);
      expect(r.bad, r.bad.join("\n")).toEqual([]);
    });

const TYPING_PAIRS: FidelityPair[] = [
  {
    name: "title",
    role: "title",
    canvas: "input[name='title']",
    app: "input[name='title']",
    // K-1460 の Notion の形（縁なし・地は透明・見出しの字）。縁の色は縁が無いので比べない（answer=f5333bdd04b5）
    props: [
      "border-top-width",
      "border-bottom-width",
      "outline-style",
      "box-shadow",
      "background-color",
      "font-size",
      "font-weight",
    ],
  },
  {
    name: "title-label",
    role: "title-label",
    canvas: ".k-field:has(input[name='title']) > .k-label",
    app: ".k-field:has(input[name='title']) > .k-label",
    props: ["color", "font-weight", "font-size"],
  },
  {
    name: "other",
    role: "other",
    canvas: "input[name='notify_filter']",
    app: "input[name='notify_filter']",
    props: ["border-top-color", "outline-style"],
  },
];
for (const w of [375, 1440] as const)
  test(`K1440-UI-007 下絵との突き合わせ（幅 ${w}）：題名に焦点がある形で、題名の欄（縁の太さ・輪・影・地・字の大きさと太さ）・題名の項目名（色・太さ・大きさ）・ほかの書く欄の縁の値が下絵 /dev/mock/v104-controls/create-typing と同じ（写し create-typing-${w}-light.png）`, async ({
    browser,
  }) => {
    const { rows, bad } = await matchMock(
      browser,
      "create-typing",
      w,
      async (page) => {
        await openCreatePage(page, w);
        await title(page).focus();
        await expect(title(page)).toBeFocused();
      },
      { base: "/dev/mock/v104-controls", pairs: TYPING_PAIRS },
    );
    expect(rows.length, `幅 ${w}：比べた値が 0 件`).toBeGreaterThan(0);
    expect(bad, bad.join("\n")).toEqual([]);
  });
