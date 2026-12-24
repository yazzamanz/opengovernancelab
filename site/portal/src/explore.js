// ---- Utforsk: the full-screen explore view (issue #185) ------------------------------------------------------------------
// One picture of a slice of the build, read from /v1/explore (data/explore.json in a static folder): the project's draft
// service types, the sections each is read from, the laws, the regulations whose header names one of those sections, the
// references between those laws, and the latest changes. The graph is drawn with SVG by this file alone, with no library.
// Nothing is scored or ranked; the draft service types are marked "Ikke validert" wherever they show or are handed on.
// What a reader chooses (view, columns, sizes, saved views) is kept in this browser's localStorage only; nothing is sent.
// Everything lives in one element, #xp, laid over the page while the address is #utforsk. Its ids begin with "xp-".
const exploreView = (() => {
  const TYPES = {
    service: { many: "Tjenester", one: "Tjeneste", colour: "--svc", r: 9 },
    law: { many: "Lover", one: "Lov", colour: "--law", r: 11 },
    forskrift: { many: "Forskrifter", one: "Forskrift", colour: "--reg", r: 7 },
    section: { many: "Paragrafer", one: "Paragraf", colour: "--sec", r: 5 },
  };
  const KINDS = { GRUNNLAG: "Tjeneste bygger på paragraf", DEL_AV: "Paragraf i lov", HJEMLER: "Forskrift gitt med hjemmel i", HENVISER_TIL: "Lov viser til lov", ENDRER: "Endringsforskrift endrer" };
  const ROLE = { right: "rett", duty: "plikt", responsibility: "ansvar", procedure: "saksbehandling", may: "kan", purpose: "formål" };
  const ALL_TYPES = Object.keys(TYPES), ALL_KINDS = Object.keys(KINDS);
  // One choice of what to see. Each view says which types and links it can show; the fine-tuning starts from that.
  const VIEWS = {
    all: { group: "Tema", name: "Alt i utsnittet", about: "Alle tjenester, lover, forskrifter og paragrafer med koblingene mellom dem.", types: ALL_TYPES, kinds: ALL_KINDS },
    basis: { group: "Tema", name: "Forskrifter og hjemmel", about: "Forskrifter og paragrafene eller lovene forskriftens hode oppgir som hjemmel.",
      types: ["law", "forskrift", "section"], kinds: ["HJEMLER", "DEL_AV"], keep: n => n.t !== "section" || adj[n.id].some(e => e.k === "HJEMLER") },
    refs: { group: "Tema", name: "Henvisninger mellom lover", about: "Lenker fra én lov til en annen, telt fra lovteksten.",
      types: ["law"], kinds: ["HENVISER_TIL"], keep: n => adj[n.id].some(e => e.k === "HENVISER_TIL") },
    changes: { group: "Tema", name: "Siste endringer", about: "Dokumentene med de siste endringene i Lovdatas filer, og det de er gitt med hjemmel i.",
      types: ["law", "forskrift"], kinds: ["HJEMLER", "ENDRER"], keep: n => n.recent || adj[n.id].some(e => (e.k === "HJEMLER" || e.k === "ENDRER") && other(e, n.id).recent) },
    service: { group: "Perspektiv", name: "Tjenesteyter", about: "Tjenestene, paragrafene de bygger på og lovene paragrafene står i. Velg én tjeneste for å se forskriftene som hører til.",
      types: ALL_TYPES, kinds: ["GRUNNLAG", "DEL_AV", "HJEMLER"], keep: n => servedBy(n) && (n.t !== "forskrift" || !!state.svc) },
    kommune: { group: "Perspektiv", name: "Kommune", about: "Tjenester på kommunenivå og lovgrunnlaget deres. Tall per kommune er ikke med i Utforsk ennå; de står under",
      link: ["#kommune", "Kommunens oppgaver"], types: ["service", "law", "section"], kinds: ["GRUNNLAG", "DEL_AV"], levels: l => l.startsWith("kommune"), keep: n => servedBy(n) },
  };
  const COLS = [
    { key: "type", label: "Type", width: 110 }, { key: "name", label: "Navn", width: 300 }, { key: "law", label: "Lov", width: 200 },
    { key: "level", label: "Nivå", width: 130 }, { key: "changed", label: "Sist endret (i kraft)", width: 150 },
    { key: "links", label: "Koblinger i utsnittet", num: true, width: 150 }, { key: "referring", label: "Dokumenter som viser hit", num: true, width: 170 },
    { key: "regs", label: "Forskrifter med hjemmel her", num: true, width: 190 }, { key: "from", label: "I kraft fra", width: 110 }, { key: "id", label: "Id", width: 260 },
  ];
  const STORE = "lovgraf-utforsk-1";
  const store = {
    get() { try { return JSON.parse(localStorage.getItem(STORE) || "{}"); } catch (e) { return {}; } },
    set(v) { try { localStorage.setItem(STORE, JSON.stringify(v)); } catch (e) { /* a browser that keeps nothing still shows the view */ } },
  };
  const fresh = () => ({ aspect: "all", types: {}, kinds: {}, levels: {}, cols: ["type", "name", "law", "level", "changed", "links", "regs"], sort: ["links", -1],
    tf: {}, only: null, svc: "", cw: {}, lw: 300, rw: 360, th: 32, sel: null });

  let root = null, ready = null, pageTitle = "";
  let body = null, nodes = [], edges = [], news = [], N = {}, adj = {}, state = fresh(), sel = null, kcur = null, asOf = "Lovdatas filer";
  let hist = [], blocksNow = [], modalFor = null, tableRows = [], checked = new Set(), moved = false, T = { x: 0, y: 0, s: 1 }, anim = 0;
  const $ = id => document.getElementById("xp-" + id);
  const other = (e, id) => N[e.s === id ? e.o : e.s];
  const fmt = d => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(d || ""); return m ? Number(m[3]) + "." + Number(m[2]) + "." + m[1] : ""; };
  // An act's id names its kind, its date and its number: forskrift:2026-12-15-2813.
  const actOf = id => { const m = /^(law|forskrift):(\d{4}-\d{2}-\d{2})-(\d+)$/.exec(id || ""); return m ? { act: id, kind: m[1], date: m[2], no: m[3] } : { act: id }; };
  const actName = a => (a.date ? (a.kind === "law" ? "lov " : "forskrift ") + fmt(a.date) + " nr. " + a.no : a.act || "");
  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const dot = t => el("span", { class: "xdot", style: "background:var(" + TYPES[t].colour + ")" });
  const draft = n => n.unreviewed ? [" ", el("span", { class: "badge" }, "Ikke validert")] : null;
  // A law that is passed and not in force says so wherever it or a section of it is named, on the screen and in what is copied out (issue #295).
  const waits = n => { const d = n.t === "section" ? N[n.doc] : n; return d ? inForceWords(d.in_force_state, d.in_force_next, d.t, d.in_force_decree) : null; };
  const marks = n => [draft(n), waits(n) ? [" ", el("span", { class: "badge" }, waits(n))] : null];
  const note = n => n.unreviewed ? "Ikke validert: utkast laget av en AI-sesjon" : "";
  const remarks = n => [note(n), waits(n)].filter(Boolean).join("; ");
  const titleOf = n => n.t === "section" ? ((N[n.doc] || {}).name || "") + " " + n.name : n.full || n.name;
  const go = (n, extra) => el("li", {}, el("button", { type: "button", class: "lnk", "data-go": n.id }, n.name), n.unreviewed ? null : marks(n), extra || null);

  // ---- the data: the answer read into nodes and links ----------------------------------------------------------------
  // A section is kept in a service view when a service at a shown level builds on it; a law when one of its kept sections is in it.
  function sectionServed(x) { return adj[x.id].some(e => e.k === "GRUNNLAG" && e.o === x.id && state.levels[N[e.s].level]); }
  function servedBy(n) {
    if (n.t === "section") return sectionServed(n);
    if (n.t === "law") return adj[n.id].some(e => e.k === "DEL_AV" && e.o === n.id && sectionServed(N[e.s]));
    return true;
  }
  function read(answer) {
    body = answer;
    const dates = answer.build.law_data_as_of || {};
    if (dates.laws) asOf = "Lovdatas filer per " + fmt(dates.laws);
    nodes = answer.data.nodes; news = answer.data.news;
    for (const n of nodes) { N[n.id] = n; adj[n.id] = []; }
    edges = answer.data.edges.filter(e => N[e.s] && N[e.o]);
    for (const e of edges) { adj[e.s].push(e); adj[e.o].push(e); }
    for (const n of nodes) {
      n.links = adj[n.id].length;
      n.law = n.t === "section" ? (N[n.doc] || {}).name || "" : "";
      n.changes = (n.changes || []).map(c => ({ ...actOf(c.act_id), in_force: c.in_force, sections: c.sections_naming_the_act }));
      n.changed = n.changes.length ? n.changes[0].in_force || "" : "";
    }
    news = news.filter(x => N[x.doc]).map(x => { N[x.doc].recent = true; return { ...x, ...actOf(x.act), act: x.act, name: N[x.doc].name, t: N[x.doc].t }; });
  }

  // ---- what is shown -------------------------------------------------------------------------------------------------
  function defaults(aspect) {
    const v = VIEWS[aspect];
    return { types: Object.fromEntries(ALL_TYPES.map(k => [k, v.types.includes(k) ? 1 : 0])), kinds: Object.fromEntries(ALL_KINDS.map(k => [k, v.kinds.includes(k) ? 1 : 0])),
      levels: Object.fromEntries(Object.keys(state.levels).map(l => [l, !v.levels || v.levels(l) ? 1 : 0])) };
  }
  function hood(id, depth) {
    const seen = new Set([id]); let front = [id];
    for (let d = 0; d < depth; d++) {
      const next = [];
      for (const x of front) for (const e of adj[x]) { if (!state.kinds[e.k]) continue; const o = other(e, x).id; if (!seen.has(o)) { seen.add(o); next.push(o); } }
      front = next;
    }
    return seen;
  }
  function vis(n) {
    if (!state.types[n.t]) return false;
    if (n.t === "service" && !state.levels[n.level]) return false;
    const v = VIEWS[state.aspect];
    if (v.keep && !v.keep(n)) return false;
    if (state.only) return state.only.includes(n.id) || adj[n.id].some(e => state.only.includes(other(e, n.id).id));
    if (state.aspect === "service" && state.svc) return hood(state.svc, 2).has(n.id);
    return true;
  }
  const shownEdges = v => edges.filter(e => state.kinds[e.k] && v.has(e.s) && v.has(e.o));

  // ---- the layout: laid out once, so that a node keeps its place whatever is shown ---------------------------------------
  // Laws on a spiral, each law's sections in a ring around it, everything else at the mean of what it links to; then links pull
  // and nodes push for a fixed number of rounds. The same build gives the same picture.
  function layout() {
    const laws = nodes.filter(n => n.t === "law").sort((a, b) => b.links - a.links || (a.id < b.id ? -1 : 1)), put = new Set();
    laws.forEach((n, i) => { const a = i * 2.399, r = 60 + 95 * Math.sqrt(i); n.x = Math.cos(a) * r; n.y = Math.sin(a) * r; put.add(n.id); });
    for (const l of laws) {
      const ss = adj[l.id].filter(e => e.k === "DEL_AV").map(e => N[e.s]);
      ss.forEach((s, j) => { const a = j / ss.length * 6.283; s.x = l.x + Math.cos(a) * 42; s.y = l.y + Math.sin(a) * 42; put.add(s.id); });
    }
    for (let pass = 0; pass < 4; pass++) nodes.forEach((n, i) => {
      if (put.has(n.id)) return;
      const near = adj[n.id].map(e => other(e, n.id)).filter(o => put.has(o.id));
      if (!near.length && pass < 3) return;
      const a = i * 2.399;
      n.x = (near.length ? near.reduce((s, o) => s + o.x, 0) / near.length : Math.cos(a) * 400) + Math.cos(a) * 30;
      n.y = (near.length ? near.reduce((s, o) => s + o.y, 0) / near.length : Math.sin(a) * 400) + Math.sin(a) * 30;
      put.add(n.id);
    });
    for (const n of nodes) { n.vx = 0; n.vy = 0; }
    for (let it = 0; it < 340; it++) {
      const k = 1 - it / 340;
      for (let i = 0; i < nodes.length; i++) for (let j = i + 1; j < nodes.length; j++) {
        const a = nodes[i], b = nodes[j], dx = a.x - b.x, dy = a.y - b.y, d2 = dx * dx + dy * dy + 0.01;
        if (d2 > 90000) continue;
        const f = 1000 / d2; a.vx += dx * f; a.vy += dy * f; b.vx -= dx * f; b.vy -= dy * f;
      }
      for (const e of edges) {
        const a = N[e.s], b = N[e.o], dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1;
        const L = e.k === "DEL_AV" ? 40 : e.k === "HENVISER_TIL" ? 170 : 75, f = (d - L) / d * (e.k === "DEL_AV" ? 0.08 : 0.04);
        a.vx += dx * f; a.vy += dy * f; b.vx -= dx * f; b.vy -= dy * f;
      }
      for (const n of nodes) { n.vx -= n.x * 0.0035; n.vy -= n.y * 0.0035; n.x += n.vx * k * 0.5; n.y += n.vy * k * 0.5; n.vx *= 0.6; n.vy *= 0.6; }
    }
  }

  // ---- the picture: pan, zoom and centre ---------------------------------------------------------------------------------
  function draw() {
    $("vp").setAttribute("transform", `translate(${T.x},${T.y}) scale(${T.s})`);
    $("graph").classList.toggle("far", T.s < 0.75);
    $("graph").style.setProperty("--k", Math.min(3.4, Math.max(1, 1 / T.s)).toFixed(2));
  }
  function move(to, smooth) {
    cancelAnimationFrame(anim);
    if (!smooth || still()) { T = to; draw(); return; }
    const from = { ...T }, t0 = performance.now();
    const step = now => { const p = Math.min(1, (now - t0) / 550), q = 1 - (1 - p) ** 3; T = { x: from.x + (to.x - from.x) * q, y: from.y + (to.y - from.y) * q, s: from.s + (to.s - from.s) * q }; draw(); if (p < 1) anim = requestAnimationFrame(step); };
    anim = requestAnimationFrame(step);
  }
  function centre() { const m = $("mid").getBoundingClientRect(), g = $("graph").getBoundingClientRect(); return { cx: m.left - g.left + m.width / 2, cy: m.top - g.top + m.height / 2, w: m.width, h: m.height }; }
  function focusOn(n, smooth = true) { const c = centre(), s = Math.max(T.s, 1.15); move({ x: c.cx - n.x * s, y: c.cy - n.y * s, s }, smooth); }
  function fit(smooth = true) {
    const v = nodes.filter(vis); if (!v.length) return;
    const xs = v.map(n => n.x), ys = v.map(n => n.y), c = centre();
    const w = Math.max(...xs) - Math.min(...xs) + 120, h = Math.max(...ys) - Math.min(...ys) + 120, s = Math.min(c.w / w, c.h / h, 2.2);
    move({ x: c.cx - s * (Math.max(...xs) + Math.min(...xs)) / 2, y: c.cy - s * (Math.max(...ys) + Math.min(...ys)) / 2, s }, smooth);
  }
  function zoom(f, px, py, smooth = true) { const c = centre(); px = px ?? c.cx; py = py ?? c.cy; const s = Math.min(6, Math.max(0.2, T.s * f)); move({ x: px - (px - T.x) * s / T.s, y: py - (py - T.y) * s / T.s, s }, smooth); }
  // How far each shown node is from the selected one, in links; farther ones fade.
  function depths(v) {
    const d = {}; if (!sel || !v.has(sel)) return d;
    d[sel] = 0; let front = [sel];
    for (let k = 1; k < 4 && front.length; k++) {
      const next = [];
      for (const x of front) for (const e of adj[x]) { if (!state.kinds[e.k]) continue; const o = other(e, x).id; if (v.has(o) && !(o in d)) { d[o] = k; next.push(o); } }
      front = next;
    }
    return d;
  }
  const radius = n => TYPES[n.t].r + Math.min(9, Math.sqrt(n.links) * 1.4);
  function label(n, on) {
    const s = n.t === "section" && on && N[sel] && N[sel].t !== "law" ? ((N[n.doc] || {}).name || "").split(" – ")[0] + " " + n.name : n.name;
    return s.length > 40 ? s.slice(0, 38) + "…" : s;
  }
  function renderGraph() {
    const v = new Set(nodes.filter(vis).map(n => n.id)), d = depths(v), on = !!sel && v.has(sel), level = id => on ? Math.min(d[id] ?? 3, 3) : 0;
    $("eg").replaceChildren(...shownEdges(v).map(e => {
      const a = N[e.s], b = N[e.o], hot = on && (e.s === sel || e.o === sel), far = Math.max(level(e.s), level(e.o));
      const mx = (a.x + b.x) / 2 - (b.y - a.y) * 0.12, my = (a.y + b.y) / 2 + (b.x - a.x) * 0.12;
      return svg("path", { class: "e " + e.k + (hot ? " hot" : "") + (!hot && far >= 2 ? " d" + far : ""), d: `M${a.x.toFixed(1)},${a.y.toFixed(1)}Q${mx.toFixed(1)},${my.toFixed(1)} ${b.x.toFixed(1)},${b.y.toFixed(1)}` });
    }));
    $("ng").replaceChildren(...[...v].sort((a, b) => level(b) - level(a)).map(id => {
      const n = N[id], k = level(id), r = radius(n) * (k >= 3 ? 0.8 : k === 2 ? 0.9 : 1);
      const named = on ? (k <= 1 || (k === 2 && n.t !== "section" && n.links > 6)) : n.t !== "section";
      return svg("g", { class: `nd d${k}` + (n.links > 8 || id === sel ? " hub" : ""), "data-id": id, transform: `translate(${n.x.toFixed(1)},${n.y.toFixed(1)})` },
        svg("g", { class: "mark" }, id === sel ? svg("circle", { class: "halo", r: (r + 3).toFixed(1) }) : null,   // what fades with the distance; the name beside it does not
        svg("ellipse", { class: "sh", cx: (r * 0.25).toFixed(1), cy: (r * 0.9).toFixed(1), rx: (r * 0.95).toFixed(1), ry: (r * 0.38).toFixed(1) }),
        svg("circle", { r: r.toFixed(1), fill: `url(#xpg-${n.t})` }), svg("circle", { r: r.toFixed(1), fill: "url(#xpg-dk)" }),
        svg("circle", { class: "rim", r: (r - 0.75).toFixed(1), style: "opacity:" + (id === sel ? 1 : 0.45) }),
        n.recent ? svg("circle", { class: "chgmark", cx: (r * 0.75).toFixed(1), cy: (-r * 0.75).toFixed(1), r: "3.5" }) : null),
        named ? svg("text", { class: id === sel ? "big" : "", x: (r + 5).toFixed(1), y: "4" }, label(n, on), n.unreviewed ? svg("tspan", { class: "draft" }, " · ikke validert") : null, n.t !== "section" && waits(n) ? svg("tspan", { class: "draft" }, " · " + waits(n).toLowerCase()) : null) : null);
    }));
    ring();
  }

  // ---- the keyboard in the graph: arrows move to a neighbour in that direction, Enter selects it ----------------------------
  const neighbours = n => [...new Set(adj[n.id].filter(e => state.kinds[e.k]).map(e => other(e, n.id)).filter(vis))];
  function ring() {
    const n = N[kcur];
    $("kg").replaceChildren(n && vis(n) ? svg("circle", { class: "kring", cx: n.x.toFixed(1), cy: n.y.toFixed(1), r: (radius(n) + 6).toFixed(1) }) : "");
  }
  function hint() {
    const n = N[kcur]; if (!n) return;
    const k = neighbours(n).length;
    $("khint").replaceChildren(el("b", {}, titleOf(n)), TYPES[n.t].one + (n.unreviewed ? " · Ikke validert" : "") + (waits(n) ? " · " + waits(n) : "") + ` · ${k} ${k === 1 ? "nabo" : "naboer"} i grafen` + (kcur === sel ? " · valgt" : " · Enter velger"),
      el("br"), el("span", { class: "xnote" }, "Piltaster: nabo i den retningen · Esc: tilbake til valgt"));
  }
  function step(dx, dy) {
    const n = N[kcur]; if (!n) return;
    let best = null, score = -2;
    for (const o of neighbours(n)) { const vx = o.x - n.x, vy = o.y - n.y, c = (vx * dx + vy * dy) / (Math.hypot(vx, vy) || 1); if (c > score) { score = c; best = o; } }
    if (!best || score <= -0.2) return;
    kcur = best.id; ring(); hint();
    const c = centre(), px = T.x + best.x * T.s, py = T.y + best.y * T.s;
    if (Math.abs(px - c.cx) > c.w * 0.35 || Math.abs(py - c.cy) > c.h * 0.35) focusOn(best);
  }

  // ---- the details on the right, with "Åpne" for the whole of a block ----------------------------------------------------
  const link = (n, k, dir) => adj[n.id].filter(e => e.k === k && (dir === "out" ? e.s === n.id : dir === "in" ? e.o === n.id : true)).map(e => ({ e, n: other(e, n.id) }));
  const list = (xs, extra, most) => [el("ul", {}, xs.slice(0, most || xs.length).map(x => go(x.n, extra && extra(x)))), most && xs.length > most ? el("p", { class: "xnote" }, `og ${xs.length - most} til`) : null];
  const figs = pairs => el("div", { class: "figs" }, pairs.map(([v, words]) => el("div", {}, el("b", {}, v ?? "–"), el("span", {}, words))));
  const kind = text => el("span", { class: "kind" }, text);
  function tableOf(ns) {
    return el("div", { class: "tw" }, el("table", {}, el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Navn"), el("th", { scope: "col" }, "Type"), el("th", { scope: "col", class: "num" }, "Koblinger"))),
      el("tbody", {}, ns.map(n => el("tr", {}, el("td", {}, el("button", { type: "button", class: "lnk", "data-go": n.id }, n.name), marks(n)), el("td", {}, TYPES[n.t].one), el("td", { class: "num" }, n.links))))));
  }
  function changeList(n) {
    return [el("ul", {}, n.changes.map(c => el("li", {}, `I kraft ${fmt(c.in_force)}, endret ved `, actLink(c), (c.sections ? ` · ${c.sections} paragrafer nevner endringen` : "")))),
      el("p", { class: "xnote" }, "Datoene er fra dokumentets hode i " + asOf + ".")];
  }
  function blocks(n) {
    const B = [];
    if (n.t === "service") {
      B.push({ h: "Om tjenesten", body: [el("p", {}, n.recipients || ""), el("p", { class: "kind" }, "Nivå: " + n.level + (n.kostra && n.kostra.length ? " · KOSTRA-funksjon " + n.kostra.join(", ") : "")), n.generated_by ? el("p", { class: "xnote" }, "Skrevet av KI (" + aiWrote([n]) + "). Ikke validert.") : null],
        full: () => [el("p", { class: "txt" }, n.recipients || ""), el("p", {}, "Nivå: " + n.level), el("p", {}, "KOSTRA-funksjoner: " + ((n.kostra || []).join(", ") || "ingen oppgitt"))] });
      const bs = link(n, "GRUNNLAG", "out");
      B.push({ h: `Bygger på ${bs.length} paragrafer`, body: list(bs, x => [" ", kind((ROLE[x.e.role] || x.e.role || "") + " · " + ((N[x.n.doc] || {}).name || ""))]),
        full: () => bs.map(x => [el("h3", {}, ((N[x.n.doc] || {}).name || "") + " " + x.n.name, " ", el("button", { type: "button", class: "btn xsmall", "data-go": x.n.id }, "Sentrer")),
          el("p", { class: "kind" }, "Rolle i tjenesten: " + (ROLE[x.e.role] || x.e.role || "")), el("p", { class: "txt" }, x.n.text + (x.n.text_cut ? " …" : ""))]) });
    }
    if (n.t === "section") {
      const law = N[n.doc], sv = link(n, "GRUNNLAG", "in"), rg = link(n, "HJEMLER", "in");
      B.push({ h: "Tall fra bygget", body: [figs([[n.referring, "dokumenter viser hit"], [n.regs, "forskrifter oppgir den som hjemmel"], [sv.length, "tjenester i utsnittet"]])] });
      B.push({ h: "Teksten", body: [el("p", {}, n.text.slice(0, 240) + (n.text.length > 240 || n.text_cut ? " …" : ""))],
        full: () => [el("p", { class: "kind" }, law ? law.full : ""), el("p", { class: "txt" }, n.text + (n.text_cut ? " …" : "")),
          n.text_cut ? el("p", { class: "xnote" }, "Utsnittet har de første 700 tegnene. ", el("a", { href: "#section/" + enc(n.id) }, "Les hele paragrafen")) : null] });
      if (sv.length) B.push({ h: `Tjenester som bygger på den (${sv.length})`, body: list(sv, x => draft(x.n)) });
      if (rg.length) B.push({ h: `Forskrifter med hjemmel her (${rg.length})`, body: list(rg, null, 6), full: () => [tableOf(rg.map(x => x.n))] });
      if (law) B.push({ h: "Loven", body: [el("ul", {}, go(law))] });
    }
    if (n.t === "law" || n.t === "forskrift") {
      B.push({ h: "Tall fra bygget", body: [figs([[n.sections, "paragrafer"], [n.referring, "dokumenter viser hit"], [n.regs, "forskrifter oppgir den som hjemmel"]]), n.from ? el("p", { class: "kind" }, "I kraft fra " + fmt(n.from)) : null] });
      if (n.changes.length) B.push({ h: "Siste endring", body: changeList(n) });
      const ss = link(n, "DEL_AV", "in"), basis = link(n, "HJEMLER", "out"), under = link(n, "HJEMLER", "in").filter(x => x.n.t === "forskrift");
      if (ss.length) B.push({ h: `Paragrafer i utsnittet (${ss.length})`, body: list(ss, null, 8), full: () => [tableOf(ss.map(x => x.n))] });
      if (basis.length) B.push({ h: `Gitt med hjemmel i (${basis.length})`, body: list(basis, x => x.n.doc ? [" ", kind((N[x.n.doc] || {}).name || "")] : null) });
      if (under.length) B.push({ h: `Forskrifter i utsnittet gitt med hjemmel her (${under.length})`, body: list(under, x => x.n.recent ? [" ", kind("nylig endret")] : null, 6), full: () => [tableOf(under.map(x => x.n))] });
      const to = link(n, "HENVISER_TIL", "out"), from = link(n, "HENVISER_TIL", "in"), count = x => [" ", kind(x.e.n + " lenker")];
      if (to.length || from.length) B.push({ h: "Henvisninger mellom lovene i utsnittet",
        body: [to.length ? [el("p", { class: "kind" }, "Viser til"), list(to, count)] : null, from.length ? [el("p", { class: "kind" }, "Vises til fra"), list(from, count)] : null] });
    }
    return B;
  }
  // The way to the source, first in every window and in the details (the owner's order, 22 Dec 2026): the law or the regulation itself
  // at Lovdata, by the address the build holds, and its page here. A section leads to the document it stands in.
  function sourceOf(n) {
    const d = n.t === "section" ? N[n.doc] : n, out = d && d.t !== "service" ? atLovdata({ kind: d.t, eli: d.eli }) : null;
    return el("div", { class: "xsrc" }, out ? out.children[0] : null, portalLink(n));
  }
  const hrefOf = a => String(a.act || "").replace(/^law:/, "lov/").replace(/^forskrift:/, "forskrift/");
  const actLink = a => announced(hrefOf(a), actName(a));
  function portalLink(n) {
    const [route, words] = n.t === "section" ? ["section", "paragrafen"] : n.t === "service" ? ["service-type", "tjenestetypen"] : ["document", "dokumentet"];
    return el("a", { href: "#" + route + "/" + enc(n.id) }, "Åpne " + words + " i Lovgraf");
  }
  function details(n) {
    blocksNow = blocks(n);
    const before = hist.slice(0, -1).slice(-4);
    $("det").replaceChildren(...[
      el("nav", { class: "xtrail", "aria-label": "Sist valgte" }, el("button", { type: "button", class: "btn xsmall", id: "xp-back", disabled: hist.length < 2 }, "← Tilbake"),
        before.map((id, i) => [i ? el("span", { class: "sep", "aria-hidden": "true" }, "›") : null, el("button", { type: "button", class: "lnk", "data-go": id, title: titleOf(N[id]) }, N[id].name)])),
      el("span", { class: "kind" }, dot(n.t), " " + TYPES[n.t].one), marks(n),
      el("h3", {}, titleOf(n)), sourceOf(n),
      n.unreviewed ? el("p", { class: "xnote" }, "Utkast til tjenestetype laget av en AI-sesjon. Ingen jurist har vurdert det.") : null,
      blocksNow.map((b, i) => el("div", { class: "xblock" }, el("div", { class: "hd" }, el("h2", {}, b.h), b.full ? el("button", { type: "button", class: "btn xsmall", "data-open": i }, "Åpne") : null), b.body)),
      el("p", { class: "xnote" }, "Id: " + n.id)].flat(4).filter(Boolean));
  }
  const aboutOf = v => [v.about, v.link ? [" ", el("a", { href: v.link[0] }, v.link[1]), "."] : null];
  function aboutView(aspect) {
    const v = VIEWS[aspect];
    $("det").replaceChildren(el("h3", {}, v.name), el("p", {}, aboutOf(v)), el("p", { class: "xnote" }, "Klikk på et punkt i grafen for å se detaljene."));
  }

  // ---- the window over the graph ----------------------------------------------------------------------------------------
  let opener = null;
  function modal(heading, content, id) {
    opener = document.activeElement;
    $("mtitle").textContent = heading; $("mbody").replaceChildren(...[content].flat(4).filter(Boolean));
    modalFor = id && N[id] ? id : null; $("mcentre").hidden = !modalFor;
    $("modal").classList.add("open"); (modalFor ? $("mcentre") : $("mclose")).focus();
  }
  function closeModal() { if (!$("modal").classList.contains("open")) return; $("modal").classList.remove("open"); if (opener && opener.isConnected) opener.focus(); }
  function openNews(x) {
    const n = N[x.doc], basis = link(n, "HJEMLER", "out");
    modal(x.name, [el("p", { class: "kind" }, TYPES[n.t].one + " · " + (n.full || "")), sourceOf(n),
      figs([[fmt(x.in_force), "endringen gjelder fra"], [fmt(x.date), "dato for " + (x.kind === "law" ? "endringsloven" : "endringsforskriften")], [x.sections ?? 0, "paragrafer nevner endringen"]]),
      el("p", {}, "Endret ved ", N[x.act] ? el("button", { type: "button", class: "lnk", "data-go": x.act }, actName(x)) : actLink(x), !N[x.act] && announcedAt(hrefOf(x)) ? " (slik den ble kunngjort i Norsk Lovtidend)." : "."),
      basis.length ? [el("h2", {}, "Gitt med hjemmel i"), list(basis)] : null,
      el("p", { class: "xnote" }, "Datoene er fra dokumentets hode i " + asOf + ", ikke fra når filene ble lest.")], x.doc);
  }
  function about() {
    const sources = [...new Set((body.provenance || []).map(p => p.attribution + " Lisens: " + (p.licence || "ikke oppgitt").replace(/\s*\(.*\)$/, "") + (p.licence_verified ? "" : " (ikke bekreftet av prosjektet)")))];
    modal("Om utsnittet", [(body.caveats_nb || []).map(c => el("p", {}, c)), el("h2", {}, "Kilder"), el("ul", {}, sources.map(s => el("li", {}, s))), el("p", { class: "xnote" }, "Bygg " + body.build.id + ".")]);
  }

  // ---- the table along the bottom ---------------------------------------------------------------------------------------
  const value = (n, c) => c === "type" ? TYPES[n.t].one : n[c];
  const shown = (n, c) => (c === "from" || c === "changed") && n[c] ? fmt(n[c]) : value(n, c);
  const colsNow = () => COLS.filter(c => state.cols.includes(c.key));
  const width = c => state.cw[c.key] || c.width;
  function renderTable() {
    const C = colsNow(), [sc, sd] = state.sort;
    const rows = nodes.filter(vis).filter(n => C.every(c => { const f = (state.tf[c.key] || "").toLowerCase(); return !f || String(shown(n, c.key) ?? "").toLowerCase().includes(f); }));
    rows.sort((a, b) => { const x = value(a, sc), y = value(b, sc); return (typeof x === "number" || typeof y === "number") ? ((x ?? -1) - (y ?? -1)) * sd : String(x ?? "").localeCompare(String(y ?? ""), "nb") * sd; });
    $("cg").replaceChildren(el("col", { style: "width:52px" }), ...C.map(c => el("col", { style: `width:${width(c)}px` })));
    $("table").style.width = 52 + C.reduce((s, c) => s + width(c), 0) + "px";
    $("table").tHead.replaceChildren(
      el("tr", {}, el("th", { scope: "col" }, el("span", { class: "xnote" }, "Velg")), C.map(c => el("th", { scope: "col", class: c.num ? "num" : null, "aria-sort": sc === c.key ? (sd > 0 ? "ascending" : "descending") : null },
        el("button", { type: "button", "data-sort": c.key, title: c.label }, c.label + (sc === c.key ? (sd > 0 ? " ▲" : " ▼") : "")), el("span", { class: "cr", "data-cr": c.key, "aria-hidden": "true" })))),
      el("tr", {}, el("td", {}), C.map(c => el("td", {}, el("input", { "data-tf": c.key, value: state.tf[c.key] || "", "aria-label": "Filtrer " + c.label, placeholder: "Filtrer" })))));
    $("table").tBodies[0].replaceChildren(...rows.map(n => el("tr", { "data-row": n.id, class: n.id === sel ? "sel" : null },
      el("td", {}, el("input", { type: "checkbox", "data-ck": n.id, "aria-label": "Velg " + n.name, checked: checked.has(n.id) })),
      C.map(c => el("td", { class: c.num ? "num" : null }, c.key === "name" ? [el("button", { type: "button", class: "lnk", "data-go": n.id }, n.name), marks(n)] : shown(n, c.key) ?? "")))));
    $("tcount").textContent = `${rows.length} av ${nodes.length} i utsnittet`;
    $("colmenu").replaceChildren(...COLS.map(c => el("label", { class: "chk" }, el("input", { type: "checkbox", "data-col": c.key, checked: state.cols.includes(c.key) }), c.label)));
    $("only").textContent = state.only ? "Vis alle igjen" : "Vis bare valgte i grafen";
    tableRows = rows;
  }
  const markRow = () => root.querySelectorAll("tr[data-row]").forEach(r => r.classList.toggle("sel", r.dataset.row === sel));
  function picked() { const rs = tableRows.filter(n => checked.has(n.id)); if (!rs.length) $("tmsg").textContent = "Velg rader først."; return rs; }
  async function copy() {
    const C = colsNow(), rs = picked(); if (!rs.length) return;
    const text = [[...C.map(c => c.label), "Merknad"].join("\t"), ...rs.map(n => [...C.map(c => shown(n, c.key) ?? ""), remarks(n)].join("\t"))].join("\n");
    try { await navigator.clipboard.writeText(text); $("tmsg").textContent = `${rs.length} rader kopiert`; } catch (e) { $("tmsg").textContent = "Kopiering ble ikke tillatt her."; }
  }
  function download() {  // made in the browser from the rows on screen; nothing is sent
    const C = colsNow(), rs = picked(); if (!rs.length) return;
    const q = v => { v = String(v ?? ""); return /[";\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };
    const text = "\ufeff" + [[...C.map(c => c.label), "Merknad", "Kilde"], ...rs.map(n => [...C.map(c => shown(n, c.key)), remarks(n), asOf])].map(r => r.map(q).join(";")).join("\r\n");
    const a = el("a", { href: URL.createObjectURL(new Blob([text], { type: "text/csv;charset=utf-8" })), download: "lovgraf-utvalg.csv" });
    document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    $("tmsg").textContent = `${rs.length} rader lastet ned`;
  }

  // ---- the left panel: the view chosen, and its fine-tuning ---------------------------------------------------------------
  function viewPanel() {
    const v = VIEWS[state.aspect], d = defaults(state.aspect);
    root.querySelectorAll("[name=xp-view]").forEach(i => { i.checked = i.value === state.aspect; });
    root.querySelectorAll("[data-t]").forEach(i => { i.checked = !!state.types[i.dataset.t]; i.closest("label").hidden = !v.types.includes(i.dataset.t); });
    root.querySelectorAll("[data-k]").forEach(i => { i.checked = !!state.kinds[i.dataset.k]; i.closest("label").hidden = !v.kinds.includes(i.dataset.k); });
    root.querySelectorAll("[data-l]").forEach(i => { i.checked = !!state.levels[i.dataset.l]; });
    $("levelsbox").hidden = !v.types.includes("service");
    // The counts say how many of each would show in this view with that box ticked.
    const count = (group, key, test) => { const was = state[group][key]; state[group][key] = 1; const c = nodes.filter(n => test(n) && vis(n)).length; state[group][key] = was; return c; };
    root.querySelectorAll("[data-t]").forEach(i => { i.closest("label").querySelector(".n").textContent = count("types", i.dataset.t, n => n.t === i.dataset.t); });
    root.querySelectorAll("[data-l]").forEach(i => { i.closest("label").querySelector(".n").textContent = count("levels", i.dataset.l, n => n.t === "service" && n.level === i.dataset.l); });
    const changed = ["types", "kinds", "levels"].reduce((c, g) => c + Object.keys(d[g]).filter(k => !!state[g][k] !== !!d[g][k]).length, 0);
    $("finen").textContent = changed ? `· ${changed} endret` : "";
    const box = $("svcbox");
    if (state.aspect !== "service") box.replaceChildren();
    else {
      if (!box.firstChild) {
        const services = nodes.filter(n => n.t === "service").sort((a, b) => a.name.localeCompare(b.name, "nb"));
        box.append(el("label", { class: "xnote", for: "xp-svc" }, "Velg én tjeneste (valgfritt)"),
          el("select", { id: "xp-svc" }, el("option", { value: "" }, "Alle tjenester"), services.map(s => el("option", { value: s.id }, s.name + (s.unreviewed ? " (ikke validert)" : "")))));
      }
      $("svc").value = state.svc || "";
    }
    const v2 = new Set(nodes.filter(vis).map(n => n.id));
    $("vcount").textContent = `Viser ${v2.size} av ${nodes.length} punkter og ${shownEdges(v2).length} koblinger.`;
  }
  function apply(refit = true) {
    viewPanel(); renderGraph(); renderTable(); save();
    if (refit) { if (sel && vis(N[sel])) focusOn(N[sel]); else fit(); }
  }
  function setView(aspect, quiet) {
    state.aspect = aspect; state.only = null; if (aspect !== "service") state.svc = "";
    Object.assign(state, defaults(aspect));
    if (quiet) return;
    sel = null; state.sel = null; apply(false); fit(); aboutView(aspect);
  }
  function select(id, smooth = true, back = false) {
    const n = N[id]; if (!n) return;
    sel = id; state.sel = id; kcur = id;
    if (!back) { hist = hist.filter(x => x !== id); hist.push(id); if (hist.length > 12) hist.shift(); }
    if (!vis(n)) { setView("all", true); apply(false); }
    renderGraph(); focusOn(n, smooth); details(n); markRow(); save();
  }

  // ---- sizes and saved views, kept in this browser only --------------------------------------------------------------------
  function sizes() { const s = root.style; s.setProperty("--lw", state.lw + "px"); s.setProperty("--rw", state.rw + "px"); s.setProperty("--th", state.th + "vh");
    for (const [id, key] of [["rzl", "lw"], ["rzr", "rw"], ["rzt", "th"]]) if ($(id)) $(id).setAttribute("aria-valuenow", Math.round(state[key])); }
  function save() { const s = store.get(); s.cur = state; store.set(s); }
  function renderSaved() {
    const views = store.get().views || {}, names = Object.keys(views);
    $("saved").replaceChildren(...(names.length ? names.map(k => el("span", { class: "one" }, el("button", { type: "button", class: "btn xsmall", "data-view": k }, k),
      el("button", { type: "button", class: "btn xsmall", "data-del": k, "aria-label": "Slett " + k }, "×"))) : [el("span", { class: "xnote" }, "Ingen lagrede visninger ennå.")]));
  }
  function restore(saved) {
    state = Object.assign(fresh(), JSON.parse(JSON.stringify(saved || {})));
    if (!VIEWS[state.aspect]) state.aspect = "all";
    const d = defaults(state.aspect);
    for (const g of ["types", "kinds"]) for (const k of Object.keys(d[g])) if (!(k in state[g])) state[g][k] = d[g][k];
    for (const l of new Set(nodes.filter(n => n.level).map(n => n.level))) if (!(l in state.levels)) state.levels[l] = !VIEWS[state.aspect].levels || VIEWS[state.aspect].levels(l) ? 1 : 0;
  }
  function drag(handle, moveTo) {
    handle.addEventListener("pointerdown", e => {
      e.preventDefault(); handle.setPointerCapture(e.pointerId); handle.classList.add("on");
      const mv = ev => { moveTo(ev); sizes(); };
      const up = () => { handle.removeEventListener("pointermove", mv); handle.removeEventListener("pointerup", up); handle.classList.remove("on"); save(); if (sel) focusOn(N[sel], false); };
      handle.addEventListener("pointermove", mv); handle.addEventListener("pointerup", up);
    });
  }
  function keysize(handle, key, stepBy, min, max) {
    handle.addEventListener("keydown", e => {
      const d = { ArrowLeft: -stepBy, ArrowRight: stepBy, ArrowUp: -stepBy, ArrowDown: stepBy }[e.key]; if (d === undefined) return;
      e.preventDefault(); state[key] = Math.min(max, Math.max(min, state[key] + (key === "lw" ? d : -d))); sizes(); save();
    });
  }

  // The two pictures of the law graph: this one, a slice with the links between its points, and the pyramid with everything (issue #497).
  const PICTURES = [["utforsk", "Graf"], ["utforsk/pyramide", "Pyramide"]];
  const pictures = now => el("nav", { class: "pictures", "aria-label": "Velg bilde" }, PICTURES.map(([at, words]) => el("a", { href: "#" + at, "aria-current": at === now ? "page" : null }, words)));

  // ---- the view's own elements ------------------------------------------------------------------------------------------
  function shell() {
    const check = (attr, key, words, colour, n) => el("label", { class: "chk" }, el("input", { type: "checkbox", [attr]: key }), colour ? dot(colour) : null, words, el("span", { class: "n" }, n ?? ""));
    const levels = [...new Set(nodes.filter(n => n.level).map(n => n.level))];
    const option = (key, v) => el("label", { class: "opt" }, el("input", { type: "radio", name: "xp-view", value: key }),
      el("span", {}, el("b", {}, v.name), el("small", {}, aboutOf(v))));
    const button = (id, words, cls) => el("button", { type: "button", class: cls || "btn xsmall", id: "xp-" + id }, words);
    const graph = svg("svg", { id: "xp-graph", tabindex: "0", role: "application", "aria-roledescription": "graf",
      "aria-label": "Lovgrafen. Piltastene flytter til et nabopunkt, Enter velger det, Escape går tilbake til det valgte. Tabellen nederst har de samme punktene." },
      svg("defs", { id: "xp-defs" }, ALL_TYPES.map(t => svg("radialGradient", { id: "xpg-" + t, cx: "35%", cy: "30%", r: "75%" },
        svg("stop", { offset: "0", style: "stop-color:#fff;stop-opacity:.85" }), svg("stop", { offset: ".3", style: `stop-color:var(${TYPES[t].colour})` }), svg("stop", { offset: "1", style: `stop-color:var(${TYPES[t].colour})` }))),
        svg("radialGradient", { id: "xpg-dk", cx: "50%", cy: "50%", r: "50%" }, svg("stop", { offset: ".55", style: "stop-color:#000;stop-opacity:0" }), svg("stop", { offset: "1", style: "stop-color:#000;stop-opacity:.3" }))),
      svg("g", { id: "xp-vp" }, svg("g", { id: "xp-eg" }), svg("g", { id: "xp-ng" }), svg("g", { id: "xp-kg" })));
    const ticks = news.map((x, i) => el("button", { type: "button", "data-news": i }, el("span", { class: "k" }, TYPES[x.t].one), x.name, el("small", {}, `i kraft ${fmt(x.in_force)} · endret ved ${actName(x)}`)));
    root.replaceChildren(
      el("div", { id: "xp-app" },
        el("div", { class: "news", role: "region", "aria-label": "Siste endringer" },
          el("b", {}, "Siste endringer ", el("small", {}, "fra " + asOf)),
          el("div", { class: "tick", id: "xp-tick" }, el("div", {}, ticks, ticks.map(t => { const c = t.cloneNode(true); c.setAttribute("aria-hidden", "true"); c.tabIndex = -1; return c; }))),
          button("hear", "Høringer", "hear"), button("tema", "", "hear"), el("a", { class: "close", href: "#" }, "Lukk Utforsk")),
        el("aside", { id: "xp-left", class: "xcard", "aria-label": "Søk og filter" },
          el("h1", { id: "xp-title", tabindex: "-1" }, "Utforsk lovgrafen"),
          el("label", { for: "xp-q", class: "xnote" }, "Søk i tjenester, lover, forskrifter og paragrafer"),
          el("input", { id: "xp-q", type: "search", autocomplete: "off", placeholder: "F.eks. barnehage eller § 3-2" }), el("ul", { class: "sug", id: "xp-sug" }),
          el("fieldset", { class: "views", id: "xp-views" }, el("legend", {}, "Hva vil du se?"),
            el("p", { class: "grp" }, "Tema"), ["all", "basis", "refs", "changes"].map(k => option(k, VIEWS[k])),
            el("p", { class: "grp" }, "Perspektiv"), option("service", VIEWS.service), el("div", { class: "xsub", id: "xp-svcbox" }), option("kommune", VIEWS.kommune),
            el("label", { class: "opt off" }, el("input", { type: "radio", name: "xp-view", value: "storting", disabled: true }),
              el("span", {}, el("b", {}, "Stortinget ", el("span", { class: "badge" }, "Ikke med ennå")),
                el("small", {}, "Stortingets saker er ikke med i Utforsk ennå. Lovvedtakene står under ", el("a", { href: "#law-decisions" }, "Stortingets lovvedtak"), ".")))),
          el("p", { class: "xnote", id: "xp-vcount", role: "status" }),
          el("details", { class: "fine", id: "xp-fine" }, el("summary", {}, "Finjuster visningen ", el("span", { class: "n", id: "xp-finen" })),
            el("h2", {}, "Typer"), el("div", { id: "xp-types" }, ALL_TYPES.map(t => check("data-t", t, TYPES[t].many, t))),
            el("div", { id: "xp-levelsbox" }, el("h2", {}, "Forvaltningsnivå"), el("div", { id: "xp-levels" }, levels.map(l => check("data-l", l, l[0].toUpperCase() + l.slice(1))))),
            el("div", { id: "xp-kindsbox" }, el("h2", {}, "Koblinger"), el("div", { id: "xp-kinds" }, ALL_KINDS.map(k => check("data-k", k, KINDS[k], null, edges.filter(e => e.k === k).length)))),
            button("finereset", "Tilbake til standard for visningen", "lnk")),
          el("h2", {}, "Mine visninger"), el("div", { class: "saved", id: "xp-saved" }),
          el("div", { class: "saverow" }, el("input", { id: "xp-vname", type: "search", placeholder: "Navn på visningen", "aria-label": "Navn på visningen" }), button("save", "Lagre", "btn pri")),
          el("p", { class: "xnote" }, "Visninger og størrelser lagres bare i denne nettleseren. ", button("reset", "Nullstill", "lnk")),
          el("p", { class: "xnote" }, button("about", "Om utsnittet og kildene", "lnk"), " · ", el("a", { href: "#feedback" }, "Si fra"))),
        el("section", { id: "xp-mid", "aria-label": "Graf" }, pictures("utforsk"), el("div", { id: "xp-khint", role: "status", "aria-live": "polite" }), graph,
          el("div", { class: "zoom" }, button("zin", "+", "btn"), button("zout", "−", "btn"), button("fit", "Vis alt", "btn"))),
        el("section", { id: "xp-pyramid", "aria-labelledby": "xp-ptitle" },
          el("div", { class: "phead" }, el("h1", { id: "xp-ptitle", tabindex: "-1" }, "Lovpyramiden"), pictures("utforsk/pyramide")), el("div", { id: "xp-pbody" })),
        el("aside", { id: "xp-right", class: "xcard", "aria-label": "Detaljer", "aria-live": "polite" }, el("div", { id: "xp-det" })),
        el("section", { id: "xp-tbl", class: "xcard", "aria-label": "Tabell" },
          el("div", { class: "tbar" }, el("b", { id: "xp-tcount" }), button("selall", "Velg alle"), button("only", "Vis bare valgte i grafen"), button("copy", "Kopier valgte som tabell"),
            button("csv", "Last ned valgte som CSV"), el("div", { class: "cols", id: "xp-cols" }, el("button", { type: "button", class: "btn xsmall", id: "xp-colbtn", "aria-expanded": "false" }, "Kolonner"), el("div", { class: "menu", id: "xp-colmenu" })),
            el("span", { class: "xnote", id: "xp-tmsg", role: "status" })),
          el("div", { class: "tw" }, el("table", { id: "xp-table" }, el("colgroup", { id: "xp-cg" }), el("thead"), el("tbody"))))),
      el("div", { class: "rz", id: "xp-rzl", role: "separator", "aria-label": "Endre bredden på søkepanelet", "aria-valuemin": "220", "aria-valuemax": "560", "aria-orientation": "vertical", tabindex: "0" }),
      el("div", { class: "rz", id: "xp-rzr", role: "separator", "aria-label": "Endre bredden på detaljpanelet", "aria-valuemin": "260", "aria-valuemax": "700", "aria-orientation": "vertical", tabindex: "0" }),
      el("div", { class: "rz", id: "xp-rzt", role: "separator", "aria-label": "Endre høyden på tabellen", "aria-valuemin": "10", "aria-valuemax": "75", "aria-orientation": "horizontal", tabindex: "0" }),
      el("div", { id: "xp-modal" }, el("div", { class: "dlg", role: "dialog", "aria-modal": "true", "aria-labelledby": "xp-mtitle" },
        el("header", {}, el("h3", { id: "xp-mtitle" }), button("mcentre", "Sentrer grafen her", "btn pri"), button("mclose", "Lukk", "btn")), el("div", { id: "xp-mbody" }))));
  }

  // ---- what the reader does ---------------------------------------------------------------------------------------------
  function bind() {
    const graph = $("graph");
    root.addEventListener("click", e => {
      const t = e.target.closest("button"); if (!t || !root.contains(t)) return;
      if (t.id === "xp-back") { if (hist.length > 1) { hist.pop(); select(hist[hist.length - 1], true, true); } return; }
      if (t.dataset.go) { closeModal(); select(t.dataset.go); return; }
      if (t.dataset.open) { const b = blocksNow[+t.dataset.open]; modal(titleOf(N[sel]) + " — " + b.h, [sourceOf(N[sel]), b.full()], sel); return; }
      if (t.dataset.sort) { const c = t.dataset.sort; state.sort = [c, state.sort[0] === c ? -state.sort[1] : (COLS.find(x => x.key === c).num ? -1 : 1)]; renderTable(); save(); return; }
      if (t.dataset.news) { openNews(news[+t.dataset.news]); return; }
      if (t.dataset.view) { const v = (store.get().views || {})[t.dataset.view]; if (v) { restore(v); sizes(); apply(false); if (state.sel && N[state.sel]) select(state.sel); else fit(); } return; }
      if (t.dataset.del) { const s = store.get(); delete (s.views || {})[t.dataset.del]; store.set(s); renderSaved(); }
    });
    $("ng").addEventListener("click", e => { const g = e.target.closest("[data-id]"); if (g && !moved) select(g.dataset.id); });
    $("views").addEventListener("change", e => { if (e.target.name === "xp-view") setView(e.target.value); });
    root.addEventListener("change", e => {
      const t = e.target;
      if (t.id === "xp-svc") { state.svc = t.value; state.only = null; apply(false); if (state.svc) select(state.svc); else fit(); return; }
      if (t.dataset.t) { state.types[t.dataset.t] = t.checked ? 1 : 0; apply(); }
      if (t.dataset.l) { state.levels[t.dataset.l] = t.checked ? 1 : 0; apply(); }
      if (t.dataset.k) { state.kinds[t.dataset.k] = t.checked ? 1 : 0; apply(false); }
      if (t.dataset.col) { state.cols = COLS.map(c => c.key).filter(c => c === t.dataset.col ? t.checked : state.cols.includes(c)); renderTable(); save(); }
      if (t.dataset.ck) { if (t.checked) checked.add(t.dataset.ck); else checked.delete(t.dataset.ck); $("tmsg").textContent = `${checked.size} valgt`; }
    });
    root.addEventListener("input", e => {
      const t = e.target; if (t.dataset.tf === undefined) return;
      state.tf[t.dataset.tf] = t.value; const at = t.selectionStart, key = t.dataset.tf;
      renderTable(); const again = root.querySelector(`[data-tf="${key}"]`); again.focus(); again.setSelectionRange(at, at); save();
    });
    $("q").addEventListener("input", () => {
      const q = $("q").value.trim().toLowerCase();
      if (q.length < 2) { $("sug").replaceChildren(); return; }
      const hits = nodes.filter(n => (n.name + " " + (n.full || "") + " " + (n.law || "")).toLowerCase().includes(q)).slice(0, 12);
      $("sug").replaceChildren(...(hits.length ? hits.map(n => el("li", {}, el("button", { type: "button", "data-go": n.id }, dot(n.t), n.t === "section" ? n.law + " " + n.name : n.name, waits(n) ? " · " + waits(n) : null)))
        : [el("li", { class: "xnote" }, "Ingen treff i utsnittet.")]));
    });
    $("save").addEventListener("click", () => {
      const s = store.get(); s.views = s.views || {};
      const name = $("vname").value.trim() || "Visning " + (Object.keys(s.views).length + 1);
      s.views[name] = JSON.parse(JSON.stringify(state)); store.set(s); $("vname").value = ""; renderSaved();
    });
    $("reset").addEventListener("click", () => { const views = store.get().views; restore(null); store.set({ views }); sizes(); apply(false); fit(); });
    $("finereset").addEventListener("click", () => { Object.assign(state, defaults(state.aspect)); apply(); });
    $("selall").addEventListener("click", () => { const all = tableRows.every(n => checked.has(n.id)); tableRows.forEach(n => all ? checked.delete(n.id) : checked.add(n.id)); $("tmsg").textContent = `${checked.size} valgt`; renderTable(); });
    $("only").addEventListener("click", () => { if (state.only) state.only = null; else { if (!checked.size) { $("tmsg").textContent = "Velg rader først."; return; } state.only = [...checked]; } apply(false); fit(); });
    $("copy").addEventListener("click", copy);
    $("csv").addEventListener("click", download);
    $("colbtn").addEventListener("click", () => { const open = $("cols").classList.toggle("open"); $("colbtn").setAttribute("aria-expanded", open); });
    $("mclose").addEventListener("click", closeModal);
    $("mcentre").addEventListener("click", () => { const id = modalFor; closeModal(); if (id) select(id); });
    $("modal").addEventListener("click", e => { if (e.target === $("modal")) closeModal(); });
    $("about").addEventListener("click", about);
    // Day and night (issue #316): the header's button lies under this view, so the strip has one of its own. It presses the
    // header's, so there is one choice and one place that keeps it.
    {
      const own = $("tema"), main = document.getElementById("tema");
      const say = () => { const dark = theme.dark(); own.textContent = dark ? "☀ Dag" : "☾ Natt"; own.setAttribute("aria-pressed", String(dark)); own.setAttribute("aria-label", dark ? "Dag: bytt til dagvisning" : "Natt: bytt til nattvisning"); };
      own.addEventListener("click", () => { theme.choose(main); say(); });
      say();
    }
    // A change in the strip that has focus is brought wholly into the strip: the browser leaves one that shows a sliver at the edge.
    root.querySelector(".tick").addEventListener("focusin", e => e.target.scrollIntoView({ block: "nearest", inline: "nearest" }));
    $("hear").addEventListener("click", () => { location.hash = "horinger"; });
    root.addEventListener("keydown", e => { if (e.key === "Escape" && $("modal").classList.contains("open")) { e.stopPropagation(); closeModal(); } });
    $("zin").addEventListener("click", () => zoom(1.3));
    $("zout").addEventListener("click", () => zoom(1 / 1.3));
    $("fit").addEventListener("click", () => fit());
    graph.addEventListener("wheel", e => { e.preventDefault(); const g = graph.getBoundingClientRect(); zoom(e.deltaY < 0 ? 1.15 : 1 / 1.15, e.clientX - g.left, e.clientY - g.top, false); }, { passive: false });
    let down = null;
    graph.addEventListener("pointerdown", e => { down = { x: e.clientX, y: e.clientY, t: { ...T } }; moved = false; graph.classList.add("drag"); });
    window.addEventListener("pointermove", e => { if (!down) return; const dx = e.clientX - down.x, dy = e.clientY - down.y; if (Math.abs(dx) + Math.abs(dy) > 4) moved = true; if (moved) move({ x: down.t.x + dx, y: down.t.y + dy, s: T.s }); });
    window.addEventListener("pointerup", () => { down = null; graph.classList.remove("drag"); setTimeout(() => { moved = false; }, 0); });
    window.addEventListener("resize", () => { if (!root.hidden && sel) focusOn(N[sel], false); });
    graph.addEventListener("focus", () => { if (!kcur || !N[kcur] || !vis(N[kcur])) kcur = sel && vis(N[sel]) ? sel : (nodes.find(vis) || {}).id; ring(); hint(); });
    graph.addEventListener("keydown", e => {
      const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
      if (d) { e.preventDefault(); step(...d); return; }
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); if (kcur) { select(kcur); ring(); hint(); } return; }
      if (e.key === "Escape" && sel) { kcur = sel; focusOn(N[sel]); ring(); hint(); return; }
      if (e.key === "+" || e.key === "=") zoom(1.3);
      if (e.key === "-") zoom(1 / 1.3);
    });
    drag($("rzl"), e => { state.lw = Math.min(560, Math.max(220, e.clientX)); });
    drag($("rzr"), e => { state.rw = Math.min(700, Math.max(260, innerWidth - e.clientX)); });
    drag($("rzt"), e => { state.th = Math.min(75, Math.max(10, (innerHeight - e.clientY) / innerHeight * 100)); });
    keysize($("rzl"), "lw", 20, 220, 560); keysize($("rzr"), "rw", 20, 260, 700); keysize($("rzt"), "th", 3, 10, 75);
    $("table").addEventListener("pointerdown", e => {
      const h = e.target.closest("[data-cr]"); if (!h) return;
      e.preventDefault();
      const key = h.dataset.cr, x0 = e.clientX, w0 = width(COLS.find(c => c.key === key));
      h.setPointerCapture(e.pointerId); h.classList.add("on");
      const mv = ev => { state.cw[key] = Math.max(60, Math.round(w0 + ev.clientX - x0)); const C = colsNow(); $("cg").children[C.findIndex(c => c.key === key) + 1].style.width = state.cw[key] + "px"; $("table").style.width = 52 + C.reduce((s, c) => s + width(c), 0) + "px"; };
      const up = () => { h.removeEventListener("pointermove", mv); h.removeEventListener("pointerup", up); save(); renderTable(); };
      h.addEventListener("pointermove", mv); h.addEventListener("pointerup", up);
    });
  }

  function boot(answer) {
    read(answer);
    layout();
    restore(store.get().cur);
    shell(); sizes(); bind(); apply(false); renderSaved();
    const start = state.sel && N[state.sel] ? state.sel : N["service_type:grunnskoleopplaering"] ? "service_type:grunnskoleopplaering" : (nodes[0] || {}).id;
    if (start) select(start, false);
  }
  function open(picture) {
    const pyramid = picture === "pyramide";
    if (!root) {
      root = el("div", { id: "xp", role: "region", "aria-label": "Utforsk lovgrafen" }, el("h1", { id: "xp-title", tabindex: "-1" }, "Utforsk lovgrafen"), el("p", { class: "xnote" }, "Henter …"));
      document.body.append(root);
      ready = api("/explore").then(boot).catch(error => {
        root.replaceChildren(el("div", { class: "xfail" }, el("h1", { id: "xp-title", tabindex: "-1" }, "Utforsk lovgrafen"),
          el("p", { class: "error", role: "alert" }, "Det gikk ikke å hente utsnittet: " + error.message), el("p", {}, el("a", { class: "close", href: "#" }, "Tilbake til forsiden"))));
      });
    }
    const opened = root.hidden || !pageTitle, changed = root.classList.contains("pyramid") !== pyramid;
    if (opened) pageTitle = document.title;
    document.title = (pyramid ? "Lovpyramiden" : "Utforsk lovgrafen") + " – Lovgraf Norge";
    root.classList.toggle("pyramid", pyramid);
    if (opened) {
      root.hidden = false;
      for (const node of document.body.children) if (node !== root) node.inert = true;  // the page under the view is out of reach until it closes
      document.documentElement.style.overflow = "hidden";
    }
    if (opened || changed) {
      ready.then(() => {
        if (root.hidden || root.classList.contains("pyramid") !== pyramid) return;  // the reader has gone on while it was fetched
        if (pyramid && $("pyramid")) { pyramidView.open($("pyramid")); $("ptitle").focus({ preventScroll: true }); return; }
        if (sel && N[sel] && vis(N[sel])) focusOn(N[sel], false); else if (nodes.length) fit(false);
        const heading = document.getElementById("xp-title"); if (heading) heading.focus({ preventScroll: true });  // the keyboard and a screen reader start at its top
      });
    }
    return ready;
  }
  function close() {
    if (!root || root.hidden) return;
    root.hidden = true;
    for (const node of document.body.children) node.inert = false;
    document.documentElement.style.overflow = "";
    if (pageTitle) document.title = pageTitle;
  }
  return { open, close };
})();
