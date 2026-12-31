/* ---- The surface's own figure for each kommune: how many of the rows in front of the reader are tied to it, or, with a law chosen, how many local regulations there rest on it. ---- */
const ownName = () =>
  sel && sel.places && !sel.level
    ? ["Lokale forskrifter som bygger på det du har valgt", "«" + sel.name + "». Kommuner teksten nevner, er også med."]
    : A.id === "losninger"
      ? ["Løsninger kommunen har oppgitt", ""]
      : [
          A.only ? "Endringer i perioden i regler som gjelder kommunen" : "Lover og regler i utvalget som gjelder kommunen",
          "De som nevner kommunen, eller som lokale forskrifter der bygger på.",
        ];
function own() {
  const O = KS.own,
    v = (O.v = {}),
    [a, b] = ownName();
  O.name = a;
  O.note = b;
  const add = (k, n) => {
    const c = DATA.kom.rows[k][0];
    v[c] = (v[c] || 0) + n;
  };
  if (sel && sel.places && !sel.level) for (const [k, [no, n]] of sel.places) add(k, Math.max(n, no == null ? 0 : 1));
  else {
    const at = S.place;
    S.place = "";
    const run = !A.only && !A.notime && !A.yearly && (playing || S.t < S.to),
      src = (at ? A.rows.filter((r) => S.kinds.has(r.kind) && (!A.only || lit(r))) : vis).filter((r) => !run || lit(r));
    if (run) O.name = "Endret fram til " + say(S.t) + ", i regler som gjelder kommunen";
    S.place = at;
    for (const r of src) if (r.places) for (const k of r.places.keys()) add(k, 1);
  }
  const s = Object.values(v).sort((x, y) => x - y),
    u = [...new Set([1, 2, 3, 4].map((i) => s[Math.floor((s.length * i) / 5)] || 0))].filter((x) => x > (s[0] || 0));
  O.breaks = [0, 1, 2, 3].map((i) => u[i] ?? Infinity);
}
/* ---- The map: metres in EUREF89 / UTM 33, the grid of Kartverket's borders, SSB's bydeler and NVE's zones alike, so they lie right on each other. No map is fetched from another service. ---- */
let MAP = null,
  cam = null,
  goal = null,
  camMoves = false,
  camLast = 0,
  fare = {},
  asked = false,
  panels = [];
const gs = () =>
    sel?.level ? sel : S.place || (A.id === "min" && minC()) ? KS.rows.find((r) => r.id === "k" + (S.place || minC())) : null,
  gb = () => (A.measures ? base : KS.rows.filter((r) => r.level === KS.measure().level)),
  far = () => A.views[S.view][1] === "map",
  ring = (p, r) => {
    let x = r[0],
      y = r[1];
    p.moveTo(x, y);
    for (let i = 2; i < r.length; i += 2) {
      x += r[i];
      y += r[i + 1];
      p.lineTo(x, y);
    }
  },
  area = (R) => {
    const p = new Path2D();
    for (const r of R) {
      ring(p, r);
      p.closePath();
    }
    return p;
  },
  span2 = (R) => {
    const b = [1e9, 1e9, -1e9, -1e9];
    for (const r of R) {
      let x = r[0],
        y = r[1];
      for (let i = 0; i < r.length; i += 2) {
        if (i) {
          x += r[i];
          y += r[i + 1];
        }
        b[0] = Math.min(b[0], x);
        b[1] = Math.min(b[1], y);
        b[2] = Math.max(b[2], x);
        b[3] = Math.max(b[3], y);
      }
    }
    return b;
  },
  joinB = (L) => L.reduce((a, b) => [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[2], b[2]), Math.max(a[3], b[3])]);
const NOBASE = Object.fromEntries(
  ["sea", "h600", "h1200", "h1800", "lakes", "ice", "built", "near", "coast", "E", "R", "rail", "fy", "kg", "names"].map((k) => [k, []]),
);
async function getMap() {
  if (asked) return;
  asked = true;
  try {
    // Without the background there is still a map: the kommuner stand on plain ground, and the page says what is missing.
    const [m, B] = await Promise.all([askFile("map.json"), askFile("base.json").catch(() => NOBASE)]),
      shapes = (o, l) => Object.entries(o).forEach(([c, R]) => (MAP.s[l + c] = { p: area(R), b: span2(R) }));
    MAP = {
      s: {},
      land: area(m.land),
      in: m.in,
      files: new Set(m.files),
      read: m.read, // the day the hazard map was read
      lines: LAYERS.map(([k]) => {
        const p = new Path2D();
        m.lines.filter((l) => l[0] === k).forEach((l) => ring(p, l[1]));
        return [k, p];
      }),
    };
    shapes(m.k, "k");
    shapes(m.b, "b");
    readBase(B);
    frameTo(true, true);
  } catch {
    asked = false;
    $("note").hidden = false;
    $("note").textContent = "Kartet kom ikke fram. Bytt visning og prøv igjen.";
  }
}
const fitCam = (b, w = W, h = H - 46, x0 = 0, y0 = 0, pad = 22, top = 66) => {
  const k = Math.min((w - pad * 2) / (b[2] - b[0]), (h - top - pad) / (b[3] - b[1]));
  return { k, x: x0 + w / 2 - (k * (b[0] + b[2])) / 2, y: y0 + top + (h - top - pad) / 2 + (k * (b[1] + b[3])) / 2 };
};
// The whole country, the four cities side by side, or the one that is chosen.
let aim = "",
  seen = null,
  fitAt = -1e4,
  fitted = "";
