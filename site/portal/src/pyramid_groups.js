// ---- the groups round the pyramid ------------------------------------------------------------------------------------------
// One bubble for each broad group of people (left) and of organisations (right) that laws and services are about. A bubble has
// two colours: how large a part of its ties are duties and limits, and how large a part a right, a service or money. Which law
// or service concerns which group is a language model's reading, made before the build and looked up in the law's own words, so
// it is marked wherever it is shown. The counts of people and organisations are SSB's. Nothing is scored or ranked.
const pyramidGroups = (() => {
  const REGULATED = 0, RECEIVES = 1, COLOURS = ["--duty", "--gives"], TURN = Math.PI * 2;
  const DOES = ["Får plikter eller grenser", "Får en rett, en tjeneste eller penger"], count = n => n.toLocaleString("nb-NO");
  let data = null, all = [], of = new Map(), boxes = [];
  // `nodes` is the pyramid's own list; a tie names a place in it.
  function read(groups, nodes) {
    data = groups; of = new Map(); boxes = [];
    all = groups ? groups.list.map((g, i) => ({ ...g, i, ties: [] })) : [];
    for (const [g, node, role, section, number, words] of groups ? groups.ties : []) {
      const tie = { g, node, n: nodes[node], role, section, number, words };
      all[g].ties.push(tie); of.set(node, [...(of.get(node) || []), tie]);
    }
    for (const g of all) { g.part = g.ties.length ? g.ties.filter(t => t.role === REGULATED).length / g.ties.length : 0; g.most = Math.max(0, ...g.counts.map(c => c.value)); }
  }
  const nodesOf = g => new Set(all[g].ties.map(t => t.node)), tiesOf = node => of.get(node) || [], rolesOf = g => new Map(all[g].ties.map(t => [t.node, t.role]));
  // A larger bubble is a larger group. From some hundred to some million is too far for a true scale, so the size follows the number of digits.
  const size = (g, small) => (g.most ? 4.5 + 2.1 * (Math.log10(g.most) - 2) : 7) * (small ? 0.62 : 1);
  // The free room beside the pyramid: people to the left of it and organisations to the right, each just outside its edge on that line.
  function layout({ W, small, outline, from, to }) {
    const edge = (y, left) => { let x = W / 2; for (const line of outline) for (let k = 1; k < line.length; k++) { const [a, b] = [line[k - 1], line[k]]; if ((a[1] - y) * (b[1] - y) > 0 || a[1] === b[1]) continue; const at = a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]); x = left ? Math.min(x, at) : Math.max(x, at); } return x; };
    return ["people", "organisations"].flatMap(kind => {
      const own = all.filter(g => g.of === kind && g.ties.length), step = Math.min(small ? 24 : 38, (to - from) / own.length), left = kind === "people";
      return own.map((g, k) => { const y = from + step * (k + 0.5), r = Math.min(size(g, small), step / 2 - 0.5), gap = small ? 5 : 16, x = Math.min(edge(y - r, left) * (left ? 1 : -1), edge(y + r, left) * (left ? 1 : -1)) * (left ? 1 : -1); return { g, x: left ? x - gap - r : x + gap + r, y, r, left }; });
    });
  }
  // Drawn before the names of the ministries, which then keep away. `lit`: the groups that are meant, or null for all. Gives the boxes that are taken.
  function draw(g, places, { W, small, colour, lit, chosen }) {
    boxes = [];
    for (const { g: group, x, y, r, left } of places) {
      const on = !lit || lit.has(group.i), px = small ? 11 : 13;
      g.font = (chosen === group.i ? "600 " : "") + px + "px Inter, system-ui, sans-serif";
      const w = g.measureText(group.short).width, at = left ? x - r - 5 - w : x + r + 5;
      if (at < 1 || at + w > W - 1) continue;   // no room for the name here; the group is in the list beside the picture
      g.globalAlpha = on ? 1 : 0.22; g.save(); g.beginPath(); g.arc(x, y, r, 0, TURN); g.clip();
      const split = x - r + 2 * r * group.part;
      g.fillStyle = colour.duty; g.fillRect(x - r, y - r, split - x + r, 2 * r); g.fillStyle = colour.gives; g.fillRect(split, y - r, x + r - split, 2 * r);
      g.beginPath(); g.rect(split, y - r, x + r - split, 2 * r); g.clip(); g.strokeStyle = colour.ground; g.lineWidth = 1; g.beginPath();   // stripes, so that the two do not rest on colour alone
      for (let s = split - 2 * r; s < x + r; s += small ? 3.5 : 4.5) { g.moveTo(s, y + r); g.lineTo(s + 2 * r, y - r); } g.stroke(); g.restore();
      if (chosen === group.i) { g.beginPath(); g.arc(x, y, r + 2.5, 0, TURN); g.strokeStyle = colour.ink; g.lineWidth = 2; g.stroke(); }
      g.fillStyle = colour.ink; g.globalAlpha = on ? 1 : 0.45; g.fillText(group.short, at, y + px * 0.36); g.globalAlpha = 1;
      boxes.push({ i: group.i, x, y, r, box: left ? [at - 2, y - Math.max(r, 8), x + r + 2, y + Math.max(r, 8)] : [x - r - 2, y - Math.max(r, 8), at + w + 2, y + Math.max(r, 8)] });
    }
    return boxes;
  }
  function hit(x, y) { const found = boxes.find(({ box: b }) => x > b[0] - 4 && x < b[2] + 4 && y > b[1] - 1 && y < b[3] + 1); return found ? found.i : -1; }

  // ---- in words ------------------------------------------------------------------------------------------------------------
  const dot = role => el("span", { class: "xdot" + (role === RECEIVES ? " striped" : ""), style: `background-color:var(${COLOURS[role]})` });
  const marked = () => el("p", { class: "xnote" }, data.marks.join(" ") + " KI har valgt ordene under. Et program har sjekket at de står i kilden.");
  const basis = t => el("p", { class: "gwords" }, "«" + t.words.replace(/^\(\d+\) /, "") + (/[:,]$/.test(t.words) ? " …» " : "» "), t.section ? el("a", { href: "#section/" + enc(t.section) }, sectionLabel(t.number)) : el("a", { href: "#service-type/" + enc(t.n.id) }, "Fra beskrivelsen av tjenesten, skrevet av KI"));
  const figures = g => g.counts.length ? el("ul", {}, g.counts.map(c => el("li", {}, `${c.what}: ${count(c.value)} (${c.year}), `, outside(c.url, "SSB")))) : el("p", { class: "xnote" }, "Vi har ikke noe tall på hvor mange de er.");
  function rows(ties, most = 8) {
    const one = t => el("li", {}, el("button", { type: "button", "data-pn": t.node }, t.n.name), basis(t)), ul = el("ul", { class: "plist" }, ties.slice(0, most).map(one));
    if (ties.length <= most) return ul;
    const more = el("button", { type: "button", class: "btn" }, "Vis alle " + count(ties.length));
    more.addEventListener("click", () => { ul.append(...ties.slice(most).map(one)); more.remove(); ul.children[most].querySelector("button").focus(); });
    return [ul, more];
  }
  // What the panel says of one group. `under(node)`: how much rests on a law, to list the most used first. `ministryOf(node)`: its ministry's name.
  function panel(i, under, ministryOf) {
    const g = all[i], law = role => g.ties.filter(t => t.section && t.role === role).sort((a, b) => under(b.node) - under(a.node) || a.node - b.node), services = g.ties.filter(t => !t.section);
    const laws = [...new Set(g.ties.filter(t => t.section).map(t => t.node))], held = {}; for (const n of laws) held[ministryOf(n)] = (held[ministryOf(n)] || 0) + 1;
    const spread = Object.entries(held).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], "nb"));
    const part = (role, words, ties) => ties.length ? [el("h2", {}, dot(role), " ", `${words} (${count(ties.length)})`), rows(ties)] : null;
    return [el("h3", { id: "xp-pname", tabindex: "-1" }, g.name), el("p", { class: "kind" }, g.of === "people" ? "Gruppe av folk" : "Gruppe av virksomheter", " ", notReviewed()), figures(g),
      spread.length > 1 ? el("p", {}, `Lovene KI har koblet til gruppen, ligger hos ${count(spread.length)} departementer. Flest ligger hos ${spread[0][0]} (${count(spread[0][1])} av ${count(laws.length)}).`) : null,
      marked(), part(REGULATED, "Lover som gir plikter eller setter grenser", law(REGULATED)), part(RECEIVES, "Lover som gir en rett, en tjeneste eller penger", law(RECEIVES)), part(RECEIVES, "Tjenester i kommunen", services.filter(t => t.role === RECEIVES)), part(REGULATED, "Kontroll og meldeplikt i kommunen", services.filter(t => t.role === REGULATED)),
      el("p", { class: "xnote" }, "Listene er ikke komplette. Flere lover kan gjelde gruppen, og hver lov kan si mer enn det som står her.")];
  }
  // Whom one law or service is about. In the window (`still`) the groups are words; in the panel they open the group.
  function who(n, still) {
    const ties = tiesOf(n.i);
    if (!data || !["law", "service"].includes(n.t)) return null;
    if (!ties.length) return still ? null : el("p", { class: "xnote" }, `KI har ikke koblet ${n.t === "law" ? "loven" : "tjenesten"} til noen av gruppene rundt pyramiden. Den kan gjelde noen likevel.`);
    return el("section", { class: "group" }, el(still ? "h3" : "h2", {}, n.t === "law" ? "Hvem loven gjelder " : ties.every(t => t.role === REGULATED) ? "Hvem tjenesten kontrollerer eller følger opp " : "Hvem tjenesten er for ", notReviewed()),
      el("ul", { class: "gwho" }, ties.map(t => el("li", {}, dot(t.role), " ", still ? el("b", {}, all[t.g].name) : el("button", { type: "button", class: "lnk", "data-pg": t.g }, all[t.g].name), ": " + DOES[t.role].toLowerCase() + ".", basis(t)))), marked());
  }
  function overview(laws) {
    if (!data) return null;
    const sum = (g, test) => count(g.ties.filter(t => test(t)).length);
    return [el("h2", {}, "Hvem lovene og tjenestene gjelder ", notReviewed()),
      el("p", {}, "Boblene rundt pyramiden er grupper av folk (til venstre) og virksomheter (til høyre). Velg en i bildet eller tabellen for å se lovene og tjenestene. På en liten skjerm er det ikke plass til alle i bildet."),
      el("p", { class: "xnote" }, "En større boble er en større gruppe, etter det største tallet vi har på den, men ikke i rett forhold. Grupper uten tall er like store. Fargene viser hvor mange av koblingene som er plikter, og hvor mange som er retter og tjenester. De sier ikke hvor viktig gruppen er, eller hvor mye pliktene eller rettene betyr for den."),
      el("table", {}, el("thead", {}, el("tr", {}, ["Gruppe", "Plikter", "Retter", "Tjenester"].map((h, i) => el("th", { scope: "col", class: i ? "num" : null }, h)))),
        el("tbody", {}, all.map(g => el("tr", {}, el("td", {}, el("button", { type: "button", class: "lnk", "data-pg": g.i }, g.name)), el("td", { class: "num" }, sum(g, t => t.role === REGULATED && t.section)), el("td", { class: "num" }, sum(g, t => t.role === RECEIVES && t.section)), el("td", { class: "num" }, sum(g, t => !t.section)))))),
      el("p", { class: "xnote" }, `Tallene er antall lover og tjenester KI har koblet til gruppen. ${count(data.laws_read)} av ${count(laws)} lover er koblet til minst én gruppe. Statens egne organer er ikke med, fordi nesten alle lover gir dem oppgaver.`), marked()];
  }
  const legend = () => data ? [REGULATED, RECEIVES].map(role => el("li", {}, dot(role), ["Får plikter", "Får rett eller tjeneste"][role])) : [];
  return { read, layout, draw, hit, nodesOf, rolesOf, tiesOf, panel, who, overview, legend, get there() { return !!data; }, name: i => all[i].name };
})();
