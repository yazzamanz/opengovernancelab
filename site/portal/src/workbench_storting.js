// ---- the workbench for an adviser at Stortinget (issue #163): from one section to a background note with questions to the minister ------------
// #arbeidsbenk/stortinget finds the section, #arbeidsbenk/stortinget/<section> is the workbench. It builds on what sectionReport gathers. Length is the main
// limit: the note has the newest changes and the counts, and everything more is ticked in by the reader. A question to the minister stands beside the thing
// the data does not say of this section, and comes only where there is such a thing. The page never says which party should do what.
const backgroundReport = (() => {
  const { LABEL } = workbench, { filled, joined, count, makerOf } = sectionReport;
  const WAYS = [["ask", "Spørre statsråden"], ["assess", "Be om en utredning"], ["propose", "Foreslå en endring"], ["keep", "Beholde regelen som i dag"]];
  const NEWEST = 3;   // so many changes stand in the note before the reader asks for all of them
  const LAYERS = ["voteringer", "forskrifter", "henvisninger", "skjemaer", "tjenester", "kostnad", "krav", "veiledning", "plikter", "eos", "lovforslag", "forarbeider", "dommer"];
  const SAME_FOR_ALL = "Det KI har skrevet om handlemåtene og spørsmålene, er det samme for alle paragrafer.";
  const fact = (text, refs) => ({ label: LABEL.fact, text, refs });
  const capital = t => t.charAt(0).toUpperCase() + t.slice(1);

  // What the note under a section says of when one act's change applies: the words in the brackets behind the act, and the day where there is one and only one.
  const MONTHS = ["jan", "feb", "mar", "apr", "mai", "jun", "jul", "aug", "sep", "okt", "nov", "des"], CUT = 400;   // so many signs of an act's words stand in the copied note
  function standingOf(note, href) {
    const [y, m, d, n] = String(href).split("/").pop().split("-"), month = MONTHS[Number(m) - 1];
    const act = new RegExp("(?<!\\d)" + Number(d) + "\\.? " + month + "\\p{L}*\\.? " + y + " nr\\.? " + n + "(?!\\d)(?:\\s*\\(([^()]*)\\))?", "gu");
    const words = [...String(note || "").matchAll(act)].map(x => x[1]).filter(Boolean).map(w => w.trim());
    const days = [...new Set(words.flatMap(w => [...w.matchAll(new RegExp("(?:i kraft|ikr\\.?)\\s+(\\d{1,2})\\.? (" + MONTHS.join("|") + ")\\p{L}*\\.? (\\d{4})", "gu"))].map(x => x[3] + "-" + String(MONTHS.indexOf(x[2]) + 1).padStart(2, "0") + "-" + x[1].padStart(2, "0"))))];
    const open = words.some(w => /Kongen (bestemmer|fastset)/.test(w));
    return { words, days, date: days.length === 1 && !open ? days[0] : null, open, several: days.length + (open ? 1 : 0) > 1 };
  }
  // Whether the change applies yet, in words, by the reader's own date (issue #1000). Nothing is said where the note gives no day.
  function whenWords(st, today) {
    if (st.date) return st.date > today ? " Den gjelder fra " + day(st.date) + ", og gjelder ikke ennå." : " Den gjelder fra " + day(st.date) + ".";
    if (st.several) return " Deler av den har ulik dato" + (st.days.length ? ": " + st.days.map(day).join(", ") : "") + (st.open ? ", og for noe av den er datoen ikke satt." : ".") + (st.open || st.days.some(x => x > today) ? " Noe av den gjelder ikke ennå." : "");
    return st.open ? " Datoen er ikke satt, så den gjelder ikke ennå." : "";
  }
  // The amending act's own words for the section, as the list of coming changes holds them (issue #568). `cut` shortens each for the copied note, and says so.
  function wordingOf(parts, words, refs, cut) {
    return parts.flatMap(p => (p.wording || []).map(w => { const all = [w.says, ...w.words].join(" "), short = cut && all.length > cut;
      return { ...fact(capital(words) + " skriver: «" + (short ? all.slice(0, cut).replace(/\s+\S*$/, "") + " …" : all) + "»" + (!short && /[.!?:]$/.test(all) ? "" : ".") + (short || p.wording_cut ? " Teksten er kuttet her. Hele står i kilden." : "")
        + (p.wording_by === "heading" ? " Et program har koblet ordene til paragrafen ut fra linjen som innleder endringen." : ""), refs),
        label: p.wording_by === "heading" ? LABEL.found : LABEL.fact }; }));   // words a program placed by the line that opens the change are the program's finding
  }
  const hrefOf = id => String(id).replace(/^law:/, "lov/").replace(/^forskrift:/, "forskrift/");

  // The acts that have changed the section, or will, newest first: those the note under it names, those that say themselves that they change it, and those the list
  // of coming changes (`coming`: its parts for this section, each with the entry's act and day) has and the rows do not. An act the note names only as a reference,
  // as setting when a change applies, or as changing the act that changes, is not one of them. Behind each stands what Lovdata says it came from.
  function changesOf(rows, here, today = new Date().toLocaleDateString("sv-SE"), coming = [], kind = "law") {
    const other = ["commencement", "reference", "changed_the_amending_act"], acts = new Map(), partsOf = id => coming.filter(p => p.act_id === id);
    for (const p of coming) if (p.act_id && !rows.some(r => r.act_id === p.act_id)) rows = [...rows, { act_id: p.act_id, act_href: hrefOf(p.act_id), act_date: hrefOf(p.act_id).split("/").pop().split("-").slice(0, 3).join("-"), act_title: p.act_title, act_short_title: null, role: "amending_act", marked_by_act: false, origin: null, note: p.note, coming: true }];
    for (const r of rows) if (!other.includes(r.role) || r.marked_by_act) { const a = acts.get(r.act_id); if (a) a.roles.push(r.role); else acts.set(r.act_id, { ...r, roles: [r.role] }); }
    return [...acts.values()].sort((a, b) => String(b.act_date || "").localeCompare(String(a.act_date || ""))).map(r => {
      const href = r.act_href || hrefOf(r.act_id), o = r.origin, words = changeWords(kind, href), title = (o && (o.short_title || o.title)) || r.act_short_title || r.act_title, at = announcedAt(href), parts = partsOf(r.act_id);
      const noted = rows.find(x => x.act_id === r.act_id && x.note) || {}, found = standingOf(noted.note, href), dated = [...new Set(parts.map(p => p.date).filter(Boolean))];
      // Where the note gives the act no day of its own, the list of coming changes may: it is read from the same note or from the head of the document.
      const st = found.days.length || found.open || !parts.length ? found : { ...found, days: dated, date: dated.length === 1 && !parts.some(p => !p.date) ? dated[0] : null, open: parts.some(p => !p.date), several: dated.length + (parts.some(p => !p.date) ? 1 : 0) > 1 };
      const refs = [at ? { publisher: "Lovdata", title: "Norsk Lovtidend, " + words, url: at, date: "Datert " + day(r.act_date) } : here], when = whenWords(st, today);
      if (when && at) refs.push(here);
      if (o && o.law_decision_url) refs.push({ publisher: "Stortinget", title: o.law_decision, url: o.law_decision_url, date: "Vi har ikke lest teksten i vedtaket" });
      const behind = o && o.named.length ? " Bak står " + joined(o.named.map(n => n.text)) + "." + (o.proposed_by ? " Fremmet av " + o.proposed_by + "." : "")
        : r.coming ? " Den står i listen over endringer som kommer." : beforeOrigin(r.act_id) ? " Den er fra før " + ORIGIN_FROM + ", og vedtaket i Stortinget er ikke i dataene." : " Vi har ikke hvilket vedtak som står bak.";
      return { id: r.act_id, date: r.act_date, words, row: r, href, st, ahead: st.open || st.days.some(x => x > today), decision: o && o.has_case ? o.law_decision_id : null, wording: wordingOf(parts, words, refs.slice(0, 1)), brief: wordingOf(parts, words, refs.slice(0, 1), CUT),
        statement: fact(capital(words) + (title ? ", «" + title + "»" : "") + (r.roles.includes("amending_act") || r.marked_by_act ? "" : ", nevnt" + roleWords(r.roles)) + "." + when + behind, refs) };
    });
  }
  // What the page says of what the changes were: the act's words where the list of coming changes has them, and that the data does not say it where it has not.
  const unsaid = shown => !shown.some(c => c.wording.length) ? "Dataene sier ikke hva hver endring gikk ut på." : shown.some(c => !c.wording.length) ? "Ordene fra endringen har vi bare for endringer som ikke gjelder ennå. Dataene sier ikke hva de andre endringene gikk ut på." : "";
  // A part of the list of coming changes, with its entry's act, day and title, for the parts that stand under this section.
  const comingOn = (entries, id) => (entries || []).flatMap(e => e.parts.filter(p => p.section_id === id).map(p => ({ ...p, act_id: e.act_id, act_title: e.act_title, date: e.date })));
  // Where the case behind a change stands in Stortinget, and the votes as Stortinget gives them. Only for the sessions that were read.
  function caseOf(c, read) {
    const refs = [{ publisher: "Stortinget", title: "Saken «" + c.title + "»", url: c.url, date: read ? "Lest " + day(read) : "Vi vet ikke hvilken dag saken ble lest" }], past = c.events.filter(e => !read || e.date.slice(0, 10) <= read.slice(0, 10)), last = past[past.length - 1];   // Stortinget also lists days that lie ahead, such as when the law takes effect
    const vote = v => fact("Votering" + (v.time ? " " + day(v.time) : "") + ", " + (v.topic ? v.topic.replace(/\.$/, "") : "uten oppgitt tema") + ": " + (v.adopted === null ? "utfallet er ikke oppgitt" : v.adopted ? "vedtatt" : "ikke vedtatt") + ". " + (v.votes_for === null || v.votes_against === null ? "Stortinget oppgir ingen tall." : "For " + number(v.votes_for) + ", mot " + number(v.votes_against) + "."), refs);
    return { stands: fact("Saken «" + c.title + "» er " + (c.finished === true ? "ferdig behandlet" : c.finished === false ? "ikke ferdig behandlet" : "hos Stortinget, som ikke oppgir om den er ferdig behandlet") + (last ? ". Siste hendelse var " + day(last.date) + (last.step ? ", «" + last.step + "»" : "") : "") + ".", refs), votes: c.vote_list.map(vote) };
  }
  // A bill Stortinget has not finished, which a program has found to name the law (issue #1002). `b` is { title, reference, url, step, read }: the title without the names of
  // the members who put it forward. Nothing in the data says which sections a bill is about, and the note says so with each.
  function billOf(b, isLaw) {
    const refs = [{ publisher: "Stortinget", title: "Saken «" + b.title + "»", url: b.url, date: b.read ? "Lest " + day(b.read) : "Vi vet ikke hvilken dag saken ble lest" }];
    return fact("Til behandling i Stortinget: «" + b.title + "»" + (b.reference ? " (" + b.reference + ")" : "") + "." + (b.step ? " Stortinget oppgir trinnet «" + b.step + "»." : "")
      + " Et program har funnet at saken nevner " + (isLaw ? "loven" : "forskriften") + ". Det er ikke validert. Vi vet ikke om forslaget gjelder denne paragrafen.", refs);
  }
  // `d`: the changes (null when they are not in the build), the decisions that were read, the sessions, the day Stortinget was read, the ministries, whether it is a law, and the words on what the list of changes lacks.
  function matterOf(base, d) {
    const today = d.today || new Date().toLocaleDateString("sv-SE"), coming = d.coming || [], only = !d.changes && coming.some(p => p.act_id);   // a regulation: only the coming changes are in the data
    const layer = id => base.layers.find(l => l.id === id), changes = d.changes || only ? changesOf(d.changes || [], base.here, today, coming, d.isLaw ? "law" : "forskrift") : null, newest = changes && changes[0], cases = (d.decisions || []).flatMap(x => x.cases.map(c => caseOf(c, d.read))), votes = cases.flatMap(c => c.votes);
    const sessions = joined((d.sessions || []).map(sessionWords)), pending = (d.bills || []).map(b => billOf(b, d.isLaw));
    const votings = { id: "voteringer", title: "voteringer i sakene bak endringene", one: "votering i saken bak endringen", n: d.sessions ? votes.length : null, rows: [], says: votes, short: [], named: "", note: "Voteringene gjelder hele saken i Stortinget, ikke bare denne paragrafen. Hvem som stemte hva, er ikke med.",
      none: d.sessions ? "Vi har ingen voteringer i sakene bak endringene. Vi har bare lest sesjonene " + sessions + "." : "Vi har ikke data om voteringene nå." };
    const ministry = d.ministries.length ? [fact("Lovdata oppgir at " + (d.isLaw ? "loven" : "forskriften") + " hører til " + joined(d.ministries) + ".", [base.here])] : [], last = newest ? [newest.statement] : [], cost = layer("kostnad"), spread = base.ground.money, rules = layer("forskrifter"), duties = layer("plikter"), guidance = layer("veiledning");
    // What the data does not say of this section. Each is the ground for one question to the minister.
    const gaps = [{ id: "effect", says: [], text: "Dataene viser ikke hvilke virkninger paragrafen har hatt." + (newest ? " Den nyeste endringen vi har, er ved " + newest.words + "." : "") },
      { id: "cost", says: [], text: cost.n ? "Vi har tall for hele tjenesteområdet. Vi vet ikke hva paragrafen koster alene." : "Vi har ikke tall for hva det koster å følge paragrafen." },
      spread.length ? { id: "spread", says: spread, text: "Dataene sier ikke hvorfor kommunene er ulike." } : null,
      duties.n ? { id: "load", says: duties.short, text: "Vi vet ikke hva dette betyr sammen med de andre kravene kommunene har." } : null,
      rules.n ? { id: "rules", says: rules.short, text: "Vi har ikke vurdert hva forskriftene legger til." } : null,
      guidance.n === 0 ? { id: "guidance", says: [], text: "Vi fant ingen rundskriv eller veiledning om paragrafen. Vi har ikke alle." } : null].filter(Boolean);
    const texts = d.texts || { ways: [], questions: [] };
    return { ...base, facts: [...base.facts, ...(d.isLaw ? [] : [fact("Paragrafen står i en forskrift, ikke i en lov.", [base.here])])], lacking: d.isLaw ? "Vi har ikke data om endringene nå." : "Endringer av paragrafer i forskrifter er ikke med her.", partial: only ? "For paragrafer i forskrifter har vi bare endringer som ikke gjelder ennå." : "", title: "Bakgrunn om " + lowerFirst(base.name), changes, limits: d.limits, cases, pending, sessions, layers: [votings, ...base.layers], ministry, texts: texts.ways,
      questions: gaps.map(g => ({ ...g, asks: texts.questions.find(q => q.id === g.id) || null })), ground: { ask: ministry, assess: base.ground.same, propose: base.ground.change, keep: last } };
  }
  const NO_GROUND = { ask: "Dataene sier ikke hvilket departement paragrafen hører til.", assess: "Vi har ikke tall for hva kommunene bruker på dette i dag.", propose: "Vi fant ingen forskrifter, henvisninger eller skjemaer som bygger på paragrafen.", keep: "Vi har ingen endringer av paragrafen i dataene." };
  const empty = () => ({ v: 1, matter: "", change: "", all: false, take: [], ask: [], asks: "", out: [], ways: Object.fromEntries(WAYS.map(([id]) => [id, { gives: "", costs: "" }])), own: { title: "", gives: "", costs: "" }, choice: "", why: "" });
  const alternativesOf = s => [...WAYS.map(([id, title]) => ({ id, title, own: s.ways[id], today: id === "keep", detail: id === "propose" ? s.change : "", on: !s.out.includes(id) })), { id: "own", title: s.own.title.trim(), own: s.own, on: !!s.own.title.trim() }];
  const askedOf = (m, s) => m.questions.filter(q => q.asks && s.ask.includes(q.id));
  const missingOf = (m, s) => [filled(s.matter) ? null : "hva saken gjelder", askedOf(m, s).length || filled(s.asks) ? null : "hvilke spørsmål dere vil stille", s.choice ? null : "hva dere foreslår"].filter(Boolean).map(what => "Må fylles ut av dere: " + what + ".");

  function textOf(m, s, today) {
    const w = workbench.writer(m), { blocks, head, p, say, mine, made, list } = w, makers = new Set(), chosen = alternativesOf(s).find(a => a.id === s.choice && a.on), asked = askedOf(m, s);
    const tell = (st, at) => { if (st.by) makers.add(sectionReport.madeBy(st.by)); say(st, at); }, open = (what, at) => p("Må fylles ut av dere: " + what + ".", at);
    blocks.push({ kind: "kind", text: "BAKGRUNNSNOTAT (UTKAST)" }, { kind: "title", text: m.title, at: "saken" });
    made(today);
    const ai = blocks.length;
    head("1. HVA GJELDER SAKEN?", "saken");
    for (const f of [...m.facts, ...m.ministry]) say(f, "saken");
    if (filled(s.matter)) mine(", saken", s.matter, "saken"); else open("hva saken gjelder", "saken");
    head("2. HVA HAR ENDRET PARAGRAFEN?", "endringer");
    if (!m.changes) p(m.lacking, "endringer");
    else if (!m.changes.length) p("Vi har ingen endringer av paragrafen i dataene. Det betyr ikke at den aldri er endret.", "endringer");
    else {
      const shown = s.all ? m.changes : m.changes.slice(0, NEWEST), left = m.changes.length - shown.length;
      for (const c of shown) { say(c.statement, "endringer"); for (const x of c.ahead ? c.brief : []) say(x, "endringer"); }
      for (const c of m.cases) say(c.stands, "endringer");
      p((left ? "Dette er de nyeste. " + capital(count(left, "eldre endring", "eldre endringer")) + " er ikke tatt med her. " : "") + [unsaid(shown), m.partial, "Listen kan mangle endringer."].filter(Boolean).join(" "), "endringer");
    }
    for (const b of m.pending) say(b, "endringer");
    head("3. HVA HENGER SAMMEN MED PARAGRAFEN?", "bygger");
    let any = false;
    for (const l of LAYERS.map(id => m.layers.find(x => x.id === id))) {
      const at = "l-" + l.id, whole = s.take.includes(l.id), says = whole ? l.says : l.short;
      if (whole && !l.n) { p(l.none, at); if (l.ofWhole) tell(l.ofWhole.says, at); any = true; } else if (l.n && says.length) { for (const x of says) tell(x, at); if (l.note) p(whole ? l.note : "Tallet gjelder hele tjenesteområdet, ikke paragrafen.", at); any = true; }
    }
    if (!any) p("Vi fant ingen forskrifter, henvisninger, skjemaer eller regnskapstall knyttet til paragrafen. Det kan likevel finnes.", "bygger");
    head("4. HVA KAN DERE GJØRE?", "alternativer");
    p("Rekkefølgen er ikke en rangering." + (m.texts.length ? " " + SAME_FOR_ALL : ""), "alternativer");
    sectionReport.tellWays(w, tell, { ...m, ground: {} }, alternativesOf(s), NO_GROUND);   // what the data holds of this section stands in the parts above, and is not said twice
    head("5. SPØRSMÅL TIL STATSRÅDEN", "sporsmal");
    for (const q of asked) { const at = "q-" + q.id; tell({ label: LABEL.proposal, more: ", spørsmål", text: q.asks.text, refs: sectionReport.claimRefs(q.asks, m), by: makerOf(q.asks) }, at); for (const x of q.says) tell(x, at); p("Grunnen til å spørre: " + q.text, at); }
    if (filled(s.asks)) mine(", spørsmål", s.asks, "sporsmal"); else if (!asked.length) open("hvilke spørsmål dere vil stille", "sporsmal");
    head("6. VÅRT FORSLAG", "valg");
    if (chosen) blocks.push({ kind: "p", label: LABEL.own, text: "Vi foreslår «" + chosen.title + "».", at: "valg" }); else open("hva dere foreslår", "valg");
    if (chosen || filled(s.why)) mine(", begrunnelse", s.why, "valg");
    head("DETTE ER IKKE I DATAENE");
    p("Hele teksten i proposisjonene, og hva hvert parti stemte. " + (m.pending.length ? "Om lovforslaget i Stortinget gjelder denne paragrafen." : "Om det ligger et forslag om paragrafen i Stortinget nå.") + (m.sessions ? " Saker i Stortinget fra andre sesjoner enn " + m.sessions + "." : ""));
    head("USIKKERHET");
    if (makers.size) { p("Det som er merket «fra KI», er ikke validert av en fagperson."); blocks.splice(ai, 0, { kind: "p", text: "Tekst merket «fra KI» er skrevet av " + [...makers].join("; ") + ". Ingen fagperson har validert den." }); }
    p("Opplysninger kan mangle eller være endret. Kontroller kildene før notatet brukes.");
    return list();
  }
  return { WAYS, NEWEST, LAYERS, SAME_FOR_ALL, NO_GROUND, standingOf, whenWords, wordingOf, unsaid, comingOn, changesOf, caseOf, matterOf, empty, alternativesOf, askedOf, missingOf, textOf };
})();

