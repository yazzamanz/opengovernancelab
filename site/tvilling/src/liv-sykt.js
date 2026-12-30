/* ---- The full prototype for one event: a child is seriously ill. One statement from the hospital, one page for the family. ---- */
const FTRL = "l1997-02-28-19",
  HOL = "l2011-06-24-30",
  PBRL = "l1999-07-02-63",
  SYK0 = {
    age: 6,
    care: true, // needs someone there all the time
    two: true, // and two of them
    last: null, // lasting, or of long duration: true, false or not known yet
    learn: false,
    move: false,
    diet: false,
    job: "ansatt",
    alone: false,
    kids: 2,
    other: 0, // hours a week others look after the child
    night: false,
    cost: [],
    heavy: [],
    coord: true,
  },
  /* The moments of a long illness. Each is a new statement from the hospital, and the rest follows. */
  SMOM = [
    ["På sykehuset", { age: 6, care: true, two: true, last: null, learn: false, move: false, diet: false, other: 0, night: false }],
    ["Hjem igjen", { age: 6, care: true, two: false, last: true, learn: true, move: false, diet: true, other: 15, night: false }],
    ["En ny hverdag", { age: 9, care: false, two: false, last: true, learn: false, move: true, diet: true, other: 30, night: false }],
    ["Fyller 18", { age: 18, care: true, two: false, last: true, learn: false, move: true, diet: true, other: 20, night: false }],
  ];
