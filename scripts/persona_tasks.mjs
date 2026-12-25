#!/usr/bin/env node
// The five persona tasks from the reports, walked in a real browser (issue #405).
//
//   node scripts/persona_tasks.mjs ADDRESS [--page DIR] [--only P-1,P-3] [--json FILE]
//
// ADDRESS is where the portal is served: the live site, a preview, or an export served from a desk.
// --page  a folder with index.html and reader.js to use in place of the ones at ADDRESS, over the data at ADDRESS.
// --only  walk these tasks only. --json writes everything that was seen.
//
// The tasks and their pass marks are those of docs/lab/2026-12-21-acceptance-tests-from-the-reports.md, which draws them
// from Riksrevisjonen Dokument 3:15, Menon 46/2022 and 143/2026, NOU 2026: 1 and DFØ. Each task is a few checks; a check
// is "ok", "FAIL" or "not judged" (the program could not get far enough to look), and says what it saw. A task passes only
// when every check is ok. "Not judged" is never a pass.
//
// A program reads words on a page. It cannot say whether a kommunedirektør finds the page useful: a pass here means the
// pass mark's own words are met, and a person still has to do the task (issue #226).
//
// Exits 1 when a task fails or is not judged, 2 when it is called wrongly. Playwright is needed where it is run (NODE_PATH
// may name it). It only reads: no form is sent, and a request to any other host than ADDRESS is stopped.
import { createRequire } from "node:module";
import { existsSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const ok = (name, saw) => ({ name, verdict: "ok", saw });
const fail = (name, saw) => ({ name, verdict: "FAIL", saw });
const unjudged = (name, saw) => ({ name, verdict: "not judged", saw });
const given = (name, yes, saw) => (yes ? ok : fail)(name, saw);
const cut = (text, n = 140) => String(text || "").replace(/\s+/g, " ").trim().slice(0, n);

// What the browser gives the judging: the view's words, its links, and whether the view could be made.
async function look(page) {
  return page.evaluate(() => {
    const view = document.getElementById("view") || document.body;
    const failed = view.querySelector("[role=alert]");
    // "Ta med videre" is the same box on every page and speaks of the reader's own KI assistant: it is not the page's content.
    const boxes = [...view.querySelectorAll(".takeaway")], shown = boxes.map(b => b.style.display);
    boxes.forEach(b => { b.style.display = "none"; });
    const text = view.innerText;
    boxes.forEach((b, i) => { b.style.display = shown[i]; });
    return { text, failed: failed ? failed.textContent : null,
      links: [...view.querySelectorAll("a[href]")].map(a => ({ href: a.getAttribute("href"), text: a.textContent.replace(/\s+/g, " ").trim() })),
      // each row of a table or a list with the links in it, to see what stands beside what; and the search's own answer to a citation
      rows: [...view.querySelectorAll("tbody tr, ul.list > li, ol.list > li")].map(r => [...r.querySelectorAll("a[href]")].map(a => ({ href: a.getAttribute("href"), text: a.textContent.replace(/\s+/g, " ").trim() }))),
      cite: [...view.querySelectorAll(".cite")].map(c => c.innerText).join("\n"),
      options: [...view.querySelectorAll("select option, datalist option")].map(o => ({ value: o.dataset.code || o.value, text: o.textContent.trim() || o.value })) };
  });
}

// ---- the judging: plain functions over what was seen, so that they are tested without a browser ----------------
const first = (seen, test) => seen.links.find(l => test(l)) || null;
const inside = prefix => l => l.href.startsWith("#" + prefix);
// The search reads "loven § n" as a citation and answers with "Gå til Loven § n" before the hits of the word search.
const cited = (seen, law, number) => first(seen, l => inside("section/")(l) && l.text.startsWith("Gå til ") && l.text.toLowerCase().includes(law) && new RegExp("§ " + number + "(\\s|\\.|$)").test(l.text));

export const TASKS = [
  { id: "P-1", who: "Kommunedirektør", asks: "What must my kommune do in helse og omsorg?", need: "R-01",
    async walk(go) {
      const checks = [];
      const kommuner = await go("kommune");
      const one = first(kommuner, inside("kommune/")) || (kommuner.options.find(o => /^\d{4}$/.test(o.value)) ? { href: "#kommune/" + kommuner.options.find(o => /^\d{4}$/.test(o.value)).value } : null);
      if (!one) checks.push(unjudged("a page for one kommune", "no kommune to open was found on #kommune"));
      else { const page = await go(one.href.slice(1)); const way = first(page, inside("duties"));
        checks.push(given("one kommune's page links to the duty candidates (the list for the law is then opened from #duties, not through that link)", !!way, way ? "link «" + cut(way.text, 60) + "»" : "no link to the duty candidates on " + one.href)); }
      const lists = await go("duties");
      const law = first(lists, l => inside("duties-doc/")(l) && /helse- og omsorgstjenesteloven/i.test(l.text));
      if (!law) { checks.push(unjudged("helse- og omsorgstjenesteloven among the duty candidates", "not in the list on #duties")); return checks; }
      const page = await go(law.href.slice(1));
      const section = first(page, l => inside("section/")(l) && /^§ 3-2(\s|$)/.test(l.text));
      checks.push(given("§ 3-2 is on the list", !!section, section ? "«" + cut(section.text, 60) + "»" : "no row for § 3-2"));
      checks.push(given("the page says how the list was made and that a person has not checked every row", /program/i.test(page.text) && /validert av en person|Ikke validert/.test(page.text), cut(page.text.match(/[^.\n]*validert av en person[^.\n]*\./)?.[0] || "no such words")));
      // The pass mark as changed on 22 Dec 2026: the section leads on to the law at Lovdata, from the list or from the
      // section's own page. The data has Lovdata's address for a law and none for a single section. What was seen is said:
      // a link beside the section on the list, a link to the whole law on the list, the section's own address on its page
      // (where the data has one, issue #411), or the whole law on the section's page.
      const atLovdata = l => /^https:\/\/lovdata\.no\//.test(l.href);
      const whole = l => /^https:\/\/lovdata\.no\/eli\//.test(l.href);   // the document's ELI; any other address at Lovdata is a place in it
      const row = page.rows.find(r => r.some(l => inside("section/")(l) && /^§ /.test(l.text)) && r.some(atLovdata));
      const onList = first(page, atLovdata);
      const sectionPage = !row && !onList && section ? await go(section.href.slice(1)) : null;
      const own = sectionPage ? first(sectionPage, l => atLovdata(l) && !whole(l)) : null, onSection = sectionPage ? first(sectionPage, whole) : null;
      checks.push(row ? ok("the sections lead on to the law at Lovdata", "beside the section on the list: " + row.find(atLovdata).href)
        : onList ? ok("the sections lead on to the law at Lovdata", "the whole law, linked on the list: " + onList.href)
        : own ? ok("the sections lead on to the law at Lovdata", "the section itself, linked on the section's page: " + own.href)
        : onSection ? ok("the sections lead on to the law at Lovdata", "the whole law, linked on the section's page: " + onSection.href)
        : fail("the sections lead on to the law at Lovdata", "no link to lovdata.no on the list or on the section's page"));
      return checks;
    } },
  { id: "P-2", who: "Byggesaksleder", asks: "Do we meet the supervision duty?", need: "R-06",
    async walk(go) {
      const hits = await go("search/section/" + encodeURIComponent("plan- og bygningsloven § 25-1"));
      const section = cited(hits, "plan- og bygningsloven", "25-1");
      if (!section) return [unjudged("plan- og bygningsloven § 25-1 is found", "the search did not answer with a way to § 25-1")];
      const page = await go(section.href.slice(1));
      // "13124 or its successor": the number the note names, or a number the page itself gives as a table ("tabell NNNNN").
      // Any five digits near the word KOSTRA would let a count or a postcode pass.
      const table = page.text.match(/\b(13124)\b|\btabell\s+(\d{5})\b/i), year = table ? page.text.slice(Math.max(0, table.index - 200), table.index + 300).match(/\b(20\d\d)\b/) : null;
      return [ok("plan- og bygningsloven § 25-1 is found", "«" + cut(section.text, 60) + "»"),
        given("the KOSTRA table number is on the section's page", !!table, table ? "table " + (table[1] || table[2]) : /KOSTRA/.test(page.text) ? "KOSTRA is named, but no table number" : "KOSTRA is not named on the page"),
        given("the year of the figure stands by the table on the section's page", !!(table && year), table && year ? year[1] : "no year beside a KOSTRA table")];
    } },
  { id: "P-3", who: "Kommunejurist", asks: "This duty moved to a new law. Where is it now?", need: "R-04",
    async walk(go) {
      const page = await go("search/section/" + encodeURIComponent("barnevernloven § 4-5"));
      // One sentence must say it of this law: a hit that happens to hold the word "opphevet" is not the portal's answer.
      const says = page.cite.split(/(?<=[.!?])\s+|\n+/).find(t => /barnevernloven|loven fra 1992|lov(en)? av 1992/i.test(t) && /\b(avløst|erstattet|opphevet)\b/i.test(t));
      const points = first(page, l => inside("document/")(l) && /^(barnevernsloven|lov om barnevern)\b/i.test(l.text));
      // Only the search's own answer to the citation counts (.cite): a hit of the word search can hold the same words.
      const cannot = /(er ikke i datagrunnlaget|finnes ikke i datagrunnlaget|kan ikke si hvor)/i.test(page.cite);
      return [given("the page says the 1992 law is replaced and points to barnevernsloven, or says plainly that it cannot", (says && !!points) || cannot,
        says && points ? "«" + cut(says, 90) + "», and links «" + cut(points.text, 50) + "»" : cannot ? "says it cannot" : "neither in the search's answer to the citation; the page opens with: " + cut(page.text, 110))];
    } },
  { id: "P-4", who: "Utreder", asks: "Who is hit if we change this section?", need: "R-09, R-10",
    async walk(go) {
      // Two sections, as the note has it since 22 Dec 2026: one in a sector, which must lead to its service area and the cost
      // tables there, and forvaltningsloven § 28, which the data ties to no service area and which must say so.
      const checks = [];
      const oneArea = l => inside("service-area/")(l) || inside("service-area-kommune/")(l);   // one area, not the list of them all
      const sectorHits = await go("search/section/" + encodeURIComponent("helse- og omsorgstjenesteloven § 3-2"));
      const sector = cited(sectorHits, "helse- og omsorgstjenesteloven", "3-2");
      if (!sector) checks.push(unjudged("helse- og omsorgstjenesteloven § 3-2 is found", "the search did not answer with a way to § 3-2"));
      else { const page = await go(sector.href.slice(1)), area = first(page, oneArea);
        checks.push(given("a section in a sector leads to its service area, where the kommune cost tables are", !!area, area ? "helse- og omsorgstjenesteloven § 3-2: link «" + cut(area.text, 60) + "»" : "helse- og omsorgstjenesteloven § 3-2: no link to a service area")); }
      const hits = await go("search/section/" + encodeURIComponent("forvaltningsloven § 28"));
      const section = cited(hits, "forvaltningsloven", "28");   // the first is the law in force
      if (!section) { checks.push(unjudged("forvaltningsloven § 28 is found", "the search did not answer with a way to § 28")); return checks; }
      const page = await go(section.href.slice(1));
      const refers = page.text.match(/\bi\s+(\d[\d\s\u00a0]*)\s+dokument(?:er)? viser hit/), area = first(page, oneArea);
      const none = page.text.match(/Vi fant ikke [^.\n]*tall fra kommunene for et tjenesteområde[^.\n]*\./);
      checks.push(given("the laws and regulations that refer to forvaltningsloven § 28 are counted on its page", !!refers && Number(refers[1].replace(/\D/g, "")) > 0, refers ? cut(refers[0], 80) : "no count of documents that refer to it"),
        given("a section the data ties to no service area says so, or leads to the areas it is tied to", !!area || !!none, area ? "forvaltningsloven § 28: link «" + cut(area.text, 60) + "»" : none ? "«" + cut(none[0], 110) + "»" : "forvaltningsloven § 28: no link to a service area, and no words that there is none"));
      return checks;
    } },
  { id: "P-5", who: "Any user", asks: "Was this written by a model?", need: "R-12",
    async walk(go) {
      const list = await go("service-types");
      const type = first(list, inside("service-type/"));
      if (!type) return [unjudged("a page with text a model wrote", "no service type to open was found")];
      const page = await go(type.href.slice(1));
      const model = page.text.match(/[^.\n]*\b(KI|språkmodell|kunstig intelligens)\b[^.\n]*/);
      if (!model) return [unjudged("a page with text a model wrote", "no words about KI on " + type.href + "; the program cannot tell whether a model wrote any of it")];
      return [given("the text says that KI made it and that a person has not checked it", /ikke validert/i.test(page.text), cut(model[0], 120) + (/ikke validert/i.test(page.text) ? " · «Ikke validert»" : " · but no «Ikke validert»"))];
    } },
];

export function verdict(checks) {
  return checks.some(c => c.verdict === "FAIL") ? "FAIL" : checks.some(c => c.verdict === "not judged") || !checks.length ? "not judged" : "ok";
}
export function lines(result) {
  return [`${result.id} ${result.verdict}: ${result.who}, «${result.asks}» (${result.need})`, ...result.checks.map(c => `     ${c.verdict.padEnd(10)} ${c.name}: ${c.saw}`)];
}

async function main(argv) {
  const options = {}, rest = [];
  for (let i = 0; i < argv.length; i++) if (argv[i].startsWith("--")) options[argv[i].slice(2)] = argv[++i]; else rest.push(argv[i]);
  const unknown = Object.keys(options).filter(k => !["page", "only", "json"].includes(k) || !options[k]);
  const names = options.only ? options.only.split(",") : TASKS.map(t => t.id), strange = names.filter(n => !TASKS.some(t => t.id === n));
  if (rest.length !== 1 || unknown.length || strange.length) {
    console.error("node scripts/persona_tasks.mjs ADDRESS [--page DIR] [--only P-1,P-3] [--json FILE]" + (unknown.length ? "\nnot known, or without a value: " + unknown.join(", ") : "") + (strange.length ? "\nno such task: " + strange.join(", ") : ""));
    return 2;
  }
  const address = rest[0].replace(/\/+$/, "");
  const { chromium } = createRequire(import.meta.url)("playwright");
  const proxy = process.env.HTTPS_PROXY && !/^https?:\/\/(localhost|127\.)/.test(address) ? { server: process.env.HTTPS_PROXY } : undefined;
  const browser = await chromium.launch({ proxy, ...(process.env.CHROME ? { executablePath: process.env.CHROME } : {}) });
  const results = [];
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: "reduce", locale: "nb-NO" });
    await context.route(url => /^https?:$/.test(url.protocol) && url.origin !== new URL(address).origin, r => r.abort());
    if (options.page) for (const [url, file] of [["/", "index.html"], ["/reader.js", "reader.js"]]) {
      if (existsSync(join(options.page, file))) await context.route(address + url, r => r.fulfill({ path: join(options.page, file) }));
    }
    const page = await context.newPage();
    const go = async at => {
      await page.goto("about:blank");
      await page.goto(address + "/#" + at, { waitUntil: "networkidle", timeout: 60000 });
      await page.waitForFunction(() => { const v = document.getElementById("view"); return v && v.childElementCount && ![...v.querySelectorAll("[role=status]")].some(e => e.textContent.startsWith("Henter …")); }, null, { timeout: 60000 });
      const seen = await look(page);
      if (seen.failed) throw new Error("the view #" + at + " could not be made: " + cut(seen.failed, 100));
      return seen;
    };
    for (const task of TASKS.filter(t => names.includes(t.id))) {
      let checks;
      try { checks = await task.walk(go); } catch (error) { checks = [unjudged("the task could be walked", cut(error.message.split("\n")[0], 160))]; }
      const result = { id: task.id, who: task.who, asks: task.asks, need: task.need, verdict: verdict(checks), checks };
      results.push(result);
      console.log(lines(result).join("\n"));
    }
  } catch (error) {
    console.error("NOT WALKED: " + cut(error.message.split("\n")[0], 200));
    return 1;
  } finally { await browser.close(); }
  const count = v => results.filter(r => r.verdict === v).length;
  console.log(`${count("ok")} of ${results.length} tasks pass, ${count("FAIL")} fail, ${count("not judged")} not judged. A pass means the pass mark's words are met; a person still has to do the task.`);
  if (options.json) writeFileSync(options.json, JSON.stringify({ address, at: new Date().toISOString(), results }, null, 1));
  return results.every(r => r.verdict === "ok") ? 0 : 1;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) process.exit(await main(process.argv.slice(2)));
