/* ---- The four surfaces. Each gives only its words, its rows, its key figures and its pictures. The frame does the rest. ---- */
/* The surface's own period, also when a picture runs on a clock of years to come */
const ownP = () => (A?.clk === "life" && S.own ? S.own : S),
  inPeriod = (r) => r.hits.filter((h) => h >= ownP().from && h <= ownP().t).length,
  srcName = (u) =>
    /lovdata/.test(u)
      ? "Lovdata"
      : /ssb\.no/.test(u)
        ? "SSB"
        : /eur-lex/.test(u)
          ? "EUR-Lex"
          : /stortinget/.test(u)
            ? "Stortinget"
            : /forvaltningstvilling/.test(u)
              ? "Portalen"
              : "Kilden",
  SOURCE = {
    h: "Kilde",
    off: 1,
    v: (r) => {
      const u = r.links[1] || r.links[0];
      return u ? srcName(u) : "–";
    },
    l: (r) => r.links[1] || r.links[0],
  };
const PLACE = (i) => {
    const n = DATA.geo.named[i],
      l = DATA.geo.local[i];
    if (!n && !l) return null;
    const m = new Map();
    (n || []).forEach((x) => m.set(x[0], [x[1], 0]));
    (l || []).forEach((x) => {
      const o = m.get(x[0]) || [null, 0];
      o[1] = x[1];
      m.set(x[0], o);
    });
    return m;
  },
  COSTS = () => DATA.geo.fn.map((f) => "f" + f[0]);
/* The ministry of an EU rule is a program's guess, and that of a law is not: the column has the mark only where a row with a guess is shown */
const DEPG = {
  h: "Departement",
  pr: 1,
  prIf: (r) => r.guess,
  tip: "For EU-regler er departementet gjettet av et program, ut fra norske regler EU-regelen berører. Hører de til flere departementer, står det «Uten departement».",
};
/* The rules behind a service that change at the new year */
const changedNY = (r) =>
  r.base
    .filter((j) => docRow(j).hits.includes(NY))
    .map((j) => docRow(j).name)
    .join(", ");
/* A law or regulation that is adopted and not in force: its row in "coming", where the day may be missing */
const notYet = (i) => DATA.coming.find((c) => c[1] === i && c[3].includes("starts") && (c[0] == null || c[0] > TODAY)),
  // A newer law with the same name that is not in force: [document, day]. The data does not say that it replaces this one, so the page says "samme navn".
  nextLaw = (i) => {
    const d = DATA.docs[i];
    if (d?.[1] !== 0) return null;
    const j = DATA.docs.findIndex((o, k) => o[1] === 0 && o[0] === d[0] && o[4] > d[4] && notYet(k));
    return j < 0 ? null : [j, notYet(j)[0]];
  };
