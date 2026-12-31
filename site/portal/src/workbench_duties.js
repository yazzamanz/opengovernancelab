// ---- the workbench for a kommune's jurist (issue #163): from the possible duties of one law to a list a person has gone through ------
// #arbeidsbenk/jurist lists the laws and regulations with possible duties, #arbeidsbenk/jurist/<document> is the workbench. What a program or AI has found is a
// possible duty until the reader says what it is; only then does it stand among the kommune's duties, with the day the reader said so. The words the
// reader judged are remembered, so that the page can tell when they have changed. The page never says that the list is complete or that the law is followed.
const dutyList = (() => {
  const { LABEL } = workbench, { count } = sectionReport;
  const VERDICTS = [["duty", "Plikt for oss"], ["more", "Må ses nærmere på"], ["no", "Ikke en plikt"], ["other", "Gjelder ikke oss"]];
  const FOLLOW = [["routine", "En rutine"], ["role", "En rolle som har ansvar"], ["control", "En kontroll"], ["none", "Trenger ikke mer enn i dag"]];
  // What the first program finds of the sections with a duty, in a test on sections that name a kommune: ogl_publish.api MORE_DUTIES_MEASURED has the same figures.
  const FOUND_IN_TEST = { law: 52, forskrift: 45 }, WITH_MORE_WORDS = { law: 65, forskrift: 59 };
  const TEST = { publisher: "Forvaltningstvilling Norge", title: "Flere kommuneplikter: ordregler og KI (på engelsk)", url: "https://github.com/yazzamanz/opengovernancelab/blob/main/docs/lab/2026-12-22-more-kommune-duties-rules-and-ai.md", date: "Målt 22.12.2026" };
  // How much all the lists together had of the duties a register of the kommunes' powers names, before more sections were read: the same statement has the figures.
  const IN_REGISTER = { law: 79, forskrift: 65 };
  const REGISTER = { publisher: "Forvaltningstvilling Norge", title: "Kommuneplikter mot et delegeringsreglement (på engelsk)", url: "https://github.com/yazzamanz/opengovernancelab/blob/main/docs/lab/2026-12-24-kommune-duties-against-a-delegation-register.md", date: "Målt 24.12.2026" };
  const AI = "KI", PROGRAM = "Et program", UNCHECKED = ", ikke validert";   // each row that is copied says it, as each row on the page does

  // A short mark of the words a row rests on. Two different texts can have the same mark, but that is rare, and the mark only asks the reader to look again.
  const markOf = words => { let h = 5381; for (const ch of words.join("|")) h = (h * 33 + ch.codePointAt(0)) >>> 0; return h.toString(36); };
  // What the page of the law says beside the find: a borderline case, only a ban, a board that is not the kommune's, or that the section never names the kommune.
  const remarksOf = (r, unnamed = UNNAMED) => [moreRemarks(r), otherBoards(r), r.levels ? null : unnamed].filter(Boolean).join("; ");
  // A section whose words put the duty on the fylkeskommune alone stays in the list, for Oslo is both, but it says so and is counted apart (issue #1023).
  const forCounty = r => r.levels === "fylkeskommune", COUNTY = "ser ut til å gjelde bare fylkeskommunen", noted = (r, remarks) => [forCounty(r) ? COUNTY : null, remarks].filter(Boolean).join("; ");
  const UNNAMED_IN_TEXT = "nevner verken kommunen eller fylkeskommunen";   // the text says once, above the tables, that it is AI's view that one of them has the duty
  // One row for each section that may put a duty on the kommune. `first` is the first program's list, `more` the sections it lacks, found by more word rules or by AI.
  function rowsOf(first, more, name) {
    const row = (r, words, by) => ({ id: r.section_id, name: name + " " + sectionLabel(r.section_number, sectionOwnTitle(r.section_number, r.section_title)), number: sectionHead(r.section_number), heading: sectionLabel(r.section_number, sectionOwnTitle(r.section_number, r.section_title)), chapter: r.chapter_title || "Uten kapittel", order: r.ordinal, words, mark: markOf(words), by, levels: r.levels });
    return { program: [...first.map(r => ({ ...row(r, sentencesOf(r.statements).map(x => x.sentence), null), remarks: noted(r, dutyRemarks(r)) })), ...more.filter(r => !byModel(r)).map(r => ({ ...row(r, moreWords(r), null), remarks: noted(r, remarksOf(r)) }))].sort((a, b) => a.order - b.order),
      ai: more.filter(byModel).map(r => ({ ...row(r, moreWords(r), sectionReport.makerOf(r)), source: r, remarks: noted(r, remarksOf(r)), told: noted(r, remarksOf(r, UNNAMED_IN_TEXT)), unnamed: !r.levels })).sort((a, b) => a.order - b.order) };
  }
  // The sections that are not on the list, so that a reader sees what was left out (issue #1030). Those repealed are counted apart.
  function unlisted(sections, rows) {
    const listed = new Set([...rows.program, ...rows.ai].map(r => r.id)), rest = sections.filter(s => !listed.has(s.id)), repealed = s => s.status === "repealed";
    return { open: rest.filter(s => !repealed(s)), repealed: rest.filter(repealed).length };
  }
  // What the reader has said: strings with a tab between, since a draft holds only strings. A row that is not in the law's list any more is kept apart, and never dropped without a word.
  const split = list => list.map(x => x.split("\t")), marksOf = s => new Map(split(s.marks).filter(p => p.length === 4 && VERDICTS.some(v => v[0] === p[1])).map(([id, verdict, on, mark]) => [id, { verdict, on, mark }]));
  const followOf = s => new Map(split(s.follow).filter(p => p.length === 3).map(([id, kind, text]) => [id, { kind, text }]));
  const put = (list, id, ...rest) => [...list.filter(x => !x.startsWith(id + "\t")), ...(rest.length ? [[id, ...rest.map(r => String(r).replace(/[\t\n]+/g, " "))].join("\t")] : [])];
  const all = m => [...m.rows.program, ...m.rows.ai].sort((a, b) => a.order - b.order);   // in the order of the law
  const changed = (row, said) => !!said && said.mark !== row.mark;
  const empty = () => ({ v: 1, marks: [], follow: [], note: "" });
  const title = (list, id) => (list.find(x => x[0] === id) || ["", ""])[1];
  function tally(m, s) {
    const said = marksOf(s), rows = all(m), of = v => rows.filter(r => said.has(r.id) && said.get(r.id).verdict === v);
    return { rows, said, duty: of("duty"), more: of("more"), out: rows.filter(r => said.has(r.id) && ["no", "other"].includes(said.get(r.id).verdict)), left: rows.filter(r => !said.has(r.id)), stale: rows.filter(r => changed(r, said.get(r.id))), gone: [...said.keys()].filter(id => !rows.some(r => r.id === id)) };
  }
  function missingOf(m, s) {
    const t = tally(m, s), follow = followOf(s), loose = t.duty.filter(r => !follow.has(r.id) || !follow.get(r.id).kind);
    return [t.left.length ? count(t.left.length, "paragraf er", "paragrafer er") + " ikke vurdert." : null, t.stale.length ? "Ordene er endret i " + count(t.stale.length, "paragraf", "paragrafer") + " etter at du vurderte dem. Se på dem igjen." : null,
      t.gone.length ? count(t.gone.length, "paragraf du har vurdert, står", "paragrafer du har vurdert, står") + " ikke i listen lenger. De er ikke med i teksten." : null, loose.length ? "Oppfølging mangler for " + count(loose.length, "plikt", "plikter") + "." : null].filter(Boolean);
  }
  // The act that changed the law last, and which sections of the list its note stands under (/v1/documents/{id}/changed-sections). One statement for each act.
  // A note can name an act without saying that it changed the section, so only those that do are told as changed.
  // Parts of one act can apply from different days (issue #1089), so the day is each section's own, never the one in the law's header. `days` has a sentence for
  // each day, latest first and an unknown one last; `of` has the sentence for each section's card.
  function changesOf(rows, changes, refs) {
    const join = list => list.length > 1 ? list.slice(0, -1).join(", ") + " og " + list[list.length - 1] : list.join(""), few = list => join(list.length > 5 ? [...list.slice(0, 5), number(list.length - 5) + " til"] : list);
    const grouped = (list, key) => [...new Set(list.map(key))].map(k => list.filter(x => key(x) === k)), more = c => (dayWords(c) ? " " + dayWords(c).trim() : ""), dayKey = c => [c.applies_from, c.day_from, ...c.other_days, ...(c.effect_from || []), ...(c.effect_words || []), c.at_once].join("|");
    const when = (c, names) => c.at_once && !dayUnknown(c) && !effectWords(c) ? (names ? "For " + names + " oppgir noten" : "Noten oppgir") + " ingen dato. " + actSays(c).trim() : (!c.applies_from ? (names ? "For " + names + " er dagen" : "Dagen er") + " ikke kjent."
      : (names ? "For " + names + (notBegun(c.applies_from) ? " trer endringen i kraft " : " gjelder endringen fra ") : "Endringen" + (notBegun(c.applies_from) ? " trer i kraft " : " gjelder fra ")) + day(c.applies_from) + ".") + more(c);
    return grouped(changes, c => c.act_id).map(all => {
      const act = all[0].act_href ? changeWords("law", all[0].act_href) : "en annen lov", own = all.filter(c => c.roles.includes("amending_act")), hit = rows.flatMap(r => own.filter(c => c.section_id === r.id).map(c => ({ ...c, number: r.number })));
      const days = grouped(hit, dayKey).sort((a, b) => (b[0].applies_from || "").localeCompare(a[0].applies_from || "")).map(g => when(g[0], few(g.map(c => c.number)))), one = grouped(own, dayKey), url = announcedAt(all[0].act_href), quoted = hit.find(c => c.at_once);
      return { days, rows: new Map(hit.map(c => [c.section_id, c])), of: new Map(hit.map(c => [c.section_id, (notBegun(c.applies_from) ? "Endres ved " : c.applies_from || c.at_once || dayUnknown(c) ? "Endret ved " : "Siste endring: ") + act + ". " + when(c)])), label: LABEL.fact,
        refs: quoted && url ? [...refs, { publisher: "Norsk Lovtidend, hos Lovdata", title: act.charAt(0).toUpperCase() + act.slice(1), url, date: "Kunngjort " + day(quoted.announced) }] : refs,
        text: "Loven ble sist endret ved " + act + ". " + (hit.length ? "Endringen gjelder " + count(hit.length, "paragraf", "paragrafer") + " på listen. " + days.join(" ")
          : (one.length === 1 && own[0].applies_from ? when(own[0]) + " " : "") + "Lovdatas merknader sier ikke at den endret noen av paragrafene på listen.") };
    });
  }
  // Every act whose change to a section of the list began to apply in the last twelve months (issue #1001), the newest first, each with how many sections of the
  // list it changed. `notes` has the rows of /v1/sections/{id}/changes for each section; the day is the one the note under the section gives for the act
  // (`standing`), and an act the note gives no day for is told only when the act itself is from these months. `told` has the acts the statements above already
  // name: they are in the text here too, so that the list is whole, and not in `days` and `of`, so that nothing is said twice.
  function lastYearOf(rows, notes, today, refs, standing, told = new Set()) {
    const from = (Number(today.slice(0, 4)) - 1) + today.slice(4), join = list => list.length > 1 ? list.slice(0, -1).join(", ") + " og " + list[list.length - 1] : list.join(""), few = list => join(list.length > 5 ? [...list.slice(0, 5), number(list.length - 5) + " til"] : list);
    const acts = new Map();
    for (const r of rows) for (const c of notes.get(r.id) || []) {
      if (c.role !== "amending_act" || !c.act_href) continue;
      const found = standing(c.note, c.act_href), within = found.days.filter(d => d >= from && d <= today).sort().reverse();
      const dayOf = within.length ? within[0] : !found.days.length && !found.open && c.act_date >= from && c.act_date <= today ? "" : null;
      if (dayOf === null) continue;
      const act = acts.get(c.act_id) || { id: c.act_id, href: c.act_href, date: c.act_date || "", hit: new Map() };
      if (!act.hit.has(r.id)) act.hit.set(r.id, { number: r.number, day: dayOf });
      acts.set(c.act_id, act);
    }
    const list = [...acts.values()].map(a => ({ ...a, last: [...a.hit.values()].map(h => h.day).sort().pop() || a.date })).sort((a, b) => b.last.localeCompare(a.last) || b.date.localeCompare(a.date));
    if (!list.length) return [];
    const since = h => h.day ? "Endringen gjelder fra " + day(h.day) + "." : "Lovdatas merknad sier ikke fra hvilken dag.", name = a => changeWords("law", a.href), groups = a => [...new Set([...a.hit.values()].map(h => h.day))].sort().reverse().map(d => [d, [...a.hit.values()].filter(h => h.day === d)]);
    const told1 = a => name(a).charAt(0).toUpperCase() + name(a).slice(1) + " endret " + count(a.hit.size, "paragraf", "paragrafer") + " på listen: "
      + groups(a).map(([d, hits]) => few(hits.map(h => h.number)) + (d ? " fra " + day(d) : ", og merknaden sier ikke fra hvilken dag")).join("; ") + ".";
    const fresh = list.filter(a => !told.has(a.id));
    return [{ label: LABEL.fact, refs, rows: new Map(), acts: list.map(a => ({ id: a.id, sections: a.hit.size })),
      days: fresh.flatMap(a => groups(a).map(([d, hits]) => "For " + few(hits.map(h => h.number)) + (d ? " gjelder endringen fra " + day(d) : " sier merknaden ikke fra hvilken dag endringen gjelder") + " (" + name(a) + ").")),
      of: new Map(fresh.flatMap(a => [...a.hit].map(([id, h]) => [id, "Endret ved " + name(a) + ". " + since(h)]))),
      text: "Siden " + day(from) + " har endringer fra " + count(list.length, "lov", "lover") + " begynt å gjelde for paragrafer på listen. " + list.map(told1).join(" ") + " Dagene står i Lovdatas merknad under hver paragraf." }];
  }
  // What the program found, with the fylkeskommune's own sections counted apart; `whom` is who a list of rows can put a duty on.
  const whom = rows => rows.some(forCounty) ? "kommunen eller fylkeskommunen" : "kommunen";
  function foundWords(rows, ai = []) {
    const county = rows.filter(forCounty).length, own = rows.length - county, aiCounty = ai.filter(forCounty).length;
    return (own ? "Et program har funnet " + count(own, "paragraf", "paragrafer") : "Et program har ikke funnet noen paragraf") + " som kan legge en plikt på kommunen." + (county ? " " + number(county) + (own ? " til " : county === 1 ? " paragraf " : " paragrafer ") + COUNTY + "." : "")
      + (ai.length ? " KI har funnet " + number(ai.length) + " til" + (aiCounty ? ", og " + number(aiCounty) + " av dem " + COUNTY : "") + "." : "");
  }
  const candidateWords = r => { const county = r.candidates - r.naming_a_kommune; return (r.naming_a_kommune ? count(r.naming_a_kommune, "mulig plikt", "mulige plikter") + (county ? ", og " + number(county) + " bare for fylkeskommunen" : "") : count(county, "mulig plikt", "mulige plikter") + " bare for fylkeskommunen"); };
  // "Når" on the first screen: each day the changes on the list apply from, or when to look again.
  const whenOf = (news, kind) => { const days = news.flatMap(c => c.days);
    return days.length ? "Se på de endrede paragrafene først. " + days.join(" ") + " Se på listen igjen neste gang loven endres." : "Se på listen igjen når " + (kind === "law" ? "loven" : "forskriften") + " endres."; };
  const measured = m => ({ label: LABEL.sum, text: "I en test på paragrafer som nevner kommunen, fant programmet bak den første listen " + number(FOUND_IN_TEST[m.kind]) + " av 100 paragrafer med en plikt i " + (m.kind === "law" ? "lover" : "forskrifter") + ". Med flere ordregler ble det " + number(WITH_MORE_WORDS[m.kind]) + ". KI laget fasiten, og ingen jurist har kontrollert den.", refs: [TEST] });
  const checked = m => ({ label: LABEL.sum, text: "Vi har også kontrollert alle listene samlet mot merknadene i KF Delegeringsreglement. Da hadde de omtrent " + number(IN_REGISTER[m.kind]) + " av 100 paragrafer med en plikt i " + (m.kind === "law" ? "lover" : "de seks forskriftene registeret dekker") + ". KI avgjorde hva som er en plikt der listene manglet noe. Etterpå har vi lagt til flere paragrafer, og andelen er ikke regnet på nytt for alle.", refs: [REGISTER] });
  const LACKS = ["Listen er ikke komplett. En plikt kan stå i en paragraf som ikke nevner kommunen.", "Lokale forskrifter og de fleste rundskriv er ikke med.", "Listen viser ikke om kommunen følger loven."];

  function textOf(m, s, today) {
    const w = workbench.writer(m), { blocks, head, p, say, mine, made, list } = w, t = tally(m, s), follow = followOf(s), looked = t.rows.length - t.left.length;
    const table = (rows, at, columns) => blocks.push({ kind: "table", at, about: blocks[blocks.length - 1].kind === "part" ? lowerFirst(blocks[blocks.length - 1].text.toLowerCase()) : "ikke vurdert", head: columns.map(c => c[0]), rows: rows.map(r => columns.map(c => c[1](r))) });
    const section = ["Paragraf", r => r.name], words = ["Ordene i paragrafen", r => r.words.map(x => "«" + x + "»").join(" ")], by = ["Funnet av", r => r.by ? AI + " (" + sectionReport.madeBy(r.by) + ")" + UNCHECKED + (r.told ? ". Merk: " + r.told : "") : PROGRAM + UNCHECKED + (r.remarks ? ". Merk: " + r.remarks : "")], where = ["Adresse", r => m.address(r)];
    const verdict = ["Vår vurdering", r => title(VERDICTS, t.said.get(r.id).verdict) + (changed(r, t.said.get(r.id)) ? " (ordene er endret etterpå)" : "")], on = ["Vurdert", r => day(t.said.get(r.id).on)];
    const next = ["Oppfølging", r => { const f = follow.get(r.id); return f && f.kind ? title(FOLLOW, f.kind) + (f.text.trim() ? ": " + f.text.trim() : "") : "Ikke fylt ut"; }];
    blocks.push({ kind: "kind", text: "PLIKTOVERSIKT (UTKAST)" }, { kind: "title", text: m.title, at: "saken" });
    made(today);
    p("Dere har vurdert " + number(looked) + " av " + count(t.rows.length, "paragraf", "paragrafer") + " som kan legge en plikt på " + whom(t.rows) + ". Vurderingene er deres egne.", "saken");
    p("«Ikke validert» betyr at ingen fagperson har kontrollert funnet før dere." + (t.rows.some(r => r.by) ? " Står det KI, har en språkmodell pekt på paragrafen. Hvor ofte KI har rett, er ikke målt." : ""), "saken");
    if (t.rows.some(r => r.unnamed)) p("Noen paragrafer nevner verken kommunen eller fylkeskommunen. Der er det KI som mener at en av dem har plikten.", "saken");
    for (const f of m.facts) say(f, "saken");
    if (s.note.trim()) mine("", s.note, "saken");
    head("PLIKTER VI HAR BEKREFTET", "duty");
    if (t.duty.length) table(t.duty, "duty", [section, words, verdict, next, on, by, where]); else p("Dere har ikke bekreftet noen plikter ennå.", "duty");
    head("MÅ SES NÆRMERE PÅ", "more");
    if (t.more.length) table(t.more, "more", [section, words, verdict, on, by, where]); else p("Ingen paragrafer er merket slik.", "more");
    head("IKKE PLIKT, ELLER GJELDER IKKE OSS", "out");
    if (t.out.length) table(t.out, "out", [section, verdict, on, by, where]); else p("Ingen paragrafer er merket slik.", "out");
    head("IKKE VURDERT", "left");
    if (t.left.length) { p("Disse kan legge en plikt på " + whom(t.left) + ". Ingen har kontrollert dem.", "left"); table(t.left, "left", [section, by, where]); } else p("Alle paragrafene på listen er vurdert.", "left");
    head("DETTE VISER LISTEN IKKE");
    for (const x of LACKS) p(x);
    say(measured(m), null);
    say(checked(m), null);
    if (m.kind !== "law") p("Endringer av paragrafer i forskrifter er ikke med her.");
    else if (!m.changes) p("Vi har ikke data om hva som er endret i loven nå.");
    if (!m.hasMore) p("Flere mulige plikter, funnet med flere ordregler og av KI, er ikke med. Vi har ikke data om dem nå.");
    return list();
  }
  return { VERDICTS, FOLLOW, FOUND_IN_TEST, WITH_MORE_WORDS, IN_REGISTER, LACKS, foundWords, candidateWords, whom, rowsOf, unlisted, markOf, marksOf, followOf, put, changed, changesOf, lastYearOf, whenOf, tally, measured, checked, empty, missingOf, textOf };
})();

