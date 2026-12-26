// ---- one service in the kommuner's accounts, taken apart: the area it is in, what the money was used for, and what it contains ----
// The figures are SSB's for the whole country (ogl_publish.steps.kostraparts). Where SSB gives no kroner for the tasks inside a service, the page shows
// what SSB counts there, or says that nobody publishes it. A count is never turned into kroner, and no part is called large, small or a saving.
const kostraParts = (() => {
const CODE = /^(?:\d{3}|FGK\w{1,2})$/;
const table = id => outside("https://www.ssb.no/statbank/table/" + id, "SSB, tabell " + id);
const source = (...parts) => el("p", { class: "soft source" }, "Kilde: ", parts);
// SSB writes ", kommune" after some of its areas; the page is about the kommuner all the way.
const named = f => f.label.replace(/, kommune$/, "");
const share = (n, all) => { const p = n / all * 100; return p > 0 && p < 1 ? "under 1 %" : Math.round(p) + " %"; };
const ROUNDED = " Prosentene er avrundet hver for seg, så summen kan bli litt over eller under 100.";
const said = (n, all) => kostraKroner(n) + (n > 0 && n <= all ? ", " + share(n, all) : "");
const count = (n, unit) => unit === "1000 kr" ? kroner(n) : (n >= 1e6 ? (n / 1e6).toLocaleString("nb-NO", { maximumFractionDigits: 1 }) + " mill." : n.toLocaleString("nb-NO", { maximumFractionDigits: n < 100 ? 1 : 0 })) + " " + unit;
const solid = (n, words) => [{ n, look: "solid", words }];

// The parts that stand by themselves, the largest first, each with the parts inside it right under. What is left over is always last.
function partsInOrder(parts) {
  const by = (a, b) => (/rest$/.test(a.part) - /rest$/.test(b.part)) || b.amount - a.amount, inside = p => parts.filter(q => q.inside === p.part).sort(by);
  return parts.filter(p => !p.inside).sort(by).flatMap(p => [p, ...inside(p)]);
}
function split(parts, all, name) {
  const rows = partsInOrder(parts), most = Math.max(...rows.map(p => p.amount), 1);
  return country.bars(rows.map(p => ({ name: p.inside ? el("span", { class: "k-inside" }, el("span", { class: "soft" }, "Av dette: "), p.label) : p.label, said: said(p.amount, all),
    parts: [{ n: p.amount, look: p.inside ? "pale" : "solid", words: "Tusen kroner" }] })), most, name);
}
function areaPart(area, own) {
  const most = Math.max(...area.functions.map(f => f.gross_operating_expenditure), 1), all = area.gross_operating_expenditure;
  return el("section", {}, el("h2", {}, own.code === area.code ? "Tjenestene i området" : "Hele området: " + named(area).toLowerCase()),
    el("p", {}, own.code === area.code ? "Velg en tjeneste for å se hva pengene går til." : ["Tjenesten er én av " + number(area.functions.length) + " i et område som koster " + kostraKroner(all) + ". ", link("kostra-functions/" + area.code, "Se området samlet")]),
    country.bars(area.functions.map(f => ({ name: f.code === own.code ? el("strong", {}, named(f), " (denne siden)") : link("kostra-functions/" + f.code, named(f)), said: said(f.gross_operating_expenditure, all), parts: solid(f.gross_operating_expenditure, "Tusen kroner") })), most,
      "Utgifter til hver tjeneste i området " + named(area)),
    source(table("12367"), ". Området er SSBs. Tjenestene summerer til SSBs eget tall for området."));
}
function usePart(parts, f) {
  if (!parts.length) return null;
  const rest = parts.find(p => p.part === "rest");
  return el("section", {}, el("h2", {}, "Hva går pengene til?"), split(parts, f.gross_operating_expenditure, "Utgiftene etter hva pengene er brukt til"),
    rest ? el("p", { class: "soft" }, "«Resten» er det som er igjen når SSBs poster er trukket fra totalen." + (rest.amount < 0 ? " Den er under null fordi postene til sammen er litt større enn totalen." : "") + ROUNDED) : null, source(table("12367"), "."));
}
function workPart(parts, f, split_) {
  if (!parts.length) return null;
  const building = split_ === "building", tables = [...new Set(parts.map(p => p.ssb_table))].sort();
  return el("section", {}, el("h2", {}, building ? "Hva koster det å drive byggene?" : "Hva koster noen av oppgavene?"),
    building ? null : el("p", {}, "SSB oppgir kroner for disse to. De er ikke hele tjenesten."),
    split(parts, f.gross_operating_expenditure, building ? "Utgifter til å drive byggene" : "Utgifter til noen av oppgavene"),
    building ? el("p", { class: "soft" }, "Dette er de samme pengene som over, delt på en annen måte. Bygg som er kjøpt som en ferdig tjeneste, er ikke med her." + ROUNDED) : null,
    source(tables.map((t, i) => [i ? ", " : "", i ? outside("https://www.ssb.no/statbank/table/" + t, "tabell " + t) : table(t)]), ". ", building ? "«Annen løpende drift» har vi regnet ut som det som er igjen." : null));
}
function countPart(c) {
  const all = c.parts.reduce((n, p) => n + p.value, 0), most = Math.max(...c.parts.map(p => p.value), 1);
  return [el("h3", {}, c.title), country.bars(c.parts.map(p => ({ name: p.label, said: count(p.value, c.unit) + (c.of_a_whole ? ", " + share(p.value, all) : ""), parts: [{ n: p.value, look: "solid", words: c.unit }] })), most, c.title),
    c.note ? el("p", {}, c.note) : null, source(table(c.ssb_table), " (" + c.year + "). ", c.parts.some(p => !p.ssb_label) ? "Langtidsopphold er alle døgn minus de tidsbegrensede." : null)];
}
// The guide's own words. A long text is folded, so that the page can be read past.
function contentPart(c, f) {
  if (!c) return null;
  const items = []; for (const p of c.paragraphs) { if (p.level === 2 && items.length) items.at(-1).under.push(p.text); else items.push({ text: p.text, under: [] }); }
  const list = el("ul", { class: "k-guide" }, items.map(i => el("li", {}, i.text, i.under.length ? el("ul", {}, i.under.map(t => el("li", {}, t))) : null)));
  return el("section", {}, el("h2", {}, "Hva er med i tjenesten?"), el("p", {}, "Dette er departementets egne ord til kommunene om hva som skal føres her."),
    c.paragraphs.length > 12 ? el("details", {}, el("summary", {}, "Vis hele teksten"), list) : list,
    source(c.publisher + ", ", outside(c.guide_url, c.guide), " (Word-fil, lest " + day(c.read_on) + ")." + (c.edition === f.year ? "" : " Regnskapet er for " + f.year + ", og veilederen for " + c.edition + ".")));
}
function lead(f, parts) {
  const first = partsInOrder(parts).filter(p => !p.inside && p.part !== "rest"), all = f.gross_operating_expenditure, words = { wages: "lønn", purchases: "varer og tjenester til egen drift", depreciation: "avskrivninger", distributed: "utgifter fordelt fra andre deler av kommunen", bought: "tjenester kjøpt av andre", transfers: "stønad og tilskudd" };
  return ["I " + f.year + " brukte kommunene " + kostraKroner(all) + " på dette. ", first.length ? share(first[0].amount, all) + " gikk til " + words[first[0].part] + (first[1] && first[1].amount / all >= .05 ? ", og " + share(first[1].amount, all) + " til " + words[first[1].part] : "") + "." : null];
}
function page(body) {
  const d = body.data, f = d.function, group = f.kind === "group", of = name => d.parts.filter(p => p.split === name);
  const work = of("building").length || of("roads").length;
  return el("div", { class: "landet" }, el("p", { class: "overline" }, group ? "Tjenesteområde, hele landet" : "Én tjeneste, hele landet"), el("h1", { class: "small" }, "Hva koster " + (group ? "området " : "") + named(f).toLowerCase() + "?"),
    el("p", { class: "lead" }, lead(f, of("use"))),
    el("p", {}, "Brukerne og andre betaler en del. Når alle inntektene er trukket fra, er tallet " + kostraKroner(f.net_operating_expenditure) + ". Alt på denne siden er før inntektene er trukket fra."),
    caveats(body), d.areas.map(a => areaPart(a, f)),   // the smaller services first: that is what a reader comes for
    usePart(of("use"), f), workPart(of("building"), f, "building"), workPart(of("roads"), f, "roads"),
    d.counts.length ? el("section", {}, el("h2", {}, "Hva teller SSB i tjenesten?"), el("p", {}, "SSB oppgir ikke hva hver del koster. Dette er antall, ikke kroner."), d.counts.map(countPart)) : null,
    contentPart(d.content, f),
    el("section", {}, el("h2", {}, "Dette vet vi ikke"), el("ul", {},
      group ? null : el("li", {}, work ? "Hva de andre oppgavene i tjenesten koster hver for seg. SSB oppgir ikke det." : "Hva hver oppgave i tjenesten koster. Ingen kilde vi har funnet, deler regnskapet så fint opp for hele landet."),
      el("li", {}, "Hvor mye av utgiften som skyldes krav i lov og forskrift."), el("li", {}, "Om kvaliteten er god. Tallene viser penger, ikke resultatet for innbyggerne."))),
    el("section", {}, el("h2", {}, "Gå videre"), el("ul", {},
      d.service_types.length ? el("li", {}, "Tjenester vi har koblet hit: ", d.service_types.flatMap((t, i) => [i ? ", " : "", link("service-type/" + enc(t.id), t.label || t.id)]), ". ", typesByAi(d.service_types, "Koblet")) : null,
      el("li", {}, link("landet/tjenestene", "Hva tjenestene koster i hele landet")), el("li", {}, link("produksjon/alle", "Drift og utbetaling hver for seg, for hver kommune")), el("li", {}, link("kostra-functions", "Alle tjenestene i regnskapet")))));
}
async function openParts(code) {
  const body = await api("/kostra-functions/" + enc(code));
  visit(named(body.data.function));
  show(trailBar(), page(body));
  foot(body);
}
return { open: openParts, page, has: code => CODE.test(code || "") };
})();
