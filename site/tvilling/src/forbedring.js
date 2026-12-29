/* ---- The workbench for improvements, one for all the surfaces. An improvement is a thing of its own: what is wrong, what is proposed, whom and what it touches, how far it has
   come, and what is missing before somebody can decide. It is made from what the twin has already: the proposals for the events of a life, the errors in the rules, the texts
   from Lovlab, the prototypes that run from end to end, and what AI thinks is worth looking into on each surface. Nothing is counted twice, and no gain is said in kroner,
   for nobody has measured it. ---- */
const IMPK = [
    ["Innbygger", "sol"],
    ["Lov", "law"],
    ["Tjeneste", "svc"],
    ["Forvaltning", "in"],
    ["Kommune", "guide"],
  ],
  /* How far it has come. The last is empty, and says so. */
  STEPS = [
    ["Idé", "Verdt å undersøke"],
    ["Forslag", "Vi vet hva som er galt"],
    ["Ny tekst", "Regelen er skrevet om"],
    ["Prototype", "Kan prøves"],
    ["Hel prototype", "Fra start til vedtak"],
    ["Prøvd og vedtatt", "Ingen ennå"],
  ],
  IMPT = {
    hendelse: ["Livshendelse", "sol"],
    rydding: ["Rydding i regler", "law"],
    lab: ["Endring av regel", "reg"],
    demo: ["Tjeneste", "svc"],
    ide: ["Idé fra KI", "in"],
    folk: ["Forslag fra deg", "guide"],
  },
  /* The surface one comes from is the way in */
  IMPWAY = {
    borgerreisen: 0,
    lover: 1,
    lovendringer: 1,
    stortinget: 1,
    feil: 1,
    lovlab: 1,
    tjenester: 2,
    skjemaer: 2,
    losninger: 2,
    departement: 3,
    kommune: 4,
    min: 4,
  },
  IMPBY = new Map(),
  impMun = (k) => !DATA.services[k][4].startsWith("stat-"),
  impOf = (r) => {
    if (!RG || !r || r.imp) return [];
    const n = nodeId(r);
    return (n && IMPBY.get(n)) || [];
  };
