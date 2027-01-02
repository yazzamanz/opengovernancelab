/* ---- Analyser on the other work surfaces. Kommune has figures by year for each kommune; the other surfaces have rows: laws, changes, forms, demands. So what stands on the vertical
   axis is how many rows there are, or a number they have, and the horizontal axis divides the rows by what the surface is about. ANAF says for each surface which choices make sense;
   a surface that is not here has no Analyser. The report around the figure is the same as under Kommune (analyse.js). ---- */
/* y: [the column, how it is put together: "sum" where the parts make a whole, "med" (the middle one) where they do not, what it is called, its unit, what it is divided by]
   x: [the column, how it is read: a word, "year" or "month" of a day, or "yr" for a number that is a year; what it is called; the column whose size gives the order, or the classes in their order]
   A name that begins with «@» is worked out from more than one source (analyse-variabler.js).
   by: what the colours can show, the most telling first. A number the surface has can give the colours too, in levels: «#» and its name.
   try: [the question, y, x, {ask: which of the four things one wonders about (FASK), by: the colours, sz: the size of the dots, kinds: what the surface is narrowed to (null: all), span: the period,
   look: the part the question is about, few: the question is about the smallest groups, fig: another figure than the first, next: what to look into with the answer,
   say: what the answer must say besides, of what is counted and what it does not show (words, or a function of the figure)}].
   kiRows: which rows AI found or wrote, so that an answer that counts them says so in its own words (issue #1556, rule 4 in AGENTS.md). The questions after the answer are there to be thought about: the page does not answer them. */
/* Each source names the file, table or address the figures are read from, never a front page (issue #1556). The laws and regulations are Lovdata's two open packs.
   srcBy: the source of one column, put first when the figure shows it; with «alone» the surface's own sources are left out, since every row shown comes from it.
   A «note» stands after the sources, where a figure is the page's own reckoning or the source has a limit one must know. */
