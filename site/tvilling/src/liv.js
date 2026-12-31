/* ---- Life as a flow through the public sector. The people are what flows. What each thing in a life asks of them, how many it happens to, how many bodies they must meet,
   and where it grows in thirty years. The ages and the numbers are SSB's (life.json); the events and their services in liv.json. liv-elv.js draws the river. ---- */
let LIFE = null;
async function readLife() {
  if (LIFE || !EVF) return;
  const [L, Q] = await Promise.all([getF("life.json").catch(() => null), getF("qol.json").catch(() => null)]);
  if (LIFE || !L) return; // without the events, or how many there are, there is no journey
  readEvents(EVF);
  QOL = Q;
  LIFE = L;
}
const hasLife = () => !!LIFE && hasFolk(),
  /* What an event is about, for its sign */
  EVK = {
    barn: ["fodt", "bhg", "barn", "vern", "tohjem", "adopt"],
    skole: ["skole", "vgs", "studier", "voksen"],
    helse: ["syktbarn", "syk", "ufor", "parorende", "hjelp", "psyk", "hjelpem", "narmest"],
    hus: ["ut", "bolig", "bygge", "sykehjem", "mister"],
    jobb: ["jobb", "ledig", "firma", "pensjon", "skade", "gjeld"],
    par: ["sammen", "brudd", "alene"],
    fane: ["myndig", "ny", "lag", "vold", "utland", "bil", "klage"],
    lys: ["dod"],
  },
  EVS = {
    barn: '<circle cx="24" cy="15" r="9"/><path d="M8 44c0-11 7-17 16-17s16 6 16 17z"/><path class="k" d="M20 16c1 3 7 3 8 0"/>',
    skole: '<path d="M24 6 2 16l22 10 22-10zM10 24v11c4 5 24 5 28 0V24l-14 7zM42 19v14h3V18z"/>',
    helse: '<path d="M24 43C10 33 4 26 4 17a10 10 0 0 1 20-3 10 10 0 0 1 20 3c0 9-6 16-20 26z"/><path class="k" d="M24 17v14M17 24h14"/>',
    hus: '<path d="M24 5 4 22h6v21h11V31h6v12h11V22h6z"/>',
    jobb: '<path d="M17 12V7h14v5h13v30H4V12zm3 0h8v-2h-8z"/><path class="k" d="M4 25h40"/>',
    par: '<path fill-rule="evenodd" d="M17 13a13 13 0 1 0 0 26 13 13 0 0 0 0-26zm0 5a8 8 0 1 1 0 16 8 8 0 0 1 0-16z"/><path fill-rule="evenodd" d="M31 9a13 13 0 1 0 0 26 13 13 0 0 0 0-26zm0 5a8 8 0 1 1 0 16 8 8 0 0 1 0-16z"/>',
    fane: '<path d="M9 4h4v40H9zM13 7h26l-7 9 7 9H13z"/>',
    lys: '<path d="M18 22h12v22H18z"/><path d="M24 3c5 6 6 9 6 12a6 6 0 0 1-12 0c0-3 1-6 6-12z"/>',
  },
  /* The parts of life where one meets it, the one it stands in first */
  phaseOf = (e) => SEG.findIndex((s) => e.a >= s[2] && e.a < s[3] + 1),
  phasesOf = (e) => e.f || [phaseOf(e)],
  evKind = (e) => Object.keys(EVK).find((k) => EVK[k].includes(e.id)),
  /* The sign of a node: of its type, and for an event what it is about */
  nsign = (id, s) => {
    if (id[0] !== "h") return rsign(nodeT(id), s);
    const k = evKind(LIV[+id.slice(1)]);
    RSIGN["ev-" + k] ||= EVS[k];
    const e = rsign("ev-" + k, s);
    e.classList.add("r-evt");
    return e;
  };
