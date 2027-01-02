/* ---- Analyser on the other work surfaces, the figures. They use the axes and the marks of analyse-figur.js. ---- */
const FNONE = (w) => frame(w, 60, "Ingen tall", tx(0, 30, "Ingen rader i dette utvalget har tallene som trengs.", { class: "nn" })),
  FMAX = 20,
  /* A scale by tens with a place of its own for zero, or the plain one */
  fScale = (V, a, b, o = {}) => {
    if (!o.log) return scaleOf(V, a, b, o);
    const P = V.filter((v) => v > 0),
      z = V.some((v) => v === 0),
      R = Array.from({ length: 14 }, (_, i) => i - 3).flatMap((p) => [1, 2, 5].map((k) => +(k * 10 ** p).toPrecision(3))),
      lo = R.filter((t) => t <= Math.min(...P)).pop(),
      hi = R.find((t) => t >= Math.max(...P)),
      a2 = z ? a + Math.sign(b - a) * 26 : a,
      f = (v) => (v <= 0 ? a : a2 + (Math.log10(v / lo) / (Math.log10(hi / lo) || 1)) * (b - a2)),
      wide = Math.log10(hi / lo) > 2.4 || Math.abs(b - a) < 320;
    return Object.assign(f, { lo, hi, zero: z, ticks: [...(z ? [0] : []), ...R.filter((t) => t >= lo && t <= hi && (!wide || /^0?\.?0*1/.test(String(t))))] });
  },
  /* The many groups at the end are one, and it says how many they are */
  fTop = (n) => {
    if (n.G.length <= FMAX + 1) return n.G;
    const T = n.G.slice(0, FMAX),
      R = n.G.slice(FMAX),
      R2 = R.flatMap((g2) => g2.R);
    if (n.ym.how === "med" || n.cat.many) return T; // a row can be in several of the groups, so they do not add up
    const o = { k: "", name: "Andre (" + R.length + ")", R: R2, n: R2.length, v: add(R.map((g2) => g2.v)), m: null, rest: 1 };
    if (n.by) o.p = new Map([...R[0].p.keys()].map((l) => [l, add(R.map((g2) => g2.p.get(l)))]));
    return [...T, o];
  },
  fParts = (n, g2) => (n.by ? [...g2.p].filter((p) => p[1]).map(([l, v]) => [asShown(l) || "Andre", v, l ? n.hue.col.get(l) : "mute"]) : [["", g2.v, g2.rest ? "mute" : "law"]]),
  fTip = (n, g2) =>
    tipOn(
      el("b", {}, g2.old ? "Før " + g2.old : g2.name),
      row2(n.ym.how === "med" ? "Den midterste" : n.ym.name, fv(g2.v, n.ym)),
      n.ym.how === "med" ? [g2.n > 3 ? row2("Midterste halvdel", fv(g2.m.q1, n.ym) + " til " + fv(g2.m.q3, n.ym)) : null, row2("Antall", nf(g2.n))] : n.sum ? row2("Av alt", nf((g2.v / n.sum) * 100, 1) + " %") : null,
      n.by ? fParts(n, g2).map(([l, v]) => row2(l, fv(v, n.ym))) : null,
    ),
  /* The group the pressed row is in, and the part of it when the group is divided. The rest is paler. */
  fOn = (n, g2) => !!n.pick && g2.R.includes(n.pick),
  fPale = (n, g2, l) => (!n.pick ? "" : fOn(n, g2) && (!n.by || l === undefined || l === (asShown(n.hue.col.has(n.by.val(n.pick)) ? n.by.val(n.pick) : "") || "Andre")) ? " pk" : " pale"),
  /* The colour of one row, its shape as a dot, and the word its mark is known by when a part is shown alone */
  fTone = (n, r) => {
    const v = n.pb ? n.pb.val(r) : null,
      l = n.pb && n.dots.col.has(v) ? v : "";
    return { c: l ? n.dots.col.get(l) : "mute", s: n.dots?.sh?.get(l) || "o", h: n.pb ? asShown(l) || "Andre" : null };
  },
  /* One dot. The chosen one keeps its colour and has a dark edge, for its own colour would say something else. */
  fDot = (n, r, x, y, k, hot, o = {}) => {
    const t = fTone(n, r);
    return n.pb
      ? sv("path", { d: shapeD(t.s, x, y, k), class: "pt tn" + (n.dots.ord ? " or" : "") + (hot ? " hot2" : ""), "data-h": t.h, style: "fill:" + cv(t.c) + (o.click ? ";cursor:pointer" : ""), ...o.at })
      : sv("circle", { cx: x, cy: y, r: k, class: "pt" + (hot ? " hot" : ""), style: (o.click ? "cursor:pointer;" : "") + (hot ? "fill:" + cv("svc") : ""), ...o.at });
  },
  fToneW = (n, r) => (n.pb ? row2(n.pb.name, asShown(n.pb.val(r)) || "Ikke oppgitt") : null),
  fOpen = (r) => ({ style: "cursor:pointer", onclick: () => choose(r) });
