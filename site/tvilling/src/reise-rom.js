/* ---- The rooms of the journey, and how the reader moves in them. Three rooms, one way of moving. "Pyramiden": the reader is inside it, on the floor of the node, and every
   point on the walls is a row of the choice. "Rommene": each node is a room with a door for each type. "Stjernene": each row is a star, and the ties are drawn. ---- */
const RCOL = {
    law: "#56c8ff",
    par: "#56c8ff",
    bill: "#9fb6ff",
    reg: "#b39cf0",
    guide: "#6fd39a",
    err: "#ff8a80",
    svc: "#ff9a62",
    use: "#ffbd8f",
    seg: "#9be7ff",
    fix: "#7df5c4",
    pro: "#c9b6ff",
    evt: "#fff3c4",
    per: "#ffb3d1",
    org: "#c3cede",
    form: "#e3b34c",
    sol: "#ff8fc4",
    kom: "#4fe0d0",
    dep: "#dfe7f5",
    mon: "#ffd24a",
  },
  FCOL = ["#56c8ff", "#b39cf0", "#6fd39a", "#ff9a62", "#4fe0d0", "#ffd24a"],
  R0 = () => $("reise"),
  isReise = () => A?.views[S.view]?.[1] === "reise";
/* v: where the reader is. id null is the whole choice, seen from outside. */
const RV = {
  style: "pyr",
  id: null,
  lev: 0,
  on: new Set(RTK),
  trail: [],
  page: 0,
  nb: [],
  all: [],
  key: "",
  tick: 0,
  yaw: 0,
  pitch: 0,
  lx: 0,
  ly: 0,
  fl: 5,
  fly: null,
  z: 0,
  grow: 1,
  acc: 0,
  // how many years ahead the timeline stands
  get yr() {
    return hasFolk() ? Math.floor(yExact() + 0.001) - RP.y : 0;
  },
  yf: 0, // and the year the figures are at while they move
};
let rraf = 0,
  rg = null,
  rW = 0,
  rH = 0,
  rdots = null;
/* A number between 0 and 1 that is the same each time for the same row */
const hsh = (n) => {
  const x = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
};
const FIGURE = 25000, // so many people is one of the figures in the pyramid
  COIN = 10, // and so many billion kroner one of the coins
  PB = 34, // half of the pyramid's base
  PH = 40, // its height
  hwOf = (y) => PB * (1 - y / PH) + 0.6,
  flY = (f) => [30, 23.5, 17.5, 11, 5.5, 0][f]; // the height of each floor
/* The points on the walls: one for each row of the choice, on the floor of its type */
function dotsOf() {
  const key = A.id + "|" + vis.length + "|" + (vis[0]?.id || "") + "|" + (vis.at(-1)?.id || "");
  if (rdots?.key === key) return rdots;
  if (!RG) return { P: [], Q: [], n: FLOOR.map(() => 0), at: new Map(), coins: 0 };
  const F = FLOOR.map(() => []);
  for (const r of vis) {
    const id = nodeId(r);
    if (id) F[RT[nodeT(id)][2]].push([nodeT(id), id]);
  }
  const P = [];
  F.forEach((L, f) => {
    const y0 = flY(f) + 1.5,
      y1 = (f ? flY(f - 1) : 37.5) - 0.7,
      n = L.length;
    if (!n) return;
    const len = (y) => 8 * hwOf(y),
      area = ((len(y0) + len(y1)) / 2) * (y1 - y0),
      st = Math.min(2.2, Math.sqrt(area / n)),
      rows = Math.max(1, Math.floor((y1 - y0) / st)),
      tot = Array.from({ length: rows }, (_, i) => len(y0 + ((i + 0.5) * (y1 - y0)) / rows)).reduce((a, b) => a + b, 0);
    let k = 0;
    for (let i = 0; i < rows; i++) {
      const y = y0 + ((i + 0.5) * (y1 - y0)) / rows,
        m = i === rows - 1 ? n - k : Math.round((n * len(y)) / tot),
        h = hwOf(y) - 0.15;
      for (let j = 0; j < m && k < n; j++, k++) {
        const u = ((j + 0.5) / m) * 4,
          s = Math.floor(u),
          a = (u - s) * 2 * h - h,
          [x, z] = s === 0 ? [a, h] : s === 1 ? [h, -a] : s === 2 ? [-a, -h] : [-h, a];
        P.push([x, y, z, L[k][0], L[k][1]]);
      }
    }
  });
  // The same rows as stars: a disc for each type, wound round the same middle
  const Q = P.map(([, , , t, id], i) => {
    const f = RT[t][2],
      a = hsh(i) * 6.283,
      r = 10 + 46 * Math.sqrt(hsh(i + 0.3)),
      w = a + r * 0.05;
    return [Math.cos(w) * r, (2.5 - f) * 7 + (hsh(i + 0.7) - 0.5) * 9 * (1 - r / 70), Math.sin(w) * r, t, id];
  });
  const out2 = RG
    ? [...RG.post0.values()].filter((r) => r.side === "out").reduce((n, r) => n + (r.a.filter((x) => x != null).at(-1) || 0), 0)
    : 0;
  return (rdots = { key, P, Q, n: F.map((L) => L.length), at: new Map(P.map((p, i) => [p[4], i])), coins: Math.round(out2 / COIN) });
}
/* ---- The camera. The eye looks along z. A point behind it is not drawn, and a line is cut where it passes the eye. ---- */
const cam3 = { x: 0, y: 0, z: 0, a: 0, b: 0, f: 600, h: 0.5 }; // `h` is how far down on the screen the horizon is
function eye(x, y, z) {
  const dx = x - cam3.x,
    dy = y - cam3.y,
    dz = z - cam3.z,
    ca = Math.cos(cam3.a),
    sa = Math.sin(cam3.a),
    X = dx * ca - dz * sa,
    Z = dx * sa + dz * ca,
    cb = Math.cos(cam3.b),
    sb = Math.sin(cam3.b);
  return [X, dy * cb - Z * sb, dy * sb + Z * cb];
}
const px3 = ([x, y, z]) => [rW / 2 + (x / z) * cam3.f, rH * cam3.h - (y / z) * cam3.f],
  NEAR = 0.35;
function poly3(P, fill, stroke, w) {
  const E2 = P.map((p) => eye(...p)),
    O = [];
  for (let i = 0; i < E2.length; i++) {
    const a = E2[i],
      b = E2[(i + 1) % E2.length];
    if (a[2] > NEAR) O.push(px3(a));
    if (a[2] > NEAR !== b[2] > NEAR) {
      const t = (NEAR - a[2]) / (b[2] - a[2]);
      O.push(px3([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, NEAR]));
    }
  }
  if (O.length < 2) return;
  rg.beginPath();
  O.forEach((p, i) => (i ? rg.lineTo(...p) : rg.moveTo(...p)));
  if (fill) {
    rg.closePath();
    rg.fillStyle = fill;
    rg.fill();
  }
  if (stroke) {
    if (P.length > 2) rg.closePath();
    rg.strokeStyle = stroke;
    rg.lineWidth = w || 1;
    rg.stroke();
  }
}
const r_rgba = (h, a) => "rgba(" + [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)).join(",") + "," + a + ")",
  r_ring = (y, h) => [
    [-h, y, h],
    [h, y, h],
    [h, y, -h],
    [-h, y, -h],
  ];
