#!/usr/bin/env node
// An accessibility battery over every route of the portal, in a real browser (issue #257, failure mode F-15).
//
//   node scripts/accessibility_check.mjs ADDRESS [--axe axe.min.js] [--page DIR] [--only a,b] [--json FILE] [--log FILE]
//
// ADDRESS is where the portal is served: the live site, a preview, or an export served from a desk.
// --axe   axe-core's own file. It is no dependency of this project: fetch it where the battery is run
//         (package/axe.min.js in the package https://registry.npmjs.org/axe-core, licence MPL-2.0) and name it here.
//         Without it axe is not run, and every line says so.
// --page  a folder with index.html, reader.js and parts/ to use in place of the ones at ADDRESS, over the data at ADDRESS:
//         a change to the page alone is then measured on the full data without a build.
// --only  measure these routes only, by the names below.
// --json  write everything that was found. --log appends one line with the counts per route, to follow them over time.
//
// Each route is opened at 1920, 2560 and 375 px, by day and by night. On each one:
//   keyboard  Tab from the top of the page to its end: every visible control is reached, the search and "Område" among
//             them, each shows that it has focus, is inside the window then and is not covered by something else (a header
//             that stays at the top), and the keyboard is never caught.
//   tables    every table has header cells, and every header cell has scope.
//   pictures  every image and every drawing has a text or is hidden from a screen reader.
//   page      lang is nb, one h1, and nothing makes the page wider than the window. At the narrowest width the window is
//             then set to 320 px, the width WCAG 1.4.10 (reflow) asks for, and the page's width is measured once more (issue #705).
//   requests  the page asks no other host than ADDRESS for anything; such a request is stopped and is a fault.
//   axe       axe-core's rules for WCAG 2.1 A and AA, contrast among them, with what is folded together opened first.
//   headings  on every persona page, axe's rule heading-order: no heading skips a level (with --axe only).
//   contrast  where axe cannot say what a text stands on (a drawing, a gradient, something lying over it), the text is
//             measured from the picture the browser draws, with and without the text (issue #390). Too little is a fault.
// The browser asks for less motion, so that nothing moves while it is measured.
// What neither can decide is counted apart ("to look at") and is no fault: a person has to look.
//
// Exits 1 when there is a fault or a route could not be measured, 2 when it is called wrongly. Playwright is needed where
// the battery is run (NODE_PATH may name it). It only reads: no form is sent. A program finds a part of the faults only,
// so a clean run is not a statement that the portal meets WCAG.
import { createRequire } from "node:module";
import { appendFileSync, readFileSync, writeFileSync } from "node:fs";
import { cpus } from "node:os";
import { fileURLToPath } from "node:url";
import { pageOver } from "./page_over.mjs";

