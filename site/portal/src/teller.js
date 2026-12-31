// ---- which pages are opened (issue #839) -------------------------------------------------------------------------------
// Counts views, never people. For each page the reader opens, its kind (a name from the router) and, where the page is about one
// kommune, that kommune's number go to /api/teller on this site's own address. What was searched for, which section or law was
// read, and which kommune the reader has chosen as their own are never sent. netlify/lib/teller.mjs says what is kept,
// and how a view from a kommune's own network is known.
// When nothing is sent stands in counter.js, which the page at /tvilling/ uses too.
const NO_COUNT = "ikke-tell";
const KOMMUNE_PAGES = ["arbeidsbenk", "farekart", "folkevalgt", "kommune", "krav", "lovendringer", "produksjon", "service-area-kommune"];   // those whose address can hold a kommune's number
const COUNTED_PARTS = { "for": Object.keys(ROLES), arbeidsbenk: ["horing", "skjema", "paragraf", "stortinget", "naering", "motet", "jurist", "departement", "bedrift", "innbygger"] };
const teller = (() => {
  const tell = viewCounter(() => keep.get(NO_COUNT));
  return {
    // What is told of a page: its kind and, on some, the kommune. The rest of the address stays here.
    view(name, args) {
      const part = COUNTED_PARTS[name] && COUNTED_PARTS[name].includes(args[0]) ? name + "/" + args[0] : name || "front";
      const kommune = KOMMUNE_PAGES.includes(name) ? args.find(a => /^\d{4}$/.test(a)) : null;
      return { page: part, ...(kommune ? { kommune } : {}) };
    },
    opened(name, args) {
      tell(this.view(name, args));
    },
  };
})();
// On the page "Personvern": the reader's own no, kept in the browser.
function sayNoToCounting() {
  const box = el("input", { type: "checkbox", id: "ikke-tell" }), says = el("p", { role: "status" });
  box.checked = !!keep.get(NO_COUNT);
  box.addEventListener("change", () => { keep.set(NO_COUNT, box.checked ? "ja" : ""); says.textContent = box.checked ? "Sidene du åpner i denne nettleseren, telles ikke." : "Sidene du åpner i denne nettleseren, telles."; });
  return el("div", {}, el("p", {}, el("label", { for: "ikke-tell" }, box, " Ikke tell sidene jeg åpner i denne nettleseren")), says);
}

