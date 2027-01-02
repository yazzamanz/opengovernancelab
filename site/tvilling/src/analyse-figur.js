/* ---- Analyser, the figures. Each takes what is on the axes and the room it has, and gives back an SVG. Colours come from the page's own names for them, so that light and dark follow. ---- */
const cv = (k) => "var(--" + k + ")",
  textW = (() => {
    const c = document.createElement("canvas").getContext("2d");
    return (t, px = 12) => {
      c.font = px + "px system-ui,sans-serif";
      return c.measureText(t).width;
    };
  })(),
  cutW = (t, w) => {
    if (textW(t) <= w) return t;
    let k = t.length;
    while (k > 3 && textW(t.slice(0, k) + "…") > w) k--;
    return t.slice(0, k).trimEnd() + "…";
  },
  tx = (x, y, t, o = {}) => sv("text", { x, y, ...o }, t),
  frame = (w, h, name, ...k) => sv("svg", { class: "anv", width: w, height: h, viewBox: "0 0 " + w + " " + h, role: "img", "aria-label": name }, ...k),
  axN = (v, x) => (x?.unit === "år" ? String(v) : nf(v, v % 1 ? 1 : 0)),
  labN = (v, x) => (x.unit === "år" ? String(v) : nf(v, x.dec));
/* 100, 200, 500 and on: the round numbers of a scale by tens */
const ROUND10 = [2, 3, 4, 5, 6, 7].flatMap((p) => [1, 2, 5].map((k) => k * 10 ** p));
/* A scale from numbers to places. Round ends, so that the first and the last mark are where the axis ends. */
function scaleOf(V, a, b, o = {}) {
  let lo = Math.min(...V),
    hi = Math.max(...V);
  if (o.log) {
    const L = ROUND10;
    lo = L.filter((t) => t <= lo).pop() ?? lo;
    hi = L.find((t) => t >= hi) ?? hi;
    const f = (v) => a + ((Math.log10(v) - Math.log10(lo)) / (Math.log10(hi / lo) || 1)) * (b - a);
    return Object.assign(f, { lo, hi, ticks: L.filter((t) => t >= lo && t <= hi && (Math.abs(b - a) > 420 || /^1/.test(t))) });
  }
  if (o.zero) {
    lo = Math.min(0, lo);
    hi = Math.max(0, hi);
  }
  if (lo === hi) hi = lo + 1;
  const T = ticksOf(lo, hi, o.n || 5),
    s = T.length > 1 ? T[1] - T[0] : hi - lo;
  lo = o.tight ? lo : Math.floor(lo / s + 1e-9) * s;
  hi = o.tight ? hi : Math.ceil(hi / s - 1e-9) * s;
  const f = (v) => a + ((v - lo) / (hi - lo)) * (b - a);
  return Object.assign(f, { lo, hi, ticks: ticksOf(lo, hi, o.n || 5).filter((t) => t >= lo - 1e-9 && t <= hi + 1e-9 && (!o.whole || t % 1 === 0)) });
}
const unitW = (x) => (x.unit && x.unit !== "år" ? " (" + x.unit + ")" : ""),
  /* The vertical axis: its name lies over it, so that nobody has to turn their head */
  yAxis = (y, x0, x1, X) => [
    y.ticks.map((t) => [
      sv("line", { x1: x0, x2: x1, y1: y(t), y2: y(t), class: t === 0 ? "ax0" : "gr" }),
      tx(x0 - 8, y(t) + 4, axN(t, X), { class: "tk", "text-anchor": "end" }),
    ]),
  ],
  padL = (y, X) => Math.max(...y.ticks.map((t) => textW(axN(t, X)))) + 16,
  /* The numbers that have room beside each other */
  anaRoomy = (T, at, X) => {
    let end = -1e4;
    return T.filter((t) => {
      const w = textW(axN(t, X)) / 2 + 5,
        ok = at(t) - w > end;
      if (ok) end = at(t) + w;
      return ok;
    });
  },
  /* With the figure's width a number at either end is moved in so that it stays inside, as «10 000 000» at the right end at 375 px (issue #1556) */
  xAxis = (x, y0, y1, X, w) => {
    // where the number stands; which numbers have room is judged there, so a number moved in does not run into the one beside it
    const at = (t) => (w ? ((half) => clamp(x(t), half, w - half))(textW(axN(t, X)) / 2 + 2) : x(t));
    return [
      x.ticks.map((t) => sv("line", { x1: x(t), x2: x(t), y1: y0, y2: y1, class: "gr" })),
      anaRoomy(x.ticks, at, X).map((t) => tx(at(t), y1 + 18, axN(t, X), { class: "tk", "text-anchor": "middle" })),
    ];
  },
  /* The one that is pressed, in the table or in the figure: a ring that swells once, and thin lines to the axes where there are two */
  ringAt = (x, y, r, foot) => [
    foot ? sv("path", { class: "gd", d: "M" + foot[0] + " " + y + "H" + (x - r - 4) + "M" + x + " " + (y + r + 4) + "V" + foot[1] }) : null,
    sv("circle", { class: "pk", cx: x, cy: y, r: r + 4 }),
  ],
  /* Text that must be read over points */
  halo = (x, y, t, o = {}) => tx(x, y, t, { ...o, class: "ha " + (o.class || "") }),
  /* The words by the mark the pointer is at, or the finger */
  tipAt = (e, ...k) => {
    const t = ANA.tip,
      f = t?.parentElement;
    if (!f) return;
    if (!k.length) return void (t.hidden = true);
    const b = f.getBoundingClientRect();
    t.replaceChildren(...k.flat().filter(Boolean));
    t.hidden = false;
    t.style.left = clamp(e.clientX - b.left + 14, 0, b.width - t.offsetWidth - 4) + "px";
    t.style.top = clamp(e.clientY - b.top - t.offsetHeight - 10, 0, b.height) + "px";
  },
  tipOn = (...k) => ({ onpointermove: (e) => tipAt(e, ...k), onpointerleave: (e) => tipAt(e) }),
  row2 = (w, v) => el("span", {}, w + ": ", el("b", {}, v)),
  wayD = (P) => P.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1)).join(""),
  /* A bar with round corners at the end where the number is, and none at the foot */
  barD = (x, y, w, h, up, r = 4) => {
    r = Math.min(r, w / 2, h);
    return up
      ? `M${x} ${y + h}V${y + r}Q${x} ${y} ${x + r} ${y}H${x + w - r}Q${x + w} ${y} ${x + w} ${y + r}V${y + h}Z`
      : `M${x} ${y}V${y + h - r}Q${x} ${y + h} ${x + r} ${y + h}H${x + w - r}Q${x + w} ${y + h} ${x + w} ${y + h - r}V${y}Z`;
  },
  barH = (x0, x1, y, h, r = 4) => {
    const s = Math.sign(x1 - x0) || 1;
    r = Math.min(r, Math.abs(x1 - x0), h / 2);
    return `M${x0} ${y}H${x1 - s * r}Q${x1} ${y} ${x1} ${y + r}V${y + h - r}Q${x1} ${y + h} ${x1 - s * r} ${y + h}H${x0}Z`;
  },
  whiskV = (x, a, b) => sv("path", { class: "wh", d: `M${x - 5} ${a}H${x + 5}M${x} ${a}V${b}M${x - 5} ${b}H${x + 5}` }),
  whiskH = (y, a, b) => sv("path", { class: "wh", d: `M${a} ${y - 4}V${y + 4}M${a} ${y}H${b}M${b} ${y - 4}V${y + 4}` }),
  /* Names at the end of lines, moved apart when they would lie over each other */
  apart = (L, gap = 15, lo = 0, hi = 1e4) => {
    L.sort((a, b) => a.y - b.y);
    for (let i = 1; i < L.length; i++) if (L[i].y - L[i - 1].y < gap) L[i].y = L[i - 1].y + gap;
    const over = L.length ? L.at(-1).y - hi : 0;
    if (over > 0) for (let i = L.length - 1; i >= 0; i--) L[i].y = Math.min(L[i].y, hi - (L.length - 1 - i) * gap);
    if (L.length && L[0].y < lo) L[0].y = lo;
    return L;
  };
