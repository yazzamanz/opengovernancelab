/* ---- Analyser on the other work surfaces, what is worked out from more than one source. A row there is a rule, a form, a service or a demand, and nearly all of them hang on a rule. So the rule
   ties them together: who it is for, how old it is, what is about to change, what the municipalities must do after it, and the errors and simplifications we have found in it.
   FV holds these by a name that begins with «@». They stand on the axes and give the colours in the same way as the columns of the table (analyse-flater.js). ---- */
/* name, v: what the row has; L: the classes in their order, the last one darkest, or with rev the first; many: v gives a list, and the row stands in each group of it; grey: the class that has nothing;
   tip: how it is worked out, for «Mer om tallene»; ki: AI has found or sorted it; pr: a program has */
const FYEAR = 365.25,
  /* The rules a row hangs on, by their place in DATA.docs */
  fDocs = (r) => {
    const L = r.i != null ? [r.i] : typeof r.doc === "number" ? [r.doc] : r.doc?.i != null ? [r.doc.i] : r.d != null ? [r.d] : typeof r.l === "number" ? [r.l] : r.base || r.base2 || [];
    return [...new Set(L)].filter((i) => i >= 0 && DATA.docs[i]?.[1] < 2);
  },
  /* A number in the class it belongs to: the first limit it does not go over */
  fClass = (v, T, L) => (v == null ? null : L[T.findIndex((t) => v <= t) < 0 ? L.length - 1 : T.findIndex((t) => v <= t)]),
  fSum = (r, f) => ((D) => (D.length ? D.reduce((s, i) => s + f(i), 0) : null))(fDocs(r)),
  fMax = (r, f) => ((V) => (V.length ? Math.max(...V) : null))(fDocs(r).map(f).filter((v) => v != null)),
  fHas = (id) => U.some((u) => u.id === id),
  fMade = (r) => ((Y) => (Y.length ? Math.max(...Y) : null))(fDocs(r).map((i) => +String(DATA.docs[i][4]).replace(/^\D+/, "").slice(0, 4)).filter((y) => y > 1600 && y < 2100)),
  fColV = (h, r) => A.cols.find((c) => c.h === h)?.v(r) ?? null;