/* What an improvement touches, from the services and the rules it is about */
function impTouch(x) {
  const docs = new Set(x.docs || []),
    svc = new Set(x.svc || []),
    dep = new Set(x.dept || []);
  for (const k of svc) {
    const s = surf("tjenester").rows[k];
    if (s.dep >= 0) dep.add(s.dep);
  }
  for (const d of docs) if (DATA.docs[d][2] >= 0) dep.add(DATA.docs[d][2]);
  return { docs: [...docs], svc: [...svc], deps: [...dep] };
}
function impRows() {
  const R = [],
    V = surf("tjenester").rows,
    T = surf("tvillingen").rows,
    evOf = new Map(),
    put = (type, x) => {
      const t = impTouch(x),
        mun = t.svc.some(impMun),
        kk = [...new Set([...x.kk, ...(mun ? [4] : [])])].sort((a, b) => a - b);
      R.push({
        id: "forb" + R.length,
        imp: type,
        kind: x.kk[0],
        dep: t.deps.length === 1 ? t.deps[0] : (x.own ?? -1),
        hits: [],
        changed: null,
        still: 1,
        ai: 1,
        size: t.docs.length + t.svc.length,
        color: IMPT[type][1],
        links: [null, null],
        base: t.docs,
        err: [],
        ev: [],
        sol: [],
        forms: [],
        rank: 0,
        ...x,
        ...t,
        kk,
        spec: { t: "forb", k: R.length },
      });
    };
  const S0 = surf("losninger").rows;
  LIV.forEach((e, i) => {
    const f = evFlow(i),
      b = burden(i),
      n = evN(e);
    f.K.forEach((k) => evOf.set(k, [...(evOf.get(k) || []), i]));
    put("hendelse", {
      name: fixAt(i)[0],
      liv0: i,
      kk: [0, 2, ...(f.err.length ? [1] : []), ...(b.co ? [3] : [])],
      step: FULL[e.id] ? 4 : 3,
      svc: f.K,
      docs: f.law,
      err: f.err,
      ev: [i],
      sol: S0.filter((s) => s.sol.ref === "liv" && s.sol.v === i),
      n,
      year: n ? burden(i, 1).sum * n : null,
      rank: n ? burden(i, 1).sum * n : b.sum,
      forms0: b.forms,
      wrong:
        e.w +
        ": på det meste " +
        nf(b.forms) +
        " skjemaer, " +
        nf(b.co + 1) +
        " organer og " +
        nf(b.again) +
        " opplysninger man gir på nytt.",
      fix: fixAt(i)[1],
      next: "Prøv prototypen med folk som har stått i det. Reglene må også tillate at organene deler det de vet.",
      sign: e.d ? "Digdir arbeider med denne livshendelsen." : null,
    });
  });
  const by = new Map();
  surf("feil").rows.forEach((f, k) => {
    const id = f.doc?.i ?? f.law;
    by.set(id, [...(by.get(id) || []), k]);
  });
  for (const [id, K] of by) {
    const F = K.map((k) => surf("feil").rows[k]),
      d = typeof id === "number" ? id : null,
      ready = F.filter((f) => f.b).length,
      svc = d == null ? [] : RG.svc.get(d) || [];
    F.sort((a, b) => a.w - b.w);
    put("rydding", {
      name: "Rett " + (F.length === 1 ? "feilen" : nf(F.length) + " feil") + " i " + (d == null ? F[0].law : lawN2(DATA.docs[d][0])),
      kk: [1, ...(svc.length ? [2] : []), ...(svc.some((k) => evOf.has(k)) ? [0] : [])],
      step: ready === F.length ? 2 : 1,
      docs: d == null ? [] : [d],
      svc,
      err: K,
      ev: [...new Set(svc.flatMap((k) => evOf.get(k) || []))],
      forms: d == null ? [] : RG.form.get(d) || [],
      dept: F[0].dep >= 0 ? [F[0].dep] : [],
      own: F[0].dep,
      rank: F.length * 10 + (d == null ? 0 : T[d]?.size || 0) / 10 + (F[0].w === 1 ? 50 : 0),
      wrong: F[0].wrong,
      fix: ready ? "KI har skrevet ny tekst for " + nf(ready) + " av " + nf(F.length) + "." : F[0].fix,
      next: "Departementet må si om KI har rett. Flere rettelser kan tas i samme lovendring.",
    });
  }
  surf("lovlab").rows.forEach((l) => {
    if (l.kind !== 0) return;
    const d = l.doc?.i;
    put("lab", {
      name: "Endre " + l.name,
      kk: [1, 3],
      step: 2,
      docs: d == null ? [] : [d],
      svc: [],
      rank: 60,
      wrong: l.eff || l.pro,
      fix: l.b,
      next: l.con ? "Mot forslaget: " + l.con : "En jurist må lese forslaget.",
      labr: l,
    });
  });
  for (const [k, d] of Object.entries(WD.demo)) {
    const s = S0.filter((q) => q.sol.ref === "demo" && q.sol.v === k),
      svc = s.flatMap((q) => q.base2);
    put("demo", {
      name: d.t,
      kk: [2, 0],
      step: 4,
      svc,
      docs: svc.flatMap((q) => V[q].base),
      ev: [...new Set(svc.flatMap((q) => evOf.get(q) || []))],
      sol: s,
      rank: 100,
      holes: d.g || [],
      asks: d.q || [],
      wrong: d.g?.length
        ? "Da KI bygget tjenesten, manglet reglene svar " + nf(d.g.length) + " steder."
        : "Reglene lot seg bygge, men noen spørsmål står igjen.",
      fix: "En hel prototype viser tjenesten fra søknad til vedtak.",
      next: "Noen må avgjøre " + nf((d.q || []).length) + " spørsmål som reglene lar stå åpne.",
    });
  }
  for (const [u, way] of Object.entries(IMPWAY)) {
    const s = surf(u);
    if (!s || /^(feil|lovlab|stortinget|min|borgerreisen)$/.test(u)) continue;
    for (const a of s.actions || []) {
      if (/^(nyttar|proto|vokser|eldre|b-.*)$/.test(a.id)) continue; // worth knowing, but nothing one can make better
      const L = a.idea ? [] : s.rows.filter(a.rows);
      if (!a.idea && !L.length && a.id !== "drift" && a.id !== "stotte") continue;
      put("ide", {
        name: a.name(L),
        kk: [way],
        step: 0,
        docs: L.filter((r) => r.i != null && DATA.docs[r.i][1] < 3).map((r) => r.i),
        svc: u === "tjenester" ? L.map((r) => V.indexOf(r)).filter((k) => k >= 0) : [],
        dept: u === "departement" ? L.map((r) => r.dep).filter((d) => d >= 0) : [],
        forms: u === "skjemaer" ? L.map((r) => s.rows.indexOf(r)) : [],
        sol: u === "losninger" ? L : [],
        kom: u === "kommune" ? L : [],
        rank: L.length,
        wrong: a.fact(L),
        fix: a.read,
        next: a.ask,
      });
    }
  }
  for (const u of U)
    if (u.dept)
      for (const a of u.actions.filter((a) => a.idea))
        put("ide", {
          name: a.name([]),
          kk: [3],
          step: 0,
          dept: [u.dept.m.d],
          own: u.dept.m.d,
          rank: 40,
          wrong: a.fact([]),
          fix: a.read || null,
          next: a.ask || "Politikerne må avgjøre det.",
        });
  ownRows(put);
  for (const r of R) impWeigh(r);
  const seen = new Map();
  [...R].sort((a, b) => b.w - a.w || b.rank - a.rank).forEach((r, i) => (r.place = i + 1));
  for (const r of R) {
    const k = caseKey(r),
      n = (seen.get(k) || 0) + 1;
    seen.set(k, n);
    r.key = n > 1 ? k + "-" + n : k;
  }
  return R;
}
const impRow = {
    ev: (r) => r.ev.map((i) => surf("borgerreisen").rows[i]),
    docs: (r) => r.docs.map((d) => surf("tvillingen").rows[d]).filter(Boolean),
    svc: (r) => r.svc.map((k) => surf("tjenester").rows[k]),
    forms: (r) => r.forms.map((k) => surf("skjemaer").rows[k]),
    err: (r) => r.err.map((k) => surf("feil").rows[k]),
    sol: (r) => r.sol,
    deps: (r) => r.deps.map((d) => surf("departement").rows.find((x) => x.dep === d)).filter(Boolean),
    kom: (r) => r.kom || [],
  },
  IMPL = [
    ["Prototyper som løser det", "sol"],
    ["Livshendelser", "ev"],
    ["Departementer", "deps"],
    ["Lover og forskrifter", "docs"],
    ["Mulige feil i reglene", "err"],
    ["Tjenester", "svc"],
    ["Skjemaer", "forms"],
    ["Kommuner", "kom"],
  ];
