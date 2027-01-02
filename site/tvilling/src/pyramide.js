function coneLay(rows, top, sm, jump) {
  const land = !!A.river;
  if (land && !sm) top += 26;
  const money = land && S.money && S.dep === "" && !S.q,
    cx = W / 2,
    D2 = new Map();
  rows.forEach((r) => D2.set(r.dep, (D2.get(r.dep) || 0) + 1));
  const cut = D2.size > 2,
    std = A.order || A.kinds.map((_, i) => i),
    grp = [];
  for (const i of std) {
    const b = rows.filter((r) => r.kind === i);
    if (!b.length) continue;
    const j = A.dept || A.kinds[0][0] !== "Lov" ? -1 : i >= 3 && i <= 5 ? 3 : i,
      L = j === 3 && grp.find((x) => x.j === 3);
    L ? (L.b.push(...b), L.k.push(i)) : grp.push({ b, i, j, k: [i] });
  }
  const full = grp.length === 4 && grp.every((x, q) => x.j === q),
    BB = full
      ? [
          [0.07, 0.36],
          [0.4, 0.76],
          [0.8, 0.88],
          [0.92, 1.1],
        ]
      : (() => {
          const wt = grp.map((x) => Math.sqrt(x.b.length) + 9),
            ws = add(wt),
            room = 1.03 - 0.04 * (grp.length - 1);
          let r = 0.07;
          return wt.map((w) => {
            const a = r,
              b = a + (w / ws) * room;
            r = b + 0.04;
            return [a, b];
          });
        })();
  const TILT = 0.3,
    HI = 1.34,
    head = land ? (sm ? 52 : 58) : 14,
    foot = cut && !sm ? 44 : 12,
    cw = money ? (sm ? W * 0.62 : W * 0.46) : W * 0.84,
    s = Math.max(60, Math.min((H - top - head - foot) / (1.1 * (HI + TILT) - 0.07 * HI), cw / 2 / 1.1)),
    y0 = top + head + Math.max(0, (H - top - head - foot - s * (1.1 * (HI + TILT) - 0.07 * HI)) / 2),
    yr = (r) => y0 + (r - 0.07) * HI * s,
    y1 = yr(1.1),
    half = (y) => clamp((y - y0) / (HI * s) + 0.07, 0.07, 1.1) * s;
  const rank = (d) => {
      const n = d < 0 ? "~" : depName(d),
        i = SIDES.findIndex((o) => n.startsWith(o));
      return i < 0 ? 99 : i;
    },
    S3 = cut ? [...D2].sort((a, b) => rank(a[0]) - rank(b[0])) : [[null, rows.length]],
    am = S3.map(([d]) => (d != null && d >= 0 ? DATA.grant[d] || 0 : 0));
  let part;
  if (cut && add(am) > 0) {
    const W2 = am.map(() => false);
    for (let more = true; more; ) {
      const pool = add(am.map((a, i) => (W2[i] ? 0 : a))) || 1,
        rest = 1 - W2.filter(Boolean).length * LEAST;
      part = am.map((a, i) => (W2[i] ? LEAST : (a / pool) * rest));
      more = false;
      part.forEach((p, i) => {
        if (!W2[i] && p < LEAST - 1e-9) {
          W2[i] = true;
          more = true;
        }
      });
    }
  } else part = S3.map(() => 1 / S3.length);
  let a = 0;
  const sect = S3.map(([d, n], j) => {
      const w = part[j] * Math.PI * 2,
        m = Math.max(1, Math.ceil(w / (Math.PI / 9) - 1e-9)),
        o = { d, n, a, w, m, st: w / m };
      a += w;
      return o;
    }),
    sOf = new Map(sect.map((x) => [x.d, x])),
    folds = sect.flatMap((x) =>
      Array.from({ length: x.m }, (_, k) => ({ s: x, a: x.a + k * x.st, b: x.a + (k + 1) * x.st, edge: k === 0 })),
    );
  cone = { cx, bands: [], tilt: TILT, sect: cut ? sect : [], folds, tiers: [], hits: [], y0, y1, half, s, land: land && !sm, top, sm };
  grp.forEach(({ b, i, k }, q) => {
    const [r0, r1] = BB[q],
      G3 = new Map();
    b.forEach((r) => {
      const d = cut ? r.dep : null;
      (G3.get(d) || G3.set(d, []).get(d)).push(r);
    });
    for (const [d, L] of G3) {
      const x = sOf.get(d),
        n = L.length,
        sp0 = x.w * 0.9,
        R = Math.max(1, Math.min(n, Math.round(((r1 - r0) * 1.25) / Math.sqrt((((r1 * r1 - r0 * r0) / 2) * sp0 * 1.25) / n)))),
        rr = Array.from({ length: R }, (_, l) => r0 + ((r1 - r0) * (l + 0.5)) / R),
        sum = add(rr);
      L.sort((p, z) => p.kind - z.kind || (z.pay?.[0]?.[1] || 0) - (p.pay?.[0]?.[1] || 0) || z.size - p.size);
      let m = 0,
        acc = 0;
      const cell = Math.sqrt(((r1 - r0) / R) * s * 1.25 * ((((sp0 * (r0 + r1)) / 2) * s) / Math.max(1, n / R)));
      rr.forEach((rad, l) => {
        acc += rad;
        const to = l === R - 1 ? n : Math.round((acc / sum) * n),
          c = to - m;
        for (let z = 0; m < to; m++, z++) {
          const th = x.a + x.w * 0.05 + ((z + 0.5) / c) * sp0,
            f = Math.min(x.m - 1, Math.floor((th - x.a) / x.st)),
            mid = x.a + (f + 0.5) * x.st,
            R2 = (rad * s * Math.cos(x.st / 2)) / Math.cos(th - mid),
            r = L[m],
            yy = yr(rad);
          put(
            r,
            cx + R2 * Math.cos(th + spin),
            yy + R2 * TILT * Math.sin(th + spin),
            clamp(cell * 0.27 + (r.size > 150 ? 2.2 : r.size > 60 ? 1.3 : r.size > 15 ? 0.5 : 0), sm ? 0.8 : 1.05, 6.5),
          );
          pos.get(r.id).cone = [R2, yy, th];
        }
      });
    }
    cone.bands.push([yr(r0), r0 * s, yr(r1), r1 * s, A.kinds[i][1]]);
    cone.tiers.push({
      n: full ? LAYN[q] : k.map((z) => (PLUR[A.kinds[z][0]] || A.kinds[z][0]).toLowerCase()).join(" og "),
      c: A.kinds[i][1],
      b: b.map((r) => bornOf(r) ?? -1e9).sort((p, z) => p - z),
      now: b.every((r) => bornOf(r) == null), // no day is known for when they came, so the count is of today, whatever the clock says (issue #1612)
    });
  });
  cone.big = rows
    .filter((r) => r.kind === 0 && (r.size >= 60 || r.pay))
    .sort((p, q) => (q.pay?.[0]?.[1] || 0) - (p.pay?.[0]?.[1] || 0) || q.size - p.size)
    .slice(0, 16);
  if (!calm && jump !== true && coneId !== A.id) {
    coneId = A.id;
    whirl = playing ? 0.5 : 1.2;
  }
  cone.year = land && sm;
  if (cone.land) {
    const E = surf("lovendringer").rows,
      R = clamp(s * 0.24, 38, 78),
      dx = Math.min(clamp(s * 0.95, 172, W * 0.22), money ? W - clamp(W * 0.19, 262, 318) - 34 - cx - R : 1e9),
      /* Counted on a day are only those with a date of their own. The others are counted apart, and said to be without a date. */
      q = (name, D2, x, c) => {
        const L = D2.filter((d) => d != null).sort((p, z) => p - z);
        return { name, L, none: D2.length - L.length, x, y: top + R - 22, R, c };
      };
    cone.wait = [
      q(
        "EU",
        E.filter((r) => r.wait && r.kind === 2).map((r) => r.adopted ?? null),
        cx - dx,
        "law",
      ),
      stortingWait(q, E, cx + dx),
    ];
  }
  if (money) coneMoney(cx, half, top, sm, y0, y1);
}
/* Stortinget's circle holds two things, and says them apart (issue #1308): changes of laws Stortinget has passed that do not apply yet, by the day the act was made,
   and bills it has before it, by the first day it has for them. One row is one law and one act. */
const stortingWait = (q, E, x) => {
    const passed = DATA.coming
        .filter((c) => DATA.docs[c[1]][1] === 0 && (c[0] == null || c[0] > TODAY))
        .map((c) => {
          const m = /(\d{4}-\d\d-\d\d)/.exec(c[2] || "");
          return m ? num(m[1]) : null; // the day the act was made
        }),
      bills = E.filter((r) => r.wait && r.kind === 3).map((r) => r.bill?.ev[0]?.[1] ?? null), // the first day Stortinget has for the bill
      w = q("Stortinget", [...bills, ...passed], x, "dep");
    w.parts = [q("", passed, x, "dep"), q("", bills, x, "dep")];
    return w;
  },
  /* How many of each there are today. The data has only what is waiting now: a bill that was dealt with, or a change that has begun to apply, is not in it. So nothing is
     said of a day before today (issue #1612): null. */
  stortingAt = (w, t) => (t < TODAY - 1 ? null : w.parts.map((p) => p.L.length + p.none)),
  /* The words under the circle: whole when there is room, short when not */
  stortingWords = ([a, b], room, wide) =>
    wide(nf(a) + " endringer er vedtatt, men gjelder ikke ennå") <= room && wide(nf(b) + " forslag er til behandling") <= room
      ? [nf(a) + " endringer er vedtatt, men gjelder ikke ennå", nf(b) + " forslag er til behandling"]
      : [nf(a) + " vedtatt", nf(b) + " forslag"];
/* The state's money: in on the left, out on the right, in the same groups and the same order as on the portal's budget page. A band is as thick as its amount. */
const pctW = (a, b) => {
    const q = b / a - 1;
    return " (" + (q > 0 ? "+" : q < 0 ? "−" : "") + nf(Math.abs(q) * 100, 1) + " %)";
  },
  /* What the year before was, when it was the same thing that was counted */
  before = (r, k) => (k > 0 && r.cut?.[0] !== DATA.money.years[k] ? r.a[k - 1] : null),
  /* billions: one decimal below ten */
  mrd = (v) => nf(v, v < 10 ? 1 : 0),
  // what the money for other countries, and help with housing costs, was before 2023: the names of today hold new schemes from that year
  THEN = { "Ukraina og andre land": "Andre land", "Strøm- og bostøtte": "Bostøtte" };
