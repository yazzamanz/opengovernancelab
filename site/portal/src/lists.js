// ---- reporting forms (Brønnøysund's Oppgaveregisteret) ---------------------------------------------------------
// A build may be without forms; then these give nothing and the views leave the forms out.
const licenceNotConfirmed = () => el("span", { class: "tag warn" }, "Lisens ikke bekreftet");
async function formsOn(path) { try { return await all(path); } catch (error) { return null; } }
const formNode = l => ({ label: l.form_number || short(l.form_title, 22), sub: short(l.form_title, 28), hash: "form/" + enc(l.form_id), link: l });
const formsWords = links => { const forms = new Set(links.map(l => l.form_id)), bodies = new Set(links.map(l => l.owner_name));
  return number(forms.size) + (forms.size === 1 ? " skjema fra " : " skjemaer fra ") + number(bodies.size) + (bodies.size === 1 ? " etat" : " etater"); };
function formsList(id, heading, links, body) {
  const byForm = new Map();
  for (const l of links) if (!byForm.has(l.form_id)) byForm.set(l.form_id, l);
  return el("section", { class: "group", id, tabindex: "-1", "aria-label": heading },
    el("h3", {}, heading + " (" + number(byForm.size) + ") ", licenceNotConfirmed()),
    el("p", { class: "soft" }, "Rapporteringsskjemaer i Oppgaveregisteret hos Brønnøysundregistrene som selv oppgir dette som lovhjemmel. Skjemaer og tjenester for innbyggere, og kommunenes, er ikke med."),
    el("ul", { class: "list" }, [...byForm.values()].map(l => el("li", {}, l.form_number ? el("span", { class: "tag" }, l.form_number) : null, link("form/" + enc(l.form_id), l.form_title),
      el("div", { class: "soft" }, l.owner_name || "", l.units_stated ? " · gjelder " + number(l.units_stated) + " enheter ifølge registeret" : "", l.reference_as_written ? " · oppgir: " + l.reference_as_written : "")))), body ? caveats(body) : null);
}
function basisItem(l) {
  const target = l.to_id
    ? link(l.to_kind === "section" ? "section/" + enc(l.to_id) : "document/" + enc(l.to_id), (l.to_kind === "section" && l.section_number ? sectionHead(l.section_number) + " " : "") + docName(l.to_document_title, l.to_document_short_title))
    : el("span", {}, l.title_as_written || l.to_document_id || "ukjent");
  const status = l.target_status === "current" ? null
    : l.target_status === "not_in_current_pack" ? el("span", { class: "tag warn" }, "ikke i datagrunnlaget") : el("span", { class: "tag warn" }, "hjemmelen kunne ikke leses");
  return el("li", {}, status, target, l.to_id && l.to_kind !== "section" && l.section_number ? el("span", { class: "soft" }, " (oppgir § " + l.section_number + ", som ikke er plassert på en paragraf)") : null,
    el("div", { class: "soft" }, "Registeret skriver: ", [l.title_as_written, l.reference_as_written].filter(Boolean).join(", ") || "ingenting", l.may_be_a_span ? " · kan være et spenn av paragrafer, som ikke er regnet ut" : "",
      !l.to_id && l.target_url ? [" · ", el("a", { href: l.target_url, rel: "noopener" }, "åpne adressen hos Lovdata")] : null));
}
async function formView(id) {
  const body = await api("/forms/" + enc(id));
  const f = body.data, inside = f.legal_basis.filter(l => l.to_id), outside = f.legal_basis.filter(l => !l.to_id);
  visit(short(f.number || f.title, 26));
  const picture = focusGraph({ label: f.number || short(f.title, 24), sub: "Skjema" }, [
    { key: "skjemahjemmel", nodes: inside.map(l => ({ label: l.to_kind === "section" ? sectionHead(l.section_number) : short(docName(l.to_document_title, l.to_document_short_title), 24),
      sub: l.to_kind === "section" ? docName(l.to_document_title, l.to_document_short_title) : (KIND[l.to_kind] || ""), hash: l.to_kind === "section" ? "section/" + enc(l.to_id) : "document/" + enc(l.to_id) })), max: 8 }]);
  show(trailBar(), el("p", {}, el("span", { class: "tag strong" }, "Skjema"), f.number ? el("span", { class: "tag" }, f.number) : null, licenceNotConfirmed()),
    el("h1", { class: "small" }, f.title),
    el("p", { class: "soft" }, f.owner_name || "", f.units_stated ? " · gjelder " + number(f.units_stated) + " enheter ifølge registeret" : ""),
    f.purpose ? el("p", {}, f.purpose) : null,
    f.web_address ? el("p", {}, el("a", { href: f.web_address, rel: "noopener" }, "Skjemaets side hos etaten")) : null,
    inside.length ? [el("p", { class: "overline" }, "Utforsker"), el("h2", { class: "small" }, "Skjemaet og lovhjemlene det oppgir"), picture] : null,
    el("h3", { id: "liste-skjemahjemmel", tabindex: "-1" }, "Lovhjemler skjemaet oppgir (" + number(f.legal_bases) + ")"),
    el("ul", { class: "list" }, f.legal_basis.map(basisItem)),
    outside.length ? el("p", { class: "soft" }, number(outside.length) + " av hjemlene er ikke i datagrunnlaget. Det betyr ikke at loven eller forskriften er opphevet.") : null,
    caveats(body));
  foot(body);
}
async function formsView(outside) {
  const list = el("ul", { class: "list" }), wrap = el("div", {}, list);
  const load = async (after, button) => {
    const body = await api(outside ? "/forms-not-in-packs" : "/forms", { limit: 100, after });
    list.append(...body.data.map(r => outside
      ? el("li", {}, r.form_number ? el("span", { class: "tag" }, r.form_number) : null, link("form/" + enc(r.form_id), r.form_title),
          el("div", { class: "soft" }, (r.owner_name || "") + " · oppgir: " + [r.title_as_written, r.reference_as_written].filter(Boolean).join(", ")))
      : el("li", {}, r.number ? el("span", { class: "tag" }, r.number) : null, link("form/" + enc(r.id), r.title),
          el("div", { class: "soft" }, (r.owner_name || "") + " · " + number(r.legal_bases) + " oppgitte hjemler, " + number(r.legal_bases_in_the_packs) + " i datagrunnlaget"))));
    if (button) button.remove();
    const next = more(body, load); if (next) wrap.append(next);
    return body;
  };
  const body = await load(null, null);
  visit(outside ? "Hjemler utenfor datagrunnlaget" : "Skjemaer");
  show(trailBar(), el("p", { class: "overline" }, "Verdieksempel 5 · lovgraf koblet til tjenester"), el("h1", { class: "small" }, outside ? "Skjemaer som oppgir en hjemmel som ikke er i datagrunnlaget" : "Rapporteringsskjemaer og lovhjemlene de oppgir", " ", licenceNotConfirmed()),
    el("p", { class: "lead" }, outside ? "Hver linje er en lovhjemmel et skjema oppgir, der loven eller forskriften ikke finnes blant gjeldende lover og sentrale forskrifter hos Lovdata. Det kan være en lokal forskrift, en lov som er avløst, eller en opplysning i registeret som ikke er oppdatert."
      : "Skjemaene statlige etater bruker for å hente inn opplysninger fra næringslivet, slik de står i Oppgaveregisteret, med lovhjemlene hvert skjema selv oppgir."),
    el("p", {}, outside ? link("forms", "Se alle skjemaene") : link("forms-outside", "Se hjemlene som ikke er i datagrunnlaget")),
    wrap, caveats(body));
  foot(body);
}