const LAWSRC = [
    ["Lovdata, gjeldende-lover.tar.bz2 (stor fil)", "https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2"],
    ["Lovdata, gjeldende-sentrale-forskrifter.tar.bz2 (stor fil)", "https://api.lovdata.no/v1/publicData/get/gjeldende-sentrale-forskrifter.tar.bz2"],
  ],
  FORMSRC = ["Oppgaveregisteret, skjema", "https://data.brreg.no/oppgaveregisteret/api/skjema"],
  BODYSRC = ["Enhetsregisteret, overordnet enhet", "https://data.brreg.no/enhetsregisteret/api/enheter"],
  KRRSRC = ["Kommunalt rapporteringsregister, rapporteringsplikter", "https://data.brreg.no/kommunalt-rapporteringsregister/api/rapporteringsplikter"],
  KOMFORM = {
    src: [["Regel-IDE, kommunetjenester", "https://finnuro.github.io/regel-ide/kommunetjenester/"]],
    note: "Skjemaene er de Regel-IDE har funnet på kommunenes egne nettsider. Et skjema bak innlogging blir ikke funnet, så en kommune uten funnet skjema kan likevel ha ett.",
  },
  SSBROW = (where) => ({ src: [["SSB, PxWebApi", "https://data.ssb.no/api/pxwebapi/v2/tables"]], note: "Hvilken SSB-tabell hvert antall kommer fra, står " + where + "." }),
  ADMKR = { note: "Kronene per yrke er regnet ut av siden: lønnskostnaden i staten og i kommunene er delt på yrkene etter årsverk og gjennomsnittslønn i SSBs tall." },
  LAST10 = () => [num(+iso(Y10).slice(0, 4) + 1 + "-01-01"), TODAY], // whole years, and this one so far,
  AHEAD = () => [TODAY, A.max],
  RULES = ["Lov", "Forskrift"],
  /* What keeps the early years low on Lovendringer, in the data's own words (issue #1556): the notes of the export say that of a regulation only the last change is read,
     and the packs hold only the rules in force today, so the changes of those repealed since are not there. The count is not changed. */
  FEARLY =
    "Årene kan ikke sammenlignes: av en forskrift kjenner vi bare den siste endringen, og endringer i regler som er opphevet siden, er ikke med. Derfor er de tidlige årene ufullstendige, og figuren viser ikke om reglene endres oftere enn før.",
  /* The rules with no change in the data are not among those last changed long ago, though they may have stood still longest (issue #1556) */
  FNOCHW = (n) => ((k) => (k ? nf(k) + " regler har ingen endring i dataene, så vi vet ikke når de sist ble endret. De er ikke talt med her, men noen av dem kan ha stått urørt enda lenger." : ""))(n.R.filter((r) => n.by?.val(r) === FNOCH).length),
  ANAF = {
    lover: {
      one: "lov eller forskrift",
      many: "lover og forskrifter",
      y: [
        ["Ord", "med", "Lengde i ord"],
        ["Ord", "sum", "Ord til sammen"],
        ["@ti", "sum"],
        ["Venter", "sum", "Paragrafer som er vedtatt, men ikke gjelder ennå"],
        ["@feil", "sum"],
        ["@enkel", "sum"],
        ["@rydd", "sum"],
        ["Forskrifter", "sum", "Forskrifter som bygger på dem"],
        ["Veiledere", "sum", "Veiledere som hører til"],
        ["Tjenester", "sum", "Tjenester de styrer"],
        ["Skjemaer", "sum", "Skjemaer som bygger på dem"],
        ["Mulige plikter for kommuner", "sum"],
        ["EU-regler den viser til", "sum", "EU-regler de viser til"],
        ["Kommuner som bruker den", "med", "Kommuner med lokale regler etter dem"],
      ],
      x: [["Departement"], ["Type"], ["@hvem"], ["@tema"], ["@alder"], ["@laget"], ["@kommer"], ["@eu"], ["@plikt"], ["@bygger"], ["@lengde"], ["Sist endret", "year", "Året de sist ble endret"], ["@aar", "yr"]],
      by: ["Type", "@alder", "@kommer", "@eu", "@plikt", "@bygger", "@laget", "@lengde", "@hvem", "Departement"],
      try: [
        ["Hvilke departementer har flest regler?", "n", "Departement", { ask: "na", by: "Type", kinds: null, next: "Er det mange regler fordi området krever det, eller fordi ingen har ryddet?" }],
        ["Hvem gjelder reglene for?", "n", "@hvem", { ask: "na", by: "@alder", kinds: null, next: "Er det noen som må forholde seg til mange regler, og kunne fått dem samlet?" }],
        ["Når ble reglene laget?", "n", "@aar", { ask: "na", by: "@alder", kinds: null, next: "Passer de eldste reglene til hvordan folk lever nå?" }],
        ["Hvilke regler er på vei til å endres?", "n", "Departement", { ask: "fram", by: "@kommer", kinds: null, look: "Innen et halvt år", next: "Vet de som må følge reglene, at endringen kommer?" }],
        ["Hvem treffer endringene som kommer?", "n", "@hvem", { ask: "fram", by: "@kommer", kinds: null, look: "Innen et halvt år", next: "Hvem trenger å få vite om endringen i god tid?" }],
        ["Hvor er det mest som er vedtatt, men ikke gjelder?", "Venter", "rad", { ask: "fram", by: "Type", kinds: null, next: "Hva venter vi på før reglene kan begynne å gjelde?" }],
        ["Hvilke regler ble sist endret for lengst siden?", "n", "Departement", { ask: "prob", by: "@alder", kinds: null, look: "Mer enn 10 år siden", say: FNOCHW, next: "Er regelen gammel fordi den virker godt, eller fordi den er glemt?" }],
        ["Har lange regler flere mulige feil?", "@feil", "Ord", { ask: "prob", by: "@eu", kinds: ["Lov"], next: "Er det lengden som gir feilene, eller at andre regler er endret rundt dem?" }],
        ["Hvem gir kommunene flest mulige plikter?", "Mulige plikter for kommuner", "Departement", { ask: "prob", by: "@laget", kinds: null, next: "Følger det penger og folk med pliktene?" }],
        ["Hvor er det mest å rydde i?", "@rydd", "Departement", { ask: "valg", by: "@bygger", kinds: null, next: "Bør vi begynne der det er flest, eller der flest andre regler bygger på dem?" }],
        ["Hvilke regler bør ses på før de endres likevel?", "@rydd", "@kommer", { ask: "valg", by: "Type", kinds: null, next: "Kan feilen rettes i den samme endringen, så det blir én runde og ikke to?" }],
        ["Hvilke lover har mye å rydde og bærer mye?", "@rydd", "Tjenester", { ask: "valg", by: "@kommer", kinds: ["Lov"], next: "Hva vinner folk på at akkurat denne loven blir enklere?" }],
      ],
      src: LAWSRC,
    },
    lovendringer: {
      one: "endring",
      many: "endringer",
      y: [["@varseld", "med"], ["Mulige plikter for kommuner", "med", "Mulige plikter for kommuner i regelen"], ["Tjenester", "med", "Tjenester regelen styrer"]],
      x: [
        ["Dag", "year", "År"],
        ["Dag", "month", "Måned i året"],
        ["Departement"],
        ["@naar"],
        ["@varsel"],
        ["@hvem"],
        ["@tema"],
        ["Endringen kom fra", "", "Hvem endringen kom fra"],
        ["@plikt"],
        ["@eu"],
        ["@bygger"],
        ["Hva skjer"],
        ["Type"],
      ],
      by: ["Endringen kom fra", "@varsel", "@naar", "@plikt", "@eu", "@bygger", "@hvem", "Type", "Departement"],
      try: [
        ["Endres reglene oftere enn før?", "n", "Dag", { ask: "na", by: "Endringen kom fra", kinds: RULES, span: LAST10, say: FEARLY, next: "Klarer de som må følge reglene, å holde tritt?" }],
        ["Hvem endrer mest?", "n", "Departement", { ask: "na", by: "Endringen kom fra", kinds: RULES, span: LAST10, next: "Er det vi selv som vil endre, eller følger vi opp EU?" }],
        ["Når på året begynner endringene å gjelde?", "n", "Dag:month", { ask: "na", by: "Endringen kom fra", kinds: RULES, span: LAST10, next: "Kunne arbeidet vært spredt mer ut over året?" }],
        ["Hva kommer framover?", "n", "Departement", { ask: "fram", by: "@naar", kinds: RULES, span: AHEAD, next: "Hva må være klart før den første dagen?" }],
        ["Hvem får nye regler snart?", "n", "@hvem", { ask: "fram", by: "@naar", kinds: RULES, span: AHEAD, next: "Hvem forteller dem det, og når?" }],
        ["Treffer endringene kommunene?", "n", "@plikt", { ask: "fram", by: "@naar", kinds: RULES, span: AHEAD, next: "Er det satt av tid og penger i budsjettet for neste år?" }],
        ["Får folk tid til å forberede seg?", "n", "@varsel", { ask: "prob", by: "Endringen kom fra", kinds: RULES, span: LAST10, next: "Hvilke endringer kunne vært vedtatt tidligere?" }],
        ["Blir varselet kortere?", "n", "Dag", { ask: "prob", by: "@varsel", kinds: RULES, span: LAST10, look: "Samme dag eller etterpå", fig: "delt", next: "Hvor kort varsel tåler en skole, en bedrift eller en kommune?" }],
        ["Hvem gir kortest varsel?", "n", "Departement", { ask: "prob", by: "@varsel", kinds: RULES, span: LAST10, look: "Samme dag eller etterpå", next: "Er det hast, eller er det blitt en vane?" }],
        ["Hvilke endringer bør kommunene se på først?", "n", "Departement", { ask: "valg", by: "@plikt", kinds: RULES, span: AHEAD, look: "20 eller flere", next: "Hvem i kommunen eier hver av disse endringene?" }],
        ["Hvilke endringer berører mest?", "n", "@bygger", { ask: "valg", by: "@naar", kinds: RULES, span: AHEAD, next: "Hvilke tjenester og skjemaer må endres samtidig?" }],
      ],
      src: [...LAWSRC, ["EUR-Lex, Cellar", "https://publications.europa.eu/webapi/rdf/sparql"], ["Stortinget, saker", "https://data.stortinget.no/eksport/saker"]],
      time: 1,
    },
    feil: {
      one: "mulig feil",
      kiRows: () => true,
      many: "mulige feil",
      y: [["Bygger på regelen", "med", "Hvor mye som bygger på loven eller forskriften feilen står i"], ["Ord", "med", "Lengde på regelen i ord"], ["@ti", "med", "Endringer i regelen siste ti år"], ["Mulige plikter for kommuner", "med"]],
      x: [["Departement"], ["Slags feil", "", "Type feil"], ["Har ny tekst", "", "Forslag til ny tekst fra KI"], ["@kommer"], ["@bygger"], ["@alder"], ["@laget"], ["@hvem"], ["@tema"], ["@plikt"], ["@eu"]],
      by: ["Slags feil", "Har ny tekst", "@kommer", "@bygger", "@alder", "@plikt", "@laget", "@eu"],
      try: [
        ["Hva slags feil er det?", "n", "Slags feil", { ask: "na", by: "Har ny tekst", kinds: null, next: "Hvilke av dem kan et program finne før regelen blir vedtatt?" }],
        ["Hvor er det flest mulige feil?", "n", "Departement", { ask: "na", by: "Slags feil", kinds: null, next: "Har departementet mange feil, eller bare mange regler?" }],
        ["Hvilke feil kan rettes i en endring som kommer?", "n", "@kommer", { ask: "fram", by: "Slags feil", kinds: null, next: "Hvem må få vite om feilen før endringen er ferdig skrevet?" }],
        ["Kommer feilene i gamle eller nye regler?", "n", "@laget", { ask: "prob", by: "Slags feil", kinds: null, next: "Blir vi flinkere, eller gjør vi de samme feilene om igjen?" }],
        ["Hvem kan feilene gå ut over?", "n", "@hvem", { ask: "prob", by: "Slags feil", kinds: null, next: "Kan noen få feil svar på grunn av feilen?" }],
        ["Hvilke mulige feil står i regler som mye bygger på?", "Bygger på regelen", "rad", {
          ask: "valg",
          by: "Slags feil",
          kinds: null,
          say: "Tallet er hvor mye som bygger på hele loven eller forskriften feilen står i, ikke på paragrafen. Figuren viser altså hvilke regler mye bygger på, ikke hvilken feil som betyr mest.",
          next: "Hva skjer hvis vi ikke retter den?",
        }],
        ["Hvilke har et forslag til ny tekst fra KI?", "n", "Departement", { ask: "valg", by: "Har ny tekst", kinds: null, look: "Ja", say: "Teksten er KIs forslag. Ingen har sjekket at den er riktig.", next: "Hvem kan si om den nye teksten er riktig?" }],
      ],
      src: LAWSRC,
    },
    tjenester: {
      one: "tjeneste",
      many: "tjenester",
      y: [
        ["Kommuner med skjema", "med", "Kommuner der vi har funnet et skjema"],
        ["Regler", "med", "Regler bak tjenesten"],
        ["@ti", "med", "Endringer i reglene bak siste ti år"],
        ["@feil", "med", "Mulige feil i reglene bak"],
        ["@enkel", "med", "Mulige forenklinger i reglene bak"],
        ["Området koster", "med", "Hva området koster kommunene", "mrd. kr"],
      ],
      x: [
        ["Område"],
        ["Hvem gir den", "", "Hvem som gir tjenesten"],
        ["@hvem", "", "Hvem tjenesten er for"],
        ["@skjema"],
        ["@kommer", "", "Endring på vei i reglene bak"],
        ["@nyttar"],
        ["@klage"],
        ["@alder", "", "Hvor lenge siden reglene bak ble endret"],
        ["Departement"],
        ["Utfører", "", "Hvem som utfører den"],
        ["Klage til", "", "Hvem du klager til"],
        ["Tilsyn", "", "Hvem som fører tilsyn"],
        ["@eu"],
        ["Regler sist endret", "year", "Året reglene sist ble endret"],
      ],
      by: ["Hvem gir den", "@skjema", "@nyttar", "@kommer", "@klage", "@alder", "@hvem", "@eu", "Klage til", "Område"],
      try: [
        ["Hvem er tjenestene for?", "n", "@hvem", { ask: "na", by: "Hvem gir den", kinds: null, next: "Er det noen som må til mange ulike steder for å få hjelp?" }],
        ["Hvilke områder har flest tjenester?", "n", "Område", { ask: "na", by: "Hvem gir den", kinds: null, next: "Kunne noen av dem vært én tjeneste for den som trenger hjelp?" }],
        ["Hvilke tjenester får nye regler 1. januar?", "n", "Område", { ask: "fram", by: "@nyttar", kinds: null, look: "Ja", next: "Er skjemaer, brev og nettsider oppdatert?" }],
        ["Hvem merker at reglene endres?", "n", "@hvem", { ask: "fram", by: "@kommer", kinds: null, look: "Innen et halvt år", next: "Hva blir annerledes for den som skal søke?" }],
        ["Hvor har vi ikke funnet skjema på nett?", "n", "Område", { ask: "prob", by: "@skjema", kinds: ["Kommune", "Kommune og fylke"], look: "Ingen funnet", next: "Hvordan søker folk om dette i dag?" }],
        ["Hvor har vi ikke funnet hvem man klager til?", "n", "Område", {
          ask: "prob",
          by: "@klage",
          kinds: null,
          look: "Ikke funnet i reglene bak tjenesten",
          say: "Et program har lett etter hvem som avgjør klagen i reglene bak tjenesten. Der det ikke fant noe, er det ikke sagt at det er uklart for den som klager.",
          next: "Står det i vedtaket folk får?" }],
        ["Endres reglene bak noen tjenester ofte?", "@ti", "Område", { ask: "prob", by: "Hvem gir den", kinds: null, next: "Er det endringene som gjør tjenesten vanskelig å gi likt?" }],
        ["Hvilke tjenester har flest kommuner skjema for?", "Kommuner med skjema", "rad", { ask: "valg", by: "Område", kinds: null, next: "Hva kan de som ikke har skjemaet, gjenbruke fra dem som har?" }],
        ["Hvor kan enklere regler hjelpe mest?", "@enkel", "Kommuner med skjema", { ask: "valg", by: "@kommer", kinds: null, next: "Hvilken regel er i veien for en enklere tjeneste?" }],
      ],
      src: LAWSRC,
      srcBy: { "Kommuner med skjema": KOMFORM, "@skjema": KOMFORM },
    },
    skjemaer: {
      one: "skjema",
      many: "skjemaer",
      y: [["Timer i året", "sum", "", "timer"], ["Innsendinger i året", "sum"], ["Minutter på nett", "med", "Tid per skjema på nett", "minutter"]],
      x: [["Eier", "", "Hvem som krever skjemaet"], ["Sendes inn", "", "Nett eller papir"], ["@tid"], ["@antall"], ["@gjenbruk"], ["@godkjent"], ["Godkjent", "year", "Året det ble godkjent"]],
      by: ["Sendes inn", "@tid", "@antall", "@gjenbruk", "@godkjent", "Eier"],
      try: [
        ["Hvem bruker mest av bedriftenes tid?", "Timer i året", "Eier", { ask: "na", by: "Sendes inn", kinds: null, next: "Får bedriftene eller samfunnet noe igjen for tiden?" }],
        ["Er det tiden per skjema eller antallet som teller?", "Timer i året", "@tid", { ask: "na", by: "@antall", kinds: null, next: "Skal vi gjøre skjemaet kortere, eller spørre sjeldnere?" }],
        ["Hvilke skjemaer ble godkjent for lenge siden?", "n", "Eier", {
          ask: "fram",
          by: "@godkjent",
          kinds: null,
          look: "Mer enn 5 år",
          say: "Dagen er den Oppgaveregisteret oppgir at skjemaet ble godkjent. Den sier ikke om noen har sett på skjemaet siden.",
          next: "Trenger vi fortsatt alt vi spør om?" }],
        ["Når ble skjemaene godkjent?", "n", "Godkjent", { ask: "fram", by: "Sendes inn", kinds: null, next: "Blir de nye skjemaene laget for nett fra starten?" }],
        ["Hvor går det fortsatt på papir?", "n", "Eier", { ask: "prob", by: "Sendes inn", kinds: null, look: "På papir", next: "Hva hindrer at det kan sendes inn på nett?" }],
        ["Hvor sier registeret ikke noe om gjenbruk?", "Timer i året", "Eier", {
          ask: "prob",
          by: "@gjenbruk",
          kinds: null,
          look: "Ikke oppgitt i registeret",
          say: "Oppgaveregisteret sier ikke om disse skjemaene bruker opplysninger staten har fra før. Det betyr ikke at etaten ikke gjør det.",
          next: "Henter etaten opplysninger fra andre registre likevel?",
        }],
        ["Hvilke skjemaer tar mest tid?", "Timer i året", "rad", { ask: "valg", by: "@tid", kinds: null, next: "Hvor mye ville det hjelpe å halvere de ti øverste?" }],
        ["Hvilke skjemaer er både lange og vanlige?", "Minutter på nett", "Innsendinger i året", { ask: "valg", by: "Sendes inn", sz: "Timer i året", kinds: null, next: "Hvilke felt kan fylles ut på forhånd?" }],
      ],
      src: [FORMSRC],
    },
    losninger: {
      one: "løsning",
      many: "løsninger",
      y: [["Kommuner", "med", "Kommuner som har oppgitt at de bruker den"]],
      x: [["Type løsning"], ["Status"], ["Hvem står bak", "", "Hvem som står bak"], ["Område", "", "Tjenesteområde"], ["@dep"], ["@hvem"]],
      by: ["Type løsning", "Status", "@dep", "Område", "@hvem"],
      try: [
        ["Hva slags løsninger finnes?", "n", "Type løsning", { ask: "na", by: "Status", kinds: null, next: "Vet kommunene om dem?" }],
        ["Hvem har laget flest?", "n", "Hvem står bak", { ask: "na", by: "Type løsning", kinds: null, next: "Kan andre bruke det de har laget?" }],
        ["Hva er i bruk, og hva er bare prøvd ut?", "n", "Status", { ask: "fram", by: "Type løsning", kinds: null, next: "Hva skal til for å gå fra prøve til bruk?" }],
        ["Hvilke områder har få løsninger?", "n", "Område", { ask: "prob", few: 1, by: "Type løsning", kinds: ["Statens løsninger", "Nasjonale fellesløsninger", "Fra KS", "Systemer i kommunene", "Åpen kode", "Prototyper"], next: "Løser hver kommune dette alene i dag?" }],
        ["Hvilke systemer brukes av flest?", "Kommuner", "rad", { ask: "valg", by: "Type løsning", kinds: null, next: "Hva skjer hvis leverandøren øker prisen eller slutter?" }],
      ],
      src: [FORMSRC, ["Altinn", "https://platform.altinn.no/resourceregistry/api/v1/resource/resourcelist"], ["Felles datakatalog, tjenester", "https://data.norge.no/nb/services"]],
    },
    departement: {
      one: "departement",
      many: "departementer",
      count: 0, // how many ministries there are, says nothing
      y: [
        ["Budsjett {Y}", "sum", "", "mrd. kr", 1e9],
        ["Endring fra {Y-1}", "med", "Endring i budsjettet fra {Y-1}", "%"],
        ["Til kommunene", "sum", "Penger til kommunene", "mrd. kr"],
        ["Til folk, bedrifter og andre", "sum", "Penger til folk, bedrifter og andre", "mrd. kr"],
        ["Egen drift, mill. kr", "sum", "Egen drift", "mill. kr"],
        ["@drift", "med", "", "%"],
        ["Årsverk", "sum"],
        ["Lover", "sum"],
        ["Forskrifter", "sum"],
        ["Ord i reglene", "sum"],
        ["@depsiste", "sum", "Endringer i reglene siste år"],
        ["@depneste", "sum"],
        ["Tjenester", "sum"],
        ["Skjemaer", "sum"],
        ["@deptimer", "sum", "", "tusen timer"],
        ["Veiledere", "sum"],
        ["Mulige plikter for kommuner", "sum"],
        ["@perplikt", "med", "", "mill. kr"],
        ["EU-regler som venter", "sum"],
        ["Feil funnet av KI", "sum", "Mulige feil funnet av KI"],
        ["@feilper", "med"],
        ["@depenkel", "sum"],
      ],
      x: [["@retning"]],
      by: ["@retning"],
      try: [
        ["Hvem styrer mest penger?", "Budsjett {Y}", "rad", { ask: "na", by: "@retning", next: "Hvor mye av dette er bundet av lover og avtaler?" }],
        ["Hvem endrer reglene mest?", "@depsiste", "Forskrifter", { ask: "na", by: "@retning", sz: "Årsverk", next: "Har de folk nok til å gjøre endringene godt?" }],
        ["Hvilke budsjetter vokser mest?", "Endring fra {Y-1}", "rad", { ask: "fram", by: "@retning", next: "Hva får vi mer av for pengene?" }],
        ["Hvem har flest endringer på vei?", "@depneste", "rad", { ask: "fram", by: "@retning", next: "Hvilke av dem treffer de samme menneskene samtidig?" }],
        ["Hvem har flest EU-regler som venter?", "EU-regler som venter", "rad", { ask: "fram", by: "@retning", next: "Hva koster det å være sent ute?" }],
        ["Får kommunene penger der de får plikter?", "Til kommunene", "Mulige plikter for kommuner", { ask: "prob", by: "@retning", next: "Hvilke plikter må kommunen dekke med egne penger?" }],
        ["Hvem har flest mulige feil for hver regel?", "@feilper", "rad", { ask: "prob", by: "#Årsverk", next: "Er reglene i alle felt lest like grundig?" }],
        /* Each form has the ministry Enhetsregisteret has above its owner; the forms of an owner with none are counted in the answer (issue #1562) */
        ["Hvem står bak skjemaene som tar mest tid for bedriftene?", "@deptimer", "rad", { ask: "valg", by: "@retning", say: () => formsWithoutDep(), next: "Hvilke skjemaer spør om det samme?" }],
        ["Hvem har mest å forenkle?", "@depenkel", "Ord i reglene", { ask: "valg", by: "@retning", sz: "Årsverk", next: "Hvilket departement kan gå foran og vise de andre?" }],
      ],
      src: [["Stortinget", "https://www.stortinget.no/no/Saker-og-publikasjoner/"], ["SSB tabell 12623", "https://www.ssb.no/statbank/table/12623"], ...LAWSRC],
      srcBy: { "@deptimer": { src: [FORMSRC, BODYSRC], note: "Departementet til et skjema er det Enhetsregisteret har over etaten som eier skjemaet." } },
    },
    krav: {
      one: "krav",
      kiRows: (r) => r.kind !== 4, // AI wrote every demand in its own words but the reports, which are the register's (krav.js)
      many: "krav",
      y: [["Minutter per rapport", "med", "Tid per rapport", "minutter"], ["Ganger i året", "med", "Rapporter i året"], ["@ti", "med", "Endringer i loven bak siste ti år"], ["@feil", "med", "Mulige feil i loven bak"]],
      x: [
        ["Område"],
        ["Penger", "", "Hva staten sier om pengene"],
        ["Inn eller ut", "", "Endringen i kravet"],
        ["Arbeid", "", "Hvor mye arbeid det gir", ["Lite", "Middels", "Mye"]],
        ["Hva slags arbeid", "", "Type arbeid"],
        ["Gjelder fra", "", "Når det gjelder fra"],
        ["Hvem det gjelder", "", "Hvilke kommuner det gjelder"],
        ["@hvem", "", "Hvem tjenestene er for"],
        ["@tema"],
        ["@dep"],
        ["Vedtatt", "", "Året det ble vedtatt", 1],
        ["Type"],
        ["Hvor fast er kravet?", "", "Hvor fast kravet er"],
        ["Hvem ber om det", "", "Hvem som ber om det"],
        ["@kommer", "", "Endring på vei i loven bak"],
        ["@eu"],
      ],
      by: ["Inn eller ut", "Penger", "Arbeid", "Gjelder fra", "Type", "Hvor fast er kravet?", "Hvem ber om det", "Hvem det gjelder", "@kommer", "@dep", "@hvem", "Område"],
      try: [
        ["Hvor står kravene?", "n", "@tema", { ask: "na", by: "Type", kinds: null, next: "Har noen i kommunen oversikt over alle?" }],
        ["Hvem er kravene til for?", "n", "@hvem", { ask: "na", by: "Type", kinds: null, next: "Merker de som skal ha hjelp, noe til kravet?" }],
        ["Når gjelder de nye kravene fra?", "n", "Gjelder fra", { ask: "fram", by: "Inn eller ut", kinds: ["Endret krav"], next: "Hva må være på plass til da?" }],
        ["Hvilke områder får flest nye krav?", "n", "Område", { ask: "fram", by: "Gjelder fra", kinds: ["Endret krav"], next: "Er det de samme folkene som må ta alle?" }],
        ["Følger det penger med de nye kravene?", "n", "Penger", { ask: "prob", by: "Arbeid", kinds: ["Endret krav"], next: "Hva må kommunen gjøre mindre av for å få det til?" }],
        ["Går rundskrivene lenger enn loven?", "n", "Hvem ber om det", { ask: "prob", by: "Hvor fast er kravet?", kinds: ["Krav i rundskriv"], look: "Rundskrivet går lenger enn loven", next: "Må kommunen følge det, eller er det et råd?" }],
        ["Hva slags arbeid gir de nye kravene?", "n", "Hva slags arbeid", { ask: "valg", by: "Arbeid", kinds: ["Endret krav"], next: "Hva kan gjøres likt for flere krav på én gang?" }],
        ["Hvilke rapporter tar mest tid?", "Minutter per rapport", "rad", { ask: "valg", by: "Hvem ber om det", kinds: ["Rapportering"], next: "Kan tallene hentes rett fra systemet i stedet?" }],
      ],
      src: [...LAWSRC, ["regjeringen.no, rundskriv", "https://www.regjeringen.no/no/dokument/lover_regler/rundskriv/id1762/"]],
      // The reports and their minutes are the register's, not the laws': a figure of them names it alone
      srcBy: { "Minutter per rapport": { src: [KRRSRC], alone: 1 }, "Ganger i året": { src: [KRRSRC], alone: 1 } },
    },
    forenkling: {
      one: "mulig forenkling",
      kiRows: () => true,
      many: "mulige forenklinger",
      called: (r, y) => (y === "Timer i året" ? r.why.match(/^Skjemaet «(.+)» tar /)?.[1] : ""),
      y: [["Timer i året", "sum", "Timer skjemaene tar i året", "timer"], ["Regler som viser hit", "med", "Regler som viser til den"], ["Tegn på samme regel", "med"], ["@feil", "med"], ["@ti", "med"]],
      x: [
        ["Departement"],
        ["Hva kan gjøres", "", "Hva som kan gjøres"],
        ["Tegnet", "", "Tegnet programmet fant"],
        ["@varsom"],
        ["@hvem"],
        ["@tema"],
        ["@kommer"],
        ["@bygger"],
        ["@laget"],
        ["@plikt"],
        ["@eu"],
        ["Sist endret", "yr", "Året regelen sist ble endret"],
      ],
      by: ["Hva kan gjøres", "@varsom", "@kommer", "@bygger", "@laget", "@plikt", "@eu", "@hvem"],
      try: [
        ["Hvor er det mest å forenkle?", "n", "Departement", { ask: "na", by: "Hva kan gjøres", kinds: null, next: "Hva er grunnen til at det ikke er gjort?" }],
        ["Hvilke tegn går igjen?", "n", "Tegnet", { ask: "na", by: "Hva kan gjøres", kinds: null, next: "Kan det samme grepet brukes mange steder?" }],
        ["Hva kan tas med i en endring som kommer?", "n", "@kommer", { ask: "fram", by: "Hva kan gjøres", kinds: null, next: "Hvem skriver endringen, og når er fristen?" }],
        ["Hvem ville merke det?", "n", "@hvem", { ask: "prob", by: "Hva kan gjøres", kinds: null, next: "Hva blir enklere for dem, helt konkret?" }],
        ["Hva må vi være forsiktige med?", "n", "@varsom", { ask: "prob", by: "Hva kan gjøres", kinds: null, next: "Hvem må spørres før noe blir fjernet?" }],
        ["Hvilke skjemaer tar mest tid?", "Timer i året", "rad", { ask: "valg", by: "@bygger", kinds: null, next: "Hvilke spørsmål kan strykes?" }],
        ["Hvor kan vi begynne uten stor risiko?", "n", "Departement", { ask: "valg", by: "@bygger", kinds: ["Rydd bort"], look: "Ingenting", next: "Er vi sikre på at ingen bruker regelen lenger?" }],
      ],
      src: [...LAWSRC, FORMSRC],
    },
    borgerreisen: {
      one: "livshendelse",
      many: "livshendelser",
      count: 0,
      y: [
        ["Byrde for én", "med", "Steg for én person"],
        ["Skjemaer", "med", "Skjemaer for én person"],
        ["Organer", "med", "Offentlige organer man møter"],
        ["Oppgis på nytt", "med", "Ganger man oppgir det samme"],
        ["Sjekkes dobbelt", "med", "Ganger det samme sjekkes av flere"],
        ["Koordineringer", "med", "Ganger man må få andre til å snakke sammen"],
        ["I året, siste tall", "med", "Hvor mange det gjelder i året"],
        ["Byrde i året", "sum", "Steg for alle til sammen i året"],
        ["Timer i året", "sum", "Timer det tar for alle i året", "timer"],
        ["Om 30 år", "med", "Endring i hvor mange det gjelder om 30 år", "%"],
        ["Lite fornøyd med livet", "med", "Andel som er lite fornøyd med livet", "%"],
        ["Lover og forskrifter", "med", "Lover og forskrifter bak"],
        ["Tjenester", "med", "Tjenester man trenger"],
      ],
      x: [["Livsfase", "", "Livsfase", "Alder"], ["Tema"], ["Valgt av", "", "Hvem som har valgt hendelsen"], ["Prototype", "", "Om det finnes en prototype"]],
      by: ["Livsfase", "Tema", "Valgt av"],
      try: [
        ["Hva krever mest av den enkelte?", "Byrde for én", "rad", { ask: "na", by: "Livsfase", next: "Hvilke steg kunne noen andre tatt for deg?" }],
        ["Når i livet er det tyngst?", "Byrde for én", "Livsfase", { ask: "na", by: "Tema", next: "Får folk hjelp når de har minst krefter?" }],
        ["Hva blir det mer og mindre av?", "Om 30 år", "rad", { ask: "fram", by: "Livsfase", next: "Har vi folk nok til å ta imot dem?" }],
        ["Blir det flere av de tunge hendelsene?", "Byrde for én", "Om 30 år", { ask: "fram", by: "Tema", sz: "I året, siste tall", next: "Hva må være enklere før det blir flere?" }],
        ["Har de som strever mest, det tyngste løpet?", "Byrde for én", "Lite fornøyd med livet", { ask: "prob", by: "Tema", next: "Hva ville gjort det lettere for dem?" }],
        ["Hvor må du fortelle det samme mange ganger?", "Oppgis på nytt", "Organer", { ask: "prob", by: "Tema", next: "Hvem kunne delt opplysningene, hvis du sa ja?" }],
        ["Hva tar mest tid til sammen?", "Timer i året", "rad", { ask: "valg", by: "Tema", next: "Hva kunne folk brukt den tiden til?" }],
        ["Er det mange som må gjennom det tyngste?", "Byrde for én", "I året, siste tall", { ask: "valg", by: "Livsfase", sz: "Timer i året", next: "Hjelper vi flest, eller dem som har det tyngst, først?" }],
      ],
      src: [["Digdir", "https://www.digdir.no/handlingsplanen/prioriterte-livshendelser/2594"]],
      srcBy: {
        "I året, siste tall": SSBROW("i kolonnen «Kilde og år» i tabellen under"),
        "Byrde i året": SSBROW("i kolonnen «Kilde og år» i tabellen under"),
        "Timer i året": { ...SSBROW("i kolonnen «Kilde og år» i tabellen under"), src: [SSBROW().src[0], FORMSRC] },
        "Om 30 år": { src: [["SSB tabell 14740", "https://www.ssb.no/statbank/table/14740"]] },
        "Lite fornøyd med livet": { src: [["SSB, negative livshendelser", "https://www.ssb.no/sosiale-forhold-og-kriminalitet/levekar/artikler/negative-livshendelser--hvem-rammes-mest"]] },
      },
    },
    administrasjon: {
      one: "yrke",
      many: "yrker",
      count: 0,
      y: [
        ["Milliarder kroner", "sum", "Lønnskostnad", "mrd. kr"],
        ["Årsverk", "sum"],
        ["@lonn", "med", "", "kr"],
        ["@vekst", "med", "", "%"],
        ["I staten, milliarder", "sum", "Lønnskostnad i staten", "mrd. kr"],
        ["I kommuner og fylker, milliarder", "sum", "Lønnskostnad i kommuner og fylker", "mrd. kr"],
      ],
      x: [["Gruppe", "", "Type arbeid"], ["@sektor"]],
      by: ["Gruppe", "@sektor"],
      kiCols: ["Gruppe"], // AI sorted the occupations into the groups (the surface's mark)
      try: [
        ["Hva slags arbeid koster mest?", "Milliarder kroner", "Gruppe", { ask: "na", by: "@sektor", next: "Hvor mye av pengene går til dem som møter folk?" }],
        ["Hvilke yrker er størst?", "Årsverk", "rad", { ask: "na", by: "Gruppe", next: "Hvilke av dem blir det vanskelig å ansette i?" }],
        ["Hva vokser mest?", "@vekst", "rad", { ask: "fram", by: "Gruppe", next: "Er det flere folk, eller høyere lønn?" }],
        ["Vokser de store eller de små yrkene?", "@vekst", "Årsverk", { ask: "fram", by: "Gruppe", sz: "Milliarder kroner", next: "Vokser det der behovet blir størst?" }],
        ["Hvor er lønnen høyest?", "@lonn", "Gruppe", { ask: "prob", by: "@sektor", next: "Får vi tak i de folkene vi trenger mest?" }],
        ["Har staten og kommunene de samme yrkene?", "I staten, milliarder", "I kommuner og fylker, milliarder", { ask: "valg", by: "Gruppe", next: "Hva kunne de gjort sammen?" }],
      ],
      src: [["SSB tabell 11418", "https://www.ssb.no/statbank/table/11418"], ["SSB tabell 09174", "https://www.ssb.no/statbank/table/09174"]],
      srcBy: { "Milliarder kroner": ADMKR, "@lonn": ADMKR, "@vekst": ADMKR, "I staten, milliarder": ADMKR, "I kommuner og fylker, milliarder": ADMKR },
      // The figures are of one year, as the surface reads them: the year on the time line, the last whole one and no later than the data goes (flater.js, yOf)
      yr: () => ((Y, t) => Math.max(Y[0], Math.min(Y.at(-1), t)))([...new Set(A.rows.flatMap((r) => Object.keys(r.years || {})))].map(Number).sort((a, b) => a - b), +iso(S.t).slice(0, 4) - (iso(S.t).endsWith("12-31") ? 0 : 1)),
    },
    forbedring: {
      one: "forbedring",
      many: "forbedringer",
      y: [
        ["Antall i året", "med", "Hvor mange det gjelder i året"],
        ["Steg i året", "sum", "Steg de må gjennom til sammen i året"],
        ["Feil", "sum", "Mulige feil i reglene"],
        ["Tjenester", "med", "Tjenester det gjelder"],
        ["Livshendelser", "med", "Livshendelser det gjelder"],
      ],
      x: [["@depf"], ["Type"], ["@syn"], ["Modenhet", "", "Hvor langt den er kommet", ["Idé", "Forslag", "Ny tekst", "Prototype", "Hel prototype"]], ["@hvem"]],
      by: ["Type", "Modenhet", "@syn", "@hvem"],
      try: [
        ["Hvem angår forbedringene?", "n", "@syn", { ask: "na", by: "Type", kinds: null, next: "Er det noen vi har glemt?" }],
        ["Hvilke departementer har flest?", "n", "@depf", { ask: "na", by: "Type", kinds: null, next: "Hvilke av dem må flere departementer gjøre sammen?" }],
        ["Hvor langt er forslagene kommet?", "n", "Modenhet", { ask: "fram", by: "Type", kinds: null, next: "Hva er neste steg for dem som er nesten ferdige?" }],
        ["Hvor er det flest steg i dag?", "Steg i året", "rad", { ask: "prob", by: "Modenhet", kinds: null, next: "Hvilke steg er der bare av gammel vane?" }],
        ["Hvilke gjelder flest folk?", "Antall i året", "rad", { ask: "valg", by: "Modenhet", kinds: null, next: "Hva kan prøves ut allerede i år?" }],
        ["Hvilke retter opp mest på én gang?", "Feil", "rad", { ask: "valg", by: "Modenhet", kinds: null, next: "Hvem må si om forslaget er riktig?" }],
      ],
      src: [...LAWSRC],
      srcBy: { "Antall i året": SSBROW("på siden om hver livshendelse under «Borgerreisen»"), "Steg i året": SSBROW("på siden om hver livshendelse under «Borgerreisen»") },
    },
  },
  /* The page of one ministry: its budget, rules, services and forms */
  ANAFDEP = {
    one: "rad",
    many: "rader",
    y: [
      ["Kroner i {Y}", "sum", "Penger i budsjettet for {Y}", "mrd. kr", 1e9],
      ["Endring fra {Y-1}", "med", "Endring i budsjettet fra {Y-1}", "%"],
      ["Står under", "sum", "Dokumenter som hører til"],
      ["@ti", "sum"],
      ["@feil", "sum"],
      ["@rydd", "sum"],
    ],
    x: [["Type"], ["@alder"], ["@kommer"], ["@hvem"], ["@tema"], ["@laget"], ["@plikt"], ["@eu"], ["@bygger"], ["Sist endret", "year", "Året reglene sist ble endret"]],
    by: ["Type", "@alder", "@kommer", "@plikt", "@eu", "@bygger", "@laget"],
    try: [
      ["Hva går pengene til?", "Kroner i {Y}", "rad", { ask: "na", kinds: null, next: "Hvor mye av dette kan endres fra ett år til det neste?" }],
      ["Hva har departementet ansvar for?", "n", "Type", { ask: "na", kinds: null, next: "Henger pengene, reglene og tjenestene sammen?" }],
      ["Hvilke poster endrer seg mest?", "Endring fra {Y-1}", "rad", { ask: "fram", kinds: null, next: "Hva får folk mer eller mindre av?" }],
      ["Hvilke regler er på vei til å endres?", "n", "@hvem", { ask: "fram", by: "@kommer", kinds: null, look: "Innen et halvt år", next: "Vet de det gjelder, at endringen kommer?" }],
      ["Når ble reglene sist endret?", "n", "Sist endret", { ask: "prob", by: "Type", kinds: null, next: "Er de eldste reglene fortsatt i bruk?" }],
      ["Hvilke regler har mest å rydde i?", "@rydd", "rad", { ask: "valg", by: "@bygger", kinds: null, next: "Hvilken regel hjelper det mest å begynne med?" }],
    ],
    src: [["Stortinget", "https://www.stortinget.no/no/Saker-og-publikasjoner/"], ...LAWSRC],
  },
  ANAMON = ["januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember"],
  FMANY = "Flere grupper",
  FHUE = ["law", "form", "guide", "reg", "svc"],
  fOf2 = () => ANAF[A.id] || (A.dept && !A.sak ? ANAFDEP : null),
  /* What a row is called. Where the surface says so, the measure decides: the hours are the form's, not the rule's it stands under */
  rowN = (r) => asShown(ANAF[A.id]?.called?.(r, S.y) || r.name),
  noV = (v) => v == null || v === "" || (Array.isArray(v) && !v.length) || v === "–" || (typeof v === "number" && !Number.isFinite(v)),
  colH = (h) => A.cols.find((c) => c.h === bY(h));
