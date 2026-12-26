// ---- the workbench for one who leads a ministry (issue #647): from a finding to an assignment, and from the ministry's laws to fewer demands on kommuner ----
// #arbeidsbenk/departement picks the ministry, #arbeidsbenk/departement/<name> the matter. A matter is one of Riksrevisjonen's reports, or "kommunekrav": what the ministry's
// laws and regulations may ask of kommuner. The findings are quoted from the committee's rendering, and the page never says what the ministry has done since. AI's ideas are
// those of the ministry's own summary that rest on the same report (ogl_publish.ministrybrief). What a law may ask is never called unnecessary: the reader asks for a review.
const ministryTask = (() => {
  const { LABEL } = workbench, { filled, joined, count } = sectionReport;
  const WAYS = [["keep", "Fortsette som i dag"], ["show", "Be etaten vise om det blir bedre"], ["evaluate", "Bestille en evaluering"], ["simplify", "Be om forslag til enklere regler"]];
  const DEMAND_WAYS = [["keep", "Beholde kravene som i dag"], ["reporting", "Be om mindre rapportering"], ["goals", "Sette mål i stedet for å si hvordan"], ["supervision", "Se tilsyn i sammenheng"]];
  const DEMANDS = "kommunekrav", LETTER = "letter", NOTE = "note", KINDS = [[LETTER, "En tekst til tildelingsbrevet"], [NOTE, "Et notat til ledelsen i departementet"]];
  const fact = (text, refs) => ({ label: LABEL.fact, text, refs }), quote = text => "«" + text + "»";
  const keyOf = audit => audit.id.split(":").pop();

  // The advice as it is given: a paragraph and the items under it are one piece, since an item alone does not say who should do it.
  function adviceOf(rows) {
    const out = [];
    for (const r of rows) if (r.kind === "item" && out.length) out[out.length - 1].push(r.text); else out.push([r.text]);
    return out;
  }
  // One figure of whom the services are for, and what the ages alone bring. SSB's own projection is a fact; ours is a sum, and says so.
  function figureOf(l) {
    const then = (l.ahead || []).find(a => a.alternative === "MMM" && a.year === "2035"), source = [{ publisher: "SSB", title: "Tabell " + l.table + ": " + l.title, url: l.url, date: "Tall for " + l.year }];
    const ahead = !then ? null : l.kind === "right" ? fact("SSB venter " + ministry.amountOf(l, then.value) + " i 2035 (hovedalternativet).", [{ publisher: "SSB", title: "Tabell 14740: framskriving av folkemengden", url: "https://www.ssb.no/statbank/table/14740", date: "Hentet da nettsiden ble bygget" }])
      : { label: LABEL.sum, text: "Hvis like stor del av hver aldersgruppe bruker tjenesten som i dag, blir tallet " + ministry.amountOf(l, then.value) + " i 2035. Det er et regnestykke, ikke en prognose.", refs: [...source, { publisher: "SSB", title: "Tabell 14740: framskriving av folkemengden", url: "https://www.ssb.no/statbank/table/14740", date: "Hentet da nettsiden ble bygget" }] };
    return { id: l.id, title: l.title, facts: [fact(l.title + ": " + ministry.amountOf(l, l.value) + " " + l.means + (/^\d/.test(l.year) ? ", " + l.year : "") + ".", source), ahead].filter(Boolean) };
  }
  // What AI has written for this ministry that rests on this report: its ideas and options, each with what it gives and what it needs, and the patterns it saw.
  function ideasOn(brief, audit) {
    if (!brief) return { ideas: [], patterns: [] };
    const here = new Set(brief.facts.filter(f => [audit.document_url, audit.case_url, audit.recommendation_url].includes(f.url)).map(f => f.id)), rests = x => x.facts.some(id => here.has(id));
    const of = x => ({ id: workbench.slug(x.title), title: x.title, what: x.what || "", gives: x.gives, needs: x.needs || x.costs, facts: x.facts });
    const all = [...brief.ideas, ...brief.decisions.flatMap(d => d.options)].filter(rests).map(of);
    return { ideas: all.filter((x, i) => all.findIndex(y => y.id === x.id) === i), patterns: brief.patterns.filter(rests) };
  }
  const refsOf = (brief, ids) => ids.map(id => brief.facts.find(f => f.id === id)).filter(Boolean).flatMap(f => workbench.factOf(f).refs).map(r => /^#/.test(r.url) ? { ...r, url: location.href.split("#")[0] + r.url } : r);

  // --- a finding
  // The grade is the audit's, never the ministry's (issue #709): it stands under that name only, with the sentence that names the ministry responsible.
  const overallOf = (o, words) => !o ? [] : ["Riksrevisjonens samlede vurdering av undersøkelsen: " + o.grade + "." + (o.passages.length ? " " + o.passages.map(words).join(" ") : ""), o.passages.some(p => p.text.includes(o.responsible)) ? null : "Om ansvaret står det: " + quote(o.responsible)].filter(Boolean);
  function findingOf(name, audit, d) {
    const at = [{ publisher: "Stortinget", title: "Innstillingen om " + ministry.auditName(audit), url: audit.recommendation_url || audit.case_url, date: "Hentet da nettsiden ble bygget" }], report = [{ publisher: "Riksrevisjonen", title: ministry.auditName(audit) + ": " + audit.title, url: audit.document_url, date: "Rapporten er fra sesjonen " + audit.session.replace("-", "–") }];
    const words = s => [s.text, ...s.items].map(quote).join(" "), others = audit.ministries.filter(x => x !== name);
    return { name, title: "Oppfølging av rapporten «" + audit.title + "»", audit, report: fact("Riksrevisjonen har levert rapporten «" + audit.title + "», " + ministry.auditName(audit) + "." + (others.length ? " Den gjelder også " + joined(others) + "." : ""), [...report, ...at]),
      grades: [...overallOf(audit.overall, words).map(t => fact(t, at)), ...audit.graded_sentences.map(s => fact("Slik gjengir kontrollkomiteen kritikken: " + words(s), at))], elsewhere: audit.other_graded_sentences.length,
      found: audit.conclusions.map((c, i) => ({ id: "c" + i, ...fact("Riksrevisjonen fant: " + quote(c), at) })), advice: adviceOf(audit.advice).map((a, i) => ({ id: "a" + i, ...fact("Riksrevisjonens anbefaling: " + a.map(quote).join(" "), at) })),
      numbers: (d.lines || []).map(figureOf), ...ideasOn(d.brief, audit), brief: d.brief, texts: d.texts || [], dated: d.dated, rule: d.rule || null };
  }
  const empty = () => ({ v: 1, kind: LETTER, agency: "", skip: [], take: [], ideas: [], goal: "", measure: "", task: "", report: "", own: { title: "", gives: "", costs: "" }, choice: "", why: "" });
  const alternativesOf = s => [...WAYS.map(([id, title]) => ({ id, title, on: true, today: id === "keep", own: { gives: "", costs: "" } })), { id: "own", title: s.own.title.trim(), on: !!s.own.title.trim(), own: s.own }];
  const need = what => "Må fylles ut av dere: " + what + ".";
  const OPEN = [["agency", "hvilken etat teksten er til"], ["goal", "hva dere vil oppnå"], ["measure", "hvordan dere vil se om det blir bedre"], ["task", "hva etaten skal gjøre"], ["report", "når og hvordan etaten skal melde tilbake"]];
  function missingOf(m, s) {
    const today = s.choice === "keep";
    return [s.choice ? null : "Dere har ikke valgt hvordan dere vil følge opp.", today && s.kind === LETTER ? "Dere har valgt å fortsette som i dag. Da trengs ikke noe oppdrag. Velg et notat hvis ledelsen skal vite hvorfor." : null,
      ...(today ? [] : OPEN.filter(([k]) => (s.kind === LETTER || k !== "agency") && !filled(s[k])).map(([, what]) => need(what))), s.kind === NOTE && !filled(s.why) ? need("hvorfor dere velger dette") : null].filter(Boolean);
  }
  const ideaWords = i => i.title + "." + (i.what ? " " + i.what : "") + " Dette kan det gi: " + i.gives + " Dette krever det: " + i.needs;
  function tellIdeas(m, s, say) { for (const i of m.ideas.filter(x => s.ideas.includes(x.id))) say({ label: LABEL.proposal, more: ", idé", text: ideaWords(i), refs: refsOf(m.brief, i.facts) }, "i-" + i.id); }
  function sidesOf(m, id, say, at) { const t = sectionReport.textFor(m, id); if (t) for (const [side, word] of [["for", ", for"], ["against", ", mot"]]) for (const c of t[side]) say({ label: LABEL.proposal, more: word, text: c.text, refs: sectionReport.claimRefs(c, m) }, at); return !!t; }

  function textOf(m, s, today) {
    const w = workbench.writer(m), { blocks, head, sub, p, say, mine, made, list } = w, note = s.kind === NOTE, keep = s.choice === "keep", open = (key, at, more = "") => filled(s[key]) ? mine(more, s[key], at) : p(need(OPEN.find(o => o[0] === key)[1]), at), picked = alternativesOf(s).find(a => a.id === s.choice && a.on);
    const found = m.found.filter(x => !s.skip.includes(x.id)), advice = m.advice.filter(x => !s.skip.includes(x.id)), figures = m.numbers.filter(f => s.take.includes(f.id)), makers = [...new Set([...(note ? m.texts.map(t => sectionReport.madeBy(sectionReport.makerOf(t))) : []), ...(m.ideas.some(i => s.ideas.includes(i.id)) ? [sectionReport.madeBy(sectionReport.makerOf(m.brief))] : [])])];
    blocks.push({ kind: "kind", text: note ? "NOTAT TIL LEDELSEN (UTKAST)" : "TIL TILDELINGSBREVET (UTKAST)" }, { kind: "title", text: m.title, at: "saken" });
    made(today);
    if (!note) open("agency", "agency", ", til");
    if (makers.length) p("Tekst merket «fra KI» er skrevet av " + makers.join("; ") + ". Ingen fagperson har validert den.");
    head("BAKGRUNN", "saken"); say(m.report, "saken"); for (const g of m.grades) say(g, "saken");
    head("HVA RIKSREVISJONEN FANT", "found");
    for (const x of found) say(x, x.id);
    if (!m.found.length) p("Innstillingen gjengir ingen konklusjoner vi har kunnet hente. Åpne rapporten.", "found");
    if (found.length < m.found.length) p("Dere har tatt ut " + count(m.found.length - found.length, "funn", "funn") + ".", "found");
    if (advice.length) { head("HVA RIKSREVISJONEN ANBEFALER", "advice"); for (const x of advice) say(x, x.id); }
    if (advice.length < m.advice.length) p("Dere har tatt ut " + count(m.advice.length - advice.length, "anbefaling", "anbefalinger") + ".", "advice");
    if (figures.length) { head("HVEM DET GJELDER", "figures"); for (const f of figures) for (const x of f.facts) say(x, "f-" + f.id); }
    if (note) {
      head("ALTERNATIVER", "alternativer");
      for (const a of alternativesOf(s).filter(x => x.on)) { const at = "alt-" + a.id; sub(a.id === "own" ? "Vårt eget alternativ: " + a.title : a.title, at); const written = a.id !== "own" && sidesOf(m, a.id, say, at);
        if (filled(a.own.gives)) mine(", for", a.own.gives, at); if (filled(a.own.costs)) mine(", mot", a.own.costs, at); if (!written && !filled(a.own.gives) && !filled(a.own.costs)) p(need("hva som taler for og mot"), at); }
      head("VÅR ANBEFALING", "valg"); if (picked) mine("", picked.title, "valg"); else p(need("hvilket alternativ dere anbefaler"), "valg"); if (filled(s.why)) mine(", begrunnelse", s.why, "valg"); else p(need("hvorfor dere velger dette"), "valg");
    }
    if (!keep) {
      head("MÅL", "goal"); open("goal", "goal"); head("STYRINGSPARAMETER", "measure"); open("measure", "measure");
      head("OPPDRAG", "task"); if (!note && picked) mine(", oppfølging", picked.title, "task"); open("task", "task");
    } else if (s.ideas.length) head("IDEER", "task");
    tellIdeas(m, s, say);
    if (!keep) { head("RAPPORTERING", "report"); open("report", "report"); }
    head("DETTE VET VI IKKE");
    p("Dataene sier ikke hva departementet eller etaten har gjort etter rapporten. Kontroller det før teksten sendes.");
    p("Sitatene er hentet fra innstillingen, der komiteen på Stortinget gjengir rapporten. Les rapporten for hele sammenhengen.");
    if (figures.length) p("Tallene viser hvem som bruker en tjeneste, eller hvem som har alderen for den. De sier ikke hvor god tjenesten er.");
    return list();
  }

  // --- the demands on kommuner: every law and regulation of the ministry where a program or AI found a possible duty, with what asks for a report and what gives the state supervision
  function demandsOf(name, d) {
    const per = rows => { const n = new Map(); for (const r of rows || []) n.set(r.document_id, [...(n.get(r.document_id) || []), r]); return n; };
    const reports = per(d.reporting), powers = per((d.powers || []).filter(r => r.over === "kommune")), more = new Map((d.more || []).map(r => [r.document_id, r.found]));
    const rows = d.documents.map(x => ({ id: x.id, kind: x.kind, name: docName(x.title, x.short_title), first: x.duty_candidates || 0, more: more.get(x.id) || 0, reports: reports.get(x.id) || [], powers: powers.get(x.id) || [], shared: x.ministries.filter(o => o !== name) })).filter(x => x.first || x.more || x.reports.length || x.powers.length)
      .sort((a, b) => b.first + b.more - a.first - a.more || a.name.localeCompare(b.name, "nb"));
    const laws = rows.filter(x => x.kind === "law").length, of = n => count(n, "lov", "lover");
    return { name, title: "Hvilke krav til kommunene kan bli færre eller enklere?", rows, all: d.documents.length, texts: d.texts || [], dated: d.dated, principle: d.principle || null, asked: d.asked || null, lacks: [d.more ? null : "flere mulige plikter, funnet med flere ordregler og av KI", d.reporting ? null : "krav om rapportering", d.powers ? null : "statlig tilsyn"].filter(Boolean),
      size: { label: LABEL.sum, text: "Lovdata oppgir " + name + " for " + of(d.documents.filter(x => x.kind === "law").length) + " og " + count(d.documents.filter(x => x.kind !== "law").length, "sentral forskrift", "sentrale forskrifter") + ". I " + of(laws) + " og " + count(rows.length - laws, "forskrift", "forskrifter") + " har et program eller KI funnet paragrafer som kan stille krav til kommuner eller fylkeskommuner. Ingen har validert treffene.",
        refs: [{ publisher: "Lovdata", title: "Gjeldende lover og sentrale forskrifter", url: "https://api.lovdata.no/", date: d.stands }] } };
  }
  const emptyDemands = () => ({ v: 1, laws: [], ways: [], to: "", ask: "", due: "", own: "" });
  const lawsIn = (m, s) => m.rows.filter(r => s.laws.includes(r.id));
  function missingDemands(m, s) {
    return [lawsIn(m, s).length ? null : "Dere har ikke valgt noen lover eller forskrifter.", s.ways.length || filled(s.own) ? null : "Dere har ikke valgt hva som skal vurderes.", filled(s.to) ? null : need("hvem oppdraget er til"), filled(s.ask) ? null : need("hva de skal gjøre"), filled(s.due) ? null : need("når de skal svare")].filter(Boolean);
  }
  const NOT_ALL = "Listen er ikke komplett. Et program og KI har funnet paragrafene, og de finner ikke alle. Lokale forskrifter og krav i rundskriv er ikke med.";
  function demandsText(m, s, today) {
    const w = workbench.writer(m), { blocks, head, sub, p, say, mine, made, list } = w, laws = lawsIn(m, s), ways = DEMAND_WAYS.filter(([id]) => s.ways.includes(id)), makers = [...new Set(m.texts.filter(t => s.ways.includes(t.id)).map(t => sectionReport.madeBy(sectionReport.makerOf(t))))], open = (key, what, at, more = "") => filled(s[key]) ? mine(more, s[key], at) : p(need(what), at);
    blocks.push({ kind: "kind", text: "OPPDRAG OM KRAV TIL KOMMUNENE (UTKAST)" }, { kind: "title", text: m.title, at: "saken" });
    made(today); open("to", "hvem oppdraget er til", "to", ", til");
    if (makers.length) p("Tekst merket «fra KI» er skrevet av " + makers.join("; ") + ". Ingen fagperson har validert den.");
    head("BAKGRUNN", "saken"); say(m.size, "saken"); if (m.principle) say(m.principle, "saken");
    head("REGLENE DETTE GJELDER", "lover");
    if (laws.length) blocks.push({ kind: "table", at: "lover", about: "reglene dette gjelder", head: ["Lov eller forskrift", "Paragrafer som kan gi en plikt (første liste)", "Flere, funnet med flere ordregler og av KI", "Paragrafer som kan kreve rapport, dokumentasjon eller register", "Paragrafer som kan gi staten tilsyn eller sanksjoner", "Adresse"],
      rows: laws.map(r => [r.name, number(r.first), m.lacks.some(x => x.startsWith("flere")) ? "ikke data" : number(r.more), m.lacks.includes("krav om rapportering") ? "ikke data" : number(r.reports.length), m.lacks.includes("statlig tilsyn") ? "ikke data" : number(r.powers.length), "https://lovdata.no/" + (r.kind === "law" ? "lov/" : "forskrift/") + r.id.split(":")[1]]) });
    else p("Dere har ikke valgt noen lover eller forskrifter ennå.", "lover");
    p("Tallene er mulige krav, ikke validert. " + NOT_ALL, "lover");
    head("DETTE SKAL VURDERES", "ways");
    if (!ways.length && !filled(s.own)) p("Dere har ikke valgt noe ennå.", "ways");
    for (const [id, title] of ways) { sub(title, "alt-" + id); if (!sidesOf(m, id, say, "alt-" + id)) p(need("hva som taler for og mot"), "alt-" + id); }
    if (filled(s.own)) { sub("Vårt eget forslag", "alt-own"); mine("", s.own, "alt-own"); }
    head("OPPDRAG", "ask"); open("ask", "hva de skal gjøre", "ask"); open("due", "når de skal svare", "due", ", frist"); if (m.asked) say(m.asked, "ask");
    head("DETTE VET VI IKKE");
    p("Teksten sier ikke at en lov eller et krav er unødvendig. Dataene viser hvor kravene kan stå, ikke hva de koster kommunene eller hva de gir innbyggerne.");
    return list();
  }
  return { WAYS, DEMAND_WAYS, DEMANDS, LETTER, NOTE, KINDS, NOT_ALL, keyOf, adviceOf, figureOf, ideasOn, findingOf, empty, alternativesOf, missingOf, textOf, demandsOf, emptyDemands, missingDemands, demandsText, ideaWords };
})();

const ministryKi = (kind, brief, about, ...body) => kiBlock(kind, { ...brief, mark: null }, { about }, ...body);   // the brief's own mark names the summary, and this box holds one part of it
const ministryAt = (name, matter) => "arbeidsbenk/departement/" + enc(name) + (matter ? "/" + enc(matter) : "");
const ministryDrafts = name => workbench.drafts("departement").filter(d => !name || d.matter.startsWith(name + ".")).map(d => { const cut = d.matter.lastIndexOf("."); return { ...d, to: ministryAt(d.matter.slice(0, cut), d.matter.slice(cut + 1)) }; });
const ministrySaved = saved => saved.length ? el("section", { class: "group" }, el("h2", { class: "small" }, "Utkast i denne nettleseren"), el("ul", { class: "list" }, saved.map(d => el("li", {}, link(d.to, d.name || d.matter), el("div", { class: "soft" }, "Sist endret " + day(d.saved)))))) : null;
async function ministryChoose(says) {
  const body = await api("/ministries"), rows = body.data.filter(r => r.own_page).sort((a, b) => a.ministry.localeCompare(b.ministry, "nb"));
  visit("Arbeidsbenk: departement");
  show(el("p", { class: "overline" }, "Arbeidsbenk · departementsleder"), el("h1", { class: "small" }, "Hvilket departement gjelder det?"), says ? el("p", { class: "note" }, says) : null,
    el("p", { class: "lead" }, "Velg departementet. Du kan lage et oppdrag til en etat om et funn fra Riksrevisjonen, eller be om en gjennomgang av krav til kommunene."), ministrySaved(ministryDrafts()),
    el("ul", { class: "list" }, rows.map(r => el("li", {}, link(ministryAt(r.ministry), r.ministry), r.short && r.short.audits ? el("div", { class: "soft" }, sectionReport.count(r.short.audits.read, "rapport", "rapporter") + " fra Riksrevisjonen") : null))));
  foot(body);
}
async function ministryMatters(name, says) {
  const body = await api("/ministries/" + enc(name)).catch(notThere);
  if (!body || !body.data.own_page) return ministryChoose("Vi fant ikke departementet i adressen.");
  const audits = body.data.audits, item = a => el("li", {}, link(ministryAt(name, ministryTask.keyOf(a)), a.title), el("div", { class: "soft" }, ministry.auditName(a)));
  visit("Arbeidsbenk: " + short(name, 20));
  show(el("p", {}, link("arbeidsbenk/departement", "Velg et annet departement"), " · ", link("departementer/" + enc(name), "Siden om departementet")), el("p", { class: "overline" }, "Arbeidsbenk · " + name), el("h1", { class: "small" }, "Hva vil du ta tak i?"), says ? el("p", { class: "note" }, says) : null, ministrySaved(ministryDrafts(name)),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Et funn fra Riksrevisjonen"), !audits ? el("p", { class: "note" }, "Vi har ikke data om rapportene fra Riksrevisjonen nå.") : audits.length ? [el("p", { class: "soft" }, "Velg en rapport, og få en tekst til tildelingsbrevet eller et notat til ledelsen. De nyeste står først."), el("ul", { class: "list" }, audits.map(item))] : el("p", {}, "Vi har ikke funnet noen rapport som gjelder dette departementet. Vi har sett på rapporter Stortinget har behandlet siden høsten 2023.")),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Krav til kommunene"), el("ul", { class: "list" }, el("li", {}, link(ministryAt(name, ministryTask.DEMANDS), "Hvilke krav til kommunene kan bli færre eller enklere?"), el("div", { class: "soft" }, "Velg blant lovene og forskriftene departementet har ansvar for, og lag et oppdrag.")))));
  foot(body);
}