const RSPR = new Map();
function rspr(t, s, col) {
  s = Math.max(6, Math.round(s / 2) * 2);
  const k = t + s + (col || "");
  if (!RSPR.has(k)) {
    const c = document.createElement("canvas"),
      d = devicePixelRatio || 1;
    c.width = c.height = Math.ceil(s * d);
    const q = c.getContext("2d");
    q.scale(d, d);
    if (t === "mon") {
      const m = s / 2;
      for (const [r, c] of [
        [m - 0.5, "#a96b00"],
        [m - 0.5 - Math.max(1 / d, m * 0.12), "#ffc93c"],
      ]) {
        q.fillStyle = c;
        q.beginPath();
        q.arc(m, m, Math.max(0.5, r), 0, 7);
        q.fill();
      }
      if (s > 13) {
        q.fillStyle = "#7a4e04";
        q.font = "700 " + s * 0.4 + "px Arial,Helvetica,sans-serif";
        q.textAlign = "center";
        q.fillText("kr", m, m + s * 0.14);
      }
    } else if (t === "one") {
      // A head and shoulders that narrow down to the feet, with the light from above
      const f = q.createLinearGradient(0, 0, 0, s),
        c2 = col || "#bff5ee";
      f.addColorStop(0, "#fff");
      f.addColorStop(0.32, c2);
      f.addColorStop(1, r_rgba(c2, 0.72));
      q.fillStyle = f;
      q.beginPath();
      q.arc(s / 2, s * 0.15, s * 0.125, 0, 7);
      q.fill();
      q.beginPath();
      q.moveTo(s * 0.26, s * 0.46);
      q.quadraticCurveTo(s * 0.27, s * 0.32, s * 0.4, s * 0.32);
      q.lineTo(s * 0.6, s * 0.32);
      q.quadraticCurveTo(s * 0.73, s * 0.32, s * 0.74, s * 0.46);
      q.lineTo(s * 0.69, s * 0.62);
      q.lineTo(s * 0.62, s * 0.64);
      q.lineTo(s * 0.6, s * 0.96);
      q.lineTo(s * 0.4, s * 0.96);
      q.lineTo(s * 0.38, s * 0.64);
      q.lineTo(s * 0.31, s * 0.62);
      q.closePath();
      q.fill();
    } else {
      q.fillStyle = RCOL[t];
      q.font = "700 " + s + "px Arial,Helvetica,sans-serif";
      q.textAlign = "center";
      q.fillText("§", s / 2, s * 0.8);
    }
    if (RSPR.size > 400) RSPR.clear();
    RSPR.set(k, c);
  }
  return RSPR.get(k);
}
function sprite3(t, x, y, z, size, col) {
  const e = eye(x, y, z);
  if (e[2] < 1) return;
  const [a, b] = px3(e),
    s = (size / e[2]) * cam3.f;
  if (a < -s || a > rW + s || b < -s || b > rH + s || s > 260) return;
  if (s < 5) {
    rg.fillStyle = t === "mon" ? "#ffd24a" : t === "one" ? col || "#bff5ee" : RCOL[t];
    rg.fillRect(a - s / 4, b - s, Math.max(1, s / 2), Math.max(1, s));
  } else rg.drawImage(rspr(t, s, col), a - s / 2, b - s, s, s);
}
/* The rows as points. Near ones that are laws or regulations are written as a paragraph sign. */
function points(P, a0, big) {
  const par = new Set(["law", "reg", "par"]);
  for (const t of RTK) {
    rg.fillStyle = RCOL[t];
    for (const p of P) {
      if (p[3] !== t) continue;
      const e = eye(p[0], p[1], p[2]);
      if (e[2] < 1.2) continue;
      const x = rW / 2 + (e[0] / e[2]) * cam3.f,
        y = rH * 0.5 - (e[1] / e[2]) * cam3.f;
      if (x < -12 || x > rW + 12 || y < -12 || y > rH + 12) continue;
      const s = Math.min(24, (big / e[2]) * cam3.f);
      rg.globalAlpha = Math.min(1, a0 * (0.35 + 14 / e[2]));
      if (s > 7 && par.has(t)) rg.drawImage(rspr(t, Math.min(40, s * 1.6)), x - s * 0.8, y - s * 0.8, s * 1.6, s * 1.6);
      else {
        const q = Math.max(1.1, Math.min(6, s * 0.6));
        rg.fillRect(x - q / 2, y - q / 2, q, q);
      }
    }
  }
  rg.globalAlpha = 1;
}
function drawPyr() {
  const D = dotsOf(),
    out2 = RV.z < 0.999 ? 1 - RV.z : 0,
    y = RV.y3;
  // The eye goes from far outside to the middle of its own floor
  const e = out2 * out2 * (3 - 2 * out2);
  cam3.y = (y + 2.2) * (1 - e) + 17 * e;
  const back = 96 * e + (1 - e) * hwOf(y) * 0.42;
  cam3.a = RV.yaw + RV.lx * (0.2 + 0.1 * e);
  cam3.b = RV.pitch + RV.ly * 0.12 - (1 - e) * 0.02 - e * 0.05;
  cam3.x = -Math.sin(cam3.a) * back + RV.dx * Math.cos(cam3.a);
  cam3.z = -Math.cos(cam3.a) * back + RV.dz * Math.cos(cam3.a);
  cam3.f = Math.min(rW * 0.62, rH * 1.05) * (1 + e * 0.35);
  // The walls: courses of stone, brighter where a floor begins
  for (let h = 1; h < PH - 1; h += 1.5) poly3(r_ring(h, hwOf(h)), null, "rgba(140,190,240,.09)", 1);
  FLOOR.forEach((_, f) => {
    const h = flY(f),
      b = hwOf(h),
      w = f === 5 ? b : 2.6;
    const Q = r_ring(h, b),
      I = r_ring(h, b - w);
    for (let i = 0; i < 4; i++) {
      const j = (i + 1) % 4;
      poly3([Q[i], Q[j], I[j], I[i]], r_rgba(FCOL[f], D.n[f] ? 0.13 : 0.04));
    }
    poly3(Q, null, r_rgba(FCOL[f], D.n[f] ? 0.75 : 0.2), 1.6);
    if (w < b) poly3(I, null, r_rgba(FCOL[f], D.n[f] ? 0.4 : 0.12), 1);
  });
  for (const [a, b] of [
    [1, 1],
    [-1, 1],
    [1, -1],
    [-1, -1],
  ])
    poly3(
      [
        [a * PB, 0, b * PB],
        [0, PH, 0],
      ],
      null,
      "rgba(170,215,255,.4)",
      1.4,
    );
  // Light from the top
  const top = eye(0, PH - 1, 0);
  if (top[2] > NEAR) {
    const [a, b] = px3(top),
      r = Math.min(900, (22 / top[2]) * cam3.f),
      q = rg.createRadialGradient(a, b, 0, a, b, r);
    q.addColorStop(0, "rgba(210,240,255,.55)");
    q.addColorStop(0.25, "rgba(120,200,255,.16)");
    q.addColorStop(1, "rgba(120,200,255,0)");
    rg.fillStyle = q;
    rg.fillRect(0, 0, rW, rH);
  }
  points(D.P, 0.34 + 0.5 * e, 0.42);
  if (e < 0.5) r_lights(D.P, D.at);
  // The people stand on their floor, and the coins lie at the bottom
  const seen = [];
  const hb = hwOf(flY(4)) - 1.3;
  const crowd2 = hasFolk() ? figuresAt(RV.yf, "", FIGURE) : [];
  crowd2.forEach(([k, late], i) => {
    const u = ((i + 0.5) / crowd2.length) * 4,
      s = Math.floor(u),
      a = (u - s) * 2 * hb - hb,
      j = (hsh(i) - 0.5) * 1.4,
      [x, z] = s === 0 ? [a, hb + j] : s === 1 ? [hb + j, -a] : s === 2 ? [-a, -hb + j] : [-hb + j, a];
    seen.push(["one", x, flY(4), z, 1.9, SEG[k][4]]);
  });
  for (let i = 0; i < D.coins; i++) {
    const a = i * 2.39996,
      r = 0.8 * Math.sqrt(i) * 1.25;
    seen.push(["mon", Math.cos(a) * r, 0.1 + Math.max(0, 2.2 - r * 0.16) * hsh(i), Math.sin(a) * r, 1.15]);
  }
  seen.sort((p, q) => eye(q[1], q[2], q[3])[2] - eye(p[1], p[2], p[3])[2]);
  for (const s of seen) sprite3(...s);
}
/* What the node is tied to, where it is on the wall or in the sky: lit, and in the sky with a thread from the node itself */
function r_lights(P, at, thread) {
  const own = RV.id && P[at.get(RV.id)],
    c0 = own && eye(own[0], own[1], own[2]),
    from = c0 && c0[2] > 1 ? px3(c0) : [rW / 2, rH / 2],
    beat = calm ? 1 : 0.75 + 0.25 * Math.sin(performance.now() / 500);
  let n = 0;
  for (const x of RV.direct || []) {
    const p = P[at.get(x.id)];
    if (!p || n++ > 700) continue;
    const e = eye(p[0], p[1], p[2]);
    if (e[2] < 1.2) continue;
    const [a, b] = px3(e);
    if (a < -40 || a > rW + 40 || b < -40 || b > rH + 40) continue;
    const c = RCOL[p[3]],
      r = clamp((0.5 / e[2]) * cam3.f, 2, 9);
    if (thread) {
      rg.globalAlpha = 0.26;
      rg.strokeStyle = c;
      rg.lineWidth = 1;
      rg.beginPath();
      rg.moveTo(...from);
      rg.lineTo(a, b);
      rg.stroke();
    }
    rg.globalAlpha = 0.22 * beat;
    rg.fillStyle = c;
    rg.beginPath();
    rg.arc(a, b, r * 2.4, 0, 7);
    rg.fill();
    rg.globalAlpha = 1;
    rg.fillStyle = "#fff";
    rg.beginPath();
    rg.arc(a, b, r * 0.5, 0, 7);
    rg.fill();
  }
  rg.globalAlpha = 1;
}
/* The people as the Milky Way: a point for so many of them, in the colour of their part of life, once round the sky */
const STARP = 2500;
function milkyWay() {
  if (!hasFolk()) return;
  const L = figuresAt(RV.yf, "", STARP),
    n = L.length;
  for (let i = 0; i < n; i++) {
    const a = (i / n) * 6.283,
      r = 74 + (hsh(i) - 0.5) * 9,
      e = eye(Math.cos(a) * r, Math.sin(a) * 26 + (hsh(i + 0.5) - 0.5) * 13 + 6, Math.sin(a) * r);
    if (e[2] < 2) continue;
    const x = rW / 2 + (e[0] / e[2]) * cam3.f,
      y = rH / 2 - (e[1] / e[2]) * cam3.f;
    if (x < 0 || x > rW || y < 0 || y > rH) continue;
    const q = clamp((0.42 / e[2]) * cam3.f, 1.3, 5) * (L[i][1] ? 1.5 : 1);
    rg.globalAlpha = L[i][1] ? 0.95 : 0.7;
    rg.fillStyle = SEG[L[i][0]][4];
    rg.fillRect(x, y, q, q);
  }
  rg.globalAlpha = 1;
}
/* Each floor of the sky by its name */
function r_names(D, e) {
  if (e < 0.3) return;
  rg.globalAlpha = clamp((e - 0.3) * 2, 0, 0.9);
  rg.font = "600 13px Arial,Helvetica,sans-serif";
  rg.textAlign = "center";
  FLOOR.forEach((w, f) => {
    if (!D.n[f]) return;
    const q = eye(0, (2.5 - f) * 7 + 1.5, 0);
    if (q[2] < 1) return;
    const [x, y] = px3(q);
    rg.fillStyle = "rgba(5,12,26,.7)";
    const m = rg.measureText(w).width;
    rg.fillRect(x - m / 2 - 7, y - 14, m + 14, 20);
    rg.fillStyle = FCOL[f];
    rg.fillText(w, x, y + 1);
  });
  rg.globalAlpha = 1;
}
/* What stands in the room of a node: people for one that counts people, in the colours of their parts of life, and coins for money. One figure is a round number of them. */
function crowd() {
  const id = RV.id;
  if (!id || !RG) return null;
  const n = +id.slice(1),
    round = (v, max) =>
      [1, 2, 5]
        .flatMap((k) => [0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map((e) => k * 10 ** e))
        .sort((a, b) => a - b)
        .find((u) => v / u <= max),
    few = (v, w, max) => {
      const u = round(v, max);
      return { u, w: "Hver " + w[0] + " er " + (u === 1 ? "" : nf(u) + " ") + w[1] };
    };
  if (id[0] === "b" || id[0] === "o") {
    const v =
        id[0] === "b"
          ? RG.dep0[n].m.w / 1e9
          : RG.post0
              .get(id.slice(1))
              .a.filter((x) => x != null)
              .at(-1) || 1,
      q = few(v, ["mynt", "mrd. kr"], 130);
    return { t: "mon", n: Math.max(1, Math.round(v / q.u)), w: q.w };
  }
  if (id[0] === "m" && RG.dep0[n].fte) {
    const q = few(RG.dep0[n].fte, ["figur på galleriet", "årsverk"], 150);
    return { t: "one", L: () => Array(Math.round(RG.dep0[n].fte / q.u)).fill(["#dfe7f5"]), w: q.w };
  }
  if (!hasFolk()) return null;
  const seg2 = (f, w, max = 190) => {
    const top = Math.max(...RAHEAD.map((_, i) => SEG.reduce((a, __, k) => a + f(k, yearAt(i)), 0))),
      q = few(top, ["figur på galleriet", w], max);
    return {
      t: "one",
      w: q.w,
      L: (y) =>
        SEG.flatMap(([, , , , c], k) =>
          Array.from({ length: Math.round(f(k, y) / q.u) }, (_, i) => [c, i >= Math.round(f(k, RP.y) / q.u)]),
        ),
    };
  };
  if (id[0] === "g") return seg2((k, y) => (k === n ? segN(k, y) : 0), "mennesker");
  if (id[0] === "u") return seg2((k, y) => useN(FOLK.s[n], y, "", k), FOLK.s[n].many);
  if (id[0] === "k") return seg2((k, y) => segN(k, y, id.slice(1)), "innbyggere");
  const u =
    id[0] === "d" ? usesOf(n).sort((a, b) => useN(b[0], RP.y) - useN(a[0], RP.y))[0] : id[0] === "p" ? usesOf(parOf(id)[0])[0] : null;
  return u ? seg2((k, y) => useN(u[0], y, "", k), u[0].many) : seg2((k, y) => segN(k, y), "innbyggere i landet");
}
function drawSky() {
  const D = dotsOf(),
    e = 1 - Math.min(1, RV.z);
  cam3.f = Math.min(rW, rH) * 0.85;
  cam3.a = RV.yaw + RV.lx * 0.3 + (calm ? 0 : performance.now() / 90000);
  cam3.b = RV.pitch + RV.ly * 0.2 - 0.22 * e;
  const B2 = RV.sx || [0, 0, 0];
  cam3.x = B2[0] * (1 - e) - Math.sin(cam3.a) * 92 * e;
  cam3.y = B2[1] * (1 - e) + 26 * e;
  cam3.z = B2[2] * (1 - e) - Math.cos(cam3.a) * 92 * e;
  milkyWay();
  points(D.Q, 0.5 + 0.4 * e, 0.5);
  if (e < 0.5) r_lights(D.Q, D.at, 1);
  r_names(D, e);
}
/* ---- The nodes around: where on the screen each stands. The room decides the order and the side, the screen how many there is space for. ---- */
const small = () => rW < 720,
  cardW = () => (small() ? rW - 20 : Math.min([300, 340, 430, 620, 720][RV.lev], rW * [0.4, 0.4, 0.44, 0.52, 0.56][RV.lev]));
function place() {
  const L = RV.all,
    cw = cardW(),
    top = small() ? 132 : 88,
    bot = rH - (small() ? 94 : rH > 700 ? 118 : 100) - (RV.walk && !small() ? 62 : 0), // room for the bar of the one who is followed
    nW = small() ? (rW - 28) / 2 : Math.min(236, (rW - cw) / 2 - 34),
    rh = 68;
  RV.nw = nW;
  RV.doors = [];
  $("rper").hidden = !!RV.id || !hasLife() || !(RV.style === "liv" || (RV.style === "rom" && hasFolk()));
  $("rin").hidden = !!RV.id || RV.style !== "rom" || CONST() < 0;
  if (!RV.id && RV.style === "liv") return placeLiv(top, bot);
  if (!RV.id) return r_placeOut(top, bot, nW);
  if (small() && RV.walk) return []; // on a phone the one who is followed has the room of the cards
  if (small()) {
    const y0 = RV.lev > 2 ? bot - rh + 4 : top + (bot - top) * 0.6 + 22,
      rows = Math.max(1, Math.floor((bot - y0 + 6) / (rh + 4))),
      M2 = mixT(L, rows * 2, 2);
    return M2.map((x, i) => ({ ...x, sx: 10 + nW / 2 + (i % 2) * (nW + 8), sy: y0 + rh / 2 + Math.floor(i / 2) * (rh + 4), d: 6 }));
  }
  const side = (rW - cw) / 2,
    rows = Math.max(1, Math.floor((bot - top) / rh));
  if (RV.style === "rom") {
    // Arches along the wall, as many to each side as there is width for, each with the names there is height for
    const f = hallF(),
      per = Math.max(1, Math.min(4, Math.floor((side - 12) / 158))),
      G3 = groupT(L),
      pages = Math.max(1, Math.ceil(G3.length / (per * 2))),
      pg = ((RV.page % pages) + pages) % pages,
      now = G3.slice(pg * per * 2, (pg + 1) * per * 2),
      half = Math.ceil(now.length / 2),
      O = [];
    RV.pages = pages;
    now.forEach(([t, M2], i) => {
      const s = i < half ? -1 : 1,
        n = s < 0 ? half : now.length - half,
        c = s < 0 ? i : i - half,
        cell = (side - 12) / n,
        w = Math.min(290, cell) - 16,
        sx = s < 0 ? 6 + cell * (c + 0.5) : rW - side + 6 + cell * (c + 0.5),
        a0 = Math.atan((sx - w / 2 - rW / 2) / f),
        a1 = Math.atan((sx + w / 2 - rW / 2) / f),
        m = (a0 + a1) / 2,
        y0 = Math.max(top + 52, hallY(HA - 1.2, m)),
        y1 = Math.min(bot, hallY(0.4, m)),
        dn = Math.max(1, Math.min(7, Math.floor((y1 - y0) / 64))),
        gap = Math.min(74, (y1 - y0) / dn),
        skip = (RV.tpage?.[t] || 0) * dn,
        Z = M2.slice(skip, skip + dn);
      RV.doors.push({ t, a0, a1, sx, y: Math.max(top, y0 - 52), all: M2.length, dn });
      Z.forEach((x, k) => O.push({ ...x, sx, sy: y0 + gap * (k + 0.5), d: 8, bw: w - 12, g: t, side: s }));
    });
    ports(O);
    return O;
  }
  // The types to the left and the right, each in one block, in the order of the floors, so that everything of one kind is reached by one branch
  const M2 = mixT(L, rows * 2, RV.style === "pyr" ? 3 : 2),
    H = [[], []];
  for (const [t, v] of groupT(M2).sort((a, b) => RT[a[0]][2] - RT[b[0]][2])) {
    const k = H[0].length <= H[1].length ? 0 : 1;
    H[k].push(...v.map((x) => ({ ...x, g: t })));
  }
  const O = H.flatMap((Z, s) => {
    const breaks = Z.reduce((n, x, i) => n + (i && x.g !== Z[i - 1].g ? 1 : 0), 0),
      gap = Math.min(80, (bot - top - breaks * 9) / Math.max(1, Z.length)),
      tall = gap * Z.length + breaks * 9;
    let y = (top + bot) / 2 - tall / 2;
    return Z.map((x, i) => {
      if (i && x.g !== Z[i - 1].g) y += 9;
      const sy = y + gap / 2,
        v = (sy - (top + bot) / 2) / ((bot - top) / 2 || 1), // −1 on top, 1 at the bottom
        room = Math.max(0, side - nW - 100),
        inn = RV.style === "pyr" ? room * (0.5 - v * 0.45) : room * (0.15 + 0.75 * v * v);
      y += gap;
      return {
        ...x,
        side: s ? 1 : -1,
        sx: s ? rW - 9 - nW / 2 - inn : 9 + nW / 2 + inn,
        sy,
        d: RV.style === "sky" ? 7 + hsh(i + 3 * s) * 4 : 8 - v * 1.5,
      };
    });
  });
  ports(O);
  return O;
}
/* Where each type leaves the card: one port for each, on the side its nodes are, at the height of the middle of them and never on top of another */
function ports(O) {
  const n = new Map(groupT(RV.all).map(([t, v]) => [t, v.length]));
  RV.ports = [];
  for (const s of [-1, 1]) {
    const m = new Map();
    for (const x of O) if (x.side === s) m.set(x.g, [...(m.get(x.g) || []), x.sy]);
    [...m].forEach(([t, Y]) => RV.ports.push({ t, side: s, want: Y.reduce((a, b) => a + b, 0) / Y.length, n: n.get(t) }));
  }
}
/* From outside: the heaviest nodes of each floor, beside the pyramid */
function r_placeOut(top, bot, nW) {
  RV.ports = [];
  const rows = Math.max(3, Math.floor((bot - top) / 58)),
    L = mixT(RV.all, small() ? Math.min(8, rows) : rows * 2, small() ? 1 : 2),
    F = L.sort((a, b) => RT[nodeT(a.id)][2] - RT[nodeT(b.id)][2]);
  if (small())
    return F.map((x, i) => ({
      ...x,
      sx: 10 + nW / 2 + (i % 2) * (nW + 8),
      sy: bot - 30 - (Math.ceil(F.length / 2) - 1 - Math.floor(i / 2)) * 62,
      d: 6,
    }));
  return [0, 1].flatMap((s) => {
    const Z = F.filter((_, i) => i % 2 === s);
    return Z.map((x, i) => {
      const v = (i + 0.5) / Z.length;
      return {
        ...x,
        sx: s ? rW - 12 - nW / 2 - (1 - v) * rW * 0.13 : 12 + nW / 2 + (1 - v) * rW * 0.13,
        sy: top + v * (bot - top),
        d: 8,
      };
    });
  });
}
const groupT = (L) => {
  const m = new Map();
  // Round a person: first what happens to them, then what they can get and the laws under it
  if (RV.id?.[0] === "q") for (const t of ["evt", "svc", "law", "use", "org"]) m.set(t, []);
  for (const t of RTK) m.has(t) || m.set(t, []);
  for (const x of L) m.get(nodeT(x.id)).push(x);
  return [...m].filter(([, v]) => v.length);
};
/* So many of them, with every type there: some of each first, and then more of those that have more. The page is which part of the list one sees. */
function mixT(L, max, each) {
  const G3 = groupT(L),
    n = new Map(G3.map(([t]) => [t, 0]));
  let left = Math.min(max, L.length),
    go = true;
  for (let lim = each; left > 0 && go; lim += 2) {
    go = false;
    for (const [t, v] of G3)
      while (left > 0 && n.get(t) < Math.min(lim, v.length)) {
        n.set(t, n.get(t) + 1);
        left--;
        go = true;
      }
    if (!go && G3.some(([t, v]) => n.get(t) < v.length)) go = true;
  }
  RV.pages = Math.max(1, ...G3.map(([t, v]) => (n.get(t) ? Math.ceil(v.length / n.get(t)) : 1)));
  const pg = ((RV.page % RV.pages) + RV.pages) % RV.pages;
  return G3.flatMap(([t, v]) => {
    const k = n.get(t);
    if (!k) return [];
    const a = (pg * k) % Math.max(1, Math.ceil(v.length / k) * k);
    return v.slice(a, a + k);
  });
}
/* ---- The ties. A branch for each type leaves the card at its own port, and parts into one line for each node. The arrow points at the one that rests on the other. ---- */
/* The colour of a node: of its type, and for a part of life its own */
const colOf = (id) =>
    id[0] === "q" && PERS[+id.slice(1)]
      ? SEG[SEG.findIndex((s) => PERS[+id.slice(1)][1] >= s[2] && PERS[+id.slice(1)][1] <= s[3])][4]
      : id[0] === "h" && LIV[+id.slice(1)].d
        ? "#ffd24a"
        : id[0] === "g"
          ? SEG[+id.slice(1)][4]
          : RCOL[nodeT(id)],
  RESTS = new Set(["reg", "guide", "svc", "form", "err", "sol", "bill", "kom", "use", "seg"]); // these rest on a law; from one of them the way to the law goes the other way
function cables(now) {
  if (!RV.id || small() || !RV.ports) return portsAt(null);
  const me = nodeT(RV.id),
    hot = RV.nb[RV.hot],
    lx = -RV.lx * 7,
    Lc = rW / 2 + lx - RV.cw / 2,
    Rc = rW / 2 + lx + RV.cw / 2,
    at = new Map();
  for (const s of [-1, 1]) {
    const P = RV.ports.filter((p) => p.side === s).sort((a, b) => a.want - b.want),
      y0 = RV.ct + 26,
      y1 = RV.cb - 26,
      gap = Math.min(40, (y1 - y0) / Math.max(1, P.length - 1));
    P.forEach((p, i) => (p.y = Math.max(clamp(p.want, y0, y1), i ? P[i - 1].y + gap : y0)));
    for (let i = P.length - 1; i >= 0; i--) P[i].y = Math.min(P[i].y, y1 - (P.length - 1 - i) * gap);
    P.forEach((p) => at.set(p.t, { x: s < 0 ? Lc : Rc, y: p.y, s }));
  }
  portsAt(at);
  // When the law lies open, the chosen tie begins in the paragraphs it is about
  const tiles2 =
    hot?.at?.length && RV.lev === 3 && RV.id[0] === "d"
      ? hot.at
          .slice(0, 12)
          .map((j) => $("rcard").querySelector('[data-go="p' + RV.id.slice(1) + "." + j + '"]'))
          .filter(Boolean)
      : [];
  if (RV.lit !== tiles2.map((x) => x.dataset.go).join()) {
    RV.lit = tiles2.map((x) => x.dataset.go).join();
    for (const b of $("rcard").querySelectorAll(".lit")) b.classList.remove("lit");
    tiles2.forEach((b) => b.classList.add("lit"));
  }
  const top = {};
  for (const x of RV.nb) top[x.g] = Math.max(top[x.g] || 0, x.w || 0);
  const draw1 = (x, i) => {
    const p = at.get(x.g);
    if (!p || !x.e) return;
    const c = colOf(x.id),
      on = x === hot,
      kin = hot && x.g === hot.g,
      ex = x.nx - (p.s * (x.bw || RV.nw)) / 2 - p.s * 2,
      ey = x.ny,
      sx = p.x + p.s * 14,
      jx = sx + p.s * Math.max(16, Math.abs(ex - sx) * 0.3), // the branch goes so far as one
      w = on ? 5 : 1.6 + 2.2 * Math.sqrt((x.w || 0) / (top[x.g] || 1)),
      path = () => {
        rg.beginPath();
        rg.moveTo(sx, p.y);
        rg.lineTo(sx + (jx - sx) * 0.4, p.y);
        rg.bezierCurveTo(jx, p.y, (jx + ex) / 2, ey, ex - p.s * 9, ey);
      };
    rg.globalAlpha = RV.grow * (on ? 1 : kin ? 0.75 : 0.42);
    rg.strokeStyle = c;
    if (on) {
      rg.lineWidth = 15;
      rg.globalAlpha = 0.22 * RV.grow;
      path();
      rg.stroke();
      rg.globalAlpha = RV.grow;
    }
    rg.lineWidth = w;
    rg.setLineDash(x.way ? [2, 7] : x.ki ? [9, 6] : []);
    path();
    rg.stroke();
    rg.setLineDash([]);
    // Which way: to the node when it rests on this one, and to the card when this one rests on it
    const up = x.g === "dep" || x.g === "mon" || (RESTS.has(me) && (x.g === "law" || x.g === "par")) || (me === "reg" && x.g === "law"),
      ax = up ? sx + p.s * 1 : ex,
      ay = up ? p.y : ey,
      q = up ? -p.s : p.s,
      z = on ? 9 : 6;
    rg.fillStyle = c;
    rg.beginPath();
    rg.moveTo(ax, ay);
    rg.lineTo(ax - q * z * 1.3, ay - z * 0.8);
    rg.lineTo(ax - q * z * 1.3, ay + z * 0.8);
    rg.fill();
    if (!calm)
      for (let k = 0; k < (on ? 3 : 1); k++) {
        let t = (now / (on ? 1300 : 2400) + hsh(i) + k / 3) % 1;
        if (up) t = 1 - t;
        const u = 1 - t,
          b = (a0, a1, a2, a3) => u * u * u * a0 + 3 * u * u * t * a1 + 3 * u * t * t * a2 + t * t * t * a3;
        rg.fillStyle = "#fff";
        rg.beginPath();
        rg.arc(b(sx, jx, (jx + ex) / 2, ex), b(p.y, p.y, ey, ey), on ? 3 : 1.7, 0, 7);
        rg.fill();
      }
    rg.globalAlpha = 1;
  };
  RV.nb.forEach((x, i) => x !== hot && draw1(x, i));
  if (hot) draw1(hot, RV.hot);
  if (tiles2.length && at.get(hot.g)) {
    const p = at.get(hot.g),
      o = $("rc").getBoundingClientRect(),
      b = $("rcard").querySelector(".rbd").getBoundingClientRect(),
      q = $("rtl").getContext("2d");
    q.strokeStyle = RCOL[hot.g];
    q.lineWidth = 2;
    q.globalAlpha = 0.9;
    for (const el3 of tiles2) {
      const r = el3.getBoundingClientRect(),
        y = clamp(r.top + r.height / 2, b.top + 4, b.bottom - 4) - o.top,
        x = (p.s < 0 ? r.left : r.right) - o.left;
      q.beginPath();
      q.moveTo(x, y);
      q.bezierCurveTo(x + p.s * 40, y, p.x - p.s * 40, p.y, p.x, p.y);
      q.stroke();
    }
  }
}
/* In the hall a runner is laid on the floor from the card to each arch, and the chosen tie goes the whole way to its name */
function runners(now) {
  portsAt(null);
  if (!RV.id || small() || RV.z < 0.6) return;
  const hot = RV.nb[RV.hot],
    y0 = Math.min(rH - 6, RV.cb + 8),
    cx = rW / 2 - RV.lx * 7;
  const path = (x, y) => {
    rg.beginPath();
    rg.moveTo(cx + Math.sign(x - cx) * RV.cw * 0.3, y0);
    rg.bezierCurveTo(cx + (x - cx) * 0.5, y0 + 46, x, y0 + 40, x, y);
  };
  for (const d of [...(RV.doors || [])].sort((a, b) => (a.t === hot?.g) - (b.t === hot?.g))) {
    const on = d.t === hot?.g,
      c = RCOL[d.t],
      x = d.sx - RV.lx * 29,
      y = hallY(0.1, (d.a0 + d.a1) / 2);
    for (const [w, a] of on
      ? [
          [26, 0.22],
          [12, 0.95],
        ]
      : [[7, 0.5]]) {
      rg.globalAlpha = a * RV.grow;
      rg.strokeStyle = c;
      rg.lineWidth = w;
      path(x, y);
      rg.stroke();
    }
    rg.globalAlpha = 1;
  }
  if (!hot?.e) return;
  // Along the wall behind the names, from the frame to the chosen one
  const s = hot.side,
    c = colOf(hot.id),
    sx = cx + (s * RV.cw) / 2,
    ex = hot.nx - (s * hot.bw) / 2,
    sy = clamp(hot.ny, RV.ct + 24, RV.cb - 24);
  for (const [w, a] of [
    [15, 0.22],
    [4.5, 1],
  ]) {
    rg.globalAlpha = a * RV.grow;
    rg.strokeStyle = c;
    rg.lineWidth = w;
    rg.setLineDash(w < 9 && (hot.ki || hot.way) ? [10, 6] : []);
    rg.beginPath();
    rg.moveTo(sx, sy);
    rg.bezierCurveTo(sx + s * 40, sy, ex - s * 40, hot.ny, ex, hot.ny);
    rg.stroke();
  }
  rg.setLineDash([]);
  rg.globalAlpha = 1;
  if (!calm)
    for (let k = 0; k < 3; k++) {
      const t = (now / 1300 + k / 3) % 1;
      rg.fillStyle = "#fff";
      rg.beginPath();
      rg.arc(sx + (ex - sx) * t, sy + (hot.ny - sy) * (t * t * (3 - 2 * t)), 3, 0, 7);
      rg.fill();
    }
}
/* The ports themselves: the sign of the type and how many there are */
function portsAt(at) {
  const B = $("rpo"),
    d = Math.min(innerWidth < 761 ? 2 : 4, devicePixelRatio || 1),
    t = $("rtl");
  if (t.width !== Math.round(rW * d) || t.height !== Math.round(rH * d)) {
    t.width = Math.round(rW * d);
    t.height = Math.round(rH * d);
  }
  const q = t.getContext("2d");
  q.setTransform(d, 0, 0, d, 0, 0);
  q.clearRect(0, 0, rW, rH);
  const key = at ? RV.ports.map((p) => p.t + p.n + p.side).join() : "";
  if (B.dataset.k !== key) {
    B.dataset.k = key;
    B.replaceChildren(
      ...(at
        ? RV.ports.map((p) =>
            el(
              "button",
              {
                type: "button",
                class: "rport" + (p.side < 0 ? " l" : ""),
                "data-t": p.t,
                style: "--c:" + RCOL[p.t],
                title: "Bare " + RT[p.t][1].toLowerCase(),
                onclick: () => setOn(RV.on.size === 1 && RV.on.has(p.t) ? new Set(RTK) : new Set([p.t])),
              },
              rsign(p.t, 17),
              el("b", {}, nf(p.n)),
            ),
          )
        : []),
    );
  }
  if (!at) return;
  const h = RV.nb[RV.hot]?.g;
  for (const b of B.children) {
    const p = at.get(b.dataset.t);
    b.style.transform = "translate(" + p.x.toFixed(1) + "px," + p.y.toFixed(1) + "px) translate(" + (p.s < 0 ? "-70%" : "-30%") + ",-50%)";
    b.style.opacity = RV.grow.toFixed(2);
    b.classList.toggle("on", b.dataset.t === h);
  }
}
/* What the chosen tie says, in words at the foot of the card, and where it leads on */
const RONW = new Map();
function why() {
  const x = RV.nb[RV.hot],
    B = $("rcard").querySelector(".rwy");
  if (!B) return;
  if (!x || !RV.id) return B.replaceChildren();
  const g2 = nodeT(x.id),
    par = x.at?.length && RDOC.get(+RV.id.slice(1)) ? x.at.slice(0, 5).map((j) => parN(RDOC.get(+RV.id.slice(1)).s[j][0])) : [];
  B.style.setProperty("--c", RCOL[g2]);
  B.replaceChildren(
    rsign(g2, 18),
    el(
      "span",
      {},
      el("b", {}, nodeN(x.id)),
      ": " +
        (x.way
          ? "nås forbi " + x.way.map((w) => nodeN(w)).join(" og ")
          : (x.why || "henger sammen med denne") + (par.length > 1 ? " (" + par.join(", ") + (x.at.length > 5 ? " …" : "") + ")" : "")) +
        "." +
        (x.ki ? " KI har koblet dem. Ikke validert." : ""),
    ),
  );
  const show2 = (m) => {
    if (RV.nb[RV.hot] !== x || !x.e) return;
    x.e.querySelector(".on2")?.remove();
    x.e.lastChild.append(
      el(
        "span",
        { class: "on2" },
        [...m]
          .slice(0, 6)
          .map(([t, n]) => el("i", { style: "--c:" + RCOL[t], title: n + " " + RT[t][1].toLowerCase() }, rsign(t, 13), nf(n))),
      ),
    );
  };
  if (RONW.has(x.id)) return show2(RONW.get(x.id));
  setTimeout(() => {
    if (RV.nb[RV.hot] !== x) return;
    ties(x.id, false).then((L) => {
      const m = new Map(groupT(L).map(([t, v]) => [t, v.length]));
      RONW.set(x.id, m);
      show2(m);
    });
  }, 160);
}
/* ---- Drawing ---- */
function rdraw(now) {
  rraf = 0;
  const B = R0();
  if (!B || B.hidden || !rg) return;
  const dt = Math.min(0.05, (now - (RV.tick || now)) / 1000);
  RV.tick = now;
  const d = Math.min(innerWidth < 761 ? 2 : 4, devicePixelRatio || 1),
    q = $("rc");
  if (B.clientWidth !== rW || B.clientHeight !== rH || q.width !== Math.round(rW * d)) {
    rW = B.clientWidth;
    rH = B.clientHeight;
    q.width = Math.round(rW * d);
    q.height = Math.round(rH * d);
    rsay();
    around();
  }
  cam3.h = 0.5;
  rg.setTransform(d, 0, 0, d, 0, 0);
  const s = rg.createLinearGradient(0, 0, 0, rH);
  s.addColorStop(0, "#0b1c38");
  s.addColorStop(1, "#050b18");
  rg.fillStyle = s;
  rg.fillRect(0, 0, rW, rH);
  // Where things are on their way to
  let moving = false;
  const to = (k, v, sp) => {
    const u = calm ? v : RV[k] + (v - RV[k]) * Math.min(1, dt * sp);
    if (Math.abs(u - v) > 0.002) moving = true;
    RV[k] = Math.abs(u - v) > 0.002 ? u : v;
  };
  to("z", RV.id ? Math.max(1, RV.lev) : 0, 3.2);
  to("y3", flY(RV.id ? RT[nodeT(RV.id)][2] : 5), 3.4);
  to("lx", RV.mx || 0, 5);
  to("ly", RV.my || 0, 5);
  to("yaw", RV.yawT || 0, 3.4);
  to("pitch", RV.pitchT || 0, 4);
  to("grow", 1, 5.5);
  if (hasFolk()) to("yf", yExact(), playing ? 9 : 1.6);
  to("dx", 0, 4.2);
  to("dz", 0, 3.6);
  if (RV.star) {
    RV.sx = RV.sx.map((v, i) => (calm ? RV.star[i] : v + (RV.star[i] - v) * Math.min(1, dt * 2.6)));
    if (RV.sx.some((v, i) => Math.abs(v - RV.star[i]) > 0.02)) moving = true;
  }
  RV.style === "pyr"
    ? drawPyr()
    : RV.style === "rom"
      ? RV.z < 0.55
        ? drawHouse(now)
        : drawHall()
      : RV.style === "liv"
        ? drawLiv(now, dt)
        : drawSky();
  if (RV.id) {
    const v = rg.createRadialGradient(rW / 2, rH / 2, rH * 0.2, rW / 2, rH / 2, rW * 0.62);
    v.addColorStop(0, "rgba(5,12,26,.1)");
    v.addColorStop(1, "rgba(5,12,26,.62)");
    rg.fillStyle = v;
    rg.fillRect(0, 0, rW, rH);
  }
  if (RV.id) {
    const k = $("rcard");
    RV.cw = k.offsetWidth;
    RV.ct = small() ? k.offsetTop : k.offsetTop - k.offsetHeight / 2;
    RV.cb = RV.ct + k.offsetHeight;
  }
  RV.style === "rom" ? runners(now) : cables(now);
  // The nodes hang in the room, and shift a little with the eye, the near ones most
  for (const x of RV.nb) {
    if (!x.e) continue;
    const par = 26 / x.d,
      gx = 1 - (1 - RV.grow) * 0.55;
    x.nx = rW / 2 + (x.sx - rW / 2) * gx - RV.lx * par * 9;
    x.ny = rH / 2 + (x.sy - rH / 2) * gx + RV.ly * par * 5;
    x.e.style.transform =
      "translate(" + x.nx.toFixed(1) + "px," + x.ny.toFixed(1) + "px) translate(-50%,-50%) scale(" + (0.4 + 0.6 * RV.grow).toFixed(3) + ")";
    x.e.style.opacity = RV.grow.toFixed(2);
  }
  const card = $("rcard");
  card.style.transform =
    "translate(-50%," +
    (small() ? "0" : "-50%") +
    ") translate(" +
    (-RV.lx * 7).toFixed(1) +
    "px," +
    (RV.ly * 4).toFixed(1) +
    "px) scale(" +
    ((0.55 + 0.45 * RV.grow) * (1 + RV.acc * 0.06)).toFixed(3) +
    ")";
  card.style.opacity = RV.grow.toFixed(2);
  if (moving || !calm) rwake();
}
const rwake = () => {
  if (!rraf && isReise() && !document.hidden) rraf = requestAnimationFrame(rdraw);
};
document.addEventListener("visibilitychange", () => !document.hidden && isReise() && rwake());
/* ---- What is shown: the card in front, the nodes around, the types, and the way that has been walked ---- */
function rcardNow(still) {
  const id = RV.id,
    c = $("rcard"),
    t = id && nodeT(id),
    my = (RV.job = (RV.job || 0) + 1);
  c.hidden = !id;
  R0().dataset.lev = RV.lev;
  R0().dataset.style = RV.style;
  if (!id) return;
  c.style.setProperty("--c", colOf(id));
  const head = el(
    "header",
    {},
    nsign(id, RV.lev > 2 ? 34 : 52),
    el("div", {}, el("small", {}, RT[t][0]), el("h2", { id: "rh" }, nodeN(id))),
    el("button", { type: "button", class: "rshut", onclick: shutCard }, "Lukk"),
  );
  const box = el("div", { class: "rbd", tabindex: "0" }, el("p", { class: "soft" }, "Henter …")),
    top0 = still ? c.querySelector(".rbd")?.scrollTop : 0;
  if (still) box.replaceChildren(...(c.querySelector(".rbd")?.childNodes || []));
  c.replaceChildren(
    head,
    box,
    el("p", { class: "rwy", "aria-live": "off" }),
    el("footer", {}, el("button", { type: "button", class: "lnk", onclick: () => openWin(rspec(id)) }, "Alle detaljer")),
  );
  if (!rspec(id)) c.lastChild.remove();
  tell(id, RV.lev)
    .then((L) => {
      if (my !== RV.job) return;
      head.querySelector("h2").textContent = nodeN(id);
      box.replaceChildren(...L.filter(Boolean));
      if (top0) box.scrollTop = top0;
      why();
      RV.crowd = crowd();
      rsay();
      measure();
    })
    .catch(() => my === RV.job && box.replaceChildren(el("p", {}, "Dette kom ikke fram. Prøv igjen.")));
  measure();
}
const rspec = (id) => {
  const n = +id.slice(1);
  switch (id[0]) {
    case "d":
      return specOf(docRow(n));
    case "g":
    case "u":
    case "h":
    case "a":
    case "w":
    case "q":
      return null;
    case "n":
      return { t: "org", k: ORG.o[n][0] };
    case "p":
      return specOf(docRow(parOf(id)[0]));
    case "s":
      return { t: "svc", k: n };
    case "f":
      return { t: "form", k: n };
    case "m":
    case "b":
      return { t: "dept", k: RG.dep0[n].dep };
    case "o":
      return { t: "money", r: RG.post0.get(id.slice(1)) };
    case "k":
      return KS.rows.find((r) => r.id === id);
    case "e":
      return { t: "feil", k: n };
    case "l":
      return RG.sol0[n];
    default:
      return RG.bill0[n];
  }
};
function measure() {
  const c = $("rcard");
  c.style.width = cardW() + "px";
  RV.cw = c.offsetWidth;
  RV.ct = small() ? c.offsetTop : c.offsetTop - c.offsetHeight / 2;
  RV.cb = RV.ct + c.offsetHeight;
  rwake();
}
/* The names around */
function around() {
  if (!RG) return;
  const B = $("rnb"),
    held = B.contains(document.activeElement);
  RV.nb = place();
  RV.hot = Math.min(RV.hot ?? 0, RV.nb.length - 1);
  B.replaceChildren(
    ...RV.nb
      .map((x, i) => {
        const t = nodeT(x.id);
        x.e = el(
          "button",
          {
            type: "button",
            class: "rn r-" + t,
            style: "--c:" + colOf(x.id) + ";width:" + (x.bw || RV.nw) + "px",
            onclick: () => ride(x.id, x),
            onpointerenter: () => hotN(i),
            onfocus: () => hotN(i),
          },
          nsign(x.id, RV.style === "liv" && !RV.id ? (R0().dataset.low ? 18 : 24) : 34),
          el(
            "span",
            {},
            RV.style === "liv" && !RV.id ? null : el("small", {}, RT[t][0]),
            el("b", {}, (RV.style === "liv" && !RV.id && x.id[0] === "h" && LIV[+x.id.slice(1)].k) || nodeN(x.id)),
            RV.style === "liv" && !RV.id && x.id[0] === "h" ? el("small", { class: "by" }, LIV[+x.id.slice(1)].d ? "Digdir" : "KI") : null,
            x.way ? el("small", {}, "forbi " + x.way.map((w) => nodeN(w)).join(" og ")) : x.why ? el("small", {}, x.why) : null,
          ),
        );
        return x;
      })
      .map((x) => x.e),
    ...(RV.id && RV.style === "rom" && !small()
      ? RV.doors.map((d) =>
          el(
            "button",
            {
              type: "button",
              class: "rdr",
              style: "--c:" + RCOL[d.t] + ";left:" + d.sx + "px;top:" + d.y + "px",
              title: wayN(d.t) + ". Vis flere",
              onclick: () => {
                (RV.tpage ||= {})[d.t] = (RV.tpage[d.t] || 0) + 1;
                if (RV.tpage[d.t] * d.dn >= d.all) RV.tpage[d.t] = 0;
                around();
              },
            },
            rsign(d.t, 20),
            el("b", {}, RT[d.t][1]),
            " " + nf(d.all),
          ),
        )
      : []),
  );
  if (held) R0().focus({ preventScroll: true });
  hotN(RV.hot);
  why();
  const M2 = $("rmore");
  M2.hidden = RV.pages < 2;
  M2.textContent = RV.style === "liv" && !RV.id ? "Flere hendelser (" + (RV.all.length - RV.nb.length) + ")" : "Flere veier";
  measure();
}
function hotN(i) {
  RV.hot = i;
  const other = !RV.nb[i]?.e?.classList.contains("hot");
  RV.nb.forEach((x, k) => x.e?.classList.toggle("hot", k === i));
  if (other) why();
  rwake();
}
function rsay() {
  const D = rdots,
    L = [];
  const rom2 = RV.style === "rom",
    liv2 = RV.style === "liv";
  $("rlb").hidden = !liv2 || !!RV.id || (A.id === "borgerreisen" && !$("app").matches(".full"));
  R0().dataset.out = RV.id ? "" : "1";
  if (liv2) L.push("Høyden er hvor mange de er, og fargen er hvor de er", "Figurene viser hvordan de kommer og går", WHOSE());
  else if (!rom2) L.push(RV.style === "sky" ? "Hver stjerne er en rad i utvalget" : "Hvert punkt på veggen er en rad i utvalget");
  if (rom2 && RV.id && RV.direct?.length && RV.crowd?.t !== "mon")
    L.push(RV.direct.length > 260 ? "Hver stol er om lag " + Math.ceil(RV.direct.length / 200) + " koblinger" : "Hver stol er en kobling");
  if (rom2 && RV.id && RV.crowd) L.push(RV.crowd.w);
  else if (hasFolk() && !liv2)
    L.push(
      RV.style === "sky"
        ? "Melkeveien er menneskene, ett punkt for " + nf(STARP)
        : "Hver figur er " +
            nf(FIGURE) +
            " innbyggere, og de " +
            nf(figuresAt(yNow(), "", FIGURE).length) +
            " figurene er alle som bor i landet" +
            (RV.yr ? " i " + yNow() : ""),
    );
  if (RV.style === "pyr" && D?.coins) L.push("Hver mynt er " + COIN + " mrd. kr statlige utgifter");
  if (RV.nb.some((x) => x.ki) && RV.id) L.push("Stiplet: KI har koblet dem");
  $("rfs").textContent = $("app").matches(".full") ? "Avslutt fullskjerm" : "Fullskjerm";
  const tight = rH < 620 || small();
  $("rsay").hidden = (tight && !(liv2 && !RV.id)) || !!RV.walk || (RV.id && rW < 1400);
  R0().classList.toggle("whose", tight && liv2 && !RV.id);
  $("rhl").hidden = rW < (liv2 ? 1380 : 1120);
  R0().classList.toggle("low", rH < 560);
  R0().classList.toggle("nar", rW < 1420);
  $("rsay").textContent = (tight ? [WHOSE()] : L).map((x) => x + ".").join(" ");
}
/* Who chose the events. It stands in the picture on every screen, also where there is no room for the rest of the words. */
const WHOSE = () =>
  "Digdir arbeider med " + nf(LIV.filter((e) => e.d).length) + " av hendelsene. De merket KI har KI valgt, og de er ikke validert";
/* What a way leads to. From a law it is more than what is made under the law: also what only refers to it. */
const wayN = (t) =>
  RT[t][1] +
  (RV.id?.[0] === "d" && DATA.docs[+RV.id.slice(1)][1] === 0 && ["law", "reg", "guide"].includes(t)
    ? ": bygger på loven eller viser til den"
    : "");
/* The types as switches. With all on, a press on one leaves only that one. */
function rtypes() {
  const n = new Map(RTK.map((t) => [t, 0]));
  for (const x of RV.direct || []) n.set(nodeT(x.id), n.get(nodeT(x.id)) + 1);
  const all = RV.on.size === RTK.length,
    held = [...$("rty").children].indexOf(document.activeElement);
  $("rty").replaceChildren(
    el("button", { type: "button", "aria-pressed": all, onclick: () => setOn(new Set(RTK)) }, "Alle veier"),
    ...RTK.map((t, i) =>
      el(
        "button",
        {
          type: "button",
          "aria-pressed": !all && RV.on.has(t),
          style: "--c:" + RCOL[t],
          class: n.get(t) ? "" : "far",
          title: n.get(t) ? wayN(t) : RT[t][1] + ": ingen rett herfra. Trykk for å hoppe forbi det som er imellom.",
          onclick: () => {
            const o = new Set(all ? [] : RV.on);
            o.has(t) ? o.delete(t) : o.add(t);
            setOn(o.size ? o : new Set(RTK));
          },
        },
        rsign(t, 18),
        RT[t][1],
        n.get(t) ? el("small", {}, nf(n.get(t))) : null,
      ),
    ),
  );
  if (held >= 0) ($("rty").children[held] || R0()).focus({ preventScroll: true });
}
function setOn(o) {
  RV.on = o;
  RV.page = RV.hot = 0;
  RV.tpage = {};
  load();
}
function rtrail() {
  const L = RV.trail.slice(-(small() ? 2 : 6));
  $("rtr").replaceChildren(
    el("button", { type: "button", onclick: () => outside() }, A.name || "Utvalget"),
    ...L.map((id, i) =>
      el(
        "button",
        {
          type: "button",
          style: "--c:" + RCOL[nodeT(id)],
          onclick: () => ((RV.trail = RV.trail.slice(0, RV.trail.length - L.length + i)), ride(id, null, 1)),
        },
        rsign(nodeT(id), 16),
        el("span", {}, nodeN(id)),
      ),
    ),
  );
  $("rlv").replaceChildren(
    ...RLEV.map((w, i) =>
      el(
        "button",
        { type: "button", "aria-pressed": RV.lev === i, disabled: i > 0 && !RV.id && !RV.nb.length, onclick: () => levGo(i) },
        el("span", {}, w),
      ),
    ),
  );
}
/* The nodes that can be reached from here */
async function load(stay) {
  const my = (RV.ask = (RV.ask || 0) + 1);
  await graph();
  let L;
  if (!RV.id && RV.style === "liv") {
    L = RV.direct = hasLife()
      ? LORD.filter((i) => A.id !== "borgerreisen" || vis.some((r) => r.liv === i)).map((i) => ({
          id: "h" + i,
          w: 1,
          why: evSays(LIV[i]),
        }))
      : [];
  } else if (!RV.id) {
    const seen = new Set();
    L = vis.map((r) => ({ id: nodeId(r), w: r.size || 0 })).filter((x) => x.id && !seen.has(x.id) && seen.add(x.id));
    const top = {};
    for (const x of L)
      if (x.id[0] === "d")
        x.w =
          (RG.svc.get(+x.id.slice(1)) || []).length * 5 +
          (RG.down.get(+x.id.slice(1)) || []).length +
          (RG.form.get(+x.id.slice(1)) || []).length +
          (RG.up.get(+x.id.slice(1)) || []).length / 9;
    for (const x of L) if (x.id[0] === "s") x.w = RG.svcKom.get(+x.id.slice(1))?.length || 0;
    L.sort((a, b) => b.w - a.w);
    RV.direct = L;
    L = L.filter((x) => (top[nodeT(x.id)] = (top[nodeT(x.id)] || 0) + 1) <= 60);
    L = L.filter((x) => RV.on.has(nodeT(x.id)));
  } else {
    RV.direct = await ties(RV.id);
    L = await reach(RV.id, RV.on);
  }
  if (my !== RV.ask || !isReise()) return;
  RV.all = L;
  RV.seats = groupT(RV.direct).flatMap(([t, v]) =>
    Array(RV.direct.length > 260 ? Math.max(1, Math.round((v.length / RV.direct.length) * 200)) : v.length).fill(t),
  );
  // Going back, the node one came from is the one that is chosen
  const back = RV.came && L.findIndex((x) => x.id === RV.came);
  if (!stay) RV.hot = RV.id?.[0] === "h" ? -1 : 0; // a life event has no law picked out: what one can get comes first
  around();
  if (back > 0) {
    const i = RV.nb.findIndex((x) => x.id === RV.came);
    if (i >= 0) hotN(i);
  }
  RV.came = null;
  if (!stay) pkNode(RV.id);
  RV.crowd = crowd();
  rtypes();
  rtrail();
  rpeople();
  rwalk();
  rsay();
}
/* Go to a node */
function ride(id, from, back, lev = 2) {
  const old = RV.id;
  if (id === old) return;
  if (old && !back) RV.trail.push(old);
  if (back) RV.came = old;
  RV.id = id;
  RV.page = 0;
  RV.tpage = {};
  RV.lev = Math.max(1, Math.min(RV.lev || 2, nodeT(id) === "par" ? 4 : 3));
  if (!old) RV.lev = lev;
  RV.acc = 0;
  RV.grow = calm ? 1 : 0.02;
  const s = from?.sx != null ? Math.sign(from.sx - rW / 2) : 0;
  RV.dx = back ? 0 : s * 5;
  RV.dz = back ? 9 : -9;
  RV.yawT = (RV.yawT || 0) + (s * Math.PI) / (RV.style === "pyr" ? 2 : 5);
  const k = [...id].reduce((n, c) => n * 31 + c.charCodeAt(0), 7) % 100003,
    a = hsh(k) * 6.283,
    r = 14 + 30 * hsh(k + 0.4);
  RV.star = [Math.cos(a) * r, (2.5 - RT[nodeT(id)][2]) * 7, Math.sin(a) * r];
  RV.sx ||= [...RV.star];
  RV.nb.forEach((x) => x.e?.remove());
  RV.nb = [];
  RV.crowd = null;
  rcardNow();
  rtrail();
  load();
  R0().focus({ preventScroll: true });
}
function outside() {
  RV.came = RV.id;
  RV.id = null;
  RV.lev = 0;
  RV.trail = [];
  walkEnd();
  RV.grow = calm ? 1 : 0.02;
  RV.crowd = null;
  RV.yawT = Math.round((RV.yawT || 0) / (Math.PI / 2)) * (Math.PI / 2) + 0.5;
  rcardNow();
  load();
}
/* Out of the card, however far in one has gone, to the picture it was opened from */
const shutCard = () => {
  outside();
  R0().focus({ preventScroll: true });
};
const goBack = () => (RV.trail.length ? ride(RV.trail.pop(), null, 1) : RV.id && outside());
function setLev(v) {
  v = Math.max(0, Math.min(4, v));
  if (!RV.id) {
    if (v > 0 && RV.nb[RV.hot]) ride(RV.nb[RV.hot].id, RV.nb[RV.hot]);
    return;
  }
  if (v === 0) return outside();
  if (v === RV.lev) return;
  RV.lev = v;
  rcardNow();
  around();
  rtrail();
}
/* A step by its name. From the outside it goes straight to the one that is named. */
const levGo = (i) => {
  const x = RV.nb[RV.hot];
  RV.id || !i || !x ? setLev(i) : ride(x.id, x, 0, i);
};
/* One step in or out. Past the text of a paragraph there is nothing more; out of a paragraph that was gone into from its law, is the law. */
function step(dir, at) {
  const go = dir > 0 && RV.lev >= 3 && at?.closest?.("[data-go]");
  if (go) return ride(go.dataset.go);
  setLev(RV.lev + dir);
}
const RKEY = {
  ArrowRight: () => r_turn(1),
  ArrowLeft: () => r_turn(-1),
  ArrowUp: () => (RV.walk && RV.id?.[0] === "h" ? walkTo(RV.walk.i + 1) : RV.nb[RV.hot] && ride(RV.nb[RV.hot].id, RV.nb[RV.hot])),
  ArrowDown: goBack,
  Backspace: goBack,
  "+": () => step(1),
  "-": () => step(-1),
  PageDown: () => pageN(1),
  PageUp: () => pageN(-1),
  1: () => setYr(0),
  2: () => setYr(1),
  3: () => setYr(2),
  4: () => setYr(3),
};
function r_turn(k) {
  const n = RV.nb.length;
  if (!n) return;
  const i = RV.hot < 0 && k < 0 ? -1 : RV.hot + k; // -1: nothing is chosen yet
  if (i >= n || i < 0) {
    if (RV.pages > 1) {
      pageN(k);
      hotN(k > 0 ? 0 : RV.nb.length - 1);
    } else hotN((i + n) % n);
  } else hotN(i);
  RV.nb[RV.hot].e.focus({ preventScroll: true });
}
function pageN(k) {
  RV.page += k;
  RV.hot = 0;
  around();
}
function rstyle(k) {
  RV.style = k;
  RV.grow = calm ? 1 : 0.3;
  rcardNow();
  RV.id ? around() : load();
  rsay();
}
function rbuild() {
  const B = R0();
  if (B.firstChild) return;
  B.append(
    el("canvas", { id: "rc", "aria-hidden": "true" }),
    el("canvas", { id: "rtl", "aria-hidden": "true" }),
    // What is opened is read first, before all the ways on from it
    el("article", { id: "rcard", "aria-labelledby": "rh", "aria-live": "polite", hidden: true }),
    el("div", { id: "rpo", role: "group", "aria-label": "Slag av koblinger" }),
    el("div", { id: "rpp", role: "group", "aria-label": "Menneskene", hidden: true }),
    el(
      "button",
      {
        type: "button",
        id: "rin",
        hidden: true,
        "aria-label": "Gå inn i Stortinget. Grunnloven åpnes",
        title: "Gå inn i Stortinget. Grunnloven åpnes",
        onclick: () => ride("d" + CONST()),
      },
      el("span", {}, "Gå inn"),
    ),
    el("div", { id: "rper", role: "group", "aria-label": "Sju tenkte mennesker", hidden: true }),
    el("section", {
      id: "rpro",
      "aria-label": "Prototype",
      hidden: true,
      onkeydown: (e) => (e.stopPropagation(), e.key === "Escape" && protoShut()),
    }),
    el("div", { id: "rwk", role: "group", "aria-label": "Følg ett menneske", hidden: true }),
    el("button", { type: "button", id: "rlb", hidden: true, onclick: () => (location.hash = "borgerreisen") }, "Alle hendelser i tabell"),
    el("div", { id: "rnb", role: "group", "aria-label": "Veier videre" }),
    el("nav", { id: "rtr", "aria-label": "Veien du har gått" }),
    el("div", { id: "rtp" }, el("button", { type: "button", id: "rfs", onclick: () => ($("full").click(), rsay()) }, "Fullskjerm")),
    el("div", { id: "rlv", role: "group", "aria-label": "Oppløsning" }),
    el("button", { type: "button", id: "rmore", hidden: true, onclick: () => pageN(1) }, "Flere veier"),
    el("div", { id: "rty", role: "group", "aria-label": "Hvor du vil hoppe" }),
    el("p", { id: "rsay" }),
    el(
      "p",
      { id: "rhl" },
      el("kbd", {}, "Rull"),
      " dypere ",
      el("kbd", {}, "←"),
      el("kbd", {}, "→"),
      " velg ",
      el("kbd", {}, "↑"),
      " fram ",
      el("kbd", {}, "↓"),
      " tilbake ",
      el("kbd", {}, "1–4"),
      " år",
    ),
  );
  overWatch.observe($("rpro"), { attributeFilter: ["hidden"] });
  rg = $("rc").getContext("2d");
  let cool = 0,
    drag = null,
    pin = null;
  B.addEventListener(
    "wheel",
    (e) => {
      if (e.target.closest("#rty,#rtr,#rpp,#rwk,#rpro")) return;
      const box = e.target.closest(".rbd"),
        d = e.deltaMode ? e.deltaY * 30 : e.deltaY,
        now = performance.now();
      // A text that is longer than the card is read with the wheel, and at its end the wheel is the resolution again
      if (box && !e.target.closest("[data-go]") && box.scrollHeight > box.clientHeight + 4 && !e.ctrlKey) {
        const end = d > 0 ? box.scrollTop + box.clientHeight >= box.scrollHeight - 2 : box.scrollTop <= 0;
        if (!end) {
          RV.read = now;
          return;
        }
        if (now - (RV.read || 0) < 350) {
          RV.read = now;
          return e.preventDefault();
        }
      }
      e.preventDefault();
      if (now < cool) return;
      if (Math.sign(d) !== Math.sign(RV.acc)) RV.acc = 0;
      RV.acc += d / 110;
      if (Math.abs(RV.acc) >= 0.9) {
        const k = Math.sign(RV.acc);
        RV.acc = 0;
        cool = now + 260;
        step(k, e.target);
      }
      clearTimeout(RV.rest);
      RV.rest = setTimeout(() => ((RV.acc = 0), rwake()), 260);
      rwake();
    },
    { passive: false },
  );
  B.addEventListener("pointermove", (e) => {
    const r = B.getBoundingClientRect();
    if (drag) {
      RV.yawT = drag.a - (e.clientX - drag.x) / 260;
      RV.pitchT = clamp(drag.b + (e.clientY - drag.y) / 420, -0.7, 0.9);
    } else if (e.pointerType === "mouse") {
      RV.mx = ((e.clientX - r.left) / rW) * 2 - 1;
      RV.my = -(((e.clientY - r.top) / rH) * 2 - 1);
    }
    rwake();
  });
  $("rc").addEventListener("pointerdown", (e) => {
    drag = { x: e.clientX, y: e.clientY, a: RV.yawT || 0, b: RV.pitchT || 0 };
    $("rc").setPointerCapture(e.pointerId);
    B.focus({ preventScroll: true });
  });
  for (const k of ["pointerup", "pointercancel"]) $("rc").addEventListener(k, () => (drag = null));
  B.addEventListener(
    "touchmove",
    (e) => {
      if (e.touches.length !== 2) return;
      e.preventDefault();
      const l = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
      pin ??= l;
      if (l > pin * 1.3 || l < pin / 1.3) {
        step(l > pin ? 1 : -1);
        pin = l;
      }
    },
    { passive: false },
  );
  B.addEventListener("touchend", () => (pin = null));
  B.addEventListener("keydown", (e) => {
    if (e.altKey || e.ctrlKey || e.metaKey || e.target.closest("input")) return;
    if (e.target.closest(".rbd") && RV.lev > 2 && /^(Arrow(Up|Down)|Page)/.test(e.key)) return;
    const f = e.key === "Escape" ? RV.id && shutCard : RKEY[e.key];
    if (!f) return;
    e.preventDefault();
    e.stopPropagation();
    f();
  });
}
/* Called whenever the page is drawn anew: is this the picture, and is it still the same choice? */
function reiseDraw() {
  const on = isReise(),
    B = R0();
  if (B.hidden === !on && !on) return;
  B.hidden = !on;
  $("app").classList.toggle("onr", on);
  $("stage").classList.toggle("rei", on);
  if (!on) return $("app").classList.toggle("notime", !!A.notime);
  rbuild();
  $("app").classList.remove("notime");
  RV.y3 ??= flY(5);
  const st = A.views[S.view][4];
  if (RV.style !== st) rstyle(st);
  const key = A.id + "|" + vis.length + "|" + (vis[0]?.id || "") + "|" + (sel?.id || "");
  if (RV.key !== key) {
    const other = RV.key.split("|")[0] !== A.id;
    RV.key = key;
    if (other) {
      RV.id = null;
      RV.lev = 0;
      RV.trail = [];
      RV.on = new Set(RTK);
      RV.yawT ??= 0.5;
      rtrail();
    }
    rcardNow();
    if (/^(vb|pic)$/.test(document.activeElement?.id || "")) setTimeout(() => B.focus({ preventScroll: true }));
    graph().then(() => {
      newClock();
      const id = evTake() || (sel && nodeId(sel));
      id && id !== RV.id ? ride(id) : load();
    });
  } else if (RV.want)
    graph().then(() => {
      const id = evTake();
      if (id && id !== RV.id) ride(id);
    });
  rwake();
}
/* ---- The life event chosen in the picture goes with a shared view, by its name in the build, so that the receiver has it open too (issue #1391). The surface of
   Borgerreisen and this part come together. The front of the page names nothing of this part, so it asks through viewNow.ev. ---- */
const evNow = () => (isReise() && /^h\d+$/.test(RV.id || "") ? LIV[+RV.id.slice(1)]?.at : undefined),
  evName = (at) => LIV.find((e) => e.at === at)?.w,
  /* The picture rides to it when it is drawn; an event that is not in this build is left out */
  evWant = (at) => {
    const i = LIV.findIndex((e) => e.at === at);
    RV.want = i < 0 ? null : "h" + i;
  },
  evTake = () => {
    const id = A.id === "borgerreisen" ? RV.want : null;
    if (id) RV.want = null;
    return id;
  };
viewNow.ev = { now: evNow, name: evName, want: evWant };
