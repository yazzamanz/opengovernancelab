// ---- the money round the pyramid --------------------------------------------------------------------------------------------
// What the state spends, per ministry: this year's adopted budget beside the next. A side is as wide as its share of the budget
// (pyramid.js). With the spending on, a rim at its foot shows how much the ministry's budget changes. The whole budget, with
// where the money comes from and who gets it, is a view of its own (budget_river.js), which takes its words from here. The
// figures are the build's own (/v1/state-budget, statebudget.py), the same that Lovlab and the simulators read. The sums and the
// shares are worked out here or in the build, and the page says so. Nothing is scored or ranked.
const pyramidMoney = (() => {
  const digits = (n, d) => n.toLocaleString("nb-NO", { minimumFractionDigits: d, maximumFractionDigits: d }).replace("-", "−");
  const bn = n => digits(n / 1e9, Math.abs(n) < 1e10 ? 1 : 0), one = n => digits(n / 1e9, 1), part = (n, all) => digits(n / all * 100, 1) + "\u00a0%";
  const grows = (now, before) => before ? (now - before) / before : null;
  const change = (now, before) => { const c = grows(now, before); if (c === null) return "ny"; const said = digits(Math.abs(c) * 100, 1); return (said === "0,0" ? "" : c > 0 ? "+" : "−") + said + "\u00a0%"; };
  let paid = null;
  const read = budget => { paid = budget && budget.amounts_before ? budget : null; };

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

  // ---- in words ------------------------------------------------------------------------------------------------------------
  const kr = n => kroner(n / 1000), key = (look, words) => el("li", {}, el("span", { class: "xdot " + look }), words);
  const table = (first, rows, foot) => el("table", { class: "pmoney" }, el("thead", {}, el("tr", {}, [first, paid.year_before, paid.year, "Endring", "Andel"].map((h, i) => el("th", { scope: "col", class: i ? "num" : null }, String(h))))),
    el("tbody", {}, rows.map(([words, a, b, share]) => el("tr", {}, el("td", {}, words), [one(a), one(b), change(b, a), share].map(v => el("td", { class: "num" }, v))))), foot ? el("tfoot", {}, foot.map(([words, a, b, share]) => el("tr", {}, el("th", { scope: "row" }, words), [one(a), one(b), change(b, a), share].map(v => el("td", { class: "num" }, v))))) : null);
  const SOURCES = () => el("p", { class: "sources xnote" }, "Kilder: ", outside("https://statsregnskapet.dfo.no/", "DFØ, bevilgninger"), " og ", outside("https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/", "Stortingets budsjettvedtak"), ". Vi har lagt sammen tallene og regnet ut endring og andel.");
  const NOT_MORE = "Beløpene er vedtatt i desember før året begynte, og er ikke justert for prisstigning. Oppgaver kan ha flyttet mellom departementer. En endring betyr derfor ikke alltid mer eller mindre til tjenestene.";
  const off = () => (paid.balance || []).filter(b => Math.abs(b.left_over) > 1e6 || Math.abs(b.petroleum_left_over) > 1e6);
  // What the panel shows while the spending is on. `sides`: the ministries of the pyramid with their amounts.
  function overview(sides) {
    const held = sides.filter(s => s.amount !== null && before(s.i) !== null), all = held.reduce((n, s) => n + s.amount, 0), was = held.reduce((n, s) => n + before(s.i), 0), most = held.reduce((a, b) => Math.abs(b.amount - before(b.i)) > Math.abs(a.amount - before(a.i)) ? b : a), step = most.amount - before(most.i);
    return [el("h3", { id: "xp-pname", tabindex: "-1" }, `Utgiftene: ${paid.year_before} og ${paid.year}`), el("p", {}, `Stortinget har vedtatt å bruke ${kr(all)} i ${paid.year}. I ${paid.year_before} var utgiftene ${kr(was)}. Endringen er ${change(all, was)}.`),
      el("p", {}, `Den største endringen i kroner er hos ${most.whole}: ${kr(Math.abs(step))} ${step < 0 ? "mindre" : "mer"} enn i ${paid.year_before}.`),
      (paid.receivers || []).length ? el("p", {}, el("a", { href: "#utforsk/budsjett" }, "Se hvor pengene kommer fra, og hvem som får dem")) : null,
      el("p", {}, `Den fargede kanten nederst på pyramiden viser endringen for hvert departement. Jo bredere kanten er, jo større er endringen i prosent. Stripet kant betyr mindre enn i ${paid.year_before}.`),
      el("p", { class: "xnote" }, `Milliarder kroner. Andel er delen av alle utgiftene i ${paid.year}.`),
      table("Departement", [...held].sort((a, b) => b.amount - a.amount).map(s => [el("button", { type: "button", class: "lnk", "data-ps": s.i }, s.name), before(s.i), s.amount, part(s.amount, all)]), [["Alle utgifter", was, all, "100\u00a0%"]]),
      el("p", { class: "xnote" }, NOT_MORE + " Lån og overføringen til oljefondet er ikke med. Størrelsen sier ikke hvor viktig et departement er."), SOURCES()];
  }
  // What one ministry got this year, for the panel of its side.
  const wasWords = (i, now) => paid && before(i) !== null && now !== null ? `I ${paid.year_before} var det ${kr(before(i))}. Endringen er ${change(now, before(i))}. ` : "";
  const legend = on => on ? [key("more", "Mer i " + paid.year), key("less", "Mindre")] : [];
  const words = { bn, change, key, kr, off, part, table, NOT_MORE, SOURCES };
  return { read, rim, under, drawRim, overview, wasWords, legend, words, get budget() { return paid; }, get there() { return !!paid; } };
})();