function coneMoney(cx, half, top, sm, y0, y1) {
  const k = A.riverAt(S.t),
    old = S.t < 0,
    yy4 = DATA.money.years[k];
  for (const side of ["in", "out"]) {
    const L = A.river.filter((x) => x.side === side && x.a[k] > 0),
      sum = add(L, (x) => x.a[k]),
      ys = top + (sm ? 22 : 12),
      av = H - ys - 10,
      lw = side === "in" ? clamp(W * 0.15, 150, 230) : clamp(W * 0.19, 262, 318),
      xo = side === "in" ? (sm ? 4 : lw + 10) : sm ? W - 10 : W - lw - 20,
      slot = sm ? 4 : Math.min(44, (av / L.length) * 0.93),
      high = (z) => add(L, (x) => Math.max(slot, (x.a[k] / sum) * z + (sm ? 2 : 7)));
    let lo = 0,
      hi = av * 1.3;
    for (let q = 0; q < 24; q++) {
      const m = (lo + hi) / 2;
      high(m) > av ? (hi = m) : (lo = m);
    }
    const K = lo,
      span = (y1 - y0) * 0.66;
    let yy = ys,
      c = y0 + (y1 - y0) * 0.31;
    L.forEach((x) => {
      const p = x.a[k] / sum,
        h = Math.max(1.5, p * K),
        room = Math.max(slot, p * K + (sm ? 2 : 7)),
        y = yy + (room - h) / 2,
        ch = p * span,
        m = yy + room / 2;
      ribs.push({
        x,
        side,
        x0: xo,
        y,
        h,
        cy: c,
        ch,
        v: p,
        cx: side === "in" ? cx - half(c + ch / 2) * 0.5 : cx + half(c + ch / 2) * 0.5,
      });
      if (!sm) {
        const X = side === "in" ? xo - 12 : xo + 20,
          al = side === "in" ? "right" : "left",
          b4 = before(x, k) > 0 ? before(x, k) : null,
          now = mrd(x.a[k]),
          t2 = b4 ? mrd(b4) + " → " + now + " mrd." + pctW(b4, x.a[k]) : now + " mrd." + (x.cut?.[0] === yy4 ? " " + x.cut[1] : ""),
          // A figure is never cut: what does not fit is left out whole
          fit = (z) => {
            g.font = "400 " + z + "px system-ui,sans-serif";
            const free = side === "in" ? X - 6 : W - X - 6;
            return [t2, now + " mrd." + (b4 ? pctW(b4, x.a[k]) : ""), now + " mrd.", now].find((t) => g.measureText(t).width <= free) || "";
          },
          pc = nf(p * 100, 1) + " % av alt",
          nm = (yy4 < 2023 && THEN[x.name]) || x.name;
        if (side === "in" && room > 56)
          labels.push(
            { t: nm, x: X, y: m - 13, al, b: 1, z: 14 },
            { t: fit(13), x: X, y: m + 5, al, z: 13 },
            { t: pc, x: X, y: m + 22, al, z: 13, soft: 1 },
          );
        else if (slot >= 28) {
          labels.push({ t: nm, x: X, y: m - 1.5, al, b: 1, z: 13, w: lw - 10 }, { t: fit(12), x: X, y: m + 13, al, z: 12 });
          g.font = "400 12px system-ui,sans-serif";
          const tw = g.measureText(fit(12)).width;
          if (side === "out" && tw + 90 < lw) labels.push({ t: pc, x: X + tw + 10, y: m + 13, al, z: 12, soft: 1 });
        } else {
          const s2 = b4 ? now + pctW(b4, x.a[k]) : now;
          g.font = "400 13px system-ui,sans-serif";
          const tw = g.measureText(s2).width + 8;
          labels.push(
            { t: s2, x: side === "in" ? X : X + lw - 12, y: m + 4.5, al: "right", z: 13, soft: 1 },
            { t: nm, x: side === "in" ? X - tw : X, y: m + 4.5, al, b: 1, z: 13, w: lw - tw - 14 },
          );
        }
      } else if (h > 32)
        labels.push(
          {
            t: x.name
              .replace("Folk betaler direkte", "Folk")
              .replace("Kommuner og fylker", "Kommuner")
              .replace("Politi, Nav og resten av staten", "Resten av staten"),
            x: side === "in" ? 16 : W - 16,
            y: y + 15,
            al: side === "in" ? "left" : "right",
            z: 12,
            b: 1,
            w: W * 0.29,
          },
          { t: mrd(x.a[k]) + " mrd.", x: side === "in" ? 16 : W - 16, y: y + 30, al: side === "in" ? "left" : "right", z: 12 },
        );
      yy += room;
      c += ch;
    });
    const w = (old ? DATA.money.years[0] : yy4) + (sm || lw > 180 ? ", vedtatt" : "");
    labels.push({
      t: (side === "in" ? "Kommer inn " : "Går ut ") + w,
      x: sm ? (side === "in" ? 12 : W - 12) : side === "in" ? xo - 2 : xo + 20 + 31,
      y: sm ? top + 10 : top - 14,
      al: sm ? (side === "in" ? "left" : "right") : side === "in" ? "right" : "left",
      z: sm ? 12 : 14,
      b: 1,
      ki: side === "out",
    });
    if (!sm && old)
      labels.push({
        t: "Første år vi har tall for",
        x: side === "in" ? xo - 2 : xo + 20,
        y: top - 32,
        al: side === "in" ? "right" : "left",
        z: 12,
        soft: 1,
      });
  }
  cone.k = k;
}
/* What is drawn anew for every frame: the sides, the names, the waiting rules, the year and all that moves */
function coneBack(e) {
  const { cx, tilt: T, bands, folds } = cone,
    P = (r, y, th) => [cx + r * Math.cos(th), y + r * T * Math.sin(th)],
    Q = folds.map((f) => ({ f, z: Math.sin((f.a + f.b) / 2 + spin) })).sort((a, b) => a.z - b.z);
  g.globalAlpha = 0.94 * e;
  g.fillStyle = C.stage;
  g.beginPath();
  {
    const R = cone.half(cone.y1) * 0.97,
      q = cone.half(cone.y0);
    g.moveTo(cx - q, cone.y0);
    g.lineTo(cx - R, cone.y1);
    g.ellipse(cx, cone.y1, R, R * T, 0, Math.PI, 0, true);
    g.lineTo(cx + q, cone.y0);
  }
  g.fill();
  for (const front of [0, 1])
    for (const [ya, ra, yb, rb, c] of bands) {
      for (const { f, z } of Q) {
        const on = z > -0.16;
        if (on !== !!front) continue;
        const A1 = P(ra, ya, f.a + spin),
          A2 = P(ra, ya, f.b + spin),
          B2 = P(rb, yb, f.b + spin),
          B1 = P(rb, yb, f.a + spin);
        g.beginPath();
        g.moveTo(...A1);
        g.lineTo(...A2);
        g.lineTo(...B2);
        g.lineTo(...B1);
        g.closePath();
        if (front) {
          g.globalAlpha = 0.93 * e;
          g.fillStyle = C.stage;
          g.fill();
          g.globalAlpha = (0.05 + 0.1 * Math.max(0, z)) * e * (hot?.dep != null && hot.dep === f.s.d ? 2.6 : 1);
          g.fillStyle = C[c];
          g.fill();
        } else {
          g.globalAlpha = 0.03 * e;
          g.fillStyle = C[c];
          g.fill();
        }
        g.globalAlpha = (front ? 0.34 : 0.09) * e;
        g.strokeStyle = C.soft;
        g.lineWidth = 1;
        g.beginPath();
        g.moveTo(...A1);
        g.lineTo(...A2);
        g.moveTo(...B1);
        g.lineTo(...B2);
        if (f.edge && folds.length > 1) {
          g.moveTo(...A1);
          g.lineTo(...B1);
        }
        g.stroke();
      }
    }
  g.globalAlpha = 1;
}
const seen2 = (L, d) => {
  let lo = 0,
    hi = L.length;
  while (lo < hi) {
    const m = (lo + hi) >> 1;
    L[m] <= d ? (lo = m + 1) : (hi = m);
  }
  return lo;
};
/* How many there are of each on the day that is shown, in the heading over the picture */
function coneKey() {
  const n = cone.tiers.map((t) => nf(seen2(t.b, S.t))),
    past = S.t < TODAY - 2,
    k = n.join() + past;
  if (coneKey.k === k && $("say").querySelector(".ck3")) return;
  coneKey.k = k;
  // While it plays only the numbers change: the mark beside them is a button, and one who has reached it stays there
  const L = $("say").querySelectorAll(".ck3 b");
  if (L.length === n.length && coneKey.id === A.id && coneKey.past === past) {
    L.forEach((b, i) => (b.textContent = n[i]));
    return;
  }
  coneKey.id = A.id;
  coneKey.past = past;
  $("say").replaceChildren(
    el("b", {}, "Norge i ett bilde"),
    ribs.length
      ? sayMark("KI har sortert pengene etter hvem de kommer fra og går til. Beløpene er statens egne.", "KI har sortert pengene.")
      : "",
    el(
      "span",
      { class: "ck3" },
      cone.tiers.map((t, i) =>
        el(
          "span",
          {},
          el(
            "i",
            /^(law|reg)$/.test(t.c) ? { class: "pg", style: "color:" + C[t.c] } : { style: "background:" + C[t.c] },
            /^(law|reg)$/.test(t.c) ? "§" : null,
          ),
          el("b", {}, n[i]),
          " " + t.n,
          past && t.now ? " i dag" : null,
        ),
      ),
    ),
  );
}
function coneFront(e) {
  const { cx, tilt: T, sect, half, y1, sm } = cone,
    past = S.t < TODAY - 2,
    Z = Math.round(clamp(cone.s / 15, 13, 18));
  cone.hits = [];
  if (A.river) coneKey();
  if (sect.length && !sm) {
    const R = half(y1),
      used = [];
    g.font = "500 " + Z + "px system-ui,sans-serif";
    for (const s of [...sect].sort((a, b) => b.w - a.w || b.n - a.n)) {
      const m = s.a + s.w / 2 + spin,
        z = Math.sin(m),
        co = Math.cos(m);
      if (z < -0.05) continue;
      const t = depShort(s.d),
        w = g.measureText(t).width,
        x = cx + (R + 13) * co,
        y = y1 + (R + 14) * T * z + Z * 0.8,
        l = co < -0.35 ? x - w * 0.85 : co > 0.35 ? x - w * 0.15 : x - w / 2;
      if (
        l < 4 ||
        l + w > (ribs.length && co > 0 ? W - clamp(W * 0.19, 262, 318) - 26 : W - 4) ||
        y > H - 3 ||
        used.some((u) => l < u[0] + u[2] + 12 && l + w + 12 > u[0] && Math.abs(y - u[1]) < Z + 3)
      )
        continue;
      used.push([l, y, w]);
      g.globalAlpha = clamp((z + 0.05) * 4, 0, 1) * e;
      write(t, l, y, { z: Z, halo: C.stage, b: hot?.dep === s.d });
      g.globalAlpha = 1;
      if (s.d >= 0)
        cone.hits.push([
          l - 4,
          y - Z,
          w + 8,
          Z + 7,
          {
            id: "st" + s.d,
            ghost: 1,
            dep: s.d,
            name:
              depName(s.d) +
              ": " +
              (DATA.grant[s.d] ? nf(DATA.grant[s.d], DATA.grant[s.d] < 10 ? 1 : 0) + bY(" mrd. kr i {Y}. ") : "") +
              nf(s.n) +
              " lover, regler og tjenester. Trykk for detaljer.",
          },
        ]);
    }
    const u2 = [];
    for (const r of cone.big) {
      const p = pos.get(r.id);
      if (!p?.cone || p.z < 0.05 || (bornOf(r) ?? -1e9) > S.t) continue;
      const t = r.name.split(" – ")[0],
        l = p.x + p.r + 7;
      g.font = "600 " + Z + "px system-ui,sans-serif";
      const w = g.measureText(t).width;
      if (
        u2.some((q) => Math.abs(p.y - q[1]) < Z + 4 && l < q[0] + q[2] && l + w > q[0]) ||
        cone.wait?.some((q) => l < q.x + q.R && l + w > q.x - q.R - 6 && p.y < q.y + q.R + 64)
      )
        continue;
      u2.push([l, p.y, w]);
      g.globalAlpha = clamp((p.z - 0.05) * 5, 0, 1) * e;
      parSign(p.x, p.y, p.r * 3.5 + 5, C.ink);
      write(t, l, p.y + Z * 0.34, { z: Z, b: 1, halo: C.stage });
      g.globalAlpha = 1;
      cone.hits.push([p.x - 6, p.y - Z * 0.7, w + p.r + 16, Z * 1.4, r]);
      if (u2.length > 4) break;
    }
  }
  const N = String(new Date(T0 + S.t * 864e5).getUTCFullYear());
  if (cone.year) write(N, cx, cone.y0 - 12, { al: "center", b: 1, z: 26, halo: C.stage });
  if (cone.wait) {
    write(N, cx, cone.y0 - 16, { al: "center", b: 1, z: Math.round(clamp(cone.s / 9, 22, 34)), halo: C.stage });
    const tt = playing ? Math.min(S.t, figures.t ?? S.t) : S.t,
      eu = euAt(S.from, tt),
      early = yearOf(S.t) < euFrom();
    for (const q of cone.wait) {
      const isE = q.name === "EU",
        n0 = isE ? seen2(q.L, num(eu.w0 + "-01-01") - 1) : 0, // those from before the period stay faint, and are not counted
        past = !isE && !stortingAt(q, tt),
        n = past ? 0 : seen2(q.L, tt),
        R = isE ? q.R - 9 : q.R,
        c = (R / Math.sqrt(q.L.length)) * 0.98;
      for (const [on, al] of [
        [1, 0.95],
        [0, 0.16],
      ]) {
        g.globalAlpha = al * e;
        for (let k = on ? n0 : 0; k < (on ? n : q.L.length); k++) {
          if (!on && k >= n0 && k < n) continue;
          const d = c * Math.sqrt(k + 0.5),
            a = k * G + spin * 0.25;
          parSign(q.x + d * Math.cos(a), q.y + d * Math.sin(a), c * 1.75, C.dep);
        }
      }
      g.globalAlpha = e;
      if (isE) {
        const all = euAt(S.from, S.to),
          T2 = all.both + all.w || 1,
          p0 = -Math.PI / 2,
          a1 = p0 + ((early ? 0 : eu.both) / T2) * Math.PI * 2,
          a2 = a1 + (eu.w / T2) * Math.PI * 2;
        g.lineWidth = 6;
        g.strokeStyle = C.line;
        g.beginPath();
        g.arc(q.x, q.y, q.R - 1, 0, 7);
        g.stroke();
        g.strokeStyle = C.guide; // the two parts are over the same years, those from euFrom() on
        g.beginPath();
        g.arc(q.x, q.y, q.R - 1, p0, a1);
        g.stroke();
        if (eu.w && !early) {
          g.strokeStyle = C.dep;
          g.beginPath();
          g.arc(q.x, q.y, q.R - 1, a1 + 0.02, Math.max(a1 + 0.03, a2));
          g.stroke();
        }
      }
      g.globalAlpha = 1;
      write(q.name, q.x, q.y + q.R + 20, { al: "center", b: 1, z: Z });
      if (isE) {
        write(nf(eu.n) + " nevnt i norsk regel", q.x, q.y + q.R + 38, { al: "center", z: 13, b: 1, c: "guide" });
        write(early ? "resten sjekket fra " + euFrom() : nf(eu.w) + " ikke nevnt" + (eu.y0 < eu.w0 ? " (fra " + eu.w0 + ")" : ""), q.x, q.y + q.R + 55, {
          al: "center",
          z: early ? 12 : 13,
          b: !early,
          c: early ? null : "dep",
          soft: early,
        });
      } else {
        g.font = "700 13px system-ui,sans-serif";
        const [w1, w2] = past ? ["Vi har bare det", "som venter i dag"] : stortingWords(stortingAt(q, tt), q.R * 2 + 40, (t) => g.measureText(t).width);
        write(w1, q.x, q.y + q.R + 38, { al: "center", z: past ? 12 : 13, b: !past, c: past ? null : "dep", soft: past });
        write(w2, q.x, q.y + q.R + 55, { al: "center", z: past ? 12 : 13, b: !past, soft: past });
      }
      if (isE && q.none) write(nf(q.none) + " uten dato", q.x, q.y + q.R + 71, { al: "center", z: 12, soft: 1 });
      cone.hits.push([
        q.x - q.R,
        q.y - q.R,
        q.R * 2,
        q.R * 2 + 42,
        {
          id: "wait" + q.name,
          ghost: 1,
          to: "lovendringer",
          name: isE
            ? "EU: " +
              nf(eu.n) +
              " regler fra " +
              yearsW(eu.y0, eu.y1) +
              " er nevnt i en norsk lov eller forskrift. " +
              (early
                ? "Hvilke som ikke er nevnt, har vi bare sjekket fra " + euFrom() + "."
                : nf(eu.w) +
                  " regler fra " +
                  yearsW(eu.w0, eu.y1) +
                  " er ikke nevnt i noen norsk regel ennå" +
                  (eu.w === DATA.eu.length ? ". For " + nf(DATA.euj) + " av dem fant vi en beslutning i EØS-komiteen. For resten vet vi ikke om de skal gjelde i Norge" : "") +
                  ". Ringen viser bare reglene fra " +
                  yearsW(eu.w0, eu.y1) +
                  ".") +
              " Trykk for detaljer."
            : past
              ? "Stortinget: Vi har bare det som venter i dag, ikke det som ventet på denne dagen. Trykk for detaljer."
              : "Stortinget: " +
              (([a, b]) =>
                nf(a) + " lovendringer er vedtatt, men gjelder ikke ennå, og " + nf(b) + " forslag er til behandling i dag.")(stortingAt(q, tt)) +
              " En rad er én lov og én endringslov." +
              (q.parts[0].none ? " For " + nf(q.parts[0].none) + " vet vi ikke hvilken dag loven ble vedtatt." : "") +
              (q.parts[1].none ? " For " + nf(q.parts[1].none) + " av forslagene har Stortinget ingen dag." : "") +
              " Trykk for detaljer.",
        },
      ]);
    }
  }
  if (playing) coneFly();
  if (ribs.length) coneLights();
}
/* The changes on their way in: a sample, so that the eye can follow */
/* The day within the year is not in the data, so a year's rules are spread evenly over it */
const euIn = () => {
  if (euIn.L || !ORG?.ef) return euIn.L || [];
  const L = [];
  for (const y in ORG.ef) {
    const P = ORG.ef[y],
      a = num(y + "-01-01"),
      b = Math.min(num(y + "-12-31"), TODAY),
      o = P.map((p, i) => [(i * 7919) % 104729, p]).sort((u, v) => u[0] - v[0]);
    o.forEach(([, p], i) => L.push([a + ((i + 0.5) / o.length) * (b - a), p[0], p[1]]));
  }
  return (euIn.L = L.sort((a, b) => a[0] - b[0]));
};
function coneFly() {
  const F = (coneFly.F ||= [
      ...DATA.changes,
      ...DATA.coming.filter((c) => c[0] != null && c[0] > TODAY - 2).map((c) => [c[0], c[1], c[2], DATA.docs[c[1]][1] === 0 ? 0 : 1]),
    ].sort((a, b) => a[0] - b[0])),
    w = ((S.to - S.from) / 16) * 1.3,
    now = S.tf ?? S.t,
    a = lowB(F, now),
    z = lowB(F, now + w),
    all = lowB(F, S.to) - lowB(F, S.from),
    st = Math.max(1, Math.round(all / (16 / 1.3) / 130));
  const E = euIn(),
    ea = lowB(E, now),
    ez = lowB(E, now + w),
    se = Math.max(1, Math.round((lowB(E, S.to) - lowB(E, S.from)) / (16 / 1.3) / 110));
  for (let ii = a + ea - ez; ii < z; ii++) {
    const eu = ii < a,
      i = eu ? ii - a + ez : ii;
    if (eu ? i % se : i % st) continue;
    const c = eu ? [E[i][0], E[i][1], "", 2] : F[i],
      p = pos.get("d" + c[1]);
    if (!p?.cone || p.a < 0.2) continue;
    const t = clamp(1 - (c[0] - now) / w, 0, 1),
      o = c[3],
      q = o === 2 ? cone.wait?.[0] : o === 0 ? cone.wait?.[1] : null,
      j = ((i * 7919) % 97) / 97;
    let x0, y0, k;
    if (q) {
      x0 = q.x + (j - 0.5) * q.R;
      y0 = q.y + (((i * 104729) % 89) / 89 - 0.5) * q.R * 1.1;
      k = eu ? "guide" : q.c;
    } else {
      const R = cone.half(cone.y1) + 34,
        th = p.cone[2] + spin;
      x0 = cone.cx + R * Math.cos(th);
      y0 = cone.y1 + R * cone.tilt * Math.sin(th) + 26;
      k = "reg";
    }
    const mx = (x0 + p.x) / 2,
      my = Math.min(y0, p.y) - (q ? 0 : 26) - j * 30,
      at = (u) => {
        const v = 1 - u;
        return [v * v * x0 + 2 * v * u * mx + u * u * p.x, v * v * y0 + 2 * v * u * my + u * u * p.y];
      },
      [x, y] = at(t),
      [xb, yb] = at(Math.max(0, t - 0.1)),
      g2 = g.createLinearGradient(xb, yb, x, y);
    g2.addColorStop(0, rgba(C[k], 0));
    g2.addColorStop(1, rgba(C[k], 0.9));
    g.strokeStyle = g2;
    g.lineWidth = 1.7;
    g.beginPath();
    g.moveTo(xb, yb);
    g.lineTo(x, y);
    g.stroke();
    parSign(x, y, 10, C.shine);
    if (t > 0.93) {
      g.strokeStyle = rgba(C[k], (1 - t) * 12);
      g.lineWidth = 1.5;
      g.beginPath();
      g.arc(p.x, p.y, p.r + 3 + (t - 0.93) * 110, 0, 7);
      g.stroke();
    }
  }
}
const lowB = (F, d) => {
  let lo = 0,
    hi = F.length;
  while (lo < hi) {
    const m = (lo + hi) >> 1;
    F[m][0] < d ? (lo = m + 1) : (hi = m);
  }
  return lo;
};
/* The money moves too: lights along each band, more where there is more money */
let coin = [];
function coneLights() {
  if (calm || (!playing && !coin.length)) return;
  const now = performance.now(),
    dt = Math.min(0.05, (now - (coneLights.t || now)) / 1000);
  coneLights.t = now;
  if (playing)
    for (const s of ["in", "out"])
      if (coin.length < (W < 620 ? 110 : 200)) {
        let c = Math.random();
        const L = ribs.filter((b) => b.side === s),
          b = L.find((q) => (c -= q.v) <= 0);
        if (b) coin.push([b.x.id, 0, Math.random(), 0.24 + Math.random() * 0.16]);
      }
  const R = new Map(ribs.map((b) => [b.x.id, b]));
  coin = coin.filter((p) => (p[1] += p[3] * dt) < 1 && R.has(p[0]));
  for (const side of ["in", "out"]) {
    const P = [];
    for (const [id, t0, s] of coin) {
      const b = R.get(id);
      if (b.side !== side) continue;
      const t = side === "in" ? t0 : 1 - t0,
        xa = b.x0 + (side === "in" ? 10 : 0),
        xb = b.cx,
        m = (xa + xb) / 2,
        u = 1 - t,
        x = u * u * u * xa + 3 * u * u * t * m + 3 * u * t * t * m + t * t * t * xb,
        ya = b.y + b.h * s,
        yb = b.cy + b.ch * s;
      P.push([x, u * u * u * ya + 3 * u * u * t * ya + 3 * u * t * t * yb + t * t * t * yb, Math.sin(t * Math.PI), t0 * 9 + s * 7]);
    }
    const R0 = W < 620 ? 3 : 4.2;
    for (const [x, y, z, q] of P) {
      g.globalAlpha = clamp(z * 3, 0, 1);
      coinSign(x, y, R0 + z * (W < 620 ? 1.2 : 2.6), Math.cos(q));
    }
  }
  g.globalAlpha = 1;
}
/* ---- Time runs by itself, in a loop, until the reader stops it. It waits while a window is open, and it never starts for those who have asked for less motion. ---- */
let held = !!window.__hold;
const onScreen = (e) => {
  const r = e.getBoundingClientRect();
  return r.bottom > 0 && r.top < innerHeight;
};
function autoplay() {
  if (calm || held || (A.notime && !A.clk) || (A.yearly && A.yearly.length < 2) || S.to <= S.from) return;
  if (A.id !== "tvillingen" || A.clk === "life") return; // the years ahead run when the reader starts them
  if (innerWidth < 761 && !onScreen($("time"))) return; // figures that change by themselves, with «Pause» two screens down (issue #1327)
  S.t = S.tf = S.from;
  playing = true;
  last = 0;
  timed = 0;
  wake();
}
const busy = () => document.querySelector("#tab:hover,#tab:focus-within,#rail:focus-within,[popover]:popover-open"),
  STILL = ["groups", "bars", "pyramid", "tree", "who", "bills"];