/* ---- How many ---- */
const popA = (y) => {
    const x = clamp(y - LIFE.y, 0, LIFE.pop.length - 1),
      a = Math.floor(x),
      b = Math.min(LIFE.pop.length - 1, a + 1);
    return LIFE.pop[a].map((n, i) => n + (LIFE.pop[b][i] - n) * (x - a));
  },
  ageSpan = (c) => {
    const [a, b] = String(c).split(/[-+]/);
    return [+a, /\+/.test(c) ? 105 : b ? +b : +a];
  },
  /* How an event falls on the ages today: [from, to, how many] */
  distOf = (e) =>
    e.by === "birth"
      ? LIFE.birth.map(([a, n]) => [a, a, n])
      : e.by === "dead"
        ? LIFE.dead.map((n, a) => [a, a, n])
        : e.by === "aap"
          ? LIFE.aap.map(([a, n]) => [a, a, n])
          : e.by === "age18" || e.by === "age67"
            ? [[+e.by.slice(3), +e.by.slice(3), LIFE.pop[0][+e.by.slice(3)]]]
            : e.by
              ? LIFE[e.by].filter(([c]) => c !== "999A" && c !== "18-67").map(([c, n]) => [...ageSpan(c), n])
              : null,
  /* Those who are born are the children of the first year of age in SSB's projection of people. Those who die are SSB's own projection of deaths (14742, dodf), when
     the pack has it. Without it they are worked out from those of an age from 60 who are not there a year older the year after, which is KI's count and some 6 % too
     high in 2056 (#1393). As a share of the first year. */
  projOf = (by, y) => {
    const at = (i) =>
        by === "birth"
          ? LIFE.pop[i + 1][0]
          : LIFE.dodf
            ? LIFE.dodf[i]
            : LIFE.pop[i].slice(60, 105).reduce((n, v, k) => n + v - LIFE.pop[i + 1][61 + k], 0),
      i = clamp(Math.round(y - LIFE.y), 0, LIFE.pop.length - 2);
    return at(i) / at(0);
  },
  /* Where the deaths of a later year come from, in words */
  deadFrom = () =>
    LIFE.dodf
      ? "SSBs framskriving av dødsfall, tabell 14742" + (LIFE.src?.dodf?.[2] ? ", " + LIFE.src.dodf[2] : "")
      : "KIs utregning fra SSBs folketall",
  /* How many it happens to in a year. In a later year: as often at each age as today, with SSB's people of that year. Null when nobody has counted it. */
  evN = (e, y = LIFE.y) => {
    const D = distOf(e);
    // A later year's deaths are SSB's own figure; this year's is the count
    if (e.by === "dead" && LIFE.dodf && y !== LIFE.y) return LIFE.dodf[clamp(Math.round(y - LIFE.y), 0, LIFE.dodf.length - 1)];
    if (e.by === "birth" || e.by === "dead") return LIFE.n[e.n] * projOf(e.by, y);
    if (D) {
      const p0 = LIFE.pop[0],
        p1 = popA(y),
        s = (P, a, b) => P.slice(a, b + 1).reduce((x, v) => x + v, 0);
      return D.reduce((t, [a, b, n]) => t + (n * s(p1, a, b)) / (s(p0, a, b) || 1), 0);
    }
    if (e.n === "ledig0") return null;
    if (e.n) return y === LIFE.y ? LIFE.n[e.n] : null;
    const v = useV(e);
    // Those who begin: the largest year of age that uses the service
    return v && ["kindergarten", "school", "upper_secondary"].includes(v.id)
      ? Math.max(...v.ages.filter(([a, b]) => a === b).map((x) => x[2])) * (useN(v, y) / useN(v, LIFE.y))
      : null;
  },
  useV = (e) => (e.use ? FOLK.s.find((v) => v.id === e.use) : null),
  /* How many are in it at one time */
  evIn = (e, y = LIFE.y) =>
    e.n === "ledig0"
      ? y === LIFE.y
        ? LIFE.n.ledig[0]
        : null
      : e.id === "lag"
        ? y === LIFE.y
          ? LIFE.n.styre
          : null
        : useV(e)
          ? useN(useV(e), y)
          : null,
  /* Little's law: those who are in, divided by those who come each year, is how many years one stays */
  evStay = (e) =>
    evIn(e) && evN(e) && ["kindergarten", "school", "upper_secondary", "university"].includes(e.use) ? evIn(e) / evN(e) : null,
  /* What is counted, in which year and in which of SSB's tables: [words, year, table, address]. The build says it for each event with a count of its own (liv.json). Three starts,
     in kindergarten and at school, are the largest year of age among those who use the service, and the pack does not hold their year (issue #1394). */
  USEW = {
    kindergarten: "barn i barnehage",
    school: "elever i grunnskolen",
    upper_secondary: "elever i videregående",
    university: "studenter",
    child_welfare: "med hjelp fra barnevernet",
    hospital: "pasienter på sykehus",
    mental_health: "pasienter i psykisk helsevern",
    home_care: "med hjelp hjemme",
    nursing_home: "på sykehjem",
  },
  cntOf = (e) => {
    const page = (t) => "https://www.ssb.no/statbank/table/" + t.match(/\d{5}/)[0],
      v = useV(e);
    if (e.cnt) return [asShown(e.cnt[1]), e.cnt[2], asShown(e.cnt[3]), page(e.cnt[3])];
    return v && evN(e) ? [USEW[v.id] + ", det største årskullet", null, ...v.links[1]] : null;
  },
  cntWords = (e) => {
    const c = cntOf(e);
    return c ? c[0] + (c[1] ? ", " + c[1] : "") : "";
  },
  inTime = () => LIFE.y + 30,
  evGrow = (e, y = inTime()) => {
    if (e.by === "dead" && LIFE.dodf) return (projOf("dead", y) - 1) * 100; // SSB's own growth, from this year's projection to that one's
    const f = distOf(e) ? evN : useV(e) ? evIn : null;
    return f ? (f(e, y) / f(e, LIFE.y) - 1) * 100 : null;
  },
  handsGrow = (y = inTime()) => ((segN(3, y, "") + segN(4, y, "")) / (segN(3, LIFE.y, "") + segN(4, LIFE.y, "")) - 1) * 100,
  takt = (n) => {
    const m = 525600 / n;
    return m < 1.5
      ? "én hvert minutt"
      : m < 90
        ? "én hvert " + nf(m) + ". minutt"
        : m < 2160
          ? "én hver " + (m < 100 ? "" : nf(m / 60) + ". ") + "time"
          : "én hver " + nf(m / 1440) + ". dag";
  };