// The rules the page itself quotes. A quote that is not in the text any more is left out, and never told from memory.
const MINISTRY_RULES = { letter: ["section:2003-12-12-1939:kapittel-2-kapittel-5", "Departementet skal sende tildelingsbrev til underliggende virksomheter så snart Stortinget har fattet sitt bevilgningsvedtak.", "Bestemmelser om økonomistyring i staten sier: "],
  principle: ["section:2018-06-22-83:kapittel-1-kapittel-2-paragraf-2", "Det kommunale og fylkeskommunale selvstyret bør ikke begrenses mer enn det som er nødvendig for å ivareta nasjonale mål.", "Kommuneloven § 2-2 sier: "],
  asked: ["section:2016-02-19-184:kapittel-3-kapittel-2", "Tiltak som får vesentlige virkninger for kommunene eller fylkeskommunene, skal forelegges Kommunal- og distriktsdepartementet.", "Utredningsinstruksen sier: "] };
async function ministryBench(name, matter) {
  if (!name) return ministryChoose();
  if (!matter) return ministryMatters(name);
  return matter === ministryTask.DEMANDS ? ministryDemands(name) : ministryCase(name, matter);
}
async function ministryCase(name, key) {
  const body = await api("/ministries/" + enc(name)).catch(notThere);
  if (!body) return ministryChoose("Vi fant ikke departementet i adressen.");
  const audit = (body.data.audits || []).find(a => ministryTask.keyOf(a) === key);
  if (!audit) return ministryMatters(name, "Vi fant ikke rapporten i adressen.");
  const dated = lawDated(body.build), [written, rule] = await Promise.all([api("/ministry-texts").catch(notThere), quotedRule(MINISTRY_RULES.letter, dated)]), brief = kiMarked(body.data.brief) ? body.data.brief : null, T = ministryTask;
  const m = { ...T.findingOf(name, audit, { lines: body.data.lines, brief, texts: written ? written.data.findings.filter(kiMarked) : [], dated, rule }), code: "", areas: [], duties: null, lawSource: {} };
  const choice = sectionChoice(T.alternativesOf, "Hvordan vil dere følge opp?", ""), only = {}, showFor = ui => { const keep = ui.s.choice === "keep"; only.task.hidden = keep; only.keep.hidden = !keep; only.agency.hidden = ui.s.kind !== T.LETTER; };
  const picked = (ui, why) => { const box = el("div", {}, choice.box(ui, why)); for (const does of ["change", "click"]) box.addEventListener(does, () => showFor(ui)); return box; };   // the choice decides which fields the text needs
  const parts = ui => {
    const { field, tick, ownPart, statement } = ui, facts = rows => el("ul", { class: "wb-facts" }, rows.filter(Boolean).map(f => statement(f))), own = (label, k, size = 2) => field(label, () => ui.s[k], v => { ui.s[k] = v; }, k, size);
    const ownWay = (label, k, size = 2) => field(label, () => ui.s.own[k], v => { ui.s.own[k] = v; }, "alt-own", size);
    const keepIt = (x, i, what) => el("li", {}, statement(x, "div"), tick("Ta med i teksten", () => !ui.s.skip.includes(x.id), on => { ui.s.skip = on ? ui.s.skip.filter(y => y !== x.id) : [...ui.s.skip, x.id]; }, x.id, "Ta med i teksten: " + what + " " + (i + 1)));
    const held = (list, k, words) => [tick(words, () => ui.s[k].includes(list.id), on => { ui.s[k] = on ? [...ui.s[k], list.id] : ui.s[k].filter(x => x !== list.id); }, (k === "take" ? "f-" : "i-") + list.id, words + ": " + list.title)];
    const idea = i => el("div", {}, ministryKi("proposal", brief, "til en idé", el("h4", {}, i.title), i.what ? el("p", {}, i.what) : null, el("p", {}, el("strong", {}, "Dette kan det gi: "), i.gives), el("p", {}, el("strong", {}, "Dette krever det: "), i.needs), kiGrounds(brief, i.facts)), held(i, "ideas", "Ta med ideen"));
    const kinds = el("div", { class: "wb-options" }, T.KINDS.map(([k, words]) => { const r = el("input", { type: "radio", name: "wb-kind", value: k }); r.addEventListener("change", () => { ui.s.kind = k; showFor(ui); ui.changed("saken"); }); ui.controls.push(() => { r.checked = ui.s.kind === k; }); return el("label", { class: "wb-tick" }, r, words); }));
    only.agency = el("div", {}, ownPart("mottaker", own("Hvilken etat er teksten til?", "agency", 0)));
    only.task = el("div", {}, el("h3", {}, "Oppdraget"), ownPart("oppdraget", own("Hva vil dere oppnå?", "goal"), own("Hvordan vil dere se om det blir bedre?", "measure"), own("Hva skal etaten gjøre?", "task", 3), own("Når og hvordan skal etaten melde tilbake?", "report")), el("p", { class: "soft" }, "Skriv et mål som kan måles likt fra år til år. KI har ikke skrevet dette for dere."));
    only.keep = el("p", { class: "note", hidden: "" }, "Dere fortsetter som i dag. Da er det ikke noe oppdrag å skrive.");
    return [
      [facts([m.report, ...m.grades, m.rule]), m.elsewhere ? el("p", { class: "soft" }, "Rapporten har også kritikk som ikke navngir dette departementet. Den er ikke med her.") : null, el("p", { class: "note" }, "Vi vet ikke hva departementet eller etaten har gjort etter rapporten. Kontroller det først."),
        el("fieldset", { class: "wb-choice" }, el("legend", {}, "Hva skal du lage?"), kinds), only.agency],
      [el("h3", {}, "Dette fant Riksrevisjonen"), el("p", { class: "soft" }, "Sitatene er hentet fra innstillingen, der komiteen på Stortinget gjengir rapporten."), m.found.length ? el("ul", { class: "wb-facts" }, m.found.map((x, i) => keepIt(x, i, "funn"))) : el("p", {}, "Innstillingen gjengir ingen konklusjoner vi har kunnet hente. Åpne rapporten."),
        m.advice.length ? el("details", {}, el("summary", {}, "Dette anbefaler Riksrevisjonen (" + number(m.advice.length) + ")"), el("ul", { class: "wb-facts" }, m.advice.map((x, i) => keepIt(x, i, "anbefaling")))) : null,
        m.patterns.length ? [el("h3", {}, "Hva KI ser på tvers av kildene"), m.patterns.map(x => ministryKi("analysis", brief, "til et mønster", el("h4", {}, x.title), el("p", {}, x.text), kiGrounds(brief, x.facts)))] : null,
        m.numbers.length ? el("details", {}, el("summary", {}, "Tall om hvem departementets tjenester er for (" + number(m.numbers.length) + ")"), el("p", { class: "soft" }, "Vi har valgt tallene for departementet, ikke for denne rapporten. Ta bare med dem som passer."), m.numbers.map(f => el("div", { class: "wb-layer" }, facts(f.facts), held(f, "take", "Ta med tallet")))) : null],
      [el("p", { class: "note" }, m.texts.length ? "Det KI har skrevet om hva som taler for og mot, er det samme for alle rapporter. Ideene under er skrevet for dette departementet." : "KI har ikke skrevet hva som taler for og mot. Det må dere vurdere selv."), el("p", {}, "Rekkefølgen er ikke en rangering."),
        T.WAYS.map(([k, title]) => el("article", { class: "wb-alt" }, el("h3", {}, title), sectionSides(m, title, sectionReport.textFor(m, k)))),
        el("article", { class: "wb-alt" }, el("h3", {}, "Vårt eget alternativ"), ownPart("eget alternativ", ownWay("Hva vil dere gjøre?", "title", 0), ownWay("Hva taler for?", "gives"), ownWay("Hva taler mot?", "costs")), el("p", { class: "soft" }, "Kommer med i notatet når du har skrevet hva dere vil gjøre. I teksten til tildelingsbrevet kommer det med når du velger det.")),
        el("h3", {}, "Ideer fra KI som bygger på denne rapporten"), m.ideas.length ? [el("p", {}, "Ingen er valgt på forhånd."), m.ideas.map(idea)] : el("p", {}, "KI har ikke skrevet ideer som bygger på denne rapporten. ", link("departementer/" + enc(name), "Se det KI har skrevet om departementet"), "."),
        picked(ui, own("Hvorfor?", "why")), el("p", { class: "soft" }, "Begrunnelsen kommer bare med i notatet."), only.keep, only.task]];
  };
  return workbench.bench({ key: "departement." + name + "." + key, m, areas: [], first: T.empty, parts, textOf: T.textOf, missingOf: T.missingOf, into: "saks- og arkivsystemet", pick: "", words: true, nameOf: () => name + ": " + audit.title,
    tidy: s => { if (!T.KINDS.some(([k]) => k === s.kind)) s.kind = T.LETTER; s.ideas = s.ideas.filter(x => m.ideas.some(i => i.id === x)); s.take = s.take.filter(x => m.numbers.some(f => f.id === x)); if (s.choice && !T.alternativesOf(s).some(a => a.id === s.choice && a.on)) s.choice = ""; },
    redraw: (ui, where) => { if (where === "alt-own") choice.draw(ui); showFor(ui); }, filled: ui => { choice.clear(); choice.draw(ui); showFor(ui); }, visited: "Oppdrag: " + short(audit.title, 24), bodies: [body, written].filter(Boolean),
    heads: () => [el("p", {}, link(ministryAt(name), "Velg en annen sak"), " · ", link("departementer/" + enc(name) + "/riksrevisjonen", "Rapportene på siden til departementet")), el("p", { class: "overline" }, "Arbeidsbenk · " + name), el("h1", { class: "small" }, "Hva skal etaten gjøre med funnet?"), el("p", { class: "lead" }, audit.title),
      el("p", { class: "wb-when" }, el("strong", {}, "Når: "), m.rule ? "Tildelingsbrevet sendes så snart Stortinget har vedtatt bevilgningen." : "Vi har ikke data om fristen nå.")] });
}

