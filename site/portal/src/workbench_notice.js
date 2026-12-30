// ---- the workbench for one who advises businesses (issue #163): from one changed section to a notice the clients can read ------------
// #arbeidsbenk/naering lists the changed sections a reporting form rests on, #arbeidsbenk/naering/<section> is the workbench. When a change applies is read
// from Lovdata's note under the section and not from the head of the law: parts of one act often take effect on other days than the rest, or have no day
// yet. What the reader chooses decides which text it is: a notice to the clients, or a letter to the agency. The page never says what a client must do.
const clientNotice = (() => {
  const { LABEL } = workbench, { filled, joined, count } = sectionReport;
  const WAYS = [["warn", "Varsle kundene nå"], ["wait", "Vente med varselet"], ["ask", "Spørre etaten først"], ["simplify", "Foreslå at skjemaet blir enklere"]];
  const TO_AGENCY = { ask: "SPØRSMÅL TIL ETATEN (UTKAST)", simplify: "FORSLAG TIL ETATEN (UTKAST)" };
  const LONG = 260, FEW = 4;   // so many signs of the register's own words are quoted, and so many names are listed
  const SAME_FOR_ALL = "Det KI har skrevet om handlemåtene og spørsmålene, er det samme for alle endringer.";
  const fact = (text, refs) => ({ label: LABEL.fact, text, refs });
  const capital = t => t.charAt(0).toUpperCase() + t.slice(1), once = (rows, key) => rows.filter((r, i) => rows.findIndex(x => key(x) === key(r)) === i);

  const { standingOf } = backgroundReport;   // what the note under a section says of when one act's change applies
  // Which of the three the reader must know apart: a day to come, no day set, or a change that applies already. `ahead` first, since that is where a notice is of most use.
  const groupOf = (st, today) => st.open ? "open" : st.days.some(x => x > today) ? "ahead" : "now";
  function whenOf(st, lawDay, refs) {
    const quoted = st.words.length ? " Lovdata skriver: " + joined(st.words.map(w => "«" + w + "»")) + "." : "";
    return fact((st.date ? "Endringen gjelder fra " + day(st.date) + "." : st.several ? "Deler av endringen har ulik dato" + (st.open ? ", og for noe av den er datoen ikke satt." : ".") : st.open ? "Datoen er ikke satt." : "Lovdata oppgir ingen egen dato for denne paragrafen." + (lawDay ? " Lovens siste endring gjelder fra " + day(lawDay) + "." : "")) + quoted, refs);
  }

  // The changes of one section, newest first, each with what the note says of the day. `head` is the act and the day the head of the law gives. `coming` is the
  // parts of the list of coming changes that stand under the section: they add the acts the rows lack, a day the note does not give, and the act's own words.
  function changesFor(rows, here, head, today, coming = [], kind = "law") {
    return backgroundReport.changesOf(rows, here, today, coming, kind).map(c => ({ ...c, lawDay: head && head.act_id === c.id ? head.in_force : null, group: groupOf(c.st, today) }));
  }

  // Whom a form is for and how often it is sent, in the register's own words and lists. A long text of the register is not cut into something it does not say: it is left where it stands.
  function formOf(f, register) {
    const of = [{ publisher: register.publisher, title: "Oppgaveregisteret: " + f.title + (f.number ? " (" + f.number + ")" : ""), url: f.register_page || register.url, date: register.date }];
    const names = rows => rows.length > FEW ? joined([...rows.slice(0, FEW), number(rows.length - FEW) + " til"]) : joined(rows), note = (f.audience_note || "").replace(/\s+/g, " ").trim(), who = [];
    if (note && note.length <= LONG) who.push("Registeret skriver at skjemaet gjelder: «" + note + "»");
    else if (note) who.push("Registeret har en lengre beskrivelse av hvem skjemaet gjelder. Den står i kilden.");
    if (f.organisation_forms.length) who.push("Oppgitte organisasjonsformer: " + names(f.organisation_forms) + ".");
    if (f.only_with_employees) who.push("Det gjelder bare dem som har ansatte.");
    if (f.industries.length) who.push("Oppgitte næringer: " + names(f.industries.map(i => i.title || i.code)) + ".");
    const often = f.occasions.map(o => [o.kind || "Innsending", o.times_per_year ? timesWords(o.times_per_year) : "", o.deadlines.length ? "frist " + joined(o.deadlines.map(dayMonth)) : "", o.event && !o.event.startsWith("(") ? lowerFirst(o.event) : ""].filter(Boolean).join(", ")), each = f.minutes_electronic || f.minutes_paper;
    return { id: f.id, title: f.title, owner: f.owner_name, form: f, comes: fact("Skjemaet kommer fra " + f.owner_name + ".", of), who: who.length ? fact(who.join(" "), of) : null, often: often.length ? fact("Når det sendes inn: " + once(often, x => x).join("; ") + ".", of) : null,
      time: each ? fact("Etaten anslår i registeret at én innsending tar " + minutesWords(each) + (f.submissions_per_year ? ", og at det er " + count(f.submissions_per_year, "innsending", "innsendinger") + " i året." : "."), of) : null,
      page: f.web_address && !siteOnly(f.web_address) && !linkNote(f.web_address) ? fact("Skjemaet har en side hos etaten.", [{ publisher: f.owner_name, title: f.title, url: f.web_address, date: "Adressen er den registeret oppgir" }]) : null };
  }

  // `d`: the rows on what has changed the section (null when they are not in the build), the forms that rest on it, the day the head of the law gives and for which act, whether it is a law, and today.
  function matterOf(base, d) {
    const coming = d.coming || [], only = !d.changes && coming.some(p => p.act_id), all = d.changes || only ? changesFor(d.changes || [], base.here, d.head, d.today, coming, d.isLaw ? "law" : "forskrift") : [];
    // The newest change, and every older one that has not taken effect yet.
    const told = all.filter((c, i) => !i || c.group !== "now"), register = (base.layers.find(l => l.id === "skjemaer").short[0] || { refs: [{ publisher: "Brønnøysundregistrene", url: "https://data.brreg.no/oppgaveregisteret/oppslag/", date: "Vi vet ikke hvilken dag registeret ble lest" }] }).refs[0];
    const say = told.map(c => { const r = c.row, title = (r.origin && (r.origin.short_title || r.origin.title)) || r.act_short_title || r.act_title, at = announcedAt(c.href); return { ...c, when: whenOf(c.st, c.lawDay, [base.here]), short: fact("Paragrafen " + (c.group === "now" ? "er endret" : c.group === "ahead" ? "blir endret" : "skal endres") + " ved " + c.words + (title ? ", «" + title + "»" : "") + ".", [at ? { publisher: "Lovdata", title: "Norsk Lovtidend, " + c.words, url: at, date: "Datert " + day(r.act_date) } : base.here, base.here].filter((x, i, rows) => rows.indexOf(x) === i)) }; });
    const texts = d.texts || { ways: [], questions: [] };
    return { ...base, title: "Endring i " + lowerFirst(base.name), told: say, changes: all, known: !!d.changes || only, partial: only ? "For paragrafer i forskrifter har vi bare endringer som ikke gjelder ennå." : "", lacking: d.isLaw ? "Vi har ikke data om endringene nå." : "Endringer av paragrafer i forskrifter er ikke med her.", limits: d.limits, forms: d.forms ? d.forms.map(f => formOf(f, register)) : null, texts: texts.ways, questions: texts.questions };
  }
  // Whether the act's own words are there for every change the notice tells; the page and the text say what the data lacks only where they are not.
  const worded = m => m.told.length > 0 && m.told.every(c => c.wording.length);
  const unsaid = m => worded(m) ? "Ordene er fra endringen selv. Les hele kunngjøringen før du varsler." : m.told.some(c => c.wording.length) ? "For noen av endringene sier ikke dataene hva endringen går ut på. Les lovteksten og kunngjøringen før du varsler."
    : "Dataene sier ikke hva endringen går ut på. Les lovteksten og kunngjøringen før du varsler.";
  // When the changes the notice tells apply, all of them and the soonest day first: the newest act may have no day while an older one has (QA on #1254). One change keeps the plain words.
  const oneWhen = st => st.date ? "Endringen gjelder fra " + day(st.date) + "." : st.several ? "Deler av endringen har ulik dato." : st.open ? "Datoen er ikke satt." : "Lovdata oppgir ingen egen dato for denne paragrafen.";
  function whenLine(told) {
    if (told.length < 2) return told.length ? oneWhen(told[0].st) : "";
    return [...told].sort((a, b) => (a.st.date || "9999").localeCompare(b.st.date || "9999")).map(c => c.st.date ? "Endringen ved " + c.words + " gjelder fra " + day(c.st.date) + "."
      : c.st.several ? "Deler av endringen ved " + c.words + " har ulik dato." : c.st.open ? "For endringen ved " + c.words + " er datoen ikke satt." : "For endringen ved " + c.words + " oppgir Lovdata ingen egen dato.").join(" ");
  }
  const NONE = "Vi har ingen endringer av paragrafen i dataene. Det betyr ikke at den aldri er endret.";
  const NO_FORMS = { null: "Vi har ikke data om skjemaene nå.", none: "Ingen skjemaer i Oppgaveregisteret oppgir paragrafen som hjemmel." };
  const empty = () => ({ v: 1, what: "", todo: "", due: "", skip: [], ask: [], asks: "", simpler: "", own: { title: "" }, choice: "", why: "" });
  const alternativesOf = s => [...WAYS.map(([id, title]) => ({ id, title, on: true })), { id: "own", title: s.own.title.trim(), on: !!s.own.title.trim() }];
  const askedOf = (m, s) => m.questions.filter(q => s.ask.includes(q.id)), formsIn = (m, s) => (m.forms || []).filter(f => !s.skip.includes(f.id));
  function missingOf(m, s) {
    const need = what => "Må fylles ut av dere: " + what + ".", agency = TO_AGENCY[s.choice];
    return [s.choice ? null : "Dere har ikke valgt hva dere vil gjøre. Teksten er et kundevarsel til dere velger noe annet.", s.choice === "wait" ? "Dere har valgt å vente. Send ikke varselet ennå." : null, agency || filled(s.what) ? null : need(worded(m) ? "hva endringen betyr for kunden" : "hva endringen går ut på"), agency || filled(s.todo) ? null : need("hva kunden bør gjøre"),
      s.choice === "ask" && !askedOf(m, s).length && !filled(s.asks) ? need("hva dere vil spørre om") : null, s.choice === "simplify" && !filled(s.simpler) ? need("hva som kan bli enklere") : null].filter(Boolean);
  }

  function textOf(m, s, today) {
    const w = workbench.writer(m), { blocks, head, sub, p, say, mine, made, list } = w, agency = TO_AGENCY[s.choice], forms = formsIn(m, s), open = (what, at) => p("Må fylles ut av dere: " + what + ".", at), asked = s.choice === "ask" ? askedOf(m, s) : [], makers = [...new Set(asked.map(q => sectionReport.madeBy(sectionReport.makerOf(q))))];
    blocks.push({ kind: "kind", text: agency || "KUNDEVARSEL (UTKAST)" }, { kind: "title", text: (s.choice === "ask" ? "Spørsmål om endring i " : s.choice === "simplify" ? "Forslag om enklere rapportering etter " : "Endring i ") + lowerFirst(m.name), at: "saken" });
    made(today);
    if (agency) p("Til: " + (forms.length ? joined(once(forms, f => f.owner).map(f => f.owner)) : "etaten som har ansvar for reglene") + ".", "skjemaer");
    if (makers.length) p("Tekst merket «fra KI» er skrevet av " + makers.join("; ") + ". Ingen fagperson har validert den.");
    head("HVA ER ENDRET?", "saken");
    for (const f of m.facts) say(f, "saken");
    if (!m.known) p(m.lacking, "saken"); else if (!m.told.length) p(NONE, "saken");
    for (const c of m.told) { say(c.short, "saken"); say(c.when, "saken"); for (const x of c.wording) say(x, "saken"); }
    if (m.partial) p(m.partial, "saken");
    if (filled(s.what)) mine(", hva endringen går ut på", s.what, "what"); else if (!agency) open(worded(m) ? "hva endringen betyr for kunden, kort og med egne ord" : "hva endringen går ut på. Det sier ikke dataene", "what");
    head(agency ? "HVILKE SKJEMAER GJELDER DET?" : "HVEM KAN DET GJELDE?", "skjemaer");
    if (!m.forms || !m.forms.length) p(NO_FORMS[m.forms ? "none" : "null"], "skjemaer");
    else if (!forms.length) p("Dere har tatt ut alle skjemaene.", "skjemaer");
    else p((forms.length === 1 ? "Dette skjemaet oppgir" : "Disse skjemaene oppgir") + " paragrafen som hjemmel. Det betyr ikke at " + (forms.length === 1 ? "skjemaet" : "skjemaene") + " blir endret.", "skjemaer");
    for (const f of forms) { const at = "f-" + f.id; sub(f.title, at); for (const x of [f.comes, f.who, f.often, s.choice === "simplify" ? f.time : null, agency ? null : f.page]) if (x) say(x, at); }
    if (m.forms && forms.length && forms.length < m.forms.length) p("Dere har tatt ut " + count(m.forms.length - forms.length, "skjema", "skjemaer") + " som også oppgir paragrafen.", "skjemaer");
    if (s.choice === "ask") {
      head("DETTE LURER VI PÅ", "ask");
      for (const q of asked) say({ label: LABEL.proposal, more: ", spørsmål", text: q.text, refs: sectionReport.claimRefs(q, m) }, "q-" + q.id);
      if (filled(s.asks)) mine(", spørsmål", s.asks, "ask"); else if (!asked.length) open("hva dere vil spørre om", "ask");
    } else if (s.choice === "simplify") { head("DETTE KAN BLI ENKLERE", "simpler"); if (filled(s.simpler)) mine(", forslag", s.simpler, "simpler"); else open("hva som kan bli enklere", "simpler"); }
    else {
      head("HVA BØR DU GJØRE?", "todo");
      if (filled(s.todo)) mine("", s.todo, "todo"); else open("hva kunden bør gjøre", "todo");
      if (filled(s.due)) mine(", når", s.due, "due");
    }
    head("DETTE VET VI IKKE");
    p(agency ? "Lovdataene sier ikke hva " + (worded(m) ? "endringen betyr for skjemaene." : "endringen går ut på, eller om den betyr noe for skjemaene.") : "Lovdataene sier ikke om endringen betyr noe for skjemaene, eller for akkurat din virksomhet. Dette varselet sier ikke hva du har plikt til. Les loven, eller spør etaten.");
    p("Opplysninger kan mangle eller være endret. Åpne kildene for å kontrollere dem.");
    return list();
  }
  return { WAYS, TO_AGENCY, SAME_FOR_ALL, NONE, NO_FORMS, standingOf, worded, unsaid, whenLine, groupOf, whenOf, changesFor, formOf, matterOf, empty, alternativesOf, formsIn, missingOf, textOf };
})();

