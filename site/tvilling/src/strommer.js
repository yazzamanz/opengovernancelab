/* What the count of laws in force leaves out, in words beside it (issue #1308): those passed and not in force by Lovdata's own field, and how many of those that
   apply only change or repeal other laws, by their names. */
const waitApart = (rows, kind) => {
    const nif = new Set(DATA.nif || []),
      n = rows.filter((r) => r.kind === kind && nif.has(r.i)).length;
    return n ? ". " + nf(n) + " til er vedtatt, men har ikke begynt å gjelde" : "";
  },
  lawsApart = (rows, on, l, t) => {
    const a = on.filter((r) => amends(r) && (bornOf(r) ?? -1e9) <= t).length;
    return (
      waitApart(rows, 0) +
      (a ? ". " + nf(a) + " av de " + nf(l) + " bare endrer, opphever eller setter i kraft andre lover, etter navnet å dømme" : "")
    );
  };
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
      return [
        ...(() => {
          const on = rows.filter(begun(s.t)),
            c = lawSum(on, s),
            some = rows.length < rules.length ? "i utvalget " : "",
            i = Math.max(0, yearOf(s.t) - c.y0),
            d = nf(+iso(s.t).slice(8)) + ". " + say(s.t).split(" ").slice(1).join(" "),
            now = s.t >= TODAY - 1,
            at = now ? "gjelder i dag" : "av dem fantes " + d,
            [l, f, w] = c.at(s.t);
          return [
            [nf(l), "lover " + some + at + (now ? lawsApart(rows, on, l, s.t) : ""), c.L[0], "law", i],
            [nf(f), "forskrifter " + some + at + (now ? waitApart(rows, 1) : ""), c.L[1], "reg", i],
            [
              nf(DATA.rund.filter((i) => S.dep === "" || DATA.docs[i][2] === +S.dep).length),
              "rundskriv om hvordan reglene skal brukes. Vi har ikke dato for dem",
              null,
            ],
            [
              w >= 1e6 ? nf(w / 1e6, 1) + " mill. ord" : w ? nf(w) + " ord" : "0",
              "i disse lovene og forskriftene. Det tar " +
                (w / 200 / 60 >= 75 ? nf(w / 200 / 60 / 37.5) + " arbeidsuker" : nf(Math.max(1, w / 200 / 60)) + " timer") +
                " å lese med 200 ord i minuttet",
              c.L[2],
              "guide",
              i,
            ],
          ];
        })(),
        [nf(rows.filter((r) => r.changed != null && unchanged30(r)).length), "ble sist endret for over 30 år siden", null, "form"],
      ];
    },
    actions: T.actions.filter((a) => ["bredt", "gamle", "nyttar"].includes(a.id)).map((a) => ({ ...a, found: null })),
  };
  // The committee's name; "" when Stortinget names none; null when the build did not read it (issue #1364)
  const komiteSaid = (c) => (c ? c : c === "" ? "Ingen komité oppgitt" : "Ikke lest inn");
  const step = { Lovforslag: ["Lagt fram", "law"], Komitebehandling: ["I komité", "reg"], Stortinget: ["Til debatt", "svc"] },
    bills = SIX.bills.map((b, k) => {
      const E2 = b[2].map((e) => [e[0], num(e[1]), e[2]]).sort((a, c) => a[1] - c[1]),
        next = E2.find((e) => e[1] >= TODAY) || null,
        last = E2.filter((e) => e[1] < TODAY).pop() || E2[0],
        // Voted on and no day ahead. Stortinget's own word for a case that is over is not in the data, so the page does not say how it went.
        done = !next && E2.some((e) => e[0].startsWith("VOTLOV")),
        st = done ? "Behandlet i salen" : last?.[0] === "AVGITT" ? "Innstilling avgitt" : last?.[2] || "Lovforslag",
        ki = /^Representantforslag/.test(b[0]) ? 1 : 0;
      return {
        id: "b" + k,
        name: b[0],
        ref: b[1],
        kind: ki,
        st,
        done,
        next,
        ev: E2,
        kom: b[3],
        komite: b[6] ?? null,
        dep: -1,
        hits: E2.map((e) => e[1]),
        changed: next ? next[1] : null,
        size: E2.length,
        color: ki ? "svc" : "law",
        links: [null, b[4]],
      };
    });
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
    from: sessionOf() - 30,
    to: TODAY + 184,
    min: sessionOf() - 273,
    max: NY + 364, // the end of the coming year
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
      { h: "Komité", v: (r) => komiteSaid(r.komite) },
      { h: "Kan angå kommuner", pr: 1, v: (r) => (r.kom ? "Ja" : "–") },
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
      ["Komité", komiteSaid(r.komite)],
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
        name: (L) => nf(L.length) + " forslag skal være ferdige i komiteen før " + say(NY + 59),
        rows: (r) => r.ev.some((e) => e[0] === "AVGFRIST" && e[1] >= TODAY && e[1] < NY + 59),
        fact: (L) => "Komiteen har satt en siste dag før " + say(NY + 59) + " for " + nf(L.length) + " lovforslag.",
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
    about:
      "Hver prikk er et sted der KI mener det kan være en feil. Ingen har kontrollert dem. Trykk på en for å se ordene, hva KI mener er galt, og et forslag til retting.",
    src: "Ordene er hentet fra Lovdata og utgiverne. KI har pekt på de mulige feilene og skrevet forslagene. Ingen jurist har sett på dem.",
    rows: faults,
    // Every row is a fault KI believes it has found, so what the actions count is KI's and is never shown under "Fakta" (issue #1314).
    findings: 1,
    kinds: TY,
    kindLabel: "Slags feil",
    kpis: (rows) => [
      [nf(rows.length), "mulige feil i utvalget", null, "svc"],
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
      ["Departement", "bars", "Hvor mange mulige feil KI har funnet i reglene til hvert departement. Fargen er slags feil."],
      ["Slags feil", "groups", "Hver prikk er en mulig feil."],
    ],
    group: (r) => (S && A.views[S.view][1] === "bars" ? depName(r.dep) : TY[r.kind][0]),
    facts: (r) => [
      ["Slik står det", el("q", { lang: langOf(r.q) }, r.q)],
      ["Hva er galt", r.wrong],
      ["Hvorfor det betyr noe", r.why],
      ["Forslag til retting", r.fix],
      ...(r.b ? [["Ny tekst", el("q", { lang: langOf(r.b) }, r.b)]] : []),
      ["Ansvarlig", depName(r.dep)],
    ],
    lists: (r) => (r.doc ? [["Regelen", [r.doc]]] : []),
    mark: [
      "KI har pekt på mulige feil",
      "KI har lest lovene, sammenlignet dem og skrevet forslagene. Ordene fra loven er hentet fra kilden.",
      ...madeBy("six.json feil", "27. desember 2026"),
    ],
    actions: [
      {
        id: "bredt",
        name: (L) => nf(L.length) + " mulige feil står i regler mye annet bygger på",
        rows: (r) => r.doc && r.doc.size >= 50,
        fact: (L) => nf(L.length) + " av de mulige feilene står i lover og forskrifter med minst 50 dokumenter under seg.",
        read: "Er det en feil her, kan den bli kopiert videre til veiledere, skjemaer og vedtak.",
        ask: "Rett disse først. De små kan tas i neste samlelov.",
      },
      {
        id: "klar",
        name: (L) => nf(L.length) + " mulige feil har en ny tekst klar",
        rows: (r) => !!r.b,
        fact: (L) => "KI har skrevet den nye teksten, ord for ord, for " + nf(L.length) + " mulige feil.",
        read: "En henvisning til en regel som har byttet navn eller nummer, krever lite utredning.",
        ask: "La en jurist gå gjennom en bunke om gangen i Lovlab, og send dem samlet.",
      },
      {
        id: "motsier",
        name: (L) => nf(L.length) + " mulige feil gjelder tall eller regler som ikke går opp",
        rows: (r) => r.kind === 3 || r.kind === 5,
        fact: (L) => "KI mener at tallene eller reglene ikke stemmer med hverandre på " + nf(L.length) + " steder.",
        read: "Stemmer det, kan folk få feil svar. Det er alvorligere enn en gal henvisning.",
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
        [
          nf(rows.filter((r) => r.kind === 0).length),
          "paragrafer må endres for å godkjenne ferdige boenheter én gang, mener KI",
          null,
          "svc",
        ],
        [nf(rows.filter((r) => r.kind === 2).length), "feil har et forslag klart", null, "guide"],
        [nf(n), "utkast har du skrevet om", null, "law"],
      ];
    },
    cols: [
      { h: "Hva slags", v: (r) => ["Må endres", "Kan stå", "Rettelse"][r.kind] },
      { h: "Hva saken er", ki: 2, v: (r) => cut(r.eff, 120) + (/KI mener/.test(r.eff) ? " Ikke validert." : "") },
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
      ["Slik står det", el("q", { lang: langOf(r.q) }, r.q)],
      ["Hva saken er", r.eff],
      ...(r.b ? [["Forslag", el("q", { lang: langOf(r.b) }, r.b)]] : [["Hva den verner", r.prot]]),
    ],
    lists: (r) => (r.doc ? [["Regelen", [r.doc]]] : []),
    mark: [
      "KI har skrevet forslagene",
      "KI har skrevet utkastene og for og mot. Ordene i dag er lovens egne.",
      ...madeBy("six.json lab.laws", "27. desember 2026"),
    ],
    actions: [
      {
        id: "bolig",
        name: (L) => "Ferdige boenheter: " + nf(L.length) + " paragrafer må endres",
        rows: (r) => r.kind === 0,
        fact: () => "KI har gått gjennom " + nf(lab.length) + " paragrafer for spørsmålet: " + SIX.lab.q,
        read: "Huset kan godkjennes én gang for hele landet. Tomten må kommunen fortsatt vurdere hver gang.",
        ask: "Les utkastene, og skriv dem om til de er slik du vil ha dem.",
      },
      {
        id: "stor",
        name: (L) => nf(L.length) + " rettelser gjelder regler mye bygger på",
        rows: (r) => r.kind === 2 && r.size >= 100,
        fact: (L) => nf(L.length) + " ferdige rettelser står i lover og forskrifter med minst 100 dokumenter under seg.",
        read: "Mange andre tekster bygger på disse reglene.",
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
      // the ministry Enhetsregisteret has above the owner, and the owner's page there; -1 where it has none (issue #1562)
      dep: DATA.fdep?.[f[1]]?.[0] ?? -1,
      depAt: DATA.fdep?.[f[1]]?.[1] || null,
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
      [
        ((h) => (h < 1e5 ? nf(h) + " timer" : nf(h / 1e6, 1) + " mill. timer"))(rows.reduce((n, r) => n + r.hours, 0)),
        "bruker næringslivet på skjemaene i året",
        null,
        "form",
      ],
      [nf(rows.length), "skjemaer i utvalget", null, "law"],
      [nf(rows.filter((r) => r.kind).length), "kan sendes på papir", null, "svc"],
    ],
    cols: [
      { h: "Eier", v: (r) => r.owner },
      { h: "Timer i året", n: 1, v: (r) => r.hours },
      { h: "Innsendinger i året", n: 1, v: (r) => (r.subs == null ? null : +r.subs), f: (r) => (r.subs == null ? "–" : nf(+r.subs)) },
      /* 0 is no time on the net, as for a form sent only on paper: it has no value, so a figure leaves it out and counts it (issue #1556) */
      { h: "Minutter på nett", n: 1, tip: "Registerets anslag for én innsending på nett. Skjemaer uten tid på nett, som de som bare sendes på papir, har ikke tall her.", v: (r) => +r.min || null, f: (r) => (r.min == null ? "–" : nf(+r.min)) },
      { h: "Sendes inn", v: (r) => r.med || "–" },
      { h: "Departement", off: 1, tip: "Departementet Enhetsregisteret har over etaten som eier skjemaet.", v: (r) => (r.dep < 0 ? "Ingen i Enhetsregisteret" : depName(r.dep)), l: (r) => r.depAt },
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
      ["Departement", r.dep < 0 ? "Enhetsregisteret har ikke noe departement over eieren" : el("span", {}, depName(r.dep) + ", ifølge ", el("a", { href: r.depAt, target: "_blank", rel: "noopener" }, "Enhetsregisteret"))],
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
        read: "Litt mindre arbeid i noen få skjemaer kan bety mer enn å fjerne hundrevis av små.",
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
    own = (n) => DATA.depadm[n]?.[1] || null, // no line of its own in the budget: not given, and not nought
    HUE = ["law", "reg", "guide", "svc", "form", "surge", "gas", "farm", "hydro", "wind", "grid", "spawn", "min", "right", "clay", "fish"],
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
        svcs: V.rows.filter((r) => r.dep === m.d).length,
        fte: m.f[fy.at(-1)],
        faults: fOf(m.d),
        links: [null, m.c[0]?.[4] || null],
        to: "dep-" + slug(DEP[m.d]),
      };
    });
  /* The services of a ministry are those the surface "Tjenester" gives it, so that both say the same number. One the twin has is that row; the state's own are not there. */
  const inTwin = new Map(docs.filter((r) => r.kind === 3).map((r) => [DATA.docs[r.i][4].split(":")[1], r])),
    servicesFor = (dep) =>
      V.rows.flatMap((r, k) =>
        r.dep !== dep
          ? []
          : inTwin.get(DATA.services[k][4]) || { ...r, kind: 3, color: "svc", hits: [], changed: null, size: 0, places: null },
      );
  const departement = {
    ...still,
    id: "departement",
    name: "Forvaltningen",
    title: "Hvem styrer hva, og med hvilke penger?",
    about: "De " + depN() + " departementene side om side. Velg ett for å se pengene, reglene og tjenestene det har ansvar for.",
    src: bY("Stortingets budsjettvedtak for {Y}, SSB tabell 12623 (årsverk) og Lovdata."),
    rows: deps,
    kinds: [["Departementer", "law"]],
    noDep: 1,
    noKind: 1,
    kpis: (rows) => [
      [
        rows.length ? bn2(rows.reduce((n, r) => n + r.m.w, 0)) : "0",
        rows.length < deps.length ? bY("går gjennom departementene i utvalget i {Y}") : bY("går gjennom departementene i {Y}"),
        null,
        "out",
      ],
      ...((F) =>
        F.length
          ? [
              [
                nf(add(F, (r) => r.fte)),
                "årsverk i " +
                  (F.length < rows.length ? nf(F.length) + " av " + nf(rows.length) + " departementer" : "departementene") +
                  " og etatene de styrer",
                null,
                "law",
              ],
            ]
          : [])(rows.filter((r) => r.fte)),
      [nf(rows.reduce((n, r) => n + r.laws + r.regs, 0)), "lover og forskrifter", null, "reg"],
    ],
    cols: [
      { h: bY("Budsjett {Y}"), n: 1, u: "kr", v: (r) => r.m.w, f: (r) => bn2(r.m.w) },
      {
        h: bY("Endring fra {Y-1}"),
        n: 1,
        u: "%",
        v: (r) => (r.m.b ? growth(r.m.b, r.m.w) : null),
        f: (r) => (r.m.b ? grewBy(r.m.b, r.m.w, 1) : "Nytt"),
      },
      { h: "Egen drift, mill. kr", n: 1, v: (r) => own(r.name), f: (r) => (own(r.name) ? nf(own(r.name)) : "–") },
      { h: "Årsverk", n: 1, v: (r) => r.fte ?? null, f: (r) => (r.fte ? nf(r.fte) : "–") },
      { h: "Lover", n: 1, v: (r) => r.laws },
      { h: "Forskrifter", n: 1, v: (r) => r.regs },
      { h: "Tjenester", n: 1, ki: 1, off: 1, v: (r) => r.svcs },
      { h: "Feil funnet av KI", n: 1, ki: 1, off: 1, v: (r) => r.faults },
    ],
    sort: 0,
    views: [
      ["Penger", "tree", bY("Flaten er budsjettet for {Y}. Trykk på et departement for å se mer.")],
      ["Fordeling", "bars", bY("Budsjettet for {Y} i milliarder kroner.")],
    ],
    group: (r) => r.name,
    weight: (r) => r.m.w / 1e9,
    unit: " mrd. kr",
    tree: (r) => [r.m.b, r.m.w],
    facts: (r) => [
      [bY("Budsjett {Y}"), bn2(r.m.w)],
      [bY("Endring fra {Y-1}"), r.m.b ? grewBy(r.m.b, r.m.w, 1) : "Nytt"],
      ["Til å drive departementet", own(r.name) ? nf(own(r.name)) + " mill. kr" : "Ikke oppgitt"],
      ["Årsverk", r.fte ? nf(r.fte) : "Ikke oppgitt"],
      ["Lover og forskrifter", nf(r.laws) + " og " + nf(r.regs)],
      ["Tjenester", nf(r.svcs)],
      ["Mulige feil KI har funnet i reglene", nf(r.faults)],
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
          L.map((r) => r.name).join(", ") + " har til sammen " + nf(L.reduce((n, r) => n + r.laws + r.regs, 0)) + " lover og forskrifter.",
        read: "Forenkling her merkes mest. De har også flest regler å holde ved like.",
        ask: "Start opprydding i gamle forskrifter her.",
      },
      { ...T.actions.find((a) => a.id === "drift"), found: null },
    ],
  };
  // which layers of the map belong to which ministry, by its name in the data
  const LAYDEP = {
    Energi: ["oil", "hydro", "grid"],
    "Nærings- og fiskeri": ["farm", "fish", "gear"],
    "Klima- og miljø": ["spawn"],
    "Justis- og beredskaps": ["flood", "slide"],
  };
  const single = deps.map((d) => {
    const m = d.m,
      L = [...docs.filter((r) => r.dep === m.d && r.kind !== 3), ...servicesFor(m.d)],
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
      leadOn: m.hs, // what the sentence rests on, with the figures (issue #1367)
      when,
      src: bY("Stortingets budsjettvedtak for {Y}, SSB tabell 12623, Lovdata, regjeringen.no og Riksrevisjonen."),
      rows: [...ch, ...L],
      kinds: [...KIND.slice(0, 6), ["Budsjettkapittel", "out"]],
      river: null,
      noDep: 1,
      dept: d,
      over: LAYDEP[DATA.dep[m.d]] || [],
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
        { h: bY("Kroner i {Y}"), n: 1, u: "kr", v: (r) => (r.chap ? r.w : null), f: (r) => (r.chap ? bn2(r.w) : "–") },
        {
          h: bY("Endring fra {Y-1}"),
          n: 1,
          u: "%",
          v: (r) => (r.chap ? growth(r.b, r.w) : null),
          f: (r) => (r.chap ? (r.b ? sg(growth(r.b, r.w), 1) + " %" : "Nytt") : "–"),
        },
        { h: "Står under", n: 1, v: (r) => (r.chap ? null : r.size), f: (r) => (r.chap ? "–" : nf(r.size)) },
        { h: "Sist endret", n: 1, v: (r) => r.changed, f: (r) => (r.changed == null ? "–" : say(r.changed)) },
        ...solTab(),
        SOURCE,
      ],
      sort: 1,
      kpis: () => [
        [bn2(m.w), bY("i budsjettet for {Y}, ") + (m.b ? sg(growth(m.b, m.w), 1) + bY(" % fra {Y-1}") : "nytt"), null, "out"],
        ...(m.f[fy.at(-1)]
          ? [[nf(m.f[fy.at(-1)]), "årsverk i " + fy.at(-1) + ", i departementet og etatene", fy.map((y) => m.f[y]), "law", fy.length - 1]]
          : []),
        [nf(d.laws + d.regs), "lover og forskrifter", null, "reg"],
        ...(o ? [[nf(o) + " mill. kr", "til å drive departementet selv", null, "in"]] : []),
      ],
      facts: (r) =>
        r.chap
          ? [
              ["Kapittel", r.no],
              [bY("{Y}"), bn2(r.w)],
              [bY("{Y-1}"), bn2(r.b)],
              ["Endring", r.b ? sg(growth(r.b, r.w), 1) + " %" : bY("Nytt i {Y}")],
            ]
          : (r.giver ? V : T).facts(r),
      lists: (r) => (r.chap ? [] : (r.giver ? V : T).lists(r)),
      actions: [
        ...m.k.map((q, k) => ({
          id: "valg" + k,
          idea: 1,
          when,
          name: () => q[0],
          fact: () => "Når det må avgjøres: " + q[1].charAt(0).toLowerCase() + q[1].slice(1) + ".",
          // The source the suggestion's own facts rest on (issue #1312), never just the ministry's newest report.
          // Data from before #1348 has no fifth item: then there is no link, and the page does not stop.
          src: q[4]?.[0] ? [(q[4][0][1].startsWith(q[4][0][0]) ? "" : q[4][0][0] + ": ") + q[4][0][1], q[4][0][2]] : null,
          read: q[2],
          on: q[5],
          alts: q[3],
        })),
        {
          id: "gamle",
          name: (L) => oldName(L.length),
          rows: isOld,
          fact: (L) => oldFact(L.length, d.regs),
          read: "Alder er ingen grunn til å ta bort en regel. Mange av de viktigste har stått urørt lenge.",
          ask: "Se under Forenkle i Lovverk. Der er det andre tegn som teller.",
        },
        {
          id: "nyttar",
          name: (L) => nyName(L, "regler"),
          rows: (r) => r.hits.includes(NY),
          span: [YA, NY + 30],
          fact: (L) => nyFact(L, "av departementets lover og forskrifter"),
          read: "Veiledere, skjemaer og nettsider må stemme fra første dag.",
          ask: "Sjekk det som bygger på disse reglene.",
        },
        ...(d.faults
          ? [
              {
                id: "feil",
                idea: 1,
                // What KI found is KI's, not a fact (issue #1314): forslag.js shows it in the KI block, with model and date.
                ki: madeBy("six.json feil", "27. desember 2026"),
                name: () => "KI har pekt på " + nf(d.faults) + " mulige feil i reglene",
                fact: () =>
                  "KI har pekt på " +
                  nf(d.faults) +
                  " steder i departementets regler som kan være feil, for eksempel en henvisning til en opphevet lov. Ingen har kontrollert dem.",
                read: "Er noen av dem feil, kan folk få feil svar.",
                go: [
                  "Se de mulige feilene",
                  () => {
                    store.s.feil = { dep: DEP[m.d], desc: true };
                    open.keep = 1;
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
    ["gap", "Mangler i statsbudsjettet (under null er penger til overs)", "", (a) => a.gap, 1],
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
/* Above nought money is missing in the state budget once the rule's share of the oil fund is spent, below it money is left over (as on #simnorge,
   sim_view.js). The words say which, so no minus sign is needed. The sign is read as the figure is shown, so 0,0 is never "til overs". */
const gapSign = (v) => Math.sign(Math.round(v * 10)),
  gapWord = (v) => (gapSign(v) < 0 ? "er til overs i statsbudsjettet" : "mangler i statsbudsjettet"),
  gapRule = () => {
    const r = SIX.sim.assumptions.flatMap((a) => a.values || []).find((x) => x.key === "fund_return")?.value;
    return Number.isFinite(r) ? ", når " + nf(r, r % 1 ? 1 : 0) + " prosent av oljefondet er brukt" : "";
  },
  /* The key figure: "4,3 %" and what it means in that year */
  gapSay = (v, y) =>
    gapSign(v)
      ? "av fastlandsøkonomien " + gapWord(v) + " i " + y + gapRule()
      : "av fastlandsøkonomien: statsbudsjettet går opp i " + y + gapRule();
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
  return (
    (s.plan === "mine" ? "Din vei" : P ? asShown(P.title) : "Dagens kurs") +
    (ev ? ", med «" + (EN ? asShown(ev.title) : ev.title.toLowerCase()) + "»" : "")
  );
}
function simSet(k, v) {
  const { plan } = simRun(),
    next = plan.map((t) => ({ ...t }));
  const own = SM.base(); // today's course may change on the way, so a choice put back to where it ends gives all of it again
  next.forEach((t, i) => {
    const [lo, hi] = SM.reach(next, i, k);
    t[k] = v === own.at(-1)[k] ? own[i][k] : clamp(v, lo, hi);
  });
  const s = simSt(),
    code = SM.codeOf(next);
  s.mine = code === SM.codeOf(own) ? null : code;
  s.plan = s.mine ? "mine" : "base";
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
const AS1 = {
  " ganger ventet leting": "Som ventet",
  " ganger rådet": "Som rådet",
  " ganger SSBs hovedbane": "Som SSBs hovedbane",
  " ganger i dag": "Som i dag",
};
// Milliards of kroner a year. Under half a milliard it is said in millions, so that a small amount never reads as 0 (issue #1351).
// Nothing chosen is "ingenting", and with no amount there are no words, so the line is left out.
const MRD = " mrd. kr i året",
  mrdYear = (v) =>
    !Number.isFinite(v) ? "" : v <= 0 ? "ingenting" : (v < 0.5 ? nf(v * 1000, v < 0.01 ? 1 : 0) + " mill. kr" : nf(v, 1) + " mrd. kr") + " i året";
const levWord = (k, v) => (LEV2[k][2] === MRD ? mrdYear(v) : (v === 1 && AS1[LEV2[k][2]]) || nf(v, LEV2[k][1]) + LEV2[k][2]);
/* What is chosen, and from which year it ends up as something else */
const planWord = (k) => {
  const L = simRun().plan.map((t) => t[k]),
    z = L.at(-1),
    i = L.findLastIndex((v) => v !== z) + 1;
  return levWord(k, L[0]) + (L[0] === z ? "" : ", " + (LEV2[k][2] === MRD ? mrdYear(z) : nf(z, LEV2[k][1])) + " fra " + simModel.TERMS[i]);
};
function simSurface() {
  const { START, END, YEARS } = simModel, // the first and the last year of the model
    ys = Array.from({ length: YEARS + 1 }, (_, i) => String(START + i)),
    yi2 = (t) => clamp(+iso(t).slice(0, 4) - START, 0, YEARS),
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
    about:
      "Velg en vei, eller dra i valgene. Modellen regner år for år til " +
      END +
      ". Årene framover er modellens framskriving, ikke en prognose fra noen myndighet.",
    src: "Modellen bygger på tall fra SSB, Stortinget, Sokkeldirektoratet, NVE og Havforskningsinstituttet, og på antakelser KI har laget.",
    rows,
    kinds: LGR.map((g) => [g[0], g[2]]),
    kindLabel: "Slags valg",
    noDep: 1,
    yearly: ys,
    from: D31(START),
    to: D31(END),
    min: D31(START),
    max: D31(END),
    sim: 1,
    yr: (t) => String(START + yi2(t)),
    kpis: (_, s) => {
      const { path, base } = simRun(),
        i = yi2(s.t),
        K = (k) => MEA.find((m) => m[0] === k),
        one = (k, w, c) => {
          const m = K(k),
            d = m[3](path[i]) - m[3](base[i]);
          return [
            nf(m[3](path[i]), m[4]) + (k === "fundpp" ? " mill. kr" : " %"),
            w + " i " + (START + i) + (Math.abs(d) > 1e-9 ? ". " + sg(d, 1) + " mot dagens kurs" : ""),
            path.map(m[3]),
            c,
            i,
          ];
        },
        [v, b] = [path[i].gap, base[i].gap],
        pc = (x) => nf(Math.abs(x), 1) + " %";
      return [
        one("share", "av alt arbeid går til helse og omsorg", "svc"),
        [
          pc(v),
          gapSay(v, START + i) +
            (Math.abs(v - b) > 1e-9 ? ". Dagens kurs: " + pc(b) + (gapSign(b) ? " " + gapWord(b) : "") : ""),
          path.map((a) => a.gap),
          "in",
          i,
        ],
        one("fundpp", "i oljefondet per innbygger", "law"),
      ];
    },
    cols: [
      { h: "Område", v: (r) => r.g },
      { h: "Valgt nå", n: 1, wd: 230, uw: ["Valgt nå i ord", (r) => planWord(r.k)], v: (r) => simRun().plan.at(-1)[r.k], f: (r) => planWord(r.k) },
      { h: "I dag", n: 1, wd: 230, uw: ["I dag i ord", (r) => levWord(r.k, SM.today[r.k])], v: (r) => SM.today[r.k], f: (r) => levWord(r.k, SM.today[r.k]) },
      { h: "Kan velges fra", n: 1, off: 1, v: (r) => SM.LEVERS[r.k].min, f: (r) => nf(SM.LEVERS[r.k].min, 1) },
      { h: "Kan velges til", n: 1, v: (r) => SM.LEVERS[r.k].max, f: (r) => nf(SM.LEVERS[r.k].max, 1) },
    ],
    sort: 0,
    views: [
      ["Hovedtall", "lines", "Hel strek er veien du har valgt. Stiplet strek er dagens kurs."],
      ["Tusen mennesker", "rooms", ""],
      ["Landskapet", "land", ""],
      ["Statsbudsjettet", "money", "Pengene inn og ut dette året, i milliarder kroner. Den tynne streken er " + (START + 1) + "."],
      ["Fem mål", "goals", "Hvor godt veien når fem mål, fra 0 til 100. Hva som teller, er et valg."],
      ["Kart", "map", ""],
    ],
    group: (r) => r.g,
    geo: ["old", "people", "rt"],
    over: ["oil", "hydro", "grid"],
    facts: (r) =>
      [
        ["Område", r.g],
        ["Valgt nå", planWord(r.k)],
        ["I dag", levWord(r.k, SM.today[r.k])],
        ["Endre", slider(r.k, "d")],
      ].filter(([, v]) => v !== ""),
    lists: () => [],
    mark: [
      "Bygger på antakelser fra KI",
      "Tallene fra i dag er kildenes. Hvordan det går videre, regnes ut av modellen, og " +
        nf(SIX.sim.assumptions.length) +
        " av antakelsene i den er laget av KI.",
      ...madeBy("six.json sim.assumptions", "27. desember 2026"),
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
        model: 1, // worked out by the model, not counted
        name: () => {
          const { base } = simRun();
          return "Omsorgen kan ta " + nf(base[YEARS].share, 1) + " % av alt arbeid i " + END;
        },
        fact: () => {
          const { base } = simRun();
          return (
            "Med dagens kurs går andelen fra " + nf(base[0].share, 1) + " til " + nf(base[YEARS].share, 1) + " prosent, regner modellen."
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
    o = el("output", {}, planWord(k)),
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
        ...SIX.sim.events.map((e) => opt(e.event, asShown(e.title) + " (" + e.year + ")", s.event === e.event)),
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
  try {
    drawOne(m);
  } catch (e) {
    // A picture whose figures did not come says so, and the page goes on (issue #1316)
    if (drawX.bad !== m) console.error(e);
    drawX.bad = m;
    $("say").replaceChildren(el("b", {}, "Bildet kunne ikke tegnes"), "Tallene det trenger, kom ikke fram. Velg et annet bilde i menyen.");
  }
}
function drawOne(m) {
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
  w = asShown(w);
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
