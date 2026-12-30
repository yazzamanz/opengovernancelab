/* ---- A life, from the first day to the last: 40 things that happen to people, what one needs when they do, and the services that then meet one. They come from the build
   (liv.json). Seven of them are the life events Digdir works with ("d"). AI has chosen the others, written what one needs and what a service asks, tied the services to them and
   made the proposals. Nobody has checked it (rule 4), and it is said where it stands.
   Here stands only how the page draws them, by the name each has in the build: a short name of the page's own, and then `n` which count of life.json it is, `u` what is counted
   when that is not the event itself, `use` a service SSB counts the users of, `by` how it falls on the ages, and `f` the parts of life (SEG) where one meets it. ---- */
const EVD = {
    foedsel: ["fodt", { n: "fodt", by: "birth" }],
    barnehagestart: ["bhg", { use: "kindergarten" }],
    "alvorlig-sykt-barn": ["syktbarn", { f: [0, 1, 2] }],
    skolestart: ["skole", { use: "school" }],
    barnevern: ["vern", { f: [0, 1, 2], use: "child_welfare" }],
    "foreldre-skilles": ["tohjem", { f: [0, 1, 2], u: "barn i året", n: "skiltbarn" }],
    videregaaende: ["vgs", { use: "upper_secondary" }],
    "fyller-18": ["myndig", { by: "age18" }],
    flytting: ["ut", { f: [2, 3, 4, 5, 6], u: "flyttinger i året", n: "flytt", by: "move" }],
    studier: ["studier", { f: [2, 3], n: "student", by: "stud", use: "university" }],
    "psykisk-helse-og-rus": ["psyk", { u: "pasienter i psykisk helsevern", n: "psyk", by: "psyk", f: [2, 3, 4, 5] }],
    "foerste-jobb": ["jobb", { f: [2, 3] }],
    "kjoepe-og-selge-bil": ["bil", { f: [2, 3, 4, 5] }],
    "ny-i-norge": ["ny", { f: [0, 1, 2, 3, 4], n: "inn" }],
    vold: ["vold", { u: "ofre for vold i året", n: "vold", by: "vold", f: [1, 2, 3, 4, 5] }],
    "flytte-til-utlandet": ["utland", { u: "flytter ut i året", n: "ut", by: "ute", f: [3, 4, 5] }],
    "ekteskap-og-samboerskap": ["sammen", { f: [3, 4], u: "ekteskap i året", n: "gift" }],
    boligkjoep: ["bolig", { f: [3, 4, 5], u: "salg i året", n: "bolig" }],
    "faa-barn": ["barn", { f: [3, 4], n: "fodt", by: "birth" }],
    "skole-som-voksen": ["voksen", { u: "voksne i videregående", n: "voksen", f: [3, 4] }],
    "adopsjon-og-fosterhjem": ["adopt", { u: "adopsjoner i året", n: "adopt", f: [3, 4] }],
    "langvarig-sykdom": ["syk", { f: [3, 4], u: "nye på AAP i året", n: "aap", by: "aap", use: "hospital" }],
    "skade-paa-jobben": ["skade", { u: "arbeidsulykker i året", n: "skade", by: "skade", f: [2, 3, 4] }],
    "miste-og-finne-jobb": ["ledig", { f: [3, 4], n: "ledig0" }],
    "starte-bedrift": ["firma", { f: [3, 4], n: "foretak" }],
    gjeldsproblemer: ["gjeld", { f: [3, 4, 5] }],
    "naer-blir-syk": ["narmest", { f: [1, 2, 3, 4, 5, 6] }],
    "frivillig-lag": ["lag", { f: [3, 4, 5] }],
    samlivsbrudd: ["brudd", { f: [3, 4], u: "skilsmisser i året", n: "skilt" }],
    "miste-boligen": ["mister", { f: [2, 3, 4, 5] }],
    "bygge-om": ["bygge", { f: [3, 4, 5] }],
    "klage-og-tvist": ["klage", { f: [3, 4, 5, 6] }],
    paaroerende: ["parorende", { f: [4, 5] }],
    ufoer: ["ufor", { f: [3, 4], u: "nye uføre i året", n: "ufor", by: "ufny" }],
    hjelpemidler: ["hjelpem", { f: [0, 1, 2, 3, 4, 5, 6] }],
    pensjon: ["pensjon", { f: [4, 5], u: "fyller 67 i året", by: "age67" }],
    "blir-alene": ["alene", { f: [5, 6] }],
    "hjelp-hjemme": ["hjelp", { f: [5, 6], use: "home_care" }],
    sykehjem: ["sykehjem", { f: [6], use: "nursing_home" }],
    doedsfall: ["dod", { f: [5, 6], n: "dod", by: "dead" }],
  },
  /* What one must tell or prove, and who knows it already */
  KNOWN = {
    P: ["Navn, adresse og familie", "Folkeregisteret", "person_and_family"],
    I: ["Inntekt og formue", "Skatteetaten", "income_and_wealth"],
    J: ["Arbeidsforhold", "Aa-registeret hos Nav", "employment"],
    B: ["Bolig og eiendom", "Kartverket", "home_and_property"],
    H: ["Helseopplysninger", "Lege eller sykehus", "health"],
    U: ["Utdanning og karakterer", "Vitnemålsportalen og skolen", "education"],
    K: ["Kontonummer", "Kontoregisteret hos Skatteetaten", "bank_account"],
    F: ["Foretaket og hvem som styrer det", "Brønnøysundregistrene", "enterprise"],
  },
  HOW1 = { application: "s", automatic: "a", offer: "t", dispute: "k" },
  /* The events in the order of a life; what each service asks: how, instead of which others, and what one must tell; what most people in some event must send in; the proposals.
     What most must send in is also kept for each event (us; u is the words after its figure), since a service usual in one event is not usual in every other (#1392). */
  LIV = [],
  LORD = [],
  ASKS = {},
  MOST = new Set(),
  FIX = {};
function readEvents(F) {
  if (!F || LIV.length) return;
  const know = Object.fromEntries(Object.entries(KNOWN).map(([c, k]) => [k[2], c]));
  for (const e of F.e) {
    if (!EVD[e.id]) continue; // an event the page does not know how to draw
    const [id, more] = EVD[e.id],
      p = e.p[0];
    LIV.push({
      ...e,
      w: asShown(e.w),
      k: asShown(e.k),
      ...more,
      n: more?.n,
      cnt: e.n || null,
      at: e.id,
      id,
      s: e.s.map((s) => s[0]),
      us: e.s.filter((s) => s[4]).map((s) => s[0]),
    });
    for (const [s, how, alt, L, most] of e.s) {
      ASKS[s] = { how: HOW1[how], alt: alt ? String(alt) : "", know: L.map((c) => know[c]) };
      if (most) MOST.add(s);
    }
    FIX[id] = [p.w, p.t, p.q];
  }
  LORD.push(...LIV.keys());
  LORD.sort((a, b) => LIV[a].a - LIV[b].a);
}
