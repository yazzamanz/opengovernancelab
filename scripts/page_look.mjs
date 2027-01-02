#!/usr/bin/env node
// One page of the portal, looked at before anyone reads what a reader wrote about it (docs/design/2026-12-26-triage-of-reports.md).
//
//   node scripts/page_look.mjs ADDRESS HASH [--out DIR]
//
// ADDRESS is where the portal is served. HASH is the view, such as "#kommune/4032", "tvilling/#" for the front page or "demo/NAME/#"; the caller has checked its
// shape (scripts/triage_reports.py). The view is opened at 375 and 1440 px, and what a program can see is printed as JSON:
//
//   known     false where the portal says it has no such page
//   faults    errors in the page's own code, its own files that did not come, a page wider than the window, no or several h1,
//             and words that only a program writes ("undefined", "NaN", "[object Object]")
//   seconds, words, height, links     how long it took, and how much a reader meets
//
// --out also writes a picture of each width there. Nothing is sent: every request that is not a plain read, and every request to another
// host, is stopped. A program sees a small part of what is wrong; the agent that inspects the page does the rest.
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";
import { join } from "node:path";

const [address, hash = "#", ...rest] = process.argv.slice(2), at = rest.indexOf("--out"), out = at < 0 ? null : rest[at + 1];
if (!address || !/^https?:\/\//.test(address) || !/^(tvilling\/(en\/)?|demo\/[a-z0-9-]+\/)?#/.test(hash) || (at >= 0 && !out)) { console.error("node scripts/page_look.mjs ADDRESS HASH [--out DIR]"); process.exit(2); }
const base = new URL(address), { chromium } = createRequire(import.meta.url)("playwright"), browser = await chromium.launch();
if (out) mkdirSync(out, { recursive: true });

async function look(width) {
  const page = await (await browser.newContext({ viewport: { width, height: 900 }, reducedMotion: "reduce", locale: "nb-NO" })).newPage(), faults = [];
  await page.route("**/*", route => {
    const request = route.request(), url = new URL(request.url());
    if (url.host === base.host && ["GET", "HEAD"].includes(request.method())) return route.continue();
    if (!/^(data|blob):$/.test(url.protocol)) faults.push("asks for " + request.method() + " " + url.host + url.pathname);
    return route.abort();
  });
  page.on("pageerror", error => faults.push("error in the page's code: " + String(error.message).slice(0, 200)));
  page.on("response", r => { if (r.status() >= 400 && r.request().method() === "GET") faults.push(r.status() + " for " + new URL(r.url()).pathname); });
  const began = Date.now();
  await page.goto(base.href + hash);
  const shown = await page.waitForFunction(() => { const v = document.getElementById("view"), o = document.getElementById("xp"); return (!v && document.body.innerText.trim().length > 200) || (o && o.innerText.length > 50) || (v && v.childElementCount && !/^\s*Henter …/.test(v.innerText)); }, null, { timeout: 30000 }).then(() => true, () => false);
  const seconds = (Date.now() - began) / 1000;
  await page.waitForTimeout(1000);
  const seen = await page.evaluate(() => {
    const view = document.getElementById("xp") || document.getElementById("view") || document.body, text = view.innerText,   // Utforsk lies over the page; the front page and the demos have no #view
      alert = view.querySelector("[role=alert]"), h1 = [...view.querySelectorAll("h1")];
    return { title: document.title, h1: h1.map(h => h.textContent.trim()), alert: alert ? alert.textContent.trim().slice(0, 200) : null, words: text.split(/\s+/).filter(Boolean).length,
      height: document.documentElement.scrollHeight, wide: document.documentElement.scrollWidth - innerWidth, links: view.querySelectorAll("a[href]").length,
      odd: [...new Set(text.match(/\b(undefined|NaN)\b|\[object Object\]/g) || [])] };
  });
  if (!shown) faults.push("nothing was shown in 30 seconds");
  if (seen.wide > 0) faults.push(`the page is ${seen.wide} px wider than the window`);
  if (seen.h1.length !== 1 && !hash.startsWith("#utforsk")) faults.push(`${seen.h1.length} h1`);
  for (const word of seen.odd) faults.push(`the text has "${word}"`);
  if (out) await page.screenshot({ path: join(out, width + ".png"), fullPage: seen.height < 15000 });
  await page.context().close();
  return { width, seconds, faults: [...new Set(faults)], ...seen };
}
try {
  const widths = await Promise.all([375, 1440].map(look));
  const known = !widths.some(w => /^(Det gikk ikke|Vi fant ikke)/.test(w.h1[0] || ""));
  console.log(JSON.stringify({ hash, known, widths }, null, 1));
} finally { await browser.close(); }
