// ---- the money round the pyramid --------------------------------------------------------------------------------------------
// What the state spends, per ministry, and where the money comes from: this year's adopted budget beside the next. A side is as
// wide as its share of the budget (pyramid.js). With the money on, a rim at its foot shows how much the ministry's budget changes,
// and a row of blobs under the pyramid shows the sources of income, each with an area after its amount. The figures are the
// build's own (/v1/state-budget, statebudget.py), the same that Lovlab and the simulators read. Which income goes in which
// group, the sums and the shares are worked out here or in the build, and the page says so. Nothing is scored or ranked.
const pyramidMoney = (() => {
  const TURN = Math.PI * 2, SHORT = { vat: "Mva.", tax_people: "Skatt, folk", employers: "Arb.giveravg.", social_security: "Trygdeavgift", tax_companies: "Skatt, selskap", fees: "Avgifter, toll", returns: "Renter, utb.", other: "Andre", fund: "Oljefondet", petroleum: "Olje og gass" };
  const digits = (n, d) => n.toLocaleString("nb-NO", { minimumFractionDigits: d, maximumFractionDigits: d }).replace("-", "−");
  const bn = n => digits(n / 1e9, Math.abs(n) < 1e10 ? 1 : 0), one = n => digits(n / 1e9, 1), part = (n, all) => digits(n / all * 100, 1) + "\u00a0%";
  const grows = (now, before) => before ? (now - before) / before : null;
  const change = (now, before) => { const c = grows(now, before); if (c === null) return "ny"; const said = digits(Math.abs(c) * 100, 1); return (said === "0,0" ? "" : c > 0 ? "+" : "−") + said + "\u00a0%"; };
  let paid = null, blobs = [], places = [], asked = null;
  function read(budget) {
    paid = budget && budget.amounts_before ? budget : null; asked = null; places = [];
    blobs = paid ? (paid.income || []).map((g, i) => ({ ...g, i, short: SHORT[g.id] || g.title })) : [];
  }
  const counted = () => blobs.filter(b => b.counted), sum = (rows, year) => rows.reduce((all, r) => all + r[year], 0);

  // ---- the picture ---------------------------------------------------------------------------------------------------------
  // The rim is as deep as the change in per cent, so its area follows the change in kroner. The deepest is a change of a fifth or more.
  const before = i => paid ? paid.amounts_before[i] : null;
  const rim = (i, now) => { const c = now === null || !paid ? null : grows(now, before(i)); return c ? { deep: 0.02 + Math.min(0.24, Math.abs(c) * 1.2), less: c < 0 } : null; };
  const under = (i, now, small) => now === null || !paid || before(i) === null ? null : `${bn(before(i))} → ${bn(now)} mrd.` + (small ? "" : ` (${change(now, before(i))})`);
  function stripes(g, [x0, y0, x1, y1], colour, step) { g.strokeStyle = colour; g.lineWidth = 1.5; g.beginPath(); for (let s = x0 - (y1 - y0); s < x1; s += step) { g.moveTo(s, y1); g.lineTo(s + y1 - y0, y0); } g.stroke(); }
  function drawRim(g, points, less, colour) {
    g.save(); g.beginPath(); points.forEach((p, i) => i ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1])); g.closePath();
    if (!less) { g.fillStyle = colour.accent; g.fill(); } else {
      const xs = points.map(p => p[0]), ys = points.map(p => p[1]); g.fillStyle = colour.ground; g.fill(); g.strokeStyle = colour.ink; g.lineWidth = 1; g.stroke(); g.clip();
      stripes(g, [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)], colour.ink, 4.5);
    }
    g.restore();
  }
  const rows = W => W < 600 ? 2 : 1, most = W => W < 600 ? 19 : 30, high = W => blobs.length ? rows(W) * (2 * most(W) + (W < 600 ? 32 : 38)) + 4 : 0;
  // One place for each source, in the order of the build: beside each other, and on a narrow screen in two rows.
  function layout(W, from) {
    const line = Math.ceil(blobs.length / rows(W)), wide = Math.min(W - 12, 1040) / line, R = most(W), step = 2 * R + (W < 600 ? 32 : 38), largest = Math.max(...blobs.flatMap(b => [b.now, b.before]), 1), size = n => R * Math.sqrt(Math.max(n, 0) / largest);
    places = blobs.map((b, k) => ({ b, x: W / 2 + (k % line - (Math.min(line, blobs.length) - 1) / 2) * wide, y: from + 2 + R + Math.floor(k / line) * step, r: size(b.now), was: size(b.before), R, wide }));
    return places;
  }
  const outline = (g, x, y, r, i) => { g.beginPath(); for (let k = 0; k <= 48; k++) { const a = k / 48 * TURN, d = r * (1 + 0.05 * Math.sin(3 * a + i) + 0.035 * Math.sin(5 * a + 2 * i)); g[k ? "lineTo" : "moveTo"](x + d * Math.cos(a), y + d * Math.sin(a)); } g.closePath(); };
  // The way of the money, drawn before the pyramid so that it ends under it: income and the fund into the budget, petroleum into the fund.
  function streams(g, to, colour, lit) {
    const fund = places.find(p => p.b.id === "fund");
    for (const p of places) {
      const [x, y] = p.b.counted ? to : [fund.x, fund.y], bend = p.b.counted ? (p.y + y) / 2 : p.y - p.R * 1.5;
      g.globalAlpha = lit < 0 ? 0.3 : lit === p.b.i ? 0.7 : 0.08; g.strokeStyle = colour.money; g.lineWidth = Math.max(1.5, p.r * 0.35); g.setLineDash(p.b.counted ? [] : [5, 4]);
      g.beginPath(); g.moveTo(p.x, p.y); g.bezierCurveTo(p.x, bend, x, bend, x, y); g.stroke();
    }
    g.setLineDash([]); g.globalAlpha = 1;
  }
  function draw(g, W, colour, lit) {
    const small = W < 600, px = small ? 11 : 13;
    for (const p of places) {
      const on = lit < 0 || lit === p.b.i;
      g.globalAlpha = on ? 1 : 0.35; outline(g, p.x, p.y, p.r, p.b.i); g.fillStyle = colour.money; g.fill();
      if (!p.b.counted) { g.save(); g.clip(); stripes(g, [p.x - p.R - 4, p.y - p.R - 4, p.x + p.R + 4, p.y + p.R + 4], colour.ground, 5); g.restore(); }   // not part of the sum, and seen without colour
      outline(g, p.x, p.y, p.was, p.b.i); g.setLineDash([3, 3]); g.strokeStyle = colour.ink; g.lineWidth = 1; g.stroke(); g.setLineDash([]);
      if (lit === p.b.i) { outline(g, p.x, p.y, Math.max(p.r, p.was) + 3, p.b.i); g.lineWidth = 2; g.stroke(); }
      g.globalAlpha = 1; g.fillStyle = colour.ink; g.textAlign = "center"; g.font = (lit === p.b.i ? "600 " : "") + px + "px Inter, system-ui, sans-serif";
      g.fillText(p.b.short, p.x, p.y + p.R + px + 1); g.font = px + "px Inter, system-ui, sans-serif"; g.fillText(`${bn(p.b.before)} → ${bn(p.b.now)}`, p.x, p.y + p.R + 2 * px + 4); g.textAlign = "left";
    }
  }
  const hit = (x, y) => { const p = places.find(o => Math.abs(x - o.x) < o.wide / 2 && y > o.y - o.R - 3 && y < o.y + o.R + 34); return p ? p.b.i : -1; };

  // ---- in words ------------------------------------------------------------------------------------------------------------
  const kr = n => kroner(n / 1000), key = (look, words) => el("li", {}, el("span", { class: "xdot " + look }), words);
  const table = (first, rows, foot) => el("table", { class: "pmoney" }, el("thead", {}, el("tr", {}, [first, paid.year_before, paid.year, "Endring", "Andel"].map((h, i) => el("th", { scope: "col", class: i ? "num" : null }, String(h))))),
    el("tbody", {}, rows.map(([words, a, b, share]) => el("tr", {}, el("td", {}, words), [one(a), one(b), change(b, a), share].map(v => el("td", { class: "num" }, v))))), foot ? el("tfoot", {}, foot.map(([words, a, b, share]) => el("tr", {}, el("th", { scope: "row" }, words), [one(a), one(b), change(b, a), share].map(v => el("td", { class: "num" }, v))))) : null);
  const SOURCES = () => el("p", { class: "xnote" }, "Kilder: ", outside("https://statsregnskapet.dfo.no/", "DFØ, bevilgninger"), " og ", outside("https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/", "Stortingets budsjettvedtak"), ". Vi har lagt sammen tallene og regnet ut endring og andel.");
  const NOT_MORE = "Beløpene er vedtatt i desember før året begynte, og er ikke justert for prisstigning. Oppgaver kan ha flyttet mellom departementer. En endring betyr derfor ikke alltid mer eller mindre til tjenestene.";
  const off = () => (paid.balance || []).filter(b => Math.abs(b.left_over) > 1e6 || Math.abs(b.petroleum_left_over) > 1e6);
  // The first thing the panel shows while the budget is on. A budget is spending and income (the owner, 26 December 2026), and each has its own part here,
  // shown while its button is on. `sides`: the ministries of the pyramid with their amounts.
  const overview = (sides, spent, came) => [el("h3", { id: "xp-pname", tabindex: "-1" }, `Budsjettet: ${paid.year_before} og ${paid.year}`),
    blobs.length && !off().length ? el("p", {}, "Statsbudsjettet har to deler: utgifter og inntekter. De er like store når pengene fra oljefondet er med, og statens egne investeringer i olje og gass er holdt utenfor.") : null,
    spent ? spendingWords(sides) : null, came ? incomeWords() : null, SOURCES()];
  function spendingWords(sides) {
    const held = sides.filter(s => s.amount !== null && before(s.i) !== null), all = held.reduce((n, s) => n + s.amount, 0), was = held.reduce((n, s) => n + before(s.i), 0), most = held.reduce((a, b) => Math.abs(b.amount - before(b.i)) > Math.abs(a.amount - before(a.i)) ? b : a), step = most.amount - before(most.i);
    return [el("h2", {}, "Utgifter"), el("p", {}, `Stortinget har vedtatt å bruke ${kr(all)} i ${paid.year}. I ${paid.year_before} var utgiftene ${kr(was)}. Endringen er ${change(all, was)}.`),
      el("p", {}, `Den største endringen i kroner er hos ${most.whole}: ${kr(Math.abs(step))} ${step < 0 ? "mindre" : "mer"} enn i ${paid.year_before}.`),
      el("p", {}, `Den fargede kanten nederst på pyramiden viser endringen for hvert departement. Jo bredere kanten er, jo større er endringen i prosent. Stripet kant betyr mindre enn i ${paid.year_before}.`),
      el("p", { class: "xnote" }, `Milliarder kroner. Andel er delen av alle utgiftene i ${paid.year}.`),
      table("Departement", [...held].sort((a, b) => b.amount - a.amount).map(s => [el("button", { type: "button", class: "lnk", "data-ps": s.i }, s.name), before(s.i), s.amount, part(s.amount, all)]), [["Alle utgifter", was, all, "100\u00a0%"]]),
      el("p", { class: "xnote" }, NOT_MORE + " Lån og overføringen til oljefondet er ikke med. Størrelsen sier ikke hvor viktig et departement er.")];
  }
  function incomeWords() {
    if (!blobs.length) return el("p", { class: "xnote" }, "Vi fikk ikke hentet inntektene.");
    const own = counted(), all = sum(own, "now"), was = sum(own, "before"), fund = blobs.find(b => b.id === "fund"), oil = blobs.find(b => b.id === "petroleum"), field = (paid.balance || []).find(b => b.year === paid.year);
    const line = (b, share) => [el("button", { type: "button", class: "lnk", "data-pi": b.i }, b.title), b.before, b.now, share];
    return [el("h2", {}, "Inntekter"), el("p", {}, `Oljefondet dekker ${part(fund.now, all)} i ${paid.year}. Resten er skatter, avgifter og andre inntekter.`), el("p", { class: "xnote" }, `Milliarder kroner. Boblene under pyramiden viser det samme: en dobbelt så stor flate er et dobbelt så stort beløp, og den stiplede linjen er størrelsen i ${paid.year_before}. Velg en kilde for å se hva den består av.`),
      table("Kilde", own.map(b => line(b, part(b.now, all))), [["Alle inntekter", was, all, "100\u00a0%"]]), own.map(b => noted(b, false)),
      el("p", {}, `Inntektene fra olje og gass er ikke med i summen, fordi de går inn i oljefondet: `, el("button", { type: "button", class: "lnk", "data-pi": oil.i }, kr(oil.now)), ` i ${paid.year}, mot ${kr(oil.before)} i ${paid.year_before}.`),
      el("p", { class: "xnote" }, `${field && field.petroleum_spending ? `Summen er ${kr(field.petroleum_spending)} lavere enn utgiftene. Forskjellen er statens egne investeringer i olje og gass, som betales av oljeinntektene. ` : ""}Vi har sortert inntektene i grupper etter kapittel og post i budsjettet. Lån er ikke med.`),
      off().map(b => el("p", { class: "xnote" }, `Tallene for ${b.year} går ikke opp: inntekter og utgifter skulle vært like store. Noe mangler i det vi har hentet.`))];
  }
  // What has to be known to read a change right, with the decisions it is taken from.
  const noted = (b, alone) => b.note ? el("p", { class: "xnote" }, alone ? null : el("b", {}, b.title + ": "), b.note.text, " ", b.note.links.map((l, k) => [k ? " · " : "", outside(l.url, l.words)]), ` Skrevet av KI (${b.note.generated_by.model} ${b.note.generated_by.version}, ${b.note.written_on.split("-").reverse().join(".")}). Ikke validert.`) : null;
  // The parts of one source, asked for the first time a reader opens one.
  function parts(b) {
    const inside = el("div", {}, el("p", { class: "xnote", role: "status" }, "Henter …"));
    const fill = () => { asked = asked || api("/state-budget"); asked.then(answer => {
      const own = answer.data.income_lines.filter(l => l.income_group === b.id), whole = own.length > 14, held = new Map();
      for (const l of own) { const at = whole ? l.chapter : l.chapter + "." + l.post, o = held.get(at) || { words: whole ? l.chapter_title : own.filter(k => k.chapter === l.chapter).length > 1 ? l.post_title : l.chapter_title, url: null, was: null, before: 0, now: 0 }; o.url = o.url || (l.now ? l.source_url : null); o.was = o.was || l.source_url_before; o.before += l.before; o.now += l.now; held.set(at, o); }
      const rows = [...held.values()].sort((x, y) => y.now - x.now || y.before - x.before), from = (url, words) => url ? outside(url, words) : words, item = r => el("li", {}, r.words, el("small", {}, from(r.was, `${paid.year_before}: ${kr(r.before)}`), " · ", from(r.url, `${paid.year}: ${kr(r.now)}`))), ul = el("ul", { class: "psources" }, rows.slice(0, 10).map(item)), more = el("button", { type: "button", class: "btn" }, "Vis alle " + rows.length);
      more.addEventListener("click", () => { ul.append(...rows.slice(10).map(item)); more.remove(); (ul.children[10].querySelector("a") || ul).focus(); });
      inside.replaceChildren(ul, ...(rows.length > 10 ? [more] : []));
    }).catch(() => { asked = null; inside.replaceChildren(notFetched("postene i budsjettet", fill)); }); };
    fill(); return inside;
  }
  function panel(i) {
    const b = blobs[i], all = sum(counted(), "now");
    return [el("h3", { id: "xp-pname", tabindex: "-1" }, b.title), el("p", { class: "kind" }, "Inntekt i statsbudsjettet"), el("p", {}, b.what),
      el("p", {}, `${kr(b.now)} i ${paid.year}. I ${paid.year_before} var det ${kr(b.before)}. Endringen er ${change(b.now, b.before)}.`), noted(b, true),
      el("p", {}, b.counted ? `Det er ${part(b.now, all)} av pengene staten bruker i ${paid.year}, når investeringene i olje og gass er holdt utenfor.` : "Pengene er ikke med i summen av inntektene. De går inn i oljefondet, og staten henter ut en egen sum derfra."),
      el("h2", {}, "Hva den består av"), parts(b), el("p", { class: "xnote" }, "Lenken på hvert beløp går til vedtaket eller datasettet det er hentet fra. Tallene er det Stortinget regnet med da budsjettet ble vedtatt, ikke det som faktisk kom inn."), SOURCES()];
  }
  // What one ministry got this year, for the panel of its side.
  const wasWords = (i, now) => paid && before(i) !== null && now !== null ? `I ${paid.year_before} var det ${kr(before(i))}. Endringen er ${change(now, before(i))}. ` : "";
  const legend = (money, income) => [money ? [key("more", "Mer i " + paid.year), key("less", "Mindre")] : [], income && blobs.length ? [key("was", "I " + paid.year_before), el("li", {}, "Mrd. kr")] : []].flat();
  return { read, rim, under, drawRim, high, layout, streams, draw, hit, overview, panel, wasWords, legend, change, places: () => places, get there() { return !!paid; }, get income() { return blobs.length > 0; } };
})();