async function ministryDemands(name) {
  const body = await api("/ministries/" + enc(name)).catch(notThere);
  if (!body) return ministryChoose("Vi fant ikke departementet i adressen.");
  const T = ministryTask, dated = lawDated(body.build), as = body.build.law_data_as_of || {}, [written, principle, asked, reporting, powers, moreLaws, moreRules] = await Promise.all([api("/ministry-texts").catch(notThere), quotedRule(MINISTRY_RULES.principle, dated), name === "Kommunal- og distriktsdepartementet" ? null : quotedRule(MINISTRY_RULES.asked, dated),
    everyRow("/reporting-duties").catch(notThere), everyRow("/supervision-powers").catch(notThere), everyRow("/more-duties", { kind: "law" }).catch(notThere), everyRow("/more-duties", { kind: "forskrift" }).catch(notThere)]);
  const m = { ...T.demandsOf(name, { documents: body.data.documents, reporting: reporting && reporting.data, powers: powers && powers.data, more: moreLaws && moreRules ? [...moreLaws.data, ...moreRules.data] : null, texts: written ? written.data.demands.filter(kiMarked) : [], dated, principle, asked, stands: as.laws ? "Slik tekstene sto " + day(as.laws.slice(0, 10)) : "Vi vet ikke hvilken dag tekstene ble hentet" }), code: "", areas: [], duties: null, lawSource: {} }, FEW = 8;
  const parts = ui => {
    const { field, tick, ownPart, statement } = ui, own = (label, k, size = 2) => field(label, () => ui.s[k], v => { ui.s[k] = v; }, k, size), { count } = sectionReport;
    const flip = (k, id) => [() => ui.s[k].includes(id), on => { ui.s[k] = on ? [...ui.s[k], id] : ui.s[k].filter(x => x !== id); }];
    const listed = (rows, words) => rows.length ? el("details", {}, el("summary", {}, words + " (" + number(rows.length) + ")"), el("ul", { class: "list" }, rows.map(r => el("li", {}, link("section/" + enc(r.section_id), sectionLabel(r.section_number, r.section_title)), r.statements.map(x => el("div", { class: "soft" }, "«" + x.sentence + "»")))))) : null;
    const law = r => el("article", { class: "wb-alt" }, el("h3", {}, r.name), el("p", {}, count(r.first, "paragraf", "paragrafer") + " på den første listen over mulige plikter" + (r.more ? ", og " + number(r.more) + " til er funnet med flere ordregler og av KI" : "") + ". ", notReviewed(), " ", link("duties-doc/" + enc(r.id), "Se paragrafene")), r.shared.length ? el("p", { class: "soft" }, "Lovdata oppgir også " + r.shared.join(", ") + ".") : null,
      listed(r.reports, "Kan kreve rapport, dokumentasjon eller register"), listed(r.powers, "Kan gi staten tilsyn eller sanksjoner"), tick("Ta med i oppdraget", ...flip("laws", r.id), "lover", "Ta med i oppdraget: " + r.name));
    return [
      [el("ul", { class: "wb-facts" }, [m.size, m.principle].filter(Boolean).map(f => statement(f))), m.lacks.length ? el("p", { class: "note" }, "Vi har ikke data om dette nå: " + m.lacks.join(", ") + ".") : null, ownPart("mottaker", own("Hvem er oppdraget til?", "to", 0))],
      [el("p", {}, "Velg reglene du vil ha vurdert. Ingen er valgt på forhånd. De med flest mulige plikter står først. Det betyr ikke at de er mest krevende."), m.rows.length ? [m.rows.slice(0, FEW).map(law), m.rows.length > FEW ? el("details", { class: "more" }, el("summary", {}, "Vis " + number(m.rows.length - FEW) + " til"), m.rows.slice(FEW).map(law)) : null] : el("p", {}, "Programmet og KI har ikke funnet krav til kommunene i reglene til dette departementet. Det betyr ikke at det ikke finnes noen."), el("p", { class: "soft" }, T.NOT_ALL)],
      [el("p", { class: "note" }, m.texts.length ? "Det KI har skrevet, er det samme for alle lover. Det sier ikke at et krav er unødvendig." : "KI har ikke skrevet hva som taler for og mot. Det må dere vurdere selv."), el("p", {}, "Du kan velge flere. Rekkefølgen er ikke en rangering."),
        T.DEMAND_WAYS.map(([k, title]) => el("article", { class: "wb-alt" }, el("h3", {}, title), sectionSides(m, title, sectionReport.textFor(m, k)), tick("Ta med i oppdraget", ...flip("ways", k), "alt-" + k, "Ta med i oppdraget: " + title))),
        el("article", { class: "wb-alt" }, el("h3", {}, "Vårt eget forslag"), ownPart("eget forslag", field("Hva kan ellers bli enklere?", () => ui.s.own, v => { ui.s.own = v; }, "alt-own", 2))), el("h3", {}, "Oppdraget"), ownPart("oppdraget", own("Hva skal de gjøre?", "ask", 3), own("Når skal de svare?", "due", 0)), m.asked ? el("ul", { class: "wb-facts" }, statement(m.asked)) : null]];
  };
  return workbench.bench({ key: "departement." + name + "." + T.DEMANDS, m, areas: [], first: T.emptyDemands, parts, textOf: T.demandsText, missingOf: T.missingDemands, into: "saks- og arkivsystemet", pick: "", words: true, nameOf: () => name + ": krav til kommunene", tidy: s => { s.laws = s.laws.filter(x => m.rows.some(r => r.id === x)); s.ways = s.ways.filter(x => T.DEMAND_WAYS.some(([k]) => k === x)); },
    visited: "Krav til kommunene: " + short(name, 20), bodies: [body, written, reporting, powers, moreLaws].filter(Boolean),
    heads: () => [el("p", {}, link(ministryAt(name), "Velg en annen sak"), " · ", link("departementer/" + enc(name) + "/lover", "Lovene på siden til departementet")), el("p", { class: "overline" }, "Arbeidsbenk · " + name), el("h1", { class: "small" }, m.title), el("p", { class: "wb-when" }, el("strong", {}, "Når: "), "Dere velger tidspunktet. Vi har ikke data om en frist.")] });
}