/* What is counted once for each rule: the errors, the simplifications, the changes behind and ahead */
function fDocN() {
  const k = [fHas("feil"), fHas("forenkling")].join();
  if (fDocN.k === k) return fDocN.r;
  const count = (id, of) => {
      const M = new Map();
      if (fHas(id)) for (const r of surf(id).rows) of(r).forEach((i) => M.set(i, (M.get(i) || 0) + 1));
      return M;
    },
    law = new Map(surf("lover").rows.map((r) => [r.i, r])),
    wait = surf("lover").cols.find((c) => c.h === "Venter"),
    ten = TODAY - 10 * FYEAR;
  fDocN.k = k;
  return (fDocN.r = {
    law,
    err: count("feil", fDocs),
    easy: count("forenkling", fDocs),
    ten: (i) => (law.get(i)?.hits || []).filter((d) => d > ten && d <= TODAY).length,
    next: (i) => ((L) => (L.length ? Math.min(...L) : null))((law.get(i)?.hits || []).filter((d) => d > TODAY)),
    wait: (i) => (law.has(i) && wait ? +wait.v(law.get(i)) || 0 : 0),
    size: (i) => law.get(i)?.size || 0,
  });
}
const FAGE = ["Siste år", "1–5 år siden", "5–10 år siden", "Mer enn 10 år siden"],
  FNOCH = "Ingen endring i dataene",
  FNEXT = ["Ingen endring på vei", "Vedtatt, men dagen er ikke satt", "Senere enn et halvt år", "Innen et halvt år"],
  FWHEN = ["Har skjedd", "Innen en måned", "Innen et halvt år", "Senere"],
  FV = {
    "@hvem": {
      name: "Hvem det gjelder",
      pr: 1,
      many: 1,
      v: (r) => (ORG ? [...who(r).a].map((k) => ORG.an[k]) : []),
      tip: "Et program har sortert tjenestene etter hvem de er for. En regel får gruppene til tjenestene som bygger på den, så regler uten tjeneste i dataene våre er ikke med.",
    },
    "@tema": { name: "Tema", many: 1, v: (r) => (ORG ? [...who(r).f] : []), tip: "Temaet er området til tjenestene som bygger på regelen. Regler uten tjeneste i dataene våre er ikke med." },
    "@dep": { name: "Departement", v: (r) => (r.dep >= 0 ? depName(r.dep) : null) },
    "@eu": {
      name: "Bånd til EU",
      L: ["Viser ikke til EU-regler", "1–4 EU-regler", "5–19 EU-regler", "20 eller flere EU-regler"],
      v: (r) => (ORG ? fClass(fSum(r, (i) => ORG.eu[i] || 0), [0, 4, 19], FV["@eu"].L) : null),
      tip: "Vi har talt hvor mange EU-regler teksten viser til. En regel kan bygge på EU-regler uten å si det.",
    },
    "@alder": {
      name: "Hvor lenge siden regelen ble endret",
      L: [...FAGE, FNOCH],
      grey: FNOCH,
      v: (r) => {
        const D = fDocs(r);
        if (!D.length) return null;
        const c = fMax(r, (i) => ((d) => (d == null ? null : d > TODAY ? TODAY : d))(fDocN().law.get(i)?.changed));
        return c == null ? FNOCH : fClass((TODAY - c) / FYEAR, [1, 5, 10], FAGE);
      },
    },
    "@laget": { name: "Når regelen ble laget", L: ["Før 1980", "1980–1999", "2000–2009", "2010–2019", "2020 eller senere"], v: (r) => fClass(fMade(r), [1979, 1999, 2009, 2019], FV["@laget"].L), tip: "Året står i nummeret regelen har hos Lovdata." },
    "@aar": { name: "Året regelen ble laget", v: fMade, tip: "Året står i nummeret regelen har hos Lovdata." },
    "@bygger": { name: "Hvor mye som bygger på regelen", L: ["Ingenting", "1–9 regler og tjenester", "10–49", "50 eller flere"], v: (r) => fClass(fMax(r, fDocN().size), [0, 9, 49], FV["@bygger"].L), tip: "Forskrifter, veiledere, tjenester og skjemaer som hører til regelen." },
    "@plikt": {
      name: "Plikter for kommunene",
      L: ["Ingen funnet", "1–4 mulige plikter", "5–19 mulige plikter", "20 eller flere"],
      ki: 1,
      v: (r) => (KOM ? fClass(fSum(r, (i) => KOM.duty[i] || 0), [0, 4, 19], FV["@plikt"].L) : null),
      tip: "Paragrafer der et program og KI har funnet en mulig plikt for kommunen. Ikke validert.",
    },
    "@lengde": {
      name: "Lengde på regelen",
      L: ["Under 500 ord", "500–1 999 ord", "2 000–9 999 ord", "10 000 ord eller mer"],
      v: (r) => ((v) => fClass(v ? +v : null, [499, 1999, 9999], FV["@lengde"].L))(fColV("Ord", r)),
    },
    "@kommer": {
      name: "Endring på vei",
      L: FNEXT,
      v: (r) => {
        const D = fDocs(r);
        if (!D.length) return null;
        const N = fDocN(),
          d = ((V) => (V.length ? Math.min(...V) : null))(D.map(N.next).filter((v) => v != null));
        return d != null ? (d - TODAY <= 183 ? FNEXT[3] : FNEXT[2]) : D.some((i) => N.wait(i)) ? FNEXT[1] : FNEXT[0];
      },
      tip: "Vedtatte endringer med en dag foran oss, eller paragrafer som er vedtatt uten at dagen er satt. Forslag som ikke er vedtatt, er ikke med.",
    },
    "@naar": { name: "Når endringen gjelder", rev: 1, L: FWHEN, v: (r) => (r.changed == null ? null : fClass(r.changed - TODAY, [0, 31, 183], FWHEN)) },
    "@varsel": {
      name: "Hvor lenge i forveien den ble vedtatt",
      rev: 1,
      L: ["Samme dag eller etterpå", "1–14 dager før", "15–60 dager før", "2–6 måneder før", "Over et halvt år før"],
      v: (r) => fClass(FV["@varseld"].v(r), [0, 14, 60, 183], FV["@varsel"].L),
      tip: "Fra dagen endringen ble vedtatt til den begynner å gjelde. Dagen den ble vedtatt, står i nummeret hos Lovdata. Endringer der vi bare har den ene dagen, er ikke med. Regler som er opphevet siden, er heller ikke med, så de eldste årene er ufullstendige.",
    },
    "@varseld": {
      name: "Dager fra vedtatt til det gjelder",
      v: (r) => {
        const d = /(\d{4}-\d\d-\d\d)/.exec(r.act || "")?.[1];
        return !d || r.changed == null || r.byAdoption ? null : r.changed - num(d);
      },
      tip: "Under null betyr at endringen ble vedtatt etter dagen den gjelder fra. Endringer der vi bare har den ene dagen, er ikke med.",
    },
    "@feil": { name: "Mulige feil i reglene", ki: 1, v: (r) => (fHas("feil") ? fSum(r, (i) => fDocN().err.get(i) || 0) : null), tip: "Mulige feil i lovteksten, funnet av KI og et program. Ikke validert." },
    "@enkel": { name: "Mulige forenklinger", ki: 1, lazy: 1, v: (r) => (fHas("forenkling") ? fSum(r, (i) => fDocN().easy.get(i) || 0) : null), tip: "Steder der regelen kan ryddes, slås sammen eller gjøres digital, funnet av et program og KI. Ikke validert." },
    "@rydd": {
      name: "Mulige feil og forenklinger",
      ki: 1,
      lazy: 1,
      v: (r) => (fHas("forenkling") && fHas("feil") ? fSum(r, (i) => (fDocN().err.get(i) || 0) + (fDocN().easy.get(i) || 0)) : null),
      tip: "Mulige feil og mulige forenklinger, talt sammen. De er funnet av KI og et program, og er ikke validert. Det samme stedet kan være talt begge veier.",
    },
    "@ti": { name: "Endringer siste ti år", v: (r) => fSum(r, fDocN().ten), tip: "Dager regelen er endret, i tidslinjen vår de siste ti årene." },
    /* Services */
    "@skjema": {
      name: "Hvor mange kommuner som har skjema",
      L: ["Ingen funnet", "1–9 kommuner", "10–49 kommuner", "50–99 kommuner", "100 kommuner eller flere"],
      v: (r) => (r.kind === 0 || r.kind === 2 ? fClass(+fColV("Kommuner med skjema", r) || 0, [0, 9, 49, 99], FV["@skjema"].L) : null),
      tip: "Bare tjenester kommunen gir. Vi har lett på kommunenes nettsider. Skjemaer bak innlogging finner vi ikke.",
    },
    "@klage": { name: "Hvor man klager", v: (r) => (r.ro ? (fColV("Klage til", r) === "Vet ikke" ? "Ikke funnet i reglene bak tjenesten" : "Funnet") : null), tip: "Om vi har funnet hvem man klager til i reglene bak tjenesten." },
    "@nyttar": { name: "Endring 1. januar", v: (r) => (noV(fColV("Endres 1. januar", r)) ? "Nei" : "Ja"), tip: "Om en av reglene bak tjenesten endres 1. januar." },
    /* Forms */
    "@tid": {
      name: "Tid per skjema",
      L: ["Under 10 minutter", "10–29 minutter", "30–59 minutter", "1–4 timer", "Over 4 timer"],
      v: (r) => (r.min == null ? null : fClass(+r.min, [9.999, 29.999, 59.999, 240], FV["@tid"].L)),
    },
    "@antall": { name: "Hvor ofte det sendes inn", L: ["Under 100 i året", "100–999 i året", "1 000–9 999 i året", "10 000 eller flere i året"], v: (r) => (r.subs == null ? null : fClass(+r.subs, [99, 999, 9999], FV["@antall"].L)) },
    "@godkjent": { name: "Hvor lenge siden skjemaet ble godkjent", L: ["Under 2 år", "2–5 år", "Mer enn 5 år"], v: (r) => (r.changed == null ? null : fClass((TODAY - r.changed) / FYEAR, [2, 5], FV["@godkjent"].L)) },
    "@gjenbruk": { name: "Gjenbruk av opplysninger staten har", v: (r) => (+r.re ? "Ja" : "Ikke oppgitt i registeret"), tip: "Om skjemaet bruker opplysninger på nytt fra et register, slik Oppgaveregisteret oppgir det. Der registeret ikke sier noe, vet vi det ikke." },
    /* Ministries */
    "@retning": {
      name: "Hvor budsjettet går",
      L: ["Går ned", "Vokser under 5 %", "Vokser 5–10 %", "Vokser over 10 %"],
      v: (r) => (r.m?.b ? fClass(growth(r.m.b, r.m.w), [-1e-9, 4.9999, 10], FV["@retning"].L) : null),
    },
    "@perplikt": {
      name: "Penger til kommunene per mulig plikt",
      ki: 1,
      v: (r) => ((k, d) => (k == null || !d ? null : (k * 1000) / d))(fColV("Til kommunene", r), fColV("Mulige plikter for kommuner", r)),
      tip: "Penger til kommunene i budsjettet, delt på mulige plikter i departementets regler. Det meste til kommunene er ikke knyttet til én plikt, så tallet sier ikke hva en plikt koster. Pliktene er funnet av et program og KI og er ikke validert.",
    },
    "@drift": { name: "Egen drift av budsjettet", v: (r) => ((o) => (o && r.m?.w ? (o / (r.m.w / 1e6)) * 100 : null))(fColV("Egen drift, mill. kr", r)), tip: "Pengene til å drive selve departementet, delt på hele budsjettet det styrer." },
    "@feilper": { name: "Mulige feil per 100 lover og forskrifter", ki: 1, v: (r) => (r.laws + r.regs ? ((r.faults || 0) / (r.laws + r.regs)) * 100 : null), tip: "Mulige feil funnet av KI og et program. Ikke validert." },
    "@depenkel": { name: "Mulige forenklinger", ki: 1, lazy: 1, v: (r) => (fHas("forenkling") ? fDep("forenkling", (x) => 1).get(r.dep) || 0 : null), tip: "Funnet av et program og KI. Ikke validert." },
    "@depsiste": { name: "Endringer siste år", v: (r) => fDep("lovendringer", (x) => +(x.kind < 2 && x.changed != null && x.changed <= TODAY && x.changed > TODAY - FYEAR), "s").get(r.dep) || 0 },
    "@depneste": { name: "Vedtatte endringer på vei", v: (r) => fDep("lovendringer", (x) => +(x.kind < 2 && x.changed != null && x.changed > TODAY), "n").get(r.dep) || 0, tip: "Endringer i lover og forskrifter som er vedtatt og har en dag foran oss." },
    /* A ministry with no form that has a time is left out, and not drawn as 0 (issue #1556) */
    "@deptimer": {
      name: "Tid bedriftene bruker på skjemaene",
      v: (r) => ((h) => (h == null ? null : h / 1000))(fDep("skjemaer", (x) => +x.hours, "t", (x) => +x.hours > 0).get(r.dep)),
      tip: "Skjemaer fra departementet og etatene under det, i Oppgaveregisteret. Departementet er det Enhetsregisteret har over etaten som eier skjemaet. Departementer der vi ikke har funnet noe skjema med tid, er ikke med.",
    },
    /* Simplifications and improvements */
    "@varsom": { name: "Hvorfor det krever varsomhet", many: 1, v: (r) => (r.guards?.length ? r.guards.map((g) => GUARD[g]?.[0] || g) : ["Ingen grunn funnet"]) },
    "@syn": { name: "Hvem det angår", many: 1, v: (r) => String(fColV("Perspektiv", r) || "").split(", ").filter(Boolean) },
    "@depf": { name: "Departement", many: 1, v: (r) => (r.deps || []).map((d) => (typeof d === "number" ? depName(d) : d)).filter(Boolean) },
    /* Occupations */
    "@lonn": { name: "Lønnskostnad per årsverk", v: (r) => fColV("Kroner per årsverk", r) || null },
    "@vekst": {
      name: "Endring i lønnskostnad fra 2023 til 2025",
      v: (r) => ((a, b) => (a && b ? (b / a - 1) * 100 : null))(r.years?.[2023]?.[0], r.years?.[2025]?.[0]),
      tip: "I kroner, uten å trekke fra lønns- og prisvekst. Yrker uten tall for begge årene er ikke med. Et yrke kan også vokse fordi folk er registrert på en ny måte.",
    },
    "@sektor": {
      name: "Hvor yrket finnes",
      L: ["Nesten bare i kommuner og fylker", "Mest i kommuner og fylker", "Begge steder", "Mest i staten", "Nesten bare i staten"],
      v: (r) => ((s, k) => (s + k > 0 ? fClass(s / (s + k), [0.1, 0.4, 0.6, 0.9], FV["@sektor"].L) : null))(+fColV("I staten, milliarder", r) || 0, +fColV("I kommuner og fylker, milliarder", r) || 0),
      tip: "Etter hvor mye av lønnskostnaden som ligger i staten.",
    },
  };