// Every address the page knows (tests/test_accessibility_check.py holds this list to the router). `from` names the route
// whose first link is followed, so that no id is written here and any build can be measured. `kind` is what the link leads
// to when that is not the route itself; the id in it is then used under the route's own address.
export const ROUTES = [
  { name: "front", at: "forside" },   // the portal's own; with nothing after # the reader is led to /tvilling/ (issue #1153)
  { name: "lover", at: "lover" },
  { name: "search", at: "search/section/barnehage*" },
  { name: "section", from: "search" },
  { name: "document", from: "section" },
  { name: "eu-act", from: "front" },
  { name: "changes", at: "changes" },
  { name: "kommende-endringer", at: "kommende-endringer" },
  { name: "kommende-endringer-alle", at: "kommende-endringer/alle", address: "kommende-endringer" },
  { name: "changed-sections", at: "changed-sections/service-types" },
  { name: "changed-doc", from: "changed-sections", kind: "document" },
  { name: "screening", at: "screening/regulations_under" },
  { name: "screening-law", at: "screening-law/regulations_under" },
  { name: "screening-forskrift", at: "screening-forskrift/regulations_under" },
  { name: "screening-doc", from: "screening" },
  { name: "service-types", at: "service-types" },
  { name: "service-type", from: "build-basis" },
  { name: "service-types-stat", at: "service-types/stat" },
  { name: "service-type-stat", at: "service-type/service_type:stat-dagpenger" },
  { name: "build-basis", at: "build-basis" },
  { name: "losninger", at: "losninger" },
  { name: "catalogue", at: "catalogue" },
  { name: "regelide", at: "regelide" },
  { name: "kostra-function", at: "kostra-functions/222" },
  { name: "kostra-functions", at: "kostra-functions" },
  { name: "service-areas", at: "service-areas" },
  { name: "service-area", from: "service-areas" },
  { name: "service-area-kommune", from: "service-area" },
  { name: "kommune", at: "kommune" },
  { name: "kommune-chosen", at: "kommune/0301" },
  { name: "kommune-lokalt", at: "kommune-lokalt/3901" },
  { name: "produksjon", at: "produksjon" },
  { name: "produksjon-kommune", at: "produksjon/0301" },
  { name: "krav", from: "kommune-chosen" },
  { name: "decision", from: "kommune-chosen" },
  { name: "folkevalgt", at: "folkevalgt" },
  { name: "folkevalgt-kommune", at: "folkevalgt/0301" },
  { name: "folkevalgt-landet", at: "folkevalgt/landet/skole" },
  { name: "folkevalgt-tema", at: "folkevalgt/0301/skole" },
  { name: "formotet", at: "formotet" },
  { name: "formotet-sak", from: "formotet", address: "formotet", kind: "formotet" },
  { name: "arbeidsbenk", at: "arbeidsbenk/0301" },
  { name: "arbeidsbenk-sak", from: "arbeidsbenk", address: "arbeidsbenk", kind: "arbeidsbenk" },
  { name: "arbeidsbenk-svar", from: "horinger", address: "arbeidsbenk", kind: "arbeidsbenk" },
  { name: "arbeidsbenk-skjemaer", at: "arbeidsbenk/skjema/etat-974760673" },
  { name: "arbeidsbenk-melding", from: "arbeidsbenk-skjemaer", address: "arbeidsbenk", kind: "arbeidsbenk/skjema" },
  { name: "arbeidsbenk-paragrafer", at: "arbeidsbenk/paragraf" },
  { name: "arbeidsbenk-utredning", from: "arbeidsbenk-paragrafer", address: "arbeidsbenk", kind: "arbeidsbenk/paragraf" },
  { name: "farekart", at: "farekart" },
  { name: "farekart-kommune", at: "farekart/4601" },
  { name: "for", at: "for/utreder" },
  { name: "for-skjemaeier", at: "for/skjemaeier" },
  { name: "for-departement", at: "for/departement" },
  { name: "for-bedrift", at: "for/bedrift" },
  { name: "for-innbygger", at: "for/innbygger" },
  { name: "arbeidsbenk-stortinget", at: "arbeidsbenk/stortinget" },
  { name: "arbeidsbenk-bakgrunn", from: "arbeidsbenk-stortinget", address: "arbeidsbenk", kind: "arbeidsbenk/stortinget" },
  { name: "arbeidsbenk-naering", at: "arbeidsbenk/naering" },
  { name: "arbeidsbenk-varsel", from: "arbeidsbenk-naering", address: "arbeidsbenk", kind: "arbeidsbenk/naering" },
  { name: "arbeidsbenk-motet", at: "arbeidsbenk/motet" },
  { name: "arbeidsbenk-sjekk", at: "arbeidsbenk/motet/5601" },
  { name: "arbeidsbenk-jurist", at: "arbeidsbenk/jurist" },
  { name: "arbeidsbenk-plikter", from: "arbeidsbenk-jurist", address: "arbeidsbenk", kind: "arbeidsbenk/jurist" },
  { name: "arbeidsbenk-departement", at: "arbeidsbenk/departement" },
  { name: "arbeidsbenk-saker", at: "arbeidsbenk/departement/" + encodeURIComponent("Helse- og omsorgsdepartementet") },
  { name: "arbeidsbenk-oppdrag", from: "arbeidsbenk-saker", address: "arbeidsbenk", kind: "arbeidsbenk/departement", has: "/dok3-" },   // the first link there may be to an issue, which is the next route
  { name: "arbeidsbenk-departementssak", from: "arbeidsbenk-saker", address: "arbeidsbenk", kind: "arbeidsbenk/departement", has: "/sak-" },
  { name: "arbeidsbenk-bedrift", at: "arbeidsbenk/bedrift" },
  { name: "arbeidsbenk-innbygger", at: "arbeidsbenk/innbygger" },
  { name: "arbeidsbenk-brev", from: "arbeidsbenk-innbygger", address: "arbeidsbenk", kind: "arbeidsbenk/innbygger" },
  { name: "arbeidsbenk-kommunekrav", at: "arbeidsbenk/departement/" + encodeURIComponent("Helse- og omsorgsdepartementet") + "/kommunekrav" },
  { name: "duties", at: "duties" },
  { name: "duties-forskrift", at: "duties/forskrift" },
  { name: "duties-doc", from: "duties" },
  { name: "more-duties", at: "more-duties" },
  { name: "duty-services", at: "duty-services" },
  { name: "simnorge", at: "simnorge" },
  { name: "simnorge-gulvet", at: "simnorge/gulvet" },
  { name: "simnorge-ressurser", at: "simnorge/ressurser" },
  { name: "supervision", at: "supervision" },
  { name: "mulige-feil", at: "mulige-feil" },
  { name: "mulige-feil-hos", at: "mulige-feil/hos/" + encodeURIComponent("Kommunal- og distriktsdepartementet") },
  { name: "outdated-references", at: "outdated-references" },
  { name: "reporting", at: "reporting" },
  { name: "kor-duty", from: "reporting" },
  { name: "landet", at: "landet" },
  { name: "departementer", at: "departementer" },
  { name: "departement", at: "departementer/Kunnskapsdepartementet" },
  { name: "law-decisions", at: "law-decisions" },
  { name: "law-decision", from: "law-decisions" },
  { name: "lovendringer", at: "lovendringer" },
  { name: "lovendringer-kommune", at: "lovendringer/0301", address: "lovendringer" },
  { name: "horinger", at: "horinger" },
  { name: "horinger-kommune", at: "horinger/kommune" },
  { name: "forms", at: "forms" },
  { name: "forms-outside", at: "forms-outside" },
  { name: "form", from: "forms" },
  { name: "konsekvens", at: "konsekvens" },
  { name: "konsekvens-paragraf", from: "konsekvens", address: "konsekvens", kind: "konsekvens" },
  { name: "lab", at: "lab" },
  { name: "lab-chosen", from: "section", address: "lab", kind: "lab" },   // from a section, since the first link on the lab's own page leads to a scenario
  { name: "lab-scenario", at: "lab/scenario" },
  { name: "utforsk", at: "utforsk", over: true },   // lies over the whole page, so the header's controls are out of reach
  { name: "utforsk-tabell", at: "utforsk/tabell", over: true },
  { name: "utforsk-budsjett", at: "utforsk/budsjett", over: true },
  { name: "utforsk-ressurser", at: "utforsk/ressurser", over: true },
  { name: "utforsk-helse", at: "utforsk/helse", over: true },
  { name: "utforsk-verdier", at: "utforsk/verdier", over: true },
  { name: "assistant", at: "assistant" },
  { name: "om-dataene", at: "om-dataene" },
  { name: "om-prosjektet", at: "om-prosjektet" },
  { name: "slik-er-det-bygget", at: "slik-er-det-bygget" },
  { name: "accuracy", at: "accuracy" },
  { name: "tilgjengelighet", at: "tilgjengelighet" },
  { name: "personvern", at: "personvern" },
  { name: "lesertall", at: "lesertall" },
  { name: "bidra", at: "bidra" },
  { name: "feedback", at: "feedback" },
];
export const MODES = [1920, 2560, 375].flatMap(width => ["light", "dark"].map(theme => ({ width, theme })));
const RULES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"];
// Every persona page (#for/<key>), for the order of their headings: tests/test_accessibility_check.py holds this list to the roles.
export const PERSONAS = ["kommuneleder", "folkevalgt", "departement", "utreder", "horingsinstans", "storting", "naering", "jurist", "skjemaeier", "bedrift", "innbygger"];
const HEIGHT = { 1920: 1080, 2560: 1440, 375: 812 };
// The width WCAG 1.4.10 asks a page to fit without scrolling sideways. It is no way of looking of its own: only the page's
// width is measured there, in the narrowest of the ways above, so the size of the battery is as before (issue #705).
export const REFLOW = 320;
const NARROWEST = Math.min(...MODES.map(m => m.width));
const MOST_STOPS = 3000;

