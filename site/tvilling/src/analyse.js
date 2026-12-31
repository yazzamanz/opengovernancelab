/* ---- Analyser (Kommune): the reader chooses what stands on the vertical and the horizontal axis, and the page chooses the figure that suits them (analyse-regne.js). What is
   shown is a small report: the figure, what the numbers say, what to be careful with, and the sources. It can be shared as a link, taken to a spreadsheet, saved as a picture and
   printed. The figures are drawn as SVG, over the canvas the other pictures use. ---- */
Object.assign(ICO, { chart: '<path d="M4 4v16h16"/><path d="M8 16v-4M12 16V7M16 16v-6"/>' });
const ANA = {
  ready: null, // the promise of the years of every figure
  loaded: false,
  want: null, // the years a link or the last visit asked for, before the figures had their years
  fan: {}, // SSB's low and high alternative for one kommune
  span: {}, // the span the source gives around a figure, by figure and kommune
  col: new Map(), // the colour of each marked kommune, so that it keeps its own
  key: "",
  tip: null,
};
const isAna = () => A.views[S.view]?.[1] === "ana",
  sv = (t, a = {}, ...k) => {
    const e = document.createElementNS("http://www.w3.org/2000/svg", t);
    for (const [n, v] of Object.entries(a)) if (v != null && v !== false) typeof v === "function" ? e.addEventListener(n.slice(2), v) : e.setAttribute(n, v);
    e.append(...k.flat(9).filter((x) => x != null && x !== false));
    return e;
  },
  measOf = (id) => KS.meas.find((x) => x.id === id),
  ownC = () => S.place || S.hl[0]?.slice(1) || HOME.slice(1),
  /* Until the figures have their years, the time asked for is kept as it was asked for */
  anaHold = () => {
    const w = ANA.want;
    return w && !ANA.loaded && w.m === A.m && A.m.startsWith("fig-") && w.from != null ? { from: w.from, to: w.to, t: w.t, per: w.per } : {};
  },
  /* What a link or the last visit asks for, looked up again: an axis or a figure that no longer exists is left out */
  anaRecall = (s, k) => {
    if (typeof k.x === "string" && k.x !== A.m && (ANAX.some((a) => a[0] === k.x) || measOf(k.x))) s.x = k.x;
    if (ANAFIG[k.fig]) s.fig = k.fig;
    if (/^\d{4}$/.test(k.xy)) s.xy = k.xy;
    if (typeof k.by === "string" && k.by !== s.x && kByOf(k.by, A.measure().level)) s.by = k.by;
    if (QS.kommune.some((q) => q.id === k.th)) (store.qs ||= {}).kommune = k.th; // the theme a report was made in
    if (Array.isArray(k.hl)) s.hl = k.hl.filter((id) => A.rows.some((r) => r.id === id)).slice(0, 8);
    if (!ANA.loaded) ANA.want = { m: A.m, from: k.from, to: k.to, t: k.t, per: k.per };
  },
  shortN = (x) => asShown(x.short || x.name),
  lower1 = (s) => (/^([A-ZÆØÅ]{2}|\d)/.test(s) ? s : s[0].toLowerCase() + s.slice(1));
/* What each theme holds. A theme stands on its own: it has its figures, a first pair of axes and a few analyses to begin with. */
const ANATHEME = {
    "Befolkning og levekår": "befolkning",
    "Økonomi og gjeld": "okonomi",
    "Kommunen som arbeidsgiver": "okonomi",
    "Næring og arbeid": "verdiskaping",
    "Klima og natur": "klima",
    "Beredskap og brann": "klima",
  },
  ANAOWN = {
    befolkning: ["d80", "d18"],
    tjenester: ["plass", "hjelp", "fig-gebyr"],
    okonomi: ["free_reserve", "net_operating_result", "net_loan_debt", "rt", "rtsum", "grant", "adm", "care", "mix-use", "siden-free_reserve", "siden-net_loan_debt"],
    regler: ["local", "local1000", "lawn"],
    klima: ["climate-sea-level", "climate-precipitation", "ros"],
    verdiskaping: ["fh-neet", "age-work", "age-ratio", "dwork"],
  },
  // the same figure from the same table is under another name already
  ANADUP = ["fig-sparepenger", "fig-driftsresultat", "fig-gjeld", "care"],
  themeOf = (x) => {
    for (const [t, L] of Object.entries(ANAOWN)) if (L.includes(x.id)) return t;
    if (x.level === "b") return "bydel";
    if (x.since) return themeOf(measOf(x.since));
    if (x.topic) return /\bkr\b|kroner/i.test(x.short + x.name) && ANATHEME[x.topic] !== "klima" ? "okonomi" : ANATHEME[x.topic] || "tjenester";
    return x.part === "Hva tjenestene koster" ? "okonomi" : "befolkning";
  };
