// ---- which service meets each duty, and which duties we found none for (issue #641) ----
// Read by AI from the words of the section; no row is validated. "Vi fant ingen tjeneste" is about our own list, and never says that a kommune fails the duty.
const DUTY_ASKS = { service: "en tjeneste til en bruker", how: "hvordan en tjeneste eller sak skal behandles", own: "noe kommunen gjør for sin egen del", not_a_duty: "ingen plikt på kommunen" };
const DUTY_ASKS_MEANS = { service: "innbyggere, bedrifter eller foreninger får noe eller kan be om noe", how: "for eksempel frister, vedtak og hvem som skal høres",
  own: "for eksempel organisering, budsjett og planer", not_a_duty: "KI mener at paragrafen ikke pålegger kommunen noe, selv om den står på en av listene over kandidater" };
const NO_SERVICE = "Vi fant ingen tjeneste";
const servicesMeeting = r => r.services.map((s, i) => [i ? ", " : "", link("service-type/" + enc(s.id), s.label)]);
const dutyServiceRemark = r => !r.agreed ? "to KI-lesere var uenige" : r.unsure ? "KI er usikker" : "";
// Who read it, once for all the rows shown: the models and the day are the same words as in the row's own mark.
const dutyServiceBy = rows => [...new Set(rows.map(r => r.generated_by.model + " " + r.generated_by.version + " og " + r.also_read_by.model + " " + r.also_read_by.version + ", " + day(r.written_on)))].join("; ");
const dutyLaw = r => docName(r.document_title, r.document_short_title);
// What a reader may choose to see. The first is what the page is for.
const DUTY_SHOWN = [["none", "Tjenester vi ikke fant på listen vår", r => r.sort === "service" && !r.services.length], ["service", "Tjenester vi fant på listen vår", r => r.sort === "service" && r.services.length > 0],
  ["how", "Hvordan en tjeneste eller sak skal behandles", r => r.sort === "how"], ["own", "Det kommunen gjør for sin egen del", r => r.sort === "own"],
  ["not_a_duty", "Paragrafer der KI ikke fant noen plikt", r => r.sort === "not_a_duty"], ["all", "Alle", () => true]];
function dutyServiceTable(rows, first) {
  const chosen = el("select", { id: "plikt-tjeneste-vis" }, DUTY_SHOWN.map(([key, words, on]) => el("option", { value: key, selected: key === first ? "" : null }, words + " (" + number(rows.filter(on).length) + ")")));
  const table = dataTable("Paragrafer i lov som kan legge en plikt på kommunen, og tjenestene som svarer på dem. Lest av KI. Ingen rad er validert av en person. De KI er sikrest på, står først.", [
    { head: "Det loven ber om", value: r => r.what || DUTY_ASKS[r.sort] },
    { head: "Tjeneste", value: r => r.services.map(s => s.label).join(", ") || (r.sort === "service" ? NO_SERVICE : ""), cell: r => r.services.length ? servicesMeeting(r) : r.sort === "service" ? el("strong", {}, NO_SERVICE) : "–" },
    { head: "Paragraf", value: r => dutyLaw(r) + " " + sectionLabel(r.section_number, r.section_title), cell: r => [link("section/" + enc(r.section_id), sectionLabel(r.section_number, r.section_title)), el("div", { class: "soft" }, dutyLaw(r))] },
    { head: "Ordene i paragrafen", value: r => r.quote, cell: r => "«" + r.quote + "»" },
    { head: "Status", value: r => "Ikke validert " + dutyServiceRemark(r), cell: r => [notReviewed(), dutyServiceRemark(r) ? el("div", { class: "soft" }, dutyServiceRemark(r)) : null] },
  ], [...rows].sort((a, b) => a.unsure - b.unsure), { id: "plikt-tjeneste", label: "Avgrens på lov, tjeneste eller ord", hint: "f.eks. barnehage", keep: r => DUTY_SHOWN.find(([key]) => key === chosen.value)[2](r),
    extra: [el("label", { for: "plikt-tjeneste-vis" }, "Vis", chosen)], empty: "Ingen paragrafer passer med det du har valgt." });
  chosen.addEventListener("change", table.redraw);
  return table;
}
// The counts, with what each kind means. They are added up by nobody: each section is in one row, and the rows are all of them.
const dutyServiceCounts = p => el("div", { class: "figures-wrap" }, el("table", { class: "figures explained" },
  el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Hva KI mener paragrafen ber om"), el("th", { scope: "col" }, "Paragrafer"))),
  el("tbody", {}, ["service", "how", "own", "not_a_duty"].map(s => el("tr", {}, el("th", { scope: "row" }, DUTY_ASKS[s], " ", el("span", { class: "soft" }, DUTY_ASKS_MEANS[s])), el("td", {}, number(p[s])))))));
