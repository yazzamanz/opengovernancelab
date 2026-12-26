// ---- what the search finds beside the words of the law (issue #462) -------------------------------------------------
// The header has one search field, and a reader does not know that kommuner and services are not behind it. Above the word
// hits stand a kommune whose name is searched for, and services whose name or recipients hold the words. Nothing here is
// ranked by a model: a word is met by its letters, or by the short lists under.
//
// The two lists under are a DRAFT, written by an AI session (the UI session) on 22 Dec 2026; the commit names the model.
// Nobody who knows the field has checked them. The page says so where a line is used. The nynorsk words were looked up in
// Nynorskordboka (ordbokene.no) the same day. Which service an everyday word belongs to is the session's own reading of
// the names in our list of services, and has no other source. A line never hides what the word's own letters find.
const WORD_LISTS = { generated_by: "UI session (AI)", written_on: "2026-12-22", review_status: "unreviewed", source: "Nynorskordboka for the nynorsk words; the rest is the session's own reading" };
// The same word in nynorsk and in the bokmål our services and most laws are written in.
const ALSO_WRITTEN = { sjukeheim: "sykehjem", sjukeheimen: "sykehjem", sjukeheimar: "sykehjem", heimesjukepleie: "hjemmesykepleie", heimehjelp: "hjemmehjelp", heimeteneste: "hjemmetjeneste", heimetenesta: "hjemmetjenesten",
  skule: "skole", skulen: "skolen", skular: "skoler", byggeløyve: "byggetillatelse", skjenkeløyve: "skjenkebevilling", drikkevatn: "drikkevann", vatn: "vann", avlaup: "avløp", veg: "vei", vegen: "veien", vegar: "veier",
  aldersheim: "aldershjem", gamleheim: "gamlehjem", eldreomsorga: "eldreomsorgen", flyktningar: "flyktninger" };