/* The figures that are worked out from what the page has already, and the two that are parts of a whole */
function anaMeas() {
  const K = DATA.kom,
    m = K.m,
    codes = K.rows.map((r) => r[0]),
    p14746 = m.old && measOf("old").src,
    each = (f) => Object.fromEntries(codes.map((c, i) => [c, f(c, i)]).filter((x) => x[1] && Object.keys(x[1]).length)),
    ages = (c, f) => Object.fromEntries(Object.entries(K.age["k" + c] || {}).map(([y, a]) => [y, f(a)])),
    put2 = (id, o, vals) => {
      const all = sortN(Object.values(vals).flatMap(Object.values));
      if (!all.length || measOf(id)) return;
      m[id] = vals;
      KS.meas.push({
        id,
        note: "",
        part: null,
        level: "k",
        unit: "",
        dec: 0,
        ...o,
        years: [...new Set(Object.values(vals).flatMap(Object.keys))].sort(),
        breaks: [1, 2, 3, 4].map((i) => all[Math.floor((all.length * i) / 5)]),
      });
    },
    r1 = (v) => Math.round(v * 10) / 10,
    ssb = "SSBs framskriving, hovedalternativet. Det første året er registrert.",
    uy = measOf("care").years.at(-1); // the money by service is of the same accounts
  for (const f of KOM.fig) {
    const x = measOf("fig-" + f[0]);
    if (x) Object.assign(x, { short: f[1], topic: f[3] });
  }
  for (const [id, w] of [
    ["free_reserve", "Sparepenger"],
    ["net_operating_result", "Netto driftsresultat"],
    ["net_loan_debt", "Netto lånegjeld"],
    ["old", "80 år eller eldre"],
    ["people", "Endring i folketallet"],
    ["fh-neet", "Unge uten jobb eller utdanning"],
    ["fh-low-income-children", "Barn i familier med lav inntekt"],
    ["ros", "Siste risikoanalyse"],
    ["climate-precipitation", "Økt nedbør"],
    ["climate-sea-level", "Havet stiger"],
    ["local", "Lokale forskrifter"],
    ["rt", "Rammetilskudd per innbygger"],
    ["adm", "Administrasjon, kr per innb."],
  ])
    if (measOf(id)) measOf(id).short = w;
  put2("innb", { name: "Innbyggere", unit: "", log: 1, zero: 1, note: ssb, src: p14746 }, each((c) => ages(c, add)));
  put2(
    "age-work",
    { name: "Andel som er 18–66 år", unit: "%", dec: 1, note: "De fleste som er i arbeid, er i denne alderen. " + ssb, src: p14746 },
    each((c) => ages(c, (a) => r1((a[1] / add(a)) * 100))),
  );
  put2(
    "age-ratio",
    { name: "Innbyggere 18–66 år for hver som er 80 år eller eldre", short: "18–66 år for hver på 80+", dec: 1, zero: 1, note: ssb, src: p14746 },
    each((c) => ages(c, (a) => (a[3] ? r1(a[1] / a[3]) : null))),
  );
  put2(
    "age-young",
    { name: "Andel som er under 18 år", unit: "%", dec: 1, note: ssb, src: p14746 },
    each((c) => ages(c, (a) => r1((a[0] / add(a)) * 100))),
  );
  put2(
    "mix-age",
    {
      name: "Aldersgruppene, del for del",
      short: "Aldersgruppene",
      log: 1,
      note: ssb,
      src: p14746,
      mix: {
        names: ["Under 18 år", "18–66 år", "67–79 år", "80 år og eldre"],
        cols: ["m2", "m3", "m4", "m5"],
        of: (c, y) => K.age["k" + c]?.[y] || null,
        share: 1,
        unit: "innbyggere",
      },
    },
    each((c) => ages(c, add)),
  );
  put2(
    "mix-use",
    {
      name: "Hva pengene går til, kroner per innbygger",
      short: "Hva pengene går til",
      unit: "kr",
      note: "Netto driftsutgifter uten administrasjon.",
      src: SSBt("12367"),
      mix: {
        names: K.use.names.map(asShown),
        cols: ["law", "svc", "guide", "reg", "form", "mute"],
        of: (c) => K.use.k["k" + c] || null,
        money: 1,
        unit: "kroner per innbygger",
      },
    },
    each((c) => (K.use.k["k" + c] ? { [uy]: add(K.use.k["k" + c]) } : null)),
  );
  const loc = m.local || {},
    pe = new Map(K.rows.map((r) => [r[0], r[3]]));
  put2(
    "local1000",
    {
      name: "Lokale forskrifter per 1 000 innbyggere",
      dec: 1,
      part: "Regler",
      note: "De vi har funnet i Norsk Lovtidend, delt på folketallet i dag. Noen kan være opphevet.",
      src: measOf("local")?.src,
    },
    each((c) => loc[c] && Object.fromEntries(Object.entries(loc[c]).map(([y, n]) => [y, r1((n / pe.get(c)) * 1000)]))),
  );
  put2(
    "lawn",
    {
      name: "Lover bak de lokale forskriftene",
      part: "Regler",
      note: "Hvor mange ulike lover og forskrifter kommunens egne regler bygger på.",
      src: measOf("local")?.src,
    },
    each((c, i) => (KOM.law[i].length ? { [measOf("local").years.at(-1)]: KOM.law[i].length } : null)),
  );
  kMeas();
}
/* Every figure of the kommuner by year. They lie in one file for each county, and are fetched the first time somebody comes to Analyser. */
function anaReady() {
  return (ANA.ready ||= (async () => {
    const C = [...new Set(DATA.kom.rows.map((r) => r[0].slice(0, 2)))],
      first = C.map((c) => DATA.kom.rows.find((r) => r[0].slice(0, 2) === c)[0]),
      got = await Promise.allSettled([getKm(first[0]).then(() => Promise.allSettled(first.slice(1).map(getKm)))]),
      m = DATA.kom.m;
    if (!KMD || got[0].status !== "fulfilled") throw Error("km");
    for (const f of KOM.fig) {
      const id = "fig-" + f[0],
        x = measOf(id),
        Y = KMD.f[f[0]]?.y;
      if (!x || !Y) continue;
      for (const [c] of DATA.kom.rows) {
        const w = kmOf(c)?.f[f[0]]?.[2];
        w?.forEach((v, i) => {
          if (v != null) (m[id][c] ||= {})[Y[i]] ??= v;
        });
      }
      x.years = [...new Set(Object.values(m[id]).flatMap(Object.keys))].sort();
    }
    for (const [c] of DATA.kom.rows) {
      const s = spanOf(kmOf(c)?.o.find((o) => o[0] === "climate-sea-level-span")?.[1]);
      if (s) (ANA.span["climate-sea-level"] ||= {})[c] = s;
    }
    ANA.missing = C.length - Object.keys(KMX).length;
    kYears();
    ANA.loaded = true;
  })().catch(() => {
    ANA.ready = null;
    ANA.failed = true;
  }));
}
/* When the years come, the time the reader asked for is put on: a link may name a year that was not there when it was opened */
function anaCame() {
  if (A.id !== "kommune") return;
  const w = ANA.want;
  ANA.want = null;
  ANA.key = "";
  if (A.m.startsWith("fig-")) {
    const s = recall({ ...snapV(), from: null, to: null, t: null, per: null, ...(w?.m === A.m ? w : {}) });
    Object.assign(S, { from: s.from, to: s.to, t: s.t, tf: null });
    if (w?.t == null) S.t = nowT();
  }
  rail();
  apply();
}
/* SSB's low and high alternative for one kommune, which has them for 2030, 2040 and 2050 */
function anaFan(c, x) {
  if (!["old", "people", "innb"].includes(x.id) || !c) return null;
  const P2 = ANA.fan[c];
  if (P2 === undefined) {
    ANA.fan[c] = null;
    getF("../data/kommune/" + c + ".json")
      .then((k) => {
        ANA.fan[c] = k.population || [];
        ANA.key = "";
        anaDraw();
      })
      .catch(() => (ANA.fan[c] = []));
  }
  if (!P2?.length) return null;
  const at = (s, g2, y) => P2.find((r) => r.series === s && r.group_id === "group:age:" + g2 && r.year === y)?.residents,
    Y = [...new Set(P2.filter((r) => r.series === "LLML").map((r) => r.year))].sort(),
    y0 = x.years[0],
    first = at("registered", "all", y0),
    of = (s, y) => {
      const all = at(s, "all", y),
        v = at(s, "80+", y);
      return all == null ? null : x.id === "innb" ? all : x.id === "old" ? (v == null ? null : (v / all) * 100) : first ? (all / first - 1) * 100 : null;
    },
    L = Y.map((y) => [y, of("LLML", y), of("HHMH", y)]).filter((r) => r[1] != null && r[2] != null);
  return L.length ? [[y0, null, null], ...L].map(([y, a, b]) => ({ x: +y, lo: a == null ? null : Math.min(a, b), hi: b == null ? null : Math.max(a, b) })) : null;
}
/* ---- What is on the axes now ---- */
function anaNow() {
  if (A.id !== "kommune") return fNow();
  const Y = A.measure(),
    lev = Y.level,
    word = ANAX.some((a) => a[0] === S.x) ? S.x : "",
    X = word ? null : measOf(S.x),
    x = word || (X && X.level === lev && X !== Y ? "tall" : "rad"),
    y = A.yr(S.t),
    all = A.rows.filter((r) => r.level === lev),
    V = vis.filter((r) => r.level === lev),
    G = V.length >= 8 ? V : all,
    home = lev === "k" ? all.find((r) => r.code === ownC()) || null : null,
    pick = sel?.level === lev && all.includes(sel) ? sel : null,
    own = pick || home, // the one pressed in the table or the figure is the one the figure and the words are about
    hi = [...new Set([own, home, ...S.hl.map((id) => all.find((r) => r.id === id)), ...(V.length < 8 ? V : []), ...V.filter((r) => checked.has(r.id))])].filter(Boolean).slice(0, 8),
    q = {
      x,
      mix: !!Y.mix && x !== "tall",
      money: !!Y.mix?.money,
      years: Y.years.length,
      n: G.length,
      one: !!own,
      unsure: !!ANA.span[Y.id],
      date: Y.unit === "år",
    },
    pb0 = Y.mix ? null : kByOf(S.by, lev), // parts of a whole have their own colours
    pb = pb0 && pb0.id !== x && pb0.id !== "#" + Y.id ? pb0 : null,
    figs = kFirst(figsFor(q), !!pb),
    X2 = x === "tall" ? X : null,
    xy = X2 ? (X2.years.includes(S.xy) ? S.xy : nearY(X2.years, y)) : null;
  // A press gives no other figure than the one that stands there
  return { Y, X: X2, x, y, xy, all, G, own, pick, hi, figs, pb, dots: pb && fHues(pb, x !== "rad"), fig: figs.includes(S.fig) ? S.fig : kFirst(figsFor({ ...q, one: !!home }), !!pb)[0], q, part: G.length < all.length };
}
const aval = (r, x, y) => DATA.kom.m[x.id]?.[r.code]?.[y] ?? null,
  anaColOf = (n, r) => {
    if (r === n.own) return "svc";
    const C2 = ["guide", "reg", "sol", "form"];
    if (!ANA.col.has(r.id)) ANA.col.set(r.id, C2[ANA.col.size % C2.length]);
    return ANA.col.get(r.id);
  },
  groupsOf = (n) => {
    const m = new Map(),
      size = (r) => ANASIZE.findIndex(([k]) => r.people < k);
    for (const r of n.G) {
      const k = n.x === "str" ? size(r) : n.x === "fylke" ? r.fylke : KDIV[n.x].val(r);
      if (k == null) continue;
      (m.get(k) || m.set(k, []).get(k)).push(r);
    }
    const L = [...m].map(([k, R]) => ({ k, name: n.x === "str" ? ANASIZE[k][1] : asShown(k), R })),
      o = KDIV[n.x]?.L;
    return n.x === "str" ? L.sort((a, b) => a.k - b.k) : o ? L.sort((a, b) => o.indexOf(a.k) - o.indexOf(b.k)) : L;
  },
  xName = (n) => (n.X ? shortN(n.X) : ANAX.find((a) => a[0] === n.x)[1]),
  /* The name of the analysis, on the page, in a link and on a file */
  anaTitle = (n = anaNow()) => {
    if (n.fl) return fTitle(n);
    const w = shortN(n.Y);
    return n.x === "tall"
      ? w + " mot " + lower1(shortN(n.X))
      : n.x === "tid"
        ? w + " over tid"
        : n.x === "fylke"
          ? w + (n.Y.level === "b" ? " etter by" : " etter fylke")
          : n.x === "str"
            ? w + " etter størrelse på kommunen"
            : KDIV[n.x]
              ? w + " etter " + lower1(asShown(KDIV[n.x].name))
            : n.x === "sted"
              ? w + " på kartet"
              : w + (n.Y.level === "b" ? " i bydelene" : " i kommunene");
  },
  anaTime = (n) =>
    n.x === "tid" ? n.Y.years[0] + "–" + n.Y.years.at(-1) : n.X && n.xy !== n.y ? n.y + ", og " + n.xy + " for tallet på x-aksen" : n.y,
  /* One kommune chosen in the main menu narrows the rows to those like it, so the report says that the middle kommune is among them */
  anaLike = () => (S.place ? " (" + komName(S.place) + " og de som ligner)" : ""),
  /* What goes with a link: the variables, the year and who is marked, in words, so that the one who gets it knows what it is before it is opened */
  anaWords = (n = anaNow()) => (n.fl ? fWords2(n) : kWords(n)),
  kWords = (n) =>
    [
      "Y-aksen: " + n.Y.name,
      "X-aksen: " + (n.X ? n.X.name : ANAX.find((a) => a[0] === n.x)[1]),
      kHueW(n) ? "Fargene: " + asShown(n.pb.name) : null,
      "År: " + anaTime(n),
      n.hi.length ? "Uthevet: " + n.hi.map((r) => r.name).join(", ") : null,
      n.part ? "Utvalg: " + nf(n.G.length) + " av " + nf(n.all.length) + " kommuner" + anaLike() : null,
    ].filter(Boolean);
