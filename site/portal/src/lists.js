// ---- reporting forms (Brønnøysund's Oppgaveregisteret) ---------------------------------------------------------
// A build may be without forms; then these give nothing and the views leave the forms out.
const formsOn = path => all(path).catch(notThere);
const formNode = l => ({ label: l.form_number || short(l.form_title, 22), sub: short(l.form_title, 28), hash: "form/" + enc(l.form_id), link: l });
const formsWords = links => { const forms = new Set(links.map(l => l.form_id)), bodies = new Set(links.map(l => l.owner_name));
  return number(forms.size) + (forms.size === 1 ? " skjema fra " : " skjemaer fra ") + number(bodies.size) + (bodies.size === 1 ? " etat" : " etater"); };
// Hours and minutes as a person says them. Under one hour is said so, never rounded to 0.
const hoursWords = h => h === null || h === undefined ? "ikke oppgitt" : h > 0 && h < 1 ? "under 1 time" : largeNumber(h) + (Math.round(h) === 1 ? " time" : " timer");
// A large sum of estimates is said in millions with one decimal; the digits after that would claim more than the estimates hold.
const largeNumber = n => n >= 1e6 ? (Math.round(n / 1e5) / 10).toLocaleString("nb-NO") + " mill." : number(Math.round(n));
const minutesWords = m => { const h = Math.floor(m / 60), rest = m % 60; return [h ? number(h) + (h === 1 ? " time" : " timer") : "", rest || !h ? number(rest) + " min" : ""].filter(Boolean).join(" "); };
const figureTile = (label, figure, sub) => el("li", { class: "stat" }, el("div", { class: "label" }, label), el("div", { class: "figure" }, figure), sub ? el("div", { class: "sub" }, sub) : null);
const hoursAreEstimates = () => el("p", { class: "soft" }, "Timene er regnet ut: minutter per innsending ganget med innsendinger per år. Begge tallene er etatens egne anslag i registeret, ikke målinger.");
function formsList(id, heading, links, body) {
  const byForm = new Map();
  for (const l of links) if (!byForm.has(l.form_id)) byForm.set(l.form_id, l);
  // The hours of all the forms here. The API gives the sum when the list is one of several pages; else it is made from the rows, each form once.
  const known = [...byForm.values()].map(l => l.hours_per_year).filter(h => h !== null && h !== undefined), page = (body && body.page) || {};
  const total = page.hours_per_year !== undefined ? page.hours_per_year : page.next_after || !known.length ? null : known.reduce((a, b) => a + b, 0);
  return el("section", { class: "group", id, tabindex: "-1", "aria-label": heading },
    el("h3", {}, heading + " (" + number(byForm.size) + ") "),
    el("p", { class: "soft" }, "Rapporteringsskjemaer i Oppgaveregisteret hos Brønnøysundregistrene som selv oppgir dette som lovhjemmel. Skjemaer og tjenester for innbyggere, og kommunenes, er ikke med."),
    total === null ? null : el("p", {}, "Til sammen tar skjemaene næringslivet omtrent ", el("strong", {}, hoursWords(total)), " i året etter etatenes egne anslag."),
    el("ul", { class: "list" }, [...byForm.values()].map(l => el("li", {}, l.form_number ? el("span", { class: "tag" }, l.form_number) : null, link("form/" + enc(l.form_id), l.form_title),
      el("div", { class: "soft" }, l.owner_name || "", l.units_stated ? " · gjelder " + number(l.units_stated) + " enheter ifølge registeret" : "", l.hours_per_year === null || l.hours_per_year === undefined ? "" : " · " + hoursWords(l.hours_per_year) + " i året", l.reference_as_written ? " · oppgir: " + l.reference_as_written : "")))), body ? caveats(body) : null);
}
// The act a form's stated basis leads to, as it is cited. `sure` is false where the register's link has a date and no number: several acts may
// have that date, so nobody can say from the link whether the act is in the data.
function statedAct(l) {
  if (!l.to_document_id) return { words: "", sure: false };
  const words = actWords(l.to_document_id.replace(/^law:/, "lov/").replace(":", "/")), sure = / nr\. /.test(words);
  return { words: sure ? words : words + " uten nummer", sure };
}
// What an act says in its own words of a stated basis it repeals (issue #1014), as one sentence with the address of the words. Null where the
// build has no such sentence: then nothing is said of a repeal. The day is the act's own, and is told only when the build knows it.
// Some titles in Norsk Lovtidend end with a full stop, which is left out in the sentence; that of an abbreviation ("mv.") stays.
function repealSaid(l) {
  const r = l.repeal;
  if (!r) return null;
  const law = r.act_id.startsWith("law:"), href = r.act_id.replace(/^law:/, "lov/").replace(":", "/"), name = docName(r.act_title, r.act_short_title).replace(/(\p{L}{5})\.$/u, "$1"), act = name + " (" + actWords(href) + ")";
  const place = r.section_id ? sectionHead(r.section_number) + " i " + act : act + " i Norsk Lovtidend", on = r.act_in_force_on;
  return { law, day: r.section_id ? null : "Slik det sto i Norsk Lovtidend. " + (law ? "Loven" : "Forskriften") + " er fra " + day(href.split("/")[1].slice(0, 10)), text: place + " sier: «" + r.words + "»" + (/[.!?]$/.test(r.words) ? " " : ". ") + (on ? (law ? "Loven " : "Forskriften ") + (notBegun(on) ? "trer" : "trådte") + " i kraft " + day(on) + "." : "Vi vet ikke når opphevingen gjelder fra."),
    title: r.section_id ? name + " " + sectionHead(r.section_number) : name + ", Norsk Lovtidend", url: (r.section_id ? r.lovdata_url : announcedAt(href)) || "https://lovdata.no/" + href };
}
// Why a stated basis is not in the data (issue #1273): the first cause the sources show, from a fixed list. The tag is short; the sentence
// says what the sources show and no more. Nothing is guessed, and no cause says that the document is repealed.
const CAUSE_TAGS = { no_rule_named: "ingen lov oppgitt", citation_not_read: "henvisningen kunne ikke leses", code_without_number: "koden mangler nummer",
  code_says_law_and_a_regulation_has_this_number: "koden sier lov, nummeret er en forskrifts", an_act_says_it_repeals_it: "en annen regel sier at den oppheves",
  amending_act: "endringslov", local_regulation: "lokal forskrift", announced_not_in_the_packs: "ikke blant gjeldende regler", unknown: "vi vet ikke hvorfor" };
