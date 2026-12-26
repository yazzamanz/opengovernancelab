// ---- the workbench for a member of a kommunestyre (issues #468, #753): check the case paper you got, and take the questions to the meeting ----
// #arbeidsbenk/motet picks the kommune, #arbeidsbenk/motet/<code> is the check. It works in every kommune, also where AI has written no case: the page
// has not seen the paper and says so, and no text is made up in its place. The six questions are those of utredningsinstruksen, which binds the state;
// for a kommune they are our proposal. The answers are the reader's own. There is no score, and nothing says whether a paper is good enough.
const caseCheck = (() => {
  const { LABEL } = workbench;
  // The question means what the instruction's own question means, in everyday words, and in its order. What to look for is ours: anything the
  // instruction does not ask for («som i dag», rights, what speaks against) stands there and never in the question.
  const QUESTIONS = [["problem", "Hva er problemet, og hva vil vi oppnå?", "Se etter et mål dere kan kontrollere etterpå."],
    ["ways", "Hvilke valg er aktuelle?", "Se etter minst to valg som er ulike på ordentlig, og om «som i dag» er ett av dem."],
    ["rights", "Hvilke prinsipielle spørsmål reiser valgene?", "Se etter rettigheter, hva loven krever, og hva kommunen selv kan velge."],
    ["effects", "Hva blir bedre, hva blir verre, for hvem, og hvor lenge?", "Se etter tall for flere år, og hvem som merker det."],
    ["advice", "Hvilket valg anbefales, og hvorfor?", "Se etter innvendingene også, ikke bare grunnene."],
    ["needs", "Hva må være på plass for at det skal virke?", "Se etter folk, penger, tid og hvem som har ansvaret."]];
  const VERDICTS = [["yes", "Svart på"], ["part", "Delvis svart på"], ["no", "Mangler"]];
  const NOT_READ = "Forvaltningstvilling Norge har ikke sett sakspapirene. Svarene er dine egne.";
  const OURS = "Instruksen gjelder for staten. For kommunen er spørsmålene et forslag fra oss. Vi har skrevet dem med enklere ord.";
  const forEach = value => Object.fromEntries(QUESTIONS.map(([id]) => [id, value]));   // a draft is read back only in the shape it begins with, so every question is there from the start
  const empty = () => ({ v: 1, title: "", when: "", area: "", duties: [], said: forEach(""), notes: forEach(""), more: "", steps: true });
  const withVerdict = (s, ...which) => QUESTIONS.filter(([id]) => which.includes(s.said[id]));
  function missingOf(m, s) {
    const left = withVerdict(s, "").length;
    return [s.title.trim() ? null : "Du har ikke skrevet hva saken gjelder.", left ? "Du har ikke svart på " + (left === 1 ? "ett" : number(left)) + " av de seks spørsmålene." : null].filter(Boolean);
  }
  function textOf(m, s, today) {
    const w = workbench.writer(m), { blocks, head, sub, p, say, mine, made, duties, list } = w, ask = withVerdict(s, "no", "part"), done = withVerdict(s, "yes"), left = withVerdict(s, ""), note = ([id]) => { if (s.notes[id].trim()) mine("", s.notes[id], "q-" + id); };
    blocks.push({ kind: "kind", text: "SPØRSMÅL TIL MØTET (UTKAST)" }, { kind: "title", text: "Spørsmål til saken", at: "saken" });
    made(today); mine(", saken gjelder", s.title, "saken"); if (s.when.trim()) mine(", møtet", s.when, "saken");
    head("DETTE SPØR JEG OM", "ask");
    for (const q of ask) { sub(q[1], "q-" + q[0]); p(s.said[q[0]] === "no" ? "Jeg fant ikke svar på dette i sakspapirene." : "Sakspapirene svarer bare på noe av dette.", "q-" + q[0]); note(q); }
    if (s.more.trim()) mine(", flere spørsmål", s.more, "more"); else if (!ask.length) p("Du har ikke merket noe som mangler.", "ask");
    if (done.length) { head("DETTE ER SVART PÅ", "done"); for (const q of done) { p(q[1], "q-" + q[0]); note(q); } }
    if (left.length) { head("DETTE ER IKKE SETT PÅ", "left"); for (const q of left) { p(q[1], "q-" + q[0]); note(q); } }
    head("TALL FRA KOMMUNEN", "kostnad");
    if (m.lost) p(workbench.LOST, "kostnad");
    else if (!m.figures) p("Tjenesteområde er ikke valgt, så kostnad og innbyggere er ikke med.", "kostnad");
    else { if (m.figures.cost) say(m.figures.cost, "kostnad"); else p(m.figures.none, "kostnad"); for (const g of m.figures.people) say(g, "kostnad"); if (m.figures.change) say(m.figures.change, "kostnad"); }
    head("PLIKTER I LOVENE I DAG", "plikter"); duties(s, workbench.lawNames(m), s.area ? "Vi har ikke lest etter mulige plikter i lovene." : "Tjenesteområde er ikke valgt, så mulige plikter i loven er ikke med.");
    if (s.steps) { head("DETTE KAN DU GJØRE, OG NÅR", "steps");
      if (!m.steps.length) p("Vi har ikke teksten om hva du kan gjøre i møtet nå.", "steps");
      else { p(STEPS_FOR + " Teksten er skrevet av " + [...new Set(m.steps.map(r => r.made))].join("; ") + ". Ingen fagperson har validert den.", "steps"); for (const r of m.steps) { sub(r.title, "steps"); for (const x of r.rows) say(x, "steps"); } } }
    head("DETTE BYGGER SPØRSMÅLENE PÅ"); if (m.duty) say(m.duty); if (m.asks) say(m.asks); p(OURS);
    head("USIKKERHET"); p(NOT_READ); if (m.figures) p("Framskrivingen av innbyggere er usikker, mest for små kommuner."); p("Teksten sier ikke om saken er godt nok utredet. Det må kommunestyret selv vurdere.");
    return list();
  }
  // The steps around a meeting as statements with the law's own page behind each. `urls` are the sections as the build has them; one it lacks gives no source, and the step is left out.
  const stepsOf = (rows, urls, dated) => (rows || []).filter(kiMarked).map(r => ({ title: MEETING_WHEN[r.id], made: r.generated_by.model + " " + r.generated_by.version + ", " + day(r.written_on), of: r, rows: r.steps.map(x => ({ label: LABEL.retold, text: x.text,
    refs: x.sections.filter((c, i, all) => urls.get(c.section_id) && all.findIndex(y => y.section_id === c.section_id) === i).map(c => ({ publisher: "Lovdata", title: docName(c.document_title, c.document_short_title) + " " + sectionHead(c.section_number), url: urls.get(c.section_id), date: dated(c.document_id) })) })).filter(x => x.refs.length) })).filter(r => r.rows.length);
  return { QUESTIONS, VERDICTS, NOT_READ, OURS, empty, missingOf, textOf, stepsOf };
})();
const CASE_RULES = { duty: ["section:2018-06-22-83:kapittel-4-kapittel-1-paragraf-1", "Kommunedirektøren skal påse at saker som legges fram for folkevalgte organer, er forsvarlig utredet.", "Kommuneloven § 13-1 sier: "],
  asks: ["section:2016-02-19-184:kapittel-2-kapittel-1", "En utredning skal besvare følgende spørsmål:", "Utredningsinstruksen har seks slike spørsmål. Den sier: "] };
