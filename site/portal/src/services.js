// ---- services of kommuner, fylkeskommuner and the state, with their legal basis (issues #23, #866): one draft list made from several sources, not validated; and the catalogue's services ----
const ROLE = { right: "rettigheten", duty: "plikten", responsibility: "hvem som har ansvaret", procedure: "saksbehandlingen", may: "noe kommunen kan gjøre", purpose: "formålet", named: "hjemmelen for tjenesten, ifølge Regel-IDE" };
const PROVIDER = { kommune: "kommunen", fylkeskommune: "fylkeskommunen", "kommune og fylkeskommune": "kommunen og fylkeskommunen", stat: "staten" };
// A service of the state says which body has it.
const ofState = t => t.level === "stat", providedBy = t => t.state ? t.state.body : PROVIDER[t.level] || t.level;
// What we read a section as, or that another source names it as the legal basis without saying what it does.
const namedOnly = roles => roles.length > 0 && roles.every(r => r === "named");
const roleWord = (role, state) => state && role === "may" ? "noe virksomheten kan gjøre" : ROLE[role] || role;
const basisRole = (roles, state) => namedOnly(roles) ? "hjemmel ifølge Regel-IDE" : "handler om " + roles.filter(r => r !== "named").map(r => roleWord(r, state)).join(" og ");
const typeBasisItem = b => el("li", {}, b.in_build ? link("section/" + enc(b.section_id), docName(b.document_title, b.document_short_title) + " " + sectionName(b.section_number)) : b.ref,
  el("span", { class: "tag", style: "margin-left:8px" }, basisRole([b.role], b.source === "state")),
  b.fit === "part" ? el("div", { class: "soft" }, "KI mener paragrafen bare dekker en del av tjenesten. " + b.fit_note) : null,
  b.in_build ? null : el("div", { class: "soft" }, "Paragrafen er ikke funnet under dette nummeret i dataene. Det betyr ikke at den er opphevet."));
// What the service is (issue #450): the law's own sentences, each with a link to its section; a public body's own words, with its name, the
// document, the date of the page and the way to it (issue #454); or a text AI wrote, with the mark beside it. AI's text can also stand under a body's words.
const describedBy = s => link("section/" + enc(s.section_id), docName(s.document_title, s.document_short_title) + " " + sectionName(s.section_number));
const markOfAI = d => el("p", {}, el("span", { class: "tag warn", style: "white-space:normal" }, d.mark));
const wordsOfAI = (d, under) => [under ? markOfAI(d) : null, el("p", {}, d.passages.map(p => p.text).join(" ")), under ? null : markOfAI(d),   // under a quote the mark comes first, so AI's words are not read as more of it
  el("p", { class: "soft" }, "Bygger på ", [...new Map(d.passages.flatMap(p => p.sections).map(s => [s.section_id, s])).values()].flatMap((s, i) => [i ? ", " : "", describedBy(s)]), ".")];
const wordsOfLaw = p => el("div", { class: "lawquote" }, el("p", { style: "white-space:pre-line;margin:0 0 4px" }, p.text), el("p", { class: "soft", style: "margin:0" }, "Fra ", describedBy(p.sections[0])));
const wordsOfBody = (p, i, all) => el("blockquote", { class: "quote", cite: p.source.url }, all.length > 1 ? el("p", {}, el("strong", {}, p.source.page_title)) : null, el("p", { style: "white-space:pre-line" }, p.text),
  el("p", { class: "soft" }, "Utdrag. ", outside(p.source.url, p.source.issuer + ": " + p.source.document_title), ", «" + p.source.page_title + "», " + (p.source.last_changed ? "sist endret " + day(p.source.last_changed) : "uten dato") + ".",
    p.sections.length ? [" Kommentar til ", describedBy(p.sections[0]), "."] : null));
const typeDescription = d => !d || !d.passages.length ? null : el("section", { class: "group", "aria-label": "Hva tjenesten er" },
  d.source_type === "model" ? wordsOfAI(d) : [d.passages.map(d.source_type === "public_body" ? wordsOfBody : wordsOfLaw),
    el("p", { class: "soft" }, "Teksten er sitert ord for ord. Setningene er valgt ut av KI (" + readBy([{ read_by: d.chosen_by, read_on: d.chosen_on }]) + "), og ingen fagperson har kontrollert valget. ", notReviewed())],
  d.below && d.below.passages.length ? wordsOfAI(d.below, true) : null);
// The answer without the public body's pages that no description on this page quotes: a page names the sources it rests on. A list shows no descriptions.
function quotedOnly(body, shown = [body.data]) {
  const quotes = shown.flatMap(t => t.description ? t.description.passages : []).filter(p => p.source).map(p => p.source.input);
  return { ...body, provenance: body.provenance.filter(p => p.source !== "helsedirektoratet" || quotes.includes(p.input)) };
}
// A service a kommune has registered in Felles datakatalog, and the project's draft service types it is read as (issue #191).
const NO_TYPE_BECAUSE = { internal: "den er for kommunens egne ansatte, folkevalgte eller samarbeidspartnere", technical: "den er en test, en mal, en meldingsboks eller et signeringssteg",
  no_section_found: "prosjektet har ikke funnet en paragraf som legger tjenesten til kommunen" };
function kommuneReading(r) {
  if (!r.project_reading) return null;
  if (r.service_types.length) return el("div", {}, "KI (" + readBy([r]) + ") har koblet den til: ", r.service_types.flatMap((t, i) => [i ? ", " : "", link("service-type/" + enc(t.id), t.label)]), " ", typesByAi(r.service_types, "Tjenestetypene er skrevet"));
  return el("div", { class: "soft" }, r.project_reading === "left_out" ? ["Ikke knyttet til en tjenestetype: " + (NO_TYPE_BECAUSE[r.left_out_reason] || r.left_out_reason) + ". Lest av KI (" + readBy([r]) + "). ", notReviewed()] : "Registrert etter at prosjektet leste katalogen, og ikke lest ennå.");
}
function registeredBlock(t) {
  const rows = t.registered_services || [];
  if (!rows.length) return null;
  return el("section", { class: "group" }, el("h2", { class: "small" }, "Registrert av kommuner i Felles datakatalog (" + number(rows.length) + ")"),
    el("p", { class: "soft" }, "Tjenester kommuner selv har registrert, og som prosjektet leser som denne tjenestetypen. Kommunene oppgir ingen lovhjemmel; koblingen er laget av KI (" + readBy(rows) + ") og er ikke validert. Andre kommuner kan tilby det samme uten å ha registrert det. ", notReviewed()),
    el("ul", { class: "list" }, rows.map(r => el("li", {}, outside(r.catalogue_page, r.title), el("div", { class: "soft" }, r.authority_name || "Organet er ikke oppgitt")))));
}
// Where a service comes from (issue #866). The list is one, and each service names its sources: our own reading of the laws, and Regel-IDE's list.
const fromRegelide = t => (t.sources || []).filter(s => s.source === "regelide_kommune"), madeHere = t => (t.sources || []).some(s => s.source === "own");
// Where KI found a service of the state, or a state body's page about a service of the kommune.
const FOUND_AT = { own_page: "virksomhetens egen side", catalogue_service: "Felles datakatalog", form: "Oppgaveregisteret", tilskudd_no: "tilskudd.no", regelide: "Regel-IDEs katalog" };
const foundAt = t => (t.sources || []).filter(s => FOUND_AT[s.source]), listedOf = words => words.length < 2 ? words.join("") : words.slice(0, -1).join(", ") + " og " + words[words.length - 1];
// What KI found on the websites of the kommuner it read. The others were not read, so it is always "at least".
const onSites = t => t.kommune_sites && t.kommune_sites.pages ? t.kommune_sites : null, siteCount = s => number(s.kommuner) + " av de " + number(s.kommuner_read) + " kommunene vi har lest";
const sourceWords = t => [madeHere(t) ? "lovteksten, lest av KI for oss" : null, fromRegelide(t).length ? "Regel-IDE" : null, onSites(t) ? "kommunenes nettsider" : null, ...new Set(foundAt(t).map(s => FOUND_AT[s.source]))].filter(Boolean);
const sourceNames = t => listedOf(sourceWords(t));
const kommunerWithForm = n => n === 1 ? "1 kommune" : number(n) + " kommuner";
const servicesNamed = rows => rows.map((s, i) => [i ? ", " : "", link("service-type/" + enc(s.id), s.label)]);
function serviceTypeItem(t) {   // one service in the list, with the narrower services it holds
  return el("li", {}, link("service-type/" + enc(t.id), t.label), t.level === "kommune" ? null : el("span", { class: "tag", style: "margin-left:8px" }, ofState(t) ? providedBy(t) : "ytes av " + providedBy(t)),
    t.recipients ? el("div", {}, "For: " + t.recipients) : null,
    t.parts.length ? el("div", {}, "Deler av tjenesten: ", servicesNamed(t.parts)) : null,
    el("div", { class: "soft" }, [t.legal_basis.length ? null : "Vi har ingen paragraf for den", t.state && t.state.read === "title" ? "KI har bare lest tittelen på siden" : null, t.kommuner_with_a_form ? "Skjema funnet hos " + kommunerWithForm(t.kommuner_with_a_form) : null, onSites(t) ? "Funnet på nettsidene til " + siteCount(onSites(t)) : null,
      (t.registered_services || []).length ? number(t.registered_services.length) + " registrert av kommuner i Felles datakatalog" : null, (sourceWords(t).length > 1 ? "Kilder: " : "Kilde: ") + sourceNames(t)].filter(Boolean).join(" · ")));
}
const REGELIDE_RIGHT = { legal_basis: "hjemlene", local_level: "hva kommunen kan bestemme selv", purpose_and_result: "formål og resultat", form: "koblingene mellom skjema og tjeneste" };
const checkedBy = rows => [...new Set(rows.flatMap(t => t.legal_basis).filter(b => b.checked_by).map(b => b.checked_by.model + " " + b.checked_by.version))].join(", ");
// What the list is made from, who made each part, and how often each was right where someone has counted. Said on the list itself.
function listSources(body) {
  const { entries, measured_by_regelide: measured, more_of_the_state: more, kommuner_read } = body.page.sources, theirs = body.data.flatMap(fromRegelide), state = body.data.filter(ofState), shown = body.data.filter(onSites), found = body.data.filter(t => t.kommune_sites && t.kommune_sites.reading !== "in"), placed = readBy(theirs.map(s => ({ read_by: s.placed_by, read_on: s.placed_on })));
  return el("details", { class: "more", id: "tjenestekilder" }, el("summary", {}, "Slik er oversikten laget, og hvor sikker den er"),
    el("ul", { class: "list" },
      el("li", {}, el("strong", {}, "Lovteksten, lest av KI for oss: " + number(entries.own) + " tjenester."), " Skrevet av KI (" + aiWrote(body.data.filter(madeHere)) + ") ut fra lover og noen sentrale forskrifter."),
      theirs.length ? el("li", {}, el("strong", {}, "Regel-IDE: " + number(entries.regelide_kommune) + " tjenester."), " Listen er laget av KI hos Regel-IDE, datert " + day(theirs[0].written_on) + ". De oppgir ikke hvilken modell. ", outside(theirs[0].url, "Se listen hos Regel-IDE"), ". ",
        measured.length ? "Regel-IDE har latt KI kontrollere stikkprøver. Riktig var " + measured.map(m => number(m.right) + " av " + number(m.drawn) + " for " + (REGELIDE_RIGHT[m.what] || m.what)).join(", ") + "." : null) : null,
      shown.length ? el("li", {}, el("strong", {}, "Kommunenes egne nettsider: " + number(shown.length) + " tjenester."), " KI (" + readBy(shown.map(t => ({ read_by: t.kommune_sites.generated_by, read_on: t.kommune_sites.written_on }))) + ") har lest nettsider hos " + number(kommuner_read) + " kommuner. " + number(found.length) + " av tjenestene hadde vi ikke fra før. "
        + "En annen KI-modell (" + checkedBy(body.data.filter(t => t.kommune_sites)) + ") har kontrollert paragrafene KI fant til dem. De andre kommunene er ikke lest. ", outside(REPO + "/blob/main/docs/lab/2026-12-27-kommune-services.md", "Se hvordan de er valgt og kontrollert"), ". ", notReviewed()) : null,
      state.length ? el("li", {}, el("strong", {}, "Statlige virksomheters egne nettsider: " + number(state.length) + " tjenester."), " KI (" + aiWrote(state) + ") har lest sidene, valgt tjenestene og koblet dem til paragrafer. En annen KI-modell (" + checkedBy(state) + ") har kontrollert koblingene. Den kalte mange av dem delvise, og det står ved paragrafen. ",
        outside(REPO + "/blob/main/docs/lab/2026-12-27-state-services.md", "Se hvordan de er valgt og kontrollert"), ". ", notReviewed()) : null,
      more ? el("li", {}, el("strong", {}, "Flere statlige tjenester: " + number(more) + "."), " KI (Claude Opus 5.6) har skrevet dem ut fra virksomhetenes nettsider, Felles datakatalog, Oppgaveregisteret og tilskudd.no, og lett etter paragrafene. Det står ved tjenesten når den ikke fant noen. ", outside(REPO + "/blob/main/docs/lab/2026-12-27-state-services.md", "Se hvor sikre koblingene er"), ". ", notReviewed()) : null,
      theirs.length ? el("li", {}, el("strong", {}, "Slått sammen av KI"), " (" + placed + "), som har vurdert hvilke oppføringer som er samme tjeneste. Derfor er oversikten kortere enn listene til sammen. ", notReviewed()) : null,
      theirs.length ? el("li", {}, el("strong", {}, "Skjemaene:"), " KI (Claude Opus 5.6) leste for oss 60 tilfeldige koblinger mellom skjema og tjeneste 26.12.2026. Etter KI-ens vurdering passet 57, én passet delvis og to passet ikke. Ingen person har kontrollert det. ",
        outside(REPO + "/blob/main/docs/lab/2026-12-26-regel-ide-form-links.md", "Se alle 60"), ".") : null));
}
const NO_FIELD = "Andre tjenester";
// The services by the field a reader looks for them in, those without one last.
const inFields = rows => [...new Set(rows.map(t => t.field || NO_FIELD))].sort((x, y) => (x === NO_FIELD) - (y === NO_FIELD) || x.localeCompare(y, "nb")).map(f => [f, rows.filter(t => (t.field || NO_FIELD) === f)]);
const NO_MINISTRY = "uten-departement", noMinistry = "Enhetsregisteret viser ikke noe departement";
// How many services of the state the list shows, from how many bodies, and how many show a section. It counts the ministry the reader has chosen.
// ``more`` are those that stand by body, each with the sections found for it.
function stateLead(rows, ministry, more = []) {
  const bodies = new Set([...rows.map(t => t.state.body), ...more.map(r => r.body)]).size, withLaw = [...rows, ...more].filter(t => t.legal_basis.length).length, all = rows.length + more.length, one = all === 1;
  return "Her er " + number(all) + (one ? " tjeneste" : " tjenester") + " fra " + number(bodies) + (bodies === 1 ? " statlig virksomhet" : " statlige virksomheter") + (!ministry ? "" : ministry === NO_MINISTRY ? " der Enhetsregisteret ikke viser noe departement" : " under " + ministry) + ". "
    + (!withLaw ? (one ? "Vi har ingen paragraf for den." : "Vi har ingen paragrafer for dem.") : withLaw === all ? (one ? "Den viser paragrafene den bygger på." : "Hver av dem viser paragrafene den bygger på.") : number(withLaw) + " av dem viser paragrafene de bygger på. For de andre har vi ikke funnet noen.");
}
// The rest of the state's services (issue #866), each with the sections KI found for it, folded: each leads to the body's own page, and says when KI saw less than the page.
const READ_ONLY = { title: "KI har bare lest tittelen på siden", register: "KI har bare funnet den i et register" };
const MORE_SHOWN = 50;
// How many show a section, and which model checked them. That none was found is never said to mean that there is none.
const lawSaid = (rows, law) => !rows.some(r => r.basis_on) ? "Vi har ikke lett etter paragrafer for dem ennå. " : !law ? "Vi fant ingen paragrafer for dem. Det betyr ikke at de mangler hjemmel. "
  : number(law) + (law === 1 ? " av dem viser paragrafene den bygger på" : " av dem viser paragrafene de bygger på") + ", valgt av KI (" + readBy(rows.filter(r => r.basis_on).map(r => ({ read_by: r.basis_by, read_on: r.basis_on }))) + ") og kontrollert av en annen KI-modell (" + checkedBy(rows) + "). At det ikke står noen, betyr ikke at tjenesten mangler hjemmel. ";
