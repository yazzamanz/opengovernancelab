// ---- the build basis of a service (issue #191): what a team or an AI agent needs to build it, and what is missing ----
// Rules, data, steps and test cases are a draft an AI session wrote; the page says so beside them, with the model and the day.
// The law's own text and SSB's figures are shown apart from it. A part nobody has written is said to be missing.
const BASIS_PARTS = { definition: "Hva tjenesten er", sections: "Lovtekst", regulations: "Forskrifter", guidance: "Rundskriv og veiledning", rules: "Forretningsregler",
  data_needed: "Data og registre", process: "Saksgang", costs: "Kostnad", solutions: "Løsninger som finnes", tests: "Testtilfeller med fasit" };
const BASIS_STATES = { have: "har", partly: "delvis", none_found: "ikke funnet", missing: "mangler" };
const SOLUTION_KINDS = { open_source: "åpen kildekode", source_available: "koden er offentlig, lisens ikke lest", shared_public: "felles offentlig løsning", commercial: "kommersielt", open: "åpen", planned: "under bygging" };
const SOURCE_STATES = { older_wording: "eldre enn dagens forskrift", partly_outdated: "delvis utdatert", not_in_force: "ikke i kraft" };
const basisFile = (id, ending) => "data/build_basis/" + enc(id.replace(/^service_type:/, "")) + ending;
const aiMark = () => el("span", { class: "tag draft" }, "Utkast fra KI");
// Which model wrote these rows and on which day, each pair once. AGENTS.md rule 4: the reader sees it where the text stands.
const writtenBy = rows => kiMakers(rows.filter(r => r.generated_by));
const listedByAi = (rows, start) => el("p", {}, aiMark(), notReviewed(), el("span", { class: "soft" }, start + "Listen er laget av KI (" + writtenBy(rows) + ") og er ikke fullstendig. Den sier ikke at en løsning er god eller følger norske regler."));
const partOf = (row, name) => row.parts.find(p => p.part === name);
const partWords = p => p.state === "have" && p.part !== "definition" ? number(p.count) : p.state === "partly" && p.part === "costs" ? "for hele området" : BASIS_STATES[p.state];
const fold = (title, ...inside) => el("details", { class: "lawtext" }, el("summary", {}, title), el("div", { class: "inside" }, inside));
// The rates are numbers with a unit; a share is said in per cent.
const rateWords = (v, unit) => unit === "andel" ? number(Math.round(v * 1000) / 10) + " %" : number(v) + " " + unit;

