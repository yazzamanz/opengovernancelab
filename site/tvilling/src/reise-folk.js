/* ---- The people of the journey. Seven parts of a life, as SSB counts and projects them: how many today, and in ten, twenty and thirty years. The whole country is SSB's
   projection to 2100 (table 14740), a kommune is SSB's to 2050 (table 14746). What they use, pay and get is reckoned as on the page's other pictures of people: each age
   as today. ---- */
const SEG = [
    ["De minste", "0–5 år", 0, 5, "#ff9ec4"],
    ["Grunnskolealder", "6–15 år", 6, 15, "#ffd166"],
    ["Ungdom", "16–19 år", 16, 19, "#b8e06a"],
    ["Unge voksne", "20–39 år", 20, 39, "#5fe0b0"],
    ["Midt i livet", "40–66 år", 40, 66, "#5cc8ff"],
    ["Pensjonister", "67–79 år", 67, 79, "#a99bff"],
    ["De eldste", "80 år og eldre", 80, 199, "#ff8f6b"],
  ],
  RAHEAD = [0, 10, 20, 30],
  /* The groups a service is said to be for (org.json), by the part of life. Tied by AI, as the groups are. */
  SEGAUD = [
    ["Barn og unge", "Familier"],
    ["Barn og unge"],
    ["Barn og unge", "Studenter og lærlinger"],
    ["Studenter og lærlinger", "Familier"],
    ["Familier", "Arbeidstakere og arbeidssøkere"],
    ["Eldre"],
    ["Eldre"],
  ],
  /* The posts of the state's money that are about them */
  SEGMON = [
    ["outfamilies"],
    ["outschools", "outkommuner"],
    ["outschools"],
    ["outfamilies", "outjobless", "intax_people"],
    ["intax_people", "outsick"],
    ["outpension"],
    ["outpension", "outcare", "outhospitals"],
  ],
  /* The service in the catalogue that is the same as one SSB counts the users of, and the post it is paid from */
  USESVC = {
    kindergarten: [["barnehageplass"], ["outkommuner"]],
    school: [["grunnskoleopplaering"], ["outkommuner", "outschools"]],
    after_school: [["redusert-foreldrebetaling-i-sfo"], ["outkommuner"]],
    upper_secondary: [["videregaaende-opplaering"], ["outkommuner", "outschools"]],
    university: [["stat-opptak-til-universitet-og-hoegskole"], ["outschools"]],
    child_welfare: [["barnevernstiltak", "bekymringsmelding-og-undersoekelse-i-barnevernet"], ["outkommuner"]],
    gp_visit: [["fastlege"], ["outkommuner"]],
    hospital: [[], ["outhospitals"]],
    mental_health: [["psykiske-helse-og-rustjenester"], ["outhospitals"]],
    home_care: [["helse-og-omsorgstjenester-i-hjemmet"], ["outkommuner"]],
    nursing_home: [["plass-i-sykehjem"], ["outkommuner"]],
  };
