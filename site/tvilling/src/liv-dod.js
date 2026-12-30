/* ---- The full prototype for one event: someone dies. The doctor's word that it has happened is the start of everything. The family has one page with the few choices that
   are theirs, and the days that count are watched for them. ---- */
const ARV = "l2019-06-14-21",
  GRV = "l1996-06-07-32",
  DOD0 = {
    day: 2, // days since the death
    who: "gift",
    way: null, // how they settle the estate
    debt: null, // whether the debts are known
    step: false, // children of the one who died, with someone else
    okay: null, // and whether they agree
    kids: 0, // children under 20
    young: false, // the one who is left is under 67
    home: true,
    loan: false,
    far: false,
  },
  DMOM = [
    ["Første dagene", { day: 2 }],
    ["Etter to uker", { day: 14 }],
    ["Etter to måneder", { day: 62 }],
  ],
  /* The days that count: [what, days or null, words for the time, the law, the section, whether it concerns this family, another section].
     Ten working days after the death fall on day 12 to 14, or later when there are public holidays (gravplassloven § 10). */
  dodDays = (s) =>
    [
      [
        "Begravelse eller kremasjon",
        10,
        s.day < 12 ? "Senest 10 virkedager etter dødsfallet" : "Fristen er i disse dager",
        GRV,
        "12",
        s.day < 15,
        "10",
      ],
      ["Urnen i jorden, hvis dere velger kremasjon", null, "Senest 6 måneder etter dødsfallet", GRV, "12", s.day < 183],
      ["Søke om gravferdsstønad og båretransport", null, "Innen 6 måneder", FTRL, "22-13", s.day < 183],
      ["Velge hvordan arven gjøres opp", 60, "60 dager", ARV, s.way === "uskifte" ? "96" : "117", true],
      [
        "De som har penger til gode, må si fra",
        null,
        "6 uker etter kunngjøringen",
        ARV,
        "102",
        (s.way === "selv" || s.way === "uskifte") && s.debt === false,
      ],
    ].filter((d) => d[5]);