// ---- run in the page ------------------------------------------------------------------------------------------
function inPage() {
  const name = e => (e.tagName.toLowerCase() + (e.id ? "#" + e.id : "") + " «" + (e.getAttribute("aria-label") || e.textContent || e.getAttribute("name") || "").replace(/\s+/g, " ").trim().slice(0, 60) + "»");
  const seen = e => e.checkVisibility({ visibilityProperty: true, contentVisibilityAuto: true });
  const drawn = e => { const s = getComputedStyle(e); return { outline: s.outlineStyle !== "none" && parseFloat(s.outlineWidth) >= 1 && !/^rgba\(.*, 0\)$|^transparent$/.test(s.outlineColor), shadow: s.boxShadow }; };
  // Whether something else lies over the whole of an element: of five points in each of its boxes, none in the window reaches it.
  // Of an element that is longer than the box it scrolls in, only the part that box shows is asked: the rest is out of sight, not covered.
  // What lies around it or in it, or its own label, does not cover it.
  const covered = e => {
    if (getComputedStyle(e).pointerEvents === "none") return false;
    const boxes = []; for (let up = e.parentElement; up && up !== document.body; up = up.parentElement) if (getComputedStyle(up).overflowY !== "visible") boxes.push(up.getBoundingClientRect());
    const part = r => { const left = Math.max(r.left, ...boxes.map(b => b.left)), top = Math.max(r.top, ...boxes.map(b => b.top)), width = Math.min(r.right, ...boxes.map(b => b.right)) - left, height = Math.min(r.bottom, ...boxes.map(b => b.bottom)) - top; return width > 0 && height > 0 ? { left, top, width, height } : r; };
    const points = [...e.getClientRects()].map(part).flatMap(r => [[.5, .5], [.1, .2], [.9, .2], [.1, .8], [.9, .8]].map(([x, y]) => [r.left + r.width * x, r.top + r.height * y]))
      .filter(([x, y]) => x >= 0 && y >= 0 && x < innerWidth && y < innerHeight);
    const over = points.map(([x, y]) => document.elementFromPoint(x, y));
    return over.length > 0 && over.every(o => o && !o.contains(e) && !e.contains(o) && !(e.labels && [...e.labels].some(l => l.contains(o)))) && name(over[0]);
  };
  let controls = [], before = [];
  window.battery = {
    // The controls Tab should reach. Of a group of radio buttons it is the chosen one, or the first.
    start() {
      const top = document.createElement("span"); top.tabIndex = -1; document.body.prepend(top); top.focus({ preventScroll: true });
      controls = [...document.querySelectorAll("a[href], button, input, select, textarea, summary, [tabindex]")].filter(e => {
        if (e === top || e.tabIndex < 0 || e.disabled || e.closest("[inert]") || !seen(e)) return false;
        if (e.type !== "radio") return true;
        const group = [...document.getElementsByName(e.name)].filter(r => r.form === e.form);
        return e === (group.find(r => r.checked) || group[0]);
      });
      before = controls.map(e => drawn(e).shadow);
      // A toolbar is one stop, and the arrow keys go between its controls: that holds only while one of them is in the order.
      const roved = e => { const bar = e.closest("[role=toolbar]"); return bar !== null && [...bar.querySelectorAll("a[href], button")].some(o => o.tabIndex >= 0 && !o.disabled && seen(o)); };
      const skipped = [...document.querySelectorAll("a[href], button, input, select, textarea, summary")].filter(e => e.tabIndex < 0 && !e.disabled && e.type !== "hidden" && !e.closest("[inert], [aria-hidden=true]") && seen(e) && !roved(e));
      return { count: controls.length, skipped: skipped.map(name) };
    },
    // Where the keyboard is now: the number of the control, -1 for another element that takes focus (a box that scrolls), null for none.
    here() {
      const e = document.activeElement;
      if (!e || e === document.body || e === document.documentElement) return null;
      const n = controls.indexOf(e), r = e.getBoundingClientRect(), d = drawn(e);
      return { n, name: name(e), covered: covered(e), shown: d.outline || (d.shadow !== "none" && d.shadow !== before[n]),
        inside: r.width > 0 && r.height > 0 && r.right > 0 && r.bottom > 0 && r.left < innerWidth && r.top < innerHeight };
    },
    name: n => name(controls[n]),
    numberOf: selector => controls.indexOf(document.querySelector(selector)),
    look() {
      const faults = [], say = (check, text) => faults.push({ check, text });
      if (document.documentElement.lang !== "nb") say("lang", "lang is «" + document.documentElement.lang + "», not nb");
      const heads = [...document.querySelectorAll("h1")].filter(h => seen(h) && !h.closest("[inert]"));
      if (heads.length !== 1) say("h1", heads.length + " headings of level 1");
      const wide = document.documentElement.scrollWidth - document.documentElement.clientWidth;
      if (wide > 1) say("width", "the page is " + wide + " px wider than the window");
      for (const t of document.querySelectorAll("table")) {
        if (!seen(t) || /^(none|presentation)$/.test(t.getAttribute("role") || "")) continue;
        const about = "table «" + ((t.caption || t).textContent || "").trim().slice(0, 60) + "»", cells = [...t.querySelectorAll("th")];
        if (!cells.length) say("table", about + " has no header cell");
        const bare = cells.filter(c => !c.hasAttribute("scope")).length;
        if (bare) say("table", about + ": " + bare + " of " + cells.length + " header cells have no scope");
      }
      for (const p of document.querySelectorAll("img, svg")) {
        if (!seen(p) || p.closest("[aria-hidden=true]") || p.parentElement.closest("svg")) continue;
        const said = p.tagName === "IMG" ? p.hasAttribute("alt") : p.getAttribute("role") && (p.getAttribute("aria-label") || p.getAttribute("aria-labelledby") || p.querySelector(":scope > title"));
        if (!said) say("picture", name(p) + " has no text and is not hidden from a screen reader");
      }
      return faults;
    },
  };
}