// ---- duty candidates (value case 9): sections whose words may put a duty on a kommune. A draft; no row is reviewed ----
const notReviewed = () => el("span", { class: "tag warn" }, "Ikke validert");
// From a draft to the form, with the kind set: a person who knows the field says what is right and what is not. No account is needed.
const reviewIt = () => el("p", {}, "Kjenner du fagfeltet? ", el("a", { href: "#feedback", onclick: () => { const r = document.querySelector('#feedback-form input[value="vurdering"]'); if (r) r.checked = true; } }, "Si hva som stemmer og hva som ikke stemmer"),
  ". Det krever ingen konto. Skriv ikke navn; det du skriver, blir offentlig.");
const LEVELS = { kommune: "kommune", fylkeskommune: "fylkeskommune", "fylkeskommune+kommune": "kommune og fylkeskommune" };
function dutyItem(r) {
  return el("li", {}, link("section/" + enc(r.section_id), sectionLabel(r.section_number, r.section_title)),
    el("span", { class: "tag" }, "gjelder " + (LEVELS[r.levels] || r.levels)), r.also_states_a_right ? el("span", { class: "tag" }, "har også ord om en rettighet") : null,
    r.every_statement_followed_by_not ? el("span", { class: "tag warn" }, "«ikke» rett etter verbet") : null,
    el("ul", {}, r.statements.map(st => el("li", { class: "soft" }, "«" + st.sentence + "»", st.followed_by_not ? " (med «ikke» rett etter verbet)" : ""))));
}
async function dutiesView() {
  const list = el("ol", { class: "list" }), wrap = el("div", {}, list);
  const load = async (after, button) => {
    const body = await api("/duties", { limit: 100, after });
    list.append(...body.data.map(r => el("li", {}, link("duties-doc/" + enc(r.document_id), docName(r.title, r.short_title)),
      el("div", { class: "soft" }, number(r.candidates) + (r.candidates === 1 ? " kandidat" : " kandidater") + " blant " + number(r.sections) + " paragrafer · " + number(r.naming_a_kommune) + " gjelder kommunen, " + number(r.naming_a_fylkeskommune) + " fylkeskommunen"))));
    if (button) button.remove();
    const next = more(body, load); if (next) wrap.append(next);
    return body;
  };
  const body = await load(null, null);
  visit("Pliktkandidater (utkast)");
  show(trailBar(), el("p", {}, el("span", { class: "tag draft" }, "Første utkast"), notReviewed()),
    el("p", { class: "overline" }, "Mulige kommuneplikter i lov"), el("h1", { class: "small" }, "Paragrafer som kan legge en plikt på kommunen"),
    el("p", { class: "lead" }, number(body.page.candidates) + " paragrafer i " + number(body.page.laws) + " lover er funnet av et program som leter etter «kommunen skal», «kommunestyret skal», «barnevernstjenesten skal» og lignende. Ingen av dem er validert av en person. Listen er et utkast til gjennomgang, ikke en oversikt over pliktene."),
    caveats(body), wrap);
  foot(body);
}
async function dutiesDocument(id) {
  const [doc, body] = await Promise.all([api("/documents/" + enc(id), { brief: 1 }), all("/documents/" + enc(id) + "/duties")]);
  const d = doc.data, groups = new Map();
  for (const r of body.data) { const key = r.chapter_title || "Uten kapitteloverskrift"; if (!groups.has(key)) groups.set(key, []); groups.get(key).push(r); }
  visit(short(docName(d.title, d.short_title), 24) + " · pliktkandidater");
  show(trailBar(), el("p", {}, el("span", { class: "tag draft" }, "Første utkast"), notReviewed()),
    el("p", { class: "overline" }, "Paragrafer som kan legge en plikt på kommunen"), el("h1", { class: "small" }, docName(d.title, d.short_title)),
    el("p", { class: "lead" }, number(body.data.length) + " av " + number(d.sections) + " paragrafer er kandidater. Setningen programmet reagerte på, står under hver. Ingen er validert av en person."),
    el("p", {}, link("document/" + enc(id), "Åpne loven"), " · ", link("duties", "Tilbake til alle lover")),
    caveats(body),
    [...groups].map(([chapter, rows]) => el("section", { class: "group" }, el("h3", {}, chapter), el("ul", { class: "list" }, rows.map(dutyItem)))));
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
  const withForms = body.data.some(r => r.forms !== null && r.forms !== undefined) || body.provenance.some(p => p.input === "forms");
  visit("Hva henger det mest på");
  show(trailBar(), el("p", {}, el("span", { class: "tag draft" }, "Første utkast"), withForms ? licenceNotConfirmed() : null),
    el("p", { class: "overline" }, "Verdieksempel 4 · første steg mot forenkling"), el("h1", { class: "small" }, "Hva henger det mest på?"),
    el("p", { class: "lead" }, "Lover og forskrifter ordnet etter én telling om gangen, størst først. Tallene sier hvor mye som er knyttet til et dokument, ikke at det bør endres."),
    el("p", { class: "soft" }, "En forskrift med hjemmel i et dokument er også et dokument som viser til det. Det første tallet er derfor en del av det andre; de to kan ikke legges sammen."),
    countChoice(kind ? "screening-" + kind : "screening", by, withForms, body.provenance.some(p => p.input === "kommune_duties")),
    el("p", {}, "Vis: ", kind ? link("screening/" + by, "alle") : el("strong", {}, "alle"), " · ", kind === "law" ? el("strong", {}, "bare lover") : el("a", { href: "#screening-law/" + by }, "bare lover"),
      " · ", kind === "forskrift" ? el("strong", {}, "bare forskrifter") : el("a", { href: "#screening-forskrift/" + by }, "bare forskrifter")),
    caveats(body), wrap);
  foot(body);
}
async function screeningDocument(id, by) {
  by = COUNTS[by] ? by : "regulations_under";
  const [doc, body] = await Promise.all([api("/documents/" + enc(id), { brief: 1 }), all("/documents/" + enc(id) + "/screening", { by })]);
  const d = doc.data, withForms = body.data.some(r => r.forms !== null && r.forms !== undefined);
  visit(short(docName(d.title, d.short_title), 26) + " · tellinger");
  show(trailBar(), el("p", {}, el("span", { class: "tag draft" }, "Første utkast"), withForms ? licenceNotConfirmed() : null),
    el("p", { class: "overline" }, "Tellinger per paragraf"), el("h1", { class: "small" }, docName(d.title, d.short_title)),
    el("p", { class: "lead" }, number(body.data.length) + " av " + number(d.sections) + " paragrafer har minst én telling. Paragrafer uten noen telling står ikke i listen."),
    el("p", { class: "soft" }, "En forskrift med hjemmel i en paragraf er også et dokument som viser til den. Det første tallet er derfor en del av det andre; de to kan ikke legges sammen."),
    el("p", {}, link("document/" + enc(id), "Åpne dokumentet"), " · ", link("screening/" + by, "Tilbake til alle dokumenter")),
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
const commentLicence = body => [...new Set(body.provenance.map(p => p.attribution + ". Lisens: " + (p.licence_verified ? (p.licence || "ikke oppgitt") + " (bekreftet)."
  : (p.licence || "ikke oppgitt").replace(/\s*\(.*\)$/, "") + " (" + licenceNote(p.licence) + ").")))].join(" ");
const issuersOf = rows => [...new Set(rows.map(r => r.issuer))].map(i => i + "s").join(" og ");
function commentsBlock(body) {
  const rows = body.data;
  return el("section", { class: "group", id: "liste-kommentar", tabindex: "-1", "aria-label": issuersOf(rows) + " kommentar" },
    el("h3", {}, issuersOf(rows) + (rows.length > 1 ? " kommentarer " : " kommentar "), el("span", { class: "tag draft" }, "Direktoratets tolkning"), licenceNotConfirmed()),
    el("p", { class: "soft" }, "Teksten under er direktoratets egen tolkning av paragrafen, med direktoratets egne ord, uendret og uforkortet. ",
      "Den er ikke lovens tekst og ikke dette prosjektets syn. ", commentLicence(body)),
    rows.map(c => el("article", { class: "comment" },
      el("p", {}, "Fra rundskrivet ", el("a", { href: c.page_url, rel: "noopener" }, c.rundskriv_title || c.rundskriv), c.chapter_heading ? ", " + c.chapter_heading : null, " · ",
        c.last_changed ? "Siste faglige endring " + day(c.last_changed) : "Siste faglige endring er ikke oppgitt", " · ",
        el("a", { href: c.section_url, rel: "noopener" }, "Les kommentaren hos " + c.issuer)),
      c.comment.length > LONG_COMMENT
        ? el("details", { class: "lawtext" }, el("summary", {}, "Vis hele kommentaren (" + number(c.comment.length) + " tegn)"), el("div", { class: "text" }, c.comment))
        : el("div", { class: "text" }, c.comment))),
    caveats(body));
}
// On a law's page: how many of its sections have a comment, and a link to each.
function commentedSections(body) {
  const rows = body.data, seen = new Set();
  const sections = rows.filter(r => !seen.has(r.section_id) && seen.add(r.section_id));
  return el("section", { class: "group", id: "liste-kommentar", tabindex: "-1", "aria-label": "Paragrafer med kommentar fra direktoratet" },
    el("h3", {}, "Paragrafer med " + issuersOf(rows) + " kommentar (" + number(sections.length) + ") ", el("span", { class: "tag draft" }, "Direktoratets tolkning"), licenceNotConfirmed()),
    el("p", { class: "soft" }, number(sections.length) + (sections.length === 1 ? " paragraf" : " paragrafer") + " i dokumentet har en kommentar fra " + [...new Set(rows.map(r => r.issuer))].join(" og ") +
      " i et rundskriv «med kommentarer». Kommentaren står med direktoratets egne ord på siden for paragrafen. Den er direktoratets tolkning, ikke lovens tekst og ikke dette prosjektets syn. ", commentLicence(body)),
    el("ul", { class: "list" }, sections.map(r => el("li", {}, link("section/" + enc(r.section_id), sectionName(r.section_number) + (sectionOwnTitle(r.section_number, r.section_title) ? " " + sectionOwnTitle(r.section_number, r.section_title) : "")),
      r.last_changed ? el("span", { class: "tag", style: "margin-left:8px" }, "siste faglige endring " + day(r.last_changed)) : null))));
}
