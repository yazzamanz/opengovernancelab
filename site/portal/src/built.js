// ---- how the portal is built: what runs today, why, and what comes when it is outgrown -----------------------------------------
// The owner asked for it on 26 Dec 2026. docs/architecture.md ("What runs today, and why it is built this way") says the same in English, and
// ogl_publish.plainpages has a shorter form for readers without scripts (les/slik-er-det-bygget.html): what changes here changes in both.
// The model is named in the AI mark only, as on the page about the project (about.js).
const BUILT_TEXT = { written: "2026-12-26", model: "Claude Opus 5.6" };
// The store benchmark of 19 Dec 2026, medians of seven runs (docs/architecture.md, decision note 2). Written in seconds. The owner, 26 Dec 2026: the page need not refer to the architecture in the first sketch, so the third database of the test is in that note only.
const STORE_TEST = [
  ["Legge inn hele lovgrafen", "31,5 s", "9,5 s"],
  ["Finne forskriftene til én paragraf", "0,0005 s", "0,0002 s"],
  ["Finne forskriftene til én lov", "0,001 s", "46,8 s"],
  ["Følge endringer fra lov til lov", "0,0002 s", "0,02 s"],
  ["Finne paragrafene flest viser til", "0,3 s", "0,5 s"],
];
async function builtView() {
  const body = await api("/build").catch(() => null);
  const part = (title, ...nodes) => el("section", { class: "group", style: "margin-top:28px" }, el("h2", { class: "small" }, title), nodes);
  const items = lines => el("ul", {}, lines.map(l => el("li", {}, l)));
  const out = (href, words) => el("a", { href, rel: "noopener", target: "_blank" }, words);
  const first = (words, ...rest) => [el("strong", {}, words), ...rest];
  const box = (name, ...words) => el("li", {}, el("strong", {}, name), el("span", {}, words));
  const stage = (when, kind, ...boxes) => el("div", { class: "bstage " + kind }, el("h3", {}, when), el("ol", {}, boxes));
  const DOCS = REPO + "/blob/main/docs/";
  show(el("p", { class: "overline" }, link("om-prosjektet", "Om prosjektet")), el("h1", { class: "small" }, "Slik er det bygget"),
    el("p", { class: "lead" }, "Åpne data går inn. Et program kobler sammen lover, tjenester, mennesker og penger. Ut kommer et raskt nettsted som verken trenger en database eller KI mens du leser."),
    el("p", { class: "soft" }, el("span", { class: "tag draft" }, "Skrevet av KI"), " " + BUILT_TEXT.model + ", " + day(BUILT_TEXT.written) + "."),
    part("Fra kilde til skjerm",
      el("div", { class: "built" },
        stage("Når vi bygger", "now",
          box("Kildene", "Lovdata, Stortinget, SSB og flere. Hver kilde har sitt eget lille program som henter dataene."),
          box("Python", "Leser lovene, finner henvisningene og kobler alt sammen. Tekster KI har skrevet på forhånd, legges inn med merke."),
          box("Kontrollene", "Feiler en av dem, stopper byggingen. Da blir den forrige utgaven liggende."),
          box("SQLite", "En database i én fil. Den lages på nytt hver gang og endres aldri etterpå.")),
        stage("Når du leser", "now",
          box("Ferdige filer", "Databasen er skrevet ut som vanlige filer, som ligger klare på nettet."),
          box("Nettleseren din", "Henter filene og viser dem med HTML og JavaScript.")),
        stage("Senere, når vi trenger det", "later",
          box("PostgreSQL", "Når flere skal skrive og lagre samtidig."),
          box("Oxigraph", "Når andre systemer skal stille egne spørsmål til lovgrafen."))),
      el("p", {}, "Portalen bygges hver gang vi endrer noe. 26. desember 2026 tok det 10 til 12 minutter. Når du bruker portalen, kjører bare små hjelpeprogrammer på en server, for eksempel det som tar imot det du skriver i ", el("a", { href: "#feedback" }, "Si fra"), ". Hva som lagres, står under ", link("personvern", "Personvern"), ".")),
    part("Prinsippene",
      items([first("Regler først, KI etterpå. ", "Vanlig kode leser hvordan lovene er bygd opp, og hva de viser til. KI legger til sammendrag, koblinger og forslag, og de er merket."),
        first("Kildene er synlige. ", "Du skal kunne åpne kilden og kontrollere det vi skriver. ", link("om-dataene", "Se kildene"), "."),
        first("KI arbeider før publisering, ikke mens du leser. ", "Derfor er portalen billig å drive, og KI-modellen kan byttes ut."),
        first("Den som bygger, godkjenner ikke selv. ", "En egen KI tester hver endring før den blir lagt ut, og mennesker bestemmer retningen."),
        first("Alle kan kopiere den. ", "Koden er åpen, og vi har en ", out(DOCS + "adopt/README.md", "veiledning for andre land"), " (på engelsk).")])),
    part("Hvorfor Python?",
      el("p", {}, "Oppgaven vår er å lese, koble sammen og kontrollere åpne data. Det er Python godt egnet til. Vi har valgt det enkleste som virker, og vi vet hva som kommer når vi vokser ut av det."),
      items([first("Er det et vanlig valg? ", "Ja. 58 prosent svarte at de bruker Python i ", out("https://stackoverflow.blog/2026/10/06/the-results-of-the-2026-developer-survey-are-here/", "Stack Overflows undersøkelse blant utviklere i 2026"), ". GitHub skriver at språket ",
          out("https://github.blog/news-insights/octoverse/octoverse-a-new-developer-joins-github-every-second-as-ai-leads-typescript-to-1/", "dominerer innen KI og dataanalyse"), "."),
        first("Er alt laget i Python? ", "Nei. Python binder delene sammen. Mye av det tunge arbeidet skjer i raske verktøy skrevet i C, som SQLite og XML-leseren. Det du ser i nettleseren, er JavaScript."),
        first("Er det raskt? ", "Python er tregere enn mange andre språk. Det betyr lite her, for arbeidet er gjort før du kommer. Å lese 754 lover tok under fem sekunder da vi målte det."),
        first("Tåler det mange brukere? ", "Ferdige filer er enkle å levere til mange samtidig. Vi har ikke gjort en belastningstest. Løsningen passer ikke til innlogging, saksbehandling eller data som endrer seg hvert sekund."),
        first("Er det billig? ", "Verktøyene er gratis, og vi har ingen databaseserver å drifte. Det som koster, er publisering, bygging og KI-en som skriver koden."),
        first("Hva kan kritiseres? ", "Koden er ung, og KI har skrevet det meste. Vi kjenner ikke til at uavhengige utviklere har gått gjennom den. Svaret vårt er åpen kode, over 7 000 automatiske tester og en egen tester. Vi vil gjerne at flere leser den.")])),
    part("Når trenger vi PostgreSQL?",
      el("p", {}, "SQLite holder så lenge databasen bare skal leses. Mange lesere er ikke et problem, men ", out("https://www.sqlite.org/whentouse.html", "bare én kan skrive om gangen"), ". Vi trenger PostgreSQL når portalen skal ta vare på noe som flere skriver inn:"),
      items(["Fagfolk godkjenner eller retter det KI har foreslått, og svarene skal lagres.",
        "Simuleringer skal lagres, så de kan sammenlignes og hentes fram igjen.",
        "Vi skal lagre historikken, så du kan spørre hva loven sa en bestemt dag, og hva vi visste da."]),
      el("p", {}, first("Hvorfor PostgreSQL? "), "Den er åpen og gratis, og den svarte på alle spørsmålene i testen vår på under et halvt sekund. Den bruker SQL, som SQLite, så mye av det vi har, kan brukes videre.")),
    part("Når trenger vi Oxigraph?",
      el("p", {}, "Oxigraph er en database laget for grafer. Vi trenger den når andre skal stille sine egne spørsmål til lovgrafen fra sine systemer, eller koble den direkte til åpne data fra Norge og EU."),
      el("p", {}, first("Hvorfor Oxigraph? "), "Den bruker de åpne standardene RDF og SPARQL. Det gjør også ", out("https://data.norge.no/nb/sparql", "data.norge.no"), " og ", out("https://publications.europa.eu/webapi/rdf/sparql", "EUs publikasjonskontor"), ". Den er åpen og gratis."),
      el("p", {}, first("Hvorfor ikke bare Oxigraph? "), "Den er fortsatt under utvikling, og ", out("https://github.com/oxigraph/oxigraph", "utviklerne skriver selv"), " at spørringene ikke er optimalisert ennå. Derfor skal PostgreSQL ta vare på dataene, og Oxigraph få en kopi som andre kan spørre i.")),
    part("Slik testet vi dem",
      el("p", {}, "19. desember 2026 prøvde vi begge på hele lovgrafen, med rundt 620 000 punkter og 668 000 koblinger. De ga de samme svarene, men brukte ulik tid."),
      el("div", { class: "figures-wrap" }, el("table", { class: "figures explained" }, el("caption", {}, "Tid per oppgave. Spørsmålene er målt sju ganger, og tallet er den midterste målingen."),
        el("thead", {}, el("tr", {}, ["Oppgave", "PostgreSQL", "Oxigraph"].map(h => el("th", { scope: "col" }, h)))),
        el("tbody", {}, STORE_TEST.map(([what, ...times]) => el("tr", {}, el("th", { scope: "row" }, what), times.map(t => el("td", {}, t))))))),
      el("p", {}, "Dette var én test på én maskin, med fire spørsmål. Spørsmålene til Oxigraph var ikke finpusset, så den kan trolig bli raskere. Valget er det vi arbeider ut fra nå, og det kan endres. ", out(DOCS + "architecture.md#2-graph-store--postgresql-17-bitemporal-sot--oxigraph-rdf-projection", "Les hele vurderingen"), " (på engelsk).")),
    part("For deg som vil se nærmere",
      items([[out(DOCS + "architecture.md", "Teknisk beskrivelse"), " (på engelsk)"], [out(DOCS + "adr/0002-builds-read-only-database-and-read-api.md", "Hvorfor en ny database for hver bygging"), " (på engelsk)"],
        [out(DOCS + "adr/0003-static-export-for-hosts-without-a-server.md", "Hvorfor ferdige filer"), " (på engelsk)"], out(REPO, "Koden på GitHub"),
        ["Standardene vi bruker: ", out("https://eur-lex.europa.eu/eli-register/implementing_countries.html", "ELI"), " for lover og ", out("https://data.norge.no/specification/cpsv-ap-no", "CPSV-AP-NO"), " for offentlige tjenester"]])));
  foot(body);
  for (const line of view.querySelectorAll(".sources")) line.remove();   // foot names the sources of the data, and this page shows none
}
