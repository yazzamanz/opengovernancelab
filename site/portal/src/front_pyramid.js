// ---- the pyramid on the front page (the owner, 26 December 2026) -----------------------------------------------------------
// A small picture of the law pyramid in the free space beside the opening words. It turns slowly, and one after another a few of
// the laws and regulations with the most connections light up, each with a line that says what is seen. Pressing it opens the
// pyramid itself. The points, their places and the connections are those of the pyramid (pyramid.js), read from the same answer,
// and which are shown follows from counts of Lovdata's own headers: nothing is picked by hand, scored or ranked.
// The text comes first: the data is asked for when the page is at rest and the picture is near the screen. It stands still for a
// reader who has asked for less motion, when it is out of sight, and while the pointer or the keyboard is on it. There is no button
// to stop it: the owner took it away (26 December 2026).
const frontPyramid = (() => {
  const TURN = Math.PI * 2, ROUND = 100, EACH = 7, TILT = 0.36, WIDE = "(min-width: 1000px)";   // seconds for a whole turn, and for each connection
  const count = n => n.toLocaleString("nb-NO"), still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

  // The connections worth stopping at: the laws whose regulations come from the most ministries, the laws with the most
  // regulations, and the regulations that rest on the most laws. Only what Lovdata's headers say is counted.
  function highlights({ nodes, up, down }) {
    const rules = i => down[i].filter(j => nodes[j].t === "forskrift"), owners = list => new Set(list.flatMap(j => nodes[j].m)).size, name = n => n.name.replace(/ \((bokmål|nynorsk)\)$/, "");
    const laws = nodes.filter(n => n.t === "law").map(n => { const to = rules(n.i); return { i: n.i, to, name: name(n), many: owners(to) }; }).filter(l => l.to.length > 1), out = [], taken = new Set();
    const say = l => `${count(l.to.length)} forskrifter bygger på denne loven` + (l.many > 1 ? `. De hører til ${count(l.many)} departementer.` : ".");
    const take = (list, n) => { for (const l of list) if (n && !taken.has(l.i)) { taken.add(l.i); n--; out.push(l); } };
    take([...laws].sort((a, b) => b.many - a.many || b.to.length - a.to.length || a.i - b.i).map(l => ({ ...l, says: say(l) })), 4);
    take([...laws].sort((a, b) => b.to.length - a.to.length || a.i - b.i).map(l => ({ ...l, says: say(l) })), 4);
    take(nodes.filter(n => n.t === "forskrift").map(n => ({ i: n.i, to: up[n.i].filter(j => nodes[j].t === "law"), name: name(n) })).filter(r => r.to.length > 4 && r.name.length < 60).sort((a, b) => b.to.length - a.to.length || a.i - b.i)
      .map(r => ({ ...r, says: `Denne forskriften bygger på ${count(r.to.length)} lover.` })), 2);
    return out;
  }
  // The next one is among those that turn towards the reader, the one that was shown longest ago.
  const next = (shown, facing) => shown.map((h, k) => ({ h, k })).sort((a, b) => a.h.last - b.h.last || facing(b.h) - facing(a.h)).slice(0, Math.max(1, shown.length >> 1)).sort((a, b) => facing(b.h) - facing(a.h))[0].k;

  function run(box, canvas, says, more) {
    const m = pyramidView.model(), { nodes, folds, corner, BANDS } = m, list = highlights(m).map(h => ({ ...h, last: -1 })), g = canvas.getContext("2d");
    if (!list.length) { box.remove(); return; }
    let W = 0, H = 0, colour = {}, turn = folds[0].from, now = -1, since = 0, round = 0, before = 0, frame = 0, cost = 0, seen = true, moving = !still();
    const colours = () => { const probe = el("i", {}); box.append(probe); for (const [key, token] of [...m.colours.map((c, i) => [i, c]), ["ink", "--ink"], ["line", "--line"], ["face", "--panel"], ["lit", "--accent"]]) { probe.style.color = `var(${token})`; colour[key] = getComputedStyle(probe).color; } probe.remove(); };
    const ct = Math.cos(TILT), st = Math.sin(TILT);
    let unit = 1, sa = 0, ca = 1;
    const see = p => { const x = p.x * ca - p.z * sa, z = p.x * sa + p.z * ca, near = 4 / (4 - (p.y * st + z * ct)) * unit; return [W / 2 + x * near, H * 0.5 + (z * st - p.y * ct - 0.14) * near, z]; };
    const facing = h => Math.cos(nodes[h.i].angle - turn);
    const pick = () => { round++; now = round === 1 ? 0 : next(list, facing); list[now].last = round; since = 0; says.replaceChildren(el("b", {}, list[now].name), list[now].says); };
    // The rings of each part and its points, once: only the turning is worked out for each picture.
    const quads = folds.map(f => BANDS.map(([a, b]) => [corner(f, a, f.from), corner(f, b, f.from), corner(f, b, f.to), corner(f, a, f.to)]));
    const layers = m.colours.map((_, layer) => nodes.filter(n => n.layer === layer)).reverse();
    function draw() {
      const dots = Math.min(2, devicePixelRatio || 1); if (!W || !H) return;
      if (canvas.width !== Math.round(W * dots) || canvas.height !== Math.round(H * dots)) { canvas.width = Math.round(W * dots); canvas.height = Math.round(H * dots); }
      g.setTransform(dots, 0, 0, dots, 0, 0); g.clearRect(0, 0, W, H); sa = Math.sin(turn); ca = Math.cos(turn); unit = Math.min(W / 2.5, H / 2.22);
      const front = folds.map(f => { const q = quads[f.at][1].map(see); return q.reduce((sum, a, i) => { const b = q[(i + 1) % 4]; return sum + a[0] * b[1] - b[0] * a[1]; }, 0) < 0; }), small = W < 420 ? 0.8 : 1;
      for (const side of [false, true]) {
        for (const f of folds) if (front[f.at] === side) for (const quad of quads[f.at]) { g.beginPath(); quad.map(see).forEach((p, i) => i ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1])); g.closePath(); g.globalAlpha = side ? 0.55 : 0.2; g.fillStyle = colour.face; g.fill(); g.globalAlpha = side ? 0.7 : 0.25; g.strokeStyle = colour.line; g.lineWidth = 1; g.stroke(); }
        g.globalAlpha = side ? 0.62 : 0.12;
        layers.forEach((some, k) => { g.fillStyle = colour[layers.length - 1 - k]; for (const n of some) { if (n.fold !== undefined && front[n.fold] !== side) continue; const p = see(n), r = (n.layer ? 0.8 : 1 + Math.min(2.6, Math.sqrt(m.down[n.i].length) * 0.2)) * small; g.fillRect(p[0] - r, p[1] - r, 2 * r, 2 * r); } });
      }
      if (now >= 0) connection(list[now], small);
      g.globalAlpha = 1;
    }
    // One item and all it is tied to. The lines grow out from it, bent outwards so that they stand clear of the sides, and a light runs along each.
    function connection(h, small) {
      const grown = moving ? Math.min(1, since / 1.8) : 1, fade = moving ? Math.min(1, since / 0.4, (EACH - since) / 0.8) : 1, from = nodes[h.i], a = see(from), eased = 1 - (1 - grown) ** 3; if (fade <= 0) return;
      for (const j of h.to) {
        const to = nodes[j], b = see(to), away = 0.3 + 0.3 * Math.hypot(from.x - to.x, from.z - to.z), mx = (from.x + to.x) / 2, mz = (from.z + to.z) / 2, d = Math.hypot(mx, mz) || 1, c = see({ x: mx + mx / d * away, y: (from.y + to.y) / 2 + away * 0.5, z: mz + mz / d * away }), back = b[2] < 0 ? 0.35 : 1;
        const at = t => [(1 - t) ** 2 * a[0] + 2 * t * (1 - t) * c[0] + t * t * b[0], (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * c[1] + t * t * b[1]];
        const mid = [a[0] + (c[0] - a[0]) * eased, a[1] + (c[1] - a[1]) * eased], end = at(eased);
        g.globalAlpha = fade * back * (h.to.length > 120 ? 0.3 : 0.5); g.strokeStyle = colour[to.layer]; g.lineWidth = 1; g.beginPath(); g.moveTo(a[0], a[1]); g.quadraticCurveTo(mid[0], mid[1], end[0], end[1]); g.stroke();
        if (grown === 1) { g.globalAlpha = fade * back; g.fillStyle = colour[to.layer]; g.beginPath(); g.arc(b[0], b[1], 2.2 * small, 0, TURN); g.fill();
          if (moving) { const p = at((since * 0.45 + (j * 0.618) % 1) % 1); g.globalAlpha = fade * back * 0.9; g.fillStyle = colour.ink; g.fillRect(p[0] - 1, p[1] - 1, 2, 2); } }
      }
      g.globalAlpha = fade; g.fillStyle = colour[from.layer]; g.beginPath(); g.arc(a[0], a[1], 6 * small, 0, TURN); g.fill(); g.strokeStyle = colour.ink; g.lineWidth = 2; g.stroke();
    }
    const may = () => moving && seen && !document.hidden && !canvas.closest("[inert]");
    function tick(at) {
      frame = 0;
      if (!canvas.isConnected) { left(); return; }
      if (!may()) return;
      const step = Math.min(0.12, (at - before) / 1000);
      if (step >= Math.max(0.03, Math.min(0.1, cost * 3))) { before = at; turn += step * TURN / ROUND; since += step; if (since >= EACH) pick(); draw(); cost = (performance.now() - at) / 1000; }   // thirty pictures a second are enough for so slow a turn, and a slow machine gets fewer
      frame = requestAnimationFrame(tick);
    }
    const go = () => { if (!canvas.isConnected) left(); else if (!frame && may()) { before = performance.now(); frame = requestAnimationFrame(tick); } };
    // Held still while someone points at it or has the keyboard on it.
    const on = { pointer: false, keys: false }, hold = (what, held) => () => { on[what] = held; moving = !still() && !on.pointer && !on.keys; go(); };
    box.addEventListener("pointerenter", hold("pointer", true)); box.addEventListener("pointerleave", hold("pointer", false)); box.addEventListener("focusin", hold("keys", true)); box.addEventListener("focusout", hold("keys", false));
    const recolour = () => { colours(); draw(); }, night = matchMedia("(prefers-color-scheme: dark)"), sight = new IntersectionObserver(rows => { seen = rows.at(-1).isIntersecting; go(); }), size = new ResizeObserver(() => { W = canvas.clientWidth; H = canvas.clientHeight; draw(); });
    const theme = new MutationObserver(recolour), cover = new MutationObserver(go);   // `inert` is set on the page while Utforsk lies over it
    function left() { sight.disconnect(); size.disconnect(); theme.disconnect(); cover.disconnect(); night.removeEventListener("change", recolour); document.removeEventListener("visibilitychange", go); }
    sight.observe(canvas); size.observe(canvas); night.addEventListener("change", recolour); document.addEventListener("visibilitychange", go);
    theme.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] }); for (const part of document.body.children) cover.observe(part, { attributes: true, attributeFilter: ["inert"] });
    colours(); W = canvas.clientWidth; H = canvas.clientHeight; pick(); draw(); box.classList.add("on"); go();
    const from = openableSources(m.sources.filter(p => /^lovdata/.test(p.source || ""))); if (from) more.append(from);
  }

  // The place for it in the page. It keeps its height while the data is fetched, so that nothing below it moves.
  function part() {
    const canvas = el("canvas", { "aria-hidden": "true" }), says = el("p", { class: "says" }), more = el("div", { class: "more" }, el("p", {}, el("a", { href: "#utforsk" }, "Åpne Tvillingen")));
    const box = el("div", { class: "fpyr not-in-note", role: "group", "aria-label": "Lovpyramiden" }, el("a", { href: "#utforsk", "aria-label": "Åpne Tvillingen: lovpyramiden med alle lover og forskrifter, og hva som bygger på hva" }, canvas), says, more);
    // Beside the words where there is room. On a phone it stands under the role cards, so that the choice of role is still on the first screen.
    const wide = matchMedia(WIDE); setTimeout(() => start(box, canvas, says, more, wide)); return { box, beside: wide.matches };
  }
  function start(box, canvas, says, more, wide) {
    const hero = document.querySelector(".hero"), roles = document.querySelector(".roles"); if (!box.isConnected || !hero) return;
    const stand = () => { if (!box.isConnected) { wide.removeEventListener("change", stand); return; } hero.classList.toggle("beside", wide.matches); if (wide.matches) hero.append(box); else if (roles) roles.after(box); };
    wide.addEventListener("change", stand);
    const fetch_ = () => { if (box.isConnected) pyramidView.load().then(() => { if (box.isConnected) run(box, canvas, says, more); }).catch(() => box.remove()); };   // a picture that did not come is no loss: the menu leads to the pyramid
    const near = new IntersectionObserver(rows => { if (!rows.some(r => r.isIntersecting)) return; near.disconnect(); if (window.requestIdleCallback) requestIdleCallback(fetch_, { timeout: 3000 }); else setTimeout(fetch_, 600); }, { rootMargin: "200px" });
    near.observe(box);
  }
  return { part, highlights, next };
})();