function frameTo(jump, again) {
  if (!far() || !W) return;
  if (!MAP) {
    getMap();
    return;
  }
  if (S.oil || GEO().measure().level === "o") getOil();
  const lev = GEO().measure().level,
    key = [A.id, lev, S.city, gs()?.id, stedOn() ? stedL() : ""].join();
  if (
    seen &&
    (seen[0] !== W || seen[1] !== H) &&
    (performance.now() - fitAt < 900 || (goal && fitted === goal.k + "|" + goal.x + "|" + goal.y))
  )
    aim = "";
  if (!again && cam && goal && key === aim && seen && (seen[0] !== W || seen[1] !== H)) {
    const dx = (W - seen[0]) / 2,
      dy = (H - seen[1]) / 2;
    for (const c of new Set([cam, goal])) {
      c.x += dx;
      c.y += dy;
    }
    seen = [W, H];
    wake();
    return;
  }
  if (panels.length && seen && (seen[0] !== W || seen[1] !== H)) aim = "";
  seen = [W, H];
  if ((!again && cam && key === aim) || (!again && panels.length && key === aim)) {
    if (gs() && S.haz) getFare(gs().level === "b" ? gs().code.slice(0, 4) : gs().code);
    wake();
    return;
  }
  aim = key;
  panels = [];
  if (lev === "b" && !S.city && !gs()) {
    const C4 = ["Oslo", "Bergen", "Stavanger", "Trondheim"],
      cols = W > 900 ? 4 : 2,
      rw = 4 / cols;
    panels = C4.map((c, i) => {
      const L = KS.rows.filter((r) => r.level === "b" && r.fylke === c),
        w = W / cols,
        h = (H - 50) / rw,
        x = (i % cols) * w,
        y = 50 + Math.floor(i / cols) * h;
      return { c, L, rect: [x, y, w, h], cam: fitCam(joinB(L.map((r) => MAP.s[r.id].b)), w, h, x, y, 14, 44) };
    });
    goal = cam = null;
    wake();
    return;
  }
  const to =
    gs() && MAP.s[gs().id]
      ? ((b) => (gs().level === "o" ? [b[0] - 25000, b[1] - 18000, b[2] + 25000, b[3] + 18000] : b))(MAP.s[gs().id].b)
      : lev === "k" && stedOn()
        ? joinB([...new Set([...stedK(), ...(store.lock ? [store.lock] : [])])].map((c) => MAP.s["k" + c]?.b).filter(Boolean))
        : lev === "o"
          ? [-330000, 6260000, 1010000, 8030000]
          : lev === "b"
            ? joinB(KS.rows.filter((r) => r.level === "b" && r.fylke === S.city).map((r) => MAP.s[r.id].b))
            : [-85000, 6440000, 1125000, 7945000];
  goal = fitCam(to);
  fitAt = performance.now();
  fitted = goal.k + "|" + goal.x + "|" + goal.y;
  if (jump || calm || !cam) cam = { ...goal };
  if (gs() && S.haz) getFare(gs().level === "b" ? sel.code.slice(0, 4) : gs().code);
  wake();
}
// The zones are the hazard map's own file, the same as on the portal's page «Farekart».
const HZKIND = {
  school: "Skole",
  nursing_home: "Sykehjem",
  hospital: "Sykehus",
  fire_station: "Brannstasjon",
  police: "Politistasjon",
  town_hall: "Rådhus",
  airport: "Flyplass",
};
const inZone = (p) => LAYERS.filter(([k]) => p.h[k] === "in").map((l) => l[1].toLowerCase());
/* The kommune's buildings in a zone of a hazard that is on, counted as the dots are drawn, and the hazards that are on in words */
const inChosen = (c) => MAP.in.filter((p) => p[3] === c && p[4].some((k) => S.layers.has(k))).length,
  chosenHaz = () => {
    const n = LAYERS.filter(([k]) => S.layers.has(k)).map((l) => l[1].toLowerCase());
    return n.length > 1 ? n.slice(0, -1).join(", ") + " eller " + n.at(-1) : n[0] || "";
  };
/* Where the legend lies: its left, its top, the height of a line and of them all. On a phone it lies over Sweden and Finland, where it hides nothing of Norway: at the edge when it is
   short, and beside the zoom buttons, with closer lines, when many layers are on (issue #1317). Where the picture is several small maps, a long one lies at the left as before. */
const legendAt = (n, small, whole) => {
  const rh = small && n > 8 ? 15 : 18,
    lh = n * rh + (whole ? 28 : 8);
  if (small && H * 0.35 + lh < H - 150) return [W - 158, Math.round(H * 0.35), rh, lh];
  return [small && whole ? W - 202 : 8, H - lh - (small ? 58 : 12), rh, lh];
};
/* The few buildings in a zone by name, each with the way to it on the map. Before the kommune's own file has come, only the kind of building is known. */
function zoneSpots(c) {
  const L = fare[c]
    ? fare[c].places.filter((p) => inZone(p).length).map((p) => [p.name, p.x, p.y, inZone(p)])
    : MAP.in.filter((p) => p[3] === c).map((p) => [p[2], p[0], p[1], inZone({ h: Object.fromEntries(p[4].map((k) => [k, "in"])) })]);
  return L.length > 3
    ? []
    : L.map(([n, x, y, z]) =>
        el(
          "button",
          { type: "button", class: "lnk2", title: "Vis bygget på kartet", onclick: () => mapTo([x - 900, y - 900, x + 900, y + 900]) },
          n + " (" + z.join(" og ") + ")",
        ),
      );
}
async function getFare(c) {
  if (fare[c] !== undefined || !MAP.files.has(c)) return;
  fare[c] = null;
  try {
    const f = await askFile("../data/farekart/" + c + ".json"),
      [ox, oy] = f.origin,
      sh = (R) => {
        const p = new Path2D();
        for (const poly of R)
          for (const r of Array.isArray(poly[0]) ? poly : [poly]) {
            ring(p, [r[0] + ox, r[1] + oy, ...r.slice(2)]);
            p.closePath();
          }
        return p;
      },
      ln = (L) => {
        const p = new Path2D();
        L.forEach((l) => ring(p, [l[0] + ox, l[1] + oy, ...l.slice(2)]));
        return p;
      };
    fare[c] = {
      read: f.read_on,
      sea: sh(f.base.sea),
      lakes: sh(f.base.lakes),
      built: sh(f.base.built),
      roads: ln([...(f.base.roads.E || []), ...(f.base.roads.F || [])]),
      rail: ln(f.base.rail || []),
      names: f.base.names.map((n) => [n[0] + ox, n[1] + oy, n[2], n[3]]),
      zones: LAYERS.map(([k]) => [k, f.zones[k] ? sh(f.zones[k]) : null]),
      places: f.places.map((p) => ({
        name: (HZKIND[p.kind] || "Bygg") + ": " + p.name,
        x: p.at[0][0] + ox,
        y: p.at[0][1] + oy,
        h: Object.fromEntries(Object.entries(p.hazards).map(([k, v]) => [k, v.state])),
      })),
    };
    wake();
  } catch {
    fare[c] = undefined;
  }
}
// The land as it is, from Kartverket's map in 1:1 million: sea and coast, heights, lakes, ice, towns, roads. The neighbours are Natural Earth's.
async function getOil() {
  if (getOil.on) return;
  getOil.on = true;
  try {
    const o = OIL || (await loadOil());
    MAP.oil = {
      pipe: o.pipe.map(([n, k, L]) => {
        const p = new Path2D();
        for (const l of L) ring(p, l);
        return [n, k, p];
      }),
      fac: o.fac,
    };
    OS.rows.forEach((r) => {
      if (r.rings.length) {
        const b = span2(r.rings);
        MAP.s[r.id] = { p: area(r.rings), b, at: [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2] };
      }
    });
    wake();
  } catch {
    getOil.on = false;
  }
}
let OIL = null;
async function loadOil() {
  return OIL || (OIL = await askFile("oil.json"));
}
const oilR = (r, s) => clamp(Math.sqrt(r.left / 576) * clamp(17 + s * 5, 17, 46), 2.4, 46);
function offshore(c, rect, taken, lev, s) {
  const px = (w) => w / c.k,
    on = lev === "o" ? new Set(vis) : { has: () => true };
  g.setTransform(DPR * c.k, 0, 0, -DPR * c.k, DPR * c.x, DPR * c.y);
  for (const [n, k, p] of MAP.oil.pipe) {
    g.strokeStyle = C[k];
    g.globalAlpha = 0.55;
    g.lineWidth = px(s > 2 ? 1.8 : 1);
    g.stroke(p);
  }
  for (const r of OS.rows) {
    const m = MAP.s[r.id];
    if (!m || !on.has(r)) continue;
    g.fillStyle = C[r.hc];
    g.globalAlpha = lev === "o" && S.glyph === "farge" ? 0.9 : 0.45;
    if (lev === "o" && S.glyph === "farge") {
      g.fillStyle = C[OS.step(OS.val(r))];
      g.strokeStyle = C.ink;
      g.lineWidth = px(0.8);
      g.stroke(m.p);
    }
    g.fill(m.p, "evenodd");
    if (r === hot || r === sel) {
      g.globalAlpha = 1;
      g.strokeStyle = C.ink;
      g.lineWidth = px(2.4);
      g.stroke(m.p);
    }
  }
  g.globalAlpha = 1;
  g.setTransform(DPR, 0, 0, DPR, 0, 0);
  for (const [n, x, y, land] of MAP.oil.fac) {
    if (!land && s < 3) continue;
    const X = c.x + c.k * x,
      Y = c.y - c.k * y;
    if (X < rect[0] || X > rect[0] + rect[2] || Y < rect[1] || Y > rect[1] + rect[3]) continue;
    g.fillStyle = land ? C.gas : C.ink;
    g.strokeStyle = C.panel;
    g.lineWidth = 1.3;
    g.beginPath();
    land ? g.rect(X - 4, Y - 4, 8, 8) : g.arc(X, Y, 2.6, 0, 7);
    g.fill();
    g.stroke();
    if (land && s > 0.55 && free(taken, X, Y + 15, n.length * 3.5 + 3, 7)) write(n, X, Y + 18, { al: "center", z: 12 });
  }
  const big = [...OS.rows].filter((r) => r.left > 0 && MAP.s[r.id]).sort((a, b) => b.left - a.left);
  if (s < 9)
    for (const r of big) {
      const m = MAP.s[r.id],
        X = c.x + c.k * m.at[0],
        Y = c.y - c.k * m.at[1];
      g.fillStyle = C[r.hc];
      g.globalAlpha = 0.68;
      g.beginPath();
      g.arc(X, Y, oilR(r, s), 0, 7);
      g.fill();
      g.globalAlpha = 1;
      g.strokeStyle = C.panel;
      g.lineWidth = 1;
      g.stroke();
    }
  for (const r of big) {
    const m = MAP.s[r.id];
    if (!m || !on.has(r)) continue;
    const X = c.x + c.k * m.at[0],
      Y = c.y - c.k * m.at[1];
    if (
      X > rect[0] &&
      X < rect[0] + rect[2] &&
      Y > rect[1] &&
      Y < rect[1] + rect[3] &&
      (s > 1.3 || r.left > 85) &&
      free(taken, X, Y + (s < 9 ? oilR(r, s) + 9 : -9), r.name.length * 3.6 + 4, 8)
    )
      write(r.name, X, Y + (s < 9 ? oilR(r, s) + 13 : -6), { al: "center", z: 12, halo: C.sea });
  }
}
const GLYPHS = [
    ["farge", "Farge"],
    ["sirkler", "Sirkler"],
    ["kake", "Kake"],
    ["soyler", "Søyler"],
    ["trend", "Utvikling"],
  ],
  AGE = [
    ["Under 18 år", "guide"],
    ["18–66 år", "law"],
    ["67–79 år", "form"],
    ["80 år og eldre", "svc"],
  ],
  USEC = ["form", "law", "svc", "clay", "guide", "mute"];
