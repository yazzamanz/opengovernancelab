/* ---- Analyser on Kommune, what is worked out from several figures, and what the colours can show. The figures of one kommune are put beside what is coming: more old people, fewer
   children, fewer of working age. A colour is a way to divide the kommuner, or any of the figures as levels from light to dark. ---- */
const KTO = "2040", // the year ahead that the divisions and the ready-made questions look to
  /* What has changed since the first year we have. Each is a figure of its own once the years are here. */
  KSINCE = ["free_reserve", "net_loan_debt", "fig-gebyr", "fig-leger", "fig-sysselsatte", "fig-ufore", "fig-lavinntekt-barn", "fig-grunnskolepoeng", "fig-fravaer", "fig-lekkasje", "fig-hjemmetjeneste", "fig-sykehjem", "fig-barnevernstiltak"],
  KFEES = ["fig-vanngebyr", "fig-avlopsgebyr", "fig-avfallsgebyr"],
  kLast = (id, c) => {
    const m = DATA.kom.m[id]?.[c];
    return m ? m[Object.keys(m).sort().at(-1)] : null;
  },
  /* The parts of the country, by the first two digits of the number */
  KPART = [
    ["Østlandet", ["03", "31", "32", "33", "34", "39", "40"]],
    ["Sør- og Vestlandet", ["11", "15", "42", "46"]],
    ["Trøndelag", ["50"]],
    ["Nord-Norge", ["18", "55", "56"]],
  ],
  KGROW = ["Blir færre", "Omtrent som nå", "Blir flere"],
  KROB = ["Ikke på listen", "På listen"],
  kGrow = (c) => {
    const v = DATA.kom.m.people?.[c]?.[KTO];
    return v == null ? null : KGROW[v < -2 ? 0 : v > 2 ? 2 : 1];
  },
  /* The ways to divide the kommuner. They can stand on the horizontal axis too (ANAX), under the same name. */
  KDIV = {
    str: { L: ANASIZE.map((a) => a[1]), val: (r) => (r.level === "k" ? ANASIZE.find(([k]) => r.people < k)[1] : null), tip: "Etter hvor mange som bor der i dag." },
    vekst: { L: KGROW, val: (r) => (r.level === "k" ? kGrow(r.code) : null), tip: () => "SSBs framskriving av folketallet til " + KTO + ", hovedalternativet. «Omtrent som nå» er høyst 2 prosent opp eller ned." },
    robek: { L: KROB, val: (r) => (r.level !== "k" || r.robek == null || !rbOn() ? null : KROB[r.robek ? 1 : 0]), tip: () => ROBEKIS + " " + rbFrom(), get name() { return "ROBEK per " + rbOn(); } },
    del: { val: (r) => (r.level === "k" ? KPART.find((p) => p[1].includes(r.code.slice(0, 2)))?.[0] || null : null), tip: "Agder, Rogaland, Vestland og Møre og Romsdal er samlet i «Sør- og Vestlandet»." },
    by: { val: (r) => (r.level === "b" ? r.fylke : null) },
  };