async function walk(page, route) {
  const faults = [], say = text => faults.push({ check: "keyboard", text });
  const { count, skipped } = await page.evaluate(() => window.battery.start());
  for (const s of skipped) say("taken out of the keyboard's order: " + s);
  const reached = new Set();
  let last = null, stops = 0, first = null;
  for (; stops < MOST_STOPS; stops++) {
    await page.keyboard.press("Tab");
    const at = await page.evaluate(() => window.battery.here());
    if (!at) break;
    if (first === null) first = at.name + at.n;
    else if (at.n >= 0 && at.name + at.n === first) break;   // round again from the top
    if (at.n >= 0 && reached.has(at.n)) { say("the keyboard is caught at " + at.name); break; }
    if (at.n < 0 && last && last.n < 0 && last.name === at.name) { say("the keyboard is caught at " + at.name); break; }
    if (at.n >= 0) reached.add(at.n);
    if (!at.shown) say("no visible focus on " + at.name);
    if (!at.inside) say("outside the window when it has focus: " + at.name);
    else if (at.covered) say("covered when it has focus: " + at.name + ", by " + at.covered);
    last = at;
  }
  if (stops >= MOST_STOPS) say("not walked to the end: more than " + MOST_STOPS + " stops");
  const missed = [];
  for (let n = 0; n < count; n++) if (!reached.has(n)) missed.push(await page.evaluate(i => window.battery.name(i), n));
  if (missed.length) say(missed.length + " controls not reached with Tab: " + missed.slice(0, 5).join(", "));
  if (!route.over) {
    for (const [what, selector] of [["the search field", "[role=search] input"], ["«Område»", "#vis-som"]]) {
      if (!reached.has(await page.evaluate(s => window.battery.numberOf(s), selector))) say(what + " is not reached with Tab");
    }
  }
  return { faults, stops };
}

