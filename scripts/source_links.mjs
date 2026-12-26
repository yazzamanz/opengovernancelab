#!/usr/bin/env node
// Can a reader open the source? A battery over every route of the portal, in a real browser (the owner's order, 22 Dec 2026:
// issue #435: "ensure that all sources are always in the view and can easily be opened", as a part of every check of the interface).
//
//   node scripts/source_links.mjs ADDRESS [--page DIR] [--only a,b] [--links FILE] [--status FILE] [--json FILE]
//
// ADDRESS is where the portal is served: the live site, a preview, or an export served from a desk.
// --page    a folder with index.html and reader.js to use in place of the ones at ADDRESS, over the data at ADDRESS.
// --only    these routes only, by the names in accessibility_check.mjs, whose list of routes is used here too.
// --links   write every outside link that was seen, as {address: [where]}: the input of a link checker (issue #424).
// --status  what a link checker found, one JSON object per line with "url" and "verdict" (ok, dead, moved_home, error, refused,
//           skipped). A link the page shows as working that was dead or moved_home is a fault; one that was not opened is counted.
//
// On each route:
//   named     the sources of the view stand under its heading, and each is a link.
//   itself    a page about one law, regulation, section, form, decision or EU act has a link to that very thing, not only to
//             the publisher's front page. In Utforsk every window over a change, and the details of one law, one regulation and one guidance document, are opened.
//   visible   that link is drawn and not folded away.
//   address   a link to a law or regulation at Lovdata (ELI) is the one the build holds for that document. It is compared with
//             the build's own file, since lovdata.no is never asked by a program (AGENTS.md rule 2).
//   window    every link out of the portal, also in the header and the footer, opens in a window of its own, and no link inside it does (issue #710).
//   way       in Utforsk, the way from a window to the document's own page here leads to a page that opens.
//
// This program asks no other host than ADDRESS for anything: whether an outside page answers is the link checker's to find, and is
// read from --status. Without it the last line says that no outside link was opened. Exits 1 when there is a fault or a route could
// not be looked at, 2 when it is called wrongly. Playwright is needed where it is run (NODE_PATH may name it).
import { createRequire } from "node:module";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { ROUTES } from "./accessibility_check.mjs";

const LOVDATA = /^https:\/\/lovdata\.no\/(eli|dokument|lov|forskrift)\//;
// The pages about one thing, and what a link to that very thing looks like.
export const ITSELF = {
  section: LOVDATA, document: LOVDATA, "changed-doc": LOVDATA, "screening-doc": LOVDATA, "duties-doc": LOVDATA,
  "eu-act": /^https:\/\/eur-lex\.europa\.eu\//, "law-decision": /^https:\/\/www\.stortinget\.no\//, form: /^https:\/\/(?!data\.brreg\.no\/oppgaveregisteret\/oppslag\/$)/,
  "kor-duty": /^https:\/\/data\.brreg\.no\/kommunalt-rapporteringsregister\/oppslag\/rapporteringsplikter\/./,
};
// The pages that show nothing from a source, each with the reason. A new route is looked at unless it gets a line here.
export const NO_SOURCE = {
  assistant: "how to use an assistant; no data", tilgjengelighet: "the project's own measurement", personvern: "what is kept about the reader; no data", bidra: "how to contribute; no data",
  "om-prosjektet": "who made it and why; no data",
  "slik-er-det-bygget": "how the portal is built and why; its own measurements, no data",
  lesertall: "the site's own counts of page views",
};

export const documentOf = href => { const m = /^https:\/\/lovdata\.no\/eli\/(lov|forskrift)\/(\d{4})\/(\d{2})\/(\d{2})\/(\d+)$/.exec(href); return m ? `${m[1] === "lov" ? "law" : "forskrift"}-${m[2]}-${m[3]}-${m[4]}-${Number(m[5])}` : null; };