function tick(now) {
  const m = A.views[S.view][1];
  if (A.only || S.only === "lit") narrow();
  else {
    figures();
    if (m === "pyramid") {
      const k = A.river ? A.riverAt(S.t) + (S.t < 0 ? -1 : 0) : 0;
      if (cone && A.river && k !== cone.kk) {
        cone.kk = k;
        moneyOnlyLay();
      }
    } else if (!(STILL.includes(m) && !A.weight && !A.measures)) layout();
    if (A.yearly && !busy() && now - (tick.t || 0) > 1300) {
      tick.t = now;
      sorted();
      table();
    }
    hist();
    mark();
  }
}
function moneyOnlyLay() {
  labels = [];
  ribs = [];
  const sm = W < 620;
  if (A.river && S.money && S.dep === "" && !S.q) coneMoney(cone.cx, cone.half, cone.top, sm, cone.y0, cone.y1);
  cone.kk = A.riverAt(S.t) + (S.t < 0 ? -1 : 0);
}
/* A thin row of bars over the slider: how much changed, and when */
function axis() {
  const X = $("tix"),
    y0 = year2(S.from),
    y1 = year2(S.to),
    k = [S.from, S.to, X.clientWidth].join();
  if (axis.k === k) return;
  axis.k = k;
  const w = X.clientWidth,
    n = S.to - S.from,
    L = [];
  // Figures that come once a year are marked with years, however short the span is.
  if (n < 800 && !A.yearly) {
    for (let y = y0; y <= y1; y++)
      for (let m = 0; m < 12; m++) {
        const d = num(y + "-" + String(m + 1).padStart(2, "0") + "-01");
        if (d >= S.from && d <= S.to)
          L.push([d, m ? ["", "feb", "mar", "apr", "mai", "jun", "jul", "aug", "sep", "okt", "nov", "des"][m] : String(y), !m]);
      }
  } else {
    const st = [1, 2, 5, 10, 20].find((q) => ((y1 - y0) / q) * 52 < w) || 20;
    for (let y = Math.ceil(y0 / st) * st; y <= y1; y += st) {
      const d = num(y + (A.yearly ? "-12-31" : "-01-01"));
      if (d >= S.from && d <= S.to) L.push([d, String(y), 1]);
    }
  }
  X.replaceChildren(
    ...L.map(([d, s, b]) => el("span", { class: b ? "y" : "", style: "left:" + (((d - S.from) / n) * 100).toFixed(2) + "%" }, s)),
  );
}
const year2 = (t) => new Date(T0 + t * 864e5).getUTCFullYear();
function mini() {
  axis();
  const c = $("mini"),
    w = c.clientWidth,
    h = c.clientHeight;
  c.hidden = !!A.notime && !A.clk;
  if (c.hidden || !w) return;
  const D9 = window.devicePixelRatio || 1,
    px = (v) => Math.round(v * D9),
    yl = !!A.yearly,
    src = A.only ? base : vis,
    span = S.to - S.from || 1,
    key = [A.id, src.length, S.from, S.to, S.dep, S.q, [...S.kinds].join(), w, yl].join("|"),
    PW = px(3),
    BW = Math.max(1, px(2)),
    n = Math.max(1, Math.floor(px(w) / PW));
  if (mini.k !== key) {
    mini.k = key;
    const B = Array.from({ length: n }, () => ({}));
    if (!yl)
      for (const r of src)
        for (const d of r.hits)
          if (d >= S.from && d <= S.to) {
            const b = B[Math.min(n - 1, Math.floor(((d - S.from) / (span + 1)) * n))];
            b[r.color] = (b[r.color] || 0) + 1;
          }
    mini.B = B;
    mini.mx = Math.max(1, ...B.map((b) => add(Object.values(b))));
    mini.T = [];
    for (let y = yearOf(S.from); y <= yearOf(S.to); y++) {
      if (yl) {
        const d = num(y + "-12-31");
        if (d >= S.from && d <= S.to) mini.T.push([d, 1]);
        continue;
      }
      const q = span < 800 ? 1 : span < 4200 ? 3 : 0;
      for (let m = 0; m < 12; m += q || 12) {
        const d = num(y + "-" + String(m + 1).padStart(2, "0") + "-01");
        if (d >= S.from && d <= S.to) mini.T.push([d, m === 0]);
      }
    }
  }
  const g2 = c.getContext("2d"),
    X = px(w),
    Y = px(h);
  if (c.width !== X || c.height !== Y) {
    c.width = X;
    c.height = Y;
  }
  g2.setTransform(1, 0, 0, 1, 0, 0);
  g2.clearRect(0, 0, X, Y);
  const ax = Y - px(7),
    one = Math.max(1, px(1)),
    at = clamp((S.t - S.from) / span, 0, 1),
    mx = Math.round(at * (X - one));
  g2.fillStyle = C.soft;
  for (const [d, big] of mini.T) {
    g2.globalAlpha = big ? 0.75 : 0.32;
    g2.fillRect(Math.round(((d - S.from) / span) * (X - one)), ax, one, big ? px(6) : px(3));
  }
  if (!yl) {
    const top = ax - px(3);
    mini.B.forEach((b, i) => {
      const all = add(Object.values(b));
      if (!all) return;
      g2.globalAlpha = i * PW <= mx ? 1 : 0.26;
      let y = ax;
      const H = Math.max(one, Math.round(Math.sqrt(all / mini.mx) * top));
      let k = 0;
      for (const [cl, v] of Object.entries(b)) {
        k += v;
        const y2 = ax - Math.round((k / all) * H);
        g2.fillStyle = C[cl] || C.accent;
        g2.fillRect(i * PW, y2, BW, y - y2);
        y = y2;
      }
    });
  }
  g2.globalAlpha = 0.4;
  g2.fillStyle = C.soft;
  g2.fillRect(0, ax, X, one);
  g2.globalAlpha = 1;
  g2.fillStyle = C.accent;
  g2.fillRect(0, ax, mx, Math.max(one, px(yl ? 2 : 1)));
  const mw = Math.max(one, px(1.5)),
    x0 = clamp(mx - Math.floor(mw / 2), 0, X - mw),
    hw = px(4);
  g2.fillStyle = C.ink;
  g2.fillRect(x0, 0, mw, ax + px(3));
  const cx = clamp(mx, hw, X - hw);
  g2.beginPath();
  g2.moveTo(cx - hw, 0);
  g2.lineTo(cx + hw, 0);
  g2.lineTo(cx + hw, px(3));
  g2.lineTo(mx, px(8));
  g2.lineTo(cx - hw, px(3));
  g2.closePath();
  g2.fill();
}
function detail() {
  if (isAna() && ANA.key) requestAnimationFrame(anaDraw); // what is pressed or let go is shown in the figure too, and the figure fits beside the details
  if ((A.id === "min" || A.alt) && sel && !osel) return;
  $("db").replaceChildren(
    ...(osel
      ? lagBody(osel)
      : sel
        ? body(sel).filter(Boolean)
        : A.dept
          ? deptCard()
          : [el("p", { class: "soft" }, "Velg en prikk i bildet eller en rad i tabellen.")]),
  );
}
/* ---- The file for AI: the rows, and what a reader of them must know ---- */
function refText() {
  const q = [...new Set([...S.over].flatMap((k) => ov(k)[4]))].filter((k) => REF?.[k]);
  return q.length
    ? "\n\n## Tall som hører til kartlagene\n" +
        q
          .map((k) => {
            const x = REF[k];
            return (
              "### " +
              x.name +
              " (" +
              x.unit +
              ")\nKilde: " +
              x.src[0] +
              ", " +
              x.src[1] +
              (x.last - x.y < x.v.length - 1 ? ". Årene etter " + x.last + " er en prognose fra kilden." : "") +
              "\n" +
              x.v
                .map((v, i) => (v == null ? null : x.y + i + ": " + v))
                .filter(Boolean)
                .join("; ")
            );
          })
          .join("\n\n")
    : "";
}
/* A heading or a row that is copied out says in words who filled it, for the sign does not come with it */
const BYAI = " (laget av KI, ikke validert)",
  prOn = (c, rows) => c.pr && (!c.prIf || rows.some(c.prIf)),
  headW = (c, rows) => c.h + (c.ki ? BYAI : prOn(c, rows) ? " (funnet av et program, ikke validert)" : "");