async function open(context, address, at) {
  const page = await context.newPage();
  page.outside = new Set();
  page.on("request", r => { const u = new URL(r.url()); if (/^https?:$/.test(u.protocol) && u.origin !== new URL(address).origin) page.outside.add(u.origin); });
  try {
    await page.goto(address + "/" + (at ? "#" + at : ""), { waitUntil: "networkidle", timeout: 60000 });
    await page.waitForFunction(() => ![...document.querySelectorAll("#view [role=status], .xnote")].some(e => e.textContent.startsWith("Henter …")), null, { timeout: 60000 });
    // A view may put away "Henter …" before it has all it waits for (the laws wait for /build); the route is settled when it
    // has moved the keyboard to the top of the view. Without this the Tab walk can start before that, on a busy machine.
    // #utforsk and #feedback put the focus elsewhere. A view that never takes it is left to the walk to report.
    if (at && !/^(utforsk|feedback)(\/|$)/.test(at))
      await page.waitForFunction(() => document.activeElement && document.activeElement.id === "view", null, { timeout: 15000 }).catch(() => {});
    // The front page never takes the focus, and #feedback and #utforsk lie under and over a view, so the wait above says nothing
    // of them. A page is there when it has its heading, says "Henter …" nowhere, and its text has stood still for half a second.
    await page.waitForFunction(() => {
      const waits = [...document.querySelectorAll("p")].some(p => p.textContent.startsWith("Henter …") && p.getClientRects().length);
      const size = document.querySelector("h1") && !waits ? document.body.textContent.length : -1;
      if (size !== window.__size) { window.__size = size; window.__since = performance.now(); }
      return size >= 0 && performance.now() - window.__since > 500;
    }, null, { timeout: 15000, polling: 100 }).catch(() => {});
    await page.evaluate(inPage);
    return page;
  } catch (error) { await page.close(); throw error; }
}

// Follows the first link of the wanted kind on the route it is found from. Answers the address, or null when there is none.
async function addresses(context, address, wanted) {
  const asked = new Map();
  const of = name => { if (!asked.has(name)) asked.set(name, find(ROUTES.find(r => r.name === name))); return asked.get(name); };
  const find = async route => {
    if (route.at !== undefined) return route.at;
    const from = await of(route.from);
    if (from === undefined) return undefined;
    const page = await open(context, address, from);
    const href = await page.evaluate(([kind, has]) => { const a = document.querySelector(`main a[href^="#${kind}/"][href*="${has}"]`); return a && a.getAttribute("href").slice(1); }, [route.kind || route.name, route.has || "/"]);
    await page.close();
    return href ? (route.address || route.name) + href.slice(href.indexOf("/")) : undefined;
  };
  return new Map(await Promise.all(wanted.map(async r => [r.name, await of(r.name)])));
}