// Each law once, with its sections after it.
const lawsInShort = bases => [...bases.reduce((m, b) => { const law = b.in_build ? docName(b.document_title, b.document_short_title) : b.ref; return m.set(law, [...(m.get(law) || []), b.in_build ? sectionName(b.section_number) : ""]); }, new Map())].map(([law, of]) => (law + " " + of.join(", ")).trim()).join("; ");
const stateMoreWords = r => [r.label, r.recipients, r.result, r.body].filter(Boolean).join(" ").toLowerCase();
function stateMoreItem(r) {
  const at = r.sources[0];
  return el("li", {}, outside(at.url, r.label), r.recipients ? el("div", { class: "soft" }, "For: ", r.recipients) : null, r.result ? el("div", {}, r.result) : null,
    r.legal_basis.length ? el("details", { class: "more" }, el("summary", {}, "Bygger på: " + lawsInShort(r.legal_basis)), el("ul", { class: "list" }, r.legal_basis.map(b => typeBasisItem({ ...b, source: "state" })))) : null,
    r.why_none ? el("div", {}, "Vi har ingen paragraf. KI skriver: «" + r.why_none + "»") : null, leftOut({ state: r }),
    r.funding_said ? el("div", { class: "soft" }, "Penger: " + r.funding_said + ", ifølge tilskudd.no") : null,
    el("div", { class: "soft" }, [READ_ONLY[r.read], r.basis_on ? null : "Vi har ikke lett etter paragrafer ennå", "Kilde: " + listedOf([...new Set(r.sources.map(s => FOUND_AT[s.source]))])].filter(Boolean).join(" · "), r.service_type_id ? [" · ", link("service-type/" + enc(r.service_type_id), "Vi har den også som kommunal tjeneste")] : null));
}
// On a section's page: the services of the state that have no page of their own and rest on the section.
function stateServicesHere(body) {
  const rows = body.data, item = r => el("li", {}, outside(r.url, r.label), " ", el("span", { class: "tag" }, r.body), el("div", { class: "soft" }, "Paragrafen " + basisRole([r.role], true) + "."), r.fit_note ? el("div", { class: "soft" }, "KI mener paragrafen bare dekker en del av tjenesten. " + r.fit_note) : null);
  return el("section", { class: "group", id: "liste-statlige", tabindex: "-1", "aria-label": "Flere statlige tjenester som bygger på paragrafen" }, el("h3", {}, "Flere statlige tjenester som bygger på paragrafen (" + number(rows.length) + ")"),
    el("p", {}, "KI (" + aiWrote(rows.map(r => ({ generated_by: r.generated_by, drafted: r.written_on }))) + ") har koblet dem til paragrafen. En annen KI-modell har kontrollert koblingene. Lenken går til virksomheten. ", notReviewed()),
    el("ul", { class: "list" }, rows.slice(0, 5).map(item)), rows.length > 5 ? el("details", { class: "more" }, el("summary", {}, "Vis de " + number(rows.length - 5) + " neste"), el("ul", { class: "list" }, rows.slice(5).map(item))) : null, caveats(body));
}
// By body, and each body's list is made when it is opened: there are thousands. With words to look for, the first that fit are shown at once.
function stateMoreBlock(rows, asks) {
  if (!rows.length) return null;
  const by = [...new Set(rows.map(r => r.body))].sort((x, y) => x.localeCompare(y, "nb")).map(b => [b, rows.filter(r => r.body === b)]);
  const known = rows.filter(r => r.service_type_id).length;   // these are on the list as a kommune's, and are not counted once more
  const head = el("h2", { class: "small", id: "flere-statlige" }, "Flere statlige tjenester (" + number(rows.length - known) + ")"), law = rows.filter(r => !r.service_type_id && r.legal_basis.length).length, made = "KI (" + aiWrote(rows.map(r => ({ generated_by: r.generated_by, drafted: r.written_on }))) + ") har skrevet dem ut fra virksomhetenes nettsider og offentlige registre. " + lawSaid(rows, law);
  if (asks) return el("section", { class: "group" }, head, el("p", { class: "soft" }, made, notReviewed()),
    el("ul", { class: "list" }, rows.slice(0, MORE_SHOWN).map(r => { const item = stateMoreItem(r); item.append(el("div", { class: "soft" }, r.body)); return item; })),
    rows.length > MORE_SHOWN ? el("p", {}, "Her er de første " + number(MORE_SHOWN) + ". Skriv flere ord for å finne resten.") : null);
  return el("section", { class: "group" }, head, el("p", {}, made, "Lenken går til virksomhetens egen side eller til registeret. ", known ? number(known) + " til står også i oversikten som kommunale tjenester, og er ikke talt med i overskriften. " : null, notReviewed()),
    by.map(([name, held]) => { const fold = el("details", { class: "more" }, el("summary", {}, name + " (" + number(held.length) + ")"));
      const fill = () => { if (fold.children.length === 1) fold.append(el("ul", { class: "list" }, held.map(stateMoreItem))); };
      fold.addEventListener("toggle", fill); if (by.length === 1) { fold.setAttribute("open", ""); fill(); } return fold; }));
}
// The list, with the picture of it at the top (services_picture.js). The address says who gives the services shown, and for the state which ministry.
async function serviceTypesView(asked, ministryAsked) {
  const movedOn = pageWatch();
  const body = await api("/service-types"), all = body.data, byName = (x, y) => x.label.localeCompare(y.label, "nb"), known = new Map(all.map(t => [t.id, t])), under = t => (t.state || t).ministry || NO_MINISTRY;
  if (movedOn()) return;
  // The rest of the state's services (issue #866) are not sorted by area, so they are not in the picture. They are a file of their own: it is
  // fetched when the reader opens the state's list or begins to search. Until then the page has only their number.
  const rest = body.page.sources.more_of_the_state || 0, own = rows => rows.filter(r => !r.service_type_id), moreWords = new Map(); let more = [], lost = false, asked_for = null;
  const fetchMore = () => asked_for || (asked_for = !rest ? Promise.resolve() : api("/state-services").then(b => { more = b.data; for (const r of more) moreWords.set(r, stateMoreWords(r)); fill(); }, () => { lost = true; }));
  const givers = SERVICE_GIVERS.filter(([, , , has]) => all.some(has)), state = all.filter(ofState), bodies = [...new Set(state.map(providedBy))], classes = classesOf(all);
  let level = givers.some(g => g[0] === asked) ? asked : "", ministry = level === "stat" ? ministryAsked || "" : "", chosen = null;
  visit("Tjenester");
  const words = new Map(all.map(t => [t, [t.label, t.recipients, t.purpose, t.result, t.state && t.state.body, ...(t.sources || []).map(s => s.title)].filter(Boolean).join(" ").toLowerCase()]));
  const search = el("input", { type: "search", id: "tjeneste-filter", placeholder: "f.eks. pass, barnehage, sykepenger", autocomplete: "off" }), count = el("p", { class: "soft count", role: "status" }), cards = el("div", { class: "sv-cards" }), beside = el("div", {}), further = el("div", {}), about = el("p", { hidden: "" });
  const pick = el("select", { id: "tjeneste-departement" }); let ministries = [];
  function fill() {
    const held = [...state, ...own(more)]; ministries = [...new Set(held.map(under))].sort((x, y) => (x === NO_MINISTRY) - (y === NO_MINISTRY) || x.localeCompare(y, "nb"));
    pick.replaceChildren(el("option", { value: "" }, "Alle departementer"), ...ministries.map(m => el("option", { value: m, selected: m === ministry ? "" : null }, (m === NO_MINISTRY ? noMinistry : m) + " (" + number(held.filter(t => under(t) === m).length) + ")")));
  }
  fill(); if (level === "stat") await fetchMore();
  if (movedOn()) return;
  if (!ministries.includes(ministry)) ministry = "";
  const pickBox = el("label", { for: "tjeneste-departement" }, "Departement", pick);
  // A narrower service stands under the one it is a part of. When the words asked for are only in the narrower one, the broader one is shown with it.
  const withParts = rows => [...new Set(rows.map(t => t.part_of && known.has(t.part_of.id) ? known.get(t.part_of.id) : t))].sort(byName);
  const asks = () => search.value.trim().toLowerCase().split(/\s+/).filter(Boolean), said = (t, w) => w.every(x => words.get(t).includes(x)), givenHere = t => (!level || SERVICE_GIVERS.find(g => g[0] === level)[3](t)) && (!ministry || under(t) === ministry);
  const lists = own => givers.map(([key, name, , has], w) => [key, name, own.filter(t => level ? key === level && has(t) : serviceRing(t) === w)]).filter(l => l[2].length).map(([, name, rows]) => [el("h4", {}, name + " (" + number(rows.length) + ")"), el("ul", { class: "list" }, withParts(rows).map(serviceTypeItem))]);
  const card = ([id, , name], found, open) => { const own = found.filter(t => serviceClass(t) === id); if (!own.length) return null;
    return el("section", { class: "sv-card" + (id === chosen ? " on" : "") }, el("h3", {}, name), el("div", { class: "sv-bar", "aria-hidden": "true" }, SERVICE_GIVERS.map(([, , colour], w) => [colour, own.filter(t => serviceRing(t) === w).length]).filter(b => b[1]).map(([colour, n]) => el("i", { style: "flex:" + n + ";background:var(" + colour + ")" }))), el("p", { class: "soft" }, givenBy(own)),
      el("details", { class: "more", open: open ? "" : null }, el("summary", {}, "Se tjenestene", el("span", { class: "unseen" }, " i " + name)), el("p", {}, el("span", { class: "tag draft merke-ki" }, "Skrevet av KI"), notReviewed()), lists(own))); };
  function draw() {
    const w = asks(), fits = t => givenHere(t) && said(t, w); chosen = picture.show(fits, w.length > 0);
    const here = all.filter(givenHere), found = all.filter(fits), shown = classes.filter(c => !chosen || c[0] === chosen), in_ = found.filter(t => !chosen || serviceClass(t) === chosen);
    // Those not sorted by area stand after the areas: with the state's list, and wherever the words asked for are in them. Not when the reader has chosen an area.
    const moreHere = level === "stat" ? more.filter(r => !ministry || under(r) === ministry) : level ? [] : more, looked = w.length ? (level === "stat" ? moreHere : more).filter(r => w.every(x => moreWords.get(r).includes(x))) : level === "stat" && !chosen ? moreHere : [];
    const n = w.length ? found.length + (level && level !== "stat" ? 0 : own(looked).length) : in_.length + own(looked).length;
    count.replaceChildren(w.length ? number(n) + " av " + number(here.length + own(moreHere).length) + " tjenester" : number(n) + (n === 1 ? " tjeneste" : " tjenester"));
    further.replaceChildren(...[lost ? el("p", { class: "caveat" }, "Vi fikk ikke hentet " + number(rest) + " av de statlige tjenestene. Prøv å laste siden på nytt.") : null, stateMoreBlock(looked, w.length > 0)].filter(Boolean));
    cards.replaceChildren(...shown.map(c => card(c, found, w.length || chosen || (ministry && found.length <= 40))).filter(Boolean));
    // The words are looked for with the others as well, so that a reader who does not know who has the service still finds it.
    const others = w.length && (level || ministry) ? all.filter(t => !givenHere(t) && said(t, w)) : [];
    beside.replaceChildren(...[found.length || looked.length ? null : el("p", {}, "Ingen tjenester passer med ordene her. Oversikten er ikke fullstendig, så tjenesten kan finnes likevel."), others.length ? el("section", { class: "group" }, el("h3", {}, "Hos andre (" + number(others.length) + ")"), el("ul", { class: "list" }, withParts(others).map(serviceTypeItem))) : null].filter(Boolean));
    who.forEach(([key, b]) => b.setAttribute("aria-pressed", String(key === level))); pickBox.hidden = level !== "stat" || ministries.length < 2;
    about.hidden = level !== "stat"; if (level === "stat") about.replaceChildren(stateLead(all.filter(givenHere), ministry, own(moreHere)));
  }
  const go = () => { history.replaceState(null, "", "#service-types" + (level ? "/" + level + (ministry ? "/" + enc(ministry) : "") : "")); draw(); };   // the address can be shared
  const who = givers.map(([key, name, colour, has]) => [key, el("button", { type: "button", style: "--c:var(" + colour + ")", onclick: () => { level = level === key ? "" : key; ministry = ""; pick.value = ""; go(); if (level === "stat" && !asked_for) fetchMore().then(draw); } }, el("span", {}, name.replace("Fylkes", "Fylkes\u00ad")), el("b", {}, number(all.filter(has).length + (key === "stat" ? rest : 0))), el("small", {}, key === "stat" ? rest ? "hele landet" : number(bodies.length) + (bodies.length === 1 ? " virksomhet" : " virksomheter") : key === "kommune" ? "der du bor" : "fylket ditt"))]);
  const picture = servicePicture.draw(all, () => draw());
  let wait = 0; search.addEventListener("input", () => { clearTimeout(wait); wait = setTimeout(() => { draw(); if (!asked_for) fetchMore().then(draw); }, 120); }); pick.addEventListener("change", () => { ministry = pick.value; go(); });
  // What the list shows by itself: how many classes a reader meets both the kommune and the state in, and who gives most of the state's on it.
  const held = classes.filter(([id]) => all.some(t => serviceClass(t) === id)).length, both = classes.filter(([id]) => ["kommune", "stat"].every(key => all.some(t => serviceClass(t) === id && SERVICE_GIVERS.find(g => g[0] === key)[3](t)))).length, most = bodies.map(b => [b, state.filter(t => providedBy(t) === b).length]).sort((x, y) => y[1] - x[1]).slice(0, 3);
  const loan = all.find(t => !ofState(t) && /^startlån/i.test(t.label)), aid = state.find(t => /^bostøtte/i.test(t.label)), none = all.filter(t => !t.legal_basis.length).length;
  draw();
  show(trailBar(), el("div", { class: "sv-top" }, el("div", { class: "sv-head" },
      el("p", {}, el("span", { class: "tag draft merke-ki" }, "Skrevet av KI"), notReviewed()), el("h1", { class: "small" }, "Hvilke tjenester finnes, og hvem gir deg dem?"), servicesOrSolutions("service-types"),
      rest ? el("p", { class: "lead" }, "Vi har " + number(all.length + rest) + " tjenester på listen. " + number(all.length) + " av dem er sortert i " + number(held) + (held === 1 ? " område" : " områder") + ", og står i bildet." + (both ? " I " + number(both) + " av områdene får du tjenester fra både kommunen og staten." : "")) :
      el("p", { class: "lead" }, number(all.length) + " tjenester i " + number(held) + (held === 1 ? " område." : " områder.") + (both ? " I " + number(both) + " av dem får du tjenester fra både kommunen og staten." : "")),
      el("div", { class: "sv-who", role: "group", "aria-label": "Vis bare tjenester fra" }, who.map(w => w[1])),
      rest ? el("p", {}, "De andre " + number(rest) + " er fra staten, og er ikke sortert i områder ennå. ", el("button", { type: "button", class: "sv-rest", onclick: () => { level = "stat"; ministry = ""; pick.value = ""; search.value = ""; go(); fetchMore().then(() => { draw(); const at = document.getElementById("flere-statlige") || further; at.setAttribute("tabindex", "-1"); at.scrollIntoView(); at.focus({ preventScroll: true }); }); } }, "Se dem, virksomhet for virksomhet")) : null,
      el("div", { class: "sv-see" }, most.length > 2 ? el("p", {}, el("strong", {}, listedOf(most.map(m => m[0]))), " står for " + number(most.reduce((n, m) => n + m[1], 0)) + " av de " + number(state.length) + " statlige tjenestene " + (rest ? "i bildet." : "på listen.")) : null,
        loan && aid ? el("p", {}, "Hjelp til det samme kan komme fra flere: kommunen gir ", link("service-type/" + enc(loan.id), "startlån"), ", og staten gir ", link("service-type/" + enc(aid.id), "bostøtte"), ".") : null,
        el("p", { class: "soft" }, "KI har laget listen. Den er ikke fullstendig, " + (state.length && !rest ? "og staten har mange flere tjenester enn disse, " : "") + "så antallet sier ikke hvem som gjør mest." + (none ? " For " + number(none) + " av dem" + (rest ? " som er i bildet," : "") + " har vi ingen paragraf." : "")), el("details", { class: "more" }, el("summary", {}, "Hvilken KI, og når"), el("p", { class: "soft" }, aiWrote(all) + ".")))), picture.node),
    el("h2", { class: "small", id: "tjeneste-liste" }, "Tjenestene, område for område"),
    el("div", { class: "tablebar" }, el("label", { for: "tjeneste-filter" }, "Finn en tjeneste", search), pickBox, count), about, cards, further, beside,
    el("h2", { class: "small" }, "Mer om oversikten"), listSources(body),
    el("ul", { class: "list" }, el("li", {}, link("build-basis", "Se hvilke av kommunenes tjenester som kan bygges fra det vi har, og hva som mangler for resten")),
      el("li", {}, link("kostra-functions", "Se hva kommunene bruker på hver KOSTRA-funksjon, og hvilke funksjoner vi ikke har koblet til en tjeneste")),
      el("li", {}, link("catalogue", "Se tjenestene offentlige organer selv har registrert i Felles datakatalog")),
      el("li", {}, link("regelide", "Se tjenester fra hele det offentlige for familier med alvorlig sykt barn (forslag fra KI hos Regel-IDE)"))),
    reviewIt(), caveats(body));
  foot(quotedOnly(body, []));
}
// What another source says of the service, with its name beside it: nothing of it is told as ours.
const LOCAL_LEVEL = { nasjonalt_lik: "Likt i hele landet", lokalt_skjonn: "Kommunen bruker skjønn", lokal_forskrift_mulig: "Kommunen kan lage egen forskrift", lokal_forskrift_pakrevd: "Kommunen må lage egen forskrift" };
const madeByRegelide = s => el("p", { class: "soft" }, "Skrevet av KI hos Regel-IDE, datert " + day(s.written_on) + ". De oppgir ikke hvilken modell. ", outside(s.url, "Se listen hos Regel-IDE"), ". ", notReviewed());
// A service only another source has: what it is for, and what the user gets, in that source's words.
function purposeBlock(t) {
  const s = fromRegelide(t)[0];
  return !s || !(t.purpose || t.result) ? null : el("section", { class: "group", "aria-label": "Hva tjenesten er" }, t.purpose ? el("p", {}, t.purpose) : null, t.result ? el("p", {}, el("strong", {}, "Resultat: "), t.result) : null, madeByRegelide(s));
}
function localChoiceBlock(t) {
  const rows = fromRegelide(t).filter(s => LOCAL_LEVEL[s.local_level]);
  return !rows.length ? null : el("section", { class: "group" }, el("h2", { class: "small" }, "Hva kommunen kan bestemme selv"),
    rows.map(s => el("div", {}, rows.length > 1 ? el("h3", {}, s.title) : null, el("p", {}, el("strong", {}, LOCAL_LEVEL[s.local_level] + "."), s.local_discretion ? " " + s.local_discretion : "", s.local_regulation_basis ? " Hjemmel for egen forskrift: " + s.local_regulation_basis + "." : ""))),
    madeByRegelide(rows[0]));
}
// What only a service of the state has: what the user gets, who has it and the ministry above, and sections that no longer hold.
function stateBlock(t) {
  const s = t.state, m = s.ministry_source;
  return el("div", {}, t.result ? el("p", {}, el("strong", {}, "Resultat: "), t.result) : null,
    s.ministry ? el("p", {}, m.unit === s.body ? s.body : s.body + " (vi har slått opp " + m.unit + ")", " ligger under ", link("departementer/" + enc(s.ministry) + "/tjenester", s.ministry), ". ", el("span", { class: "soft" }, "Kilde: ", outside(m.url, "Enhetsregisteret"), ", " + day(m.read_on) + "."))
      : el("p", {}, "Enhetsregisteret oppgir ikke noe departement over " + s.body + "."));
}
function leftOut(t) {
  const rows = (t.state || t.kommune_sites || { left_out: [] }).left_out, count = reason => rows.filter(r => r.reason === reason).length, lost = count("quote_not_in_section"), other = rows.length - lost, some = n => number(n) + (n === 1 ? " paragraf" : " paragrafer");
  return !rows.length ? null : el("p", { class: "soft" }, lost ? some(lost) + " vises ikke, fordi ordene KI bygget på, ikke lenger står der. " : null, other ? some(other) + " vises ikke, fordi " + (other === 1 ? "den" : "de") + " ikke gjelder i dag." : null);
}
function foundBlock(t) {
  const rows = foundAt(t);
  return !rows.length ? null : el("section", { class: "group" }, el("h2", { class: "small" }, "Hvor KI fant tjenesten"),
    el("ul", { class: "list" }, rows.map(s => el("li", {}, outside(s.url, s.title), el("div", { class: "soft" }, "Fra " + FOUND_AT[s.source] + ".")))),
    t.state && t.state.read === "title" ? el("p", {}, "KI har bare lest tittelen på siden, ikke resten av teksten.") : null,
    el("p", { class: "soft" }, "Koblet til tjenesten av KI (" + readBy(rows.map(s => ({ read_by: s.placed_by, read_on: s.placed_on }))) + "). ", notReviewed()));
}
// The pages on the kommuner's own websites. A kommune that is not here is never said to lack the service.
const SITES_SHOWN = 6;
function sitesBlock(t, body) {
  const s = onSites(t);
  if (!s || !body || !body.data.length) return null;
  const by = [...body.data.reduce((m, p) => m.set(p.kommune_code, [...(m.get(p.kommune_code) || []), p]), new Map()).values()];
  const items = rows => el("ul", { class: "list" }, rows.map(of => el("li", {}, el("strong", {}, of[0].kommune + ": "), of.map((p, i) => [i ? ", " : "", outside(p.url, p.title)]))));
  return el("section", { class: "group", id: "kommunenes-sider" }, el("h2", { class: "small" }, "Slik skriver kommunene om tjenesten"),
    el("p", {}, "KI (" + readBy([{ read_by: s.generated_by, read_on: s.written_on }]) + ") fant tjenesten på nettsidene til " + siteCount(s) + ". Flere kommuner kan ha den. ", notReviewed()),
    items(by.slice(0, SITES_SHOWN)), by.length > SITES_SHOWN ? el("details", { class: "more" }, el("summary", {}, by.length - SITES_SHOWN === 1 ? "Vis én kommune til" : "Vis " + number(by.length - SITES_SHOWN) + " kommuner til"), items(by.slice(SITES_SHOWN))) : null);
}
const PLACED = { in: "KI mener dette er samme tjeneste", part: "KI mener dette er en del av en større tjeneste", own: "En tjeneste vi ikke hadde fra før, mener KI" };
function sourcesBlock(t) {
  const theirs = fromRegelide(t);
  if (!theirs.length) return null;
  return el("section", { class: "group", id: "tjenestens-kilder" }, el("h2", { class: "small" }, "Hvor tjenesten kommer fra"), el("ul", { class: "list" },
    madeHere(t) ? el("li", {}, el("strong", {}, "Lovteksten, lest av KI for oss."), " Skrevet av KI (" + aiWrote([t]) + "). ", notReviewed()) : null,
    theirs.map(s => el("li", {}, el("strong", {}, "Regel-IDE: «" + s.title + "»."), " Laget av KI hos Regel-IDE, datert " + day(s.written_on) + ". De oppgir ikke hvilken modell. ", outside(s.url, "Se listen hos Regel-IDE"), ".",
      madeHere(t) && s.purpose ? el("div", {}, s.purpose) : null, s.basis_unsure ? el("div", {}, "Regel-IDE er selv usikker på hjemmelen.") : null,
      s.legal_basis_text ? el("div", { class: "soft" }, "Hjemmel med Regel-IDEs egne ord: " + s.legal_basis_text) : null,
      el("div", { class: "soft" }, PLACED[s.reading] + " (" + readBy([{ read_by: s.placed_by, read_on: s.placed_on }]) + "). ", notReviewed())))),
    t.kommuner_with_a_form ? el("p", {}, "Regel-IDE har funnet skjema for tjenesten hos " + kommunerWithForm(t.kommuner_with_a_form) + ". Andre kommuner kan også ha det. ", link("kommune", "Velg en kommune for å se skjemaene der")) : null);
}
// The rest of each chapter the service's sections stand in (issue #157): what the law says around them, often on application,
// decision, time limits and appeal. The chapters and their sections are Lovdata's own. Only a section the service is read
// from has a role, the project's; the others have none, and none is guessed.
function chapterBlock(t) {
  const chapters = t.chapters || [];
  if (!chapters.length) return null;
  const docOf = new Map(t.legal_basis.map(b => [b.document_id, docName(b.document_title, b.document_short_title)]));
  const others = chapters.reduce((n, c) => n + c.sections.filter(s => !s.basis_roles.length).length, 0);
  return el("section", { class: "group" }, el("h2", { class: "small" }, "Resten av kapitlene paragrafene står i"),
    el("p", { class: "soft" }, "Alle paragrafene i " + (chapters.length === 1 ? "kapitlet" : "de " + number(chapters.length) + " kapitlene") + ", i lovens rekkefølge. Står en paragraf ikke i noe kapittel, vises paragrafene i loven som heller ikke gjør det. "
      + number(others) + " av dem er ikke blant paragrafene tjenesten er lest ut av. Kapitlene kan si mer om tjenesten, for eksempel om søknad, vedtak, frister og klage. De andre har ingen rolle fra prosjektet; les teksten selv."),
    chapters.map(c => el("div", {}, el("h3", {}, (docOf.get(c.document_id) ? docOf.get(c.document_id) + ", " : "") + (c.outside_chapters ? "paragrafene som ikke står i et kapittel" : c.title || "Kapittel " + c.number)),
      el("ul", { class: "list" }, c.sections.map(s => el("li", {}, link("section/" + enc(s.id), sectionName(s.number)), sectionOwnTitle(s.number, s.title) ? " " + sectionOwnTitle(s.number, s.title) : "",
        s.basis_roles.length ? el("span", { class: "tag", style: "margin-left:8px" }, basisRole(s.basis_roles)) : null))))));
}
// What a service type's page leaves out. Which rundskriv are read in follows the build (issue #278): `commented` is the answer
// about one section's comments, and is missing when the build has none.
function readIn(commented) {
  const inputs = commented.provenance.map(p => p.input);
  const issuers = kept => [...new Set(commented.provenance.filter(p => p.input !== "helsedirektoratet_commentaries" && kept(p.input)).map(p => p.attribution.replace(/^Kilde: /, "")))];
  const from = issuers(i => !STATEMENT_INPUTS.includes(i)), statementsFrom = issuers(i => STATEMENT_INPUTS.includes(i));
  return (inputs.includes("helsedirektoratet_commentaries") ? "Helsedirektoratets kommentarer fra rundskriv «med kommentarer» står på siden til hver paragraf som har en. " : "")
    + (from.length ? "Rundskriv og veiledere fra " + from.join(" og ") + " står på siden til paragrafer de nevner. " : "")
    + (statementsFrom.length ? "Tolkningsuttalelser fra " + statementsFrom.join(" og ") + " står på siden til paragrafer de nevner. " : "");
}
function typeNotIncluded(bases, hasChapters, commented) {
  const laws = [...new Map(bases.map(b => [b.document_id, b])).values()];
  return el("p", { class: "soft" }, hasChapters ? "Ikke med her: paragrafene utenfor kapitlene som er listet nedenfor (" : "Ikke med: resten av loven (",
    laws.flatMap((b, i) => [i ? ", " : "", link("document/" + enc(b.document_id), "se hele " + docName(b.document_title, b.document_short_title))]),
    "), og rundskriv og veiledere, som ofte sier mest om hvordan kravene skal forstås. ",
    commented ? readIn(commented) + "Andre rundskriv og veiledere er ikke lest inn."
      : "Rundskriv og veiledere er ikke lest inn.");
}
// One section a service rests on: its text word for word and the regulations issued under it. A section that could not be
// fetched says that, and never that its text or its regulations are not there.
function lawQuote(r, again) {
  const name = docName(r.basis.document_title, r.basis.document_short_title) + " " + sectionName(r.basis.section_number);
  if (r.failed) return el("div", { class: "lawquote" }, el("h3", {}, link("section/" + enc(r.basis.section_id), name)), notFetched("lovteksten", again));
  return el("div", { class: "lawquote" }, el("h3", {}, link("section/" + enc(r.basis.section_id), name), r.section && sectionOwnTitle(r.basis.section_number, r.section.title) ? " " + sectionOwnTitle(r.basis.section_number, r.section.title) : "", " ",
      el("span", { class: "tag" }, basisRole([r.basis.role], r.basis.source === "state"))),
    r.section ? pictureNote(r.section.document, r.section) : null,
    sectionText(r.section && r.section.document, r.section, "Vi har ikke teksten til denne paragrafen i dataene."),
    r.documents.length ? [el("p", {}, el("strong", {}, "Forskrifter som er gitt med hjemmel i denne paragrafen (" + number(r.documents.length) + "):")),
      el("ul", { class: "list" }, r.documents.slice(0, 12).map(d => el("li", {}, link("document/" + enc(d.from_document_id), docName(d.from_document_title, d.from_document_short_title))))),
      r.documents.length > 12 ? el("p", { class: "soft" }, "Viser de 12 første. ", link("section/" + enc(r.basis.section_id), "Se alle på paragrafens side")) : null]
      : el("p", { class: "soft" }, "Ingen forskrift i dataene sier at den er gitt med hjemmel i denne paragrafen."),
    r.mentions.length ? [el("p", { class: "soft" }, "Bestemmelser der ordene «hjemmel i» står ved paragrafen i teksten (" + number(r.mentions.length) + "). Det kan være en omtale av paragrafen og ikke bestemmelsens egen hjemmel:"),
      el("ul", { class: "list" }, r.mentions.slice(0, 12).map(m => el("li", {}, m.from_section_id ? link("section/" + enc(m.from_section_id), docName(m.from_document_title, m.from_document_short_title) + " " + sectionName(m.from_section_number))
        : link("document/" + enc(m.from_document_id), docName(m.from_document_title, m.from_document_short_title)))))] : null,
    el("p", { class: "soft" }, r.refers ? number(r.refers) + (r.refers === 1 ? " bestemmelse viser" : " bestemmelser viser") + " til paragrafen. " : "", link("section/" + enc(r.basis.section_id), "Se mer om " + sectionName(r.basis.section_number)), " · ", link("lab/" + enc(r.basis.section_id), "Prøv en endring i lovlaben")));
}
// Why the service rests on these sections (issue #455): short claims an AI wrote, each with links to the sections it is read from. What is
// open stands apart, as questions. The KI block draws nothing without its marks, and a text the gate refused is said not to be here.
function reasoningBlock(t) {
  const r = t.reasoning, heading = "Hvorfor tjenesten bygger på disse paragrafene";
  const claim = c => el("li", {}, c.text, " ", el("span", { class: "ki-refs" }, c.sections.flatMap((s, i) => [i ? ", " : "", describedBy(s)])));
  const cited = r ? r.claims.filter(c => c.sections.length) : [], said = cited.filter(c => !c.question), open = cited.filter(c => c.question);
  const block = cited.length ? kiBlock("reasoning", { ...r, mark: null }, { about: "om paragrafene bak tjenesten" }, el("h2", { class: "small" }, heading),
    said.length ? [el("p", {}, "Slik har KI lest paragrafene:"), el("ul", { class: "list" }, said.map(claim))] : null,
    open.length ? [el("h3", {}, "Dette er ikke avklart"), el("ul", { class: "list" }, open.map(claim))] : null, reviewIt()) : null;
  return block || el("section", { class: "group" }, el("h2", { class: "small" }, heading), el("p", { class: "soft" }, "Vi har ingen begrunnelse å vise nå. En av paragrafene kan være endret siden den ble skrevet."));
}
// Why several rules stand as one service: said of this project's list and not of the law, so it has a place outside the reasoning.
function groupingBlock(t) {
  const g = t.grouping;
  return g && kiMarked(g) ? el("section", { class: "group" }, el("h2", { class: "small" }, "Slik har vi gruppert tjenestene"), el("p", {}, g.text_nb),
    el("p", {}, typesByAi([{ generated_by: g.generated_by, drafted: g.written_on }]))) : null;
}
// Services that are themselves a step in a case, or whose complaints follow rules of their own. They are left out of the list, and the page says so.
const CITIZEN_ELSEWHERE = ["service_type:klage-paa-vedtak", "service_type:klage-paa-karakter", "service_type:partsinnsyn", "service_type:innsyn-i-egne-personopplysninger", "service_type:valg-av-og-fritak-for-meddommere", "service_type:forhaandskonferanse-i-byggesak", "service_type:vitnemaal-og-foering-av-fravaer", "service_type:trygt-og-godt-skolemiljoe", "service_type:barnehageplass", "service_type:tannhelsetjeneste"];
const citizenRight = t => t.legal_basis.filter(b => b.role === "right" && b.in_build);
// The services the workbench for citizens has a draft for. Here and not in workbench_citizen.js, which is fetched later: the service's own page links to it by the same rule (issue #1628).
const citizenDraftFor = t => !ofState(t) && citizenRight(t).length > 0 && !CITIZEN_ELSEWHERE.includes(t.id);
const citizenDraftLink = t => citizenDraftFor(t) ? el("p", {}, link("arbeidsbenk/innbygger/" + enc(t.id), "Fikk du nei? Få et utkast til et spørsmål eller en klage")) : null;
async function serviceTypeView(id) {
  const movedOn = pageWatch();
  const body = await api("/service-types/" + enc(id));
  const t = body.data, ours = madeHere(t);
  // What the service is and the rules for it, in the law's own words: the text of each section the service is read from, and
  // the regulations issued with that section as legal basis. Nothing is rewritten or summed up here.
  // A section that could not be fetched says so in its own place, with a button that asks again (issue #449).
  const readBasis = async b => {
    const [section, incoming, comments] = await Promise.all([api("/sections/" + enc(b.section_id)).catch(notThere), all("/sections/" + enc(b.section_id) + "/referred-by").catch(notThere),
      api("/sections/" + enc(b.section_id) + "/comments").catch(notThere)]);   // null when the build has no comments from rundskriv
    // A regulation's header names its legal basis (HJEMLER). The words "hjemmel i" in running text (HJEMMEL_IN_TEXT)
    // can be a mention of the section and not the regulation's own basis; those are shown apart.
    const under = incoming ? incoming.data : [];
    const documents = [...new Map(under.filter(issuedUnder).map(r => [r.from_document_id, r])).values()];
    const mentions = under.filter(basisInText);
    return { basis: b, section: section && section.data, documents, mentions, comments, refers: incoming ? incoming.data.filter(r => r.type === "HENVISER_TIL").length : 0 };
  };
  const readOrFailed = b => readBasis(b).catch(error => { if (error && error.failed) return { basis: b, failed: true }; throw error; });
  const read = await Promise.all(t.legal_basis.filter(b => b.in_build).map(readOrFailed));
  // One press asks for every section that failed: they often stand in the same law and failed together.
  const waiting = new Map();
  const quote = r => { const node = lawQuote(r, askAgain); if (r.failed) waiting.set(node, r.basis); return node; };
  const askAgain = () => { const now = [...waiting]; waiting.clear(); return Promise.all(now.map(async ([node, b]) => node.replaceWith(quote(await readOrFailed(b))))); };
  const build = ofState(t) ? null : await buildBasisBlock(t.id);   // null when the build has none; it is for what a kommune or fylkeskommune provides
  const sites = onSites(t) ? await api("/service-types/" + enc(id) + "/kommune-pages").catch(notThere) : null;
  const appeal = await appealBlock(t.id);   // null when the build has no rules on complaints
  const lists = await checklistsOn(t.id);   // null for a service without checklists
  const solutions = ofState(t) ? null : await solutionsBlock(t), demo = build && build.body && build.body.data.basis ? null : await demoBlock(t.id, "h2");
  if (movedOn()) return;
  visit(short(t.label, 30));
  const heard = el("div", {});   // open hearings with words for the service (hearings.js)
  show(trailBar(), el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast"), typesByAi([t], "Navn, mottakere og paragrafer er skrevet"), " ", el("span", { class: "tag" }, "ytes av " + providedBy(t)), sourceWords(t).length > 1 || (t.sources && !ours && sourceWords(t).length) ? el("span", { class: "soft" }, " " + (sourceWords(t).length > 1 ? "Kilder: " : "Kilde: ") + sourceNames(t) + ".") : null),
    el("p", { class: "overline" }, "Tjenester og lovhjemler"), el("h1", { class: "small" }, t.label),
    ours ? typeDescription(t.description) : purposeBlock(t),
    t.recipients ? el("p", {}, "For: " + t.recipients) : null,
    citizenDraftLink(t),
    t.state ? stateBlock(t) : null,
    t.result && t.kommune_sites && t.kommune_sites.reading !== "in" ? el("p", {}, el("strong", {}, "Resultat: "), t.result) : null,
    t.part_of ? el("p", {}, "En del av ", servicesNamed([t.part_of]), ".") : null,
    t.parts.length ? el("p", {}, "Deler av tjenesten: ", servicesNamed(t.parts), ".") : null,
    reviewIt(),
    el("p", {}, link(ofState(t) ? "service-types/stat" : "service-types", ofState(t) ? "Alle statens tjenester" : "Alle tjenestene"), t.service_area_id ? [" · ", link("service-area/" + enc(t.service_area_id), "Brukere og kostnad for tjenesteområdet")] : null, build ? [" · ", link("build-basis", "Hva vi har for hver tjeneste")] : null),
    appeal && appeal.node, heard, solutions,
    build && build.node, demo, lists && lists.node,
    el("section", { class: "group" }, el("h2", { class: "small" }, "Paragrafene tjenesten bygger på (" + number(t.legal_basis.length) + ")"),
      t.legal_basis.length ? [el("p", { class: "soft" }, "Det er KI som har valgt paragrafene og vurdert hva de handler om. Det er ikke noe loven eller en myndighet har sagt."),
        el("ul", { class: "list" }, t.legal_basis.map(typeBasisItem))]
        : (t.state || t.kommune_sites || {}).why_none || t.state ? el("p", {}, "Vi har ingen paragraf for tjenesten. ", (t.state || t.kommune_sites).why_none ? ["KI skriver: «" + (t.state || t.kommune_sites).why_none + "» ", notReviewed()] : null)
        : el("p", {}, "Vi har ingen paragraf for tjenesten. " + (t.kommuner_with_a_form ? "Den er med fordi kommuner har skjema for den. " : onSites(t) ? "Den er med fordi kommuner skriver om den på nettsidene sine. " : "") + "Hver kommune kan ha sine egne regler, og det kan finnes statlige regler vi ikke har koblet til den."),
      leftOut(t)),
    localChoiceBlock(t),
    sourcesBlock(t),
    foundBlock(t),
    sitesBlock(t, sites),
    read.length ? el("section", { class: "group" }, el("h2", { class: "small" }, "Lovteksten i disse paragrafene"),
      el("p", { class: "soft", "data-in-full": "" }, "Her er lovteksten ord for ord, fra Lovdatas åpne filer. Vi har ikke skrevet om eller kortet ned noe."),   // the short note may cut it
      el("p", { class: "soft" }, "Under står forskriftene som er gitt med hjemmel i paragrafen. Det kan stå krav til tjenesten i andre paragrafer og forskrifter også. De vises ikke her."),
      read.map(quote),
      typeNotIncluded(read.map(r => r.basis), (t.chapters || []).length, read.map(r => r.comments).find(Boolean))) : null,
    registeredBlock(t),
    chapterBlock(t),
    t.reasoning_text_id ? reasoningBlock(t) : null,
    groupingBlock(t),
    ofState(t) ? null : t.kostra_functions.length ? el("p", { class: "soft", "data-in-full": "" }, "KOSTRA-funksjon " + t.kostra_functions.join(", ") + " (prosjektets lesning av funksjonsnavnene, ikke kontrollert mot KOSTRA-veilederen).") : el("p", { class: "soft" }, "Vi har ikke funnet ut hvilken KOSTRA-funksjon tjenesten hører til."),
    caveats(body), sites && sites.data.length ? caveats(sites) : null);
  putHearingsAbout(heard, "service", t.id);
  foot(quotedOnly(body), build && build.body, lists && lists.body, sites, appeal && appeal.body);
}
async function catalogueView() {
  const movedOn = pageWatch();
  const rows = [];
  let body = null;
  for (let after = null, first = true; first || after; first = false) {
    const part = await api("/catalogue-services", { limit: 200, after });
    body = body || part; rows.push(...part.data); after = part.page.next_after;
  }
  if (movedOn()) return;
  visit("Felles datakatalog");
  const list = el("ol", { class: "list" }), count = el("p", { class: "soft", role: "status" });
  const bodies = [...new Set(rows.map(r => r.authority_name).filter(Boolean))].sort((x, y) => x.localeCompare(y, "nb"));
  const search = el("input", { type: "search", id: "katalog-filter", "aria-label": "Søk i navn og beskrivelse", placeholder: "Søk i navn og beskrivelse" });
  const choose = el("select", { id: "katalog-organ", style: "max-width:100%", "aria-label": "Velg organ" }, el("option", { value: "" }, "Alle organer (" + number(bodies.length) + ")"), bodies.map(b => el("option", { value: b }, b)));
  const own = el("input", { type: "checkbox", id: "katalog-kommuner" });
  const draw = () => {
    const text = search.value.trim().toLowerCase(), organ = choose.value;
    const found = rows.filter(r => (!own.checked || r.project_reading) && (!organ || r.authority_name === organ) && (!text || (r.title + " " + (r.description || "")).toLowerCase().includes(text)));
    count.replaceChildren(number(found.length) + " av " + number(rows.length) + " tjenester" + (found.length > 300 ? ". De første 300 vises; søk eller velg et organ for å snevre inn." : "."));
    list.replaceChildren(...found.slice(0, 300).map(r => el("li", {}, r.catalogue_page ? outside(r.catalogue_page, r.title) : r.title,
      !r.description ? null : r.description.length <= 220 ? el("div", { class: "aswritten" }, r.description) : el("details", {}, el("summary", {}, r.description.slice(0, 180).replace(/\s+\S*$/, "") + " …"), el("div", { class: "aswritten" }, r.description)),
      el("div", { class: "soft" }, r.authority_name || "Organet er ikke oppgitt",
        r.form_id ? [" · oppgir " + number(r.legal_bases_stated) + (r.legal_bases_stated === 1 ? " lovhjemmel" : " lovhjemler") + ": ", link("form/" + enc(r.form_id), "se skjemaet og hjemlene")] : " · oppgir ingen lovhjemmel"), kommuneReading(r))));
  };
  search.addEventListener("input", draw); choose.addEventListener("change", draw); own.addEventListener("change", draw);
  draw();
  show(trailBar(), el("p", { class: "overline" }, "Tjenester og lovhjemler"), el("h1", { class: "small" }, "Tjenester i Felles datakatalog"),
    el("p", { class: "lead" }, number(body.page.services) + " tjenester fra " + number(body.page.bodies) + " offentlige organer, slik organene selv har registrert dem. " + number(body.page.stating_a_legal_basis) + " av dem oppgir en lovhjemmel."),
    el("p", {}, "Navnet lenker til tjenestens side på data.norge.no. ", link("service-types", "Se også prosjektets utkast: tjenester kommunene yter, med lovhjemler")),
    body.page.registered_by_kommuner ? el("p", {}, "Kommuner har registrert " + number(body.page.registered_by_kommuner) + " av dem. KI (" + readBy(rows) + ") har lest dem: " + number(body.page.of_them_with_a_service_type) + " er knyttet til en eller flere av prosjektets tjenestetyper, og dermed til paragrafer. De andre står med grunnen. ", notReviewed()) : null,
    caveats(body), el("p", {}, search, " ", choose), body.page.registered_by_kommuner ? el("p", {}, el("label", { for: "katalog-kommuner" }, own, " Bare tjenester kommuner har registrert")) : null, count, list);
  foot(body);
}
// ---- users and cost of a service area (issue #18): the link from a section is the project's own and not validated; the figures are SSB's ----
// Amounts come in 1000 kroner, as SSB publishes them.
const kroner = thousands => { const n = Number(thousands) * 1000; return n >= 1e9 ? (n / 1e9).toLocaleString("nb-NO", { maximumFractionDigits: 1 }) + " mrd. kr" : (n / 1e6).toLocaleString("nb-NO", { maximumFractionDigits: 1 }) + " mill. kr"; };
const LEVEL = { kommune: "kommunen", fylkeskommune: "fylkeskommunen" };
const BASIS = { age_in_law: "loven oppgir alderen", age_from_grade: "alderen følger av klassetrinn", not_age_limited: "loven setter ingen aldersgrense; gruppen er valgt for planlegging" };
const groupWords = id => { const m = /^group:age:(\d+)(?:-(\d+)|(\+))?$/.exec(id || ""); return m ? (m[3] ? m[1] + " år og eldre" : m[2] ? m[1] + "–" + m[2] + " år" : m[1] + " år") : String(id || ""); };
// Where the law sets no age, the group is the project's planning choice (issue #221). Said next to every figure for the group, never only elsewhere.
const planningGroup = (links, group) => (links || []).some(k => k.group_id === group && k.basis === "not_age_limited");
const planningLimit = group => "Loven setter ingen aldersgrense for disse tjenestene. " + groupWords(group)[0].toUpperCase() + groupWords(group).slice(1)
  + " er prosjektets eget valg av planleggingsgruppe; også yngre mottar tjenestene, og kostnaden gjelder brukere i alle aldre.";
