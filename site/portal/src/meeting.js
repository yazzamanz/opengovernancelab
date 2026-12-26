// ---- before the meeting (issue #585): one matter for the one who is to vote on it, at most two pages on paper ----
// Nothing about the matter is written here. The words, the facts and the numbers of the sources are those of the decision sheet, so the member
// and the kommunedirektør read the same. The questions are what the sheet itself says is not known, and what its table has not assessed. What a
// member can do is a language model's text from the Local Government Act (/v1/meeting-steps), with the law's own sentence beside each step.
const MOST_QUESTIONS = 5;
const STEPS_FOR = "Dette gjelder deg som sitter i kommunestyret. Kommunen kan ha egne regler i tillegg.";
const MEETING_WHEN = { before: "Før møtet", during: "I møtet", after: "Etter møtet" };
const meetingAddress = sheet => "formotet/" + enc(sheet.id);
// What the table leaves open, point by point: the empty cells as they stand, not a view of AI's.
const gapsOf = sheet => POINTS.map(([key, name]) => ({ name, all: coursesOf(sheet).every(o => !o.points[key]), titles: coursesOf(sheet).filter(o => !o.points[key]).map(o => "«" + o.title + "»") })).filter(g => g.titles.length)
  .map(g => g.name + (g.all ? ": ikke vurdert for noen av valgene." : ": ikke vurdert for " + (g.titles.length > 1 ? g.titles.slice(0, -1).join(", ") + " og " : "") + g.titles[g.titles.length - 1] + "."));
