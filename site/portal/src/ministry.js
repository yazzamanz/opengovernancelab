// ---- one ministry (issue #634): what Stortinget gave it, whom its services are for, what the ages will bring, and what Riksrevisjonen found ----
// The AI summary stands first, in its box, with the decisions, the alternatives and the ideas. Under it are the figures and the findings it rests on, each with its
// source (ogl_publish.ministry). Riksrevisjonen's words are quoted from the committee's rendering; which counts speak to a ministry is our choice, and the page says so. The laws come last.
const ministry = (() => {
const PLACES = ["saker", "enklere", "riksrevisjonen", "horinger", "tjenester", "livskvalitet", "brukere", "budsjett", "ansatte", "lover"], MAIN = "MMM";
const GROUP = { operations: "Drift", investment: "Investeringer", transfers_within_state: "Overføringer til andre deler av staten", transfers_to_kommuner: "Overføringer til kommuner og fylkeskommuner", transfers_to_others: "Overføringer til personer, foretak, organisasjoner og andre" };
const heading = (id, words) => el("h2", { id: "d-" + id, tabindex: "-1" }, words), kr = amount => kroner(amount / 1000), source = (...parts) => el("p", { class: "soft source" }, "Kilde: ", parts);
const percent = (now, before) => before ? Math.round((now - before) / before * 1000) / 10 : null;
const more = (now, before) => signed(now - before, kr) + (percent(now, before) === null ? "" : " (" + signed(percent(now, before), n => pct(n)) + ")");
const at = (name, place) => "departementer/" + enc(name) + (place ? "/" + place : "");
const amountOf = (line, n) => n.toLocaleString("nb-NO", { maximumFractionDigits: Math.abs(n) < 1000 && !Number.isInteger(n) ? 1 : 0 }) + (line.unit === "personer" ? "" : line.unit === "prosent" ? " %" : " " + line.unit);
// A part the build could not fetch: said in words, with the way to the source, and never shown as zero or none (issue #634).
const MISSING = "Ikke hentet denne gangen", DFO = "https://statsregnskapet.dfo.no/", AUDITS = "https://www.riksrevisjonen.no/rapporter/";
const missing = (id, title, what, href, words) => el("section", {}, heading(id, title), el("p", { class: "note" }, "Vi fikk ikke hentet " + what + " da siden ble bygget. Det betyr ikke at det ikke finnes. ", outside(href, words), "."));
const folded = (words, ...inside) => el("details", {}, el("summary", {}, words), inside);
const auditName = a => "Dokument 3:" + a.number + " (" + a.session.replace("-", "–") + ")";

// The four figures a reader asks for first. Each leads to the part of the page where it stands with its source.
function glance(name, m) {
  const { budget, staff, lines, audits } = m, first = (lines || [])[0], then = first && (first.ahead || []).find(a => a.alternative === MAIN && a.year === "2035"), year = staff && Object.keys(staff.fte).sort().at(-1);
  const card = (place, head, big, under) => el("li", {}, link(at(name, place), head), el("strong", {}, big), el("span", { class: "soft" }, under));
  return el("ul", { class: "d-glance", "aria-label": "Nøkkeltall" }, budget ? card("budsjett", "Statsbudsjettet " + budget.year, kr(budget.now), more(budget.now, budget.before) + " fra " + budget.year_before) : card("budsjett", "Statsbudsjettet", MISSING, "Se hvor tallene finnes"),
    first ? card("brukere", first.title, amountOf(first, first.value), then ? "I " + first.year + ". " + signed(percent(then.value, first.value), n => pct(n)) + " til 2035" : "I " + first.year) : lines ? null : card("brukere", "Brukere", MISSING, "Se hvor tallene finnes"),
    staff ? card("ansatte", "Årsverk", number(staff.fte[year]), "I " + year + ", med underliggende virksomheter") : card("ansatte", "Årsverk", MISSING, "Se hvor tallene finnes"),
    audits ? card("riksrevisjonen", "Riksrevisjonen", number(audits.length) + (audits.length === 1 ? " rapport" : " rapporter"), audits.length ? "Om dette departementet, siden høsten 2023" : "Ingen funnet siden høsten 2023") : card("riksrevisjonen", "Riksrevisjonen", MISSING, "Se hvor rapportene finnes"));
}

function auditsPart(name, audits) {
  if (!audits) return missing("riksrevisjonen", "Hva Riksrevisjonen mener bør bli bedre", "rapportene fra Riksrevisjonen", AUDITS, "Se rapportene hos Riksrevisjonen");
  const one = a => el("details", {}, el("summary", {}, el("span", {}, el("strong", {}, a.title), el("span", { class: "ki-when" }, auditName(a)), a.conclusions.length ? el("span", { class: "d-first" }, "«" + a.conclusions[0].text + "»") : null)),
    el("div", { class: "d-in" }, a.overall ? overall(a.overall) : a.overall_withheld ? el("p", {}, WITHHELD + " ", outside(a.document_url, "Les vurderingen i rapporten"), ".") : null,
      el("h3", {}, "Dette fant Riksrevisjonen"), a.conclusions.length ? el("ul", {}, a.conclusions.map(point)) : el("p", {}, UNREAD + " ", outside(a.document_url, "Les dem i rapporten"), "."),
      a.advice.length ? [el("h3", {}, "Dette anbefaler Riksrevisjonen"), advice(a.advice)] : null,
      a.graded_sentences.length ? [el("h3", {}, "Slik gjengir kontrollkomiteen kritikken"), el("ul", {}, a.graded_sentences.map(quoted))] : null,
      a.other_graded_sentences.length ? [el("h3", {}, "Kritikk i rapporten som ikke navngir dette departementet"), el("ul", {}, a.other_graded_sentences.map(quoted))] : null,
      a.ministries.length > 1 ? el("p", { class: "soft" }, "Rapporten gjelder også ", a.ministries.filter(x => x !== name).map((x, i) => [i ? ", " : "", link(at(x), x)]), ".") : null,
      el("p", { class: "go" }, link("arbeidsbenk/departement/" + enc(name) + "/" + enc(a.id.split(":").pop()), "Lag et oppdrag eller et notat om dette")),
      el("p", {}, a.recommendation_url ? [outside(a.recommendation_url, "Les Stortingets behandling"), " · "] : null, outside(a.document_url, "Les hele rapporten"), " · ", outside(a.case_url, "Se saken"))));
  const rows = audits, shown = rows.slice(0, 4), rest = rows.slice(4);
  return el("section", { class: "d-audits" }, heading("riksrevisjonen", "Hva Riksrevisjonen mener bør bli bedre"),
    rows.length ? [el("p", {}, "Riksrevisjonen kontrollerer staten for Stortinget. Her er " + number(rows.length) + (rows.length === 1 ? " rapport" : " rapporter") + " som gjelder dette departementet, de nyeste først. Sitatene er hentet ordrett fra innstillingene, der komiteen gjengir rapportene. Noen setninger om ansvaret er fra rapportene selv, med side. Hva departementet har gjort etterpå, står ikke her."),
      shown.map(one), rest.length ? folded("Vis " + number(rest.length) + (rest.length === 1 ? " rapport til" : " rapporter til"), rest.map(one)) : null]
      : el("p", {}, "Vi har ikke funnet noen rapport som retter kritikk eller råd til dette departementet. Vi har sett på rapporter Stortinget har behandlet siden høsten 2023."),
    source("Riksrevisjonen, gjengitt i innstillingene fra Stortingets kontroll- og konstitusjonskomité. Noen setninger om ansvaret er fra rapportene selv."));
}
// Said in words, so that a report is never read as one without criticism (issue #1020): a grade we hold back, and conclusions we could not read.
const WITHHELD = "Rapporten har en samlet vurdering. Vi viser den ikke her, fordi vi ikke har funnet en setning som knytter den til dette departementet.", UNREAD = "Vi klarte ikke å hente konklusjonene. Det betyr ikke at rapporten er uten kritikk.";
// The grade is the audit's, never the ministry's (issue #709): it stands under this name only, with the sentence that names the ministry responsible.
const overall = o => [el("h3", {}, "Riksrevisjonens samlede vurdering av undersøkelsen: " + o.grade), o.passages.length ? el("ul", {}, o.passages.map(quoted)) : null,
  o.passages.some(p => p.text.includes(o.responsible)) ? null : el("p", {}, "Om ansvaret står det: «" + o.responsible + "»", o.report ? [" ", outside(o.report.url, "Riksrevisjonens rapport, side " + o.report.page + " i PDF-en")] : null)];
// A quote, with the list it leads inside the quotation marks.
// A point of Riksrevisjonen's with a list of its own keeps that list (issue #707). `said` is the point as a quotation: the marks open before what leads and close after the last point.
const listed = (items, end = "") => items.length ? el("ul", {}, items.map((x, i) => el("li", {}, x + (i === items.length - 1 ? end : "")))) : null;
const said = s => ["«" + s.text + (s.items.length ? "" : "»"), listed(s.items, "»")];
const point = p => el("li", {}, p.text, listed(p.items));
const quoted = s => el("li", {}, said(s));
// A paragraph leads the items that follow it, so they are drawn as its list.
function advice(rows) {
  const out = []; let list = null;
  for (const r of rows) { if (r.kind === "item") { if (!list) out.push(list = el("ul", {})); list.append(point(r)); } else { out.push(el("p", {}, r.text)); list = listed(r.items); if (list) out.push(list); } }
  return out;
}

function linesPart(lines) {
  if (!lines) return missing("brukere", "Hvem tjenestene er for, og hva som kommer", "tallene på brukere og innbyggere", "https://www.ssb.no/", "Se tallene hos SSB");
  if (!lines.length) return null;
  const said = l => { const years = Object.keys(l.years).sort(), old = years[0]; return el("p", {}, el("strong", {}, amountOf(l, l.value)), " " + l.means + (/^\d/.test(l.year) ? ", " + l.year : "") + ". I " + old + " var tallet " + amountOf(l, l.years[old]) + "."); };
  const pictures = l => { const rows = (l.ahead || []).filter(a => a.alternative === MAIN), of = (y, alt) => l.ahead.find(a => a.year === y && a.alternative === alt).value, most = Math.max(l.value, ...rows.map(a => a.value));
    return rows.length ? [country.bars([{ name: l.year, said: amountOf(l, l.value), parts: [{ n: l.value, look: "solid", words: l.title }] }, ...rows.map(a => ({ name: a.year + (l.kind === "right" ? " (SSBs framskriving)" : " (regnestykke)"), said: amountOf(l, a.value) + " (" + signed(percent(a.value, l.value), n => pct(n)) + ")", parts: [{ n: a.value, look: "pale", words: l.title }] }))], most, l.title + " framover"),
      el("p", { class: "soft" }, (l.kind === "right" ? "SSBs hovedalternativ. " : "Hvis like stor del av hver aldersgruppe bruker tjenesten som i dag. Dette er et regnestykke, ikke en prognose. ") + "Med lav eller høy vekst i befolkningen blir tallet i 2040 mellom " + amountOf(l, Math.min(of("2040", "LLL"), of("2040", "HHH"))) + " og " + amountOf(l, Math.max(of("2040", "LLL"), of("2040", "HHH"))) + ".")] : years(l); };
  const years = l => { const ys = Object.keys(l.years).sort().slice(-10); return ys.length > 1 ? folded("Se år for år", country.bars(ys.map(y => ({ name: y, said: amountOf(l, l.years[y]), parts: [{ n: l.years[y], look: "solid", words: l.title }] })), Math.max(...ys.map(y => l.years[y])), l.title + " år for år")) : null; };
  const cost = l => { const c = l.cost, then = c && c.ahead.find(a => a.alternative === MAIN && a.year === "2035"); return !c ? null : el("p", {}, "Budsjettet for " + c.year + " har " + kr(c.amount) + " til dette (kapittel " + Number(c.chapter) + "). Det er " + number(c.each) + " kr for hver, i snitt."
    + (then ? " Med samme beløp for hver blir utgiften " + kr(Math.abs(then.change)) + (then.change < 0 ? " lavere" : " høyere") + " i 2035, bare fordi alderen i befolkningen endrer seg." : "")); };
  return el("section", {}, heading("brukere", "Hvem tjenestene er for, og hva som kommer"),
    el("p", {}, "Tallene er eksempler vi har valgt. Departementet gjør mer enn det de viser. At noen har riktig alder, betyr ikke alltid at de har rett til en tjeneste."),
    lines.map(l => el("div", { class: "d-line" }, el("h3", {}, l.title), said(l), pictures(l), cost(l), l.basis ? el("p", { class: "soft" }, l.basis) : null, source(outside(l.url, "SSB, tabell " + l.table), (l.ahead || []).length ? [" og ", outside("https://www.ssb.no/statbank/table/14740", "tabell 14740"), " (framskriving)"] : null, l.cost ? ". Statsbudsjettet: se under. Vi har regnet ut beløpene." : "."))));
}

function budgetPart(b) {
  if (!b) return missing("budsjett", "Statsbudsjettet", "statsbudsjettet", DFO, "Se bevilgningene hos DFØ");
  const top = b.chapters.slice(0, 8), most = Math.max(...top.flatMap(c => [c.now, c.before]), 1), label = c => Number(c.chapter) + " " + c.chapter_title, words = b.year + "", apart = b.apart;
  const pair = c => [{ n: c.now, look: "solid", words }];
  const aside = [apart.loans_and_capital.now || apart.loans_and_capital.before ? "Lån og kapital er " + kr(apart.loans_and_capital.now) + "." : null, apart.oil_fund.now || apart.oil_fund.before ? "Overføringen til oljefondet er " + kr(apart.oil_fund.now) + "." : null].filter(Boolean);
  return el("section", {}, heading("budsjett", "Statsbudsjettet for " + b.year),
    el("p", {}, "Stortinget har vedtatt ", el("strong", {}, kr(b.now)), " for " + b.year + ". I budsjettet for " + b.year_before + " var det " + kr(b.before) + ". Endringen er " + more(b.now, b.before) + "."),
    aside.length ? el("p", {}, aside.join(" ") + " Det er ikke med i summen, fordi det ikke er utgifter til tjenester.") : null,
    el("h3", {}, "De største kapitlene i " + b.year), country.bars(top.map(c => ({ name: outside(c.url, label(c)), said: kr(c.now) + ", " + (c.before ? more(c.now, c.before) : "nytt kapittel"), parts: pair(c) })), most, "De største kapitlene i statsbudsjettet"),
    el("h3", {}, "Hva slags utgifter det er"), country.bars(b.groups.map(g => ({ name: GROUP[g.group], said: kr(g.now) + ", " + more(g.now, g.before), parts: pair(g) })), Math.max(...b.groups.map(g => g.now), 1), "Utgifter etter type"),
    folded("Se alle kapitlene (" + number(b.chapters.length) + ")", dataTable("Vedtatt budsjett i millioner kroner, uten lån og kapital.", [{ head: "Kapittel", value: label, cell: c => outside(c.url, label(c)) }, { head: String(b.year_before), number: true, value: c => c.before, cell: c => number(Math.round(c.before / 1e6)) },
      { head: String(b.year), number: true, value: c => c.now, cell: c => number(Math.round(c.now / 1e6)) }, { head: "Endring", number: true, value: c => c.now - c.before, cell: c => signed(Math.round((c.now - c.before) / 1e6), number) }], b.chapters, { id: "d-kapitler", label: "Finn et kapittel" })),
    b.adopted_by === "stortinget" ? null : el("p", {}, "Dette er det nyeste vedtatte budsjettet vi har. Har Stortinget vedtatt et nyere, fikk vi ikke hentet det. ", outside("https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/", "Se vedtakene hos Stortinget"), "."),
    el("p", { class: "soft" }, "Tallene er ikke justert for prisvekst, og oppgaver kan ha flyttet mellom departementer. En endring betyr derfor ikke alltid mer eller mindre til tjenesten."),
    source(b.adopted_by === "stortinget" ? ["Stortingets budsjettvedtak for " + b.year + " og ", outside("https://statsregnskapet.dfo.no/", "DFØ"), " for " + b.year_before + ". Vi har lagt sammen tallene."] : [outside("https://statsregnskapet.dfo.no/", "DFØ, bevilgninger"), ". Vi har lagt sammen tallene."]));
}

function staffPart(s) {
  if (!s) return missing("ansatte", "Hvor mange som arbeider der", "tallet på årsverk", "https://www.ssb.no/statbank/table/12623", "Se tallene hos SSB");
  const years = Object.keys(s.fte).sort().slice(-10), last = years.at(-1);
  return el("section", {}, heading("ansatte", "Hvor mange som arbeider der"),
    el("p", {}, number(s.fte[last]) + " årsverk i departementet og virksomhetene under det i " + last + ". Sykehus, statlige selskaper og kommuner er ikke med. Virksomheter har flyttet mellom departementer, og det kan forklare store hopp."),
    country.bars(years.map(y => ({ name: y, said: number(s.fte[y]), parts: [{ n: s.fte[y], look: "solid", words: "Årsverk" }] })), Math.max(...years.map(y => s.fte[y])), "Avtalte årsverk år for år"), source(outside(s.url, "SSB, tabell " + s.table), "."));
}

// The services on the one list that the bodies under the ministry have (issue #866). Null when the build has none.
function ministryServices(name, bodies) {
  if (!bodies) return null;
  const all = bodies.flatMap(b => b.services), more = bodies.reduce((n, b) => n + (b.more || 0), 0), moreLaw = bodies.reduce((n, b) => n + (b.more_with_law || 0), 0), n = all.length + more, own = bodies.filter(b => b.services.length), rest = bodies.filter(b => !b.services.length);
  const beside = b => b.more ? link("service-types/stat/" + enc(name), number(b.more) + (b.more === 1 ? " tjeneste" : " tjenester") + (b.services.length ? " til" : "")) : null;
  return el("section", {}, heading("tjenester", "Tjenestene til folk og bedrifter"),
    n ? [el("p", {}, number(n) + (n === 1 ? " tjeneste" : " tjenester") + " fra " + (bodies.length === 1 ? "én virksomhet" : number(bodies.length) + " virksomheter") + " under departementet står i tjenesteoversikten. KI har funnet dem på virksomhetenes nettsider" + (more ? " og i offentlige registre" : "") + ". " + (all.length ? number(all.length) + " av dem har den (" + aiWrote(all) + ") valgt ut fra vanlige livshendelser. " : "Den (" + aiWrote(bodies.map(b => b.more_by)) + ") har skrevet navn og omtale. ") + (moreLaw ? "For " + number(moreLaw) + (all.length ? " av de andre" : " av dem") + " fant den paragrafer. " : "") + "Virksomhetene kan ha flere. ", notReviewed()),
      own.map(b => el("details", { class: "more" }, el("summary", {}, b.body + " (" + number(b.services.length + (b.more || 0)) + ")"), el("ul", { class: "list" }, b.services.map(s => el("li", {}, link("service-type/" + enc(s.id), s.label))), b.more ? el("li", {}, beside(b)) : null))),
      rest.length ? el("details", { class: "more" }, el("summary", {}, (own.length ? "Andre virksomheter" : "Virksomhetene") + " (" + number(rest.length) + ")"), el("ul", { class: "list" }, rest.map(b => el("li", {}, b.body, ": ", beside(b))))) : null,
      el("p", { class: "go" }, link("service-types/stat/" + enc(name), all.length || moreLaw ? "Søk i tjenestene, og se hvilke paragrafer de bygger på" : "Søk i tjenestene")),
      source("Virksomhetenes egne nettsider" + (more ? " og offentlige registre" : "") + ", lest av KI. Hvilket departement en virksomhet ligger under, er fra Enhetsregisteret: ", bodies.map((b, i) => [i ? ", " : "", outside(b.ministry_source.url, b.ministry_source.unit)]), ".")]
      : el("p", {}, "Vi har ikke lagt inn noen tjenester fra virksomhetene under dette departementet ennå. Det betyr ikke at de ikke har noen. ", link("service-types/stat", "Se statens tjenester vi har"), "."));
}

// What can be answered now: the consultations the ministry has sent out itself, and the others that name one of its laws (hearings.js). `body` is null when the build read none.
const HEARINGS = "https://www.regjeringen.no/no/dokument/hoyringar/id1763/";
function hearingsPart(name, documents, body, now = Date.now()) {
  if (!body) return missing("horinger", "Høringer med åpen frist", "høringene", HEARINGS, "Se dem hos regjeringen.no");
  const SHOWN = 3, sent = body.data.ministry_consultations, dated = (sent || []).some(c => c.deadline), ids = new Set(documents.map(d => d.id)), names = h => h.laws.some(l => ids.has(l.document_id));
  const open = openOnes(body.data, now), own = open.filter(h => h.ministry === name), others = open.filter(h => h.ministry !== name && names(h)), fed = undated(body.data).filter(names);
  const list = rows => rows.length ? [el("ul", { class: "list" }, rows.slice(0, SHOWN).map(h => hearingItem(h, now))),
    rows.length > SHOWN ? folded("Vis " + number(rows.length - SHOWN) + " til", el("ul", { class: "list" }, rows.slice(SHOWN).map(h => hearingItem(h, now)))) : null] : null;
  return el("section", {}, heading("horinger", "Høringer med åpen frist"),
    dated ? [el("h3", {}, "Sendt ut av departementet"), el("p", {}, own.length ? "Departementet har " + hearingCount(own.length) + " som " + (own.length === 1 ? "er åpen" : "er åpne") + " for svar. Den første fristen er " + day(hearingEnd(own[0])) + " (" + daysLeft(hearingEnd(own[0]), now) + ")." : "Vi fant ingen høringer fra dette departementet med åpen frist."), list(own)] : null,
    el("h3", {}, dated ? "Andre høringer som nevner en lov eller forskrift under departementet" : "Høringer som nevner en lov eller forskrift under departementet"),
    el("p", {}, others.length || fed.length ? [dated ? "Fra Stortinget eller andre departementer. " : null, "Lovdata oppgir dette departementet for loven eller forskriften. Et program har funnet navnet i tittelen eller omtalen. Det kan ta feil. ", notReviewed()]
      : "Vi fant ingen åpne høringer " + (dated ? "fra Stortinget eller andre departementer" : "i Stortinget") + " som nevner en lov eller forskrift der Lovdata oppgir dette departementet."),
    list(others), undatedFold(fed, now), readNotes(body), el("p", { class: "go" }, link("horinger", "Se alle høringene")));
}
// Set in after the page is drawn, so that the page does not wait for the list or fall with it.
async function putHearings(place, name, documents) {
  try { place.replaceChildren(hearingsPart(name, documents, await api("/hearings").catch(notThere))); }
  catch (error) { if (!error || !error.failed) throw error; place.replaceChildren(el("section", {}, heading("horinger", "Høringer med åpen frist"), notFetched("høringene", () => putHearings(place, name, documents)))); }
}

const unknown = m => el("section", {}, el("h2", {}, "Dette vet vi ikke"), el("ul", {}, [
  "Hvor gode tjenestene er for dem som bruker dem. Tallene viser penger, folk og antall.", "Hva departementet har gjort etter kritikken fra Riksrevisjonen.",
  m.lines && m.lines.length ? "Hvor mange som har rett til hver tjeneste. Vi viser hvem som bruker den, eller hvem som har alderen for det." : null,
  ].filter(Boolean).map(t => el("li", {}, t))));

const NO_BRIEF = "KI-oppsummeringen er ikke med denne gangen. Vi viser den bare når alle tallene den bygger på, er hentet og er de samme som da den ble skrevet.";
const NO_PAGE = " er ikke et departement, men Lovdata oppgir navnet i noen lover eller forskrifter. Derfor har vi ikke laget en side med budsjett, tall og rapporter her. Under står lovene og forskriftene.";   // own_page false: nothing failed, there is nothing to fetch
const NOTHING = "Vi fikk ikke hentet budsjettet, brukertallene, årsverkene eller rapportene fra Riksrevisjonen da siden ble bygget. Under står lovene og forskriftene.";
// What the page says in place of what it does not have: a name with no page of figures, a build that fetched nothing, or a summary left out.
function absent(name, m) {
  const words = !m.own_page ? [name + NO_PAGE] : [m.brief ? null : NO_BRIEF, [m.budget, m.staff, m.lines, m.audits].some(Boolean) ? null : NOTHING].filter(Boolean);
  return words.length ? el("div", {}, words.map(w => el("p", { class: "note" }, w))) : null;
}
async function openMinistry(...args) {
  const movedOn = pageWatch();
  const place = args.length > 1 && PLACES.includes(args.at(-1)) ? args.pop() : null, name = args.join("/");
  const body = await api("/ministries/" + enc(name)), m = body.data, held = [m.budget, m.staff, m.lines, m.audits].some(Boolean);
  const told = m.quality ? await fetchPart("figures").then(() => quality.ministryPart(m.quality, heading), () => false) : null;   // how people have it: a part that comes when it is needed (issue #1072); false when it could not be fetched
  if (movedOn()) return;
  visit(short(name, 30));
  const issues = held ? ministryIssues.draw(name, m) : null, work = held ? ministryWork.draw(name, m) : null;
  const parts = !held ? [] : [issues ? ["saker", "Saker å se på først"] : null, work ? ["enklere", "Enklere med KI"] : null, ["riksrevisjonen", "Riksrevisjonen"], m.own_page ? ["horinger", "Høringer"] : null, m.services ? ["tjenester", "Tjenester"] : null, told ? ["livskvalitet", "Hvordan folk har det"] : null, !m.lines || m.lines.length ? ["brukere", "Brukere og framtid"] : null, ["budsjett", "Budsjett"], ["ansatte", "Ansatte"], ["lover", "Lover og forskrifter"]].filter(Boolean);
  const heard = m.own_page ? el("div", {}, el("section", {}, heading("horinger", "Høringer med åpen frist"), el("p", { class: "soft" }, "Henter høringene."))) : null;
  show(trailBar(), el("div", { class: "landet" }, el("p", { class: "overline" }, m.own_page ? "Departement" : "Lover og forskrifter"), el("h1", { class: "small" }, name),
    held ? glance(name, m) : null, issues,
    m.brief ? brief.draw(m.brief, name, null, null, [], { build: "tall fra denne siden eller SSB", figures: "Tall uten lenke til denne siden eller SSB er fortalt med ord her og står hos kilden." }) : null, absent(name, m), work,
    parts.length ? el("nav", { class: "l-jump", "aria-label": "På denne siden" }, el("ul", {}, parts.map(([id, words]) => el("li", {}, link(at(name, id), words))))) : null,
    held ? auditsPart(name, m.audits) : null, heard, ministryServices(name, m.services), told === false ? el("p", { class: "note" }, "Vi fikk ikke hentet delen som viser hvordan folk har det. Last siden på nytt.") : told, held ? [linesPart(m.lines), budgetPart(m.budget), staffPart(m.staff)] : null,
    el("section", {}, heading("lover", "Lover og forskrifter"), ministryLaws(m, name), ministryAsks(m, name)), held ? unknown(m) : null, caveats(body), el("p", {}, link("departementer", "Se alle departementene")), reviewIt()));
  foot(body);
  const jump = () => setTimeout(() => { const target = document.getElementById("d-" + place); if (target) { target.scrollIntoView(); target.focus({ preventScroll: true }); } }, 0);   // after the route has put the reader at the top
  const filled = heard ? putHearings(heard, name, m.documents) : Promise.resolve();
  if (place) filled.finally(jump);   // the list pushes down what stands under it, so the jump waits for it
}

// The list: what each ministry has to decide on, in one line that AI wrote and is marked as such, and three figures. By name, so nobody is ranked.
function cards(rows) {
  const some = rows.filter(r => r.own_page && r.short).sort((a, b) => a.ministry.localeCompare(b.ministry, "nb"));
  if (!some.length) return null;
  if (!some.some(r => r.short.budget || r.short.fte || r.short.audits)) return null;   // nothing was fetched: the list says so (lists.js)
  const one = r => { const s = r.short, b = s.budget; return el("li", {}, el("h3", {}, link(at(r.ministry), r.ministry)),
    s.headline ? el("p", {}, kiTag(s.headline.kind), " ", s.headline.text, " ", el("span", { class: "soft" }, s.headline.mark)) : null,
    el("p", { class: "d-facts" }, b ? "Budsjett " + b.year + ": " + kr(b.now) + " (" + signed(percent(b.now, b.before), n => pct(n)) + " fra " + b.year_before + ")" : "Budsjettet er ikke hentet denne gangen", " · " + (s.fte ? number(s.fte) + " årsverk" : "årsverkene er ikke hentet"),
      " · " + (s.audits ? number(s.audits.read) + (s.audits.read === 1 ? " rapport" : " rapporter") + " fra Riksrevisjonen" + "" : "rapportene fra Riksrevisjonen er ikke hentet"))); };
  return el("section", {}, el("h2", {}, "Velg et departement"), el("ul", { class: "d-cards" }, some.map(one)));
}
function waiting(rows) {
  return !rows || !rows.length ? null : el("section", {}, el("h2", {}, "Rapporter Stortinget ikke er ferdig med"), el("p", {}, "Riksrevisjonen har levert disse. Vi viser funnene på siden til departementet når komiteen har behandlet dem."),
    el("ul", {}, rows.map(a => el("li", {}, outside(a.document_url, a.title), " ", el("span", { class: "soft" }, auditName(a) + ". "), outside(a.case_url, "Se saken")))));
}
return { open: openMinistry, amountOf, auditName, cards, waiting, glance, auditsPart, hearingsPart, linesPart, budgetPart, staffPart, absent, NOTHING, WITHHELD, UNREAD, said };
})();