/* A spreadsheet takes the number raw, so that Excel can count with it, and its heading says the unit the table writes beside it (issue #1321).
   u: the unit of the value the sheet writes, or a function that gives it. us: what the raw value is multiplied by to be in that unit (a share into per cent).
   uw: [heading, (row) => word] for a word the table writes beside the number, such as «inn» or a group of users; it gets a column of its own after the number. */
const colUnit = (c) => (typeof c.u === "function" ? c.u() : c.u) || "",
  headU = (c, rows) => {
    const u = colUnit(c);
    return headW(u && !c.h.toLowerCase().includes(u.toLowerCase()) ? { ...c, h: c.h + ", " + u } : c, rows);
  };
/* The address of a row that a program can read: our own page for a law or a regulation needs a script, and the one under les/ does not. */
const openLink = (r) => {
  const u = r.links?.find(Boolean) || "",
    m = /#(lov|forskrift)\/([\d-]+)$/.exec(u),
    d = DATA.docs[(r.o || r).i],
    s = /#service-type\/service_type%3A([\w-]+)$/.exec(u) || (!u && d?.[1] === 3 && /^service_type:([\w-]+)$/.exec(d[4]));
  return m ? LES + (m[1] === "lov" ? "law-" : "forskrift-") + m[2] : s ? LES.replace("dokument/", "tjeneste/") + s[1] : u;
};
function context() {
  const V = shownCols()
      .map((i) => A.cols[i])
      .filter((c) => c !== SOURCE),
    L = checked.size ? A.rows.filter((r) => checked.has(r.id)) : tabRows(),
    cell = (x) =>
      String(x ?? "")
        .replace(/\|/g, "/")
        .replace(/\s+/g, " "),
    f = chosen(L),
    T = V.filter(tipOf);
  return [
    A.id,
    "# " +
      A.name +
      ": " +
      A.title +
      "\n\nHentet fra forvaltningstvilling.no. " +
      readOn(A.src) +
      "\n\n## Utvalget\n" +
      f.map((x) => "- " + x.join(": ")).join("\n") +
      "\n\n## Kilder og forbehold\n" +
      A.src +
      "\n- Det KI har foreslått eller sortert, er laget av språkmodeller (" +
      MIXED +
      ") og ikke validert av et menneske.\n- Tomme felt og «–» betyr at kilden ikke sier det eller at det ikke gjelder raden, ikke at det er null. 0 i en telling betyr at vi ikke har funnet noen i dataene våre, ikke at det ikke finnes noen." +
      refText() +
      (T.length ? "\n\n## Kolonnene\n" + T.map((c) => "- " + headW(c, L) + ": " + cell(tipOf(c))).join("\n") : "") +
      "\n\n## Rader\n| Navn | " +
      V.map((c) => headW(c, L))
        .concat("Lenke")
        .join(" | ") +
      " |\n|" +
      " --- |".repeat(V.length + 2) +
      "\n" +
      L.map(
        (r) =>
          "| " +
          [r.name + (r.ai && !A.mark ? BYAI : ""), ...V.map((c) => (c.zero && c.v(r) === 0 ? 0 : c.f ? c.f(r) : c.v(r))), openLink(r)].map(cell).join(" | ") +
          " |",
      ).join("\n") +
      "\n",
    L.length,
  ];
}
/* What the reader has chosen, and when, for both files (issue #1322): the period where the surface has one, the filters, the figure on the map and the rows. */
function chosen(L) {
  // Rows ticked by hand are what they are, whatever the filters are now. A choice in the picture is named, and the count says it (issue #1323).
  const hand = checked.size > 0,
    pk = !hand && pkNow()?.ids;
  return [
    ["Lastet ned", say(num(new Date().toISOString().slice(0, 10)))],
    // A surface without a timeline has no period: its rows are as they stand now, and the day of the download is said on its own line.
    // A surface that goes by the year says the years.
    // Where the picture runs through years to come, the rows still go by the surface's own days.
    ...(A.notime && !A.clk ? [] : [["Periode", A.yearly && A.yr && ownP() === S ? A.yr(S.from) + " til " + A.yr(S.t) : say(ownP().from) + " til " + say(ownP().t)]]),
    ...(hand
      ? []
      : [
          ["Departement", S.dep === "" ? "alle" : depName(+S.dep)],
          ["Typer", [...S.kinds].map((i) => A.kinds[i][0]).join(", ")],
          ["Søk", S.q || "ingen"],
          ...A.cols
            .filter((c) => !c.role || (c.role === "dep" && S.dep === "") || c.role === "area")
            .map((c) => [c, fOf(c)])
            .filter((x) => x[1])
            .map(([c, f]) => ["Filter på " + c.h.toLowerCase(), f.in ? f.in.join(", ") : fWords(c, f)]),
        ]),
    ...(pk ? [["Fra bildet", PK.w]] : []),
    ...(A.measures
      ? [["Tallet på kartet", A.measure().name + ", " + iso(S.t).slice(0, 4) + ". " + A.measure().note + " Kilde: " + A.measure().src[0]]]
      : []),
    ...(hand ? [] : focus()).map((a) => [
      "Forslag fra KI som er fulgt opp (ikke validert)",
      a.name(actOf(a)) + ". " + a.fact(actOf(a)) + " KI foreslår: " + a.ask,
    ]),
    ...(A.mark ? [["Hele flaten", A.mark[1] + " " + kiWords(A.mark[2] || undefined, A.mark[3])]] : []),
    ["Rader", nf(L.length) + (hand ? ", valgt for hånd" : pk ? ", utvalget fra bildet" : ", hele utvalget")],
  ];
}
/* What a column says of itself in its heading's tip: what it is, the year and the table. A column whose figure changes with the choice says it from that. */
const tipOf = (c) => (c.ft ? c.ft() : typeof c.tip === "string" && c.tip ? c.tip : null);
/* ---- Views with a name, and views to share. A view is what the reader has chosen: filters, columns, order, picture and period. It is kept in this browser, and it can be sent as a link. ---- */
const HOMEURL = location.href.split("#")[0],
  FKEYS = ["kinds", "dep", "area", "q", "only", "place", "city", "cf", "focus"],
  surfN = (id) => PART[partOf(id)] || surf(id)?.name || id;