/* What the rows of another surface come to for each ministry */
/* With «only», a row counts only where it has the figure, so a ministry with none has no value */
/* The forms with no ministry, in words: their owner has none in Enhetsregisteret, or none the page knows (issue #1562) */
function formsWithoutDep() {
  const R = surf("skjemaer")?.rows || [],
    L = R.filter((r) => r.dep < 0);
  if (!L.length) return "";
  const O = [...new Set(L.map((r) => r.owner))].sort((a, b) => a.localeCompare(b, "nb"));
  return (
    nf(L.length) + " av " + nf(R.length) + " skjemaer er ikke med, fordi Enhetsregisteret ikke har noe departement over etaten som eier dem" +
    (O.length <= 8 ? ": " + O.join(", ") : "") +
    ". De har til sammen " + nf(L.reduce((n, r) => n + r.hours, 0)) + " timer i året."
  );
}
function fDep(id, f, k = "", only = () => true) {
  const at = id + k + fHas(id),
    M = (fDep.m ||= new Map());
  if (!M.has(at)) {
    const D = new Map();
    for (const r of surf(id)?.rows || []) if (r.dep >= 0 && only(r)) D.set(r.dep, (D.get(r.dep) || 0) + f(r));
    M.set(at, D);
  }
  return M.get(at);
}
/* What an axis or a colour is read from: a column of the table, or one of these. It is worked out once for each row, for the menu tries many axes. */
function varH(h) {
  if (h[0] !== "@") return colH(h);
  const d = FV[h],
    C = (varH.m ||= new Map());
  if (!d) return null;
  if (!C.has(h) || C.get(h).k !== fReady() || C.get(h).A !== A) {
    const W = new WeakMap();
    C.set(h, {
      ...d,
      h,
      k: fReady(),
      A,
      v: (r) => {
        if (!W.has(r)) W.set(r, d.v(r));
        return W.get(r);
      },
    });
  }
  return C.get(h);
}
/* Whether something in a figure counts what AI or a program has found, so that the figure must say so */
const fAi = (L) => L.some((c) => c?.ki || /^Mulige|KI$/.test(c?.h || ""));
/* What has come from the server so far. What builds on it is worked out anew when more is there. */
const fReady = () => [!!ORG, !!KOM, fHas("feil"), fHas("forenkling")].join();
/* The list of simplifications is fetched when somebody opens an analysis that can use it */
function fFetch(F) {
  if (fFetch.on || fHas("forenkling") || ![...F.y, ...F.x].some((c) => FV[c[0]]?.lazy)) return;
  fFetch.on = true;
  readyEasy().then((ok) => {
    if (!ok || !isAna() || !fOf2()) return;
    ANA.key = "";
    fNow.vis = null;
    rail();
    mark();
  });
}
/* ---- The colours ---- */
/* A number as colour: those without, and the rest in levels with as many rows in each. The limits stand in the names. */
function fLevels(c, rows) {
  const V = rows.map(c.val).filter((v) => v != null),
    zero = V.filter((v) => v === 0).length > V.length / 5 && !V.some((v) => v < 0),
    P = sortN(zero ? V.filter((v) => v) : V),
    T = [...new Set((zero ? [1 / 2] : [1 / 3, 2 / 3]).map((p) => P[Math.floor((P.length - 1) * p)]))].filter((t) => t < P.at(-1)),
    s = (v) => fv(v, { ...c, unit: c.unit === "%" ? "%" : "" }).replace("ikke tall", ""),
    L = P.length ? [...T.map((t, i) => (i ? "Over " + s(T[i - 1]) + ", til " + s(t) : (zero ? "Over 0, til " : "Til ") + s(t))), T.length ? "Over " + s(T.at(-1)) : zero ? "Over 0" : "Alle"] : [];
  if (zero) L.unshift("0");
  return { L, of: (v) => (v == null ? null : zero && v === 0 ? "0" : L[(zero ? 1 : 0) + (T.findIndex((t) => v <= t) < 0 ? T.length : T.findIndex((t) => v <= t))]) };
}
/* From light to dark, for classes with an order */
const FRAMP = { 0: [], 1: [4], 2: [2, 5], 3: [1, 3, 5], 4: [1, 3, 4, 5], 5: [1, 2, 3, 4, 5] },
  /* The shapes of the dots, so that nobody has to go by the colour alone */
  FSHAPE = ["o", "s", "t", "d"],
  shapeD = (k, x, y, r) =>
    k === "s"
      ? `M${x - r * 0.88} ${y - r * 0.88}h${r * 1.76}v${r * 1.76}h${-r * 1.76}Z`
      : k === "t"
        ? `M${x} ${y - r * 1.2}L${x + r * 1.12} ${y + r * 0.8}H${x - r * 1.12}Z`
        : k === "d"
          ? `M${x} ${y - r * 1.25}L${x + r * 1.25} ${y}L${x} ${y + r * 1.25}L${x - r * 1.25} ${y}Z`
          : `M${x - r} ${y}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0Z`;
/* The words for one who has not read such a figure before */
const FREAD = {
  punktf: "Hver prikk er én rad i tabellen. Høyt oppe betyr mye av det på y-aksen, langt til høyre betyr mye av det på x-aksen. Prikker langt fra linjen skiller seg ut.",
  prikkf: "Hver prikk er én rad i tabellen. Jo lenger til høyre, jo høyere tall. Streken er den midterste i gruppen.",
  rute: "Finn gruppen til venstre og inndelingen øverst. Tallet i ruten er de som har begge deler. Mørk rute betyr mange.",
  delt: "Alle stolpene er like lange, også når gruppen er liten. Se på hvor stor del hver farge har.",
  spredt: "Hver søyle er et område på skalaen, og høyden er hvor mange som ligger der. En lang hale til høyre betyr at noen få har svært høye tall.",
};
/* The four things one can wonder about, the same on every surface */
const FASK = {
  na: ["Nå", "Hva skjer nå?"],
  fram: ["Framover", "Hva kommer, og hvem treffer det?"],
  prob: ["Problemer", "Hvor er det noe som ikke virker?"],
  valg: ["Først", "Hva kan tas først?"],
};
