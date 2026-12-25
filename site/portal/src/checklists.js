// ---- DiBK's checklists for building permits (issue #637) ----
// Three things are kept apart, in words, where they stand: what DiBK wrote (the point and its legal basis, word for word), which
// place in the law KI read those words to name (a tie, not checked by anyone), and KI's analysis (the place seems to be about
// something else). KI never says that DiBK is wrong: it says what KI finds, with the section's own words beside it, and what it suggests.
const DIBK_LISTS = "https://sjekkliste-bygg.ft.dibk.no/";
// DiBK's own names for its types of application, as its page of the lists shows them ("Søknadstype"), read 24 Dec 2026 from the
// open answers that page is made from (https://sjekkliste-bygg-api.ft.dibk.no/checklist-api).
const APPLICATION_TYPES = { RS: "Søknad om rammetillatelse", ET: "Søknad om tillatelse i ett trinn", TA: "Søknad om tiltak uten ansvarsrett", IG: "Søknad om igangsettingstillatelse", ES: "Søknad om endring av tillatelse",
  MB: "Søknad om midlertidig brukstillatelse", FA: "Søknad om ferdigattest", NV: "Nabovarsel" };
// The services the lists are shown on, and what is said first on a service the lists are not made for.
const CHECKLIST_SERVICES = { "service_type:byggesaksbehandling": null,
  "service_type:forhaandskonferanse-i-byggesak": "Sjekklistene gjelder søknaden som kommer etter forhåndskonferansen. Dere kan bruke dem til å forberede møtet: Da ser dere hva søknaden blir kontrollert for." };
const PLACE_MARKS = { not_in_build: "Finnes ikke i teksten vi har", no_text: "Paragrafen er tom i teksten vi har", no_such_ledd: "Leddet finnes ikke i teksten vi har", local_plan: "Kommunens egen plan", outside: "Ikke i dataene våre" };
const lawOf = r => docName(r.document_title, r.document_short_title);
const andList = words => words.length < 2 ? words.join("") : words.slice(0, -1).join(", ") + " og " + words[words.length - 1];
const markedDoubts = p => p.doubts.filter(kiMarked);
const askProof = () => el("p", {}, "Kan du vise at KI tar feil, eller at KI har rett? ", el("a", { href: "#feedback" }, "Si fra"), " med en lenke til kilden.");