/* ---- Who one meets ---- */
const EVB = new Map(),
  /* Those who decide an appeal on a service, as far as they are found */
  appealOf = (k) => (WD.tj[k].ro.kn || []).filter((n) => n !== "Vet ikke");
function evFlow(i) {
  if (EVB.has(i)) return EVB.get(i);
  const e = LIV[i],
    K = e.s.map((s) => RG.slug.get(s)).filter((k) => k != null),
    who = new Map(),
    law = new Set(),
    kl = new Map(),
    err = new Set();
  for (const k of K) {
    const q = WD.tj[k];
    for (const u of q.ro.u.length ? q.ro.u : ["Vet ikke"]) who.has(u) ? who.get(u).push(k) : who.set(u, [k]);
    const at = appealOf(k);
    for (const n of at.length ? at : [""]) kl.has(n) ? kl.get(n).push(k) : kl.set(n, [k]);
    for (const x of q.law) if (docOf(x[0]) != null) law.add(docOf(x[0]));
    for (const d of surf("tjenester").rows[k].base) law.add(d);
  }
  // Only a fault in the very paragraph a service rests on: one elsewhere in the same law says nothing of the service
  for (const k of K)
    for (const x of WD.tj[k].law) for (const n of RG.err.get(docOf(x[0])) || []) if (RG.err0[n].name.endsWith(parN(x[1]))) err.add(n);
  const f = {
    K,
    who: [...who].sort((a, b) => b[1].length - a[1].length),
    law: [...law],
    kl: [...kl.keys()].filter(Boolean),
    kl0: kl.get("") || [], // those where nobody is found who decides the appeal
    err: [...err],
  };
  EVB.set(i, f);
  return f;
}
const klSay = (f) =>
    [
      f.kl.length ? f.kl.map(asShown).join(", ") + "." : "",
      f.kl0.length ? "Vi har ikke funnet hvem det er for " + f.kl0.length + " av " + times(f.K.length, "tjeneste", "tjenester") + "." : "",
    ]
      .filter(Boolean)
      .join(" "),
  bodiesOf = (f) => f.who.filter(([n]) => n !== "Vet ikke"),
  /* The same bodies by their place in ORG, each with its services. A service can name its body in another way than the list does; then the list says who gives it. */
  orgsOf = (f) => {
    const m = new Map();
    for (const [w, K] of bodiesOf(f))
      for (const k of K) {
        const j = orgAt(w);
        for (const o of j >= 0 ? [j] : (ORG.s[k] || []).filter((x) => x[1].includes("u")).map((x) => x[0]))
          m.has(o) ? m.get(o).add(k) : m.set(o, new Set([k]));
      }
    return m;
  },
  /* From one body to the next, as many times as it happens in a year. At the most, for not everyone meets them all. */
  handOvers = (i) => (evN(LIV[i]) ? evN(LIV[i]) * Math.max(0, bodiesOf(evFlow(i)).length - 1) : null);
/* ---- People who are thought up: one for each part of life. The rest is what SSB says of those of the same age. Nobody is meant. ---- */
const PERS = [
    ["Emma", 3, "Hun er mest opptatt av gravemaskiner. Alt det andre ordner de voksne."],
    ["William", 10, "Han går i femte klasse og lurer på om han får bli med på leirskole."],
    ["Emil", 17, "Han velger mellom læreplass og studier, og har akkurat begynt på førerkortet."],
    ["Ida", 28, "Hun er ferdig med studiene, bor til leie og sparer til egen bolig."],
    ["Thomas", 51, "Han har jobb, tenåringer hjemme og en mor som har begynt å glemme."],
    ["Anne", 72, "Hun er frivillig på biblioteket, passer barnebarn og vil bo i huset sitt."],
    ["Jan", 80, "Han er blitt alene. Hjemmesykepleien kommer to ganger om dagen."],
  ],
  borN = (a) => {
    const k = a < 16 ? "00-15" : a < 30 ? "16-29" : a < 67 ? "30-66" : "067+",
      L = LIFE.bor[k],
      t = L.reduce((x, v) => x + v, 0);
    return [(L[0] / t) * 100, k === "067+" ? "67 år og eldre" : k.replace(/^0+(?=\d-)/, "").replace("-", "–") + " år"];
  },
  okAge = (a) => (a < 35 ? "17-34" : a < 67 ? "35-66" : "67+"),
  okN = (a) => (a < 17 ? null : LIFE.okon[okAge(a)]),
  eierN = (a) => {
    const k = LIFE.eier.find(([c]) => {
      const [x, y] = ageSpan(c === "067+" ? "67+" : c);
      return c !== "999" && a >= x && a <= y;
    });
    return k ? k[1] + k[2] : null;
  },
  /* A rate that is kept by group of ages, for one age */
  atAge = (r, a) => {
    let i = RP.cuts.length - 1;
    while (RP.cuts[i] > a) i--;
    return r[i] || 0;
  },
  alive = (a) => (LIFE.live[a] ?? 0) / LIFE.live[0],
  /* Added up through a whole life, with the chance of still being alive at each age */
  lifeSum = (f, to = 105, sure) => Array.from({ length: to + 1 }, (_, a) => a).reduce((n, a) => n + (sure ? 1 : alive(a)) * f(a), 0),
  taxAt = (a) => atAge(FOLK.tax.rate, a),
  penAt = (a) => atAge(FOLK.pen.rate, a),
  svcAt = (a) => FOLK.s.reduce((n, v) => n + atAge(v.rate, a) * v.one, 0),
  HOWL = "KI har valgt regnemåten: et helt liv slik det er i dag, alder for alder. Skatten er den direkte. Tallene er SSBs.",
  HOWP = "KI har diktet opp personen. Tallene er SSBs for alle på samme alder eller i samme aldersgruppe.",
  HOWE = "KI har valgt hendelsen, skrevet hva man trenger, og koblet den til tjenestene. Tallene er SSBs.";
