#!/usr/bin/env node
// The personas' workbenches, tested against their requirements in a real browser.
//
//   node scripts/workbench_tasks.mjs ADDRESS [--page DIR] [--only WB-K1,WB-K4] [--kommune 4032] [--without 5601] [--json FILE]
//
// ADDRESS is where the portal is served. --page is a folder with index.html and reader.js to use over the data at ADDRESS.
// --kommune is one that has an AI summary, --without one that has none.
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
export const LABELS = ["Fakta", "Gjengitt av KI fra kilden", "Regnestykke fra Lovgraf Norge", "Mulig plikt, ikke validert", "Funnet av et program", "Analyse fra KI", "Forslag fra KI", "Vår tekst"];
const HEADS = { "SAKSFRAMLEGG (UTKAST)": ["SAKEN GJELDER", "LOVKRAV", "ALTERNATIVER", "ØKONOMI", "INNSTILLING", "USIKKERHET"],
  "HØRINGSSVAR (UTKAST)": ["OM HØRINGEN", "VÅRT SYN", "ENDRINGER VI BER OM", "FAKTA VI BYGGER PÅ", "PLIKTER I LOVENE I DAG", "USIKKERHET"], "NOTAT TIL SAKEN (UTKAST)": ["OM HØRINGEN", "VURDERING"],
  "ENDRINGSMELDING FOR ET SKJEMA (UTKAST)": ["SKJEMAET", "OPPGITT HJEMMEL", "DETTE FANT VI", "ANDRE SKJEMAER MED SAMME HJEMMEL", "ALTERNATIVER", "FORSLAG", "DETTE KAN BARE EIEREN AV SKJEMAET BEKREFTE", "USIKKERHET"] };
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
    const dated = rows.filter(r => /^(Frist|Frist for skriftlig innspill|Holdes) \d/.test(r)).length, sent = rows.filter(r => /^Lagt ut \d/.test(r)).length, { title, says } = await toAnswer(go, page), head = await page.evaluate(() => ({ lead: document.querySelector("#view .lead").textContent, when: document.querySelector(".wb-when").textContent, seen: document.querySelector(".wb-when").getBoundingClientRect().bottom < innerHeight }));
    const facts = await page.locator("#wb-saken .wb-facts").innerText();
    // A build made on a night the ministries' feed could not be read: a link to one of their consultations must not say that it is over.
    const none = async r => { const got = await r.fetch(), data = await got.json(); await r.fulfill({ response: got, json: "data" in data ? { ...data, data: { ...data.data, ministry_consultations: null } } : { ...data, ministry_consultations: null } }); }, which = /\/hearings(\.json)?(\?|$)/;
    await page.route(which, none); await go("arbeidsbenk/horing/" + encodeURIComponent("regjeringen:consultation:1")); await page.reload(); await page.locator("#view h1").waitFor(); await page.waitForFunction(() => !/Henter/.test(document.querySelector("#view").textContent)); const gone = await page.locator("#view").innerText(); await page.unroute(which, none);
    return [given("each consultation that can be answered has its deadline or the day it is held, or the day it was sent out", rows.length > 0 && dated + sent === rows.length, `${dated} with a deadline or a day, ${sent} with the day it was sent out`), given("where the source gives no deadline, the list says so", !sent || /Kilden oppgir ikke fristen/.test(says) || /Kilden oppgir ikke fristen/.test(await (await go("horinger"), page.locator("#view").innerText())), "said"),
      given("those that may concern kommuner can be shown alone", split > 0, "a choice on the list"), given("W-01 the consultation and its deadline stand on the first screen of the workbench", flat(head.lead) === title && head.seen && /^(Frist: (\d|ikke oppgitt av kilden)|Frist for skriftlig innspill: \d|Høringen holdes: \d)/.test(head.when), cut(head.lead + " · " + head.when)),
      given("where the ministries' list could not be fetched, the page says that, and that a draft is still there", /Vi fikk ikke hentet høringene fra departementene/.test(gone) && /ligger det fortsatt i nettleseren din/.test(gone) && !/ikke lenger/.test(gone), cut(gone)), given("who asks is said, with a source", /ber om skriftlige innspill|holder muntlig høring|avsenderens egne ord|lagt ut på regjeringen/.test(facts) && /Kilde: /.test(facts), cut(facts))];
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
Object.assign(WALKS, {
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
    await go(at); const text = await page.locator("#view").evaluate(e => e.textContent), known = await page.evaluate(() => !!document.querySelector("#view h1") && !document.querySelector("#view .roles"));
    return { ...g, verdict: known && new RegExp(g.needs).test(text) ? "there" : "missing" };
  } catch (error) { return { ...g, verdict: "not judged", saw: cut(error.message.split("\n")[0]) }; }
}

async function main(argv) {
  const options = {}, rest = [], cases = CATALOGUE.personas.flatMap(p => p.cases.map(c => ({ ...c, persona: p })));
  for (let i = 0; i < argv.length; i++) if (argv[i].startsWith("--")) options[argv[i].slice(2)] = argv[++i]; else rest.push(argv[i]);
  const names = options.only ? options.only.split(",") : cases.map(c => c.id), strange = names.filter(n => !cases.some(c => c.id === n)), unknown = Object.keys(options).filter(k => !["page", "only", "json", "kommune", "without"].includes(k) || !options[k]);
  if (rest.length !== 1 || strange.length || unknown.length) { console.error("node scripts/workbench_tasks.mjs ADDRESS [--page DIR] [--only WB-K1] [--kommune 4032] [--without 5601] [--json FILE]" + (strange.length ? "\nno such case: " + strange.join(", ") : "") + (unknown.length ? "\nnot known, or without a value: " + unknown.join(", ") : "")); return 2; }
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
    return { context, page, go, outside, kommune: options.kommune || "4032", without: options.without || "5601" };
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