// The changed sections that forms rest on, by when the change applies as the note under each section says it. What is still to come is read from the list of
// coming changes, laws and regulations, whichever act it is (issue #1000); what applies already from /changed-sections, which holds only the act in the head of a law.
// A section stands once, under the change nearest ahead.
const noticeList = (() => {
  const hrefOf = id => String(id).replace(/^law:/, "lov/").replace(/^forskrift:/, "forskrift/");
  const groupOf = (date, today) => !date ? "open" : date > today ? "ahead" : "now";
  // One item for each section of the list of coming changes that a form rests on, the soonest change first. `links` is the rows of /form-links.
  function comingItems(entries, links, today) {
    const items = new Map();
    for (const e of entries) for (const p of e.parts) {
      const forms = p.section_id ? [...new Map(links.filter(l => l.to_id === p.section_id).map(l => [l.form_id, l])).values()] : [];
      if (!forms.length || items.has(p.section_id)) continue;   // the list is soonest first, those without a day last
      const r = { section_id: p.section_id, title: e.title, short_title: e.short_title, number: p.number, section_title: p.section_title, forms: forms.length };
      const st = { words: [], days: e.date ? [e.date] : [], date: e.date, open: !e.date, several: false };
      items.set(p.section_id, { r, st, forms, words: e.act_id ? changeWords(e.kind, hrefOf(e.act_id)) : null, effect: p.timing === "effect", lawDay: null, group: groupOf(e.date, today), on: e.date || "", kind: e.kind });
    }
    return [...items.values()];
  }
  // The two lists together, one item for each section: the nearest change ahead, then one without a day, then one that applies; at a tie the list of coming changes.
  const RANK = { ahead: 0, open: 1, now: 2 };
  function together(coming, changed) {
    const best = new Map();
    for (const x of [...coming, ...changed]) { const was = best.get(x.r.section_id); if (!was || RANK[x.group] < RANK[was.group]) best.set(x.r.section_id, x); }
    return [...best.values()];
  }
  return { comingItems, together, groupOf };
})();