function impSurface() {
  const cnt = (h, g, f, o = {}) => ({ h, g, n: 1, v: (r) => f(r) || null, f: (r) => (f(r) ? nf(f(r)) : "–"), ...o });
  return {
    id: "forbedring",
    name: "Forbedringer",
    title: "Hva kan bli enklere, og hvem må gjøre noe?",
    about: "Forslag fra alle flatene på ett sted: livshendelser, feil i lover, ny lovtekst, prototyper og ideer fra KI.",
    src: "Lovdata, SSB, Digdir og tjenesteeierne, slik de er lest i tvillingen. KI har skrevet forslagene.",
    cats: 1,
    notime: 1,
    noDep: 1,
    from: YA,
    to: TODAY,
    min: YA,
    max: TODAY,
    rows: [],
    kinds: IMPK,
    kindLabel: "Perspektiv",
    group: (r) =>
      S && A.views[S.view][1] === "bars"
        ? r.deps.length === 1
          ? depName(r.deps[0])
          : r.deps.length
            ? "Flere departementer"
            : "Ikke bestemt"
        : IMPT[r.imp][0],
    area: () => "",
    kpis: (rows) => [
      [nf(rows.length), "forbedringer i utvalget", null, "sol"],
      [nf(rows.filter((r) => r.step >= 3).length), "har en prototype du kan prøve", null, "svc"],
      [nf(rows.filter((r) => r.step === 2).length), "har ny lovtekst klar til å bli lest", null, "law"],
    ],
    cols: [
      {
        h: "Vekt",
        n: 1,
        ki: 1,
        wd: 104,
        v: (r) => r.w,
        f: (r) => nf(r.w),
        tip: "KIs vekting, fra 0 til 100: tid, overhead, feil i reglene og hvor vidt den når. Åpne en forbedring for å se hva den består av.",
      },
      { h: "Type", v: (r) => IMPT[r.imp][0], wd: 158 },
      { h: "Modenhet", v: (r) => STEPS[r.step][0], wd: 140 },
      { h: "Forslaget", t: "text", wd: 300, v: (r) => r.fix || r.next },
      {
        h: "Mennesker i året",
        g: "Demografi",
        n: 1,
        v: (r) => r.n ?? null,
        f: (r) => (r.n ? about(r.n) : "–"),
        tip: "Hvor mange det gjelder. SSBs tall.",
        wd: 146,
      },
      {
        h: "Steg i året",
        g: "Tjenester",
        n: 1,
        ki: 1,
        v: (r) => r.year ?? null,
        f: (r) => (r.year ? about(r.year) : "–"),
        tip: "Skjemaer, koordineringer, det man gir på nytt og det som sjekkes dobbelt, ganget med hvor mange det gjelder. KI har talt.",
        wd: 126,
      },
      cnt("Feil", "Lover", (r) => r.err.length, { wd: 90 }),
      cnt("Regler", "Lover", (r) => r.docs.length, { wd: 100 }),
      cnt("Tjenester", "Tjenester", (r) => r.svc.length, { wd: 114 }),
      cnt("Livshendelser", "Tjenester", (r) => r.ev.length, { wd: 136 }),
      {
        h: "Departementer",
        g: "Hvem og hvor",
        multi: 1,
        wd: 230,
        vs: (r) => (r.deps.length ? r.deps.map(depName) : ["–"]),
        v: (r) => (r.deps.length > 2 ? nf(r.deps.length) + " departementer" : r.deps.map(depName).join(", ") || "–"),
      },
      { h: "Perspektiv", role: "kind", off: 1, v: (r) => r.kk.map((k) => IMPK[k][0]).join(", ") },
      { h: "Neste steg", off: 1, t: "text", wd: 300, v: (r) => r.next },
      { h: "Digdir", off: 1, v: (r) => (r.sign ? "Arbeider med den" : null) },
    ],
    sort: 0,
    views: [
      ["Arbeidsbenk", "bench", ""],
      ["Type", "groups", "Hver prikk er en forbedring."],
      ["Departement", "bars", "Hvor mange forbedringer hvert departement har en del i."],
    ],
    facts: (r) =>
      [
        ["Type", IMPT[r.imp][0]],
        ["Modenhet", STEPS[r.step][0] + ". " + STEPS[r.step][1]],
        ["Hva er galt", r.wrong],
        ["Forslaget", r.fix],
        r.n ? ["Gjelder", about(r.n) + " mennesker i året"] : [],
        r.year ? ["I dag", "opptil " + about(r.year) + " steg i året"] : [],
        ["Digdir", r.sign],
        ["Neste steg", r.next],
      ].filter((f) => f[1]),
    lists: (r) => IMPL.map(([w, k]) => [w, impRow[k](r)]),
    mark: [
      "KI har samlet og skrevet forslagene",
      "KI har skrevet forslagene, funnet feilene og koblet dem til regler, tjenester og livshendelser. Du bestemmer.",
      LDAY,
      OPUS,
    ],
    actions: [
      {
        id: "digdir",
        name: (L) => nf(L.length) + " prototyper passer med det Digdir arbeider med",
        rows: (r) => !!r.sign,
        fact: (L) => L.map((r) => r.name).join(", ") + ".",
        read: "Her er det alt et arbeid på tvers. Forslagene kan prøves der først.",
        ask: "Prøv dem i rekkefølge, og skriv ned hvilke regler som stopper dem.",
      },
      {
        id: "tekst",
        name: (L) => nf(L.length) + " lover og forskrifter har ny tekst klar",
        rows: (r) => r.step === 2,
        fact: (L) => "KI har skrevet ny tekst for alle feilene i " + nf(L.length) + " regler.",
        read: "Dette er det raskeste å gjøre noe med.",
        ask: "La en jurist lese ett departement om gangen.",
      },
      {
        id: "begge",
        name: (L) => nf(L.length) + " regler med feil styrer en livshendelse",
        rows: (r) => r.imp === "rydding" && r.ev.length > 0,
        fact: (L) => nf(L.length) + " regler med mulige feil ligger bak tjenester folk møter i en livshendelse.",
        read: "Her henger lovrydding og enklere tjenester sammen.",
        ask: "Rett reglene i samme arbeid som livshendelsen.",
      },
    ],
  };
}
/* The ones that can be tried, as a surface of their own */
function protoSurface() {
  const X = impSurface();
  return {
    ...X,
    id: "prototyper",
    name: "Prototyper",
    title: "Hvordan kan det se ut når det er enklere?",
    about: "Prototyper du kan prøve nå. Sakene er oppdiktet, reglene er ekte. Ingen av dem er i drift.",
    rows: [],
    kpis: (rows) => [
      [nf(rows.length), "prototyper i utvalget", null, "sol"],
      [nf(rows.filter((r) => r.step === 4).length), "går hele veien fra start til vedtak", null, "svc"],
      [nf(rows.filter((r) => r.sign).length), "gjelder en livshendelse Digdir arbeider med", null, "law"],
    ],
    views: [["Galleri", "gallery", ""], ...X.views.slice(1)],
    actions: X.actions.filter((a) => a.id === "digdir"),
  };
}
/* The improvements rest on the ties of the journey, which are read when somebody asks for them */
async function impReady(again) {
  if (!A) open("tvillingen");
  await graph();
  const X = surf("forbedring");
  if (!X || (X.rows.length && !again)) return;
  IMPBY.clear();
  X.rows.splice(0, X.rows.length, ...impRows());
  surf("prototyper").rows.splice(0, 9e3, ...X.rows.filter((r) => r.step >= 3));
  for (const r of X.rows) {
    if (r.imp === "ide") continue; // an idea about a hundred rules says little of each of them
    for (const n of [
      ...r.docs.map((d) => "d" + d),
      ...r.svc.map((k) => "s" + k),
      ...r.ev.map((i) => "h" + i),
      ...r.forms.map((k) => "f" + k),
      ...r.err.map((k) => "e" + k),
    ])
      IMPBY.has(n) ? IMPBY.get(n).push(r) : IMPBY.set(n, [r]);
  }
  for (const L of IMPBY.values()) L.sort((a, b) => a.place - b.place);
}
/* The first time a thing is looked at, its improvements are not read yet. They come into the panel when they are. */
function impSoon() {
  const X = surf("forbedring");
  if (!X || X.rows.length || impSoon.on || A.sim) return;
  impSoon.on = 1;
  impReady().then(() => sel && !osel && detail());
}
/* ---- The way in: "Forbedre" stands in the switch of five of the surfaces, and leads to the one workbench, seen from where one stands. The workbench has four parts: all the
   improvements, the errors in the rules, the prototypes and Lovlab. They belong to the surface one came from, so that the switch at the top still shows where one is. ---- */
