// ---- three ways to see the country round the pyramid -----------------------------------------------------------------------
// The owner's three perspectives (26 December 2026): what we have, how people fare, and what we live by. With one of them on,
// its themes stand beside the pyramid, each with SSB's newest figure and how it has moved, and lines to the laws that carry it.
// The figures are read when the portal is built (ogl_publish.perspectives). Which laws belong to a theme, and what stands out,
// is a language model's reading, made before the build, and is marked wherever it is shown. Nothing is scored or ranked.
const pyramidPerspectives = (() => {
  const count = n => n.toLocaleString("nb-NO"), TURN = Math.PI * 2;
  let data = null, themes = [], nodes = [], boxes = [];
  function read(found, all) {
    data = found; nodes = all; boxes = [];
    themes = found ? found.list.flatMap((p, i) => p.themes.map(t => ({ ...t, of: i, ties: [] }))) : [];
    for (const [theme, node, section, number, words] of found ? found.ties : []) themes[theme].ties.push({ node, n: nodes[node], section, number, words });
  }
  const places = () => data ? data.list : [], at = id => places().findIndex(p => p.id === id), themesOf = view => themes.filter(t => t.of === view);
  const nodesOf = (view, theme) => new Set((theme >= 0 ? [themes[theme]] : themesOf(view)).flatMap(t => t.ties.map(tie => tie.node)));

  // ---- a figure ------------------------------------------------------------------------------------------------------------
  const newest = f => Object.keys(f.years).filter(y => !f.projected.includes(y)).sort().at(-1);
  const said = (f, year) => f.years[year || newest(f)].toLocaleString("nb-NO", { minimumFractionDigits: f.decimals, maximumFractionDigits: f.decimals }).replace("-", "−") + (f.unit ? "\u00a0" + f.unit : "");
  // The points of a small line, 0 to 1 both ways. Years without a figure make a longer step and no point. The foot is the lowest figure, not nought, and the page says so.
  function points(f) {
    const years = Object.keys(f.years).sort(), values = years.map(y => f.years[y]), low = Math.min(...values), high = Math.max(...values), first = +years[0], span = +years.at(-1) - first || 1;
    return years.map((y, i) => ({ x: (y - first) / span, y: high === low ? 0.5 : 1 - (values[i] - low) / (high - low), ahead: f.projected.includes(y), now: y === newest(f) }));
  }
  function spark(f) {
    const NS = "http:" + "//www.w3.org/2000/svg", make = (tag, given) => { const n = document.createElementNS(NS, tag); for (const k in given) n.setAttribute(k, given[k]); return n; }, p = points(f), place = q => `${(3 + q.x * 114).toFixed(1)},${(4 + q.y * 24).toFixed(1)}`;
    const svg = make("svg", { viewBox: "0 0 120 32", class: "pspark", "aria-hidden": "true" }), dot = p.find(q => q.now), from = p.findIndex(q => q.now);
    svg.append(make("polyline", { points: p.slice(0, from + 1).map(place).join(" ") }));
    if (from < p.length - 1) svg.append(make("polyline", { points: p.slice(from).map(place).join(" "), class: "ahead" }));
    svg.append(make("circle", { cx: 3 + dot.x * 114, cy: 4 + dot.y * 24, r: 3 }));
    return svg;
  }
  const firstYear = f => Object.keys(f.years).sort()[0];
  // How the figure has moved, in words: the line beside it is only a picture of the same.
  const moved = f => { const from = firstYear(f), last = f.projected.at(-1); return `${said(f, from)} i ${from}, ${said(f)} i ${newest(f)}` + (last ? `, ${said(f, last)} i ${last} (framskriving)` : "") + "."; };
  const figure = f => el("li", { class: "pfig" }, el("div", {}, el("b", {}, said(f)), " ", spark(f)), el("div", {}, f.title), el("small", {}, moved(f), " ", f.note ? f.note + " " : "", f.summed ? "Lagt sammen av oss. " : "", outside(f.url, `SSB, tabell ${f.table}`)));

  // ---- the picture ---------------------------------------------------------------------------------------------------------
  // The themes stand half to the left and half to the right of the pyramid, just outside its edge on their line.
  function layout({ W, small, outline, from, to, view }) {
    const edge = (y, left) => { let x = W / 2; for (const line of outline) for (let k = 1; k < line.length; k++) { const [a, b] = [line[k - 1], line[k]]; if ((a[1] - y) * (b[1] - y) > 0 || a[1] === b[1]) continue; const cut = a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]); x = left ? Math.min(x, cut) : Math.max(x, cut); } return x; };
    const own = themesOf(view), half = Math.ceil(own.length / 2), high = small ? 48 : 80, least = W * (small ? 0.03 : 0.12);
    return own.map((t, k) => {
      const left = k < half, row = left ? k : k - half, many = left ? half : own.length - half, step = (to - from) / many, y = from + step * (row + 0.5);
      const reach = [-high / 2, 0, high / 2].map(d => edge(y + d, left)), x = left ? Math.min(W / 2 - least, ...reach) - (small ? 6 : 22) : Math.max(W / 2 + least, ...reach) + (small ? 6 : 22);
      return { t, i: themes.indexOf(t), x, y, left, high };
    });
  }
  function draw(g, spots, { W, small, colour, theme, drawn, front }) {
    boxes = [];
    for (const { t, i, x, y, left, high } of spots) {
      const on = theme < 0 || theme === i, f = t.figures[0], size = small ? 12 : 14, fonts = [`600 ${size}px Inter, system-ui, sans-serif`, `${small ? 13 : 20}px Inter, system-ui, sans-serif`, `${small ? 11 : 13}px Inter, system-ui, sans-serif`];
      const words = [t.name, f ? said(f) : "", f ? t.says : ""], wide = words.map((w, k) => { g.font = fonts[k]; return g.measureText(w).width; }), line = small || !f ? 0 : 74, w = Math.max(wide[0], wide[1] + (line ? line + 10 : 0), wide[2]);
      const edge = left ? Math.max(3, Math.min(x - w, W - w - 3)) : Math.min(W - w - 3, Math.max(x, 3)), anchor = [left ? edge + w + 5 : edge - 5, y];
      g.lineWidth = theme === i ? 1.6 : 1; g.strokeStyle = colour.accent;
      for (const node of new Set(t.ties.map(tie => tie.node))) { const p = drawn[node]; g.globalAlpha = (on ? theme === i ? 0.75 : 0.32 : 0.06) * (front(nodes[node]) ? 1 : 0.4); g.beginPath(); g.moveTo(...anchor); g.quadraticCurveTo((anchor[0] + p[0]) / 2, anchor[1], p[0], p[1]); g.stroke(); }
      const box = [edge - 6, y - high / 2, edge + w + 6, y + high / 2];
      g.globalAlpha = 0.9; g.fillStyle = theme === i ? colour.lit : colour.ground; g.beginPath(); g.roundRect(box[0], box[1], box[2] - box[0], box[3] - box[1], 8); g.fill();
      if (theme === i) { g.globalAlpha = 1; g.strokeStyle = colour.accent; g.lineWidth = 2; g.stroke(); }
      g.globalAlpha = on ? 1 : 0.6; g.fillStyle = colour.ink; g.font = fonts[0]; for (const [k, down] of (small ? [-10, 5, 18] : [-18, 6, 26]).entries()) { g.font = fonts[k]; g.fillStyle = k === 2 ? colour.soft : colour.ink; g.fillText(words[k], edge, y + down); }
      if (line) {
        const p = points(f), sx = edge + wide[1] + 10, sy = y - 10, place = q => [sx + q.x * line, sy + q.y * 16];
        g.strokeStyle = colour.accent; g.lineWidth = 1.8; const from = p.findIndex(q => q.now);
        for (const [some, dash] of [[p.slice(0, from + 1), []], [p.slice(from), [3, 3]]]) { g.setLineDash(dash); g.beginPath(); some.forEach((q, k) => k ? g.lineTo(...place(q)) : g.moveTo(...place(q))); g.stroke(); }
        g.setLineDash([]); g.fillStyle = colour.accent; g.beginPath(); g.arc(...place(p[from]), 3, 0, TURN); g.fill();
      }
      g.globalAlpha = 1; boxes.push({ i, box });
    }
    return boxes;
  }
  const hit = (x, y) => { const found = boxes.find(({ box: b }) => x > b[0] && x < b[2] && y > b[1] && y < b[3]); return found ? found.i : -1; };

  // ---- in words ------------------------------------------------------------------------------------------------------------
  const LINES = () => el("p", { class: "xnote" }, "De små linjene viser hvordan tallet har gått. De begynner ved det laveste tallet, ikke ved null. Stiplet linje er framskriving.");
  const marked = () => data.marks.length ? el("p", { class: "xnote" }, "KI har valgt hvilke lover som hører til temaet, og ordene under. Et program har sjekket at ordene står i loven. " + data.marks.join(" ") + " Listen er ikke komplett.") : null;
  function brief(b) {
    if (!b) return el("p", { class: "xnote" }, "KI-analysen vises ikke nå. Den må leses på nytt når det kommer nye tall.");
    return el("section", { class: "pbrief" }, el("p", {}, kiTag("analyse"), " ", el("strong", {}, b.headline)), el("ul", {}, b.notice.map(n => el("li", {}, n))),
      el("h2", {}, "Hva kan gjøres?"), el("ul", {}, b.ways.map(w => el("li", {}, kiTag("forslag"), " ", el("strong", {}, w.what), el("br"), "For: " + w.gives + ".", el("br"), "Mot: " + w.costs + "."))), el("p", { class: "xnote" }, b.mark + " Tallene i teksten er SSBs. De står med lenke under hvert tema."));
  }
  const open = (t, words) => el("button", { type: "button", class: "lnk", "data-pt": themes.indexOf(t) }, words);
  function panel(view) {
    const p = data.list[view];
    return [el("h3", { id: "xp-pname", tabindex: "-1" }, p.name), el("p", {}, p.asks), brief(p.brief), el("h2", {}, "Temaene"),
      el("ul", { class: "pthemes" }, themesOf(view).map(t => el("li", {}, open(t, t.name), t.figures.length ? el("ul", {}, t.figures.map(figure)) : null, t.gap ? el("p", { class: "xnote" }, t.gap) : null))), LINES(),
      el("p", { class: "xnote" }, "Fakta: tallene er SSBs. Regnet ut av oss: tall som er lagt sammen eller delt, og det står ved tallet. KI: analysen, forslagene og hvilke lover som hører til.")];
  }
  function themePanel(i, under, ministryOf) {
    const t = themes[i], ties = [...t.ties].sort((a, b) => under(b.node) - under(a.node) || a.node - b.node), held = [...new Set(ties.map(tie => ministryOf(tie.node)))];
    return [el("p", { class: "kind" }, el("button", { type: "button", class: "lnk", "data-pv": t.of }, data.list[t.of].name)), el("h3", { id: "xp-pname", tabindex: "-1" }, t.name),
      el("ul", { class: "pthemes" }, t.figures.map(figure)), t.gap ? el("p", { class: "xnote" }, t.gap) : null, LINES(),
      ties.length ? [el("h2", {}, `Lovene som bærer temaet (${count(ties.length)}) `, notReviewed()), held.length > 1 ? el("p", {}, `De ligger hos ${count(held.length)} departementer: ${held.join(", ")}.`) : null, marked(),
        el("ul", { class: "plist" }, ties.map(tie => el("li", {}, el("button", { type: "button", "data-pn": tie.node }, tie.n.name), el("p", { class: "gwords" }, "«" + tie.words + "» ", el("a", { href: "#section/" + enc(tie.section) }, sectionLabel(tie.number))))))] : null];
  }
  // What the first panel says of them, before one is chosen.
  const doors = () => data ? el("section", { class: "pdoors" }, el("h2", {}, "Se landet på tre måter"), el("ul", {}, data.list.map((p, i) => el("li", {}, el("button", { type: "button", class: "btn", "data-pv": i }, p.name), el("p", {}, p.asks))))) : null;
  return { read, layout, draw, hit, at, nodesOf, panel, themePanel, doors, viewOf: i => themes[i].of, get list() { return places(); }, get there() { return !!data; } };
})();
