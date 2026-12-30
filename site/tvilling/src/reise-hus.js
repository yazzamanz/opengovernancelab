/* ---- Stortinget, as a drawing in light: dark glass with thin lit edges, seen from outside (the house on Løvebakken) and from inside (the hall). Everything in it counts
   something: a window for a type of what is chosen, a seat for a tie, and a figure on the square for so many people. ---- */
const ICE = "#bfe3ff", // the lit edges
  CHAMP = "#ecd3a0", // the gold of the house, on its cornices
  steel = (k, a = 1) =>
    "rgba(" + [7 + 52 * k, 17 + 82 * k, 38 + 118 * k].map((v) => Math.round(clamp(v, 0, 255))).join(",") + "," + a + ")";
/* A line that is lit: a wide faint one, and a thin clear one on top */
function edge3(P, col = ICE, w = 1.4, a = 0.9) {
  poly3(P, null, r_rgba(col, a * 0.16), w * 5);
  poly3(P, null, r_rgba(col, a), w);
}
/* A colour from one height to another, as the screen has them at the depth z */
function shadeY(y0, y1, z, stops) {
  const at = (y) => px3([0, eye(0, y, z)[1], Math.max(1, eye(0, y, z)[2])])[1],
    q = rg.createLinearGradient(0, at(y1), 0, at(y0));
  stops.forEach((c, i) => q.addColorStop(i / (stops.length - 1), c));
  return q;
}
const HOUSE = { R: 12, Z: 6 };
/* The house itself. `m` is 1 for the house and -1 for what the polished ground gives back of it. */
function houseBody(m, now) {
  const { R, Z } = HOUSE,
    on = (th, y, r = R) => [Math.sin(th) * r, y * m, Z - Math.cos(th) * r],
    box = (x0, x1, y0, y1, z) => [
      [x0, y0 * m, z],
      [x1, y0 * m, z],
      [x1, y1 * m, z],
      [x0, y1 * m, z],
    ],
    arch = (x, y0, y1, w, z) => {
      const P = [[x - w, y0 * m, z]];
      for (let q = 0; q <= 8; q++) P.push([x - Math.cos((q / 8) * Math.PI) * w, (y1 + Math.sin((q / 8) * Math.PI) * w) * m, z]);
      P.push([x + w, y0 * m, z]);
      return P;
    },
    present = [...new Set((RV.direct || []).map((x) => nodeT(x.id)))];
  // The wings: three floors of windows between thin pillars, and a corner house at each end
  for (const s of [-1, 1]) {
    const B = (a, b, y0, y1, z) => box(Math.min(s * a, s * b), Math.max(s * a, s * b), y0, y1, z);
    for (const [a, b, top, z] of [
      [9, 27, 16.4, 8],
      [26, 34, 18.2, 5],
    ]) {
      poly3(B(a, b, 0, top, z), shadeY(0, top * m, z, [steel(0.62), steel(0.3), steel(0.12)]));
      poly3(B(a, b, 0, 1.6, z - 0.1), steel(0.42));
      for (const y of [1.6, 6.4, 11.2]) poly3([B(a, b, y, y, z)[0], B(a, b, y, y, z)[1]], null, r_rgba(ICE, 0.3), 1);
      edge3([B(a, b, top, top, z)[0], B(a, b, top, top, z)[1]], CHAMP, 1.6, 0.95);
      poly3(B(a, b, top - 0.75, top - 0.2, z - 0.05), r_rgba(CHAMP, 0.14));
    }
    for (const x of [26, 34])
      poly3(
        [
          [s * x, 0, 5],
          [s * x, 18.2 * m, 5],
        ],
        null,
        r_rgba(ICE, 0.55),
        1.2,
      );
    for (let f = 0; f < 3; f++)
      for (let i = 0; i < 9; i++) {
        const far = i > 6,
          x = s * (far ? 28 + (i - 7) * 4 : 12.9 + i * 1.98),
          z = far ? 4.9 : 7.9,
          w = far ? 0.85 : 0.52,
          y = 2.6 + f * 4.8,
          on2 = hsh(i * 3 + f * 11 + s);
        poly3(
          arch(x, y, y + 2.2, w, z),
          on2 > 0.42 ? "rgba(255,226,166," + (0.35 + on2 * 0.5).toFixed(2) + ")" : steel(0.75, 0.7),
          r_rgba(ICE, 0.5),
          0.9,
        );
      }
  }
  // The round part, slice by slice, with the light from the left
  const st = 0.05;
  for (let th = -1.55; th < 1.55; th += st) {
    const k = 0.2 + 0.62 * Math.max(0, Math.cos(th + 0.55)) + 0.12 * Math.max(0, Math.cos(th - 1.1)),
      slice = (y0, y1, r, col) => poly3([on(th, y0, r), on(th + st * 1.3, y0, r), on(th + st * 1.3, y1, r), on(th, y1, r)], col);
    slice(0, 20, R, steel(k));
    slice(0, 1.7, R + 0.5, steel(k * 1.15));
    for (const [y, h] of [
      [9, 0.9],
      [19.2, 1.1],
    ])
      slice(y, y + h, R + 0.35, steel(k * 1.45));
  }
  const round = (y, r) => Array.from({ length: 41 }, (_, i) => on(-1.55 + i * 0.0775, y, r));
  const curve = (y, r, col, w, a) => {
    const P = round(y, r);
    for (let i = 0; i < 40; i++) edge3([P[i], P[i + 1]], col, w, a);
  };
  curve(1.7, R + 0.5, ICE, 1, 0.4);
  curve(9.9, R + 0.35, CHAMP, 1.6, 0.95);
  curve(20.3, R + 0.35, CHAMP, 2, 1);
  // The roof: a low cone of glass with ribs, and a lantern on the top
  poly3([...round(20.3, R + 0.1), [0, 25.2 * m, Z]], shadeY(20 * m, 25 * m, Z, [steel(0.85), steel(0.3)]));
  for (let i = 0; i <= 12; i++) poly3([on(-1.5 + i * 0.25, 20.3), [0, 25.2 * m, Z]], null, r_rgba(ICE, 0.32), 1);
  poly3(box(-0.75, 0.75, 24.4, 25.5, Z), steel(0.9), r_rgba(CHAMP, 0.9), 1);
  poly3(box(-0.3, 0.3, 24.6, 25.3, Z), "#fff3d2");
  // Nine doors and nine tall windows. A window has the colour of a type that is in the choice.
  const beat = calm ? 1 : 0.92 + 0.08 * Math.sin(now / 900);
  for (let i = 0; i < 9; i++) {
    const th = (i - 4) * 0.3,
      col = present.length ? RCOL[present[i % present.length]] : "#ffe2a6",
      win = (y0, y1, w, r = R + 0.06) => {
        const P = [on(th - w, y0, r)];
        for (let q = 0; q <= 12; q++) P.push(on(th - Math.cos((q / 12) * Math.PI) * w, y1 + Math.sin((q / 12) * Math.PI) * 1.15, r));
        P.push(on(th + w, y0, r));
        return P;
      };
    poly3(win(1.7, 6.1, 0.112), steel(0.95), null);
    poly3(win(1.7, 6.1, 0.086, R + 0.1), shadeY(1.7 * m, 7 * m, Z - R, ["rgba(255,196,112,.55)", "rgba(255,236,196,.95)"]));
    poly3(win(1.7, 6.1, 0.086, R + 0.1), null, r_rgba(CHAMP, 0.9), 1.2);
    poly3(win(10.7, 16.7, 0.116), steel(1.05), null);
    poly3(win(10.7, 16.7, 0.09, R + 0.1), "#0a1730");
    rg.save();
    rg.globalAlpha *= beat;
    poly3(win(10.7, 16.7, 0.09, R + 0.1), shadeY(10.7 * m, 17.8 * m, Z - R, [r_rgba(col, 0.42), r_rgba(col, 0.95)]));
    edge3(win(10.7, 16.7, 0.09, R + 0.1), col, 1.6, 1);
    rg.restore();
    // The bars of the window
    poly3([on(th, 10.7, R + 0.12), on(th, 17.8, R + 0.12)], null, "rgba(7,17,38,.6)", 1.4);
    for (const y of [12.7, 14.7, 16.7]) poly3([on(th - 0.09, y, R + 0.12), on(th + 0.09, y, R + 0.12)], null, "rgba(7,17,38,.45)", 1);
    // A pillar of light between them
    if (i < 8) poly3([on(th + 0.15, 10, R + 0.2), on(th + 0.15, 19.2, R + 0.2)], null, r_rgba(ICE, 0.5), 1.3);
  }
}
/* ---- From outside. The camera stands still while the pointer moves it a little, and goes in through the middle when a card is opened. ---- */
function drawHouse(now) {
  const e = 1 - clamp(RV.z / 0.55, 0, 1),
    { R, Z } = HOUSE;
  cam3.f = Math.min(rW * 0.62, rH * 1.05) * 1.25;
  cam3.a = RV.lx * 0.045;
  cam3.b = RV.ly * 0.02 - (small() ? 0.03 : 0.056);
  cam3.x = -RV.lx * 5;
  cam3.y = 9;
  if (small()) cam3.h = 0.5 - 0.13 * e; // on a phone the cards have the lower half
  cam3.z = (small() ? -72 : -78) * e - 12 * (1 - e);
  // The light behind the house, and rings in the air as on an instrument
  const mid = px3([0, eye(0, 12, Z)[1], Math.max(4, eye(0, 12, Z)[2])]),
    un = cam3.f / Math.max(4, eye(0, 12, Z)[2]),
    g2 = rg.createRadialGradient(rW / 2, mid[1], 0, rW / 2, mid[1], un * 46);
  g2.addColorStop(0, "rgba(70,150,235,.5)");
  g2.addColorStop(0.45, "rgba(38,92,170,.2)");
  g2.addColorStop(1, "rgba(5,11,24,0)");
  rg.fillStyle = g2;
  rg.fillRect(0, 0, rW, rH);
  for (const [r, a] of [
    [22, 0.24],
    [30, 0.15],
    [40, 0.09],
  ]) {
    rg.strokeStyle = r_rgba(ICE, a);
    rg.lineWidth = 1;
    rg.beginPath();
    rg.arc(rW / 2, mid[1], r * un, Math.PI, 0);
    rg.stroke();
  }
  // The ground: polished, so that it gives back the house
  const gy = px3([0, eye(0, 0, 30)[1], eye(0, 0, 30)[2]])[1],
    g3 = rg.createLinearGradient(0, gy, 0, rH);
  g3.addColorStop(0, "#0d1f3d");
  g3.addColorStop(1, "#050b18");
  rg.fillStyle = g3;
  rg.fillRect(0, gy, rW, rH - gy);
  rg.save();
  rg.globalAlpha = 0.17;
  houseBody(-1, now);
  rg.restore();
  const g4 = rg.createLinearGradient(0, gy, 0, rH);
  g4.addColorStop(0, "rgba(6,13,28,.1)");
  g4.addColorStop(0.55, "rgba(6,13,28,.94)");
  g4.addColorStop(1, "rgba(5,11,24,1)");
  rg.fillStyle = g4;
  rg.fillRect(0, gy, rW, rH - gy);
  // Rings of light in the paving, out from the house
  for (const r of [15.5, 20, 25.5, 32])
    for (let i = 0; i < 40; i++) {
      const p = (k) => [Math.sin(-1.5 + k * 0.075) * r, 0.02, Z - Math.cos(-1.5 + k * 0.075) * r];
      poly3([p(i), p(i + 1)], null, r_rgba(ICE, 0.3 - r * 0.006), 1.1);
    }
  houseBody(1, now);
  flagOn(now);
  // The way up on each side, step by step, and the lions
  for (const s of [-1, 1]) {
    for (let i = 0; i < 8; i++) {
      const q = i / 7,
        z = -12.5 + q * 6.5,
        x = 6 + q * 4,
        y = q * 1.7;
      poly3(
        [
          [s * (x - 2.6), y, z],
          [s * (x + 2.6), y, z],
          [s * (x + 2.9), y + 0.24, z + 0.9],
          [s * (x - 2.3), y + 0.24, z + 0.9],
        ],
        steel(0.3 + q * 0.3),
        r_rgba(ICE, 0.45),
        1,
      );
    }
    lion(s * 14.6, -10, s);
  }
  RV.grp = [];
  if (hasFolk()) square(e);
  wayIn(e);
}
/* ---- The two ways in. The house itself leads to the Constitution, and each of the seven people, who stand with those of the same age, to the hall with all that is around them.
   They are buttons over the drawing, so they are found by the keys and by those who cannot see it. ---- */