let RP = null; // the country to 2060, by age: {y, cuts, m, k, lo, hi}
async function readPeople() {
  await getFolk();
  if (RP || !FOLK || FOLK.wait) return;
  RP = await getF("folk30.json").catch(() => null);
  if (!RP?.m?.length) RP = { y: FOLK.y, cuts: FOLK.cuts, all: FOLK.all, lo: [], hi: [] };
  else RP.all = RP.m.map((r, i) => r.map((n, j) => n + RP.k[i][j]));
  // SSB counts the users of some services in one group from birth to 66. Nobody knows how they part on the ages in it, so they are never told of one part of life.
  for (const v of FOLK.s) {
    v.part = Array(RP.cuts.length).fill(0);
    v.rest = [];
    for (const [a, b, n] of v.ages) {
      const hi = b ?? 199;
      if (SEG.filter((s) => s[2] <= hi && s[3] >= a).length > 3) {
        v.rest.push([a, b]);
        continue;
      }
      const I = RP.cuts.map((_, i) => i).filter((i) => RP.cuts[i] >= a && RP.cuts[i] <= hi),
        p = I.reduce((q, i) => q + FOLK.all[0][i], 0);
      I.forEach((i) => (v.part[i] += n / p));
    }
  }
}
const hasFolk = () => !!RP,
  /* The kommune the numbers are about: the one one stands at, or the one that is locked while one stands outside */
  folkCode = () => (RV.id?.[0] === "k" && FOLK.k[RV.id.slice(1)] ? RV.id.slice(1) : ""),
  popOf = (code) => (code && FOLK.k[code]) || RP.all,
  lastY = (code) => RP.y + popOf(code).length - 1,
  yearAt = (i, code = folkCode()) => Math.min(RP.y + RAHEAD[i], lastY(code)),
  RYEARS = (code) => [...new Set(RAHEAD.map((_, i) => yearAt(i, code)))],
  /* The number of each age in a year, also between two years while the figures move */
  bandsAt = (y, code) => {
    const P = popOf(code),
      x = clamp(y - RP.y, 0, P.length - 1),
      a = Math.floor(x),
      b = Math.min(P.length - 1, a + 1);
    return P[a].map((n, i) => n + (P[b][i] - n) * (x - a));
  },
  inSeg = (k, i) => RP.cuts[i] >= SEG[k][2] && RP.cuts[i] <= SEG[k][3],
  segN = (k, y, code) => bandsAt(y, code).reduce((n, v, i) => n + (inSeg(k, i) ? v : 0), 0),
  folkN = (y, code) => bandsAt(y, code).reduce((a, b) => a + b, 0),
  useN = (v, y, code, k = -1) => bandsAt(y, code).reduce((n, b, i) => n + (k < 0 ? b * v.rate[i] : inSeg(k, i) ? b * v.part[i] : 0), 0),
  rateN = (rate, k, y, code) => bandsAt(y, code).reduce((n, b, i) => n + (k < 0 || inSeg(k, i) ? b * rate[i] : 0), 0),
  costN = (k, y, code) => FOLK.s.reduce((n, v) => n + useN(v, y, code, k) * v.one, 0),
  /* About so many: a number that is reckoned is not written to the last person */
  about = (n) => nf(n < 1000 ? n : Math.round(n / (n < 1e5 ? 100 : 1000)) * (n < 1e5 ? 100 : 1000)),
  yNow = () => (hasFolk() ? Math.min(RP.y + RV.yr, lastY(folkCode())) : 0),
  /* The year the timeline stands at, with its part of a year while it runs */
  yExact = () => (A?.clk === "life" ? clamp(RP.y + ((S.tf ?? S.t) - num(RP.y + "-12-31")) / 365.25, RP.y, lastY("")) : RP.y),
  HOWF = "KI har valgt regnemåten: hver alder bruker, betaler og får det samme som i dag. Tallene er SSBs.";