for (const [k, c] of Object.entries(KDIV)) Object.assign(c, { id: k, h: k }, k === "robek" ? {} : { name: ANAX.find((a) => a[0] === k)?.[1] || "By" });
/* The figures worked out from the residents of each age, and the two that wait for the years behind */
function kMeas() {
  const K = DATA.kom,
    p14746 = measOf("innb")?.src,
    codes = K.rows.map((r) => r[0]),
    ages = (c, f) => {
      const a = K.age["k" + c] || {},
        a0 = a[Object.keys(a).sort()[0]];
      return Object.fromEntries(Object.entries(a).map(([y, v]) => [y, f(v, a0, c)]).filter((x) => x[1] != null));
    },
    r1 = (v) => Math.round(v * 10) / 10,
    pct = (i) => (a, a0) => (a0[i] ? r1((a[i] / a0[i] - 1) * 100) : null),
    put = (id, o, f) => {
      if (measOf(id)) return;
      const vals = f ? Object.fromEntries(codes.map((c) => [c, ages(c, f)]).filter((x) => Object.keys(x[1]).length)) : {},
        V = sortN(Object.values(vals).flatMap(Object.values));
      if (f && !V.length) return;
      K.m[id] = vals;
      KS.meas.push({ id, note: "", part: null, level: "k", unit: "", dec: 1, ...o, years: [...new Set(Object.values(vals).flatMap(Object.keys))].sort(), breaks: V.length ? [1, 2, 3, 4].map((i) => V[Math.floor((V.length * i) / 5)]) : [0, 0, 0, 0] });
    },
    ssb = "Regnet ut av siden fra SSBs framskriving, hovedalternativet.",
    y0 = measOf("innb")?.years[0];
  if (!p14746) return;
  for (const [id, i, w, note] of [
    ["d80", 3, "80 år og eldre", ""],
    ["d18", 0, "barn og unge under 18 år", " Færre barn kan gi ledig plass i skoler og barnehager."],
    ["dwork", 1, "18–66 år", " De fleste som er i arbeid, er i denne alderen."],
  ])
    put(id, { name: "Endring i antall " + w + " siden " + y0, short: "Endring i antall " + w, unit: "%", zero: 1, note: ssb + note, src: p14746 }, pct(i));
  // The same share of the old get the service, and there are more of the old
  for (const [id, from, w, w2] of [
    ["plass", "fig-sykehjem", "Flere plasser på institusjon", "på institusjon"],
    ["hjelp", "fig-hjemmetjeneste", "Flere med hjelp hjemme", "med hjelp hjemme"],
  ])
    put(
      id,
      { name: w + " enn i " + y0 + ", per 1 000 innbyggere, hvis like stor andel på 80+ får det", short: w + " per 1 000", zero: 1, note: "Regnet ut av siden: andelen på 80+ " + w2 + " i dag, ganget med hvor mange flere på 80+ SSB venter. Bor flere hjemme lenger, blir tallet lavere. Det er ikke en prognose.", src: measOf(from)?.src || p14746 },
      (a, a0, c) => {
        const s = kLast(from, c);
        return s == null ? null : r1((((s / 100) * (a[3] - a0[3])) / add(a0)) * 1000);
      },
    );
  if (KFEES.every(measOf)) put("fig-gebyr", { name: "Vann, avløp og avfall: årsgebyrene samlet", short: "Kommunale gebyrer", topic: "gebyr", unit: "kr", dec: 0, zero: 1, note: "Regnet ut av siden: de tre gebyrene lagt sammen, uten merverdiavgift. Gebyr for feiing og eiendomsskatt er ikke med.", src: measOf(KFEES[0]).src });
  for (const id of KSINCE) {
    const x = measOf(id);
    if (x) put("siden-" + id, { name: "Endring i " + lower1(shortN(x)), short: "Endring i " + lower1(shortN(x)), unit: x.unit === "%" ? "prosentpoeng" : x.unit, dec: x.dec, zero: 1, since: id, src: x.src });
  }
  kYears(1);
}
/* What needs the years behind: filled when they have come, and with this year's fees before that */
function kYears(first) {
  const m = DATA.kom.m,
    fill = (x) => {
      const V = sortN(Object.values(m[x.id]).flatMap(Object.values));
      x.years = [...new Set(Object.values(m[x.id]).flatMap(Object.keys))].sort();
      if (V.length) x.breaks = [1, 2, 3, 4].map((i) => V[Math.floor((V.length * i) / 5)]);
    },
    fee = measOf("fig-gebyr");
  if (fee) {
    for (const [c] of DATA.kom.rows)
      for (const y of Object.keys(m[KFEES[0]][c] || {})) {
        const V = KFEES.map((id) => m[id][c]?.[y]);
        if (V.every((v) => v != null)) (m["fig-gebyr"][c] ||= {})[y] = add(V);
      }
    fill(fee);
  }
  if (first) return;
  for (const x of KS.meas.filter((z) => z.since)) {
    const Y = measOf(x.since).years;
    if (Y.length < 2) continue;
    m[x.id] = Object.fromEntries(Object.entries(m[x.since]).filter(([, v]) => v[Y[0]] != null && v[Y.at(-1)] != null).map(([c, v]) => [c, { [Y.at(-1)]: +(v[Y.at(-1)] - v[Y[0]]).toFixed(2) }]));
    x.name = x.short + " fra " + Y[0] + " til " + Y.at(-1);
    x.note = "Regnet ut av siden: tallet for " + Y.at(-1) + " minus tallet for " + Y[0] + ".";
    fill(x);
  }
}
/* ---- The colours ---- */
const kNums = new Map(),
  /* The year a figure has as a colour: the latest, or the year ahead where SSB has projected it */
  kYear = (x) => (projected(x) ? KTO : x.years.at(-1));