const pack64 = async (o) => {
    const z = new Blob([JSON.stringify(o)]).stream().pipeThrough(new CompressionStream("deflate-raw")),
      b = new Uint8Array(await new Response(z).arrayBuffer());
    let s = "";
    for (const x of b) s += String.fromCharCode(x);
    return "v-" + btoa(s).replace(/=+$/, "").replace(/\+/g, "-0").replace(/\//g, "-1");
  },
  unpack64 = async (t) => {
    const m = /v-((?:[A-Za-z0-9]|-[01])+)/.exec(t);
    if (!m) throw 0;
    const b = atob(m[1].replace(/-0/g, "+").replace(/-1/g, "/")),
      z = new Blob([Uint8Array.from(b, (c) => c.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream("deflate-raw")),
      s = await new Response(z).text();
    if (s.length > 2e5) throw 0;
    const o = JSON.parse(s);
    if (!o || typeof o !== "object" || typeof o.i !== "string" || !o.s || typeof o.s !== "object") throw 0;
    return o;
  },
  /* The surfaces that are loaded late (the journey, the workbench, the simplifications) are made first, then the view is checked against them.
     A fresh browser has none of them yet (issue #1391). */
  viewGate = async (o) => {
    if (o.i === EASY) await readyEasy();
    if (o.i === LAND) await readyLand();
    if (o.i === "borgerreisen") await lifeGate();
    if (isImp(o.i)) await impGate(o.i);
    if (!(kOk(o) || surf(o.i))) throw 0;
    return o;
  },
  /* A view of Min kommune names its kommune or kommuner by number, so that it is the same for whoever opens it (issue #1301) */
  kOk = (o) =>
    o.i === "min" &&
    Array.isArray(o.k) &&
    o.k.length > 0 &&
    o.k.length <= MAXK &&
    o.k.every((c) => typeof c === "string" && komAt(c) >= 0),
  /* What a link can carry: at most LINKMAX ticked rows. Without them it does not ask for "Bare de valgte", which would give the receiver an
     empty table (issue #1301). The second is what the sender is told. A saved view stays in the browser and keeps them all. */
  LINKMAX = 150,
  forLink = (o) => {
    const t = o.s?.ticked || [],
      q = { ...o, s: { ...o.s } };
    let say = "";
    if (t.length > LINKMAX) {
      delete q.s.ticked;
      say = "Du har valgt " + nf(t.length) + " rader. En lenke kan ha " + LINKMAX + ", så den viser alle radene som passer med filtrene.";
    }
    if (q.s.only === "checked" && !q.s.ticked?.length) delete q.s.only;
    return [q, say];
  };
function viewNow(only) {
  const s = snapV(),
    o = { i: A.id, s: {} };
  for (const [k, v] of Object.entries(s)) {
    if (only && (!FKEYS.includes(k) || (k === "only" && v === "checked"))) continue;
    if (
      v == null ||
      v === "" ||
      v === false ||
      (Array.isArray(v) && !v.length && k !== "kinds") ||
      (typeof v === "object" && !Array.isArray(v) && !Object.keys(v).length)
    )
      continue;
    o.s[k] = v;
  }
  if (!only) {
    if (s.kinds.length === A.kinds.length) delete o.s.kinds;
    if (A.sim) o.sim = store.sim;
    o.s.money = s.money;
  } else o.f = 1;
  if (A.id === "min" && minAt) o.k = minAt.split(",");
  // A report names the kommuner that stand out in it, so that the receiver sees the same ones (analyse.js)
  if (!only && isAna() && A.id === "kommune") {
    const L = anaNow().hi.map((r) => r.id);
    if (L.length) o.s.hl = L;
    o.s.th = qOf().id;
  }
  /* The life event chosen in the picture of Borgerreisen (issue #1391). The part of the journey gives viewNow.ev when it comes (reise-rom.js). */
  const e = !only && A.id === "borgerreisen" && viewNow.ev?.now();
  if (e) o.e = e;
  /* What was pressed in the picture, when it is a ministry or a service (issue #1323). Other choices in a picture do not follow the link, and the share menu says so. */
  const pk = pkNow();
  if (pk?.ids && pk.how) o.p = pk.how;
  return o;
}
/* A choice in the picture that a link or a saved view cannot carry */
const pkGone = () => !!(pkNow()?.ids && !PK.how);
/* noPk: leave out the choice in the picture, for a link it does not follow */
const filterW = (noPk) =>
    [
      ...fltOn().map(([k, v]) => FN[k] + ": " + v.map((x) => fW(k, x)).join(", ")),
      ...A.cols
        .map((c) => [c, fOf(c)])
        .filter((x) => x[1])
        .map(([c, f]) => c.h + ": " + (f.in ? f.in.join(", ") : fWords(c, f))),
      S.q ? "Søk: " + S.q : null,
      S.place ? "Kommune: " + (DATA.kom.rows.find((r) => r[0] === S.place)?.[1] || S.place) : null,
      S.only === "lit" ? "Endret i perioden" : null,
      noPk ? null : pkW(),
      ...focus().map((a) => "KI-hypotese: " + a.name(actOf(a))),
    ].filter(Boolean),
  autoName = () => {
    const w = filterW()
      .map((x) => x.replace(/^[^:]+: /, ""))
      .join(", ");
    return (isAna() ? anaTitle() : w || A.views[S.view][0]).slice(0, 60);
  };
function toast(...n) {
  let t = $("toast");
  if (!t) {
    t = el("div", { id: "toast", role: "status" });
    document.body.append(t);
  }
  t.replaceChildren(...n);
  t.className = "on";
  clearTimeout(toast.t);
  toast.t = setTimeout(() => (toast.stay ? t.replaceChildren(...toast.stay) : (t.className = "")), 9000);
}
/* A file that did not come leaves surfaces out, so the message stays until the reader closes it (issue #1328). Other messages give way to it again. */
function sayLost() {
  const close = () => {
    toast.stay = null;
    $("toast").className = "";
  };
  sayLost.was = true;
  toast.stay = ["Noe av innholdet kom ikke fram. Last siden på nytt.", el("button", { type: "button", onclick: close }, "Lukk")];
  toast(...toast.stay);
}
async function copy(text, done) {
  try {
    await navigator.clipboard.writeText(text);
    toast(done);
  } catch {
    const a = el("textarea", { class: "f", rows: 6, readonly: "", "aria-label": "Tekst å kopiere" });
    a.value = text;
    $("dlg").className = "";
    $("dlg").replaceChildren(
      el("h2", {}, "Kopier dette"),
      el("p", {}, "Nettleseren lot oss ikke kopiere. Merk teksten og kopier den selv."),
      a,
      el("div", { class: "acts" }, el("button", { type: "button", class: "btn", onclick: () => $("dlg").close() }, "Lukk")),
    );
    $("dlg").showModal();
    a.select();
  }
}
async function share(o0, name, words, n) {
  const [o, say] = forLink(o0),
    code = await pack64(o),
    url = HOMEURL + "#" + code,
    where = surfN(o.i) + (kOk(o) ? ": " + nameOf(o.k) : o.e && viewNow.ev?.name(o.e) ? ": " + viewNow.ev.name(o.e) : "");
  await copy(
    [
      name ? name + " (" + where + ")" : where,
      words.length ? words.join("; ") : null,
      n != null && o.s.only === o0.s.only && !say ? nf(n) + " rader i Forvaltningstvilling" : null,
      url,
    ]
      .filter(Boolean)
      .join("\n"),
    (say ? say + " " : "") + "Kopiert. Lim den inn i Teams, Slack eller en e-post.",
  );
}
/* Put a view on. What the reader had is kept, so that it can be brought back. */
function putView(o, name, mine) {
  const id = o.i,
    was = store.s[id],
    sim = store.sim;
  if (A.id === id && !o.f) keep.now?.();
  store.s[id] = o.f
    ? {
        ...(A.id === id ? snapV() : was || {}),
        kinds: surf(id).kinds.map((k) => k[0]),
        dep: "",
        area: "",
        q: "",
        only: "",
        place: "",
        city: "",
        cf: {},
        focus: [],
        ...o.s,
      }
    : { ...o.s };
  if (o.sim)
    store.sim = {
      plan: String(o.sim.plan || "base"),
      world: String(o.sim.world || ""),
      event: String(o.sim.event || ""),
      mine: o.sim.mine ? String(o.sim.mine) : null,
    };
  CTX = ctx0();
  if (kOk(o) && o.k.length === 1) CTX.place = o.k[0];
  for (const k of WK4) {
    const v = store.s[id][k];
    if (v && (k !== "place" || komAt(v) >= 0) && (k !== "org" || orgAt(v) >= 0)) CTX[k] = v;
  }
  {
    const n = NAV.find((q) => q[1].includes(partOf(id)))?.[0],
      f = store.s[id].flt,
      ok = {};
    if (n) {
      if (Array.isArray(f?.fylke) && !f.sted) f.sted = f.fylke.map((x) => "f:" + x);
      for (const k of FG[n] || []) if (Array.isArray(f?.[k]) && f[k].length) ok[k] = f[k].map(String).slice(0, 60);
      (store.flt ||= {})[n] = ok;
      if (!Object.keys(ok).length) delete store.flt[n];
    }
  }
  if (id === "borgerreisen" && typeof o.e === "string") viewNow.ev?.want(o.e);
  // The choice in the picture is made when the table of the surface is drawn (issue #1323)
  PKW = o.p && typeof o.p === "object" && !Array.isArray(o.p) ? { a: id, p: o.p } : null;
  putView.hold = 1;
  open.shared = 1;
  (async () => {
    if (id === "min") {
      /* The kommune of the link, without touching the one the receiver has chosen: "Angre" brings that back */
      if (kOk(o)) {
        if (o.k.length > 1) await putMany(o.k);
        else {
          await putMin(o.k[0]);
          minName();
        }
      } else if (surf("min")?.codes && !store.lock) await putMany(places());
      else await readyMin();
    }
    if (location.hash.slice(1) === id) open(id);
    else location.hash = id;
  })();
  toast(
    mine ? "Du ser «" + name + "»." : "Du ser en visning noen har delt med deg" + (kOk(o) ? ": " + nameOf(o.k) : "") + ".",
    ...(mine
      ? []
      : [
          el(
            "button",
            {
              type: "button",
              onclick: () => {
                $("vwb").click();
                setTimeout(() => $("vname")?.focus(), 60);
              },
            },
            "Lagre den",
          ),
        ]),
    el(
      "button",
      {
        type: "button",
        onclick: async () => {
          if (was) store.s[id] = was;
          else delete store.s[id];
          store.sim = sim;
          if (kOk(o)) {
            CTX = ctx0();
            if (minAt !== (store.lock || "")) await putMin("");
            if (store.lock) {
              await putMin(store.lock);
              minName();
            } else await readyMin();
          }
          open(surf(id) ? id : "kommune", !was);
          toast("Du er tilbake der du var.");
        },
      },
      "Angre",
    ),
  );
}
async function route() {
  const h = location.hash.slice(1);
  if (h.startsWith("v-")) {
    try {
      const o = await viewGate(await unpack64(h));
      if (!A) open(o.i);
      putView(o);
    } catch {
      open("tvillingen");
      toast("Lenken til visningen virker ikke. Be om å få den på nytt.");
    }
  } else if (h === "min" && !surf("min")) {
    /* Min kommune is the reader's own choice; the address alone does not say which kommune (issue #1301) */
    history.replaceState(null, "", "#kommune");
    open("kommune");
    toast("Velg en kommune, så ser du det som gjelder den.");
  } else {
    if (h === EASY) await readyEasy();
    if (h === LAND) await readyLand();
    if (h === "borgerreisen") await lifeGate();
    if (isImp(h) && !(await impGate(h))) return void (location.hash = h.startsWith("sak-") && IMPROVE ? "forbedring" : "tvillingen");
    open(h);
  }
}
/* ---- the menus ---- */
function viewsMenu() {
  const L = (store.views ||= []),
    p = $("vwp"),
    nm = el("input", { class: "f", id: "vname", maxlength: "60", "aria-label": "Navn på visningen", value: autoName() }),
    save = () => {
      const n = nm.value.trim();
      if (!n) return nm.focus();
      const o = { n, ...viewNow(), w: filterW(pkGone()).slice(0, 6) },
        i = L.findIndex((x) => x.n === n && x.i === A.id);
      i < 0 ? L.unshift(o) : (L[i] = o);
      keep();
      viewsMenu();
      toast(i < 0 ? "Lagret i denne nettleseren." : "Oppdatert.");
    },
    paste = el("input", {
      class: "f",
      "aria-label": "Lenke eller kode til en delt visning",
      placeholder: "Lim inn lenken her",
      oninput: async (e) => {
        try {
          const o = await viewGate(await unpack64(e.target.value));
          p.hidePopover();
          putView(o);
        } catch {
          er.hidden = !e.target.value;
        }
      },
    }),
    er = el("p", { class: "soft", hidden: "" }, "Dette ser ikke ut som en delt visning.");
  nm.addEventListener("keydown", (e) => e.key === "Enter" && save());
  p.replaceChildren(
    el("div", { class: "mh" }, el("b", {}, "Lagre det du ser nå")),
    el(
      "div",
      { class: "sv" },
      nm,
      el(
        "span",
        { class: "tipb" },
        el("button", { type: "button", class: "pri", onclick: save, "aria-describedby": "savet" }, "Lagre"),
        el(
          "span",
          { class: "tipt", id: "savet", role: "tooltip" },
          "Visningen lagres bare i nettleseren du bruker nå. Bytter du nettleser eller maskin, eller sletter nettleserdata, er den borte. Bruk Del hvis du vil ta vare på den et annet sted.",
        ),
      ),
    ),
    el("div", { class: "mh" }, el("b", {}, "Dine visninger")),
    L.length
      ? el(
          "div",
          { class: "opts" },
          L.map((o, i) =>
            el(
              "div",
              { class: "vw" },
              el(
                "button",
                {
                  type: "button",
                  class: "go",
                  onclick: () => {
                    p.hidePopover();
                    putView(o, o.n, 1);
                  },
                },
                el("b", {}, o.n),
                el("small", {}, [surfN(o.i), ...(o.w || []).map((w) => w.replace(/^[^:]+: /, ""))].join(" · ")),
              ),
              el(
                "button",
                {
                  type: "button",
                  "aria-label": "Del " + o.n,
                  title: "Kopier lenke",
                  onclick: () => {
                    const { n, w, ...q } = o;
                    share(q, n, w || []);
                  },
                },
                ico("link", 16),
              ),
              el(
                "button",
                {
                  type: "button",
                  "aria-label": "Slett " + o.n,
                  title: "Slett",
                  onclick: () => {
                    L.splice(i, 1);
                    keep();
                    viewsMenu();
                    toast(
                      "Slettet «" + o.n + "».",
                      el(
                        "button",
                        {
                          type: "button",
                          onclick: () => {
                            L.splice(i, 0, o);
                            keep();
                            viewsMenu();
                            toast("Hentet tilbake.");
                          },
                        },
                        "Angre",
                      ),
                    );
                  },
                },
                ico("x", 16),
              ),
            ),
          ),
        )
      : el("p", { class: "soft pad" }, "Du har ikke lagret noen ennå. De blir bare i denne nettleseren."),
    el("div", { class: "mh" }, el("b", {}, "Åpne en delt visning")),
    paste,
    er,
  );
}
function shareMenu() {
  const p = $("shp"),
    b = (ic, t, s, f) =>
      el(
        "button",
        {
          type: "button",
          class: "big2",
          onclick: () => {
            p.hidePopover();
            f();
          },
        },
        ico(ic, 20),
        el("span", {}, el("b", {}, t), el("small", {}, s)),
      );
  /* The count and the words are those the receiver will see: with the choice in the picture when the link carries it, without it when not (issue #1323) */
  const gone = pkGone(),
    n = gone ? vis.length : tabRows().length;
  p.replaceChildren(
    isAna()
      ? b("link", "Del rapporten", A.id === "kommune" ? "Y-aksen, X-aksen, året, figuren og kommunene som er uthevet" : "Y-aksen, X-aksen, fargene, figuren og filtrene", () => share(viewNow(), anaTitle(), anaWords(), null))
      : b("link", "Del visningen", "Filtre, kolonner, bilde og periode", () => share(viewNow(), "", filterW(gone), n)),
    b("filter", "Del bare filtrene", "Mottakeren beholder sine egne kolonner", () => share(viewNow(1), "", filterW(gone), S.only === "checked" ? null : n)),
    ...(gone
      ? [
          el(
            "p",
            { class: "soft pad" },
            "Det du valgte i bildet («" + PK.w + "») følger ikke med lenken. Mottakeren ser alle " + nf(vis.length) + " radene som passer med filtrene.",
          ),
        ]
      : []),
    el("p", { class: "soft pad" }, "Lenken blir kopiert. Lim den inn i Teams, Slack eller en e-post."),
  );
}
for (const [id, f, at] of [
  ["vwp", viewsMenu, "vwb"],
  ["shp", shareMenu, "shb"],
]) {
  $(id).addEventListener("beforetoggle", (e) => {
    if (e.newState === "open") f();
  });
  $(id).addEventListener("toggle", (e) => {
    if (e.newState === "open") near2($(id), $(at));
  });
}
/* ---- everything in the view, for a chat with an AI or for a spreadsheet ---- */
function folkTable() {
  if (!(isFolk() || isFM()) || !FOLK || FOLK.wait) return "";
  const { P, name } = folkNow(),
    Y = [0, Math.min(P.length - 1, clamp(+A.yr(S.t) - P[0].y, 0, 99)), P.length - 1].filter((x, i, a) => a.indexOf(x) === i);
  return (
    "\n\n## Folk og tjenester i bildet: " +
    name +
    "\nHver alder bruker tjenestene som hele landet gjør i dag. " +
    (A.sim ? "Folketallet følger valgene i SIM Norge. " : "Folketallet er SSBs framskriving, hovedalternativet. ") +
    "KI har valgt regnemåten. " +
    kiWords() +
    ".\n\n| Tjeneste | Én koster i året, kroner | " +
    Y.map((i) => "Brukere " + P[i].y + " | Kroner " + P[i].y).join(" | ") +
    " |\n|" +
    " --- |".repeat(2 + Y.length * 2) +
    "\n" +
    P[0].rows
      .map(
        (q, j) =>
          "| " +
          [q.v.n, q.v.one, ...Y.flatMap((i) => [Math.round(P[i].rows[j].n), Math.round(P[i].rows[j].n * q.v.one)])].join(" | ") +
          " |",
      )
      .join("\n")
  );
}
/* The columns the reader has chosen, in their order, as in the file for AI (issue #1321). A row of a kommune or a bydel also has its number, as text. */
function sheet() {
  const V = shownCols().map((i) => A.cols[i]),
    L = checked.size ? A.rows.filter((r) => checked.has(r.id)) : tabRows(),
    place = L.some((r) => r.code && (r.level === "k" || r.level === "b")),
    q = (x) => {
      let s = String(x ?? "");
      if (/^[=+\-@\t]/.test(s) && !/^-?[\d.,]+$/.test(s)) s = "'" + s;
      return /[;\x22\n]/.test(s) ? '"' + s.replaceAll('"', '""') + '"' : s;
    },
    val2 = (c, r) => {
      const v = c.v(r);
      /* Where the table shows no figure but a word, the sheet writes that word, and nothing for «–»: the value behind it may be a stand-in for sorting */
      const w = c.f && typeof v === "number" && c.t !== "day" && !(c.zero && v === 0) ? String(c.f(r)) : ""; // a count of nought is a count (#1322)
      if (w && !/\d/.test(w)) return w === "–" ? "" : w;
      return c.t === "day" && typeof v === "number"
        ? iso(v)
        : typeof v === "number"
          ? String(c.us ? +(v * c.us).toPrecision(12) : v).replace(".", ",")
          : c.f && v == null
            ? ""
            : v;
    },
    word = (c, r) => {
      const v = c.v(r);
      return v == null || v === "–" ? "" : c.uw[1](r) || "";
    };
  return (
    "\ufeff" +
    [
      [
        "Navn",
        ...(place ? [L.some((r) => r.level === "b") ? "Kommune- eller bydelsnummer" : "Kommunenummer"] : []),
        ...V.flatMap((c) => [headU(c, L), ...(c.uw ? [headW({ ...c, h: c.uw[0] }, L)] : [])]),
        "Lenke",
      ],
      ...L.map((r) => [
        r.name + (r.ai && !A.mark ? BYAI : ""),
        ...(place ? [r.level === "k" || r.level === "b" ? String(r.code ?? "") : ""] : []),
        ...V.flatMap((c) => [c === SOURCE ? srcName(r.links?.[1] || r.links?.[0] || "") : val2(c, r), ...(c.uw ? [word(c, r)] : [])]),
        r.links?.find(Boolean) || "",
      ]),
      ...(A.mark
        ? [[A.mark[1] + " " + kiWords(A.mark[2] || undefined, A.mark[3])]]
        : V.some((c) => c.ki) || L.some((r) => r.ai)
          ? [["Det som er merket KI: " + kiWords(WHEN, MIXED)]]
          : []),
      // Under the rows, after an empty line, so that a spreadsheet still reads the first line as the headings (issue #1322)
      [],
      ["Om filen"],
      ["Flate", surfN(A.id) + ": " + A.title],
      ["Adresse", HOMEURL + "#" + A.id],
      ["Hentet", readOn(A.src) || "Vi mangler dato for når opplysningene ble hentet."],
      ...chosen(L),
      ["Kilder", A.src],
      ...(V.some(tipOf) ? [[], ["Kolonnene"], ...V.filter(tipOf).map((c) => [headU(c, L), tipOf(c)])] : []),
    ]
      .map((l) => l.map(q).join(";"))
      .join("\r\n")
  );
}
/* ---- The panes: drag the line between two of them, or use the arrow keys. Double-click puts it back. The sizes hold for every surface, and are kept in this browser. ---- */
const PANE = {
    hr: ["--rw", "rail", 1, 300, () => innerWidth * 0.4],
    hd: ["--dw", "det", -1, 240, () => innerWidth * 0.45],
    hl: ["--tl", "time", 1, 150, () => innerHeight * 0.4],
    ht: ["--th", "tab", -1, 110, () => innerHeight - 50 - (size("hl") || 116) - 120],
  },
  root = document.documentElement.style,
  flat = (id) => PANE[id][0] === "--rw" || PANE[id][0] === "--dw",
  size = (id) => {
    const b = $(PANE[id][1]).getBoundingClientRect();
    return flat(id) ? b.width : b.height;
  };
let kept = {};
try {
  kept = JSON.parse(localStorage.getItem("lovgraf.tvilling-ruter")) || {};
} catch {}
function resize(id, v) {
  const [n, , , min, max] = PANE[id];
  if (v === null) {
    root.removeProperty(n);
    delete kept[id];
  } else {
    v = Math.round(clamp(v, min, Math.max(min, max())));
    root.setProperty(n, v + "px");
    kept[id] = v;
  }
  said(id);
  try {
    localStorage.setItem("lovgraf.tvilling-ruter", JSON.stringify(kept));
  } catch {}
}
const said = (id) => {
  const g = $(id);
  g.setAttribute("aria-valuemin", PANE[id][3]);
  g.setAttribute("aria-valuemax", Math.round(PANE[id][4]()));
  g.setAttribute("aria-valuenow", Math.round(Math.max(PANE[id][3], size(id))));
};
for (const id of Object.keys(PANE)) {
  const e = $(id),
    dir = PANE[id][2];
  if (kept[id]) resize(id, kept[id]);
  said(id);
  let from = null;
  e.title = "Dra for å endre størrelsen. Dobbeltklikk for å sette den tilbake.";
  e.addEventListener("pointerdown", (ev) => {
    e.setPointerCapture(ev.pointerId);
    from = [flat(id) ? ev.clientX : ev.clientY, size(id)];
    e.classList.add("on");
    document.body.classList.add("drag");
  });
  e.addEventListener("pointermove", (ev) => {
    if (from) resize(id, from[1] + dir * ((flat(id) ? ev.clientX : ev.clientY) - from[0]));
  });
  for (const n of ["pointerup", "pointercancel"])
    e.addEventListener(n, () => {
      from = null;
      e.classList.remove("on");
      document.body.classList.remove("drag");
    });
  e.addEventListener("dblclick", () => resize(id, null));
  e.addEventListener("keydown", (ev) => {
    const d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[ev.key];
    if (d && /Left|Right/.test(ev.key) === flat(id)) {
      ev.preventDefault();
      resize(id, size(id) + dir * d * 24);
    } else if (ev.key === "Home") {
      ev.preventDefault();
      resize(id, null);
    }
  });
}
addEventListener("resize", () => {
  for (const id of Object.keys(kept)) resize(id, kept[id]);
});
/* ---- Hands on ---- */
const near = (e) => {
  const b = pic.getBoundingClientRect(),
    x = e.clientX - b.left,
    y = e.clientY - b.top;
  if (cone && A.views[S.view][1] === "pyramid") {
    const h = cone.hits.find((h) => x >= h[0] && x <= h[0] + h[2] && y >= h[1] && y <= h[1] + h[3]);
    if (h) return h[4];
  }
  if (far()) return onMap(x, y);
  if (isX()) {
    const h = hitsX.find((h) => x >= h[0] && x <= h[0] + h[2] && y >= h[1] && y <= h[1] + h[3]);
    return h ? h[4] : null;
  }
  if (isFolk()) {
    const h = folkHits.find((h) => x >= h[0] && x <= h[0] + h[2] && y >= h[1] && y <= h[1] + h[3]);
    if (!h) return null;
    const o = h[4]();
    return { id: "folk", ghost: 1, lag: o, name: o.name + ": " + o.facts[0][1] + (A.views[S.view][1] === "rooms" ? " av tusen" : "") };
  }
  let m = null,
    d = 1e9;
  for (const p of pos.values())
    if (p.a > 0.4 && p.row) {
      const q = p.bar ? Math.max(Math.abs(p.x - x) - p.bar[0] / 2, Math.abs(p.y - y) - p.bar[1] / 2) : Math.hypot(p.x - x, p.y - y) - p.r;
      if (q < d) {
        d = q;
        m = p.row;
      }
    }
  if (d < 7) return m;
  for (const r of ribs)
    if (
      x > Math.min(r.x0, r.cx) - 150 &&
      x < Math.max(r.x0, r.cx) + 150 &&
      y >= r.y - 2 &&
      y <= r.y + Math.max(r.h, 14) &&
      (r.side === "in" ? x < r.x0 + 60 : x > r.x0 - 60)
    )
      return r.x;
  if (isStack()) return stackAt(x, y);
  return null;
};
pic.addEventListener("pointermove", (e) => {
  const r = near(e);
  pic.style.cursor = r ? "pointer" : "";
  if (
    r !== hot &&
    !(r?.id === "folk" && hot?.id === "folk" && r.name === hot.name) &&
    !(r && hot && r.ghost && r.id === hot.id && r.name === hot.name)
  ) {
    hot = r;
    wake();
  }
  const t = $("tip");
  t.hidden = !r;
  if (r) {
    t.textContent = r.name + (r.level && !r.ghost ? ": " + GEO().fmt(GEO().val(r)) : "");
    const b = pic.getBoundingClientRect();
    t.style.left = clamp(e.clientX - b.left + 14, 4, Math.max(4, W - 310)) + "px";
    t.style.top = clamp(e.clientY - b.top + 16, 4, H - 60) + "px";
  }
});
pic.addEventListener("pointerleave", () => {
  hot = null;
  $("tip").hidden = true;
  wake();
});
let pan = null,
  moved = false;
const F2 = new Map();
pic.style.touchAction = "pan-y";
pic.addEventListener("pointerdown", (e) => {
  if (e.pointerType === "touch") F2.set(e.pointerId, [e.clientX, e.clientY]);
});
pic.addEventListener("pointermove", (e) => {
  if (!F2.has(e.pointerId)) return;
  if (F2.size === 2 && far() && cam) {
    const o = [...F2.values()].map((v) => [...v]);
    F2.set(e.pointerId, [e.clientX, e.clientY]);
    const n = [...F2.values()],
      b = pic.getBoundingClientRect(),
      d = (q) => Math.hypot(q[0][0] - q[1][0], q[0][1] - q[1][1]),
      c = (q) => [(q[0][0] + q[1][0]) / 2 - b.left, (q[0][1] + q[1][1]) / 2 - b.top],
      a = c(o),
      z = c(n);
    moved = true;
    goal = null;
    const f = d(n) / (d(o) || 1),
      k = clamp(cam.k * f, 2e-4, 0.5),
      r = k / cam.k;
    cam = { k, x: z[0] - (a[0] - cam.x) * r, y: z[1] - (a[1] - cam.y) * r };
    wake();
  } else F2.set(e.pointerId, [e.clientX, e.clientY]);
});
for (const n of ["pointerup", "pointercancel"]) pic.addEventListener(n, (e) => F2.delete(e.pointerId));
pic.addEventListener("pointerdown", (e) => {
  moved = false;
  if (far() && cam && e.pointerType === "mouse") {
    pan = [e.clientX, e.clientY, (goal || cam).x, (goal || cam).y];
    pic.setPointerCapture(e.pointerId);
  }
});
pic.addEventListener("pointermove", (e) => {
  if (!pan) return;
  const dx = e.clientX - pan[0],
    dy = e.clientY - pan[1];
  if (Math.hypot(dx, dy) > 4) moved = true;
  if (moved) {
    goal = { k: (goal || cam).k, x: pan[2] + dx, y: pan[3] + dy };
    cam = { ...goal };
    wake();
  }
});
for (const n of ["pointerup", "pointercancel"]) pic.addEventListener(n, () => (pan = null));
pic.addEventListener("pointerdown", (e) => {
  if (cone && !far() && e.pointerType !== "touch") {
    turn = [e.clientX, spin, 0];
    pic.setPointerCapture(e.pointerId);
  }
});
pic.addEventListener("pointermove", (e) => {
  if (!turn || !cone) return;
  const d = e.clientX - turn[0];
  if (Math.abs(d) > 4) moved = true;
  if (moved) {
    spin = turn[1] - d * 0.006;
    whirl = 0;
    $("tip").hidden = true;
    wake();
  }
});
for (const n of ["pointerup", "pointercancel"])
  pic.addEventListener(n, () => {
    if (turn && moved) setTimeout(() => (moved = false), 0);
    turn = null;
  });
pic.addEventListener(
  "wheel",
  (e) => {
    if (!far() || !cam) return;
    e.preventDefault();
    const b = pic.getBoundingClientRect();
    zoom(Math.exp(-e.deltaY * 0.0016), e.clientX - b.left, e.clientY - b.top);
  },
  { passive: false },
);
$("lagp").addEventListener("toggle", (e) => {
  if (e.newState !== "open") return;
  const b = $("lagb").getBoundingClientRect(),
    p = $("lagp");
  p.style.left = clamp(b.right - p.offsetWidth, 8, Math.max(8, innerWidth - p.offsetWidth - 8)) + "px";
  p.style.maxHeight = Math.max(240, innerHeight - b.bottom - 20) + "px";
  p.style.top = Math.min(b.bottom + 6, innerHeight - Math.min(p.offsetHeight, innerHeight - b.bottom - 20) - 8) + "px";
});
$("zin").onclick = () => zoom(1.7);
$("zout").onclick = () => zoom(1 / 1.7);
$("zall").onclick = () => {
  if (sel?.level) choose(sel);
  else if (S.place) {
    S.place = "";
    apply();
    act();
  } else frameTo(false, true);
};
pic.addEventListener("click", (e) => {
  if (moved) {
    moved = false;
    return;
  }
  const r = near(e);
  pkFrom(r);
  if (isStack() && r && !r.ghost) {
    if (LN2.card || A.only) openWin(r);
    else choose(r);
    return;
  }
  if (r?.ghost && String(r.id).startsWith("wait")) openWin({ t: "wait", k: String(r.id).slice(4) });
  else if (r?.to && r.ghost) location.hash = r.to;
  else if (r?.pickw) pickWho(r.pickw);
  else if (r?.win) openWin(r.win);
  else if (r?.pick) choose(r.pick);
  else if (r?.dep != null && String(r.id).startsWith("st") && r.ghost) openWin({ t: "dept", k: r.dep });
  else if (r?.lag) pickLag(r.lag);
  else if (r?.fy) {
    const b = r.fy.b,
      p = 30000;
    goal = fitCam([b[0] - p, b[1] - p, b[2] + p, b[3] + p]);
    if (calm) cam = { ...goal };
    wake();
  } else if (r?.tile != null) {
    S.kinds = new Set([r.tile]);
    hot = null;
    $("tip").hidden = true;
    rail();
    apply();
  } else if (r && !r.ghost) choose(r);
});
pic.addEventListener("keydown", (e) => {
  if (far() && cam && !e.altKey) {
    const mv = { ArrowRight: [-90, 0], ArrowLeft: [90, 0], ArrowUp: [0, 90], ArrowDown: [0, -90] }[e.key];
    if (mv) {
      e.preventDefault();
      const c = goal || cam;
      goal = { k: c.k, x: c.x + mv[0], y: c.y + mv[1] };
      if (calm) cam = { ...goal };
      wake();
      return;
    }
    if (e.key === "+" || e.key === "-") {
      e.preventDefault();
      zoom(e.key === "+" ? 1.5 : 1 / 1.5);
      return;
    }
  }
  const by = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
  if (e.key === "Escape") {
    if (sel) choose(sel);
  } else if (by && vis.length) {
    e.preventDefault();
    const i = vis.indexOf(sel),
      n = vis[(i + by + vis.length) % vis.length];
    sel = null;
    choose(n);
  }
});
let grab = null;
const at = (e) => TX()[3](e.clientX - ln.getBoundingClientRect().left);
ln.addEventListener("pointerdown", (e) => {
  ln.setPointerCapture(e.pointerId);
  const d = at(e);
  if (d > S.from && d < S.to && (S.from > A.min || S.to < A.max)) grab = { d, a: S.from, b: S.to };
  else {
    const k = Math.abs(d - S.from) < Math.abs(d - S.to) ? 0 : 1;
    grab = { k };
    k ? setTime(S.from, d) : setTime(d, S.to);
  }
});
ln.addEventListener("pointermove", (e) => {
  if (!grab) return;
  const d = at(e);
  if (grab.k === 0) setTime(d, S.to);
  else if (grab.k === 1) setTime(S.from, d);
  else {
    const m = clamp(d - grab.d, A.min - grab.a, A.max - grab.b);
    setTime(grab.a + m, grab.b + m);
  }
});
for (const n of ["pointerup", "pointercancel"]) ln.addEventListener(n, () => (grab = null));
for (const [id, k] of [
  ["h0", 0],
  ["h1", 1],
]) {
  const b = $(id),
    go = (d) => (k ? setTime(S.from, d) : setTime(d, S.to));
  let on = false;
  b.addEventListener("pointerdown", (e) => {
    b.setPointerCapture(e.pointerId);
    on = true;
  });
  b.addEventListener("pointermove", (e) => on && go(at(e)));
  for (const n of ["pointerup", "pointercancel"]) b.addEventListener(n, () => (on = false));
  b.addEventListener("keydown", (e) => {
    const st = A.yearly ? 366 : e.shiftKey ? 365 : 30,
      v = { ArrowRight: st, ArrowUp: st, ArrowLeft: -st, ArrowDown: -st, Home: -1e6, End: 1e6 }[e.key];
    if (!v) return;
    e.preventDefault();
    go(clamp((k ? S.to : S.from) + v, k ? S.from + 1 : A.min, k ? A.max : S.to - 1));
  });
}
$("run").addEventListener("input", (e) => {
  let d = +e.target.value;
  if (A.yearly) {
    const L = A.yearly.map((y) => num(y + "-12-31")).filter((x) => x >= S.from && x <= S.to),
      i = L.indexOf(S.t);
    d =
      Math.abs(d - S.t) === 1 && i >= 0
        ? L[clamp(i + Math.sign(d - S.t), 0, L.length - 1)]
        : L.sort((a, c) => Math.abs(a - d) - Math.abs(c - d))[0];
  }
  playing = false;
  S.t = d;
  S.tf = null;
  hist();
  mark();
  clearTimeout(openTime.t);
  openTime.t = setTimeout(() => narrow(), 30);
});
$("tb").onclick = () => openTime($("tid").hidden);
$("vp").addEventListener("toggle", (e) => {
  if (e.newState !== "open") return;
  const b = $("vb").getBoundingClientRect(),
    p = $("vp");
  p.style.left = clamp(b.right - p.offsetWidth, 8, innerWidth - p.offsetWidth - 8) + "px";
  p.style.top = Math.max(8, Math.min(b.bottom + 6, innerHeight - p.offsetHeight - 8)) + "px";
});
$("spp").addEventListener("toggle", (e) => {
  if (e.newState !== "open") return;
  const b = $("spb").getBoundingClientRect(),
    p = $("spp");
  p.style.left = clamp(b.left + b.width / 2 - p.offsetWidth / 2, 8, innerWidth - p.offsetWidth - 8) + "px";
  p.style.top = b.bottom + 6 + "px";
});
$("play").onclick = () => {
  playing = !playing;
  held = !playing;
  if (playing) {
    if (S.t >= S.to) S.t = S.from;
    S.tf = S.t;
    last = 0;
    narrow();
  } else settle();
  wake();
};
$("hva").onclick = () =>
  $("rail").offsetWidth < 9 || $("app").matches(".full,.norail")
    ? suggest()
    : $("act").scrollIntoView({ block: "start", behavior: calm ? "auto" : "smooth" });
$("loop").onclick = () => {
  S.loop = !S.loop;
  keep();
  $("loop").setAttribute("aria-pressed", S.loop);
};
$("full").onclick = () => {
  const on = $("app").classList.toggle("full");
  sign2($("full"), on ? "min" : "full", on ? "Avslutt fullskjerm" : "Fullskjerm");
  try {
    on ? document.documentElement.requestFullscreen?.().catch(() => {}) : document.fullscreenElement && document.exitFullscreen();
  } catch {}
  wake();
};
addEventListener("fullscreenchange", () => {
  if (!document.fullscreenElement && $("app").classList.contains("full")) {
    $("app").classList.remove("full");
    sign2($("full"), "full", "Fullskjerm");
    wake();
  }
});
/* By the keys: the details take the focus when they open, Escape shuts them and goes back to the row */
for (const id of ["det", "rows"])
  $(id).addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || !sel || e.defaultPrevented) return;
    const k = sel.id;
    $("dx").click();
    ($("rows").querySelector('tr[data-id="' + CSS.escape(k) + '"] .nm button') || $("rows")).focus({ preventScroll: true });
  });