let GL = [],
  pin = null,
  stamp = 0;
const LAY = {};
function firstKommuneName(name) {
  const end = name.indexOf(" - ");
  return end < 0 ? name : name.slice(0, end);
}
function kommuneAnchor(r, names) {
  const name = firstKommuneName(r.name);
  return names.find((n) => n[5] === r.code && n[0] === name) || names.find((n) => n[5] === r.code && n[3] < 3);
}
function readBase(B) {
  const L = (R) => {
      const p = new Path2D();
      for (const r of R) ring(p, r);
      return p;
    },
    big = B.lakes.filter((r) => {
      const b = span2([r]);
      return (b[2] - b[0]) * (b[3] - b[1]) > 4e7;
    });
  MAP.g = {
    sea: area(B.sea),
    h: [B.h600, B.h1200, B.h1800].map(area),
    lakes: area(B.lakes),
    big: area(big),
    ice: area(B.ice),
    built: area(B.built),
    near: area(B.near),
    coast: L(B.coast),
    E: L(B.E),
    R: L(B.R),
    rail: L(B.rail),
    fy: L(B.fy),
    kg: L(B.kg),
  };
  MAP.names = B.names;
  const all = new Path2D();
  for (const k in MAP.s) if (k[0] === "k") all.addPath(MAP.s[k].p);
  MAP.g.all = all;
  for (const r of KS.rows) {
    const s = MAP.s[r.id],
      b = s.b,
      n = r.level === "k" ? kommuneAnchor(r, B.names) : null;
    s.at = n ? [n[1], n[2]] : [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2];
  }
  MAP.fy = new Map();
  for (const r of KS.rows)
    if (r.level === "k") {
      const f = MAP.fy.get(r.fylke) || { name: r.fylke, rows: [], people: 0 };
      f.rows.push(r);
      f.people += r.people;
      MAP.fy.set(r.fylke, f);
    }
  for (const f of MAP.fy.values()) {
    const w = f.rows.reduce((n, r) => n + Math.sqrt(r.people), 0);
    f.at = [0, 1].map((i) => f.rows.reduce((n, r) => n + MAP.s[r.id].at[i] * Math.sqrt(r.people), 0) / w);
    f.b = joinB(f.rows.map((r) => [...MAP.s[r.id].at, ...MAP.s[r.id].at]));
  }
  $("spots").replaceChildren(
    ...B.names
      .filter((n) => n[3] !== 6)
      .slice(0, 2600)
      .map((n) => el("option", { value: n[0] })),
  );
}
function goTo(w) {
  if (!MAP?.names || !w) return;
  const q = bare(w.trim()),
    n = MAP.names.find((n) => bare(n[0]) === q) || MAP.names.find((n) => bare(n[0]).startsWith(q));
  if (!q) return;
  if (!n) return toast("Vi fant ikke «" + w.trim() + "» på kartet.");
  if (!cam) {
    S.city = "";
    setMeasure("old");
  }
  pin = [n[1], n[2], n[0]];
  const r = n[3] > 2 ? 42000 : n[3] ? 15000 : 22000;
  goal = fitCam([n[1] - r, n[2] - r * 0.7, n[1] + r, n[2] + r * 0.7]);
  if (calm) cam = { ...goal };
  wake();
}
// A layer is drawn once and used again until the reader moves the map, so that the timeline runs smoothly over it.
function layer(key, c, rect, paint) {
  const sig = [c.k, c.x, c.y, W, H, DPR, stamp, ...rect].join();
  let L = LAY[key];
  if (!L || L.sig !== sig) {
    const v = L?.v || document.createElement("canvas");
    if (v.width !== pic.width || v.height !== pic.height) {
      v.width = pic.width;
      v.height = pic.height;
    }
    const q = v.getContext("2d");
    q.setTransform(DPR, 0, 0, DPR, 0, 0);
    q.clearRect(0, 0, W, H);
    q.save();
    q.beginPath();
    q.rect(...rect);
    q.clip();
    q.setTransform(DPR * c.k, 0, 0, -DPR * c.k, DPR * c.x, DPR * c.y);
    q.lineJoin = "round";
    paint(q, c.k * 1000, (w) => w / c.k);
    q.restore();
    L = LAY[key] = { sig, v };
  }
  g.setTransform(1, 0, 0, 1, 0, 0);
  if (L.v.width && L.v.height) g.drawImage(L.v, 0, 0);
}
const under = (q, s, px) => {
    const G = MAP.g;
    q.fillStyle = C.sea;
    q.fillRect(-3e6, 5e6, 8e6, 5e6);
    q.fillStyle = q.strokeStyle = C.near;
    q.lineWidth = 5000;
    q.fill(G.near, "evenodd");
    q.stroke(G.near);
    q.fillStyle = C.land;
    q.fill(G.all);
    q.fillStyle = C.relief;
    G.h.forEach((p, i) => {
      q.globalAlpha = [0.13, 0.17, 0.2][i];
      q.fill(p, "evenodd");
    });
    q.globalAlpha = 1;
  },
  over = (q, s, px) => {
    const G = MAP.g;
    q.fillStyle = C.sea;
    q.fill(G.sea, "evenodd");
    q.fill(s > 1.3 ? G.lakes : G.big, "evenodd");
    q.fillStyle = C.ice;
    q.globalAlpha = 0.85;
    q.fill(G.ice, "evenodd");
    q.globalAlpha = 1;
    q.strokeStyle = C.coast;
    q.lineWidth = px(s > 2 ? 1 : 0.7);
    q.stroke(G.coast);
    if (s > 2) {
      q.lineWidth = px(0.6);
      q.stroke(G.lakes);
    }
    if (s > 1.2) {
      q.fillStyle = C.ink;
      q.globalAlpha = 0.22;
      q.fill(G.built);
      q.globalAlpha = 1;
    }
    if (s > 0.8) {
      q.strokeStyle = C.svc;
      q.globalAlpha = s > 2 ? 0.75 : 0.45;
      q.lineWidth = px(s > 4 ? 2.2 : 1.1);
      q.stroke(G.E);
      if (s > 2.2) {
        q.globalAlpha = 0.5;
        q.lineWidth = px(1);
        q.stroke(G.R);
      }
      if (s > 2.2) {
        q.strokeStyle = C.ink;
        q.globalAlpha = 0.6;
        q.lineWidth = px(1.1);
        q.setLineDash([px(6), px(3)]);
        q.stroke(G.rail);
        q.setLineDash([]);
      }
      q.globalAlpha = 1;
    }
  };
