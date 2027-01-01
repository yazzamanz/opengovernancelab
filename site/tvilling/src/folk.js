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
    [2, "Omsorg", ["nursing_home", "home_care"]],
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
  FOLK = { wait: 1, say: "Henter folkene …" };
  try {
    const d = await askFile("lag-folk.json"),
      N = d.cuts.length,
      all = Object.values(d.k)[0].map(() => Array(N).fill(0));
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
    if (!d.tax?.rate || !d.pen?.rate) throw new Error("no tax or pension by age");
    FOLK = { ...d, y: +d.y, all, lay, N, paths: new Map() };
  } catch (e) {
    console.error(e);
    FOLK = { wait: 1, say: "Tallene om folk og tjenester kom ikke fram." };
    if (isFolk() || isFM()) $("say").replaceChildren(FOLK.say);
    return;
  }
  newClock();
  if (isFolk() || isFM()) {
    layout();
    wake();
  }
  figures();
}
function pathOf(code, y0 = FOLK.y) {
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
      const rooms = ROOM.map(([k, , h]) => (h ? add(h, (id) => use.get(id)[k]) : 0));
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
      return { y: y0 + i, b, layers, rooms, fig, rows, kr, each: kr / layers[2] };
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
  const P = pathOf("§", path[0].y);
  simHeld.folk = { key: simHeld.key, P };
  return P;
}
const folkNow = () => {
    if (A.sim) {
      const P = simFolk(),
        y = clamp(+A.yr(S.t) - P[0].y, 0, P.length - 1);
      return { P, first: P[0], now: P[y], code: "§", name: simName() };
    }
    const gk = A.measures || A.id === "min" ? gs() : S.place ? KS.rows.find((r) => r.code === S.place && r.level === "k") : null,
      code = gk?.level === "k" && FOLK.k[gk.code] ? gk.code : "",
      P = pathOf(code),
      y = clamp(+A.yr(S.t) - P[0].y, 0, P.length - 1);
    return { P, first: P[0], now: P[y], code, name: code ? gk.name : asShown("Norge") };
  },
  money = (n) =>
    n >= 1e9 ? nf(n / 1e9, n < 2e10 ? 1 : 0) + " mrd. kr" : n >= 1e5 ? nf(n / 1e6, n < 1e7 ? 1 : 0) + " mill. kr" : nf(n) + " kr",
  /* Sums that stand side by side have one unit, by how large they are together: a small kommune has no billions */
  sums = (all) => (all >= 1e10 ? [" mrd.", (n) => nf(n / 1e9, n < 1e10 ? 1 : 0)] : [" mill.", (n) => nf(n / 1e6, n < 1e7 ? 1 : 0)]),
  krn = (n) => (n >= 1e6 ? nf(n / 1e6, 2) + " mill. kr" : nf(n < 1000 ? n : Math.round(n / 100) * 100) + " kr"),
  pct = (a, b) => {
    const p = (b / a - 1) * 100;
    return Math.abs(p) > 1e-12 ? (p > 0 ? "opp " : "ned ") + nf(Math.abs(p)) + " %" : "som";
  };
/* The services of the model that the kommune does not give: the state's and the fylkeskommune's. A service the data says nothing of is not counted among them. */
const isKom = (code) => /^\d{4}$/.test(code || ""),
  notOwn = () => FOLK.s.filter((v) => v.who && v.who !== "kommune"),
  /* "Staten og fylket betaler sykehus, …": who pays them, in words, from the data (issue #1320) */
  notOwnSay = () => {
    const L = notOwn(),
      who = [L.some((v) => v.who === "stat") && "staten", L.some((v) => v.who === "fylkeskommune") && "fylket"].filter(Boolean).join(" og ");
    if (!L.length) return "";
    const n = L.map((v) => asShown(v.n).toLowerCase());
    return who[0].toUpperCase() + who.slice(1) + " betaler " + (n.length > 1 ? n.slice(0, -1).join(", ") + " og " + n.at(-1) : n[0]) + ".";
  };
