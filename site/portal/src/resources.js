// ---- oil, gas, electricity, fish and minerals year by year: what was, what is, and what the publisher itself expects (issue #1120). ----
// Every figure is a source's own (/v1/reference-series). The page draws them, adds nothing and makes no forecast. A forecast is a dashed line with a dot where the publisher
// skips years, and the same figures stand in a table under each picture. Years a source leaves out are not joined by a line.
const naturalResources = (() => {
  const NS = "http://www.w3.org/2000/svg";
  const svg = (tag, attrs, ...inside) => { const n = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs || {})) if (v !== null && v !== undefined) n.setAttribute(k, v); n.append(...inside.flat(5).filter(x => x !== null && x !== undefined && x !== false)); return n; };
  const COLOURS = ["var(--v-skole)", "var(--v-eldre)", "var(--v-barnehage)", "var(--v-helse)"];   // four that are told apart also by those who do not see all colours, by day and by night
  // The pictures of each sector: heading, what it shows, and up to four series, each with the word for it in this picture. The rest of a group is in the table (`also`).
  const PICTURES = {
    oil_gas: [
      { title: "Så mye olje og gass kommer opp", lines: [["oil-gas-oil", "Olje"], ["oil-gas-gas", "Gass"], ["oil-gas-ngl", "Våtgass"], ["oil-gas-condensate", "Kondensat"]] },
      { title: "Samlet, med anslag til 2035", dated: true, lines: [["oil-gas-total", "Olje og gass i alt"]], also: ["oil-gas-ahead-reserves", "oil-gas-ahead-fields", "oil-gas-ahead-discoveries", "oil-gas-ahead-undiscovered"] },
      { title: "Det staten har fått inn", lines: [["oil-gas-state-income", "Statens inntekter"]] },
      { title: "Det selskapene bruker på sokkelen", lines: [["oil-gas-investments", "Investeringer"], ["oil-gas-operations", "Drift"], ["oil-gas-exploration", "Leting"]] }],
    electricity: [
      { title: "Strøm laget i Norge", lines: [["ssb-production", "Målt (SSB)"], ["nve-production", "NVE venter"], ["statnett-production", "Statnett venter"]] },
      { title: "Strøm brukt i Norge", lines: [["ssb-use", "Målt (SSB)"], ["nve-use", "NVE venter"], ["statnett-use", "Statnett venter"]], also: ["statnett-use-low", "statnett-use-high-surplus", "statnett-use-high-deficit"] },
      { title: "Hva strømmen er laget av", lines: [["ssb-water", "Vann"], ["ssb-wind", "Vind"], ["ssb-heat", "Varme"], ["ssb-sun", "Sol"]], also: ["nve-water", "nve-wind", "nve-sea-wind", "nve-sun", "statnett-water", "statnett-wind", "statnett-sea-wind", "statnett-sun"] },
      { title: "Hvem som bruker strømmen", lines: [["ssb-households", "Husholdninger"], ["ssb-industry", "Kraftintensiv industri"], ["ssb-petroleum", "Olje og gass"], ["ssb-information", "IT og kommunikasjon"]],
        also: ["ssb-transport", "nve-industry", "nve-transport", "nve-data-centres", "nve-petroleum", "statnett-industry", "statnett-transport", "statnett-data-centres", "statnett-petroleum"] },
      { title: "Strøm over grensen", lines: [["ssb-sold", "Solgt til andre land"], ["ssb-bought", "Kjøpt fra andre land"]] },
      // One picture for each price area: what it made and what it used. SSB has them from 2020.
      ...[["no1", "Sørøst-Norge"], ["no2", "Sørvest-Norge"], ["no3", "Midt-Norge"], ["no4", "Nord-Norge"], ["no5", "Vest-Norge"]].map(([a, name]) => ({ title: `Strøm i ${name} (${a.toUpperCase()})`, lines: [["ssb-made-" + a, "Laget"], ["ssb-used-" + a, "Brukt"]] }))],
    // SSB has the first years of farmed fish and Fiskeridirektoratet the rest: `before` is drawn only for the years the line itself does not have.
    fish_farming: [
      { title: "Fisk fra oppdrett", lines: [["farmed-salmon", "Laks", "ssb-salmon"], ["farmed-trout", "Regnbueørret", "ssb-trout"]] },
      { title: "Verdien av fisk fra oppdrett", lines: [["farmed-salmon-value", "Laks"], ["farmed-trout-value", "Regnbueørret"]] }],
    fishing: [
      { title: "Fangst fra norske fartøy", lines: [["catch", "All fangst"]], also: ["catch-seaweed"] },
      { title: "Fire viktige fiskeslag", lines: [["catch-herring", "Sild"], ["catch-capelin", "Lodde"], ["catch-cod", "Torsk"], ["catch-mackerel", "Makrell"]] },
      { title: "Verdien av fangsten", lines: [["catch-value", "All fangst"]] }],
    minerals: [
      { title: "Verdien av mineralene som er solgt", lines: [["minerals-value-building", "Pukk, sand og grus"], ["minerals-value-metal", "Malm med metall"], ["minerals-value-industrial", "Til industrien"], ["minerals-value-stone", "Naturstein"]], also: ["minerals-value-coal", "minerals-value"] },
      { title: "Så mye er solgt", lines: [["minerals-sold-building", "Pukk, sand og grus"], ["minerals-sold-metal", "Malm med metall"], ["minerals-sold-industrial", "Til industrien"]] }] };
  const SCENARIO = { basisbanen: "NVEs hovedanslag", Medium: "Statnetts hovedanslag", "Lav vekst": "Statnett: lav vekst", "Høy med overskudd": "Statnett: høy vekst, nok kraft", "Høy med underskudd": "Statnett: høy vekst, for lite kraft" };
  const nf = (n, d = 1) => Number(n).toLocaleString("nb-NO", { maximumFractionDigits: d });
  // The source's unit -> how many of it go in the unit the page uses, and what that is called. A unit that is not here is shown as it stands.
  const SHOWN = { MWh: [1e6, "TWh"], GWh: [1000, "TWh"], tonn: [1000, "tusen tonn"], "1000 kr": [1e6, "milliarder kroner, priser det året"], "millioner kroner": [1000, "milliarder kroner, priser det året"] };
  const shownAs = (s, v) => v / (SHOWN[s.unit] || [1])[0], said = (s, v) => nf(shownAs(s, v)), unitOf = s => (SHOWN[s.unit] || [1, s.unit])[1];
  const capital = t => t.charAt(0).toUpperCase() + t.slice(1);
  const last = (s, kind) => s.values.filter(v => v.kind === kind).at(-1);

  // One picture. It is drawn as wide as the place it stands in, so that the letters are the same size on a phone.
  function picture(lines, unit) {
    const all = lines.flatMap(l => l.points), from = Math.min(...all.map(p => p.year)), to = Math.max(...all.map(p => p.year)), high = Math.max(...all.map(p => p.v), 0);
    const ten = 10 ** Math.floor(Math.log10(high / 4 || 1)), step = [1, 2, 2.5, 5, 10].map(x => x * ten).find(x => high / x <= 5), top = Math.ceil(high / step - 1e-9) * step;
    const drawing = svg("svg", { role: "img", "aria-label": lines.map(l => { const a = l.points[0], b = l.points.at(-1); return `${l.word}: ${nf(a.v)} i ${a.year}, ${nf(b.v)} i ${b.year}${b.kind === "forecast" ? " (anslag)" : ""}`; }).join(". ") + ". " + capital(unit) + ". Alle tallene står i tabellen under." });
    const now = el("p", { class: "nr-now not-in-note", "aria-hidden": "true" });
    const rest = () => now.replaceChildren("Pek på bildet for å se tallene for ett år.");
    let width = 0, X = null;
    const mark = svg("path", { class: "nr-at" });
    function draw() {
      const W = width, H = 230, left = 44, right = 10, above = 10, below = 24;
      X = y => left + (y - from) / (to - from || 1) * (W - left - right); const Y = v => above + (1 - v / top) * (H - above - below);
      const ticks = Array.from({ length: Math.round(top / step) + 1 }, (_, i) => i * step), every = [1, 2, 5, 10, 20].find(n => (to - from) / n <= (W < 420 ? 5 : 8)), years = Array.from({ length: to - from + 1 }, (_, i) => from + i).filter(y => y % every === 0);
      drawing.setAttribute("viewBox", `0 0 ${W} ${H}`); drawing.setAttribute("height", H);
      const at = p => X(p.year).toFixed(1) + " " + Y(p.v).toFixed(1);
      drawing.replaceChildren(...ticks.flatMap(v => [svg("path", { d: `M${left} ${Y(v)}H${W - right}`, class: "grid" }), svg("text", { x: left - 6, y: Y(v) + 4, "text-anchor": "end" }, nf(v))]),
        ...years.map(y => svg("text", { x: X(y), y: H - 6, "text-anchor": X(y) > W - 22 ? "end" : "middle" }, String(y))), mark,
        ...lines.flatMap(l => l.points.flatMap((p, i) => { const q = l.points[i - 1], ahead = p.kind === "forecast", alone = !q || p.from !== q.from || p.year - q.year > 1 && !ahead;
          return [q && !alone ? svg("path", { d: "M" + at(q) + "L" + at(p), class: ahead ? "nr-line nr-ahead" : "nr-line", stroke: l.colour }) : null,
            alone && (!l.points[i + 1] || l.points[i + 1].from !== p.from || l.points[i + 1].year - p.year > 1) || ahead && (i === l.points.length - 1 || q && p.year - q.year > 1 || l.points[i + 1].year - p.year > 1) ? svg("circle", { cx: X(p.year), cy: Y(p.v), r: 4, class: "nr-dot", fill: l.colour }) : null].filter(Boolean); })));
      mark.setAttribute("d", "");
    }
    const point = e => { if (!X) return; const b = drawing.getBoundingClientRect(), years = [...new Set(all.map(p => p.year))], x = e.clientX - b.left, year = years.reduce((a, y) => Math.abs(X(y) - x) < Math.abs(X(a) - x) ? y : a, years[0]);
      mark.setAttribute("d", `M${X(year)} 10V206`);
      now.replaceChildren(el("strong", {}, String(year)), ": ", lines.map(l => [l, l.points.find(p => p.year === year)]).filter(([, p]) => p).map(([l, p]) => l.word + " " + nf(p.v) + (p.kind === "forecast" ? " (anslag)" : "")).join(", ")); };
    drawing.addEventListener("pointermove", point); drawing.addEventListener("pointerdown", point);
    drawing.addEventListener("pointerleave", e => { if (e.pointerType === "touch") return; mark.setAttribute("d", ""); rest(); });
    rest();
    return { nodes: [drawing, now], begin() { new ResizeObserver(() => { const w = Math.round(drawing.parentNode.clientWidth - 28); if (w > 0 && w !== width) { width = w; draw(); } }).observe(drawing.parentNode); } };
  }

  const heading = s => s.title + (s.scenario ? " (" + (SCENARIO[s.scenario] || s.publisher + ": " + s.scenario) + ")" : "");
  const alike = (series, s) => series.some(o => o !== s && o.title === s.title) && !s.scenario;   // two publishers, one title: say whose it is
  function numbers(series, title) {   // the years down, a column for each series; a forecast says so in the cell
    const years = [...new Set(series.flatMap(s => s.values.map(v => v.year)))].sort((a, b) => b - a), of = new Map(series.map(s => [s.id, new Map(s.values.map(v => [v.year, v]))]));
    return el("div", { class: "nr-scroll", tabindex: "0", role: "region", "aria-label": "Tabell: " + title }, el("table", { class: "rows plain" }, el("caption", {}, title + ", " + unitOf(series[0]) + ". Tomt felt: kilden har ikke tall for det året."),
      el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "År"), series.map(s => el("th", { scope: "col", class: "num" }, heading(s) + (alike(series, s) ? ", " + s.publisher : ""))))),
      el("tbody", {}, years.map(y => el("tr", {}, el("th", { scope: "row" }, String(y)), series.map(s => { const v = of.get(s.id).get(y); return el("td", { class: v ? "num" : "num nr-none", "data-head": heading(s) + (alike(series, s) ? ", " + s.publisher : "") }, v ? [said(s, v.value), v.kind === "forecast" ? el("span", { class: "soft" }, " anslag") : null] : ""); }))))));
  }
  function from(series) {   // who says so, where, and the day it was read: one line for each place
    const places = new Map();
    for (const s of series) { const k = s.page + "|" + (s.edition || ""); if (!places.has(k)) places.set(k, s); }
    return el("p", { class: "soft" }, "Kilde: ", [...places.values()].map((s, i) => [i ? "; " : "", outside(s.page, s.publisher), s.edition ? ", " + s.edition : "", ", lest " + day(s.read_on)]), ".");
  }
  function drawn(p, held) {
    const lines = p.lines.map(([id, word, before], i) => ({ s: held.get(id) || held.get(before), before: held.get(id) && held.get(before), word, colour: COLOURS[i] })).filter(l => l.s);
    if (!lines.length) return null;
    for (const l of lines) { const point = s => v => ({ year: v.year, kind: v.kind, v: shownAs(s, v.value), from: s.publisher }), first = l.s.values[0].year;
      l.points = [...(l.before ? l.before.values.filter(v => v.year < first).map(point(l.before)) : []), ...l.s.values.map(point(l.s))]; }
    const shown = lines.map(l => l.s), whole = [...shown, ...lines.map(l => l.before).filter(Boolean), ...(p.also || []).map(id => held.get(id)).filter(Boolean)], unit = unitOf(shown[0]), ahead = lines.some(l => l.points.some(q => q.kind === "forecast")), was = lines.some(l => l.points.some(q => q.kind === "measured"));
    const end = Math.max(...shown.flatMap(s => s.values.map(v => v.year))), title = p.dated ? p.title.replace(/\d{4}$/, end) : p.title, pic = picture(lines, unit);
    const notes = new Map();   // the words of a note -> the series they are about: several can share one
    for (const s of whole) for (const t of [s.note, shown.includes(s) ? null : s.summed]) if (t) notes.set(t, [...new Set([...(notes.get(t) || []), heading(s)])]);
    // Where one line is from two publishers it is broken between them, and the year is said.
    const joined = [...new Set(lines.filter(l => l.before && l.points[0].from !== l.s.publisher).map(l => `Årene før ${l.s.values[0].year} er fra ${l.before.publisher}, og resten fra ${l.s.publisher}. De to kan telle litt ulikt, så linjen er brutt der.`))];
    // Years a source has no figure for, between two it has, break the line too: say which, in one sentence for the lines they break.
    const empty = new Map(), and = t => t.join(", ").replace(/, ([^,]+)$/, " og $1");
    for (const l of lines) { const runs = new Map();   // publisher -> the years it leaves empty
      for (const [q, p] of l.points.slice(1).map((p, i) => [l.points[i], p])) if (q.from === p.from && p.kind !== "forecast" && p.year - q.year > 1) runs.set(p.from, [...(runs.get(p.from) || []), q.year + 1 === p.year - 1 ? String(q.year + 1) : `${q.year + 1}–${p.year - 1}`]);
      for (const [who, years] of runs) { const k = who + "|" + and(years); empty.set(k, [...(empty.get(k) || []), l.word]); } }
    const holes = [...empty].map(([k, words]) => { const [who, years] = k.split("|"); return `${lines.length > 1 ? and(words) + ": " : ""}${who} har ikke tall for ${years}, så linjen er brutt der.`; });
    const node = el("figure", { class: "chart nr-chart" }, el("figcaption", {}, title, el("div", { class: "soft" }, capital(unit))),
      el("ul", { class: "nr-key" }, lines.length > 1 ? lines.map(l => { const k = el("i", { "aria-hidden": "true" }); k.style.background = l.colour; return el("li", {}, k, l.word); }) : null, ahead ? el("li", {}, el("i", { class: "nr-dashes", "aria-hidden": "true" }), lines.some(l => l.s.summed && last(l.s, "forecast")) ? "Stiplet: kildens anslag, lagt sammen av oss" : was ? "Stiplet: anslag fra kilden" : "Anslag fra kilden") : null),
      pic.nodes, [...new Set(shown.map(s => s.summed).filter(Boolean))].concat(joined, holes).map(t => el("p", { class: "soft" }, t)), from(whole), el("details", {}, el("summary", {}, whole.length === shown.length ? "Alle tallene" : whole.some(s => !shown.includes(s) && last(s, "forecast")) ? "Alle tallene, med flere anslag og deler" : "Alle tallene, også tall som ikke er i bildet"), numbers(whole, title), notes.size ? el("ul", {}, [...notes].map(([t, about]) => el("li", {}, about.join(" og ") + ": " + t))) : null));
    return { node, begin: pic.begin };
  }

  // What the figures say at a glance. Each sentence stands only when its figures are in the build.
  function glance(held) {
    const out = [], total = held.get("oil-gas-total"), ahead = held.get("oil-gas-state-income-ahead"), made = held.get("ssb-production"), used = held.get("ssb-use"), nve = held.get("nve-use"), net = held.get("statnett-use");
    if (total) { const a = last(total, "measured"), b = last(total, "forecast"); if (a && b) out.push(["Olje og gass: ", `${nf(a.value)} ${total.unit} i ${a.year}. Lagt sammen blir ${total.publisher}s fire anslag ${nf(b.value)} i ${b.year}.`]); }
    if (ahead) out.push(["Penger til staten fra olje og gass: ", ahead.publisher + " venter " + ahead.values.map(v => `${nf(v.value, 0)} milliarder kroner i ${v.year}`).join(" og ") + "."]);
    if (made && used) { const a = last(made, "measured"), b = last(used, "measured"); out.push(["Strøm: ", `Norge laget ${said(made, a.value)} TWh i ${a.year}` + (a.year === b.year ? "" : ",") + ` og brukte ${said(used, b.value)} TWh` + (a.year === b.year ? "." : ` i ${b.year}.`)]); }
    const by = [nve, net].filter(Boolean).map(s => { const v = s.values.find(x => x.year === 2050); return v ? `${s.id.startsWith("nve") ? "NVE" : "Statnett"} venter ${nf(v.value)} TWh` : null; }).filter(Boolean);
    if (by.length) out.push(["Strøm vi bruker i 2050: ", by.join(", og ") + "."]);
    const farmed = held.get("farmed-salmon"), caught = held.get("catch"), dug = held.get("minerals-value"), at = s => s.values.at(-1);
    if (farmed) out.push(["Oppdrettslaks: ", `${said(farmed, at(farmed).value)} ${unitOf(farmed)} solgt i ${at(farmed).year}, mot ${said(farmed, farmed.values[0].value)} i ${farmed.values[0].year}.`]);
    if (caught) out.push(["Fangst fra norske fartøy, uten tang og tare: ", `${said(caught, at(caught).value)} ${unitOf(caught)} i ${at(caught).year}, mot ${said(caught, caught.values[0].value)} i ${caught.values[0].year}.`]);
    if (dug) out.push(["Mineraler: ", `solgt for ${said(dug, at(dug).value)} milliarder kroner i ${at(dug).year}.`]);
    return out.length ? el("ul", {}, out.map(([b, t]) => el("li", {}, el("strong", {}, b), t))) : null;
  }

  return { async open() {
    const movedOn = pageWatch(), body = await api("/reference-series").catch(notThere);
    if (movedOn()) return;
    visit("Naturressursene");
    const h1 = el("h1", { class: "small" }, "Naturressursene: før, nå og framover");
    if (!body) { show(trailBar(), h1, el("p", {}, "Tallene er ikke med i dette bygget. Det betyr ikke at de ikke finnes.")); foot(null); return; }
    const d = body.data, held = new Map(d.series.map(s => [s.id, s])), begin = [];
    const part = sector => { const made = (PICTURES[sector.id] || []).map(p => drawn(p, held)).filter(Boolean); begin.push(...made.map(m => m.begin)); if (!made.length) return null;
      const ahead = held.get("oil-gas-state-income-ahead");
      return el("section", { class: "group", id: "nr-" + sector.id }, el("h2", { class: "small" }, sector.title), el("div", { class: "charts nr-charts" }, made.map(m => m.node)),
        sector.id === "oil_gas" && ahead ? el("p", {}, el("strong", {}, "Det staten venter å få inn: "), ahead.values.map(v => nf(v.value) + " milliarder kroner i " + v.year).join(" og ") + ". " + ahead.note + " Kilde: ", outside(ahead.page, ahead.publisher), ", " + ahead.edition + ", lest " + day(ahead.read_on) + ".") : null); };
    const names = Object.fromEntries(d.sectors.map(s => [s.id, s.title]));
    show(trailBar(), el("p", { class: "overline" }, "Tall for hvert år, med kildenes egne anslag"), h1, glance(held),
      el("p", {}, "Alle anslagene er kildenes egne. Vi lager ingen. Et anslag sier hva kilden venter, ikke hva som kommer til å skje. NVE og Statnett regner hver for seg og kommer til ulike tall."),
      d.sectors.map(part),
      el("section", { class: "group", id: "nr-mangler" }, el("h2", { class: "small" }, "Dette er ikke med"), el("ul", {}, d.not_here.map(g => el("li", {}, el("strong", {}, g.title), names[g.sector] && names[g.sector] !== g.title ? " (" + names[g.sector].toLowerCase() + "): " : ": ", g.text + " ", outside(g.url, "Se hos kilden"), ".")))),
      el("section", { class: "group" }, el("h2", { class: "small" }, "Bruk tallene"), el("p", {}, "Alt ligger i ", el("a", { href: "data/reference_series.json" }, "én åpen fil"), ", også for KI-assistenter. I ", link("simnorge", "SIM Norge"), " kan du prøve hva som kan skje når inntektene fra olje og gass faller.")),
      caveats(body));
    foot(body); for (const go of begin) go();
  } };
})();