function surfaces() {
  const D = DATA.docs,
    hits = D.map(() => []);
  DATA.changes.forEach((c) => hits[c[1]].push(c[0]));
  DATA.coming.forEach((c) => c[0] != null && c[0] > TODAY - 2 && hits[c[1]].push(c[0]));
  hits.forEach((h) => h.sort((a, b) => a - b));
  const up = D.map(() => []),
    down = D.map(() => []);
  DATA.links.forEach(([a, b]) => {
    up[a].push(b);
    down[b].push(a);
  });
  const same = new Map();
  D.forEach((d) => d[1] === 0 && same.set(d[0], (same.get(d[0]) || 0) + 1));
  // Two laws with one name are told apart by the year
  const nameOf = (d, i) =>
    d[1] === 0 && same.get(d[0]) > 1 ? d[0] + " (" + d[4].slice(0, 4) + (notYet(i) ? ", ikke i kraft" : "") + ")" : d[0];
  const docRows = D.map((d, i) => ({
    id: "d" + i,
    i,
    name: nameOf(d, i),
    kind: d[1],
    ai: d[1] === 3,
    dep: d[2],
    changed: d[3],
    size: down[i].length,
    hits: hits[i],
    color: KIND[d[1]][1],
    links: hrefs(d),
    places: PLACE(i),
  }));
  for (const [i, p] of Object.entries(DATA.pay)) docRows[i].pay = p;
  const soon = D.map(() => 0);
  DATA.coming.forEach((c) => {
    if (c[0] == null || c[0] > TODAY) soon[c[1]]++;
  });
  DATA.eu.forEach((e) => e[4].forEach((i) => soon[i]++));
  DATA.bills.forEach((b) => b[2].forEach((i) => soon[i]++));
  const under = (r, ...k) => (r.i == null ? null : down[r.i].reduce((n, j) => n + (k.includes(D[j][1]) ? 1 : 0), 0)),
    kr = (r) => (r.a ? r.a.at(-1) : r.pay ? r.pay[0][1] || r.pay[1][1] : null),
    kr0 = (r) => (r.a ? r.a.at(-2) : r.pay ? (r.pay[0][1] ? r.pay[0][0] : r.pay[1][0]) : null);
  const inP = (r, s) => r.hits.some((h) => h >= s.from && h <= s.t),
    depCol = { h: "Departement", v: (r) => depName(r.dep) },
    inCount = (rows, s) => rows.reduce((n, r) => n + (inP(r, s) ? 1 : 0), 0);
  const yi = (y) => clamp(y - B.years[0], 0, B.years.length - 1),
    year = (t) => new Date(T0 + t * 864e5).getUTCFullYear(),
    B = DATA.money,
    total = (o, k) => Object.values(o).reduce((n, a) => n + a[k], 0);
  const perYear = (rows) => {
    const a = Array(+iso(TODAY).slice(0, 4) - B.years[0] + 1).fill(0);
    rows.forEach((r) =>
      r.hits.forEach((h) => {
        const y = year(h) - B.years[0];
        if (y >= 0 && y < a.length) a[y]++;
      }),
    );
    return a;
  };
  const change = (a, b) => (b >= a ? "+" : "−") + nf(Math.abs(b / a - 1) * 100, 0) + " %";
  const evRows = [
    ...DATA.changes.map((c, k) => [c[0], c[1], c[2], c[3], "Endret"]),
    ...DATA.coming
      .filter((c) => c[0] != null && c[0] > TODAY - 2)
      .map((c) => [
        c[0],
        c[1],
        c[2],
        null,
        c[3].includes("ends") ? "Slutter å gjelde" : c[3].includes("repealed") ? "Oppheves" : "Vedtatt endring",
      ]),
  ].map((c, k) => {
    const d = D[c[1]];
    return {
      id: "e" + k,
      name: docRows[c[1]].name,
      kind: d[1],
      dep: d[2],
      changed: c[0],
      hits: [c[0]],
      color: KIND[d[1]][1],
      origin: c[3],
      what: c[4],
      act: c[2],
      links: hrefs(d),
      doc: c[1],
      size: 0,
      places: PLACE(c[1]),
    };
  });
  evRows.push(
    ...DATA.eu.map((e, k) => ({
      id: "w" + k,
      name: e[0] + ": " + e[1],
      kind: 2,
      dep: new Set(e[4].map((i) => D[i][2])).size === 1 ? D[e[4][0]][2] : -1,
      guess: 1, // the ministry
      changed: null,
      adopted: e[2],
      hits: [],
      color: "guide",
      origin: 2,
      what: "Ny EU-regel, ingen norsk regel nevner den",
      links: [null, e[3]],
      wait: 1,
      size: 0,
      base: e[4],
    })),
    ...DATA.bills.map((b, k) => ({
      id: "b" + k,
      name: b[0],
      kind: 3,
      dep: b[2].length ? D[b[2][0]][2] : -1,
      changed: null,
      hits: [],
      color: "svc",
      origin: 0,
      what: "Lovforslag i Stortinget",
      links: [null, b[1]],
      wait: 1,
      size: 0,
      base: b[2],
    })),
  );
  const LEV = ["kommune", "fylkeskommune", "kommune og fylkeskommune", "stat"],
    LN = { kommune: "Kommune", fylkeskommune: "Fylkeskommune", "kommune og fylkeskommune": "Kommune og fylke", stat: "Stat" },
    LC = { kommune: "svc", fylkeskommune: "guide", "kommune og fylkeskommune": "form", stat: "law" };
  const svRows = DATA.services.map((s, k) => ({
    id: "s" + k,
    name: s[0],
    area: s[1],
    kind: LEV.indexOf(s[2]),
    giver: s[2],
    dep: s[3].length ? D[s[3][0]][2] : -1,
    base: s[3],
    result: s[5],
    who: s[6],
    hits: [...new Set(s[3].flatMap((i) => hits[i]))].sort((a, b) => a - b),
    color: LC[s[2]],
    size: s[3].length,
    links: [P + "service-types/" + s[4]],
    ai: 1,
  }));
  svRows.forEach((r) => (r.changed = r.hits.filter((h) => h <= TODAY).pop() ?? null));
  const GR = Object.keys(DATA.groups),
    GC = { folk: "law", fag: "reg", drift: "guide", ukjent: "mute", sak: "svc", ledelse: "in", stotte: "form" },
    ys = ["2023", "2024", "2025"],
    yd = (y) => num(y + "-12-31"),
    yOf = (t) => String(clamp(year(t) - (iso(t).endsWith("12-31") ? 0 : 1), 2023, 2025));
  const ocRows = DATA.occ.map((o) => ({
    id: "o" + o[0],
    name: o[1],
    kind: GR.indexOf(o[2]),
    group: o[2],
    years: o[3],
    dep: -1,
    hits: ys.map(yd),
    color: GC[o[2]],
    ai: 1,
    links: ["https://www.ssb.no/statbank/table/11418"],
    get size() {
      return (o[3]["2025"] || [0])[0];
    },
  }));
  const oc = (r, t, k = 0) => (r.years[yOf(t)] || [0, 0, 0])[k];
  const isAdm = (r) => DATA.groups[r.group][1];
  const RIV = {
      in: [
        ["Folk betaler direkte", "tax_people", "social_security"],
        ["Moms og avgifter", "vat", "fees"],
        ["Arbeidsgivere", "employers"],
        ["Selskaper", "tax_companies"],
        ["Staten selv", "returns", "other"],
        ["Oljefondet", "fund"],
      ],
      out: [
        ["Pensjonister", "pension"],
        ["Syke og uføre", "sick"],
        ["Barnefamilier", "families"],
        ["Arbeidssøkere og studenter", "jobless", "students"],
        ["Strøm- og bostøtte", "power", "housing"],
        ["Kommuner og fylker", "kommuner"],
        ["Sykehus", "hospitals"],
        ["Leger, tannleger, medisin", "care"],
        ["Universiteter og skoler", "schools"],
        ["Politi, Nav og resten av staten", "state"],
        ["Forsvaret", "defence"],
        ["Vei, bane og reiser", "roads"],
        ["Ukraina og andre land", "abroad"],
        ["Bedrifter og bønder", "business", "farming"],
        ["Kultur, renter og andre", "associations", "lenders", "others"],
      ],
    },
    river = ["in", "out"].flatMap((q) =>
      RIV[q].map(([n, ...ids]) => {
        const F = ids.map((i) => B[q].find((x) => x[0] === i)),
          V = ids.map((i) => B[q === "in" ? "ain" : "aout"][i]);
        return {
          id: q + ids[0],
          side: q,
          name: n,
          what:
            F.map((f) => f.length && (F.length > 1 ? f[1] + ": " : "") + f[2]).join(" ") +
            (ids[0] === "tax_people" || ids[0] === "tax_companies"
              ? " Fram til 2018 er det meste av skatten fra selskaper regnet med hos folk, for budsjettet skiller dem ikke."
              : ""),
          a: V[0].map((_, k) => V.reduce((m, v) => m + v[k], 0)),
          // The first year the budget has the tax from companies apart: the year before it holds something else, so the two are never compared
          cut: { tax_people: [2019, "Selskaper skilt ut"], tax_companies: [2019, "Skilt ut i 2019"] }[ids[0]],
        };
      }),
    );
  // Said only while it is so: these two rest on the days in the data, and a later build has other days.
  const perDay = DATA.coming.reduce((m, c) => (c[0] > TODAY && m.set(c[0], (m.get(c[0]) || 0) + 1), m), new Map()),
    topDay = (perDay.get(NY) || 0) > 0 && Math.max(...perDay.values()) === perDay.get(NY);
  const NYN = evRows.filter((r) => !r.wait && r.changed === NY).length,
    lastYear = (r) => r.hits.filter((h) => h >= YA && h <= TODAY).length,
    often = {};
  evRows.forEach((r) => {
    if (!r.wait && r.changed >= YA && r.changed <= TODAY) often[r.doc] = (often[r.doc] || new Set()).add(r.changed);
  });
  const grew = (r) => (r.years["2023"] && r.years["2025"] && r.years["2023"][0] >= 1 ? r.years["2025"][0] / r.years["2023"][0] - 1 : 0),
    bn = (L) => L.reduce((n, r) => n + (r.years["2025"] || [0])[0], 0),
    // v is in milliards. Under half a milliard it is said in millions, so that a small amount is never read as nothing.
    mrdWords = (v) => (v < 0.5 ? nf(v * 1000, v < 0.01 ? 1 : 0) + " millioner" : nf(v, v < 10 ? 1 : 0) + " milliarder"),
    support = ocRows.filter((r) => r.group === "stotte"),
    top1 = (L) => [...L].sort((a, b) => b.size - a.size)[0],
    admAll = bn(ocRows.filter(isAdm)),
    admGrew = admAll / ocRows.filter(isAdm).reduce((n, r) => n + (r.years["2023"] || [0])[0], 0) - 1,
    allGrew = bn(ocRows) / ocRows.reduce((n, r) => n + (r.years["2023"] || [0])[0], 0) - 1;
  return [
    {
      id: "tvillingen",
      name: "Tvillingen",
      title: "Hvordan henger lover, penger og tjenester sammen?",
      about:
        "Lovene står øverst. Forskrifter, veiledning, tjenester og skjemaer bygger på dem. Til venstre kommer statens penger inn, til høyre går de ut.",
      src: "Lovdata, regjeringen.no, Stortinget, DFØ og tjenesteeierne. Pengene er vedtatt budsjett for alle årene, ikke det staten faktisk brukte. KI har sortert hvem pengene går til og foreslått tjenestene.",
      rows: docRows,
      kinds: KIND.slice(0, 5),
      from: Y10,
      to: TODAY,
      min: Y20,
      max: TODAY + 369,
      river,
      riverAt: (t) => yi(year(t)),
      kpis: (rows, s) => {
        const k = yi(year(s.t)),
          py = perYear(rows);
        return [
          [
            nf(inCount(rows, s)),
            (s.from >= TODAY - 1 ? "endres fram til " + say(s.t) : "er endret siden " + say(s.from)) + ", av " + nf(rows.length),
            py.slice(Math.max(0, yi(year(s.from + 3)))),
            "law",
            Math.max(0, k - Math.max(0, yi(year(s.from + 3)))),
          ],
          [
            nf(total(B.aout, k)) + " mrd. kr",
            "går ut av statsbudsjettet i " + B.years[k],
            B.years.map((_, q) => total(B.aout, q)),
            "out",
            k,
          ],
          [nf(B.ain.fund[k]) + " mrd. kr", "hentes fra oljefondet i " + B.years[k], B.ain.fund, "in", k],
          ...(() => {
            const e = euAt(s.from, s.t),
              at = Math.max(0, e.y1 - e.y0);
            return [
              [
                nf(e.n),
                "EU-regler fra " + (e.y0 === e.y1 ? e.y0 : e.y0 + " til " + e.y1) + " er i bruk: en norsk regel viser til dem",
                e.Y.map((y) => DATA.euin[y] || 0),
                "guide",
                at,
              ],
              [
                yearOf(s.t) < euFrom() ? "–" : nf(e.w),
                yearOf(s.t) < euFrom()
                  ? bY("EU-regler som venter er bare sjekket fra {EU}")
                  : "nye EU-regler venter. Ingen norsk regel viser til dem ennå",
                e.Y.map((y) => DATA.eu.filter((q) => q[2] != null && yearOf(q[2]) === y).length),
                "dep",
                at,
              ],
            ];
          })(),
        ];
      },
      cols: [
        { h: "Type", wd: 118, v: (r) => KIND[r.kind][0] },
        {
          h: bY("Kroner i {Y}"),
          n: 1,
          wd: 156,
          mo: 1,
          ki: 1,
          v: (r) => kr(r) || null,
          f: (r) =>
            kr(r) ? nf(kr(r), kr(r) < 10 ? 1 : 0) + " mrd. " + (r.a ? (r.side === "in" ? "inn" : "ut") : r.pay[0][1] ? "ut" : "inn") : "–",
        },
        {
          h: bY("Fra {Y-1}"),
          n: 1,
          wd: 112,
          mo: 1,
          v: (r) => (kr(r) && kr0(r) ? (kr(r) / kr0(r) - 1) * 100 : null),
          f: (r) => (kr(r) && kr0(r) ? (kr(r) >= kr0(r) ? "+" : "−") + nf(Math.abs(kr(r) / kr0(r) - 1) * 100, 1) + " %" : "–"),
        },
        { h: "Endringer", n: 1, wd: 120, v: (r) => (r.i == null ? null : inPeriod(r)) },
        { h: "Venter", n: 1, wd: 102, v: (r) => (r.i == null ? null : soon[r.i] || null) },
        { h: "Sist endret", n: 1, wd: 134, v: (r) => r.changed, f: (r) => (r.changed == null ? "–" : say(r.changed)) },
        { h: "Forskrifter", n: 1, wd: 122, v: (r) => under(r, 1) || null },
        { h: "Veiledere", n: 1, wd: 118, v: (r) => under(r, 2) || null },
        {
          h: "Tjenester",
          ki: 1,
          n: 1,
          wd: 118,
          v: (r) => {
            if (r.i == null) return null;
            if (!depCol.n) {
              depCol.n = D.map(() => 0);
              surf("tjenester").rows.forEach((s) => new Set(s.base).forEach((i) => depCol.n[i]++));
            }
            return depCol.n[r.i] || null;
          },
        },
        { h: "Skjemaer", n: 1, wd: 114, v: (r) => under(r, 4) || null },
        { h: "Ord", n: 1, wd: 98, v: (r) => (r.i != null && DATA.wc[r.i]) || null },
        { h: "Departement", v: (r) => (r.a ? "–" : depName(r.dep)) },
        { h: "Står under", n: 1, off: 1, v: (r) => r.size },
        { h: "Bygger på", n: 1, off: 1, v: (r) => (r.i == null ? null : up[r.i].length) },
        { h: "Nummer", off: 1, v: (r) => (r.i != null && r.kind < 2 ? D[r.i][4] : "–") },
        SOURCE,
      ],
      sort: -2,
      geo: ["own", "rt", "rtsum", "adm", "old", "people", "local", "net_operating_result", "free_reserve"],
      views: [
        ["Pyramide", "pyramid", "Hver prikk er en rad i tabellen. De som er endret i perioden, lyser."],
        ["Flater", "tree", "Trykk på en flate for å gå inn i den."],
        ["Departement", "groups", "Prikkene er samlet etter departement."],
        ["Fordeling", "bars", "Hvor mange hvert departement har. Den sterke delen er endret i perioden."],
        ["Kart", "map", "Velg en kommune på kartet, så viser tabellen det som gjelder der."],
      ],
      group: (r) => depName(r.dep),
      facts: (r) => [
        ["Type", KIND[r.kind][0]],
        ...(nextLaw(r.i) ? [["Ny lov med samme navn", "Vedtatt, men ikke i kraft"]] : []),
        ["Departement", depName(r.dep)],
        ["Står under", nf(r.size) + " dokumenter"],
        ["Sist endret", r.changed == null ? "Ikke oppgitt" : say(r.changed)],
      ],
      lists: (r) => [
        ["Ny lov med samme navn, ikke i kraft", [nextLaw(r.i)].filter(Boolean).map(([j]) => docRows[j])],
        ["Bygger på", up[r.i].map((j) => docRows[j])],
        ["Står under", down[r.i].map((j) => docRows[j])],
      ],
      actions: [
        {
          id: "euv",
          name: () => nf(DATA.eu.length) + " EU-regler venter på Norge",
          rows: (r) => r.i != null && (euBase.s ||= new Set(DATA.eu.flatMap((e) => e[4]))).has(r.i),
          fact: (L) =>
            nf(DATA.eu.length) +
            bY(" EU-regler fra {EU} til nå er ikke nevnt i noen norsk regel. De berører ") +
            nf(L.length) +
            " norske lover og forskrifter. " +
            nf(DATA.euj) +
            " av dem er tatt opp i en beslutning i EØS-komiteen.",
          read: "Når EU endrer en regel Norge har tatt inn, blir den norske regelen gammel til den også endres. Noen av reglene kan være uten betydning for Norge.",
          ask: "Start med de " + nf(DATA.euj) + " som EØS-komiteen har behandlet, og spør departementet når den norske regelen endres.",
        },
        {
          id: "bredt",
          name: (L) => nf(L.length) + " endrede lover treffer bredt",
          rows: (r) => r.kind === 0 && r.size >= 100 && lastYear(r) > 0,
          span: [YA, TODAY],
          fact: (L) =>
            nf(L.length) + " lover er endret de siste tolv månedene og har minst 100 forskrifter, veiledere eller skjemaer under seg.",
          read: "Når loven øverst endres, kan det som står under, bli feil uten at noen merker det.",
          why: (r) => "Loven er endret de siste tolv månedene, og " + nf(r.size) + " dokumenter hører til den.",
          ask: "Velg en lov, og gå gjennom veiledere og skjemaer som bygger på den.",
        },
        {
          id: "gamle",
          name: (L) => nf(L.length) + " forskrifter er ikke endret på 30 år",
          rows: (r) => r.kind === 1 && unchanged30(r),
          fact: (L) =>
            nf(L.length) + " forskrifter som fortsatt ligger hos Lovdata, ble laget eller sist endret før " + iso(OLD).slice(0, 4) + NODAY,
          read: "Mange kan være fullført eller ute av bruk. Det gjør regelverket større enn det trenger å være.",
          ask: "Be departementet si hvilke som fortsatt trengs. Vi vet ikke om de er i bruk.",
        },
        {
          id: "nyttar",
          name: (L) => nf(L.length) + " lover og forskrifter endres 1. januar",
          rows: (r) => r.hits.includes(NY),
          span: [YA, NY + 30],
          fact: (L) => nf(L.length) + " lover og forskrifter har vedtatte endringer som gjelder fra " + NYW() + ".",
          read: topDay ? "Ingen annen dag framover i dataene har så mange." : "Mange regler skifter samtidig ved årsskiftet.",
          ask: "Filtrer på departementet ditt, og merk det som angår dere.",
        },
        {
          id: "drift",
          idea: 1,
          name: () => {
            const o = DATA.depadm[S.dep === "" ? "" : depName(+S.dep)];
            return o
              ? "Departementet bruker " + nf(o[1]) + " millioner på seg selv"
              : "Staten bruker " +
                  nf(Object.values(DATA.depadm).reduce((n, x) => n + x[1], 0) / 1000, 1) +
                  " milliarder på å drive departementene";
          },
          fact: () => {
            const n = S.dep === "" ? "" : depName(+S.dep),
              o = DATA.depadm[n];
            return o
              ? n +
                  " har " +
                  nf(o[1]) +
                  bY(" millioner kroner til egen drift i {Y}, mot ") +
                  nf(o[0]) +
                  bY(" i {Y-1}.") +
                  (n.startsWith("Utenriks") ? " Ambassadene er med." : "") +
                  " Etatene under har " +
                  nf((o[3] - o[1]) / 1000, 1) +
                  " milliarder til drift."
              : "Det er driften av de " +
                  depN() +
                  bY(" departementene i {Y}. ") +
                  (() => {
                    const [n, x] = Object.entries(DATA.depadm).sort((a, b) => b[1][1] - a[1][1])[0],
                      all = Object.values(DATA.depadm).reduce((m, y) => m + y[1], 0);
                    return (
                      n + " står for " + nf((x[1] / all) * 100) + " prosent" + (n.startsWith("Utenriks") ? ", med ambassadene. " : ". ")
                    );
                  })() +
                  "Etatene under har " +
                  nf(Object.values(DATA.depadm).reduce((n, x) => n + x[3] - x[1], 0) / 1000) +
                  " milliarder til drift. Velg et departement for å se tallene der.";
          },
          src: ["Statsbudsjettet 2027", "https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/Vedtak/Sak/?did=40037588&p=200447"],
          read: "Drift er lønn, lokaler og IT. Noe av det er likt arbeid i alle virksomheter. Summen er et sted å lete, ikke en mulig innsparing.",
          ask: "Sammenlign to eller tre like etater, og se hvem som løser det samme med mindre arbeid.",
        },
      ],
    },
    {
      id: "lovendringer",
      name: "Lovendringer",
      title: "Hva endres i lovene, og når?",
      about:
        nf(DATA.coming.filter((c) => c[0] === NY).length) +
        " vedtatte endringer begynner å gjelde " +
        NYW() +
        ". Velg en periode for å se hva som er endret, og hva som kommer.",
      src:
        "Lovdatas åpne filer, Norsk Lovtidend. " +
        DATA.coming.filter((c) => c[0] == null).length +
        " vedtatte endringer uten dag er ikke med.",
      rows: evRows,
      kinds: [...KIND.slice(0, 2), ["Nye EU-regler", "guide"], ["Forslag i Stortinget", "svc"]],
      from: Y10,
      to: TODAY,
      min: Y20,
      max: TODAY + 369,
      only: 1,
      kpis: (rows, s) => {
        const k = yi(year(s.t)),
          ok = (q) => DATA.stack.filter((l) => l[2][q] != null).length,
          sec = (q) => DATA.stack.reduce((n, l) => n + l[3][q], 0),
          A = DATA.stack[0][2].map((_, q) => q), // the laws at the end of each year, the first of them the year before the money begins
          y0 = B.years[0] - 1,
          py = perYear(rows);
        const q = Math.min(A.length - 1, k + 1);
        return [
          [nf(rows.filter((r) => inP(r, s)).length), "endringer siden " + say(s.from), py, "reg", Math.min(py.length - 1, k)],
          [nf(ok(q)), "lover gjaldt ved slutten av " + (y0 + q) + ", " + change(ok(0), ok(q)) + " siden " + y0, A.map(ok), "law", q],
          ["minst " + nf(sec(q)), "paragrafer, i lover vi har teksten til", A.map(sec), "guide", q],
        ];
      },
      cols: [
        { h: "Hva skjer", v: (r) => r.what },
        { h: "Type", v: (r) => (r.wait ? (r.kind === 2 ? "EU-regel" : "Lovforslag") : KIND[r.kind][0]) },
        { ...depCol, ...DEPG },
        { h: "Endringen kom fra", v: (r) => (r.origin == null ? "–" : FROM[r.origin]) },
        { h: "Dag", n: 1, v: (r) => r.changed, f: (r) => (r.changed == null ? "Venter" : say(r.changed)) },
        { h: "Endret av", off: 1, v: (r) => (r.act ? r.act.replace("law:", "lov ").replace("forskrift:", "forskrift ") : "–") },
        { h: "Vedtatt i EU", n: 1, off: 1, v: (r) => r.adopted ?? null, f: (r) => (r.adopted == null ? "–" : say(r.adopted)) },
        SOURCE,
      ],
      sort: 4,
      geo: ["own", "local", "old", "rt"],
      views: [
        ["Kalender", "calendar", "Hver § er en endring, på måneden den begynte eller begynner å gjelde."],
        [
          "Stabel",
          "stack",
          "Hver strek er en lov. Jo bredere, jo mer tekst. Hvert felt er en paragraf. Lyse er endret, grønne er nye. Gult viser til EU-regler.",
        ],
        ["Departement", "groups", "Endringene i perioden, etter departement."],
        ["Fordeling", "bars", "Hvilke departementer endrer mest i perioden?"],
        ["Kart", "map", "Velg en kommune på kartet, så viser tabellen det som gjelder der."],
      ],
      group: (r) => depName(r.dep),
      facts: (r) => [
        ["Hva skjer", r.what],
        ["Dag", r.wait ? (r.adopted ? "Vedtatt i EU " + say(r.adopted) : "Ikke vedtatt") : say(r.changed)],
        ["Departement", depName(r.dep) + (r.guess && r.dep >= 0 ? " (gjettet av et program)" : "")],
        ["Kom fra", r.origin == null ? "Ikke lest" : FROM[r.origin]],
        ["Endret av", r.wait ? "Venter" : r.act ? r.act.replace("law:", "lov ").replace("forskrift:", "forskrift ") : "Ikke oppgitt"],
      ],
      lists: (r) =>
        r.wait
          ? [["Norske regler den kan berøre", r.base.map((j) => docRows[j])]]
          : [["Andre endringer i samme dokument", evRows.filter((x) => x.doc === r.doc && x !== r).reverse()]],
      actions: [
        {
          id: "nyttar",
          name: (L) => nf(L.length) + " endringer begynner å gjelde 1. januar",
          rows: (r) => r.changed === NY,
          span: [YA, NY + 59],
          fact: (L) =>
            nf(L.length) +
            " vedtatte endringer i " +
            nf(new Set(L.map((r) => r.doc)).size) +
            " lover og forskrifter gjelder fra " +
            NYW() +
            "." +
            (NY > TODAY ? " Det er om " + nf(NY - TODAY) + (NY - TODAY === 1 ? " dag." : " dager.") : ""),
          read: (topDay ? "Ingen annen dag framover har flere. " : "") + "De som ikke er forberedt, får dårlig tid.",
          ask: "Velg departement eller søk på fagfeltet ditt, og sjekk hva dere må endre før nyttår.",
        },
        {
          id: "eu",
          name: (L) => nf(L.length) + " EU-regler har ventet i over et halvt år",
          rows: (r) => r.wait && r.kind === 2 && r.adopted < TODAY - 180,
          fact: (L) =>
            nf(L.length) +
            " av " +
            nf(DATA.eu.length) +
            " nye EU-regler ble vedtatt for mer enn et halvt år siden. Ingen norsk lov eller forskrift i dataene nevner dem.",
          read: "Noen gjelder ikke Norge, eller er på vei. For resten kan norske virksomheter møte krav som ikke står i norsk regelverk ennå.",
          ask: "Se listen for ditt fagfelt, og spør departementet om status.",
        },
        {
          id: "ofte",
          name: (L) => nf(new Set(L.map((r) => r.doc)).size) + " regelverk ble endret fem ganger eller mer",
          rows: (r) => !r.wait && r.changed >= YA && r.changed <= TODAY && (often[r.doc]?.size || 0) >= 5,
          span: [YA, TODAY],
          fact: (L) =>
            nf(new Set(L.map((r) => r.doc)).size) + " lover og forskrifter fikk endringer på minst fem ulike dager det siste året.",
          read: "Det er tungt å følge for dem som skal bruke reglene. Noen av dem, som priser og grenseverdier, må endres ofte.",
          ask: "Se om endringene kunne vært samlet på færre datoer.",
        },
      ],
    },
    {
      id: "tjenester",
      name: "Tjenester",
      title: "Hvilke tjenester gir det offentlige, og hvilke regler bygger de på?",
      about: "Tidslinjen viser når reglene bak en tjeneste ble endret. En tjeneste lyser når minst én av reglene er endret i perioden.",
      src: "Tjenestene er foreslått av KI fra lover, offentlige nettsider og Regel-IDE.",
      rows: svRows,
      kinds: LEV.map((l) => [LN[l], LC[l]]),
      kindLabel: "Hvem gir tjenesten",
      area: (r) => r.area,
      from: Y10,
      to: TODAY,
      min: Y20,
      max: TODAY + 369,
      kpis: (rows, s) => [
        [nf(rows.length), "tjenester i utvalget", null, "svc"],
        [
          nf(inCount(rows, s)),
          "har fått endrede regler i perioden",
          perYear(rows).map((_, y) => rows.filter((r) => r.hits.some((h) => year(h) === B.years[0] + y)).length),
          "law",
          yi(year(s.t)),
        ],
        [nf(new Set(rows.map((r) => r.area)).size), "områder", null, "guide"],
      ],
      cols: [
        { h: "Område", v: (r) => r.area },
        { h: "Hvem gir den", v: (r) => LN[r.giver] },
        { h: "Hvem er den for", v: (r) => r.who || "–" },
        { h: "Regler", n: 1, v: (r) => r.size },
        { h: "Regler sist endret", n: 1, v: (r) => r.changed, f: (r) => (r.changed == null ? "–" : say(r.changed)) },
        { h: "Hva den gir", off: 1, v: (r) => r.result || "–" },
        { h: "Departement", v: (r) => depName(r.dep) },
        { h: "Regelendringer i perioden", n: 1, off: 1, v: (r) => inPeriod(r) },
        SOURCE,
        { h: "Endres 1. januar", off: 1, wd: 240, v: (r) => changedNY(r) || "–" },
      ],
      sort: 3,
      geo: [...COSTS(), "adm", "old", "people", "rt"],
      views: [
        ["Område", "groups", "Hver prikk er en tjeneste. Den lyser når reglene er endret i perioden."],
        ["Fordeling", "bars", "Hvor mange tjenester hvert område har. Den sterke delen har fått endrede regler."],
        ["Kalender", "calendar", "Når ble reglene bak tjenestene endret?"],
        ["Kart", "map", ""],
      ],
      group: (r) => r.area,
      facts: (r) => [
        ["Område", r.area],
        ["Gis av", LN[r.giver]],
        ["For", r.who || "Ikke oppgitt"],
        ["Gir", r.result || "Ikke oppgitt"],
      ],
      lists: (r) => [["Reglene den bygger på", r.base.map((j) => docRows[j])]],
      mark: [
        "KI har foreslått tjenestene",
        "KI har funnet tjenestene i lover, på offentlige nettsider og i Regel-IDE. Lovene og datoene er kildenes egne.",
        WHEN,
        MIXED,
      ],
      actions: [
        {
          id: "nyttar",
          name: (L) => nf(L.length) + " tjenester får endrede regler 1. januar",
          rows: (r) => r.hits.includes(NY),
          span: [YA, NY + 30],
          fact: (L) => nf(L.length) + " tjenester bygger på minst én lov eller forskrift som endres " + NYW() + ".",
          read: "Endringen kan gjelde en annen del av regelen enn den tjenesten bruker. Men her er sjansen størst for at nettsider, skjemaer og vedtaksmaler er utdaterte etter nyttår.",
          why: (r) => "Endres " + say(NY) + ": " + changedNY(r) + ".",
          ask: "Velg tjenestene dere har ansvar for, og sjekk tekst og skjemaer før endringen gjelder.",
        },
        {
          id: "uro",
          name: (L) => nf(L.length) + " tjenester har fått endrede regler mange ganger i år",
          rows: (r) => lastYear(r) >= 5,
          span: [YA, TODAY],
          fact: (L) => "Reglene bak " + nf(L.length) + " tjenester er endret på minst fem ulike dager de siste tolv månedene.",
          read: "Hyppige endringer gjør det vanskelig å holde veiledning og systemer oppdatert.",
          ask: "Se om endringene kan samles på faste datoer, eller om én ansvarlig bør følge dem.",
        },
        {
          id: "utenregel",
          name: (L) => nf(L.length) + " tjenester mangler regel i dataene",
          rows: (r) => !r.size,
          fact: (L) => "Vi har ikke knyttet " + nf(L.length) + " tjenester til en lov eller forskrift.",
          read: "Noen er frivillige tilbud uten egen hjemmel. For andre kan koblingen mangle hos oss.",
          ask: "Be en fagperson avgjøre om tjenesten er lovpålagt eller frivillig. Det avgjør om den kan endres.",
        },
        // Left out when the build has no amount for it.
        bn(support) > 0 && {
          id: "stotte",
          idea: 1,
          name: () => "Kontor, økonomi, personal og IT koster " + mrdWords(bn(support)),
          fact: () =>
            "Det er lønnen til " +
            nf(support.reduce((n, r) => n + (r.years["2025"] || [0, 0])[1], 0)) +
            " årsverk i stat, fylker og kommuner i 2025. All administrasjon koster " +
            mrdWords(admAll) +
            ".",
          src: ["SSB, tabell 11418", "https://www.ssb.no/statbank/table/11418"],
          read: "Bak nesten hver tjeneste ligger det samme arbeidet: søknad, vedtak, arkiv, regnskap. SSB sier ikke hvor mye som hører til hver tjeneste.",
          ask: "Velg tre tjenester som ligner, og kartlegg hvor mye tid som går til saksbehandling i dag.",
        },
      ].filter(Boolean),
    },
    {
      id: "administrasjon",
      name: "Administrasjon",
      title: "Hvor mye av lønnen er administrasjon?",
      about: "Prikkene er yrker i det offentlige, så store som lønnen deres. Summen er området vi kan lete i, ikke en mulig innsparing.",
      src: "SSB tabell 11418, 09174 og 14668, tre år. KI har sortert yrkene i grupper.",
      rows: ocRows,
      kinds: GR.map((g) => [DATA.groups[g][0], GC[g]]),
      kindLabel: "Hva slags arbeid",
      noDep: 1,
      yearly: ys,
      from: yd("2023"),
      to: yd("2025"),
      min: yd("2023"),
      max: yd("2025"),
      kpis: (rows, s) => {
        const f = (t, test, k = 0) => rows.filter(test).reduce((n, r) => n + oc(r, t, k), 0),
          all = () => true,
          q = ys.indexOf(yOf(s.t));
        return [
          [
            nf(f(s.t, isAdm)) + " mrd. kr",
            "administrasjon i " + yOf(s.t) + (q ? ", " + change(f(yd("2023"), isAdm), f(s.t, isAdm)) + " siden 2023" : ""),
            ys.map((y) => f(yd(y), isAdm)),
            "svc",
            q,
          ],
          [
            nf((f(s.t, isAdm) / (f(s.t, all) || 1)) * 100) + " %",
            "av lønnen i utvalget",
            ys.map((y) => f(yd(y), isAdm) / (f(yd(y), all) || 1)),
            "in",
            q,
          ],
          [nf(f(s.t, isAdm, 1)), "årsverk i administrasjon", ys.map((y) => f(yd(y), isAdm, 1)), "form", q],
        ];
      },
      cols: [
        { h: "Gruppe", v: (r) => DATA.groups[r.group][0] },
        { h: "Årsverk", n: 1, v: (r) => oc(r, S.t, 1) },
        { h: "Milliarder kroner", n: 1, v: (r) => oc(r, S.t), f: (r) => nf(oc(r, S.t), 1) },
        {
          h: "Endring siden 2023",
          n: 1,
          v: (r) => (r.years["2023"] && r.years["2023"][0] ? oc(r, S.t) / r.years["2023"][0] - 1 : -9),
          f: (r) => (r.years["2023"] && r.years["2023"][0] ? change(r.years["2023"][0], oc(r, S.t)) : "–"),
        },
        { h: "I staten, milliarder", n: 1, off: 1, v: (r) => oc(r, S.t, 2), f: (r) => nf(oc(r, S.t, 2), 1) },
        {
          h: "I kommuner og fylker, milliarder",
          n: 1,
          off: 1,
          v: (r) => oc(r, S.t) - oc(r, S.t, 2),
          f: (r) => nf(oc(r, S.t) - oc(r, S.t, 2), 1),
        },
        {
          h: "Kroner per årsverk",
          n: 1,
          off: 1,
          v: (r) => (oc(r, S.t, 1) ? (oc(r, S.t) * 1e9) / oc(r, S.t, 1) : 0),
          f: (r) => (oc(r, S.t, 1) ? nf(Math.round((oc(r, S.t) * 1e6) / oc(r, S.t, 1)) * 1000) : "–"),
        },
        SOURCE,
      ],
      sort: 2,
      geo: ["adm", "rt", "people"],
      views: [
        ["Arbeidet", "bubbles", "Yrkene samlet etter hva slags arbeid det er. Størrelsen er lønn."],
        ["Fordeling", "bars", "Lønn i milliarder kroner for hver gruppe."],
        ["Kart", "map", ""],
      ],
      group: (r) => DATA.groups[r.group][0],
      weight: oc,
      unit: " mrd. kr",
      facts: (r) => [
        ["Gruppe", DATA.groups[r.group][0]],
        ...ys.filter((y) => r.years[y]).map((y) => [y, nf(r.years[y][0], 1) + " mrd. kr, " + nf(r.years[y][1]) + " årsverk"]),
      ],
      lists: (r) => [["Andre yrker i gruppen", ocRows.filter((x) => x.group === r.group && x !== r).sort((a, b) => b.size - a.size)]],
      mark: [
        "KI har sortert yrkene",
        "KI har plassert hvert yrke i en gruppe. Lønn og årsverk er SSBs egne tall.",
        "27. desember 2026",
        OPUS,
      ],
      actions: [
        {
          id: "storst",
          name: () => "Ett yrke er " + nf((top1(ocRows.filter(isAdm)).size / admAll) * 100) + " % av administrasjonen",
          rows: (r) => r === top1(ocRows.filter(isAdm)),
          fact: (L) => "«" + L[0].name + "» kostet " + nf(L[0].size) + " av " + nf(admAll) + " milliarder kroner i administrasjon i 2025.",
          read: "Navnet rommer alt fra vedtak til utredning og tilsyn. Uten å vite hva de gjør, vet vi ikke hvor digitalisering hjelper.",
          ask: "Kartlegg hva arbeidstiden går til i noen få virksomheter før noen setter mål for hele gruppen.",
        },
        {
          id: "vekst",
          name: (L) => nf(L.length) + " administrative yrker vokser raskt",
          rows: (r) => isAdm(r) && grew(r) > 0.2,
          fact: (L) =>
            "Lønnen i " +
            nf(L.length) +
            " administrative yrker har økt mer enn 20 prosent siden 2023. All administrasjon økte " +
            nf(admGrew * 100) +
            " prosent, og all lønn " +
            nf(allGrew * 100) +
            " prosent.",
          read: "Veksten kan være ønsket, som flere IT-folk, eller et tegn på nye krav til rapportering. Tallene er ikke justert for lønnsvekst.",
          ask: "Spør hvilke oppgaver veksten skal løse, og om de erstatter noe annet.",
        },
        {
          id: "kontor",
          name: (L) => "Kontor, økonomi, personal og IT koster " + mrdWords(bn(L)),
          rows: (r) => r.group === "stotte",
          fact: (L) =>
            nf(L.length) + " yrker med til sammen " + nf(L.reduce((n, r) => n + (r.years["2025"] || [0, 0])[1], 0)) + " årsverk i 2025.",
          read: "Dette er mye likt arbeid i alle virksomheter. Derfor er det et naturlig sted å lete etter felles løsninger. Summen er ikke en mulig innsparing.",
          ask: "Sammenlign to eller tre like virksomheter, og se hvem som løser det samme med mindre arbeid.",
        },
      ],
    },
  ];
}
