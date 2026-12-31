// ---- the KI block: the one box for every text a language model wrote (issue #307, AGENTS.md rule 4) ----
// It fails closed: a text that does not say which model and version wrote it, on which day, and that nobody has reviewed it,
// is not drawn at all, and neither is one without a link to what it rests on. The head says it in words before the text, the foot says it again after, and a copied note has both.
// A row is { generated_by: { model, version }, written_on, review_status, mark }; mark is the gate's own line, and stands in the foot. The kinds and the words are those of the gate
// (ogl_publish.modeltext, MARKS), and two more: the reasoning behind a draft, which has its own table (issue #455), and what AI reads out of a section, on a workbench. Inside, a statement is one of three things, told apart by its words and by the line round
// them (whole, dashed, dotted), so that nothing rests on colour: what a source says, what KI reads out of it, what KI suggests.
const KI_KINDS = { answer: "Svar fra KI", proposal: "Forslag fra KI", summary: "Oppsummert av KI", analysis: "Analyse fra KI", description: "Skrevet av KI", reasoning: "Begrunnelse skrevet av KI" };
// A sentence that retells a source is still AI's, so it is "Gjengitt av KI" and never "Fakta": a fact is the source's own words or figure (QA's reading of AGENTS.md, 24 Dec 2026).
const KI_STATEMENTS = { fakta: "Gjengitt av KI", analyse: "Analyse fra KI", forslag: "Forslag fra KI" };
const kiTag = kind => el("span", { class: "tag ki-kind ki-" + kind }, KI_STATEMENTS[kind]);
// The number in brackets after a statement: a link to the source, or, when a check found the address dead, the number alone with the words for it (issue #424).
const onPortal = address => /^#[a-z]/.test(address || "");   // a count of our own: the rows behind it stand on a page of the portal
// A figure of SSB's opens on exactly that figure (`exact`, issue #582). A sum of ours has several parts, so its number leads to the table and the parts stand in the list of sources.
function kiSource(f, at) {
  if (onPortal(f.url)) { const to = link(f.url.slice(1), "[" + at + "]"); to.setAttribute("title", f.statement); to.setAttribute("aria-label", "Kilde " + at + ": " + f.publisher + ", " + f.title); return to; }
  const one = (f.exact || []).length === 1 ? f.exact[0].url : f.url;
  const note = linkNote(one), mark = "[" + at + "]", names = "Kilde " + at + ": " + f.publisher + ", " + f.title;
  return note && !note.link ? el("span", { title: names + ". " + note.words }, mark) : el("a", { href: whole(one), rel: "noopener", title: f.statement, "aria-label": names }, mark);
}
const kiExact = f => (f.exact || []).length ? el("span", { class: "ki-exact" }, " Se akkurat ", f.exact.length > 1 || f.exact[0].value === null ? "disse tallene" : "dette tallet", " hos SSB: ", f.exact.map((p, i) => [i ? " · " : "", outside(p.url, p.label)]), ".") : null;
// What a claim rests on, in the source's own words, beside the claim (issue #583). Each fact says in words which of four things it is.
// The quote shows what the source says, not that KI read it right, and the page says that too. No tick and no per cent.
const PROOF = { law: "Står i loven", source: "Står i kilden", ours: "Regnet ut av oss", told: "Gjengitt av KI", none: "Ikke vist med kildens ord" };
// Why a fact in a summary has no proof beside it, in the words of the reader (ogl_publish.factwords, issue #669).
const NO_PROOF = { refused: "Nettstedet slipper ikke programmet vårt inn, så vi har ikke kunnet hente ordene derfra.", not_read: "Kilden svarte ikke da siden ble laget, så ordene derfra mangler.",
  not_found: "Vi fant ikke igjen ordene i kilden da siden ble laget. Den kan være endret." };