const CONST = () => DATA.docs.findIndex((d) => d[1] === 0 && String(d[4]).startsWith("1814-05-17"));
function wayIn(e) {
  const B = $("rin"),
    [x0, y1] = px3(eye(-26, 0, HOUSE.Z)),
    [x1, y0] = px3(eye(26, 19, HOUSE.Z)),
    door = px3(eye(0, small() ? 5 : 1.4, HOUSE.Z - HOUSE.R))[1] - (rH < 480 ? 12 : 0);
  Object.assign(B.style, {
    left: x0.toFixed(1) + "px",
    top: y0.toFixed(1) + "px",
    width: (x1 - x0).toFixed(1) + "px",
    height: (Math.max(y1, door + 14) - y0).toFixed(1) + "px",
    opacity: clamp(e * 2 - 1, 0, 1).toFixed(2),
  });
  if (hasLife()) faces();
}
/* The flag, in its own measures: 22 by 16, and moving a little in the wind */
function flagOn(now) {
  const { Z } = HOUSE,
    a = eye(0, 25.5, Z),
    b = eye(0, 30.6, Z);
  if (a[2] < 3) return;
  const [x, y0] = px3(a),
    [, y1] = px3(b),
    u = cam3.f / a[2],
    h = 2.5 * u,
    w = (h * 22) / 16,
    N = 22,
    wave = (i) => (calm ? 0 : Math.sin(now / 420 - i * 0.42) * (i / N) * h * 0.05);
  rg.strokeStyle = "#e8f1ff";
  rg.lineWidth = Math.max(1.2, u * 0.13);
  rg.beginPath();
  rg.moveTo(x, y0);
  rg.lineTo(x, y1);
  rg.stroke();
  for (let i = 0; i < N; i++) {
    const X = x + (i / N) * w,
      W = w / N + 0.6,
      Y = y1 + wave(i),
      bar = (c, t, d) => ((rg.fillStyle = c), rg.fillRect(X, Y + (t / 16) * h, W, (d / 16) * h));
    bar("#ba0c2f", 0, 16);
    if (i >= 6 && i < 10) bar("#fff", 0, 16);
    bar("#fff", 6, 4);
    if (i >= 7 && i < 9) bar("#00205b", 0, 16);
    bar("#00205b", 7, 2);
    if (!calm) ((rg.fillStyle = "rgba(4,10,24," + (0.1 + 0.1 * Math.sin(now / 420 - i * 0.42)).toFixed(3) + ")"), rg.fillRect(X, Y, W, h));
  }
}
/* A lion of cut steel, lying on its block and looking out from the house */
const LION = {
  body: [
    [-3, 0],
    [-3, -0.42],
    [-1.95, -0.62],
    [-1.75, -1.2],
    [-0.4, -2.05],
    [1.1, -1.75],
    [2.25, -1.62],
    [2.75, -0.9],
    [2.8, 0],
  ],
  mane: [
    [-1.95, -0.75],
    [-2.15, -1.5],
    [-1.95, -2.75],
    [-1.35, -3.25],
    [-0.55, -3.05],
    [-0.05, -2.3],
    [-0.35, -1.3],
    [-1.1, -0.65],
  ],
  face: [
    [-2, -1.35],
    [-2.72, -1.55],
    [-2.82, -1.95],
    [-2.35, -2.3],
    [-2.2, -2.75],
    [-1.6, -2.8],
    [-1.3, -2.1],
  ],
  leg: [
    [0.6, 0],
    [0.75, -0.9],
    [1.6, -1.35],
    [2.45, -1],
    [2.6, 0],
  ],
};
function lion(x, z, s) {
  const e = eye(x, 0, z);
  if (e[2] < 2) return;
  const [a, b] = px3(e),
    u = (cam3.f / e[2]) * 0.8,
    path = (P, c, line) => {
      rg.beginPath();
      P.forEach((p, i) => (i ? rg.lineTo(...p) : rg.moveTo(...p)));
      rg.closePath();
      rg.fillStyle = c;
      rg.fill();
      if (line) ((rg.strokeStyle = line), (rg.lineWidth = 1.1 / u), rg.stroke());
    },
    g2 = rg.createLinearGradient(0, -3.3, 0, 0);
  g2.addColorStop(0, "#e9f3ff");
  g2.addColorStop(1, "#5e7ca6");
  rg.save();
  rg.translate(a, b);
  rg.scale(u * -s, u);
  rg.lineJoin = "round";
  rg.fillStyle = steel(0.5);
  rg.fillRect(-3.5, -1.5, 6.9, 1.5);
  rg.fillStyle = CHAMP;
  rg.fillRect(-3.5, -1.56, 6.9, 0.1);
  rg.translate(0, -1.56);
  path(LION.body, g2, "rgba(233,243,255,.9)");
  path(LION.leg, "rgba(40,66,106,.35)");
  path(LION.mane, "#3f5c88", "rgba(233,243,255,.75)");
  path(LION.face, "#f2f8ff");
  rg.fillStyle = "#1a2c4c";
  rg.beginPath();
  rg.arc(-2.12, -2.2, 0.1, 0, 7);
  rg.fill();
  rg.strokeStyle = "#a9c3e4";
  rg.lineWidth = 0.2;
  rg.beginPath();
  rg.moveTo(2.75, -0.5);
  rg.quadraticCurveTo(3.9, -0.7, 3.5, -1.9);
  rg.stroke();
  rg.restore();
}
/* ---- The people on the square. Everyone who lives in the country is there, a figure for so many, in seven groups by part of life with the number under each. They stand in
   rows between the cards, as large as there is room for, so that every figure can be counted. ---- */
