/* ---- One improvement as a work surface of its own. Whoever presses an improvement, in the picture or in the table, comes here: what is wrong, how far it reaches, the ways one
   can go, whom it touches by Statistics Norway's figures, what comes next, and a package to take along to one's own AI. The table under it holds everything the improvement
   touches. The ways, the weights and the next steps are AI's; the counts behind them are the sources'. ---- */
const HOWS =
    "KI har skrevet veiene, neste steg og vektene. Antallene bak er talt i lovene, tjenestene og SSBs tall. Hvor sterkt hver del teller, er KIs valg.",
  /* A proposal somebody has written themselves is not AI's */
  howsOf = (r) => (r.imp === "folk" ? "Du har skrevet forslaget selv. " : "") + HOWS,
  /* What the weight is made of: [most it can give, what it is, how it is said] */
  WEIGH = {
    tid: [WEIGHTS.most.tid, "Tid", "Timer folk bruker på skjemaer i året"],
    org: [WEIGHTS.most.org, "Overhead", "Koordinering, gjentakelser og dobbeltsjekk i året"],
    feil: [WEIGHTS.most.feil, "Mulige feil i reglene", "Feil KI mener kan gi gale svar, tyngst først"],
    vidt: [WEIGHTS.most.vidt, "Rekkevidde", "Regler, tjenester og livshendelser som henger på"],
  },
  /* Every tenfold counts as much as the one before: a million hours is not a thousand times as important as a thousand */
  tens = (x, top) => clamp(Math.log10(1 + Math.max(0, x)) / top, 0, 1);
/* What a year's count of a life event rests on: only what KI thinks most people in it must do, so it is never the most (#1392) */
const usualOf = (r) => (r.liv0 != null ? ", hvis de fleste gjør det KI mener er vanlig" : "");
function impWeigh(r) {
  const b = r.liv0 != null ? burden(r.liv0, 1) : null,
    hours =
      b && r.n
        ? (b.forms * formMin() * r.n) / 60
        : r.imp === "ide"
          ? r.forms.reduce((n, k) => n + (surf("skjemaer").rows[k].hours || 0), 0)
          : 0,
    over = b && r.n ? (b.co + b.again + b.twice) * r.n : 0,
    F = r.err.map((k) => surf("feil").rows[k]),
    under = r.docs.reduce((n, d) => n + (surf("tvillingen").rows[d]?.size || 0), 0);
  r.hours = hours;
  r.over = over;
  r.parts = {
    tid: WEIGH.tid[0] * tens(hours, WEIGHTS.tenfolds.tid),
    org: WEIGH.org[0] * tens(over, WEIGHTS.tenfolds.org),
    feil: Math.min(
      WEIGH.feil[0],
      F.reduce((n, f) => n + (WEIGHTS.error[f.w] || WEIGHTS.error[3]), 0),
    ),
    vidt: WEIGH.vidt[0] * tens(under + r.svc.length * WEIGHTS.reach.service + r.ev.length * WEIGHTS.reach.event, WEIGHTS.tenfolds.vidt),
  };
  r.w = Math.round(Object.values(r.parts).reduce((a, b) => a + b, 0));
}
/* A name that holds from one build to the next, for the address */
const caseKey = (r) =>
  slugD(
    r.imp + " " + (r.liv0 != null ? LIV[r.liv0].id : r.imp === "rydding" && r.docs[0] != null ? DATA.docs[r.docs[0]][4] : r.own2 || r.name),
  );
const slugD = (w) =>
    String(w)
      .toLowerCase()
      .replace(/ø/g, "o")
      .replace(/å/g, "a")
      .replace(/æ/g, "ae")
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "")
      .slice(0, 70),
  isCase = () => A?.views[S.view]?.[1] === "case",
  caseOf = () => A?.sak || null;
function caseGo(r) {
  if ($("dlg").open) $("dlg").close();
  if (!IMPS.includes(partOf(A.id)) && IMPHOMES.includes(navN())) {
    impHome(navN());
    impGo.from = A.id;
  }
  location.hash = "sak-" + r.key;
}
/* The table of a case: everything the improvement touches, with how it hangs together with it */
const CASEK = {
    sol: ["Prototype", "sol"],
    ev: ["Livshendelse", "guide"],
    deps: ["Departement", "in"],
    docs: ["Regel", "law"],
    err: ["Feil", "slide"],
    svc: ["Tjeneste", "svc"],
    forms: ["Skjema", "form"],
    kom: ["Kommune", "mute"],
  },
  CASEL = {
    sol: "Prototyper",
    ev: "Livshendelser",
    deps: "Departementer",
    docs: "Regler",
    err: "Feil",
    svc: "Tjenester",
    forms: "Skjemaer",
    kom: "Kommuner",
  };