const planningNote = group => el("div", { class: "soft" }, planningLimit(group) + " Beløpet per innbygger i gruppen er derfor ikke det en eldre innbygger koster.");
function costLine(l, links) {
  return el("li", {}, el("strong", {}, l.label), el("span", { class: "tag", style: "margin-left:8px" }, "regnskap " + l.year),
    el("div", {}, "Netto driftsutgifter " + kroner(l.net) + " (brutto " + kroner(l.gross) + ") i " + number(l.kommuner) + " kommuner."),
    l.users ? el("div", {}, number(l.users) + " brukere (" + l.users_label + ", " + l.users_year + ") i " + number(l.kommuner_with_users) + " kommuner med tall: "
      + number(l.net_kroner_per_user) + " kr netto per bruker.") : el("div", { class: "soft" }, "Prosjektet har ikke et brukertall fra SSB for denne linjen."),
    l.residents ? el("div", {}, number(l.residents) + " innbyggere " + groupWords(l.group_id) + " (" + l.residents_year + "): " + number(l.net_kroner_per_resident) + " kr netto per innbygger i gruppen.") : null,
    l.residents && planningGroup(links, l.group_id) ? planningNote(l.group_id) : null,
    el("div", { class: "soft" }, "KOSTRA-funksjon " + l.functions.join(", ") + "."));
}
function serviceAreaBlock(a) {
  return el("div", {}, el("p", {}, link("service-area/" + enc(a.id), a.label), el("span", { class: "tag", style: "margin-left:8px" }, "ytes av " + (LEVEL[a.level] || a.level))),
    a.cost_lines.length ? el("ul", { class: "list" }, a.cost_lines.map(l => costLine(l, a.links)))
      : el("p", { class: "soft" }, a.level === "fylkeskommune" ? "Tjenesten ytes av fylkeskommunen. Kostnad per tjenesteområde er bare regnet for kommunene, så det er ingen tall her." : "Prosjektet har ingen tall for dette tjenesteområdet."));
}
// What a section does for a service area (issue #225): the roles the draft service types give it, and whether the age group is set against it.
// The same words on the lab, the list of areas and the area's own page, from the one list the API gives (`sections`).
const areaRoles = s => [...s.roles.map(r => ROLE[r] || r), ...(s.area_link ? ["aldersgruppen er satt mot den"] : [])].join(", ");
const areaSectionName = s => docName(s.document_title, s.document_short_title) + " " + sectionName(s.section_number);
const areaSection = s => el("li", {}, link("section/" + enc(s.section_id), areaSectionName(s)), notReviewed(),
  el("div", { class: "soft" }, areaRoles(s) + "." + (s.outside_service_types ? " Prosjektets merknad: " + s.outside_service_types : "")));