/* Four columns, one for each of the years. The one that is chosen is lit, and a press chooses another. */
function fourYears(f, w, code = folkCode(), fmt = about) {
  const Y = RYEARS(code),
    v = Y.map(f),
    m = Math.max(...v, 1);
  return el(
    "div",
    { class: "r4", role: "group", "aria-label": w },
    Y.map((y, i) =>
      el(
        "button",
        { type: "button", "aria-pressed": y === yNow(), onclick: () => setYr(i) },
        el("b", {}, fmt(v[i])),
        el("i", { style: "height:" + Math.max(2, (v[i] / m) * 64) + "px" }),
        el("span", {}, i ? String(y) : "I dag"),
        i ? el("small", {}, sg((v[i] / v[0] - 1) * 100) + " %") : el("small", {}, String(y)),
      ),
    ),
  );
}
/* A line from the first year to the last, with the lowest and highest of SSB's alternatives for the whole country */
function longLine(f, code) {
  const n = popOf(code).length,
    V = Array.from({ length: n }, (_, i) => f(RP.y + i)),
    lo = Math.min(...V) * 0.92,
    hi = Math.max(...V) * 1.04,
    X = (i) => (i / (n - 1)) * 600,
    Yv = (v) => 130 - ((v - lo) / (hi - lo || 1)) * 120,
    e = el("div", {
      class: "rln",
      role: "img",
      "aria-label": RP.y + ": " + about(V[0]) + ". " + (RP.y + n - 1) + ": " + about(V.at(-1)) + ".",
    });
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"),
    add3 = (t, a) => {
      const q = document.createElementNS("http://www.w3.org/2000/svg", t);
      for (const k in a) q.setAttribute(k, a[k]);
      s.append(q);
    };
  s.setAttribute("viewBox", "0 0 600 134");
  add3("path", { d: "M0 134" + V.map((v, i) => "L" + X(i).toFixed(1) + " " + Yv(v).toFixed(1)).join("") + "L600 134Z", class: "a" });
  add3("path", { d: V.map((v, i) => (i ? "L" : "M") + X(i).toFixed(1) + " " + Yv(v).toFixed(1)).join(""), class: "l" });
  const at = yNow() - RP.y;
  add3("circle", { cx: X(at), cy: Yv(V[at]), r: 5, class: "p" });
  e.append(s, el("small", {}, String(RP.y)), el("small", {}, String(RP.y + n - 1)));
  return e;
}
/* The parts of a life side by side, today and in the year that is chosen */
function segBars(code, f = segN, w = about) {
  const y0 = RP.y,
    y = yNow(),
    L = SEG.map((_, k) => [f(k, y0, code), f(k, y, code)]),
    m = Math.max(...L.flat(), 1);
  return el(
    "ul",
    { class: "rsb" },
    L.map(([a, b], k) =>
      a + b < 0.5
        ? null
        : el(
            "li",
            { style: "--s:" + SEG[k][4] },
            rgo("g" + k, SEG[k][0]),
            el(
              "span",
              { class: "t" },
              el("i", { style: "width:" + (b / m) * 100 + "%" }),
              y > y0 ? el("em", { style: "left:" + (a / m) * 100 + "%", title: "I dag" }) : null,
            ),
            el("b", {}, w(b)),
            el("small", {}, y > y0 ? sg((b / a - 1) * 100) + " %" : SEG[k][1]),
          ),
    ),
  );
}
/* From a law to a person: each link is a number the page has, and leads there */
function chain(L) {
  const Z = L.filter(Boolean);
  return Z.length < 2
    ? null
    : el(
        "div",
        { class: "rch2" },
        el("small", {}, "Slik henger det sammen"),
        el(
          "div",
          {},
          Z.flatMap(([t, n, w, id], i) => [
            i ? el("i", { "aria-hidden": "true" }, "→") : null,
            ((k) =>
              id
                ? el("button", { type: "button", style: "--c:" + RCOL[t], onclick: () => ride(id) }, k)
                : el("span", { style: "--c:" + RCOL[t] }, k))([rsign(t, 20), el("b", {}, n), el("small", {}, w)]),
          ]),
        ),
      );
}
/* The services SSB counts the users of that rest on a law. Matched by a model (HOLDS, flere-bilder.js). */
const usesOf = (i) =>
  hasFolk() && DATA.docs[i]?.[1] === 0 ? FOLK.s.map((v, j) => [v, j]).filter(([v]) => HOLDS[v.id]?.includes(DATA.docs[i][4])) : [];