$("dx").onclick = () => (osel ? pickLag(osel.k === "oil" ? { oil: OS.rows.find((r) => r.name === osel.name) } : osel) : sel && choose(sel));
sign2($("full"), "full", "Fullskjerm");
function paint() {
  const i = el("i");
  document.body.append(i);
  for (const n of [
    "ink",
    "soft",
    "line",
    "stage",
    "accent",
    "law",
    "reg",
    "guide",
    "svc",
    "form",
    "sol",
    "in",
    "out",
    "mute",
    "m0",
    "m1",
    "m2",
    "m3",
    "m4",
    "m5",
    "sea",
    "flood",
    "slide",
    "surge",
    "clay",
    "panel",
    "near",
    "land",
    "relief",
    "ice",
    "coast",
    "oil",
    "gas",
    "co2",
    "l1",
    "l2",
    "l3",
    "hydro",
    "wind",
    "grid",
    "farm",
    "fish",
    "spawn",
    "min",
    "right",
    "zone",
    "gear",
    "met",
    "imi",
    "nat",
    "dep",
    "skole",
    "bhg",
    "brann",
    "tilf",
    "kabel",
  ]) {
    i.style.color = "var(--" + n + ")";
    C[n] = getComputedStyle(i).color;
  }
  i.style.color = "light-dark(#0b192c,#fff)";
  C.shine = getComputedStyle(i).color;
  i.remove();
  stamp++;
  if (A) {
    hist();
    wake();
  }
}
/* A drawing has as many points as the screen has where it stands, so that the browser never stretches it: a screen at 125 % too */
const FITD = new Map(),
  dots = (c) => FITD.get(c) || [Math.round(c.clientWidth * DPR), Math.round(c.clientHeight * DPR)];
