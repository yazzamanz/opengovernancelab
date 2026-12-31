// ---- everyday words and endings for a search, shared by the portal's search (find.js) and the table search of /tvilling/ (issue #1302) ----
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
// The same for the state's services, which only the table of /tvilling/ has. Added on 30 Dec 2026 by a builder session (AI), issue #1302, under the same
// marks: the state's service is named Dagpenger and is for "arbeidsledige", and nobody who knows the field has checked the line.
const SAME_STATE_SERVICE = [
  [["arbeidsløs", "arbeidsløse"], ["dagpenger"]],
];
// ---- everyday words for a form (issue #1008) ----
// A third list, for the filters on forms (#forms and the workbench for a business). It is a DRAFT too, written by an AI agent for an outside contributor on
// 31 Dec 2026. Nobody who knows the field has checked it. The word on the right is the one the titles in Oppgaveregisteret use; that the two mean the same
// is the agent's own reading. A line never hides what the word's own letters find, and the page says so when a line gave a row.
const FORM_WORDS = { generated_by: "Claude Fable 5.2", written_on: "2026-12-31", review_status: "unreviewed", source: "the titles of the forms in Oppgaveregisteret; the pairing is the agent's own reading" };
const SAME_FORM_WORD = { mva: "merverdiavgift", moms: "merverdiavgift", sykemeldt: "sykmeldt" };
// How a reader's text reads with the list: null when no word of it is on the list, else the text with those words changed, and the pairs that were used.
function formWords(text) {
  const words = String(text || "").trim().toLowerCase().split(/\s+/).filter(Boolean), used = [...new Set(words.filter(w => SAME_FORM_WORD[w]))];
  return used.length ? { text: words.map(w => SAME_FORM_WORD[w] || w).join(" "), used: used.map(w => [w, SAME_FORM_WORD[w]]) } : null;
}
// What the page says where the list gave a row: the words, that the list is AI's, by which model and on which day, and that nobody has validated it.
const formWordsSaid = also => "Søket leste " + also.used.map(([w, x]) => "«" + w + "» som «" + x + "»").join(" og ") + ", etter en liste over hverdagsord laget av KI ("
  + FORM_WORDS.generated_by + ", " + FORM_WORDS.written_on.split("-").reverse().map(Number).join(".") + "). Ikke validert.";
// A word meets a name's word when it is it, also with an ending ("barnehagen", "barnehageloven", "programmet"), begins it
// (four letters or more, so that "tid" is not "tidlig"), or stands inside it (six or more, so that "eldre" is not found in
// "foreldre"). Who a service is for is met by whole words alone: "skole" is not "skolestart".
const ENDING = /^(?:e?n|e?t|a|e?r|e?ne|s|met|mer|mene|s?lov(?:en|a)?|s?plass(?:en|er)?)$/;
const isWord = (asked, word) => word === asked || (word.length >= 6 && asked.startsWith(word) && ENDING.test(asked.slice(word.length)));
const lineOf = word => SAME_SERVICE.find(([said]) => said.includes(ALSO_WRITTEN[word] || word)) || null;