function lawChain(i, n, F) {
  const u = usesOf(i).sort((a, b) => useN(b[0], RP.y) * b[0].one - useN(a[0], RP.y) * a[0].one)[0],
    sv = RG.svc.get(i) || [],
    po = (RG.post.get(i) || []).filter(([k]) => k.startsWith("out")).sort((a, b) => b[1] - a[1])[0];
  return chain([
    [nodeT("d" + i), F ? nf(F.s.length) : nf(n), F ? "paragrafer" : "regler"],
    sv.length
      ? [
          "svc",
          nf(sv.length),
          sv.length === 1 ? "tjeneste" : "tjenester",
          "s" + sv.toSorted((a, b) => (RG.svcKom.get(b)?.length || 0) - (RG.svcKom.get(a)?.length || 0))[0],
        ]
      : null,
    u ? ["seg", about(useN(u[0], yNow())), u[0].many + (RV.yr ? " i " + yNow() : ""), "u" + u[1]] : null,
    u
      ? ["mon", nf((useN(u[0], yNow()) * u[0].one) / 1e9, 1) + " mrd.", "kr i året"]
      : po
        ? ["mon", mkr(po[1]), "til " + RG.post0.get(po[0]).name.toLowerCase(), "o" + po[0]]
        : null,
  ]);
}
function svcChain(n, q, c) {
  const u = hasFolk() ? FOLK.s.map((v, j) => [v, j]).find(([v]) => USESVC[v.id]?.[0].includes(q.id)) : null,
    l = q.law.find((x) => docOf(x[0]) != null),
    kom = RG.svcKom.get(n)?.length;
  return chain([
    l ? [nodeT("d" + docOf(l[0])), parN(l[1]), lawN2(l[4] || DATA.docs[docOf(l[0])][0]), "d" + docOf(l[0])] : null,
    ["svc", "1", "tjeneste"],
    u ? ["seg", about(useN(u[0], yNow())), u[0].many + (RV.yr ? " i " + yNow() : ""), "u" + u[1]] : null,
    u
      ? ["mon", nf((useN(u[0], yNow()) * u[0].one) / 1e9, 1) + " mrd.", "kr i året"]
      : c && c[1] > 0
        ? ["mon", nf(c[1], 1) + " mrd.", "kr i kommunene"]
        : null,
    kom ? ["kom", nf(kom), "kommuner"] : null,
  ]);
}
/* What the people are tied to, and what is tied to them */
function folkTies(id, add) {
  if (!hasFolk()) return;
  const n = +id.slice(1),
    y = yNow() || RP.y,
    au = (k) => SEGAUD[k].map((w) => ORG.an.indexOf(w)).filter((x) => x >= 0),
    post = (L, w) =>
      L.forEach(
        (p) =>
          RG.post0.has(p) &&
          add(
            "o" + p,
            w || (p.startsWith("in") ? "de betaler inn" : "penger til dem"),
            RG.post0
              .get(p)
              .a.filter((x) => x != null)
              .at(-1) || 1,
            1,
          ),
      );
  if (id[0] === "g") {
    FOLK.s.forEach((v, j) => {
      const u = useN(v, y, "", n);
      if (u > 500) add("u" + j, about(u) + " " + v.many, u, 1);
    });
    const A2 = new Set(au(n));
    DATA.services.forEach((_, k) => {
      const w = (ORG.a[k] || []).find((x) => A2.has(x)),
        v = FOLK.s.find((q) => USESVC[q.id]?.[0].includes(DATA.services[k][4])); // counted users say more than the group it is meant for
      if (w != null && (!v || useN(v, y, "", n) > 500)) add("s" + k, "for " + asShown(ORG.an[w]).toLowerCase(), RG.svcKom.get(k)?.length || 0, 1);
    });
    post(SEGMON[n]);
    if (n) add("g" + (n - 1), "livet før", 2);
    if (n < SEG.length - 1) add("g" + (n + 1), "livet etter", 3);
    for (const r of RG.kom0) {
      const c = r.code;
      if (!FOLK.k[c]) continue;
      const y2 = Math.min(y, lastY(c)),
        p = (segN(n, y2, c) / folkN(y2, c)) * 100;
      add(r.id, nf(p, 1) + " % av innbyggerne" + (y2 > RP.y ? " i " + y2 : ""), p);
    }
  }
  if (id[0] === "u") {
    const v = FOLK.s[n],
      [sv, mo] = USESVC[v.id] || [[], []];
    SEG.forEach((_, k) => {
      const u = useN(v, y, "", k);
      if (u > 50) add("g" + k, about(u) + " " + v.many, u, 1);
    });
    for (const l of HOLDS[v.id] || []) if (docOf("l" + l) != null) add("d" + docOf("l" + l), "gir retten eller plikten", 50, 1);
    for (const s of sv) if (RG.slug.has(s)) add("s" + RG.slug.get(s), "slik får du den", 40, 1);
    post(mo, "herfra kommer pengene");
    FOLK.s.forEach((o, j) => j !== n && HOLDS[o.id]?.some((l) => HOLDS[v.id]?.includes(l)) && add("u" + j, "samme lov", 1, 1));
  }
  if (id[0] === "d") for (const [v, j] of usesOf(n)) add("u" + j, about(useN(v, y)) + " " + v.many, useN(v, y), 1);
  if (id[0] === "s") {
    const slug2 = DATA.services[n][4];
    FOLK.s.forEach((v, j) => USESVC[v.id]?.[0].includes(slug2) && add("u" + j, about(useN(v, y)) + " " + v.many, 1e6, 1));
    const v = FOLK.s.find((q) => USESVC[q.id]?.[0].includes(slug2));
    SEG.forEach((_, k) => {
      const w = (ORG.a[n] || []).find((x) => au(k).includes(x));
      if (v) useN(v, y, "", k) > 500 && add("g" + k, about(useN(v, y, "", k)) + " " + v.many, useN(v, y, "", k), 1);
      else if (w != null) add("g" + k, "for " + asShown(ORG.an[w]).toLowerCase(), segN(k, y), 1);
    });
  }
  if (id[0] === "k" && FOLK.k[id.slice(1)]) {
    const c = id.slice(1),
      y2 = Math.min(y, lastY(c));
    SEG.forEach((_, k) => add("g" + k, about(segN(k, y2, c)) + " i kommunen", segN(k, y2, c)));
    FOLK.s.forEach((v, j) => add("u" + j, "om lag " + about(useN(v, y2, c)) + " " + v.many, useN(v, y2, c) * v.one, 1));
  }
  if (id[0] === "o") {
    const p = id.slice(1);
    SEGMON.forEach((L, k) => L.includes(p) && add("g" + k, p.startsWith("in") ? "betaler inn" : "får av pengene", segN(k, y), 1));
    for (const j in FOLK.s) if (USESVC[FOLK.s[j].id]?.[1].includes(p)) add("u" + j, "betales herfra", 5, 1);
  }
}
/* What a part of life, and a service with counted users, say of themselves */
function tellFolk(id, lev) {
  if (!hasFolk()) return [el("p", {}, "Tallene om folk kom ikke fram.")];
  const n = +id.slice(1),
    y = yNow(),
    src = el(
      "p",
      { class: "rl" },
      "Kilde: ",
      out(...(RP.src ? [RP.src[1], RP.src[0]] : ["https://www.ssb.no/statbank/table/14746", "SSB, tabell 14746"])),
    );
  if (id[0] === "g") {
    const [, w] = SEG[n],
      t = segN(n, y),
      all = folkN(y),
      top = (k) =>
        FOLK.s
          .map((v, j) => [v, j, useN(v, y, "", n)])
          .filter((x) => x[2] > 500)
          .sort((a, b) => b[2] * b[0].one - a[2] * a[0].one)
          .slice(0, k);
    if (lev === 1)
      return [
        el("p", { class: "rl" }, w + ". " + nf((t / all) * 100, 1) + " % av alle i landet" + (RV.yr ? " i " + y : "") + "."),
        fourYears((q) => segN(n, q), SEG[n][0] + " i hvert av årene", ""),
      ];
    const pay = fact([
        ["betaler i skatt", money(rateN(FOLK.tax.rate, n, y))],
        ["får i pensjon og uføretrygd", rateN(FOLK.pen.rate, n, y) > 1 ? money(rateN(FOLK.pen.rate, n, y)) : null],
        ["tjenestene de bruker, koster", money(costN(n, y))],
      ]),
      but = n < 5 ? el("p", { class: "rl" }, "Hjemmetjeneste og sykehjem er ikke med: SSB teller alle under 67 år samlet der.") : null,
      uses = (L) =>
        el(
          "div",
          {},
          el("small", {}, "De bruker " + (RV.yr ? "i " + y : "i dag")),
          bars2x(L.map(([v, j, u]) => ["u" + j, v.n, u * v.one, about(u) + " " + v.many + ", " + money(u * v.one)])),
        );
    if (lev === 2) return [fourYears((q) => segN(n, q), SEG[n][0] + " i hvert av årene", ""), pay, uses(top(4)), but, kib(HOWF)];
    if (lev === 3)
      return [
        el("h4", {}, "Hvert år fram til " + lastY("")),
        longLine((q) => segN(n, q), ""),
        RP.m ? el("p", { class: "rl" }, "Kvinner: " + about(sexN("k", n, y)) + ". Menn: " + about(sexN("m", n, y)) + ".") : null,
        pay,
        uses(top(11)),
        but,
        kib(HOWF),
        src,
      ];
    const L = RG.kom0
      .filter((r) => FOLK.k[r.code])
      .map((r) => [r, segN(n, RP.y, r.code), segN(n, Math.min(y > RP.y ? y : RP.y + 10, lastY(r.code)), r.code)])
      .sort((a, b) => b[2] - b[1] - (a[2] - a[1]));
    return [
      el("h4", {}, "Hvor de blir flest flere til " + Math.min(y > RP.y ? y : RP.y + 10, lastY(L[0][0].code))),
      el(
        "ul",
        {},
        L.slice(0, 40).map(([r, a, b]) =>
          el("li", {}, rgo(r.id, r.name), ": " + sg(Math.round(b - a)) + ", fra " + nf(a) + " til " + nf(b)),
        ),
      ),
      src,
    ];
  }
  const v = FOLK.s[n],
    u = useN(v, y),
    left = u - SEG.reduce((a, _, k) => a + useN(v, y, "", k), 0),
    who = [
      segBars("", (k, q) => useN(v, q, "", k)),
      v.rest.length && left > 0.5
        ? el(
            "p",
            { class: "rl" },
            v.rest
              .map(([a, b]) => (b == null ? a + " år og eldre" : b < 67 && !a ? "Under " + (b + 1) + " år" : a + "–" + b + " år"))
              .join(" og ") +
              ": " +
              about(left) +
              ". SSB deler dem ikke opp etter alder.",
          )
        : null,
    ],
    kr = fact([
      ["koster for én i året", krn(v.one)],
      ["til sammen" + (RV.yr ? " i " + y : ""), money(u * v.one)],
      ["i dag", RV.yr ? money(useN(v, RP.y) * v.one) : null],
    ]),
    four = fourYears((q) => useN(v, q), v.n + ": " + v.many, "");
  if (lev === 1)
    return [
      el(
        "p",
        { class: "rl" },
        v.many[0].toUpperCase() + v.many.slice(1) + (RV.yr ? " i " + y + ", hvis hver alder bruker den som i dag." : " i dag."),
      ),
      four,
      kib(HOWF),
    ];
  if (lev === 2) return [four, kr, el("small", {}, "Hvem bruker den"), ...who, kib(HOWF)];
  return [
    el("p", {}, v.what),
    longLine((q) => useN(v, q), ""),
    ...who,
    kr,
    kib(HOWF),
    el(
      "p",
      {},
      v.links.flatMap(([w, q]) => [out(q, w), " "]),
    ),
  ];
}
const sexN = (s, k, y) => RP[s][clamp(y - RP.y, 0, RP[s].length - 1)].reduce((n, b, i) => n + (inSeg(k, i) ? b : 0), 0),
  bars2x = (L) => {
    const m = Math.max(...L.map((x) => x[2]), 1);
    return el(
      "ul",
      { class: "rbr" },
      L.map(([id, w, v, t]) =>
        el("li", {}, el("i", { style: "width:" + Math.max(1, (v / m) * 100) + "%" }), el("span", {}, rgo(id, w)), el("b", {}, t)),
      ),
    );
  };