const fNamed = (r, x, y, w) => {
  const t = cutW(rowN(r), Math.min(230, w * 0.5)),
    right = x + 14 + textW(t, 13) < w;
  return [ringAt(x, y, 6), halo(right ? x + 14 : x - 14, y + 4, t, { class: "nh", "text-anchor": right ? "start" : "end" })];
};
const FDRAW = {
  /* Groups against each other, the largest first */
  stolpef(n, w, h, share) {
    const y = n.ym,
      G = fTop(n).filter((g2) => g2.n),
      med = y.how === "med";
    if (!G.length) return FNONE(w);
    const L = Math.min(w * 0.4, Math.max(...G.map((g2) => textW(g2.name))) + 14),
      rh = clamp((h - 50) / G.length, 20, 44),
      H2 = 26 + rh * G.length + 24,
      V = share ? [0, 100] : G.flatMap((g2) => [g2.v, ...(med && g2.n > 3 ? [g2.m.q1, g2.m.q3] : [])]),
      x = scaleOf(V, L, w - (share ? 14 : 70), { zero: 1, n: w < 480 ? 3 : 6, tight: share, whole: y.how === "n" });
    return frame(
      w,
      H2,
      fTitle(n) + ". Stolpediagram.",
      xAxis(x, 24, H2 - 24, y, w),
      tx(0, 13, cutW((share ? "Andel av hver gruppe (%)" : fU(y)) + " →", w - 10), { class: "an" }),
      G.map((g2, i) => {
        const m = 26 + rh * (i + 0.5),
          b = Math.min(22, rh - 7);
        let at = 0;
        const P = fParts(n, g2).map(([l, v, c]) => {
          const k = share ? (v / (g2.v || 1)) * 100 : v,
            x0 = x(at),
            x1 = x((at += k));
          return [l, x0, x1, c, fPale(n, g2, l)];
        });
        return sv(
          "g",
          fTip(n, g2),
          sv("rect", { x: 0, y: m - rh / 2, width: w, height: rh, class: "hit" }),
          tx(L - 8, m + 4, cutW(g2.name, L - 12), { class: fOn(n, g2) ? "nh" : "nn", "text-anchor": "end" }),
          P.map(([l, x0, x1, c, k], j) => {
            const h2 = n.by ? { "data-h": l } : {};
            const e = j === P.length - 1 ? x1 : x1 - Math.min(2, Math.abs(x1 - x0) / 2);
            return j === P.length - 1 ? sv("path", { ...h2, class: "br" + k, style: "fill:" + cv(c), d: barH(x0, e, m - b / 2, b) }) : sv("rect", { ...h2, class: "bp" + k, style: "fill:" + cv(c), x: x0, y: m - b / 2, width: Math.max(0.5, e - x0), height: b });
          }),
          med && g2.n > 3 ? whiskH(m, x(g2.m.q1), x(g2.m.q3)) : null,
          med && fOn(n, g2) ? [sv("circle", { cx: clamp(x(y.val(n.pick)), L, w - 8), cy: m, r: 5, class: "ed", style: "fill:" + cv("svc") }), ringAt(clamp(x(y.val(n.pick)), L, w - 8), m, 5)] : null,
          share ? null : tx(Math.max(x(g2.v), x(0), med && g2.n > 3 ? x(g2.m.q3) : 0) + 7, m + 4, fv(g2.v, { ...y, unit: "" }), { class: "nh" }),
        );
      }),
      sv("line", { x1: x(0), x2: x(0), y1: 24, y2: H2 - 24, class: "ax0" }),
    );
  },
  delt: (n, w, h) => (n.x === "cat" ? FDRAW.stolpef(n, w, h, 1) : FDRAW.soyler(n, w, h, 1)),
  /* Years and months, from left to right */
  soyler(n, w, h, share) {
    const y = n.ym,
      G = n.G,
      med = y.how === "med";
    if (!G.length) return FNONE(w);
    const s = scaleOf(share ? [0, 100] : G.map((g2) => g2.v ?? 0), h - 30, 28, { zero: 1, tight: share, whole: y.how === "n" }),
      L = padL(s, y),
      bw = (w - L - 8) / G.length,
      b = Math.min(46, bw * 0.74),
      top = G.reduce((a, g2) => (g2.v > a.v ? g2 : a), G[0]),
      nm = (g2) => (n.x === "maned" && bw < 62 ? g2.name.slice(0, 3) : g2.name),
      gap = Math.ceil((Math.max(...G.map((g2) => textW(nm(g2)))) + 6) / bw);
    return frame(
      w,
      h,
      fTitle(n) + ". Søylediagram.",
      yAxis(s, L, w - 8, y),
      tx(0, 13, cutW("↑ " + (share ? "Andel (%)" : fU(y)), w - 10), { class: "an" }),
      G.map((g2, i) => {
        const cx = L + bw * (i + 0.5);
        let at = 0;
        const P = g2.v
          ? fParts(n, g2).map(([l, v, c]) => {
              const y0 = s(at);
              return [y0, s((at += share ? (v / g2.v) * 100 : v)), c, fPale(n, g2, l), n.by ? { "data-h": l } : {}];
            })
          : [];
        return sv(
          "g",
          fTip(n, g2),
          sv("rect", { x: cx - bw / 2, y: 20, width: bw, height: h - 50, class: "hit" }),
          P.map(([y0, y1, c, k, h2], j) =>
            j === P.length - 1
              ? sv("path", { ...h2, class: "br" + k, style: "fill:" + cv(c), d: barD(cx - b / 2, Math.min(y0, y1), b, Math.max(0.5, Math.abs(y0 - y1)), y1 <= y0, Math.min(4, b / 3)) })
              : sv("rect", { ...h2, class: "bp" + k, style: "fill:" + cv(c), x: cx - b / 2, y: y1 + Math.min(2, (y0 - y1) / 2), width: b, height: Math.max(0.5, y0 - y1 - Math.min(2, (y0 - y1) / 2)) }),
          ),
          !share && (G.length <= 14 || g2 === top || fOn(n, g2)) && g2.v ? halo(cx, s(g2.v) - 6, fv(g2.v, { ...y, unit: "" }), { class: "nh", "text-anchor": "middle" }) : null,
          (G.length - 1 - i) % gap === 0 ? tx(cx, h - 12, nm(g2), { class: "tk", "text-anchor": "middle" }) : null,
        );
      }),
    );
  },
  /* The same as a line; the group of old years is left out, because it is many years in one */
  linjef(n, w, h) {
    const y = n.ym,
      G = n.G.filter((g2) => !g2.old && (g2.n || y.how !== "med"));
    if (!G.length) return FNONE(w);
    const s = scaleOf(G.flatMap((g2) => [g2.v ?? 0, ...(g2.m && g2.n > 3 ? [g2.m.q1, g2.m.q3] : [])]), h - 30, 28, { zero: 1, whole: y.how === "n" }),
      L = padL(s, y),
      x = (i) => L + 14 + (i / Math.max(1, G.length - 1)) * (w - L - 34),
      gap = Math.ceil(56 / ((w - L - 34) / Math.max(1, G.length - 1)));
    return frame(
      w,
      h,
      fTitle(n) + ". Linjediagram.",
      yAxis(s, L, w - 8, y),
      tx(0, 13, cutW("↑ " + fU(y), w - 10), { class: "an" }),
      y.how === "med" ? sv("path", { class: "bd", style: "fill:" + cv("law"), d: wayD([...G.map((g2, i) => [x(i), s(g2.m.q3)]), ...G.map((g2, i) => [x(i), s(g2.m.q1)]).reverse()]) + "Z" }) : null,
      sv("path", { class: "ln", d: wayD(G.map((g2, i) => [x(i), s(g2.v ?? 0)])), style: "stroke:" + cv("law") }),
      G.map((g2, i) => [
        sv("circle", { cx: x(i), cy: s(g2.v ?? 0), r: G.length > 30 ? 2.5 : 4, class: "ed", style: "fill:" + cv(fOn(n, g2) ? "svc" : "law") }),
        fOn(n, g2) ? ringAt(x(i), s(g2.v ?? 0), 4) : null,
        (G.length - 1 - i) % gap === 0 ? tx(x(i), h - 12, n.x === "maned" ? g2.name.slice(0, 3) : g2.name, { class: "tk", "text-anchor": "middle" }) : null,
        sv("rect", { x: x(i) - (w - L) / G.length / 2, y: 20, width: (w - L) / G.length, height: h - 40, class: "hit", ...fTip(n, g2) }),
      ]),
    );
  },
  /* Few parts of a whole */
  kakef(n, w, h) {
    const G = n.G,
      C2 = [...FHUE, "mute"],
      R = Math.min(h / 2 - 34, w / 2 - 120, 170) > 60 ? Math.min(h / 2 - 34, w / 2 - 120, 170) : Math.min(w / 2 - 20, 110),
      side = w / 2 - R > 115,
      H2 = side ? h : R * 2 + 40 + G.length * 20,
      cx = w / 2,
      cy = side ? h / 2 : R + 14;
    let a = -Math.PI / 2;
    const P = G.map((g2, i) => {
        const t = (g2.v / n.sum) * Math.PI * 2,
          q = { g2, a, b: a + t, c: C2[i], t: g2.name + ": " + fv(g2.v, n.ym) + " (" + nf((g2.v / n.sum) * 100, (g2.v / n.sum) * 100 < 1 ? 1 : 0) + " %)" };
        a += t;
        return q;
      }),
      at = (r, z) => [cx + r * Math.cos(z), cy + r * Math.sin(z)],
      lab = (right) =>
        apart(
          P.filter((q) => Math.cos((q.a + q.b) / 2) >= 0 === right).map((q) => ({ q, y: at(R + 14, (q.a + q.b) / 2)[1] })),
          34,
          16,
          h - 22,
        ).map(({ q, y }) => {
          const x = cx + (right ? 1 : -1) * (R + 26),
            m = (q.a + q.b) / 2,
            e = at(R + 3, m),
            an = right ? "start" : "end",
            room = w / 2 - R - 30;
          return [
            sv("path", { class: "wh", style: "stroke-width:1;opacity:.5", d: wayD([e, [x - (right ? 5 : -5), y - 4]]) }),
            tx(x, y, cutW(q.g2.name, room), { class: "nh", "text-anchor": an }),
            tx(x, y + 15, cutW(q.t.slice(q.g2.name.length + 2), room), { class: "nn", "text-anchor": an }),
          ];
        });
    return frame(
      w,
      H2,
      fTitle(n) + ". Kakediagram. " + P.map((q) => q.t).join(". ") + ".",
      P.map((q) => {
        const [x0, y0] = at(R, q.a),
          [x1, y1] = at(R, q.b),
          k = fPale(n, q.g2),
          m = (q.a + q.b) / 2,
          out2 = k === " pk" ? { transform: "translate(" + 8 * Math.cos(m) + " " + 8 * Math.sin(m) + ")" } : {}; // the part is drawn out of the cake
        return q.b - q.a > Math.PI * 1.999
          ? sv("circle", { cx, cy, r: R, class: "sl", style: "fill:" + cv(q.c), ...fTip(n, q.g2) })
          : sv("path", { class: "sl" + k, ...out2, style: "fill:" + cv(q.c), d: `M${cx} ${cy}L${x0} ${y0}A${R} ${R} 0 ${q.b - q.a > Math.PI ? 1 : 0} 1 ${x1} ${y1}Z`, ...fTip(n, q.g2) });
      }),
      side ? [lab(true), lab(false)] : P.map((q, i) => [sv("circle", { cx: 6, cy: R * 2 + 42 + i * 20, r: 5, style: "fill:" + cv(q.c) }), tx(18, R * 2 + 46 + i * 20, cutW(q.t, w - 20), { class: "nn" })]),
    );
  },
  /* Two ways to divide, against each other. The number stands in the box, and the strength of the colour follows it. */
  rute(n, w) {
    if (!n.G.length) return FNONE(w);
    const G = fTop(n),
      P = [...n.PL, ...(G.some((g2) => g2.p.get("")) ? [""] : [])],
      L = Math.min(w * 0.36, Math.max(...G.map((g2) => textW(g2.name))) + 12),
      cw = (w - L) / P.length,
      rh = 27,
      mx = Math.max(1, ...G.flatMap((g2) => P.map((l) => g2.p.get(l)))),
      two = (t) => {
        // a heading of two lines when one has not the room
        if (textW(t) <= cw - 8) return [t];
        const W2 = t.split(" ");
        let a = W2.shift();
        while (W2.length && textW(a + " " + W2[0]) <= cw - 8) a += " " + W2.shift();
        return [cutW(a, cw - 8), ...(W2.length ? [cutW(W2.join(" "), cw - 8)] : [])];
      };
    return frame(
      w,
      40 + rh * G.length,
      fTitle(n) + ". Rutenett.",
      P.map((l, j) => two(asShown(l) || "Andre").map((t, i, T) => tx(L + cw * (j + 0.5), 30 - (T.length - 1 - i) * 14, t, { class: "an", "text-anchor": "middle" }))),
      G.map((g2, i) => [
        tx(L - 8, 40 + rh * i + 17, cutW(g2.name, L - 12), { class: fOn(n, g2) ? "nh" : "nn", "text-anchor": "end" }),
        P.map((l, j) => {
          const v = g2.p.get(l),
            s = v ? 0.1 + 0.55 * Math.sqrt(v / mx) : 0;
          return sv(
            "g",
            tipOn(el("b", {}, g2.name), row2(asShown(l) || "Andre", fv(v, n.ym)), n.sum ? row2("Av alt", nf((v / n.sum) * 100, 1) + " %") : null),
            sv("rect", { class: fPale(n, g2, asShown(l) || "Andre") === " pk" ? "pk bx" : null, x: L + cw * j + 1, y: 40 + rh * i + 1, width: Math.max(1, cw - 2), height: rh - 2, rx: 4, style: "fill:color-mix(in srgb," + cv("law") + " " + Math.round(s * 100) + "%,var(--stage))" }),
            tx(L + cw * (j + 0.5), 40 + rh * i + 18, v ? fv(v, { ...n.ym, unit: "" }) : "–", { class: v ? "nh" : "nn", "text-anchor": "middle" }),
          );
        }),
      ]),
    );
  },
  /* Each row as a dot, in its group */
  prikkf(n, w, h) {
    const y = n.ym,
      G = [...n.G]
        .sort((a, b) => (n.cat.ord ? 0 : b.v - a.v))
        .slice(0, FMAX),
      V = G.flatMap((g2) => g2.R.map(y.val));
    if (!V.length) return FNONE(w);
    n.lg = steep(V);
    const L = Math.min(w * 0.38, Math.max(60, ...G.map((g2) => textW(g2.name))) + 14),
      rh = clamp((h - 56) / G.length, 26, 74),
      H2 = 26 + rh * G.length + 24,
      x = fScale(V, L + 8, w - 14, { log: n.lg, n: w < 480 ? 3 : 6 }),
      jit = (i) => (((i * 7919) % 97) / 97 - 0.5) * (rh - 14),
      hot = new Set(n.hi);
    n.zero = x.zero;
    return frame(
      w,
      H2,
      fTitle(n) + ". Hver prikk er en rad i tabellen.",
      xAxis(x, 24, H2 - 24, y, w),
      tx(0, 13, cutW(fU(y) + " →", w - 10), { class: "an" }),
      G.map((g2, i) => {
        const m = 26 + rh * (i + 0.5);
        return [
          tx(L - 8, m + 4, cutW(g2.name, L - 12), { class: "nn", "text-anchor": "end" }),
          sv("line", { x1: L, x2: w - 14, y1: m + rh / 2, y2: m + rh / 2, class: "gr" }),
          g2.R.map((r, j) => [r, j]).sort((a, b) => hot.has(a[0]) - hot.has(b[0])).map(([r, j]) => fDot(n, r, x(y.val(r)), m + jit(j + 1), hot.has(r) ? 6 : 4, hot.has(r), { click: 1, at: { onclick: () => choose(r), ...tipOn(el("b", {}, rowN(r)), row2(y.name, fv(y.val(r), y)), fToneW(n, r)) } })),
          sv("line", { x1: x(g2.v), x2: x(g2.v), y1: m - rh / 2 + 4, y2: m + rh / 2 - 4, class: "mdl" }),
          fOn(n, g2) ? fNamed(n.pick, x(y.val(n.pick)), m + jit(g2.R.indexOf(n.pick) + 1), w) : null,
        ];
      }),
    );
  },
  /* Two numbers against each other */
  punktf(n, w, h) {
    const { ym: Y, xm: X, has } = n;
    if (!has.length) return FNONE(w);
    const vy = has.map(Y.val),
      vx = has.map(X.val),
      ly = steep(vy),
      lx = steep(vx),
      y = fScale(vy, h - 44, 26, { log: ly }),
      L = padL(y, Y),
      x = fScale(vx, L + 6, w - 16, { log: lx, n: w < 480 ? 4 : 6 }),
      hot = new Set(n.hi),
      B2 = has.map((r, i) => [vx[i], vy[i]]).filter((p) => !(lx && p[0] <= 0) && !(ly && p[1] <= 0)).map((p) => [lx ? Math.log10(p[0]) : p[0], ly ? Math.log10(p[1]) : p[1]]),
      f = B2.length >= 8 ? lineFit(B2) : null,
      far = f
        ? has
            .map((r, i) => [ly && vy[i] <= 0 ? 0 : lx && vx[i] <= 0 ? 0 : Math.abs((ly ? Math.log10(vy[i]) : vy[i]) - f.at(lx ? Math.log10(vx[i]) : vx[i])), r])
            .sort((a, b) => b[0] - a[0])
            .slice(0, 6)
            .map((p) => p[1])
        : [],
      top = (V) => has.map((r, i) => [V[i], r]).sort((a, b) => b[0] - a[0]).slice(0, 3).map((p) => p[1]),
      took = [],
      zs = n.sz ? has.map((r) => Math.max(0, n.sz.val(r) || 0)) : [],
      zm = Math.max(...zs, 0) || 1,
      r0 = has.length > 1500 ? 3 : has.length > 300 ? 4 : 5.5,
      R3 = new Map(has.map((r, i) => [r, n.sz ? 3 + Math.sqrt(zs[i] / zm) * (has.length > 300 ? 12 : 19) : r0])),
      rr = r0,
      at = has.map((r, i) => [x(vx[i]), y(vy[i]), r]),
      P2 = new Map(at.map((p) => [p[2], p]));
    n.lg = ly || lx;
    n.zero = y.zero || x.zero;
    n.line = !!f;
    let fit2 = null;
    if (f) {
      const a = Math.min(...B2.map((p) => p[0])),
        b = Math.max(...B2.map((p) => p[0])),
        U2 = (v) => (ly ? 10 ** v : v),
        cy = (v) => clamp(y(U2(v)), 26, h - 44),
        Q = Array.from({ length: 33 }, (_, i) => a + ((b - a) * i) / 32),
        px = (v) => x(lx ? 10 ** v : v);
      fit2 = [
        sv("path", { class: "bn", d: wayD([...Q.map((v) => [px(v), cy(f.at(v) + f.line(v))]), ...[...Q].reverse().map((v) => [px(v), cy(f.at(v) - f.line(v))])]) + "Z" }),
        sv("path", { class: "fl", d: wayD(Q.map((v) => [px(v), y(U2(f.at(v)))]).filter((p) => p[1] >= 26 && p[1] <= h - 44)) }),
      ];
    }
    const near3 = (e) => {
      const b = e.currentTarget.getBoundingClientRect(),
        mx = ((e.clientX - b.left) * w) / b.width,
        my = ((e.clientY - b.top) * h) / b.height;
      let best = null,
        d0 = 26;
      for (const p of at) {
        const d = Math.hypot(p[0] - mx, p[1] - my);
        if (d < d0) [best, d0] = [p[2], d];
      }
      return best;
    };
    return frame(
      w,
      h,
      fTitle(n) + ". Punktdiagram med ett punkt for hver rad i tabellen.",
      yAxis(y, L, w - 16, Y),
      xAxis(x, 26, h - 44, X, w),
      tx(0, 13, cutW("↑ " + fU(Y), w - 10), { class: "an" }),
      tx(w - 16, h - 6, cutW(fU(X) + " →", w - 30), { class: "an", "text-anchor": "end" }),
      fit2,
      // The large ones first, so that none of the small ones lies hidden
      [...at].sort((p, q) => hot.has(p[2]) - hot.has(q[2]) || R3.get(q[2]) - R3.get(p[2])).map(([a, b, r]) => fDot(n, r, a, b, n.sz ? R3.get(r) : hot.has(r) ? 7 : rr, hot.has(r))),
      n.pick ? ringAt(P2.get(n.pick)[0], P2.get(n.pick)[1], n.sz ? R3.get(n.pick) : 7, [L, h - 44]) : null,
      [...new Set([...n.hi, ...(has.length <= 20 ? has : []), ...top(vy), ...top(vx), ...far])].map((r) => {
        const p = P2.get(r),
          nm = cutW(rowN(r), w < 480 ? 130 : 210),
          tw = textW(nm, 12),
          off = r === n.pick ? Math.max(16, R3.get(r) + 7) : R3.get(r) + 5,
          right = p[0] + Math.max(14, off) + tw < w,
          bx = right ? p[0] + off : p[0] - off - tw,
          by = p[1] + 4;
        if (bx < 0 || took.some((q) => Math.abs(q[1] - by) < 14 && bx < q[0] + q[2] && q[0] < bx + tw)) return null;
        took.push([bx, by, tw]);
        return halo(bx, by, nm, { class: hot.has(r) ? "nh" : "nn" });
      }),
      sv("rect", {
        x: 0,
        y: 0,
        width: w,
        height: h - 30,
        class: "hit",
        onpointermove: (e) => {
          const r = near3(e);
          e.currentTarget.style.cursor = r ? "pointer" : "";
          r ? tipAt(e, el("b", {}, rowN(r)), row2(Y.name, fv(Y.val(r), Y)), row2(X.name, fv(X.val(r), X)), n.sz ? row2(n.sz.name, fv(n.sz.val(r), n.sz)) : null, fToneW(n, r)) : tipAt(e);
        },
        onpointerleave: (e) => tipAt(e),
        onclick: (e) => {
          const r = near3(e);
          if (r) choose(r);
        },
      }),
    );
  },
  /* One by one: the highest, and where some are below zero, the lowest too */
  rangf(n, w) {
    const y = n.ym,
      S2 = [...n.has].sort((a, b) => y.val(b) - y.val(a)),
      neg = S2.length && y.val(S2.at(-1)) < 0,
      few = S2.length <= FMAX + 5,
      T0 = few ? S2 : neg ? [...S2.slice(0, 10), null, ...S2.slice(-10)] : S2.slice(0, FMAX),
      at = S2.indexOf(n.pick), // the pressed one is there too, with its place, when it is not among those that are shown
      T = at < 0 || T0.includes(n.pick) ? T0 : neg ? [...T0.slice(0, 11), n.pick, null, ...T0.slice(11)] : [...T0, null, n.pick],
      V = T.filter(Boolean).map(y.val),
      hot = new Set(n.hi),
      rh = 24;
    if (!V.length) return FNONE(w);
    const no = (r) => 1 + S2.findIndex((z) => y.val(z) === y.val(r)),
      L = Math.min(w * 0.46, Math.max(...T.filter(Boolean).map((r) => textW(no(r) + ". " + rowN(r), 13))) + 12),
      /* The line under the bars: where it is too wide from the bars to the edge, as at 375 px, it starts at the left and takes two lines (issue #1556) */
      more = ["De " + FMAX + " høyeste av " + nf(S2.length) + ".", "Alle er i tabellen under."],
      wide = textW(more.join(" "), 13) > w - L - 4,
      H2 = 28 + rh * T.length + 24 + (few || neg ? 0 : wide ? 38 : 20),
      x = scaleOf(V, L + (neg ? 46 : 0), w - 66, { zero: 1, n: w < 480 ? 3 : 6 });
    return frame(
      w,
      H2,
      fTitle(n) + ". Stolper i rekkefølge.",
      xAxis(x, 24, 28 + rh * T.length, y, w),
      tx(0, 13, cutW(fU(y) + " →", w - 10), { class: "an" }),
      T.map((r, i) => {
        const m = 28 + rh * (i + 0.5);
        if (!r) return tx(L - 8, m + 4, "…", { class: "nn", "text-anchor": "end" });
        const v = y.val(r),
          on = hot.has(r);
        return sv(
          "g",
          { ...fOpen(r), ...tipOn(el("b", {}, rowN(r)), row2(y.name, fv(v, y)), row2("Plass", no(r) + " av " + nf(S2.length)), fToneW(n, r), y.how === "sum" && n.sum > 0 && !neg ? row2("Av alt", nf((v / n.sum) * 100, 1) + " %") : null) },
          sv("rect", { x: 0, y: m - rh / 2, width: w, height: rh, class: "hit" }),
          tx(L - 8, m + 4, cutW(no(r) + ". " + rowN(r), L - 10), { class: on ? "nh" : "nn", "text-anchor": "end" }),
          sv("path", { class: "br" + (hot.size && !on ? " pale" : "") + (r === n.pick ? " pk" : ""), "data-h": fTone(n, r).h, style: n.pb ? "fill:" + cv(fTone(n, r).c) : on ? "fill:" + cv("svc") : null, d: barH(x(0), x(v), m - 7, 14) }),
          tx(v < 0 ? x(v) - 6 : x(v) + 7, m + 4, fv(v, { ...y, unit: "" }), { class: on ? "nh" : "nn", "text-anchor": v < 0 ? "end" : "start" }),
        );
      }),
      sv("line", { x1: x(0), x2: x(0), y1: 24, y2: 28 + rh * T.length, class: "ax0" }),
      few || neg ? null : wide ? more.map((t, i) => tx(0, H2 - 24 + i * 18, t, { class: "nn" })) : tx(L, H2 - 6, more.join(" "), { class: "nn" }),
    );
  },
  /* How many have a high, a common and a low number */
  spredt(n, w, h) {
    const y = n.ym,
      V0 = n.has.map(y.val);
    if (!V0.length) return FNONE(w);
    const lg2 = steep(V0),
      V = lg2 ? V0.filter((v) => v > 0) : V0,
      zero = V0.length - V.length,
      D = binsOf(lg2 ? V.map(Math.log10) : V, w < 480 ? 12 : 20),
      inD = n.pb ? D.map(() => new Map()) : null,
      s = scaleOf([0, ...D.map((d) => d.n)], h - 48, 40, { zero: 1, whole: 1 }),
      L = padL(s),
      [lo, hi] = [D[0].a, D.at(-1).b],
      X2 = (v) => L + ((v - lo) / (hi - lo)) * (w - L - 14),
      back = (v) => (lg2 ? 10 ** v : v),
      T = lg2 ? Array.from({ length: 14 }, (_, i) => i - 3).filter((p) => p >= lo - 1e-9 && p <= hi + 1e-9) : ticksOf(lo, hi, w < 480 ? 4 : 8),
      rd = (v) => fv(+back(v).toPrecision(2), y),
      m = midOf(V0).q2,
      mark2 = !lg2 || m > 0 ? X2(lg2 ? Math.log10(m) : m) : null,
      t = "Den midterste: " + fv(m, y),
      r = mark2 != null && mark2 + textW(t, 13) + 10 < w,
      pv = n.pick && (!lg2 || y.val(n.pick) > 0) ? X2(lg2 ? Math.log10(y.val(n.pick)) : y.val(n.pick)) : null,
      pt2 = pv == null ? "" : cutW(rowN(n.pick), w * 0.45) + ": " + fv(y.val(n.pick), y),
      pr = pv != null && pv + textW(pt2, 13) + 10 < w;
    n.lg = lg2;
    n.zero = false;
    // With a colour each column is divided, in the order of the colours
    if (inD)
      for (const r of n.has) {
        const v = y.val(r);
        if (lg2 && v <= 0) continue;
        const i = clamp(D.findLastIndex((d) => d.a <= (lg2 ? Math.log10(v) : v) + 1e-9), 0, D.length - 1),
          t = fTone(n, r);
        inD[i].set(t.h, [(inD[i].get(t.h)?.[0] || 0) + 1, t.c]);
      }
    const cut = (i, a, b) => {
      let at = 0;
      return [...n.dots.L.map(asShown), "Andre"].filter((l) => inD[i].has(l)).map((l) => {
        const [k, c] = inD[i].get(l),
          y0 = s(at),
          y1 = s((at += k));
        return sv("rect", { class: "bp", "data-h": l, style: "fill:" + cv(c), x: a, y: y1, width: Math.max(1, b - a), height: Math.max(0.5, y0 - y1 - (y0 - y1 > 4 ? 1 : 0)) });
      });
    };
    return frame(
      w,
      h,
      fTitle(n) + ". Fordeling.",
      yAxis(s, L, w - 14),
      tx(0, 13, "↑ Antall" + (zero ? ". " + nf(zero) + " har null og er ikke med her" : ""), { class: "an" }),
      tx(w - 14, h - 6, cutW(fU(y) + " →", w - 30), { class: "an", "text-anchor": "end" }),
      T.map((p) => tx(X2(p), h - 28, axN(+back(p).toPrecision(6), y), { class: "tk", "text-anchor": "middle" })),
      D.map((d, i) => {
        const a = X2(d.a) + 1,
          b = X2(d.b) - 1;
        return sv("g", tipOn(el("b", {}, rd(d.a) + " til " + rd(d.b)), row2("Antall", nf(d.n)), inD ? [...inD[i]].map(([l, [k]]) => row2(l, nf(k))) : null), sv("rect", { x: a, y: 40, width: Math.max(1, b - a), height: h - 88, class: "hit" }), inD ? cut(i, a, b) : d.n ? sv("path", { class: "br", d: barD(a, s(d.n), Math.max(1, b - a), s(0) - s(d.n), true, 3) }) : null);
      }),
      mark2 == null ? null : [sv("line", { x1: mark2, x2: mark2, y1: 24, y2: s(0), class: "mk", style: "stroke:" + cv("ink") }), halo(r ? mark2 + 5 : mark2 - 5, 30, t, { class: "nh", "text-anchor": r ? "start" : "end" })],
      pv == null ? null : [sv("line", { x1: pv, x2: pv, y1: 40, y2: s(0), class: "mk pk", style: "stroke:" + cv("svc") }), halo(pr ? pv + 5 : pv - 5, 46, pt2, { class: "nh", "text-anchor": pr ? "start" : "end" })],
    );
  },
};