/* The picture is put among the others of the surface the first time it is opened, last, so that a view somebody has saved still means the same */
function anaView() {
  if (fOf2() && !A.views.some((v) => v[1] === "ana")) A.views = [...A.views, ["Analyse", "ana", ""]];
}
/* What a surface can put on its axes: only the columns that are in this build and hold something */
function fAxes() {
  const k = [A.rows.length, fReady()].join();
  if (fAxes.A === A && fAxes.k === k) return fAxes.r;
  const F = fOf2(),
    has = (c) => c && A.rows.some((r) => !noV(c.v(r))),
    Y = [
      ...(F.count === 0 ? [] : [{ id: "n", name: "Antall " + asShown(F.many), how: "n", unit: "", val: () => 1 }]),
      ...F.y
        .map(([h, how, name, unit, k], i, L) => {
          const c = varH(h);
          return has(c)
            ? { id: h + (L.findIndex((z) => z[0] === h) < i ? ":" + how : ""), h, how, name: asShown(bY(name || c.name || h)), unit: asShown(unit || ""), tip: c.tip, ki: c.ki, val: (r) => ((v) => (noV(v) ? null : k ? v / k : v))(c.v(r)) }
            : null;
        })
        .filter(Boolean),
    ],
    X = F.x
      .map(([h, as, name, ord], i, L) => {
        const c = varH(h);
        if (!has(c)) return null;
        const w = (v) => (noV(v) ? null : as === "month" ? +iso(v).slice(5, 7) - 1 : as === "year" ? +iso(v).slice(0, 4) : as === "yr" ? v : c.many ? v : String(v)),
          o = { id: h + (L.findIndex((z) => z[0] === h) < i ? ":" + as : ""), h, as: as === "yr" ? "year" : as || "", name: asShown(name || c.name || h), ord, L: Array.isArray(ord) ? ord : c.L, grey: c.grey, rev: c.rev, many: c.many, tip: c.tip, ki: c.ki, val: (r) => w(c.v(r)) };
        // As a colour a row can have one only, so one that is in several groups has a colour for that
        o.one = c.many ? { ...o, val: (r) => ((v) => (!v ? null : v.length > 1 ? FMANY : v[0]))(o.val(r)) } : o;
        return o;
      })
      .filter(Boolean),
    // A number the surface has, as levels of a colour
    N = [...new Map(Y.filter((c) => c.how !== "n").map((c) => [c.h, c])).values()].map((c) => {
      let l = null;
      const lv = () => (l ||= fLevels(c, A.rows)),
        o = { id: "#" + c.h, h: c.h, num: 1, as: "", name: c.name, tip: c.tip, ki: c.ki, val: (r) => lv().of(c.val(r)) };
      Object.defineProperty(o, "L", { get: () => lv().L });
      return (o.one = o);
    });
  [fAxes.A, fAxes.k] = [A, k];
  return (fAxes.r = { F, Y, X, N });
}
/* The colours of the parts. They are given out over all the rows, so that a part keeps its colour when the selection changes; what is left over is one grey part.
   Classes with an order go from light to dark. For dots there are four colours, each with a shape of its own. */
