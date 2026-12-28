// ---- the picture at the top of "Lovendringer": what changed the law, and what waits (issue #945; the owner, 27 December 2026) ----
// The law pyramid in the middle, laws above regulations and one side for each ministry. Round it stand those a change comes from: the EU,
// Stortinget, and each ministry before its own side. A dot outside is a change or a proposal that waits, the same rows as in the lists below, so
// the counts are theirs, also after the reader has chosen. The first time it is seen the last twelve months fly in, each to the rule it changed.
// It can be skipped and played again, and a reader who has asked for less motion gets today's picture at once. The same dots also stand as a calendar, and there
// the last twelve months can be played too: they fall into a column for each month, and stay until the reader goes back to what waits.
// The pyramid is the one of the front page and Utforsk (pyramid.js), read once for all of them, and the last twelve months are the build's own list.
// Where a waiting change would land is said as far as it is known, and never guessed. Nothing is scored or ranked.
const lawPicture = (() => {
  const W = 560, H = 532, TURN = Math.PI * 2, SECONDS = 10, FROM = ["eu", "ministry", "storting"], NAME = { eu: "EU", ministry: "Departementene", storting: "Stortinget" }, COLOUR = { eu: "--accent", ministry: "--v-barnehage", storting: "--error" };
  const STEP = { dated: "Trer i kraft", undated: "Vedtatt uten dato", bills: "I Stortinget", open: "På høring", eu: "På vei fra EU" }, HUB = { eu: [78, 82], storting: [482, 76] }, BASE = 310;
  const TITLE = ["Hva som endret lovene, og hva som venter", "Når det skjer, én prikk for hver"], inWords = date => { const [y, m, d] = date.split("-").map(Number); return d + ". " + MONTH_NAMES[m - 1] + " " + y; };
  const plain = name => name.replace(/ – .*$/, ""), still = () => matchMedia("(prefers-reduced-motion: reduce)").matches, days = date => Date.parse(date) / 864e5;
  let played = false;   // once for each time the portal is opened, not each time the page is

  // Everything that waits, as dots, from the same rows as the lists. `lands` names the laws and regulations it changes, names or may affect.
  function dots(s) {
    const change = step => e => ({ step, from: e.kind === "law" ? "storting" : "ministry", date: e.date || null, title: docName(e.title, e.short_title), lands: [e.document_id], kommune: e.levels.includes("kommune"), ministry: null, row: e });
    const named = r => r.laws.map(l => l.document_id);
    return [...s.dated.map(change("dated")), ...s.undated.map(change("undated")),
      ...s.bills.map(b => ({ step: "bills", from: "storting", date: b.next ? b.next.date : null, title: lawChanges.matter(b.title), lands: named(b), kommune: !!b.may_concern_kommuner, ministry: null, row: b })),
      ...s.open.map(h => ({ step: "open", from: h.cases ? "storting" : "ministry", date: nextDeadline(h, s.now).slice(0, 10), title: hearingTitle(h), lands: named(h), kommune: !!h.may_concern_kommuner, ministry: h.ministry || null, row: h })),
      ...s.eu.map(r => ({ step: "eu", from: "eu", date: null, title: r.designation + (r.subject ? ": " + r.subject : ""), lands: r.documents, kommune: !!r.may_concern_kommuner, ministry: null, row: r }))].map((d, i) => ({ ...d, i }));
  }
  // The columns of the calendar: the nearest day and the day with the most by themselves, and the time between in quarters. Seven at most, none empty.
  function columns(rows, today) {
    const dates = rows.filter(d => d.date).map(d => d.date).sort(); if (!dates.length) return [];
    const iso = t => new Date(t).toISOString().slice(0, 10), before = d => iso(Date.parse(d) - 864e5), many = new Map();
    for (const d of rows) if (d.date && d.step === "dated") many.set(d.date, (many.get(d.date) || 0) + 1);
    const most = [...many].sort((x, y) => y[1] - x[1] || x[0].localeCompare(y[0]))[0], alone = new Set([dates[0], ...(most ? [most[0]] : [])]), [y, m] = today.split("-").map(Number), edges = new Set();
    for (const d of alone) { edges.add(before(d)); edges.add(d); }
    for (let q = Math.ceil(m / 3); q <= Math.ceil(m / 3) + 4; q++) edges.add(iso(Date.UTC(y, q * 3, 0)));
    edges.add(y + 2 + "-12-31"); edges.add("9999-12-31");
    let cut = [...edges].sort(), out;
    for (;;) {
      out = cut.map((to, i) => ({ from: i ? cut[i - 1] : "", to, rows: rows.filter(d => d.date && d.date > (i ? cut[i - 1] : "") && d.date <= to) })).filter(c => c.rows.length);
      if (out.length <= 7) break;
      const loose = out.slice(0, -1).map((c, i) => ({ to: c.to, n: c.rows.length + out[i + 1].rows.length, ok: !alone.has(c.to) && !alone.has(out[i + 1].to) })).filter(c => c.ok).sort((a, b) => a.n - b.n)[0];
      if (!loose) break;
      cut = cut.filter(e => e !== loose.to);
    }
    const short = d => Number(d.slice(8)) + "." + Number(d.slice(5, 7)) + ".", until = c => c.to.slice(0, 4) > y + 1 + "" ? c.to.slice(0, 4) : "til " + MONTH_NAMES[Number(c.to.slice(5, 7)) - 1].slice(0, 4).replace(/^(janu|febr|juni|juli|augu|sept|okto|nove|dese)$/, w => w.startsWith("ju") ? w : w.slice(0, 3));
    return out.map(c => ({ to: c.to, day: alone.has(c.to), name: alone.has(c.to) ? short(c.to) : c.to === "9999-12-31" ? "senere" : until(c), up: c.rows.filter(d => d.step === "dated"), down: c.rows.filter(d => d.step !== "dated") }));
  }

  // The last twelve months as columns, one for each month with a change, and each change's place in its column, the oldest lowest.
  function months(rows) {
    const keys = [...new Set(rows.map(r => r.date.slice(0, 7)))].sort(), wide = 540 / Math.max(1, keys.length), across = Math.max(3, Math.floor((wide - 5) / 5.6)), cols = keys.map((key, i) => ({ key, name: MONTH_NAMES[Number(key.slice(5)) - 1].slice(0, 3), year: key.slice(0, 4), x: 10 + i * wide + wide / 2, rows: rows.filter(r => r.date.slice(0, 7) === key) }));
    const gap = Math.min(5.6, 370 / Math.max(1, ...cols.map(c => Math.ceil(c.rows.length / across))));
    for (const c of cols) c.rows.forEach((r, j) => { r.stack = [c.x + (j % across - (across - 1) / 2) * 5.6, 450 - Math.floor(j / across) * gap]; });
    return { cols, across, gap };
  }

  // What the panel says of a dot. `rule` gives the rule in the pyramid for an id, or nothing.
  function sayDot(d, rule) {
    const some = d.lands.map(id => [id, rule(id)]).filter(([, n]) => n), names = some.slice(0, 3).map(([id, n], i) => [i ? ", " : "", link("document/" + enc(id), plain(n.name))]), more = some.length > 3 ? " og " + number(some.length - 3) + " til" : "", r = d.row;
    const where = some.length ? (d.step === "dated" || d.step === "undated" ? ["Lander i: ", names, more, "."] : d.step === "eu" ? ["Kan berøre: ", names, more, ". Et mulig sted, ikke et sikkert: EU-regelen endrer EU-regler som ligger bak. ", notReviewed()] : ["Nevner: ", names, more, ". Vi vet ikke om noe blir endret. ", notReviewed()])
      : d.ministry ? ["Den nevner ingen lov vi kjenner igjen, så vi vet ikke hvor den lander. Den kommer fra ", d.ministry, "."] : "Vi vet ikke ennå hvor den lander.";
    const source = d.step === "dated" || d.step === "undated" ? link("kommende-endringer/" + (d.kommune ? "kommune" : "alle") + "/" + enc(r.document_id) + "/" + enc(r.date || ""), "Se hva som endres") : outside(r.url, "Se kilden");
    return [el("p", { class: "lp-t", lang: d.step === "eu" ? "en" : null }, d.title), el("p", {}, where), el("p", { class: "soft" }, STEP[d.step], d.date ? ": " + (d.step === "dated" ? "" : d.step === "open" ? "frist " : "neste dato ") + inWords(d.date) : "", " · ", source)];
  }
  function sayRule(n, waits) {
    const last = n.past[n.past.length - 1];
    return [el("p", { class: "lp-t" }, n.name), el("p", {}, last ? (last.is_new ? "Ny, gjelder fra " : "Endret ") + inWords(last.date) + "." + (n.past.length > 1 ? " Kjent med " + number(n.past.length) + " endringer det siste året." : "") : "Vi fant ingen endring det siste året."),
      el("p", {}, waits ? number(waits) + (waits === 1 ? " endring eller forslag venter på den, nevner den eller kan berøre den." : " endringer og forslag venter på den, nevner den eller kan berøre den.") : "Vi har ikke funnet noe som venter på den."), el("p", {}, link("document/" + enc(n.id), n.t === "law" ? "Se loven" : "Se forskriften"))];
  }
  function sayAll(all, past) {
    const count = kind => new Set(past.rows.filter(r => r.document_id.startsWith(kind)).map(r => r.document_id)).size;
    return [past ? el("p", { class: "lp-t" }, "I alt er " + number(count("law:")) + " lover og " + number(count("forskrift:")) + " forskrifter nye eller endret det siste året, fram til " + inWords(past.to) + ".") : null,
      el("p", {}, number(all.length) + (all.length === 1 ? " endring eller forslag venter" : " endringer og forslag venter") + ". Trykk på en prikk for å se hvor den kan lande. Et lovforslag og høringen om det kan være to prikker."),
      past ? el("p", { class: "soft" }, "For forskrifter kjenner vi bare den siste endringen. At en endring kom fra EU, vet vi bare for nye forskrifter.") : null].filter(Boolean);
  }
  const sayPick = (some, name) => [el("p", { class: "lp-t" }, number(some.length) + " · " + name), el("p", {}, Object.keys(STEP).map(k => [STEP[k].toLowerCase(), some.filter(d => d.step === k).length]).filter(([, n]) => n).map(([w, n]) => w + " " + number(n)).join(" · ")),
    el("p", { class: "soft" }, "For " + number(some.filter(d => d.lands.length).length) + " av dem vet vi hvilken lov eller forskrift de endrer, nevner eller kan berøre.")];

  const sayYear = (some, name) => { const fresh = some.filter(e => e.is_new).length; return [el("p", { class: "lp-t" }, number(some.length) + " · " + name), el("p", {}, number(fresh) + (fresh === 1 ? " ny lov eller forskrift, " : " nye lover og forskrifter, ") + number(some.length - fresh) + (some.length - fresh === 1 ? " endring." : " endringer."))]; };

  // The part of the page. What is in it before the data has come is the text and the buttons; `start` makes the rest.
  function part(s, kommune) {
    const all = dots(s); if (!all.length) return null;
    const canvas = el("canvas", { tabindex: "0", role: "application", "aria-label": "Pyramide av lover og forskrifter, med én prikk utenfor for hver endring som venter. Bruk piltastene for å gå fra endring til endring. De samme endringene står i listene på siden." });
    const says = el("div", { class: "lp-says", "aria-live": "polite" }, el("p", {}, "Henter bildet.")), title = el("h2", { class: "small" }, TITLE[0]), under = el("p", { class: "lp-under" }, "\u00a0");
    const button = (words, attrs = {}) => el("button", { type: "button", ...attrs }, words), views = ["Pyramide", "Kalender"].map((w, i) => button(w, { "aria-pressed": String(!i) })), pile = button("Stabel", { "aria-pressed": "false" }), stack = lawStack.part(), go = button("Spill av siste år", { class: "lp-go", hidden: "" });
    const chips = [...FROM.map(f => [f, NAME[f], all.filter(d => d.from === f).length]), ...(kommune ? [] : [["kommune", "Kan angå kommuner", all.filter(d => d.kommune).length]])].filter(([key, , n]) => n || COLOUR[key])
      .map(([key, name, n]) => ({ key, name, n, node: button([COLOUR[key] ? el("i", { style: "background:var(" + COLOUR[key] + ")" }) : null, name + " " + number(n)], { "aria-pressed": "false", hidden: n ? null : "" }) }));
    const node = el("section", { class: "le-picture not-in-note", "aria-label": "Bilde av endringene" }, title, el("div", { class: "lp-tools" }, el("div", { class: "lp-views", role: "group", "aria-label": "Velg visning" }, views, pile), go), under, canvas, el("div", { class: "lp-chips" }, chips.map(c => c.node)), says, stack.node);
    const p = { node, all, today: s.today, canvas, says, title, under, views, go, chips };
    // The stack of laws takes the whole width and hides the rest of the picture. The two other views bring it back.
    pile.addEventListener("click", () => { if (node.classList.contains("stacked")) return; if (p.rest) p.rest(); node.classList.add("stacked"); [...views, pile].forEach(b => b.setAttribute("aria-pressed", String(b === pile))); title.textContent = "Rydder vi i lovene, eller legger vi bare til?"; stack.show(); node.scrollIntoView(); });
    views.forEach((b, i) => b.addEventListener("click", () => { if (!node.classList.contains("stacked")) return; node.classList.remove("stacked"); stack.hide(); pile.setAttribute("aria-pressed", "false"); views.forEach(v => v.setAttribute("aria-pressed", String(v === b))); title.textContent = TITLE[i]; node.scrollIntoView({ block: "nearest" }); }));
    return p;
  }

  // The rules' places: a side for each ministry, as wide as what stands on it and waits before it. On the front page a side is as wide as the
  // ministry's budget; here some would then be too narrow for what waits.
  function places(model, all) {
    const rules = model.nodes.filter(n => n.t === "law" || n.t === "forskrift").map(n => ({ id: n.id, name: n.name, t: n.t, side: n.side, down: model.down[n.i].length, near: model.up[n.i], i: n.i, r: 0, a: 0, past: [], waits: [], lit: null, at: 0 }));
    const by = new Map(rules.map(n => [n.id, n])), of = new Map(rules.map(n => [n.i, n])), whole = new Map(model.sides.map(x => [x.whole, x.i]));
    for (const d of all) { d.rules = d.lands.map(id => by.get(id)).filter(Boolean); for (const n of d.rules) n.waits.push(d); if (d.from === "ministry") d.side = whole.has(d.ministry) ? whole.get(d.ministry) : d.rules.length ? d.rules[0].side : -1; }
    const round = [...new Map(model.folds.map(f => [f.s.i, f.s])).values()].map(x => ({ i: x.i, name: x.name, rules: rules.filter(n => n.side === x.i), waits: all.filter(d => d.side === x.i) })).filter(x => x.rules.length || x.waits.length);
    const size = x => Math.sqrt(x.rules.length) + 1.6 * Math.sqrt(x.waits.length) + 3, sum = round.reduce((n, x) => n + size(x), 0); let angle = 0;
    for (const x of round) {
      x.from = angle; angle += size(x) / sum * TURN; x.to = angle; x.mid = (x.from + x.to) / 2;
      [["law", 0.1, 0.46], ["forskrift", 0.52, 0.98]].forEach(([t, r0, r1]) => {
        const list = x.rules.filter(n => n.t === t && n.id !== "law:1814-05-17-0"), span = (x.to - x.from) * 0.9; if (!list.length) return;
        const over = n => { const a = n.near.map(j => of.get(j)).filter(o => o && o.t === "law" && o.side === x.i && o.r).map(o => o.a); return a.length ? a.reduce((p, q) => p + q) / a.length : x.mid; }, near = new Map(list.map(n => [n, t === "law" ? -n.down : over(n)]));
        list.sort((a, b) => near.get(a) - near.get(b) || a.i - b.i);
        const rows = Math.max(1, Math.round((r1 - r0) / Math.sqrt((r1 * r1 - r0 * r0) / 2 * span / list.length))), radii = [...Array(rows)].map((_, j) => r0 + (r1 - r0) * (j + 0.5) / rows), long = radii.reduce((a, b) => a + b); let used = 0, k = 0;
        radii.forEach((r, j) => { used += r; const end = j === rows - 1 ? list.length : Math.round(list.length * used / long), many = end - k; for (let q = 0; k < end; k++, q++) { list[k].r = r; list[k].a = x.from + (x.to - x.from) * 0.05 + (q + 0.5) / many * span; } });
      });
      x.waits.sort(order); let r = 1.17, k = 0;
      while (k < x.waits.length) { const span = (x.to - x.from) * 0.86, n = Math.max(1, Math.floor(span * r / 0.05)), many = Math.min(n, x.waits.length - k); for (let q = 0; q < many; q++) { const a = x.mid + (q - (many - 1) / 2) * span / n; x.waits[k + q].place = { x: r * Math.sin(a), z: r * Math.cos(a), y: -0.52 }; } k += many; r += 0.05; }
    }
    const sides = new Map(round.map(x => [x.i, x]));
    for (const n of rules) { n.on = n.r ? sides.get(n.side) : null; Object.assign(n, point(n.r, n.a, n.on)); }
    return { rules, by, round, sides };
  }
  const point = (r, a, side) => { const d = side ? r * Math.cos((side.to - side.from) / 2) / Math.cos(a - side.mid) : r; return { x: d * Math.sin(a), z: d * Math.cos(a), y: 0.98 - 1.5 * r }; };   // a side is flat
  const LINE = ["dated", "undated", "bills", "open", "eu"], order = (a, b) => LINE.indexOf(a.step) - LINE.indexOf(b.step) || (a.date || "9").localeCompare(b.date || "9") || a.i - b.i;
  const sun = (c, [x, y], j) => { const r = c * Math.sqrt(j + 0.5), t = j * 2.39996; return [x + r * Math.cos(t), y + r * Math.sin(t)]; };
  // Where each dot stands in the calendar, and in the two clusters.
  function lay(all, today) {
    const cols = columns(all, today), wide = 540 / Math.max(1, cols.length), across = Math.max(3, Math.min(14, Math.floor((wide - 10) / 6.1))), gap = Math.min(6.1, 262 / Math.max(1, ...cols.map(c => Math.ceil(c.up.length / across)))), below = Math.min(6.1, 86 / Math.max(1, ...cols.map(c => Math.ceil(c.down.length / across))));
    const mixed = (a, b) => FROM.indexOf(a.from) - FROM.indexOf(b.from) || order(a, b);
    cols.forEach((c, i) => { c.x = 10 + i * wide + wide / 2; c.top = BASE - 18 - Math.ceil(c.up.length / across) * gap; const x0 = c.x - (across - 1) * 3.05; c.up.sort(mixed).forEach((d, j) => { d.day = [x0 + j % across * 6.1, BASE - 7 - Math.floor(j / across) * gap]; }); c.down.sort(mixed).forEach((d, j) => { d.day = [x0 + j % across * 6.1, BASE + 34 + Math.floor(j / across) * below]; }); });
    const eu = all.filter(d => d.step === "eu"), rest = all.filter(d => !d.date && d.step !== "eu").sort(mixed), room = Math.min(6.1, 520 / (Math.ceil(eu.length / 8) + Math.ceil(rest.length / 8) + 3)), right = 548 - (Math.ceil(rest.length / 8) - 1) * room;
    eu.sort(order).forEach((d, j) => { d.day = [14 + Math.floor(j / 8) * room, 462 + j % 8 * 6.1]; }); rest.forEach((d, j) => { d.day = [right + Math.floor(j / 8) * room, 462 + j % 8 * 6.1]; });
    for (const from of ["eu", "storting"]) { const some = all.filter(d => d.from === from).sort(order), c = Math.min(3.05, 63 / Math.sqrt(some.length + 1)); some.forEach((d, j) => { d.home = sun(c, HUB[from], j); }); HUB[from].r = c * Math.sqrt(some.length) + 4; }
    return { cols, eu: eu.length, rest: rest.length };
  }

  function run(p, model, past) {
    const { canvas, all, says } = p, g = canvas.getContext("2d"), N = model ? places(model, all) : null, C = lay(all, p.today), rule = id => N && N.by.get(id);
    const events = N && past ? past.rows.filter(r => N.by.has(r.document_id)).map(r => ({ ...r, n: N.by.get(r.document_id) })) : [];
    if (events.length) { const t0 = days(past.from), t1 = days(past.to), of = new Map(); for (const e of events) { e.n.past.push(e); e.k = of.get(e.date) || 0; of.set(e.date, e.k + 1); } for (const e of events) { const many = of.get(e.date); e.at = Math.min(1, (days(e.date) - t0) / (t1 - t0) + Math.min(0.055, many * 0.00017) * e.k / many); } events.sort((a, b) => a.at - b.at); }
    const Y = months(events);
    let view = N ? 0 : 1, mix = view, year = false, old = 0, turn = 0.3, goal = null, playing = false, spent = 0, next = 0, flying = [], pick = null, one = null, land = null, since = 0, frame = 0, before = 0, scale = 1, colour = {}, run = 0;
    const fits = d => !pick || (pick === "kommune" ? d.kommune : d.from === pick), wrap = a => ((a + Math.PI) % TURN + TURN) % TURN - Math.PI, front = x => !x || Math.cos(wrap(x.mid - turn)) > 0.03;
    const see = q => { const c = Math.cos(turn), s = Math.sin(turn), x = q.x * c - q.z * s, z = q.x * s + q.z * c, k = 4.4 / (4.4 - (q.y * 0.404 + z * 0.915)) * 150; return [W / 2 + x * k, 306 + (z * 0.404 - q.y * 0.915) * k, z]; };
    const colours = () => { const probe = el("i"); canvas.after(probe); for (const [key, token] of [...FROM.map(f => [f, COLOUR[f]]), ["ink", "--ink"], ["soft", "--soft"], ["line", "--line"], ["ground", "--bg"], ["face", "--panel"], ["lit", "--tint"]]) { probe.style.color = "var(" + token + ")"; colour[key] = getComputedStyle(probe).color; } probe.remove(); };
    const disc = (x, y, r) => { g.moveTo(x + r, y); g.arc(x, y, r, 0, TURN); }, ring = (x, y, r) => { g.beginPath(); g.arc(x, y, r, 0, TURN); g.strokeStyle = colour.ink; g.lineWidth = 2; g.stroke(); };
    function write(words, x, y, o = {}) {
      g.font = (o.bold ? 600 : 400) + " " + (o.size || 13) / scale ** 0.75 + "px Inter, system-ui, sans-serif"; g.textAlign = o.align || "center"; g.textBaseline = "middle";
      if (!o.align) { const half = g.measureText(words).width / 2; x = Math.max(half + 4, Math.min(W - half - 4, x)); }
      g.lineWidth = 4; g.lineJoin = "round"; g.strokeStyle = colour.ground; g.strokeText(words, x, y); g.fillStyle = o.colour || colour.ink; g.fillText(words, x, y);
    }
    const bend = (a, b) => [(a[0] + b[0]) / 2 + (W / 2 - (a[0] + b[0]) / 2) * 0.12, Math.min(a[1], b[1]) - Math.hypot(a[0] - b[0], a[1] - b[1]) * 0.22];
    const light = (e, now) => { e.n.lit = e.came_from; e.n.at = now; };
    const month = u => { const d = new Date((days(past.from) + u * (days(past.to) - days(past.from))) * 864e5); return MONTH_NAMES[d.getUTCMonth()] + " " + d.getUTCFullYear(); };

    function draw(now) {
      frame = 0; if (!canvas.isConnected) { left(); return; }
      const step = Math.min(50, now - before || 16); before = now; let more = false;
      if (playing) {
        spent += step / 1000; const u = Math.min(1, spent / SECONDS); turn = 0.3 + u * TURN; while (next < events.length && events[next].at <= u) flying.push({ e: events[next++], t: now });
        p.under.textContent = "Siste tolv måneder: " + month(u) + " · " + number(next) + (next === 1 ? " endring" : " endringer"); if (u >= 1 && !flying.length) finish(); more = true;
      }
      if (goal !== null) { const d = wrap(goal - turn); if (Math.abs(d) < 0.004) { turn = goal; goal = null; } else { turn += d * (still() ? 1 : 0.1); more = true; } }
      if (Math.abs(view - mix) > 0.003) { mix += (view - mix) * (still() ? 1 : 0.11); more = true; } else mix = view;
      const to = year ? 1 : 0; if (Math.abs(to - old) > 0.003) { old += (to - old) * (still() ? 1 : 0.14); more = true; } else old = to;
      const A = 1 - mix, target = one ? one.rules || [] : land ? [land] : []; g.setTransform(canvas.width / W, 0, 0, canvas.width / W, 0, 0); g.clearRect(0, 0, W, H);
      for (const d of all) { const h = N ? d.place ? see(d.place) : d.home || see({ x: 1.2 * Math.sin(turn + 0.6), z: 1.2 * Math.cos(turn + 0.6), y: -0.52 }) : d.day; d.back = !!d.place && h[2] < 0; d.x = h[0] + (d.day[0] - h[0]) * mix; d.y = h[1] + (d.day[1] - h[1]) * mix; }
      if (N && A > 0.02) { const lit = one && !target.length && one.from === "ministry" ? N.sides.get(one.side) : null; pyramid(A, now, lit); if (N.rules.some(n => n.lit && now - n.at < 600)) more = true; }
      for (const back of [true, false]) for (const from of FROM) for (const on of [false, true]) {
        g.fillStyle = colour[from]; g.globalAlpha = Math.min(1, on ? (back ? 0.35 : 1) * (playing ? 0.5 : 1) * A + mix : one ? 0.22 : 0.13) * (1 - old); g.beginPath();
        for (const d of all) if (d.from === from && d.back === back && (fits(d) && !one) === on) disc(d.x, d.y, 2.25); g.fill();
      }
      if (flying.length) { flying = flying.filter(f => fly(f, now, A)); more = true; }
      if (year && land) { g.globalAlpha = 1; for (const e of land.past) { g.beginPath(); disc(...e.stack, 3.6); g.fillStyle = colour[e.came_from]; g.fill(); ring(...e.stack, 7); } }
      const lines = one ? target.map(n => [one, n]) : land ? land.waits.slice(0, 60).map(d => [d, land]) : [];
      if (lines.length && A > 0.02) {
        run += step / 28; g.lineDashOffset = still() ? 0 : -run; if (!still() && now - since < 4000) more = true;
        for (const [d, n] of lines.slice(0, 60)) { const b = see(n), c = bend([d.x, d.y], b), many = lines.length > 8; g.setLineDash(d.step === "eu" ? [2, 5] : [7, 4]); g.globalAlpha = (many ? 0.5 : 0.95) * A; g.strokeStyle = colour[d.from]; g.lineWidth = many ? 1.1 : 2; g.beginPath(); g.moveTo(d.x, d.y); g.quadraticCurveTo(c[0], c[1], b[0], b[1]); g.stroke(); }
        g.setLineDash([]);
      }
      if (A > 0.02) target.forEach((n, k) => { const q = see(n); g.globalAlpha = A; g.beginPath(); disc(q[0], q[1], 3.4); g.fillStyle = colour[one ? one.from : n.lit || "ministry"]; g.fill(); ring(q[0], q[1], 7); if (!k) { const name = plain(n.name); write(name.length > 38 ? name.slice(0, 37) + "…" : name, q[0], q[1] - 18, { bold: true }); } });
      if (one) { g.globalAlpha = 1; g.beginPath(); disc(one.x, one.y, 4.5); g.fillStyle = colour[one.from]; g.fill(); ring(one.x, one.y, 8); }
      if (N && A > 0.05) names(A, target.length); if (mix * (1 - old) > 0.05) calendar(mix * (1 - old)); if (old > 0.02) pastMonths(old, now);
      g.globalAlpha = 1; if (more) wake();
    }
    function pyramid(A, now, lit) {
      for (const near of [false, true]) {
        for (const x of N.round) if (front(x) === near) for (const [r0, r1] of [[0.06, 0.48], [0.5, 1]]) {
          g.beginPath(); [[r0, x.from], [r1, x.from], [r1, x.to], [r0, x.to]].forEach(([r, a], i) => { const q = see(point(r, a, null)); if (i) g.lineTo(q[0], q[1]); else g.moveTo(q[0], q[1]); }); g.closePath();
          g.globalAlpha = (near ? 0.9 : 0.35) * A; g.fillStyle = lit === x ? colour.lit : colour.face; g.fill(); g.globalAlpha = (near ? 1 : 0.35) * A; g.strokeStyle = colour.line; g.lineWidth = 1.2; g.stroke();
        }
        g.fillStyle = colour.soft; g.globalAlpha = (near ? 0.42 : 0.14) * A; g.beginPath();
        for (const n of N.rules) { if (n.lit || front(n.on) !== near) continue; const q = n.seen = see(n), r = Math.min(3.4, 0.9 + Math.sqrt(n.down) * 0.22); if (r < 1.3) g.rect(q[0] - r, q[1] - r, 2 * r, 2 * r); else disc(q[0], q[1], r); }
        g.fill();
        for (const from of FROM) { g.fillStyle = colour[from]; g.globalAlpha = (near ? one || land ? 0.45 : 1 : 0.25) * A; g.beginPath(); for (const n of N.rules) { if (n.lit !== from || front(n.on) !== near) continue; const q = n.seen = see(n); disc(q[0], q[1], Math.min(4.2, 1.6 + Math.sqrt(n.down) * 0.24) + Math.max(0, 1 - (now - n.at) / 600) * 3.5); } g.fill(); }
      }
    }
    function fly(f, now, A) {
      const u = (now - f.t) / 750, n = f.e.n; if (u >= 1) { light(f.e, now); return false; }
      if (year) return true;   // drawn in its month (pastMonths)
      const b = see(n), a = f.e.came_from === "ministry" ? see({ x: 1.22 * Math.sin(n.a), z: 1.22 * Math.cos(n.a), y: -0.5 }) : HUB[f.e.came_from], c = bend(a, b), w = u * u * (3 - 2 * u), at = v => [0, 1].map(k => (1 - v) ** 2 * a[k] + 2 * v * (1 - v) * c[k] + v * v * b[k]), head = at(w), tail = at(Math.max(0, w - 0.09));
      g.globalAlpha = (b[2] < -0.2 ? 0.35 : 0.95) * A; g.strokeStyle = g.fillStyle = colour[f.e.came_from]; g.lineWidth = 1.7; g.beginPath(); g.moveTo(...tail); g.lineTo(...head); g.stroke(); g.beginPath(); disc(...head, 2.1); g.fill(); return true;
    }
    function names(A, busy) {
      const n = from => number(all.filter(d => d.from === from).length) + " venter", down = 17 / scale ** 0.6; g.globalAlpha = A;
      for (const from of ["eu", "storting"]) { const [x, y] = HUB[from], under = y + Math.max(24, HUB[from].r) + 11; write(NAME[from], x, under, { bold: true, size: 15, colour: colour[from] }); write(n(from), x, under + down, { colour: colour.soft }); }
      write(NAME.ministry, 8, 522 - down, { bold: true, size: 15, align: "left", colour: colour.ministry }); write(n("ministry"), 8, 522, { align: "left", colour: colour.soft });
      if (!busy) for (const [r, words] of [[0.3, "Lover"], [0.76, "Forskrifter"]]) { const q = see(point(r, turn, null)); write(words, q[0], q[1], { bold: true, size: 12 }); }
      if (one && !busy && N.sides.get(one.side)) { const x = N.sides.get(one.side), q = see(point(1, x.mid, x)); write(x.name, q[0], q[1] - 12, { bold: true }); }
    }
    function pastMonths(B, now) {
      const air = new Set(flying.map(f => f.e)), count = new Map(); for (let i = 0; i < next; i++) if (!air.has(events[i])) count.set(events[i].date.slice(0, 7), (count.get(events[i].date.slice(0, 7)) || 0) + 1);
      for (const from of FROM) { g.fillStyle = colour[from]; g.globalAlpha = B * (pick && pick !== from ? 0.13 : land ? 0.35 : 1); g.beginPath(); for (let i = 0; i < next; i++) if (events[i].came_from === from && !air.has(events[i])) disc(...events[i].stack, 2.05); g.fill(); }
      for (const f of flying) { const u = Math.min(1, (now - f.t) / 750), y = 30 + (f.e.stack[1] - 30) * u * u; g.globalAlpha = B * 0.9; g.strokeStyle = g.fillStyle = colour[f.e.came_from]; g.lineWidth = 1.4; g.beginPath(); g.moveTo(f.e.stack[0], y - 12 * u); g.lineTo(f.e.stack[0], y); g.stroke(); g.beginPath(); disc(f.e.stack[0], y, 2.05); g.fill(); }
      g.globalAlpha = B; g.strokeStyle = colour.ink; g.lineWidth = 1.5; g.beginPath(); g.moveTo(8, 456); g.lineTo(552, 456); g.stroke();
      Y.cols.forEach((c, i) => { const n = count.get(c.key) || 0; write(c.name, c.x, 471, { size: 12 }); if (!i || c.year !== Y.cols[i - 1].year) write(c.year, c.x, 490, { size: 12, colour: colour.soft }); if (n) write(number(n), c.x, 436 - Math.ceil(n / Y.across) * Y.gap, { bold: true }); });
    }
    function calendar(B) {
      const rule = (y, c, w) => { g.strokeStyle = c; g.lineWidth = w; g.beginPath(); g.moveTo(8, y); g.lineTo(552, y); g.stroke(); }; g.globalAlpha = B; rule(BASE, colour.ink, 1.5); rule(436, colour.line, 1); const most = Math.max(...C.cols.map(c => c.up.length), 0);
      for (const c of C.cols) { write(c.name, c.x, BASE + 15, { size: 12, bold: c.day }); if (c.up.length) write(number(c.up.length), c.x, c.top, { bold: true, size: c.up.length === most ? 20 : 13 }); }
      if (C.eu) write("Fra EU, uten norsk dato: " + number(C.eu), 12, 449, { align: "left", size: 12, colour: colour.soft }); if (C.rest) write("Uten dato: " + number(C.rest), 550, 449, { align: "right", size: 12, colour: colour.soft });
    }

    const wake = () => { if (!frame) frame = requestAnimationFrame(draw); };
    const say = () => { since = performance.now(); says.replaceChildren(...(one ? sayDot(one, rule) : land ? sayRule(land, land.waits.length) : pick && year ? sayYear(events.filter(e => e.came_from === pick), p.chips.find(c => c.key === pick).name) : pick ? sayPick(all.filter(fits), p.chips.find(c => c.key === pick).name) : sayAll(all, N && past))); };
    function mark() {
      p.title.textContent = year ? "Det som er endret, én prikk for hver endring" : TITLE[view]; p.views.forEach((b, i) => b.setAttribute("aria-pressed", String(i === view))); for (const c of p.chips) { c.node.setAttribute("aria-pressed", String(c.key === pick)); const n = year ? events.filter(e => e.came_from === c.key).length : c.n; c.node.hidden = !n; c.node.lastChild.textContent = c.name + " " + number(n); }
      p.go.hidden = !events.length; p.go.textContent = playing ? "Hopp over" : year ? "Vis det som venter" : "Spill av siste år";
      if (!playing) p.under.textContent = year ? "Siste tolv måneder, måned for måned. Trykk på en prikk for å se hva som ble endret." : view ? "Over streken: trer i kraft. Under: frister og datoer for forslag." : (events.length ? "Prikker med farge: endret siste tolv måneder. " : "") + "Dra for å snu pyramiden.";
    }
    const show = () => { mark(); say(); wake(); };
    function finish() { playing = false; const now = performance.now(); for (const f of flying) light(f.e, now); flying = []; while (next < events.length) light(events[next++], now - 600); turn = wrap(turn); show(); }
    function play() { for (const n of N.rules) n.lit = null; next = 0; flying = []; spent = 0; one = land = pick = goal = null; year = view === 1; playing = true; played = true; show(); }
    function open(d) { if (playing) finish(); one = d; land = null; if (d && !view) { const a = d.rules && d.rules.length ? d.rules[0].a : N && N.sides.get(d.side) ? N.sides.get(d.side).mid : null; if (a !== null) goal = turn + wrap(a - turn); } say(); wake(); }

    p.rest = () => { if (playing) finish(); };
    p.go.addEventListener("click", () => { if (playing) finish(); else if (year) { year = false; land = pick = null; show(); } else play(); });
    p.views.forEach((b, i) => { if (!N && !i) b.hidden = true; b.addEventListener("click", () => { if (playing) finish(); view = i; if (year) pick = null; year = false; land = null; show(); }); });
    p.chips.forEach(c => c.node.addEventListener("click", () => { if (playing) finish(); pick = pick === c.key ? null : c.key; one = land = null; show(); }));
    let drag = null;
    canvas.addEventListener("pointerdown", e => { drag = { x: e.clientX, turn, far: 0 }; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener("pointermove", e => { if (!drag || view || playing) return; const d = e.clientX - drag.x; drag.far = Math.max(drag.far, Math.abs(d)); if (drag.far > 5) { goal = null; turn = drag.turn - d / scale / 170; wake(); } });
    canvas.addEventListener("pointercancel", () => { drag = null; });
    canvas.addEventListener("pointerup", e => {
      const was = drag; drag = null; if (!was || was.far > 5) return; if (playing) { finish(); return; }
      const box = canvas.getBoundingClientRect(), x = (e.clientX - box.left) / scale, y = (e.clientY - box.top) / scale, reach = 12 / scale ** 0.7; let best = null, near = reach;
      if (year) { for (const v of events) if (!pick || v.came_from === pick) { const far = Math.hypot(v.stack[0] - x, v.stack[1] - y); if (far < near) { near = far; best = v.n; } } one = null; land = best === land ? null : best; say(); wake(); return; }
      for (const d of all) if (fits(d)) { const far = Math.hypot(d.x - x, d.y - y) + (d.back ? 3 : 0); if (far < near) { near = far; best = d; } }
      if (best) { open(best === one ? null : best); return; }
      if (N && !view) for (const n of N.rules) if (n.seen && front(n.on)) { const far = Math.hypot(n.seen[0] - x, n.seen[1] - y) - (n.lit ? 2 : 0); if (far < near) { near = far; best = n; } }
      one = null; land = best === land ? null : best; say(); wake();
    });
    const line = [...all].sort(order);
    canvas.addEventListener("keydown", e => {
      const by = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key]; if (e.key === "Escape") { if (playing) finish(); one = land = null; say(); wake(); return; } if (!by) return; e.preventDefault(); if (playing) finish();
      if (year) { const i = events.findIndex(v => v.n === land); let j = i; do j = (j + by + events.length) % events.length; while (events[j].n === land && j !== i); land = events[j].n; say(); wake(); return; }
      const some = line.filter(fits), i = some.indexOf(one); if (some.length) open(some[i < 0 ? 0 : (i + by + some.length) % some.length]);
    });
    const size = () => { const w = canvas.clientWidth, dots = Math.min(2.5, devicePixelRatio || 1); if (!w) return; canvas.width = Math.round(w * dots); canvas.height = Math.round(w * dots * H / W); scale = w / W; wake(); };
    const recolour = () => { colours(); wake(); }, night = matchMedia("(prefers-color-scheme: dark)"), measure = new ResizeObserver(size), theme = new MutationObserver(recolour);
    function left() { measure.disconnect(); theme.disconnect(); night.removeEventListener("change", recolour); }
    measure.observe(canvas); theme.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] }); night.addEventListener("change", recolour);
    colours(); size(); if (!events.length || played || still()) finish(); else play();
  }

  // The text comes first: the data is asked for when the page is at rest and the picture is near the screen, and the year is played when it is seen.
  function start(p) {
    const seen = (margin, then) => { const watch = new IntersectionObserver(rows => { if (rows.some(r => r.isIntersecting)) { watch.disconnect(); then(); } }, margin); watch.observe(p.canvas); };
    seen({ rootMargin: "200px" }, async () => {
      if (window.requestIdleCallback) await new Promise(done => requestIdleCallback(done, { timeout: 2000 }));
      let old = false;   // the page is older than the files that are published: only a new load helps
      const lost = [], or = what => error => { if (error && error.reload) old = true; if (error && (error.failed || error.reload)) lost.push(what); return null; };   // not fetched is said; not in this build is left out
      const [model, past] = await Promise.all([fetchPart("twin").then(() => pyramidView.load()).then(() => pyramidView.model()).catch(or("pyramiden")), api("/past-year-changes").then(b => b.data).catch(or("det siste årets endringer"))]);
      if (p.canvas.isConnected) seen({ threshold: 0.4 }, () => { run(p, model, past); if (lost.length) p.says.before(notFetched(lost.join(" og "), () => old ? location.reload() : route(), old ? "Last siden på nytt" : undefined)); });   // without the pyramid the calendar still stands
    });
  }
  return { dots, columns, months, sayDot, sayRule, sayAll, part, start, places };
})();