async function dutyHome(says) {
  const movedOn = pageWatch();
  const at = "arbeidsbenk/jurist/", saved = workbench.drafts("jurist"), [laws, regulations, areas] = await Promise.all([everyRow("/duties", { kind: "law" }).catch(notThere), everyRow("/duties", { kind: "forskrift" }).catch(notThere), api("/service-areas").catch(notThere)]);
  if (movedOn()) return;
  const named = new Set((areas ? areas.data : []).flatMap(a => a.laws.map(l => l.document_id))), name = r => docName(r.title, r.short_title);
  const item = r => { const d = saved.find(x => x.matter === r.document_id), n = d ? dutyList.marksOf({ marks: d.marks || [] }).size : 0; return el("li", {}, link(at + enc(r.document_id), name(r)), el("div", { class: "soft" }, dutyList.candidateWords(r) + (n ? ". Du har vurdert " + number(n) + "." : ""))); };
  const list = rows => el("ul", { class: "list" }, [...rows].sort((a, b) => name(a).localeCompare(name(b), "nb")).map(item)), first = laws ? laws.data.filter(r => named.has(r.document_id)) : [];
  if (!says) visit("Arbeidsbenk: plikter");   // an address that leads nowhere is not kept as a page the reader has seen
  show(el("p", { class: "overline" }, "Arbeidsbenk · Juss og internkontroll"), el("h1", { class: "small" }, "Hvilken lov vil du gå gjennom?"), says ? el("p", { class: "note" }, says) : null,
    el("p", { class: "lead" }, "Velg en lov. Du får paragrafene som kan legge en plikt på kommunen, sier hva hver av dem er for dere, og får en oversikt du kan lime inn i kvalitetssystemet."), draftList(saved, at),
    first.length ? el("section", { class: "group" }, el("h2", { class: "small" }, "Lover bak tjenestene vi har tall for"), list(first)) : null,
    laws ? el("details", { class: "more" }, el("summary", {}, "Alle lover med mulige plikter (" + number(laws.data.length) + ")"), list(laws.data)) : el("p", { class: "note" }, "Vi har ikke data om mulige plikter nå."),
    regulations && regulations.data.length ? el("details", { class: "more" }, el("summary", {}, "Sentrale forskrifter med mulige plikter (" + number(regulations.data.length) + ")"), list(regulations.data)) : null,
    el("p", { class: "soft" }, "Tallene er den første listen. Inne på hver lov er også det flere ordregler og KI har funnet. Ingen av dem er validert."));
  foot(laws, regulations);
}