function fHues(by, dots) {
  const k = dots ? "hd" : "hb";
  if (by[k]) return by[k];
  const N = new Map(),
    kc = new Map();
  for (const r of A.rows) {
    const v = by.val(r);
    if (v == null) continue;
    N.set(v, (N.get(v) || 0) + 1);
    if (by.h === "Type" && A.kinds[r.kind]?.[0] === v) kc.set(v, A.kinds[r.kind][1]);
  }
  if (by.L) {
    const L = by.L.filter((l) => N.has(l)),
      R = L.filter((l) => l !== by.grey),
      at = (l) => (by.rev ? R.length - 1 - R.indexOf(l) : R.indexOf(l)),
      ramp = FRAMP[Math.min(5, R.length)] || [];
    return (by[k] = { L, rest: false, ord: 1, col: new Map(L.map((l) => [l, l === by.grey ? "mute" : "m" + (ramp[at(l)] || 5)])) });
  }
  const L = [...N].sort((a, b) => (a[0] === FMANY) - (b[0] === FMANY) || b[1] - a[1]).map((x) => x[0]),
    most = dots ? 4 : 5,
    own = kc.size === L.length && new Set(kc.values()).size === L.length && L.length <= most,
    top = L.length <= most + (dots ? 0 : 1) ? L : L.slice(0, most);
  return (by[k] = { L: top, rest: L.length > top.length, col: new Map(top.map((v, i) => [v, own ? kc.get(v) : FHUE[i] || "mute"])), sh: dots ? new Map(top.map((v, i) => [v, FSHAPE[i]])) : null });
}
/* What is on the axes now, and the rows put together. It is worked out once for each selection. */
function fNow() {
  const k = [A.id, S.y, S.x, S.by, S.sz, S.fig, S.t, S.from, S.to, fReady()].join("|");
  if (fNow.vis === vis && fNow.k === k && fNow.sel === sel) return fNow.n;
  const { F, Y: YL, X: XL, N: NL } = fAxes(),
    t0 = F.try[0],
    y = YL.find((c) => c.id === S.y) || YL.find((c) => c.id === t0[1]) || YL[0],
    nums = YL.filter((c) => c.how !== "n" && c.h !== y.h),
    xs = [...XL.map((c) => c.id), ...(y.how === "n" ? [] : ["rad", ...nums.map((c) => c.id)])],
    x0 = XL.find((c) => c.id === t0[2]),
    // Lovendringer opens on what is ahead. When that is one year only, years as the axis would say nothing, so the rows are divided by something else.
    one = x0?.as === "year" && new Set(vis.map(x0.val).filter((v) => v != null)).size < 2 && XL.find((c) => !c.as),
    xid = xs.includes(S.x) ? S.x : one ? one.id : xs.includes(t0[2]) ? t0[2] : xs[0],
    cat = XL.find((c) => c.id === xid),
    xm = cat ? null : nums.find((c) => c.id === xid),
    x = cat ? (cat.as === "year" ? "tid" : cat.as === "month" ? "maned" : "cat") : xm ? "tall" : "rad",
    // The colours divide what is drawn into parts, or mark each row where the figure has one mark for each
    canBy = y.how !== "med" && x !== "rad" && x !== "tall",
    byX = F.by.map((h) => XL.find((c) => c.h === h && !c.as)).filter((c) => c && c !== cat),
    byN = NL.filter((c) => c.h !== y.h && c.h !== xm?.h),
    byL = [...byX, ...byN].map((c) => c.one),
    hue = byL.find((c) => (S.y ? c.id === S.by : c.id === t0[3]?.by && vis.some((r) => c.val(r) != null))) || null,
    by = canBy ? hue : null,
    sz = x === "tall" ? nums.find((c) => c.id === (S.y ? S.sz : t0[3]?.sz) && c !== xm) || null : null,
    R = vis,
    hi = [...new Set([sel, ...R.filter((r) => checked.has(r.id))])].filter((r) => r && R.includes(r)).slice(0, 8),
    n = { fl: 1, pick: null, F, YL, XL, nums, ym: y, xm, x, cat, by, pb: canBy ? null : hue, sz, byL, R, hi, y: iso(S.t).slice(0, 4), all: A.rows.length, own: null };
  // The part a question is about stands first in every bar, where the lengths can be compared. Rows we do not know the part of are left out, for they would make every share too small.
  const t = by && F.try.find((t) => t[1] === y.id && t[2] === xid && t[3].by === by.id && t[3].look),
    known = !!t && !!by.L;
  // the colours count as the question's whether they divide the bars (by) or colour the dots and ranked bars (pb)
  n.t = F.try.find((t) => t[1] === y.id && t[2] === xid && (t[3].by || "") === (hue?.id || "")) || null;
  n.has = R.filter((r) => (!known || by.val(r) != null) && y.val(r) != null && (!cat || cat.val(r) != null) && (!xm || xm.val(r) != null));
  n.pick = sel && n.has.includes(sel) ? sel : null;
  if (by) n.hue = fHues(by);
  if (by) {
    n.look = (t && n.hue.L.find((l) => l === t[3].look || asShown(l) === t[3].look)) || ""; // on the English page the word here may be the English one
    const L = n.hue.L.filter((l) => l !== by.grey),
      g = n.hue.L.filter((l) => l === by.grey);
    n.PL = [...(!n.look ? L : n.hue.ord && L.at(-1) === n.look ? L.reverse() : [n.look, ...L.filter((l) => l !== n.look)]), ...g];
  }
  if (n.pb) n.dots = fHues(n.pb, x !== "rad"); // bars in rank have room for the colours of bars
  n.few = !!F.try.find((t) => t[1] === y.id && t[2] === xid && (t[3].by || "") === (by?.id || "") && t[3].few);
  if (cat) n.G = fGroups(n);
  n.sum = y.how === "med" ? null : add(n.has.map(y.val));
  n.figs = fFigs({ x, how: y.how, by: !!by, g: n.G?.length || 0, neg: !!cat?.many || (y.how !== "n" && n.has.some((r) => y.val(r) < 0)), n: n.has.length });
  n.fig = n.figs.includes(S.fig) ? S.fig : n.figs[0];
  [fNow.vis, fNow.k, fNow.sel] = [vis, k, sel];
  return (fNow.n = n);
}
/* The rows in groups: by size, or by the order the groups have of themselves. Years without rows are there too, with none. */
function fGroups(n) {
  const { ym: y, cat, by, hue } = n,
    m = new Map();
  for (const r of n.has) {
    const k = cat.val(r);
    for (const g2 of cat.many ? new Set(k) : [k]) (m.get(g2) || m.set(g2, []).get(g2)).push(r);
  }
  const of = (k, R) => {
    const V = R.map(y.val),
      g2 = { k, name: cat.as === "month" ? ANAMON[k] : asShown(String(k)), R, n: R.length, v: y.how === "med" ? midOf(V).q2 : add(V), m: y.how === "med" ? midOf(V) : null };
    if (by) {
      g2.p = new Map([...n.PL.map((l) => [l, 0]), ["", 0]]);
      R.forEach((r, i) => {
        const w = by.val(r),
          l = hue.col.has(w) ? w : "";
        g2.p.set(l, g2.p.get(l) + V[i]);
      });
    }
    return g2;
  };
  if (cat.as === "month") return ANAMON.map((_, i) => of(i, m.get(i) || []));
  if (cat.as === "year") {
    const ks = [...m.keys()].sort((a, b) => a - b),
      a = Math.max(ks[0] ?? 0, (ks.at(-1) ?? 0) - 39), // forty years have room; the older ones are one group
      old = n.has.filter((r) => cat.val(r) < a),
      L = Array.from({ length: ks.length ? ks.at(-1) - a + 1 : 0 }, (_, i) => of(a + i, m.get(a + i) || []));
    return old.length ? [{ ...of(a - 1, old), name: "Før", old: a }, ...L] : L;
  }
  const L = [...m].map(([k, R]) => of(k, R)),
    o = cat.ord && typeof cat.ord === "string" && colH(cat.ord),
    kl = (g2) => cat.L.indexOf(g2.k),
    at = (g2) => (o ? add(g2.R.map((r) => +o.v(r) || 0)) / g2.n : 0);
  if (cat.L) return L.sort((a, b) => kl(a) - kl(b));
  if (n.look && !cat.ord) return L.sort((a, b) => b.p.get(n.look) - a.p.get(n.look) || b.v - a.v);
  if (cat.ord) return L.sort((a, b) => (o ? at(a) - at(b) : String(a.k).localeCompare(String(b.k), "nb")));
  // A question about the fewest has the smallest first, so that they are the ones shown when the many groups at the end are one (issue #1556)
  return n.few ? L.sort((a, b) => a.v - b.v || a.n - b.n) : L.sort((a, b) => b.v - a.v || b.n - a.n);
}
const fv = (v, c) => (v == null ? "ikke tall" : nf(v, c.how === "n" || Math.abs(v) >= 100 ? 0 : v % 1 ? (Math.abs(v) < 1 ? 2 : 1) : 0) + (c.unit === "%" ? " %" : c.unit ? " " + c.unit : "")),
  fU = (c) => c.name + (c.unit ? " (" + c.unit + ")" : ""),
  fCount = (k, F) => nf(k) + " " + asShown(k === 1 ? F.one : F.many),
  /* The last day in the figure. What is ahead is shown whole, before the time runs. */
  fEnd = () => (ahead() ? S.to : S.t),
  /* What the surface is narrowed to at left, in words */
  fKinds = () => (S.kinds.size && S.kinds.size < A.kinds.length ? [...S.kinds].sort((a, b) => a - b).map((i) => A.kinds[i][0]) : []),
  fTitle = (n) =>
    n.x === "tall"
      ? n.ym.name + " mot " + lower1(n.xm.name)
      : n.x === "rad"
        ? n.ym.name + ", rangert"
        : n.ym.name + " etter " + lower1(n.cat.name) + (n.by ? " og " + lower1(n.by.name) : ""),
  /* The rows that a colour is for, in words */
  fHueW = (n) => (n.by || (n.pb && n.fig !== "stolpef" && n.fig !== "linjef" && n.fig !== "soyler" ? n.pb : null)),
  fSub = (n) =>
    (n.R.length < n.all ? nf(n.R.length) + " av " + fCount(n.all, n.F) : fCount(n.all, n.F)) +
    (fKinds().length ? ". Valgt: " + listW(fKinds().map(asShown).map(lower1)) : "") +
    (n.F.time ? ". Fra " + say(S.from) + " til " + say(fEnd()) : "") +
    // A surface of one year says which, unless the figure shows only a change between years, which says its own (issue #1556)
    (n.F.yr && [n.ym, n.xm, n.sz].some((c) => c && c.h !== "@vekst") ? ". Tallene er for " + n.F.yr() : "") +
    (n.pick ? ". Uthevet: " + rowN(n.pick) + (n.cat && n.x !== "tall" && n.ym.how !== "med" ? ", som er én av dem i «" + ((g2) => (g2?.old ? "Før " + g2.old : (g2?.name ?? "")))(n.G.find((g2) => g2.R.includes(n.pick))) + "»" : "") : sel && n.R.includes(sel) ? ". " + rowN(sel) + " har ikke tall her" : "") +
    // Where many rows cannot be placed, that is said over the figure and not only among the details
    (n.R.length - n.has.length > n.R.length / 5
      ? ". Bare " + nf(n.has.length) + " er med i figuren. Resten vet vi ikke nok om"
      : // fewer left out are named too, where the figure gives shares: they are of those in it (issue #1556)
        n.has.length < n.R.length && n.ym.how !== "med"
        ? ". " + nf(n.has.length) + " er med i figuren, og prosentene er av dem. " + nf(n.R.length - n.has.length) + " kan ikke plasseres"
        : "") +
    ".",
  fWords2 = (n) =>
    [
      "Y-aksen: " + n.ym.name,
      "X-aksen: " + (n.xm || n.cat || { name: "Rangert" }).name,
      fHueW(n) ? "Fargene: " + fHueW(n).name : null,
      n.sz ? "Størrelsen: " + n.sz.name : null,
      "Utvalg: " + fSub(n).slice(0, -1),
      ...filterW().map((w) => "Filter: " + w),
    ].filter(Boolean);