// Stortinget's page did not answer, and the words were found in Riksrevisjonen's conclusions, advice and graded passages as Stortinget's open data has the same recommendation (issue #1499).
const FROM_AUDIT = " Stortingets nettside svarte ikke da siden ble laget. Ordene er hentet fra det Riksrevisjonen selv skriver i den samme innstillingen, slik de står i Stortingets åpne data.";
// The draft may say which day the site was asked and said no; then the sentence says so (issue #1134).
const noProof = f => f.asked_on ? "Nettstedet slapp ikke programmet vårt inn da vi spurte " + day(f.asked_on) + ", så vi har ikke kunnet hente ordene derfra." : NO_PROOF[f.no_proof];
const FROM_SSB = ["net", "gross", "own_production", "purchased_production", "transfers", "user_fees", "operating_income", "residents", "users", "value"];   // columns that hold SSB's own figure; the others are worked out from it, and so is a sum of several of SSB's rows
const proofKind = f => (f.sections || []).some(s => s.quote) ? "law" : f.from === "build" ? ((f.exact || []).length > 1 || (f.exact || []).some(p => p.rows > 1) || (f.worked_out === undefined ? !FROM_SSB.includes(f.figure && f.figure.column) : f.worked_out) ? "ours" : "source") : (f.passages || []).length ? "source" : "told";
const partValue = p => /\/12367\//.test(p.url) ? kroner(p.value) : /\/12143\//.test(p.url) ? p.value.toLocaleString("nb-NO") + " %" : number(p.value);
const quoted = words => el("span", { class: "proof-words" }, "«" + words + "»");
// Words taken from a table are a run of figures with no columns, which nobody can read (issue #727). Then the plain sentence stands first, marked as
// KI's, and the table's own words are one press away, a line for each piece. "2,5 %" is one figure and not a figure and a word (issue #1097).
const FIGURE = /^[-−]?\d[\d.,]*%?$/, fromTable = words => { const parts = words.replace(/(\d)\s+%/g, "$1%").split(/\s+/); return parts.filter(p => FIGURE.test(p)).length > parts.length * 0.6; };
const tableWords = f => [f.statement, " ", el("details", { class: "proof-table" }, el("summary", {}, "Se ordene og tallene slik de står i kilden"), f.passages.map(p => el("p", {}, quoted(p))))];
function kiProof(f, href) {
  const kind = proofKind(f), table = kind === "source" && f.from !== "build" && (f.passages || []).some(fromTable), named = table ? "told" : f.no_proof ? "none" : kind, mark = el("strong", { class: "proof-mark proof-" + named }, PROOF[named]), parts = f.exact || [], open = href ? el("a", { href }, f.title) : onPortal(f.url) ? link(f.url.slice(1), f.title) : outside(f.url, (f.publisher ? f.publisher + ", " : "") + f.title);
  const lead = /^\p{Lu}/u, whole = q => (lead.test(q) ? "" : "… ") + q + (/[.!?]$/.test(q) ? "" : " …");
  return el("li", {}, mark, ": ",
    kind === "law" ? f.sections.filter(s => s.quote).map((s, i) => [i ? " " : "", quoted(whole(s.quote))])
    : kind === "ours" ? [f.statement, parts.length ? [" Bygger på: ", parts.map((p, i) => [i ? " · " : "", outside(p.url, p.label), ": " + partValue(p)]), "."] : ""]
    : f.from === "build" ? [f.statement, " ", parts.length ? outside(parts[0].url, "Se tallet hos SSB") : outside(f.url, "Se tabellen hos SSB")]
    : table ? tableWords(f)
    : kind === "source" ? [f.passages.map((p, i) => [i ? " " : "", quoted(p)]), (f.audit || []).length ? FROM_AUDIT : ""] : parts.length ? [f.statement, " ", outside(parts[0].url, "Se akkurat disse tallene hos SSB"), " (" + parts[0].label + "). Hele tabellen:"] : [f.statement, " " + (noProof(f) || "Vi mangler avsnittet fra kilden her.") + " Åpne kilden og se selv."],
    f.from === "build" && kind === "source" ? "." : [" ", open, f.applies ? ", " + f.applies : "", f.read_on ? " (lest " + day(f.read_on) + ")" : "", (f.also || []).map(a => [". Se også ", outside(a.url, a.title)]), "."]);
}
// A fact whose words stand in several sources gives each source a line of its own (ogl_publish.factwords, issue #1097): the text of a law is never drawn as a
// ministry's words, and a law that does not apply yet says so beside its name, since a new law often has the short name of the one it replaces.
const inForceBeside = p => { const w = p.in_force && inForceWords(p.in_force.state, p.in_force.next, null, p.in_force.decree); return w ? w[0].toLowerCase() + w.slice(1) + (p.in_force.raw ? " (Lovdata skriver «I kraft fra: " + p.in_force.raw + "»)" : "") : null; };
const bySource = ([f, href]) => !(f.places || []).length ? [[f, href]] : f.places.map(p => [{ ...f, publisher: p.publisher, title: p.title, url: p.url, read_on: p.read_on, also: p.also, passages: p.words, sections: p.from === "law" ? p.words.map(quote => ({ quote })) : [], applies: inForceBeside(p) }, null]);
// The grounds under one claim, as [fact, the address here or null]: open, or one press away.
function kiProofs(facts, open) {
  const rows = facts.flatMap(bySource), list = el("ul", { class: "proof" }, rows.map(([f, href]) => kiProof(f, href)));
  return !rows.length ? null : open ? list : el("details", { class: "proof-fold not-in-note" }, el("summary", {}, "Se grunnlaget (" + number(rows.length) + ")"), list);
}
// A text that leads to nothing it rests on cannot be checked, so it is not drawn (AGENTS.md rule 4, issue #472). What counts is where a link goes:
// a page outside with an address of its own, or one of the portal's pages that hold a law, a document or the rows behind a count of ours.
// A jump on the page, the form for feedback and the way to a workbench, a comparison or a kommune are no sources, so a box with only those is not drawn.
const SOURCE_LINK = /^(https?:\/\/[^/\s?#]+\.[^/\s?#]+\/[^\s]|#(section|document|landet|departementer|law-decisions|duties|changed-sections|horinger)(\/|$))/;
const kiLinked = box => [...box.querySelectorAll("a")].some(a => SOURCE_LINK.test(a.getAttribute("href") || ""));
const DAY_ONLY = /^\d{4}-\d\d-\d\d$/;   // a day in the place of the model's version is no version (issue #976)
function kiMarked(row) {
  const made = row && row.generated_by, filled = v => typeof v === "string" && v.trim() !== "";
  return Boolean(made && filled(made.model) && filled(made.version) && !DAY_ONLY.test(made.version) && DAY_ONLY.test(row.written_on || "") && row.review_status === "unreviewed");
}
// The tables of SSB's that a part of a page rests on, named and linked under it (issue #472): a figure without its table cannot be checked.
const SSB_TABLES = { "07459": "innbyggere i dag", 14746: "framskriving", 12367: "regnskap", 12143: "nøkkeltall" };
const ssbTables = (...numbers) => el("p", { class: "soft source" }, "Kilde: SSB, ", numbers.map((n, i) => [i ? (i === numbers.length - 1 ? " og " : ", ") : "", outside("https://www.ssb.no/statbank/table/" + n, "tabell " + n), " (" + (SSB_TABLES[n] || "brukere") + ")"]), ".");
// The same for one statement of a brief or a comparison where it stands in a list away from its own page: a law's section opens here.
const kiGrounds = (whole, ids) => kiProofs(ids.map(id => whole.facts.find(f => f.id === id)).filter(Boolean).map(f => [f, (f.sections || []).length ? "#section/" + enc(f.sections[0].section_id) : null]), false);
// Who wrote it and when; a text AI changed after that says when too (issue #709). The head of the box and a copied text both use this.
const kiMade = row => row.generated_by.model + " " + row.generated_by.version + ", " + day(row.written_on) + (row.edited_on ? ", endret av KI " + day(row.edited_on) : "");
// The same for several rows, each maker and day once, and the mark for a text that stands outside the box (issue #976): model, day and "Ikke validert" together.
const kiMakers = rows => [...new Set(rows.map(kiMade))].join("; ");
const kiBeside = (...rows) => [el("span", { class: "soft" }, " " + kiMakers(rows) + " "), notReviewed()];
function kiBlock(kind, row, options, ...body) {
  if (!KI_KINDS[kind] || !kiMarked(row)) return null;
  const o = options || {}, made = o.made || kiMade(row);   // o.made: the makers of several rows in one block (kiMakers)
  const box = el("section", { class: "ki", id: o.id || null, tabindex: o.id ? "-1" : null, "data-short": o.short || null, "aria-label": KI_KINDS[kind] + (o.about ? " " + o.about : "") + ", ikke validert" },
    el("p", { class: "ki-head" }, el("strong", {}, KI_KINDS[kind]), " ", el("span", {}, made), " ", notReviewed()),
    el("div", { class: "ki-body" }, body, el("p", { class: "ki-foot soft" }, row.mark || KI_KINDS[kind] + " (" + made + "). Ikke validert.")));
  return kiLinked(box) ? box : null;
}
const kiHead = box => box.matches(".ki") ? box.querySelector(":scope > .ki-head") : null;   // the mark of a block, for a copied text
// What the reader's own AI has answered, pasted into the page by the reader (Lovlab). It is not a row of the build: the model is the name the AI gives itself,
// and what it rests on is a quote the page has found in the source. The mark is the same, and always there.
const kiFromReader = (head, model, on, extra, ...body) => el("section", { class: "ki" + (extra ? " " + extra : ""), "aria-label": head + ", ikke validert" },
  el("p", { class: "ki-head" }, el("strong", {}, head), " ", el("span", {}, model + ", " + day(on)), " ", notReviewed()), el("div", { class: "ki-body" }, body));