const ANADRAW = {
  /* Two figures against each other. The scales hold for every year, so that only the points move when the time runs. */
  punkt(n, w, h) {
    const { X, Y } = n,
      over = (x) => n.all.flatMap((r) => x.years.map((y) => aval(r, x, y))).filter((v) => v != null && !(x.log && v <= 0)),
      moves = !S.xy && X.years.length > 1,
      of = (x, y, all) => (all ? over(x) : n.all.map((r) => aval(r, x, y)).filter((v) => v != null && !(x.log && v <= 0))),
      // One or two kommuner far from all others would press the rest together. They stand at the edge, with their number.
      near4 = (V) => {
        const S3 = sortN(V),
          q1 = qtl(S3, 0.25),
          q3 = qtl(S3, 0.75),
          d = (q3 - q1) * 5,
          In = S3.filter((v) => v >= q1 - d && v <= q3 + d);
        return d && In.length > S3.length * 0.97 ? In : S3;
      },
      y = scaleOf(Y.log ? of(Y, n.y, 1) : near4(of(Y, n.y, 1)), h - 44, 26, { log: Y.log, zero: Y.zero }),
      L = padL(y, Y),
      x = scaleOf(X.log ? of(X, n.xy, moves) : near4(of(X, n.xy, moves)), L, w - 16, { log: X.log, zero: X.zero, n: w < 480 ? 4 : 6 }),
      size = (r) => clamp(Math.sqrt(r.people) / (w < 480 ? 34 : 26), 3.4, w < 480 ? 13 : 18),
      set = new Set(n.G),
      hot = new Set(n.hi),
      R = [...n.all].sort((a, b) => hot.has(a) - hot.has(b) || b.people - a.people),
      dots = new Map(
        R.map((r) => [
          r,
          n.pb && (set.has(r) || hot.has(r))
            ? fDot(n, r, 0, 0, size(r), hot.has(r))
            : sv("circle", {
                r: size(r),
                class: "pt" + (hot.has(r) ? " hot" : set.has(r) ? "" : " dim"),
                style: hot.has(r) ? "fill:" + cv(anaColOf(n, r)) : null,
              }),
        ]),
      ),
      fit2 = sv("g"),
      names = sv("g"),
      step = (m) => {
        const far4 = $("far4"),
          at = new Map(),
          first = step.y === undefined || step.y === m.y;
        for (const [r, c] of dots) {
          const a = aval(r, X, m.xy),
            b = aval(r, Y, m.y),
            ok = a != null && b != null && !(X.log && a <= 0) && !(Y.log && b <= 0);
          c.style.display = ok ? "" : "none";
          if (!ok) continue;
          const px = clamp(x(a), L, w - 16),
            py = clamp(y(b), 26, h - 44),
            far = Math.abs(px - x(a)) > 1 || Math.abs(py - y(b)) > 1;
          at.set(r, [px, py, a, b, far]);
          c.classList.toggle("far", far);
          c.style.transform = "translate(" + px + "px," + py + "px)";
        }
        if (far4) far4.hidden = ![...at.values()].some((p) => p[4]);
        const B2 = pairs(m).map(bent(m)),
          f = lineFit(B2),
          cr = kCorner(m);
        fit2.replaceChildren();
        // The corner the question is about, with how many there are in it
        if (cr) {
          const [a, b] = cr.hi[0] ? [clamp(x(cr.x), L, w - 16), w - 16] : [L, clamp(x(cr.x), L, w - 16)],
            [c, d] = cr.hi[1] ? [26, clamp(y(cr.y), 26, h - 44)] : [clamp(y(cr.y), 26, h - 44), h - 44];
          fit2.append(sv("rect", { class: "cr", x: a, y: c, width: Math.max(0, b - a), height: Math.max(0, d - c), rx: 6 }), halo(cr.hi[0] ? b - 6 : a + 6, cr.hi[1] ? c + 14 : d - 7, "Begge deler: " + nf(cr.R.length), { class: "nh", "text-anchor": cr.hi[0] ? "end" : "start" }));
        }
        if (f && B2.length >= 8) {
          const e = (v) => (X.log ? Math.log10(v) : v), // the line stays within the axis, also when one kommune lies far outside it
            a = Math.max(e(x.lo), Math.min(...B2.map((p) => p[0]))),
            b = Math.min(e(x.hi), Math.max(...B2.map((p) => p[0]))),
            N = 32,
            U2 = (v) => (Y.log ? 10 ** v : v),
            cy = (v) => clamp(y(U2(v)), 26, h - 44),
            Q = Array.from({ length: N + 1 }, (_, i) => a + ((b - a) * i) / N),
            px = (v) => x(X.log ? 10 ** v : v);
          fit2.append(
            sv("path", { class: "bn", d: wayD([...Q.map((v) => [px(v), cy(f.at(v) + f.line(v))]), ...[...Q].reverse().map((v) => [px(v), cy(f.at(v) - f.line(v))])]) + "Z" }),
            sv("path", { class: "fl", d: wayD(Q.map((v) => [px(v), y(U2(f.at(v)))]).filter((p) => p[1] >= 26 && p[1] <= h - 44)) }),
          );
        }
        // The marked ones by name, and the few that lie farthest from the line
        const far2 = f
            ? pairs(m)
                .map((p) => [Math.abs(bent(m)(p)[1] - f.at(bent(m)(p)[0])), p[2]])
                .sort((a, b) => b[0] - a[0])
                .slice(0, w < 480 ? 2 : 4)
                .map((p) => p[1])
            : [],
          took = [];
        const on = at.get(m.pick);
        names.classList.toggle("still", !first); // the ring swells when one is chosen, not for each year
        names.replaceChildren(
          ...(on ? ringAt(on[0], on[1], size(m.pick), [L, h - 44]) : []),
          ...[...new Set([...m.hi, ...R.filter((r) => at.get(r)?.[4]).slice(0, 6), ...far2])].flatMap((r) => {
            const p = at.get(r);
            if (!p) return [];
            const nm = r.name + (p[4] ? " (" + labN(y(p[3]) < 26 || y(p[3]) > h - 44 ? p[3] : p[2], y(p[3]) < 26 || y(p[3]) > h - 44 ? Y : X) + ")" : ""),
              tw = textW(nm, hot.has(r) ? 13 : 12),
              off = size(r) + (r === m.pick ? 10 : 5), // clear of the ring
              right = p[0] + off + 1 + tw < w,
              bx = right ? p[0] + off : p[0] - off - tw,
              by = p[1] + 4;
            if (took.some((q) => Math.abs(q[1] - by) < 14 && bx < q[0] + q[2] && q[0] < bx + tw)) return [];
            took.push([bx, by, tw]);
            return [halo(bx, by, nm, { class: hot.has(r) ? "nh" : "nn" })];
          }),
        );
        step.at = at;
        step.y = m.y;
      };
    step(n);
    ANA.step = step;
    const near3 = (e) => {
      const b = e.currentTarget.getBoundingClientRect(),
        mx = ((e.clientX - b.left) * w) / b.width,
        my = ((e.clientY - b.top) * h) / b.height;
      let best = null,
        d0 = 26;
      for (const [r, p] of step.at) {
        const d = Math.max(0, Math.hypot(p[0] - mx, p[1] - my) - size(r));
        if (d < d0 || (d === d0 && best && r.people < best.people)) [best, d0] = [r, d];
      }
      return best;
    };
    return frame(
      w,
      h,
      anaTitle(n) + ". Punktdiagram med ett punkt for hver kommune. Tallene står i tabellen under.",
      yAxis(y, L, w - 16, Y),
      xAxis(x, 26, h - 44, X),
      tx(0, 13, cutW("↑ " + shortN(Y) + unitW(Y), w - 10), { class: "an" }),
      tx(w - 16, h - 6, cutW(shortN(X) + unitW(X) + " →", w - 30), { class: "an", "text-anchor": "end" }),
      fit2,
      [...dots.values()],
      names,
      sv("rect", {
        x: 0,
        y: 0,
        width: w,
        height: h - 30,
        class: "hit",
        onpointermove: (e) => {
          const r = near3(e),
            p = r && step.at.get(r);
          e.currentTarget.style.cursor = r ? "pointer" : "";
          r ? tipAt(e, el("b", {}, r.name), row2(shortN(Y), fm(p[3], Y)), row2(shortN(X), fm(p[2], X)), row2("Innbyggere", nf(r.people)), fToneW(n, r)) : tipAt(e);
        },
        onpointerleave: (e) => tipAt(e),
        onclick: (e) => {
          const r = near3(e);
          if (r) choose(r);
        },
      }),
    );
  },
  /* A figure over time: the middle kommune with the span the middle half lies within, the marked ones, and the years ahead with how unsure they are */
  linje(n, w, h) {
    if (n.pb) return kLines(n, w, h);
    const { Y } = n,
      M2 = medSerie(n),
      t1 = trend(M2.map((q) => [q.x, q.q2]), Y),
      ls = n.hi.slice(0, 4).map((r) => {
        const P = serie(r, Y);
        return { r, P, c: anaColOf(n, r), t: r === n.own ? trend(P, Y) : [], fan: r === n.own ? anaFan(r.code, Y) : null };
      }),
      ownT = ls.some((l) => l.t.length || l.fan),
      now = +iso(TODAY).slice(0, 4),
      vals = [
        ...M2.flatMap((q) => [q.q1, q.q3]),
        ...(ownT ? [] : t1.flatMap((q) => [q.lo, q.hi])),
        ...ls.flatMap((l) => [...l.P.map((p) => p[1]), ...l.t.flatMap((q) => [q.lo, q.hi]), ...(l.fan || []).flatMap((q) => [q.lo, q.hi])]),
      ].filter((v) => v != null),
      y = scaleOf(vals, h - 34, 26, { zero: Y.zero }),
      L = padL(y, Y),
      yrs2 = [...M2.map((q) => q.x), ...t1.map((q) => q.x), ...ls.flatMap((l) => l.t.map((q) => q.x))],
      ends = [Y.level === "b" ? "Midterste bydel" : "Midterste kommune", ...ls.map((l) => l.r.name)],
      R = Math.min(w * 0.3, Math.max(...ends.map((t) => textW(t, 13))) + 16),
      x = scaleOf([Math.min(...yrs2), Math.max(...yrs2)], L + 8, w - R, { tight: 1, whole: 1, n: w < 480 ? 4 : 8 }),
      dash = (P) => {
        const i = projected(Y) ? P.findIndex((p) => p[0] >= now) : P.length - 1,
          k = i < 0 ? P.length - 1 : i;
        return [P.slice(0, k + 1), P.slice(k)];
      },
      xy = (P) => wayD(P.map((p) => [x(p[0]), y(p[1])])),
      one = (P, c, t = []) => {
        const [a, b] = dash(P),
          f = t.length ? [P.at(-1), ...t.map((q) => [q.x, q.v])] : b;
        return [sv("path", { class: "ln", d: xy(a), style: "stroke:" + cv(c) }), f.length > 1 ? sv("path", { class: "ln ds", d: xy(f), style: "stroke:" + cv(c) }) : null];
      },
      band = (Q, c, k) => (Q.length > 1 ? sv("path", { class: "bd " + (k || ""), style: "fill:" + cv(c), d: wayD([...Q.map((q) => [x(q.x), y(q.hi)]), ...[...Q].reverse().map((q) => [x(q.x), y(q.lo)])]) + "Z" }) : null),
      start = (P, t) => (t.length ? [{ x: P.at(-1)[0], lo: P.at(-1)[1], hi: P.at(-1)[1] }, ...t] : []),
      lab = apart(
        [
          { y: y(M2.at(-1)?.q2 ?? 0), t: ends[0], c: "law" },
          ...ls.filter((l) => l.P.length).map((l) => ({ y: y(l.t.at(-1)?.v ?? l.P.at(-1)[1]), t: l.r.name, c: l.c, b: 1 })),
        ],
        16,
        30,
        h - 38,
      ),
      tick2 = sv("g"),
      step = (m) => {
        const X2 = x(+m.y),
          dot = (v, c) => (v == null ? null : sv("circle", { cx: X2, cy: y(v), r: 4.5, class: "ed", style: "fill:" + cv(c) })),
          on = m.pick && aval(m.pick, Y, m.y);
        tick2.replaceChildren(
          sv("line", { x1: X2, x2: X2, y1: 26, y2: h - 34, class: "nowl" }),
          ...[dot(M2.find((q) => q.x === +m.y)?.q2, "law"), ...ls.map((l) => dot(aval(l.r, Y, m.y), l.c)), ...(on != null ? ringAt(X2, y(on), 4) : [])].filter(Boolean),
        );
      },
      allT = new Map(t1.map((q) => [q.x, q]));
    step(n);
    ANA.step = step;
    return frame(
      w,
      h,
      anaTitle(n) + ". Linjediagram. Tallene står i filen for Excel.",
      yAxis(y, L, w - R, Y),
      x.ticks.map((t) => tx(x(t), h - 14, String(t), { class: "tk", "text-anchor": "middle" })),
      tx(0, 13, cutW("↑ " + shortN(Y) + unitW(Y), w - 10), { class: "an" }),
      band(M2.map((q) => ({ x: q.x, lo: q.q1, hi: q.q3 })), "law"),
      ownT ? null : band(start(M2.map((q) => [q.x, q.q2]), t1), "law", "un"),
      ls.map((l) => [
        l.t.length ? band(start(l.P, l.t), l.c, "un") : null,
        l.fan
          ? band(
              l.fan.map((q) => ({ ...q, lo: q.lo ?? l.P[0][1], hi: q.hi ?? l.P[0][1] })),
              l.c,
              "un",
            )
          : null,
      ]),
      one(M2.map((q) => [q.x, q.q2]), "law", ownT ? [] : t1),
      ls.filter((l) => l.P.length).map((l) => one(l.P, l.c, l.t)),
      tick2,
      lab.map((q) => [sv("circle", { cx: w - R + 8, cy: q.y, r: 4, style: "fill:" + cv(q.c) }), tx(w - R + 16, q.y + 4, cutW(q.t, R - 16), { class: q.b ? "nh" : "nn" })]),
      sv("rect", {
        x: L,
        y: 0,
        width: Math.max(1, w - R - L),
        height: h,
        class: "hit",
        onpointermove: (e) => {
          const b = e.currentTarget.getBoundingClientRect(),
            v = x.lo + ((e.clientX - b.left) / b.width) * (x.hi - x.lo),
            u = [...new Set(yrs2)].sort((p, q) => Math.abs(p - v) - Math.abs(q - v))[0],
            q = M2.find((z) => z.x === u),
            a = allT.get(u);
          tipAt(
            e,
            el("b", {}, String(u) + (q ? "" : ", regnet fram")),
            q ? row2(ends[0], fm(q.q2, Y)) : a && !ownT ? row2(ends[0], fm(a.v, Y) + " (" + fm(a.lo, Y) + " til " + fm(a.hi, Y) + ")") : null,
            q ? row2("Midterste halvdel", fm(q.q1, Y) + " til " + fm(q.q3, Y)) : null,
            ls.map((l) => {
              const p = l.P.find((z) => z[0] === u),
                t = l.t.find((z) => z.x === u),
                f = l.fan?.find((z) => z.x === u && z.lo != null);
              return p ? row2(l.r.name, fm(p[1], Y) + (f ? " (" + fm(f.lo, Y) + " til " + fm(f.hi, Y) + ")" : "")) : t ? row2(l.r.name, fm(t.v, Y) + " (" + fm(t.lo, Y) + " til " + fm(t.hi, Y) + ")") : null;
            }),
          );
        },
        onpointerleave: (e) => tipAt(e),
        onclick: (e) => {
          const b = e.currentTarget.getBoundingClientRect(),
            v = Math.round(x.lo + ((e.clientX - b.left) / b.width) * (x.hi - x.lo));
          if (!Y.years.includes(String(v))) return;
          S.t = clamp(num(v + "-12-31"), S.from, S.to);
          S.tf = null;
          playing = false;
          narrow();
        },
      }),
    );
  },
  /* Groups against each other: the middle one, with the span the middle half lies within */
  stolper(n, w, h) {
    const { Y, X } = n;
    let G2;
    if (n.x === "tid") G2 = medSerie(n).map((q) => ({ name: String(q.x), m: q, own: n.own && aval(n.own, Y, q.x), on: String(q.x) === n.y }));
    else if (n.x === "tall") {
      const P = pairs(n).sort((a, b) => a[0] - b[0]),
        k = Math.min(5, Math.floor(P.length / 4)) || 1,
        nd = P.at(-1)?.[0] > 100 ? 0 : X.dec;
      G2 = Array.from({ length: k }, (_, i) => P.slice(Math.floor((i * P.length) / k), Math.floor(((i + 1) * P.length) / k)))
        .filter((L) => L.length)
        .map((L) => {
          const in2 = n.own && L.some((p) => p[2] === n.own);
          return { name: nf(L[0][0], nd) + " til " + nf(L.at(-1)[0], nd), m: midOf(L.map((p) => p[1])), own: in2 ? aval(n.own, Y, n.y) : null };
        });
    } else
      G2 = groupsOf(n).map((g2) => ({ name: g2.name, m: midOf(g2.R.map((r) => aval(r, Y, n.y))), own: n.own && g2.R.includes(n.own) ? aval(n.own, Y, n.y) : null }));
    G2 = G2.filter((q) => q.m.n);
    if (n.x === "fylke") G2.sort((a, b) => b.m.q2 - a.m.q2);
    const V = G2.flatMap((q) => [q.m.q2, ...(q.m.n > 3 ? [q.m.q1, q.m.q3] : []), q.own]).filter((v) => v != null),
      tip2 = (q) => tipOn(el("b", {}, q.name), row2("Den midterste", fm(q.m.q2, Y)), q.m.n > 3 ? row2("Midterste halvdel", fm(q.m.q1, Y) + " til " + fm(q.m.q3, Y)) : null, row2(Y.level === "b" ? "Bydeler" : "Kommuner", nf(q.m.n)), q.own != null ? row2(n.own.name, fm(q.own, Y)) : null);
    if (!V.length) return frame(w, 60, "Ingen tall", tx(0, 30, "Kilden har ikke tall for dette året.", { class: "nn" }));
    if (n.x === "fylke" || w < 430) {
      const L = Math.min(w * 0.36, Math.max(...G2.map((q) => textW(q.name))) + 12),
        rh = clamp((h - 56) / G2.length, 24, 40),
        H2 = 26 + rh * G2.length + 24,
        x = scaleOf(V, L, w - 52, { zero: 1, n: w < 480 ? 3 : 6 });
      return frame(
        w,
        H2,
        anaTitle(n) + ". Stolpediagram.",
        xAxis(x, 24, H2 - 24, Y),
        tx(0, 13, cutW(shortN(Y) + unitW(Y) + " →", w - 10), { class: "an" }),
        G2.map((q, i) => {
          const y = 26 + rh * i,
            b = Math.min(20, rh - 8),
            m = y + rh / 2;
          return sv(
            "g",
            tip2(q),
            sv("rect", { x: 0, y, width: w, height: rh, class: "hit" }),
            tx(L - 8, m + 4, cutW(q.name, L - 10), { class: "nn", "text-anchor": "end" }),
            sv("path", { class: "br", d: barH(x(0), x(q.m.q2), m - b / 2, b) }),
            q.m.n > 3 ? whiskH(m, x(q.m.q1), x(q.m.q3)) : null,
            q.own != null ? sv("circle", { cx: x(q.own), cy: m, r: 5, class: "ed", style: "fill:" + cv("svc") }) : null,
            q.own != null && n.pick ? ringAt(x(q.own), m, 5) : null,
            tx(Math.max(x(q.m.q2), x(q.m.n > 3 ? q.m.q3 : q.m.q2), q.own != null ? x(q.own) : 0, x(0)) + 9, m + 4, labN(q.m.q2, Y), { class: "nh" }),
          );
        }),
        sv("line", { x1: x(0), x2: x(0), y1: 24, y2: H2 - 24, class: "ax0" }),
      );
    }
    const y = scaleOf(V, h - (n.x === "tall" ? 52 : 34), 30, { zero: 1 }),
      L = padL(y, Y),
      bw = (w - L - 10) / G2.length,
      b = Math.min(64, bw * 0.6);
    return frame(
      w,
      h,
      anaTitle(n) + ". Stolpediagram.",
      yAxis(y, L, w - 10, Y),
      tx(0, 13, cutW("↑ " + shortN(Y) + unitW(Y), w - 10), { class: "an" }),
      n.x === "tall" ? tx(w - 10, h - 6, cutW(shortN(X) + unitW(X) + ", i fem like store grupper →", w - 20), { class: "an", "text-anchor": "end" }) : null,
      G2.map((q, i) => {
        const cx = L + bw * (i + 0.5),
          a = y(Math.max(0, q.m.q2)),
          z = y(Math.min(0, q.m.q2)),
          t = Math.min(a, y(q.m.n > 3 ? q.m.q3 : q.m.q2), q.own != null ? y(q.own) - 4 : 1e4);
        return sv(
          "g",
          tip2(q),
          sv("rect", { x: cx - bw / 2, y: 20, width: bw, height: h - 40, class: "hit" }),
          sv("path", { class: "br" + (n.x === "tid" && !q.on ? " pale" : ""), d: barD(cx - b / 2, a, b, Math.max(1, z - a), q.m.q2 >= 0) }),
          q.m.n > 3 ? whiskV(cx, y(q.m.q1), y(q.m.q3)) : null,
          q.own != null ? sv("circle", { cx: cx, cy: y(q.own), r: 5, class: "ed", style: "fill:" + cv("svc") }) : null,
          q.own != null && n.pick && (n.x !== "tid" || q.on) ? ringAt(cx, y(q.own), 5) : null,
          G2.length < 12 ? halo(cx, Math.max(24, t - 8), labN(q.m.q2, Y), { class: "nh", "text-anchor": "middle" }) : null,
          G2.length < 12 || i % 5 === 0 ? tx(cx, h - (n.x === "tall" ? 32 : 14), cutW(q.name, bw - 4), { class: "tk", "text-anchor": "middle" }) : null,
        );
      }),
    );
  },
  /* Each kommune as a dot, in its group */
  prikker(n, w, h) {
    const { Y } = n,
      G2 = groupsOf(n)
        .map((g2) => ({ ...g2, m: midOf(g2.R.map((r) => aval(r, Y, n.y))) }))
        .filter((q) => q.m.n)
        .sort((a, b) => (n.x === "str" || KDIV[n.x]?.L ? 0 : b.m.q2 - a.m.q2)),
      V = G2.flatMap((q) => q.R.map((r) => aval(r, Y, n.y))).filter((v) => v != null),
      L = Math.min(w * 0.36, Math.max(60, ...G2.map((q) => textW(q.name))) + 12),
      rh = clamp((h - 56) / G2.length, 26, 74),
      H2 = 26 + rh * G2.length + 24,
      x = scaleOf(V.length ? V : [0, 1], L + 6, w - 14, { n: w < 480 ? 3 : 6, whole: Y.unit === "år" }),
      jit = (r) => (((+r.code * 7919) % 97) / 97 - 0.5) * (rh - 14),
      hot = new Set(n.hi);
    return frame(
      w,
      H2,
      anaTitle(n) + ". Hver prikk er en kommune.",
      xAxis(x, 24, H2 - 24, Y),
      tx(0, 13, cutW(shortN(Y) + unitW(Y) + " →", w - 10), { class: "an" }),
      G2.map((q, i) => {
        const m = 26 + rh * (i + 0.5);
        return [
          tx(L - 8, m + 4, cutW(q.name, L - 10), { class: "nn", "text-anchor": "end" }),
          sv("line", { x1: L, x2: w - 14, y1: m + rh / 2, y2: m + rh / 2, class: "gr" }),
          [...q.R]
            .sort((a, b) => hot.has(a) - hot.has(b))
            .map((r) => {
              const v = aval(r, Y, n.y);
              if (v != null && n.pb) return fDot(n, r, x(v), m + jit(r), hot.has(r) ? 6 : 4, hot.has(r), { click: 1, at: { onclick: () => choose(r), ...tipOn(el("b", {}, r.name), row2(shortN(Y), fm(v, Y)), fToneW(n, r)) } });
              return v == null ? null : sv("circle", { cx: x(v), cy: m + jit(r), r: hot.has(r) ? 6 : 4, class: "pt" + (hot.has(r) ? " hot" : ""), style: "cursor:pointer" + (hot.has(r) ? ";fill:" + cv(anaColOf(n, r)) : ""), onclick: () => choose(r), ...tipOn(el("b", {}, r.name), row2(shortN(Y), fm(v, Y))) });
            }),
          sv("line", { x1: x(q.m.q2), x2: x(q.m.q2), y1: m - rh / 2 + 4, y2: m + rh / 2 - 4, class: "mdl" }),
          n.pick && q.R.includes(n.pick) && aval(n.pick, Y, n.y) != null ? ringAt(x(aval(n.pick, Y, n.y)), m + jit(n.pick), 6) : null,
          n.own && q.R.includes(n.own) && aval(n.own, Y, n.y) != null ? halo(Math.min(x(aval(n.own, Y, n.y)) + 9, w - 14 - textW(n.own.name, 13)), m + jit(n.own) + 4, n.own.name, { class: "nh" }) : null,
        ];
      }),
    );
  },
  /* How many kommuner have a number like this one */
  fordeling(n, w, h) {
    const { Y } = n,
      V = n.G.map((r) => aval(r, Y, n.y)).filter((v) => v != null && !(Y.log && v <= 0)),
      lg2 = (v) => (Y.log ? Math.log10(v) : v),
      back = (v) => (Y.log ? 10 ** v : v);
    if (!V.length) return frame(w, 60, "Ingen tall", tx(0, 30, "Kilden har ikke tall for dette året.", { class: "nn" }));
    const D = Y.unit === "år" ? [...new Set(V)].sort().map((a) => ({ a: a - 0.5, b: a + 0.5, n: V.filter((v) => v === a).length })) : binsOf(V.map(lg2), w < 480 ? 12 : 20),
      y = scaleOf([0, ...D.map((d) => d.n)], h - 48, 44, { zero: 1, whole: 1 }),
      L = padL(y),
      lo = D[0].a,
      hi2 = D.at(-1).b,
      X2 = (v) => L + ((v - lo) / (hi2 - lo)) * (w - L - 14),
      T = Y.log ? ROUND10.filter((t) => lg2(t) >= lo && lg2(t) <= hi2 && (w > 600 || /^1/.test(t))) : ticksOf(lo, hi2, w < 480 ? 4 : 8).filter((t) => Y.unit !== "år" || t % 1 === 0),
      m = midOf(V).q2,
      marks = apart(
        [
          { v: m, t: "Den midterste: " + fm(m, Y), c: "ink", y: 26 },
          ...n.hi.slice(0, 3).map((r) => ({ v: aval(r, Y, n.y), t: r.name + ": " + fm(aval(r, Y, n.y), Y), c: anaColOf(n, r), y: 26, k: r === n.pick })),
        ].filter((q) => q.v != null && !(Y.log && q.v <= 0)),
        15,
      ),
      // With a colour each column is divided, in the order of the colours
      cut = (d, a, b, end) => {
        const R = n.G.filter((r) => {
          const v = aval(r, Y, n.y);
          return v != null && !(Y.log && v <= 0) && lg2(v) >= d.a - 1e-9 && (end || lg2(v) < d.b - 1e-9);
        });
        let at = 0;
        return [...n.dots.L.map(asShown), "Andre"].map((l) => {
          const T = R.filter((r) => fTone(n, r).h === l);
          if (!T.length) return null;
          const y0 = y(at),
            y1 = y((at += T.length));
          return sv("rect", { class: "bp", "data-h": l, style: "fill:" + cv(fTone(n, T[0]).c), x: a, y: y1, width: Math.max(1, b - a), height: Math.max(0.5, y0 - y1 - (y0 - y1 > 4 ? 1 : 0)), ...tipOn(el("b", {}, l), row2(Y.level === "b" ? "Bydeler" : "Kommuner", nf(T.length))) });
        });
      };
    return frame(
      w,
      h,
      anaTitle(n) + ". Fordeling: hvor mange kommuner som har hvert tall.",
      yAxis(y, L, w - 14),
      tx(0, 13, "↑ " + (Y.level === "b" ? "Bydeler" : "Kommuner"), { class: "an" }),
      tx(w - 14, h - 6, cutW(shortN(Y) + unitW(Y) + " →", w - 30), { class: "an", "text-anchor": "end" }),
      anaRoomy(T, (t) => X2(lg2(t)), Y).map((t) => tx(X2(lg2(t)), h - 28, axN(t, Y), { class: "tk", "text-anchor": "middle" })),
      D.map((d, i) => {
        const a = X2(d.a) + 1,
          b = X2(d.b) - 1;
        return sv(
          "g",
          tipOn(el("b", {}, Y.unit === "år" ? String(d.a + 0.5) : fm(back(d.a), Y) + " til " + fm(back(d.b), Y)), row2(Y.level === "b" ? "Bydeler" : "Kommuner", nf(d.n))),
          sv("rect", { x: a, y: 44, width: Math.max(1, b - a), height: h - 92, class: "hit" }),
          !d.n ? null : n.pb ? cut(d, a, b, i === D.length - 1) : sv("path", { class: "br", d: barD(a, y(d.n), Math.max(1, b - a), y(0) - y(d.n), true, 3) }),
        );
      }),
      marks.map((q) => {
        const px = X2(lg2(q.v)),
          tw = textW(q.t, 13),
          r = px + tw + 8 < w;
        return [sv("line", { x1: px, x2: px, y1: q.y + 2, y2: y(0), class: "mk" + (q.k ? " pk" : ""), style: "stroke:" + cv(q.c) }), halo(r ? px + 5 : px - 5, q.y + 6, q.t, { class: "nh", "text-anchor": r ? "start" : "end" })];
      }),
    );
  },
  /* The kommuner in order. When they are many: the highest, the lowest and the marked ones. The line through the end says how unsure the number is. */
  rang(n, w) {
    const { Y } = n,
      sp = ANA.span[Y.id],
      S2 = n.G.concat(n.hi.filter((r) => !n.G.includes(r)))
        .map((r) => ({ r, v: aval(r, Y, n.y) }))
        .filter((q) => q.v != null)
        .sort((a, b) => b.v - a.v)
        .map((q, i, all) => ({ ...q, i, no: 1 + all.findIndex((z) => z.v === q.v) }));
    if (!S2.length) return frame(w, 60, "Ingen tall", tx(0, 30, "Kilden har ikke tall for dette året.", { class: "nn" }));
    const hot = new Set(n.hi),
      few = S2.length <= RANKMAX,
      L3 = S2.filter((q) => few || q.i < 10 || q.i >= S2.length - 10 || hot.has(q.r)),
      un = (q) => {
        if (sp) return sp[q.r.code] || null;
        const P = serie(q.r, Y).map((p) => p[1]);
        return P.length > 2 && !projected(Y) ? [Math.min(...P), Math.max(...P)] : null;
      },
      V = L3.flatMap((q) => [q.v, ...(un(q) || [])]),
      rh = 23,
      rows2 = [];
    L3.forEach((q, k) => {
      if (k && q.i !== L3[k - 1].i + 1) rows2.push(null);
      rows2.push(q);
    });
    const L = Math.min(w * 0.42, Math.max(...L3.map((q) => textW(q.no + ". " + q.r.name, 13))) + 12),
      H2 = 28 + rh * rows2.length + 24,
      x = scaleOf(V, L, w - 58, { zero: 1, n: w < 480 ? 3 : 6 });
    return frame(
      w,
      H2,
      anaTitle(n) + ". Stolper i rekkefølge.",
      xAxis(x, 24, H2 - 24, Y),
      tx(0, 13, cutW(shortN(Y) + unitW(Y) + " →", w - 10), { class: "an" }),
      rows2.map((q, k) => {
        const y = 28 + rh * k,
          m = y + rh / 2;
        if (!q) return tx(L - 8, m + 4, "…", { class: "nn", "text-anchor": "end" });
        const u = un(q),
          on = hot.has(q.r);
        return sv(
          "g",
          {
            style: "cursor:pointer",
            onclick: () => choose(q.r),
            ...tipOn(el("b", {}, q.r.name), row2(shortN(Y), fm(q.v, Y)), u ? row2(sp ? "Spennet hos kilden" : "Laveste og høyeste år", fm(u[0], Y) + " til " + fm(u[1], Y)) : null, row2("Plass", q.no + " av " + S2.length)),
          },
          sv("rect", { x: 0, y, width: w, height: rh, class: "hit" }),
          tx(L - 8, m + 4, cutW(q.no + ". " + q.r.name, L - 10), { class: on ? "nh" : "nn", "text-anchor": "end" }),
          sv("path", { class: "br" + (n.hi.length && !on && !n.pb ? " pale" : "") + (q.r === n.pick ? " pk" : ""), "data-h": fTone(n, q.r).h, style: n.pb ? "fill:" + cv(fTone(n, q.r).c) : on ? "fill:" + cv(anaColOf(n, q.r)) : null, d: barH(x(0), x(q.v), m - 7, 14) }),
          u ? whiskH(m, x(u[0]), x(u[1])) : null,
          tx(Math.max(x(q.v), u ? x(u[1]) : 0, x(0)) + 7, m + 4, labN(q.v, Y), { class: on ? "nh" : "nn" }),
        );
      }),
      sv("line", { x1: x(0), x2: x(0), y1: 24, y2: H2 - 24, class: "ax0" }),
    );
  },
  /* The parts of a whole, for the country or the selection, and beside it for the kommune */
  kake(n, w, h) {
    const M2 = n.Y.mix,
      own = n.own && M2.of(n.own.code, n.y),
      P = [...(own ? [[n.own.name, own]] : []), [n.part ? "Utvalget" : "Landet", partsOf(n, n.G)]],
      two = P.length > 1 && w >= 520,
      cw = two ? w / 2 : w,
      ph = two ? h : Math.min(h, 330),
      H2 = two || P.length < 2 ? ph : ph * 2,
      R = Math.min(cw / 2 - 92, ph / 2 - 40, 150);
    return frame(
      w,
      H2,
      anaTitle(n) + ". Kakediagram. " + P.map(([w2, v]) => w2 + ": " + M2.names.map((k, i) => k + " " + nf((v[i] / add(v)) * 100) + " prosent").join(", ")).join(". "),
      P.map(([name, v], k) => {
        const cx = two ? cw * (k + 0.5) : w / 2,
          cy = (two ? 0 : ph * k) + ph / 2 + 8,
          t = add(v);
        let a = -Math.PI / 2;
        const lab = [];
        const sl = v.map((z, i) => {
          const b = a + (z / t) * Math.PI * 2,
            mid2 = (a + b) / 2,
            big = b - a > Math.PI ? 1 : 0,
            p = (r, q) => (cx + r * Math.cos(q)).toFixed(2) + " " + (cy + r * Math.sin(q)).toFixed(2),
            d = z > 0 ? `M${p(R, a)}A${R} ${R} 0 ${big} 1 ${p(R, b)}L${p(R * 0.56, b)}A${R * 0.56} ${R * 0.56} 0 ${big} 0 ${p(R * 0.56, a)}Z` : "";
          if (z / t > 0.015) lab.push({ x: cx + (R + 12) * Math.cos(mid2), y: cy + (R + 12) * Math.sin(mid2) + 4, r: Math.cos(mid2) >= 0, t: nf((z / t) * 100) + " %", n: M2.names[i] });
          a = b;
          return sv("path", { d, class: "sl", style: "fill:" + cv(M2.cols[i]), ...tipOn(el("b", {}, M2.names[i]), row2(name, nf((z / t) * 100, 1) + " %"), row2(M2.unit[0].toUpperCase() + M2.unit.slice(1), nf(z))) });
        });
        for (const s of [true, false]) apart(lab.filter((q) => q.r === s), 28, cy - ph / 2 + 30, cy + ph / 2 - 20);
        // A name that was moved up or down stands clear of the ring all the same
        for (const q of lab) q.x = cx + (q.r ? 1 : -1) * Math.max(10, Math.sqrt(Math.max(0, (R + 14) ** 2 - Math.max(0, Math.abs(q.y - cy) - 12) ** 2)));
        return [
          sl,
          lab.map((q) => {
            const room = q.r ? (two ? cw * (k + 1) : w) - q.x - 2 : q.x - (two ? cw * k : 0) - 2;
            return [tx(q.x, q.y - 2, q.t, { class: "nh", "text-anchor": q.r ? "start" : "end" }), tx(q.x, q.y + 11, cutW(q.n, room), { class: "tk", "text-anchor": q.r ? "start" : "end" })];
          }),
          tx(cx, cy - 2, name, { class: "nh", "text-anchor": "middle" }),
          tx(cx, cy + 15, nf(t) + (M2.money ? " kr" : ""), { class: "tk", "text-anchor": "middle" }),
        ];
      }),
    );
  },
  /* The parts of a whole in each group */
  stabel(n, w, h) {
    const M2 = n.Y.mix,
      G2 = groupsOf(n)
        .map((q) => ({ name: q.name, v: partsOf(n, q.R), own: n.own && q.R.includes(n.own) }))
        .concat(n.own && M2.of(n.own.code, n.y) ? [{ name: n.own.name, v: M2.of(n.own.code, n.y), own: 1, me: 1 }] : [])
        .filter((q) => add(q.v) > 0),
      share2 = M2.share,
      of = (q) => (share2 ? q.v.map((z) => (z / add(q.v)) * 100) : q.v),
      L = Math.min(w * 0.36, Math.max(...G2.map((q) => textW(q.name, 13))) + 12),
      rh = clamp((h - 50) / G2.length, 26, 44),
      H2 = 26 + rh * G2.length + 24,
      x = scaleOf(share2 ? [0, 100] : [0, ...G2.map((q) => add(q.v))], L, w - 24, { zero: 1, n: w < 480 ? 3 : 6 });
    return frame(
      w,
      H2,
      anaTitle(n) + ". Delte stolper.",
      xAxis(x, 24, H2 - 24),
      tx(0, 13, cutW(share2 ? "Prosent av innbyggerne →" : "Kroner per innbygger, snitt →", w - 10), { class: "an" }),
      G2.map((q, i) => {
        const m = 26 + rh * (i + 0.5),
          b = Math.min(24, rh - 8);
        let at = 0;
        return [
          tx(L - 8, m + 4, cutW(q.name, L - 10), { class: q.me ? "nh" : "nn", "text-anchor": "end" }),
          of(q).map((z, k) => {
            const a = x(at),
              c = x((at += z));
            return c - a < 1 ? null : sv("rect", { x: a, y: m - b / 2, width: Math.max(1, c - a - 2), height: b, rx: 2, style: "fill:" + cv(M2.cols[k]), ...tipOn(el("b", {}, q.name), row2(M2.names[k], share2 ? nf(z, 1) + " %" : nf(z) + " kr")) });
          }),
        ];
      }),
    );
  },
  /* The parts of a whole over time */
  areal(n, w, h) {
    const M2 = n.Y.mix,
      Y3 = n.Y.years.map(Number),
      R2 = n.own ? [n.own] : n.G,
      P = Y3.map((y) => {
        const v = partsOf(n, R2, String(y)),
          t = add(v) || 1;
        return v.map((z) => (z / t) * 100);
      }),
      R = Math.min(w * 0.3, Math.max(...M2.names.map((t) => textW(t, 13))) + 14),
      y = scaleOf([0, 100], h - 34, 26, { zero: 1 }),
      L = padL(y),
      x = scaleOf([Y3[0], Y3.at(-1)], L, w - R, { tight: 1, whole: 1, n: w < 480 ? 4 : 8 }),
      sum2 = (p, k) => add(p.slice(0, k)),
      now2 = sv("g"),
      step = (m) => {
        const p = P[Y3.indexOf(+m.y)],
          X2 = x(+m.y),
          r = X2 + 44 < w - R;
        now2.replaceChildren(
          sv("line", { x1: X2, x2: X2, y1: 26, y2: h - 34, class: "nowl" }),
          ...(p || []).filter((z) => z > 7).map((z) => {
            const k = p.indexOf(z);
            return halo(X2 + (r ? 6 : -6), y(sum2(p, k) + z / 2) + 4, nf(z, 1) + " %", { class: "nh", "text-anchor": r ? "start" : "end" });
          }),
        );
      },
      lab = apart(M2.names.map((t, k) => ({ t, k, y: y(sum2(P.at(-1), k) + P.at(-1)[k] / 2) })), 16, 34, h - 38);
    step(n);
    ANA.step = step;
    return frame(
      w,
      h,
      anaTitle(n) + ". Arealdiagram.",
      M2.names.map((_, k) => sv("path", { style: "fill:" + cv(M2.cols[k]), class: "sl", d: wayD([...Y3.map((q, i) => [x(q), y(sum2(P[i], k + 1))]), ...[...Y3.keys()].reverse().map((i) => [x(Y3[i]), y(sum2(P[i], k))])]) + "Z" })),
      y.ticks.map((t) => tx(L - 8, y(t) + 4, nf(t), { class: "tk", "text-anchor": "end" })),
      x.ticks.map((t) => tx(x(t), h - 14, String(t), { class: "tk", "text-anchor": "middle" })),
      tx(0, 13, cutW("↑ Prosent av innbyggerne i " + (n.own ? n.own.name : n.part ? "utvalget" : "landet"), w - 10), { class: "an" }),
      now2,
      lab.map((q) => tx(w - R + 8, q.y + 4, cutW(q.t, R - 8), { class: "nn" })),
    );
  },
  /* From the average of the country to the kommune, one step for each field */
  trapp(n, w, h) {
    const M2 = n.Y.mix,
      a = partsOf(n, n.G),
      b = M2.of(n.own.code, n.y),
      D = M2.names.map((t, i) => ({ t, d: b[i] - a[i] })).sort((p, q) => q.d - p.d),
      A0 = add(a);
    let run = A0;
    const R2 = D.map((q) => ({ ...q, from: run, to: (run += q.d) })),
      all = [A0, run, ...R2.flatMap((q) => [q.from, q.to])],
      span2 = Math.max(...all) - Math.min(...all) || 1,
      rows2 = [{ t: n.part ? "Snittet i utvalget" : "Snittet i landet", v: A0 }, ...R2, { t: n.own.name, v: run, me: 1 }],
      L = Math.min(w * 0.38, Math.max(...rows2.map((q) => textW(q.t, 13))) + 12),
      rh = clamp((h - 50) / rows2.length, 30, 52),
      H2 = 26 + rh * rows2.length + 24,
      x = scaleOf([Math.min(...all) - span2 * 0.35, Math.max(...all)], L, w - 66, { n: w < 480 ? 3 : 5 });
    return frame(
      w,
      H2,
      anaTitle(n) + ". Trinn fra snittet til " + n.own.name + ".",
      xAxis(x, 24, H2 - 24),
      tx(0, 13, cutW("Kroner per innbygger. Aksen starter på " + nf(x.lo) + ", ikke på 0 →", w - 10), { class: "an" }),
      rows2.map((q, i) => {
        const m = 26 + rh * (i + 0.5),
          bh = Math.min(22, rh - 10);
        if (q.v != null)
          return [
            tx(L - 8, m + 4, cutW(q.t, L - 10), { class: "nh", "text-anchor": "end" }),
            sv("path", { class: "br", style: "fill:" + cv(q.me ? "svc" : "mute"), d: barH(L, x(q.v), m - bh / 2, bh) }),
            tx(x(q.v) + 7, m + 4, nf(q.v), { class: "nh" }),
            i ? null : sv("line", { x1: x(q.v), x2: x(q.v), y1: m + bh / 2, y2: m + rh - bh / 2, class: "mdl" }),
          ];
        const c = Math.max(x(q.from), x(q.to));
        return sv(
          "g",
          tipOn(el("b", {}, q.t), row2("Mot snittet", sg(q.d) + " kr per innbygger")),
          sv("rect", { x: 0, y: m - rh / 2, width: w, height: rh, class: "hit" }),
          tx(L - 8, m + 4, cutW(q.t, L - 10), { class: "nn", "text-anchor": "end" }),
          sv("rect", { x: Math.min(x(q.from), x(q.to)), y: m - bh / 2, width: Math.max(2, Math.abs(x(q.to) - x(q.from))), height: bh, rx: 2, style: "fill:" + cv(q.d >= 0 ? "form" : "law") }),
          sv("line", { x1: x(q.to), x2: x(q.to), y1: m + bh / 2, y2: m + rh - bh / 2, class: "mdl" }),
          tx(c + 7, m + 4, sg(q.d), { class: "nn" }),
        );
      }),
    );
  },
};
/* What the colours and the lines mean. The words stand beside a mark, so that nobody has to go by the colour alone. */
function anaLegend(n) {
  if (n.fl) return fLegend(n);
  const k = (c, w, t) => el("span", { class: "lk" }, el("i", { class: t || "", style: "--c:" + cv(c) }), w),
    one = n.Y.level === "b" ? "En bydel" : "En kommune",
    M2 = n.q.mix && n.Y.mix,
    own = n.own && aval(n.own, n.Y, n.y) != null;
  if (n.fig === "trapp") return [k("form", "Høyere enn snittet"), k("law", "Lavere enn snittet")];
  if (M2) return M2.names.map((t, i) => k(M2.cols[i], t));
  if (kHueW(n))
    return [
      ...fLegend(n), // the same buttons as on the other surfaces
      n.fig === "punkt" ? el("span", { class: "lk soft" }, "Jo større punkt, jo flere innbyggere") : null,
      n.fig === "punkt" ? k("ink", "Linjen som passer best, og hvor sikker den er", "lin") : n.fig === "prikker" ? k("ink", "Den midterste i gruppen", "lin") : null,
      n.fig === "linje" && own ? k("ink", n.own.name, "lin") : n.hi.length && n.fig !== "fordeling" && n.fig !== "rang" ? k("ink", "Den du har valgt", "dot ring2") : null,
      n.fig === "rang" ? k("ink", ANA.span[n.Y.id] ? "Spennet kilden oppgir" : "Fra laveste til høyeste år", "wis") : null,
      n.part && n.fig === "punkt" ? k("mute", "Utenfor utvalget", "dot") : null,
      n.fig === "punkt" ? el("span", { class: "lk", id: "far4", hidden: "" }, el("i", { class: "dot ring" }), "Så langt fra de andre at punktet er flyttet inn til kanten. Tallet står i parentes") : null,
    ].filter(Boolean);
  if (n.fig === "punkt")
    return [
      k("law", one + ". Jo større punkt, jo flere innbyggere", "dot"),
      ...n.hi.map((r) => k(anaColOf(n, r), r.name, "dot")),
      k("ink", "Linjen som passer best, og hvor sikker den er", "lin"),
      n.part ? k("mute", "Utenfor utvalget", "dot") : null,
      el("span", { class: "lk", id: "far4", hidden: "" }, el("i", { class: "dot ring" }), "Så langt fra de andre at punktet er flyttet inn til kanten. Tallet står i parentes"),
    ].filter(Boolean);
  if (n.fig === "linje") {
    const f = n.own && anaFan(n.own.code, n.Y),
      t = !projected(n.Y) && trend(n.Y.years.map((y, i) => [+y, i]), n.Y).length;
    return [
      k("law", "Den midterste halvdelen av " + (n.Y.level === "b" ? "bydelene" : "kommunene") + " ligger i feltet", "bnd"),
      f ? k("svc", "SSBs lave og høye alternativ for " + n.own.name + ", for 2030, 2040 og 2050. Vi har trukket rette linjer mellom dem", "bnd") : null,
      t ? k(n.own ? "svc" : "law", "Vår framskriving: åtte av ti utfall ventes i feltet", "bnd") : null,
      projected(n.Y) && !n.own ? el("span", { class: "lk soft" }, "Velg en kommune i menyen for å se SSBs lave og høye alternativ.") : null,
    ].filter(Boolean);
  }
  if (n.fig === "stolper") return [k("law", n.Y.level === "b" ? "Den midterste bydelen" : "Den midterste kommunen"), k("ink", "Den midterste halvdelen", "wis"), own ? k("svc", n.own.name, "dot") : null].filter(Boolean);
  if (n.fig === "rang") return [k("ink", ANA.span[n.Y.id] ? "Spennet kilden oppgir" : "Fra laveste til høyeste år", "wis")];
  if (n.fig === "prikker") return [k("law", one, "dot"), k("ink", "Den midterste i gruppen", "lin"), own ? k("svc", n.own.name, "dot") : null].filter(Boolean);
  return [];
}
/* ---- To take along ---- */
function anaRows(n) {
  if (n.fl) return fRows(n);
  const { Y, X } = n,
    u = (x) => asShown(x.name) + (x.unit && x.unit !== "år" ? " (" + x.unit + ")" : ""),
    who = (r) => [r.code, r.name, r.fylke],
    head = [Y.level === "b" ? "Bydelsnummer" : "Kommunenummer", "Navn", Y.level === "b" ? "By" : "Fylke"],
    hot = (r) => (n.hi.includes(r) ? "Ja" : "");
  if (n.q.mix) {
    const M2 = Y.mix;
    return [
      [...head, "År", ...M2.names.map((t) => t + " (" + M2.unit + ")"), "Sum", "Uthevet"],
      ...n.G.flatMap((r) => (n.x === "tid" ? Y.years : [n.y]).map((y) => [r, y, M2.of(r.code, y)]))
        .filter((q) => q[2])
        .map(([r, y, v]) => [...who(r), y, ...v, add(v), hot(r)]),
    ];
  }
  if (n.x === "tid") {
    const L = n.hi.slice(0, 4),
      F = n.own && anaFan(n.own.code, Y),
      M2 = medSerie(n),
      tr = new Map([[null, trend(M2.map((q) => [q.x, q.q2]), Y)], ...L.map((r) => [r, trend(serie(r, Y), Y)])]),
      ys = [...new Set([...M2.map((q) => q.x), ...[...tr.values()].flatMap((t) => t.map((q) => q.x))])].sort(),
      at = (r, y) => tr.get(r).find((q) => q.x === y);
    return [
      ["År", "Hva tallet er", "Den midterste, " + lower1(u(Y)), "Den midterste halvdelen fra", "Den midterste halvdelen til", ...L.flatMap((r) => [r.name, r.name + ", lavt", r.name + ", høyt"])],
      ...ys.map((y) => {
        const m = M2.find((q) => q.x === y),
          t = at(null, y);
        return [
          y,
          m ? (projected(Y) && y > +Y.years[0] ? "SSBs framskriving" : "Målt") : "Vår framskriving: rett linje, lavt og høyt rommer åtte av ti utfall",
          m?.q2 ?? t?.v,
          m?.q1 ?? t?.lo,
          m?.q3 ?? t?.hi,
          ...L.flatMap((r) => {
            const v = aval(r, Y, y),
              p = at(r, y),
              f = r === n.own && F?.find((q) => q.x === y);
            return [v ?? p?.v, p?.lo ?? f?.lo, p?.hi ?? f?.hi];
          }),
        ];
      }),
    ];
  }
  const ys = Y.years.filter((y) => y !== n.y),
    sp = ANA.span[Y.id];
  return [
    [
      ...head,
      "Innbyggere",
      ...(Y.level === "k" ? ["Størrelse"] : []),
      u(Y) + ", " + n.y,
      ...(X ? [u(X) + ", " + n.xy] : []),
      ...(n.pb ? [asShown(n.pb.name)] : []),
      ...(sp ? ["Spennet hos kilden fra", "Spennet hos kilden til"] : []),
      "Uthevet",
      ...ys.map((y) => shortN(Y) + ", " + y),
    ],
    ...[...n.G]
      .sort((a, b) => (aval(b, Y, n.y) ?? -1e12) - (aval(a, Y, n.y) ?? -1e12))
      .map((r) => [
        ...who(r),
        r.people,
        ...(Y.level === "k" ? [ANASIZE.find(([k]) => r.people < k)[1]] : []),
        aval(r, Y, n.y),
        ...(X ? [aval(r, X, n.xy)] : []),
        ...(n.pb ? [asShown(n.pb.val(r) || "")] : []),
        ...(sp ? sp[r.code] || [null, null] : []),
        hot(r),
        ...ys.map((y) => aval(r, Y, y)),
      ]),
  ];
}
async function anaCsv() {
  const n = anaNow(),
    url = HOMEURL + "#" + (await pack64(forLink(viewNow())[0]));
  saveFile(
    slug(anaTitle(n)).slice(0, 60) + "-" + n.y + ".csv",
    // The numbers come first, so that the first line is the headings. What they are and where they are from stands under them.
    csvOf([
      ...anaRows(n),
      [],
      ["Om filen"],
      ["Analyse", anaTitle(n)],
      ...anaWords(n).map((w) => [w.slice(0, w.indexOf(": ")), w.slice(w.indexOf(": ") + 2)]),
      ...(n.fl ? [] : filterW()).map((w) => ["Filter", w]),
      ["Rapporten på nett", url],
      ["Lastet ned", say(num(new Date().toISOString().slice(0, 10)))],
      ["Kildene ble lest", readOn(A.src).replace(/^Hentet /, "")],
      ...(n.fl ? [...fSrcOf(n).src.map((x) => ["Kilde", ...x]), ...fSrcOf(n).notes.map((t) => ["Om kildene", t])] : [n.Y, n.X].filter(Boolean).map((x) => ["Kilde for " + lower1(shortN(x)), x.src[0], x.src[1], x.note])),
      ...(n.fl && A.mark ? [["Laget av KI", A.mark[1], kiWords(...A.mark.slice(2, 4))]] : []),
      [],
      ["Det tallene viser (regnet ut av siden)"],
      ...(n.fl ? fSays : anaSays)(n).map((t) => ["", t]),
      ["Mer om tallene"],
      ...(n.fl ? fCare : anaCare)(n).map((t) => ["", t]),
      ["Tomme felt", "Kilden har ikke tallet. Det betyr ikke null."],
    ]),
    $("anst"),
  );
}
/* The figure as a file of its own, with its name, its year and its sources in it, and with the colours it has now */
function anaPic() {
  const n = anaNow(),
    from = document.querySelector("#ana svg.anv"),
    to = from.cloneNode(true),
    F = [from, ...from.querySelectorAll("*")],
    w = +from.getAttribute("width"),
    h = +from.getAttribute("height"),
    ink = getComputedStyle($("ana")).color;
  [to, ...to.querySelectorAll("*")].forEach((e, i) => {
    const s = getComputedStyle(F[i]);
    e.setAttribute(
      "style",
      ["fill", "fill-opacity", "stroke", "stroke-width", "stroke-dasharray", "stroke-linejoin", "opacity", "paint-order", "font-size", "font-weight", "transform", "display"]
        .map((p) => p + ":" + s.getPropertyValue(p))
        .join(";"),
    );
    e.removeAttribute("class");
  });
  const words = [...$("anak").querySelectorAll(".lk")].map((e) => e.textContent).join(" · "),
    foot = [words, "Kilde: " + [...new Set((n.fl ? fSrcOf(n).src : [n.Y, n.X].filter(Boolean).map((x) => x.src)).map((x) => x[0]))].join(" og ") + ". Forvaltningstvilling, " + HOMEURL.replace(/^https?:\/\//, "") + "#" + A.id, n.fl && A.mark ? A.mark[0] + ". " + kiWords(...A.mark.slice(2, 4)) + "." : ""].filter(Boolean),
    t = (x, y, s, px, b) => sv("text", { x, y, style: "fill:" + ink + ";font-size:" + px + "px;font-weight:" + (b ? 600 : 400) }, cutW(s, (w * 12) / px)),
    all = sv(
      "svg",
      { xmlns: "http://www.w3.org/2000/svg", width: w + 40, height: h + 76 + foot.length * 18, "font-family": "Inter, system-ui, sans-serif" },
      sv("rect", { width: "100%", height: "100%", style: "fill:" + getComputedStyle($("ana")).backgroundColor }),
      t(20, 30, anaTitle(n), 18, 1),
      t(20, 49, $("anas").textContent, 12),
      sv("g", { transform: "translate(20 62)" }, to),
      foot.map((s, i) => t(20, h + 84 + i * 18, s, 12)),
    );
  saveFile(slug(anaTitle(n)).slice(0, 60) + "-" + n.y + ".svg", new XMLSerializer().serializeToString(all), $("anst"));
}