const fit = new ResizeObserver((E) => {
  const was = DPR;
  DPR = Math.min(innerWidth < 761 ? 2 : 4, devicePixelRatio || 1);
  for (const e of E) {
    const b = e.devicePixelContentBoxSize?.[0];
    if (b && Math.abs(b.inlineSize - e.target.clientWidth * DPR) < 2) FITD.set(e.target, [b.inlineSize, b.blockSize]);
    else FITD.delete(e.target);
  }
  const a = pic.clientWidth,
    b = pic.clientHeight,
    c = ln.clientWidth,
    d = ln.clientHeight;
  if (c !== LW || d !== LH || was !== DPR) {
    LW = c;
    LH = d;
    [ln.width, ln.height] = dots(ln);
    if (A) hist();
  }
  if (a !== W || b !== H || was !== DPR) {
    if (A && a !== W) mini(); // fewer years where there is less room
    W = a;
    H = b;
    [pic.width, pic.height] = dots(pic);
    if (A) layout(true);
  }
});
/* ---- The surfaces: Tvillingen, Borgerreisen, Lovverk, Tjenester, Departement, Kommune and SIM Norge. A surface may have parts. Every part is a surface to the
   frame, so each keeps its own choices. ---- */
const NAV = [
    ["Tvillingen", ["tvillingen", "landet"]],
    ["Borgerreisen", ["borgerreisen"]],
    ["Lovverk", ["lover", "lovendringer", "stortinget", "forbedring", "feil", "forenkling", "prototyper", "lovlab"]],
    ["Tjenester", ["tjenester", "skjemaer", "losninger"]],
    ["Forvaltningen", ["departement"]],
    ["Kommune", ["kommune"]],
    ["SIM Norge", ["simnorge"]],
  ],
  PART = {
    lover: "Lover og forskrifter",
    lovendringer: "Endringer",
    stortinget: "I Stortinget",
    feil: "Feil",
    forenkling: "Forenkle",
    lovlab: "Lovlab",
    tjenester: "Tjenester",
    skjemaer: "Skjemaer",
    losninger: "Løsninger",
    borgerreisen: "Livshendelsene",
    departement: "Departementene",
    forbedring: "Alle forbedringer",
    prototyper: "Prototyper",
  },
  ROLES = [
    [
      "Kommune",
      [
        ["Kommunalledelse", "kommune", "befolkning"],
        ["Kommunalpolitikk", "kommune", "tjenester"],
        ["Juss og internkontroll", "lover", "plikt"],
      ],
    ],
    [
      "Stat",
      [
        ["Stortingspolitikk", "lover", "penger"],
        ["Statlig styring", "departement", "penger"],
        ["Regelutvikling", "lover", "berort"],
        ["Skjemaforvaltning", "skjemaer", "papir"],
      ],
    ],
    [
      "Næringsliv",
      [
        ["Bedriftsledelse", "skjemaer", "tid"],
        ["Næringsrådgivning", "lovendringer", "kommer"],
      ],
    ],
    [
      "Innbyggere",
      [
        ["Rettigheter og tjenester", "tjenester", "klage"],
        ["Demokrati og medbestemmelse", "stortinget"],
      ],
    ],
  ];