// Everyday words for a service that is called something else here: [what a reader may write], [how a word in the name begins].
const SAME_SERVICE = [
  [["aldershjem", "gamlehjem", "eldrehjem"], ["sykehjem"]],
  [["eldreomsorg", "eldreomsorgen"], ["sykehjem", "helsetjenester i hjemmet", "dagaktivitetstilbud"]],
  [["hjemmehjelp", "hjemmesykepleie", "hjemmetjeneste", "hjemmetjenesten"], ["helsetjenester i hjemmet"]],
  [["skole", "skolen", "skoler"], ["grunnskoleopplæring"]],
  [["mobbing"], ["trygt og godt skolemiljø"]],
  [["lege", "legen", "fastlege", "fastlegen", "fastleger"], ["fastlegeordning"]],
  [["tannlege", "tannlegen"], ["den offentlige tannhelsetjenesten"]],
  [["helsesøster", "helsesykepleier"], ["helsestasjons-"]],
  [["byggesak", "byggesaker", "byggetillatelse"], ["behandling av byggesøknader", "forhåndskonferanse før byggesøknad"]],
  [["vei", "veien", "veier", "brøyting"], ["kommunale veier"]],
  [["vann", "drikkevann", "kloakk"], ["vannforsyning"]],
  [["søppel", "avfall", "renovasjon"], ["innsamling av husholdningsavfall"]],
  [["skjenkebevilling"], ["bevilling til skjenking"]],
  [["rus", "rusomsorg"], ["tjenester til personer med rusmiddelproblemer"]],
  [["nav", "sosialkontor"], ["økonomisk stønad", "kvalifiseringsprogram", "midlertidig botilbud", "opplysning, råd og veiledning"]],
  [["flyktning", "flyktninger", "integrering"], ["introduksjonsprogram", "opplæring i norsk"]],
  [["biblioteket"], ["folkebibliotek"]],
];
// Words that say nothing of which service is meant.
const SMALL_WORDS = new Set("alle andre denne dette eller etter for fra hva hvem hvor hvordan ikke ingen inn kan krav kommune kommunen kommuner kommunar kommunal kommunale lov loven lova med mot når plikt rett rettigheter skal som til ut ved være over under".split(" "));
// Words many services share. Beside a word that says more they find nothing alone: "byggesak dispensasjon" is not about kindergartens.
const SHARED_WORDS = new Set("barn unge voksne personer elever helse tjeneste tjenester tilbud plass hjelp støtte klage melding søknad tilsyn kontroll godkjenning tillatelse bevilling dispensasjon opplæring".split(" "));
const wordsIn = text => String(text || "").toLowerCase().split(/[^\p{L}\p{N}-]+/u).filter(Boolean);
const tellingWords = q => [...new Set(wordsIn(q))].filter(w => w.length >= 3 && !SMALL_WORDS.has(w));
// A word meets a name's word when it is it, also with an ending ("barnehagen", "barnehageloven", "programmet"), begins it
// (four letters or more, so that "tid" is not "tidlig"), or stands inside it (six or more, so that "eldre" is not found in
// "foreldre"). Who a service is for is met by whole words alone: "skole" is not "skolestart".
const ENDING = /^(?:e?n|e?t|a|e?r|e?ne|s|met|mer|mene|s?lov(?:en|a)?|s?plass(?:en|er)?)$/;
const isWord = (asked, word) => word === asked || (word.length >= 6 && asked.startsWith(word) && ENDING.test(asked.slice(word.length)));
const meets = (asked, word) => isWord(asked, word) || (asked.length >= 4 && word.startsWith(asked)) || (asked.length >= 6 && word.includes(asked));
const lineOf = word => SAME_SERVICE.find(([said]) => said.includes(ALSO_WRITTEN[word] || word)) || null;
function nameMeets(asked, label) {
  const line = lineOf(asked), word = ALSO_WRITTEN[asked] || asked;
  if (wordsIn(label).some(x => meets(word, x))) return "letters";
  return line && line[1].some(start => label.startsWith(start) || label.includes(" " + start)) ? "list" : null;
}
// The services, those with most of the reader's words in the name first, then the shortest name. The page says this order.
// The list decides which services are found and never which comes first.
function servicesFor(types, q) {
  const all = tellingWords(q), own = all.filter(w => !SHARED_WORDS.has(w)), asked = own.length ? own : all;
  const scored = types.map(t => {
    const label = t.label.toLowerCase(), inRecipients = wordsIn(t.recipients), inArea = wordsIn(t.area_label);
    const count = words => { const named = words.filter(w => nameMeets(w, label)); return { named: named.length, met: words.filter(w => named.includes(w) || inRecipients.some(x => isWord(ALSO_WRITTEN[w] || w, x)) || inArea.some(x => meets(ALSO_WRITTEN[w] || w, x))).length }; };
    const { named, met } = count(asked), whole = count(all);
    return { t, named, met, every: all.length > 0 && whole.met === all.length, also: whole.named, words: wordsIn(label).length };
  }).filter(s => s.named || s.every);   // found only by who it is for or by its area: then every word must be met
  const best = Math.max(0, ...scored.map(s => s.met));
  return scored.filter(s => s.met === best).sort((x, y) => y.also - x.also || x.words - y.words || x.t.label.localeCompare(y.t.label, "nb")).map(s => s.t);
}
// What the lists did for this search, in words: the reader sees that a link between the words was made, and by whom.
function readAs(services, q) {
  const said = tellingWords(q).filter(w => { const labels = services.map(t => t.label.toLowerCase()); return (ALSO_WRITTEN[w] || lineOf(w)) && labels.some(l => nameMeets(w, l)) && !labels.every(l => wordsIn(l).some(x => meets(w, x))); });
  return said.length ? el("p", { class: "soft" }, "Vi har selv koblet " + said.map(w => "«" + w + "»").join(" og ") + " til tjenester som heter noe annet. Koblingen er et utkast fra KI. ", notReviewed()) : null;
}
// A kommune is found by its whole name, or by the beginning of it from four letters on. SSB writes "Oslo - Oslove": each
// part is a name. Inside a longer search only a name with a capital letter counts, for "time" and "hole" are words too.
function kommunerFor(kommuner, q) {
  const names = k => k.name.toLowerCase().split(" - ");
  const whole = q.toLowerCase().replace(/(^|\s)kommune(n)?(?=\s|$)/g, " ").replace(/\s+/g, " ").trim();
  if (!whole) return [];
  const exact = kommuner.filter(k => names(k).includes(whole));
  if (exact.length) return exact;
  const starts = whole.length >= 4 ? kommuner.filter(k => names(k).some(n => n.startsWith(whole))) : [];
  if (starts.length) return starts.slice(0, 5);
  const capital = (q.match(/\p{Lu}[\p{L}-]+/gu) || []).map(w => w.toLowerCase());
  return whole.includes(" ") ? kommuner.filter(k => names(k).some(n => capital.includes(n))) : [];
}
async function allKommuner(areas) {
  const first = areas.find(a => a.cost_lines.length), rows = [];
  if (first) for (let after = null, start = true; start || after; start = false) {
    const part = await api("/service-areas/" + enc(first.id) + "/kommuner", { limit: 200, after });
    rows.push(...part.data.map(r => ({ code: r.region_code, name: r.region_name }))); after = part.page.next_after;
  }
  return rows;
}
// The services and kommuner of the build. A build without them gives empty lists; a request that did not get through is
// told in its own place and never read as "none".
async function lookBeside() {
  const [types, areas] = await Promise.all([api("/service-types").catch(notThere), api("/service-areas").catch(notThere)]);
  const labels = new Map((areas ? areas.data : []).map(a => [a.id, a.label]));
  return { types: types ? types.data.map(t => ({ ...t, area_label: labels.get(t.service_area_id) || "" })) : [], areas: areas ? areas.data : [], kommuner: areas ? await allKommuner(areas.data) : [] };
}
const FEW = 5;
function besideBlock(found, q) {
  const kommuner = kommunerFor(found.kommuner, q), services = servicesFor(found.types, q);
  if (!kommuner.length && !services.length) return null;
  const item = t => el("li", {}, link("service-type/" + enc(t.id), t.label), t.recipients ? el("div", { class: "soft" }, "For: " + t.recipients) : null, t.area_label && t.area_label !== t.label ? el("div", { class: "soft" }, "Tjenesteområde: " + t.area_label) : null);
  const rest = services.slice(FEW);
  return el("div", { class: "beside" },
    kommuner.length ? el("section", { "aria-labelledby": "funn-kommune" }, el("h2", { id: "funn-kommune" }, kommuner.length > 1 ? "Kommuner" : "Kommune"),
      el("ul", { class: "list" }, kommuner.map(k => el("li", {}, link("kommune/" + enc(k.code), k.name), el("div", { class: "soft" }, "Oppgaver, kostnader og endringer i kommunen"))))) : null,
    services.length ? el("section", { "aria-labelledby": "funn-tjenester" }, el("h2", { id: "funn-tjenester" }, "Tjenester"),
      el("p", { class: "soft" }, "Fra vår liste over tjenester og paragrafene bak dem. ", typesByAi(services), services.length > 1 ? " De med flest av ordene dine i navnet står først, så de korteste navnene." : null), readAs(services, q),
      el("ul", { class: "list" }, services.slice(0, FEW).map(item)),
      rest.length ? el("details", {}, el("summary", {}, "Vis " + number(rest.length) + " til"), el("ul", { class: "list" }, rest.map(item))) : null) : null);
}
// Word hits, but no service and no kommune: one line says so, with the ways on.
const nothingBeside = () => el("p", { class: "soft" }, "Vi fant ingen tjeneste eller kommune med disse ordene. ", link("service-types", "Se alle tjenestene"), " · ", link("kommune", "Finn en kommune"));
// No word hits: what to try, and, when nothing stands above either, the ways in. Never a dead end.
function noHits(where, q, areas, near, sectionsOnly) {
  const words = tellingWords(q), again = [...words.filter(w => ALSO_WRITTEN[w]).map(w => ALSO_WRITTEN[w]), ...(wordsIn(q).length > 1 ? words.filter(w => !ALSO_WRITTEN[w]) : [])];
  return el("div", { class: "nohits" },
    el("p", {}, "Ingen treff. Søket i lovteksten finner ord slik de er skrevet der, på bokmål eller nynorsk, og gjetter ikke på andre former. En stjerne til slutt finner ord som begynner slik." + (sectionsOnly ? " Vedlegg og annen tekst utenfor paragrafene er ikke med i dette søket." : "")),
    again.length ? el("p", {}, again.length > 1 ? "Prøv ett ord om gangen: " : "Prøv også ", again.map((w, i) => [i ? ", " : "", link("search/" + where + "/" + enc(w), "«" + w + "»")]), ".") : null,
    near ? null : el("p", {}, "Eller velg herfra:"),
    near ? null : el("ul", { class: "list" }, areas.map(a => el("li", {}, link("service-area/" + enc(a.id), a.label))),
      el("li", {}, link("service-types", "Alle tjenestene, med paragrafene bak")), el("li", {}, link("kommune", "Finn en kommune")), el("li", {}, link("lover", "Lover og forskrifter"))));
}