/* What the colours show: one of the divisions, or «#» and a figure */
function kByOf(id, lev = "k") {
  if (!id) return null;
  if (KDIV[id]) return (id === "by") === (lev === "b") ? KDIV[id] : null;
  const x = id[0] === "#" && measOf(id.slice(1));
  if (!x || x.mix || x.level !== lev || !x.years?.length) return null;
  const y = kYear(x),
    k = id + y + ANA.loaded;
  if (!kNums.has(k)) {
    const raw = { h: id, how: "med", unit: x.unit === "%" ? "%" : "", val: (r) => (r.level === lev ? aval(r, x, y) : null) },
      T = x.unit === "år" ? kYearLevels(raw) : fLevels(raw, A.rows);
    kNums.set(k, { id, h: id, num: 1, name: shortN(x) + (projected(x) ? " i " + y : ""), L: T.L, src: x.src, tip: () => x.name + ", " + y + "." + (x.note ? " " + asShown(x.note) : ""), val: (r) => T.of(raw.val(r)) });
  }
  return kNums.get(k);
}
/* A year has no decimals and no thousands: three groups, from the oldest */
function kYearLevels(c) {
  const P = sortN(A.rows.map(c.val).filter((v) => v != null)),
    [a, b] = [1 / 3, 2 / 3].map((p) => P[Math.floor((P.length - 1) * p)]),
    L = a < b ? [a + " eller før", a + 1 === b ? String(b) : a + 1 + "–" + b, "Etter " + b] : [a + " eller før", "Etter " + a];
  return { L, of: (v) => (v == null ? null : v <= a ? L[0] : a < b && v <= b ? L[1] : L.at(-1)) };
}
const /* The figures where each mark is one kommune, or a line is a group of them, can have a colour */
  KTONE = ["punkt", "linje", "prikker", "fordeling", "rang"],
  kHueW = (n) => (n.pb && KTONE.includes(n.fig) ? n.pb : null),
  /* The groups of the colours, with the numbers of each. Two kommuner say nothing about a group. */
  kParts = (n) => n.dots.L.map((l) => ({ l, R: n.G.filter((r) => n.pb.val(r) === l) })).filter((g2) => g2.R.length > 2),
  /* What the colours tell, in words */
  kToneSays = (n) => {
    const { Y } = n,
      q = (l) => "«" + asShown(l) + "»",
      by = asShown(n.pb.name);
    if (n.fig === "linje") {
      const T = kParts(n)
        .map((g2) => ({ ...g2, s: medSerie({ ...n, G: g2.R }) }))
        .filter((g2) => g2.s.length > 1)
        .map((g2) => ({ ...g2, a: g2.s[0].q2, b: g2.s.at(-1).q2 }))
        .sort((a, b) => b.b - a.b);
      if (T.length < 2) return null;
      const w = (g2) => q(g2.l) + " (fra " + fm(g2.a, Y) + " til " + fm(g2.b, Y) + ")";
      return "Etter " + lower1(by) + ": Høyest i " + T[0].s.at(-1).x + " ligger " + w(T[0]) + ". Lavest ligger " + w(T.at(-1)) + ".";
    }
    const T = kParts(n)
      .map((g2) => ({ ...g2, m: midOf(g2.R.map((r) => aval(r, Y, n.y))) }))
      .filter((g2) => g2.m.n > 2)
      .sort((a, b) => b.m.q2 - a.m.q2);
    if (T.length < 2) return null;
    if (T[0].m.q2 === T.at(-1).m.q2) return "Fargene, " + lower1(by) + ", gir ingen forskjell: Den midterste har " + fm(T[0].m.q2, Y) + " i både " + q(T[0].l) + " og " + q(T.at(-1).l) + ".";
    return "Etter " + lower1(by) + ": I " + q(T[0].l) + " har den midterste " + fm(T[0].m.q2, Y) + ", mot " + fm(T.at(-1).m.q2, Y) + " i " + q(T.at(-1).l) + ".";
  },
  /* The corner of the figure a ready-made question is about: ``c`` is l or h for the horizontal axis and then for the vertical one, the quarter with the lowest or the highest numbers.
     Those in it are counted and the largest are named. It is a count, not a ranking. */
  kCorner = (n) => {
    const c = n.x === "tall" && n.fig === "punkt" && kTries().find(kIs)?.[3].c,
      P = c ? pairs(n) : [];
    if (P.length < 20) return null;
    const hi = [c[0] === "h", c[1] === "h"],
      [qx, qy] = [0, 1].map((i) => qtl(sortN(P.map((p) => p[i])), hi[i] ? 0.75 : 0.25)),
      R = P.filter((p) => (hi[0] ? p[0] >= qx : p[0] <= qx) && (hi[1] ? p[1] >= qy : p[1] <= qy))
        .map((p) => p[2])
        .sort((a, b) => b.people - a.people),
      w = (i, X) => "den fjerdedelen med " + (X.unit === "år" ? (hi[i] ? "nyest" : "eldst") + " årstall for " : (hi[i] ? "høyest" : "lavest") + " tall for ") + lower1(shortN(X)),
      own = n.own && P.some((p) => p[2] === n.own) ? " " + n.own.name + (R.includes(n.own) ? " er en av dem." : " er ikke blant dem.") : "";
    return {
      x: qx,
      y: qy,
      hi,
      R,
      t: R.length
        ? nf(R.length) + (R.length === 1 ? " kommune er" : " kommuner er") + " både i " + w(0, n.X) + " og i " + w(1, n.Y) + ". " + (R.length > 3 ? "De tre største av dem er " : "Det gjelder ") + listW(R.slice(0, 3).map((r) => r.name)) + "." + own
        : "",
    };
  },
  /* How to read each figure, for one who has not seen such a figure before */
  KREAD = {
    punkt: "Hvert punkt er én kommune. Høyt oppe betyr høyt tall på y-aksen, langt til høyre betyr høyt tall på x-aksen. Punkter langt fra linjen skiller seg ut.",
    linje: "Følg linjen fra venstre mot høyre. Går den opp, øker tallet. Der den blir stiplet, begynner framtiden.",
    prikker: "Hver prikk er én kommune. Jo lenger til høyre, jo høyere tall. Streken er den midterste i gruppen.",
    fordeling: "Hver søyle er et område på skalaen, og høyden er hvor mange kommuner som ligger der.",
    stolper: "Hver stolpe er den midterste kommunen i gruppen: Halvparten har høyere tall, og halvparten har lavere.",
    trapp: "Begynn øverst, med snittet i landet. Hvert trinn viser hva kommunen bruker mer eller mindre på.",
  },
  /* The ready-made questions of a theme that the data in this build can answer */
  kTries = (q = qOf()) => (q.tries || []).filter(([, y, x, o]) => measOf(y)?.years?.length && (ANAX.some((a) => a[0] === x) || measOf(x)?.years?.length) && (!o.by || (o.by === "robek" ? rbOn() : kByOf(o.by)))),
  kIs = (t) => A.m === t[1] && S.x === t[2] && (S.by || "") === (t[3].by || "");