let SIX = null,
  SM = null;
const partOf = (id) => (id.startsWith("dep-") ? "departement" : id.startsWith("sak-") ? "forbedring" : id),
  slug = (n) =>
    n
      .toLowerCase()
      .replace(/ø/g, "o")
      .replace(/å/g, "a")
      .replace(/æ/g, "ae")
      .replace(/[^a-z]+/g, "-")
      .replace(/^-|-$/g, ""),
  bn2 = (n) =>
    n >= 1e10
      ? nf(n / 1e9) + " mrd. kr"
      : n >= 1e9
        ? nf(n / 1e9, 1) + " mrd. kr"
        : n >= 1e5
          ? nf(n / 1e6, n < 1e7 ? 1 : 0) + " mill. kr"
          : nf(n) + " kr",
  growth = (a, b) => (a ? (b / a - 1) * 100 : 0),
  /* The same in words. What had nothing the year before is new, and has no per cent. */
  grewBy = (a, b, d) => (a ? sg(growth(a, b), d) + " %" : "nytt"),
  sg = (n, d = 0) => (n > 0 ? "+" : n < 0 ? "−" : "") + nf(Math.abs(n), d);
const AI28 = ["KI har skrevet dette ut fra kildene som er lenket. Ordene er KI sine, tallene er kildenes."];