const caseAt = code => "arbeidsbenk/motet" + (code ? "/" + enc(code) : "");

async function caseChoose(says) {
  const body = await api("/kommuner"), home = mineKommune(), pick = el("select", { id: "wb-kommune" }, el("option", { value: "" }, "Velg kommune"), body.data.slice().sort((a, b) => a.region_name.localeCompare(b.region_name, "nb")).map(k => el("option", { value: k.region_code, selected: home && home.code === k.region_code ? "" : null }, k.region_name)));
  const told = el("p", { role: "status", class: "soft" }), form = el("form", {}, el("p", { class: "wb-p" }, el("label", { for: "wb-kommune" }, "Hvilken kommune sitter du i kommunestyret for?"), pick), el("p", {}, el("button", { type: "submit", class: "primary" }, "Sjekk saken")), told);
  form.addEventListener("submit", e => { e.preventDefault(); if (pick.value) location.hash = caseAt(pick.value); else { told.textContent = "Velg en kommune først."; pick.focus(); } });
  visit("Sjekk saken");
  show(el("p", {}, link("formotet", "Før møtet")), el("p", { class: "overline" }, "Arbeidsbenk · folkevalgt"), el("h1", { class: "small" }, "Sjekk saken før du stemmer"), says ? el("p", { class: "note" }, says) : null,
    el("p", { class: "lead" }, "Gå gjennom sakspapirene med seks spørsmål. Du får en tekst med det du vil spørre om i møtet."), form);
  foot(body);
}
async function caseBench(code) {
  if (!code) return caseChoose();
  const [all, places, sheets, can] = await Promise.all([api("/service-areas"), api("/kommuner"), api("/decision-sheets").catch(notThere), api("/meeting-steps").catch(notThere)]), kommune = places.data.find(k => k.region_code === code);
  if (!kommune) return caseChoose("Vi fant ikke kommunen i adressen.");
  const dated = lawDated(all.build), name = kommune.region_name, areas = all.data.filter(a => a.cost_lines.length), C = caseCheck, cited = [...new Set((can ? can.data : []).flatMap(r => r.steps.flatMap(x => x.sections.map(c => c.section_id))))];
  const [duty, asks, ...found] = await Promise.all([quotedRule(CASE_RULES.duty, dated), quotedRule(CASE_RULES.asks, dated), ...cited.map(id => api("/sections/" + enc(id)).catch(notThere))]), urls = new Map(found.filter(Boolean).map(b => [b.data.id, b.data.lovdata_url || "https://api.lovdata.no/"]));
  const cases = (sheets ? sheets.data : []).filter(x => x.region_code === code && kiMarked(x));
  const m = { name, kommune: name, code, areas, figures: null, duties: null, lawSource: {}, duty, asks, steps: C.stepsOf(can && can.data, urls, dated) }; let questions = [];
  const parts = ui => {
    const { field, tick, ownPart, areaPick, costBox, dutyBox, statement } = ui, help = { problem: null, ways: link("arbeidsbenk/" + enc(code), "Se saker og andre måter å gjøre det på i kommunen"), rights: el("span", {}, "Se de mulige pliktene under «Tallene og loven»."), effects: el("span", {}, "Se kostnad og innbyggere under «Tallene og loven».") };
    const one = ([id, words, look]) => { const q = openQuestion("wb-q-" + id, words, C.VERDICTS, () => ui.s.said[id], v => { ui.s.said = { ...ui.s.said, [id]: v }; ui.changed("q-" + id); }); questions.push(q.fill);
      return el("article", { class: "wb-alt" }, q.node, el("p", { class: "soft" }, look, help[id] ? [" ", help[id]] : null), ownPart(words, field("Hva vil du spørre om?", () => ui.s.notes[id], v => { ui.s.notes = { ...ui.s.notes, [id]: v }; }, "q-" + id, 2))); };
    questions = [];
    return [
      [cases.length ? [el("p", {}, "KI har skrevet " + (cases.length === 1 ? "en sak" : number(cases.length) + " saker") + " for " + name + ". ", notReviewed()), el("ul", { class: "list" }, cases.map(x => el("li", {}, link(meetingAddress(x), x.question))))]
        : el("p", { class: "note" }, sheets ? "Vi har ingen ferdig sak for " + name + ". Bruk sakspapirene du har fått." : "Vi har ikke data om ferdige saker nå. Bruk sakspapirene du har fått."),
        el("p", {}, C.NOT_READ), ownPart("saken", field("Hva gjelder saken?", () => ui.s.title, v => { ui.s.title = v; }, "saken"), field("Når er møtet?", () => ui.s.when, v => { ui.s.when = v; }, "saken")),
        el("p", { class: "wb-p" }, el("label", { for: "wb-area" }, "Hvilket tjenesteområde gjelder saken?"), areaPick)],
      [duty || asks ? el("ul", { class: "wb-facts" }, [duty, asks].filter(Boolean).map(f => statement(f))) : null, el("p", { class: "soft" }, C.OURS + " Rådene om hva du kan se etter, er våre."), C.QUESTIONS.map(one), ownPart("flere spørsmål", field("Vil du spørre om noe mer?", () => ui.s.more, v => { ui.s.more = v; }, "more", 2))],
      [el("h3", {}, "Kostnad og innbyggere"), costBox, dutyBox,
        m.steps.length ? [kiBlock("answer", m.steps[0].of, { about: "om hva du kan gjøre" }, el("h3", {}, "Dette kan du gjøre, og når"), el("p", { class: "soft" }, STEPS_FOR), m.steps.map(r => [el("h4", {}, r.title), el("ul", { class: "wb-claims" }, r.rows.map(x => el("li", {}, x.text, workbench.sourcesOf(x.refs))))])), tick("Ta med i teksten", () => ui.s.steps, on => { ui.s.steps = on; }, "steps", "Ta med i teksten: Dette kan du gjøre, og når")]
          : el("p", { class: "note" }, "Teksten om hva du kan gjøre i møtet, er ikke med akkurat nå.")]];
  };
  return workbench.bench({ key: "motet." + code, m, areas, first: C.empty, parts, textOf: C.textOf, missingOf: C.missingOf, into: "notatene dine eller en e-post", pick: "Velg et tjenesteområde under «Saken» for å se kostnad, innbyggere og mulige plikter.", steps: ["Saken", "Sjekk saken", "Tallene og loven", "Teksten"],
    nameOf: s => s.title.trim() || "Sjekk av en sak", tidy: s => { if (!areas.some(a => a.id === s.area)) s.area = ""; for (const k of Object.keys(s.said)) if (s.said[k] && !C.VERDICTS.some(v => v[0] === s.said[k])) s.said[k] = ""; }, filled: () => { for (const fill of questions) fill(); }, visited: "Sjekk saken: " + name, bodies: [all, can, sheets].filter(Boolean),
    heads: () => [el("p", {}, link("formotet", "Før møtet"), " · ", link(caseAt(), "Velg en annen kommune"), " · ", link("kommune/" + enc(code), "Siden om " + name)), el("p", { class: "overline" }, "Arbeidsbenk · " + name), el("h1", { class: "small" }, "Hva mangler i saken, og hva vil du spørre om?"),
      el("p", { class: "wb-when" }, el("strong", {}, "Når: "), "Før møtet. Spør mens det ennå er tid til å få svar.")] });
}
