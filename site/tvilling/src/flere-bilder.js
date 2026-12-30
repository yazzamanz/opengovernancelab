/* ---- More ways to see the same choice. Each needs a certain kind of data, and stands in the menu of the surfaces that have it. A picture that has its own years
   (the people ahead, the state's money, all paid work) brings them to the timeline, and gives the surface its own back afterwards. ---- */
const years2 = (a, b) => Array.from({ length: b - a + 1 }, (_, i) => String(a + i)),
  // The years of each: 25 from the first year of the projection, which is this year until the figures have come; the work from its first year; and the money, put in when it is read.
  folkY = () => (FOLK && !FOLK.wait ? FOLK.y : yearOf(TODAY)),
  CLOCK = {
    get folk() {
      return years2(folkY(), folkY() + 24);
    },
    get work() {
      return years2(+SIX.hours.from, folkY() + 24);
    },
    // The journey: as far ahead as Statistics Norway has every age, and it starts today
    get life() {
      return years2(folkY(), RP ? RP.y + RP.m.length - 1 : folkY() + 24);
    },
    money: [],
  },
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
      Z = {
        folk: [folkY(), folkY() + 20],
        work: [folkY() - 10, folkY()],
        life: [L[0], Math.min(+L[0] + 30, +L.at(-1))],
        money: [CLOCK.money.at(-1) - 11, CLOCK.money.at(-1) - 1],
      }[c];
    S.from = d2(Z[0]);
    S.to = d2(Z[1]);
    S.t = c === "life" ? S.from : S.to;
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
/* The figures have come, and begin with another year than this one */
function newClock() {
  const c = A?.clk;
  if (!c || c === "money" || A.yearly.at(-1) === CLOCK[c].at(-1)) return;
  A.clk = "old";
  setClock(c);
}
/* What the pictures of people and services rest on, in words where they stand. In SIM Norge the surface itself says it. */
const sayMark = (what, how) => el("span", { class: "saym" }, kib(what), how ? el("small", { class: "kiw how" }, how) : null),
  HOW = "KI har valgt regnemåten: hver alder bruker det samme som i hele landet i dag, og én koster det samme som i snitt i hele landet.",
  /* For one kommune the sum is a national model, never the kommune's accounts, and some of the services are not the kommune's (issue #1320) */
  ROUGH = ", regnet ut fra tall for hele landet",
  notAcc = (code) => (isKom(code) ? ["Dette er ikke kommunens regnskap. " + notOwnSay() + " "] : []),
  /* On a phone the words above the picture are hidden (stil-flater.css), so the picture says it itself */
  roughSm = (kom, x, y) => {
    if (!kom || W >= 1101) return;
    write("Regnet ut fra tall for hele landet.", x, y, { z: 12, b: 1, halo: C.stage });
    write("Ikke kommunens regnskap.", x, y + 15, { z: 12, b: 1, halo: C.stage });
  },
  WHO = { stat: "staten", fylkeskommune: "fylket" },
  snWho = (v) => sn(v) + (WHO[v.who] ? " (" + WHO[v.who] + ")" : ""),
  folkMark = () => (A.sim ? "" : sayMark("KI har valgt regnemåten. Tallene er SSBs.", HOW));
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
    $("say").replaceChildren(FOLK.say);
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
    g.roundRect(x, y, w, h, Math.max(0, Math.min(r, w / 2, h / 2)));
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
    ["Hvor mange", nf(q.n) + " " + q.v.many],
    ["Én koster i året", krn(q.v.one)],
    ["Til sammen", money(q.n * q.v.one)],
    ...(q.v.who ? [["Gis av", { kommune: "kommunen", fylkeskommune: "fylkeskommunen", stat: "staten" }[q.v.who]]] : []),
    ...LAGS.map((l, k) => [l[0], nf(q.by[k])]),
  ],
  src: q.v.links,
});
/* How many, times what one costs, is what it costs together */
function drawCalc() {
  if (folkWait()) return;
  const { first, now, name, code } = folkNow(),
    L = folkRows(now),
    F = folkRows(first),
    kom = isKom(code),
    was = !A.notime || first.y !== now.y, // on Min kommune the year stands still, and a dashed line would compare it with itself (issue #1327)
    sm = W < 640,
    x = sm ? [10, W * 0.52, W * 0.8] : [190, W * 0.52, W * 0.74],
    top = (sm ? 94 : 104) + (kom ? (W < 1101 ? 40 : 30) : 0), // the words on what the model is take room
    rh = (H - top - 12) / L.length,
    bh = Math.min(26, rh * (sm ? 0.34 : 0.52)),
    wa = x[1] - x[0] - (sm ? 60 : 110),
    wb = x[2] - x[1] - 24,
    wc = W - x[2] - (sm ? 44 : 80),
    [unit1, sum1] = sums(add(L, (q) => q.n * q.v.one)),
    dear = Math.max(...FOLK.s.map((v) => v.one)),
    mk = Math.max(...L.map((q) => q.n * q.v.one), ...F.map((q) => q.n * q.v.one));
  $("say").replaceChildren(
    el("b", {}, name + ", " + now.y + ": " + (kom ? "om lag " : "") + money(add(L, (q) => q.n * q.v.one)) + (kom ? ROUGH : "")),
    ...notAcc(code),
    "Hvor mange, ganger hva én koster. " + (was ? "Stiplet er " + first.y + ". " : "") + "Fargen er alder.",
    folkMark(),
  );
  roughSm(kom, x[0], top - 48);
  [
    ["Hvor mange", x[0]],
    ["× én koster", x[1]],
    ["=" + unit1 + " kr", x[2]],
  ].forEach(([w, a]) => write(w, a, top - 12, { b: 1, z: 13, halo: C.stage }));
  L.forEach((q, i) => {
    const f = F.find((o) => o.v === q.v),
      y = top + i * rh + (sm ? 17 : (rh - bh) / 2),
      grow = Math.max(q.n, f.n) * 1.06,
      full = wa * Math.min(1, (0.62 * q.n) / f.n),
      w0 = wa * 0.62;
    const lab = kom ? snWho(q.v) : sn(q.v),
      soft = kom && !!WHO[q.v.who];
    if (sm) write(lab, x[0], y - 5, { b: !soft, soft, z: 12, halo: C.stage });
    else write(lab, x[0] - 12, y + bh * 0.68, { b: !soft, soft, z: soft ? 12 : 13, al: "right", halo: C.stage });
    let a = x[0];
    const W1 = toward("cw" + q.v.id, full);
    q.by.forEach((n, k) => {
      const w = (W1 * n) / q.n;
      tile2(a, y, Math.max(0, w - 1), bh, C[LAGS[k][4]], 0.9, 3);
      a += w;
    });
    if (was) dash(() => g.roundRect(x[0] - 1.5, y - 2.5, w0 + 3, bh + 5, 4));
    write(
      q.n >= 1e6 ? nf(q.n / 1e6, 1) + " mill." : nf(q.n >= 1e4 ? Math.round(q.n / 100) * 100 : q.n),
      Math.max(a, x[0] + w0) + 9,
      y + bh * 0.68,
      { z: 13, soft: 1, halo: C.stage },
    );
    const wo = Math.max(4, wb * Math.sqrt(q.v.one / dear));
    tile2(x[1], y, wo, bh, C.mute, 0.55, 3);
    write(krn(q.v.one), x[1] + (sm ? 4 : 8), y + bh * 0.68, { b: 1, z: sm ? 12 : 13, halo: rgba(C.stage, 0.6) });
    const v = q.n * q.v.one,
      vc = toward("cv" + q.v.id, (wc * v) / mk);
    tile2(x[2], y, vc, bh, C.accent, 0.85, 3);
    if (was) dash(() => g.roundRect(x[2] - 1.5, y - 2.5, (wc * f.n * f.v.one) / mk + 3, bh + 5, 4));
    write(sum1(v), Math.max(x[2] + vc, x[2] + (wc * f.n * f.v.one) / mk) + 9, y + bh * 0.7, {
      b: 1,
      z: 14,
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
        name: q.v.n + ": " + nf(q.n) + " " + q.v.many + ", " + money(v),
        lag: factOf(q, now, name),
      },
    ]);
  });
}
/* What one person of working age stands for, layer by layer */
function drawCross() {
  if (folkWait()) return;
  const { first, now, P, name, code } = folkNow(),
    kom = isKom(code),
    L = [...folkRows(now)].sort(
      (a, b) => LAGS.findIndex((_, k) => a.by[k] === Math.max(...a.by)) - LAGS.findIndex((_, k) => b.by[k] === Math.max(...b.by)),
    ),
    sum = (p, f = folkRows(p)) => add(f, (q) => q.n * q.v.one) / p.layers[2],
    mx = Math.max(...P.map((p) => sum(p))),
    sm = W < 640,
    x0 = sm ? (kom ? 158 : 128) : Math.max(210, W * 0.24), // a service that is not the kommune's has its payer after the name
    w = Math.min(W - x0 - (sm ? 14 : 190), 760),
    foot = H - 66,
    top = (sm ? 86 : 92) + (kom && W < 1101 ? 36 : 0),
    k = (foot - top) / mx,
    tot = toward("cx", sum(now)),
    scale = tot / sum(now);
  let y = foot;
  roughSm(kom, sm ? 10 : x0, top - 28);
  $("say").replaceChildren(
    el("b", {}, name + ", " + now.y + ": " + (kom ? "om lag " : "") + krn(sum(now)) + " for hver person mellom 20 og 66 år" + (kom ? ROUGH : "")),
    ...notAcc(code),
    "Høyden er hva tjenesten koster delt på dem i arbeidsfør alder. Fargen er alderen til dem som bruker den.",
    folkMark(),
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
      write(kom ? snWho(q.v) : sn(q.v), x0 - 12, y + h / 2 + 4.5, { al: "right", b: !(kom && WHO[q.v.who]), soft: kom && !!WHO[q.v.who], z: sm ? 12 : 13, halo: C.stage });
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
  write(first.y + ": " + krn(sum(first)), x0 + w + 8, y0 - 8, { al: "right", b: 1, z: 13, halo: C.stage });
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
    el("b", {}, "Fra behov til lov, " + name + ", " + now.y),
    "Folk etter alder, tjenestene de trenger, lovene bak og departementet med ansvaret. Bredden er kroner.",
    sayMark(
      "KI har koblet tjenestene til lovene og valgt regnemåten. Tallene er SSBs, og lovene er Lovdatas.",
      "KI har koblet lovene til tjenestene og valgt regnemåten.",
    ),
  );
  [["Hvem trenger det", X[0]], ["Tjenesten", X[1]], ["Loven", X[2]], ...(wide ? [["Departementet", X[3]]] : [])].forEach(([w, x], i) =>
    write(w, x + (i === 0 && !sm ? bw : 0), top - 14, { b: 1, z: 13, al: i === 0 && !sm ? "right" : "left", halo: C.stage }),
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
        x5 = ((g.font = "600 " + (sm ? 12 : 13) + "px system-ui,sans-serif"), X[1] + bw + 13 + g.measureText(sn(o.q.v)).width),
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
      g.font = "600 13px system-ui,sans-serif";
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
    const w = lines2(depName(d), W - X[3] - 30, "600 13px system-ui,sans-serif").slice(0, 3);
    w.forEach((t, j) => write(t, X[3] + 21, y + 5 + (j - (w.length - 1) / 2) * 17, { b: 1, z: 13, halo: C.stage }));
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
      n = nf(now.layers[k] < 1e4 ? now.layers[k] : Math.round(now.layers[k] / 100) * 100),
      d = (now.layers[k] / first.layers[k] - 1) * 100,
      dw = (d > 0 ? "+" : d < 0 ? "−" : "") + nf(Math.abs(d)) + " %";
    if (sm) write(t, X[0] + bw + 5, o.y + Math.max(12, o.h / 2), { b: 1, z: 12, halo: C.stage });
    else {
      write(t, X[0] - 10, o.y + o.h / 2 - 2, { al: "right", b: 1, z: 13, halo: C.stage });
      write(n + (d ? " (" + dw + ")" : ""), X[0] - 10, o.y + o.h / 2 + 14, {
        al: "right",
        z: 12,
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
        name: t + ", " + l[1] + ": " + nf(now.layers[k]) + " mennesker, " + money(age[k]),
        lag: {
          k: "folk",
          name: t,
          sub: l[1] + ". " + name + ", " + now.y,
          facts: [
            ["Mennesker", nf(now.layers[k])],
            ["Siden " + first.y, dw],
            ["Tjenestene koster", money(age[k])],
          ],
          src: [["SSB, tabell 14746", "https://www.ssb.no/statbank/table/14746"]],
        },
      },
    ]);
  });
  sy.forEach((o) => {
    tile2(X[1], o.y, bw, Math.max(2, o.h), C.svc, 1, 3);
    write(sn(o.q.v), X[1] + bw + 7, o.y + o.h / 2 + (sm || o.h < 24 ? 4 : -2), { b: 1, z: sm ? 12 : 13, halo: C.stage });
    if (!sm && o.h >= 24) write(money(o.q.n * o.q.v.one), X[1] + bw + 7, o.y + o.h / 2 + 14, { z: 12, soft: 1, halo: C.stage });
    hitsX.push([
      X[1] - 4,
      o.y - 3,
      sm ? 110 : 180,
      Math.max(16, o.h + 6),
      {
        id: "f" + o.q.v.id,
        ghost: 1,
        name: o.q.v.n + ": " + nf(o.q.n) + " " + o.q.v.many + ", " + money(o.q.n * o.q.v.one),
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
      z: sm ? 12 : 13,
      halo: C.stage,
      w: (wide ? X[3] - 40 : W) - X[2] - 20,
    });
    if (!sm)
      write(nf(r.size) + " bygger på den" + (n ? ", endret " + n + (n === 1 ? " dag" : " dager") + " siste år" : ""), X[2] + 14, y + 17, {
        z: 12,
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
/* All paid work as far back as SSB has it, and on for as long as the projection if each age uses the services as today. For the whole country. */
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
  const P = A.sim ? simFolk() : pathOf(""),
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
    out = T.per.rest.map((_, i) => ({ y: +T.from + i, ...Object.fromEntries(WK2.map(([k]) => [k, T.per[k][i]])) }));
  P.filter((p) => p.y > +T.to && p.y <= +CLOCK.work.at(-1)).forEach((p) =>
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
    T = SIX.hours,
    last = +T.to, // the last year SSB has measured
    perYear = (add(Object.values(T.hours)) / add(Object.values(T.fte))) * 1000, // hours in one work year, SSB's own two figures
    ya = Math.max(+T.from, yearOf(S.from)),
    yb = Math.max(ya + 1, yearOf(S.to)),
    L = LL.filter((o) => o.y >= ya && o.y <= yb),
    fr = clamp((last + 0.5 - ya) / (yb - ya), 0.001, 0.998),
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
    short = (o) => (o.have ? ((sum(o) - o.have) * 52 * o.pop) / perYear : 0),
    mis = short(nw); // below a millionth is what is left of the reckoning itself
  $("say").replaceChildren(
    el(
      "b",
      {},
      y > last
        ? mis > 1e-6
          ? (mis < 1000 ? "Under 1 000" : nf(Math.round(mis / 1000) * 1000)) + " årsverk mangler i " + y
          : "Hendene rekker i " + y
        : "Alt betalt arbeid i Norge, " + y,
    ),
    "Timer i uken for hver innbygger. Målt av SSB til " + last + ". Etter det: alle bruker tjenestene som i dag, og vi jobber like mye.",
    sayMark(
      "KI har valgt regnemåten for årene etter " + last + ". Tallene fram til " + last + " er SSBs.",
      "KI har valgt regnemåten etter " + last + ".",
    ),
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
  const xm = X(last + 0.5);
  g.fillStyle = C.ink;
  g.fillRect(xm, top - 20, 1.5, foot - top + 20);
  write("målt", xm - 8, top - 10, { al: "right", z: 13, soft: 1, halo: C.stage });
  if (xm + 60 < W) write("regnet", xm + 10, top - 10, { z: 13, soft: 1, halo: C.stage });
  for (let v = ya; v <= yb; v++)
    if ((v - ya) % (yb - ya > 40 ? 20 : yb - ya > 12 ? 5 : 2) === 0)
      write(String(v), X(v), H - 16, { al: sm && v === ya ? "left" : sm && v === yb ? "right" : "center", z: 13, soft: 1 });
  let acc = 0;
  WK2.forEach(([k, n]) => {
    const v = nw[k],
      mid = Y(acc + v / 2);
    acc += v;
    if (Math.abs(Y(0) - Y(v)) > 13) {
      if (sm) write(n, x0 + 6, mid + 4, { b: 1, z: 12, halo: rgba(C.stage, 0.7) });
      else write(n + " " + nf(v, 1), x1 + 12, mid + 4, { b: 1, z: 13, halo: C.stage });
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
            ["I " + LL[0].y, nf(LL[0][k], 1)],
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
/* The least cuts in emissions since 1990 that the climate act asks for, §§ 3, 4 and 5 (lov/2017-06-16-60). The act sets a goal for these years only. The straight line between them is AI's choice, and the page says so. */
const GOALS = [
    [2030, 55],
    [2035, 70],
    [2050, 90],
  ],
  goalAt = (y, p) => {
    let [y0, v0] = [p[0].y, p[0].cutEm];
    for (const [y1, v1] of GOALS) {
      if (y <= y1) return v0 + ((v1 - v0) * (y - y0)) / (y1 - y0);
      [y0, v0] = [y1, v1];
    }
    return v0;
  };
/* The problems ahead: how large with today's course, and what the choices take away. {0} is the first year of the reckoning. */
const ILL = [
  ["For få hender i omsorgen", "% av alt arbeid", (a) => Math.max(0, a.short), 0.05, 1],
  ["Staten bruker for mye", "% av økonomien", (a) => Math.max(0, a.gap), 0.05, 1],
  ["Vi kjøper mer enn vi selger", "mrd. kr", (a) => Math.max(0, a.buy - a.sell), 1, 0],
  ["Utslippene er for høye", "prosentpoeng over linjen mot klimalovens mål", (a, p) => Math.max(0, goalAt(a.y, p) - a.cutEm), 1, 0],
  ["For lite kraft", "TWh for lite i et vanlig år", (a) => Math.max(0, -a.bal), 0.5, 0],
  ["Dårligere råd", "tusen kr mindre enn i {0}", (a, p) => Math.max(0, p[0].room - a.room), 1, 0],
  ["Skader fra vær", "mrd. kr mer enn i {0}", (a, p) => Math.max(0, a.dmg - p[0].dmg), 0.3, 1],
  ["Mindre mat fra egne gårder", "prosentpoeng under {0}", (a, p) => Math.max(0, p[0].food - a.food), 0.5, 0],
];
function drawIlls() {
  const { path, base } = simRun(),
    y0 = base[0].y,
    end = base.length - 1,
    yi = clamp(+A.yr(S.t) - y0, 0, end),
    L = ILL.map(([n, w, f, least, d]) => {
      const u = w.replace("{0}", y0),
        a = base.map((o) => f(o, base)),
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
  $("say").replaceChildren(
    el("b", {}, "Hva som kan gå galt, og når"),
    "Rødt er problemet med valgene dine. Grønt er det valgene løser.",
    sayMark(
      "KI har valgt hva som er et problem, og trukket linjen mellom målene for utslipp.",
      "Klimaloven §§ 3–5 har mål for " +
        GOALS.map((o) => o[0])
          .join(", ")
          .replace(/, (\d+)$/, " og $1") +
        ". Linjen mellom dem har KI trukket.",
    ),
  );
  L.forEach((o, i) => {
    const x = 10 + (i % cols) * cw,
      y = top + Math.floor(i / cols) * ch,
      w = cw - 12,
      h = ch - 10,
      X = (j) => x + 16 + (j / end) * (w - 32),
      f = y + h - (sm ? 22 : 34),
      t = y + (sm ? 34 : 56),
      Y = (v) => f - (v / o.mx) * (f - t),
      area = (l, c, a) => {
        g.beginPath();
        g.moveTo(X(0), f);
        l.forEach((v, j) => g.lineTo(X(j), Y(v)));
        g.lineTo(X(end), f);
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
    const pill = o.from === null ? ["Løst", C.guide] : o.from <= yi ? ["Nå", C.dep] : ["Fra " + (y0 + o.from), C.form];
    write(o.n, x + 16, y + (sm ? 20 : 26), { b: 1, z: sm ? 13 : 14, halo: C.panel, w: w - 110 });
    g.font = "600 12px system-ui,sans-serif";
    const pw = g.measureText(pill[0]).width + 20;
    g.fillStyle = rgba(pill[1], 0.2);
    g.beginPath();
    g.roundRect(x + w - pw - 12, y + (sm ? 6 : 11), pw, 22, 11);
    g.fill();
    write(pill[0], x + w - 12 - pw / 2, y + (sm ? 21 : 26.5), { al: "center", b: 1, z: 12, halo: "transparent" });
    area(o.a, C.guide, 0.6);
    g.globalAlpha = 1;
    area(o.b, C.dep, 0.95);
    g.fillStyle = C.line;
    g.fillRect(X(0), f, w - 32, 1);
    const nx = X(toward("il", yi));
    g.fillStyle = C.ink;
    g.fillRect(nx - 1, t - 6, 2.5, f - t + 8);
    const now = o.b[yi],
      e = o.b[end],
      e0 = o.a[end],
      less = e0 > o.least ? Math.round((1 - e / e0) * 100) : 0;
    if (!sm) {
      write(y0 + yi + ": " + (now > 1e-9 ? nf(now, o.d) + " " + o.u : "ikke et problem"), x + 16, y + h - 12, {
        z: 12,
        soft: 1,
        halo: C.panel,
        w: w * 0.62,
      });
      if (less)
        write((less > 0 ? "▼ " : "▲ ") + Math.abs(less) + " % i " + (y0 + end), x + w - 14, y + h - 12, {
          al: "right",
          z: 12,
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
      { id: "i" + i, ghost: 1, name: o.n + " i " + (y0 + yi) + ": " + nf(now, o.d) + " " + o.u + ". Dagens kurs: " + nf(o.a[yi], o.d) },
    ]);
  });
}
/* A river of what has happened: how much each kind or department changed, month by month. For the state's money: every year in the data. */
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
      R = (A.only ? found : vis).filter((r) => r.hits.length && !r.side);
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
    if (i % step === 0) write(w, X(i), H - 14, { al: i ? "center" : "left", z: 12, soft: 1 });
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
    write(t + ": " + nf(add(L, (r) => r.a[k] || 0)), x, y0 - 10, { b: 1, z: 14, halo: C.stage });
    [...L]
      .sort((a, b) => (b.a[k] || 0) - (a.a[k] || 0))
      .forEach((r, i) => {
        const y = toward("mb" + r.id, y0 + i * rh),
          h = Math.min(26, rh * 0.72),
          w = toward("mw" + r.id, ((r.a[k] || 0) / mx) * (cw - lw - 60)),
          p = before(r, k);
        write(r.name, x + lw - 10, y + h * 0.7, { al: "right", z: sm ? 12 : 13, b: sel === r, w: lw - 12, halo: C.stage });
        tile2(x + lw, y, Math.max(2, w), h, C[c], hot?.id === r.id || sel === r ? 1 : 0.82, 5);
        if (p != null) {
          g.fillStyle = C.ink;
          g.fillRect(x + lw + (p / mx) * (cw - lw - 60) - 1, y - 1, 2, h + 2);
        }
        write(nf(r.a[k] || 0, (r.a[k] || 0) < 20 ? 1 : 0), x + lw + Math.max(w, ((p || 0) / mx) * (cw - lw - 60)) + 8, y + h * 0.7, {
          b: 1,
          z: 13,
          halo: C.stage,
        });
        hitsX.push([x, y, cw, rh, r]);
      });
  });
}
/* «Arbeidet» needs SSB's hours and årsverk for one year to turn hours into work years (issue #1316). Without them it is not offered. */
const hasWork = () => {
  const T = SIX && SIX.hours;
  return !!(T && T.per && T.hours && T.fte && Object.keys(T.hours).length && Object.keys(T.fte).length && add(Object.values(T.fte)) > 0);
};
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
    all = ["weave", "rooms", "land", "calc", "cross"],
    work = hasWork() ? ["work"] : [];
  V.calendar = ["Kalender", "calendar", "Hvert tegn er en rad som er endret. Det står på måneden for den siste endringen."];
  V.who = ["Hvem gjør hva", "who", ""];
  V.groups = ["Grupper", "groups", "Hver prikk er en rad i tabellen."];
  V.bars = ["Fordeling", "bars", "Hvor mange det er i hver gruppe."];
  V.bubbles = ["Størrelse", "bubbles", "Størrelsen på sirklene er hvor stort hvert departement er."];
  add2("tvillingen", ["stream", "stack", "calendar"], [...all, ...work]);
  add2("lover", ["calendar"], ["weave"]);
  add2("lovendringer", ["tree"]);
  add2("stortinget", ["bars"]);
  add2("lovlab", ["groups", "tree"]);
  add2("skjemaer", ["groups"]);
  add2("departement", ["groups"], [...all, ...work]);
  add2("kommune", ["tree"]);
  add2("lover", ["stream", "stack", "tree"]);
  add2("lovendringer", ["stream"]);
  add2("feil", ["tree"]);
  add2("tjenester", ["stream", "tree"], all);
  add2("skjemaer", ["tree"]);
  add2("kommune", [], ["weave", "calc", "cross"]);
  add2("simnorge", [], ["weave", "calc", "cross"]);
  // The journey goes on every surface that has rows of the graph. SIM Norge has levers and goals, and no rows to travel between.
  for (const u of hasJourney() ? U : [])
    if (u.id !== "simnorge" && u.id !== "borgerreisen") u.views.push(...RSTYLE.map(([k, w]) => [w, "reise", "", "life", k]));
  const sim = surf("simnorge");
  sim.views.splice(1, 0, ["Problemene", "ills", ""]);
  if (work.length) sim.views.push(["Arbeidet", "work", "", "work"]);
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