/* What a link or the last visit asks for, looked up again when the axes are read (fNow), so here it is only words */
function fRecall(s, k) {
  for (const f of ["y", "x", "by", "sz"]) if (typeof k[f] === "string") s[f] = k[f].slice(0, 80);
  if (ANAFFIG[k.fig]) s.fig = k.fig;
}
/* To Analyser and back to the picture one came from */
function anaToggle() {
  const i = A.views.findIndex((v) => v[1] === "ana");
  if (S.view === i) S.view = A.views[anaToggle.was]?.[1] === "ana" || anaToggle.A !== A.id ? 0 : anaToggle.was;
  else [anaToggle.was, anaToggle.A, S.view] = [S.view, A.id, i];
  if (A.views[S.view][1] === "ana" && A.id === "kommune") S.view = A.views.findIndex((v) => v[1] === "map");
  playing = false;
  ANA.key = "";
  rail();
  apply();
  wake();
  $("sub").querySelector('[aria-pressed="true"]')?.focus();
}
/* Which surfaces under a point of the menu have an analysis, for the row under the tab. The one the reader is on is always among them. */
const anaIn = (nav) => {
  const has = (id) => id === "kommune" || (!!ANAF[id] && (id !== "forbedring" || hasJourney())),
    L = (NAV.find((n) => n[0] === nav)?.[1] || []).filter((id) => has(id) && !IMPS.includes(id)),
    more = nav === "Lovverk" ? ["feil"] : [], // the improvements belong to all of them, and are analysed from «Forbedre»
    here = partOf(A.id);
  L.sort((a, b) => (b === "kommune") - (a === "kommune"));
  return !L.length ? [] : [...new Set([...L, ...more, ...(has(here) ? [here] : [])])];
};
/* To the analysis of a surface, this one or another. The menu stays where it is, also for the errors and the improvements, which belong to several. */
function anaGo(id) {
  if (id === A.id || (id === partOf(A.id) && fOf2())) return isAna() || anaToggle();
  if (IMPS.includes(id)) {
    if (!IMPS.includes(partOf(A.id))) impGo.from = A.id;
    impHome(navN());
  }
  anaGo.to = id;
  location.hash = id;
}
/* The tab: the analysis of the surface one is on, or the first one there is. Kommune has one of its own, which comes first. */
const anaTab = () => {
  const L = anaIn(navN()),
    here = partOf(A.id);
  anaGo(navN() !== "Kommune" && L.includes(here) ? here : L[0]);
};
/* ---- The axes, in the left bar ---- */
function fRail() {
  const n = fNow(),
    opt = (L, now) => L.map((c) => el("option", { value: c.id, selected: c.id === now ? "" : null }, c.name)),
    set = (o) => {
      Object.assign(S, { fig: "" }, o);
      ANA.key = "";
      rail();
      apply();
    },
    pick = (id, label, kids, f) =>
      el("div", { class: "axis" }, el("label", { class: "lab", for: id }, label), el("select", { class: "f", id, onkeydown: askFirst, onchange: (e) => f(e.target.value) }, kids)),
    xNow = n.xm?.id || n.cat?.id || "rad",
    hue = (n.by || n.pb)?.id || "",
    now = { y: n.ym.id, x: xNow, by: hue, sz: n.sz?.id || "" },
    [G2, N2] = [n.byL.filter((c) => !c.num), n.byL.filter((c) => c.num)],
    T = fTries(n),
    on = (t) => n.ym.id === t[1] && xNow === t[2] && hue === (t[3].by || ""),
    asks = Object.keys(FASK).filter((k) => T.some((t) => t[3].ask === k)),
    ask = asks.includes(fRail.ask?.[A.id]) ? fRail.ask[A.id] : T.find(on)?.[3].ask || asks[0];
  fFetch(n.F);
  return [
    el(
      "div",
      { class: "tries" },
      el("b", { class: "lab" }, "Hva lurer du på?"),
      el(
        "div",
        { class: "chips", role: "group", "aria-label": "Hva lurer du på?" },
        asks.map((k) =>
          el(
            "button",
            {
              type: "button",
              class: "chip",
              "aria-pressed": k === ask,
              title: FASK[k][1],
              onclick: () => {
                (fRail.ask ||= {})[A.id] = k;
                rail();
                $("rail").querySelector('.tries .chip[aria-pressed="true"]')?.focus();
              },
            },
            FASK[k][0],
          ),
        ),
      ),
      el("small", { class: "soft" }, FASK[ask]?.[1]),
      T.filter((t) => t[3].ask === ask).map((t) => {
        const [w, y, x, o] = t;
        return el(
          "button",
          {
            type: "button",
            "aria-pressed": on(t),
            onclick: () => {
              S.focus = new Set(); // what AI had picked out for a question would narrow the answer to another
              (fRail.ask ||= {})[A.id] = ask;
              if ("kinds" in o) S.kinds = new Set(A.kinds.map((_, i) => i).filter((i) => !o.kinds || o.kinds.includes(A.kinds[i][0])));
              if (o.span) {
                [S.from, S.to] = o.span();
                S.t = S.to;
                S.tf = null;
              }
              set({ y, x, by: o.by || "", sz: o.sz || "", fig: o.fig || "" });
              if (innerWidth < 761) $("stage").scrollIntoView({ block: "start" });
            },
          },
          thumb(fThumb(n, y, x)),
          el("span", {}, w),
        );
      }),
    ),
    el("b", { class: "lab own" }, "Eller sett sammen selv"),
    pick("mea", "Y-aksen: hva vil du måle?", opt(n.YL, n.ym.id), (v) => set({ ...now, y: v })),
    pick(
      "xax",
      "X-aksen: sett det opp mot",
      [
        n.XL.length ? el("optgroup", { label: "Del opp etter" }, opt(n.XL, xNow)) : null,
        n.ym.how === "n" ? null : el("optgroup", { label: "Én for én" }, el("option", { value: "rad", selected: xNow === "rad" ? "" : null }, "Rangert, de høyeste først")),
        n.ym.how === "n" || !n.nums.length ? null : el("optgroup", { label: "Et annet tall" }, opt(n.nums, xNow)),
      ].filter(Boolean),
      (v) => set({ ...now, x: v }),
    ),
    n.byL.length
      ? pick(
          "byx",
          "Fargene viser",
          [
            el("option", { value: "", selected: hue ? null : "" }, "Ingen inndeling"),
            G2.length ? el("optgroup", { label: "Grupper" }, opt(G2, hue)) : null,
            N2.length ? el("optgroup", { label: "Et tall, fra lyst til mørkt" }, opt(N2, hue)) : null,
          ].filter(Boolean),
          (v) => set({ ...now, by: v }),
        )
      : null,
    n.x === "tall" && n.nums.length > 1
      ? pick("szx", "Størrelsen viser", [el("option", { value: "", selected: n.sz ? null : "" }, "Alle er like store"), ...opt(n.nums.filter((c) => c !== n.xm), n.sz?.id)], (v) => set({ ...now, sz: v }))
      : null,
  ].filter(Boolean);
}
/* The ready-made analyses that this build has the numbers for */
const fTries = (n) =>
  n.F.try.filter(([, y, x, o]) => n.YL.some((c) => c.id === y) && (x === "rad" || [...n.XL, ...n.YL].some((c) => c.id === x)) && (!o.by || o.by[0] === "#" || n.XL.some((c) => c.id === o.by)));