/* ---- The two axes, in the left bar ---- */
function anaRail() {
  const n = anaNow(),
    T = QS.kommune.map((q) => [q.id, q.n]).concat([["bydel", "Bydeler i Oslo, Bergen, Stavanger og Trondheim"]]),
    here = qOf().id,
    order = [here, ...T.map((t) => t[0]).filter((t) => t !== here)],
    name = Object.fromEntries(T),
    opts = (L, now) =>
      order
        .map((t) => [t, L.filter((x) => themeOf(x) === t)])
        .filter((x) => x[1].length)
        .map(([t, L2]) =>
          el(
            "optgroup",
            { label: name[t] },
            [...L2]
              .sort((a, b) => !!b.mix - !!a.mix || a.name.localeCompare(b.name, "nb"))
              .map((x) => el("option", { value: x.id, selected: x.id === now ? "" : null }, x.name)),
          ),
        ),
    M2 = KS.meas.filter((x) => !ANADUP.includes(x.id) || x.id === A.m || x.id === S.x),
    pick = (id, label, kids, f) =>
      el(
        "div",
        { class: "axis" },
        el("label", { class: "lab", for: id }, label),
        el("select", { class: "f", id, onkeydown: askFirst, onchange: (e) => f(e.target.value) }, kids),
      ),
    onMap = A.views[S.view][1] === "map",
    x = onMap ? "sted" : n.x === "tall" ? n.X.id : n.x;
  return [
    kAsk(n),
    el("b", { class: "lab own" }, "Eller sett sammen selv"),
    pick("mea", "Y-aksen: hva vil du forstå?", opts(M2, A.m), (v) => anaSet(v, null)),
    n.X
      ? el(
          "button",
          { type: "button", class: "lnk swap", onclick: () => anaSet(n.X.id, n.Y.id), title: "Bytt plass på de to aksene" },
          ico("sort", 16),
          "Bytt om aksene",
        )
      : null,
    pick(
      "xax",
      "X-aksen: sett det opp mot",
      [
        el(
          "optgroup",
          { label: "Del opp etter" },
          ANAX.filter((a) => !(n.Y.level === "b" && ANAGRP.includes(a[0]) && a[0] !== "fylke") && !(a[0] === "robek" && !rbOn()) && !(a[0] === "tid" && n.Y.years.length < 2 && x !== "tid")).map(([k, w]) =>
            el("option", { value: k, selected: k === x ? "" : null }, n.Y.level === "b" ? { fylke: "By", rad: "Alle bydelene på rad" }[k] || w : w),
          ),
        ),
        ...opts(
          M2.filter((z) => z.level === n.Y.level && z.id !== A.m && !z.mix),
          x,
        ),
      ],
      (v) => anaSet(null, v),
    ),
    n.X && n.X.years.length > 1 && !(n.X.years.includes(n.y) && !S.xy)
      ? pick(
          "xyr",
          "Året for tallet på x-aksen",
          [
            el("option", { value: "", selected: S.xy ? null : "" }, "Følger tidslinjen (" + nearY(n.X.years, n.y) + ")"),
            n.X.years.map((y) => el("option", { value: y, selected: S.xy === y ? "" : null }, y)),
          ],
          (v) => {
            S.xy = v;
            ANA.key = "";
            rail();
            mark();
          },
        )
      : null,
    n.Y.mix || onMap ? null : kColours(n, opts, M2),
  ].filter(Boolean);
}
const ANATH = { punkt: "scatter", linje: "fan", stolper: "cols", prikker: "swarm", fordeling: "hist", rang: "bars", kake: "pie", stabel: "cols", areal: "stream", trapp: "steps", kart: "map" },
  anaQ = (a, b) => {
    const Y = measOf(a) || KS.meas[0],
      w = ANAX.some((k) => k[0] === b);
    return {
      x: w ? b : "tall",
      mix: !!Y.mix && w,
      money: !!Y.mix?.money,
      years: Y.years.length,
      n: 357,
      unsure: Y.id === "climate-sea-level",
      date: Y.unit === "år",
    };
  };
