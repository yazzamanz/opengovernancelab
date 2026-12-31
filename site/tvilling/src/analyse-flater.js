/* ---- Analyser on the other work surfaces. Kommune has figures by year for each kommune; the other surfaces have rows: laws, changes, forms, demands. So what stands on the vertical
   axis is how many rows there are, or a number they have, and the horizontal axis divides the rows by what the surface is about. ANAF says for each surface which choices make sense;
   a surface that is not here has no Analyser. The report around the figure is the same as under Kommune (analyse.js). ---- */
/* y: [the column, how it is put together: "sum" where the parts make a whole, "med" (the middle one) where they do not, what it is called, its unit, what it is divided by]
   x: [the column, how it is read: a word, "year" or "month" of a day, or "yr" for a number that is a year; what it is called; the column whose size gives the order]
   try: [the question, y, x, {by: the colours, kinds: what the surface is narrowed to (null: all), span: the period}] */
const LAWSRC = ["Lovdata", "https://lovdata.no/"],
  FORMSRC = ["Oppgaveregisteret", "https://data.brreg.no/oppgaveregisteret/"],
  LAST10 = () => [num(+iso(Y10).slice(0, 4) + 1 + "-01-01"), TODAY], // whole years, and this one so far,
  ANAF = {
    lover: {
      one: "lov eller forskrift",
      many: "lover og forskrifter",
      y: [
        ["Ord", "med", "Lengde i ord"],
        ["Ord", "sum", "Ord til sammen"],
        ["Venter", "sum", "Paragrafer som er vedtatt, men ikke gjelder ennå"],
        ["Forskrifter", "sum", "Forskrifter som bygger på dem"],
        ["Veiledere", "sum", "Veiledere som hører til"],
        ["Tjenester", "sum", "Tjenester de styrer"],
        ["Skjemaer", "sum", "Skjemaer som bygger på dem"],
        ["Mulige plikter for kommuner", "sum"],
        ["EU-regler den viser til", "sum", "EU-regler de viser til"],
        ["Kommuner som bruker den", "med", "Kommuner med lokale regler etter dem"],
      ],
      x: [["Departement"], ["Type"], ["Sist endret", "year", "Året de sist ble endret"]],
      by: ["Type", "Departement"],
      try: [
        ["Hvilke departementer har flest regler?", "n", "Departement", { by: "Type", kinds: null }],
        ["Når ble reglene sist endret?", "n", "Sist endret", { by: "Type", kinds: null }],
        ["Har lange lover flere forskrifter?", "Forskrifter", "Ord", { kinds: ["Lov"] }],
        ["Hvem gir kommunene flest mulige plikter?", "Mulige plikter for kommuner", "Departement", { by: "Type", kinds: null }],
        ["Hvilke lover viser mest til EU?", "EU-regler den viser til", "rad", { kinds: ["Lov"] }],
      ],
      src: [LAWSRC],
    },
    lovendringer: {
      one: "endring",
      many: "endringer",
      y: [],
      x: [
        ["Dag", "year", "År"],
        ["Dag", "month", "Måned i året"],
        ["Departement"],
        ["Endringen kom fra", "", "Hvem endringen kom fra"],
        ["Hva skjer"],
        ["Type"],
      ],
      by: ["Endringen kom fra", "Type", "Departement"],
      try: [
        ["Endres reglene oftere enn før?", "n", "Dag", { by: "Endringen kom fra", kinds: ["Lov", "Forskrift"], span: LAST10 }],
        ["Hvem endrer mest?", "n", "Departement", { by: "Type", kinds: ["Lov", "Forskrift"], span: LAST10 }],
        ["Når på året begynner endringene å gjelde?", "n", "Dag:month", { kinds: ["Lov", "Forskrift"], span: LAST10 }],
        ["Hva kommer framover?", "n", "Departement", { by: "Type", kinds: ["Lov", "Forskrift"], span: () => [TODAY, A.max] }],
      ],
      src: [["Norsk Lovtidend", "https://lovdata.no/register/lovtidend"], ["EUR-Lex", "https://eur-lex.europa.eu/"], ["Stortinget", "https://data.stortinget.no/"]],
      time: 1,
    },
    feil: {
      one: "mulig feil",
      many: "mulige feil",
      y: [["Bygger på regelen", "med", "Hvor mange som bygger på regelen"]],
      x: [["Departement"], ["Slags feil", "", "Type feil"], ["Har ny tekst", "", "Har forslag til ny tekst"]],
      by: ["Slags feil", "Har ny tekst"],
      try: [
        ["Hvor er det flest mulige feil?", "n", "Departement", { by: "Slags feil", kinds: null }],
        ["Hva slags feil er det?", "n", "Slags feil", { kinds: null }],
        ["Hvilke mulige feil kan ramme mest?", "Bygger på regelen", "rad", { kinds: null }],
      ],
      src: [LAWSRC],
    },
    tjenester: {
      one: "tjeneste",
      many: "tjenester",
      y: [["Kommuner med skjema", "med", "Kommuner der vi har funnet et skjema"], ["Regler", "med", "Regler bak tjenesten"]],
      x: [
        ["Område"],
        ["Hvem gir den", "", "Hvem som gir tjenesten"],
        ["Departement"],
        ["Utfører", "", "Hvem som utfører den"],
        ["Klage til", "", "Hvem du klager til"],
        ["Tilsyn", "", "Hvem som fører tilsyn"],
        ["Regler sist endret", "year", "Året reglene sist ble endret"],
      ],
      by: ["Hvem gir den", "Klage til"],
      try: [
        ["Hvem gir tjenestene?", "n", "Hvem gir den", { kinds: null }],
        ["Hvilke områder har flest tjenester?", "n", "Område", { by: "Hvem gir den", kinds: null }],
        ["Hvor går klagen?", "n", "Klage til", { by: "Hvem gir den", kinds: null }],
        ["Hvilke tjenester har flest kommuner skjema for?", "Kommuner med skjema", "rad", { kinds: null }],
      ],
      src: [LAWSRC],
    },
    skjemaer: {
      one: "skjema",
      many: "skjemaer",
      y: [["Timer i året", "sum", "", "timer"], ["Innsendinger i året", "sum"], ["Minutter på nett", "med", "Tid per skjema på nett", "minutter"]],
      x: [["Eier", "", "Hvem som krever skjemaet"], ["Sendes inn", "", "Nett eller papir"], ["Godkjent", "year", "Året det ble godkjent"]],
      by: ["Sendes inn"],
      try: [
        ["Hvem bruker mest av bedriftenes tid?", "Timer i året", "Eier", { by: "Sendes inn", kinds: null }],
        ["Hvilke skjemaer tar mest tid?", "Timer i året", "rad", { kinds: null }],
        ["Er det tiden per skjema eller antallet som teller?", "Minutter på nett", "Innsendinger i året", { kinds: null }],
        ["Hvor mye går fortsatt på papir?", "n", "Sendes inn", { kinds: null }],
        ["Hvor gamle er skjemaene?", "n", "Godkjent", { by: "Sendes inn", kinds: null }],
      ],
      src: [FORMSRC],
    },
    losninger: {
      one: "løsning",
      many: "løsninger",
      y: [["Kommuner", "med", "Kommuner som har oppgitt at de bruker den"]],
      x: [["Type løsning"], ["Status"], ["Hvem står bak", "", "Hvem som står bak"], ["Område", "", "Tjenesteområde"]],
      by: ["Type løsning", "Status"],
      try: [
        ["Hva slags løsninger finnes?", "n", "Type løsning", { by: "Status", kinds: null }],
        ["Hvem har laget flest?", "n", "Hvem står bak", { by: "Type løsning", kinds: null }],
        ["Hva er ferdig, og hva er prøvd ut?", "n", "Status", { by: "Type løsning", kinds: null }],
        ["Hvilke systemer brukes av flest?", "Kommuner", "rad", { kinds: null }],
      ],
      src: [FORMSRC, ["Altinn", "https://platform.altinn.no/resourceregistry/api/v1/resource/resourcelist"], ["Felles datakatalog", "https://data.norge.no/"]],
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
        ["Årsverk", "sum"],
        ["Lover", "sum"],
        ["Forskrifter", "sum"],
        ["Ord i reglene", "sum"],
        ["Tjenester", "sum"],
        ["Skjemaer", "sum"],
        ["Veiledere", "sum"],
        ["Mulige plikter for kommuner", "sum"],
        ["EU-regler som venter", "sum"],
        ["Feil funnet av KI", "sum", "Mulige feil funnet av KI"],
      ],
      x: [],
      by: [],
      try: [
        ["Hvem styrer mest penger?", "Budsjett {Y}", "rad"],
        ["Hvilke budsjetter vokser mest?", "Endring fra {Y-1}", "rad"],
        ["Får kommunene penger der de får plikter?", "Til kommunene", "Mulige plikter for kommuner"],
        ["Har de med mest regler flest ansatte?", "Årsverk", "Ord i reglene"],
        ["Hvem har flest EU-regler som venter?", "EU-regler som venter", "rad"],
      ],
      src: [["Stortinget", "https://www.stortinget.no/no/Saker-og-publikasjoner/"], ["SSB tabell 12623", "https://www.ssb.no/statbank/table/12623"], LAWSRC],
    },
    krav: {
      one: "krav",
      many: "krav",
      y: [["Minutter per rapport", "med", "Tid per rapport", "minutter"], ["Ganger i året", "med", "Rapporter i året"]],
      x: [
        ["Område"],
        ["Penger", "", "Hva staten sier om pengene"],
        ["Inn eller ut", "", "Endringen i kravet"],
        ["Arbeid", "", "Hvor mye arbeid det gir"],
        ["Hva slags arbeid", "", "Type arbeid"],
        ["Vedtatt", "", "Året det ble vedtatt", 1],
        ["Type"],
        ["Hvor fast er kravet?", "", "Hvor fast kravet er"],
        ["Hvem ber om det", "", "Hvem som ber om det"],
      ],
      by: ["Inn eller ut", "Penger", "Arbeid", "Type"],
      try: [
        ["Følger det penger med de nye kravene?", "n", "Penger", { by: "Inn eller ut", kinds: ["Endret krav"] }],
        ["Hvilke områder får flest nye krav?", "n", "Område", { by: "Inn eller ut", kinds: ["Endret krav"] }],
        ["Hva slags arbeid gir de nye kravene?", "n", "Hva slags arbeid", { by: "Arbeid", kinds: ["Endret krav"] }],
        ["Hvor står kravene?", "n", "Type", { kinds: null }],
        ["Går rundskrivene lenger enn loven?", "n", "Hvor fast er kravet?", { kinds: ["Krav i rundskriv"] }],
      ],
      src: [LAWSRC, ["regjeringen.no", "https://www.regjeringen.no/"]],
    },
    forenkling: {
      one: "mulig forenkling",
      many: "mulige forenklinger",
      y: [["Timer i året", "sum", "Timer skjemaene tar i året", "timer"], ["Regler som viser hit", "med", "Regler som viser til den"]],
      x: [["Departement"], ["Hva kan gjøres", "", "Hva som kan gjøres"], ["Tegnet", "", "Tegnet programmet fant"], ["Sist endret", "yr", "Året regelen sist ble endret"]],
      by: ["Hva kan gjøres"],
      try: [
        ["Hvor er det mest å forenkle?", "n", "Departement", { by: "Hva kan gjøres", kinds: null }],
        ["Hvilke tegn går igjen?", "n", "Tegnet", { by: "Hva kan gjøres", kinds: null }],
        ["Hvilke skjemaer tar mest tid?", "Timer i året", "rad", { kinds: null }],
        ["Hvilke regler henger sammen med mange andre?", "Regler som viser hit", "rad", { kinds: null }],
      ],
      src: [LAWSRC, FORMSRC],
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
        ["I året, siste tall", "med", "Hvor mange det gjelder i året"],
        ["Timer i året", "sum", "Timer det tar for alle i året", "timer"],
        ["Om 30 år", "med", "Endring i hvor mange det gjelder om 30 år", "%"],
        ["Lite fornøyd med livet", "med", "Andel som er lite fornøyd med livet", "%"],
      ],
      x: [["Livsfase", "", "Livsfase", "Alder"], ["Tema"]],
      by: ["Livsfase", "Tema"],
      try: [
        ["Hva krever mest av den enkelte?", "Byrde for én", "rad"],
        ["Er det mange som må gjennom det tyngste?", "Byrde for én", "I året, siste tall"],
        ["Når i livet er det tyngst?", "Byrde for én", "Livsfase"],
        ["Hva tar mest tid til sammen?", "Timer i året", "rad"],
        ["Hva blir det mer og mindre av?", "Om 30 år", "rad"],
      ],
      src: [["SSB", "https://www.ssb.no/statbank"], ["Digdir", "https://www.digdir.no/handlingsplanen/prioriterte-livshendelser/2594"]],
    },
    administrasjon: {
      one: "yrke",
      many: "yrker",
      count: 0,
      y: [
        ["Milliarder kroner", "sum", "Lønnskostnad", "mrd. kr"],
        ["Årsverk", "sum"],
        ["Kroner per årsverk", "med", "Lønnskostnad per årsverk", "kr"],
        ["I staten, milliarder", "sum", "Lønnskostnad i staten", "mrd. kr"],
        ["I kommuner og fylker, milliarder", "sum", "Lønnskostnad i kommuner og fylker", "mrd. kr"],
      ],
      x: [["Gruppe", "", "Type arbeid"]],
      by: ["Gruppe"],
      try: [
        ["Hva slags arbeid koster mest?", "Milliarder kroner", "Gruppe"],
        ["Hvilke yrker er størst?", "Årsverk", "rad", { by: "Gruppe" }],
        ["Hvor er lønnen høyest?", "Kroner per årsverk", "Gruppe"],
        ["Har staten og kommunene de samme yrkene?", "I staten, milliarder", "I kommuner og fylker, milliarder"],
      ],
      src: [["SSB tabell 11418", "https://www.ssb.no/statbank/table/11418"], ["SSB tabell 09174", "https://www.ssb.no/statbank/table/09174"]],
    },
    forbedring: {
      one: "forbedring",
      many: "forbedringer",
      y: [["Antall i året", "med", "Hvor mange det gjelder i året"], ["Steg i året", "sum", "Steg de må gjennom til sammen i året"], ["Feil", "sum", "Mulige feil i reglene"]],
      x: [["Departementer", "", "Departement"], ["Type"], ["Modenhet", "", "Hvor langt den er kommet"]],
      by: ["Type", "Modenhet"],
      try: [
        ["Hvor langt er forslagene kommet?", "n", "Modenhet", { by: "Type", kinds: null }],
        ["Hvilke departementer har flest?", "n", "Departementer", { by: "Type", kinds: null }],
        ["Hvilke gjelder flest folk?", "Antall i året", "rad", { kinds: null }],
        ["Hvor er det flest steg i dag?", "Steg i året", "rad", { kinds: null }],
      ],
      src: [LAWSRC, ["SSB", "https://www.ssb.no/statbank"]],
    },
  },
  /* The page of one ministry: its budget, rules, services and forms */
  ANAFDEP = {
    one: "rad",
    many: "rader",
    y: [["Kroner i {Y}", "sum", "Penger i budsjettet for {Y}", "mrd. kr", 1e9], ["Endring fra {Y-1}", "med", "Endring i budsjettet fra {Y-1}", "%"], ["Står under", "sum", "Dokumenter som hører til"]],
    x: [["Type"], ["Sist endret", "year", "Året reglene sist ble endret"]],
    by: ["Type"],
    try: [
      ["Hva går pengene til?", "Kroner i {Y}", "rad", { kinds: null }],
      ["Hvilke poster endrer seg mest?", "Endring fra {Y-1}", "rad", { kinds: null }],
      ["Hva har departementet ansvar for?", "n", "Type", { kinds: null }],
      ["Når ble reglene sist endret?", "n", "Sist endret", { by: "Type", kinds: null }],
    ],
    src: [["Stortinget", "https://www.stortinget.no/no/Saker-og-publikasjoner/"], LAWSRC],
  },
  ANAMON = ["januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember"],
  FHUE = ["law", "form", "guide", "reg", "svc"],
  fOf2 = () => ANAF[A.id] || (A.dept && !A.sak ? ANAFDEP : null),
  rowN = (r) => asShown(r.name),
  noV = (v) => v == null || v === "" || v === "–" || (typeof v === "number" && !Number.isFinite(v)),
  colH = (h) => A.cols.find((c) => c.h === bY(h));
