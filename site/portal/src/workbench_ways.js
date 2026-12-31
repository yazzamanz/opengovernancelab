// ---- the ways to the workbenches, from the other pages ---------------------------------------------------------------------
// The workbenches themselves are fetched when a reader opens one (core.js, fetchPart). What other pages use of them stands here: the
// addresses, the words for what a line rests on, the field that finds a section, and a sentence quoted from the law.
const workbenchWays = (() => {
  const LABEL = { fact: "Fakta", retold: "Gjengitt av KI fra kilden", sum: "Regnestykke fra Forvaltningstvilling Norge", figureTold: "Tall fra SSB, gjengitt av KI", sumTold: "Regnestykke fra Forvaltningstvilling Norge, gjengitt av KI", duty: "Mulig plikt, ikke validert", found: "Funnet av et program", analysis: "Analyse fra KI", proposal: "Forslag fra KI", own: "Vår tekst", mine: "Min tekst" };   // `mine` where one person writes for themselves
  const slug = text => String(text).toLowerCase().replace(/æ/g, "ae").replace(/ø/g, "o").replace(/å/g, "a").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  const address = (code, matter) => "arbeidsbenk/" + enc(code) + (matter ? "/" + enc(matter) : "");
  const way = (code, d) => el("p", { class: "not-in-note" }, el("a", { class: "open", href: "#" + address(code, slug(d.title)) }, "Lag en sak av dette"));   // stands under a decision in the kommune's brief
  return { LABEL, slug, address, way };
})();
const caseAt = code => "arbeidsbenk/motet" + (code ? "/" + enc(code) : "");
const lowerFirst = text => text.charAt(0).toLowerCase() + text.slice(1);

// The numbered points of an instruction ("punkt 2-1" in utredningsinstruksen) are sections in the data with "kap" before the number.
const pointAsSection = q => q.replace(/(?<![\p{L}\p{N}_])(?:punkt|pkt\.?|avsnitt|kapittel|kap\.?)\s*(?=\d+-\d)/giu, "§ ");
async function citedSections(q) {
  const { sections, documents, numbers } = (await api("/cite", { q: pointAsSection(q) })).data;
  if (sections.length || !numbers.length) return { sections, documents };
  const points = await Promise.all(documents.map(async d => (await everyRow("/documents/" + enc(d.id) + "/sections")).data.filter(s => numbers.some(n => s.number === "kap" + n))
    .map(s => ({ ...s, document_id: d.id, document_title: d.title, document_short_title: d.short_title, document_in_force_state: d.in_force_state, document_in_force_next: d.in_force_next, document_in_force_decree: d.in_force_decree }))));
  return { sections: points.flat(), documents };
}
// No section: what was understood, and the way on from there.
async function sectionNotFound(q, documents) {
  const open = rows => el("ul", { class: "list" }, rows.map(d => el("li", {}, link("document/" + enc(d.id), "Åpne " + docName(d.title, d.short_title)))));
  const text = el("p", {}, "Eller ", link("search/section/" + enc(q), "søk i lovteksten"), ".");
  if (documents.length) return [el("p", {}, "Vi fant loven eller forskriften, men ingen paragraf med det nummeret. Åpne den for å se paragrafene:"), open(documents), text];
  if (!/\p{L}{3}/u.test(q)) return [el("p", {}, "Skriv også navnet på loven, for eksempel «kommuneloven § 5-5»."), text];
  const named = /\d/.test(q) ? [] : (await lawNames(q, 5)).data;
  if (named.length) return [el("p", {}, "Skriv også nummeret på paragrafen, eller åpne loven eller forskriften for å finne det:"), open(named), text];
  return [el("p", {}, "Vi fant ikke paragrafen ut fra det du skrev. Skriv både navnet på loven og nummeret på paragrafen, eller ", link("search/section/" + enc(q), "søk i lovteksten"), ".")];
}

// The field that finds a section by its citation, for every workbench that starts from one. `at` is the start of the address the section is opened at.
function sectionFinder(question, at) {
  const field = el("input", { type: "search", id: "wb-paragraf", class: "wb-field", autocomplete: "off" }), out = el("div", { role: "status" });
  const form = el("form", { role: "search", "aria-label": "Finn paragrafen" }, el("p", { class: "wb-p" }, el("label", { for: "wb-paragraf" }, question), field, el("span", { class: "soft" }, "Skriv lov og paragraf, for eksempel «helse- og omsorgstjenesteloven § 3-2».")), el("button", { type: "submit", class: "primary" }, "Finn paragrafen"));
  const madeOn = s => { const on = /^(?:law|forskrift):(\d{4}-\d\d-\d\d)/.exec(s.document_id || ""); return on ? " (" + (s.document_id.startsWith("law:") ? "lov" : "forskrift") + " av " + day(on[1]) + ") " : " "; };   // two laws may have one name
  form.addEventListener("submit", async event => {
    const movedOn = pageWatch();
    event.preventDefault(); const q = field.value.trim(); if (!q) { out.textContent = "Skriv lov og paragraf først."; return; }
    let found, said = null;
    try { const { sections, documents } = await citedSections(q); found = sections; if (!found.length) said = await sectionNotFound(q, documents); }
    catch (error) { if (error && error.failed) { out.replaceChildren(el("p", {}, "Vi fikk ikke søkt. Prøv igjen.")); return; } found = []; said = await sectionNotFound(q, []).catch(() => [el("p", {}, "Vi fikk ikke søkt. Prøv igjen.")]); }
    if (movedOn()) return;
    if (found.length === 1) { location.hash = at + enc(found[0].id); return; }
    out.replaceChildren(...(found.length ? [el("div", {}, el("p", {}, "Flere paragrafer passer. Velg én:"), el("ul", { class: "list" }, found.map(s => el("li", {}, link(at + enc(s.id), docName(s.document_title, s.document_short_title) + " " + sectionLabel(s.number, s.title)), madeOn(s), inForceTag(s.document_in_force_state, s.document_in_force_next, String(s.document_id).split(":")[0], s.document_in_force_decree)))))] : said)); });
  return [form, out];
}

// A sentence of the law that a page quotes itself, as a fact with its source: [section, words, what stands before them]. The words are looked up in the
// build; a sentence that is not in the text any more gives nothing, and is never told from memory. Where an act that is passed changes the sentence from a
// known day, `words` is a list, today's and the coming ones, and the page quotes those that stand in the build (issue #1297).
async function quotedRule([id, wordings, lead], dated) {
  const body = await api("/sections/" + enc(id)).catch(notThere), d = body && body.data;
  const words = d && [wordings].flat().find(w => String(d.text || "").replace(/\s+/g, " ").includes(w)); if (!words) return null;
  return { label: workbenchWays.LABEL.fact, text: lead + "«" + words + "»", refs: [{ publisher: "Lovdata", title: docName(d.document.title, d.document.short_title) + " " + (/^kap/.test(d.number) ? "punkt " + d.number.replace(/^kap/, "") : sectionHead(d.number)), url: d.lovdata_url || "https://api.lovdata.no/", date: dated(d.document.id) }] };
}
