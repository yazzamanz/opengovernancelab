// ---- what the kommuner spend on each KOSTRA function, and which of the project's service types name it (issue #191) ----
// The figures are SSB's (table 12367, the whole country), in 1000 kroner as SSB gives them. The tie to a service type is the
// project's draft. SSB's own groups are sums over functions and stand apart; nothing here adds them to the functions.
const SSB_MARK = { ".": "ikke mulig å oppgi", "..": "tall mangler", "...": "tall kan ikke offentliggjøres", ":": "vises ikke av hensyn til personvern" };
const KOSTRA_SHOW = { all: "Alle funksjoner", described: "Med en tjenestetype", undescribed: "Ikke beskrevet ennå" };
// A sum can be below zero (income larger than spending); the unit is chosen by its size, so it reads as SSB's figure does.
const kostraKroner = thousands => (Number(thousands) < 0 ? "−" : "") + kroner(Math.abs(Number(thousands)));
function kostraFigure(name, r, field) {
  const value = r[field];
  if (value === null || value === undefined) {
    const mark = (r.ssb_marks || {})[field];
    return el("div", { class: "soft" }, name + ": ingen tall fra SSB" + (mark ? " (merket «" + mark + "»" + (SSB_MARK[mark] ? ", " + SSB_MARK[mark] : "") + ")" : "") + ".");
  }
  return el("div", {}, name + ": " + number(value) + " (1000\u00a0kr), det vil si " + kostraKroner(value) + ".");
}
function kostraItem(r) {
  return el("li", {}, el("strong", {}, r.gross_operating_expenditure && !/^17[0-3]$|^FGK1c$/.test(r.code) ? link("kostra-functions/" + enc(r.code), r.code + " " + r.label) : r.code + " " + r.label),
    kostraFigure("Netto driftsutgifter", r, "net_operating_expenditure"), kostraFigure("Brutto driftsutgifter", r, "gross_operating_expenditure"),
    r.kind === "group" ? null : r.service_types.length
      ? el("div", {}, "Tjenestetyper som nevner funksjonen: ", r.service_types.flatMap((t, i) => [i ? ", " : "", link("service-type/" + enc(t.id), t.label || t.id)]), " ", typesByAi(r.service_types))
      : el("div", { class: "soft" }, "Tjenestetype: ikke beskrevet ennå."));
}
async function kostraFunctionsView(shown) {
  if (kostraParts.has(shown)) return kostraParts.open(shown);   // one function, or one of SSB's areas, taken apart
  const body = await api("/kostra-functions");
  const { functions, groups, totals } = body.data;
  shown = KOSTRA_SHOW[shown] ? shown : "all";
  visit("KOSTRA-funksjoner");
  const year = totals.year || (functions[0] || {}).year;
  const updated = (functions[0] || groups[0] || {}).table_updated;
  const source = (functions[0] || groups[0] || {}).source_url;
  const rows = functions.filter(r => shown === "all" || (shown === "described" ? r.service_types.length : !r.service_types.length));
  const choose = el("select", { id: "kostra-vis", "aria-label": "Hvilke funksjoner som vises" },
    Object.entries(KOSTRA_SHOW).map(([key, words]) => el("option", { value: key, selected: key === shown ? "" : null }, words)));
  choose.addEventListener("change", () => { location.hash = "kostra-functions" + (choose.value === "all" ? "" : "/" + choose.value); });
  const share = totals.share_of_net_on_functions_with_a_service_type_pct;
  show(trailBar(), el("p", { class: "overline" }, "Brukere og kostnad"),
    el("h1", { class: "small" }, "Hva kommunene bruker på hver KOSTRA-funksjon, og hvilke tjenester prosjektet har beskrevet"),
    el("p", { class: "lead" }, "Kommunene i hele landet hadde " + kostraKroner(totals.net_operating_expenditure_1000_kr) + " i netto driftsutgifter på "
      + number(totals.functions) + " KOSTRA-funksjoner i regnskapsåret " + year + ". "
      + number(totals.functions_with_a_service_type) + " av funksjonene er nevnt av minst én av prosjektets tjenestetyper. På dem brukte kommunene "
      + kostraKroner(totals.of_which_on_functions_with_a_service_type) + (share === null || share === undefined ? "" : ", " + share.toLocaleString("nb-NO") + " prosent av summen") + "."),
    el("p", {}, el("strong", {}, "Dette er en telling i kroner, ikke en poengsum."), " Tallene er kommunenes regnskap, ikke budsjett, og sier ikke hva en tjeneste koster: en funksjon kan romme flere tjenester. Funksjonene står etter netto driftsutgifter, størst først."),
    el("p", {}, "Kilde: Statistisk sentralbyrå, tabell 12367", updated ? " (oppdatert av SSB " + day(updated) + ")" : "", ". ",
      source ? outside(source, "Tallene slik de ble hentet") : null),
    el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast"), " Koblingen fra en funksjon til en tjenestetype er prosjektets eget utkast. ", notReviewed(), " ",
      link("service-types", "Se alle tjenestetypene")),
    caveats(body),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Funksjonene (" + number(rows.length) + " av " + number(functions.length) + ")"),
      el("p", {}, el("label", { for: "kostra-vis" }, "Vis "), choose),
      rows.length ? el("ol", { class: "list" }, rows.map(kostraItem)) : el("p", { class: "soft" }, "Ingen funksjon passer valget.")),
    groups.length ? el("section", { class: "group" }, el("h2", { class: "small" }, "SSBs egne grupper av funksjoner (" + number(groups.length) + ")"),
      el("p", { class: "soft" }, "Dette er summer SSB selv har laget over flere funksjoner. De står for seg og er ikke lagt sammen med funksjonene over, og de er ikke med i summene øverst."),
      el("ul", { class: "list" }, groups.map(kostraItem))) : null,
    (totals.service_type_functions_not_in_the_table || []).length ? el("p", { class: "soft" }, "Tjenestetypene nevner også funksjonene "
      + totals.service_type_functions_not_in_the_table.join(", ") + ", som ikke er i SSBs tabell for kommunene. Fylkeskommunenes funksjoner er ikke i tabellen.") : null,
    el("p", { class: "soft" }, "Ikke med: fylkeskommunenes funksjoner, hvordan utgiftene på en funksjon fordeler seg på flere tjenester, og noen vurdering av hvilke tjenester som betyr mest utover kronene SSB teller."));
  foot(body);
}