/* A new choice on an axis. A place on the map is a picture of its own; every other choice is drawn here. */
function anaSet(y, x, xy = "", o = null) {
  const id = A.views.findIndex((v) => v[1] === (x === "sted" ? "map" : "ana")),
    onMap = A.views[S.view][1] === "map";
  if (x != null) {
    S.x = x === "sted" ? S.x : x;
    S.view = id;
  } else if (!onMap) S.view = id;
  if (x != null || y != null) S.fig = "";
  S.xy = xy;
  if (o) [S.by, S.fig] = [o.by || "", o.fig || ""]; // a ready-made question brings its colours, and its year
  ANA.key = "";
  if (y != null && y !== A.m) {
    if (S.x === y) S.x = A.m; // the two change places
    setMeasure(y);
    S.t = nowT();
  }
  if (S.x === A.m) S.x = "rad";
  if (o) {
    S.t = o.t ? clamp(num(KTO + "-12-31"), S.from, S.to) : nowT();
    S.tf = null;
  }
  if (S.by === S.x || S.by === "#" + A.m || !kByOf(S.by, A.measure().level)) S.by = "";
  rail();
  apply();
}
/* ---- The report ---- */
function anaDraw() {
  const B = $("ana"),
    on = isAna();
  B.hidden = !on;
  $("stage").classList.toggle("ana", on);
  if (!on) {
    ANA.key = "";
    return;
  }
  if (A.id === "kommune" && !ANA.ready && !ANA.failed) anaReady().then(anaCame); // once, or the time asked for would be put on and taken off again
  const n = anaNow(),
    wide = innerWidth > 760,
    w0 = B.clientWidth || $("stage").clientWidth || 600,
    w = Math.max(280, Math.floor(w0 - (wide ? 36 : 28))),
    names = n.fl ? ANAFFIG : ANAFIG,
    key = (n.fl ? [A.id, n.ym.id, n.xm?.id || n.cat?.id || n.x, (n.by || n.pb)?.id, n.sz?.id, fReady(), n.fig, n.R.length, n.R[0]?.id, n.sum, S.from, S.t, n.hi.map((r) => r.id).join(), w, B.clientHeight, stamp] : [
      n.Y.id,
      n.x,
      n.X?.id,
      n.xy,
      n.fig,
      n.pb?.id,
      n.x === "tid" ? S.from + "-" + S.to : "",
      n.G.length,
      n.G[0]?.id,
      n.hi.map((r) => r.id).join(),
      w,
      B.clientHeight,
      ANA.loaded,
      ANA.fan[n.own?.code]?.length,
      stamp,
    ]).join("|"),
    now = key + "|" + n.y;
  if (ANA.now === now && ANA.key === key) return;
  const same = ANA.key === key;
  ANA.now = now;
  // While the time runs, the points move and the rest stands
  if (same && ANA.step) {
    ANA.step(n);
    anaWordsIn(n);
    return;
  }
  ANA.key = key;
  ANA.step = null;
  const top = B.scrollTop,
    is = [A.id, anaTitle(n), n.fig].join("|"),
    stays = ANA.is === is,
    fresh = !!n.pick && ANA.pick !== n.pick.id,
    h = clamp((wide ? B.clientHeight : 520) - 262, 270, 620),
    svg = (n.fl ? FDRAW : ANADRAW)[n.fig](n, w, h);
  B.replaceChildren(
    el(
      "header",
      { class: "anh" },
      el("h2", { id: "anat" }, anaTitle(n)),
      el("p", { class: "soft", id: "anas" }),
      el("p", { id: "anl" }),
    ),
    el(
      "div",
      { class: "anf" },
      el(
        "div",
        { class: "chips", role: "group", "aria-label": "Figur" },
        n.figs.map((k, i) =>
          el(
            "button",
            {
              type: "button",
              class: "chip",
              "aria-pressed": k === n.fig,
              title: names[k][1],
              onclick: () => {
                S.fig = i ? k : "";
                ANA.key = "";
                mark();
              },
            },
            names[k][0],
          ),
        ),
      ),
      anaTake(),
    ),
    el(
      "figure",
      { class: "anb" + ((n.fl ? n.by || n.pb : kHueW(n)) ? " top" : "") },
      svg,
      el("figcaption", { id: "anak" }, anaLegend(n)),
      el("div", { id: "anap", hidden: "" }),
    ),
    el("div", { class: "ant", id: "ant" }),
    el("p", { id: "anst", class: "soft", role: "status" }),
  );
  ANA.tip = $("anap");
  anaWordsIn(n);
  ANA.step?.(n);
  B.scrollTop = same || stays ? top : 0;
  [ANA.is, ANA.pick] = [is, n.pick?.id];
  if (fresh) {
    svg.classList.add("pop");
    const m = svg.querySelector(".pk"),
      a = m?.getBoundingClientRect(),
      b = B.getBoundingClientRect();
    if (wide && a && (a.bottom > b.bottom - 12 || a.top < b.top + 12)) B.scrollTop += (a.top + a.bottom) / 2 - (b.top + b.bottom) / 2;
  }
}
/* One button for all that can be taken along, so that the figure has the room */
function anaTake() {
  const M2 = el("div", { id: "anm", popover: "", class: "pop anm" }),
    b = el("button", { type: "button", class: "btn", id: "anmb", popovertarget: "anm", title: "Del rapporten, eller last den ned" }, ico("link", 16), "Del og last ned", ico("chev", 14)),
    one = (k, t, d, f) =>
      el(
        "button",
        {
          type: "button",
          class: "big2",
          onclick: () => {
            M2.hidePopover();
            f();
          },
        },
        ico(k, 20),
        el("span", {}, el("b", {}, t), el("small", {}, d)),
      );
  M2.append(
    one("link", "Kopier lenke", "Åpner den samme rapporten hos mottakeren", () => share(viewNow(), anaTitle(), anaWords(), null)),
    one("sheet", "CSV til Excel", "Tallene bak figuren, og kildene", anaCsv),
    one("load", "Bilde", "Figuren som bilde (SVG)", anaPic),
    one("doc", "Skriv ut", "Skriv ut eller lagre som PDF", () => {
      const d = $("ant").querySelector("details");
      if (d) d.open = true; // on paper nothing can be unfolded
      print();
    }),
  );
  M2.addEventListener("toggle", (e) => e.newState === "open" && near2(M2, b));
  return el("div", { class: "ana2" }, b, M2);
}
/* The words of the report: worked out by the page from the numbers, never by AI */
function anaWordsIn(n) {
  if (n.fl) return fWordsIn(n);
  $("anas").textContent =
    anaTime(n) +
    ". " +
    (n.part ? nf(n.G.length) + " av " + nf(n.all.length) : nf(n.G.length)) +
    (n.Y.level === "b" ? " bydeler" : " kommuner") +
    (n.part ? anaLike() : "") +
    (outN(n).length ? ". Uthevet: " + listW(outN(n).map((r) => r.name)) : "") +
    ".";
  const src = [n.Y, n.X, kHueW(n)?.src && kHueW(n)].filter(Boolean).filter((x, i, L) => L.findIndex((z) => z.src[1] === x.src[1]) === i);
  const T = anaSays(n),
    hue = kHueW(n),
    next = kTries().find(kIs)?.[3].next,
    more = [...T.slice(2), ...anaCare(n), ...(hue?.tip ? [asShown(hue.name) + ": " + asShown(typeof hue.tip === "function" ? hue.tip() : hue.tip)] : []), ...[n.Y, n.X].filter((x) => x?.note).map((x) => (n.X ? shortN(x) + ": " : "") + asShown(x.note))],
    open = $("ant").querySelector("details")?.open;
  // The answer stands over the figure, so that one knows what to look for
  $("anl").replaceChildren(T.slice(0, 2).join(" "), " ", el("span", { class: "soft" }, "Regnet ut av siden."));
  $("ant").replaceChildren(
    ...(next ? [el("p", {}, el("b", {}, "Spør videre: "), next)] : []),
    ...(KREAD[n.fig] ? [el("p", { class: "soft" }, KREAD[n.fig])] : []),
    el(
      "div",
      { class: "ans" },
      el(
        "span",
        { class: "soft" },
        src.length > 1 ? "Kilder: " : "Kilde: ",
        src.flatMap((x, i) => [i ? (i === src.length - 1 ? " og " : ", ") : "", out(x.src[1], x.src[0])]),
      ),
      more.length ? el("details", { open: open ? "" : null }, el("summary", {}, "Mer om tallene"), el("ul", {}, more.map((t) => el("li", {}, t)))) : null,
    ),
  );
}
const /* The kommuner that stand out in this figure: some figures have room for one only */
  outN = (n) => (["punkt", "linje", "fordeling", "rang", "prikker"].includes(n.fig) ? n.hi : [n.own].filter(Boolean)),
  listW = (L) => L.join(", ").replace(/, ([^,]*)$/, " og $1"),
  fm = (v, x) => (v == null ? "ikke tall" : A.fmt(v, x)),
  /* The points of two figures: [across, up, row]. The number of residents spans from hundreds to hundreds of thousands, so it stands on a scale by tens. */
  pairs = (n, R = n.G) => R.map((r) => [aval(r, n.X, n.xy), aval(r, n.Y, n.y), r]).filter((p) => p[0] != null && p[1] != null && !(n.X.log && p[0] <= 0) && !(n.Y.log && p[1] <= 0)),
  bent = (n) => (p) => [n.X.log ? Math.log10(p[0]) : p[0], n.Y.log ? Math.log10(p[1]) : p[1]],
  serie = (r, x) =>
    x.years
      .map((y) => [+y, aval(r, x, y)])
      .filter((p) => p[1] != null),
  projected = (x) => x.years.length > 20 && +x.years.at(-1) > +iso(TODAY).slice(0, 4) + 5,
  /* The years ahead for a figure nobody has projected: our own straight line. Not for a count that only grows, a year or a figure SSB has projected. */
  trend = (P, x) => (projected(x) || x.unit === "år" || x.id === "local" || x.id === "local1000" ? [] : ahead5(P, 5, x.unit === "%" && x.id !== "net_operating_result" && P.every((p) => p[1] >= 0) ? 0 : null)),
  medSerie = (n) => n.Y.years.map((y) => ({ x: +y, ...midOf(n.G.map((r) => aval(r, n.Y, y))) })).filter((q) => q.q2 != null),
  /* The parts of a whole for several kommuner together. Kroner per resident are weighted by how many live there. */
  partsOf = (n, R, y = n.y) => {
    const M2 = n.Y.mix,
      s = M2.names.map(() => 0);
    let p = 0;
    for (const r of R) {
      const v = M2.of(r.code, y);
      if (!v) continue;
      const k = M2.money ? r.people : 1;
      p += k;
      v.forEach((z, i) => (s[i] += z * k));
    }
    return M2.money ? s.map((z) => (p ? z / p : 0)) : s;
  };
