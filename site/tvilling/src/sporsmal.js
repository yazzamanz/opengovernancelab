/* ---- The key questions. Each sets the whole work surface for one group of readers: the picture, the columns, the filter and the order. They come from our analysis of what each group must decide. ---- */
const QS = {
  kommune: [
    {
      id: "befolkning",
      n: "Befolkning",
      t: "Hvem bor i kommunen, og hvem blir vi?",
      who: "Kommunalledelse",
      a: "Se hvor andelen på 80 år og eldre vokser mest, og sett den opp mot folketall, flytting og penger. Alder og flytting avgjør hvor mange som trenger hjelp, og hvor mange som kan gi den.",
      view: "Analyse",
      m: "old",
      x: "tid",
      sort: "80+ i 2026",
      cols: [
        "Innbyggere 2026",
        "80+ i 2026",
        "80+ i 2040",
        "18–66 år i 2040",
        "Under 18 år i 2026",
        "Under 18 år i 2040",
        "Folketall til 2040",
        "Netto innflytting per 1 000",
        "Fødte per 1 000",
        "80+ som bor alene",
        "Barn i lavinntektsfamilier",
        "Fylke eller by",
      ],
      act: ["eldre"],
      tries: [
        ["Har små kommuner flest eldre?", "old", "innb", { ask: "na", by: "vekst" }],
        ["Flytter folk dit det er arbeid?", "fig-nettoinnflytting", "fig-arbeidsplasser", { ask: "na", by: "vekst" }],
        ["Blir vi flere eldre?", "old", "tid", { ask: "fram", by: "str", next: "Hvilke tjenester må være på plass før tallet er på det høyeste?" }],
        ["Hvordan endrer alderen seg?", "mix-age", "tid", { ask: "fram" }],
        ["Hvor blir det færre barn?", "d18", "del", { ask: "fram", by: "str", t: 1, next: "Hva kan skolene og barnehagene brukes til når det blir færre barn?" }],
        ["Hvor vokser flest barn opp med lite penger?", "fig-lavinntekt-barn", "fig-ufore", { c: "hh", ask: "prob", by: "str", next: "Hva gjør kommunene som ligger under linjen?" }],
        ["Hvor bor mange eldre alene, og blir flere?", "fig-enslige-eldre", "d80", { c: "hh", ask: "prob", by: "vekst", xt: 1, next: "Hvem kan se til dem som bor alene, og hva kan boliger tett på tjenester gjøre?" }],
        ["Hvor blir det færrest til å hjelpe de eldste?", "age-ratio", "dwork", { c: "ll", ask: "valg", by: "#free_reserve", t: 1, xt: 1, next: "Kommunene nederst til venstre har minst tid. Hva kan de gjøre sammen med naboene?" }],
      ],
    },
    {
      id: "okonomi",
      n: "Økonomi",
      t: "Har kommunen råd til det den må gjøre?",
      who: "Kommunalledelse",
      a: "Kommunene med minst sparepenger står øverst i tabellen. Se dem sammen med gjeld, resultat, rammetilskudd og det de store tjenestene koster.",
      view: "Analyse",
      m: "free_reserve",
      x: "net_loan_debt",
      sort: "Sparepenger",
      asc: 1,
      cols: [
        "Sparepenger",
        "Netto driftsresultat",
        "Netto lånegjeld",
        "Rammetilskudd fra staten {Y}, kr per innb.",
        "Skole og SFO, kr per innb.",
        "Barnehage, kr per innb.",
        "Eldre og omsorg, kr per innb.",
        "Årsverk i administrasjon",
        "Folketall til 2040",
        "{ROBEK}",
        "Fylke eller by",
      ],
      act: ["okonomi", "admin"],
      tries: [
        ["Har de med høy gjeld lite spart?", "free_reserve", "net_loan_debt", { c: "hl", ask: "na", by: "robek" }],
        ["Hva går pengene til?", "mix-use", "rad", { ask: "na" }],
        ["Koster administrasjon mer i små kommuner?", "adm", "innb", { ask: "na", by: "vekst", next: "Hva kan flere kommuner dele på?" }],
        ["Hvem får mange flere eldre og har lite spart?", "free_reserve", "d80", { c: "hl", ask: "fram", by: "vekst", xt: 1, next: "Hva må være bestemt før veksten kommer?" }],
        ["Får kommuner som krymper, mest fra staten?", "rt", "vekst", { ask: "fram", by: "str" }],
        ["Hvor går driftsresultatet?", "net_operating_result", "tid", { ask: "prob", by: "str", next: "Går gruppen din samme vei som de andre?" }],
        ["Hvor har sparepengene krympet?", "siden-free_reserve", "str", { ask: "prob", by: "robek", next: "Ble pengene brukt på noe som varer, eller på drift?" }],
        ["Hvem har råd til å vente, og hvem har ikke?", "net_operating_result", "free_reserve", { c: "ll", ask: "valg", by: "#net_loan_debt", next: "Nederst til venstre er det både minus og lite spart. Hva kan tas først der?" }],
      ],
    },
    {
      id: "tjenester",
      n: "Tjenester",
      t: "Hva får innbyggerne, og hva koster det?",
      who: "Kommunalpolitikk",
      a: "Skole, barnehage, omsorg og barnevern side om side. Sett det kommunen bruker, opp mot det innbyggerne får, og spør om det som skiller seg ut, før dere vedtar.",
      view: "Analyse",
      m: "fig-grunnskolepoeng",
      x: "fig-skolekroner",
      sort: "Grunnskolepoeng",
      cols: [
        "Grunnskolepoeng",
        "Elever per lærer",
        "Skole, kr per elev i alderen 6–15",
        "Fravær per elev",
        "Barn i barnehage",
        "Barn per ansatt i barnehage",
        "80+ med hjelp hjemme",
        "80+ på institusjon",
        "Leger per 10 000",
        "Barnevern ferdig innen tre måneder",
        "Eldre og omsorg, kr per innb.",
        "Fylke eller by",
      ],
      tries: [
        ["Følger karakterer og penger hverandre?", "fig-grunnskolepoeng", "fig-skolekroner", { ask: "na", by: "str" }],
        ["Hjelp hjemme eller på institusjon?", "fig-hjemmetjeneste", "fig-sykehjem", { ask: "na", by: "str" }],
        ["Hvor er det få leger?", "fig-leger", "str", { ask: "na", by: "del" }],
        ["Hvor trengs det flest nye plasser til eldre?", "plass", "str", { ask: "fram", by: "vekst", t: 1, next: "Hvor mange kan bo hjemme lenger hvis de får hjelp tidlig?" }],
        ["Hvor blir det flere barn, men mange lærere nær pensjon?", "fig-larere-60", "d18", { c: "hh", ask: "fram", by: "str", xt: 1, next: "Hvem skal ta over, og når må de begynne på utdanningen?" }],
        ["Koster skolen mest der det blir færre barn?", "fig-skolekroner", "d18", { c: "lh", ask: "fram", by: "str", xt: 1, next: "Hvilke skoler kan brukes på en annen måte?" }],
        ["Rekker barnevernet fristen?", "fig-undersokelsestid", "tid", { ask: "prob", by: "str", next: "Hvor mange saker har hver ansatt der fristen ryker?" }],
        ["Betaler folk mest der mest vann lekker?", "fig-gebyr", "fig-lekkasje", { c: "hh", ask: "prob", by: "str", next: "Hvor mye koster vannet som aldri kommer fram?" }],
        ["Hvor mangler helsefag der behovet vokser mest?", "fig-helsefaglig", "plass", { c: "hl", ask: "valg", by: "#free_reserve", xt: 1, next: "Hvem kan lære opp folk nå, før behovet er der?" }],
      ],
    },
    {
      id: "verdiskaping",
      n: "Verdiskaping",
      t: "Hva lever kommunen av, og hvem skal gjøre jobben?",
      who: "Kommunalpolitikk",
      a: "Se hvor mange som er i arbeid, hvor jobbene er, og hvor det kommer nye foretak. Vi har ikke tall for verdien av det som blir laget i hver kommune.",
      view: "Analyse",
      m: "fig-sysselsatte",
      x: "fig-privat-sektor",
      sort: "I arbeid, 15–74 år",
      cols: [
        "I arbeid, 15–74 år",
        "Arbeidsplasser per 100 i arbeid",
        "Jobber i privat sektor",
        "Nye foretak per 1 000",
        "Uføretrygdede 18–66 år",
        "Netto innflytting per 1 000",
        "18–66 år i 2040",
        "Folketall til 2040",
        "Innbyggere 2026",
        "Fylke eller by",
      ],
      tries: [
        ["Er flere i arbeid der det er privat næring?", "fig-sysselsatte", "fig-privat-sektor", { ask: "na", by: "del" }],
        ["Hvor starter folk nye foretak?", "fig-nye-foretak", "fylke", { ask: "na", by: "str" }],
        ["Hvor reiser mange ut for å jobbe?", "fig-pendling", "fig-arbeidsplasser", { ask: "na", by: "str" }],
        ["Hvor mange er i yrkesaktiv alder framover?", "age-ratio", "tid", { ask: "fram", by: "str", next: "Hvilke oppgaver kan gjøres på en ny måte når det blir færre om dem?" }],
        ["Hvor blir det færre i yrkesaktiv alder?", "dwork", "fig-sysselsatte", { c: "ll", ask: "fram", by: "str", t: 1, next: "Hvem står utenfor arbeid i dag, og hva skal til for at de blir med?" }],
        ["Er de unge med?", "fh-neet", "fig-sysselsatte", { c: "lh", ask: "prob", by: "del" }],
        ["Hvor er det mange uføre og få i arbeid?", "fig-ufore", "fig-sysselsatte", { c: "lh", ask: "prob", by: "str", next: "Hva gjør kommunene under linjen annerledes?" }],
        ["Hvor er det arbeid, men få som flytter inn?", "fig-nettoinnflytting", "fig-arbeidsplasser", { c: "hl", ask: "valg", by: "#dwork", next: "Er det boliger, barnehageplasser eller noe annet som mangler?" }],
      ],
    },
    {
      id: "regler",
      n: "Regler",
      t: "Hvilke regler har kommunen laget selv, og hvilke lover bygger de på?",
      who: "Juss og internkontroll",
      a: "Se hvor mange lokale forskrifter kommunen har etter hver lov, og hvor det kan mangle noe andre har.",
      view: "Analyse",
      m: "local",
      x: "innb",
      sort: "Lokale forskrifter",
      cols: [
        "Lokale forskrifter",
        "Lover bak dem",
        "Etter opplæringslova",
        "Etter smittevernloven",
        "Etter forurensningsloven",
        "Etter kommuneloven",
        "Etter plan- og bygningsloven",
        "Etter brann- og eksplosjonsvernloven",
        "Etter alkoholloven",
        "Tjenester med skjema",
        "Innbyggere 2026",
        "Fylke eller by",
      ],
      tries: [
        ["Har store kommuner flere egne regler?", "local", "innb", { ask: "na", by: "del" }],
        ["Hvor tett er reglene i små kommuner?", "local1000", "str", { ask: "na", by: "del" }],
        ["Hvor mange lover ligger bak?", "lawn", "fylke", { ask: "na", by: "str" }],
        ["Hvordan har antallet vokst?", "local", "tid", { ask: "na", by: "str" }],
        ["Har kommuner som krymper, mange regler å holde ved like?", "local1000", "vekst", { ask: "fram", by: "str", next: "Hvilke regler kan flere kommuner ha felles?" }],
        ["Koster det mer å styre der det er mange egne regler?", "adm", "local1000", { c: "hh", ask: "prob", by: "str" }],
        ["Hvem har mange egne regler og lite spart?", "local1000", "free_reserve", { c: "lh", ask: "valg", by: "str", next: "Hvilke av reglene er det ingen som trenger lenger?" }],
      ],
    },
    {
      id: "klima",
      n: "Klima og beredskap",
      t: "Er kommunen klar for flom, skred og mer nedbør?",
      who: "Kommunalledelse",
      a: "Kommunene med eldst risikoanalyse står øverst. Se den sammen med mer nedbør, havet som stiger, brannvern og ledningsnett.",
      view: "Analyse",
      m: "ros",
      x: "rad",
      sort: "Året for siste risiko- og sårbarhetsanalyse",
      asc: 1,
      cols: [
        "Året for siste risiko- og sårbarhetsanalyse",
        "Økt nedbør over året, mot slutten av århundret",
        "Havet stiger fram mot 2100",
        "Branntilsyn i risikobygg",
        "Brannvern, årsverk per 1 000",
        "Drikkevann som lekker",
        "Avløpsrør fornyet i året",
        "Beredskap og brann, kr per innb.",
        "Sparepenger",
        "Innbyggere 2026",
        "Fylke eller by",
      ],
      act: ["ros"],
      tries: [
        ["Hvor gammel er risikoanalysen?", "ros", "rad", { ask: "na", by: "str" }],
        ["Følger brannvern og branner hverandre?", "fig-bygningsbranner", "fig-brannarsverk", { ask: "na", by: "str" }],
        ["Hvor lekker drikkevannet mest?", "fig-lekkasje", "fylke", { ask: "na", by: "str" }],
        ["Hvor mye stiger havet, og hvor sikkert er det?", "climate-sea-level", "rad", { ask: "fram" }],
        ["Er risikoanalysen ny der det blir mest regn?", "ros", "climate-precipitation", { c: "hl", ask: "fram", by: "str", next: "Er regnet som kommer, med i analysen?" }],
        ["Fornyes rørene der de lekker mest?", "fig-vannror", "fig-lekkasje", { c: "hl", ask: "prob", by: "#free_reserve", next: "I dagens tempo, hvor mange år tar det før alle rør er byttet?" }],
        ["Får bygg med stor brannrisiko tilsyn der det brenner mest?", "fig-branntilsyn", "fig-bygningsbranner", { c: "hl", ask: "prob", by: "str" }],
        ["Hvem har gammel risikoanalyse og lite spart?", "ros", "free_reserve", { c: "ll", ask: "valg", by: "str", next: "Kommunene nederst til venstre har eldst analyse og minst å gå på. Hvem kan hjelpe dem?" }],
      ],
    },
  ],
  tjenester: [
    {
      id: "levere",
      n: "Kommunens tjenester",
      t: "Hva må kommunen levere, og hva styrer det?",
      who: "Kommunalledelse",
      a: "Tabellen viser bare tjenester kommunen gir. De med flest regler bak seg står øverst, med loven, kostnaden og hvem som tar imot en klage.",
      view: "Tusen mennesker",
      kinds: ["Kommune", "Kommune og fylke"],
      sort: "Regler",
      cols: [
        "Område",
        "Regler",
        "Viktigste lov",
        "Klage til",
        "Regler sist endret",
        "Området koster",
        "Kommuner med skjema",
        "Hvem er den for",
        "Tilsyn",
      ],
      act: ["nyttar", "uro"],
    },
    {
      id: "klage",
      n: "Rett og klage",
      t: "Hva har jeg rett på, og hvor klager jeg?",
      who: "Rettigheter og tjenester",
      a: "Søk etter tjenesten. Du ser hvem som gir den, hvem den er for, og hvem du kan klage til.",
      view: "Hvem gjør hva",
      sort: "Område",
      asc: 1,
      cols: ["Område", "Klage til", "Hvem er den for", "Hvem gir den", "Utfører", "Tilsyn", "Viktigste lov", "Hva den gir"],
      act: ["egenklage", "videre"],
    },
    {
      id: "nytt",
      n: "Nye regler",
      t: "Hvilke tjenester får nye regler 1. januar?",
      who: "Juss og internkontroll",
      get a() {
        return "Bare tjenester der minst én regel endres " + NYW() + ". Sjekk tekst, skjema og rutiner for dem dere har ansvar for.";
      },
      view: "Område",
      focus: ["nyttar"],
      get span() {
        return [iso(YA), iso(NY + 30)];
      },
      sort: "Regler",
      cols: ["Område", "Endres 1. januar", "Hvem gir den", "Regler", "Viktigste lov", "Kommuner med skjema", "Utfører", "Departement"],
    },
    {
      id: "kost",
      n: "Bruk og kostnad",
      t: "Hvem bruker tjenestene, og hva koster de?",
      who: "Kommunalpolitikk",
      a: "Bildet viser tusen mennesker, skatten de betaler og tjenestene de bruker. Tabellen viser tjenestene i de dyreste områdene først.",
      view: "Tusen mennesker",
      cf: { "Området koster": { min: 0.01 } },
      sort: "Området koster",
      cols: ["Område", "Regnskapsområde", "Området koster", "Hvem er den for", "Regler", "Hvem gir den", "Kommuner med skjema"],
    },
  ],
  lover: [
    {
      id: "berort",
      n: "Hvem blir berørt",
      t: "Hva og hvem blir berørt hvis en lov endres?",
      who: "Regelutvikling",
      a: "Bare lovene. De med mest under seg står øverst, med forskrifter, tjenester, brukere og kommuner som må følge etter.",
      view: "Rommene",
      kinds: ["Lov"],
      sort: "Står under",
      cols: [
        "Står under",
        "Forskrifter",
        "Veiledere",
        "Tjenester",
        "Skjemaer",
        "Største brukergruppe",
        "Brukere til 2040",
        "Kommuner som bruker den",
        "Mulige plikter for kommuner",
        "Kroner i {Y}",
        "Venter",
        "Departement",
      ],
      act: ["bredt"],
    },
    {
      id: "plikt",
      n: "Kommunens plikter",
      t: "Hva må kommunen gjøre etter loven?",
      who: "Juss og internkontroll",
      a: "Lover og forskrifter der et program eller KI har funnet mulige plikter for kommuner. Listen er ikke komplett, og ingen har kontrollert den. Åpne regelen og les ordene.",
      lists: 1,
      view: "Departement",
      cf: { "Mulige plikter for kommuner": { min: 1 } },
      sort: "Mulige plikter for kommuner",
      cols: [
        "Type",
        "Mulige plikter for kommuner",
        "Tjenester",
        "Kommuner som bruker den",
        "Veiledere",
        "Endringer",
        "Sist endret",
        "Venter",
        "Departement",
      ],
    },
    {
      id: "penger",
      n: "Lov og penger",
      t: "Hvilke lover styrer mest penger?",
      who: "Stortingspolitikk",
      a: "Lovene KI har koblet til poster i statsbudsjettet. Beløpet er postene, ikke det loven koster.",
      view: "Flater",
      cf: { "Kroner i {Y}": { min: 0.001 } },
      kinds: ["Lov"],
      sort: "Kroner i {Y}",
      cols: [
        "Kroner i {Y}",
        "Fra {Y-1}",
        "Største brukergruppe",
        "Brukere til 2040",
        "Tjenester",
        "Forskrifter",
        "Endringer",
        "Departement",
      ],
    },
  ],
  lovendringer: [
    {
      id: "kommer",
      n: "Det som kommer",
      t: "Hva begynner å gjelde 1. januar?",
      who: "Juss og internkontroll",
      get a() {
        return "Vedtatte endringer som begynner å gjelde " + NYW() + ". Finn dem som angår dere, og si fra i tide.";
      },
      view: "Departement",
      kinds: ["Lov", "Forskrift"],
      focus: ["nyttar"],
      get span() {
        return [iso(TODAY), iso(NY + 59)];
      },
      sort: "Dag",
      cols: [
        "Hva skjer",
        "Paragrafer",
        "Hvor mange",
        "Endret av",
        "Departement",
        "Type",
        "Dag",
        "Tjenester",
        "Skjemaer",
        "Største brukergruppe",
        "Kommuner som bruker den",
      ],
      act: ["nyttar"],
    },
    {
      id: "ti",
      get span() {
        return [iso(Y10), iso(TODAY)];
      },
      n: "Siste ti år",
      t: "Hvor ofte endres lovene, og hvem endrer dem?",
      who: "Stortingspolitikk",
      a: "Alle kjente endringer de siste ti årene, og om de kom fra Stortinget, et departement eller EU.",
      view: "Kalender",
      kinds: ["Lov", "Forskrift"],
      sort: "Dag",
      cols: ["Hva skjer", "Type", "Endringen kom fra", "Departement", "Tjenester", "Forskrifter", "Dag"],
    },
    {
      id: "eu",
      n: "Nye EU-regler",
      t: "Hvilke nye EU-regler er ikke nevnt i norske regler?",
      who: "Regelutvikling",
      a: "EU-regler fra {EU} til nå som ingen norsk regel viser til ennå. Noen kan være uten betydning for Norge. Titlene er EUs egne, på engelsk. Noen har også en norsk arbeidstittel som KI har oversatt, og som ikke er validert. Søk med norske eller engelske ord, eller nummeret.",
      view: "Departement",
      kinds: ["Nye EU-regler"],
      sort: "Vedtatt i EU",
      asc: 1,
      cols: ["Vedtatt i EU", "Hva skjer", "Departement"],
      act: ["eu"],
    },
  ],
  skjemaer: [
    {
      id: "tid",
      n: "Mest tid",
      t: "Hvilke skjemaer tar mest tid for bedriftene?",
      who: "Bedriftsledelse",
      a: "Skjemaene som samlet tar flest timer i året, står øverst. Se hvem som krever dem, og hvor ofte de sendes. Her er bare skjemaer fra Oppgaveregisteret. Skjemaer fra kommuner står under Løsninger.",
      view: "Tid",
      sort: "Timer i året",
    },
    {
      id: "papir",
      n: "På papir",
      t: "Hvilke skjemaer kan bare sendes på papir?",
      who: "Skjemaforvaltning",
      a: "Bare skjemaene som ikke kan sendes på nett. Vurder om de kan forenkles, slås sammen eller tas bort. Her er bare skjemaer fra Oppgaveregisteret. Skjemaer fra kommuner står under Løsninger.",
      view: "Fordeling",
      kinds: ["Bare på papir"],
      sort: "Timer i året",
    },
  ],
  departement: [
    {
      id: "penger",
      n: "Penger",
      t: "Hvor går pengene, og hvem får dem?",
      who: "Statlig styring",
      get a() {
        return (
          "De " +
          depN() +
          bY(" departementene med budsjettet for {Y}. Velg ett for å se pengene, reglene og tjenestene det har ansvar for.")
        );
      },
      view: "Penger",
      sort: "Budsjett {Y}",
      cols: [
        "Budsjett {Y}",
        "Endring fra {Y-1}",
        "Til kommunene",
        "Til folk, bedrifter og andre",
        "Egen drift, mill. kr",
        "Årsverk",
        "Tjenester",
        "Største brukergruppe",
        "Brukere til 2040",
      ],
      act: ["vokser"],
    },
    {
      id: "forenkle",
      n: "Forenkling",
      t: "Hvem har mest å forenkle?",
      who: "Statlig styring",
      a: "Departementene med mest regeltekst står øverst. Se også EU-regler som venter, og feil KI har funnet i reglene.",
      view: "Fordeling",
      w: ["Ord i reglene", " ord", "Ord i lovene og forskriftene hvert departement eier."],
      sort: "Ord i reglene",
      cols: ["Ord i reglene", "Lover", "Forskrifter", "Veiledere", "Skjemaer", "EU-regler som venter", "Feil funnet av KI", "Årsverk"],
      act: ["regler"],
    },
    {
      id: "krav",
      n: "Krav til kommunene",
      t: "Hva krever staten av kommunene, og hva følger det penger med?",
      who: "Statlig styring",
      a: "Mulige plikter et program eller KI har funnet i lovene hvert departement eier, ved siden av pengene det sender til kommunene. Ikke kontrollert.",
      lists: 1,
      view: "Fordeling",
      w: [
        "Mulige plikter for kommuner",
        " mulige plikter",
        "Paragrafer der et program eller KI har funnet at en kommune skal gjøre noe. Ikke kontrollert.",
      ],
      sort: "Mulige plikter for kommuner",
      cols: ["Mulige plikter for kommuner", "Til kommunene", "Lover", "Forskrifter", "Veiledere", "Tjenester", "Største brukergruppe"],
    },
  ],
};
const qOf = () => {
    const L = QS[A.id];
    return L ? L.find((q) => q.id === (store.qs || {})[A.id]) || L[0] : null;
  },
  colI = (h) => A.cols.findIndex((c) => c.h === h);