/* What one gives and gets, year by year, with a mark at an age */
function lifeCurve(mark) {
  const X = (a) => (a / 100) * 600,
    A2 = Array.from({ length: 101 }, (_, a) => a),
    get = A2.map((a) => svcAt(a) + penAt(a)),
    give = A2.map(taxAt),
    m = Math.max(...get, ...give),
    Y = (v) => 126 - (v / m) * 118,
    s = document.createElementNS("http://www.w3.org/2000/svg", "svg"),
    put = (t, a) => {
      const q = document.createElementNS("http://www.w3.org/2000/svg", t);
      for (const k in a) q.setAttribute(k, a[k]);
      s.append(q);
    },
    path = (V) => V.map((v, a) => (a ? "L" : "M") + X(a).toFixed(1) + " " + Y(v).toFixed(1)).join("");
  s.setAttribute("viewBox", "0 0 600 130");
  put("path", { d: path(get) + "L600 126L0 126Z", class: "get" });
  put("path", { d: path(give) + "L600 126L0 126Z", class: "give" });
  if (mark != null) put("path", { d: "M" + X(mark) + " 0V126", class: "mk" });
  return el(
    "div",
    { class: "rlc", role: "img", "aria-label": "Hva man får og betaler i direkte skatt hvert år av livet" },
    s,
    el("small", {}, "Født"),
    el("small", {}, "100 år"),
    el("p", {}, el("i", { class: "get" }), "Får: tjenester, pensjon og uføretrygd ", el("i", { class: "give" }), "Betaler i direkte skatt"),
  );
}
/* The bodies as lanes, and what one must do in each: every change of lane is a hand-over that the person carries */
function lanes(i, max = 6) {
  const f = evFlow(i),
    B = bodiesOf(f),
    ho = handOvers(i),
    sw = el(
      "div",
      { class: "racts" },
      el(
        "button",
        { type: "button", onclick: () => ((RV.one = !RV.one), rcardNow()) },
        RV.one ? "Vis slik det er i dag" : "Prøv: én melding er nok",
      ),
    );

  if (RV.one && B.length > 1)
    return el(
      "div",
      { class: "rsw one" },
      el(
        "div",
        {},
        el("b", {}, "Jeg sier fra én gang"),
        el(
          "span",
          {},
          B.map(([n]) => el("em", {}, n)),
        ),
      ),
      el(
        "p",
        {},
        "Beskjeden går videre av seg selv. ",
        el("b", {}, "Fra " + times(B.length - 1, "overlevering", "overleveringer") + " til 0"),
        ho ? ", inntil " + about(ho) + " færre i året." : ".",
        " Forslag fra KI. Loven må tillate at de deler.",
      ),
      sw,
    );
  return el(
    "div",
    { class: "rsw" },
    B.slice(0, max).map(([n, K], j) =>
      el(
        "div",
        {},
        el("b", {}, j ? el("i", { "aria-hidden": "true" }, "↳") : null, n),
        el(
          "span",
          {},
          K.slice(0, 5).map((k) =>
            el("button", { type: "button", onclick: () => ride("s" + k), title: DATA.services[k][0] }, DATA.services[k][0]),
          ),
          K.length > 5 ? el("small", {}, "og " + (K.length - 5) + " til") : null,
        ),
      ),
    ),
    B.length > max ? el("small", {}, "og " + (B.length - max) + " organer til") : null,
    B.length > 1 ? sw : null,
  );
}
/* How many, in words, for the year one looks at. What nobody has projected is said to be today's. */
const negOf = (e) => LIFE.neg?.[e.id], // the part of grown-ups who say it happened to them in the last twelve months, by age: SSB asked them in 2020 and 2021
  NEGU = "https://www.ssb.no/sosiale-forhold-og-kriminalitet/levekar/artikler/negative-livshendelser--hvem-rammes-mest",
  NEGA = ["18–24 år", "25–44 år", "45–66 år", "67 år og eldre"],
  negSay = (e) => {
    const L = negOf(e);
    if (!L) return null;
    const m = Math.max(...L.slice(1).filter((x) => x != null)),
      w = NEGA.filter((_, i) => L[i + 1] === m);
    return el(
      "p",
      { class: "rl" },
      nf(L[0]) +
        " % av voksne sier at det skjedde siste år" +
        (w.length === 1 && m > L[0] ? ". Mest blant dem på " + w[0] + ", med " + nf(m) + " %" : "") +
        ". ",
      out(NEGU, "SSB, " + LIFE.negy),
    );
  },
  evSays = (e) => {
    const y = yNow() || LIFE.y,
      u = e.u || "i året",
      was = y === LIFE.y ? "" : ", i dag";
    return evN(e, y)
      ? about(evN(e, y)) + " " + u
      : evN(e)
        ? about(evN(e)) + " " + u + was
        : evIn(e, y)
          ? about(evIn(e, y)) + " nå"
          : evIn(e)
            ? about(evIn(e)) + (was ? " i dag" : " nå")
            : negOf(e)
              ? nf(negOf(e)[0]) + " % av voksne siste år"
              : "ingen tall funnet";
  };