function anaSays(n) {
  const L = kSays(n),
    t = kHueW(n) && kToneSays(n);
  if (t) L.splice(1, 0, t);
  const c = kCorner(n);
  if (c?.t) L.unshift(c.t);
  return L.map((s) => s.replace(/\.\.(?= |$)/g, ".")); // «kr per innb.» at the end of a sentence
}
function kSays(n) {
  const { Y, X, own, y } = n,
    who = Y.level === "b" ? "bydelene" : "kommunene",
    m = midOf(n.G.map((r) => aval(r, Y, y))),
    ov = own && aval(own, Y, y),
    L = [];
  if (n.q.mix) {
    const P2 = partsOf(n, n.G),
      t = add(P2),
      I = P2.map((_, i) => i).sort((a, b) => P2[b] - P2[a]),
      pc1 = (v, s) => nf((v / s) * 100) + " prosent";
    if (!t) return ["Vi har ikke tall for dette utvalget."];
    L.push((n.part ? "I utvalget" : "I landet") + " er den største delen " + lower1(Y.mix.names[I[0]]) + ", med " + pc1(P2[I[0]], t) + ". Så følger " + lower1(Y.mix.names[I[1]]) + " med " + pc1(P2[I[1]], t) + ".");
    const O = own && Y.mix.of(own.code, y);
    if (O) {
      const to = add(O),
        d = O.map((v, i) => [v / to - P2[i] / t, i]).sort((a, b) => Math.abs(b[0]) - Math.abs(a[0]))[0];
      if (Y.mix.money)
        L.push(own.name + " bruker " + nf(to) + " kroner per innbygger. Snittet er " + nf(t) + ".");
      L.push("Det som skiller " + own.name + " mest ut, er " + lower1(Y.mix.names[d[1]]) + ": " + pc1(O[d[1]], to) + " mot " + pc1(P2[d[1]], t) + ".");
    }
    return L;
  }
  if (!m.n) return ["Kilden har ikke tall for dette året."];
  if (n.x === "tall") {
    const P2 = pairs(n);
    if (P2.length < 8) return ["Det er for få kommuner med begge tallene til å si noe om sammenhengen."];
    const B2 = P2.map(bent(n)),
      r = rankCorr(B2),
      f = lineFit(B2);
    if (r != null)
      L.push(
        "Det er " +
          corrW(r) +
          " mellom de to tallene, men figuren viser ikke årsaken" +
          (Math.abs(r) < 0.15 ? "." : ": Jo høyere tall for " + lower1(shortN(X)) + ", jo " + (r > 0 ? "høyere" : "lavere") + " er oftest tallet for " + lower1(shortN(Y)) + "."),
      );
    const o = own && pairs(n, [own])[0];
    if (o && f) {
      const b = bent(n)(o),
        g0 = f.at(b[0]),
        g2 = Y.log ? 10 ** g0 : g0,
        d = o[1] - g2;
      L.push(own.name + " har " + fm(o[1], Y) + ". Kommuner med samme tall på x-aksen har oftest rundt " + fm(g2, Y) + ", så " + own.name + " ligger " + (Math.abs(b[1] - g0) < f.next(b[0]) / 4 ? "nær linjen" : d > 0 ? "over linjen" : "under linjen") + ".");
    } else if (own) L.push("Vi har ikke begge tallene for " + own.name + ".");
    L.push("Regnet fra −1 til 1 er sammenhengen " + nf(r ?? 0, 2) + ", målt i " + nf(P2.length) + (Y.level === "b" ? " bydeler." : " kommuner."));
    return L;
  }
  if (n.x === "tid") {
    const Q = medSerie(n),
      a = Q[0],
      b = Q.at(-1),
      dir = (p, q) => (q > p ? "opp" : q < p ? "ned" : "uendret");
    if (Q.length > 1) L.push("Den midterste av " + who + " går fra " + fm(a.q2, Y) + " i " + a.x + " til " + fm(b.q2, Y) + " i " + b.x + (a.q2 === b.q2 ? ", altså det samme." : "."));
    if (own) {
      const s = serie(own, Y);
      if (s.length > 1) L.push(own.name + " går " + dir(s[0][1], s.at(-1)[1]) + ", fra " + fm(s[0][1], Y) + " i " + s[0][0] + " til " + fm(s.at(-1)[1], Y) + " i " + s.at(-1)[0] + ".");
      const t2 = trend(s, Y).at(-1),
        f = anaFan(own.code, Y)?.at(-1);
      if (t2) L.push("Går det videre som i årene vi har målt, blir tallet for " + own.name + " mellom " + fm(t2.lo, Y) + " og " + fm(t2.hi, Y) + " i " + t2.x + ".");
      if (f) L.push("SSBs lave og høye alternativ for " + own.name + " gir mellom " + fm(f.lo, Y) + " og " + fm(f.hi, Y) + " i " + f.x + ".");
    }
    return L.length ? L : ["Vi har bare ett år for dette tallet."];
  }
  if (ANAGRP.includes(n.x)) {
    const Q = groupsOf(n)
      .map((g2) => ({ ...g2, m: midOf(g2.R.map((r) => aval(r, Y, y))) }))
      .filter((g2) => g2.m.n)
      .sort((a, b) => b.m.q2 - a.m.q2);
    if (Q.length > 1) L.push("Høyest ligger " + (n.x === "str" ? "kommunene med " + lower1(Q[0].name) + " innbyggere" : KDIV[n.x] ? "«" + Q[0].name + "»" : Q[0].name) + ", der den midterste har " + fm(Q[0].m.q2, Y) + ". Lavest ligger " + (n.x === "str" ? "de med " + lower1(Q.at(-1).name) : KDIV[n.x] ? "«" + Q.at(-1).name + "»" : Q.at(-1).name) + " med " + fm(Q.at(-1).m.q2, Y) + ".");
    const g2 = own && Q.find((q) => q.R.includes(own));
    if (g2 && ov != null) L.push(own.name + " har " + fm(ov, Y) + ". Den midterste i samme gruppe har " + fm(g2.m.q2, Y) + ".");
    return L;
  }
  const S2 = n.G.map((r) => [aval(r, Y, y), r])
    .filter((p) => p[0] != null)
    .sort((a, b) => b[0] - a[0]);
  if (Y.unit === "år") {
    const n2 = (y2) => S2.filter((p) => p[0] === y2).length,
      [a, b] = [S2.at(-1)[0], S2[0][0]];
    L.push("Det midterste året er " + fm(m.q2, Y) + ".");
    L.push("Eldst er " + a + ", i " + nf(n2(a)) + " kommuner. Nyest er " + b + ", i " + nf(n2(b)) + ".");
    if (S2.length < n.G.length) L.push(nf(n.G.length - S2.length) + " kommuner har ikke noe år hos kilden.");
    if (own) L.push(ov == null ? "Kilden har ikke noe år for " + own.name + "." : own.name + " har " + ov + ". " + nf(S2.filter((p) => p[0] > ov).length) + " kommuner har et nyere år.");
    return L;
  }
  L.push("Den midterste av " + who + " har " + fm(m.q2, Y) + ". Den midterste halvdelen ligger mellom " + fm(m.q1, Y) + " og " + fm(m.q3, Y) + ".");
  // Where several share the end, one is named, and it is said that there are more
  const end = (p) => p[1].name + (S2.filter((q) => q[0] === p[0]).length > 1 ? " og andre" : "") + " med " + fm(p[0], Y);
  L.push("Høyest er " + end(S2[0]) + ". Lavest er " + end(S2.at(-1)) + ".");
  if (ov != null) L.push(own.name + " har " + fm(ov, Y) + ", og er nummer " + (1 + S2.filter((p) => p[0] > ov).length) + " av " + nf(S2.length) + " regnet fra den høyeste.");
  return L;
}
function anaCare(n) {
  const L = [],
    { Y } = n;
  if (kCorner(n)?.t) L.push("Det merkede feltet er kommunene som er blant den fjerdedelen lengst ut på begge aksene. Det sier hvem det er verdt å se nærmere på, ikke hva som er galt.");
  if (kHueW(n)?.num) L.push("Fargene deler kommunene i omtrent like store grupper, fra de laveste tallene til de høyeste.");
  if (n.x === "tall") L.push("Størrelse, avstander og inntekter kan ligge bak begge tallene.");
  if (n.X && n.xy !== n.y) L.push("Tallene er fra ulike år.");
  if (n.x === "tid" && !projected(Y) && Y.years.length >= 4 && trend(Y.years.map((y, i) => [+y, i]), Y).length)
    L.push("Den stiplede linjen er vår egen utregning, ikke en prognose fra SSB. Den forutsetter at utviklingen fortsetter i en rett linje, og bygger på så mange år: " + Y.years.length + ".");
  if (projected(Y)) L.push("Årene som kommer, er SSBs framskriving. Den viser hva som skjer hvis flytting, fødsler og levealder blir omtrent som SSB har lagt til grunn.");
  if (ANA.span[Y.id] && n.fig === "rang") L.push("Streken er spennet kilden selv oppgir. To av tre beregninger ligger innenfor.");
  else if (n.fig === "rang") L.push("Streken går fra det laveste til det høyeste av årene vi har. Er den lang, har tallet endret seg mye.");
  if (n.fig === "stolper") L.push("Streken viser hvor ulike kommunene er: Den midterste halvdelen ligger innenfor den. Den er ikke en feilmargin.");
  if (ANA.missing) L.push("Tallene for noen fylker kom ikke fram, så eldre år mangler der. Last siden på nytt.");
  if (ANA.failed && !ANA.loaded) L.push("Tallene for tidligere år kom ikke fram. Last siden på nytt for å prøve igjen.");
  return L;
}
