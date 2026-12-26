// ---- the money tied to a section, in the laboratory (the owner, 26 December 2026) ---------------------------------------------
// The figures are the shared state budget's (/state-budget), the same the pyramid draws, so that a share is the same share in both.
// Three levels, the closest first: the posts that pay for what the section is about (pairs an AI made, unreviewed), the service in the
// kommuner's own accounts with the state's general grant beside it, and the whole ministry. Each says what it is, and none of them is the cost of the section.
const labMoney = (() => {
  const GRANT = { kommune: ["0571", "kommunene"], fylkeskommune: ["0572", "fylkeskommunene"] }, KEPT_APART = ["loans_and_capital", "oil_fund"];
  // The same rule as steps/budgetties.py: one section, a chapter of the law by the number before the dash, or the whole law.
  const covers = (tie, document, number) => tie.document_id === document && (tie.section_number ? tie.section_number === number : !tie.law_chapter || String(number).split("-")[0] === tie.law_chapter);
  const sum = lines => ({ before: lines.reduce((n, l) => n + l.before, 0), now: lines.reduce((n, l) => n + l.now, 0) });
  const linesOf = (budget, chapter, posts) => budget.spending_lines.filter(l => l.chapter === chapter && !KEPT_APART.includes(l.part) && (!posts || posts.some(p => p.post === l.post)));
  const listed = words => words.length < 2 ? words.join("") : words.slice(0, -1).join(", ") + " og " + words[words.length - 1];
  // What is known of a section's money. Amounts in kroner. A pair the budget has no money for is left out.
  function find({ document, number, ministries, levels, ties, budget }) {
    const own = ties.filter(t => covers(t, document, number)).map(t => {
      const lines = linesOf(budget, t.budget_chapter, t.posts);
      return { id: t.id, tie: t, title: t.posts && t.posts.length === 1 ? t.posts[0].title.split(",")[0] : t.chapter_title, place: "Kapittel " + Number(t.budget_chapter) + (t.posts ? ", post " + listed(t.posts.map(p => String(p.post))) : ""), sources: [...new Set(lines.map(l => l.source_url).filter(Boolean))], ...sum(lines) };
    }).filter(o => o.before || o.now);
    const grants = [...new Set(levels)].filter(l => GRANT[l]).map(l => { const lines = linesOf(budget, GRANT[l][0]); return { id: l, whom: GRANT[l][1], title: "Rammetilskudd til " + GRANT[l][1], place: "Kapittel " + Number(GRANT[l][0]), sources: [...new Set(lines.map(x => x.source_url).filter(Boolean))], ...sum(lines) }; }).filter(g => g.now);
    return { own, grants, ministries: budget.ministries.filter(m => (ministries || []).includes(m.ministry)).map(m => ({ id: m.ministry, title: m.ministry, ...m })) };
  }
  const share = (part, whole) => { const p = part / whole * 100; return p > 0 && p < 0.01 ? "under 0,01 %" : p.toLocaleString("nb-NO", { maximumFractionDigits: p < 1 ? 2 : 1 }) + " %"; };
  const change = row => { const by = row.now - row.before; return { by, percent: row.before > 0 ? by / row.before * 100 : null }; };
  // The reader's own percent on the amounts for the coming year, and the share of the budget before and after. The rest of the budget stands still.
  const tried = (now, percent, total) => ({ by: now * percent / 100, now: now * (1 + percent / 100), before: share(now, total), after: share(now * (1 + percent / 100), total + now * percent / 100) });

  const money = kr => Math.abs(kr) < 1e6 ? number(Math.round(kr)) + " kr" : kroner(kr / 1000);
  const changeWords = row => { const c = change(row); return !c.by ? "ingen endring" : signed(c.by, money) + (c.percent === null ? "" : row.now ? " (" + signed(c.percent, p => p.toLocaleString("nb-NO", { maximumFractionDigits: 1 }) + " %") + ")" : " (borte)"); };
  const said = (row, budget) => row.title + (row.place ? " (" + row.place.toLowerCase() + ")" : "") + ": " + money(row.before) + " i " + budget.year_before + ", " + money(row.now) + " i " + budget.year + ", " + changeWords(row) + ". " + share(row.now, budget.total.now) + " av statsbudsjettet.";

  function panel({ section, areas, lines }) {
    const box = el("div", { role: "status" }, el("p", {}, "Henter statsbudsjettet …")), d = section.document;
    const node = el("section", { class: "group", id: "lab-penger" }, el("h2", { class: "small" }, "4. Se pengene"), box);
    let plain = [];
    const table = (rows, budget, caption, heads = [String(budget.year_before), String(budget.year), "Endring", "Andel av budsjettet"]) => el("div", { class: "lab-wide" }, el("table", { class: "rows plain" }, el("caption", {}, caption),
      el("thead", {}, el("tr", {}, ["", ...heads].map((h, i) => el("th", { scope: "col", class: i ? "num" : null }, h)))),
      el("tbody", {}, rows.map(r => el("tr", {}, el("th", { scope: "row" }, r.title, r.place ? el("span", { class: "lab-tried soft" }, r.place) : null),
        [money(r.before), money(r.now), changeWords(r), share(r.now, budget.total.now)].map((words, i) => el("td", { class: "num", "data-head": heads[i] }, words)))))));
    const sourcesOf = (rows, budget) => { const all = [...new Set(rows.flatMap(r => r.sources || []))]; return all.length ? el("p", { class: "soft" }, all.length > 1 ? "Kilder: " : "Kilde: ", all.map((u, i) => [i ? ", " : "", outside(u, "Stortingets vedtak om " + budget.year + (all.length > 1 ? " (" + (i + 1) + ")" : ""))]), ". Tallene for " + budget.year_before + " er fra DFØ.") : null; };
    function tryIt(rows, budget) {
      const now = rows.reduce((n, r) => n + r.now, 0), field = el("input", { type: "number", id: "lab-penger-pct", min: "-100", max: "100", step: "any", inputmode: "decimal", style: "width:6.5rem" }), out = el("p", { role: "status" });
      const draw = () => { const p = Number(field.value); if (field.value === "" || !Number.isFinite(p) || p < -100 || p > 100) { out.textContent = field.value === "" && !field.validity.badInput ? "" : "Skriv et tall mellom −100 og 100."; return; }
        const t = tried(now, p, budget.total.now); fill(out, el("strong", {}, signed(t.by, money) + " i året. "), t.before === t.after ? "Det er så lite at andelen av statsbudsjettet ikke endrer seg synlig." : "Andelen av statsbudsjettet går fra " + t.before + " til " + t.after + "."); };
      field.addEventListener("input", draw);
      return el("div", { class: "not-in-note" }, el("p", {}, el("label", { for: "lab-penger-pct" }, "Hvis dette endrer seg med så mange prosent: "), field), el("p", { class: "lab-quick" }, [-10, -5, 5, 10].map(n => el("button", { type: "button", onclick: () => { field.value = String(n); draw(); } }, signed(n, x => x + " %")))), out,
        el("p", { class: "soft" }, "Prosenten er din egen. Laben ganger den med beløpet for " + budget.year + ". Den vet ikke hva endringen din koster."));
    }
    const fill = (host, ...children) => host.replaceChildren(...children.flat(5).filter(c => c !== null && c !== undefined && c !== ""));
    async function start() {
      let ties, budget;
      try { [ties, budget] = (await Promise.all([api("/budget-ties"), api("/state-budget")])).map(b => b.data); }
      catch (error) { fill(box, el("p", { class: error && error.failed ? "error" : "soft" }, error && error.failed ? "Vi fikk ikke hentet statsbudsjettet akkurat nå. Last siden på nytt om litt." : "Dette bygget har ikke statsbudsjettet.")); return; }
      const found = find({ document: d.id, number: section.number || "", ministries: d.ministries, levels: areas.map(a => a.level), ties, budget }), ai = found.own[0] && found.own[0].tie;
      plain = [...found.own.map(r => said(r, budget) + " " + r.tie.why + " [Koblet av KI, ikke validert]"), ...lines.map(l => l.label + ", kommunenes regnskap " + l.year + ": " + kroner(l.net) + " netto."), ...found.grants.map(r => said(r, budget)), ...found.ministries.map(r => said(r, budget) + " Det er hele departementet, ikke paragrafen.")];
      fill(box,
        found.own.length ? el("div", {}, el("h3", {}, "Det i statsbudsjettet som ligger nærmest"), table(found.own, budget, "Beløpene gjelder hele posten eller kapitlet, ikke bare paragrafen."), 
          found.own.map(r => el("p", {}, found.own.length > 1 ? el("strong", {}, r.title + ": ") : null, r.tie.why)), el("p", { class: "soft" }, "Koblingen mellom paragrafen og budsjettet er laget av KI (" + ai.generated_by + ", " + day(ai.drafted) + "). ", notReviewed()), sourcesOf(found.own, budget), tryIt(found.own, budget))
          : el("p", {}, "Vi har ikke koblet paragrafen til en bestemt post i statsbudsjettet."),
        lines.length || found.grants.length ? el("div", {}, el("h3", {}, "Det kommunene og fylkeskommunene betaler"),
          lines.length ? el("ul", {}, lines.map(l => el("li", {}, link("service-area/" + enc(l.area.id), l.label), ": " + kroner(l.net) + " netto i regnskapet for " + l.year + ". ", notReviewed()))) : null,
          found.grants.length ? [table(found.grants, budget, "Pengene fra staten som ikke er bundet til en bestemt tjeneste."), el("p", { class: "soft" }, "Budsjettet sier ikke hvor mye av rammetilskuddet som går til denne tjenesten."), sourcesOf(found.grants, budget)] : null) : null,
        found.ministries.length ? el("div", {}, el("h3", {}, found.ministries.length > 1 ? "Departementene" : "Departementet"), table(found.ministries, budget, "Alt departementet har i budsjettet. Det er ikke det paragrafen koster.")) : null,
        el("p", { class: "soft" }, "Prosentene er av " + money(budget.total.now) + ", som er statens utgifter i " + budget.year + " uten lån og overføringen til oljefondet. Det er samme tall som i ", link("utforsk", "lovpyramiden"), ". Endringen er ikke justert for priser, og mer penger er ikke det samme som et bedre tilbud."));
    }
    return { node, start, said: () => plain };
  }
  return { find, share, change, tried, covers, panel };
})();