// Run in the page: the links of a part of it, with whether each is drawn. The box "Ta med videre" is no part of the view.
const linksIn = root => [...((document.querySelector(root) || document.createElement("i")).querySelectorAll("a[href]"))].filter(a => !a.closest(".takeaway")).map(a => ({
  href: a.getAttribute("href"), words: a.textContent.replace(/\s+/g, " ").trim(), named: !!a.closest(".sources"),
  drawn: a.checkVisibility({ visibilityProperty: true, contentVisibilityAuto: true }) && a.getClientRects().length > 0 }));

// Run in the page: the links that open the wrong way, wherever on the page they stand.
const wrongWindow = () => [...document.querySelectorAll("a[href]")].filter(a => /^https?:$/.test(a.protocol) && (a.host !== location.host) !== (a.target === "_blank")).map(a => a.getAttribute("href"));

async function open(context, address, at) {
  const page = await context.newPage();
  await page.goto(address + "/" + (at ? "#" + at : ""), { waitUntil: "networkidle", timeout: 60000 });
  await page.waitForFunction(() => document.querySelector("#xp-app") || (document.querySelector("#view h1") && ![...document.querySelectorAll("#view [role=status]")].some(e => e.textContent.startsWith("Henter …"))), null, { timeout: 30000 });
  const failed = await page.evaluate(() => { const e = document.querySelector("#view > .error[role=alert]"); return e && e.textContent; });
  if (failed) { await page.close(); throw new Error("the view could not be made: " + failed.slice(0, 120)); }
  return page;
}

// Utforsk has its sources in windows and in the details beside the pyramid, so each is opened as a reader would.
async function utforsk(page, windows) {
  const seen = [];
  const take = async (where, root, elsewhere = false) => { await windows(", in " + where); seen.push({ where, elsewhere, links: await page.evaluate(linksIn, root), text: await page.evaluate(r => document.querySelector(r).textContent.replace(/\s+/g, " ").trim().slice(0, 80), root) }); };
  // The strip holds each change twice, so that it can run round.
  const changes = await page.evaluate(() => [...new Set([...document.querySelectorAll("#xp [data-news]")].map(b => Number(b.dataset.news)))]);
  for (const i of changes) {
    await page.evaluate(n => document.querySelector(`#xp [data-news="${n}"]`).click(), i);
    await take("the window over change " + (i + 1), "#xp-modal .dlg");
    await page.evaluate(() => document.querySelector("#xp-mclose").click());
  }
  // One item of each type that has a source outside the project, by the way a reader has to it: the table, the type, the first name.
  // A service is the project's own draft, whose sources are the sections it is read from.
  for (const type of ["Lov", "Forskrift", "Veiledning"]) {
    await page.evaluate(() => { location.hash = "utforsk/tabell"; });
    await page.waitForSelector("#xp-ttype", { state: "visible", timeout: 30000 });
    if (!await page.evaluate(t => { const s = document.querySelector("#xp-ttype"); if (![...s.options].some(o => o.value === t)) return false; s.value = t; s.dispatchEvent(new Event("change", { bubbles: true })); return true; }, type)) continue;
    await page.evaluate(() => document.querySelector("#xp-table [data-go]").click());
    await page.waitForSelector("#xp-pback", { state: "visible", timeout: 30000 });
    await take("the details of a «" + type + "»", "#xp-ppanel", type === "Veiledning");
  }
  return seen;
}

