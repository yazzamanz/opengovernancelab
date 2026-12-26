#!/usr/bin/env node
// The personas' workbenches, tested against their requirements in a real browser.
//
//   node scripts/workbench_tasks.mjs ADDRESS [--page DIR] [--only WB-K1,WB-K4] [--kommune 4032] [--without 5601] [--section "helse- og omsorgstjenesteloven § 3-2"] [--changed "barnehageloven § 16"] [--json FILE]
//
// ADDRESS is where the portal is served. --page is a folder with index.html and reader.js to use over the data at ADDRESS.
// --kommune is one that has an AI summary, --without one that has none. --section is the section the utreder is to change: one that
// regulations rest on and that is tied to a service area with accounts. --changed is the one the adviser at Stortinget asks about: one that laws have changed.
//
// The requirements (W-..) and the cases (WB-..) are in core/ontology/lab/persona_workbenches/workbenches.json. A workbench that is
// built has its cases walked: the reader's clicks and keys, and the text as it lies on the clipboard. For one that is not built
// the program only looks whether today's pages hold what each step needs ("ground"). That is never a pass: the case stays "not built".
//
// A pass means that the task can be done and that the text keeps its marks. It does not mean that it helps a real reader: only
// people who do the task at work can show that (issue #166).
//
// Exits 1 when a case of a built workbench fails or could not be walked, 2 when it is called wrongly. A request to another host is
// stopped and counted. Nothing is sent. Playwright is needed where it is run.
import { createRequire } from "node:module";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const CATALOGUE = JSON.parse(readFileSync(join(dirname(fileURLToPath(import.meta.url)), "../core/ontology/lab/persona_workbenches/workbenches.json"), "utf-8"));
export const LABELS = ["Fakta", "Gjengitt av KI fra kilden", "Regnestykke fra Forvaltningstvilling Norge, gjengitt av KI", "Regnestykke fra Forvaltningstvilling Norge", "Tall fra SSB, gjengitt av KI", "Mulig plikt, ikke validert", "Funnet av et program", "Analyse fra KI", "Forslag fra KI", "Vår tekst"];
const HEADS = { "SAKSFRAMLEGG (UTKAST)": ["SAKEN GJELDER", "LOVKRAV", "ALTERNATIVER", "ØKONOMI", "INNSTILLING", "USIKKERHET"],
  "HØRINGSSVAR (UTKAST)": ["OM HØRINGEN", "VÅRT SYN", "ENDRINGER VI BER OM", "FAKTA VI BYGGER PÅ", "PLIKTER I LOVENE I DAG", "USIKKERHET"], "NOTAT TIL SAKEN (UTKAST)": ["OM HØRINGEN", "VURDERING"],
  "ENDRINGSMELDING FOR ET SKJEMA (UTKAST)": ["SKJEMAET", "OPPGITT HJEMMEL", "DETTE FANT VI", "ANDRE SKJEMAER MED SAMME HJEMMEL", "ALTERNATIVER", "FORSLAG", "DETTE KAN BARE EIEREN AV SKJEMAET BEKREFTE", "USIKKERHET"],
  "KONSEKVENSKAPITTEL (UTKAST)": ["1. HVA ER PROBLEMET, OG HVA VIL VI OPPNÅ?", "2. HVILKE TILTAK ER RELEVANTE?", "3. HVILKE PRINSIPIELLE SPØRSMÅL REISER TILTAKENE?", "4. HVA ER DE POSITIVE OG NEGATIVE VIRKNINGENE AV TILTAKENE, HVOR VARIGE ER DE, OG HVEM BLIR BERØRT?",
    "5. HVILKET TILTAK ANBEFALES, OG HVORFOR?", "6. HVA ER FORUTSETNINGENE FOR EN VELLYKKET GJENNOMFØRING?", "DETTE ER IKKE I DATAENE", "USIKKERHET"],
  "BAKGRUNNSNOTAT (UTKAST)": ["1. HVA GJELDER SAKEN?", "2. HVA HAR ENDRET PARAGRAFEN?", "3. HVA HENGER SAMMEN MED PARAGRAFEN?", "4. HVA KAN DERE GJØRE?", "5. SPØRSMÅL TIL STATSRÅDEN", "6. VÅRT FORSLAG", "DETTE ER IKKE I DATAENE", "USIKKERHET"],
  "KUNDEVARSEL (UTKAST)": ["HVA ER ENDRET?", "HVEM KAN DET GJELDE?", "HVA BØR DU GJØRE?", "DETTE VET VI IKKE"], "SPØRSMÅL TIL ETATEN (UTKAST)": ["HVA ER ENDRET?", "HVILKE SKJEMAER GJELDER DET?", "DETTE LURER VI PÅ", "DETTE VET VI IKKE"],
  "FORSLAG TIL ETATEN (UTKAST)": ["HVA ER ENDRET?", "HVILKE SKJEMAER GJELDER DET?", "DETTE KAN BLI ENKLERE", "DETTE VET VI IKKE"] };
const cut = (text, n = 150) => String(text || "").replace(/\s+/g, " ").trim().slice(0, n);
const given = (name, yes, saw) => ({ name, verdict: yes ? "ok" : "FAIL", saw });
const flat = text => text.replace(/\s+/g, " ").trim();

// ---- the judging of a copied text: a plain function, tested without a browser ----------------------------------------------------
const labelOf = line => { const m = /^([^:«»]{3,70}): /.exec(line); return m ? LABELS.filter(l => m[1] === l || m[1].startsWith(l + " (") || m[1].startsWith(l + ", ")).sort((a, b) => b.length - a.length)[0] || null : null; };
export function judge(plain) {
  const lines = plain.split("\n").map(l => l.trim()).filter(Boolean), at = lines.indexOf("KILDER"), body = at < 0 ? lines : lines.slice(0, at), list = at < 0 ? [] : lines.slice(at + 1);
  const rows = list.map(l => /^\[(\d+)\] (.+?): (.+?) (https:\/\/\S+) \. (.+)$/.exec(l)), said = body.map(l => ({ l, label: labelOf(l) })).filter(x => x.label), grounded = said.filter(x => x.label !== "Vår tekst");
  const refs = l => [...(/(?: \[\d+\])+$/.exec(l) || [""])[0].matchAll(/\[(\d+)\]/g)].map(m => Number(m[1])), used = [...new Set(grounded.flatMap(x => refs(x.l)))], numbers = rows.filter(Boolean).map(r => Number(r[1]));
  const without = grounded.filter(x => !refs(x.l).length), forbidden = body.filter(l => /\b(besparelse|innsparing|bryter loven|oppfyller (ikke )?loven|ulovlig|beste alternativ|rangert)\b/i.test(l) && !/\b(ikke|ingen)\b/i.test(l));
  const heads = HEADS[lines[0]] || ["a known kind of text"];
  return { lines, body, said, rows, checks: [
    given("W-05 the text has every part of its kind", heads.every(h => body.includes(h)), heads.filter(h => !body.includes(h)).join(", ") || heads.length + " parts"),
    given("W-06 every statement that is not the reader's own has a source number", grounded.length > 0 && !without.length, without.length ? cut(without[0].l) : grounded.length + " statements"),
    given("W-06 every number is in the list, every row is used, and each has an address and a date", rows.length > 0 && rows.every(Boolean) && numbers.every((n, i) => n === i + 1) && used.every(n => numbers.includes(n)) && numbers.every(n => used.includes(n)), `${numbers.length} sources, ${used.length} used`),
    given("W-12 no saving, no ranking and no verdict on the law", !forbidden.length, forbidden.length ? cut(forbidden[0]) : "none of the words") ] };
}

