// ---- what the search finds beside the words of the law (issue #462) -------------------------------------------------
// The header has one search field, and a reader does not know that kommuner and services are not behind it. Above the word
// hits stand a kommune whose name is searched for, and services whose name or recipients hold the words. Nothing here is
// ranked by a model: a word is met by its letters, or by the short list under.
//
// Everyday words, and nynorsk, for what the services are called here. Written by hand and read by people like other
// curated text: each line is [what a reader may write], [how a word in the service's name begins]. A word that is in a
// service's name already needs no line. A line only says that the words are about the same service, never that they mean
// the same in the law.
const SAME_SERVICE = [
  [["sjukeheim", "sjukeheimen", "sjukeheimar", "sykeheim", "aldershjem", "aldersheim", "gamlehjem", "gamleheim", "eldrehjem", "omsorgsbolig", "omsorgsbustad"], ["sykehjem"]],
  [["eldreomsorg", "eldreomsorgen", "eldreomsorga", "eldre", "omsorg", "pleie"], ["sykehjem", "helsetjenester i hjemmet", "dagaktivitetstilbud"]],
  [["hjemmehjelp", "heimehjelp", "hjemmesykepleie", "heimesjukepleie", "hjemmetjeneste", "hjemmetjenesten", "heimeteneste", "heimetenesta"], ["helsetjenester i hjemmet"]],
  [["barnehageopptak", "barnehagedekning"], ["plass i barnehage"]],
  [["skole", "skolen", "skoler", "skule", "skulen", "skular"], ["grunnskoleopplæring", "skoleplass", "skoleskyss"]],
  [["mobbing"], ["trygt og godt skolemiljø"]],
  [["lege", "legen", "fastlege", "fastlegen", "fastleger"], ["fastlegeordning", "legevakt"]],
  [["tannlege", "tannlegen"], ["den offentlige tannhelsetjenesten"]],
  [["helsesøster", "helsesykepleier", "skolehelsetjenesten"], ["helsestasjons-"]],
  [["byggesak", "byggesaker", "byggesøknad", "byggeløyve", "byggetillatelse"], ["behandling av byggesøknader", "forhåndskonferanse før byggesøknad"]],
  [["vei", "veien", "veier", "veg", "vegen", "vegar", "brøyting"], ["kommunale veier"]],
  [["vann", "vatn", "drikkevann", "drikkevatn", "kloakk", "avlaup"], ["vannforsyning"]],
  [["søppel", "boss", "avfall", "renovasjon"], ["innsamling av husholdningsavfall"]],
  [["skjenkeløyve", "skjenkebevilling", "skjenking"], ["bevilling til skjenking"]],
  [["flyktning", "flyktninger", "flyktningar", "integrering"], ["introduksjonsprogram", "opplæring i norsk"]],
  [["bibliotek", "biblioteket"], ["folkebibliotek"]],
];
// Nynorsk and older words the law's text is searched for under another form: "sjukeheim" has no hit where "sykehjem" has.
const ALSO_WRITTEN = { sjukeheim: "sykehjem", sjukeheimen: "sykehjem", sjukeheimar: "sykehjem", sykeheim: "sykehjem", heimesjukepleie: "hjemmesykepleie", skule: "skole", skulen: "skolen", skular: "skoler", byggeløyve: "byggetillatelse", drikkevatn: "drikkevann" };
// Words that say nothing of which service is meant.
const SMALL_WORDS = new Set("alle andre denne dette eller etter for fra hva hvem hvor hvordan ikke ingen inn kan krav kommune kommunen kommuner kommunar kommunal kommunale lov loven lova med mot når plikt rett rettigheter skal som til ut ved være over under".split(" "));
const wordsIn = text => String(text || "").toLowerCase().split(/[^\p{L}\p{N}-]+/u).filter(Boolean);
const tellingWords = q => [...new Set(wordsIn(q))].filter(w => w.length >= 3 && !SMALL_WORDS.has(w));
// A word meets a name's word when it begins it, stands inside it (six letters or more, so that "eldre" is not found in
// "foreldre"), or is it with an ending: "barnehagen", "barnehageloven", "barnehageplass".
const ENDING = /^(?:e?n|e?t|a|e?r|e?ne|s|s?lov(?:en|a)?|s?plass(?:en|er)?)$/;
// A word of three letters is met whole ("SFO", "BPA"): "tid" is not "tidlig".
const begins = (asked, word) => word === asked || (asked.length >= 4 && word.startsWith(asked));
const meets = (asked, word) => begins(asked, word) || (asked.length >= 6 && word.includes(asked)) || (word.length >= 6 && asked.startsWith(word) && ENDING.test(asked.slice(word.length)));
const FAR = 99, placeIn = (line, label) => line[1].findIndex(start => label.startsWith(start) || label.includes(" " + start));
function servicesFor(types, q) {
  const asked = tellingWords(q);
  const scored = types.map(t => {
    const label = t.label.toLowerCase(), inLabel = wordsIn(label), inRecipients = wordsIn(t.recipients);
    const named = asked.filter(w => { const line = SAME_SERVICE.find(([said]) => said.includes(w)); return line ? placeIn(line, label) >= 0 : inLabel.some(x => meets(w, x)); });
    const met = asked.filter(w => named.includes(w) || inRecipients.some(x => begins(w, x)));
    // The order: the list's own, then the shortest name, which says least beside the word: "Plass i barnehage" before "Dispensasjon fra …".
    const place = Math.min(FAR, ...asked.map(w => { const line = SAME_SERVICE.find(([said]) => said.includes(w)); const at = line ? placeIn(line, label) : -1; return at < 0 ? FAR : at; }));
    return { t, named: named.length, met: met.length, place, words: inLabel.length };
  }).filter(s => s.named || (s.met && s.met === asked.length));   // found only by who it is for: then every word must be met
  const best = Math.max(0, ...scored.map(s => s.met));
  return scored.filter(s => s.met === best).sort((x, y) => y.named - x.named || x.place - y.place || x.words - y.words || x.t.label.localeCompare(y.t.label, "nb")).map(s => s.t);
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
  return { types: types ? types.data : [], areas: areas ? areas.data : [], kommuner: areas ? await allKommuner(areas.data) : [] };
}
const FEW = 5;
function besideBlock(found, q) {
  const kommuner = kommunerFor(found.kommuner, q), services = servicesFor(found.types, q);
  if (!kommuner.length && !services.length) return null;
  const item = t => el("li", {}, link("service-type/" + enc(t.id), t.label), t.recipients ? el("div", { class: "soft" }, "For: " + t.recipients) : null);
  const rest = services.slice(FEW);
  return el("div", { class: "beside" },
    kommuner.length ? el("section", { "aria-labelledby": "funn-kommune" }, el("h2", { id: "funn-kommune" }, kommuner.length > 1 ? "Kommuner" : "Kommune"),
      el("ul", { class: "list" }, kommuner.map(k => el("li", {}, link("kommune/" + enc(k.code), k.name), el("div", { class: "soft" }, "Oppgaver, kostnader og endringer i kommunen"))))) : null,
    services.length ? el("section", { "aria-labelledby": "funn-tjenester" }, el("h2", { id: "funn-tjenester" }, "Tjenester"),
      el("p", { class: "soft" }, "Fra vår liste over tjenester og paragrafene bak dem. ", notReviewed()),
      el("ul", { class: "list" }, services.slice(0, FEW).map(item)),
      rest.length ? el("details", {}, el("summary", {}, "Vis " + number(rest.length) + " til"), el("ul", { class: "list" }, rest.map(item))) : null) : null);
}
// No word hits: what to try, and, when nothing stands above either, the ways in. Never a dead end.
function noHits(where, q, areas, near) {
  const words = tellingWords(q), again = [...words.filter(w => ALSO_WRITTEN[w]).map(w => ALSO_WRITTEN[w]), ...(wordsIn(q).length > 1 ? words.filter(w => !ALSO_WRITTEN[w]) : [])];
  return el("div", { class: "nohits" },
    el("p", {}, "Ingen treff. Søket finner ord slik de er skrevet i teksten, på bokmål eller nynorsk, og gjetter ikke på andre former. En stjerne til slutt finner ord som begynner slik."),
    again.length ? el("p", {}, again.length > 1 ? "Prøv ett ord om gangen: " : "Prøv også ", again.map((w, i) => [i ? ", " : "", link("search/" + where + "/" + enc(w), "«" + w + "»")]), ".") : null,
    near ? null : el("p", {}, "Eller velg herfra:"),
    near ? null : el("ul", { class: "list" }, areas.map(a => el("li", {}, link("service-area/" + enc(a.id), a.label))),
      el("li", {}, link("service-types", "Alle tjenestene, med paragrafene bak")), el("li", {}, link("kommune", "Finn en kommune")), el("li", {}, link("lover", "Lover og forskrifter"))));
}