const serviceLink = l => el("li", {}, link("section/" + enc(l.section_id), docName(l.document_title, l.document_short_title) + " " + sectionName(l.section_number)), notReviewed(),
  el("div", { class: "soft" }, "Aldersgruppe " + groupWords(l.group_id) + " (" + (BASIS[l.basis] || l.basis) + ")." + (l.age_rule_ref ? " Alderen står i " + l.age_rule_ref + "." : "") + (l.evidence ? " Prosjektets begrunnelse: " + l.evidence : "")
    + (l.no_cost_line_reason ? " Ingen kostnadslinje er regnet mot denne gruppen: " + l.no_cost_line_reason : "")));
async function serviceAreasView() {
  const movedOn = pageWatch();
  const body = await api("/service-areas");
  if (movedOn()) return;
  visit("Brukere og kostnad");
  show(trailBar(), el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast"), typesByAi(body.data.flatMap(a => a.service_types || []), "Hva paragrafene handler om, er skrevet")),
    el("p", { class: "overline" }, "Brukere og kostnad"), el("h1", { class: "small" }, "Tjenesteområder, brukerne og hva kommunene bruker"),
    el("p", { class: "lead" }, number(body.data.length) + " tjenesteområder er koblet til en paragraf prosjektet mener setter opp tjenesten. Koblingene er prosjektets egne og er ikke validert. Tallene er kommunenes regnskap og brukertall fra SSB, og gjelder hele tjenesteområdet, ikke paragrafen."),
    caveats(body),
    body.data.map(a => el("section", { class: "group" }, el("h2", { class: "small" }, a.label), serviceAreaBlock(a),
      el("p", { class: "soft" }, "Koblet fra: ", a.sections.flatMap((s, i) => [i ? "; " : "", link("section/" + enc(s.section_id), areaSectionName(s)), " (" + areaRoles(s) + ")"])))));
  foot(body);
}
// What the service is, in the project's own draft words: the service types that belong to the area, with who receives each.
function serviceDescription(a) {
  const types = a.service_types || [];
  if (!types.length) return null;
  return el("section", { class: "group" }, el("h2", { class: "small" }, "Hva tjenesten er"),
    el("p", { class: "soft" }, "Beskrivelsen er skrevet av KI (" + aiWrote(types) + ") ut fra loven. Den er et utkast og er ikke validert av noen som kjenner fagfeltet."),
    el("ul", { class: "list" }, types.map(t => el("li", {}, link("service-type/" + enc(t.id), t.label), notReviewed(),
      el("div", { class: "soft" }, (t.recipients ? "Mottakere: " + t.recipients + ". " : "") + "Ytes av " + (LEVEL[t.level] || t.level) + ". Lest ut av " + number(t.legal_bases) + (t.legal_bases === 1 ? " paragraf." : " paragrafer."))))));
}
// The parts of a kommune's line of cost, as SSB gives them. Nothing is worked out here but what is left over of the gross figure.
function costElements(l) {
  const rows = [["Kommunens egen produksjon", l.own_production], ["Kjøp av tjenester fra andre", l.purchased_production], ["Overføringer", l.transfers],
    ...(l.not_in_the_split ? [["Ikke fordelt på delene over", l.not_in_the_split]] : [])].filter(r => r[1] !== null && r[1] !== undefined);
  if (!rows.length && l.user_fees === null) return null;
  const share = v => l.gross ? " (" + number(Math.round(v / l.gross * 1000) / 10) + " %)" : "";
  return el("div", { class: "figures-wrap" }, el("table", { class: "figures" },
    el("caption", { class: "soft", style: "text-align:left; padding-bottom:4px" }, "Kostnadselementer, regnskap " + l.year + " (SSB KOSTRA)"),
    el("tbody", {},
      el("tr", {}, el("th", { scope: "row" }, "Brutto driftsutgifter"), el("td", {}, el("strong", {}, kroner(l.gross)))),
      rows.map(r => el("tr", {}, el("th", { scope: "row", style: "font-weight:400; padding-left:20px" }, r[0]), el("td", {}, kroner(r[1]) + share(r[1])))),
      l.user_fees === null || l.user_fees === undefined ? null : el("tr", {}, el("th", { scope: "row" }, "Brukerbetaling (inntekt)"), el("td", {}, kroner(l.user_fees))),
      l.operating_income === null || l.operating_income === undefined ? null : el("tr", {}, el("th", { scope: "row" }, "Driftsinntekter i alt"), el("td", {}, kroner(l.operating_income))),
      el("tr", {}, el("th", { scope: "row" }, "Netto driftsutgifter (SSBs tall)"), el("td", {}, el("strong", {}, kroner(l.net)))))));
}
// What stands over the list of kommuner on a service area's page. A part that is not there is left out: handed to the
// browser's own append, a null is written as the word "null".
function kommuneListHead(id, a, chosen, count) {
  return [el("h2", { class: "small" }, "Kommune for kommune"),
    a.cost_lines.length > 1 ? el("p", {}, "Linje: ", a.cost_lines.flatMap((l, i) => [i ? " · " : "", l.id === chosen.id ? el("strong", {}, l.label) : link("service-area/" + enc(id) + "/" + enc(l.id), l.label)])) : null,
    el("p", { class: "soft" }, chosen.label + ", regnskap " + chosen.year + ". " + number(count) + " kommuner. Velg en kommune for å se SSBs framskriving av aldersgruppen og kostnaden regnet framover."),
    chosen.group_id && planningGroup(a.links, chosen.group_id) ? planningNote(chosen.group_id) : null].filter(part => part);
}
async function serviceAreaView(id, line) {
  const movedOn = pageWatch();
  const body = await api("/service-areas/" + enc(id));
  if (movedOn()) return;
  const a = body.data;
  visit(short(a.label, 30));
  const table = el("div", {});
  let kommuner = null;
  if (a.cost_lines.length) {
    const chosen = a.cost_lines.find(l => l.id === line) || a.cost_lines[0];
    const rows = [];
    for (let after = null, first = true; first || after; first = false) {
      const part = await api("/service-areas/" + enc(id) + "/kommuner", { line: chosen.id, limit: 200, after });
      kommuner = kommuner || part; rows.push(...part.data); after = part.page.next_after;
    }
    const kr = (head, field) => ({ head, number: true, value: r => r[field], cell: r => r[field] === null || r[field] === undefined ? "–" : number(r[field]) + " kr" });
    const some = field => rows.some(r => r[field] !== null && r[field] !== undefined);
    const list = dataTable(chosen.label + ", regnskap " + chosen.year + ". Velg en overskrift for å sortere.", [
      { head: "Kommune", value: r => r.region_name, cell: r => link("service-area-kommune/" + enc(id) + "/" + enc(r.region_code), r.region_name) },
      { head: "Netto", number: true, value: r => r.net, cell: r => kroner(r.net) },
      { head: "Andel av netto driftsutgifter", number: true, value: r => r.net_share_of_kommune_net_pct, cell: r => r.net_share_of_kommune_net_pct === null ? "–" : number(r.net_share_of_kommune_net_pct) + " %" },
      ...(chosen.users_label ? [{ head: "Brukere", number: true, value: r => r.users }, kr("Netto per bruker", "net_kroner_per_user")] : []),
      ...(some("residents") ? [{ head: "Innbyggere i aldersgruppen", number: true, value: r => r.residents }, kr("Netto per innbygger i gruppen", "net_kroner_per_resident")] : []),
    ], rows, { id: "kommune", label: "Finn en kommune", hint: "Skriv navnet", sort: 0, empty: "Ingen kommune med tall passer." });
    table.append(...kommuneListHead(id, a, chosen, rows.length), list);
    table.append(el("p", { class: "soft" }, "Rekkefølgen er din egen; tabellen vurderer ingenting. En strek betyr at SSB ikke oppgir tallet for kommunen. Det er ikke det samme som null."),
      ssbTables("12367", ...(rows.some(r => r.residents) ? ["07459"] : []), ...(chosen.users_label && chosen.users_table ? [chosen.users_table.replace(/^ssb:table:/, "")] : [])));
  }
  if (movedOn()) return;
  show(trailBar(), el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast"), notReviewed(), el("span", { class: "tag" }, "ytes av " + (LEVEL[a.level] || a.level))),
    el("p", { class: "overline" }, "Brukere og kostnad"), el("h1", { class: "small" }, a.label),
    el("p", {}, link("service-areas", "Alle tjenesteområdene")),
    serviceDescription(a),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Paragrafene prosjektet har koblet tjenesteområdet til"),
      el("p", { class: "soft" }, "Koblingene er skrevet av prosjektet og er ikke validert av noen som kjenner fagfeltet. Her står paragrafene tjenestene i området er lest ut av, hver med sin rolle, og paragrafen aldersgruppen er satt mot. Et tjenesteområde hviler på flere bestemmelser enn disse."),
      el("ul", { class: "list" }, a.sections.map(areaSection)),
      el("h3", { class: "small" }, "Aldersgruppen"), el("ul", { class: "list" }, a.links.map(serviceLink))),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Brukere og kostnad for hele tjenesteområdet"),
      el("p", { class: "soft" }, "Tallene gjelder tjenesteområdet, ikke paragrafen. Summen er over kommunene som har tall, og kan være lavere enn SSBs tall for landet. Regnskap og brukertall er for regnskapsåret; innbyggertallet er fra året etter, og årstallet står ved hvert tall."),
      serviceAreaBlock({ ...a, label: "Samlet" }).lastChild),
    caveats(body), table);
  foot(body, kommuner);
}
// ---- one kommune: SSB's projection of the age group, and the cost carried forward at the same amount per resident ----
const SVG = "http://www.w3.org/2000/svg";
function svg(tag, attrs, ...children) {
  const node = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs || {})) node.setAttribute(k, v);
  for (const c of children.flat(Infinity)) if (c !== null && c !== undefined) node.append(c);
  return node;
}
const signed = (n, words) => (n > 0 ? "+" : n < 0 ? "−" : "") + words(Math.abs(n));
const percent = (now, then) => now ? signed(Math.round((then - now) / now * 1000) / 10, x => x.toLocaleString("nb-NO") + " %") : "";
// One line with a band: `points` are {year, main, low, high}; the first is today and has main alone. The scale starts at zero.
const CHART_LINE = "SSBs hovedalternativ, med lav–høy nasjonal vekst i parentes.";
function forecastChart(title, points, words, describe) {
  const W = 340, H = 190, left = 8, right = 8, top = 26, bottom = 28;
  const years = points.map(p => Number(p.year)), y0 = Math.min(...years), y1 = Math.max(...years);
  const top_value = Math.max(...points.flatMap(p => [p.main, p.low, p.high].filter(v => v !== null && v !== undefined)), 1) * 1.12;
  const x = year => left + (W - left - right) * (y1 === y0 ? 0.5 : (Number(year) - y0) / (y1 - y0));
  const y = value => top + (H - top - bottom) * (1 - value / top_value);
  const path = list => list.map((p, i) => (i ? "L" : "M") + x(p[0]).toFixed(1) + " " + y(p[1]).toFixed(1)).join(" ");
  const upper = points.map(p => [p.year, p.high ?? p.main]), lower = points.map(p => [p.year, p.low ?? p.main]).reverse();
  const last = points.length - 1;
  return el("figure", { class: "chart", "data-note": title + ". " + points.map(p => p.year + ": " + words(p.main) + (p.low !== undefined && p.low !== null && p.low !== p.high ? " (" + words(p.low) + "–" + words(p.high) + ")" : "")).join(" · ") + ". " + CHART_LINE }, el("figcaption", {}, title),
    svg("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": describe },
      svg("line", { class: "grid", x1: left, x2: W - right, y1: y(0), y2: y(0) }),
      svg("path", { class: "band", d: path(upper) + " " + path(lower).replace("M", "L") + " Z" }),
      svg("path", { class: "main", d: path(points.map(p => [p.year, p.main])) }),
      points.map((p, i) => [
        svg("circle", { class: "dot", cx: x(p.year), cy: y(p.main), r: 4.5 }),
        svg("text", { x: x(p.year), y: H - 8, "text-anchor": i === 0 ? "start" : i === last ? "end" : "middle" }, String(p.year)),
        // the first value goes under its point when the line rises from it, so the label does not lie across the line
        i === 0 ? svg("text", { class: "value", x: x(p.year), y: last > 0 && points[1].main > p.main ? y(p.main) + 20 : y(p.main) - 9, "text-anchor": "start" }, words(p.main)) : null,
        i === last && i > 0 ? svg("text", { class: "value", x: x(p.year), y: y(p.high ?? p.main) - 9, "text-anchor": "end" }, words(p.main)) : null,
        svg("circle", { class: "hit", cx: x(p.year), cy: y(p.main), r: 16 },
          svg("title", {}, p.year + ": " + words(p.main) + (p.low !== undefined && p.low !== null ? " (lav " + words(p.low) + ", høy " + words(p.high) + ")" : ""))),
      ])),
    el("p", { class: "soft", style: "margin:6px 0 0" }, "Linjen er SSBs hovedalternativ. Feltet går fra lav til høy nasjonal vekst."));
}
// The line in the short note (issue #463): what was spent, how many it is for, and what it comes to. The people are told
// once for each age group, by the first line that has it.
const YEARS_TOLD = ["2030", "2040", "2050"];
function shortOfLine(l, people, money, told, limit) {
  const spent = l.label + ": netto " + kroner(l.net) + " i " + l.year + (l.net_share_of_kommune_net_pct === null ? "" : ", " + number(l.net_share_of_kommune_net_pct) + " % av kommunens netto driftsutgifter") + ".";
  if (!people) return spent;
  const of = (points, words) => points.filter(p => YEARS_TOLD.includes(String(p.year))).map(p => words(p.main) + (p.low !== p.high ? " (" + words(p.low) + "–" + words(p.high) + ")" : "") + " i " + p.year).join(", ");
  const group = told.has(l.group_id) ? "" : "Innbyggere " + groupWords(l.group_id) + ": " + number(people[0].main) + " i " + people[0].year + ", " + of(people.slice(1), number) + " (SSBs hovedalternativ, lav–høy i parentes)." + (limit ? " " + limit : "") + "\n";
  told.add(l.group_id);
  return group + spent + " Med samme beløp per innbygger [utregning, ikke budsjettprognose]: " + money.slice(1).filter(p => YEARS_TOLD.includes(String(p.year))).map(p => kroner(p.main) + " i " + p.year).join(", ") + ".";
}
function forecastOfLine(l, name, links, told) {
  const by = {};
  for (const f of l.forecast) (by[f.year] = by[f.year] || {})[f.alternative] = f;
  const years = Object.keys(by).filter(y => by[y].MMMM).sort();
  const head = el("h2", { class: "small" }, l.label);
  const today = el("p", {}, "Regnskap " + l.year + ": netto " + kroner(l.net) + (l.net_share_of_kommune_net_pct === null ? "" : ", " + number(l.net_share_of_kommune_net_pct) + " % av kommunens netto driftsutgifter") + ". ",
    l.residents ? number(l.residents) + " innbyggere " + groupWords(l.group_id) + " i " + l.residents_year + ", " + number(l.net_kroner_per_resident) + " kr netto per innbygger i gruppen." : "");
  const note = l.group_id && planningGroup(links, l.group_id) ? planningNote(l.group_id) : null;
  if (!years.length || !l.residents) return el("section", { class: "group", "data-short": shortOfLine(l) }, head, today, note, costElements(l),
    el("p", { class: "soft" }, l.group_id ? "SSB har ingen framskriving som kan brukes for denne linjen i kommunen." : "Prosjektet har ikke satt en aldersgruppe for denne linjen, så den har ingen framskriving her."), l.residents ? ssbTables("12367", "07459") : ssbTables("12367"));
  const pick = (year, field) => ({ year, main: by[year].MMMM[field], low: (by[year].LLML || by[year].MMMM)[field], high: (by[year].HHMH || by[year].MMMM)[field] });
  const people = [{ year: l.residents_year, main: l.residents }, ...years.map(y => pick(y, "residents"))];
  const money = [{ year: l.year, main: l.net }, ...years.map(y => pick(y, "net_at_unchanged_cost_per_resident"))];
  const end = years[years.length - 1], final = by[end].MMMM;
  const direction = final.residents === l.residents ? "like mange som" : final.residents > l.residents ? "flere enn" : "færre enn";
  return el("section", { class: "group", "data-short": shortOfLine(l, people, money, told || new Set(), note ? planningLimit(l.group_id) : "") }, head, today, note, costElements(l), el("h3", { class: "small" }, "Framskriving"),
    el("p", {}, el("strong", {}, "I " + end + " venter SSB " + number(final.residents) + " innbyggere " + groupWords(l.group_id) + " i " + name + " (" + percent(l.residents, final.residents) + ", hovedalternativet), " + direction + " i dag. "),
      "Med samme beløp per innbygger i gruppen som i " + l.year + " blir det " + kroner(final.net_at_unchanged_cost_per_resident) + " i året, " + signed(final.net_change, kroner) + " mot regnskapet."),
    el("div", { class: "charts" },
      forecastChart("Innbyggere " + groupWords(l.group_id), people, number, "Innbyggere " + groupWords(l.group_id) + " i " + name + ": " + people.map(p => p.year + " " + number(p.main)).join(", ")),
      forecastChart("Netto driftsutgifter ved uendret beløp per innbygger", money, kroner, "Netto driftsutgifter i " + name + " ved uendret beløp per innbygger: " + money.map(p => p.year + " " + kroner(p.main)).join(", "))),
    el("p", { class: "soft" }, "De to linjene har samme form: kostnaden er regnet som innbyggertallet ganget med dagens beløp per innbygger, i " + l.year + "-kroner. Det er en utregning, ikke en prognose for budsjettet."),
    // On a phone the table scrolls sideways and holds nothing the keyboard can reach, so the box itself takes focus.
    el("div", { class: "figures-wrap", tabindex: "0", role: "region", "aria-label": "Framskriving år for år" }, el("table", { class: "figures" },
      el("thead", {}, el("tr", {}, ["År", "Innbyggere i gruppen", "Lav–høy", "Netto ved uendret beløp", "Lav–høy", "Endring mot " + l.year].map(h => el("th", { scope: "col" }, h)))),
      el("tbody", {}, el("tr", {}, el("td", {}, "I dag (innbyggere " + l.residents_year + ", regnskap " + l.year + ")"), el("td", {}, number(l.residents)), el("td", {}, ""), el("td", {}, kroner(l.net)), el("td", {}, ""), el("td", {}, "")),
        years.map((yr, i) => el("tr", {}, el("td", {}, yr), el("td", {}, number(people[i + 1].main)), el("td", {}, number(people[i + 1].low) + "–" + number(people[i + 1].high)),
          el("td", {}, kroner(money[i + 1].main)), el("td", {}, kroner(money[i + 1].low) + " – " + kroner(money[i + 1].high)), el("td", {}, signed(by[yr].MMMM.net_change, kroner))))))), ssbTables("12367", "07459", "14746"));
}
async function serviceAreaKommuneView(id, code) {
  const movedOn = pageWatch();
  const [area, body] = await Promise.all([api("/service-areas/" + enc(id)), api("/service-areas/" + enc(id) + "/kommuner/" + enc(code))]);
  if (movedOn()) return;
  const k = body.data, told = new Set();
  visit(short(k.region_name, 24) + " · " + short(area.data.label, 20));
  show(trailBar(), el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast"), el("span", { class: "tag" }, "Utregning, ikke budsjettprognose")),
    el("p", { class: "overline" }, "Brukere og kostnad · kostnadselementer og framskriving"), el("h1", { class: "small" }, k.region_name + ": " + area.data.label),
    el("p", {}, link("service-area/" + enc(id), "Alle kommuner i " + area.data.label)),
    (area.data.laws || []).length ? el("p", {}, link("krav/" + enc(id) + "/plikter/" + enc(code), "Se hva loven ber kommunen om: " + area.data.label), " ", notReviewed()) : null,
    el("p", { class: "lead" }, "Hva tjenesten er, hva kommunen brukte på den og på hva, hvor mange i aldersgruppen SSB venter fram mot 2050, og hva tjenesten ville kostet om kommunen brukte like mye per innbygger i gruppen som i dag."),
    // A reader who weighs a cut must not take the cost for the price of the duty (issue #409): the accounts say what was spent.
    el("p", { class: "cite", id: "ikke-minstenivaa", "data-short-end": "Tallene sier ikke hva loven krever. Framskrivingen er i " + k.lines[0].year + "-kroner og holder priser, lønn og bruk av tjenesten uendret. Et lavere tall er ikke en innsparing noen har funnet." }, el("strong", {}, "Tallene sier ikke hva loven krever. "), "Regnskapet viser hva kommunen brukte, ikke hva som er det laveste nivået loven tillater. Det står ikke i dataene, og det kan ikke leses ut av kostnaden: det må vurderes mot paragrafene tjenesten er lest ut av."),
    k.lines.map(l => forecastOfLine(l, k.region_name, area.data.links, told)), serviceDescription(area.data),
    // How the figures are made stands after them (issue #463): a reader comes for the figures.
    el("p", {}, "Regnskapstallene og kostnadselementene er SSBs, og det er også tallene for folk. Kronene i framskrivingen er prosjektets egen utregning: priser, lønn, hvor mange som bruker tjenesten, og kommunens egne valg er holdt uendret. Et lavere tall der betyr færre innbyggere ganget med samme beløp, ikke en innsparing noen har funnet."), caveats(body));
  foot(body);
}
// ---- the services a section is about, with their forms, users and cost (the owner, 22 Dec 2026) ----
// Why a service stands beside a section. Only the first kind is read from the section; the others follow the chapter or the
// whole document, and the words say so, so that nobody reads the section as naming the service.
const WHOLE = d => d.kind === "law" ? "loven" : "forskriften";
const SERVICE_BECAUSE = {
  section: () => "KI har koblet paragrafen til tjenesten ut fra teksten i den",
  named: () => "KI mener at paragrafen handler om tjenesten, ut fra overskriften",
  chapter: t => "KI mener at kapitlet" + (t.chapter_title ? " «" + t.chapter_title + "»" : "") + " handler om tjenesten",
  document: (t, d) => "KI mener at hele " + WHOLE(d) + " handler om tjenesten",
};
const SERVICES_SHOWN = 5, REGISTERED_SHOWN = 5;
const foldedFrom = (items, shown, words) => items.length <= shown + 1 ? el("ul", { class: "list" }, items)
  : [el("ul", { class: "list" }, items.slice(0, shown)), el("details", { class: "more" }, el("summary", {}, words(items.length - shown)), el("ul", { class: "list" }, items.slice(shown)))];