async function dutyServicesView(of) {
  const body = await everyRow("/duty-services", of ? { document: of } : {}), rows = body.data, p = body.page, law = of && rows.length ? dutyLaw(rows[0]) : null;
  visit(law ? "Plikter og tjenester: " + short(law, 24) : "Plikter og tjenester");
  show(trailBar(), el("p", {}, el("span", { class: "tag draft merke-ki" }, "Lest av KI"), notReviewed(), rows.length ? el("span", { class: "soft" }, " " + dutyServiceBy(rows) + ".") : null),
    el("p", { class: "overline" }, law || "Kommunens plikter i lov"), el("h1", { class: "small" }, "Hvilke plikter fant vi ingen tjeneste til?"),
    rows.length ? el("p", { class: "lead" }, number(p.service) + " av " + number(p.duties) + " paragrafer ber kommunen gi noen en tjeneste, slik KI leser dem. For ", el("strong", {}, number(p.service_not_found) + " av de " + number(p.service)),
      " fant vi ingen tjeneste på vår egen liste som dekker det loven ber om. Det betyr ikke at kommunene lar være å gi den: listen vår er et utkast og er ikke fullstendig.")
      : el("p", { class: "lead" }, "Ingen paragrafer i loven er koblet til tjenester i dataene våre."),
    of ? el("p", {}, link("document/" + enc(of), "Åpne loven"), " · ", link("duty-services", "Se alle lovene")) : el("p", {}, link("duties", "Se kandidatene til plikt, lov for lov"), " · ", link("service-types", "Se listen over tjenester")),
    reviewIt(), caveats(body), rows.length ? [el("h2", { class: "small" }, "Paragraf for paragraf"), dutyServiceTable(rows, p.service_not_found ? "none" : "all"), el("h2", { class: "small" }, "Alle paragrafene, etter hva de ber om"), dutyServiceCounts(p)] : null);
  foot(body);
}
// On a section's own page.
function dutyServiceBlock(found) {
  const r = found.data[0];
  return el("section", { class: "group", id: "liste-plikt-tjeneste", tabindex: "-1", "aria-label": "Tjenesten som svarer på plikten" },
    el("h3", {}, "Hvilken tjeneste svarer på plikten? ", el("span", { class: "tag draft merke-ki" }, "Lest av KI"), notReviewed()),
    el("p", {}, "KI mener at paragrafen gjelder " + (r.sort === "service" ? "en tjeneste kommunen skal gi: " + r.what + ". " : r.sort === "not_a_duty" ? "noe annet enn en plikt for kommunen. " : DUTY_ASKS[r.sort] + ". "),
      r.services.length ? ["Tjenester på listen vår: ", servicesMeeting(r), "."] : r.sort === "service" ? [el("strong", {}, NO_SERVICE), " på listen vår som dekker det. Det betyr ikke at kommunene lar være å gi den."] : null),
    el("p", { class: "soft" }, "Ordene i paragrafen: «" + r.quote + "»"), el("p", { class: "soft" }, r.mark, " ", link("duty-services/" + enc(r.document_id), "Se alle pliktene i loven")), caveats(found));
}
// One line on a law's own page, and on its page of candidates.
const dutyServiceLine = (found, id) => !found || !found.page.duties ? null : el("p", {}, el("span", { class: "tag draft merke-ki" }, "Lest av KI"), notReviewed(), " ",
  found.page.service ? number(found.page.service) + (found.page.service === 1 ? " paragraf" : " paragrafer") + " i loven ber kommunen gi en tjeneste. " + (found.page.service_not_found ? "For " + number(found.page.service_not_found) + " av dem fant vi ingen tjeneste på listen vår. " : "Vi fant en tjeneste til alle. ") : "KI fant ingen paragraf i loven som ber kommunen gi en tjeneste. ",
  el("span", { class: "soft" }, dutyServiceBy(found.data) + ". "), link("duty-services/" + enc(id), "Se plikter og tjenester i loven"));
// Every row of the law, so that the line names all who read it. Without a law only one row: then the question is just whether the build has any.
const dutyServicesOf = id => (id ? everyRow("/duty-services", { document: id }) : api("/duty-services", { limit: 1 })).catch(notThere);   // null when the build has none