const causeWords = c => ({
  no_rule_named: "Registeret oppgir verken kode eller adresse for loven eller forskriften.",
  citation_not_read: "Registeret skriver en kode eller adresse som vi ikke klarer å lese som en lov eller forskrift hos Lovdata.",
  code_without_number: "Koden har en dato, men ikke nummer. Flere lover eller forskrifter kan ha samme dato, så vi vet ikke hvilken registeret mener.",
  code_says_law_and_a_regulation_has_this_number: "Koden sier lov, men ingen gjeldende lov har dette nummeret. En sentral forskrift har det" + (c.act_title ? ": «" + c.act_title + "»" : "") + ". Vi vet ikke hvilken av dem registeret mener.",
  an_act_says_it_repeals_it: "En annen lov eller forskrift sier med egne ord at den opphever dokumentet. Et program fant setningen.",
  amending_act: "Koden viser til en endringslov" + (c.act_title ? ", «" + c.act_title.replace(/\.$/, "") + "»" : "") + ". En endringslov endrer andre lover og står ikke selv blant gjeldende lover" + (c.changes && c.changes.length ? ". Ifølge Norsk Lovtidend endrer den " + c.changes.map(a => actWords(a.replace(/^law:/, "lov/"))).join(", ") : "") + ". Vi vet ikke hvilken lov registeret mener.",
  local_regulation: "Forskriften er kunngjort i Norsk Lovtidend avd. II, der lokale forskrifter står. Den er ikke blant de sentrale forskriftene vi har teksten til.",
  announced_not_in_the_packs: "Den er kunngjort i Norsk Lovtidend, men er ikke blant gjeldende lover og sentrale forskrifter. Kildene sier ikke hvorfor.",
  unknown: "Dokumentet står ikke i noen av kildene vi leser. Norsk Lovtidend er lest fra 2001. Det betyr ikke at det er opphevet.",
})[c.cause] || "";
function basisItem(l) {
  const target = l.to_id
    ? link(l.to_kind === "section" ? "section/" + enc(l.to_id) : "document/" + enc(l.to_id), (l.to_kind === "section" && l.section_number ? sectionHead(l.section_number) + " " : "") + docName(l.to_document_title, l.to_document_short_title))
    : el("span", {}, l.title_as_written || l.to_document_id || "ukjent");
  const status = l.target_status === "current" ? null : l.not_found ? el("span", { class: "tag warn" }, CAUSE_TAGS[l.not_found.cause] || "ikke i dataene våre")
    : l.target_status === "not_in_current_pack" && !statedAct(l).sure ? el("span", { class: "tag warn" }, "lenken mangler nummer") : l.target_status === "not_in_current_pack" ? el("span", { class: "tag warn" }, "ikke i dataene våre") : el("span", { class: "tag warn" }, "hjemmelen kunne ikke leses");
  return el("li", {}, status, target, l.to_id && l.to_kind !== "section" && l.section_number ? el("span", { class: "soft" }, " (oppgir § " + l.section_number + ", som ikke er plassert på en paragraf)") : null,
    el("div", { class: "soft" }, "Registeret skriver: ", [l.title_as_written, l.reference_as_written, l.to_id ? null : l.date_code_as_written].filter(Boolean).join(", ") || "ingenting", l.may_be_a_span ? " · kan være et spenn av paragrafer, som ikke er regnet ut" : "",
      l.title_names_another_document ? " · tittelen registeret skriver, har ingen ord felles med tittelen på dokumentet koden peker på" : "",
      !l.to_id && l.target_url ? [" · ", outside(l.target_url, "åpne adressen hos Lovdata")] : null), l.not_found ? el("div", {}, "Hvorfor vi ikke fant den: " + causeWords(l.not_found)) : null, repealItem(l));
}
function repealItem(l) {
  const said = repealSaid(l);
  return said ? el("div", {}, "Funnet av et program ", notReviewed(), ": " + said.text + " ", l.repeal.section_id ? [link("section/" + enc(l.repeal.section_id), "Les paragrafen"), " · "] : null, outside(said.url, "Les hos Lovdata")) : null;
}
// The form's own page in the register comes first: it is there for every form. The address at the body is the register's own; where the
// last check gave no page we could be sure of, the register's name for the form stands under it, so that a reader can search (issue #424).
const IN_FORMS = { page: "Skjemaet i Oppgaveregisteret", site: "Skjemaets side hos etaten", it: "skjemaet", body: "etaten" };
const IN_KOR = { page: "Plikten i Kommunalt rapporteringsregister", site: "Pliktens side hos organet", it: "plikten", body: "organet" };
// Some bodies give only the address of their whole site. That is not a page on the form (issue #1030).
const siteOnly = address => /^(https?:\/\/)?[^\/?#]+\/*$/i.test(address);
function formPage(f, words = IN_FORMS) {
  return [el("p", {}, f.register_page ? outside(f.register_page, words.page) : null, f.register_page && f.web_address ? " · " : null,
      f.web_address ? outside(f.web_address, siteOnly(f.web_address) ? "Nettstedet til " + words.body : words.site) : null),
    f.web_address && linkNote(f.web_address) ? el("p", {}, "Registeret kaller " + words.it + " «" + f.title + "»" + (f.number ? ", nummer " + f.number : "") + ". Søk etter navnet eller nummeret hos " + (f.owner_name || words.body) + ".") : null];
}
const dayMonth = d => { const [m, n] = d.split("-").map(Number); return n + ". " + ["januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember"][m - 1]; };
const timesWords = t => t === 1 ? "én gang i året" : t > 1 ? number(t) + " ganger i året" : "omtrent hvert " + number(Math.round(1 / t)) + ". år";
const asWritten = text => el("span", { class: "aswritten" }, text);   // the register's own free text, with its lines
// One way the form is used: how often, by when, what sets it off, and what it is for.
function occasionItem(o) {
  const facts = [o.times_per_year ? timesWords(o.times_per_year) : "", o.deadlines.length ? "frist " + o.deadlines.map(dayMonth).join(", ") : "", o.application || "", o.event && !o.event.startsWith("(") ? o.event : ""].filter(Boolean);
  return el("li", {}, el("strong", {}, o.kind || "Bruk"), facts.length ? ": " + facts.join(" · ") : "",
    o.gives ? el("div", {}, "Gir: ", asWritten(o.gives)) : null, o.leads_to ? el("div", {}, "Fører til: ", asWritten(o.leads_to)) : null, o.note ? el("div", { class: "soft" }, asWritten(o.note)) : null);
}
// What the register holds of the form itself, lifted out: only the lines that have something to say.
function formFacts(f) {
  const line = (name, ...what) => [el("dt", {}, name), el("dd", {}, ...what)], words = (list, text) => list.length || text ? [list.join(", "), list.length && text ? el("br") : null, text ? asWritten(text) : null] : null;
  // "Andre opplysninger" and "Annet krav til vedlegg" only say that the free text has the answer: they are left out when it stands there.
  const asks = f.asks_for.filter(a => !(f.asks_for_as_written && a === "Andre opplysninger")), attached = f.attachments.filter(a => !(f.attachments_as_written && a === "Annet krav til vedlegg"));
  const who = [f.organisation_forms.join(", "), f.only_with_employees ? "bare de som har ansatte" : ""].filter(Boolean).join(" · ");
  return el("dl", { class: "facts" },
    words(asks, f.asks_for_as_written) ? line("Spør om", ...words(asks, f.asks_for_as_written)) : null,
    words(attached, f.attachments_as_written) ? line("Krever vedlagt", ...words(attached, f.attachments_as_written)) : null,
    f.occasions.length ? line("Når det sendes inn", el("ul", { class: "plain" }, f.occasions.map(occasionItem))) : null,
    f.asks_for.length ? line("Henter fra andre registre", f.reuses.length ? f.reuses.join(", ") : "Registeret oppgir ingen") : null,
    f.industries.length ? line("Næringer", f.industries.length > 6 ? el("details", {}, el("summary", {}, number(f.industries.length) + " næringer"), el("ul", { class: "plain" }, f.industries.map(i => el("li", {}, i.code + " " + (i.title || ""))))) : f.industries.map(i => i.title || i.code).join(", ")) : null,
    who || f.audience_note ? line("Gjelder for", who, who && f.audience_note ? el("br") : null, f.audience_note ? asWritten(f.audience_note) : null) : null,
    f.purposes.length ? line("Formål etter registerets inndeling", f.purposes.join(", ")) : null,
    f.medium ? line("Sendes inn", f.medium, f.minutes_electronic && f.minutes_paper && f.paper_share_pct !== null ? " · " + number(f.paper_share_pct) + " % på papir" : "") : null,
    f.languages.length ? line("Språk", f.languages.join(", ")) : null, f.eea ? line("EØS", f.eea) : null,
    f.approved_on ? line("Sist godkjent i registeret", day(f.approved_on)) : null);
}
function formFigures(f) {
  if (f.hours_per_year === null || f.hours_per_year === undefined) return null;
  const both = f.minutes_electronic && f.minutes_paper, each = minutesWords(f.minutes_electronic || f.minutes_paper);
  return [el("ul", { class: "stats", "aria-label": "Tidsbruk for skjemaet" },
    figureTile("Tid i året", hoursWords(f.hours_per_year), "lest som tall for hele landet, regnet ut"), figureTile("Innsendinger i året", number(f.submissions_per_year), "etatens anslag"), figureTile("Tid per innsending", each, (both ? "elektronisk, " + minutesWords(f.minutes_paper) + " på papir · " : f.minutes_electronic ? "" : "på papir · ") + "etatens anslag")), hoursAreEstimates()];
}
async function formView(id) {
  const movedOn = pageWatch();
  const body = await api("/forms/" + enc(id));
  if (movedOn()) return;
  const f = body.data, inside = f.legal_basis.filter(l => l.to_id), outside = f.legal_basis.filter(l => !l.to_id && statedAct(l).sure), unsure = f.legal_basis.length - inside.length - outside.length, untold = outside.filter(l => !l.repeal).length;
  visit(short(f.number || f.title, 26));
  const picture = focusGraph({ label: f.number || f.title, sub: "Skjema" }, [
    { key: "skjemahjemmel", nodes: inside.map(l => ({ label: l.to_kind === "section" ? sectionHead(l.section_number) : docName(l.to_document_title, l.to_document_short_title),
      sub: l.to_kind === "section" ? docName(l.to_document_title, l.to_document_short_title) : (KIND[l.to_kind] || ""), hash: l.to_kind === "section" ? "section/" + enc(l.to_id) : "document/" + enc(l.to_id) })), max: 8 }]);
  const small = await smallFormOf(f);
  if (movedOn()) return;
  show(trailBar(), el("div", { class: "formtop" }, el("div", {}, el("p", {}, el("span", { class: "tag strong" }, "Skjema"), f.number ? el("span", { class: "tag" }, f.number) : null),
    el("h1", { class: "small" }, f.title),
    el("p", { class: "soft" }, f.owner_name || "", f.units_stated ? " · gjelder " + number(f.units_stated) + " enheter ifølge registeret" : ""),
    f.purpose ? el("p", {}, f.purpose) : null,
    formPage(f), el("p", {}, link("arbeidsbenk/skjema/" + enc(f.id), "Lag en melding om hjemmelen"))), small), formFigures(f),
    el("h2", { class: "small" }, "Hva skjemaet krever"), formFacts(f),
    inside.length ? [el("p", { class: "overline" }, "Utforsker"), el("h2", { class: "small" }, "Skjemaet og lovhjemlene det oppgir"), picture] : null,
    el("h3", { id: "liste-skjemahjemmel", tabindex: "-1" }, "Lovhjemler skjemaet oppgir (" + number(f.legal_bases) + ")"),
    el("ul", { class: "list" }, f.legal_basis.map(basisItem)),
    outside.length ? el("p", { class: "soft" }, number(outside.length) + " av hjemlene er ikke i dataene våre. " + (untold === outside.length ? "Det betyr ikke at loven eller forskriften er opphevet." : untold ? "For " + number(untold) + " av dem fant vi ingen lov eller forskrift som opphever hjemmelen. Det betyr ikke at den er opphevet." : "")) : null,
    unsure ? el("p", { class: "soft" }, "Vi vet ikke om " + number(unsure) + " av hjemlene er i dataene. Lenken i registeret mangler nummer eller kunne ikke leses.") : null,
    caveats(body));
  foot(body);
}
// Every row of a paged answer, however many pages: the table sorts and narrows over all of them.
async function everyRow(path, params) {
  const first = await api(path, { ...params, limit: 200 });
  for (let next = first.page && first.page.next_after; next; ) { const more = await api(path, { ...params, limit: 200, after: next }); first.data.push(...more.data); next = more.page && more.page.next_after; }
  return first;
}
// A form somebody should look at: a stated basis was not found, could not be looked up, or has a name and a code that lead to two acts. The page of the role and the workbench count by it.
const toLookAt = r => !!(r.missing || r.unsure || r.clash);
// What a form states as legal basis, by name as the register writes it: the names found in the data, and those not found.
// `unsure` is those nobody can look up: the link has no number, or could not be read against a document at all. Nothing is called repealed.
function formRows(forms, links) {
  const stated = new Map();
  for (const l of links) {
    const row = stated.get(l.form_id) || stated.set(l.form_id, { found: new Set(), missing: new Set(), unsure: new Set(), clash: new Set(), documents: new Set() }).get(l.form_id);
    // One not in the data stands with the act the register leads to: an act of today may have the same name.
    const name = l.title_as_written || l.reference_as_written, act = statedAct(l);
    if (name) (l.in_build ? row.found : act.sure ? row.missing : row.unsure).add(name + (l.in_build ? "" : act.words ? ", " + act.words : " (vi klarte ikke å lese henvisningen)")
      + (!l.in_build && l.not_found && act.sure ? " (" + CAUSE_TAGS[l.not_found.cause] + ")" : ""));
    // The title and the code name two acts (issue #1013): told as that, and the data does not say which is wrong.
    if (l.title_names_another_document && l.title_as_written && l.to_id) row.clash.add("Registeret skriver «" + l.title_as_written + "», men koden viser til " + docName(l.to_document_title, l.to_document_short_title));
    if (l.to_document_id) row.documents.add(l.to_document_id);
  }
  return forms.map(f => { const s = stated.get(f.id) || { found: new Set(), missing: new Set(), unsure: new Set(), clash: new Set(), documents: new Set() };
    return { ...f, found: [...s.found].sort().join("; "), missing: [...s.missing].sort().join("; "), unsure: [...s.unsure].sort().join("; "), clash: [...s.clash].sort().join("; "), documents: s.documents }; });
}
// What the forms take and ask for, counted over the rows on the page: by body, and by the register's kinds of information.
function formsAnalysis(rows) {
  const counted = rows.filter(r => r.hours_per_year !== null && r.hours_per_year !== undefined);
  if (!counted.length) return null;
  const hours = list => list.reduce((sum, r) => sum + (r.hours_per_year || 0), 0), total = hours(rows);
  const group = keys => { const by = new Map(); for (const r of rows) for (const k of keys(r)) by.set(k, [...(by.get(k) || []), r]);
    return [...by].map(([name, list]) => ({ name, forms: list.length, bodies: new Set(list.map(r => r.owner_name)).size, hours: hours(list) })); };
  // The tables open by name. How much a body asks for is an estimate, so the page ranks nobody; a reader may sort on any column.
  const table = (id, caption, label, head, list, last) => dataTable(caption + " Velg en overskrift for å sortere.", [{ head, value: r => r.name },
    { head: "Timer i året", number: true, value: r => Math.round(r.hours) }, { head: "Skjemaer", number: true, value: r => r.forms }, last], list, { id, label, sort: 0 });
  const percent = h => !total ? "–" : h && h / total < 0.0005 ? "under 0,1" : number(Math.round(1000 * h / total) / 10);
  const bodies = group(r => [r.owner_name || "ukjent"]), kinds = group(r => r.asks_for), reusing = rows.filter(r => r.reuses.length);
  return el("section", { class: "group", id: "skjema-analyse", "aria-label": "Tidsbruk og innhold i skjemaene" }, el("h2", { class: "small" }, "Hva skjemaene krever av næringslivet"),
    el("ul", { class: "stats", "aria-label": "Tall for skjemaene" }, figureTile("Tid i året", hoursWords(total), "alle " + number(rows.length) + " skjemaene, regnet ut"),
      figureTile("Innsendinger i året", largeNumber(rows.reduce((s, r) => s + (r.submissions_per_year || 0), 0)), "etatenes anslag"),
      figureTile("Henter fra andre registre", number(reusing.length) + " av " + number(rows.length), "oppgir minst ett register de henter fra")),
    hoursAreEstimates(),
    table("opplysninger", "Hva skjemaene spør om, etter registerets inndeling.", "Avgrens på opplysning", "Opplysning", kinds, { head: "Etater", number: true, value: r => r.bodies }),
    el("p", { class: "soft" }, "Et skjema som spør om flere slags opplysninger, er talt med alle timene under hver av dem, så de radene kan ikke legges sammen."),
    el("details", {}, el("summary", {}, "Se timene for hver av de " + number(bodies.length) + " etatene"),
      table("etater", "Etatene og tiden skjemaene deres tar.", "Avgrens på etat", "Etat", bodies, { head: "Prosent av timene", number: true, value: r => total ? 100 * r.hours / total : null, cell: r => percent(r.hours) })));
}
// How many stated bases, and on how many forms, are not in the data, by cause (issue #1273). Counts only; nothing is ranked or guessed.
function causeCounts(links, forms) {
  const missing = links.filter(l => l.not_found);
  if (!missing.length) return null;
  const order = Object.keys(CAUSE_TAGS), by = new Map(order.map(c => [c, { links: 0, forms: new Set() }]));
  for (const l of missing) { const c = by.get(l.not_found.cause); if (c) { c.links += 1; c.forms.add(l.form_id); } }
  const formsMissing = new Set(missing.map(l => l.form_id)).size, used = order.filter(c => by.get(c).links);
  return el("section", { class: "group", id: "skjema-grunner", "aria-label": "Hvorfor vi ikke fant hjemmelen" }, el("h2", { class: "small" }, "Hvorfor vi ikke fant hjemmelen"),
    el("p", {}, number(formsMissing) + " av " + number(forms) + " skjemaer oppgir minst én hjemmel som ikke er i dataene våre, til sammen " + number(missing.length) + " hjemler. Hver har fått den første grunnen kildene viser, fra en fast liste. Vi gjetter ikke hvilken lov registeret mener."),
    el("div", { class: "figures-wrap" }, el("table", { class: "figures" }, el("caption", {}, "Hjemler vi ikke fant, etter grunn"),
      el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Grunn"), el("th", { scope: "col", class: "num" }, "Hjemler"), el("th", { scope: "col", class: "num" }, "Skjemaer"))),
      el("tbody", {}, used.map(c => el("tr", {}, el("th", { scope: "row" }, el("strong", {}, CAUSE_TAGS[c]), el("div", { class: "soft" }, causeWords({ cause: c }))),
        el("td", { class: "num", "data-head": "Hjemler" }, number(by.get(c).links)), el("td", { class: "num", "data-head": "Skjemaer" }, number(by.get(c).forms.size))))))),
    el("p", { class: "soft" }, "Et skjema kan ha hjemler med flere grunner, så skjemaene kan ikke legges sammen. «En annen regel sier at den oppheves» er funnet av et program ", notReviewed(), "."));
}
// One table for both addresses (issue #302): #forms, and #forms-outside with the box ticked. What stands after #forms/ narrows
// it: a document's id gives the forms whose stated basis was placed on that document or a section of it (the same forms a
// law's page counts), and any other text is put in the field.
async function formsView(outside, narrowed) {
  const movedOn = pageWatch();
  const onDocument = /^(law|forskrift):/.test(narrowed || "") ? narrowed : null;
  const [body, links, named] = await Promise.all([everyRow("/forms"), everyRow("/form-links"), onDocument ? api("/documents/" + enc(onDocument)).catch(notThere) : null]);
  if (movedOn()) return;
  const all = formRows(body.data, links.data), rows = onDocument ? all.filter(r => r.documents.has(onDocument)) : all;
  const documentName = named ? docName(named.data.title, named.data.short_title) : onDocument;
  const owners = [...new Set(rows.map(r => r.owner_name).filter(Boolean))].sort((a, b) => a.localeCompare(b, "nb"));
  const owner = el("select", { id: "skjema-etat" }, el("option", { value: "" }, "Alle etater"), owners.map(o => el("option", { value: o }, o)));
  const asks = el("select", { id: "skjema-spor" }, el("option", { value: "" }, "Alt"), [...new Set(rows.flatMap(r => r.asks_for))].sort((a, b) => a.localeCompare(b, "nb")).map(o => el("option", { value: o }, o)));
  const only = el("input", { type: "checkbox", id: "skjema-utenfor", checked: outside ? "" : null });
  const table = dataTable("Rapporteringsskjemaer i Oppgaveregisteret og lovhjemlene hvert skjema selv oppgir. Velg en overskrift for å sortere.", [
    { head: "Skjema", value: r => r.title + " " + (r.number || ""), cell: r => [link("form/" + enc(r.id), r.title), r.number ? el("span", { class: "soft" }, " " + r.number) : null] },
    { head: "Etat", value: r => r.owner_name },
    { head: "Oppgitt hjemmel som er i dataene", value: r => r.found },
    { head: "Oppgitt hjemmel vi ikke fant i dataene", value: r => [r.missing, r.unsure ? "Vi vet ikke om denne er i dataene: " + r.unsure : ""].filter(Boolean).join(". ") },
    { head: "Hjemler oppgitt", number: true, value: r => r.legal_bases },
    { head: "Timer i året", number: true, value: r => r.hours_per_year, cell: r => r.hours_per_year === null || r.hours_per_year === undefined ? "–" : r.hours_per_year > 0 && r.hours_per_year < 1 ? "under 1" : number(Math.round(r.hours_per_year)) },
  ], rows, { id: "skjema", also: formWords, alsoSaid: formWordsSaid, label: "Avgrens på lov, forskrift eller skjema", hint: "f.eks. skatteforvaltning", text: onDocument ? "" : narrowed || "",
    of: all.length, keep: r => (!owner.value || r.owner_name === owner.value) && (!asks.value || r.asks_for.includes(asks.value)) && (!only.checked || r.missing !== "" || r.unsure !== ""),
    extra: [el("label", { for: "skjema-etat" }, "Etat", owner), el("label", { for: "skjema-spor" }, "Spør om", asks), el("label", { class: "check", for: "skjema-utenfor" }, only, " Bare skjemaer med en oppgitt hjemmel vi ikke fant i dataene")],
    empty: "Ingen skjemaer oppgir dette i dataene. Det sier ikke at ingen skjemaer hviler på loven: registeret kan mangle opplysningen, eller skrive lovens navn på en annen måte." });
  owner.addEventListener("change", table.redraw); asks.addEventListener("change", table.redraw); only.addEventListener("change", table.redraw);
  visit(onDocument ? "Skjemaer: " + documentName : outside ? "Hjemler utenfor dataene våre" : "Skjemaer");   // the narrowed view has a name of its own in the trail
  show(trailBar(), el("p", { class: "overline" }, "Skjemaer til næringslivet"), el("h1", { class: "small" }, outside ? "Skjemaer som oppgir en hjemmel vi ikke fant i dataene" : "Rapporteringsskjemaer og lovhjemlene de oppgir"),
    el("p", { class: "lead" }, "Skjemaene statlige etater bruker for å hente inn opplysninger fra næringslivet, slik de står i Oppgaveregisteret, med lovhjemlene hvert skjema selv oppgir. En hjemmel som vi ikke har, kan være en lokal forskrift, en lov som er avløst, eller en opplysning i registeret som ikke er oppdatert."),
    onDocument ? el("p", { class: "cite" }, "Viser bare skjemaene som oppgir ", link("document/" + enc(onDocument), documentName), " eller en paragraf i det som lovhjemmel: " + number(rows.length) + " av " + number(all.length) + ". ", link(outside ? "forms-outside" : "forms", "Vis alle skjemaene"), ".") : null,
    outside ? el("p", {}, link("arbeidsbenk/skjema", "Eier du et av skjemaene? Velg etat, og lag en melding som retter hjemmelen")) : null,
    causeCounts(links.data, all.length), formsAnalysis(rows), el("h2", { class: "small" }, "Alle skjemaene"),
    el("p", { class: "soft" }, "Rekkefølgen er din egen: tabellen sorterer på det du velger, og vurderer ingenting."),
    table, caveats(links));
  foot(body, links);
}

// ---- duty candidates (value case 9): sections whose words may put a duty on a kommune. A draft; no row is reviewed ----
const notReviewed = () => el("span", { class: "tag warn merke-ikke-validert" }, "Ikke validert");
// Which model wrote these service types, and on which day, each pair once (AGENTS.md rule 4, issue #495). It stands beside "Ikke validert".
const aiWrote = rows => [...new Set(rows.filter(r => r && r.generated_by).map(r => r.generated_by.model + " " + r.generated_by.version + ", " + day(r.drafted)))].join("; ");
// The same for a choice AI made about what others wrote: which sentences to quote, or which service a kommune's entry belongs to (issue #527).
const readBy = rows => aiWrote(rows.map(r => ({ generated_by: r.read_by, drafted: r.read_on })));
const typesByAi = (rows, what = "Skrevet") => { const by = aiWrote(rows); return [notReviewed(), by ? el("span", { class: "soft" }, " " + what + " av KI (" + by + ").") : null]; };
// From a draft to the form, with the kind set: a person who knows the field says what is right and what is not. No account is needed.
const reviewIt = () => el("p", { class: "not-in-note" }, "Kjenner du fagfeltet? ", el("a", { href: "#feedback", onclick: () => { const r = document.querySelector('#feedback-form input[value="vurdering"]'); if (r) { r.checked = true; r.dispatchEvent(new Event("change", { bubbles: true })); } } }, "Si hva som stemmer og hva som ikke stemmer"),
  ". Det krever ingen konto, men en lenke til kilden du bygger på. Skriv ikke navn; det du skriver, blir offentlig.");
const LEVELS = { kommune: "kommune", fylkeskommune: "fylkeskommune", "fylkeskommune+kommune": "kommune og fylkeskommune" };
// What kind of duty a sentence states, and where in the result chain it steers: a rule's draft (issue #271). The words are those of duty_kinds.json.
const DUTY_KINDS = { task: "sørge for noe", right: "oppfylle en rettighet", norm: "antall eller størrelse", competence: "krav til kompetanse", process: "saksgang og arbeidsmåte", documentation: "dokumentasjon og rapportering", organisation: "organisering og samarbeid", plan: "plan eller budsjett", supervision: "tilsyn med andre", appeal: "klagebehandling", unknown: "ikke plassert" };
const CHAIN_LEVELS = { input: "ressurser", activity: "gjennomføring", service: "tjeneste", unknown: "ikke plassert" };
const DUTY_KIND_MEANS = { task: "kommunen får en oppgave, men loven sier ikke hvordan den skal løses", right: "kommunen skal gi noen det de har rett til", norm: "loven setter et tall, for eksempel på bemanning", competence: "hva de som gjør arbeidet, skal kunne",
  process: "hvordan kommunen skal behandle en sak eller gjøre arbeidet", documentation: "kommunen skal skrive ned, registrere eller rapportere", organisation: "hvordan kommunen er satt sammen, og hvem den samarbeider med",
  plan: "kommunen skal lage eller endre en plan eller et budsjett", supervision: "kommunen skal føre tilsyn med andre; ikke statens tilsyn med kommunen", appeal: "kommunen skal behandle en klage eller sende den videre", unknown: "programmet klarte ikke å velge en type" };
const CHAIN_LEVEL_MEANS = { input: "hva kommunen skal sette inn: folk, kompetanse, mengde", activity: "hvordan arbeidet skal gjøres", service: "hva innbyggerne eller andre skal få", unknown: "ordene i setningen sier det ikke" };
// What stands when a line is opened: what counts as this type and what does not, from the definitions in duty_kinds.json and the question the two readers got.
const DUTY_KIND_MORE = { task: "Også å tilby, gi, betale og arbeide for noe regnes med. Råd og veiledning er en slik oppgave.", right: "Setningen sier selv at noen har rett til eller krav på det kommunen skal gi.",
  norm: "Tallet kan være et antall, en andel eller en størrelse. En frist regnes ikke med her; den hører til saksgang.", competence: "Det kan være utdanning, opplæring eller noe de må legge fram, for eksempel politiattest.",
  process: "Det kan være å vurdere, høre, varsle, avgjøre, fastsette noe eller holde en frist.", documentation: "Å føre regnskap og å ha oversikt over noe regnes også med.", organisation: "Det kan være et utvalg, en stilling eller en enhet kommunen skal ha, eller en avtale med andre.",
  plan: "En strategi regnes også med. Skal kommunen sørge for at en plan blir laget, hører det til her.", supervision: "Det gjelder tilsyn og kontroll kommunen selv har ansvar for.", appeal: "Det gjelder klager kommunen skal ta imot, avgjøre eller sende videre.",
  unknown: "Setningen kan likevel si en plikt. Den kan også være en betingelse («dersom kommunen skal …»), eller være kuttet før den sier hva kommunen skal gjøre." };
const CHAIN_LEVEL_MORE = { input: "Slike krav sier hva som skal inn i arbeidet, for eksempel hvor mange ansatte eller hvilken utdanning.", activity: "Slike krav gjelder saksgang, dokumentasjon, organisering, planer, tilsyn og klagebehandling.",
  service: "Slike krav gjelder det som kommer ut: en tjeneste, penger, råd eller noe annet noen får.", unknown: "Programmet gjetter ikke når ordene ikke sier hva plikten styrer." };
const sentenceKind = st => !st.kind ? null : el("div", {}, el("span", { class: "tag" }, "Type: " + DUTY_KINDS[st.kind] + (st.chain_level === "unknown" ? "" : ", styrer: " + CHAIN_LEVELS[st.chain_level])));
// The data has one entry for each place the program marked, and a sentence can hold two ("Kommunen skal …, og … skal kommunen …"). The page lists the
// sentence once, with every kind its places have (issue #391). "Ikke plassert" is said only when no place says more, as in the counts by kind.
function sentencesOf(statements) {
  const bySentence = new Map();
  for (const st of statements) bySentence.set(st.sentence, [...(bySentence.get(st.sentence) || []), st]);
  return [...bySentence].map(([sentence, places]) => {
    const known = places.filter(p => p.kind !== "unknown");
    const kinds = (known.length ? known : places).filter((p, i, all) =>
      all.findIndex(q => q.kind === p.kind && q.chain_level === p.chain_level) === i && !(p.chain_level === "unknown" && all.some(q => q.kind === p.kind && q.chain_level !== "unknown")));
    return { sentence, followed_by_not: places.some(p => p.followed_by_not), kinds };
  });
}
// A line of a small table that opens (the owner, 24 Dec 2026). The first cell holds the button, and a press anywhere on the line does the same. What
// is inside is made the first time it is opened. A line stays open when the reader follows a link from it and comes back.
const openedLines = new Set();
function openingLine(key, name, under, cells, inside) {
  const id = "linje-" + key.replace(/[^a-z0-9]+/gi, "-"), cell = el("td", { colspan: String(cells.length + 1) }), more = el("tr", { class: "opened", id, hidden: "", "data-in-full": "" }, cell);
  const button = el("button", { type: "button", class: "openline", "aria-expanded": "false", "aria-controls": id }, name);
  const set = open => { if (open && !cell.childNodes.length) cell.append(inside()); more.hidden = !open; button.setAttribute("aria-expanded", String(open)); if (open) openedLines.add(key); else openedLines.delete(key); };
  const line = el("tr", { class: "opens", onclick: event => { if (!event.target.closest("a") && !String(window.getSelection())) set(more.hidden); } }, el("th", { scope: "row" }, button, under ? [" ", el("span", { class: "soft" }, under)] : null), cells.map(c => el("td", {}, c)));
  if (openedLines.has(key)) set(true);
  return [line, more];
}
const openingTable = (heads, lines) => el("div", { class: "figures-wrap" }, el("table", { class: "figures explained opening" }, el("thead", {}, el("tr", {}, heads.map(h => el("th", { scope: "col" }, h)))), el("tbody", {}, lines)));
const capital = words => words.charAt(0).toUpperCase() + words.slice(1);
// The test in words. Two counts, one for each AI reader: how many of the drawn sentences it gave the type the program had given them.
const testedFigure = r => !r.read_in_test ? "ikke prøvd" : (r.right_in_test[0] === r.right_in_test[1] ? r.right_in_test[0] : r.right_in_test[0] + "–" + r.right_in_test[1]) + " av " + r.read_in_test;
function testedWords(r) {
  if (!r.read_in_test) return "Denne typen er ikke prøvd.";
  const [low, high] = r.right_in_test, agreed = r.kind === "unknown" ? "at ingen av typene passet" : "at typen var riktig";
  return (r.kind === "unknown" ? "Vi trakk " + r.read_in_test + " setninger programmet ikke hadde plassert" : "Vi trakk " + r.read_in_test + " setninger som programmet hadde gitt denne typen") + ", og to KI-lesere vurderte dem hver for seg. "
    + (low === high ? "Hver av dem mente " + agreed + " i " + low + " av " + r.read_in_test + "." : "Den ene mente " + agreed + " i " + low + ", den andre i " + high + ".")
    + (r.kind === "task" ? " De andre setningene handlet for det meste om saksgang." : r.kind === "norm" ? " De var uenige om reglene for hvor stort et kommunestyre minst skal være: Den ene mente at de handler om organisering." : "");
}
// The candidates behind a figure, a few at a time: the section, its law, and the sentences that gave it this type.
function linesBehind(kind, field, value, count) {
  if (!count) return el("p", {}, "Programmet fant ingen slike paragrafer i " + DUTY_KIND[kind].plural + ". Det betyr ikke at kommunen ikke har slike plikter.");
  const list = el("ul", { class: "list" }), wrap = el("div", {}, el("p", {}, el("strong", {}, count === 1 ? "Paragrafen bak tallet" : "De " + number(count) + " paragrafene bak tallet"), " ", notReviewed()), list), name = field === "kind_of_duty" ? "kind" : field;
  const load = async (after, button) => {
    const failed = wrap.querySelector(".notfetched"); if (failed) failed.remove();
    try {
      const body = await api("/duty-candidates", { kind, [field]: value, limit: after ? 25 : 5, after });
      list.append(...body.data.map(r => el("li", {}, link("section/" + enc(r.section_id), sectionLabel(r.section_number, r.section_title)), el("div", { class: "soft" }, docName(r.document_title, r.document_short_title)),
        sentencesOf(r.statements.filter(st => st[name] === value)).map(st => el("div", {}, "«" + st.sentence + "»")))));
      if (button) button.remove();
      const next = more(body, load); if (next) wrap.append(next);
    } catch (error) { if (button) button.remove(); wrap.append(notFetched("paragrafene", () => load(after))); }
  };
  load(null);
  return wrap;
}
// The total is not shown alone: beside it stand how many candidates there are of each kind and level.
function dutyKinds(page, kind = "law") {
  if (!(page.kinds || []).some(r => r.kind !== "unknown" && r.candidates)) return null;   // a build from before the kinds
  return el("section", { class: "group" }, el("h2", { class: "small" }, "Hva slags plikter er det?"),
    el("p", {}, "Et program har sortert de " + number(page.candidates) + " paragrafene etter hva kommunen må gjøre. Det bruker faste regler over ordene i setningen. ", notReviewed()),
    el("p", { class: "not-in-note" }, "Trykk på en linje for å se hva typen betyr, og paragrafene bak tallet."),
    el("p", {}, el("strong", {}, "Hvor ofte er typen riktig? "), "Vi trakk inntil 15 setninger av hver type og lot to KI-lesere vurdere dem. Den ene hadde også skrevet reglene programmet bruker. «Riktig type i stikkprøve» er hvor mange av setningene de mente hadde fått riktig type. «8 av 15» betyr altså at 7 av 15 trolig fikk feil type. Står det to tall, som «5–13 av 15», var de to uenige. Ingen jurist har kontrollert svarene, og setningene er trukket fra både lover og forskrifter."),
    openingTable(["Type", "Paragrafer", "Riktig type i stikkprøve"], page.kinds.map(r => openingLine(kind + "-type-" + r.kind, capital(DUTY_KINDS[r.kind]), DUTY_KIND_MEANS[r.kind], [number(r.candidates), testedFigure(r)],
      () => el("div", {}, el("p", {}, DUTY_KIND_MORE[r.kind]), el("p", {}, el("strong", {}, "Stikkprøven: "), testedWords(r)), linesBehind(kind, "kind_of_duty", r.kind, r.candidates))))),
    el("p", { class: "soft" }, "En paragraf med setninger av flere typer er talt under hver av dem, så tallene kan ikke legges sammen."),
    el("h3", {}, "Hva styrer pliktene?"), el("p", {}, "De samme paragrafene, sortert etter hva " + (kind === "law" ? "loven" : "forskriften") + " bestemmer over: ressursene kommunen setter inn, måten den arbeider på, eller tjenesten den leverer."),
    openingTable(["Hva plikten styrer", "Paragrafer"], page.chain_levels.map(r => openingLine(kind + "-styrer-" + r.chain_level, capital(CHAIN_LEVELS[r.chain_level]), CHAIN_LEVEL_MEANS[r.chain_level], [number(r.candidates)],
      () => el("div", {}, el("p", {}, CHAIN_LEVEL_MORE[r.chain_level]), linesBehind(kind, "chain_level", r.chain_level, r.candidates))))),
    el("p", { class: "soft" }, "I stikkprøven mente de to KI-leserne at dette var riktig for 119 og 126 av 155 setninger. Også her kan en paragraf være talt flere ganger."));
}
function dutyItem(r) {
  return el("li", {}, link("section/" + enc(r.section_id), sectionLabel(r.section_number, r.section_title)),
    el("span", { class: "tag" }, "gjelder " + (LEVELS[r.levels] || r.levels)), r.also_states_a_right ? el("span", { class: "tag" }, "har også ord om en rettighet") : null,
    r.every_statement_followed_by_not ? el("span", { class: "tag warn" }, "«ikke» rett etter verbet") : null,
    el("ul", {}, sentencesOf(r.statements).map(st => el("li", { class: "soft" }, "«" + st.sentence + "»", st.followed_by_not ? " (med «ikke» rett etter verbet)" : "", st.kinds.map(sentenceKind)))));
}
// The candidates of one document as the shared table (issue #302): a row per section, the sentences the program reacted to
// in a column of their own, and "Ikke validert" on every row. (A section's own page lists its candidate with dutyItem, above.) What a column says in words is also what it is sorted and
// narrowed on. The rows come in the document's own order, and that is the order until the reader chooses another.
// A sentence stands once with every kind its places have, and "ikke plassert" only when no place says more (sentencesOf, issue #391).
const kindWords = k => DUTY_KINDS[k.kind] + (k.chain_level === "unknown" ? "" : " (styrer: " + CHAIN_LEVELS[k.chain_level] + ")");
const dutyKindWords = r => { const all = sentencesOf(r.statements).flatMap(st => st.kinds.filter(k => k.kind)), known = all.filter(k => k.kind !== "unknown");
  return [...new Set((known.length ? known : all).map(kindWords))].join("; "); };
const dutyRemarks = r => [r.also_states_a_right ? "har også ord om en rettighet" : null, r.every_statement_followed_by_not ? "«ikke» rett etter verbet i hver setning" : null].filter(Boolean).join("; ");
// How many of a law's rows can lie on the kommune, the figure every link to the page has, and how many the words put on the fylkeskommune
// alone (issue #894). A section for both counts for the kommune, as in kommune_duty_sections (steps/hearings.py).
const onlyCounty = rows => rows.filter(r => r.levels === "fylkeskommune").length;
const dutyWhom = rows => onlyCounty(rows) ? "kommunen eller fylkeskommunen" : "kommunen";
function dutyLead(rows, sections) {
  const county = onlyCounty(rows), own = rows.length - county;
  // What the program found, not what the law says: it misses some, and a second list can stand under this one.
  return (own ? "Et program har funnet " + number(own) + " av " + number(sections) + " paragrafer som kan legge en plikt på kommunen. " : "Programmet har ikke funnet noen paragraf som kan legge en plikt på kommunen. ")
    + (county ? number(county) + (own ? " til" : " av " + number(sections) + " paragrafer") + " ser ut til å gjelde bare fylkeskommunen. " : "") + (rows.length ? "Setningen programmet reagerte på, står i hver rad. " : "");
}
function dutyTable(rows, name) {
  const kinds = rows.some(r => r.statements.some(st => st.kind));   // a build from before the kinds has no such column
  return dataTable(name + ": paragrafer der et program har funnet ord som kan legge en plikt på " + dutyWhom(rows) + ". Ingen rad er validert av en person. Velg en overskrift for å sortere.", [
    { head: "Paragraf", value: r => sectionLabel(r.section_number, r.section_title), cell: r => link("section/" + enc(r.section_id), sectionLabel(r.section_number, r.section_title)) },
    { head: "Kapittel", value: r => r.chapter_title },
    { head: "Gjelder", value: r => LEVELS[r.levels] || r.levels },
    { head: "Setningen programmet reagerte på", value: r => sentencesOf(r.statements).map(st => st.sentence).join(" "),
      cell: r => sentencesOf(r.statements).map(st => el("div", {}, "«" + st.sentence + "»", st.followed_by_not ? el("span", { class: "soft" }, " (med «ikke» rett etter verbet)") : null)) },
    kinds ? { head: "Type", value: dutyKindWords } : null,
    { head: "Merk", value: dutyRemarks },
    { head: "Status", value: () => "Ikke validert", cell: notReviewed },
  ].filter(Boolean), rows, { id: "plikt", label: "Avgrens på ord i paragrafen, setningen eller typen", hint: "f.eks. et ord i setningen", empty: "Ingen kandidater passer med det du har skrevet." });
}
// Sections the first list lacks (issues #327, #375). A find by a language model never stands without the words that say so, with the
// model and the day (r.mark), and never in the first list's count. The mark is a shape and words, not a colour alone.
const byModel = r => r.found_by.includes("model"), byWords = r => r.found_by.includes("words");
// Who found the rows, from the rows themselves: a build without drafts has no find by AI, and then the page does not say that AI found any.
const PROGRAM = "et program som leter etter bestemte ord";
const whoFound = (ai, program) => [ai ? "KI" : null, program ? PROGRAM : null].filter(Boolean).join(" og ");
const foundIn = rows => whoFound(rows.some(byModel), rows.some(byWords));
const foundByTag = r => [byModel(r) ? el("span", { class: "tag draft merke-ki" }, "Funnet av KI") : null, byWords(r) ? el("span", { class: "tag" }, "Funnet av " + PROGRAM) : null];
const foundByWords = r => whoFound(byModel(r), byWords(r));
// An election board the section also names and that is not the kommune's: the reason such a row is always "grensetilfelle" (issue #632).
const otherBoards = r => (r.other_boards || []).length ? "nevner også " + r.other_boards.join(" og ") + ", som ikke hører til kommunen" : null;
const moreRemarks = r => [r.borderline ? "grensetilfelle" : null, r.only_a_ban ? "bare en grense for hva kommunen kan gjøre" : null].filter(Boolean).join("; ");
const moreWords = r => r.statements.length ? [...new Set(r.statements.map(st => st.sentence))] : [r.quote];
// Where the section names no kommune, only for instance the school, the page says so: that the duty is the kommune's is what AI makes of it.
const UNNAMED = "paragrafen nevner verken kommunen eller fylkeskommunen; KI mener at en av dem har plikten";
const moreLevel = r => LEVELS[r.levels] || r.levels || UNNAMED;
function moreDutyTable(rows, name) {
  const ai = rows.some(byModel);
  return dataTable(name + ": flere paragrafer som kan legge en plikt på kommunen, funnet av " + foundIn(rows) + ". Ingen rad er validert av en person.", [
    { head: "Paragraf", value: r => sectionLabel(r.section_number, r.section_title), cell: r => link("section/" + enc(r.section_id), sectionLabel(r.section_number, r.section_title)) },
    { head: "Kapittel", value: r => r.chapter_title },
    { head: "Gjelder", value: moreLevel },
    { head: "Ordene i paragrafen", value: r => moreWords(r).join(" "), cell: r => moreWords(r).map(w => el("div", {}, "«" + w + "»")) },
    { head: "Funnet av", value: foundByWords, cell: r => el("div", {}, foundByTag(r), r.generated_by ? el("div", { class: "soft" }, modelsOf(r)) : null) },
    { head: "Merk", value: r => [moreRemarks(r), otherBoards(r)].filter(Boolean).join("; ") },
    { head: "Status", value: () => "Ikke validert", cell: notReviewed },
  ], rows, { id: "plikt-flere", label: ai ? "Avgrens på ord i paragrafen, eller på KI eller program" : "Avgrens på ord i paragrafen", hint: ai ? "f.eks. KI" : "f.eks. et ord i setningen", empty: "Ingen paragrafer passer med det du har skrevet." });
}
function moreDutyItem(r) {
  return el("li", {}, foundByTag(r), " ", r.levels ? el("span", { class: "tag" }, "gjelder " + moreLevel(r)) : el("span", { class: "soft" }, UNNAMED), " ", moreRemarks(r) ? el("span", { class: "tag warn" }, moreRemarks(r)) : null, otherBoards(r) ? el("span", { class: "soft" }, " " + otherBoards(r)) : null,
    el("ul", {}, moreWords(r).map(w => el("li", { class: "soft" }, "«" + w + "»"))), r.mark ? el("p", { class: "soft" }, r.mark) : null);
}
// The models and the day, in the words of a table: the tag beside it says "Funnet av KI", and the row "Ikke validert". On the section page r.mark says it whole.
const modelsOf = r => r.generated_by.model + " " + r.generated_by.version + ", " + day(r.written_on) + "; " + r.confirmed_by.model + " " + r.confirmed_by.version + " er enig";
const moreAddress = kind => "more-duties" + (kind === "law" ? "" : "/forskrift");
const moreLead = (p, words) => el("p", { class: "lead" }, number(p.found) + " paragrafer i " + number(p[words.total]) + " " + words.plural + " kan legge en plikt på kommunen, men står ikke på den første listen. "
      + (p.found_by_a_model && p.found_by_words ? "KI har funnet " + number(p.found_by_a_model) + " av dem, og " + PROGRAM + ", har funnet " + number(p.found_by_words) + ". Noen kan være funnet av begge. "
        : p.found_by_a_model ? "De er funnet av KI. " : "De er funnet av " + PROGRAM + ", og som kjenner flere måter å skrive en plikt på enn programmet bak den første listen. ")
      + (p.borderline ? number(p.borderline) + (p.borderline === 1 ? " er et grensetilfelle. " : " er grensetilfeller. ") : "")
      + "Ingen er validert av en person.");
async function moreDutiesView(asked) {
  const movedOn = pageWatch();
  const kind = asked === "forskrift" ? "forskrift" : "law", words = DUTY_KIND[kind], list = el("ol", { class: "list" }), wrap = el("div", {}, list);
  const load = async (after, button) => {
    const body = await api("/more-duties", { limit: 100, after, kind });
    list.append(...body.data.map(r => el("li", {}, link("duties-doc/" + enc(r.document_id), docName(r.title, r.short_title)), " ", inForceTag(r.in_force_state, r.in_force_next, kindOfId(r.document_id)),
      el("div", { class: "soft" }, number(r.found) + (r.found === 1 ? " paragraf" : " paragrafer") + " · " + [r.found_by_a_model ? number(r.found_by_a_model) + " funnet av KI" : null, r.found_by_words ? number(r.found_by_words) + " funnet av et program" : null].filter(Boolean).join(", ")))));
    if (button) button.remove();
    const next = more(body, load); if (next) wrap.append(next);
    return body;
  };
  const body = await load(null, null), p = body.page;
  if (movedOn()) return;
  visit("Flere pliktkandidater (utkast)");
  show(trailBar(), el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast"), p.found_by_a_model ? el("span", { class: "tag draft merke-ki" }, "Funnet av KI") : null, notReviewed()),
    el("p", { class: "overline" }, words.over), el("h1", { class: "small" }, "Flere paragrafer i " + (kind === "law" ? "lov" : "sentrale forskrifter") + " som kan legge en plikt på kommunen"),
    moreLead(p, words),
    el("p", {}, "Vis: ", kind === "law" ? el("strong", {}, "lover") : link(moreAddress("law"), "lover"), " · ", kind === "forskrift" ? el("strong", {}, "sentrale forskrifter") : link(moreAddress("forskrift"), "sentrale forskrifter")),
    el("p", {}, link(words.address, "Se den første listen")), reviewIt(), caveats(body), el("h2", { class: "small" }, kind === "law" ? "Lov for lov" : "Forskrift for forskrift"), wrap);
  foot(body);
}
// Laws and central regulations are two lists: how often the program is right was counted apart, and the two are never added.
const DUTY_KIND = {
  law: { address: "duties", over: "Mulige kommuneplikter i lov", title: "Paragrafer i lov som kan legge en plikt på kommunen", plural: "lover", total: "laws", back: "Tilbake til alle lover",
    under: "Vi, uten kommuneloven" },
  forskrift: { address: "duties/forskrift", over: "Mulige kommuneplikter i forskrift", title: "Paragrafer i sentrale forskrifter som kan legge en plikt på kommunen", plural: "sentrale forskrifter",
    total: "regulations", back: "Tilbake til alle forskrifter", under: "Vi, uten forskrifter etter kommuneloven",
    misses: " I en test fant det under halvparten av paragrafene som legger en plikt på en kommune (44 til 47 prosent), så mange mangler her." },
};
// A document where the same words mean something else every time. The rows stay in the list; the reader is told what they are.
const DUTY_NOTE = {
  "forskrift:2020-12-11-2714": "Merk: Alle setningene her sier hvilken jordskifterett kommunene hører til («Følgjande kommunar skal sokne til …»). De ser ikke ut til å legge en plikt på kommunene, og er trolig feiltreff.",
};
const dutyNote = id => DUTY_NOTE[id] ? el("p", { class: "soft" }, DUTY_NOTE[id]) : null;
function dutyRow(r) {
  return el("li", {}, link("duties-doc/" + enc(r.document_id), docName(r.title, r.short_title)), " ", inForceTag(r.in_force_state, r.in_force_next, kindOfId(r.document_id), r.in_force_decree),
    el("div", { class: "soft" }, number(r.candidates) + (r.candidates === 1 ? " kandidat" : " kandidater") + " blant " + number(r.sections) + " paragrafer · " + number(r.naming_a_kommune) + " gjelder kommunen, " + number(r.naming_a_fylkeskommune) + " fylkeskommunen", r.ministries ? [" · ", ministryLinks(r.ministries)] : null), dutyNote(r.document_id));
}
// The draft beside the counts others have made. The unit stands in every row: they count tasks, the draft counts sections. ``others`` is the page of the second list: how many sections it has, and how many a model found.
const COUNTED_BY = {
  students: () => [el("p", {}, "Studenter telte kommunale oppgaver på oppdrag fra Kommunal- og distriktsdepartementet. De tok ikke med plikter etter kommuneloven, og heller ikke plikter som gjelder alle arbeidsgivere eller offentlige organer, for eksempel etter forvaltningsloven og arbeidsmiljøloven."),
    el("p", {}, "Menon gjengir tellingen, og skriver at det er sannsynlig at kommunene står overfor «flere tusen konkrete lov- og forskriftskrav».")],
  committee: () => [el("p", {}, "Tellingen ble gjort for Generalistkommuneutvalget, som vurderte om alle kommuner kan ha de samme oppgavene (NOU 2023: 9). Vi har tallet fra NOU 2026: 1, som gjengir det. Der står det ikke hva som er utelatt.")],
};
function dutyCounts(kind, page, others) {
  if (!page.outside_counts.length) return el("p", { class: "soft" }, "Tellingene andre har gjort, er ikke med i dette bygget.");
  const words = DUTY_KIND[kind], line = (id, name, count, unit, inside) => openingLine(kind + "-telling-" + id, name, null, [count, unit], () => el("div", {}, inside()));
  return el("section", { class: "group" }, el("h2", { class: "small" }, "Har andre talt kommunens plikter?"),
    el("p", {}, "Ja, to andre har talt hva " + (kind === "law" ? "lovene" : "de sentrale forskriftene") + " krever av kommunene. Her står tallene deres sammen med vårt, så du kan se omtrent hvor vi ligger."),
    el("p", { class: "not-in-note" }, "Trykk på en linje for å se hvem som har talt, og hva de tok med."),
    el("p", {}, el("strong", {}, "Tallene måler ikke det samme. "), "Vi teller paragrafer, de teller oppgaver. Én paragraf kan ha flere oppgaver, og én oppgave kan bygge på flere paragrafer. At tallene ligner, viser ikke at listen er fullstendig."),
    openingTable(["Hvem har talt", "Antall", "Hva de talte"], [
      line("vi", "Vi, på denne siden (ikke validert)", number(page.candidates), "paragrafer", () => [el("p", {}, "Et program har lett etter ord som «kommunen skal» i " + words.plural + ". Hver paragraf er talt én gang, også når den har flere plikter. Noen treff er feil, og noen plikter mangler."),
        others && others.found ? el("p", {}, "Tallet gjelder bare listen på denne siden. ", link(moreAddress(kind), "Vi har også funnet " + number(others.found) + " paragrafer på andre måter"), others.found_by_a_model ? [", de fleste funnet av KI. Ingen er validert. ", el("span", { class: "tag draft merke-ki" }, "Funnet av KI")] : ". Ingen er validert.") : null]),
      line("vi-uten", words.under, number(page.candidates_outside_kommuneloven), "paragrafer", () => el("p", {}, "Det samme tallet, men uten " + (kind === "law" ? "paragrafene i kommuneloven" : "forskriftene som er gitt etter kommuneloven") + ". Studentene tok heller ikke med plikter etter kommuneloven, så dette ligger nærmest det de telte. Vi har fortsatt med plikter som gjelder alle arbeidsgivere eller offentlige organer.")),
      page.outside_counts.map(c => line(c.id, c.source, "minst " + number(c.value), "oppgaver", () => [(COUNTED_BY[c.counter] || (() => null))(), c.url ? el("p", {}, outside(c.url, "Åpne kilden: " + c.found_in)) : null]))]));
}
async function dutiesView(asked) {
  const movedOn = pageWatch();
  const kind = asked === "forskrift" ? "forskrift" : "law", words = DUTY_KIND[kind];
  const list = el("ol", { class: "list" }), wrap = el("div", {}, list);
  const load = async (after, button) => {
    const body = await api("/duties", { limit: 100, after, kind });
    list.append(...body.data.map(dutyRow));
    if (button) button.remove();
    const next = more(body, load); if (next) wrap.append(next);
    return body;
  };
  const body = await load(null, null), others = await api("/more-duties", { limit: 1, kind }).catch(notThere), meets = kind === "law" ? await dutyServicesOf("") : null;   // null when the build has none
  if (movedOn()) return;
  visit(kind === "law" ? "Pliktkandidater (utkast)" : "Pliktkandidater i forskrift (utkast)");
  show(trailBar(), el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast"), notReviewed()),
    el("p", { class: "overline" }, words.over), el("h1", { class: "small" }, words.title),
    el("p", { class: "lead" }, number(body.page.candidates) + " paragrafer i " + number(body.page[words.total]) + " " + words.plural + " er funnet av et program som leter etter «kommunen skal», «kommunestyret skal», «barnevernstjenesten skal» og lignende. Ingen av dem er validert av en person. Listen er et utkast til gjennomgang, ikke en oversikt over pliktene." + (words.misses || "")),
    others && others.page.found ? el("p", {}, others.page.found_by_a_model ? el("span", { class: "tag draft merke-ki" }, "Funnet av KI") : null, link(moreAddress(kind), "Se " + number(others.page.found) + " paragrafer til som ikke er med her"),
      others.page.found_by_a_model ? ", de fleste funnet av KI. Ingen er validert." : ", funnet av " + PROGRAM + ". Ingen er validert.") : null,
    el("p", {}, "Vis: ", kind === "law" ? el("strong", {}, "lover") : link(DUTY_KIND.law.address, "lover"), " · ", kind === "forskrift" ? el("strong", {}, "sentrale forskrifter") : link(DUTY_KIND.forskrift.address, "sentrale forskrifter")),
    el("p", {}, link("supervision", "Se paragrafer som kan gi staten tilsyn med kommunen"), " · ", link("reporting", "Se hva kommunen skal rapportere"), " · ", link("departementer", "Se hvilke departementer pliktene kommer fra"),
      meets ? [" · ", link("duty-services", "Se hvilke plikter vi ikke fant en tjeneste til")] : null), reviewIt(), caveats(body), dutyKinds(body.page, kind), dutyCounts(kind, body.page, others && others.page), el("h2", { class: "small" }, kind === "law" ? "Lov for lov" : "Forskrift for forskrift"), wrap);
  foot(body);
}
// The words about them on a law's or a regulation's own page: in the lead, and over their table.
const moreFound = rows => "I tillegg har " + foundIn(rows) + (rows.some(byWords) ? "," : "") + " funnet " + number(rows.length) + (rows.length === 1 ? " paragraf" : " paragrafer") + ", i egen tabell nederst. ";
const moreSection = (further, name) => el("section", { class: "group", id: "flere-plikter" }, el("h2", { class: "small" }, "Flere paragrafer, funnet av " + foundIn(further.data) + " (" + number(further.data.length) + ") ", notReviewed()),
      el("p", {}, "Disse står for seg fordi de er funnet på en annen måte. Ordene er paragrafens egne." + (further.data.some(byModel) ? " Der KI har funnet paragrafen, står modellen og datoen i raden." : "")), caveats(further), moreDutyTable(further.data, name));
async function dutiesDocument(id) {
  const movedOn = pageWatch();
  const [doc, body, others] = await Promise.all([api("/documents/" + enc(id)), all("/documents/" + enc(id) + "/duties"), all("/documents/" + enc(id) + "/more-duties").catch(notThere)]);
  const d = doc.data, further = others && others.data.length ? others : null, meets = await dutyServicesOf(id);
  if (movedOn()) return;
  visit(short(docName(d.title, d.short_title), 24) + " · pliktkandidater");
  show(trailBar(), el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast"), notReviewed(), " ", inForceTag(d.in_force_state, d.in_force_next, d.kind, d.in_force_decree || d.in_force_decrees)),
    el("p", { class: "overline" }, "Paragrafer som kan legge en plikt på " + dutyWhom(body.data)), el("h1", { class: "small" }, docName(d.title, d.short_title)),
    el("p", { class: "lead" }, dutyLead(body.data, d.sections) + (further ? moreFound(further.data) : "") + "Ingen er validert av en person."),
    el("p", {}, link("document/" + enc(id), d.kind === "law" ? "Åpne loven" : "Åpne forskriften"), " · ", link(DUTY_KIND[kindOfId(id)].address, DUTY_KIND[kindOfId(id)].back)), atLovdata(d),
    dutyNote(id), el("p", {}, link("arbeidsbenk/jurist/" + enc(id), "Gå gjennom listen, og merk det som er plikter for dere")), dutyServiceLine(meets, id),
    caveats(body),
    el("p", { class: "soft" }, "Rekkefølgen er din egen: tabellen sorterer på det du velger, og vurderer ingenting. Typen er satt av faste regler over ordene i setningen, ikke av en person."),
    body.data.length ? dutyTable(body.data, docName(d.title, d.short_title)) : el("p", {}, "Det første programmet har ikke funnet noen kandidater her."),
    further ? moreSection(further, docName(d.title, d.short_title)) : null);
  foot(body, ...(further ? [further] : []));
}

// ---- the ministries (the owner's question, 23 Dec 2026): which one each law belongs to, and where the duties of a kommune come from ----
// Each has a page of its own (ministry.js). The name is Lovdata's; the duties are unreviewed candidates. A build from before the field has neither, and shows nothing.
const ministryLinks = names => names.map((m, i) => [i ? ", " : "", link("departementer/" + enc(m), m)]);
const ministryLine = d => d.ministries && d.ministries.length ? el("p", { class: "departement" }, d.ministries.length > 1 ? "Departementer: " : "Departement: ", ministryLinks(d.ministries), el("span", { class: "soft" }, " (oppgitt av Lovdata)")) : null;
const KOMMUNE_MINISTRY = "Kommunal- og distriktsdepartementet";
const share = (part, whole) => !whole ? "–" : part && part / whole < 0.005 ? "under 1 %" : Math.round(100 * part / whole) + " %";
// What the counts say to a kommune, in words. Nothing is said when the build has no candidates or Lovdata has given the ministry another name.
function ministryFinding(rows, page) {
  const own = rows.find(r => r.ministry === KOMMUNE_MINISTRY), all = page.law_duty_candidates;
  if (!own || !all) return null;
  const outside = all - own.law_duty_candidates, most = rows.filter(r => r !== own && r.law_duty_candidates).slice(0, 3);
  return el("div", {}, el("p", { class: "lead" }, number(outside) + " av " + number(all) + " paragrafer i lov som kan legge en plikt på kommunen eller fylkeskommunen (" + share(outside, all) + ") står i lover fra andre departementer enn " + KOMMUNE_MINISTRY + ". ", notReviewed()),
    el("p", {}, "At en lov hører til " + KOMMUNE_MINISTRY + ", er likevel et tydelig tegn: " + number(own.laws_with_duty_candidates) + " av de " + number(own.laws) + " lovene der har minst én slik paragraf (" + share(own.laws_with_duty_candidates, own.laws)
      + "), mot " + number(page.laws_with_duty_candidates - own.laws_with_duty_candidates) + " av " + number(page.laws - own.laws) + " lover ellers (" + share(page.laws_with_duty_candidates - own.laws_with_duty_candidates, page.laws - own.laws) + ")."),
    most.length ? el("p", {}, "Flest slike paragrafer utenom har ", most.map((r, i) => [i ? (i === most.length - 1 ? " og " : ", ") : "", link("departementer/" + enc(r.ministry), r.ministry), " (" + number(r.law_duty_candidates) + ")"]), ".") : null);
}
async function ministriesView() {
  const movedOn = pageWatch();
  const body = await api("/ministries"), page = body.page, duties = page.law_duty_candidates !== null;
  const others = duties ? await api("/more-duties", { limit: 1, kind: "law" }).catch(notThere) : null;   // the second list is not counted by ministry
  if (movedOn()) return;
  const withShare = (part, whole) => r => number(r[part]) + (r[whole] ? " (" + share(r[part], r[whole]) + ")" : "");
  visit("Departementer");
  const pages = ministry.cards(body.data);
  show(trailBar(), el("div", { class: "landet" }, el("p", { class: "overline" }, "Departementene"), el("h1", { class: "small" }, pages ? "Hva står på spill i hvert departement?" : "Hvilke departementer kommer kommunens plikter fra?"),
    pages ? el("p", { class: "lead" }, "Hvert departement har en side med budsjettet, hvem tjenestene er for, hva Riksrevisjonen fant og ideer til bedre tjenester.") : el("p", { class: "note" }, ministry.NOTHING), pages, ministry.waiting(page.audits_waiting),
    pages ? el("h2", { class: "small" }, "Hvilke departementer kommer kommunens plikter fra?") : null,
    ministryFinding(body.data, page), caveats(body), duties ? el("p", {}, link("duties", "Se paragrafene, lov for lov")) : null,
    others && others.page.found ? el("p", {}, others.page.found_by_a_model ? el("span", { class: "tag draft merke-ki" }, "Funnet av KI") : null, link(moreAddress("law"), "Se " + number(others.page.found) + " paragrafer i lov til"), " som er funnet senere" + (others.page.found_by_a_model ? ", de fleste av KI" : "") + ". De er ikke validert, og de er ikke med i tallene her.") : null,
    el("p", { class: "soft" }, REGULATIONS_HOLD),
    dataTable("Departementene Lovdata oppgir for lover og sentrale forskrifter. «Kan gi plikt» er dokumenter med minst én paragraf der et program har funnet ord som kan legge en plikt på kommunen eller fylkeskommunen. " + (others && others.page.found ? "Tallene gjelder bare den første listen over mulige plikter. " : "") + "Ingen av dem er validert av en person.", [
      { head: "Departement", value: r => r.ministry, cell: r => link("departementer/" + enc(r.ministry), r.ministry) },
      { head: "Lover", number: true, value: r => r.laws },
      duties ? { head: "Lover som kan gi plikt", number: true, value: r => r.laws_with_duty_candidates, cell: withShare("laws_with_duty_candidates", "laws") } : null,
      duties ? { head: "Paragrafer i lov", number: true, value: r => r.law_duty_candidates } : null,
      { head: "Forskrifter", number: true, value: r => r.regulations },
      duties ? { head: "Forskrifter som kan gi plikt", number: true, value: r => r.regulations_with_duty_candidates, cell: withShare("regulations_with_duty_candidates", "regulations") } : null,
      duties ? { head: "Paragrafer i forskrift", number: true, value: r => r.regulation_duty_candidates } : null,
    ].filter(Boolean), body.data, { id: "departement", label: "Avgrens på navn", hint: "f.eks. helse", empty: "Ingen departementer passer med det du har skrevet." }), duties || pages ? reviewIt() : null));
  foot(body);
}
// A document's sections on the second list of possible duties (/v1/more-duties). They are counted beside the first list, never in it.
const laterFound = d => d.more_duties ? d.more_duties.found : 0;
const laterBy = rows => whoFound(rows.some(d => d.more_duties.found_by_a_model), rows.some(d => d.more_duties.found_by_words));
function ministryDutyCell(d) {
  const first = d.duty_candidates, later = laterFound(d);
  if (!first && !later) return "ingen funnet";
  return link("duties-doc/" + enc(d.id), later ? number(first) + " på den første listen, " + number(later) + " funnet senere" : number(first) + (first === 1 ? " paragraf" : " paragrafer"));
}
// How many of the ministry's documents have sections on the second list only: without this the counts before it read as all there is.
function ministryLater(documents) {
  const only = documents.filter(d => !d.duty_candidates && laterFound(d));
  if (!only.length) return null;
  const of = (kind, one, many) => { const n = only.filter(d => (d.kind === "law") === (kind === "law")).length; return n ? number(n) + (n === 1 ? one : many) : null; };
  return [" " + [of("law", " lov", " lover"), of("forskrift", " forskrift", " forskrifter")].filter(Boolean).join(" og ") + " til har bare paragrafer på den andre listen, funnet senere av " + laterBy(only) + ". ",
    only.some(d => d.more_duties.found_by_a_model) ? [el("span", { class: "tag draft merke-ki" }, "Funnet av KI"), " "] : null, notReviewed()];
}
const ministryAsks = (m, name) => m.own_page && m.documents.some(d => d.duty_candidates || laterFound(d))
  ? el("p", { class: "go" }, link("arbeidsbenk/departement/" + enc(name) + "/kommunekrav", "Se hvilke krav til kommunene som kan bli enklere")) : null;
// The laws and regulations of one ministry, under everything else on its page (ministry.js).
function ministryLaws(m, name) {
  const duties = m.law_duty_candidates !== null, later = m.documents.filter(laterFound);
  const table = (kind, head, id) => {
    // Most on the first list first; then those found only on the second list, before those with none (issue #1227). The table keeps this order among equals.
    const rows = m.documents.filter(d => d.kind === kind).sort((a, b) => (b.duty_candidates || 0) - (a.duty_candidates || 0) || !!laterFound(b) - !!laterFound(a));
    return rows.length ? el("details", {}, el("summary", {}, (kind === "law" ? "Lover" : "Sentrale forskrifter") + " (" + number(rows.length) + ")"),
      dataTable((kind === "law" ? "Lover" : "Sentrale forskrifter") + " der Lovdata oppgir " + name + "." + (duties ? " De med flest paragrafer " + (later.length ? "på den første listen over mulige plikter for" : "som kan legge en plikt på") + " kommunen eller fylkeskommunen, står først. " + (rows.some(d => !d.duty_candidates && laterFound(d)) ? "Etter dem kommer de som bare har paragrafer funnet senere. " : "")
        + (later.length ? "«Funnet senere» er paragrafer funnet av " + laterBy(later) + ". De er ikke med i det første tallet. " : "") + "Paragrafene er ikke validert." : ""), [
        { head, value: d => docName(d.title, d.short_title), cell: d => [link("document/" + enc(d.id), docName(d.title, d.short_title)), " ", inForceTag(d.in_force_state, d.in_force_next, d.kind, d.in_force_decree)] },
        duties ? { head: "Kan gi plikt", number: true, value: d => d.duty_candidates, cell: ministryDutyCell } : null,
        rows.some(d => d.ministries.length > 1) ? { head: "Også under", value: d => d.ministries.filter(x => x !== name).join(", ") } : null,
      ].filter(Boolean), rows, { id, label: "Avgrens på navn", hint: "et ord i navnet", empty: "Ingen passer med det du har skrevet." })) : null; };
  return [el("p", {}, number(m.laws) + (m.laws === 1 ? " lov" : " lover") + " og " + number(m.regulations) + (m.regulations === 1 ? " sentral forskrift" : " sentrale forskrifter") + ". " + REGULATIONS_HOLD,
    duties ? [" " + number(m.laws_with_duty_candidates) + " av lovene og " + number(m.regulations_with_duty_candidates) + " av forskriftene har paragrafer " + (later.length ? "på den første listen over mulige plikter for" : "som kan legge en plikt på") + " kommunen eller fylkeskommunen. ", notReviewed(), ministryLater(m.documents)] : null),
    table("law", "Lov", "lover"), table("forskrift", "Forskrift", "forskrifter")];
}

// ---- the state's supervision of a kommune (issue #234): sections whose words name a kommune. A draft; no row is reviewed ----
// Only rows over a kommune are shown. The rows with general words mostly concern others, so they are counted here and never listed.
const POWER_WORDS = { supervision: ["Tilsyn", "Ordene kan gi et statlig organ tilsyn med kommunen eller fylkeskommunen. Der en paragraf viser til en rekke, som «§§ 9 til 16», kjenner dataene bare den første og den siste. Derfor står det «minst» når ikke alle pliktkandidatene i loven er med."],
  sanction: ["Sanksjoner", "Ordene kan gi et statlig organ rett til å gi kommunen eller fylkeskommunen pålegg om retting, mulkt eller gebyr."] };
function supervisionItem(r) {
  const duties = (r.duty_sections_referred_to || []).length;
  return el("li", {}, link("section/" + enc(r.section_id), docName(r.document_title, r.document_short_title) + " " + sectionLabel(r.section_number, r.section_title)), " ",
    inForceTag(r.in_force_state, r.in_force_next, kindOfId(r.document_id), r.in_force_decree), r.chapter_30_applies ? el("span", { class: "tag" }, "nevner kapittel 30 i kommuneloven") : null,
    el("ul", {}, r.statements.map(st => el("li", { class: "soft" }, "«" + st.sentence + "»"))),
    duties ? el("div", { class: "soft" }, "Paragrafen viser til " + (duties < r.duty_candidates_in_law ? "minst " + number(duties) + " av " + number(r.duty_candidates_in_law) + " pliktkandidater" : duties === 1 ? "den ene pliktkandidaten" : "alle " + number(duties) + " pliktkandidatene") + " i loven (ikke validert). ", link("duties-doc/" + enc(r.document_id), "Se kandidatene")) : null);
}
function supervisionLists(rows) {
  return el("div", {}, Object.entries(POWER_WORDS).map(([power, [heading, words]]) => {
    const mine = rows.filter(r => r.over === "kommune" && r.power === power);
    return mine.length ? el("section", { class: "group" }, el("h2", { class: "small" }, heading + " (" + number(mine.length) + ") ", notReviewed()), el("p", { class: "soft" }, words), el("ul", { class: "list" }, mine.map(supervisionItem))) : null;
  }));
}
// What the program misses, in plain words and before the list. The figures are those of api.SUPERVISION_MEASURED; a test holds them together.
function supervisionMisses(general) {
  return el("section", { class: "group" }, el("h2", { class: "small" }, "Listen er ikke fullstendig"),
    el("p", {}, el("strong", {}, "Programmet overser flere paragrafer enn det finner. "), "Mange lover sier bare at noen skal føre tilsyn med at loven følges, uten å nevne kommunen. Slike regler kan også gjelde en kommune, for eksempel som arbeidsgiver eller eier av et bygg. Etter en prøve anslår vi at omtrent 300 slike paragrafer ikke er funnet (usikkerhet omtrent 130 til 720)."),
    el("p", {}, "Programmet har også merket " + number(general) + " treff med slike generelle ord. De står ikke i listen under, fordi mange av dem gjelder andre: To KI-økter leste 50 av dem hver for seg, og fant at 22 og 26 kunne gjelde en kommune. De ligger i de åpne dataene, merket for seg."),
    el("p", {}, "Forskrifter og klageordninger er ikke lest. At en lov ikke står her, betyr ikke at staten ikke kan føre tilsyn etter den."));
}
// The API's caveats are about all its rows, also those with general words, and name laws that are not on this page. The page has its own;
// the last of the API's, on what current law the data holds, is true of both. When a row here has a decree, the API's caveat on
// decrees comes after that one, and is kept too (issue #425).
function supervisionCaveats(body) {
  const kept = (body.data || []).some(r => r.in_force_decree) ? -2 : -1;
  return caveats({ caveats_nb: [
    "En rad er en paragraf i en lov der et program har funnet ord som kan gi et statlig organ tilsyn eller en sanksjon (pålegg om retting, mulkt eller overtredelsesgebyr) som en kommune kan møte. Alle radene på denne siden nevner en kommune eller fylkeskommune, eller sier at kapittel 30 i kommuneloven gjelder. Programmet leser ordene og ikke noe annet.",
    "Ingen rad er validert, og ingen jurist har vurdert en eneste paragraf.",
    "Målt 22. desember 2026, for versjon 1 av programmet: To KI-økter leste de 26 paragrafene som da nevnte en kommune, hver for seg, og fant at myndigheten stemte i alle 26. Den ene økten hadde skrevet programmet og sett de fleste på forhånd; for den er dette ikke en prøve på ukjente paragrafer. At radene stemmer, viser ikke at listen er fullstendig.",
    ...body.caveats_nb.slice(kept)],
    // The short forms of the page's own three (issue #415), and the API's own for what is kept. The box shows the first two.
    caveats_nb_short: Array.isArray(body.caveats_nb_short) && body.caveats_nb_short.length === body.caveats_nb.length ? ["Et program har lett etter ord som kan gi staten tilsyn med, eller sanksjoner mot, en kommune.", "Ingen rad er validert, og ingen jurist har vurdert paragrafene.",
      "At radene stemmer, viser ikke at listen er fullstendig.", ...body.caveats_nb_short.slice(kept)] : undefined });
}
async function supervisionView() {
  const movedOn = pageWatch();
  const [body, general] = await Promise.all([api("/supervision-powers", { over: "kommune", limit: 200 }), api("/supervision-powers", { over: "law", limit: 1 })]);
  if (movedOn()) return;
  const sections = new Set(body.data.map(r => r.section_id)).size;
  visit("Statlig tilsyn (utkast)");
  show(trailBar(), el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast"), notReviewed()),
    el("p", { class: "overline" }, "Mulig statlig tilsyn med kommuner"), el("h1", { class: "small" }, "Paragrafer som kan gi staten tilsyn med kommunen, eller en sanksjon mot den"),
    el("p", { class: "lead" }, number(sections) + " paragrafer i " + number(body.page.laws) + " lover er funnet av et program som leter etter ord om tilsyn, pålegg, mulkt og gebyr der en kommune eller fylkeskommune er nevnt. Ingen av dem er validert av en person."),
    supervisionMisses(general.page.rows), reviewIt(), supervisionLists(body.data), supervisionCaveats(body),
    el("p", {}, link("duties", "Se paragrafer som kan legge en plikt på kommunen")));
  foot(body);
}

// ---- reporting duties on kommuner: the register's own (KOR), and sections of law found by this project's program (issues #235, #429) ----
const KOR_COMES = { periodic: "fast", event: "ved en hendelse", application: "ved en søknad" };
const KOR_ON = { KOMM: "kommuner", FYLK: "fylkeskommuner", KF: "kommunale foretak", FKF: "fylkeskommunale foretak" };
const korOn = r => Object.keys(KOR_ON).filter(k => r.organisation_forms[k]);
const korMinutes = r => r.minutes_electronic || r.minutes_paper || null;   // 0 can mean that no time is stated
const korTime = r => [r.minutes_electronic ? minutesWords(r.minutes_electronic) + (r.minutes_paper ? " elektronisk" : "") : "", r.minutes_paper ? minutesWords(r.minutes_paper) + " på papir" : ""].filter(Boolean).join(", ") || "ikke oppgitt";
const korOften = r => r.times_per_year ? timesWords(r.times_per_year) : r.how_it_comes.map(h => KOR_COMES[h] || h).join(", ") || "ikke oppgitt";
const korBases = r => [...new Set(r.legal_basis.map(b => b.to_document_title ? docName(b.to_document_title, b.to_document_short_title) : b.title_as_written).filter(Boolean))].join("; ");
function korList(heading, body) {   // the duties that state a section or a document, on its own page
  return el("section", { class: "group", id: "liste-kor", tabindex: "-1", "aria-label": heading }, el("h3", {}, heading + " (" + number(body.data.length) + (body.page && body.page.next_after ? "+" : "") + ")"),
    el("p", { class: "soft" }, "Fra Kommunalt rapporteringsregister (KOR). Registeret oppgir selv hjemmelen. ", link("reporting", "Se alle rapporteringspliktene"), "."),
    el("ul", { class: "list" }, body.data.map(r => el("li", {}, link("kor-duty/" + enc(r.id), r.title), el("div", { class: "soft" }, [r.owner_name, korTime(r) === "ikke oppgitt" ? "" : korTime(r) + " per innsending", korOften(r)].filter(Boolean).join(" · "))))), caveats(body));
}
const ASKS_FOR = { report: "rapport, data eller melding", document: "dokumentasjon", register: "register" };
const RECIPIENT = { state: "staten", own_council: "eget kommunestyre eller fylkesting" };
const asksWords = r => r.asks_for.map(a => ASKS_FOR[a] || a).join(", ");
const recipientWords = r => [...new Set(r.statements.map(s => s.recipient_as_written).filter(Boolean))].join(", ") || r.recipients.map(a => RECIPIENT[a] || a).join(", ");
const reportingSentences = r => el("ul", { class: "plain" }, [...new Set(r.statements.map(s => s.sentence))].map(s => el("li", {}, "«" + s + "»")));
function reportingOnSection(body) {
  return el("section", { class: "group", id: "liste-rapportering", tabindex: "-1", "aria-label": "Kan kreve rapportering" }, el("h3", {}, "Kan kreve at kommunen rapporterer eller dokumenterer ", notReviewed()),
    body.data.map(r => [el("p", {}, "Ber om: " + asksWords(r) + (recipientWords(r) ? ". Mottaker, slik teksten sier det: " + recipientWords(r) : "") + "."), reportingSentences(r)]), el("p", {}, link("reporting", "Se alle paragrafene")), caveats(body));
}
async function reportingView() {
  const movedOn = pageWatch();
  const [kor, drafts] = await Promise.all([everyRow("/kor-duties").catch(notThere), everyRow("/reporting-duties").catch(notThere)]);
  if (movedOn()) return;
  if (!kor && !drafts) throw new Error("Dette bygget har ingen rapporteringsplikter");
  visit("Rapportering fra kommunen");
  const choice = (id, label, values, words) => { const s = el("select", { id }, el("option", { value: "" }, "Alle"), values.map(v => el("option", { value: v }, words ? words[v] : v))); return [s, el("label", { for: id }, label, s)]; };
  const sorted = list => [...new Set(list.filter(Boolean))].sort((a, b) => a.localeCompare(b, "nb"));
  const registered = () => {
    const rows = kor.data, [body, bodyLabel] = choice("kor-etat", "Etat", sorted(rows.map(r => r.owner_name))), [area, areaLabel] = choice("kor-omrade", "Område", sorted(rows.flatMap(r => r.areas)));
    const [who, whoLabel] = choice("kor-hvem", "Gjelder", Object.keys(KOR_ON).filter(k => rows.some(r => r.organisation_forms[k])), KOR_ON);
    const table = dataTable("Rapporteringspliktene i Kommunalt rapporteringsregister. Velg en overskrift for å sortere.", [
      { head: "Plikt", value: r => r.title, cell: r => link("kor-duty/" + enc(r.id), r.title) }, { head: "Etat", value: r => r.owner_name }, { head: "Område", value: r => r.areas.join(", ") },
      { head: "Tid per innsending", number: true, value: korMinutes, cell: korTime }, { head: "Ganger i året", number: true, value: r => r.times_per_year, cell: korOften }, { head: "Frist", value: r => r.deadlines.join(" "), cell: r => r.deadlines.map(dayMonth).join(", ") }, { head: "Oppgitt hjemmel", value: korBases }],
      rows, { id: "kor", label: "Avgrens på plikt eller lov", hint: "f.eks. barnevern", extra: [bodyLabel, areaLabel, whoLabel],
        keep: r => (!body.value || r.owner_name === body.value) && (!area.value || r.areas.includes(area.value)) && (!who.value || r.organisation_forms[who.value] > 0) });
    for (const s of [body, area, who]) s.addEventListener("change", table.redraw);
    const noSection = rows.filter(r => !r.legal_basis.some(b => b.to_kind === "section")).length;
    return el("section", { class: "group", id: "kor" }, el("h2", { class: "small" }, "Pliktene staten har registrert"),
      el("ul", { class: "stats", "aria-label": "Tall for rapporteringspliktene" }, figureTile("Rapporteringsplikter", number(rows.length), "fra " + number(new Set(rows.map(r => r.owner_name)).size) + " statlige organer"),
        figureTile("Gjelder kommuner", number(rows.filter(r => r.organisation_forms.KOMM).length), number(rows.filter(r => r.organisation_forms.FYLK).length) + " gjelder fylkeskommuner"),
        figureTile("Uten paragraf vi kan slå opp", number(noSection), "hjemmelen er en hel lov, eller noe vi ikke har")),
      table, caveats(kor));
  };
  const found = () => {
    const rows = drafts.data, [asks, asksLabel] = choice("rapp-hva", "Ber om", Object.keys(ASKS_FOR), ASKS_FOR), [to, toLabel] = choice("rapp-til", "Mottaker", Object.keys(RECIPIENT), RECIPIENT);
    const table = dataTable("Paragrafer der et program har funnet ord om å rapportere, dokumentere eller føre register. Velg en overskrift for å sortere.", [
      { head: "Paragraf", value: r => docName(r.document_title, r.document_short_title) + " " + sectionHead(r.section_number), cell: r => [link("section/" + enc(r.section_id), sectionLabel(r.section_number, r.section_title)), el("div", { class: "soft" }, docName(r.document_title, r.document_short_title))] },
      { head: "Ber om", value: asksWords }, { head: "Mottaker, slik teksten sier det", value: recipientWords }, { head: "Setningen", value: r => r.statements.map(s => s.sentence).join(" "), cell: reportingSentences }],
      rows, { id: "rapp", label: "Avgrens på lov eller ord", hint: "f.eks. statsforvalteren", extra: [asksLabel, toLabel], keep: r => (!asks.value || r.asks_for.includes(asks.value)) && (!to.value || r.recipients.includes(to.value)) });
    for (const s of [asks, to]) s.addEventListener("change", table.redraw);
    return el("section", { class: "group", id: "rapp" }, el("h2", { class: "small" }, "Paragrafer som kan kreve rapportering ", notReviewed()),
      el("p", {}, number(rows.length) + " paragrafer i " + number(new Set(rows.map(r => r.document_id)).size) + " lover og forskrifter er funnet av et program. Ingen person har validert dem, og listen mangler mye."), reviewIt(), table, caveats(drafts));
  };
  show(trailBar(), el("p", { class: "overline" }, "Kommunen og staten"), el("h1", { class: "small" }, "Hva kommunen skal rapportere"),
    el("p", { class: "lead" }, "Først det staten selv har registrert at kommuner og fylkeskommuner skal sende inn, med tid og hyppighet. Så paragrafene der loven ser ut til å kreve det."), kor ? registered() : null, drafts ? found() : null);
  foot(...[kor, drafts].filter(Boolean));
}
async function korDutyView(id) {
  const movedOn = pageWatch();
  const body = await everyRow("/kor-duties"), r = body.data.find(d => d.id === id);
  if (movedOn()) return;
  if (!r) throw new Error("Ingen rapporteringsplikt har id " + id + " i dette bygget");
  visit(short(r.title, 26));
  const line = (name, ...what) => [el("dt", {}, name), el("dd", {}, ...what)], on = korOn(r), marked = r.legal_basis.filter(b => b.on_the_reporting_list).length;
  show(trailBar(), el("p", {}, el("span", { class: "tag strong" }, "Rapporteringsplikt"), r.number ? el("span", { class: "tag" }, r.number) : null), el("h1", { class: "small" }, r.title), el("p", { class: "soft" }, r.owner_name || "Organet er ikke oppgitt"),
    r.purpose ? el("p", {}, r.purpose) : null, formPage(r, IN_KOR),
    el("h2", { class: "small" }, "Hva som skal rapporteres"), el("dl", { class: "facts" }, line("Tid per innsending", korTime(r), el("span", { class: "soft" }, " etter registerets anslag")), line("Hvor ofte", korOften(r), r.timing_as_written ? [el("br"), asWritten(r.timing_as_written)] : null),
      r.deadlines.length ? line(r.deadlines.length > 1 ? "Frister" : "Frist", r.deadlines.map(dayMonth).join(", ")) : null,
      r.asks_for.length || r.asks_for_as_written ? line("Spør om", r.asks_for.join(", "), r.asks_for.length && r.asks_for_as_written ? el("br") : null, r.asks_for_as_written ? asWritten(r.asks_for_as_written) : null) : null,
      r.attachments_as_written ? line("Krever vedlagt", asWritten(r.attachments_as_written)) : null, r.reuses.length ? line("Datakilder registeret oppgir", r.reuses.join(", ")) : null, r.medium ? line("Sendes inn", r.medium) : null,
      on.length ? line("Gjelder", on.map(k => number(r.organisation_forms[k]) + " " + KOR_ON[k]).join(", "), r.audience_note ? [el("br"), asWritten(r.audience_note)] : null) : null, r.areas.length ? line("Område", r.areas.join(", ")) : null,
      r.submissions_per_year ? line("Innsendinger i året", number(r.submissions_per_year), el("span", { class: "soft" }, " slik organet har skrevet det; kan gjelde hele landet eller én kommune")) : null,
      r.other_basis.length ? line("Annet grunnlag", r.other_basis.join("; ")) : null, r.approved_on ? line("Sist godkjent i registeret", day(r.approved_on)) : null),
    el("h2", { class: "small" }, "Lovhjemler registeret oppgir (" + number(r.legal_bases) + ")"), el("ul", { class: "list" }, r.legal_basis.map(basisItem)),
    marked ? el("p", { class: "soft" }, number(marked) + " av hjemlene står også på prosjektets egen liste over paragrafer som kan kreve rapportering. ", notReviewed()) : null, el("p", {}, link("reporting", "Se alle rapporteringspliktene")), caveats(body));
  foot(body);
}

// ---- counts for screening (value case 11): what hangs on a law or a section. Counts only; nothing is a proposal ---
const COUNTS = { regulations_under: "Forskrifter med hjemmel her", referring_documents: "Dokumenter som viser hit", acts_in_notes: "Endringslover i notene", forms: "Skjemaer", duty_candidates: "Pliktkandidater (ikke validert)" };
const countLine = r => Object.entries(COUNTS).filter(([key]) => r[key] !== null && r[key] !== undefined)
  .map(([key, label]) => el("span", { class: "tag" }, label + ": " + number(r[key])));
function countChoice(base, by, withForms, withDuties) {
  return el("p", { role: "group", "aria-label": "Velg hva listen ordnes etter" }, "Ordne etter: ",
    Object.entries(COUNTS).filter(([key]) => (withForms || key !== "forms") && (withDuties || key !== "duty_candidates")).map(([key, label]) =>
      key === by ? el("strong", { class: "tag strong", "aria-current": "true" }, label) : el("a", { class: "tag", href: "#" + base + "/" + key }, label)));
}
async function screeningView(by, kind) {
  const movedOn = pageWatch();
  by = COUNTS[by] ? by : "regulations_under";
  const list = el("ol", { class: "list" }), wrap = el("div", {}, list);
  const load = async (after, button) => {
    const body = await api("/screening", { by, limit: 50, after, ...(kind ? { kind } : {}) });
    list.append(...body.data.map(r => el("li", {}, el("span", { class: "tag" }, KIND[r.kind] || r.kind), link("screening-doc/" + enc(r.document_id) + "/" + by, docName(r.title, r.short_title)),
      el("div", {}, countLine(r)), el("div", { class: "soft" }, number(r.sections) + " paragrafer, " + number(r.sections_with_a_count) + " av dem med minst én telling"))));
    if (button) button.remove();
    const next = more(body, load); if (next) wrap.append(next);
    return body;
  };
  const body = await load(null, null);
  if (movedOn()) return;
  const withForms = body.data.some(r => r.forms !== null && r.forms !== undefined) || body.provenance.some(p => p.input === "forms");
  visit("Hva henger det mest på");
  show(trailBar(), el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast")),
    el("p", { class: "overline" }, "Første steg mot forenkling"), el("h1", { class: "small" }, "Hva henger det mest på?"),
    el("p", { class: "lead" }, "Lover og forskrifter ordnet etter én telling om gangen, størst først. Tallene sier hvor mye som er knyttet til et dokument, ikke at det bør endres."),
    el("p", { class: "soft" }, "En forskrift med hjemmel i et dokument er også et dokument som viser til det. Det første tallet er derfor en del av det andre; de to kan ikke legges sammen."),
    countChoice(kind ? "screening-" + kind : "screening", by, withForms, body.provenance.some(p => p.input === "kommune_duties")),
    el("p", {}, "Vis: ", kind ? link("screening/" + by, "alle") : el("strong", {}, "alle"), " · ", kind === "law" ? el("strong", {}, "bare lover") : el("a", { href: "#screening-law/" + by }, "bare lover"),
      " · ", kind === "forskrift" ? el("strong", {}, "bare forskrifter") : el("a", { href: "#screening-forskrift/" + by }, "bare forskrifter")),
    caveats(body), wrap);
  foot(body);
}
async function screeningDocument(id, by) {
  const movedOn = pageWatch();
  by = COUNTS[by] ? by : "regulations_under";
  const [doc, body] = await Promise.all([api("/documents/" + enc(id)), all("/documents/" + enc(id) + "/screening", { by })]);
  if (movedOn()) return;
  const d = doc.data, withForms = body.data.some(r => r.forms !== null && r.forms !== undefined);
  visit(short(docName(d.title, d.short_title), 26) + " · tellinger");
  show(trailBar(), el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast")),
    el("p", { class: "overline" }, "Tellinger per paragraf"), el("h1", { class: "small" }, docName(d.title, d.short_title)),
    el("p", { class: "lead" }, number(body.data.length) + " av " + number(d.sections) + " paragrafer har minst én telling. Paragrafer uten noen telling står ikke i listen."),
    el("p", { class: "soft" }, "En forskrift med hjemmel i en paragraf er også et dokument som viser til den. Det første tallet er derfor en del av det andre; de to kan ikke legges sammen."),
    el("p", {}, link("document/" + enc(id), "Åpne dokumentet"), " · ", link("screening/" + by, "Tilbake til alle dokumenter")), atLovdata(d),
    countChoice("screening-doc/" + enc(id), by, withForms, body.provenance.some(p => p.input === "kommune_duties")),
    caveats(body),
    el("ol", { class: "list" }, body.data.map(r => el("li", {}, link("section/" + enc(r.section_id), sectionLabel(r.number, r.title)), el("div", {}, countLine(r))))),
    body.cut ? el("p", { class: "soft" }, "Listen er kuttet ved " + number(body.data.length) + " paragrafer.") : null);
  foot(body);
}


// ---- a directorate's comments to a section (issue #243) ---------------------------------------------------------
// The comment is the directorate's own words. It is set as text, whole: never shortened or rewritten. A long one is
// folded, and the fold says how long it is. The page says where it stands that it is the directorate's reading.
const LONG_COMMENT = 1500;
const fetchedOn = p => p.retrieved_at ? " Hentet fra utgiveren " + day(p.retrieved_at) + "." : "";
// Whether a row has the publisher's own words: a comment, a quote or a court's summary.
const showsWords = r => r.comment || r.quote || r.summary || r.remark;
// The sources of a block, each with its licence. Where the block shows their words, the ground for that comes after them, once.
function commentLicence(body, withDay = true) {
  const grounds = body.data.some(showsWords) ? [...new Set(body.provenance.map(p => REUSE_GROUNDS[p.reuse_basis]).filter(Boolean))] : [];
  const sources = [...new Set(body.provenance.map(p => p.attribution.replace(/\.$/, "") + "." + (statesNone(p) ? "" : " Lisens: " + (p.licence_verified ? (p.licence || "ikke oppgitt") + " (bekreftet)."
    : (p.licence || "ikke oppgitt").replace(/\s*\(.*\)$/, "") + " (" + licenceNote(p.licence) + ").")) + (withDay ? fetchedOn(p) : "")))];
  return [...sources, ...grounds.map(g => "Teksten er gjengitt fordi " + g + "."), grounds.length ? OUR_READING : null].filter(Boolean).join(" ");
}
// The text over a block, and then its sources. Where the block shows the publisher's words, the sources are folded with the reason
// they can be shown: the lines under the heading stay short, and the footer has the same in full. The day the text was fetched is
// not folded: a copy can be weeks old, and the date by each quote is the publisher's own and not that day.
function fetchedDays(body) {
  const from = body.provenance.filter(p => p.retrieved_at), days = [...new Set(from.map(p => day(p.retrieved_at)))];
  const at = from.every(p => p.source === "kudos") ? "Kudos" : "utgiveren";   // Kudos is where the bills were read, and not who publishes them
  return days.length < 2 ? days.map(d => "Hentet fra " + at + " " + d + ".").join("")
    : "Hentet fra utgiveren: " + [...new Set(from.map(p => p.attribution.replace(/^Kilde: /, "") + " " + day(p.retrieved_at)))].join(", ") + ".";
}
function introOf(body, ...words) {
  const shown = body.data.some(showsWords);
  return [el("p", { class: "soft" }, words, shown ? fetchedDays(body) : commentLicence(body)),
    shown ? el("details", { class: "more" }, el("summary", {}, "Kilde, og hvorfor vi kan gjengi teksten"), el("p", { class: "soft" }, commentLicence(body, false))) : null];
}
// The passage that names the section, in the body's own words, with the body's name, the date and the way to it (issue #456). It is
// set as text and never changed. A part of a longer text has "…" at both ends and is called an extract, so it is not read as the whole.
function quoteOf(r) {
  const when = r.last_changed || r.published;
  return el("blockquote", { class: "quote", cite: r.quote_url }, el("p", {}, r.quote_cut ? "… " : null, r.quote, r.quote_cut ? " …" : null),
    el("p", { class: "soft" }, r.quote_cut ? "Utdrag. " : null, outside(r.quote_url, r.issuer + ", " + (when ? day(when) : "uten dato"))));
}
const issuersOf = rows => [...new Set(rows.map(r => r.issuer))].map(i => i + "s").join(" og ");
// The answer with some of its rows, and only the sources those rows were read from.
const someOf = (body, rows) => ({ ...body, data: rows, provenance: body.provenance.filter(p => rows.some(r => r.input === p.input)) });
const STATEMENT_INPUTS = ["nav_statements", "bufdir_statements"];
const isStatement = r => STATEMENT_INPUTS.includes(r.input);   // a public body's answer to a question about the law: short, and many to a section
const isCircular = r => r.link_basis === "names_the_section";   // a ministry's circular that is issued under this one section
const isComment = r => r.comment_characters > 0 && !isCircular(r);   // the other rows are documents that name the section (issue #152)
function commentsBlock(body) {
  const comments = body.data.filter(isComment), statements = body.data.filter(isStatement), circulars = body.data.filter(isCircular), documents = body.data.filter(r => !isComment(r) && !isStatement(r) && !isCircular(r));
  return el("div", {}, circulars.length ? circularsBlock(someOf(body, circulars)) : null, comments.length ? commentsOnly(someOf(body, comments)) : null, documents.length ? guidanceBlock(someOf(body, documents)) : null,
    statements.length ? statementsBlock(someOf(body, statements)) : null, caveats(body));
}
// The rates a circular sets, one to a line in its own text ("Einslege: kr 8500 (kr 8300)"): shown first, since they are what most readers come for.
const ratesIn = words => words.split("\n").map(line => /^(.{3,60}): (kr [\d \u00a0]+)( \(kr [\d \u00a0]+\))?$/.exec(line)).filter(Boolean);
function circularsBlock(body) {
  return el("section", { class: "group", id: "liste-departementsrundskriv", tabindex: "-1", "aria-label": "Departementets rundskriv om paragrafen" },
    el("h3", {}, "Departementets rundskriv om paragrafen"),
    introOf(body, "Teksten er departementets egne ord, ikke lovens og ikke våre. Mottakere og underskrift er utelatt. "),
    body.data.map(r => { const rates = ratesIn(r.comment);
      return el("article", { class: "comment" }, el("p", {}, outside(r.page_url, r.rundskriv_title), " · " + r.issuer + " · " + day(r.last_changed)),
        rates.length ? el("div", { class: "figures-wrap", tabindex: "0", role: "region", "aria-label": "Satsene i rundskrivet" }, el("table", { class: "figures" },
          el("caption", {}, r.heading),
          el("tbody", {}, rates.map(([, who, now, before]) => el("tr", {}, el("th", { scope: "row" }, who), el("td", {}, el("strong", {}, now), before || "")))))) : null,
        el("details", { class: "lawtext" }, el("summary", {}, "Vis hele rundskrivet (" + number(r.comment.length) + " tegn)"), el("div", { class: "text" }, r.comment))); }));
}
function commentsOnly(body) {
  const rows = body.data;
  return el("section", { class: "group", id: "liste-kommentar", tabindex: "-1", "aria-label": issuersOf(rows) + " kommentar" },
    el("h3", {}, issuersOf(rows) + (rows.length > 1 ? " kommentarer " : " kommentar "), el("span", { class: "tag draft" }, "Direktoratets tolkning")),
    introOf(body, "Teksten under er direktoratets egen tolkning av paragrafen, med direktoratets egne ord, uendret og uforkortet. ",
      "Den er ikke lovens tekst og ikke dette prosjektets syn. "),
    rows.map(c => el("article", { class: "comment" },
      el("p", {}, "Fra rundskrivet ", outside(c.page_url, c.rundskriv_title || c.rundskriv), c.chapter_heading ? ", " + c.chapter_heading : null, " · ",
        c.last_changed ? "Siste faglige endring " + day(c.last_changed) : "Siste faglige endring er ikke oppgitt", " · ",
        outside(c.section_url, "Les kommentaren hos " + c.issuer)),
      c.comment.length > LONG_COMMENT
        ? el("details", { class: "lawtext" }, el("summary", {}, "Vis hele kommentaren (" + number(c.comment.length) + " tegn)"), el("div", { class: "text" }, c.comment))
        : el("div", { class: "text" }, c.comment))));
}
// Pages on a publisher's list that this build could not read (api.comments_not_read). Where rows are shown this stands among
// the caveats. Where none are, one of those pages may be why, and nothing in the data says for which section: so it is said on all.
const saysNotRead = line => line.includes("kunne ikke leses da dataene ble hentet");
function notReadBlock(body, what) {
  const lines = body ? (body.caveats_nb || []).filter(saysNotRead) : [];
  return lines.length ? el("section", { class: "group", id: "liste-ikke-lest", tabindex: "-1", "aria-label": "Rundskriv og veiledere som ikke er lest" },
    el("h3", {}, "Rundskriv og veiledere"),
    el("p", { class: "soft" }, "Vi har ikke funnet noen henvisning til " + what + " i dokumentene som er lest. Ikke alle sidene kunne leses:"),
    el("div", { class: "note", role: "note" }, el("ul", {}, lines.map(line => el("li", {}, line))))) : null;
}
// The rundskriv and veiledere that name the section: one entry for each document, with the pages of it that do. The kind of
// document, its date and its status are the publisher's words. Whether it is binding is said only in the document's own words.
function documentsIn(rows) {
  const byDocument = new Map();
  for (const r of rows) { if (!byDocument.has(r.document_url)) byDocument.set(r.document_url, []); byDocument.get(r.document_url).push(r); }
  return [...byDocument.values()];
}
function guidanceBlock(body) {
  const documents = documentsIn(body.data), found = body.data.some(r => r.link_basis === "cited_in_text");
  return el("section", { class: "group", id: "liste-veiledning", tabindex: "-1", "aria-label": "Rundskriv og veiledere som nevner paragrafen" },
    el("h3", {}, "Rundskriv og veiledere som nevner paragrafen (" + number(documents.length) + ") ", found ? notReviewed() : null),
    introOf(body, body.data.some(r => r.quote) ? "Sitatene er utgiverens egne ord, ikke lovens og ikke våre. " : "Dokumentene er utgiverens egne, og teksten står bare hos utgiveren. ",
      found ? "Et program har funnet henvisningene i teksten; ingen har kontrollert dem. " : "", "Et dokument kan handle om paragrafen uten å stå her. "),
    documents.map(pages => {
      const first = pages[0];
      return el("article", { class: "comment" },
        el("p", {}, outside(first.document_url, first.rundskriv_title), " · " + first.issuer + (first.document_kind ? " · utgiveren kaller det «" + first.document_kind + "»" : "") + (first.publisher_status ? " · utgiveren oppgir status «" + first.publisher_status + "»" : "")),
        first.publisher_notice ? el("p", {}, first.issuer + " skriver øverst på siden, om dokumentet er oppdatert: ", first.publisher_notice.split("\n").map((line, i) => [i ? " " : "", el("q", {}, line)]), " (lest " + day(first.publisher_notice_read) + ")") : null,
        el("ul", { class: "list" }, pages.map(r => el("li", {}, outside(r.section_url, r.chapter_heading || r.heading),
          " · " + (r.link_basis === "publisher_link" ? "utgiveren lenker til paragrafen" : "nevner «" + r.cited_as + "»"), r.last_changed ? " · sist endret " + day(r.last_changed) : r.published ? " · datert " + day(r.published) : " · uten dato",
          r.section_changed_since ? el("div", { class: "soft" }, "Paragrafen er endret etter det (" + day(r.section_changed_since) + "). Siden kan gjelde den gamle ordlyden.") : null,
          r.quote ? quoteOf(r) : null))),
        el("p", { class: "soft" }, first.binding_words ? ["Om det er bindende, sier dokumentet selv: ", el("q", {}, first.binding_words)]
          : "Vi fant ingen setning der dokumentet selv sier om det er bindende."));
    }));
}
// What the circulars that are read ask of a kommune under the section (issue #152). They are not duties in law and stand apart from those.
// Three voices, each named where it speaks: the document's own words, the law's own words, and AI's sentence about the two.
const STANDS = [
  ["circular", "KI fant ikke i loven", "Kravet står i dokumentet. KI fant det ikke i lovene den lette i. Det kan stå i en annen lov."],
  ["sharper", "Går lenger enn lovens ord, ifølge KI", "Loven har en plikt eller en adgang på området, og dokumentet sier mer enn lovteksten: en frist, en gruppe, en fremgangsmåte, eller hva en generell plikt betyr i praksis."],
  ["models_differ", "KI-modellene er uenige", "To modeller leste kravet hver for seg og svarte ulikt på om det står i loven. Her trengs det et menneske."],
  ["elsewhere", "Bygger på en annen lov, ifølge KI", "Dokumentet viser selv til en annen lov eller forskrift."],
  ["law", "Står også i loven, ifølge KI", "Dokumentet gjentar eller forklarer det loven alt krever."]];
const READING = { circular: "ikke funnet i loven", sharper: "går lenger enn loven", elsewhere: "bygger på en annen lov", law: "står også i loven" };
const KS_ASKS = { remove: "KS-rapport foreslår at kravet fjernes", should_not_must: "KS-rapport foreslår «bør» i stedet for «skal»", name_the_basis: "KS-rapport vil at rundskrivet oppgir hjemmelen" };
const REQUIREMENTS_SHOWN = 3;
const requirementsWords = n => number(n) + " krav";
const modelName = of => of.model + " " + of.version;
const newestRead = rows => rows.map(r => r.read_on).sort().pop();
// Who read the requirements and when, beside them wherever they are shown (rule 4 in AGENTS.md).
const readByModels = rows => modelName(rows[0].generated_by) + " leste " + (new Set(rows.flatMap(r => r.circulars ? r.circulars.map(c => c.circular_id) : [r.circular_id])).size === 1 ? "dokumentet" : "dokumentene") + ", og " +
  modelName(rows[0].checked_by) + " vurderte hvert krav på nytt, sist " + day(newestRead(rows)) + ". ";
// The same answer with the circulars themselves as its sources, each with its own page, for the lines that name the sources.
function circularsOf(asked) {
  if (!asked || !asked.data.length) return null;
  const read = new Map(asked.data.flatMap(r => r.circulars || [r]).map(c => [c.circular_id, c]));
  return { ...asked, provenance: asked.provenance.flatMap(p => p.source !== "circulars_read" ? [p] : [...read.values()].map(c => ({ ...p, page: ["circulars_read", c.circular_number, c.publisher_url] }))) };
}
// A circular can be older than the law it explains: whether the law of today still says what it builds on, as the models read the two.
const lawToday = r => r.law_today === "changed" ? el("p", {}, el("span", { class: "tag strong" }, "Loven sier noe annet i dag, ifølge KI"), " " + r.law_today_why)
  : r.law_today === "models_differ" ? el("p", { class: "soft" }, "KI-modellene er uenige om loven fortsatt sier det rundskrivet bygger på. Den ene skriver: " + r.law_today_why) : null;
function requirementItem(r) {
  return el("article", { class: "comment" },
    el("p", {}, el("strong", {}, r.asks), " ", el("span", { class: "tag draft" }, "Skrevet av KI"), r.strength === "bør" ? el("span", { class: "tag" }, "anbefaling") : r.strength === "måles" ? el("span", { class: "tag" }, "måles i tilsyn") : null),
    el("p", {}, outside(r.read_from, r.circular_number + (r.edition_is === "older" ? " (utgaven fra " + r.edition.slice(0, 4) + ")" : "")), " sier: ", el("q", {}, r.quote), r.models_read_edition ? el("span", { class: "soft" }, " KI leste kravet i utgaven fra " + r.models_read_edition.slice(0, 4) + ".") : null),
    lawToday(r),
    r.law_quote ? el("p", {}, "Loven sier: ", el("q", {}, r.law_quote), " ", link("section/" + enc(r.law_section_id), sectionName(r.law_section_number) + (r.law_document_id === r.section_document_id ? "" : " i " + short(r.law_document_title, 40)))) : null,
    r.elsewhere ? el("p", { class: "soft" }, "Annen kilde, notert av KI: " + r.elsewhere) : null,
    r.stands_in === "models_differ" ? el("p", { class: "soft" }, "Første modell: " + READING[r.first_reading] + ". Andre modell: " + READING[r.second_reading] + ".") : null,
    r.later_reading ? el("p", { class: "soft" }, "Lest på nytt av " + modelName(r.later_reading.generated_by) + " " + day(r.later_reading.read_on) + ", mot mer av loven: " + READING[r.later_reading.stands_in] + ". Før det svarte første modell: " + READING[r.first_reading] + ", og andre modell: " + READING[r.second_reading] + ".") : null,
    r.difference ? el("p", { class: "soft" }, "KI om forskjellen: " + r.difference) : null,
    r.raised_by_ks ? el("p", {}, el("span", { class: "tag strong" }, "KS-rapport foreslår endring"), " ", outside(r.raised_by_ks.url, KS_ASKS[r.raised_by_ks.proposes] + " (punkt " + r.raised_by_ks.code + ")")) : null);
}
// One line for each document that was read: which edition, and that a newer one may be in force.
const EDITION = { older: "Dette er en eldre utgave enn den som gjelder. Kravene kan være endret.", publishers_own: "Lest hos utgiveren.", only_one_known: "Vi fant ingen senere utgave." };
// A page a person saved: what AI read in the saved file, and what it had read before that in an older edition, where a program then found the same words in the saved page.
function savedPage(rows) {
  const before = rows.filter(r => r.models_read_edition), after = rows.length - before.length;
  return ["Et menneske lagret nettsiden " + day(rows[0].saved_on) + ". ", after ? "KI leste " + requirementsWords(after) + " i den lagrede filen. " : null,
    before.length ? ["KI leste " + requirementsWords(before.length) + " i utgaven fra " + day(before[0].models_read_edition) + ", i ", outside(before[0].models_read_url, "en kopi på " + hostOf(before[0].models_read_url)), ". Et program fant de samme ordene i den lagrede filen."] : null];
}
const hostOf = url => url.split("/")[2].replace(/^www\./, "");
const documentsRead = rows => el("ul", { class: "list" }, [...new Map(rows.map(r => [r.circular_id, r])).values()].map(r => el("li", {}, outside(r.publisher_url, r.circular_number + " " + r.circular_title), " · " + r.issuer + " · utgaven fra " + day(r.edition) + ". ", r.edition_is === "saved_by_a_person" ? savedPage(rows.filter(o => o.circular_id === r.circular_id)) : EDITION[r.edition_is],
  r.edition_is === "publishers_own" || r.edition_is === "saved_by_a_person" ? null : [" Vi leste ", outside(r.read_from.split("#")[0], "en kopi på " + hostOf(r.read_from)), "."],
  el("div", { class: "soft" }, "Sammenlignet med " + r.held_against + "."))));
function requirementsBlock(body) {
  const rows = body.data, of = key => rows.filter(r => r.stands_in === key), more = of("sharper").length, none = of("circular").length, disputed = rows.filter(r => r.raised_by_ks).length, changed = rows.filter(r => r.law_today === "changed").length;
  return el("section", { class: "group", id: "liste-rundskrivkrav", tabindex: "-1", "aria-label": "Krav til kommunen som står i rundskriv" },
    el("h3", {}, "Krav til kommunen som står i rundskriv (" + number(rows.length) + ") ", notReviewed()),
    el("p", {}, el("span", { class: "tag draft" }, "KI-analyse"), " " + (more ? requirementsWords(more) + " går lenger enn lovens ord, ifølge KI. " : "") + (none ? requirementsWords(none) + " fant KI ikke i loven. " : "") +
      (of("law").length ? requirementsWords(of("law").length) + " står også i loven, ifølge KI. " : "") + (of("elsewhere").length ? requirementsWords(of("elsewhere").length) + " bygger ifølge KI på en annen lov eller forskrift. " : "") + (of("models_differ").length ? "Om " + requirementsWords(of("models_differ").length) + " er KI-modellene uenige. " : "") + (disputed ? "En KS-rapport ber om endring av " + requirementsWords(disputed) + "." : "")),
    changed ? el("p", {}, el("span", { class: "tag draft" }, "KI-analyse"), " " + (changed === 1 ? "For 1 krav" : "For " + requirementsWords(changed)) + " sier loven noe annet i dag enn det rundskrivet bygger på, ifølge KI. Det står ved hvert krav. Sjekk loven før dere følger rundskrivet.") : null,
    el("p", { class: "soft" }, "Et krav i et rundskriv er ikke en plikt i lov eller forskrift, og vi teller det ikke som en. " + readByModels(rows) + "Ingen jurist har kontrollert det. ",
      "Vi sier hvor ordene står, ikke om et krav er lovlig. "),
    el("p", {}, el("span", { class: "tag draft" }, "Forslag fra KI"), " La en jurist se på kravene som går lenger enn loven, før dere endrer en rutine."),
    STANDS.map(([key, name, says]) => { const some = [...of(key)].sort((a, b) => (b.law_today === "changed") - (a.law_today === "changed")); if (!some.length) return null;   // what no longer fits the law is never folded away
      const items = some.map(requirementItem), rest = items.slice(REQUIREMENTS_SHOWN);
      return el("details", { class: "more", open: some[0].law_today === "changed" || key === "circular" || (key === "sharper" && more) ? "" : null }, el("summary", {}, name + " (" + number(some.length) + ")"),
        el("p", { class: "soft" }, says), items.slice(0, REQUIREMENTS_SHOWN),
        rest.length ? el("details", { class: "more" }, el("summary", {}, "Vis de " + number(rest.length) + " andre"), rest) : null); }),
    el("h4", {}, "Dokumentene som er lest"), documentsRead(rows), caveats(body));
}
// On a law's page: how many requirements circulars add, in all and under each section, the sections with most beyond the law first.
function askedSections(body) {
  const rows = [...body.data].sort((a, b) => (b.sharper + b.circular) - (a.sharper + a.circular)), sum = key => rows.reduce((n, r) => n + r[key], 0);
  // Only the kinds there are any of: the counts shown still add up to the total (issue #766).
  const stands = [["sharper", n => n + " går lenger enn lovens ord ifølge KI"], ["circular", n => n + " fant KI ikke i loven"], ["law", n => n + " står ifølge KI også i loven"],
    ["elsewhere", n => n + " bygger ifølge KI på en annen lov eller forskrift"], ["models_differ", n => "om " + n + " er KI-modellene uenige"]].filter(([key]) => sum(key)).map(([key, says], i) => { const said = says(number(sum(key))); return i ? said : said[0].toUpperCase() + said.slice(1); });
  const item = r => el("li", {}, link("section/" + enc(r.section_id), sectionNameWithTitle(r.section_number, r.section_title)), ": " + requirementsWords(r.requirements) + ", " + number(r.sharper + r.circular) + " ut over lovens ord ifølge KI", r.law_changed ? ". Om " + number(r.law_changed) + " sier loven noe annet i dag, ifølge KI" : null,
    r.raised_by_ks ? el("span", { class: "tag strong", style: "margin-left:8px" }, "KS-rapport foreslår endring") : null);
  return el("section", { class: "group", id: "liste-rundskrivkrav", tabindex: "-1", "aria-label": "Krav til kommunen som står i rundskriv" },
    el("h3", {}, "Krav til kommunen som står i rundskriv (" + number(sum("requirements")) + ") ", notReviewed()),
    el("p", {}, el("span", { class: "tag draft" }, "KI-analyse"), " Rundskrivene som er lest, stiller " + requirementsWords(sum("requirements")) + " under " + number(rows.length) + (rows.length === 1 ? " paragraf" : " paragrafer") + " her. " +
      stands.join(", ").replace(/, ([^,]*)$/, ", og $1") + "."),
    sum("law_changed") ? el("p", {}, el("span", { class: "tag draft" }, "KI-analyse"), " For " + requirementsWords(sum("law_changed")) + " sier loven noe annet i dag enn det rundskrivet bygger på, ifølge KI.") : null,
    el("p", { class: "soft" }, "Dette er ikke plikter i lov eller forskrift. " + readByModels(rows) + "Ingen jurist har kontrollert det. Paragrafene med flest krav ut over lovens ord, slik KI leser dem, står først."),
    el("ul", { class: "list" }, rows.slice(0, 10).map(item)),
    rows.length > 10 ? el("details", { class: "more" }, el("summary", {}, "Vis de " + number(rows.length - 10) + " andre"), el("ul", { class: "list" }, rows.slice(10).map(item))) : null, caveats(body));
}
// Høyesterett's decisions that name the section, newest first, with the court's own title and summary (issue #153).
const RULINGS_SHOWN = 5;
function rulingsBlock(body) {
  const rows = body.data, older = rows.slice(RULINGS_SHOWN);
  const one = r => el("article", { class: "comment" },
    el("p", {}, outside(r.url, r.title), " · " + (r.kind || "Avgjørelse") + " " + r.number + " · " + day(r.decided)),
    el("p", { class: "soft" }, (r.link_basis === "court_lists_it" ? "Høyesterett fører opp " : "Tittelen eller sammendraget nevner ") + "«" + r.cited_as + "»" + (r.key_paragraphs ? ". Nøkkelavsnitt, sier domstolen: " + r.key_paragraphs : "") + ".",
      r.section_changed_since ? " Paragrafen er endret etter avgjørelsen (" + day(r.section_changed_since) + "), så den kan gjelde den gamle ordlyden." : ""),
    r.summary ? el("details", { class: "lawtext" }, el("summary", {}, "Høyesteretts sammendrag" + (r.paragraphs_left_out ? " (ikke helt)" : "")), el("div", { class: "text" }, r.summary)) : null,
    r.paragraphs_left_out ? el("p", { class: "soft" }, (r.paragraphs_left_out === 1 ? "Ett avsnitt er utelatt" : number(r.paragraphs_left_out) + " avsnitt er utelatt") + ", fordi det kan nevne en person eller ikke lot seg lese. ", outside(r.url, "Les hele sammendraget hos Høyesterett")) : null);
  return el("section", { class: "group", id: "liste-dommer", tabindex: "-1", "aria-label": "Avgjørelser fra Høyesterett som nevner paragrafen" },
    el("h3", {}, "Avgjørelser fra Høyesterett som nevner paragrafen (" + number(rows.length) + ") ", notReviewed()),
    introOf(body, "Tittel og sammendrag er Høyesteretts egne ord. Et program har koblet dem til paragrafen; ingen har kontrollert koblingen. Bare avgjørelser fra 1. november 2021 er med, og ingen fra lavere domstoler. "),
    rows.slice(0, RULINGS_SHOWN).map(one),
    older.length ? el("details", {}, el("summary", {}, "Vis " + number(older.length) + (older.length === 1 ? " eldre avgjørelse" : " eldre avgjørelser")), older.map(one)) : null, caveats(body));
}
// What the committees at Stortinget wrote of the section when it was made or changed: by act, the newest first, each paragraph
// word for word under its own heading (issue #151).
const REMARKS_OPEN = 3;
// What the ministry wrote of the section in the government's bill (issue #574): by act, the newest first, each remark word for word with
// the way to the page of the file it stands on. It is a proposal, and the block says so before the first word of it.
const BILLS_SHOWN = 3;
function billsBlock(body) {
  const byAct = new Map();
  for (const r of body.data) { const key = r.act_id + " " + r.bill; if (!byAct.has(key)) byAct.set(key, []); byAct.get(key).push(r); }
  const one = (rows, open) => { const r = rows[0]; return el("article", { class: "comment" },
    el("p", {}, el("strong", {}, r.act_title || actWords("lov/" + r.act_id.slice(4))), " · " + (r.made_the_law ? "loven paragrafen står i" : "endret paragrafen") + " · " + day(r.act_date)),
    el("p", {}, "Foreslått i " + r.bill + (r.ministry ? " fra " + r.ministry : "") + ". ", outside(r.url, "Se forslaget i Kudos"), r.publisher_url ? [" · ", outside(r.publisher_url, "Se forslaget på regjeringen.no")] : null),
    r.section_changed_since ? el("p", { class: "soft" }, "Paragrafen er endret etter dette, sist ved en lov av " + day(r.section_changed_since) + ". Merknaden kan gjelde den gamle ordlyden.") : null,
    rows.map(m => el("details", { class: "lawtext", open: open && rows.length === 1 && m.remark.length < 1500 ? "" : null }, el("summary", {}, m.heading),
      m.number_in_the_bill ? el("p", { class: "soft" }, "Paragrafen hadde nummer " + m.number_in_the_bill + " i forslaget. Tittelen viser at det er den samme.") : null,
      el("div", { class: "text" }, m.remark),
      m.paragraphs_left_out ? el("p", { class: "soft" }, (m.paragraphs_left_out === 1 ? "Ett avsnitt er utelatt" : number(m.paragraphs_left_out) + " avsnitt er utelatt") + ", fordi det kan navngi en person.") : null,
      el("p", {}, outside(m.file_url + "#page=" + m.page, "Les det i forslaget, side " + m.page + " i PDF-en"))))); };
  const acts = [...byAct.values()], older = acts.slice(BILLS_SHOWN);
  return el("section", { class: "group", id: "liste-lovforslag", tabindex: "-1", "aria-label": "Hva regjeringen skrev om paragrafen" },
    el("h3", {}, "Hva regjeringen skrev om paragrafen i lovforslaget (" + number(body.data.length) + ") ", notReviewed()),
    introOf({ ...body, provenance: body.provenance.filter(p => p.input === "bill_remarks") }, "Dette er departementets egne ord om hva paragrafen skal bety. Det er et forslag og ikke loven: Stortinget kan ha endret ordlyden eller nummeret før loven ble vedtatt. Et program har koblet merknaden til paragrafen; ingen har kontrollert koblingen. "),
    acts.slice(0, BILLS_SHOWN).map((rows, i) => one(rows, i === 0)),
    older.length ? el("details", {}, el("summary", {}, "Vis " + number(older.length) + " eldre lovforslag"), older.map(rows => one(rows, false))) : null, caveats(body));
}
function remarksBlock(body, bills) {
  const byAct = new Map();
  for (const r of body.data) { const key = r.act_id + " " + r.recommendation; if (!byAct.has(key)) byAct.set(key, []); byAct.get(key).push(r); }
  return el("section", { class: "group", id: "liste-forarbeider", tabindex: "-1", "aria-label": "Forarbeider som nevner paragrafen" },
    el("h3", {}, "Forarbeider: avsnitt i innstillinger fra Stortinget som nevner paragrafen (" + number(body.data.length) + ") ", notReviewed()),
    el("p", { class: "soft" }, "Avsnittene er tatt ordrett fra innstillingene. Et program har koblet dem til paragrafen; ingen har kontrollert koblingen. " + (bills ? "" : "Regjeringens egne merknader i lovforslaget er ikke med. "), commentLicence({ ...body, provenance: body.provenance.filter(p => p.input === "storting_recommendations") })),
    [...byAct.values()].map((rows, i) => { const r = rows[0], n = rows.length; return el("article", { class: "comment" },
      el("p", {}, el("strong", {}, r.act_title || actWords("lov/" + r.act_id.slice(4))), " · " + (r.made_the_law ? "loven paragrafen står i" : "endret paragrafen") + " · " + day(r.act_date)),
      el("p", {}, outside(r.url, "Åpne " + r.recommendation), r.proposal ? " · bygger på " + r.proposal : null),
      el("details", { class: "lawtext", open: i === 0 && n <= REMARKS_OPEN ? "" : null }, el("summary", {}, n === 1 ? "Ett avsnitt nevner paragrafen" : number(n) + " avsnitt nevner paragrafen"),
        rows.map(p => el("div", {}, p.heading ? el("p", { class: "soft" }, p.heading) : null, el("div", { class: "text" }, p.passage))))); }),
    caveats(body));
}
// The letters of interpretation that name the section, newest first: title, day and citation. A section may have thirty, so the older are folded.
const STATEMENTS_SHOWN = 5;
function statementsBlock(body) {
  const rows = [...body.data].sort((a, b) => (b.published || "").localeCompare(a.published || "")), found = rows.some(r => r.link_basis === "cited_in_text");
  const line = r => el("li", {}, outside(r.document_url, r.rundskriv_title), " · " + (r.published ? day(r.published) : "uten dato"),
    " · " + (r.link_basis === "publisher_link" ? "utgiveren lenker til paragrafen" : "nevner «" + r.cited_as + "»"),
    r.section_changed_since ? el("div", { class: "soft" }, "Paragrafen er endret etter det (" + day(r.section_changed_since) + "). Uttalelsen kan gjelde den gamle ordlyden.") : null,
    r.quote ? el("details", { class: "more" }, el("summary", {}, "Vis sitatet" + (r.published ? " fra " + day(r.published) : "")), quoteOf(r)) : null);
  const older = rows.slice(STATEMENTS_SHOWN);
  return el("section", { class: "group", id: "liste-uttalelse", tabindex: "-1", "aria-label": "Tolkningsuttalelser som nevner paragrafen" },
    el("h3", {}, "Tolkningsuttalelser som nevner paragrafen (" + number(rows.length) + ") ", found ? notReviewed() : null),
    introOf(body, "Uttalelsene er svar fra " + [...new Set(rows.map(r => r.issuer))].join(" og ") + " på spørsmål om loven. Hvert svar gjelder det som ble spurt om, slik reglene var den dagen" + (rows.some(r => r.quote) ? ". " : ", og teksten står bare hos utgiveren. "),
      found ? "Et program har funnet henvisningene i teksten; ingen har kontrollert dem. " : "", "En uttalelse kan handle om paragrafen uten å stå her. "),
    el("ul", { class: "list" }, rows.slice(0, STATEMENTS_SHOWN).map(line)),
    older.length ? el("details", {}, el("summary", {}, "Vis " + number(older.length) + (older.length === 1 ? " eldre uttalelse" : " eldre uttalelser")), el("ul", { class: "list" }, older.map(line))) : null);
}
// What the documents in some rows are called together.
const documentWords = rows => rows.every(isStatement) ? "tolkningsuttalelser" : rows.some(isStatement) ? "rundskriv, veiledere og tolkningsuttalelser" : "rundskriv og veiledere";
// On a law's page: how many of its sections have a comment or are named in a rundskriv or veileder, and a link to each.
function commentedSections(body) {
  const comments = body.data.filter(isComment), guidance = body.data.filter(r => !isComment(r) && !isCircular(r)), circulars = body.data.filter(isCircular);
  return el("div", {}, circulars.length ? el("section", { class: "group", id: "liste-departementsrundskriv", tabindex: "-1", "aria-label": "Rundskriv fra departementet" }, el("h3", {}, "Rundskriv fra departementet"),
    el("ul", { class: "list" }, circulars.map(r => el("li", {}, link("section/" + enc(r.section_id), sectionName(r.section_number)), ": " + r.rundskriv_title + ", " + day(r.last_changed))))) : null, comments.length ? commentedOnly(someOf(body, comments)) : null, guidance.length ? guidedSections(someOf(body, guidance)) : null, caveats(body));
}
function guidedSections(body) {
  const bySection = new Map();
  for (const r of body.data) { if (!bySection.has(r.section_id)) bySection.set(r.section_id, []); bySection.get(r.section_id).push(r); }
  const documents = documentsIn(body.data).length;
  return el("section", { class: "group", id: "liste-veiledning", tabindex: "-1", "aria-label": "Paragrafer som er nevnt i " + documentWords(body.data) },
    el("h3", {}, "Paragrafer som er nevnt i " + documentWords(body.data) + " (" + number(bySection.size) + ") ", notReviewed()),
    el("p", { class: "soft" }, number(documents) + (documents === 1 ? " dokument" : " dokumenter") + " fra " + [...new Set(body.data.map(r => r.issuer))].join(" og ") +
      " nevner paragrafer her. Et program har funnet henvisningene; ingen har kontrollert dem. En paragraf som ikke står i listen, kan likevel være omtalt. ", commentLicence(body)),
    el("ul", { class: "list" }, [...bySection].map(([id, rows]) => { const n = documentsIn(rows).length, own = sectionOwnTitle(rows[0].section_number, rows[0].section_title);
      return el("li", {}, link("section/" + enc(id), sectionName(rows[0].section_number) + (own ? " " + own : "")),
        el("span", { class: "tag", style: "margin-left:8px" }, number(n) + (n === 1 ? " dokument" : " dokumenter"))); })));
}
function commentedOnly(body) {
  const rows = body.data, seen = new Set();
  const sections = rows.filter(r => !seen.has(r.section_id) && seen.add(r.section_id));
  return el("section", { class: "group", id: "liste-kommentar", tabindex: "-1", "aria-label": "Paragrafer med kommentar fra direktoratet" },
    el("h3", {}, "Paragrafer med " + issuersOf(rows) + " kommentar (" + number(sections.length) + ") ", el("span", { class: "tag draft" }, "Direktoratets tolkning")),
    el("p", { class: "soft" }, number(sections.length) + (sections.length === 1 ? " paragraf" : " paragrafer") + " i dokumentet har en kommentar fra " + [...new Set(rows.map(r => r.issuer))].join(" og ") +
      " i et rundskriv «med kommentarer». Kommentaren står med direktoratets egne ord på siden for paragrafen. Den er direktoratets tolkning, ikke lovens tekst og ikke dette prosjektets syn. ", commentLicence(body)),
    el("ul", { class: "list" }, sections.map(r => el("li", {}, link("section/" + enc(r.section_id), sectionName(r.section_number) + (sectionOwnTitle(r.section_number, r.section_title) ? " " + sectionOwnTitle(r.section_number, r.section_title) : "")),
      r.last_changed ? el("span", { class: "tag", style: "margin-left:8px" }, "siste faglige endring " + day(r.last_changed)) : null))));
}
