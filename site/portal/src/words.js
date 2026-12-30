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
// A word meets a name's word when it is it, also with an ending ("barnehagen", "barnehageloven", "programmet"), begins it
// (four letters or more, so that "tid" is not "tidlig"), or stands inside it (six or more, so that "eldre" is not found in
// "foreldre"). Who a service is for is met by whole words alone: "skole" is not "skolestart".
const ENDING = /^(?:e?n|e?t|a|e?r|e?ne|s|met|mer|mene|s?lov(?:en|a)?|s?plass(?:en|er)?)$/;
const isWord = (asked, word) => word === asked || (word.length >= 6 && asked.startsWith(word) && ENDING.test(asked.slice(word.length)));
const lineOf = word => SAME_SERVICE.find(([said]) => said.includes(ALSO_WRITTEN[word] || word)) || null;