/* Why a rule is in a case that has neither an error in it nor a service that stands on it */
const DOCWHY = { lab: "Regelen forslaget endrer", ide: "En av reglene KI har pekt på" };
function caseRows(r) {
  const V = surf("tjenester").rows,
    why = {
      sol: () => ["Viser hvordan det kan bli", null],
      ev: (o) => ["Folk møter tjenestene bak i denne hendelsen", evN(o.e) || null, evN(o.e) ? about(evN(o.e)) + " i året" : "–"],
      deps: (o) => {
        const L = r.docs.filter((d) => DATA.docs[d][2] === o.dep).length,
          s = r.svc.filter((k) => V[k].dep === o.dep).length;
        const what = [L ? times(L, "regel", "regler") : "", s ? times(s, "tjeneste", "tjenester") : ""].filter(Boolean).join(" og ");
        return [what ? "Har ansvaret for " + what : "Har ansvaret", L + s];
      },
      docs: (o) => {
        const f = r.err.filter((k) => surf("feil").rows[k].doc === o).length,
          d = r.docs.find((x) => surf("tvillingen").rows[x] === o),
          s = r.svc.filter((k) => V[k].base.includes(d)).length;
        return [
          (f
            ? times(f, "mulig feil", "mulige feil")
            : s
              ? "Styrer " + nf(s) + " av tjenestene"
              : DOCWHY[r.imp] || "En av reglene det gjelder") + (o.size ? ". " + nf(o.size) + " dokumenter bygger på den" : ""),
          o.size,
        ];
      },
      err: (o) => [o.wrong, null],
      svc: (o) => {
        const a = asks(DATA.services[V.indexOf(o)][4]);
        return [
          a.how === "s" ? "Krever at man sender inn noe" : a.how === "a" ? "Kommer av seg selv" : "Et tilbud man tar imot",
          o.base.length,
        ];
      },
      forms: (o) => ["Oppgir regelen som hjemmel", o.hours || null, o.hours ? nf(o.hours) + " timer" : null],
      kom: () => ["Er blant dem det gjelder", null],
    },
    R = [];
  Object.keys(CASEK).forEach((g, kind) =>
    impRow[g](r).forEach((o) => {
      const [w, n, say2] = why[g](o);
      R.push({
        id: "c" + R.length,
        kind,
        g,
        o,
        name: o.name,
        why: w,
        num: n,
        say2: say2 || (n ? nf(n) : null),
        dep: o.dep ?? -1,
        hits: [],
        changed: null,
        still: 1,
        size: n || 0,
        color: CASEK[g][1],
        ai: g === "err" || g === "sol",
        links: o.links || [null, null],
        spec: specOf(o),
      });
    }),
  );
  return R;
}
function caseSurface(r) {
  const X = impSurface(),
    all = surf("forbedring").rows;
  return {
    ...X,
    id: "sak-" + r.key,
    sak: r,
    name: r.name,
    title: r.name,
    about: IMPT[r.imp][0] + ". " + STEPS[r.step][0] + ": " + low(STEPS[r.step][1]) + "." + (r.sign ? " " + r.sign : ""),
    rows: caseRows(r),
    kinds: Object.values(CASEK),
    kindLabel: "Hva",
    group: (x) => CASEL[x.g],
    kpis: () =>
      [
        ["Nr. " + nf(r.place), "av " + nf(all.length) + " når KI veier dem", null, "sol"],
        r.n ? [about(r.n), "mennesker i året", null, "guide"] : null,
        r.hours ? [about(r.hours), "timer med skjemaer i året" + usualOf(r), null, "form"] : null,
        r.err.length ? [nf(r.err.length), r.err.length === 1 ? "mulig feil i reglene" : "mulige feil i reglene", null, "law"] : null,
      ].filter(Boolean),
    cols: [
      { h: "Hva", role: "kind", v: (x) => CASEK[x.g][0], wd: 150 },
      { h: "Hvordan den henger sammen", t: "text", wd: 380, ki: 2, v: (x) => x.why },
      { h: "Departement", role: "dep", wd: 236, v: (x) => (x.dep >= 0 ? depName(x.dep) : "–") },
      {
        h: "Omfang",
        n: 1,
        wd: 250,
        v: (x) => x.num,
        f: (x) => x.say2 || "–",
        tip: "Hvor mange i året, hvor mange regler som bygger på den, eller hvor mange timer. Det står ikke mot hverandre.",
      },
      SOURCE,
    ],
    sort: 3,
    views: [
      ["Saken", "case", ""],
      ["Berørte", "groups", "Hver prikk er noe forbedringen berører."],
    ],
    facts: (x) =>
      [
        ["Hva", CASEK[x.g][0]],
        ["Hvordan den henger sammen", x.why],
        ["Omfang", x.say2],
        ["Forslag til retting", x.g === "err" ? x.o.fix : null],
        ["Ny tekst", x.g === "err" && x.o.b ? el("q", { lang: langOf(x.o.b) }, x.o.b) : null],
      ].filter((f) => f[1]),
    lists: () => [],
    mark: [r.imp === "folk" ? "KI har skrevet veiene, ikke forslaget" : "KI har satt sammen saken", howsOf(r), LDAY, OPUS],
    actions: [],
  };
}
async function caseReady(h) {
  await impReady();
  const r = surf("forbedring")?.rows.find((x) => "sak-" + x.key === h);
  for (let i = U.length - 1; i >= 0; i--) if (U[i].sak) U.splice(i, 1);
  if (r) U.push(caseSurface(r));
  return !!r;
}
/* ---- The ways one can go. Each says what it leaves behind, what speaks for it and against it, and which one AI would begin with. ---- */
function waysOf(r) {
  const nF = r.err.length,
    F = r.err.map((k) => surf("feil").rows[k]),
    ready = F.filter((f) => f.b).length,
    stay = (con, x = {}) => ({ t: "La det være som i dag", s: "Ingen gjør noe nå.", pro: ["Koster ingen arbeid nå."], con, ...x });
  if (r.liv0 != null) {
    const b = burden(r.liv0),
      o = b.co + 1;
    return [
      nF
        ? {
            t: "Rydd i reglene først",
            s: "Rett " + times(nF, "mulig feil", "mulige feil") + " i reglene bak.",
            forms: b.forms,
            orgs: o,
            pro: ["Trenger ingen nye systemer."],
            con: ["Folk sender fortsatt inn opptil " + nf(b.forms) + " skjemaer."],
          }
        : null,
      {
        t: "Del opplysningene",
        s: "Organene henter det de vet fra hverandre. Skjemaene står, men er fylt ut.",
        forms: b.forms,
        orgs: o,
        full: 1,
        pro: [b.again ? nf(b.again) + " opplysninger slipper man å gi på nytt." : "Skjemaene er fylt ut på forhånd."],
        con: ["Organene må ha lov til å dele det.", "Det er fortsatt " + nf(o) + (o === 1 ? " sted" : " steder") + " å følge med."],
      },
      {
        t: fixAt(r.liv0)[0],
        s: fixAt(r.liv0)[1],
        forms: 1,
        orgs: 1,
        best: 1,
        pro: ["Ett skjema i stedet for opptil " + nf(b.forms) + ".", "Finnes som prototype."],
        con: [o > 1 ? "Ett av de " + nf(o) + " organene må eie den for alle." : "Noen må eie og drifte den."],
      },
      {
        t: "La det skje av seg selv",
        s: "Registeret melder fra om hendelsen, og man får et ferdig forslag å si ja til.",
        forms: 0,
        orgs: 1,
        pro: ["Ingen må vite hva de har rett på."],
        con: ["Loven må åpne for det.", "Man må lett kunne si at noe er feil."],
      },
      stay(["Opptil " + nf(b.sum) + " steg for hver person" + (r.n ? ", " + about(r.year).replace(/\s/g, "\u00a0") + " i året." : ".")], {
        forms: b.forms,
        orgs: o,
      }),
    ].filter(Boolean);
  }
  if (r.imp === "rydding") {
    const d = F[0].dep,
      same = surf("forbedring").rows.filter((x) => x !== r && x.imp === "rydding" && x.deps.includes(d)),
      many = same.reduce((n, x) => n + x.err.length, 0);
    return [
      {
        t: ready === nF ? "Rett alt nå" : ready ? "Rett det som er klart" : "Skriv ny tekst først",
        s: ready
          ? "KI har skrevet ny tekst for " + nf(ready) + " av " + nf(nF) + "."
          : "KI har beskrevet feilene, men ikke skrevet ny tekst.",
        left: ready ? nF - ready : nF,
        all: nF,
        best: ready === nF && nF > 2 ? 1 : 0,
        pro: ["Liten og avgrenset sak."],
        con: ["En jurist må lese hver rettelse."],
      },
      d >= 0 && same.length
        ? {
            t: "Ta hele departementet samlet",
            s: depName(d) + " har " + nf(many) + " mulige feil til, i " + times(same.length, "annen regel", "andre regler") + ".",
            left: 0,
            all: nF,
            best: ready === nF && nF > 2 ? 0 : 1,
            pro: ["Én høring og ett vedtak for mange rettelser."],
            con: ["Tar lengre tid å sette sammen."],
          }
        : null,
      {
        t: "Skriv regelen på nytt",
        s: "Bruk rettingen til å gjøre hele regelen lettere å lese.",
        left: 0,
        all: nF,
        pro: ["Folk og saksbehandlere forstår den bedre."],
        con: ["Tar lengst tid, og meningen kan endre seg uten at noen vil det."],
      },
      stay([F[0].why || "Feilene blir stående."], { left: nF, all: nF }),
    ].filter(Boolean);
  }
  if (r.labr)
    return [
      {
        t: "Endre loven som foreslått",
        s: "KI har skrevet teksten.",
        left: 0,
        all: 1,
        best: 1,
        pro: [r.labr.pro || "Teksten er klar til å bli lest."],
        con: [r.labr.con || "En jurist må lese den."],
      },
      {
        t: "Prøv det ett sted først",
        s: "Se hva som skjer før regelen gjelder alle.",
        left: 1,
        all: 1,
        pro: ["Man lærer før man binder seg."],
        con: ["Man må finne ut om loven åpner for et forsøk."],
      },
      stay([r.wrong], { left: 1, all: 1 }),
    ];
  if (r.imp === "demo")
    return [
      {
        t: "Svar på spørsmålene først",
        s: nf(r.asks.length) + " spørsmål må avgjøres av noen med myndighet.",
        left: 0,
        all: r.asks.length,
        best: 1,
        pro: ["Da kan løsningen bygges uten å gjette."],
        con: ["Noen må ta på seg å svare."],
      },
      {
        t: "Prøv den i én kommune",
        s: "Bruk prototypen med oppdiktede saker sammen med dem som gjør jobben.",
        left: r.asks.length,
        all: r.asks.length,
        pro: ["Man ser fort hva som mangler."],
        con: ["Den er ikke laget for ekte saker."],
      },
      stay(["Reglene lar fortsatt " + times(r.asks.length, "spørsmål", "spørsmål") + " stå åpne."], {
        left: r.asks.length,
        all: r.asks.length,
      }),
    ];
  if (r.imp === "folk")
    return [
      {
        t: "Finn reglene som styrer det",
        s: "Se hvilke lover og tjenester forslaget gjelder.",
        best: 1,
        pro: ["Da vet man hvem som kan bestemme."],
        con: ["Tar litt tid."],
      },
      {
        t: "Send det til oss",
        s: "Da blir det lest og kan utredes.",
        pro: ["Andre kan bygge videre på det."],
        con: ["Forslaget blir åpent for alle på GitHub."],
      },
      stay([r.wrong]),
    ];
  return [
    {
      t: "Gjør det KI foreslår",
      s: r.next,
      best: 1,
      pro: [r.fix || "Avgrenset nok til å begynne med."],
      con: ["KI har pekt på det. En fagperson må se om det stemmer."],
    },
    {
      t: "Begynn med de største",
      s: "Ta det som når flest, og la resten vente.",
      pro: ["Gir svar fort."],
      con: ["Noe av det små kan være viktig for dem det gjelder."],
    },
    stay([r.wrong]),
  ];
}
/* A small sketch of a way: the forms and the bodies that are left between a person and an answer, or the marks that are left in a text */
function waySketch(w) {
  const ns = "http://www.w3.org/2000/svg",
    s = document.createElementNS(ns, "svg"),
    put = (t, o) => {
      const e = document.createElementNS(ns, t);
      for (const k in o) e.setAttribute(k, o[k]);
      s.append(e);
    };
  s.setAttribute("viewBox", "0 0 240 74");
  s.setAttribute("role", "img");
  if (w.forms != null) {
    s.setAttribute("aria-label", times(w.forms, "skjema", "skjemaer") + " og " + times(w.orgs, "organ", "organer"));
    const f = Math.min(9, w.forms),
      o = Math.min(6, w.orgs),
      fy = (i) => 37 + (i - (f - 1) / 2) * Math.min(14, 62 / f),
      oy = (i) => 37 + (i - (o - 1) / 2) * Math.min(20, 64 / o);
    for (let i = 0; i < Math.max(f, 1); i++)
      for (let k = 0; k < o; k++)
        if (!f || i % o === k % Math.max(1, f))
          put("path", {
            class: "s-l",
            d: "M34 37C70 37 70 " + (f ? fy(i) : 37) + " 104 " + (f ? fy(i) : 37) + "S150 " + oy(k) + " 178 " + oy(k),
          });
    put("circle", { class: "s-p", cx: 22, cy: 29, r: 7 });
    put("path", { class: "s-p", d: "M9 55c0-22 26-22 26 0z" });
    for (let i = 0; i < f; i++) {
      put("rect", { class: "s-f", x: 97, y: fy(i) - 5, width: 15, height: 10, rx: 2 });
      if (w.full) put("path", { class: "s-k", d: "M100.500 " + fy(i) + "l2.500 2.500 5-5" });
    }
    for (let k = 0; k < o; k++) put("circle", { class: "s-o", cx: 184, cy: oy(k), r: 6 });
    put("path", { class: "s-y", d: "M212 37l7 7 13-14" });
  } else if (w.all) {
    s.setAttribute("aria-label", nf(w.left) + " av " + nf(w.all) + " igjen");
    const n = Math.min(12, w.all),
      left = Math.round((w.left / w.all) * n);
    put("rect", { class: "s-d", x: 60, y: 4, width: 120, height: 66, rx: 6 });
    for (let i = 0; i < n; i++) {
      const y = 14 + Math.floor(i / 2) * 9.5,
        x = 70 + (i % 2) * 53;
      put("rect", { class: i < left ? "s-b" : "s-g", x, y, width: 46, height: 5, rx: 2.5 });
    }
  } else {
    s.setAttribute("aria-label", "Fra spørsmål til svar");
    put("circle", { class: "s-o", cx: 70, cy: 37, r: 12 });
    put("path", { class: "s-l", d: "M84 37h66" });
    put("circle", { class: "s-f", cx: 166, cy: 37, r: 14 });
    put("path", { class: "s-y", d: "M159 37l5 5 10-10" });
  }
  return s;
}
/* ---- Who does what next. Each can be ticked off, and is kept in this browser. ---- */
function stepsOf(r) {
  const D = r.deps.map((d) => depName(d)),
    own = D[0] || "Den som har ansvaret",
    L = [];
  if (r.liv0 != null)
    L.push(
      ["Du", "Prøv prototypen, og skriv ned hva som mangler."],
      ["Folk som har stått i det", "La fem av dem prøve den, og se hvor de stopper."],
      D.length > 1
        ? [D.slice(0, 3).join(", ") + (D.length > 3 ? " og " + nf(D.length - 3) + " til" : ""), "Bli enige om hvem som eier hendelsen."]
        : [own, "Ta ansvaret for hendelsen."],
      ["En jurist", "Finn ut om organene kan dele det de vet, i " + times(r.docs.length, "regel", "regler") + "."],
      r.err.length ? ["Regeleierne", "Rett " + times(r.err.length, "mulig feil", "mulige feil") + " i samme arbeid."] : null,
      r.sign ? ["Digdir", "Se forslaget sammen med arbeidet de har i gang med hendelsen."] : null,
    );
  else if (r.imp === "rydding")
    L.push(
      ["En jurist", "Les " + (r.err.length === 1 ? "feilen" : "de " + nf(r.err.length) + " feilene") + " mot loven, og si om KI har rett."],
      ["Du", "Skriv teksten ferdig i Lovlab."],
      [own, "Avgjør om det kan rettes uten høring."],
      r.svc.length
        ? ["De som gir tjenestene", "Sjekk " + times(r.svc.length, "tjeneste", "tjenester") + " og nettsidene deres når teksten er ny."]
        : null,
      r.forms.length ? ["Skjemaeierne", "Sjekk om " + times(r.forms.length, "skjema", "skjemaer") + " må endres."] : null,
    );
  else if (r.imp === "folk")
    L.push(["Du", "Legg til hvilken lov eller tjeneste det gjelder."], ["Du", "Send forslaget til oss, så kan det utredes."]);
  else
    L.push(
      ["Du", r.next],
      [own, "Si om KI har rett, og hva som skal gjøres."],
      ["En fagperson", "Skriv ned hva det betyr for dem det gjelder."],
    );
  return L.filter(Boolean);
}
/* ---- The package for one's own AI: the case, the ways, all it touches with addresses, and the text of the rules themselves ---- */
const ASKAI = [
  "Skriv et utkast til høringsnotat for den veien som er anbefalt.",
  "Finn de tre sterkeste argumentene mot forslaget, og hva som måtte vært sant for at de skulle avgjøre saken.",
  "Lag en plan for de neste 30 dagene med hvem som gjør hva.",
  "Skriv en side til en politiker som har to minutter.",
];
async function caseText(r) {
  const H = [
      "# " + r.name,
      IMPT[r.imp][0] + ". " + STEPS[r.step][0] + ". Hentet fra forvaltningstvilling.no.",
      kiWords(LDAY, OPUS) + ". " + howsOf(r),
    ],
    add = (h, ...L) => H.push("## " + h + "\n\n" + L.filter(Boolean).join("\n"));
  add(
    "Slik kan du bruke denne",
    "Lim inn hele teksten i KI-en du bruker, og still for eksempel ett av disse spørsmålene:",
    ...ASKAI.map((q) => "- " + q),
    "Be den svare bare ut fra det som står her, og si fra når noe mangler.",
  );
  add("Hva KI mener er galt", r.wrong);
  if (r.fix) add("Forslaget", r.fix);
  add(
    "Tallene",
    r.n ? "- Mennesker i året: " + about(r.n) + " (SSB" + (caseSsb(r) ? ", " + caseSsb(r)[1] : "") + ")" : null,
    r.hours
      ? "- Timer med skjemaer i året" + usualOf(r) + ": " + about(r.hours) + ". Tiden er medianen i Oppgaveregisteret, som gjelder bedrifter."
      : null,
    r.over ? "- Koordinering, gjentakelser og dobbeltsjekk i året, hvis de fleste gjør det KI mener er vanlig: " + about(r.over) : null,
    "- KIs vekting: " +
      nf(r.w) +
      " av 100, nr. " +
      nf(r.place) +
      ". " +
      Object.entries(WEIGH)
        .map(([k, w]) => w[1] + " " + nf(r.parts[k], 0) + " av " + w[0])
        .join(", ") +
      ".",
    "- Kroner er ikke regnet ut. Ingen har målt det.",
  );
  add(
    "Veier man kan gå",
    ...waysOf(r).map(
      (w) =>
        "### " +
        w.t +
        (w.best ? " (KI ville begynt her)" : "") +
        "\n" +
        w.s +
        "\n- For: " +
        w.pro.join(" ") +
        "\n- Mot: " +
        w.con.join(" "),
    ),
  );
  add("Neste steg", ...stepsOf(r).map(([w, t]) => "- " + w + ": " + t));
  if (r.holes?.length) add("Dette manglet i reglene", ...r.holes.map((x) => "- " + x));
  if (r.asks?.length) add("Dette må noen avgjøre", ...r.asks.map((x) => "- " + x));
  if (r.own2text) add("Vedlegget", r.own2text);
  for (const g of Object.keys(CASEK)) {
    const L = impRow[g](r);
    if (!L.length) continue;
    add(
      CASEL[g],
      ...L.map((o) =>
        g === "err"
          ? "### " +
            o.name +
            "\n- Slik står det: «" +
            o.q +
            "»\n- Hva KI mener er galt: " +
            o.wrong +
            "\n- Forslag: " +
            o.fix +
            (o.b ? "\n- Ny tekst: «" + o.b + "»" : "") +
            "\n- Kilde: " +
            (o.links?.[1] || "–")
          : "- " + o.name + (o.dep >= 0 && g !== "deps" ? ". " + depName(o.dep) : "") + (o.links?.[1] ? ". " + o.links[1] : ""),
      ),
    );
  }
  let left = 5e5;
  const T = [];
  for (const d of r.docs.filter((d) => DATA.docs[d][1] < 2).slice(0, 12)) {
    const F = await readLaw(d);
    if (!F?.s) continue;
    const t = "### " + lawN2(DATA.docs[d][0]) + "\n\n" + F.s.map((s) => parN(s[0]) + " " + (s[1] || "") + "\n" + (s[2] || "")).join("\n\n");
    if (t.length > left) continue;
    left -= t.length;
    T.push(t);
  }
  if (T.length) add("Teksten i reglene, fra Lovdatas åpne filer", ...T);
  return H.join("\n\n");
}
const caseData = (r) => ({
  navn: r.name,
  type: IMPT[r.imp][0],
  modenhet: STEPS[r.step][0],
  laget_av_ki: r.imp !== "folk",
  ki: howsOf(r) + " " + kiWords(LDAY, OPUS),
  hva_er_galt: r.wrong,
  forslag: r.fix,
  mennesker_i_aaret: r.n || null,
  timer_i_aaret: r.hours || null,
  kis_vekting: {
    sum: r.w,
    plass: r.place,
    deler: r.parts,
    generated_by: WEIGHTS.generated_by,
    written_on: WEIGHTS.written_on,
    review_status: WEIGHTS.review_status,
  },
  veier: waysOf(r).map((w) => ({ navn: w.t, hva: w.s, for: w.pro, mot: w.con, ki_ville_begynt_her: !!w.best })),
  neste_steg: stepsOf(r).map(([hvem, hva]) => ({ hvem, hva })),
  beroert: Object.fromEntries(
    Object.keys(CASEK).map((g) => [CASEL[g], impRow[g](r).map((o) => ({ navn: o.name, lenke: o.links?.[1] || null }))]),
  ),
});
/* Which of Statistics Norway's tables the count of an event is from */
const SSBOF = {
    birth: "06990",
    fodt: "06990",
    dead: "10325",
    dod: "10325",
    gift: "09659",
    skilt: "09660",
    skiltbarn: "05703",
    stud: "08145",
    student: "08145",
    ufor: "11742",
    ufny: "11742",
    uf: "11828",
    aap: "13086",
    foretak: "13702",
    enk: "13702",
    bolig: "08948",
    ledig: "14454",
    styre: "13826",
    inn: "09203",
    ut: "09203",
    ute: "09203",
    flytt: "05540",
    move: "05540",
    skade: "10914",
    vold: "11628",
    adopt: "06683",
    voksen: "13586",
    psyk: "14821",
    syk: "14787",
    pens: "11730",
    jobb: "03781",
    age18: "14740",
    age67: "14740",
  },
  ssbOf = (e) => {
    const t = SSBOF[e.n] || SSBOF[e.by];
    return t ? ["https://www.ssb.no/statbank/table/" + t, "tabell " + t] : null;
  },
  caseSsb = (r) => (r.liv0 != null ? ssbOf(LIV[r.liv0]) : null);