// Names, the largest places first. One that would lie on another gives way.
function names(c, rect, taken) {
  const s = c.k * 1000,
    X = (x) => c.x + c.k * x,
    Y = (y) => c.y - c.k * y,
    least = s < 0.45 ? 42000 : s < 0.8 ? 20000 : s < 1.6 ? 9000 : s < 3 ? 3000 : s < 7 ? 600 : 0;
  let n = 0;
  for (const [w, x, y, k, pop] of MAP.names) {
    if (n > 90) break;
    if (
      k < 3
        ? k === 0
          ? pop < least
          : k === 1
            ? pop < least * 1.6 || s < 1.3
            : s < 5
        : k === 3
          ? s < 2.4
          : k === 4
            ? s < 1.9
            : k === 5
              ? s < 4.5
              : s < 1.6
    )
      continue;
    const px = X(x),
      py = Y(y);
    if (px < rect[0] + 4 || px > rect[0] + rect[2] - 4 || py < rect[1] + 8 || py > rect[1] + rect[3] - 6) continue;
    if (k === 6) {
      if (!free(taken, px, py, 9, 9)) continue;
      g.save();
      g.translate(px, py);
      g.fillStyle = C.accent;
      g.beginPath();
      g.arc(0, 0, 7.5, 0, 7);
      g.fill();
      g.fillStyle = C.on;
      g.font = "11px system-ui,sans-serif";
      g.textAlign = "center";
      g.fillText("✈", 0, 4);
      g.restore();
      n++;
      continue;
    }
    const z = k === 0 ? (pop > 90000 ? 15 : 13.5) : k < 3 ? 12.5 : 12,
      half = w.length * z * 0.27 + 5,
      dy = k < 3 ? -7 : 4;
    if (!free(taken, px, py + dy - 4, half, 8)) continue;
    if (k < 3) {
      g.fillStyle = C.ink;
      g.beginPath();
      g.arc(px, py, k ? 2 : pop > 90000 ? 3.4 : 2.6, 0, 7);
      g.fill();
    }
    g.save();
    if (k > 2) g.globalAlpha = 0.85;
    write(w, px, py + dy, { al: "center", z, b: k === 0 && pop > 40000, soft: k > 2, halo: k === 3 ? C.sea : null });
    g.restore();
    n++;
  }
}
const free = (T, x, y, w, h) => {
  if (T.some((o) => Math.abs(o[0] - x) < o[2] + w && Math.abs(o[1] - y) < o[3] + h)) return false;
  T.push([x, y, w, h]);
  return true;
};
/* ---- The figures as small charts on the map: for each fylke when the country is in view, for each kommune when there is room for them. ---- */
const TOTAL = new Set(["rtsum", "local", "own"]),
  byUse = () => GEO().measure().part === "Hva tjenestene koster";