const IMPS = ["forbedring", "feil", "prototyper", "lovlab"],
  IMPHOMES = ["Borgerreisen", "Lovverk", "Tjenester", "Forvaltningen", "Kommune"];
function impHome(name) {
  const at = NAV.findIndex((n) => n[1].includes("forbedring")),
    to = NAV.findIndex((n) => n[0] === (name || store.imph));
  if (name) store.imph = name;
  if (at < 0 || to < 0 || at === to) return;
  NAV[at][1].splice(0, 99, ...NAV[at][1].filter((x) => !IMPS.includes(x)));
  NAV[to][1].push(...IMPS);
}
function impGo() {
  const way = A.dept ? null : IMPWAY[partOf(A.id)], // a ministry has a part in all of them
    dep = A.dept ? A.name : null;
  impHome(navN());
  impGo.from = A.id;
  addEventListener(
    "hashchange",
    () => {
      const set = (n) => {
        if (A.id !== "forbedring") return n < 80 && setTimeout(() => set(n + 1), 100);
        S.cf = {};
        S.kinds = way == null ? new Set(IMPK.map((_, i) => i)) : new Set([way]);
        if (dep) S.cf.Departementer = { in: [dep] };
        shown = 60;
        apply();
        aspBar();
      };
      set(0);
    },
    { once: true },
  );
  location.hash = "forbedring";
}
/* ---- The workbench as a picture: one column for each step ---- */
const isBench = () => A?.views[S.view]?.[1] === "bench";
const impCard = (r) =>
  el(
    "button",
    {
      type: "button",
      class: "ic1" + (sel === r ? " on" : ""),
      "data-r": r.id,
      style: "--c:var(--" + IMPT[r.imp][1] + ")",
      onclick: () => caseGo(r),
    },
    el("small", {}, IMPT[r.imp][0] + (r.sign ? " · Digdir" : ""), el("i", { class: "iw", title: "KIs vekting, av 100" }, nf(r.w))),
    el("b", {}, r.name),
    el(
      "span",
      { class: "im" },
      [
        r.n ? about(r.n) + " i året" : null,
        r.ev.length && r.imp !== "hendelse" ? times(r.ev.length, "livshendelse", "livshendelser") : null,
        r.svc.length ? times(r.svc.length, "tjeneste", "tjenester") : null,
        r.err.length ? nf(r.err.length) + " feil" : null,
        r.docs.length > 1 ? nf(r.docs.length) + " regler" : null,
      ]
        .filter(Boolean)
        .slice(0, 3)
        .join(" · "),
    ),
  );
