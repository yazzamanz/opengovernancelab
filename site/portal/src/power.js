// ---- "Hvem kan endre dette?" (issue #593): the body the law lets change a rule, with the law's own sentence ----
// The build finds the sentences (ogl_publish.rulepower); nothing is worked out here. Two bodies are shown as two, none as none, and the ministry of
// the header is named as the one Lovdata gives and never as the one that holds the power. The page names bodies and no persons, and sends nothing.
const POWER_READ = { sections: 100, same: 91, missed: 9, day: "2026-12-24" };   // one drawn sample, docs/research/2026-12-24-who-can-change-a-rule.md; changed only together with a new reading
const bodiesOf = d => [...new Set(d.basis.flatMap(b => b.powers.flatMap(p => p.bodies)))];
const andWords = words => words.length < 2 ? words.join("") : words.slice(0, -1).join(", ") + " og " + words[words.length - 1];
const basisName = b => docName(b.document_title, b.document_short_title) + (b.section_number ? " § " + b.section_number : "");
function powerAnswer(d) {
  if (d.constitution) return "Dette er Grunnloven. Den endres av Stortinget, etter egne regler som står i Grunnloven selv.";
  if (d.kind === "law") return "Stortinget. Dette er en lov, og det er Stortinget som gir og opphever lover.";
  const bodies = bodiesOf(d);
  return !d.basis.length ? "Vi vet ikke. Forskriften oppgir ingen lovparagraf vi kan lese." : !bodies.length ? "Vi vet ikke. Vi fant ingen setning i lovgrunnlaget som sier hvem som kan gi forskrift."
    : "Loven gir denne makten til " + andWords(bodies) + "." + (bodies.length > 1 ? " Vi vet ikke hvem av dem som har gitt akkurat denne forskriften." : "") + (bodies.includes("Kongen") ? " «Kongen» betyr regjeringen. Den kan ha gitt makten videre til et departement." : "");
}
// The text to copy: the rule, who can change it, and room for what it leads to. What the reader writes stays on the page.
function powerText(s, d, answer, leads) {
  const law = docName(s.document.title, s.document.short_title);
  return ["Forslag om å endre en regel", "", "Regelen: " + law + " " + sectionLabel(s.number, s.title), s.lovdata_url ? "Lovdata: " + s.lovdata_url : null, "", "Dette sier regelen:", s.text || "(Teksten er ikke i dataene.)", "",
    "Hvem kan endre den: " + answer, ...d.basis.flatMap(b => b.powers.map(p => basisName(b) + ": «" + p.quote + "»")), !d.constitution && d.ministries.length ? "Ansvarlig departement, slik Lovdata oppgir det: " + d.ministries.join(", ") : null, "",
    "Dette fører regelen til:", leads.trim() || "(Skriv her.)", "", "Hvem som kan endre regelen, er funnet av et program i Lovgraf Norge. Ingen fagperson har validert det."].filter(l => l !== null).join("\n");
}
function whoCanChange(s, power) {
  if (!power) return null;
  const d = power.data, answer = powerAnswer(d), shown = d.basis.filter(b => b.powers.length), silent = d.basis.filter(b => !b.powers.length), MOST = shown.length === 4 ? 4 : 3;   // never a fold with one row in it
  const row = b => el("li", {}, b.powers.map(p => el("div", {}, quoted(p.quote))), el("div", { class: "soft" }, link(b.section_id ? "section/" + enc(b.section_id) : "document/" + enc(b.document_id), basisName(b))));
  const leads = el("textarea", { id: "makt-virkning", rows: "4" }), status = el("p", { role: "status", class: "soft" });
  const copy = el("button", { type: "button", onclick: () => { const text = powerText(s, d, answer, leads.value); (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject(new Error("no clipboard"))).then(() => { status.textContent = "Teksten er kopiert. Du sender den selv."; }, () => { status.textContent = "Nettleseren lot oss ikke kopiere. Merk teksten under, og kopier den selv."; by.hidden = false; by.textContent = text; }); } }, "Kopier teksten"), by = el("pre", { class: "power-text", hidden: "" });
  return el("details", { class: "servicegroup not-in-note", id: "hvem-kan-endre" }, el("summary", {}, "Hvem kan endre dette?"),
    el("p", {}, el("strong", {}, answer)),
    shown.length ? [el("h3", {}, d.kind === "law" ? "Dette sier Grunnloven" : "Dette sier loven"), el("ul", { class: "list power-list" }, shown.slice(0, MOST).map(row)), shown.length > MOST ? el("details", { class: "more" }, el("summary", {}, "Vis de " + number(shown.length - MOST) + " andre paragrafene"), el("ul", { class: "list power-list" }, shown.slice(MOST).map(row))) : null] : null,
    d.kind !== "law" && silent.length ? el("p", { class: "soft" }, shown.length ? "Forskriften bygger også på: " : "Forskriften bygger på: ", silent.map((b, i) => [i ? ", " : "", link(b.section_id ? "section/" + enc(b.section_id) : "document/" + enc(b.document_id), basisName(b))]), ". Vi fant ingen slik setning der.") : null,
    !d.constitution && d.ministries.length ? el("p", {}, "Ansvarlig departement, slik Lovdata oppgir det: " + d.ministries.join(", ") + ".") : null,
    el("p", { class: "soft" }, d.kind === "law" ? "Alle kan foreslå en endring til departementet eller til partiene på Stortinget. " : "", link("horinger", "Se om det er en åpen høring"), ". Vi har ikke en liste over endringer som er på vei i hver lov."),
    el("h3", {}, "Skriv et forslag"), el("p", {}, el("label", { for: "makt-virkning" }, "Hva fører regelen til for deg eller dem du arbeider for?")), leads, el("p", { class: "soft" }, "Ikke skriv om navngitte personer. Ingenting blir sendt eller lagret."), el("p", {}, copy), status, by,
    d.kind === "law" ? null : el("p", { class: "soft" }, "Et program har funnet setningene. ", notReviewed(), " En KI leste " + POWER_READ.sections + " tilfeldige paragrafer uten å se svarene. Programmet svarte likt på " + POWER_READ.same + ". På de " + POWER_READ.missed + " andre fant det for lite. Det nevnte aldri noen KI-en ikke fant."));
}
