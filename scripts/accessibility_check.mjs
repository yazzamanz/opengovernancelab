#!/usr/bin/env node
// An accessibility battery over every route of the portal, in a real browser (issue #257, failure mode F-15).
//
//   node scripts/accessibility_check.mjs ADDRESS [--axe axe.min.js] [--page DIR] [--only a,b] [--json FILE] [--log FILE]
//
// ADDRESS is where the portal is served: the live site, a preview, or an export served from a desk.
// --axe   axe-core's own file. It is no dependency of this project: fetch it where the battery is run
//         (package/axe.min.js in the package https://registry.npmjs.org/axe-core, licence MPL-2.0) and name it here.
//         Without it axe is not run, and every line says so.
// --page  a folder with index.html and reader.js to use in place of the ones at ADDRESS, over the data at ADDRESS:
//         a change to the page alone is then measured on the full data without a build.
// --only  measure these routes only, by the names below.
// --json  write everything that was found. --log appends one line with the counts per route, to follow them over time.
//
// Each route is opened at 1920, 2560 and 375 px, by day and by night. On each one:
//   keyboard  Tab from the top of the page to its end: every visible control is reached, the search and "Vis som" among
//             them, each shows that it has focus, is inside the window then and is not covered by something else (a header
//             that stays at the top), and the keyboard is never caught.
//   tables    every table has header cells, and every header cell has scope.
//   pictures  every image and every drawing has a text or is hidden from a screen reader.
//   page      lang is nb, one h1, and nothing makes the page wider than the window.
//   requests  the page asks no other host than ADDRESS for anything; such a request is stopped and is a fault.
//   axe       axe-core's rules for WCAG 2.1 A and AA, contrast among them, with what is folded together opened first.
// The browser asks for less motion, so that nothing moves while it is measured.
// What axe cannot decide by itself is counted apart ("to look at") and is no fault: a person has to look.
//
// Exits 1 when there is a fault or a route could not be measured, 2 when it is called wrongly. Playwright is needed where
// the battery is run (NODE_PATH may name it). It only reads: no form is sent. A program finds a part of the faults only,
// so a clean run is not a statement that the portal meets WCAG.
import { createRequire } from "node:module";
import { appendFileSync, existsSync, readFileSync, writeFileSync } from "node:fs";
import { cpus } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

// Every address the page knows (tests/test_accessibility_check.py holds this list to the router). `from` names the route
// whose first link is followed, so that no id is written here and any build can be measured. `kind` is what the link leads
// to when that is not the route itself; the id in it is then used under the route's own address.
export const ROUTES = [
  { name: "front", at: "" },
  { name: "lover", at: "lover" },
  { name: "search", at: "search/section/barnehage*" },
  { name: "section", from: "search" },
  { name: "document", from: "section" },
  { name: "eu-act", from: "front" },
  { name: "changes", at: "changes" },
  { name: "changed-sections", at: "changed-sections/service-types" },
  { name: "changed-doc", from: "changed-sections", kind: "document" },
  { name: "screening", at: "screening/regulations_under" },
  { name: "screening-law", at: "screening-law/regulations_under" },
  { name: "screening-forskrift", at: "screening-forskrift/regulations_under" },
  { name: "screening-doc", from: "screening" },
  { name: "service-types", at: "service-types" },
  { name: "service-type", from: "service-types" },
  { name: "catalogue", at: "catalogue" },
  { name: "kostra-functions", at: "kostra-functions" },
  { name: "service-areas", at: "service-areas" },
  { name: "service-area", from: "service-areas" },
  { name: "service-area-kommune", from: "service-area" },
  { name: "kommune", at: "kommune" },
  { name: "kommune-chosen", at: "kommune/0301" },
  { name: "krav", from: "kommune-chosen" },
  { name: "duties", at: "duties" },
  { name: "duties-forskrift", at: "duties/forskrift" },
  { name: "duties-doc", from: "duties" },
  { name: "supervision", at: "supervision" },
  { name: "law-decisions", at: "law-decisions" },
  { name: "law-decision", from: "law-decisions" },
  { name: "forms", at: "forms" },
  { name: "forms-outside", at: "forms-outside" },
  { name: "form", from: "forms" },
  { name: "lab", at: "lab" },
  { name: "lab-chosen", from: "lab", address: "lab", kind: "lab" },
  { name: "utforsk", at: "utforsk", over: true },   // lies over the whole page, so the header's controls are out of reach
  { name: "assistant", at: "assistant" },
  { name: "om-dataene", at: "om-dataene" },
  { name: "tilgjengelighet", at: "tilgjengelighet" },
  { name: "bidra", at: "bidra" },
  { name: "feedback", at: "feedback" },
];
export const MODES = [1920, 2560, 375].flatMap(width => ["light", "dark"].map(theme => ({ width, theme })));
const RULES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"];
const HEIGHT = { 1920: 1080, 2560: 1440, 375: 812 };
const MOST_STOPS = 3000;