// ---- "Hva leses mest" ----
const PAGE_WORDS = {
  front: "Forsiden", accuracy: "Hvor godt koblingene treffer", arbeidsbenk: "Arbeidsbenken for kommunen", assistant: "Ta med til en KI-assistent", bidra: "Bidra", "build-basis": "Byggegrunnlag for tjenester",
  catalogue: "Tjenestekatalogen", "changed-doc": "Endringer i én lov eller forskrift", "changed-sections": "Endrede paragrafer", changes: "Sist endrede lover og forskrifter", decision: "En beslutning i kommunen",
  departementer: "Departementene", document: "En lov eller forskrift", duties: "Kommunens plikter", "duties-doc": "Pliktene i én lov", "duty-services": "Plikter og tjenester", "eu-act": "En EU-rettsakt",
  farekart: "Farekartet", folkevalgt: "Kommunen, for folkevalgte", form: "Et skjema", formotet: "Før møtet i kommunestyret", forms: "Skjemaer", "forms-outside": "Skjemaer med hjemmel utenfor dataene",
  horinger: "Høringer", "kommende-endringer": "Kommende regelendringer", kommune: "En kommunes side", "kommune-lokalt": "Skjemaer og forskrifter i en kommune", konsekvens: "Hvis en bestemmelse endres", "kor-duty": "En rapporteringsplikt", "kostra-functions": "KOSTRA-funksjoner", krav: "Lovkrav til et tjenesteområde",
  lab: "Lovlab", landet: "Hele landet", "law-decision": "Et lovvedtak", "law-decisions": "Stortingets lovvedtak", lesertall: "Hva leses mest", losninger: "Løsninger for hver tjeneste", lovendringer: "Lovendringer", lover: "Lover", "more-duties": "Flere mulige plikter",
  "mulige-feil": "Feil i lovverket", "om-dataene": "Om dataene", "om-prosjektet": "Om prosjektet", "outdated-references": "Mulige utdaterte henvisninger", personvern: "Personvern", produksjon: "Hva tjenestene koster å drive",
  regelide: "Tjenester i Regel-IDE", reporting: "Rapportering", screening: "Hva som viser til lover og forskrifter", "screening-doc": "Hva som viser til ett dokument", "screening-forskrift": "Hva som viser til forskrifter",
  "screening-law": "Hva som viser til lover", search: "Søk", section: "En paragraf", "service-area": "Et tjenesteområde", "service-area-kommune": "Et tjenesteområde i én kommune", "service-areas": "Tjenesteområder",
  "service-type": "En tjeneste", "service-types": "Tjenester", simnorge: "SIM Norge", "slik-er-det-bygget": "Slik er det bygget", supervision: "Tilsyn", tilgjengelighet: "Tilgjengelighetserklæring", utforsk: "Utforsk",
  "arbeidsbenk/horing": "Arbeidsbenken for høringer", "arbeidsbenk/skjema": "Arbeidsbenken for skjemaer", "arbeidsbenk/paragraf": "Arbeidsbenken for en paragraf", "arbeidsbenk/stortinget": "Arbeidsbenken for stortingspolitikk",
  "arbeidsbenk/naering": "Arbeidsbenken for næringsrådgivning", "arbeidsbenk/motet": "Arbeidsbenken for kommunalpolitikk", "arbeidsbenk/jurist": "Arbeidsbenken for juss og internkontroll", "arbeidsbenk/departement": "Arbeidsbenken for statlig styring",
  "arbeidsbenk/bedrift": "Arbeidsbenken for bedriftsledelse", "arbeidsbenk/innbygger": "Arbeidsbenken for rettigheter og tjenester",
  // The surfaces at /tvilling/, as telling.js there names them
  "ny/tvillingen": "Ny flate: Tvillingen", "ny/borgerreisen": "Ny flate: Borgerreisen", "ny/lover": "Ny flate: Lover og forskrifter", "ny/lovendringer": "Ny flate: Endringer i lovverket", "ny/stortinget": "Ny flate: I Stortinget",
  "ny/feil": "Ny flate: Feil i lovverket", "ny/landet": "Ny flate: Landet", "ny/forenkling": "Ny flate: Forenkle", "ny/forbedring": "Ny flate: Alle forbedringer", "ny/forbedring-sak": "Ny flate: En forbedring", "ny/prototyper": "Ny flate: Prototyper", "ny/lovlab": "Ny flate: Lovlab",
  "ny/tjenester": "Ny flate: Tjenester", "ny/skjemaer": "Ny flate: Skjemaer", "ny/losninger": "Ny flate: Løsninger", "ny/forvaltningen": "Ny flate: Forvaltningen", "ny/departement": "Ny flate: Et departement", "ny/administrasjon": "Ny flate: Administrasjon",
  "ny/kommune": "Ny flate: Kommunene", "ny/krav": "Ny flate: Krav fra staten", "ny/min": "Ny flate: Min kommune", "ny/utvalg": "Ny flate: Et utvalg", "ny/simnorge": "Ny flate: SIM Norge",
};
const pageWords = page => page.startsWith("for/") && ROLES[page.slice(4)] ? "Startsiden for " + ROLES[page.slice(4)].name.toLowerCase() : PAGE_WORDS[page] || page;
const weekWords = period => "uke " + Number(period.slice(6)) + " i " + period.slice(0, 4);
const monthWords = period => new Date(period + "-15T12:00:00Z").toLocaleDateString("nb-NO", { month: "long", year: "numeric", timeZone: "UTC" });
async function readersView() {
  const movedOn = pageWatch();
  const none = { weeks: [], months: [] };
  const [counts, build, kommuner] = await Promise.all([fetch("/api/teller").then(r => r.ok ? r.json() : null).catch(() => null), api("/build"), api("/kommuner")]);
  if (movedOn()) return;
  const { weeks, months } = counts || none, names = new Map(kommuner.data.map(k => [k.region_code, k.region_name]));
  const table = (periods, words, before, caption, head, cell, id) => {
    const [now, last] = periods;
    if (!now) return null;
    const rows = Object.entries(now.views).filter(([key]) => id !== "kommuner" || names.has(key)).map(([key, views]) => ({ key, views, before: last ? last.views[key] : undefined }));
    if (!rows.length) return el("p", {}, "Ingenting ble åpnet minst 10 ganger i " + words(now.period) + ".");
    return dataTable(caption + " i " + words(now.period), [{ head, value: r => cell(r.key, true), cell: r => cell(r.key) }, { head: "Åpnet", number: true, value: r => r.views },
      ...(last ? [{ head: before, number: true, value: r => r.before, cell: r => r.before === undefined ? "under 10" : number(r.before) }] : [])], rows, { id, label: "Søk i listen", sort: 1, down: true });
  };
  const waits = words => el("p", {}, counts ? words : "Tallene kunne ikke hentes nå.");
  show(el("p", { class: "overline" }, "Om nettstedet"), el("h1", { class: "small" }, "Hva leses mest"),
    el("p", { class: "lead" }, "Her ser du hvilke sider som åpnes mest, og hvilke kommuner det leses om. Vi bruker tallene til å forbedre det folk faktisk bruker."),
    el("div", { class: "note", role: "note" }, el("strong", {}, "Tallene viser sider, ikke folk. "), "Vi vet ikke hvem som leser. At en kommunes side åpnes, betyr ikke at kommunen selv har åpnet den."),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Sidene"), table(weeks, weekWords, "Uken før", "Sider som ble åpnet minst 10 ganger", "Side", pageWords, "sider") || waits("Den første uken er ikke ferdig ennå. Tallene kommer på mandag.")),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Kommunene det leses om"), table(months, monthWords, "Måneden før", "Kommuner med sider som ble åpnet minst 10 ganger", "Kommune",
      (code, plain) => plain ? names.get(code) : link("kommune/" + code, names.get(code)), "kommuner") || waits("Den første måneden er ikke ferdig ennå. Tallene kommer den første dagen i neste måned.")),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Slik teller vi"), el("ul", {}, [
      "En side telles når den er åpnet fra Norge og leseren har rørt musen, skjermen eller tastaturet. Slik holder vi de fleste roboter utenfor, men ikke nødvendigvis alle.",
      "Åpner du samme side flere ganger mens nettstedet er åpent, telles den én gang.",
      "Tall under 10 vises ikke, og en uke eller måned vises først når den er over. Da kan ingen se et enkelt besøk.",
      "Vi teller også hvor mange sider som åpnes fra nettverk med en kommunes navn. De tallene kan komme fra én person i en liten kommune, så de vises ikke her.",
      "De nye flatene telles fra 31. desember 2026. For dem teller vi bare hvilken flate som åpnes, ikke hvilken kommune det gjelder.",
      "De enkle sidene for KI-er og demoene telles ikke.",
      "Den første uken og den første måneden er ikke hele, fordi tellingen startet underveis.",
      ].map(line => el("li", {}, line))), el("p", {}, el("a", { href: "#personvern" }, "Hva som lagres, og hvordan du sier nei"), ".")));
  foot(build);
  for (const line of view.querySelectorAll(".sources")) line.remove();   // foot names the sources of the data, and these counts are the site's own
}