const fThumb = (n, y, x) => {
  const Y = n.YL.find((c) => c.id === y),
    c = n.XL.find((z) => z.id === x);
  return x === "rad" ? "bars" : !c ? "scatter" : c.as ? "cols" : Y.how === "med" ? "swarm" : "bars";
};
/* Whether AI found, wrote or sorted what these columns show, or, with rows, the rows that are counted. Kommune's figures share the legend and have no surface (n.F). */
function fKi(n, C, rows) {
  return C.some((c) => c && (c.ki || /^Mulige|KI$/.test(c.h || "") || n.F?.kiCols?.includes(c.h))) || (!!rows && !!n.F?.kiRows && !!n.has?.some(n.F.kiRows));
}
/* The services of the state and those of the kommuner have each their own list of areas, so one field can stand twice under two names, as «Helse og sykdom» and «Helse og omsorg».
   No source says which are the same, so they are not joined; where a figure of the areas has both lists, the answer says the order may change (issue #1556). */
function fSplitW(n) {
  if (!n.cat || n.x === "tid" || !((A.id === "tjenester" && n.cat.h === "Område") || (A.id === "krav" && n.cat.h === "@tema"))) return "";
  const M = (fSplitW.m ||= (DATA.services || []).reduce((m, s) => m.set(s[1], (m.get(s[1]) || 0) | (s[2] === "stat" ? 1 : 2)), new Map())),
    on = new Set(n.G.filter((g2) => g2.v).map((g2) => M.get(g2.k)));
  return on.has(1) && on.has(2) ? "Statens og kommunenes tjenester har hver sin liste over områder, så det samme feltet kan stå to ganger med ulike navn. Rekkefølgen kan bli en annen om de slås sammen." : "";
}
/* ---- The words of the report, worked out by the page from the rows ---- */
function fSays(n) {
  const { ym: y, F, has, G } = n,
    pc = (v) => nf((v / n.sum) * 100, (v / n.sum) * 100 < 1 ? 1 : 0) + " prosent",
    // The shares are of what is in the figure; where some rows are not, «alt» would be read as all the line counts (issue #1556)
    alt = has.length < n.R.length ? (y.how === "n" ? " av de " + nf(has.length) + " i figuren" : " av alt i figuren") : " av alt",
    L = [];
  if (!has.length) return ["Ingen rader i dette utvalget har tallene som trengs."];
  if (n.x === "tall") {
    const P = has.map((r) => [n.xm.val(r), y.val(r)]),
      r = P.length < 8 ? null : rankCorr(P);
    if (r == null) L.push("Det er for få med begge tallene til å si noe om sammenhengen.");
    else {
      L.push(
        "Det er " + corrW(r) + " mellom de to tallene, men figuren viser ikke årsaken" + (Math.abs(r) < 0.15 ? "." : ": Jo høyere tall for " + lower1(n.xm.name) + ", jo " + (r > 0 ? "høyere" : "lavere") + " er oftest tallet for " + lower1(y.name) + "."),
      );
      const t = [...has].sort((a, b) => y.val(b) - y.val(a))[0];
      L.push("Høyest på y-aksen er " + rowN(t) + ", med " + fv(y.val(t), y) + ".");
      L.push("Regnet fra −1 til 1 er sammenhengen " + nf(r, 2) + ", målt i " + fCount(P.length, F) + ".");
    }
  } else if (n.x === "rad") {
    const T = [...has].sort((a, b) => y.val(b) - y.val(a)),
      m = midOf(has.map(y.val));
    L.push("Høyest er " + rowN(T[0]) + ", med " + fv(y.val(T[0]), y) + (T[1] ? ". Så følger " + rowN(T[1]) + " med " + fv(y.val(T[1]), y) : "") + ".");
    if (y.how === "sum" && n.sum > 0 && T.length > 10 && y.val(T.at(-1)) >= 0) L.push("De ti høyeste har til sammen " + pc(add(T.slice(0, 10).map(y.val))) + alt + ".");
    if (T.length > 3) L.push("Den midterste har " + fv(m.q2, y) + ", og den laveste har " + fv(m.lo, y) + ".");
  } else if (y.how === "med") {
    const T = [...G].filter((g2) => g2.n).sort((a, b) => b.v - a.v);
    if (T.length > 1) L.push("Høyest ligger «" + T[0].name + "», der den midterste har " + fv(T[0].v, y) + ". Lavest ligger «" + T.at(-1).name + "» med " + fv(T.at(-1).v, y) + ".");
    else L.push("Den midterste har " + fv(T[0].v, y) + ".");
  } else {
    const T = [...G].filter((g2) => !g2.old).sort((a, b) => b.v - a.v),
      of = (g2) => fv(g2.p.get(n.look), { ...y, unit: "" }) + " av " + fv(g2.v, y);
    if (n.look && n.sum) {
      const p1 = (g2) => nf((g2.p.get(n.look) / g2.v) * 100) + " prosent i " + g2.name,
        Q = [...T].sort((a, b) => b.p.get(n.look) - a.p.get(n.look)),
        Z = G.filter((g2) => !g2.old && g2.v);
      if (n.x === "tid") L.push("«" + asShown(n.look) + "» er " + p1(Z[0]) + (Z.length > 1 ? " og " + p1(Z.at(-1)) : "") + ".");
      else
        L.push(
          // where AI has read which part a row is in, the sentence that names the first says so itself (rule 4 in AGENTS.md)
          (fKi(n, [n.by]) ? "Etter KIs lesning, som ikke er validert, er " + Q[0].name + " øverst for «" + asShown(n.look) + "»: " : "Øverst for «" + asShown(n.look) + "» er " + Q[0].name + ": ") +
            of(Q[0]) +
            (Q[1] ? ". Så følger " + Q[1].name + " med " + of(Q[1]) : "") +
            ".",
        );
      const all = add(has.filter((r) => n.by.val(r) === n.look).map(y.val));
      L.push("Til sammen er det " + fv(all, { ...y, unit: "" }) + " av " + fv(n.sum, y) + ", eller " + pc(all) + ".");
    }
    if (n.x === "tid") {
      L.push("Høyest er " + T[0].name + ": " + fv(T[0].v, y) + ", eller " + pc(T[0].v) + alt + ".");
      const old = G.find((g2) => g2.old);
      if (old) L.push("Søylen «Før» er årene før " + old.old + " samlet: " + fv(old.v, y) + ".");
    } else if (T.length === 1) L.push("Alt ligger i «" + T[0].name + "»: " + fv(T[0].v, y) + ".");
    else if (n.few) {
      // The question is about the fewest, so the answer names them first; the largest comes after
      const S2 = [...T].reverse(),
        one = S2.filter((g2) => g2.v === 1).length;
      L.push("Færrest har «" + S2[0].name + "» med " + fv(S2[0].v, y) + ", og «" + S2[1].name + "» med " + fv(S2[1].v, y) + ".");
      if (y.how === "n" && one > 1) L.push(nf(one) + " av " + nf(T.length) + " har bare én.");
      L.push("Størst er «" + T[0].name + "»: " + fv(T[0].v, y) + ", eller " + pc(T[0].v) + alt + ".");
    } else {
      L.push("Størst er «" + T[0].name + "»: " + fv(T[0].v, y) + ", eller " + pc(T[0].v) + alt + ". Så følger «" + T[1].name + "» med " + pc(T[1].v) + ".");
      if (T.length > 6 && !n.cat.many) L.push("De tre største har til sammen " + pc(T[0].v + T[1].v + T[2].v) + ".");
    }
    if (n.by && n.sum && !n.look) {
      const P = [...n.hue.L, ""].map((l) => [l, add(has.filter((r) => ((w) => (n.hue.col.has(w) ? w : ""))(n.by.val(r)) === l).map(y.val))]).sort((a, b) => b[1] - a[1])[0];
      if (P[0]) L.push("Fordelt på " + lower1(n.by.name) + " er «" + asShown(P[0]) + "» størst, med " + pc(P[1]) + ".");
    }
  }
  const sp = fSplitW(n);
  if (sp) L.splice(Math.min(1, L.length), 0, sp);
  // What the question needs said besides, and that AI found or sorted what is counted, in the first sentence of the answer (issue #1556)
  const say = n.t?.[3].say,
    w = typeof say === "function" ? say(n) : say;
  if (w) L.splice(Math.min(1, L.length), 0, w);
  if (L.length && !L[0].startsWith("Etter KIs lesning") && fKi(n, [y, n.xm || n.cat], true)) L[0] = "Det som er talt, bygger på det KI har funnet eller sortert, og er ikke validert. " + L[0];
  return L;
}
function fCare(n) {
  const L = [],
    out2 = n.R.length - n.has.length,
    y = n.ym;
  if (out2) L.push(nf(out2) + " av " + fCount(n.R.length, n.F) + " er ikke med i figuren, fordi det ikke står noe om dette for dem.");
  if (n.F.time && n.x === "tid") {
    const a = S.from,
      b = fEnd();
    if (iso(a).slice(5) !== "01-01" || iso(b).slice(5) !== "12-31") L.push("Perioden går fra " + say(a) + " til " + say(b) + ". Det første og det siste året kan derfor være ufullstendig.");
  }
  if (n.x === "tid" && /sist endret/i.test(n.cat.h)) L.push("Hver er med én gang, i det siste året den ble endret. Figuren viser altså ikke alle endringene.");
  if (y.how === "med" && n.cat) L.push("Den midterste er tallet der halvparten har mer og halvparten har mindre. Streken viser den midterste halvdelen. Den er ikke en feilmargin.");
  if (A.id === "lover" && n.cat && ["Forskrifter", "Veiledere", "Tjenester", "Skjemaer"].includes(y.h)) L.push("Den samme forskriften, tjenesten, veilederen eller det samme skjemaet kan høre til flere regler, og er da talt for hver av dem.");
  if (n.cat?.many) L.push("En rad kan stå i flere grupper, så gruppene kan til sammen bli mer enn alt.");
  if (y.h === "Minutter per rapport" && n.has.some((r) => r.hand))
    L.push("For " + nf(n.has.filter((r) => r.hand).length) + " av rapportene har registeret ingen tid for å sende elektronisk. For dem er tiden registerets anslag for å gjøre det for hånd.");
  if (n.x === "tall") L.push("Andre forhold kan ligge bak begge tallene.");
  if (n.lg) L.push("Aksen øker ti ganger for hvert hovedsteg, fordi noen få tall er mye større enn resten." + (n.zero ? " De som har null, står helt ved kanten." : ""));
  for (const c of [y, n.xm, n.cat, fHueW(n), n.sz]) {
    const t = c?.tip && c.name + ": " + asShown(typeof c.tip === "function" ? c.tip() : c.tip);
    if (t && !L.includes(t)) L.push(t);
  }
  L.push(asShown(A.src));
  return L;
}
/* The sources of this figure: those of the columns it shows first, then the surface's own, each once; and what one must know of them (issue #1556) */
function fSrcOf(n) {
  const P = [n.ym, n.xm || n.cat, fHueW(n), n.sz].map((c) => c && n.F.srcBy?.[c.h]).filter(Boolean),
    L = [...P.flatMap((p) => p.src || []), ...(P.some((p) => p.alone) ? [] : n.F.src)];
  return { src: L.filter((x, i) => L.findIndex((z) => z[1] === x[1]) === i), notes: [...new Set(P.map((p) => p.note).filter(Boolean))] };
}
/* The words under the figure, with the mark of AI where AI has made or sorted what is counted */
function fWordsIn(n) {
  const T = fSays(n),
    open = $("ant").querySelector("details")?.open,
    next = fTries(n).find((t) => n.ym.id === t[1] && (n.xm?.id || n.cat?.id || "rad") === t[2] && ((n.by || n.pb)?.id || "") === (t[3].by || ""))?.[3].next;
  // The answer stands over the figure, so that one knows what to look for
  $("anas").textContent = fSub(n);
  $("anl").replaceChildren(T.slice(0, 2).join(" "), " ", el("span", { class: "soft" }, "Regnet ut av siden."));
  $("ant").replaceChildren(
    ...[
      next ? el("p", {}, el("b", {}, "Spør videre: "), next) : null,
      FREAD[n.fig] ? el("p", { class: "soft" }, FREAD[n.fig]) : null,
      A.mark ? el("p", { class: "ank" }, kib(...A.mark.slice(1)), el("span", {}, A.mark[0])) : null,
      !A.mark && fAi([n.ym, n.xm, n.cat, fHueW(n), n.sz]) ? el("p", { class: "soft" }, "Et program og KI har funnet pliktene, feilene og forenklingene. Ikke validert.") : null,
      el(
        "div",
        { class: "ans" },
        ((o) =>
          el(
            "span",
            { class: "soft" },
            o.src.length > 1 ? "Kilder: " : "Kilde: ",
            o.src.flatMap((x, i, L) => [i ? (i === L.length - 1 ? " og " : ", ") : "", out(x[1], x[0])]),
            o.notes.length ? ". " + o.notes.join(" ") : "",
          ))(fSrcOf(n)),
        el("details", { open: open ? "" : null }, el("summary", {}, "Mer om tallene"), el("ul", {}, [...T.slice(2), ...fCare(n)].map((t) => el("li", {}, t)))),
      ),
    ].filter(Boolean),
  );
}
/* The numbers behind the figure, for a spreadsheet */
function fRows(n) {
  const { ym: y, G } = n;
  if (n.x === "rad" || n.x === "tall")
    return [
      ["Navn", fU(y), ...[n.xm, n.sz].filter(Boolean).map(fU), ...(n.pb ? [n.pb.name] : []), "Uthevet"],
      ...[...n.has].sort((a, b) => y.val(b) - y.val(a)).map((r) => [rowN(r), y.val(r), ...[n.xm, n.sz].filter(Boolean).map((c) => c.val(r)), ...(n.pb ? [n.pb.val(r) ?? ""] : []), n.hi.includes(r) ? "Ja" : ""]),
    ];
  if (y.how === "med") return [[n.cat.name, "Antall", fU(y) + ", den midterste", "Den midterste halvdelen fra", "Den midterste halvdelen til"], ...G.map((g2) => [g2.name, g2.n, g2.m.q2, g2.m.q1, g2.m.q3])];
  const P = n.by ? [...n.PL, ...(n.hue.rest ? [""] : [])] : [];
  return [
    [n.cat.name, fU(y), "Prosent av alt", ...P.map((l) => asShown(l) || "Andre")],
    ...G.map((g2) => [g2.old ? "Før " + g2.old : g2.name, g2.v, n.sum ? +((g2.v / n.sum) * 100).toFixed(1) : null, ...P.map((l) => g2.p.get(l))]),
    ["Til sammen", n.sum, n.sum ? 100 : null, ...P.map((l) => (n.cat.many ? null : add(G.map((g2) => g2.p.get(l)))))],
  ];
}
function fLegend(n) {
  const k = (c, w, t) => el("span", { class: "lk" }, el("i", { class: t || "", style: "--c:" + cv(c) }), w),
    // A press on a colour shows that part alone, and once more brings the rest back
    part = (H, c, l) => {
      const w = l ? asShown(l) : "Andre og ikke oppgitt",
        col = l ? H.col.get(l) : "mute",
        sh = H.sh && (H.sh.get(l) || "o");
      return el(
        "button",
        {
          type: "button",
          class: "lk lkb",
          "aria-pressed": "false",
          title: "Vis bare denne",
          onclick: (e) => {
            const b = e.currentTarget,
              on = b.getAttribute("aria-pressed") !== "true",
              v = $("ana").querySelector(".anv");
            b.parentNode.querySelectorAll(".lkb").forEach((x) => x.setAttribute("aria-pressed", String(x === b && on)));
            v.classList.toggle("iso", on);
            v.querySelectorAll("[data-h]").forEach((x) => x.classList.toggle("on", on && x.getAttribute("data-h") === (l ? asShown(l) : "Andre")));
          },
        },
        sh ? sv("svg", { viewBox: "0 0 14 14", width: 13, height: 13, "aria-hidden": "true" }, sv("path", { d: shapeD(sh, 7, 7, 5), style: "fill:" + cv(col) })) : el("i", { style: "--c:" + cv(col) }),
        w,
      );
    },
    all = (H, c, more) => [el("span", { class: "lk" }, c.name + (fKi(n, [c]) ? " (KIs lesning, ikke validert)" : "") + ":"), ...[...(n.by ? n.PL : H.L), ...(more ? [""] : [])].map((l) => part(H, c, l))],
    hot = n.hi.length ? k("ink", "Den du har valgt", "dot ring2") : null,
    size = n.sz ? el("span", { class: "lk soft" }, "Jo større prikk, jo høyere tall for " + lower1(n.sz.name)) : null;
  if (n.by && n.fig !== "rute") return all(n.hue, n.by, n.hue.rest || n.G.some((g2) => g2.p.get("") > 0));
  if (n.fig === "rute") return [el("span", { class: "lk soft" }, "Jo sterkere farge, jo høyere tall. Tallet står i hver rute.")];
  if (!n.fl) return all(n.dots, n.pb, n.dots.rest || n.G.some((r) => !n.dots.col.has(n.pb.val(r))));
  const tone = n.pb && fHueW(n) ? all(n.dots, n.pb, n.dots.rest || n.has.some((r) => !n.dots.col.has(n.pb.val(r)))) : null;
  if (n.fig === "punktf") return [...(tone || [k("law", "Hver prikk er en rad i tabellen under", "dot")]), n.line ? k("ink", "Linjen som passer best, og hvor sikker den er", "lin") : null, size, tone ? hot : n.hi.length ? k("svc", "Den du har valgt", "dot") : null].filter(Boolean);
  if (n.fig === "prikkf") return [...(tone || [k("law", "Hver prikk er en rad i tabellen under", "dot")]), k("ink", "Den midterste i gruppen", "lin")];
  if (tone) return tone;
  if (n.ym.how === "med" && n.cat) return [k("law", "Den midterste"), k("ink", "Den midterste halvdelen", "wis")];
  return [];
}