/* What the law's words give for a case. For each service: its conditions, each true, false or null (a person must judge it) with the section it stands in, and what it gives. */
function sykRules(s) {
  const work = s.job === "ansatt" || s.job === "selv" ? true : s.job === "ledig" ? null : false,
    kid = s.age < 18,
    pct = s.night ? 100 : Math.round(100 * (1 - s.other / 37.5)),
    base = s.kids > 2 ? 15 : 10,
    days = (base + (s.last ? 10 : 0)) * (s.alone ? 2 : 1),
    doc = [s.sent || null, "Lege i spesialisthelsetjenesten har skrevet erklæring", FTRL, "9-16"],
    long = [s.last, "Sykdommen er varig eller langvarig"],
    R = ruleOf;
  return [
    R(
      "pleie",
      "stat-pleiepenger-for-sykt-barn",
      "Nav",
      [
        // Section 9-10, third paragraph, lifts the age limit for some, and whether the child is one of them is not asked
        [kid || null, kid ? "Barnet er under 18 år" : "Barnet har fylt 18. Pleiepenger gis likevel «uten hensyn til aldersgrensen på 18 år» til den som har omsorg for «en person med utviklingshemming som har behov for kontinuerlig tilsyn og pleie på grunn av en livstruende eller annen svært alvorlig sykdom eller skade» (tredje ledd)", FTRL, "9-10"],
        [s.care, "Barnet trenger tilsyn og pleie hele tiden", FTRL, "9-10"],
        [work, "Dere har vært i arbeid i minst fire uker", FTRL, "9-2"],
        [pct >= 20, "Andre passer barnet mindre enn 80 prosent av en arbeidsuke", FTRL, "9-11"],
        doc,
      ],
      pct + " % pleiepenger" + (s.two ? ", også for to samtidig" : ""),
    ),
    R(
      "omsorg",
      "stat-omsorgspenger",
      "Nav",
      [
        [s.job === "ansatt" || s.job === "selv", "Dere er i arbeid", FTRL, "9-5"],
        [s.age <= 12 || (!!s.last && s.age <= 18), "Barnet er 12 år eller yngre, eller 18 når sykdommen er langvarig", FTRL, "9-5"],
        ...(s.last ? [[null, "Nav godtar at sykdommen gir klart mer fravær fra jobben", FTRL, "9-6"]] : []),
      ],
      days + " dager i året" + (s.alone ? " når du er alene om omsorgen" : " for hver av dere"),
    ),
    R(
      "oppl",
      "stat-opplaeringspenger",
      "Nav",
      [
        [s.learn, "Dere må lære noe for å kunne ta vare på barnet", FTRL, "9-14"],
        [long[0], long[1], FTRL, "9-14"],
        [work, "Dere har vært i arbeid i minst fire uker", FTRL, "9-2"],
        [s.sent || null, "Legen har skrevet at opplæringen er nødvendig", FTRL, "9-16"],
      ],
      "Lønnen dekkes mens dere er på opplæring",
    ),
    R(
      "hjelp",
      "stat-hjelpestoenad",
      "Nav",
      [
        [long[0], "Sykdommen er varig", FTRL, "6-4"],
        [s.other < 37.5, "Dere gjør pleien selv hjemme", FTRL, "6-4"],
        [null, "Barnet trenger klart mer stell enn friske barn på samme alder", FTRL, "6-4"],
      ],
      "Fast støtte hver måned",
    ),
    R(
      "forh",
      "stat-forhoeyet-hjelpestoenad",
      "Nav",
      [
        [kid, "Barnet er under 18 år", FTRL, "6-5"],
        [long[0], "Sykdommen er varig", FTRL, "6-4"],
        [s.care ? null : false, "Behovet er vesentlig større enn det vanlig hjelpestønad dekker", FTRL, "6-5"],
      ],
      "2, 4 eller 6 ganger vanlig hjelpestønad",
    ),
    R(
      "grunn",
      "stat-grunnstoenad",
      "Nav",
      [
        [long[0], "Sykdommen er varig", FTRL, "6-3"],
        [s.cost.length > 0, "Dere har faste ekstrautgifter til reise, spesialmat eller slitte klær", FTRL, "6-3"],
        ...(s.cost.includes("mat") ? [[s.diet, "Legen har skrevet at barnet må ha spesialmat", FTRL, "6-3"]] : []),
        [null, "Utgiftene er minst like høye som laveste sats", FTRL, "6-3"],
      ],
      "Fast støtte til ekstrautgiftene",
    ),
    R(
      "reise",
      "stat-reisestoette-for-pasientreiser",
      "Pasientreiser",
      [
        [true, "Reisen er til behandling på sykehus", PBRL, "2-6"],
        [true, "Kravet kommer innen seks måneder", "f2015-06-25-793", "25"],
      ],
      "Reisen dekkes for barnet og for den som er med",
    ),
    R(
      "koord",
      "individuell-plan-og-koordinator",
      "Kommunen",
      // Only the child's own coordinator ends at 18. The plan and a coordinator have no limit of age.
      kid
        ? [
            [s.last, "Familien trenger flere tjenester over lang tid", HOL, "7-2a"],
            [s.coord, "Dere ønsker det", HOL, "7-2a"],
          ]
        : [
            [s.last, "Barnet trenger flere tjenester over lang tid", HOL, "7-1"],
            [s.coord, "Dere ønsker det", HOL, "7-2"],
          ],
      kid ? "Én barnekoordinator og én plan" : "Én koordinator og én plan. Barnekoordinatoren gjelder til 18 år",
    ),
    R(
      "avlast",
      "stoette-til-paaroerende",
      "Kommunen",
      [
        [s.heavy.includes("avlast"), "Dere har sagt at dere trenger avlastning", HOL, "3-6"],
        [null, "Omsorgen er særlig tung", HOL, "3-6"],
      ],
      "Avlastning uten egenandel",
    ),
    R(
      "utstyr",
      "korttidsutlaan-av-hjelpemidler",
      "Kommunen",
      [
        [s.heavy.includes("utstyr"), "Dere har sagt at dere mangler utstyr", "f2011-12-16-1256", "9"],
        [null, "Hjelpemidlet løser det barnet trenger", "f2011-12-16-1256", "9"],
      ],
      "Hjelpemidler hjem",
    ),
    R(
      "bil",
      "stat-stoenad-til-bil-og-spesialutstyr",
      "Nav",
      [
        [s.move, "Barnet har varige vansker med å forflytte seg", "f2003-03-07-290", "3"],
        [long[0], "Sykdommen er varig", "f2003-03-07-290", "3"],
        [null, "Behovet kan ikke dekkes på en annen måte", "f2003-03-07-290", "3"],
      ],
      "Støtte til bil eller ombygging",
    ),
    R(
      "sosken",
      "barn-som-paaroerende",
      "Sykehuset",
      [[s.kids > 1, "Barnet har søsken under 18 år", "l1999-07-02-64", "10a"]],
      "Noen snakker med søsknene",
    ),
  ];
}
FULL.syktbarn = {
  s0: SYK0,
  roles: [
    ["fam", "Familien"],
    ["doc", "Sykehuset"],
    ["sak", "Saksbehandleren"],
  ],
  moments: SMOM,
  told: (o) => "barnet er " + o.age + " år.",
  keeps: (k, s) => k > 0 && s.sent,
  rules: sykRules,
  // Who sees what. Nobody but the hospital sees the diagnosis.
  sees: {
    Nav: ["Tilsyn hele tiden", "Hvor lenge det varer", "Hvor mye andre passer barnet", "Lønn og jobb"],
    Kommunen: ["Hjelp barnet trenger hjemme", "Hvor lenge det varer", "Søsken i familien"],
    Pasientreiser: ["Hvilken dag timen er", "At en voksen må være med"],
    Arbeidsgiveren: ["Hvilke dager du er borte"],
  },
  secret: "Bare sykehuset ser diagnosen.",
  who: "Familien",
  giver: "Sykehuset",
  wait: "Venter på sykehuset",
  yes: "Venter på at familien sier ja",
  unasked: ["Pasientreiser"],
  me: "Planen for barnet",
  can: "Det dere kan få",
  asks: "Det bare dere vet",
  intro: (s, un) =>
    !s.sent
      ? "Sykehuset skriver erklæringen. Dere trenger ikke gjøre noe nå."
      : un === 4
        ? "Erklæringen er klar. Si ja til å dele den, så slipper dere å fortelle det igjen."
        : "Alt under bygger på det sykehuset skrev og det dere har svart. Dere trenger ikke søke.",
  ask: (s) => [
    pick(
      "Jobben din",
      s.job,
      [
        ["ansatt", "Ansatt"],
        ["selv", "Selvstendig eller frilans"],
        ["ledig", "Arbeidsledig"],
        ["ute", "Ikke i jobb"],
      ],
      (v, t) => fullSet({ job: v }, "Familien svarte: " + t.toLowerCase() + "."),
    ),
    pick(
      "Hvor mange er dere om omsorgen?",
      s.alone,
      [
        [false, "To"],
        [true, "Jeg er alene"],
      ],
      (v, t) => fullSet({ alone: v }, "Familien svarte: " + t.toLowerCase() + "."),
    ),
    pick(
      "Barn hjemme",
      s.kids,
      [
        [1, "Ett"],
        [2, "To"],
        [3, "Tre eller flere"],
      ],
      (v) => fullSet({ kids: v }, "Familien svarte hvor mange barn de har."),
    ),
    pick(
      "Ekstra utgifter",
      s.cost,
      [
        ["reise", "Reise"],
        ["mat", "Spesialmat"],
        ["slit", "Slitte klær"],
      ],
      (v) => fullSet({ cost: flip(s.cost, v) }, "Familien svarte om utgifter."),
    ),
    pick(
      "Hva er tyngst nå?",
      s.heavy,
      [
        ["avlast", "Vi får ikke hvilt"],
        ["utstyr", "Vi mangler utstyr"],
      ],
      (v) => fullSet({ heavy: flip(s.heavy, v) }, "Familien sa hva som er tyngst."),
    ),
    pick(
      "Vil dere ha én fast kontakt?",
      s.coord,
      [
        [true, "Ja"],
        [false, "Nei takk"],
      ],
      (v) => fullSet({ coord: v }, "Familien svarte om barnekoordinator."),
    ),
  ],
  doc: [
    "Én erklæring, brukt av alle",
    "Legen skriver den én gang. Hvert kryss svarer på et vilkår i loven.",
    "Sendt. Ingen trenger å be om den igjen.",
    "sendte én erklæring.",
  ],
  ticks: (s) => [
    fullTick("care", "Barnet trenger tilsyn og pleie hele tiden", "Pleiepenger"),
    fullTick("two", "Det trengs to voksne samtidig", "Pleiepenger til to"),
    pick(
      "Er sykdommen varig eller langvarig?",
      s.last,
      [
        [true, "Ja"],
        [false, "Nei"],
        [null, "Vet ikke ennå"],
      ],
      (v) => fullSet({ last: v, sent: false }, "Sykehuset endret erklæringen."),
    ),
    fullTick("learn", "Foreldrene må lære å stelle barnet", "Opplæringspenger"),
    fullTick("diet", "Barnet må ha spesialmat", "Grunnstønad"),
    fullTick("move", "Barnet har vansker med å forflytte seg", "Bil og utstyr"),
    el(
      "label",
      { class: "srg" },
      el("b", {}, "Andre passer barnet, timer i uken"),
      el("input", {
        type: "range",
        min: "0",
        max: "37",
        value: String(s.other),
        onchange: (e) => fullSet({ other: +e.target.value }, "Timene med annet tilsyn er endret."),
        oninput: (e) => (e.target.nextSibling.textContent = e.target.value),
      }),
      el("output", {}, nf(s.other)),
    ),
    fullTick("night", "Barnet må passes om natten, så den voksne ikke kan jobbe", "Pleiepengene blir ikke satt ned"),
  ],
  tip: (R, s) =>
    R.some((r) => r.id === "hjelp" && r.fit !== "nei") && s.heavy.includes("avlast")
      ? [el("p", { class: "tip" }, "Hjelpestønad kommer før omsorgsstønad fra kommunen. ", parB({ l: FTRL, p: "6-4" }))]
      : [],
  gone: (b, i) => [
    ["Skjemaer", nf(b.forms), "0"],
    ["Ganger helsen må forklares", nf(fullAsk(i, "H")), "1"],
    ["Oppgis på nytt", nf(b.again), "0"],
    ["Kontakter for familien", nf(b.co + 1), "1"],
  ],
  parts: "Erklæringen, delt opp",
  needs: () => ["En regel som lar sykehus, Nav og kommune dele når familien sier ja.", "Én felles erklæring som alle godtar."],
  how: "KI har laget prototypen og gjort vilkårene i loven om til spørsmål. Den dekker ikke alle unntak. Barnet er tenkt, og ingenting blir sendt eller lagret. Loven må tillate at de deler.",
};