function checklistPlace(r) {   // one place in the law a legal basis names, as KI read it, with what the lookup found
  const where = r.section_number ? sectionName(r.section_number) : r.chapter ? "kapittel " + r.chapter : "", name = r.document_title ? (where ? where + " i " : "") + lawOf(r) : r.as_written;
  const known = r.section_id ? link("section/" + enc(r.section_id), name) : r.state === "in_build" && r.document_id ? link("document/" + enc(r.document_id), name) : name;
  return el("li", {}, known, PLACE_MARKS[r.state] ? el("span", { class: "tag" + (r.state === "local_plan" || r.state === "outside" ? "" : " warn"), style: "margin-left:8px" }, PLACE_MARKS[r.state]) : null,
    r.changed_after && r.changed_after.length ? el("div", { class: "soft" }, "Paragrafen er endret etter at punktet sist ble oppdatert: " + andList(r.changed_after.map(day)) + ".") : null);
}
function checklistPoint(p) {
  const places = p.readings.filter(r => r.review_status === "unreviewed"), asked = markedDoubts(p).length;
  return el("li", {}, el("strong", {}, p.number + " " + p.name), p.owner_name !== "DiBK" ? el("span", { class: "tag strong", style: "margin-left:8px" }, "Punkt fra " + p.owner_name) : null,
    asked ? el("span", { class: "tag warn", style: "margin-left:8px" }, "KI stiller spørsmål ved hjemmelen") : null,
    el("div", { class: "soft" }, "Sist oppdatert " + day(p.updated) + ". Type søknad: " + p.categories.map(c => APPLICATION_TYPES[c] || c).join(", ") + "."),
    p.basis.length ? el("div", {}, "Hjemmel, slik " + p.owner_name + " skriver den: ", p.basis.map((b, i) => [i ? "; " : "", b.link ? outside(b.link, b.as_written) : b.as_written])) : el("div", { class: "soft" }, p.owner_name + " oppgir ingen hjemmel."),
    places.length ? [el("div", {}, "Stedet hos oss, slik KI leser det: "), el("ul", {}, places.map(checklistPlace))] : null);
}
// What a proposal says beyond the section itself: " (tredje ledd)". Without it, a proposal of another ledd in the same section would say nothing.
function partOfPlace(words, number) {
  const at = number ? words.indexOf(number) : -1, rest = at < 0 ? words : words.slice(at + number.length).trim();
  return rest ? " (" + rest + ")" : "";
}
function checklistDoubt(p, d) {   // the publisher's words, the law's words, KI's analysis and KI's proposal, each under its own name
  const at = s => link("section/" + enc(s.section_id), sectionLabel(s.section_number, s.section_title) + " i " + lawOf(s));
  return el("li", {}, el("strong", {}, p.number + " " + p.name),
    el("p", {}, "Punktet og hjemmelen er skrevet av " + p.owner_name + (p.basis.length > 1 ? ". En av hjemlene er: " : ". Hjemmelen er: ") + d.basis_as_written + "."),
    el("p", {}, kiTag("analyse"), "KI mener: " + d.why_nb),
    d.section ? el("p", {}, el("strong", { class: "proof-mark proof-law" }, PROOF.law), ": ", quoted(d.quote), " ", at(d.section), ".") : null,   // the section's own words, which the build looked up
    el("p", {}, kiTag("forslag"), d.should_be ? ["KI foreslår: ", d.should_be_section ? [at(d.should_be_section), partOfPlace(d.should_be, d.should_be_section.section_number)] : d.should_be, "."] : "KI har ikke funnet et sted som passer bedre."));
}
// The box is drawn once for each model and day, and never for a doubt that does not say how it was made.
function checklistDoubts(points, about, id, keep = () => true) {
  const pairs = points.flatMap(p => markedDoubts(p).filter(keep).map(d => ({ p, d })));
  const groups = new Map();
  for (const x of pairs) { const key = JSON.stringify([x.d.generated_by, x.d.written_on]); groups.set(key, [...(groups.get(key) || []), x]); }
  return [...groups.values()].map((group, n) => {
    const first = group[0].d, others = [...new Set(group.map(x => x.d.checked_by && x.d.checked_by.model + " " + x.d.checked_by.version).filter(Boolean))], items = group.map(x => checklistDoubt(x.p, x.d)), SHOWN = 3;
    return kiBlock("analysis", first, { id: n ? null : id, about, short: "Analyse fra KI: KI stiller spørsmål ved " + number(group.length) + (group.length === 1 ? " hjemmel" : " hjemler") + " i sjekklistene. Ikke validert." },
      el("h3", {}, "Hjemler KI stiller spørsmål ved (" + number(group.length) + ")"),
      el("p", {}, "KI mener at stedet ser ut til å handle om noe annet enn det punktet spør om." + (others.length ? " En annen KI (" + others.join(", ") + ") ble spurt for seg og kom til det samme." : "") + " Kontroller hjemmelen før dere viser til den i et brev eller vedtak."),
      el("ul", { class: "ki-points" }, items.slice(0, SHOWN)),
      items.length > SHOWN ? el("details", {}, el("summary", {}, el("strong", {}, "Vis de " + number(items.length - SHOWN) + " andre")), el("ul", { class: "ki-points" }, items.slice(SHOWN))) : null, askProof());
  });
}
// What the filter lets through: words in the point, its theme, its number or its legal basis; one type of application; only those KI has a question about.
function checklistSeen(points, { words = "", type = "", doubted = false } = {}) {
  const needle = words.trim().toLowerCase();
  return points.filter(p => (!type || p.categories.includes(type)) && (!doubted || markedDoubts(p).length)
    && (!needle || [p.number, p.name, p.theme, p.owner_name, ...p.basis.map(b => b.as_written)].some(x => String(x || "").toLowerCase().includes(needle))));
}
function checklistFolds(points, open) {
  const themes = new Map();
  for (const p of points) themes.set(p.theme, [...(themes.get(p.theme) || []), p]);
  return [...themes].map(([theme, own]) => { const node = fold((theme || "Uten tema") + " (" + number(own.length) + ")", el("ul", { class: "list" }, own.map(checklistPoint))); if (open) node.setAttribute("open", ""); return node; });
}
function checklistTable(points) {
  const words = el("input", { type: "search", id: "sjekkpunkt-ord", autocomplete: "off" }), doubted = el("input", { type: "checkbox", id: "sjekkpunkt-ki" });
  const type = el("select", { id: "sjekkpunkt-type" }, el("option", { value: "" }, "Alle"), Object.entries(APPLICATION_TYPES).filter(([code]) => points.some(p => p.categories.includes(code))).map(([code, name]) => el("option", { value: code }, name)));
  const count = el("p", { class: "soft count", role: "status" }), list = el("div");
  const draw = () => {
    const asked = { words: words.value || "", type: type.value || "", doubted: Boolean(doubted.checked) }, seen = checklistSeen(points, asked);
    count.replaceChildren(number(seen.length) + " av " + number(points.length) + " punkter");
    list.replaceChildren(...(seen.length ? checklistFolds(seen, seen.length <= 10) : [el("p", {}, "Ingen punkter passer.")]));
  };
  words.addEventListener("input", draw); type.addEventListener("change", draw); doubted.addEventListener("change", draw);
  draw();
  return el("div", {}, el("div", { class: "tablebar not-in-note" }, el("label", { for: "sjekkpunkt-ord" }, "Søk i punktene", words), el("label", { for: "sjekkpunkt-type" }, "Type søknad", type),
    el("label", { class: "check", for: "sjekkpunkt-ki" }, doubted, "Bare punkter KI stiller spørsmål ved"), count), list);
}
const placesReadBy = points => aiWrote(points.flatMap(p => p.readings).map(r => ({ generated_by: r.generated_by, drafted: r.written_on })));
function checklistNode(data, id) {
  const points = data.points, others = new Map(), cited = points.filter(p => p.basis.length).length, asked = points.flatMap(markedDoubts).length;
  for (const p of points) if (p.owner_name !== "DiBK") others.set(p.owner_name, (others.get(p.owner_name) || 0) + 1);
  const own = points.length - [...others.values()].reduce((a, b) => a + b, 0), lost = points.flatMap(p => p.readings).filter(r => ["not_in_build", "no_text", "no_such_ledd"].includes(r.state)).length;
  const node = el("section", { class: "group", id: "sjekklister" }, el("h2", {}, "Sjekklister for byggesak"),
    CHECKLIST_SERVICES[id] ? el("p", { class: "lead" }, CHECKLIST_SERVICES[id]) : null,
    el("p", {}, "Direktoratet for byggkvalitet (DiBK) har " + number(own) + " punkter i sine nasjonale sjekklister for byggesak." + (others.size ? " Listene har også punkter fra " + andList([...others].map(([name, n]) => name + " (" + number(n) + ")")) + "." : "")
      + " " + number(cited) + " av de " + number(points.length) + " punktene oppgir en hjemmel." + (lost ? " " + number(lost) + (lost === 1 ? " sted" : " steder") + " de viser til, finnes ikke eller er tomt i teksten vi har." : "")),
    asked ? el("p", {}, kiTag("analyse"), "KI stiller spørsmål ved " + number(asked) + (asked === 1 ? " hjemmel" : " hjemler") + ": Stedet ser ut til å handle om noe annet enn det punktet spør om. ", notReviewed()) : null,
    checklistDoubts(points, "om hjemlene i sjekklistene for byggesak", "sjekklister-ki"),
    el("h3", {}, "Alle sjekkpunktene (" + number(points.length) + ")"),
    el("p", {}, "Punktene og hjemlene er kopiert ord for ord fra ", outside(DIBK_LISTS, "DiBKs side med sjekklistene"), "."),
    el("p", { class: "soft" }, notReviewed(), "Lenkene til paragrafene er laget av KI (" + placesReadBy(points) + "), som har lest hvilket sted hver hjemmel nevner."),
    checklistTable(points));
  return node;
}
async function checklistsOn(id) {   // null on a service without the lists, and when the build has none
  if (!(id in CHECKLIST_SERVICES)) return null;
  const body = await api("/building-checklists").catch(error => error && error.failed ? { failed: true } : null);
  if (!body) return null;
  if (body.failed) {   // told as a lost request, with a new try, and never as a service without checklists
    const node = notFetched("sjekklistene for byggesak", async () => { const now = await checklistsOn(id); now ? node.replaceWith(now.node) : node.remove(); });
    return { node };
  }
  return { body, node: el("div", {}, checklistNode(body.data, id), caveats(body)) };
}
// On a section's page: the points that name it, and what KI finds about that.
function sectionChecklist(body, section) {
  const points = body.data, items = points.map(checklistPoint), SHOWN = 8;
  return el("section", { class: "group", id: "liste-sjekkpunkter", tabindex: "-1", "aria-label": "Sjekkpunkter for byggesak" },
    el("h3", {}, "Sjekkpunkter for byggesak som viser til paragrafen (" + number(points.length) + ")"),
    el("p", { class: "soft" }, notReviewed(), "Punktene er kopiert ord for ord fra ", outside(DIBK_LISTS, "DiBKs sjekklister"), ". At de viser til denne paragrafen, har KI lest (" + placesReadBy(points) + ")."),
    checklistDoubts(points, "om sjekkpunkter som viser til paragrafen", null, d => d.section_id === section),
    el("ul", { class: "list" }, items.slice(0, SHOWN)), items.length > SHOWN ? el("details", { class: "more" }, el("summary", {}, "Vis de " + number(items.length - SHOWN) + " andre"), el("ul", { class: "list" }, items.slice(SHOWN))) : null,
    el("p", {}, link("service-type/service_type:byggesaksbehandling", "Se alle sjekklistene for byggesak")), caveats(body));
}