async function backgroundHome(says) {
  const movedOn = pageWatch();
  const at = "arbeidsbenk/stortinget/", recent = await api("/changed-sections", { limit: 10, kind: "law" }).catch(notThere), saved = workbench.drafts("stortinget");
  if (movedOn()) return;
  visit("Arbeidsbenk: Stortinget");
  show(el("p", { class: "overline" }, "Arbeidsbenk · Stortingspolitikk"), el("h1", { class: "small" }, "Hvilken paragraf trenger du bakgrunn om?"), says ? el("p", { class: "note" }, says) : null,
    el("p", { class: "lead" }, "Velg en paragraf. Du får lovene som har endret den, hva som bygger på den, forslag til spørsmål til statsråden, og et kort notat du kan lime inn i ditt eget system."), sectionFinder("Hvilken paragraf gjelder det?", at), draftList(saved, at),
    recent && recent.data.length ? el("section", { class: "group" }, el("h2", { class: "small" }, "Paragrafer med de nyeste endringene i lover"), el("p", { class: "soft" }, "Forskrifter er ikke med her. ", link("changed-sections/alle/forskrift", "Se de endrede paragrafene i forskrifter"), "."),
      el("ul", { class: "list" }, recent.data.map(r => el("li", {}, link(at + enc(r.section_id), docName(r.title, r.short_title) + " " + sectionLabel(r.number, r.section_title)), el("div", { class: "soft" }, "Noten nevner " + actWords(r.act_href) + ". " + (r.applies_from ? (notBegun(r.applies_from) ? "Trer i kraft " : "Gjelder fra ") + day(r.applies_from) + ". " : "") + dayWords(r)))))) : null,
    el("p", {}, link("law-decisions", "Se lovvedtakene i Stortinget, nyeste først"), " · ", link("landet", "Se kravene til kommunene og økonomien deres for hele landet")));
  foot(recent);
}