function questionsOf(sheet) {
  const gaps = gapsOf(sheet);
  return { asked: sheet.unknowns.slice(0, MOST_QUESTIONS - (gaps.length ? 1 : 0)), gaps };
}
// What the kommune itself has said or decided, as the sheet holds it. The publisher tells: a name like "Kárášjohka - Karasjok" has two parts.
const saidInKommune = (sheet, name) => sheet.facts.filter(f => f.from === "source" && (name || "").split(" - ").some(part => part && f.publisher.includes(part + " kommune")));
// The facts by the source they come from, in the order they are met: one table of SSB's is named once, with all its numbers.
const sourcesOf = sheet => [...sheet.facts.reduce((by, f) => { const key = [f.publisher, f.title, f.url].join("|"); return by.set(key, [...(by.get(key) || []), f]); }, new Map()).values()];
const withRole = (sheet, ...roles) => sheet.facts.filter(f => f.sections.some(s => roles.includes(s.role)));
function meetingSheet(sheet, name) {
  if (!kiMarked(sheet)) return null;
  const { at, here, refs, proofs } = sheetWords(sheet), say = s => [kiTag(s.kind), " ", s.text, refs(s.facts), proofs(s.facts)], courses = coursesOf(sheet), { asked, gaps } = questionsOf(sheet), when = sheet.decide_by;
  const bound = withRole(sheet, "must", "how"), open = withRole(sheet, "may").filter(f => !bound.includes(f)), said = saidInKommune(sheet, name);
  const rows = facts => el("ul", { class: "ki-points" }, facts.map(f => el("li", {}, f.statement, refs([f.id]), proofs([f.id]))));
  return kiBlock("proposal", sheet, { id: "saken", about: "om " + sheet.question },
    el("h2", {}, "Dette skal avgjøres"), el("p", { class: "lead ki-lead" }, sheet.headline.text, refs(sheet.headline.facts)), el("p", { class: "ki-under" }, kiTag(sheet.headline.kind)), proofs(sheet.headline.facts),
    sheet.who_decides ? el("div", { class: "ki-say" }, say(sheet.who_decides)) : el("p", {}, "Vi vet ikke hvem som avgjør."), when ? el("div", { class: "ki-say" }, when.date ? el("strong", {}, "Innen " + day(when.date) + ". ") : null, say(when.statement)) : el("p", {}, "Ingen av kildene oppgir en frist."),
    el("h3", {}, "Valgene"), el("ol", { class: "meet-courses" }, courses.map(o => el("li", {}, o.title))), el("p", { class: "not-in-note" }, link("decision/" + enc(sheet.id), "Sammenlign valgene side om side")),
    el("h2", {}, "Spørsmål å ta med"), el("p", { class: "ki-under" }, kiTag("analyse"), " Dette mener KI mangler. Be om svar før dere stemmer."),
    el("ol", { class: "meet-ask" }, asked.map(u => el("li", {}, el("strong", {}, u.unknown), el("div", { class: "soft" }, "Kan endre: " + u.would_change))),
      gaps.length ? el("li", {}, el("strong", {}, "Dette er ikke vurdert her."), el("ul", {}, gaps.map(words => el("li", {}, words)))) : null),
    el("h2", {}, "Hva er åpent for dere?"), el("p", { class: "soft" }, "KI har lest hva slags krav hver paragraf er. Siden sier ikke at et valg er lovlig eller ulovlig."),
    open.length ? [el("h3", {}, "Her kan kommunen velge"), rows(open)] : el("p", {}, "Paragrafene i denne saken peker ikke ut noe kommunen kan velge. Valgene står over."),
    said.length ? [el("h3", {}, "Dette har kommunen sagt eller vedtatt"), el("p", { class: "soft" }, "Det binder dere ikke alltid. Spør hvem som har bestemt det, og om det er vedtatt."), rows(said)] : null,
    bound.length ? el("details", { class: "more opens-in-print" }, el("summary", {}, "Dette krever loven (" + number(bound.length) + ")"), el("h3", { class: "only-print" }, "Dette krever loven"), rows(bound)) : null,
    el("details", { class: "more opens-in-print" }, el("summary", {}, "Kildene (" + number(sheet.facts.length) + ")"), el("h3", { class: "only-print" }, "Kildene"), el("ul", { class: "meet-sources" }, sourcesOf(sheet).map(([f, ...more]) => el("li", {}, [f, ...more].map(x => "[" + at[x.id] + "] ").join(""), here(f) ? el("a", { href: here(f) }, f.publisher + ", " + f.title) : outside(f.url, f.publisher + ", " + f.title), f.read_on ? " (lest " + day(f.read_on) + ")" : "", el("span", { class: "only-print" }, " " + (f.url || "").replace(/^https:\/\/(www\.)?/, "")))))),
    reviewIt());
}
function meetingSteps(rows) {
  const mine = (rows || []).filter(kiMarked);
  if (!mine.length) return null;
  const section = s => link("section/" + enc(s.section_id), (s.document_short_title || s.document_title) + " " + sectionLabel(s.section_number, s.section_title));
  return kiBlock("answer", mine[0], { id: "kan-gjore", about: "om hva du kan gjøre" }, el("h2", {}, "Dette kan du gjøre, og når"), el("p", { class: "soft" }, STEPS_FOR),
    mine.map(r => [el("h3", {}, MEETING_WHEN[r.id]), el("ul", { class: "ki-points" }, r.steps.map(s => el("li", {}, s.text,
      el("details", { class: "proof-fold not-in-note" }, el("summary", {}, "Se hva loven sier"), el("ul", { class: "proof" }, s.sections.map(x => el("li", {}, el("strong", { class: "proof-mark proof-law" }, PROOF.law), ": ", quoted(x.quote), " ", section(x), ".")))),
      el("span", { class: "only-print" }, " (" + [...new Set(s.sections.map(x => "kommuneloven § " + x.section_number))].join(", ") + ")"))))]));
}
// The note to copy, in the order of the page. Every line says whether it is a fact or AI's.
function meetingNote(sheet, name, steps) {
  const at = Object.fromEntries(sheet.facts.map((f, i) => [f.id, i + 1])), { asked, gaps } = questionsOf(sheet), marks = f => " [" + at[f.id] + "]";
  const say = s => "[" + KI_STATEMENTS[s.kind] + "] " + s.text + s.facts.map(id => " [" + at[id] + "]").join(""), rows = facts => facts.map(f => "[" + PROOF.told + "] " + f.statement + marks(f));
  const bound = withRole(sheet, "must", "how"), open = withRole(sheet, "may").filter(f => !bound.includes(f)), can = (steps || []).filter(kiMarked);
  return ["## Dette skal avgjøres", "[" + KI_STATEMENTS.forslag + "] " + sheet.question, say(sheet.headline), sheet.who_decides ? say(sheet.who_decides) : "Vi vet ikke hvem som avgjør.", sheet.decide_by ? (sheet.decide_by.date ? "Innen " + day(sheet.decide_by.date) + ". " : "") + say(sheet.decide_by.statement) : "Ingen av kildene oppgir en frist.", "[" + KI_STATEMENTS.forslag + "] Valgene: " + coursesOf(sheet).map(o => o.title).join("; ") + ".",
    "## Spørsmål å ta med", ...asked.map(u => "[" + KI_STATEMENTS.analyse + "] " + u.unknown + " Kan endre: " + u.would_change), ...gaps,
    "## Her kan kommunen velge", ...rows(open), "## Dette har kommunen sagt eller vedtatt", ...rows(saidInKommune(sheet, name)), "## Dette krever loven", ...rows(bound),
    ...(can.length ? ["## Dette kan du gjøre, og når", STEPS_FOR] : []), ...can.flatMap(r => ["## " + (r.id === "before" ? "Dette kan du gjøre før møtet" : r.id === "during" ? "Dette kan du gjøre i møtet" : "Dette kan du gjøre etter møtet"), ...r.steps.map(s => "[Svar fra KI] " + s.text + " (" + [...new Set(s.sections.map(x => "kommuneloven § " + x.section_number))].join(", ") + ")")]),
    "## Kilder", ...sourcesOf(sheet).map(([f, ...more]) => [f, ...more].map(x => "[" + at[x.id] + "] ").join("") + f.publisher + ", " + f.title + (f.url ? ". " + f.url : ""))].join("\n");
}
// With no matter in the address: the matters there is a page for, the reader's own kommune first.
async function meetingList() {
  const [body, all] = await Promise.all([api("/decision-sheets").catch(notThere), api("/kommuner").catch(notThere)]), home = mineKommune();
  const sheets = (body ? body.data : []).filter(s => s.region_code && kiMarked(s)), name = Object.fromEntries((all ? all.data : []).map(k => [k.region_code, k.region_name]));
  const one = s => el("li", {}, link(meetingAddress(s), s.question), el("div", { class: "soft" }, name[s.region_code] || "")), own = home ? sheets.filter(s => s.region_code === home.code) : [], others = sheets.filter(s => !own.includes(s));
  show(el("p", { class: "overline" }, "For deg som er folkevalgt"), el("h1", { class: "small" }, "Før møtet"), el("p", { class: "lead" }, "Få saken kort, spørsmål å ta med, og hva du kan gjøre i møtet."),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Sjekk saken du har fått"), el("p", {}, "Gå gjennom sakspapirene med seks spørsmål, og få en tekst med det du vil spørre om. Det virker i alle kommuner."), el("p", { class: "go" }, link(caseAt(home ? home.code : ""), "Sjekk saken" + (home && home.name ? " i " + home.name : "")))),
    !sheets.length ? el("p", {}, "Ingen saker er skrevet ennå.") : null,
    home && sheets.length ? el("section", { class: "group" }, el("h2", { class: "small" }, home.name), own.length ? el("ul", { class: "list" }, own.map(one)) : el("p", {}, "Vi har ingen sak for " + home.name + " ennå. ", link("kommune/" + enc(home.code), "Se hva som er på vei i kommunen"))) : null,
    others.length ? el("section", { class: "group" }, el("h2", { class: "small" }, home ? "Saker i andre kommuner" : "Velg en sak"), el("ul", { class: "list" }, others.map(one))) : null,
    el("p", { class: "soft" }, "Sakene er forslag fra KI. ", notReviewed()));
  foot(...[body, all].filter(Boolean));
}
async function meetingView(id) {
  if (!id) return meetingList();
  const [body, all, can] = await Promise.all([api("/decision-sheets").catch(notThere), api("/kommuner").catch(notThere), api("/meeting-steps").catch(notThere)]);
  const sheet = body ? body.data.find(s => s.id === id && kiMarked(s)) : null;
  if (!sheet) {
    const gone = leftOutOf(body).find(x => x.id === id);
    show(el("h1", { class: "small" }, gone ? "Denne saken er tatt bort" : "Vi fant ikke denne saken"), el("p", {}, gone ? "KI skrev den. Vi har tatt den bort fordi " + takenOut(gone) + "." : "Adressen kan være feil, eller saken kan være tatt bort."), el("p", {}, link("formotet", "Se sakene vi har")));
    foot(...[body].filter(Boolean)); return;
  }
  const kommune = all ? all.data.find(k => k.region_code === sheet.region_code) : null, name = kommune ? kommune.region_name : "", steps = can ? can.data : null;
  visit("Før møtet: " + short(sheet.question, 24));
  show(trailBar(), el("p", { class: "overline" }, "Før møtet" + (name ? " · " + name : "")), el("h1", { class: "small" }, sheet.question),
    el("p", { class: "not-in-note" }, el("button", { type: "button", onclick: () => window.print() }, "Skriv ut"), " ", sheet.region_code ? link("kommune/" + enc(sheet.region_code), "Tilbake til kommunen") : null),
    el("div", { "data-short": meetingNote(sheet, name, steps), "data-short-end": sheet.mark }, meetingSheet(sheet, name)),
    meetingSteps(steps) || el("p", { class: "note" }, "Teksten om hva du kan gjøre i møtet, er ikke med akkurat nå."), caveats(body), can ? caveats(can) : null);
  foot(...[body, can].filter(Boolean));
}