/* The lines of each group: how small and large kommuner have gone each their way, or will */
function kLines(n, w, h) {
  const { Y } = n,
    T = kParts(n)
      .map((g2) => ({ ...g2, s: medSerie({ ...n, G: g2.R }), c: n.dots.col.get(g2.l), t: asShown(g2.l) }))
      .filter((g2) => g2.s.length),
    own = n.own ? serie(n.own, Y) : [],
    now = +iso(TODAY).slice(0, 4),
    V = [...T.flatMap((g2) => g2.s.map((q) => q.q2)), ...own.map((p) => p[1])];
  if (!V.length) return frame(w, 60, "Ingen tall", tx(0, 30, "Kilden har ikke tall for dette utvalget.", { class: "nn" }));
  const y = scaleOf(V, h - 34, 26, { zero: Y.zero }),
    L = padL(y, Y),
    X2 = Y.years.map(Number),
    names = [...T.map((g2) => ({ y: y(g2.s.at(-1).q2), t: g2.t, c: g2.c, h: g2.t })), ...(own.length ? [{ y: y(own.at(-1)[1]), t: n.own.name, c: "ink", b: 1 }] : [])],
    R = Math.min(w * 0.34, Math.max(...names.map((q) => textW(q.t, 13))) + 18),
    x = scaleOf([X2[0], X2.at(-1)], L + 8, w - R, { tight: 1, whole: 1, n: w < 480 ? 4 : 8 }),
    way = (P, c, o) => {
      const i = projected(Y) ? P.findIndex((p) => p[0] >= now) : P.length - 1,
        k = i < 0 ? P.length - 1 : i,
        d = (Q) => wayD(Q.map((p) => [x(p[0]), y(p[1])]));
      return [P.slice(0, k + 1), P.slice(k)].map((Q, j) => (Q.length > 1 ? sv("path", { class: "ln" + (j ? " ds" : ""), d: d(Q), style: "stroke:" + cv(c), ...o }) : null));
    },
    at = sv("g"),
    step = (m) => {
      const a = x(+m.y),
        v = (g2) => g2.s.find((q) => q.x === +m.y)?.q2,
        o = own.find((p) => p[0] === +m.y)?.[1];
      at.replaceChildren(
        sv("line", { x1: a, x2: a, y1: 26, y2: h - 34, class: "nowl" }),
        ...T.filter((g2) => v(g2) != null).map((g2) => sv("circle", { cx: a, cy: y(v(g2)), r: 4.5, class: "ed", "data-h": g2.t, style: "fill:" + cv(g2.c) })),
        ...(o == null ? [] : [sv("circle", { cx: a, cy: y(o), r: 4.5, class: "ed", style: "fill:" + cv("ink") }), ...(n.pick ? ringAt(a, y(o), 4) : [])]),
      );
    };
  step(n);
  ANA.step = step;
  apart(names, 16, 30, h - 38);
  const yearAt = (e) => {
    const b = e.currentTarget.getBoundingClientRect(),
      v = x.lo + ((e.clientX - b.left) / b.width) * (x.hi - x.lo);
    return X2.reduce((p, q) => (Math.abs(q - v) < Math.abs(p - v) ? q : p));
  };
  return frame(
    w,
    h,
    anaTitle(n) + ". En linje for hver gruppe. Tallene står i filen for Excel.",
    yAxis(y, L, w - R, Y),
    x.ticks.map((t) => tx(x(t), h - 14, String(t), { class: "tk", "text-anchor": "middle" })),
    tx(0, 13, cutW("↑ " + shortN(Y) + unitW(Y) + ", den midterste i gruppen", w - 10), { class: "an" }),
    T.map((g2) => way(g2.s.map((q) => [q.x, q.q2]), g2.c, { "data-h": g2.t })),
    own.length ? way(own, "ink", {}) : null,
    at,
    names.map((q) => [sv("circle", { cx: w - R + 8, cy: q.y, r: 4, "data-h": q.h, style: "fill:" + cv(q.c) }), tx(w - R + 16, q.y + 4, cutW(q.t, R - 16), { class: q.b ? "nh" : "nn", "data-h": q.h })]),
    sv("rect", {
      x: L,
      y: 0,
      width: Math.max(1, w - R - L),
      height: h,
      class: "hit",
      onpointermove: (e) => {
        const u = yearAt(e),
          o = own.find((p) => p[0] === u);
        tipAt(e, el("b", {}, String(u)), T.map((g2) => ((q) => (q ? row2(g2.t, fm(q.q2, Y)) : null))(g2.s.find((z) => z.x === u))), o ? row2(n.own.name, fm(o[1], Y)) : null);
      },
      onpointerleave: (e) => tipAt(e),
      onclick: (e) => {
        S.t = clamp(num(yearAt(e) + "-12-31"), S.from, S.to);
        S.tf = null;
        playing = false;
        narrow();
      },
    }),
  );
}
/* ---- The left bar: what one wonders about comes first, then the axes and the colours ---- */
function kAsk(n) {
  const T = kTries(),
    asks = Object.keys(FASK).filter((k) => T.some((t) => t[3].ask === k)),
    key = "kommune:" + qOf().id,
    keepA = (k) => ((fRail.ask ||= {})[key] = k),
    was = fRail.ask?.[key],
    ask = asks.includes(was) ? was : T.find(kIs)?.[3].ask || asks[0];
  if (!T.length) return null;
  return el(
    "div",
    { class: "tries" },
    el("b", { class: "lab" }, "Hva lurer du på?"),
    el(
      "div",
      { class: "chips", role: "group", "aria-label": "Hva lurer du på?" },
      asks.map((k) =>
        el(
          "button",
          {
            type: "button",
            class: "chip",
            "aria-pressed": k === ask,
            title: FASK[k][1],
            onclick: () => {
              keepA(k);
              rail();
              $("rail").querySelector('.tries .chip[aria-pressed="true"]')?.focus();
            },
          },
          FASK[k][0],
        ),
      ),
    ),
    el("small", { class: "soft" }, FASK[ask]?.[1]),
    T.filter((t) => t[3].ask === ask).map((t) =>
      el(
        "button",
        {
          type: "button",
          "aria-pressed": isAna() && kIs(t),
          onclick: () => {
            keepA(ask);
            anaSet(t[1], t[2], t[3].xt ? KTO : "", t[3]);
            if (innerWidth < 761) $("stage").scrollIntoView({ block: "start" }); // on a phone the figure lies below the choices
          },
        },
        thumb(ANATH[kFirst(figsFor({ ...anaQ(t[1], t[2]), one: !!n.own }), !!t[3].by)[0]] || "swarm"),
        el("span", {}, t[0]),
      ),
    ),
  );
}
/* With a colour, a figure that has one mark for each kommune says more than bars of the middle one */
const kFirst = (L, by) => (by && L.includes("prikker") ? ["prikker", ...L.filter((k) => k !== "prikker")] : L);
function kColours(n, opts, M2) {
  const now = n.pb?.id || "",
    G2 = Object.values(KDIV).filter((c) => (c.id === "by") === (n.Y.level === "b") && c.id !== n.x && (c.id !== "robek" || rbOn()));
  return el(
    "div",
    { class: "axis" },
    el("label", { class: "lab", for: "byx" }, "Fargene viser"),
    el(
      "select",
      {
        class: "f",
        id: "byx",
        onkeydown: askFirst,
        onchange: (e) => {
          S.by = e.target.value;
          S.fig = "";
          ANA.key = "";
          rail();
          apply();
        },
      },
      el("option", { value: "", selected: now ? null : "" }, "Ingen inndeling"),
      el("optgroup", { label: "Grupper" }, G2.map((c) => el("option", { value: c.id, selected: c.id === now ? "" : null }, c.name))),
      // Every figure can be a colour, from light to dark
      opts(M2.filter((z) => z.level === n.Y.level && z.id !== n.Y.id && !z.mix && z.years?.length), now[0] === "#" ? now.slice(1) : "").map((g2) => {
        g2.querySelectorAll("option").forEach((o) => (o.value = "#" + o.value));
        return g2;
      }),
    ),
    now && !kHueW(n) ? el("small", { class: "soft" }, "Denne figuren har ikke plass til fargene. Velg en annen figur over den.") : null,
  );
}