function dodRules(s) {
  const pair = s.who !== "barn",
    has = s.dec?.attest === "innvilget" || s.dec?.uskifte === "innvilget";
  return [
    ruleOf(
      "grav",
      "gravferd-og-fri-grav",
      "Kommunen",
      [
        [true, "Den døde bodde i kommunen", GRV, "6"],
        [true, "Du er den nærmeste, og kan sørge for gravferden", GRV, "9"],
      ],
      "Fri grav",
    ),
    ruleOf(
      "stonad",
      "stat-gravferdsstoenad",
      "Nav",
      [
        [true, "Den døde var medlem i folketrygden", FTRL, "7-2"],
        [null, "Formue og forsikring er ikke for høye", FTRL, "7-2"],
      ],
      "Hjelp til å betale begravelsen",
    ),
    ruleOf(
      "baare",
      "stat-stoenad-ved-baaretransport",
      "Nav",
      [[s.far, "Transporten er lengre enn 20 kilometer", FTRL, "7-3"]],
      "Transporten dekkes, minus en egenandel",
    ),
    ruleOf(
      "laan",
      "stat-sletting-av-studielaan-ved-doedsfall",
      "Lånekassen",
      [[s.loan, "Den døde hadde studielån", "l2005-06-03-37", "10"]],
      "Lånet slettes av seg selv",
    ),
    ruleOf(
      "attest",
      "stat-skifteattest-ved-privat-skifte",
      "Tingretten",
      [
        [s.way == null ? null : s.way === "selv", "Dere vil gjøre opp arven selv", ARV, "116"],
        [s.way === "selv" || null, "Minst én av dere tar ansvar for gjelden", ARV, "116"],
        [s.day <= 60 || null, "Dere sier fra innen 60 dager, eller retten gir mer tid", ARV, "117"],
      ],
      "Attesten som lar dere bruke konto og selge ting",
    ),
    ruleOf(
      "proklama",
      "stat-proklama-i-doedsbo",
      "Tingretten",
      [
        s.way === "uskifte"
          ? [true, "Du overtar boet uskiftet", ARV, s.who === "samboer" ? "35" : "20"]
          : [s.way == null ? null : s.way === "selv", "Dere gjør opp arven selv", ARV, "121"],
        [s.debt == null ? null : !s.debt, "Dere vet ikke hvor stor gjelden er", ARV, "121"],
      ],
      "Krav må meldes innen seks uker",
    ),
    ruleOf(
      "uskifte",
      "stat-uskiftet-bo",
      "Tingretten",
      [
        [pair, "Du var gift med den døde, eller samboer med felles barn", ARV, s.who === "samboer" ? "32" : "14"],
        [s.way == null ? null : s.way === "uskifte", "Du vil vente med å dele arven", ARV, "96"],
        ...(s.step ? [[s.okay, "Den dødes barn med andre sier ja", ARV, "15"]] : []),
        [s.day <= 60 || null, "Du sier fra innen 60 dager, eller retten gir mer tid", ARV, "96"],
        [s.way === "uskifte" || null, "Du får ansvar for gjelden til den døde", ARV, s.who === "samboer" ? "35" : "20"],
        [null, "Din egen gjeld gjør det ikke vanskeligere for dem den døde skyldte penger", ARV, "18"],
      ],
      s.who === "samboer" ? "Du beholder bolig, innbo og bil" : "Du beholder felleseiet, og deler senere",
    ),
    ruleOf(
      "retten",
      "stat-offentlig-skifte-av-doedsbo-eller-fellesbo",
      "Tingretten",
      [[s.way == null ? null : s.way === "retten", "En arving ber retten gjøre det", ARV, "127"]],
      "Retten gjør opp arven for dere",
    ),
    ruleOf(
      "skatt",
      "stat-avdoedes-skattemelding-og-skatteoppgjoer",
      "Skatteetaten",
      [
        [
          has || (pair && s.day <= 60) || null,
          pair && !has ? "Du var gift eller samboer, og det er under 60 dager siden" : "Dere har attest eller fullmakt fra retten",
          ARV,
          "92",
        ],
      ],
      "Dere ser skatt, konto og gjeld",
    ),
    ruleOf(
      "bolig",
      "stat-tinglysing-av-arvet-eiendom-eller-borettslagsandel",
      "Kartverket",
      [
        [s.home, "Den døde eide bolig", "l1935-06-07-2", "14"],
        [has || null, "Attesten fra retten er klar", "l1935-06-07-2", "14"],
      ],
      "Boligen får ny eier",
    ),
    ruleOf(
      "barn",
      "stat-barnepensjon",
      "Nav",
      [
        [s.kids > 0, "Den døde hadde barn under 20 år", FTRL, "18-4"],
        [true, "Den døde var medlem i folketrygden de siste fem årene", FTRL, "18-2"],
      ],
      "Pensjon til barnet fyller 20 år",
    ),
    ruleOf(
      "omstill",
      "stat-omstillingsstoenad-til-etterlatte",
      "Nav",
      [
        [pair, "Du var gift med den døde, eller samboer med felles barn", FTRL, "17-4"],
        [s.young, "Du er under 67 år", FTRL, "17-11"],
        [true, "Den døde var medlem i folketrygden de siste fem årene", FTRL, "17-2"],
        [s.who === "gift" && !s.kids ? null : true, "Dere var gift i fem år, eller har barn", FTRL, "17-4"],
      ],
      "Støtte i inntil tre år",
    ),
  ];
}
FULL.dod = {
  s0: DOD0,
  roles: [
    ["fam", "Familien"],
    ["doc", "Legen"],
    ["sak", "Saksbehandleren"],
  ],
  moments: DMOM,
  told: (o) => o.day + " dager siden dødsfallet.",
  keeps: (k, s) => k > 0 || s.sent,
  rules: dodRules,
  sees: {
    Tingretten: ["Hvem som er arvinger", "Hva dere har valgt"],
    Nav: ["Dødsdatoen", "Ektefelle og barn", "Formue og forsikring"],
    Skatteetaten: ["Hvem som gjør opp arven"],
    Kartverket: ["Attesten fra retten", "Hvem som skal eie boligen"],
    Banken: ["Hvem som kan bruke kontoen"],
  },
  secret: "Bare legen ser dødsårsaken.",
  who: "Familien",
  giver: "Legen",
  wait: "Venter på legen",
  yes: "Venter på at familien sier ja",
  unasked: [],
  // What nobody has to judge yet: the family has not chosen, or the court's paper is not there
  waits: (id, s) =>
    (s.way == null && /^(attest|proklama|uskifte|retten)$/.test(id)) ||
    (id === "proklama" && s.debt == null) ||
    (id === "uskifte" && s.step && s.okay == null)
      ? "valg"
      : /^(bolig|skatt)$/.test(id)
        ? "attest"
        : null,
  words: { attest: "Venter på attesten" },
  me: "Når noen dør",
  can: "Det som skal ordnes",
  asks: "Valgene som er deres",
  intro: (s, un) =>
    !s.sent
      ? "Legen melder dødsfallet. Dere trenger ikke gjøre noe."
      : un === 5
        ? "Vi kondolerer. Alle som må vite det, kan få beskjed nå. Dere bestemmer hvem."
        : "Alt under er satt i gang av den ene meldingen. Begravelsen har en frist. Resten kan vente litt.",
  first: (s) =>
    s.sent
      ? [
          el("h4", {}, "Dagene vi passer på"),
          el(
            "ul",
            { class: "sdy" },
            dodDays(s).map(([w, d, t, l, p, , q]) =>
              el(
                "li",
                {},
                el("span", {}, w),
                el("b", {}, d === 60 ? (s.day <= 60 ? nf(60 - s.day) + " dager igjen" : "Fristen er ute. Retten kan gi mer tid") : t),
                q ? el("div", {}, parB({ l, p }), " ", parB({ l, p: q })) : parB({ l, p }),
              ),
            ),
          ),
        ]
      : [],
  ask: (s) =>
    [
      pick(
        "Hvem er du?",
        s.who,
        [
          ["gift", "Ektefelle"],
          ["samboer", "Samboer med felles barn"],
          ["barn", "Voksent barn"],
        ],
        (v, t) => fullSet({ who: v, way: v === "barn" && s.way === "uskifte" ? null : s.way }, "Familien svarte: " + t.toLowerCase() + "."),
      ),
      pick(
        "Hvordan vil dere gjøre opp arven?",
        s.way,
        [
          ["selv", "Vi gjør det selv"],
          ...(s.who === "barn" ? [] : [["uskifte", "Jeg vil vente med å dele"]]),
          ["retten", "Retten gjør det"],
        ],
        (v, t) => fullSet({ way: v }, "Familien valgte: " + t.toLowerCase() + "."),
      ),
      s.way === "selv" || s.way === "uskifte"
        ? pick(
            "Vet dere hvor stor gjelden er?",
            s.debt,
            [
              [true, "Ja"],
              [false, "Nei, vi er usikre"],
            ],
            (v) => fullSet({ debt: v }, "Familien svarte om gjelden."),
          )
        : null,
      s.who !== "barn"
        ? pick(
            "Hadde den døde barn med andre?",
            s.step,
            [
              [false, "Nei"],
              [true, "Ja"],
            ],
            (v) => fullSet({ step: v, okay: null }, "Familien svarte om barn."),
          )
        : null,
      s.step && s.way === "uskifte"
        ? pick(
            "Sier de ja til at du venter?",
            s.okay,
            [
              [true, "Ja"],
              [false, "Nei"],
              [null, "Ikke spurt ennå"],
            ],
            (v) => fullSet({ okay: v }, "Den dødes barn har fått spørsmålet."),
          )
        : null,
      s.who !== "barn"
        ? pick(
            "Hvor gammel er du?",
            s.young,
            [
              [true, "Under 67"],
              [false, "67 eller eldre"],
            ],
            (v) => fullSet({ young: v }, "Alderen er hentet fra Folkeregisteret."),
          )
        : null,
      pick(
        "Barn under 20 år",
        s.kids,
        [
          [0, "Ingen"],
          [1, "Ett"],
          [2, "To eller flere"],
        ],
        (v) => fullSet({ kids: v }, "Barna er hentet fra Folkeregisteret."),
      ),
      pick(
        "Eide den døde bolig?",
        s.home,
        [
          [true, "Ja"],
          [false, "Nei"],
        ],
        (v) => fullSet({ home: v }, "Boligen er hentet fra Kartverket."),
      ),
    ].filter(Boolean),
  doc: [
    "Én melding om dødsfallet",
    "Legen skriver den én gang, til Folkeregisteret. Alt annet starter derfra.",
    "Meldt. Ingen trenger å si det igjen.",
    "meldte dødsfallet.",
  ],
  ticks: () => [
    fullTick("far", "Den døde må fraktes mer enn 20 kilometer hjem", "Stønad til båretransport"),
    fullTick("loan", "Den døde hadde studielån", "Hentes fra Lånekassen, og slettes"),
  ],
  tip: () => [
    el("p", { class: "tip" }, "Er det lite igjen etter den døde, kan retten gi fullmakt uten skifteattest. ", parB({ l: ARV, p: "95" })),
  ],
  gone: (b, i) => [
    ["Skjemaer", nf(b.forms), "1"],
    ["Steder å melde fra", nf(b.co + 1), "0"],
    ["Ganger familien må oppgis", nf(fullAsk(i, "P")), "0"],
    ["Frister å huske selv", nf(dodDays({ ...DOD0, way: "selv", debt: false }).length), "0"],
  ],
  parts: "Meldingen, delt opp",
  needs: () => [
    ["Arveloven åpner alt for digitalt skifte, og for at offentlige og private deler det som trengs. ", parB({ l: ARV, p: "88a" })],
    "En løsning der bank, tingrett, Nav, Skatteetaten og Kartverket er med.",
    "Barnepensjon og gravferdsstønad som starter uten søknad.",
  ],
  how: "KI har laget prototypen og gjort vilkårene i loven om til spørsmål. Den dekker ikke alle unntak. Familien er tenkt, og ingenting blir sendt eller lagret.",
  advice: "Snakk med tingretten før dere velger på ordentlig.",
};
