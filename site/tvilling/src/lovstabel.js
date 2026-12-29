/* ---- The stack of laws. Each line is one law, in a chapter for the ministry that answers for it. Changes come in from that ministry, new laws from Stortinget at the top. Point or scroll, and the lines under the lens open up. ---- */
let LN2 = null,
  LF = null,
  LM = 0,
  lensKey = "";
const LCH = () =>
    (stack.C ||= [...DATA.changes, ...DATA.coming.filter((c) => c[0] > TODAY)]
      .filter((c) => DATA.docs[c[1]][1] === 0)
      .sort((a, b) => a[0] - b[0])),
  lawDay = (i) => num(DATA.docs[i][4].slice(0, 10)),
  isStack = () => A.views[S.view][1] === "stack",
  actW = (a) => {
    const m = /^(lov|law|forskrift):(\d{4}-\d\d-\d\d)-?(\d+)?/.exec(a || "");
    return m
      ? (m[1] === "forskrift" ? "forskrift " : "endringslov ") + say(num(m[2])).replace(/ \(.*/, "") + (m[3] ? " nr. " + m[3] : "")
      : "";
  };
/* The laws at the end of each year. The first is the year before the money begins, as in flater.js */
const stackY0 = () => DATA.money.years[0] - 1;
function stackData() {
  const k = clamp(yearOf(S.t) - stackY0(), 0, DATA.stack[0][2].length - 1),
    q = S.q.toLowerCase(),
    free = !A.only && (A.id === "lover" || A.id === "tvillingen" || !!A.alt),
    own = free
      ? new Set(base.filter((r) => r.kind === 0 && r.i != null).map((r) => r.i))
      : A.id === "min"
        ? new Set(base.filter((r) => r.di != null).map((r) => r.di))
        : null,
    C2 = LCH(),
    from = S.from,
    t = ahead() || A.id === "min" ? S.to : (S.tf ?? S.t),
    n = new Map(),
    by = [];
  let i = firstAt(C2, from);
  for (; i < C2.length && C2[i][0] <= t; i++) n.set(C2[i][1], (n.get(C2[i][1]) || 0) + 1);
  const L = DATA.stack.filter(
      (l) =>
        l[0] >= 0 &&
        l[2][k] > 0 &&
        (!own || own.has(l[0])) &&
        (!A.dept || DATA.docs[l[0]][2] === A.dept.m.d) &&
        (S.dep === "" || DATA.docs[l[0]][2] === +S.dep) &&
        (!q || l[1].toLowerCase().includes(q)),
    ),
    G2 = new Map();
  for (const l of L) {
    const d = DATA.docs[l[0]][2];
    (G2.get(d) || G2.set(d, []).get(d)).push(l);
  }
  const seg = [...G2]
    .map(([d, v]) => ({
      d,
      v: v.sort((a, b) => a[2][k] - b[2][k]),
      sum: v.reduce((s2, l) => s2 + l[2][k], 0),
      n: v.reduce((s2, l) => s2 + (n.get(l[0]) || 0), 0),
    }))
    .sort((a, b) => a.sum / Math.sqrt(a.v.length) - b.sum / Math.sqrt(b.v.length));
  const nw = laws0()
    .filter(
      (j) =>
        lawDay(j) >= from &&
        lawDay(j) <= t &&
        (!own || own.has(j)) &&
        (!A.dept || DATA.docs[j][2] === A.dept.m.d) &&
        (S.dep === "" || DATA.docs[j][2] === +S.dep),
    )
    .sort((a, b) => lawDay(b) - lawDay(a));
  return {
    k,
    L,
    seg,
    n,
    t,
    born: nw.filter((j) => !isAmend(j)),
    amend: (() => {
      const fresh2 = new Set(
          laws0()
            .filter((j) => !isAmend(j))
            .map((j) => DATA.docs[j][4]),
        ),
        Z = new Set();
      for (const c of C2) {
        const m = /^(?:lov|law):(\d{4}-\d\d-\d\d)(-\d+)?/.exec(c[2] || "");
        if (m && !fresh2.has(m[1] + (m[2] || ""))) {
          const d = num(m[1]);
          if (d >= from && d <= t) Z.add(m[0].split(":")[1]);
        }
      }
      return Z.size;
    })(),
  };
}
/* An act that only changes other laws is not a new law */
const isAmend = (i) => /^(endringslov|lov om endring)|endringslov|om opphev/i.test(DATA.docs[i][0]),
  laws0 = () => (stack.D ||= DATA.docs.map((d, j) => j).filter((j) => DATA.docs[j][1] === 0));
const firstAt = (L, t) => {
  let a = 0,
    b = L.length;
  while (a < b) {
    const m = (a + b) >> 1;
    L[m][0] < t ? (a = m + 1) : (b = m);
  }
  return a;
};
/* The lens: what lies at the focus stays where it is and grows, what lies further away gives room */
const lens = (y, f, m, top, bot) => {
  if (m <= 0 || f == null) return y;
  const d = y - f,
    D2 = d < 0 ? f - top : bot - f;
  if (D2 <= 0 || !d) return y;
  const q = Math.abs(d) / D2;
  return f + (Math.sign(d) * D2 * ((m + 1) * q)) / (m * q + 1);
};
let LD = null;
const euN = (i) => ORG?.eu[i] || 0;
/* One tower: the shortest law at the top, the longest at the bottom. The wider the line, the more text, and each field on it is one paragraph. */
function stack() {
  const X = stackData(),
    { k, seg, L, n } = X,
    sm = W < 700,
    card = W >= 960 && H > 300,
    x0 = sm ? 96 : W > 1100 ? 204 : 178,
    xr = card ? W - 344 : W - (sm ? 12 : 40),
    lane = sm ? 34 : 104,
    left = x0 + lane,
    mw = Math.max(80, (xr - left) * (card ? 0.86 : 0.8)),
    cx = left + mw / 2 + (card ? 0 : (xr - left - mw) / 2),
    top = sm ? 168 : 118,
    bot = H - 14,
    px = 1 / DPR,
    snap = (v) => Math.round(v * DPR) / DPR,
    mx = Math.max(...L.map((l) => l[2][k]), 1),
    size = (l) => Math.sqrt(l[2][k] / mx),
    wOf2 = (l) => Math.max(4, size(l) * mw),
    dOf = new Map();
  seg.forEach((s) => s.v.forEach((l) => dOf.set(l, s)));
  const Z = [...L].sort((a, b) => a[2][k] - b[2][k]),
    hw = Z.map((l) => 0.07 + Math.pow(size(l), 2.3)),
    all = hw.reduce((a, b) => a + b, 0) || 1,
    cap = 26,
    u = Math.min((bot - top) / all, cap / Math.max(...hw, 0.01)),
    R = [];
  let y = bot - u * all;
  const top2 = y;
  Z.forEach((l, i) => {
    const h = hw[i] * u;
    R.push([y, h, wOf2(l), l, dOf.get(l)]);
    y += h;
  });
  if (LF != null && (LF < top2 || LF > bot)) LF = clamp(LF, top2, bot);
  const at0 =
      LF == null
        ? null
        : R.reduce((a, r) => {
            const d = LF < r[0] ? r[0] - LF : LF > r[0] + r[1] ? LF - r[0] - r[1] : 0;
            return !a || d < a[0] ? [d, r] : a;
          }, null)?.[1] || null,
    want = at0 ? Math.max(0, Math.min(60, (sm ? 20 : 24) / at0[1] - 1)) : 0,
    was = LM;
  LM = calm ? want : Math.abs(want - LM) < 0.05 ? want : LM + (want - LM) * 0.22;
  const go = (v) => lens(v, LF, LM, top2, bot),
    foc = at0;
  LN2 = { X, R, top: top2, bot, cx, mw, left, xr, foc, card, labs: [] };
  stackRows = R.map((r) => [go(r[0]), go(r[0] + r[1]) - go(r[0]), r[2], r[3]]);
  const recent = new Map();
  if (playing) {
    const C2 = LCH(),
      w = (S.to - S.from) * 0.035;
    for (let i = firstAt(C2, X.t - w); i < C2.length && C2[i][0] <= X.t; i++) recent.set(C2[i][1], 1 - (X.t - C2[i][0]) / w);
  }
  /* the ministries, with a bar for how much each has changed */
  const M2 = [...seg].sort((a, b) => b.n - a.n || b.v.length - a.v.length),
    ly0 = sm ? 150 : 112,
    sp = Math.min(sm ? 26 : 36, (bot - ly0) / Math.max(1, M2.length)),
    two = sp >= 27,
    mxn = Math.max(...M2.map((s) => s.n), 1),
    hd = LD != null ? M2.find((s) => s.d === LD) : null,
    hs = hd || foc?.[4];
  M2.forEach((s, i) => {
    const ly = ly0 + sp * (i + 0.5),
      bw = s.n ? Math.max(2, (s.n / mxn) * (lane - 30)) : 0,
      on = s === hs,
      th = Math.min(12, sp * 0.42);
    s.path = [x0 + 8 + bw, ly];
    g.globalAlpha = hs && !on ? 0.35 : 1;
    g.fillStyle = on ? C.accent : rgba(C.law, 0.55);
    if (bw) {
      g.beginPath();
      g.roundRect(x0 + 8, ly - th / 2, bw, th, 2);
      g.fill();
    }
    g.globalAlpha = 1;
    const nm = s.d < 0 ? "Uten departement" : DEP[s.d].replace(/departementet$/, ""),
      cn = nf(s.n) + (s.n === 1 ? " endring" : " endringer");
    if (two) {
      write(nm, x0, ly, { al: "right", z: 13, b: on, w: x0 - 22 });
      write(cn, x0, ly + 14, { al: "right", z: 11.5, soft: 1 });
    } else write(sm ? nm : nm + "  " + nf(s.n), x0, ly + 4, { al: "right", z: sm ? 11 : 12.5, b: on, w: x0 - (sm ? 16 : 22) });
    LN2.labs.push([4, ly - sp / 2, x0 + lane - 14, sp, s]);
  });
  if (foc && !hd && foc[4]?.path) {
    const [a, b] = foc[4].path,
      c = go(foc[0] + foc[1] / 2),
      e = cx - foc[2] / 2 - 5,
      m = (a + e) / 2;
    g.strokeStyle = rgba(C.accent, 0.8);
    g.lineWidth = 1.5;
    g.beginPath();
    g.moveTo(a + 4, b);
    g.bezierCurveTo(m, b, m, c, e, c);
    g.stroke();
  }
  /* the lines, on whole pixels. Lines too thin to tell apart share one, and the lens takes them apart. */
  const bornS = new Set(X.born),
    st = (l) => (bornS.has(l[0]) ? 2 : n.has(l[0]) ? 1 : 0),
    cell = 2,
    cuts = new Path2D(),
    gold = new Path2D();
  let bk = null,
    cutN = 0;
  const bar3 = (y2, h2, w, s, rc, f, dim) => {
      const x = snap(cx - w / 2),
        ww = snap(w),
        hh = Math.max(px, snap(h2));
      g.globalAlpha = dim ? 0.16 : 1;
      g.fillStyle = f ? C.accent : s === 2 ? C.guide : s > 0 ? rgba(C.law, 0.34 + 0.66 * s) : rgba(C.law, 0.34);
      g.fillRect(x, snap(y2), ww, hh);
      if (rc > 0) {
        g.globalAlpha = rc * 0.85;
        g.fillStyle = C.ink;
        g.fillRect(x, snap(y2), ww, hh);
      }
      g.globalAlpha = 1;
    },
    eu = (w, y2, h2, q) => {
      if (q) gold.rect(snap(cx + w / 2) + 2, snap(y2), Math.min(46, 3 + Math.sqrt(q) * 4), Math.max(px, snap(h2)));
    },
    flush = () => {
      if (!bk) return;
      bar3(bk.b * cell, cell - 0.5, bk.w, bk.nw ? 2 : bk.s / bk.n, bk.r, false, hd && !bk.d);
      eu(bk.w, bk.b * cell, cell - 0.5, bk.e);
      bk = null;
    };
  for (const r of R) {
    const a = go(r[0]),
      b = go(r[0] + r[1]),
      h2 = b - a,
      l = r[3],
      s = st(l),
      rc = recent.get(l[0]) || 0,
      mine = r[4] === hd,
      q = euN(l[0]);
    if (h2 >= cell + px) {
      flush();
      const hh = snap(b) - snap(a) - Math.max(px, Math.min(2, h2 * 0.14)),
        sn = l[3][k],
        sw = r[2] / sn;
      bar3(a, hh, r[2], s, rc, r === foc, hd && !mine);
      eu(r[2], a, hh, q);
      if (sn > 1 && h2 >= 3 && sw >= 0.95) {
        const x = cx - r[2] / 2,
          t = sw >= 5 ? 1 : sw >= 2.4 ? 0.75 : sw >= 1.4 ? 0.5 : 0.35;
        for (let i = 1; i < sn; i++) cuts.rect(x + i * sw - t / 2, snap(a), t, hh);
        cutN += sn;
      }
    } else {
      const c2 = Math.floor((a + h2 / 2) / cell);
      if (!bk || bk.b !== c2) {
        flush();
        bk = { b: c2, w: r[2], n: 1, nw: s === 2, s: s ? 1 : 0, r: rc, d: mine, e: q };
      } else {
        bk.w = Math.max(bk.w, r[2]);
        bk.n++;
        bk.nw = bk.nw || s === 2;
        bk.s += s ? 1 : 0;
        bk.r = Math.max(bk.r, rc);
        bk.d = bk.d || mine;
        bk.e = Math.max(bk.e, q);
      }
    }
  }
  flush();
  if (cutN) {
    g.fillStyle = C.stage;
    g.globalAlpha = 0.85;
    g.fill(cuts);
    g.globalAlpha = 1;
  }
  g.fillStyle = C.skole;
  g.globalAlpha = hd ? 0.35 : 0.9;
  g.fill(gold);
  g.globalAlpha = 1;
  if (LM > 0.5 || R.length < 40)
    for (const r of R) {
      const a = go(r[0]),
        h2 = go(r[0] + r[1]) - a;
      if (h2 < 10.5) continue;
      const f = r === foc,
        q = euN(r[3][0]),
        z = f ? Math.min(15.5, h2 * 0.78) : Math.min(13, h2 * 0.86),
        xx = cx + r[2] / 2 + 9 + (q ? Math.min(46, 3 + Math.sqrt(q) * 4) + 3 : 0),
        lim = xr - (card ? -24 : 90);
      if (xx > lim - 60 && !f) {
        write(lawN2(r[3][1]), cx, a + h2 / 2 + z * 0.34, { al: "center", z, halo: C.stage, w: r[2] - 20 });
        continue;
      }
      if (xx > lim - 60) {
        write(lawN2(r[3][1]), cx, a + h2 / 2 + z * 0.34, { al: "center", z, b: 1, halo: C.stage, w: r[2] - 20 });
        continue;
      }
      write(lawN2(r[3][1]), xx, a + h2 / 2 + z * 0.34, { z, b: f, soft: !f, halo: C.stage, w: Math.max(80, W - (card ? 344 : 8) - xx) });
    }
  /* where the rules come from: Stortinget makes the laws, and many of them carry out rules from the EU */
  const gapS = sm ? 72 : Math.min(190, mw * 0.27),
    sx = cx - gapS,
    ex = cx + gapS,
    ty = sm ? 112 : 44,
    nb = X.born.length;
  $("say").style.maxWidth = sm ? "" : Math.max(220, Math.min(420, sx - 150)) + "px";
  const src = (x, w, draw, line, c, soft) => {
      g.font = "600 15px system-ui,sans-serif";
      const tw = g.measureText(w).width;
      write(w, x + 11, ty, { al: "center", b: 1, z: 15 });
      draw(x + 11 - tw / 2 - 24, ty - 15);
      line.forEach((t, i) => write(t, x, ty + 17 + i * 15, { al: "center", z: 12.5, soft, c }));
      const y1 = ty + (line.length > 1 ? 38 : 23),
        y2 = top2 - 7;
      if (y2 > y1 + 8) {
        const col = c === "guide" ? C.guide : c === "skole" ? C.skole : C.line;
        g.strokeStyle = rgba(col, 0.75);
        g.lineWidth = 1.2;
        g.beginPath();
        g.moveTo(x, y1);
        g.bezierCurveTo(x, (y1 + y2) / 2, cx + (x < cx ? -4 : 4), (y1 + y2) / 2, cx + (x < cx ? -4 : 4), y2);
        g.stroke();
      }
    },
    vt = nf(seg.reduce((q, s) => q + s.n, 0)) + " vedtatte endringer",
    am = X.amend ? nf(X.amend) + (X.amend === 1 ? " endringslov" : " endringslover") : "",
    nl = nb ? nf(nb) + (nb === 1 ? " ny lov" : " nye lover") : "",
    e2 = euAt(S.from, Math.min(X.t, TODAY)),
    coming2 = ahead() || A.id === "min";
  src(
    sx,
    "Stortinget",
    (x, y) => g.drawImage(orgSpr(), x, y, 18, 18),
    coming2
      ? [vt, "begynner å gjelde"]
      : nl || am
        ? [[nl, am].filter(Boolean).join(" og "), "siden " + short(S.from)]
        : ["Ingen nye lover", "i perioden"],
    nb && !coming2 ? "guide" : undefined,
    !nb || coming2,
  );
  src(
    ex,
    "EU",
    (x, y) => {
      g.fillStyle = C.skole;
      for (let i = 0; i < 12; i++) {
        const a = (i / 12) * Math.PI * 2;
        g.beginPath();
        g.arc(x + 9 + 7 * Math.cos(a), y + 9 + 7 * Math.sin(a), 1.25, 0, 7);
        g.fill();
      }
    },
    coming2
      ? [nf(DATA.eu.length) + " nye regler", "som ingen norsk regel nevner"]
      : [
          nf(e2.n) +
            (sm
              ? " regler"
              : " regler tatt i bruk, " + (yearOf(X.t) < euFrom() ? "venter: sjekket fra " + euFrom() : nf(e2.w) + " venter")),
          e2.y0 === e2.y1 ? "i " + e2.y0 : "fra " + e2.y0 + " til " + e2.y1,
        ],
    "skole",
  );
  if (playing) {
    streams(X, sx, ty + 40, go);
    euStream(X, ex, ty + 40, go);
  }
  if (LM !== want || playing) xMoves = true;
  lensCard();
}
const lawN2 = (n) => {
    const m = /^(.*?) – (\S{2,8})$/.exec(n);
    return m ? m[1] : n;
  },
  orgSpr = () =>
    sprite("org@" + DPR + C.ink, 18, 18, (q) => {
      q.scale(0.75, 0.75);
      q.strokeStyle = C.ink;
      q.lineWidth = 1.9;
      q.lineCap = q.lineJoin = "round";
      q.stroke(new Path2D("M4 9.500 12 4l8 5.500zM6 10v7M10 10v7M14 10v7M18 10v7M4 20h16"));
    });
/* While time runs: one sign for each day's changes from a ministry, along its own stream, and each new law from the top */
function streams(X, cx, ty, go) {
  const C2 = LCH(),
    w = (S.to - S.from) * 0.055,
    M = new Map(),
    sg2 = new Map(X.seg.map((s) => [s.d, s])),
    in2 = new Map();
  for (const r of LN2.R) in2.set(r[3][0], r);
  for (let i = firstAt(C2, X.t); i < C2.length && C2[i][0] < X.t + w; i++) {
    const c = C2[i],
      r = in2.get(c[1]);
    if (!r) continue;
    const id = r[4].d + "|" + c[0] + "|" + (c[3] === 1 ? 1 : 0),
      m = M.get(id) || M.set(id, [r[4], c[0], 0, c[3] === 1, 0, 0]).get(id);
    m[2]++;
    m[4] += go(r[0] + r[1] / 2);
    m[5] += LN2.cx - r[2] / 2 - 6;
  }
  for (const [s, d, n, reg, ys, xs] of M.values()) {
    if (!s.path) continue;
    const p = 1 - (d - X.t) / w,
      [a, b] = s.path,
      m = ys / n,
      x1 = xs / n,
      u = 1 - p,
      xm = (a + x1) / 2,
      x = u * u * u * a + 3 * u * u * p * xm + 3 * u * p * p * xm + p * p * p * x1,
      y = u * u * u * b + 3 * u * u * p * b + 3 * u * p * p * m + p * p * p * m,
      z = clamp(9 + Math.sqrt(n) * 2.2, 10, 24);
    g.globalAlpha = Math.min(1, p * 5, 1);
    parSign(x, y, z, reg ? C.reg : C.law);
    if (n > 9) write(nf(n), x, y - z / 2 - 3, { al: "center", z: 11.5, b: 1 });
    g.globalAlpha = 1;
  }
  const W2 = (S.to - S.from) * 0.08;
  let named = -99;
  const nx = laws0()
      .filter((i) => !isAmend(i) && sg2.has(DATA.docs[i][2]))
      .filter((i) => {
        const d = lawDay(i);
        return d >= X.t && d < X.t + W2;
      })
      .slice(0, 40),
    same = new Map();
  for (const i of nx) {
    const d = lawDay(i),
      q = same.get(d) || 0;
    same.set(d, q + 1);
    const p = 1 - (d - X.t) / W2,
      e = p * p * (3 - 2 * p),
      row2 = in2.get(i),
      y9 = row2 ? go(row2[0] + row2[1] / 2) : LN2.top,
      yy = ty + (y9 - ty) * e,
      xx = cx + (LN2.cx - cx) * e + (q % 2 ? 1 : -1) * Math.ceil(q / 2) * 16 * Math.sin(p * Math.PI);
    g.globalAlpha = Math.min(1, p * 5);
    parSign(xx, yy, 17, C.guide);
    if (!q && Math.abs(yy - named) > 20 && (named = yy)) write(lawN2(DATA.docs[i][0]), xx + 14, yy + 4, { z: 12.5, b: 1, w: 210 });
    g.globalAlpha = 1;
  }
}
/* From the EU to the laws that refer to its rules, in the year the rules are from */
function euStream(X, ex, ty, go) {
  const E = euIn(),
    w = (S.to - S.from) * 0.08,
    in2 = new Map();
  for (const r of LN2.R) in2.set(r[3][0], r);
  const L = E.slice(firstAt(E, X.t), firstAt(E, X.t + w)).filter((c) => in2.has(c[1])),
    st2 = Math.max(1, Math.ceil(L.length / 14));
  L.forEach((c) => {
    if ((c[1] * 31 + Math.floor(c[0])) % st2) return;
    const r = in2.get(c[1]),
      p = 1 - (c[0] - X.t) / w,
      u = 1 - p,
      x1 = LN2.cx + r[2] / 2 + 8,
      y1 = go(r[0] + r[1] / 2),
      mx = x1 + 90 + (c[1] % 60),
      x = u * u * ex + 2 * u * p * mx + p * p * x1,
      y = u * u * ty + 2 * u * p * (ty + (y1 - ty) * 0.45) + p * p * y1;
    g.globalAlpha = Math.min(1, p * 5, 1);
    parSign(x, y, clamp(9 + Math.sqrt(c[2]) * 2, 10, 20), C.skole);
    g.globalAlpha = 1;
  });
}
/* The card beside the stack follows the lens */
function lensCard() {
  const c = $("lensc");
  if (!LN2?.card) {
    c.hidden = true;
    return;
  }
  const f = LN2.foc,
    X = LN2.X,
    key = (f ? f[3][0] : "-") + "|" + A.id + "|" + S.from + "|" + (playing ? Math.floor(S.t / 60) : S.t) + "|" + X.L.length;
  c.hidden = false;
  if (key === lensKey) return;
  lensKey = key;
  const li = (i, w) =>
    el(
      "li",
      {},
      el("button", { type: "button", class: "lnk", onclick: () => lensTo(i) }, lawN2(DATA.docs[i][0])),
      el("span", { class: "soft" }, " " + w),
    );
  if (!f) {
    const top3 = [...X.n]
      .filter(([i]) => LN2.R.some((r) => r[3][0] === i))
      .sort((a, b) => b[1] - a[1])
      .slice(0, 5);
    c.replaceChildren(
      ...[
        el("p", { class: "soft" }, "Pek på tårnet eller rull med hjulet for å se lovene én for én. Hvert felt på streken er en paragraf."),
        X.born.length ? el("h3", {}, "Nye lover (" + nf(X.born.length) + ")") : null,
        X.born.length
          ? el(
              "ul",
              {},
              X.born.slice(0, 5).map((i) => li(i, short(lawDay(i)))),
            )
          : null,
        top3.length ? el("h3", {}, "Mest endret i perioden") : null,
        top3.length
          ? el(
              "ul",
              {},
              top3.map(([i, n]) => li(i, nf(n) + (n === 1 ? " endring" : " endringer"))),
            )
          : null,
        ...(() => {
          const E = LN2.R.filter((r) => euN(r[3][0])).sort((a, b) => euN(b[3][0]) - euN(a[3][0]));
          return E.length
            ? [
                el("h3", {}, nf(E.length) + (E.length === 1 ? " lov" : " lover") + " viser til EU-regler"),
                el(
                  "ul",
                  {},
                  E.slice(0, 3).map((r) => li(r[3][0], nf(euN(r[3][0])) + (euN(r[3][0]) === 1 ? " regel" : " regler"))),
                ),
              ]
            : [];
        })(),
        el("p", { class: "soft" }, "Pek på et departement for å se lovene det har ansvaret for."),
      ].filter(Boolean),
    );
    return;
  }
  const l = f[3],
    i = l[0],
    d = DATA.docs[i],
    k = X.k,
    row = surf("lover").rows.find((r) => r.i === i),
    CH = LCH()
      .filter((q) => q[1] === i && q[0] >= S.from && q[0] <= S.t)
      .reverse(),
    mxs = Math.max(...l[3], 1),
    b0 = l[3].findIndex((v) => v > 0),
    gw = l[3][b0] && k > b0 ? (l[3][k] / l[3][b0] - 1) * 100 : null,
    ns = "http://www.w3.org/2000/svg",
    sv = document.createElementNS(ns, "svg");
  sv.setAttribute("viewBox", "0 0 " + l[3].length * 20 + " 44");
  sv.setAttribute("role", "img");
  sv.setAttribute(
    "aria-label",
    "Antall paragrafer for hvert år fra " + stackY0() + " til " + (stackY0() + l[3].length - 1) + ": " + l[3].join(", "),
  );
  l[3].forEach((v, j) => {
    const r = document.createElementNS(ns, "rect"),
      h = v > 0 ? Math.max(2, (v / mxs) * 42) : 0;
    for (const [a, b] of [
      ["x", j * 20],
      ["y", 44 - h],
      ["width", 16],
      ["height", h],
      ["rx", 1.5],
    ])
      r.setAttribute(a, b);
    r.setAttribute("class", j === k ? "on" : "");
    sv.append(r);
  });
  c.replaceChildren(
    ...[
      el("p", { class: "soft" }, d[2] >= 0 ? depName(d[2]) : "Uten departement"),
      el("h2", {}, lawN2(l[1])),
      el(
        "ul",
        { class: "lf" },
        [
          [nf(l[3][k]), "paragrafer"],
          [nf(DATA.wc[i] || 0), "ord"],
          [nf(row?.size || 0), "bygger på den"],
          [nf(euN(i)), "EU-regler"],
        ].map(([a, b]) => el("li", {}, el("b", {}, a), el("span", {}, b))),
      ),
      el(
        "h3",
        {},
        "Paragrafer, " +
          stackY0() +
          " til " +
          (stackY0() + l[3].length - 1) +
          (gw != null && Math.abs(gw) > 1e-9 ? " (" + (gw > 0 ? "+" : "−") + nf(Math.abs(gw)) + " %)" : ""),
      ),
      sv,
      el("h3", {}, "Endringer siden " + short(S.from) + " (" + nf(CH.length) + ")"),
      CH.length
        ? el(
            "ul",
            {},
            CH.slice(0, 4).map((q) =>
              el(
                "li",
                {},
                el("b", {}, say(q[0])),
                el(
                  "span",
                  { class: "soft" },
                  actW(q[2]) ? " ved " + actW(q[2]) : "",
                  q[3] === 1 ? ". Skrevet inn av regjeringen eller departementet" : "",
                ),
              ),
            ),
          )
        : el("p", { class: "soft" }, "Ingen i perioden."),
      CH.length > 4 ? el("p", { class: "soft" }, "og " + nf(CH.length - 4) + " til") : null,
      el(
        "div",
        { class: "acts" },
        el("button", { type: "button", class: "pri", onclick: () => openWin(row) }, "Se alle detaljer"),
        el(
          "button",
          {
            type: "button",
            class: "btn",
            onclick: () => {
              LF = null;
              wake();
            },
          },
          "Lukk lupen",
        ),
      ),
    ].filter(Boolean),
  );
}
function lensTo(i) {
  const r = LN2.R.find((r) => r[3][0] === i);
  if (!r) {
    const q = surf("lover").rows.find((r) => r.i === i);
    if (q) openWin(q);
    return;
  }
  LF = r[0] + r[1] / 2;
  wake();
}
function lensStep(n) {
  if (!LN2?.R.length) return;
  const i = LN2.foc ? LN2.R.indexOf(LN2.foc) : n > 0 ? -1 : LN2.R.length,
    r = LN2.R[clamp(i + n, 0, LN2.R.length - 1)];
  LF = r[0] + r[1] / 2;
  wake();
}
/* Under the pointer the line is found where it is drawn */
const stackAt = (x, y) => {
  if (!LN2) return null;
  const h = LN2.labs.find((h) => x >= h[0] && x <= h[0] + h[2] && y >= h[1] && y <= h[1] + h[3]);
  if (h && h[4].d >= 0)
    return {
      id: "st" + h[4].d,
      ghost: 1,
      dep: h[4].d,
      name: depName(h[4].d) + ": " + nf(h[4].v.length) + " lover, " + nf(h[4].n) + " endringer. Trykk for detaljer.",
    };
  if (Math.abs(x - LN2.cx) > LN2.mw / 2 + 12 || y < LN2.top - 4) return null;
  const s = stackRows.find((s) => y >= s[0] && y < s[0] + s[1]);
  return s ? surf("lover").rows.find((r) => r.i === s[3][0]) || null : null;
};
$("pic").addEventListener("pointermove", (e) => {
  if (!A || !isStack() || !LN2 || e.pointerType === "touch") return;
  const b = $("pic").getBoundingClientRect(),
    x = e.clientX - b.left,
    y = e.clientY - b.top,
    hh = LN2.labs.find((h) => x >= h[0] && x <= h[0] + h[2] && y >= h[1] && y <= h[1] + h[3]),
    ld = hh ? hh[4].d : null;
  if (ld !== LD) {
    LD = ld;
    if (ld != null) LF = null;
    wake();
  }
  if (Math.abs(x - LN2.cx) < LN2.mw / 2 + 12 && y >= LN2.top - 4 && y <= LN2.bot + 4) {
    LF = clamp(y, LN2.top, LN2.bot);
    wake();
  }
});
let wheelN = 0;
$("pic").addEventListener(
  "wheel",
  (e) => {
    if (!A || !isStack() || !LN2?.R.length || e.ctrlKey) return;
    e.preventDefault();
    wheelN += e.deltaMode ? e.deltaY * 30 : e.deltaY;
    const n = Math.trunc(wheelN / 30);
    if (n) {
      wheelN -= n * 30;
      lensStep(clamp(n, -6, 6));
    }
  },
  { passive: false },
);
$("pic").addEventListener(
  "keydown",
  (e) => {
    if (!isStack()) return;
    const n = { ArrowDown: 1, ArrowUp: -1, PageDown: 10, PageUp: -10 }[e.key];
    if (n) {
      e.preventDefault();
      e.stopImmediatePropagation();
      lensStep(n);
    } else if (e.key === "Enter" && LN2?.foc) {
      e.preventDefault();
      e.stopImmediatePropagation();
      const r = surf("lover").rows.find((r) => r.i === LN2.foc[3][0]);
      if (r) openWin(r);
    } else if (e.key === "Escape" && LF != null) {
      LF = null;
      wake();
    }
  },
  true,
);