/* The picture is put among the others of the surface the first time it is opened, last, so that a view somebody has saved still means the same */
function anaView() {
  if (fOf2() && !A.views.some((v) => v[1] === "ana")) A.views = [...A.views, ["Analyse", "ana", ""]];
}
/* What a surface can put on its axes: only the columns that are in this build and hold something */
function fAxes() {
  if (fAxes.A === A && fAxes.n === A.rows.length) return fAxes.r;
  const F = fOf2(),
    has = (c) => c && A.rows.some((r) => !noV(c.v(r))),
    Y = [
      ...(F.count === 0 ? [] : [{ id: "n", name: "Antall " + asShown(F.many), how: "n", unit: "", val: () => 1 }]),
      ...F.y
        .map(([h, how, name, unit, k], i, L) => {
          const c = colH(h);
          return has(c) ? { id: h + (L.findIndex((z) => z[0] === h) < i ? ":" + how : ""), h, how, name: asShown(bY(name || h)), unit: asShown(unit || ""), tip: c.tip, val: (r) => ((v) => (noV(v) ? null : k ? v / k : v))(c.v(r)) } : null;
        })
        .filter(Boolean),
    ],
    X = F.x
      .map(([h, as, name, ord], i, L) => {
        const c = colH(h);
        if (!has(c)) return null;
        const w = (v) => (noV(v) ? null : as === "month" ? +iso(v).slice(5, 7) - 1 : as === "year" ? +iso(v).slice(0, 4) : as === "yr" ? v : String(v));
        return { id: h + (L.findIndex((z) => z[0] === h) < i ? ":" + as : ""), h, as: as === "yr" ? "year" : as || "", name: asShown(name || h), ord, tip: c.tip, val: (r) => w(c.v(r)) };
      })
      .filter(Boolean);
  [fAxes.A, fAxes.n] = [A, A.rows.length];
  return (fAxes.r = { F, Y, X });
}
/* The colours of the parts. They are given out over all the rows, so that a part keeps its colour when the selection changes; what is left over is one grey part. */
function fHues(by) {
  const N = new Map(),
    kc = new Map();
  for (const r of A.rows) {
    const v = by.val(r);
    if (v == null) continue;
    N.set(v, (N.get(v) || 0) + 1);
    if (by.h === "Type" && A.kinds[r.kind]?.[0] === v) kc.set(v, A.kinds[r.kind][1]);
  }
  const L = [...N].sort((a, b) => b[1] - a[1]).map((x) => x[0]),
    own = kc.size === L.length && new Set(kc.values()).size === L.length && L.length <= 5,
    top = L.length <= 6 ? L : L.slice(0, 5);
  return { L: top, rest: L.length > top.length, col: new Map(top.map((v, i) => [v, own ? kc.get(v) : FHUE[i] || "mute"])) };
}
/* What is on the axes now, and the rows put together. It is worked out once for each selection. */
function fNow() {
  const k = [A.id, S.y, S.x, S.by, S.fig, S.t, S.from].join("|");
  if (fNow.vis === vis && fNow.k === k && fNow.sel === sel) return fNow.n;
  const { F, Y: YL, X: XL } = fAxes(),
    t0 = F.try[0],
    y = YL.find((c) => c.id === S.y) || YL.find((c) => c.id === t0[1]) || YL[0],
    nums = YL.filter((c) => c.how !== "n" && c.h !== y.h),
    xs = [...XL.map((c) => c.id), ...(y.how === "n" ? [] : ["rad", ...nums.map((c) => c.id)])],
    xid = xs.includes(S.x) ? S.x : xs.includes(t0[2]) ? t0[2] : xs[0],
    cat = XL.find((c) => c.id === xid),
    xm = cat ? null : nums.find((c) => c.id === xid),
    x = cat ? (cat.as === "year" ? "tid" : cat.as === "month" ? "maned" : "cat") : xm ? "tall" : "rad",
    byL = x === "tall" ? [] : F.by.map((h) => XL.find((c) => c.h === h && !c.as)).filter((c) => c && c !== cat),
    canBy = y.how !== "med" && x !== "rad",
    by = canBy ? byL.find((c) => c.id === (S.y ? S.by : t0[3]?.by)) || null : null,
    R = vis,
    hi = [...new Set([sel, ...R.filter((r) => checked.has(r.id))])].filter((r) => r && R.includes(r)).slice(0, 8),
    n = { fl: 1, F, YL, XL, nums, ym: y, xm, x, cat, by, byL: canBy ? byL : [], R, hi, y: iso(S.t).slice(0, 4), all: A.rows.length, own: null };
  n.has = R.filter((r) => y.val(r) != null && (!cat || cat.val(r) != null) && (!xm || xm.val(r) != null));
  if (by) n.hue = fHues(by);
  if (cat) n.G = fGroups(n);
  n.sum = y.how === "med" ? null : add(n.has.map(y.val));
  n.figs = fFigs({ x, how: y.how, by: !!by, g: n.G?.length || 0, neg: y.how !== "n" && n.has.some((r) => y.val(r) < 0), n: n.has.length });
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
    (m.get(k) || m.set(k, []).get(k)).push(r);
  }
  const of = (k, R) => {
    const V = R.map(y.val),
      g2 = { k, name: cat.as === "month" ? ANAMON[k] : asShown(String(k)), R, n: R.length, v: y.how === "med" ? midOf(V).q2 : add(V), m: y.how === "med" ? midOf(V) : null };
    if (by) {
      g2.p = new Map([...hue.L.map((l) => [l, 0]), ["", 0]]);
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
    at = (g2) => (o ? add(g2.R.map((r) => +o.v(r) || 0)) / g2.n : 0);
  return cat.ord ? L.sort((a, b) => (o ? at(a) - at(b) : String(a.k).localeCompare(String(b.k), "nb"))) : L.sort((a, b) => b.v - a.v || b.n - a.n);
}
const fv = (v, c) => (v == null ? "ikke tall" : nf(v, c.how === "n" || Math.abs(v) >= 100 ? 0 : v % 1 ? (Math.abs(v) < 1 ? 2 : 1) : 0) + (c.unit === "%" ? " %" : c.unit ? " " + c.unit : "")),
  fU = (c) => c.name + (c.unit ? " (" + c.unit + ")" : ""),
  fCount = (k, F) => nf(k) + " " + asShown(k === 1 ? F.one : F.many),
  /* What the surface is narrowed to at left, in words */
  fKinds = () => (S.kinds.size && S.kinds.size < A.kinds.length ? [...S.kinds].sort((a, b) => a - b).map((i) => A.kinds[i][0]) : []),
  fTitle = (n) =>
    n.x === "tall"
      ? n.ym.name + " mot " + lower1(n.xm.name)
      : n.x === "rad"
        ? n.ym.name + ", rangert"
        : n.ym.name + " etter " + lower1(n.cat.name) + (n.by ? " og " + lower1(n.by.name) : ""),
  fSub = (n) =>
    (n.R.length < n.all ? nf(n.R.length) + " av " + fCount(n.all, n.F) : fCount(n.all, n.F)) +
    (fKinds().length ? ". Valgt: " + listW(fKinds().map(asShown).map(lower1)) : "") +
    (n.F.time ? ". Fra " + say(S.from) + " til " + say(S.t) : "") +
    ".",
  fWords2 = (n) =>
    [
      "Y-aksen: " + n.ym.name,
      "X-aksen: " + (n.xm || n.cat || { name: "Rangert" }).name,
      n.by ? "Fargene: " + n.by.name : null,
      "Utvalg: " + fSub(n).slice(0, -1),
      ...filterW().map((w) => "Filter: " + w),
    ].filter(Boolean);
/* What a link or the last visit asks for, looked up again when the axes are read (fNow), so here it is only words */
function fRecall(s, k) {
  for (const f of ["y", "x", "by"]) if (typeof k[f] === "string") s[f] = k[f].slice(0, 80);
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
  $("anab").focus();
}
/* ---- The axes, in the left bar ---- */
function fRail() {
  const n = fNow(),
    opt = (L, now) => L.map((c) => el("option", { value: c.id, selected: c.id === now ? "" : null }, c.name)),
    set = (o) => {
      Object.assign(S, o, { fig: "" });
      ANA.key = "";
      rail();
      apply();
    },
    pick = (id, label, kids, f) =>
      el("div", { class: "axis" }, el("label", { class: "lab", for: id }, label), el("select", { class: "f", id, onkeydown: askFirst, onchange: (e) => f(e.target.value) }, kids)),
    xNow = n.xm?.id || n.cat?.id || "rad";
  return [
    pick("mea", "Y-aksen: hva vil du måle?", opt(n.YL, n.ym.id), (v) => set({ y: v })),
    pick(
      "xax",
      "X-aksen: sett det opp mot",
      [
        n.XL.length ? el("optgroup", { label: "Del opp etter" }, opt(n.XL, xNow)) : null,
        n.ym.how === "n" ? null : el("optgroup", { label: "Én for én" }, el("option", { value: "rad", selected: xNow === "rad" ? "" : null }, "Rangert, de høyeste først")),
        n.ym.how === "n" || !n.nums.length ? null : el("optgroup", { label: "Et annet tall" }, opt(n.nums, xNow)),
      ].filter(Boolean),
      (v) => set({ y: n.ym.id, x: v }),
    ),
    n.byL.length
      ? pick("byx", "Fargene viser", [el("option", { value: "", selected: n.by ? null : "" }, "Ingen inndeling"), ...opt(n.byL, n.by?.id)], (v) => set({ y: n.ym.id, x: xNow, by: v }))
      : null,
    el(
      "div",
      { class: "tries" },
      el("b", { class: "lab" }, "Analyser å begynne med"),
      n.F.try
        .filter(([, y, x]) => n.YL.some((c) => c.id === y) && (x === "rad" || [...n.XL, ...n.YL].some((c) => c.id === x)))
        .map(([w, y, x, o = {}]) =>
          el(
            "button",
            {
              type: "button",
              "aria-pressed": n.ym.id === y && xNow === x && (n.by?.id || "") === (o.by && n.byL.length ? o.by : ""),
              onclick: () => {
                S.focus = new Set(); // what AI had picked out for a question would narrow the answer to another
                if ("kinds" in o) S.kinds = new Set(A.kinds.map((_, i) => i).filter((i) => !o.kinds || o.kinds.includes(A.kinds[i][0])));
                if (o.span) {
                  [S.from, S.to] = o.span();
                  S.t = S.to;
                  S.tf = null;
                }
                set({ y, x, by: o.by || "" });
                if (innerWidth < 761) $("stage").scrollIntoView({ block: "start" });
              },
            },
            thumb(fThumb(n, y, x)),
            el("span", {}, w),
          ),
        ),
    ),
  ].filter(Boolean);
}
const fThumb = (n, y, x) => {
  const Y = n.YL.find((c) => c.id === y),
    c = n.XL.find((z) => z.id === x);
  return x === "rad" ? "bars" : !c ? "scatter" : c.as ? "cols" : Y.how === "med" ? "swarm" : "bars";
};
/* ---- The words of the report, worked out by the page from the rows ---- */
function fSays(n) {
  const { ym: y, F, has, G } = n,
    pc = (v) => nf((v / n.sum) * 100, (v / n.sum) * 100 < 1 ? 1 : 0) + " prosent",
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
    if (y.how === "sum" && n.sum > 0 && T.length > 10 && y.val(T.at(-1)) >= 0) L.push("De ti høyeste har til sammen " + pc(add(T.slice(0, 10).map(y.val))) + " av alt.");
    if (T.length > 3) L.push("Den midterste har " + fv(m.q2, y) + ", og den laveste har " + fv(m.lo, y) + ".");
  } else if (y.how === "med") {
    const T = [...G].filter((g2) => g2.n).sort((a, b) => b.v - a.v);
    if (T.length > 1) L.push("Høyest ligger «" + T[0].name + "», der den midterste har " + fv(T[0].v, y) + ". Lavest ligger «" + T.at(-1).name + "» med " + fv(T.at(-1).v, y) + ".");
    else L.push("Den midterste har " + fv(T[0].v, y) + ".");
  } else {
    const T = [...G].filter((g2) => !g2.old).sort((a, b) => b.v - a.v);
    if (n.x === "tid") {
      L.push("Høyest er " + T[0].name + ": " + fv(T[0].v, y) + ", eller " + pc(T[0].v) + " av alt.");
      const old = G.find((g2) => g2.old);
      if (old) L.push("Søylen «Før» er årene før " + old.old + " samlet: " + fv(old.v, y) + ".");
    } else if (T.length === 1) L.push("Alt ligger i «" + T[0].name + "»: " + fv(T[0].v, y) + ".");
    else {
      L.push("Størst er «" + T[0].name + "»: " + fv(T[0].v, y) + ", eller " + pc(T[0].v) + " av alt. Så følger «" + T[1].name + "» med " + pc(T[1].v) + ".");
      if (T.length > 6) L.push("De tre største har til sammen " + pc(T[0].v + T[1].v + T[2].v) + ".");
    }
    if (n.by && n.sum) {
      const P = [...n.hue.L, ""].map((l) => [l, add(G.map((g2) => g2.p.get(l)))]).sort((a, b) => b[1] - a[1])[0];
      if (P[0]) L.push("Fordelt på " + lower1(n.by.name) + " er «" + asShown(P[0]) + "» størst, med " + pc(P[1]) + ".");
    }
  }
  return L;
}
function fCare(n) {
  const L = [],
    out2 = n.R.length - n.has.length,
    y = n.ym;
  if (out2) L.push(nf(out2) + " av " + fCount(n.R.length, n.F) + " er ikke med i figuren, fordi det ikke står noe om dette for dem.");
  if (n.F.time && n.x === "tid") {
    const a = S.from,
      b = S.t;
    if (iso(a).slice(5) !== "01-01" || iso(b).slice(5) !== "12-31") L.push("Perioden går fra " + say(a) + " til " + say(b) + ". Det første og det siste året kan derfor være ufullstendig.");
  }
  if (n.x === "tid" && /sist endret/i.test(n.cat.h)) L.push("Hver er med én gang, i det siste året den ble endret. Figuren viser altså ikke alle endringene.");
  if (y.how === "med" && n.cat) L.push("Den midterste er tallet der halvparten har mer og halvparten har mindre. Streken viser den midterste halvdelen. Den er ikke en feilmargin.");
  if (A.id === "lover" && n.cat && ["Forskrifter", "Veiledere", "Tjenester", "Skjemaer"].includes(y.h)) L.push("Den samme forskriften, tjenesten, veilederen eller det samme skjemaet kan høre til flere regler, og er da talt for hver av dem.");
  if (n.x === "tall") L.push("Andre forhold kan ligge bak begge tallene.");
  if (n.lg) L.push("Aksen øker ti ganger for hvert hovedsteg, fordi noen få tall er mye større enn resten." + (n.zero ? " De som har null, står helt ved kanten." : ""));
  for (const c of [y, n.xm, n.cat, n.by]) if (c?.tip && !L.includes(c.name + ": " + c.tip)) L.push(c.name + ": " + asShown(typeof c.tip === "function" ? c.tip() : c.tip));
  L.push(asShown(A.src));
  return L;
}
/* The words under the figure, with the mark of AI where AI has made or sorted what is counted */
function fWordsIn(n) {
  $("anas").textContent = fSub(n);
  const T = fSays(n),
    open = $("ant").querySelector("details")?.open;
  $("ant").replaceChildren(
    ...[
      el("p", {}, T.slice(0, 2).join(" "), " ", el("span", { class: "soft" }, "Regnet ut av siden.")),
      A.mark ? el("p", { class: "ank" }, kib(...A.mark.slice(1)), el("span", {}, A.mark[0])) : null,
      !A.mark && [n.ym, n.xm].some((c) => /^Mulige|KI$/.test(c?.h || "")) ? el("p", { class: "soft" }, "Et program og KI har funnet dem. Ikke validert.") : null,
      el(
        "div",
        { class: "ans" },
        el("span", { class: "soft" }, n.F.src.length > 1 ? "Kilder: " : "Kilde: ", n.F.src.flatMap((x, i, L) => [i ? (i === L.length - 1 ? " og " : ", ") : "", out(x[1], x[0])])),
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
      ["Navn", fU(y), ...(n.xm ? [fU(n.xm)] : []), "Uthevet"],
      ...[...n.has].sort((a, b) => y.val(b) - y.val(a)).map((r) => [rowN(r), y.val(r), ...(n.xm ? [n.xm.val(r)] : []), n.hi.includes(r) ? "Ja" : ""]),
    ];
  if (y.how === "med") return [[n.cat.name, "Antall", fU(y) + ", den midterste", "Den midterste halvdelen fra", "Den midterste halvdelen til"], ...G.map((g2) => [g2.name, g2.n, g2.m.q2, g2.m.q1, g2.m.q3])];
  const P = n.by ? [...n.hue.L, ...(n.hue.rest ? [""] : [])] : [];
  return [
    [n.cat.name, fU(y), "Prosent av alt", ...P.map((l) => asShown(l) || "Andre")],
    ...G.map((g2) => [g2.old ? "Før " + g2.old : g2.name, g2.v, n.sum ? +((g2.v / n.sum) * 100).toFixed(1) : null, ...P.map((l) => g2.p.get(l))]),
    ["Til sammen", n.sum, n.sum ? 100 : null, ...P.map((l) => add(G.map((g2) => g2.p.get(l))))],
  ];
}
function fLegend(n) {
  const k = (c, w, t) => el("span", { class: "lk" }, el("i", { class: t || "", style: "--c:" + cv(c) }), w);
  if (n.by && n.fig !== "rute")
    return [...n.hue.L, ...(n.hue.rest || n.G.some((g2) => g2.p.get("") > 0) ? [""] : [])].map((l) => k(l ? n.hue.col.get(l) : "mute", asShown(l) || "Andre og ikke oppgitt"));
  if (n.fig === "rute") return [el("span", { class: "lk soft" }, "Jo sterkere farge, jo høyere tall. Tallet står i hver rute.")];
  if (n.fig === "punktf") return [k("law", "Hver prikk er en rad i tabellen under", "dot"), n.line ? k("ink", "Linjen som passer best, og hvor sikker den er", "lin") : null, n.hi.length ? k("svc", "Den du har valgt", "dot") : null].filter(Boolean);
  if (n.fig === "prikkf") return [k("law", "Hver prikk er en rad i tabellen under", "dot"), k("ink", "Den midterste i gruppen", "lin")];
  if (n.ym.how === "med" && n.cat) return [k("law", "Den midterste"), k("ink", "Den midterste halvdelen", "wis")];
  return [];
}