/* ---- The picture: how far it reaches. In the middle the improvement; nearest what is changed, then what is used, and outermost the people and those who decide. ---- */
const RINGS = [
  ["docs", "err"],
  ["svc", "forms", "sol"],
  ["ev", "deps", "kom"],
];
function blast(r) {
  const ns = "http://www.w3.org/2000/svg",
    s = document.createElementNS(ns, "svg"),
    put = (t, o, w, into = s) => {
      const e = document.createElementNS(ns, t);
      for (const k in o) if (o[k] != null) e.setAttribute(k, o[k]);
      if (w != null) e.textContent = w;
      into.append(e);
      return e;
    },
    X = 330,
    Y = 235,
    RR = [78, 138, 200],
    rows = A.rows;
  s.setAttribute("viewBox", "-90 0 840 470");
  s.setAttribute("class", "blast");
  s.setAttribute("role", "group");
  s.setAttribute(
    "aria-label",
    "Hvor langt forbedringen når: " +
      Object.keys(CASEK)
        .map((g) => [impRow[g](r).length, CASEL[g].toLowerCase()])
        .filter((x) => x[0])
        .map((x) => x.join(" "))
        .join(", "),
  );
  for (const q of [...RR].reverse()) put("circle", { class: "ring", cx: X, cy: Y, r: q });
  const lines = put("g", { class: "ls" }),
    names = [],
    said = [];
  RINGS.forEach((G, i) => {
    const L = G.map((g) => [g, rows.filter((x) => x.g === g).sort((a, b) => b.size - a.size)]).filter((x) => x[1].length),
      cap = [16, 22, 26][i],
      tot = L.reduce((n, x) => n + Math.min(cap, x[1].length) + 2, 0);
    let at = -Math.PI / 2 + [0.3, -0.5, 0.15][i];
    for (const [g, all] of L) {
      const n = Math.min(cap, all.length),
        w = ((n + 2) / tot) * Math.PI * 2,
        mid = at + w / 2;
      all.slice(0, n).forEach((x, k) => {
        const a = L.length === 1 && n === 1 ? mid : at + ((k + 1.5) / (n + 2)) * w,
          px = X + Math.cos(a) * RR[i],
          py = Y + Math.sin(a) * RR[i],
          rad = clamp(5 + Math.sqrt(x.size || 0) / (g === "ev" ? 40 : 3), 5, i === 2 ? 13 : 10);
        put("line", { x1: X, y1: Y, x2: px, y2: py, style: "stroke:var(--" + CASEK[g][1] + ")" }, null, lines);
        const b = put("g", { class: "bn1", tabindex: 0, role: "button", "data-c": x.id, "aria-label": CASEK[g][0] + ": " + x.name });
        put("circle", { cx: px, cy: py, r: Math.max(rad + 5, 11), fill: "transparent" }, null, b);
        put("circle", { class: "n", cx: px, cy: py, r: rad, style: "fill:var(--" + CASEK[g][1] + ")" }, null, b);
        put("title", {}, x.name + ". " + x.why, b);
        if (i === 2) names.push([x.name.replace(/departementet$/, "dep."), px, py, rad, x.size]);
        b.addEventListener("click", () => choose(x));
        b.addEventListener("keydown", (e) => {
          if (e.key !== "Enter" && e.key !== " ") return;
          e.preventDefault();
          choose(x);
        });
      });
      at += w;
    }
  });
  // The outermost by name, the largest first, as long as there is room between them
  for (const [w, px, py, rad] of names.sort((a, b) => b[4] - a[4])) {
    const right = px >= X,
      y = py + 4;
    if (said.length > 11 || said.some(([r2, y2]) => r2 === right && Math.abs(y2 - y) < 19)) continue;
    said.push([right, y]);
    put(
      "text",
      { class: "gl", x: px + (right ? rad + 7 : -rad - 7), y, "text-anchor": right ? "start" : "end" },
      w.length > 25 ? w.slice(0, 24).trimEnd() + "…" : w,
    );
  }
  put("circle", { class: "core2", cx: X, cy: Y, r: 40 });
  // The improvement itself. AI's weight does not stand in it: everything else in the picture is counted
  put("title", {}, r.name, put("circle", { class: "core", cx: X, cy: Y, r: 24 }));
  return s;
}
/* The people behind the figure: how many it is by age, and what SSB's projection says of the years to come */
function casePeople(r) {
  const e = r.liv0 != null ? LIV[r.liv0] : null,
    bar = (L, unit) => {
      const m = Math.max(...L.map((x) => x[1]), 1);
      return el(
        "ul",
        { class: "cbars" },
        L.map(([w, n, go]) =>
          el(
            "li",
            {},
            go ? el("button", { type: "button", class: "lnk", onclick: go }, w) : el("span", {}, w),
            el("i", { style: "--p:" + Math.max(1, (n / m) * 100) + "%" }),
            el("b", {}, about(n) + (unit || "")),
          ),
        ),
      );
    };
  if (e) {
    const D = distOf(e),
      Y2 = [0, 10, 20, 30].map((q) => LIFE.y + q),
      N = D && r.n ? Y2.map((y) => [String(y), evN(e, y)]) : [],
      ages = D
        ? [
            [0, 17],
            [18, 29],
            [30, 44],
            [45, 66],
            [67, 79],
            [80, 120],
          ]
            .map(([a, b]) => [
              b > 100 ? a + " år +" : a + "–" + b + " år",
              D.reduce((n, [x, y, v]) => n + (v * Math.max(0, Math.min(b, y) - Math.max(a, x) + 1)) / (y - x + 1), 0),
            ])
            .filter((x) => x[1] >= 1)
        : [];
    return [
      el("p", {}, e.w + ": ", el("strong", {}, evSays(e)), "."),
      ages.length > 1 ? el("h5", {}, "Hvor gamle de er") : null,
      ages.length > 1 ? bar(ages) : null,
      N.length ? el("h5", {}, "Så mange blir det, hvis det skjer like ofte som i dag") : null,
      N.length ? bar(N) : null,
      lkSay(LKE[e.id]),
      ssbOf(e)
        ? el(
            "p",
            { class: "soft" },
            "Kilde: ",
            out(ssbOf(e)[0], "SSB, " + ssbOf(e)[1]),
            N.length ? [" og ", out("https://www.ssb.no/statbank/table/14740", "framskrivingen, tabell 14740")] : null,
          )
        : null,
    ];
  }
  const L = r.ev
    .map((i) => [LIV[i].w, evN(LIV[i]) || 0, () => choose(A.rows.find((x) => x.g === "ev" && x.o.liv === i))])
    .filter((x) => x[1])
    .sort((a, b) => b[1] - a[1]);
  if (L.length)
    return [
      el(
        "p",
        {},
        "Reglene ligger bak tjenester folk møter i ",
        el("strong", {}, times(r.ev.length, "livshendelse", "livshendelser")),
        ". Så mange er det i året:",
      ),
      bar(L.slice(0, 8)),
      el("p", { class: "soft" }, "SSBs tall. Ikke alle i hendelsen blir berørt av akkurat denne regelen."),
    ];
  const H = r.docs.length === 1 ? surf("tvillingen").rows[r.docs[0]] : null;
  if (H) {
    const Y3 = [...new Set([...Array(8)].map((_, i) => yearOf(TODAY) - 7 + i))].map((y) => [
      String(y),
      H.hits.filter((h) => yearOf(h) === y).length,
    ]);
    return [
      el("p", {}, "Vi har ikke tall for hvor mange mennesker dette gjelder. Slik er regelen blitt endret:"),
      Y3.some((x) => x[1]) ? bar(Y3) : el("p", { class: "soft" }, "Ingen endringer de siste åtte årene."),
      H.size ? el("p", {}, el("strong", {}, nf(H.size)), " dokumenter bygger på den.") : null,
    ];
  }
  return [el("p", { class: "soft" }, "Vi har ikke tall for hvor mange mennesker dette gjelder.")];
}
/* ---- The case itself ---- */
function caseDraw() {
  const on = isCase();
  let box = $("case");
  $("stage").classList.toggle("ca", on);
  if (!on) {
    if (box) box.hidden = true;
    return;
  }
  if (!box) {
    box = el("section", { id: "case", "aria-label": "Saken" });
    $("stage").append(box);
  }
  box.hidden = false;
  const r = caseOf(),
    mark2 = () => box.querySelectorAll("[data-c]").forEach((e) => e.classList.toggle("on", !!sel && e.dataset.c === sel.id));
  if (box.dataset.key === r.key) return mark2();
  box.dataset.key = r.key;
  box.scrollTop = 0;
  const done = new Set((store.steps ||= {})[r.key] || []),
    st = el("p", { role: "status", class: "soft" }),
    name = "forbedring-" + r.key.slice(0, 50),
    card = (h, c, ...x) => el("section", { class: "cc " + c }, el("h4", {}, h), ...x.flat().filter(Boolean)),
    W2 = waysOf(r),
    next2 = surf("forbedring").rows.find((x) => x.place === r.place + 1);
  box.replaceChildren(
    el(
      "header",
      {},
      el("button", { type: "button", class: "btn", onclick: () => (location.hash = "forbedring") }, "← Alle"),
      el(
        "ol",
        { class: "ctr", "aria-label": "Hvor langt den er kommet" },
        STEPS.map(([w], i) =>
          el("li", { class: i < r.step ? "was" : i === r.step ? "now" : "", "aria-current": i === r.step ? "step" : null }, w),
        ),
      ),
      next2 ? el("button", { type: "button", class: "lnk2", onclick: () => caseGo(next2) }, "Neste →") : null,
    ),
    el(
      "div",
      { class: "cgrid" },
      el(
        "section",
        { class: "cc c-what" },
        el("small", {}, IMPT[r.imp][0] + (r.sign ? " · Digdir arbeider med den" : "")),
        el("div", { class: "aih" }, kib(howsOf(r), LDAY), el("h3", {}, r.name)),
        el("h4", {}, "Hva KI mener er galt"),
        el("p", {}, r.wrong),
        r.fix ? el("h4", {}, "Forslaget") : null,
        r.fix ? el("p", { lang: fixLang(r) }, r.fix) : null,
        el(
          "div",
          { class: "acts" },
          r.liv0 != null || r.sol[0]
            ? el(
                "button",
                { type: "button", class: "pri", onclick: () => impTry(r) },
                r.step === 4 ? "Prøv hele prototypen" : "Prøv prototypen",
              )
            : null,
          r.imp === "rydding" || r.labr
            ? el(
                "button",
                {
                  type: "button",
                  class: "pri",
                  onclick: () => {
                    const k = r.err.find((k) => surf("feil").rows[k].b);
                    lawlabGo(r.labr || surf("lovlab").rows.find((z) => z.id === "rf" + k));
                  },
                },
                "Skriv teksten i Lovlab",
              )
            : null,
          el(
            "button",
            {
              type: "button",
              class: "btn",
              onclick: () => box.querySelector(".c-ki").scrollIntoView({ block: "center", behavior: calm ? "auto" : "smooth" }),
            },
            "Ta med til egen KI",
          ),
        ),
      ),
      el(
        "section",
        { class: "cc c-blast" },
        el("h4", {}, "Så langt når den"),
        el(
          "div",
          { class: "cleg" },
          Object.keys(CASEK).map((g, k) => {
            const n = impRow[g](r).length;
            return n
              ? el(
                  "button",
                  {
                    type: "button",
                    onclick: () => {
                      S.kinds = S.kinds.size === 1 && S.kinds.has(k) ? new Set(A.kinds.map((_, i) => i)) : new Set([k]);
                      apply();
                      aspBar();
                    },
                  },
                  el("i", { style: "background:var(--" + CASEK[g][1] + ")" }),
                  el("b", {}, nf(n)),
                  " " + (n === 1 ? CASEK[g][0] : CASEL[g]).toLowerCase(),
                )
              : null;
          }),
        ),
        blast(r),
      ),
      card(
        "Hvorfor den er nr. " + nf(r.place),
        "c-w",
        el("p", { class: "soft" }, "KI har gitt den vekt ", el("b", {}, nf(r.w) + " av 100"), ". Antallene er talt, vektene er KIs valg."),
        el(
          "ul",
          { class: "cbars w" },
          Object.entries(WEIGH).map(([k, [m, w, t]]) =>
            el(
              "li",
              { title: t },
              el("span", {}, w),
              el("i", { style: "--p:" + Math.max(1, (r.parts[k] / m) * 100) + "%" }),
              el("b", {}, nf(r.parts[k], 0) + " av " + m),
            ),
          ),
        ),
        r.liv0 != null && !r.n
          ? el("p", { class: "soft" }, "Vi har ikke funnet tall for hvor mange det gjelder, så tiden teller ikke med.")
          : null,
      ),
      el(
        "section",
        { class: "cc c-ways" },
        el("h4", {}, "Veier du kan gå"),
        el(
          "div",
          { class: "ways" },
          W2.map((w) =>
            el(
              "article",
              { class: w.best ? "best" : "" },
              waySketch(w),
              w.best ? el("small", { class: "bw" }, "KI ville begynt her") : null,
              el("b", {}, w.t),
              el("p", {}, w.s),
              el(
                "ul",
                {},
                w.pro.map((x) => el("li", { class: "yes" }, el("span", { class: "vh" }, "For: "), x)),
                w.con.map((x) => el("li", { class: "no" }, el("span", { class: "vh" }, "Mot: "), x)),
              ),
            ),
          ),
        ),
      ),
      card("Hvem det gjelder", "c-p", casePeople(r)),
      card(
        "Neste steg",
        "c-n",
        el(
          "ul",
          { class: "csteps" },
          stepsOf(r).map(([w, t], i) =>
            el(
              "li",
              {},
              el(
                "label",
                {},
                el("input", {
                  type: "checkbox",
                  checked: done.has(i) ? "" : null,
                  onchange: (e) => {
                    e.target.checked ? done.add(i) : done.delete(i);
                    store.steps[r.key] = [...done];
                    keep();
                  },
                }),
                el("span", {}, el("b", {}, w), " " + t),
              ),
            ),
          ),
        ),
        el("p", { class: "soft" }, "Det du krysser av, blir i denne nettleseren."),
      ),
      card(
        "Ta med til egen KI",
        "c-ki",
        el("p", {}, "Én fil med saken, veiene, feilene, lenkene og teksten i reglene."),
        el(
          "div",
          { class: "acts" },
          el(
            "button",
            { type: "button", class: "pri", onclick: async () => saveFile(name + ".md", await caseText(r), st) },
            "Last ned for KI",
          ),
          el(
            "button",
            {
              type: "button",
              class: "btn",
              onclick: async () => {
                try {
                  await navigator.clipboard.writeText(await caseText(r));
                  st.textContent = "Kopiert. Lim det inn i chatten.";
                } catch {
                  st.textContent = "Nettleseren lot oss ikke kopiere. Last ned filen i stedet.";
                }
              },
            },
            "Kopier",
          ),
          el(
            "button",
            { type: "button", class: "btn", onclick: () => saveFile(name + ".json", JSON.stringify(caseData(r), null, 2), st) },
            "Data (JSON)",
          ),
        ),
        st,
        el("h5", {}, "Spør for eksempel"),
        el(
          "ul",
          { class: "cq" },
          ASKAI.map((q) => el("li", {}, q)),
        ),
      ),
    ),
  );
  mark2();
}
/* To the text of one rule in Lovlab, with that row chosen */
function lawlabGo(row) {
  addEventListener(
    "hashchange",
    () => {
      const go = (n) => (A.id === "lovlab" ? row && sel !== row && choose(row) : n < 60 && setTimeout(() => go(n + 1), 80));
      setTimeout(() => go(0), 80);
    },
    { once: true },
  );
  location.hash = "lovlab";
}
/* ---- One's own proposal. It is kept in this browser and stands among the others at once, and can be sent in: then it is read, looked into and may come into the portal. ---- */
function ownRows(put) {
  for (const o of store.own || []) {
    const k = DATA.services.findIndex((s) => s[0] === o.about),
      d = k < 0 ? DATA.docs.findIndex((x) => x[1] < 2 && lawN2(x[0]) === o.about) : -1;
    put("folk", {
      name: o.name,
      own2: o.id,
      own2text: o.file || null,
      kk: [0],
      step: 0,
      ai: 0,
      svc: k >= 0 ? [k] : [],
      docs: d >= 0 ? [d] : k >= 0 ? surf("tjenester").rows[k].base : [],
      wrong: o.wrong,
      fix: o.fix,
      next: "Finn reglene som styrer det, og send forslaget inn.",
    });
  }
}
function impOwn() {
  const v = {},
    res = el("p", { role: "status", class: "soft" }),
    f = (id, w, long, o = {}) => {
      const q = { id, class: "f", oninput: (e) => (v[id] = e.target.value), ...o };
      return [el("label", { for: id }, w), long ? el("textarea", q) : el("input", q)];
    },
    text = () =>
      [
        v.iname,
        "Hva er vanskelig: " + v.iwrong,
        "Forslag: " + v.ifix,
        v.iabout ? "Gjelder: " + v.iabout : "",
        v.file ? "Vedlegg:\n" + v.file.slice(0, 3000) : "",
      ]
        .filter(Boolean)
        .join("\n\n"),
    d = $("dlg");
  d.className = "get";
  d.replaceChildren(
    el(
      "div",
      { class: "mh" },
      el("h2", {}, "Foreslå en forbedring"),
      el("button", { type: "button", class: "btn", onclick: () => d.close() }, "Lukk"),
    ),
    el(
      "form",
      {
        class: "own",
        onsubmit: (e) => {
          e.preventDefault();
          (store.own ||= []).unshift({
            id: "deg " + Date.now().toString(36),
            name: v.iname,
            wrong: v.iwrong,
            fix: v.ifix,
            about: v.iabout || "",
            file: v.file || "",
          });
          keep();
          impReady(1).then(() => caseGo(surf("forbedring").rows.find((r) => r.own2 === store.own[0].id)));
        },
      },
      ...f("iname", "Hva heter forslaget?", 0, { required: "", maxlength: 90 }),
      ...f("iwrong", "Hva er vanskelig i dag?", 1, { required: "", rows: 3, maxlength: 1500 }),
      ...f("ifix", "Hva foreslår du?", 1, { required: "", rows: 3, maxlength: 1500 }),
      ...f("iabout", "Hvilken tjeneste eller lov gjelder det?", 0, {
        list: "iabouts",
        maxlength: 160,
        placeholder: "Skriv og velg fra listen",
      }),
      el(
        "datalist",
        { id: "iabouts" },
        [...DATA.services.map((s) => s[0]), ...DATA.docs.filter((x) => x[1] === 0).map((x) => lawN2(x[0]))].map((w) =>
          el("option", { value: w }),
        ),
      ),
      el("label", { for: "ifile" }, "Har du skrevet det ned? Legg ved en tekstfil"),
      el("input", {
        id: "ifile",
        type: "file",
        accept: ".txt,.md,.csv,.json",
        onchange: async (e) => {
          const q = e.target.files[0];
          v.file = "";
          if (!q) return;
          if (q.size > 2e5) {
            res.textContent = "Filen er for stor. Den kan være opptil 200 kB.";
            e.target.value = "";
            return;
          }
          v.file = await q.text();
          res.textContent = "Lagt ved: " + q.name;
        },
      }),
      el(
        "p",
        { class: "soft" },
        "Ikke skriv om enkeltpersoner. Forslaget blir i denne nettleseren til du selv sender det. Når det er sendt, kan alle lese det.",
      ),
      el(
        "div",
        { class: "acts" },
        el("button", { type: "submit", class: "pri" }, "Legg det i katalogen"),
        el(
          "button",
          {
            type: "button",
            class: "btn",
            onclick: () => {
              if (!v.iname || !v.iwrong || !v.ifix) {
                res.textContent = "Fyll ut navnet, hva som er vanskelig, og forslaget først.";
                return;
              }
              feedback.st = { kind: "forslag", message: text().slice(0, 3900), source: "", says: "" };
              d.close();
              feedback();
            },
          },
          "Send det til oss",
        ),
      ),
      res,
    ),
  );
  if (!d.open) d.showModal();
}