async function noticeHome(says) {
  const movedOn = pageWatch();
  const at = "arbeidsbenk/naering/", today = new Date().toLocaleDateString("sv-SE"), saved = workbench.drafts("naering"), [body, links, coming] = await Promise.all([everyRow("/changed-sections", { on: "forms", kind: "law" }).catch(notThere), everyRow("/form-links").catch(notThere), everyRow("/coming-changes").catch(notThere)]);
  const rows = body ? body.data : [], notes = await Promise.all(rows.map(r => api("/sections/" + enc(r.section_id) + "/changes").then(b => b.data, notThere)));
  if (movedOn()) return;
  const changed = rows.map((r, i) => { const c = notes[i] && clientNotice.changesFor(notes[i], {}, r, today)[0], st = c ? c.st : clientNotice.standingOf("", r.act_href), forms = links ? [...new Map(links.data.filter(l => l.to_id === r.section_id).map(l => [l.form_id, l])).values()] : []; return { r, st, forms, words: c ? c.words : actWords(r.act_href), lawDay: c ? c.lawDay : r.in_force, group: c ? c.group : "now", on: st.date || (c ? c.lawDay || c.date : r.in_force) || "" }; });
  const items = coming && links ? noticeList.together(noticeList.comingItems(coming.data, links.data, today), changed) : changed;
  const item = ({ r, st, forms, words, lawDay, effect }) => el("li", {}, st.date ? el("span", { class: "tag" }, day(st.date)) : null, link(at + enc(r.section_id), docName(r.title, r.short_title) + " " + sectionLabel(r.number, r.section_title)),
    el("div", { class: "soft" }, (words ? "Endring ved " + words + "." : "Datoen står i dokumentets eget hode.") + (effect ? " Lovdata skriver at endringen har virkning fra denne datoen." : "") + (st.several ? " Deler av endringen har ulik dato." : st.date || st.open ? "" : " Lovdata oppgir ingen egen dato for paragrafen." + (lawDay ? " Lovens siste endring gjelder fra " + day(lawDay) + "." : ""))),
    forms.length ? el("div", {}, (forms.length === 1 ? "Skjema: " : number(forms.length) + " skjemaer: ") + forms.slice(0, 2).map(l => "«" + l.form_title + "» (" + l.owner_name + ")").join(", ") + (forms.length > 2 ? " og " + number(forms.length - 2) + " til" : "")) : el("div", {}, sectionReport.count(r.forms, "skjema", "skjemaer")));
  const group = (key, title, lead, order) => { const own = items.filter(i => i.group === key).sort(order); return own.length ? el("section", { class: "group" }, el("h2", { class: "small" }, title + " (" + number(own.length) + ")"), lead ? el("p", { class: "soft" }, lead) : null, el("ul", { class: "list" }, own.map(item))) : null; };
  const soonest = (a, b) => a.on.localeCompare(b.on), newest = (a, b) => b.on.localeCompare(a.on);
  const rule = coming && links ? "Det som kommer, er fra listen over kommende endringer i lover og forskrifter. Under «Gjelder alt» står bare paragrafer i lover der Lovdatas note nevner lovens siste endring. "
    : "Listen har bare paragrafer der Lovdatas note nevner lovens siste endring. Forskrifter er ikke med her. ";
  visit("Arbeidsbenk: næringsliv");
  show(el("p", { class: "overline" }, "Arbeidsbenk · Næringsrådgivning"), el("h1", { class: "small" }, "Hvilken endring vil du varsle kundene om?"), says ? el("p", { class: "note" }, says) : null,
    el("p", { class: "lead" }, "Her er endrede paragrafer som et rapporteringsskjema bygger på. Velg én, og få et kort varsel du kan lime inn i en e-post eller i kundesystemet."), draftList(saved, at),
    items.length ? [group("ahead", "Gjelder fra en dato som kommer", "", soonest), group("open", "Datoen er ikke satt", "Endringen er vedtatt.", newest), group("now", "Gjelder alt", "", newest),
      el("p", { class: "soft" }, rule, link("changed-sections/forms/forskrift", "Se de endrede paragrafene i forskrifter"), ". At et skjema bygger på paragrafen, betyr ikke at skjemaet blir endret.")] : el("p", { class: "note" }, body ? "Ingen endrede paragrafer i dataene har et skjema knyttet til seg." : "Vi har ikke data om endrede paragrafer nå."),
    el("section", { class: "group" }, el("h2", { class: "small" }, "En annen paragraf"), sectionFinder("Hvilken paragraf gjelder det?", at)));
  foot(body, links, coming);
}