function benchDraw() {
  const on = isBench();
  let box = $("bench");
  $("stage").classList.toggle("bn", on);
  if (!on) {
    if (box) box.hidden = true;
    return;
  }
  if (!box) {
    box = el("section", { id: "bench", "aria-label": "Arbeidsbenk" });
    $("stage").append(box);
  }
  box.hidden = false;
  const key =
    vis.length + "|" + (vis[0]?.id || "") + "|" + (vis.at(-1)?.id || "") + "|" + [...S.kinds].join() + JSON.stringify(S.cf || {}) + S.q;
  if (box.dataset.key === key) {
    box.querySelectorAll(".ic1").forEach((c) => c.classList.toggle("on", !!sel && c.dataset.r === sel.id));
    return;
  }
  box.dataset.key = key;
  const N = innerWidth < 760 ? 5 : 12;
  box.replaceChildren(
    el(
      "header",
      {},
      el("h3", {}, "Fra idé til vedtak"),
      el("span", { class: "soft" }, "Tallet er hvor tungt KI veier den, av 100."),
      el("button", { type: "button", class: "btn", onclick: impOwn }, "Foreslå en forbedring"),
    ),
    el(
      "div",
      { class: "bcs" },
      STEPS.map(([w, say2], k) => {
        const L = vis.filter((r) => r.step === k).toSorted((a, b) => a.place - b.place);
        return el(
          "section",
          { class: "bc", "aria-label": w },
          el("h4", {}, w + " ", el("small", {}, nf(L.length))),
          el("p", {}, say2),
          L.slice(0, N).map(impCard),
          L.length > N
            ? el(
                "button",
                {
                  type: "button",
                  class: "lnk2",
                  onclick: () => {
                    setF(colBy("Modenhet"), { in: [w] });
                    $("tab").scrollIntoView({ block: "nearest" });
                  },
                },
                "Se alle " + nf(L.length) + " i tabellen",
              )
            : null,
        );
      }),
    ),
  );
}
/* ---- The prototypes as a gallery: what it is today, what it can be, and a way to try it. Last stands what could be built next. ---- */
const isGallery = () => A?.views[S.view]?.[1] === "gallery",
  impTry = (r) => (r.liv0 != null ? protoGo(r.liv0) : openWin(r.sol[0]));