function basisSources(basis, data) {   // the sources of one claim, folded under it: a law's words with a link to the section, others with a link to the publisher
  const sources = new Map(basis.sources.map(s => [s.id, s])), lost = new Set(data.quotes_not_found.map(q => q.source + "|" + q.quote));
  const graphId = s => (s.document.startsWith("LOV-") ? "law:" : "forskrift:") + s.document.slice(4);
  return (list, title) => !list.length ? null : el("details", { class: "sources" }, el("summary", {}, title || "Kilde", el("span", { class: "soft" }, ": " + [...new Set(list.map(b => sources.get(b.source).publisher + (b.section ? " " + sectionHead(b.section) : "")))].join(", "))),
    el("ul", { class: "list" }, list.map(b => {
      const s = sources.get(b.source), at = b.section && data.sections.find(x => x.document_id === graphId(s) && String(x.number).replace(/ /g, "").toLowerCase() === b.section.toLowerCase());
      return el("li", {}, at ? link("section/" + enc(at.id), s.title + " " + sectionHead(b.section)) : s.url ? outside(s.url, s.title) : s.title + (b.section ? " " + sectionHead(b.section) : ""),
        at && at.lovdata_url ? [" ", outside(at.lovdata_url, "Åpne hos Lovdata")] : null,
        SOURCE_STATES[s.state] ? el("span", { class: "tag", style: "margin-left:8px" }, SOURCE_STATES[s.state]) : null,
        lost.has(b.source + "|" + (b.quote || "")) ? el("span", { class: "tag warn", style: "margin-left:8px" }, "Sitatet står ikke lenger i paragrafen") : null,
        b.quote ? el("div", { class: "soft" }, "«" + b.quote + "»") : null, b.note ? el("div", { class: "soft" }, b.note) : null, s.state_note ? el("div", { class: "soft" }, s.state_note) : null);
    })));
}
function solutionItem(s) {
  return el("li", {}, outside(s.url, s.title), el("span", { class: s.kind === "open_source" ? "tag ok" : "tag" }, SOLUTION_KINDS[s.kind] + (s.licence ? ", " + s.licence : "")),
    el("div", {}, s.does), el("div", { class: "soft" }, s.owner + (s.country ? ", " + s.country : "") + ". Sett " + day(s.checked_on) + "." + (s.note ? " " + s.note : "")));
}
function solutionsFold(data) {
  const used = data.basis && data.basis.in_use, src = used ? basisSources(data.basis, data) : null;
  return fold("Løsninger som finnes (" + number(data.solutions.length) + ")",
    listedByAi([...data.solutions, ...data.shared_parts], "Se her før dere bygger nytt. "),
    data.solutions.length ? el("ul", { class: "list" }, data.solutions.map(solutionItem)) : el("p", {}, "Ingen funnet for denne tjenesten ennå. Det betyr ikke at det ikke finnes noen."),
    used ? [el("h4", {}, "Hva kommunene bruker"), el("p", {}, used.text), !used.counted.length ? null : el("div", { class: "figures-wrap" }, el("table", { class: "figures" }, el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Løsning kommunen har oppgitt"), el("th", { scope: "col" }, "Kommuner"))),
      el("tbody", {}, used.counted.map(([name, n]) => el("tr", {}, el("th", { scope: "row" }, name), el("td", {}, number(n))))))), src(used.basis)] : null,
    el("h4", {}, "Byggeklosser alle tjenester kan bruke"), el("ul", { class: "list" }, data.shared_parts.map(solutionItem)),
    el("p", {}, link("build-basis", "Se alle løsningene og katalogene vi kjenner")));
}
function costFold(data) {
  const src = data.basis ? basisSources(data.basis, data) : null;
  return fold("Kostnad", data.functions.length ? el("ul", { class: "list" }, data.functions.map(f => el("li", {}, el("strong", {}, "KOSTRA-funksjon " + f.code + " " + f.label + ": " + kroner(f.net_operating_expenditure)),
    el("div", { class: "soft" }, "Kommunenes netto driftsutgifter i " + f.year + " (SSB). Tallet gjelder hele funksjonen, ikke bare denne tjenesten.")))) : el("p", {}, "Ingen tall fra KOSTRA er knyttet til tjenesten."),
    data.basis ? data.basis.costs.map(c => el("div", {}, el("p", {}, c.text), src(c.basis))) : null, el("p", {}, link("kostra-functions", "Se alle KOSTRA-funksjonene")));
}
function ruleItem(r, src, tests) {
  return el("li", {}, el("strong", {}, r.id + " " + r.title), el("span", { class: r.decided_by === "person" ? "tag warn" : "tag ok" }, r.decided_by === "person" ? "Saksbehandler avgjør" : "Kan automatiseres"),
    el("div", {}, r.text), r.formula ? el("div", {}, el("code", {}, r.formula)) : null,
    el("div", { class: "soft" }, "Kontroll: " + r.control.ask + " " + (tests.length ? "Prøves i " + tests.join(", ") + "." : "Ingen test har fasit for denne. Den prøves bare med kontrollen.")), src(r.basis));
}
const OUTSIDE = { other_matter: "gjelder en annen sak eller tjeneste", organisation: "plikt for kommunen som ikke kan sjekkes i én sak", other_body: "gjelder et annet organ", data_protection: "står under personvern", wording: "innledning, ikke et krav" };
function requirementsFold(b, data) {   // every duty in the sources, source by source, with the rules that carry it or why none does
  const all = b.requirements, held = all.filter(q => q.rules), open = data.requirements_not_placed;
  return fold("Krav i kildene (" + number(all.length) + ")", el("p", {}, number(held.length) + " krav har en regel. " + number(all.length - held.length) + " er utenfor, og hver av dem har en grunn."),
    el("p", { class: "soft" }, "Fra lov er dette setninger med ord som «skal», «må» og «senest» i paragrafene grunnlaget viser til. Krav skrevet på andre måter kan mangle. Fra rundskriv, veiledere og håndbøker står KI-ens korte versjon først og så kildens egne ord."),
    open.length ? [el("h4", {}, "Setninger i loven som ingen har plassert (" + number(open.length) + ")"), el("ul", { class: "list" }, open.map(x => el("li", {}, link("section/" + enc(x.section_id), "«" + x.sentence + "»"))))] : null,
    b.sources.map(s => [s, all.filter(q => q.source === s.id)]).filter(([, qs]) => qs.length).map(([s, qs]) => el("details", { class: "sources" }, el("summary", {}, s.title + " (" + number(qs.length) + ")"),
      s.url ? el("p", {}, outside(s.url, "Åpne kilden")) : null,
      el("ul", { class: "list" }, qs.map(q => el("li", {}, el("div", {}, q.quote ? sectionHead(q.section) + ": «" + q.quote + "»" : q.says), q.words ? el("div", {}, q.words.map(w => "«" + w + "»").join(" ")) : null, el("div", { class: "soft" }, q.rules ? "Regler: " + q.rules.join(", ") + "." : "Utenfor: " + OUTSIDE[q.outside] + ".")))))));
}
function complianceFold(b) {
  const tried = b.rules.filter(r => b.tests.some(t => t.rules.includes(r.id))).length;
  return fold("Slik viser systemet at det følger reglene", el("p", {}, "Systemet skriver en logg for hver sak: reglene, paragrafene bak dem, opplysningene, regnestykket og hvem som avgjorde. Et annet program leser loggen, regner alt ut på nytt og skriver en samsvarsrapport."),
    el("ul", {}, el("li", {}, "Alle " + number(b.rules.length) + " regler har en kontroll."), el("li", {}, number(tried) + " har også tester med fasit. De andre krever et menneske eller et bevis, for eksempel datoen et brev ble sendt."), el("li", {}, "Hver post har et fingeravtrykk av seg selv og posten før. Da synes det om én post er endret eller fjernet.")),
    el("p", { class: "soft" }, "En grønn rapport beviser ikke at loven er fulgt. Den viser at sakene følger reglene her, og de er ikke validert av en fagperson. Formatet står i filene du laster ned."));
}
const TEST_RELATIONS = { applicant: "Søker", spouse: "Ektefelle", registered_partner: "Registrert partner", cohabitant: "Samboer" };
const PAGE_KINDS = new Set(["fee", "period", "income", "household", "settlement", "deadline"]);   // shown in full sentences below, for the services that have no other kinds
const TEST_ZONES = { least_central: ". Minst sentral kommune (sentralitet 5 eller 6)", action_zone: ". Kommune i tiltakssonen" };
// A test of a service that brings its own words (test_words): every field with its value, in the order it stands.
function testWords(value, words, inner) {
  const word = w => words[w] || w, up = s => s.charAt(0).toUpperCase() + s.slice(1);
  if (value === null) return "ikke kjent";
  if (typeof value === "boolean") return value ? "ja" : "nei";
  if (typeof value === "number") return number(value);
  if (typeof value === "string") return /^\d{4}-\d{2}-\d{2}$/.test(value) ? day(value) : word(value);
  if (Array.isArray(value)) return !value.length ? "ingen" : value.every(v => /^\d{2}:\d{2}$/.test(v)) ? value.join(" til ") : value.map(v => testWords(v, words, true)).join(value.some(v => v && typeof v === "object") ? "; " : ", ");
  return Object.entries(value).map(([k, v]) => (inner ? word(k) : up(word(k))) + ": " + testWords(v, words, true)).join(inner ? ", " : ". ");
}
function testRow(t, basis) {
  const g = t.given, e = t.expect, kr = v => v === null ? "ingen pris" : number(v) + " kr";
  const words = basis.test_words && (t.kind === "event" || basis.tests.some(x => x.kind !== "event" && !PAGE_KINDS.has(x.kind))) && Object.fromEntries(basis.test_words.map(w => [w.word, w.says]));
  const given = words ? testWords(g, words) : t.kind === "fee" ? (g.income === null ? "Inntekt ukjent" : "Inntekt " + number(g.income) + " kr") + (g.income_after_lasting_drop ? ", nå " + number(g.income_after_lasting_drop) + " kr" : "") + ". Barn: " + g.children.map(c => c.prices ? c.grade + ". trinn" + (c.special_needs ? ", særlige behov" : "") + ", full pris " + c.prices.map(p => p.full === null ? "ukjent" : number(Math.round(p.full)) + (p.after_free_hours === undefined ? "" : " (" + number(p.after_free_hours) + " etter gratistimene)") + (c.prices.length > 1 ? " i " + p.months + " måneder" : "")).join(", så ") : "fyller " + c.turns + " år, " + c.hours + " t" + (c.price ? ", barnehagen tar " + number(c.price) + " kr" : "") + (c.postponed_start ? ", utsatt skolestart" : "")).join("; ") + ". "
      + (g.local_schemes || []).map(s => "Kommunens egen ordning: " + number(s.price) + " kr på " + s.grades.join(". og ") + ". trinn" + (s.income_below ? " når inntekten er under " + number(s.income_below) + " kr" : "") + ". ").join("")
      + (g.sibling_shares ? "Søskenrabatt: " + g.sibling_shares.map(s => rateWords(s, "andel")).join(", ") + " av prisen" : g.starts ? "Fra " + day(g.starts) + (TEST_ZONES[g.zone] || "") : "")
    : t.kind === "period" ? "Søkt " + day(g.applied) : t.kind === "income" ? g.members.map(m => TEST_RELATIONS[m.relation] + ": " + (m.personal_income === null ? "tall mangler" : number(m.personal_income + m.capital_income) + " kr")).join("; ")
    : t.kind === "settlement" ? "Pris " + kr(g.price) + ", familien betaler " + kr(g.family_pays) : t.kind === "deadline" ? "Kom fram " + day(g.from) : g.relation !== "cohabitant" ? TEST_RELATIONS[g.relation] : g.common_child ? "Samboer med felles barn" : "Samboer i " + g.months_of_last_18 + " av de siste 18 månedene";
  const expected = words ? testWords(e, words) : t.kind === "fee" ? e.per_month.map(v => Array.isArray(v) ? v.map(kr).join(", så ") : kr(v)).join("; ") + (e.handled_by === "person" ? " (til saksbehandler)" : "") : t.kind === "period" ? "Fra " + day(e.from) + " til " + day(e.to) : t.kind === "income" ? (e.income === null ? "Til saksbehandler" : number(e.income) + " kr") : t.kind === "settlement" ? "Kommunen dekker " + kr(e.kommune_covers) : t.kind === "deadline" ? "Senest " + day(e.by) : e.counts ? "Regnes med" : "Regnes ikke med";
  const source = t.source && basis.sources.find(s => s.id === t.source);
  return el("tr", {}, el("th", { scope: "row" }, t.id + " " + t.title), el("td", { "data-head": "Gitt" }, given), el("td", { "data-head": "Forventet svar" }, expected), el("td", { "data-head": "Fasit" }, source ? outside(source.url, source.publisher) : "regnet ut av KI-en"));
}
// The order a reader hands to an agent: what to do, and where the whole basis lies as files. The page itself calls no agent.
function agentOrder(data) {
  const here = FOLDER;
  return (data.basis ? "Lag en prototype av den kommunale tjenesten «" + data.label + "»." : "Skriv grunnlaget for å bygge den kommunale tjenesten «" + data.label + "». Ikke skriv kode ennå: reglene mangler.")
    + "\n\nLes hele grunnlaget først, og følg oppdraget øverst i det:\n" + here + basisFile(data.id, ".md") + "\n\nDet samme som data:\n" + here + basisFile(data.id, ".json")
    + (data.basis ? "\n\nGrunnlaget er et utkast fra KI og er ikke validert. Kjør testtilfellene før du lager skjermbilder, bruk bare syntetiske personer, send skjønn til en saksbehandler, og spør når kildene er uenige."
      : "\n\nMønster for format og kvalitet:\n" + here + "data/build_basis/redusert-foreldrebetaling-i-barnehage.json\n\nGi hver regel en kilde. Skriv ned det du ikke finner, og ikke fyll hull med antakelser.") + "\n";
}
function basisActions(data) {
  const said = el("p", { class: "soft", role: "status", "aria-live": "polite" }), byHand = el("textarea", { rows: "8", readonly: "", "aria-label": "Oppdraget som skulle kopieres", hidden: "" });
  const button = el("button", { type: "button", class: "primary" }, data.basis ? "Kopier oppdraget til en KI-agent" : "Kopier oppdraget: skriv grunnlaget");
  button.addEventListener("click", async () => {
    const text = agentOrder(data), ok = await toClipboard(text);
    said.replaceChildren(ok ? "Kopiert. Lim inn i KI-agenten du bruker. Den henter hele grunnlaget fra adressene i teksten." : "Nettleseren ville ikke kopiere. Teksten står i boksen under: merk den og kopier selv.");
    byHand.hidden = ok; if (!ok) { byHand.value = text; byHand.focus(); byHand.select(); }
  });
  return el("div", { class: "not-in-note" }, el("p", { class: "actions" }, button, el("a", { href: basisFile(data.id, ".md"), download: "" }, "Last ned som tekst (Markdown)"), el("a", { href: basisFile(data.id, ".json"), download: "" }, "Last ned som data (JSON)")), said, byHand);
}
const coverageList = data => el("ul", { class: "coverage" }, data.parts.map(p => el("li", {}, el("span", {}, BASIS_PARTS[p.part]), el("span", { class: "tag " + (p.state === "have" ? "ok" : p.state === "missing" ? "warn" : "") }, partWords(p)))));

