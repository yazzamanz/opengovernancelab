// ---- the workbench (the owner, 22 Dec 2026): one matter taken from the issue to a text the reader pastes into their own system -------
// Four steps on one page: the matter, the analysis, the alternatives and the text. The requirements are in
// core/ontology/lab/persona_workbenches/workbenches.json and the design in docs/design/2026-12-22-persona-workbenches.md. The first
// one is the kommuneleder's. Nothing is written by a model here: AI's statements come from the kommune's brief, let into the build
// through its gate (ogl_publish.kommunebrief). The page recommends nothing. What the reader writes stays in this browser.
const workbench = (() => {
  const { LABEL, slug, address, way } = workbenchWays;
  const LOOK = { fact: "ki-fakta", retold: "wb-retold", sum: "wb-sum", figureTold: "wb-retold", sumTold: "wb-retold", duty: "wb-maybe", found: "wb-sum", analysis: "ki-analyse", proposal: "ki-forslag", own: "wb-own", mine: "wb-own" };
  const BY_AI = [LABEL.retold, LABEL.figureTold, LABEL.sumTold, LABEL.analysis, LABEL.proposal];
  const PROPOSED = " (forslag fra KI)";   // after a title AI has proposed, wherever it stands outside the KI block: in the text, among the choices, in the list of drafts
  const STEPS = ["Saken", "Analysen", "Alternativene", "Teksten"];
  const OLD_DAYS = 90, ROWS = 5, SAID = 3, STORE = "arbeidsbenk.";
  const areaKey = a => "omrade-" + slug(a.id.split(":").pop());
  const lower = text => /^\p{Lu}[\p{Lu}-]/u.test(text) ? text : text.charAt(0).toLowerCase() + text.slice(1);   // «KI i tjenesten» keeps its capitals
  const lines = text => String(text || "").split("\n").map(l => l.trim()).filter(Boolean);
  const andList = words => words.length < 2 ? words.join("") : words.slice(0, -1).join(", ") + " og " + words[words.length - 1];

  // ---- MODEL: plain functions from what is known and chosen to the text (tests/test_persona_workbenches.py) -------------------------
  // `read` is the day the build fetched SSB's figures, as the answer's own sources give it (ssbDays); only without one does the text say that the day is unknown (issue #1012).
  const fetched = read => read ? "Hentet fra SSB " + read : "Vi vet ikke hvilken dag tallet ble hentet";
  const table = (number, title, year, read) => ({ publisher: "SSB", title: "Tabell " + number + ": " + title, url: "https://www.ssb.no/statbank/table/" + number, date: (year ? "Tall for " + year + ". " : "") + fetched(read) });
  const builtOn = (f, read) => read && f.publisher === "SSB" ? fetched(read) : "Hentet da nettsiden ble bygget. Vi vet ikke hvilken dag tallet ble hentet";
  const sourceSays = passages => (passages || []).length ? " Kilden sier: " + passages.map(q => "«" + q + "»").join(" ") : "";
  // A fact of the brief as a statement: SSB's own figure, a sum this project made of SSB's figures, or an outside page as AI retold it.
  // With the source's own words where the brief has them: the amounts stand there, and the sentence is AI's retelling of them (issue #1012).
  const factOf = (f, read) => f.sections ? sheetFact(f, read) : ({ label: f.from !== "build" ? LABEL.retold : /^(pop|key|land):/.test(f.id) ? LABEL.fact : LABEL.sum, text: f.statement + (f.from !== "build" ? sourceSays(f.passages) : ""),
    refs: [{ publisher: f.publisher, title: f.title, url: f.url, date: f.from === "build" ? builtOn(f, read) : "Lest " + day(f.read_on) }] });
  // ---- a decision sheet as a matter (issue #584): the same question, facts and alternatives as on the decision page, and not a word more -----
  const SAID_AS = { fakta: LABEL.retold, analyse: LABEL.analysis, forslag: LABEL.proposal };   // every word of a sheet is AI's, also where it retells a source
  // A fact of the sheet: a figure of SSB's, a sum of ours, a section or a page. The sentence is AI's in all of them, also round a figure the build wrote in, so none is called "Fakta"; with the source's own words where we have them.
  function sheetFact(f, read) {
    const quotes = f.sections.map(s => s.quote).filter(Boolean), kind = proofKind(f), words = quotes.length ? " Loven sier: " : " Kilden sier: ";
    return { label: f.from !== "build" ? LABEL.retold : kind === "source" ? LABEL.figureTold : LABEL.sumTold, text: f.statement.replace(/^Regnestykke: (.)/, (all, first) => first.toUpperCase()) + ((quotes.length ? quotes : f.passages || []).length ? words + (quotes.length ? quotes.map(q => (/^\p{Lu}/u.test(q) ? "" : "… ") + q + (/[.!?]$/.test(q) ? "" : " …")) : f.passages).map(q => "«" + q + "»").join(" ") : ""),
      refs: [{ publisher: f.publisher, title: f.title, url: f.url || location.href.split("#")[0] + "#section/" + enc((f.sections[0] || {}).section_id || ""), date: f.from === "build" ? builtOn(f, read) : f.read_on ? "Lest " + day(f.read_on) : "Slik loven sto da nettsiden ble bygget" }] };
  }
  // What the sheet says of one course: what it is, each point it is assessed on, and what speaks against it. A point nobody has assessed is named.
  const courseOf = o => ({ title: o.title, field: o.field, facts: [...new Set([o.what, ...Object.values(o.points), o.against].filter(Boolean).flatMap(s => s.facts))],
    said: [["", o.what], ...POINTS.filter(([key]) => o.points[key]).map(([key, name]) => [name, o.points[key]]), ["Hva taler mot dette?", o.against]], blank: POINTS.filter(([key]) => !o.points[key]).map(([, , words]) => words) });
  const sheetMatter = sheet => ({ sheet: sheet.id, title: sheet.question, when: sheet.decide_by ? (sheet.decide_by.date ? "Innen " + day(sheet.decide_by.date) + ". " : "") + sheet.decide_by.statement.text : "", whenSaid: sheet.decide_by ? sheet.decide_by.statement : null,
    why: sheet.headline, options: sheet.options.map(courseOf), same: courseOf(sheet.as_today), facts: sheet.facts,
    who: sheet.who_decides, unknowns: sheet.unknowns });
  const notAssessed = o => o.blank && o.blank.length ? "Ikke vurdert: " + andList(o.blank) + "." : null;
  // The cost paragraph carries the planning note. A count shown on its own needs the same note (issue #221).
  const countAlone = g => g.limit ? { ...g, text: g.text + " " + g.limit, limit: null } : g;
  // What the area costs and whom it is for. Null for a figure SSB does not give: never a zero.
  function figuresOf(area, own, name, read) {
    const cost = costOf(own), out = { cost: null, people: [], change: null, none: null }, year = own.length ? own[0].year : null;
    if (!cost) out.none = "SSB har ikke et samlet tall for " + lower(area.label) + " i " + name + ".";
    else out.cost = { label: LABEL.fact, text: "Netto utgift til " + lower(area.label) + " i " + cost.year + ": " + kroner(cost.net) + (cost.share === null ? "" : ", " + number(cost.share) + " prosent av kommunens netto driftsutgifter") + ".", refs: [table("12367", "KOSTRA-regnskapet", cost.year, read)] };
    const years = ["2030", "2040"], seen = new Set();
    const group = own.map(l => l.group_id).find(g => planningGroup(area.links, g)), limit = group ? planningLimit(group) : null;
    for (const l of own) {
      if (!l.group_id || l.residents === null || l.residents === undefined || seen.has(l.group_id)) continue;
      seen.add(l.group_id);
      const ahead = [];
      for (const y of years) {
        const main = mainAt(l, y, "residents");
        if (main === null) continue;
        const at = alternative => l.forecast.find(f => f.year === y && f.alternative === alternative), low = at("LLML"), high = at("HHMH");
        const range = low && high && Number.isFinite(low.residents) && Number.isFinite(high.residents) ? " (" + number(low.residents) + " med lav vekst, " + number(high.residents) + " med høy)" : "";
        ahead.push(number(main) + " i " + y + range);
      }
      out.people.push({ label: LABEL.fact, limit: l.group_id === group ? limit : null, text: "Innbyggere " + groupWords(l.group_id) + ": " + number(l.residents) + " i " + l.residents_year + "." + (ahead.length ? " I SSBs hovedalternativ er det " + andList(ahead) + "." : ""),
        refs: [table("14746", "SSBs framskriving, hovedalternativet, og registrerte innbyggere", null, read)] });
    }
    // A missing line rules out a total for that year alone.
    const changes = [];
    let less = "";
    for (const y of cost ? years : []) {
      const amounts = own.map(l => mainAt(l, y, "net_change"));
      if (amounts.includes(null)) continue;
      const change = amounts.reduce((n, amount) => n + amount, 0);
      if (Math.abs(change) < 50) changes.push("om lag den samme i " + y);
      else {
        changes.push(kroner(Math.abs(change)) + (change > 0 ? " høyere i " : " lavere i ") + y);
        if (change < 0) less = " Et lavere beløp i regnestykket er ikke en innsparing kommunen har funnet.";
      }
    }
    if (changes.length) {
      out.change = { label: LABEL.sum, text: "Med samme beløp per innbygger i aldersgruppen som i " + year + " er utgiften " + andList(changes) + "." + (limit ? " " + limit : "") + less +
        " Dette er ikke en budsjettprognose. Priser, lønn og kommunens egne valg er holdt uendret.", refs: [table("12367", "KOSTRA-regnskapet", year, read), table("14746", "SSBs framskriving, hovedalternativet, og registrerte innbyggere", null, read)] };
    } else out.people = out.people.map(countAlone);
    return out;
  }
  const dutyName = d => docName(d.document_title, d.document_short_title) + " " + sectionLabel(d.section_number, sectionOwnTitle(d.section_number, d.section_title));
  const saidIn = d => [...new Set(d.statements.map(s => s.sentence).filter(Boolean))];
  const dutyOf = (d, law) => { const said = saidIn(d); return { label: LABEL.duty, text: dutyName(d) + ". " + andList(said.slice(0, SAID).map(s => "«" + s + "»")) + (said.length > SAID ? " Paragrafen har " + number(said.length - SAID) + " setninger til av samme slag." : ""), refs: law ? [law] : [] }; };
  // A section AI has found and the program has not (/v1/documents/{id}/more-duties, issue #1012): the words AI points to, and the row's own mark with model and day, in the same statement.
  const aiSaid = d => d.quote || (d.words || [])[0] || saidIn(d)[0] || "";
  const aiDutyOf = (d, law) => ({ label: LABEL.duty, text: dutyName(d) + ". " + (aiSaid(d) ? "«" + aiSaid(d) + "» " : "") + d.mark, refs: law ? [law] : [] });
  // Those of the second list that AI has found, that carry AI's mark, and that the program's list does not have already; the fylkeskommune's own are left out as in `split`.
  const aiRows = (more, program, code) => split((more || []).filter(r => (r.found_by || []).includes("model") && r.mark && r.review_status === "unreviewed" && !program.some(d => d.section_id === r.section_id)), code).duties;
  // The alternatives in the order they stand on the page. `on` is whether each goes into the text.
  function alternativesOf(m, s) {
    const ideas = ideasFor(m, s).filter(i => s.ideas.includes(i.id)).map(i => ({ id: i.id, title: i.title, idea: i, on: true }));
    return [{ id: "same", title: m.same ? m.same.title : "Fortsette som i dag", said: m.same || null, own: s.same, sum: true, on: !s.out.includes("same") }, { id: "own", title: s.own.title.trim(), own: s.own, on: !!s.own.title.trim() },
      ...m.options.map(o => ({ id: slug(o.title), title: o.title, option: o, on: !s.out.includes(slug(o.title)) })), ...ideas];
  }
  // Ideas for giving the service in another way (/v1/service-ideas): those for the area of the case, and those every service can use. None is in the text until the reader takes it in.
  const WAYS = { digital: "Digital hjelp", ai: "KI i tjenesten", own_tool: "Eget verktøy", simpler: "Enklere arbeidsmåte", tasks: "Oppgaver og kompetanse", together: "Samarbeid", prevent: "Forebygging" };
  // Before an area is chosen, the areas the case itself rests on (m.near) stand in for it. Those for the service come before those for every service.
  const ideasFor = (m, s) => { const near = s.area ? [s.area] : m.near || [], all = m.ideas || []; return [...all.filter(i => i.areas.some(a => near.includes(a))), ...all.filter(i => i.areas.includes("all"))]; };
  const lawRefs = c => c.sections.filter(x => x.url).map(x => ({ publisher: "Lovdata", title: docName(x.document_title, x.document_short_title) + " " + sectionHead(x.section_number), url: x.url, date: "Slik loven sto i Lovdatas åpne data da siden ble bygd" }));
  const exampleOf = e => ({ label: LABEL.retold, text: e.who + ": " + e.did + " " + (e.measured || "Vi fant ikke at virkningen er målt."), refs: [{ publisher: e.source.publisher, title: e.source.title, url: e.source.url, date: "Lest av KI " + day(e.source.read_on) }] });
  const lawOf = c => ({ label: LABEL.analysis, more: ", loven", text: c.text, refs: lawRefs(c) });
  const NEW_LAW = "KI mener at loven må endres før dette kan gjøres.";
  const factsNamed = (m, ids) => [...new Set(ids)].map(id => m.facts.find(f => f.id === id)).filter(Boolean);
  const factsOf = (m, s) => factsNamed(m, [...(m.why ? m.why.facts : []), ...alternativesOf(m, s).filter(a => a.on && (a.option || a.said)).flatMap(a => (a.option || a.said).facts)]);
  // A request that did not get through is told as that, on the page and in the text, and never as something the build does not have.
  const LOST = "Vi fikk ikke hentet tallene og lovkravene da teksten ble laget. De er derfor ikke med.";
  function missingOf(m, s) {
    return [s.choice ? null : "Innstillingen er ikke fylt ut.", s.when.trim() ? null : m.when ? (m.whenSaid ? "Når saken må avgjøres, er gjengitt av KI." : "Når saken bør avgjøres, er et forslag fra KI.") + " Dere har ikke skrevet en egen frist." : "Frist er ikke fylt ut.", s.area ? null : "Tjenesteområde er ikke valgt.", s.area && m.duties && !s.duties.length ? "Ingen mulige plikter er valgt." : null].filter(Boolean);
  }
  // The rows that can lie on the kommune, and those the words put on the fylkeskommune alone (issue #1023), told apart as in dutyLead. Oslo is both, so there every row stays, and the page says why.
  // Kommuneloven § 3-1: «Hvert fylke unntatt Oslo utgjør en fylkeskommune.» No more than that is said of Oslo.
  const OSLO = "0301", OSLO_RULE = "kommuneloven § 3-1", OSLO_RULE_AT = "section:2018-06-22-83:kapittel-1-kapittel-3-paragraf-1";
  function split(rows, code) {
    const alone = rows.filter(r => r.levels === "fylkeskommune");
    return code === OSLO ? { duties: rows, county: [], kept: alone.length } : { duties: rows.filter(r => !alone.includes(r)), county: alone, kept: 0 };
  }
  const keptWords = (n, of) => " " + (of === 1 ? "Den" : n === of ? "Alle" : number(n) + " av de " + number(of)) + " ser ut til å gjelde bare fylkeskommunen, og er med her fordi Oslo er det eneste fylket som ikke er en fylkeskommune, etter " + OSLO_RULE + ".";
  const countyWords = (m, own = m.duties.length, n = (m.county || []).length) => m.kept ? keptWords(m.kept, own) : !n ? "" : " " + number(n) + (own ? " til" : n === 1 ? " paragraf" : " paragrafer") + " ser ut til å gjelde bare fylkeskommunen, og er ikke med her.";
  const foundWords = (m, laws, n = m.duties.length) => (n ? "Et program har funnet " + number(n) + (n === 1 ? " paragraf i " : " paragrafer i ") : "Et program har ikke funnet noen paragraf i ") + laws + " som kan legge en plikt på kommunen." + countyWords(m);
  const ruleLinked = said => { const [before, after] = said.split(OSLO_RULE); return after === undefined ? said : [before, link("section/" + enc(OSLO_RULE_AT), OSLO_RULE), after]; };
  function pickedOf(n, of, laws) {   // how many of the possible duties are in the text, also where there is one or none to pick from
    if (!of) return "Et program har ikke funnet mulige plikter for kommunen i " + laws + ". Det betyr ikke at det ikke finnes noen.";
    if (of === 1) return n ? "Den ene paragrafen et program har funnet i " + laws + ", er valgt." : "Den ene mulige plikten et program har funnet i " + laws + ", er ikke valgt. Det betyr ikke at den ikke gjelder.";
    return n ? "Valgt er " + number(n) + " av " + number(of) + " paragrafer et program har funnet i " + laws + "." : "Ingen av de " + number(of) + " mulige pliktene et program har funnet i " + laws + ", er valgt. Det betyr ikke at ingen av dem gjelder.";
  }
  // A text is a list of blocks, from which the preview, the plain text and the rich text are all drawn, so they cannot differ.
  function writer(m) {
    const blocks = [], keys = [], sources = [];
    const refs = list => [...new Set((list || []).map(r => { const key = r.url + "|" + r.title; let i = keys.indexOf(key); if (i < 0) { i = keys.push(key) - 1; sources.push(r); } return i + 1; }))].sort((a, b) => a - b);
    const head = (text, at) => blocks.push({ kind: "part", text, at }), sub = (text, at) => blocks.push({ kind: "sub", text, at }), p = (text, at) => blocks.push({ kind: "p", text, at });
    const say = (st, at) => blocks.push({ kind: "p", label: st.label + (st.more || ""), text: st.text, refs: refs(st.refs), at });
    const mine = (more, text, at) => { const all = lines(text), own = m.alone ? LABEL.mine : LABEL.own; if (!all.length) blocks.push({ kind: "p", label: own + more, text: "ikke fylt ut.", at }); for (const l of all) blocks.push({ kind: "p", label: own + more, text: l, at }); };
    const made = today => p(m.name + ". Laget " + day(today) + " med Forvaltningstvilling Norge, et privat initiativ og ikke en offentlig tjeneste.");
    // The possible duties the reader has ticked, how many were left out, and what the list is not. `none` is what is said without laws.
    function duties(s, laws, none) {
      if (!m.duties) { p(m.lost ? LOST : none, "plikter"); return; }
      const ticked = m.duties.filter(d => s.duties.includes(d.section_id));
      for (const d of ticked) say(dutyOf(d, m.lawSource[d.document_id]), "plikter");
      const ai = (m.aiDuties || []).filter(d => s.duties.includes(d.section_id));
      for (const d of ai) say(aiDutyOf(d, m.lawSource[d.document_id]), "plikter");
      p(pickedOf(ticked.length, m.duties.length, laws || "lovene") + countyWords(m), "plikter");
      if ((m.aiDuties || []).length) p("KI har funnet " + number(m.aiDuties.length) + " til. " + (ai.length ? number(ai.length) + " av dem er valgt." : "Ingen av dem er valgt."), "plikter");
      p("Listen er ikke komplett. Programmet finner ikke alle plikter, og forskrifter er ikke med. Teksten viser ikke om kommunen følger loven.", "plikter");
    }
    const list = () => { if (sources.length) { head("KILDER"); sources.forEach((r, i) => blocks.push({ kind: "source", n: i + 1, text: r.publisher + ": " + r.title.replace(/\.$/, "") + ".", url: r.url, date: r.date + "." })); } return blocks; };
    return { blocks, head, sub, p, say, mine, made, duties, list };
  }
  const lawNames = m => andList([...new Set([...(m.duties || []), ...(m.county || [])].map(d => docName(d.document_title, d.document_short_title)))]);
  // The matter's title: the reader's own where they have written one. What AI proposed says so.
  const titleOf = (m, s) => s.title.trim() || m.title + (m.decision ? PROPOSED : "");
  // The kommuneleder's text.
  function textOf(m, s, today) {
    const { blocks, head, sub, p, say, mine, made, duties, list } = writer(m);
    const area = m.areas.find(a => a.id === s.area) || null, alts = alternativesOf(m, s), why = m.why && s.ai ? m.why : null, of = ids => factsNamed(m, ids).flatMap(f => factOf(f, m.read).refs);
    blocks.push({ kind: "kind", text: "SAKSFRAMLEGG (UTKAST)" }, { kind: "title", text: titleOf(m, s), at: "saken" });
    made(today);
    const ai = blocks.length;
    head("SAKEN GJELDER", "saken");
    if (s.when.trim()) mine(", frist", s.when, "saken");   // AI's word for when is never told as a deadline
    else if (m.whenSaid) say({ label: SAID_AS[m.whenSaid.kind], more: ", når saken må avgjøres", text: m.when, refs: of(m.whenSaid.facts) }, "saken");
    else if (m.when) say({ label: LABEL.proposal, more: ", når saken bør avgjøres", text: m.when + ".", refs: of(m.why.facts) }, "saken");
    else p("Frist: ikke fylt ut.", "saken");
    if (m.who) say({ label: SAID_AS[m.who.kind], more: ", hvem som avgjør", text: m.who.text, refs: of(m.who.facts) }, "saken");
    if (why) say({ label: LABEL.analysis, text: why.text, refs: of(why.facts) }, "saken");
    if (why && m.old) p("Analysen er mer enn tre måneder gammel. Sjekk om noe har skjedd siden.", "saken");
    const facts = factsOf(m, s);
    if (facts.length) { head("BAKGRUNN", "fakta"); for (const f of facts) say(factOf(f, m.read), "fakta"); }
    head("LOVKRAV", "plikter");
    if (!area) p("Tjenesteområde er ikke valgt, så mulige plikter i loven er ikke med.", "plikter");
    else duties(s, lawNames(m), "Vi har ikke lest etter mulige plikter i lovene bak " + lower(area.label) + ".");
    head("ALTERNATIVER", "alternativer");
    p("Rekkefølgen er ikke en rangering.", "alternativer");
    for (const a of alts.filter(x => x.on)) {
      const at = "alt-" + a.id;
      sub(a.id === "own" ? "Vårt eget alternativ: " + a.title : a.title + (a.option || a.idea ? PROPOSED : ""), at);
      if (a.sum && m.figures && m.figures.change) say(m.figures.change, at); else if (a.sum && (m.lost || !a.said)) p(m.lost ? LOST : "Vi har ikke tall for hva dette vil koste framover.", at);
      const course = a.said || (a.option && a.option.said ? a.option : null);
      if (course) {   // from the decision page: the same statements in the same order
        for (const [name, st] of course.said) say({ label: SAID_AS[st.kind], more: name ? ", " + lower(name).replace(/\?$/, "") : "", text: st.text, refs: of(st.facts) }, at);
        if (notAssessed(course)) p(notAssessed(course), at);
      }
      if (a.option && a.option.said) continue;
      if (a.option) { const more = " (" + lower(a.option.field) + ")"; say({ label: LABEL.proposal, more: more + ", for", text: a.option.gives, refs: of(a.option.facts) }, at); say({ label: LABEL.proposal, more: more + ", mot", text: a.option.costs, refs: of(a.option.facts) }, at); }
      else if (a.idea) { const i = a.idea, rests = [...i.examples.map(exampleOf), ...i.law.map(lawOf)], more = " (" + lower(WAYS[i.way]) + ")", all = rests.flatMap(r => r.refs);
        say({ label: LABEL.proposal, more: more + ", for", text: i.gives, refs: all }, at); say({ label: LABEL.proposal, more: more + ", mot", text: i.costs, refs: all }, at);
        for (const r of rests) say(r, at); if (i.needs_new_law) p(NEW_LAW, at); }
      else { mine(", for", a.own.gives, at); mine(", mot", a.own.costs, at); }
    }
    if (!m.options.length && !alts.some(a => a.idea)) p("Det er ikke skrevet alternativer fra KI for denne saken.", "alternativer");
    head("ØKONOMI", "kostnad");
    if (!area) p("Tjenesteområde er ikke valgt, så kostnad og innbyggere er ikke med.", "kostnad");
    else if (m.lost) p(LOST, "kostnad");
    else { if (m.figures.cost) say(m.figures.cost, "kostnad"); else p(m.figures.none, "kostnad"); for (const g of m.figures.people) say(countAlone(g), "kostnad"); }
    p("Hva det koster å gjøre bare det loven krever, har vi ikke tall for.", "kostnad");
    head("INNSTILLING", "valg");
    const chosen = alts.find(a => a.id === s.choice && a.on);
    if (chosen) { blocks.push({ kind: "p", label: LABEL.own, text: "Vi anbefaler «" + chosen.title + "»" + (chosen.option || chosen.idea ? PROPOSED : "") + ".", at: "valg" }); mine(", begrunnelse", s.why, "valg"); }
    else { p("Innstillingen er ikke fylt ut. Den som legger fram saken, må skrive den.", "valg"); if (lines(s.why).length) mine(", begrunnelse", s.why, "valg"); }
    head("USIKKERHET");
    for (const u of m.unknowns || []) say({ label: LABEL.analysis, more: ", det vi ikke vet", text: u.unknown + " Kan endre: " + u.would_change });
    const usesAi = blocks.some(b => b.label ? BY_AI.some(l => b.label.startsWith(l)) : b.text.endsWith(PROPOSED));
    if (usesAi) p("Det som er merket «fra KI» eller «av KI», er ikke validert av en fagperson.");
    if (area) p("Framskrivingen av innbyggere er usikker, mest for små kommuner.");
    p("Opplysninger kan mangle eller være endret. Kontroller kildene før saken sendes videre.");
    if (usesAi) blocks.splice(ai, 0, { kind: "p", text: "Tekst merket «fra KI» eller «av KI» er skrevet av " + andList([...new Set([m.made, ...alts.filter(a => a.on && a.idea).map(a => madeBy(a.idea))].filter(Boolean))]) + ". Ingen fagperson har validert den." });
    return list();
  }
  const marks = b => b.refs && b.refs.length ? " " + b.refs.map(n => "[" + n + "]").join(" ") : "";
  // What the project's own check of links saw at a source's address goes with it into the text, and a dead one is not a link (issue #424).
  const seen = b => { const note = linkNote(b.url); return note ? " " + note.words : ""; };
  // A table is one block: its cells with a tab between them in the plain text, so that a spreadsheet takes them as columns.
  const words = b => b.kind === "table" ? [b.head, ...b.rows].map(r => r.join("\t")).join("\n") : b.kind === "source" ? "[" + b.n + "] " + b.text + " " + b.url + " . " + b.date + seen(b) : (b.label ? b.label + ": " : "") + b.text + marks(b);   // a space before the full stop, so that it is not read into the address
  const plainOf = blocks => blocks.map((b, i) => (i && ["part", "sub"].includes(b.kind) ? "\n" : "") + words(b)).join("\n");
  const wordsIn = blocks => plainOf(blocks.filter(b => b.kind !== "source" && b.text !== "KILDER")).split(/\s+/).filter(w => /[\p{L}\d]/u.test(w)).length;
  const TAG = { kind: "p", title: "h2", part: "h3", sub: "h4", p: "p", source: "p" };
  // The same words as elements. `on` is the preview on the page; without it, what goes to the clipboard: no class, no style.
  // Each cell ends in a space, so that the words of two cells do not run together where the table is taken as text.
  const tableOf = (b, on) => el("table", on ? {} : { border: "1" }, el("thead", {}, el("tr", {}, b.head.map(h => el("th", { scope: "col" }, h + " ")))), el("tbody", {}, b.rows.map(r => el("tr", {}, r.map(c => el("td", {}, c + " "))))));
  const drawn = (blocks, on) => blocks.map(b => b.kind === "table" ? on ? el("div", { class: "wb-table", "data-at": b.at || null, tabindex: "0", role: "region", "aria-label": "Tabell: " + b.about }, tableOf(b, on)) : tableOf(b) : el(on ? { ...TAG, title: "h3", part: "h4", sub: "h5" }[b.kind] : TAG[b.kind], on ? { "data-at": b.at || null, class: b.kind === "kind" ? "wb-kind" : null } : {},
    b.kind === "source" ? ["[" + b.n + "] " + b.text + " ", linkUnlessDead(b.url, b.url), " . " + b.date + seen(b)] : [b.label ? el("strong", {}, b.label + ":") : null, (b.label ? " " : "") + b.text + marks(b)]));
  const richOf = blocks => { const writer = new XMLSerializer(); return drawn(blocks, false).map(n => writer.serializeToString(n)).join(""); };

  // ---- the draft in the browser ------------------------------------------------------------------------------------------------
  const empty = () => ({ v: 1, title: "", when: "", area: "", ai: true, out: [], ideas: [], duties: [], same: { gives: "", costs: "" }, own: { title: "", gives: "", costs: "" }, choice: "", why: "" });
  // What the browser holds is taken a field at a time against the shape a workbench gives: an older or a broken draft must not stop the page.
  const fitted = (shape, v) => Array.isArray(shape) ? (Array.isArray(v) ? v.filter(x => typeof x === "string") : []) : typeof shape === "object" ? Object.fromEntries(Object.entries(shape).map(([k, of]) => [k, fitted(of, v && typeof v === "object" ? v[k] : undefined)])) : typeof v === typeof shape ? v : shape;
  function read(key, shape = empty()) {
    let d = null; try { d = JSON.parse(keep.get(STORE + key) || "null"); } catch (error) { /* no draft that can be read */ }
    return d && typeof d === "object" && d.v === 1 ? fitted({ ...shape, name: "", saved: "", written_on: "" }, d) : null;
  }
  function drafts(code) {
    const found = [], start = "lovgraf." + STORE + code + ".";
    try { for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); if (k.startsWith(start)) { const d = read(k.slice(("lovgraf." + STORE).length)); if (d) found.push({ matter: k.slice(start.length), ...d }); } } } catch (error) { /* the browser keeps nothing */ }
    return found.sort((a, b) => b.saved.localeCompare(a.saved));
  }
  const ownWords = d => [d.title, d.when, d.same.gives, d.same.costs, d.own.title, d.own.gives, d.own.costs, d.why].filter(t => t.trim()).join("\n\n");

  // ---- PAGE -------------------------------------------------------------------------------------------------------------------
  const tag = label => el("span", { class: "tag ki-kind " + LOOK[Object.keys(LABEL).find(k => LABEL[k] === label)] }, label);
  const sourcesOf = refs => refs.length ? el("span", { class: "wb-source" }, refs.length > 1 ? " Kilder: " : " Kilde: ", refs.map((r, i) => [i ? " · " : "", outside(r.url, r.publisher + ", " + r.title), /^Lest av KI/.test(r.date) ? " (" + lower(r.date) + ")" : ""])) : null;
  const statement = (st, as = "li") => el(as, {}, tag(st.label), " ", st.text, sourcesOf(st.refs));
  const own = whole => kiMarked(whole.data.brief) ? whole.data.brief : null;   // a text that does not say how AI made it is not used at all, as in kiBlock
  const inBox = (kind, b, about, ...body) => kiBlock(kind, { ...b, mark: null }, { about }, ...body);   // the brief's own mark names the summary, and this box may hold a part of it that is a proposal
  const madeBy = b => kiMade(b);

  async function listView(code) {
    const movedOn = pageWatch();
    const [whole, areas, all] = await Promise.all([api("/kommuner/" + enc(code)), api("/service-areas"), api("/decision-sheets").catch(notThere)]);
    if (movedOn()) return;
    const name = whole.data.region_name, b = own(whole), sheets = sheetsOf(all, code), saved = drafts(code), named = areas.data.filter(a => a.cost_lines.length);
    visit("Arbeidsbenk: " + short(name, 20));
    show(el("p", {}, link("kommune/" + enc(code), "Tilbake til " + name)), el("p", { class: "overline" }, "Arbeidsbenk · " + name), el("h1", { class: "small" }, "Hva vil du lage en sak om?"),
      el("p", { class: "lead" }, "Velg én sak. Du får fakta, alternativer og en tekst du kan lime inn i saksbehandlingssystemet."),
      saved.length ? el("section", { class: "group" }, el("h2", { class: "small" }, "Utkast i denne nettleseren"), el("ul", { class: "list" }, saved.map(d => el("li", {}, link(address(code, d.matter), d.name || d.title || d.matter), el("div", { class: "soft" }, "Sist endret " + day(d.saved)))))) : null,
      b ? inBox("proposal", b, "til saker", el("h2", { class: "small" }, "Dette må dere ta stilling til"),
        el("ul", { class: "wb-list" }, mattersOf(b.decisions, sheets).map(m => m.sheet ? el("li", {}, link(address(code, m.sheet.id), m.title), el("div", { class: "soft" }, link("decision/" + enc(m.sheet.id), "Sammenlign valgene først")), kiGrounds(m.sheet, m.sheet.headline.facts)) : el("li", {}, link(address(code, slug(m.title)), m.title), el("div", { class: "soft" }, m.decision.when), kiGrounds(b, m.decision.why.facts))))) : sheets.length ? sheets.map(x => inBox("proposal", x, "til saker", el("ul", { class: "wb-list" }, el("li", {}, link(address(code, x.id), x.question), kiGrounds(x, x.headline.facts))))) : el("p", { class: "note" }, "Det finnes ingen KI-tekst vi kan vise om " + name + ". Du kan lage en sak med tallene for et tjenesteområde."),
      el("section", { class: "group" }, el("h2", { class: "small" }, "Lag en sak om et tjenesteområde"), el("ul", { class: "list" }, named.map(a => el("li", {}, link(address(code, areaKey(a)), a.label))))));
    foot(whole, areas);
  }
  function lostView(code, matter) {
    const d = read(code + "." + matter), kept = d ? ownWords(d) : "";
    visit("Arbeidsbenk");
    show(el("h1", { class: "small" }, "Fant ikke saken"), el("p", {}, "Saken finnes ikke i oppsummeringen lenger, eller adressen er feil. ", link(address(code), "Se sakene du kan velge")),
      kept ? [el("p", {}, el("label", { for: "wb-kept" }, "Dette skrev du her før:")), el("textarea", { id: "wb-kept", class: "wb-field", rows: "10", readonly: "" }, kept)] : null);
    foot(null);
  }

  // ---- BENCH: what every workbench has in common. It holds the draft, the text beside the fields, the copying, and the area with its
  // figures and possible duties. `o` is one persona's own part: `m` the matter, `first` an empty draft, `textOf` and `missingOf` the text,
  // `parts` its three first steps, `besideOf` what stands by the copy button and not in the text, `words` whether the length is told, `into` the system the text is for, `pick` what is said without figures, and hooks for its own controls.
  async function bench(o) {
    const movedOn = pageWatch();
    const { key, m, first, textOf, missingOf, areas } = o, steps = o.steps || STEPS, now = new Date().toLocaleDateString("sv-SE"), stored = read(key, first());
    let s = stored || first(), copied = null, timer = null, storing = true, undo = null, search = "", showAll = false, asked = 0;
    if (o.tidy) o.tidy(s);

    // --- keeping what the reader writes
    const storeSays = el("p", { class: "note", role: "status", hidden: "" }, "Nettleseren lagrer ikke utkastet. Kopier teksten før du lukker siden.");
    const save = () => { clearTimeout(timer); timer = null; if (!page.isConnected) return; const value = JSON.stringify({ ...s, name: o.nameOf(s), saved: new Date().toISOString(), written_on: o.written_on || "" });
      keep.set(STORE + key, value); let there = false; try { there = localStorage.getItem("lovgraf." + STORE + key) === value; } catch (error) { /* kept for this visit only */ } if (there !== storing) { storing = there; storeSays.hidden = there; } };
    const later = () => { clearTimeout(timer); timer = setTimeout(save, 300); };
    const left = () => { if (timer) save(); if (!page.isConnected) { document.removeEventListener("visibilitychange", left); window.removeEventListener("pagehide", left); } };
    document.addEventListener("visibilitychange", left); window.addEventListener("pagehide", left);

    // --- the text
    const missing = el("ul", { class: "wb-missing", "aria-label": "Dette mangler i teksten" }), size = el("p", { class: "soft", hidden: o.words ? null : "" }), says = el("p", { role: "status", class: "wb-says" }), byHand = el("textarea", { rows: "8", readonly: "", hidden: "", class: "wb-field", "aria-label": "Teksten som skulle kopieres" });
    const preview = el("div", { class: "wb-preview", role: "region", "aria-label": "Teksten slik den blir kopiert", tabindex: "0" });
    const beside = el("div", { class: "wb-beside", hidden: o.besideOf ? null : "" });
    let blocks = [];
    function draw(at) {
      if (o.besideOf) beside.replaceChildren(...o.besideOf(m, s));
      blocks = textOf(m, s, now); preview.replaceChildren(...drawn(blocks, true));
      const lacks = [...missingOf(m, s), m.lost ? "Vi fikk ikke hentet tallene og lovkravene. Prøv igjen under «Analysen»." : null].filter(Boolean); missing.replaceChildren(...lacks.map(t => el("li", {}, t))); missing.hidden = !lacks.length; byHand.hidden = true;
      size.textContent = "Teksten er på " + number(wordsIn(blocks)) + " ord, uten kildelisten.";
      if (copied && copied !== plainOf(blocks)) { copied = null; says.textContent = "Teksten er endret etter at du kopierte. Kopier på nytt."; }
      const to = at && preview.scrollHeight > preview.clientHeight + 4 && !preview.contains(document.activeElement) ? preview.querySelector('[data-at="' + CSS.escape(at) + '"]') : null;
      if (to) preview.scrollTop += to.getBoundingClientRect().top - preview.getBoundingClientRect().top - 12;
    }
    const changed = at => { if (undo) { undo = null; again.hidden = true; } remove.removeAttribute("aria-disabled"); draw(at); later(); };
    const copy = el("button", { type: "button", class: "primary" }, "Kopier teksten");
    copy.addEventListener("click", async () => { const plain = plainOf(blocks), done = await toClipboard(plain, richOf(blocks)); byHand.hidden = done;
      if (done) { copied = plain; says.textContent = "Kopiert, " + number(plain.length) + " tegn. Lim inn i " + o.into + ". Merking og kilder er med."; }
      else { says.textContent = "Nettleseren ville ikke kopiere. Teksten står i boksen under: merk den og kopier selv."; byHand.value = plain; byHand.focus(); byHand.select(); } });
    const remove = el("button", { type: "button" }, "Slett utkastet"), again = el("button", { type: "button", hidden: "" }, "Angre");
    remove.addEventListener("click", () => { if (remove.getAttribute("aria-disabled")) return; undo = s; s = first(); clearTimeout(timer); timer = null; keep.set(STORE + key, ""); copied = null; fill(); draw(); says.textContent = "Utkastet er slettet."; again.hidden = false; remove.setAttribute("aria-disabled", "true"); });
    again.addEventListener("click", () => { s = undo; undo = null; again.hidden = true; remove.removeAttribute("aria-disabled"); fill(); draw(); save(); says.textContent = "Utkastet er tilbake."; remove.focus(); });

    // --- the reader's fields. `fill` sets every control from the draft, after it is read, deleted or brought back.
    const controls = [];
    const field = (label, get, set, at, rows) => { const id = "wb-" + controls.length + "-" + slug(label), node = el(rows ? "textarea" : "input", { id, class: "wb-field", type: rows ? null : "text", rows: rows || null, autocomplete: "off" });
      node.addEventListener("input", () => { set(node.value); changed(at); if (o.redraw) o.redraw(ui, at); }); controls.push(() => { node.value = get(); }); return el("p", { class: "wb-p" }, el("label", { for: id }, label), node); };
    const tick = (label, get, set, at, long) => { const node = el("input", { type: "checkbox", "aria-label": long || null }); node.addEventListener("change", () => { set(node.checked); changed(at); if (o.redraw) o.redraw(ui, at); }); controls.push(() => { node.checked = get(); }); return el("label", { class: "wb-tick" }, node, label); };
    const ownPart = (id, ...fields) => el("div", { class: "wb-ownpart", role: "group", "aria-label": (m.alone ? LABEL.mine : LABEL.own) + ": " + id }, tag(m.alone ? LABEL.mine : LABEL.own), fields);

    // --- the area: figures and possible duties
    const costBox = el("div", {}), dutyBox = el("div", {}), sameBox = el("div", {});
    const areaPick = el("select", { id: "wb-area" }, el("option", { value: "" }, "Velg område"), areas.map(a => el("option", { value: a.id }, a.label)));
    areaPick.addEventListener("change", () => { s.area = areaPick.value; s.duties = []; loadArea().then(() => changed("kostnad")); });
    controls.push(() => { areaPick.value = s.area; });
    const lawsOf = area => [...new Set([...(m.laws || []), ...(area && area.laws ? area.laws : [])].map(l => l.document_id))];   // those of the area, and those the matter itself names
    async function loadArea() {
      const area = areas.find(a => a.id === s.area), turn = ++asked, laws = lawsOf(area); search = ""; showAll = false; m.lost = false;
      if (!area && !laws.length) { m.figures = null; m.duties = null; drawArea(); return; }
      costBox.replaceChildren(el("p", { role: "status" }, "Henter tall og lovkrav …")); dutyBox.replaceChildren();
      // Every row of one list for each law, page by page: the program's list ("/duties") and the second list, where AI's finds are ("/more-duties").
      const everyRowOf = list => Promise.all(laws.map(async id => { const rows = []; for (let after = null, one = true; one || after; one = false) { const part = await api("/documents/" + enc(id) + list, { limit: 200, after }); rows.push(...part.data); after = part.page.next_after; } return rows; })).then(r => r.flat()).catch(notThere);
      const read = Promise.all([area && m.code ? api("/service-areas/" + enc(area.id) + "/kommuner/" + enc(m.code)).then(r => ({ lines: r.data.lines, read: ssbDays(r.provenance) })).catch(error => notThere(error) || { lines: [], read: "" }) : null, Promise.all(laws.map(id => api("/documents/" + enc(id)).catch(notThere))),
        everyRowOf("/duties"), everyRowOf("/more-duties")]);
      let got; try { got = await read; } catch (error) { if (!error || !error.failed) throw error; }
      if (turn !== asked) return;
      if (!got) { Object.assign(m, { figures: null, duties: null, aiDuties: [], lost: true }); drawArea(); return; }   // what the reader has ticked is kept for the next try
      const [figures, docs, found, more] = got;
      m.figures = figures && figuresOf(area, figures.lines, m.kommune, figures.read); Object.assign(m, laws.length && found ? split(found, m.code) : { duties: null, county: [], kept: 0 });
      m.aiDuties = m.duties ? aiRows(more, found, m.code) : [];
      docs.filter(Boolean).forEach(d => { const as = (d.build.law_data_as_of || {}).laws; if (d.data.eli) m.lawSource[d.data.id] = { publisher: "Lovdata", title: docName(d.data.title, d.data.short_title), url: d.data.eli, date: as ? "Slik loven sto i Lovdatas åpne data " + day(as.slice(0, 10)) : "Vi vet ikke hvilken dag loven ble hentet" }; });
      s.duties = s.duties.filter(id => [...(m.duties || []), ...m.aiDuties].some(d => d.section_id === id)); drawArea();
    }
    function drawArea() {
      const area = areas.find(a => a.id === s.area), f = m.figures;
      if (m.lost) {
        costBox.replaceChildren(notFetched("tallene og lovkravene", () => loadArea().then(() => { changed("kostnad"); areaPick.focus({ preventScroll: true }); })));
        sameBox.replaceChildren(el("p", {}, "Vi fikk ikke hentet tallet for hva dette vil koste framover.")); dutyBox.replaceChildren(); return;
      }
      costBox.replaceChildren(...(!f ? [el("p", {}, o.pick)] : [el("ul", { class: "wb-facts" }, f.cost ? statement(f.cost) : el("li", {}, f.none), f.people.map(g => statement(g)), f.change ? statement(f.change) : null),
        el("p", { class: "soft" }, "Tallene viser hva kommunen bruker. Hva det koster å gjøre bare det loven krever, har vi ikke tall for. ", link("service-area-kommune/" + enc(area.id) + "/" + enc(m.code), "Se tallene år for år"))]));
      sameBox.replaceChildren(...(f && f.change ? [statement(f.change, "p")] : m.same ? [] : [el("p", {}, "Vi har ikke tall for hva dette vil koste framover.")]));   // a sheet says itself what is known of the cost
      drawDuties();
      if (o.onArea) o.onArea(ui);
    }
    function drawDuties() {
      const area = areas.find(a => a.id === s.area);
      if (!lawsOf(area).length && !area) { dutyBox.replaceChildren(); return; }
      const behind = area ? "lovene bak " + lower(area.label) : "lovene saken nevner";
      const heading = el("h3", {}, "Mulige plikter ", notReviewed());
      if (!m.duties) { dutyBox.replaceChildren(heading, el("p", {}, "Vi har ikke lest etter mulige plikter i " + behind + ".")); return; }
      const laws = lawNames(m) || behind, total = m.duties.length;
      const ai = m.aiDuties || [];
      if (!total && !ai.length) { dutyBox.replaceChildren(heading, el("p", {}, foundWords(m, laws) + " Det betyr ikke at det ikke finnes noen. Forskrifter er ikke med.")); return; }
      const box = el("fieldset", { class: "wb-duties" }), count = el("p", { role: "status", class: "soft" }), input = el("input", { type: "search", id: "wb-duty", class: "wb-field", autocomplete: "off", value: search });
      const matches = d => { const w = search.trim().toLowerCase(); return !w || (dutyName(d) + " " + saidIn(d).join(" ") + " " + (d.mark ? aiSaid(d) : "")).toLowerCase().includes(w); };
      const say = () => { count.textContent = number([...m.duties, ...ai].filter(matches).length) + " treff. Du har valgt " + number(s.duties.length) + " av " + number(total + ai.length) + "."; };
      // The sections AI has found stand as a group of their own under the program's, each with AI's mark (issue #1012). The group is open when the reader searches or has ticked one of them.
      const aiRow = (d, i) => { const id = "wb-k" + i, node = el("input", { type: "checkbox", id, "aria-describedby": id + "s", checked: s.duties.includes(d.section_id) ? "" : null }), law = m.lawSource[d.document_id];
        node.addEventListener("change", () => { s.duties = node.checked ? [...s.duties, d.section_id] : s.duties.filter(x => x !== d.section_id); say(); changed("plikter"); });
        return el("div", { class: "wb-duty" }, el("label", { class: "wb-tick", for: id }, node, el("span", {}, dutyName(d))), el("div", { id: id + "s", class: "soft" }, aiSaid(d) ? "«" + aiSaid(d) + "» " : null, d.mark),
          el("div", { class: "soft wb-duty-links" }, link("section/" + enc(d.section_id), "Les paragrafen"), law ? [" · ", outside(law.url, "Loven hos Lovdata")] : null)); };
      const aiGroup = () => { const shown = ai.filter(matches); return !ai.length ? null : el("details", { class: "more", id: "wb-ki-plikter", open: search.trim() && shown.length || ai.some(d => s.duties.includes(d.section_id)) ? "" : null },
        el("summary", {}, "Funnet av KI (" + number(shown.length) + (shown.length < ai.length ? " av " + number(ai.length) : "") + ")"), el("p", { class: "soft" }, "Paragrafer KI har funnet, og som programmet ikke har. Ingen av dem er validert."), shown.map(d => aiRow(d, ai.indexOf(d)))); };
      const row = (d, i) => { const id = "wb-d" + i, node = el("input", { type: "checkbox", id, "aria-describedby": id + "s", checked: s.duties.includes(d.section_id) ? "" : null }), law = m.lawSource[d.document_id];
        node.addEventListener("change", () => { s.duties = node.checked ? [...s.duties, d.section_id] : s.duties.filter(x => x !== d.section_id); say(); changed("plikter"); });
        return el("div", { class: "wb-duty" }, el("label", { class: "wb-tick", for: id }, node, el("span", {}, dutyName(d))), el("div", { id: id + "s", class: "soft" }, "«" + (saidIn(d)[0] || "") + "»", saidIn(d).length > 1 ? " Og " + number(saidIn(d).length - 1) + " til." : null),
          el("div", { class: "soft wb-duty-links" }, link("section/" + enc(d.section_id), "Les paragrafen"), law ? [" · ", outside(law.url, "Loven hos Lovdata")] : null)); };
      const list = () => { const chosen = m.duties.filter(d => s.duties.includes(d.section_id)), rest = m.duties.filter(d => !s.duties.includes(d.section_id) && matches(d)), shown = showAll || search.trim() ? rest : rest.slice(0, ROWS), number_ = d => m.duties.indexOf(d);
        const more = rest.length > shown.length ? el("button", { type: "button" }, "Vis alle " + number(rest.length)) : null;
        if (more) more.addEventListener("click", () => { showAll = true; list(); const next = box.querySelectorAll(".wb-duty input")[chosen.length + ROWS]; if (next) next.focus({ preventScroll: true }); });
        box.replaceChildren(...[el("legend", {}, "Mulige plikter i " + behind), chosen.length ? el("p", { class: "wb-group" }, "Valgt") : null, ...chosen.map(d => row(d, number_(d))), chosen.length && shown.length ? el("p", { class: "wb-group" }, "Ikke valgt") : null, ...shown.map(d => row(d, number_(d))),
          !rest.length && search.trim() && !ai.some(matches) ? el("p", {}, "Ingen " + (chosen.length ? "flere " : "") + "treff på «" + search.trim() + "». Det betyr ikke at det ikke finnes en plikt.") : null, more, aiGroup()].filter(Boolean)); say(); };
      input.addEventListener("input", () => { search = input.value; list(); });
      list();
      dutyBox.replaceChildren(heading, el("p", {}, ruleLinked(foundWords(m, laws)), " Programmet tar feil, og det finner ikke alle. Forskrifter er ikke med. Kryss av for dem som betyr noe for saken."),
        el("p", { class: "wb-p" }, el("label", { for: "wb-duty" }, "Finn en mulig plikt"), input, el("span", { class: "soft" }, "Søk etter et ord, for eksempel «plan» eller «samarbeid».")), count, box);
    }

    const ui = { get s() { return s; }, m, field, tick, ownPart, changed, later, draw, loadArea, areaPick, costBox, dutyBox, sameBox, statement, controls };
    const fill = () => { for (const c of controls) c(); if (o.filled) o.filled(ui); const had = s.area; loadArea().then(() => { if (had === s.area) draw(); }); };

    // --- the page
    const step = (id, words) => { const [, n, name] = /^(\d\. )(.*)$/.exec(words), go = el("button", { type: "button" }, el("span", { class: "wb-n" }, n), name); go.addEventListener("click", () => { const h = document.querySelector("#" + id + " h2"); h.scrollIntoView(); h.focus({ preventScroll: true }); }); return go; };
    const part = (id, words, ...nodes) => el("section", { id, class: id === "wb-teksten" ? "wb-text" : null }, el("h2", { tabindex: "-1" }, words), nodes);
    const [saken, analysen, alternativene] = o.parts(ui).map((nodes, i) => part(["wb-saken", "wb-analysen", "wb-alternativene"][i], (i + 1) + ". " + steps[i], nodes));
    const teksten = part("wb-teksten", "4. " + steps[3], missing, size, el("p", { class: "wb-copy" }, copy), says, byHand, storeSays, beside, preview,
      el("p", { class: "soft" }, "Det du skriver, lagres bare i denne nettleseren. Andre som bruker samme nettleser, kan se det. Skriv ikke navn på privatpersoner eller noe som er taushetsbelagt."), el("p", { class: "wb-copy" }, remove, " ", again));
    const page = el("div", { class: "wb" }, el("div", { class: "wb-work" }, saken, analysen, alternativene), teksten);
    fill();
    await loadArea();
    if (movedOn()) return;
    visit(o.visited);
    show(o.heads(stored), el("div", { class: "tabs wb-steps", role: "group", "aria-label": "Gå til en del av saken" }, ["wb-saken", "wb-analysen", "wb-alternativene", "wb-teksten"].map((id, i) => step(id, (i + 1) + ". " + steps[i]))), page);
    draw(); foot(...o.bodies);
  }

  async function open(code, matter, part) {
    const movedOn = pageWatch();
    if (code === "horing") return hearingBench(matter);
    if (code === "skjema") return formBench(matter);
    if (code === "paragraf") return sectionBench(matter);
    if (code === "stortinget") return backgroundBench(matter);
    if (code === "naering") return noticeBench(matter);
    if (code === "bedrift") return firmBench();
    if (code === "innbygger") return citizenBench(matter);
    if (code === "motet") return caseBench(matter);
    if (code === "jurist") return dutyBench(matter);
    if (code === "departement") return ministryBench(matter, part);
    if (!code) { const mine = mineKommune(); if (!mine) { location.replace("#kommune"); return; } history.replaceState(null, "", "#" + address(mine.code)); return listView(mine.code); }
    if (!matter) return listView(code);
    const [whole, all, sheets, others] = await Promise.all([api("/kommuner/" + enc(code)), api("/service-areas"), api("/decision-sheets").catch(notThere), api("/service-ideas").catch(notThere)]);
    if (movedOn()) return;
    const sheet = sheets ? sheets.data.find(x => x.id === matter && x.region_code === code && kiMarked(x)) || null : null;   // a decision the reader has compared on its own page (issue #584)
    const name = whole.data.region_name, b = sheet || own(whole), areas = all.data.filter(a => a.cost_lines.length), decision = sheet ? sheetMatter(sheet) : b ? b.decisions.find(d => slug(d.title) === matter) : null, about = decision ? null : areas.find(a => areaKey(a) === matter);
    if (!decision && !about) { lostView(code, matter); return; }
    // The matter, as the text needs it. A decision of the brief does not say which area it is about; where the figures it rests on are of one area, that one is filled in and can be changed.
    const now = new Date().toLocaleDateString("sv-SE"), rests = decision ? [...decision.why.facts, ...decision.options.flatMap(o => o.facts), ...(decision.same ? decision.same.facts : [])] : [];
    const m = { code, name, kommune: name, sheet: !!sheet, decision: !!decision, title: decision ? decision.title : "Hva skal " + name + " gjøre med " + lower(about.label) + "?", when: decision ? decision.when : "", why: decision ? decision.why : null, options: decision ? decision.options : [], facts: decision ? b.facts : [], same: decision && decision.same ? decision.same : null, whenSaid: decision && decision.whenSaid ? decision.whenSaid : null, who: decision && decision.who ? decision.who : null, unknowns: decision && decision.unknowns ? decision.unknowns : [],
      read: ssbDays((sheet ? sheets : whole).provenance), ideas: others ? others.data.filter(i => kiMarked(i) && WAYS[i.way]) : [], made: b ? madeBy(b) : "", old: !!b && (Date.parse(now) - Date.parse(b.written_on)) / 864e5 > OLD_DAYS, areas, figures: null, duties: null, lawSource: {} };
    const guess = sheet ? [sheet.service_area_id].filter(id => areas.some(a => a.id === id)) : [["omsorg:", "service_area:omsorgstjenester"], ["skole:", "service_area:grunnskole"]].filter(([start]) => rests.some(f => f.startsWith(start))).map(g => g[1]).filter(id => areas.some(a => a.id === id));
    // The areas whose people or money the case's own figures are about: they pick which ideas are shown before the reader has chosen an area, and fill in nothing.
    m.near = [[/^(omsorg:|(pop|sum|diff):80\+:|per80:)/, "service_area:omsorgstjenester"], [/^(skole:|(pop|sum|diff):6-15:)/, "service_area:grunnskole"], [/^(pop|sum|diff):1-5:/, "service_area:barnehage"]].filter(([about]) => rests.some(f => about.test(f))).map(g => g[1]).filter(id => areas.some(a => a.id === id));
    const rewritten = stored => stored && decision && stored.written_on && stored.written_on !== b.written_on;
    // --- the recommendation: one of the alternatives in the text, or none
    const choiceBox = el("div", { class: "wb-options" }), few = el("p", { class: "note", hidden: "" }, "Teksten har bare ett alternativ. De som skal avgjøre saken, bør ha noe å velge mellom."), choiceSays = el("p", { role: "status", class: "soft" });
    const none = el("button", { type: "button", hidden: "" }, "Fjern valget");
    function drawChoice(ui) {
      const alts = alternativesOf(m, ui.s).filter(a => a.on);
      if (ui.s.choice && !alts.some(a => a.id === ui.s.choice)) { ui.s.choice = ""; choiceSays.textContent = "Anbefalingen er fjernet fordi alternativet ikke er med lenger."; ui.draw("valg"); ui.later(); }
      few.hidden = alts.length > 1; none.hidden = !ui.s.choice;
      choiceBox.replaceChildren(...alts.map(a => { const r = el("input", { type: "radio", name: "wb-choice", value: a.id }); r.checked = ui.s.choice === a.id; r.addEventListener("change", () => { ui.s.choice = a.id; none.hidden = false; choiceSays.textContent = ""; ui.changed("valg"); }); return el("label", { class: "wb-tick" }, r, el("span", {}, a.title + (a.option || a.idea ? PROPOSED : ""))); }));
    }
    const ideaBox = el("div", {});
    function drawIdeas(ui) {   // drawn again when the area is changed; one frame for each model and day
      const rows = ideasFor(m, ui.s), makers = [...new Set(rows.map(madeBy))], area = areas.find(a => a.id === ui.s.area);
      const card = i => { const box = el("input", { type: "checkbox", "aria-label": "Ta med i teksten: " + i.title }); box.checked = ui.s.ideas.includes(i.id);
        box.addEventListener("change", () => { ui.s.ideas = box.checked ? [...ui.s.ideas, i.id] : ui.s.ideas.filter(x => x !== i.id); drawChoice(ui); ui.changed("alt-" + i.id); });
        return el("article", { class: "wb-alt" }, el("h4", {}, i.title), el("p", {}, tag(LABEL.proposal), " " + WAYS[i.way] + (i.areas.includes("all") ? ". Kan brukes i alle tjenester." : "")), el("p", {}, el("strong", {}, "For: "), i.gives), el("p", {}, el("strong", {}, "Mot: "), i.costs),
          i.examples.length ? [el("p", { class: "wb-group" }, i.examples.length === 1 ? "En som har gjort det" : "Noen som har gjort det"), el("ul", { class: "wb-facts" }, i.examples.map(e => statement(exampleOf(e))))] : el("p", { class: "soft" }, "KI har ikke funnet noen som har gjort dette."),
          i.law.length ? [el("p", { class: "wb-group" }, "Hva loven sier"), el("ul", { class: "wb-facts" }, i.law.map(c => statement(lawOf(c))))] : null, i.needs_new_law ? el("p", { class: "note" }, NEW_LAW) : null, el("label", { class: "wb-tick" }, box, "Ta med i teksten")); };
      ideaBox.replaceChildren(...(rows.length ? [el("h3", {}, "Andre måter å gjøre det på"), el("p", {}, "Slik kan de samme folkene hjelpe flere" + (area ? " i " + lower(area.label) : "") + ". Ta med dem dere vil se på. Rekkefølgen er ikke en rangering."), area ? null : el("p", { class: "soft" }, (m.near.length ? "Vi viser forslag for " + m.near.map(id => lower(areas.find(a => a.id === id).label)).join(" og for ") + ", som tallene i saken gjelder. " : "") + "Velg et tjenesteområde under «Saken» for å se forslagene for det."),
        ...makers.map(by => { const own = rows.filter(i => madeBy(i) === by); return kiBlock("proposal", { ...own[0], mark: null }, { about: "til andre måter å gjøre det på" }, own.slice(0, 4).map(card), own.length > 4 ? el("details", { class: "more" }, el("summary", {}, "Vis " + number(own.length - 4) + " til"), own.slice(4).map(card)) : null); })].filter(Boolean) : []));
    }
    return bench({ key: code + "." + matter, m, areas, textOf, missingOf, into: "saksbehandlingssystemet", pick: "Velg et tjenesteområde under «Saken» for å se kostnad, innbyggere og mulige plikter.", written_on: b ? b.written_on : "",
      first: () => ({ ...empty(), area: about ? about.id : guess.length === 1 ? guess[0] : "" }), nameOf: s => titleOf(m, s),
      tidy: s => { if (about) s.area = about.id; const known = ["same", ...m.options.map(o => slug(o.title))]; s.out = s.out.filter(x => known.includes(x)); if (s.choice && !alternativesOf(m, s).some(a => a.id === s.choice && a.on)) s.choice = ""; },
      redraw: (ui, at) => { if (["alt-own", "alternativer"].includes(at)) drawChoice(ui); }, filled: ui => { choiceSays.textContent = ""; drawChoice(ui); }, parts: partsOf, visited: (decision ? "Sak foreslått av KI: " : "Sak: ") + short(m.title, 24), bodies: [whole, all, others, sheet ? sheets : null].filter(Boolean),
      onArea: ui => { drawIdeas(ui); drawChoice(ui); },
      heads: stored => [el("p", {}, link("kommune/" + enc(code), name), " · ", link(address(code), "Alle saker"), sheet ? [" · ", link("decision/" + enc(sheet.id), "Sammenlign valgene")] : null), el("p", { class: "overline" }, "Arbeidsbenk · " + name), el("h1", { class: "small" }, decision ? "Sak foreslått av KI" : m.title),   // the title AI proposed stands in the KI block under it
        rewritten(stored) ? el("p", { class: "note" }, (sheet ? "Forslaget fra KI" : "KI-oppsummeringen") + " er skrevet på nytt siden sist. Det du skrev, er beholdt. Se over valgene dine.") : null] });
    function partsOf(ui) {
      const { field, tick, ownPart, areaPick, costBox, dutyBox, sameBox } = ui;
      none.addEventListener("click", () => { ui.s.choice = ""; ui.changed("valg"); drawChoice(ui); choiceSays.textContent = "Valget er fjernet."; const r = choiceBox.querySelector("input"); if (r) r.focus(); });
      const take = (id, title) => tick("Ta med i teksten", () => !ui.s.out.includes(id), on => { ui.s.out = on ? ui.s.out.filter(x => x !== id) : [...ui.s.out, id]; }, "alternativer", "Ta med i teksten: " + title);
      const whyFacts = factsNamed(m, rests).map(f => factOf(f, m.read)), retold = whyFacts.filter(f => f.label === LABEL.retold), figures = whyFacts.filter(f => f.label !== LABEL.retold);
      const saken = [
        m.why ? inBox("description", b, "om saken og hvorfor den er viktig", el("h3", {}, m.title), m.when ? el("p", { class: "wb-when" }, el("strong", {}, "Når: "), m.when) : null, statement({ label: LABEL.analysis, text: m.why.text, refs: factsNamed(m, m.why.facts).flatMap(f => factOf(f, m.read).refs).filter((r, i, l) => l.findIndex(x => x.url + x.title === r.url + r.title) === i) }, "p"),
          m.old ? el("p", { class: "note" }, "Oppsummeringen er mer enn tre måneder gammel. Sjekk om noe har skjedd siden.") : null, tick("Ta med analysen fra KI i teksten", () => ui.s.ai, on => { ui.s.ai = on; }, "saken"))
          : ownPart("hva saken gjelder", field("Hva skal avgjøres?", () => ui.s.title, v => { ui.s.title = v; }, "saken"), field("Når må det avgjøres?", () => ui.s.when, v => { ui.s.when = v; }, "saken")),
        m.why ? ownPart("tittel og frist", field("Egen tittel på saken", () => ui.s.title, v => { ui.s.title = v; }, "saken"), field("Egen frist", () => ui.s.when, v => { ui.s.when = v; }, "saken"), el("p", { class: "soft" }, "Det dere skriver her, erstatter forslagene fra KI i teksten.")) : null,
        m.decision ? el("p", { class: "wb-p" }, el("label", { for: "wb-area" }, "Hvilket tjenesteområde gjelder saken?"), areaPick) : null];
      const several = (rows, what) => [el("ul", { class: "wb-facts" }, rows.slice(0, 5).map(f => statement(f))), rows.length > 5 ? el("details", { class: "more" }, el("summary", {}, "Vis " + number(rows.length - 5) + " " + what + " til"), el("ul", { class: "wb-facts" }, rows.slice(5).map(f => statement(f)))) : null];
      // What AI has retold from other pages stands in AI's own frame, with the model, the date and "Ikke validert". "Fakta" is the sources' own figures.
      const analysen = [!figures.length ? null : m.sheet ? inBox("summary", b, "om tallene saken bygger på", el("h3", {}, "Tall saken bygger på"), el("p", { class: "soft" }, "Tallene er hentet fra SSB eller regnet ut av oss da siden ble bygd. Setningene rundt dem er skrevet av KI."), several(figures, "tall")) : [el("h3", {}, "Tall saken bygger på"), several(figures, "tall")],
        retold.length ? inBox("summary", b, "fra andres sider",
          el("p", { class: "soft" }, "KI har lest sidene og fortalt med egne ord hva som står der. Ingen har kontrollert det. Åpne kilden før du bruker det."), several(retold, "gjengivelser")) : null,
        el("h3", {}, "Kostnad og innbyggere"), costBox, dutyBox];
      const once = refs => refs.filter((r, i, l) => l.findIndex(x => x.url + x.title === r.url + r.title) === i);
      // What the course is stands open. The points are one press away: the reader has compared them on the decision page, and all are in the text.
      const saidOf = ([point, st]) => el("li", {}, point ? el("strong", {}, point + (/\?$/.test(point) ? " " : ": ")) : null, statement({ label: SAID_AS[st.kind], text: st.text, refs: once(factsNamed(m, st.facts).flatMap(f => factOf(f, m.read).refs)) }, "span"));
      const courseBox = o => [el("ul", { class: "wb-facts" }, saidOf(o.said[0])), notAssessed(o) ? el("p", { class: "notassessed" }, notAssessed(o)) : null,
        el("details", { class: "more" }, el("summary", {}, "Se vurderingen, punkt for punkt (" + number(o.said.length - 1) + ")"), el("ul", { class: "wb-facts" }, o.said.slice(1).map(saidOf)))];
      const alt = (title, ...nodes) => el("article", { class: "wb-alt" }, el("h3", {}, title), nodes);
      const alternativene = [el("p", {}, "Alle er med i teksten til du tar dem ut. Rekkefølgen er ikke en rangering."),
        alt(m.same ? m.same.title : "Fortsette som i dag", m.same ? inBox("proposal", b, "til å fortsette som i dag", courseBox(m.same)) : null, sameBox, ownPart("fortsette som i dag", field("Hva taler for?", () => ui.s.same.gives, v => { ui.s.same.gives = v; }, "alt-same", 2), field("Hva taler mot?", () => ui.s.same.costs, v => { ui.s.same.costs = v; }, "alt-same", 2)), take("same", "Fortsette som i dag")),
        alt("Vårt eget alternativ", ownPart("eget alternativ", field("Hva vil dere gjøre?", () => ui.s.own.title, v => { ui.s.own.title = v; }, "alt-own"), field("Hva taler for?", () => ui.s.own.gives, v => { ui.s.own.gives = v; }, "alt-own", 2), field("Hva taler mot?", () => ui.s.own.costs, v => { ui.s.own.costs = v; }, "alt-own", 2)), el("p", { class: "soft" }, "Kommer med i teksten når du har skrevet hva dere vil gjøre.")),
        m.options.length ? inBox("proposal", b, "til alternativer", m.options.map(o => o.said ? alt(o.title, el("p", {}, tag(LABEL.proposal), " Fag: " + lower(o.field)), courseBox(o), take(slug(o.title), o.title)) : alt(o.title, el("p", {}, tag(LABEL.proposal), " Fag: " + lower(o.field)), el("p", {}, el("strong", {}, "For: "), o.gives), el("p", {}, el("strong", {}, "Mot: "), o.costs),
          el("p", { class: "soft" }, sourcesOf(factsNamed(m, o.facts).flatMap(f => factOf(f, m.read).refs).filter((r, i, l) => l.findIndex(x => x.url + x.title === r.url + r.title) === i))), take(slug(o.title), o.title)))) : el("p", { class: "note" }, "KI har ikke skrevet alternativer for denne saken. Beskriv gjerne minst ett eget."),
        ideaBox, few, el("fieldset", { class: "wb-choice" }, el("legend", {}, "Hva anbefaler dere?"), choiceBox, none, choiceSays, field("Hvorfor?", () => ui.s.why, v => { ui.s.why = v; }, "valg", 3))];
      return [saken, analysen, alternativene];
    }
  }
  return { LOST, drafts, sourcesOf, split, aiRows, aiDutyOf, foundWords, pickedOf, drawn, open, way, address, bench, writer, lawNames, areaKey, LABEL, sheetMatter, textOf, plainOf, wordsIn, figuresOf, factOf, slug };
})();

const lawDated = build => { const as = build.law_data_as_of || {}; return id => { const on = kindOfId(id) === "law" ? as.laws : as.regulations; return on ? "Slik teksten sto " + day(on.slice(0, 10)) : "Vi vet ikke hvilken dag teksten ble hentet"; }; };
