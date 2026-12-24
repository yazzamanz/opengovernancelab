// ---- the KI block: the one box for every text a language model wrote (issue #307, AGENTS.md rule 4) ----
// It fails closed: a text that does not say which model and version wrote it, on which day, and that nobody has reviewed it,
// is not drawn at all. The head says it in words before the text, the foot says it again after, and a copied note has both.
// A row is { generated_by: { model, version }, written_on, review_status, mark }; mark is the gate's own line, and stands in the foot. The kinds and the words are those of the gate
// (ogl_publish.modeltext, MARKS), and two more: the reasoning behind a draft, which has its own table (issue #455), and what AI reads out of a section, on a workbench. Inside, a statement is one of three things, told apart by its words and by the line round
// them (whole, dashed, dotted), so that nothing rests on colour: what a source says, what KI reads out of it, what KI suggests.
const KI_KINDS = { answer: "Svar fra KI", proposal: "Forslag fra KI", summary: "Oppsummert av KI", analysis: "Analyse fra KI", description: "Skrevet av KI", reasoning: "Begrunnelse skrevet av KI" };
const KI_STATEMENTS = { fakta: "Fakta", analyse: "Analyse fra KI", forslag: "Forslag fra KI" };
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
const kiExact = f => (f.exact || []).length ? el("span", { class: "ki-exact" }, " Se akkurat ", f.exact.length > 1 ? "disse tallene" : "dette tallet", " hos SSB: ", f.exact.map((p, i) => [i ? " · " : "", outside(p.url, p.label)]), ".") : null;
function kiMarked(row) {
  const made = row && row.generated_by, filled = v => typeof v === "string" && v.trim() !== "";
  return Boolean(made && filled(made.model) && filled(made.version) && /^\d{4}-\d\d-\d\d$/.test(row.written_on || "") && row.review_status === "unreviewed");
}
function kiBlock(kind, row, options, ...body) {
  if (!KI_KINDS[kind] || !kiMarked(row)) return null;
  const o = options || {}, made = row.generated_by.model + " " + row.generated_by.version + ", " + day(row.written_on);
  return el("section", { class: "ki", id: o.id || null, tabindex: o.id ? "-1" : null, "data-short": o.short || null, "aria-label": KI_KINDS[kind] + (o.about ? " " + o.about : "") + ", ikke validert" },
    el("p", { class: "ki-head" }, el("strong", {}, KI_KINDS[kind]), " ", el("span", {}, made), " ", notReviewed()),
    el("div", { class: "ki-body" }, body, el("p", { class: "ki-foot soft" }, row.mark || KI_KINDS[kind] + " (" + made + "). Ikke validert.")));
}