// The short note (issue #463) takes the heading, who wrote it and the summary. The rest is long and belongs in the full copy.
function shortBlock(node, keep) { for (const part of [...node.children].slice(keep)) part.setAttribute("data-in-full", ""); return node; }
const notYet = data => (data.parts.some(p => p.part === "sections" && p.state !== "missing") ? "Ikke ennå. Lovteksten er her, men ingen har" : "Ikke ennå. Vi har ingen lovtekst for tjenesten, og ingen har") + " skrevet ned forretningsreglene, saksgangen, hvilke data tjenesten trenger, eller testtilfeller.";   // never that the law's text is here for a service without a section
async function buildBasisBlock(id) {   // null when the build has none; the rest of the page then stands as before
  const body = await api("/service-types/" + enc(id) + "/build-basis").catch(error => error && error.failed ? { failed: true } : null);
  if (!body) return null;
  if (body.failed) {   // a lost request is told as that, with a new try, and never as a service without a basis
    const node = notFetched("grunnlaget for å bygge tjenesten", async () => { const now = await buildBasisBlock(id); now ? node.replaceWith(now.node) : node.remove(); });
    return { node };
  }
  const data = body.data, b = data.basis;
  if (!b) return { body, node: shortBlock(el("section", { class: "group" }, el("h2", {}, "Kan tjenesten bygges fra det vi har?"),
    el("p", { class: "lead" }, notYet(data)), coverageList(data),
    el("p", {}, "En KI-agent kan lage første utkast. Oppdraget under gir den alt vi har, og ber om en kilde for hver regel. En fagperson må lese det før noe bygges. ", link("service-type/service_type:redusert-foreldrebetaling-i-barnehage", "Se en tjeneste som er tatt hele veien")),
    basisActions(data), solutionsFold(data), costFold(data)), 2) };
  const src = basisSources(b, data);
  const people = b.rules.filter(r => r.decided_by === "person").length, official = b.tests.filter(t => t.origin === "official").length;
  const node = el("section", { class: "group" }, el("h2", {}, "Grunnlag for å bygge tjenesten"),
    el("p", {}, aiMark(), notReviewed(), el("span", { class: "soft" }, "Skrevet av KI (" + kiMade(b) + "). Ingen fagperson eller jurist har lest det. " + number(data.quotes - data.quotes_not_found.length) + " av " + number(data.quotes) + " sitater fra lov og forskrift er funnet ordrett i lovteksten.")),
    el("p", { class: "lead" }, b.summary), basisActions(data), await demoBlock(id), coverageList(data),
    el("h3", {}, "Avklar dette før dere bygger (" + number(b.conflicts.length) + ")"),
    el("ul", { class: "list" }, b.conflicts.map(c => el("li", {}, el("strong", {}, c.title), el("div", {}, c.text), el("div", {}, el("em", {}, "Forslag fra KI: "), c.suggestion), el("div", { class: "soft" }, "Avgjøres av: " + c.who_decides), src(c.basis)))),
    fold("Valg en prototype kan bruke der kildene er tause (" + number(b.choices.length) + ")", el("p", { class: "soft" }, "Forslag fra KI, ikke regler. De må avgjøres før tjenesten tas i bruk."),
      el("ul", { class: "list" }, b.choices.map(c => el("li", {}, el("strong", {}, c.id + " " + c.title), el("div", {}, c.choice), el("div", { class: "soft" }, c.because + " Avgjøres av: " + c.who_decides))))),
    el("h3", {}, "Det KI ser på tvers av kildene"),
    el("ul", { class: "list" }, b.insights.map(i => el("li", {}, el("strong", {}, i.title), el("div", {}, i.text), src(i.basis)))),
    el("h3", {}, "Alt en bygger trenger"),
    fold("Hva tjenesten er", el("dl", {}, [["Formål", "purpose"], ["Hvem får den", "recipients"], ["Starter når", "starts_when"], ["Slutter med", "ends_with"], ["Ikke med", "not_included"]].flatMap(([t, k]) => [el("dt", {}, t), el("dd", {}, b.definition[k])])),
      el("h4", {}, "Ord"), el("ul", { class: "list" }, b.terms.map(t => el("li", {}, el("strong", {}, t.term), el("div", {}, t.meaning), src(t.basis))))),
    fold("Forretningsregler (" + number(b.rules.length) + ")", el("p", { class: "soft" }, "Reglene står i den rekkefølgen de brukes. " + number(b.rules.length - people) + " kan automatiseres. " + number(people) + " krever en saksbehandler."), el("ul", { class: "list" }, b.rules.map(r => ruleItem(r, src, b.tests.filter(t => t.rules.includes(r.id)).map(t => t.id))))),
    requirementsFold(b, data),
    fold("Satser (" + number(b.parameters.length) + ")", el("ul", { class: "list" }, b.parameters.map(p => el("li", {}, el("strong", {}, p.label), p.values.map(v => el("div", {}, rateWords(v.value, p.unit) + (v.from ? " fra " + day(v.from) : "") + (v.to ? " til " + day(v.to) : ""))), src(p.basis)))),
      b.lookups.map(x => el("div", {}, el("h4", {}, x.label), x.text ? el("p", {}, x.text) : null, el("ul", {}, x.groups.map(g => el("li", {}, g.label + (g.codes && g.codes.length ? ": " + number(g.codes.length) + " kommuner" : "")))),
        x.groups.some(g => Object.keys(g).some(k => !["value", "label", "codes"].includes(k))) ? el("p", { class: "soft" }, "Hele tabellen, med kodene, står i filene du laster ned.") : null, src(x.basis)))),
    fold("Data tjenesten trenger (" + number(b.data_needed.length) + ")", el("ul", { class: "list" }, b.data_needed.map(d => el("li", {}, el("strong", {}, d.label), el("div", {}, "Hentes fra: " + d.from_where + "."), el("div", { class: "soft" }, "Tilgang: " + d.access + (/[.]$/.test(d.access) ? "" : ".") + " Brukes i " + d.used_by.join(", ") + "."), src(d.basis))))),
    fold("Saksgang (" + number(b.process.length) + " steg)", el("ol", { class: "list" }, b.process.map(s => el("li", {}, el("strong", {}, s.title), el("span", { class: "tag" }, s.who), el("div", {}, s.does), el("div", { class: "soft" }, "Regler: " + s.rules.join(", ") + ".")))),
      el("h4", {}, "Statusene i en sak"), el("ul", { class: "list" }, b.statuses.map(s => el("li", {}, el("strong", {}, s.label), el("span", { class: "tag" }, s.who), el("div", {}, s.does), s.next.length ? el("div", { class: "soft" }, "Kan gå til: " + s.next.map(n => b.statuses.find(x => x.id === n).label.toLowerCase()).join(", ") + ".") : null))),
      el("h4", {}, "Dette avgjør mennesker"), el("ul", { class: "list" }, b.human_decisions.map(x => el("li", {}, x)))),
    b.statements.length ? fold("Hvem som skal uttale seg (" + number(b.statements.length) + ")", el("ul", { class: "list" }, b.statements.map(x => el("li", {}, el("strong", {}, x.who), el("span", { class: x.required ? "tag warn" : "tag" }, x.required ? "må høres" : "kan høres"),
      el("div", {}, x.asks_about + "."), el("div", { class: "soft" }, x.when + ". Frist: " + x.deadline + " Brukes i " + x.rules.join(", ") + "."), src(x.basis))))) : null,
    b.local_settings.length ? fold("Dette må kommunen selv bestemme (" + number(b.local_settings.length) + ")", el("ul", { class: "list" }, b.local_settings.map(x => el("li", {}, el("strong", {}, x.label), el("span", { class: x.needed ? "tag warn" : "tag" }, x.needed ? "må settes" : "kan settes"),
      el("div", {}, "Til kommunen har bestemt: " + x.default), el("div", { class: "soft" }, "Brukes i " + x.rules.join(", ") + "."), src(x.basis))))) : null,
    fold("Søknaden (" + number(b.application.length) + " felt)", el("ul", { class: "list" }, b.application.map(f => el("li", {}, el("strong", {}, f.label), el("span", { class: "tag" }, f.required ? "må fylles ut" : "ved behov"), el("div", { class: "soft" }, "Hentes fra: " + f.filled_from + ". Brukes i " + f.rules.join(", ") + "." + (f.note ? " " + f.note : "")))))),
    fold("Brevet til søkeren (" + number(b.letter.length) + " punkter)", el("ul", { class: "list" }, b.letter.map(x => el("li", {}, el("div", {}, x.text), el("span", { class: "tag" }, x.required ? "må med" : "når det passer"), src(x.basis))))),
    fold("Eksempeldata (" + number(b.sample_data.length) + ")", el("p", { class: "soft" }, "Oppdiktede svar fra registrene, også når noe mangler. Selve dataene er med i filene du laster ned."), el("ul", { class: "list" }, b.sample_data.map(x => el("li", {}, el("strong", {}, x.system + ": " + x.case), el("div", {}, x.means), src(x.basis))))),
    fold("Testtilfeller med fasit (" + number(b.tests.length) + ")", el("p", { class: "soft" }, (official ? number(official) + " har svar fra offentlige eksempler. Resten er" : "Alle svarene er") + " regnet ut av KI-en etter reglene. Prosjektets egen kode gir samme svar på alle."),
      el("div", { class: "figures-wrap" }, el("table", { class: "rows" }, el("thead", {}, el("tr", {}, ["Test", "Gitt", "Forventet svar", "Fasit"].map(h => el("th", { scope: "col" }, h)))), el("tbody", {}, b.tests.map(t => testRow(t, b)))))),
    complianceFold(b), solutionsFold(data), costFold(data),
    fold("Personvern og automatisering", b.data_protection.map(x => el("div", {}, el("p", {}, x.text), src(x.basis)))),
    fold("Dette mangler (" + number(b.missing.length) + ")", el("ul", { class: "list" }, b.missing.map(m => el("li", {}, m)))),
    fold("Alle kildene (" + number(b.sources.length) + ")", el("ul", { class: "list" }, b.sources.map(s => el("li", {}, s.url ? outside(s.url, s.title) : s.title, SOURCE_STATES[s.state] ? el("span", { class: "tag", style: "margin-left:8px" }, SOURCE_STATES[s.state]) : null,
      el("div", { class: "soft" }, s.publisher + (s.dated ? ", " + (/^\d{4}-\d{2}-\d{2}$/.test(s.dated) ? day(s.dated) : s.dated) : "") + ". Lest " + day(s.read_on) + "." + (s.state_note ? " " + s.state_note : "")))))));
  return { body, node: shortBlock(node, 3) };
}
async function buildBasisView() {
  const movedOn = pageWatch();
  const body = await api("/build-basis"), d = body.data, whole = d.services.filter(s => s.has_basis);
  if (movedOn()) return;
  visit("Byggegrunnlag");
  const count = name => d.services.filter(s => partOf(s, name).count).length;
  const column = (head, name) => ({ head, number: true, value: s => partOf(s, name).count || null });
  const demos = await demoList();
  if (movedOn()) return;
  show(trailBar(), el("p", {}, aiMark(), notReviewed(), el("span", { class: "soft" }, "Grunnlagene og listen over løsninger er skrevet av KI (" + writtenBy([...whole, ...d.solutions, ...d.shared_parts, ...d.catalogues]) + "). Ingen fagperson har lest dem.")), el("p", { class: "overline" }, "Tjenester"), el("h1", { class: "small" }, "Hvilke tjenester kan bygges fra det vi har?"),
    el("p", { class: "lead" }, number(whole.length) + " av " + number(d.services.length) + " tjenester har et fullt grunnlag: regler, data, saksgang og testtilfeller. For resten har vi lovteksten og det som er koblet til den, men ingen har skrevet reglene ennå."),
    el("ul", { class: "list" }, whole.map(s => el("li", {}, link("service-type/" + enc(s.id), s.label), el("span", { class: "tag ok" }, number(partOf(s, "rules").count) + " regler, " + number(partOf(s, "tests").count) + " testtilfeller")))), demos,
    el("section", { class: "group" }, el("h2", { class: "small" }, "Hva vi har for hver tjeneste"),
      el("p", {}, number(count("guidance")) + (count("guidance") === 1 ? " tjeneste har" : " tjenester har") + " rundskriv eller veiledning som nevner paragrafene. " + number(count("costs")) + " har et kostnadstall for området i KOSTRA. " + number(count("solutions")) + " har minst én løsning vi kjenner."),
      el("p", { class: "soft" }, "Listen over tjenester og paragrafene bak dem er skrevet av KI (" + aiWrote(d.services.map(s => ({ generated_by: s.service_type_generated_by, drafted: s.service_type_drafted }))) + "). ", notReviewed()),
      dataTable("Tallene er antall. En strek betyr at vi ikke har noe. Rekkefølgen velger du selv.", [{ head: "Tjeneste", value: s => s.label, cell: s => link("service-type/" + enc(s.id), s.label) }, column("Paragrafer", "sections"), column("Forskrifter", "regulations"),
        column("Veiledning", "guidance"), column("Regler", "rules"), column("Tester", "tests"), column("Løsninger", "solutions")], d.services, { id: "grunnlag", label: "Finn en tjeneste", sort: 0 })),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Løsninger som finnes (" + number(d.solutions.length) + ")"),
      listedByAi([...d.solutions, ...d.shared_parts], "Systemer som allerede gjør en av tjenestene. "),
      el("ul", { class: "list" }, d.solutions.map(s => { const item = solutionItem(s); item.append(el("div", {}, "Tjenester: ", s.service_types.map(t => d.services.find(x => x.id === t)).filter(Boolean).flatMap((x, i) => [i ? ", " : "", link("service-type/" + enc(x.id), x.label)]))); return item; })),
      el("h3", {}, "Byggeklosser alle tjenester kan bruke"), el("ul", { class: "list" }, d.shared_parts.map(solutionItem))),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Kataloger å lete i (" + number(d.catalogues.length) + ")"), listedByAi(d.catalogues, ""), el("ul", { class: "list" }, d.catalogues.map(solutionItem))),
    caveats(body));
  foot(body);
}