const registeredItem = r => el("li", {}, outside(r.catalogue_page, r.title), el("span", { class: "soft" }, " " + (r.authority_name || "organet er ikke oppgitt")));
// Each registered service once, also where two of the section's services share it.
const registeredOf = ties => [...new Map(ties.flatMap(t => t.service.registered_services).map(r => [r.id, r])).values()];
function sectionServicesBlock(found, d) {
  const ties = found.data, registered = registeredOf(ties);
  const by = aiWrote(ties.filter(t => t.via !== "section")), direct = aiWrote(ties.filter(t => t.via === "section" && !namedOnly(t.roles)));   // one only Regel-IDE names says so on its own line
  return el("section", { class: "group", id: "liste-tjenestetype", tabindex: "-1", "aria-label": "Tjenester paragrafen gjelder" },
    el("h3", {}, "Tjenester paragrafen kan gjelde (" + number(ties.length) + ") ", notReviewed()),
    el("p", { class: "soft" }, by ? "Koblinger som følger av kapitlet, overskriften eller hele dokumentet, er foreslått av KI (" + by + ") ut fra overskriftene. " : "",
      direct ? "KI har " + (by ? "også " : "") + "koblet tjenester til paragrafen ut fra lovteksten (" + direct + "). " : "", "Ingen som kjenner fagfeltet, har validert dem. ", link("service-types", "Se alle tjenestene")),
    foldedFrom(ties.map(t => el("li", {}, link("service-type/" + enc(t.service_type_id), t.service.label), el("span", { class: "tag", style: "margin-left:8px" }, "ytes av " + (PROVIDER[t.service.level] || t.service.level)),
      t.service.recipients ? el("div", {}, "For: " + t.service.recipients) : null,
      el("div", { class: "soft" }, (namedOnly(t.roles) ? "Regel-IDE oppgir paragrafen som hjemmel for tjenesten" : SERVICE_BECAUSE[t.via](t, d) + (t.roles.length ? ". Paragrafen " + basisRole(t.roles, ofState(t.service)) : "")) + "." + (t.fit_note ? " KI mener den bare dekker en del av tjenesten. " + t.fit_note : "")))), SERVICES_SHOWN, n => "Vis de " + number(n) + " andre tjenestene"),
    registered.length ? el("div", { id: "liste-digitale", tabindex: "-1" }, el("h4", {}, "Digitale tjenester og skjemaer kommuner har registrert (" + number(registered.length) + ")"),
      el("p", { class: "soft" }, "Fra Felles datakatalog. KI (" + readBy(registered) + ") har koblet dem til tjenestene over. Andre kommuner kan tilby det samme uten å ha registrert det. ", notReviewed()),
      foldedFrom(registered.map(registeredItem), REGISTERED_SHOWN, n => "Vis de " + number(n) + " andre")) : null,
    caveats(found));
}
// Spending and users for those services. A function or a line of cost that the section's own service area already shows is left
// out, and `usersAbove` says that the area shows user counts, so that the block below never says there are none.
function sectionFigures(found, areas) {
  const lines = (areas ? areas.data : []).flatMap(a => a.cost_lines), told = new Set(lines.flatMap(l => l.functions)), known = new Set(lines.map(l => l.id));
  const each = rows => [...new Map(rows).values()];
  return { spending: each(found.data.flatMap(t => t.service.spending).filter(f => !told.has(f.code)).map(f => [f.code, f])),
           counts: each(found.data.flatMap(t => t.service.counts || []).map(c => [c.id, c])),
           users: each(found.data.flatMap(t => t.service.users).filter(u => !known.has(u.id)).map(u => [u.id, u])),
           usersAbove: lines.some(l => l.users) };
}
const ACCOUNTS_OF = { kommune: "kommunene", fylkeskommune: "fylkeskommunene" };
const ssbTable = n => el("a", { href: "https://www.ssb.no/statbank/table/" + n, rel: "noopener" }, "SSB tabell " + n);
function sectionCostBlock({ spending, users, counts, usersAbove }) {
  if (!spending.length && !users.length && !counts.length) return null;
  return el("section", { class: "group", id: "liste-kostnad", tabindex: "-1", "aria-label": "Kostnad og brukere, hele landet" },
    el("h3", {}, "Kostnad og brukere, hele landet"),
    el("p", {}, el("strong", {}, "Tallene er ikke for denne paragrafen. "), "De gjelder tjenestene over, eller hele KOSTRA-funksjonen eller tjenesteområdet de hører til."),
    spending.length ? foldedFrom(spending.slice().sort((x, y) => y.net - x.net).map(f => el("li", {}, el("strong", {}, f.label), " ", el("span", { class: "tag" }, "KOSTRA " + f.code),
      el("div", {}, kroner(f.net) + " netto brukte " + ACCOUNTS_OF[f.level] + " i " + f.year + (f.gross === null ? "" : " (brutto " + kroner(f.gross) + ")") + ". ", ssbTable(f.ssb_table)))), SERVICES_SHOWN, n => "Vis de " + number(n) + " andre funksjonene") : null,
    // The figure and its name are SSB's. That it belongs to the service, and the words for who is counted, are a model's draft: the mark stands there.
    counts.length ? [el("p", { class: "soft" }, "Tallene er SSBs. At de hører til tjenestene over, er foreslått av KI (" + aiWrote(counts) + "). ", notReviewed()),
      foldedFrom(counts.map(c => el("li", {}, el("strong", {}, number(c.count)), " " + c.words + " (" + c.year + "). ", ssbTable(c.ssb_table), el("div", { class: "soft" }, "SSB kaller tallet «" + c.contents_label + "»" + (c.part_label ? ", for «" + c.part_label + "»" : "") + "."))), SERVICES_SHOWN, n => "Vis de " + number(n) + " andre tallene")] : null,
    users.length ? el("ul", { class: "list" }, users.map(u => el("li", {}, el("strong", {}, number(u.users) + " brukere"), " (" + u.users_label + ", " + u.users_year + ") i " + number(u.kommuner_with_users) + " kommuner med tall. ",
      u.users_table ? [ssbTable(u.users_table.replace(/^ssb:table:/, "")), ". "] : null, link("service-area/" + enc(u.service_area_id), "Se tjenesteområdet"))))
      : counts.length ? (usersAbove ? el("p", { class: "soft" }, "Flere brukertall står under tjenesteområdet over.") : null) : el("p", { class: "soft" }, usersAbove ? "Brukertallene står under tjenesteområdet over." : "Vi har ikke tall for antall brukere av disse tjenestene ennå."));
}
// ---- Regel-IDE's open service catalogue (issue #209): another's machine proposal, checked by an AI and not by a person ----
function regelideMark(body) {  // who made the text, said next to the text itself (AGENTS.md rule 4)
  const p = (body.provenance || []).find(x => x.input === "regelide") || {};
  const first = Array.isArray(body.data) && body.data[0];
  const home = first && first.uri ? first.uri.replace(/[^/]*$/, "") : null;   // the catalogue's own page: the folder its services are published in
  return el("p", {}, el("span", { class: "tag draft" }, "Forslag fra KI"), notReviewed(), " ",
    el("span", { class: "soft" }, "Maskinelt forslag fra Regel-IDE, kontrollert av en KI og ikke av et menneske" + (p.as_of ? ", datert " + day(p.as_of) : "") +
      ". Katalogen oppgir ikke hvilken modell. Det er ikke et offentlig organs register. " + (p.attribution || ""),
      home ? [" · ", outside(home, "Katalogens egen side")] : null));
}
function regelideItem(t, section) {  // one service; on a section's page the other sections it names are left out
  return el("li", {}, el("strong", {}, t.title), " ", el("span", { class: "tag draft" }, "Forslag fra KI"),
    t.authorities.length ? el("div", { class: "soft" }, "Gis av: " + t.authorities.map(a => a.name).join(", ")) : null,
    t.description ? el("div", { class: "soft" }, t.description) : null,
    section ? null : el("ul", { class: "list" }, t.legal_basis.map(b => el("li", {},
      b.in_build ? link("section/" + enc(b.section_id), docName(b.document_title, b.document_short_title) + " " + sectionName(b.section_number)) : (b.ref || b.eli),
      b.in_build ? null : el("div", { class: "soft" }, "Adressen peker ikke på nøyaktig én paragraf i dataene. Det betyr ikke at paragrafen er opphevet.")))));
}
async function regelideView() {
  const movedOn = pageWatch();
  const body = await api("/regelide-services");
  if (movedOn()) return;
  visit("Regel-IDEs tjenestekatalog");
  show(trailBar(), regelideMark(body),
    el("p", { class: "overline" }, "Tjenester og lovhjemler"), el("h1", { class: "small" }, "Tjenester for familier med alvorlig sykt barn, fra Regel-IDE"),
    el("p", { class: "lead" }, number(body.data.length) + " tjenester fra Regel-IDEs åpne tjenestekatalog, hver med paragrafene katalogen oppgir som hjemmel. Katalogen er Regel-IDEs, ikke dette prosjektets og ikke en offentlig myndighets."),
    el("p", {}, link("service-types", "Se også prosjektets eget utkast: tjenester kommunene yter, med lovhjemler")),
    caveats(body),
    el("ul", { class: "list" }, body.data.map(t => regelideItem(t))));
  foot(body);
}