// ---- the walks -------------------------------------------------------------------------------------------------------------------
const BENCH = ".wb-preview";
const PICKED_ONE = /Valgt er 1 av \d+ paragrafer.*|Den ene paragrafen .+, er valgt\./, PICKED_NONE = /Det betyr ikke at (ingen av dem gjelder|den ikke gjelder)\./;   // the text's own words for a law with many duties, and for one
const clip = page => page.evaluate(async () => { const items = await navigator.clipboard.read(), of = async type => items[0].types.includes(type) ? (await items[0].getType(type)).text() : ""; return { plain: await of("text/plain"), rich: await of("text/html") }; });
// The cases are walked side by side and the browser has one clipboard: from the copying to the reading of it, one case has it alone.
let held = Promise.resolve();
const alone = work => { const mine = held.then(work); held = mine.catch(() => {}); return mine; };
async function copied(page) {
  const shown = flat(await page.locator(BENCH).evaluate(e => [...e.children].map(c => c.textContent).join("\n"))), got = await alone(async () => {
    await page.evaluate(() => { document.querySelector(".wb-says").textContent = ""; });   // so that an earlier copying is not taken for this one
    await page.getByRole("button", { name: "Kopier teksten", exact: true }).click();
    await page.waitForFunction(() => /^Kopiert/.test(document.querySelector(".wb-says").textContent), null, { timeout: 5000 });
    return clip(page);
  });
  const bare = await page.evaluate(html => { const d = new DOMParser().parseFromString(html, "text/html"); return { words: [...d.body.children].map(c => c.textContent).join("\n"), styled: d.querySelectorAll("[class],[style],script,img").length }; }, got.rich);
  return { ...got, checks: [given("W-05 what is copied is what the page showed", flat(got.plain) === shown, got.plain.length + " characters"),
    given("W-07 the rich text has the same words, and needs no style to be read", flat(bare.words) === shown && !bare.styled, bare.styled ? bare.styled + " elements with a class or a style" : "same words")] };
}
const ready = page => page.waitForFunction(() => document.querySelector(".wb-preview p") && !/Henter tall/.test(document.querySelector(".wb").textContent), null, { timeout: 60000 });
const nothingChosen = page => page.locator(".wb input[type=radio]:checked, .wb-duty input:checked").count();
async function toCase(go, page, kommune) {   // the way a reader goes: from the kommune's page, through its first decision, to the workbench
  await go("kommune/" + kommune);
  const fold = page.locator(".ki details", { has: page.locator("a[href^='#arbeidsbenk/']") }).first();
  await fold.locator("summary").first().click(); await fold.locator("a[href^='#arbeidsbenk/']").click(); await ready(page);
  return 2;
}
async function lostAndBack(page) {   // the duties do not get through once: the page says that, and the reader's choice is there after "Prøv igjen"
  const area = page.locator("#wb-area"); if (!await area.inputValue()) await area.selectOption({ index: 1 });
  await page.locator(".wb-duty input").first().check(); await page.waitForTimeout(500);
  const fault = r => r.fulfill({ status: 502, body: "" }), which = /\/data\/duties\.json|\/duties(\?|$)/; await page.route(which, fault); await page.reload(); await ready(page);
  const lost = await page.locator(".wb .notfetched").count(), text = await page.locator(BENCH).innerText(); await page.unroute(which, fault);
  if (lost) await page.locator(".wb .notfetched button").click(); await page.locator(".wb-duty").first().waitFor({ timeout: 10000 }).catch(() => {});
  return { said: lost === 1, text: /Vi fikk ikke hentet tallene og lovkravene/.test(text) && !/Vi har ikke lest etter/.test(text), back: await page.locator(".wb-duty input:checked").count() === 1 && PICKED_ONE.test(await page.locator(BENCH).innerText()) };
}
export const WALKS = {
  async "WB-K1"({ go, page, kommune }) {
    const acts = await toCase(go, page, kommune) + 1, marks = await page.evaluate(() => { const told = [...document.querySelectorAll(".wb-work .ki-kind")].filter(k => /KI/.test(k.textContent)); return { told: told.length, bare: told.filter(k => { const head = k.closest(".ki") && k.closest(".ki").querySelector(".ki-head"); return !head || !/KI/.test(head.textContent) || !/\d{4}/.test(head.textContent) || !/Ikke validert/.test(head.textContent); }).length, fact: [...document.querySelectorAll(".wb-work .ki-kind, .wb-work h3")].filter(k => /Fakta.*KI/.test(k.textContent)).length }; }), first = await page.evaluate(() => { const box = document.querySelector(".wb-work .ki .ki-body p:not(.wb-when)").getBoundingClientRect(); return { h1: document.querySelector(".wb-work .ki h3").textContent, when: (document.querySelector(".wb-when") || {}).textContent, seen: box.top < innerHeight }; });
    const text = await copied(page), j = judge(text.plain), options = j.said.filter(x => /^Forslag fra KI .*, for: /.test(x.l)).length, against = j.said.filter(x => /^Forslag fra KI .*, mot: /.test(x.l)).length;
    // Every title AI proposed, wherever it stands outside AI's frame, says there that it is a proposal, and AI's word for when is no deadline.
    const titles = await page.locator(".wb-work .ki h3").allInnerTexts(), bare = await page.evaluate(names => [...document.querySelectorAll("#view h1, #view h2, #view h3, #view h4, #view h5, #view p, #view li, #view label")].filter(e => !e.closest(".ki") && names.some(n => e.textContent.includes(n)) && !/fra KI/.test(e.textContent)).map(e => e.textContent), titles);
    const unmarked = [...bare, ...j.body.filter(l => titles.some(n => l.includes(n)) && !/fra KI/.test(l)), ...j.body.filter(l => /^Frist: (?!ikke fylt ut)/.test(l))], when = j.said.find(x => x.label === "Forslag fra KI" && /, når saken bør avgjøres: /.test(x.l));
    return [given("W-02 a title and a time AI has proposed are marked as that where they stand", titles.length > 1 && !unmarked.length && !!when, unmarked.length ? cut(unmarked[0]) : when ? cut(when.l) : "no line says when"), given("W-01 the decision, when and why stand on the first screen", first.when && first.seen, cut(first.h1 + " · " + first.when)), given("from the kommune's page to a copied case in at most six acts", acts <= 6, acts + " acts"),
      given("W-03 at least two proposals with for and against, and going on as today", options >= 2 && options === against && j.body.includes("Fortsette som i dag"), options + " proposals"), ...text.checks, ...j.checks,
      given("W-02 everything from AI on the page stands in a frame with the model, the date and «Ikke validert», and none of it is called a fact", marks.told > 0 && !marks.bare && !marks.fact, `${marks.told} from AI, ${marks.bare} without`),
      given("W-02 AI's own statements are marked as AI, and the text says who wrote them and that nobody has validated them", j.said.some(x => x.label === "Analyse fra KI") && /er skrevet av .+\. Ingen fagperson har validert den\./.test(text.plain), cut((/Tekst merket.*/.exec(text.plain) || [])[0]))];
  },
  async "WB-K2"({ go, page, kommune }) {
    await toCase(go, page, kommune);
    const area = page.locator("#wb-area"); if (!await area.inputValue()) await area.selectOption({ index: 1 });   // where the page cannot tell the area, the reader picks it
    await page.locator(".wb-duty").first().waitFor();
    const before = await page.locator(BENCH).innerText(), all = await page.locator(".wb-duty").count(); const word = (await page.locator(".wb-duty").last().locator(".soft").first().innerText()).match(/[a-zæøå]+/gi).sort((a, b) => b.length - a.length)[0]; await page.getByLabel("Finn en mulig plikt").fill(word); const hits = await page.locator(".wb-duty").count();
    const row = page.locator(".wb-duty").first(), name = flat(await row.locator("label").innerText()); await row.locator("input").check(); const text = await copied(page), j = judge(text.plain), duty = j.said.filter(x => x.label === "Mulig plikt, ikke validert");
    return [given("possible duties are listed and a word finds one", all > 0 && hits > 0, `${all} shown at first, ${hits} for «${word}»`), given("the one ticked stands in the text with its section, its sentence and «ikke validert»", duty.length === 1 && flat(duty[0].l).includes(name) && /«.+»/.test(duty[0].l), cut(duty[0] && duty[0].l)),
      given("W-09 the text says how many were left out and that the list is not complete, also with none ticked", PICKED_ONE.test(text.plain) && /Listen er ikke komplett/.test(text.plain) && PICKED_NONE.test(before) && /Listen er ikke komplett/.test(before), cut((PICKED_ONE.exec(text.plain) || [])[0])),
      given("W-12 the text says that it does not show whether the law is followed", text.plain.includes("Teksten viser ikke om kommunen følger loven."), "said"), ...text.checks, ...j.checks];
  },
  async "WB-K3"({ go, page, kommune }) {
    await toCase(go, page, kommune); const none = await nothingChosen(page), open = await page.locator(BENCH).innerText();
    await page.getByLabel("Hva vil dere gjøre?").fill("Prøvetiltak <b>A</b>"); await page.locator("#wb-alternativene .wb-alt").nth(1).getByLabel("Hva taler for?").fill("Prøvegrunn for"); await page.locator("#wb-alternativene .wb-alt").nth(1).getByLabel("Hva taler mot?").fill("Prøvegrunn mot");
    await page.locator(".wb-choice").getByLabel("Prøvetiltak <b>A</b>").check(); await page.getByLabel("Hvorfor?").fill("Prøvebegrunnelse");
    await page.locator("#wb-alternativene .ki .wb-alt").first().getByRole("checkbox").uncheck(); const title = await page.locator("#wb-alternativene .ki h3").first().innerText(), text = await copied(page), j = judge(text.plain), own = l => j.said.some(x => x.label === "Vår tekst" && x.l.includes(l));
    // One of AI's proposals recommended instead: the line is the reader's own, and still says who proposed what it names.
    await page.locator(".wb-choice label", { hasText: "(forslag fra KI)" }).first().click(); const advice = judge((await copied(page)).plain).body.find(l => l.includes("Vi anbefaler «")) || "";
    return [given("W-02 a proposal of AI's that the reader recommends still says that AI proposed it", /» \(forslag fra KI\)\.$/.test(advice), cut(advice)), given("W-04 nothing is recommended beforehand, and the text says so", none === 0 && /Innstillingen er ikke fylt ut/.test(open), none + " chosen at first"), given("W-08 the reader's words stand under the reader's own label", ["Prøvegrunn for", "Prøvegrunn mot", "Prøvebegrunnelse", "Vi anbefaler «Prøvetiltak <b>A</b>»."].every(own), "all four"),
      given("a proposal taken out is gone from the text", !text.plain.includes(title), cut(title)), ...text.checks, ...j.checks];
  },
  async "WB-K4"({ go, page, without }) {
    await go("arbeidsbenk/" + without); const says = await page.locator("#view .note").first().innerText(); await page.locator("a[href*='/omrade-']").first().click(); await ready(page);
    const text = await copied(page), j = judge(text.plain);
    return [given("W-13 the page says that there is no AI text here", /Det finnes ingen KI-tekst/.test(says), cut(says)), given("the text has no AI label, and says that no AI alternatives are written", !j.said.some(x => /KI/.test(x.label)) && text.plain.includes("Det er ikke skrevet alternativer fra KI for denne saken."), "said"),
      given("the text has the area's figures", j.said.some(x => x.label === "Fakta" && /^Fakta: Netto utgift/.test(x.l)), cut((/Fakta: Netto.*/.exec(text.plain) || [])[0])), given("W-09 what is missing is said", /Frist: ikke fylt ut/.test(text.plain) && /Innstillingen er ikke fylt ut/.test(text.plain), "deadline and recommendation"), ...text.checks, ...j.checks];
  },
  async "WB-H1"({ go, page }) {
    await go("horinger"); const rows = await page.evaluate(() => [...document.querySelectorAll("#view li")].filter(l => l.querySelector("a[href^='#arbeidsbenk/horing/']")).map(l => [...l.querySelectorAll(".tag")].map(t => t.textContent).join(" "))), split = await page.locator("a[href='#horinger/kommune']").count();
    const jump = page.getByRole("button", { name: /^Fra departementene/ }), jumps = await jump.count(); if (jumps) await jump.click(); const landed = await page.evaluate(() => document.activeElement.id);
    const dated = rows.filter(r => /^(Frist|Frist for skriftlig innspill|Holdes) \d/.test(r)).length, sent = rows.filter(r => /^Lagt ut \d/.test(r)).length, { title, says } = await toAnswer(go, page), head = await page.evaluate(() => ({ lead: document.querySelector("#view .lead").textContent, when: document.querySelector(".wb-when").textContent, seen: document.querySelector(".wb-when").getBoundingClientRect().bottom < innerHeight }));
    const facts = await page.locator("#wb-saken .wb-facts").innerText();
    // A build made on a night the ministries' feed could not be read: a link to one of their consultations must not say that it is over.
    const none = async r => { const got = await r.fetch(), data = await got.json(); await r.fulfill({ response: got, json: "data" in data ? { ...data, data: { ...data.data, ministry_consultations: null } } : { ...data, ministry_consultations: null } }); }, which = /\/hearings(\.json)?(\?|$)/;
    await page.route(which, none); await go("arbeidsbenk/horing/" + encodeURIComponent("regjeringen:consultation:1")); await page.reload(); await page.locator("#view h1").waitFor(); await page.waitForFunction(() => !/Henter/.test(document.querySelector("#view").textContent)); const gone = await page.locator("#view").innerText(); await page.unroute(which, none);
    return [given("the button for the ministries' consultations goes to them", !jumps || landed === "fra-departementene", jumps ? landed : "no button: the build has no deadline from a ministry"), given("each consultation that can be answered has its deadline or the day it is held, or the day it was sent out", rows.length > 0 && dated + sent === rows.length, `${dated} with a deadline or a day, ${sent} with the day it was sent out`), given("where the source gives no deadline, the list says so", !sent || /Kilden oppgir ikke fristen/.test(says) || /Kilden oppgir ikke fristen/.test(await (await go("horinger"), page.locator("#view").innerText())), "said"),
      given("those that may concern kommuner can be shown alone", split > 0, "a choice on the list"), given("W-01 the consultation and its deadline stand on the first screen of the workbench", flat(head.lead) === title && head.seen && /^(Frist: (\d|ikke oppgitt av kilden)|Frist for skriftlig innspill: \d|Høringen holdes: \d)/.test(head.when), cut(head.lead + " · " + head.when)),
      given("where the ministries' list could not be fetched, the page says that, and that a draft is still there", /Vi fikk ikke hentet høringene fra departementene/.test(gone) && /ligger det fortsatt i nettleseren din/.test(gone) && !/ikke lenger/.test(gone), cut(gone)), given("who asks is said, with a source", /ber om skriftlige innspill|holder muntlig høring|avsenderens egne ord|har sendt ut høringen|lagt ut på regjeringen/.test(facts) && /Kilde: /.test(facts), cut(facts))];
  },
  async "WB-H2"({ go, page, kommune }) {
    await toAnswer(go, page); const none = await nothingChosen(page), open = await page.locator(BENCH).innerText(), note = await page.locator("#wb-alternativene .note").first().innerText();
    await page.locator("#wb-kommune").selectOption(kommune); if (!await page.locator("#wb-area").inputValue()) await page.locator("#wb-area").selectOption({ index: 1 }); await page.locator(".wb-duty").first().waitFor();
    await page.getByLabel("Hvem svarer?").fill("Prøveorganisasjonen"); await page.getByLabel("Ja, sammen med andre").check(); await page.getByLabel("Sammen med hvem?").fill("Prøvenaboen"); await page.getByLabel("Vi støtter forslaget med endringer.").check();
    await page.getByLabel("Hva taler for forslaget?").fill("Prøvegrunn for"); await page.getByLabel("Hva taler mot forslaget?").fill("Prøvegrunn <b>mot</b>"); await page.getByLabel("Hvilke endringer ber dere om?").fill("Prøveendring"); await page.locator(".wb-duty input").first().check();
    const text = await copied(page), j = judge(text.plain), own = w => j.said.some(x => x.label === "Vår tekst" && x.l.includes(w)), promise = /\b(departementet|komiteen|Stortinget) (vil|kommer til å) /i;
    await page.getByLabel("Nei, vi svarer ikke").check(); await page.getByLabel("Hvorfor?").fill("Prøvegrunn til å la være"); const left = await copied(page), k = judge(left.plain);
    return [given("W-04 no answer and no view is given beforehand, and the text says so", none === 0 && /Synet er ikke fylt ut/.test(open), none + " chosen at first"), given("W-03 to answer alone, with others or not at all, four views and the reader's own words", await page.locator("input[name=wb-answer]").count() === 3 && await page.locator("input[name=wb-view]").count() === 4, "3 ways and 4 views"),
      given("W-13 the page says that AI has written no proposal, and the text has no AI label", /KI har ikke skrevet forslag/.test(note) && !j.said.some(x => /KI/.test(x.label)), cut(note)), given("W-08 the reader's words stand under the reader's own label", ["Prøvenaboen", "Vi støtter forslaget med endringer.", "Prøvegrunn for", "Prøvegrunn <b>mot</b>", "Prøveendring"].every(own) && text.plain.includes("Prøveorganisasjonen. Laget"), "all six"),
      given("the text has the kommune's own figures", j.said.some(x => /^Fakta: Netto utgift/.test(x.l)), cut((/Fakta: Netto.*/.exec(text.plain) || [])[0])), given("nothing says what the receiver will do", !j.body.filter(l => !/^Fakta: |^Mulig plikt/.test(l)).some(l => promise.test(l)), "no such words"), ...text.checks, ...j.checks,
      given("not to answer gives a short note with the reason, and no view", left.plain.startsWith("NOTAT TIL SAKEN") && /Vi svarer ikke på denne høringen/.test(left.plain) && left.plain.includes("Prøvegrunn til å la være") && !left.plain.includes("Prøvegrunn for"), left.plain.length + " characters"), ...left.checks, ...k.checks.map(c => ({ ...c, name: c.name + " (the note)" }))];
  },
  async "WB-K5"({ go, page, kommune, outside }) {
    await toCase(go, page, kommune); await page.getByLabel("Hvorfor?").fill("Prøvebegrunnelse som skal være her"); await page.waitForTimeout(500); await page.reload(); await ready(page);
    const back = await page.getByLabel("Hvorfor?").inputValue(), stored = () => page.evaluate(() => Object.keys(localStorage).filter(k => k.startsWith("lovgraf.arbeidsbenk.")).length); const had = await stored();
    const lost = await lostAndBack(page);
    await page.getByRole("button", { name: "Slett utkastet" }).click(); const left = await stored(), gone = await page.getByLabel("Hvorfor?").inputValue(); await page.getByRole("button", { name: "Angre" }).click(); const again = await page.getByLabel("Hvorfor?").inputValue();
    await page.getByRole("button", { name: "Slett utkastet" }).click(); await page.setViewportSize({ width: 375, height: 812 }); await page.waitForTimeout(200);
    const phone = await page.evaluate(() => ({ over: document.documentElement.scrollWidth - innerWidth, bare: [...document.querySelectorAll(".wb input, .wb select, .wb textarea:not([hidden])")].filter(e => !e.labels.length && !e.getAttribute("aria-label")).length, says: document.querySelector(".wb-says").getAttribute("role"), why: (scrollTo(0, 0), [...document.querySelectorAll(".wb-when, .wb-work .ki .ki-body p")].slice(0, 2).every(e => e.getBoundingClientRect().top < innerHeight)) }));
    await page.evaluate(() => { Object.defineProperty(navigator, "clipboard", { value: { write: () => Promise.reject(new Error("no")), writeText: () => Promise.reject(new Error("no")) }, configurable: true }); }); await page.getByRole("button", { name: "Kopier teksten" }).click(); await page.waitForTimeout(200);
    const hand = await page.evaluate(() => { const t = document.activeElement; return t.tagName === "TEXTAREA" && t.selectionEnd - t.selectionStart === t.value.length && t.value.startsWith("SAKSFRAMLEGG"); });
    const keys = await keyboard(page);
    return [given("W-10 the reader's words are there after a reload", back === "Prøvebegrunnelse som skal være her" && had === 1, "kept"), given("W-10 a law that could not be fetched is told as that, the text says so, and what was ticked is there after a new try", lost.said && lost.text && lost.back, JSON.stringify(lost)), given("W-10 one button deletes them, and it can be undone", left === 0 && gone === "" && again === back, "deleted, brought back, deleted"), given("W-10 nothing was asked of any other address", outside.length === 0, outside.length ? cut(outside[0]) : "no request"),
      given("W-11 no sideways scroll at 375 px, every control has a name, and the result is a status", phone.over <= 0 && !phone.bare && phone.says === "status", `${phone.over} px, ${phone.bare} without a name`), given("W-01 when and why begin on the first screen of a phone", phone.why, "375 by 812 px"), given("where the browser will not copy, the text is marked in a box", hand, hand ? "marked" : "not marked"), given("W-11 the keyboard reaches every part", keys, "tabbed from the first part to the text")];
  },
  async "WB-K6"({ go, page, kommune, without, outside }) {
    await go("arbeidsbenk/" + without); await page.locator("a[href*='/omrade-omsorg']").first().click().catch(() => page.locator("a[href*='/omrade-']").first().click()); await ready(page);
    const held = await page.evaluate(async () => { const id = document.querySelector("#wb-area") ? document.querySelector("#wb-area").value : null, area = decodeURIComponent(location.hash).split("omrade-")[1].split("/")[0], rows = (await api("/service-ideas")).data; return rows.filter(r => r.areas.some(a => a === "all" || a === id || a.endsWith(":" + area))).map(r => ({ title: r.title, gives: r.gives, costs: r.costs, examples: r.examples })); });
    const box = "input[aria-label^='Ta med i teksten: ']", ideas = page.locator("#wb-alternativene .ki .wb-alt"), none = await page.locator("#wb-alternativene .ki " + box + ":checked").count(), titles = await ideas.locator("h4").allTextContents(), before = await copied(page);
    await page.evaluate(() => document.querySelectorAll("#wb-alternativene details").forEach(d => { d.open = true; }));
    const cards = await ideas.evaluateAll(all => all.map(c => ({ text: c.textContent, links: [...c.querySelectorAll("a[href^='https:']")].map(a => a.getAttribute("href")), head: c.closest(".ki").querySelector(".ki-head").textContent })));
    const first = held.find(h => h.examples.length) || held[0], tick = page.getByLabel("Ta med i teksten: " + first.title, { exact: true }); await tick.check(); await page.locator(".wb-choice label", { hasText: first.title }).first().click();
    const text = await copied(page), j = judge(text.plain), e = first.examples[0], line = w => j.said.find(x => x.l.startsWith(w));
    await tick.uncheck(); const undone = await page.locator(BENCH).innerText();
    await page.setViewportSize({ width: 375, height: 812 }); await page.waitForTimeout(200); const over = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    await toCase(go, page, kommune); await page.locator("#wb-area").selectOption(""); await page.waitForTimeout(200);   // a case about more than one service, before the reader has chosen
    const open = await page.evaluate(async () => { const rows = (await api("/service-ideas")).data, note = [...document.querySelectorAll("#wb-alternativene p")].map(x => x.textContent).find(x => /^Vi viser forslag for/.test(x)) || "", near = [...document.querySelectorAll("#wb-area option")].filter(o => o.value && note.toLowerCase().includes(o.textContent.toLowerCase())).map(o => o.value);
      const shown = [...document.querySelectorAll("#wb-alternativene .wb-alt h4")].map(h => rows.find(i => i.title === h.textContent)).filter(Boolean), every = shown.map(i => i.areas.includes("all")); return { note, near, right: shown.length === rows.filter(i => i.areas.includes("all") || i.areas.some(a => near.includes(a))).length, order: every.lastIndexOf(false) < (every.includes(true) ? every.indexOf(true) : every.length) }; });
    return [given("every idea the build has for the area is on the page, once", held.length > 0 && titles.length === held.length && held.every(h => titles.filter(t => t === h.title).length === 1), titles.length + " of " + held.length), given("W-03 each says what speaks for and against", held.every((h, i) => cards.some(c => c.text.includes(h.gives) && c.text.includes(h.costs))), held.length + " ideas"),
      given("W-02 each stands in AI's frame with the model, the date and «Ikke validert»", cards.every(c => /KI/.test(c.head) && /\d{4}/.test(c.head) && /Ikke validert/.test(c.head)), cards.length + " cards"), given("W-14 who has done it stands with a link to the page that says so, the day AI read it, and whether it was measured", held.every(h => h.examples.every(x => cards.some(c => c.text.includes(x.who) && /lest av KI \d/.test(c.text) && c.text.includes(x.measured || "Vi fant ikke at virkningen er målt.") && c.links.some(l => l === x.source.url || decodeURI(l) === decodeURI(x.source.url))))), held.reduce((n, h) => n + h.examples.length, 0) + " examples"),
      given("a case with no area chosen shows the ideas for the services its own figures are about, first, and says so", open.right && open.order && (open.near.length > 0 || !open.note), cut(open.note || "the case's figures are about none of them, and only the ideas for every service are shown")),
      given("W-04 none is in the text before the reader takes it in", none === 0 && !titles.some(t => before.plain.includes(t)), none + " chosen at first"),
      given("the one taken in stands in the text as AI's proposal, for and against, with what others did", !!line("Forslag fra KI (") && text.plain.includes(first.title + " (forslag fra KI)") && text.plain.includes(first.gives) && text.plain.includes(first.costs) && (!e || (text.plain.includes("Gjengitt av KI fra kilden: " + e.who) && text.plain.includes(e.source.title.replace(/\.$/, "")))), cut(first.title)),
      given("the reader can recommend it, and the text still says that AI proposed it", text.plain.includes("Vi anbefaler «" + first.title + "» (forslag fra KI)."), "said"), given("taken out again it is gone, and so is the recommendation", !undone.includes(first.title) && /Innstillingen er ikke fylt ut/.test(undone), "gone"), ...text.checks, ...j.checks,
      given("W-11 no sideways scroll at 375 px with every list open", over <= 0, over + " px"), given("W-10 no other address was asked", !outside.length, outside.length ? cut(outside[0]) : "none")];
  },
};
// The forms of one agency (Registerenheten i Brønnøysund, which is in the register and in the tests' own build).
const AGENCY = "974760673", VERDICT = /\b(opphevet|ugyldig|ulovlig|uten hjemmel|mangler hjemmel)\b/i;
const verdicts = rows => rows.filter(l => VERDICT.test(l) && !/betyr ikke at/.test(l));
async function toForm(go, page) {   // from the agency's list to the first form with a basis that is not in the data
  await go("arbeidsbenk/skjema"); await page.locator("#wb-etat").selectOption(AGENCY); await page.locator("#view .list li").first().waitFor();
  const at = await page.evaluate(() => location.hash), rows = await page.locator("#view section.group .list li").allInnerTexts(), says = await page.locator("#view section.group > p").first().innerText();
  await page.locator("#view section.group .list a").first().click(); await ready(page);
  return { at, rows, says };
}
// From the words a reader would type to the section's own workbench.
async function toSection(go, page, words, home = "arbeidsbenk/paragraf") {
  await go(home); await page.locator("#wb-paragraf").fill(words); await page.locator("#wb-paragraf").press("Enter"); await ready(page);
  return page.evaluate(() => decodeURIComponent(location.hash.slice(1)));
}
// The parties at Stortinget by name. None of them is ever told what to do; what a source calls a case is the source's own.
const PARTY = /(?<!\p{L})(Arbeiderpartiet|Fremskrittspartiet|Senterpartiet|Sosialistisk Venstreparti|Kristelig Folkeparti|Miljøpartiet|Høyre|Venstre|Rødt|Ap|FrP|Sp|SV|KrF|MDG)(?!\p{L})/u;
const STEPS_AT_STORTINGET = ["Spørre statsråden", "Be om en utredning", "Foreslå en endring"], NOTE_WORDS = 700;
const WAYS = ["Endre regelen", "Veiledning", "Penger", "Avtale med kommunene", "En smalere regel"];
Object.assign(WALKS, {
  async "WB-U1"({ go, page, outside, section }) {
    const at = await toSection(go, page, section), id = at.split("/")[2], none = await nothingChosen(page);
    const head = await page.evaluate(() => ({ h1: document.querySelector("#view h1").textContent, facts: [...document.querySelectorAll("#wb-saken .wb-facts li")].map(l => l.textContent), seen: document.querySelector("#wb-saken .wb-facts li").getBoundingClientRect().bottom < innerHeight }));
    // What the page tells, held against the build's own answers for the section.
    const held = await page.evaluate(async id => { const path = "/sections/" + encodeURIComponent(id), rows = []; for (let after = null, one = true; one || after; one = false) { const part = await api(path + "/referred-by", { limit: 200, after }); rows.push(...part.data); after = part.page.next_after; }
      const under = new Map(rows.filter(r => r.type === "HJEMLER").map(r => [r.from_document_id, docName(r.from_document_title, r.from_document_short_title)])), areas = (await api(path + "/service-areas")).data, services = (await api(path + "/service-types")).data;
      return { rules: [...under.values()], places: new Set(rows.filter(r => r.type === "HENVISER_TIL").map(r => r.from_section_id || r.from_document_id)).size, costs: areas.flatMap(a => a.cost_lines.map(l => l.label)), services: services.map(s => s.label) }; }, id);
    const layers = await page.locator("#wb-analysen .wb-layer").evaluateAll(rows => rows.map(r => ({ says: r.querySelector("summary").textContent, n: r.querySelector("summary strong").textContent, list: r.querySelectorAll(".list > li").length, loose: [...r.querySelectorAll("details li, details p")].filter(e => /KI har (også )?(koblet|funnet) \d/.test(e.textContent) && !e.closest(".ki")).length })));
    const text = await copied(page), j = judge(text.plain), line = (label, words) => j.said.find(x => x.label === label && words.test(x.l)), rules = (line("Fakta", /oppgir paragrafen som hjemmel: /) || { l: "" }).l;
    await page.getByLabel("Ta med i teksten: steder i regelverket som viser til paragrafen").uncheck(); const less = await page.locator(BENCH).innerText();
    await page.getByLabel("Ta med i teksten: steder i regelverket som viser til paragrafen").check(); await page.getByLabel("Hva skal endringen føre til?").fill("Prøvemål <b>her</b>"); const more = await copied(page);
    await page.waitForTimeout(500); await page.reload(); await ready(page); const back = await page.getByLabel("Hva skal endringen føre til?").inputValue();
    await page.setViewportSize({ width: 375, height: 812 }); await page.waitForTimeout(200); const phone = await page.evaluate(() => { document.querySelectorAll(".wb details").forEach(d => { d.open = true; }); return { over: document.documentElement.scrollWidth - innerWidth, bare: [...document.querySelectorAll(".wb input, .wb select, .wb textarea:not([hidden])")].filter(e => !e.labels.length && !e.getAttribute("aria-label")).length }; });
    await go("arbeidsbenk/paragraf"); const drafts = await page.locator("#view .group", { hasText: "Utkast i denne nettleseren" }).locator(".list a").count(); await go("arbeidsbenk/paragraf/" + encodeURIComponent("section:1814-05-17:finnes-ikke")); const gone = await page.locator("#view .note").first().innerText();
    return [given("W-01 the question, the section and what rests on it stand on the first screen", /Hvem blir berørt/.test(head.h1) && head.seen && head.facts.length > 1 && none === 0, cut(head.facts.slice(0, 2).join(" · "))),
      given("the counts on the page are the build's own", layers.length > 8 && layers[0].n === String(held.rules.length) && layers[1].n === String(held.places) && layers[1].list === held.places, layers.slice(0, 2).map(l => cut(l.says)).join(" · ")),
      given("W-02 everything AI has read out stands in AI's frame, and its label follows into the text", !layers.some(l => l.loose) && (!held.services.length || Boolean(line("Analyse fra KI", /KI har koblet/))), held.services.length + " services"),
      given("the text names every regulation issued under the section", held.rules.length > 0 && held.rules.slice(0, 30).every(r => rules.includes(r)), held.rules.length + " regulations"), given("the text names the services tied to the section", held.services.length > 0 && held.services.every(s => text.plain.includes(s)), held.services.length + " services"),
      given("the text has what the kommuner spent, and says that the figure is for the service area", held.costs.length > 0 && Boolean(line("Regnestykke fra Forvaltningstvilling Norge", /Kommunene brukte til sammen .+ netto på «/)) && /Tallene gjelder hele tjenesteområdet i kommunenes regnskap, ikke paragrafen/.test(text.plain), held.costs.length + " lines of cost"),
      given("W-09 the text says what is not in the data, and that the lists do not show what a change will lead to", /Hva en ny regel vil koste\./.test(text.plain) && /De viser ikke hva en endring vil føre til/.test(text.plain) && /Lokale forskrifter/.test(text.plain), "said"),
      given("what only the reader knows is open in words, under the question it belongs to", ["hva problemet er", "hva dere vil oppnå", "hvilke prinsipielle spørsmål tiltakene reiser", "hvilket tiltak dere anbefaler", "hva som må være på plass for at tiltaket skal virke"].every(w => j.body.includes("Må fylles ut av dere: " + w + ".")), "five open parts"),
      given("a list that is taken out is gone from the text, and the text says so", /Dere har tatt ut disse listene: steder i regelverket/.test(less) && !/ viser til paragrafen: /.test(less), "one list"), given("W-08 the reader's words stand under the reader's own label, and are there after a reload", more.plain.includes("Vår tekst, målet: Prøvemål <b>her</b>") && back === "Prøvemål <b>her</b>" && drafts === 1, back),
      ...text.checks, ...j.checks, given("an address that leads to no section says so, and offers to find one", /Vi fant ikke paragrafen/.test(gone), cut(gone)), given("W-10 no other address was asked", !outside.length, outside.length ? cut(outside[0]) : "none"), given("W-11 no sideways scroll at 375 px with every list open, and every control has a name", phone.over <= 0 && !phone.bare, `${phone.over} px, ${phone.bare} without a name`)];
  },
  async "WB-U2"({ go, page, outside, section }) {
    const at = await toSection(go, page, section), none = await nothingChosen(page), open = await copied(page);
    const cards = await page.locator("#wb-alternativene .wb-alt").evaluateAll(all => all.map(c => { const ai = c.querySelector(".ki"), after = [...c.querySelectorAll("h4")].find(h => h.textContent === "Om denne paragrafen"); return { title: c.querySelector("h3").textContent, sides: ai ? [...ai.querySelectorAll("h4")].map(h => h.nextElementSibling.querySelectorAll("li").length) : [], linked: ai ? [...ai.querySelectorAll(".wb-claims li")].every(l => l.querySelector("a[href^='https:']")) : false, mark: ai ? ai.querySelector(".ki-head").textContent : "", own: after ? after.nextElementSibling.textContent : "", inside: after ? !!after.closest(".ki") : null }; }));
    const parts = open.plain.split("\n2. HVILKE TILTAK ER RELEVANTE?")[1].split("\n3. HVILKE PRINSIPIELLE")[0].split("\n\n").map(p => p.trim().split("\n")), of = t => (parts.find(p => p[0] === t) || []).slice(1), full = t => of(t).some(l => l.startsWith("Forslag fra KI, for: ")) && of(t).some(l => l.startsWith("Forslag fra KI, mot: ")), tied = WAYS.filter(t => full(t) && of(t).some(l => /^(Fakta|Regnestykke fra Forvaltningstvilling Norge|Funnet av et program|Mulig plikt, ikke validert): /.test(l)));
    const narrow = page.locator("#wb-alternativene .wb-alt").nth(5); await narrow.locator("summary").click(); await narrow.getByLabel("Hva taler for?").fill("Prøvegrunn for"); await narrow.getByLabel("Hva taler mot?").fill("Prøvegrunn mot");
    await page.locator("#wb-alternativene .wb-alt").nth(3).getByRole("checkbox").uncheck(); await page.locator(".wb-choice").getByLabel("En smalere regel").check(); await page.getByLabel("Hvorfor?").fill("Prøvebegrunnelse");
    const text = await copied(page), j = judge(text.plain), own = w => j.said.some(x => x.label === "Vår tekst" && x.l.includes(w));
    const file = url => url.pathname.endsWith("/change_alternatives.json"); await page.route(file, r => r.fulfill({ status: 404, body: "" })); await go("arbeidsbenk/paragraf"); await go(at.split("/").slice(0, 2).join("/") + "/" + encodeURIComponent(at.split("/")[2])); await page.reload(); await ready(page); await page.unroute(file);
    const bare = { note: await page.locator("#wb-alternativene .note").first().innerText(), text: await page.locator(BENCH).innerText(), kept: await page.getByLabel("Hvorfor?").inputValue() };
    return [given("W-03 at least two alternatives besides no change have both for and against, and stand beside this section's own facts", tied.length >= 2, tied.join(", ") || "none"), given("every alternative says what the data has of this section, or that it has nothing", cards.slice(0, 6).every(c => c.own.length > 10 && c.inside === false), cards.length + " cards"),
      given("W-02 what AI has written stands in its frame, with the model, the day and that nobody has checked it, and each statement leads to its source", cards.slice(0, 6).every(c => c.sides.length === 2 && c.sides.every(n => n > 0) && c.linked && /Forslag fra KI.*\d\.\d.*Ikke validert/.test(flat(c.mark))), cut(cards[0].mark)), given("W-04 nothing is chosen beforehand, and the order is said not to be a ranking", none === 0 && /Må fylles ut av dere: hvilket tiltak dere anbefaler/.test(open.plain) && /Rekkefølgen er ikke en rangering/.test(open.plain), none + " chosen at first"),
      given("an alternative that is taken out is gone from the text", full("Penger") && !text.plain.includes("\nPenger\n"), "Penger"), given("W-08 the reader's words and choice stand under the reader's own label", ["Prøvegrunn for", "Prøvegrunn mot", "Vi anbefaler «En smalere regel».", "Prøvebegrunnelse"].every(own), "all four"), ...text.checks, ...j.checks,
      given("W-13 without AI's text the page says so, the rest works, and the text asks the reader for the reasons", /KI har ikke skrevet/.test(bare.note) && !/Forslag fra KI/.test(bare.text) && /Må fylles ut av dere: hva som taler for og mot/.test(bare.text) && bare.kept === "Prøvebegrunnelse", cut(bare.note)), given("W-10 no other address was asked", !outside.length, outside.length ? cut(outside[0]) : "none")];
  },
  async "WB-S1"({ go, page, outside, changed }) {
    const at = await toSection(go, page, changed, "arbeidsbenk/stortinget"), id = at.split("/")[2], none = await nothingChosen(page);
    const head = await page.evaluate(() => ({ h1: document.querySelector("#view h1").textContent, facts: document.querySelectorAll("#wb-saken .wb-facts li").length, seen: document.querySelector("#wb-saken .wb-facts li").getBoundingClientRect().bottom < innerHeight }));
    // What the page tells, held against the build's own answers for the section.
    const held = await page.evaluate(async id => { const path = "/sections/" + encodeURIComponent(id), rows = (await api(path + "/changes")).data.filter(r => r.marked_by_act || !["commencement", "reference", "changed_the_amending_act"].includes(r.role)), acts = rows.filter((r, i) => rows.findIndex(x => x.act_id === r.act_id) === i);
      const refs = []; for (let after = null, one = true; one || after; one = false) { const part = await api(path + "/referred-by", { limit: 200, after }); refs.push(...part.data); after = part.page.next_after; }
      return { acts: acts.map(r => ({ date: r.act_date, words: actWords(r.act_href || r.act_id.replace("law:", "lov/")), behind: r.origin ? r.origin.named.map(n => n.text) : [], decision: r.origin ? r.origin.law_decision_url : null })), places: new Set(refs.filter(r => r.type === "HENVISER_TIL").map(r => r.from_section_id || r.from_document_id)).size }; }, id);
    const shown = await page.locator("#wb-analysen ol.wb-facts > li").evaluateAll(all => all.map(l => ({ text: l.textContent, links: [...l.querySelectorAll("a")].map(a => a.href) }))), text = await copied(page), j = judge(text.plain), part = text.plain.split("\n2. HVA HAR ENDRET PARAGRAFEN?")[1].split("\n3. HVA HENGER")[0];
    const newest = held.acts.slice(0, 3), told = Number((/Teksten er på ([\d\s\u00a0]+) ord/.exec(await page.locator("#wb-teksten").innerText()) || ["", ""])[1].replace(/\D/g, "")), counted = j.body.join(" ").split(/\s+/).filter(w => /[\p{L}\d]/u.test(w)).length;
    const box = page.getByLabel("Ta med i notatet: steder i regelverket som viser til paragrafen"); await box.check(); const more = await page.locator(BENCH).innerText(); await box.uncheck();
    const all = page.getByLabel("Ta med alle endringene i notatet"); if (held.acts.length > 3) await all.check(); const whole = await page.locator(BENCH).innerText(); if (held.acts.length > 3) await all.uncheck();
    await page.getByLabel("Hva gjelder saken, og hvorfor tar dere den opp?").fill("Prøvesak <b>her</b>"); await page.waitForTimeout(500); await page.reload(); await ready(page); const back = await copied(page);
    await page.setViewportSize({ width: 375, height: 812 }); await page.waitForTimeout(200); const phone = await page.evaluate(() => { document.querySelectorAll(".wb details").forEach(d => { d.open = true; }); return { over: document.documentElement.scrollWidth - innerWidth, bare: [...document.querySelectorAll(".wb input, .wb select, .wb textarea:not([hidden])")].filter(e => !e.labels.length && !e.getAttribute("aria-label")).length }; });
    await go("arbeidsbenk/stortinget"); const drafts = await page.locator("#view .group", { hasText: "Utkast i denne nettleseren" }).locator(".list a").count(); await go("arbeidsbenk/stortinget/" + encodeURIComponent("section:1814-05-17:finnes-ikke")); const gone = await page.locator("#view .note").first().innerText();
    const inOrder = held.acts.every((a, i) => !i || a.date <= held.acts[i - 1].date), refers = l => new RegExp("^Fakta: " + held.places + " sted(er)? i \\d+ lov").test(l);
    return [given("W-01 the question and the section stand on the first screen, and nothing is chosen", /Hva vil dere spørre om/.test(head.h1) && head.seen && head.facts > 1 && none === 0, cut(head.h1)),
      given("every act that has changed the section is on the page, newest first, with the proposal, the recommendation and the decision behind it", held.acts.length > 0 && inOrder && shown.length === held.acts.length && held.acts.every((a, i) => shown[i].text.toLowerCase().includes(a.words) && a.behind.every(b => shown[i].text.includes(b)) && (!a.decision || shown[i].links.includes(a.decision))), shown.length + " of " + held.acts.length),
      given("the note has the newest changes in the same order, each with the decision behind it", newest.every((a, i) => part.toLowerCase().indexOf(a.words) >= 0 && (!i || part.toLowerCase().indexOf(a.words) > part.toLowerCase().indexOf(newest[i - 1].words)) && a.behind.every(b => part.includes(b))), newest.map(a => a.words).join(", ")),
      given("the note says how many changes are left out, and has them all when the reader asks", held.acts.length <= 3 || (/eldre endring(er)? er ikke tatt med her/.test(part) && held.acts.every(a => whole.toLowerCase().includes(a.words))), held.acts.length + " changes"), given("the note says that the data does not say what a change was", /Dataene sier ikke hva hver endring gikk ut på/.test(part), "said"),
      given("the note has what refers to the section, by the build's own count", held.places > 0 ? j.body.some(refers) : !/ viser til paragrafen/.test(text.plain), held.places + " places"), given("what the reader ticks comes in whole, and is not there before", held.places === 0 || (/ viser til paragrafen: /.test(more) && !/ viser til paragrafen: /.test(text.plain)), "one list"),
      given("the note is short, and the page tells its length", counted <= NOTE_WORDS && Math.abs(told - counted) <= 5, counted + " words, told " + told), given("W-12 no party is named by the page", !j.body.some(l => !l.startsWith("Fakta: ") && PARTY.test(l)), "none"), given("W-08 the reader's words stand under the reader's own label, and are there after a reload", back.plain.includes("Vår tekst, saken: Prøvesak <b>her</b>") && drafts === 1, drafts + " draft"),
      ...text.checks, ...j.checks, given("an address that leads to no section says so, and offers to find one", /Vi fant ikke paragrafen/.test(gone), cut(gone)), given("W-10 no other address was asked", !outside.length, outside.length ? cut(outside[0]) : "none"), given("W-11 no sideways scroll at 375 px with every list open, and every control has a name", phone.over <= 0 && !phone.bare, `${phone.over} px, ${phone.bare} without a name`)];
  },
  async "WB-S2"({ go, page, outside, changed }) {
    const at = await toSection(go, page, changed, "arbeidsbenk/stortinget"), none = await nothingChosen(page), open = await copied(page), ticks = await page.locator("#wb-alternativene input[aria-label^='Ta med spørsmålet']:checked").count();
    const asked = await page.locator("#wb-alternativene .wb-alt", { hasText: "Dette sier ikke dataene" }).evaluateAll(all => all.map(c => { const ai = c.querySelector(".ki"), gap = [...c.querySelectorAll("p")].filter(e => !e.closest(".ki") && !e.closest(".wb-facts")).map(e => e.textContent).join(" "); return { gap, question: ai ? ai.querySelector(".ki-body p").firstChild.textContent : "", mark: ai ? ai.querySelector(".ki-head").textContent : "", linked: ai ? !!ai.querySelector("a[href^='https:']") : false }; }));
    const parts = open.plain.split("\n4. HVA KAN DERE GJØRE?")[1].split("\n5. SPØRSMÅL")[0].split("\n\n").map(p => p.trim().split("\n")), of = t => (parts.find(p => p[0] === t) || []).slice(1), full = STEPS_AT_STORTINGET.filter(t => of(t).some(l => l.startsWith("Forslag fra KI, for: ")) && of(t).some(l => l.startsWith("Forslag fra KI, mot: ")));
    const boxes = page.locator("#wb-alternativene input[aria-label^='Ta med spørsmålet']"); await boxes.nth(0).check(); await boxes.nth(1).check(); await page.getByLabel("Hva vil dere spørre om selv?").fill("Prøvespørsmål?");
    await page.getByLabel("Ta med i teksten: Be om en utredning").uncheck(); await page.locator(".wb-choice").getByLabel("Spørre statsråden").check(); await page.getByLabel("Hvorfor?").fill("Prøvebegrunnelse");
    const text = await copied(page), j = judge(text.plain), own = w => j.said.some(x => x.label === "Vår tekst" && x.l.includes(w)), five = text.plain.split("\n5. SPØRSMÅL TIL STATSRÅDEN")[1].split("\n6. VÅRT FORSLAG")[0].split("\n"), put = asked.slice(0, 2).map(q => { const i = five.findIndex(l => l.startsWith("Forslag fra KI, spørsmål: " + q.question.trim())); return i >= 0 && five.slice(i + 1).some(l => l === "Grunnen til å spørre: " + q.gap); });
    const file = url => url.pathname.endsWith("/background_texts.json"); await page.route(file, r => r.fulfill({ status: 404, body: "" })); await go(at.split("/").slice(0, 2).join("/") + "/" + encodeURIComponent(at.split("/")[2])); await page.reload(); await ready(page); await page.unroute(file);
    const bare = { note: await page.locator("#wb-alternativene .note").first().innerText(), page: await page.locator("#wb-alternativene").innerText(), text: await page.locator(BENCH).innerText() };
    return [given("W-03 at least two ways forward besides keeping the rule have both for and against", full.length >= 2, full.join(", ") || "none"), given("at least two questions, each beside what the data does not say of the section", asked.filter(q => q.question.includes("?") && q.gap.length > 20).length >= 2, asked.length + " questions"),
      given("W-02 every question stands in AI's frame, with the model, the day and that nobody has checked it, and leads to its source", asked.every(q => q.linked && /Forslag fra KI.*\d\.\d.*Ikke validert/.test(flat(q.mark))), cut(asked[0] && asked[0].mark)), given("W-04 no question and no way is chosen beforehand, and the text says what the reader must fill in", none === 0 && ticks === 0 && /Må fylles ut av dere: hvilke spørsmål dere vil stille/.test(open.plain) && /Må fylles ut av dere: hva dere foreslår/.test(open.plain) && /Rekkefølgen er ikke en rangering/.test(open.plain), none + ticks + " chosen at first"),
      given("a question the reader picks stands in the note with the reason for asking it", put.length === 2 && put.every(Boolean), put.length + " picked"), given("a way that is taken out is gone from the note", !text.plain.includes("\nBe om en utredning\n"), "Be om en utredning"), given("W-08 the reader's words and choice stand under the reader's own label", ["Prøvespørsmål?", "Vi foreslår «Spørre statsråden».", "Prøvebegrunnelse"].every(own), "all three"),
      given("W-12 no party is advised", !j.body.some(l => !l.startsWith("Fakta: ") && PARTY.test(l)) && !PARTY.test(bare.page.replace(/Fakta.*/g, "")), "none is named"), ...text.checks, ...j.checks,
      given("W-13 without AI's text the page says so, still says what the data lacks, and has nothing marked as AI's proposal", /KI har ikke skrevet/.test(bare.note) && /KI har ikke skrevet spørsmål/.test(bare.page) && /Dette sier ikke dataene/.test(bare.page) && !/Forslag fra KI/.test(bare.text) && /Prøvespørsmål\?/.test(bare.text), cut(bare.note)), given("W-10 no other address was asked", !outside.length, outside.length ? cut(outside[0]) : "none")];
  },
  async "WB-N1"({ go, page, outside }) {
    await go("arbeidsbenk/naering");
    const shown = await page.locator("#view section.group:not(:has(form)) li").evaluateAll(all => all.map(l => ({ id: decodeURIComponent(l.querySelector("a").getAttribute("href").split("/").pop()), text: l.textContent, day: (l.querySelector(".tag") || { textContent: "" }).textContent, group: l.closest("section").querySelector("h2").textContent })));
    // What the page tells, held against the build's own answers: the sections, the forms on each, and Lovdata's note under it.
    const held = await page.evaluate(async () => { const rows = (await everyRow("/changed-sections", { on: "forms" })).data, links = (await everyRow("/form-links")).data;
      return Promise.all(rows.map(async r => ({ id: r.section_id, forms: links.filter(l => l.to_id === r.section_id).map(l => l.form_title), notes: (await api("/sections/" + encodeURIComponent(r.section_id) + "/changes")).data.map(x => x.note || "").join(" ") }))); });
    const MONTH = ["jan", "feb", "mars", "apr", "mai", "juni", "juli", "aug", "sep", "okt", "nov", "des"], of = id => held.find(h => h.id === id), inNote = s => { const [d, m, y] = s.day.split(".").map(Number); return new RegExp("(i kraft|ikr\\.?) " + d + "\\.? " + MONTH[m - 1] + "\\p{L}* " + y, "u").test(of(s.id).notes); };
    const time = s => { const [d, m, y] = s.day.split(".").map(Number); return new Date(y, m - 1, d); }, dated = shown.filter(s => s.day), ahead = s => s.group.startsWith("Gjelder fra en dato som kommer");
    await page.locator("#view section.group:not(:has(form)) li a").first().click(); await ready(page); const head = await page.evaluate(() => ({ h1: document.querySelector("#view h1").textContent, when: document.querySelector(".wb-when").textContent, seen: document.querySelector(".wb-when").getBoundingClientRect().bottom < innerHeight }));
    await go("arbeidsbenk/naering/" + encodeURIComponent("section:1814-05-17:finnes-ikke")); const gone = await page.locator("#view .note").first().innerText();
    return [given("every changed section a form rests on is on the list, once", held.length > 0 && shown.length === held.length && held.every(h => shown.some(s => s.id === h.id)), shown.length + " of " + held.length), given("each has the form or the number of forms, by its name in the register", shown.every(s => of(s.id).forms.some(t => s.text.includes(t))), cut(shown[0] && shown[0].text)),
      given("a day on the list is one Lovdata's note under that section gives, and not the law's", dated.every(inNote), dated.length + " with a day"), given("a section without a day of its own says so", shown.filter(s => !s.day).every(s => s.group.startsWith("Datoen er ikke satt") || /ingen egen dato|ulik dato/.test(s.text)), shown.length - dated.length + " without"),
      given("what is still to come stands apart from what applies already", dated.every(s => ahead(s) === (time(s) > new Date())), shown.filter(ahead).length + " to come"), given("W-01 the question and when the change applies stand on the first screen", /Hvem skal dere varsle/.test(head.h1) && /^Når: ./.test(head.when) && head.seen, cut(head.h1 + " · " + head.when)),
      given("an address that leads to no section says so", /Vi fant ikke paragrafen/.test(gone), cut(gone)), given("W-10 no other address was asked", !outside.length, outside.length ? cut(outside[0]) : "none")];
  },
  async "WB-N2"({ go, page, outside }) {
    await go("arbeidsbenk/naering"); await page.locator("#view section.group:not(:has(form)) li a").first().click(); await ready(page);
    const at = await page.evaluate(() => location.hash.slice(1)), none = await nothingChosen(page), open = await copied(page), when = (await page.locator(".wb-when").innerText()).replace(/^Når: /, ""), forms = await page.locator("#wb-analysen .wb-alt h4").allInnerTexts(), lacks = await page.locator(".wb-missing").innerText();
    await page.getByLabel("Hva går endringen ut på?").fill("Prøveendring"); await page.getByLabel("Hva bør kunden gjøre?").fill("Prøveråd <b>her</b>"); await page.getByLabel("Når bør det være gjort?").fill("Prøvedag");
    await page.locator(".wb-choice").getByLabel("Varsle kundene nå").check(); await page.getByLabel("Hvorfor?", { exact: true }).fill("Prøvebegrunnelse"); const text = await copied(page), j = judge(text.plain), own = w => j.said.some(x => x.label === "Vår tekst" && x.l.includes(w));
    // Words that lay a duty on the client may stand only inside a quotation or the reader's own text.
    const duty = j.body.filter(l => !l.startsWith("Vår tekst") && /(?<!\p{L})((du|dere|kunden|virksomheten) (må|skal|plikter)|plikter å|er pålagt)(?!\p{L})/iu.test(l.replace(/«[^»]*»/g, "")));
    const take = page.locator("#wb-analysen input[type=checkbox]").first(); await take.uncheck(); const less = await page.locator(BENCH).innerText(); await take.check();
    await page.locator(".wb-choice").getByLabel("Vente med varselet").check(); const wait = await page.locator(".wb-missing").innerText();
    await page.locator(".wb-choice").getByLabel("Spørre etaten først").check(); await page.locator("#wb-alternativene input[aria-label^='Ta med spørsmålet']").first().check(); const ask = await copied(page), k = judge(ask.plain), sides = await page.locator("#wb-alternativene .wb-alt .ki").evaluateAll(all => all.filter(e => /Taler for/.test(e.textContent) && /Taler mot/.test(e.textContent) && /Ikke validert/.test(e.textContent) && e.querySelector("a[href^='https:']")).length);
    await page.waitForTimeout(500); const file = url => url.pathname.endsWith("/notice_texts.json"); await page.route(file, r => r.fulfill({ status: 404, body: "" })); await page.reload(); await ready(page); await page.unroute(file); const bare = { note: await page.locator("#wb-alternativene .note").first().innerText(), text: await page.locator(BENCH).innerText(), missing: await page.locator(".wb-missing").innerText() };
    await page.setViewportSize({ width: 375, height: 812 }); await page.waitForTimeout(200); const phone = await page.evaluate(() => { document.querySelectorAll(".wb details").forEach(d => { d.open = true; }); return { over: document.documentElement.scrollWidth - innerWidth, bare: [...document.querySelectorAll(".wb input, .wb select, .wb textarea:not([hidden])")].filter(e => !e.labels.length && !e.getAttribute("aria-label")).length }; });
    return [given("the notice has the day the change applies from, as the page says it", text.plain.includes("Fakta: " + when.replace(/\.$/, "")), cut(when)), given("it names every form that rests on the section, and where each comes from", forms.length > 0 && forms.every(f => j.body.includes(f.trim())) && j.body.filter(l => /^Fakta: Skjemaet kommer fra /.test(l)).length === forms.length, forms.length + " forms"),
      given("it says that a form need not be changed, and that it does not say what the client's duty is", /Det betyr ikke at skjema(et|ene) blir endret/.test(text.plain) && /sier ikke hva du har plikt til/.test(text.plain), "said"), given("nothing but the reader's own words says what a client must do", !duty.length, duty.length ? cut(duty[0]) : "none"),
      given("W-13 no word of AI's stands in the notice to a client", !j.said.some(x => /KI/.test(x.label)), "none"), given("W-08 the reader's words stand under the reader's own label", ["Prøveendring", "Prøveråd <b>her</b>", "Prøvedag"].every(own), "all three"), given("why the reader chose this stays out of the text, and the page says so", !text.plain.includes("Prøvebegrunnelse") && /De blir ikke med i teksten/.test(await page.locator("#wb-alternativene").innerText()), "out"),
      given("W-04 nothing is chosen beforehand, and the page says what is lacking", none === 0 && /Dere har ikke valgt/.test(lacks) && /hva kunden bør gjøre/.test(lacks) && /Må fylles ut av dere: hva kunden bør gjøre/.test(open.plain), none + " chosen at first"), given("W-03 each way has for and against in AI's frame, with sources", sides === 4, sides + " ways"),
      given("a form that is taken out is gone, and the text says that one is", !less.split("\n").includes(forms[0]) && (forms.length === 1 ? /Dere har tatt ut alle skjemaene/ : /Dere har tatt ut 1 skjema/).test(less), cut(forms[0])), given("a reader who waits is told not to send it yet", /Send ikke varselet ennå/.test(wait), cut(wait)),
      given("a reader who asks the agency gets a letter to it, with the question marked as AI's and who wrote it", k.lines[0] === "SPØRSMÅL TIL ETATEN (UTKAST)" && /\nTil: ./.test(ask.plain) && k.said.some(x => x.label === "Forslag fra KI") && /er skrevet av .+\. Ingen fagperson har validert den\./.test(ask.plain), k.lines[0]), ...text.checks, ...j.checks, ...k.checks,
      given("without AI's text the page says so, and the letter asks the reader for the question", /KI har ikke skrevet/.test(bare.note) && !/Forslag fra KI/.test(bare.text) && /hva dere vil spørre om/.test(bare.missing), cut(bare.note)), given("W-10 no other address was asked", !outside.length, outside.length ? cut(outside[0]) : "none"),
      given("W-11 no sideways scroll at 375 px with every list open, and every control has a name", at.startsWith("arbeidsbenk/naering/") && phone.over <= 0 && !phone.bare, `${phone.over} px, ${phone.bare} without a name`)];
  },
  async "WB-F1"({ go, page }) {
    const { at, rows, says } = await toForm(go, page), told = Number((/^(\d+) av \d+ skjema/.exec(says) || [])[1]);
    const head = await page.evaluate(() => ({ h1: document.querySelector("#view h1").textContent, when: document.querySelector(".wb-when").textContent, seen: document.querySelector("#wb-saken .wb-facts li").getBoundingClientRect().top < innerHeight })), facts = await page.locator("#wb-saken .wb-facts li").allInnerTexts();
    await go(at.slice(1)); const again = await page.locator("#view section.group .list li").count(); await go("arbeidsbenk/skjema"); const kept = await page.locator("#wb-etat").inputValue();
    return [given("every form on the agency's list says which act the register leads to that is not in the data, or that we do not know", rows.length > 0 && rows.length === told && rows.every(r => /Oppgitt hjemmel finnes ikke i dataene: .*(lov|forskrift) \d+\.\d+\.\d{4} nr\. [1-9]|Vi vet ikke om oppgitt hjemmel finnes i dataene: \S/.test(r) && !/nr\. 0\b/.test(r)), rows.length + " forms, " + told + " told"),
      given("W-12 no form is said to be without a basis, and no basis to be repealed", !verdicts([...rows, ...facts, head.h1]).length, cut(verdicts([...rows, ...facts, head.h1])[0] || "none")), given("W-09 the list says what a missing basis does not mean", /betyr ikke at hjemmelen er opphevet, eller at skjemaet er uten hjemmel/.test(says), cut(says, 200)),
      given("the agency has an address of its own, and is remembered", again === rows.length && kept === AGENCY, at), given("W-01 the decision, when and what was found stand on the first screen of the form", /hjemmelen/.test(head.h1) && /^Når: /.test(head.when) && head.seen && /finnes ikke i dataene/.test(facts[0]), cut(head.h1 + " · " + head.when))];
  },
  async "WB-F2"({ go, page, outside }) {
    await toForm(go, page); const none = await nothingChosen(page), open = await page.locator(BENCH).innerText(), note = await page.locator("#wb-alternativene .note").first().innerText(), ways = await page.locator("#wb-alternativene .wb-alt").count();
    await page.locator("#wb-lov").fill("lov"); const law = page.locator("#wb-alternativene .wb-duty").first(); await law.waitFor(); const named = flat(await law.locator("label").innerText()); await law.locator("input").check();
    const correct = page.locator("#wb-alternativene .wb-alt").nth(1); await correct.locator("summary").click(); await correct.getByLabel("Hva taler for?").fill("Prøvegrunn for"); await correct.getByLabel("Hva taler mot?").fill("Prøvegrunn <b>mot</b>");
    await page.locator("#wb-alternativene .wb-alt").nth(4).getByRole("checkbox").uncheck(); await page.getByLabel("Når må det avgjøres?").fill("Prøvedato"); await page.locator(".wb-choice").getByLabel("Rette hjemmelen i registeret").check(); await page.getByLabel("Hvorfor?").fill("Prøvebegrunnelse");
    const text = await copied(page), j = judge(text.plain), own = w => j.said.some(x => x.label === "Vår tekst" && x.l.includes(w)), titles = ["Fortsette som i dag", "Rette hjemmelen i registeret", "Spørre én gang, sammen med en annen etat", "Forenkle skjemaet"];
    await page.waitForTimeout(500); await page.reload(); await ready(page); const back = await page.locator("#wb-alternativene .wb-duty input:checked").count() === 1 && await page.getByLabel("Hvorfor?").inputValue() === "Prøvebegrunnelse";
    await page.setViewportSize({ width: 375, height: 812 }); await page.waitForTimeout(200); const phone = await page.evaluate(() => ({ over: document.documentElement.scrollWidth - innerWidth, bare: [...document.querySelectorAll(".wb input, .wb select, .wb textarea:not([hidden])")].filter(e => !e.labels.length && !e.getAttribute("aria-label")).length }));
    return [given("W-04 nothing is proposed beforehand, and the text says so", none === 0 && /Forslaget er ikke fylt ut/.test(open), none + " chosen at first"), given("W-13 the page says that AI has written no proposal, and the text has no AI label", /KI har ikke skrevet forslag/.test(note) && !j.said.some(x => /KI/.test(x.label)), cut(note)),
      given("the message has the basis as stated, and what was found", j.said.some(x => x.label === "Fakta" && /Registeret oppgir denne hjemmelen: «/.test(x.l)) && j.said.some(x => x.label === "Funnet av et program" && /: Registeret viser til (lov|forskrift) \d+\.\d+\.\d{4}.* Den finnes ikke i dataene/.test(x.l)), cut((j.said.find(x => /finnes ikke i dataene/.test(x.l)) || {}).l)),
      given("the message says which day the register and the laws are from, or that it is not known", j.rows.length > 1 && j.rows.every(r => r && /\d{4}|Vi vet ikke/.test(r[5])), j.rows.length + " sources"), given("W-12 no basis is called repealed, and the form is not said to be without one", !verdicts(j.body).length, cut(verdicts(j.body)[0] || "none")),
      given("W-03 at least two ways to solve it stand in the message, going on as today among them, and one taken out is gone", ways === 6 && titles.every(t => j.body.includes(t)) && !text.plain.includes("Avvikle skjemaet"), titles.length + " ways"), given("W-08 the reader's words stand under the reader's own label", [named + ", https://lovdata.no/", "Prøvegrunn for", "Prøvegrunn <b>mot</b>", "Prøvedato", "Vi foreslår «Rette hjemmelen i registeret».", "Prøvebegrunnelse"].every(own), "all six"),
      ...text.checks, ...j.checks, given("W-10 the law that was picked and the reader's words are there after a reload, and no other address was asked", back && !outside.length, outside.length ? cut(outside[0]) : back ? "kept" : "gone"), given("W-11 no sideways scroll at 375 px, and every control has a name", phone.over <= 0 && !phone.bare, `${phone.over} px, ${phone.bare} without a name`)];
  },
});
async function toAnswer(go, page) {   // from the list of consultations, those that may concern kommuner first, to the workbench of the first one that can be answered
  for (const list of ["horinger/kommune", "horinger"]) { await go(list); if (await page.locator("a[href^='#arbeidsbenk/horing/']").count()) break; }
  const row = page.locator("#view li", { has: page.locator("a[href^='#arbeidsbenk/horing/']") }).first(), title = flat(await row.locator("a[href^='https:']").first().innerText()), says = await page.locator("#view").innerText();
  await row.locator("a[href^='#arbeidsbenk/horing/']").click(); await ready(page);
  return { title, says };
}
async function keyboard(page) {   // from the first button of the steps, Tab alone comes to the copy button
  await page.locator(".wb-steps button").first().focus();
  for (let i = 0; i < 200; i++) { if (await page.evaluate(() => document.activeElement.textContent === "Kopier teksten")) return true; await page.keyboard.press("Tab"); }
  return false;
}