function squareFit(n, W, H, lab, gap) {
  let best = { s: 0 };
  for (let R = 2; R <= 12; R++) {
    let s = Math.min(46, H / R);
    const wide = (q) => n.map((k) => Math.max(Math.ceil(k / R) * q * 0.6, lab)),
      sum = (q) => wide(q).reduce((a, b) => a + b, 0) + gap * (n.length - 1);
    while (s > 4 && sum(s) > W) s -= 0.5;
    if (s > best.s && sum(s) <= W) best = { s, R, w: wide(s), all: sum(s) };
  }
  return best;
}
function square(e) {
  const L = figuresAt(yNow(), "", FIGURE),
    G = SEG.map((_, k) => L.filter((x) => x[0] === k)),
    front = eye(0, 0, -11.5),
    y0 = px3([0, front[1], Math.max(2, front[2])])[1] + 8,
    tops = RV.nb.map((x) => x.sy - 32),
    y1 = small() ? Math.min(rH - 150, ...tops) : rH - (rH > 700 ? 122 : 104);
  let l = 14,
    r = rW - 14;
  if (!small())
    for (const x of RV.nb)
      if (x.sy > y0 - 24) x.sx < rW / 2 ? (l = Math.max(l, x.sx + RV.nw / 2 + 14)) : (r = Math.min(r, x.sx - RV.nw / 2 - 14));
  const W = r - l,
    word = W > 880 && y1 - y0 > 90,
    foot = word ? 38 : small() ? 6 : 29, // on a phone the row of names at the top has the figures, and there is no room for them here
    gap = word ? 16 : 5,
    F = squareFit(
      G.map((x) => x.length),
      W,
      y1 - y0 - foot,
      word ? 104 : 43,
      gap,
    );
  if (!F.s) return;
  const { s, R, w, all } = F,
    cx = (l + r) / 2,
    a = clamp(e * 1.6 - 0.6, 0, 1),
    zoom = 1 + (1 - e) * 1.4;
  if (a <= 0) return;
  rg.save();
  rg.globalAlpha = a;
  rg.translate(cx, y0);
  rg.scale(zoom, zoom);
  let x = -all / 2,
    said = -Infinity; // where the last figure on the first line ends
  G.forEach((P, k) => {
    const cols = Math.ceil(P.length / R),
      mid = x + w[k] / 2,
      bottom = s * R,
      col = SEG[k][4],
      half = Math.max((cols * s * 0.6) / 2, word ? 40 : 14);
    // The light they stand in
    const g2 = rg.createLinearGradient(0, 0, 0, bottom);
    g2.addColorStop(0, r_rgba(col, 0));
    g2.addColorStop(1, r_rgba(col, 0.2));
    rg.fillStyle = g2;
    rg.fillRect(mid - half, 0, half * 2, bottom + 3);
    rg.fillStyle = col;
    rg.fillRect(mid - half, bottom + 3, half * 2, 2);
    // Row by row from the back, the last row as full as there are people for
    for (let i = 0; i < P.length; i++) {
      const row = Math.floor(i / cols),
        inRow = Math.min(cols, P.length - row * cols),
        c = i % cols;
      rg.drawImage(rspr("one", s, col), mid + (c - (inRow - 1) / 2) * s * 0.6 - s / 2, row * s, s, s);
    }
    rg.textAlign = "center";
    if (word) {
      rg.font = "500 12px Inter,Arial,Helvetica,sans-serif";
      rg.fillStyle = "#c4d6ef";
      rg.fillText(SEG[k][0], mid, bottom + 20);
    }
    rg.font = (word ? "650 14px" : "600 12px") + " Inter,Arial,Helvetica,sans-serif";
    rg.fillStyle = "#fff";
    const many = segN(k, yNow(), "");
    if (word || !small()) {
      const t = !word && many >= 1e6 ? nf(many / 1e6, 1) + " mill." : about(many), // a narrow group has room for a short figure
        wide = rg.measureText(t).width / 2,
        low = !word && mid - wide < said + 6; // and where two would meet, the second stands lower
      rg.fillText(t, mid, bottom + (word ? 37 : low ? 28 : 15));
      if (!low) said = mid + wide;
    }
    RV.grp.push([cx + mid * zoom, y0, Math.max(half * 2, w[k]) * zoom, (bottom + foot) * zoom]);
    x += w[k] + gap;
  });
  rg.restore();
}
/* ---- The hall. After the chamber of Stortinget: a half circle, with the seats in rows bent round the one who speaks, arches in the wall, and the gallery above where people
   sit and listen. The card stands where the president's place is. Every seat is a tie. ---- */