async function backgroundBench(id) {
  const movedOn = pageWatch();
  if (!id) return backgroundHome();
  const path = "/sections/" + enc(id), [found, history, list, billsBody] = await Promise.all([sectionMatter(id, "/background-texts"), api(path + "/changes").catch(notThere), api("/law-decisions", { limit: 1 }).catch(notThere), api("/pending-bills").catch(notThere)]);
  if (movedOn()) return;
  if (!found) return backgroundHome("Vi fant ikke paragrafen i adressen. Den kan ha fått et nytt nummer, eller adressen er feil.");
  const { body } = found, d = body.data.document, rows = history && d.kind === "law" ? history.data : null, named = [...new Set((rows || []).filter(r => r.origin && r.origin.has_case).map(r => r.origin.law_decision_id))];
  const [coming, ...asked] = await Promise.all([api("/documents/" + enc(d.id) + "/coming-changes").catch(notThere), ...named.map(x => api("/law-decisions/" + enc(x)).catch(notThere))]), decisions = asked.filter(Boolean), read = [list, ...decisions].filter(Boolean).flatMap(b => b.provenance).find(p => p.input === "storting_law_cases" && p.retrieved_at);
  if (movedOn()) return;
  // The bills Stortinget has not finished that name this law. The names of the members who put a bill forward are not part of the matter.
  const bills = billsBody ? billsBody.data.bills.filter(b => b.state === "in_storting" && b.laws.some(l => l.document_id === d.id)).map(b => ({ title: lawChanges.matter(b.title), reference: b.reference, url: b.url, step: (b.events.filter(e => e.date <= new Date().toLocaleDateString("sv-SE")).pop() || {}).step || null,
    read: ((billsBody.provenance || []).find(p => p.retrieved_at) || {}).retrieved_at || null })) : null;
  const written = found.written, from = history && history.page ? history.page.every_act_marked_from : undefined;
  const m = backgroundReport.matterOf(found.m, { changes: rows, decisions: decisions.map(b => b.data), sessions: list ? list.page.sessions_read : null, read: read ? read.retrieved_at : null, bills, ministries: d.ministries || [], isLaw: d.kind === "law", coming: coming ? backgroundReport.comingOn(coming.data, id) : [], today: new Date().toLocaleDateString("sv-SE"), limits: d.kind !== "law" ? "" : from === undefined ? notComplete : checkedAgainstActs(from),   // the check against the acts is of laws only
    texts: written ? { ways: written.ways.filter(kiMarked), questions: written.questions.filter(kiMarked) } : null });
  const R = backgroundReport, ways = R.WAYS.map(w => w[0]), choice = sectionChoice(R.alternativesOf, "Hva foreslår dere?", "Notatet har færre enn to handlemåter i tillegg til å beholde regelen. Den som skal bestemme, bør ha noe å velge mellom.");
  const affected = consequence.block({ sections: [id], name: "paragrafen" }, {});   // made once: the workbench draws its parts again as the reader writes
  const parts = ui => {
    const { field, tick, ownPart, statement } = ui, facts = rows => el("ul", { class: "wb-facts" }, rows.map(f => statement(f))), own = (label, key, where, size = 2) => field(label, () => ui.s[key], v => { ui.s[key] = v; }, where, size);
    const has = (key, id) => () => ui.s[key].includes(id), put = (key, id) => on => { ui.s[key] = on ? [...ui.s[key], id] : ui.s[key].filter(x => x !== id); };
    const layer = l => sectionLayer(l, statement, tick(l.short.length ? "Ta med alt" : "Ta med", has("take", l.id), put("take", l.id), "l-" + l.id, "Ta med i notatet: " + l.title)), older = m.changes ? m.changes.slice(R.NEWEST) : [];
    const timeline = rows => el("ol", { class: "wb-facts" }, rows.map(c => c.wording.length ? el("li", {}, statement(c.statement, "div"), el("ul", { class: "wb-facts" }, c.wording.map(x => statement(x)))) : statement(c.statement)));   // the act's words under the act
    const question = q => el("article", { class: "wb-alt" }, el("h4", {}, "Dette sier ikke dataene"), q.says.length ? facts(q.says) : null, el("p", {}, q.text),
      q.asks ? [kiBlock("proposal", q.asks, { about: "til et spørsmål", short: q.asks.text }, el("p", {}, q.asks.text, workbench.sourcesOf(sectionReport.claimRefs(q.asks, m)))), tick("Ta med spørsmålet", has("ask", q.id), put("ask", q.id), "q-" + q.id, "Ta med spørsmålet: " + q.asks.text)] : null);
    return [
      [facts([...m.facts, ...m.ministry, ...(m.changes && m.changes.length ? [m.changes[0].statement] : []), ...m.cases.slice(0, 1).map(c => c.stands), ...m.pending]), m.text ? el("details", {}, el("summary", {}, "Les paragrafen"), el("p", { style: "white-space:pre-line" }, m.text)) : null, ownPart("saken", own("Hva gjelder saken, og hvorfor tar dere den opp?", "matter", "saken"))],
      [el("h3", {}, "Dette har endret paragrafen, nyeste først"),
        !m.changes ? el("p", {}, m.lacking) : m.changes.length ? [timeline(m.changes.slice(0, R.NEWEST)), older.length ? [el("details", { class: "more" }, el("summary", {}, "Vis " + sectionReport.count(older.length, "eldre endring", "eldre endringer")), timeline(older)), tick("Ta med alle endringene i notatet", () => ui.s.all, on => { ui.s.all = on; }, "endringer")] : null, el("p", { class: "soft" }, [R.unsaid(m.changes), m.partial].filter(Boolean).join(" ") + " ", m.limits)] : el("p", {}, "Vi har ingen endringer av paragrafen i dataene. Det betyr ikke at den aldri er endret."),
        affected, el("h3", {}, "Dette henger sammen med paragrafen"), sectionReport.twoSums(m), el("p", {}, "Notatet har bare antallene, så det blir kort. Kryss av for det du vil ha med i sin helhet."), R.LAYERS.map(x => layer(m.layers.find(l => l.id === x)))],
      [el("p", { class: "note" }, m.texts.length ? R.SAME_FOR_ALL + " Under «Om denne paragrafen» står det vi har om nettopp denne." : "KI har ikke skrevet hva som taler for og mot. Det må dere skrive."), el("p", {}, "Alle er med i notatet til du tar dem ut. Rekkefølgen er ikke en rangering."),
        R.WAYS.map(([key, title]) => sectionWay(ui, { m, key, title, text: sectionReport.textFor(m, key), ground: m.ground[key], noGround: R.NO_GROUND[key], own: key === "propose" ? ownPart("hva endringen går ut på", own("Hva går endringen ut på?", "change", "alt-propose")) : null })), sectionOwnWay(ui),
        el("h3", {}, "Spørsmål til statsråden"), el("p", {}, m.questions.some(q => q.asks) ? "Hvert spørsmål gjelder noe dataene ikke svarer på. Ingen er valgt på forhånd." : "KI har ikke skrevet spørsmål. Her er det dataene ikke svarer på."), m.questions.map(question), ownPart("spørsmål", own("Hva vil dere spørre om selv?", "asks", "sporsmal")),
        choice.box(ui, own("Hvorfor?", "why", "valg", 3))]];
  };
  return workbench.bench({ key: "stortinget." + id, m, areas: [], first: R.empty, parts, textOf: R.textOf, missingOf: R.missingOf, into: "tekstbehandleren eller skjemaet for spørsmål", pick: "", words: true, nameOf: () => m.title,
    tidy: s => { s.out = s.out.filter(x => ways.includes(x)); s.take = s.take.filter(x => R.LAYERS.includes(x)); if (s.choice && !R.alternativesOf(s).some(a => a.id === s.choice && a.on)) s.choice = ""; },
    redraw: (ui, where) => { if (["alt-own", "alternativer"].includes(where)) choice.draw(ui); }, filled: ui => { choice.clear(); choice.draw(ui); }, visited: "Bakgrunn: " + short(m.name, 24), bodies: [...found.bodies, history, coming, ...(decisions.length ? decisions : [list]), bills && bills.length ? billsBody : null].filter(Boolean),
    heads: () => [el("p", {}, link("arbeidsbenk/stortinget", "Velg en annen paragraf"), " · ", link("section/" + enc(id), "Paragrafen i Forvaltningstvilling Norge")), el("p", { class: "overline" }, "Arbeidsbenk · Stortingspolitikk"), el("h1", { class: "small" }, "Hva vil dere spørre om, foreslå eller støtte?"), el("p", { class: "lead" }, m.name + (m.own ? ": " + m.own : ""))] });
}