const CONTROL = "kommuneloven § 25-1";   // what a kommune's internal control must have
async function dutyBench(id) {
  const movedOn = pageWatch();
  if (!id) return dutyHome();
  const path = "/documents/" + enc(id), [doc, sections, first, more, control, changes, soon] = await Promise.all([api(path).catch(notThere), everyRow(path + "/sections").catch(notThere), all(path + "/duties").catch(notThere), all(path + "/more-duties").catch(notThere), api("/cite", { q: CONTROL }).then(r => r.data.sections.length === 1 ? api("/sections/" + enc(r.data.sections[0].id)) : null).catch(notThere),
    kindOfId(id) === "law" ? api(path + "/changed-sections").catch(notThere) : null, api(path + "/coming-changes").catch(notThere)]);
  if (movedOn()) return;
  if (!doc) return dutyHome("Vi fant ikke loven i adressen.");
  if (!first) return dutyHome("Vi har ikke data om mulige plikter nå.");
  const D = dutyList, d = doc.data, name = docName(d.title, d.short_title), kind = kindOfId(id), asOf = (doc.build.law_data_as_of || {})[kind === "law" ? "laws" : "regulations"], stands = asOf ? "Slik teksten sto " + day(asOf.slice(0, 10)) : "Vi vet ikke hvilken dag teksten ble hentet";
  const rows = D.rowsOf(first.data, more ? more.data : [], name), whole = { publisher: "Lovdata", title: name, url: d.eli || "https://api.lovdata.no/", date: stands };
  // Some regulations have chapters or points and no sections. The number does not say where at Lovdata those stand, so their addresses are asked for; without one the row leads to the whole regulation.
  const own = new Map((sections ? sections.data : []).map(s => [s.id, lovdataAddresses(d, s).own])), left = sections && more ? D.unlisted(sections.data, rows) : null;   // without the second list a section it has would be told as left out
  const at = r => !r.number.startsWith("§") ? own.get(r.id) || d.eli || "https://api.lovdata.no/" : d.eli ? "https://lovdata.no/" + (kind === "law" ? "lov/" : "forskrift/") + id.split(":")[1] + "/" + r.number.replace(/\s/g, "") : "https://api.lovdata.no/";
  // What is adopted and has not begun yet stands first (issue #999), then the last change.
  const listed = [...rows.program, ...rows.ai].sort((a, b) => a.order - b.order), ahead = soon ? coming.facts(soon.data, listed, [whole], workbench.LABEL.fact) : [];
  // Every act of the last twelve months, from the notes under the listed sections (issue #1001): the header's last act alone can leave out a larger change.
  const noted = kind === "law" ? await Promise.all(listed.map(r => api("/sections/" + enc(r.id) + "/changes").catch(notThere))) : [];
  if (movedOn()) return;
  const last = changes ? D.changesOf(listed, changes.data, [whole]) : [], saidOf = new Set((changes ? changes.data : []).filter(c => last.some(l => l.rows.has(c.section_id))).map(c => c.act_id));
  const year = D.lastYearOf(listed, new Map(listed.map((r, i) => [r.id, noted[i] ? noted[i].data : []])), new Date().toLocaleDateString("sv-SE"), [whole], backgroundReport.standingOf, saidOf);
  const news = [...ahead, ...last, ...year], changeOf = r => news.filter(c => c.of.has(r.id)).map(c => c.of.get(r.id)).join(" ");
  const m = { changes: changes ? news : null, name, title: "Plikter i " + lowerFirst(name), kind, rows, hasMore: !!more, address: at, code: "", areas: [], figures: null, duties: null, lawSource: {},
    facts: [{ label: workbench.LABEL.fact, text: name + " har " + sectionReport.count(d.sections, "paragraf", "paragrafer") + " i dataene.", refs: [whole] }, ...news] };
  const quotes = ["ha nødvendige rutiner og prosedyrer", "avdekke og følge opp avvik og risiko for avvik"], rule = control && quotes.every(q => control.data.text.includes(q)) ? { label: workbench.LABEL.fact, text: "Kommunedirektøren skal etter kommuneloven § 25-1 blant annet «" + quotes[0] + "» og «" + quotes[1] + "».", refs: [{ publisher: "Lovdata", title: "Kommuneloven § 25-1", url: control.data.lovdata_url || "https://api.lovdata.no/", date: stands }] } : null;
  const affected = consequence.fold({ document: id, name: itOf(d)[0] }, { bare: true, words: "Hvis " + itOf(d)[0] + " endres: hvem påvirkes, og hva koster det?" });   // made once: the workbench draws its parts again
  const parts = ui => {
    const { field, ownPart, statement } = ui, now = () => new Date().toLocaleDateString("sv-SE"), progress = el("p", { role: "status", class: "wb-progress" }), followBox = el("div", {}), chapters = [];
    const told = () => { const t = D.tally(m, ui.s); progress.textContent = "Du har vurdert " + number(t.rows.length - t.left.length) + " av " + number(t.rows.length) + ". " + sectionReport.count(t.duty.length, "er en plikt", "er plikter") + " for dere."; for (const c of chapters) c(t); };
    // One section: the words that made it a possible duty, the whole section when asked for, and what the reader says it is.
    const card = r => {
      const box = el("div", { class: "wb-options wb-row" }), none = el("button", { type: "button", hidden: "" }, "Fjern vurderingen"), stale = el("p", { class: "note", hidden: "" }, "Ordene er endret etter at du vurderte paragrafen. Se på den igjen."), text = el("div", {});
      const draw = () => { const said = D.marksOf(ui.s).get(r.id); none.hidden = !said; stale.hidden = !D.changed(r, said); for (const input of box.querySelectorAll("input")) input.checked = !!said && said.verdict === input.value; };
      const set = verdict => { ui.s.marks = D.put(ui.s.marks, r.id, ...(verdict ? [verdict, now(), r.mark] : [])); draw(); told(); drawFollow(); ui.changed(verdict === "duty" ? "duty" : verdict === "more" ? "more" : verdict ? "out" : "left"); };
      box.append(...D.VERDICTS.map(([v, words]) => { const input = el("input", { type: "radio", name: "wb-v-" + workbench.slug(r.id), value: v }); input.addEventListener("change", () => set(v)); return el("label", { class: "wb-tick" }, input, words); }));
      none.addEventListener("click", () => { set(""); box.querySelector("input").focus(); });
      const whole = el("details", {}, el("summary", {}, "Les hele paragrafen"), text); let asked = false;
      whole.addEventListener("toggle", async () => { if (!whole.open || asked) return; asked = true; text.replaceChildren(el("p", { role: "status" }, "Henter teksten …")); try { text.replaceChildren(el("p", { style: "white-space:pre-line" }, (await api("/sections/" + enc(r.id))).data.text || "Teksten finnes ikke i dataene våre.")); } catch (error) { asked = false; text.replaceChildren(el("p", {}, "Vi fikk ikke hentet teksten. Lukk og åpne for å prøve igjen.")); } });
      ui.controls.push(draw);
      return el("article", { class: "wb-alt" }, el("h3", {}, r.heading), statement({ label: r.by ? workbench.LABEL.analysis : workbench.LABEL.duty, text: r.words.map(x => "«" + x + "»").join(" "), refs: [{ publisher: "Lovdata", title: name + " " + r.number, url: at(r), date: stands }] }, "p"), r.remarks ? el("p", { class: "soft" }, "Merk: " + r.remarks + ".") : null, changeOf(r) ? el("p", { class: "note" }, changeOf(r), news.map(c => c.rows.get(r.id)).filter(Boolean).map(announcementLink)) : null, whole, stale,
        el("fieldset", { class: "wb-choice" }, el("legend", {}, "Hva er " + r.number + " for dere?"), box, none));
    };
    const several = (list, title, open) => { const says = el("span", { class: "soft" }); chapters.push(t => { says.textContent = " " + number(list.filter(r => t.said.has(r.id)).length) + " av " + number(list.length) + " vurdert"; });
      return el("details", { class: "wb-layer", open: open || list.some(changeOf) ? "" : null }, el("summary", {}, el("strong", {}, title), says), list.map(card)); };
    // What follows of each duty: a kind of follow-up and, in the reader's own words, which.
    function drawFollow() {
      const duties = D.tally(m, ui.s).duty;
      followBox.replaceChildren(...(duties.length ? duties.map(r => { const f = D.followOf(ui.s).get(r.id) || { kind: "", text: "" }, key = workbench.slug(r.id), pick = el("select", { id: "wb-f-" + key }, el("option", { value: "" }, "Ikke bestemt"), D.FOLLOW.map(([v, words]) => el("option", { value: v, selected: f.kind === v ? "" : null }, words))), input = el("input", { type: "text", id: "wb-g-" + key, class: "wb-field", autocomplete: "off", value: f.text });
        const keep = () => { ui.s.follow = D.put(ui.s.follow, r.id, pick.value, input.value); ui.changed("duty"); }; pick.addEventListener("change", keep); input.addEventListener("input", keep);
        return el("article", { class: "wb-alt" }, el("h3", {}, r.heading), el("div", { class: "wb-ownpart", role: "group", "aria-label": "Oppfølging av " + r.number }, el("p", { class: "wb-p" }, el("label", { for: "wb-f-" + key }, "Hvordan skal " + r.number + " følges opp?"), pick), el("p", { class: "wb-p" }, el("label", { for: "wb-g-" + key }, "Hvilken rutine, rolle eller kontroll? (" + r.number + ")"), input))); })
        : [el("p", { class: "note" }, "Du har ikke merket noen paragrafer som plikt ennå.")]));
    }
    ui.controls.push(() => { drawFollow(); told(); });
    const groups = [...new Set(rows.program.map(r => r.chapter))].map(c => [c, rows.program.filter(r => r.chapter === c)]), byAi = sectionReport.byMaker(rows.ai.map(r => ({ ...r.source, row: r })));
    return [
      [el("p", {}, D.foundWords(rows.program, rows.ai) + " Ingen av dem er validert. Dere avgjør hvilke som er plikter for dere, og hvem som følger dem opp."), el("ul", { class: "wb-facts" }, [...news, ...m.facts.filter(f => !news.includes(f)), D.measured(m), D.checked(m)].map(f => statement(f))), affected, more ? null : el("p", { class: "note" }, "Vi har ikke data om det flere ordregler og KI har funnet. Listen er derfor kortere enn den kunne vært."), ownPart("merknad", field("Merknad til oversikten, for eksempel hvem den er laget for", () => ui.s.note, v => { ui.s.note = v; }, "saken"))],
      [el("p", {}, "Gå gjennom paragrafene. Si hva hver av dem er for dere. Ingenting er valgt på forhånd."), progress, rows.program.length ? groups.map(([c, list], i) => several(list, c, !i)) : el("p", {}, "Programmet har ikke funnet noen mulige plikter her. Det betyr ikke at det ikke finnes noen."),
        byAi.map(g => kiBlock("analysis", g.by, { about: "til flere mulige plikter" }, el("p", {}, "KI har lest paragrafene og mener at disse også kan legge en plikt på " + D.whom(rows.ai) + ". En annen modell har lest dem for seg og er enig. Noen er grensetilfeller. Hvor ofte KI har rett, er ikke målt."), several(g.rows.map(x => x.row), "Funnet av KI", false))),
        left && left.open.length + left.repealed ? el("details", { class: "more" }, el("summary", {}, "Paragrafer som ikke står på listen (" + number(left.open.length) + ")"),
          el("p", {}, "Verken programmet eller KI har pekt på disse. Det betyr ikke at de er uten plikter for dere. Les dem selv hvis dere er i tvil."),
          el("ul", { class: "list" }, left.open.map(s => el("li", {}, link("section/" + enc(s.id), sectionLabel(s.number, sectionOwnTitle(s.number, s.title)))))),
          left.repealed ? el("p", { class: "soft" }, "I tillegg er " + sectionReport.count(left.repealed, "paragraf", "paragrafer") + " opphevet.") : null) : null],
      [el("p", {}, "Velg hvordan hver plikt skal følges opp. Skriv en rolle, ikke navnet på en person."), rule ? el("ul", { class: "wb-facts" }, statement(rule)) : null, el("p", { class: "note" }, "KI har ikke skrevet forslag til oppfølging. Det må dere bestemme."), followBox]];
  };
  return workbench.bench({ key: "jurist." + id, m, areas: [], first: D.empty, parts, textOf: D.textOf, missingOf: D.missingOf, into: "kvalitetssystemet eller et regneark", pick: "", nameOf: () => m.title, visited: "Plikter: " + short(name, 24), bodies: [first, more, doc].filter(Boolean),
    heads: () => [el("p", {}, link("arbeidsbenk/jurist", "Velg en annen lov"), " · ", link("duties-doc/" + enc(id), "Listen i Forvaltningstvilling Norge")), el("p", { class: "overline" }, "Arbeidsbenk · Juss og internkontroll"), el("h1", { class: "small" }, "Hvilke av disse er plikter for dere?"), el("p", { class: "lead" }, name), el("p", { class: "wb-when" }, el("strong", {}, "Når: "), D.whenOf(news, kind))] });
}
