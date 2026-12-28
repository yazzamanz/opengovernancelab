// ---- the outlook (the owner, 22 Dec 2026): will it be harder or easier for this kommune, in pictures ------------------------------
// The top of a kommune's page. The height of the way is what the services in the sack take, for each person aged 19 to 66, against
// today: SSB's people times today's amount per resident. No income ahead is in the data, so this is never a forecast of a budget, and
// the page says so. MODEL is plain functions (tests/test_portal_outlook.py), PICTURES draw, PARTS are the sections, PAGE joins them.
const ROBEK_NEAR = 1;   // per cent of the income: from here the page tells of overspending also when the kommune is not in the register. The project's choice, not the law's.
const outlook = (() => {
const s = (tag, attrs, ...children) => svg(tag, Object.fromEntries(Object.entries(attrs || {}).filter(a => a[1] !== null && a[1] !== undefined && a[1] !== false)), ...children);
const nf = (n, d = 0) => n.toLocaleString("nb-NO", { minimumFractionDigits: d, maximumFractionDigits: d });
const sign = (n, d = 0) => { const r = Number(n.toFixed(d)); return (r > 0 ? "+" : r < 0 ? "−" : "") + nf(Math.abs(r), d); };
const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

// ---- MODEL ------------------------------------------------------------------------------------------------------------------
const AHEAD = [2030, 2040, 2050];
const ALTS = { LLML: ["Lav", "lav vekst"], MMMM: ["Middels", "hovedalternativet"], HHMH: ["Høy", "høy vekst"] };
const LOADS = [   // bottom of the sack first
  { id: "helse", name: "Barnevern og helsestasjon", lines: ["cost:barnevern", "cost:helsestasjon-skolehelse"], who: "barn og unge" },
  { id: "barnehage", name: "Barnehage", lines: ["cost:barnehage"], who: "1–5 år" },
  { id: "skole", name: "Skole og SFO", lines: ["cost:grunnskole", "cost:skolefritidsordning"], who: "6–15 år" },
  { id: "eldre", name: "Eldreomsorg", lines: ["cost:omsorg-aktivisering", "cost:omsorg-hjemme", "cost:omsorg-institusjon"], who: "80 år og eldre" }];
const lineCount = ["null", "én", "to", "tre", "fire", "fem", "seks", "sju", "åtte", "ni"][LOADS.reduce((n, l) => n + l.lines.length, 0)];
const AGES = [["1-5", "1–5 år", "Barnehagebarn"], ["6-15", "6–15 år", "Skolebarn"], ["16-18", "16–18 år", "Ungdom"], ["19-66", "19–66 år", "Arbeidsfør alder"], ["67-79", "67–79 år", "Yngre eldre"], ["80+", "80 år og eldre", "De eldste"]];

// `whole` is the answer of /v1/kommuner/{code}; `lines` are the kommune's own lines of cost, each with its forecast. `ok` is false when one
// figure is missing: a sack without one of its services would look lighter than it is.
function modelOf(whole, lines, name) {
  const people = {}, cost = {}, registered = whole.population.find(r => r.series === "registered"), now = registered ? Number(registered.year) : null, years = [now, ...AHEAD];
  for (const r of whole.population) (people[r.series] ||= {})[r.group_id.replace("group:age:", "") + "|" + r.year] = r.residents;
  const residents = (g, alt, y) => (people[y === now ? "registered" : alt] || {})[g + "|" + y] ?? null;
  let complete = now !== null && now < AHEAD[0];
  for (const load of LOADS) { const at = cost[load.id] = {};
    for (const id of load.lines) { const line = lines.find(l => l.cost_id === id);
      for (const alt of Object.keys(ALTS)) for (const y of AHEAD) { const f = line && line.forecast.find(x => x.alternative === alt && Number(x.year) === y);
        if (!f || f.net_at_unchanged_cost_per_resident === null || f.net_change === null) { complete = false; continue; }
        at[alt + y] = (at[alt + y] || 0) + f.net_at_unchanged_cost_per_resident;
        if (y === AHEAD[0]) at["now" + alt] = (at["now" + alt] || 0) + f.net_at_unchanged_cost_per_resident - f.net_change; } } }
  const costOf = (id, alt, y, lever = {}) => y === now ? cost[id]["now" + alt] ?? 0 : (cost[id][alt + y] ?? 0) * (1 + (lever[id] || 0) / 100);
  const total = (alt, y, lever) => LOADS.reduce((n, l) => n + costOf(l.id, alt, y, lever), 0);
  // the load on each person of working age, today = 0
  const press = (alt, y, lever) => y === now ? 0 : (total(alt, y, lever) / total(alt, now)) / (residents("19-66", alt, y) / residents("19-66", alt, now)) - 1;
  const share = (id, alt, y, lever) => costOf(id, alt, y, lever) / total(alt, now) / (residents("19-66", alt, y) / residents("19-66", alt, now));
  const change = (g, alt, y) => { const today = residents(g, alt, now), then = residents(g, alt, y); return today && then !== null ? then / today - 1 : null; };
  const ok = complete && total("MMMM", now) > 0 && Object.keys(ALTS).every(a => years.every(y => AGES.every(([g]) => residents(g, a, y) !== null) && residents("19-66", a, y) > 0 && residents("80+", a, y) > 0));
  return { name, now, years, figures: whole.key_figures, robek: whole.robek || null, buildings: whole.buildings || [], residents, costOf, total, press, share, change, ok };
}

// What the head says: which way the load goes, and nothing about how bad that is. There are no steps such as "a little" or "much": a word
// for each would be a judgement of the kommune, not a count (decided on PR 413, 22 Dec 2026). Under half a per cent is no change.
const wayOf = x => Math.abs(x) < .005 ? { word: "like mye", dir: 0 } : x > 0 ? { word: "mer", dir: 1 } : { word: "mindre", dir: -1 };
function amountWords(x) {
  const a = Math.abs(x), w = [[.08, "noen få prosent"], [.12, "en tidel"], [.17, "en syvendedel"], [.225, "en femdel"], [.29, "en firedel"], [.37, "en tredel"], [.45, "fire tideler"], [.56, "halvparten"], [.71, "to tredeler"], [.87, "tre firedeler"], [1.12, "dobbelt så mye"]].find(p => a < p[0]);
  if (!w) return "mer enn dobbelt så mye"; return w[1].startsWith("dobbelt") ? "om lag dobbelt så mye" : (w[1].startsWith("noen") ? "" : "om lag ") + w[1] + (x > 0 ? " mer" : " mindre");
}
function causesOf(m, st) {   // the service that adds or takes most, then those who carry
  const { alt, year } = st, byLoad = LOADS.map(l => ({ l, d: m.costOf(l.id, alt, year) - m.costOf(l.id, alt, m.now) })), all = m.total(alt, m.now), out = [];
  const most = byLoad.reduce((x, y) => Math.abs(y.d) > Math.abs(x.d) ? y : x);
  const who = { eldre: "på 80 år og eldre", skole: "skolebarn", barnehage: "barnehagebarn", helse: "barn og unge" }[most.l.id];
  if (Math.abs(most.d) / all >= .02) out.push([most.d > 0 ? 1 : -1, (most.d > 0 ? "Flere " : "Færre ") + who]);
  const w = m.change("19-66", alt, year); out.push(Math.abs(w) < .02 ? [0, "Omtrent like mange i arbeidsfør alder"] : [w > 0 ? 1 : -1, (w > 0 ? "Flere" : "Færre") + " i arbeidsfør alder"]);
  return out;
}
// The steepest stretch of the way: the period with the largest yearly rise, when that is at least one point a year.
const steepest = (ys, years) => { const p = [0, 1, 2].map(i => ({ i, rate: (ys[i + 1] - ys[i]) / (years[i + 1] - years[i]) })).sort((a, b) => b.rate - a.rate)[0]; return p.rate >= .01 ? p : null; };

// The years between which the area the kommune reported moved by more than a quarter. The figure per square metre then moves without the
// kommune spending more or less (issue #778). Only a year and the one right after it are compared. The limit is the project's choice.
const AREA_JUMP = .25;
const areaJumps = buildings => buildings.filter(r => r.owned_m2).sort((x, y) => x.year.localeCompare(y.year)).flatMap((r, i, all) => i && Number(r.year) - Number(all[i - 1].year) === 1 && Math.abs(r.owned_m2 / all[i - 1].owned_m2 - 1) > AREA_JUMP
  ? [{ from: all[i - 1].year, to: r.year, before: all[i - 1].owned_m2, after: r.owned_m2 }] : []);

const KEY_TABLE = ["https://www.ssb.no/statbank/table/12143", "SSB, tabell 12143"];
// What to be aware of. Always SSB's main alternative and today's level: the controls do not change it. A rule each; nearest in time first.
function watchOf(m) {
  const out = [], alt = "MMMM", at = (g, y) => m.residents(g, alt, y), add = (order, weight, o) => out.push({ order, weight, ...o });
  const first = (g, limits, least = 0) => { for (const [y, limit] of limits) { const c = m.change(g, alt, y); if (c === null) continue; if (c / limit >= 1 - 1e-9 && Math.abs(at(g, y) - at(g, m.now)) >= least) return { y, c, w: c / limit }; } return null; };
  const last = f => m.figures.filter(r => r.figure === f && r.value !== null).sort((a, b) => a.year.localeCompare(b.year)).slice(-3);
  const people = g => ({ bars: [[at(g, m.now), "nå"], [at(g, 2030), "2030"], [at(g, 2040), "2040"]] });
  const fromTo = (g, y) => `SSB venter ${nf(at(g, y), 0)} i ${y}. I dag er det ${nf(at(g, m.now), 0)}.`;
  const result = last("net_operating_result"), r = result.at(-1);
  if (r && r.value < 0) add(m.now, 3 - r.value, { title: "Driften gikk i minus", text: `I ${r.year} var utgiftene større enn inntektene, når renter og avdrag er med.${result.filter(x => x.value < 0).length > 1 ? " Det er ikke første gang på tre år." : ""}`, mini: { a: r.country, b: r.value, la: "landet", lb: "her" }, to: ["k-okonomi", "Se økonomien"] });
  const f = last("free_reserve").at(-1);
  if (f && f.country !== null && f.value < f.country / 2) add(m.now, 2, { title: `Disposisjonsfond: ${nf(f.value, 1)} prosent her, ${nf(f.country, 1)} i landet`, text: `Av brutto driftsinntekter i ${f.year}. Fondet er penger kommunen kan bruke fritt.`, source: KEY_TABLE, mini: { a: f.country, b: f.value, la: "landet", lb: "her" }, to: ["k-okonomi", "Se økonomien"] });
  const d = last("net_loan_debt").at(-1);
  if (d && d.country !== null && d.value > d.country * 1.25) add(m.now, 1, { title: `Netto lånegjeld: ${nf(d.value, 1)} prosent her, ${nf(d.country, 1)} i landet`, text: `Av brutto driftsinntekter i ${d.year}.`, source: KEY_TABLE, mini: { a: d.country, b: d.value, la: "landet", lb: "her" }, to: ["k-okonomi", "Se økonomien"] });
  const over = last("uncovered_overspending").at(-1), used = over ? Math.max(0, -over.value) : 0, limit = m.robek ? m.robek.limit_pct : null;   // no picture against the limit: SSB counts the foretak too, the law does not
  if (m.robek && m.robek.listed) add(m.now, 100, { title: `Kommunen sto i ROBEK ${day(m.robek.as_of)}`, text: `Staten må godkjenne nye lån og kontrollerer budsjettet. Kommunestyret må vedta en tiltaksplan.`, to: ["k-robek", "Se hva det betyr"] });
  else if (m.robek && limit !== null && used >= ROBEK_NEAR) add(m.now, 50, { title: `Merforbruk på ${nf(used, 1)} prosent som ikke er dekket inn`, text: `Tallet er regnet av inntektene i ${over.year}. En kommune skal i ROBEK når det er større enn ${nf(limit)} prosent, men loven teller bare kommunekassen. SSBs tall har med kommunens foretak, så det avgjør ikke om kommunen skal inn.`, source: KEY_TABLE, to: ["k-robek", "Se hva det betyr"] });
  let low = null;   // the buildings take a place only when there is room: they must not push out a warning about people or the economy
  const b = m.buildings.filter(r => r.maintenance_per_m2 !== null).sort((x, y) => x.year.localeCompare(y.year)).at(-1), jump = b && areaJumps(m.buildings).find(j => j.to === b.year);   // only into the year warned about: an older jump does not explain its figure
  if (b && b.maintenance_per_m2_without_oslo && b.maintenance_per_m2 < b.maintenance_per_m2_without_oslo / 2) low = { order: m.now, weight: .5, title: `Vedlikehold av bygg: ${nf(b.maintenance_per_m2)} kroner per kvadratmeter her, ${nf(b.maintenance_per_m2_without_oslo)} i landet uten Oslo`, text: `Gjelder byggene kommunen eide i ${b.year}. Vi har satt grensen for å varsle på halvparten av tallet for landet uten Oslo.${jump ? ` Arealet kommunen har rapportert til SSB, gikk fra ${nf(jump.before)} kvadratmeter i ${jump.from} til ${nf(jump.after)} i ${jump.to}. Da kan tallet endre seg uten at dere bruker mer eller mindre. Sjekk arealet dere har rapportert.` : ""}`, source: ["https://www.ssb.no/statbank/table/12051", "SSB, tabell 12051"], also: jump ? ["https://www.ssb.no/statbank/table/11906", "tabell 11906"] : null, mini: { a: b.maintenance_per_m2_without_oslo, b: b.maintenance_per_m2, la: "uten Oslo", lb: "her" }, to: ["k-bygg", "Se byggene"] };
  if (!m.ok) return [...out, ...(low ? [low] : [])].sort((x, y) => y.weight - x.weight);
  const old = first("80+", [[2030, .2], [2040, .5]]);
  if (old) add(old.y, old.w, { title: "Mange flere på 80 år og eldre", text: fromTo("80+", old.y), mini: people("80+", old.y), to: ["service_area:omsorgstjenester", "Se eldreomsorgen"] });
  const fewer = first("19-66", [[2030, -.03], [2040, -.05]]);
  if (fewer) add(fewer.y, fewer.w, { title: "Færre i arbeidsfør alder", text: "Tallet på innbyggere fra 19 til 66 år går ned. Det er dem bakken deler på.", mini: people("19-66", fewer.y), to: ["k-folk", "Se innbyggerne"] });
  const more = first("19-66", [[2030, .03], [2040, .05]]);
  if (more) add(more.y, more.w, { title: "Flere i arbeidsfør alder", text: "Tallet på innbyggere fra 19 til 66 år går opp. Det er dem bakken deler på.", mini: people("19-66", more.y), to: ["k-folk", "Se innbyggerne"] });
  for (const [g, up, down, id, link] of [["6-15", "Flere skolebarn", "Færre skolebarn", "grunnskole", "Se grunnskolen"], ["1-5", "Flere barnehagebarn", "Færre barnehagebarn", "barnehage", "Se barnehagene"]]) {
    const p = first(g, [[2030, .1], [2040, .15]], 10), n = first(g, [[2030, -.1], [2040, -.15]], 10), one = p && n ? (p.y <= n.y ? p : n) : p || n; if (!one) continue;
    add(one.y, one.w, { title: one.c > 0 ? up : down, text: one.c > 0 ? fromTo(g, one.y) : "Bildet lar utgiften følge antall barn ned. Det er en forenkling i regnestykket.", mini: people(g, one.y), to: ["service_area:" + id, link] }); }
  const ys = m.years.map(y => m.press(alt, y)), easy = [1, 2].find(i => ys[i] <= 0 && ys.slice(i + 1).some(v => v >= .1));
  if (easy) { const j = ys.findIndex((v, i) => i > easy && v >= .1); add(m.years[easy], 9, { title: (ys[easy] < -.005 ? "Mindre" : "Like mye") + " å bære først, mer siden", text: `Rundt ${m.years[easy]} er det ikke mer å bære enn i dag. Mot ${m.years[j]} snur det.`, mini: { bars: [[1, "nå"], [1 + ys[easy], String(m.years[easy])], [1 + ys[j], String(m.years[j])]] }, to: ["k-veien", "Se veien"] }); }
  const steep = steepest(ys, m.years);
  if (steep && steep.i > 0 && easy === undefined && out.length < 5) add(m.years[steep.i], 8, { title: `Brattest fra ${m.years[steep.i]} til ${m.years[steep.i + 1]}`, text: `Fram til ${m.years[steep.i]} stiger det saktere. Stolpene viser hvor fort det stiger.`, mini: { bars: [0, 1, 2].map(i => [(ys[i + 1] - ys[i]) / (m.years[i + 1] - m.years[i]), String(m.years[i + 1])]) }, to: ["k-veien", "Se veien"] });
  const signs = new Set(Object.keys(ALTS).map(a => m.press(a, 2040) > 0));
  if (signs.size > 1) add(2040, 9, { title: "Retningen er usikker", text: "SSBs lave og høye alternativ peker hver sin vei for 2040. Prøv alle tre før dere planlegger for ett.", mini: { bars: [[1, "nå"], [1 + Math.min(...Object.keys(ALTS).map(a => m.press(a, 2040))), "lavest"], [1 + Math.max(...Object.keys(ALTS).map(a => m.press(a, 2040))), "høyest"]] }, to: ["k-veien", "Prøv alternativene"] });
  const nearest = (x, y) => x.order - y.order || y.weight - x.weight, kept = out.sort(nearest).slice(0, 5);
  return low && kept.length < 5 ? [...kept, low].sort(nearest) : kept;
}

// ---- PICTURES ---------------------------------------------------------------------------------------------------------------
const mix = (a, b, t) => Array.isArray(a) ? a.map((v, i) => mix(v, b[i], t)) : a + (b - a) * t;
function smooth(ys, years) {   // a monotone curve through the four years: it never makes a top or a dip that is not in the data
  const n = years.length, h = [], d = [], t = []; for (let i = 0; i < n - 1; i++) { h[i] = years[i + 1] - years[i]; d[i] = (ys[i + 1] - ys[i]) / h[i]; }
  t[0] = d[0]; t[n - 1] = d[n - 2]; for (let i = 1; i < n - 1; i++) t[i] = d[i - 1] * d[i] <= 0 ? 0 : 3 * (h[i - 1] + h[i]) / ((2 * h[i] + h[i - 1]) / d[i - 1] + (h[i] + 2 * h[i - 1]) / d[i]);
  return x => { let i = 0; while (i < n - 2 && x > years[i + 1]) i++; const u = (x - years[i]) / h[i], u2 = u * u, u3 = u2 * u; return (2 * u3 - 3 * u2 + 1) * ys[i] + (u3 - 2 * u2 + u) * h[i] * t[i] + (3 * u2 - 2 * u3) * ys[i + 1] + (u3 - u2) * h[i] * t[i + 1]; };
}
const linear = (ys, x, years) => { let i = 0; while (i < years.length - 2 && x > years[i + 1]) i++; return mix(ys[i], ys[i + 1], (x - years[i]) / (years[i + 1] - years[i])); };
const person = (x, y, h, fill, extra = {}) => s("g", { transform: `translate(${x} ${y}) scale(${h / 40})`, ...extra }, s("circle", { cx: 0, cy: -34, r: 5.6, fill }), s("path", { d: "M-8 -18a8 8 0 0 1 16 0v7a2.5 2.5 0 0 1-3.5 2.3V-2a2 2 0 0 1-2 2h-5a2 2 0 0 1-2-2v-6.700a2.500 2.500 0 0 1-3.500-2.300z", fill }));
const elder = (x, y, h, fill) => s("g", {}, person(x, y, h, fill), s("path", { d: `M${x + h * .3} ${y}V${y - h * .42}q0-${h * .09}-${h * .09}-${h * .09}`, fill: "none", stroke: fill, "stroke-width": h * .07, "stroke-linecap": "round" }));
const arrow = (dir, cls) => s("svg", { viewBox: "0 0 24 24", "aria-hidden": "true", class: cls, fill: "none", stroke: "currentColor", "stroke-width": 3, "stroke-linecap": "round", "stroke-linejoin": "round" }, s("path", { d: dir > 0 ? "M4 19 19 5M9 5h10v10" : dir < 0 ? "M4 5l15 14M9 19h10V9" : "M3 12h17M14 6l6 6-6 6" }));

// One person of working age, with a sack as large as the load. `parts` are the sizes of the four layers; today's sack is 1.
function walker(x, y, k, parts, step, ghost) {
  const sum = parts.reduce((a, b) => a + b, 0), unit = 34, ink = ghost ? "var(--ghost)" : "var(--ink)", lean = ghost ? 5 : Math.min(17, 5 + Math.max(0, sum - 1) * 14), sw = Math.sin(step) * 9; let at = -23;
  const g = s("g", { transform: `translate(${x} ${y}) scale(${k})`, "aria-hidden": "true" }), line = (d, w) => s("path", { d, fill: "none", stroke: ink, "stroke-width": w, "stroke-linecap": "round", "stroke-linejoin": "round" });
  const body = s("g", { transform: `rotate(${lean} 0 -22)` });
  parts.forEach((p, i) => { const h = p * unit; if (h < .6) return; body.append(s("rect", { x: -31, y: at - h + 1, width: 23, height: Math.max(.6, h - 1.6), rx: Math.min(3.5, h / 3), fill: ghost ? "var(--ghost)" : `var(--v-${LOADS[i].id})`, opacity: ghost ? .65 : null })); at -= h; });
  body.append(line("M-8 -44Q3 -44 1 -30", 2.6), line("M0 -23V-43", 10.5), s("circle", { cx: 3, cy: -57, r: 7.2, fill: ink }), line("M1 -42 13 -31", 4.2));
  g.append(line(`M0 -22 ${3 + sw * .6} -11 ${sw - 3} -1.500`, 5.2), line(`M0 -22 ${4 - sw * .6} -11 ${5 - sw} -1.500`, 5.2), body, line(`M${16 + lean * .25} -${36 - lean * .3}L${19 + lean * .3} 0`, 2.2)); return g;
}

const extra = (tall, wide) => Math.max(0, tall - 1.4) * 34 * (wide ? 1.55 : 1.02);
// The way ahead. v: { main, lo, hi, plain, parts, year, step }
function drawLand(svg, m, v, W, wide) {
  const top = v.top, k = wide ? 1.55 : 1.02, headroom = wide ? 128 : 96, H = v.height, left = wide ? 74 : 44, right = wide ? 74 : 40, base = H, low = v.low;
  const X = y => left + (y - m.now) / (AHEAD[2] - m.now) * (W - left - right), Y = p => base - (p - low) / (top - low) * (base - headroom - extra(v.tall, wide));
  const main = smooth(v.main, m.years), xs = Array.from({ length: (AHEAD[2] - m.now) * 3 + 1 }, (_, i) => m.now + i / 3), P = f => xs.map(x => X(x).toFixed(1) + " " + Y(f(x)).toFixed(1)).join("L");
  const edge = f => `0 ${Y(f(m.now)).toFixed(1)}L${P(f)}L${W} ${Y(f(2050)).toFixed(1)}`, lo = smooth(v.lo, m.years), hi = smooth(v.hi, m.years);
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.setAttribute("height", H);
  const parts = [s("defs", {}, s("linearGradient", { id: "k-hill", x1: 0, y1: 0, x2: 0, y2: 1 }, s("stop", { offset: 0, "stop-color": "var(--hill-1)" }), s("stop", { offset: 1, "stop-color": "var(--hill-2)" })))];
  parts.push(s("path", { d: `M${edge(main)}L${W} ${H}L0 ${H}Z`, fill: "url(#k-hill)" }));
  // the mist: between SSB's low and high alternative
  const back = [...xs].reverse().map(x => X(x).toFixed(1) + " " + Y(lo(x)).toFixed(1)).join("L");
  parts.push(s("path", { d: `M${P(hi)}L${W} ${Y(hi(2050)).toFixed(1)}L${W} ${Y(lo(2050)).toFixed(1)}L${back}Z`, fill: "var(--fog)", opacity: "var(--fog-o)" }), s("path", { d: "M" + edge(hi), fill: "none", stroke: "var(--fogline)", "stroke-width": 1.2 }), s("path", { d: "M" + edge(lo), fill: "none", stroke: "var(--fogline)", "stroke-width": 1.2 }));
  // today's level and the marks above it
  const level = (p, words, strong) => { if (p > top - .02) return; const y = Y(p), at = strong ? { x: 10 } : { x: W - 10, "text-anchor": "end" }; parts.push(s("path", { d: `M${wide && !strong ? W * .6 : 0} ${y}H${W}`, stroke: "var(--ink)", "stroke-width": strong ? 1.6 : 1, opacity: strong ? .75 : .16 }), s("text", { ...at, y: y + 17, "font-weight": strong ? 600 : 400 }, words)); };
  level(0, "Som i dag", true); if (Math.abs(v.main[3] - .5) > .09 && (wide || top < 1)) level(.5, "Halvparten mer"); level(1, "Dobbelt så mye");
  if (v.changed) parts.push(s("path", { d: "M" + P(smooth(v.plain, m.years)), fill: "none", stroke: "var(--ink)", "stroke-width": 1.6, "stroke-dasharray": "2 6", "stroke-linecap": "round" }));
  parts.push(s("path", { d: `M${edge(main)}`, fill: "none", stroke: "var(--ridge)", "stroke-width": 3.5, "stroke-linejoin": "round" }));
  const steep = steepest(v.main, m.years);
  if (steep && steep.i > 0) { const a = m.years[steep.i], b = m.years[steep.i + 1], c = (a + b) / 2; parts.push(s("path", { d: "M" + xs.filter(x => x >= a && x <= b).map(x => X(x) + " " + Y(main(x))).join("L"), fill: "none", stroke: "var(--ridge)", "stroke-width": wide ? 9 : 7, "stroke-linecap": "round" }), s("text", { x: Math.min(W - 88, X(c) + 6), y: Math.min(H - 6, Y(main(c)) + (wide ? 34 : 28)), "font-weight": 600, class: "halo on-hill" }, "Brattest her")); }
  for (const y of AHEAD) parts.push(s("path", { d: `M${X(y)} ${Y(main(y)) + 8}V${H}`, stroke: "var(--ridge)", "stroke-width": 1, opacity: .45 }), s("circle", { cx: X(y), cy: Y(main(y)), r: 6, fill: "var(--ridge)", stroke: "var(--bg)", "stroke-width": 2 }));
  parts.push(walker(X(m.now) + 6, Y(0) - 2, k, LOADS.map((_, i) => v.parts[0][i]), 0, true), walker(X(v.year), Y(main(v.year)) - 5, k, LOADS.map((_, i) => linear(v.parts.map(p => p[i]), v.year, m.years)), v.step, false));
  svg.replaceChildren(...parts); return { X, Y };
}

// ---- PARTS ------------------------------------------------------------------------------------------------------------------
const tip = el("div", { class: "o-tip not-in-note", hidden: "" });
const hideTip = () => { tip.hidden = true; };
const hideOnEscape = e => { if (e.key === "Escape") hideTip(); };
function withTip(node, lines) {   // the same words are always in the text or the table too
  const show = () => { tip.replaceChildren(...lines().flatMap(([b, t]) => [el("div", {}, el("b", {}, b), " " + t)])); tip.hidden = false; const r = node.getBoundingClientRect(), w = tip.offsetWidth; tip.style.left = Math.max(8, Math.min(innerWidth - w - 8, r.left + r.width / 2 - w / 2)) + "px"; tip.style.top = Math.max(8, r.top - tip.offsetHeight - 8) + "px";
    addEventListener("scroll", hideTip, { capture: true, passive: true }); addEventListener("pointerdown", hideTip, true); addEventListener("keydown", hideOnEscape); };   // the same listener is only ever added once
  // A mouse shows it by resting on the picture. A finger never "leaves", so a tap shows it, and a scroll, a tap elsewhere or Escape takes it away.
  node.addEventListener("pointerenter", e => { if (e.pointerType !== "touch") show(); });
  node.addEventListener("pointerleave", e => { if (e.pointerType !== "touch") hideTip(); });
  node.addEventListener("pointerup", e => { if (e.pointerType === "touch") show(); });
  return node;
}
function radios(name, legend, options, value, on) { return el("fieldset", { class: "o-seg not-in-note" }, el("legend", {}, legend), el("div", { class: "opts" }, options.map(([v, words]) => { const i = el("input", { type: "radio", name, value: v, checked: v === value }); i.addEventListener("change", () => on(v)); return el("label", {}, i, words); }))); }

function verdictPart(m, st) {
  const x = m.press(st.alt, st.year, st.lever), v = wayOf(x), chosen = Object.values(st.lever).some(Boolean);
  const how = v.dir === 0 ? "Like mye som i dag" : amountWords(x) + " enn i dag", text = how.charAt(0).toUpperCase() + how.slice(1).replace("så mye enn i dag", "så mye som i dag") + ", hvis tjenestene skal være som nå.";
  const signs = new Set(Object.keys(ALTS).map(a => m.press(a, st.year, st.lever) > 0)).size > 1;
  return [el("h2", {}, `Mot ${st.year} får hver i arbeidsfør alder ${v.word} å `, el("span", { class: "o-end" }, "bære\u00a0", arrow(v.dir))),
    el("p", { class: "lead" }, chosen ? text.replace("hvis tjenestene skal være som nå", "med endringene du har valgt") : text),
    el("ul", { class: "o-causes", "aria-label": "Hvorfor" }, causesOf(m, st).map(([d, w]) => el("li", {}, arrow(d), w)), signs ? el("li", {}, "Usikkert: SSBs alternativer spriker") : null)];
}

function packPart(m, st, on) {   // the sack: each layer now and then, and one control a layer
  const { alt, year, lever } = st, max = Math.max(...LOADS.flatMap(l => Object.keys(ALTS).flatMap(a => AHEAD.map(y => m.costOf(l.id, a, y) * 1.2)))), mill = n => nf(n / 1000, n < 10000 ? 1 : 0) + " mill. kr";
  return [...LOADS].reverse().map(l => { const now = m.costOf(l.id, alt, m.now), then = m.costOf(l.id, alt, year, lever), p = lever[l.id] || 0, pc = n => (Math.max(0, n) / max * 100).toFixed(2) + "%";
    const step = (d, sym, w) => { const b = el("button", { type: "button", "data-key": l.id + "|" + d, disabled: Math.abs(p + d) > 20 }, el("span", { "aria-hidden": "true" }, sym), el("span", { class: "o-sr" }, `${l.name}: 5 prosent ${w} per innbygger`)); b.addEventListener("click", () => on(l.id, p + d)); return b; };
    return el("li", {}, el("div", { class: "name" }, el("span", { class: "key", style: `background:var(--v-${l.id})` }), l.name),
      el("div", { class: "o-step" }, step(-5, "−", "mindre"), el("output", {}, p ? [el("b", {}, sign(p) + " %"), "per innbygger"] : ["som i dag"]), step(5, "+", "mer")),
      withTip(s("svg", { role: "img", "aria-label": `${mill(now)} i dag, ${mill(then)} i ${year}` }, s("rect", { x: 0, y: 4, width: pc(then), height: 18, rx: 4, fill: `var(--v-${l.id})` }), s("rect", { x: 0, y: 26, width: pc(now), height: 5, rx: 2.5, fill: "var(--ghost)" })), () => [[mill(then), "i " + year], [mill(now), "i dag"]])); });
}

function carryPart(m, st, W) {   // how many of working age stand behind each person of 80 or more
  const per = y => m.residents("19-66", st.alt, y) / m.residents("80+", st.alt, y), a = per(m.now), b = per(st.year), n = Math.ceil(Math.max(a, b) - .05), gap = Math.min(40, (W - 62) / n), h = Math.min(48, gap * 1.9);
  const row = (v, words) => { const g = s("svg", { height: h + 6, viewBox: `0 0 ${W} ${h + 6}`, role: "img", "aria-label": `${words}: ${nf(v, 1)} i arbeidsfør alder for hver på 80 år eller mer` }, elder(16, h + 2, h, "var(--v-eldre)"));
    for (let i = 0; i < n; i++) { const x = 62 + gap * (i + .5), part = Math.max(0, Math.min(1, v - i)), id = "k-c" + words.replace(/\W/g, "") + i; g.append(person(x, h + 2, h, "var(--bg)", { stroke: "var(--ghost)", "stroke-width": 60 / h }));   // an outline: told apart from a filled one, and seen on the page
      if (part > .02) g.append(s("clipPath", { id }, s("rect", { x: x - h * .22, y: 0, width: h * .44 * part, height: h + 6 })), s("g", { "clip-path": `url(#${id})` }, person(x, h + 2, h, "var(--ridge)"))); }
    return el("div", {}, el("p", { class: "lab" }, words), g); };
  return [el("h3", {}, b < a - .3 ? "Færre å dele på for hver på 80 år og eldre" : b > a + .3 ? "Flere å dele på for hver på 80 år og eldre" : "Omtrent like mange å dele på"), row(a, "I dag"), row(b, "I " + st.year), el("div", { class: "o-key" }, el("span", {}, "Én med stokk er én på 80 år eller mer. De andre er 19–66 år."))];
}
function peoplePart(m, st, W) {   // each age group against today
  const top = Math.max(.3, ...AGES.flatMap(([g]) => Object.keys(ALTS).flatMap(a => AHEAD.map(y => Math.abs(m.change(g, a, y) || 0))))), lowest = Math.min(-.1, ...AGES.flatMap(([g]) => Object.keys(ALTS).flatMap(a => AHEAD.map(y => m.change(g, a, y) || 0))));
  const rowH = 46, x0 = 126, room = W - x0 - 50, zero = x0 + 44 + (room - 44) * (-lowest / (top - lowest)), k = (W - 52 - zero) / top, H = AGES.length * rowH + 22;
  const g = s("svg", { class: "o-people", viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": `Endring i innbyggere fra i dag til ${st.year}: ` + AGES.map(([a, words]) => `${words} ${sign(m.residents(a, st.alt, st.year) - m.residents(a, st.alt, m.now))}`).join(", ") });
  g.append(s("text", { x: zero, y: 12, "text-anchor": "middle", class: "s" }, "I dag"));
  AGES.forEach(([a, words, who], i) => { const y = 22 + i * rowH, c = m.change(a, st.alt, st.year) || 0, d = m.residents(a, st.alt, st.year) - m.residents(a, st.alt, m.now), w = Math.max(1.5, Math.abs(c) * k), up = c >= 0, r = Math.min(4, w);
    const bar = s("path", { d: up ? `M${zero} ${y + 10}h${w - r}q${r} 0 ${r} ${r}v${20 - 2 * r}q0 ${r} ${-r} ${r}H${zero}z` : `M${zero} ${y + 10}h${-(w - r)}q${-r} 0 ${-r} ${r}v${20 - 2 * r}q0 ${r} ${r} ${r}H${zero}z`, fill: a === "80+" ? "var(--v-eldre)" : a === "19-66" ? "var(--ridge)" : "var(--ghost)" });
    g.append(withTip(s("g", {}, s("rect", { x: 0, y, width: W, height: rowH, fill: "transparent" }), s("text", { x: 0, y: y + 18, "font-weight": 500 }, who), s("text", { x: 0, y: y + 35, class: "s" }, words), bar, s("text", { x: up ? zero + w + 7 : zero - w - 7, y: y + 25, "text-anchor": up ? "start" : "end" }, sign(d) || "0")), () => [[nf(m.residents(a, st.alt, m.now)), "i dag"], [nf(m.residents(a, st.alt, st.year)), "i " + st.year], [sign(c * 100) + " %", ""]])); });
  g.append(s("path", { d: `M${zero} 20V${H}`, stroke: "var(--soft)", "stroke-width": 1.2 })); return g;
}

function miniOf({ a, b, la, lb, bars = [[a, la], [b, lb]] }) {   // small columns: now and later, or the country and here
  const v = bars.map(x => x[0]), top = Math.max(...v, 0), bottom = Math.min(...v, 0), k = 62 / (top - bottom || 1), zero = 4 + top * k, cw = 108 / bars.length, w = bars.length > 2 ? 22 : 26;
  return s("svg", { class: "mini", viewBox: "0 0 108 88", "aria-hidden": "true" }, bars.map(([n, words], i) => [s("rect", { x: cw * (i + .5) - w / 2, y: n >= 0 ? zero - n * k : zero, width: w, height: Math.max(2, Math.abs(n) * k), rx: 3, fill: i ? "var(--ridge)" : "var(--ghost)" }), s("text", { x: cw * (i + .5), y: 84, "text-anchor": "middle" }, words)]), s("path", { d: `M0 ${zero}H108`, stroke: "var(--soft)" }));
}
// Two people side by side: the sack today and the sack in the chosen year. The line shows the sack before the reader's change.
function sacksPart(svg, m, v, W) {
  const k = Math.min(2.3, 230 / (34 + 34 * v.tall)), H = Math.ceil((40 + 34 * Math.max(1.35, v.tall)) * k) + 30, g = H - 26, xa = W * .3, xb = W * .72, now = v.parts[0], then = LOADS.map((_, i) => linear(v.parts.map(p => p[i]), v.year, m.years)), before = LOADS.map((_, i) => linear(v.before.map(p => p[i]), v.year, m.years)).reduce((a, b) => a + b, 0), sum = then.reduce((a, b) => a + b, 0);
  const word = (x, w) => s("text", { x, y: H - 5, "text-anchor": "middle", "font-weight": 600 }, w), lean = Math.min(17, 5 + Math.max(0, sum - 1) * 14);
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.setAttribute("height", H);
  svg.replaceChildren(s("path", { d: `M0 ${g}H${W}`, stroke: "var(--soft)", "stroke-width": 1.5 }), walker(xa, g, k, now, 0, true), walker(xb, g, k, then, .9, false), v.changed ? s("path", { transform: `translate(${xb} ${g}) scale(${k}) rotate(${lean} 0 -22)`, d: `M-38 ${-22 - before * 34}h36`, stroke: "var(--ink)", "stroke-width": 1.4, "stroke-dasharray": "3 2.5" }) : "", word(xa, "I dag"), word(xb, String(v.goalYear)));
}
// The rise from today to the chosen year, and how much of it the reader's change takes away or adds.
function riseBar(before, after) {
  const top = Math.max(before, after, .0001), lo = Math.max(0, Math.min(before, after)), hi = Math.max(before, after, 0), pc = n => (n / top * 100).toFixed(1) + "%", more = after > before;
  return s("svg", { class: "o-rise", height: 22, "aria-hidden": "true" }, s("rect", { x: 0, y: 3, width: pc(lo), height: 16, rx: 4, fill: "var(--ridge)" }), hi - lo > .0005 ? s("rect", { x: `calc(${pc(lo)} + 2px)`, y: 4, width: `calc(${pc(hi - lo)} - 4px)`, height: 14, rx: 3, fill: more ? "var(--ink)" : "none", stroke: "var(--ink)", "stroke-width": 1.5, "stroke-dasharray": more ? null : "4 3", style: `x:calc(${pc(lo)} + 2px);width:max(2px, calc(${pc(hi - lo)} - 4px))` }) : "");
}
const jumpTo = id => { const to = document.getElementById(id); if (to) { to.scrollIntoView(); to.focus({ preventScroll: true }); } };
const lead = (code, [to, words]) => to.startsWith("service_area:") ? link("service-area-kommune/" + enc(to) + "/" + enc(code), words) : el("button", { type: "button", class: "o-link", onclick: () => jumpTo(to) }, words);
function watchPart(m, items, code) {
  return el("section", { class: "o-sec", id: "k-varsel", tabindex: "-1" }, el("h2", {}, "Vær oppmerksom på"), el("p", {}, items.length ? "Det som ligger nærmest i tid, står først." + (m.ok ? " Gjelder SSBs hovedalternativ og dagens tjenester." : "") : "Ingen av grensene siden ser etter, er passert her. Det betyr ikke at alt er avklart: siden ser bare på innbyggere, noen få økonomitall, ROBEK og vedlikehold av bygg."),
    el("ul", { class: "o-watch" }, items.map(w => el("li", w.mini ? {} : { class: "plain" }, w.mini ? miniOf(w.mini) : null, el("div", {}, el("span", { class: "when" }, w.order === m.now ? "Nå" : "Innen " + w.order), el("h3", {}, w.title), el("p", {}, w.text, w.source ? [" ", outside(w.source[0], w.source[1]), w.also ? [" og ", outside(w.also[0], w.also[1])] : null] : null), lead(code, w.to))))), items.length ? ssbTables("12367", "07459", "14746", "12143") : null);
}

const word = (r, more, less, same) => r.country === null ? "SSB har ikke landets tall" : Math.abs(r.value - r.country) <= Math.abs(r.country) * .1 ? same + " landet" : (r.value > r.country ? more : less) + " enn landet";
const ECO = { net_operating_result: ["Går driften i pluss?", r => r.value < 0 ? "Nei, minus" : r.value > 0 ? "Ja, pluss" : "Akkurat i null"], free_reserve: ["Har dere noe å gå på?", r => word(r, "Mer", "Mindre", "Omtrent som")],
  net_loan_debt: ["Hvor mye lån har dere?", r => word(r, "Mer", "Mindre", "Omtrent som")] };
// One figure through the years, the kommune as columns and the country as a line across. `rows` are in the order of the years.
function economyChart(figure, label, rows, name) {
  const last = rows.filter(r => r.value !== null).at(-1), vals = rows.flatMap(r => [r.value ?? 0, r.country ?? 0]), top = Math.max(...vals, 0), bottom = Math.min(...vals, 0), W = 300, k = 110 / (top - bottom || 1), zero = 6 + top * k, cw = W / Math.max(1, rows.length);
  if (!last) return [el("h3", {}, ECO[figure][0]), el("p", { class: "soft" }, "SSB har ikke tall for " + label.toLowerCase() + " her.")];
  const g = s("svg", { viewBox: `0 0 ${W} 142`, role: "img", "aria-label": `${label}, prosent av inntektene. ` + rows.map(r => `${r.year}: ${r.value === null ? "mangler" : nf(r.value, 1)}, landet ${r.country === null ? "mangler" : nf(r.country, 1)}`).join(". ") });
  rows.forEach((r, i) => { const x = i * cw + cw / 2, h = Math.abs(r.value || 0) * k, y = r.country === null ? 0 : zero - r.country * k;
    g.append(withTip(s("g", {}, s("rect", { x: x - cw / 2, y: 0, width: cw, height: 142, fill: "transparent" }),
      r.value === null ? s("text", { x, y: zero - 8, "text-anchor": "middle" }, "–") : s("rect", { x: x - 12, y: r.value >= 0 ? zero - h : zero, width: 24, height: Math.max(2, h), rx: Math.min(4, h / 2), fill: r === last ? "var(--ridge)" : "var(--ghost)" }),
      r.country === null ? null : [s("path", { d: `M${x - 20} ${y}h40`, stroke: "var(--bg)", "stroke-width": 6 }), s("path", { d: `M${x - 20} ${y}h40`, stroke: "var(--ink)", "stroke-width": 2.5 })],
      s("text", { x, y: 138, "text-anchor": "middle" }, r.year)), () => [[r.value === null ? "Mangler" : nf(r.value, 1) + " %", name], [r.country === null ? "–" : nf(r.country, 1) + " %", "landet"]])); });
  g.append(s("path", { d: `M0 ${zero}H${W}`, stroke: "var(--soft)" }));
  return [el("h3", {}, ECO[figure][0]), el("p", { class: "say" }, `${ECO[figure][1](last)} i ${last.year}`), g];
}
const countryKey = () => el("span", { class: "not-in-note" }, s("svg", { width: 24, height: 10, "aria-hidden": "true" }, s("path", { d: "M0 5h24", stroke: "var(--ink)", "stroke-width": 2.5 })), "Landet samlet");
function tablePart(m, st) {
  const levers = LOADS.filter(l => st.lever[l.id]).map(l => `${l.name.toLowerCase()} ${sign(st.lever[l.id])} % per innbygger`).join(", ");
  return el("div", { class: "figures-wrap", tabindex: "0", role: "region", "aria-label": "Tallene bak bildet" }, el("table", { class: "figures" }, el("caption", {}, "Endring fra i dag, i prosent. " + ALTS[st.alt][1][0].toUpperCase() + ALTS[st.alt][1].slice(1) + (levers ? ", med dine endringer: " + levers + "." : ", uendrede tjenester.")),
    el("thead", {}, el("tr", {}, [el("td"), ...AHEAD.map(h => el("th", { scope: "col" }, String(h)))])), el("tbody", {}, [["Det tjenestene tar", y => m.total(st.alt, y, st.lever) / m.total(st.alt, m.now) - 1], ["Folk i arbeidsfør alder", y => m.change("19-66", st.alt, y)], ["Å bære for hver av dem", y => m.press(st.alt, y, st.lever)], ...Object.entries(ALTS).filter(([a]) => a !== st.alt).map(([a, w]) => [`Det samme, ${w[1]}`, y => m.press(a, y, st.lever)])].map(([w, f]) => el("tr", {}, el("th", { scope: "row" }, w), AHEAD.map(y => el("td", {}, sign(f(y) * 100) + " %")))))));
}

// ---- PAGE -------------------------------------------------------------------------------------------------------------------
let running = 0, off = null;
// Draws into `root`, which must already be on the page: the pictures take their size from it. `economy` is the section of the accounts.
function draw(root, { whole, lines, name, code, robek, state, economy, jumps }) {
  running++; const mine = running; off?.abort(); off = new AbortController(); tip.hidden = true;
  const m = modelOf(whole, lines, name), st = { year: 2040, alt: "MMMM", lever: {} }, watch = watchOf(m);
  if (!m.ok) { root.replaceChildren(el("p", { id: "k-veien", tabindex: "-1" }, "SSB mangler tall for å tegne veien videre for " + name + "."), jumps, watchPart(m, watch, code), robek || "", state || "", economy || "", tip); return; }
  // One scale for every year and alternative, so that a steeper way always means more to carry. Only a choice that goes outside it widens it.
  const all = Object.keys(ALTS).flatMap(a => m.years.map(y => m.press(a, y))), top = Math.max(.6, Math.max(...all) + .08), tall = Math.max(...all) + 1;
  const goal = () => { const line = (a, lever) => m.years.map(y => m.press(a, y, lever)), three = Object.keys(ALTS).map(a => line(a, st.lever));
    const now = three.flat();
    return { top: Math.max(top, Math.max(...now) + .05), low: Math.min(-.25, Math.min(...now) - .05), tall: Math.max(tall, Math.max(...now) + 1), main: line(st.alt, st.lever), lo: m.years.map((_, i) => Math.min(...three.map(t => t[i]))), hi: m.years.map((_, i) => Math.max(...three.map(t => t[i]))), plain: line(st.alt), parts: m.years.map(y => LOADS.map(l => m.share(l.id, st.alt, y, y === m.now ? {} : st.lever))), before: m.years.map(y => LOADS.map(l => m.share(l.id, st.alt, y, {}))), year: st.year }; };
  const head = el("div", { class: "o-words", "aria-live": "polite" }), land = s("svg", { class: "o-land", "aria-hidden": "true" }), years = el("fieldset", { class: "o-years not-in-note" }, el("legend", { class: "o-sr" }, "Velg år på veien"), el("span", { class: "today", "aria-hidden": "true" }, "Nå"));
  const pack = el("ul", { class: "o-pack" }), sacks = s("svg", { class: "o-sacks", "aria-hidden": "true" }), carry = el("div", { class: "o-carry" }), people = el("div", {}), table = el("div", {}), result = el("div", { class: "o-result" }), rise = el("div", { class: "o-riseb" }), said = el("strong", {}), reset = el("button", { type: "button", class: "o-reset", hidden: "" }, "Tilbake til i dag"), folkTitle = el("h2", {}), packText = el("p", {});
  for (const y of AHEAD) { const i = el("input", { type: "radio", name: "k-aar", value: y, checked: y === st.year }); i.addEventListener("change", () => { st.year = y; update(); }); years.append(el("label", { "data-year": y }, i, String(y))); }
  let height = 0; const early = Math.max(0, ...Object.keys(ALTS).map(a => m.press(a, 2030)));
  const heightFor = wide => { if (!wide) return 304; const share = (early + .25) / (top + .25), room = 128 + extra(tall, true), words = head.parentElement.offsetHeight; return height = Math.max(height, 540, Math.ceil((words + 122 - room * share) / (1 - share))); };
  let shown = { ...goal(), year: calm() ? st.year : m.now + .01 }, frame = 0;
  const paint = v => { const W = Math.round(land.parentElement.clientWidth), wide = W >= 840, { X } = drawLand(land, m, { ...v, height: heightFor(wide), step: v.step || 0, changed: Object.values(st.lever).some(Boolean) }, W, wide); if (sacks.parentElement) sacksPart(sacks, m, { ...v, goalYear: st.year, changed: Object.values(st.lever).some(Boolean) }, sacks.parentElement.clientWidth); years.querySelector(".today").style.left = X(m.now) - (wide ? 0 : 12) + "px"; years.querySelectorAll("label").forEach(l => { l.style.left = Math.min(W - 34, X(+l.dataset.year)) + "px"; }); };
  const go = () => { cancelAnimationFrame(frame); const from = shown, to = goal(), t0 = performance.now(), far = Math.abs(to.year - from.year), ms = calm() ? 0 : far > .5 ? 700 + far * 40 : 350;
    const tick = now => { if (mine !== running || !root.isConnected) return; const t = ms ? Math.min(1, Math.max(0, (now - t0) / ms)) : 1, e = t < .5 ? 2 * t * t : 1 - (2 - 2 * t) ** 2 / 2; shown = Object.fromEntries(Object.keys(to).map(k => [k, mix(from[k], to[k], e)])); paint({ ...shown, step: t < 1 && far > .5 ? e * far * 1.6 : .9 }); if (t < 1) frame = requestAnimationFrame(tick); }; tick(t0); };
  const change = (id, p) => { st.lever = { ...st.lever, [id]: p }; if (!p) delete st.lever[id]; const key = document.activeElement?.dataset.key; update(); const b = pack.querySelector(`[data-key="${key}"]`); (b?.disabled ? pack.querySelector(`[data-key="${id}|${key.endsWith("-5") ? 5 : -5}"]`) : b)?.focus({ preventScroll: true }); };
  reset.addEventListener("click", () => { st.lever = {}; update(); pack.querySelector("button")?.focus({ preventScroll: true }); });
  const measure = () => { carry.replaceChildren(...carryPart(m, st, carry.clientWidth || 320)); people.replaceChildren(peoplePart(m, st, people.clientWidth || 320)); };
  function update() { tip.hidden = true; head.replaceChildren(...verdictPart(m, st)); pack.replaceChildren(...packPart(m, st, change)); table.replaceChildren(tablePart(m, st)); measure();
    const some = Object.values(st.lever).some(Boolean), before = m.press(st.alt, st.year), after = m.press(st.alt, st.year, st.lever); reset.hidden = !some;
    const a = wayOf(after), nil = Math.abs(after - before) < .0005;
    said.textContent = !some ? "Trykk pluss eller minus, og se hva det gjør med sekken." : nil ? "Endringene veier hverandre opp." : `Valget gir hver ${after < before ? "mindre" : "mer"} å bære. Mot ${st.year} blir det ${a.dir ? a.word + " enn" : "like mye som"} i dag.`;
    rise.replaceChildren(...(some && before > .05 && !nil ? [el("p", { class: "soft" }, after < before ? "Stigningen fra i dag. Det stiplede er det valget tar bort:" : "Stigningen fra i dag. Det mørke er det valget legger til:"), riseBar(before, after), el("p", { class: "soft" }, `${sign(before * 100)} % uten valget, ${sign(after * 100)} % med. Siden vet ikke hva valget gjør med tilbudet.`)] : some ? [el("p", { class: "soft" }, `${sign(before * 100)} % uten valget, ${sign(after * 100)} % med. Siden vet ikke hva valget gjør med tilbudet.`)] : []));
    folkTitle.textContent = `Hvem bor her i ${st.year}?`; packText.textContent = `Tykk strek er ${st.year}. Tynn grå strek er i dag. Prøv hva som skjer om dere bruker mer eller mindre per innbygger.`; go(); }
  root.replaceChildren(
    el("section", { id: "k-veien", tabindex: "-1", "aria-label": "Veien videre" }, el("div", { class: "o-scene" }, el("div", { class: "o-verdict" }, head, watch.length ? el("button", { type: "button", class: "o-link", onclick: () => jumpTo("k-varsel") }, `${watch.length} ting å være oppmerksom på`) : null), land, years),
      el("div", { class: "o-under" }, radios("k-alt", "Befolkningsvekst", Object.entries(ALTS).map(([a, w]) => [a, w[0]]), st.alt, a => { st.alt = a; update(); }),
        el("p", { class: "o-honest" }, "Bratt bakke og stor sekk betyr mer å bære for hver på 19–66 år, i dagens priser. Det lyse feltet viser hvor usikkert det er. ", el("strong", {}, "Dette er ikke en budsjettprognose: "), "inntektene framover er ikke med."), ssbTables("12367", "07459", "14746")),
      el("details", {}, el("summary", {}, "Tallene og regelen bak"),
        el("p", { class: "soft" }, `Prosjektets regnestykke: det ${lineCount} tjenester koster per innbygger i dag, ganget med SSBs antall innbyggere i aldersgruppen, delt på dem som er 19–66 år. Overskriften sier bare om det blir mer eller mindre enn i dag, ikke om det er bra eller dårlig. Brattest er perioden som stiger mest per år. SSB har tall for 2030, 2040 og 2050; kurven mellom dem er tegnet.`),
        el("p", { class: "soft" }, "Det svakeste punktet: all eldreomsorg følger tallet på dem som er 80 år og eldre. Mange som får omsorgstjenester, er yngre. Friskere eldre, nye måter å jobbe på og høyere lønn er heller ikke med. Bakken kan ikke sammenlignes med bakken i en annen kommune."), table)),
    jumps, watchPart(m, watch, code), robek || "", state || "",
    el("section", { class: "o-sec not-in-note", id: "k-sekken", tabindex: "-1" }, el("h2", {}, "Pakk om sekken"), packText, el("div", { class: "o-packing" }, el("div", { class: "o-stage" }, sacks, result), pack), ssbTables("12367", "07459", "14746")),
    el("section", { class: "o-sec not-in-note", id: "k-folk", tabindex: "-1" }, folkTitle, el("div", { class: "o-two" }, carry, el("div", {}, el("h3", {}, "Hvem blir det flere og færre av?"), people)), ssbTables("07459", "14746")),
    economy || "", tip);
  result.append(said, rise, reset); update();
  let w = innerWidth; addEventListener("resize", () => { if (!root.isConnected) { off.abort(); return; } if (innerWidth === w) return; w = innerWidth; height = 0; paint({ ...shown, step: .9 }); measure(); }, { signal: off.signal });
}
return { modelOf, wayOf, amountWords, causesOf, watchOf, steepest, smooth, areaJumps, economyChart, countryKey, draw };
})();
