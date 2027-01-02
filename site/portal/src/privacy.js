// ---- the privacy statement (issue #640) -------------------------------------------------------------------------------------
// What is kept, where, for how long and how to have it deleted. Written from what the code does: the pages' use of the browser's
// storage, and netlify/functions/feedback.mjs. tests/test_privacy_statement.py fails when a page keeps something under a name that
// is not in KEPT, or when the feedback form sends a field that is not in SENT, so that the statement is changed with the code.
const PRIVACY = { written: "2027-01-01", model: "Claude Opus 5.6" };
const KEPT = [   // [the names in the browser's storage, without "lovgraf." in front; what the reader is told]
  [["tema"], "om du har valgt dag- eller nattvisning"],
  [["rolle"], "området du har valgt under «Område»"],
  [["kommune", "kommune-navn", "lagret", "fant"], "kommunen du har valgt"],
  [["folger"], "tjenesteområdene du følger"],
  [["sist"], "de åtte siste sidene du så på, til listen «Sist sett»"],
  [["endringer-vindu", "siste-lovdag"], "hvor langt tilbake du vil se endringer, og hvor nye lovdataene var sist du så på dem"],
  [["arbeidsbenk.", "arbeidsbenk-etat"], "utkast du skriver i en arbeidsbenk, og etaten du har valgt der"],
  [["lab.", "labfelt."], "forsøkene dine i Lovlab: teksten du prøver, vurderingene dine og svar fra KI du har limt inn"],
  [["sim.ways", "sim.assumptions", "sim.events", "sim.floor"], "veiene dine i SIM Norge, planen for gulvet, antakelsene du har endret, og hendelsene du har lagt inn"],
  [["beslutning."], "beslutninger du har lagret under en sammenligning, med det du skrev om dem"],
  [["tvilling-valg", "tvilling-valg-en"], "valgene dine på de nye flatene (/tvilling/): flaten du sist så på, kommunen du har låst til, filtre, søk og kolonner, veien din i SIM Norge, og utkast du skriver i Lovlab der"],
  [["tvilling-ruter"], "hvor store du har gjort rutene på de nye flatene"],
  [["testkode"], "at koden du skrev for å komme inn i testperioden, var riktig"],   // told only while the code is asked for (core/publish/ogl_publish/testgate.py)
  [["ikke-tell"], "at du har bedt om at sidene du åpner, ikke telles"],
];
const SENT = [   // [the field; what the reader is told]
  ["kind", "hva slags melding det er"], ["area", "området du valgte"], ["kommune", "nummeret på kommunen, hvis du sto på siden til en kommune"], ["message", "teksten du skrev"],
  ["source", "lenken til kilden"], ["says", "det du skrev at kilden sier"],
  ["page", "adressen til siden du sto på"], ["view", "overskriften på siden. Sto du på et søk, står søkeordene dine i adressen og kan stå i overskriften, og da blir de offentlige. Fra Tvillingen er det i stedet flaten og bildet du så, raden du hadde åpnet, kommunen du har låst til, tiden, filtrene du hadde valgt, og størrelsen på vinduet. Derfra følger ord du har søkt med, ikke med"], ["build", "hvilken utgave av dataene du så"],
  ["row", "henvisningen meldingen gjelder, hvis du kom fra listen over mulige utdaterte henvisninger"], ["answer", "svaret ditt om den"],
  ["credit", "at du vil bli nevnt i endringen på GitHub, hvis du krysset av for det"], ["kudos", "at vi kan takke deg offentlig på nett, hvis du krysset av for det"],
];
// Everything this site has kept in the browser, and nothing another site has: a browser keeps each site's things apart.
function forgetAll() {
  for (const kind of ["localStorage", "sessionStorage"]) {
    try { for (const key of Object.keys(window[kind])) if (key.startsWith("lovgraf")) window[kind].removeItem(key); } catch (error) { /* the browser keeps nothing */ }
  }
}
function forgetButton() {   // asked twice, since a draft in a workbench is gone for good
  const says = el("p", { role: "status" }), first = el("button", { type: "button" }, "Slett alt som er lagret i denne nettleseren");
  const sure = el("button", { type: "button", class: "primary" }, "Ja, slett"), no = el("button", { type: "button" }, "Avbryt"), ask = el("p", { hidden: "" }, "Utkast og beslutninger du har lagret, blir også borte og kan ikke hentes tilbake. Har du bedt om ikke å bli telt, må du velge det på nytt. ", sure, " ", no);
  const open = on => { ask.hidden = !on; first.hidden = on; (on ? sure : first).focus(); };
  first.addEventListener("click", () => { says.textContent = ""; open(true); });
  no.addEventListener("click", () => open(false));
  sure.addEventListener("click", () => {
    forgetAll(); trail = []; for (const key of Object.keys(kept)) delete kept[key];   // also what the page itself remembers during the visit
    showRole(""); delete document.documentElement.dataset.theme; theme.paint(document.getElementById("tema"));
    open(false); says.textContent = "Alt er slettet fra denne nettleseren.";
  });
  return el("div", {}, el("p", {}, first), ask, says);
}
async function privacyView() {
  const movedOn = pageWatch();
  const body = await api("/build").catch(() => null);
  if (movedOn()) return;
  const items = lines => el("ul", {}, lines.map(l => el("li", {}, l)));
  const part = (title, ...nodes) => el("section", { class: "group", style: "margin-top:28px" }, el("h2", { class: "small" }, title), nodes);
  const out = (href, words) => el("a", { href, rel: "noopener" }, words);
  const mail = part("Hvis du ber om varsel på e-post",
    el("p", {}, "Da lagrer vi e-postadressen din, nummeret på saken og om du har sagt ja til spørsmål. Vi bruker det bare til å varsle deg om saken. Adressen vises ikke i den offentlige saken."),
    items(["Du må bekrefte adressen først. Gjør du ikke det, slettes den etter sju dager.",
      "Ellers slettes den når saken er ferdig eller når du stopper varslene, og senest etter ett år. Alle e-postene om saken har en lenke for å stoppe, unntatt den siste, for da slettes adressen uansett.",
      "Den lagres hos Netlify i Frankfurt. E-posten sendes fra Danielsen Digital gjennom Gmail, som er levert av Google.",
      "E-postene vi har sendt deg, kan bli liggende i postkassen de ble sendt fra, også etter at adressen er slettet hos Netlify. Be oss slette dem hvis du vil.",
      "En kode laget av adressen lagres i omtrent et døgn, så ingen kan bruke skjemaet til å sende deg mange e-poster.",
      "Sier du ja til spørsmål, får den offentlige saken en etikett som viser det. Svarer du på et spørsmål, blir svaret offentlig i saken."]));
  mail.hidden = true;
  const support = part("Hvis du gir penger",
    el("p", {}, "Du gir på GitHub Sponsors, ikke her. GitHub tar imot betalingen etter sine egne vilkår. Vi får ikke kortnummeret ditt. Den ansvarlige for nettstedet kan se GitHub-brukernavnet ditt og beløpet hos GitHub."),
    el("p", {}, "Du velger hos GitHub hvem andre som kan se at du gir. Vi viser bare summer, og nevner deg ikke uten at du har sagt ja."));
  support.hidden = true;
  onTheWayFile().then(list => { support.hidden = !(list && list.giving); });   // shown when the page "Bidra" has the way to give (issue #1531)
  // Shown only where the form offers it (issue #609): the form has the choice, and the host says that it can send mail.
  if (document.getElementById("feedback-notice")) fetch("/api/varsel").then(r => r.ok ? r.json() : null).then(said => { mail.hidden = !(said && said.on === true); }).catch(() => { /* no answer: it stays hidden */ });
  show(el("p", { class: "overline" }, "Om nettstedet"), el("h1", { class: "small" }, "Personvern"),
    el("p", { class: "lead" }, "Du kan bruke Forvaltningstvilling Norge uten å si hvem du er. Her står det hva som lagres, hvor, hvor lenge, og hvordan du får det slettet."),
    items([(window.testPeriod ? "Siden ber om en felles kode i testperioden, men du logger ikke inn. Den" : "Siden har ingen innlogging, og den") + " bruker ingen informasjonskapsler.",
      "Vi teller hvilke sider som åpnes, men ikke hvem som åpner dem. Du kan si nei.",
      "Valgene dine lagres bare i din egen nettleser.",
      "Det du sender med skjemaet «Si fra», blir offentlig."]),
    el("div", { class: "note", role: "note" }, el("strong", {}, "Skrevet av KI. "), "Teksten er skrevet av " + PRIVACY.model + " " + day(PRIVACY.written) + " ut fra hvordan koden virker. Ingen jurist har kontrollert den."),
    part("I nettleseren din",
      el("p", {}, "Dette kan bli lagret i nettleseren på enheten du bruker. Noe lagres bare ved at du åpner en side: de siste sidene du så på, flaten du sist så på under /tvilling/, og hvor nye lovdataene var. Kommunen din kan også bli lagret når siden finner den med posisjonen, se «Når du åpner en side». Resten lagres når du velger eller skriver noe. Det som er lagret, sendes ikke til oss."),
      el("p", {}, "Har nettleseren din en innebygd KI som støtter WebMCP, kan den hente forsøket ditt i Lovlab, målet du har skrevet og tekstene som er koblet til paragrafen. Den kan også levere et svar på siden. Vi sender ingenting til den. Leverandøren av KI-en bestemmer hva som skjer med teksten."),
      items(KEPT.filter(([names]) => window.testPeriod || names[0] !== "testkode").map(([, words]) => words)),
      el("p", {}, "Det ligger der til du sletter det. Bruker du en felles maskin, bør du slette det når du er ferdig."), forgetButton()),
    window.testPeriod ? part("Når du ber om en kode",
      el("p", {}, "I testperioden må du ha en kode for å komme inn. Alle testere får den samme, så den viser ikke hvem du er. Ber du om den på LinkedIn, får vi navnet ditt og det du skriver. Vi bruker det bare til å svare deg om testen. Det blir liggende på LinkedIn til vi sletter det, og du kan be oss slette det.")) : null,
    part("Når du åpner en side",
      el("p", {}, "Nettstedet ligger hos Netlify, et amerikansk selskap. Netlify får IP-adressen din og hvilke filer nettleseren henter. Filene kan vise omtrent hva du ser på eller søker etter."),
      el("p", {}, "Netlify logger IP-adresser for å finne feil og stoppe angrep, og loggingen kan ikke slås av. I 2021 opplyste Netlify at loggene lagres i mindre enn 30 dager. ", out("https://answers.netlify.com/t/can-access-logs-be-turned-off/34557", "Les svaret fra Netlify"), " eller ", out("https://www.netlify.com/privacy/", "Netlifys personvernerklæring"), "."),
      el("p", {}, "Bruker du knappen som finner kommunen din, spør nettleseren deg først. Har du sagt ja før og ikke valgt kommune, finner kommunesiden posisjonen når du åpner den, uten at du trykker på knappen. Du kan trekke tilbake tillatelsen i nettleseren. Posisjonen brukes bare på enheten din. Den sendes ikke og lagres ikke, men kommunen du kommer til, lagres i nettleseren.")),
    // Netlify puts this script in the page while the owner has its speed measurement on (Real User Monitoring). It is told when it is there, and only then.
    document.getElementById("netlify-rum-container") ? part("Når Netlify måler farten",
      el("p", {}, "Netlify måler også hvor raskt sidene lastes. Et skript fra Netlify sender da nettleser, operativsystem, type enhet, skjermstørrelse, adressen, tidspunktet og målingene til Netlify når du er på nettstedet. Netlify får også IP-adressen din. Adressen kan vise hvilken side du leser. Søkeordene dine er ikke med, og skriptet bruker ikke informasjonskapsler. Valget under om ikke å bli telt, stopper ikke denne målingen.")) : null,
    part("Når vi teller sider",
      el("p", {}, "Vi vil vite hvilke sider som er nyttige, og hvilke kommuner som bruker portalen. Derfor sender siden en liten melding til oss når du åpner en side. Vi teller bare meldinger fra Norge, og lagrer bare hvor mange ganger"),
      items(["hver type side er åpnet i løpet av en uke, for eksempel «En kommunes side» eller «Søk»",
        "det er åpnet en side om hver kommune i løpet av en måned. På de nye flatene (/tvilling/) teller vi ikke hvilken kommune det gjelder",
        "det er åpnet en side fra et nettverk som har en kommunes navn, i løpet av en måned"]),
      el("p", {}, "For å finne nettverket bruker vi IP-adressen din til ett oppslag i internettets navnetjeneste (DNS). Den som driver nettverket, kan da se at noen har spurt om adressen. Slutter navnet på for eksempel kommune.no, legger vi én til på tallet for den kommunen. IP-adressen og resten av navnet lagrer vi ikke. Jobber du i en liten kommune, kan tallet i praksis handle om få personer. Derfor er det bare den ansvarlige for nettstedet som ser det, og det står ikke noe om hvilke sider som ble åpnet."),
      el("p", {}, "Vi lagrer ikke hva du søker etter, hvilken paragraf du leser, eller hvilken kommune du har valgt som din. Tellingen lagrer ingenting i nettleseren din. Tallene ligger hos Netlify i Frankfurt og har ingen slettefrist. ", el("a", { href: "#lesertall" }, "Se hva som leses mest"), "."),
      el("p", {}, "Vil du ikke være med, krysser du av her. Vi teller heller ikke når nettleseren din ber om ikke å bli sporet."), sayNoToCounting()),
    part("Når du bruker «Si fra»",
      el("p", {}, "Meldingen blir en offentlig sak på GitHub, som er eid av Microsoft. Alle kan lese den. Ikke skriv navn, helseopplysninger eller andre personopplysninger. Dette sendes:"),
      items(SENT.map(([, words]) => words)),
      el("p", {}, "Tidspunktet blir også med. Skjemaet spør ikke etter navnet ditt, og IP-adressen din står ikke i saken. Meldingen går gjennom Netlify på veien."),
      el("p", {}, "Krysser du ikke av for å bli nevnt, er du anonym. Krysser du av, nevner vi deg først når du har bekreftet det i en kommentar i saken fra din egen GitHub-konto. Kommentaren og GitHub-brukernavnet ditt er offentlige. Du kan ombestemme deg når som helst. Da tar vi navnet bort der vi kan, men andre kan ha kopiert det."),
      el("p", {}, "Virker ikke skjemaet, får du en lenke som åpner meldingen din på GitHub. Lenken har teksten din i adressen. Sender du den inn der, eller bruker du et av skjemaene på GitHub, står GitHub-brukernavnet ditt offentlig i saken, og GitHubs egne vilkår gjelder."),
      el("p", {}, "Vi bruker KI-verktøy, blant annet Claude fra Anthropic, når vi leser og følger opp saker."),
      el("p", {}, "Saken blir liggende til vi sletter den. Det er ingen fast frist. Andre kan ha kopiert den før det.")),
    mail, support,
    part("Slik får du noe slettet",
      items(["Det som ligger i nettleseren, sletter du selv med knappen over.",
        ["En melding: skriv i ", el("a", { href: "#feedback" }, "«Si fra»"), " hvilket saksnummer det gjelder, og at du vil ha den slettet. Er den sendt med skjemaet her på siden, kan vi ikke se hvem som sendte den. Ikke gjenta det du vil ha bort, for den nye meldingen blir også offentlig."],
        "Vil du ikke skrive det offentlig, ta kontakt direkte. Se under."])),
    part("Hvem som har ansvaret, og rettighetene dine",
      el("p", {}, "Jan Eivind Raa Danielsen er ansvarlig for personopplysningene. Forvaltningstvilling Norge er et privat initiativ og ikke en offentlig tjeneste. Ta kontakt på ", out("https://www.linkedin.com/in/danielsenconsulting", "LinkedIn"), "."),
      el("p", {}, "Vi behandler meldinger og tekniske logger fordi vi trenger det for å rette feil og holde nettstedet trygt. Vi slår opp nettverket når vi teller sider, fordi vi vil vite om kommunene har nytte av portalen. Det kalles berettiget interesse (personvernforordningen artikkel 6 nr. 1 bokstav f)."),
      el("p", {}, "Du kan be om å få se, rette eller slette opplysninger om deg, og du kan protestere mot at vi bruker dem. Du kan også ", out("https://www.datatilsynet.no/om-datatilsynet/kontakt-oss/klage-til-datatilsynet/", "klage til Datatilsynet"), "."),
      el("p", {}, "Innholdet på portalen kommer fra åpne kilder. Noen personer er navngitt der i en offisiell rolle, for eksempel på Stortinget. Er du navngitt og mener det er feil, så si fra.")),
    el("p", { class: "soft" }, "Koden er åpen, så alle kan kontrollere det som står her: ", out(REPO + "/blob/main/site/portal/src/privacy.js", "denne siden"), ", ", out(REPO + "/blob/main/netlify/functions/feedback.mjs", "det som tar imot meldingene"), " og ", out(REPO + "/blob/main/netlify/lib/teller.mjs", "det som teller sidene"), "."));
  foot(body);
  for (const line of view.querySelectorAll(".sources")) line.remove();   // foot names the sources of the data, and this page shows none
}