/* The count as SSB gives it, with its year and table, on every card and in the window */
const cntSay = (e) => {
  const c = cntOf(e);
  return c
    ? el(
        "span",
        {},
        nf(e.cnt ? e.cnt[0] : evN(e)) + " " + cntWords(e) + (c[1] ? "" : ". Året står ikke i dataene våre") + ". ",
        out(c[3], c[2]),
      )
    : null;
};
const cntRow = (e) => (cntOf(e) ? el("p", { class: "rl" }, cntSay(e)) : null);
const evFacts = (i, few) => {
  const e = LIV[i],
    f = evFlow(i),
    own = evN(e, yNow()),
    n = own ?? evN(e),
    w = evIn(e, yNow()),
    st = evStay(e),
    g2 = evGrow(e);
  return fact([
    [(e.u || "i året") + (RV.yr ? ", " + (own == null ? "i dag" : yNow()) : ""), n ? about(n) : null],
    ["kommer det", n ? takt(n) : null],
    [e.id === "ledig" ? "uten jobb nå" : e.id === "lag" ? "har verv nå" : "er i det nå", w && e.id !== "syk" ? about(w) : null],
    ["blir de i snitt", st ? nf(st, 1) + " år" : null],
    ["fram til " + inTime(), g2 != null ? sg(g2) + " %" : null],
    ["organer å forholde seg til", nf(bodiesOf(f).length)],
    ["overleveringer i året, på det meste", handOvers(i) && !RV.yr ? about(handOvers(i)) : null],
    ["tjenester", few ? null : nf(f.K.length)],
    ["lover og forskrifter", few ? null : nf(f.law.length)],
    ["mulige feil i dem", f.err.length && !few ? nf(f.err.length) : null],
  ]);
};
/* Who put the event on the list: Digdir seven, AI the others. In words, where it stands. */
const chosenBy = (e) =>
  el(
    "p",
    { class: "rl" },
    ...(e.d ? ["En av livshendelsene Digdir arbeider med. ", out(e.d[1], "Digdir")] : ["KI har valgt denne hendelsen. Ikke validert."]),
  );