// ---- run in the page ------------------------------------------------------------------------------------------
function inPage() {
  const name = e => (e.tagName.toLowerCase() + (e.id ? "#" + e.id : "") + " «" + (e.getAttribute("aria-label") || e.textContent || e.getAttribute("name") || "").replace(/\s+/g, " ").trim().slice(0, 60) + "»");
  const seen = e => e.checkVisibility({ visibilityProperty: true, contentVisibilityAuto: true });
  const drawn = e => { const s = getComputedStyle(e); return { outline: s.outlineStyle !== "none" && parseFloat(s.outlineWidth) >= 1 && !/^rgba\(.*, 0\)$|^transparent$/.test(s.outlineColor), shadow: s.boxShadow }; };
  // Whether something else lies over the whole of an element: of five points in each of its boxes, none in the window reaches it.
  // What lies around it or in it, or its own label, does not cover it.
  const covered = e => {
    if (getComputedStyle(e).pointerEvents === "none") return false;
    const points = [...e.getClientRects()].flatMap(r => [[.5, .5], [.1, .2], [.9, .2], [.1, .8], [.9, .8]].map(([x, y]) => [r.left + r.width * x, r.top + r.height * y]))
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
      const skipped = [...document.querySelectorAll("a[href], button, input, select, textarea, summary")].filter(e => e.tabIndex < 0 && !e.disabled && e.type !== "hidden" && !e.closest("[inert], [aria-hidden=true]") && seen(e));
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
    for (const [what, selector] of [["the search field", "[role=search] input"], ["«Vis som»", "#vis-som"]]) {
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
    const href = await page.evaluate(kind => { const a = document.querySelector(`main a[href^="#${kind}/"]`); return a && a.getAttribute("href").slice(1); }, route.kind || route.name);
    await page.close();
    return href ? (route.address || route.name) + href.slice(href.indexOf("/")) : undefined;
  };
  return new Map(await Promise.all(wanted.map(async r => [r.name, await of(r.name)])));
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
    for (const origin of page.outside) faults.push({ check: "requests", text: "the page asks another host: " + origin });
    let looked = null;
    if (axe) {
      await page.evaluate(axe);
      looked = await page.evaluate(async rules => {
        const r = await window.axe.run(document, { runOnly: { type: "tag", values: rules }, resultTypes: ["violations", "incomplete"] });
        const brief = list => list.map(v => ({ rule: v.id, help: v.help, places: v.nodes.length, first: v.nodes.slice(0, 5).map(n => n.target.join(" ") + ": " + n.html.slice(0, 160) + " | " + (n.any.concat(n.all, n.none)[0] || { message: "" }).message) }));
        return { violations: brief(r.violations), toLookAt: brief(r.incomplete) };
      }, RULES);
    }
    return { at, stops, faults, axe: looked };
  } finally { await page.close(); }
}

const places = list => list.reduce((n, v) => n + v.places, 0);
export function line(r) {
  const head = `${r.route} ${r.width}px ${r.theme}: `;
  if (r.not_measured) return head + "NOT MEASURED, " + r.not_measured;
  return head + (r.faults.length || (r.axe && r.axe.violations.length) ? "FAULTS" : "ok") + `, ${r.stops} stops, own checks ${r.faults.length}, `
    + (r.axe ? `axe ${places(r.axe.violations)}, to look at ${places(r.axe.toLookAt)}` : "axe not run");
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
      if (options.page) for (const [url, file] of [["/", "index.html"], ["/reader.js", "reader.js"]]) {
        if (existsSync(join(options.page, file))) await c.route(address + url, r => r.fulfill({ path: join(options.page, file) }));
      }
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
    r.not_measured ? null : { own: r.faults.length, axe: r.axe && places(r.axe.violations), to_look_at: r.axe && places(r.axe.toLookAt) }])) }) + "\n");
  console.log(`${results.length} views measured on ${wanted.length} routes, ${bad.length} with faults or not measured; ${axe ? "axe-core " + axeVersion : "axe was not run"}`);
  return bad.length ? 1 : 0;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  // An address that cannot be opened, or a file that is not there, is said in one line. It is never a pass.
  process.exitCode = await main(process.argv.slice(2)).catch(error => { console.error("NOT MEASURED: " + String(error.message).split("\n")[0]); return 1; });
}
