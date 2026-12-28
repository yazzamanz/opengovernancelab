{
  const $ = (i) => document.getElementById(i),
    el = (t, a = {}, ...k) => {
      const e = document.createElement(t);
      for (const [n, v] of Object.entries(a))
        if (v != null && v !== false) typeof v === "function" ? e.addEventListener(n.slice(2), v) : e.setAttribute(n, v);
      e.append(...k.flat(3).filter((x) => x != null && x !== false));
      return e;
    },
    nf = (n, d = 0) => n.toLocaleString("nb-NO", { maximumFractionDigits: d }).replace(/\u00a0/g, " "),
    calm = matchMedia("(prefers-reduced-motion:reduce)").matches,
    clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const T0 = Date.UTC(2014, 0, 1),
    iso = (d) => new Date(T0 + d * 864e5).toISOString().slice(0, 10),
    num = (s) => Math.round((Date.parse(s) - T0) / 864e5),
    M = ["januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember"],
    say = (d) => {
      const x = new Date(T0 + d * 864e5);
      return x.getUTCDate() + ". " + M[x.getUTCMonth()] + " " + x.getUTCFullYear();
    },
    TODAY = num("2026-12-28"),
    YA = num("2025-12-29"),
    Y20 = num("2006-12-29"),
    Y10 = num("2016-12-29");
  const KIND = [
      ["Lov", "law"],
      ["Forskrift", "reg"],
      ["Veiledning", "guide"],
      ["Tjeneste", "svc"],
      ["Skjema", "form"],
      ["Løsning", "sol"],
      ["Penger", "out"],
    ],
    P = "https://forvaltningstvilling.no/#",
    FROM = ["Stortinget", "Et departement", "EU"],
    G = Math.PI * (3 - Math.sqrt(5)),
    out = (u, w) => el("a", { href: u, target: "_blank", rel: "noopener" }, w + " ↗");
  let DATA, DEP;
  const depName = (i) =>
    i < 0
      ? "Uten departement"
      : DEP[i] +
        (/ministeren|Stortinget/.test(DEP[i]) ? "" : DEP[i].endsWith("s") || /ings$/.test(DEP[i]) ? "departementet" : "departementet");
  const hrefs = (d) =>
    d[1] < 2
      ? [
          P + (d[1] ? "forskrift/" : "lov/") + d[4],
          "https://lovdata.no/dokument/" + (d[5] || (d[1] ? "SF" : "NL")) + (d[1] ? "/forskrift/" : "/lov/") + d[4].replace(/-0$/, ""),
        ]
      : [null, d[5] || null];
  /* ---- The four surfaces. Each gives only its words, its rows, its key figures and its pictures. The frame does the rest. ---- */
  const inPeriod = (r) => r.hits.filter((h) => h >= S.from && h <= S.t).length,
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
    const docRows = D.map((d, i) => ({
      id: "d" + i,
      i,
      name: d[0],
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
    const yi = (y) => clamp(y - 2014, 0, 13),
      year = (t) => new Date(T0 + t * 864e5).getUTCFullYear(),
      B = DATA.money,
      total = (o, k) => Object.values(o).reduce((n, a) => n + a[k], 0);
    const perYear = (rows) => {
      const a = Array(13).fill(0);
      rows.forEach((r) =>
        r.hits.forEach((h) => {
          const y = year(h) - 2014;
          if (y >= 0 && y < 13) a[y]++;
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
        name: d[0],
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
        dep: e[4].length ? D[e[4][0]][2] : -1,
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
                ? " Fram til 2018 er det meste av skatten fra selskaper regnet med hos folk, for regnskapet skiller dem ikke."
                : ""),
            a: V[0].map((_, k) => V.reduce((m, v) => m + v[k], 0)),
          };
        }),
      );
    const NYN = evRows.filter((r) => !r.wait && r.changed === num("2027-01-01")).length,
      NY = num("2027-01-01"),
      lastYear = (r) => r.hits.filter((h) => h >= YA && h <= TODAY).length,
      often = {};
    evRows.forEach((r) => {
      if (!r.wait && r.changed >= YA && r.changed <= TODAY) often[r.doc] = (often[r.doc] || new Set()).add(r.changed);
    });
    const grew = (r) => (r.years["2023"] && r.years["2025"] && r.years["2023"][0] >= 1 ? r.years["2025"][0] / r.years["2023"][0] - 1 : 0),
      bn = (L) => L.reduce((n, r) => n + (r.years["2025"] || [0])[0], 0),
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
        src: "Lovdata, regjeringen.no, Stortinget, DFØ og tjenesteeierne. Pengene for 2026 og 2027 er vedtatt budsjett, årene før er regnskap. KI har sortert hvem pengene går til og foreslått tjenestene.",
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
              "er endret siden " + say(s.from) + ", av " + nf(rows.length),
              py.slice(Math.max(0, yi(year(s.from + 3)))),
              "law",
              Math.max(0, k - Math.max(0, yi(year(s.from + 3)))),
            ],
            [
              nf(total(B.aout, k)) + " mrd. kr",
              "går ut av statsbudsjettet i " + (2014 + k),
              B.years.map((_, q) => total(B.aout, q)),
              "out",
              k,
            ],
            [nf(B.ain.fund[k]) + " mrd. kr", "hentes fra oljefondet i " + (2014 + k), B.ain.fund, "in", k],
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
                  s.t < num("2024-01-01") ? "–" : nf(e.w),
                  s.t < num("2024-01-01")
                    ? "EU-regler som venter er bare sjekket fra 2024"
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
            h: "Kroner i 2027",
            n: 1,
            wd: 156,
            mo: 1,
            ki: 1,
            v: (r) => kr(r) || null,
            f: (r) =>
              kr(r)
                ? nf(kr(r), kr(r) < 10 ? 1 : 0) + " mrd. " + (r.a ? (r.side === "in" ? "inn" : "ut") : r.pay[0][1] ? "ut" : "inn")
                : "–",
          },
          {
            h: "Fra 2026",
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
          ["Departement", depName(r.dep)],
          ["Står under", nf(r.size) + " dokumenter"],
          ["Sist endret", r.changed == null ? "Ikke oppgitt" : say(r.changed)],
        ],
        lists: (r) => [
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
              " EU-regler fra 2024 til nå er ikke nevnt i noen norsk regel. De berører " +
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
            ask: "Velg en lov, og gå gjennom veiledere og skjemaer som bygger på den.",
          },
          {
            id: "gamle",
            name: (L) => nf(L.length) + " forskrifter er ikke endret på 30 år",
            rows: (r) => r.kind === 1 && r.changed != null && r.changed < num("1997-01-01"),
            fact: (L) => nf(L.length) + " forskrifter som fortsatt ligger hos Lovdata, ble laget eller sist endret før 1997.",
            read: "Mange kan være fullført eller ute av bruk. Det gjør regelverket større enn det trenger å være.",
            ask: "Be departementet si hvilke som fortsatt trengs. Vi vet ikke om de er i bruk.",
          },
          {
            id: "nyttar",
            name: (L) => nf(L.length) + " lover og forskrifter endres 1. januar",
            rows: (r) => r.hits.includes(NY),
            span: [YA, num("2027-01-31")],
            fact: (L) => nf(L.length) + " lover og forskrifter har vedtatte endringer som gjelder fra 1. januar 2027.",
            read: "Det er den største enkeltdagen framover i dataene.",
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
                    " millioner kroner til egen drift i 2027, mot " +
                    nf(o[0]) +
                    " i 2026." +
                    (n.startsWith("Utenriks") ? " Ambassadene er med." : "") +
                    " Etatene under har " +
                    nf((o[3] - o[1]) / 1000, 1) +
                    " milliarder til drift."
                : "Det er driften av de 16 departementene i 2027. Nesten halvparten er Utenriksdepartementet, som driver ambassadene. Etatene under har " +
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
          nf(DATA.coming.filter((c) => c[4] === "2027-01-01").length) +
          " vedtatte endringer begynner å gjelde 1. januar 2027. Velg en periode for å se hva som er endret, og hva som kommer.",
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
            A = [...Array(14).keys()].slice(0, 14);
          const q = Math.min(13, k + 1);
          return [
            [nf(rows.filter((r) => inP(r, s)).length), "endringer siden " + say(s.from), perYear(rows), "reg", Math.min(12, k)],
            [
              nf(ok(q)),
              "lover gjaldt ved slutten av " + Math.min(2026, 2014 + k) + ", " + change(ok(0), ok(q)) + " siden 2013",
              A.map(ok),
              "law",
              q,
            ],
            ["minst " + nf(sec(q)), "paragrafer, i lover vi har teksten til", A.map(sec), "guide", q],
          ];
        },
        cols: [
          { h: "Hva skjer", v: (r) => r.what },
          { h: "Type", v: (r) => (r.wait ? (r.kind === 2 ? "EU-regel" : "Lovforslag") : KIND[r.kind][0]) },
          depCol,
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
          ["Departement", depName(r.dep)],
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
            span: [YA, num("2027-03-01")],
            fact: (L) =>
              nf(L.length) +
              " vedtatte endringer i " +
              nf(new Set(L.map((r) => r.doc)).size) +
              " lover og forskrifter gjelder fra 1. januar 2027. Det er om " +
              (NY - TODAY) +
              " dager.",
            read: "Det er flere enn i noen annen måned framover. De som ikke er forberedt, får dårlig tid.",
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
            perYear(rows).map((_, y) => rows.filter((r) => r.hits.some((h) => year(h) === 2014 + y)).length),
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
        ],
        actions: [
          {
            id: "nyttar",
            name: (L) => nf(L.length) + " tjenester får endrede regler 1. januar",
            rows: (r) => r.hits.includes(NY),
            span: [YA, num("2027-01-31")],
            fact: (L) => nf(L.length) + " tjenester bygger på minst én lov eller forskrift som endres 1. januar 2027.",
            read: "Endringen kan gjelde en annen del av regelen enn den tjenesten bruker. Men her er sjansen størst for at nettsider, skjemaer og vedtaksmaler er utdaterte etter nyttår.",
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
          {
            id: "stotte",
            idea: 1,
            name: () => "Kontor, økonomi, personal og IT koster " + nf(bn(ocRows.filter((r) => r.group === "stotte"))) + " milliarder",
            fact: () =>
              "Det er lønnen til " +
              nf(ocRows.filter((r) => r.group === "stotte").reduce((n, r) => n + (r.years["2025"] || [0, 0])[1], 0)) +
              " årsverk i stat, fylker og kommuner i 2025. All administrasjon koster " +
              nf(admAll) +
              " milliarder.",
            src: ["SSB, tabell 11418", "https://www.ssb.no/statbank/table/11418"],
            read: "Bak nesten hver tjeneste ligger det samme arbeidet: søknad, vedtak, arkiv, regnskap. SSB sier ikke hvor mye som hører til hver tjeneste.",
            ask: "Velg tre tjenester som ligner, og kartlegg hvor mye tid som går til saksbehandling i dag.",
          },
        ],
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
        mark: ["KI har sortert yrkene", "KI har plassert hvert yrke i en gruppe. Lønn og årsverk er SSBs egne tall.", "27. desember 2026"],
        actions: [
          {
            id: "storst",
            name: () => "Ett yrke er " + nf((top1(ocRows.filter(isAdm)).size / admAll) * 100) + " % av administrasjonen",
            rows: (r) => r === top1(ocRows.filter(isAdm)),
            fact: (L) =>
              "«" + L[0].name + "» kostet " + nf(L[0].size) + " av " + nf(admAll) + " milliarder kroner i administrasjon i 2025.",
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
            name: (L) => "Kontor, økonomi, personal og IT koster " + nf(bn(L)) + " milliarder",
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
  /* ---- The kommuner and the bydeler. The figure on the map is chosen at left, and the years of the timeline are the years that figure has. ---- */
  const SSBt = (n) => ["SSB, tabell " + n, "https://www.ssb.no/statbank/table/" + n],
    HD = (k) => ["Helsedirektoratet", "https://statistikk.fhi.no/nokkel/" + k],
    KSS = ["Norsk klimaservicesenter", "https://klimaservicesenter.no/kss/klimaprofiler/kommunevise-klimaprofiler"];
  const makeMeas = () =>
    [
      ["old", "Andel som er 80 år eller eldre", "%", 1, "SSBs framskriving, hovedalternativet. 2026 er registrert.", SSBt("14746")],
      ["people", "Endring i folketallet siden 2026", "%", 1, "SSBs framskriving, hovedalternativet.", SSBt("14746")],
      ["free_reserve", "Disposisjonsfond, andel av driftsinntektene", "%", 1, "Pengene kommunen har å gå på.", SSBt("12143")],
      [
        "net_operating_result",
        "Netto driftsresultat, andel av driftsinntektene",
        "%",
        1,
        "Under null betyr at kommunen brukte mer enn den fikk inn.",
        SSBt("12143"),
      ],
      ["net_loan_debt", "Netto lånegjeld, andel av driftsinntektene", "%", 0, "", SSBt("12143")],
      ["care", "Omsorg, kroner per innbygger", "kr", 0, "Hjemmetjenester, institusjon og aktivisering, netto.", SSBt("12367")],
      [
        "grant",
        "Rammetilskudd 2027: endret i Stortinget, kroner per innbygger",
        "kr",
        0,
        "Endringen fra forslaget til vedtatt budsjett.",
        [
          "Rundskriv H-3/26, vedlegg 1",
          "https://www.regjeringen.no/no/dokumenter/rundskriv-h-326-statsbudsjettet-for-2027-det-okonomiske-opplegget-for-kommuner-og-fylkeskommuner/id3198347/",
        ],
      ],
      [
        "fh-low-income-children",
        "Barn i familier med lav inntekt",
        "%",
        1,
        "Under 60 prosent av medianen i landet, tre år samlet.",
        HD("8kNzs8MeNNeJ5gk-p1j3dqxCt7HfwRqSsza0FgfXpnA"),
      ],
      [
        "fh-neet",
        "Unge som verken er i jobb eller utdanning",
        "%",
        1,
        "15–29 år. I små kommuner svinger tallet mye.",
        HD("AxRkSGHxtZ2lotKnKrFgytCPzQicw7TvsS60NYQzjmI"),
      ],
      [
        "fh-living-alone-75",
        "Eldre som bor alene",
        "%",
        1,
        "75 år og over. Å bo alene er ikke det samme som å være ensom.",
        HD("O-8MDGl8eJ346ybzlnQqnpczy1g4Jak-o2puzTt1vt0"),
      ],
      [
        "fh-loneliness",
        "Ungdommer som er mye plaget av ensomhet",
        "%",
        1,
        "Fra Ungdata, som kommunene ikke har hvert år.",
        HD("TJ2C40t6vUWQoE1Hkb6aCHgVxcKi_FIsx1kDkPGkplU"),
      ],
      [
        "climate-sea-level",
        "Havet stiger fram mot 2100",
        "cm",
        0,
        "Beregnet for høye utslipp. Usikkerheten er stor. Kommuner uten kyst har ikke tall.",
        KSS,
      ],
      ["climate-precipitation", "Økt nedbør over året, mot slutten av århundret", "%", 0, "Beregnet for høye utslipp.", KSS],
      [
        "ros",
        "Året for siste risiko- og sårbarhetsanalyse",
        "år",
        0,
        "Det kommunen har svart DSB i 2026.",
        ["DSB", "https://www.dsb.no/ros-og-beredskap/kommuner/kommuneundersokelsen/"],
      ],
      ["b-old", "Andel som er 80 år eller eldre", "%", 1, "", SSBt("10826")],
      ["b-small", "Andel som er 0–5 år", "%", 1, "", SSBt("10826")],
      ["b-school", "Andel som er 6–15 år", "%", 1, "", SSBt("10826")],
      ["b-people", "Endring i folketallet siden 2016", "%", 1, "Bydeler som fikk nye grenser etter 2016, har ikke tall.", SSBt("10826")],
    ]
      .concat([
        [
          "rt",
          "Rammetilskudd fra staten 2027, kroner per innbygger",
          "kr",
          0,
          "Penger kommunen får fra statsbudsjettet, slik Stortinget vedtok det.",
          [
            "Rundskriv H-3/26, vedlegg 1",
            "https://www.regjeringen.no/no/dokumenter/rundskriv-h-326-statsbudsjettet-for-2027-det-okonomiske-opplegget-for-kommuner-og-fylkeskommuner/id3198347/",
          ],
          "Penger",
        ],
        [
          "rtsum",
          "Rammetilskudd fra staten 2027, millioner kroner",
          "mill. kr",
          0,
          "Til sammen 219 milliarder kroner til kommunene.",
          [
            "Rundskriv H-3/26, vedlegg 1",
            "https://www.regjeringen.no/no/dokumenter/rundskriv-h-326-statsbudsjettet-for-2027-det-okonomiske-opplegget-for-kommuner-og-fylkeskommuner/id3198347/",
          ],
          "Penger",
        ],
        [
          "adm",
          "Administrasjon, kroner per innbygger",
          "kr",
          0,
          "Netto driftsutgifter til administrasjon (KOSTRA-funksjon 120).",
          SSBt("12362"),
          "Penger",
        ],
        [
          "local",
          "Lokale forskrifter kunngjort, til og med året",
          "",
          0,
          "De vi har funnet i Norsk Lovtidend fra 2001. Noen kan være opphevet.",
          ["Lovdata, Norsk Lovtidend", "https://lovdata.no/register/lovtidend"],
          "Regler",
        ],
      ])
      .concat(
        DATA.geo.fn.map((f) => [
          "f" + f[0],
          f[1] + ", kroner per innbygger",
          "kr",
          0,
          "Netto driftsutgifter i 2025.",
          SSBt("12367"),
          "Hva tjenestene koster",
        ]),
      )
      .map(([id, name, unit, dec, note, src, part]) => ({
        id,
        name,
        unit,
        dec,
        note,
        src,
        part: part || null,
        level: id.startsWith("b-") ? "b" : "k",
      }));
  let KS = null,
    HOME = "";
  const GEO = () => (A && A.measures ? A : KS);
  const BUD = () =>
      el(
        "div",
        {},
        "Pengene: ",
        out("https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/Vedtak/Sak/?did=40037577&p=200450", "Statsbudsjettet 2027"),
      ),
    FD = ["Fiskeridirektoratet", "https://portal.fiskeridir.no/portal/apps/sites/#/yggdrasil"],
    NVE = ["NVE", "https://www.nve.no/energi/energisystem/vannkraft/vannkraftdatabase/"];
  // Everything that can be laid on the map, in one list: key, name, source, what it says, and the series that goes with it.
  const OVER = [
    [
      "Olje, gass og strøm",
      [
        [
          "oil",
          "Olje og gass",
          ["Sokkeldirektoratet", "https://factpages.sodir.no/"],
          () => "Staten regner med 604 milliarder kroner fra olje og gass i 2027. Sirklene er det som er igjen i feltene.",
          ["oil"],
        ],
        [
          "hydro",
          "Vannkraftverk",
          NVE,
          (L) =>
            nf(L.length) + " kraftverk med " + nf(L.reduce((n, o) => n + o.v, 0) / 1000) + " GW til sammen. Størrelsen er hva de kan yte.",
          ["water"],
        ],
        [
          "wind",
          "Vindkraftverk",
          ["NVE", "https://www.nve.no/energi/energisystem/vindkraft/"],
          (L) => nf(L.filter((o) => !o.plan).length) + " kraftverk, og ett under bygging. Avgiften gir staten 395 millioner kroner i 2027.",
          ["wind"],
        ],
        [
          "grid",
          "Strømnettet",
          ["NVE. Kraftutveksling: Statnett", "https://www.statnett.no/for-aktorer-i-kraftbransjen/tall-og-data-fra-kraftsystemet/"],
          () =>
            "De største linjene og sjøkablene. Hittil i 2026 har Norge solgt 5 TWh mer strøm til utlandet enn vi har kjøpt. Trykk på en linje for å se spenningen.",
          ["prod", "use", "hus", "ind", "pet"],
        ],
        [
          "zone",
          "Overskudd og underskudd av strøm",
          ["SSB, tabell 14092 og 14093. Områdene: NVE", "https://www.ssb.no/statbank/table/14093"],
          () =>
            "Hva de fem områdene laget og brukte fra desember 2025 til november 2026. Blått lager mer enn det bruker. Oransje bruker mer.",
          [],
        ],
      ],
    ],
    [
      "Fisk og hav",
      [
        [
          "farm",
          "Fiskeoppdrett",
          FD,
          (L) =>
            nf(L.length) +
            " steder. Grensene viser produksjonsområdene med trafikklys. Avgiften på oppdrettsfisk gir staten 1,6 milliarder kroner i 2027.",
          ["farm"],
        ],
        ["fish", "Fiskeplasser", FD, (L) => nf(L.length) + " plasser langs kysten, slik fiskerne har tegnet dem inn.", []],
        [
          "gear",
          "Der det fiskes",
          ["Fiskeridirektoratet og BarentsWatch", "https://portal.fiskeridir.no/portal/apps/sites/#/yggdrasil"],
          (L) =>
            nf(LAG.gear.total) +
            " meldinger om garn, line og andre redskap som står i sjøen, fra 2023 til september 2026. Trål er ikke med.",
          [],
        ],
        ["spawn", "Gyteområder", FD, (L) => nf(L.length) + " områder der fisken gyter. Trykk på et område for å se art og måneder.", []],
      ],
    ],
    [
      "Mineraler",
      [
        [
          "dep",
          "Kjente forekomster",
          ["NGU", "https://geo.ngu.no/kart/mineralressurser_mobil/?lang=nor"],
          (L) => nf(L.length) + " forekomster. Størrelsen er hvor viktig NGU mener de er. Trykk for å se hva som er igjen.",
          [],
        ],
        [
          "min",
          "Alle funn av kritiske mineraler",
          ["NGU", "https://geo.ngu.no/kart/mineralressurser_mobil/?lang=nor"],
          (L) => nf(L.length) + " funnsteder. Et funn er ikke det samme som en gruve.",
          [],
        ],
        [
          "right",
          "Rett til å lete eller ta ut",
          ["Direktoratet for mineralforvaltning, via Geonorge", "https://dirmin.no/"],
          (L) => nf(L.length) + " områder. Hvem som har retten, er ikke med her.",
          [],
        ],
      ],
    ],
    [
      "Fare",
      [
        ["flood", "Flom", ["NVE", "https://www.nve.no"], null, []],
        ["slide", "Skred", ["NVE", "https://www.nve.no"], null, []],
        ["clay", "Kvikkleire", ["NVE", "https://www.nve.no"], null, []],
        ["surge", "Stormflo", ["Kartverket", "https://www.kartverket.no"], null, []],
      ],
    ],
  ];
  const LAG = {},
    ov = (k) => OVER.flatMap((g) => g[1]).find((l) => l[0] === k),
    sets = (o) => ({
      layers: new Set(["flood", "slide", "clay", "surge"].filter((k) => o.has(k))),
      haz: ["flood", "slide", "clay", "surge"].some((k) => o.has(k)),
      oil: o.has("oil"),
    });
  let REF = null,
    osel = null;
  const LIGHT = { grønn: "guide", gul: "form", rød: "gas" };
  async function getLag(k) {
    if (KR[k]) {
      const c = mapCode();
      if (c) kretsOf(c.slice(0, 2));
      return;
    }
    if (LAG[k] || k === "oil" || ["flood", "slide", "clay", "surge"].includes(k)) return;
    LAG[k] = { L: [], wait: 1 };
    try {
      const get = async (f) => (await fetch("lag-" + f + ".json")).json(),
        raw = await get(k),
        dot = (o, q) => ({ k, x: q[1], y: q[2], name: q[0], ...o }),
        shape = (R, o) => ({ k, p: area(R), b: span2(R), ...o });
      let L = [],
        extra = null;
      if (k === "kabel") {
        L = kLoad(raw);
        LAG[k] = { ...LAG[k], L, wait: 0 };
        lagInfo();
        wake();
        return;
      }
      if (PT[k]) L = raw.map((q) => PT[k](q, dot));
      if (k === "hydro")
        L = raw.map((q) =>
          dot(
            {
              v: q[3],
              r: Math.sqrt(q[3]) * 0.62,
              facts: [
                ["Kommune", q[5]],
                ["Kan yte", nf(q[3], 1) + " MW"],
                ["I drift siden", q[4] ? String(q[4]) : "Ikke oppgitt"],
              ],
              link: "https://www.nve.no/energi/energisystem/vannkraft/vannkraftdatabase/vannkraftverk/?id=" + q[6],
            },
            q,
          ),
        );
      if (k === "wind")
        L = raw.map((q) =>
          dot(
            {
              v: q[3],
              plan: q[8],
              r: Math.sqrt(q[3]) * 0.62,
              facts: [
                ["Kommune", q[7]],
                ["Status", q[8] ? "Under bygging" : "I drift"],
                ["Kan yte", nf(q[3], 1) + " MW"],
                ["Vindmøller", q[5] ? nf(q[5]) : "Ikke oppgitt"],
                ["Venter å gi i et vanlig år", q[4] ? nf(q[4]) + " GWh" : "Ikke oppgitt"],
                ["I drift siden", q[6] ? String(q[6]) : "–"],
              ],
            },
            q,
          ),
        );
      if (k === "farm") {
        L = raw.map((q) =>
          dot(
            {
              v: q[4] === "tonn" ? q[3] : 0,
              r: q[4] === "tonn" ? Math.sqrt(q[3]) * 0.085 : 2,
              facts: [
                ["Kommune", q[8]],
                ["Arter", q[5] || "Ikke oppgitt"],
                ["Slags anlegg", q[6] || "Ikke oppgitt"],
                ["Hvor", q[7] ? "I sjøen" : "På land"],
                ["Lov til å ha", q[3] ? nf(q[3]) + " " + q[4] : "Ikke oppgitt"],
                ["Godkjent", q[10] ? String(q[10]) : "Ikke oppgitt"],
              ],
              link: "https://sikker.fiskeridir.no/akvakulturregisteret/web/sites/" + q[9],
            },
            q,
          ),
        );
        extra = (await get("area")).map((q) => ({ name: q[1], c: LIGHT[q[2]], p: area(q[3]) }));
      }
      if (k === "min") L = raw.map((q) => dot({ v: 0, r: 2.6, facts: [["Funn av", q[0]]] }, q));
      if (k === "fish") L = raw.map((q) => shape(q[2], { name: q[0] || "Fiskeplass", facts: [["Fisk", q[1] || "Ikke oppgitt"]] }));
      if (k === "spawn")
        L = raw.map((q) =>
          shape(q[2], {
            name: q[0] || "Gyteområde",
            sp: q[1],
            facts: q[1].length
              ? q[1].map(([a, f, t]) => [a, f < 0 || t < 0 ? "måned ikke oppgitt" : M[f] + " til " + M[t]])
              : [["Fisk", "Ikke oppgitt"]],
          }),
        );
      if (k === "right")
        L = raw.map((q) =>
          shape(q[3], {
            name: "Rett til " + (q[0] ? q[0].replace(/,/g, ", ").toLowerCase().replace("ree", "sjeldne jordarter") : "mineraler"),
            facts: [
              ["Mineraler", q[0] ? q[0].replace(/,/g, ", ") : "Ikke oppgitt"],
              ["Gitt i", q[2] || "Ikke oppgitt"],
            ],
          }),
        );
      if (k === "dep")
        L = raw.map((q) =>
          dot(
            {
              v: 0,
              imp: q[4],
              c: ["met", "imi", "nat"][q[3]],
              r: [3.2, 3.6, 4.8, 6.2, 8][q[4]],
              facts: [
                ["Slags", ["Metall", "Industrimineral", "Naturstein"][q[3]]],
                ["Hva", q[5]],
                ["Kommune", q[6] || "Ikke oppgitt"],
                ["Betydning", ["Ikke vurdert", "Lokal", "Regional", "Nasjonal", "Internasjonal"][q[4]]],
                ["Virksomhet, nå eller før", q[7] || "Ikke oppgitt"],
                ["Igjen", q[8] != null ? nf(q[8] / 1000, q[8] < 1e4 ? 2 : 0) + " mill. tonn" : "Ikke oppgitt"],
                ["Tatt ut til nå", q[9] != null ? nf(q[9] / 1000, q[9] < 1e4 ? 2 : 0) + " mill. tonn" : "Ikke oppgitt"],
              ],
              link: "https://geo.ngu.no/api/faktaark/mineralressurser2/visImiNasOreOmr.php?objid=" + q[10],
            },
            q,
          ),
        );
      if (k === "gear") {
        const h = raw.s / 2;
        L = raw.c.map((q) => {
          const [x, y] = q,
            p = new Path2D();
          p.rect(x - h, y - h, 2 * h, 2 * h);
          return {
            k,
            p,
            b: [x - h, y - h, x + h, y + h],
            sq: [x, y, h],
            n: q[2].reduce((n, g) => n + g[1], 0),
            mon: q[3],
            name: "Fiske i denne ruten",
            facts: q[2].map(([a, b]) => [a, nf(b) + " meldinger"]),
          };
        });
      }
      if (k === "zone")
        L = raw.map((q) =>
          shape(q[4], {
            name: q[0],
            net: q[1] - q[2],
            facts: [
              ["Laget", nf(q[1], 1) + " TWh"],
              ["Brukt", nf(q[2], 1) + " TWh"],
              [q[1] > q[2] ? "Til overs" : "Mangler", nf(Math.abs(q[1] - q[2]), 1) + " TWh"],
              ...q[3].map(([a, b]) => [
                a === "Tertiærnæringer"
                  ? "Brukt i tjenester"
                  : a === "Husholdninger"
                    ? "Brukt i hjemmene"
                    : a === "Kraftintensiv industri"
                      ? "Brukt i tung industri"
                      : "Brukt i gruver, olje og gass",
                b == null ? "SSB kan ikke oppgi det" : nf(b, 1) + " TWh",
              ]),
            ],
          }),
        );
      if (k === "grid")
        L = raw.map((q) => {
          const p = new Path2D();
          q[1].forEach((l) => ring(p, l));
          return { k, p, kv: q[0] || 0, sea: q[2], name: "", q2: q[1].map(kDelta) };
        });
      LAG[k] = {
        L,
        total: raw.total,
        extra,
        all: L[0]?.p && k !== "gear" && k !== "zone" ? L.reduce((a, o) => (a.addPath(o.p), a), new Path2D()) : null,
      };
    } catch {
      delete LAG[k];
    }
    lagInfo();
    wake();
  }
  async function getRef() {
    if (REF) return;
    REF = {};
    try {
      REF = await (await fetch("lag-ref.json")).json();
    } catch {}
    lagInfo();
  }
  // A series drawn small: what has been is a full line, what is expected is dashed.
  function curve(x) {
    const n = "http://www.w3.org/2000/svg",
      W = 270,
      H = 44,
      m = Math.max(...x.v.filter((v) => v != null)),
      X = (i) => 2 + (i / (x.v.length - 1)) * (W - 8),
      Y = (v) => H - 4 - (v / m) * (H - 10),
      e = (t, a) => {
        const q = document.createElementNS(n, t);
        for (const k in a) q.setAttribute(k, a[k]);
        return q;
      },
      cut = x.last - x.y,
      ln = (a, b) => {
        let d = "",
          on = 0;
        for (let i = a; i <= b; i++)
          if (x.v[i] != null) {
            d += (on ? "L" : "M") + X(i).toFixed(1) + " " + Y(x.v[i]).toFixed(1);
            on = 1;
          }
        return d;
      },
      v = e("svg", { width: W, height: H, viewBox: `0 0 ${W} ${H}`, "aria-hidden": "true" });
    v.append(e("path", { d: ln(0, cut), fill: "none", stroke: "var(--accent)", "stroke-width": 2 }));
    if (cut < x.v.length - 1)
      v.append(
        e("path", { d: ln(cut, x.v.length - 1), fill: "none", stroke: "var(--accent)", "stroke-width": 2, "stroke-dasharray": "4 3" }),
      );
    v.append(e("circle", { cx: X(cut), cy: Y(x.v[cut]), r: 3.4, fill: "var(--accent)" }));
    return v;
  }
  const tale = (x) =>
    x.name +
    ": " +
    nf(x.v[x.last - x.y], x.v[x.last - x.y] < 20 ? 1 : 0) +
    " " +
    x.unit +
    " i " +
    x.last +
    (x.last - x.y < x.v.length - 1 ? ", ventet " + nf(x.v.at(-1)) + " i " + (x.y + x.v.length - 1) : "") +
    ".";
  function lagInfo() {
    for (const [, L] of OVER)
      for (const [k, , src, say, refs] of L) {
        const b = $("inf-" + k);
        if (!b) continue;
        b.hidden = !S.over.has(k);
        if (b.hidden) continue;
        const D = k === "oil" ? { L: [] } : LAG[k];
        b.replaceChildren(
          ...[
            say ? (D && !D.wait ? say(D.L) + " " : "Henter … ") : null,
            ...refs
              .filter((q) => REF?.[q])
              .flatMap((q) => [
                el("div", { style: "margin-top:6px" }, tale(REF[q])),
                curve(REF[q]),
                refs.at(-1) === q ? el("div", {}, "Tallene: ", out(REF[q].src[1], REF[q].src[0])) : null,
              ]),
            ["oil", "wind", "farm"].includes(k) ? BUD() : null,
            el("div", {}, "Kartet: ", out(src[1], src[0])),
          ].filter(Boolean),
        );
      }
    const n = S.over.size;
    $("lagb").textContent = "Kartet" + (n ? " (" + n + ")" : "");
  }
  function lagMenu() {
    $("lags").replaceChildren(
      ...OVER.flatMap(([g, L]) => [
        el("h3", {}, g),
        g === "Fisk og hav"
          ? el(
              "label",
              { class: "mon", for: "mon" },
              "Måned for fiske og gyting",
              el(
                "select",
                {
                  class: "f",
                  id: "mon",
                  onchange: (e) => {
                    S.mon = e.target.value;
                    if (osel?.mon) detail();
                    keep();
                    wake();
                  },
                },
                el("option", { value: "" }, "Hele året"),
                M.map((w, i) => el("option", { value: i, selected: S.mon === String(i) ? "" : null }, w)),
              ),
            )
          : null,
        ...L.flatMap(([k, w]) => [
          el(
            "label",
            { style: "--c:var(--" + k + ")" },
            el("input", {
              type: "checkbox",
              checked: S.over.has(k) ? "" : null,
              onchange: (e) => {
                return overOn(k, e.target.checked);
                if (osel?.k === k) {
                  osel = null;
                  detail();
                }
                Object.assign(S, sets(S.over));
                lagLoad();
                lagInfo();
                frameTo();
                keep();
                wake();
              },
            }),
            w,
            el("i"),
          ),
          el("div", { class: "inf", id: "inf-" + k, hidden: "" }),
        ]),
      ]).filter(Boolean),
    );
    lagInfo();
  }
  function lagLoad() {
    if (!S.over.size) return;
    getRef();
    if (S.oil) getOil();
    S.over.forEach(getLag);
  }
  const MON = () => (S.mon === "" ? null : +S.mon),
    inMon = (f, t, m) => (f < 0 || t < 0 ? false : f <= t ? m >= f && m <= t : m >= f || m <= t),
    lagOrder = ["zone", "gear", "right", "fish", "spawn", "grid", "min", "dep", "farm", "wind", "hydro"];
  const ZAT = {
    "Sørøst-Norge": [345000, 6745000],
    "Sørvest-Norge": [60000, 6560000],
    "Midt-Norge": [250000, 7010000],
    "Nord-Norge": [560000, 7560000],
    "Vest-Norge": [-20000, 6800000],
  };
  function lagPaint(c, rect, key, s, taken) {
    const X = (x) => c.x + c.k * x,
      Y = (y) => c.y - c.k * y,
      on = lagOrder.filter((k) => S.over.has(k) && LAG[k] && !LAG[k].wait);
    for (const k in KR) if (S.over.has(k)) krPaint(c, rect, k);
    kabMoves = false;
    for (const k of on) {
      const D = LAG[k];
      if (KR[k]) continue;
      if (k === "kabel") {
        if (D.links) drawKabel(c, rect, performance.now(), taken);
        continue;
      }
      if (k === "gear") {
        const m = MON(),
          v = (o) => (m == null ? o.n : o.mon[m]),
          mx = Math.max(...D.L.map(v), 1);
        g.setTransform(DPR * c.k, 0, 0, -DPR * c.k, DPR * c.x, DPR * c.y);
        g.fillStyle = C.gear;
        for (const o of D.L) {
          const n = v(o);
          if (!n) continue;
          g.globalAlpha = 0.08 + 0.77 * Math.sqrt(n / mx);
          g.fill(o.p);
        }
        g.globalAlpha = 1;
        g.setTransform(DPR, 0, 0, DPR, 0, 0);
        continue;
      }
      if (k === "zone") {
        g.setTransform(DPR * c.k, 0, 0, -DPR * c.k, DPR * c.x, DPR * c.y);
        for (const o of D.L) {
          g.fillStyle = o.net > 0 ? C.accent : C.svc;
          g.globalAlpha = 0.2 + Math.min(0.35, Math.abs(o.net) / 45);
          g.fill(o.p, "evenodd");
          g.globalAlpha = 1;
          g.strokeStyle = C.ink;
          g.lineWidth = 1.6 / c.k;
          g.stroke(o.p);
        }
        g.setTransform(DPR, 0, 0, DPR, 0, 0);
        for (const o of D.L) {
          const a = ZAT[o.name],
            x = X(a[0]),
            y = Y(a[1]);
          if (x < rect[0] || x > rect[0] + rect[2]) continue;
          const w = (o.net > 0 ? "+" : "−") + nf(Math.abs(o.net), 1) + " TWh";
          taken.push([x, y, w.length * 4.5, 22]);
          write(o.name, x, y - 6, { al: "center", z: 13, b: 1 });
          write(w, x, y + 12, { al: "center", z: 15, b: 1 });
        }
        continue;
      }
      if (k === "spawn" && MON() != null) {
        const m = MON();
        g.setTransform(DPR * c.k, 0, 0, -DPR * c.k, DPR * c.x, DPR * c.y);
        g.fillStyle = g.strokeStyle = C.spawn;
        g.lineWidth = (s > 3 ? 1.2 : 0.6) / c.k;
        g.beginPath();
        for (const o of D.L)
          if (o.sp.some((a) => inMon(a[1], a[2], m))) {
            g.globalAlpha = 0.55;
            g.fill(o.p, "evenodd");
            g.globalAlpha = 0.9;
            g.stroke(o.p);
          }
        g.globalAlpha = 1;
        g.setTransform(DPR, 0, 0, DPR, 0, 0);
        continue;
      }
      if (D.all || D.extra)
        layer("lag-" + k + key, c, rect, (q, s, px) => {
          q.strokeStyle = q.fillStyle = C[k];
          if (k === "grid")
            for (const o of D.L) {
              q.setLineDash(o.sea ? [px(6), px(3)] : []);
              q.globalAlpha = o.kv >= 300 ? 0.95 : 0.6;
              q.lineWidth = px(o.kv >= 300 ? (s > 2 ? 2.6 : 1.7) : s > 2 ? 1.5 : 0.8);
              q.stroke(o.p);
            }
          else if (D.all) {
            q.globalAlpha = k === "right" ? 0.4 : 0.5;
            q.fill(D.all, "evenodd");
            q.globalAlpha = 0.9;
            q.lineWidth = px(s > 3 ? 1.2 : 0.5);
            q.stroke(D.all);
          }
          for (const o of D.extra || []) {
            q.strokeStyle = q.fillStyle = C[o.c];
            q.globalAlpha = 0.13;
            q.fill(o.p, "evenodd");
            q.globalAlpha = 0.9;
            q.lineWidth = px(1.4);
            q.stroke(o.p);
          }
          q.globalAlpha = 1;
        });
      g.setTransform(DPR, 0, 0, DPR, 0, 0);
      if (D.L[0]?.x == null) continue;
      const f = PT[k] ? clamp(0.28 + s * 0.11, 0.4, 2.4) : clamp(0.55 + s * 0.32, 0.6, 2.6);
      g.beginPath();
      const big = [];
      const kinds = k === "dep" ? ["nat", "imi", "met"] : [k];
      for (const kc of kinds) {
        g.beginPath();
        for (const o of D.L) {
          if (o.c && o.c !== kc) continue;
          const x = X(o.x),
            y = Y(o.y);
          if (x < rect[0] - 9 || x > rect[0] + rect[2] + 9 || y < rect[1] - 9 || y > rect[1] + rect[3] + 9) continue;
          o.q = clamp(o.r * f, 1.5, 22);
          g.moveTo(x + o.q, y);
          g.arc(x, y, o.q, 0, 7);
          if (s > 2.6 || (k === "dep" && s > 1.3 && o.imp > 2)) big.push(o);
        }
        g.fillStyle = C[kc];
        g.globalAlpha = k === "min" || k === "dep" ? 0.8 : 0.62;
        g.fill();
        g.globalAlpha = 1;
        if (s > 1.2 || k === "dep") {
          g.strokeStyle = C.panel;
          g.lineWidth = 0.8;
          g.stroke();
        }
      }
      for (const o of big.sort((a, b) => b.v - a.v).slice(0, 70)) {
        const x = X(o.x),
          y = Y(o.y) + o.q + 13;
        if (free(taken, x, y - 4, o.name.length * 3.5 + 4, 8)) write(o.name, x, y, { al: "center", z: 12.5 });
      }
    }
    if (A.id === "min" && checked.size)
      for (const z of A.rows)
        if (z.pt && checked.has(z.id)) {
          g.setTransform(DPR, 0, 0, DPR, 0, 0);
          g.strokeStyle = C.accent;
          g.lineWidth = 2.6;
          g.beginPath();
          g.arc(X(z.pt[1]), Y(z.pt[2]), 9, 0, 7);
          g.stroke();
        }
    if (osel && osel.x != null && S.over.has(osel.k)) {
      g.setTransform(DPR, 0, 0, DPR, 0, 0);
      g.strokeStyle = C.ink;
      g.lineWidth = 2.4;
      g.beginPath();
      g.arc(X(osel.x), Y(osel.y), (osel.q || 4) + 4, 0, 7);
      g.stroke();
    } else if (osel?.p && S.over.has(osel.k)) {
      g.setTransform(DPR * c.k, 0, 0, -DPR * c.k, DPR * c.x, DPR * c.y);
      g.strokeStyle = C.ink;
      g.lineWidth = 2.4 / c.k;
      g.stroke(osel.p);
      g.setTransform(DPR, 0, 0, DPR, 0, 0);
    }
  }
  function lagHit(c, x, y) {
    const mx = (x - c.x) / c.k,
      my = (c.y - y) / c.k;
    for (const k of [...lagOrder].reverse()) {
      if (k === "zone" && A.measures && c.k * 1000 > 1.6) continue;
      if (!S.over.has(k) || !LAG[k] || LAG[k].wait || k === "grid") continue;
      let m = null,
        d = 1e9;
      for (const o of LAG[k].L)
        if (o.x != null) {
          const q = Math.hypot(o.x - mx, o.y - my) * c.k - (o.q || 2);
          if (q < d) {
            d = q;
            m = o;
          }
        } else if (
          (c.k * 1000 > 1.6 || KR[k] || k === "gear" || k === "zone") &&
          mx >= o.b[0] &&
          mx <= o.b[2] &&
          my >= o.b[1] &&
          my <= o.b[3]
        ) {
          g.setTransform(1, 0, 0, 1, 0, 0);
          if (g.isPointInPath(o.p, mx, my, "evenodd")) return o;
        }
      if (m && d < 4) return m;
    }
    return gridAt(c, x, y);
  }
  function oilOf(r) {
    return {
      k: "oil",
      name: r.name,
      p: MAP.s[r.id].p,
      facts: OS.facts(r),
      link: r.links[1],
      series: { name: "Produksjon", unit: "mill. Sm³", y: 1971, last: 2025, v: [...Array(55)].map((_, i) => r.prod[1971 + i]?.[4] ?? 0) },
    };
  }
  function months(v) {
    const n = "http://www.w3.org/2000/svg",
      mx = Math.max(...v, 1),
      e = (t, a, w) => {
        const q = document.createElementNS(n, t);
        for (const k in a) q.setAttribute(k, a[k]);
        if (w) q.textContent = w;
        return q;
      },
      g = e("svg", {
        width: 276,
        height: 86,
        viewBox: "0 0 276 86",
        role: "img",
        "aria-label": v.map((x, i) => M[i] + ": " + nf(x)).join(", "),
      });
    v.forEach((x, i) => {
      const h = (x / mx) * 60;
      g.append(
        e("rect", { x: i * 23 + 2, y: 64 - h, width: 18, height: Math.max(h, 1), fill: MON() === i ? "var(--svc)" : "var(--accent)" }),
        e("text", { x: i * 23 + 11, y: 80, "text-anchor": "middle", "font-size": 12, fill: "var(--soft)" }, M[i].slice(0, 1).toUpperCase()),
      );
    });
    return g;
  }
  function lagBody(o) {
    if (o.kab) return kBody(o.kab);
    if (o.k === "folk")
      return [
        el("h2", {}, o.name),
        el("p", { class: "soft" }, o.sub),
        el(
          "ul",
          {},
          o.facts.map(([a, b]) => el("li", {}, el("span", { class: "soft" }, a + ": "), b)),
        ),
        el(
          "p",
          { class: "soft" },
          "Vi regner med at hver alder bruker tjenestene slik hele landet gjør i dag, og at én koster det samme som i dag. Det er en antakelse, ikke en måling.",
        ),
        el(
          "div",
          { class: "acts" },
          [...new Map(o.src.map((x) => [x[1], x])).values()].map((x) => out(x[1], x[0])),
        ),
      ];
    const src = ov(o.k)[2];
    return [
      el("h2", {}, o.name),
      el("p", { class: "soft" }, ov(o.k)[1]),
      el(
        "ul",
        {},
        o.facts.map(([a, b]) => el("li", {}, el("span", { class: "soft" }, a + ": "), b)),
      ),
      ...(o.mon ? [el("h3", {}, "Når på året"), months(o.mon)] : []),
      ...(o.series && Math.max(...o.series.v) > 0 ? [el("h3", {}, "Produksjon 1971–2025"), curve(o.series)] : []),
      el("div", { class: "acts" }, out(o.link || src[1], src[0])),
    ];
  }
  function pickLag(o) {
    if (A.id === "min") {
      const z = A.rows.find(
        (z) => (z.pt && o.x != null && z.pt[0] === o.k && z.pt[1] === o.x && z.pt[2] === o.y) || (z.krets && o.q?.[1] === z.krets),
      );
      if (z) {
        sel = null;
        choose(z);
        return;
      }
      sel = null;
    }
    const r = o.oil ? oilOf(o.oil) : o;
    osel = osel && osel.name === r.name && osel.x === r.x ? null : r;
    $("app").classList.toggle("nodet", !osel && !sel);
    $("app").classList.toggle("det", !!osel || !!sel);
    detail();
    wake();
  }
  const LAYERS = [
    ["flood", "Flom"],
    ["slide", "Skred"],
    ["clay", "Kvikkleire"],
    ["surge", "Stormflo"],
  ];
  /* ---- Oil and gas: the fields on the shelf, from the Norwegian Offshore Directorate (Sokkeldirektoratet). What has been taken out each year since 1971, and what was left each year since 2004. ---- */
  let OS = null;
  function oilSurface() {
    const O = OIL,
      y1 = [...Array(56)].map((_, i) => String(1971 + i)),
      y2 = [...Array(22)].map((_, i) => String(2004 + i)),
      SD = ["Sokkeldirektoratet", "https://factpages.sodir.no/"];
    let A0;
    const M = [
      {
        id: "prod",
        name: "Produksjon i året",
        unit: "mill. Sm³",
        dec: 1,
        note: "Olje og gass regnet om til samme mål (oljeekvivalenter). 2026 er året hittil.",
        years: y1,
      },
      {
        id: "left",
        name: "Det som er igjen i feltet",
        unit: "mill. Sm³",
        dec: 1,
        note: "Reservene ved slutten av året, slik de ble anslått da.",
        years: y2,
      },
      {
        id: "share",
        name: "Andel av feltet som er igjen",
        unit: "%",
        dec: 0,
        note: "Det som er igjen, av alt en regner med å få opp.",
        years: y2,
      },
    ].map((x) => ({ ...x, src: SD, level: "o", part: null }));
    const m = () => M.find((x) => x.id === A0.m) || M[0],
      yd = (y) => num(y + "-12-31"),
      yr = (t) => {
        const a = m().years,
          y = iso(t).slice(0, 4);
        return a.includes(y) ? y : a.filter((x) => x <= y).pop() || a[0];
      },
      val = (r, id = A0.m, y) => {
        y = y || yr(S.t);
        if (id === "prod") {
          const v = r.prod[y];
          return v ? v[4] || null : null;
        }
        const v = r.res[y];
        return v ? (id === "left" ? v[1] : v[0] ? (v[1] / v[0]) * 100 : null) : null;
      },
      fmt = (v, x = m()) => (v == null ? "Ingen" : nf(v, Math.abs(v) < 10 && x.dec ? x.dec : 0) + " " + x.unit),
      step = (v) => {
        const b = m().breaks;
        return v == null ? "m0" : "m" + (1 + b.filter((x) => v >= x).length);
      };
    const rows = O.f.map((f) => ({
      id: "o" + f[0],
      name: f[1],
      hct: f[2],
      status: f[3],
      sea: f[4],
      op: f[5],
      found: f[6],
      base: f[7],
      rings: f[9],
      prod: f[10],
      res: f[11],
      level: "o",
      kind: ["I produksjon", "Vedtatt utbygd", "Stengt"].indexOf(f[3]),
      hc: f[2] === "Gass" || f[2].startsWith("Gass") ? "gas" : "oil",
      dep: -1,
      hits: [],
      links: [null, f[8]],
      get left() {
        return this.res["2025"]?.[1] || 0;
      },
      get size() {
        return this.left;
      },
      get color() {
        return this.hc;
      },
    }));
    for (const x of M) {
      const a = rows
        .flatMap((r) => x.years.map((y) => val(r, x.id, y)))
        .filter((v) => v > 0)
        .sort((a, b) => a - b);
      x.breaks = x.id === "share" ? [10, 25, 50, 75] : [1, 2, 3, 4].map((i) => a[Math.floor((a.length * i) / 5)]);
    }
    const sum = (L, f) => L.reduce((n, r) => n + (f(r) || 0), 0),
      mid = (L, y) => {
        const v = L.map((r) => val(r, A0.m, y))
          .filter((x) => x != null)
          .sort((a, b) => a - b);
        return v.length ? v[v.length >> 1] : null;
      },
      top = (n) => [...rows].sort((a, b) => b.left - a.left).slice(0, n),
      allLeft = sum(rows, (r) => r.left),
      low = (r) => r.status === "I produksjon" && r.res["2025"] && r.res["2025"][0] > 0 && r.res["2025"][1] / r.res["2025"][0] < 0.1;
    const law = U.find((u) => u.id === "tvillingen").rows.find((r) => /1996-11-29-72$/.test(r.links[0] || ""));
    return (OS = A0 =
      {
        id: "olje",
        name: "Olje og gass",
        title: "Hvor mye olje og gass er igjen, og hvor?",
        about: "Sirklene er felt på norsk sokkel. Spill av fra 1971 for å se produksjonen vokse fram og flytte seg.",
        src: "Sokkeldirektoratet, faktasidene, lest 28. desember 2026. Reserver er det en regner med å få opp fra felt som er vedtatt utbygd. Funn som ikke er vedtatt, og det som ikke er funnet, er ikke med. Kart: © Kartverket (N1000). Nabolandene: Natural Earth.",
        rows,
        kinds: [
          ["I produksjon", "guide"],
          ["Vedtatt utbygd", "form"],
          ["Stengt", "mute"],
        ],
        kindLabel: "Hvilke felt",
        noDep: 1,
        m: "prod",
        measures: M,
        meas: M,
        ok: () => true,
        get yearly() {
          return m().years;
        },
        get from() {
          const Y = m().years;
          return yd(Y[Math.max(0, Y.length - 11)]);
        },
        get to() {
          return yd(m().years.at(-1));
        },
        get min() {
          return yd(m().years[0]);
        },
        get max() {
          return yd(m().years.at(-1));
        },
        measure: m,
        val,
        fmt,
        step,
        mid,
        yr,
        glyph0: "sirkler",
        peak: () => (A0.m === "prod" ? 60 : A0.m === "left" ? 1200 : 100),
        sliceC: ["oil", "gas", "m0"],
        slices: (r, y) => {
          const v = r.res[y] || r.res["2025"];
          return v ? [v[2], v[3], Math.max(0, v[0] - v[1])] : [0, 0, 0];
        },
        kpis: (L, s) => {
          const y = yr(s.t),
            Y = y1.indexOf(y),
            z = y2.includes(y) ? y : +y < 2004 ? "2004" : "2025",
            P = y1.map((q) => sum(L, (r) => r.prod[q]?.[4])),
            R2 = y2.map((q) => sum(L, (r) => r.res[q]?.[1]));
          return [
            [nf(sum(L, (r) => r.prod[y]?.[4])) + " mill. Sm³", "tatt opp i " + y + (y === "2026" ? " (hittil)" : ""), P, "gas", Y],
            [nf(sum(L, (r) => r.res[z]?.[1])) + " mill. Sm³", "igjen i feltene ved slutten av " + z, R2, "oil", y2.indexOf(z)],
            [nf(OIL.money["2027"]) + " mrd. kr", "regner staten med å få fra olje og gass i 2027", null, "in"],
          ];
        },
        cols: [
          { h: "Tallet på kartet", n: 1, v: (r) => val(r), f: (r) => fmt(val(r)) },
          { h: "Igjen 2025, mill. Sm³", n: 1, v: (r) => r.left, f: (r) => nf(r.left, 1) },
          {
            h: "Andel igjen",
            n: 1,
            v: (r) => (r.res["2025"]?.[0] ? (r.res["2025"][1] / r.res["2025"][0]) * 100 : null),
            f: (r) => (r.res["2025"]?.[0] ? nf((r.res["2025"][1] / r.res["2025"][0]) * 100) + " %" : "–"),
          },
          { h: "Hva", v: (r) => r.hct },
          { h: "Status", v: (r) => r.status },
          { h: "Hav", v: (r) => r.sea },
          { h: "Operatør", v: (r) => r.op },
          { h: "Funnet", n: 1, v: (r) => r.found, f: (r) => String(r.found) },
          { h: "Produsert til nå, mill. Sm³", n: 1, off: 1, v: (r) => Object.values(r.prod).reduce((n, v) => n + v[4], 0) },
          { h: "Forsyningsbase", off: 1, v: (r) => r.base || "–" },
          { h: "Kilde", off: 1, v: () => "Sokkeldirektoratet", l: (r) => r.links[1] },
        ],
        sort: 1,
        views: [
          ["Kart", "map", ""],
          ["Utvikling", "years", "Produksjonen for hvert år. Olje nederst, så gass, så annet."],
          ["Felt", "bubbles", "Størrelsen er det som er igjen i 2025, samlet etter hav."],
        ],
        group: (r) => r.sea,
        weight: (r) => r.left,
        unit: " mill. Sm³ igjen",
        facts: (r) => [
          ["Hva", r.hct],
          ["Status", r.status],
          ["Hav", r.sea],
          ["Operatør", r.op],
          ["Funnet", String(r.found)],
          ...(r.res["2025"]
            ? [
                ["Igjen ved slutten av 2025", nf(r.res["2025"][1], 1) + " av " + nf(r.res["2025"][0], 1) + " mill. Sm³"],
                ["Av det som er igjen", nf(r.res["2025"][2], 1) + " olje og " + nf(r.res["2025"][3], 1) + " gass"],
              ]
            : []),
          ...(r.prod["2025"] ? [["Tatt opp i 2025", nf(r.prod["2025"][4], 1) + " mill. Sm³"]] : []),
        ],
        lists: (r) => [
          ["Loven som styrer", law ? [law] : []],
          ["Andre felt i " + r.sea, rows.filter((x) => x.sea === r.sea && x !== r).sort((a, b) => b.left - a.left)],
        ],
        actions: [
          {
            id: "fa",
            m: "left",
            name: (L) => nf(L.length) + " felt har " + nf((sum(L, (r) => r.left) / allLeft) * 100) + " % av det som er igjen",
            rows: (r) => top(5).includes(r),
            fact: (L) =>
              L.map((r) => r.name).join(", ") +
              " har " +
              nf(sum(L, (r) => r.left)) +
              " av " +
              nf(allLeft) +
              " mill. Sm³ i reservene ved slutten av 2025.",
            read: "Statens inntekter hviler på få felt. Et langt stopp ett sted kan merkes i statsbudsjettet.",
            ask: "Se dem sammen med oljepengene i Tvillingen, og prøv et bortfall i SIM Norge.",
          },
          {
            id: "slutt",
            m: "share",
            name: (L) => nf(L.length) + " felt i drift har under 10 % igjen",
            rows: low,
            fact: (L) =>
              nf(L.length) +
              " av " +
              nf(rows.filter((r) => r.status === "I produksjon").length) +
              " felt i produksjon har mindre enn en tidel igjen av det en regner med å få opp.",
            read: "Felt lever ofte lenger enn planlagt fordi ny teknikk får opp mer. Men arbeidsplassene på land bør ha en plan.",
            ask: "Se hvilken forsyningsbase feltene bruker, og ta det opp med kommunen der.",
          },
          {
            id: "nye",
            m: "left",
            name: (L) => nf(L.length) + " felt er vedtatt, men ikke i gang",
            rows: (r) => r.status === "Vedtatt utbygd" && r.left > 0,
            fact: (L) =>
              "De har til sammen " +
              nf(sum(L, (r) => r.left)) +
              " mill. Sm³, eller " +
              nf((sum(L, (r) => r.left) / allLeft) * 100) +
              " prosent av det som er igjen.",
            read: "De nye feltene er små mot det som tas opp i løpet av et år.",
            ask: "Hold summen mot årets produksjon før noen regner med at nye felt erstatter de gamle.",
          },
        ],
      });
  }
  function kommuneSurface() {
    const K = DATA.kom,
      MEAS = makeMeas();
    let A0;
    const col = (f) => Object.fromEntries(K.rows.map((r, i) => [r[0], f(i)]).filter((x) => x[1]));
    K.m.rt = col((i) => ({ 2027: Math.round((DATA.geo.grant[i] * 1000) / K.rows[i][3]) }));
    K.m.rtsum = col((i) => ({ 2027: Math.round(DATA.geo.grant[i] / 1000) }));
    K.m.local = col((i) => Object.fromEntries(DATA.geo.year[i].map((n, y) => [2014 + y, n])));
    DATA.geo.fn.forEach((f) => (K.m["f" + f[0]] = col((i) => (f[2][i] == null ? null : { 2025: f[2][i] }))));
    const OWN = {
      id: "own",
      name: "",
      unit: "",
      dec: 0,
      note: "",
      src: ["Lovdata", "https://lovdata.no"],
      years: ["2026"],
      breaks: [1, 2, 3, 4],
      level: "k",
      v: {},
    };
    for (const m of MEAS) {
      const v = Object.values(K.m[m.id]);
      m.years = [...new Set(v.flatMap(Object.keys))].sort();
      const all = v.flatMap(Object.values).sort((a, b) => a - b);
      m.breaks = [1, 2, 3, 4].map((i) => all[Math.floor((all.length * i) / 5)]);
    }
    const m = () => (A0.m === "own" ? OWN : MEAS.find((x) => x.id === A0.m) || MEAS[0]),
      yd = (y) => num(y + "-12-31"),
      yr = (t) => {
        const a = m().years,
          y = iso(t).slice(0, 4);
        return a.includes(y) ? y : a.filter((x) => x <= y).pop() || a[0];
      },
      val = (r, id = A0.m, y) => (id === "own" ? (OWN.v[r.code] ?? null) : ((K.m[id][r.code] || {})[y || yr(S.t)] ?? null)),
      fmt = (v, x = m()) =>
        v == null ? (x === OWN ? "Ingen funnet" : "Ikke tall") : x.unit === "år" ? String(v) : nf(v, x.dec) + (x.unit ? " " + x.unit : ""),
      step = (v) => {
        const b = m().breaks;
        return v == null ? "m0" : "m" + (1 + b.filter((x) => v >= x).length);
      };
    const mk = (r, level) => ({
      id: level + r[0],
      code: r[0],
      name: r[1],
      fylke: r[2],
      people: r[3],
      robek: r[4],
      level,
      kind: 0,
      dep: -1,
      hits: [],
      get size() {
        return this.people;
      },
      get color() {
        return step(val(this));
      },
      get links() {
        return [level === "k" ? P + "kommune/" + r[0] : null, m().src[1]];
      },
    });
    const rows = [...K.rows.map((r) => mk(r, "k")), ...K.bydel.map((r) => mk(r, "b"))],
      mid = (L, y, id = A0.m) => {
        const v = L.map((r) => val(r, id, y))
          .filter((x) => x != null)
          .sort((a, b) => a - b);
        return v.length ? (v.length % 2 ? v[v.length >> 1] : (v[v.length / 2 - 1] + v[v.length / 2]) / 2) : null;
      },
      latest = (r, x) => {
        const o = K.m[x.id][r.code];
        if (!o) return null;
        const y = Object.keys(o).sort().pop();
        return [o[y], y];
      },
      old40 = (r) => r.level === "k" && K.m.old[r.code]["2040"] >= 12;
    const byP = rows.filter((r) => r.level === "k").sort((a, b) => a.people - b.people),
      admL = (r) => latest(r, { id: "adm" })?.[0],
      like = new Map(
        byP.map((r, i) => {
          const L = byP
            .filter((x) => x !== r && x.people > r.people * 0.75 && x.people < r.people * 1.33 && admL(x) != null)
            .map(admL)
            .sort((a, b) => a - b);
          return [r, L.length >= 8 ? L[L.length >> 1] : null];
        }),
      ),
      high = (r) => r.level === "k" && admL(r) != null && like.get(r) && admL(r) > like.get(r) * 1.4;
    return (KS = A0 =
      {
        id: "kommune",
        name: "Kommune",
        title: "Hvordan står det til i kommunene, og hva kommer?",
        about: "Velg hva du vil se på kartet. Zoom inn på en kommune for å se flom, skred, kvikkleire og stormflo på samme kart.",
        get src() {
          return (
            "Tallet på kartet: " +
            m().src[0] +
            ". Kart: © Kartverket (N1000), forenklet. Nabolandene: Natural Earth. Faresoner: NVE og Kartverket. Der ingen har kartlagt, er kartet tomt. Det betyr ikke at det er trygt."
          );
        },
        rows,
        kinds: [["Kommuner", "law"]],
        noDep: 1,
        m: "old",
        measures: MEAS,
        meas: MEAS,
        own: OWN,
        ok: (r) => r.level === m().level,
        get yearly() {
          return m().years;
        },
        get from() {
          const Y = m().years,
            p = Y.filter((y) => +y <= 2026);
          return yd(p.length > 1 ? p[Math.max(0, p.length - 11)] : Y[0]);
        },
        get to() {
          const Y = m().years,
            p = Y.filter((y) => +y <= 2026);
          return yd(p.length > 1 ? p.at(-1) : Y.length > 21 ? Y[20] : Y.at(-1));
        },
        get min() {
          return yd(m().years[0]);
        },
        get max() {
          return yd(m().years.at(-1));
        },
        measure: m,
        val,
        fmt,
        step,
        mid,
        yr,
        kpis: (L, s) => {
          const x = m(),
            y = yr(s.t),
            q = x.years.indexOf(y),
            home = rows.find((r) => r.id === HOME),
            v = L.map((r) => val(r)).filter((z) => z != null);
          return [
            [fmt(mid(L, y)), "midt i " + (x.level === "b" ? "bydelene" : "landet") + " i " + y, x.years.map((z) => mid(L, z)), "law", q],
            [nf(v.length) + " av " + nf(L.length), (x.level === "b" ? "bydeler" : "kommuner") + " har tall", null, "law"],
            home && home.level === x.level
              ? [fmt(val(home)), home.name + " i " + y, x.years.map((z) => val(home, x.id, z) ?? mid(L, z)), "svc", q]
              : [nf(L.reduce((n, r) => n + r.people, 0)), "innbyggere i 2026", null, "law"],
          ];
        },
        cols: [
          { h: "Fylke eller by", v: (r) => r.fylke },
          { h: "Innbyggere 2026", n: 1, v: (r) => r.people },
          { h: "Tallet på kartet", n: 1, v: (r) => val(r), f: (r) => fmt(val(r)) },
          { h: "Første året", n: 1, off: 1, v: (r) => val(r, A0.m, m().years[0]), f: (r) => fmt(val(r, A0.m, m().years[0])) },
          {
            h: "80 år og eldre i 2040",
            n: 1,
            off: 1,
            v: (r) => (r.level === "k" ? K.m.old[r.code]["2040"] : null),
            f: (r) => (r.level === "k" ? nf(K.m.old[r.code]["2040"], 1) + " %" : "–"),
          },
          {
            h: "Disposisjonsfond 2025",
            n: 1,
            off: 1,
            v: (r) => K.m.free_reserve[r.code]?.["2025"] ?? null,
            f: (r) => {
              const v = K.m.free_reserve[r.code]?.["2025"];
              return v == null ? "–" : nf(v, 1) + " %";
            },
          },
          { h: "ROBEK", off: 1, v: (r) => (r.level === "b" ? "–" : r.robek ? "Ja" : "Nei") },
          { h: "Kilde", off: 1, v: () => m().src[0], l: () => m().src[1] },
        ],
        sort: 2,
        views: [
          ["Kart", "map", ""],
          ["Sammenlign", "swarm", "Hver prikk er en kommune eller bydel. Jo lenger til høyre, jo høyere tall. Streken er den i midten."],
          ["Folketall", "bubbles", "Størrelsen er innbyggere i 2026, samlet etter fylke. Fargen er tallet du har valgt."],
          ["Tusen mennesker", "rooms", ""],
          ["Landskapet", "land", ""],
        ],
        group: (r) => r.fylke,
        weight: (r) => r.people,
        unit: " innbyggere",
        facts: (r) => [
          [r.level === "k" ? "Fylke" : "By", r.fylke],
          ["Innbyggere", nf(r.people) + " i 2026"],
          ...(r.robek ? [["Økonomi", "Står på ROBEK-listen, statens register over kommuner i ubalanse"]] : []),
          ...MEAS.filter((x) => x.level === r.level && x.part !== "Hva tjenestene koster" && x.part !== "fig")
            .map((x) => {
              const v = latest(r, x);
              return v && [x.name, el("span", {}, fmt(v[0], x) + " (" + v[1] + ") ", out(x.src[1], "Kilde"))];
            })
            .filter(Boolean),
        ],
        lists: (r) =>
          r.level === "k"
            ? [["Bydelene", rows.filter((x) => x.level === "b" && x.code.startsWith(r.code))]]
            : [["Andre bydeler i " + r.fylke, rows.filter((x) => x.level === "b" && x.fylke === r.fylke && x !== r)]],
        actions: [
          {
            id: "admin",
            m: "adm",
            name: (L) => nf(L.length) + " kommuner bruker mye mer på administrasjon enn like store kommuner",
            rows: high,
            fact: (L) =>
              nf(L.length) +
              " kommuner bruker minst 40 prosent mer per innbygger enn det som er vanlig i kommuner med omtrent like mange innbyggere (75 til 133 prosent). Der færre enn åtte kommuner er så like, har vi ikke sammenlignet.",
            read: "Det kan være oppgaver som er ført ulikt, lange avstander eller arbeid som kan løses sammen med andre. Tallet sier ikke hvilken grunn som gjelder.",
            ask: "Finn en like stor kommune som bruker mindre, og spør hvordan de løser arkiv, regnskap og saksbehandling.",
          },
          {
            id: "eldre",
            m: "old",
            name: (L) => nf(L.length) + " kommuner får minst 12 % over 80 år i 2040",
            rows: old40,
            fact: (L) =>
              "I " +
              nf(L.length) +
              " av 357 kommuner blir minst 12 prosent av innbyggerne 80 år eller eldre i 2040, i SSBs hovedalternativ. I dag gjelder det " +
              nf(rows.filter((r) => r.level === "k" && K.m.old[r.code]["2026"] >= 12).length || "ingen") +
              ".",
            read: "Flere trenger hjelp, og færre kan gi den. Grensen på 12 prosent er KIs valg.",
            ask: "Se hvilke naboer som får samme utvikling, og ta opp samarbeid om omsorg nå.",
          },
          {
            id: "okonomi",
            m: "free_reserve",
            name: (L) => nf(L.length) + " kommuner har lite å gå på",
            rows: (r) => r.level === "k" && (K.m.free_reserve[r.code]?.["2025"] ?? 99) < 3,
            fact: (L) =>
              nf(L.length) +
              " kommuner hadde disposisjonsfond under 3 prosent av driftsinntektene i 2025. " +
              nf(L.filter((r) => r.robek).length) +
              " av dem står på ROBEK-listen.",
            read: "Med lite på bok kan én dårlig vinter eller én dyr sak gi kutt i tjenestene. Grensen på 3 prosent er KIs valg.",
            ask: "Se dem sammen med andelen eldre. Noen får begge problemene samtidig.",
          },
          {
            id: "ros",
            m: "ros",
            name: (L) => nf(L.length) + " kommuner har en risikoanalyse fra 2022 eller før",
            rows: (r) => r.level === "k" && (K.m.ros[r.code]?.["2026"] ?? 9999) <= 2022,
            fact: (L) =>
              nf(L.length) +
              " av " +
              nf(Object.keys(K.m.ros).length) +
              " kommuner med svar har oppgitt til DSB at den siste helhetlige analysen er fra 2022 eller tidligere.",
            read: "Ekstremvær og en ny sikkerhetssituasjon kan ha endret bildet siden da.",
            ask: "Sjekk om analysen dekker det farekartet viser, og avtal når den skal fornyes.",
          },
        ],
      });
  }
  /* ---- The state of the frame. The choices at left hold for everything: figures, picture and table. ---- */
  let U,
    A,
    S = { cols: new Set(), focus: new Set() },
    base = [],
    vis = [],
    pos = new Map(),
    sel = null,
    checked = new Set(),
    W = 0,
    H = 0,
    LW = 0,
    LH = 0,
    DPR = 1,
    C = {},
    labels = [],
    ribs = [],
    raf = 0,
    last = 0,
    playing = false,
    shown = 60,
    hot = null,
    anim = 1,
    timed = 0;
  const pic = $("pic"),
    g = pic.getContext("2d"),
    ln = $("line"),
    lg = ln.getContext("2d");
  const lit = (r) =>
      ahead()
        ? r.wait || r.hits.some((h) => h >= S.from && h <= S.to)
        : A.notime || r.still || A.yearly || r.wait || r.hits.some((h) => h >= S.from && h <= S.t),
    weight = (r) => (A.weight ? A.weight(r, S.t) : 1);
  /* What the reader has set is kept in this browser: for each surface its choices, picture, columns and ticked rows, and which surface was open. A period with a name is kept by its name, so "the last 12 months" stays the last 12. */
  const STORE = "arbeidsflate-valg",
    periods = () =>
      A.clk
        ? [
            ...(A.clk === "folk"
              ? [["20 år", num("2026-12-31"), num("2046-12-31")]]
              : A.clk
                ? [["Siste 10 år", num("2016-12-31"), num("2026-12-31")]]
                : []),
            [A.yearly[0] + "–" + A.yearly.at(-1), A.min, A.max],
            ...(A.clk === "folk"
              ? [["Fram til 2040", A.min, num("2040-12-31")]]
              : A.clk === "work"
                ? [
                    ["Målt, til 2025", A.min, num("2025-12-31")],
                    ["Fra i dag", num("2026-12-31"), A.max],
                  ]
                : []),
          ]
        : A.sim
          ? [
              ["20 år", A.min, num("2046-12-31")],
              ["2026–2060", A.min, A.max],
              ["Fram til 2040", A.min, num("2040-12-31")],
            ]
          : A.id === "stortinget"
            ? [
                ["Hele sesjonen", A.from, A.to],
                ["Fra i dag", TODAY, A.max],
              ]
            : A.measures
              ? A.yearly.length > 1
                ? [
                    [A.yearly[0] + "–" + A.yearly.at(-1), A.min, A.max],
                    ...(A.id === "olje" && A.m === "prod" ? [["Fra 2000", num("2000-12-31"), A.max]] : []),
                    ...(A.yearly.includes("2040") ? [["Fram til 2040", A.min, num("2040-12-31")]] : []),
                  ]
                : []
              : A.yearly
                ? [
                    ["2023–2025", A.min, A.max],
                    ["2024–2025", num("2024-12-31"), A.max],
                  ]
                : [
                    ["Siste 10 år", Y10, TODAY],
                    ["Siste 20 år", Y20, TODAY],
                    ["Siste 12 måneder", YA, TODAY],
                    ["Siste 5 år", num("2021-12-29"), TODAY],
                    ["Det som kommer", TODAY, num("2027-12-31")],
                  ],
    shownCols = () =>
      !moneyOnly() && S.ord
        ? [...S.ord.filter((i) => S.cols.has(i)), ...A.cols.map((c, i) => i).filter((i) => S.cols.has(i) && !S.ord.includes(i))]
        : A.cols
            .map((c, i) => i)
            .filter((i) => (moneyOnly() ? A.cols[i].mo || i === 0 : S.cols.has(i) && !(S.ord && S.ord.includes(i))))
            .concat();
  let store = { at: "", norail: false, s: {} };
  try {
    const x = JSON.parse(localStorage.getItem(STORE));
    if (x && x.s) store = x;
  } catch {}
  if (store.v !== 8) {
    store.s = {};
    store.qs = {};
    for (const k in store.s) for (const q of ["from", "to", "t", "per", "loop"]) delete store.s[k][q];
    store.v = 8;
    delete store.tid;
    delete store.norail;
  }
  const fresh = () => ({
    from: A.from,
    to: A.to,
    t: A.to,
    kinds: new Set(A.kinds.map((_, i) => i)),
    dep: "",
    area: "",
    q: "",
    sort: A.sort,
    desc: true,
    view: 0,
    only: "",
    money: true,
    loop: false,
    speed: 1,
    gm: "",
    place: "",
    layers: new Set(["flood", "slide", "clay", "surge"]),
    mon: "",
    over: new Set(),
    haz: false,
    oil: false,
    glyph: A.glyph0 || "farge",
    city: "",
    focus: new Set(),
    cols: new Set(A.cols.map((c, i) => (c.off ? -1 : i)).filter((i) => i >= 0)),
  });
  function snapV() {
    const p = periods().find((p) => p[1] === S.from && p[2] === S.to),
      q = (A.clk && S.own) || S;
    return {
      from: q.from,
      to: q.to,
      t: q.t === q.to ? null : q.t,
      per: p ? p[0] : null,
      kinds: [...S.kinds].map((i) => A.kinds[i][0]),
      dep: S.dep === "" ? "" : DEP[S.dep],
      area: S.area,
      q: S.q,
      sort: S.sort === -2 ? "*" : S.sort < 0 ? "" : A.cols[S.sort].h,
      desc: S.desc,
      view: A.views[S.view][0],
      only: S.only,
      money: S.money,
      loop: S.loop,
      speed: S.speed,
      m: A.measures ? A.m : S.gm,
      place: S.place,
      org: S.org,
      aud: S.aud,
      tema: S.tema,
      flt: flt(navN()),
      over: [...S.over],
      mon: S.mon,
      glyph: S.glyph,
      city: S.city,
      focus: [...S.focus],
      cols: (moneyOnly() ? [...S.cols] : shownCols()).map((i) => A.cols[i].h),
      ord: !!S.ord,
      w: S.w,
      cf: S.cf,
      ticked: [...checked].slice(0, 5000),
    };
  }
  function keep() {
    if (keep.p) return;
    keep.p = 1;
    keep.t = setTimeout(() => {
      keep.p = 0;
      if (!A) return;
      const p = periods().find((p) => p[1] === S.from && p[2] === S.to);
      store.at = A.id;
      store.home = HOME;
      store.norail = $("app").classList.contains("norail");
      store.s[A.id] = snapV();
      try {
        localStorage.setItem(STORE, JSON.stringify(store));
      } catch {}
    }, 250);
  }
  // Everything is kept by its name and looked up again, so a choice that no longer exists is left out and spoils nothing.
  function recall(k) {
    roles0();
    if (A.measures) A.m = k && A.measures.some((x) => x.id === k.m) ? k.m : A.measures[0].id;
    const s = fresh();
    if (A.geo) s.gm = A.geo[0];
    if (A.over && !(k && Array.isArray(k.over))) {
      s.over = new Set(A.over);
      Object.assign(s, sets(s.over));
    }
    if (!k) return s;
    if (A.geo || A.measures) {
      if (A.geo) s.gm = A.geo.includes(k.m) ? k.m : A.geo[0];
      s.place = A.geo && KS.rows.some((r) => r.code === k.place) ? k.place : "";
      s.over = new Set((Array.isArray(k.over) ? k.over : []).filter((x) => OVER.some((g) => g[1].some((l) => l[0] === x))));
      Object.assign(s, sets(s.over));
      s.mon = /^(\d|1[01])$/.test(k.mon) ? k.mon : "";
      s.glyph = GLYPHS.some((x) => x[0] === k.glyph) ? k.glyph : A.glyph0 || "farge";
      s.city = k.city || "";
    }
    const p = k.per && periods().find((p) => p[0] === k.per);
    if (p) {
      s.from = p[1];
      s.to = p[2];
    } else if (k.from < k.to && k.from >= A.min && k.to <= A.max) {
      s.from = k.from;
      s.to = k.to;
    }
    s.t = k.t == null ? s.to : clamp(k.t, s.from, s.to);
    if (Array.isArray(k.kinds)) s.kinds = new Set(k.kinds.map((n) => A.kinds.findIndex((x) => x[0] === n)).filter((i) => i >= 0));
    const d = DEP.indexOf(k.dep);
    s.dep = d >= 0 ? String(d) : "";
    s.area = A.area && A.rows.some((r) => r.area === k.area) ? k.area : "";
    s.q = String(k.q || "");
    const so = k.sort === "" ? -1 : A.cols.findIndex((c) => c.h === k.sort);
    s.sort = k.sort === "" || so >= 0 ? so : s.sort;
    s.desc = !!k.desc;
    s.view = Math.max(
      0,
      A.views.findIndex((v) => v[0] === k.view),
    );
    s.only = ["lit", "checked"].includes(k.only) ? k.only : "";
    s.money = k.money !== false;
    s.loop = !!k.loop;
    s.speed = [0.5, 1, 2, 4].includes(k.speed) ? k.speed : 1;
    if (Array.isArray(k.focus)) s.focus = new Set(k.focus.filter((x) => A.actions.some((a) => a.id === x)));
    if (Array.isArray(k.cols)) {
      const c = k.cols.map((h) => A.cols.findIndex((x) => x.h === h)).filter((i) => i >= 0);
      if (c.length || !k.cols.length) {
        s.cols = new Set(c);
        if (k.ord) s.ord = c;
      }
    }
    s.w = k.w && typeof k.w === "object" ? k.w : {};
    s.cf = {};
    for (const [h, f] of Object.entries(k.cf || {})) if (A.cols.some((c) => c.h === h) && f) s.cf[h] = f;
    return s;
  }
  function open(id, clean) {
    if (id === "stortinget" && NAV.every((n) => !n[1].includes(id))) {
      (store.qs ||= {}).lovendringer = "forslag";
      delete store.s.lovendringer;
      id = "lovendringer";
      history.replaceState(null, "", "#lovendringer");
    }
    if (A?.clk) setClock(null);
    A = U.find((u) => u.id === id) || U.find((u) => u.id === "tvillingen");
    const nav = NAV.find((n) => n[1].includes(partOf(A.id)));
    if (nav && nav[1].length > 1) (store.last ||= {})[nav[0]] = A.id;
    {
      const o = { ...flt("Forvaltningen") },
        one = (o.dep || []).length === 1;
      if (A.dept && (!one || o.dep[0] !== A.name)) {
        o.dep = [A.name];
        store.flt.Forvaltningen = o;
        fltOk.on = null;
      } else if (A.id === "departement" && one) {
        delete o.dep;
        store.flt.Forvaltningen = o;
        if (!Object.keys(o).length) delete store.flt.Forvaltningen;
        fltOk.on = null;
      }
    }
    let k = clean ? null : store.s[A.id];
    if (k && A.id === "tvillingen" && !open.seen)
      k = { desc: true, money: true, sort: "*", cols: k.cols, ord: k.ord, w: k.w, loop: k.loop, speed: k.speed };
    open.seen = 1;
    const q0 = !k && QS[A.id] && !window.__plain ? qOf() : null;
    if (q0?.m) A.m = q0.m;
    S = recall(q0 ? qSnap(q0) : k);
    if (q0) {
      const I = qCols(q0);
      if (I) {
        S.cols = new Set(I);
        S.ord = I;
      }
      if (q0.focus?.length) S.focus = new Set(q0.focus);
    }
    carry();
    const ids = k && k.ticked ? new Set(A.rows.map((r) => r.id)) : null;
    checked = new Set(ids ? k.ticked.filter((x) => ids.has(x)) : []);
    sel = null;
    playing = false;
    pos = new Map();
    shown = 60;
    coneId = null;
    $("app").classList.add("nodet");
    $("app").classList.remove("det");
    $("ttl").textContent = A.title;
    $("abt").textContent = A.about;
    $("abt").hidden = !A.about;
    $("lead").hidden = !A.lead;
    if (A.lead)
      $("lead").replaceChildren(
        kib("KI har lest budsjettet, tallene og rapportene fra Riksrevisjonen og skrevet dette.", A.when),
        el("span", {}, A.lead),
      );
    $("app").classList.toggle("notime", !!A.notime);
    $("app").classList.toggle("yr", !!A.yearly);
    $("src").textContent =
      A.src +
      (A.geo
        ? " Kart: © Kartverket (N1000), forenklet. Nabolandene: Natural Earth. Faresoner: NVE og Kartverket. Tall for kommunene: SSB og kilden som står ved hvert tall. Stedene er funnet av et program i lovtekstene, og noen kan mangle."
        : "");
    [...$("top").querySelectorAll("[data-u]")].forEach((b) =>
      NAV.find((n) => n[0] === b.dataset.u)[1].includes(partOf(A.id))
        ? b.setAttribute("aria-current", "page")
        : b.removeAttribute("aria-current"),
    );
    navMark();
    !navKeep && $("navp").matches(":popover-open") && $("navp").hidePopover();
    if (popN) {
      popN = 0;
      setTimeout(() => navPop($("top").querySelector("[aria-current]")), 350);
    }
    qRail();
    rail();
    bar();
    detail();
    apply();
    speed();
    $("loop").setAttribute("aria-pressed", S.loop);
    if (putView.hold) putView.hold = 0;
    else if (A.id !== "tvillingen" || (window.__hold && S.t < S.to)) {
      S.t = nowT();
      S.tf = null;
      ease2.clear();
      narrow();
    }
    autoplay.go = 0;
    if (!open.shared) autoplay();
    open.shared = 0;
  }
  function rail() {
    subRail();
    lagMenu();
    lagLoad();
    act();
    const pick = (lab, id, opts, key) =>
      el(
        "div",
        {},
        el("label", { class: "lab", for: id }, lab),
        el(
          "select",
          {
            class: "f",
            id,
            onchange: (e) => {
              S[key] = e.target.value;
              apply();
            },
          },
          el("option", { value: "" }, "Alle"),
          opts.map(([v, w]) => el("option", { value: v, selected: String(S[key]) === String(v) ? "" : null }, w)),
        ),
      );
    const per = periods();
    const deps = [...new Set(A.rows.map((r) => r.dep))].filter((x) => x >= 0).sort((a, b) => DEP[a].localeCompare(DEP[b], "nb"));
    const opt = (id, label, node) => el("div", {}, el("label", { class: "lab", for: id }, label), node),
      onmap = A.measures || A.geo,
      GM = A.measures ? A.m : S.gm,
      ones = A.measures
        ? A.meas
        : (A.geo || []).map((id) => (id === "own" ? { id, name: ownName()[0], level: "k" } : KS.meas.find((x) => x.id === id))),
      mg = onmap
        ? [
            opt(
              "mea",
              A.measures ? "Hva vil du se" : "Fargen på kartet viser",
              el(
                "select",
                { class: "f", id: "mea", onchange: (e) => setMeasure(e.target.value) },
                [
                  [(x) => x.level === "k" && !x.part, "Folk, økonomi og framtid"],
                  [(x) => x.part === "Penger", "Penger"],
                  [(x) => x.part === "Regler", "Regler"],
                  [(x) => x.part === "Hva tjenestene koster", "Hva tjenestene koster"],
                  [(x) => x.part === "fig", "Alle tall fra SSB"],
                  [(x) => x.level === "o", "Felt på norsk sokkel"],
                  [(x) => x.level === "b", "Bydeler i Oslo, Bergen, Stavanger og Trondheim"],
                ]
                  .map(([f, w]) => [w, ones.filter(f)])
                  .filter((x) => x[1].length)
                  .map(([w, L]) =>
                    el(
                      "optgroup",
                      { label: w },
                      L.map((x) => el("option", { value: x.id, selected: x.id === GM ? "" : null }, x.name)),
                    ),
                  ),
              ),
            ),
            A.measures && A.measure().level === "b"
              ? el(
                  "div",
                  { class: "chips", style: "margin-top:8px", role: "group", "aria-label": "By" },
                  ["", "Oslo", "Bergen", "Stavanger", "Trondheim"].map((c) =>
                    el(
                      "button",
                      {
                        type: "button",
                        class: "chip",
                        "aria-pressed": S.city === c,
                        onclick: () => {
                          S.city = c;
                          rail();
                          apply();
                        },
                      },
                      c || "Alle fire",
                    ),
                  ),
                )
              : null,
            A.id === "olje" || !A.measures
              ? null
              : opt(
                  "home",
                  "Din kommune",
                  el(
                    "select",
                    {
                      class: "f",
                      id: "home",
                      onchange: (e) => {
                        return lockTo(e.target.value.slice(1));
                        const r = KS.rows.find((x) => x.id === HOME);
                        if (r) {
                          if (GEO().measure().level === "b") setMeasure("old");
                          sel = null;
                          choose(r);
                        }
                        if (A.kpis) figures();
                        keep();
                        wake();
                      },
                    },
                    el("option", { value: "" }, "Velg kommune"),
                    KS.rows
                      .filter((r) => r.level === "k")
                      .sort((a, b) => a.name.localeCompare(b.name, "nb"))
                      .map((r) => el("option", { value: r.id, selected: HOME === r.id ? "" : null }, r.name)),
                  ),
                ),
            opt(
              "spot",
              "Finn et sted på kartet",
              el("input", {
                class: "f",
                id: "spot",
                type: "search",
                list: "spots",
                placeholder: "F.eks. Lofoten eller Røros",
                autocomplete: "off",
                onchange: (e) => goTo(e.target.value),
              }),
            ),
          ]
        : [];
    timePick(per);
    const mapTools = [A.measures ? null : mg[0], mg.at(-1)].filter(Boolean),
      inPlace = !A.measures && A.rows.some((r) => r.places),
      nk = (i) => A.rows.reduce((n, r) => n + (r.kind === i), 0),
      all = A.kinds.every((_, i) => S.kinds.has(i)),
      put2 = () => {
        if (!S.kinds.size) A.kinds.forEach((_, i) => S.kinds.add(i));
        rail();
        apply();
      };
    $("mapt").replaceChildren(...mapTools);
    $("asp").replaceChildren(...[...(A.sim ? simRail() : []), ...(A.measures ? mg.slice(0, -1) : [])].filter(Boolean));
    $("asp").hidden = !$("asp").children.length;
    $("cats").replaceChildren(...(A.cats ? SIX.cat.map((c) => el("p", {}, out(c[1], c[0]))) : []));
  }
  function span(a, b) {
    S.from = a;
    S.to = b;
    S.t = b;
    playing = false;
    rail();
    apply();
  }
  function setMeasure(id) {
    if (!A.measures) {
      S.gm = id;
      layout();
      rail();
      mark();
      return;
    }
    A.m = id;
    const x = A.measure();
    S.from = A.from;
    S.to = A.to;
    S.t = A.to;
    S.tf = null;
    playing = false;
    if (sel && sel.level !== x.level) {
      sel = null;
      $("app").classList.add("nodet");
      $("app").classList.remove("det");
    }
    $("src").textContent = A.src;
    rail();
    apply();
    detail();
  }
  function apply() {
    if (A.river) S.money = S.kinds.has(6);
    const ck = setClock(clockOf());
    $("app").classList.toggle("yr", !!A.yearly);
    if (ck) {
      timePick(periods());
      if ($("asp")) hist();
    }
    act();
    base = A.rows.filter((r) => through(r));
    narrow();
  }
  function narrow(jump) {
    const q = S.q.toLowerCase();
    const F = S.focus.size ? new Set(focus().flatMap(actOf)) : null,
      at = -1;
    vis = base.filter(
      (r) =>
        (!F || F.has(r)) &&
        (at < 0 || (r.places && r.places.has(at))) &&
        (!q || r.name.toLowerCase().includes(q) || (r.area || "").toLowerCase().includes(q) || (r.who || "").toLowerCase().includes(q)) &&
        (S.only !== "lit" || lit(r)) &&
        (S.only !== "checked" || checked.has(r.id)) &&
        (!A.only || lit(r)),
    );
    sorted();
    figures();
    layout(jump);
    table();
    hist();
    mark();
  }
  function sorted() {
    const c =
      moneyOnly() && !A.cols[S.sort]?.mo
        ? A.cols.find((x) => x.mo)
        : S.sort === -2
          ? { v: (r) => (r.pay ? 1e6 + (r.pay[0][1] || r.pay[1][1]) : r.a ? 5e5 + r.a.at(-1) : r.size) }
          : S.sort < 0
            ? { v: (r) => r.name }
            : A.cols[S.sort];
    const k = new Map(vis.map((r) => [r, c.v(r)]));
    const me = A.id === "kommune" && S.place ? S.place : null;
    vis.sort((a, b) => {
      if (me && (a.code === me) !== (b.code === me)) return a.code === me ? -1 : 1;
      const x = k.get(a),
        y = k.get(b);
      if ((x == null || x === "–") !== (y == null || y === "–")) return x == null || x === "–" ? 1 : -1;
      const d = typeof x === "number" || typeof y === "number" ? (x ?? -1e9) - (y ?? -1e9) : String(x).localeCompare(String(y), "nb");
      return (S.desc ? -d : d) || (A.id === "tvillingen" ? b.size - a.size : 0) || a.name.localeCompare(b.name, "nb");
    });
  }
  function figures() {
    figures.t = S.t;
    $("kpis").replaceChildren(
      ...(isFolk() || isFM() ? folkKpis() : A.id === "min" && !A.codes ? deskKpis() : A.kpis(base, S))
        .filter((x) => x[0] !== "0")
        .map(([v, w, a, c, at]) => {
          const row = el("div", { class: "kpi" }, el("div", {}, el("strong", {}, v), el("span", {}, w)));
          if (a && a.length > 1) {
            const mx = Math.max(...a),
              mn = Math.min(...a) * 0.92,
              x = (i) => 3 + (i / (a.length - 1)) * 98,
              y = (n) => 36 - ((n - mn) / (mx - mn || 1)) * 32,
              k = at ?? a.length - 1,
              ns = "http://www.w3.org/2000/svg",
              s = document.createElementNS(ns, "svg");
            s.setAttribute("viewBox", "0 0 104 40");
            s.setAttribute("aria-hidden", "true");
            for (const [tag, at2] of [
              [
                "polyline",
                { points: a.map((n, i) => x(i) + "," + y(n)).join(" "), fill: "none", stroke: "var(--" + c + ")", "stroke-width": 1.8 },
              ],
              ["circle", { cx: x(k), cy: y(a[k]), r: 3.6, fill: "var(--" + c + ")" }],
            ]) {
              const e = document.createElementNS(ns, tag);
              for (const [n, q] of Object.entries(at2)) e.setAttribute(n, q);
              s.append(e);
            }
            row.append(s);
          }
          return row;
        }),
    );
  }
  /* ---- The picture: one dot for each row. A new picture only gives the dots new places, so the same dot moves. ---- */
  let cone = null,
    coneId = null,
    spin = 0,
    whirl = 0,
    turn = null;
  const ensure = (r) => {
      let p = pos.get(r.id);
      if (!p) {
        p = { x: W / 2 + (Math.random() - 0.5) * W * 0.5, y: H / 2 + (Math.random() - 0.5) * 40, a: 0, r: 2 };
        pos.set(r.id, p);
      }
      return p;
    },
    put = (r, x, y, rad) => {
      const p = ensure(r);
      p.fx = p.x;
      p.fy = p.y;
      p.fa = p.a;
      p.fr = p.r;
      p.tx = x;
      p.ty = y;
      p.ta = 1;
      p.tr = rad;
      p.on = 1;
      p.row = r;
      p.cone = null;
    };
  /* ---- A thousand people in the services they use, and what the services cost by age. The same reckoning as on the SIM Norge page (sim_people.js), here for the
   country or for one kommune. How many there are of each age is SSB's; that each age uses the services as the whole country does today, is assumed. ---- */
  const LAGS = [
      ["De minste", "0–5 år", 0, 5, "surge"],
      ["Barn og unge", "6–19 år", 6, 19, "guide"],
      ["I arbeidsfør alder", "20–66 år", 20, 66, "law"],
      ["Pensjonister", "67–79 år", 67, 79, "reg"],
      ["De eldste", "80 år og eldre", 80, 105, "gas"],
    ],
    ROOM = [
      [4, "Sykehjem", ["nursing_home"]],
      [4, "Hjemmetjeneste", ["home_care"]],
      [4, "Uten daglig omsorg", null],
      [3, "Sykehjem", ["nursing_home"]],
      [3, "Hjemmetjeneste", ["home_care"]],
      [3, "Uten daglig omsorg", null],
      [2, "Omsorg under 67 år", ["nursing_home", "home_care"]],
      [2, "Studerer", ["university", "upper_secondary"]],
      [2, "Resten", null],
      [1, "Grunnskole", ["school"]],
      [1, "Videregående", ["upper_secondary", "university"]],
      [1, "Resten", null],
      [0, "Barnehage", ["kindergarten"]],
      [0, "Hjemme", null],
    ];
  let FOLK = null,
    FK = null,
    men = [],
    hills = null,
    folkMoves = false,
    folkHits = [];
  const isFolk = () => A && (A.views[S.view][1] === "rooms" || A.views[S.view][1] === "land"),
    add = (L, f = (x) => x) => L.reduce((n, x) => n + f(x), 0);
  async function getFolk() {
    if (FOLK) return;
    FOLK = { wait: 1 };
    try {
      const d = await (await fetch("lag-folk.json")).json(),
        N = d.cuts.length,
        all = Array.from({ length: 25 }, () => Array(N).fill(0));
      for (const c in d.k) d.k[c].forEach((b, y) => b.forEach((n, i) => (all[y][i] += n)));
      const lay = d.cuts.map((a) => LAGS.findIndex((l) => a >= l[2] && a <= l[3]));
      for (const v of d.s) {
        v.rate = Array(N).fill(0);
        for (const [a, b, n] of v.ages) {
          const I = d.cuts.map((c, i) => i).filter((i) => d.cuts[i] >= a && (b == null || d.cuts[i] <= b)),
            p = add(I, (i) => all[0][i]);
          I.forEach((i) => (v.rate[i] += n / p));
        }
      }
      FOLK = { ...d, all, lay, N, paths: new Map() };
    } catch {
      FOLK = null;
      return;
    }
    if (isFolk() || isFM()) {
      layout();
      wake();
    }
    figures();
  }
  function pathOf(code) {
    if (FOLK.paths.has(code)) return FOLK.paths.get(code);
    const Y = code ? FOLK.k[code] : FOLK.all,
      { s: SV, lay } = FOLK,
      unit = add(Y[0]) / 1000,
      P = Y.map((b, i) => {
        const layers = LAGS.map((_, k) => add(b, () => 0));
        b.forEach((n, j) => (layers[lay[j]] += n));
        const use = new Map(
          SV.map((v) => {
            const by = [0, 0, 0, 0, 0];
            b.forEach((n, j) => (by[lay[j]] += n * v.rate[j]));
            return [v.id, by];
          }),
        );
        const rooms = ROOM.map(([k, , h]) =>
          h
            ? add(h, (id) =>
                k === 2 && (id === "nursing_home" || id === "home_care")
                  ? use.get(id)[0] + use.get(id)[1] + use.get(id)[2]
                  : use.get(id)[k],
              )
            : 0,
        );
        ROOM.forEach(([k, , h], q) => {
          if (!h) rooms[q] = Math.max(0, layers[k] - add(ROOM.map((x, z) => (x[0] === k && x[2] ? rooms[z] : 0))));
        });
        const ex = rooms.map((n) => n / unit),
          fig = ex.map(Math.floor),
          left = Math.round(add(ex)) - add(fig);
        ex.map((x, q) => [x - fig[q], q])
          .sort((a, c) => c[0] - a[0] || a[1] - c[1])
          .slice(0, left)
          .forEach((x) => fig[x[1]]++);
        const rows = SV.map((v) => ({ v, by: use.get(v.id), n: add(use.get(v.id)) })),
          kr = add(rows, (q) => q.n * q.v.one);
        return { y: 2026 + i, b, layers, rooms, fig, rows, kr, each: kr / layers[2] };
      });
    P.unit = unit;
    FOLK.paths.set(code, P);
    return P;
  }
  function simFolk() {
    const { path } = simRun();
    if (simHeld.folk && simHeld.folk.key === simHeld.key) return simHeld.folk.P;
    FOLK.k["§"] = path.map((a) => {
      const b = Array(FOLK.N).fill(0);
      a.ages.forEach((n, i) => {
        let j = FOLK.N - 1;
        while (FOLK.cuts[j] > i) j--;
        b[j] += n;
      });
      return b;
    });
    FOLK.paths.delete("§");
    const P = pathOf("§");
    simHeld.folk = { key: simHeld.key, P };
    return P;
  }
  const folkNow = () => {
      if (A.sim) {
        const P = simFolk(),
          y = clamp(+A.yr(S.t) - 2026, 0, P.length - 1);
        return { P, first: P[0], now: P[y], code: "§", name: simName() };
      }
      const gk = A.measures || A.id === "min" ? gs() : S.place ? KS.rows.find((r) => r.code === S.place && r.level === "k") : null,
        code = gk?.level === "k" && FOLK.k[gk.code] ? gk.code : "",
        P = pathOf(code),
        y = clamp(+A.yr(S.t) - 2026, 0, 24);
      return { P, first: P[0], now: P[y], code, name: code ? gk.name : "Norge" };
    },
    money = (n) => (n >= 1e9 ? nf(n / 1e9, n < 2e10 ? 1 : 0) + " mrd. kr" : nf(n / 1e6) + " mill. kr"),
    krn = (n) => (n >= 1e6 ? nf(n / 1e6, 2) + " mill. kr" : nf(Math.round(n / 100) * 100) + " kr"),
    pct = (a, b) => {
      const p = Math.round((b / a - 1) * 100);
      return p ? (p > 0 ? "opp " : "ned ") + Math.abs(p) + " %" : "som";
    };
  function folkKpis() {
    if (!FOLK || FOLK.wait) return [];
    const { P, first, now } = folkNow(),
      k = now.y - 2026,
      w = (a, b) => (k ? ", " + pct(a, b) + " i 2026" : "");
    return [
      [
        money(now.kr),
        "koster elleve tjenester i " +
          now.y +
          (k ? ", " + pct(first.kr, now.kr).replace("som", "likt med") + (pct(first.kr, now.kr) === "som" ? " 2026" : " siden 2026") : ""),
        P.map((p) => p.kr),
        "law",
        k,
      ],
      [krn(now.each), "for hver person mellom 20 og 66 år", P.map((p) => p.each), "svc", k],
      [
        money(add(penBy(now.b))),
        "i pensjon og uføretrygd fra folketrygden" + w(add(penBy(first.b)), add(penBy(now.b))),
        P.map((p) => add((p.pen ||= penBy(p.b)))),
        "sol",
        k,
      ],
      [nf(now.layers[4]), "er 80 år eller eldre", P.map((p) => p.layers[4]), "gas", k],
    ];
  }
  const priceOf = (q, p) => {
    const [k, , h] = ROOM[q],
      L = p.rows.filter((x) => h.includes(x.v.id)),
      n = add(L, (x) => x.by[k]);
    return n ? add(L, (x) => x.by[k] * x.v.one) / n : add(L, (x) => x.v.one) / L.length;
  };
  function folkLayout() {
    if (!FOLK || FOLK.wait) {
      getFolk();
      $("say").replaceChildren("Henter folkene …");
      return;
    }
    const { P, first, now, name } = folkNow(),
      rooms = A.views[S.view][1] === "rooms";
    $("say").replaceChildren(
      el("b", {}, name + (rooms ? (A.sim ? ", tusen mennesker, " : " som tusen mennesker, ") : ", kostnad etter alder, ") + now.y),
      rooms
        ? "Skatt på inntekt og formue mot elleve tjenester og pensjon. Moms, sykepenger og barnetrygd er ikke med." +
            (now.y > 2026 ? " Stiplet: 2026." : "")
        : "Bredde: hvor mange. Høyde: hva én koster i året. Stiplet strek er 2026.",
    );
    if (rooms) {
      if (!FK || FK.P !== P || FK.W !== W || FK.H !== H) FK = { P, W, H, ...fitRooms(P) };
      const left = now.fig.slice(),
        loose = [];
      men = men.filter((m) => {
        if (left[m.room] > 0) {
          left[m.room]--;
          return true;
        }
        loose.push(m);
        return false;
      });
      left.forEach((n, i) => {
        for (; n > 0; n--) {
          const m = loose.pop() || { x: null };
          m.room = i;
          men.push(m);
        }
      });
    }
    wake();
  }
  // A person is as large everywhere. Only the money changes size: what each age pays in tax to the left, what its services cost to the right, on one scale.
  const penBy = (b) => {
      const t = [0, 0, 0, 0, 0];
      b.forEach((n, j) => (t[FOLK.lay[j]] += n * FOLK.pen.rate[j]));
      return t;
    },
    taxBy = (b) => {
      const t = [0, 0, 0, 0, 0];
      b.forEach((n, j) => (t[FOLK.lay[j]] += n * FOLK.tax.rate[j]));
      return t;
    },
    costBy = (p, k) => add(p.rows, (x) => x.by[k] * x.v.one),
    each2 = (n, m) => (m > 0 ? krn(n / m) + " hver" : "");
  function fitRooms(P) {
    P.forEach((p) => {
      p.tax ||= taxBy(p.b);
      p.cost ||= LAGS.map((_, k) => costBy(p, k));
      p.pen ||= penBy(p.b);
    });
    const sm = W < 720,
      top0 = sm ? 92 : 98,
      gap = sm ? 10 : 18,
      lw = sm ? 8 : 158,
      mT = Math.max(...P.flatMap((p) => p.tax)),
      mK = Math.max(...P.flatMap((p) => p.cost.map((v, k) => v + p.pen[k]))),
      zone = sm ? W - 16 : clamp(W * 0.42, 330, 720),
      co = sm ? clamp((zone * mK) / (mT + mK), 110, zone * 0.6) : Math.max(clamp(W * 0.17, 140, 262), (zone * mK) / (mT + mK)),
      px = Math.min((zone - co) / mT, co / mK),
      ax = W - (sm ? 8 : 16) - co,
      mw = sm ? W - 16 : W - lw - zone - 16 - 30,
      x0 = lw,
      head = sm ? 50 : 36,
      below = sm ? 42 : 0,
      most = ROOM.map((_, i) => Math.max(...P.map((p) => p.fig[i]), 1)),
      room = H - top0 - 4,
      low = sm ? 0 : clamp(room / 5.4 - 6, 64, 100) * 0.83 - head - 8 > 22 ? clamp(room / 5.4 - 6, 64, 100) * 0.83 - head - 8 : 22;
    g.font = "600 13px system-ui,sans-serif";
    const named = ROOM.map((x) => g.measureText(x[1]).width + 4);
    for (let c = 22; c > 3; c *= 0.98) {
      const ch = c * 1.5,
        band = [],
        at = [];
      let need = 0,
        ok = true;
      const wOf = (i, r) => Math.max(named[i], Math.ceil(most[i] / r) * c);
      for (const k of [4, 3, 2, 1, 0]) {
        const I = ROOM.map((r, i) => i).filter((i) => ROOM[i][0] === k);
        let r = 1,
          w;
        for (; r < 60; r++) {
          w = add(I, (i) => wOf(i, r)) + gap * (I.length - 1);
          if (w <= mw) break;
        }
        if (r >= 60) ok = false;
        while (!sm && (r + 1) * ch <= low && r < 4) r++;
        const h = Math.max(r * ch, low);
        band[k] = { r, h: h + head + below + 8, ph: h };
        need += band[k].h + 6;
      }
      if ((ok && need <= room) || c < 3.2) {
        const free = Math.max(0, room - need) / 5;
        let y = top0;
        for (const k of [4, 3, 2, 1, 0]) {
          const b = band[k];
          b.y = y;
          b.h += free;
          let x = x0;
          ROOM.forEach((q, i) => {
            if (q[0] !== k) return;
            const w = wOf(i, b.r);
            at[i] = { x, y: y + head + free * 0.4, w, r: b.r, h: b.ph };
            x += w + gap;
          });
          y += b.h + 6;
        }
        return { at, band, c, ch, sm, mw, x0, ax, px, left: zone - co, co, top0 };
      }
    }
  }
  function person(x, y, s, c) {
    g.fillStyle = c;
    g.beginPath();
    g.arc(x, y - s * 1.1, s * 0.62, 0, 7);
    g.fill();
    g.beginPath();
    g.moveTo(x - s * 0.9, y + s * 1.3);
    g.quadraticCurveTo(x - s * 0.9, y - s * 0.4, x, y - s * 0.4);
    g.quadraticCurveTo(x + s * 0.9, y - s * 0.4, x + s * 0.9, y + s * 1.3);
    g.fill();
  }
  function drawFolk() {
    folkMoves = false;
    folkHits = [];
    if (!FOLK || FOLK.wait) return;
    const f = folkNow();
    A.views[S.view][1] === "rooms" ? drawRooms(f) : drawLand(f);
  }
  const roomFacts = (i, { first, now, name }) => {
    const [k, n, h] = ROOM[i],
      u = now.rooms[i],
      a = first.rooms[i];
    return {
      k: "folk",
      name: n,
      sub: LAGS[k][0] + ", " + LAGS[k][1] + ". " + name + ", " + now.y,
      facts: [
        ["Av tusen", nf(now.fig[i]) + (now.y > 2026 ? " (2026: " + nf(first.fig[i]) + ")" : "")],
        ["Mennesker", nf(Math.round(u))],
        ...(now.y > 2026 ? [["Siden 2026", (u >= a ? "+" : "−") + nf(Math.abs(Math.round(u - a)))]] : []),
        ...(h
          ? [
              ["Koster for én i året", krn(priceOf(i, now))],
              ["Koster i alt", money(u * priceOf(i, now))],
            ]
          : []),
      ],
      src: h
        ? FOLK.s.filter((v) => h.includes(v.id)).flatMap((v) => v.links)
        : [["SSB, tabell 14746", "https://www.ssb.no/statbank/table/14746"]],
    };
  };
  function moneyBar(x, y, w, h, side, f, col, parts) {
    const dir = side === "in" ? -1 : 1;
    g.globalAlpha = 1;
    let a = 0;
    for (const [v, al, n, cl] of parts) {
      const l = v * w;
      g.globalAlpha = al;
      g.fillStyle = cl || col;
      g.fillRect(dir < 0 ? x - a - l : x + a, y, Math.max(0.6, l - (parts.length > 1 ? 1.5 : 0)), h);
      g.globalAlpha = 1;
      if (n) {
        g.font = "600 12.5px system-ui,sans-serif";
        if (g.measureText(n).width + 12 < l && h > 17) write(n, x + a + 6, y + h / 2 + 4.5, { b: 1, z: 12.5, halo: rgba(C.stage, 0.55) });
      }
      a += l;
    }
    if (f != null) {
      g.setLineDash([4, 3]);
      g.lineWidth = 1.5;
      g.strokeStyle = C.ink;
      g.strokeRect(dir < 0 ? x - f * w : x, y - 2.5, f * w, h + 5);
      g.setLineDash([]);
    }
  }
  function drawRooms(f) {
    if (!FK) return;
    const { at, band, c, ch, sm, mw, x0, ax, px, left, co, top0 } = FK,
      { first, now } = f,
      F = now.fig,
      F0 = first.fig,
      xi = ax - 2,
      xo = ax + 2,
      late = now.y > 2026,
      src = [
        ["SSB, tabell 10942", "https://www.ssb.no/statbank/table/10942"],
        ["SSB, tabell 14746", "https://www.ssb.no/statbank/table/14746"],
      ];
    const hd = sm ? 12 : co < 235 ? 13.5 : 15,
      hy = top0 - (sm ? 10 : 14);
    if (!sm) write(late ? nf(add(F)) + " mennesker der det var 1000 i 2026" : "Tusen mennesker", x0, hy, { b: 1, z: 15, halo: C.stage });
    write(sm ? "Skatt " + money(add(now.tax)) : "Betaler " + money(add(now.tax)) + " i skatt", xi - 8, hy, {
      al: "right",
      b: 1,
      z: hd,
      c: "in",
      halo: C.stage,
    });
    {
      const t1 = (sm ? "Ut " : "Tjenester ") + nf(now.kr / 1e9),
        t2 = " + pensjon " + nf(add(now.pen) / 1e9) + (sm ? "" : " mrd.");
      write(t1, xo + 8, hy, { b: 1, z: hd, c: "out", halo: C.stage });
      g.font = "600 " + hd + "px system-ui,sans-serif";
      const w1 = g.measureText(t1).width;
      if (w1 + g.measureText(t2).width + 8 <= co + 12) write(t2, xo + 8 + w1, hy, { b: 1, z: hd, c: "sol", halo: C.stage });
      else write(" + pensjon " + nf(add(now.pen) / 1e9), xo + 8 + w1, hy, { b: 1, z: hd, c: "sol", halo: C.stage });
    }
    LAGS.forEach(([n, ages, , , cc], k) => {
      const b = band[k],
        o = { halo: C.stage },
        N = add(ROOM.map((r, i) => (r[0] === k ? F[i] : 0))),
        d = N - add(ROOM.map((r, i) => (r[0] === k ? F0[i] : 0))),
        since = late ? (d ? (d > 0 ? "+" : "−") + Math.abs(d) + " siden 2026" : "som i 2026") : "";
      g.globalAlpha = 0.075;
      g.fillStyle = C[cc];
      g.fillRect(0, b.y, W, b.h);
      g.globalAlpha = 1;
      g.fillRect(0, b.y, 4, b.h);
      if (sm) {
        write(nf(N) + " " + n, 10, b.y + 16, { ...o, b: 1, z: 14 });
        write(ages + (since ? ", " + since : ""), 10 + g.measureText(nf(N) + " " + n).width + 10, b.y + 16, { ...o, z: 12, soft: 1 });
      } else if (b.h > 92) {
        const m = b.y + b.h / 2;
        write(nf(N), 16, m - 14, { ...o, b: 1, z: 27 });
        write(n, 16, m + 6, { ...o, b: 1, z: 14 });
        write(ages, 16, m + 23, { ...o, z: 12.5, soft: 1 });
        if (since) write(since, 16, m + 39, { ...o, z: 12.5, soft: 1 });
      } else {
        const m = b.y + b.h / 2;
        write(nf(N), 16, m - 6, { ...o, b: 1, z: 21 });
        write(n, 16, m + 10, { ...o, b: 1, z: 13 });
        write(ages + (late ? " (" + (d > 0 ? "+" : d < 0 ? "−" : "±") + Math.abs(d) + ")" : ""), 16, m + 25, { ...o, z: 12, soft: 1 });
      }
      const T = now.tax[k],
        K = now.cost[k],
        G2 = now.pen[k],
        KG = K + G2,
        KG0 = first.cost[k] + first.pen[k],
        tall = !sm && b.h > 79,
        bh = sm ? 15 : Math.min(46, b.h - (tall ? 53 : 38)),
        y = sm ? b.y + b.h - 21 : b.y + (b.h - bh) / 2 + (tall ? 3 : 10),
        ly = y - (sm ? 6 : 11),
        w = 1,
        z = sm ? 12 : 14.5,
        ppl = now.layers[k];
      moneyBar(xi, y, w, bh, "in", late ? first.tax[k] * px : null, C.in, [[T * px, 0.85]]);
      const L = now.rows
          .map((x) => [
            x.v.n
              .replace(" for voksne", "")
              .replace("Universitet og høgskole", "Universitet")
              .replace("Videregående skole", "Videregående"),
            x.by[k] * x.v.one,
          ])
          .sort((a, b) => b[1] - a[1]),
        parts = L.map(([, v], q) => [v * px, [0.95, 0.72, 0.55, 0.42][Math.min(q, 3)]]).filter((p) => p[0] > 0.6);
      if (G2 > 1e8) parts.push([G2 * px, 0.85, null, C.sol]);
      moneyBar(xo, y, w, bh, "out", late ? KG0 * px : null, C.out, parts);
      const tw = T > 1e8 ? money(T) : "Ingen",
        e1 = T > 1e8 ? each2(T, ppl) : "",
        e2 = each2(KG, ppl);
      g.font = "600 " + z + "px system-ui,sans-serif";
      write(tw, xi - 5, ly, { ...o, al: "right", b: 1, z });
      if (!sm) {
        const t1 = g.measureText(tw).width;
        if (e1) write(e1, xi - t1 - 15, ly, { ...o, al: "right", z: 13, soft: 1 });
      }
      write(money(KG), xo + 5, ly, { ...o, b: 1, z });
      if (!sm) {
        const t2 = g.measureText(money(KG)).width;
        write(e2, xo + t2 + 15, ly, { ...o, z: 13, soft: 1 });
      }
      if (tall)
        write(
          [...L, ["Pensjon og uføretrygd", G2]]
            .sort((a, b) => b[1] - a[1])
            .slice(0, 2)
            .map((q) => q[0] + " " + nf(q[1] / 1e9))
            .join(", "),
          xo + 5,
          y + bh + 16,
          { ...o, z: 12.5, soft: 1, w: co },
        );
      const cmp = (a, q) => (late ? " (2026: " + money(q) + ")" : "");
      folkHits.push([
        xi - left,
        y - 28,
        left,
        bh + 34,
        () => ({
          k: "folk",
          name: "Skatt fra " + n.toLowerCase(),
          sub: ages + ". " + f.name + ", " + now.y,
          facts: [
            ["Betaler i alt", money(T) + cmp(T, first.tax[k])],
            ["I snitt for hver", krn(T / ppl)],
            ["Hva som er med", "Skatt på inntekt, pensjon og formue, og trygdeavgift. Moms, avgifter og arbeidsgiveravgift er ikke med."],
            ["Slik er det regnet", "SSBs snitt for hver alder i 2025, ganget med hvor mange de er. Skatten er holdt på nivået i 2025."],
          ],
          src,
        }),
      ]);
      folkHits.push([
        xo,
        y - 28,
        co,
        bh + 34,
        () => ({
          k: "folk",
          name: "Tjenester og pensjon til " + n.toLowerCase(),
          sub: ages + ". " + f.name + ", " + now.y,
          facts: [
            ["Koster i alt", money(KG) + cmp(KG, KG0)],
            ["I snitt for hver", krn(KG / ppl)],
            ...(G2 > 1e8 ? [["Pensjon og uføretrygd", money(G2) + cmp(G2, first.pen[k])]] : []),
            ["Elleve tjenester", money(K)],
            ...now.rows
              .filter((x) => x.by[k] * x.v.one > K * 0.01)
              .sort((a, b) => b.by[k] * b.v.one - a.by[k] * a.v.one)
              .map((x) => [x.v.n, money(x.by[k] * x.v.one)]),
            [
              "Slik er pensjonen regnet",
              "SSBs snitt av ytelser fra folketrygden for hver alder i 2025, ganget med hvor mange de er. SSB sier ikke i tabellen hvilke ytelser som er med. Summen, 454 mrd., svarer til alderspensjon og uføretrygd i statsbudsjettet. Tjenestepensjon er ikke med.",
            ],
            [
              "Ikke med",
              "Barnetrygd og andre ytelser uten skatt. Vi har heller ikke tall etter alder for sykepenger, dagpenger og foreldrepenger.",
            ],
          ],
          src: [["SSB, tabell 10942", "https://www.ssb.no/statbank/table/10942"], ...FOLK.s.flatMap((v) => v.links)].filter(
            (l, i, a) => a.findIndex((q) => q[1] === l[1]) === i,
          ),
        }),
      ]);
    });
    g.fillStyle = C.ink;
    g.globalAlpha = 0.5;
    g.fillRect(ax - 0.75, sm ? -9 : top0, 1.5, sm ? 0 : H - top0 - 8);
    g.globalAlpha = 1;
    const spot = (i, q) => {
      const a = at[i],
        col = Math.floor(q / a.r),
        row = q % a.r;
      return [a.x + (col + 0.5) * c, a.y + a.h - (row + 0.5) * ch];
    };
    ROOM.forEach(([k, n, h], i) => {
      const a = at[i],
        d = F[i] - F0[i];
      write(n, a.x, a.y - 19, { b: 1, z: 13, halo: C.stage });
      write(nf(F[i]) + (d ? " (" + (d > 0 ? "+" : "−") + Math.abs(d) + ")" : ""), a.x, a.y - 5, { z: 12.5, soft: 1, halo: C.stage });
      folkHits.push([a.x, a.y - 32, a.w, a.h + 32, () => roomFacts(i, f)]);
    });
    const seat = ROOM.map(() => 0),
      e = calm ? 1 : 0.13,
      s = c * 0.43;
    for (const m of men) {
      const q = seat[m.room]++,
        [x, y] = spot(m.room, q);
      if (m.x === null) {
        m.x = x;
        m.y = y;
      } else {
        m.x += (x - m.x) * e;
        m.y += (y - m.y) * e;
        if (Math.hypot(x - m.x, y - m.y) > 0.4) folkMoves = true;
        else {
          m.x = x;
          m.y = y;
        }
      }
      g.globalAlpha = late && q >= F0[m.room] ? 1 : 0.68;
      person(m.x, m.y, s, C[LAGS[ROOM[m.room][0]][4]]);
    }
    g.globalAlpha = 1;
  }
  // Each layer keeps its place, with room for as many as in its fullest year, so that the line of 2026 lies on its own hill.
  function drawLand(f) {
    const { P, first, now } = f,
      { s: SV, lay, N } = FOLK,
      sm = W < 640,
      foot = H - 76,
      top = sm ? 96 : 84,
      gap = sm ? 5 : 14,
      widest = LAGS.map((_, k) => Math.max(...P.map((p) => p.layers[k]))),
      u = (W - 20 - gap * 4) / add(widest),
      cost = Array.from({ length: N }, (_, j) => add(SV, (v) => v.rate[j] * v.one)),
      tall = (foot - top) / Math.max(...cost),
      at = widest.map((_, k) => 10 + add(widest.slice(0, k)) * u + gap * k);
    if (!hills || hills.P !== P) hills = { P, b: now.b.slice() };
    const e = calm ? 1 : 0.12;
    hills.b = hills.b.map((n, j) => {
      const d = now.b[j] - n;
      if (Math.abs(d) * u > 0.2) {
        folkMoves = true;
        return n + d * e;
      }
      return now.b[j];
    });
    write("Kroner i året for én person", 10, top - 10, { z: 12.5, soft: 1, halo: C.stage });
    for (const v of [1e5, 2e5, 3e5])
      if (v * tall < foot - top) {
        g.fillStyle = C.line;
        g.fillRect(0, foot - v * tall, W, 1);
        write(nf(v), at[3] - 8, foot - v * tall - 5, { al: "right", z: 12, soft: 1, halo: C.stage });
      }
    const order = [...SV].sort((a, b) => first.rows.find((x) => x.v === b).n * b.one - first.rows.find((x) => x.v === a).n * a.one);
    let prev = -20;
    LAGS.forEach(([n, ages, , , c], k) => {
      let x = at[k];
      const seen = new Map(),
        I = lay.map((l, j) => j).filter((j) => lay[j] === k),
        end = at[k] + add(I, (j) => hills.b[j]) * u;
      for (const j of I) {
        const x2 = x + hills.b[j] * u;
        let y = foot;
        order.forEach((v, q) => {
          const h = v.rate[j] * v.one * tall;
          y -= h;
          if (h < 0.1) return;
          g.fillStyle = C[c];
          g.globalAlpha = [0.86, 0.5, 0.7, 0.4, 0.62][q % 5];
          g.fillRect(x, y, x2 - x + 0.4, h);
          if (h > 15) {
            const o = seen.get(v);
            if (!o || h > o.h) seen.set(v, { x: o ? o.x : x, x2, y: y + h / 2 + 4, h });
            else o.x2 = x2;
          }
        });
        x = x2;
      }
      g.globalAlpha = 1;
      for (const [v, o] of seen) {
        g.font = "600 12.5px system-ui,sans-serif";
        const w = v.n.replace(" for voksne", "");
        if (g.measureText(w).width + 10 < o.x2 - o.x) write(w, o.x + 5, o.y, { b: 1, z: 12.5, halo: C.stage });
      }
      g.setLineDash([4, 3]);
      g.lineWidth = 1.6;
      g.strokeStyle = C.ink;
      g.beginPath();
      let q = at[k];
      g.moveTo(q, foot);
      for (const j of I) {
        g.lineTo(q, foot - cost[j] * tall);
        q += first.b[j] * u;
        g.lineTo(q, foot - cost[j] * tall);
      }
      g.lineTo(q, foot);
      g.stroke();
      g.setLineDash([]);
      const load = add(now.rows, (x) => x.by[k] * x.v.one),
        l0 = add(first.rows, (x) => x.by[k] * x.v.one),
        o = { halo: C.stage },
        p = Math.round((load / l0 - 1) * 100),
        L = [
          [sm ? ages.replace(" og eldre", "+") : n, { b: 1, z: 13 }],
          ...(sm ? [] : [[ages, { z: 12.5, soft: 1 }]]),
          [money(load), { z: 12.5, soft: 1 }],
          [now.y > 2026 ? (p ? (p > 0 ? "+" : "−") + Math.abs(p) + " %" : "som i 2026") : "", { z: 12.5, soft: 1 }],
        ],
        wide = Math.max(
          ...L.map(([w, z]) => {
            g.font = "600 " + z.z + "px system-ui,sans-serif";
            return g.measureText(w).width;
          }),
        ),
        lx = k === 4 ? Math.min(at[k], W - wide - 6) : Math.max(at[k], prev + 10);
      if (k === 4 || lx + wide < W - 90) {
        L.forEach(([w, z], i) => write(w, lx, foot + 18 + i * 16, { ...o, ...z }));
        prev = lx + wide;
      }
      folkHits.push([
        at[k],
        top,
        Math.max(widest[k] * u, 30),
        H - top,
        () => ({
          k: "folk",
          name: n,
          sub: ages + ". " + f.name + ", " + now.y,
          facts: [
            ["Mennesker", nf(Math.round(now.layers[k])) + (now.y > 2026 ? " (2026: " + nf(Math.round(first.layers[k])) + ")" : "")],
            ["Tjenestene koster", money(load) + (now.y > 2026 ? " (2026: " + money(l0) + ")" : "")],
            ...now.rows
              .filter((x) => x.by[k] * x.v.one > load * 0.01)
              .sort((a, b) => b.by[k] * b.v.one - a.by[k] * a.v.one)
              .map((x) => [x.v.n, money(x.by[k] * x.v.one)]),
          ],
          src: [
            ["SSB, tabell 14746", "https://www.ssb.no/statbank/table/14746"],
            ["SSB, tabell 12367", "https://www.ssb.no/statbank/table/12367"],
          ],
        }),
      ]);
    });
  }
  function layout(jump) {
    if (!W) return;
    const [, mode, words] = A.views[S.view];
    labels = [];
    ribs = [];
    cone = null;
    for (const p of pos.values()) p.on = 0;
    drawLab();
    deskDraw();
    mapBar();
    if (mode !== "stack") {
      $("lensc").hidden = true;
      LF = null;
      LM = 0;
      LN2 = null;
    }
    if (isX() || /^(draft|desk)$/.test(A.views[S.view][1])) {
      for (const p of pos.values()) {
        p.fx = p.tx = p.x;
        p.fy = p.ty = p.y;
        p.fa = p.a;
        p.fr = p.tr = p.r;
        p.ta = 0;
      }
      anim = jump || calm ? 1 : 0;
      if (A.sim) $("say").replaceChildren(el("b", {}, simName() + ", " + A.yr(S.t)), words);
      wake();
      return;
    }
    if (isFolk()) {
      for (const p of pos.values()) {
        p.fx = p.tx = p.x;
        p.fy = p.ty = p.y;
        p.fa = p.a;
        p.fr = p.tr = p.r;
        p.ta = 0;
      }
      anim = jump || calm ? 1 : 0;
      folkLayout();
      return;
    }
    $("say").replaceChildren(el("b", {}, vis.length === A.rows.length ? nf(vis.length) + " i alt" : nf(vis.length) + " i utvalget"), words);
    const rows =
        mode === "stack" ? [] : mode === "calendar" ? vis.filter((r) => r.hits.length) : moneyOnly() ? vis : vis.filter((r) => !r.side),
      top = 74,
      sm = W < 620,
      groups = () => {
        const m = new Map();
        rows.forEach((r) => {
          const k = A.group(r);
          (m.get(k) || m.set(k, []).get(k)).push(r);
        });
        return [...m].map(([k, v]) => ({ k, v, w: v.reduce((n, r) => n + weight(r), 0) })).sort((a, b) => b.w - a.w);
      };
    if (mode === "pyramid") {
      coneLay(rows, top, sm, jump);
      coneKey.k = null;
      if (cone.land) coneKey();
    } else if (mode === "groups" || mode === "bubbles") {
      const gs = groups(),
        n = gs.length,
        cols = clamp(Math.round(Math.sqrt(n * (W / (H - top)) * 0.95)), 1, n),
        rw = Math.ceil(n / cols),
        cw = W / cols,
        ch = (H - top - 6) / rw,
        mw = Math.max(...gs.map((x) => x.w), 1),
        R = Math.min(cw * 0.46, (ch - 36) * 0.5),
        pack2 = [];
      let reach = 0;
      gs.forEach((q, i) => {
        const inRow = Math.floor(i / cols) === rw - 1 ? n - (rw - 1) * cols : cols,
          cx = (((i % cols) + 0.5) * W) / inRow,
          cy = top + Math.floor(i / cols) * ch + (ch - 34) / 2,
          rad = R * Math.sqrt(q.w / mw);
        if (mode === "bubbles") {
          let used = 0;
          const v = [...q.v].filter((r) => weight(r) > 0).sort((a, b) => weight(b) - weight(a)),
            k = (R / Math.sqrt(mw)) * 0.86;
          const placed = [];
          v.forEach((r) => {
            const rr = Math.max(1.3, k * Math.sqrt(weight(r)));
            let x = cx,
              y = cy;
            for (let s = 0; s < 9000; s++) {
              const d = 0.9 * Math.sqrt(s) * Math.max(1.3, Math.min(3, rr * 0.3)),
                a = s * G;
              x = cx + d * Math.cos(a);
              y = cy + d * Math.sin(a);
              if (placed.every((o) => (o[0] - x) ** 2 + (o[1] - y) ** 2 > (o[2] + rr + 1) ** 2)) break;
            }
            placed.push([x, y, rr, r]);
          });
          const far = Math.max(1, ...placed.map((o) => Math.hypot(o[0] - cx, o[1] - cy) + o[2]));
          pack2.push([cx, cy, placed]);
          reach = Math.max(reach, far);
          if (i === n - 1) {
            const z = Math.min(1, R / reach);
            for (const [a, b, L] of pack2) for (const o of L) put(o[3], a + (o[0] - a) * z, b + (o[1] - b) * z, o[2] * z);
          }
        } else {
          const c = rad / Math.sqrt(q.v.length);
          [...q.v]
            .sort((a, b) => lit(b) - lit(a))
            .forEach((r, k) =>
              put(r, cx + c * Math.sqrt(k + 0.5) * Math.cos(k * G), cy + c * Math.sqrt(k + 0.5) * Math.sin(k * G), clamp(c * 0.62, 0.7, 5)),
            );
        }
        labels.push(
          {
            t: q.k.replace("departementet", ""),
            x: cx,
            y: top + Math.floor(i / cols) * ch + ch - 18,
            al: "center",
            b: 1,
            z: 13,
            w: W / inRow - 8,
          },
          { t: nf(q.w) + (A.unit || ""), x: cx, y: top + Math.floor(i / cols) * ch + ch - 3, al: "center", z: 12.5, soft: 1 },
        );
      });
    } else if (mode === "calendar") {
      const m0 = new Date(T0 + S.from * 864e5),
        mk = (d) => {
          const x = new Date(T0 + d * 864e5);
          return (x.getUTCFullYear() - m0.getUTCFullYear()) * 12 + x.getUTCMonth() - m0.getUTCMonth();
        },
        n = mk(S.to) + 1,
        byY = n > 30,
        nb = byY ? Math.floor(mk(S.to) / 12) + 1 + (m0.getUTCMonth() ? 1 : 0) : n,
        bin = (d) => (byY ? new Date(T0 + d * 864e5).getUTCFullYear() - m0.getUTCFullYear() : mk(d)),
        B = Array.from({ length: nb }, () => []);
      rows.forEach((r) => {
        const h = r.hits.filter((h) => h >= S.from && h <= (ahead() || A.id === "min" ? S.to : S.t));
        if (h.length) B[clamp(bin(h[h.length - 1]), 0, nb - 1)].push(r);
      });
      const bw = (W - 28) / nb,
        mx = Math.max(...B.map((b) => b.length), 1),
        hh = H - top - 58,
        fits = (s) => Math.ceil(mx / Math.max(1, Math.floor((bw * 0.84) / s))) * s <= hh;
      let sp = 13;
      while (sp > 1 && !fits(sp)) sp *= 0.97;
      const per = Math.max(1, Math.floor((bw * 0.84) / sp));
      B.forEach((b, i) => {
        b.sort((a, c) => a.kind - c.kind || a.dep - c.dep).forEach((r, k) =>
          put(r, 14 + i * bw + bw * 0.08 + ((k % per) + 0.5) * sp, H - 38 - (Math.floor(k / per) + 0.5) * sp, sp * 0.4),
        );
        const d = new Date(Date.UTC(m0.getUTCFullYear() + (byY ? i : 0), byY ? 0 : m0.getUTCMonth() + i, 1));
        if (bw > 34 || i % Math.ceil(40 / bw) === 0)
          labels.push({
            t: byY
              ? String(d.getUTCFullYear())
              : M[d.getUTCMonth()].slice(0, 3) + (d.getUTCMonth() === 0 || i === 0 ? " " + d.getUTCFullYear() : ""),
            x: 14 + (i + 0.5) * bw,
            y: H - 16,
            al: "center",
            z: 13,
            soft: 1,
          });
        if (b.length && bw > 30)
          labels.push({ t: nf(b.length), x: 14 + (i + 0.5) * bw, y: H - 46 - Math.ceil(b.length / per) * sp, al: "center", z: 13, b: 1 });
      });
    } else if (mode === "bars") {
      const every = groups(),
        gs = every.slice(0, Math.max(3, Math.floor((H - top - 10) / 22))),
        mx = Math.max(...gs.map((x) => x.w), 1),
        lw = sm ? 130 : A.id === "feil" && W > 900 ? 316 : 250;
      if (A.id === "feil")
        $("say").append(
          el(
            "span",
            { class: "ck3 fk" },
            A.kinds
              .map(([w, c], i) =>
                vis.some((x) => x.kind === i) ? el("span", {}, el("i", { style: "background:var(--" + c + ")" }), w) : null,
              )
              .filter(Boolean),
          ),
        );
      if (every.length > gs.length)
        $("say").lastChild.textContent = words + " Bildet viser de " + gs.length + " største av " + every.length + ".";
      const tp = A.id === "feil" ? Math.max(top, $("say").offsetTop + $("say").offsetHeight + 10) : top,
        bh = Math.min(34, (H - tp - 10) / gs.length);
      gs.forEach((q, i) => {
        const y = tp + i * bh,
          w = ((W - lw - 90) * q.w) / mx,
          v = [...q.v].sort((a, b) => lit(b) - lit(a) || weight(b) - weight(a)),
          lines = Math.max(1, Math.round((bh * 0.72) / Math.max(3, Math.sqrt((w * bh * 0.72) / v.length)))),
          per = Math.ceil(v.length / lines);
        if (A.weight) {
          let x = lw;
          v.forEach((r) => {
            const ww = (w * weight(r)) / q.w;
            put(r, x + ww / 2, y + bh * 0.4, clamp(ww / 2, 0.6, bh * 0.36));
            x += ww;
          });
        } else
          v.forEach((r, k) =>
            put(
              r,
              lw + ((Math.floor(k / lines) + 0.5) * w) / per,
              y + bh * 0.08 + (((k % lines) + 0.5) * bh * 0.72) / lines,
              clamp(Math.min(w / per, (bh * 0.72) / lines) * 0.46, 0.7, 6),
            ),
          );
        labels.push(
          { t: q.k, x: lw - 10, y: y + bh * 0.55, al: "right", z: 13.5, w: lw - 20 },
          { t: nf(q.w) + (A.unit || ""), x: lw + w + 10, y: y + bh * 0.55, al: "left", z: 13.5, b: 1 },
        );
      });
    } else if (mode === "map") {
      if (!A.measures) {
        KS.m = S.gm || A.geo[0];
        if (KS.m === "own") own();
      }
      const x = GEO().measure(),
        none = x.id === "own" && !sel?.places && !vis.some((r) => r.places);
      $("say").replaceChildren(
        el("b", {}, x.name + (x.id === "own" ? "" : ", " + GEO().yr(S.t))),
        none
          ? "Ingenting i utvalget hører til en bestemt kommune."
          : A.id === "losninger" && x.id === "own"
            ? "Fargen er hvor mange av løsningene i utvalget kommunen har oppgitt til KS."
            : x.note || "Tall fra " + x.src[0] + ".",
      );
      frameTo(jump);
    } else if (mode === "years") {
      const Y = A.id === "olje" ? Object.keys(OIL.tot).sort() : [],
        L = vis,
        full = L.length === A.rows.length,
        parts = Y.map((y) => (full ? OIL.tot[y] : [0, 1, 2, 3].map((i) => L.reduce((n, r) => n + (r.prod[y]?.[i] || 0), 0)))),
        mx = Math.max(...parts.map((q) => q[0] + q[1] + q[2] + q[3]), 1),
        x0 = sm ? 34 : 64,
        bw = (W - x0 - 20) / Y.length,
        h = H - top - 46;
      years = { Y, parts, mx, x0, bw, h, top };
      Y.forEach((y, i) => {
        if (y % 10 === 0 || i === Y.length - 1) labels.push({ t: y, x: x0 + (i + 0.5) * bw, y: H - 16, al: "center", z: 13, soft: 1 });
      });
      for (let v = 0; v <= mx; v += mx > 150 ? 50 : mx > 40 ? 20 : mx > 10 ? 5 : 1)
        labels.push({ t: nf(v), x: x0 - 8, y: top + h - (v / mx) * h + 4, al: "right", z: 12.5, soft: 1 });
      labels.push(
        { t: "Mill. Sm³ oljeekvivalenter", x: x0, y: top + 4, z: 12.5, soft: 1 },
        { t: "Olje", x: x0 + 190, y: top + 4, z: 13, b: 1, c: "oil" },
        { t: "Gass", x: x0 + 240, y: top + 4, z: 13, b: 1, c: "gas" },
        { t: "Annet", x: x0 + 296, y: top + 4, z: 13, b: 1, c: "form" },
      );
    } else if (mode === "swarm") {
      const L = vis
        .map((r) => [r, A.val(r)])
        .filter((z) => z[1] != null)
        .sort((a, b) => a[1] - b[1]);
      if (L.length) {
        const lo = L[0][1],
          hi = L.at(-1)[1],
          X = (v) => (sm ? 20 + ((v - lo) / (hi - lo || 1)) * (W - 40) : 60 + ((v - lo) / (hi - lo || 1)) * (W - 150)),
          R = (x) => clamp(Math.sqrt(x.people) / (sm ? 70 : 42), 2.6, sm ? 9 : 15),
          done = [],
          y0 = (top + H - 30) / 2;
        for (const [r, v] of L) {
          const x = X(v),
            rad = R(r);
          let y = y0;
          for (let s = 0; s < 400; s++) {
            y = y0 + (s % 2 ? 1 : -1) * Math.ceil(s / 2) * 2.2;
            if (!done.some((o) => Math.abs(o[0] - x) < o[2] + rad + 1 && (o[0] - x) ** 2 + (o[1] - y) ** 2 < (o[2] + rad + 1) ** 2)) break;
          }
          done.push([x, y, rad]);
          put(r, x, clamp(y, top + rad, H - 40 - rad), rad);
          if (r === sel || r.id === HOME) labels.push({ t: r.name + " " + A.fmt(v), x, y: y - rad - 7, al: "center", b: 1, z: 14 });
        }
        for (let i = 0; i < 5; i++) {
          const v = lo + ((hi - lo) * i) / 4;
          labels.push({ t: A.fmt(v), x: X(v), y: H - 12, al: i ? (i === 4 ? "right" : "center") : "left", z: 13, soft: 1 });
        }
        const md = A.mid(vis, A.yr(S.t));
        labels.push({ line: X(md), t: "I midten: " + A.fmt(md), x: X(md) + 6, y: top + 4, al: "left", z: 13, soft: 1 });
      }
    } else if (mode === "stack") lensKey = "";
    if (mode !== "stack") {
      $("lensc").hidden = true;
      LF = null;
      LM = 0;
      LN2 = null;
      $("say").style.maxWidth = "";
    }
    for (const p of pos.values())
      if (!p.on) {
        p.fx = p.tx = p.x;
        p.fy = p.ty = p.y;
        p.fa = p.a;
        p.fr = p.tr = p.r;
        p.ta = 0;
      }
    anim = jump || calm ? 1 : 0;
    wake();
  }
  let stackRows = [],
    years = null;
  const KW = new Path2D(
      "M63.1 47L72.3 37L43.3 5.4L4.2 28.1V71.9L43.3 94.6L80 54.6L109.5 15.3L106.5 12.7L70 45.4L40.7 77.4L17.8 64.1V35.9L40.7 22.6Z",
    ),
    KN = new Path2D("M82.3 58L108 86L139 68V32L108 14M108 14L111 50L108 86M139 32L111 50L139 68"),
    KD = new Path2D(
      "M116 14a8 8 0 1 1-16 0a8 8 0 1 1 16 0M147 32a8 8 0 1 1-16 0a8 8 0 1 1 16 0M147 68a8 8 0 1 1-16 0a8 8 0 1 1 16 0M116 86a8 8 0 1 1-16 0a8 8 0 1 1 16 0M119 50a8 8 0 1 1-16 0a8 8 0 1 1 16 0",
    );
  const sign = (x, y, h) => {
    g.save();
    g.translate(x, y);
    g.scale(h / 100, h / 100);
    const q = g.createLinearGradient(11, 0, 108, 0);
    q.addColorStop(0.25, C.l1);
    q.addColorStop(0.62, C.l2);
    q.addColorStop(1, C.l3);
    g.fillStyle = q;
    g.fill(KW);
    g.strokeStyle = C.l3;
    g.lineWidth = 4;
    g.stroke(KN);
    g.fillStyle = C.l3;
    g.fill(KD);
    g.restore();
  };
  const write = (t, x, y, o) => {
    g.font = (o.b ? "600 " : "400 ") + (o.z || 14) + "px system-ui,sans-serif";
    if (o.ki) sign(o.al === "right" ? x - g.measureText(t).width - 31 : x - 31, y - 14, 18);
    g.font = (o.b ? "600 " : "400 ") + (o.z || 14) + "px system-ui,sans-serif";
    g.textAlign = o.al || "left";
    if (o.w) {
      let s = t;
      while (s.length > 4 && g.measureText(s).width > o.w) s = s.slice(0, -2);
      t = s === t ? t : s.trimEnd() + "…";
    }
    g.lineWidth = 4;
    g.lineJoin = "round";
    g.strokeStyle = o.halo || (far() ? C.land : C.stage);
    g.strokeText(t, x, y);
    g.fillStyle = o.soft ? C.soft : o.c ? C[o.c] : C.ink;
    g.fillText(t, x, y);
  };
  const yearOf = (t) =>
    new Date(
      T0 + t * 864e5,
    ).getUTCFullYear(); /* A law or a regulation is a paragraph sign, money is a gold coin. Each is drawn once for each colour and size, and then copied. */
  const SPR = new Map(),
    sprite = (k, w, h, f) => {
      let c = SPR.get(k);
      if (!c) {
        c = document.createElement("canvas");
        c.width = Math.max(1, Math.ceil(w * DPR));
        c.height = Math.max(1, Math.ceil(h * DPR));
        const x = c.getContext("2d");
        x.scale(DPR, DPR);
        f(x);
        if (SPR.size > 600) SPR.clear();
        SPR.set(k, c);
      }
      return c;
    };
  const parSign = (x, y, h, col) => {
    h = Math.max(4, Math.round(h * 2) / 2);
    const w = h * 0.8,
      c = sprite("p" + col + h + "@" + DPR, w, h + 2, (q) => {
        q.font = "700 " + h * 1.02 + "px Arial,Helvetica,sans-serif";
        const m = q.measureText("§"),
          a = m.actualBoundingBoxAscent,
          b = m.actualBoundingBoxDescent,
          z = h / (a + b);
        q.translate(w / 2, 1);
        q.scale(z, z);
        q.fillStyle = col;
        q.textAlign = "center";
        q.fillText("§", 0, a);
      });
    g.drawImage(c, x - w / 2, y - h / 2 - 1, w, h + 2);
  };
  const coinSign = (x, y, R, turn = 1) => {
    R = Math.max(1.6, Math.round(R * 2) / 2);
    const w = R * 2 + 2,
      c = sprite("c" + R + "@" + DPR, w, w, (q) => {
        const m = w / 2,
          f = q.createRadialGradient(m - R * 0.35, m - R * 0.4, R * 0.1, m, m, R);
        f.addColorStop(0, "#fff6c8");
        f.addColorStop(0.4, "#ffd24a");
        f.addColorStop(1, "#c98a10");
        q.fillStyle = f;
        q.beginPath();
        q.arc(m, m, R, 0, 7);
        q.fill();
        q.strokeStyle = "#8a5a06";
        q.lineWidth = Math.max(0.5, R * 0.1);
        q.stroke();
        if (R > 3) {
          q.strokeStyle = "#fff0a8";
          q.lineWidth = Math.max(0.5, R * 0.1);
          q.beginPath();
          q.arc(m, m, R * 0.74, 0, 7);
          q.stroke();
        }
        if (R >= 5.5) {
          q.fillStyle = "#7a4e04";
          q.font = "700 " + R * 0.86 + "px Arial,Helvetica,sans-serif";
          q.textAlign = "center";
          q.fillText("kr", m, m + R * 0.27);
        }
      });
    const t = Math.max(0.16, Math.abs(turn));
    g.drawImage(c, x - (w / 2) * t, y - w / 2, w * t, w);
  };
  const signOf = (r) => {
    A.sgn ||= A.kinds.map((k) =>
      /^(Lov$|Lov og forskrift|Egen forskrift|Forskrift|Lovforslag|Endring på vei|EU|Fra regjeringen|Fra representanter)/.test(k[0])
        ? 1
        : /^(Penger|Budsjett)/.test(k[0])
          ? 2
          : 0,
    );
    return r.side || r.chap ? 2 : r.wait ? 1 : A.measures ? 0 : A.sgn[r.kind] || 0;
  }; /* EU rules up to a day: those a Norwegian rule refers to, by the year in their number, and those that wait, by the day they were adopted. We have looked for those that wait from 2024. */
  const euBase = {},
    lawSum = (rows, s) => {
      const y0 = yearOf(s.from + 3),
        y1 = yearOf(s.to),
        k = [rows.length, rows[0]?.id, rows.at(-1)?.id, y0, y1].join();
      if (lawSum.k === k) return lawSum.v;
      const Q = [0, 1].map((q) =>
          rows
            .filter((r) => r.kind === q)
            .map((r) => bornOf(r) ?? -1e9)
            .sort((a, b) => a - b),
        ),
        W2 = rows.map((r) => [bornOf(r) ?? -1e9, DATA.wc[r.i] || 0]).sort((a, b) => a[0] - b[0]),
        D2 = W2.map((x) => x[0]),
        U2 = [0];
      W2.forEach((x) => U2.push(U2.at(-1) + x[1]));
      const at = (t) => [seen2(Q[0], t), seen2(Q[1], t), U2[seen2(D2, t)]],
        Y = Array.from({ length: y1 - y0 + 1 }, (_, i) => at(num(y0 + i + "-12-31")));
      lawSum.k = k;
      return (lawSum.v = { y0, at, L: [0, 1, 2].map((q) => Y.map((v) => v[q])) });
    },
    euAt = (a, b) => {
      const y0 = yearOf(a + 3),
        y1 = yearOf(b);
      let n = 0;
      for (const y in DATA.euin) if (+y >= y0 && +y <= y1) n += DATA.euin[y];
      return {
        y0,
        y1,
        n,
        w: DATA.eu.reduce((m, e) => m + (e[2] != null && e[2] <= b ? 1 : 0), 0),
        Y: Array.from({ length: yearOf(S.to) - y0 + 1 }, (_, i) => y0 + i),
      };
    };
  let drawnow = 0;
  function draw(now) {
    raf = 0;
    if (A.views[S.view][1] === "stack") xMoves = false;
    const dt = Math.min(60, now - (last || now)) / 1000;
    last = now;
    if (playing && !$("dlg").open) {
      const len = S.to - S.from,
        step = A.yearly
          ? (dt / (A.yearly.length > 60 ? 0.17 : A.yearly.length > 30 ? 0.32 : A.yearly.length > 8 ? 0.55 : 1.3)) * S.speed * 365.25
          : ((dt * len) / 16) * S.speed;
      const was = S.t;
      S.t = Math.min(S.to, (S.tf ?? S.t) + step);
      S.tf = S.t;
      S.t = Math.floor(S.t);
      if (S.tf >= S.to) {
        if (S.loop) {
          S.tf = S.t = S.from;
          ease2.clear();
          timed = 9;
          drawnow = 1;
        } else {
          playing = false;
          S.tf = null;
          S.t = S.to;
        }
      }
      if (S.t !== was || !playing) {
        timed += dt;
        const every = !playing || yearOf(S.t) !== yearOf(was) || timed > (A.only ? 0.55 : 0.3);
        if (every) {
          timed = 0;
          playing ? tick(now) : narrow();
        }
        if (playing) {
          runner();
          mini();
        } else {
          hist();
          mark();
        }
      }
    }
    if (anim < 1) anim = Math.min(1, anim + dt / 0.75);
    const e = anim * anim * (3 - 2 * anim);
    g.setTransform(DPR, 0, 0, DPR, 0, 0);
    g.clearRect(0, 0, W, H);
    const k = A.river ? A.riverAt(S.t) : 0;
    for (const b of ribs) {
      const s = b.side === "in",
        on = sel === b.x,
        a = [b.x0 + (s ? 10 : 0), b.cx];
      g.globalAlpha = sel && !on ? 0.14 : hot === b.x ? 0.75 : 0.5;
      const fl = g.createLinearGradient(a[0], 0, a[1], 0),
        cc = s ? C.in : C.out;
      fl.addColorStop(0, cc);
      fl.addColorStop(1, cc.replace("rgb(", "rgba(").replace(")", ", .5)"));
      g.fillStyle = fl;
      g.beginPath();
      const m = (a[0] + a[1]) / 2;
      g.moveTo(a[0], b.y);
      g.bezierCurveTo(m, b.y, m, b.cy, a[1], b.cy);
      g.lineTo(a[1], b.cy + b.ch);
      g.bezierCurveTo(m, b.cy + b.ch, m, b.y + b.h, a[0], b.y + b.h);
      g.fill();
      g.globalAlpha = 1;
      g.fillRect(b.x0, b.y, 8, Math.max(1, b.h));
    }
    if (A.views[S.view][1] === "stack") stack();
    if (A.views[S.view][1] === "years" && years) {
      const { Y, parts, mx, x0, bw, h, top } = years,
        now2 = iso(S.t).slice(0, 4);
      Y.forEach((y, i) => {
        let b = top + h;
        [
          ["oil", parts[i][0]],
          ["gas", parts[i][1]],
          ["form", parts[i][2] + parts[i][3]],
        ].forEach(([c, v]) => {
          const q = (v / mx) * h;
          g.globalAlpha = y > now2 ? 0.22 : 1;
          g.fillStyle = C[c];
          g.fillRect(x0 + i * bw + 1, b - q, Math.max(1, bw - 2), q);
          b -= q;
        });
        g.globalAlpha = 1;
        if (y === now2) {
          g.strokeStyle = C.ink;
          g.lineWidth = 2;
          g.strokeRect(x0 + i * bw, b - 1, bw, top + h - b + 1);
        }
      });
    }
    if (A.views[S.view][1] === "map") drawMap(now);
    if (isFolk()) drawFolk();
    if (isX()) drawX();
    if (cone) {
      if (whirl > 0.004) {
        spin += whirl * dt;
        whirl *= Math.pow(0.32, dt);
      } else whirl = 0;
      if (playing) spin += dt * 0.085;
      coneBack(e);
      g.globalAlpha = 1;
    }
    const by = new Map(),
      glow = new Map();
    for (const [id, p] of pos) {
      if (p.cone && p.on) {
        const [R, yy, th] = p.cone,
          z = Math.sin(th + spin);
        p.tx = cone.cx + R * Math.cos(th + spin);
        p.ty = yy + R * cone.tilt * z;
        p.z = z;
      } else p.z = 1;
      p.x = p.fx + (p.tx - p.fx) * e;
      p.y = p.fy + (p.ty - p.fy) * e;
      p.a = p.fa + (p.ta - p.fa) * e;
      p.r = p.fr + (p.tr - p.fr) * e;
      if (p.cone && p.row) {
        const b = bornOf(p.row);
        if (b != null && b > S.t) {
          p.a = 0;
          p.x = p.tx;
          p.y = p.ty;
          continue;
        }
        if (b != null && b > S.from && playing && S.t - b < (S.to - S.from) / 22) p.r *= 1 + 1.6 * (1 - (S.t - b) / ((S.to - S.from) / 22));
      }
      if (p.a < 0.02) {
        if (anim >= 1 && !p.on) pos.delete(id);
        continue;
      }
      const r = p.row;
      if (!r) continue;
      const q =
          r.still && !A.notime
            ? 0.75
            : A.views[S.view][1] === "stack" || (longW() && p.cone ? fresh2(r) : lit(r))
              ? 1
              : p.cone
                ? 0.62
                : 0.38,
        dep = !p.cone ? 1 : p.z < -0.12 ? 0.09 : p.z < 0.12 ? 0.3 + (0.45 * (p.z + 0.12)) / 0.24 : 0.8 + 0.2 * p.z,
        key = r.color + "|" + (p.a * q * dep).toFixed(1);
      (by.get(key) || by.set(key, []).get(key)).push(p);
      if (!r.still && p.z > -0.2 && p.a > 0.6 && p.r > 0.8 && (p.cone ? fresh2(r) : timedLit(r)))
        (glow.get(r.color) || glow.set(r.color, []).get(r.color)).push(p);
    }
    for (const [c, L] of glow) {
      g.fillStyle = C[c];
      for (const [k, o] of [
        [3.1, 0.07],
        [2.05, 0.12],
      ]) {
        g.globalAlpha = o;
        g.beginPath();
        for (const p of L) {
          const w = p.r * k + 1.2;
          g.moveTo(p.x + w, p.y);
          g.arc(p.x, p.y, w, 0, 7);
        }
        g.fill();
      }
    }
    g.globalAlpha = 1;
    for (const [key, L] of [...by].sort((a, b) => +a[0].split("|")[1] - +b[0].split("|")[1])) {
      const [c, a] = key.split("|");
      g.fillStyle = C[c];
      g.globalAlpha = +a;
      g.beginPath();
      for (const p of L) {
        const q = signOf(p.row);
        if (q === 1) parSign(p.x, p.y, p.r * 3.5, C[c]);
        else if (q === 2) coinSign(p.x, p.y, p.r * 1.25);
        else {
          g.moveTo(p.x + p.r, p.y);
          g.arc(p.x, p.y, p.r, 0, 7);
        }
      }
      g.fill();
    }
    g.globalAlpha = 0.38;
    g.fillStyle = "#fff";
    g.beginPath();
    let shine = 0;
    for (const p of pos.values())
      if (p.r > 3.4 && p.a > 0.7 && p.z > 0 && p.row && !signOf(p.row)) {
        const w = p.r * 0.34;
        g.moveTo(p.x - p.r * 0.3 + w, p.y - p.r * 0.34);
        g.arc(p.x - p.r * 0.3, p.y - p.r * 0.34, w, 0, 7);
        shine = 1;
      }
    if (shine) g.fill();
    g.globalAlpha = 1;
    for (const r of checked.size ? vis : [])
      if (checked.has(r.id)) {
        const p = pos.get(r.id);
        if (p && p.a > 0.5) {
          g.strokeStyle = C.ink;
          g.lineWidth = 1.5;
          g.beginPath();
          g.arc(p.x, p.y, p.r + 2, 0, 7);
          g.stroke();
        }
      }
    if (cone && A.views[S.view][1] === "pyramid") coneFront(e);
    for (const l of labels) {
      if (l.line) {
        g.strokeStyle = C.soft;
        g.setLineDash([4, 4]);
        g.lineWidth = 1;
        g.beginPath();
        g.moveTo(l.line, l.y - 6);
        g.lineTo(l.line, H - 30);
        g.stroke();
        g.setLineDash([]);
      }
      if (!l.al && !cone) {
        g.font = (l.b ? "600 " : "400 ") + (l.z || 14) + "px system-ui,sans-serif";
        const w = l.w ? 0 : g.measureText(l.t).width;
        if (l.x + w > W - 6) l.x = Math.max(6, W - 6 - w);
      }
      write(l.t, l.x, l.y, l);
    }
    const f = hot || sel,
      p = f && pos.get(f.id);
    if (p && p.a > 0.3) {
      g.strokeStyle = C.ink;
      g.lineWidth = 2;
      g.beginPath();
      g.arc(p.x, p.y, p.r + 4, 0, 7);
      g.stroke();
    }
    if (
      anim < 1 ||
      playing ||
      (cone && (whirl || coin.length)) ||
      camMoves ||
      (isFolk() && folkMoves) ||
      (kabMoves && A.views[S.view][1] === "map" && S.over.has("kabel")) ||
      ((isX() || A.views[S.view][1] === "stack") && xMoves)
    )
      wake();
  }
  const timedLit = (r) =>
    !A.notime && !A.yearly && !A.only && A.views[S.view][1] !== "calendar" && A.views[S.view][1] !== "stack" && lit(r);
  const wake = () => {
    if (!raf) raf = requestAnimationFrame(draw);
  };
  /* ---- The surface's own figure for each kommune: how many of the rows in front of the reader are tied to it, or, with a law chosen, how many local regulations there rest on it. ---- */
  const ownName = () =>
    sel && sel.places && !sel.level
      ? ["Lokale forskrifter som bygger på det du har valgt", "«" + sel.name + "». Kommuner teksten nevner, er også med."]
      : A.id === "losninger"
        ? ["Løsninger kommunen har oppgitt", ""]
        : [
            A.only ? "Endringer i perioden i regler som gjelder kommunen" : "Lover og regler i utvalget som gjelder kommunen",
            "De som nevner kommunen, eller som lokale forskrifter der bygger på.",
          ];
  function own() {
    const O = KS.own,
      v = (O.v = {}),
      [a, b] = ownName();
    O.name = a;
    O.note = b;
    const add = (k, n) => {
      const c = DATA.kom.rows[k][0];
      v[c] = (v[c] || 0) + n;
    };
    if (sel && sel.places && !sel.level) for (const [k, [no, n]] of sel.places) add(k, Math.max(n, no == null ? 0 : 1));
    else {
      const at = S.place;
      S.place = "";
      const run = !A.only && !A.notime && !A.yearly && (playing || S.t < S.to),
        src = (at ? A.rows.filter((r) => S.kinds.has(r.kind) && (!A.only || lit(r))) : vis).filter((r) => !run || lit(r));
      if (run) O.name = "Endret fram til " + say(S.t) + ", i regler som gjelder kommunen";
      S.place = at;
      for (const r of src) if (r.places) for (const k of r.places.keys()) add(k, 1);
    }
    const s = Object.values(v).sort((x, y) => x - y),
      u = [...new Set([1, 2, 3, 4].map((i) => s[Math.floor((s.length * i) / 5)] || 0))].filter((x) => x > (s[0] || 0));
    O.breaks = [0, 1, 2, 3].map((i) => u[i] ?? Infinity);
  }
  /* ---- The map: metres in EUREF89 / UTM 33, the grid of Kartverket's borders, SSB's bydeler and NVE's zones alike, so they lie right on each other. No map is fetched from another service. ---- */
  let MAP = null,
    cam = null,
    goal = null,
    camMoves = false,
    camLast = 0,
    fare = {},
    asked = false,
    panels = [];
  const gs = () =>
      sel?.level ? sel : S.place || (A.id === "min" && store.lock) ? KS.rows.find((r) => r.id === "k" + (S.place || store.lock)) : null,
    gb = () => (A.measures ? base : KS.rows.filter((r) => r.level === KS.measure().level)),
    far = () => A.views[S.view][1] === "map",
    ring = (p, r) => {
      let x = r[0],
        y = r[1];
      p.moveTo(x, y);
      for (let i = 2; i < r.length; i += 2) {
        x += r[i];
        y += r[i + 1];
        p.lineTo(x, y);
      }
    },
    area = (R) => {
      const p = new Path2D();
      for (const r of R) {
        ring(p, r);
        p.closePath();
      }
      return p;
    },
    span2 = (R) => {
      const b = [1e9, 1e9, -1e9, -1e9];
      for (const r of R) {
        let x = r[0],
          y = r[1];
        for (let i = 0; i < r.length; i += 2) {
          if (i) {
            x += r[i];
            y += r[i + 1];
          }
          b[0] = Math.min(b[0], x);
          b[1] = Math.min(b[1], y);
          b[2] = Math.max(b[2], x);
          b[3] = Math.max(b[3], y);
        }
      }
      return b;
    },
    joinB = (L) => L.reduce((a, b) => [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[2], b[2]), Math.max(a[3], b[3])]);
  async function getMap() {
    if (asked) return;
    asked = true;
    try {
      const [m, B] = await Promise.all(["map.json", "base.json"].map(async (f) => (await fetch(f)).json())),
        shapes = (o, l) => Object.entries(o).forEach(([c, R]) => (MAP.s[l + c] = { p: area(R), b: span2(R) }));
      MAP = {
        s: {},
        land: area(m.land),
        in: m.in,
        files: new Set(m.files),
        lines: LAYERS.map(([k]) => {
          const p = new Path2D();
          m.lines.filter((l) => l[0] === k).forEach((l) => ring(p, l[1]));
          return [k, p];
        }),
      };
      shapes(m.k, "k");
      shapes(m.b, "b");
      readBase(B);
      frameTo(true, true);
    } catch {
      asked = false;
      $("note").hidden = false;
      $("note").textContent = "Kartet kom ikke fram. Bytt visning og prøv igjen.";
    }
  }
  const fitCam = (b, w = W, h = H - 46, x0 = 0, y0 = 0, pad = 22, top = 66) => {
    const k = Math.min((w - pad * 2) / (b[2] - b[0]), (h - top - pad) / (b[3] - b[1]));
    return { k, x: x0 + w / 2 - (k * (b[0] + b[2])) / 2, y: y0 + top + (h - top - pad) / 2 + (k * (b[1] + b[3])) / 2 };
  };
  // The whole country, the four cities side by side, or the one that is chosen.
  let aim = "",
    seen = null,
    fitAt = -1e4,
    fitted = "";
  function frameTo(jump, again) {
    if (!far() || !W) return;
    if (!MAP) {
      getMap();
      return;
    }
    if (S.oil || GEO().measure().level === "o") getOil();
    const lev = GEO().measure().level,
      key = [A.id, lev, S.city, gs()?.id, stedOn() ? stedL() : ""].join();
    if (
      seen &&
      (seen[0] !== W || seen[1] !== H) &&
      (performance.now() - fitAt < 900 || (goal && fitted === goal.k + "|" + goal.x + "|" + goal.y))
    )
      aim = "";
    if (!again && cam && goal && key === aim && seen && (seen[0] !== W || seen[1] !== H)) {
      const dx = (W - seen[0]) / 2,
        dy = (H - seen[1]) / 2;
      for (const c of new Set([cam, goal])) {
        c.x += dx;
        c.y += dy;
      }
      seen = [W, H];
      wake();
      return;
    }
    if (panels.length && seen && (seen[0] !== W || seen[1] !== H)) aim = "";
    seen = [W, H];
    if ((!again && cam && key === aim) || (!again && panels.length && key === aim)) {
      if (gs() && S.haz) getFare(gs().level === "b" ? gs().code.slice(0, 4) : gs().code);
      wake();
      return;
    }
    aim = key;
    panels = [];
    if (lev === "b" && !S.city && !gs()) {
      const C4 = ["Oslo", "Bergen", "Stavanger", "Trondheim"],
        cols = W > 900 ? 4 : 2,
        rw = 4 / cols;
      panels = C4.map((c, i) => {
        const L = KS.rows.filter((r) => r.level === "b" && r.fylke === c),
          w = W / cols,
          h = (H - 50) / rw,
          x = (i % cols) * w,
          y = 50 + Math.floor(i / cols) * h;
        return { c, L, rect: [x, y, w, h], cam: fitCam(joinB(L.map((r) => MAP.s[r.id].b)), w, h, x, y, 14, 44) };
      });
      goal = cam = null;
      wake();
      return;
    }
    const to =
      gs() && MAP.s[gs().id]
        ? ((b) => (gs().level === "o" ? [b[0] - 25000, b[1] - 18000, b[2] + 25000, b[3] + 18000] : b))(MAP.s[gs().id].b)
        : lev === "k" && stedOn()
          ? joinB([...new Set([...stedK(), ...(store.lock ? [store.lock] : [])])].map((c) => MAP.s["k" + c]?.b).filter(Boolean))
          : lev === "o"
            ? [-330000, 6260000, 1010000, 8030000]
            : lev === "b"
              ? joinB(KS.rows.filter((r) => r.level === "b" && r.fylke === S.city).map((r) => MAP.s[r.id].b))
              : [-85000, 6440000, 1125000, 7945000];
    goal = fitCam(to);
    fitAt = performance.now();
    fitted = goal.k + "|" + goal.x + "|" + goal.y;
    if (jump || calm || !cam) cam = { ...goal };
    if (gs() && S.haz) getFare(gs().level === "b" ? sel.code.slice(0, 4) : gs().code);
    wake();
  }
  async function getFare(c) {
    if (fare[c] !== undefined || !MAP.files.has(c)) return;
    fare[c] = null;
    try {
      const f = await (await fetch("fare-" + c + ".json")).json(),
        [ox, oy] = f.origin,
        sh = (R) => {
          const p = new Path2D();
          for (const poly of R)
            for (const r of Array.isArray(poly[0]) ? poly : [poly]) {
              ring(p, [r[0] + ox, r[1] + oy, ...r.slice(2)]);
              p.closePath();
            }
          return p;
        },
        ln = (L) => {
          const p = new Path2D();
          L.forEach((l) => ring(p, [l[0] + ox, l[1] + oy, ...l.slice(2)]));
          return p;
        };
      fare[c] = {
        read: f.read_on,
        sea: sh(f.base.sea),
        lakes: sh(f.base.lakes),
        built: sh(f.base.built),
        roads: ln([...(f.base.roads.E || []), ...(f.base.roads.F || [])]),
        rail: ln(f.base.rail || []),
        names: f.base.names.map((n) => [n[0] + ox, n[1] + oy, n[2], n[3]]),
        zones: LAYERS.map(([k]) => [k, f.zones[k] ? sh(f.zones[k]) : null]),
        places: f.places.map((p) => ({ name: p[1] + ": " + p[0], x: p[2][0] + ox, y: p[2][1] + oy, h: p[3] })),
      };
      wake();
    } catch {
      fare[c] = undefined;
    }
  }
  // The land as it is, from Kartverket's map in 1:1 million: sea and coast, heights, lakes, ice, towns, roads. The neighbours are Natural Earth's.
  async function getOil() {
    if (getOil.on) return;
    getOil.on = true;
    try {
      const o = OIL || (await loadOil());
      MAP.oil = {
        pipe: o.pipe.map(([n, k, L]) => {
          const p = new Path2D();
          for (const l of L) ring(p, l);
          return [n, k, p];
        }),
        fac: o.fac,
      };
      OS.rows.forEach((r) => {
        if (r.rings.length) {
          const b = span2(r.rings);
          MAP.s[r.id] = { p: area(r.rings), b, at: [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2] };
        }
      });
      wake();
    } catch {
      getOil.on = false;
    }
  }
  let OIL = null;
  async function loadOil() {
    return OIL || (OIL = await (await fetch("oil.json")).json());
  }
  const oilR = (r, s) => clamp(Math.sqrt(r.left / 576) * clamp(17 + s * 5, 17, 46), 2.4, 46);
  function offshore(c, rect, taken, lev, s) {
    const px = (w) => w / c.k,
      on = lev === "o" ? new Set(vis) : { has: () => true };
    g.setTransform(DPR * c.k, 0, 0, -DPR * c.k, DPR * c.x, DPR * c.y);
    for (const [n, k, p] of MAP.oil.pipe) {
      g.strokeStyle = C[k];
      g.globalAlpha = 0.55;
      g.lineWidth = px(s > 2 ? 1.8 : 1);
      g.stroke(p);
    }
    for (const r of OS.rows) {
      const m = MAP.s[r.id];
      if (!m || !on.has(r)) continue;
      g.fillStyle = C[r.hc];
      g.globalAlpha = lev === "o" && S.glyph === "farge" ? 0.9 : 0.45;
      if (lev === "o" && S.glyph === "farge") {
        g.fillStyle = C[OS.step(OS.val(r))];
        g.strokeStyle = C.ink;
        g.lineWidth = px(0.8);
        g.stroke(m.p);
      }
      g.fill(m.p, "evenodd");
      if (r === hot || r === sel) {
        g.globalAlpha = 1;
        g.strokeStyle = C.ink;
        g.lineWidth = px(2.4);
        g.stroke(m.p);
      }
    }
    g.globalAlpha = 1;
    g.setTransform(DPR, 0, 0, DPR, 0, 0);
    for (const [n, x, y, land] of MAP.oil.fac) {
      if (!land && s < 3) continue;
      const X = c.x + c.k * x,
        Y = c.y - c.k * y;
      if (X < rect[0] || X > rect[0] + rect[2] || Y < rect[1] || Y > rect[1] + rect[3]) continue;
      g.fillStyle = land ? C.gas : C.ink;
      g.strokeStyle = C.panel;
      g.lineWidth = 1.3;
      g.beginPath();
      land ? g.rect(X - 4, Y - 4, 8, 8) : g.arc(X, Y, 2.6, 0, 7);
      g.fill();
      g.stroke();
      if (land && s > 0.55 && free(taken, X, Y + 15, n.length * 3.5 + 3, 7)) write(n, X, Y + 18, { al: "center", z: 12 });
    }
    const big = [...OS.rows].filter((r) => r.left > 0 && MAP.s[r.id]).sort((a, b) => b.left - a.left);
    if (s < 9)
      for (const r of big) {
        const m = MAP.s[r.id],
          X = c.x + c.k * m.at[0],
          Y = c.y - c.k * m.at[1];
        g.fillStyle = C[r.hc];
        g.globalAlpha = 0.68;
        g.beginPath();
        g.arc(X, Y, oilR(r, s), 0, 7);
        g.fill();
        g.globalAlpha = 1;
        g.strokeStyle = C.panel;
        g.lineWidth = 1;
        g.stroke();
      }
    for (const r of big) {
      const m = MAP.s[r.id];
      if (!m || !on.has(r)) continue;
      const X = c.x + c.k * m.at[0],
        Y = c.y - c.k * m.at[1];
      if (
        X > rect[0] &&
        X < rect[0] + rect[2] &&
        Y > rect[1] &&
        Y < rect[1] + rect[3] &&
        (s > 1.3 || r.left > 85) &&
        free(taken, X, Y + (s < 9 ? oilR(r, s) + 9 : -9), r.name.length * 3.6 + 4, 8)
      )
        write(r.name, X, Y + (s < 9 ? oilR(r, s) + 13 : -6), { al: "center", z: 12.5, halo: C.sea });
    }
  }
  const GLYPHS = [
      ["farge", "Farge"],
      ["sirkler", "Sirkler"],
      ["kake", "Kake"],
      ["soyler", "Søyler"],
      ["trend", "Utvikling"],
    ],
    AGE = [
      ["Under 18 år", "guide"],
      ["18–66 år", "law"],
      ["67–79 år", "form"],
      ["80 år og eldre", "svc"],
    ],
    USEC = ["form", "law", "svc", "clay", "guide", "mute"];
  let GL = [],
    pin = null,
    stamp = 0;
  const LAY = {};
  function readBase(B) {
    const L = (R) => {
        const p = new Path2D();
        for (const r of R) ring(p, r);
        return p;
      },
      big = B.lakes.filter((r) => {
        const b = span2([r]);
        return (b[2] - b[0]) * (b[3] - b[1]) > 4e7;
      });
    MAP.g = {
      sea: area(B.sea),
      h: [B.h600, B.h1200, B.h1800].map(area),
      lakes: area(B.lakes),
      big: area(big),
      ice: area(B.ice),
      built: area(B.built),
      near: area(B.near),
      coast: L(B.coast),
      E: L(B.E),
      R: L(B.R),
      rail: L(B.rail),
      fy: L(B.fy),
      kg: L(B.kg),
    };
    MAP.names = B.names;
    const all = new Path2D();
    for (const k in MAP.s) if (k[0] === "k") all.addPath(MAP.s[k].p);
    MAP.g.all = all;
    for (const r of KS.rows) {
      const s = MAP.s[r.id],
        b = s.b;
      let n =
        r.level === "k"
          ? B.names.find((n) => n[5] === r.code && n[0] === r.name) || B.names.find((n) => n[5] === r.code && n[3] < 3)
          : null;
      s.at = n ? [n[1], n[2]] : [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2];
    }
    MAP.fy = new Map();
    for (const r of KS.rows)
      if (r.level === "k") {
        const f = MAP.fy.get(r.fylke) || { name: r.fylke, rows: [], people: 0 };
        f.rows.push(r);
        f.people += r.people;
        MAP.fy.set(r.fylke, f);
      }
    for (const f of MAP.fy.values()) {
      const w = f.rows.reduce((n, r) => n + Math.sqrt(r.people), 0);
      f.at = [0, 1].map((i) => f.rows.reduce((n, r) => n + MAP.s[r.id].at[i] * Math.sqrt(r.people), 0) / w);
      f.b = joinB(f.rows.map((r) => [...MAP.s[r.id].at, ...MAP.s[r.id].at]));
    }
    $("spots").replaceChildren(
      ...B.names
        .filter((n) => n[3] !== 6)
        .slice(0, 2600)
        .map((n) => el("option", { value: n[0] })),
    );
  }
  function goTo(w) {
    if (!MAP?.names || !w) return;
    const q = w.trim().toLowerCase(),
      n = MAP.names.find((n) => n[0].toLowerCase() === q) || MAP.names.find((n) => n[0].toLowerCase().startsWith(q));
    if (!n) return;
    if (!cam) {
      S.city = "";
      setMeasure("old");
    }
    pin = [n[1], n[2], n[0]];
    const r = n[3] > 2 ? 42000 : n[3] ? 15000 : 22000;
    goal = fitCam([n[1] - r, n[2] - r * 0.7, n[1] + r, n[2] + r * 0.7]);
    if (calm) cam = { ...goal };
    wake();
  }
  // A layer is drawn once and used again until the reader moves the map, so that the timeline runs smoothly over it.
  function layer(key, c, rect, paint) {
    const sig = [c.k, c.x, c.y, W, H, DPR, stamp, ...rect].join();
    let L = LAY[key];
    if (!L || L.sig !== sig) {
      const v = L?.v || document.createElement("canvas");
      if (v.width !== pic.width || v.height !== pic.height) {
        v.width = pic.width;
        v.height = pic.height;
      }
      const q = v.getContext("2d");
      q.setTransform(DPR, 0, 0, DPR, 0, 0);
      q.clearRect(0, 0, W, H);
      q.save();
      q.beginPath();
      q.rect(...rect);
      q.clip();
      q.setTransform(DPR * c.k, 0, 0, -DPR * c.k, DPR * c.x, DPR * c.y);
      q.lineJoin = "round";
      paint(q, c.k * 1000, (w) => w / c.k);
      q.restore();
      L = LAY[key] = { sig, v };
    }
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.drawImage(L.v, 0, 0);
  }
  const under = (q, s, px) => {
      const G = MAP.g;
      q.fillStyle = C.sea;
      q.fillRect(-3e6, 5e6, 8e6, 5e6);
      q.fillStyle = q.strokeStyle = C.near;
      q.lineWidth = 5000;
      q.fill(G.near, "evenodd");
      q.stroke(G.near);
      q.fillStyle = C.land;
      q.fill(G.all);
      q.fillStyle = C.relief;
      G.h.forEach((p, i) => {
        q.globalAlpha = [0.13, 0.17, 0.2][i];
        q.fill(p, "evenodd");
      });
      q.globalAlpha = 1;
    },
    over = (q, s, px) => {
      const G = MAP.g;
      q.fillStyle = C.sea;
      q.fill(G.sea, "evenodd");
      q.fill(s > 1.3 ? G.lakes : G.big, "evenodd");
      q.fillStyle = C.ice;
      q.globalAlpha = 0.85;
      q.fill(G.ice, "evenodd");
      q.globalAlpha = 1;
      q.strokeStyle = C.coast;
      q.lineWidth = px(s > 2 ? 1 : 0.7);
      q.stroke(G.coast);
      if (s > 2) {
        q.lineWidth = px(0.6);
        q.stroke(G.lakes);
      }
      if (s > 1.2) {
        q.fillStyle = C.ink;
        q.globalAlpha = 0.22;
        q.fill(G.built);
        q.globalAlpha = 1;
      }
      if (s > 0.8) {
        q.strokeStyle = C.svc;
        q.globalAlpha = s > 2 ? 0.75 : 0.45;
        q.lineWidth = px(s > 4 ? 2.2 : 1.1);
        q.stroke(G.E);
        if (s > 2.2) {
          q.globalAlpha = 0.5;
          q.lineWidth = px(1);
          q.stroke(G.R);
        }
        if (s > 2.2) {
          q.strokeStyle = C.ink;
          q.globalAlpha = 0.6;
          q.lineWidth = px(1.1);
          q.setLineDash([px(6), px(3)]);
          q.stroke(G.rail);
          q.setLineDash([]);
        }
        q.globalAlpha = 1;
      }
    };
  // Names, the largest places first. One that would lie on another gives way.
  function names(c, rect, taken) {
    const s = c.k * 1000,
      X = (x) => c.x + c.k * x,
      Y = (y) => c.y - c.k * y,
      least = s < 0.45 ? 42000 : s < 0.8 ? 20000 : s < 1.6 ? 9000 : s < 3 ? 3000 : s < 7 ? 600 : 0;
    let n = 0;
    for (const [w, x, y, k, pop] of MAP.names) {
      if (n > 90) break;
      if (
        k < 3
          ? k === 0
            ? pop < least
            : k === 1
              ? pop < least * 1.6 || s < 1.3
              : s < 5
          : k === 3
            ? s < 2.4
            : k === 4
              ? s < 1.9
              : k === 5
                ? s < 4.5
                : s < 1.6
      )
        continue;
      const px = X(x),
        py = Y(y);
      if (px < rect[0] + 4 || px > rect[0] + rect[2] - 4 || py < rect[1] + 8 || py > rect[1] + rect[3] - 6) continue;
      if (k === 6) {
        if (!free(taken, px, py, 9, 9)) continue;
        g.save();
        g.translate(px, py);
        g.fillStyle = C.accent;
        g.beginPath();
        g.arc(0, 0, 7.5, 0, 7);
        g.fill();
        g.fillStyle = C.on;
        g.font = "11px system-ui,sans-serif";
        g.textAlign = "center";
        g.fillText("✈", 0, 4);
        g.restore();
        n++;
        continue;
      }
      const z = k === 0 ? (pop > 90000 ? 15 : 13.5) : k < 3 ? 12.5 : 12,
        half = w.length * z * 0.27 + 5,
        dy = k < 3 ? -7 : 4;
      if (!free(taken, px, py + dy - 4, half, 8)) continue;
      if (k < 3) {
        g.fillStyle = C.ink;
        g.beginPath();
        g.arc(px, py, k ? 2 : pop > 90000 ? 3.4 : 2.6, 0, 7);
        g.fill();
      }
      g.save();
      if (k > 2) g.globalAlpha = 0.85;
      write(w, px, py + dy, { al: "center", z, b: k === 0 && pop > 40000, soft: k > 2, halo: k === 3 ? C.sea : null });
      g.restore();
      n++;
    }
  }
  const free = (T, x, y, w, h) => {
    if (T.some((o) => Math.abs(o[0] - x) < o[2] + w && Math.abs(o[1] - y) < o[3] + h)) return false;
    T.push([x, y, w, h]);
    return true;
  };
  /* ---- The figures as small charts on the map: for each fylke when the country is in view, for each kommune when there is room for them. ---- */
  const TOTAL = new Set(["rtsum", "local", "own"]),
    byUse = () => GEO().measure().part === "Hva tjenestene koster";
  function unitOf(o, m) {
    // o is a kommune, a bydel or a fylke; the figure of a fylke is the sum, or the mean weighted by residents
    const L = o.rows || [o],
      K = DATA.kom,
      at =
        o.level === "o"
          ? (y) => A.val(o, m.id, y)
          : (y) => {
              if (m.id === "old" || m.id === "b-old") {
                let a = 0,
                  b = 0;
                for (const r of L) {
                  const v = K.age[r.id]?.[y];
                  if (v) {
                    a += v[3];
                    b += v[0] + v[1] + v[2] + v[3];
                  }
                }
                return b ? (a / b) * 100 : null;
              }
              let a = 0,
                b = 0;
              for (const r of L) {
                const v = GEO().val(r, m.id, y);
                if (v != null) {
                  a += TOTAL.has(m.id) ? v : v * r.people;
                  b += r.people;
                }
              }
              return b ? (TOTAL.has(m.id) ? a : a / b) : null;
            };
    return {
      o,
      name: o.name,
      people: o.level === "o" ? Math.max(0, A.val(o) || 0) : o.people,
      at,
      pie:
        o.level === "o"
          ? (y) => A.slices(o, y)
          : (y) => {
              const n = byUse() ? 6 : 4,
                s = Array(n).fill(0);
              for (const r of L) {
                const v = byUse() ? K.use.k[r.id]?.map((x) => x * r.people) : K.age[r.id]?.[y];
                if (v) v.forEach((x, i) => (s[i] += x));
              }
              return s;
            },
    };
  }
  function glyphs(c, rect, taken, lev) {
    const m = GEO().measure(),
      s = c.k * 1000,
      X = (x) => c.x + c.k * x,
      Y = (y) => c.y - c.k * y,
      ys = m.years,
      y = GEO().yr(S.t),
      wide = lev === "k" && s < 1.45,
      kind = S.glyph,
      py = lev === "b" ? (ys.includes(y) ? y : "2026") : +y < 2026 ? "2026" : y;
    const show = A.measures ? new Set(vis) : null;
    let U = wide
      ? [...MAP.fy.values()]
      : GEO().rows.filter(
          (r) =>
            r.level === lev &&
            (lev === "k" || !S.city || r.fylke === S.city || rect[4] === r.fylke) &&
            (!show || show.has(r)) &&
            MAP.s[r.id] &&
            (!rect[4] || r.fylke === rect[4]),
        );
    U = U.map((o) => {
      const a = o.rows ? o.at : MAP.s[o.id].at;
      return { ...unitOf(o, m), x: X(a[0]), y: Y(a[1]), ax: X(a[0]), ay: Y(a[1]) };
    })
      .filter(
        (u) =>
          (lev !== "o" || u.people > 0) && u.x > rect[0] - 10 && u.x < rect[0] + rect[2] + 10 && u.y > rect[1] && u.y < rect[1] + rect[3],
      )
      .sort((a, b) => b.people - a.people);
    const mx = wide ? 728714 : lev === "b" ? 64920 : lev === "o" ? A.peak() : Math.max(60000, U[0]?.people || 0),
      R = (u) =>
        kind === "sirkler" || kind === "kake"
          ? clamp(
              Math.sqrt(u.people / mx) * (wide ? 31 : lev === "b" ? 20 : lev === "o" ? clamp(26 + s * 4, 30, 60) : 40),
              wide ? (kind === "kake" ? 20 : 15) : lev === "b" ? 10 : lev === "o" ? 2.5 : 9,
              60,
            )
          : kind === "trend"
            ? 31
            : 21;
    U.forEach((u) => (u.r = R(u)));
    if (wide) {
      const box = (u) => [Math.max(u.r, u.name.length * 3.7) + 3, u.r + (kind === "trend" ? 9 : 13)];
      for (let q = 0; q < 420; q++) {
        for (let i = 0; i < U.length; i++)
          for (let j = i + 1; j < U.length; j++) {
            const a = U[i],
              b = U[j],
              A2 = box(a),
              B2 = box(b),
              dx = b.x - a.x || 0.1,
              dy = b.y - a.y || 0.1,
              ox = A2[0] + B2[0] - Math.abs(dx),
              oy = A2[1] + B2[1] - Math.abs(dy);
            if (ox > 0 && oy > 0) {
              if (ox < oy * 1.3) {
                const e = ox * 0.26 * Math.sign(dx);
                a.x -= e;
                b.x += e;
              } else {
                const e = oy * 0.26 * Math.sign(dy);
                a.y -= e;
                b.y += e;
              }
            }
          }
        const pull = q < 300 ? 0.02 : 0;
        U.forEach((u) => {
          u.x = clamp(u.x + (u.ax - u.x) * pull, rect[0] + 40, rect[0] + rect[2] - 70);
          u.y = clamp(u.y + (u.ay - u.y) * pull, rect[1] + u.r + 62, rect[1] + rect[3] - u.r - 84);
        });
      }
    } else
      U = U.filter(
        (u) =>
          (lev === "o" && kind === "sirkler") ||
          free(taken, u.x, u.y, u.r + (lev === "o" ? -u.r * 0.3 : 2), u.r + (lev === "b" || s > 3 ? 9 : lev === "o" ? -u.r * 0.55 : 2)),
      ).slice(0, 160);
    const vals = U.flatMap((u) => [u.at(y), u.at(ys[0])]).filter((v) => v != null),
      hi = Math.max(...vals.map(Math.abs), 1e-9),
      mid =
        ys.length < 2
          ? GEO().mid(
              GEO().rows.filter((r) => r.level === lev),
              y,
            )
          : null;
    const late = [];
    for (const u of U) {
      const v = u.at(y),
        col = C[GEO().step(v)],
        { x, y: Yy, r } = u;
      if (wide && Math.hypot(x - u.ax, Yy - u.ay) > r * 0.7) {
        g.strokeStyle = C.ink;
        g.globalAlpha = 0.55;
        g.lineWidth = 1;
        g.beginPath();
        g.moveTo(u.ax, u.ay);
        g.lineTo(x, Yy);
        g.stroke();
        g.globalAlpha = 1;
        g.beginPath();
        g.arc(u.ax, u.ay, 2.4, 0, 7);
        g.fillStyle = C.ink;
        g.fill();
      }
      if (kind === "sirkler") {
        g.fillStyle = lev === "o" ? C[u.o.hc] : col;
        g.globalAlpha = lev === "o" ? 0.72 : 0.94;
        g.beginPath();
        g.arc(x, Yy, r, 0, 7);
        g.fill();
        g.globalAlpha = 1;
        g.strokeStyle = C.panel;
        g.lineWidth = 2;
        g.stroke();
        if (r > (lev === "o" ? 19 : 15) && v != null)
          late.push(() => {
            const w = GEO()
              .fmt(v)
              .replace(/ (kr|mill\. kr|innbyggere)$/, "");
            g.font = "600 12.5px system-ui,sans-serif";
            g.textAlign = "center";
            g.lineWidth = 3.5;
            g.strokeStyle = C.panel;
            g.strokeText(w, x, Yy + 4.5);
            g.fillStyle = C.ink;
            g.fillText(w, x, Yy + 4.5);
          });
      } else if (kind === "kake") {
        const P = u.pie(py),
          T = P.reduce((a, b) => a + b, 0);
        g.fillStyle = C.panel;
        g.beginPath();
        g.arc(x, Yy, r + 2, 0, 7);
        g.fill();
        let a = -Math.PI / 2;
        if (T)
          P.forEach((q, i) => {
            const e = a + (q / T) * Math.PI * 2;
            g.fillStyle = C[lev === "o" ? A.sliceC[i] : byUse() ? USEC[i] : AGE[i][1]];
            g.beginPath();
            g.moveTo(x, Yy);
            g.arc(x, Yy, r, a, e);
            g.closePath();
            g.fill();
            g.strokeStyle = C.panel;
            g.lineWidth = 1;
            g.stroke();
            a = e;
          });
        if (lev !== "o" && !byUse() && T && r > 14) {
          const ih = Math.max(r * 0.5, 12.5);
          g.fillStyle = C.panel;
          g.beginPath();
          g.arc(x, Yy, ih, 0, 7);
          g.fill();
          g.fillStyle = C.ink;
          g.font = "600 " + (r > 27 ? 12.5 : 10.5) + "px system-ui,sans-serif";
          g.textAlign = "center";
          g.fillText(Math.round((P[3] / T) * 100) + "%", x, Yy + 4);
        }
      } else if (kind === "soyler" || ys.length < 2) {
        const a = ys.length > 1 ? u.at(ys[0]) : mid,
          h = 26,
          bw = 11,
          base = Yy + 14,
          bar = (q, i, fill) => {
            if (q == null) return;
            const z = Math.max(1, (Math.abs(q) / hi) * h);
            g.fillStyle = fill;
            g.fillRect(x - bw - 1 + i * (bw + 2), q < 0 ? base : base - z, bw, z);
          };
        g.fillStyle = C.panel;
        g.globalAlpha = 0.9;
        g.beginPath();
        g.roundRect(x - 20, base - h - 17, 40, h + 22, 5);
        g.fill();
        g.globalAlpha = 1;
        bar(a, 0, C.mute);
        bar(v, 1, C.accent);
        g.strokeStyle = C.ink;
        g.lineWidth = 1;
        g.beginPath();
        g.moveTo(x - 16, base + 0.5);
        g.lineTo(x + 16, base + 0.5);
        g.stroke();
        if (v != null)
          write(
            GEO()
              .fmt(v)
              .replace(/ (kr|mill\. kr|innbyggere)$/, ""),
            x,
            base - h - 5,
            { al: "center", z: 12, b: 1 },
          );
      } else {
        const q = ys.map((z) => u.at(z)),
          ok = q.filter((z) => z != null),
          lo = Math.min(...ok),
          up = Math.max(...ok),
          px = (i) => x - 27 + (i / (ys.length - 1)) * 54,
          pz = (n) => Yy + 11 - ((n - lo) / (up - lo || 1)) * 20;
        g.fillStyle = C.panel;
        g.globalAlpha = 0.93;
        g.beginPath();
        g.roundRect(x - 32, Yy - 26, 64, 43, 6);
        g.fill();
        g.globalAlpha = 1;
        g.strokeStyle = C.mute;
        g.lineWidth = 1.6;
        const line = (n, st) => {
          g.strokeStyle = st;
          g.beginPath();
          let on = false;
          q.slice(0, n).forEach((z, i) => {
            if (z == null) return;
            on ? g.lineTo(px(i), pz(z)) : g.moveTo(px(i), pz(z));
            on = true;
          });
          g.stroke();
        };
        line(q.length, C.mute);
        const k = ys.indexOf(y);
        g.lineWidth = 2.2;
        line(k + 1, C.accent);
        if (v != null) {
          g.fillStyle = C.accent;
          g.beginPath();
          g.arc(px(k), pz(v), 3.4, 0, 7);
          g.fill();
          write(
            GEO()
              .fmt(v)
              .replace(/ (kr|mill\. kr|innbyggere)$/, ""),
            x,
            Yy - 14,
            { al: "center", z: 11.5, b: 1 },
          );
        }
      }
      if (wide || lev === "b" || s > 3 || (lev === "o" && u.r > 11 && free(taken, x, Yy + r + 11, u.name.length * 3.6, 7)))
        late.push(() =>
          write(u.name, x, Yy + r + (kind === "soyler" || ys.length < 2 ? 12 : kind === "trend" ? 1 : 15), {
            al: "center",
            z: wide ? 13 : 12.5,
            b: wide,
          }),
        );
      GL.push({ x, y: Yy, r: r + 3, u });
    }
    late.forEach((f) => f());
  }
  function drawMap(now) {
    const nt = $("note");
    if (!MAP) {
      getMap();
      return;
    }
    GL = [];
    if (!MAP.g) return;
    camMoves = false;
    if (cam && goal) {
      const dt = Math.min(60, now - (camLast || now)) / 1000,
        q = 1 - Math.exp(-dt * 6);
      camLast = now;
      const d = Math.abs(Math.log(goal.k / cam.k)) + Math.hypot(goal.x - cam.x, goal.y - cam.y) / 900;
      if (d > 0.004) {
        const k = cam.k * (goal.k / cam.k) ** q,
          cx = (c) => (W / 2 - c.x) / c.k,
          cy = (c) => (c.y - H / 2) / c.k,
          f = Math.abs(goal.k - cam.k) < 1e-9 ? q : (1 / cam.k - 1 / k) / (1 / cam.k - 1 / goal.k),
          x = cx(cam) + (cx(goal) - cx(cam)) * f,
          y = cy(cam) + (cy(goal) - cy(cam)) * f;
        cam = { k, x: W / 2 - x * k, y: H / 2 + y * k };
        camMoves = true;
      } else cam = { ...goal };
    } else camLast = 0;
    const show = A.measures ? new Set(vis) : { has: () => true },
      filt = A.measures && vis.length < gb().length,
      use = (c) => g.setTransform(DPR * c.k, 0, 0, -DPR * c.k, DPR * c.x, DPR * c.y),
      plain = () => g.setTransform(DPR, 0, 0, DPR, 0, 0),
      lev = KS && GEO().measure().level,
      colour = S.glyph === "farge",
      hz = S.haz,
      tint = (r, a) => {
        g.globalAlpha = a;
        g.fillStyle = C[GEO().step(GEO().val(r))];
        g.fill(MAP.s[r.id].p, "evenodd");
        g.globalAlpha = 1;
      };
    const one = (c, rect, L, key) => {
      const s = c.k * 1000,
        px = (w) => w / c.k,
        code = gs() ? (gs().level === "b" ? gs().code.slice(0, 4) : gs().code) : null,
        F = hz && code && !panels.length ? fare[code] : null,
        taken = [];
      layer("u" + key, c, rect, under);
      plain();
      g.save();
      g.beginPath();
      g.rect(...rect.slice(0, 4));
      g.clip();
      use(c);
      if (lev !== "o")
        for (const r of L)
          if (!S.over.has("zone") && (colour || (filt && show.has(r))))
            tint(r, show.has(r) ? (hz ? 0.25 : S.over.size ? 0.34 : 0.62) : 0.1);
      g.strokeStyle = C.ink;
      g.globalAlpha = s > 2 ? 0.5 : 0.28;
      g.lineWidth = px(s > 4 ? 1.1 : 0.5);
      if (lev === "k" || s > 2) g.stroke(MAP.g.kg);
      if (lev === "b" || s > 5)
        for (const r of KS.rows)
          if (r.level === "b") {
            g.globalAlpha = 0.55;
            g.stroke(MAP.s[r.id].p);
          }
      g.globalAlpha = 0.75;
      g.lineWidth = px(s > 2 ? 1.8 : 1.1);
      g.stroke(MAP.g.fy);
      g.globalAlpha = 1;
      if (filt && lev !== "o")
        for (const r of vis)
          if (MAP.s[r.id] && r.level === lev) {
            g.strokeStyle = C.ink;
            g.lineWidth = px(1.4);
            g.stroke(MAP.s[r.id].p);
          }
      g.restore();
      layer("o" + key, c, rect, over);
      plain();
      g.save();
      g.beginPath();
      g.rect(...rect.slice(0, 4));
      g.clip();
      use(c);
      if (F) {
        g.save();
        g.clip(MAP.s["k" + code].p, "evenodd");
        g.fillStyle = C.sea;
        g.fill(F.sea, "evenodd");
        g.fill(F.lakes, "evenodd");
        g.globalAlpha = 0.16;
        g.fillStyle = C.ink;
        g.fill(F.built);
        g.globalAlpha = 0.45;
        g.strokeStyle = C.ink;
        g.lineWidth = px(1.2);
        g.stroke(F.roads);
        g.globalAlpha = 1;
        for (const [k, p] of F.zones)
          if (p && S.layers.has(k)) {
            g.globalAlpha = 0.5;
            g.fillStyle = C[k];
            g.fill(p, "evenodd");
            g.globalAlpha = 0.95;
            g.strokeStyle = C[k];
            g.lineWidth = px(1);
            g.stroke(p);
          }
        g.restore();
        g.globalAlpha = 1;
      } else if (hz)
        for (const [k, p] of MAP.lines)
          if (S.layers.has(k)) {
            g.strokeStyle = C[k];
            g.lineWidth = px(s > 5 ? 3 : 1.8);
            g.stroke(p);
          }
      const own = HOME && MAP.s[HOME];
      if (own && !panels.length) {
        g.strokeStyle = C.svc;
        g.lineWidth = px(2.4);
        g.stroke(own.p);
      }
      for (const r of [hot, gs()])
        if (r && MAP.s[r.id] && (!rect[4] || r.fylke === rect[4])) {
          g.strokeStyle = C.ink;
          g.lineWidth = px(2.6);
          g.stroke(MAP.s[r.id].p);
        }
      plain();
      const X = (x) => c.x + c.k * x,
        Y = (y) => c.y - c.k * y;
      if (F)
        for (const p of F.places) {
          const st = LAYERS.filter(([k]) => S.layers.has(k) && p.h[k] === "in");
          g.beginPath();
          g.arc(X(p.x), Y(p.y), st.length ? 6 : 3.2, 0, 7);
          g.fillStyle = st.length ? C[st[0][0]] : C.panel;
          g.fill();
          g.lineWidth = st.length ? 2 : 1.2;
          g.strokeStyle = C.ink;
          g.stroke();
          if (st.length) taken.push([X(p.x), Y(p.y), 8, 8]);
        }
      else if (hz)
        for (const p of MAP.in) {
          const k = p[4].find((k) => S.layers.has(k));
          if (!k) continue;
          const x = X(p[0]),
            y = Y(p[1]);
          if (x < rect[0] || x > rect[0] + rect[2] || y < rect[1] || y > rect[1] + rect[3]) continue;
          g.beginPath();
          g.arc(x, y, s > 5 ? 5.5 : 3, 0, 7);
          g.fillStyle = C[k];
          g.fill();
          g.lineWidth = 1.2;
          g.strokeStyle = C.panel;
          g.stroke();
        }
      lagPaint(c, rect, key, s, taken);
      if (MAP.oil && S.oil) offshore(c, rect, taken, lev, s);
      if (!colour) glyphs(c, rect, taken, lev);
      if (rect[4]) write(rect[4], rect[0] + rect[2] / 2, rect[1] + 26, { al: "center", b: 1, z: 16 });
      if (lev === "b" && colour)
        L.forEach((r) => {
          const b = MAP.s[r.id].b,
            w = (b[2] - b[0]) * c.k,
            x = X(MAP.s[r.id].at[0]),
            y = Y(MAP.s[r.id].at[1]);
          if (w > 44 && free(taken, x, y - 4, Math.min(w * 0.6, r.name.length * 3.5 + 4), 8))
            write(r.name, x, y, { al: "center", z: 12.5, b: 1, w: w * 1.2 });
        });
      if (!rect[4] && (colour || s > 1.45 || (s <= 1.45 && false))) names(c, rect, taken);
      if (pin && !rect[4]) {
        const x = X(pin[0]),
          y = Y(pin[1]);
        g.strokeStyle = C.svc;
        g.lineWidth = 3;
        g.beginPath();
        g.arc(x, y, 13, 0, 7);
        g.stroke();
      }
      g.restore();
    };
    if (panels.length) panels.forEach((p, i) => one(p.cam, [...p.rect, p.c], p.L, "p" + i));
    else if (cam) one(cam, [0, 0, W, H], gb(), "m");
    // what the colours mean, and how long a hundred kilometres are
    plain();
    const m = GEO().measure(),
      b = m.breaks,
      items = [];
    if (lev === "o" && S.glyph === "sirkler") items.push([C.oil, "Mest olje"], [C.gas, "Mest gass"]);
    else if (lev === "o" && S.glyph === "kake") items.push([C.oil, "Olje som er igjen"], [C.gas, "Gass som er igjen"], [C.m0, "Tatt opp"]);
    else if (S.glyph === "kake") {
      (byUse() ? DATA.kom.use.names.map((n, i) => [n, USEC[i]]) : AGE).forEach(([n, c]) => items.push([C[c], n]));
    } else if (S.glyph === "soyler" || (S.glyph === "trend" && m.years.length < 2)) {
      items.push([C.mute, m.years.length > 1 ? m.years[0] : "I midten av landet"], [C.accent, GEO().yr(S.t)]);
    } else if (S.glyph === "trend") items.push([C.accent, m.years[0] + " til " + GEO().yr(S.t)], [C.mute, "Resten, til " + m.years.at(-1)]);
    else
      for (let i = 5; i >= 0; i--) {
        if (i > 1 && b[i - 2] === Infinity) continue;
        items.push([
          C["m" + i],
          i === 0
            ? GEO().fmt(null)
            : i === 1
              ? b[0] === Infinity
                ? "Funnet"
                : "Under " + GEO().fmt(b[0])
              : i === 5 || b[i - 1] === Infinity
                ? GEO().fmt(b[i - 2]) + " eller mer"
                : GEO()
                    .fmt(b[i - 2])
                    .replace(/ (mill\. Sm³|kr|%|mill\. kr|innbyggere)$/, "") +
                  " til " +
                  GEO().fmt(b[i - 1]),
        ]);
      }
    if (S.over.has("zone")) items.length = 0;
    for (const k in KR) if (S.over.has(k) && mapCode()) items.splice(0, items.length, ...krLegend(k));
    if (W < 520 && items.length === 6) items.splice(1, 4, items[3]);
    for (const k of S.over)
      if (KR[k]) continue;
      else if (k === "oil") items.push([C.oil, "Mest olje"], [C.gas, "Mest gass"]);
      else if (k === "kabel") {
        if (W < 700) items.length = 0;
        items.push(...kLeg());
      } else if (k === "dep") items.push([C.met, "Metaller"], [C.imi, "Industrimineraler"], [C.nat, "Naturstein"]);
      else if (k === "zone") items.push([C.accent, "Strøm til overs"], [C.svc, "Mangler strøm"]);
      else items.push([C[k], ov(k)[1] + (S.mon !== "" && (k === "gear" || k === "spawn") ? ", " + M[S.mon] : "")]);
    const lh = items.length * 18 + (cam && !panels.length ? 28 : 8),
      ly = H - lh - (W < 520 ? 58 : 12);
    g.globalAlpha = 0.92;
    g.fillStyle = C.panel;
    g.beginPath();
    g.roundRect(8, ly - 6, 196, lh + 8, 8);
    g.fill();
    g.globalAlpha = 1;
    items.forEach(([c, w], i) => {
      g.fillStyle = c;
      g.fillRect(18, ly + 2 + i * 18, 20, 13);
      write(w, 46, ly + 13 + i * 18, { z: 13, w: 152, halo: C.panel });
    });
    if (cam && !panels.length) {
      const km = [1, 2, 5, 10, 20, 50, 100, 200, 500].filter((n) => n * 1000 * cam.k < 130).pop() || 1,
        w = km * 1000 * cam.k,
        y = ly + items.length * 18 + 12;
      g.strokeStyle = C.ink;
      g.lineWidth = 1.5;
      g.beginPath();
      g.moveTo(18, y - 4);
      g.lineTo(18, y);
      g.lineTo(18 + w, y);
      g.lineTo(18 + w, y - 4);
      g.stroke();
      write(km + " km", 24 + w, y + 3, { z: 12.5, soft: 1, halo: C.panel });
    }
    const code = gs() && (gs().level === "b" ? gs().code.slice(0, 4) : gs().code),
      inZ = code && hz ? MAP.in.filter((p) => p[3] === code).length : 0;
    let txt = "";
    if (hz && !code) txt = "Prikkene er skoler, sykehjem og andre viktige bygg i en faresone. Velg en kommune for å se sonene.";
    else if (hz && code && !panels.length)
      txt = MAP.files.has(code)
        ? (inZ
            ? nf(inZ) + (inZ === 1 ? " viktig bygg i kommunen ligger" : " viktige bygg i kommunen ligger") + " i en faresone."
            : "Ingen av byggene vi kjenner i kommunen, ligger i en kartlagt sone.") +
          " Der ingen har kartlagt, er det tomt. Det betyr ikke trygt."
        : "Sonene er med for ti kommuner i dette utkastet. Her vises bare byggene og strekningene.";
    else if (lev === "o")
      txt =
        S.glyph === "sirkler"
          ? "Størrelsen er " + GEO().measure().name.toLowerCase() + ". Strekene er rørledninger, firkantene er anlegg på land."
          : "Strekene er rørledninger, firkantene er anlegg på land.";
    else if (!colour && lev === "k" && cam && cam.k * 1000 < 1.45)
      txt =
        "Hver figur er et fylke" +
        (S.glyph === "kake" ? (byUse() ? "" : ", med andelen over 80 år i midten") : TOTAL.has(m.id) ? "" : ", i snitt etter folketall") +
        ". Zoom inn for å se kommunene.";
    nt.textContent = txt;
    nt.hidden = !txt;
  }
  function onMap(x, y) {
    if (!MAP) return null;
    const G0 = [...GL].reverse().find((q) => Math.hypot(q.x - x, q.y - y) < q.r);
    if (G0) {
      const o = G0.u.o;
      return o.rows
        ? { id: "f" + o.name, ghost: 1, fy: o, name: o.name + ": " + KS.fmt(G0.u.at(KS.yr(S.t))) + ". Trykk for å zoome inn." }
        : o;
    }
    const at = (c, L) => {
        const mx = (x - c.x) / c.k,
          my = (c.y - y) / c.k;
        return (
          L.find((r) => {
            const s = MAP.s[r.id];
            if (!s || mx < s.b[0] || mx > s.b[2] || my < s.b[1] || my > s.b[3]) return false;
            g.setTransform(1, 0, 0, 1, 0, 0);
            return g.isPointInPath(s.p, mx, my, "evenodd");
          }) || null
        );
      },
      tell = (r) => r && { ...{}, row: r };
    if (panels.length) {
      const p = panels.find((p) => x >= p.rect[0] && x < p.rect[0] + p.rect[2] && y >= p.rect[1] && y < p.rect[1] + p.rect[3]);
      return p ? at(p.cam, p.L) : null;
    }
    if (!cam) return null;
    if (S.haz && gs()) {
      const F = fare[gs().level === "b" ? sel.code.slice(0, 4) : gs().code],
        q = F && F.places.find((p) => Math.hypot(cam.x + cam.k * p.x - x, cam.y - cam.k * p.y - y) < 8);
      if (q) {
        const z = LAYERS.filter(([k]) => q.h[k] === "in").map((l) => l[1].toLowerCase());
        return { id: "p", ghost: 1, name: q.name + (z.length ? ". Ligger i sone for " + z.join(" og ") : "") };
      }
    }
    if (S.over.size) {
      const o = lagHit(cam, x, y);
      if (o)
        return {
          id: "lag",
          ghost: 1,
          lag: o,
          name:
            o.n != null
              ? nf(MON() == null ? o.n : o.mon[MON()]) + " meldinger om redskap" + (MON() == null ? "" : " i " + M[MON()])
              : o.name +
                (o.net != null
                  ? ", " + (o.net > 0 ? "til overs " : "mangler ") + nf(Math.abs(o.net), 1) + " TWh"
                  : o.v
                    ? ", " + (o.k === "farm" ? nf(o.v) + " tonn" : nf(o.v, 1) + " MW")
                    : ""),
        };
      if (S.oil && MAP.oil) {
        const q =
          OS.rows
            .filter((r) => r.left > 0 && MAP.s[r.id])
            .find(
              (r) => Math.hypot(cam.x + cam.k * MAP.s[r.id].at[0] - x, cam.y - cam.k * MAP.s[r.id].at[1] - y) < oilR(r, cam.k * 1000) + 2,
            ) || at(cam, OS.rows);
        if (q) return { id: "lag", ghost: 1, lag: { oil: q }, name: q.name + ". " + q.hct + ", " + nf(q.left, 1) + " mill. Sm³ igjen" };
      }
    }
    return at(cam, gb());
  }
  const zoom = (f, x = W / 2, y = H / 2) => {
    if (!cam || !far()) return;
    const c = goal || cam,
      k = clamp(c.k * f, 2e-4, 0.5),
      q = k / c.k;
    goal = { k, x: x - (x - c.x) * q, y: y - (y - c.y) * q };
    if (calm) cam = { ...goal };
    wake();
  };
  /* ---- The timeline ---- */
  const TX = () => {
      const a = A.min,
        b = A.max;
      return [a, b, (d) => 12 + ((d - a) / (b - a || 1)) * (LW - 24), (x) => a + clamp((x - 12) / (LW - 24), 0, 1) * (b - a)];
    },
    short = (d) =>
      A.yearly
        ? iso(d).slice(0, 4)
        : new Date(T0 + d * 864e5).toLocaleDateString("nb-NO", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }),
    snap = (d) =>
      A.yearly
        ? A.yearly
            .map((y) => num(y + "-12-31"))
            .filter((x) => x >= A.min && x <= A.max)
            .sort((a, c) => Math.abs(a - d) - Math.abs(c - d))[0]
        : Math.round(d);
  function runner() {
    const q = $("run");
    q.min = S.from;
    q.max = S.to;
    q.step = 1;
    q.value = S.t;
    q.setAttribute("aria-valuetext", A.yearly ? iso(S.t).slice(0, 4) : say(S.t));
    $("r0").textContent = short(S.from);
    $("r1").textContent = short(S.to);
  }
  function hist() {
    runner();
    mini();
    const w = LW,
      h = LH;
    if (!w || $("tid").hidden) return;
    const [a0, b0, x] = TX(),
      top = 20,
      base = h - 19.5;
    lg.setTransform(DPR, 0, 0, DPR, 0, 0);
    lg.clearRect(0, 0, w, h);
    const n = A.yearly ? 0 : Math.min(260, Math.floor((w - 24) / 4)),
      B = Array.from({ length: n }, () => ({}));
    lg.font = "13px system-ui,sans-serif";
    lg.textAlign = "center";
    lg.fillStyle = C.accent;
    lg.globalAlpha = 0.13;
    lg.fillRect(x(S.from), top, x(S.to) - x(S.from), base - top);
    lg.globalAlpha = 1;
    if (n) {
      let mx = 1;
      const F = S.focus.size ? new Set(focus().flatMap(actOf)) : null,
        src = A.only
          ? A.rows.filter(
              (r) =>
                (!F || F.has(r)) &&
                S.kinds.has(r.kind) &&
                (S.dep === "" || r.dep === +S.dep) &&
                (!S.q || r.name.toLowerCase().includes(S.q.toLowerCase())),
            )
          : vis;
      for (const r of src)
        for (const d of r.hits)
          if (d >= a0 && d <= b0) {
            const b = B[clamp(Math.floor(((d - a0) / (b0 - a0)) * n), 0, n - 1)];
            b[r.color] = (b[r.color] || 0) + 1;
          }
      B.forEach(
        (b) =>
          (mx = Math.max(
            mx,
            Object.values(b).reduce((a, c) => a + c, 0),
          )),
      );
      B.forEach((b, i) => {
        let y = base;
        const bx = 12 + (i * (w - 24)) / n,
          d = a0 + ((i + 0.5) / n) * (b0 - a0);
        const all = Object.values(b).reduce((n, v) => n + v, 0);
        for (const [c, v] of Object.entries(b)) {
          const q = (v / all) * Math.sqrt(all / mx) * (base - top - 4);
          lg.fillStyle = C[c];
          lg.globalAlpha = d >= S.from && d <= S.to ? 1 : 0.35;
          lg.fillRect(bx, y - q, Math.max(1, (w - 24) / n - 1), q);
          y -= q;
        }
      });
      lg.globalAlpha = 1;
    }
    lg.strokeStyle = C.line;
    lg.beginPath();
    lg.moveTo(12, base);
    lg.lineTo(w - 12, base);
    lg.stroke();
    lg.fillStyle = C.soft;
    if (A.yearly)
      A.yearly.forEach((y, i) => {
        const d = num(y + "-12-31");
        if (A.yearly.length < (w < 500 ? 8 : 14) || (y % (A.yearly.length > 30 ? 10 : 5) === 0 && (i === 0 || i > 2)) || i === 0)
          lg.fillText(y, clamp(x(d), 26, w - 26), h - 4);
        lg.globalAlpha = d >= S.from && d <= S.to ? 1 : 0.45;
        lg.beginPath();
        lg.arc(x(d), base, 5, 0, 7);
        lg.fill();
        lg.globalAlpha = 1;
      });
    else {
      let last = -99;
      for (let y = +iso(a0).slice(0, 4); y <= +iso(b0).slice(0, 4) + 1; y++) {
        const X = x(num(y + "-01-01"));
        if (X < 16 || X > w - 20 || X - last < 48) continue;
        last = X;
        lg.fillText(y, X, h - 4);
        lg.fillRect(X - 0.5, base, 1, 5);
      }
      if (b0 > TODAY) {
        lg.strokeStyle = C.soft;
        lg.setLineDash([3, 3]);
        lg.beginPath();
        lg.moveTo(x(TODAY), top);
        lg.lineTo(x(TODAY), base);
        lg.stroke();
        lg.setLineDash([]);
      }
    }
    const X = x(S.t);
    if (S.t > S.from && S.t < S.to) {
      lg.strokeStyle = C.ink;
      lg.lineWidth = 2;
      lg.beginPath();
      lg.moveTo(X, top);
      lg.lineTo(X, base);
      lg.stroke();
      lg.lineWidth = 1;
    }
    lg.fillStyle = C.ink;
    lg.font = "600 13px system-ui,sans-serif";
    const a = short(S.from),
      b = short(S.to),
      wa = lg.measureText(a).width,
      wb = lg.measureText(b).width;
    let xa = clamp(x(S.from) - wa / 2, 2, w - wa - 2),
      xb = clamp(x(S.to) - wb / 2, 2, w - wb - 2);
    if (xb - xa < wa + 14) {
      const m = (xa + wa + xb) / 2;
      xa = clamp(Math.min(xa, m - wa - 7), 2, w - wa - wb - 16);
      xb = Math.max(xb, xa + wa + 14);
      if (xb + wb > w - 2) {
        xb = w - wb - 2;
        xa = xb - wa - 14;
      }
    }
    lg.textAlign = "left";
    lg.fillText(a, xa, 13);
    lg.fillText(b, xb, 13);
    for (const [id, k, lo, hi] of [
      ["h0", "from", A.min, S.to],
      ["h1", "to", S.from, A.max],
    ]) {
      const e = $(id);
      e.style.left = x(S[k]) + "px";
      e.setAttribute("aria-valuemin", lo);
      e.setAttribute("aria-valuemax", hi);
      e.setAttribute("aria-valuenow", S[k]);
      e.setAttribute("aria-valuetext", A.yearly ? short(S[k]) : say(S[k]));
    }
  }
  // The start or the stop is moved. The picture shows the end of the time that is chosen.
  function setTime(a, b) {
    const one = A.yearly ? 300 : 1;
    a = snap(a);
    b = snap(b);
    if (b - a < one) return;
    if (a === S.from && b === S.to) return;
    playing = false;
    S.tf = null;
    S.from = a;
    S.to = b;
    S.t = b;
    hist();
    mark();
    clearTimeout(setTime.t);
    setTime.t = setTimeout(() => {
      timePick(periods());
      apply();
    }, 60);
  }
  function timePick(per) {
    const at = document.activeElement?.id,
      L = per.map(([w, a, b]) =>
        el("button", { type: "button", class: "chip", "aria-pressed": S.from === a && S.to === b, onclick: () => span(a, b) }, w),
      );
    $("tp").replaceChildren(
      ...L,
      el("span", { class: "sp" }),
      ...(A.yearly
        ? []
        : [
            ["Fra", "from"],
            ["Til", "to"],
          ].map(([w, k]) =>
            el(
              "label",
              {},
              w,
              el("input", {
                class: "f",
                type: "date",
                id: "p" + k,
                min: iso(A.min),
                max: iso(A.max),
                value: iso(S[k]),
                onchange: (e) => {
                  const v = num(e.target.value);
                  if (v >= A.min && v <= A.max) k === "from" ? span(Math.min(v, S.to - 1), S.to) : span(S.from, Math.max(v, S.from + 1));
                },
              }),
            ),
          )),
    );
    if (at === "pfrom" || at === "pto") $(at)?.focus();
  }
  const ICON = {
      play: '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" ><path d="M7 4.5v15l12-7.5z" fill="currentColor"/></svg>',
      pause:
        '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" ><path d="M6.5 5h4v14h-4zM13.5 5h4v14h-4z" fill="currentColor"/></svg>',
      full: '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/></svg>',
      min: '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 4v5H4M20 9h-5V4M15 20v-5h5M4 15h5v5"/></svg>',
    },
    sign2 = (b, k, w) => {
      if (b.dataset.k !== k) {
        b.dataset.k = k;
        b.innerHTML = ICON[k];
      }
      b.setAttribute("aria-label", w);
      b.title = w;
    },
    SPEED = [
      [0.25, "¼×"],
      [0.5, "½×"],
      [1, "1×"],
      [2, "2×"],
      [4, "4×"],
    ];
  function speed() {
    const n = SPEED.find((x) => x[0] === S.speed) || SPEED[2];
    $("spt").textContent = n[0] === 1 ? "" : n[1];
    $("spb").setAttribute("aria-label", "Fart: " + n[1]);
    $("spp").replaceChildren(
      ...SPEED.map(([v, w]) =>
        el(
          "button",
          {
            type: "button",
            "aria-pressed": v === n[0],
            onclick: () => {
              S.speed = v;
              keep();
              speed();
              $("spp").hidePopover();
              $("spb").focus();
            },
          },
          w,
        ),
      ),
    );
  }
  function openTime(on) {
    $("tid").hidden = !on;
    $("app").classList.toggle("tid", on);
    $("tb").setAttribute("aria-expanded", on);
    store.tid = on;
    if (A) {
      keep();
      hist();
    }
  }
  // A small drawing of each kind of picture, so that the reader sees what they choose.
  const THUMB = {
      bills: '<path class="b" d="M8 8h18M8 18h12M8 28h22"/><path class="a" d="M26 6.500h16v3H26zM20 16.500h26v3H20zM30 26.500h10v3H30z"/>',
      who: '<path class="b" d="M8 5C16 5 14 8 22 8V16C14 16 16 15 8 15zM26 8C34 8 32 5 40 5V13C32 13 34 16 26 16zM44 5C48 5 48 9 53 9V15C48 15 48 13 44 13z"/><path class="c" d="M8 19C16 19 14 21 22 21V34C14 34 16 34 8 34zM26 21C34 21 32 18 40 18V34C32 34 34 34 26 34zM44 18C48 18 48 20 53 20V34C48 34 48 34 44 34z"/><path class="a" d="M4 5h4v10H4zM4 19h4v15H4zM22 8h4v8h-4zM22 21h4v13h-4zM40 5h4v8h-4zM40 18h4v16h-4zM53 9h4v6h-4zM53 20h4v14h-4z"/>',
      stream:
        '<path class="b" d="M2 16C14 16 16 8 28 10S46 4 58 8V20C46 18 40 22 28 21S14 24 2 23z"/><path class="a" d="M2 23C14 24 16 21 28 21S46 18 58 20V29C46 30 40 26 28 30S14 29 2 28z"/><path class="c" d="M2 28C14 29 16 31 28 30S46 30 58 29V34C46 37 40 33 28 36S14 34 2 33z"/>',
      weave:
        '<path class="b" d="M8 5C26 5 26 12 34 12V20C26 20 26 15 8 15z"/><path class="c" d="M8 18C26 18 26 24 34 24V34C26 34 26 34 8 34z"/><path class="a" d="M4 5h4v10H4zM4 18h4v16H4zM32 12h4v8h-4zM32 24h4v10h-4z"/><path d="M36 16C44 16 44 9 52 9M36 28C44 28 44 22 52 22M36 29C44 29 44 33 52 33" fill="none" stroke="var(--accent)"/><circle class="a" cx="53" cy="9" r="3"/><circle class="a" cx="53" cy="22" r="3"/><circle class="a" cx="53" cy="33" r="3"/>',
      calc: '<path class="a" d="M3 6h20v6H3zM3 17h14v6H3zM3 28h24v6H3z"/><path class="c" d="M31 6h8v6h-8zM31 17h11v6H31zM31 28h6v6h-6z"/><path class="b" d="M46 6h11v6H46zM46 17h7v6h-7zM46 28h9v6h-9z"/>',
      cross:
        '<path class="a" d="M8 28h30v6H8z"/><path class="b" d="M38 28h14v6H38zM8 20h18v6H8z"/><path class="c" d="M26 20h26v6H26zM8 12h8v6H8z"/><path class="b" d="M16 12h36v6H16z"/><path class="d" d="M4 6h52"/>',
      work: '<path class="c" d="M2 6 20 9 40 7 58 10V16L40 14 20 17 2 14z"/><path class="b" d="M2 14 20 17 40 14 58 16V25L40 24 20 26 2 24z"/><path class="a" d="M2 24 20 26 40 24 58 25V37H2z"/><path d="M40 3v34" stroke="var(--ink)" stroke-width="1.5"/>',
      ills: '<rect class="l" x="3" y="4" width="25" height="14" rx="3"/><rect class="l" x="32" y="4" width="25" height="14" rx="3"/><rect class="l" x="3" y="22" width="25" height="14" rx="3"/><rect class="l" x="32" y="22" width="25" height="14" rx="3"/><path class="a" d="M6 16 26 8v8zM35 16l10-1 9-6v7zM6 34l6-7 14 5v2zM35 34l19-2v2z"/>',
      tree: '<path class="a" d="M4 4h26v32H4z"/><path class="b" d="M32 4h24v18H32z"/><path class="c" d="M32 24h13v12H32zM47 24h9v12h-9z"/>',
      lines:
        '<path d="M4 30 18 22 32 24 56 7" fill="none" stroke="var(--accent)" stroke-width="3"/><path class="d" d="M4 30 20 27 36 29 56 24"/>',
      money:
        '<path class="a" d="M4 6h22v6H4zM4 15h16v6H4z"/><path class="b" d="M4 24h10v6H4z"/><path class="c" d="M33 6h23v6H33zM33 15h18v6H33zM33 24h12v6H33z"/>',
      goals:
        '<path class="b" d="M8 5h36v5H8zM8 13h24v5H8zM8 21h44v5H8zM8 29h18v5H8z"/><path class="a" d="M38 3h2v9h-2zM28 11h2v9h-2zM40 19h2v9h-2zM32 27h2v9h-2z"/>',
      draft:
        '<path class="c" d="M5 4h22v32H5z"/><path class="b" d="M33 4h22v32H33z"/><path class="l" d="M9 11h14M9 17h14M9 23h9M37 11h14M37 17h9"/>',
      pyramid: '<path class="a" d="M30 3 37 13H23z"/><path class="b" d="M22 15h16l6 9H16z"/><path class="c" d="M15 26h30l7 9H8z"/>',
      groups: [
        [12, 10],
        [17, 14],
        [11, 16],
        [30, 9],
        [35, 13],
        [29, 15],
        [34, 18],
        [48, 11],
        [50, 16],
        [14, 29],
        [20, 31],
        [32, 28],
        [37, 31],
        [31, 33],
        [48, 28],
        [52, 32],
        [46, 33],
      ]
        .map(([x, y], i) => '<circle class="' + "abc"[i % 3] + '" cx="' + x + '" cy="' + y + '" r="2.4"/>')
        .join(""),
      bars: '<path class="a" d="M6 5h46v6H6z"/><path class="b" d="M6 13h34v6H6z"/><path class="b" d="M6 21h22v6H6z"/><path class="c" d="M6 29h12v6H6z"/>',
      map: '<path class="b" d="M44 3l6 3-7 6-6 5-3 8-2 7-7 4-7-3 1-8 7-5 5-8 6-6z"/><circle class="a" cx="28" cy="27" r="3.4"/><circle class="a" cx="37" cy="13" r="2.4"/>',
      stack:
        '<path class="c" d="M6 35V27l12-2 12-3 12-3 12-4v20z"/><path class="b" d="M6 27v-6l12-2 12-4 12-3 12-4v7l-12 4-12 3-12 3z"/><path class="a" d="M6 21v-3l12-3 12-4 12-4 12-3v4l-12 4-12 3-12 4z"/>',
      calendar: Array.from(
        { length: 21 },
        (_, i) =>
          '<rect class="' +
          (i % 5 === 2 ? "a" : i % 3 ? "c" : "b") +
          '" x="' +
          (5 + (i % 7) * 7.3) +
          '" y="' +
          (5 + Math.floor(i / 7) * 10.5) +
          '" width="6" height="8.5" rx="1.2"/>',
      ).join(""),
      swarm:
        '<path class="l" d="M4 33h52M30 5v28"/>' +
        [
          [10, 28],
          [15, 27],
          [19, 29],
          [22, 24],
          [24, 29],
          [28, 20],
          [29, 26],
          [33, 15],
          [33, 22],
          [34, 28],
          [38, 24],
          [39, 29],
          [44, 27],
          [51, 28],
        ]
          .map(([x, y], i) => '<circle class="' + (x > 30 ? "a" : "b") + '" cx="' + x + '" cy="' + y + '" r="2.4"/>')
          .join(""),
      bubbles:
        '<circle class="a" cx="19" cy="20" r="12"/><circle class="b" cx="41" cy="14" r="8"/><circle class="c" cx="40" cy="30" r="5.5"/><circle class="b" cx="52" cy="26" r="3.6"/>',
      rooms:
        '<path class="c" d="M5 4h24v14H5zM5 22h38v14H5z"/>' +
        [
          [11, 12],
          [23, 12],
          [11, 30],
          [20, 30],
          [29, 30],
          [38, 30],
        ]
          .map(
            ([x, y]) =>
              '<circle class="a" cx="' +
              x +
              '" cy="' +
              (y - 4) +
              '" r="2"/><path class="a" d="M' +
              (x - 3) +
              " " +
              (y + 4) +
              'q0-5 3-5t3 5z"/>',
          )
          .join("") +
        '<path class="d" d="M5 4h12v14H5zM5 22h28v14H5z"/>',
      land: '<path class="b" d="M4 36V10h7v26z"/><path class="c" d="M13 36V15h8v4h5v17z"/><path class="b" d="M28 36V22h4v5h12v9z"/><path class="c" d="M46 36V25h4v11z"/><path class="a" d="M51 36V5h6v31z"/>',
    },
    thumb = (k) => {
      const t = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      t.setAttribute("viewBox", "0 0 60 40");
      t.setAttribute("class", "th");
      t.setAttribute("aria-hidden", "true");
      t.innerHTML =
        THUMB[k] ||
        (k === "desk"
          ? '<g fill="var(--accent)"><rect x="8" y="8" width="20" height="11" rx="2"/><rect x="32" y="8" width="20" height="11" rx="2" opacity=".55"/><rect x="8" y="22" width="20" height="11" rx="2" opacity=".55"/><rect x="32" y="22" width="20" height="11" rx="2" opacity=".3"/></g>'
          : THUMB.groups);
      return t;
    };
  function mark() {
    keep();
    next();
    sign2($("play"), playing ? "pause" : "play", playing ? "Pause" : S.t < S.to && S.t > S.from ? "Fortsett" : "Spill av");
    const n = vis.reduce((n, r) => n + (lit(r) && !r.still ? 1 : 0), 0);
    $("now").replaceChildren(
      el("b", {}, A.measures ? A.yr(S.t) : A.yearly ? iso(S.t).slice(0, 4) : say(S.t)),
      A.clk === "work"
        ? +iso(S.t).slice(0, 4) > 2025
          ? "Regnet fram"
          : "Målt av SSB"
        : A.clk === "money"
          ? +iso(S.t).slice(0, 4) > 2025
            ? "Vedtatt budsjett"
            : "Regnskap"
          : (isFolk() || isFM()) && !A.sim
            ? "SSBs framskriving, hovedalternativet"
            : A.measures
              ? A.measure().name
              : A.yearly
                ? A.sim
                  ? "Modellen regner. Det er ikke et varsel"
                  : nf(vis.length) + " yrker"
                : vis.length && vis.every((r) => r.still)
                  ? ""
                  : nf(n - (A.only ? vis.filter((r) => r.wait).length : 0)) +
                    (ahead()
                      ? " endringer fram til " + short(S.to)
                      : (A.only ? " endringer" : " av " + nf(vis.length) + " berørt") + " siden " + short(S.from)),
    );
    $("glyph").hidden = A.views[S.view][1] !== "map";
    if ($("glyph").dataset.k !== S.glyph) {
      $("glyph").dataset.k = S.glyph;
      $("glyph").replaceChildren(
        ...GLYPHS.map(([k, w]) =>
          el(
            "button",
            {
              type: "button",
              "aria-pressed": S.glyph === k,
              onclick: () => {
                S.glyph = k;
                mark();
                wake();
                [...$("glyph").children].find((b) => b.textContent === w).focus();
              },
            },
            w,
          ),
        ),
      );
    }
    $("stage").classList.toggle("map", A.views[S.view][1] === "map");
    $("stage").classList.toggle("folk", isFolk() || /^(draft|desk)$/.test(A.views[S.view][1]));
    requestAnimationFrame(() => {
      $("say").style.maxWidth = isFolk() ? Math.max(160, W - $("views").offsetWidth - 36) + "px" : "";
    });
    $("zoom").hidden = $("lagb").hidden = A.views[S.view][1] !== "map";
    if (A.views[S.view][1] !== "map") $("note").hidden = true;
    const vn = A.views[S.view];
    if ($("vb").dataset.k !== vn[1]) {
      $("vb").dataset.k = vn[1];
      $("vb").replaceChildren(thumb(vn[1]), "Visualisering");
    }
    $("vb").setAttribute("aria-label", "Visualisering: " + vn[0]);
    const vk = A.id + S.view;
    if ($("vp").dataset.k !== vk) {
      $("vp").dataset.k = vk;
      const vbt = ([w, k], i) =>
        el(
          "button",
          {
            type: "button",
            "aria-pressed": i === S.view,
            onclick: () => {
              $("vp").hidePopover();
              S.view = i;
              setClock(clockOf());
              if (osel?.k === "folk") {
                osel = null;
                $("app").classList.toggle("nodet", !sel);
                $("app").classList.toggle("det", !!sel);
                detail();
              }
              if ((isFolk() || isFM()) && !A.sim && !A.yearly.includes("2050")) setMeasure("old");
              if (A.id !== "tvillingen") {
                S.t = nowT();
                S.tf = null;
              }
              autoplay();
              rail();
              apply();
              wake();
              $("vb").focus();
            },
          },
          thumb(k),
          el("span", {}, w),
        );
      $("vp").replaceChildren(
        ...[
          [
            "Det du har valgt",
            (v) => !["rooms", "land", "weave", "calc", "cross", "work", "ills", "lines", "money", "goals"].includes(v[1]),
          ],
          ["Folk, tjenester og arbeid", (v) => ["rooms", "land", "weave", "calc", "cross", "work"].includes(v[1])],
          ["Veien videre", (v) => ["ills", "lines", "money", "goals"].includes(v[1])],
        ].flatMap(([h, f]) => {
          const L = A.views.map((v, i) => [v, i]).filter(([v]) => f(v));
          return L.length
            ? [
                el("b", {}, h),
                el(
                  "div",
                  { class: "vg" },
                  L.map(([v, i]) => vbt(v, i)),
                ),
              ]
            : [];
        }),
      );
    }
  }
  /* ---- The table ---- */
  /* ---- The table: every column can be sorted, filtered, moved and made wider from its own heading. What is filtered here also holds for the picture and the key figures. ---- */
  const ICO = {
      link: '<path d="M10 14a4 4 0 0 0 6 .4l3-3a4 4 0 0 0-5.7-5.7L12 7M14 10a4 4 0 0 0-6-.4l-3 3a4 4 0 0 0 5.7 5.7L12 17"/>',
      mark: '<path d="M7 4h10v16l-5-4-5 4z"/>',
      copy: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M15 5H6a2 2 0 0 0-2 2v9"/>',
      sheet: '<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M4 10h16M4 15h16M10 4v16"/>',
      sort: '<path d="M8 6v12M8 18l-3-3M8 18l3-3M16 18V6M16 6l-3 3M16 6l3 3"/>',
      up: '<path d="M12 19V5M12 5l-5 5M12 5l5 5"/>',
      down: '<path d="M12 5v14M12 19l-5-5M12 19l5-5"/>',
      filter: '<path d="M4 6h16M7 12h10M10 18h4"/>',
      plus: '<path d="M12 5v14M5 12h14"/>',
      x: '<path d="M6 6l12 12M18 6 6 18"/>',
      find: '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>',
      open: '<path d="M9 5H5v14h14v-4M13 4h7v7M20 4l-9 9"/>',
      out: '<path d="M7 17 17 7M9 7h8v8"/>',
      load: '<path d="M12 4v11M12 15l-4-4M12 15l4-4M5 20h14"/>',
      grip: '<path d="M9 6h.01M9 12h.01M9 18h.01M15 6h.01M15 12h.01M15 18h.01" stroke-width="2.6"/>',
      eye: '<path d="M3 12s3.5-6 9-6 9 6 9 6-3.5 6-9 6-9-6-9-6z"/><circle cx="12" cy="12" r="2.6"/>',
      left: '<path d="M19 12H5M5 12l5-5M5 12l5 5"/>',
      right: '<path d="M5 12h14M19 12l-5-5M19 12l-5 5"/>',
    },
    ico = (k, s = 18) => {
      const t = document.createElement("template");
      t.innerHTML =
        '<svg viewBox="0 0 24 24" width="' +
        s +
        '" height="' +
        s +
        '" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
        ICO[k] +
        "</svg>";
      return t.content.firstChild;
    };
  const KCOL = ["Type", "Hvem gir den", "Slags feil", "Hva slags", "Hvor den finnes", "Fra"],
    DATEW = /^\d+\. (januar|februar|mars|april|mai|juni|juli|august|september|oktober|november|desember) \d{4}$/;
  /* What a column is: the kind, the department, a list of words, a number, a day or free text */
  function roles0() {
    if (A.roled) return;
    A.roled = 1;
    const many = A.kinds.length > 1 && !A.noKind && !A.measures;
    for (const c of A.cols) {
      if (many && (KCOL.includes(c.h) || (A.sim && c.h === "Område")) && !A.cols.some((x) => x.role === "kind")) c.role = "kind";
      else if (c.h === "Departement" && !A.dept) c.role = "dep";
      else if (A.area && (c.h === "Område" || c.h === "Tjenesteområde")) c.role = "area";
    }
    if (many && !A.cols.some((c) => c.role === "kind"))
      A.cols.push({ h: A.kindLabel || "Slags", role: "kind", v: (r) => A.kinds[r.kind][0] });
  }
  function roles() {
    roles0();
    if (A.typed) return;
    A.typed = 1;
    for (const c of A.cols) {
      if (c.role || c.multi) {
        c.t = "cat";
        continue;
      }
      if (c.sv) continue;
      const L = [];
      for (const r of A.rows) {
        const v = c.v(r);
        if (v != null && v !== "–") {
          L.push([v, c.f ? c.f(r) : v]);
          if (L.length >= 400) break;
        }
      }
      c.t =
        L.length && L.every((x) => typeof x[0] === "number")
          ? L.some((x) => DATEW.test(x[1]))
            ? "day"
            : "num"
          : new Set(L.map((x) => x[0])).size <= Math.min(80, Math.max(12, L.length * 0.5))
            ? "cat"
            : "text";
    }
  }
  const colBy = (h) => A.cols.find((c) => c.h === h),
    fOf = (c) =>
      c.role === "kind"
        ? A.kinds.every((_, i) => S.kinds.has(i))
          ? null
          : { in: [...S.kinds].map((i) => A.kinds[i]?.[0]) }
        : c.role === "dep" && S.dep !== ""
          ? { in: [depName(+S.dep)] }
          : c.role === "area" && S.area
            ? { in: [S.area] }
            : S.cf?.[c.h] || null;
  function setF(c, f) {
    S.cf ||= {};
    if (f && f.in && !f.in.length) f = null;
    if (f && !f.in && f.min == null && f.max == null && !f.has) f = null;
    delete S.cf[c.h];
    if (c.role === "kind") S.kinds = new Set(f ? f.in.map((n) => A.kinds.findIndex((k) => k[0] === n)) : A.kinds.map((_, i) => i));
    else if (c.role === "dep") {
      S.dep = f && f.in.length === 1 ? String(DEP.findIndex((_, i) => depName(i) === f.in[0])) : "";
      if (S.dep === "-1") S.dep = "";
      if (f && S.dep === "") S.cf[c.h] = f;
    } else if (c.role === "area") {
      S.area = f && f.in.length === 1 ? f.in[0] : "";
      if (f && !S.area) S.cf[c.h] = f;
    } else if (f) S.cf[c.h] = f;
    shown = 60;
    $("rows").scrollTop = 0;
    apply();
  }
  const wordsOf = (c, r) => (c.multi ? c.vs(r) : [wordOf(c, r)]),
    wordOf = (c, r) => (c.role === "kind" ? A.kinds[r.kind][0] : String(c.v(r) ?? "–")),
    passes = (c, f, r) => {
      if (f.in) return wordsOf(c, r).some((w) => f.in.includes(w));
      const v = c.v(r);
      if (f.has)
        return String(v ?? "")
          .toLowerCase()
          .includes(f.has.toLowerCase());
      return typeof v === "number" && (f.min == null || v >= f.min) && (f.max == null || v <= f.max);
    };
  /* The rows the choices let through; `skip` leaves one column's own filter out, so that its menu can show what else there is */
  function through(r, skip) {
    return (
      (!A.ok || A.ok(r)) &&
      whoOk(r) &&
      fltOk(r) &&
      (!S.city || r.level !== "b" || r.fylke === S.city) &&
      (skip?.role === "kind" || S.kinds.has(r.kind)) &&
      (skip?.role === "dep" || S.dep === "" || r.dep === +S.dep) &&
      (skip?.role === "area" || !A.area || !S.area || r.area === S.area) &&
      Object.entries(S.cf || {}).every(([h, f]) => {
        const c = colBy(h);
        return !c || c === skip || passes(c, f, r);
      })
    );
  }
  const valW = (c, v) => (c.t === "day" ? say(v).replace(/^(\d+\. \S{3})\S*/, "$1") : nf(v, Math.abs(v) < 10 ? 1 : 0)),
    fWords = (c, f) =>
      f.in
        ? f.in.length > 2
          ? f.in.length + " valgt"
          : f.in.join(", ")
        : f.has
          ? "inneholder «" + f.has + "»"
          : f.min != null && f.max != null
            ? valW(c, f.min) + " til " + valW(c, f.max)
            : f.min > 0 && f.min < 1
              ? "har tall"
              : f.min != null
                ? "fra " + valW(c, f.min)
                : "til " + valW(c, f.max);
  function clearAll() {
    S.cf = {};
    S.kinds = new Set(A.kinds.map((_, i) => i));
    S.dep = S.area = S.q = S.only = "";
    CTX = ctx0();
    carry();
    if (store.flt) delete store.flt[navN()];
    if (A.dept) (store.flt ||= {}).Forvaltningen = { dep: [A.name] };
    navMark();
    S.focus = new Set();
    if (sel?.level) {
      sel = null;
      detail();
    }
    shown = 60;
    bar();
    apply();
    syncMany();
  }
  /* ---- above the table: search, what is filtered, columns and the file ---- */
  function bar() {
    roles();
    $("bar").replaceChildren(
      ...[
        A.sim
          ? null
          : el(
              "div",
              { class: "srch" },
              ico("find"),
              el("input", {
                id: "q",
                type: "search",
                "aria-label": "Søk i tabellen og bildet",
                placeholder: A.measures ? "Søk etter en kommune" : "Søk",
                value: S.q,
                oninput: (e) => {
                  S.q = e.target.value.trim();
                  shown = 60;
                  clearTimeout(bar.t);
                  bar.t = setTimeout(narrow, 150);
                },
              }),
            ),
        Object.values(can()).some(Boolean)
          ? el(
              "button",
              {
                type: "button",
                class: "btn tog",
                title: "Hvem og hvor: velg kommune, organ eller gruppe",
                id: "whob",
                "aria-haspopup": "dialog",
                popovertarget: "whop",
              },
              ico("aud", 16),
              el("span", { id: "whol" }, "Hvem og hvor"),
            )
          : null,
        A.sim || A.only || A.notime || !A.rows.some((r) => r.hits.length)
          ? null
          : el(
              "button",
              {
                type: "button",
                class: "btn tog",
                id: "lit",
                title: "Vis bare det som er endret i perioden",
                "aria-label": "Endret i perioden",
                onclick: () => {
                  S.only = S.only === "lit" ? "" : "lit";
                  narrow();
                },
              },
              ico("clock", 16),
              el("span", {}, "Endret i perioden"),
            ),
        el("div", { id: "aspb", role: "group", "aria-label": "Vis i tabellen" }),
        el("span", { class: "sp" }),
        el("span", { id: "cnt", role: "status" }),
        el(
          "button",
          {
            type: "button",
            class: "btn tog",
            id: "mine",
            hidden: "",
            onclick: () => {
              S.only = S.only === "checked" ? "" : "checked";
              narrow();
            },
          },
          ico("eye", 16),
          "Bare de valgte",
        ),
        el(
          "button",
          { type: "button", class: "btn ib", title: "Lagrede visninger", id: "vwb", popovertarget: "vwp" },
          ico("mark", 16),
          "Visninger",
        ),
        el("button", { type: "button", class: "btn ib", title: "Del det du ser", id: "shb", popovertarget: "shp" }, ico("link", 16), "Del"),
        el(
          "button",
          { type: "button", class: "btn ib", title: "Velg kolonner", id: "colb", popovertarget: "colp" },
          ico("plus", 16),
          "Kolonner",
        ),
        el(
          "button",
          { type: "button", class: "btn ib", title: "Last ned", id: "get", onclick: pack },
          ico("load", 16),
          el("span", { id: "getw" }),
        ),
        el("div", { id: "fl", role: "group", "aria-label": "Filtre som er på" }),
      ].filter(Boolean),
    );
    $("colb").onclick = () => (colAt = $("colb"));
    aspBar();
  }
  function pills() {
    const P2 = [];
    for (const c of A.cols) {
      const f = fOf(c);
      if (f && !(c.role === "kind" && (A.id === "min" || A.alt || A.dept || A.id === "tvillingen")))
        P2.push([c.h, fWords(c, f), () => setF(c, null), c]);
    }
    if ($("whol")) {
      $("whol").textContent = whoLab();
      $("whob").setAttribute("aria-pressed", whoN() > 0);
    }
    $("fl").replaceChildren(
      ...fltPills(),
      ...whoPills(),
      ...P2.map(([h, w, f, c]) =>
        el(
          "span",
          { class: "fp" },
          el("button", { type: "button", onclick: (e) => menu(c, e.currentTarget) }, el("b", {}, h + ": "), w),
          el("button", { type: "button", "aria-label": "Fjern filteret på " + h, onclick: f }, ico("x", 14)),
        ),
      ),
      ...(P2.length || ((A.id === "min" || A.alt) && S.kinds.size < A.kinds.length) || S.only === "lit" || whoN() || fltOn().length || S.q
        ? [el("button", { type: "button", class: "lnk2", onclick: clearAll }, "Nullstill")]
        : []),
    );
    $("lit")?.setAttribute("aria-pressed", S.only === "lit");
    $("mine").setAttribute("aria-pressed", S.only === "checked");
  }
  function count() {
    pills();
    $("mine").hidden = !checked.size && S.only !== "checked";
    const all = A.rows.reduce((n, r) => n + (!A.ok || A.ok(r) ? 1 : 0), 0);
    $("cnt").replaceChildren(
      ...(checked.size
        ? [
            el("b", {}, nf(checked.size) + " valgt"),
            el(
              "button",
              {
                type: "button",
                class: "lnk2",
                onclick: () => {
                  checked.clear();
                  if (S.only === "checked") S.only = "";
                  narrow();
                },
              },
              "Fjern valg",
            ),
          ]
        : [
            el("b", {}, nf(vis.length)),
            A.alt
              ? vis.length === 1
                ? " rad"
                : " rader"
              : vis.length < all
                ? " av " + nf(all) + " rader"
                : vis.length === 1
                  ? " rad"
                  : " rader",
          ]),
    );
    $("getw").textContent = checked.size ? "Last ned " + nf(checked.size) : "Last ned";
  }
  /* ---- the table itself ---- */
  const WD0 = { num: 128, day: 138, cat: 176, text: 270 },
    wOf = (c) => S.w?.[c.h] || c.wd || Math.max(c.role === "dep" ? 236 : WD0[c.t] || 170, Math.min(236, c.h.length * 7.9 + 78));
  function sortBy(i, d) {
    S.sort = i;
    S.desc = d;
    shown = 60;
    $("rows").scrollTop = 0;
    narrow();
  }
  function headCell(c, i) {
    const on = S.sort === i,
      n = c && (c.t === "num" || c.t === "day"),
      f = c && fOf(c),
      name = c ? c.h : "Navn",
      th = el(
        "th",
        {
          scope: "col",
          class: (n ? "num" : "") + (c ? "" : " nm") + (on ? " on" : "") + (f ? " fd" : ""),
          "aria-sort": on ? (S.desc ? "descending" : "ascending") : null,
          "data-h": c?.h,
        },
        el(
          "div",
          { class: "hd" },
          el(
            "button",
            {
              type: "button",
              class: "hs",
              title: (c?.tip ? c.tip + " " : "") + "Trykk for å sortere.",
              onclick: () => sortBy(i, on ? !S.desc : !!n),
            },
            el("span", {}, name),
            on ? ico(S.desc ? "down" : "up", 15) : el("i", {}, ico("sort", 15)),
          ),
          c
            ? el(
                "button",
                {
                  type: "button",
                  class: "hm",
                  "aria-label": "Filter og valg for " + name,
                  "aria-haspopup": "dialog",
                  onclick: (e) => menu(c, e.currentTarget),
                },
                ico("filter", 16),
              )
            : null,
        ),
        el("span", { class: "rz", "aria-hidden": "true", title: "Dra for å endre bredden. Dobbelttrykk for å stille tilbake." }),
      );
    {
      const z = th.querySelector(".rz");
      z.addEventListener("pointerdown", (e) => {
        e.preventDefault();
        e.stopPropagation();
        z.setPointerCapture(e.pointerId);
        const x = e.clientX,
          w = th.offsetWidth,
          key = c ? c.h : "Navn",
          m = (v) => {
            (S.w ||= {})[key] = clamp(w + v.clientX - x, c ? 72 : 130, 900);
            cols2();
          };
        $("rows").classList.add("rsz");
        z.addEventListener("pointermove", m);
        z.addEventListener(
          "pointerup",
          () => {
            z.removeEventListener("pointermove", m);
            $("rows").classList.remove("rsz");
            keep();
          },
          { once: true },
        );
      });
      z.addEventListener("dblclick", () => {
        delete S.w?.[c ? c.h : "Navn"];
        cols2();
        keep();
      });
      z.addEventListener("click", (e) => e.stopPropagation());
    }
    if (c) {
      const h = th.querySelector(".hd");
      h.draggable = true;
      h.addEventListener("dragstart", (e) => {
        e.dataTransfer.setData("text/plain", c.h);
        e.dataTransfer.effectAllowed = "move";
        th.classList.add("drg");
      });
      h.addEventListener("dragend", () => document.querySelectorAll("#rows th").forEach((t) => t.classList.remove("drg", "ovr")));
      th.addEventListener("dragover", (e) => {
        e.preventDefault();
        th.classList.add("ovr");
      });
      th.addEventListener("dragleave", () => th.classList.remove("ovr"));
      th.addEventListener("drop", (e) => {
        e.preventDefault();
        const from = A.cols.findIndex((x) => x.h === e.dataTransfer.getData("text/plain"));
        if (from >= 0 && from !== i) place2(from, shownCols().indexOf(i));
      });
    }
    return th;
  }
  function place2(i, to) {
    const L = shownCols().filter((x) => x !== i);
    L.splice(clamp(to, 0, L.length), 0, i);
    S.ord = L;
    table();
    keep();
  }
  function cols2() {
    const C3 = shownCols().map((i) => wOf(A.cols[i])),
      t = $("rows").querySelector("table");
    if (!t) return;
    t.querySelectorAll("col").forEach((e, k) => {
      if (k === 1) e.style.width = nameW() + "px";
      else if (k > 1 && k < C3.length + 2) e.style.width = C3[k - 2] + "px";
    });
    t.style.minWidth = C3.reduce((a, b) => a + b, 0) + 46 + nameW() + 92 + "px";
  }
  function cell(c, r, top) {
    const v = c.f ? c.f(r) : c.v(r),
      u = c.l && c.l(r);
    if (c.role === "kind") {
      const k = A.kinds[r.kind];
      return el(
        "td",
        {},
        el(
          "span",
          { class: "kd" + ["", "pg2", " coin"][signOf(r)].replace("pg2", " pg2"), style: "--c:var(--" + k[1] + ")" },
          c.v(r) ?? k[0],
        ),
      );
    }
    if (c.multi && v === "Vet ikke") return el("td", { class: "none" }, v);
    if (v == null || v === "–" || v === "") return el("td", { class: c.t === "num" || c.t === "day" ? "num none" : "none" }, "–");
    if (u) return el("td", {}, out(u, v));
    if (c.t === "day") return el("td", { class: "num" }, DATEW.test(v) ? v.replace(/^(\d+\. \S{3})\S*/, "$1") : v);
    if (c.t === "num") {
      const n = c.v(r);
      return el(
        "td",
        { class: "num" },
        c.ki && r.pay ? kib("KI har koblet denne loven til postene i statsbudsjettet. Koblingen er ikke kontrollert.") : null,
        typeof v === "number" ? nf(v) : v,
        top > 0 && typeof n === "number" && n > 0
          ? el("i", { class: "br", style: "--p:" + Math.max(1.5, (n / top) * 100).toFixed(1) + "%" })
          : null,
      );
    }
    return el("td", {}, el("span", { class: "cl", title: String(v).length > 46 ? v : null }, typeof v === "number" ? nf(v) : v));
  }
  function table() {
    if (playing && busy() && $("rows").querySelector("tbody tr") && table.id === A.id) {
      table.due = 1;
      return;
    }
    table.id = A.id;
    roles();
    const R = $("rows"),
      y = R.scrollTop,
      x = R.scrollLeft,
      I = shownCols(),
      sc = A.cols[S.sort],
      top = sc?.t === "num" ? Math.max(0, ...vis.slice(0, 4000).map((r) => sc.v(r) || 0)) : 0,
      all = vis.length && vis.every((r) => checked.has(r.id)),
      some = !all && vis.some((r) => checked.has(r.id)),
      kc = !I.some((i) => A.cols[i].role === "kind") && A.kinds.length > 1 && !A.measures;
    const tr = (r) => {
        const s2 = r.links?.[1] || r.links?.[0];
        return el(
          "tr",
          {
            class: (sel === r ? "on" : "") + (checked.has(r.id) ? " ck" : ""),
            "data-id": r.id,
            onclick: (e) => {
              if (!e.target.closest("button,a,input,label")) choose(r);
            },
            ondblclick: (e) => {
              if (!e.target.closest("a,input")) bigWin(r);
            },
          },
          el(
            "td",
            { class: "cb" },
            el(
              "label",
              {},
              el("input", {
                type: "checkbox",
                "aria-label": "Velg " + r.name,
                onchange: (e) => {
                  e.target.checked ? checked.add(r.id) : checked.delete(r.id);
                  e.target.closest("tr").classList.toggle("ck", e.target.checked);
                  head2();
                  count();
                  keep();
                  wake();
                },
              }),
            ),
          ),
          el(
            "td",
            { class: "nm" },
            el(
              "div",
              {},
              kc ? el("i", { class: "dt", style: "--c:var(--" + (A.kinds[r.kind]?.[1] || "mute") + ")" }) : null,
              el("button", { type: "button", class: "lnk", onclick: () => choose(r) }, r.ai && !A.mark ? kim() : "", r.name),
            ),
          ),
          I.map((i) => cell(A.cols[i], r, i === S.sort ? top : 0)),
          el("td", { class: "fil" }),
          el(
            "td",
            { class: "ac" },
            el(
              "div",
              {},
              el(
                "button",
                { type: "button", "aria-label": "Åpne " + r.name, title: "Se alt om denne", onclick: () => bigWin(r) },
                ico("open", 17),
              ),
              s2
                ? el(
                    "a",
                    {
                      href: s2,
                      target: "_blank",
                      rel: "noopener",
                      "aria-label": "Kilden til " + r.name,
                      title: srcName(s2) === "Kilden" ? "Åpne kilden" : "Åpne hos " + srcName(s2),
                    },
                    ico("out", 17),
                  )
                : null,
            ),
          ),
        );
      },
      body3 = el("tbody", {}, vis.slice(0, shown).map(tr));
    R.replaceChildren(
      el(
        "table",
        {},
        el(
          "colgroup",
          {},
          el("col", { style: "width:46px" }),
          el("col"),
          I.map(() => el("col")),
          el("col"),
          el("col", { style: "width:92px" }),
        ),
        el(
          "thead",
          {},
          el(
            "tr",
            {},
            el(
              "th",
              { class: "cb" },
              el(
                "label",
                {},
                el("input", {
                  type: "checkbox",
                  id: "call",
                  "aria-label": "Velg alle " + nf(vis.length) + " i utvalget",
                  onchange: (e) => {
                    vis.forEach((r) => (e.target.checked ? checked.add(r.id) : checked.delete(r.id)));
                    table();
                    keep();
                    wake();
                  },
                }),
              ),
            ),
            headCell(null, -1),
            I.map((i) => headCell(A.cols[i], i)),
            el("td", { class: "fil" }),
            el(
              "th",
              { class: "ac" },
              el(
                "button",
                {
                  type: "button",
                  id: "addc",
                  "aria-label": "Legg til eller fjern kolonner",
                  title: "Legg til eller fjern kolonner",
                  popovertarget: "colp",
                  onclick: () => (colAt = $("addc")),
                },
                ico("plus", 18),
              ),
            ),
          ),
        ),
        body3,
      ),
      ...(vis.length
        ? []
        : [
            el(
              "div",
              { class: "empty" },
              el("b", {}, "Ingen rader passer med filtrene"),
              el("button", { type: "button", class: "btn", onclick: clearAll }, "Nullstill"),
            ),
          ]),
    );
    body3.querySelectorAll("tr").forEach((t) => (t.querySelector("input").checked = checked.has(t.dataset.id)));
    head2(all, some);
    cols2();
    R.scrollTop = y;
    R.scrollLeft = x;
    R.onscroll = () => {
      R.classList.toggle("sx", R.scrollLeft > 4);
      if (shown < vis.length && R.scrollTop + R.clientHeight > R.scrollHeight - 500) {
        const L = vis.slice(shown, shown + 80);
        shown += 80;
        const N = L.map(tr);
        N.forEach((t, k) => (t.querySelector("input").checked = checked.has(L[k].id)));
        body3.append(...N);
      }
    };
    R.classList.toggle("sx", R.scrollLeft > 4);
    count();
  }
  function head2() {
    const all = vis.length > 0 && vis.every((r) => checked.has(r.id));
    $("call").checked = all;
    $("call").indeterminate = !all && vis.some((r) => checked.has(r.id));
  }
  /* ---- one column's menu: sort, filter, move, hide ---- */
  let colAt = null;
  const near2 = (p, b) => {
    const q = b.getBoundingClientRect(),
      h = p.offsetHeight,
      w = p.offsetWidth;
    p.style.left = clamp(q.right - w + 20, 8, Math.max(8, innerWidth - w - 8)) + "px";
    p.style.top =
      (innerHeight - q.bottom - 14 > h ? q.bottom + 6 : q.top - h - 6 > 8 ? q.top - h - 6 : Math.max(8, innerHeight - h - 8)) + "px";
  };
  function menu(c, at) {
    const p = $("cmenu"),
      i = A.cols.indexOf(c),
      n = c.t === "num" || c.t === "day",
      f = fOf(c),
      pool = A.rows.filter((r) => through(r, c)),
      L = shownCols(),
      k = L.indexOf(i),
      act3 = (w, ic, fn, off) =>
        el(
          "button",
          {
            type: "button",
            class: "mi",
            disabled: off ? "" : null,
            onclick: () => {
              p.hidePopover();
              fn();
            },
          },
          ico(ic, 17),
          w,
        );
    let F;
    if (c.t === "cat") {
      const m = new Map(c.role === "kind" ? A.kinds.map((x) => [x[0], 0]) : []);
      pool.forEach((r) => wordsOf(c, r).forEach((w) => m.set(w, (m.get(w) || 0) + 1)));
      let O = [...m].filter((o) => o[1]);
      if (c.role !== "kind")
        O.sort(
          (a, b) =>
            (a[0] === "–" || a[0] === "Vet ikke") - (b[0] === "–" || b[0] === "Vet ikke") || b[1] - a[1] || a[0].localeCompare(b[0], "nb"),
        );
      const on = new Set(f?.in || []),
        mx = Math.max(...O.map((o) => o[1]), 1),
        list = el("div", { class: "opts" }),
        draw3 = (q) => {
          const V = O.filter((o) => o[0].toLowerCase().includes(q));
          list.replaceChildren(
            ...V.map(([w, z]) =>
              el(
                "label",
                {},
                el("input", {
                  type: "checkbox",
                  checked: on.has(w) ? "" : null,
                  onchange: (e) => {
                    e.target.checked ? on.add(w) : on.delete(w);
                    setF(c, on.size === O.length || !on.size ? null : { in: [...on] });
                    all3.hidden = !on.size;
                  },
                }),
                c.role === "kind" ? el("i", { class: "dt", style: "--c:var(--" + A.kinds.find((x) => x[0] === w)[1] + ")" }) : null,
                el("span", {}, w === "–" ? "Ikke oppgitt" : w),
                el("small", {}, nf(z)),
                el("u", { style: "--p:" + (z / mx) * 100 + "%" }),
              ),
            ),
            ...(V.length ? [] : [el("p", { class: "soft" }, "Ingen treff.")]),
          );
        },
        all3 = el(
          "button",
          {
            type: "button",
            class: "lnk2",
            hidden: on.size ? null : "",
            onclick: () => {
              on.clear();
              setF(c, null);
              draw3("");
              all3.hidden = true;
            },
          },
          "Vis alle",
        );
      F = [
        el("div", { class: "mh" }, el("b", {}, "Vis bare"), all3),
        O.length > 8
          ? el("input", {
              type: "search",
              class: "f",
              "aria-label": "Finn i listen",
              placeholder: "Finn i listen",
              oninput: (e) => draw3(e.target.value.trim().toLowerCase()),
            })
          : null,
        list,
      ];
      draw3("");
    } else if (n) {
      const V = pool
          .map((r) => c.v(r))
          .filter((v) => typeof v === "number" && isFinite(v))
          .sort((a, b) => a - b),
        lo = V[0] ?? 0,
        hi = V.at(-1) ?? 1,
        day = c.t === "day",
        lg = !day && lo >= 0 && hi > 50 * (V[V.length >> 1] || 1),
        sc = (v) => (lg ? Math.log1p(v) : v),
        bins = Array(28).fill(0),
        at3 = (v) => clamp(Math.floor(((sc(v) - sc(lo)) / (sc(hi) - sc(lo) || 1)) * 28), 0, 27);
      V.forEach((v) => bins[at3(v)]++);
      const mx = Math.max(...bins, 1),
        svg = document.createElement("div");
      svg.className = "hg";
      const cur = { min: f?.min ?? null, max: f?.max ?? null },
        paint = () => {
          svg.replaceChildren(
            ...bins.map((b, j) =>
              el("i", {
                class: (cur.min == null || j >= at3(cur.min)) && (cur.max == null || j <= at3(cur.max)) ? "" : "off",
                style: "height:" + (b ? Math.max(4, Math.sqrt(b / mx) * 100) : 1) + "%",
              }),
            ),
          );
        };
      let to;
      const inp = (w, key) =>
        el(
          "label",
          {},
          w,
          el("input", {
            class: "f",
            type: day ? "date" : "number",
            step: day ? null : "any",
            value: cur[key] == null ? "" : day ? iso(cur[key]) : +cur[key].toFixed(3),
            placeholder: day ? null : String(+(key === "min" ? lo : hi).toFixed(1)),
            oninput: (e) => {
              const v = e.target.value;
              cur[key] = v === "" ? null : day ? num(v) : +v;
              paint();
              clearTimeout(to);
              to = setTimeout(() => setF(c, { ...cur }), 250);
            },
          }),
        );
      paint();
      const quick = day
        ? [
            ["Siste år", YA, TODAY],
            ["Siste 5 år", num("2021-12-29"), TODAY],
            ["Før 2000", null, num("1999-12-31")],
            ["Kommer", TODAY + 1, null],
          ]
        : V.length > 20
          ? [
              ["Øverste 10 %", V[Math.floor(V.length * 0.9)], null],
              ["Over midten", V[V.length >> 1], null],
              ["Under midten", null, V[V.length >> 1]],
            ]
          : [];
      F = [
        el(
          "div",
          { class: "mh" },
          el("b", {}, day ? "Fra og til" : "Mellom"),
          el(
            "button",
            {
              type: "button",
              class: "lnk2",
              onclick: () => {
                setF(c, null);
                menu(c, at);
              },
            },
            "Vis alle",
          ),
        ),
        svg,
        el("div", { class: "two" }, inp("Fra", "min"), inp("Til", "max")),
        quick.length
          ? el(
              "div",
              { class: "chips" },
              quick.map(([w, a, b]) =>
                el(
                  "button",
                  {
                    type: "button",
                    class: "chip",
                    onclick: () => {
                      setF(c, { min: a, max: b });
                      menu(c, at);
                    },
                  },
                  w,
                ),
              ),
            )
          : null,
      ];
    } else {
      let to;
      F = [
        el("div", { class: "mh" }, el("b", {}, "Inneholder")),
        el("input", {
          type: "search",
          class: "f",
          "aria-label": "Ord i " + c.h,
          placeholder: "Skriv et ord",
          value: f?.has || "",
          oninput: (e) => {
            clearTimeout(to);
            to = setTimeout(() => setF(c, { has: e.target.value.trim() }), 200);
          },
        }),
      ];
    }
    p.replaceChildren(
      ...[
        el("h3", {}, c.h),
        el(
          "div",
          { class: "ms" },
          el(
            "button",
            {
              type: "button",
              class: "mi",
              "aria-pressed": S.sort === i && !S.desc,
              onclick: () => {
                p.hidePopover();
                sortBy(i, false);
              },
            },
            ico("up", 17),
            n ? (c.t === "day" ? "Eldste først" : "Minste først") : "A til Å",
          ),
          el(
            "button",
            {
              type: "button",
              class: "mi",
              "aria-pressed": S.sort === i && S.desc,
              onclick: () => {
                p.hidePopover();
                sortBy(i, true);
              },
            },
            ico("down", 17),
            n ? (c.t === "day" ? "Nyeste først" : "Største først") : "Å til A",
          ),
        ),
        ...F,
        el(
          "div",
          { class: "ms ft" },
          act3("Flytt", "left", () => place2(i, k - 1), k <= 0),
          act3("Flytt", "right", () => place2(i, k + 1), k < 0 || k === L.length - 1),
          act3("Skjul", "x", () => {
            S.cols.delete(i);
            if (S.sort === i) S.sort = -1;
            narrow();
          }),
        ),
      ].filter(Boolean),
    );
    p.querySelectorAll(".ft .mi")[0].setAttribute("aria-label", "Flytt til venstre");
    p.querySelectorAll(".ft .mi")[1].setAttribute("aria-label", "Flytt til høyre");
    const again = $("rows").querySelector('th[data-h="' + CSS.escape(c.h) + '"] .hm');
    if (!at.isConnected) at = again || $("bar");
    if (!p.matches(":popover-open")) p.showPopover();
    near2(p, at);
  }
  /* ---- which columns to show, and in what order ---- */
  /* ---- The key questions. Each sets the whole work surface for one group of readers: the picture, the columns, the filter and the order. They come from our analysis of what each group must decide. ---- */
  const QS = {
    kommune: [
      {
        id: "omsorg",
        n: "Eldre og omsorg",
        t: "Hvordan gir vi omsorg når det blir flere eldre og færre til å hjelpe?",
        who: "Kommunalledelse",
        a: "Se hvor andelen over 80 år vokser mest, hvor mange som får hjelp i dag, hva det koster, og om kommunen har penger å gå på.",
        view: "Kart",
        m: "old",
        sort: "80+ i 2040",
        cols: [
          "80+ i 2026",
          "80+ i 2040",
          "20–66 år i 2040",
          "Folketall til 2040",
          "80+ med hjelp hjemme",
          "80+ på institusjon",
          "80+ som bor alene",
          "Leger per 10 000",
          "Eldre og omsorg, kr per innb.",
          "Institusjon, kr per døgn",
          "Sparepenger",
          "Fylke eller by",
        ],
        act: ["eldre", "okonomi"],
      },
      {
        id: "okonomi",
        n: "Økonomi",
        t: "Har kommunen råd til det den må gjøre?",
        who: "Kommunalledelse",
        a: "Kommunene med minst sparepenger står øverst i tabellen. Se dem sammen med gjeld, resultat, rammetilskudd og det de store tjenestene koster.",
        view: "Sammenlign",
        m: "free_reserve",
        sort: "Sparepenger",
        asc: 1,
        cols: [
          "Sparepenger",
          "Netto driftsresultat",
          "Netto lånegjeld",
          "Rammetilskudd fra staten 2027, kr per innb.",
          "Skole og SFO, kr per innb.",
          "Barnehage, kr per innb.",
          "Eldre og omsorg, kr per innb.",
          "Årsverk i administrasjon",
          "Folketall til 2040",
          "ROBEK",
          "Fylke eller by",
        ],
        act: ["okonomi", "admin"],
      },
      {
        id: "barn",
        n: "Barn og skole",
        t: "Får barna plass, hjelp og god nok skole?",
        who: "Kommunalpolitikk",
        a: "Barnehage, skole og barnevern side om side, med hvor mange barn det blir. Spør om det som skiller seg ut, før dere vedtar.",
        view: "Kart",
        m: "fh-low-income-children",
        sort: "Barn i lavinntektsfamilier",
        cols: [
          "0–19 år i 2026",
          "0–19 år i 2040",
          "Barn i lavinntektsfamilier",
          "Barn i barnehage",
          "Barn per ansatt i barnehage",
          "Grunnskolepoeng",
          "Elever per lærer",
          "Barn i SFO",
          "Fravær per elev",
          "Barnevern ferdig innen tre måneder",
          "Skole, kr per elev i alderen 6–15",
          "Fylke eller by",
        ],
      },
      {
        id: "regler",
        n: "Egne regler",
        t: "Hvilke regler har kommunen laget selv, og hvilke lover bygger de på?",
        who: "Juss og internkontroll",
        a: "Se hvor mange lokale forskrifter kommunen har etter hver lov, og hvor det kan mangle noe andre har.",
        view: "Kart",
        m: "local",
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
      },
      {
        id: "beredskap",
        n: "Vær og beredskap",
        t: "Er kommunen klar for flom, skred og mer nedbør?",
        who: "Kommunalledelse",
        a: "Kommunene med eldst risikoanalyse står øverst. Se den sammen med mer nedbør, havet som stiger, brannvern og ledningsnett.",
        view: "Kart",
        m: "ros",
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
      },
    ],
    tjenester: [
      {
        id: "levere",
        n: "Kommunens tjenester",
        t: "Hva må kommunen levere, og hva styrer det?",
        who: "Kommunalledelse",
        a: "Tabellen viser bare tjenester kommunen gir. De med flest regler bak seg står øverst, med loven, kostnaden og hvem som tar imot en klage.",
        view: "Område",
        kinds: ["Kommune", "Kommune og fylke"],
        sort: "Regler",
        cols: [
          "Område",
          "Regler",
          "Viktigste lov",
          "Regler sist endret",
          "Området koster",
          "Kommuner med skjema",
          "Hvem er den for",
          "Klage til",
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
        cols: ["Område", "Hvem er den for", "Hva den gir", "Hvem gir den", "Utfører", "Klage til", "Tilsyn", "Viktigste lov"],
        act: ["egenklage", "videre"],
      },
      {
        id: "nytt",
        n: "Nye regler",
        t: "Hvilke tjenester får nye regler 1. januar?",
        who: "Juss og internkontroll",
        a: "Bare tjenester der minst én regel endres 1. januar 2027. Sjekk tekst, skjema og rutiner for dem dere har ansvar for.",
        view: "Område",
        focus: ["nyttar"],
        span: ["2025-12-29", "2027-01-31"],
        sort: "Regler",
        cols: ["Område", "Hvem gir den", "Regler", "Regler sist endret", "Viktigste lov", "Kommuner med skjema", "Utfører", "Departement"],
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
        view: "Flater",
        kinds: ["Lov"],
        sort: "Forskrifter",
        cols: [
          "Forskrifter",
          "Veiledere",
          "Tjenester",
          "Skjemaer",
          "Største brukergruppe",
          "Brukere til 2040",
          "Kommuner som bruker den",
          "Mulige plikter for kommuner",
          "Kroner i 2027",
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
        a: "Lover og forskrifter der et program har funnet mulige plikter for kommuner. Listen er ikke komplett, og ingen har kontrollert den. Åpne regelen og les ordene.",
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
        a: "Lovene KI har koblet til poster i statsbudsjettet, med de største summene øverst.",
        view: "Flater",
        cf: { "Kroner i 2027": { min: 0.001 } },
        kinds: ["Lov"],
        sort: "Kroner i 2027",
        cols: [
          "Kroner i 2027",
          "Fra 2026",
          "Største brukergruppe",
          "Brukere til 2040",
          "Tjenester",
          "Forskrifter",
          "Endringer",
          "Departement",
        ],
      },
      {
        id: "gamle",
        n: "Kan forenkles",
        t: "Hvilke regler er gamle og kan ryddes bort?",
        who: "Statlig styring",
        a: "Forskrifter som ikke er endret på 30 år. De eldste står øverst. Spør departementet om de fortsatt trengs.",
        view: "Departement",
        focus: ["gamle"],
        span: ["2016-12-29", "2026-12-28"],
        sort: "Sist endret",
        asc: 1,
        cols: ["Sist endret", "Ord", "Tjenester", "Skjemaer", "Kommuner som bruker den", "Veiledere", "Departement"],
        act: ["gamle"],
      },
    ],
    lovendringer: [
      {
        id: "kommer",
        n: "Det som kommer",
        t: "Hva begynner å gjelde 1. januar?",
        who: "Juss og internkontroll",
        a: "Vedtatte endringer som begynner å gjelde 1. januar 2027. Finn dem som angår dere, og si fra i tide.",
        view: "Departement",
        focus: ["nyttar"],
        span: ["2026-12-28", "2027-03-01"],
        sort: "Dag",
        cols: ["Hva skjer", "Type", "Tjenester", "Skjemaer", "Største brukergruppe", "Kommuner som bruker den", "Departement", "Dag"],
        act: ["nyttar"],
      },
      {
        id: "ti",
        span: ["2016-12-29", "2026-12-28"],
        n: "Siste ti år",
        t: "Hvor ofte endres lovene, og hvem endrer dem?",
        who: "Stortingspolitikk",
        a: "Alle kjente endringer de siste ti årene, og om de kom fra Stortinget, et departement eller EU.",
        view: "Kalender",
        sort: "Dag",
        cols: ["Hva skjer", "Type", "Endringen kom fra", "Departement", "Tjenester", "Forskrifter", "Dag"],
      },
      {
        id: "eu",
        n: "EU som venter",
        t: "Hvilke EU-regler venter på Norge?",
        who: "Regelutvikling",
        a: "EU-regler fra 2024 til nå som ingen norsk regel viser til ennå. Noen kan være uten betydning for Norge.",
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
        a: "Skjemaene som samlet tar flest timer i året, står øverst. Se hvem som krever dem, og hvor ofte de sendes.",
        view: "Tid",
        sort: "Timer i året",
      },
      {
        id: "papir",
        n: "På papir",
        t: "Hvilke skjemaer kan bare sendes på papir?",
        who: "Skjemaforvaltning",
        a: "Bare skjemaene som ikke kan sendes på nett. Vurder om de kan forenkles, slås sammen eller tas bort.",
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
        a: "De 16 departementene med budsjettet for 2027. Velg ett for å se pengene, reglene og tjenestene det har ansvar for.",
        view: "Penger",
        sort: "Budsjett 2027",
        cols: [
          "Budsjett 2027",
          "Endring fra 2026",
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
        a: "Mulige plikter et program har funnet i lovene hvert departement eier, ved siden av pengene det sender til kommunene. Ikke kontrollert.",
        view: "Fordeling",
        w: [
          "Mulige plikter for kommuner",
          " mulige plikter",
          "Paragrafer der et program har funnet at en kommune skal gjøre noe. Ikke kontrollert.",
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
    open(A.id);
    $("rail").scrollTop = 0;
    keep();
  }
  function qRail() {
    const L = QS[A.id],
      b = $("qs");
    b.hidden = !L;
    if (!L) return;
    const now = qOf();
    $("ttl").textContent = now.t;
    $("abt").hidden = false;
    $("abt").replaceChildren(el("b", {}, now.who + ". "), now.a);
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
  /* ---- The themes of the table: services, laws, money and people can be chosen on every surface, as far as the data has them ---- */
  const ASP = ["Tjenester", "Lover", "Økonomi", "Demografi", "Annet"],
    ASPI = { Tjenester: "svc", Lover: "law", Økonomi: "in", Demografi: "guide", Annet: "mute" },
    GMAP = {
      Tjenester: [
        "Tjenester",
        "Skjemaer",
        "Utfører",
        "Klage til",
        "Tilsyn",
        "Område",
        "Hvem gir den",
        "Hva den gir",
        "Hvor den finnes",
        "Timer i året",
        "Innsendinger i året",
        "Minutter på nett",
        "Sendes inn",
        "Tjenesteområde",
      ],
      Lover: [
        "Forskrifter",
        "Lover",
        "Veiledere",
        "Regler",
        "Regler sist endret",
        "Regelendringer i perioden",
        "Endringer",
        "Venter",
        "Sist endret",
        "Ord",
        "Står under",
        "Bygger på",
        "Bygger på regelen",
        "Nummer",
        "Endret av",
        "Vedtatt i EU",
        "Hva skjer",
        "Endringen kom fra",
        "Dag",
        "Feil funnet av KI",
        "Slags feil",
        "Hva er galt",
        "Har ny tekst",
        "Ditt utkast",
      ],
      Økonomi: [
        "Kroner i 2027",
        "Fra 2026",
        "Endring fra 2026",
        "Budsjett 2027",
        "Egen drift, mill. kr",
        "Milliarder kroner",
        "Året før",
        "ROBEK",
        "Årsverk",
      ],
      Demografi: ["Innbyggere 2026", "80 år og eldre i 2040", "Hvem er den for", "Kommuner", "Kan angå kommuner"],
    };
  let KOM = null,
    KLINK = null;
  const aspOf = (c) => c.g || (c.g = ASP.find((a) => GMAP[a]?.includes(c.h)) || "Annet");
  function addAspects() {
    if (!KOM) return;
    const T = surf("tvillingen"),
      V = surf("tjenester"),
      docs = DATA.docs,
      has = (U2, h) => U2.cols.some((c) => c.h === h),
      num1 = (h, g, v, f, o = {}) => ({
        h,
        g,
        n: 1,
        off: 1,
        v,
        f: (r) => {
          const x = v(r);
          return x == null ? "–" : f ? f(x, r) : nf(x);
        },
        ...o,
      }),
      pc = (x) => (x >= 0 ? "+" : "−") + nf(Math.abs(x), 1) + " %";
    const users = new Map(),
      n0 = KOM.law.length;
    KOM.law.forEach((L) => L.forEach(([k]) => users.set(k, (users.get(k) || 0) + 1)));
    const use = (i) => KOM.use[i];
    const docCols = [
      num1(
        "Største brukergruppe",
        "Demografi",
        (r) => (r.i == null ? null : (use(r.i)?.[1] ?? null)),
        (x, r) => nf(x) + " " + use(r.i)[3],
        {
          wd: 150,
          tip: "Den største gruppen som bruker en tjeneste loven regulerer, i 2026. SSBs brukertall, og bare for elleve store tjenester. Samme person kan være talt flere ganger på sykehus. KI har koblet lovene til tjenestene.",
          star: 1,
        },
      ),
      num1(
        "Brukere til 2040",
        "Demografi",
        (r) => {
          const u = r.i != null && use(r.i);
          return u ? (u[2] / u[1] - 1) * 100 : null;
        },
        pc,
        {
          wd: 130,
          tip: "Endringen i den samme gruppen fram til 2040, hvis hver alder bruker tjenesten som i dag. SSBs framskriving.",
          star: 1,
        },
      ),
      num1("Mulige plikter for kommuner", "Lover", (r) => (r.i == null ? null : KOM.duty[r.i] || null), 0, {
        wd: 140,
        star: 1,
        tip: "Paragrafer der et program har funnet at en kommune skal gjøre noe. Ikke komplett, og ikke kontrollert av noen.",
      }),
      num1(
        "Kommuner som bruker den",
        "Demografi",
        (r) => (r.i == null ? null : users.get(r.i) || null),
        (x) => nf(x) + " av " + n0,
        { wd: 150, tip: "Kommuner med minst én lokal forskrift som bygger på loven eller forskriften.", star: 1 },
      ),
      num1(
        "Departementets budsjett",
        "Økonomi",
        (r) => (r.i != null && r.dep >= 0 && DATA.grant[r.dep]) || null,
        (x) => nf(x, x < 10 ? 1 : 0) + " mrd.",
        { wd: 150, tip: "Budsjettet for 2027 til departementet som har ansvaret." },
      ),
    ];
    for (const id of ["tvillingen", "lover"]) {
      const s = surf(id);
      docCols.forEach((c) => has(s, c.h) || s.cols.push({ ...c }));
    }
    for (const h of ["Kroner i 2027", "Fra 2026"])
      for (const id of ["tvillingen", "lover"])
        surf(id)
          .cols.filter((c) => c.h === h)
          .forEach((c) => (c.star = 1));
    for (const id of ["tvillingen", "lover"])
      surf(id).cols.forEach((c) => {
        if (["Tjenester", "Skjemaer", "Forskrifter", "Veiledere", "Ord", "Endringer", "Venter"].includes(c.h)) c.star = 1;
      });
    const share = [
        "Kroner i 2027",
        "Fra 2026",
        "Forskrifter",
        "Veiledere",
        "Tjenester",
        "Skjemaer",
        "Ord",
        "Venter",
        "Største brukergruppe",
        "Brukere til 2040",
        "Kommuner som bruker den",
        "Mulige plikter for kommuner",
        "Departementets budsjett",
      ]
        .map((h) => T.cols.find((c) => c.h === h))
        .filter(Boolean),
      via = (s, R) =>
        share.forEach((c) => {
          if (!has(s, c.h))
            s.cols.push({
              ...c,
              role: undefined,
              t: undefined,
              mo: undefined,
              ki: undefined,
              off: 1,
              v: (r) => {
                const d = R(r);
                return d ? c.v(d) : null;
              },
              f: (r) => {
                const d = R(r);
                return d ? (c.f ? c.f(d) : c.v(d) == null ? "–" : nf(c.v(d))) : "–";
              },
            });
        });
    for (const s of U) {
      if (["tvillingen", "lover", "kommune", "olje", "departement"].includes(s.id) || s.sim) continue;
      if (s.dept) via(s, (r) => (r.i != null ? r : null));
      else if (s.rows.some((r) => r.doc != null))
        via(s, (r) => (typeof r.doc === "number" ? T.rows[r.doc] : r.doc?.i != null ? r.doc : null));
    }
    /* services */
    const slug = new Map(DATA.services.map((q, i) => [V.rows[i], q[4]])),
      forms = new Map();
    KOM.form.forEach((F) => F.forEach((k) => forms.set(KOM.stid[k], (forms.get(KOM.stid[k]) || 0) + 1)));
    const cnt = (r, k) => r.base.filter((i) => docs[i][1] === k).length || null,
      big = (r) => r.base.filter((i) => docs[i][1] === 0).sort((a, b) => T.rows[b].size - T.rows[a].size)[0];
    V.cols.push(
      num1("Lover", "Lover", (r) => cnt(r, 0), 0, { star: 1 }),
      num1("Forskrifter", "Lover", (r) => cnt(r, 1), 0, { star: 1 }),
      {
        h: "Viktigste lov",
        g: "Lover",
        off: 1,
        star: 1,
        wd: 210,
        tip: "Den av lovene bak tjenesten som har flest regler under seg.",
        v: (r) => (big(r) == null ? "–" : docs[big(r)][0]),
      },
      num1(
        "Området koster",
        "Økonomi",
        (r) => KOM.cost[slug.get(r)]?.[1] ?? null,
        (x) => nf(x, x < 10 ? 1 : 0) + " mrd.",
        {
          star: 1,
          wd: 140,
          tip: "Kommunenes netto driftsutgifter i året til hele regnskapsområdet tjenesten hører til, ikke bare tjenesten. KI har koblet tjenesten til området.",
        },
      ),
      { h: "Regnskapsområde", g: "Økonomi", off: 1, star: 1, wd: 220, v: (r) => KOM.cost[slug.get(r)]?.[0] || "–" },
      num1(
        "Kommuner med skjema",
        "Demografi",
        (r) => forms.get(slug.get(r)) || null,
        (x) => nf(x) + " av " + KOM.form.filter((f) => f.length).length,
        {
          star: 1,
          wd: 150,
          tip:
            "Kommuner der vi har funnet et søknadsskjema for tjenesten. Vi har funnet skjemalisten til " +
            KOM.form.filter((f) => f.length).length +
            " kommuner.",
        },
      ),
    );
    V.cols.filter((c) => ["Hvem er den for", "Utfører", "Klage til", "Tilsyn", "Område"].includes(c.h)).forEach((c) => (c.star = 1));
    /* ministries */
    surf("departement").rows.forEach((r) => (r.svcs = V.rows.filter((q) => q.dep === r.m.d).length));
    const Dp = surf("departement"),
      qw = () => (A === Dp ? qOf()?.w : null),
      w0 = Dp.weight,
      u0 = Dp.unit,
      b0 = Dp.views[1][2];
    Dp.weight = (r) => {
      const w = qw();
      return w ? Dp.cols.find((c) => c.h === w[0]).v(r) || 0 : w0(r);
    };
    Object.defineProperty(Dp, "unit", { configurable: true, enumerable: true, get: () => qw()?.[1] || u0 });
    Object.defineProperty(Dp.views[1], 2, { configurable: true, enumerable: true, get: () => qw()?.[2] || b0 });
    surf("lover").tree = (r) =>
      A.id === "lover" && qOf()?.id === "penger" && r.pay
        ? [(r.pay[0][1] ? r.pay[0][0] : r.pay[1][0]) * 1e9, (r.pay[0][1] || r.pay[1][1]) * 1e9]
        : null;
    const ofD = (r, k) => docs.reduce((n, d) => n + (d[2] === r.m.d && d[1] === k ? 1 : 0), 0),
      memo = (f) => {
        const m = new Map();
        return (r) => {
          if (!m.has(r)) m.set(r, f(r));
          return m.get(r);
        };
      },
      euD = memo((r) => DATA.eu.filter((e) => e[4].some((i) => docs[i][2] === r.m.d)).length || null),
      top = memo((r) => {
        let b = null;
        for (const i in KOM.use) if (docs[i][2] === r.m.d && (!b || KOM.use[i][1] > b[1])) b = KOM.use[i];
        return b;
      }),
      gr = (r, k) => r.m.g.find((x) => x[0] === k)?.[2] / 1e9 || null,
      mrd = (x) => nf(x, x < 10 ? 1 : 0) + " mrd.";
    Dp.cols.find((c) => c.h === "Tjenester").off = 0;
    Dp.cols.push(
      num1(
        "Skjemaer",
        "Tjenester",
        memo((r) => ofD(r, 4) || null),
        0,
        { star: 1, off: 0 },
      ),
      num1(
        "Veiledere",
        "Lover",
        memo((r) => ofD(r, 2) || null),
        0,
        { star: 1, off: 0 },
      ),
      num1(
        "Ord i reglene",
        "Lover",
        memo((r) => docs.reduce((n, d, i) => n + (d[2] === r.m.d ? DATA.wc[i] || 0 : 0), 0)),
        0,
        { star: 1, wd: 120 },
      ),
      num1(
        "Mulige plikter for kommuner",
        "Lover",
        memo((r) => docs.reduce((n, d, i) => n + (d[2] === r.m.d ? KOM.duty[i] || 0 : 0), 0) || null),
        0,
        {
          star: 1,
          wd: 140,
          tip: "Paragrafer i lover og forskrifter departementet eier, der et program har funnet at en kommune skal gjøre noe. Ikke komplett, og ikke kontrollert.",
        },
      ),
      num1("EU-regler som venter", "Lover", euD, 0, { star: 1, off: 0, wd: 140 }),
      num1("Til kommunene", "Økonomi", (r) => gr(r, "transfers_to_kommuner"), mrd, { star: 1, off: 0, wd: 130 }),
      num1("Til folk, bedrifter og andre", "Økonomi", (r) => gr(r, "transfers_to_others"), mrd, { star: 1, wd: 150 }),
      num1(
        "Største brukergruppe",
        "Demografi",
        (r) => top(r)?.[1] ?? null,
        (x, r) => nf(x) + " " + top(r)[3],
        { star: 1, off: 0, wd: 170, tip: docCols[0].tip },
      ),
      num1("Brukere til 2040", "Demografi", (r) => (top(r) ? (top(r)[2] / top(r)[1] - 1) * 100 : null), pc, {
        star: 1,
        off: 0,
        wd: 130,
        tip: docCols[1].tip,
      }),
    );
    Dp.cols.forEach((c) => {
      if (["Tjenester", "Lover", "Forskrifter", "Budsjett 2027", "Endring fra 2026", "Årsverk"].includes(c.h)) c.star = 1;
    });
    /* kommuner */
    const Q = surf("kommune"),
      M = DATA.kom.m,
      at = new Map(DATA.kom.rows.map((r, i) => [r[0], i])),
      ix = (r) => (r.level === "k" ? at.get(r.code) : -1),
      kc = (h, g, v, f, o) => num1(h, g, (r) => (ix(r) < 0 ? null : (v(r, ix(r)) ?? null)), f, o),
      age = (r, y, k) => {
        const a = DATA.kom.age["k" + r.code]?.[y];
        return a ? (a[k] / add(a)) * 100 : null;
      },
      p1 = (x) => nf(x, 1) + " %",
      old = Object.fromEntries(Q.cols.map((c) => [c.h, c])),
      N = [],
      put3 = (c) => {
        if (N.some((x) => x.h === c.h)) c.h += " (tjeneste)";
        N.push(c);
      };
    put3(old["Tallet på kartet"]);
    N[0].tip = "Det du har valgt under «Hva vil du se»";
    N[0].wd = 130;
    put3({ ...old["Innbyggere 2026"], star: 1, wd: 120 });
    put3(kc("80+ i 2026", "Demografi", (r) => M.old[r.code]["2026"], p1, { wd: 118 }));
    put3({
      ...old["80 år og eldre i 2040"],
      h: "80+ i 2040",
      g: "Demografi",
      tip: "Andelen som er 80 år eller eldre. SSBs framskriving, hovedalternativet.",
      off: 0,
      star: 1,
      wd: 118,
    });
    put3(
      kc("Folketall til 2040", "Demografi", (r) => M.people[r.code]?.["2040"], pc, {
        star: 1,
        off: 0,
        wd: 118,
        tip: "Endringen fra 2026. SSBs framskriving, hovedalternativet.",
      }),
    );
    [
      ["0–19 år", 0],
      ["20–66 år", 1],
      ["67–79 år", 2],
    ].forEach(([w, k]) => [2026, 2040].forEach((y) => put3(kc(w + " i " + y, "Demografi", (r) => age(r, y, k), p1, { wd: 118 }))));
    const star = new Set([
        "sparepenger",
        "driftsresultat",
        "gjeld",
        "brukt-omsorg",
        "brukt-skole",
        "barnehagedekning",
        "sykehjem",
        "hjemmetjeneste",
        "leger",
        "grunnskolepoeng",
        "fodte",
        "nettoinnflytting",
        "enslige-eldre",
      ]),
      on = new Set(["sparepenger", "driftsresultat", "gjeld", "barnehagedekning", "sykehjem"]);
    KOM.fig.forEach(([id, s, l, t, g, u, dec, y, tab, ssb], k) =>
      put3(
        kc(
          s,
          g,
          (r, i) => KOM.v[k][i],
          (x) => nf(x, dec) + (u ? " " + u : ""),
          {
            off: on.has(id) ? 0 : 1,
            star: star.has(id),
            wd: 128,
            tip: l + ". " + y + ". " + (ssb ? "SSB, tabell " + tab : "Kilde: se detaljene") + ". Tema: " + t + ".",
          },
        ),
      ),
    );
    KS.meas
      .filter(
        (m) =>
          m.level === "k" && !["old", "people", "free_reserve", "net_operating_result", "net_loan_debt", "care", "local"].includes(m.id),
      )
      .forEach((m) => {
        const f = /^f\d/.test(m.id),
          L = (r) => {
            const o = M[m.id]?.[r.code];
            if (!o) return null;
            return o[Object.keys(o).sort().pop()];
          };
        put3(
          kc(
            f
              ? m.name.replace(/, kroner per innbygger$/, ": regnskap, kr per innb.")
              : m.name.replace("kroner per innbygger", "kr per innb."),
            f || ["rt", "rtsum", "grant", "adm"].includes(m.id) ? "Økonomi" : m.id.startsWith("fh-") ? "Demografi" : "Annet",
            L,
            (x) => (m.unit === "år" ? String(x) : nf(x, m.dec) + (m.unit ? " " + m.unit : "")),
            { star: m.id === "rt", wd: 140, tip: m.name + ". " + m.years.at(-1) + ". " + (m.note || "") + " Kilde: " + m.src[0] },
          ),
        );
      });
    const lawN = KOM.law.map((L) => new Map(L));
    put3(
      kc(
        "Lokale forskrifter",
        "Lover",
        (r) => {
          const o = M.local[r.code];
          return o ? o[Object.keys(o).sort().pop()] : null;
        },
        0,
        { star: 1, off: 0, wd: 118, tip: "Kunngjort i Norsk Lovtidend. Noen kan være avløst av nyere." },
      ),
    );
    put3(
      kc("Lover bak dem", "Lover", (r, i) => KOM.law[i].filter(([k]) => docs[k][1] === 0).length || null, 0, {
        star: 1,
        off: 0,
        wd: 110,
        tip: "Hvor mange ulike lover de lokale forskriftene bygger på. Listen står i detaljene.",
      }),
    );
    [...users]
      .sort((a, b) => b[1] - a[1])
      .forEach(([k, n], q) =>
        put3(
          kc("Etter " + docs[k][0].charAt(0).toLowerCase() + docs[k][0].slice(1), "Lover", (r, i) => lawN[i].get(k) || null, 0, {
            star: q < 3,
            wd: 136,
            tip: "Lokale forskrifter i kommunen som bygger på " + docs[k][0] + ". " + nf(n) + " av " + n0 + " kommuner har minst én.",
          }),
        ),
      );
    const F2 = KOM.form.map((f) => new Set(f)),
      P2 = KOM.page.map((f) => new Set(f)),
      nF = F2.filter((f) => f.size).length,
      nP = P2.filter((f) => f.size).length,
      byS = KOM.st
        .map((s, k) => [k, s, F2.reduce((n, f) => n + f.has(k), 0) + P2.reduce((n, f) => n + f.has(k), 0)])
        .sort((a, b) => b[2] - a[2]);
    put3(
      kc("Tjenester med skjema", "Tjenester", (r, i) => F2[i].size || null, 0, {
        star: 1,
        off: 0,
        wd: 118,
        tip: "Tjenester der vi har funnet kommunens søknadsskjema. «–» betyr at vi ikke har funnet skjemalisten.",
      }),
    );
    put3(
      kc("Tjenester på nettsiden", "Tjenester", (r, i) => P2[i].size || null, 0, {
        wd: 118,
        tip: "Vi har lest nettsidene til " + nP + " kommuner. KI har koblet sidene til tjenestene. Ikke kontrollert.",
      }),
    );
    byS.forEach(([k, s, n]) =>
      put3({
        h: s,
        g: "Tjenester",
        off: 1,
        wd: 150,
        sv: 1,
        t: "cat",
        tip: "Har kommunen et skjema eller en nettside for tjenesten? Funnet hos " + nf(n) + " kommuner. «–» betyr ikke funnet.",
        v: (r) => {
          const i = ix(r);
          return i < 0 ? "–" : P2[i].has(k) ? "Nettside" : F2[i].has(k) ? "Skjema" : "–";
        },
        l: (r) => {
          const i = ix(r);
          if (i < 0 || (!F2[i].has(k) && !P2[i].has(k))) return null;
          if (!KLINK) {
            KLINK = {};
            getF("kom-lenker.json")
              .then((d) => {
                KLINK = d;
                if (A === Q) table();
              })
              .catch(() => {});
          }
          return KLINK[r.code]?.[k] || null;
        },
      }),
    );
    put3({ ...old["Fylke eller by"], off: 0, wd: 150 });
    put3({ ...old.ROBEK, wd: 110, tip: "Statens register over kommuner i økonomisk ubalanse" });
    put3(old["Første året"]);
    put3(old.Kilde);
    Q.cols.splice(0, Q.cols.length, ...N);
    Q.sort = 0;
    Q.aspNote = {
      Tjenester:
        "Vi har lest nettsidene til " +
        nP +
        " kommuner og funnet skjemaene til " +
        nF +
        ". «–» betyr ikke funnet, ikke at tjenesten mangler. KI har koblet sidene til tjenestene.",
      Lover: "Lovene kommunens egne forskrifter bygger på. Lover som gjelder likt for alle kommuner, står under Lovverk.",
    };
    const L0 = Q.lists,
      sv = new Map([...slug].map(([r, q]) => [q, r]));
    Q.lists = (r) => {
      const i = ix(r);
      return i < 0
        ? L0(r)
        : [
            ["Lover bak de lokale forskriftene", KOM.law[i].filter(([k]) => docs[k][1] === 0).map(([k]) => T.rows[k])],
            [
              "Tjenester vi har funnet hos kommunen",
              [...new Set([...KOM.page[i], ...KOM.form[i]])].map((k) => sv.get(KOM.stid[k])).filter(Boolean),
            ],
            ...L0(r),
          ];
    };
  }
  /* One press shows or hides the most important columns of a theme */
  const aspCols = (a) => {
      const I = A.cols
          .map((c, i) => i)
          .filter((i) => (aspOf(A.cols[i]) === a && !A.cols[i].mo) || (aspOf(A.cols[i]) === a && A.cols[i].star)),
        s = I.filter((i) => A.cols[i].star);
      return s.length ? s : I.slice(0, 4);
    },
    aspOn = (a) => {
      const I = aspCols(a);
      return I.length > 0 && I.every((i) => S.cols.has(i));
    };
  function toggleAsp(a) {
    const I = aspCols(a),
      L = shownCols();
    if (aspOn(a)) {
      I.forEach((i) => S.cols.delete(i));
      S.ord = L.filter((i) => !I.includes(i));
      if (I.includes(S.sort)) S.sort = A.sort;
    } else {
      const add2 = I.filter((i) => !S.cols.has(i));
      add2.forEach((i) => S.cols.add(i));
      S.ord = [...add2, ...L];
    }
    narrow();
    keep();
    aspBar();
    if ($("colp").matches(":popover-open")) columns();
    $("rows").scrollLeft = 0;
  }
  const aspFade = () => {
    const b = $("aspb");
    b?.classList.toggle("ov", b.scrollLeft + b.clientWidth < b.scrollWidth - 4);
  };
  addEventListener("resize", () => requestAnimationFrame(aspFade));
  document.addEventListener(
    "scroll",
    (e) => {
      if (e.target.id === "aspb") aspFade();
    },
    true,
  );
  function aspBar() {
    const b = $("aspb");
    if (!b) return;
    requestAnimationFrame(() => {
      aspFade();
      requestAnimationFrame(aspFade);
    });
    if (A.id === "min") return minChips(b);
    if (A.id === "kommune") {
      if (places().length) return itemChips(b);
    }
    if (A.alt || A.dept || A.id === "tvillingen") return kindChips(b);
    if (rowsMode()) return altChips(b);
    b.className = "";
    b.replaceChildren(
      ...ASP.slice(2, 6)
        .filter((a) => aspCols(a).length)
        .map((a) =>
          el(
            "button",
            {
              type: "button",
              class: "chip",
              "aria-pressed": aspOn(a),
              style: "--c:var(--" + ASPI[a] + ")",
              title: (aspOn(a) ? "Skjul" : "Vis") + " det viktigste om " + a.toLowerCase(),
              onclick: () => toggleAsp(a),
            },
            a,
          ),
        ),
    );
  }
  /* ---- which columns to show, by theme, and in what order ---- */
  function columns() {
    roles();
    const L = shownCols(),
      C2 = A.cols,
      qI = qCols(qOf()),
      std = qI
        ? JSON.stringify(qI) === JSON.stringify(L)
        : JSON.stringify([...fresh().cols].sort()) === JSON.stringify([...S.cols].sort()) && !S.ord,
      rest = C2.map((_, i) => i).filter((i) => (!L.includes(i) && !C2[i].mo) || (!L.includes(i) && C2[i].star)),
      box = el("div", { class: "opts" }),
      T3 = { num: "tall", day: "dato", cat: "liste", text: "tekst" },
      st = (columns.st ||= {});
    if (st.A !== A.id) Object.assign(st, { A: A.id, tab: "", q: "", all: new Set() });
    const row = (i) => {
      const c = C2[i],
        on = S.cols.has(i),
        k = L.indexOf(i);
      return el(
        "div",
        { class: "co" + (on ? " on" : ""), draggable: on ? "true" : null, "data-i": i },
        el("span", { class: "gp", "aria-hidden": "true" }, on ? ico("grip", 16) : null),
        el(
          "label",
          { title: c.tip || null },
          el("input", {
            type: "checkbox",
            role: "switch",
            checked: on ? "" : null,
            onchange: (e) => {
              const y = $("colp").scrollTop;
              if (e.target.checked) {
                S.cols.add(i);
                S.ord = [...L, i];
              } else {
                S.cols.delete(i);
                if (S.ord) S.ord = S.ord.filter((x) => x !== i);
                if (S.sort === i) S.sort = -1;
              }
              narrow();
              keep();
              aspBar();
              columns();
              $("colp").scrollTop = y;
              $("colp")
                .querySelector('[data-i="' + i + '"] input')
                ?.focus({ preventScroll: true });
            },
          }),
          el("span", {}, c.h),
          el("small", {}, T3[c.t] || ""),
        ),
        on
          ? el(
              "span",
              { class: "mv" },
              el(
                "button",
                {
                  type: "button",
                  "aria-label": "Flytt " + c.h + " mot venstre",
                  disabled: k === 0 ? "" : null,
                  onclick: () => {
                    place2(i, k - 1);
                    columns();
                  },
                },
                ico("up", 15),
              ),
              el(
                "button",
                {
                  type: "button",
                  "aria-label": "Flytt " + c.h + " mot høyre",
                  disabled: k === L.length - 1 ? "" : null,
                  onclick: () => {
                    place2(i, k + 1);
                    columns();
                  },
                },
                ico("down", 15),
              ),
            )
          : null,
      );
    };
    const draw3 = () => {
      const q = st.q.toLowerCase(),
        hit = (i) => (C2[i].h + " " + (C2[i].tip || "")).toLowerCase().includes(q),
        out2 = [];
      if (!st.tab) {
        const s = L.filter((i) => !q || hit(i));
        if (s.length) out2.push(el("h3", {}, "Vises nå (" + s.length + ")"), ...s.map(row));
      }
      for (const a of ASP) {
        if (st.tab && st.tab !== a) continue;
        const I = (st.tab ? C2.map((_, i) => i).filter((i) => !C2[i].mo || C2[i].star) : rest)
          .filter((i) => aspOf(C2[i]) === a && (!q || hit(i)))
          .sort((x, y) =>
            st.tab
              ? S.cols.has(y) - S.cols.has(x) || (y in {} ? 0 : (C2[y].star ? 1 : 0) - (C2[x].star ? 1 : 0))
              : (C2[y].star ? 1 : 0) - (C2[x].star ? 1 : 0),
          );
        if (!I.length) continue;
        const lim = q || st.all.has(a) ? 300 : st.tab ? 40 : 6;
        out2.push(el("h3", { style: "--c:var(--" + ASPI[a] + ")" }, a + " (" + nf(I.length) + ")"));
        if (A.aspNote?.[a] && (st.tab || q)) out2.push(el("p", { class: "soft" }, A.aspNote[a]));
        out2.push(...I.slice(0, lim).map(row));
        if (I.length > lim)
          out2.push(
            el(
              "button",
              {
                type: "button",
                class: "lnk2 mo2",
                onclick: () => {
                  st.all.add(a);
                  draw3();
                },
              },
              "Vis alle " + nf(I.length),
            ),
          );
      }
      box.replaceChildren(...(out2.length ? out2 : [el("p", { class: "soft" }, "Ingen kolonne passer. Prøv et annet ord.")]));
    };
    const tabs = el(
      "div",
      { class: "chips", role: "group", "aria-label": "Tema" },
      ["", ...ASP]
        .filter((a) => !a || C2.some((c) => aspOf(c) === a))
        .map((a) =>
          el(
            "button",
            {
              type: "button",
              class: "chip",
              "aria-pressed": st.tab === a,
              onclick: () => {
                st.tab = a;
                columns();
                $("colp").scrollTop = 0;
              },
            },
            a || "Alle",
          ),
        ),
    );
    $("colp").replaceChildren(
      ...[
        el(
          "div",
          { class: "mh" },
          el("b", {}, "Velg hva tabellen viser"),
          std
            ? null
            : el(
                "button",
                {
                  type: "button",
                  class: "lnk2",
                  onclick: () => {
                    S.cols = new Set(qI || fresh().cols);
                    S.ord = qI || null;
                    S.w = {};
                    narrow();
                    aspBar();
                    columns();
                    keep();
                  },
                },
                "Tilbake til standard",
              ),
        ),
        can().org || can().place ? el("div", { id: "whoc" }, whoBox("c")) : null,
        tabs,
        el("input", {
          type: "search",
          class: "f",
          value: st.q,
          "aria-label": "Finn en kolonne",
          placeholder: A.id === "kommune" ? "F.eks. barnehage, alkoholloven eller gjeld" : "Finn en kolonne",
          oninput: (e) => {
            st.q = e.target.value.trim();
            draw3();
          },
        }),
        box,
      ].filter(Boolean),
    );
    draw3();
    let from = null;
    box.ondragstart = (e) => {
      from = +e.target.closest(".co")?.dataset.i;
    };
    box.ondragover = (e) => {
      e.preventDefault();
      const t = e.target.closest(".co.on");
      box.querySelectorAll(".ovr").forEach((x) => x.classList.remove("ovr"));
      t?.classList.add("ovr");
    };
    box.ondrop = (e) => {
      e.preventDefault();
      const t = e.target.closest(".co.on");
      if (from != null && t) {
        place2(from, shownCols().indexOf(+t.dataset.i));
        columns();
      }
    };
  }
  $("whop").addEventListener("toggle", (e) => {
    if (e.newState === "open") {
      whoFill();
      near2($("whop"), $("whob"));
    }
  });
  $("colp").addEventListener("beforetoggle", (e) => {
    if (e.newState === "open") columns();
  });
  $("colp").addEventListener("toggle", (e) => {
    if (e.newState === "open") near2($("colp"), colAt?.isConnected ? colAt : $("colb"));
  });
  /* ---- What to look at first: suggestions a model wrote. The page finds the rows and counts them; the reader ticks the ones to go on with, and they become the table's filter. ---- */
  const kim = () => {
      const n = "http://www.w3.org/2000/svg",
        v = document.createElementNS(n, "svg"),
        u = document.createElementNS(n, "use");
      v.setAttribute("class", "kim");
      v.setAttribute("aria-hidden", "true");
      u.setAttribute("href", "#kim");
      v.append(u);
      return v;
    },
    kib = (what, when = "28. desember 2026") =>
      el(
        "button",
        {
          type: "button",
          class: "kib",
          "aria-label": "Laget av KI. Les hva det betyr",
          title: "Laget av KI",
          onclick: (e) => {
            const p = $("kip"),
              b = e.currentTarget.getBoundingClientRect();
            (document.querySelector("dialog[open]") || document.body).append(p);
            p.replaceChildren(
              el("b", {}, "Laget av KI"),
              el("p", {}, what || "KI har lest dataene på siden. En hypotese er noe som kan være verdt å undersøke, ikke et svar."),
              el("p", {}, "Ingen har kontrollert det ennå. Du bestemmer."),
              el("p", { class: "soft" }, "Claude Opus 5.6, " + when + ". Tall, datoer og lenker kommer fra kildene."),
            );
            p.showPopover();
            const h = p.offsetHeight,
              w = p.offsetWidth;
            p.style.left = clamp(b.left, 8, Math.max(8, innerWidth - w - 8)) + "px";
            p.style.top = (b.bottom + h + 12 < innerHeight ? b.bottom + 6 : Math.max(8, b.top - h - 6)) + "px";
            p.focus();
          },
        },
        kim(),
      ),
    actOf = (a) => {
      if (a.idea) return [];
      if (!A.alt && A.id !== "min") return (a.found ||= A.rows.filter(a.rows));
      const k = JSON.stringify([flt(navN()), CTX]);
      if (a.fkey !== k) {
        a.fkey = k;
        a.found = A.rows.filter((r) => a.rows(r) && fltOk(r) && whoOk(r));
      }
      return a.found;
    },
    acts = () => {
      const L = A.actions.filter((a) => a.idea || actOf(a).length),
        f = qOf()?.act;
      return f ? [...L].sort((a, b) => (f.includes(b.id) ? 1 : 0) - (f.includes(a.id) ? 1 : 0)) : L;
    },
    focus = () => acts().filter((a) => S.focus.has(a.id));
  const F0 = (w, go) => {
    $("foc").hidden = false;
    $("foc").replaceChildren(el("span", {}, w), el("button", { type: "button", class: "btn", onclick: go }, "Vis alt igjen"));
  };
  const arrived = () => !playing && (S.t >= S.to || (A.id !== "tvillingen" && S.t === nowT())) && (!A.notime || !!A.clk);
  function next() {
    const on = arrived();
    if ($("app").classList.contains("arr") === on) return;
    $("app").classList.toggle("arr", on);
    act();
    if (false) {
      const R = $("rail"),
        a = $("act"),
        o = a.offsetTop + a.offsetHeight - R.offsetTop + 14 - R.clientHeight;
      R.scrollTo({ top: Math.max(0, Math.min(o, a.offsetTop - R.offsetTop - 8)), behavior: calm ? "auto" : "smooth" });
    }
  }
  function act() {
    const me = A.id === "kommune" ? lockR() : null,
      L = acts().filter((a) => !me || actOf(a).includes(me)),
      on = $("app").classList.contains("arr");
    $("hva").hidden = !on || !L.length;
    $("hvan").textContent = innerWidth < 761 ? "Hva nå?" : "Hva nå? " + L.length + " forslag fra KI";
    $("act").replaceChildren(
      el("div", { class: "aih" }, kib(), el("h2", {}, on ? "Hva nå? KI foreslår" : "KI-hypoteser")),
      ...(on ? [el("p", { class: "soft" }, "Dette tror KI er verdt å undersøke. Du bestemmer.")] : []),
      ...(me
        ? [
            el(
              "p",
              { class: "soft" },
              L.length
                ? me.name + " er blant disse kommunene:"
                : me.name + " er ikke blant kommunene KI har pekt på her. Se spørsmålene i hvert tema.",
            ),
          ]
        : []),
      el(
        "ol",
        {},
        L.map((a, i) =>
          el(
            "li",
            { class: S.focus.has(a.id) ? "on" : null },
            el("button", { type: "button", onclick: () => suggest(a) }, a.name(actOf(a))),
            on && i === 0 && (a.ask || a.read) ? el("p", { class: "nx" }, a.ask || a.read) : null,
          ),
        ),
      ),
      el(
        "button",
        { type: "button", class: "pri", onclick: () => suggest() },
        S.focus.size ? "Endre utvalget" : "Velg hva du vil følge opp",
      ),
    );
    const N = $("ain");
    N.hidden = !A.mark;
    if (A.mark) N.replaceChildren(kib(A.mark[1], A.mark[2]), el("span", {}, A.mark[0]));
    const PL = S.place && A.rows.some((r) => r.places) && KS.rows.find((r) => r.code === S.place);
    if (PL)
      F0(
        A.id === "losninger"
          ? "Du ser løsningene " + PL.name + " har oppgitt til KS."
          : "Du ser reglene " + PL.name + " må følge: de som kommunale tjenester bygger på, og de kommunen har egne forskrifter etter.",
        () => {
          lockTo("", 1);
          carry();
          if (sel?.level) ((sel = null), $("app").classList.add("nodet"), $("app").classList.remove("det"));
          detail();
          apply();
          act();
        },
      );
    const F = focus();
    if (PL) return;
    $("foc").hidden = !F.length;
    $("foc").replaceChildren(
      ...(F.length
        ? [
            el("span", {}, "Tabellen og bildet viser: ", el("b", {}, F.map((a) => a.name(actOf(a))).join(" + "))),
            el("button", { type: "button", class: "btn", onclick: () => follow([]) }, "Vis alt igjen"),
          ]
        : []),
    );
  }
  function suggest(one) {
    const go = el("button", { type: "button", class: "pri" }),
      picks = acts().map((a) => {
        const c = el("input", { type: "checkbox", id: "s-" + a.id, onchange: () => say2() });
        c.checked = S.focus.has(a.id) || (a === one && !a.idea);
        c.hidden = !!a.idea;
        return [a, c];
      }),
      chosen = () => picks.filter((p) => p[1].checked).map((p) => p[0]),
      say2 = () => {
        const n = new Set(chosen().flatMap(actOf)).size;
        go.textContent = n ? "Vis " + nf(n) + (n === 1 ? " rad" : " rader") + " i tabellen" : "Vis alt";
      };
    go.onclick = () => {
      $("dlg").close();
      follow(chosen());
    };
    say2();
    $("dlg").replaceChildren(
      el("div", { class: "aih" }, kib(), el("h2", {}, "KI-hypoteser")),
      el("p", { class: "soft" }, "Dette tror KI kan være verdt å undersøke. Kryss av for det du vil følge opp."),
      ...picks.map(([a, c]) => {
        const L = actOf(a);
        return el(
          "div",
          { class: "sug", id: "sug-" + a.id },
          a.idea ? el("span", {}) : c,
          el(
            "div",
            {},
            a.idea ? el("h3", { style: "margin-top:0" }, a.name(L)) : el("label", { for: "s-" + a.id }, a.name(L)),
            a.fact(L)
              ? el(
                  "dl",
                  {},
                  el("dt", {}, "Fakta"),
                  el("dd", {}, a.fact(L), " ", a.src ? out(a.src[1], a.src[0]) : el("span", { class: "soft" }, "Talt i dataene på siden.")),
                )
              : null,
            el(
              "div",
              { class: "aib in" },
              el(
                "div",
                { class: "aih" },
                kib(a.alts ? "KI har lest kildene og skrevet spørsmålet og alternativene." : null, a.when || undefined),
                el("h3", {}, "Hvorfor det betyr noe"),
              ),
              el("p", {}, a.read),
              a.alts
                ? [
                    el("h3", {}, "Alternativer"),
                    el(
                      "ul",
                      { class: "alts" },
                      a.alts.map(([t, f, g, c]) =>
                        el(
                          "li",
                          {},
                          el("b", {}, t),
                          el("span", { class: "soft" }, " (" + f.toLowerCase() + ")"),
                          el("div", {}, "For: " + g),
                          el("div", {}, "Mot: " + c),
                        ),
                      ),
                    ),
                  ]
                : null,
              a.ask ? [el("h3", {}, "Hva du kan gjøre"), el("p", {}, a.ask)] : null,
              a.go
                ? el(
                    "div",
                    { class: "acts" },
                    el(
                      "button",
                      {
                        type: "button",
                        class: "btn",
                        onclick: () => {
                          $("dlg").close();
                          a.go[1]();
                        },
                      },
                      a.go[0],
                    ),
                  )
                : null,
            ),
          ),
        );
      }),
      el("div", { class: "acts" }, go, el("button", { type: "button", class: "btn", onclick: () => $("dlg").close() }, "Lukk")),
    );
    (($("dlg").className = ""), $("dlg").showModal());
    if (one) $("sug-" + one.id).scrollIntoView({ block: "nearest" });
  }
  // The choices at left that would hide the rows are let go, and the period is made wide enough to hold them.
  function follow(list) {
    S.focus = new Set(list.map((a) => a.id));
    if (list.length) {
      S.kinds = new Set(A.kinds.map((_, i) => i));
      S.cf = {};
      S.dep = S.area = S.q = S.only = "";
      CTX = ctx0();
      carry();
      const sp = list.map((a) => a.span).filter(Boolean);
      if (list[0].m) {
        A.m = list[0].m;
        S.from = A.from;
        S.to = S.t = A.to;
        S.city = "";
        $("src").textContent = A.src;
      }
      if (sp.length) {
        S.from = Math.min(...sp.map((s) => s[0]));
        S.to = S.t = Math.max(...sp.map((s) => s[1]));
      }
      playing = false;
      S.tf = null;
    }
    rail();
    bar();
    shown = 60;
    apply();
  }
  /* ---- Details: the same for a dot and for a row ---- */
  function choose(r) {
    if ((A.id === "min" || A.alt) && innerWidth > 760) {
      if (sel === r && $("app").classList.contains("det")) {
        sel = null;
        osel = null;
        $("app").classList.add("nodet");
        $("app").classList.remove("det");
      } else {
        osel = null;
        sel = r;
        side(specOf(r));
        rowOnMap(r);
      }
      $("rows")
        .querySelectorAll("tbody tr")
        .forEach((t) => t.classList.toggle("on", !!sel && t.dataset.id === sel.id));
      $("desk")
        .querySelectorAll(".cd")
        .forEach((t) => t.classList.toggle("on", !!sel && t.dataset.r === sel.id));
      return;
    }
    if (A.id === "min" || A.alt) return bigWin(r);
    osel = null;
    if (!A.measures && (r.level || sel?.level)) {
      const same = sel === r;
      if (r.level) {
        lockTo(same || r.level !== "k" ? "" : r.code, 1);
        carry();
        whoFill();
        base = A.rows.filter((x) => through(x));
      }
      if (A.rows.some((x) => x.places)) narrow(true);
    }
    if (r.level && A.measures && !A.ok(r)) {
      S.city = "";
      setMeasure(r.level === "b" ? "b-old" : "old");
    }
    sel = sel === r ? null : r;
    if (A.views[S.view][1] === "draft") {
      delete $("lab").dataset.r;
      drawLab();
    }
    $("app").classList.toggle("nodet", !sel);
    $("app").classList.toggle("det", !!sel);
    detail();
    if (isFolk()) {
      layout();
      figures();
    }
    $("rows")
      .querySelectorAll("tbody tr")
      .forEach((t) => t.classList.toggle("on", !!sel && t.dataset.id === sel.id));
    if (far()) {
      if (!A.measures) layout();
      frameTo();
    }
    act();
    wake();
  }
  function body(r, whole) {
    return body2(r, whole, r.level === "o" ? OS : r.level ? KS : A, A);
  }
  function body2(r, whole, A, A1) {
    const money = r.a,
      H = [
        r.ai || r.side === "out"
          ? el(
              "div",
              { class: "aih" },
              kib(
                r.a
                  ? "KI har sortert postene i statsbudsjettet etter hvem pengene går til. Beløpene er statens egne."
                  : A.mark?.[1] || "KI har foreslått tjenesten ut fra lover og offentlige nettsider. Lovene og datoene er kildenes egne.",
                A.mark?.[2],
              ),
              el("h2", {}, r.name),
            )
          : el("h2", {}, r.name),
      ];
    if (money) {
      const k = A.riverAt(S.t);
      H.push(
        el("p", {}, r.what),
        el(
          "p",
          {},
          el("strong", {}, nf(r.a[k], 1) + " milliarder kroner i " + (2014 + k) + ". "),
          k ? "Året før var det " + nf(r.a[k - 1], 1) + "." : "",
        ),
        el("h3", {}, "År for år"),
        el(
          "ul",
          {},
          r.a
            .map((v, i) => el("li", {}, DATA.money.years[i] + ": " + nf(v, 1) + " mrd. kr"))
            .reverse()
            .slice(0, whole ? 20 : 3),
        ),
        moneyMore(r),
        el("div", { class: "acts" }, el("button", { type: "button", class: "pri", onclick: () => openWin(r) }, "Se alle poster og år")),
      );
      return H;
    }
    H.push(
      el(
        "ul",
        {},
        A.facts(r).map(([a, b]) => el("li", {}, el("span", { class: "soft" }, a + ": "), b)),
      ),
    );
    const why = A.actions.filter((a) => actOf(a).includes(r));
    if (why.length)
      H.push(
        el(
          "div",
          { class: "aib in" },
          el("div", { class: "aih" }, kib(), el("h3", {}, "Hvorfor se på denne")),
          el(
            "ul",
            {},
            why.map((a) => el("li", {}, a.ask)),
          ),
        ),
      );
    if (r.to)
      H.push(
        el(
          "div",
          { class: "acts" },
          el(
            "button",
            {
              type: "button",
              class: "pri",
              onclick: () => {
                location.hash = r.to;
              },
            },
            "Åpne departementet",
          ),
        ),
      );
    if (r.level === "k" && !whole)
      H.push(
        el(
          "div",
          { class: "acts" },
          el(
            "button",
            { type: "button", class: "pri", onclick: () => lockTo(store.lock === r.code ? "" : r.code) },
            ico("lock", 16),
            " ",
            store.lock === r.code ? "Lås opp" : "Jobb med " + r.name,
          ),
        ),
      );
    H.push(
      el(
        "div",
        { class: "acts" },
        whole || r.lever
          ? null
          : el(
              "button",
              { type: "button", class: "pri", onclick: () => openWin(r) },
              { law: "Les teksten", form: "Se hele skjemaet", formid: "Se hele skjemaet", sol: "Se løsningen", feil: "Se hele feilen" }[
                specOf(r).t
              ] || "Se alle detaljer",
            ),
        r.links[1]
          ? out(
              r.links[1],
              /lovdata/.test(r.links[1])
                ? "Åpne hos Lovdata"
                : /github/.test(r.links[1])
                  ? "GitHub"
                  : /ksdigital/.test(r.links[1])
                    ? "KS Digital"
                    : "Kilden",
            )
          : null,
        r.links[0]?.includes("ssb") ? out(r.links[0], "SSB") : null,
      ),
    );
    const h = r.hits.filter((d) => d >= S.from && d <= S.t);
    if (!A.yearly && !A.only && !r.level && !A.notime && !r.chap && A.id !== "stortinget")
      if (!r.still)
        H.push(
          el("h3", {}, "Endringer i perioden (" + h.length + ")"),
          h.length
            ? el(
                "ul",
                {},
                h
                  .slice(whole ? -200 : -4)
                  .reverse()
                  .map((d) => el("li", {}, say(d))),
              )
            : el("p", { class: "soft" }, "Ingen i perioden du har valgt."),
        );
    if (r.places && !r.sol) {
      const P2 = [...r.places].map(([k, [no, n]]) => [DATA.kom.rows[k], no, n]),
        nm = P2.filter((x) => x[1] != null),
        lo = P2.filter((x) => x[2]).sort((a, b) => b[2] - a[2]),
        how = nm.length > 12 ? nf(nm.length) + " kommuner" : nm.map((x) => x[0][1] + " (§ " + x[1] + ")").join(", ");
      H.push(
        el("h3", {}, "På kartet"),
        nm.length ? el("p", {}, "Teksten nevner " + how + ".") : null,
        lo.length
          ? el(
              "p",
              {},
              nf(lo.reduce((n, x) => n + x[2], 0)) +
                " lokale forskrifter i " +
                nf(lo.length) +
                " kommuner bygger på den. Flest i " +
                lo
                  .slice(0, 3)
                  .map((x) => x[0][1] + " (" + x[2] + ")")
                  .join(", ") +
                ".",
            )
          : null,
        far()
          ? null
          : el(
              "p",
              {},
              el(
                "button",
                {
                  type: "button",
                  class: "btn",
                  onclick: () => {
                    $("dlg").open && $("dlg").close();
                    S.view = A1.views.findIndex((v) => v[1] === "map");
                    S.gm = "own";
                    rail();
                    layout();
                    mark();
                  },
                },
                "Vis på kartet",
              ),
            ),
      );
    }
    for (const [w, L] of A.lists(r))
      if (L.length)
        H.push(
          el("h3", {}, w + " (" + nf(L.length) + ")"),
          el(
            "ul",
            {},
            L.slice(0, whole ? 100 : 5).map((x) =>
              el(
                "li",
                {},
                whole || !A1.rows.includes(x)
                  ? wbtn(x.name, specOf(x))
                  : el(
                      "button",
                      {
                        type: "button",
                        class: "lnk",
                        onclick: () => {
                          sel = null;
                          choose(x);
                        },
                      },
                      x.name,
                    ),
                A.only && x.changed != null && !sel.wait ? " " + say(x.changed) : "",
              ),
            ),
          ),
        );
    return H;
  }
  /* ---- The large window: everything about one thing, on tabs. Its files are fetched when it is opened, never before. ---- */
  let WD = null;
  const WF = {},
    WK = (k, d) => (d[1] ? "f" : "l") + d[4],
    getF = async (n) =>
      WF[n] ||
      (WF[n] = (async () => {
        const r = await fetch(n);
        if (!r.ok) throw Error(n);
        return r.json();
      })().catch((e) => {
        delete WF[n];
        throw e;
      }));
  let WMAP = null;
  const docOf = (k) => {
      if (!WMAP) {
        WMAP = new Map();
        DATA.docs.forEach((d, i) => {
          if (d[1] < 2) WMAP.set(WK(0, d), i);
        });
      }
      return WMAP.get(k);
    },
    docRow = (i) => U.find((u) => u.id === "tvillingen").rows[i],
    surf = (id) => U.find((u) => u.id === id);
  const lawFile = async (k) => {
    WD ||= await getF("win.json");
    const n = WD.shard[k];
    return n == null ? null : (await getF("t-" + n + ".json"))[k];
  };
  const ldUrl = (L, n) => "https://lovdata.no/dokument/" + L.d + (n && /^\d/.test(n) ? "/%C2%A7" + encodeURIComponent(String(n)) : ""),
    parN = (n) =>
      n == null
        ? ""
        : /^\d/.test(n)
          ? "§ " + String(n).replace(/(\d)([a-z])$/, "$1 $2")
          : /^kap/.test(n)
            ? "Punkt " + n.replace(/^kap/, "")
            : String(n),
    act2 = (h) => {
      const m = /^(lov|forskrift)\/(\d+)-(\d+)-(\d+)-(.+)$/.exec(h || "");
      return m
        ? (m[1] === "lov" ? "Lov " : "Forskrift ") + +m[4] + ". " + M[m[3] - 1] + " " + m[2] + (m[5] === "0" ? "" : " nr. " + m[5])
        : h || "";
    },
    ltUrl = (h) =>
      /^(lov|forskrift)\/(200[1-9]|20[1-9]\d)-/.test(h || "") && !["forskrift/2020-06-22-2122", "forskrift/2013-10-15-1214"].includes(h)
        ? "https://lovdata.no/dokument/LTI/" + h
        : null,
    dn = (s) => (/^\d{4}-\d\d-\d\d$/.test(s || "") ? say(num(s)) : s || "");
  const linesOf = (t) => (t || "").split("\n").filter(Boolean),
    marked = (t, q) => {
      const s = (q || "").trim(),
        i = s ? t.toLowerCase().indexOf(s.toLowerCase()) : -1;
      return i < 0 ? [t] : [t.slice(0, i), el("mark", {}, t.slice(i, i + s.length)), ...marked(t.slice(i + s.length), q)];
    };
  /* One section of a law: its words, its own link, and how it came to be. */
  function parBox(L, s, q, h = "h4") {
    return el(
      "section",
      { class: "par" + (s[5] ? " gone" : ""), "data-t": s[3] },
      el(
        h,
        {},
        [parN(s[0]), s[1]].filter(Boolean).join(" ") || "Uten nummer",
        s[5] ? el("span", { class: "tg" }, "Opphevet") : null,
        out(ldUrl(L, s[0]), "Lovdata"),
      ),
      ...linesOf(s[2]).map((t) => el("p", {}, marked(t, q))),
      s[7] ? el("p", { class: "soft" }, "Her er det et bilde eller en formel. Se den hos Lovdata.") : null,
      s[6].length
        ? el(
            "details",
            {},
            el("summary", {}, "Slik er den endret"),
            s[6].map((n) => el("p", { class: "soft" }, n)),
          )
        : null,
    );
  }
  /* A reference to a section: open it, and the words are there. */
  const LATE = new WeakMap();
  function refBox(ref, note, start, q) {
    const [k, n, ti, tl, nm, url] = ref,
      b = el("div", {}, el("p", { class: "soft" }, "Henter teksten …")),
      d = el(
        "details",
        { class: "ref" },
        el(
          "summary",
          {},
          el("b", {}, [nm, parN(n)].filter(Boolean).join(" ")),
          ti && !/^§/.test(ti) ? " " + ti : "",
          note ? el("span", { class: "soft" }, " " + note) : null,
        ),
        b,
      );
    if (!k) {
      b.replaceChildren(
        ...(q ? [el("blockquote", {}, q)] : []),
        url ? out(url, "Åpne kilden") : el("p", { class: "soft" }, "Vi har ikke teksten."),
      );
      return d;
    }
    let got = null;
    const load = () =>
      (got ||= (async () => {
        try {
          const L = await lawFile(k),
            s = L && (L.s.find((x) => x[3] === tl && tl) || L.s.find((x) => String(x[0]) === String(n)));
          if (!L) {
            b.replaceChildren(el("p", { class: "soft" }, "Teksten er ikke i dataene våre."));
            return;
          }
          b.replaceChildren(
            ...(s ? [parBox(L, s, q)] : n ? [el("p", { class: "soft" }, "Vi fant ikke paragrafen. Åpne hele teksten.")] : []),
            el(
              "div",
              { class: "acts" },
              el("button", { type: "button", class: "btn", onclick: () => openWin({ t: "law", k, at: s?.[3] }) }, "Les hele teksten her"),
              out(ldUrl(L, s ? s[0] : n), "Åpne hos Lovdata"),
            ),
          );
        } catch {
          got = null;
          b.replaceChildren(el("p", { class: "soft" }, "Teksten kom ikke fram. Lukk og åpne raden for å prøve igjen."));
        }
      })());
    d.addEventListener("toggle", () => d.open && load());
    LATE.set(d, load);
    if (start) {
      d.open = true;
      load();
    }
    return d;
  }
  const wbtn = (w, spec) => el("button", { type: "button", class: "lnk", onclick: () => openWin(spec) }, w),
    ulist = (L, f, max = 40) => {
      if (!L.length) return el("p", { class: "soft" }, "Ingen i dataene våre.");
      const u = el(
        "ul",
        { class: "wl" },
        L.slice(0, max).map((x) => el("li", {}, f(x))),
      );
      if (L.length <= max) return u;
      const d = el(
        "details",
        {},
        el("summary", {}, "Vis " + nf(L.length - max) + " til"),
        el(
          "ul",
          { class: "wl" },
          L.slice(max).map((x) => el("li", {}, f(x))),
        ),
      );
      return [u, d];
    },
    factList = (F) =>
      el(
        "dl",
        { class: "fx" },
        F.filter(([, b]) => b != null && b !== "").map(([a, b]) => el("div", {}, el("dt", {}, a), el("dd", {}, b))),
      );
  /* What a row is, in the window's own terms */
  const FI = {},
    pubN = (o) => (o && o === o.toUpperCase() ? o[0] + o.slice(1).toLowerCase() : o);
  function specOf(r) {
    if (r.spec) return r.spec;
    if (r.t && !r.name) return r;
    if (r.side && r.a) return { t: "money", r };
    if (r.i != null && r.id[0] === "d") {
      const d = DATA.docs[r.i];
      return d[1] < 2
        ? { t: "law", k: WK(0, d) }
        : d[1] === 3
          ? { t: "svcid", k: d[4].split(":")[1] }
          : d[1] === 4
            ? { t: "formid", k: d[4].split(":").pop() }
            : { t: "row", r };
    }
    if (r.doc != null && typeof r.doc === "number") {
      const d = DATA.docs[r.doc];
      return { t: "law", k: WK(0, d), tab: r.hits[0] > TODAY ? "kommer" : "historie", act: r.act };
    }
    if (r.giver !== undefined) return { t: "svc", k: +r.id.slice(1) };
    if (r.owner !== undefined && r.id[0] === "s") return { t: "form", k: +r.id.slice(1) };
    if (/^r?f\d+$/.test(r.id)) return { t: "feil", k: +r.id.replace(/\D/g, "") };
    if (r.ev) return { t: "bill", k: +r.id.slice(1) };
    if (r.sol) return { t: "sol", k: +r.id.slice(3) };
    if (/^l\d+$/.test(r.id) && r.prot !== undefined) return { t: "lab", r };
    return { t: "row", r };
  }
  /* Each kind gives: the row it belongs to, its surface, the word for its kind, the first link, and its tabs [id, name, count, nodes] */
  const WT2 = {
    async law(x) {
      const L = await lawFile(x.k),
        i = docOf(x.k),
        r = docRow(i),
        T = surf("tvillingen"),
        isLaw = x.k[0] === "l",
        ls = T.lists(r),
        V = surf("tjenester").rows.filter((s) => s.base.includes(i)),
        F = surf("feil").rows.filter((f) => f.doc === r),
        K = surf("skjemaer").rows.filter((_, k) => WD.forms[k].law.some((l) => l[0] === x.k)),
        box = el("div", { class: "law" }),
        q = el("input", { type: "search", class: "f", placeholder: "Søk i teksten", "aria-label": "Søk i teksten" }),
        n = el("span", { class: "soft", role: "status" }),
        chs = [...new Set(L.s.map((s) => s[4]).filter((c) => c != null))],
        jump =
          chs.length > 1
            ? el(
                "select",
                {
                  class: "f",
                  "aria-label": "Gå til kapittel",
                  onchange: (e) => {
                    q.value = "";
                    draw();
                    box.querySelector('[data-c="' + e.target.value + '"]')?.scrollIntoView({ block: "start" });
                  },
                },
                el("option", { value: "" }, "Gå til kapittel"),
                chs.map((c) => el("option", { value: c }, [L.c[c][0], L.c[c][1]].filter(Boolean).join(". "))),
              )
            : null;
      const draw = () => {
        const w = q.value.trim(),
          lw = w.toLowerCase(),
          H = [];
        let c = -1,
          m = 0;
        for (const s of L.s) {
          if (w && !(parN(s[0]) + " " + (s[1] || "") + " " + s[2]).toLowerCase().includes(lw)) continue;
          m++;
          if (s[4] !== c && s[4] != null) {
            c = s[4];
            H.push(el("h3", { "data-c": c }, [L.c[c][0], L.c[c][1]].filter(Boolean).join(". ")));
          }
          H.push(parBox(L, s, w));
        }
        box.replaceChildren(...H);
        n.textContent = w
          ? nf(m) + " av " + nf(L.s.length) + " paragrafer"
          : nf(L.s.length) + (L.s.length === 1 ? " paragraf" : " paragrafer");
      };
      let to;
      q.oninput = () => {
        clearTimeout(to);
        to = setTimeout(draw, 160);
      };
      draw();
      const what = {
          amended: "Endres",
          change: "Endres",
          new: "Ny",
          added: "Ny",
          repealed: "Oppheves",
          ends: "Slutter å gjelde",
          starts: "Begynner å gjelde",
        },
        com = L.k.map((c) =>
          el(
            "article",
            { class: "ev" },
            el("h3", {}, (c[0] ? dn(c[0]) : "Dagen er ikke fastsatt") + ": " + (c[2] || "Hele teksten")),
            el("p", {}, (what[c[1]] || "Endres") + ". ", el("span", { class: "soft" }, c[3] || "")),
            c[4].map(([sy, wo]) =>
              el(
                "div",
                { class: "new" },
                el("p", { class: "soft" }, sy),
                wo.map((p) => el("p", {}, p)),
              ),
            ),
            c[5] && ltUrl(c[5]) ? out(ltUrl(c[5]), c[6] || act2(c[5])) : null,
          ),
        );
      const hist = L.h.map((a) => {
        const o = L.o[a[1]],
          own = x.act && x.act.replace(":", "/") === a[1];
        return el(
          "article",
          { class: "ev" + (own ? " now" : "") },
          el("h3", {}, dn(a[0])),
          el("p", {}, a[2] || act2(a[1]), ltUrl(a[1]) ? [" ", out(ltUrl(a[1]), "Endringen hos Lovdata")] : null),
          a[3].length
            ? el(
                "p",
                {},
                "Endret " + (a[3].length === 1 ? "" : nf(a[3].length) + " paragrafer: "),
                a[3]
                  .slice(0, 24)
                  .flatMap((j, z) => [
                    z ? ", " : "",
                    el("button", { type: "button", class: "lnk", onclick: () => toPar(L.s[j][3]) }, parN(L.s[j][0]) || L.s[j][1]),
                  ]),
                a[3].length > 24 ? " og " + nf(a[3].length - 24) + " til." : "",
              )
            : a[4]
              ? el("p", { class: "soft" }, "Gjelder fra " + dn(a[4]) + ".")
              : null,
          o ? storting(o, L.p[a[1]]) : null,
        );
      });
      const first = L.o[(isLaw ? "lov/" : "forskrift/") + x.k.slice(1)],
        orig = first
          ? el(
              "article",
              { class: "ev" },
              el("h3", {}, dn(x.k.slice(1, 11)) + ": Vedtatt"),
              el("p", {}, first[0]),
              storting(first, L.p["lov/" + x.k.slice(1)]),
            )
          : el("article", { class: "ev" }, el("h3", {}, dn(x.k.slice(1, 11)) + ": Vedtatt"), el("p", {}, L.t));
      function storting(o, p) {
        return [
          el("p", { class: "soft" }, [o[3] ? "Foreslått av " + o[3] + "." : "", o[4] || ""].filter(Boolean).join(" ")),
          el(
            "p",
            { class: "wlinks" },
            o[1].map((z) =>
              el("span", {}, { proposal: "Forslaget: ", recommendation: "Komiteen: ", decision: "Vedtaket: " }[z[0]] || "", z[1]),
            ),
            o[2] ? out(o[2], "Vedtaket i Stortinget") : null,
            (p || []).filter((z) => z[1]).map((z) => out(z[1], z[0] || "Innstillingen")),
          ),
        ];
      }
      const toPar = (t) => {
        q.value = "";
        draw();
        tab("tekst");
        requestAnimationFrame(() => {
          const e = box.querySelector('[data-t="' + t + '"]');
          if (e) {
            e.scrollIntoView({ block: "start" });
            e.classList.add("hit");
            setTimeout(() => e.classList.remove("hit"), 2600);
          }
        });
      };
      return {
        r,
        A: T,
        type: isLaw ? "Lov" : "Forskrift",
        name: L.n || L.t,
        sub: L.n && L.n !== L.t ? L.t : null,
        src: [ldUrl(L), "Åpne hos Lovdata"],
        facts: [
          [
            "Gjelder fra",
            L.f
              ?.split(",")
              .map((s) => dn(s.trim()))
              .join(", ") || "Ikke oppgitt",
          ],
          ["Ansvarlig", L.m.join(", ") || "Ikke oppgitt"],
          ["Sist endret", r.changed == null ? "Ikke oppgitt" : say(r.changed)],
          ["Paragrafer", nf(L.s.length)],
          ["Står under den", nf(r.size) + " dokumenter"],
          ["Brukes i", nf(V.length) + " tjenester og " + nf(K.length) + " skjemaer"],
        ],
        go: [
          ["Se den i Tvillingen", "tvillingen", r],
          ["Se den i Lover og forskrifter", "lover", r],
          ["Endringer", "lovendringer", surf("lovendringer").rows.find((e) => e.doc === i)],
          F.length && ["Feil i regelen", "feil", F[0]],
          r.dep >= 0 && ["Departementet", "dep-" + slug(depName(r.dep))],
        ],
        at: x.at && (() => toPar(x.at)),
        raw: { lov: L },
        tabs: [
          ["tekst", "Teksten", L.s.length, [el("div", { class: "tools" }, q, jump, n), box]],
          [
            "historie",
            "Historien",
            L.h.length + 1,
            [
              el(
                "p",
                { class: "soft" },
                "Nyeste først. Endringene er lest fra notene under hver paragraf hos Lovdata. Gamle ordlyder er ikke i de åpne filene.",
              ),
              ...hist,
              orig,
            ],
          ],
          [
            "kommer",
            "Det som kommer",
            L.k.length,
            com.length
              ? [el("p", { class: "soft" }, "Endringer som er vedtatt, men ikke gjelder ennå."), ...com]
              : [el("p", { class: "soft" }, "Vi har ikke funnet vedtatte endringer som ennå ikke gjelder.")],
          ],
          [
            "henger",
            "Henger sammen med",
            ls[0][1].length + ls[1][1].length + L.r.length,
            [
              el("h3", {}, "Bygger på (" + nf(ls[0][1].length) + ")"),
              ulist(ls[0][1], (o) => rowLink(o)),
              el("h3", {}, "Står under (" + nf(ls[1][1].length) + ")"),
              ulist(ls[1][1], (o) => rowLink(o)),
              el("h3", {}, "Andre regler som viser hit (" + nf(L.r.filter((z) => docOf(z[0]) != null).length) + ")"),
              ulist(
                L.r.filter((z) => docOf(z[0]) != null),
                (z) => [
                  wbtn(DATA.docs[docOf(z[0])][0], { t: "law", k: z[0] }),
                  z[2].length
                    ? el(
                        "span",
                        { class: "soft" },
                        " til " +
                          z[2]
                            .slice(0, 6)
                            .map((j) => parN(L.s[j][0]))
                            .join(", ") +
                          (z[2].length > 6 ? " og flere" : ""),
                      )
                    : null,
                ],
              ),
            ],
          ],
          [
            "tjenester",
            "Tjenester og skjemaer",
            V.length + K.length,
            [
              el(
                "div",
                { class: "aih" },
                kib("KI har koblet tjenestene til lovene. Skjemaene oppgir selv hvilke lover de bygger på."),
                el("h3", {}, "Tjenester (" + nf(V.length) + ")"),
              ),
              ulist(V, (o) => rowLink(o)),
              el("h3", {}, "Skjemaer (" + nf(K.length) + ")"),
              ulist(K, (o) => rowLink(o)),
            ],
          ],
          lawRoles(L, x.k, V),
          F.length ? ["feil", "Feil KI har funnet", F.length, F.map((f) => faultCard(f))] : null,
          kommuneTab(r),
        ],
      };
    },
    async svcid(x) {
      WD ||= await getF("win.json");
      return WT2.svc({ k: WD.tj.findIndex((t) => t.id === x.k) });
    },
    async formid(x) {
      WD ||= await getF("win.json");
      return WT2.form({ k: WD.forms.findIndex((t) => t.id === x.k) });
    },
    async svc(x) {
      WD ||= await getF("win.json");
      const V = surf("tjenester"),
        r = V.rows[x.k],
        t = WD.tj[x.k],
        ro = { duty: "Plikt", right: "Rett", may: "Kan gis", procedure: "Slik skal saken behandles", fee: "Gebyr", control: "Kontroll" },
        sols = [
          t.demo ? { n: "Prototype: " + WD.demo[t.demo].t, s: { t: "sol", ref: "demo", v: t.demo } } : null,
          ...t.reg.map((g) => ({
            n: g[0],
            by: pubN(g[1]),
            s: g[3] != null ? { t: "sol", ref: "form", v: g[3], own: g[1], cat: g[2], n: g[0] } : null,
            u: g[2],
          })),
          ...t.sys.map((i) => ({ n: WD.sys[i].title, by: WD.sys[i].owner, s: { t: "sol", ref: "sys", v: i } })),
          ...(t.ks || []).map((i) => ({ n: WD.ks[i].t, by: "KS Digital", s: { t: "sol", ref: "ks", v: i } })),
        ].filter(Boolean),
        K = surf("skjemaer").rows.filter((_, k) =>
          t.law.some((b) => b[1] && WD.forms[k].law.some((l) => l[0] === b[0] && String(l[1]) === String(b[1]))),
        );
      const ap = t.app.map((a) =>
        el(
          "dl",
          { class: "fx wide" },
          [
            ["Hvem avgjør klagen", a[0]],
            ["Frist", a[1]],
            ["Hvor du sender den", a[2]],
          ]
            .filter((z) => z[1]?.[0])
            .map(([w, z]) =>
              el(
                "div",
                {},
                el("dt", {}, w),
                el(
                  "dd",
                  {},
                  z[0],
                  z[1].map((p) => refBox(p.slice(0, 6), null, 0, p[6])),
                ),
              ),
            ),
        ),
      );
      return {
        r,
        A: V,
        type: "Tjeneste, " + r.area,
        name: r.name,
        ai: V.mark,
        src: t.src[0]
          ? [t.src[0][1], /brreg/.test(t.src[0][1]) ? "Åpne hos Brønnøysund" : "Åpne tjenestens side"]
          : t.pg[0]
            ? [t.pg[0][2], "Se den hos " + t.pg[0][0]]
            : null,
        facts: [
          ["Gis av", t.st ? t.st[0] : V.kinds[r.kind][0]],
          ["Departement", t.st ? t.st[1] : depName(r.dep)],
          ["For", r.who],
          ["Gir", r.result || t.res],
          ["Regler bak", nf(t.law.length)],
          ["Kommuner med skjema", t.kom == null ? null : nf(t.kom)],
        ],
        go: [
          ["Se den blant tjenestene", "tjenester", r],
          r.dep >= 0 && ["Departementet", "dep-" + slug(depName(r.dep))],
          r.giver !== "stat" && ["Kommunene", "kommune"],
        ],
        raw: { tjeneste: t },
        tabs: [
          [
            "om",
            "Om tjenesten",
            0,
            [
              ...(t.txt.length
                ? t.txt.map((p) =>
                    el(
                      "div",
                      { class: "says" },
                      el("p", {}, p[0]),
                      el(
                        "p",
                        { class: "soft" },
                        p[1].length
                          ? "Slik står det i " + p[1].map((s) => s[4] + " " + parN(s[1])).join(", ")
                          : p[2]
                            ? out(p[2], "Kilden")
                            : null,
                      ),
                    ),
                  )
                : [el("p", {}, r.result || t.res || "Kildene beskriver ikke tjenesten nærmere.")]),
              el("h3", {}, "Hva loven sier"),
              ...t.law.map((b, i) => refBox(b.slice(0, 6), [ro[b[6]], b[7]].filter(Boolean).join(". "), i < 2)),
              t.law.length ? null : el("p", { class: "soft" }, "Vi har ikke funnet en regel tjenesten bygger på."),
            ],
          ],
          rolesTab(t, r),
          [
            "losning",
            "Løsninger",
            sols.length,
            [
              el(
                "p",
                { class: "soft" },
                sols.length
                  ? "Trykk på en løsning for å se den her."
                  : "Vi har ikke funnet noen ennå. Det betyr ikke at det ikke finnes noen.",
              ),
              sols.length
                ? ulist(sols, (o) => [o.s ? wbtn(o.n, o.s) : out(o.u, o.n), o.by ? el("span", { class: "soft" }, " " + o.by) : null])
                : null,
              el("h3", {}, "Let videre i katalogene"),
              ulist(SIX.cat, (c) => out(c[1], c[0])),
            ],
          ],
          [
            "skjema",
            "Skjemaer med samme regel",
            K.length,
            [
              el(
                "p",
                { class: "soft" },
                "Skjemaene bygger på minst én av de samme paragrafene. De kan gjelde noe annet enn denne tjenesten.",
              ),
              ulist(K, (o) => rowLink(o)),
            ],
          ],
          [
            "klage",
            "Klage",
            ap.length,
            ap.length
              ? [
                  el(
                    "div",
                    { class: "aih" },
                    kib("KI har lest klagereglene. Ordene fra loven er lovens egne.", "27. desember 2026"),
                    el("h3", {}, "Hvis du er uenig i vedtaket"),
                  ),
                  ...ap,
                ]
              : [el("p", { class: "soft" }, "Vi har ikke lest en egen klageregel for denne tjenesten.")],
          ],
          [
            "hvem",
            "Kommuner og kilder",
            t.pg.length + t.src.length,
            [
              t.pg.length ? el("h3", {}, "Slik beskriver kommunene den") : null,
              t.pg.length ? ulist(t.pg, (p) => [out(p[2], p[0]), el("span", { class: "soft" }, " " + p[1])]) : null,
              el("h3", {}, "Kilder"),
              ulist(t.src, (s) => out(s[1], s[0])),
            ],
          ],
        ],
      };
    },
    async form(x) {
      WD ||= await getF("win.json");
      const Z = surf("skjemaer"),
        r = Z.rows[x.k],
        f = WD.forms[x.k],
        dr = f.pv != null ? await drawn(f.pv) : null,
        bits = (h, L, w) =>
          L.length || w
            ? [
                el("h4", {}, h),
                ...L.map((a) => el("div", { class: "fld" }, el("b", {}, a), el("div", { class: "bx", "aria-hidden": "true" }, "…"))),
                w ? el("p", {}, w) : null,
              ]
            : [];
      return {
        r,
        A: Z,
        type: "Skjema" + (f.no ? " " + f.no : ""),
        name: r.name,
        ...formLinks(r, f, dr),
        facts: [
          ["Eier", r.owner],
          ["Timer i året", nf(r.hours)],
          ["Tid på nett", r.min == null ? null : nf(+r.min) + " minutter"],
          ["Tid på papir", f.mp == null ? null : nf(f.mp) + " minutter"],
          ["Innsendinger i året", r.subs == null ? null : nf(+r.subs)],
          ["På papir", r.paper == null ? null : nf(+r.paper) + " %"],
          ["Skal fylle det ut", f.units == null ? null : nf(f.units) + " virksomheter"],
          ["Språk", f.lang.join(", ")],
        ],
        go: [["Se det blant skjemaene", "skjemaer", r]],
        raw: { skjema: f, tegnet: dr },
        tabs: [
          [
            "skjema",
            "Hele skjemaet",
            dr ? dr.n : 0,
            dr
              ? formDraw(dr, r.owner)
              : [
                  el(
                    "p",
                    { class: "note2" },
                    el("b", {}, "Vår tegning, ikke etatens skjema. "),
                    "Eieren har ikke lagt ut spørsmålene åpent. Dette er det Oppgaveregisteret sier at skjemaet spør om.",
                  ),
                  el(
                    "div",
                    { class: "paper" },
                    el("h3", {}, r.name),
                    ...bits("Skjemaet spør om", f.ask, f.askw),
                    ...bits("Skal legges ved", f.att, f.attw),
                    f.ask.length || f.askw || f.att.length || f.attw ? null : el("p", {}, "Registeret oppgir ikke hva skjemaet spør om."),
                  ),
                ],
          ],
          [
            "bruk",
            "Hva det er til",
            0,
            [
              el("p", {}, r.why || "Ikke oppgitt."),
              f.who ? el("p", {}, f.who) : null,
              el("h3", {}, "Når det skal sendes"),
              ulist(f.occ, (o) => [
                el("b", {}, [o[0], o[1]].filter(Boolean).join(": ")),
                o[2] ? " " + o[2] : "",
                o[4] ? " " + nf(o[4]) + " ganger i året." : "",
                o[5].length ? " Frist: " + o[5].join(", ") : "",
              ]),
              f.org.length ? [el("h3", {}, "Hvem det gjelder"), el("p", {}, f.org.join(", "))] : null,
              f.ind.length ? el("p", {}, "Næringer: " + f.ind.join(", ")) : null,
            ],
          ],
          [
            "regler",
            "Reglene bak",
            f.law.length,
            [
              el("p", { class: "soft" }, "Skjemaet oppgir selv disse reglene i Oppgaveregisteret."),
              ...f.law.map((l, i) => refBox(l, null, i < 1)),
              f.law.length ? null : el("p", { class: "soft" }, "Vi fant ingen av reglene i dataene våre."),
            ],
          ],
          [
            "gjenbruk",
            "Henter fra andre",
            f.re.length,
            [el("p", { class: "soft" }, "Registre som skjemaet oppgir at det henter opplysninger fra."), ulist(f.re, (o) => o)],
          ],
        ],
      };
    },
    async feil(x) {
      WD ||= await getF("win.json");
      const Z = surf("feil"),
        r = Z.rows[x.k],
        e = WD.feil[x.k],
        k = r.doc ? WK(0, DATA.docs[r.doc.i]) : null,
        B = {
          text_shows: "Du kan se det i teksten selv",
          models_agree: "To KI-modeller har lest den hver for seg og er enige",
          source_says: "Kilden sier det selv",
        };
      let L = null,
        s = null;
      if (k)
        try {
          L = await lawFile(k);
          s = L.s.find((z) => z[3] === e[6]);
        } catch {}
      const url = r.links[1],
        hq = s && s[2].toLowerCase().includes(r.q.toLowerCase()) ? r.q : r.was || r.q;
      return {
        r,
        A: Z,
        type: "Feil: " + Z.kinds[r.kind][0],
        name: r.name,
        ai: Z.mark,
        src: [url, /lovdata/.test(url) ? "Åpne stedet hos Lovdata" : "Åpne kilden"],
        facts: [
          ["Ansvarlig", e[5].join(", ") || depName(r.dep)],
          ["Hvor alvorlig", ["", "Liten", "Merkbar", "Rydding"][r.w]],
          ["Hvordan vi vet det", B[e[10]]],
          ["Lest på nytt", e[4] ? "Ja, av en annen KI-modell" : "Nei"],
          ["Funnet", dn(e[8])],
          ["Sto fortsatt slik", dn(e[9])],
          ["Bygger på regelen", r.doc ? nf(r.doc.size) + " dokumenter" : null],
          ["Kan angå kommuner", e[12] ? "Ja" : null],
        ],
        go: [
          ["Se den blant feilene", "feil", r],
          r.b && ["Skriv om i Lovlab", "lovlab", surf("lovlab").rows.find((z) => z.id === "rf" + x.k)],
          r.doc && ["Regelen i Tvillingen", "tvillingen", r.doc],
        ],
        raw: {
          feil: {
            tittel: r.name,
            sitat: r.q,
            galt: r.wrong,
            betydning: r.why,
            forslag: r.fix,
            fra: r.was,
            til: r.b,
            kilde: url,
            detaljer: e,
          },
        },
        tabs: [
          [
            "feilen",
            "Feilen",
            0,
            [
              el(
                "div",
                { class: "cards" },
                el(
                  "section",
                  { class: "card" },
                  el("h3", {}, "Slik står det nå"),
                  s ? parBox(L, s, hq) : [el("blockquote", {}, r.q), out(url, "Åpne stedet")],
                ),
                el(
                  "section",
                  { class: "card aib" },
                  el("div", { class: "aih" }, kib(Z.mark[1], Z.mark[2]), el("h3", {}, "Hva er galt")),
                  el("p", {}, r.wrong),
                  el("h4", {}, "Hvorfor det betyr noe"),
                  el("p", {}, r.why),
                  el("h4", {}, "Forslag til retting"),
                  el("p", {}, r.fix),
                  r.b
                    ? el(
                        "div",
                        { class: "diff" },
                        el("p", {}, el("span", { class: "soft" }, "Nå: "), el("del", {}, r.was || r.q)),
                        el("p", {}, el("span", { class: "soft" }, "Nytt: "), el("ins", {}, r.b)),
                      )
                    : null,
                ),
              ),
              e[0].length ? el("h3", {}, "Det den ikke stemmer med (" + e[0].length + ")") : null,
              ...e[0].map((a) =>
                el(
                  "section",
                  { class: "card" },
                  el("h4", {}, a[0] + " " + (a[1] || "")),
                  el("blockquote", {}, a[2]),
                  el(
                    "div",
                    { class: "acts" },
                    a[4] ? wbtn("Les den her", { t: "law", k: a[4], at: a[5] }) : null,
                    a[3] ? out(a[3], /lovdata/.test(a[3]) ? "Åpne hos Lovdata" : "Åpne kilden") : null,
                  ),
                ),
              ),
              e[1] ? el("p", {}, e[1]) : null,
            ],
          ],
          [
            "tekst",
            "Tekst til endringen",
            e[2] ? 1 : 0,
            e[2]
              ? [
                  el(
                    "div",
                    { class: "aih" },
                    kib(
                      "KI har skrevet teksten slik en endringslov eller endringsforskrift skriver det. En jurist må lese den først.",
                      Z.mark[2],
                    ),
                    el("h3", {}, "Klar til å lime inn i et utkast"),
                  ),
                  el("blockquote", {}, e[2]),
                  e[3] ? el("p", {}, e[3]) : null,
                ]
              : [el("p", { class: "soft" }, "KI har ikke skrevet en ferdig endringstekst for denne."), e[3] ? el("p", {}, e[3]) : null],
          ],
          [
            "andre",
            "Andre feil i samme tekst",
            Z.rows.filter((z) => z.law === r.law && z !== r).length,
            Z.rows
              .filter((z) => z.law === r.law && z !== r)
              .slice(0, 60)
              .map(faultCard),
          ],
        ],
      };
    },
    async bill(x) {
      WD ||= await getF("win.json");
      const Z = surf("stortinget"),
        r = Z.rows[x.k],
        b = WD.bills[x.k];
      return {
        r,
        A: Z,
        type: "Lovforslag",
        name: r.name,
        src: [r.links[1], "Åpne saken i Stortinget"],
        facts: Z.facts(r)
          .slice(0, 2)
          .concat([
            ["Hvor det er", r.st],
            ["Det neste", r.next ? Z.cols[2].v(r) + ", " + say(r.next[1]) : "Ikke fastsatt"],
          ]),
        go: [["Se det blant forslagene", "stortinget", r]],
        raw: { forslag: { navn: r.name, nummer: r.ref, steg: r.ev, dokumenter: b[0], lover: b[1] } },
        tabs: [
          [
            "gang",
            "Gangen i saken",
            r.ev.length,
            [...r.ev]
              .reverse()
              .map((e) =>
                el(
                  "article",
                  { class: "ev" + (e[1] >= TODAY ? " now" : "") },
                  el("h3", {}, say(e[1])),
                  el("p", {}, Z.facts(r).find((z) => z[1] === say(e[1]))?.[0] || e[2]),
                ),
              ),
          ],
          ["dok", "Dokumentene", b[0].length, [ulist(b[0], (d) => out(d[1].replace(/^http:/, "https:"), d[0]))]],
          [
            "lover",
            "Loven den vil endre",
            b[1].length,
            [
              ...b[1].map((l) =>
                refBox(
                  [(l.document_id.startsWith("law:") ? "l" : "f") + l.document_id.split(":")[1], null, null, null, l.as_written],
                  null,
                  1,
                ),
              ),
              b[1].length ? null : el("p", { class: "soft" }, "Vi kjenner ikke igjen en lov i tittelen."),
            ],
          ],
          b[2].length
            ? [
                "kom",
                "Kommunene",
                b[2].length,
                [
                  el("p", {}, "Et program fant disse ordene i forslaget: " + b[2].join(", ") + "."),
                  el("p", { class: "soft" }, "Det betyr ikke at kommunen får en ny plikt."),
                ],
              ]
            : null,
        ],
      };
    },
    async sol(x) {
      WD ||= await getF("win.json");
      const Z = surf("losninger");
      if (x.ref === undefined) {
        const q = Z.rows[x.k].sol;
        x = { ...x, ...q };
      }
      const r = (Z && Z.rows.find((o) => o.sol.ref === x.ref && o.sol.v === x.v)) || null,
        T = WD.tj
          .map((t, i) => i)
          .filter((i) => {
            const t = WD.tj[i];
            return x.ref === "demo"
              ? t.demo === x.v
              : x.ref === "sys"
                ? t.sys.includes(x.v)
                : x.ref === "ks"
                  ? t.ks.includes(x.v)
                  : t.reg.some((g) => g[3] === x.v);
          }),
        svcs = [
          "tjeneste",
          "Tjenestene den er for",
          T.length,
          [
            el("div", { class: "aih" }, kib("KI har koblet løsningene til tjenestene."), el("h3", {}, "Tjenester")),
            ulist(T, (i) => rowLink(surf("tjenester").rows[i])),
          ],
        ],
        go = [r && ["Se den blant løsningene", "losninger", r], T.length && ["Tjenesten", "tjenester", surf("tjenester").rows[T[0]]]];
      if (x.ref === "demo") {
        const d = WD.demo[x.v],
          h = await getF("demo-" + x.v + ".json"),
          u = "https://forvaltningstvilling.no/demo/" + x.v + "/";
        return {
          r,
          A: Z,
          type: "Prototype",
          name: d.t,
          ai: ["", "KI har laget prototypen og sakene i den. Sakene er oppdiktet.", dn(d.on)],
          src: [u, "Åpne i eget vindu"],
          facts: [
            ["For", d.s],
            ["Rette svar i testen", nf(d.n.passed) + " av " + nf(d.n.of)],
            ["Prøvd", dn(d.n.on)],
          ],
          go,
          raw: { prototype: d },
          tabs: [
            [
              "prov",
              "Prøv den her",
              0,
              [
                el("p", { class: "note2" }, el("b", {}, "En prototype med oppdiktede saker. "), "Ikke bruk den i en ekte sak."),
                el("iframe", { class: "demo", title: d.t, srcdoc: h.h, sandbox: "allow-scripts allow-popups allow-forms allow-modals" }),
              ],
            ],
            [
              "mangler",
              "Det den ikke kan",
              d.g.length + d.q.length,
              [el("h3", {}, "Dette manglet i reglene"), ulist(d.g, (o) => o), el("h3", {}, "Dette må noen avgjøre"), ulist(d.q, (o) => o)],
            ],
            svcs,
          ],
        };
      }
      const kom =
          r && r.places
            ? [
                "kommuner",
                "Kommuner",
                r.places.size,
                [
                  el(
                    "p",
                    {},
                    "Oppgitt av " +
                      nf(r.places.size) +
                      " kommuner" +
                      (r.note ? ", for " + r.note : "") +
                      ". Kilden er KS Digitals oversikt fra august 2026. Der står hva kommunen har oppgitt for opplysninger fra Skatteetaten, ikke alle systemene den har.",
                  ),
                  out(SIX.cat[3][1], "Oversikten hos KS"),
                  ulist(
                    [...r.places.keys()].map((i) => DATA.kom.rows[i]).sort((a, b) => a[1].localeCompare(b[1], "nb")),
                    (o) => o[1],
                    60,
                  ),
                ],
              ]
            : null,
        inCat = [
          "kat",
          "Finn flere løsninger",
          0,
          [el("p", { class: "soft" }, "Her ligger katalogene vi har hentet fra."), ulist(SIX.cat, (c) => out(c[1], c[0]))],
        ];
      if (x.ref === "ks") {
        const s = WD.ks[x.v];
        return {
          r,
          A: Z,
          type: s.dev ? "Løsning fra KS, under utvikling" : "Løsning fra KS",
          name: s.t,
          src: [s.u, "Åpne hos KS Digital"],
          facts: [
            ["Eier", "KS Digital"],
            ["Status", s.dev ? "Under utvikling" : "KS Digital tilbyr den"],
            ["Lest", dn("2026-12-28")],
          ],
          go,
          raw: { ks: s },
          tabs: [
            [
              "om",
              "Hva den gjør",
              0,
              [
                el("p", {}, s.d),
                el("p", { class: "soft" }, "Slik beskriver KS Digital den på nettsiden sin."),
                out(s.u, "Les mer hos KS Digital"),
              ],
            ],
            svcs,
            inCat,
          ],
        };
      }
      if (x.ref === "sys") {
        const s = WD.sys[x.v],
          kd = {
            open_source: "Åpen kildekode",
            source_available: "Koden er offentlig, lisens ikke lest",
            shared_public: "Felles offentlig løsning",
            commercial: "Kommersiell løsning",
            planned: "Planlagt",
          };
        return {
          r,
          A: Z,
          type: "System",
          name: s.title,
          ai: ["", "KI har lest nettsiden til løsningen og skrevet beskrivelsen.", dn(s.checked_on)],
          src: [s.url, /github/.test(s.url) ? "Åpne på GitHub" : /\.xlsx/.test(s.url) ? "Åpne oversikten hos KS" : "Åpne løsningens side"],
          facts: [
            ["Eier", s.owner],
            ["Slags", kd[s.kind] || "Ikke oppgitt"],
            ["Lisens", s.licence],
            ["Land", s.country],
          ],
          go,
          raw: { system: s },
          tabs: [
            [
              "om",
              "Hva den gjør",
              0,
              [
                el("p", {}, s.does),
                s.note ? el("p", { class: "soft" }, s.note) : null,
                out(s.url, /github/.test(s.url) ? "Koden på GitHub" : "Kilden"),
              ],
            ],
            svcs,
            kom,
            inCat,
          ],
        };
      }
      const p = await drawn(x.v);
      return {
        r,
        A: Z,
        type: "Løsning, skjema på nett",
        name: x.n || p.t,
        src: [p.u, "Åpne det ekte skjemaet"],
        more: [x.cat && [x.cat, "Felles datakatalog"], [p.j, "Definisjonen"]],
        facts: [
          ["Eier", pubN(x.own) || (r && r.by)],
          ["Sider", nf(p.p.length)],
          ["Felt", nf(p.n)],
          ["Hentet", dn(p.on)],
        ],
        go,
        raw: { losning: p },
        tabs: [["skjema", "Hele skjemaet", p.n, formDraw(p, pubN(x.own))], svcs],
      };
    },
    async lab(x) {
      const r = x.r,
        Z = surf("lovlab"),
        k = r.doc ? WK(0, DATA.docs[r.doc.i]) : null,
        L = k ? await lawFile(k) : null,
        no = /§ ([\w-]+)/.exec(r.name)?.[1],
        s = L && L.s.find((z) => String(z[0]) === no);
      return {
        r,
        A: Z,
        type: "Lovlab",
        name: r.name,
        ai: Z.mark,
        src: L ? [ldUrl(L, no), "Åpne hos Lovdata"] : null,
        facts: [["Hva saken er", r.eff]],
        go: [["Skriv om i Lovlab", "lovlab", r], r.doc && ["Regelen i Tvillingen", "tvillingen", r.doc]],
        raw: { utkast: { navn: r.name, na: r.q, forslag: r.b, for: r.pro, mot: r.con } },
        tabs: [
          [
            "ut",
            "Nå og forslag",
            0,
            [
              el(
                "div",
                { class: "cards" },
                el("section", { class: "card" }, el("h3", {}, "Slik står det nå"), s ? parBox(L, s, r.q) : el("blockquote", {}, r.q)),
                el(
                  "section",
                  { class: "card aib" },
                  el("div", { class: "aih" }, kib(Z.mark[1], Z.mark[2]), el("h3", {}, r.b ? "Forslag" : "Kan stå som den er")),
                  r.b ? el("p", {}, r.b) : null,
                  r.pro ? el("p", {}, el("b", {}, "For: "), r.pro) : null,
                  r.con ? el("p", {}, el("b", {}, "Mot: "), r.con) : null,
                  r.prot ? el("p", {}, el("b", {}, "Verner: "), r.prot) : null,
                ),
              ),
            ],
          ],
        ],
      };
    },
    async row(x) {
      const r = x.r,
        Z = x.Z ? surf(x.Z) : r.level === "o" ? U.find((u) => u.id === "olje") || OS : r.level ? KS : A,
        whole = body2(r, 1, Z, A)
          .filter(Boolean)
          .filter((n) => n.tagName !== "H2" && !(n.classList?.contains("aih") && n.querySelector("h2")) && !n.classList?.contains("acts")),
        tabs = [["det", "Detaljer", 0, whole]];
      if (r.level === "k") {
        WD ||= await getF("win.json");
        let L = [];
        try {
          L = (await getF("lok-" + r.code.slice(0, 2) + ".json"))[r.code] || [];
        } catch {}
        const pg = WD.tj.flatMap((t, i) => t.pg.filter((p) => p[0] === r.name || r.name.startsWith(p[0] + " ")).map((p) => [i, ...p]));
        tabs.push(
          [
            "lokale",
            "Lokale forskrifter",
            L.length,
            [
              el("p", { class: "soft" }, "Nyeste først. Trykk for å lese dem hos Lovdata."),
              ulist(
                L,
                (l) => [
                  out("https://lovdata.no/dokument/" + l[2], l[0]),
                  el("span", { class: "soft" }, " " + dn(l[1])),
                  l[3].length
                    ? el(
                        "span",
                        { class: "soft" },
                        ". Bygger på ",
                        l[3].flatMap((b, z) => [
                          z ? ", " : "",
                          docOf(b[0]) != null ? wbtn(b[2] + " " + parN(b[1]), { t: "law", k: b[0] }) : b[2],
                        ]),
                      )
                    : null,
                ],
                60,
              ),
            ],
          ],
          [
            "tj",
            "Tjenester på kommunens side",
            pg.length,
            [ulist(pg, (p) => [out(p[3], p[2]), el("span", { class: "soft" }, " "), wbtn("Reglene bak", { t: "svc", k: p[0] })], 80)],
          ],
        );
      }
      const u = r.links?.[1] || r.links?.[0];
      return {
        r,
        A: Z,
        type: Z.kinds?.[r.kind]?.[0] || (r.level === "k" ? "Kommune" : Z.name),
        name: r.name,
        ai: r.ai ? Z.mark || ["", "KI har foreslått dette.", ""] : null,
        src: u ? [u, "Åpne hos " + (srcName(u) === "Kilden" ? "kilden" : srcName(u))] : null,
        facts: (r.a ? [] : Z.facts(r)).slice(0, 8),
        go: [r.to && ["Åpne departementet", r.to], r.level === "k" && ["Vis i Kommune", "kommune"]],
        raw: {
          rad: Object.fromEntries(
            Object.entries(r).filter(([, v]) => typeof v !== "object" || (Array.isArray(v) && typeof v[0] !== "object")),
          ),
        },
        tabs,
      };
    },
  };
  /* ---- Every press opens details, and nothing sends the reader away. Links out are always marked with an arrow. ---- */
  let BUDL = null;
  const getBud = async () => (BUDL ||= await getF("budsjett.json")),
    mkr = (n) => (n >= 1000 || n <= -1000 ? nf(n / 1000, 1) + " mrd. kr" : nf(n, n < 10 ? 1 : 0) + " mill. kr"),
    mch = (a, b) => (a ? " (" + sg((b / a - 1) * 100, 1) + " %)" : " (nytt)"),
    SSBM = (r) =>
      r.side === "in"
        ? [
            ["SSB, tabell 07107: større inntektsposter i statsregnskapet", "https://www.ssb.no/statbank/table/07107"],
            ["SSB, tabell 10486: statsregnskapet etter hovedpost", "https://www.ssb.no/statbank/table/10486"],
          ]
        : [
            ["SSB, tabell 14669: offentlige utgifter etter formål", "https://www.ssb.no/statbank/table/14669"],
            ["SSB, tabell 10487: statsbudsjettet etter hovedpost", "https://www.ssb.no/statbank/table/10487"],
          ];
  const chapRow = (c) => [
    el("span", {}, "Kapittel " + c[0] + ": " + c[1] + ". "),
    el("b", {}, mkr(c[3])),
    el(
      "span",
      { class: "soft" },
      c[2] ? " i 2027, " + mkr(c[2]) + " i 2026" + (c[3] ? " (" + sg((c[3] / c[2] - 1) * 100, 1) + " %)" : "") : " i 2027, nytt",
    ),
    " ",
    c[4] >= 0 ? out(BUDL.u[c[4]], "Vedtaket") : out("https://statsregnskapet.dfo.no/", "DFØ"),
  ];
  const moneySrc = (r) =>
    el(
      "ul",
      { class: "wl" },
      el(
        "li",
        {},
        out(
          BUDL?.u.length ? BUDL.u[(BUDL.g[r.id]?.[0] || []).find((c) => c[4] >= 0)?.[4] ?? 0] : "https://www.stortinget.no/",
          "Stortinget",
        ),
        el("span", { class: "soft" }, " Budsjettet for 2027, kapittel for kapittel"),
      ),
      el(
        "li",
        {},
        out("https://statsregnskapet.dfo.no/", "DFØ, statsregnskapet"),
        el("span", { class: "soft" }, " Regnskapet for 2014 til 2025 og budsjettet for 2026"),
      ),
      SSBM(r).map(([w, u]) =>
        el(
          "li",
          {},
          out(u, w),
          el("span", { class: "soft" }, " Til sammenligning. SSB deler inn på en annen måte, så summene blir ikke like."),
        ),
      ),
    );
  /* What the panel shows for one stream of money: the largest chapters, the laws behind, and where the figures are from */
  function moneyMore(r) {
    const box = el("div", {});
    const fill = () => {
      const g = BUDL.g[r.id];
      if (!g) return;
      box.replaceChildren(
        ...[
          el("h3", {}, "Hva pengene består av (" + nf(g[0].length) + (g[0].length === 1 ? " kapittel)" : " kapitler)")),
          ulist(g[0].slice(0, 6), chapRow),
          g[1].length ? el("h3", {}, "Lover bak pengene") : null,
          g[1].length
            ? ulist(g[1].slice(0, 5), ([i, n]) => [
                wbtn(DATA.docs[i][0], specOf(docRow(i))),
                el("span", { class: "soft" }, " " + mkr(n) + " i 2027"),
              ])
            : null,
          g[1].length ? el("p", { class: "soft" }, "KI har koblet lovene til postene. Ikke kontrollert.") : null,
          el("h3", {}, "Kilder"),
          moneySrc(r),
        ].filter(Boolean),
      );
    };
    if (BUDL) fill();
    else {
      box.append(el("p", { class: "soft", role: "status" }, "Henter postene …"));
      getBud()
        .then(fill)
        .catch(() =>
          box.replaceChildren(el("p", {}, "Postene kom ikke fram. "), out("https://statsregnskapet.dfo.no/", "Se tallene hos DFØ")),
        );
    }
    return box;
  }
  Object.assign(WT2, {
    async money(x) {
      await getBud();
      const r = x.r,
        T = surf("tvillingen"),
        g = BUDL.g[r.id] || [[], []],
        n = r.a.length - 1,
        y = DATA.money.years;
      return {
        r,
        A: T,
        type: r.side === "in" ? "Penger inn til staten" : "Penger ut fra staten",
        name: r.name,
        ai: r.side === "out" ? ["", "KI har sortert postene etter hvem pengene går til. Beløpene er statens egne.", ""] : null,
        src: g[0].find((c) => c[4] >= 0) ? [BUDL.u[g[0].find((c) => c[4] >= 0)[4]], "Åpne vedtaket hos Stortinget"] : null,
        more: [
          ["https://statsregnskapet.dfo.no/", "Statsregnskapet hos DFØ"],
          ...SSBM(r)
            .slice(0, 1)
            .map(([w, u]) => [u, "Sammenlign hos SSB"]),
        ],
        facts: [
          ["2027", nf(r.a[n], 1) + " mrd. kr"],
          ["2026", nf(r.a[n - 1], 1) + " mrd. kr"],
          ["Endring", sg((r.a[n] / r.a[n - 1] - 1) * 100, 1) + " %"],
          ["Siden " + y[0], sg((r.a[n] / r.a[0] - 1) * 100, 0) + " %"],
          ["Kapitler", nf(g[0].length)],
        ],
        raw: {
          rad: { navn: r.name, hva: r.what, aar: y, milliarder_kroner: r.a },
          kapitler: g[0].map((c) => ({
            kapittel: c[0],
            tittel: c[1],
            mill_kr_2026: c[2],
            mill_kr_2027: c[3],
            departement: c[6],
            kilde: c[4] >= 0 ? BUDL.u[c[4]] : "https://statsregnskapet.dfo.no/",
            poster: c[5].map((p) => ({ post: p[0], tittel: p[1], mill_kr_2026: p[2], mill_kr_2027: p[3] })),
          })),
        },
        tabs: [
          [
            "poster",
            "Kapitler og poster",
            g[0].length,
            [
              el("p", {}, r.what),
              el("p", { class: "soft" }, "De største først. Åpne et kapittel for å se postene. «Vedtaket» går til Stortingets egen side."),
              ...g[0].map((c) =>
                el(
                  "details",
                  { class: "bk" },
                  el(
                    "summary",
                    {},
                    el("span", {}, c[0] + " " + c[1]),
                    el("b", {}, mkr(c[3])),
                    el("span", { class: "soft" }, c[2] ? (c[3] ? sg((c[3] / c[2] - 1) * 100, 1) + " %" : "ikke i 2027") : "nytt"),
                  ),
                  el(
                    "ul",
                    { class: "wl" },
                    c[5].map((p) =>
                      el(
                        "li",
                        {},
                        "Post " + p[0] + ": " + p[1] + ". ",
                        el("b", {}, mkr(p[3])),
                        el("span", { class: "soft" }, " i 2027, " + mkr(p[2]) + " i 2026"),
                      ),
                    ),
                  ),
                  el(
                    "p",
                    { class: "soft" },
                    c[6] ? c[6] + ". " : "",
                    c[4] >= 0 ? out(BUDL.u[c[4]], "Vedtaket hos Stortinget") : out("https://statsregnskapet.dfo.no/", "Regnskapet hos DFØ"),
                  ),
                ),
              ),
            ],
          ],
          [
            "lover",
            "Lover bak pengene",
            g[1].length,
            [
              el(
                "div",
                { class: "aih" },
                kib("KI har koblet lovene til postene. Ikke kontrollert."),
                el("h3", {}, "Lover KI har koblet til postene"),
              ),
              ulist(g[1], ([i, k]) => [wbtn(DATA.docs[i][0], specOf(docRow(i))), el("span", { class: "soft" }, " " + mkr(k) + " i 2027")]),
            ],
          ],
          [
            "aar",
            "År for år",
            y.length,
            [
              el("p", { class: "soft" }, "Regnskap til og med 2025, vedtatt budsjett for 2026 og 2027. Ikke justert for prisstigning."),
              el(
                "ul",
                { class: "wl" },
                r.a
                  .map((v, i) =>
                    el(
                      "li",
                      {},
                      y[i] + ": ",
                      el("b", {}, nf(v, 1) + " mrd. kr"),
                      i && r.a[i - 1] ? el("span", { class: "soft" }, " " + sg((v / r.a[i - 1] - 1) * 100, 1) + " %") : null,
                    ),
                  )
                  .reverse(),
              ),
            ],
          ],
          ["kilder", "Kilder", 0, [moneySrc(r)]],
        ],
      };
    },
    async wait(x) {
      const E = surf("lovendringer"),
        isE = x.k === "EU",
        T = surf("tvillingen"),
        W3 = isE
          ? E.rows.filter((r) => r.wait && r.kind === 2).sort((a, b) => b.adopted - a.adopted)
          : E.rows.filter((r) => r.wait && r.kind === 3),
        C3 = isE ? [] : DATA.coming.filter((c) => DATA.docs[c[1]][1] === 0 && (c[0] == null || c[0] > TODAY)),
        dated = C3.filter((c) => c[0] != null).sort((a, b) => a[0] - b[0]),
        und = C3.filter((c) => c[0] == null),
        law = (c) => [
          wbtn(DATA.docs[c[1]][0], { t: "law", k: WK(0, DATA.docs[c[1]]), tab: "kommer" }),
          el("span", { class: "soft" }, c[0] != null ? " fra " + say(c[0]) : " ikke bestemt når"),
        ],
        Y = Object.entries(DATA.euin)
          .map(([y, n]) => [+y, n])
          .sort((a, b) => b[0] - a[0]),
        sumY = Y.reduce((n, y) => n + y[1], 0);
      return {
        r: null,
        A: E,
        type: isE ? "Regler fra EU" : "Lover fra Stortinget",
        name: isE ? "EU-regler som venter, og de som er i bruk" : "Det Stortinget har vedtatt eller fått, og som ikke gjelder ennå",
        src: isE
          ? ["https://eur-lex.europa.eu/", "Åpne EUR-Lex"]
          : ["https://www.stortinget.no/no/Saker-og-publikasjoner/", "Åpne hos Stortinget"],
        facts: isE
          ? [
              ["Venter", nf(W3.length)],
              ["Behandlet i EØS-komiteen", nf(DATA.euj) + " av dem"],
              ["I bruk", nf(sumY) + " i alt"],
            ]
          : [
              ["Med dato", nf(dated.length)],
              ["Uten dato", nf(und.length)],
              ["Forslag", nf(W3.length)],
            ],
        go: [["Vis alle i Lovverk", "lovendringer"]],
        raw: {
          venter: isE
            ? W3.map((r) => ({
                navn: r.name,
                vedtatt: iso(r.adopted),
                kilde: r.links[1],
                norske_regler: (r.base || []).map((i) => DATA.docs[i][0]),
              }))
            : C3.map((c) => ({ lov: DATA.docs[c[1]][0], gjelder_fra: c[0] != null ? iso(c[0]) : null, endringslov: c[2] })),
        },
        tabs: isE
          ? [
              [
                "venter",
                "Venter",
                W3.length,
                [
                  el(
                    "p",
                    { class: "soft" },
                    "Vedtatt i EU fra 2024 til nå. Ingen norsk lov eller forskrift viser til dem ennå. Noen kan være uten betydning for Norge. Nyeste først.",
                  ),
                  ulist(
                    W3,
                    (r) => [
                      out(r.links[1], r.name),
                      el("span", { class: "soft" }, " Vedtatt " + say(r.adopted) + "."),
                      r.base?.length
                        ? el(
                            "span",
                            { class: "soft" },
                            " Berører ",
                            r.base.slice(0, 3).flatMap((i, z) => [z ? ", " : "", wbtn(DATA.docs[i][0], specOf(docRow(i)))]),
                          )
                        : null,
                    ],
                    40,
                  ),
                ],
              ],
              [
                "bruk",
                "I bruk",
                sumY,
                [
                  el(
                    "p",
                    { class: "soft" },
                    "EU-regler en norsk lov eller forskrift viser til, etter året de er fra. Når du spiller av, flyr de inn fra ringen det året, til regelen som viser til dem. Dagen i året er ikke kjent. At en regel er nevnt, beviser ikke at den er gjennomført.",
                  ),
                  el(
                    "ul",
                    { class: "wl" },
                    Y.slice(0, 30).map(([y, n]) => el("li", {}, y + ": ", el("b", {}, nf(n)))),
                  ),
                ],
              ],
            ]
          : [
              ["dato", "Begynner å gjelde", dated.length, [ulist(dated, law, 60)]],
              [
                "uten",
                "Vedtatt uten dato",
                und.length,
                [
                  el("p", { class: "soft" }, "Vedtatt, men det er ikke bestemt når alt eller en del begynner å gjelde."),
                  ulist(und, law, 60),
                ],
              ],
              [
                "forslag",
                "Forslag",
                W3.length,
                [ulist(W3, (r) => [wbtn(r.name, specOf(surf("stortinget")?.rows.find((b) => b.name === r.name) || r))])],
              ],
            ],
      };
    },
    async dept(x) {
      const D3 = DATA.docs,
        T = surf("tvillingen"),
        d = x.k,
        R = surf("departement"),
        m = R.rows.find((r) => r.m.d === d),
        L = [0, 1, 2].map((k) => T.rows.filter((r) => r.i != null && r.dep === d && r.kind === k).sort((a, b) => b.size - a.size)),
        V = surf("tjenester").rows.filter((r) => r.dep === d),
        ch = m?.m.c || [];
      return {
        r: null,
        A: R,
        type: "Departement",
        name: depName(d),
        src: ch[0]?.[4] ? [ch[0][4], "Åpne budsjettvedtaket hos Stortinget"] : null,
        facts: m
          ? R.facts(m)
          : [
              ["Lover og forskrifter", nf(L[0].length) + " og " + nf(L[1].length)],
              ["Tjenester", nf(V.length)],
            ],
        go: m?.to ? [["Åpne departementet", m.to]] : [],
        raw: {
          departement: depName(d),
          lover: L[0].map((r) => r.name),
          forskrifter: L[1].map((r) => r.name),
          tjenester: V.map((r) => r.name),
          budsjettkapitler: ch,
        },
        tabs: [
          [
            "lover",
            "Lover",
            L[0].length,
            [ulist(L[0], (r) => [wbtn(r.name, specOf(r)), el("span", { class: "soft" }, " " + nf(r.size) + " bygger på den")], 60)],
          ],
          ["forskrifter", "Forskrifter", L[1].length, [ulist(L[1], (r) => wbtn(r.name, specOf(r)), 60)]],
          ["veiledere", "Rundskriv og veiledere", L[2].length, [ulist(L[2], (r) => [r.links[1] ? out(r.links[1], r.name) : r.name], 60)]],
          [
            "tj",
            "Tjenester",
            V.length,
            [
              el(
                "div",
                { class: "aih" },
                kib("KI har foreslått tjenestene ut fra lover og offentlige nettsider."),
                el("h3", {}, "Tjenester reglene styrer"),
              ),
              ulist(V, (r) => wbtn(r.name, specOf(r)), 60),
            ],
          ],
          ch.length
            ? [
                "penger",
                "Penger",
                ch.length,
                [
                  ulist(
                    ch,
                    (c) => [
                      "Kapittel " + c[0] + ": " + c[1] + ". ",
                      el("b", {}, bn2(c[3])),
                      el("span", { class: "soft" }, " i 2027, " + bn2(c[2]) + " i 2026 "),
                      c[4] ? out(c[4], "Vedtaket") : null,
                    ],
                    60,
                  ),
                ],
              ]
            : null,
        ].filter(Boolean),
      };
    },
  });
  /* ---- Who and where: a kommune, a public body, the people a service is for, and a field. One choice, and it follows the reader from surface to surface. ---- */
  let ORG = null,
    CTX = {},
    WIX = null;
  const WK4 = ["place", "org", "aud", "tema"],
    ROW3 = { a: "har ansvaret", u: "utfører", k: "avgjør klager", t: "fører tilsyn", v: "veileder", s: "eier skjemaet" },
    rolesW = (s) => [...s].map((x) => ROW3[x]).join(", "),
    up1 = (s) => s.charAt(0).toUpperCase() + s.slice(1),
    komName = (k) => KS.rows.find((r) => r.id === "k" + k)?.name || "",
    komAt = (k) => DATA.kom.rows.findIndex((r) => r[0] === k),
    orgAt = (n) => (ORG ? ORG.o.findIndex((o) => o[0] === n) : -1),
    kgN = (g) =>
      ORG.kn[g]
        .replace(/^Kommuner med | per innbygger|\n[\s\S]*$/g, "")
        .replace(/^De kommunene med /, "")
        .trim();
  ASP.splice(4, 0, "Hvem og hvor");
  ASPI["Hvem og hvor"] = "accent";
  GMAP["Hvem og hvor"] = ["Departement", "Ansvarlig departement", "Hvem står bak", "Eier", "Fylke eller by"];
  /* The bodies, groups and fields tied to one row, found through the rule or the service it is about. */
  function who(r) {
    if (!WIX) {
      const V = surf("tjenester").rows;
      WIX = {
        m: new WeakMap(),
        v: new Map(V.map((q, i) => [q, i])),
        slug: new Map(DATA.services.map((q, i) => [q[4], i])),
        V,
        by: new Map(),
        dep: null,
      };
      V.forEach((q, i) => q.base.forEach((d) => (WIX.by.has(d) ? WIX.by.get(d).push(i) : WIX.by.set(d, [i]))));
    }
    let w = WIX.m.get(r);
    if (w) return w;
    w = { o: new Map(), a: new Set(), f: new Set() };
    WIX.m.set(r, w);
    const put = (o, s) => w.o.set(o, [...new Set((w.o.get(o) || "") + s)].join("")),
      svc = (i) => {
        ORG.s[i].forEach(([o, s]) => put(o, s));
        ORG.a[i].forEach((k) => w.a.add(k));
        w.f.add(DATA.services[i][1]);
      },
      use = (i) => {
        ORG.a[i].forEach((k) => w.a.add(k));
        w.f.add(DATA.services[i][1]);
      },
      doc = (i) => {
        const d = DATA.docs[i];
        if (!d) return;
        if (d[1] === 3) return svc(WIX.slug.get(d[4].split(":")[1]));
        (ORG.d[i] || []).forEach(([o, s]) => put(o, s));
        (WIX.by.get(i) || []).forEach(use);
      };
    if (r.m) {
      WIX.dep ||= DATA.docs.reduce((M, d, i) => {
        const m = (M[d[2]] ||= new Map());
        (d[1] === 3 ? ORG.s[WIX.slug.get(d[4].split(":")[1])] : ORG.d[i] || []).forEach(([o, s]) => {
          const x = m.get(o) || ["", 0];
          x[0] = [...new Set(x[0] + s)].join("");
          x[1]++;
          m.set(o, x);
        });
        return M;
      }, {});
      (WIX.dep[r.m.d] || new Map()).forEach((x, o) => put(o, x[0]));
    } else if (WIX.v.has(r)) svc(WIX.v.get(r));
    else if (r.owner != null) {
      const o = ORG.al[String(r.owner).toLowerCase()];
      if (o != null) put(o, "s");
    } else {
      const L = r.i != null ? [r.i] : typeof r.doc === "number" ? [r.doc] : r.doc?.i != null ? [r.doc.i] : r.base2 || r.base || [];
      L.forEach(doc);
      if (!L.length && r.dep >= 0) {
        const o = orgAt(depName(r.dep));
        if (o >= 0) put(o, "a");
      }
    }
    return w;
  }
  /* What can be chosen on this surface */
  function can() {
    if (A.can) return A.can;
    const c = { place: false, org: false, aud: false, tema: false };
    if (ORG && !A.sim && A.id !== "olje" && A.id !== "min") {
      c.place =
        A.id === "kommune" ||
        A.id === "tjenester" ||
        ["tvillingen", "lover", "lovendringer", "feil", "lovlab"].includes(A.id) ||
        A.rows.some((r) => r.places);
      if (A.id !== "kommune")
        for (const r of A.rows) {
          const w = who(r);
          if (w.o.size) c.org = true;
          if (A.id === "departement") break;
          if (w.a.size) c.aud = true;
          if (w.f.size) c.tema = true;
          if (c.org && c.aud && c.tema) break;
        }
    }
    return (A.can = c);
  }
  function whoOk(r, skip) {
    if (!ORG || A.sim) return true;
    const c = can();
    if (S.place && c.place && skip !== "place") {
      if (A.id === "kommune") {
        if (r.level !== "k" || ORG.kg[r.code] !== ORG.kg[S.place]) return false;
      } else if (A.id === "tjenester") {
        if (r.kind !== 0 && r.kind !== 2) return false;
      } else if (r.svc && A.alt) {
        if (r.svc.kind !== 0 && r.svc.kind !== 2) return false;
      } else if (!placeRow(r)) return false;
    }
    if (S.org && c.org && skip !== "org" && !who(r).o.has(orgAt(S.org))) return false;
    if (S.aud && c.aud && skip !== "aud" && !who(r).a.has(ORG.an.indexOf(S.aud))) return false;
    if (S.tema && c.tema && skip !== "tema" && !who(r).f.has(S.tema)) return false;
    return true;
  }
  /* The columns that say what the choice means for each row */
  const PCOL = "Hos valgt kommune",
    OCOL = "Rollen til valgt organ";
  function addWho() {
    if (!ORG) return;
    const G = "Hvem og hvor",
      names = (r, skip) =>
        [...who(r).o]
          .filter(([, s]) => !skip || s !== "a")
          .sort((a, b) => b[1].length - a[1].length)
          .map(([o, s]) => ORG.o[o][0] + " (" + rolesW(s) + ")");
    let law = null,
      pg = null;
    const L3 = (i) => (law ||= KOM.law.map((L) => new Map(L)))[i],
      P3 = (i) => (pg ||= KOM.page.map((p, k) => [new Set(p), new Set(KOM.form[k])]))[i],
      st = new Map(KOM.stid.map((s, k) => [s, k]));
    for (const s of U) {
      if (s.sim || s.id === "olje") continue;
      const was = A;
      A = s;
      const c = can();
      A = was;
      const add2 = (o) => s.cols.push({ g: G, off: 1, star: 1, sv: 1, ...o });
      if (c.org) {
        add2({
          h: OCOL,
          wd: 220,
          t: "cat",
          tip: "Hva det offentlige organet du har valgt, gjør med regelen eller tjenesten.",
          v: (r) => {
            const w = S.org && who(r).o.get(orgAt(S.org));
            return w ? up1(rolesW(w)) : "–";
          },
        });
        if (s.id !== "skjemaer")
          add2({
            h: "Offentlige organer",
            wd: 270,
            t: "text",
            tip: "Hvem som har ansvaret, utfører, avgjør klager, fører tilsyn, veileder eller eier skjemaet. Lest ut av lovene og tjenestene av KI og et program. Ikke kontrollert.",
            v: (r) => {
              const n = names(r);
              return n.length
                ? s.id === "departement"
                  ? nf(n.length) + " organer"
                  : n.slice(0, 6).join("; ") + (n.length > 6 ? " og " + (n.length - 6) + " til" : "")
                : "–";
            },
          });
      }
      if (c.aud)
        add2({
          h: "Brukergrupper",
          wd: 220,
          t: "text",
          tip: "Hvem tjenestene er for. Et program har sortert dem etter ordene i beskrivelsen.",
          v: (r) =>
            [...who(r).a]
              .sort((a, b) => a - b)
              .map((k) => ORG.an[k])
              .join(", ") || "–",
        });
      if (c.tema && !s.area)
        add2({
          h: "Tema",
          wd: 200,
          t: "text",
          tip: "Tjenesteområdene regelen styrer, etter KIs kobling mellom tjenester og lover.",
          v: (r) => [...who(r).f].join(", ") || "–",
        });
      const D1 = (r) => (r.i != null ? r.i : typeof r.doc === "number" ? r.doc : r.doc?.i);
      if (["tvillingen", "lover", "feil", "lovlab", "lovendringer"].includes(s.id) || s.dept)
        add2({
          h: "EU-regler den viser til",
          g: "Lover",
          star: 0,
          n: 1,
          wd: 140,
          t: "num",
          tip: "Antall EU-rettsakter loven eller forskriften nevner.",
          v: (r) => ORG.eu[D1(r)] || null,
          f: (r) => (ORG.eu[D1(r)] ? nf(ORG.eu[D1(r)]) : "–"),
        });
      if (s.id === "kommune")
        add2({
          h: "KOSTRA-gruppe",
          wd: 290,
          t: "cat",
          tip: "SSBs gruppering av kommuner som ligner i størrelse og økonomi. Grupperingen fra 2020, brukt på kommunene i 2026.",
          v: (r) => (r.level === "k" ? "Gruppe " + ORG.kg[r.code] + ": " + kgN(ORG.kg[r.code]) : "–"),
        });
      else if (s.id === "tjenester")
        add2({
          h: PCOL,
          wd: 150,
          t: "cat",
          tip: "Har kommunen et skjema eller en nettside for tjenesten? «Ikke funnet» betyr at vi ikke har funnet det, ikke at tjenesten mangler.",
          v: (r) => {
            if (!S.place) return "–";
            const k = st.get(DATA.services[who(r) && WIX.v.get(r)][4]),
              [p, f] = P3(komAt(S.place));
            return k == null ? "Ikke funnet" : p.has(k) ? "Nettside" : f.has(k) ? "Skjema" : "Ikke funnet";
          },
        });
      else if (c.place)
        add2({
          h: PCOL,
          n: 1,
          wd: 170,
          t: "num",
          tip: "Hvor mange egne forskrifter kommunen har etter loven eller forskriften. «Nevnt» betyr at teksten nevner kommunen.",
          v: (r) => {
            if (!S.place) return null;
            const i = komAt(S.place);
            return L3(i).get(D1(r)) || (r.places?.has(i) ? 0.5 : null);
          },
          f: (r) => {
            if (!S.place) return "–";
            const i = komAt(S.place),
              n = L3(i).get(D1(r));
            return n ? nf(n) + (n === 1 ? " forskrift" : " forskrifter") : r.places?.has(i) ? "Nevnt" : "–";
          },
        });
    }
  }
  /* The column that belongs to a choice comes first when the choice is made, and goes with it */
  function whoCol(h, on) {
    const i = A.cols.findIndex((c) => c.h === h);
    if (i < 0) return;
    const L = shownCols().filter((x) => x !== i);
    if (on) {
      S.cols.add(i);
      S.ord = [i, ...L];
    } else if (S.cols.has(i)) {
      S.cols.delete(i);
      if (S.ord) S.ord = L;
      if (S.sort === i) S.sort = A.sort;
    }
  }
  function carry() {
    const c = ORG ? can() : {};
    for (const k of WK4) S[k] = c[k] && !(k === "place" && A.id === "kommune" && (store.wide || stedOn())) ? CTX[k] || "" : "";
    whoCol(PCOL, !!S.place && A.id !== "kommune");
    whoCol(OCOL, !!S.org);
    if (S.place && A.id === "tjenester") {
      S.sort = A.cols.findIndex((c) => c.h === PCOL);
      S.desc = true;
    }
  }
  function setWho(k, v) {
    if (k === "place" && !v && A.id === "kommune" && store.lock) {
      store.wide = 1;
      carry();
      whoFill();
      apply();
      keep();
      return;
    }
    if (k === "place") {
      lockTo(v, 1);
      if (!v || A.id === "kommune") deskKey = "";
    }
    if (v) CTX[k] = v;
    else delete CTX[k];
    carry();
    if (sel?.level) {
      sel = null;
      detail();
    }
    shown = 60;
    $("rows").scrollTop = $("rows").scrollLeft = 0;
    whoFill();
    bar.who?.();
    apply();
    if (k === "place" && A.views[S.view][1] === "map") {
      layout();
      frameTo();
    }
    keep();
  }
  /* The four choices. The same box stands behind «Hvem og hvor» and at the top of the column picker. */
  const whoN = () => WK4.filter((k) => S[k]).length,
    whoLab = () => {
      const L = WK4.filter((k) => S[k]).map((k) => (k === "place" ? komName(S.place) : S[k]));
      return L.length ? (L.length > 1 ? L[0] + " +" + (L.length - 1) : L[0]) : "Hvem og hvor";
    };
  function whoBox(pre) {
    const c = can(),
      n = (k, f) =>
        A.rows.reduce((m, r) => {
          if (whoOk(r, k) && (!A.ok || A.ok(r))) f(r, m);
          return m;
        }, new Map()),
      inc = (m, x) => m.set(x, (m.get(x) || 0) + 1),
      opt = (v, w, k) => el("option", { value: v, selected: S[k] === v ? "" : null }, w),
      pick = (k, lab, all, kids) =>
        el(
          "label",
          { class: "wq" },
          el("span", {}, ico(k, 16), lab),
          el(
            "select",
            {
              class: "f",
              id: pre + k,
              onchange: (e) => {
                setWho(k, e.target.value);
                setTimeout(() => $(pre + k)?.focus(), 0);
              },
            },
            el("option", { value: "" }, all),
            kids,
          ),
        ),
      out3 = [];
    if (c.place)
      out3.push(
        pick(
          "place",
          A.id === "kommune" ? "Kommuner som ligner på" : "Kommune",
          "Alle kommuner",
          KS.rows
            .filter((r) => r.level === "k")
            .sort((a, b) => a.name.localeCompare(b.name, "nb"))
            .map((r) => opt(r.code, r.name, "place")),
        ),
      );
    if (c.org) {
      const m = n("org", (r, m) => who(r).o.forEach((_, o) => inc(m, o))),
        W = [
          ["Direktorater, tilsyn og andre", 0],
          ["Departementer", 1],
          ["Kommuner og fylker", 2],
        ];
      out3.push(
        pick(
          "org",
          "Offentlig organ",
          "Alle organer",
          W.map(([w, g]) => {
            const L = ORG.o
              .map((o, i) => [i, o])
              .filter(([i, o]) => o[1] === g && (m.get(i) || S.org === o[0]))
              .sort((a, b) => a[1][0].localeCompare(b[1][0], "nb"));
            return L.length
              ? el(
                  "optgroup",
                  { label: w },
                  L.map(([i, o]) => opt(o[0], o[0] + " (" + nf(m.get(i) || 0) + ")", "org")),
                )
              : null;
          }).filter(Boolean),
        ),
      );
    }
    if (c.aud) {
      const m = n("aud", (r, m) => who(r).a.forEach((a) => inc(m, a)));
      out3.push(
        pick(
          "aud",
          "Hvem det er for",
          "Alle grupper",
          ORG.an
            .map((a, i) => [a, m.get(i) || 0])
            .filter((x) => x[1] || S.aud === x[0])
            .map(([a, k]) => opt(a, a + " (" + nf(k) + ")", "aud")),
        ),
      );
    }
    if (c.tema) {
      const m = n("tema", (r, m) => who(r).f.forEach((a) => inc(m, a)));
      out3.push(
        pick(
          "tema",
          "Tema",
          "Alle temaer",
          [...m].sort((a, b) => a[0].localeCompare(b[0], "nb")).map(([a, k]) => opt(a, a + " (" + nf(k) + ")", "tema")),
        ),
      );
    }
    return out3.length
      ? el(
          "div",
          { class: "whob" },
          el("div", { class: "wqs" }, out3),
          el(
            "p",
            { class: "soft" },
            A.id === "kommune"
              ? S.place
                ? "Viser " + komName(S.place) + " og de andre i KOSTRA-gruppe " + ORG.kg[S.place] + ": " + kgN(ORG.kg[S.place]) + "."
                : "SSB grupperer kommuner som ligner i størrelse og økonomi."
              : "Valget følger med til de andre flatene." +
                  (c.org || c.aud ? " KI og et program har lest ut roller og grupper. Ikke kontrollert." : ""),
          ),
        )
      : null;
  }
  function whoFill() {
    const p = $("whop");
    if (p.matches(":popover-open"))
      p.replaceChildren(
        el(
          "div",
          { class: "mh" },
          el("b", {}, "Hvem og hvor"),
          whoN()
            ? el(
                "button",
                {
                  type: "button",
                  class: "lnk2",
                  onclick: () => {
                    CTX = ctx0();
                    setWho("tema", "");
                  },
                },
                "Nullstill",
              )
            : null,
        ),
        whoBox("a"),
      );
    const q = $("whoc");
    if (q && $("colp").matches(":popover-open")) columns();
  }
  const whoPills = () =>
    WK4.filter((k) => S[k]).map((k) =>
      el(
        "span",
        { class: "fp" },
        el(
          "button",
          {
            type: "button",
            title: k === "org" ? "Se hva organet gjør" : null,
            onclick: () =>
              k === "org"
                ? openWin({ t: "org", k: S.org })
                : k === "place"
                  ? openWin(KS.rows.find((r) => r.id === "k" + S.place))
                  : $("whob").click(),
          },
          el("b", {}, { place: A.id === "kommune" ? "Ligner på" : "Kommune", org: "Organ", aud: "For", tema: "Tema" }[k] + ": "),
          k === "place" ? komName(S.place) : S[k],
        ),
        el("button", { type: "button", "aria-label": "Fjern valget", onclick: () => setWho(k, "") }, ico("x", 14)),
      ),
    );
  /* The button leads to the form's own page only when there is one. A front page is called a front page, and a page that is gone is not linked. */
  const formLinks = (r, f, dr) => {
    const reg = r.links[1],
      w = /^https?:/.test(r.web || "") ? r.web : null,
      own = ORG?.wo[f.no],
      k = w && ORG?.wl[w],
      host = w ? new URL(w).hostname.replace(/^www\./, "").toLowerCase() : "",
      real = dr && [dr.u, "Det ekte skjemaet"];
    if (own) return { src: [own, "Les om skjemaet hos Skatteetaten"], more: [[reg, "Oppgaveregisteret"], real] };
    if (w && !k) return { src: [w, "Åpne skjemaets side"], more: [[reg, "Oppgaveregisteret"], real] };
    return {
      src: real || [reg, "Åpne i Oppgaveregisteret"],
      more: [real && [reg, "Oppgaveregisteret"], k === "h" ? [w, "Forsiden til " + host] : null],
      sub:
        k === "h"
          ? "Registeret oppgir bare forsiden til etaten, ikke en side for skjemaet."
          : k === "d"
            ? "Siden registeret oppgir, svarte ikke da vi prøvde."
            : null,
    };
  };
  /* What a public body does, across the whole picture */
  WT2.org = async (x) => {
    const o = orgAt(x.k),
      T = surf("tvillingen"),
      V = surf("tjenester"),
      R = T.rows
        .filter((r) => r.i != null && DATA.docs[r.i][1] !== 3 && ORG.d[r.i]?.some((q) => q[0] === o))
        .map((r) => [r, ORG.d[r.i].find((q) => q[0] === o)[1]]),
      Q = V.rows.map((r, i) => [r, ORG.s[i].find((q) => q[0] === o)?.[1]]).filter((q) => q[1]),
      by = (L, k) =>
        L.filter((q) => q[1].includes(k))
          .map((q) => q[0])
          .sort((a, b) => b.size - a.size),
      li = (r) => wbtn(r.name, specOf(r)),
      D4 = [
        ["ansvar", "Har ansvaret for", by(R, "a").filter((r) => r.kind < 2)],
        ["tilsyn", "Fører tilsyn etter", by(R, "t")],
        ["veil", "Veileder", by(R, "v")],
        ["skj", "Eier skjema", by(R, "s")],
      ],
      S4 = [
        ["utf", "Utfører", by(Q, "u")],
        ["klage", "Avgjør klager", by(Q, "k")],
        ["tils", "Fører tilsyn med tjenester", by(Q, "t")],
      ],
      all = [...D4, ...S4].filter((d) => d[2].length);
    return {
      r: null,
      A: T,
      type: "Offentlig organ",
      name: x.k,
      ai: ["", "KI og et program har lest rollene ut av lovene, rundskrivene, skjemaene og tjenestene. Ikke kontrollert.", ""],
      facts: all.map(([, w, L]) => [w, nf(L.length)]),
      raw: { organ: x.k, roller: Object.fromEntries(all.map(([, w, L]) => [w, L.map((r) => r.name)])) },
      tabs: all.map(([k, w, L]) => [
        k,
        w,
        L.length,
        [
          el(
            "p",
            { class: "soft" },
            {
              ansvar: "Lover og forskrifter der departementet står som ansvarlig hos Lovdata.",
              tilsyn: "Et program har funnet ordene om tilsyn i loven eller forskriften. Åpne regelen og les dem.",
              veil: "Rundskriv og veiledere organet har gitt ut.",
              skj: "Fra Oppgaveregisteret.",
              utf: "Tjenestene er foreslått av KI.",
              klage: "Hvem som avgjør en klage, lest ut av lovene av KI.",
              tils: "Fra lovene tjenesten bygger på.",
            }[k],
          ),
          ulist(L, li, 60),
        ],
      ]),
    };
  };
  /* ---- Where every surface starts: today, with today's status. Only the front page plays the last ten years. ---- */
  const nowT = () => (S.to <= TODAY ? S.to : clamp(TODAY, S.from, S.to)),
    ahead = () => !!A.only && !playing && S.from >= TODAY - 1 && S.t <= TODAY + 1;
  /* ---- The two rows of choices in the left bar: which part, and which question ---- */
  Object.assign(ICO, {
    insta:
      '<rect x="4" y="4" width="16" height="16" rx="4.500"/><circle cx="12" cy="12" r="3.600"/><path d="M16.500 7.500h.01" stroke-width="2.400"/>',
    say: '<path d="M4.500 5.500h15v10.500h-8L7 20v-4H4.500z"/><path d="M8.500 9.500h7M8.500 12.500h4.500"/>',
    info: '<circle cx="12" cy="12" r="8.500"/><path d="M12 11v5M12 8h.01"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.600 5.600 7 7M17 17l1.400 1.400M18.400 5.600 17 7M7 17l-1.400 1.400"/>',
    moon: '<path d="M20 14.500A8.500 8.500 0 0 1 9.500 4 8.500 8.500 0 1 0 20 14.500z"/>',
    chev: '<path d="m6 9.500 6 6 6-6"/>',
    lock: '<rect x="5" y="11" width="14" height="9.500" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    place: '<path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.400-6.500 11-6.500 11z"/><circle cx="12" cy="10" r="2.300"/>',
    org: '<path d="M4 9.500 12 4l8 5.500zM6 10v7M10 10v7M14 10v7M18 10v7M4 20h16"/>',
    aud: '<circle cx="9" cy="8" r="3"/><path d="M3.500 19c0-3.300 2.400-5.500 5.500-5.500s5.500 2.200 5.500 5.500M15.500 5.300a3 3 0 0 1 0 5.400M17.500 14c1.900.8 3 2.600 3 5"/>',
    tema: '<path d="M4 12V5.500A1.500 1.500 0 0 1 5.500 4H12l8 8-8 8z"/><path d="M8.500 8.500h.01" stroke-width="2.600"/>',
    book: '<path d="M12 6.500C10 5 7.500 4.500 4 4.500v13.500c3.500 0 6 .5 8 2 2-1.500 4.500-2 8-2V4.500c-3.500 0-6 .5-8 2zM12 6.500V20"/>',
    clock: '<circle cx="12" cy="12" r="8"/><path d="M12 7.500V12l3 2"/>',
    warn: '<path d="M12 4 3 19.500h18zM12 10v4.500M12 17h.01"/>',
    flask: '<path d="M9.500 4h5M10.500 4v6L5 19a1 1 0 0 0 .9 1.500h12.200A1 1 0 0 0 19 19l-5.500-9V4M7.500 15h9"/>',
    hand: '<path d="M12 20s-7.500-4.500-7.500-10A4.200 4.200 0 0 1 12 7.500 4.200 4.200 0 0 1 19.500 10c0 5.500-7.500 10-7.500 10z"/>',
    doc: '<path d="M7 3.500h7l4 4v13H7zM14 3.500v4h4M10 12h5M10 15.500h5"/>',
    bulb: '<path d="M9.500 17c0-2.500-3-3.500-3-7a5.500 5.500 0 0 1 11 0c0 3.500-3 4.500-3 7zM10 20.500h4"/>',
    check: '<path d="m5 12.500 4.500 4.500L19 7.500"/>',
    coin: '<circle cx="12" cy="12" r="8"/><path d="M12 8v8M9.500 10h5M9.500 14h5"/>',
    broom: '<path d="M14.500 4 11 11M7 11h9l1.500 9h-12zM10 15v5M13.500 15v5"/>',
    cane: '<circle cx="10" cy="5.500" r="2"/><path d="M10 9v6l-2.500 5.500M10 15l2.500 5.500M10 10.500l4.500 2.500M17 12.500v8"/>',
    child: '<circle cx="12" cy="6" r="2.500"/><path d="M12 10v6M7 11.500l5 1 5-1M12 16l-3 4.500M12 16l3 4.500"/>',
    cloud:
      '<path d="M7 15.500a3.800 3.800 0 0 1 .3-7.500 5.200 5.200 0 0 1 9.900 1.300 3.200 3.200 0 0 1-.4 6.200zM9 18.500l-.8 2M13 18.500l-.8 2M17 18.500l-.8 2"/>',
    scale: '<path d="M12 4v16M8 20h8M5 7h14M5 7l-2.500 6h5zM19 7l-2.500 6h5z"/>',
    cal: '<rect x="4.500" y="5.500" width="15" height="14" rx="2"/><path d="M4.500 10h15M8.500 3.500v4M15.500 3.500v4"/>',
    star: '<circle cx="12" cy="12" r="8" stroke-dasharray=".1 4.090" stroke-width="3"/>',
    send: '<path d="M20 4 10.500 13.500M20 4l-6 16-3.500-6.500L4 10z"/>',
    home: '<path d="M4 11.500 12 5l8 6.500M6.500 10v9.500h11V10M10.500 19.500V14h3v5.500"/>',
  });
  const PARTI = {
      lover: ["Regler", "book"],
      lovendringer: ["Endringer", "clock"],
      stortinget: ["Stortinget", "org"],
      feil: ["Feil", "warn"],
      lovlab: ["Lovlab", "flask"],
      tjenester: ["Tjenester", "hand"],
      skjemaer: ["Skjemaer", "doc"],
      losninger: ["Løsninger", "bulb"],
    },
    QI = {
      kommune: {
        omsorg: ["Eldre", "cane"],
        okonomi: ["Økonomi", "coin"],
        barn: ["Barn", "child"],
        regler: ["Regler", "book"],
        beredskap: ["Vær", "cloud"],
      },
      tjenester: { levere: ["Kommunen", "home"], klage: ["Klage", "scale"], nytt: ["Nye regler", "cal"], kost: ["Kostnad", "coin"] },
      lover: { berort: ["Berørte", "aud"], plikt: ["Plikter", "check"], penger: ["Penger", "coin"], gamle: ["Forenkle", "broom"] },
      lovendringer: { kommer: ["Kommer", "cal"], ti: ["Siste ti år", "clock"], eu: ["Fra EU", "star"] },
      skjemaer: { tid: ["Tidsbruk", "clock"], papir: ["På papir", "doc"] },
      departement: { penger: ["Penger", "coin"], forenkle: ["Forenkle", "broom"], krav: ["Krav", "check"] },
    };
  /* ---- The stack of laws. Each line is one law, in a chapter for the ministry that answers for it. Changes come in from that ministry, new laws from Stortinget at the top. Point or scroll, and the lines under the lens open up. ---- */
  let LN2 = null,
    LF = null,
    LM = 0,
    lensKey = "";
  const LCH = () =>
      (stack.C ||= [...DATA.changes, ...DATA.coming.filter((c) => c[0] > TODAY)]
        .filter((c) => DATA.docs[c[1]][1] === 0)
        .sort((a, b) => a[0] - b[0])),
    lawDay = (i) => num(DATA.docs[i][4].slice(0, 10)),
    isStack = () => A.views[S.view][1] === "stack",
    actW = (a) => {
      const m = /^(lov|law|forskrift):(\d{4}-\d\d-\d\d)-?(\d+)?/.exec(a || "");
      return m
        ? (m[1] === "forskrift" ? "forskrift " : "endringslov ") + say(num(m[2])).replace(/ \(.*/, "") + (m[3] ? " nr. " + m[3] : "")
        : "";
    };
  function stackData() {
    const k = clamp(yearOf(S.t) - 2013, 0, 13),
      q = S.q.toLowerCase(),
      free = !A.only && (A.id === "lover" || A.id === "tvillingen" || !!A.alt),
      own = free
        ? new Set(base.filter((r) => r.kind === 0 && r.i != null).map((r) => r.i))
        : A.id === "min"
          ? new Set(base.filter((r) => r.di != null).map((r) => r.di))
          : null,
      C2 = LCH(),
      from = S.from,
      t = ahead() || A.id === "min" ? S.to : (S.tf ?? S.t),
      n = new Map(),
      by = [];
    let i = firstAt(C2, from);
    for (; i < C2.length && C2[i][0] <= t; i++) n.set(C2[i][1], (n.get(C2[i][1]) || 0) + 1);
    const L = DATA.stack.filter(
        (l) =>
          l[0] >= 0 &&
          l[2][k] > 0 &&
          (!own || own.has(l[0])) &&
          (!A.dept || DATA.docs[l[0]][2] === A.dept.m.d) &&
          (S.dep === "" || DATA.docs[l[0]][2] === +S.dep) &&
          (!q || l[1].toLowerCase().includes(q)),
      ),
      G2 = new Map();
    for (const l of L) {
      const d = DATA.docs[l[0]][2];
      (G2.get(d) || G2.set(d, []).get(d)).push(l);
    }
    const seg = [...G2]
      .map(([d, v]) => ({
        d,
        v: v.sort((a, b) => a[2][k] - b[2][k]),
        sum: v.reduce((s2, l) => s2 + l[2][k], 0),
        n: v.reduce((s2, l) => s2 + (n.get(l[0]) || 0), 0),
      }))
      .sort((a, b) => a.sum / Math.sqrt(a.v.length) - b.sum / Math.sqrt(b.v.length));
    const nw = laws0()
      .filter(
        (j) =>
          lawDay(j) >= from &&
          lawDay(j) <= t &&
          (!own || own.has(j)) &&
          (!A.dept || DATA.docs[j][2] === A.dept.m.d) &&
          (S.dep === "" || DATA.docs[j][2] === +S.dep),
      )
      .sort((a, b) => lawDay(b) - lawDay(a));
    return {
      k,
      L,
      seg,
      n,
      t,
      born: nw.filter((j) => !isAmend(j)),
      amend: (() => {
        const fresh2 = new Set(
            laws0()
              .filter((j) => !isAmend(j))
              .map((j) => DATA.docs[j][4]),
          ),
          Z = new Set();
        for (const c of C2) {
          const m = /^(?:lov|law):(\d{4}-\d\d-\d\d)(-\d+)?/.exec(c[2] || "");
          if (m && !fresh2.has(m[1] + (m[2] || ""))) {
            const d = num(m[1]);
            if (d >= from && d <= t) Z.add(m[0].split(":")[1]);
          }
        }
        return Z.size;
      })(),
    };
  }
  /* An act that only changes other laws is not a new law */
  const isAmend = (i) => /^(endringslov|lov om endring)|endringslov|om opphev/i.test(DATA.docs[i][0]),
    laws0 = () => (stack.D ||= DATA.docs.map((d, j) => j).filter((j) => DATA.docs[j][1] === 0));
  const firstAt = (L, t) => {
    let a = 0,
      b = L.length;
    while (a < b) {
      const m = (a + b) >> 1;
      L[m][0] < t ? (a = m + 1) : (b = m);
    }
    return a;
  };
  /* The lens: what lies at the focus stays where it is and grows, what lies further away gives room */
  const lens = (y, f, m, top, bot) => {
    if (m <= 0 || f == null) return y;
    const d = y - f,
      D2 = d < 0 ? f - top : bot - f;
    if (D2 <= 0 || !d) return y;
    const q = Math.abs(d) / D2;
    return f + (Math.sign(d) * D2 * ((m + 1) * q)) / (m * q + 1);
  };
  let LD = null;
  const euN = (i) => ORG?.eu[i] || 0;
  /* One tower: the shortest law at the top, the longest at the bottom. The wider the line, the more text, and each field on it is one paragraph. */
  function stack() {
    const X = stackData(),
      { k, seg, L, n } = X,
      sm = W < 700,
      card = W >= 960 && H > 300,
      x0 = sm ? 96 : W > 1100 ? 204 : 178,
      xr = card ? W - 344 : W - (sm ? 12 : 40),
      lane = sm ? 34 : 104,
      left = x0 + lane,
      mw = Math.max(80, (xr - left) * (card ? 0.86 : 0.8)),
      cx = left + mw / 2 + (card ? 0 : (xr - left - mw) / 2),
      top = sm ? 168 : 118,
      bot = H - 14,
      px = 1 / DPR,
      snap = (v) => Math.round(v * DPR) / DPR,
      mx = Math.max(...L.map((l) => l[2][k]), 1),
      size = (l) => Math.sqrt(l[2][k] / mx),
      wOf2 = (l) => Math.max(4, size(l) * mw),
      dOf = new Map();
    seg.forEach((s) => s.v.forEach((l) => dOf.set(l, s)));
    const Z = [...L].sort((a, b) => a[2][k] - b[2][k]),
      hw = Z.map((l) => 0.07 + Math.pow(size(l), 2.3)),
      all = hw.reduce((a, b) => a + b, 0) || 1,
      cap = 26,
      u = Math.min((bot - top) / all, cap / Math.max(...hw, 0.01)),
      R = [];
    let y = bot - u * all;
    const top2 = y;
    Z.forEach((l, i) => {
      const h = hw[i] * u;
      R.push([y, h, wOf2(l), l, dOf.get(l)]);
      y += h;
    });
    if (LF != null && (LF < top2 || LF > bot)) LF = clamp(LF, top2, bot);
    const at0 =
        LF == null
          ? null
          : R.reduce((a, r) => {
              const d = LF < r[0] ? r[0] - LF : LF > r[0] + r[1] ? LF - r[0] - r[1] : 0;
              return !a || d < a[0] ? [d, r] : a;
            }, null)?.[1] || null,
      want = at0 ? Math.max(0, Math.min(60, (sm ? 20 : 24) / at0[1] - 1)) : 0,
      was = LM;
    LM = calm ? want : Math.abs(want - LM) < 0.05 ? want : LM + (want - LM) * 0.22;
    const go = (v) => lens(v, LF, LM, top2, bot),
      foc = at0;
    LN2 = { X, R, top: top2, bot, cx, mw, left, xr, foc, card, labs: [] };
    stackRows = R.map((r) => [go(r[0]), go(r[0] + r[1]) - go(r[0]), r[2], r[3]]);
    const recent = new Map();
    if (playing) {
      const C2 = LCH(),
        w = (S.to - S.from) * 0.035;
      for (let i = firstAt(C2, X.t - w); i < C2.length && C2[i][0] <= X.t; i++) recent.set(C2[i][1], 1 - (X.t - C2[i][0]) / w);
    }
    /* the ministries, with a bar for how much each has changed */
    const M2 = [...seg].sort((a, b) => b.n - a.n || b.v.length - a.v.length),
      ly0 = sm ? 150 : 112,
      sp = Math.min(sm ? 26 : 36, (bot - ly0) / Math.max(1, M2.length)),
      two = sp >= 27,
      mxn = Math.max(...M2.map((s) => s.n), 1),
      hd = LD != null ? M2.find((s) => s.d === LD) : null,
      hs = hd || foc?.[4];
    M2.forEach((s, i) => {
      const ly = ly0 + sp * (i + 0.5),
        bw = s.n ? Math.max(2, (s.n / mxn) * (lane - 30)) : 0,
        on = s === hs,
        th = Math.min(12, sp * 0.42);
      s.path = [x0 + 8 + bw, ly];
      g.globalAlpha = hs && !on ? 0.35 : 1;
      g.fillStyle = on ? C.accent : rgba(C.law, 0.55);
      if (bw) {
        g.beginPath();
        g.roundRect(x0 + 8, ly - th / 2, bw, th, 2);
        g.fill();
      }
      g.globalAlpha = 1;
      const nm = s.d < 0 ? "Uten departement" : DEP[s.d].replace(/departementet$/, ""),
        cn = nf(s.n) + (s.n === 1 ? " endring" : " endringer");
      if (two) {
        write(nm, x0, ly, { al: "right", z: 13, b: on, w: x0 - 22 });
        write(cn, x0, ly + 14, { al: "right", z: 11.5, soft: 1 });
      } else write(sm ? nm : nm + "  " + nf(s.n), x0, ly + 4, { al: "right", z: sm ? 11 : 12.5, b: on, w: x0 - (sm ? 16 : 22) });
      LN2.labs.push([4, ly - sp / 2, x0 + lane - 14, sp, s]);
    });
    if (foc && !hd && foc[4]?.path) {
      const [a, b] = foc[4].path,
        c = go(foc[0] + foc[1] / 2),
        e = cx - foc[2] / 2 - 5,
        m = (a + e) / 2;
      g.strokeStyle = rgba(C.accent, 0.8);
      g.lineWidth = 1.5;
      g.beginPath();
      g.moveTo(a + 4, b);
      g.bezierCurveTo(m, b, m, c, e, c);
      g.stroke();
    }
    /* the lines, on whole pixels. Lines too thin to tell apart share one, and the lens takes them apart. */
    const bornS = new Set(X.born),
      st = (l) => (bornS.has(l[0]) ? 2 : n.has(l[0]) ? 1 : 0),
      cell = 2,
      cuts = new Path2D(),
      gold = new Path2D();
    let bk = null,
      cutN = 0;
    const bar3 = (y2, h2, w, s, rc, f, dim) => {
        const x = snap(cx - w / 2),
          ww = snap(w),
          hh = Math.max(px, snap(h2));
        g.globalAlpha = dim ? 0.16 : 1;
        g.fillStyle = f ? C.accent : s === 2 ? C.guide : s > 0 ? rgba(C.law, 0.34 + 0.66 * s) : rgba(C.law, 0.34);
        g.fillRect(x, snap(y2), ww, hh);
        if (rc > 0) {
          g.globalAlpha = rc * 0.85;
          g.fillStyle = C.ink;
          g.fillRect(x, snap(y2), ww, hh);
        }
        g.globalAlpha = 1;
      },
      eu = (w, y2, h2, q) => {
        if (q) gold.rect(snap(cx + w / 2) + 2, snap(y2), Math.min(46, 3 + Math.sqrt(q) * 4), Math.max(px, snap(h2)));
      },
      flush = () => {
        if (!bk) return;
        bar3(bk.b * cell, cell - 0.5, bk.w, bk.nw ? 2 : bk.s / bk.n, bk.r, false, hd && !bk.d);
        eu(bk.w, bk.b * cell, cell - 0.5, bk.e);
        bk = null;
      };
    for (const r of R) {
      const a = go(r[0]),
        b = go(r[0] + r[1]),
        h2 = b - a,
        l = r[3],
        s = st(l),
        rc = recent.get(l[0]) || 0,
        mine = r[4] === hd,
        q = euN(l[0]);
      if (h2 >= cell + px) {
        flush();
        const hh = snap(b) - snap(a) - Math.max(px, Math.min(2, h2 * 0.14)),
          sn = l[3][k],
          sw = r[2] / sn;
        bar3(a, hh, r[2], s, rc, r === foc, hd && !mine);
        eu(r[2], a, hh, q);
        if (sn > 1 && h2 >= 3 && sw >= 0.95) {
          const x = cx - r[2] / 2,
            t = sw >= 5 ? 1 : sw >= 2.4 ? 0.75 : sw >= 1.4 ? 0.5 : 0.35;
          for (let i = 1; i < sn; i++) cuts.rect(x + i * sw - t / 2, snap(a), t, hh);
          cutN += sn;
        }
      } else {
        const c2 = Math.floor((a + h2 / 2) / cell);
        if (!bk || bk.b !== c2) {
          flush();
          bk = { b: c2, w: r[2], n: 1, nw: s === 2, s: s ? 1 : 0, r: rc, d: mine, e: q };
        } else {
          bk.w = Math.max(bk.w, r[2]);
          bk.n++;
          bk.nw = bk.nw || s === 2;
          bk.s += s ? 1 : 0;
          bk.r = Math.max(bk.r, rc);
          bk.d = bk.d || mine;
          bk.e = Math.max(bk.e, q);
        }
      }
    }
    flush();
    if (cutN) {
      g.fillStyle = C.stage;
      g.globalAlpha = 0.85;
      g.fill(cuts);
      g.globalAlpha = 1;
    }
    g.fillStyle = C.skole;
    g.globalAlpha = hd ? 0.35 : 0.9;
    g.fill(gold);
    g.globalAlpha = 1;
    if (LM > 0.5 || R.length < 40)
      for (const r of R) {
        const a = go(r[0]),
          h2 = go(r[0] + r[1]) - a;
        if (h2 < 10.5) continue;
        const f = r === foc,
          q = euN(r[3][0]),
          z = f ? Math.min(15.5, h2 * 0.78) : Math.min(13, h2 * 0.86),
          xx = cx + r[2] / 2 + 9 + (q ? Math.min(46, 3 + Math.sqrt(q) * 4) + 3 : 0),
          lim = xr - (card ? -24 : 90);
        if (xx > lim - 60 && !f) {
          write(lawN2(r[3][1]), cx, a + h2 / 2 + z * 0.34, { al: "center", z, halo: C.stage, w: r[2] - 20 });
          continue;
        }
        if (xx > lim - 60) {
          write(lawN2(r[3][1]), cx, a + h2 / 2 + z * 0.34, { al: "center", z, b: 1, halo: C.stage, w: r[2] - 20 });
          continue;
        }
        write(lawN2(r[3][1]), xx, a + h2 / 2 + z * 0.34, { z, b: f, soft: !f, halo: C.stage, w: Math.max(80, W - (card ? 344 : 8) - xx) });
      }
    /* where the rules come from: Stortinget makes the laws, and many of them carry out rules from the EU */
    const gapS = sm ? 72 : Math.min(190, mw * 0.27),
      sx = cx - gapS,
      ex = cx + gapS,
      ty = sm ? 112 : 44,
      nb = X.born.length;
    $("say").style.maxWidth = sm ? "" : Math.max(220, Math.min(420, sx - 150)) + "px";
    const src = (x, w, draw, line, c, soft) => {
        g.font = "600 15px system-ui,sans-serif";
        const tw = g.measureText(w).width;
        write(w, x + 11, ty, { al: "center", b: 1, z: 15 });
        draw(x + 11 - tw / 2 - 24, ty - 15);
        line.forEach((t, i) => write(t, x, ty + 17 + i * 15, { al: "center", z: 12.5, soft, c }));
        const y1 = ty + (line.length > 1 ? 38 : 23),
          y2 = top2 - 7;
        if (y2 > y1 + 8) {
          const col = c === "guide" ? C.guide : c === "skole" ? C.skole : C.line;
          g.strokeStyle = rgba(col, 0.75);
          g.lineWidth = 1.2;
          g.beginPath();
          g.moveTo(x, y1);
          g.bezierCurveTo(x, (y1 + y2) / 2, cx + (x < cx ? -4 : 4), (y1 + y2) / 2, cx + (x < cx ? -4 : 4), y2);
          g.stroke();
        }
      },
      vt = nf(seg.reduce((q, s) => q + s.n, 0)) + " vedtatte endringer",
      am = X.amend ? nf(X.amend) + (X.amend === 1 ? " endringslov" : " endringslover") : "",
      nl = nb ? nf(nb) + (nb === 1 ? " ny lov" : " nye lover") : "",
      e2 = euAt(S.from, Math.min(X.t, TODAY)),
      coming2 = ahead() || A.id === "min";
    src(
      sx,
      "Stortinget",
      (x, y) => g.drawImage(orgSpr(), x, y, 18, 18),
      coming2
        ? [vt, "begynner å gjelde"]
        : nl || am
          ? [[nl, am].filter(Boolean).join(" og "), "siden " + short(S.from)]
          : ["Ingen nye lover", "i perioden"],
      nb && !coming2 ? "guide" : undefined,
      !nb || coming2,
    );
    src(
      ex,
      "EU",
      (x, y) => {
        g.fillStyle = C.skole;
        for (let i = 0; i < 12; i++) {
          const a = (i / 12) * Math.PI * 2;
          g.beginPath();
          g.arc(x + 9 + 7 * Math.cos(a), y + 9 + 7 * Math.sin(a), 1.25, 0, 7);
          g.fill();
        }
      },
      coming2
        ? [nf(DATA.eu.length) + " nye regler", "venter på Norge"]
        : [
            nf(e2.n) + (sm ? " regler" : " regler tatt i bruk, " + nf(DATA.eu.length) + " venter"),
            e2.y0 === e2.y1 ? "i " + e2.y0 : "fra " + e2.y0 + " til " + e2.y1,
          ],
      "skole",
    );
    if (playing) {
      streams(X, sx, ty + 40, go);
      euStream(X, ex, ty + 40, go);
    }
    if (LM !== want || playing) xMoves = true;
    lensCard();
  }
  const lawN2 = (n) => {
      const m = /^(.*?) – (\S{2,8})$/.exec(n);
      return m ? m[1] : n;
    },
    orgSpr = () =>
      sprite("org@" + DPR + C.ink, 18, 18, (q) => {
        q.scale(0.75, 0.75);
        q.strokeStyle = C.ink;
        q.lineWidth = 1.9;
        q.lineCap = q.lineJoin = "round";
        q.stroke(new Path2D("M4 9.500 12 4l8 5.500zM6 10v7M10 10v7M14 10v7M18 10v7M4 20h16"));
      });
  /* While time runs: one sign for each day's changes from a ministry, along its own stream, and each new law from the top */
  function streams(X, cx, ty, go) {
    const C2 = LCH(),
      w = (S.to - S.from) * 0.055,
      M = new Map(),
      sg2 = new Map(X.seg.map((s) => [s.d, s])),
      in2 = new Map();
    for (const r of LN2.R) in2.set(r[3][0], r);
    for (let i = firstAt(C2, X.t); i < C2.length && C2[i][0] < X.t + w; i++) {
      const c = C2[i],
        r = in2.get(c[1]);
      if (!r) continue;
      const id = r[4].d + "|" + c[0] + "|" + (c[3] === 1 ? 1 : 0),
        m = M.get(id) || M.set(id, [r[4], c[0], 0, c[3] === 1, 0, 0]).get(id);
      m[2]++;
      m[4] += go(r[0] + r[1] / 2);
      m[5] += LN2.cx - r[2] / 2 - 6;
    }
    for (const [s, d, n, reg, ys, xs] of M.values()) {
      if (!s.path) continue;
      const p = 1 - (d - X.t) / w,
        [a, b] = s.path,
        m = ys / n,
        x1 = xs / n,
        u = 1 - p,
        xm = (a + x1) / 2,
        x = u * u * u * a + 3 * u * u * p * xm + 3 * u * p * p * xm + p * p * p * x1,
        y = u * u * u * b + 3 * u * u * p * b + 3 * u * p * p * m + p * p * p * m,
        z = clamp(9 + Math.sqrt(n) * 2.2, 10, 24);
      g.globalAlpha = Math.min(1, p * 5, 1);
      parSign(x, y, z, reg ? C.reg : C.law);
      if (n > 9) write(nf(n), x, y - z / 2 - 3, { al: "center", z: 11.5, b: 1 });
      g.globalAlpha = 1;
    }
    const W2 = (S.to - S.from) * 0.08;
    let named = -99;
    const nx = laws0()
        .filter((i) => !isAmend(i) && sg2.has(DATA.docs[i][2]))
        .filter((i) => {
          const d = lawDay(i);
          return d >= X.t && d < X.t + W2;
        })
        .slice(0, 40),
      same = new Map();
    for (const i of nx) {
      const d = lawDay(i),
        q = same.get(d) || 0;
      same.set(d, q + 1);
      const p = 1 - (d - X.t) / W2,
        e = p * p * (3 - 2 * p),
        row2 = in2.get(i),
        y9 = row2 ? go(row2[0] + row2[1] / 2) : LN2.top,
        yy = ty + (y9 - ty) * e,
        xx = cx + (LN2.cx - cx) * e + (q % 2 ? 1 : -1) * Math.ceil(q / 2) * 16 * Math.sin(p * Math.PI);
      g.globalAlpha = Math.min(1, p * 5);
      parSign(xx, yy, 17, C.guide);
      if (!q && Math.abs(yy - named) > 20 && (named = yy)) write(lawN2(DATA.docs[i][0]), xx + 14, yy + 4, { z: 12.5, b: 1, w: 210 });
      g.globalAlpha = 1;
    }
  }
  /* From the EU to the laws that refer to its rules, in the year the rules are from */
  function euStream(X, ex, ty, go) {
    const E = euIn(),
      w = (S.to - S.from) * 0.08,
      in2 = new Map();
    for (const r of LN2.R) in2.set(r[3][0], r);
    const L = E.slice(firstAt(E, X.t), firstAt(E, X.t + w)).filter((c) => in2.has(c[1])),
      st2 = Math.max(1, Math.ceil(L.length / 14));
    L.forEach((c) => {
      if ((c[1] * 31 + Math.floor(c[0])) % st2) return;
      const r = in2.get(c[1]),
        p = 1 - (c[0] - X.t) / w,
        u = 1 - p,
        x1 = LN2.cx + r[2] / 2 + 8,
        y1 = go(r[0] + r[1] / 2),
        mx = x1 + 90 + (c[1] % 60),
        x = u * u * ex + 2 * u * p * mx + p * p * x1,
        y = u * u * ty + 2 * u * p * (ty + (y1 - ty) * 0.45) + p * p * y1;
      g.globalAlpha = Math.min(1, p * 5, 1);
      parSign(x, y, clamp(9 + Math.sqrt(c[2]) * 2, 10, 20), C.skole);
      g.globalAlpha = 1;
    });
  }
  /* The card beside the stack follows the lens */
  function lensCard() {
    const c = $("lensc");
    if (!LN2?.card) {
      c.hidden = true;
      return;
    }
    const f = LN2.foc,
      X = LN2.X,
      key = (f ? f[3][0] : "-") + "|" + A.id + "|" + S.from + "|" + (playing ? Math.floor(S.t / 60) : S.t) + "|" + X.L.length;
    c.hidden = false;
    if (key === lensKey) return;
    lensKey = key;
    const li = (i, w) =>
      el(
        "li",
        {},
        el("button", { type: "button", class: "lnk", onclick: () => lensTo(i) }, lawN2(DATA.docs[i][0])),
        el("span", { class: "soft" }, " " + w),
      );
    if (!f) {
      const top3 = [...X.n]
        .filter(([i]) => LN2.R.some((r) => r[3][0] === i))
        .sort((a, b) => b[1] - a[1])
        .slice(0, 5);
      c.replaceChildren(
        ...[
          el(
            "p",
            { class: "soft" },
            "Pek på tårnet eller rull med hjulet for å se lovene én for én. Hvert felt på streken er en paragraf.",
          ),
          X.born.length ? el("h3", {}, "Nye lover (" + nf(X.born.length) + ")") : null,
          X.born.length
            ? el(
                "ul",
                {},
                X.born.slice(0, 5).map((i) => li(i, short(lawDay(i)))),
              )
            : null,
          top3.length ? el("h3", {}, "Mest endret i perioden") : null,
          top3.length
            ? el(
                "ul",
                {},
                top3.map(([i, n]) => li(i, nf(n) + (n === 1 ? " endring" : " endringer"))),
              )
            : null,
          ...(() => {
            const E = LN2.R.filter((r) => euN(r[3][0])).sort((a, b) => euN(b[3][0]) - euN(a[3][0]));
            return E.length
              ? [
                  el("h3", {}, nf(E.length) + (E.length === 1 ? " lov" : " lover") + " viser til EU-regler"),
                  el(
                    "ul",
                    {},
                    E.slice(0, 3).map((r) => li(r[3][0], nf(euN(r[3][0])) + (euN(r[3][0]) === 1 ? " regel" : " regler"))),
                  ),
                ]
              : [];
          })(),
          el("p", { class: "soft" }, "Pek på et departement for å se lovene det har ansvaret for."),
        ].filter(Boolean),
      );
      return;
    }
    const l = f[3],
      i = l[0],
      d = DATA.docs[i],
      k = X.k,
      row = surf("lover").rows.find((r) => r.i === i),
      CH = LCH()
        .filter((q) => q[1] === i && q[0] >= S.from && q[0] <= S.t)
        .reverse(),
      mxs = Math.max(...l[3], 1),
      b0 = l[3].findIndex((v) => v > 0),
      gw = l[3][b0] && k > b0 ? (l[3][k] / l[3][b0] - 1) * 100 : null,
      ns = "http://www.w3.org/2000/svg",
      sv = document.createElementNS(ns, "svg");
    sv.setAttribute("viewBox", "0 0 280 44");
    sv.setAttribute("role", "img");
    sv.setAttribute("aria-label", "Antall paragrafer for hvert år fra 2013 til 2026: " + l[3].join(", "));
    l[3].forEach((v, j) => {
      const r = document.createElementNS(ns, "rect"),
        h = v > 0 ? Math.max(2, (v / mxs) * 42) : 0;
      for (const [a, b] of [
        ["x", j * 20],
        ["y", 44 - h],
        ["width", 16],
        ["height", h],
        ["rx", 1.5],
      ])
        r.setAttribute(a, b);
      r.setAttribute("class", j === k ? "on" : "");
      sv.append(r);
    });
    c.replaceChildren(
      ...[
        el("p", { class: "soft" }, d[2] >= 0 ? depName(d[2]) : "Uten departement"),
        el("h2", {}, lawN2(l[1])),
        el(
          "ul",
          { class: "lf" },
          [
            [nf(l[3][k]), "paragrafer"],
            [nf(DATA.wc[i] || 0), "ord"],
            [nf(row?.size || 0), "bygger på den"],
            [nf(euN(i)), "EU-regler"],
          ].map(([a, b]) => el("li", {}, el("b", {}, a), el("span", {}, b))),
        ),
        el(
          "h3",
          {},
          "Paragrafer, 2013 til 2026" + (gw != null && Math.abs(gw) >= 0.5 ? " (" + (gw > 0 ? "+" : "−") + nf(Math.abs(gw)) + " %)" : ""),
        ),
        sv,
        el("h3", {}, "Endringer siden " + short(S.from) + " (" + nf(CH.length) + ")"),
        CH.length
          ? el(
              "ul",
              {},
              CH.slice(0, 4).map((q) =>
                el(
                  "li",
                  {},
                  el("b", {}, say(q[0])),
                  el(
                    "span",
                    { class: "soft" },
                    actW(q[2]) ? " ved " + actW(q[2]) : "",
                    q[3] === 1 ? ". Skrevet inn av regjeringen eller departementet" : "",
                  ),
                ),
              ),
            )
          : el("p", { class: "soft" }, "Ingen i perioden."),
        CH.length > 4 ? el("p", { class: "soft" }, "og " + nf(CH.length - 4) + " til") : null,
        el(
          "div",
          { class: "acts" },
          el("button", { type: "button", class: "pri", onclick: () => openWin(row) }, "Se alle detaljer"),
          el(
            "button",
            {
              type: "button",
              class: "btn",
              onclick: () => {
                LF = null;
                wake();
              },
            },
            "Lukk lupen",
          ),
        ),
      ].filter(Boolean),
    );
  }
  function lensTo(i) {
    const r = LN2.R.find((r) => r[3][0] === i);
    if (!r) {
      const q = surf("lover").rows.find((r) => r.i === i);
      if (q) openWin(q);
      return;
    }
    LF = r[0] + r[1] / 2;
    wake();
  }
  function lensStep(n) {
    if (!LN2?.R.length) return;
    const i = LN2.foc ? LN2.R.indexOf(LN2.foc) : n > 0 ? -1 : LN2.R.length,
      r = LN2.R[clamp(i + n, 0, LN2.R.length - 1)];
    LF = r[0] + r[1] / 2;
    wake();
  }
  /* Under the pointer the line is found where it is drawn */
  const stackAt = (x, y) => {
    if (!LN2) return null;
    const h = LN2.labs.find((h) => x >= h[0] && x <= h[0] + h[2] && y >= h[1] && y <= h[1] + h[3]);
    if (h && h[4].d >= 0)
      return {
        id: "st" + h[4].d,
        ghost: 1,
        dep: h[4].d,
        name: depName(h[4].d) + ": " + nf(h[4].v.length) + " lover, " + nf(h[4].n) + " endringer. Trykk for detaljer.",
      };
    if (Math.abs(x - LN2.cx) > LN2.mw / 2 + 12 || y < LN2.top - 4) return null;
    const s = stackRows.find((s) => y >= s[0] && y < s[0] + s[1]);
    return s ? surf("lover").rows.find((r) => r.i === s[3][0]) || null : null;
  };
  $("pic").addEventListener("pointermove", (e) => {
    if (!A || !isStack() || !LN2 || e.pointerType === "touch") return;
    const b = $("pic").getBoundingClientRect(),
      x = e.clientX - b.left,
      y = e.clientY - b.top,
      hh = LN2.labs.find((h) => x >= h[0] && x <= h[0] + h[2] && y >= h[1] && y <= h[1] + h[3]),
      ld = hh ? hh[4].d : null;
    if (ld !== LD) {
      LD = ld;
      if (ld != null) LF = null;
      wake();
    }
    if (Math.abs(x - LN2.cx) < LN2.mw / 2 + 12 && y >= LN2.top - 4 && y <= LN2.bot + 4) {
      LF = clamp(y, LN2.top, LN2.bot);
      wake();
    }
  });
  let wheelN = 0;
  $("pic").addEventListener(
    "wheel",
    (e) => {
      if (!A || !isStack() || !LN2?.R.length || e.ctrlKey) return;
      e.preventDefault();
      wheelN += e.deltaMode ? e.deltaY * 30 : e.deltaY;
      const n = Math.trunc(wheelN / 30);
      if (n) {
        wheelN -= n * 30;
        lensStep(clamp(n, -6, 6));
      }
    },
    { passive: false },
  );
  $("pic").addEventListener(
    "keydown",
    (e) => {
      if (!isStack()) return;
      const n = { ArrowDown: 1, ArrowUp: -1, PageDown: 10, PageUp: -10 }[e.key];
      if (n) {
        e.preventDefault();
        e.stopImmediatePropagation();
        lensStep(n);
      } else if (e.key === "Enter" && LN2?.foc) {
        e.preventDefault();
        e.stopImmediatePropagation();
        const r = surf("lover").rows.find((r) => r.i === LN2.foc[3][0]);
        if (r) openWin(r);
      } else if (e.key === "Escape" && LF != null) {
        LF = null;
        wake();
      }
    },
    true,
  );
  /* ---- One kommune, locked: the choice stays on every surface and at the next visit, and the surface «Kommune» becomes that kommune's own desk. ---- */
  let KMD = null,
    KMX = {},
    deskKey = "";
  const lockR = () => (store.lock ? KS.rows.find((r) => r.id === "k" + store.lock) || null : null),
    isDesk = () => A.id === "min" && A.views[S.view][1] === "desk",
    ctx0 = () => (store.lock ? { place: store.lock } : {}),
    kmOf = (c) => KMX[c.slice(0, 2)]?.[c] || null,
    TIC = [
      "aud",
      "book",
      "child",
      "cane",
      "hand",
      "child",
      "home",
      "aud",
      "tema",
      "coin",
      "send",
      "cloud",
      "tema",
      "star",
      "warn",
      "bulb",
      "coin",
      "org",
    ],
    PLW = [
      "blant de laveste på samme størrelse",
      "lavere enn de fleste på samme størrelse",
      "omtrent som de fleste på samme størrelse",
      "høyere enn de fleste på samme størrelse",
      "blant de høyeste på samme størrelse",
    ],
    SZ = (z) =>
      ({
        0: "under 3 000 innbyggere",
        1: "3 000 til 9 999 innbyggere",
        2: "10 000 til 19 999 innbyggere",
        3: "20 000 til 49 999 innbyggere",
        4: "50 000 innbyggere eller flere",
      })[z];
  async function getKm(c) {
    KMD ||= await getF("km.json");
    const k = c.slice(0, 2);
    KMX[k] ||= await getF("km-" + k + ".json");
    return KMX[k][c];
  }
  function lockTo(code, stay) {
    if (code) store.lock = code;
    else delete store.lock;
    delete store.wide;
    CTX = { ...CTX };
    if (code) CTX.place = code;
    else delete CTX.place;
    HOME = code ? "k" + code : "";
    const s = $("lock");
    if (s) {
      s.value = code || "";
      s.closest("label").classList.toggle("on", !!code);
    }
    if (!stay) {
      sel = null;
      deskKey = "";
      $("dlg").open && $("dlg").close();
      goMin(code);
    } else goMin(code, 1);
    navMark();
    keep();
    if (!stay)
      toast(
        code ? komName(code) + " er låst. Alt du åpner nå, handler om denne kommunen." : "Du ser alle kommuner igjen.",
        ...(code ? [el("button", { type: "button", onclick: () => lockTo("") }, "Lås opp")] : []),
      );
  }
  /* The rules a kommune has to follow: those its services rest on, those with possible duties for kommuner, its own regulations, and the guidance to them. */
  let RELV = null;
  const relv = (i) => {
    if (!RELV) {
      const D = DATA.docs;
      RELV = new Set();
      surf("tjenester").rows.forEach((r) => {
        if (r.kind === 0 || r.kind === 2) r.base.forEach((d) => RELV.add(d));
      });
      for (const k in KOM.duty) RELV.add(+k);
      const g = [];
      DATA.links.forEach(([a, b]) => {
        if (D[a][1] === 2 && RELV.has(b)) g.push(a);
        if (D[b][1] === 2 && RELV.has(a)) g.push(b);
      });
      g.forEach((x) => RELV.add(x));
      D.forEach((d, j) => {
        if (d[1] === 3) {
          const q = DATA.services.find((q) => q[4] === d[4].split(":")[1]);
          if (q && q[2] !== "stat" && q[2] !== "fylkeskommune") RELV.add(j);
        }
      });
    }
    return RELV.has(i);
  };
  function placeRow(r) {
    const L = r.i != null ? [r.i] : typeof r.doc === "number" ? [r.doc] : r.doc?.i != null ? [r.doc.i] : r.base || [];
    return L.some(relv) || !!r.places?.has(komAt(S.place));
  }
  const comeBy = () =>
    (comeBy.m ||= DATA.coming.reduce(
      (m, c) => (c[0] != null && c[0] > TODAY && (m.get(c[1]) || m.set(c[1], []).get(c[1])).push(c[0]), m),
      new Map(),
    ));
  /* One topic, put together from the figures, the services, the rules and what is coming */
  function topic(k, c) {
    const T = KMD.t[k],
      V = surf("tjenester").rows,
      i = komAt(c),
      pg = new Set(KOM.page[i]),
      fm = new Set(KOM.form[i]),
      at = new Map(KOM.stid.map((s, j) => [s, j])),
      sv = V.map((r, j) => [r, at.get(DATA.services[j][4])])
        .filter(([r]) => r.kind !== 3 && r.kind !== 1 && T.area.includes(r.area))
        .map(([r, j]) => [r, j != null && pg.has(j) ? "Nettside" : j != null && fm.has(j) ? "Skjema" : "", j]),
      rules = [...new Set([...T.laws, ...sv.flatMap(([r]) => r.base)])],
      own = KOM.law[i].filter(([d]) => rules.includes(d)),
      com = rules.filter((d) => comeBy().has(d)).sort((a, b) => Math.min(...comeBy().get(a)) - Math.min(...comeBy().get(b)));
    return { T, sv, rules, own, com };
  }
  const fdef = (id) => KOM.fig.find((f) => f[0] === id),
    fval = (id, v) => {
      const f = fdef(id);
      return v == null
        ? "–"
        : nf(v, f[6]) + (f[5] ? " " + f[5] : /tusen/i.test(f[1] + f[2]) ? "" : f[1].includes("kr") || /kroner/i.test(f[2]) ? " kr" : "");
    },
    f5 = (M, id) => {
      const q = M.f[id];
      return q?.[4] ?? null;
    },
    secs = (L) =>
      L.length
        ? el(
            "span",
            { class: "soft" },
            " ",
            L.flatMap(([d, n], j) => [j ? ", " : "", wbtn(lawN2(DATA.docs[d][0]) + " " + parN(n), { t: "law", k: WK(0, DATA.docs[d]) })]),
          )
        : null,
    claim = (c) => [c[0], secs(c[1])];
  /* Own figure among kommuner of the same size: the pale band holds four of five, the strong band the half in the middle, the line is the one in the middle */
  function strip(M, id) {
    const s = KMD.f[id].s[M.z],
      v = f5(M, id),
      c = KMD.f[id].c;
    if (!s || v == null) return null;
    const P = [s[0], s[4], v, ...(c != null ? [c] : [])],
      lo = Math.min(...P),
      hi = Math.max(...P),
      pad = (hi - lo) * 0.06 || 1,
      X = (x) => ((x - lo + pad) / (hi - lo + 2 * pad)) * 100,
      ns = "http://www.w3.org/2000/svg",
      g = document.createElementNS(ns, "svg"),
      add2 = (t, a, cl2) => {
        const e = document.createElementNS(ns, t);
        for (const k in a) e.setAttribute(k, a[k]);
        e.setAttribute("class", cl2);
        g.append(e);
      };
    g.setAttribute("class", "strip");
    g.setAttribute("role", "img");
    g.setAttribute(
      "aria-label",
      fval(id, v) + ". Den i midten av kommuner på samme størrelse har " + fval(id, s[2]) + (c != null ? ". Landet: " + fval(id, c) : ""),
    );
    add2("rect", { x: X(s[0]) + "%", y: 7, width: Math.max(1, X(s[4]) - X(s[0])) + "%", height: 4, rx: 2 }, "s1");
    add2("rect", { x: X(s[1]) + "%", y: 6, width: Math.max(1, X(s[3]) - X(s[1])) + "%", height: 6, rx: 2 }, "s2");
    add2("rect", { x: X(s[2]) + "%", y: 3, width: 1.5, height: 12 }, "s3");
    add2("circle", { cx: X(v) + "%", cy: 9, r: 5 }, "s4");
    return g;
  }
  function spark(M, id) {
    const a = M.f[id]?.[2] || [],
      b = KMD.f[id].cy,
      ok = a.filter((v) => v != null);
    if (ok.length < 2) return null;
    const all = [...ok, ...b.filter((v) => v != null)],
      lo = Math.min(...all),
      hi = Math.max(...all),
      X = (j) => 4 + j * 28,
      Y = (v) => 24 - ((v - lo) / (hi - lo || 1)) * 20,
      ns = "http://www.w3.org/2000/svg",
      g = document.createElementNS(ns, "svg");
    g.setAttribute("viewBox", "0 0 120 28");
    g.setAttribute("class", "spk");
    g.setAttribute("role", "img");
    g.setAttribute("aria-label", "2021 til 2025: " + a.map((v) => fval(id, v)).join(", "));
    for (const [L, c] of [
      [b, "p2"],
      [a, "p1"],
    ]) {
      const p = document.createElementNS(ns, "polyline");
      p.setAttribute(
        "points",
        L.map((v, j) => (v == null ? null : X(j) + "," + Y(v)))
          .filter(Boolean)
          .join(" "),
      );
      p.setAttribute("class", c);
      g.append(p);
    }
    return g;
  }
  const oval = (o, d) => (o[1] == null ? "–" : typeof o[1] === "number" ? nf(o[1], 1) + (d[6] ? " " + d[6] : "") : String(o[1]));
  /* What stands out: a program picks the figures furthest from the middle of the size group, at most one from each topic */
  function standOut(M) {
    const L = [];
    KMD.t.forEach((T, k) => {
      let b = null;
      for (const id of T.f) {
        const q = M.f[id],
          s = KMD.f[id].s[M.z],
          v = f5(M, id);
        if (!q || q[3] || v == null || !s || !(q[0] === 0 || q[0] === 4)) continue;
        const d = Math.abs(v - s[2]) / (s[3] - s[1] || Math.abs(s[2]) || 1) + (KMD.f[id].h ? 1 : 0);
        if (!b || d > b.d) b = { d, id, k, v, s, hi: q[0] === 4 };
      }
      if (b) L.push(b);
    });
    return L.sort((a, b) => b.d - a.d);
  }
  function deskDraw() {
    const B = $("desk"),
      on = isDesk();
    B.hidden = !on;
    $("app").classList.toggle("notime", !!A.notime || on);
    $("stage").classList.toggle("dsk", on);
    $("app").classList.toggle("onde", on);
    if (!on) return;
    const c = store.lock,
      r = lockR();
    if (!r) {
      deskKey = "";
      B.replaceChildren(
        el(
          "div",
          { class: "dkp" },
          el("h2", {}, "Hvilken kommune jobber du med?"),
          el("p", { class: "soft" }, "Velg den én gang. Da handler alle flatene om den, også neste gang du kommer hit."),
          lockSel("lock2"),
        ),
      );
      return;
    }
    const M = kmOf(c);
    if (!M || !KMD) {
      B.replaceChildren(el("p", { class: "soft", role: "status" }, "Henter " + r.name + " …"));
      getKm(c)
        .then(() => {
          deskKey = "";
          if (isDesk()) {
            deskDraw();
            figures();
          }
        })
        .catch(() => B.replaceChildren(el("p", {}, "Tallene for kommunen kom ikke fram. Last siden på nytt.")));
      return;
    }
    if (cards(B, M, c)) return;
    if (deskKey === c) return;
    deskKey = c;
    const i = komAt(c),
      so = standOut(M).slice(0, 6),
      T2 = KMD.t.map((_, k) => topic(k, c)),
      hv = KOM.law[i],
      svN = new Set([...KOM.page[i], ...KOM.form[i]]).size,
      own = new Map(hv),
      all = [...new Set(T2.flatMap((t) => t.com))].sort((a, b) => (own.get(b) || 0) - (own.get(a) || 0) || docRow(b).size - docRow(a).size),
      nyt = all.filter((d) =>
        comeBy()
          .get(d)
          .some((x) => x <= num("2027-01-31")),
      ),
      near = nyt.length ? nyt : all,
      op = (k, tab) => openWin({ t: "tema", k, c, tab }),
      g = M.g;
    B.replaceChildren(
      el(
        "header",
        { class: "dkh" },
        el("h2", {}, r.name),
        el(
          "p",
          { class: "soft" },
          [r.fylke, nf(r.people) + " innbyggere", "sammenlignes med kommuner med " + SZ(M.z)].filter(Boolean).join(" · "),
        ),
      ),
      el(
        "p",
        { class: "soft tipl" },
        "Kryss av i tabellen under for å velge hva bildet skal vise. Trykk på noe for å se detaljene til høyre.",
      ),
      el(
        "div",
        { class: "dk3" },
        el(
          "section",
          { class: "dkc" },
          el("h3", {}, "Dette skiller seg ut"),
          el("p", { class: "soft" }, "Tallene som ligger lengst fra midten av kommuner på samme størrelse. Et avvik er ikke en feil."),
          so.length
            ? el(
                "ul",
                {},
                so.map((q) => {
                  const a = KMD.f[q.id][q.hi ? "h" : "l"];
                  return el(
                    "li",
                    {
                      class: "hit",
                      onclick: (e) => {
                        if (!e.target.closest("a,button")) op(q.k);
                      },
                    },
                    el(
                      "button",
                      { type: "button", class: "dkr", onclick: () => op(q.k) },
                      el("span", {}, fdef(q.id)[1]),
                      strip(M, q.id),
                      el("b", {}, fval(q.id, q.v)),
                    ),
                    el("p", { class: "soft" }, up1(PLW[M.f[q.id][0]]) + ". Midten er " + fval(q.id, q.s[2]) + "."),
                    a
                      ? el(
                          "div",
                          { class: "kq" },
                          kib("Forslag fra KI til spørsmål. Ikke kontrollert.", KMD.t[q.k].mark),
                          el("span", {}, a[0][0]),
                        )
                      : null,
                  );
                }),
              )
            : el("p", {}, "Ingen tall ligger blant de høyeste eller laveste."),
        ),
        el(
          "section",
          { class: "dkc" },
          el("h3", {}, nyt.length ? "Endres i januar (" + nf(nyt.length) + ")" : "Endres framover (" + nf(all.length) + ")"),
          el("p", { class: "soft" }, "Regler bak kommunale tjenester. De " + r.name + " har egne forskrifter etter, står først."),
          el(
            "ul",
            {},
            near
              .slice(0, 7)
              .map((d) =>
                el(
                  "li",
                  {},
                  wbtn(lawN2(DATA.docs[d][0]), { t: "law", k: WK(0, DATA.docs[d]), tab: "kommer" }),
                  el(
                    "span",
                    { class: "soft" },
                    " " +
                      say(Math.min(...comeBy().get(d))) +
                      (own.get(d) ? " · " + nf(own.get(d)) + (own.get(d) === 1 ? " egen forskrift" : " egne forskrifter") : ""),
                  ),
                ),
              ),
          ),
          el(
            "button",
            { type: "button", class: "btn", onclick: () => openWin({ t: "kmreg", c, tab: "kommer" }) },
            "Se alle (" + nf(all.length) + ")",
          ),
        ),
        el(
          "section",
          { class: "dkc" },
          el("h3", {}, "Penger fra staten i 2027"),
          g[0] != null ? el("p", { class: "big" }, nf(g[0] / 1000, g[0] < 1e5 ? 1 : 0) + " mill. kr") : el("p", {}, "Ikke i dataene."),
          g[0] != null
            ? el(
                "ul",
                {},
                el("li", {}, "Per innbygger: ", el("b", {}, nf(g[2]) + " kr")),
                el("li", {}, "Endret av Stortinget: ", el("b", {}, (g[1] >= 0 ? "+" : "−") + nf(Math.abs(g[1] / 1000), 1) + " mill. kr")),
                el("li", {}, "ROBEK, registeret over kommuner i ubalanse: ", el("b", {}, M.rb ? "står på listen" : "står ikke på listen")),
                M.b
                  ? el(
                      "li",
                      {},
                      "Vedlikehold av egne bygg i " + M.b[0] + ": ",
                      el("b", {}, nf(M.b[2]) + " kr per m²"),
                      el("span", { class: "soft" }, " Landet uten Oslo: " + nf(M.b[3]) + " kr"),
                    )
                  : null,
              )
            : null,
          g[3] ? out(g[3], "Rundskrivet fra departementet") : null,
          el("h3", {}, "Egne regler og tjenester"),
          el(
            "div",
            { class: "two3" },
            el(
              "button",
              { type: "button", class: "bigb", onclick: () => openWin({ t: "kmreg", c }) },
              el("b", {}, nf(DATA.kom.m.local[c] ? DATA.kom.m.local[c][Object.keys(DATA.kom.m.local[c]).sort().pop()] : 0)),
              "lokale forskrifter",
            ),
            el("button", { type: "button", class: "bigb", onclick: () => kindSet(1) }, el("b", {}, nf(svN)), "tjenester funnet"),
          ),
        ),
      ),
      el("h3", { class: "dkt" }, "Alle temaene"),
      el(
        "p",
        { class: "soft lg" },
        el("i", { class: "l4" }),
        r.name,
        el("i", { class: "l3" }),
        "Den i midten",
        el("i", { class: "l2" }),
        "Halvparten ligger her",
        el("i", { class: "l1" }),
        "Fire av fem ligger her",
      ),
      el(
        "div",
        { class: "dkg" },
        KMD.t.map((T, k) => {
          const q = T2[k],
            F = [...T.f]
              .filter((id) => f5(M, id) != null && KMD.f[id].s[M.z])
              .sort(
                (a, b) =>
                  Math.abs((M.f[b][0] < 0 ? 2 : M.f[b][0]) - 2) - Math.abs((M.f[a][0] < 0 ? 2 : M.f[a][0]) - 2) ||
                  (KMD.f[b].h ? 1 : 0) - (KMD.f[a].h ? 1 : 0),
              )
              .slice(0, 3),
            fnd = q.sv.filter((s) => s[1]).length;
          return el(
            "button",
            { type: "button", class: "dkc tl", "data-k": k, onclick: () => op(k) },
            el("span", { class: "th" }, ico(TIC[k], 18), el("b", {}, T.n)),
            ...F.map((id) => el("span", { class: "fg" }, el("span", {}, fdef(id)[1]), el("b", {}, fval(id, f5(M, id))), strip(M, id))),
            el(
              "span",
              { class: "ft" },
              [
                T.f.length + " tall",
                q.sv.length && svN ? nf(fnd) + " av " + nf(q.sv.length) + " tjenester funnet" : null,
                q.com.length ? nf(q.com.length) + (q.com.length === 1 ? " regel endres" : " regler endres") : null,
              ]
                .filter(Boolean)
                .join(" · "),
            ),
          );
        }),
      ),
    );
  }
  const lockSel = (id) =>
    el(
      "select",
      { class: "f", id, "aria-label": "Lås til en kommune", onchange: (e) => lockTo(e.target.value) },
      el("option", { value: "" }, id === "lock" ? "Alle kommuner" : "Velg kommune"),
      KS.rows
        .filter((r) => r.level === "k")
        .sort((a, b) => a.name.localeCompare(b.name, "nb"))
        .map((r) => el("option", { value: r.code, selected: store.lock === r.code ? "" : null }, r.name)),
    );
  const figBox = (id, M, T, code, plain) => {
    const f = fdef(id),
      m = M.f[id],
      v = f5(M, id),
      s = KMD.f[id].s[M.z],
      hi = m?.[0] >= 3,
      lo = m?.[0] >= 0 && m[0] <= 1,
      ask = hi ? KMD.f[id].h : lo ? KMD.f[id].l : null;
    return el(
      "section",
      { class: "fgr" },
      el("div", { class: "fgh" }, el("h4", {}, f[2]), el("b", {}, fval(id, v))),
      el(
        "div",
        { class: "fgs" },
        el(
          "div",
          {},
          strip(M, id),
          el(
            "p",
            { class: "soft" },
            v == null
              ? "Kommunen har ikke tall for dette."
              : [
                  m[0] >= 0 ? up1(PLW[m[0]]) : null,
                  s ? "midten er " + fval(id, s[2]) : null,
                  KMD.f[id].c != null ? "landet " + fval(id, KMD.f[id].c) : null,
                ]
                  .filter(Boolean)
                  .join(", ") +
                  ". Tall for " +
                  f[7] +
                  ". ",
            m?.[3] ? "Tallet kan være feil rapportert. " : "",
            out(KMD.f[id].u.replace("{code}", code), "SSB, tabell " + f[8]),
          ),
        ),
        plain ? null : el("div", {}, spark(M, id), spark(M, id) ? el("p", { class: "soft" }, "2021–2025. Stiplet er landet.") : null),
      ),
      ask
        ? el(
            "div",
            { class: "kq" },
            kib("Forslag fra KI. Ikke kontrollert.", T.mark),
            el(
              "div",
              {},
              ask.map((c) => el("p", {}, claim(c))),
            ),
          )
        : null,
    );
  };
  /* The deep study of one topic in one kommune */
  Object.assign(WT2, {
    async tema(x) {
      const M = await getKm(x.c),
        T = KMD.t[x.k],
        q = topic(x.k, x.c),
        nm = komName(x.c),
        O = M.o.filter((o) => KMD.o[o[0]][2] === x.k),
        fnd = q.sv.filter((s) => s[1]),
        not = q.sv.filter((s) => !s[1]);
      if (!KLINK)
        try {
          KLINK = await getF("kom-lenker.json");
        } catch {
          KLINK = {};
        }
      let lok = [];
      try {
        const L = (await getF("lok-" + x.c.slice(0, 2) + ".json"))[x.c] || [],
          R = new Set(q.rules);
        lok = L.filter((l) => l[3].some((b) => R.has(docOf(b[0]))));
      } catch {}
      const fig = (id) => figBox(id, M, T, x.c);
      return {
        r: null,
        A,
        type: nm,
        name: T.n,
        sub: T.cov,
        ai: null,
        facts: [
          ["Tall", nf(T.f.length)],
          ["Tjenester funnet", nf(fnd.length) + " av " + nf(q.sv.length)],
          ["Lokale forskrifter", nf(lok.length)],
          ["Regler bak", nf(q.rules.length)],
          ["Regler som endres", nf(q.com.length)],
        ],
        go: [],
        raw: {
          kommune: nm,
          tema: T.n,
          tall: T.f.map((id) => ({
            hva: fdef(id)[2],
            aar: [2021, 2022, 2023, 2024, 2025],
            verdier: M.f[id]?.[2],
            enhet: fdef(id)[5],
            midt_i_storrelsesgruppen: KMD.f[id].s[M.z]?.[2],
            landet: KMD.f[id].c,
            kilde: KMD.f[id].u.replace("{code}", x.c),
          })),
          utsikter: O.map((o) => ({ hva: KMD.o[o[0]][0], verdi: o[1], periode: o[2] })),
          tjenester: q.sv.map((s) => ({ navn: s[0].name, funnet: s[1] || "ikke funnet" })),
          lokale_forskrifter: lok.map((l) => l[0]),
        },
        tabs: [
          [
            "tall",
            "Tallene",
            T.f.length,
            [
              el("p", { class: "soft" }, "Sammenlignet med kommuner med " + SZ(M.z) + ". Tallene er SSBs. Spørsmålene er forslag fra KI."),
              ...T.f.map(fig),
            ],
          ],
          [
            "avgjor",
            "Hva dere avgjør",
            T.dec.length,
            [
              el(
                "div",
                { class: "aih" },
                kib("Skrevet av KI fra lovene. Ikke kontrollert.", T.mark),
                el("h3", {}, "Dette kan kommunestyret avgjøre"),
              ),
              el("p", { class: "soft" }, T.mark + " Gjelder alle kommuner."),
              el(
                "ul",
                { class: "wl" },
                T.dec.map((c) => el("li", {}, claim(c))),
              ),
            ],
          ],
          [
            "vei",
            "Veivalg",
            T.ways.length,
            [
              el("div", { class: "aih" }, kib("Forslag fra KI. Ikke kontrollert.", T.mark), el("h3", {}, "Ulike veier å gå")),
              el("p", { class: "soft" }, "Forslag fra KI, ikke validert. De gjelder alle kommuner og er ikke laget for " + nm + " alene."),
              ...T.ways.map((w) =>
                el(
                  "section",
                  { class: "way" },
                  ...w[0].map((c) => el("h4", {}, claim(c))),
                  el(
                    "div",
                    { class: "two2" },
                    el(
                      "div",
                      {},
                      el("b", {}, "For"),
                      el(
                        "ul",
                        { class: "wl" },
                        w[1].map((c) => el("li", {}, claim(c))),
                      ),
                    ),
                    el(
                      "div",
                      {},
                      el("b", {}, "Mot"),
                      el(
                        "ul",
                        { class: "wl" },
                        w[2].map((c) => el("li", {}, claim(c))),
                      ),
                    ),
                  ),
                ),
              ),
            ],
          ],
          q.sv.length
            ? [
                "tj",
                "Tjenester",
                q.sv.length,
                [
                  el(
                    "p",
                    { class: "soft" },
                    "KI har koblet sidene til tjenestene. «Ikke funnet» betyr at vi ikke har funnet den, ikke at den mangler.",
                  ),
                  el("h3", {}, "Funnet hos " + nm + " (" + nf(fnd.length) + ")"),
                  ulist(
                    fnd,
                    (s) => [
                      wbtn(s[0].name, specOf(s[0])),
                      " ",
                      KLINK[x.c]?.[s[2]] ? out(KLINK[x.c][s[2]], s[1]) : el("span", { class: "soft" }, s[1]),
                    ],
                    60,
                  ),
                  el("h3", {}, "Ikke funnet (" + nf(not.length) + ")"),
                  ulist(not, (s) => wbtn(s[0].name, specOf(s[0])), 20),
                ],
              ]
            : null,
          [
            "regler",
            "Regler",
            q.rules.length,
            [
              el("h3", {}, "Kommunens egne forskrifter (" + nf(lok.length) + ")"),
              ulist(lok, (l) => [out("https://lovdata.no/dokument/" + l[2], l[0]), el("span", { class: "soft" }, " " + dn(l[1]))], 15),
              el("h3", {}, "Lover og forskrifter bak (" + nf(q.rules.length) + ")"),
              ulist(
                [...q.rules].sort((a, b) => docRow(b).size - docRow(a).size),
                (d) => [
                  wbtn(DATA.docs[d][0], specOf(docRow(d))),
                  KOM.duty[d]
                    ? el(
                        "span",
                        { class: "soft" },
                        " " + nf(KOM.duty[d]) + (KOM.duty[d] === 1 ? " mulig plikt" : " mulige plikter") + " for kommuner",
                      )
                    : null,
                ],
                30,
              ),
            ],
          ],
          q.com.length
            ? [
                "kommer",
                "Det som kommer",
                q.com.length,
                [
                  ulist(
                    q.com,
                    (d) => [
                      wbtn(DATA.docs[d][0], { t: "law", k: WK(0, DATA.docs[d]), tab: "kommer" }),
                      el(
                        "span",
                        { class: "soft" },
                        " " +
                          [...new Set(comeBy().get(d))]
                            .sort((a, b) => a - b)
                            .slice(0, 3)
                            .map(say)
                            .join(", "),
                      ),
                    ],
                    60,
                  ),
                ],
              ]
            : null,
          O.length
            ? [
                "ut",
                "Utsikter og beredskap",
                O.length,
                [
                  el(
                    "ul",
                    { class: "wl" },
                    O.map((o) => {
                      const d = KMD.o[o[0]];
                      return el(
                        "li",
                        {},
                        d[0] + ": ",
                        el("b", {}, oval(o, d)),
                        el(
                          "span",
                          { class: "soft" },
                          " " +
                            (o[2] || "") +
                            (o[3] != null && typeof o[1] === "number" ? ". Landet: " + nf(o[3], 1) + (d[6] ? " " + d[6] : "") : "") +
                            ". ",
                        ),
                        d[7]
                          ? [wbtn(lawN2(DATA.docs[d[7][0]][0]) + " " + parN(d[7][1]), { t: "law", k: WK(0, DATA.docs[d[7][0]]) }), " "]
                          : null,
                        o[4] || d[4] ? out(o[4] || d[4], d[5] || "Kilden") : null,
                        d[3] ? el("p", { class: "soft" }, d[3]) : null,
                      );
                    }),
                  ),
                ],
              ]
            : null,
        ].filter(Boolean),
      };
    },
    async kmreg(x) {
      const nm = komName(x.c),
        i = komAt(x.c);
      await getKm(x.c);
      let L = [];
      try {
        L = (await getF("lok-" + x.c.slice(0, 2) + ".json"))[x.c] || [];
      } catch {}
      const own = new Map(KOM.law[i]),
        T2 = KMD.t.map((_, k) => topic(k, x.c)),
        com = [...new Set(T2.flatMap((t) => t.com))].sort(
          (a, b) => (own.get(b) || 0) - (own.get(a) || 0) || docRow(b).size - docRow(a).size,
        ),
        old = [...L].sort((a, b) => (a[1] < b[1] ? -1 : 1));
      return {
        r: null,
        A,
        type: nm,
        name: "Reglene i " + nm,
        go: [],
        facts: [
          ["Lokale forskrifter", nf(L.length)],
          ["Lover og forskrifter bak dem", nf(own.size)],
          ["Regler som endres", nf(com.length)],
        ],
        raw: { kommune: nm, lokale_forskrifter: L.map((l) => ({ navn: l[0], dato: l[1], kilde: "https://lovdata.no/dokument/" + l[2] })) },
        tabs: [
          [
            "lok",
            "Lokale forskrifter",
            L.length,
            [
              el("p", { class: "soft" }, "Kunngjort i Norsk Lovtidend, nyeste først. Noen kan være avløst av nyere."),
              ulist(L, (l) => [out("https://lovdata.no/dokument/" + l[2], l[0]), el("span", { class: "soft" }, " " + dn(l[1]))], 60),
            ],
          ],
          [
            "bak",
            "Lovene bak",
            own.size,
            [
              ulist(
                [...own].sort((a, b) => b[1] - a[1]),
                ([d, n]) => [
                  wbtn(DATA.docs[d][0], specOf(docRow(d))),
                  el("span", { class: "soft" }, " " + nf(n) + (n === 1 ? " forskrift" : " forskrifter")),
                ],
                60,
              ),
            ],
          ],
          [
            "kommer",
            "Det som kommer",
            com.length,
            [
              el(
                "p",
                { class: "soft" },
                "Vedtatte endringer i reglene bak kommunale tjenester. De kommunen har egne forskrifter etter, står først.",
              ),
              ulist(
                com,
                (d) => [
                  wbtn(DATA.docs[d][0], { t: "law", k: WK(0, DATA.docs[d]), tab: "kommer" }),
                  el(
                    "span",
                    { class: "soft" },
                    " " + say(Math.min(...comeBy().get(d))) + (own.get(d) ? " · " + nf(own.get(d)) + " egne forskrifter" : ""),
                  ),
                ],
                60,
              ),
            ],
          ],
          [
            "eldst",
            "Eldste egne",
            Math.min(20, old.length),
            [
              el("p", { class: "soft" }, "De eldste først. Spør om de fortsatt trengs."),
              ulist(old.slice(0, 20), (l) => [
                out("https://lovdata.no/dokument/" + l[2], l[0]),
                el("span", { class: "soft" }, " " + dn(l[1])),
              ]),
            ],
          ],
        ],
      };
    },
  });
  /* The figures in the left bar are the kommune's own when one is locked */
  function deskKpis() {
    const r = lockR(),
      c = r.code,
      m = DATA.kom.m,
      i = komAt(c),
      L = m.local[c],
      P = m.people[c]?.["2040"],
      sp = KOM.fig.findIndex((f) => f[0] === "sparepenger"),
      v = KOM.v[sp]?.[i];
    return [
      [nf(r.people), "innbyggere" + (P != null ? ", " + (P >= 0 ? "+" : "−") + nf(Math.abs(P), 1) + " % til 2040" : ""), null, "law"],
      [
        nf(m.old[c]["2040"], 1) + " %",
        "er 80 år eller eldre i 2040, " + nf(m.old[c]["2026"], 1) + " % i dag",
        Object.keys(m.old[c])
          .sort()
          .map((y) => m.old[c][y]),
        "svc",
      ],
      v != null ? [nf(v, 1) + " %", "i sparepenger, av inntektene i 2025", null, "in"] : ["0", "", null, "in"],
      [nf(L ? L[Object.keys(L).sort().pop()] : 0), "lokale forskrifter", null, "reg"],
      [nf(new Set([...KOM.page[i], ...KOM.form[i]]).size), "tjenester vi har funnet", null, "guide"],
    ];
  }
  const rowLink = (o) => {
    const s = specOf(o);
    return s.t === "row" && o.links?.[1] ? el("span", {}, wbtn(o.name, s), " ", out(o.links[1], "Kilden")) : wbtn(o.name, s);
  };
  const faultCard = (f) =>
    el(
      "section",
      { class: "card" },
      el(
        "div",
        { class: "aih" },
        kib("KI har funnet feilen. Ordene fra loven er hentet fra kilden.", "25. til 27. desember 2026"),
        el("h4", {}, wbtn(f.name, { t: "feil", k: +f.id.replace(/\D/g, "") })),
      ),
      el("p", {}, f.wrong),
      el("p", { class: "soft" }, "Forslag: " + f.fix),
      out(f.links[1], /lovdata/.test(f.links[1]) ? "Åpne stedet hos Lovdata" : "Åpne kilden"),
    );
  const kommuneTab = (r) => {
    if (!r.places || r.sol) return null;
    const P2 = [...r.places].map(([k, [no, n]]) => [DATA.kom.rows[k], no, n]),
      nm = P2.filter((x) => x[1] != null),
      lo = P2.filter((x) => x[2]).sort((a, b) => b[2] - a[2]);
    return [
      "kommuner",
      "Kommuner",
      P2.length,
      [
        nm.length
          ? [
              el("h3", {}, "Teksten nevner " + nf(nm.length) + (nm.length === 1 ? " kommune" : " kommuner")),
              el("p", {}, nm.map((x) => x[0][1] + " (" + parN(x[1]) + ")").join(", ")),
            ]
          : null,
        lo.length
          ? [
              el("h3", {}, nf(lo.reduce((n, x) => n + x[2], 0)) + " lokale forskrifter bygger på den"),
              ulist(lo, (x) => x[0][1] + ": " + nf(x[2]), 30),
            ]
          : null,
      ],
    ];
  };
  /* The whole form, page by page, as its owner has published it. A picture: nothing can be filled in or sent. */
  const drawn = async (i) => (await getF("skj-" + Math.floor(i / WD.per) + ".json"))[i % WD.per],
    LOOK = {
      3: "Kort svar",
      4: "Lengre svar",
      5: "Dato",
      6: "Klokkeslett",
      7: "Adresse",
      8: "Last opp fil",
      9: "Oppslag på person",
      10: "Oppslag på virksomhet",
      11: "Kart",
      12: "Et felt vi ikke kan tegne",
    };
  function fieldDraw(f) {
    const [k, l, h, b, o, ff] = f,
      tg = [
        b & 1 ? el("span", { class: "tg" }, "Må fylles ut") : null,
        b & 2 ? el("span", { class: "tg" }, "Vises bare ved visse svar") : null,
      ];
    if (k === 0) return el("h4", {}, l, tg[1]);
    if (k === 1 || k === 2)
      return el(
        "div",
        { class: k === 2 ? "note2" : "txt" },
        linesOf(l).map((t) => el("p", {}, t)),
        linesOf(h).map((t) => el("p", {}, t)),
        tg[1],
      );
    const top = [l || b ? el("p", {}, el("b", {}, l || "Felt uten navn"), tg) : null, h ? el("p", { class: "soft" }, h) : null];
    if (ff)
      return el(
        "div",
        { class: "grp" },
        top,
        k === 17 ? el("p", { class: "soft" }, "Kan fylles ut flere ganger") : null,
        ff.map(fieldDraw),
      );
    if (k >= 13 && k <= 15) {
      const li = (L) =>
        el(
          "ul",
          { class: k === 14 ? "many" : "one" },
          L.map((x) => el("li", {}, x)),
        );
      return el(
        "div",
        { class: "fld" },
        top,
        !o
          ? el("p", { class: "soft" }, "Skjemaet henter valgene selv.")
          : !o.length
            ? el("p", { class: "soft" }, "Skjemaet oppgir ingen valg.")
            : [
                li(o.slice(0, 12)),
                o.length > 12 ? el("details", {}, el("summary", {}, "Vis " + nf(o.length - 12) + " valg til"), li(o.slice(12))) : null,
              ],
      );
    }
    return el("div", { class: "fld" }, top, el("div", { class: "bx" + (k === 4 ? " tall" : "") }, LOOK[k] || LOOK[12]));
  }
  function formDraw(p, own) {
    const P3 = p.p.map((g, i) =>
      el(
        "section",
        { class: "paper", "data-p": i },
        el("p", { class: "soft" }, "Side " + (i + 1) + " av " + p.p.length),
        el("h3", {}, g[0] || "Side uten navn", g[1] ? el("span", { class: "tg" }, "Vises bare ved visse svar") : null),
        g[2].slice(g[2][0]?.[0] === 0 && g[2][0][1] === g[0] ? 1 : 0).map(fieldDraw),
      ),
    );
    return [
      el(
        "p",
        { class: "note2" },
        el("b", {}, "Forhåndsvisning. "),
        "Du kan ikke fylle ut eller sende noe her. Tegnet fra det " + (own || "eieren") + " har lagt ut åpent i Altinn " + dn(p.on) + ".",
      ),
      p.p.length > 1
        ? el(
            "div",
            { class: "tools" },
            el(
              "select",
              { class: "f", "aria-label": "Gå til side", onchange: (e) => P3[+e.target.value].scrollIntoView({ block: "start" }) },
              p.p.map((g, i) => el("option", { value: i }, i + 1 + ". " + (g[0] || "Side uten navn"))),
            ),
          )
        : null,
      ...P3,
    ];
  }
  /* The frame of the window */
  let WS = [],
    WN = null,
    tab = () => {};
  async function openWin(x) {
    if (sideOn() && !openWin.big) return side(specOf(x), 1);
    openWin.big = 0;
    const s = specOf(x),
      d = $("dlg");
    if (!d.open) WS = [];
    else if (WN) WN.keep = { tab: WN.tab, top: d.querySelector("#wm")?.scrollTop || 0 };
    await drawWin(s, 1);
  }
  async function drawWin(s, push, back) {
    const d = $("dlg"),
      me = (drawWin.n = (drawWin.n || 0) + 1);
    d.className = "big";
    d.style.setProperty(
      "--k",
      "var(--" +
        ({
          law: s.k?.[0] === "l" ? "law" : "reg",
          svc: "svc",
          svcid: "svc",
          form: "form",
          formid: "form",
          feil: "dep",
          bill: "svc",
          sol: "sol",
          lab: "guide",
        }[s.t] || "accent") +
        ")",
    );
    d.setAttribute("aria-label", "Alle detaljer");
    if (!d.open || !d.querySelector("#wm"))
      d.replaceChildren(
        el(
          "div",
          { class: "wh" },
          el("p", { class: "soft", role: "status" }, "Henter detaljene …"),
          el("button", { type: "button", class: "btn", onclick: () => d.close() }, "Lukk"),
        ),
      );
    if (!d.open) d.showModal();
    let v;
    try {
      v = await WT2[s.t](s);
    } catch (e) {
      console.error(e);
      if (me === drawWin.n)
        d.replaceChildren(
          el(
            "div",
            { class: "wh" },
            el("p", {}, "Detaljene kom ikke fram."),
            el("button", { type: "button", class: "pri", onclick: () => drawWin(s, push, back) }, "Prøv igjen"),
            el("button", { type: "button", class: "btn", onclick: () => d.close() }, "Lukk"),
          ),
        );
      return;
    }
    if (me !== drawWin.n || !d.open) return;
    const T3 = v.tabs.filter(Boolean),
      nav = el("div", { id: "wt", role: "group", "aria-label": "Deler" }),
      main = el(
        "div",
        { id: "wm", tabindex: "0", role: "region", "aria-label": "Innhold" },
        T3.map((t) => el("section", { "data-w": t[0], "aria-label": t[1] }, t[3])),
      ),
      st = el("span", { role: "status", class: "soft" });
    if (push) WS.push(s);
    WN = s;
    tab = (id) => {
      const t = T3.find((q) => q[0] === id) || T3[0];
      s.tab = t[0];
      [...main.children].forEach((c) => (c.hidden = c.dataset.w !== t[0]));
      nav.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.w === t[0]));
      main.scrollTop = 0;
    };
    nav.append(
      ...T3.map((t) =>
        el(
          "button",
          { type: "button", "data-w": t[0], onclick: () => tab(t[0]) },
          el("span", {}, t[1]),
          t[2] ? el("small", {}, nf(t[2])) : null,
        ),
      ),
    );
    const why = v.r && v.A === A ? A.actions.filter((a) => actOf(a).includes(v.r)) : [],
      go = (v.go || []).filter((g) => g && (g[2] !== undefined || g.length === 2) && surf(g[1])),
      onMap = v.r?.places && v.A && surf("tvillingen").rows.includes(v.r);
    const save = el(
      "div",
      { class: "dlm" },
      el("button", { type: "button", class: "btn", onclick: () => getAll(v, main, st, "md") }, "Last ned alt"),
      el("button", { type: "button", class: "btn", onclick: () => getAll(v, main, st, "json") }, "Last ned data"),
    );
    d.replaceChildren(
      el(
        "header",
        { class: "wh" },
        WS.length > 1
          ? el(
              "button",
              {
                type: "button",
                class: "btn",
                onclick: () => {
                  WS.pop();
                  const p = WS[WS.length - 1];
                  drawWin(p, 0, 1);
                },
              },
              "← Tilbake",
            )
          : null,
        el(
          "div",
          { class: "wn" },
          el("p", { class: "soft" }, v.type),
          el("div", { class: "aih" }, v.ai ? kib(v.ai[1], v.ai[2] || undefined) : null, el("h2", {}, v.name)),
          v.sub ? el("p", { class: "soft" }, v.sub) : null,
        ),
        el("button", { type: "button", class: "btn", onclick: () => d.close() }, "Lukk"),
      ),
      el(
        "div",
        { class: "wa" },
        v.src ? el("a", { class: "pri", href: v.src[0], target: "_blank", rel: "noopener" }, v.src[1] + " ↗") : null,
        (v.more || [])
          .filter(Boolean)
          .filter((m) => m[0] !== v.src?.[0])
          .map((m) => out(m[0], m[1])),
        save,
        st,
      ),
      el(
        "div",
        { class: "wb" },
        el(
          "aside",
          {},
          nav,
          el(
            "div",
            { class: "wf" },
            factList(v.facts || []),
            why.length
              ? el(
                  "div",
                  { class: "aib in" },
                  el("div", { class: "aih" }, kib(), el("h3", {}, "Hvorfor se på denne")),
                  el(
                    "ul",
                    {},
                    why.map((a) => el("li", {}, a.ask)),
                  ),
                )
              : null,
            go.length || onMap
              ? el(
                  "div",
                  { class: "wg" },
                  el("h3", {}, "Gå til"),
                  go.map((g) => el("button", { type: "button", class: "btn", onclick: () => toSurf(g[1], g[2]) }, g[0])),
                  onMap
                    ? el("button", { type: "button", class: "btn", onclick: () => toSurf("tvillingen", v.r, 1) }, "Vis på kartet")
                    : null,
                )
              : null,
          ),
        ),
        main,
      ),
    );
    tab(back && s.keep ? s.keep.tab : s.tab);
    if (back && s.keep) main.scrollTop = s.keep.top;
    else if (v.at) v.at();
    d.querySelector(".wh h2").setAttribute("tabindex", "-1");
    d.querySelector(".wh h2").focus({ preventScroll: true });
  }
  /* To another work surface, with the same thing chosen there */
  function toSurf(id, r, map) {
    $("dlg").close();
    const go = () => {
      if (!r) return;
      const o = A.rows.find((q) => q.id === r.id) || A.rows.find((q) => q.name === r.name);
      if (!o) return;
      if (!vis.includes(o)) {
        S.cf = {};
        S.area = S.only = S.place = "";
        S.q = "";
        S.dep = "";
        S.focus = new Set();
        S.kinds = new Set(A.kinds.map((_, i) => i));
        rail();
        bar();
        apply();
      }
      sel = null;
      choose(o);
      if (map) {
        S.view = A.views.findIndex((q) => q[1] === "map");
        S.gm = "own";
        rail();
        layout();
        mark();
      }
    };
    if (A.id === id) go();
    else {
      addEventListener("hashchange", () => setTimeout(go, 60), { once: true });
      location.hash = id;
    }
  }
  /* Everything in the window as one text file, or as data. Section texts not yet opened are fetched first. */
  function toMd(n) {
    if (n.nodeType === 3) return n.data;
    if (n.nodeType !== 1 || (["BUTTON", "SELECT", "INPUT", "IFRAME", "svg"].includes(n.tagName) && !n.classList.contains("lnk"))) return "";
    const k = [...n.childNodes].map(toMd).join(""),
      t = n.tagName;
    if (t === "A") return "[" + k.replace(" ↗", "") + "](" + n.href + ")";
    if (t === "H3") return "\n\n### " + k + "\n\n";
    if (t === "H4" || t === "SUMMARY") return "\n\n#### " + k + "\n\n";
    if (t === "LI") return "- " + k.trim() + "\n";
    if (t === "BLOCKQUOTE") return "\n> " + k + "\n\n";
    if (t === "DT") return "- " + k + ": ";
    if (t === "DD") return k + "\n";
    if (t === "DEL") return "~~" + k + "~~";
    if (t === "MARK" || t === "B") return k;
    return ["P", "DIV", "SECTION", "ARTICLE", "UL", "DL", "DETAILS"].includes(t) ? k + "\n" : k;
  }
  async function saveFile(name, text, st) {
    const d = window.claude?.use
      ? await Promise.race([window.claude.use("downloads"), new Promise((r) => setTimeout(() => r(null), 4000))])
      : null;
    if (!d) {
      st.textContent = "Nedlasting er ikke tilgjengelig her.";
      return;
    }
    try {
      await d.save({ filename: name, data: text });
      st.textContent = "Lastet ned.";
    } catch {
      st.textContent = "Filen ble ikke lagret.";
    }
  }
  async function getAll(v, main, st, as) {
    st.textContent = "Samler alt …";
    const refs = [...main.querySelectorAll("details.ref")].map((d) => LATE.get(d)).filter(Boolean);
    for (let i = 0; i < refs.length; i += 6) await Promise.all(refs.slice(i, i + 6).map((f) => f()));
    const name = slug(v.name).slice(0, 60) || "detaljer",
      links = [
        ...new Set(
          [
            v.src?.[0],
            ...(v.more || []).filter(Boolean).map((m) => m[0]),
            ...[...main.querySelectorAll("a[href^=http]")].map((a) => a.href),
          ].filter(Boolean),
        ),
      ],
      hd = "Hentet fra forvaltningstvilling.no, data per 28. desember 2026.";
    if (as === "json") {
      const ut = {};
      main.querySelectorAll("details.ref").forEach((d) => {
        const p = d.querySelector(".par");
        if (p) ut[d.querySelector("summary b").textContent] = [...p.querySelectorAll(":scope>p")].map((z) => z.textContent).join("\n");
      });
      return saveFile(
        name + ".json",
        JSON.stringify(
          {
            navn: v.name,
            type: v.type,
            laget_av_ki: !!v.ai,
            om: hd,
            fakta: Object.fromEntries((v.facts || []).filter((f) => f[1] != null)),
            ...v.raw,
            ...(Object.keys(ut).length ? { lovtekster: ut } : {}),
            lenker: links,
          },
          null,
          1,
        ),
        st,
      );
    }
    return saveFile(
      name + ".md",
      (
        "# " +
        v.name +
        "\n\n" +
        v.type +
        ". " +
        hd +
        (v.ai ? "\n\nKI har laget eller koblet noe av dette (Claude Opus 5.6). Ingen har kontrollert det ennå." : "") +
        "\n\n" +
        (v.facts || [])
          .filter((f) => f[1] != null)
          .map((f) => "- " + f[0] + ": " + f[1])
          .join("\n") +
        [...main.children].map((c) => "\n\n## " + c.getAttribute("aria-label") + "\n\n" + [...c.childNodes].map(toMd).join("")).join("") +
        "\n\n## Alle lenker\n\n" +
        links.map((u) => "- " + u).join("\n") +
        "\n"
      ).replace(/\n{3,}/g, "\n\n"),
      st,
    );
  }

  /* ---- Solutions: a kind of their own, in the twin, with the departments and on a page beside the services ---- */
  const SK = ["Egne prototyper", "KS", "GitHub", "Skjema i Altinn", "Andre systemer"],
    SC = ["sol", "law", "mute", "form", "reg"];
  function solRows() {
    const V = surf("tjenester").rows;
    return SIX.sol.map((o, k) => ({
      id: "sol" + k,
      name: o[0],
      src: o[1],
      by: o[2] || "Ikke oppgitt",
      base2: o[3],
      dep: o[3].length ? V[o[3][0]].dep : -1,
      kind: 5,
      ai: o[4] === "demo",
      hits: [],
      changed: null,
      size: o[3].length,
      color: "sol",
      still: 1,
      sol: { ref: o[4], v: o[5], own: o[2], n: o[4] === "form" ? o[0] : null },
      fields: o[7],
      note: o[9],
      links: [null, o[6]],
      places: o[8] ? new Map(o[8].map((i) => [i, ["", 1]])) : null,
    }));
  }
  function solSurface(rows) {
    const V = surf("tjenester").rows;
    return {
      id: "losninger",
      name: "Løsninger",
      title: "Hvilke løsninger finnes allerede?",
      about: "Prototypene våre, KS sine løsninger, åpen kode på GitHub, skjemaer i Altinn og systemer kommunene har oppgitt.",
      src: "KS Digitals nettsider og oversikt fra august 2026, GitHub, Felles datakatalog, Altinn og prototypene våre. KI har koblet løsningene til tjenestene.",
      cats: 1,
      notime: 1,
      noDep: 1,
      from: YA,
      to: TODAY,
      min: YA,
      max: TODAY,
      rows: rows.map((x) => ({ ...x, kind: x.src, color: SC[x.src] })),
      kinds: SK.map((n, i) => [n, SC[i]]),
      kindLabel: "Hvor den finnes",
      area: (r) => (r.base2.length ? V[r.base2[0]].area : "Kan brukes i mange tjenester"),
      kpis: (rows) => [
        [nf(rows.length), "løsninger i utvalget", null, "sol"],
        [nf(new Set(rows.flatMap((r) => r.base2)).size), "tjenester har minst én", null, "svc"],
        [nf(rows.filter((r) => r.places).length), "vet vi hvilke kommuner som har oppgitt", null, "law"],
      ],
      cols: [
        { h: "Hvor den finnes", v: (r) => SK[r.kind] },
        { h: "Hvem står bak", v: (r) => r.by },
        {
          h: "Tjenester",
          v: (r) =>
            r.base2
              .map((i) => V[i].name)
              .slice(0, 3)
              .join(", ") || "–",
        },
        { h: "Kommuner", n: 1, v: (r) => (r.places ? r.places.size : null), f: (r) => (r.places ? nf(r.places.size) : "–") },
        { h: "Område", off: 1, v: (r) => r.area2 },
        SOURCE,
      ],
      sort: 3,
      geo: ["own", "old", "people", "adm"],
      views: [
        ["Kilde", "groups", "Hver prikk er en løsning."],
        ["Flater", "tree", "Trykk på en flate for å gå inn i den."],
        ["Tjenesteområde", "bars", "Hvor mange løsninger vi har funnet for hvert område."],
        ["Kart", "map", "Velg en kommune på kartet, så viser tabellen løsningene den har oppgitt."],
      ],
      group: (r) => (A.views[S.view][1] === "bars" ? r.area2 : SK[r.kind]),
      facts: (r) =>
        [
          ["Hvor den finnes", SK[r.kind]],
          ["Hvem står bak", r.by],
          ["Brukes til", r.note],
          ["Kommuner", r.places ? nf(r.places.size) + " har oppgitt den" : null],
          ["Felt i skjemaet", r.fields ? nf(r.fields) : null],
        ].filter((f) => f[1]),
      lists: (r) => [["Tjenester den er for", r.base2.map((i) => V[i])]],
      mark: [
        "KI har koblet løsningene",
        "KI har lest hva løsningen gjør og koblet den til tjenestene. Navn, eier og lenke er kildenes egne.",
      ],
      actions: [
        {
          id: "mange",
          name: (L) => nf(L.length) + " systemer er oppgitt av over 100 kommuner",
          rows: (r) => r.places && r.places.size > 100,
          fact: (L) => L.map((r) => r.name + " (" + nf(r.places.size) + ")").join(", ") + ", ifølge KS.",
          read: "Det som er i bruk mange steder, kan kobles til én gang og virke for alle.",
          ask: "Spør leverandøren og KS om hvilke koblinger som finnes før dere lager noe eget.",
        },
        {
          id: "kode",
          name: (L) => nf(L.length) + " løsninger har åpen kode",
          rows: (r) => r.kind === 2,
          fact: (L) => "Koden til " + nf(L.length) + " av løsningene ligger på GitHub.",
          read: "Kommunen kan prøve dem uten å kjøpe noe, men trenger noen som kan drifte dem.",
          ask: "Se om en kommune som ligner, vil prøve sammen med dere.",
        },
        {
          id: "proto",
          name: (L) => nf(L.length) + " prototyper kan prøves nå",
          rows: (r) => r.kind === 0,
          fact: (L) => "KI har laget " + nf(L.length) + " prototyper av tjenester fra søknad til vedtak.",
          read: "De viser hvordan reglene kan bli til en enklere tjeneste. Sakene er oppdiktet.",
          ask: "Prøv en av dem, og skriv ned hva som mangler for deres kommune.",
        },
      ],
    };
  }
  function addSolutions() {
    const rows = solRows(),
      T = surf("tvillingen"),
      V = surf("tjenester").rows,
      L0 = T.lists,
      F0 = T.facts;
    T.river.forEach((x) =>
      Object.assign(x, { kind: 6, dep: -1, hits: [], still: 1, changed: null, size: 0, color: x.side, links: [null, null] }),
    );
    T.rows.push(...rows, ...T.river);
    T.kinds.push(KIND[5], KIND[6]);
    T.cols.push(
      {
        h: "Milliarder kroner",
        n: 1,
        off: 1,
        mo: 1,
        v: (r) => (r.a ? r.a[A.riverAt(S.t)] : null),
        f: (r) => (r.a ? nf(r.a[A.riverAt(S.t)], 1) : "–"),
      },
      {
        h: "Året før",
        n: 1,
        off: 1,
        mo: 1,
        v: (r) => (r.a ? (r.a[A.riverAt(S.t) - 1] ?? null) : null),
        f: (r) => (r.a && r.a[A.riverAt(S.t) - 1] != null ? nf(r.a[A.riverAt(S.t) - 1], 1) : "–"),
      },
    );
    T.lists = (r) => (r.sol ? [["Tjenester den er for", r.base2.map((i) => V[i])]] : L0(r));
    T.facts = (r) =>
      r.sol
        ? [
            ["Type", "Løsning"],
            ["Hvor den finnes", SK[r.src]],
            ["Hvem står bak", r.by],
            ["Kommuner", r.places ? nf(r.places.size) + " har oppgitt den" : null],
          ].filter((f) => f[1])
        : F0(r);
    const X = solSurface(rows);
    X.rows.forEach((r) => (r.area2 = X.area(r)));
    X.area = (r) => r.area2;
    U.push(X);
  }
  /* ---- More ways to see the same choice. Each needs a certain kind of data, and stands in the menu of the surfaces that have it. A picture that has its own years
   (the people to 2050, the state's money since 2014, all paid work since 1970) brings them to the timeline, and gives the surface its own back afterwards. ---- */
  const years2 = (a, b) => Array.from({ length: b - a + 1 }, (_, i) => String(a + i)),
    CLOCK = { folk: years2(2026, 2050), work: years2(1970, 2050), money: years2(2014, 2027) },
    CK = ["yearly", "from", "to", "min", "max", "yr"];
  const moneyOnly = () => !!(S && A && A.river && S.kinds.size === 1 && S.kinds.has(6)),
    FM = ["calc", "cross", "weave"],
    isFM = () => A && FM.includes(A.views[S.view][1]),
    clockOf = () => {
      const v = A.views[S.view];
      return v[3] || (moneyOnly() && ["stream", "tree", "bars"].includes(v[1]) ? "money" : null);
    };
  function setClock(c) {
    if ((A.clk || null) === c) return false;
    if (!A.clk) S.own = { from: S.from, to: S.to, t: S.t };
    A.own2 ||= Object.fromEntries(CK.map((k) => [k, Object.getOwnPropertyDescriptor(A, k)]));
    playing = false;
    S.tf = null;
    if (c) {
      const L = CLOCK[c],
        d = (y) => num(y + "-12-31"),
        v = { yearly: L, from: d(L[0]), to: d(L.at(-1)), min: d(L[0]), max: d(L.at(-1)), yr: (t) => iso(t).slice(0, 4) };
      for (const k of CK) Object.defineProperty(A, k, { value: v[k], configurable: true, writable: true, enumerable: true });
      A.clk = c;
      const d2 = (y) => num(y + "-12-31"),
        Z = { folk: [2026, 2046], work: [2016, 2026], money: [2016, 2026] }[c];
      S.from = d2(Z[0]);
      S.to = S.t = d2(Z[1]);
    } else {
      for (const k of CK) {
        const o = A.own2[k];
        o ? Object.defineProperty(A, k, o) : delete A[k];
      }
      A.clk = null;
      Object.assign(S, S.own || { from: A.from, to: A.to, t: A.to });
    }
    return true;
  }
  /* Which laws hold for each of the eleven services. Matched by a model; the laws themselves are Lovdata's. */
  const HOLDS = {
    kindergarten: ["2005-06-17-64"],
    school: ["2023-06-09-30", "2003-07-04-84"],
    after_school: ["2023-06-09-30"],
    upper_secondary: ["2023-06-09-30", "2003-07-04-84"],
    university: ["2024-03-08-9"],
    child_welfare: ["2021-06-18-97"],
    gp_visit: ["2011-06-24-30", "1999-07-02-63"],
    hospital: ["1999-07-02-61", "1999-07-02-63"],
    mental_health: ["1999-07-02-62", "1999-07-02-61"],
    home_care: ["2011-06-24-30", "1999-07-02-63"],
    nursing_home: ["2011-06-24-30", "1999-07-02-63"],
  };
  const folkRows = (p) => (A.folkOnly ? p.rows.filter((q) => A.folkOnly.includes(q.v.id)) : p.rows),
    folkWait = () => {
      if (FOLK && !FOLK.wait) return false;
      getFolk();
      $("say").replaceChildren("Henter folkene …");
      return true;
    },
    rgba = (c, a) => c.replace("rgb(", "rgba(").replace(")", ", " + a + ")"),
    dash = (f, w = 1.6) => {
      g.setLineDash([5, 4]);
      g.lineWidth = w;
      g.strokeStyle = C.ink;
      g.beginPath();
      f();
      g.stroke();
      g.setLineDash([]);
    },
    tile2 = (x, y, w, h, c, a = 0.85, r = 4) => {
      if (w < 0.4 || h < 0.4) return;
      const q = g.createLinearGradient(0, y, 0, y + h);
      q.addColorStop(0, rgba(c, a));
      q.addColorStop(1, rgba(c, a * 0.68));
      g.fillStyle = q;
      g.beginPath();
      g.roundRect(x, y, w, h, Math.min(r, w / 2, h / 2));
      g.fill();
    },
    SHORT = {
      "Universitet og høgskole": "Høyere utdanning",
      "Psykisk helsevern for voksne": "Psykisk helsevern",
      "Videregående skole": "Videregående",
      "Besøk hos fastlegen": "Fastlegen",
    },
    sn = (v) => SHORT[v.n] || v.n;
  const factOf = (q, p, name) => ({
    k: "folk",
    name: q.v.n,
    sub: name + ", " + p.y,
    facts: [
      ["Hvor mange", nf(Math.round(q.n)) + " " + q.v.many],
      ["Én koster i året", krn(q.v.one)],
      ["Til sammen", money(q.n * q.v.one)],
      ...LAGS.map((l, k) => [l[0], nf(Math.round(q.by[k]))]),
    ],
    src: q.v.links,
  });
  /* How many, times what one costs, is what it costs together */
  function drawCalc() {
    if (folkWait()) return;
    const { first, now, name } = folkNow(),
      L = folkRows(now),
      F = folkRows(first),
      sm = W < 640,
      x = sm ? [10, W * 0.52, W * 0.8] : [190, W * 0.52, W * 0.74],
      top = sm ? 80 : 104,
      rh = (H - top - 12) / L.length,
      bh = Math.min(26, rh * (sm ? 0.34 : 0.52)),
      wa = x[1] - x[0] - (sm ? 60 : 110),
      wb = x[2] - x[1] - 24,
      wc = W - x[2] - (sm ? 44 : 80),
      mk = Math.max(...L.map((q) => q.n * q.v.one), ...F.map((q) => q.n * q.v.one));
    $("say").replaceChildren(
      el("b", {}, name + ", " + now.y + ": " + money(add(L, (q) => q.n * q.v.one))),
      "Hvor mange, ganger hva én koster. Stiplet er 2026. Fargen er alder.",
    );
    [
      ["Hvor mange", x[0]],
      ["× én koster", x[1]],
      ["= mrd. kr", x[2]],
    ].forEach(([w, a]) => write(w, a, top - 12, { b: 1, z: 13.5, halo: C.stage }));
    L.forEach((q, i) => {
      const f = F.find((o) => o.v === q.v),
        y = top + i * rh + (sm ? 17 : (rh - bh) / 2),
        grow = Math.max(q.n, f.n) * 1.06,
        full = wa * Math.min(1, (0.62 * q.n) / f.n),
        w0 = wa * 0.62;
      if (sm) write(sn(q.v), x[0], y - 5, { b: 1, z: 12.5, halo: C.stage });
      else write(sn(q.v), x[0] - 12, y + bh * 0.68, { b: 1, z: 14, al: "right", halo: C.stage });
      let a = x[0];
      const W1 = toward("cw" + q.v.id, full);
      q.by.forEach((n, k) => {
        const w = (W1 * n) / q.n;
        tile2(a, y, Math.max(0, w - 1), bh, C[LAGS[k][4]], 0.9, 3);
        a += w;
      });
      dash(() => g.roundRect(x[0] - 1.5, y - 2.5, w0 + 3, bh + 5, 4));
      write(
        q.n >= 1e6 ? nf(q.n / 1e6, 1) + " mill." : nf(q.n >= 1e4 ? Math.round(q.n / 100) * 100 : Math.round(q.n)),
        Math.max(a, x[0] + w0) + 9,
        y + bh * 0.68,
        { z: 13, soft: 1, halo: C.stage },
      );
      const wo = Math.max(4, wb * Math.sqrt(q.v.one / 1720315));
      tile2(x[1], y, wo, bh, C.mute, 0.55, 3);
      write(krn(q.v.one), x[1] + (sm ? 4 : 8), y + bh * 0.68, { b: 1, z: sm ? 11.5 : 13, halo: rgba(C.stage, 0.6) });
      const v = q.n * q.v.one,
        vc = toward("cv" + q.v.id, (wc * v) / mk);
      tile2(x[2], y, vc, bh, C.accent, 0.85, 3);
      dash(() => g.roundRect(x[2] - 1.5, y - 2.5, (wc * f.n * f.v.one) / mk + 3, bh + 5, 4));
      write(nf(v / 1e9, v < 1e10 ? 1 : 0), Math.max(x[2] + vc, x[2] + (wc * f.n * f.v.one) / mk) + 9, y + bh * 0.7, {
        b: 1,
        z: 14.5,
        halo: C.stage,
      });
      hitsX.push([
        0,
        y - rh * 0.2,
        W,
        rh,
        {
          id: "f" + q.v.id,
          ghost: 1,
          name: q.v.n + ": " + nf(Math.round(q.n)) + " " + q.v.many + ", " + money(v),
          lag: factOf(q, now, name),
        },
      ]);
    });
  }
  /* What one person of working age stands for, layer by layer */
  function drawCross() {
    if (folkWait()) return;
    const { first, now, P, name } = folkNow(),
      L = [...folkRows(now)].sort(
        (a, b) => LAGS.findIndex((_, k) => a.by[k] === Math.max(...a.by)) - LAGS.findIndex((_, k) => b.by[k] === Math.max(...b.by)),
      ),
      sum = (p, f = folkRows(p)) => add(f, (q) => q.n * q.v.one) / p.layers[2],
      mx = Math.max(...P.map((p) => sum(p))),
      sm = W < 640,
      x0 = sm ? 128 : Math.max(210, W * 0.24),
      w = Math.min(W - x0 - (sm ? 14 : 190), 760),
      foot = H - 66,
      top = sm ? 86 : 92,
      k = (foot - top) / mx,
      tot = toward("cx", sum(now)),
      scale = tot / sum(now);
    let y = foot;
    $("say").replaceChildren(
      el("b", {}, name + ", " + now.y + ": " + krn(sum(now)) + " for hver person mellom 20 og 66 år"),
      "Høyden er hva tjenesten koster delt på dem i arbeidsfør alder. Fargen er alderen til dem som bruker den.",
    );
    for (const q of L) {
      const h = ((q.n * q.v.one) / now.layers[2]) * k * scale;
      y -= h;
      let a = x0;
      q.by.forEach((n, z) => {
        const ww = (w * n) / q.n;
        tile2(a, y + 1, Math.max(0, ww - 1), Math.max(0.5, h - 2), C[LAGS[z][4]], 0.88, 3);
        if (ww > 86 && h > 26) write(LAGS[z][0], a + 8, y + h / 2 + 4, { z: 12, halo: rgba(C.stage, 0.55) });
        a += ww;
      });
      if (h > 13) {
        write(sn(q.v), x0 - 12, y + h / 2 + 4.5, { al: "right", b: 1, z: sm ? 12 : 13.5, halo: C.stage });
        if (!sm) write(krn((q.n * q.v.one) / now.layers[2]), x0 + w + 12, y + h / 2 + 4.5, { z: 13, soft: 1, halo: C.stage });
      }
      hitsX.push([
        0,
        y,
        W,
        h,
        { id: "f" + q.v.id, ghost: 1, name: q.v.n + ": " + krn((q.n * q.v.one) / now.layers[2]) + " for hver", lag: factOf(q, now, name) },
      ]);
    }
    const y0 = foot - sum(first) * k;
    dash(() => {
      g.moveTo(x0 - 10, y0);
      g.lineTo(x0 + w + 10, y0);
    });
    write("2026: " + krn(sum(first)), x0 + w + 8, y0 - 8, { al: "right", b: 1, z: 13.5, halo: C.stage });
    const share = Math.round((now.layers[2] / add(now.layers)) * 100),
      st = w / 50;
    for (let i = 0; i < 50; i++) person(x0 + (i + 0.5) * st, foot + 20, Math.min(5, st * 0.36), i < share / 2 ? C.law : rgba(C.mute, 0.5));
    write(share + " av 100 er 20–66 år", x0 + w, foot + 50, { al: "right", z: 13, soft: 1, halo: C.stage });
  }
  /* Who needs it, which service gives it, and which law it rests on */
  function drawWeave() {
    if (folkWait()) return;
    const { first, now, name } = folkNow(),
      L = folkRows(now),
      sm = W < 640,
      wide = W > 900,
      X = sm ? [8, W * 0.36, W * 0.74] : wide ? [W * 0.135, W * 0.38, W * 0.61, W * 0.845] : [W * 0.17, W * 0.47, W * 0.76],
      bw = sm ? 8 : 12,
      top = sm ? 96 : 104,
      free = H - top - 20,
      all = add(L, (q) => q.n * q.v.one),
      mx = Math.max(
        all,
        add(folkRows(first), (q) => q.n * q.v.one),
      ),
      ks = (free - 10 * (L.length - 1)) / mx,
      age = LAGS.map((_, k) => add(L, (q) => q.by[k] * q.v.one)),
      shown = [...new Set(L.flatMap((q) => HOLDS[q.v.id]))].map((id) => docRow(docOf("l" + id))).filter(Boolean),
      ka = (free - 16 * 4) / mx;
    $("say").replaceChildren(
      el(
        "b",
        {},
        kib("KI har koblet de elleve tjenestene til lovene. Tallene er SSBs, og lovene er Lovdatas."),
        "Fra behov til lov, " + name + ", " + now.y,
      ),
      "Folk etter alder, tjenestene de trenger, lovene bak og departementet med ansvaret. Bredden er kroner.",
    );
    [["Hvem trenger det", X[0]], ["Tjenesten", X[1]], ["Loven", X[2]], ...(wide ? [["Departementet", X[3]]] : [])].forEach(([w, x], i) =>
      write(w, x + (i === 0 && !sm ? bw : 0), top - 14, { b: 1, z: 13.5, al: i === 0 && !sm ? "right" : "left", halo: C.stage }),
    );
    let y = top;
    const ay = age.map((v, k) => {
      const h = toward("wa" + k, v * ka),
        o = { y, h, at: y };
      y += h + 16;
      return o;
    });
    y = top;
    const sy = L.map((q) => {
        const h = toward("ws" + q.v.id, q.n * q.v.one * ks),
          o = { q, y, h, at: y };
        y += h + 10;
        return o;
      }),
      lh = free / shown.length,
      ly = shown.map((r, i) => ({ r, y: top + i * lh + lh * 0.5 }));
    const band = (xa, ya, ha, xb, yb, hb, ca, cb, al) => {
      const q = g.createLinearGradient(xa, 0, xb, 0);
      q.addColorStop(0, rgba(ca, al));
      q.addColorStop(1, rgba(cb, al * 0.7));
      g.fillStyle = q;
      const m = (xa + xb) / 2;
      g.beginPath();
      g.moveTo(xa, ya);
      g.bezierCurveTo(m, ya, m, yb, xb, yb);
      g.lineTo(xb, yb + hb);
      g.bezierCurveTo(m, yb + hb, m, ya + ha, xa, ya + ha);
      g.fill();
    };
    const flow = [],
      lab2 = new Map();
    LAGS.forEach((l, k) =>
      sy.forEach((o) => {
        const v = o.q.by[k] * o.q.v.one;
        if (!v) return;
        const ha = (ay[k].h * v) / (age[k] || 1),
          hb = (o.h * v) / (o.q.n * o.q.v.one),
          on = !hot || hot.id === "g" + k || hot.id === "f" + o.q.v.id;
        band(X[0] + bw, ay[k].at, ha, X[1], o.at, hb, C[l[4]], C[l[4]], on ? 0.42 : 0.08);
        if (on) flow.push([X[0] + bw, ay[k].at, ha, X[1], o.at, hb, C[l[4]], v, o.q.by[k]]);
        ay[k].at += ha;
        o.at += hb;
      }),
    );
    sy.forEach((o) =>
      HOLDS[o.q.v.id].forEach((id) => {
        const t = ly.find((z) => z.r.i === docOf("l" + id)),
          on = !hot || hot.id === "f" + o.q.v.id || hot.id === "w" + id,
          x5 = ((g.font = "600 " + (sm ? 11.5 : 13.5) + "px system-ui,sans-serif"), X[1] + bw + 13 + g.measureText(sn(o.q.v)).width),
          y5 = o.y + o.h / 2 + (sm || o.h < 24 ? 0 : -6),
          m = (x5 + X[2]) / 2;
        if (!t) return;
        g.strokeStyle = rgba(C.law, on ? 0.75 : 0.12);
        g.lineWidth = on && hot ? 2.6 : 1.5;
        g.beginPath();
        g.moveTo(x5, y5);
        g.bezierCurveTo(m, y5, m, t.y, X[2], t.y);
        g.stroke();
        if (on) flow.push([x5, y5, 0, X[2], t.y, 0, C.law, 0, 0]);
      }),
    );
    lights(flow, all);
    const dps = wide ? [...new Set(shown.map((q) => q.dep))].filter((d) => d >= 0) : [],
      dy = dps.map((d, i) => top + ((i + 0.5) * free) / dps.length);
    dps.forEach((d, i) => {
      const y = dy[i];
      ly.filter((q) => q.r.dep === d).forEach((q) => {
        g.font = "600 14px system-ui,sans-serif";
        const xa = X[2] + 22 + Math.min(g.measureText(q.r.name.split(" – ")[0]).width, X[3] - X[2] - 70),
          m = (xa + X[3]) / 2,
          on = !hot || hot.id === "w" + DATA.docs[q.r.i][4] || hot.id === "d" + d;
        g.strokeStyle = rgba(C.reg, on ? 0.7 : 0.12);
        g.lineWidth = 1.5;
        g.beginPath();
        g.moveTo(xa, q.y - 4);
        g.bezierCurveTo(m, q.y - 4, m, y, X[3] - 9, y);
        g.stroke();
      });
      g.fillStyle = rgba(C.reg, 0.2);
      g.beginPath();
      g.arc(X[3], y, 15, 0, 7);
      g.fill();
      g.fillStyle = C.reg;
      g.beginPath();
      g.arc(X[3], y, 8, 0, 7);
      g.fill();
      const w = lines2(depName(d), W - X[3] - 30, "600 13.5px system-ui,sans-serif").slice(0, 3);
      w.forEach((t, j) => write(t, X[3] + 21, y + 5 + (j - (w.length - 1) / 2) * 17, { b: 1, z: 13.5, halo: C.stage }));
      hitsX.push([
        X[3] - 16,
        y - 34,
        W - X[3] + 16,
        68,
        { id: "d" + d, ghost: 1, to: "dep-" + slug(depName(d)), name: depName(d) + ". Trykk for å gå dit." },
      ]);
    });
    LAGS.forEach((l, k) => {
      const o = ay[k];
      tile2(X[0], o.y, bw, o.h, C[l[4]], 1, 3);
      const t = l[0],
        n = nf(Math.round(now.layers[k] / 1000)) + "k".replace("k", " 000"),
        d = Math.round((now.layers[k] / first.layers[k] - 1) * 100);
      if (sm) write(t, X[0] + bw + 5, o.y + Math.max(12, o.h / 2), { b: 1, z: 12, halo: C.stage });
      else {
        write(t, X[0] - 10, o.y + o.h / 2 - 2, { al: "right", b: 1, z: 14, halo: C.stage });
        write(n + (d ? " (" + (d > 0 ? "+" : "−") + Math.abs(d) + " %)" : ""), X[0] - 10, o.y + o.h / 2 + 14, {
          al: "right",
          z: 12.5,
          soft: 1,
          halo: C.stage,
        });
      }
      hitsX.push([
        X[0] - (sm ? 0 : 150),
        o.y,
        bw + (sm ? 90 : 150),
        Math.max(18, o.h),
        {
          id: "g" + k,
          ghost: 1,
          name: t + ", " + l[1] + ": " + nf(Math.round(now.layers[k])) + " mennesker, " + money(age[k]),
          lag: {
            k: "folk",
            name: t,
            sub: l[1] + ". " + name + ", " + now.y,
            facts: [
              ["Mennesker", nf(Math.round(now.layers[k]))],
              ["Siden 2026", (d >= 0 ? "+" : "−") + Math.abs(d) + " %"],
              ["Tjenestene koster", money(age[k])],
            ],
            src: [["SSB, tabell 14746", "https://www.ssb.no/statbank/table/14746"]],
          },
        },
      ]);
    });
    sy.forEach((o) => {
      tile2(X[1], o.y, bw, Math.max(2, o.h), C.svc, 1, 3);
      write(sn(o.q.v), X[1] + bw + 7, o.y + o.h / 2 + (sm || o.h < 24 ? 4 : -2), { b: 1, z: sm ? 11.5 : 13.5, halo: C.stage });
      if (!sm && o.h >= 24) write(money(o.q.n * o.q.v.one), X[1] + bw + 7, o.y + o.h / 2 + 14, { z: 12, soft: 1, halo: C.stage });
      hitsX.push([
        X[1] - 4,
        o.y - 3,
        sm ? 110 : 180,
        Math.max(16, o.h + 6),
        {
          id: "f" + o.q.v.id,
          ghost: 1,
          name: o.q.v.n + ": " + nf(Math.round(o.q.n)) + " " + o.q.v.many + ", " + money(o.q.n * o.q.v.one),
          lag: factOf(o.q, now, name),
        },
      ]);
    });
    ly.forEach(({ r, y }) => {
      const id = DATA.docs[r.i][4],
        n = r.hits.filter((h) => h >= YA && h <= TODAY).length;
      g.fillStyle = C.law;
      if (n) {
        g.globalAlpha = 0.16;
        g.beginPath();
        g.arc(X[2], y, 13, 0, 7);
        g.fill();
        g.globalAlpha = 1;
      }
      g.beginPath();
      g.arc(X[2], y, 6, 0, 7);
      g.fill();
      write(r.name.split(" – ")[0], X[2] + 14, y + (sm ? 4 : 1), {
        b: 1,
        z: sm ? 11 : 14,
        halo: C.stage,
        w: (wide ? X[3] - 40 : W) - X[2] - 20,
      });
      if (!sm)
        write(nf(r.size) + " bygger på den" + (n ? ", endret " + n + (n === 1 ? " dag" : " dager") + " siste år" : ""), X[2] + 14, y + 17, {
          z: 12.5,
          soft: 1,
          halo: C.stage,
          w: (wide ? X[3] - 40 : W) - X[2] - 20,
        });
      hitsX.push([
        X[2] - 14,
        y - lh / 2,
        (wide ? X[3] - 40 : W) - X[2] + 14,
        lh,
        { id: "w" + id, ghost: 1, win: { t: "law", k: "l" + id }, name: r.name + ". Trykk for å lese den." },
      ]);
    });
  }
  /* The lights: each follows its band, and there are as many as the money is large. They move while time runs, and for a moment after. */
  let glim = [],
    glimT = 0;
  function lights(F, all) {
    if (calm) return;
    if (playing) glimT = performance.now() + 2600;
    const now = performance.now(),
      live = now < glimT;
    if (!live && !glim.length) return;
    const dt = lights.t ? Math.min(0.05, (now - lights.t) / 1000) : 0.016;
    lights.t = now;
    if (live && F.length)
      for (let i = 0; i < 4; i++)
        if (glim.length < 420) {
          let x = Math.random();
          const thin = F.filter((f) => !f[7]),
            fat = F.filter((f) => f[7]);
          let f;
          if (x < 0.28 && thin.length) f = F.indexOf(thin[Math.floor(Math.random() * thin.length)]);
          else {
            let c = Math.random() * add(fat, (q) => q[7]);
            f = F.indexOf(fat.find((q) => (c -= q[7]) <= 0) || fat[0]);
          }
          glim.push([f, 0, Math.random(), 0.32 + Math.random() * 0.22]);
        }
    glim = glim.filter((p) => (p[1] += p[3] * dt) < 1 && F[p[0]]);
    const by2 = new Map();
    for (const [f, t, s] of glim) {
      const [xa, ya, ha, xb, yb, hb, c] = F[f],
        u = 1 - t,
        m = (xa + xb) / 2,
        x = u * u * u * xa + 3 * u * u * t * m + 3 * u * t * t * m + t * t * t * xb,
        y0 = ya + ha * s,
        y1 = yb + hb * s,
        y = u * u * u * y0 + 3 * u * u * t * y0 + 3 * u * t * t * y1 + t * t * t * y1;
      (by2.get(c) || by2.set(c, []).get(c)).push([x, y, Math.sin(t * Math.PI)]);
    }
    for (const [c, L] of by2) {
      g.fillStyle = c;
      g.globalAlpha = 0.25;
      g.beginPath();
      for (const [x, y, z] of L) {
        const w = 2 + 4 * z;
        g.moveTo(x + w, y);
        g.arc(x, y, w, 0, 7);
      }
      g.fill();
    }
    g.globalAlpha = 0.95;
    g.fillStyle = C.shine;
    g.beginPath();
    for (const L of by2.values())
      for (const [x, y, z] of L) {
        const w = 0.8 + 1 * z;
        g.moveTo(x + w, y);
        g.arc(x, y, w, 0, 7);
      }
    g.fill();
    g.globalAlpha = 1;
    xMoves = true;
  }
  /* All paid work since 1970, and on to 2050 if each age uses the services as today */
  const WK2 = [
      ["rest", "Alt annet", "mute"],
      ["learn", "Læring", "guide"],
      ["things", "Andre varer", "reg"],
      ["homes", "Bygg", "gas"],
      ["food", "Mat", "form"],
      ["care", "Helse og omsorg", "law"],
    ],
    CARE = ["gp_visit", "hospital", "mental_health", "home_care", "nursing_home", "kindergarten", "child_welfare"],
    LEARN = ["school", "after_school", "upper_secondary", "university"];
  function workPath() {
    const { P } = folkNow(),
      key = P;
    if (workPath.k === key) return workPath.v;
    const T = SIX.hours,
      last = T.per.rest.length - 1,
      per = (p, L) =>
        add(
          p.rows.filter((q) => L.includes(q.v.id)),
          (q) => q.n * q.v.one,
        ) / add(p.layers),
      c0 = per(P[0], CARE),
      l0 = per(P[0], LEARN),
      s = (p) => p.layers[2] / add(p.layers),
      all = add(WK2, ([k]) => T.per[k][last]),
      pop = (p) => add(p.layers),
      out = T.per.rest.map((_, i) => ({ y: T.from + i, ...Object.fromEntries(WK2.map(([k]) => [k, T.per[k][i]])) }));
    P.slice(0, 25).forEach((p) =>
      out.push({
        y: p.y,
        ...Object.fromEntries(
          WK2.map(([k]) => [k, T.per[k][last] * (k === "care" ? per(p, CARE) / c0 : k === "learn" ? per(p, LEARN) / l0 : 1)]),
        ),
        have: (all * s(p)) / s(P[0]),
        pop: pop(p),
      }),
    );
    workPath.k = key;
    return (workPath.v = out);
  }
  function drawWork() {
    if (folkWait()) return;
    const LL = workPath(),
      ya = Math.max(1970, yearOf(S.from)),
      yb = Math.max(ya + 1, yearOf(S.to)),
      L = LL.filter((o) => o.y >= ya && o.y <= yb),
      fr = clamp((2025.5 - ya) / (yb - ya), 0.001, 0.998),
      y = +A.yr(S.t),
      sm = W < 640,
      x0 = sm ? 12 : 58,
      x1 = W - (sm ? 12 : 150),
      top = sm ? 100 : 100,
      foot = H - 40,
      sum = (o) => add(WK2, ([k]) => o[k]),
      mx = Math.max(...L.map((o) => Math.max(sum(o), o.have || 0))) * 1.04,
      X = (v) => x0 + ((v - ya) / (yb - ya)) * (x1 - x0),
      Y = (v) => foot - (v / mx) * (foot - top),
      to = X(toward("wy", y)),
      end = L.at(-1),
      nw = L.find((o) => o.y === y) || end,
      short = (o) => (o.have ? ((sum(o) - o.have) * 52 * o.pop) / 1586 : 0),
      mis = short(nw);
    $("say").replaceChildren(
      el(
        "b",
        {},
        kib("KI har valgt regnemåten for årene etter 2025. Tallene fram til 2025 er SSBs."),
        y > 2025
          ? mis > 0
            ? nf(Math.round(mis / 1000)) + " 000 årsverk mangler i " + y
            : "Hendene rekker i " + y
          : "Alt betalt arbeid i Norge, " + y,
      ),
      "Timer i uken for hver innbygger. Målt av SSB til 2025. Etter det: alle bruker tjenestene som i dag, og vi jobber like mye.",
    );
    g.save();
    g.beginPath();
    g.rect(0, 0, to, H);
    g.clip();
    const paint = (al) => {
      const base = L.map(() => 0);
      WK2.forEach(([k, n, c]) => {
        g.beginPath();
        L.forEach((o, i) => {
          const v = Y(base[i]);
          i ? g.lineTo(X(o.y), v) : g.moveTo(X(o.y), v);
        });
        for (let i = L.length - 1; i >= 0; i--) {
          base[i] += L[i][k];
          g.lineTo(X(L[i].y), Y(base[i]));
        }
        g.closePath();
        const q = g.createLinearGradient(x0, 0, x1, 0);
        q.addColorStop(0, rgba(C[c], al * 0.75));
        q.addColorStop(fr, rgba(C[c], al));
        q.addColorStop(Math.min(1, fr + 0.002), rgba(C[c], al * 0.55));
        q.addColorStop(1, rgba(C[c], al * 0.5));
        g.fillStyle = q;
        g.fill();
        g.strokeStyle = C.stage;
        g.lineWidth = 1;
        g.stroke();
      });
    };
    paint(0.92);
    const F = L.filter((o) => o.have);
    g.beginPath();
    F.forEach((o, i) => (i ? g.lineTo(X(o.y), Y(sum(o))) : g.moveTo(X(o.y), Y(sum(o)))));
    for (let i = F.length - 1; i >= 0; i--) g.lineTo(X(F[i].y), Y(Math.min(F[i].have, sum(F[i]))));
    g.fillStyle = rgba(C.dep, 0.62);
    g.fill();
    dash(() => F.forEach((o, i) => (i ? g.lineTo(X(o.y), Y(o.have)) : g.moveTo(X(o.y), Y(o.have)))), 2.4);
    g.restore();
    g.save();
    g.beginPath();
    g.rect(to, 0, W, H);
    g.clip();
    g.globalAlpha = 0.12;
    const b = L.map(() => 0);
    WK2.forEach(([k, , c]) => {
      g.fillStyle = C[c];
      g.beginPath();
      L.forEach((o, i) => g.lineTo(X(o.y), Y(b[i])));
      for (let i = L.length - 1; i >= 0; i--) {
        b[i] += L[i][k];
        g.lineTo(X(L[i].y), Y(b[i]));
      }
      g.fill();
    });
    g.globalAlpha = 1;
    g.restore();
    const xm = X(2025.5);
    g.fillStyle = C.ink;
    g.fillRect(xm, top - 20, 1.5, foot - top + 20);
    write("målt", xm - 8, top - 10, { al: "right", z: 13, soft: 1, halo: C.stage });
    write("regnet", xm + 10, top - 10, { z: 13, soft: 1, halo: C.stage });
    for (let v = ya; v <= yb; v++)
      if ((v - ya) % (yb - ya > 40 ? 20 : yb - ya > 12 ? 5 : 2) === 0)
        write(String(v), X(v), H - 16, { al: sm && v === ya ? "left" : sm && v === yb ? "right" : "center", z: 13, soft: 1 });
    let acc = 0;
    WK2.forEach(([k, n]) => {
      const v = nw[k],
        mid = Y(acc + v / 2);
      acc += v;
      if (Math.abs(Y(0) - Y(v)) > 13) {
        if (sm) write(n, x0 + 6, mid + 4, { b: 1, z: 12.5, halo: rgba(C.stage, 0.7) });
        else write(n + " " + nf(v, 1), x1 + 12, mid + 4, { b: 1, z: 13.5, halo: C.stage });
      }
      hitsX.push([
        x0,
        Y(acc),
        W - x0,
        Y(acc - v) - Y(acc),
        {
          id: "h" + k,
          ghost: 1,
          name: n + " i " + y + ": " + nf(v, 1) + " timer i uken for hver innbygger",
          lag: {
            k: "folk",
            name: n,
            sub: "Betalt arbeid i " + y,
            facts: [
              ["Timer i uken for hver innbygger", nf(v, 1)],
              ["I 1970", nf(LL[0][k], 1)],
            ],
            src: [
              ["SSB, tabell 09174", "https://www.ssb.no/statbank/table/09174"],
              ["SSB, tabell 05803", "https://www.ssb.no/statbank/table/05803"],
            ],
          },
        },
      ]);
    });
    g.fillStyle = C.accent;
    g.fillRect(to - 1, top - 6, 2, foot - top + 6);
    g.beginPath();
    g.arc(to, top - 6, 5, 0, 7);
    g.fill();
  }
  /* The problems ahead: how large with today's course, and what the choices take away */
  const ILL = [
    ["For få hender i omsorgen", "% av alt arbeid", (a) => Math.max(0, a.short), 0.05, 1],
    ["Staten bruker for mye", "% av økonomien", (a) => Math.max(0, a.gap), 0.05, 1],
    ["Vi kjøper mer enn vi selger", "mrd. kr", (a) => Math.max(0, a.buy - a.sell), 1, 0],
    [
      "Utslippene er for høye",
      "prosentpoeng over målet",
      (a, p) =>
        Math.max(
          0,
          (a.y <= 2030
            ? p[0].cutEm + ((55 - p[0].cutEm) * (a.y - 2026)) / 4
            : a.y <= 2035
              ? 55 + (a.y - 2030) * 3
              : a.y <= 2050
                ? 70 + ((a.y - 2035) * 20) / 15
                : 90) - a.cutEm,
        ),
      1,
      0,
    ],
    ["For lite kraft", "TWh for lite i et vanlig år", (a) => Math.max(0, -a.bal), 0.5, 0],
    ["Dårligere råd", "tusen kr mindre enn i 2026", (a, p) => Math.max(0, p[0].room - a.room), 1, 0],
    ["Skader fra vær", "mrd. kr mer enn i 2026", (a, p) => Math.max(0, a.dmg - p[0].dmg), 0.3, 1],
    ["Mindre mat fra egne gårder", "prosentpoeng under 2026", (a, p) => Math.max(0, p[0].food - a.food), 0.5, 0],
  ];
  function drawIlls() {
    const { path, base } = simRun(),
      yi = clamp(+A.yr(S.t) - 2026, 0, 34),
      L = ILL.map(([n, u, f, least, d]) => {
        const a = base.map((o) => f(o, base)),
          b = path.map((o) => f(o, path)),
          i = b.findIndex((v, j) => j >= yi && v > least);
        return { n, u, d, least, a, b, mx: Math.max(...a, ...b), from: i < 0 ? null : i };
      })
        .filter((o) => o.mx > o.least)
        .sort((p, q) => (p.from ?? 99) - (q.from ?? 99)),
      sm = W < 640,
      cols = sm ? 1 : L.length > 4 && W > 1000 ? 3 : 2,
      rows = Math.ceil(L.length / cols),
      top = 66,
      cw = (W - 20) / cols,
      ch = (H - top - 8) / rows;
    $("say").replaceChildren(el("b", {}, "Hva som kan gå galt, og når"), "Rødt er problemet med valgene dine. Grønt er det valgene løser.");
    L.forEach((o, i) => {
      const x = 10 + (i % cols) * cw,
        y = top + Math.floor(i / cols) * ch,
        w = cw - 12,
        h = ch - 10,
        X = (j) => x + 16 + (j / 34) * (w - 32),
        f = y + h - (sm ? 22 : 34),
        t = y + (sm ? 34 : 56),
        Y = (v) => f - (v / o.mx) * (f - t),
        area = (l, c, a) => {
          g.beginPath();
          g.moveTo(X(0), f);
          l.forEach((v, j) => g.lineTo(X(j), Y(v)));
          g.lineTo(X(34), f);
          const q = g.createLinearGradient(0, t, 0, f);
          q.addColorStop(0, rgba(c, a));
          q.addColorStop(1, rgba(c, a * 0.35));
          g.fillStyle = q;
          g.fill();
        };
      g.fillStyle = C.panel;
      g.beginPath();
      g.roundRect(x, y, w, h, 12);
      g.fill();
      g.strokeStyle = C.line;
      g.lineWidth = 1;
      g.stroke();
      const pill = o.from === null ? ["Løst", C.guide] : o.from <= yi + 1 ? ["Nå", C.dep] : ["Fra " + (2026 + o.from), C.form];
      write(o.n, x + 16, y + (sm ? 20 : 26), { b: 1, z: sm ? 13 : 15.5, halo: C.panel, w: w - 110 });
      g.font = "600 12.5px system-ui,sans-serif";
      const pw = g.measureText(pill[0]).width + 20;
      g.fillStyle = rgba(pill[1], 0.2);
      g.beginPath();
      g.roundRect(x + w - pw - 12, y + (sm ? 6 : 11), pw, 22, 11);
      g.fill();
      write(pill[0], x + w - 12 - pw / 2, y + (sm ? 21 : 26.5), { al: "center", b: 1, z: 12.5, halo: "transparent" });
      area(o.a, C.guide, 0.6);
      g.globalAlpha = 1;
      area(o.b, C.dep, 0.95);
      g.fillStyle = C.line;
      g.fillRect(X(0), f, w - 32, 1);
      const nx = X(toward("il", yi));
      g.fillStyle = C.ink;
      g.fillRect(nx - 1, t - 6, 2.5, f - t + 8);
      const now = o.b[yi],
        e = o.b[34],
        e0 = o.a[34],
        less = e0 > o.least ? Math.round((1 - e / e0) * 100) : 0;
      if (!sm) {
        write(2026 + yi + ": " + (now > o.least ? nf(now, o.d) + " " + o.u : "ikke et problem"), x + 16, y + h - 12, {
          z: 12.5,
          soft: 1,
          halo: C.panel,
          w: w * 0.62,
        });
        if (less)
          write((less > 0 ? "▼ " : "▲ ") + Math.abs(less) + " % i 2060", x + w - 14, y + h - 12, {
            al: "right",
            z: 12.5,
            b: 1,
            c: less > 0 ? "guide" : "dep",
            halo: C.panel,
          });
      }
      hitsX.push([
        x,
        y,
        w,
        h,
        { id: "i" + i, ghost: 1, name: o.n + " i " + (2026 + yi) + ": " + nf(now, o.d) + " " + o.u + ". Dagens kurs: " + nf(o.a[yi], o.d) },
      ]);
    });
  }
  /* A river of what has happened: how much each kind or department changed, month by month. For the state's money: every year since 2014. */
  const PAL = ["law", "reg", "guide", "svc", "form", "sol", "hydro", "gas", "mute"];
  function drawStream() {
    const mo = moneyOnly(),
      sm = W < 640,
      x0 = sm ? 10 : 26,
      x1 = W - (sm ? 10 : 200),
      top = 78,
      foot = H - 38;
    let names = [],
      bins = [],
      val,
      labs = [],
      col,
      unit;
    if (mo) {
      const Y = A.clk === "money" ? DATA.money.years : [],
        R = vis.filter((r) => r.side);
      if (!Y.length) return;
      labs = Y.map(String);
      bins = Y.map((_, i) => num(Y[i] + "-12-31"));
      names = R.map((r) => r);
      val = (r, i) => r.a[i] || 0;
      col = (r, i) => (r.side === "in" ? ["in", "form", "gas", "sol", "guide"][i % 5] : ["law", "reg", "hydro", "mute", "guide"][i % 5]);
      unit = " mrd. kr";
    } else {
      const byK = new Set((A.only ? base : vis).map((r) => r.kind)).size > 1 && A.kinds.length > 1,
        key = (r) => (byK ? r.kind : A.area ? A.area(r) : r.dep),
        cnt = new Map(),
        qq = S.q.toLowerCase(),
        FF = S.focus.size ? new Set(focus().flatMap(actOf)) : null,
        R = (A.only ? base.filter((r) => (!qq || r.name.toLowerCase().includes(qq)) && (!FF || FF.has(r))) : vis).filter(
          (r) => r.hits.length && !r.side,
        );
      const yrs = (S.to - S.from) / 365.25 > 4,
        b0 = new Date(T0 + S.from * 864e5),
        b1 = new Date(T0 + S.to * 864e5),
        y0 = b0.getUTCFullYear(),
        m0 = b0.getUTCMonth(),
        n = yrs ? b1.getUTCFullYear() - y0 + 1 : (b1.getUTCFullYear() - y0) * 12 + b1.getUTCMonth() - m0 + 1,
        at = (d) => {
          const x = new Date(T0 + d * 864e5);
          return yrs ? x.getUTCFullYear() - y0 : (x.getUTCFullYear() - y0) * 12 + x.getUTCMonth() - m0;
        };
      for (const r of R) {
        const k = key(r);
        let c = cnt.get(k);
        for (const h of r.hits)
          if (h >= S.from && h <= S.to) {
            if (!c) cnt.set(k, (c = Array(n).fill(0)));
            c[at(h)]++;
          }
      }
      const T = [...cnt]
        .map(([k, c]) => ({ k, c, n: add(c), name: byK ? A.kinds[k][0] : A.area ? k : depName(k) }))
        .sort((a, b) => b.n - a.n);
      if (T.length > 8) {
        const r = T.splice(7);
        T.push({ k: "rest", c: r[0].c.map((_, i) => add(r, (o) => o.c[i])), n: add(r, (o) => o.n), name: "Alle andre" });
      }
      names = T;
      val = (o, i) => o.c[i];
      bins = Array.from({ length: n }, (_, i) =>
        num((yrs ? new Date(Date.UTC(y0 + i, 11, 31)) : new Date(Date.UTC(y0, m0 + i + 1, 0))).toISOString().slice(0, 10)),
      );
      labs = bins.map((d, i) =>
        yrs
          ? iso(d).slice(0, 4)
          : M[new Date(T0 + d * 864e5).getUTCMonth()].slice(0, 3) +
            ((i === 0 && !(bins[1] && iso(bins[1]).slice(5, 7) === "01")) || iso(d).slice(5, 7) === "01" ? " " + iso(d).slice(0, 4) : ""),
      );
      col = (o, i) => (byK && o.k !== "rest" ? A.kinds[o.k][1] : PAL[i % 9]);
      unit = "";
    }
    $("say").replaceChildren(
      el("b", {}, mo ? "Statens penger, " + iso(S.t).slice(0, 4) : nf(add(names, (o) => o.n)) + " endringer i perioden"),
      mo
        ? "Over streken kommer pengene inn, under går de ut. Milliarder kroner."
        : "Så bred som antallet endringer. Trykk på en for å se bare den.",
    );
    const n = bins.length;
    if (!names.length || n < 2) {
      write("Ingen endringer å vise i utvalget.", W / 2, H / 2, { al: "center", soft: 1 });
      return;
    }
    const X = (i) => x0 + (i / (n - 1)) * (x1 - x0),
      pos2 = names.map(() => Array(n).fill(null)),
      tot = labs.map((_, i) => add(names, (o) => val(o, i))),
      mx = mo
        ? Math.max(
            ...labs.map((_, i) =>
              Math.max(
                add(
                  names.filter((r) => r.side === "in"),
                  (r) => val(r, i),
                ),
                add(
                  names.filter((r) => r.side === "out"),
                  (r) => val(r, i),
                ),
              ),
            ),
          )
        : Math.max(...tot),
      mid = (top + foot) / 2,
      k = (foot - top) / (mo ? mx * 2.06 : mx);
    for (let i = 0; i < n; i++) {
      if (mo) {
        let u = mid - 3,
          d = mid + 3;
        names.forEach((r, j) => {
          const h = val(r, i) * k;
          if (r.side === "in") {
            pos2[j][i] = [u - h, u];
            u -= h;
          } else {
            pos2[j][i] = [d, d + h];
            d += h;
          }
        });
      } else {
        let y = mid - (tot[i] * k) / 2;
        names.forEach((o, j) => {
          const h = val(o, i) * k;
          pos2[j][i] = [y, y + h];
          y += h;
        });
      }
    }
    let tx = n - 1;
    for (let i = 1; i < n; i++)
      if (S.t <= bins[i]) {
        tx = i - 1 + clamp((S.t - bins[i - 1]) / (bins[i] - bins[i - 1] || 1), 0, 1);
        break;
      }
    if (S.t <= bins[0]) tx = 0;
    const xn = X(toward("st", tx)),
      path = (j) => {
        const P = pos2[j];
        g.beginPath();
        g.moveTo(X(0), P[0][0]);
        for (let i = 1; i < n; i++) {
          const m = (X(i - 1) + X(i)) / 2;
          g.bezierCurveTo(m, P[i - 1][0], m, P[i][0], X(i), P[i][0]);
        }
        g.lineTo(X(n - 1), P[n - 1][1]);
        for (let i = n - 2; i >= 0; i--) {
          const m = (X(i + 1) + X(i)) / 2;
          g.bezierCurveTo(m, P[i + 1][1], m, P[i][1], X(i), P[i][1]);
        }
        g.closePath();
      };
    for (const [a, b, al] of [
      [xn, W, 0.14],
      [0, xn, 0.9],
    ]) {
      g.save();
      g.beginPath();
      g.rect(a, 0, Math.max(0, b - a), H);
      g.clip();
      names.forEach((o, j) => {
        path(j);
        const c = C[col(o, j)],
          q = g.createLinearGradient(x0, 0, x1, 0),
          dim = hot && hot.sj != null && hot.sj !== j;
        q.addColorStop(0, rgba(c, al * (dim ? 0.25 : 0.62)));
        q.addColorStop(1, rgba(c, al * (dim ? 0.3 : 1)));
        g.fillStyle = q;
        g.fill();
        g.strokeStyle = C.stage;
        g.lineWidth = 0.8;
        g.stroke();
      });
      g.restore();
    }
    const step = Math.ceil(n / Math.max(4, (x1 - x0) / 64));
    labs.forEach((w, i) => {
      if (i % step === 0) write(w, X(i), H - 14, { al: i ? "center" : "left", z: 12.5, soft: 1 });
    });
    g.fillStyle = C.ink;
    g.fillRect(xn - 1, top - 8, 2, foot - top + 14);
    g.beginPath();
    g.arc(xn, top - 8, 5, 0, 7);
    g.fill();
    const ti = clamp(Math.round(tx), 0, n - 1),
      lab = names
        .map((o, j) => ({ o, j, v: val(o, ti), y: (pos2[j][ti][0] + pos2[j][ti][1]) / 2 }))
        .filter((q) => (mo ? q.v * k > 11 : true))
        .sort((a, b) => a.y - b.y);
    if (!sm) {
      let last = top - 20;
      const over = Math.max(0, lab.length * 18 - (foot - top));
      lab.forEach((q) => {
        q.t = Math.max(q.y, last + 18);
        last = q.t;
      });
      for (let i = lab.length - 1, lim = foot + 4; i >= 0; i--) {
        lab[i].t = Math.min(lab[i].t, lim);
        lim = lab[i].t - 18;
      }
      lab.forEach((q) => {
        g.fillStyle = C[col(q.o, q.j)];
        g.beginPath();
        g.arc(x1 + 16, q.t - 4, 4.5, 0, 7);
        g.fill();
        write((q.o.name || "") + " " + nf(q.v), x1 + 26, q.t, { b: 1, z: 13, halo: C.stage, w: W - x1 - 32 });
      });
    }
    names.forEach((o, j) => {
      for (let i = 0; i < n; i++) {
        const [a, b] = pos2[j][i];
        if (b - a < 2) continue;
        const w = (x1 - x0) / (n - 1);
        hitsX.push([
          X(i) - w / 2,
          a,
          w,
          b - a,
          mo
            ? { ...o, id: o.id, ghost: 1, sj: j, pick: o, name: o.name + " i " + labs[i] + ": " + nf(o.a[i]) + " mrd. kr" }
            : {
                id: "st" + j,
                ghost: 1,
                sj: j,
                tile: o.k !== "rest" && names.length > 1 && A.kinds[o.k]?.[0] === o.name ? o.k : null,
                dep: typeof o.k === "number" && A.kinds[o.k]?.[0] !== o.name ? o.k : null,
                name: o.name + ", " + labs[i] + ": " + nf(o.c[i]) + (o.c[i] === 1 ? " endring" : " endringer"),
              },
        ]);
      }
    });
  }
  /* What flies into the tower of laws while time runs: each change, on its way to the law it alters */
  /* The state's money in one year, as two rows of bars */
  function drawMoneyBars() {
    const k = A.riverAt(S.t),
      sm = W < 640,
      top = 92,
      cw = sm ? W - 16 : (W - 44) / 2,
      I = vis.filter((r) => r.side === "in"),
      O = vis.filter((r) => r.side === "out"),
      mx = Math.max(...vis.flatMap((r) => r.a)),
      n = sm ? I.length + O.length + 2 : Math.max(I.length, O.length, 1),
      rh = (H - top - 10) / n;
    $("say").replaceChildren(el("b", {}, "Statens penger, " + A.yr(S.t)), "Milliarder kroner. Streken er året før.");
    [
      [I, 0, "Inn", "in"],
      [O, 1, "Ut", "out"],
    ].forEach(([L, q, t, c]) => {
      const x = sm ? 8 : 14 + q * (cw + 16),
        y0 = top + (sm && q ? (I.length + 1) * rh : 0),
        lw = sm ? 136 : Math.min(210, cw * 0.42);
      write(t + ": " + nf(add(L, (r) => r.a[k] || 0)), x, y0 - 10, { b: 1, z: 15, halo: C.stage });
      [...L]
        .sort((a, b) => (b.a[k] || 0) - (a.a[k] || 0))
        .forEach((r, i) => {
          const y = toward("mb" + r.id, y0 + i * rh),
            h = Math.min(26, rh * 0.72),
            w = toward("mw" + r.id, ((r.a[k] || 0) / mx) * (cw - lw - 60)),
            p = r.a[k - 1];
          write(r.name, x + lw - 10, y + h * 0.7, { al: "right", z: sm ? 12 : 13.5, b: sel === r, w: lw - 12, halo: C.stage });
          tile2(x + lw, y, Math.max(2, w), h, C[c], hot?.id === r.id || sel === r ? 1 : 0.82, 5);
          if (p != null) {
            g.fillStyle = C.ink;
            g.fillRect(x + lw + (p / mx) * (cw - lw - 60) - 1, y - 1, 2, h + 2);
          }
          write(nf(r.a[k] || 0, (r.a[k] || 0) < 20 ? 1 : 0), x + lw + Math.max(w, ((p || 0) / mx) * (cw - lw - 60)) + 8, y + h * 0.7, {
            b: 1,
            z: 13.5,
            halo: C.stage,
          });
          hitsX.push([x, y, cw, rh, r]);
        });
    });
  }
  /* Which surface has the data for which picture */
  function moreViews() {
    const V = {
        stream: ["Utvikling", "stream", ""],
        stack: [
          "Stabel",
          "stack",
          "Hver strek er en lov. Jo bredere, jo mer tekst. Hvert felt er en paragraf. Lyse er endret, grønne er nye. Gult viser til EU-regler.",
        ],
        weave: ["Fra behov til lov", "weave", "", "folk"],
        rooms: ["Tusen mennesker", "rooms", "", "folk"],
        land: ["Landskapet", "land", "", "folk"],
        calc: ["Regnestykket", "calc", "", "folk"],
        cross: ["Hver voksen", "cross", "", "folk"],
        work: ["Arbeidet", "work", "", "work"],
        tree: ["Flater", "tree", ""],
      },
      own = (k) => [V[k][0], V[k][1], V[k][2]],
      add2 = (id, rows, folk) => {
        const u = surf(id);
        if (!u) return;
        for (const k of rows) if (!u.views.some((v) => v[1] === k)) u.views.push(own(k));
        for (const k of folk || [])
          if (!u.views.some((v) => v[1] === k)) u.views.push(u.measures || u.sim ? (k === "work" ? V[k].slice() : own(k)) : V[k].slice());
      },
      all = ["weave", "rooms", "land", "calc", "cross"];
    V.calendar = ["Kalender", "calendar", "Hver prikk er en endring, på måneden den begynte å gjelde."];
    V.who = ["Hvem gjør hva", "who", ""];
    V.groups = ["Grupper", "groups", "Hver prikk er en rad i tabellen."];
    V.bars = ["Fordeling", "bars", "Hvor mange det er i hver gruppe."];
    V.bubbles = ["Størrelse", "bubbles", "Størrelsen på sirklene er hvor stort hvert departement er."];
    add2("tvillingen", ["stream", "stack", "calendar"], [...all, "work"]);
    add2("lover", ["calendar"], ["weave"]);
    add2("lovendringer", ["tree"]);
    add2("stortinget", ["bars"]);
    add2("lovlab", ["groups", "tree"]);
    add2("skjemaer", ["groups"]);
    add2("departement", ["groups"], [...all, "work"]);
    add2("kommune", ["bars", "tree"]);
    add2("lover", ["stream", "stack", "tree"]);
    add2("lovendringer", ["stream"]);
    add2("feil", ["tree"]);
    add2("tjenester", ["stream", "tree"], all);
    add2("skjemaer", ["tree"]);
    add2("kommune", [], ["weave", "calc", "cross"]);
    add2("simnorge", [], ["weave", "calc", "cross"]);
    const sim = surf("simnorge");
    sim.views.splice(1, 0, ["Problemene", "ills", ""]);
    sim.views.push(["Arbeidet", "work", "", "work"]);
    for (const u of U)
      if (u.dept) {
        add2(u.id, ["stream", "stack"]);
        const n = u.name,
          F = n.startsWith("Helse")
            ? CARE.slice(0, 5)
            : n.startsWith("Kunnskaps")
              ? ["kindergarten", ...LEARN]
              : n.startsWith("Barne")
                ? ["child_welfare"]
                : null;
        if (F) {
          u.folkOnly = F;
          add2(u.id, [], F.length > 1 ? ["weave", "calc", "cross"] : ["weave"]);
        }
      }
    const T = surf("tvillingen");
    for (const k of ["group", "weight", "unit"]) {
      const o = Object.getOwnPropertyDescriptor(T, k);
      Object.defineProperty(T, k, {
        configurable: true,
        enumerable: true,
        get() {
          if (A === T && moneyOnly())
            return k === "group"
              ? (r) => (r.side === "in" ? "Inn: " : "Ut: ") + r.name
              : k === "weight"
                ? (r) => (r.a ? r.a[A.riverAt(S.t)] || 0 : 0)
                : " mrd. kr";
          return o ? o.value : undefined;
        },
      });
    }
    T.tree = (r) => (r.side ? [(r.a[A.riverAt(S.t) - 1] || 0) * 1e9, (r.a[A.riverAt(S.t)] || 0) * 1e9] : null);
  }
  /* ---- Who does what: a role belongs to the tie between a body and a service or a law, never to the body alone. Each has its source, and what is not known is said. ---- */
  const RO = [
      ["Ansvarlig departement", "a", "Har ansvaret for reglene"],
      ["Utfører", "u", "Gir tjenesten eller gjør vedtaket"],
      ["Klage til", "k", "Avgjør klagen din"],
      ["Tilsyn", "t", "Passer på at reglene blir fulgt"],
    ],
    NO = "Vet ikke",
    roOf = (r, i) => (r.ro[i].length ? r.ro[i] : [NO]),
    bodyT = (n) =>
      n === NO
        ? ""
        : /departementet$/.test(n)
          ? "Departement"
          : /nemnd|klageorgan|valgstyret/i.test(n)
            ? "Klageorgan"
            : /^Kommunen/.test(n)
              ? "Kommune"
              : /^Fylkes/.test(n)
                ? "Fylke"
                : /tilsyn/i.test(n)
                  ? "Tilsyn"
                  : /direktorat/i.test(n)
                    ? "Direktorat"
                    : /Domstol/.test(n)
                      ? "Domstol"
                      : /^Kan ikke/.test(n)
                        ? ""
                        : n === "Et annet organ"
                          ? ""
                          : "Statlig virksomhet",
    ROI = {
      a: '<path d="M4 20h16M5 20V10M10 20V10M14 20V10M19 20V10M3 10l9-6 9 6z"/>',
      u: '<path d="M8 11V6a2 2 0 0 1 4 0v5M12 10V4.500a2 2 0 0 1 4 0V12M8 9a2 2 0 0 0-4 0v5c0 4 3 7 7 7h1c4 0 7-3 7-7V8a2 2 0 0 0-3 0"/>',
      k: '<path d="M12 4v16M7 20h10M5 8h14M5 8l-3 6h6zM19 8l-3 6h6z"/>',
      t: '<circle cx="10.500" cy="10.500" r="6"/><path d="m15 15 5.500 5.500M8 10.500l2 2 3-4"/>',
    };
  function addRoles() {
    Object.assign(ICO, Object.fromEntries(Object.entries(ROI).map(([k, v]) => ["ro" + k, v])));
    const T = surf("tjenester");
    T.rows.forEach((r, k) => (r.ro = SIX.ro[k]));
    const sh = T.cols[T.sort].h,
      at = T.cols.findIndex((c) => c.h === "Hvem gir den") + 1;
    T.cols.find((c) => c.h === "Hvem er den for").off = 1;
    T.cols.splice(
      at,
      0,
      ...RO.map(([h], i) => ({ h, multi: 1, off: i === 0 ? 1 : undefined, vs: (r) => roOf(r, i), v: (r) => roOf(r, i).join(", ") })),
    );
    T.sort = T.cols.findIndex((c) => c.h === sh);
    T.views.splice(1, 0, ["Hvem gjør hva", "who", ""]);
    for (const u of U) if (u.dept) u.views.push(["Hvem gjør hva", "who", ""]);
    const self = (r) => r.ro[2].some((n) => /^(Kommunens egen|Kommunen selv|Klagenemnd i kommunen)/.test(n));
    T.actions.push(
      {
        id: "egenklage",
        name: (L) => nf(L.length) + " tjenester har klagen hos kommunen eller fylket selv",
        rows: self,
        fact: (L) =>
          "I " + nf(L.length) + " tjenester er det kommunen, eller en klagenemnd kommunen eller fylket har valgt, som avgjør klagen.",
        read: "Det er lovlig og kan gå raskt. Men den som klager, kan lure på om noen utenfra har sett på saken.",
        ask: "Se hvor ofte klager fører fram, og om nemnda har folk som ikke var med på vedtaket.",
      },
      {
        id: "videre",
        name: (L) => "I " + nf(L.length) + " tjenester er klagen flyttet fra departementet",
        rows: (r) => r.ro[4],
        fact: (L) => "Loven sier departementet i " + nf(L.length) + " tjenester. Departementet har gitt oppgaven videre til andre.",
        read: "Den som bare leser loven, sender klagen feil.",
        ask: "Sjekk at vedtaksbrev og nettsider sier hvem som avgjør nå, ikke bare det som står i loven.",
      },
    );
  }
  /* The picture: every service as a thread through the four roles */
  function drawWho() {
    const all = A.dept
        ? surf("tjenester").rows.filter((r) => r.ro[0].includes(A.name))
        : A.id === "min" || A.alt
          ? vis.filter((r) => r.svc).map((r) => r.svc)
          : vis,
      sm = W < 640,
      cols = sm ? [1, 2, 3] : [0, 1, 2, 3],
      top = sm ? 98 : 104,
      foot = H - 12,
      n = all.length;
    $("say").replaceChildren(
      el(
        "b",
        {},
        kib(
          "KI har lest klagereglene og koblet tjenestene til lovene. Et program har funnet tilsynet i lovteksten. Det gjelder loven, og ikke alltid akkurat denne tjenesten.",
        ),
        "Hvem gjør hva i " + nf(n) + (n === 1 ? " tjeneste" : " tjenester"),
      ),
      "Hver tråd er tjenester. Fargen er hvem som gir dem. Trykk på et navn for å se bare dem.",
    );
    if (!n) {
      write("Ingen tjenester i utvalget.", W / 2, H / 2, { al: "center", soft: 1 });
      return;
    }
    const first = (r, i) => roOf(r, i)[0],
      lab = (i) => {
        const m = new Map();
        all.forEach((r) => {
          const k = first(r, i);
          m.set(k, (m.get(k) || 0) + 1);
        });
        const S2 = [...m].sort((a, b) => (a[0] === NO) - (b[0] === NO) || b[1] - a[1]),
          most = Math.max(4, Math.min(12, Math.floor((foot - top) / 34))),
          keep2 =
            S2.length > most ? [...S2.filter((x) => x[0] !== NO).slice(0, most - (m.has(NO) ? 2 : 1))] : S2.filter((x) => x[0] !== NO),
          K = new Set(keep2.map((x) => x[0])),
          rest = S2.filter((x) => x[0] !== NO && !K.has(x[0]));
        if (rest.length) keep2.push(["Andre", add(rest, (x) => x[1]), rest.map((x) => x[0])]);
        if (m.has(NO)) keep2.push([NO, m.get(NO)]);
        return keep2;
      },
      N = cols.map(lab),
      nm = (r, c) => {
        const k = first(r, cols[c]);
        return N[c].some((x) => x[0] === k) ? k : "Andre";
      };
    const run = !hot && (playing || S.t < S.to) && !A.notime ? new Set(all.filter(lit)) : null,
      H2 = hot?.who ? new Set(all.filter((r) => nm(r, hot.who[0]) === hot.who[1])) : run,
      gap = Math.min(14, ((foot - top) * 0.35) / Math.max(...N.map((x) => x.length))),
      bw = sm ? 8 : 11,
      X = (c) => (sm ? 6 + (c * (W - 20)) / 3.05 : W * [0.015, 0.27, 0.52, 0.765][c]),
      at = N.map((L) => {
        const u = (foot - top - gap * (L.length - 1)) / n;
        let y = top;
        return new Map(
          L.map(([k, v, o]) => {
            const q = { y, h: v * u, u, v, o, l: 0, r: 0 };
            y += v * u + gap;
            return [k, q];
          }),
        );
      });
    cols.forEach((i, c) => write(RO[i][0], X(c), top - 22, { b: 1, z: sm ? 13 : 14.5, halo: C.stage }));
    if (!sm) cols.forEach((i, c) => write(RO[i][2], X(c), top - 7, { z: 12, soft: 1, halo: C.stage, w: W * 0.22 }));
    const lw = (c) => {
      if (sm) return X(c) + bw;
      g.font = "600 13px system-ui,sans-serif";
      return (
        X(c) + bw + 8 + Math.min(W * 0.155, Math.max(...N[c].map((x) => g.measureText(x[0].replace("departementet", "dep.")).width))) + 46
      );
    };
    for (let c = 0; c < cols.length - 1; c++) {
      const P = new Map();
      all.forEach((r) => {
        const a = nm(r, c),
          b = nm(r, c + 1),
          k = a + "\u0001" + b + "\u0001" + r.color;
        const o = P.get(k) || { a, b, col: r.color, n: 0, on: 0 };
        o.n++;
        if (!H2 || H2.has(r)) o.on++;
        P.set(k, o);
      });
      const ia = N[c].map((x) => x[0]),
        ib = N[c + 1].map((x) => x[0]),
        x1 = lw(c),
        x2 = X(c + 1),
        m = (x1 + x2) / 2;
      [...P.values()]
        .sort((p, q) => ia.indexOf(p.a) - ia.indexOf(q.a) || ib.indexOf(p.b) - ib.indexOf(q.b) || p.col.localeCompare(q.col))
        .forEach((o) => {
          const a = at[c].get(o.a),
            b = at[c + 1].get(o.b),
            ya = a.y + a.r,
            yb = b.y + b.l,
            ha = o.n * a.u,
            hb = o.n * b.u;
          a.r += ha;
          b.l += hb;
          const band = (f, al) => {
            if (!f) return;
            const h1 = Math.max(0.7, ha * f),
              h2 = Math.max(0.7, hb * f);
            g.fillStyle = rgba(C[o.col], al);
            g.beginPath();
            g.moveTo(x1, ya);
            g.bezierCurveTo(m, ya, m, yb, x2, yb);
            g.lineTo(x2, yb + h2);
            g.bezierCurveTo(m, yb + h2, m, ya + h1, x1, ya + h1);
            g.fill();
          };
          if (o.b === NO || o.a === NO) {
            band(1, H2 ? 0.05 : 0.1);
            if (H2) band(o.on / o.n, 0.3);
          } else {
            band(1, H2 ? 0.09 : 0.38);
            if (H2) band(o.on / o.n, 0.7);
          }
        });
    }
    cols.forEach((i, c) => {
      const L = N[c],
        any = new Map();
      all.forEach((r) => roOf(r, i).forEach((k) => any.set(k, (any.get(k) || 0) + 1)));
      let last = 0;
      L.forEach(([k, v, o]) => {
        const q = at[c].get(k),
          un = k === NO,
          y = q.y + q.h / 2 + 4.5,
          cnt = o ? v : any.get(k) || v;
        tile2(X(c), q.y, bw, Math.max(2, q.h), un ? C.mute : C.accent, un ? 0.45 : 0.95, 3);
        const ty = Math.max(y, last + (sm ? 14 : 16));
        last = ty;
        const s2 = k.replace("departementet", sm ? "" : "dep.");
        write(s2, X(c) + bw + 7, ty, { b: !un, soft: un, z: sm ? 11.5 : 13, halo: C.stage, w: sm ? W / 3 - 56 : W * 0.155 });
        g.font = (un ? "400 " : "600 ") + (sm ? 11.5 : 13) + "px system-ui,sans-serif";
        write(nf(cnt), X(c) + bw + 13 + Math.min(g.measureText(s2).width, sm ? W / 3 - 56 : W * 0.155), ty, {
          z: sm ? 11 : 12.5,
          soft: 1,
          halo: C.stage,
        });
        hitsX.push([
          X(c) - 3,
          Math.min(q.y, ty - 13),
          lw(c) - X(c) + (sm ? W / 3 - 30 : 0),
          Math.max(18, q.h),
          {
            id: "wh" + c + k,
            ghost: 1,
            who: [c, k],
            pickw: o ? null : [RO[i][0], k],
            name: k + ": " + nf(cnt) + (cnt === 1 ? " tjeneste" : " tjenester") + (bodyT(k) ? ". " + bodyT(k) : ""),
          },
        ]);
      });
    });
  }
  function pickWho([h, k]) {
    const go = () => {
      const c = colBy(h);
      S.cols.add(A.cols.indexOf(c));
      setF(c, { in: [k] });
    };
    if (A.dept) {
      const d = A.name;
      addEventListener(
        "hashchange",
        () =>
          setTimeout(() => {
            clearAll();
            const a = colBy(RO[0][0]);
            if (h !== RO[0][0]) setF(a, { in: [d] });
            go();
          }, 60),
        { once: true },
      );
      location.hash = "tjenester";
    } else go();
  }
  /* The cards in the window: one role under the other, with what each rests on */
  const roCard = (k, h, s, names, ...kids) =>
    el(
      "section",
      { class: "roc" + (names.length ? "" : " unk") },
      el("span", { class: "roi" }, ico("ro" + k, 22)),
      el(
        "div",
        {},
        el("p", { class: "soft" }, h + ". " + s),
        el(
          "h3",
          {},
          names.length
            ? names.map((n, i) => [
                i ? el("span", { class: "soft" }, " og ") : null,
                n,
                bodyT(n) ? el("span", { class: "tg" }, bodyT(n)) : null,
              ])
            : "Vet ikke",
        ),
        ...kids,
      ),
    );
  function rolesTab(t, r) {
    const q = t.ro,
      law = (k) => t.law.find((l) => l[0] === k) || [k],
      unread = el("p", { class: "soft" }, "Vi har ikke funnet det i reglene vi har lest. Det betyr ikke at ingen har rollen."),
      K = [];
    const klage = q.k.length
      ? q.k.map(([n, dl, tx, ps]) =>
          el(
            "div",
            {},
            dl
              ? el(
                  "div",
                  { class: "two2 dl" },
                  el("p", {}, el("span", { class: "soft" }, "Loven sier"), el("b", {}, "Departementet")),
                  el("p", {}, el("span", { class: "soft" }, "Gjør det nå"), el("b", {}, n.join(", "))),
                )
              : null,
            el("p", {}, tx),
            ps.map((p) => refBox(p.slice(0, 6), null, 0, p[6])),
          ),
        )
      : [q.no ? el("p", {}, "Vedtaket kan ikke klages på.") : unread];
    K.push(
      roCard(
        "a",
        RO[0][0],
        RO[0][2],
        q.a.map((x) => x[0]),
        q.a.length
          ? q.a.map(([m, ks]) =>
              el(
                "p",
                { class: "soft" },
                q.a.length > 1 ? m + ": " : "Etter ",
                ks.map((k, i) => [i ? ", " : "", wbtn((law(k)[4] || k).split(" – ")[0], { t: "law", k })]),
              ),
            )
          : unread,
      ),
      roCard(
        "u",
        RO[1][0],
        RO[1][2],
        q.u,
        q.o ? el("p", { class: "soft" }, "Ligger under " + q.o + ". ", q.os ? out(q.os, "Enhetsregisteret") : null) : null,
        t.src[0]
          ? el("p", { class: "soft" }, "Vi leste det her: ", out(t.src[0][1], t.src[0][0]))
          : el("p", { class: "soft" }, "KI har lest i loven at oppgaven ligger her."),
      ),
      roCard("k", RO[2][0], RO[2][2], q.kn, ...klage),
      roCard(
        "t",
        RO[3][0],
        RO[3][2],
        q.tn,
        q.t.length
          ? [
              q.tn.length
                ? null
                : el("p", { class: "soft" }, "Lovene sier noe om tilsyn, men ikke hvem som fører tilsyn med den som gir denne tjenesten."),
              q.t.slice(0, 6).map(([n, k, no, tl, nm, s]) => refBox([k, no, n.join(" og "), tl, nm, null], null, 0, s)),
              q.tn.some((n) => /departementet$/.test(n))
                ? el("p", {}, "Loven sier departementet. Oppgaven kan være gitt videre til andre, for eksempel statsforvalteren.")
                : null,
              el("p", { class: "soft" }, "Tilsynet gjelder loven. Det kan gjelde en annen del av den enn denne tjenesten."),
            ]
          : unread,
      ),
    );
    return [
      "roller",
      "Hvem gjør hva",
      0,
      [
        el(
          "div",
          { class: "aih" },
          kib("KI har lest klagereglene og koblet tjenesten til lovene. Et program har funnet setningene om tilsyn i lovteksten."),
          el("h3", {}, "Fire roller, og hva de bygger på"),
        ),
        el("div", { class: "rocs" }, K),
        el("p", { class: "soft" }, "Hvem som betaler, og hvem som gir veiledning, har vi ikke lest ennå."),
      ],
    ];
  }
  function lawRoles(L, k, V) {
    const s = WD.sup[k] || [],
      u = new Map();
    V.forEach((r) => r.ro[1].forEach((n) => u.set(n, (u.get(n) || 0) + 1)));
    const kl = new Map();
    V.forEach((r) => r.ro[2].forEach((n) => kl.set(n, (kl.get(n) || 0) + 1)));
    const names = [...new Set(s.flatMap((x) => x[0]))].map((n) => (n === "Departementet" ? L.m[0] || n : n)),
      cnt = (m) =>
        [...m]
          .sort((a, b) => b[1] - a[1])
          .map(([n, c]) => n + " (" + nf(c) + ")")
          .join(", ");
    return [
      "roller",
      "Hvem gjør hva",
      0,
      [
        el(
          "div",
          { class: "rocs" },
          roCard(
            "a",
            RO[0][0],
            k[0] === "l" ? "Stortinget har vedtatt loven. Departementet har ansvaret for den" : RO[0][2],
            L.m,
            el("p", { class: "soft" }, "Slik står det hos Lovdata."),
          ),
          roCard(
            "u",
            RO[1][0],
            "De som gir tjenestene som bygger på loven",
            [...u]
              .sort((a, b) => b[1] - a[1])
              .slice(0, 3)
              .map((x) => x[0]),
            u.size
              ? el("p", { class: "soft" }, "Antall tjenester: " + cnt(u) + ".")
              : el("p", { class: "soft" }, "Vi har ikke knyttet noen tjeneste til denne."),
          ),
          roCard(
            "k",
            RO[2][0],
            "Der klagene på tjenestene går",
            [...kl]
              .sort((a, b) => b[1] - a[1])
              .slice(0, 3)
              .map((x) => x[0]),
            kl.size ? el("p", { class: "soft" }, "Antall tjenester: " + cnt(kl) + ".") : null,
          ),
          roCard(
            "t",
            RO[3][0],
            RO[3][2],
            names,
            s.map(([n, no, tl, q]) => refBox([k, no, n.join(" og "), tl, (L.n || L.t).split(" – ")[0], null], null, 0, q)),
            s.length ? null : el("p", { class: "soft" }, "Vi fant ingen setning i teksten som sier hvem som fører tilsyn."),
          ),
        ),
      ],
    ];
  }
  function deptRoles(m) {
    const n = m.n,
      V = surf("tjenester").rows,
      docs = surf("lover").rows.filter((r) => depName(r.dep) === n).length,
      f = (i) => V.filter((r) => r.ro[i].includes(n)).length,
      own = V.filter((r) => r.ro[0].includes(n)),
      top2 = (i) => {
        const c = new Map();
        own.forEach((r) => r.ro[i].forEach((k) => c.set(k, (c.get(k) || 0) + 1)));
        return [...c].sort((a, b) => b[1] - a[1]).slice(0, 4);
      },
      ln = (w, i, k, c) =>
        el(
          "li",
          {},
          w ? el("span", { class: "soft" }, w + ": ") : null,
          el("button", { type: "button", class: "lnk", onclick: () => pickWho([RO[i][0], k]) }, k + " (" + nf(c) + ")"),
        );
    return [
      el("h3", {}, "Rollene departementet har"),
      el(
        "ul",
        {},
        el(
          "li",
          {},
          el("span", { class: "soft" }, "Ansvarlig for: "),
          nf(docs) + " lover og forskrifter, og reglene bak " + nf(own.length) + " tjenester",
        ),
        el("li", {}, el("span", { class: "soft" }, "Gir selv: "), nf(f(1)) + " av de 722 tjenestene"),
        f(3) ? ln("Fører tilsyn etter loven bak", 3, n, f(3)) : null,
      ),
      top2(1).length ? el("h3", {}, "De som utfører") : null,
      el(
        "ul",
        {},
        top2(1).map(([k, c]) => ln("", 1, k, c)),
      ),
      top2(2).length ? el("h3", {}, "Dit klagene går") : null,
      el(
        "ul",
        {},
        top2(2).map(([k, c]) => ln("", 2, k, c)),
      ),
    ];
  }
  /* ---- The landing picture: the state's money on both sides, and in the middle the cone of laws, regulations, guidance, services, forms and solutions, cut in one slice for each
   ministry. Above it wait the rules from the EU and Stortinget. As time runs, rules come into being, changes fly in, and the money moves. ---- */
  const bornOf = (r) => {
      if (r.born !== undefined) return r.born;
      let b = null;
      if (r.i != null && DATA.docs[r.i]?.[1] < 2) {
        const m = /^\d{4}-\d\d-\d\d/.exec(DATA.docs[r.i][4]);
        b = m ? num(m[0]) : null;
        if (!Number.isFinite(b)) b = null;
      }
      return (r.born = b);
    },
    longW = () => !A.yearly && S.to - S.from > 1500,
    fresh2 = (r) => (longW() ? r.hits.some((h) => h > S.t - 240 && h <= S.t) : timedLit(r)),
    depShort = (i) =>
      i < 0
        ? "Uten departement"
        : depName(i)
            .replace(/departementet$/, "")
            .replace(/s$/, "")
            .replace(/^(Finan|Utenrik)$/, "$1s")
            .replace(/^Statsministerens kontor.*/, "Statsministeren");
  /* The pyramid as on the portal: flat sides, one for each ministry, as wide as its share of the state budget. Laws on top, then regulations, guidance, and services with forms and solutions. */
  const SIDES = [
      "Helse",
      "Barne",
      "Kunnskap",
      "Kultur",
      "Arbeids",
      "Kommunal",
      "Digital",
      "Statsminister",
      "Stortinget",
      "Utenriks",
      "Forsvar",
      "Justis",
      "Finans",
      "Nærings",
      "Landbruk",
      "Klima",
      "Energi",
      "Samferdsel",
    ],
    LEAST = 6 / 360,
    LAYN = ["lover", "forskrifter", "veiledere", "tjenester, skjemaer og løsninger"];
  function coneLay(rows, top, sm, jump) {
    const land = !!A.river;
    if (land && !sm) top += 26;
    const money = land && S.money && S.dep === "" && !S.q,
      cx = W / 2,
      D2 = new Map();
    rows.forEach((r) => D2.set(r.dep, (D2.get(r.dep) || 0) + 1));
    const cut = D2.size > 2,
      std = A.order || A.kinds.map((_, i) => i),
      grp = [];
    for (const i of std) {
      const b = rows.filter((r) => r.kind === i);
      if (!b.length) continue;
      const j = A.dept || A.kinds[0][0] !== "Lov" ? -1 : i >= 3 && i <= 5 ? 3 : i,
        L = j === 3 && grp.find((x) => x.j === 3);
      L ? (L.b.push(...b), L.k.push(i)) : grp.push({ b, i, j, k: [i] });
    }
    const full = grp.length === 4 && grp.every((x, q) => x.j === q),
      BB = full
        ? [
            [0.07, 0.36],
            [0.4, 0.76],
            [0.8, 0.88],
            [0.92, 1.1],
          ]
        : (() => {
            const wt = grp.map((x) => Math.sqrt(x.b.length) + 9),
              ws = add(wt),
              room = 1.03 - 0.04 * (grp.length - 1);
            let r = 0.07;
            return wt.map((w) => {
              const a = r,
                b = a + (w / ws) * room;
              r = b + 0.04;
              return [a, b];
            });
          })();
    const TILT = 0.3,
      HI = 1.34,
      head = land ? (sm ? 52 : 58) : 14,
      foot = cut && !sm ? 44 : 12,
      cw = money ? (sm ? W * 0.62 : W * 0.46) : W * 0.84,
      s = Math.max(60, Math.min((H - top - head - foot) / (1.1 * (HI + TILT) - 0.07 * HI), cw / 2 / 1.1)),
      y0 = top + head + Math.max(0, (H - top - head - foot - s * (1.1 * (HI + TILT) - 0.07 * HI)) / 2),
      yr = (r) => y0 + (r - 0.07) * HI * s,
      y1 = yr(1.1),
      half = (y) => clamp((y - y0) / (HI * s) + 0.07, 0.07, 1.1) * s;
    const rank = (d) => {
        const n = d < 0 ? "~" : depName(d),
          i = SIDES.findIndex((o) => n.startsWith(o));
        return i < 0 ? 99 : i;
      },
      S3 = cut ? [...D2].sort((a, b) => rank(a[0]) - rank(b[0])) : [[null, rows.length]],
      am = S3.map(([d]) => (d != null && d >= 0 ? DATA.grant[d] || 0 : 0));
    let part;
    if (cut && add(am) > 0) {
      const W2 = am.map(() => false);
      for (let more = true; more; ) {
        const pool = add(am.map((a, i) => (W2[i] ? 0 : a))) || 1,
          rest = 1 - W2.filter(Boolean).length * LEAST;
        part = am.map((a, i) => (W2[i] ? LEAST : (a / pool) * rest));
        more = false;
        part.forEach((p, i) => {
          if (!W2[i] && p < LEAST - 1e-9) {
            W2[i] = true;
            more = true;
          }
        });
      }
    } else part = S3.map(() => 1 / S3.length);
    let a = 0;
    const sect = S3.map(([d, n], j) => {
        const w = part[j] * Math.PI * 2,
          m = Math.max(1, Math.ceil(w / (Math.PI / 9) - 1e-9)),
          o = { d, n, a, w, m, st: w / m };
        a += w;
        return o;
      }),
      sOf = new Map(sect.map((x) => [x.d, x])),
      folds = sect.flatMap((x) =>
        Array.from({ length: x.m }, (_, k) => ({ s: x, a: x.a + k * x.st, b: x.a + (k + 1) * x.st, edge: k === 0 })),
      );
    cone = { cx, bands: [], tilt: TILT, sect: cut ? sect : [], folds, tiers: [], hits: [], y0, y1, half, s, land: land && !sm, top, sm };
    grp.forEach(({ b, i, k }, q) => {
      const [r0, r1] = BB[q],
        G3 = new Map();
      b.forEach((r) => {
        const d = cut ? r.dep : null;
        (G3.get(d) || G3.set(d, []).get(d)).push(r);
      });
      for (const [d, L] of G3) {
        const x = sOf.get(d),
          n = L.length,
          sp0 = x.w * 0.9,
          R = Math.max(1, Math.min(n, Math.round(((r1 - r0) * 1.25) / Math.sqrt((((r1 * r1 - r0 * r0) / 2) * sp0 * 1.25) / n)))),
          rr = Array.from({ length: R }, (_, l) => r0 + ((r1 - r0) * (l + 0.5)) / R),
          sum = add(rr);
        L.sort((p, z) => p.kind - z.kind || (z.pay?.[0]?.[1] || 0) - (p.pay?.[0]?.[1] || 0) || z.size - p.size);
        let m = 0,
          acc = 0;
        const cell = Math.sqrt(((r1 - r0) / R) * s * 1.25 * ((((sp0 * (r0 + r1)) / 2) * s) / Math.max(1, n / R)));
        rr.forEach((rad, l) => {
          acc += rad;
          const to = l === R - 1 ? n : Math.round((acc / sum) * n),
            c = to - m;
          for (let z = 0; m < to; m++, z++) {
            const th = x.a + x.w * 0.05 + ((z + 0.5) / c) * sp0,
              f = Math.min(x.m - 1, Math.floor((th - x.a) / x.st)),
              mid = x.a + (f + 0.5) * x.st,
              R2 = (rad * s * Math.cos(x.st / 2)) / Math.cos(th - mid),
              r = L[m],
              yy = yr(rad);
            put(
              r,
              cx + R2 * Math.cos(th + spin),
              yy + R2 * TILT * Math.sin(th + spin),
              clamp(cell * 0.27 + (r.size > 150 ? 2.2 : r.size > 60 ? 1.3 : r.size > 15 ? 0.5 : 0), sm ? 0.8 : 1.05, 6.5),
            );
            pos.get(r.id).cone = [R2, yy, th];
          }
        });
      }
      cone.bands.push([yr(r0), r0 * s, yr(r1), r1 * s, A.kinds[i][1]]);
      cone.tiers.push({
        n: full ? LAYN[q] : k.map((z) => A.kinds[z][0].toLowerCase()).join(", "),
        c: A.kinds[i][1],
        b: b.map((r) => bornOf(r) ?? -1e9).sort((p, z) => p - z),
      });
    });
    cone.big = rows
      .filter((r) => r.kind === 0 && (r.size >= 60 || r.pay))
      .sort((p, q) => (q.pay?.[0]?.[1] || 0) - (p.pay?.[0]?.[1] || 0) || q.size - p.size)
      .slice(0, 16);
    if (!calm && jump !== true && coneId !== A.id) {
      coneId = A.id;
      whirl = playing ? 0.5 : 1.2;
    }
    cone.year = land && sm;
    if (cone.land) {
      const E = surf("lovendringer").rows,
        R = clamp(s * 0.24, 38, 78),
        dx = Math.min(clamp(s * 0.95, 172, W * 0.22), money ? W - clamp(W * 0.19, 262, 318) - 34 - cx - R : 1e9),
        q = (name, L, x, c) => ({ name, L, x, y: top + R - 22, R, c });
      cone.wait = [
        q(
          "EU",
          E.filter((r) => r.wait && r.kind === 2)
            .map((r) => r.adopted ?? -1e9)
            .sort((p, z) => p - z),
          cx - dx,
          "law",
        ),
        q(
          "Stortinget",
          [
            ...E.filter((r) => r.wait && r.kind === 3).map(() => num("2026-10-01")),
            ...DATA.coming
              .filter((c) => DATA.docs[c[1]][1] === 0 && (c[0] == null || c[0] > TODAY))
              .map((c) => {
                const m = /(\d{4}-\d\d-\d\d)/.exec(c[2] || "");
                return m ? num(m[1]) : num("2026-06-01");
              }),
          ].sort((p, z) => p - z),
          cx + dx,
          "dep",
        ),
      ];
    }
    if (money) coneMoney(cx, half, top, sm, y0, y1);
  }
  /* The state's money: in on the left, out on the right, in the same groups and the same order as on the portal's budget page. A band is as thick as its amount. */
  const pctW = (a, b) => {
      const q = b / a - 1;
      return Math.abs(q) < 5e-4 ? " (0 %)" : " (" + (q >= 0 ? "+" : "−") + nf(Math.abs(q) * 100, 1) + " %)";
    },
    THEN = { "Ukraina og andre land": "Andre land", "Strøm- og bostøtte": "Bostøtte" };
  function coneMoney(cx, half, top, sm, y0, y1) {
    const k = A.riverAt(S.t),
      old = S.t < 0,
      yy4 = 2014 + k;
    for (const side of ["in", "out"]) {
      const L = A.river.filter((x) => x.side === side && x.a[k] > 0),
        sum = add(L, (x) => x.a[k]),
        ys = top + (sm ? 22 : 12),
        av = H - ys - 10,
        lw = side === "in" ? clamp(W * 0.15, 150, 230) : clamp(W * 0.19, 262, 318),
        xo = side === "in" ? (sm ? 4 : lw + 10) : sm ? W - 10 : W - lw - 20,
        slot = sm ? 4 : Math.min(44, (av / L.length) * 0.93),
        high = (z) => add(L, (x) => Math.max(slot, (x.a[k] / sum) * z + (sm ? 2 : 7)));
      let lo = 0,
        hi = av * 1.3;
      for (let q = 0; q < 24; q++) {
        const m = (lo + hi) / 2;
        high(m) > av ? (hi = m) : (lo = m);
      }
      const K = lo,
        span = (y1 - y0) * 0.66;
      let yy = ys,
        c = y0 + (y1 - y0) * 0.31;
      L.forEach((x) => {
        const p = x.a[k] / sum,
          h = Math.max(1.5, p * K),
          room = Math.max(slot, p * K + (sm ? 2 : 7)),
          y = yy + (room - h) / 2,
          ch = p * span,
          m = yy + room / 2;
        ribs.push({
          x,
          side,
          x0: xo,
          y,
          h,
          cy: c,
          ch,
          v: p,
          cx: side === "in" ? cx - half(c + ch / 2) * 0.5 : cx + half(c + ch / 2) * 0.5,
        });
        if (!sm) {
          const X = side === "in" ? xo - 12 : xo + 20,
            al = side === "in" ? "right" : "left",
            b4 = k && x.a[k - 1] > 0 ? x.a[k - 1] : null,
            now = nf(x.a[k]),
            t2 = b4 ? nf(b4) + " → " + now + pctW(b4, x.a[k]) : now + " mrd.",
            pc = nf(p * 100, 1) + " % av alt",
            nm = (yy4 < 2023 && THEN[x.name]) || x.name;
          if (side === "in" && room > 56)
            labels.push(
              { t: nm, x: X, y: m - 13, al, b: 1, z: 15 },
              { t: t2, x: X, y: m + 5, al, z: 14 },
              { t: pc, x: X, y: m + 22, al, z: 13, soft: 1 },
            );
          else if (slot >= 28) {
            labels.push({ t: nm, x: X, y: m - 1.5, al, b: 1, z: 14, w: lw - 10 }, { t: t2, x: X, y: m + 13, al, z: 12.5 });
            g.font = "400 12.5px system-ui,sans-serif";
            const tw = g.measureText(t2).width;
            if (side === "out" && tw + 90 < lw) labels.push({ t: pc, x: X + tw + 10, y: m + 13, al, z: 12.5, soft: 1 });
          } else {
            const s2 = b4 ? now + pctW(b4, x.a[k]) : now;
            g.font = "400 13px system-ui,sans-serif";
            const tw = g.measureText(s2).width + 8;
            labels.push(
              { t: s2, x: side === "in" ? X : X + lw - 12, y: m + 4.5, al: "right", z: 13, soft: 1 },
              { t: nm, x: side === "in" ? X - tw : X, y: m + 4.5, al, b: 1, z: 13.5, w: lw - tw - 14 },
            );
          }
        } else if (h > 32)
          labels.push(
            {
              t: x.name
                .replace("Folk betaler direkte", "Folk")
                .replace("Kommuner og fylker", "Kommuner")
                .replace("Politi, Nav og resten av staten", "Resten av staten"),
              x: side === "in" ? 16 : W - 16,
              y: y + 15,
              al: side === "in" ? "left" : "right",
              z: 12,
              b: 1,
              w: W * 0.29,
            },
            { t: nf(x.a[k]) + " mrd.", x: side === "in" ? 16 : W - 16, y: y + 30, al: side === "in" ? "left" : "right", z: 12 },
          );
        yy += room;
        c += ch;
      });
      const w = old ? "2014" : yy4 >= 2026 && lw > 195 ? yy4 + ", vedtatt" : yy4;
      labels.push({
        t: (side === "in" ? "Kommer inn " : "Går ut ") + w,
        x: sm ? (side === "in" ? 12 : W - 12) : side === "in" ? xo - 2 : xo + 20 + 31,
        y: sm ? top + 10 : top - 14,
        al: sm ? (side === "in" ? "left" : "right") : side === "in" ? "right" : "left",
        z: sm ? 12.5 : 15,
        b: 1,
        ki: side === "out",
      });
      if (!sm && old)
        labels.push({
          t: "Første år vi har tall for",
          x: side === "in" ? xo - 2 : xo + 20,
          y: top - 32,
          al: side === "in" ? "right" : "left",
          z: 12.5,
          soft: 1,
        });
    }
    cone.k = k;
  }
  /* What is drawn anew for every frame: the sides, the names, the waiting rules, the year and all that moves */
  function coneBack(e) {
    const { cx, tilt: T, bands, folds } = cone,
      P = (r, y, th) => [cx + r * Math.cos(th), y + r * T * Math.sin(th)],
      Q = folds.map((f) => ({ f, z: Math.sin((f.a + f.b) / 2 + spin) })).sort((a, b) => a.z - b.z);
    g.globalAlpha = 0.94 * e;
    g.fillStyle = C.stage;
    g.beginPath();
    {
      const R = cone.half(cone.y1) * 0.97,
        q = cone.half(cone.y0);
      g.moveTo(cx - q, cone.y0);
      g.lineTo(cx - R, cone.y1);
      g.ellipse(cx, cone.y1, R, R * T, 0, Math.PI, 0, true);
      g.lineTo(cx + q, cone.y0);
    }
    g.fill();
    for (const front of [0, 1])
      for (const [ya, ra, yb, rb, c] of bands) {
        for (const { f, z } of Q) {
          const on = z > -0.16;
          if (on !== !!front) continue;
          const A1 = P(ra, ya, f.a + spin),
            A2 = P(ra, ya, f.b + spin),
            B2 = P(rb, yb, f.b + spin),
            B1 = P(rb, yb, f.a + spin);
          g.beginPath();
          g.moveTo(...A1);
          g.lineTo(...A2);
          g.lineTo(...B2);
          g.lineTo(...B1);
          g.closePath();
          if (front) {
            g.globalAlpha = 0.93 * e;
            g.fillStyle = C.stage;
            g.fill();
            g.globalAlpha = (0.05 + 0.1 * Math.max(0, z)) * e * (hot?.dep != null && hot.dep === f.s.d ? 2.6 : 1);
            g.fillStyle = C[c];
            g.fill();
          } else {
            g.globalAlpha = 0.03 * e;
            g.fillStyle = C[c];
            g.fill();
          }
          g.globalAlpha = (front ? 0.34 : 0.09) * e;
          g.strokeStyle = C.soft;
          g.lineWidth = 1;
          g.beginPath();
          g.moveTo(...A1);
          g.lineTo(...A2);
          g.moveTo(...B1);
          g.lineTo(...B2);
          if (f.edge && folds.length > 1) {
            g.moveTo(...A1);
            g.lineTo(...B1);
          }
          g.stroke();
        }
      }
    g.globalAlpha = 1;
  }
  const seen2 = (L, d) => {
    let lo = 0,
      hi = L.length;
    while (lo < hi) {
      const m = (lo + hi) >> 1;
      L[m] <= d ? (lo = m + 1) : (hi = m);
    }
    return lo;
  };
  /* How many there are of each on the day that is shown, in the heading over the picture */
  function coneKey() {
    const n = cone.tiers.map((t) => nf(seen2(t.b, S.t))),
      k = n.join();
    if (coneKey.k === k && $("say").querySelector(".ck3")) return;
    coneKey.k = k;
    $("say").replaceChildren(
      el("b", {}, "Norge i ett bilde"),
      el(
        "span",
        { class: "ck3" },
        cone.tiers.map((t, i) =>
          el(
            "span",
            {},
            el("i", i < 2 ? { class: "pg", style: "color:" + C[t.c] } : { style: "background:" + C[t.c] }, i < 2 ? "§" : null),
            n[i] + " " + t.n,
          ),
        ),
      ),
    );
  }
  function coneFront(e) {
    const { cx, tilt: T, sect, half, y1, sm } = cone,
      past = S.t < TODAY - 2,
      Z = clamp(cone.s / 15, 13.5, 18);
    cone.hits = [];
    if (A.river && !sm) coneKey();
    if (sect.length && !sm) {
      const R = half(y1),
        used = [];
      g.font = "500 " + Z + "px system-ui,sans-serif";
      for (const s of [...sect].sort((a, b) => b.w - a.w || b.n - a.n)) {
        const m = s.a + s.w / 2 + spin,
          z = Math.sin(m),
          co = Math.cos(m);
        if (z < -0.05) continue;
        const t = depShort(s.d),
          w = g.measureText(t).width,
          x = cx + (R + 13) * co,
          y = y1 + (R + 14) * T * z + Z * 0.8,
          l = co < -0.35 ? x - w * 0.85 : co > 0.35 ? x - w * 0.15 : x - w / 2;
        if (
          l < 4 ||
          l + w > (ribs.length && co > 0 ? W - clamp(W * 0.19, 262, 318) - 26 : W - 4) ||
          y > H - 3 ||
          used.some((u) => l < u[0] + u[2] + 12 && l + w + 12 > u[0] && Math.abs(y - u[1]) < Z + 3)
        )
          continue;
        used.push([l, y, w]);
        g.globalAlpha = clamp((z + 0.05) * 4, 0, 1) * e;
        write(t, l, y, { z: Z, halo: C.stage, b: hot?.dep === s.d });
        g.globalAlpha = 1;
        if (s.d >= 0)
          cone.hits.push([
            l - 4,
            y - Z,
            w + 8,
            Z + 7,
            {
              id: "st" + s.d,
              ghost: 1,
              dep: s.d,
              name:
                depName(s.d) +
                ": " +
                (DATA.grant[s.d] ? nf(DATA.grant[s.d], DATA.grant[s.d] < 10 ? 1 : 0) + " mrd. kr i 2027. " : "") +
                nf(s.n) +
                " lover, regler og tjenester. Trykk for detaljer.",
            },
          ]);
      }
      const u2 = [];
      for (const r of cone.big) {
        const p = pos.get(r.id);
        if (!p?.cone || p.z < 0.05 || (bornOf(r) ?? -1e9) > S.t) continue;
        const t = r.name.split(" – ")[0],
          l = p.x + p.r + 7;
        g.font = "600 " + Z + "px system-ui,sans-serif";
        const w = g.measureText(t).width;
        if (
          u2.some((q) => Math.abs(p.y - q[1]) < Z + 4 && l < q[0] + q[2] && l + w > q[0]) ||
          cone.wait?.some((q) => l < q.x + q.R && l + w > q.x - q.R - 6 && p.y < q.y + q.R + 64)
        )
          continue;
        u2.push([l, p.y, w]);
        g.globalAlpha = clamp((p.z - 0.05) * 5, 0, 1) * e;
        parSign(p.x, p.y, p.r * 3.5 + 5, C.ink);
        write(t, l, p.y + Z * 0.34, { z: Z, b: 1, halo: C.stage });
        g.globalAlpha = 1;
        cone.hits.push([p.x - 6, p.y - Z * 0.7, w + p.r + 16, Z * 1.4, r]);
        if (u2.length > 4) break;
      }
    }
    const N = String(new Date(T0 + S.t * 864e5).getUTCFullYear());
    if (cone.year) write(N, cx, cone.y0 - 12, { al: "center", b: 1, z: 26, halo: C.stage });
    if (cone.wait) {
      write(N, cx, cone.y0 - 16, { al: "center", b: 1, z: clamp(cone.s / 9, 22, 34), halo: C.stage });
      const tt = playing ? Math.min(S.t, figures.t ?? S.t) : S.t,
        eu = euAt(S.from, tt);
      for (const q of cone.wait) {
        const isE = q.name === "EU",
          n = seen2(q.L, tt),
          R = isE ? q.R - 9 : q.R,
          c = (R / Math.sqrt(q.L.length)) * 0.98;
        for (const [on, al] of [
          [1, 0.95],
          [0, 0.16],
        ]) {
          g.globalAlpha = al * e;
          for (let k = on ? 0 : n; k < (on ? n : q.L.length); k++) {
            const d = c * Math.sqrt(k + 0.5),
              a = k * G + spin * 0.25;
            parSign(q.x + d * Math.cos(a), q.y + d * Math.sin(a), c * 1.75, C.dep);
          }
        }
        g.globalAlpha = e;
        if (isE) {
          const all = euAt(S.from, S.to),
            T2 = all.n + all.w || 1,
            p0 = -Math.PI / 2,
            a1 = p0 + (eu.n / T2) * Math.PI * 2,
            a2 = a1 + (eu.w / T2) * Math.PI * 2;
          g.lineWidth = 6;
          g.strokeStyle = C.line;
          g.beginPath();
          g.arc(q.x, q.y, q.R - 1, 0, 7);
          g.stroke();
          g.strokeStyle = C.guide;
          g.beginPath();
          g.arc(q.x, q.y, q.R - 1, p0, a1);
          g.stroke();
          if (eu.w) {
            g.strokeStyle = C.dep;
            g.beginPath();
            g.arc(q.x, q.y, q.R - 1, a1 + 0.02, Math.max(a1 + 0.03, a2));
            g.stroke();
          }
        }
        g.globalAlpha = 1;
        write(q.name, q.x, q.y + q.R + 20, { al: "center", b: 1, z: Z });
        if (isE) {
          write(nf(eu.n) + " i bruk", q.x, q.y + q.R + 38, { al: "center", z: 14, b: 1, c: "guide" });
          write(S.t < num("2024-01-01") ? "venter: sjekket fra 2024" : nf(n) + " venter", q.x, q.y + q.R + 55, {
            al: "center",
            z: S.t < num("2024-01-01") ? 12 : 14,
            b: S.t >= num("2024-01-01"),
            c: S.t < num("2024-01-01") ? null : "dep",
            soft: S.t < num("2024-01-01"),
          });
        } else write(nf(n) + " venter", q.x, q.y + q.R + 38, { al: "center", z: 14, b: 1, c: "dep" });
        cone.hits.push([
          q.x - q.R,
          q.y - q.R,
          q.R * 2,
          q.R * 2 + 42,
          {
            id: "wait" + q.name,
            ghost: 1,
            to: "lovendringer",
            name: isE
              ? "EU: " +
                nf(eu.n) +
                " regler fra " +
                eu.y0 +
                " til " +
                eu.y1 +
                " er i bruk, fordi en norsk lov eller forskrift viser til dem. " +
                (S.t < num("2024-01-01")
                  ? "Vi har bare sjekket hva som venter fra 2024."
                  : nf(n) + " nye regler venter, for ingen norsk regel viser til dem ennå.") +
                " Trykk for detaljer."
              : "Stortinget: " +
                nf(n) +
                " av " +
                nf(q.L.length) +
                " lovendringer og forslag som ikke gjelder ennå, var kommet til på denne dagen. Trykk for detaljer.",
          },
        ]);
      }
    }
    if (playing) coneFly();
    if (ribs.length) coneLights();
  }
  /* The changes on their way in: a sample, so that the eye can follow */
  /* The day within the year is not in the data, so a year's rules are spread evenly over it */
  const euIn = () => {
    if (euIn.L || !ORG?.ef) return euIn.L || [];
    const L = [];
    for (const y in ORG.ef) {
      const P = ORG.ef[y],
        a = num(y + "-01-01"),
        b = Math.min(num(y + "-12-31"), TODAY),
        o = P.map((p, i) => [(i * 7919) % 104729, p]).sort((u, v) => u[0] - v[0]);
      o.forEach(([, p], i) => L.push([a + ((i + 0.5) / o.length) * (b - a), p[0], p[1]]));
    }
    return (euIn.L = L.sort((a, b) => a[0] - b[0]));
  };
  function coneFly() {
    const F = (coneFly.F ||= [
        ...DATA.changes,
        ...DATA.coming.filter((c) => c[0] != null && c[0] > TODAY - 2).map((c) => [c[0], c[1], c[2], DATA.docs[c[1]][1] === 0 ? 0 : 1]),
      ].sort((a, b) => a[0] - b[0])),
      w = ((S.to - S.from) / 16) * 1.3,
      now = S.tf ?? S.t,
      a = lowB(F, now),
      z = lowB(F, now + w),
      all = lowB(F, S.to) - lowB(F, S.from),
      st = Math.max(1, Math.round(all / (16 / 1.3) / 130));
    const E = euIn(),
      ea = lowB(E, now),
      ez = lowB(E, now + w),
      se = Math.max(1, Math.round((lowB(E, S.to) - lowB(E, S.from)) / (16 / 1.3) / 110));
    for (let ii = a + ea - ez; ii < z; ii++) {
      const eu = ii < a,
        i = eu ? ii - a + ez : ii;
      if (eu ? i % se : i % st) continue;
      const c = eu ? [E[i][0], E[i][1], "", 2] : F[i],
        p = pos.get("d" + c[1]);
      if (!p?.cone || p.a < 0.2) continue;
      const t = clamp(1 - (c[0] - now) / w, 0, 1),
        o = c[3],
        q = o === 2 ? cone.wait?.[0] : o === 0 ? cone.wait?.[1] : null,
        j = ((i * 7919) % 97) / 97;
      let x0, y0, k;
      if (q) {
        x0 = q.x + (j - 0.5) * q.R;
        y0 = q.y + (((i * 104729) % 89) / 89 - 0.5) * q.R * 1.1;
        k = eu ? "guide" : q.c;
      } else {
        const R = cone.half(cone.y1) + 34,
          th = p.cone[2] + spin;
        x0 = cone.cx + R * Math.cos(th);
        y0 = cone.y1 + R * cone.tilt * Math.sin(th) + 26;
        k = "reg";
      }
      const mx = (x0 + p.x) / 2,
        my = Math.min(y0, p.y) - (q ? 0 : 26) - j * 30,
        at = (u) => {
          const v = 1 - u;
          return [v * v * x0 + 2 * v * u * mx + u * u * p.x, v * v * y0 + 2 * v * u * my + u * u * p.y];
        },
        [x, y] = at(t),
        [xb, yb] = at(Math.max(0, t - 0.1)),
        g2 = g.createLinearGradient(xb, yb, x, y);
      g2.addColorStop(0, rgba(C[k], 0));
      g2.addColorStop(1, rgba(C[k], 0.9));
      g.strokeStyle = g2;
      g.lineWidth = 1.7;
      g.beginPath();
      g.moveTo(xb, yb);
      g.lineTo(x, y);
      g.stroke();
      parSign(x, y, 10, C.shine);
      if (t > 0.93) {
        g.strokeStyle = rgba(C[k], (1 - t) * 12);
        g.lineWidth = 1.5;
        g.beginPath();
        g.arc(p.x, p.y, p.r + 3 + (t - 0.93) * 110, 0, 7);
        g.stroke();
      }
    }
  }
  const lowB = (F, d) => {
    let lo = 0,
      hi = F.length;
    while (lo < hi) {
      const m = (lo + hi) >> 1;
      F[m][0] < d ? (lo = m + 1) : (hi = m);
    }
    return lo;
  };
  /* The money moves too: lights along each band, more where there is more money */
  let coin = [];
  function coneLights() {
    if (calm || (!playing && !coin.length)) return;
    const now = performance.now(),
      dt = Math.min(0.05, (now - (coneLights.t || now)) / 1000);
    coneLights.t = now;
    if (playing)
      for (const s of ["in", "out"])
        if (coin.length < (W < 620 ? 110 : 200)) {
          let c = Math.random();
          const L = ribs.filter((b) => b.side === s),
            b = L.find((q) => (c -= q.v) <= 0);
          if (b) coin.push([b.x.id, 0, Math.random(), 0.24 + Math.random() * 0.16]);
        }
    const R = new Map(ribs.map((b) => [b.x.id, b]));
    coin = coin.filter((p) => (p[1] += p[3] * dt) < 1 && R.has(p[0]));
    for (const side of ["in", "out"]) {
      const P = [];
      for (const [id, t0, s] of coin) {
        const b = R.get(id);
        if (b.side !== side) continue;
        const t = side === "in" ? t0 : 1 - t0,
          xa = b.x0 + (side === "in" ? 10 : 0),
          xb = b.cx,
          m = (xa + xb) / 2,
          u = 1 - t,
          x = u * u * u * xa + 3 * u * u * t * m + 3 * u * t * t * m + t * t * t * xb,
          ya = b.y + b.h * s,
          yb = b.cy + b.ch * s;
        P.push([x, u * u * u * ya + 3 * u * u * t * ya + 3 * u * t * t * yb + t * t * t * yb, Math.sin(t * Math.PI), t0 * 9 + s * 7]);
      }
      const R0 = W < 620 ? 3 : 4.2;
      for (const [x, y, z, q] of P) {
        g.globalAlpha = clamp(z * 3, 0, 1);
        coinSign(x, y, R0 + z * (W < 620 ? 1.2 : 2.6), Math.cos(q));
      }
    }
    g.globalAlpha = 1;
  }
  /* ---- Time runs by itself, in a loop, until the reader stops it. It waits while a window is open, and it never starts for those who have asked for less motion. ---- */
  let held = !!window.__hold;
  function autoplay() {
    if (calm || held || (A.notime && !A.clk) || (A.yearly && A.yearly.length < 2) || S.to <= S.from) return;
    if (A.id !== "tvillingen") return;
    S.t = S.tf = S.from;
    playing = true;
    last = 0;
    timed = 0;
    wake();
  }
  const busy = () => document.querySelector("#tab:hover,#tab:focus-within,#rail:focus-within,[popover]:popover-open"),
    STILL = ["groups", "bars", "pyramid", "tree", "who", "bills"];
  function tick(now) {
    const m = A.views[S.view][1];
    if (A.only || S.only === "lit") narrow();
    else {
      figures();
      if (m === "pyramid") {
        const k = A.river ? A.riverAt(S.t) + (S.t < 0 ? -1 : 0) : 0;
        if (cone && A.river && k !== cone.kk) {
          cone.kk = k;
          moneyOnlyLay();
        }
      } else if (!(STILL.includes(m) && !A.weight && !A.measures)) layout();
      if (A.yearly && !busy() && now - (tick.t || 0) > 1300) {
        tick.t = now;
        sorted();
        table();
      }
      hist();
      mark();
    }
  }
  function moneyOnlyLay() {
    labels = [];
    ribs = [];
    const sm = W < 620;
    if (A.river && S.money && S.dep === "" && !S.q) coneMoney(cone.cx, cone.half, cone.top, sm, cone.y0, cone.y1);
    cone.kk = A.riverAt(S.t) + (S.t < 0 ? -1 : 0);
  }
  /* A thin row of bars over the slider: how much changed, and when */
  function axis() {
    const X = $("tix"),
      y0 = year2(S.from),
      y1 = year2(S.to),
      k = [S.from, S.to, X.clientWidth].join();
    if (axis.k === k) return;
    axis.k = k;
    const w = X.clientWidth,
      n = S.to - S.from,
      L = [];
    if (n < 800) {
      for (let y = y0; y <= y1; y++)
        for (let m = 0; m < 12; m++) {
          const d = num(y + "-" + String(m + 1).padStart(2, "0") + "-01");
          if (d >= S.from && d <= S.to)
            L.push([d, m ? ["", "feb", "mar", "apr", "mai", "jun", "jul", "aug", "sep", "okt", "nov", "des"][m] : String(y), !m]);
        }
    } else {
      const st = [1, 2, 5, 10, 20].find((q) => ((y1 - y0) / q) * 52 < w) || 20;
      for (let y = Math.ceil(y0 / st) * st; y <= y1; y += st) {
        const d = num(y + (A.yearly ? "-12-31" : "-01-01"));
        if (d >= S.from && d <= S.to) L.push([d, String(y), 1]);
      }
    }
    X.replaceChildren(
      ...L.map(([d, s, b]) => el("span", { class: b ? "y" : "", style: "left:" + (((d - S.from) / n) * 100).toFixed(2) + "%" }, s)),
    );
  }
  const year2 = (t) => new Date(T0 + t * 864e5).getUTCFullYear();
  function mini() {
    axis();
    const c = $("mini"),
      w = c.clientWidth,
      h = c.clientHeight;
    c.hidden = !!A.notime && !A.clk;
    if (c.hidden || !w) return;
    const D9 = window.devicePixelRatio || 1,
      px = (v) => Math.round(v * D9),
      yl = !!A.yearly,
      src = A.only ? base : vis,
      span = S.to - S.from || 1,
      key = [A.id, src.length, S.from, S.to, S.dep, S.q, [...S.kinds].join(), w, yl].join("|"),
      PW = px(3),
      BW = Math.max(1, px(2)),
      n = Math.max(1, Math.floor(px(w) / PW));
    if (mini.k !== key) {
      mini.k = key;
      const B = Array.from({ length: n }, () => ({}));
      if (!yl)
        for (const r of src)
          for (const d of r.hits)
            if (d >= S.from && d <= S.to) {
              const b = B[Math.min(n - 1, Math.floor(((d - S.from) / (span + 1)) * n))];
              b[r.color] = (b[r.color] || 0) + 1;
            }
      mini.B = B;
      mini.mx = Math.max(1, ...B.map((b) => add(Object.values(b))));
      mini.T = [];
      for (let y = yearOf(S.from); y <= yearOf(S.to); y++) {
        if (yl) {
          const d = num(y + "-12-31");
          if (d >= S.from && d <= S.to) mini.T.push([d, 1]);
          continue;
        }
        const q = span < 800 ? 1 : span < 4200 ? 3 : 0;
        for (let m = 0; m < 12; m += q || 12) {
          const d = num(y + "-" + String(m + 1).padStart(2, "0") + "-01");
          if (d >= S.from && d <= S.to) mini.T.push([d, m === 0]);
        }
      }
    }
    const g2 = c.getContext("2d"),
      X = px(w),
      Y = px(h);
    if (c.width !== X || c.height !== Y) {
      c.width = X;
      c.height = Y;
    }
    g2.setTransform(1, 0, 0, 1, 0, 0);
    g2.clearRect(0, 0, X, Y);
    const ax = Y - px(7),
      one = Math.max(1, px(1)),
      at = clamp((S.t - S.from) / span, 0, 1),
      mx = Math.round(at * (X - one));
    g2.fillStyle = C.soft;
    for (const [d, big] of mini.T) {
      g2.globalAlpha = big ? 0.75 : 0.32;
      g2.fillRect(Math.round(((d - S.from) / span) * (X - one)), ax, one, big ? px(6) : px(3));
    }
    if (!yl) {
      const top = ax - px(3);
      mini.B.forEach((b, i) => {
        const all = add(Object.values(b));
        if (!all) return;
        g2.globalAlpha = i * PW <= mx ? 1 : 0.26;
        let y = ax;
        const H = Math.max(one, Math.round(Math.sqrt(all / mini.mx) * top));
        let k = 0;
        for (const [cl, v] of Object.entries(b)) {
          k += v;
          const y2 = ax - Math.round((k / all) * H);
          g2.fillStyle = C[cl] || C.accent;
          g2.fillRect(i * PW, y2, BW, y - y2);
          y = y2;
        }
      });
    }
    g2.globalAlpha = 0.4;
    g2.fillStyle = C.soft;
    g2.fillRect(0, ax, X, one);
    g2.globalAlpha = 1;
    g2.fillStyle = C.accent;
    g2.fillRect(0, ax, mx, Math.max(one, px(yl ? 2 : 1)));
    const mw = Math.max(one, px(1.5)),
      x0 = clamp(mx - Math.floor(mw / 2), 0, X - mw),
      hw = px(4);
    g2.fillStyle = C.ink;
    g2.fillRect(x0, 0, mw, ax + px(3));
    const cx = clamp(mx, hw, X - hw);
    g2.beginPath();
    g2.moveTo(cx - hw, 0);
    g2.lineTo(cx + hw, 0);
    g2.lineTo(cx + hw, px(3));
    g2.lineTo(mx, px(8));
    g2.lineTo(cx - hw, px(3));
    g2.closePath();
    g2.fill();
  }
  function detail() {
    if ((A.id === "min" || A.alt) && sel && !osel) return;
    $("db").replaceChildren(
      ...(osel
        ? lagBody(osel)
        : sel
          ? body(sel).filter(Boolean)
          : A.dept
            ? deptCard()
            : [el("p", { class: "soft" }, "Velg en prikk i bildet eller en rad i tabellen.")]),
    );
  }
  /* ---- The file for AI: the rows, and what a reader of them must know ---- */
  function refText() {
    const q = [...new Set([...S.over].flatMap((k) => ov(k)[4]))].filter((k) => REF?.[k]);
    return q.length
      ? "\n\n## Tall som hører til kartlagene\n" +
          q
            .map((k) => {
              const x = REF[k];
              return (
                "### " +
                x.name +
                " (" +
                x.unit +
                ")\nKilde: " +
                x.src[0] +
                ", " +
                x.src[1] +
                (x.last - x.y < x.v.length - 1 ? ". Årene etter " + x.last + " er en prognose fra kilden." : "") +
                "\n" +
                x.v
                  .map((v, i) => (v == null ? null : x.y + i + ": " + v))
                  .filter(Boolean)
                  .join("; ")
              );
            })
            .join("\n\n")
      : "";
  }
  function context() {
    const V = shownCols()
        .map((i) => A.cols[i])
        .filter((c) => c !== SOURCE),
      L = checked.size ? A.rows.filter((r) => checked.has(r.id)) : vis,
      cell = (x) =>
        String(x ?? "")
          .replace(/\|/g, "/")
          .replace(/\s+/g, " "),
      f = [
        ["Periode", say(S.from) + " til " + say(S.t)],
        ["Departement", S.dep === "" ? "alle" : depName(+S.dep)],
        ["Typer", [...S.kinds].map((i) => A.kinds[i][0]).join(", ")],
        ["Søk", S.q || "ingen"],
        ...A.cols
          .filter((c) => !c.role || (c.role === "dep" && S.dep === "") || c.role === "area")
          .map((c) => [c, fOf(c)])
          .filter((x) => x[1])
          .map(([c, f]) => ["Filter på " + c.h.toLowerCase(), f.in ? f.in.join(", ") : fWords(c, f)]),
        ...(A.measures
          ? [
              [
                "Tallet på kartet",
                A.measure().name + ", " + iso(S.t).slice(0, 4) + ". " + A.measure().note + " Kilde: " + A.measure().src[0],
              ],
            ]
          : []),
        ...focus().map((a) => [
          "Forslag fra KI som er fulgt opp (ikke validert)",
          a.name(actOf(a)) + ". " + a.fact(actOf(a)) + " KI foreslår: " + a.ask,
        ]),
        ["Rader", nf(L.length) + (checked.size ? ", valgt for hånd" : ", hele utvalget")],
      ];
    return [
      A.id,
      "# " +
        A.name +
        ": " +
        A.title +
        "\n\nHentet fra forvaltningstvilling.no, data per 28. desember 2026.\n\n## Utvalget\n" +
        f.map((x) => "- " + x.join(": ")).join("\n") +
        "\n\n## Kilder og forbehold\n" +
        A.src +
        "\n- Det KI har foreslått eller sortert, er laget av Claude Opus 5.6 og ikke validert av et menneske.\n- Tomme felt betyr at kilden ikke sier det, ikke at det er null.\n- Svar bare fra radene under, og oppgi lenken til hver rad du bruker." +
        refText() +
        "\n\n## Rader\n| Navn | " +
        V.map((c) => c.h)
          .concat("Lenke")
          .join(" | ") +
        " |\n|" +
        " --- |".repeat(V.length + 2) +
        "\n" +
        L.map(
          (r) => "| " + [r.name, ...V.map((c) => (c.f ? c.f(r) : c.v(r))), r.links.find(Boolean) || ""].map(cell).join(" | ") + " |",
        ).join("\n") +
        "\n",
      L.length,
    ];
  }
  /* ---- Views with a name, and views to share. A view is what the reader has chosen: filters, columns, order, picture and period. It is kept in this browser, and it can be sent as a link. ---- */
  const HOMEURL = location.href.split("#")[0],
    FKEYS = ["kinds", "dep", "area", "q", "only", "place", "city", "cf", "focus"],
    surfN = (id) => PART[partOf(id)] || surf(id)?.name || id;
  const pack64 = async (o) => {
      const z = new Blob([JSON.stringify(o)]).stream().pipeThrough(new CompressionStream("deflate-raw")),
        b = new Uint8Array(await new Response(z).arrayBuffer());
      let s = "";
      for (const x of b) s += String.fromCharCode(x);
      return "v-" + btoa(s).replace(/=+$/, "").replace(/\+/g, "-0").replace(/\//g, "-1");
    },
    unpack64 = async (t) => {
      const m = /v-((?:[A-Za-z0-9]|-[01])+)/.exec(t);
      if (!m) throw 0;
      const b = atob(m[1].replace(/-0/g, "+").replace(/-1/g, "/")),
        z = new Blob([Uint8Array.from(b, (c) => c.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream("deflate-raw")),
        s = await new Response(z).text();
      if (s.length > 2e5) throw 0;
      const o = JSON.parse(s);
      if (!o || typeof o !== "object" || !surf(o.i) || typeof o.s !== "object") throw 0;
      return o;
    };
  function viewNow(only) {
    const s = snapV(),
      o = { i: A.id, s: {} };
    if (s.ticked.length > 150) s.ticked = [];
    for (const [k, v] of Object.entries(s)) {
      if (only && !FKEYS.includes(k)) continue;
      if (
        v == null ||
        v === "" ||
        v === false ||
        (Array.isArray(v) && !v.length && k !== "kinds") ||
        (typeof v === "object" && !Array.isArray(v) && !Object.keys(v).length)
      )
        continue;
      o.s[k] = v;
    }
    if (!only) {
      if (s.kinds.length === A.kinds.length) delete o.s.kinds;
      if (A.sim) o.sim = store.sim;
      o.s.money = s.money;
    } else o.f = 1;
    return o;
  }
  const filterW = () =>
      [
        ...fltOn().map(([k, v]) => FN[k] + ": " + v.map((x) => fW(k, x)).join(", ")),
        ...A.cols
          .map((c) => [c, fOf(c)])
          .filter((x) => x[1])
          .map(([c, f]) => c.h + ": " + (f.in ? f.in.join(", ") : fWords(c, f))),
        S.q ? "Søk: " + S.q : null,
        S.place ? "Kommune: " + (DATA.kom.rows.find((r) => r[0] === S.place)?.[1] || S.place) : null,
        S.only === "lit" ? "Endret i perioden" : null,
        ...focus().map((a) => "KI-hypotese: " + a.name(actOf(a))),
      ].filter(Boolean),
    autoName = () => {
      const w = filterW()
        .map((x) => x.replace(/^[^:]+: /, ""))
        .join(", ");
      return (w || A.views[S.view][0]).slice(0, 60);
    };
  function toast(...n) {
    let t = $("toast");
    if (!t) {
      t = el("div", { id: "toast", role: "status" });
      document.body.append(t);
    }
    t.replaceChildren(...n);
    t.className = "on";
    clearTimeout(toast.t);
    toast.t = setTimeout(() => (t.className = ""), 9000);
  }
  async function copy(text, done) {
    try {
      await navigator.clipboard.writeText(text);
      toast(done);
    } catch {
      const a = el("textarea", { class: "f", rows: 6, readonly: "", "aria-label": "Tekst å kopiere" });
      a.value = text;
      $("dlg").className = "";
      $("dlg").replaceChildren(
        el("h2", {}, "Kopier dette"),
        el("p", {}, "Nettleseren lot oss ikke kopiere. Merk teksten og kopier den selv."),
        a,
        el("div", { class: "acts" }, el("button", { type: "button", class: "btn", onclick: () => $("dlg").close() }, "Lukk")),
      );
      $("dlg").showModal();
      a.select();
    }
  }
  async function share(o, name, words, n) {
    const code = await pack64(o),
      url = HOMEURL + "#" + code;
    await copy(
      [
        name ? name + " (" + surfN(o.i) + ")" : surfN(o.i),
        words.length ? words.join("; ") : null,
        n != null ? nf(n) + " rader i Forvaltningstvilling" : null,
        url,
      ]
        .filter(Boolean)
        .join("\n"),
      "Kopiert. Lim den inn i Teams, Slack eller en e-post.",
    );
  }
  /* Put a view on. What the reader had is kept, so that it can be brought back. */
  function putView(o, name, mine) {
    const id = o.i,
      was = store.s[id],
      sim = store.sim;
    if (A.id === id && !o.f) keep.now?.();
    store.s[id] = o.f
      ? {
          ...(A.id === id ? snapV() : was || {}),
          kinds: surf(id).kinds.map((k) => k[0]),
          dep: "",
          area: "",
          q: "",
          only: "",
          place: "",
          city: "",
          cf: {},
          focus: [],
          ...o.s,
        }
      : { ...o.s };
    if (o.sim)
      store.sim = {
        plan: String(o.sim.plan || "base"),
        world: String(o.sim.world || ""),
        event: String(o.sim.event || ""),
        mine: o.sim.mine ? String(o.sim.mine) : null,
      };
    CTX = ctx0();
    for (const k of WK4) {
      const v = store.s[id][k];
      if (v && (k !== "place" || komAt(v) >= 0) && (k !== "org" || orgAt(v) >= 0)) CTX[k] = v;
    }
    {
      const n = NAV.find((q) => q[1].includes(partOf(id)))?.[0],
        f = store.s[id].flt,
        ok = {};
      if (n) {
        if (Array.isArray(f?.fylke) && !f.sted) f.sted = f.fylke.map((x) => "f:" + x);
        for (const k of FG[n] || []) if (Array.isArray(f?.[k]) && f[k].length) ok[k] = f[k].map(String).slice(0, 60);
        (store.flt ||= {})[n] = ok;
        if (!Object.keys(ok).length) delete store.flt[n];
      }
    }
    putView.hold = 1;
    open.shared = 1;
    (async () => {
      if (id === "min") {
        if (surf("min")?.codes && !store.lock) await putMany(places());
        else await readyMin();
      }
      if (location.hash.slice(1) === id) open(id);
      else location.hash = id;
    })();
    toast(
      mine ? "Du ser «" + name + "»." : "Du ser en visning noen har delt med deg.",
      ...(mine
        ? []
        : [
            el(
              "button",
              {
                type: "button",
                onclick: () => {
                  $("vwb").click();
                  setTimeout(() => $("vname")?.focus(), 60);
                },
              },
              "Lagre den",
            ),
          ]),
      el(
        "button",
        {
          type: "button",
          onclick: () => {
            if (was) store.s[id] = was;
            else delete store.s[id];
            store.sim = sim;
            open(id, !was);
            toast("Du er tilbake der du var.");
          },
        },
        "Angre",
      ),
    );
  }
  async function route() {
    const h = location.hash.slice(1);
    if (h.startsWith("v-")) {
      try {
        const o = await unpack64(h);
        if (!A) open(o.i);
        putView(o);
      } catch {
        open("tvillingen");
        toast("Lenken til visningen virker ikke. Be om å få den på nytt.");
      }
    } else open(h);
  }
  /* ---- the menus ---- */
  function viewsMenu() {
    const L = (store.views ||= []),
      p = $("vwp"),
      nm = el("input", { class: "f", id: "vname", maxlength: "60", "aria-label": "Navn på visningen", value: autoName() }),
      save = () => {
        const n = nm.value.trim();
        if (!n) return nm.focus();
        const o = { n, ...viewNow(), w: filterW().slice(0, 6) },
          i = L.findIndex((x) => x.n === n && x.i === A.id);
        i < 0 ? L.unshift(o) : (L[i] = o);
        keep();
        viewsMenu();
        toast(i < 0 ? "Lagret i denne nettleseren." : "Oppdatert.");
      },
      paste = el("input", {
        class: "f",
        "aria-label": "Lenke eller kode til en delt visning",
        placeholder: "Lim inn lenken her",
        oninput: async (e) => {
          try {
            const o = await unpack64(e.target.value);
            p.hidePopover();
            putView(o);
          } catch {
            er.hidden = !e.target.value;
          }
        },
      }),
      er = el("p", { class: "soft", hidden: "" }, "Dette ser ikke ut som en delt visning.");
    nm.addEventListener("keydown", (e) => e.key === "Enter" && save());
    p.replaceChildren(
      el("div", { class: "mh" }, el("b", {}, "Lagre det du ser nå")),
      el(
        "div",
        { class: "sv" },
        nm,
        el(
          "span",
          { class: "tipb" },
          el("button", { type: "button", class: "pri", onclick: save, "aria-describedby": "savet" }, "Lagre"),
          el(
            "span",
            { class: "tipt", id: "savet", role: "tooltip" },
            "Visningen lagres bare i nettleseren du bruker nå. Bytter du nettleser eller maskin, eller sletter nettleserdata, er den borte. Bruk Del hvis du vil ta vare på den et annet sted.",
          ),
        ),
      ),
      el("div", { class: "mh" }, el("b", {}, "Dine visninger")),
      L.length
        ? el(
            "div",
            { class: "opts" },
            L.map((o, i) =>
              el(
                "div",
                { class: "vw" },
                el(
                  "button",
                  {
                    type: "button",
                    class: "go",
                    onclick: () => {
                      p.hidePopover();
                      putView(o, o.n, 1);
                    },
                  },
                  el("b", {}, o.n),
                  el("small", {}, [surfN(o.i), ...(o.w || []).map((w) => w.replace(/^[^:]+: /, ""))].join(" · ")),
                ),
                el(
                  "button",
                  {
                    type: "button",
                    "aria-label": "Del " + o.n,
                    title: "Kopier lenke",
                    onclick: () => {
                      const { n, w, ...q } = o;
                      share(q, n, w || []);
                    },
                  },
                  ico("link", 16),
                ),
                el(
                  "button",
                  {
                    type: "button",
                    "aria-label": "Slett " + o.n,
                    title: "Slett",
                    onclick: () => {
                      L.splice(i, 1);
                      keep();
                      viewsMenu();
                      toast(
                        "Slettet «" + o.n + "».",
                        el(
                          "button",
                          {
                            type: "button",
                            onclick: () => {
                              L.splice(i, 0, o);
                              keep();
                              viewsMenu();
                              toast("Hentet tilbake.");
                            },
                          },
                          "Angre",
                        ),
                      );
                    },
                  },
                  ico("x", 16),
                ),
              ),
            ),
          )
        : el("p", { class: "soft pad" }, "Du har ikke lagret noen ennå. De blir bare i denne nettleseren."),
      el("div", { class: "mh" }, el("b", {}, "Åpne en delt visning")),
      paste,
      er,
    );
  }
  function shareMenu() {
    const p = $("shp"),
      b = (ic, t, s, f) =>
        el(
          "button",
          {
            type: "button",
            class: "big2",
            onclick: () => {
              p.hidePopover();
              f();
            },
          },
          ico(ic, 20),
          el("span", {}, el("b", {}, t), el("small", {}, s)),
        );
    p.replaceChildren(
      b("link", "Del visningen", "Filtre, kolonner, bilde og periode", () => share(viewNow(), "", filterW(), vis.length)),
      b("filter", "Del bare filtrene", "Mottakeren beholder sine egne kolonner", () => share(viewNow(1), "", filterW(), vis.length)),
      el("p", { class: "soft pad" }, "Lenken blir kopiert. Lim den inn i Teams, Slack eller en e-post."),
    );
  }
  for (const [id, f, at] of [
    ["vwp", viewsMenu, "vwb"],
    ["shp", shareMenu, "shb"],
  ]) {
    $(id).addEventListener("beforetoggle", (e) => {
      if (e.newState === "open") f();
    });
    $(id).addEventListener("toggle", (e) => {
      if (e.newState === "open") near2($(id), $(at));
    });
  }
  /* ---- everything in the view, for a chat with an AI or for a spreadsheet ---- */
  function folkTable() {
    if (!(isFolk() || isFM()) || !FOLK || FOLK.wait) return "";
    const { P, name } = folkNow(),
      Y = [0, Math.min(P.length - 1, clamp(+A.yr(S.t) - 2026, 0, 99)), P.length - 1].filter((x, i, a) => a.indexOf(x) === i);
    return (
      "\n\n## Folk og tjenester i bildet: " +
      name +
      "\nHver alder bruker tjenestene som hele landet gjør i dag. Folketallet er SSBs framskriving, hovedalternativet.\n\n| Tjeneste | Én koster i året, kroner | " +
      Y.map((i) => "Brukere " + P[i].y + " | Kroner " + P[i].y).join(" | ") +
      " |\n|" +
      " --- |".repeat(2 + Y.length * 2) +
      "\n" +
      P[0].rows
        .map(
          (q, j) =>
            "| " +
            [q.v.n, q.v.one, ...Y.flatMap((i) => [Math.round(P[i].rows[j].n), Math.round(P[i].rows[j].n * q.v.one)])].join(" | ") +
            " |",
        )
        .join("\n")
    );
  }
  function sheet() {
    const V = A.cols.filter((c) => !c.mo),
      L = checked.size ? A.rows.filter((r) => checked.has(r.id)) : vis,
      q = (x) => {
        let s = String(x ?? "");
        if (/^[=+\-@\t]/.test(s) && !/^-?[\d.,]+$/.test(s)) s = "'" + s;
        return /[;"\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
      },
      val2 = (c, r) => {
        const v = c.v(r);
        return c.t === "day" && typeof v === "number"
          ? iso(v)
          : typeof v === "number"
            ? String(v).replace(".", ",")
            : c.f && v == null
              ? ""
              : v;
      };
    return (
      "\ufeff" +
      [
        ["Navn", ...V.map((c) => c.h), "Lenke"],
        ...L.map((r) => [
          r.name,
          ...V.map((c) => (c === SOURCE ? srcName(r.links?.[1] || r.links?.[0] || "") : val2(c, r))),
          r.links?.find(Boolean) || "",
        ]),
      ]
        .map((l) => l.map(q).join(";"))
        .join("\r\n")
    );
  }
  async function pack() {
    const [id, t0, n] = context(),
      text = t0 + folkTable(),
      st = el("p", { role: "status", class: "soft" }),
      name = slug(surfN(A.id) + " " + autoName()).slice(0, 60),
      big2 = text.length > 4e5,
      b = (ic, t, s, f, c) =>
        el(
          "button",
          { type: "button", class: "big2" + (c ? " " + c : ""), onclick: f },
          ico(ic, 22),
          el("span", {}, el("b", {}, t), el("small", {}, s)),
        );
    $("dlg").className = "get";
    $("dlg").replaceChildren(
      ...[
        el(
          "div",
          { class: "mh" },
          el("h2", {}, nf(n) + (n === 1 ? " rad" : " rader") + " fra " + surfN(A.id)),
          el("button", { type: "button", class: "btn", onclick: () => $("dlg").close() }, "Lukk"),
        ),
        filterW().length ? el("p", { class: "soft" }, filterW().join(" · ")) : null,
        el(
          "div",
          { class: "g3" },
          b(
            "load",
            "Last ned for KI",
            "En tekstfil med alle radene, kildene og forbeholdene",
            () => saveFile(name + ".md", text, st),
            "first",
          ),
          b("copy", "Kopier for KI", "Lim rett inn i ChatGPT, Claude, Copilot eller Gemini", async () => {
            try {
              await navigator.clipboard.writeText(text);
              st.textContent = "Kopiert. Lim det inn i chatten.";
            } catch {
              st.textContent = "Nettleseren lot oss ikke kopiere. Last ned filen i stedet.";
            }
          }),
          b("sheet", "Last ned til regneark", "CSV som åpnes i Excel", () => saveFile(name + ".csv", sheet(), st)),
        ),
        big2
          ? el(
              "p",
              { class: "note2" },
              "Dette er mye tekst, og kan bli for stort for en chat. Filtrer tabellen først, eller velg de radene du trenger.",
            )
          : null,
        st,
        el(
          "details",
          {},
          el("summary", {}, "Se hva som er med"),
          el("pre", { tabindex: "0" }, text.slice(0, 2600) + (text.length > 2600 ? "\n…" : "")),
        ),
      ].filter(Boolean),
    );
    $("dlg").showModal();
  }
  /* ---- The panes: drag the line between two of them, or use the arrow keys. Double-click puts it back. The sizes hold for every surface, and are kept in this browser. ---- */
  const PANE = {
      hr: ["--rw", "rail", 1, 300, () => innerWidth * 0.4],
      hd: ["--dw", "det", -1, 240, () => innerWidth * 0.45],
      hl: ["--tl", "time", 1, 150, () => innerHeight * 0.4],
      ht: ["--th", "tab", -1, 110, () => innerHeight - 50 - (size("hl") || 116) - 120],
    },
    root = document.documentElement.style,
    flat = (id) => PANE[id][0] === "--rw" || PANE[id][0] === "--dw",
    size = (id) => {
      const b = $(PANE[id][1]).getBoundingClientRect();
      return flat(id) ? b.width : b.height;
    };
  let kept = {};
  try {
    kept = JSON.parse(localStorage.getItem("arbeidsflate-ruter-4")) || {};
  } catch {}
  function resize(id, v) {
    const [n, , , min, max] = PANE[id];
    if (v === null) {
      root.removeProperty(n);
      delete kept[id];
    } else {
      v = Math.round(clamp(v, min, Math.max(min, max())));
      root.setProperty(n, v + "px");
      kept[id] = v;
    }
    said(id);
    try {
      localStorage.setItem("arbeidsflate-ruter-4", JSON.stringify(kept));
    } catch {}
  }
  const said = (id) => {
    const g = $(id);
    g.setAttribute("aria-valuemin", PANE[id][3]);
    g.setAttribute("aria-valuemax", Math.round(PANE[id][4]()));
    g.setAttribute("aria-valuenow", Math.round(Math.max(PANE[id][3], size(id))));
  };
  for (const id of Object.keys(PANE)) {
    const e = $(id),
      dir = PANE[id][2];
    if (kept[id]) resize(id, kept[id]);
    said(id);
    let from = null;
    e.title = "Dra for å endre størrelsen. Dobbeltklikk for å sette den tilbake.";
    e.addEventListener("pointerdown", (ev) => {
      e.setPointerCapture(ev.pointerId);
      from = [flat(id) ? ev.clientX : ev.clientY, size(id)];
      e.classList.add("on");
      document.body.classList.add("drag");
    });
    e.addEventListener("pointermove", (ev) => {
      if (from) resize(id, from[1] + dir * ((flat(id) ? ev.clientX : ev.clientY) - from[0]));
    });
    for (const n of ["pointerup", "pointercancel"])
      e.addEventListener(n, () => {
        from = null;
        e.classList.remove("on");
        document.body.classList.remove("drag");
      });
    e.addEventListener("dblclick", () => resize(id, null));
    e.addEventListener("keydown", (ev) => {
      const d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[ev.key];
      if (d && /Left|Right/.test(ev.key) === flat(id)) {
        ev.preventDefault();
        resize(id, size(id) + dir * d * 24);
      } else if (ev.key === "Home") {
        ev.preventDefault();
        resize(id, null);
      }
    });
  }
  addEventListener("resize", () => {
    for (const id of Object.keys(kept)) resize(id, kept[id]);
  });
  /* ---- Hands on ---- */
  const near = (e) => {
    const b = pic.getBoundingClientRect(),
      x = e.clientX - b.left,
      y = e.clientY - b.top;
    if (cone && A.views[S.view][1] === "pyramid") {
      const h = cone.hits.find((h) => x >= h[0] && x <= h[0] + h[2] && y >= h[1] && y <= h[1] + h[3]);
      if (h) return h[4];
    }
    if (far()) return onMap(x, y);
    if (isX()) {
      const h = hitsX.find((h) => x >= h[0] && x <= h[0] + h[2] && y >= h[1] && y <= h[1] + h[3]);
      return h ? h[4] : null;
    }
    if (isFolk()) {
      const h = folkHits.find((h) => x >= h[0] && x <= h[0] + h[2] && y >= h[1] && y <= h[1] + h[3]);
      if (!h) return null;
      const o = h[4]();
      return { id: "folk", ghost: 1, lag: o, name: o.name + ": " + o.facts[0][1] + (A.views[S.view][1] === "rooms" ? " av tusen" : "") };
    }
    let m = null,
      d = 1e9;
    for (const p of pos.values())
      if (p.a > 0.4 && p.row) {
        const q = Math.hypot(p.x - x, p.y - y) - p.r;
        if (q < d) {
          d = q;
          m = p.row;
        }
      }
    if (d < 7) return m;
    for (const r of ribs)
      if (
        x > Math.min(r.x0, r.cx) - 150 &&
        x < Math.max(r.x0, r.cx) + 150 &&
        y >= r.y - 2 &&
        y <= r.y + Math.max(r.h, 14) &&
        (r.side === "in" ? x < r.x0 + 60 : x > r.x0 - 60)
      )
        return r.x;
    if (isStack()) return stackAt(x, y);
    return null;
  };
  pic.addEventListener("pointermove", (e) => {
    const r = near(e);
    pic.style.cursor = r ? "pointer" : "";
    if (
      r !== hot &&
      !(r?.id === "folk" && hot?.id === "folk" && r.name === hot.name) &&
      !(r && hot && r.ghost && r.id === hot.id && r.name === hot.name)
    ) {
      hot = r;
      wake();
    }
    const t = $("tip");
    t.hidden = !r;
    if (r) {
      t.textContent = r.name + (r.level && !r.ghost ? ": " + GEO().fmt(GEO().val(r)) : "");
      const b = pic.getBoundingClientRect();
      t.style.left = clamp(e.clientX - b.left + 14, 4, Math.max(4, W - 310)) + "px";
      t.style.top = clamp(e.clientY - b.top + 16, 4, H - 60) + "px";
    }
  });
  pic.addEventListener("pointerleave", () => {
    hot = null;
    $("tip").hidden = true;
    wake();
  });
  let pan = null,
    moved = false;
  const F2 = new Map();
  pic.style.touchAction = "pan-y";
  pic.addEventListener("pointerdown", (e) => {
    if (e.pointerType === "touch") F2.set(e.pointerId, [e.clientX, e.clientY]);
  });
  pic.addEventListener("pointermove", (e) => {
    if (!F2.has(e.pointerId)) return;
    if (F2.size === 2 && far() && cam) {
      const o = [...F2.values()].map((v) => [...v]);
      F2.set(e.pointerId, [e.clientX, e.clientY]);
      const n = [...F2.values()],
        b = pic.getBoundingClientRect(),
        d = (q) => Math.hypot(q[0][0] - q[1][0], q[0][1] - q[1][1]),
        c = (q) => [(q[0][0] + q[1][0]) / 2 - b.left, (q[0][1] + q[1][1]) / 2 - b.top],
        a = c(o),
        z = c(n);
      moved = true;
      goal = null;
      const f = d(n) / (d(o) || 1),
        k = clamp(cam.k * f, 2e-4, 0.5),
        r = k / cam.k;
      cam = { k, x: z[0] - (a[0] - cam.x) * r, y: z[1] - (a[1] - cam.y) * r };
      wake();
    } else F2.set(e.pointerId, [e.clientX, e.clientY]);
  });
  for (const n of ["pointerup", "pointercancel"]) pic.addEventListener(n, (e) => F2.delete(e.pointerId));
  pic.addEventListener("pointerdown", (e) => {
    moved = false;
    if (far() && cam && e.pointerType === "mouse") {
      pan = [e.clientX, e.clientY, (goal || cam).x, (goal || cam).y];
      pic.setPointerCapture(e.pointerId);
    }
  });
  pic.addEventListener("pointermove", (e) => {
    if (!pan) return;
    const dx = e.clientX - pan[0],
      dy = e.clientY - pan[1];
    if (Math.hypot(dx, dy) > 4) moved = true;
    if (moved) {
      goal = { k: (goal || cam).k, x: pan[2] + dx, y: pan[3] + dy };
      cam = { ...goal };
      wake();
    }
  });
  for (const n of ["pointerup", "pointercancel"]) pic.addEventListener(n, () => (pan = null));
  pic.addEventListener("pointerdown", (e) => {
    if (cone && !far() && e.pointerType !== "touch") {
      turn = [e.clientX, spin, 0];
      pic.setPointerCapture(e.pointerId);
    }
  });
  pic.addEventListener("pointermove", (e) => {
    if (!turn || !cone) return;
    const d = e.clientX - turn[0];
    if (Math.abs(d) > 4) moved = true;
    if (moved) {
      spin = turn[1] - d * 0.006;
      whirl = 0;
      $("tip").hidden = true;
      wake();
    }
  });
  for (const n of ["pointerup", "pointercancel"])
    pic.addEventListener(n, () => {
      if (turn && moved) setTimeout(() => (moved = false), 0);
      turn = null;
    });
  pic.addEventListener(
    "wheel",
    (e) => {
      if (!far() || !cam) return;
      e.preventDefault();
      const b = pic.getBoundingClientRect();
      zoom(Math.exp(-e.deltaY * 0.0016), e.clientX - b.left, e.clientY - b.top);
    },
    { passive: false },
  );
  $("lagp").addEventListener("toggle", (e) => {
    if (e.newState !== "open") return;
    const b = $("lagb").getBoundingClientRect(),
      p = $("lagp");
    p.style.left = clamp(b.right - p.offsetWidth, 8, Math.max(8, innerWidth - p.offsetWidth - 8)) + "px";
    p.style.maxHeight = Math.max(240, innerHeight - b.bottom - 20) + "px";
    p.style.top = Math.min(b.bottom + 6, innerHeight - Math.min(p.offsetHeight, innerHeight - b.bottom - 20) - 8) + "px";
  });
  $("zin").onclick = () => zoom(1.7);
  $("zout").onclick = () => zoom(1 / 1.7);
  $("zall").onclick = () => {
    if (sel?.level) choose(sel);
    else if (S.place) {
      S.place = "";
      apply();
      act();
    } else frameTo(false, true);
  };
  pic.addEventListener("click", (e) => {
    if (moved) {
      moved = false;
      return;
    }
    const r = near(e);
    if (isStack() && r && !r.ghost) {
      if (LN2.card || A.only) openWin(r);
      else choose(r);
      return;
    }
    if (r?.ghost && String(r.id).startsWith("wait")) openWin({ t: "wait", k: String(r.id).slice(4) });
    else if (r?.to && r.ghost) location.hash = r.to;
    else if (r?.pickw) pickWho(r.pickw);
    else if (r?.win) openWin(r.win);
    else if (r?.pick) choose(r.pick);
    else if (r?.dep != null && String(r.id).startsWith("st") && r.ghost) openWin({ t: "dept", k: r.dep });
    else if (r?.lag) pickLag(r.lag);
    else if (r?.fy) {
      const b = r.fy.b,
        p = 30000;
      goal = fitCam([b[0] - p, b[1] - p, b[2] + p, b[3] + p]);
      if (calm) cam = { ...goal };
      wake();
    } else if (r?.tile != null) {
      S.kinds = new Set([r.tile]);
      hot = null;
      $("tip").hidden = true;
      rail();
      apply();
    } else if (r && !r.ghost) choose(r);
  });
  pic.addEventListener("keydown", (e) => {
    if (far() && cam && !e.altKey) {
      const mv = { ArrowRight: [-90, 0], ArrowLeft: [90, 0], ArrowUp: [0, 90], ArrowDown: [0, -90] }[e.key];
      if (mv) {
        e.preventDefault();
        const c = goal || cam;
        goal = { k: c.k, x: c.x + mv[0], y: c.y + mv[1] };
        if (calm) cam = { ...goal };
        wake();
        return;
      }
      if (e.key === "+" || e.key === "-") {
        e.preventDefault();
        zoom(e.key === "+" ? 1.5 : 1 / 1.5);
        return;
      }
    }
    const by = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (e.key === "Escape") {
      if (sel) choose(sel);
    } else if (by && vis.length) {
      e.preventDefault();
      const i = vis.indexOf(sel),
        n = vis[(i + by + vis.length) % vis.length];
      sel = null;
      choose(n);
    }
  });
  let grab = null;
  const at = (e) => TX()[3](e.clientX - ln.getBoundingClientRect().left);
  ln.addEventListener("pointerdown", (e) => {
    ln.setPointerCapture(e.pointerId);
    const d = at(e);
    if (d > S.from && d < S.to && (S.from > A.min || S.to < A.max)) grab = { d, a: S.from, b: S.to };
    else {
      const k = Math.abs(d - S.from) < Math.abs(d - S.to) ? 0 : 1;
      grab = { k };
      k ? setTime(S.from, d) : setTime(d, S.to);
    }
  });
  ln.addEventListener("pointermove", (e) => {
    if (!grab) return;
    const d = at(e);
    if (grab.k === 0) setTime(d, S.to);
    else if (grab.k === 1) setTime(S.from, d);
    else {
      const m = clamp(d - grab.d, A.min - grab.a, A.max - grab.b);
      setTime(grab.a + m, grab.b + m);
    }
  });
  for (const n of ["pointerup", "pointercancel"]) ln.addEventListener(n, () => (grab = null));
  for (const [id, k] of [
    ["h0", 0],
    ["h1", 1],
  ]) {
    const b = $(id),
      go = (d) => (k ? setTime(S.from, d) : setTime(d, S.to));
    let on = false;
    b.addEventListener("pointerdown", (e) => {
      b.setPointerCapture(e.pointerId);
      on = true;
    });
    b.addEventListener("pointermove", (e) => on && go(at(e)));
    for (const n of ["pointerup", "pointercancel"]) b.addEventListener(n, () => (on = false));
    b.addEventListener("keydown", (e) => {
      const st = A.yearly ? 366 : e.shiftKey ? 365 : 30,
        v = { ArrowRight: st, ArrowUp: st, ArrowLeft: -st, ArrowDown: -st, Home: -1e6, End: 1e6 }[e.key];
      if (!v) return;
      e.preventDefault();
      go(clamp((k ? S.to : S.from) + v, k ? S.from + 1 : A.min, k ? A.max : S.to - 1));
    });
  }
  $("run").addEventListener("input", (e) => {
    let d = +e.target.value;
    if (A.yearly) {
      const L = A.yearly.map((y) => num(y + "-12-31")).filter((x) => x >= S.from && x <= S.to),
        i = L.indexOf(S.t);
      d =
        Math.abs(d - S.t) === 1 && i >= 0
          ? L[clamp(i + Math.sign(d - S.t), 0, L.length - 1)]
          : L.sort((a, c) => Math.abs(a - d) - Math.abs(c - d))[0];
    }
    playing = false;
    S.t = d;
    S.tf = null;
    hist();
    mark();
    clearTimeout(openTime.t);
    openTime.t = setTimeout(() => narrow(), 30);
  });
  $("tb").onclick = () => openTime($("tid").hidden);
  $("vp").addEventListener("toggle", (e) => {
    if (e.newState !== "open") return;
    const b = $("vb").getBoundingClientRect(),
      p = $("vp");
    p.style.left = clamp(b.right - p.offsetWidth, 8, innerWidth - p.offsetWidth - 8) + "px";
    p.style.top = Math.max(8, Math.min(b.bottom + 6, innerHeight - p.offsetHeight - 8)) + "px";
  });
  $("spp").addEventListener("toggle", (e) => {
    if (e.newState !== "open") return;
    const b = $("spb").getBoundingClientRect(),
      p = $("spp");
    p.style.left = clamp(b.left + b.width / 2 - p.offsetWidth / 2, 8, innerWidth - p.offsetWidth - 8) + "px";
    p.style.top = b.bottom + 6 + "px";
  });
  $("play").onclick = () => {
    playing = !playing;
    held = !playing;
    if (playing) {
      if (S.t >= S.to) S.t = S.from;
      S.tf = S.t;
      last = 0;
      narrow();
    }
    mark();
    wake();
  };
  $("hva").onclick = () =>
    $("rail").offsetWidth < 9 || $("app").matches(".full,.norail")
      ? suggest()
      : $("act").scrollIntoView({ block: "start", behavior: calm ? "auto" : "smooth" });
  $("loop").onclick = () => {
    S.loop = !S.loop;
    keep();
    $("loop").setAttribute("aria-pressed", S.loop);
  };
  $("full").onclick = () => {
    const on = $("app").classList.toggle("full");
    sign2($("full"), on ? "min" : "full", on ? "Avslutt fullskjerm" : "Fullskjerm");
    try {
      on ? document.documentElement.requestFullscreen?.().catch(() => {}) : document.fullscreenElement && document.exitFullscreen();
    } catch {}
  };
  addEventListener("fullscreenchange", () => {
    if (!document.fullscreenElement && $("app").classList.contains("full")) {
      $("app").classList.remove("full");
      sign2($("full"), "full", "Fullskjerm");
    }
  });
  $("dx").onclick = () =>
    osel ? pickLag(osel.k === "oil" ? { oil: OS.rows.find((r) => r.name === osel.name) } : osel) : sel && choose(sel);
  sign2($("full"), "full", "Fullskjerm");
  function paint() {
    const i = el("i");
    document.body.append(i);
    for (const n of [
      "ink",
      "soft",
      "line",
      "stage",
      "accent",
      "law",
      "reg",
      "guide",
      "svc",
      "form",
      "sol",
      "in",
      "out",
      "mute",
      "m0",
      "m1",
      "m2",
      "m3",
      "m4",
      "m5",
      "sea",
      "flood",
      "slide",
      "surge",
      "clay",
      "panel",
      "near",
      "land",
      "relief",
      "ice",
      "coast",
      "oil",
      "gas",
      "co2",
      "l1",
      "l2",
      "l3",
      "hydro",
      "wind",
      "grid",
      "farm",
      "fish",
      "spawn",
      "min",
      "right",
      "zone",
      "gear",
      "met",
      "imi",
      "nat",
      "dep",
      "skole",
      "bhg",
      "brann",
      "tilf",
      "kabel",
    ]) {
      i.style.color = "var(--" + n + ")";
      C[n] = getComputedStyle(i).color;
    }
    i.style.color = "light-dark(#0b192c,#fff)";
    C.shine = getComputedStyle(i).color;
    i.remove();
    stamp++;
    if (A) {
      hist();
      wake();
    }
  }
  const fit = new ResizeObserver(() => {
    DPR = Math.min(2, devicePixelRatio || 1);
    const a = pic.clientWidth,
      b = pic.clientHeight,
      c = ln.clientWidth,
      d = ln.clientHeight;
    if (c !== LW || d !== LH) {
      LW = c;
      LH = d;
      ln.width = c * DPR;
      ln.height = d * DPR;
      if (A) hist();
    }
    if (a !== W || b !== H) {
      W = a;
      H = b;
      pic.width = a * DPR;
      pic.height = b * DPR;
      if (A) layout(true);
    }
  });
  /* ---- The six surfaces of the prototype: Tvillingen, Lovverk, Tjenester, Departement, Kommune and SIM Norge. A surface may have parts. Every part is a surface to the
   frame, so each keeps its own choices. ---- */
  const NAV = [
      ["Tvillingen", ["tvillingen"]],
      ["Lovverk", ["lover", "lovendringer", "stortinget", "feil", "lovlab"]],
      ["Tjenester", ["tjenester", "skjemaer", "losninger"]],
      ["Forvaltningen", ["departement"]],
      ["Kommune", ["kommune"]],
      ["SIM Norge", ["simnorge"]],
    ],
    PART = {
      lover: "Lover og forskrifter",
      lovendringer: "Endringer",
      stortinget: "I Stortinget",
      feil: "Feil",
      lovlab: "Lovlab",
      tjenester: "Tjenester",
      skjemaer: "Skjemaer",
      losninger: "Løsninger",
    },
    ROLES = [
      [
        "Kommune",
        [
          ["Kommunalledelse", "kommune", "omsorg"],
          ["Kommunalpolitikk", "kommune", "barn"],
          ["Juss og internkontroll", "lover", "plikt"],
        ],
      ],
      [
        "Stat",
        [
          ["Stortingspolitikk", "lover", "penger"],
          ["Statlig styring", "departement", "penger"],
          ["Regelutvikling", "lover", "berort"],
          ["Skjemaforvaltning", "skjemaer", "papir"],
        ],
      ],
      [
        "Næringsliv",
        [
          ["Bedriftsledelse", "skjemaer", "tid"],
          ["Næringsrådgivning", "lovendringer", "kommer"],
        ],
      ],
      [
        "Innbyggere",
        [
          ["Rettigheter og tjenester", "tjenester", "klage"],
          ["Demokrati og medbestemmelse", "stortinget"],
        ],
      ],
    ];
  let SIX = null,
    SM = null;
  const partOf = (id) => (id.startsWith("dep-") ? "departement" : id),
    slug = (n) =>
      n
        .toLowerCase()
        .replace(/ø/g, "o")
        .replace(/å/g, "a")
        .replace(/æ/g, "ae")
        .replace(/[^a-z]+/g, "-")
        .replace(/^-|-$/g, ""),
    bn2 = (n) => (n >= 1e10 ? nf(n / 1e9) + " mrd. kr" : n >= 1e9 ? nf(n / 1e9, 1) + " mrd. kr" : nf(n / 1e6) + " mill. kr"),
    growth = (a, b) => (a ? (b / a - 1) * 100 : 0),
    sg = (n, d = 0) => (n > 0 ? "+" : n < 0 ? "−" : "") + nf(Math.abs(n), d);
  const AI28 = ["KI har skrevet dette ut fra kildene som er lenket. Ordene er KI sine, tallene er kildenes."];
  function sixSurfaces() {
    const T = U.find((u) => u.id === "tvillingen"),
      E = U.find((u) => u.id === "lovendringer"),
      V = U.find((u) => u.id === "tjenester"),
      docs = T.rows,
      span = { from: Y10, to: TODAY, min: Y20, max: TODAY + 369 },
      byLaw = new Map(docs.filter((r) => r.kind < 2).map((r) => [DATA.docs[r.i][4], r])),
      lawOf = (id) => byLaw.get((id || "").replace(/^(law|forskrift):/, "")),
      still = { notime: 1, from: YA, to: TODAY, min: YA, max: TODAY },
      cut = (s, n) => (s && s.length > n ? s.slice(0, n).trimEnd() + " …" : s);
    /* Lovverk */
    const rules = docs.filter((r) => r.kind < 2);
    const lover = {
      ...T,
      id: "lover",
      name: "Lover og forskrifter",
      title: "Hvilke regler gjelder, og hvem har ansvaret?",
      about: "Alle lover og sentrale forskrifter. Tabellen viser hvor mye annet som bygger på hver av dem.",
      src: "Lovdatas åpne filer.",
      rows: rules,
      kinds: KIND.slice(0, 2),
      river: null,
      views: [
        ["Departement", "groups", "Hver § er en lov eller forskrift. De som er endret i perioden, lyser."],
        ["Pyramide", "pyramid", "Lovene øverst, forskriftene under."],
        ["Fordeling", "bars", "Hvor mange hvert departement har. Den sterke delen er endret i perioden."],
        ["Kart", "map", "Velg en kommune på kartet, så viser tabellen det som gjelder der."],
      ],
      kpis: (rows, s) => {
        const k = clamp(+iso(s.t).slice(0, 4) - 2013, 0, 13),
          ok = (q) => DATA.stack.filter((l) => l[2][q] != null).length,
          A2 = [...Array(14).keys()],
          n = (t) => rows.filter((r) => r.kind === t).length;
        return [
          ...(() => {
            const c = lawSum(rows, s),
              i = Math.max(0, yearOf(s.t) - c.y0),
              d = nf(+iso(s.t).slice(8)) + ". " + say(s.t).split(" ").slice(1).join(" "),
              at = s.t >= TODAY - 1 ? "gjelder i dag" : "av dem fantes " + d,
              [l, f, w] = c.at(s.t);
            return [
              [nf(l), "lover " + at, c.L[0], "law", i],
              [nf(f), "forskrifter " + at, c.L[1], "reg", i],
              [
                nf(DATA.rund.filter((i) => S.dep === "" || DATA.docs[i][2] === +S.dep).length),
                "rundskriv om hvordan reglene skal brukes. Vi har ikke dato for dem",
                null,
              ],
              [
                w >= 1e6 ? nf(w / 1e6, 1) + " mill. ord" : nf(w) + " ord",
                "i disse lovene og forskriftene. Det tar " +
                  (w / 200 / 60 >= 75 ? nf(w / 200 / 60 / 37.5) + " arbeidsuker" : nf(Math.max(1, w / 200 / 60)) + " timer") +
                  " å lese med 200 ord i minuttet",
                c.L[2],
                "guide",
                i,
              ],
            ];
          })(),
          [nf(rows.filter((r) => r.changed != null && r.changed < num("1997-01-01")).length), "er ikke endret på 30 år", null, "form"],
        ];
      },
      actions: T.actions.filter((a) => ["bredt", "gamle", "nyttar"].includes(a.id)).map((a) => ({ ...a, found: null })),
    };
    const step = { Lovforslag: ["Lagt fram", "law"], Komitebehandling: ["I komité", "reg"], Stortinget: ["Til debatt", "svc"] },
      bills = SIX.bills.map((b, k) => {
        const E2 = b[2].map((e) => [e[0], num(e[1]), e[2]]).sort((a, c) => a[1] - c[1]),
          next = E2.find((e) => e[1] >= TODAY) || null,
          last = E2.filter((e) => e[1] < TODAY).pop() || E2[0],
          st = last?.[2] || "Lovforslag",
          ki = /^Representantforslag/.test(b[0]) ? 1 : 0;
        return {
          id: "b" + k,
          name: b[0],
          ref: b[1],
          kind: ki,
          st,
          next,
          ev: E2,
          kom: b[3],
          dep: -1,
          hits: E2.map((e) => e[1]),
          changed: next ? next[1] : null,
          size: E2.length,
          color: ki ? "svc" : "law",
          links: [null, b[4]],
        };
      }),
      EV = {
        FREMSATT: "Lagt fram",
        REFS: "Referert i Stortinget",
        SENDT: "Sendt til komité",
        HOERFRIST: "Frist for å bli hørt",
        HOER: "Høring i komiteen",
        AVGFRIST: "Komiteen skal være ferdig",
      };
    const stortinget = {
      id: "stortinget",
      name: "I Stortinget",
      title: "Hvilke lovforslag ligger i Stortinget nå?",
      about: "Tidslinjen viser når et forslag ble lagt fram, når komiteen hører folk, og når den skal være ferdig.",
      src: "Stortingets åpne data.",
      rows: bills,
      kinds: [
        ["Fra regjeringen", "law"],
        ["Fra representanter", "svc"],
      ],
      kindLabel: "Hvem foreslår",
      noDep: 1,
      from: num("2026-09-01"),
      to: num("2027-06-30"),
      min: num("2026-01-01"),
      max: num("2027-12-31"),
      kpis: (rows) => [
        [nf(rows.length), "lovforslag i Stortinget", null, "law"],
        [nf(rows.filter((r) => r.next).length), "har en dato foran seg", null, "svc"],
        [nf(rows.filter((r) => r.kom).length), "kan angå kommunene", null, "guide"],
      ],
      cols: [
        { h: "Fra", v: (r) => (r.kind ? "Representanter" : "Regjeringen") },
        { h: "Hvor det er", v: (r) => r.st },
        { h: "Det neste som skjer", v: (r) => (r.next ? EV[r.next[0]] || r.next[2] : "Ikke fastsatt") },
        { h: "Dag", n: 1, v: (r) => r.changed, f: (r) => (r.changed == null ? "–" : say(r.changed)) },
        { h: "Kan angå kommuner", v: (r) => (r.kom ? "Ja" : "–") },
        { h: "Nummer", off: 1, v: (r) => r.ref },
        SOURCE,
      ],
      sort: 3,
      views: [
        ["Kalender", "calendar", "Hver prikk er et forslag, på måneden for den siste datoen som er satt."],
        ["Steg", "groups", "Hvor forslagene er i behandlingen."],
      ],
      group: (r) => r.st,
      facts: (r) => [
        ["Fra", r.kind ? "Stortingsrepresentanter" : "Regjeringen"],
        ["Nummer", r.ref],
        ...r.ev.map((e) => [EV[e[0]] || e[2], say(e[1])]),
      ],
      lists: () => [],
      actions: [
        {
          id: "horing",
          name: (L) => nf(L.length) + " forslag kan du fortsatt si noe om",
          rows: (r) => r.ev.some((e) => (e[0] === "HOERFRIST" || e[0] === "HOER") && e[1] >= TODAY),
          fact: (L) => "Komiteen har en høring eller en frist foran seg i " + nf(L.length) + " saker.",
          read: "Etter høringen er det vanskeligere å påvirke. De som skal bruke reglene, bør si fra før.",
          ask: "Velg sakene som angår dere, og meld dere til høringen hos Stortinget.",
        },
        {
          id: "snart",
          name: (L) => nf(L.length) + " forslag skal være ferdige i komiteen innen februar",
          rows: (r) => r.ev.some((e) => e[0] === "AVGFRIST" && e[1] >= TODAY && e[1] < num("2027-03-01")),
          fact: (L) => "Komiteen har satt en siste dag før 1. mars 2027 for " + nf(L.length) + " lovforslag.",
          read: "Blir de vedtatt, kan de gjelde alt fra sommeren. Da er det kort tid til å endre rutiner og skjemaer.",
          ask: "Se hvilke tjenester og skjemaer forslagene treffer, og lag en plan nå.",
        },
        {
          id: "kom",
          name: (L) => nf(L.length) + " forslag kan angå kommunene",
          rows: (r) => r.kom,
          fact: (L) => "Et program har funnet ord om kommuner i " + nf(L.length) + " av " + nf(bills.length) + " forslag.",
          read: "Ordet kan stå der uten at kommunen får en ny plikt. Men her er sjansen størst.",
          ask: "Les de korteste først, og noter hvilke som gir nye oppgaver eller utgifter.",
        },
      ],
    };
    const TY = [
        ["Peker til feil regel", "reg"],
        ["Feil navn", "law"],
        ["Skrivefeil eller uklar tekst", "guide"],
        ["Tall som ikke stemmer", "svc"],
        ["Glemt beskjed i teksten", "form"],
        ["Regler som motsier hverandre", "gas"],
      ],
      WT = ["", "Liten", "Merkbar", "Rydding"],
      faults = SIX.feil.map((f, k) => ({
        id: "f" + k,
        name: f[0] + (f[1] ? ", " + f[1] : ""),
        law: f[0],
        kind: f[2],
        w: f[3],
        dep: f[4],
        hits: [],
        changed: null,
        size: 4 - f[3],
        color: TY[f[2]][1],
        ai: 1,
        q: f[5],
        wrong: f[6],
        why: f[7],
        fix: f[8],
        was: f[9],
        b: f[10],
        doc: lawOf(f[12]),
        src: f[13],
        links: [null, f[11]],
      }));
    const feil = {
      ...still,
      id: "feil",
      name: "Feil",
      title: "Hvor er det feil i lover og regler, og hvordan kan de rettes?",
      about: "Hver prikk er en feil KI har funnet. Trykk på en for å se ordene som er feil, og et forslag til retting.",
      src: "Ordene er hentet fra Lovdata og utgiverne. KI har funnet feilene og skrevet forslagene. Ingen jurist har sett på dem.",
      rows: faults,
      kinds: TY,
      kindLabel: "Slags feil",
      kpis: (rows) => [
        [nf(rows.length), "feil i utvalget", null, "svc"],
        [nf(rows.filter((r) => r.b).length), "har et ferdig forslag til ny tekst", null, "guide"],
        [nf(new Set(rows.map((r) => r.law)).size), "lover, forskrifter og andre tekster", null, "law"],
      ],
      cols: [
        { h: "Slags feil", v: (r) => TY[r.kind][0] },
        { h: "Hva er galt", v: (r) => cut(r.wrong, 130) },
        depCol2(),
        { h: "Bygger på regelen", n: 1, v: (r) => (r.doc ? r.doc.size : 0) },
        { h: "Har ny tekst", off: 1, v: (r) => (r.b ? "Ja" : "Nei") },
        SOURCE,
      ],
      sort: 3,
      views: [
        ["Departement", "bars", "Hvor mange feil som er funnet i reglene til hvert departement. Fargen er slags feil."],
        ["Slags feil", "groups", "Hver prikk er en feil."],
      ],
      group: (r) => (S && A.views[S.view][1] === "bars" ? depName(r.dep) : TY[r.kind][0]),
      facts: (r) => [
        ["Slik står det", el("q", {}, r.q)],
        ["Hva er galt", r.wrong],
        ["Hvorfor det betyr noe", r.why],
        ["Forslag til retting", r.fix],
        ...(r.b ? [["Ny tekst", el("q", {}, r.b)]] : []),
        ["Ansvarlig", depName(r.dep)],
      ],
      lists: (r) => (r.doc ? [["Regelen", [r.doc]]] : []),
      mark: [
        "KI har funnet feilene",
        "KI har lest lovene, sammenlignet dem og skrevet forslagene. Ordene fra loven er hentet fra kilden.",
        "25. til 27. desember 2026",
      ],
      actions: [
        {
          id: "bredt",
          name: (L) => nf(L.length) + " feil står i regler mye annet bygger på",
          rows: (r) => r.doc && r.doc.size >= 50,
          fact: (L) => nf(L.length) + " av feilene står i lover og forskrifter med minst 50 dokumenter under seg.",
          read: "En feil her kan bli kopiert videre til veiledere, skjemaer og vedtak.",
          ask: "Rett disse først. Mange er små nok til å tas i neste samlelov.",
        },
        {
          id: "klar",
          name: (L) => nf(L.length) + " feil har en ny tekst klar",
          rows: (r) => !!r.b,
          fact: (L) => "KI har skrevet den nye teksten, ord for ord, for " + nf(L.length) + " feil.",
          read: "Det meste er henvisninger til regler som har byttet navn eller nummer. De krever lite utredning.",
          ask: "La en jurist gå gjennom en bunke om gangen i Lovlab, og send dem samlet.",
        },
        {
          id: "motsier",
          name: (L) => nf(L.length) + " feil gjelder tall eller regler som ikke går opp",
          rows: (r) => r.kind === 3 || r.kind === 5,
          fact: (L) => nf(L.length) + " steder stemmer ikke tallene eller reglene med hverandre.",
          read: "Her kan folk få feil svar. Det er alvorligere enn en gal henvisning.",
          ask: "Be det ansvarlige departementet si hva som skal gjelde, og legg det ut.",
        },
      ],
    };
    const lab = SIX.lab.laws.map((l, k) => {
        const doc = lawOf(l[9]);
        return {
          id: "l" + k,
          name: l[0] + " § " + l[1] + (l[2] ? " " + l[2] : ""),
          kind: l[4] ? 0 : 1,
          dep: doc ? doc.dep : -1,
          hits: [],
          changed: null,
          size: doc ? doc.size : 0,
          color: l[4] ? "svc" : "mute",
          ai: 1,
          q: l[3],
          b: l[4],
          pro: l[5],
          con: l[6],
          eff: l[7],
          prot: l[8],
          doc,
          links: [null, doc?.links[1] || null],
        };
      }),
      fixes = faults
        .filter((f) => f.b)
        .map((f) => ({
          ...f,
          id: "r" + f.id,
          kind: 2,
          color: "guide",
          q: f.was || f.q,
          full: f.q,
          pro: f.why,
          con: null,
          eff: f.wrong,
          size: f.doc ? f.doc.size : 0,
        }));
    const lovlab = {
      ...still,
      id: "lovlab",
      name: "Lovlab",
      title: "Hvordan kan regelen skrives bedre?",
      about:
        "Velg en regel i tabellen. Til venstre står ordene i dag. Til høyre er et forslag du kan skrive om. Det du skriver, blir i denne nettleseren.",
      src: "Ordene i dag er hentet fra Lovdata. KI har skrevet forslagene. Ingen jurist har lest dem. Et utkast her endrer ingen lov.",
      rows: [...lab, ...fixes],
      kinds: [
        ["Må endres", "svc"],
        ["Kan stå som den er", "mute"],
        ["Rettelse av feil", "guide"],
      ],
      kindLabel: "Hva slags",
      kpis: (rows) => {
        const n = Object.keys(store.lab || {}).length;
        return [
          [nf(rows.filter((r) => r.kind === 0).length), "paragrafer må endres for å godkjenne ferdige boenheter én gang", null, "svc"],
          [nf(rows.filter((r) => r.kind === 2).length), "feil har et forslag klart", null, "guide"],
          [nf(n), "utkast har du skrevet om", null, "law"],
        ];
      },
      cols: [
        { h: "Hva slags", v: (r) => ["Må endres", "Kan stå", "Rettelse"][r.kind] },
        { h: "Hva saken er", v: (r) => cut(r.eff, 120) },
        depCol2(),
        { h: "Bygger på regelen", n: 1, v: (r) => r.size },
        { h: "Ditt utkast", v: (r) => (store.lab?.[r.id] != null ? "Ja" : "–") },
        SOURCE,
      ],
      sort: 3,
      views: [
        ["Utkast", "draft", ""],
        ["Fordeling", "bars", "Hvor forslagene ligger."],
      ],
      group: (r) => depName(r.dep),
      facts: (r) => [
        ["Slik står det", el("q", {}, r.q)],
        ["Hva saken er", r.eff],
        ...(r.b ? [["Forslag", el("q", {}, r.b)]] : [["Hva den verner", r.prot]]),
      ],
      lists: (r) => (r.doc ? [["Regelen", [r.doc]]] : []),
      mark: ["KI har skrevet forslagene", "KI har skrevet utkastene og for og mot. Ordene i dag er lovens egne.", "27. desember 2026"],
      actions: [
        {
          id: "bolig",
          name: (L) => "Ferdige boenheter: " + nf(L.length) + " paragrafer må endres",
          rows: (r) => r.kind === 0,
          fact: () => "KI har gått gjennom " + nf(lab.length) + " paragrafer for spørsmålet: " + SIX.lab.q,
          read: "Huset kan godkjennes én gang for hele landet. Tomten må kommunen fortsatt vurdere hver gang.",
          ask: "Les de fire utkastene, og skriv dem om til de er slik du vil ha dem.",
        },
        {
          id: "stor",
          name: (L) => nf(L.length) + " rettelser gjelder regler mye bygger på",
          rows: (r) => r.kind === 2 && r.size >= 100,
          fact: (L) => nf(L.length) + " ferdige rettelser står i lover og forskrifter med minst 100 dokumenter under seg.",
          read: "Rettelsene er små, men mange leser dem.",
          ask: "Gå gjennom dem én for én, og last ned bunken når den er klar.",
        },
      ],
    };
    function depCol2() {
      return { h: "Departement", v: (r) => depName(r.dep) };
    }
    /* Tjenester: the forms */
    const forms = SIX.skjema.map((f, k) => ({
        id: "s" + k,
        name: f[0],
        owner: f[1],
        hours: f[2] || 0,
        subs: f[3],
        min: f[4],
        paper: f[5],
        med: f[6],
        why: f[7],
        re: f[9],
        kind: /papir/i.test(f[6] || "") ? (/elektronisk/i.test(f[6]) ? 1 : 2) : 0,
        dep: -1,
        hits: [],
        changed: f[10] ? num(f[10]) : null,
        size: f[2] || 0,
        color: /papir/i.test(f[6] || "") ? (/elektronisk/i.test(f[6]) ? "form" : "svc") : "guide",
        links: [null, f[8]],
        web: f[11],
      })),
      hrs = forms.reduce((n, r) => n + r.hours, 0),
      topF = new Set([...forms].sort((a, b) => b.hours - a.hours).slice(0, 10));
    const byO = new Map();
    forms.forEach((r) => byO.set(r.owner, (byO.get(r.owner) || 0) + r.hours));
    const bigO = new Set(
      [...byO]
        .sort((a, b) => b[1] - a[1])
        .slice(0, 11)
        .map((x) => x[0]),
    );
    const skjemaer = {
      ...still,
      id: "skjemaer",
      name: "Skjemaer",
      title: "Hvilke skjemaer tar mest tid?",
      about: "Oppgaveregisteret har regnet ut hvor lang tid næringslivet bruker på hvert skjema i året. Prikken er så stor som tiden.",
      src: "Oppgaveregisteret i Brønnøysund. Tiden er etatenes egne anslag, og noen er gamle.",
      rows: forms,
      kinds: [
        ["Bare på nett", "guide"],
        ["Nett eller papir", "form"],
        ["Bare på papir", "svc"],
      ],
      kindLabel: "Hvordan det sendes inn",
      noDep: 1,
      kpis: (rows) => [
        [nf(rows.reduce((n, r) => n + r.hours, 0) / 1e6, 1) + " mill. timer", "bruker næringslivet på skjemaene i året", null, "form"],
        [nf(rows.length), "skjemaer i utvalget", null, "law"],
        [nf(rows.filter((r) => r.kind).length), "kan sendes på papir", null, "svc"],
      ],
      cols: [
        { h: "Eier", v: (r) => r.owner },
        { h: "Timer i året", n: 1, v: (r) => r.hours },
        { h: "Innsendinger i året", n: 1, v: (r) => (r.subs == null ? null : +r.subs), f: (r) => (r.subs == null ? "–" : nf(+r.subs)) },
        { h: "Minutter på nett", n: 1, v: (r) => (r.min == null ? null : +r.min), f: (r) => (r.min == null ? "–" : nf(+r.min)) },
        { h: "Sendes inn", v: (r) => r.med || "–" },
        { h: "Godkjent", n: 1, off: 1, v: (r) => r.changed, f: (r) => (r.changed == null ? "–" : say(r.changed)) },
        SOURCE,
      ],
      sort: 1,
      views: [
        ["Tid", "bubbles", "Størrelsen er timene næringslivet bruker i året, samlet etter eier."],
        ["Fordeling", "bars", "Timer i året for hver eier."],
      ],
      group: (r) => (bigO.has(r.owner) ? r.owner : "Andre etater"),
      weight: (r) => r.hours,
      unit: " timer",
      most: 12,
      facts: (r) => [
        ["Eier", r.owner],
        ["Hva det er til", r.why || "Ikke oppgitt"],
        ["Timer i året", nf(r.hours)],
        ["Innsendinger i året", r.subs == null ? "Ikke oppgitt" : nf(+r.subs)],
        ["Tid på nett", r.min == null ? "Ikke oppgitt" : nf(+r.min) + " minutter"],
        ["Sendes inn", r.med || "Ikke oppgitt"],
        ["Bruker opplysninger på nytt fra", r.re ? nf(r.re) + " registre" : "Ingen oppgitt"],
      ],
      lists: (r) => [
        ["Andre skjemaer fra samme eier", forms.filter((x) => x.owner === r.owner && x !== r).sort((a, b) => b.hours - a.hours)],
      ],
      actions: [
        {
          id: "ti",
          name: () => "Ti skjemaer tar " + nf(([...topF].reduce((n, r) => n + r.hours, 0) / hrs) * 100) + " % av tiden",
          rows: (r) => topF.has(r),
          fact: (L) =>
            "De ti største tar " + nf(L.reduce((n, r) => n + r.hours, 0) / 1e6, 1) + " av " + nf(hrs / 1e6, 1) + " millioner timer i året.",
          read: "Litt mindre arbeid i noen få skjemaer kan spare mer tid enn å fjerne hundrevis av små.",
          ask: "Start med de ti. Spør hvilke felt etaten alt kan hente fra andre registre.",
        },
        {
          id: "papir",
          name: (L) => nf(L.length) + " skjemaer finnes bare på papir",
          rows: (r) => r.kind === 2,
          fact: (L) => nf(L.length) + " skjemaer kan ikke sendes på nett, ifølge Oppgaveregisteret.",
          read: "Noen har kanskje fått en nettløsning uten at registeret er oppdatert.",
          ask: "Sjekk om det stemmer, og flytt de mest brukte til nett først.",
        },
        {
          id: "nytt",
          name: (L) => nf(L.length) + " tunge skjemaer henter ingenting fra andre registre",
          rows: (r) => !r.re && r.hours >= 1e4,
          fact: (L) => nf(L.length) + " skjemaer tar minst 10 000 timer i året og oppgir ingen registre de henter opplysninger fra.",
          read: "Bedriften kan ha svart på det samme før, til en annen etat.",
          ask: "Sammenlign feltene med det Enhetsregisteret og Nav alt har.",
        },
      ],
    };
    /* Departement */
    const M = SIX.dept,
      fOf = (d) => faults.filter((f) => f.dep === d).length,
      own = (n) => DATA.depadm[n] || [0, 0, 0, 0, 0],
      HUE = [
        "law",
        "reg",
        "guide",
        "svc",
        "form",
        "surge",
        "gas",
        "farm",
        "hydro",
        "wind",
        "grid",
        "spawn",
        "min",
        "right",
        "clay",
        "fish",
      ],
      deps = M.map((m, k) => {
        const L = docs.filter((r) => r.dep === m.d),
          fy = Object.keys(m.f).sort();
        return {
          id: "m" + k,
          name: m.n,
          m,
          kind: 0,
          dep: m.d,
          hits: [],
          changed: null,
          size: m.w,
          color: HUE[k % 16],
          laws: L.filter((r) => r.kind === 0).length,
          regs: L.filter((r) => r.kind === 1).length,
          svcs: L.filter((r) => r.kind === 3).length,
          fte: m.f[fy.at(-1)],
          faults: fOf(m.d),
          links: [null, m.c[0]?.[4] || null],
          to: "dep-" + slug(DEP[m.d]),
        };
      });
    const departement = {
      ...still,
      id: "departement",
      name: "Forvaltningen",
      title: "Hvem styrer hva, og med hvilke penger?",
      about: "De 16 departementene side om side. Velg ett for å se pengene, reglene og tjenestene det har ansvar for.",
      src: "Stortingets budsjettvedtak for 2027, SSB tabell 12623 (årsverk) og Lovdata.",
      rows: deps,
      kinds: [["Departementer", "law"]],
      noDep: 1,
      noKind: 1,
      kpis: (rows) => [
        [bn2(rows.reduce((n, r) => n + r.m.w, 0)), "går gjennom departementene i 2027", null, "out"],
        [nf(rows.reduce((n, r) => n + (r.fte || 0), 0)), "årsverk i departementene og etatene de styrer", null, "law"],
        [nf(rows.reduce((n, r) => n + r.laws + r.regs, 0)), "lover og forskrifter", null, "reg"],
      ],
      cols: [
        { h: "Budsjett 2027", n: 1, v: (r) => r.m.w, f: (r) => bn2(r.m.w) },
        { h: "Endring fra 2026", n: 1, v: (r) => growth(r.m.b, r.m.w), f: (r) => sg(growth(r.m.b, r.m.w), 1) + " %" },
        { h: "Egen drift, mill. kr", n: 1, v: (r) => own(r.name)[1] },
        { h: "Årsverk", n: 1, v: (r) => r.fte ?? null, f: (r) => (r.fte ? nf(r.fte) : "–") },
        { h: "Lover", n: 1, v: (r) => r.laws },
        { h: "Forskrifter", n: 1, v: (r) => r.regs },
        { h: "Tjenester", n: 1, off: 1, v: (r) => r.svcs },
        { h: "Feil funnet av KI", n: 1, off: 1, v: (r) => r.faults },
      ],
      sort: 0,
      views: [
        ["Penger", "tree", "Flaten er budsjettet for 2027. Trykk på et departement for å se mer."],
        ["Fordeling", "bars", "Budsjettet for 2027 i milliarder kroner."],
      ],
      group: (r) => r.name,
      weight: (r) => r.m.w / 1e9,
      unit: " mrd. kr",
      tree: (r) => [r.m.b, r.m.w],
      facts: (r) => [
        ["Budsjett 2027", bn2(r.m.w)],
        ["Endring fra 2026", sg(growth(r.m.b, r.m.w), 1) + " %"],
        ["Til å drive departementet", nf(own(r.name)[1]) + " mill. kr"],
        ["Årsverk", r.fte ? nf(r.fte) : "Ikke oppgitt"],
        ["Lover og forskrifter", nf(r.laws) + " og " + nf(r.regs)],
        ["Tjenester", nf(r.svcs)],
        ["Feil funnet av KI i reglene", nf(r.faults)],
      ],
      lists: () => [],
      actions: [
        {
          id: "vokser",
          name: (L) => nf(L.length) + " departementer får minst 10 % mer",
          rows: (r) => growth(r.m.b, r.m.w) >= 10,
          fact: (L) =>
            L.map((r) => r.name.replace("departementet", "") + " " + sg(growth(r.m.b, r.m.w)) + " %").join(", ") +
            ". Tallene er ikke justert for prisstigning.",
          read: "Stor vekst på ett år kan være en ny oppgave, eller penger som er flyttet fra et annet departement.",
          ask: "Åpne departementet og se hvilke kapitler som vokser.",
        },
        {
          id: "regler",
          name: (L) => nf(L.length) + " departementer eier over halvparten av reglene",
          rows: (r) => {
            const s = [...deps].sort((a, b) => b.laws + b.regs - a.laws - a.regs),
              half = deps.reduce((n, x) => n + x.laws + x.regs, 0) / 2;
            let n = 0;
            for (const x of s) {
              n += x.laws + x.regs;
              if (x === r) return true;
              if (n >= half) return false;
            }
          },
          fact: (L) =>
            L.map((r) => r.name).join(", ") +
            " har til sammen " +
            nf(L.reduce((n, r) => n + r.laws + r.regs, 0)) +
            " lover og forskrifter.",
          read: "Forenkling her merkes mest. De har også flest regler å holde ved like.",
          ask: "Start opprydding i gamle forskrifter her.",
        },
        { ...T.actions.find((a) => a.id === "drift"), found: null },
      ],
    };
    const LAYDEP = { 3: ["oil", "hydro", "grid"], 13: ["farm", "fish", "gear"], 8: ["spawn"], 7: ["flood", "slide"] };
    const single = deps.map((d) => {
      const m = d.m,
        L = docs.filter((r) => r.dep === m.d),
        ch = m.c.map((c, k) => ({
          id: "c" + m.d + "-" + k,
          name: c[1],
          no: c[0],
          b: c[2],
          w: c[3],
          kind: 6,
          still: 1,
          dep: m.d,
          hits: [],
          changed: null,
          size: 0,
          color: "out",
          chap: 1,
          links: [null, c[4]],
        })),
        fy = Object.keys(m.f).sort(),
        o = own(m.n),
        when = m.on ? say(num(m.on)) : "";
      return {
        ...T,
        ...span,
        id: d.to,
        name: m.n,
        title: m.n,
        about: m.h ? "" : "Pengene, reglene og tjenestene departementet har ansvar for.",
        lead: m.h,
        when,
        src: "Stortingets budsjettvedtak for 2027, SSB tabell 12623, Lovdata, regjeringen.no og Riksrevisjonen.",
        rows: [...ch, ...L],
        kinds: [...KIND.slice(0, 6), ["Budsjettkapittel", "out"]],
        river: null,
        noDep: 1,
        dept: d,
        over: LAYDEP[m.d] || [],
        pyr: 7,
        order: [6, 0, 1, 2, 3, 4, 5],
        tree: (r) => (r.chap ? [r.b, r.w] : null),
        weight: null,
        views: [
          ["Pyramide", "pyramid", "Hver prikk er en rad i tabellen. De som er endret i perioden, lyser."],
          ["Flater", "tree", "Trykk på en flate for å gå inn i den."],
          ["Fordeling", "bars", "Hvor mange det er av hvert slag."],
          ["Kart", "map", "Velg en kommune på kartet, så viser tabellen det som gjelder der."],
        ],
        group: (r) => (r.chap ? "Budsjettkapittel" : KIND[r.kind][0]),
        cols: [
          { h: "Type", v: (r) => (r.chap ? "Budsjettkapittel" : KIND[r.kind][0]) },
          { h: "Kroner i 2027", n: 1, v: (r) => (r.chap ? r.w : null), f: (r) => (r.chap ? bn2(r.w) : "–") },
          {
            h: "Endring fra 2026",
            n: 1,
            v: (r) => (r.chap ? growth(r.b, r.w) : null),
            f: (r) => (r.chap ? (r.b ? sg(growth(r.b, r.w), 1) + " %" : "Nytt") : "–"),
          },
          { h: "Står under", n: 1, v: (r) => (r.chap ? null : r.size), f: (r) => (r.chap ? "–" : nf(r.size)) },
          { h: "Sist endret", n: 1, v: (r) => r.changed, f: (r) => (r.changed == null ? "–" : say(r.changed)) },
          SOURCE,
        ],
        sort: 1,
        kpis: () => [
          [bn2(m.w), "i budsjettet for 2027, " + sg(growth(m.b, m.w), 1) + " % fra 2026", null, "out"],
          [nf(m.f[fy.at(-1)] || 0), "årsverk i " + fy.at(-1) + ", i departementet og etatene", fy.map((y) => m.f[y]), "law", fy.length - 1],
          [nf(d.laws + d.regs), "lover og forskrifter", null, "reg"],
          [nf(o[1]) + " mill. kr", "til å drive departementet selv", null, "in"],
        ],
        facts: (r) =>
          r.chap
            ? [
                ["Kapittel", r.no],
                ["2027", bn2(r.w)],
                ["2026", bn2(r.b)],
                ["Endring", r.b ? sg(growth(r.b, r.w), 1) + " %" : "Nytt i 2027"],
              ]
            : T.facts(r),
        lists: (r) => (r.chap ? [] : T.lists(r)),
        actions: [
          ...m.k.map((q, k) => ({
            id: "valg" + k,
            idea: 1,
            when,
            name: () => q[0],
            fact: () => "Når det må avgjøres: " + q[1].charAt(0).toLowerCase() + q[1].slice(1) + ".",
            src: m.a[0] ? ["Riksrevisjonens rapporter til Stortinget", m.a[0][1]] : null,
            read: q[2],
            alts: q[3],
          })),
          {
            id: "gamle",
            name: (L) => nf(L.length) + (L.length === 1 ? " forskrift" : " forskrifter") + " er ikke endret på 30 år",
            rows: (r) => r.kind === 1 && r.changed != null && r.changed < num("1997-01-01"),
            fact: (L) => nf(L.length) + " av " + nf(d.regs) + " forskrifter ble laget eller sist endret før 1997.",
            read: "Noen er trolig fullført eller ute av bruk.",
            ask: "Gå gjennom dem samlet, og opphev dem som ikke trengs.",
          },
          {
            id: "nyttar",
            name: (L) => nf(L.length) + " regler endres 1. januar",
            rows: (r) => r.hits.includes(num("2027-01-01")),
            span: [YA, num("2027-01-31")],
            fact: (L) => nf(L.length) + " av departementets lover og forskrifter har endringer som gjelder fra 1. januar 2027.",
            read: "Veiledere, skjemaer og nettsider må stemme fra første dag.",
            ask: "Sjekk det som bygger på disse reglene.",
          },
          ...(d.faults
            ? [
                {
                  id: "feil",
                  idea: 1,
                  name: () => "KI har funnet " + nf(d.faults) + " feil i reglene",
                  fact: () =>
                    nf(d.faults) + " steder i departementets regler er det en feil, for eksempel en henvisning til en opphevet lov.",
                  read: "De fleste er små. Noen kan gi feil svar.",
                  go: [
                    "Se feilene",
                    () => {
                      store.s.feil = { ...(store.s.feil || {}), dep: DEP[m.d] };
                      location.hash = "feil";
                    },
                  ],
                },
              ]
            : []),
        ],
      };
    });
    E.name = "Endringer";
    V.name = "Tjenester";
    return [lover, stortinget, feil, lovlab, skjemaer, departement, ...single, simSurface()];
  }
  /* ---- SIM Norge: the model from the portal (sim_model.js), unchanged. What the reader chooses at left is run again at once. ---- */
  const LEV2 = {
      own: ["Norsk, åpen KI på egne maskiner", 1, " mrd. kr i året"],
      open: ["Åpen kildekode og felles systemer", 0, " % flyttet i året"],
      health: ["KI og automatisering på sykehusene", 1, " % av arbeidet i året"],
      tech: ["Digitale hjelpemidler i eldreomsorgen", 1, " % av arbeidet i året"],
      robot: ["Roboter i omsorgen", 1, " av 1,5"],
      school: ["KI som støtte i skolen", 1, " av 2"],
      office: ["KI på offentlige kontorer og i Nav", 2, " % av arbeidet i året"],
      auto: ["Roboter i industri, landbruk og bygg", 1, " mrd. kr i året"],
      tax: ["Skatter", 1, " % av økonomien"],
      pension: ["Senere pensjon", 1, " år"],
      oil: ["Olje og gass", 2, " ganger ventet leting"],
      catch: ["Fiske etter torsk og sild", 2, " ganger rådet"],
      climate: ["Kutt i utslipp", 1, " % i året"],
      power: ["Ny kraft", 1, " TWh i året"],
      farm: ["Mat fra norske gårder", 2, " % i året"],
      protect: ["Mer sikring mot flom og skred", 1, " mrd. kr i året"],
      migration: ["Netto innvandring", 1, " ganger SSBs hovedbane"],
      industry: ["Ny industri som bruker mye kraft", 1, " TWh i året"],
      fish: ["Oppdrett av fisk", 1, " % i året"],
      tollFood: ["Ekstra toll på mat", 0, " %"],
      tollGoods: ["Ekstra toll på ferdige varer", 0, " %"],
      tollInput: ["Ekstra toll på maskiner og materialer", 0, " %"],
      aid: ["Bistand", 1, " ganger i dag"],
    },
    LGR = [
      ["KI og roboter", ["own", "open", "health", "tech", "robot", "school", "office", "auto"], "law"],
      ["Statens ressurser", ["tax", "pension", "oil", "catch"], "in"],
      ["Miljøet", ["climate", "power"], "guide"],
      ["Det alle trenger", ["farm", "protect", "migration"], "svc"],
      ["Det vi lever av", ["industry", "fish"], "reg"],
      ["Handel og samarbeid", ["tollFood", "tollGoods", "tollInput", "aid"], "form"],
    ],
    MEA = [
      ["share", "Arbeid i helse og omsorg", "% av alt arbeid", (a) => a.share, 1],
      ["gap", "Mangler i statsbudsjettet", "% av økonomien", (a) => a.gap, 1],
      ["fundpp", "Oljefondet per innbygger", "mill. kr", (a) => a.fundpp, 1],
      ["room", "Igjen etter skatt per innbygger", "tusen kr", (a) => a.room, 0],
      ["bal", "Kraft til overs", "TWh i et vanlig år", (a) => a.bal, 0],
      ["oil", "Olje og gass", "mill. Sm³ i året", (a) => a.oil, 0],
      ["cutEm", "Kutt i utslipp siden 1990", "%", (a) => a.cutEm, 0],
      ["food", "Mat vi lager selv", "% av maten vi spiser", (a) => a.food, 0],
    ],
    GOL = [
      ["needs", "Det alle trenger"],
      ["resources", "Statens ressurser"],
      ["environment", "Miljøet"],
      ["value", "Skape verdier"],
      ["trade", "Handel og samarbeid"],
    ],
    WOR = [
      ["", "Som ventet"],
      ["ai_none", "KI leverer ingenting"],
      ["ai_much", "KI leverer mye"],
      ["oil_low", "Lav oljepris"],
      ["trade_war", "Handelskrig"],
      ["warmer", "Varmere verden"],
    ];
  const simSt = () => (store.sim ||= { plan: "base", world: "", event: "", mine: null });
  let simHeld = {};
  function simRun() {
    if (!SM) SM = simModel.make(SIX.sim);
    const s = simSt(),
      P = SIX.sim.plans.find((p) => p.id === s.plan),
      plan = s.plan === "mine" && s.mine ? SM.planOf(s.mine) || SM.base() : P ? SM.planOf(P.code) : SM.base(),
      ev = SIX.sim.events.find((e) => e.event === s.event),
      world = {
        ...SM.WORLD,
        ...(s.world ? SM.worlds[s.world] : {}),
        events: ev ? { [ev.event]: { year: ev.year, strength: 1, spread: ev.spread } } : {},
      },
      key = JSON.stringify([SM.codeOf(plan), s.world, s.event]);
    if (simHeld.key !== key) {
      const path = SM.run(plan, world, 0);
      simHeld = { key, plan, path, goals: SM.goals(path) };
    }
    simHeld.base ||= null;
    if (!simRun.base) {
      simRun.base = SM.run(SM.base(), SM.WORLD, 0);
      simRun.bg = SM.goals(simRun.base);
    }
    return { ...simHeld, base: simRun.base, bg: simRun.bg, s, P, ev };
  }
  function simName() {
    const { s, P, ev } = simRun();
    return (s.plan === "mine" ? "Din vei" : P ? P.title : "Dagens kurs") + (ev ? ", med «" + ev.title.toLowerCase() + "»" : "");
  }
  function simSet(k, v) {
    const { plan } = simRun(),
      next = plan.map((t) => ({ ...t }));
    next.forEach((t, i) => {
      const [lo, hi] = SM.reach(next, i, k);
      t[k] = clamp(v, lo, hi);
    });
    const s = simSt();
    s.mine = SM.codeOf(next);
    s.plan = "mine";
    simNew();
  }
  function simNew(quiet) {
    keep();
    hills = null;
    FK = null;
    figures();
    layout();
    table();
    mark();
    if (sel) detail();
    if (!quiet) {
      const f = document.activeElement?.id;
      rail();
      if (f) $(f)?.focus();
    }
  }
  const levWord = (k, v) => nf(v, LEV2[k][1]) + LEV2[k][2];
  function simSurface() {
    const ys = Array.from({ length: 35 }, (_, i) => String(2026 + i)),
      yi2 = (t) => clamp(+iso(t).slice(0, 4) - 2026, 0, 34),
      keys = LGR.flatMap(([g, K, c], q) => K.map((k) => [k, g, c, q])),
      rows = keys.map(([k, g, c, q]) => ({
        id: "v" + k,
        k,
        name: LEV2[k][0],
        g,
        kind: q,
        dep: -1,
        hits: [],
        changed: null,
        size: 1,
        color: c,
        links: [null, "https://forvaltningstvilling.no/#simnorge"],
        lever: 1,
      })),
      D31 = (y) => num(y + "-12-31");
    return {
      id: "simnorge",
      name: "SIM Norge",
      title: "Hva skjer med Norge hvis vi velger annerledes?",
      about: "Velg en vei, eller dra i valgene. Modellen regner år for år til 2060. Den er til å prøve ut valg i, ikke et varsel.",
      src: "Modellen bygger på tall fra SSB, Stortinget, Sokkeldirektoratet, NVE og Havforskningsinstituttet, og på antakelser KI har laget.",
      rows,
      kinds: LGR.map((g) => [g[0], g[2]]),
      kindLabel: "Slags valg",
      noDep: 1,
      yearly: ys,
      from: D31(2026),
      to: D31(2046),
      min: D31(2026),
      max: D31(2060),
      sim: 1,
      yr: (t) => String(2026 + yi2(t)),
      kpis: (_, s) => {
        const { path, base } = simRun(),
          i = yi2(s.t),
          K = (k) => MEA.find((m) => m[0] === k),
          one = (k, w, c) => {
            const m = K(k),
              d = m[3](path[i]) - m[3](base[i]);
            return [
              nf(m[3](path[i]), m[4]) + (k === "fundpp" ? " mill. kr" : " %"),
              w + " i " + (2026 + i) + (Math.abs(d) >= 0.05 ? ". " + sg(d, 1) + " mot dagens kurs" : ""),
              path.map(m[3]),
              c,
              i,
            ];
          };
        return [
          one("share", "av alt arbeid går til helse og omsorg", "svc"),
          one("gap", "av økonomien mangler i statsbudsjettet", "in"),
          one("fundpp", "i oljefondet per innbygger", "law"),
        ];
      },
      cols: [
        { h: "Område", v: (r) => r.g },
        { h: "Valgt nå", n: 1, v: (r) => simRun().plan.at(-1)[r.k], f: (r) => levWord(r.k, simRun().plan.at(-1)[r.k]) },
        { h: "I dag", n: 1, v: (r) => SM.today[r.k], f: (r) => levWord(r.k, SM.today[r.k]) },
        { h: "Kan velges fra", n: 1, off: 1, v: (r) => SM.LEVERS[r.k].min, f: (r) => nf(SM.LEVERS[r.k].min, 1) },
        { h: "Kan velges til", n: 1, v: (r) => SM.LEVERS[r.k].max, f: (r) => nf(SM.LEVERS[r.k].max, 1) },
      ],
      sort: 0,
      views: [
        ["Hovedtall", "lines", "Hel strek er veien du har valgt. Stiplet strek er dagens kurs."],
        ["Tusen mennesker", "rooms", ""],
        ["Landskapet", "land", ""],
        ["Statsbudsjettet", "money", "Pengene inn og ut dette året, i milliarder kroner. Den tynne streken er 2027."],
        ["Fem mål", "goals", "Hvor godt veien når fem mål, fra 0 til 100. Hva som teller, er et valg."],
        ["Kart", "map", ""],
      ],
      group: (r) => r.g,
      geo: ["old", "people", "rt"],
      over: ["oil", "hydro", "grid"],
      facts: (r) => [
        ["Område", r.g],
        ["Valgt nå", levWord(r.k, simRun().plan.at(-1)[r.k])],
        ["I dag", levWord(r.k, SM.today[r.k])],
        ["Endre", slider(r.k, "d")],
      ],
      lists: () => [],
      mark: [
        "Bygger på antakelser fra KI",
        "Tallene fra i dag er kildenes. Hvordan det går videre, regnes ut av modellen, og 32 av antakelsene i den er laget av KI.",
        "27. desember 2026",
      ],
      actions: [
        ...["energy", "robots", "office"]
          .map((k) => SIX.sim.events.find((e) => e.event === k))
          .filter(Boolean)
          .map((e) => ({
            id: "ev" + e.event,
            idea: 1,
            name: () => e.question,
            fact: () => (e.known[0] ? e.known[0][0] : ""),
            src: e.known[0]?.[1][0] || null,
            read: "Vinner: " + e.gains + " Taper: " + e.loses,
            ask: e.decide.join(" "),
            go: [
              "Prøv det i " + e.year,
              () => {
                simSt().event = e.event;
                simNew();
              },
            ],
          })),
        {
          id: "omsorg",
          idea: 1,
          name: () => {
            const { base } = simRun();
            return "Omsorgen tar " + nf(base[34].share, 1) + " % av alt arbeid i 2060";
          },
          fact: () => {
            const { base } = simRun();
            return (
              "Med dagens kurs går andelen fra " + nf(base[0].share, 1) + " til " + nf(base[34].share, 1) + " prosent, regner modellen."
            );
          },
          read: "Det blir færre til alt annet, som skole, bygg og industri.",
          ask: "Prøv tre veier: mer teknologi, lengre arbeidsliv eller flere som kommer hit.",
          go: [
            "Prøv KI og roboter i omsorgen",
            () => {
              simSt().plan = "simulator-plan-05-omsorg-ki";
              simNew();
            },
          ],
        },
      ],
    };
  }
  function slider(k, p) {
    const L = SM.LEVERS[k],
      v = simRun().plan.at(-1)[k],
      o = el("output", {}, levWord(k, v)),
      q = el("input", {
        type: "range",
        id: p + "-" + k,
        min: L.min,
        max: L.max,
        step: L.step,
        "aria-label": LEV2[k][0],
        oninput: (e) => {
          o.textContent = levWord(k, +e.target.value);
        },
        onchange: (e) => simSet(k, +e.target.value),
      });
    q.value = v;
    return el("div", { class: "lev" }, p === "d" ? null : el("label", { for: p + "-" + k }, LEV2[k][0]), q, o);
  }
  function simRail() {
    const { s } = simRun(),
      pick = (id, lab, L, v, go) =>
        el(
          "div",
          {},
          el("label", { class: "lab", for: id }, lab),
          el(
            "select",
            {
              class: "f",
              id,
              onchange: (e) => {
                go(e.target.value);
                simNew();
              },
            },
            L,
          ),
        ),
      opt = (v, w, on) => el("option", { value: v, selected: on ? "" : null }, w);
    return [
      pick(
        "s-plan",
        "Velg en vei",
        [
          opt("base", "Dagens kurs", s.plan === "base"),
          s.mine ? opt("mine", "Din vei", s.plan === "mine") : null,
          el(
            "optgroup",
            { label: "Én stor endring" },
            SIX.sim.plans.filter((p) => p.about === "way").map((p) => opt(p.id, p.title, s.plan === p.id)),
          ),
          el(
            "optgroup",
            { label: "Hele planer laget av KI" },
            SIX.sim.plans.filter((p) => p.about !== "way").map((p) => opt(p.id, p.title, s.plan === p.id)),
          ),
        ].filter(Boolean),
        0,
        (v) => (s.plan = v),
      ),
      pick(
        "s-world",
        "Verden rundt oss",
        WOR.map(([v, w]) => opt(v, w, s.world === v)),
        0,
        (v) => (s.world = v),
      ),
      pick(
        "s-event",
        "Hva om det skjer",
        [
          opt("", "Ingenting stort", !s.event),
          ...SIX.sim.events.map((e) => opt(e.event, e.title + " (" + e.year + ")", s.event === e.event)),
        ],
        0,
        (v) => (s.event = v),
      ),
      el("span", { class: "lab" }, "Dra i valgene"),
      ...LGR.map(([g, K]) =>
        el(
          "details",
          {
            open: (simRail.on ||= new Set()).has(g) ? "" : null,
            ontoggle: (e) => (e.target.open ? simRail.on.add(g) : simRail.on.delete(g)),
          },
          el("summary", {}, g),
          K.map((k) => slider(k, "l")),
        ),
      ),
    ];
  }
  /* ---- The pictures that only the six surfaces have ---- */
  let hitsX = [],
    ease2 = new Map(),
    xMoves = false;
  const XM = ["tree", "lines", "money", "goals", "stream", "weave", "calc", "cross", "work", "ills", "who", "bills"],
    isX = () => A && (XM.includes(A.views[S.view][1]) || (A.views[S.view][1] === "bars" && moneyOnly())),
    toward = (k, v) => {
      const o = ease2.get(k);
      if (o == null || calm) {
        ease2.set(k, v);
        return v;
      }
      const n = o + (v - o) * 0.16;
      if (Math.abs(v - n) < Math.abs(v) * 0.002 + 0.01) {
        ease2.set(k, v);
        return v;
      }
      ease2.set(k, n);
      xMoves = true;
      return n;
    };
  function drawX() {
    xMoves = false;
    hitsX = [];
    const m = A.views[S.view][1];
    m === "tree"
      ? drawTree()
      : m === "lines"
        ? drawLines()
        : m === "bars"
          ? drawMoneyBars()
          : m === "money"
            ? drawMoney()
            : m === "goals"
              ? drawGoals()
              : {
                  stream: drawStream,
                  weave: drawWeave,
                  calc: drawCalc,
                  cross: drawCross,
                  work: drawWork,
                  ills: drawIlls,
                  who: drawWho,
                  bills: drawBills,
                }[m]();
  }
  // Areas in a rectangle, as near to squares as they come.
  function squares(L, x, y, w, h) {
    const out = [],
      all = L.reduce((n, o) => n + o.v, 0),
      k = (w * h) / all;
    let i = 0;
    while (i < L.length) {
      const s = Math.min(w, h);
      let row = [],
        sum = 0,
        worst = 1e9;
      for (let j = i; j < L.length; j++) {
        const a = L[j].v * k,
          ns = sum + a,
          mx = Math.max(...row.map((o) => o.v * k), a),
          mn = Math.min(...row.map((o) => o.v * k), a),
          q = Math.max((s * s * mx) / (ns * ns), (ns * ns) / (s * s * mn));
        if (q > worst) break;
        row.push(L[j]);
        sum = ns;
        worst = q;
      }
      const t = sum / s;
      let p = 0;
      for (const o of row) {
        const l = (o.v * k) / t;
        out.push(w >= h ? { o, x, y: y + p, w: t, h: l } : { o, x: x + p, y, w: l, h: t });
        p += l;
      }
      if (w >= h) {
        x += t;
        w -= t;
      } else {
        y += t;
        h -= t;
      }
      i += row.length;
    }
    return out;
  }
  function lines2(w, max, font) {
    g.font = font;
    const W2 = w.split(" "),
      L = [];
    let c = "";
    for (const x of W2) {
      if (g.measureText((c + " " + x).trim()).width > max && c) {
        L.push(c);
        c = x;
      } else c = (c + " " + x).trim();
    }
    L.push(c);
    return L;
  }
  function drawTree() {
    const one = new Set(vis.filter((r) => moneyOnly() || !r.side).map((r) => r.kind)).size === 1,
      mo = moneyOnly(),
      all2 = mo ? vis : vis.filter((r) => !r.side),
      money = all2.length && all2.every((r) => A.tree && A.tree(r)),
      L0 = () => {
        const m = new Map();
        all2.forEach((r) => (m.get(r.kind) || m.set(r.kind, []).get(r.kind)).push(r));
        return [...m].map(([k, v]) => ({
          r: { id: "k" + k, name: A.kinds[k][0], tile: k, ghost: 1 },
          v: v.length,
          c: A.kinds[k][1],
          w: nf(v.length),
          s: A.notime || A.yearly ? 0 : v.filter((r) => !r.still && lit(r)).length / v.length,
        }));
      },
      cut = [...vis].sort((a, b) => (A.alt ? (b.tv || 0) - (a.tv || 0) : b.size - a.size)).slice(0, 70),
      L = (
        money
          ? vis
              .map((r) => ({ r, t: A.tree(r) }))
              .filter((o) => o.t[1] > 0)
              .map((o) => ({ ...o, v: o.t[1] }))
          : one && A.alt
            ? cut.map((r) => ({ r, v: Math.max(1, r.tv || 0), c: r.color, w: r.tw || "" }))
            : one
              ? cut.map((r) => ({
                  r,
                  v: Math.max(1, r.size),
                  c: r.color,
                  w: r.size
                    ? nf(r.size) +
                      (r.sol || r.base2 ? (r.size === 1 ? " tjeneste" : " tjenester") : r.level ? " innbyggere" : " bygger på den")
                    : "",
                }))
              : L0()
      ).sort((a, b) => b.v - a.v);
    $("say").replaceChildren(
      el(
        "b",
        {},
        money
          ? mo
            ? "Statens penger, " + A.yr(S.t)
            : A.dept
              ? "Budsjettet for 2027"
              : A.id === "lover"
                ? "Pengene bak lovene i 2027"
                : "Budsjettene for 2027"
          : one
            ? A.kinds[vis[0].kind][0] + (vis.length > 70 ? ": de 70 største" : "")
            : "Hva utvalget består av",
      ),
      money
        ? mo
          ? "Venstre: inn. Høyre: ut. Fargen er endringen fra året før."
          : "Flaten er kroner i 2027. Fargen er endringen fra 2026."
        : one
          ? A.alt
            ? ALTW()
            : vis[0].level
              ? "Flaten er innbyggere."
              : "Flaten er hvor mye som henger på den."
          : A.notime
            ? "Flaten er antall. Trykk på en for å gå inn i den."
            : "Flaten er antall. Den lyse delen er endret så langt i perioden. Trykk for å gå inn.",
    );
    if (!L.length) {
      write(vis.length ? "Ingen kroner å vise i utvalget." : "Ingen rader passer med valgene.", W / 2, H / 2, { al: "center", soft: 1 });
      return;
    }
    const top = 64;
    for (const b of mo
      ? [
          ...squares(
            L.filter((o) => o.r.side === "in"),
            10,
            top,
            W / 2 - 16,
            H - top - 10,
          ),
          ...squares(
            L.filter((o) => o.r.side === "out"),
            W / 2 + 6,
            top,
            W / 2 - 16,
            H - top - 10,
          ),
        ]
      : squares(L, 10, top, W - 20, H - top - 10)) {
      const { r, t } = b.o,
        p = t ? growth(t[0], t[1]) : 0,
        k = r.id,
        x = toward(k + "x", b.x),
        y = toward(k + "y", b.y),
        w = toward(k + "w", b.w),
        h = toward(k + "h", b.h),
        c = !t ? C[b.o.c] : !t[0] ? C.guide : Math.abs(p) < 2 ? C.mute : p > 0 ? C.accent : C.svc;
      g.fillStyle = c;
      g.globalAlpha =
        hot === r || hot?.id === r.id || sel === r
          ? 0.6
          : !t && !b.o.s && !r.still && !r.tile && !A.notime && !A.yearly
            ? lit(r)
              ? 0.7
              : 0.2
            : t
              ? 0.2 + Math.min(0.3, Math.abs(p) / 60)
              : 0.32;
      {
        const al = g.globalAlpha,
          q = g.createLinearGradient(0, y, 0, y + h);
        q.addColorStop(0, c);
        q.addColorStop(1, c.replace("rgb(", "rgba(").replace(")", ", .55)"));
        g.fillStyle = q;
        g.beginPath();
        g.roundRect(x + 2, y + 2, Math.max(1, w - 4), Math.max(1, h - 4), Math.max(0, Math.min(8, w / 5, h / 5)));
        g.globalAlpha = Math.min(1, al * 1.25);
        g.fill();
        g.globalAlpha = Math.min(1, al + 0.3);
        g.strokeStyle = c;
        g.lineWidth = 1;
        g.stroke();
        g.globalAlpha = 1;
      }
      if (b.o.s) {
        const hh = (h - 4) * b.o.s;
        g.fillStyle = rgba(c, 0.5);
        g.beginPath();
        g.roundRect(x + 2, y + h - 2 - hh, w - 4, hh, Math.min(8, hh / 2));
        g.fill();
      }
      if (sel === r) {
        g.strokeStyle = C.ink;
        g.lineWidth = 2;
        g.strokeRect(x + 1.5, y + 1.5, w - 3, h - 3);
      }
      hitsX.push([x, y, w, h, r]);
      if (w < 56 || h < 30) continue;
      g.save();
      g.beginPath();
      g.rect(x, y, w - 4, h);
      g.clip();
      const big = w > 170 && h > 90,
        z = big ? 15 : 12.5,
        N = lines2(w < 230 ? r.name.replace(/departementet$/, "") : r.name, w - 14, "600 " + z + "px system-ui,sans-serif").slice(
          0,
          Math.max(1, Math.floor((h - 24) / (z + 3))),
        );
      N.forEach((q, i) => {
        g.fillStyle = C.ink;
        g.font = "600 " + z + "px system-ui,sans-serif";
        g.textAlign = "left";
        g.fillText(q, x + 8, y + z + 6 + i * (z + 3));
      });
      const yy = y + z + 6 + N.length * (z + 3);
      if (yy < y + h - 3) {
        g.font = (big ? 14 : 12) + "px system-ui,sans-serif";
        g.fillStyle = C.ink;
        g.fillText(t ? bn2(t[1]) + (w > 130 ? (t[0] ? "  " + sg(p, Math.abs(p) < 10 ? 1 : 0) + " %" : "  nytt") : "") : b.o.w, x + 8, yy);
      }
      g.restore();
    }
    const lx = W > 760 ? W - 210 - $("views").offsetWidth : -1;
    if (lx > 380 && money)
      [
        ["Mer", C.accent],
        ["Mindre", C.svc],
        ["Likt", C.mute],
      ].forEach(([w, c], i) => {
        g.fillStyle = c;
        g.globalAlpha = 0.5;
        g.fillRect(lx + i * 66, 22, 12, 12);
        g.globalAlpha = 1;
        write(w, lx + 17 + i * 66, 33, { z: 12.5, soft: 1, halo: C.stage });
      });
  }
  function drawLines() {
    const { path, base } = simRun(),
      yi = clamp(+A.yr(S.t) - 2026, 0, 34),
      sm = W < 640,
      cols = sm ? 2 : 4,
      rw = 8 / cols,
      top = sm ? 64 : 70,
      cw = (W - 20) / cols,
      ch = (H - top - 6) / rw;
    MEA.forEach(([k, n, u, f, d], i) => {
      const x = 10 + (i % cols) * cw,
        y = top + Math.floor(i / cols) * ch,
        w = cw - 18,
        vals = [...path, ...base].map(f),
        lo0 = Math.min(...vals),
        hi = Math.max(...vals),
        lo = k === "gap" || k === "bal" ? Math.min(0, lo0) : Math.max(0, lo0 - (hi - lo0) * 0.4),
        X = (j) => x + (j / 34) * (w - 8) + 2,
        y1 = y + 56,
        y2 = y + ch - 16,
        Y = (v) => y2 - ((v - lo) / (hi - lo || 1)) * (y2 - y1),
        v = toward("l" + k, f(path[yi]));
      g.fillStyle = C.panel;
      g.globalAlpha = 0.75;
      g.beginPath();
      g.roundRect(x - 4, y, cw - 8, ch - 6, 8);
      g.fill();
      g.globalAlpha = 1;
      write(n, x + 4, y + 18, { b: 1, z: sm ? 12.5 : 13.5, halo: C.panel, w: w - 6 });
      g.save();
      write(nf(v, d), x + 4, y + 40, { b: 1, z: 18, halo: C.panel });
      const wv = g.measureText(nf(v, d)).width;
      if (w - wv > 60) write(u, x + wv + 11, y + 40, { z: 12, soft: 1, halo: C.panel, w: w - wv - 14 });
      g.restore();
      if (lo < 0) {
        g.fillStyle = C.line;
        g.fillRect(x + 2, Y(0), w - 6, 1);
      }
      const ln2 = (L, to, c, dash) => {
        g.strokeStyle = c;
        g.lineWidth = dash ? 1.4 : 2.4;
        g.setLineDash(dash ? [4, 3] : []);
        g.beginPath();
        L.slice(0, to + 1).forEach((a, j) => (j ? g.lineTo(X(j), Y(f(a))) : g.moveTo(X(j), Y(f(a)))));
        g.stroke();
        g.setLineDash([]);
      };
      ln2(base, 34, C.soft, 1);
      g.globalAlpha = 0.25;
      ln2(path, 34, C.accent);
      g.globalAlpha = 1;
      ln2(path, yi, C.accent);
      g.fillStyle = C.accent;
      g.beginPath();
      g.arc(X(yi), Y(v), 4, 0, 7);
      g.fill();
      const b = f(base[yi]),
        dd = f(path[yi]) - b;
      hitsX.push([
        x,
        y,
        w,
        ch,
        {
          id: "x" + k,
          ghost: 1,
          name: n + " i " + (2026 + yi) + ": " + nf(f(path[yi]), d) + (Math.abs(dd) >= 0.05 ? ". Dagens kurs: " + nf(b, d) : ""),
        },
      ]);
    });
  }
  const BUDN = () => ({
    over: "Mer enn 3 % av fondet",
    unpaid: "Mangler dekning",
    new: "Nye tiltak",
    ...Object.fromEntries(SIX.sim.budget.groups.map((x) => [x.id, x.title])),
  });
  function drawMoney() {
    const { path } = simRun(),
      yi = clamp(+A.yr(S.t) - 2026, 0, 34),
      b = SM.budget(path[yi]),
      b0 = SM.budget(path[1]),
      N = BUDN(),
      sm = W < 640,
      top = 74,
      col = [
        ["Inn", simModel.INCOME, C.in],
        ["Ut", simModel.SPENDING, C.out],
      ],
      mx = Math.max(...path.filter((_, i) => i % 4 === 0 || i === yi).flatMap((a) => Object.values(SM.budget(a)).filter(Number.isFinite))),
      cw = (W - 20) / (sm ? 1 : 2),
      rows = 11,
      rh = (H - top - 30) / (sm ? rows * 2 + 2 : rows);
    col.forEach(([t, K, c], q) => {
      const x = 10 + (sm ? 0 : q * cw),
        y0 = top + (sm ? q * (rows + 1) * rh : 0),
        lw = sm ? 130 : 190,
        L = K.map((k) => [k, b[k] || 0]).filter((o) => o[1] > 0.5 || (b0[o[0]] || 0) > 0.5),
        sum = K.reduce((n, k) => n + (b[k] || 0), 0);
      write(t + ": " + nf(sum) + " milliarder", x + 4, y0 + 8, { b: 1, z: 15 });
      L.forEach(([k, v], i) => {
        const y = y0 + 18 + i * rh,
          h = Math.min(26, rh * 0.66),
          w = (toward("m" + q + k, v) / mx) * (cw - lw - 80);
        write(N[k] || k, x + lw - 8, y + h * 0.72, { al: "right", z: 13, w: lw - 14 });
        g.fillStyle = c;
        g.globalAlpha = 0.55;
        g.fillRect(x + lw, y, Math.max(1, w), h);
        g.globalAlpha = 1;
        const x0 = x + lw + ((b0[k] || 0) / mx) * (cw - lw - 80);
        g.fillStyle = C.ink;
        g.fillRect(x0 - 1, y - 2, 2, h + 4);
        write(nf(v), Math.max(x + lw + w, x0) + 8, y + h * 0.72, { b: 1, z: 13 });
        hitsX.push([
          x,
          y - 4,
          cw - 20,
          rh,
          { id: "y" + k, ghost: 1, name: (N[k] || k) + ": " + nf(v) + " mrd. kr i " + (2026 + yi) + ", mot " + nf(b0[k] || 0) + " i 2027" },
        ]);
      });
    });
  }
  function drawGoals() {
    const { goals, bg } = simRun(),
      sm = W < 640,
      lw = sm ? 120 : 210,
      top = 84,
      rh = Math.min(74, (H - top - 20) / 5),
      w = W - lw - 70,
      X = (v) => lw + (v / 100) * w,
      pl = (drawGoals.pl ||= SIX.sim.plans
        .filter((p) => p.about === "player")
        .map((p) => [p.title, SM.goals(SM.run(SM.planOf(p.code), SM.WORLD, 0))]));
    [0, 25, 50, 75, 100].forEach((v) => {
      g.fillStyle = C.line;
      g.fillRect(X(v), top - 6, 1, rh * 5);
      write(String(v), X(v), top - 12, { al: "center", z: 12, soft: 1 });
    });
    GOL.forEach(([k, n], i) => {
      const y = top + i * rh,
        v = toward("g" + k, goals[k]),
        h = Math.min(26, rh * 0.42);
      write(n, lw - 12, y + rh * 0.4 + 4, { al: "right", b: 1, z: 14, w: lw - 18 });
      g.fillStyle = C.accent;
      g.globalAlpha = 0.65;
      g.fillRect(lw, y + rh * 0.4 - h / 2, (v / 100) * w, h);
      g.globalAlpha = 1;
      g.fillStyle = C.ink;
      g.fillRect(X(bg[k]) - 1, y + rh * 0.4 - h / 2 - 5, 2.5, h + 10);
      for (const [t, q] of pl) {
        g.fillStyle = C.reg;
        g.beginPath();
        g.arc(X(q[k]), y + rh * 0.4 + h / 2 + 9, 4, 0, 7);
        g.fill();
      }
      write(nf(goals[k]), X(Math.max(v, bg[k])) + 10, y + rh * 0.4 + 5, { b: 1, z: 15 });
      hitsX.push([
        0,
        y,
        W,
        rh,
        {
          id: "z" + k,
          ghost: 1,
          name: n + ": " + nf(goals[k]) + ". Dagens kurs: " + nf(bg[k]) + ". KI-planene: " + pl.map((p) => nf(p[1][k])).join(", "),
        },
      ]);
    });
    write("Strek: dagens kurs.   Prikker: planer laget av KI.", lw, top + rh * 5 + 12, { z: 12.5, soft: 1 });
  }
  /* ---- Lovlab: the words of today beside a draft the reader can change ---- */
  function drawLab() {
    const on = A.views[S.view][1] === "draft";
    $("lab").hidden = !on;
    if (!on) return;
    const r = sel && sel.q ? sel : vis.find((x) => x.kind === 0) || vis[0],
      B2 = $("lab");
    if (!r) {
      B2.replaceChildren(el("p", { class: "soft" }, "Ingen regler i utvalget."));
      return;
    }
    if (B2.dataset.r === r.id && B2.contains(document.activeElement)) return;
    B2.dataset.r = r.id;
    const mine = store.lab?.[r.id],
      start = r.b || r.q,
      box = el("textarea", {
        id: "ut",
        "aria-label": "Ditt utkast",
        oninput: (e) => {
          store.lab ||= {};
          if (e.target.value === start) delete store.lab[r.id];
          else store.lab[r.id] = e.target.value;
          back.hidden = e.target.value === start;
          stat.textContent = "Lagret i denne nettleseren.";
          keep();
          clearTimeout(drawLab.t);
          drawLab.t = setTimeout(() => {
            figures();
          }, 400);
        },
      }),
      back = el(
        "button",
        {
          type: "button",
          class: "btn",
          hidden: mine == null ? "" : null,
          onclick: () => {
            delete store.lab[r.id];
            delete B2.dataset.r;
            keep();
            figures();
            drawLab();
          },
        },
        r.b ? "Tilbake til forslaget fra KI" : "Tilbake til dagens tekst",
      ),
      stat = el("span", { class: "soft", role: "status" });
    box.value = mine ?? start;
    const hit = r.doc
        ? U.find((u) => u.id === "tvillingen")
            .lists(r.doc)
            .find((l) => /Står under/.test(l[0]))?.[1] || []
        : [],
      by = KIND.map((k, i) => [k[0], hit.filter((x) => x.kind === i).length]).filter((x) => x[1]);
    B2.replaceChildren(
      el(
        "div",
        { class: "lh" },
        el("h2", {}, r.name),
        el("span", { class: "soft" }, ["Må endres", "Kan stå som den er", "Rettelse av en feil"][r.kind]),
      ),
      el("p", {}, r.eff),
      el(
        "div",
        { class: "two2" },
        el("section", {}, el("h3", {}, "Slik står det i dag"), el("blockquote", {}, r.full && r.was ? mk(r.full, r.was) : r.q)),
        el(
          "section",
          { class: "aib in" },
          el(
            "div",
            { class: "aih" },
            kib(A.mark[1], A.mark[2]),
            el("h3", {}, r.kind === 1 ? "KI mener den kan stå. Skriv om hvis du er uenig" : "Slik kan det stå"),
          ),
          box,
          el("div", { class: "acts" }, back, stat),
        ),
      ),
      el(
        "div",
        { class: "two2" },
        r.pro || r.con
          ? el(
              "section",
              { class: "aib in" },
              el("div", { class: "aih" }, kib(), el("h3", {}, "For og mot")),
              r.pro ? el("p", {}, el("b", {}, "For: "), r.pro) : null,
              r.con ? el("p", {}, el("b", {}, "Mot: "), r.con) : null,
              r.prot ? el("p", {}, el("b", {}, "Verner: "), r.prot) : null,
            )
          : r.prot
            ? el(
                "section",
                { class: "aib in" },
                el("div", { class: "aih" }, kib(), el("h3", {}, "Hva regelen verner")),
                el("p", {}, r.prot),
              )
            : el("section", {}),
        el(
          "section",
          {},
          el("h3", {}, "Hva kan bli berørt"),
          by.length
            ? el(
                "ul",
                {},
                by.map(([n, c]) =>
                  el(
                    "li",
                    {},
                    nf(c) +
                      " " +
                      { Lov: "lover", Forskrift: "forskrifter", Veiledning: "veiledninger", Tjeneste: "tjenester", Skjema: "skjemaer" }[n] +
                      " bygger på " +
                      r.doc.name,
                  ),
                ),
              )
            : el("p", { class: "soft" }, "Vi har ikke koblet noe til denne regelen."),
          r.links[1] ? el("p", {}, out(r.links[1], "Hele regelen hos kilden")) : null,
        ),
      ),
    );
  }
  const mk = (t, w) => {
    const i = t.indexOf(w);
    return i < 0 ? t : [t.slice(0, i), el("mark", {}, w), t.slice(i + w.length)];
  };
  // At the top of the left side: which part of the surface, or which department.
  function subRail() {
    const n = NAV.find((x) => x[1].includes(partOf(A.id))),
      B2 = $("sub");
    B2.replaceChildren(
      ...(n && (!n[1].some((x) => x.startsWith("alt-")) || n[1].length > 2 || A.alt) && n[1].length > 1
        ? [
            el(
              "div",
              { class: "seg", role: "group", "aria-label": n[0] },
              n[1]
                .filter((x) => !x.startsWith("alt-") || x === A.id)
                .map((id) =>
                  el(
                    "button",
                    {
                      type: "button",
                      "aria-pressed": A.id === id,
                      "aria-label": PART[id],
                      title: PART[id],
                      onclick: () => {
                        location.hash = id;
                      },
                    },
                    ico(PARTI[id][1], 20),
                    el("span", {}, PARTI[id][0]),
                  ),
                ),
            ),
          ]
        : []),
    );
    B2.hidden = !B2.children.length;
  }
  function deptCard() {
    const d = A.dept,
      m = d.m;
    return [
      el("h2", {}, m.n),
      ...deptRoles(m),
      m.a.length ? el("h3", {}, "Dette har Riksrevisjonen pekt på") : null,
      m.a.length
        ? el(
            "ul",
            {},
            m.a.slice(0, 5).map((a) => el("li", {}, out(a[1], a[0]))),
          )
        : null,
      el("h3", {}, "Hva pengene går til"),
      el(
        "ul",
        {},
        m.g
          .sort((a, b) => b[2] - a[2])
          .filter((x) => x[2])
          .map((x) =>
            el(
              "li",
              {},
              el(
                "span",
                { class: "soft" },
                {
                  operations: "Drift",
                  investment: "Investering",
                  transfers_within_state: "Overført i staten",
                  transfers_to_kommuner: "Til kommuner",
                  transfers_to_others: "Til folk, bedrifter og andre",
                }[x[0]] + ": ",
              ),
              bn2(x[2]) + " (" + sg(growth(x[1], x[2])) + " %)",
            ),
          ),
      ),
      ...(m.ap.loans_and_capital.now || m.ap.oil_fund.now
        ? [
            el(
              "p",
              { class: "soft" },
              "Lån og kapital" + (m.ap.oil_fund.now ? " og det som settes i oljefondet," : "") + " er ikke med i summene.",
            ),
          ]
        : []),
    ].filter(Boolean);
  }

  /* ---- The kommune's own table: one row for each figure, service, rule, regulation of its own and look ahead. What is ticked is drawn, what is pressed opens at the side. ---- */
  const MK = ["Tall", "Tjeneste", "Egen forskrift", "Lov og forskrift", "Utsikt", "Sted", "Nabolag"],
    MKC = ["form", "svc", "reg", "law", "guide", "skole", "hydro"],
    MKP = ["Tall", "Tjenester", "Egne regler", "Regler", "Utsikter", "Steder", "Nabolag"],
    MKT = [
      "Tall om kommunen fra SSB",
      "Kommunale tjenester",
      "Forskriftene kommunen har laget selv",
      "Lover og forskrifter kommunen må følge",
      "Tall om det som kommer, fra andre kilder, og lovforslag som kan angå kommuner",
      "Skoler og barnehager",
      "Bydeler og grunnkretser",
    ],
    MSET = {
      "": ["Slags", "Tema", "Hos kommunen", "Midten", "Skiller seg ut", "Endres neste gang", "KI spør"],
      0: ["Tema", "Hos kommunen", "Midten", "Landet", "Avvik fra midten", "Skiller seg ut", "Siden 2021", "KI spør"],
      1: ["Tema", "Hos kommunen", "Regler", "Viktigste lov", "Endres neste gang", "Klage til", "Tilsyn", "Hvem er den for"],
      2: ["Tema", "Kunngjort", "Bygger på"],
      3: ["Tema", "Hos kommunen", "Egne forskrifter", "Tjenester bak", "Mulige plikter", "Endres neste gang", "Sist endret", "Departement"],
      4: ["Tema", "Hos kommunen", "Landet", "Gjelder", "Utgiver"],
      5: ["Hva slags", "Antall", "Eier"],
      6: ["Hva slags", "Innbyggere", "80 år og eldre", "0–5 år", "6–15 år"],
    },
    MSORT = {
      "": ["Skiller seg ut", 1],
      0: ["Skiller seg ut", 1],
      1: ["Endres neste gang", 0],
      2: ["Kunngjort", 1],
      3: ["Egne forskrifter", 1],
      4: ["Tema", 0],
      5: ["Antall", 1],
      6: ["80 år og eldre", 1],
    };
  const inShape = (id, x, y) => {
      const s = MAP?.s[id];
      if (!s || x < s.b[0] || x > s.b[2] || y < s.b[1] || y > s.b[3]) return false;
      g.save();
      g.setTransform(1, 0, 0, 1, 0, 0);
      const q = g.isPointInPath(s.p, x, y, "evenodd");
      g.restore();
      return q;
    },
    grpOf = (c) => KS.rows.filter((r) => r.level === "k" && ORG.kg[r.code] === ORG.kg[c]).sort((a, b) => b.people - a.people);
  async function buildMin(c) {
    const M = await getKm(c);
    if (!KLINK)
      try {
        KLINK = await getF("kom-lenker.json");
      } catch {
        KLINK = {};
      }
    let L = [];
    try {
      L = (await getF("lok-" + c.slice(0, 2) + ".json"))[c] || [];
    } catch {}
    const i0 = komAt(c),
      nm = komName(c),
      T2 = KMD.t.map((_, k) => topic(k, c)),
      V = surf("tjenester"),
      TW = surf("tvillingen"),
      R = [],
      byA = new Map(),
      byD = new Map(),
      add2 = (m, k, v) => {
        const a = m.get(k) || m.set(k, []).get(k);
        if (!a.includes(v)) a.push(v);
      };
    KMD.t.forEach((T, k) => {
      T.area.forEach((a) => add2(byA, a, T.n));
      T2[k].rules.forEach((d) => add2(byD, d, T.n));
    });
    const row = (id, kind, name, o) =>
        R.push({
          id,
          kind,
          name,
          color: MKC[kind],
          hits: [],
          changed: null,
          size: 1,
          people: 62000,
          dep: -1,
          still: 1,
          links: [null, null],
          temas: ["Annet"],
          ...o,
        }),
      nxt = (L2) => {
        const d = L2.flatMap((x) => comeBy().get(x) || []);
        return d.length ? Math.min(...d) : null;
      };
    KMD.t.forEach((T, k) =>
      T.f.forEach((id) => {
        const f = fdef(id),
          q = M.f[id],
          v = f5(M, id),
          s = KMD.f[id].s[M.z],
          w = q?.[2] || [],
          a = q?.[0] >= 3 ? KMD.f[id].h : q?.[0] >= 0 && q[0] <= 1 ? KMD.f[id].l : null;
        row("a-t-" + id, 0, f[1], {
          temas: [T.n],
          k,
          fid: id,
          val: v,
          mid: s ? s[2] : null,
          land: KMD.f[id].c,
          dev: v != null && s && s[2] ? ((v - s[2]) / Math.abs(s[2])) * 100 : null,
          far: v != null && s && !q[3] ? Math.abs(v - s[2]) / (s[3] - s[1] || Math.abs(s[2]) || 1) : null,
          pl: q?.[0] ?? -1,
          d21: w[0] && w[4] != null ? (w[4] / w[0] - 1) * 100 : null,
          ask: a ? a[0][0] : null,
          here: fval(id, v),
          links: [null, KMD.f[id].u.replace("{code}", c)],
          spec: { t: "tall", id, c, k },
        });
      }),
    );
    const at = new Map(KOM.stid.map((s, j) => [s, j])),
      pg = new Set(KOM.page[i0]),
      fm = new Set(KOM.form[i0]),
      none = !pg.size && !fm.size;
    V.rows.forEach((r, j) => {
      if (r.kind !== 0 && r.kind !== 2) return;
      const n = at.get(DATA.services[j][4]),
        u = n != null ? KLINK[c]?.[n] : null;
      row("a-s-" + DATA.services[j][4], 1, r.name, {
        temas: byA.get(r.area) || [r.area],
        svc: r,
        here: n != null && pg.has(n) ? "Har nettside" : n != null && fm.has(n) ? "Har skjema" : none ? "Ikke lest" : "Ikke funnet",
        next: nxt(r.base),
        chg: r.changed,
        links: [null, u || r.links[1]],
        spec: { t: "svc", k: j },
        dep: r.dep,
      });
    });
    L.forEach((l, j) => {
      const ds = l[3].map((b) => docOf(b[0])).filter((d) => d != null),
        tm = [...new Set(ds.flatMap((d) => byD.get(d) || []))];
      row("a-l-" + l[2], 2, l[0].replace(new RegExp(", " + nm + " kommune.*$"), ""), {
        temas: tm.length ? tm : ["Annet"],
        day: num(l[1]),
        on: [...new Set(l[3].map((b) => b[2]))].join(", ") || "–",
        here: dn(l[1]),
        next: nxt(ds),
        links: [null, "https://lovdata.no/dokument/" + l[2]],
        spec: { t: "lok", l, c },
      });
    });
    const own = new Map(KOM.law[i0]);
    DATA.docs.forEach((d, j) => {
      if (d[1] > 1 || (!relv(j) && !own.has(j))) return;
      const r = TW.rows[j],
        n = own.get(j) || 0;
      row("a-r-" + d[4] + d[1], 3, r.name, {
        temas: byD.get(j) || ["Annet"],
        doc2: r,
        di: j,
        own: n || null,
        here: n ? nf(n) + (n === 1 ? " egen forskrift" : " egne forskrifter") : "Gjelder alle",
        next: nxt([j]),
        chg: r.changed,
        links: r.links,
        dep: r.dep,
        spec: specOf(r),
      });
    });
    M.o.forEach((o) => {
      const d = KMD.o[o[0]];
      row("a-u-" + o[0], 4, d[0], {
        temas: [KMD.t[d[2]].n],
        o,
        here: oval(o, d),
        val: typeof o[1] === "number" ? o[1] : null,
        land: typeof o[3] === "number" ? o[3] : null,
        per: o[2] || "–",
        by: d[5] || "–",
        links: [null, o[4] || d[4]],
        spec: { t: "uts", id: o[0], c, o },
      });
    });
    for (const b of surf("lovendringer").rows)
      if (b.bill?.kom) {
        const t = billN(b.name),
          tm = [
            ...new Set([
              ...b.base.flatMap((d) => byD.get(d) || []),
              ...KMD.t.filter((T) => t.toLowerCase().includes(T.n.toLowerCase())).map((T) => T.n),
            ]),
          ];
        row("a-f-" + b.id, 4, t, {
          temas: tm.length ? tm : ["Annet"],
          bill: b.bill,
          here: "Lovforslag, " + (BSTEP[b.bill.st] || b.bill.st).toLowerCase(),
          per: b.due != null ? (BEV[b.bill.next[0]] || "Neste steg") + " " + say(b.due) : "Ingen dato satt",
          by: "Stortinget",
          links: b.links,
          spec: b.spec,
        });
      }
    const ff = c.slice(0, 2),
      gl = async (f) => {
        try {
          return await getF(f);
        } catch {
          return [];
        }
      },
      [SK, BH] = await Promise.all([gl("lag-skole.json"), gl("lag-bhg.json"), kretsOf(ff)]);
    for (const [k, Q, tm, w] of [
      ["skole", SK, "Skole og SFO", "elever"],
      ["bhg", BH, "Barnehage", "barn"],
    ])
      Q.forEach((q, j) => {
        if (q[3] !== c) return;
        row("a-p-" + k + q[1] + "-" + q[2] + (q[0] === "Familiebarnehage" ? j : ""), 5, q[0], {
          temas: [tm],
          pt: [k, q[1], q[2]],
          amt: q[4],
          own2: q[7] || "–",
          typ: k === "skole" ? (q[8] ? "Videregående skole" : "Grunnskole") : q[6],
          here: q[4] != null ? nf(q[4]) + " " + w : "–",
          links: [null, "https://www.geonorge.no/"],
          spec: { t: "sted", k, q },
        });
      });
    for (const b of DATA.kom.bydel)
      if (b[0].startsWith(c)) {
        const v = (k) => {
          const o = DATA.kom.m[k]?.[b[0]];
          return o ? o[Object.keys(o).sort().pop()] : null;
        };
        row("a-b-" + b[0], 6, b[1], {
          temas: ["Befolkning og levekår"],
          byd: b[0],
          typ: "Bydel",
          amt: b[3],
          sh: [v("b-small"), v("b-school"), v("b-old")],
          here: nf(b[3]) + " innbyggere",
          links: [null, "https://www.ssb.no/statbank/table/10826"],
          spec: { t: "byd", code: b[0] },
        });
      }
    if (Array.isArray(KRF[ff]))
      for (const o of KRF[ff])
        if (o.c === c) {
          const q = o.q,
            z = q[2],
            s = (i) => (z && z[0] >= 30 ? (z[i] / z[0]) * 100 : null);
          row("a-k-" + q[1], 6, q[0], {
            temas: ["Befolkning og levekår"],
            krets: q[1],
            typ: "Grunnkrets",
            amt: z ? z[0] : null,
            sh: [s(1), s(2), s(4)],
            here: z ? nf(z[0]) + " innbyggere" : "–",
            links: [null, SSBG[1]],
            spec: { t: "kret", o },
          });
        }
    for (const x of R) if ((x.kind === 3 || x.kind === 1) && x.next != null && x.next <= TODAY + 369) x.hits = [x.next];
    const G = "Kommunen",
      n2 = (h, v, f, o = {}) => ({
        h,
        g: G,
        n: 1,
        t: "num",
        sv: 1,
        v,
        f: (r) => {
          const x = v(r);
          return x == null ? "–" : f ? f(x, r) : nf(x);
        },
        ...o,
      }),
      dy = (h, v, o = {}) => ({ h, g: G, t: "day", sv: 1, wd: 140, v, f: (r) => (v(r) == null ? "–" : say(v(r))), ...o }),
      fv = (x, r) => (r.fid ? fval(r.fid, x) : nf(x, 1)),
      pc = (x) => (x >= 0 ? "+" : "−") + nf(Math.abs(x), 0) + " %",
      off = { off: 1 };
    const cols = [
        { h: "Slags", g: G, role: "kind", v: (r) => MK[r.kind] },
        { h: "Tema", g: G, multi: 1, wd: 190, vs: (r) => r.temas, v: (r) => r.temas.join(", ") },
        {
          h: "Hos kommunen",
          g: G,
          t: "text",
          sv: 1,
          wd: 170,
          tip: "Tallet kommunen har, eller hva vi har funnet hos den.",
          v: (r) => r.here,
        },
        n2("Verdi", (r) => r.val ?? null, fv, { ...off, tip: "Tallet, så du kan sortere og filtrere på det." }),
        n2("Midten", (r) => r.mid ?? null, fv, { wd: 120, tip: "Den kommunen som ligger i midten av kommuner på samme størrelse." }),
        n2("Landet", (r) => r.land ?? null, fv, { ...off, wd: 120 }),
        n2("Avvik fra midten", (r) => r.dev ?? null, pc, { ...off, wd: 120 }),
        n2(
          "Skiller seg ut",
          (r) => r.far ?? null,
          (x, r) => (r.pl < 0 ? "–" : ["Blant de laveste", "Lavere", "Omtrent likt", "Høyere", "Blant de høyeste"][r.pl]),
          { wd: 160, tip: "Hvor langt tallet ligger fra midten av kommuner på samme størrelse. Et avvik er ikke en feil." },
        ),
        n2("Siden 2021", (r) => r.d21 ?? null, pc, { ...off, wd: 115 }),
        dy("Endres neste gang", (r) => r.next ?? null, {
          tip: "Den første vedtatte endringen i regelen, eller i en av reglene tjenesten bygger på.",
        }),
        dy("Sist endret", (r) => r.chg ?? null, off),
        dy("Kunngjort", (r) => r.day ?? null, off),
        { h: "Bygger på", g: G, off: 1, t: "text", sv: 1, wd: 260, v: (r) => r.on || "–" },
        n2("Egne forskrifter", (r) => r.own ?? null, 0, { ...off, wd: 120 }),
        n2("Tjenester bak", (r) => (r.di != null ? (WIX?.by.get(r.di) || []).length || null : null), 0, {
          ...off,
          wd: 120,
          tip: "Hvor mange tjenester som bygger på regelen.",
        }),
        n2("Mulige plikter", (r) => (r.di != null ? KOM.duty[r.di] || null : null), 0, {
          ...off,
          wd: 120,
          tip: "Mulige plikter for kommuner som et program har funnet. Ikke kontrollert.",
        }),
        {
          h: "KI spør",
          g: G,
          t: "text",
          sv: 1,
          wd: 300,
          tip: "Forslag fra KI til et spørsmål når tallet er høyt eller lavt. Ikke kontrollert.",
          v: (r) => r.ask || "–",
        },
        { h: "Gjelder", g: G, off: 1, t: "cat", sv: 1, v: (r) => r.per || "–" },
        { h: "Utgiver", g: G, off: 1, t: "cat", sv: 1, wd: 220, v: (r) => r.by || "–" },
      ],
      has = (h) => cols.some((q) => q.h === h);
    cols.push(
      { h: "Hva slags", g: G, off: 1, t: "cat", sv: 1, wd: 170, v: (r) => r.typ || "–" },
      n2("Antall", (r) => (r.kind === 5 ? (r.amt ?? null) : null), 0, {
        ...off,
        wd: 115,
        tip: "Elever på skolen eller barn i barnehagen.",
      }),
      { h: "Eier", g: G, off: 1, t: "cat", sv: 1, v: (r) => r.own2 || "–" },
      n2("Innbyggere", (r) => (r.kind === 6 ? (r.amt ?? null) : null), 0, { ...off, wd: 125 }),
      n2(
        "80 år og eldre",
        (r) => r.sh?.[2] ?? null,
        (x) => nf(x, 1) + " %",
        { ...off, wd: 130 },
      ),
      n2(
        "0–5 år",
        (r) => r.sh?.[0] ?? null,
        (x) => nf(x, 1) + " %",
        { ...off, wd: 110 },
      ),
      n2(
        "6–15 år",
        (r) => r.sh?.[1] ?? null,
        (x) => nf(x, 1) + " %",
        { ...off, wd: 110 },
      ),
    );
    const via = (s, key, skip) =>
      s.cols.forEach((q) => {
        if (has(q.h) || q.role || q === SOURCE || skip.includes(q.h) || q.mo) return;
        cols.push({
          ...q,
          off: 1,
          star: 0,
          mo: undefined,
          typed: undefined,
          t: undefined,
          sv: undefined,
          n: q.n,
          vs: q.vs ? (r) => (r[key] ? q.vs(r[key]) : ["–"]) : undefined,
          v: (r) => (r[key] ? q.v(r[key]) : q.n ? null : "–"),
          f: q.f ? (r) => (r[key] ? q.f(r[key]) : "–") : undefined,
          l: q.l ? (r) => (r[key] ? q.l(r[key]) : null) : undefined,
        });
      });
    via(V, "svc", [PCOL, OCOL, "Område", "Kilde", "Regler sist endret"]);
    via(TW, "doc2", [PCOL, OCOL, "Kilde", "Type"]);
    cols.push({ h: "Departement", g: "Hvem og hvor", off: 1, t: "cat", sv: 1, wd: 220, v: (r) => (r.dep >= 0 ? depName(r.dep) : "–") });
    cols.push({ h: "Kilde", off: 1, sv: 1, t: "text", v: (r) => (r.links[1] ? srcName(r.links[1]) : "–"), l: (r) => r.links[1] });
    const g = new Set(grpOf(c).map((r) => r.code)),
      seen = new Set();
    KS.rows
      .filter((r) => r.level === "k" && r.code !== c)
      .sort((a, b) => g.has(b.code) - g.has(a.code) || a.name.localeCompare(b.name, "nb"))
      .forEach((r) => {
        const j = komAt(r.code),
          h = seen.has(r.name) || has(r.name) ? r.name + " (" + r.fylke + ")" : r.name;
        seen.add(r.name);
        cols.push(
          n2(h, (q) => (q.fid ? (KOM.v[KOM.fig.findIndex((f) => f[0] === q.fid)]?.[j] ?? null) : null), fv, {
            g: "Sammenlign med",
            off: 1,
            star: g.has(r.code) ? 1 : 0,
            wd: 125,
            kom: r.code,
          }),
        );
      });
    cols.forEach((q) => {
      q.star = q.star || (q.g === G ? 1 : 0);
    });
    const def = new Set(MSET[""]);
    cols.forEach((q) => (q.off = def.has(q.h) ? 0 : 1));
    return {
      notime: 1,
      from: TODAY,
      to: TODAY + 369,
      min: TODAY,
      max: TODAY + 369,
      id: "min",
      geo: [
        ...(DATA.kom.bydel.some((b) => b[0].startsWith(c)) ? ["b-old", "b-small", "b-school", "b-people", "b-kr0", "b-kr1", "b-kr2"] : []),
        "old",
        "people",
        ...KOM.fig.map((f) => "fig-" + f[0]),
      ],
      over: ["kold", "skole"],
      val: (r) => (r.kind === 0 && r.far != null ? clamp((r.val < r.mid ? -1 : 1) * r.far, -4, 4) : null),
      fmt: (v) => (v < -1.5 ? "Mye lavere" : v < -0.5 ? "Lavere" : v <= 0.5 ? "Som de andre" : v <= 1.5 ? "Høyere" : "Mye høyere"),
      mid: () => 0,
      yr: () => "2025",
      name: "Min kommune",
      title: nm,
      about: "",
      src: "SSB, Lovdata, Norsk Lovtidend, Folkehelseinstituttet, DSB og Norsk klimaservicesenter. KI og et program har koblet tjenester, temaer og regler. Ikke kontrollert.",
      rows: R,
      kinds: MK.map((k, i) => [k, MKC[i]]),
      kindLabel: "Slags",
      noDep: 1,
      cols,
      sort: cols.findIndex((q) => q.h === "Skiller seg ut"),
      kpis: () => deskKpis(),
      views: [
        ["Kart", "map", ""],
        ["Arbeidsflate", "desk", ""],
        ["Avvik", "swarm", "Hver prikk er et tall. Til venstre er kommunen lavere enn andre på samme størrelse, til høyre høyere."],
        ["Temaer", "groups", "Hver prikk er en rad i tabellen, samlet etter tema."],
        ["Fordeling", "bars", "Hvor mange rader hvert tema har."],
        ["Flater", "tree", ""],
        ["Kalender", "calendar", "Hver § er en regel eller tjeneste som endres det neste året."],
        ["Hvem gjør hva", "who", ""],
        [
          "Stabel",
          "stack",
          "Hver strek er en lov. Jo bredere, jo mer tekst. Hvert felt er en paragraf. Lyse er endret, grønne er nye. Gult viser til EU-regler.",
        ],
        ["Tusen mennesker", "rooms", "", "folk"],
        ["Fra behov til lov", "weave", "", "folk"],
        ["Landskapet", "land", "", "folk"],
        ["Regnestykket", "calc", "", "folk"],
        ["Hver voksen", "cross", "", "folk"],
      ],
      group: (r) => r.temas[0],
      facts: (r) => [
        ["Tema", r.temas.join(", ")],
        ["Hos kommunen", r.here],
      ],
      lists: () => [],
      aspNote: {
        "Sammenlign med": "Kommunene som ligner mest på " + nm + " står først. Søk for å finne en annen. Tallene er SSBs siste år.",
      },
      actions: [
        {
          id: "ut",
          name: (L2) => nf(L2.length) + " tall er blant de høyeste eller laveste",
          rows: (r) => r.pl === 0 || r.pl === 4,
          fact: (L2) => nf(L2.length) + " tall ligger blant de høyeste eller laveste av kommuner på samme størrelse.",
          read: "Et avvik er ikke en feil. Det kan være et valg dere har tatt.",
          ask: "Spør om dere vet hvorfor, og om det er slik dere vil ha det.",
        },
        {
          id: "jan",
          name: (L2) => nf(L2.length) + " regler endres innen 1. februar",
          rows: (r) => r.kind === 3 && r.next != null && r.next <= num("2027-01-31"),
          fact: (L2) => nf(L2.length) + " lover og forskrifter bak kommunens tjenester har vedtatte endringer.",
          read: "Nettsider, skjemaer og vedtaksmaler kan bli utdaterte.",
          ask: "Fordel dem på dem som har ansvaret, og sjekk egne forskrifter først.",
        },
        {
          id: "mangler",
          name: (L2) => nf(L2.length) + " tjenester er ikke funnet på nett",
          rows: (r) => r.kind === 1 && r.here === "Ikke funnet",
          fact: (L2) => "Vi har ikke funnet nettside eller skjema for " + nf(L2.length) + " tjenester.",
          read: "De kan finnes likevel. Da er de kanskje vanskelige å finne for innbyggerne også.",
          ask: "Gå gjennom listen og sjekk dem dere tilbyr.",
        },
      ],
    };
  }
  /* The surface comes and goes with the lock, beside the one with all kommuner */
  Object.assign(PARTI, { min: ["Min kommune", "home"], kommune: ["Sammenlign", "place"] });
  let minAt = "";
  async function putMin(c) {
    const n = NAV.find((n) => n[0] === "Kommune")[1];
    if (!c) {
      n.splice(0, n.length, "kommune");
      const i = U.findIndex((u) => u.id === "min");
      if (i >= 0) U.splice(i, 1);
      minAt = "";
      return;
    }
    if (minAt === c) return;
    const s = await buildMin(c),
      i = U.findIndex((u) => u.id === "min");
    if (i >= 0) U[i] = s;
    else U.push(s);
    minAt = c;
    n.splice(0, n.length, "min", "kommune");
  }
  async function goMin(c, stay) {
    if (!c && A.id === "min") {
      await putMin("");
      delete store.last?.Kommune;
      location.hash = "kommune";
      return;
    }
    try {
      await putMin(c);
      minName();
    } catch (e) {
      console.error(e);
      return toast("Tallene for kommunen kom ikke fram. Prøv igjen.");
    }
    if (stay) return A.id === "kommune" && subRail();
    if (!c) return open(A.id);
    (store.last ||= {}).Kommune = "min";
    if (A.id === "min") {
      const k = [...checked];
      open("min");
      checked = new Set(k.filter((x) => A.rows.some((r) => r.id === x)));
      narrow();
    } else location.hash = "min";
  }
  const kindSet = (k) => {
    const L = k === "" ? MK.map((_, i) => i) : [].concat(k).sort((a, b) => a - b),
      all = L.length === MK.length;
    S.kinds = new Set(L);
    let H = all ? MSET[""] : L.length === 1 ? MSET[L[0]] : ["Slags", ...new Set(L.flatMap((i) => MSET[i]))];
    if (A.codes) H = H[0] === "Slags" ? ["Slags", "Kommune", ...H.slice(1)] : ["Kommune", ...H];
    const I = H.map((h) => A.cols.findIndex((c) => c.h === h)).filter((i) => i >= 0),
      keepC = A.cols.map((c, i) => i).filter((i) => S.cols.has(i) && A.cols[i].kom);
    S.cols = new Set([...I, ...keepC]);
    S.ord = [...I, ...keepC];
    const [h, d] = all
      ? MSORT[""]
      : L.length === 1
        ? MSORT[L[0]]
        : L.includes(0)
          ? MSORT[0]
          : L.some((i) => i < 4)
            ? ["Endres neste gang", 0]
            : ["Slags", 0];
    S.sort = A.cols.findIndex((c) => c.h === h);
    S.desc = !!d;
    shown = 60;
    $("rows").scrollTop = $("rows").scrollLeft = 0;
    apply();
    aspBar();
    keep();
  };
  /* Press one to see only that kind, press more to add them, press again to take one away */
  function minChips(b) {
    b.className = "mk";
    const N = MK.map(() => 0);
    for (const r of A.rows) if (through(r, { role: "kind" })) N[r.kind]++;
    const all = S.kinds.size === MK.length,
      on = (i) => !all && S.kinds.has(i),
      tog = (i) => {
        if (all) return kindSet(i);
        const L = [...S.kinds];
        const Q = on(i) ? L.filter((x) => x !== i) : [...L, i];
        kindSet(!Q.length || Q.length === MK.length ? "" : Q);
      };
    b.replaceChildren(
      ...[
        A.codes
          ? el(
              "button",
              {
                type: "button",
                class: "chip",
                "aria-pressed": "false",
                style: "--c:var(--accent)",
                onclick: () => {
                  location.hash = "kommune";
                },
              },
              "Kommuner ",
              el("small", {}, nf(A.codes.length)),
            )
          : null,
        el("button", { type: "button", class: "chip", "aria-pressed": all, style: "--c:var(--accent)", onclick: () => kindSet("") }, "Alt"),
        ...MKP.map((w, i) =>
          el(
            "button",
            {
              type: "button",
              class: "chip",
              "aria-pressed": on(i),
              style: "--c:var(--" + MKC[i] + ")",
              title: MKT[i],
              onclick: () => tog(i),
            },
            w + " ",
            el("small", {}, nf(N[i])),
          ),
        ),
      ].filter(Boolean),
    );
  }
  /* ---- The picture shows what is ticked. With nothing ticked it follows the filters, and with no filter it is the overview. ---- */
  const minFilt = () => fltOn().length || !!S.q || S.focus.size || S.kinds.size < MK.length || Object.keys(S.cf || {}).length,
    MODE = [
      ["kort", "Kort"],
      ["tid", "Over tid"],
      ["andre", "Andre kommuner"],
    ];
  function cards(B, M, c) {
    const pick = checked.size > 0;
    if (!pick && !minFilt()) return false;
    const pos2 = new Map(vis.map((r, i) => [r.id, i])),
      L = pick ? A.rows.filter((r) => checked.has(r.id)).sort((a, b) => (pos2.get(a.id) ?? 1e6) - (pos2.get(b.id) ?? 1e6)) : vis,
      mode = store.desk || "kort",
      use = mode === "kort" ? L : L.filter((r) => r.kind === 0 && r.val != null),
      show = use.slice(0, pick ? 60 : 12),
      kc = shownCols()
        .map((i) => A.cols[i])
        .filter((q) => q.kom),
      key = [c, mode, pick, L.length, show.map((r) => r.id).join(), kc.map((q) => q.kom).join()].join("|");
    if (deskKey === key) return true;
    const same = deskKey.split("|").slice(0, 3).join() === [c, mode, pick].join();
    const y = same ? B.scrollTop : 0;
    deskKey = key;
    B.replaceChildren(
      el(
        "header",
        { class: "dkh" },
        el("h2", {}, komName(c)),
        el(
          "p",
          { class: "soft" },
          pick
            ? "Bildet viser " +
                nf(show.length) +
                " du har krysset av i tabellen." +
                (use.length < L.length ? " " + nf(L.length - use.length) + " har ikke tall og er utelatt her." : "")
            : "Bildet viser de " + nf(show.length) + " øverste i tabellen. Kryss av for å velge selv.",
        ),
      ),
      el(
        "div",
        { class: "dkm" },
        el(
          "div",
          { class: "seg3", role: "group", "aria-label": "Hvordan det vises" },
          MODE.map(([k, w]) =>
            el(
              "button",
              {
                type: "button",
                "aria-pressed": mode === k,
                onclick: () => {
                  store.desk = k;
                  deskKey = "";
                  deskDraw();
                  keep();
                },
              },
              w,
            ),
          ),
        ),
        el(
          "button",
          {
            type: "button",
            class: "lnk2",
            onclick: () => {
              checked.clear();
              clearAll();
              kindSet("");
            },
          },
          "Tilbake til oversikten",
        ),
      ),
      show.length
        ? el(
            "div",
            { class: "dkg " + mode },
            show.map((r) => card(r, M, c, mode, kc, pick)),
          )
        : el("p", { class: "soft" }, "Ingen av radene har tall å vise her. Velg «Kort», eller kryss av for noen tall."),
    );
    B.scrollTop = y;
    return true;
  }
  function card(r, M, c, mode, kc, pick) {
    const big = el(
        "button",
        { type: "button", class: "cdh", onclick: () => choose(r) },
        el("span", { class: "soft" }, el("i", { class: "dt", style: "--c:var(--" + MKC[r.kind] + ")" }), MK[r.kind] + " · " + r.temas[0]),
        el("b", {}, r.name),
      ),
      x = pick
        ? el(
            "button",
            {
              type: "button",
              class: "cdx",
              "aria-label": "Ta " + r.name + " ut av bildet",
              onclick: () => {
                checked.delete(r.id);
                table();
                count();
                keep();
                deskDraw();
              },
            },
            ico("x", 14),
          )
        : null,
      out2 = [];
    if (r.kind === 0) {
      out2.push(el("p", { class: "big" }, r.here));
      if (mode === "kort") {
        const s = strip(M, r.fid);
        if (s)
          out2.push(
            s,
            el(
              "p",
              { class: "soft" },
              (r.pl >= 0 ? up1(PLW[r.pl]) + ". " : "") + (r.mid != null ? "Midten er " + fval(r.fid, r.mid) + "." : ""),
            ),
          );
        if (r.ask)
          out2.push(
            el("div", { class: "kq" }, kib("Forslag fra KI til spørsmål. Ikke kontrollert.", KMD.t[r.k].mark), el("span", {}, r.ask)),
          );
      } else if (mode === "tid") out2.push(lineBig(M, r.fid));
      else out2.push(others(r, c, kc));
    } else if (r.kind === 1)
      out2.push(
        el("p", { class: "mid2" }, r.here),
        el(
          "p",
          { class: "soft" },
          "Bygger på " +
            nf(r.svc.base.length) +
            (r.svc.base.length === 1 ? " regel" : " regler") +
            (r.next != null ? ". Neste endring " + say(r.next) : "") +
            ".",
        ),
        r.links[1] ? out(r.links[1], r.here.startsWith("Har") ? "Åpne hos kommunen" : "Kilden") : null,
      );
    else if (r.kind === 2)
      out2.push(
        el("p", { class: "mid2" }, "Kunngjort " + r.here),
        el("p", { class: "soft" }, "Bygger på " + r.on + (r.next != null ? ". Regelen bak endres " + say(r.next) : "") + "."),
        out(r.links[1], "Les hos Lovdata"),
      );
    else if (r.kind === 3)
      out2.push(
        el("p", { class: "mid2" }, r.here),
        el(
          "p",
          { class: "soft" },
          [
            r.next != null ? "Endres " + say(r.next) : null,
            r.chg != null ? "Sist endret " + say(r.chg) : null,
            KOM.duty[r.di] ? nf(KOM.duty[r.di]) + (KOM.duty[r.di] === 1 ? " mulig plikt" : " mulige plikter") : null,
          ]
            .filter(Boolean)
            .join(". ") + ".",
        ),
      );
    else if (r.kind >= 5)
      out2.push(
        el("p", { class: "mid2" }, r.here),
        el(
          "p",
          { class: "soft" },
          [r.typ, r.own2, r.sh?.[2] != null ? "80 år og eldre: " + nf(r.sh[2], 1) + " %" : null].filter((x) => x && x !== "–").join(". "),
        ),
      );
    else
      out2.push(
        el("p", { class: "big" }, r.here),
        el(
          "p",
          { class: "soft" },
          [r.per !== "–" ? r.per : null, r.land != null ? "Landet: " + nf(r.land, 1) : null].filter(Boolean).join(". "),
        ),
      );
    return el(
      "section",
      {
        class: "dkc cd" + (sel === r ? " on" : ""),
        "data-r": r.id,
        onclick: (e) => {
          if (!e.target.closest("a,button")) choose(r);
        },
      },
      big,
      x,
      ...out2.filter(Boolean),
    );
  }
  function lineBig(M, id) {
    const a = M.f[id]?.[2] || [],
      b = KMD.f[id].cy,
      all = [...a, ...b].filter((v) => v != null);
    if (a.filter((v) => v != null).length < 2) return el("p", { class: "soft" }, "Bare ett år i dataene.");
    const lo = Math.min(...all),
      hi = Math.max(...all),
      X = (j) => 26 + j * 62,
      Y = (v) => 104 - ((v - lo) / (hi - lo || 1)) * 82,
      ns = "http://www.w3.org/2000/svg",
      g = document.createElementNS(ns, "svg"),
      ad = (t, o, c2, w) => {
        const e = document.createElementNS(ns, t);
        for (const k in o) e.setAttribute(k, o[k]);
        if (c2) e.setAttribute("class", c2);
        if (w != null) e.textContent = w;
        g.append(e);
      };
    g.setAttribute("viewBox", "0 0 300 134");
    g.setAttribute("class", "lnb");
    g.setAttribute("role", "img");
    g.setAttribute(
      "aria-label",
      "2021 til 2025: " + a.map((v) => fval(id, v)).join(", ") + ". Landet: " + b.map((v) => fval(id, v)).join(", "),
    );
    for (const [L, c2] of [
      [b, "p2"],
      [a, "p1"],
    ])
      ad(
        "polyline",
        {
          points: L.map((v, j) => (v == null ? null : X(j) + "," + Y(v)))
            .filter(Boolean)
            .join(" "),
        },
        c2,
      );
    a.forEach((v, j) => {
      if (v == null) return;
      ad("circle", { cx: X(j), cy: Y(v), r: 3.5 }, "pd");
      if (j === 0 || j === 4 || a.slice(j + 1).every((z) => z == null))
        ad("text", { x: X(j), y: Y(v) - 9, "text-anchor": j === 0 ? "start" : "middle" }, "tv", fval(id, v));
    });
    [2021, 2022, 2023, 2024, 2025].forEach((y, j) => ad("text", { x: X(j), y: 128, "text-anchor": "middle" }, "ty", y));
    return el("div", {}, g, el("p", { class: "soft" }, "Stiplet er landet."));
  }
  function others(r, c, kc) {
    const k = KOM.fig.findIndex((f) => f[0] === r.fid),
      C2 = [...new Set([c, ...kc.map((q) => q.kom), ...grpOf(c).map((q) => q.code)])].slice(0, Math.max(12, kc.length + 1)),
      L = C2.map((z) => [z, KOM.v[k][komAt(z)]])
        .filter((z) => z[1] != null)
        .sort((a, b) => b[1] - a[1]),
      mx = Math.max(...L.map((z) => Math.abs(z[1])), 1e-9);
    return el(
      "ul",
      { class: "brs" },
      L.map(([z, v]) =>
        el(
          "li",
          { class: z === c ? "me" : "" },
          el("span", {}, komName(z)),
          el("i", { style: "width:" + Math.max(1, (Math.abs(v) / mx) * 100) + "%" + (v < 0 ? ";opacity:.45" : "") }),
          el("b", {}, fval(r.fid, v)),
        ),
      ),
    );
  }
  $("rows").addEventListener("change", (e) => {
    if (A?.id === "min" && e.target.matches("td.cb input,#call"))
      setTimeout(() => {
        deskDraw();
        mapBar();
        wake();
      }, 0);
  });
  /* ---- Details at the side: the same content as the big window, one part at a time, with the way back ---- */
  let SD = [];
  const sideOn = () => (A?.id === "min" || !!A?.alt) && innerWidth > 760 && !$("dlg").open,
    bigWin = (x) => {
      openWin.big = 1;
      return openWin(x);
    };
  async function side(s, push) {
    const me = (side.n = (side.n || 0) + 1),
      D = $("db");
    if (push && SD.length) SD.push(s);
    else SD = [s];
    $("app").classList.remove("nodet");
    $("app").classList.add("det");
    if (!D.children.length || !push) D.replaceChildren(el("p", { class: "soft", role: "status" }, "Henter detaljene …"));
    let v;
    try {
      v = await WT2[s.t](s);
    } catch (e) {
      console.error(e);
      if (me === side.n) D.replaceChildren(el("p", {}, "Detaljene kom ikke fram. Prøv igjen."));
      return;
    }
    if (me !== side.n) return;
    const T3 = v.tabs.filter(Boolean),
      box = el("div", { class: "sdb" }),
      show = (id) => {
        const t = T3.find((q) => q[0] === id) || T3[0];
        s.tab = t[0];
        box.replaceChildren(...[t[3]].flat(3).filter(Boolean));
        nav.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.w === t[0]));
        D.scrollTop = 0;
      },
      nav = el(
        "div",
        { class: "sdn", role: "group", "aria-label": "Deler" },
        T3.map((t) =>
          el("button", { type: "button", "data-w": t[0], onclick: () => show(t[0]) }, t[1], t[2] ? el("small", {}, nf(t[2])) : null),
        ),
      );
    D.replaceChildren(
      ...[
        SD.length > 1
          ? el(
              "button",
              {
                type: "button",
                class: "lnk2",
                onclick: () => {
                  SD.pop();
                  const p = SD.pop();
                  SD.length ? side(p, 1) : side(p);
                },
              },
              "← Tilbake",
            )
          : null,
        el("p", { class: "soft" }, v.type),
        el("div", { class: "aih" }, v.ai ? kib(v.ai[1], v.ai[2] || undefined) : null, el("h2", {}, v.name)),
        v.sub ? el("p", { class: "soft" }, v.sub) : null,
        el(
          "div",
          { class: "acts" },
          v.src ? out(v.src[0], v.src[1]) : null,
          ...(v.acts || []),
          el("button", { type: "button", class: "btn", onclick: () => bigWin(s) }, ico("open", 16), " Større"),
        ),
        T3.length > 1 ? nav : null,
        box,
        v.facts?.length && s.t !== "tall" && s.t !== "row" ? factList(v.facts) : null,
      ].filter(Boolean),
    );
    show(s.tab);
  }
  Object.assign(WT2, {
    async sted(x) {
      const q = x.q,
        o = PT[x.k](q, (a, b) => ({ name: b[0], ...a }));
      return {
        r: null,
        A,
        type: x.k === "skole" ? "Skole" : "Barnehage",
        name: q[0],
        src: [UDIR[1], UDIR[0]],
        facts: [],
        raw: { navn: q[0], fakta: Object.fromEntries(o.facts) },
        tabs: [["om", "Fakta", 0, [factList(o.facts)]]],
      };
    },
    async kret(x) {
      return {
        r: null,
        A,
        type: "Grunnkrets i " + komName(x.o.c),
        name: x.o.name,
        src: [SSBG[1], "SSB, tabell 04362"],
        facts: [],
        raw: { navn: x.o.name, fakta: Object.fromEntries(x.o.facts) },
        tabs: [
          [
            "om",
            "Fakta",
            0,
            [factList(x.o.facts), el("p", { class: "soft" }, "1. januar 2026. Grunnkretser er de minste områdene SSB teller folk i.")],
          ],
        ],
      };
    },
    async byd(x) {
      const r = KS.rows.find((r) => r.id === "b" + x.code),
        F = KS.meas
          .filter((m) => m.level === "b")
          .map((m) => {
            const o = DATA.kom.m[m.id][x.code];
            if (!o) return null;
            const y = Object.keys(o).sort().pop();
            return [m.name, KS.fmt(o[y], m) + " (" + y + ")"];
          })
          .filter(Boolean),
        sk = A.rows.filter((z) => z.pt && inShape("b" + x.code, z.pt[1], z.pt[2]));
      return {
        r: null,
        A,
        type: "Bydel i " + r.fylke,
        name: r.name,
        src: ["https://www.ssb.no/statbank/table/10826", "SSB, tabell 10826"],
        facts: [],
        raw: { navn: r.name, fakta: Object.fromEntries(F) },
        tabs: [
          ["om", "Fakta", 0, [factList([["Innbyggere", nf(r.people)], ...F])]],
          [
            "sted",
            "Skoler og barnehager",
            sk.length,
            [
              ulist(
                sk.sort((a, b) => (b.amt || 0) - (a.amt || 0)),
                (z) => [
                  el("button", { type: "button", class: "lnk", onclick: () => choose(z) }, z.name),
                  el("span", { class: "soft" }, " " + z.here),
                ],
                60,
              ),
            ],
          ],
        ],
      };
    },
    async tall(x) {
      const M = await getKm(x.c),
        T = KMD.t[x.k],
        f = fdef(x.id),
        m = M.f[x.id],
        tm = await WT2.tema({ c: x.c, k: x.k }),
        pick = (n) => tm.tabs.find((t) => t && t[0] === n),
        r = surf("min")?.rows.find((r) => r.fid === x.id && (!r.code || r.code === x.c));
      return {
        r: null,
        A,
        type: T.n,
        name: f[1],
        sub: null,
        src: [KMD.f[x.id].u.replace("{code}", x.c), "SSB, tabell " + f[8]],
        facts: [
          ["Hos kommunen", fval(x.id, f5(M, x.id))],
          ["Midten", r ? fval(x.id, r.mid) : null],
          ["Landet", fval(x.id, KMD.f[x.id].c)],
        ],
        acts: [el("button", { type: "button", class: "btn", onclick: () => openWin({ t: "tema", k: x.k, c: x.c }) }, "Hele temaet")],
        raw: { kommune: komName(x.c), hva: f[2], aar: [2021, 2022, 2023, 2024, 2025], verdier: m?.[2], landet: KMD.f[x.id].cy },
        tabs: [
          ["tall", "Tallet", 0, [figBox(x.id, M, T, x.c, 1), lineBig(M, x.id)]],
          [
            "andre",
            "Andre kommuner",
            0,
            [
              el("p", { class: "soft" }, "Kommuner i samme KOSTRA-gruppe, og dem du har lagt til som kolonner."),
              r
                ? others(
                    r,
                    x.c,
                    A.id === "min"
                      ? shownCols()
                          .map((i) => A.cols[i])
                          .filter((q) => q.kom)
                      : [],
                  )
                : null,
            ],
          ],
          pick("avgjor"),
          pick("vei"),
          pick("regler"),
        ],
      };
    },
    async lok(x) {
      const l = x.l;
      return {
        r: null,
        A,
        type: "Egen forskrift i " + komName(x.c),
        name: l[0],
        src: ["https://lovdata.no/dokument/" + l[2], "Les hos Lovdata"],
        facts: [["Kunngjort", dn(l[1])]],
        raw: { navn: l[0], dato: l[1], bygger_paa: l[3] },
        tabs: [
          [
            "bak",
            "Bygger på",
            l[3].length,
            [
              ulist(l[3], (b) =>
                docOf(b[0]) != null
                  ? [
                      wbtn(b[2] + " " + parN(b[1]), { t: "law", k: b[0] }),
                      comeBy().has(docOf(b[0]))
                        ? el("span", { class: "soft" }, " Endres " + say(Math.min(...comeBy().get(docOf(b[0])))))
                        : null,
                    ]
                  : b[2] + " " + parN(b[1]),
              ),
            ],
          ],
        ],
      };
    },
    async uts(x) {
      const d = KMD.o[x.id],
        o = x.o,
        u = o[4] || d[4];
      return {
        r: null,
        A,
        type: KMD.t[d[2]].n,
        name: d[0],
        src: u ? [u, d[5] || "Kilden"] : null,
        facts: [
          ["Hos kommunen", oval(o, d)],
          ["Gjelder", o[2] || null],
          ["Landet", o[3] != null && typeof o[1] === "number" ? nf(o[3], 1) + (d[6] ? " " + d[6] : "") : null],
        ],
        raw: { hva: d[0], verdi: o[1], periode: o[2], landet: o[3], kilde: u },
        acts: [el("button", { type: "button", class: "btn", onclick: () => openWin({ t: "tema", k: d[2], c: x.c }) }, "Hele temaet")],
        tabs: [
          [
            "om",
            "Om tallet",
            0,
            [
              d[3] ? el("p", {}, d[3]) : null,
              el(
                "p",
                { class: "soft" },
                {
                  modelled: "Regnet ut med en modell.",
                  self_reported: "Kommunen har svart selv.",
                  registered: "Fra et register.",
                  survey: "Fra en spørreundersøkelse.",
                }[d[1]] || "",
              ),
              d[7]
                ? el(
                    "p",
                    {},
                    "Kravet står i ",
                    wbtn(lawN2(DATA.docs[d[7][0]][0]) + " " + parN(d[7][1]), { t: "law", k: WK(0, DATA.docs[d[7][0]]) }),
                    ".",
                  )
                : null,
            ],
          ],
        ],
      };
    },
  });
  QS.min = [
    {
      id: "alt",
      n: "Alt",
      t: "Hva må kommunen vite og avgjøre nå?",
      who: "Kommunalledelse og folkevalgte",
      a: "Tabellen har alt vi vet om kommunen. Filtrer og sorter, kryss av det bildet skal vise, og trykk for detaljer til høyre.",
      view: "Kart",
      over: ["kold", "skole"],
      sort: "Skiller seg ut",
      cols: MSET[""],
    },
    {
      id: "eldre",
      n: "Eldre og helse",
      t: "Hvordan gir vi omsorg når det blir flere eldre?",
      who: "Kommunalledelse",
      a: "Tall, tjenester og regler for eldre, omsorg og helse.",
      view: "Kart",
      over: ["kold"],
      sort: "Skiller seg ut",
      cf: { Tema: { in: ["Eldre og omsorg", "Helse"] } },
      cols: MSET[""],
    },
    {
      id: "okonomi",
      n: "Økonomi",
      t: "Har vi råd til det vi må gjøre?",
      who: "Kommunalledelse",
      a: "Alle tall om økonomi, gjeld og ansatte, og hva hver tjeneste koster per innbygger.",
      view: "Arbeidsflate",
      kinds: ["Tall"],
      sort: "Skiller seg ut",
      cf: { Tema: { in: ["Økonomi og gjeld", "Kommunen som arbeidsgiver", "Bygg og energi", "Næring og arbeid"] } },
      cols: MSET[0],
    },
    {
      id: "barn",
      n: "Barn og skole",
      t: "Får barna plass, hjelp og god nok skole?",
      who: "Kommunalpolitikk",
      a: "Skole, barnehage og barnevern samlet.",
      view: "Kart",
      over: ["kskole", "skole", "bhg"],
      sort: "Skiller seg ut",
      cf: { Tema: { in: ["Skole og SFO", "Barnehage", "Barnevern"] } },
      cols: MSET[""],
    },
    {
      id: "regler",
      n: "Egne regler",
      t: "Hvilke regler har vi laget selv, og bygger de på noe som endres?",
      who: "Juss og internkontroll",
      a: "Kommunens egne forskrifter. Sorter på «Endres neste gang» for å se dem der regelen bak endres.",
      view: "Arbeidsflate",
      kinds: ["Egen forskrift"],
      sort: "Endres neste gang",
      asc: 1,
      cols: ["Tema", "Kunngjort", "Endres neste gang", "Bygger på"],
    },
    {
      id: "beredskap",
      n: "Vær og beredskap",
      t: "Er vi klare for flom, skred og mer nedbør?",
      who: "Kommunalledelse",
      a: "Klima, vann, brann og beredskap, med svarene kommunen har gitt DSB.",
      view: "Kart",
      over: ["brann", "tilf", "flood", "slide", "clay"],
      sort: "Slags",
      cf: { Tema: { in: ["Beredskap og brann", "Klima og natur", "Vann, avløp og avfall"] } },
      cols: ["Slags", "Tema", "Hos kommunen", "Midten", "Landet", "Skiller seg ut", "Endres neste gang", "KI spør"],
    },
  ];
  QI.min = {
    alt: ["Alt", "home"],
    eldre: ["Eldre", "cane"],
    okonomi: ["Økonomi", "coin"],
    barn: ["Barn", "child"],
    regler: ["Regler", "book"],
    beredskap: ["Vær", "cloud"],
  };
  PART.min = "Min kommune";
  PART.kommune = "Alle kommuner";
  ASP.unshift("Kommunen", "Sammenlign med");
  Object.assign(ASPI, { Kommunen: "accent", "Sammenlign med": "in" });
  /* ---- The filter on a whole part of the site. A second press on the open part in the top bar shows what it can be narrowed to. It counts for every page in that part, is kept in this browser, and goes with a saved view. ---- */
  const FG = {
      Tvillingen: ["dep", "tema"],
      Lovverk: ["dep", "tema"],
      Tjenester: ["tema", "aud", "dep"],
      Forvaltningen: ["dep", "tema"],
      Kommune: ["sted", "ktema"],
    },
    FN = { dep: "Departement", tema: "Tjenesteområde", aud: "Hvem det er for", sted: "Sted", ktema: "Tema" },
    navN = () => NAV.find((n) => n[1].includes(partOf(A.id)))?.[0] || "",
    flt = (n) => {
      const o = (store.flt ||= {})[n] || {};
      if (o.fylke) {
        o.sted = [...(o.sted || []), ...o.fylke.map((f) => "f:" + f)];
        delete o.fylke;
      }
      return o;
    },
    fltHas = (k, u = A) =>
      k === "ktema"
        ? u.id === "min"
        : k === "sted"
          ? u.id === "kommune" || (u.id === "min" && !!u.codes)
          : k === "dep"
            ? !!u.dept || (u.id !== "min" && u.rows.some((r) => r.dep >= 0))
            : u.id !== "min" && u.id !== "departement" && can()[k],
    fltV = (r, k) =>
      k === "dep"
        ? r.dep >= 0
          ? [depName(r.dep)]
          : []
        : k === "tema"
          ? [...who(r).f]
          : k === "aud"
            ? [...who(r).a].map((i) => ORG.an[i])
            : k === "sted"
              ? ["k:" + r.code.slice(0, 4), "f:" + fyOf(r.code.slice(0, 4))]
              : r.temas || [],
    fltOn = () => Object.entries(flt(navN())).filter(([k, v]) => v.length && fltHas(k) && !(k === "dep" && A.dept)),
    fltOk = (r, skip) => {
      if (!ORG || A.sim) return true;
      for (const [k, v] of fltOk.on || (fltOk.on = fltOn())) {
        if (
          k === skip ||
          (k === "dep" && A.dept) ||
          (k === "sted" && A.id === "min") ||
          (k === "sted" && store.lock && r.code === store.lock)
        )
          continue;
        if (!fltV(r, k).some((x) => v.includes(x))) return false;
      }
      return true;
    };
  /* Whole counties and single kommuner in one list: «f:Rogaland» is all of Rogaland, «k:4601» is Bergen alone */
  const FY = {},
    fyOf = (c) => {
      if (!FY.m) {
        FY.m = new Map();
        FY.k = new Map();
        KS.rows
          .filter((r) => r.level === "k")
          .sort((a, b) => a.name.localeCompare(b.name, "nb"))
          .forEach((r) => {
            FY.m.set(r.code, r.fylke);
            (FY.k.get(r.fylke) || FY.k.set(r.fylke, []).get(r.fylke)).push(r);
          });
      }
      return FY.m.get(c);
    },
    stedL = () => flt("Kommune").sted || [],
    stedOn = () => (A.id === "kommune" || (A.id === "min" && !!A.codes)) && stedL().length > 0,
    fW = (k, v) => (k !== "sted" ? v : v[0] === "f" ? v.slice(2) : komName(v.slice(2))),
    stedK = () => {
      fyOf("");
      return [...new Set(stedL().flatMap((v) => (v[0] === "f" ? (FY.k.get(v.slice(2)) || []).map((r) => r.code) : [v.slice(2)])))];
    };
  function setSted(f, code, on) {
    const L = new Set(stedL()),
      K = FY.k.get(f) || [];
    if (!code) {
      K.forEach((r) => L.delete("k:" + r.code));
      on ? L.add("f:" + f) : L.delete("f:" + f);
    } else {
      if (L.delete("f:" + f)) K.forEach((r) => L.add("k:" + r.code));
      on ? L.add("k:" + code) : L.delete("k:" + code);
      if (K.every((r) => L.has("k:" + r.code))) {
        K.forEach((r) => L.delete("k:" + r.code));
        L.add("f:" + f);
      }
    }
    const o = { ...flt("Kommune"), sted: [...L] };
    if (!L.size) delete o.sted;
    (store.flt ||= {}).Kommune = o;
    if (!Object.keys(o).length) delete store.flt.Kommune;
    fltDo();
  }
  const treeO = new Set();
  function stedTree(p) {
    fyOf("");
    const L = new Set(stedL()),
      refocus = (q) => {
        navFill();
        p.querySelector(q)?.focus({ preventScroll: true });
      };
    const T = [...FY.k]
      .sort((a, b) => a[0].localeCompare(b[0], "nb"))
      .map(([f, K]) => {
        const fh = !fq || f.toLowerCase().includes(fq),
          hit = fh ? K : K.filter((r) => r.name.toLowerCase().includes(fq));
        if (!hit.length) return null;
        const all = L.has("f:" + f),
          n = all ? K.length : K.filter((r) => L.has("k:" + r.code)).length,
          open = treeO.has(f) || (!!fq && !fh),
          cb = el("input", {
            type: "checkbox",
            "data-v": "f:" + f,
            checked: all ? "" : null,
            "aria-label": "Hele " + f,
            onchange: (e) => {
              setSted(f, "", e.target.checked);
              refocus('[data-v="f:' + f + '"]');
            },
          });
        cb.indeterminate = !all && n > 0;
        return el(
          "div",
          { class: "fyl" + (n ? " on" : "") },
          el(
            "div",
            { class: "fyh" },
            cb,
            el(
              "button",
              {
                type: "button",
                "aria-expanded": open,
                "data-f": f,
                onclick: () => {
                  treeO.has(f) ? treeO.delete(f) : treeO.add(f);
                  refocus('[data-f="' + f + '"]');
                },
              },
              el("span", {}, f),
              el("small", {}, n ? (all ? "alle " + K.length : n + " av " + K.length) : nf(K.length)),
              ico("chev", 16),
            ),
          ),
          open
            ? el(
                "div",
                { class: "fyk" },
                hit.map((r) =>
                  el(
                    "label",
                    {},
                    el("input", {
                      type: "checkbox",
                      "data-v": "k:" + r.code,
                      checked: all || L.has("k:" + r.code) ? "" : null,
                      onchange: (e) => {
                        setSted(f, r.code, e.target.checked);
                        refocus('[data-v="k:' + r.code + '"]');
                      },
                    }),
                    el("span", {}, r.name),
                  ),
                ),
              )
            : null,
        );
      })
      .filter(Boolean);
    return T.length ? el("fieldset", { class: "nfs sted" }, el("legend", {}, "Fylker og kommuner"), el("div", {}, T)) : null;
  }
  function setFlt(k, v, on) {
    const n = navN(),
      o = { ...flt(n) },
      L = new Set(o[k] || []);
    on ? L.add(v) : L.delete(v);
    o[k] = [...L];
    if (!o[k].length) delete o[k];
    (store.flt ||= {})[n] = o;
    if (!Object.keys(o).length) delete store.flt[n];
    fltDo();
  }
  function fltDo() {
    fltOk.on = null;
    shown = 60;
    $("rows").scrollTop = 0;
    if (sel?.level) {
      sel = null;
      detail();
    }
    carry();
    navMark();
    apply();
    if (stedOn() || A.id === "kommune") frameTo();
    keep();
    aspBar();
    if (A.alt || A.id === "min") act();
    syncMany();
    depGo();
  }
  const depOne = () => {
    const L = flt("Forvaltningen").dep || [];
    return L.length === 1 ? U.find((u) => u.dept && u.name === L[0]) : null;
  };
  function depGo() {
    if (!A.dept && A.id !== "departement") return;
    const u = depOne(),
      to = u ? u.id : "departement";
    if (A.id === to) return;
    navKeep = 1;
    const done = () =>
      setTimeout(() => {
        navKeep = 0;
        if ($("navp").matches(":popover-open")) navFill();
      }, 0);
    addEventListener("hashchange", done, { once: true });
    location.hash = to;
  }
  function navMark() {
    fltOk.on = null;
    $("top")
      .querySelectorAll("[data-u]")
      .forEach((b) => {
        const w = b.dataset.u,
          n = Object.values(flt(w)).reduce((m, v) => m + v.length, 0),
          on = b.hasAttribute("aria-current"),
          has = !!FG[w],
          lk = w === "Kommune" && store.lock,
          d1 = w === "Forvaltningen" ? depOne() : null;
        b.replaceChildren(
          ...[
            w,
            lk ? el("span", { class: "nf" }, ico("lock", 13), komName(lk)) : null,
            d1
              ? el("span", { class: "nf" }, d1.name.replace(/departementet$/, "").replace(/(?<!inan|enrik)s$/, ""))
              : n
                ? el("span", { class: "nf" }, ico("filter", 13), nf(n))
                : null,
            on && has ? el("span", { class: "nv" }, ico("chev", 14)) : null,
          ].filter(Boolean),
        );
        b.classList.toggle("fon", !!n || !!lk);
        b.setAttribute(
          "aria-label",
          w + (d1 ? ", " + d1.name : "") + (lk ? ", låst til " + komName(lk) : "") + (n ? ", aktivt filter: " + n + " valgt" : ""),
        );
        if (on && has) {
          b.setAttribute("aria-haspopup", "dialog");
          b.title = "Trykk en gang til for å filtrere " + w;
        } else {
          b.removeAttribute("aria-haspopup");
          b.removeAttribute("title");
        }
      });
  }
  let fq = "",
    popN = 0;
  function navPop(b) {
    const p = $("navp");
    if (p.matches(":popover-open")) return p.hidePopover();
    fq = "";
    p.replaceChildren();
    navFill();
    p.showPopover();
    const r = b.getBoundingClientRect();
    p.style.left = clamp(r.left, 8, Math.max(8, innerWidth - p.offsetWidth - 8)) + "px";
    p.style.top = r.bottom + 8 + "px";
  }
  function navFill() {
    const n = navN(),
      p = $("navp"),
      o = flt(n),
      y = p.scrollTop,
      ys = [...p.querySelectorAll(".nfs>div")].map((d) => d.scrollTop),
      K = FG[n].filter((k) => fltHas(k)),
      cnt = Object.values(o).reduce((m, v) => m + v.length, 0),
      rowsN = A.dept ? surf("departement").rows : A.rows,
      saved = (store.views || []).filter(
        (v) => NAV.find((q) => q[0] === n)[1].includes(v.i) || (v.i.startsWith("dep-") && n === "Forvaltningen"),
      );
    const list = (k) => {
        const m = new Map();
        for (const r of A.dept && k !== "dep" ? A.rows : rowsN) {
          if (!fltOk(r, k) || (A.ok && !A.ok(r))) continue;
          for (const v of fltV(r, k)) if (v) m.set(v, (m.get(v) || 0) + 1);
        }
        for (const v of o[k] || []) if (!m.has(v)) m.set(v, 0);
        const L = [...m].sort((a, b) => a[0].localeCompare(b[0], "nb")).filter(([v]) => !fq || v.toLowerCase().includes(fq));
        return L.length
          ? el(
              "fieldset",
              { class: "nfs" },
              el("legend", {}, FN[k]),
              el(
                "div",
                {},
                L.map(([v, c]) =>
                  el(
                    "label",
                    {},
                    el("input", {
                      type: "checkbox",
                      checked: (o[k] || []).includes(v) ? "" : null,
                      "data-v": v,
                      onchange: (e) => {
                        setFlt(k, v, e.target.checked);
                        navFill();
                        [...p.querySelectorAll("input")].find((x) => x.dataset.v === v)?.focus({ preventScroll: true });
                      },
                    }),
                    el("span", {}, v),
                    (A.dept && k === "dep") || (A.id === "departement" && k === "dep") ? null : el("small", {}, nf(c)),
                  ),
                ),
              ),
            )
          : null;
      },
      body3 = el("div", { class: K.length > 1 ? "nfg" : "" });
    body3.append(...K.map((k) => (k === "sted" ? stedTree(p) : list(k))).filter(Boolean));
    p.setAttribute("aria-label", "Filtrer " + n);
    p.replaceChildren(
      ...[
        el(
          "div",
          { class: "mh" },
          el("b", {}, "Filtrer " + n),
          cnt || filterW().length
            ? el(
                "button",
                {
                  type: "button",
                  class: "lnk2",
                  onclick: () => {
                    clearAll();
                    if (A.dept) delete store.flt.Forvaltningen;
                    fltDo();
                    navFill();
                  },
                },
                "Fjern alle filtre",
              )
            : null,
        ),
        el(
          "p",
          { class: "soft" },
          n === "Forvaltningen"
            ? "Velg ett departement for å åpne siden, eller flere for å sammenligne."
            : "Gjelder alt under " + n + ". Huskes i denne nettleseren.",
        ),
        n === "Kommune"
          ? el(
              "div",
              { class: "nk" },
              el("span", { class: "soft" }, "Jobb med én kommune"),
              lockSel("lock3"),
              store.lock ? el("button", { type: "button", class: "lnk2", onclick: () => lockTo("") }, "Lås opp") : null,
              A.id === "min" && !A.codes
                ? el(
                    "button",
                    {
                      type: "button",
                      class: "lnk2",
                      onclick: () => {
                        popN = 1;
                        location.hash = "kommune";
                      },
                    },
                    "Velg flere kommuner eller fylker",
                  )
                : null,
            )
          : null,
        cnt
          ? el(
              "div",
              { class: "nch" },
              Object.entries(o).flatMap(([k, v]) =>
                v.map((x) =>
                  el(
                    "button",
                    {
                      type: "button",
                      class: "chip2",
                      title: "Fjern",
                      onclick: () => {
                        const q = new Set(o[k]);
                        q.delete(x);
                        const z = { ...flt(n), [k]: [...q] };
                        if (!q.size) delete z[k];
                        store.flt[n] = z;
                        if (!Object.keys(z).length) delete store.flt[n];
                        fltDo();
                        navFill();
                      },
                    },
                    k === "sted" && x[0] === "f" ? "Hele " + fW(k, x) : fW(k, x),
                    ico("x", 13),
                  ),
                ),
              ),
            )
          : null,
        el("input", {
          type: "search",
          class: "f",
          id: "nfq",
          "aria-label": n === "Kommune" && fltHas("sted") ? "Finn et fylke eller en kommune" : "Finn et område",
          placeholder: n === "Kommune" && fltHas("sted") ? "Finn et fylke eller en kommune" : "Finn et område",
          value: fq,
          oninput: (e) => {
            fq = e.target.value.trim().toLowerCase();
            const c = e.target.selectionStart;
            navFill();
            const i = $("nfq");
            i.focus();
            i.setSelectionRange(c, c);
          },
        }),
        body3.children.length
          ? body3
          : el("p", { class: "soft pad" }, K.length ? "Ingen områder passer." : "Denne siden har ingen områder å velge."),
        el(
          "div",
          { class: "nsv" },
          el("b", {}, "Lagrede visninger"),
          ...saved.map((v) =>
            el(
              "button",
              {
                type: "button",
                class: "lnk",
                onclick: () => {
                  p.hidePopover();
                  const { n: nm, w, ...q } = v;
                  putView(q, nm, 1);
                },
              },
              v.n,
            ),
          ),
          saved.length ? null : el("span", { class: "soft" }, "Ingen ennå."),
          el(
            "button",
            {
              type: "button",
              class: "btn",
              onclick: () => {
                p.hidePopover();
                $("vwb").click();
                setTimeout(() => $("vname")?.focus(), 60);
              },
            },
            ico("mark", 16),
            "Lagre det du ser nå",
          ),
        ),
      ].filter(Boolean),
    );
    p.scrollTop = y;
    p.querySelectorAll(".nfs>div").forEach((d, i) => (d.scrollTop = ys[i] || 0));
  }
  const fltPills = () =>
    fltOn().map(([k, v]) =>
      el(
        "span",
        { class: "fp" },
        el(
          "button",
          {
            type: "button",
            onclick: () => {
              const b = $("top").querySelector("[aria-current]");
              navPop(b);
            },
          },
          el("b", {}, FN[k] + ": "),
          v.length > 2 ? fW(k, v[0]) + ", " + fW(k, v[1]) + " og " + (v.length - 2) + " til" : v.map((x) => fW(k, x)).join(", "),
        ),
        el(
          "button",
          {
            type: "button",
            "aria-label": "Fjern filteret på " + FN[k].toLowerCase(),
            onclick: () => {
              const n = navN(),
                o = { ...flt(n) };
              delete o[k];
              (store.flt ||= {})[n] = o;
              if (!Object.keys(o).length) delete store.flt[n];
              fltDo();
            },
          },
          ico("x", 14),
        ),
      ),
    );
  /* ---- The width of every column, the names too, is the reader's to drag. What is left over stays empty at the right. ---- */
  const nameW = () => S.w?.Navn || (innerWidth < 761 ? 190 : Math.round(clamp($("rows").clientWidth * 0.23, 230, 380)));
  /* ---- More on the map: places people use, and the smallest areas SSB counts people in. And every figure we have for the kommuner can colour it. ---- */
  const KR = {
      kold: [2, "80 år og eldre", [2, 4, 6, 10], 4],
      ksmall: [2, "0–5 år", [3, 5, 7, 10], 1],
      kskole: [2, "6–15 år", [8, 11, 14, 18], 2],
      kpop: [0, "Innbyggere", [100, 300, 600, 1000], 0],
    },
    KRF = {},
    UDIR = ["Utdanningsdirektoratet, via Geonorge", "https://www.geonorge.no/"],
    DSBK = ["DSB, via Geonorge", "https://www.geonorge.no/"],
    SSBG = ["SSB, tabell 04362. Grensene: Kartverket", "https://www.ssb.no/statbank/table/04362"];
  const krV = (q, k) => (!q[2] ? null : k === "kpop" ? q[2][0] : q[2][0] < 30 ? null : (q[2][KR[k][3]] / q[2][0]) * 100),
    krSay = (k) => () => {
      const c = mapCode();
      return (
        (k === "kpop"
          ? "Hvor mange som bor i hver grunnkrets 1. januar 2026."
          : "Andelen av dem som bor i hver grunnkrets 1. januar 2026, som er " + KR[k][1].toLowerCase() + ".") +
        " Grunnkretser er de minste områdene SSB teller folk i. Kretser med under 30 innbyggere har ikke farge." +
        (c ? "" : " Velg en kommune for å se dem.")
      );
    },
    mapCode = () => {
      const r = gs();
      return r
        ? r.code.slice(0, 4)
        : store.lock || (A.id === "min" && A.codes?.every((c) => c.slice(0, 2) === A.codes[0].slice(0, 2)) ? A.codes[0] : "");
    };
  OVER.unshift(
    [
      "Steder folk bruker",
      [
        [
          "skole",
          "Skoler",
          UDIR,
          (L) =>
            nf(L.length) + " skoler i landet. Sirklene er antall elever i grunnskolen. Videregående skoler har ikke elevtall i kilden.",
          [],
        ],
        [
          "bhg",
          "Barnehager",
          UDIR,
          (L) => nf(L.length) + " barnehager i landet. Sirklene er antall barn. Familiebarnehager vises uten navn og omtrent der de er.",
          [],
        ],
        ["brann", "Brannstasjoner", DSBK, (L) => nf(L.length) + " stasjoner i landet.", []],
        [
          "tilf",
          "Offentlige tilfluktsrom",
          DSBK,
          (L) => nf(L.length) + " rom med plass til " + nf(L.reduce((n, o) => n + (o.v || 0), 0)) + " personer til sammen.",
          [],
        ],
      ],
    ],
    [
      "Folk i nabolaget",
      Object.keys(KR).map((k) => [k, k === "kpop" ? "Innbyggere i nabolaget" : KR[k][1] + " i nabolaget", SSBG, krSay(k), []]),
    ],
  );
  lagOrder.unshift(...Object.keys(KR));
  lagOrder.push("tilf", "brann", "bhg", "skole");
  const overOn = (k, on) => {
    if (on) {
      if (KR[k]) for (const q in KR) S.over.delete(q);
      S.over.add(k);
    } else S.over.delete(k);
    if (on && k === "grid" && !S.over.has("kabel")) S.over.add("kabel");
    if (on && (k === "grid" || k === "kabel"))
      setTimeout(
        () => mapTo(W < 700 ? [-800000, 5350000, 1120000, 7960000] : [W < 1000 ? -1100000 : -560000, 5720000, 1120000, 7980000]),
        60,
      );
    if (osel?.k === k) {
      osel = null;
      detail();
    }
    Object.assign(S, sets(S.over));
    lagLoad();
    lagMenu();
    frameTo();
    mapBar();
    keep();
    wake();
  };
  const KRP = {};
  function kretsOf(f) {
    return (KRP[f] ||= (async () => {
      KRF[f] = "wait";
      try {
        const d = await getF("krets-" + f + ".json");
        KRF[f] = Object.entries(d).flatMap(([c, L]) =>
          L.map((q) => ({
            c,
            q,
            name: q[0],
            p: area(q[3]),
            b: span2(q[3]),
            facts: q[2]
              ? [
                  ["Innbyggere", nf(q[2][0])],
                  ["0–5 år", kp(q[2], 1)],
                  ["6–15 år", kp(q[2], 2)],
                  ["67 år og eldre", kp(q[2], 3)],
                  ["80 år og eldre", kp(q[2], 4)],
                  ["Grunnkrets", q[1]],
                ]
              : [["Innbyggere", "Ingen tall"]],
          })),
        );
      } catch {
        delete KRF[f];
        delete KRP[f];
      }
      if (A) wake();
      return KRF[f];
    })());
  }
  const kp = (v, i) => (v[0] ? nf(v[i]) + " (" + nf((v[i] / v[0]) * 100, 1) + " %)" : "0");
  /* the fields for the reader's own kommune, coloured in the same five steps as the rest of the map */
  function krPaint(c, rect, k) {
    const code = mapCode();
    if (!code || !MAP) return;
    const f = code.slice(0, 2),
      L = KRF[f];
    if (!L) {
      kretsOf(f);
      return;
    }
    if (L === "wait") return;
    LAG[k] = { L };
    const by = (krPaint.by ||= {}),
      B = (by[f] ||= L.reduce((m, o) => ((m[o.c] ||= []).push(o), m), {})),
      br = KR[k][2],
      x0 = (rect[0] - c.x) / c.k,
      x1 = (rect[0] + rect[2] - c.x) / c.k,
      y1 = (c.y - rect[1]) / c.k,
      y0 = (c.y - rect[1] - rect[3]) / c.k;
    g.save();
    g.setTransform(DPR * c.k, 0, 0, -DPR * c.k, DPR * c.x, DPR * c.y);
    for (const kc in B) {
      const m = MAP.s["k" + kc];
      if (!m || m.b[2] < x0 || m.b[0] > x1 || m.b[3] < y0 || m.b[1] > y1) continue;
      g.save();
      g.clip(m.p, "evenodd");
      for (const o of B[kc]) {
        if (o.b[2] < x0 || o.b[0] > x1 || o.b[3] < y0 || o.b[1] > y1) continue;
        const v = krV(o.q, k);
        g.fillStyle = C[v == null ? "m0" : "m" + (1 + br.filter((b) => v >= b).length)];
        g.globalAlpha = kc === code || A.codes?.includes(kc) ? 0.92 : 0.45;
        g.fill(o.p, "evenodd");
        g.globalAlpha = 0.55;
        g.strokeStyle = C.panel;
        g.lineWidth = (c.k > 0.012 ? 1 : 0.5) / c.k;
        g.stroke(o.p);
      }
      g.restore();
    }
    g.restore();
    g.setTransform(DPR, 0, 0, DPR, 0, 0);
  }
  const krLegend = (k) => {
    const b = KR[k][2],
      u = k === "kpop" ? "" : " %";
    return [
      [C.m5, b[3] + u + " eller mer"],
      [C.m4, b[2] + " til " + b[3] + u],
      [C.m3, b[1] + " til " + b[2] + u],
      [C.m2, b[0] + " til " + b[1] + u],
      [C.m1, "Under " + b[0] + u],
      [C.m0, "Få eller ingen"],
    ];
  };
  /* The files for the four kinds of places */
  const PT = {
    skole: (q, d) =>
      d(
        {
          v: q[4] || 0,
          r: q[4] ? Math.sqrt(q[4]) * 0.27 : 3,
          kom: q[3],
          facts: [
            ["Slags", q[8] ? "Videregående skole" : "Grunnskole, " + q[6].replace(/^(\d+)–\1$/, "$1") + ". trinn"],
            ["Elever", q[4] != null ? nf(q[4]) : "Ikke oppgitt"],
            ["Ansatte", q[5] != null ? nf(q[5]) : "Ikke oppgitt"],
            ["Eier", q[7] || "Ikke oppgitt"],
          ],
        },
        q,
      ),
    bhg: (q, d) =>
      d(
        {
          v: q[4] || 0,
          r: q[4] ? Math.sqrt(q[4]) * 0.36 : 2.4,
          kom: q[3],
          facts: [
            ["Slags", q[6]],
            ["Barn", q[4] != null ? nf(q[4]) : "Vises ikke"],
            ["Ansatte", q[5] != null ? nf(q[5]) : "Vises ikke"],
            ["Eier", q[7] || "Ikke oppgitt"],
          ],
        },
        q,
      ),
    brann: (q, d) =>
      d(
        {
          v: 1,
          r: 5,
          facts: [
            ["Brannvesen", q[3] || "Ikke oppgitt"],
            ["Slags", q[4] === "H" ? "Hovedstasjon" : "Lokal stasjon"],
          ],
        },
        q,
      ),
    tilf: (q, d) =>
      d({ v: q[3] || 0, r: q[3] ? Math.sqrt(q[3]) * 0.2 : 3, facts: [["Plasser", q[3] != null ? nf(q[3]) : "Ikke oppgitt"]] }, q),
  };
  /* Every figure for the kommuner, and three more for the bydeler, can be the colour of the map */
  function moreMeas(b2) {
    const M = KS.meas,
      m = DATA.kom.m,
      add2 = (id, o, vals) => {
        m[id] = vals;
        const all = Object.values(vals)
          .flatMap(Object.values)
          .filter((v) => v != null)
          .sort((a, b) => a - b);
        if (!all.length) return;
        M.push({
          id,
          note: "",
          part: null,
          ...o,
          years: [...new Set(Object.values(vals).flatMap(Object.keys))].sort(),
          breaks: [1, 2, 3, 4].map((i) => all[Math.floor((all.length * i) / 5)]),
        });
      };
    KOM.fig.forEach((f, k) =>
      add2(
        "fig-" + f[0],
        {
          name: f[2],
          unit: f[5] || (/tusen/i.test(f[1] + f[2]) ? "" : /kr/.test(f[1]) || /kroner/i.test(f[2]) ? "kr" : ""),
          dec: f[6],
          src: ["SSB, tabell " + f[8], "https://www.ssb.no/statbank/table/" + f[8]],
          part: "fig",
          level: "k",
        },
        Object.fromEntries(
          DATA.kom.rows
            .map((r, i) => [r[0], KOM.v[k][i]])
            .filter((x) => x[1] != null)
            .map(([c, v]) => [c, { [f[7]]: v }]),
        ),
      ),
    );
    if (b2)
      ["Inntekt før skatt, den i midten", "Gjeld, den i midten", "Formue før gjeld, den i midten"].forEach((n, j) =>
        add2(
          "b-kr" + j,
          {
            name: n,
            unit: "kr",
            dec: 0,
            src: ["SSB, tabell 05854", "https://www.ssb.no/statbank/table/05854"],
            level: "b",
            note: "Bosatte fra 17 år. Halvparten har mer, halvparten mindre.",
          },
          Object.fromEntries(
            Object.entries(b2)
              .map(([c, v]) => [c.replace(/\D/g, ""), Object.fromEntries(v[j].map((x, y) => [2015 + y, x]).filter((z) => z[1] != null))])
              .filter(([, o]) => Object.keys(o).length),
          ),
        ),
      );
  }
  /* What lies on the map, one press away */
  const MQ = [
    ["skole", "Skoler"],
    ["bhg", "Barnehager"],
    ["brann", "Brannstasjoner"],
    ["tilf", "Tilfluktsrom"],
    ["kold", "80+ i nabolaget"],
    ["ksmall", "0–5 år i nabolaget"],
    ["kpop", "Folk i nabolaget"],
    ["flood", "Flom"],
    ["slide", "Skred"],
    ["clay", "Kvikkleire"],
    ["surge", "Stormflo"],
  ];
  function mapBar() {
    const b = $("mapq"),
      on = far() && (A.id === "min" || A.id === "kommune") && !$("app").classList.contains("full");
    b.hidden = !on;
    if (!on) return;
    const pick = A.id === "min" ? A.rows.filter((r) => checked.has(r.id) && r.fid) : [],
      key = [A.id, [...S.over].sort(), S.gm, pick.map((r) => r.id)].join("|");
    if (b.dataset.k === key) return;
    b.dataset.k = key;
    b.replaceChildren(
      el(
        "div",
        { class: "mq", role: "group", "aria-label": "Legg på kartet" },
        MQ.map(([k, w]) =>
          el(
            "button",
            {
              type: "button",
              "aria-pressed": S.over.has(k),
              style: "--c:var(--" + (KR[k] ? "accent" : k) + ")",
              onclick: () => overOn(k, !S.over.has(k)),
            },
            el("i"),
            w,
          ),
        ),
        el("button", { type: "button", class: "mqm", onclick: () => $("lagb").click() }, "Mer …"),
      ),
      ...(pick.length
        ? [
            el(
              "div",
              { class: "mq", role: "group", "aria-label": "Fargen på kartet" },
              el("span", { class: "soft" }, "Farge:"),
              pick
                .slice(0, 8)
                .map((r) =>
                  el(
                    "button",
                    { type: "button", "aria-pressed": S.gm === "fig-" + r.fid, style: "--c:var(--m4)", onclick: () => mapFig(r.fid) },
                    el("i"),
                    r.name,
                  ),
                ),
            ),
          ]
        : []),
    );
  }
  function mapFig(id) {
    for (const q in KR) S.over.delete(q);
    S.gm = "fig-" + id;
    $("mapq").dataset.k = "";
    Object.assign(S, sets(S.over));
    layout();
    rail();
    mark();
    mapBar();
    wake();
  }
  const mapTo = (b) => {
    if (!MAP || !cam) return;
    const w = Math.max(b[2] - b[0], b[3] - b[1], 1400),
      mx = (b[0] + b[2]) / 2,
      my = (b[1] + b[3]) / 2;
    goal = fitCam([mx - w / 2, my - w / 2, mx + w / 2, my + w / 2]);
    if (calm) cam = { ...goal };
    wake();
  };
  /* A row that has a place on the map: the map goes there, and the place is marked */
  function rowOnMap(r) {
    if (!far() || !r) return;
    if (r.pt) {
      overOnly(r.pt[0]);
      osel = { k: r.pt[0], x: r.pt[1], y: r.pt[2], name: r.name, q: 6 };
      mapTo([r.pt[1] - 900, r.pt[2] - 900, r.pt[1] + 900, r.pt[2] + 900]);
    } else if (r.krets) {
      if (!Object.keys(KR).some((k) => S.over.has(k))) overOn("kold", true);
      const o = (KRF[(r.code || store.lock).slice(0, 2)] || []).find?.((o) => o.q[1] === r.krets);
      if (o) {
        osel = { ...o, k: Object.keys(KR).find((k) => S.over.has(k)) };
        mapTo(o.b);
      }
    } else if (r.byd) {
      osel = null;
      const b = MAP?.s["b" + r.byd]?.b;
      if (b) mapTo(b);
      if (KS.measure().level !== "b") {
        for (const q in KR) S.over.delete(q);
        S.gm = "b-old";
        rail();
        layout();
        mapBar();
      }
    } else if (r.fid) mapFig(r.fid);
  }
  const overOnly = (k) => {
    if (!S.over.has(k)) overOn(k, true);
  };
  /* ---- Several kommuner or whole counties in one table of rows. What all of them share, services and laws, is one row; what each has of its own is a row for each. ---- */
  const MAXK = 100,
    FOLKV = /^(desk|rooms|weave|land|calc|cross)$/,
    places = () => {
      const L = stedK();
      if (store.lock && !L.includes(store.lock)) L.unshift(store.lock);
      return L;
    },
    many = () => A?.id === "min" && A.codes,
    nameOf = (C) =>
      C.length < 4
        ? C.map(komName)
            .join(", ")
            .replace(/, ([^,]*)$/, " og $1")
        : komName(C[0]) + ", " + komName(C[1]) + " og " + (C.length - 2) + " til";
  async function buildMany(C) {
    await getKm(C[0]);
    if (!KLINK)
      try {
        KLINK = await getF("kom-lenker.json");
      } catch {
        KLINK = {};
      }
    const P = await Promise.all(C.map(buildMin)),
      B = P[0],
      R = [],
      both = new Map(),
      names = C.map(komName);
    P.forEach((p, k) =>
      p.rows.forEach((r) => {
        if (r.kind !== 1 && r.kind !== 3 && !r.bill) {
          R.push({ ...r, id: r.id + "@" + C[k], ks: [names[k]], code: C[k] });
          return;
        }
        const q = both.get(r.id),
          hit = r.kind === 1 ? /^Har/.test(r.here) : r.own > 0;
        if (q) {
          if (hit) q.at2.push(names[k]);
          q.own += r.own || 0;
        } else {
          const n = { ...r, ks: names, at2: hit ? [names[k]] : [], own: r.own || 0 };
          both.set(r.id, n);
          R.push(n);
        }
      }),
    );
    for (const r of both.values()) {
      if (r.bill) continue;
      const n = r.at2.length;
      r.here =
        r.kind === 1
          ? n
            ? "Funnet hos " + (n < 3 ? r.at2.join(" og ") : nf(n) + " av " + nf(C.length))
            : "Ikke funnet"
          : r.own
            ? nf(r.own) + (r.own === 1 ? " egen forskrift" : " egne forskrifter")
            : "Gjelder alle";
      r.own = r.own || null;
      if (r.kind === 1) r.links = r.svc.links;
    }
    B.cols.splice(1, 0, {
      h: "Kommune",
      g: "Kommunen",
      multi: 1,
      star: 1,
      wd: 150,
      vs: (r) => r.ks,
      v: (r) => (r.ks.length === 1 ? r.ks[0] : "Alle"),
    });
    B.sort = B.cols.findIndex((q) => q.h === "Skiller seg ut");
    const M = DATA.kom.m,
      sum = (f) => C.reduce((n, c) => n + (f(c) || 0), 0),
      last = (o) => (o ? o[Object.keys(o).sort().pop()] : 0),
      nk = (k) => R.reduce((n, r) => n + (r.kind === k ? 1 : 0), 0);
    return Object.assign(B, {
      codes: C,
      rows: R,
      name: "I utvalget",
      title: nameOf(C),
      geo: B.geo.filter((k) => !k.startsWith("b-")),
      over: ["skole"],
      views: B.views.filter((v) => !FOLKV.test(v[1])),
      facts: (r) => [
        ["Kommune", r.ks.length === 1 ? r.ks[0] : "Alle"],
        ["Tema", r.temas.join(", ")],
        ["Hos kommunen", r.here],
      ],
      kpis: () => [
        [nf(C.length), C.length === 1 ? "kommune" : "kommuner", null, "law"],
        [nf(sum((c) => KS.rows.find((r) => r.id === "k" + c)?.people)), "innbyggere", null, "svc"],
        [nf(sum((c) => last(M.local[c]))), "lokale forskrifter", null, "reg"],
        [nf(nk(1)), "tjenester kommuner gir", null, "in"],
        [nf(nk(5)), "skoler og barnehager", null, "guide"],
      ],
    });
  }
  async function putMany(C) {
    const k = C.join();
    if (minAt === k) return;
    const s = await buildMany(C),
      i = U.findIndex((u) => u.id === "min");
    if (i >= 0) U[i] = s;
    else U.push(s);
    minAt = k;
    NAV.find((n) => n[0] === "Kommune")[1].splice(0, 9, "min", "kommune");
    minName();
  }
  function minName() {
    const m = surf("min")?.codes;
    PARTI.min = m ? ["Utvalg", "filter"] : ["Min kommune", "home"];
    PART.min = m ? "Alt i utvalget" : "Min kommune";
  }
  /* From the table of kommuner to the rows themselves. One kommune becomes the one the reader works with. */
  let itemsN = 0;
  async function goItems(k) {
    const C = places(),
      me = ++itemsN;
    if (!C.length) return;
    if (C.length > MAXK) return toast("Velg " + MAXK + " kommuner eller færre for å se alle radene.");
    $("aspb").classList.add("bsy");
    try {
      if (C.length === 1) {
        store.lock = C[0];
        {
          const o = { ...flt("Kommune") };
          delete o.sted;
          store.flt.Kommune = o;
          if (!Object.keys(o).length) delete store.flt.Kommune;
        }
        CTX = { ...CTX, place: C[0] };
        HOME = "k" + C[0];
        await putMin(C[0]);
        minName();
      } else {
        if (store.lock) {
          const o = flt("Kommune");
          o.sted = [...new Set([...(o.sted || []), ...(stedK().includes(store.lock) ? [] : ["k:" + store.lock])])];
          store.flt.Kommune = o;
          delete store.lock;
          CTX = { ...CTX };
          delete CTX.place;
          HOME = "";
        }
        await putMany(C);
      }
    } catch (e) {
      console.error(e);
      $("aspb").classList.remove("bsy");
      return toast("Radene kom ikke fram. Prøv igjen.");
    }
    $("aspb").classList.remove("bsy");
    if (me !== itemsN) return;
    (store.last ||= {}).Kommune = "min";
    if (location.hash !== "#min")
      await new Promise((r) => {
        addEventListener("hashchange", () => setTimeout(r, 0), { once: true });
        location.hash = "min";
      });
    else open("min");
    S.cf = {};
    S.q = "";
    S.only = "";
    const q = $("q");
    if (q) q.value = "";
    kindSet(k);
    layout();
  }
  function itemChips(b) {
    b.className = "mk";
    b.replaceChildren(
      el("button", { type: "button", class: "chip", "aria-pressed": "true", style: "--c:var(--accent)" }, "Kommuner"),
      ...MKP.map((w, i) =>
        el(
          "button",
          {
            type: "button",
            class: "chip",
            "aria-pressed": "false",
            style: "--c:var(--" + MKC[i] + ")",
            title: "Se hver rad for " + nameOf(places()),
            onclick: () => goItems(i),
          },
          w,
        ),
      ),
    );
  }
  /* When the choice of places changes while the rows are shown, the rows follow, and the menu stays open */
  let navKeep = 0;
  async function syncMany() {
    if (!many()) {
      if (A?.id === "kommune" && surf("min")?.codes && places().join() !== minAt) {
        await putMin("");
        minName();
        subRail();
      }
      return;
    }
    const C = places(),
      me = ++itemsN;
    if (C.join() === minAt) return;
    if (!C.length) {
      await putMin("");
      minName();
      delete store.last?.Kommune;
      location.hash = "kommune";
      return;
    }
    if (C.length > MAXK) return toast("Velg " + MAXK + " kommuner eller færre for å se alle radene.");
    try {
      await putMany(C);
    } catch (e) {
      console.error(e);
      return toast("Radene kom ikke fram. Prøv igjen.");
    }
    if (me !== itemsN || A.id !== "min") return;
    navKeep = 1;
    const k = [...checked];
    open("min");
    navKeep = 0;
    checked = new Set(k.filter((x) => A.rows.some((r) => r.id === x)));
    narrow();
  }
  const readyMin = async () => {
    if (store.lock || surf("min")) return;
    const C = places();
    if (C.length && C.length <= MAXK) await putMany(C);
  };
  /* ---- Everything the filter lets through, as rows: each law, regulation, service, form, sum of money and fault. The same table for Lovverk, Tjenester and Forvaltningen, each with its own filter. ---- */
  const ALTN = { Lovverk: "alt-lov", Tjenester: "alt-tj", Forvaltningen: "alt-dep" },
    AK = [
      ["Lov", "law", "Lover"],
      ["Forskrift", "reg", "Forskrifter"],
      ["Veiledning", "guide", "Veiledere"],
      ["Tjeneste", "svc", "Tjenester"],
      ["Skjema", "form", "Skjemaer"],
      ["Løsning", "sol", "Løsninger"],
      ["Budsjettkapittel", "out", "Penger"],
      ["Feil i en regel", "slide", "Feil"],
      ["Endring på vei", "in", "På vei"],
    ],
    ASET = {
      "": ["Slags", "Kort fortalt", "Tema", "Departement", "Endres neste gang"],
      0: [
        "Departement",
        "Forskrifter",
        "Veiledere",
        "Tjenester",
        "Skjemaer",
        "Endres neste gang",
        "Sist endret",
        "Største brukergruppe",
        "EU-regler den viser til",
        "Ord",
      ],
      1: ["Departement", "Tjenester", "Skjemaer", "Endres neste gang", "Sist endret", "EU-regler den viser til", "Ord", "Nummer"],
      2: ["Kort fortalt", "Departement", "Tema", "Offentlige organer"],
      3: [
        "Område",
        "Hvem gir den",
        "Utfører",
        "Klage til",
        "Tilsyn",
        "Viktigste lov",
        "Endres neste gang",
        "Hvem er den for",
        "Hva den gir",
      ],
      4: ["Timer i året", "Innsendinger i året", "Sendes inn", "Departement", "Offentlige organer"],
      5: ["Departement", "Tema", "Kort fortalt"],
      6: ["Kroner i 2027", "Kroner i 2026", "Endring fra 2026", "Departement"],
      7: ["Slags feil", "Hva er galt", "Bygger på regelen", "Departement", "Tema"],
      8: ["Hva skjer", "Dag", "Neste dato", "Endringen kom fra", "Endret av", "Departement", "Tema"],
    },
    ASRT = {
      "": ["Endres neste gang", 0],
      0: ["Forskrifter", 1],
      1: ["Endres neste gang", 0],
      2: ["Departement", 0],
      3: ["Endres neste gang", 0],
      4: ["Timer i året", 1],
      5: ["Departement", 0],
      6: ["Kroner i 2027", 1],
      7: ["Departement", 0],
      8: ["Dag", 0],
    };
  function addAlts() {
    const T = surf("tvillingen"),
      V = surf("tjenester"),
      F = surf("feil"),
      E = surf("lovendringer"),
      K = surf("skjemaer"),
      R = [],
      one = new Map(),
      nxt = (L) => {
        const d = L.flatMap((i) => comeBy().get(i) || []).filter((x) => x > TODAY);
        return d.length ? Math.min(...d) : null;
      };
    K.rows.forEach((r) => one.set(r.name, one.has(r.name) ? null : r));
    const put = (o, s, kind, x) => {
      const sp = specOf(o),
        r = {
          id: "x" + kind + "-" + o.id,
          kind,
          name: o.name,
          color: AK[kind][1],
          o,
          s,
          dep: o.dep,
          hits: o.hits,
          changed: o.changed,
          size: o.size || 0,
          links: o.links,
          places: o.places,
          ai: o.ai,
          ...x,
        };
      r.spec = sp.t === "row" ? { ...sp, Z: s } : sp;
      R.push(r);
      WIX.m.set(r, who(o));
      return r;
    };
    who(V.rows[0]);
    const bn3 = (n) => bn2(n),
      sum = (n, a, b) => nf(n) + " " + (n === 1 ? a : b);
    T.rows.forEach((o) => {
      if (o.i == null || o.kind === 3) return;
      const f = o.kind === 4 ? one.get(o.name) : null;
      put(o, "tvillingen", o.kind, {
        i: o.i,
        born: o.born,
        f3: f,
        tv: o.kind === 4 ? f?.hours || 0 : o.size,
        tw: o.kind === 4 ? (f ? nf(f.hours) + " timer" : "") : o.size ? nf(o.size) + " bygger på den" : "",
        next: o.kind < 2 ? nxt([o.i]) : null,
        say3:
          o.kind < 2
            ? o.size
              ? sum(o.size, "dokument bygger på den", "dokumenter bygger på den")
              : "Ingenting bygger på den"
            : f
              ? nf(f.hours) + " timer i året"
              : o.kind === 4
                ? "Timer ikke oppgitt"
                : (() => {
                    const g = [...who(o).o].find(([, q]) => q.includes("v")),
                      u = srcName(o.links?.[1] || o.links?.[0] || "");
                    return g ? "Fra " + ORG.o[g[0]][0] : u === "Kilden" ? "–" : "Hos " + u;
                  })(),
      });
    });
    V.rows.forEach((o) =>
      put(o, "tjenester", 3, {
        next: nxt(o.base),
        svc: o,
        tv: o.base.length,
        tw: o.base.length ? sum(o.base.length, "regel", "regler") : "",
        say3: V.kinds[o.kind][0] + (o.base.length ? ", " + sum(o.base.length, "regel", "regler") + " bak" : ""),
      }),
    );
    for (const u of U)
      if (u.dept)
        u.rows.forEach(
          (o) => o.chap && put(o, u.id, 6, { say3: bn3(o.w) + (o.b ? ", " + sg(growth(o.b, o.w), 1) + " % fra 2026" : ", nytt") }),
        );
    F.rows.forEach((o) => {
      const d = typeof o.doc === "number" ? DATA.docs[o.doc] : o.doc?.i != null ? DATA.docs[o.doc.i] : null;
      put(o, "feil", 7, {
        say3: F.kinds[o.kind][0] + (d ? " i " + lawN2(d[0]) : ""),
        places: typeof o.doc === "number" ? T.rows[o.doc].places : o.doc?.places,
      });
    });
    E.rows.forEach((o) => {
      if (o.wait || o.changed > TODAY)
        put(o, "lovendringer", 8, {
          next: o.changed,
          say3: o.bill
            ? o.what + (o.due != null ? ". " + (BEV[o.bill.next[0]] || "Neste steg") + " " + say(o.due) : "")
            : o.what + (o.changed != null ? " " + say(o.changed) : ""),
        });
    });
    /* one column for each name, whichever of the surfaces it comes from */
    const G = "Annet",
      M = new Map(),
      skip = new Set([
        "Type",
        "Slags",
        "Departement",
        "Ansvarlig departement",
        "Kilde",
        "Tema",
        PCOL,
        OCOL,
        "Regler sist endret",
        "Fra 2026",
        "Kroner i 2027",
        "Milliarder kroner",
        "Året før",
        "Endring fra 2026",
      ]),
      src = [
        ["tvillingen", T],
        ["tjenester", V],
        ["feil", F],
        ["lovendringer", E],
      ];
    for (const [k, s] of src)
      for (const c of s.cols)
        if (!skip.has(c.h) && c.role !== "kind" && !c.mo && !(s === T && c.h === "Tjenester" && 0)) {
          const m = M.get(c.h) || M.set(c.h, { c, by: {} }).get(c.h);
          if (!!m.c.n === !!c.n) m.by[k] ||= c;
        }
    const cols = [
        { h: "Slags", g: G, role: "kind", v: (r) => AK[r.kind][0] },
        { h: "Kort fortalt", g: G, sv: 1, t: "text", wd: 260, star: 1, v: (r) => r.say3 || "–" },
        {
          h: "Tema",
          g: G,
          multi: 1,
          star: 1,
          wd: 200,
          tip: "Tjenesteområdene raden hører til, etter KIs kobling mellom tjenester og regler. Ikke kontrollert.",
          vs: (r) => {
            const f = [...who(r).f];
            return f.length ? f : ["–"];
          },
          v: (r) => [...who(r).f].join(", ") || "–",
        },
        { h: "Departement", g: "Hvem og hvor", star: 1, wd: 220, v: (r) => (r.dep >= 0 ? depName(r.dep) : "–") },
        {
          h: "Endres neste gang",
          g: "Lover",
          n: 1,
          sv: 1,
          t: "day",
          star: 1,
          wd: 140,
          tip: "Den første vedtatte endringen i regelen, eller i en av reglene tjenesten bygger på.",
          v: (r) => r.next ?? null,
          f: (r) => (r.next == null ? "–" : say(r.next)),
        },
        {
          h: "Kroner i 2027",
          g: "Økonomi",
          n: 1,
          sv: 1,
          t: "num",
          star: 1,
          wd: 140,
          v: (r) => (r.kind === 6 ? r.o.w : null),
          f: (r) => (r.kind === 6 ? bn2(r.o.w) : "–"),
        },
        {
          h: "Kroner i 2026",
          g: "Økonomi",
          n: 1,
          sv: 1,
          t: "num",
          wd: 140,
          v: (r) => (r.kind === 6 ? r.o.b || null : null),
          f: (r) => (r.kind === 6 && r.o.b ? bn2(r.o.b) : "–"),
        },
        {
          h: "Endring fra 2026",
          g: "Økonomi",
          n: 1,
          sv: 1,
          t: "num",
          star: 1,
          wd: 130,
          v: (r) => (r.kind === 6 && r.o.b ? growth(r.o.b, r.o.w) : null),
          f: (r) => (r.kind === 6 ? (r.o.b ? sg(growth(r.o.b, r.o.w), 1) + " %" : "Nytt") : "–"),
        },
      ],
      fc = (h, f, t, wd) => ({
        h,
        g: "Tjenester",
        sv: 1,
        t,
        n: t === "num" ? 1 : undefined,
        wd,
        v: (r) => (r.f3 ? f(r.f3) : t === "num" ? null : "–"),
        f: (r) => {
          if (!r.f3) return "–";
          const x = f(r.f3);
          return typeof x === "number" ? nf(x) : x || "–";
        },
        tip: "Fra Oppgaveregisteret.",
      });
    cols.push(
      fc("Timer i året", (f) => f.hours, "num", 120),
      fc("Innsendinger i året", (f) => f.subs, "num", 140),
      fc("Sendes inn", (f) => K.kinds[f.kind][0], "cat", 150),
    );
    for (const [h, { c, by }] of M) {
      if (cols.some((q) => q.h === h)) continue;
      const q = (r) => by[r.s];
      cols.push({
        h,
        g: c.g || aspOf(c),
        n: c.n,
        wd: c.wd,
        tip: c.tip,
        star: c.star,
        ki: c.ki,
        v: (r) => (q(r) ? q(r).v(r.o) : c.n ? null : "–"),
        f: (r) => {
          const z = q(r);
          if (!z) return "–";
          const x = z.v(r.o);
          return x == null ? "–" : z.f ? z.f(r.o) : c.n ? nf(x) : x;
        },
        l: Object.values(by).some((z) => z.l) ? (r) => q(r)?.l?.(r.o) || null : undefined,
      });
    }
    const org0 = T.cols.find((c) => c.h === OCOL);
    if (org0) cols.push({ ...org0, off: 1, v: (r) => org0.v(r) });
    const pT = T.cols.find((c) => c.h === PCOL),
      pV = V.cols.find((c) => c.h === PCOL);
    cols.push({
      h: PCOL,
      g: "Hvem og hvor",
      sv: 1,
      t: "text",
      star: 1,
      wd: 170,
      tip: "Hva vi har funnet hos kommunen: nettside, skjema eller egne forskrifter.",
      v: (r) => (r.kind === 3 ? pV.v(r.o) : r.s === "tvillingen" && pT.f ? pT.f(r.o) : "–"),
    });
    cols.push({
      h: "Kilde",
      sv: 1,
      t: "text",
      v: (r) => {
        const u = r.links?.[1] || r.links?.[0];
        return u ? srcName(u) : "–";
      },
      l: (r) => r.links?.[1] || r.links?.[0] || null,
    });
    const def = new Set(ASET[""]);
    cols.forEach((c) => (c.off = def.has(c.h) ? 0 : 1));
    const L = surf("lover"),
      cnt = (rows, ...k) => rows.reduce((n, r) => n + (k.includes(r.kind) ? 1 : 0), 0);
    PARTI.departement = ["Departementer", "org"];
    PART.departement = "Alle departementene";
    for (const [nav, id] of Object.entries(ALTN)) {
      U.push({
        id,
        alt: nav,
        name: "Utvalg",
        title: "Alt som hører til det du har valgt",
        about: "Hver regel, tjeneste, budsjettpost og feil i filteret er én rad. Velg hva du vil se over tabellen.",
        src: "Lovdata, regjeringen.no, Stortinget, Oppgaveregisteret og tjenesteeierne. KI har foreslått tjenestene, temaene og feilene. Ikke kontrollert.",
        rows: R,
        kinds: AK.map((k) => [k[0], k[1]]),
        kindLabel: "Slags",
        from: L.from,
        to: L.to,
        min: L.min,
        max: L.max,
        geo: L.geo,
        cols: cols.map((c) => ({ ...c })),
        sort: cols.findIndex((c) => c.h === "Endres neste gang"),
        tree: (r) => (r.kind === 6 ? [r.o.b, r.o.w] : null),
        group: (r) =>
          S.kinds.size > 1
            ? AK[r.kind][2]
            : nav === "Tjenester"
              ? [...who(r).f][0] || "Uten tema"
              : r.dep >= 0
                ? depName(r.dep)
                : "Uten departement",
        views: [
          ["Flater", "tree", ""],
          ["Grupper", "groups", "Hver prikk er en rad i tabellen."],
          ["Fordeling", "bars", "Hvor mange rader det er av hvert slag."],
          ["Kart", "map", "Velg en kommune på kartet, så viser tabellen det som gjelder der."],
          ["Kalender", "calendar", "Når reglene ble endret."],
          ["Hvem gjør hva", "who", ""],
          [
            "Stabel",
            "stack",
            "Hver strek er en lov. Jo bredere, jo mer tekst. Hvert felt er en paragraf. Lyse er endret, grønne er nye. Gult viser til EU-regler.",
          ],
          ["Utvikling", "stream", ""],
        ],
        kpis: (rows) => {
          const kr = rows.reduce((n, r) => n + (r.kind === 6 ? r.o.w : 0), 0);
          return [
            [nf(cnt(rows, 0, 1)), "lover og forskrifter", null, "law"],
            [nf(cnt(rows, 3)), "tjenester", null, "svc"],
            [kr ? bn2(kr) : "0", "i budsjettet for 2027", null, "out"],
            [nf(cnt(rows, 7)), "feil KI har funnet", null, "in"],
            [nf(cnt(rows, 8)), "endringer på vei", null, "guide"],
          ];
        },
        facts: (r) => [
          ["Slags", AK[r.kind][0]],
          ["Departement", r.dep >= 0 ? depName(r.dep) : "–"],
          ["Kort fortalt", r.say3],
        ],
        lists: () => [],
        actions: [
          {
            id: "jan",
            name: (L2) => nf(L2.length) + (L2.length === 1 ? " regel" : " regler") + " endres innen 1. februar",
            rows: (r) => r.kind < 2 && r.next != null && r.next <= num("2027-01-31"),
            fact: (L2) => nf(L2.length) + " lover og forskrifter i utvalget har vedtatte endringer før 1. februar 2027.",
            read: "Veiledere, skjemaer og nettsider må stemme fra første dag.",
            ask: "Sjekk tjenestene og skjemaene som bygger på dem.",
          },
          {
            id: "feil",
            name: (L2) => nf(L2.length) + " feil i reglene",
            rows: (r) => r.kind === 7,
            fact: (L2) => "KI har funnet " + nf(L2.length) + " steder der en regel ser ut til å ha en feil.",
            read: "De fleste er små. Noen kan gi feil svar.",
            ask: "Åpne dem og sjekk mot teksten hos Lovdata.",
          },
          {
            id: "gamle",
            name: (L2) => nf(L2.length) + (L2.length === 1 ? " forskrift" : " forskrifter") + " er ikke endret på 30 år",
            rows: (r) => r.kind === 1 && r.changed != null && r.changed < num("1997-01-01"),
            fact: (L2) => nf(L2.length) + " forskrifter i utvalget ble laget eller sist endret før 1997.",
            read: "Noen kan være fullført eller ute av bruk. Det vet vi ikke.",
            ask: "Spør departementet hvilke som fortsatt trengs.",
          },
        ],
      });
      PART[id] = "Alt i utvalget";
      PARTI[id] = ["Utvalg", "filter"];
      NAV.find((n) => n[0] === nav)[1].push(id);
    }
    /* On the front page and in one ministry the services get the columns that say who does what */
    const at = new Map(DATA.services.map((q, i) => [q[4], V.rows[i]])),
      sv = (r) => (r.kind === 3 && r.i != null ? at.get(DATA.docs[r.i][4].split(":")[1]) : null);
    for (const s of U)
      if (s.id === "tvillingen" || s.dept)
        for (const h of ["Område", "Hvem gir den", "Utfører", "Klage til", "Tilsyn", "Viktigste lov", "Hvem er den for"]) {
          const c = V.cols.find((q) => q.h === h);
          if (c && !s.cols.some((q) => q.h === h))
            s.cols.push({
              h,
              g: "Tjenester",
              off: 1,
              wd: c.wd || 170,
              sv: 1,
              t: "text",
              tip: c.tip,
              v: (r) => {
                const q = sv(r);
                return q ? String(c.v(q) ?? "–") : "–";
              },
            });
        }
  }
  /* What the reader has narrowed the open page to, in the words of the menu in the top bar */
  const aspFilt = () => {
      const o = {};
      const f = (k, v) => {
        (o[k] ||= []).includes(v) || o[k].push(v);
      };
      for (const [k, L] of fltOn()) L.forEach((v) => f(k, v));
      if (S.dep !== "" && S.dep != null) f("dep", depName(+S.dep));
      if (S.area) f("tema", S.area);
      for (const [h, x] of Object.entries(S.cf || {}))
        if (x?.in) {
          if (h === "Departement") x.in.forEach((v) => f("dep", v));
          if (["Tema", "Område"].includes(h) && A.id !== "losninger") x.in.forEach((v) => f("tema", v));
        }
      return o;
    },
    rowsMode = () => !!ALTN[navN()] && !A.alt && !A.dept && !!surf(ALTN[navN()]) && (whoN() > 0 || Object.keys(aspFilt()).length > 0);
  async function goAlt(k) {
    const n = navN(),
      o = { ...flt(n) };
    for (const [q, L] of Object.entries(aspFilt())) o[q] = [...new Set([...(o[q] || []), ...L])];
    if (Object.keys(o).length) (store.flt ||= {})[n] = o;
    const id = ALTN[n];
    await new Promise((r) => {
      addEventListener("hashchange", () => setTimeout(r, 0), { once: true });
      location.hash = id;
    });
    S.cf = {};
    S.q = S.dep = S.area = S.only = "";
    const q = $("q");
    if (q) q.value = "";
    kindCols(k, ASET, ASRT);
    layout();
  }
  /* Which kinds of rows are shown, with the columns that belong to them */
  function kindCols(k, SET, SRT) {
    const n = A.kinds.length,
      L = k === "" ? A.kinds.map((_, i) => i) : [].concat(k).sort((a, b) => a - b),
      all = L.length === n;
    S.kinds = new Set(L);
    if (SET) {
      const H = [
        ...(all ? SET[""] : L.length === 1 ? SET[L[0]] : ["Slags", ...new Set(L.flatMap((i) => SET[i]).filter((h) => h !== "Slags"))]),
      ];
      if (S.org) H.unshift(OCOL);
      if (S.place) H.unshift(PCOL);
      const I = [...new Set(H)].map((h) => A.cols.findIndex((c) => c.h === h)).filter((i) => i >= 0);
      S.cols = new Set(I);
      S.ord = I;
      const [h, d] = SRT[all ? "" : L.length === 1 ? L[0] : ""];
      S.sort = A.cols.findIndex((c) => c.h === h);
      S.desc = !!d;
    } else {
      const F = fresh();
      S.cols = F.cols;
      S.ord = null;
      if (L.length === 1 && A.kinds[L[0]][0] === "Tjeneste") {
        const I = ["Område", "Hvem gir den", "Utfører", "Klage til", "Tilsyn", "Viktigste lov", "Hvem er den for"]
          .map((h) => A.cols.findIndex((c) => c.h === h))
          .filter((i) => i >= 0);
        S.cols = new Set(I);
        S.ord = I;
      }
      S.sort = F.sort;
      S.desc = F.desc;
    }
    shown = 60;
    $("rows").scrollTop = $("rows").scrollLeft = 0;
    apply();
    if (playing) {
      table();
      count();
    }
    aspBar();
    layout();
    keep();
  }
  const PLUR = {
    Lov: "Lover",
    Forskrift: "Forskrifter",
    Veiledning: "Veiledere",
    Tjeneste: "Tjenester",
    Skjema: "Skjemaer",
    Løsning: "Løsninger",
    Penger: "Penger",
    Budsjettkapittel: "Penger",
  };
  function kindChips(b) {
    b.className = "mk";
    const N = A.kinds.map(() => 0),
      any = { role: "kind" };
    for (const r of A.rows) if (N[r.kind] != null && through(r, any)) N[r.kind]++;
    const all = A.kinds.every((_, i) => S.kinds.has(i)),
      on = (i) => !all && S.kinds.has(i),
      go = (k) => (A.alt ? kindCols(k, ASET, ASRT) : kindCols(k)),
      tog = (i) => {
        if (all) return go(i);
        const L = [...S.kinds],
          Q = on(i) ? L.filter((x) => x !== i) : [...L, i];
        go(!Q.length || Q.length === A.kinds.length ? "" : Q);
      };
    b.replaceChildren(
      el("button", { type: "button", class: "chip", "aria-pressed": all, style: "--c:var(--accent)", onclick: () => go("") }, "Alt"),
      ...A.kinds
        .map((k, i) =>
          N[i] || on(i)
            ? el(
                "button",
                {
                  type: "button",
                  class: "chip",
                  "aria-pressed": on(i),
                  style: "--c:var(--" + k[1] + ")",
                  title:
                    { 7: "Feil KI har funnet i reglene", 8: "Vedtatte endringer, lovforslag og nye EU-regler" }[A.alt ? i : -1] || null,
                  onclick: () => tog(i),
                },
                (A.alt ? AK[i][2] : PLUR[k[0]] || k[0]) + " ",
                el("small", {}, nf(N[i])),
              )
            : null,
        )
        .filter(Boolean),
    );
  }
  const ALTW = () => {
    const k = vis[0]?.kind;
    return k === 3
      ? "Flaten er hvor mange regler som styrer tjenesten."
      : k === 4
        ? "Flaten er timer i året for dem som fyller ut."
        : k < 3
          ? "Flaten er hvor mye som bygger på den."
          : "Alle er like store her.";
  };
  function altChips(b) {
    b.className = "mk";
    b.replaceChildren(
      el("button", { type: "button", class: "chip", "aria-pressed": "true", style: "--c:var(--accent)" }, (PARTI[A.id] || [A.name])[0]),
      ...AK.map((k, i) =>
        PARTI[A.id]?.[0] === k[2]
          ? null
          : el(
              "button",
              {
                type: "button",
                class: "chip",
                "aria-pressed": "false",
                style: "--c:var(--" + k[1] + ")",
                title: "Se hver rad som hører til filteret",
                onclick: () => goAlt(i),
              },
              k[2],
            ),
      ).filter(Boolean),
    );
  }
  /* ---- Bills before Stortinget, among the changes. Each is a line from the day it was put forward to its next deadline. ---- */
  const BSTEP = { Lovforslag: "Lagt fram", Komitebehandling: "I komité", Stortinget: "Til debatt" },
    BEV = {
      FREMSATT: "Lagt fram",
      HOERFRIST: "Frist for å bli hørt",
      HOER: "Høring",
      AVGFRIST: "Komiteen ferdig",
      PLBEHS: "Behandles i salen",
    },
    billN = (n) => {
      const k = n.replace(/\s+/g, " ").trim(),
        m = /^Representantforslag .*? og [^,]*? om (.*)$/.exec(k) || /^Representantforslag .*? om (.*)$/.exec(k),
        t = (m ? m[1] : k).replace(/ og samtykke til godkjenning av .*$/, "");
      return t.charAt(0).toUpperCase() + t.slice(1);
    };
  function addBills() {
    const Z = surf("stortinget"),
      E = surf("lovendringer"),
      nz = (x) => x.replace(/\s+/g, " ").trim(),
      by = new Map(Z.rows.map((r, k) => [nz(r.name), [r, k]])),
      laws = laws0()
        .filter((i) => !isAmend(i))
        .map((i) => [i, lawN2(DATA.docs[i][0]).toLowerCase()])
        .filter((x) => x[1].length > 7 && (/(loven|lova)$/.test(x[1]) || /^lov om .{8}/.test(x[1])));
    for (const r of E.rows) {
      if (!r.wait || r.kind !== 3) continue;
      const h = by.get(nz(r.name));
      if (!h) continue;
      const [o, k] = h,
        t = " " + nz(r.name).toLowerCase() + " ";
      r.bill = o;
      r.spec = { t: "bill", k };
      r.base = laws
        .filter(([, w]) => {
          const i = t.indexOf(w);
          return i > 0 && !/[a-zæøå-]/.test(t[i - 1]) && !/[a-zæøå]/.test(t[i + w.length] || " ");
        })
        .map((x) => x[0]);
      r.dep = r.base.length ? DATA.docs[r.base[0]][2] : -1;
      r.what = "Lovforslag: " + (BSTEP[o.st] || o.st).toLowerCase();
      r.links = o.links;
      r.ref = o.ref;
      r.due = o.next ? o.next[1] : null;
      r.hits = r.due != null ? [r.due] : [];
    }
    const G = "Lover",
      ev = (r) => r.bill?.next,
      wh = (e) => BEV[e[0]] || e[2];
    E.cols.push(
      { h: "Steg i Stortinget", g: G, off: 1, sv: 1, t: "cat", wd: 150, v: (r) => (r.bill ? BSTEP[r.bill.st] || r.bill.st : "–") },
      {
        h: "Det neste som skjer",
        g: G,
        off: 1,
        sv: 1,
        t: "cat",
        wd: 190,
        v: (r) => (r.bill ? (ev(r) ? wh(ev(r)) : "Ingen dato satt") : "–"),
      },
      {
        h: "Neste dato",
        g: G,
        off: 1,
        n: 1,
        sv: 1,
        t: "day",
        wd: 130,
        v: (r) => r.due ?? null,
        f: (r) => (r.due == null ? "–" : say(r.due)),
      },
      {
        h: "Endrer",
        g: G,
        off: 1,
        sv: 1,
        t: "text",
        wd: 220,
        tip: "Lovene som er nevnt i tittelen på forslaget. Funnet av et program.",
        v: (r) => (r.bill ? r.base.map((i) => lawN2(DATA.docs[i][0])).join(", ") || "Ny lov eller ikke nevnt" : "–"),
      },
      {
        h: "Kan angå kommuner",
        g: "Demografi",
        off: 1,
        sv: 1,
        t: "cat",
        wd: 140,
        tip: "Et program har funnet ord om kommuner i forslaget.",
        v: (r) => (r.bill ? (r.bill.kom ? "Ja" : "–") : "–"),
      },
      {
        h: "Fremmet av",
        g: G,
        off: 1,
        sv: 1,
        t: "cat",
        wd: 170,
        v: (r) => (r.bill ? (r.bill.kind ? "Stortingsrepresentanter" : "Regjeringen") : "–"),
      },
      { h: "Nummer i Stortinget", g: G, off: 1, sv: 1, t: "text", wd: 190, v: (r) => (r.bill ? r.bill.ref : "–") },
    );
    const kp = E.kpis,
      fc = E.facts,
      ls = E.lists;
    E.kpis = (rows, q) => (S.kinds.size === 1 && S.kinds.has(3) ? Z.kpis(rows.filter((r) => r.bill).map((r) => r.bill)) : kp(rows, q));
    E.facts = (r) => (r.bill ? Z.facts(r.bill) : fc(r));
    E.lists = (r) => (r.bill ? [["Lover den nevner", r.base.map((i) => surf("tvillingen").rows[i])]] : ls(r));
    E.src += " Stortingets åpne data.";
    for (const a of Z.actions) E.actions.push({ ...a, id: "b-" + a.id, rows: (r) => !!r.bill && a.rows(r.bill) });
    E.views.push(["Lovforslag", "bills", ""]);
    QS.lovendringer.splice(1, 0, {
      id: "forslag",
      n: "Lovforslag",
      t: "Hvilke lovforslag kan du fortsatt påvirke?",
      who: "Folkevalgte, kommuner og organisasjoner",
      a: "Forslagene som ligger i Stortinget nå, med neste frist. Etter høringen er det vanskeligere å bli hørt.",
      view: "Lovforslag",
      kinds: ["Forslag i Stortinget"],
      span: ["2026-12-28", "2027-06-30"],
      sort: "Neste dato",
      asc: 1,
      cols: ["Steg i Stortinget", "Det neste som skjer", "Neste dato", "Endrer", "Kan angå kommuner", "Fremmet av", "Departement"],
      act: ["b-horing", "b-snart", "b-kom"],
    });
    QI.lovendringer.forslag = ["Forslag", "org"];
    const n = NAV.find((n) => n[0] === "Lovverk")[1];
    n.splice(n.indexOf("stortinget"), 1);
    if (store.last?.Lovverk === "stortinget") delete store.last.Lovverk;
  }
  /* The picture of them: one line each, today as a line down through all */
  function drawBills() {
    let L = surf("lovendringer")
        .rows.filter((r) => r.bill && (!vis.some((v) => v.bill) || vis.includes(r)))
        .sort((a, b) => (a.due ?? 1e9) - (b.due ?? 1e9) || a.bill.ev[0][1] - b.bill.ev[0][1]),
      sm = W < 700,
      all = L.length;
    if (sm) L = L.filter((r) => r.due != null).slice(0, 12);
    const x0 = sm ? 14 : Math.min(470, W * 0.36),
      x1 = W - (sm ? 14 : 205),
      top = sm ? 128 : 96,
      rh = Math.min(sm ? 46 : 42, (H - top - 34) / Math.max(1, L.length)),
      d0 = Math.min(...L.flatMap((r) => r.bill.ev.map((e) => e[1])), TODAY - 60),
      d1 = Math.max(...L.flatMap((r) => r.bill.ev.map((e) => e[1])), TODAY + 60) + 6,
      X = (d) => x0 + ((d - d0) / (d1 - d0)) * (x1 - x0),
      end = top + rh * L.length;
    $("say").replaceChildren(
      el("b", {}, nf(all) + " lovforslag i Stortinget"),
      nf(L.filter((r) => r.due != null).length) +
        " har en dato foran seg. Den tykke delen er tiden som er igjen." +
        (sm && L.length < all ? " Resten står i tabellen." : ""),
    );
    for (let d = new Date(T0 + d0 * 864e5), y = d.getUTCFullYear(), m = d.getUTCMonth() + 1; ; m++) {
      const t = num(new Date(Date.UTC(y, m, 1)).toISOString().slice(0, 10));
      if (t > d1) break;
      const q = new Date(T0 + t * 864e5);
      g.fillStyle = C.line;
      g.globalAlpha = 0.6;
      g.fillRect(X(t), top - 4, 1, end - top + 8);
      g.globalAlpha = 1;
      write(M[q.getUTCMonth()].slice(0, 3) + (q.getUTCMonth() === 0 ? " " + q.getUTCFullYear() : ""), X(t) + 4, end + 20, {
        z: 12.5,
        soft: 1,
      });
    }
    L.forEach((r, i) => {
      const o = r.bill,
        y = top + rh * (i + 0.5) + (sm ? 6 : 0),
        c = o.kind ? C.svc : C.law,
        on = sel === r || hot === r,
        a = X(o.ev[0][1]),
        b = r.due != null ? X(o.ev.at(-1)[1]) : X(TODAY);
      if (on) {
        g.fillStyle = rgba(C.accent, 0.14);
        g.fillRect(6, y - rh / 2 - (sm ? 6 : 0), W - 12, rh);
      }
      g.lineCap = "round";
      g.strokeStyle = rgba(c, 0.45);
      g.lineWidth = 2;
      g.beginPath();
      g.moveTo(a, y);
      g.lineTo(Math.min(b, X(TODAY)), y);
      g.stroke();
      if (r.due != null) {
        g.strokeStyle = c;
        g.lineWidth = 5;
        g.beginPath();
        g.moveTo(X(TODAY), y);
        g.lineTo(b, y);
        g.stroke();
      }
      g.lineCap = "butt";
      parSign(a, y, 14, c);
      for (const e of o.ev) {
        if (e[1] < TODAY || e === o.ev[0]) continue;
        const x = X(e[1]);
        g.fillStyle = e[0].startsWith("HOER") ? C.guide : C.stage;
        g.strokeStyle = e[0].startsWith("HOER") ? C.guide : c;
        g.lineWidth = 2;
        g.beginPath();
        g.arc(x, y, 5, 0, 7);
        g.fill();
        g.stroke();
      }
      const w =
        r.due != null
          ? (o.ev.at(-1)[1] > r.due ? "Neste: " + (BEV[o.next[0]] || "").toLowerCase() : BEV[o.next[0]] || "") +
            " " +
            say(r.due)
              .replace(/ \d{4}$/, "")
              .replace(/ \(.*/, "")
          : "Ingen dato satt";
      if (sm)
        (write(billN(r.name), 14, y - 9, { z: 12, b: on, w: W - 96 }),
          write(say(r.due).replace(/ \d{4}$/, ""), W - 14, y - 9, { z: 12, al: "right", soft: 1 }));
      else write(billN(r.name), x0 - 16, y + 4.5, { al: "right", z: rh > 26 ? 13.5 : 12.5, b: on, w: x0 - 30 });
      const lx = (r.due != null ? b : X(TODAY)) + 12;
      if (!sm) {
        g.font = "400 12.5px system-ui,sans-serif";
        const tw = g.measureText(w).width;
        write(w, Math.min(lx, W - tw - 6), y + 4.5, { z: 12.5, soft: r.due == null, halo: C.stage });
      }
      hitsX.push([6, y - rh / 2 - (sm ? 6 : 0), W - 12, rh, r]);
    });
    const tx = X(TODAY);
    g.fillStyle = C.ink;
    g.globalAlpha = 0.75;
    g.fillRect(tx, top - 6, 1.5, end - top + 10);
    g.globalAlpha = 1;
    write("I dag", tx, top - 11, { al: "center", z: 12.5, b: 1, halo: C.stage });
    if (!sm) {
      let x = W - ($("views").offsetWidth || 170) - 430;
      if (x > x0 - 60)
        for (const [w, c] of [
          ["Fra regjeringen", C.law],
          ["Fra representanter", C.svc],
          ["Høring", C.guide],
        ]) {
          g.fillStyle = c;
          g.beginPath();
          g.arc(x, 30, 5, 0, 7);
          g.fill();
          write(w, x + 10, 34.5, { z: 12.5, soft: 1 });
          x += w.length * 6.6 + 34;
        }
    }
  }
  /* ---- About the project, the data, how to contribute and who to write to, in one window. And the reader's report. ---- */
  const REPO2 = "https://github.com/yazzamanz/opengovernancelab",
    LINKIN = "https://www.linkedin.com/in/danielsenconsulting",
    OMAIL = "DanielsenDigital@gmail.com",
    LIVE = "https://forvaltningstvilling.no";
  const SRC2 = [
    [
      "Lovdata",
      "https://lovdata.no/",
      "Gjeldende lover og sentrale forskrifter, fra de åpne filene, og lokale forskrifter i Norsk Lovtidend",
    ],
    ["Stortinget", "https://data.stortinget.no/", "Lovforslag, vedtak og statsbudsjettet for 2027"],
    ["regjeringen.no", "https://www.regjeringen.no/", "Rundskriv og veiledning"],
    ["EUR-Lex", "https://eur-lex.europa.eu/", "EU-regler fra 2024 til nå"],
    ["SSB", "https://www.ssb.no/statbank", "Folketall, framskrivinger, kommunenes økonomi og tjenester"],
    ["DFØ", "https://statsregnskapet.dfo.no/", "Statsregnskapet fra 2014"],
    ["Brønnøysundregistrene", "https://data.brreg.no/", "Skjemaer og timer i året, fra Oppgaveregisteret"],
    ["Kartverket og Geonorge", "https://www.geonorge.no/", "Kart, grenser og grunnkretser"],
    ["NVE", "https://www.nve.no/", "Flom, skred, kvikkleire og kraft"],
    ["Energy-Charts", "https://www.energy-charts.info/", "Målt strøm til og fra utlandet, samlet av Fraunhofer ISE fra ENTSO-E"],
    ["DSB", "https://www.dsb.no/", "Brannstasjoner, tilfluktsrom og kommunenes svar om beredskap"],
    ["Utdanningsdirektoratet", "https://www.udir.no/", "Skoler og barnehager"],
    ["Folkehelseinstituttet", "https://www.fhi.no/", "Folkehelse i kommunene"],
  ];
  const OMT = [
    ["prosjekt", "Prosjektet"],
    ["data", "Dataene"],
    ["bidra", "Bidra"],
    ["kontakt", "Kontakt"],
  ];
  function omBody(t) {
    const p = (...x) => el("p", {}, x),
      ul = (L) =>
        el(
          "ul",
          {},
          L.filter(Boolean).map((x) => el("li", {}, x)),
        ),
      b = (w) => el("b", {}, w),
      h = (w) => el("h3", {}, w),
      fb = (w) => el("button", { type: "button", class: "lnk", onclick: () => feedback() }, w),
      D = DATA.docs,
      cnt = (k) => D.reduce((n, d) => n + (d[1] === k ? 1 : 0), 0);
    if (t === "prosjekt")
      return [
        p(
          "Forvaltningstvilling Norge er en digital tvilling av norsk forvaltning. Den viser hvordan lover, tjenester, penger og myndigheter henger sammen, og hva som kan bli berørt når noe endres.",
        ),
        h("Hvorfor"),
        p(
          "Beslutninger i det offentlige treffer på tvers av fag, sektorer og forvaltningsnivåer. Oversikten er spredt på mange kilder, og få har tid til å lese alle. Kunstig intelligens gjør det mulig å lese dem samlet. Prosjektet viser hvordan teknologien kan gi folkevalgte, forvaltning og innbyggere et bedre grunnlag for å diskutere og bestemme.",
        ),
        h("Prinsipper"),
        ul([
          [b("Mennesker bestemmer. "), "KI analyserer, stiller spørsmål og foreslår. Den avgjør ingenting."],
          [b("Kildene er synlige. "), "Tall og regler lenker til stedet de kommer fra."],
          [b("KI er merket. "), "Tekst og koblinger laget av KI har et eget merke og er ikke kontrollert av fagfolk."],
          [b("Alt er åpent. "), "Koden og metodene kan leses, kontrolleres og brukes av alle."],
        ]),
        h("Hvem står bak"),
        p(
          "Prosjektet er startet og eies av Jan Eivind Raa Danielsen, Senior Principal Advisor i Cognite, med mange års erfaring med digitale tvillinger i industrien. Det er et privat initiativ under navnet Open Governance Lab. Utviklingen gjøres sammen med et lag av KI-agenter, der én bygger, én tester og én utformer flatene.",
        ),
        h("Status"),
        p(
          "Dette er en betaversjon. Ingen jurist har kontrollert innholdet, og løsningen er ikke prøvd ut med kommuner og departementer ennå. En ferdig versjon er planlagt til andre halvår 2027.",
        ),
        p(
          "Løsningen er ikke en offentlig tjeneste, og ingen myndighet står bak innholdet. SIM Norge og forslagene fra KI bygger på antakelser og uttrykker en retning. De er ikke en prognose eller en fasit.",
        ),
        el(
          "div",
          { class: "acts" },
          out(REPO2, "Koden på GitHub"),
          out(REPO2 + "/blob/main/Lovgraf_Norge_Digdir_Strategi.pdf", "Forslaget til Digdir, mars 2026 (PDF)"),
          out("https://www.youtube.com/watch?v=VBG6SRoD7wg", "Video om Jan Eivind, fra Cognite"),
        ),
      ];
    if (t === "data")
      return [
        p(
          "Alt innhold bygger på åpne kilder, hentet i desember 2026. Opplysningene oppdateres når en ny versjon legges ut, ikke fortløpende.",
        ),
        el(
          "ul",
          { class: "omn" },
          [
            [nf(cnt(0)), "lover"],
            [nf(cnt(1)), "sentrale forskrifter"],
            [nf(DATA.services.length), "offentlige tjenester"],
            [nf(cnt(4)), "skjemaer"],
            [nf(DATA.kom.rows.length), "kommuner"],
            [nf(DATA.eu.length), "EU-regler som venter"],
          ].map(([a, w]) => el("li", {}, el("b", {}, a), el("span", {}, w))),
        ),
        h("Slik leser du merkene"),
        ul([
          ["Det som ikke har noe merke, er lest fra kilden eller talt opp fra den."],
          [
            el("span", { class: "omk" }, kib("Slik ser merket ut. Trykk på det der det står, for å se hva KI har gjort.")),
            "betyr at KI har skrevet, koblet eller foreslått noe. Det er ikke kontrollert av fagfolk.",
          ],
          ["«Ikke funnet» betyr at vi ikke har funnet opplysningen. Det betyr ikke at den mangler."],
        ]),
        h("Kilder"),
        el(
          "ul",
          { class: "oms" },
          SRC2.map(([n, u, w]) => el("li", {}, out(u, n), el("span", { class: "soft" }, w))),
        ),
        p("Flere kilder brukes på enkelte flater. De står under «Kilder og forbehold» og i detaljene for hver rad."),
        h("Forbehold"),
        ul([
          "Bare gjeldende lover og sentrale forskrifter er med. At et dokument mangler her, betyr ikke at det er opphevet.",
          "Innholdet er ikke juridisk rådgivning. Les alltid regelen hos Lovdata før du bruker den.",
          "Hver kilde har egne vilkår for bruk. Koden har lisensen Apache 2.0.",
          "Privatpersoner navngis ikke. Representanter på Stortinget står bare med navn når det er en del av tittelen på en sak.",
        ]),
        el("div", { class: "acts" }, fb("Meld fra om en feil i dataene")),
      ];
    if (t === "bidra")
      return [
        p("Prosjektet blir bedre når flere bruker det, stiller spørsmål og retter opp. Du trenger ikke kunne programmere for å bidra."),
        h("Meld fra"),
        p(
          "Har du funnet en feil, eller har du et forslag? ",
          fb("Skriv en tilbakemelding"),
          ". Du trenger ingen konto. Gjelder det innholdet, legger du ved en lenke til kilden som viser hva som er riktig.",
        ),
        h("Del fagkunnskapen din"),
        p(
          "Koblingene mellom lover, tjenester og ansvar er foreslått av KI. Kjenner du et fagområde, er en gjennomgang av dem svært verdifull. Velg «Faglig vurdering» i skjemaet, eller ta kontakt.",
        ),
        h("Bidra med kode"),
        ul([
          [
            "Se ",
            out(REPO2 + "/issues", "åpne oppgaver"),
            ". De som er merket ",
            out(REPO2 + "/issues?q=is%3Aissue+is%3Aopen+label%3Aagent-ready", "agent-ready"),
            ", er klare til å tas.",
          ],
          [
            "Les ",
            out(REPO2 + "/blob/main/CONTRIBUTING.md", "hvordan du bidrar"),
            ". Bruker du en kodeagent, leser den ",
            out(REPO2 + "/blob/main/AGENTS.md", "AGENTS.md"),
            ".",
          ],
          "Lever endringen som en pull request. Alle endringer blir lest og testet før de tas inn.",
        ]),
        h("Bruk det selv"),
        p(
          "Koden kan brukes, endres og deles, også i egne produkter, under lisensen ",
          out(REPO2 + "/blob/main/LICENSE", "Apache 2.0"),
          ".",
        ),
      ];
    return [
      p("Ta gjerne kontakt om samarbeid, foredrag, pilotprosjekter eller spørsmål om innholdet."),
      el(
        "div",
        { class: "omc" },
        [
          [
            "send",
            "E-post",
            el("a", { href: "mailto:" + OMAIL }, OMAIL),
            el(
              "button",
              {
                type: "button",
                class: "btn",
                onclick: async (e) => {
                  const k = e.currentTarget;
                  try {
                    await navigator.clipboard.writeText(OMAIL);
                    k.textContent = "Kopiert";
                  } catch {
                    k.textContent = "Marker og kopier";
                  }
                },
              },
              "Kopier",
            ),
          ],
          ["aud", "LinkedIn", out(LINKIN, "Jan Eivind Raa Danielsen")],
          ["insta", "Instagram", out("https://www.instagram.com/yazzamanz/", "@yazzamanz")],
          ["link", "GitHub", out(REPO2, "yazzamanz/opengovernancelab")],
        ].map(([i, w, ...x]) => el("div", {}, ico(i, 18), el("span", { class: "soft" }, w), ...x)),
      ),
      p("Gjelder det en feil eller et forslag, er ", fb("tilbakemeldingsskjemaet"), " raskest. Da kan saken følges."),
    ];
  }
  function omOpen(t = "prosjekt") {
    const D = $("omd"),
      box = el("div", { class: "omb" }, ...omBody(t));
    D.replaceChildren(
      el(
        "header",
        {},
        el("h2", { id: "omh" }, "Forvaltningstvilling Norge"),
        el("button", { type: "button", class: "btn", onclick: () => D.close() }, "Lukk"),
      ),
      el(
        "div",
        { class: "sdn", role: "group", "aria-label": "Deler" },
        OMT.map(([k, w]) =>
          el(
            "button",
            {
              type: "button",
              "aria-pressed": k === t,
              "data-o": k,
              onclick: () => {
                omOpen(k);
                D.querySelector("[data-o=" + k + "]").focus();
              },
            },
            w,
          ),
        ),
      ),
      box,
      t === "kontakt"
        ? ""
        : el(
            "footer",
            {},
            kib("KI har skrevet teksten på oppdrag fra prosjekteieren. Modell: Claude Opus 5.6. Ikke validert."),
            el("span", { class: "soft" }, "Skrevet av KI 28. desember 2026. Ikke validert."),
          ),
    );
    D.setAttribute("aria-labelledby", "omh");
    if (!D.open) D.showModal();
    box.scrollTop = 0;
  }
  /* The same questions as the form on the live site. On that address it sends; anywhere else it hands the text over. */
  const FKIND = [
    ["feil", "Noe i innholdet er feil", 1],
    ["teknisk", "Noe virker ikke"],
    ["forslag", "Forslag til forbedring"],
    ["ide", "Idé til ny bruk"],
    ["vurdering", "Faglig vurdering av noe KI har laget", 1],
    ["kilde", "Tips om en kilde fra en kommune", 1],
    ["annet", "Annet, eller et spørsmål"],
  ];
  function feedback() {
    $("omd").open && $("omd").close();
    const D = $("fbd"),
      st = (feedback.st ||= { kind: "feil", message: "", source: "", says: "" }),
      res = el("p", { class: "res", role: "status" }),
      need = () => FKIND.find((k) => k[0] === st.kind)[2],
      src = el(
        "div",
        { class: "fbs" },
        el("label", { for: "fbu" }, "Lenke til kilden"),
        el("input", {
          class: "f",
          type: "url",
          id: "fbu",
          maxlength: 1000,
          placeholder: "https://",
          value: st.source,
          oninput: (e) => (st.source = e.target.value),
        }),
        el("label", { for: "fby" }, "Hva sier kilden, og hvor står det?"),
        el("textarea", { class: "f", id: "fby", rows: 2, maxlength: 1500, oninput: (e) => (st.says = e.target.value) }, st.says),
        el("p", { class: "soft" }, "Vi endrer ikke innholdet uten en kilde som viser hva som er riktig."),
      ),
      sync = () => {
        src.hidden = !need();
        $("fbu") && ($("fbu").required = $("fby").required = !!need());
      },
      where =
        (PARTI[A.id]?.[0] || A.name) + (sel ? ": " + sel.name.slice(0, 90) : "") + (store.lock ? " (" + komName(store.lock) + ")" : "");
    const form = el(
      "form",
      {
        onsubmit: async (e) => {
          e.preventDefault();
          const live = location.hostname.replace(/^www\./, "") === "forvaltningstvilling.no",
            rep = {
              kind: st.kind,
              area: "",
              message: st.message,
              website: form.elements.website.value,
              page: "#" + location.hash.slice(1, 80),
              view: where,
              build: "",
              ...(need() ? { source: st.source, says: st.says } : {}),
              ...(store.lock ? { kommune: store.lock } : {}),
            },
            go = form.querySelector("[type=submit]");
          if (live) {
            go.disabled = true;
            res.textContent = "Sender …";
            try {
              const r = await fetch("/api/feedback", {
                  method: "POST",
                  headers: { "content-type": "application/json" },
                  body: JSON.stringify(rep),
                }),
                q = await r.json();
              if (r.status === 201) {
                st.message = st.source = st.says = "";
                form.reset();
                res.replaceChildren("Takk. Meldingen er lagt inn som ", out(q.url, "sak " + q.number + " på GitHub"), ".");
                return;
              }
              if (r.status === 400) {
                res.textContent = q.error || "Meldingen ble ikke tatt imot.";
                return;
              }
            } catch {
            } finally {
              go.disabled = false;
            }
          }
          const txt =
              FKIND.find((k) => k[0] === st.kind)[1] +
              "\nSide: " +
              where +
              (need() ? "\nKilde: " + st.source + "\nKilden sier: " + st.says : "") +
              "\n\n" +
              st.message,
            ta = el("textarea", { class: "f", rows: 5, readonly: "", "aria-label": "Teksten din" }, txt);
          let ok = false;
          try {
            await navigator.clipboard.writeText(txt);
            ok = true;
          } catch {}
          res.replaceChildren(
            el("b", {}, live ? "Meldingen kunne ikke sendes nå. " : "Prototypen kan ikke sende selv. "),
            ok
              ? "Teksten er kopiert. Lim den inn i skjemaet på nettstedet, så er den sendt."
              : "Kopier teksten under, og lim den inn i skjemaet på nettstedet.",
            ok ? "" : ta,
            el(
              "span",
              { class: "acts" },
              out(LIVE + "/#feedback", "Åpne skjemaet"),
              out(
                REPO2 +
                  "/issues/new?labels=feedback&title=" +
                  encodeURIComponent("[Portalen] " + st.message.replace(/\s+/g, " ").slice(0, 70)) +
                  "&body=" +
                  encodeURIComponent(txt.slice(0, 5000)),
                "Eller send på GitHub (krever konto)",
              ),
            ),
          );
        },
      },
      el(
        "p",
        { class: "fbn" },
        "Meldingen blir en ",
        el("b", {}, "offentlig"),
        " sak på GitHub. Ikke skriv navn, kontaktopplysninger eller andre personopplysninger.",
      ),
      el(
        "fieldset",
        {},
        el("legend", {}, "Hva gjelder det?"),
        FKIND.map(([k, w]) =>
          el(
            "label",
            {},
            el("input", {
              type: "radio",
              name: "kind",
              value: k,
              checked: st.kind === k ? "" : null,
              onchange: () => {
                st.kind = k;
                sync();
              },
            }),
            el("span", {}, w),
          ),
        ),
      ),
      el("label", { for: "fbm" }, "Beskriv det med egne ord"),
      el(
        "textarea",
        { class: "f", id: "fbm", rows: 4, maxlength: 4000, required: "", oninput: (e) => (st.message = e.target.value) },
        st.message,
      ),
      src,
      el("input", { type: "text", name: "website", tabindex: -1, autocomplete: "off", "aria-hidden": "true", class: "trap" }),
      el("p", { class: "soft" }, "Du skriver fra: " + where),
      el("div", { class: "acts" }, el("button", { type: "submit", class: "pri" }, "Send inn")),
      res,
    );
    D.replaceChildren(
      el(
        "header",
        {},
        el("h2", { id: "fbh" }, "Tilbakemelding"),
        el("button", { type: "button", class: "btn", onclick: () => D.close() }, "Lukk"),
      ),
      el("div", { class: "omb" }, form),
    );
    D.setAttribute("aria-labelledby", "fbh");
    D.showModal();
    sync();
    $("fbm").focus();
  }
  for (const i of ["omd", "fbd"])
    $(i).addEventListener("click", (e) => {
      if (e.target === $(i)) $(i).close();
    });
  /* ---- Power across the border: what each link carries now, the last week and every month since 2015. Out is blue, in is orange. ---- */
  const KAP = () => LAG.kabel?.links || [],
    kTime = () => {
      const d = new Date(LAG.kabel.t);
      return d
        .toLocaleString("nb-NO", { timeZone: "Europe/Oslo", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" })
        .replace(" kl. ", " kl. ");
    },
    kDir = (v) => (Math.abs(v) < 1 ? "står stille" : v > 0 ? "ut av Norge" : "inn til Norge"),
    kCol = (v) => (Math.abs(v) < 1 ? C.mute : v > 0 ? C.accent : C.svc),
    sumY = (l, y, j) => l.m.slice((y - 2015) * 12, (y - 2015) * 12 + 12).reduce((n, x) => n + (x ? x[j] : 0), 0),
    kNow = () => S.t >= TODAY - 3 && !playing,
    kMon = () => {
      const d = new Date(T0 + S.t * 864e5);
      return (d.getUTCFullYear() - 2015) * 12 + d.getUTCMonth();
    };
  /* The mean flow in MW at the time the page stands on: the newest measurement today, else that month */
  function kVal(l) {
    if (kNow()) return { v: l.now, w: nf(Math.abs(l.now)) + " MW" + (Math.abs(l.now) < 1 ? "" : l.now > 0 ? " ut" : " inn") };
    const i = kMon(),
      m = l.m[i];
    if (!m) return null;
    const net = m[0] - m[1],
      days = new Date(Date.UTC(2015, i + 1, 0)).getUTCDate();
    return { v: (net * 1000) / days / 24, w: nf(Math.abs(net), Math.abs(net) < 10 ? 1 : 0) + " GWh " + (net >= 0 ? "ut" : "inn") };
  }
  function kLoad(raw) {
    LAG.kabel.t = raw.t;
    LAG.kabel.h0 = raw.h0;
    LAG.kabel.links = raw.links;
    const L = [];
    for (const l of raw.links) {
      const o = { k: "kabel", kab: l, name: l.name + ", " + l.land };
      l.pts = l.p.map((p) => {
        const q = [];
        for (let i = 0; i < p.length; i += 2) q.push([p[i], p[i + 1]]);
        if (q.length < 3) return q;
        const out3 = [];
        for (let i = 0; i < q.length - 1; i++) {
          const a = q[Math.max(0, i - 1)],
            b = q[i],
            c = q[i + 1],
            d = q[Math.min(q.length - 1, i + 2)];
          for (let j = 0; j < 10; j++) {
            const t = j / 10,
              t2 = t * t,
              t3 = t2 * t;
            out3.push(
              [0, 1].map(
                (z) =>
                  0.5 *
                  (2 * b[z] + (c[z] - a[z]) * t + (2 * a[z] - 5 * b[z] + 4 * c[z] - d[z]) * t2 + (3 * b[z] - a[z] - 3 * c[z] + d[z]) * t3),
              ),
            );
          }
        }
        out3.push(q.at(-1));
        return out3;
      });
      for (const p of l.pts)
        p.forEach((q, i) => {
          if (p.length < 4 || i % 2 === 0) L.push({ ...o, x: q[0], y: q[1], q: 7 });
        });
    }
    return L;
  }
  let kabMoves = false;
  function drawKabel(c, rect, now, taken) {
    const X2 = (x) => c.x + x * c.k,
      Y2 = (y) => c.y - y * c.k;
    g.save();
    g.setTransform(DPR, 0, 0, DPR, 0, 0);
    g.beginPath();
    g.rect(...rect);
    g.clip();
    g.lineCap = g.lineJoin = "round";
    for (const l of KAP()) {
      const z = kVal(l),
        v = z?.v || 0,
        many2 = l.pts.length > 1,
        w = z ? 1.6 + Math.sqrt(Math.abs(v)) / 6.2 / (many2 ? 1.7 : 1) : 1,
        col = z ? kCol(v) : C.mute,
        on = osel?.kab === l;
      for (const P of l.pts) {
        const Q = P.map(([x, y]) => [X2(x), Y2(y)]),
          path = () => {
            g.beginPath();
            Q.forEach((q, i) => (i ? g.lineTo(...q) : g.moveTo(...q)));
          };
        g.strokeStyle = C.stage;
        g.globalAlpha = 0.75;
        g.lineWidth = w + 3.5;
        path();
        g.stroke();
        if (on) {
          g.strokeStyle = C.ink;
          g.globalAlpha = 1;
          g.lineWidth = w + 3;
          path();
          g.stroke();
        }
        g.strokeStyle = col;
        g.globalAlpha = z ? 0.62 : 0.35;
        g.lineWidth = w;
        if (!z) g.setLineDash([3, 6]);
        path();
        g.stroke();
        g.setLineDash([]);
        g.globalAlpha = 1;
        if (z && Math.abs(v) >= 1) {
          const seg = [0];
          for (let i = 1; i < Q.length; i++) seg.push(seg[i - 1] + Math.hypot(Q[i][0] - Q[i - 1][0], Q[i][1] - Q[i - 1][1]));
          const len = seg.at(-1),
            gap = Math.max(16, Math.min(26, len / 3)),
            sp = calm ? 0 : 8 + (Math.abs(v) / l.cap[v > 0 ? 0 : 1]) * 34,
            off = ((now / 1000) * sp) % gap,
            r = Math.max(1.7, Math.min(3.4, w * 0.36));
          g.fillStyle = C.shine;
          for (let d = off; d < len; d += gap) {
            const D = v > 0 ? d : len - d;
            let i = 1;
            while (i < seg.length - 1 && seg[i] < D) i++;
            const f = (D - seg[i - 1]) / (seg[i] - seg[i - 1] || 1),
              x = Q[i - 1][0] + (Q[i][0] - Q[i - 1][0]) * f,
              y = Q[i - 1][1] + (Q[i][1] - Q[i - 1][1]) * f,
              a = Math.atan2(Q[i][1] - Q[i - 1][1], Q[i][0] - Q[i - 1][0]) + (v > 0 ? 0 : Math.PI);
            g.beginPath();
            g.moveTo(x + r * 1.5 * Math.cos(a), y + r * 1.5 * Math.sin(a));
            g.lineTo(x + r * Math.cos(a + 2.4), y + r * Math.sin(a + 2.4));
            g.lineTo(x + r * Math.cos(a - 2.4), y + r * Math.sin(a - 2.4));
            g.fill();
          }
        }
      }
      g.fillStyle = col;
      for (const P of l.pts) {
        const e = P.at(-1);
        g.beginPath();
        g.arc(X2(e[0]), Y2(e[1]), 4, 0, 7);
        g.fill();
      }
    }
    for (const l of KAP()) {
      const z = kVal(l),
        many2 = l.pts.length > 1,
        e = l.pts[many2 ? 1 : 0].at(-1),
        v = z?.v || 0,
        sd = { gb: 0, nl: -1 }[l.id] ?? 1,
        al = sd < 0 ? "right" : sd ? undefined : "center",
        tw = 96;
      let x = X2(e[0]) + sd * 11,
        y = Y2(e[1]) + (sd ? 0 : W < 700 ? -28 : 19);
      x =
        sd > 0
          ? clamp(x, rect[0] + 6, rect[0] + rect[2] - tw - (W < 700 ? 0 : 20))
          : sd < 0
            ? clamp(x, rect[0] + tw, rect[0] + rect[2])
            : clamp(x, rect[0] + tw / 2, rect[0] + rect[2] - tw / 2);
      y = clamp(y, rect[1] + 96, rect[1] + rect[3] - 70);
      taken.push([x + sd * 46, y + 6, 56, 20]);
      write(l.land, x, y, { al, z: 13.5, b: 1, halo: C.stage });
      write(z ? z.w : "Ikke i drift", x, y + 16, {
        al,
        z: 12.5,
        b: 1,
        halo: C.stage,
        c: z && Math.abs(v) >= 1 ? (v > 0 ? "accent" : "svc") : undefined,
      });
    }
    g.restore();
    kabMoves = !calm;
  }
  /* Bars for each month, or a line for each hour: up is out of the country, down is in */
  function kBars(V, lab, every, un, h = 118) {
    const n = "http://www.w3.org/2000/svg",
      W = 300,
      mid = [0, 0];
    V.forEach((v) => {
      if (v) mid[v > 0 ? 0 : 1] = Math.max(mid[v > 0 ? 0 : 1], Math.abs(v));
    });
    const k = (h - 24) / (mid[0] + mid[1] || 1),
      y0 = 6 + mid[0] * k,
      w = W / V.length,
      e = (t, a, x) => {
        const q = document.createElementNS(n, t);
        for (const i in a) q.setAttribute(i, a[i]);
        if (x != null) q.textContent = x;
        return q;
      },
      s = e("svg", { viewBox: "0 0 " + W + " " + h, class: "kbr", role: "img", "aria-label": lab });
    V.forEach((v, i) => {
      if (v == null) return;
      const r = e("rect", {
        x: i * w,
        y: v > 0 ? y0 - v * k : y0,
        width: Math.max(0.5, w - (w > 3 ? 0.8 : 0.15)),
        height: Math.max(0.4, Math.abs(v) * k),
        class: v > 0 ? "ut" : "inn",
      });
      r.append(e("title", {}, un(i, v)));
      s.append(r);
    });
    s.append(e("line", { x1: 0, x2: W, y1: y0, y2: y0, class: "ax" }));
    for (let i = 0; i < V.length; i++) {
      const t = every(i);
      if (t) s.append(e("text", { x: Math.min(W - 14, i * w + 1), y: h - 3 }, t));
    }
    return s;
  }
  function kBody(l) {
    const Y = [...Array(12).keys()].map((i) => 2015 + i).filter((y) => sumY(l, y, 0) + sumY(l, y, 1) > 0.5),
      k5 = (a, b) => el("li", {}, el("span", { class: "soft" }, a + ": "), b),
      tw = (x) => nf(x / 1000, x < 10000 ? 1 : 0) + " TWh",
      y0 = Y[0],
      V = l.m.slice((y0 - 2015) * 12).map((m) => (m ? m[0] - m[1] : null)),
      h0 = new Date(LAG.kabel.h0),
      hr = (i) => new Date(+h0 + i * 36e5),
      HF = (d) => d.toLocaleString("nb-NO", { timeZone: "Europe/Oslo", weekday: "short", day: "numeric", month: "short", hour: "2-digit" }),
      pc = Math.round((Math.abs(l.now) / l.cap[l.now > 0 ? 0 : 1]) * 100),
      leg = () => el("p", { class: "klg" }, el("i", { class: "ut" }), "Ut av Norge", el("i", { class: "inn" }), "Inn til Norge");
    return [
      el("p", { class: "soft" }, "Strøm til og fra " + l.land),
      el("h2", {}, l.name),
      el(
        "p",
        { class: "kno", style: "--c:var(--" + (l.now > 0 ? "accent" : "svc") + ")" },
        el("b", {}, nf(Math.abs(l.now)) + " MW"),
        el(
          "span",
          {},
          kDir(l.now) + (Math.abs(l.now) < 1 ? "" : ", " + pc + " % av det " + (l.pts.length > 1 ? "linjene" : "forbindelsen") + " kan ta"),
        ),
      ),
      el("p", { class: "soft" }, "Sist målt " + kTime() + ". Tallet oppdateres ikke av seg selv."),
      el("h3", {}, "Siste sju døgn, time for time"),
      kBars(
        l.h,
        "Flyten hver time de siste sju døgnene",
        (i) =>
          hr(i).getUTCHours() === 23 && i > 4 && i < 160
            ? hr(i + 1).toLocaleString("nb-NO", { timeZone: "Europe/Oslo", weekday: "short" })
            : "",
        (i, v) => HF(hr(i)) + ": " + nf(Math.abs(v)) + " MW " + (v > 0 ? "ut" : "inn"),
      ),
      leg(),
      el("h3", {}, "Hver måned siden " + y0),
      kBars(
        V,
        "Netto ut eller inn hver måned siden " + y0,
        (i) => (i % (12 * Math.max(1, Math.ceil(Y.length / 6))) === 0 ? String(y0 + i / 12) : ""),
        (i, v) => M[i % 12] + " " + (y0 + Math.floor(i / 12)) + ": " + nf(Math.abs(v)) + " GWh netto " + (v > 0 ? "ut" : "inn"),
      ),
      el("h3", {}, "År for år"),
      el(
        "table",
        { class: "kty" },
        el(
          "thead",
          {},
          el(
            "tr",
            {},
            ["År", "Ut", "Inn", "Netto"].map((w) => el("th", {}, w)),
          ),
        ),
        el(
          "tbody",
          {},
          [...Y].reverse().map((y) => {
            const a = sumY(l, y, 0),
              b = sumY(l, y, 1);
            return el(
              "tr",
              {},
              el("td", {}, y + (y === 2026 ? ", til 28. des." : "")),
              el("td", {}, tw(a)),
              el("td", {}, tw(b)),
              el("td", {}, (a >= b ? "" : "−") + tw(Math.abs(a - b))),
            );
          }),
        ),
      ),
      el("h3", {}, "Forbindelsen"),
      el(
        "ul",
        {},
        k5("Slags", l.what),
        k5("Fra og til", l.from + " – " + l.to),
        l.yr ? k5("I drift siden", l.yr) : null,
        k5(
          l.cap[0] === l.cap[1] ? "Kan ta" : "Kan ta, ut og inn",
          l.cap[0] === l.cap[1] ? nf(l.cap[0]) + " MW" : nf(l.cap[0]) + " og " + nf(l.cap[1]) + " MW",
        ),
        k5("Mest siste år", nf(l.top[0]) + " MW ut, " + nf(l.top[1]) + " MW inn"),
        k5("Retning siste år", "ut " + l.ut + " % av tiden, inn " + l.inn + " %"),
        l.av
          ? k5(
              "Tilgjengelig for handel i 2025",
              l.av[0] === l.av[1] ? l.av[0] + " % av kapasiteten" : l.av[0] + " % ut, " + l.av[1] + " % inn",
            )
          : null,
      ),
      l.note ? el("p", {}, l.note) : null,
      el(
        "div",
        { class: "acts" },
        out("https://www.energy-charts.info/charts/power/chart.htm?c=NO", "Energy-Charts (målt flyt)"),
        out("https://www.statnett.no/for-aktorer-i-kraftbransjen/tall-og-data-fra-kraftsystemet/", "Statnett, akkurat nå"),
        ...l.src.map((s) => out(s[1], s[0])),
      ),
      el(
        "p",
        { class: "soft" },
        "Flyten er målt hvert kvarter og samlet av Fraunhofer ISE fra ENTSO-E. Den kan avvike litt fra SSBs årstall. Linjen på kartet er forenklet.",
      ),
    ].filter(Boolean);
  }
  /* What a power line is, where the reader presses one */
  const gridAt = (c, x, y) => {
      const L = LAG.grid?.L;
      if (!S.over.has("grid") || !L?.length) return null;
      const mx = (x - c.x) / c.k,
        my = (c.y - y) / c.k,
        lim = 6 / c.k;
      let m = null,
        b = lim * lim;
      for (const o of L)
        for (const P of o.q2 || [])
          for (let i = 2; i < P.length; i += 2) {
            const x1 = P[i - 2],
              y1 = P[i - 1],
              dx = P[i] - x1,
              dy = P[i + 1] - y1,
              t = clamp(((mx - x1) * dx + (my - y1) * dy) / (dx * dx + dy * dy || 1), 0, 1),
              d = (mx - x1 - t * dx) ** 2 + (my - y1 - t * dy) ** 2;
            if (d < b) {
              b = d;
              m = o;
            }
          }
      return m
        ? {
            ...m,
            k: "grid",
            name: (m.sea ? "Sjøkabel" : "Kraftlinje") + (m.kv ? ", " + nf(m.kv) + " kV" : ""),
            x: mx,
            y: my,
            q: 3,
            facts: [
              ["Slags", m.sea ? "Kabel i sjøen" : "Luftlinje"],
              ["Spenning", m.kv ? nf(m.kv) + " kV" : "Ikke oppgitt"],
              [
                "Del av nettet",
                m.kv >= 220
                  ? "Transmisjonsnettet, hovedveiene for strøm i Norge"
                  : "Regionalnettet, som knytter hovedveiene til byer, industri og kraftverk",
              ],
            ],
          }
        : null;
    },
    kDelta = (l) => {
      const P = [l[0], l[1]];
      for (let i = 2; i < l.length; i += 2) P.push(P[i - 2] + l[i], P[i - 1] + l[i + 1]);
      return P;
    };
  OVER.find((g) => g[1].some((l) => l[0] === "grid"))[1].splice(
    OVER.find((g) => g[1].some((l) => l[0] === "grid"))[1].findIndex((l) => l[0] === "grid"),
    0,
    [
      "kabel",
      "Import og eksport av strøm",
      ["Energy-Charts, Fraunhofer ISE", "https://www.energy-charts.info/charts/power/chart.htm?c=NO"],
      () => {
        const L = KAP();
        if (!L.length) return "Henter tallene …";
        const n = L.reduce((a, l) => a + l.now, 0);
        return (
          "Målt " +
          kTime() +
          ": Norge " +
          (n >= 0 ? "sender ut " : "tar inn ") +
          nf(Math.abs(n)) +
          " MW til sammen. Blått er ut, oransje er inn. Trykk på en kabel for uke, måneder og år. Tidslinjen viser hver måned siden 2015."
        );
      },
      [],
    ],
  );
  lagOrder.push("kabel");
  const kLeg = () => {
    const d = new Date(LAG.kabel?.t || 0),
      w = !LAG.kabel?.t
        ? ""
        : kNow()
          ? d.toLocaleString("nb-NO", { timeZone: "Europe/Oslo", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })
          : ((m) => M[m % 12] + " " + (2015 + Math.floor(m / 12)))(kMon());
    return [
      [C.accent, "Strøm ut, " + w],
      [C.svc, "Strøm inn"],
    ];
  };
  const isDark = () => {
    const t = document.documentElement.dataset.theme;
    return t ? t === "dark" : matchMedia("(prefers-color-scheme:dark)").matches;
  };
  function setDay() {
    if (store.theme && document.documentElement.dataset.theme !== store.theme) document.documentElement.dataset.theme = store.theme;
    const d = isDark(),
      b = $("dn");
    if (!b) return;
    b.replaceChildren(ico(d ? "sun" : "moon", 17));
    b.title = d ? "Bytt til lys visning" : "Bytt til mørk visning";
    b.setAttribute("aria-label", b.title);
  }
  (async () => {
    const sixFile = fetch("six.json").then((r) => r.json());
    sixFile.catch(() => {});
    const komFile = fetch("kom.json").then((r) => r.json()),
      orgFile = fetch("org.json").then((r) => r.json());
    komFile.catch(() => {});
    orgFile.catch(() => {});
    try {
      const r = await fetch("data.json");
      if (!r.ok) throw 0;
      const rd = r.body.getReader(),
        p = [];
      let n = 0;
      for (;;) {
        const { done, value } = await rd.read();
        if (done) break;
        p.push(value);
        n += value.length;
        $("lt").textContent = "Henter dataene … " + nf(n / 1e6, 1) + " MB";
      }
      DATA = JSON.parse(await new Blob(p).text());
    } catch {
      $("lt").textContent = "Dataene kom ikke fram. Last siden på nytt.";
      return;
    }
    DEP = DATA.dep;
    U = surfaces().filter((u) => u.id !== "administrasjon");
    U.push(kommuneSurface());
    try {
      await loadOil();
      oilSurface();
    } catch {}
    try {
      SIX = await sixFile;
      addSolutions();
      U.push(...sixSurfaces());
      moreViews();
      addRoles();
      KOM = await komFile;
      addAspects();
      if (store.lock && KS.rows.some((r) => r.id === "k" + store.lock)) {
        CTX.place = store.lock;
        HOME = "k" + store.lock;
      } else delete store.lock;
      ORG = await orgFile;
      let b2 = null;
      try {
        b2 = await getF("bydel2.json");
      } catch {}
      moreMeas(b2);
      addBills();
      addWho();
      addAlts();
      if (store.lock) await putMin(store.lock);
      else if (store.last?.Kommune === "min") await readyMin();
    } catch (e) {
      console.error(e);
    }
    for (const x of U) if (x.id !== "tvillingen" && x.from === Y10) x.from = YA;
    $("top").append(
      ...NAV.map(([w, ids]) =>
        el(
          "button",
          {
            type: "button",
            "data-u": w,
            onclick: (e) => {
              if (e.currentTarget.hasAttribute("aria-current") && FG[w]) return navPop(e.currentTarget);
              if (w === "Forvaltningen" && depOne()) {
                location.hash = depOne().id;
                return;
              }
              const last = (store.last || {})[w];
              location.hash = ids.includes(last) ? last : ids[0];
            },
          },
          w,
        ),
      ),
      el("span"),
      el("claude-comment"),
      el("claude-share"),
      el(
        "div",
        { class: "tr" },
        el(
          "button",
          { type: "button", id: "fbb", title: "Meld fra om feil eller forslag", onclick: () => feedback() },
          ico("say", 17),
          el("span", {}, "Tilbakemelding"),
        ),
        el(
          "button",
          { type: "button", id: "omb", title: "Om prosjektet, dataene og kontakt", onclick: () => omOpen() },
          ico("info", 17),
          el("span", {}, "Om"),
        ),
        el("button", {
          type: "button",
          id: "dn",
          onclick: () => {
            store.theme = isDark() ? "light" : "dark";
            setDay();
            keep();
          },
        }),
      ),
    );
    setDay();
    HOME = KS.rows.some((r) => r.id === store.home) ? store.home : "";
    if (store.tid) openTime(true);
    $("app").classList.remove("norail");
    paint();
    fit.observe(pic);
    fit.observe(ln);
    await route();
    $("load").remove();
    addEventListener("hashchange", route);
    new MutationObserver(() => {
      setDay();
      paint();
    }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    matchMedia("(prefers-color-scheme:dark)").addEventListener("change", () => {
      setDay();
      paint();
    });
  })();
}