function tellLiv(id, lev) {
  const n = +id.slice(1);
  if (!hasLife()) return [el("p", {}, "Tallene om livsløpet kom ikke fram.")];
  if (id[0] === "h") {
    const e = LIV[n],
      f = evFlow(n),
      need = el(
        "ul",
        { class: "rne" },
        e.b.map((w) => el("li", {}, w)),
      );
    if (lev === 1)
      return [
        helpNow(e.id),
        protoBtn(n),
        el("small", {}, "Det jeg trenger"),
        need,
        cntRow(e),
        chainB(n, "h"),
        burdenFacts(n),
        chosenBy(e),
        kib(HOWB, LDAY),
      ];
    if (lev === 2)
      return [
        helpNow(e.id),
        chosenBy(e),
        protoBtn(n),
        el("small", {}, "Det jeg trenger"),
        need,
        chainB(n, "h"),
        evFacts(n, 1),
        cntRow(e),
        negSay(e),
        lkSay(LKE[e.id]),
        el("small", {}, "Dem jeg møter"),
        lanes(n, 5),
        e.id === "syktbarn"
          ? el(
              "p",
              {},
              "Foreldrene bruker i snitt 19 timer i uken på å administrere hjelpen. ",
              out("https://www.digdir.no/handlingsplanen/alvorlig-sykt-barn/2585", "Digdir"),
            )
          : null,
        el("p", { class: "big" }, e.q),
        kib(HOWE, LDAY),
      ];
    return [
      helpNow(e.id),
      cntRow(e),
      protoBtn(n),
      el("h4", {}, "Det det krever"),
      burdenFacts(n),
      ...f.who.map(([w, K]) =>
        el(
          "div",
          {},
          el("h4", {}, w),
          el(
            "ul",
            {},
            K.map((k) =>
              el(
                "li",
                {},
                rgo("s" + k, DATA.services[k][0]),
                WD.tj[k].law[0] ? el("small", {}, " " + lawN2(WD.tj[k].law[0][4] || "") + " " + parN(WD.tj[k].law[0][1])) : null,
              ),
            ),
          ),
        ),
      ),
      f.K.length ? el("p", {}, el("b", {}, "Klagen går til: "), klSay(f)) : null,
      f.err.length
        ? el(
            "p",
            {},
            el("b", {}, "Mulige feil i reglene: "),
            f.err.slice(0, 6).flatMap((x, j) => [j ? ", " : "", rgo("e" + x, nodeN("e" + x))]),
            f.err.length > 6 ? " og " + (f.err.length - 6) + " til." : ".",
          )
        : null,
      kib(HOWE, LDAY),
    ];
  }
  const [name, a, txt] = PERS[n],
    b2 = borN(a),
    ok = okN(a),
    // SSB gives income and debt for three wide groups of ages, and not for one age
    okWho = okAge(a) === "67+" ? "67 år og eldre" : okAge(a).replace("-", "–") + " år",
    left = LIFE.left[a],
    facts = fact([
      ["år", nf(a)],
      ["år igjen i snitt", nf(left, 1)],
      [b2[1] + " bor alene", b2[0] > 0.5 ? nf(b2[0]) + " %" : null],
      ["bor i egen eid bolig", eierN(a) ? nf(eierN(a)) + " %" : null],
      ["median inntekt, " + okWho, ok ? krn(ok.inntekt) : null],
      ["gjeld i snitt, " + okWho, ok ? krn(ok.gjeld_snitt) : null],
    ]),
    walkB = el(
      "div",
      { class: "racts" },
      el("button", { type: "button", class: "rgo2", onclick: () => walkStart(n, 0) }, "Følg livet fra fødselen"),
      el("button", { type: "button", onclick: () => walkStart(n, a) }, "Gå videre fra " + a + " år"),
    );
  if (lev === 1) return [el("p", { class: "big" }, txt), facts, lkSay(lkOfAge(a)), walkB, kib(HOWP, LDAY)];
  if (lev === 2)
    return [
      el("p", { class: "big" }, txt),
      facts,
      lkSay(lkOfAge(a)),
      walkB,
      el("small", {}, "Hva man får og gir gjennom livet"),
      lifeCurve(a),
      kib(HOWP, LDAY),
    ];
  const yrs = (k) => lifeSum((x) => atAge(FOLK.s.find((v) => v.id === k).rate, x));
  return [
    el("h4", {}, "Et helt liv i snitt"),
    fact([
      ["år å leve", nf(LIFE.left[0], 1)],
      ["år i barnehage", nf(yrs("kindergarten"), 1)],
      ["år i grunnskole", nf(yrs("school"), 1)],
      ["år med studier", nf(yrs("university"), 1)],
      ["besøk hos fastlegen", nf(yrs("gp_visit"))],
      ["år med minst én tur på sykehus", nf(yrs("hospital"))],
      ["år med hjelp hjemme", nf(yrs("home_care"), 1)],
      ["år på sykehjem", nf(yrs("nursing_home"), 1)],
      ["får i tjenester", krn(lifeSum(svcAt))],
      ["får i pensjon og uføretrygd", krn(lifeSum(penAt))],
      ["betaler i direkte skatt", krn(lifeSum(taxAt))],
    ]),
    el("p", { class: "rl" }, "Avgifter, som moms, er ikke med i det man betaler. Forsvar, vei og mye annet er ikke med i det man får."),
    lifeCurve(a),
    kib(HOWL, LDAY),
  ];
}
function livTies(id, add) {
  if (!hasLife()) return;
  const n = +id.slice(1),
    order = LIV.map((_, i) => i).sort((a, b) => LIV[a].a - LIV[b].a),
    // The phase an age is in. Some events have an age with a half year (5,5), between the last whole year of one phase and the first of the next
    near = (a) => SEG.findLastIndex((s) => a >= s[2]);
  if (id[0] === "h") {
    const e = LIV[n],
      f = evFlow(n),
      at = order.indexOf(n);
    if (at < order.length - 1) add("h" + order[at + 1], "neste i livet", 1e4);
    if (at) add("h" + order[at - 1], "før i livet", 9e3);
    f.K.forEach((k, j) => {
      const u = WD.tj[k].ro.u[0];
      add("s" + k, u && u !== "Vet ikke" ? "hos " + u : "møter deg her", 100 - j, 1);
    });
    for (const [o, K] of orgsOf(f)) add("n" + o, times(K.size, "tjeneste her", "tjenester her"), K.size, 1);
    const c = new Map();
    for (const k of f.K) for (const d of new Set([...surf("tjenester").rows[k].base])) c.set(d, (c.get(d) || 0) + 1);
    for (const [d, m] of c) if (DATA.docs[d][1] < 3) add("d" + d, times(m, "tjeneste bygger på den", "tjenester bygger på den"), m, 1);
    if (useV(e)) add("u" + FOLK.s.indexOf(useV(e)), about(useN(useV(e), yNow())) + " " + useV(e).many, 1e6, 1);
    add("g" + near(e.a), "her i livet", 1);
    PERS.forEach((p, k) => near(p[1]) === near(e.a) && add("q" + k, "er på denne alderen", 5));
    for (const x of f.err.slice(0, 40)) add("e" + x, "i en regel hendelsen bygger på", RG.err0[x].size, 1);
  }
  if (id[0] === "q") {
    const a = PERS[n][1],
      k = near(a);
    add("g" + k, "livsfasen", 1);
    // The most common first. Nobody knows what will happen to this one, so it only says that it may come
    order.forEach((i) => {
      const d = LIV[i].a - a;
      add(
        "h" + i,
        d < 0 ? "tidligere i livet" : d < 12 ? "kan komme de neste årene" : "kan komme senere",
        (d < 0 ? 0 : d < 12 ? 200 : 100) + Math.min(90, (evN(LIV[i]) || 0) / 2e3),
        1,
      );
    });
    // What surrounds the one who stands here: the services of the events in this part of life and of those that come soon, the laws under them, and who one meets
    const soon = order.filter((i) => near(LIV[i].a) === k || (LIV[i].a >= a && LIV[i].a - a < 12)),
      svc = new Map(),
      law = new Map(),
      org = new Map(),
      more = (m, x, v) => (m.has(x) ? m.get(x).add(v) : m.set(x, new Set([v])));
    for (const i of soon) {
      const f = evFlow(i);
      for (const s of f.K) {
        more(svc, s, i);
        for (const d of new Set(surf("tjenester").rows[s].base)) more(law, d, s);
      }
      for (const [o, K] of orgsOf(f)) for (const s of K) more(org, o, s);
    }
    for (const [s, E] of svc)
      add("s" + s, E.size > 1 ? "for " + E.size + " av hendelsene her" : "når det skjer: " + low(LIV[[...E][0]].w), 20 * E.size, 1);
    for (const [d, K] of law)
      if (DATA.docs[d][1] < 3) add("d" + d, times(K.size, "tjeneste her bygger på den", "tjenester her bygger på den"), K.size, 1);
    for (const [j, K] of org) add("n" + j, times(K.size, "tjeneste her", "tjenester her"), K.size, 1);
    FOLK.s.forEach(
      (v, j) =>
        atAge(v.rate, a) > 0.02 &&
        add(
          "u" + j,
          v.id === "gp_visit" ? nf(atAge(v.rate, a), 1) + " besøk i året" : nf(atAge(v.rate, a) * 100) + " av 100 på samme alder",
          atAge(v.rate, a) * v.one,
          1,
        ),
    );
  }
  if (id[0] === "g") {
    LIV.forEach((e, i) => near(e.a) === n && add("h" + i, "skjer ofte her", 1000 - e.a, 1));
    PERS.forEach((p, k) => near(p[1]) === n && add("q" + k, "et tenkt menneske her", 1));
  }
  if (id[0] === "s") LIV.forEach((e, i) => e.s.includes(DATA.services[n][4]) && add("h" + i, "brukes når dette skjer", 1000, 1));
  if (id[0] === "u") LIV.forEach((e, i) => e.use === FOLK.s[n].id && add("h" + i, "brukes når dette skjer", 1000, 1));
  if (id[0] === "s") {
    const w = { a: "har ansvaret", u: "gir tjenesten", k: "avgjør klagen", t: "fører tilsyn" };
    for (const [o, r] of ORG.s[n] || []) add("n" + o, [...r].map((c) => w[c]).join(" og "), r.includes("u") ? 9 : 3, 1);
  }
  if (id[0] === "n") {
    ORG.s.forEach((L, k) => {
      const r = L.find((x) => x[0] === n);
      if (r)
        add(
          "s" + k,
          r[1].includes("u")
            ? "gir tjenesten"
            : r[1].includes("k")
              ? "avgjør klagen"
              : r[1].includes("t")
                ? "fører tilsyn"
                : "har ansvaret",
          (r[1].includes("u") ? 1000 : 0) + (RG.svcKom.get(k)?.length || 0),
          1,
        );
    });
    LIV.forEach((e, i) => {
      const K = orgsOf(evFlow(i)).get(n);
      if (K) add("h" + i, times(K.size, "tjeneste i hendelsen", "tjenester i hendelsen"), K.size, 1);
    });
    const k = RG.dep0.findIndex((r) => r.name === ORG.o[n][0]);
    if (k >= 0) add("m" + k, "departementet med pengene", 1e5);
    for (const d in ORG.d) for (const [o] of ORG.d[d]) if (o === n && DATA.docs[d]?.[1] < 3) add("d" + d, "har en rolle i den", 0);
  }
}
function tellOrg(id, lev) {
  const n = +id.slice(1),
    L = ORG.s.map((x, k) => [k, x.find((q) => q[0] === n)?.[1]]).filter((x) => x[1]),
    c = (r) => L.filter((x) => x[1].includes(r)).length,
    ev = LIV.map((_, i) => i).filter((i) => orgsOf(evFlow(i)).has(n)),
    f = fact([
      ["tjenester den gir", some(c("u"))],
      ["har ansvaret for", some(c("a"))],
      ["avgjør klager i", some(c("k"))],
      ["fører tilsyn med", some(c("t"))],
      ["hendelser i livet", some(ev.length)],
      ["lover og regler", some(ORG.o[n][2])],
    ]),
    ki = kib("KI har lest hvem som gjør hva i lovene og på nettsidene.", WHEN, MIXED);
  if (lev < 3)
    return [
      f,
      ev.length
        ? el(
            "p",
            {},
            "Møter folk når de: ",
            ev.flatMap((i, j) => [j ? ", " : "", rgo("h" + i, LIV[i].w[0].toLowerCase() + LIV[i].w.slice(1))]),
            ".",
          )
        : null,
      ki,
    ];
  return [
    f,
    el(
      "ul",
      {},
      L.filter((x) => x[1].includes("u")).map(([k]) => el("li", {}, rgo("s" + k, DATA.services[k][0]))),
    ),
    ki,
  ];
}
/* ---- To follow one person: event by event, with what is gathered on the way ---- */
/* The river, the one who is followed and a prototype need room: in a low or narrow pane they open over the whole window. On a phone the pane is as wide as the window. */
const roomy = () => (rH < 620 || small()) && innerWidth > 760 && !$("app").matches(".full") && $("full").click();
function walkStart(p, a) {
  roomy();
  RV.walk = {
    p,
    i: Math.max(
      0,
      LORD.findIndex((i) => LIV[i].a >= a),
    ),
  };
  if (RV.walk.i < 0) RV.walk.i = 0;
  walkTo(RV.walk.i);
}
function walkTo(i) {
  if (!RV.walk) return;
  if (i < 0 || i >= LORD.length) return walkEnd();
  RV.walk.i = i;
  ride("h" + LORD[i]);
}
function walkEnd() {
  clearInterval(RV.walk?.t);
  RV.walk = null;
  rwalk();
}
function rwalk() {
  const B = $("rwk"),
    w = RV.walk;
  B.hidden = !w;
  R0().classList.toggle("walking", !!w);
  if (!w) return;
  const at = LORD.indexOf(RV.id?.[0] === "h" ? +RV.id.slice(1) : -1);
  if (at >= 0) w.i = at;
  const L = LORD.slice(0, w.i + 1),
    age = Math.floor(LIV[LORD[w.i]].a),
    set = (f) => new Set(L.flatMap((i) => f(evFlow(i)))).size,
    sum = (f) => lifeSum(f, age, 1),
    dots = el(
      "div",
      { class: "rdo" },
      LORD.map((i, k) =>
        el("button", {
          type: "button",
          class: k < w.i ? "was" : k === w.i ? "now" : "",
          title: LIV[i].w,
          "aria-label": LIV[i].w,
          onclick: () => walkTo(k),
        }),
      ),
    );
  B.replaceChildren(
    el("b", { class: "rfa" }, PERS[w.p][0][0]),
    el(
      "div",
      {},
      el("b", {}, PERS[w.p][0] + ", " + (age ? age + " år" : "nyfødt")),
      el("small", {}, "Tenkt person"),
      el("small", {}, "Steg " + (w.i + 1) + " av " + LORD.length),
      dots,
    ),
    el(
      "dl",
      {},
      [
        [nf(set((f) => bodiesOf(f).map((x) => x[0]))), "organer møtt"],
        [nf(set((f) => f.K)), "tjenester"],
        [nf(set((f) => f.law)), "lover og regler"],
        [krn(sum((a) => svcAt(a) + penAt(a))), "fått"],
        [krn(sum(taxAt)), "betalt i skatt"],
      ].map(([v, n]) => el("div", {}, el("dd", {}, v), el("dt", {}, n))),
    ),
    el("button", { type: "button", onclick: () => walkTo(w.i - 1), disabled: w.i === 0 }, "Forrige"),
    el(
      "button",
      {
        type: "button",
        "aria-pressed": !!w.t,
        onclick: () => {
          if (w.t) (clearInterval(w.t), (w.t = null));
          else w.t = setInterval(() => (isReise() && RV.walk === w ? walkTo(w.i + 1) : clearInterval(w.t)), 5200);
          rwalk();
        },
      },
      w.t ? "Stans" : "Spill av",
    ),
    el(
      "button",
      { type: "button", class: "rgo2", onclick: () => walkTo(w.i + 1) },
      w.i === LORD.length - 1 ? "Ferdig" : "Neste: " + LIV[LORD[w.i + 1]].w,
    ),
    el("button", { type: "button", onclick: walkEnd, "aria-label": "Slutt å følge" }, "✕"),
  );
}
