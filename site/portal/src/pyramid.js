// ---- the pyramid in Utforsk (issue #497) ---------------------------------------------------------------------------------
// Every law and central regulation of the build on a pyramid that can be turned: laws at the top, then regulations, then
// guidance, then services and forms, with one side per ministry. Read from /v1/pyramid (data/pyramid.json in a static
// folder) the first time a reader opens it. Drawn on a canvas by this file alone, with no library. The panel beside it
// holds the same items as lists, and is the way in for the keyboard and a screen reader. Nothing is scored or ranked.
// It lives inside #xp (explore.js), at #utforsk; its ids begin with "xp-p".
const pyramidView = (() => {
  const LAYERS = [{ many: "Lover", column: "Lover", colour: "--law" }, { many: "Forskrifter", column: "Forskr.", colour: "--reg" }, { many: "Veiledning", column: "Veil.", colour: "--ok" }, { many: "Tjenester og skjemaer", column: "Tj. og skj.", colour: "--svc" }];
  const LAYER_OF = { law: 0, forskrift: 1, guidance: 2, service: 3, form: 3 };
  const KIND = { law: "Lov", forskrift: "Forskrift", guidance: "Veiledning", service: "Tjeneste", form: "Skjema" };
  // The order round the pyramid is this view's own: ministries whose work meets often stand beside each other. One that is not here comes last.
  const ORDER = ["Helse", "Barne", "Kunnskap", "Kultur", "Arbeids", "Kommunal", "Digital", "Statsminister", "Stortinget", "Utenriks", "Forsvar", "Justis", "Finans", "Nærings", "Landbruk", "Klima", "Energi", "Samferdsel"];
  // A side takes its ministry's share of the state budget of the way round. One narrower than this could not be seen or pressed, so it gets this much.
  const LEAST = 6 / 360, FOLD = Math.PI / 9;
  const BANDS = [[0.07, 0.36], [0.4, 0.76], [0.8, 0.88], [0.92, 1.1]], TOP = "law:1814-05-17-0", TURN = Math.PI * 2, SIDE = 0.42, ABOVE = Math.PI / 2;
  const $ = id => document.getElementById("xp-" + id), count = n => n.toLocaleString("nb-NO"), cut = (s, n) => s.length > n ? s.slice(0, n - 1) + "…" : s;
  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  let box = null, ready = null, body = null, nodes = [], sides = [], folds = [], up = [], down = [], top = -1, named = [];
  let cam = { turn: 0, tilt: SIDE, zoom: 1 }, goal = null, frame = 0, chosen = -1, side = -1, crossing = false, group = -1, bubbles = true;
  let view = -1, theme = -1;  // the perspective that is on, and the theme of it that is meant
  let hidden = new Set(), money = false;  // what the reader has taken out of the picture, and whether the spending is in it
  let W = 0, H = 0, colour = {}, drawn = [], facing = new Set(), names = [];

  // ---- the data, and each point's place on the pyramid ---------------------------------------------------------------------
  const shortName = m => m.replace("departementet", "").replace(/(omsorg|beredskap|distrikt|Kunnskap|Forsvar|Samferdsel|inkludering|likestilling|forvaltning)s$/, "$1");
  const shares = (a, b) => a.m.some(m => b.m.includes(m));
  function read(answer) {
    body = answer;
    const { ministries, nodes: found, links } = answer.data;
    nodes = found.map((n, i) => ({ ...n, i, layer: LAYER_OF[n.t], side: n.m.length ? n.m[0] : ministries.length }));
    up = nodes.map(() => []); down = nodes.map(() => []);
    for (const [a, b] of links) { up[a].push(b); down[b].push(a); }
    for (const list of up) list.sort((a, b) => nodes[a].layer - nodes[b].layer || a - b);
    for (const list of down) list.sort((a, b) => down[b].length - down[a].length || a - b);
    // A regulation whose every law belongs to ministries that are not its own.
    for (const n of nodes) { const laws = n.layer === 1 ? up[n.i].filter(j => nodes[j].layer === 0) : []; n.onLaw = laws.length > 0; n.crosses = n.onLaw && !laws.some(j => shares(n, nodes[j])); }
    top = nodes.findIndex(n => n.id === TOP);
    const all = [...ministries, ...(nodes.some(n => !n.m.length) ? ["Uten departement i kilden"] : [])];
    sides = all.map((name, i) => ({ i, whole: name, name: shortName(name), n: LAYERS.map((_, layer) => nodes.filter(n => n.side === i && n.layer === layer).length) }));
    place();
    pyramidGroups.read(answer.data.groups || null, nodes); pyramidMoney.read(answer.data.budget || null); pyramidPerspectives.read(answer.data.perspectives || null, nodes);
  }
  // A wide side is folded into flat parts. One flat side over a third of the way round would cut so far in that it looked much smaller than its share.
  const foldAt = (s, angle) => folds[s.first + Math.max(0, Math.min(s.many - 1, Math.floor((angle - s.from) / (s.to - s.from) * s.many)))];
  function set(n, f, r, angle) {  // a part is flat, so a point's distance from the middle grows towards the edges of its part
    const d = r * Math.cos(f.half) / Math.cos(angle - f.mid);
    n.fold = f.at; n.angle = angle; n.x = d * Math.sin(angle); n.z = d * Math.cos(angle); n.y = 0.78 - 1.3 * r;
  }
  const corner = (f, r, angle) => { const p = {}; set(p, f, r, angle); return p; };
  // The part of the way round each side takes: its share of the budget, and the least for those below it. Without a budget in the build, by how much stands on it.
  function shareOut() {
    const paid = body.data.budget, amount = s => (paid && paid.amounts[s.i]) || 0, all = sides.reduce((sum, s) => sum + amount(s), 0);
    for (const s of sides) { s.amount = paid ? paid.amounts[s.i] ?? null : null; s.share = s.amount === null ? null : s.amount / all; s.widened = false; }
    if (!paid) { const size = s => Math.sqrt(s.n.reduce((a, b) => a + b)) + 6, whole = sides.reduce((sum, s) => sum + size(s), 0); for (const s of sides) s.part = size(s) / whole; return; }
    for (let more = true; more;) {
      const wide = sides.filter(s => !s.widened), rest = 1 - (sides.length - wide.length) * LEAST, pool = wide.reduce((sum, s) => sum + amount(s), 0);
      for (const s of sides) s.part = s.widened ? LEAST : amount(s) / pool * rest;
      const thin = wide.filter(s => s.part < LEAST); more = thin.length > 0; for (const s of thin) s.widened = true;
    }
  }
  function place() {
    const rank = s => { const at = ORDER.findIndex(o => s.whole.startsWith(o)); return at < 0 ? ORDER.length : at; };
    shareOut();
    let angle = 0; folds = [];
    for (const s of [...sides].sort((a, b) => rank(a) - rank(b) || a.i - b.i)) {
      s.from = angle; angle += s.part * TURN; s.to = angle; s.mid = (s.from + s.to) / 2; s.half = (s.to - s.from) / 2; s.first = folds.length; s.many = Math.ceil((s.to - s.from) / FOLD - 1e-9);
      for (let k = 0, step = (s.to - s.from) / s.many; k < s.many; k++) folds.push({ at: folds.length, s, from: s.from + k * step, to: s.from + (k + 1) * step, mid: s.from + (k + 0.5) * step, half: step / 2 });
    }
    named = [];
    for (const s of sides) for (let layer = 0; layer < LAYERS.length; layer++) {
      const list = nodes.filter(n => n.side === s.i && n.layer === layer && n.i !== top), [inner, outer] = BANDS[layer], span = s.half * 1.8;
      if (!list.length) continue;
      const rows = Math.max(1, Math.round((outer - inner) / Math.sqrt((outer ** 2 - inner ** 2) / 2 * span / list.length)));
      const put = (n, row, part) => { const angle = s.from + s.half * 0.1 + part * span; set(n, foldAt(s, angle), inner + (outer - inner) * (row + 0.5) / rows, angle); };
      if (layer === 0) {  // the laws with most under them stand highest
        list.sort((a, b) => down[b.i].length - down[a.i].length || a.i - b.i);
        list.slice(0, 9).forEach((n, k) => { n.rank = k; named.push(n); });
        const room = [...Array(rows)].map((_, j) => inner + (outer - inner) * (j + 0.5) / rows), whole = room.reduce((a, b) => a + b);
        let used = 0, k = 0;
        room.forEach((r, j) => { used += r; const end = j === rows - 1 ? list.length : Math.round(list.length * used / whole), many = end - k; for (let q = 0; k < end; k++, q++) put(list[k], j, (q + 0.5) / many); });
      } else {  // the rest stand below what they rest on, as far as there is room
        for (const n of list) { const over = up[n.i].map(j => nodes[j]).filter(o => o.side === s.i && o.angle !== undefined).map(o => o.angle); n.near = over.length ? over.reduce((a, b) => a + b) / over.length : s.mid; }
        list.sort((a, b) => a.near - b.near || a.i - b.i);
        const columns = Math.ceil(list.length / rows);
        list.forEach((n, k) => put(n, k % rows, (Math.floor(k / rows) + 0.5) / columns));
      }
    }
    named.sort((a, b) => a.rank - b.rank);
    if (top >= 0) Object.assign(nodes[top], { x: 0, z: 0, y: 0.78, angle: sides[nodes[top].side].mid });
  }

  // ---- the picture ---------------------------------------------------------------------------------------------------------
  function colours() {  // a canvas takes no token, so the page's day or night is read out as colours
    const probe = el("i"); box.append(probe);
    for (const [key, token] of [...LAYERS.map((l, i) => [i, l.colour]), ["ink", "--ink"], ["soft", "--soft"], ["line", "--line"], ["ground", "--bg2"], ["face", "--solid"], ["lit", "--tint"], ["accent", "--accent"], ["cross", "--chg"], ["duty", "--duty"], ["gives", "--gives"]]) {
      probe.style.color = `var(${token})`; colour[key] = getComputedStyle(probe).color;
    }
    probe.remove();
  }
  function lens() {
    const ct = Math.cos(cam.tilt), st = Math.sin(cam.tilt), ca = Math.cos(cam.turn), sa = Math.sin(cam.turn);
    const over = $("players").offsetHeight, room = H - $("ptools").offsetHeight - 22 - over, rimmed = money ? 1 : 0, unit = Math.min(W / 2.75, room / (2.5 + 0.35 * rimmed)) * cam.zoom * (view < 0 ? 1 : W < 600 ? 0.62 : 0.88);  // the rim needs its own room above the buttons
    return p => {
      const x = p.x * ca - p.z * sa, z = p.x * sa + p.z * ca, near = 4 / (4 - (p.y * st + z * ct)) * unit;
      return [W / 2 + x * near, over + room * (0.5 - 0.035 * rimmed) + 4 + (z * st - p.y * ct - 0.17 * ct * ct) * near];
    };
  }
  const shown = j => j === chosen || !hidden.has(nodes[j].layer);
  const turned = q => q.reduce((sum, a, i) => { const b = q[(i + 1) % q.length]; return sum + a[0] * b[1] - b[0] * a[1]; }, 0) < 0;
  const radius = n => Math.min(6.5, 1.1 + Math.sqrt(down[n.i].length) * 0.38 + (n.layer === 0 ? 0.9 : 0)) * Math.min(2.2, Math.sqrt(cam.zoom)) * (W < 500 ? 0.62 : 1);
  function draw() {
    const canvas = $("pcanvas"), g = canvas.getContext("2d"), dots = Math.min(2, devicePixelRatio || 1);
    if (!W || !H) return;
    if (canvas.width !== Math.round(W * dots) || canvas.height !== Math.round(H * dots)) { canvas.width = Math.round(W * dots); canvas.height = Math.round(H * dots); }
    g.setTransform(dots, 0, 0, dots, 0, 0); g.clearRect(0, 0, W, H);
    const see = lens();
    const related = group >= 0 ? pyramidGroups.nodesOf(group) : view >= 0 && chosen < 0 ? pyramidPerspectives.nodesOf(view, theme) : chosen < 0 ? null : new Set([chosen, ...up[chosen], ...down[chosen]]);
    const quad = (f, a, b) => [corner(f, a, f.from), corner(f, b, f.from), corner(f, b, f.to), corner(f, a, f.to)].map(see);
    facing = new Set(folds.filter(f => turned(quad(f, ...BANDS[1]))).map(f => f.at));
    const faces = [];  // the parts of one side that turn the same way, as one face
    for (const f of folds) { const last = faces.at(-1), front = facing.has(f.at); if (last && last.s === f.s && last.front === front) last.parts.push(f); else faces.push({ s: f.s, front, parts: [f] }); }
    for (const f of faces) f.q = BANDS.map(([a, b]) => { const line = r => [corner(f.parts[0], r, f.parts[0].from), ...f.parts.map(p => corner(p, r, p.to))].map(see); return [...line(b), ...line(a).reverse()]; });
    drawn = nodes.map(see);
    const isFront = n => n.i === top || facing.has(n.fold), dim = n => side >= 0 && n.side !== side && n.i !== top;
    const seen = p => p[0] > -9 && p[0] < W + 9 && p[1] > -9 && p[1] < H + 9;
    for (const front of [false, true]) {  // what is behind first, faint
      for (const f of faces) if (f.front === front) for (const q of f.q) {
        g.beginPath(); q.forEach((p, i) => i ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1])); g.closePath();
        g.globalAlpha = front ? (side < 0 || side === f.s.i ? 0.88 : 0.6) : 0.35; g.fillStyle = side === f.s.i ? colour.lit : colour.face; g.fill();
        g.globalAlpha = front ? 1 : 0.4; g.strokeStyle = colour.line; g.lineWidth = 1; g.stroke();
      }
      if (money && front) for (const f of faces) if (f.front) { const r = pyramidMoney.rim(f.s.i, f.s.amount), line = d => [corner(f.parts[0], d, f.parts[0].from), ...f.parts.map(p => corner(p, d, p.to))].map(see); if (r) { g.globalAlpha = side < 0 || side === f.s.i ? 1 : 0.35; pyramidMoney.drawRim(g, [...line(1.13 + r.deep), ...line(1.13).reverse()], r.less, colour); } }
      for (let layer = LAYERS.length - 1; layer >= 0; layer--) for (const red of [false, true]) for (const faded of [false, true]) {
        g.fillStyle = red ? colour.cross : colour[layer]; g.beginPath();
        for (const n of nodes) {
          if (n.layer !== layer || !shown(n.i) || isFront(n) !== front || (crossing && n.crosses) !== red || dim(n) !== faded || (related && related.has(n.i))) continue;
          const p = drawn[n.i], r = radius(n) + (red ? 0.8 : 0);
          if (!seen(p)) continue;
          if (r < 1.6) g.rect(p[0] - r, p[1] - r, 2 * r, 2 * r); else { g.moveTo(p[0] + r, p[1]); g.arc(p[0], p[1], r, 0, TURN); }
        }
        g.globalAlpha = (front ? 0.95 : 0.13) * (faded ? 0.17 : 1) * (related ? 0.28 : crossing && !red ? 0.3 : money && side < 0 ? 0.4 : 1); g.fill();
      }
    }
    g.globalAlpha = 1; names = [];
    // The list of the layers lies over the canvas. A name under it could not be read, so its place is taken from the start.
    const layers = $("players"), key = [layers.offsetLeft, layers.offsetTop, layers.offsetLeft + layers.offsetWidth, layers.offsetTop + layers.offsetHeight], taken = [key], floor = $("ptools").offsetTop;
    const around = view >= 0 ? drawThemes(g, faces, key, floor, isFront) : drawGroups(g, faces, key, floor); taken.push(...around.map(b => b.box));
    function label(text, x, y, o = {}) {  // o: size, bold, middle (it stands under a side, and is moved in from the edge), colour, always
      const size = o.size || 13; g.font = (o.bold ? "600 " : "") + size + "px Inter, system-ui, sans-serif";
      const more = o.under ? size - 1 : 0, w = Math.max(g.measureText(text).width, o.under ? g.measureText(o.under).width : 0), at = o.middle ? x - w / 2 : x, b = [at - 3, y - size, at + w + 3, y + 5 + (more && more + 3)];
      if (o.always || o.middle) { const shift = b[0] < 2 ? 2 - b[0] : b[2] > W - 2 ? W - 2 - b[2] : 0; b[0] += shift; b[2] += shift; }
      if (o.always) {
        if (b[0] < key[2] && b[2] > key[0] && b[1] < key[3] && b[3] > key[1]) { const by = key[3] + 2 - b[1]; y += by; b[1] += by; b[3] += by; }
      }
      else if (b[0] < 2 || b[2] > W - 2 || b[1] < 2 || b[3] > floor - 2 || taken.some(t => b[0] < t[2] && b[2] > t[0] && b[1] < t[3] && b[3] > t[1])) return null;
      taken.push(b); g.globalAlpha = 0.86; g.fillStyle = colour.ground; g.fillRect(b[0], b[1], b[2] - b[0], b[3] - b[1]);
      g.globalAlpha = 1; g.fillStyle = o.colour || colour.ink; const put = (words, line) => g.fillText(words, o.under ? (b[0] + b[2] - g.measureText(words).width) / 2 : b[0] + 3, line); put(text, y); if (o.under) { g.font = more + "px Inter, system-ui, sans-serif"; put(o.under, y + more + 3); } return b;
    }
    if (group >= 0) litByGroup(g, related, around, isFront);
    if (view >= 0 && chosen < 0) for (const j of related) if (shown(j)) { g.globalAlpha = isFront(nodes[j]) ? 1 : 0.35; g.fillStyle = colour.accent; g.beginPath(); g.arc(drawn[j][0], drawn[j][1], Math.max(3.4, radius(nodes[j])), 0, TURN); g.fill(); g.strokeStyle = colour.ground; g.lineWidth = 1.2; g.stroke(); }
    g.globalAlpha = 1;
    if (chosen >= 0) {
      const from = drawn[chosen];
      for (const j of [...up[chosen], ...down[chosen]].filter(shown)) {
        const cross = !shares(nodes[j], nodes[chosen]);
        g.strokeStyle = cross ? colour.cross : colour[Math.max(nodes[j].layer, nodes[chosen].layer)]; g.lineWidth = cross ? 1.4 : 1; g.setLineDash(cross ? [5, 3] : []);
        g.globalAlpha = (down[chosen].length > 150 ? 0.3 : 0.65) * (isFront(nodes[j]) ? 1 : 0.25);
        g.beginPath(); g.moveTo(from[0], from[1]); g.lineTo(drawn[j][0], drawn[j][1]); g.stroke();
      }
      g.setLineDash([]);
      for (const j of [...related].filter(shown).reverse()) { g.globalAlpha = isFront(nodes[j]) || j === chosen ? 1 : 0.25; g.fillStyle = colour[nodes[j].layer]; g.beginPath(); g.arc(drawn[j][0], drawn[j][1], Math.max(2.6, radius(nodes[j])) + (j === chosen ? 3 : 0), 0, TURN); g.fill();
        if (j === chosen) { g.strokeStyle = colour.ink; g.lineWidth = 2.5; g.stroke(); } }
      label(cut(nodes[chosen].name, 44) + (nodes[chosen].unreviewed ? " · ikke validert" : ""), from[0] + 12, from[1] - 10, { bold: true, size: 15, always: true });
    }
    const feet = faces.filter(f => f.front).map(f => { const part = f.parts[f.parts.length >> 1], middle = (f.parts[0].from + f.parts.at(-1).to) / 2; return [f, see(corner(part, 1.14 + (money ? (pyramidMoney.rim(f.s.i, f.s.amount) || { deep: 0 }).deep : 0), middle))]; }).sort((a, b) => (b[0].s.i === side) - (a[0].s.i === side) || a[0].s.widened - b[0].s.widened || b[1][1] - a[1][1]);  // the chosen side gets its name first, then the nearest, and the narrowest sides last
    for (const [f, p] of view >= 0 && chosen < 0 ? [] : feet) {   // the themes need the room, and a law that is chosen under one has the names back
      const low = f.q[3], end = low[f.parts.length], size = W < 500 ? 12 : 14;
      if (side !== f.s.i && Math.hypot(low[0][0] - end[0], low[0][1] - end[1]) < (f.s.widened ? 9 : 26)) continue;
      let b = null;  // narrow sides stand close, so a name with no room goes a line or two down, or up
      for (const line of [0, 1, 2, -1, -2]) if (!b) b = label(f.s.name, p[0], p[1] + 4 + line * (size + 7), { middle: true, bold: side === f.s.i, size, colour: side === f.s.i ? colour.accent : colour.ink, under: money ? pyramidMoney.under(f.s.i, f.s.amount, W < 500) : null });
      if (b) names.push([b, f.s.i]);
    }
    if (group >= 0) { for (const n of [...related].map(j => nodes[j]).filter(n => n.layer === 0 && shown(n.i) && isFront(n)).sort(byUse).slice(0, 7)) label(cut(n.name, 28), drawn[n.i][0] + 8, drawn[n.i][1] + 4, { size: 12 }); return; }
    if (view >= 0 && chosen < 0) { if (theme >= 0) for (const n of [...related].map(j => nodes[j]).filter(n => shown(n.i) && isFront(n)).sort(byUse)) label(cut(n.name, 28), drawn[n.i][0] + 8, drawn[n.i][1] + 4, { size: 12 }); return; }
    if (chosen >= 0) { for (const j of up[chosen].filter(shown).slice(0, 8)) label(cut(nodes[j].name, 30), drawn[j][0] + 8, drawn[j][1] + 4); return; }
    if (top >= 0 && shown(top)) label("Grunnloven", drawn[top][0] + 10, drawn[top][1] + 2, { bold: true });
    if (!hidden.has(0) && !(money && side < 0)) for (const n of named) if (isFront(n) && !dim(n) && (cam.zoom >= 1.5 || side >= 0 || n.rank <= 5)) label(cut(n.name, 28), drawn[n.i][0] + radius(n) + 4, drawn[n.i][1] + 4, { size: 12 });
  }
  // The bubbles stand in the free room beside the pyramid, so they are there only while it is whole and seen from the side.
  function drawGroups(g, faces, key, floor) {
    if (!bubbles || !pyramidGroups.there || cam.zoom > 1.1 || cam.tilt > 0.75) return [];
    const small = W < 600, outline = faces.flatMap(f => f.q.map(q => [...q, q[0]])), from = small ? key[3] + 4 : key[3] + 10, to = small ? floor - 34 : from + (floor - from) * 0.74;
    const lit = group >= 0 ? new Set([group]) : chosen >= 0 ? new Set(pyramidGroups.tiesOf(chosen).map(t => t.g)) : null;
    const boxes = pyramidGroups.draw(g, pyramidGroups.layout({ W, small, outline, from, to }), { W, small, colour, lit: lit && lit.size ? lit : chosen >= 0 ? new Set() : null, chosen: group });
    if (chosen >= 0) for (const t of pyramidGroups.tiesOf(chosen)) { const b = boxes.find(o => o.i === t.g); if (b) line(g, b, chosen, t.role, 0.8); }
    return boxes;
  }
  // The themes of the perspective that is on, in the same free room. They stay when the pyramid is turned, and go when it is seen from above or close up.
  function drawThemes(g, faces, key, floor, front) {
    if (cam.zoom > 1.1 || cam.tilt > 0.75 || chosen >= 0) return [];
    const small = W < 600, outline = faces.flatMap(f => f.q.map(q => [...q, q[0]]));
    return pyramidPerspectives.draw(g, pyramidPerspectives.layout({ W, small, outline, from: key[3] + 6, to: Math.min(floor - 4, Math.max(...outline.flat().map(p => p[1])) + (small ? 26 : 10)), view }), { W, small, colour, theme, drawn, front });
  }
  function line(g, bubble, j, role, strength) { g.globalAlpha = strength; g.strokeStyle = role ? colour.gives : colour.duty; g.lineWidth = 1; g.setLineDash(role ? [4, 3] : []); g.beginPath(); g.moveTo(bubble.x, bubble.y); g.lineTo(drawn[j][0], drawn[j][1]); g.stroke(); g.setLineDash([]); g.globalAlpha = 1; }
  function litByGroup(g, related, around, isFront) {
    const roles = pyramidGroups.rolesOf(group), bubble = around.find(b => b.i === group);
    if (bubble) for (const j of related) if (shown(j) && isFront(nodes[j])) line(g, bubble, j, roles.get(j), 0.28);
    for (const j of related) if (shown(j)) { g.globalAlpha = isFront(nodes[j]) ? 1 : 0.25; g.fillStyle = roles.get(j) ? colour.gives : colour.duty; g.beginPath(); g.arc(drawn[j][0], drawn[j][1], Math.max(3, radius(nodes[j])), 0, TURN); g.fill(); }
    g.globalAlpha = 1;
  }
  // The button over the picture is there while a point is chosen: on a phone the panel with the same button lies below the screen.
  const ask = () => { $("pmore").hidden = chosen < 0; frame = frame || requestAnimationFrame(tick); };
  function tick() {
    frame = 0;
    if (goal) { let left = false; for (const key in goal) { const d = goal[key] - cam[key]; if (Math.abs(d) > 0.002 && !still()) { cam[key] += d * 0.14; left = true; } else cam[key] = goal[key]; } if (!left) goal = null; }
    draw(); if (goal) ask();
  }
  function move(to) { if (to.turn !== undefined) to.turn = cam.turn + Math.atan2(Math.sin(to.turn - cam.turn), Math.cos(to.turn - cam.turn)); goal = { ...goal, ...to }; pressed(); ask(); }
  function pressed() { const above = (goal && goal.tilt !== undefined ? goal.tilt : cam.tilt) > 1.2; $("pside").setAttribute("aria-pressed", String(!above)); $("pabove").setAttribute("aria-pressed", String(above)); 
    for (const b of $("players").querySelectorAll("button")) b.setAttribute("aria-pressed", String(b.dataset.pl ? !hidden.has(+b.dataset.pl) : { pcross: crossing, pgroups: bubbles && view < 0, pmoney: money }[b.id.slice(3)] ?? view === +b.dataset.pv));
    $("pkey").replaceChildren(...(bubbles && view < 0 ? pyramidGroups.legend() : []), ...pyramidMoney.legend(money));
  }
  const zoom = by => { cam.zoom = Math.max(0.7, Math.min(9, cam.zoom * by)); if (goal) delete goal.zoom; ask(); };
  const turn = by => move({ turn: (goal && goal.turn !== undefined ? goal.turn : cam.turn) + by });
  const tilt = to => move({ tilt: Math.max(0, Math.min(ABOVE, to)) });

  // ---- the panel beside it: the same items as lists -------------------------------------------------------------------------
  const waits = n => n.in_force_state ? inForceWords(n.in_force_state, n.in_force_next, n.t, n.in_force_decree) : null;
  const ministriesOf = n => n.m.map(m => sides[m].name).join(", ");
  // Kudos often knows only the year, and gives it as 1 January.
  const publishedOn = n => n.listed_in === "Kudos" && n.published.endsWith("-01-01") ? n.published.slice(0, 4) : day(n.published);
  const about = n => [n.t === "guidance" ? (n.kind ? n.kind[0].toUpperCase() + n.kind.slice(1) : KIND.guidance) + " · " + n.issuer + (n.published ? " · " + n.published.slice(0, 4) : "") : KIND[n.t] + (n.t === "form" && n.owner_name ? " · " + n.owner_name : ""),
    n.layer < 2 && n.m.length ? " · " + ministriesOf(n) : "", n.tied_by_ai ? " · koblet av KI" : n.tied_by_program ? " · koblet av et program" : "", n.t === "service" && n.unreviewed ? " · skrevet av KI" : ""].join("");
  const marks = n => [n.unreviewed ? [" ", el("span", { class: "badge" }, "Ikke validert")] : null, waits(n) ? [" ", el("span", { class: "badge" }, waits(n))] : null];
  function item(j, from) {
    const n = nodes[j], cross = from !== undefined && !shares(n, nodes[from]);
    return el("li", {}, el("button", { type: "button", "data-pn": j }, n.name, marks(n), el("small", {}, about(n), cross ? el("span", { class: "pcross" }, " · annet departement" + (n.layer > 1 && n.m.length ? " (" + ministriesOf(n) + ")" : "")) : null)));
  }
  function list(all, from, most = 8) {
    const ul = el("ul", { class: "plist" }, all.slice(0, most).map(j => item(j, from)));
    if (all.length <= most) return ul;
    const more = el("button", { type: "button", class: "btn" }, "Vis alle " + count(all.length));
    more.addEventListener("click", () => { ul.append(...all.slice(most).map(j => item(j, from))); more.remove(); const next = ul.children[most].querySelector("button"); next.focus(); });
    return [ul, more];
  }
  function show(...parts) { $("ppanel").replaceChildren(...parts.flat(9).filter(Boolean)); $("ppanel").scrollTop = 0; }
  const back = () => el("button", { type: "button", class: "btn", id: "xp-pback" }, "← Hele pyramiden");
  const PAGE_OF = n => n.t === "service" ? ["service-type/", "tjenestetypen"] : n.t === "form" ? ["form/", "skjemaet"] : ["document/", "dokumentet"];
  function sourceOf(n) {
    const page = PAGE_OF(n);
    const at = n.layer < 2 ? atLovdata({ kind: n.t, eli: n.eli }) : null;
    return el("div", { class: "xsrc" }, n.t === "guidance" ? outside(n.url, n.listed_in === "Kudos" ? "Åpne dokumentet i Kudos (DFØ)" : n.listed_in ? "Åpne dokumentet på " + n.listed_in : "Åpne dokumentet hos utgiveren") : [at ? at.children[0] : null, el("a", { href: "#" + page[0] + enc(n.id) }, "Åpne " + page[1] + " i portalen")]);
  }
  // The sections a service rests on, each with its role. The pyramid draws whole documents only, so they stand here.
  function sectionsOf(n) {
    const on = exploreView.basisOf(n.id);
    return on === null ? el("p", { class: "xnote" }, "Vi fikk ikke hentet paragrafene tjenesten bygger på. De står på siden til tjenestetypen.")
      : on.length ? [el("h2", {}, `Bygger på paragrafene (${on.length})`), el("ul", { class: "psections" }, on.map(s => el("li", {}, el("a", { href: "#section/" + enc(s.id) }, s.name), s.role ? el("span", { class: "kind" }, " · " + s.role) : null)))] : null;
  }
  const placedText = n => n.placed_by === "issuer" ? "Plassert hos " + ministriesOf(n) + " fordi det er departementet som har utgitt dokumentet."
    : n.placed_by === "stortinget" ? "Plassert hos Stortinget fordi Stortinget velger Sivilombudet."
    : n.placed_by === "budget" ? "Plassert hos " + ministriesOf(n) + " fordi utgiveren står der i statsbudsjettet for 2026. Det har vi slått opp."
    : "Plassert hos " + ministriesOf(n) + " fordi det er departementet for det meste av det den viser til. Det har vi regnet ut.";
  // The window over the chosen point (issue #711): what it is, what AI has found, what it hangs together with, and the sources.
  // The services under a law are AI's drafts, so they stand in the part for AI and not among the ties.
  function details(i) {
    const n = nodes[i], above = up[i].map(j => nodes[j]), under = down[i].map(j => nodes[j]), see = o => el("li", {}, exploreView.seeIn(o.id, o.name), marks(o), " ", el("span", { class: "kind" }, about(o)));
    const some = (heading, rows) => rows.length ? [el("h3", {}, `${heading} (${count(rows.length)})`), el("ul", {}, rows.slice(0, 5).map(see)), rows.length > 5 ? el("p", { class: "xnote" }, `Viser 5 av ${count(rows.length)}. Du ser alle i listen når du lukker vinduet.`) : null] : null;
    const together = [some(n.layer === 1 ? "Gitt med hjemmel i" : "Viser til", above), LAYERS.slice(0, 3).map((l, layer) => some(l.many + " under", under.filter(o => o.layer === layer))), some("Skjemaer under", under.filter(o => o.t === "form"))].flat(9).filter(Boolean);
    exploreView.window(n.name, [el("p", { class: "kind" }, about(n), marks(n)),
      n.layer < 2 && n.changed ? el("p", {}, "Siste endring gjelder fra " + day(n.changed) + ".") : null, listedText(n), n.pictures ? pictureNote({ kind: n.t, eli: n.eli }, n) : null, n.layer > 1 && n.m.length ? el("p", { class: "xnote" }, placedText(n)) : null,
      pyramidWindow.aiPart(n, above, under, pyramidGroups.who(n, true)),
      el("h2", {}, "Hva det henger sammen med"), together.length ? together : el("p", {}, under.length ? "Bare tjenestene over." : "Vi har ikke funnet noen koblinger i dataene."),
      el("h2", {}, "Kilder"), sourceOf(n), openableSources(sourcesOf(n)),
      el("p", { class: "xnote" }, "Det KI har skrevet eller funnet, er merket. Resten er opplysninger fra kildene, eller koblinger vi har laget av dem.")], n.id, true);
  }
  // The build's inputs behind one kind of point. A document we only know from a list names that list.
  const sourcesOf = n => { const from = { law: /^lovdata/, forskrift: /^lovdata/, form: /oppgaveregisteret/, service: /^lovdata/ }[n.t]; return from ? (body.provenance || []).filter(p => from.test(p.source || "")) : []; };
  const foundIn = n => (n.named_in || ["title"]).map(place => ({ title: "tittelen", description: "beskrivelsen i Kudos" })[place]).join(" og ");
  // Statens vegvesen's normals stand in Kudos' list as guidelines, but set requirements. The page says so in the words of Statens vegvesen, and claims no more.
  const normalText = n => n.kind === "normal" ? el("p", {}, "Dette er en normal, etter tittelen. Statens vegvesen skriver at vegnormalene er kravdokumenter, og at veiledninger er hjelpedokumenter. ", outside(NORMALS_PAGE, "Les hva Statens vegvesen skriver om håndbøkene")) : null;
  const listedText = n => n.listed_in ? [normalText(n), el("p", {}, `Utgitt ${publishedOn(n)}. Vi har hentet tittel, dato og lenke fra listen ${n.listed_in === "Kudos" ? "i Kudos (DFØ)" : "på " + n.listed_in}, men ikke lest dokumentet. Vi har ikke kontrollert om det fortsatt gjelder.`)] : null;
  function choose(i, turnTo) {
    const n = nodes[i], under = down[i], places = new Set([n, ...under.map(j => nodes[j])].flatMap(o => o.m));
    chosen = i; group = -1; hidden.delete(n.layer); if (side >= 0 && side !== n.side) side = -1;
    if (turnTo) move({ turn: sides[n.side].mid, zoom: 1 });
    show(back(), el("h3", { id: "xp-pname", tabindex: "-1" }, n.name), el("p", { class: "kind" }, about(n), marks(n)), sourceOf(n),
      el("p", {}, el("button", { type: "button", class: "btn pri", "data-pmore": "1" }, "Se detaljer, KI-analyse og kilder")), listedText(n),
      n.t === "service" && n.unreviewed ? el("p", { class: "xnote" }, "Utkast til tjenestetype skrevet av KI (" + aiWrote([n]) + "). Ingen jurist har vurdert det.") : null,
      n.tied_by_ai ? el("p", { class: "xnote" }, "KI har lest dokumentet og funnet hvilke lover og forskrifter det handler om: " + readByModels([n]) + "Ingen jurist har kontrollert det.") : null,
      n.tied_by_program ? el("p", { class: "xnote" }, `Et program har funnet henvisningene til lover og forskrifter i ${n.listed_in ? foundIn(n) : "teksten"}. Ingen har kontrollert dem.${n.listed_in ? " Et eldre dokument kan mene en tidligere lov eller forskrift med samme navn." : ""}`) : null,
      n.layer > 1 ? el("p", { class: "xnote" }, placedText(n)) : null,
      n.layer < 2 ? el("p", {}, under.length ? (under.length === 1 ? "Ett dokument, én tjeneste eller ett skjema står rett under" : count(under.length) + " dokumenter, tjenester og skjemaer står rett under") + (places.size > 1 ? ", og de er fordelt på " + places.size + " departementer." : ", hos samme departement.") : "Ingenting i dataene står rett under.") : null,
      n.t === "service" ? sectionsOf(n) : null, pyramidGroups.who(n),
      up[i].length ? [el("h2", {}, n.layer === 1 ? `Gitt med hjemmel i (${up[i].length})` : `Viser til (${up[i].length})`), list(up[i], i, 12)] : n.layer === 1 ? el("p", { class: "xnote" }, "Lovdata oppgir ingen hjemmel for forskriften som finnes i dataene.") : null,
      LAYERS.map((l, layer) => { const some = under.filter(j => nodes[j].layer === layer); return some.length ? [el("h2", {}, `${l.many} under (${count(some.length)})`), list(some, i)] : null; }));
    ask();
  }
  const byUse = (a, b) => down[b.i].length - down[a.i].length || a.i - b.i;
  // One publisher with many documents would hide the others, so each has its own count and list. In the order of the alphabet: a count says nothing of how much guidance there is.
  function byPublisher(guides) {
    const from = [...new Set(guides.map(n => n.issuer))].sort((a, b) => a.localeCompare(b, "nb")).map(issuer => [issuer, guides.filter(n => n.issuer === issuer)]);
    if (from.length < 2) return list(guides.map(n => n.i), undefined, 6);
    return [el("p", { class: "xnote" }, "Fordelt på hvem som har utgitt dokumentene. Antallet sier ikke hvor mye veiledning noen gir: et dokument kan være på noen få ark eller en hel bok."),
      from.map(([issuer, own]) => { const normals = own.filter(n => n.kind === "normal").length;
        return el("details", { class: "more" }, el("summary", {}, `${issuer} (${count(own.length)}${normals ? `, ${count(normals)} av dem er normaler` : ""})`), list(own.map(n => n.i), undefined, 6)); })];
  }
  function face(i) {
    const s = sides[i], here = nodes.filter(n => n.side === i), laws = here.filter(n => n.layer === 0).sort(byUse), cross = here.filter(n => n.crosses).sort(byUse),
      guides = here.filter(n => n.layer === 2).sort((a, b) => (b.published || "").localeCompare(a.published || "") || a.i - b.i);
    side = i; chosen = group = view = theme = -1; move({ turn: s.mid, zoom: 1 });
    show(back(), el("h3", { id: "xp-pname", tabindex: "-1" }, s.whole),
      el("p", { class: "kind" }, `${count(s.n[0])} lover, ${count(s.n[1])} forskrifter, ${count(s.n[2])} veiledninger og ${count(s.n[3])} tjenester og skjemaer`),
      s.amount === null ? null : el("p", {}, `${kroner(s.amount / 1000)} i statsbudsjettet for ${body.data.budget.year}, ${shareOf(s)} av utgiftene. `, pyramidMoney.wasWords(s.i, s.amount), s.widened ? "Siden er tegnet bredere enn det, så den kan ses. " : "", el("a", { href: "#departementer/" + enc(s.whole) + "/budsjett" }, "Se budsjettet")),
      s.n[2] ? null : el("p", {}, "Vi har ikke hentet veiledning på dette området ennå. Det betyr ikke at den ikke finnes."),
      here.some(n => n.listed_in) ? el("p", { class: "xnote" }, "Veiledningen her er ikke komplett. " + OLDER) : null,
      laws.length ? [el("h2", {}, "Lover, de med mest under seg først"), list(laws.map(n => n.i), undefined, 12)] : el("p", {}, "Ingen lover ligger her."),
      guides.length ? [el("h2", {}, `Veiledning, nyeste først (${count(guides.length)})`), byPublisher(guides)] : null,
      cross.length ? [el("h2", {}, `Forskrifter som bare bygger på andres lover (${count(cross.length)})`), list(cross.map(n => n.i), undefined, 6)] : null);
    ask();
  }
  // One group: the laws and services it is tied to are lit in the colour of what they do for it.
  function crowd(i) {
    group = i; chosen = side = view = theme = -1; bubbles = true; move({ zoom: 1, tilt: SIDE });
    show(back(), pyramidGroups.panel(i, j => down[j].length, j => sides[nodes[j].side].name));
    ask();
  }
  // A perspective rests on SSB's figures and on the laws. The link at each figure and law leads to the place itself.
  const twinSources = () => openableSources((body.provenance || []).filter(p => /^(ssb|lovdata)/.test(p.source || "")));
  // One perspective on the country: its themes stand round the pyramid. -1 puts it away.
  function look(i) {
    view = i; chosen = side = group = theme = -1; if (i >= 0) money = false;
    if (i < 0) { overview(); move({ zoom: 1 }); return; }
    move({ zoom: 1, tilt: SIDE }); show(back(), pyramidPerspectives.panel(i), twinSources()); ask();
  }
  function lookAt(i) {
    view = pyramidPerspectives.viewOf(i); theme = i; chosen = side = group = -1; money = false; move({ zoom: 1, tilt: SIDE });
    show(back(), pyramidPerspectives.themePanel(i, j => down[j].length, j => sides[nodes[j].side].name), twinSources()); ask();
  }
  // The spending in the picture, or out of it. The groups stand where the amounts need room, so they are put away and can be taken back.
  function pay(on) { money = on; if (on) { bubbles = false; if (view >= 0) { view = theme = -1; overview(); } } if (chosen < 0 && side < 0 && !$("pq").value.trim()) overview(); pressed(); ask(); }
  const shareOf = s => (Math.round(s.share * 1000) / 10).toLocaleString("nb-NO", { minimumFractionDigits: 1 }) + " %";
  // What the width of a side means, what is counted, and which sides are drawn wider than their share.
  function widthWords() {
    const paid = body.data.budget, all = sides.filter(s => s.amount !== null), thin = all.filter(s => s.widened), none = sides.filter(s => s.amount === null && body.data.ministries.includes(s.whole)), loose = sides.find(s => !body.data.ministries.includes(s.whole)), names = some => some.map(s => s.name).join(", ").replace(/, ([^,]*)$/, " og $1");
    if (!paid) return el("p", { class: "xnote" }, "Vi fikk ikke hentet statsbudsjettet. Bredden på hver side følger derfor hvor mye som ligger på den.");
    return [el("p", {}, `Bredden på hver side viser hvor stor del av utgiftene i statsbudsjettet for ${paid.year} departementet har. Utgiftene er på ${kroner(all.reduce((sum, s) => sum + s.amount, 0) / 1000)}. Pensjoner og andre utgifter i folketrygden er med. Lån og overføringen til oljefondet er ikke med. Bredden sier bare hvor mye penger departementet har på budsjettet. Den sier ikke hvor viktig departementet er, eller hvor mye regelverk det har.`),
      thin.length || none.length || loose ? el("p", { class: "xnote" }, thin.length ? `${names(thin)} er tegnet bredere enn andelen sin, så de kan ses og trykkes på.` : "", none.length ? ` ${names(none)} har ikke eget tall her, og er tegnet like smalt. Utgiftene står hos Finansdepartementet i statsregnskapet.` : "", loose ? ` «${loose.name}» er ikke et departement, og er også tegnet like smalt.` : "") : null];
  }
  function crossingWords() {
    const on = nodes.filter(n => n.onLaw).length, cross = nodes.filter(n => n.crosses).length;
    return el("p", { class: crossing ? "pcross" : null }, `${count(cross)} av ${count(on)} forskrifter med hjemmel i lov bygger bare på lover som andre departementer har ansvar for.`, crossing ? " De er røde i pyramiden." : ["  ", el("button", { type: "button", class: "lnk", "data-pcross": "1" }, "Vis dem")]);
  }
  const OLDER = "Rundskriv og veiledere fra før 2016 er stort sett ikke med, og vi har ikke kontrollert om de som er med, fortsatt gjelder.";
  // The table sets the ministries side by side, so it says itself that the count of guidance is no measure of a ministry (issue #720). The publisher with the most is named.
  function guidanceWords() {
    const guides = nodes.filter(n => n.layer === 2), of = new Map();
    for (const n of guides) of.set(n.issuer, (of.get(n.issuer) || 0) + 1);
    const [most, many] = [...of].sort((a, b) => b[1] - a[1])[0] || [];
    return most ? el("p", { class: "xnote" }, `«Veil.» er antall dokumenter vi har hentet, også fra etatene under departementet. Det måler ikke hvor mye veiledning et departement gir: ${count(many)} av ${count(guides.length)} er fra ${most}. Velg et departement for å se antallet per utgiver.`) : null;
  }
  function overview() {
    chosen = side = group = -1;
    if (money) { show(pyramidMoney.overview(sides)); ask(); return; }
    const left = body.data.left_out, sources = [...new Set((body.provenance || []).map(p => p.attribution).filter(Boolean))];
    show(el("h3", { id: "xp-pname", tabindex: "-1" }, "Én side per departement, med lovene øverst"),
      el("p", {}, "Dra for å snu pyramiden. Velg et departement eller et punkt for å se hva det bygger på, og hva som står under. Knappene over bildet viser og skjuler delene."), pyramidPerspectives.doors(), widthWords(), pyramidMoney.there ? el("p", {}, el("a", { href: "#utforsk/budsjett" }, "Se budsjettet: hvor pengene kommer fra, og hvem som får dem")) : null, openableSources(body.provenance || []), crossingWords(),
      el("table", {}, el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Departement"), LAYERS.map(l => el("th", { scope: "col", class: "num" }, l.column)))),
        el("tbody", {}, [...sides].sort((a, b) => a.mid - b.mid).map(s => el("tr", {}, el("td", {}, el("button", { type: "button", class: "lnk", "data-ps": s.i }, s.name), s.amount === null ? null : el("small", { class: "pshare" }, shareOf(s) + " av utgiftene")), s.n.map(n => el("td", { class: "num" }, count(n))))))), guidanceWords(),
      pyramidGroups.overview(nodes.filter(n => n.layer === 0).length),
      el("h2", {}, "Hva er fakta, og hva har vi regnet ut?"),
      el("p", { class: "xnote" }, "Fakta: Lovdata oppgir departementet for hver lov og forskrift, og hvilken lov en forskrift bygger på."),
      el("p", { class: "xnote" }, "Regnet ut av oss: Tjenester og skjemaer ligger hos departementet for det de viser mest til. Veiledning ligger hos departementet som har utgitt den, eller som utgiveren hører til i statsbudsjettet. Vet vi ikke det, ligger den hos departementet for det den viser mest til. Koblingene fra veiledning og tjenester er ikke validert."),
      el("p", { class: "xnote" }, `Mangler: ${count(left.forms)} skjemaer uten hjemmel i dataene er ikke tegnet. ${OLDER} `, (([, name, href]) => outside(href, "Se alle rundskrivene fra departementene (" + name + ")"))(sourcePage("ministry-circulars"))),
      el("details", { class: "fine" }, el("summary", {}, "Mer om dataene og kildene"), (body.caveats_nb || []).map(c => el("p", { class: "xnote" }, c)), el("ul", {}, sources.map(s => el("li", { class: "xnote" }, s)))),
      el("p", { class: "xnote" }, el("a", { href: "#feedback" }, "Si fra om noe er feil")));
    ask();
  }
  function find() {
    const words = $("pq").value.trim(), q = words.toLowerCase();
    if (q.length < 2) { if (!q) overview(); return; }
    const starts = n => n.name.toLowerCase().startsWith(q), hits = nodes.filter(n => (n.name + " " + (n.number || "")).toLowerCase().includes(q)).sort((a, b) => a.layer - b.layer || starts(b) - starts(a) || byUse(a, b)).map(n => n.i);
    show(el("h3", { id: "xp-pname", tabindex: "-1" }, hits.length ? `${count(hits.length)} treff på «${words}»` : `Ingen treff på «${words}»`), hits.length ? list(hits, undefined, 20) : null,
      el("p", {}, el("a", { href: "#search/section/" + enc(words) }, "Søk etter «" + words + "» i teksten i lovene og forskriftene")));
  }
  const heading = () => { const h = $("pname"); if (h) h.focus({ preventScroll: true }); };  // the button that was pressed is gone, so the focus goes to what it opened

  // ---- the view's own elements, and what the reader does --------------------------------------------------------------------
  function shell() {
    const button = (id, words, name) => el("button", { type: "button", class: "btn", id: "xp-" + id, "aria-label": name || null }, words);
    const chip = (more, token, words, n) => el("button", { type: "button", class: "pchip", ...more }, el("span", { class: "xdot", style: `--dot:var(${token})` }), words, n ? el("span", { class: "pcount" }, " " + n) : null);
    $("pbody").replaceChildren(
      el("div", { id: "xp-pstage" }, el("canvas", { id: "xp-pcanvas", tabindex: "0", role: "application", "aria-label": "Pyramiden. Pil til venstre og høyre snur den, pil opp og ned vipper den, pluss og minus zoomer, Enter åpner detaljene om punktet du har valgt, Escape viser hele. Listene ved siden av har det samme innholdet." }),
        el("div", { id: "xp-players" }, pyramidPerspectives.there ? el("div", { class: "pchips pviews", role: "group", "aria-label": "Se landet på tre måter" }, pyramidPerspectives.list.map((p, i) => el("button", { type: "button", class: "pchip", "data-pv": i }, p.short))) : null, el("div", { class: "pchips", role: "group", "aria-label": "Vis eller skjul deler av bildet" },
          LAYERS.map((l, layer) => chip({ "data-pl": layer }, l.colour, l.many, count(nodes.filter(n => n.layer === layer).length))), chip({ id: "xp-pcross" }, "--chg", "Krysser departement"),
          pyramidGroups.there ? chip({ id: "xp-pgroups" }, "--duty", "Grupper") : null, pyramidMoney.there ? chip({ id: "xp-pmoney" }, "--accent", "Utgifter") : null), el("ul", { id: "xp-pkey", "aria-label": "Hva fargene betyr" })),
        el("button", { type: "button", class: "btn pri", id: "xp-pmore", "data-pmore": "1", hidden: "" }, "Se detaljer"),
        el("div", { id: "xp-ptools" }, button("pside", "Fra siden"), button("pabove", "Ovenfra"), button("pleft", "←", "Snu mot venstre"), button("pright", "→", "Snu mot høyre"), button("pout", "−", "Zoom ut"), button("pin", "+", "Zoom inn"))),
      el("aside", { class: "xcard", id: "xp-pside-panel", "aria-label": "Innholdet i pyramiden" }, el("label", { for: "xp-pq", class: "xnote" }, "Søk i lover, forskrifter, veiledning, tjenester og skjemaer"),
        el("input", { id: "xp-pq", type: "search", autocomplete: "off", placeholder: "F.eks. barnehage" }), el("div", { id: "xp-ppanel" })));
  }
  function nearest(x, y) {
    let best = -1; const own = group >= 0 ? pyramidGroups.nodesOf(group) : null; let least = (matchMedia("(pointer: coarse)").matches ? 22 : 12) ** 2;
    for (const n of nodes) {
      if (!shown(n.i) || n.i !== top && (!facing.has(n.fold) || (side >= 0 && chosen < 0 && n.side !== side))) continue;
      let d = (drawn[n.i][0] - x) ** 2 + (drawn[n.i][1] - y) ** 2;
      if (chosen >= 0 && (up[chosen].includes(n.i) || down[chosen].includes(n.i))) d *= 0.3;  // what is lit is easier to hit than what is faded
      if (own && own.has(n.i)) d *= 0.3;
      if (d < least) { least = d; best = n.i; }
    }
    return best;
  }
  function all() { view = theme = -1; overview(); $("pq").value = ""; move({ zoom: 1 }); }
  function bind() {
    const canvas = $("pcanvas"), fingers = new Map();
    let went = 0, apart = 0;
    $("pbody").addEventListener("click", e => {
      const t = e.target.closest("button"); if (!t) return;
      if (t.dataset.pmore) details(chosen);
      else if (t.dataset.pn) { choose(+t.dataset.pn, true); heading(); }
      else if (t.dataset.ps) { face(+t.dataset.ps); heading(); }
      else if (t.dataset.pg) { crowd(+t.dataset.pg); heading(); }
      else if (t.dataset.pv) { const i = +t.dataset.pv; look(view === i && theme < 0 && t.closest(".pviews") ? -1 : i); heading(); }
      else if (t.dataset.pt) { lookAt(+t.dataset.pt); heading(); }
      else if (t.dataset.pl) { const layer = +t.dataset.pl; if (hidden.has(layer)) hidden.delete(layer); else hidden.add(layer); pressed(); ask(); }
      else if (t.id === "xp-pmoney") pay(!money);
      else if (t.id === "xp-pgroups") { bubbles = view >= 0 || !bubbles; if (view >= 0) look(-1); if (group >= 0) overview(); pressed(); ask(); }
      else if (t.id === "xp-pback") { all(); heading(); }
      else if (t.id === "xp-pcross" || t.dataset.pcross) { crossing = !crossing; pressed(); if (chosen < 0 && side < 0 && !$("pq").value.trim()) { overview(); if (t.dataset.pcross) heading(); } ask(); }
    });
    for (const [id, act] of [["pside", () => tilt(SIDE)], ["pabove", () => tilt(ABOVE)], ["pleft", () => turn(-0.35)], ["pright", () => turn(0.35)], ["pin", () => zoom(1.35)], ["pout", () => zoom(1 / 1.35)]]) $(id).addEventListener("click", act);
    $("pq").addEventListener("input", find);
    canvas.addEventListener("pointerdown", e => { canvas.setPointerCapture(e.pointerId); fingers.set(e.pointerId, [e.offsetX, e.offsetY]); if (fingers.size === 1) went = 0; apart = 0; });
    canvas.addEventListener("pointermove", e => {
      const was = fingers.get(e.pointerId); if (!was) return;
      const dx = e.offsetX - was[0], dy = e.offsetY - was[1]; fingers.set(e.pointerId, [e.offsetX, e.offsetY]); went += Math.abs(dx) + Math.abs(dy);
      if (went < 5) return;
      goal = null;
      if (fingers.size === 2) { const [a, b] = [...fingers.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (apart) zoom(d / apart); apart = d; return; }
      cam.turn -= dx * 0.007 / Math.sqrt(cam.zoom); cam.tilt = Math.max(0, Math.min(ABOVE, cam.tilt + dy * 0.006 / Math.sqrt(cam.zoom))); pressed(); ask();
    });
    const lift = e => {
      if (!fingers.delete(e.pointerId) || went >= 5 || e.type !== "pointerup") return;
      const x = e.offsetX, y = e.offsetY, hit = names.find(([b]) => x > b[0] - 4 && x < b[2] + 4 && y > b[1] - 8 && y < b[3] + 8);
      if (hit) { face(hit[1]); return; }
      const meant = view >= 0 && chosen < 0 ? pyramidPerspectives.hit(x, y) : -1;
      if (meant >= 0) { lookAt(meant); return; }
      const crowded = bubbles && view < 0 ? pyramidGroups.hit(x, y) : -1;
      if (crowded >= 0) { crowd(crowded); return; }
      const i = nearest(x, y);
      if (i >= 0 && i === chosen) details(i);   // a second press on the point that is chosen opens its window
      else if (i >= 0) choose(i); else if (group >= 0) overview(); else if (view >= 0) { if (chosen >= 0 && theme >= 0) lookAt(theme); else look(view); } else if (chosen >= 0) { if (side >= 0) face(side); else overview(); }
    };
    canvas.addEventListener("pointerup", lift); canvas.addEventListener("pointercancel", lift);
    canvas.addEventListener("wheel", e => { e.preventDefault(); zoom(Math.exp(-e.deltaY * 0.0015)); }, { passive: false });
    canvas.addEventListener("keydown", e => {
      const act = { ArrowLeft: () => turn(-0.25), ArrowRight: () => turn(0.25), ArrowUp: () => tilt(cam.tilt - 0.15), ArrowDown: () => tilt(cam.tilt + 0.15), "+": () => zoom(1.25), "=": () => zoom(1.25), "-": () => zoom(0.8), Enter: () => { if (chosen >= 0) details(chosen); }, Escape: all }[e.key];
      if (act) { e.preventDefault(); act(); }
    });
    new ResizeObserver(() => { W = $("pstage").clientWidth; H = $("pstage").clientHeight; if (W && H) draw(); }).observe($("pstage"));
    const recolour = () => { colours(); ask(); };
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", recolour);
    new MutationObserver(recolour).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  }
  // The build's answer, read once: this view and the small pyramid on the front page (front_pyramid.js) stand on the same points.
  let got = null;
  const load = () => got = got || api("/pyramid").then(read).catch(error => { got = null; throw error; });
  const model = () => ({ nodes, up, down, folds, sides, corner, BANDS, colours: LAYERS.map(l => l.colour), sources: body.provenance || [] });
  // Shown in `into`, the element explore.js keeps for it. The first time it is seen from above, every side at once, and then tips up into the pyramid.
  function open(into, also) {
    box = into;
    if (!ready) {
      $("pbody").replaceChildren(el("p", { class: "xnote", role: "status" }, "Henter …"));
      ready = Promise.all([load(), also]).then(() => {
        shell(); colours(); bind();
        const most = sides.reduce((a, b) => b.part > a.part ? b : a);
        cam.turn = body.data.budget ? most.from : (sides.find(s => s.whole.startsWith("Helse")) || sides[0]).mid;  // the edge of the widest side, so that it and smaller ones are seen at once
         cam.tilt = still() ? SIDE : ABOVE;
        overview(); tilt(SIDE); return true;
      }).catch(error => { ready = null; $("pbody").replaceChildren(el("p", { class: "error xfail", role: "alert" }, "Det gikk ikke å hente pyramiden: " + error.message, " ", el("a", { href: "#" }, "Tilbake til forsiden"))); return false; });
    }
    return ready;
  }
  // One item, chosen from outside: false when it is not in the pyramid.
  function pick(id) { const i = nodes.findIndex(n => n.id === id); if (i < 0) return false; $("pq").value = ""; choose(i, true); heading(); return true; }
  // What the table beside the pyramid shows of each item, with the same marks.
  const madeBy = n => !n.unreviewed ? null : n.t === "service" ? "utkast skrevet av KI (" + aiWrote([n]) + ")" : n.tied_by_ai ? "koblet av KI" : "koblet av et program";
  const listed = n => n.listed_in ? `utgitt ${publishedOn(n)}, ikke kontrollert om det fortsatt gjelder` : null;
  const remarks = n => [listed(n), n.unreviewed ? "Ikke validert: " + madeBy(n) : null, waits(n)].filter(Boolean).join("; ");
  const items = () => nodes.map(n => {
    const at = n.layer < 2 ? atLovdata({ kind: n.t, eli: n.eli }) : null, source = n.t === "guidance" ? [n.url, n.listed_in || n.issuer] : at ? [n.eli, "Lovdata"] : ["#" + PAGE_OF(n)[0] + enc(n.id), "Portalen"];
    return { id: n.id, name: n.name, type: KIND[n.t], ministry: n.m.map(m => sides[m].whole), up: up[n.i].length, down: down[n.i].length, changed: n.changed || null, crosses: n.crosses, marks: () => [marks(n), n.unreviewed ? el("span", { class: "kind" }, " " + madeBy(n)) : null, listed(n) ? el("span", { class: "kind" }, " " + listed(n)) : null], remarks: remarks(n), source, outside: source[1] !== "Portalen" };
  });
  const sources = () => openableSources(body.provenance || []);
  // A perspective from the address, such as #utforsk/helse: false when the build has none by that name.
  function perspective(id) { const i = pyramidPerspectives.at(id); if (i < 0) return false; look(i); return true; }
  return { open, perspective, show: pick, items, sources, load, model };
})();