function unitOf(o, m) {
  // o is a kommune, a bydel or a fylke; the figure of a fylke is the sum, or the mean weighted by residents
  const L = o.rows || [o],
    K = DATA.kom,
    at =
      o.level === "o"
        ? (y) => A.val(o, m.id, y)
        : (y) => {
            if (m.id === "old" || m.id === "b-old") {
              let a = 0,
                b = 0;
              for (const r of L) {
                const v = K.age[r.id]?.[y];
                if (v) {
                  a += v[3];
                  b += v[0] + v[1] + v[2] + v[3];
                }
              }
              return b ? (a / b) * 100 : null;
            }
            let a = 0,
              b = 0;
            for (const r of L) {
              const v = GEO().val(r, m.id, y);
              if (v != null) {
                a += TOTAL.has(m.id) ? v : v * r.people;
                b += r.people;
              }
            }
            return b ? (TOTAL.has(m.id) ? a : a / b) : null;
          };
  return {
    o,
    name: o.level === "k" ? firstKommuneName(o.name) : o.name,
    people: o.level === "o" ? Math.max(0, A.val(o) || 0) : o.people,
    at,
    pie:
      o.level === "o"
        ? (y) => A.slices(o, y)
        : (y) => {
            const n = byUse() ? 6 : 4,
              s = Array(n).fill(0);
            for (const r of L) {
              const v = byUse() ? K.use.k[r.id]?.map((x) => x * r.people) : K.age[r.id]?.[y];
              if (v) v.forEach((x, i) => (s[i] += x));
            }
            return s;
          },
  };
}
function glyphs(c, rect, taken, lev) {
  const m = GEO().measure(),
    s = c.k * 1000,
    X = (x) => c.x + c.k * x,
    Y = (y) => c.y - c.k * y,
    ys = m.years,
    y = GEO().yr(S.t),
    wide = lev === "k" && s < 1.45,
    kind = S.glyph,
    P0 = KS.now, // the first year of the projection
    py = lev === "b" ? (ys.includes(y) ? y : P0) : +y < +P0 ? P0 : y;
  const show = A.measures ? new Set(vis) : null;
  let U = wide
    ? [...MAP.fy.values()]
    : GEO().rows.filter(
        (r) =>
          r.level === lev &&
          (lev === "k" || !S.city || r.fylke === S.city || rect[4] === r.fylke) &&
          (!show || show.has(r)) &&
          MAP.s[r.id] &&
          (!rect[4] || r.fylke === rect[4]),
      );
  U = U.map((o) => {
    const a = o.rows ? o.at : MAP.s[o.id].at;
    return { ...unitOf(o, m), x: X(a[0]), y: Y(a[1]), ax: X(a[0]), ay: Y(a[1]) };
  })
    .filter(
      (u) =>
        (lev !== "o" || u.people > 0) && u.x > rect[0] - 10 && u.x < rect[0] + rect[2] + 10 && u.y > rect[1] && u.y < rect[1] + rect[3],
    )
    .sort((a, b) => b.people - a.people);
  const most = (l) => Math.max(...KS.rows.filter((r) => r.level === l).map((r) => r.people)), // the largest kommune or bydel, for the size of a sign
    mx = wide ? most("k") : lev === "b" ? most("b") : lev === "o" ? A.peak() : Math.max(60000, U[0]?.people || 0),
    R = (u) =>
      kind === "sirkler" || kind === "kake"
        ? clamp(
            Math.sqrt(u.people / mx) * (wide ? 31 : lev === "b" ? 20 : lev === "o" ? clamp(26 + s * 4, 30, 60) : 40),
            wide ? (kind === "kake" ? 20 : 15) : lev === "b" ? 10 : lev === "o" ? 2.5 : 9,
            60,
          )
        : kind === "trend"
          ? 31
          : 21;
  U.forEach((u) => (u.r = R(u)));
  if (wide) {
    const box = (u) => [Math.max(u.r, u.name.length * 3.7) + 3, u.r + (kind === "trend" ? 9 : 13)];
    for (let q = 0; q < 420; q++) {
      for (let i = 0; i < U.length; i++)
        for (let j = i + 1; j < U.length; j++) {
          const a = U[i],
            b = U[j],
            A2 = box(a),
            B2 = box(b),
            dx = b.x - a.x || 0.1,
            dy = b.y - a.y || 0.1,
            ox = A2[0] + B2[0] - Math.abs(dx),
            oy = A2[1] + B2[1] - Math.abs(dy);
          if (ox > 0 && oy > 0) {
            if (ox < oy * 1.3) {
              const e = ox * 0.26 * Math.sign(dx);
              a.x -= e;
              b.x += e;
            } else {
              const e = oy * 0.26 * Math.sign(dy);
              a.y -= e;
              b.y += e;
            }
          }
        }
      const pull = q < 300 ? 0.02 : 0;
      U.forEach((u) => {
        u.x = clamp(u.x + (u.ax - u.x) * pull, rect[0] + 40, rect[0] + rect[2] - 70);
        u.y = clamp(u.y + (u.ay - u.y) * pull, rect[1] + u.r + 62, rect[1] + rect[3] - u.r - 84);
      });
    }
  } else
    U = U.filter(
      (u) =>
        (lev === "o" && kind === "sirkler") ||
        free(taken, u.x, u.y, u.r + (lev === "o" ? -u.r * 0.3 : 2), u.r + (lev === "b" || s > 3 ? 9 : lev === "o" ? -u.r * 0.55 : 2)),
    ).slice(0, 160);
  const vals = U.flatMap((u) => [u.at(y), u.at(ys[0])]).filter((v) => v != null),
    hi = Math.max(...vals.map(Math.abs), 1e-9),
    mid =
      ys.length < 2
        ? GEO().mid(
            GEO().rows.filter((r) => r.level === lev),
            y,
          )
        : null;
  const late = [];
  for (const u of U) {
    const v = u.at(y),
      col = C[GEO().step(v)],
      { x, y: Yy, r } = u;
    if (wide && Math.hypot(x - u.ax, Yy - u.ay) > r * 0.7) {
      g.strokeStyle = C.ink;
      g.globalAlpha = 0.55;
      g.lineWidth = 1;
      g.beginPath();
      g.moveTo(u.ax, u.ay);
      g.lineTo(x, Yy);
      g.stroke();
      g.globalAlpha = 1;
      g.beginPath();
      g.arc(u.ax, u.ay, 2.4, 0, 7);
      g.fillStyle = C.ink;
      g.fill();
    }
    if (kind === "sirkler") {
      g.fillStyle = lev === "o" ? C[u.o.hc] : col;
      g.globalAlpha = lev === "o" ? 0.72 : 0.94;
      g.beginPath();
      g.arc(x, Yy, r, 0, 7);
      g.fill();
      g.globalAlpha = 1;
      g.strokeStyle = C.panel;
      g.lineWidth = 2;
      g.stroke();
      if (r > (lev === "o" ? 19 : 15) && v != null)
        late.push(() => {
          const w = GEO()
            .fmt(v)
            .replace(/ (kr|mill\. kr|innbyggere)$/, "");
          g.font = "600 12px system-ui,sans-serif";
          g.textAlign = "center";
          g.lineWidth = 3.5;
          g.strokeStyle = C.panel;
          g.strokeText(w, x, Yy + 4.5);
          g.fillStyle = C.ink;
          g.fillText(w, x, Yy + 4.5);
        });
    } else if (kind === "kake") {
      const P = u.pie(py),
        T = P.reduce((a, b) => a + b, 0);
      g.fillStyle = C.panel;
      g.beginPath();
      g.arc(x, Yy, r + 2, 0, 7);
      g.fill();
      let a = -Math.PI / 2;
      if (T)
        P.forEach((q, i) => {
          const e = a + (q / T) * Math.PI * 2;
          g.fillStyle = C[lev === "o" ? A.sliceC[i] : byUse() ? USEC[i] : AGE[i][1]];
          g.beginPath();
          g.moveTo(x, Yy);
          g.arc(x, Yy, r, a, e);
          g.closePath();
          g.fill();
          g.strokeStyle = C.panel;
          g.lineWidth = 1;
          g.stroke();
          a = e;
        });
      if (lev !== "o" && !byUse() && T && r > 19) {
        const ih = Math.max(r * 0.5, 14); // room for a share in letters of 12 px, and a smaller pie has none
        g.fillStyle = C.panel;
        g.beginPath();
        g.arc(x, Yy, ih, 0, 7);
        g.fill();
        g.fillStyle = C.ink;
        g.font = "600 12px system-ui,sans-serif";
        g.textAlign = "center";
        g.fillText(Math.round((P[3] / T) * 100) + "%", x, Yy + 4);
      }
    } else if (kind === "soyler" || ys.length < 2) {
      const a = ys.length > 1 ? u.at(ys[0]) : mid,
        h = 26,
        bw = 11,
        base = Yy + 14,
        bar = (q, i, fill) => {
          if (q == null) return;
          const z = Math.max(1, (Math.abs(q) / hi) * h);
          g.fillStyle = fill;
          g.fillRect(x - bw - 1 + i * (bw + 2), q < 0 ? base : base - z, bw, z);
        };
      g.fillStyle = C.panel;
      g.globalAlpha = 0.9;
      g.beginPath();
      g.roundRect(x - 20, base - h - 17, 40, h + 22, 5);
      g.fill();
      g.globalAlpha = 1;
      bar(a, 0, C.mute);
      bar(v, 1, C.accent);
      g.strokeStyle = C.ink;
      g.lineWidth = 1;
      g.beginPath();
      g.moveTo(x - 16, base + 0.5);
      g.lineTo(x + 16, base + 0.5);
      g.stroke();
      if (v != null)
        write(
          GEO()
            .fmt(v)
            .replace(/ (kr|mill\. kr|innbyggere)$/, ""),
          x,
          base - h - 5,
          { al: "center", z: 12, b: 1 },
        );
    } else {
      const q = ys.map((z) => u.at(z)),
        ok = q.filter((z) => z != null),
        lo = Math.min(...ok),
        up = Math.max(...ok),
        px = (i) => x - 27 + (i / (ys.length - 1)) * 54,
        pz = (n) => Yy + 11 - ((n - lo) / (up - lo || 1)) * 20;
      g.fillStyle = C.panel;
      g.globalAlpha = 0.93;
      g.beginPath();
      g.roundRect(x - 32, Yy - 26, 64, 43, 6);
      g.fill();
      g.globalAlpha = 1;
      g.strokeStyle = C.mute;
      g.lineWidth = 1.6;
      const line = (n, st) => {
        g.strokeStyle = st;
        g.beginPath();
        let on = false;
        q.slice(0, n).forEach((z, i) => {
          if (z == null) return;
          on ? g.lineTo(px(i), pz(z)) : g.moveTo(px(i), pz(z));
          on = true;
        });
        g.stroke();
      };
      line(q.length, C.mute);
      const k = ys.indexOf(y);
      g.lineWidth = 2.2;
      line(k + 1, C.accent);
      if (v != null) {
        g.fillStyle = C.accent;
        g.beginPath();
        g.arc(px(k), pz(v), 3.4, 0, 7);
        g.fill();
        write(
          GEO()
            .fmt(v)
            .replace(/ (kr|mill\. kr|innbyggere)$/, ""),
          x,
          Yy - 14,
          { al: "center", z: 12, b: 1 },
        );
      }
    }
    if (wide || lev === "b" || s > 3 || (lev === "o" && u.r > 11 && free(taken, x, Yy + r + 11, u.name.length * 3.6, 7)))
      late.push(() =>
        write(u.name, x, Yy + r + (kind === "soyler" || ys.length < 2 ? 12 : kind === "trend" ? 1 : 15), {
          al: "center",
          z: wide ? 13 : 12,
          b: wide,
        }),
      );
    GL.push({ x, y: Yy, r: r + 3, u });
  }
  late.forEach((f) => f());
}
function drawMap(now) {
  const nt = $("note");
  if (!MAP) {
    getMap();
    return;
  }
  GL = [];
  if (!MAP.g) return;
  camMoves = false;
  if (cam && goal) {
    const dt = Math.min(60, now - (camLast || now)) / 1000,
      q = 1 - Math.exp(-dt * 6);
    camLast = now;
    const d = Math.abs(Math.log(goal.k / cam.k)) + Math.hypot(goal.x - cam.x, goal.y - cam.y) / 900;
    if (d > 0.004) {
      const k = cam.k * (goal.k / cam.k) ** q,
        cx = (c) => (W / 2 - c.x) / c.k,
        cy = (c) => (c.y - H / 2) / c.k,
        f = Math.abs(goal.k - cam.k) < 1e-9 ? q : (1 / cam.k - 1 / k) / (1 / cam.k - 1 / goal.k),
        x = cx(cam) + (cx(goal) - cx(cam)) * f,
        y = cy(cam) + (cy(goal) - cy(cam)) * f;
      cam = { k, x: W / 2 - x * k, y: H / 2 + y * k };
      camMoves = true;
    } else cam = { ...goal };
  } else camLast = 0;
  const show = A.measures ? new Set(vis) : { has: () => true },
    filt = A.measures && vis.length < gb().length,
    use = (c) => g.setTransform(DPR * c.k, 0, 0, -DPR * c.k, DPR * c.x, DPR * c.y),
    plain = () => g.setTransform(DPR, 0, 0, DPR, 0, 0),
    lev = KS && GEO().measure().level,
    colour = S.glyph === "farge",
    hz = S.haz,
    tint = (r, a) => {
      g.globalAlpha = a;
      g.fillStyle = C[GEO().step(GEO().val(r))];
      g.fill(MAP.s[r.id].p, "evenodd");
      g.globalAlpha = 1;
    };
  const one = (c, rect, L, key) => {
    const s = c.k * 1000,
      px = (w) => w / c.k,
      code = gs() ? (gs().level === "b" ? gs().code.slice(0, 4) : gs().code) : null,
      F = hz && code && !panels.length ? fare[code] : null,
      taken = [];
    layer("u" + key, c, rect, under);
    plain();
    g.save();
    g.beginPath();
    g.rect(...rect.slice(0, 4));
    g.clip();
    use(c);
    if (lev !== "o")
      for (const r of L)
        if (!S.over.has("zone") && (colour || (filt && show.has(r)))) tint(r, show.has(r) ? (hz ? 0.25 : S.over.size ? 0.34 : 0.62) : 0.1);
    g.strokeStyle = C.ink;
    g.globalAlpha = s > 2 ? 0.5 : 0.28;
    g.lineWidth = px(s > 4 ? 1.1 : 0.5);
    if (lev === "k" || s > 2) g.stroke(MAP.g.kg);
    if (lev === "b" || s > 5)
      for (const r of KS.rows)
        if (r.level === "b") {
          g.globalAlpha = 0.55;
          g.stroke(MAP.s[r.id].p);
        }
    g.globalAlpha = 0.75;
    g.lineWidth = px(s > 2 ? 1.8 : 1.1);
    g.stroke(MAP.g.fy);
    g.globalAlpha = 1;
    if (filt && lev !== "o")
      for (const r of vis)
        if (MAP.s[r.id] && r.level === lev) {
          g.strokeStyle = C.ink;
          g.lineWidth = px(1.4);
          g.stroke(MAP.s[r.id].p);
        }
    g.restore();
    layer("o" + key, c, rect, over);
    plain();
    g.save();
    g.beginPath();
    g.rect(...rect.slice(0, 4));
    g.clip();
    use(c);
    if (F) {
      g.save();
      g.clip(MAP.s["k" + code].p, "evenodd");
      g.fillStyle = C.sea;
      g.fill(F.sea, "evenodd");
      g.fill(F.lakes, "evenodd");
      g.globalAlpha = 0.16;
      g.fillStyle = C.ink;
      g.fill(F.built);
      g.globalAlpha = 0.45;
      g.strokeStyle = C.ink;
      g.lineWidth = px(1.2);
      g.stroke(F.roads);
      g.globalAlpha = 1;
      for (const [k, p] of F.zones)
        if (p && S.layers.has(k)) {
          g.globalAlpha = 0.5;
          g.fillStyle = C[k];
          g.fill(p, "evenodd");
          g.globalAlpha = 0.95;
          g.strokeStyle = C[k];
          g.lineWidth = px(1);
          g.stroke(p);
        }
      g.restore();
      g.globalAlpha = 1;
    } else if (hz)
      for (const [k, p] of MAP.lines)
        if (S.layers.has(k)) {
          g.strokeStyle = C[k];
          g.lineWidth = px(s > 5 ? 3 : 1.8);
          g.stroke(p);
        }
    const own = HOME && MAP.s[HOME];
    if (own && !panels.length) {
      g.strokeStyle = C.svc;
      g.lineWidth = px(2.4);
      g.stroke(own.p);
    }
    for (const r of [hot, gs()])
      if (r && MAP.s[r.id] && (!rect[4] || r.fylke === rect[4])) {
        g.strokeStyle = C.ink;
        g.lineWidth = px(2.6);
        g.stroke(MAP.s[r.id].p);
      }
    plain();
    const X = (x) => c.x + c.k * x,
      Y = (y) => c.y - c.k * y;
    if (F)
      for (const p of F.places) {
        const st = LAYERS.filter(([k]) => S.layers.has(k) && p.h[k] === "in");
        g.beginPath();
        g.arc(X(p.x), Y(p.y), st.length ? 6 : 3.2, 0, 7);
        g.fillStyle = st.length ? C[st[0][0]] : C.panel;
        g.fill();
        g.lineWidth = st.length ? 2 : 1.2;
        g.strokeStyle = C.ink;
        g.stroke();
        if (st.length) taken.push([X(p.x), Y(p.y), 8, 8]);
      }
    else if (hz)
      for (const p of MAP.in) {
        const k = p[4].find((k) => S.layers.has(k));
        if (!k) continue;
        const x = X(p[0]),
          y = Y(p[1]);
        if (x < rect[0] || x > rect[0] + rect[2] || y < rect[1] || y > rect[1] + rect[3]) continue;
        g.beginPath();
        g.arc(x, y, s > 5 ? 5.5 : 3, 0, 7);
        g.fillStyle = C[k];
        g.fill();
        g.lineWidth = 1.2;
        g.strokeStyle = C.panel;
        g.stroke();
      }
    lagPaint(c, rect, key, s, taken);
    if (MAP.oil && S.oil) offshore(c, rect, taken, lev, s);
    if (!colour) glyphs(c, rect, taken, lev);
    if (rect[4]) write(rect[4], rect[0] + rect[2] / 2, rect[1] + 26, { al: "center", b: 1, z: 16 });
    if (lev === "b" && colour)
      L.forEach((r) => {
        const b = MAP.s[r.id].b,
          w = (b[2] - b[0]) * c.k,
          x = X(MAP.s[r.id].at[0]),
          y = Y(MAP.s[r.id].at[1]);
        if (w > 44 && free(taken, x, y - 4, Math.min(w * 0.6, r.name.length * 3.5 + 4), 8))
          write(r.name, x, y, { al: "center", z: 12, b: 1, w: w * 1.2 });
      });
    if (!rect[4] && (colour || s > 1.45 || (s <= 1.45 && false))) names(c, rect, taken);
    if (pin && !rect[4]) {
      const x = X(pin[0]),
        y = Y(pin[1]);
      g.strokeStyle = C.svc;
      g.lineWidth = 3;
      g.beginPath();
      g.arc(x, y, 13, 0, 7);
      g.stroke();
    }
    g.restore();
  };
  if (panels.length) panels.forEach((p, i) => one(p.cam, [...p.rect, p.c], p.L, "p" + i));
  else if (cam) one(cam, [0, 0, W, H], gb(), "m");
  // what the colours mean, and how long a hundred kilometres are
  plain();
  const m = GEO().measure(),
    b = m.breaks,
    items = [];
  if (lev === "o" && S.glyph === "sirkler") items.push([C.oil, "Mest olje"], [C.gas, "Mest gass"]);
  else if (lev === "o" && S.glyph === "kake") items.push([C.oil, "Olje som er igjen"], [C.gas, "Gass som er igjen"], [C.m0, "Tatt opp"]);
  else if (S.glyph === "kake") {
    (byUse() ? DATA.kom.use.names.map((n, i) => [n, USEC[i]]) : AGE).forEach(([n, c]) => items.push([C[c], n]));
  } else if (S.glyph === "soyler" || (S.glyph === "trend" && m.years.length < 2)) {
    items.push([C.mute, m.years.length > 1 ? m.years[0] : "I midten av landet"], [C.accent, GEO().yr(S.t)]);
  } else if (S.glyph === "trend") items.push([C.accent, m.years[0] + " til " + GEO().yr(S.t)], [C.mute, "Resten, til " + m.years.at(-1)]);
  else
    for (let i = 5; i >= 0; i--) {
      if (i > 1 && b[i - 2] === Infinity) continue;
      items.push([
        C["m" + (i && m.unit === "år" ? 6 - i : i)],
        i === 0
          ? GEO().fmt(null)
          : m.unit === "år"
            ? i > 1
              ? GEO().fmt(b[i - 2])
              : m.first
            : i === 1
              ? b[0] === Infinity
                ? "Funnet"
                : "Under " + GEO().fmt(b[0])
              : i === 5 || b[i - 1] === Infinity
                ? GEO().fmt(b[i - 2]) + " eller mer"
                : GEO()
                    .fmt(b[i - 2])
                    .replace(/ (mill\. Sm³|kr|%|mill\. kr|innbyggere)$/, "") +
                  " til " +
                  GEO().fmt(b[i - 1]),
      ]);
    }
  if (S.over.has("zone") || hazOnly()) items.length = 0;
  const kr = krOn();
  if (kr) items.splice(0, items.length, ...krLegend(kr));
  // every shade the map can have keeps its line, on a phone too
  const small = W < 520;
  if (kr) items.unshift([null, krName(kr)]);
  for (const k of S.over)
    if (KR[k]) continue;
    else if (k === "oil") items.push([C.oil, "Mest olje"], [C.gas, "Mest gass"]);
    else if (k === "kabel") {
      if (W < 700) items.length = 0;
      items.push(...kLeg());
    } else if (k === "dep") items.push([C.met, "Metaller"], [C.imi, "Industrimineraler"], [C.nat, "Naturstein"]);
    else if (k === "zone") {
      if (zTo()) items.push([null, "12 måneder til " + new Date(LAG.zone.to + "-15").toLocaleDateString(LOC, { month: "short", year: "numeric" })]);
      items.push([C.accent, "Laget mer enn brukt"], [C.svc, "Brukt mer enn laget"]);
    } else items.push([C[k], ov(k)[1] + (S.mon !== "" && (k === "gear" || k === "spawn") ? ", " + M[S.mon] : "")]);
  const [lx, ly, rh, lh] = legendAt(items.length, small, cam && !panels.length);
  g.globalAlpha = 0.92;
  g.fillStyle = C.panel;
  g.beginPath();
  g.roundRect(lx, ly - 6, small ? 150 : 206, lh + 8, 8);
  g.fill();
  g.globalAlpha = 1;
  items.forEach(([c, w], i) => {
    if (c) {
      g.fillStyle = c;
      g.fillRect(lx + 10, ly + 2 + i * rh, 20, rh - 5);
    }
    write(w, lx + (c ? 38 : 10), ly + rh - 5 + i * rh, { b: !c, z: rh < 18 ? 12 : 13, w: (small ? 108 : 162) + (c ? 0 : 28), halo: C.panel });
  });
  if (cam && !panels.length) {
    const km = [1, 2, 5, 10, 20, 50, 100, 200, 500].filter((n) => n * 1000 * cam.k < (small ? 80 : 130)).pop() || 1,
      w = km * 1000 * cam.k,
      y = ly + items.length * rh + 12;
    g.strokeStyle = C.ink;
    g.lineWidth = 1.5;
    g.beginPath();
    g.moveTo(lx + 10, y - 4);
    g.lineTo(lx + 10, y);
    g.lineTo(lx + 10 + w, y);
    g.lineTo(lx + 10 + w, y - 4);
    g.stroke();
    write(km + " km", lx + 16 + w, y + 3, { z: 12, soft: 1, halo: C.panel });
  }
  const code = gs() && (gs().level === "b" ? gs().code.slice(0, 4) : gs().code),
    inZ = code && hz ? inChosen(code) : 0;
  let txt = "";
  if (hz && !code)
    txt = "Prikkene er skoler, sykehjem og andre viktige bygg i en faresone. Velg en kommune for å se sonene. " + lagRead("flood");
  else if (hz && code && !panels.length)
    txt = MAP.files.has(code)
      ? (inZ
          ? nf(inZ) + (inZ === 1 ? " viktig bygg i kommunen ligger" : " viktige bygg i kommunen ligger") + " i en sone for " + chosenHaz() + "."
          : "Ingen av byggene vi kjenner i kommunen, ligger i en kartlagt sone for " + chosenHaz() + ".") +
        " Der ingen har kartlagt, er det tomt. Det betyr ikke trygt. " +
        dayRead(fare[code]?.read || MAP.read)
      : "Vi har ikke sonene for denne kommunen nå. Her vises bare byggene og strekningene.";
  else if (lev === "o")
    txt =
      S.glyph === "sirkler"
        ? "Størrelsen er " + GEO().measure().name.toLowerCase() + ". Strekene er rørledninger, firkantene er anlegg på land."
        : "Strekene er rørledninger, firkantene er anlegg på land.";
  else if (!colour && lev === "k" && cam && cam.k * 1000 < 1.45)
    txt =
      "Hver figur er et fylke" +
      (S.glyph === "kake" ? (byUse() ? "" : ", med andelen 80 år og eldre i midten") : TOTAL.has(m.id) ? "" : ", i snitt etter folketall") +
      ". Zoom inn for å se kommunene.";
  // drawn again only when it says something new, or a press on a button in it would be lost
  const spots = inZ && MAP.files.has(code) ? code + !!fare[code] : "";
  if (nt.dataset.k !== txt + spots) {
    nt.dataset.k = txt + spots;
    nt.replaceChildren(txt, ...(spots ? zoneSpots(code).map((b) => el("div", {}, b)) : []));
  }
  nt.hidden = !txt;
}
/* What the size of a sign stands for, layer by layer. A layer that is not here has no figure to say. */
const VSAY = { skole: " elever", bhg: " barn", tilf: " plasser", farm: " tonn", hydro: " MW", wind: " MW" },
  vSay = (o) => nf(o.v, VSAY[o.k] === " MW" ? 1 : 0) + VSAY[o.k];