const qSnap = (q) => ({
  desc: !q.asc,
  money: true,
  view: q.view,
  x: q.x,
  m: q.m,
  kinds: q.kinds,
  sort: q.sort,
  cf: q.cf || {},
  focus: q.focus || [],
  ...(q.over ? { over: q.over } : {}),
  ...(q.span ? { from: num(q.span[0]), to: num(q.span[1]) } : {}),
});
/* After the choices are made: the columns of the question, in its order. A name that is not in the data is told to the one who builds the page, and left out. */
const qCols = (q) => {
  if (!q?.cols) return null;
  const I = (A.codes ? [...q.cols.slice(0, 1), "Kommune", ...q.cols.slice(1)] : q.cols)
    .map((h) => {
      const i = colI(h);
      if (i < 0) console.warn("no column", A.id, h);
      return i;
    })
    .filter((i) => i >= 0);
  return I.length ? I : null;
};
function useQ(q) {
  (store.qs ||= {})[A.id] = q.id;
  delete store.s[A.id];
  $("app").classList.remove("arr");
  const at = isAna() && A.id !== "kommune" ? { y: S.y, x: S.x, by: S.by, fig: S.fig } : null;
  open(A.id);
  // One who is in Analyser stays there: the question changes which rows are analysed
  if (at) {
    Object.assign(S, at, { view: A.views.findIndex((v) => v[1] === "ana") });
    rail();
    apply();
  }
  $("rail").scrollTop = 0;
  keep();
}
/* What stands above a question's table. Which lists a count of duties holds is the build's fact, not AI's advice, so it stands after the mark (issue #1264).
   replaceChildren writes null as the word "null", so a part that is not there is left out of the list. */
const abtParts = (now) => [
  el("b", {}, now.who + ". "),
  now.a,
  el("small", { class: "kiw" }, kiWords(now.tries ? "30. desember 2026" : "28. desember 2026")),
  ...(now.lists && dutyLists() ? [el("span", { class: "lists" }, dutyLists())] : []),
  ...(now.too ? [now.too()] : []),
];
function qRail() {
  const L = QS[A.id],
    b = $("qs");
  b.hidden = !L;
  if (!L) return;
  const now = qOf();
  $("ttl").textContent = now.t;
  $("abt").hidden = false;
  // The questions and the advice in them are written by AI, so they say so like everything else it wrote.
  $("abt").replaceChildren(...abtParts(now));
  b.className = "qn" + (L.length % 3 ? "" : " odd") + (L.length % 2 ? " odd" : "");
  b.replaceChildren(
    ...L.map((q) => {
      const [w, k] = QI[A.id]?.[q.id] || [q.n, "check"];
      return el(
        "button",
        { type: "button", "aria-pressed": q === now, "aria-label": q.n, title: q.who + ": " + q.t, onclick: () => useQ(q) },
        ico(k, 16),
        el("span", {}, w),
      );
    }),
  );
}