async function noticeBench(id) {
  const movedOn = pageWatch();
  if (!id) return noticeHome();
  const path = "/sections/" + enc(id), body = await api(path).catch(notThere);
  if (movedOn()) return;
  if (!body) return noticeHome("Vi fant ikke paragrafen i adressen. Den kan ha fått et nytt nummer, eller adressen er feil.");
  const d = body.data.document, [links, forms, history, changed, written, coming] = await Promise.all([formsOn(path + "/forms"), everyRow("/forms").catch(notThere), api(path + "/changes").catch(notThere), everyRow("/changed-sections", { on: "forms", kind: "law" }).catch(notThere), api("/notice-texts").catch(notThere),
    api("/documents/" + enc(body.data.document.id) + "/coming-changes").catch(notThere)]);
  if (movedOn()) return;
  const at = links && links.provenance.find(p => String(p.source).includes("oppgaveregisteret")), from = history && history.page ? history.page.every_act_marked_from : undefined, named = links ? new Set(links.data.map(l => l.form_id)) : null, texts = written ? written.data : null;
  const base = sectionReport.matterOf({ section: body.data, asOf: body.build.law_data_as_of, registerAsOf: at && at.as_of, forms: links ? links.data : null });
  const m = { ...clientNotice.matterOf(base, { changes: history && d.kind === "law" ? history.data : null, isLaw: d.kind === "law", coming: coming ? backgroundReport.comingOn(coming.data, id) : [], today: new Date().toLocaleDateString("sv-SE"), head: changed ? changed.data.find(r => r.section_id === id) : null, limits: d.kind !== "law" ? "" : from === undefined ? notComplete : checkedAgainstActs(from),   // the check against the acts is of laws only
    forms: named && forms ? forms.data.filter(f => named.has(f.id)).sort((a, b) => a.title.localeCompare(b.title, "nb")) : null, texts: texts ? { ways: texts.ways.filter(kiMarked), questions: texts.questions.filter(kiMarked) } : null }), code: "", areas: [], figures: null, duties: null, lawSource: {} };
  const N = clientNotice, choice = sectionChoice(N.alternativesOf, "Hva vil dere gjøre?", ""), only = {};
  const showFor = ui => { for (const [way, box] of Object.entries(only)) box.hidden = way === "client" ? !!N.TO_AGENCY[ui.s.choice] : ui.s.choice !== way; };
  const picked = (ui, why) => { const box = el("div", {}, choice.box(ui, why)); for (const does of ["change", "click"]) box.addEventListener(does, () => showFor(ui)); return box; };   // the choice decides which fields the text needs
  const parts = ui => {
    const { field, tick, ownPart, statement } = ui, facts = rows => el("ul", { class: "wb-facts" }, rows.filter(Boolean).map(f => statement(f))), own = (label, key, where, size = 2) => field(label, () => ui.s[key], v => { ui.s[key] = v; }, where, size);
    const form = f => el("article", { class: "wb-alt" }, el("h4", {}, f.title), facts([f.comes, f.who, f.often, f.time]), formPage(f.form), tick("Ta med i teksten", () => !ui.s.skip.includes(f.id), on => { ui.s.skip = on ? ui.s.skip.filter(x => x !== f.id) : [...ui.s.skip, f.id]; }, "f-" + f.id, "Ta med i teksten: " + f.title));
    const question = q => el("div", {}, kiBlock("proposal", q, { about: "til et spørsmål", short: q.text }, el("p", {}, q.text, workbench.sourcesOf(sectionReport.claimRefs(q, m)))), tick("Ta med spørsmålet", () => ui.s.ask.includes(q.id), on => { ui.s.ask = on ? [...ui.s.ask, q.id] : ui.s.ask.filter(x => x !== q.id); }, "q-" + q.id, "Ta med spørsmålet: " + q.text));
    only.client = el("div", {}, el("h3", {}, "Til kunden"), ownPart("varselet", own("Hva går endringen ut på?", "what", "what"), own("Hva bør kunden gjøre?", "todo", "todo"), own("Når bør det være gjort?", "due", "due", 0)), el("p", { class: "soft" }, "Skriv kort. Teksten sier ikke hva kunden har plikt til, og det bør den bare gjøre hvis du viser hvor det står."));
    only.ask = el("div", {}, el("h3", {}, "Til etaten"), m.questions.length ? [el("p", {}, "Ingen spørsmål er valgt på forhånd."), m.questions.map(question)] : el("p", {}, "KI har ikke skrevet spørsmål."), ownPart("spørsmål", own("Hva vil dere spørre om selv?", "asks", "ask")));
    only.simplify = el("div", {}, el("h3", {}, "Til etaten"), ownPart("forslag", own("Hva kan bli enklere, og hvorfor?", "simpler", "simpler", 3)));
    const older = m.changes.filter(c => !m.told.some(t => t.id === c.id));
    return [
      [facts([...m.facts, ...m.told.flatMap(c => [c.short, c.when])]), m.known ? m.told.length ? null : el("p", {}, N.NONE) : el("p", {}, m.lacking), el("p", {}, m.forms && m.forms.length ? sectionReport.count(m.forms.length, "skjema oppgir", "skjemaer oppgir") + " paragrafen som hjemmel." : N.NO_FORMS[m.forms ? "none" : "null"])],
      [el("h3", {}, "Hva er endret?"), el("p", {}, N.unsaid(m)), m.told.length ? el("ol", { class: "wb-facts" }, m.told.map(c => c.wording.length ? el("li", {}, statement(c.statement, "div"), el("ul", { class: "wb-facts" }, c.wording.map(x => statement(x)))) : statement(c.statement))) : null, m.partial ? el("p", { class: "soft" }, m.partial) : null, m.text ? el("details", {}, el("summary", {}, "Les paragrafen"), el("p", { style: "white-space:pre-line" }, m.text)) : null,
        older.length ? el("details", { class: "more" }, el("summary", {}, "Vis " + sectionReport.count(older.length, "eldre endring", "eldre endringer")), el("ol", { class: "wb-facts" }, older.map(c => statement(c.statement))), el("p", { class: "soft" }, m.limits)) : null,
        el("h3", {}, "Hvem kan det gjelde?"), m.forms && m.forms.length ? [el("p", {}, "Dette oppgir Oppgaveregisteret. Hvilke av kundene dine det passer på, må du vurdere selv. Skriv ikke inn kundenavn her."), m.forms.map(form)] : el("p", {}, N.NO_FORMS[m.forms ? "none" : "null"])],
      [el("p", { class: "note" }, m.texts.length ? N.SAME_FOR_ALL : "KI har ikke skrevet hva som taler for og mot. Det må dere vurdere selv."), el("p", {}, "Rekkefølgen er ikke en rangering. Valget ditt avgjør om teksten blir et varsel til kundene eller et brev til etaten."),
        N.WAYS.map(([key, title]) => el("article", { class: "wb-alt" }, el("h3", {}, title), key === "wait" || key === "warn" ? m.told.length ? facts([m.told[0].when]) : null : null, sectionSides(m, title, sectionReport.textFor(m, key)))),
        el("article", { class: "wb-alt" }, el("h3", {}, "Vårt eget alternativ"), ownPart("eget alternativ", field("Hva vil dere gjøre?", () => ui.s.own.title, v => { ui.s.own.title = v; }, "alt-own"))),
        picked(ui, [own("Hvorfor?", "why", "valg"), el("p", { class: "soft" }, "Valget og begrunnelsen er til dere selv. De blir ikke med i teksten.")]), only.client, only.ask, only.simplify]];
  };
  const first = m.told[0];
  return workbench.bench({ key: "naering." + id, m, areas: [], first: N.empty, parts, textOf: N.textOf, missingOf: N.missingOf, into: "e-posten eller kundesystemet", pick: "", words: true, nameOf: () => m.title,
    tidy: s => { s.skip = s.skip.filter(x => (m.forms || []).some(f => f.id === x)); if (s.choice && !N.alternativesOf(s).some(a => a.id === s.choice && a.on)) s.choice = ""; },
    redraw: (ui, where) => { if (where === "alt-own") choice.draw(ui); if (["alt-own", "valg"].includes(where)) showFor(ui); }, filled: ui => { choice.clear(); choice.draw(ui); showFor(ui); }, visited: "Kundevarsel: " + short(m.name, 24), bodies: [body, links, forms, history, changed, written, coming].filter(Boolean),
    heads: () => [el("p", {}, link("arbeidsbenk/naering", "Velg en annen endring"), " · ", link("section/" + enc(id), "Paragrafen i Forvaltningstvilling Norge")), el("p", { class: "overline" }, "Arbeidsbenk · Næringsrådgivning"), el("h1", { class: "small" }, "Hvem skal dere varsle, om hva, og når?"), el("p", { class: "lead" }, m.name + (m.own ? ": " + m.own : "")),
      first ? el("p", { class: "wb-when" }, el("strong", {}, "Når: "), N.whenLine(m.told)) : null] });
}