const HR = 16, // from the middle to the wall
  HE = 5.6, // the eye, as one who stands up in the last row
  HA = 10.4, // the top of the arches
  hallF = () => Math.min(rW * 0.52, rH * 0.95),
  hallY = (y, th) => rH / 2 - ((y - HE) / (HR * Math.cos(th))) * hallF(),
  onWall = (th, y, r = HR) => [Math.sin(th) * r, y, Math.cos(th) * r];
function drawHall() {
  const e = 1 - clamp(RV.z, 0, 1),
    c = RCOL[RV.id ? nodeT(RV.id) : "dep"];
  cam3.f = hallF();
  cam3.a = (RV.yaw - (RV.yawT || 0)) * 0.5 + RV.lx * 0.035;
  cam3.b = RV.ly * 0.02;
  cam3.x = RV.dx * 0.5;
  cam3.y = HE;
  cam3.z = RV.dz * 0.55 - e * 20;
  const st = 0.07,
    A0 = -1.26,
    A1 = 1.26,
    lamp = (th) => 0.4 + 0.6 * Math.max(0, Math.cos(th * 1.15)),
    bend = (y, r, col, w, a, step = 0.07) => {
      for (let th = A0; th < A1; th += step) edge3([onWall(th, y, r), onWall(th + step, y, r)], col, w, a);
    };
  const bg = rg.createLinearGradient(0, 0, 0, rH);
  bg.addColorStop(0, "#081327");
  bg.addColorStop(0.55, "#0c1c38");
  bg.addColorStop(1, "#040915");
  rg.fillStyle = bg;
  rg.fillRect(0, 0, rW, rH);
  // The roof: ribs that meet in a round window of light
  const eyeR = (r, y) => Array.from({ length: 48 }, (_, i) => [Math.sin(i * 0.1309) * r, y, Math.cos(i * 0.1309) * r + 5]);
  for (let th = A0; th <= A1 + 0.01; th += 0.14)
    poly3([onWall(th, 16.5), [Math.sin(th) * 3.4, 20.5, Math.cos(th) * 3.4 + 5]], null, r_rgba(ICE, 0.2), 1);
  poly3(eyeR(6, 19.2), null, r_rgba(ICE, 0.22), 1);
  poly3(eyeR(3.4, 20.5), "rgba(190,226,255,.42)");
  edge3(eyeR(3.4, 20.5), "#ffffff", 1.6, 0.9);
  // The wall, in panels of glass, with the light falling on the middle
  for (let th = A0; th < A1; th += st) {
    const k = lamp(th + st / 2),
      q = (y0, y1, col) => poly3([onWall(th, y0), onWall(th + st * 1.03, y0), onWall(th + st * 1.03, y1), onWall(th, y1)], col);
    q(0, 11, steel(0.08 + 0.26 * k));
    q(13.6, 16.5, steel(0.06 + 0.2 * k));
    q(11, 13.6, steel(0.02 + 0.08 * k));
    poly3([onWall(th, 0), onWall(th, 11)], null, r_rgba(ICE, 0.06 + 0.08 * k), 1);
    poly3([onWall(th, 13.6), onWall(th, 16.5)], null, r_rgba(ICE, 0.05 + 0.07 * k), 1);
  }
  bend(16.5, HR, CHAMP, 1.3, 0.7);
  bend(13.6, HR, ICE, 1, 0.35);
  // The floor: dark and polished, with rings of light where the rows are
  for (const [r0, r1, k] of [
    [0.5, 9, 0.1],
    [9, 12.6, 0.16],
    [12.6, 16, 0.1],
  ])
    for (let th = A0; th < A1; th += st * 2)
      poly3(
        [onWall(th, 0, r0), onWall(th + st * 2.03, 0, r0), onWall(th + st * 2.03, 0, r1), onWall(th, 0, r1)],
        steel(k * (0.6 + 0.6 * lamp(th))),
      );
  // The arches: each type its own door of light, given back by the floor before it
  for (const d of RV.doors || []) {
    const C2 = RCOL[d.t],
      m = (d.a0 + d.a1) / 2,
      w = (d.a1 - d.a0) / 2,
      arch = (g, r = HR - 0.05) => {
        const P = [onWall(m - w - g, 0, r)];
        for (let i = 0; i <= 18; i++) {
          const t = Math.PI - (i / 18) * Math.PI;
          P.push(onWall(m + Math.cos(t) * (w + g), HA - 1.5 + Math.sin(t) * (1.5 + g * 9), r));
        }
        P.push(onWall(m + w + g, 0, r));
        return P;
      },
      on = RV.hot >= 0 && RV.nb[RV.hot] && nodeT(RV.nb[RV.hot].id) === d.t,
      back = shadeY(0, HA, Math.cos(m) * HR, [r_rgba(C2, on ? 0.3 : 0.16), r_rgba(C2, on ? 0.12 : 0.05)].reverse());
    poly3(arch(0.02), steel(0.5 * lamp(m) + 0.12));
    poly3(arch(0), "#050c1c");
    poly3(arch(0), back);
    edge3(arch(0), C2, on ? 2.6 : 1.5, on ? 1 : 0.85);
    poly3(arch(0.02), null, r_rgba(CHAMP, 0.55), 1);
    for (const [r, a] of [
      [13, 0.2],
      [10.6, 0.1],
      [8.4, 0.06],
    ]) {
      const f = 1 + (HR - r) * 0.05;
      poly3(
        [onWall(m - w, 0.02), onWall(m + w, 0.02), onWall(m + w * f, 0.02, r), onWall(m - w * f, 0.02, r)],
        r_rgba(C2, on ? a * 1.6 : a),
      );
    }
  }
  for (const r of [15.6, 12.7, 9.9, 7.2]) bend(0.03, r, ICE, 1, 0.3, 0.1);
  // Slim pillars between them, each with a line of light
  const ends = [...new Set((RV.doors || []).flatMap((d) => [d.a0 - 0.035, d.a1 + 0.035]).map((x) => x.toFixed(3)))].map(Number);
  for (const th of ends) {
    const k = lamp(th),
      bar = (g, y0, y1, r, col) => poly3([onWall(th - g, y0, r), onWall(th + g, y0, r), onWall(th + g, y1, r), onWall(th - g, y1, r)], col);
    bar(0.013, 0, 11, HR - 0.3, steel(0.35 + 0.4 * k));
    bar(0.006, 0, 11, HR - 0.32, steel(0.6 + 0.5 * k));
    edge3([onWall(th, 0.2, HR - 0.34), onWall(th, 10.8, HR - 0.34)], ICE, 1, 0.55 * k + 0.2);
  }
  // The gallery and those who sit there
  const K = RV.crowd;
  if (K?.t === "one") {
    const L = K.L(RV.yf),
      row = 3,
      per = Math.ceil(L.length / row),
      sz = Math.min(1.5, (2.05 * HR) / Math.max(per, 26));
    for (let r = row - 1; r >= 0; r--)
      for (let i = r; i < L.length; i += row) {
        const th = (((i - r) / row + 0.5) / per - 0.5) * 2.05 + (r % 2 ? 0.01 : 0);
        sprite3("one", ...onWall(th, 11.35 + r * 0.55, HR + r * 0.7), sz, L[i][0]);
      }
  }
  // A rail of glass before them
  for (let th = A0; th < A1; th += st) {
    const q = (y0, y1, col) =>
      poly3(
        [onWall(th, y0, HR - 0.2), onWall(th + st * 1.03, y0, HR - 0.2), onWall(th + st * 1.03, y1, HR - 0.2), onWall(th, y1, HR - 0.2)],
        col,
      );
    q(10.9, 11.25, steel(0.35 + 0.35 * lamp(th)));
    q(11.25, 11.85, "rgba(140,200,255,.13)");
  }
  bend(11.85, HR - 0.2, ICE, 1.4, 0.9);
  bend(10.9, HR - 0.2, CHAMP, 1.3, 0.8);
  if (K?.t === "mon")
    for (let i = K.n - 1; i >= 0; i--) {
      const r = 9.6 + (i % 5) * 0.62,
        th = ((Math.floor(i / 5) + 0.5) / Math.ceil(K.n / 5) - 0.5) * 1.7;
      sprite3("mon", ...onWall(th, 0.1 + (hsh(i) > 0.6 ? 0.5 : 0), r), 0.95);
    }
  // The seats, one for each tie, in the colours of the types and in the order of the arches
  const T = RV.seats || [];
  if (T.length && e < 0.6 && K?.t !== "mon") {
    const rows = [13.4, 12, 10.6, 9.2],
      len = rows.reduce((a, r) => a + r, 0);
    let i = 0;
    for (const r of rows) {
      const n = Math.round((T.length * r) / len) || 1;
      for (let j = 0; j < n && i < T.length; j++, i++) {
        const th = ((j + 0.5) / n - 0.5) * 1.95,
          c2 = RCOL[T[Math.min(T.length - 1, Math.floor(((j + 0.5) / n) * T.length))]];
        seat(th, r, Math.min(0.42, (1.95 * r) / n / 2.5), c2);
      }
    }
  }
  // The colour of the node itself lies in the air round it
  const g3 = rg.createRadialGradient(rW / 2, rH / 2, 30, rW / 2, rH / 2, Math.max(rW, rH) * 0.42);
  g3.addColorStop(0, r_rgba(c, 0.26));
  g3.addColorStop(1, r_rgba(c, 0));
  rg.fillStyle = g3;
  rg.fillRect(0, 0, rW, rH);
}
/* A seat: a dark shell with the light of its type along the edge */
function seat(th, r, w, col) {
  const a = onWall(th, 0, r),
    c = Math.cos(th),
    s = Math.sin(th),
    P = (dx, y, dz = 0) => [a[0] + dx * c + dz * s, y, a[2] - dx * s + dz * c],
    back = [P(-w, 0.42, -0.35), P(w, 0.42, -0.35), P(w * 0.92, 1.38, -0.46), P(-w * 0.92, 1.38, -0.46)];
  poly3([P(-w, 0.42, -0.35), P(w, 0.42, -0.35), P(w, 0.42, 0.35), P(-w, 0.42, 0.35)], steel(0.5));
  poly3(back, "#0d1c38");
  poly3(back, r_rgba(col, 0.3), r_rgba(col, 0.55), 1);
  edge3([back[3], back[2]], col, 2, 1);
}