/* Services that people meet in the most events, where they must send something in, and that no whole prototype is made for */
function nextToBuild() {
  const n = new Map(),
    has = new Set(
      surf("prototyper")
        .rows.filter((r) => r.step === 4)
        .flatMap((r) => r.svc),
    );
  LIV.forEach((e, i) => evFlow(i).K.forEach((k) => n.set(k, [...(n.get(k) || []), i])));
  return [...n]
    .filter(([k]) => !has.has(k) && asks(DATA.services[k][4]).how === "s")
    .sort((a, b) => b[1].length - a[1].length)
    .slice(0, 8);
}
function galleryDraw() {
  const on = isGallery();
  let box = $("gal");
  $("stage").classList.toggle("gl", on);
  if (!on) {
    if (box) box.hidden = true;
    return;
  }
  if (!box) {
    box = el("section", { id: "gal", "aria-label": "Prototyper" });
    $("stage").append(box);
  }
  box.hidden = false;
  const key = vis.map((r) => r.id).join();
  if (box.dataset.key === key) {
    box.querySelectorAll(".gc").forEach((c) => c.classList.toggle("on", !!sel && c.dataset.r === sel.id));
    return;
  }
  box.dataset.key = key;
  const pair = (a, z, w) => el("span", {}, el("b", {}, nf(a) + " → " + nf(z)), " " + w);
  box.replaceChildren(
    el("header", {}, el("h3", {}, "Prøv dem")),
    el("p", { class: "soft" }, "Tallene er i dag → målet, for én person på det meste. KI har talt."),
    el(
      "div",
      { class: "gcs" },
      vis
        .toSorted((a, b) => b.step - a.step || a.place - b.place)
        .map((r) => {
          const b = r.liv0 != null ? burden(r.liv0) : null;
          return el(
            "article",
            { class: "gc" + (sel === r ? " on" : ""), "data-r": r.id },
            el(
              "button",
              { type: "button", class: "gm", onclick: () => caseGo(r) },
              el("span", { class: "gs" }, r.liv0 != null ? nsign("h" + r.liv0, 26) : rsign("svc", 26)),
              el("small", {}, r.liv0 != null ? LIV[r.liv0].w + (r.sign ? " · Digdir" : "") : "Tjeneste"),
              el("b", {}, r.name),
              el(
                "span",
                { class: "gn" },
                b
                  ? [pair(b.forms, 1, "skjemaer"), pair(b.co + 1, 1, "organer")]
                  : el(
                      "span",
                      {},
                      el("b", {}, nf(r.holes.length || r.asks.length)),
                      r.holes.length ? " hull funnet i reglene" : " spørsmål må avgjøres",
                    ),
              ),
            ),
            el(
              "button",
              { type: "button", class: r.step === 4 ? "pri" : "btn", onclick: () => impTry(r) },
              r.step === 4 ? "Prøv hele" : "Prøv",
            ),
          );
        }),
    ),
    el("header", {}, el("h3", {}, "Neste å bygge")),
    el("p", { class: "soft" }, "Tjenestene folk møter i flest livshendelser, som krever et skjema og ikke har en hel prototype ennå."),
    el(
      "div",
      { class: "gcs nx" },
      nextToBuild().map(([k, I]) =>
        el(
          "article",
          { class: "gc" },
          el(
            "button",
            { type: "button", class: "gm", onclick: () => openWin(surf("tjenester").rows[k]) },
            el("small", {}, impMun(k) ? "Kommunal tjeneste" : "Statlig tjeneste"),
            el("b", {}, DATA.services[k][0]),
            el("span", { class: "gn" }, times(I.length, "livshendelse", "livshendelser")),
          ),
        ),
      ),
    ),
  );
}
/* ---- The whole case, in a window ---- */
WT2.forb = async (x) => {
  await impReady();
  const r = surf("forbedring").rows[x.k],
    i = r.liv0,
    hrs = i != null && r.n ? (burden(i, 1).forms * formMin() * r.n) / 60 : null,
    li = (L) =>
      el(
        "ul",
        {},
        L.map((w) => el("li", {}, w)),
      ),
    row = ([w, k]) => {
      const L = impRow[k](r);
      return L.length ? [k, w, L.length, [ulist(L, (q) => wbtn(q.name, specOf(q)), 100)]] : null;
    };
  return {
    r,
    A: surf("forbedring"),
    type: "Forbedring, " + low(IMPT[r.imp][0]),
    name: r.name,
    ai: ["", "KI har skrevet forslaget og koblet det til regler, tjenester og livshendelser.", LDAY],
    src: null,
    facts: [
      ["Modenhet", STEPS[r.step][0]],
      ["Perspektiv", r.kk.map((k) => IMPK[k][0]).join(", ")],
      r.n ? ["Gjelder i året", about(r.n) + " mennesker"] : null,
      r.deps.length ? ["Departementer", nf(r.deps.length)] : null,
      ["Digdir", r.sign ? "Arbeider med hendelsen" : null],
    ].filter((f) => f?.[1]),
    raw: {
      navn: r.name,
      type: IMPT[r.imp][0],
      modenhet: STEPS[r.step][0],
      hva_er_galt: r.wrong,
      forslag: r.fix,
      neste_steg: r.next,
      ...Object.fromEntries(IMPL.map(([w, k]) => [w, impRow[k](r).map((q) => q.name)])),
    },
    tabs: [
      [
        "sak",
        "Saken",
        0,
        [
          el("h3", {}, "Hva er galt"),
          el("p", {}, r.wrong),
          r.fix ? el("h3", {}, "Forslaget") : null,
          r.fix ? el("p", {}, r.fix) : null,
          i != null ? el("h3", {}, "For én person, på det meste") : null,
          i != null ? el("div", { class: "dkb" }, beforeAfter(i)) : null,
          el("h3", {}, "Hva er det verdt"),
          li(
            [
              r.year ? "I dag tar det opptil " + about(r.year) + " steg i året. Målet er ett skjema for hver." : null,
              hrs ? "Skjemaene tar opptil " + about(hrs) + " timer i året." : null,
              r.err.length ? "Gjør " + nf(r.err.length) + " mulige feil i reglene rette." : null,
              r.svc.length
                ? "Berører " +
                  times(r.svc.length, "tjeneste", "tjenester") +
                  " og " +
                  times(r.deps.length, "departement", "departementer") +
                  "."
                : null,
              "Kroner er ikke regnet ut. Ingen har målt hvor lang tid folk og saksbehandlere bruker.",
            ].filter(Boolean),
          ),
          r.holes?.length ? el("h3", {}, "Dette manglet i reglene") : null,
          r.holes?.length ? li(r.holes) : null,
          r.asks?.length ? el("h3", {}, "Dette må noen avgjøre") : null,
          r.asks?.length ? li(r.asks) : null,
          el("h3", {}, "Neste steg"),
          el("p", {}, r.next),
          el(
            "div",
            { class: "acts" },
            i != null
              ? el(
                  "button",
                  {
                    type: "button",
                    class: "pri",
                    onclick: () => {
                      $("dlg").close();
                      protoGo(i);
                    },
                  },
                  "Prøv prototypen",
                )
              : r.sol[0]
                ? el("button", { type: "button", class: "pri", onclick: () => openWin(r.sol[0]) }, "Se prototypen")
                : r.labr
                  ? el("button", { type: "button", class: "pri", onclick: () => openWin(r.labr) }, "Se teksten i dag og forslaget")
                  : null,
          ),
        ].filter(Boolean),
      ],
      ...IMPL.map(row).filter(Boolean),
    ],
  };
};
