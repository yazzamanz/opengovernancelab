/* ---- The river. Everyone who lives in the country, by age, from the left to the right: as high as they are many, in the colour of where they are. People come in where they
   are born and where they move in, and leave where they die and where they move out. What happens in a life stands on the banks, at the age when it happens most. ---- */
const LANE = [
    ["ann", "Uten jobb eller skole", "#7f93b5"],
    ["job", "I jobb", "#5cc8ff"],
    ["uni", "Studier", "#5fe0b0"],
    ["vgs", "Videregående", "#b8e06a"],
    ["gs", "Grunnskole", "#ffd166"],
    ["bhg", "Barnehage", "#ff9ec4"],
    ["hjm", "Hjemme", "#d9a7c7"],
    ["ufo", "Uføretrygdet", "#c88bff"],
    ["pen", "Pensjonist", "#a99bff"],
    ["hje", "Hjelp hjemme", "#ffb27a"],
    ["syh", "Sykehjem", "#ff7f5c"],
  ],
  LAMAX = 100;
/* The part of those of an age who are in each place. Each is counted in one place only, the first that holds, so that the parts are the whole. Rates are of today. */
let LSH = null;
function laneShares() {
  if (LSH) return LSH;
  const v = (id) => FOLK.s.find((s) => s.id === id),
    p0 = LIFE.pop[0],
    grp = (L, a) =>
      L.find(([c]) => {
        const [x, y] = ageSpan(c);
        return !/^(15-74|62-74)$/.test(c) && a >= x && a <= y;
      }),
    per = (L, a, k = 1) => {
      const g2 = grp(L, a);
      if (!g2) return 0;
      const [x, y] = ageSpan(g2[0]);
      return (g2[1] * k) / p0.slice(x, y + 1).reduce((n, q) => n + q, 0);
    },
    uf = new Map(LIFE.uf);
  LSH = Array.from({ length: LAMAX + 1 }, (_, a) => {
    let left = 1;
    const take = (x) => {
        const n = Math.max(0, Math.min(left, x || 0));
        left -= n;
        return n;
      },
      s = {};
    s.syh = take(atAge(v("nursing_home").part, a));
    s.hje = take(atAge(v("home_care").part, a));
    s.ufo = take((uf.get(a) || 0) / p0[a]);
    s.bhg = take(atAge(v("kindergarten").rate, a));
    s.gs = take(atAge(v("school").rate, a));
    s.vgs = take(a < 16 ? 0 : atAge(v("upper_secondary").part, a));
    s.uni = take(a < 18 ? 0 : atAge(v("university").rate, a));
    s.job = take(per(LIFE.jobb, a, 1000));
    s.pen = take(a >= 75 ? 1 : a >= 62 ? per(LIFE.pens, a) : 0);
    s.hjm = a < 16 ? take(1) : 0;
    s.ann = left;
    return LANE.map(([k]) => s[k] || 0);
  });
  // A step from one group of ages to the next is rounded off, for nobody changes on a birthday. The parts are still the whole.
  const L0 = LSH.map((r) => r.slice());
  LSH = LSH.map((r, a) =>
    a < 18 || a > LAMAX - 2
      ? r
      : r.map((_, k) => {
          const m = Math.min(2, a - 17);
          let n = 0;
          for (let d = -m; d <= m; d++) n += L0[a + d][k];
          return n / (2 * m + 1);
        }),
  );
  return LSH;
}
const LG = {}; // the shape of the river as it was last drawn
const lifeX = (a) => LG.x0 + (clamp(a, 0, LAMAX) / LAMAX) * LG.w;
function riverShape() {
  const sh = laneShares(),
    P = popA(RV.yf || LIFE.y),
    small2 = small();
  LG.x0 = small2 ? 14 : 34;
  LG.w = rW - LG.x0 * 2;
  LG.y = rH * (small2 ? 0.3 : 0.5) + (small2 ? 30 : 6);
  LG.h = Math.max(110, Math.min(rH * 0.46, rH - (small2 ? 420 : 400)));
  if (!small2 && LG.room) [LG.y, LG.h] = [(LG.room[0] + LG.room[1]) / 2 - 4, Math.max(110, LG.room[1] - LG.room[0] - 50)];
  const top = 84000; // one scale for all years, so that a year can be compared with another
  LG.at = Array.from({ length: LAMAX + 1 }, (_, a) => {
    const n = a < LAMAX ? P[a] : P.slice(LAMAX).reduce((x, y) => x + y, 0),
      h = (n / top) * LG.h;
    let y = LG.y - h / 2;
    return [n, h, sh[a].map((s) => ((y += s * h), y))];
  });
}
/* The height in the river of one who is `h` of the way down at an age */
function riverY(a, h) {
  const i = clamp(Math.floor(a), 0, LAMAX - 1),
    f = clamp(a - i, 0, 1),
    [A1, B1] = [LG.at[i], LG.at[i + 1]];
  return LG.y - (A1[1] + (B1[1] - A1[1]) * f) / 2 + (A1[1] + (B1[1] - A1[1]) * f) * h;
}
function laneAt(a, h) {
  const r = laneShares()[clamp(Math.round(a), 0, LAMAX)];
  let c = 0;
  for (let k = 0; k < r.length; k++) if ((c += r[k]) >= h) return k;
  return 0;
}
/* Those who flow: they are as many as come and go. Born or moved in as SSB counts it in a year, dead by the chance at each age, moved out as counted. */
let LP = null;
function people3() {
  if (LP) return LP;
  const N = 1500,
    cum = [],
    p0 = LIFE.pop[0];
  let t = 0;
  for (let a = 0; a <= LAMAX; a++) cum.push((t += p0[a]));
  const ageOf = (u) => cum.findIndex((c) => c >= u * t);
  LP = Array.from({ length: N }, (_, i) => ({
    a: ageOf(hsh(i + 0.11)) + hsh(i + 0.77),
    h: 0.02 + 0.96 * hsh(i * 3 + 0.5),
    in: 1,
    out: 0,
    up: 0,
  }));
  return LP;
}
function stepPeople(dt) {
  const L = people3(),
    p0 = LIFE.pop[0],
    yr = dt * 1.5, // a year and a half of a life each second
    born = LIFE.n.fodt / (LIFE.n.fodt + LIFE.n.inn),
    inn = LIFE.inn,
    all = inn.reduce((n, x) => n + x[1], 0);
  for (const p of L) {
    if (p.out) {
      p.out += dt * 1.3;
      if (p.out > 2) {
        // Someone new: born, or moved in at an age
        p.out = 0;
        p.in = 0;
        if (Math.random() < born) p.a = 0;
        else {
          let u = Math.random() * all;
          const g2 = inn.find((x) => (u -= x[1]) <= 0) || inn[0],
            [x, y] = ageSpan(g2[0]);
          p.a = x + Math.random() * (Math.min(y, 95) - x + 1);
          p.up = 1;
        }
        p.h = 0.02 + 0.96 * Math.random();
      }
      continue;
    }
    if (p.in < 1) p.in = Math.min(1, p.in + dt * (p.up ? 1.1 : 2));
    else p.up = 0;
    p.a += yr;
    const i = clamp(Math.floor(p.a), 0, LAMAX),
      die = (LIFE.dead[i] || 0) / (p0[i] || 1),
      go = inn.find((x) => i >= ageSpan(x[0])[0] && i <= ageSpan(x[0])[1]),
      w = ageSpan(go[0]),
      leave = go[2] / p0.slice(w[0], w[1] + 1).reduce((n, q) => n + q, 0);
    if (p.a >= LAMAX || Math.random() < die * yr) ((p.out = 1), (p.up = 0));
    else if (Math.random() < leave * yr) ((p.out = 1), (p.up = -1));
  }
}
function drawLiv(now, dt) {
  if (!hasLife()) return;
  riverShape();
  const f = RV.id ? 0.42 : 1,
    X = lifeX,
    g2 = rg.createRadialGradient(rW * 0.35, LG.y, 20, rW * 0.45, LG.y, rW * 0.7);
  g2.addColorStop(0, "rgba(60,120,190,.28)");
  g2.addColorStop(1, "rgba(5,12,26,0)");
  rg.fillStyle = g2;
  rg.fillRect(0, 0, rW, rH);
  // Every tenth year a line across, as the marks on a bank
  rg.font = "12px Arial,Helvetica,sans-serif";
  rg.textAlign = "center";
  for (let a = 0; a <= LAMAX; a += 10) {
    rg.fillStyle = "rgba(150,185,230,.14)";
    rg.fillRect(X(a) - 0.5, LG.y - LG.h * 0.5, 1, LG.h);
    if (!RV.id && !(small() && a % 20)) {
      rg.fillStyle = "rgba(200,220,250,.8)";
      rg.fillText(a ? a + " år" : "Født", clamp(X(a), 18, rW - 24), LG.y + LG.h * 0.5 + 15);
    }
  }
  LANE.forEach(([, , c], k) => {
    rg.beginPath();
    for (let a = 0; a <= LAMAX; a++) {
      const [, h, y] = LG.at[a],
        t = k ? y[k - 1] : LG.y - h / 2;
      a ? rg.lineTo(X(a), t) : rg.moveTo(X(a), t);
    }
    for (let a = LAMAX; a >= 0; a--) rg.lineTo(X(a), LG.at[a][2][k]);
    rg.closePath();
    rg.globalAlpha = 0.5 * f;
    rg.fillStyle = c;
    rg.fill();
    rg.globalAlpha = 0.9 * f;
    rg.strokeStyle = "#071226";
    rg.lineWidth = 1.2;
    rg.stroke();
  });
  rg.globalAlpha = 1;
  // The parts of life that are not chosen lie in the dark
  if (A.id === "borgerreisen" && S.kinds.size < SEG.length)
    SEG.forEach((s, k) => {
      if (S.kinds.has(k)) return;
      const x0 = X(s[2]),
        x1 = X(Math.min(LAMAX, s[3] + 1));
      rg.fillStyle = "rgba(5,12,26,.74)";
      rg.fillRect(x0 - (k ? 0 : 20), LG.y - LG.h * 0.5 - 2, x1 - x0 + (k ? 0 : 20), LG.h + 4);
    });
  // The gate of the one that is chosen, and of the one that stands in front
  const hot = RV.nb[RV.hot],
    at = RV.id?.[0] === "h" ? LIV[+RV.id.slice(1)].a : RV.id?.[0] === "q" ? PERS[+RV.id.slice(1)][1] : null;
  if (!RV.id)
    for (const x of RV.nb) {
      if (!x.e || x.id[0] !== "h") continue;
      const e = LIV[+x.id.slice(1)],
        gx = X(e.a),
        up = x.sy < LG.y,
        hh = LG.at[Math.round(e.a)][1] / 2,
        on = x === hot,
        ey = x.ny + (up ? 1 : -1) * (x.e.offsetHeight / 2);
      rg.globalAlpha = (on ? 1 : 0.5) * RV.grow;
      rg.strokeStyle = e.d ? "#ffd24a" : "#cfe3ff";
      rg.lineWidth = on ? 3 : 1.2;
      rg.beginPath();
      rg.moveTo(x.nx, ey);
      rg.bezierCurveTo(x.nx, ey + (up ? 26 : -26), gx, LG.y + (up ? -hh - 34 : hh + 34), gx, LG.y + (up ? -hh : hh));
      rg.lineTo(gx, LG.y + (up ? 1 : -1) * hh * (on ? 1 : -0.7));
      rg.stroke();
      rg.fillStyle = rg.strokeStyle;
      rg.beginPath();
      rg.arc(gx, LG.y + (up ? -hh : hh), on ? 5 : 3, 0, 7);
      rg.fill();
    }
  if (at != null) {
    const gx = X(at),
      hh = LG.at[Math.round(clamp(at, 0, LAMAX))][1] / 2;
    rg.globalAlpha = 0.9;
    const q = rg.createLinearGradient(gx - 60, 0, gx + 60, 0);
    q.addColorStop(0, "rgba(255,255,255,0)");
    q.addColorStop(0.5, "rgba(255,255,255,.4)");
    q.addColorStop(1, "rgba(255,255,255,0)");
    rg.fillStyle = q;
    rg.fillRect(gx - 60, LG.y - hh - 30, 120, hh * 2 + 60);
  }
  rg.globalAlpha = 1;
  if (!calm) stepPeople(dt);
  for (const p of people3()) {
    const x = X(p.a) + (p.in < 1 && !p.up ? (p.in - 1) * 30 : 0);
    let y = riverY(p.a, p.h),
      al = 0.9 * f;
    if (p.in < 1 && p.up) {
      y -= (1 - p.in) * (y - LG.y + LG.h * 0.62);
      al *= p.in;
    }
    if (p.out) {
      y += (p.up < 0 ? -1 : 1) * (p.out - 1) * LG.h * 0.4;
      al *= Math.max(0, 2 - p.out);
    }
    rg.globalAlpha = al;
    rg.fillStyle = p.out ? (p.up < 0 ? "#9fd0ff" : "#fff") : p.in < 1 && p.up ? "#7ff5e2" : LANE[laneAt(p.a, p.h)][2];
    // A small figure: a head and a body
    rg.fillRect(x - 1.6, y - 1, 3.2, 4.4);
    rg.fillRect(x - 1.1, y - 3.6, 2.2, 2.2);
  }
  rg.globalAlpha = 1;
  if (RV.id) return;
  // The names of the places, where each is widest
  const put = [],
    narrow = small() || LG.h < 150;
  LANE.forEach(([, w], k) => {
    let b = 0,
      m = 0;
    for (let a = 1; a < LAMAX; a++) {
      const h = LG.at[a][2][k] - (k ? LG.at[a][2][k - 1] : LG.y - LG.at[a][1] / 2);
      if (h > m) ((m = h), (b = a));
    }
    if (m < 11) return;
    // In the middle of where it is as good as widest
    const W2 = LG.at.map((r, a) => a).filter((a) => LG.at[a][2][k] - (k ? LG.at[a][2][k - 1] : LG.y - LG.at[a][1] / 2) > m * 0.88);
    b = W2[W2.length >> 1];
    const [x, y] = [X(b), (LG.at[b][2][k] + (k ? LG.at[b][2][k - 1] : LG.y - LG.at[b][1] / 2)) / 2];
    rg.font = "700 " + clamp(m * 0.3, 12, 20) + "px Arial,Helvetica,sans-serif";
    rg.textAlign = "center";
    if (narrow && (W2.length / LAMAX) * LG.w < rg.measureText(w).width * 0.6) return; // on a phone there is no room for it
    const t = clamp(x, LG.x0 + rg.measureText(w).width / 2, rW - LG.x0 - rg.measureText(w).width / 2);
    // Clear of the names that stand already
    const hw = rg.measureText(w).width / 2 + 4,
      fs = clamp(m * 0.3, 12, 20) + 4,
      dy =
        [0, 1, -1, 2, -2, 3].find(
          (d) => !put.some(([x2, y2, w2, f2]) => Math.abs(x2 - t) < hw + w2 && Math.abs(y2 - y - d * fs) < (fs + f2) / 2),
        ) ?? 0,
      ty = y + dy * fs;
    put.push([t, ty, hw, fs]);
    rg.lineWidth = 4;
    rg.strokeStyle = "rgba(6,14,30,.75)";
    rg.strokeText(w, t, ty + 5);
    rg.fillStyle = "#fff";
    rg.fillText(w, t, ty + 5);
  });
  // Where they come in, and where they leave
  const note = (t, x, y, c, al = "left") => {
    rg.font = "12px Arial,Helvetica,sans-serif";
    rg.textAlign = al;
    const m = rg.measureText(t).width + 12;
    rg.fillStyle = "rgba(6,14,30,.8)";
    rg.fillRect(al === "right" ? x - m + 6 : x - 6, y - 13, m, 19);
    rg.fillStyle = c;
    rg.fillText(t, x, y + 1);
  };
  if (!small() && !RV.yr) {
    note("▶ " + nf(LIFE.n.fodt) + " blir født i året", LG.x0, LG.y + LG.at[0][1] / 2 + 22, "#ffc2da");
    note("▼ " + nf(LIFE.n.inn) + " flytter inn", X(23), LG.y - LG.h * 0.5, "#7ff5e2");
    note("▲ " + nf(LIFE.n.ut) + " flytter ut", X(46), LG.y - LG.h * 0.5, "#9fd0ff");
    note(nf(LIFE.n.dod) + " dør ▼", rW - LG.x0, LG.y + LG.h * 0.3, "#fff", "right");
  }
  faces();
}
/* The seven people: standing in the river where they are in life, and in front of the house with those of the same age. There the whole group is the button. */
function faces() {
  const B = $("rper");
  if (B.childElementCount !== PERS.length)
    B.replaceChildren(
      ...PERS.map(([n, a], k) =>
        el(
          "button",
          {
            type: "button",
            class: "rfb",
            style: "--c:" + SEG[SEG.findIndex((s) => a >= s[2] && a <= s[3])][4],
            onclick: () => ride("q" + k),
            title: "Et tenkt menneske: " + n + ", " + a + " år. Gå inn her",
            "aria-label": "Et tenkt menneske: " + n + ", " + a + " år. Gå inn her",
          },
          el("span", { class: "rfc" }, el("b", { class: "rfa" }, n[0]), el("span", {}, n + ", " + a)),
        ),
      ),
    );
  const rom = RV.style === "rom";
  B.classList.toggle("front", rom);
  PERS.forEach(([, a], k) => {
    const s = B.children[k].style;
    if (rom) {
      // One for each part of life, and they stand in the same order
      const [x, y, w, h] = RV.grp[k] || [0, 0, 0, 0],
        thin = w < 92,
        lift = thin ? Math.max(12, 44 - h) : 16; // the numbers stand free under them, and there is room for a finger
      s.transform = "translate(" + (x - w / 2).toFixed(1) + "px," + (y - lift).toFixed(1) + "px)";
      s.width = w.toFixed(1) + "px";
      s.height = (h + lift).toFixed(1) + "px";
      B.children[k].classList.toggle("thin", thin);
      return;
    }
    s.width = s.height = "";
    const y = riverY(a, 0.5 + (k % 2 ? 0.2 : -0.2)) - RV.ly * 5;
    B.children[k].style.transform = "translate(" + (lifeX(a) - RV.lx * 12).toFixed(1) + "px," + y.toFixed(1) + "px) translate(-50%,-50%)";
  });
}
/* The events on the two banks: each as near its age as there is room for. Those of Digdir first, then the others. */
function placeLiv(top, bot) {
  RV.ports = [];
  RV.pages = 1;
  if (!hasLife()) return [];
  const low = !small() && rH <= 700, // little height: cards of one line, and as many rows
    h = low ? 32 : 44,
    gap = low ? 4 : 6,
    per = rH > 480 ? 3 : rH > 400 ? 2 : 1;
  R0().dataset.low = low ? "1" : "";
  LG.room = [top + per * (h + gap), bot - per * (h + gap)];
  riverShape();
  const w = small() ? (rW - 28) / 2 : clamp(rW / (low ? 7.7 : 8.4), 112, 190);
  RV.nw = w;
  if (small()) {
    const y0 = LG.y + LG.h * 0.62 + 34,
      n = Math.max(2, Math.floor((bot - y0) / 50) * 2);
    RV.pages = Math.max(1, Math.ceil(RV.all.length / n));
    const pg = ((RV.page % RV.pages) + RV.pages) % RV.pages;
    return RV.all
      .slice(pg * n, pg * n + n)
      .map((x, i) => ({ ...x, sx: 10 + w / 2 + (i % 2) * (w + 8), sy: y0 + 22 + Math.floor(i / 2) * 50, d: 9 }));
  }
  // When there is not room for all, each page still goes from the cradle to the grave: every second or third event
  for (let n = 1; ; n++) {
    const L = RV.all.filter((_, i) => i % n === RV.page % n),
      O = seatLiv(L, top, bot, per, w, h, gap);
    if (O.length < L.length && n < 6) continue;
    RV.pages = n;
    return O;
  }
}
function seatLiv(L, top, bot, per, w, h, gap) {
  const rows = [];
  for (let i = 0; i < per; i++) rows.push([top + h / 2 + i * (h + gap), []], [bot - h / 2 - i * (h + gap), []]);
  const O = [];
  L.forEach((x, i) => {
    const e = LIV[+x.id.slice(1)],
      want = clamp(lifeX(e.a), w / 2 + 8, rW - w / 2 - 8);
    let best = null;
    rows.forEach((r, k) => {
      const last = r[1].at(-1),
        sx = Math.max(want, last == null ? 0 : last + w + gap),
        d = Math.abs(sx - want) + (k > 3 ? 14 : 0) + ((i + k) % 2 ? 9 : 0);
      if (sx <= rW - w / 2 - 8 && (!best || d < best.d)) best = { r, sx, d };
    });
    if (!best) return;
    best.r[1].push(best.sx);
    O.push({ ...x, sx: best.sx, sy: best.r[0], d: 9 });
  });
  return O;
}