// ---- a workbench that is not built: whether today's pages hold what a step needs ---------------------------------------------------
async function ground(go, page, g) {
  if (!g.route) return { ...g, verdict: "missing" };
  try {
    let at = g.route;
    if (at.startsWith("@section:")) { await go("search/section/" + at.slice(9)); at = (await page.locator("#view a[href^='#section/']").first().getAttribute("href", { timeout: 5000 })).slice(1); }
    if (at.startsWith("@link:")) { const [, from, prefix, words] = at.split(":"); await go(from); at = (await page.locator(`#view a[href^='#${prefix}']`, { hasText: words }).first().getAttribute("href", { timeout: 5000 })).slice(1); }
    await go(at); const text = await page.locator("#view").evaluate(e => e.textContent), known = await page.evaluate(() => !!document.querySelector("#view h1") && !document.querySelector("#view .rolecards"));
    return { ...g, verdict: known && new RegExp(g.needs).test(text) ? "there" : "missing" };
  } catch (error) { return { ...g, verdict: "not judged", saw: cut(error.message.split("\n")[0]) }; }
}

async function main(argv) {
  const options = {}, rest = [], cases = CATALOGUE.personas.flatMap(p => p.cases.map(c => ({ ...c, persona: p })));
  for (let i = 0; i < argv.length; i++) if (argv[i].startsWith("--")) options[argv[i].slice(2)] = argv[++i]; else rest.push(argv[i]);
  const names = options.only ? options.only.split(",") : cases.map(c => c.id), strange = names.filter(n => !cases.some(c => c.id === n)), unknown = Object.keys(options).filter(k => !["page", "only", "json", "kommune", "without", "section", "changed"].includes(k) || !options[k]);
  if (rest.length !== 1 || strange.length || unknown.length) { console.error("node scripts/workbench_tasks.mjs ADDRESS [--page DIR] [--only WB-K1] [--kommune 4032] [--without 5601] [--section CITATION] [--changed CITATION] [--json FILE]" + (strange.length ? "\nno such case: " + strange.join(", ") : "") + (unknown.length ? "\nnot known, or without a value: " + unknown.join(", ") : "")); return 2; }
  const address = rest[0].replace(/\/+$/, ""), { chromium } = createRequire(import.meta.url)("playwright"), proxy = process.env.HTTPS_PROXY && !/^https?:\/\/(localhost|127\.)/.test(address) ? { server: process.env.HTTPS_PROXY } : undefined;
  const browser = await chromium.launch({ proxy, ...(process.env.CHROME ? { executablePath: process.env.CHROME } : {}) }), origin = new URL(address).origin;
  const fresh = async () => {   // a browser of its own for each case: no draft of one is seen by another
    const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: "reduce", locale: "nb-NO" }), outside = [];
    await context.grantPermissions(["clipboard-read", "clipboard-write"], { origin });
    await context.route(url => /^https?:$/.test(url.protocol) && url.origin !== origin, r => { outside.push(r.request().url()); return r.abort(); });
    if (options.page) for (const [url, file] of [["/", "index.html"], ["/reader.js", "reader.js"]]) if (existsSync(join(options.page, file))) await context.route(address + url, r => r.fulfill({ path: join(options.page, file) }));
    const page = await context.newPage(); page.setDefaultTimeout(20000);
    const go = async at => { await page.goto("about:blank"); await page.goto(address + "/#" + at, { timeout: 60000 });
      await page.waitForFunction(() => { const v = document.getElementById("view"); return v && v.querySelector("h1") && ![...v.querySelectorAll("[role=status]")].some(e => e.textContent.startsWith("Henter …")); }, null, { timeout: 60000 });
      const failed = await page.locator("#view > .error[role=alert]").count(); if (failed) throw new Error("the view #" + at + " could not be made"); };
    return { context, page, go, outside, kommune: options.kommune || "4032", without: options.without || "5601", section: options.section || "helse- og omsorgstjenesteloven § 3-2", changed: options.changed || "barnehageloven § 16" };
  };
  const results = [], grounds = [];
  try {
    const walk = async c => { const s = await fresh(); let checks; try { checks = await WALKS[c.id](s); } catch (error) { checks = [{ name: "the case could be walked", verdict: "not judged", saw: cut(error.message.split("\n")[0]) }]; } await s.context.close();
      return { id: c.id, who: c.persona.name, asks: c.task, verdict: checks.some(x => x.verdict === "FAIL") ? "FAIL" : checks.every(x => x.verdict === "ok") ? "ok" : "not judged", checks }; };
    const asked = cases.filter(c => names.includes(c.id)), jobs = asked.map((c, i) => [c, i]).filter(([c]) => c.persona.state === "built"), others = [...new Set(asked.filter(c => c.persona.state !== "built").map(c => c.persona))];
    asked.forEach((c, i) => { results[i] = { id: c.id, who: c.persona.name, asks: c.task, verdict: "not built", checks: [] }; });
    await Promise.all(Array.from({ length: 3 }, async () => { for (let job = jobs.shift(); job; job = jobs.shift()) results[job[1]] = await walk(job[0]);
      for (let p = others.shift(); p; p = others.shift()) { const s = await fresh(); for (const g of p.ground) grounds.push({ persona: p.name, ...await ground(s.go, s.page, g) }); await s.context.close(); } }));
  } catch (error) { console.error("NOT WALKED: " + cut(error.message.split("\n")[0], 200)); return 1; } finally { await browser.close(); }
  for (const r of results) { console.log(`${r.id} ${r.verdict}: ${r.who}, «${r.asks}»`); for (const c of r.checks) console.log(`     ${c.verdict.padEnd(10)} ${c.name}: ${c.saw}`); }
  for (const g of grounds) console.log(`ground ${g.persona}, ${g.step}: ${g.verdict} (${g.says}${g.state === "in the build" ? "" : "; " + g.state})`);
  const n = v => results.filter(r => r.verdict === v).length;
  console.log(`${n("ok")} of ${results.length} cases pass, ${n("FAIL")} fail, ${n("not judged")} not judged, ${n("not built")} not built. A pass means that the task can be done, not that it helps a real reader.`);
  if (options.json) writeFileSync(options.json, JSON.stringify({ address, at: new Date().toISOString(), results, grounds }, null, 1));
  return results.some(r => ["FAIL", "not judged"].includes(r.verdict)) ? 1 : 0;
}
if (process.argv[1] === fileURLToPath(import.meta.url)) process.exit(await main(process.argv.slice(2)));
