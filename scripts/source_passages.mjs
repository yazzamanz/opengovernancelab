#!/usr/bin/env node
// Do the sources still say what we quote? (issue #583)
//
//   node scripts/source_passages.mjs [DRAFTS] [--only TEXT]
//
// Reads the drafts (core/publish/drafts/model_drafts.jsonl) and opens each outside source a decision sheet quotes, once, in a
// real browser, since several budgets are drawn by a script. Every passage is looked for word for word; only spaces and line
// breaks may differ. A PDF is read with pdftotext, both as it lies and column by column. robots.txt is asked first and obeyed, and one page at a time is asked for
// per site, with a pause. A site that gives no answer is asked once more when the others are done. Run when a quote is written or
// renewed, and once a week by .github/workflows/source-passages.yml (issue #648); never by the build or the page.
// It says that the words stand there. It does not say that the fact beside them reads them right.
//
// Exits 1 when a passage is not found or none could be read at all, 2 when a source could not be read and nothing else is wrong. Playwright is needed (NODE_PATH may name it).
import { createRequire } from "node:module";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const AGENT = "opengovernancelab-linkcheck", PAUSE = 2000, SETTLE = 5000;
export const flat = text => text.replace(/\u00ad/g, "").replace(/\s+/g, " ").trim();
export const missing = (page, passages) => { const words = flat(page); return passages.filter(p => !words.includes(flat(p))); };
// Whether robots.txt lets us ask for a path: the longest rule that fits decides, and of two as long, the one that allows (RFC 9309).
export function allowed(robots, path, agent = AGENT) {
  const groups = []; let group = null, open = false;
  for (const line of robots.split(/\r?\n/)) {
    const m = /^\s*(user-agent|allow|disallow)\s*:\s*([^#]*)/i.exec(line); if (!m) continue;
    const key = m[1].toLowerCase(), value = m[2].trim();
    if (key === "user-agent") { if (!open) { groups.push(group = { agents: [], rules: [] }); open = true; } group.agents.push(value.toLowerCase()); }
    else if (group) { open = false; if (value) group.rules.push([key === "allow", value]); }
  }
  const own = groups.filter(g => g.agents.some(a => a !== "*" && agent.startsWith(a))), rules = (own.length ? own : groups.filter(g => g.agents.includes("*"))).flatMap(g => g.rules);
  const fits = rule => new RegExp("^" + rule.replace(/[.+?^${}()|[\]\\]/g, "\\$&").replace(/\*/g, ".*").replace(/\\\$$/, "$")).test(path);
  const hit = rules.filter(([, rule]) => fits(rule)).sort((a, b) => b[1].length - a[1].length || b[0] - a[0])[0];
  return hit ? hit[0] : true;
}
// Address -> the passages quoted from it, with the text and the fact each stands in. A summary for a role or a kommune names its pages apart, in `sources`.
// A fact from the law has no address here: the build looks its words up in the law's own text.
export function quotedIn(lines, only) {
  const sources = new Map(), KINDS = ["decision_sheet", "kommune_brief", "country_brief", "role_brief"];
  for (const sheet of lines.filter(l => l.trim()).map(l => JSON.parse(l)).filter(d => KINDS.includes(d.kind)))
    for (const [name, f] of Object.entries(sheet.facts)) {
      const url = f.url || ((sheet.sources || {})[f.source] || {}).url;
      if (url && (f.passages || []).length && (!only || url.includes(only))) sources.set(url, [...(sources.get(url) || []), ...f.passages.map(passage => ({ where: sheet.id + " " + name, passage }))]);
    }
  return sources;
}

export const verdict = (found, lost, unread) => lost || !found ? 1 : unread ? 2 : 0;
const CLOSED = "closed by robots.txt";

async function main(argv) {
  const at = argv.indexOf("--only"), only = at < 0 ? null : argv.splice(at, 2)[1];
  const file = argv[0] || fileURLToPath(new URL("../core/publish/drafts/model_drafts.jsonl", import.meta.url));
  const sources = quotedIn(readFileSync(file, "utf8").split("\n"), only);
  const browser = await createRequire(import.meta.url)("playwright").chromium.launch(), context = await browser.newContext({ userAgent: AGENT + "/1.0 (+https://github.com/yazzamanz/opengovernancelab)" });
  const lost = []; let found = 0;
  // Reads the addresses, the sites side by side, and gives those that could not be read, each with why.
  const read = async list => { const hosts = new Map(), unread = []; for (const u of list) hosts.set(new URL(u).host, [...(hosts.get(new URL(u).host) || []), u]);
  await Promise.all([...hosts].map(async ([host, addresses]) => {
    const asked = await context.request.get(`https://${host}/robots.txt`).catch(() => null), robots = asked && asked.ok() && !/<html/i.test((await asked.text()).slice(0, 500)) ? await asked.text() : "";
    for (const address of addresses) {
      const url = new URL(address), wanted = sources.get(address);
      try {
        if (!asked || asked.status() >= 500) throw new Error("robots.txt gave no answer");
        if (!allowed(robots, url.pathname + url.search)) throw new Error(CLOSED);
        await new Promise(r => setTimeout(r, PAUSE));
        const readPdf = async () => {
          const got = await context.request.get(address); if (!got.ok()) throw new Error("HTTP " + got.status());
          const pdf = await got.body(); if (pdf.subarray(0, 5).toString("latin1") !== "%PDF-") throw new Error("a download that is no PDF");
          const read = (...how) => execFileSync("pdftotext", [...how, "-", "-"], { input: pdf, maxBuffer: 1 << 28 }).toString("utf8");
          return read("-layout") + "\n" + read();   // as it lies on the page, and column by column with words joined over a line break
        };
        let text;
        if (/\.pdf$/i.test(url.pathname)) text = await readPdf();
        else {
          const page = await context.newPage(), got = await page.goto(address, { timeout: 30000 }).catch(error => { if (/Download is starting/.test(error.message)) return null; throw error; });
          if (got && !got.ok()) throw new Error("HTTP " + got.status());
          if (got) { await page.waitForTimeout(SETTLE); text = await page.evaluate(() => document.body.textContent + "\n" + document.body.innerText); }
          else text = await readPdf();   // council minutes often come as a download, with an address that does not say it is a PDF
          await page.close();
        }
        const gone = missing(text, wanted.map(w => w.passage)); found += wanted.length - wanted.filter(w => gone.includes(w.passage)).length;
        lost.push(...wanted.filter(w => gone.includes(w.passage)).map(w => `${w.where}: «${w.passage}»\n    ${address}`));
      } catch (error) { unread.push([address, error.message.split("\n")[0]]); }
    }
  }));
  return unread; };
  const first = await read(sources.keys()), again = first.filter(([, why]) => why !== CLOSED).map(([address]) => address);
  const unread = [...first.filter(([, why]) => why === CLOSED), ...await read(again)].map(([address, why]) => `${address}: ${why}`);
  await browser.close();
  console.log(`${sources.size} sources, ${found} passages found word for word, ${lost.length} not found, ${unread.length} sources not read`);
  for (const line of [...lost.map(l => "NOT FOUND " + l), ...unread.map(l => "NOT READ " + l)]) console.log(line);
  return verdict(found, lost.length, unread.length);
}
if (process.argv[1] === fileURLToPath(import.meta.url)) process.exit(await main(process.argv.slice(2)));