async function look(context, address, route, at, eli) {
  const page = await open(context, address, at), faults = [], links = [];
  try {
    const windows = async where => { for (const href of new Set(await page.evaluate(wrongWindow))) { const fault = `window: ${href} ${/^https?:/.test(href) ? "takes the reader away from the portal" : "stays in the portal, and opens a new window"}`; if (!faults.some(f => f.startsWith(fault))) faults.push(fault + where); } };
    await windows("");
    const isOutside = l => /^https?:/.test(l.href), itself = ITSELF[route.name];
    const correct = async l => { const name = documentOf(l.href); if (!name) return; const held = await eli(name); if (held !== l.href) faults.push(`address: ${l.href} is not the address the build holds for the document (${held || "the document is not in the build"})`); };
    if (route.name === "utforsk") {
      const whole = (await page.evaluate(linksIn, "#xp-pyramid")).filter(isOutside);
      if (!whole.some(l => l.named && l.drawn)) faults.push("named: no source with a link beside the pyramid");
      links.push(...whole);
      const seen = await utforsk(page, windows), ways = new Set();
      if (!seen.length) faults.push("itself: no change and no point could be opened");
      for (const s of seen) {
        if (s.elsewhere) {   // guidance is published by many, so any link out of the portal is the way to it
          if (!s.links.some(l => isOutside(l) && l.drawn)) faults.push(`itself: ${s.where} has no link to where it is published («${s.text}»)`);
          links.push(...s.links.filter(isOutside));
          continue;
        }
        const out = s.links.filter(l => documentOf(l.href));
        if (!out.length) faults.push(`itself: ${s.where} has no link to the document at Lovdata («${s.text}»)`);
        else if (!out.some(l => l.drawn)) faults.push(`visible: ${s.where} has the link, but folded away`);
        const way = s.links.find(l => /^#(document|section)\//.test(l.href));
        if (way) ways.add(way.href.slice(1)); else faults.push(`way: ${s.where} has no way to the document's page here`);
        for (const l of new Map(out.map(l => [l.href, l])).values()) await correct(l);
        links.push(...s.links.filter(isOutside));
      }
      for (const way of [...ways].slice(0, 3)) await open(context, address, way).then(p => p.close(), error => faults.push(`way: #${way} did not open: ${error.message.split("\n")[0]}`));
    } else {
      links.push(...(await page.evaluate(linksIn, route.name === "utforsk-tabell" ? "#xp-table" : "#view")).filter(isOutside));
      if (!links.some(l => l.named && l.drawn)) faults.push("named: no source with a link under the heading");
      const own = itself ? links.filter(l => !l.named && itself.test(l.href)) : [];
      if (itself && !own.length) faults.push("itself: no link to the very thing the page is about");
      else if (itself && !own.some(l => l.drawn)) faults.push("visible: the link to the thing itself is folded away");
      for (const l of new Map(links.map(l => [l.href, l])).values()) await correct(l);
    }
    // The footer names the sources again, with links of its own. They are handed on and judged by --status, and are no part of the view.
    links.push(...(await page.evaluate(linksIn, "#foot")).filter(isOutside));
  } finally { await page.close(); }
  return { faults, links };
}

async function main(argv) {
  const options = {}, rest = [];
  for (let i = 0; i < argv.length; i++) if (argv[i].startsWith("--")) options[argv[i].slice(2)] = argv[++i]; else rest.push(argv[i]);
  const names = options.only ? options.only.split(",") : ROUTES.map(r => r.name), strange = names.filter(n => !ROUTES.some(r => r.name === n));
  const unknown = Object.keys(options).filter(k => !["page", "only", "links", "status", "json"].includes(k) || !options[k]);
  if (rest.length !== 1 || unknown.length || strange.length) {
    console.error("node scripts/source_links.mjs ADDRESS [--page DIR] [--only a,b] [--links FILE] [--status FILE] [--json FILE]" + (unknown.length ? "\nnot known, or without a value: " + unknown.join(", ") : "") + (strange.length ? "\nno such route: " + strange.join(", ") : ""));
    return 2;
  }
  const address = rest[0].replace(/\/+$/, "");
  const status = options.status ? new Map(readFileSync(options.status, "utf8").split("\n").filter(Boolean).map(line => JSON.parse(line)).map(r => [r.url, r])) : null;
  const { chromium } = createRequire(import.meta.url)("playwright");
  const proxy = process.env.HTTPS_PROXY && !/^https?:\/\/(localhost|127\.)/.test(address) ? { server: process.env.HTTPS_PROXY } : undefined;
  const browser = await chromium.launch({ proxy, ...(process.env.CHROME ? { executablePath: process.env.CHROME } : {}) });
  const results = [], where = new Map();
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: "reduce", locale: "nb-NO" });
    await context.route(url => /^https?:$/.test(url.protocol) && url.origin !== new URL(address).origin, r => r.abort());
    if (options.page) for (const [url, file] of [["/", "index.html"], ["/reader.js", "reader.js"]]) {
      if (existsSync(join(options.page, file))) await context.route(address + url, r => r.fulfill({ path: join(options.page, file) }));
    }
    const held = new Map(), eli = name => { if (!held.has(name)) held.set(name, context.request.get(`${address}/data/doc/${name}.json`).then(async r => r.ok() ? (await r.json()).document.eli : null)); return held.get(name); };
    // The address of a route that is reached from another one is the first link of its kind there, as in the accessibility battery.
    const found = new Map(), find = route => {
      if (!found.has(route.name)) found.set(route.name, !route.from ? Promise.resolve(route.at) : find(ROUTES.find(r => r.name === route.from)).then(async from => {
        if (from === undefined) return undefined;
        const page = await open(context, address, from), href = await page.evaluate(kind => { const a = document.querySelector(`main a[href^="#${kind}/"]`); return a && a.getAttribute("href").slice(1); }, route.kind || route.name);
        await page.close();
        return href ? (route.address || route.name) + href.slice(href.indexOf("/")) : undefined;
      }));
      return found.get(route.name);
    };
    const jobs = ROUTES.filter(r => names.includes(r.name) && !(r.name in NO_SOURCE));
    await Promise.all(Array.from({ length: 4 }, async () => {
      for (let route = jobs.shift(); route; route = jobs.shift()) {
        let result;
        try {
          const at = await find(route);
          result = at === undefined ? { not_looked_at: `no link to one was found on the route "${route.from}"` } : { at, ...await look(context, address, route, at, eli) };
        } catch (error) { result = { not_looked_at: String(error.message).split("\n")[0] }; }
        for (const l of result.links || []) {
          if (!where.has(l.href)) where.set(l.href, new Set());
          where.get(l.href).add(route.name);
          const r = status && status.get(l.href);
          if (r && ["dead", "moved_home"].includes(r.verdict) && !result.faults.some(f => f.includes(l.href))) result.faults.push(`dead: ${l.href} is shown as a link, and was ${r.verdict} when it was last checked`);
        }
        results.push({ route: route.name, ...result });
        console.log(`${result.not_looked_at ? "NOT LOOKED AT" : result.faults.length ? "FAIL" : "ok"} ${route.name}${result.at ? " #" + result.at : ""}: ${result.not_looked_at || new Set(result.links.map(l => l.href)).size + " outside links"}`);
        for (const f of result.faults || []) console.log("     " + f);
      }
    }));
  } finally { await browser.close(); }
  if (options.links) writeFileSync(options.links, JSON.stringify(Object.fromEntries([...where].map(([href, routes]) => [href, [...routes]])), null, 1) + "\n");
  if (options.json) writeFileSync(options.json, JSON.stringify({ when: new Date().toISOString(), address, results }, null, 1) + "\n");
  const bad = results.filter(r => r.not_looked_at || r.faults.length), checked = status ? [...where.keys()].filter(h => (status.get(h) || {}).verdict === "ok").length : 0;
  console.log(`${results.length} routes looked at, ${bad.length} with faults or not looked at. ${where.size} different outside links; ` + (status ? `${checked} of them answered when a link checker last opened them.` : "none was opened (give --status to judge that)."));
  return bad.length ? 1 : 0;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) process.exitCode = await main(process.argv.slice(2)).catch(error => { console.error("NOT LOOKED AT: " + String(error.message).split("\n")[0]); return 1; });