// The contrast of texts from the picture itself. The browser draws the place four times: as it is, without the text, with the
// text drawn fat, and as it is once more. Where the first two differ the text stands; the second says what it stands on, and the
// third gives its colour, which thin letters at their real size never show in full. A text's outline counts as what it stands on.
// The 5 % of its points with the least contrast are left out, so that a line that touches one letter does not decide. A place
// where the first and the last picture differ was not still and is tried again. Texts that show at the same time are drawn
// together. Answers one line per target, in their order; `ratio` is null when the text could not be seen or was never still.
export async function contrast(page, targets) {
  if (!targets.length) return [];
  const answers = targets.map(target => ({ target, ratio: null })), helper = await page.context().newPage(), cdp = await page.context().newCDPSession(page);
  const still = await page.addStyleTag({ content: "*,*::before,*::after{transition:none!important;animation:none!important;caret-color:transparent!important}" });
  const shot = async clip => (await cdp.send("Page.captureScreenshot", { format: "png", optimizeForSpeed: true, clip })).data;
  // Scrolls to the first of the targets and finds which of them show whole there, or null when the first has no text on the screen.
  const place = numbers => page.evaluate(([targets, numbers]) => {
    const text = e => [...e.childNodes].filter(n => n.nodeType === 3 && n.data.trim()).map(n => { const r = document.createRange(); r.selectNodeContents(n); return r; });
    const first = document.querySelector(targets[numbers[0]]);
    if (!first) return null;
    first.scrollIntoView({ block: "center", inline: "center", behavior: "instant" });
    const found = [];
    for (const n of numbers) {
      const e = document.querySelector(targets[n]);
      if (!e) continue;
      let left = 0, top = 0, right = innerWidth, bottom = innerHeight;
      for (let p = e; p && p !== document.documentElement; p = p.parentElement) if (!(p instanceof SVGElement && p.tagName !== "svg") && getComputedStyle(p).overflow !== "visible" && p !== document.body) {
        const r = p.getBoundingClientRect(); left = Math.max(left, r.left); top = Math.max(top, r.top); right = Math.min(right, r.right); bottom = Math.min(bottom, r.bottom);
      }
      const boxes = text(e).flatMap(r => [...r.getClientRects()]).filter(r => r.width && r.height);
      const whole = boxes.length && boxes.every(r => r.left >= left - 1 && r.top >= top - 1 && r.right <= right + 1 && r.bottom <= bottom + 1);
      if (!whole && n !== numbers[0]) continue;
      const cut = boxes.map(r => [Math.max(r.left, left), Math.max(r.top, top), Math.min(r.right, right), Math.min(r.bottom, bottom)]).filter(b => b[2] - b[0] > 1 && b[3] - b[1] > 1);
      if (!cut.length) continue;
      const s = getComputedStyle(e), size = parseFloat(s.fontSize) * (e instanceof SVGElement ? Math.abs(e.getScreenCTM().d) : 1);
      found.push({ n, boxes: cut, need: size >= 24 || (size >= 18.66 && +s.fontWeight >= 700) ? 3 : 4.5 });
    }
    if (!found.length) return null;
    // Only the part of the window they stand in is drawn, at its real size: enlarged, a big window comes out with blank parts.
    const all = found.flatMap(f => f.boxes), x = Math.floor(Math.min(...all.map(b => b[0]))), y = Math.floor(Math.min(...all.map(b => b[1])));
    return { places: found.map(f => ({ ...f, boxes: f.boxes.map(b => [b[0] - x, b[1] - y, b[2] - x, b[3] - y]) })),
      clip: { x: x + scrollX, y: y + scrollY, width: Math.ceil(Math.max(...all.map(b => b[2]))) - x, height: Math.ceil(Math.max(...all.map(b => b[3]))) - y, scale: 1 } };
  }, [targets, numbers]);
  // Each text's own words are wrapped once, so that they alone change: an element inside it keeps its colour.
  const dress = (numbers, how) => page.evaluate(([targets, numbers, how]) => {
    if (how === "back") { for (const back of window.batteryBack) back(); return; }
    if (how === "gone") {
      window.batteryBack = []; window.batteryOwn = [];
      for (const e of new Set(numbers.map(n => document.querySelector(targets[n])))) {
        if (e instanceof SVGElement) {
          const was = e.getAttribute("style"), fill = getComputedStyle(e).fill;
          window.batteryOwn.push([e, fill]); window.batteryBack.push(() => { e.setAttribute("style", was || ""); if (was === null) e.removeAttribute("style"); });
        } else for (const n of [...e.childNodes].filter(n => n.nodeType === 3 && n.data.trim())) {
          const s = document.createElement("span"); s.style.all = "unset"; n.replaceWith(s); s.append(n);
          window.batteryOwn.push([s, null]); window.batteryBack.push(() => s.replaceWith(n));
        }
      }
    }
    const set = (e, name, value) => e.style.setProperty(name, value, "important");
    for (const [e, fill] of window.batteryOwn) {
      if (how === "gone") set(e, fill === null ? "-webkit-text-fill-color" : "fill", "transparent");
      else if (fill === null) { e.style.removeProperty("-webkit-text-fill-color"); set(e, "-webkit-text-stroke", "3px currentcolor"); }
      else { set(e, "fill", fill); set(e, "stroke", fill); set(e, "stroke-width", 3 / Math.abs(e.getScreenCTM().d) + "px"); }
    }
  }, [targets, numbers, how]);
  const read = (pictures, places) => helper.evaluate(async ([pictures, places]) => {
    const [asIs, without, fat, again] = await Promise.all(pictures.map(async p => {
      const image = await createImageBitmap(await (await fetch("data:image/png;base64," + p)).blob()), c = new OffscreenCanvas(image.width, image.height).getContext("2d", { willReadFrequently: true });
      c.drawImage(image, 0, 0); return c;
    }));
    const part = v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4;
    const light = c => .2126 * part(c[0]) + .7152 * part(c[1]) + .0722 * part(c[2]), hex = c => "#" + [...c].map(v => v.toString(16).padStart(2, "0")).join("");
    const ratio = (a, b) => { const [x, y] = [light(a), light(b)]; return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
    return places.map(({ n, need, boxes }) => {
      const points = [];
      for (const b of boxes) {
        const x = Math.floor(b[0]), y = Math.floor(b[1]), at = [x, y, Math.max(1, Math.ceil(b[2]) - x), Math.max(1, Math.ceil(b[3]) - y)];
        const [A, B, F, Z] = [asIs, without, fat, again].map(c => c.getImageData(...at).data);
        for (let i = 0; i < A.length; i += 4) {
          if (A[i] !== Z[i] || A[i + 1] !== Z[i + 1] || A[i + 2] !== Z[i + 2]) return { n, still: false };
          // A point is inside a letter when the text gave it at least half of its colour, however near that colour is to what is under.
          const far = X => Math.abs(X[i] - B[i]) + Math.abs(X[i + 1] - B[i + 1]) + Math.abs(X[i + 2] - B[i + 2]);
          if (far(A) > 3 && far(A) >= far(F) / 2) points.push({ r: ratio(F.slice(i, i + 3), B.slice(i, i + 3)), text: F.slice(i, i + 3), under: B.slice(i, i + 3) });
        }
      }
      if (points.length < 4) return { n, still: true, ratio: null };
      const worst = points.sort((a, b) => a.r - b.r)[Math.floor(points.length / 20)];
      return { n, still: true, need, ratio: Math.floor(worst.r * 100) / 100, text: hex(worst.text), under: hex(worst.under) };
    });
  }, [pictures, places]);
  try {
    const tries = targets.map(() => 0);
    for (let left = targets.map((_, n) => n); left.length;) {
      const first = left[0], spot = await place(left);
      if (!spot) { left.shift(); continue; }
      const found = spot.places, numbers = found.map(p => p.n), pictures = [await shot(spot.clip)];
      for (const how of ["gone", "fat", "back"]) { await dress(numbers, how); pictures.push(await shot(spot.clip)); }
      const done = new Set();
      for (const { n, still: quiet, ...answer } of await read(pictures, found)) if (quiet && answer.ratio !== null) { Object.assign(answers[n], answer); done.add(n); } else if (n === first && (quiet || ++tries[n] === 5)) done.add(n);
      left = left.filter(n => !done.has(n));   // what stood behind something else is tried again where it is itself in the middle
      if (left[0] === first && !found.some(p => p.n === first)) left.shift();
    }
  } finally { await still.evaluate(e => e.remove()); await helper.close(); }
  return answers;
}

async function measure(context, address, route, at, axe) {
  const page = await open(context, address, at);
  try {
    const faults = [];
    const failed = await page.evaluate(() => { const e = document.querySelector("#view [role=alert], .xfail"); return e && e.textContent; });
    if (failed) faults.push({ check: "view", text: "the view could not be made: " + failed.slice(0, 120) });
    // What the header folds away on a narrow screen is opened, so that it is walked too.
    await page.evaluate(() => { for (const e of document.querySelectorAll("header details:not([open]) > summary, header [aria-expanded=false]")) if (e.checkVisibility()) e.click(); });
    const { faults: caught, stops } = await walk(page, route);
    faults.push(...caught);
    await page.evaluate(() => { document.activeElement.blur(); for (const d of document.querySelectorAll("details")) d.open = true; });
    await page.waitForTimeout(100);
    faults.push(...await page.evaluate(() => window.battery.look()));
    const window_ = page.viewportSize();
    if (window_.width === NARROWEST) {
      await page.setViewportSize({ width: REFLOW, height: window_.height });
      await page.waitForTimeout(100);
      const wide = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      if (wide > 1) faults.push({ check: "width", text: `at ${REFLOW} px the page is ${wide} px wider than the window` });
      await page.setViewportSize(window_);
      await page.waitForTimeout(100);
    }
    for (const origin of page.outside) faults.push({ check: "requests", text: "the page asks another host: " + origin });
    let looked = null;
    if (axe) {
      await page.evaluate(axe);
      looked = await page.evaluate(async rules => {
        const r = await window.axe.run(document, { runOnly: { type: "tag", values: rules }, resultTypes: ["violations", "incomplete"] });
        const brief = list => list.map(v => ({ rule: v.id, help: v.help, places: v.nodes.length, first: v.nodes.slice(0, 5).map(n => n.target.join(" ") + ": " + n.html.slice(0, 160) + " | " + (n.any.concat(n.all, n.none)[0] || { message: "" }).message) }));
        const open = r.incomplete.filter(v => v.id === "color-contrast").flatMap(v => v.nodes);
        return { violations: brief(r.violations), toLookAt: brief(r.incomplete), open: open.map(n => ({ target: n.target.join(" "), html: n.html.slice(0, 160), why: ((n.any[0] || {}).data || {}).messageKey })) };
      }, RULES);
      const { open: undecided, ...rest } = looked;
      const measured = (await contrast(page, undecided.map(o => o.target))).map((m, i) => ({ ...undecided[i], ...m }));
      looked = { ...rest, measured };
      for (const m of measured) if (m.ratio !== null && m.ratio < m.need) faults.push({ check: "contrast", text: `${m.ratio}:1, needs ${m.need}:1: ${m.target}: ${m.html} | ${m.text} on ${m.under}` });
    }
    // The order of the headings is one of axe's best practices and not of WCAG's rules, so it is asked for by name, on every persona page (issue #1061).
    if (axe && route.name === "for") for (const key of PERSONAS) {
      await page.goto(address + "/#for/" + key);
      await page.waitForFunction(() => document.querySelector("#view h1") && ![...document.querySelectorAll("#view [role=status]")].some(e => e.textContent.startsWith("Henter …")), null, { timeout: 30000 });
      await page.evaluate(axe);
      const skipped = await page.evaluate(async () => { for (const d of document.querySelectorAll("#view details")) d.open = true;
        return (await window.axe.run(document, { runOnly: { type: "rule", values: ["heading-order"] } })).violations.flatMap(v => v.nodes.map(n => n.html.slice(0, 120))); });
      if (skipped.length) faults.push({ check: "heading-order", text: `#for/${key}: ${skipped.length} headings skip a level, the first ${skipped[0]}` });
    }
    return { at, stops, faults, axe: looked };
  } finally { await page.close(); }
}

// What a person still has to look at: all that axe left open, less the texts measured from the picture.
const toLookAt = r => places(r.axe.toLookAt) - r.axe.measured.filter(m => m.ratio !== null).length;
const places = list => list.reduce((n, v) => n + v.places, 0);
export function line(r) {
  const head = `${r.route} ${r.width}px ${r.theme}: `;
  if (r.not_measured) return head + "NOT MEASURED, " + r.not_measured;
  return head + (r.faults.length || (r.axe && r.axe.violations.length) ? "FAULTS" : "ok") + `, ${r.stops} stops, own checks ${r.faults.length}, `
    + (r.axe ? `axe ${places(r.axe.violations)}, left open by axe ${places(r.axe.toLookAt)}, to look at ${toLookAt(r)}` : "axe not run");
}

async function main(argv) {
  const options = {}, rest = [];
  for (let i = 0; i < argv.length; i++) if (argv[i].startsWith("--")) options[argv[i].slice(2)] = argv[++i]; else rest.push(argv[i]);
  const unknown = Object.keys(options).filter(k => !["axe", "page", "only", "json", "log"].includes(k) || !options[k]);
  const names = options.only ? options.only.split(",") : ROUTES.map(r => r.name);
  const strange = names.filter(n => !ROUTES.some(r => r.name === n));
  if (rest.length !== 1 || unknown.length || strange.length) {
    console.error("node scripts/accessibility_check.mjs ADDRESS [--axe FILE] [--page DIR] [--only a,b] [--json FILE] [--log FILE]" + (unknown.length ? "\nnot known, or without a value: " + unknown.join(", ") : "") + (strange.length ? "\nno such route: " + strange.join(", ") : ""));
    return 2;
  }
  const address = rest[0].replace(/\/+$/, ""), wanted = ROUTES.filter(r => names.includes(r.name));
  const axe = options.axe ? readFileSync(options.axe, "utf8") : null;
  const { chromium } = createRequire(import.meta.url)("playwright");
  const proxy = process.env.HTTPS_PROXY && !/^https?:\/\/(localhost|127\.)/.test(address) ? { server: process.env.HTTPS_PROXY } : undefined;
  const browser = await chromium.launch({ proxy, ...(process.env.CHROME ? { executablePath: process.env.CHROME } : {}) });
  const results = [];
  let axeVersion = null, build = null;
  try {
    const context = async ({ width, theme }) => {
      const c = await browser.newContext({ viewport: { width, height: HEIGHT[width] }, colorScheme: theme, reducedMotion: "reduce", locale: "nb-NO" });
      await c.route(url => /^https?:$/.test(url.protocol) && url.origin !== new URL(address).origin, r => r.abort());
      if (options.page) await pageOver(c, address, options.page);
      return c;
    };
    const finder = await context(MODES[0]);
    const found = await addresses(finder, address, wanted);
    const page = await open(finder, address, "");
    build = await page.evaluate(() => fetch("data/build.json").then(r => r.json()).then(b => b.build.id, () => null), null).catch(() => null);
    if (axe) { await page.evaluate(axe); axeVersion = await page.evaluate(() => window.axe.version); }
    await finder.close();
    const contexts = await Promise.all(MODES.map(context));   // each way of looking has a browser context of its own
    const jobs = wanted.flatMap(route => MODES.map((mode, i) => ({ route, mode, c: contexts[i] })));
    await Promise.all(Array.from({ length: Math.max(2, Math.min(8, 2 * cpus().length)) }, async () => {
      for (let job = jobs.shift(); job; job = jobs.shift()) {
        const { route, mode, c } = job, about = { route: route.name, ...mode }, at = found.get(route.name);
        let r;
        if (at === undefined) r = { ...about, not_measured: `no link to one was found on the route "${route.from}"` };
        else try { r = { ...about, ...await measure(c, address, route, at, axe) }; } catch (error) { r = { ...about, at, not_measured: String(error.message).split("\n")[0] }; }
        results.push(r);
        console.log(line(r));
        for (const f of r.faults || []) console.log("    " + f.check + ": " + f.text);
        for (const v of r.axe ? r.axe.violations : []) console.log(`    axe ${v.rule}: ${v.help}, ${v.places} places, the first ${v.first[0]}`);
      }
    }));
  } finally { await browser.close(); }
  const order = r => ROUTES.findIndex(x => x.name === r.route) * 10 + MODES.findIndex(m => m.width === r.width && m.theme === r.theme);
  results.sort((a, b) => order(a) - order(b));
  const bad = results.filter(r => r.not_measured || r.faults.length || (r.axe && r.axe.violations.length));
  const run = { when: new Date().toISOString(), address, page: options.page ? "own page" : "as served", build, axe: axeVersion, rules: axe ? RULES : [] };
  if (options.json) writeFileSync(options.json, JSON.stringify({ ...run, results }, null, 1) + "\n");
  if (options.log) appendFileSync(options.log, JSON.stringify({ ...run, counts: Object.fromEntries(results.map(r => [`${r.route}/${r.width}/${r.theme}`,
    r.not_measured ? null : { own: r.faults.length, axe: r.axe && places(r.axe.violations), left_open_by_axe: r.axe && places(r.axe.toLookAt), to_look_at: r.axe && toLookAt(r) }])) }) + "\n");
  const sum = of => results.reduce((n, r) => n + (r.axe ? of(r) : 0), 0);
  console.log(`${results.length} views measured on ${wanted.length} routes, ${bad.length} with faults or not measured; ${axe ? `axe-core ${axeVersion} left ${sum(r => places(r.axe.toLookAt))} places open, ${sum(r => toLookAt(r))} of them to look at` : "axe was not run"}`);
  return bad.length ? 1 : 0;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  // An address that cannot be opened, or a file that is not there, is said in one line. It is never a pass.
  process.exitCode = await main(process.argv.slice(2)).catch(error => { console.error("NOT MEASURED: " + String(error.message).split("\n")[0]); return 1; });
}