function folkKpis() {
  if (!FOLK || FOLK.wait) return [];
  const { P, first, now, code } = folkNow(),
    kom = isKom(code),
    k = now.y - first.y,
    w = (a, b) => (k ? ", " + pct(a, b) + (pct(a, b) === "som" ? " i " : " siden ") + first.y : "");
  return [
    [
      money(now.kr),
      (kom ? "er beregnet kostnad for " : "koster ") +
        nf(FOLK.s.length) +
        " tjenester i " +
        now.y +
        (k ? ", " + pct(first.kr, now.kr).replace("som", "likt med") + (pct(first.kr, now.kr) === "som" ? " " : " siden ") + first.y : "") +
        (kom && notOwn().length ? ". Kommunen betaler ikke alle" : ""),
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
    $("say").replaceChildren(FOLK.say);
    return;
  }
  const { P, first, now, name } = folkNow(),
    rooms = A.views[S.view][1] === "rooms";
  $("say").replaceChildren(
    el("b", {}, name + (rooms ? (A.sim ? ", tusen mennesker, " : " som tusen mennesker, ") : ", kostnad etter alder, ") + now.y),
    rooms
      ? "Skatt mot " +
          nf(FOLK.s.length) +
          " tjenester og pensjon. Moms, sykepenger og barnetrygd er ikke med." +
          (now.y > first.y ? " Stiplet: " + first.y + "." : "")
      : "Bredde: hvor mange. Høyde: hva én koster i året. Stiplet strek er " + first.y + ".",
    folkMark(),
  );
  if (rooms) {
    const said = saidTo();
    if (!FK || FK.P !== P || FK.W !== W || FK.H !== H || FK.said !== said) FK = { P, W, H, said, ...fitRooms(P, said) };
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
// Where the words above the picture end. They take more lines in a narrow window, and the headings of the picture begin below them. Hidden words take no room.
const saidTo = () => $("say").offsetTop + $("say").offsetHeight;
function fitRooms(P, said = 0) {
  P.forEach((p) => {
    p.tax ||= taxBy(p.b);
    p.cost ||= LAGS.map((_, k) => costBy(p, k));
    p.pen ||= penBy(p.b);
  });
  // With the panel open there is less room: the money gets less of it, so that the people of every age fit
  const sm = W < (H < 700 ? 700 : 720),
    tight = !sm && W < 930,
    top0 = Math.max(sm ? 92 : tight ? 114 : 98, said + 32),
    gap = sm || tight ? 10 : 18,
    lw = sm ? 8 : tight ? 130 : 158,
    mT = Math.max(...P.flatMap((p) => p.tax)),
    mK = Math.max(...P.flatMap((p) => p.cost.map((v, k) => v + p.pen[k]))),
    zone = sm ? W - 16 : tight ? clamp(W - 475, 225, 300) : clamp(W * 0.42, 330, 720),
    co = sm ? clamp((zone * mK) / (mT + mK), 110, zone * 0.6) : Math.max(clamp(W * 0.17, 140, 262), (zone * mK) / (mT + mK)),
    px = Math.min((zone - co) / mT, co / mK),
    ax = W - (sm ? 8 : 16) - co,
    mw = sm ? W - 16 : W - lw - zone - 16 - (tight ? 8 : 30),
    x0 = lw,
    head = sm ? 50 : 36,
    below = sm ? 42 : 0,
    most = ROOM.map((_, i) => Math.max(...P.map((p) => p.fig[i]), 1)),
    room = H - top0 - 4,
    flat = !sm && room < 366, // a low screen: the bands are as low as their words allow
    lie = flat ? 3 : 6,
    low = sm ? 0 : flat ? 10 : Math.max(22, clamp(room / 5.4 - 6, 64, 100) * 0.83 - head - 8);
  g.font = "600 13px system-ui,sans-serif";
  const named = ROOM.map((x) => g.measureText(x[1]).width + 4);
  for (let c = 22; c > 2.6; c *= 0.98) {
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
      need += band[k].h + lie;
    }
    if ((ok && need <= room) || c < 2.7) {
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
        y += b.h + lie;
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
/* How many of a thousand. A few people in a large country are fewer than one, and not none. */
const ofK = (p, i) => (!p.fig[i] && p.rooms[i] > 0 ? "under 1" : nf(p.fig[i]));
const roomFacts = (i, { first, now, name }) => {
  const [k, n, h] = ROOM[i],
    u = now.rooms[i],
    a = first.rooms[i];
  return {
    k: "folk",
    name: n,
    sub: LAGS[k][0] + ", " + LAGS[k][1] + ". " + name + ", " + now.y,
    facts: [
      ["Av tusen", ofK(now, i) + (now.y > first.y ? " (" + first.y + ": " + ofK(first, i) + ")" : "")],
      ["Mennesker", nf(u)],
      ...(now.y > first.y ? [["Siden " + first.y, (u >= a ? "+" : "−") + nf(Math.abs(u - a))]] : []),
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
      g.font = "600 12px system-ui,sans-serif";
      if (g.measureText(n).width + 12 < l && h > 17) write(n, x + a + 6, y + h / 2 + 4.5, { b: 1, z: 12, halo: rgba(C.stage, 0.55) });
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
    late = now.y > first.y,
    [unit1, sum1] = sums(now.kr),
    src = [
      ["SSB, tabell 10942", "https://www.ssb.no/statbank/table/10942"],
      ["SSB, tabell 14746", "https://www.ssb.no/statbank/table/14746"],
    ];
  const hd = sm ? 12 : co < 235 ? 13.5 : 15,
    hy = top0 - (sm ? 10 : 14);
  if (!sm)
    write(late ? nf(add(F)) + " mennesker der det var 1000 i " + first.y : "Tusen mennesker", x0, hy, { b: 1, z: 14, halo: C.stage });
  write(sm ? "Skatt " + money(add(now.tax)) : "Betaler " + money(add(now.tax)) + " i skatt", xi - 8, hy, {
    al: "right",
    b: 1,
    z: hd,
    c: "in",
    halo: C.stage,
  });
  {
    let t1 = (sm ? "Ut " : "Tjenester ") + sum1(now.kr);
    const t2 = " + pensjon " + sum1(add(now.pen)) + unit1;
    // The unit is never left out: where the line is too long, the letters are smaller, and then it is two lines
    const long = () => g.measureText(asShown(t1)).width + g.measureText(asShown(t2)).width,
      fits = (z) => ((g.font = "600 " + z + "px system-ui,sans-serif"), xo + 8 + long() <= W - 4),
      z = [hd, 13, 12].find((q) => q <= hd && fits(q)) || 12;
    if (!fits(z)) t1 = "Ut " + sum1(now.kr);
    const one = fits(z);
    write(t1, xo + 8, one ? hy : hy - 14, { b: 1, z, c: "out", halo: C.stage });
    write(one ? t2 : t2.trim(), one ? xo + 8 + g.measureText(asShown(t1)).width : xo + 8, hy, { b: 1, z, c: "sol", halo: C.stage });
  }
  LAGS.forEach(([n, ages, , , cc], k) => {
    const b = band[k],
      o = { halo: C.stage },
      N = add(ROOM.map((r, i) => (r[0] === k ? F[i] : 0))),
      d = N - add(ROOM.map((r, i) => (r[0] === k ? F0[i] : 0))),
      since = late ? (d ? (d > 0 ? "+" : "−") + Math.abs(d) + " siden " : "som i ") + first.y : "";
    g.globalAlpha = 0.075;
    g.fillStyle = C[cc];
    g.fillRect(0, b.y, W, b.h);
    g.globalAlpha = 1;
    g.fillRect(0, b.y, 4, b.h);
    if (sm) {
      write(nf(N) + " " + n, 10, b.y + 16, { ...o, b: 1, z: 13 });
      write(ages + (since ? ", " + since : ""), 10 + g.measureText(nf(N) + " " + n).width + 10, b.y + 16, { ...o, z: 12, soft: 1 });
    } else if (b.h > 92) {
      const m = b.y + b.h / 2;
      write(nf(N), 16, m - 14, { ...o, b: 1, z: 26 });
      write(n, 16, m + 6, { ...o, b: 1, z: 13 });
      write(ages, 16, m + 23, { ...o, z: 12, soft: 1 });
      if (since) write(since, 16, m + 39, { ...o, z: 12, soft: 1 });
    } else {
      const m = b.y + b.h / 2;
      write(nf(N), 16, m - 6, { ...o, b: 1, z: 20 });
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
      z = sm ? 12 : 14,
      ppl = now.layers[k];
    moneyBar(xi, y, w, bh, "in", late ? first.tax[k] * px : null, C.in, [[T * px, 0.85]]);
    const L = now.rows
        .map((x) => [
          x.v.n.replace(" for voksne", "").replace("Universitet og høgskole", "Universitet").replace("Videregående skole", "Videregående"),
          x.by[k] * x.v.one,
        ])
        .sort((a, b) => b[1] - a[1]),
      parts = L.map(([, v], q) => [v * px, [0.95, 0.72, 0.55, 0.42][Math.min(q, 3)]]).filter((p) => p[0] > 0.6);
    if (G2 > 0) parts.push([G2 * px, 0.85, null, C.sol]);
    moneyBar(xo, y, w, bh, "out", late ? KG0 * px : null, C.out, parts);
    const tw = T > 0 ? money(T) : "Ingen",
      e1 = T > 0 ? each2(T, ppl) : "",
      e2 = each2(KG, ppl);
    g.font = "600 " + z + "px system-ui,sans-serif";
    write(tw, xi - 5, ly, { ...o, al: "right", b: 1, z });
    if (!sm) {
      const t1 = g.measureText(tw).width;
      g.font = "400 13px system-ui,sans-serif";
      if (e1 && t1 + 15 + g.measureText(asShown(e1)).width < left) write(e1, xi - t1 - 15, ly, { ...o, al: "right", z: 13, soft: 1 });
    }
    write(money(KG), xo + 5, ly, { ...o, b: 1, z });
    if (!sm) {
      const t2 = g.measureText(money(KG)).width;
      g.font = "400 13px system-ui,sans-serif";
      if (xo + t2 + 15 + g.measureText(e2).width < W) write(e2, xo + t2 + 15, ly, { ...o, z: 13, soft: 1 });
    }
    if (tall) {
      const most = [...L, ["Pensjon og uføretrygd", G2]].sort((a, b) => b[1] - a[1]),
        said = (n) =>
          most
            .slice(0, n)
            .map((q) => q[0] + " " + sum1(q[1]))
            .join(", ") + unit1;
      g.font = "400 12px system-ui,sans-serif";
      write(g.measureText(said(2)).width <= co - 5 ? said(2) : g.measureText(said(1)).width <= co ? said(1) : "", xo + 5, y + bh + 16, {
        ...o,
        z: 12,
        soft: 1,
        w: co,
      });
    }
    const cmp = (a, q) => (late ? " (" + first.y + ": " + money(q) + ")" : "");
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
          [
            "Slik er det regnet",
            "SSBs snitt for hver alder i " + FOLK.tax.y + ", ganget med hvor mange de er. Skatten er holdt på nivået i " + FOLK.tax.y + ".",
          ],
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
          ...(G2 > 0 ? [["Pensjon og uføretrygd", money(G2) + cmp(G2, first.pen[k])]] : []),
          [nf(FOLK.s.length) + " tjenester", money(K)],
          ...now.rows
            .filter((x) => x.by[k] * x.v.one > 0)
            .sort((a, b) => b.by[k] * b.v.one - a.by[k] * a.v.one)
            .map((x) => [x.v.n, money(x.by[k] * x.v.one)]),
          [
            "Slik er pensjonen regnet",
            "SSBs snitt av ytelser fra folketrygden for hver alder i " +
              FOLK.pen.y +
              ", ganget med hvor mange de er. SSB sier ikke i tabellen hvilke ytelser som er med. Tjenestepensjon er ikke med.",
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
    write(ofK(now, i) + (d ? " (" + (d > 0 ? "+" : "−") + Math.abs(d) + ")" : ""), a.x, a.y - 5, { z: 12, soft: 1, halo: C.stage });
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
// Each layer keeps its place, with room for as many as in its fullest year, so that the line of the first year lies on its own hill.
function drawLand(f) {
  const { P, first, now } = f,
    { s: SV, lay, N } = FOLK,
    sm = W < 640,
    foot = H - 76,
    top = Math.max(sm ? 96 : 84, saidTo() + 26),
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
  write("Kroner i året for én person", 10, top - 10, { z: 12, soft: 1, halo: C.stage });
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
      g.font = "600 12px system-ui,sans-serif";
      const w = v.n.replace(" for voksne", "");
      if (g.measureText(w).width + 10 < o.x2 - o.x) write(w, o.x + 5, o.y, { b: 1, z: 12, halo: C.stage });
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
      p = (load / l0 - 1) * 100,
      L = [
        [sm ? ages.replace(" og eldre", "+") : n, { b: 1, z: 13 }],
        ...(sm ? [] : [[ages, { z: 12, soft: 1 }]]),
        [money(load), { z: 12, soft: 1 }],
        [
          now.y > first.y ? (Math.abs(p) > 1e-9 ? (p > 0 ? "+" : "−") + nf(Math.abs(p)) + " %" : "som i " + first.y) : "",
          { z: 12, soft: 1 },
        ],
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
          ["Mennesker", nf(now.layers[k]) + (now.y > first.y ? " (" + first.y + ": " + nf(first.layers[k]) + ")" : "")],
          ["Tjenestene koster", money(load) + (now.y > first.y ? " (" + first.y + ": " + money(l0) + ")" : "")],
          ...now.rows
            .filter((x) => x.by[k] * x.v.one > 0)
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
  if (JOURNEY) reiseDraw();
  mapBar();
  if (mode !== "stack") {
    $("lensc").hidden = true;
    LF = null;
    LM = 0;
    LN2 = null;
  }
  if (isX() || /^(draft|desk|easy|ana)$/.test(A.views[S.view][1])) {
    for (const p of pos.values()) {
      p.fx = p.tx = p.x;
      p.fy = p.ty = p.y;
      p.fa = p.a;
      p.fr = p.tr = p.r;
      p.ta = 0;
    }
    anim = jump || calm ? 1 : 0;
    if (A.sim)
      $("say").replaceChildren(
        el("b", {}, simName() + ", " + (mode === "goals" ? "hele veien " + simModel.START + "–" + simModel.END : A.yr(S.t))),
        words,
      );
    else if (!isX()) $("say").replaceChildren(); // the words of the picture one came from belong to that picture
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
  const count = vis.length === A.rows.length ? nf(vis.length) + " i alt" : nf(vis.length) + " i utvalget";
  // Where each dot is placed by one figure, the heading says which figure and which year, as the map's does (issue #1328)
  if (mode === "swarm" && A.id === "kommune") $("say").replaceChildren(el("b", {}, A.measure().name + ", " + A.yr(S.t)), count, ". ", words);
  else $("say").replaceChildren(el("b", {}, count), words);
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
        { t: nf(q.w) + (A.unit || ""), x: cx, y: top + Math.floor(i / cols) * ch + ch - 3, al: "center", z: 12, soft: 1 },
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
      said = (q) => nf(q.w) + (A.unit || ""),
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
    g.font = "600 13px system-ui,sans-serif";
    const nw = Math.max(70, ...gs.map((q) => g.measureText(asShown(said(q))).width));
    gs.forEach((q, i) => {
      const y = tp + i * bh,
        w = ((W - lw - 20 - nw) * q.w) / mx,
        v = [...q.v].sort((a, b) => lit(b) - lit(a) || weight(b) - weight(a)),
        lines = Math.max(1, Math.round((bh * 0.72) / Math.max(3, Math.sqrt((w * bh * 0.72) / v.length)))),
        per = Math.ceil(v.length / lines);
      if (A.weight) {
        let x = lw;
        v.forEach((r) => {
          const ww = (w * weight(r)) / q.w;
          put(r, x + ww / 2, y + bh * 0.44, clamp(ww / 2, 0.6, bh * 0.36));
          pos.get(r.id).bar = [ww, bh * 0.72];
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
        { t: q.k, x: lw - 10, y: y + bh * 0.55, al: "right", z: 13, w: lw - 20 },
        { t: said(q), x: lw + w + 10, y: y + bh * 0.55, al: "left", z: 13, b: 1 },
      );
    });
  } else if (mode === "map") {
    if (!A.measures) {
      KS.m = S.gm || A.geo[0];
      if (KS.m === "own") own();
    }
    mapSay();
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
      labels.push({ t: nf(v), x: x0 - 8, y: top + h - (v / mx) * h + 4, al: "right", z: 12, soft: 1 });
    labels.push(
      { t: "Mill. Sm³ oljeekvivalenter", x: x0, y: top + 4, z: 12, soft: 1 },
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
        if (r === sel || r.id === HOME) labels.push({ t: r.name + " " + A.fmt(v), x, y: y - rad - 7, al: "center", b: 1, z: 13 });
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
/* The heading over the map names what the colours show: a layer of the smallest areas takes the place of the figure, and on Min kommune so do the hazards */
function mapSay() {
  const x = GEO().measure(),
    kr = krOn(),
    none = x.id === "own" && !sel?.places && !vis.some((r) => r.places);
  $("say").replaceChildren(
    ...(kr
      ? [el("b", {}, (kr === "kpop" ? "" : "Andel som er ") + krName(kr)), "Tall fra " + SSBG[0] + "."]
      : hazOnly()
        ? [
            el("b", {}, [...S.layers].map((k, i) => (i ? asShown(ov(k)[1]).toLowerCase() : ov(k)[1])).join(", ")),
            "Tall fra " + [...new Set([...S.layers].map((k) => ov(k)[2][0]))].join(", ") + ".",
          ]
        : [
            el("b", {}, x.name + (x.id === "own" ? "" : ", " + GEO().yr(S.t))),
            none
              ? "Ingenting i utvalget hører til en bestemt kommune."
              : A.id === "losninger" && x.id === "own"
                ? "Fargen er hvor mange av løsningene i utvalget kommunen har oppgitt til KS."
                : x.note || "Tall fra " + x.src[0] + ".",
          ]),
  );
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
  t = asShown(t);
  y = Math.round(y * DPR) / DPR; // the letters stand on a whole point of the screen, or their level strokes are smoothed (issue #1289)
  g.font = (o.b ? "600 " : "400 ") + (o.z || 13) + "px system-ui,sans-serif";
  if (o.ki) sign(o.al === "right" ? x - g.measureText(t).width - 31 : x - 31, y - 14, 18);
  g.font = (o.b ? "600 " : "400 ") + (o.z || 13) + "px system-ui,sans-serif";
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
      if (SPR.size > 4000) SPR.clear();
      SPR.set(k, c);
    }
    return c;
  };
/* A sign is put down on whole points of the screen, so that nothing smooths it. What is left of the place, in quarters of a point, is drawn into the sign itself: it moves
   evenly and stays sharp. (x, y) is its middle, and f draws it around 0, 0. */
const stamp4 = (k, x, y, w, h, f) => {
  const a = (x - w / 2) * DPR,
    b = (y - h / 2) * DPR,
    i = Math.floor(a),
    j = Math.floor(b),
    u = Math.floor((a - i) * 4),
    v = Math.floor((b - j) * 4),
    c = sprite(k + "@" + DPR + "." + u + v, w + 1 / DPR, h + 1 / DPR, (q) => {
      q.translate(w / 2 + u / 4 / DPR, h / 2 + v / 4 / DPR);
      f(q);
    });
  g.drawImage(c, i / DPR, j / DPR, c.width / DPR, c.height / DPR);
};
const parSign = (x, y, h, col) => {
  h = Math.max(4, Math.round(h * 2) / 2);
  stamp4("p" + col + h, x, y, h * 0.8, h + 2, (q) => {
    q.font = "700 " + h * 1.02 + "px Arial,Helvetica,sans-serif";
    const m = q.measureText("§"),
      a = m.actualBoundingBoxAscent,
      z = h / (a + m.actualBoundingBoxDescent);
    q.scale(z, z);
    q.fillStyle = col;
    q.textAlign = "center";
    q.fillText("§", 0, a - h / z / 2);
  });
};
/* Flat gold with one clean edge. It turns by getting narrower, and is drawn that way, not squeezed */
const coinSign = (x, y, R, turn = 1) => {
  R = Math.max(1.6, Math.round(R * 2) / 2);
  const t = Math.max(1, Math.round(Math.abs(turn) * 8)) / 8,
    e = Math.max(1 / DPR, R * 0.12),
    w = R * 2 + 2;
  stamp4("c" + R + "/" + t, x, y, w, w, (q) => {
    const oval = (r, c) => {
      q.fillStyle = c;
      q.beginPath();
      q.ellipse(0, 0, Math.max(0.5, r * t), r, 0, 0, 7);
      q.fill();
    };
    oval(R, "#a96b00");
    if (R > 2.4) oval(R - e, "#ffc93c");
    else oval(R, "#f5b81f");
    if (R >= 7 && t > 0.6) {
      q.scale(t, 1);
      q.fillStyle = "#7a4e04";
      q.font = "700 " + Math.round(R) + "px Arial,Helvetica,sans-serif";
      q.textAlign = "center";
      q.fillText("kr", 0, R * 0.34);
    } else if (R >= 4 && t > 0.3) {
      q.fillStyle = "#a96b00";
      q.fillRect(-e / 2, -R * 0.45, e, R * 0.9);
    }
  });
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
}; /* EU rules up to a day: those a Norwegian rule refers to, by the year in their number, and those that wait, by the day they were adopted. */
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
  yearsW = (a, b) => (a === b ? String(a) : a + " til " + b),
  /* EU rules by the year they are from: n are named in a Norwegian rule, w are not. The last is looked at only from euFrom(), so w0 is the first year both are known,
     and both is how many are named from that year, so that the ring never sets ten years against three (issue #1612). */
  euAt = (a, b) => {
    const y0 = yearOf(a + 3),
      y1 = yearOf(b),
      w0 = Math.max(y0, euFrom()),
      named = (from) => Object.entries(DATA.euin).reduce((m, [y, k]) => m + (+y >= from && +y <= y1 ? k : 0), 0);
    return {
      y0,
      y1,
      w0,
      n: named(y0),
      both: named(w0),
      w: DATA.eu.reduce((m, e) => m + (e[2] != null && e[2] <= b && yearOf(e[2]) >= w0 ? 1 : 0), 0),
      Y: Array.from({ length: yearOf(S.to) - y0 + 1 }, (_, i) => y0 + i),
    };
  };
let drawnow = 0;
function draw(now) {
  raf = 0;
  if (JOURNEY) {
    reiseDraw();
    lkvDraw();
    if (IMPROVE) {
      benchDraw();
      galleryDraw();
      caseDraw();
      if (isBench() || isGallery() || isCase()) return;
    }
    if (isReise()) return lifeTick(now);
    if (isLkv()) return;
  } else if (isJourney()) return journeyWait();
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
        playing ? tick(now) : settle();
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
    glow = new Map(),
    undated = A.id === "tvillingen" && S.t < TODAY - 2; // guides and services are from today, and stand faint when the clock is in the past (issue #1612)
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
        r.still && !A.notime ? 0.75 : A.views[S.view][1] === "stack" || (longW() && p.cone ? fresh2(r) : lit(r)) ? 1 : p.cone ? (undated && bornOf(r) == null ? 0.2 : 0.62) : 0.38,
      dep = !p.cone ? 1 : p.z < -0.12 ? 0.09 : p.z < 0.12 ? 0.3 + (0.45 * (p.z + 0.12)) / 0.24 : 0.8 + 0.2 * p.z,
      key = r.color + "|" + (p.a * q * dep).toFixed(1);
    (by.get(key) || by.set(key, []).get(key)).push(p);
    if (!p.bar && !r.still && p.z > -0.2 && p.a > 0.6 && p.r > 0.8 && (p.cone ? fresh2(r) : timedLit(r)))
      (glow.get(r.color) || glow.set(r.color, []).get(r.color)).push(p);
  }
  for (const [c, L] of glow) {
    g.fillStyle = C[c];
    for (const [k, o] of [[1.7, 0.2]]) {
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
      const q = p.bar ? 0 : signOf(p.row);
      if (p.bar) edge(p, p.bar[0] > 3 ? -0.5 : 0);
      else if (q === 1) parSign(p.x, p.y, p.r * 3.5, C[c]);
      else if (q === 2) coinSign(p.x, p.y, p.r * 1.25);
      else {
        g.moveTo(p.x + p.r, p.y);
        g.arc(p.x, p.y, p.r, 0, 7);
      }
    }
    g.fill();
  }
  for (const r of checked.size ? vis : [])
    if (checked.has(r.id)) {
      const p = pos.get(r.id);
      if (p && p.a > 0.5) {
        g.strokeStyle = C.ink;
        g.lineWidth = 1.5;
        g.beginPath();
        edge(p, 2);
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
      g.font = (l.b ? "600 " : "400 ") + (l.z || 13) + "px system-ui,sans-serif";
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
    edge(p, 4);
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
/* The line round a row, d points outside it: a rectangle where the row is a part of a bar, else a circle */
const edge = (p, d) =>
  p.bar
    ? g.rect(p.x - p.bar[0] / 2 - d, p.y - p.bar[1] / 2 - d, Math.max(0.6, p.bar[0] + 2 * d), p.bar[1] + 2 * d)
    : g.arc(p.x, p.y, p.r + d, 0, 7);
const timedLit = (r) => !A.notime && !A.yearly && !A.only && A.views[S.view][1] !== "calendar" && A.views[S.view][1] !== "stack" && lit(r);
const wake = () => {
  if (!raf) raf = requestAnimationFrame(draw);
};