function onMap(x, y) {
  if (!MAP) return null;
  const G0 = [...GL].reverse().find((q) => Math.hypot(q.x - x, q.y - y) < q.r);
  if (G0) {
    const o = G0.u.o;
    return o.rows
      ? { id: "f" + o.name, ghost: 1, fy: o, name: o.name + ": " + KS.fmt(G0.u.at(KS.yr(S.t))) + ". Trykk for å zoome inn." }
      : o;
  }
  const at = (c, L) => {
      const mx = (x - c.x) / c.k,
        my = (c.y - y) / c.k;
      return (
        L.find((r) => {
          const s = MAP.s[r.id];
          if (!s || mx < s.b[0] || mx > s.b[2] || my < s.b[1] || my > s.b[3]) return false;
          g.setTransform(1, 0, 0, 1, 0, 0);
          return g.isPointInPath(s.p, mx, my, "evenodd");
        }) || null
      );
    },
    tell = (r) => r && { ...{}, row: r };
  if (panels.length) {
    const p = panels.find((p) => x >= p.rect[0] && x < p.rect[0] + p.rect[2] && y >= p.rect[1] && y < p.rect[1] + p.rect[3]);
    return p ? at(p.cam, p.L) : null;
  }
  if (!cam) return null;
  if (S.haz && gs()) {
    const F = fare[gs().level === "b" ? sel.code.slice(0, 4) : gs().code],
      off = (p) => Math.hypot(cam.x + cam.k * p.x - x, cam.y - cam.k * p.y - y),
      // where signs lie close, the one in a zone is on top, and then the nearest
      q = F && F.places.filter((p) => off(p) < 8).sort((a, b) => !!inZone(b).length - !!inZone(a).length || off(a) - off(b))[0];
    if (q) {
      const z = inZone(q);
      return { id: "p", ghost: 1, name: q.name + (z.length ? ". Ligger i sone for " + z.join(" og ") : "") };
    }
  }
  if (S.over.size) {
    const o = lagHit(cam, x, y);
    if (o)
      return {
        id: "lag",
        ghost: 1,
        lag: o,
        name:
          o.n != null
            ? nf(MON() == null ? o.n : o.mon[MON()]) + " meldinger om redskap" + (MON() == null ? "" : " i " + M[MON()])
            : o.name +
              (o.net != null
                ? ", " + (o.net > 0 ? "laget mer enn brukt: " : "brukt mer enn laget: ") + nf(Math.abs(o.net), 1) + " TWh i året"
                : o.v && VSAY[o.k]
                  ? ", " + vSay(o)
                  : ""),
      };
    if (S.oil && MAP.oil) {
      const q =
        OS.rows
          .filter((r) => r.left > 0 && MAP.s[r.id])
          .find(
            (r) => Math.hypot(cam.x + cam.k * MAP.s[r.id].at[0] - x, cam.y - cam.k * MAP.s[r.id].at[1] - y) < oilR(r, cam.k * 1000) + 2,
          ) || at(cam, OS.rows);
      if (q) return { id: "lag", ghost: 1, lag: { oil: q }, name: q.name + ". " + q.hct + ", " + nf(q.left, 1) + " mill. Sm³ igjen" };
    }
  }
  return at(cam, gb());
}
const zoom = (f, x = W / 2, y = H / 2) => {
  if (!cam || !far()) return;
  const c = goal || cam,
    k = clamp(c.k * f, 2e-4, 0.5),
    q = k / c.k;
  goal = { k, x: x - (x - c.x) * q, y: y - (y - c.y) * q };
  if (calm) cam = { ...goal };
  wake();
};
