// ---- the money tied to a section, in the laboratory (the owner, 26 December 2026) ---------------------------------------------
// The figures are the shared state budget's (/state-budget), the same the pyramid draws, so that a share is the same share in both.
// Three levels, the closest first: the posts that pay for what the section is about (pairs an AI made, unreviewed), the service in the
// kommuner's own accounts with the state's general grant beside it, and the whole ministry. Each says what it is, and none of them is the cost of the section.
// The kommuner's accounts here are those of the service area. The answer beside it (consequence.js) counts by service, and may have no figure where the area has one.
const labMoney = (() => {
  const GRANT = { kommune: ["0571", "kommunene"], fylkeskommune: ["0572", "fylkeskommunene"] }, KEPT_APART = ["loans_and_capital", "oil_fund"];
  // The same rule as steps/budgetties.py: one section, a chapter of the law by the number before the dash, or the whole law.
  const covers = (tie, document, number) => tie.document_id === document && (tie.section_number ? tie.section_number === number : !tie.law_chapter || String(number).split("-")[0] === tie.law_chapter);
  const sum = lines => ({ before: lines.reduce((n, l) => n + l.before, 0), now: lines.reduce((n, l) => n + l.now, 0) });
  const linesOf = (budget, chapter, posts, side) => (side === "income" ? budget.income_lines : budget.spending_lines).filter(l => l.chapter === chapter && !KEPT_APART.includes(l.part) && (!posts || posts.some(p => p.post === l.post)));
  const listed = words => words.length < 2 ? words.join("") : words.slice(0, -1).join(", ") + " og " + words[words.length - 1];
  // What a share is a share of: the state's spending, or its income with what comes from the oil fund, the same sums as in the pyramid.
  // Income from petroleum goes into the fund and is in neither, so it has no share.
  const wholeOf = (budget, side, lines) => side !== "income" ? budget.total.now : lines.every(l => l.part === "ordinary") ? budget.income.filter(g => g.counted).reduce((n, g) => n + g.now, 0) : null;
  // What is known of a section's money. Amounts in kroner. A pair the budget has no money for is left out.
  function find({ document, number, ministries, levels, ties, budget }) {
    const own = ties.filter(t => covers(t, document, number)).map(t => {
      const lines = linesOf(budget, t.budget_chapter, t.posts, t.side);
      return { id: t.id, tie: t, side: t.side, whole: wholeOf(budget, t.side, lines), title: t.posts && t.posts.length === 1 ? t.posts[0].title.split(",")[0] : t.chapter_title, place: "Kapittel " + Number(t.budget_chapter) + (t.posts ? ", post " + listed(t.posts.map(p => String(p.post))) : ""), sources: [...new Set(lines.map(l => l.source_url).filter(Boolean))], ...sum(lines) };
    }).filter(o => o.before || o.now);
    const grants = [...new Set(levels)].filter(l => GRANT[l]).map(l => { const lines = linesOf(budget, GRANT[l][0]); return { id: l, whole: budget.total.now, whom: GRANT[l][1], title: "Rammetilskudd til " + GRANT[l][1], place: "Kapittel " + Number(GRANT[l][0]), sources: [...new Set(lines.map(x => x.source_url).filter(Boolean))], ...sum(lines) }; }).filter(g => g.now);
    return { own, grants, ministries: budget.ministries.filter(m => (ministries || []).includes(m.ministry)).map(m => ({ id: m.ministry, title: m.ministry, whole: budget.total.now, ...m })) };
  }
  const share = (part, whole) => { const p = part / whole * 100; return p > 0 && p < 0.01 ? "under 0,01 %" : p.toLocaleString("nb-NO", { maximumFractionDigits: p < 1 ? 2 : 1 }) + " %"; };
  const change = row => { const by = row.now - row.before; return { by, percent: row.before > 0 ? by / row.before * 100 : null }; };
  // The reader's own percent on the amounts for the coming year, and the share of the budget before and after. The rest of the budget stands still.
  const tried = (now, percent, total) => ({ by: now * percent / 100, now: now * (1 + percent / 100), before: share(now, total), after: share(now * (1 + percent / 100), total + now * percent / 100) });

  const money = kr => Math.abs(kr) < 1e6 ? number(Math.round(kr)) + " kr" : kroner(kr / 1000);
  const changeWords = row => { const c = change(row); return !c.by ? "ingen endring" : signed(c.by, money) + (c.percent === null ? "" : row.now ? " (" + signed(c.percent, p => p.toLocaleString("nb-NO", { maximumFractionDigits: 1 }) + " %") + ")" : " (borte)"); };
  const said = (row, budget) => row.title + (row.place ? " (" + row.place.toLowerCase() + ")" : "") + ": " + money(row.before) + " i " + budget.year_before + ", " + money(row.now) + " i " + budget.year + ", " + changeWords(row) + ". " + (row.whole ? share(row.now, row.whole) + (row.side === "income" ? " av statens inntekter." : " av statens utgifter.") : "Går til oljefondet.");
  // The same as text, for the copy and the package to the reader's own AI. Each line keeps the mark it has on the page.
  const copied = (found, lines, budget) => [...found.own.map(r => said(r, budget) + " " + r.tie.why + " [" + r.tie.mark + "]"), ...lines.map(l => l.label + ", kommunenes regnskap " + l.year + ": " + kroner(l.net) + " netto. [Ikke validert]"),
    ...found.grants.map(r => said(r, budget)), ...found.ministries.map(r => said(r, budget) + " Det er hele departementet, ikke paragrafen.")];
  const shareWords = row => row.whole ? share(row.now, row.whole) : "går til oljefondet";

  function panel({ section, areas, lines }) {
    const box = el("div", { role: "status" }, el("p", {}, "Henter statsbudsjettet …")), d = section.document;
    const node = el("section", { class: "group", id: "lab-penger" }, el("h2", { class: "small" }, "4. Se budsjettet"), box);
    let plain = [];
    const table = (rows, budget, caption, heads = [String(budget.year_before), String(budget.year), "Endring", rows[0].side === "income" ? "Andel av inntektene" : "Andel av utgiftene"]) => el("div", { class: "lab-wide" }, el("table", { class: "rows plain" }, el("caption", {}, caption),
      el("thead", {}, el("tr", {}, [el("td"), ...heads.map(h => el("th", { scope: "col", class: "num" }, h))])),
      el("tbody", {}, rows.map(r => el("tr", {}, el("th", { scope: "row" }, r.title, r.place ? el("span", { class: "lab-tried soft" }, r.place) : null),
        [money(r.before), money(r.now), changeWords(r), shareWords(r)].map((words, i) => el("td", { class: "num", "data-head": heads[i] }, words)))))));
    const sourcesOf = (rows, budget) => { const all = [...new Set(rows.flatMap(r => r.sources || []))]; return all.length ? el("p", { class: "soft" }, all.length > 1 ? "Kilder: " : "Kilde: ", all.map((u, i) => [i ? ", " : "", outside(u, "Stortingets vedtak om " + budget.year + (all.length > 1 ? " (" + (i + 1) + ")" : ""))]), ". Tallene for " + budget.year_before + " er fra DFØ.") : null; };
    function tryIt(rows, budget) {
      const now = rows.reduce((n, r) => n + r.now, 0), whole = rows[0].whole, id = "lab-penger-pct-" + rows[0].side, of = rows[0].side === "income" ? "inntekter" : "utgifter", field = el("input", { type: "number", id, min: "-100", max: "100", step: "any", inputmode: "decimal", style: "width:6.5rem" }), out = el("p", { role: "status" });
      const draw = () => { const p = Number(field.value); if (field.value === "" || !Number.isFinite(p) || p < -100 || p > 100) { out.textContent = field.value === "" && !field.validity.badInput ? "" : "Skriv et tall mellom −100 og 100."; return; }
        const t = tried(now, p, whole); fill(out, el("strong", {}, signed(t.by, money) + " i året. "), !whole ? "Det endrer det som går inn i oljefondet." : t.before === t.after ? "Det er så lite at andelen av statens " + of + " ikke endrer seg synlig." : "Andelen av statens " + of + " går fra " + t.before + " til " + t.after + "."); };
      field.addEventListener("input", draw);
      return el("div", { class: "not-in-note" }, el("p", {}, el("label", { for: id }, "Hvis dette endrer seg med så mange prosent: "), field), el("p", { class: "lab-quick" }, [-10, -5, 5, 10].map(n => el("button", { type: "button", onclick: () => { field.value = String(n); draw(); } }, signed(n, x => x + " %")))), out,
        el("p", { class: "soft" }, "Prosenten er din egen. Laben ganger den med beløpet for " + budget.year + ". Den vet ikke hva endringen din koster."));
    }
    const fill = (host, ...children) => host.replaceChildren(...children.flat(5).filter(c => c !== null && c !== undefined && c !== ""));
    // What the kommuner spent on the service area. It does not rest on the state budget, so it stands also when that one is missing.
    const lineList = () => lines.length ? [el("ul", {}, lines.map(l => el("li", {}, link("service-area/" + enc(l.area.id), l.label), ": " + kroner(l.net) + " netto i regnskapet for " + l.year + ". ", notReviewed()))), el("p", { class: "soft" }, "Beløpene er for hele tjenesteområdet, ikke paragrafen.")] : null;
    async function start() {
      let ties, budget;
      try { [ties, budget] = (await Promise.all([api("/budget-ties"), api("/state-budget")])).map(b => b.data); }
      catch (error) { plain = copied({ own: [], grants: [], ministries: [] }, lines, null); fill(box, lines.length ? el("div", {}, el("h3", {}, "Utgiftene til kommunene"), lineList()) : null, el("p", { class: error && error.failed ? "error" : "soft" }, error && error.failed ? "Vi fikk ikke hentet statsbudsjettet akkurat nå. Last siden på nytt om litt." : "Dette bygget har ikke statsbudsjettet.")); return; }
      const found = find({ document: d.id, number: section.number || "", ministries: d.ministries, levels: areas.map(a => a.level), ties, budget }), ai = found.own[0] && found.own[0].tie;
      plain = copied(found, lines, budget);
      fill(box,
        found.own.length ? [["spending", "Utgiftene som ligger nærmest"], ["income", "Inntektene som ligger nærmest"]].map(([side, title]) => { const rows = found.own.filter(r => r.side === side); return !rows.length ? null : el("div", {}, el("h3", {}, title), table(rows, budget, "Beløpene gjelder hele posten eller kapitlet, ikke bare paragrafen."),
          rows.map(r => el("p", {}, rows.length > 1 ? el("strong", {}, r.title + ": ") : null, r.tie.why)), el("p", { class: "soft" }, "Koblingen mellom paragrafen og budsjettet er laget av KI (" + ai.generated_by.model + " " + ai.generated_by.version + ", " + day(ai.written_on) + "). ", notReviewed()), sourcesOf(rows, budget), tryIt(rows, budget)); })
          : el("p", {}, "Vi har ikke koblet paragrafen til en bestemt post i statsbudsjettet."),
        lines.length || found.grants.length ? el("div", {}, el("h3", {}, "Utgiftene til kommunene og fylkeskommunene"),
          lineList(),
          found.grants.length ? [table(found.grants, budget, "Statens utgifter til kommuner og fylkeskommuner, uten binding til en bestemt tjeneste."), el("p", { class: "soft" }, "Budsjettet sier ikke hvor mye av rammetilskuddet som går til denne tjenesten."), sourcesOf(found.grants, budget)] : null) : null,
        found.ministries.length ? el("div", {}, el("h3", {}, found.ministries.length > 1 ? "Utgiftene til departementene" : "Utgiftene til hele departementet"), table(found.ministries, budget, "Alle utgiftene departementet har i budsjettet. Det er ikke det paragrafen koster.")) : null,
        el("p", { class: "soft" }, "Andelen er av statens utgifter i " + budget.year + ", " + money(budget.total.now) + " uten lån og overføringen til oljefondet." + (found.own.some(r => r.side === "income" && r.whole) ? " For inntektene er den av " + money(found.own.find(r => r.side === "income" && r.whole).whole) + ", med det som hentes fra oljefondet." : "") + " Det er samme tall som i ", link("utforsk", "lovpyramiden"), ". Endringen er ikke justert for priser, og høyere utgifter er ikke det samme som et bedre tilbud."));
    }
    return { node, start, said: () => plain };
  }
  return { find, share, change, tried, covers, copied, panel };
})();
