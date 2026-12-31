/* ---- Oil and gas: the fields on the shelf, from the Norwegian Offshore Directorate (Sokkeldirektoratet). What has been taken out each year since 1971, and what was left each year since 2004. ---- */
let OS = null;
function oilSurface() {
  const O = OIL,
    span = (q) => {
      const Y = O.f.flatMap((f) => Object.keys(f[q])).map(Number);
      return years2(Math.min(...Y), Math.max(...Y));
    },
    y1 = span(10), // the years with production, and with reserves
    y2 = span(11),
    left = y2.at(-1),
    soFar = y1.at(-1) === iso(TODAY).slice(0, 4), // this year is not over, so its figure is not a whole year's
    whole = soFar ? y1.at(-2) : y1.at(-1),
    SD = ["Sokkeldirektoratet", "https://factpages.sodir.no/"];
  let A0;
  const M = [
    {
      id: "prod",
      name: "Produksjon i året",
      unit: "mill. Sm³",
      dec: 1,
      note: "Olje og gass regnet om til samme mål (oljeekvivalenter)." + (soFar ? " " + y1.at(-1) + " er året hittil." : ""),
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
      return this.res[left]?.[1] || 0;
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
    low = (r) => r.status === "I produksjon" && r.res[left] && r.res[left][0] > 0 && r.res[left][1] / r.res[left][0] < 0.1;
  const law = U.find((u) => u.id === "tvillingen").rows.find((r) => /1996-11-29-72$/.test(r.links[0] || ""));
  return (OS = A0 =
    {
      id: "olje",
      whole: { from: +y1[0], to: +whole }, // the years with a whole year's production
      name: "Olje og gass",
      title: "Hvor mye olje og gass er igjen, og hvor?",
      about: "Sirklene er felt på norsk sokkel. Spill av fra " + y1[0] + " for å se produksjonen vokse fram og flytte seg.",
      src: "Sokkeldirektoratet, faktasidene. Reserver er det en regner med å få opp fra felt som er vedtatt utbygd. Funn som ikke er vedtatt, og det som ikke er funnet, er ikke med. Statens inntekt fra olje og gass: statsbudsjettet, vedtatt av Stortinget. Kart: © Kartverket (N1000). Nabolandene: Natural Earth.",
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
        const v = r.res[y] || r.res[left];
        return v ? [v[2], v[3], Math.max(0, v[0] - v[1])] : [0, 0, 0];
      },
      kpis: (L, s) => {
        const y = yr(s.t),
          Y = y1.indexOf(y),
          z = y2.includes(y) ? y : +y < +y2[0] ? y2[0] : left,
          P = y1.map((q) => sum(L, (r) => r.prod[q]?.[4])),
          R2 = y2.map((q) => sum(L, (r) => r.res[q]?.[1]));
        return [
          [
            nf(sum(L, (r) => r.prod[y]?.[4])) + " mill. Sm³",
            "tatt opp i " + y + (soFar && y === y1.at(-1) ? " (hittil)" : ""),
            P,
            "gas",
            Y,
          ],
          [nf(sum(L, (r) => r.res[z]?.[1])) + " mill. Sm³", "igjen i feltene ved slutten av " + z, R2, "oil", y2.indexOf(z)],
          [nf(OIL.money[bY("{Y}")]) + " mrd. kr", bY("regner staten med å få fra olje og gass i {Y}"), null, "in"],
        ];
      },
      cols: [
        { h: "Tallet på kartet", n: 1, u: () => m().unit, v: (r) => val(r), f: (r) => fmt(val(r)) },
        { h: "Igjen " + left + ", mill. Sm³", n: 1, v: (r) => r.left, f: (r) => nf(r.left, 1) },
        {
          h: "Andel igjen",
          n: 1,
          u: "%",
          v: (r) => (r.res[left]?.[0] ? (r.res[left][1] / r.res[left][0]) * 100 : null),
          f: (r) => (r.res[left]?.[0] ? nf((r.res[left][1] / r.res[left][0]) * 100) + " %" : "–"),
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
        ["Felt", "bubbles", "Størrelsen er det som er igjen i " + left + ", samlet etter hav."],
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
        ...(r.res[left]
          ? [
              ["Igjen ved slutten av " + left, nf(r.res[left][1], 1) + " av " + nf(r.res[left][0], 1) + " mill. Sm³"],
              ["Av det som er igjen", nf(r.res[left][2], 1) + " olje og " + nf(r.res[left][3], 1) + " gass"],
            ]
          : []),
        ...(r.prod[whole] ? [["Tatt opp i " + whole, nf(r.prod[whole][4], 1) + " mill. Sm³"]] : []),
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
            " mill. Sm³ i reservene ved slutten av " +
            left +
            ".",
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
          // Both figures, so that the reader compares them and nothing is said that a later year could make wrong.
          read: "I " + whole + " ble det tatt opp " + nf(sum(rows, (r) => r.prod[whole]?.[4])) + " mill. Sm³ fra alle feltene.",
          ask: "Hold summen mot årets produksjon før noen regner med at nye felt erstatter de gamle.",
        },
      ],
    });
}
function kommuneSurface() {
  const K = DATA.kom,
    MEAS = makeMeas();
  let A0;
  // The first year of the population is registered, the rest are projected. The other two are the last year each figure is for.
  const yearsOf = (id) => [...new Set(Object.values(K.m[id]).flatMap(Object.keys))].sort(),
    now = yearsOf("old")[0],
    fund = yearsOf("free_reserve").at(-1),
    asked = yearsOf("ros").at(-1),
    stale = asked - 4;
  const col = (f) => Object.fromEntries(K.rows.map((r, i) => [r[0], f(i)]).filter((x) => x[1]));
  K.m.rt = col((i) => ({ [DATA.money.years.at(-1)]: Math.round((DATA.geo.grant[i] * 1000) / K.rows[i][3]) }));
  K.m.rtsum = col((i) => ({ [DATA.money.years.at(-1)]: Math.round(DATA.geo.grant[i] / 1000) }));
  K.m.local = col((i) => Object.fromEntries(DATA.geo.year[i].map((n, y) => [DATA.money.years[0] + y, n])));
  DATA.geo.fn.forEach((f) => (K.m["f" + f[0]] = col((i) => (f[2][i] == null ? null : { [yearsOf("care").at(-1)]: f[2][i] }))));
  const OWN = {
    id: "own",
    name: "",
    unit: "",
    dec: 0,
    note: "",
    src: ["Lovdata", "https://lovdata.no"],
    years: [iso(TODAY).slice(0, 4)],
    breaks: [1, 2, 3, 4],
    level: "k",
    v: {},
  };
  for (const m of MEAS) {
    const v = Object.values(K.m[m.id]);
    m.years = [...new Set(v.flatMap(Object.keys))].sort();
    const all = v.flatMap(Object.values).sort((a, b) => a - b);
    if (m.unit === "år") {
      // each year is a class of its own; if there are more than five, the first class holds all the oldest
      const u = [...new Set(all)],
        late = u.slice(1).slice(-4);
      m.breaks = [0, 1, 2, 3].map((i) => late[i] ?? Infinity);
      m.first = u.length > 5 ? late[0] - 1 + " eller før" : String(u[0]);
    } else m.breaks = [1, 2, 3, 4].map((i) => all[Math.floor((all.length * i) / 5)]);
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
      v == null
        ? x === OWN
          ? "Ingen funnet"
          : "Ikke tall"
        : x.unit === "år"
          ? String(Math.round(v))
          : nf(v, x.dec) + (x.unit ? " " + x.unit : ""),
    step = (v) => {
      const b = m().breaks;
      if (v == null) return "m0";
      // the oldest year is the one to look for, so it has the strongest colour
      if (m().unit === "år") return "m" + (5 - b.filter((x) => Math.round(v) >= x).length);
      return "m" + (1 + b.filter((x) => v >= x).length);
    };
  const mk = (r, level) => ({
    id: level + r[0],
    code: r[0],
    name: r[1],
    fylke: r[2],
    people: r[3],
    robek: rbOn() ? r[4] : null,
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
      now,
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
          p = Y.filter((y) => +y <= +now);
        return yd(p.length > 1 ? p[Math.max(0, p.length - 11)] : Y[0]);
      },
      get to() {
        const Y = m().years,
          p = Y.filter((y) => +y <= +now);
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
          v = L.map((r) => val(r)).filter((z) => z != null),
          whole = L.length === rows.filter((r) => r.level === x.level).length,
          where = !whole ? "midt blant de " + nf(L.length) + " i utvalget i " : x.level === "b" ? "midt i bydelene i " : "midt i landet i ";
        return [
          // one alone is its own middle, and that says nothing
          L.length === 1 ? null : [fmt(mid(L, y)), where + y, x.years.map((z) => mid(L, z)), "law", q],
          [nf(v.length) + " av " + nf(L.length), x.level === "b" ? "bydeler har tall" : "kommuner har tall", null, "law"],
          home && home.level === x.level
            ? [fmt(val(home)), home.name + " i " + y, x.years.map((z) => val(home, x.id, z) ?? mid(L, z)), "svc", q]
            : [nf(L.reduce((n, r) => n + r.people, 0)), "innbyggere i " + now, null, "law"],
        ].filter(Boolean);
      },
      cols: [
        { h: "Fylke eller by", v: (r) => r.fylke },
        { h: "Innbyggere 2026", n: 1, v: (r) => r.people },
        // In a file the column says which figure it is, and for which year (issue #1322)
        { h: "Tallet på kartet", n: 1, u: () => m().unit, v: (r) => val(r), f: (r) => fmt(val(r)), ft: () => m().name + ", " + yr(S.t) + ". Kilde: " + m().src[0] },
        {
          h: "Første året",
          n: 1,
          off: 1,
          u: () => m().unit,
          v: (r) => val(r, A0.m, m().years[0]),
          f: (r) => fmt(val(r, A0.m, m().years[0])),
          ft: () => m().name + ", " + m().years[0] + ". Kilde: " + m().src[0],
        },
        {
          h: "80 år og eldre i 2040",
          n: 1,
          u: "%",
          off: 1,
          v: (r) => (r.level === "k" ? K.m.old[r.code]["2040"] : null),
          f: (r) => (r.level === "k" ? nf(K.m.old[r.code]["2040"], 1) + " %" : "–"),
        },
        {
          h: "Disposisjonsfond " + fund,
          n: 1,
          u: "%",
          off: 1,
          v: (r) => K.m.free_reserve[r.code]?.[fund] ?? null,
          f: (r) => {
            const v = K.m.free_reserve[r.code]?.[fund];
            return v == null ? "–" : nf(v, 1) + " %";
          },
        },
        { h: bY("{ROBEK}"), off: 1, v: (r) => (r.level === "b" || r.robek == null ? "–" : r.robek ? "Ja" : "Nei") },
        { h: "Kilde for tallet på kartet", off: 1, v: () => m().src[0], l: () => m().src[1] },
      ],
      sort: 2,
      views: [
        ["Analyse", "ana", ""],
        ["Kart", "map", ""],
        ["Prikker", "swarm", "Hver prikk er en kommune eller bydel. Jo lenger til høyre, jo høyere tall. Streken er den i midten."],
        ["Folketall", "bubbles", "Størrelsen er innbyggere i " + now + ", samlet etter fylke. Fargen er tallet du har valgt."],
        ["Tusen mennesker", "rooms", ""],
        ["Landskapet", "land", ""],
        ["Fordeling", "bars", "Lengden er innbyggere i hvert fylke. Fargen er tallet du har valgt."],
      ],
      group: (r) => r.fylke,
      weight: (r) => r.people,
      unit: " innbyggere",
      facts: (r) => [
        [r.level === "k" ? "Fylke" : "By", r.fylke],
        ["Innbyggere", nf(r.people) + " i " + now],
        ...(r.robek ? [["Økonomi", el("span", {}, "Sto på ROBEK-listen " + rbOn() + ". " + ROBEKIS + " ", rbLink())]] : []),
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
          name: (L) => nf(L.length) + " kommuner får minst 12 % på 80 år og eldre i 2040",
          rows: old40,
          fact: (L) =>
            "I " +
            nf(L.length) +
            " av " +
            nf(rows.filter((r) => r.level === "k").length) +
            " kommuner blir minst 12 prosent av innbyggerne 80 år eller eldre i 2040, i SSBs hovedalternativ. I dag gjelder det " +
            nf(rows.filter((r) => r.level === "k" && K.m.old[r.code][now] >= 12).length || "ingen") +
            ".",
          read: "Flere trenger hjelp, og færre kan gi den. Grensen på 12 prosent er KIs valg.",
          ask: "Se hvilke naboer som får samme utvikling, og ta opp samarbeid om omsorg nå.",
        },
        {
          id: "okonomi",
          m: "free_reserve",
          name: (L) => nf(L.length) + " kommuner har lite å gå på",
          rows: (r) => r.level === "k" && (K.m.free_reserve[r.code]?.[fund] ?? 99) < 3,
          fact: (L) =>
            nf(L.length) +
            " kommuner hadde disposisjonsfond under 3 prosent av driftsinntektene i " +
            fund +
            ". " +
            (L.some((r) => r.robek != null)
              ? nf(L.filter((r) => r.robek).length) + " av dem sto på ROBEK-listen " + rbOn() + ". " + rbFrom()
              : ""),
          read: "Med lite på bok kan én dårlig vinter eller én dyr sak gi kutt i tjenestene. Grensen på 3 prosent er KIs valg.",
          ask: "Se dem sammen med andelen eldre. Noen får begge problemene samtidig.",
        },
        {
          id: "ros",
          m: "ros",
          name: (L) => nf(L.length) + " kommuner har en risikoanalyse fra " + stale + " eller før",
          rows: (r) => r.level === "k" && (K.m.ros[r.code]?.[asked] ?? 9999) <= stale,
          fact: (L) =>
            nf(L.length) +
            " av " +
            nf(Object.keys(K.m.ros).length) +
            " kommuner med svar har oppgitt til DSB at den siste helhetlige analysen er fra " +
            stale +
            " eller tidligere.",
          read: "Ekstremvær og en ny sikkerhetssituasjon kan ha endret bildet siden da.",
          ask: "Sjekk om analysen dekker det farekartet viser, og avtal når den skal fornyes.",
        },
      ],
    });
}