/* The figures that stand in the rooms: one for so many people, in the colour of their part of life. Those who come later than today are at the end of their row. */
/* People as figures, each for so many. All together they are the whole country: what is left over when each part of life is rounded goes to those who lack most of one. */
const sharesOf = (V, unit) => {
  const Q = V.map((v) => v / unit),
    n = Q.map(Math.floor),
    left = Math.round(Q.reduce((a, b) => a + b, 0)) - n.reduce((a, b) => a + b, 0);
  Q.map((q, k) => [q - n[k], k])
    .sort((a, b) => b[0] - a[0])
    .slice(0, left)
    .forEach(([, k]) => n[k]++);
  return n;
};
function figuresAt(y, code, unit) {
  const at = (q) =>
      sharesOf(
        SEG.map((_, k) => segN(k, q, code)),
        unit,
      ),
    old2 = at(RP.y);
  return at(y).flatMap((n, k) => Array.from({ length: n }, (_, i) => [k, i >= old2[k]]));
}
/* The line of people under the top: the year, and how many there are in each part of life. A press goes to them. */
function rpeople() {
  const B = $("rpp");
  B.hidden = !hasFolk();
  if (!hasFolk()) return;
  const c = folkCode(),
    y = yNow();
  B.replaceChildren(
    ...SEG.map(([n, w, , , col], k) =>
      el(
        "button",
        {
          type: "button",
          style: "--s:" + col,
          "aria-pressed": RV.id === "g" + k,
          title: n + ", " + w + (RV.yr ? ". I dag: " + nf(segN(k, RP.y, c)) : ""),
          onclick: () => ride("g" + k),
        },
        el("i", {}),
        el("span", {}, n),
        el("b", {}, about(segN(k, y, c))),
        RV.yr ? el("small", {}, sg((segN(k, y, c) / segN(k, RP.y, c) - 1) * 100) + " %") : null,
      ),
    ),
  );
}
/* To one of the four years, by a key or by a column. The timeline goes with it. */
function setYr(i) {
  if (!hasFolk() || A.clk !== "life" || i < 0 || i >= RYEARS(folkCode()).length) return;
  playing = false;
  S.tf = null;
  S.t = clamp(num(RYEARS(folkCode())[i] + "-12-31"), S.from, S.to);
  hist();
  mark();
  lifeYear();
}
/* The year is another one: the numbers under the top, in the card and on the events are of that year */
function lifeYear() {
  if (!hasFolk() || RV.seen === RV.yr) return;
  RV.seen = RV.yr;
  rsay();
  rpeople();
  if (RV.id) rcardNow(1);
  if (!RV.id || !playing) load(1);
  rwake();
}
/* The years run: about twenty seconds from today to the last one, faster or slower as the reader has set it */
function lifeTick(now) {
  if (!playing || A.clk !== "life") {
    lifeTick.last = 0;
    return lifeYear();
  }
  const dt = Math.min(0.1, (now - (lifeTick.last || now)) / 1000),
    was = yearOf(S.t);
  lifeTick.last = now;
  S.tf = Math.min(S.to, (S.tf ?? S.t) + ((dt * (S.to - S.from)) / 20) * S.speed);
  S.t = Math.floor(S.tf);
  if (S.tf >= S.to) {
    if (S.loop) S.tf = S.t = S.from;
    else {
      playing = false;
      S.tf = null;
      S.t = S.to;
    }
  }
  runner();
  if (yearOf(S.t) !== was || !playing) {
    mini();
    mark();
    lifeYear();
  }
  if (playing) wake();
}
