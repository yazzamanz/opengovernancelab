// ---- the decision sheet (issue #464): one decision, with "as today" and the other courses against the same points ----
// A language model wrote it before the build, and the gate ogl_publish.decisionsheet let it in; nothing is written here. The
// page has no score and no best course. It shows what nobody has assessed, and it says of every statement whether it is a
// fact from a source, an analysis or a proposal. A number in brackets leads to the source. People decide.
// [the point, its name in the table, the words for it in "Dette er ikke vurdert for et eneste valg: …"]
const POINTS = [["law", "Hva loven sier", "hva loven sier"], ["cost", "Hva det koster", "hva det koster"], ["staff", "Hva det betyr for ansatte", "hva det betyr for ansatte"], ["who_gains_who_loses", "Hvem vinner, og hvem taper", "hvem som vinner og taper"],
  ["risk", "Hva kan gå galt", "hva som kan gå galt"], ["can_be_undone", "Kan det gjøres om?", "om det kan gjøres om"]];
const POINT_NAME = Object.fromEntries(POINTS.map(([key, name]) => [key, name])), NOT_ASSESSED = "Ikke vurdert";
// The model's reading of a section (issue #465): what it demands, what it leaves open, how it must be done.
const LEGAL_ROOM = [["must", "Må", "Dette krever loven"], ["may", "Kan", "Her kan kommunen velge"], ["how", "Hvordan", "Slik skal det gjøres"], [null, "Les også", "Ingen har lest hva slags krav dette er"]];
const DECISION_OLD_DAYS = 90;
const coursesOf = sheet => [sheet.as_today, ...sheet.options];
const nobodyAssessed = sheet => POINTS.filter(([key]) => coursesOf(sheet).every(o => !o.points[key])).map(([, , words]) => words);
// How a claim of a sheet is said, with its numbers and its ground: the same on this page and on the one before the meeting (meeting.js).
function sheetWords(sheet) {
  const at = Object.fromEntries(sheet.facts.map((f, i) => [f.id, i + 1])), fact = id => sheet.facts[at[id] - 1];
  const named = f => f.publisher + ", " + f.title;
  // A section opens on its own page here, where the whole text stands; anything else opens at the publisher.
  const here = f => f.sections.length ? "#section/" + enc(f.sections[0].section_id) : null;
  const refs = ids => el("span", { class: "ki-refs" }, ids.map(id => [" ", here(fact(id)) ? el("a", { href: here(fact(id)), title: fact(id).statement, "aria-label": "Kilde " + at[id] + ": " + named(fact(id)) }, "[" + at[id] + "]") : kiSource(fact(id), at[id])]));
  const say = (s, tag = "p") => el(tag, {}, kiTag(s.kind), " ", s.text, refs(s.facts), proofs(s.facts, true));
  // The ground under a claim. Open under what the decision hangs on (who, when, why now); one press away in the table and under the headline.
  const proofs = (ids, open) => kiProofs(ids.map(id => [fact(id), here(fact(id))]), open);
  return { at, fact, named, here, refs, say, proofs };
}
function decisionSheet(sheet, today) {
  if (!kiMarked(sheet)) return null;   // the box draws nothing either; asked first, since the rest reads the row
  const { named, here, refs, say, proofs } = sheetWords(sheet);
  const courses = coursesOf(sheet), blank = () => el("span", { class: "notassessed" }, NOT_ASSESSED);
  // Where every cell of a row is of one kind, the kind stands once, by the row's name; else in each cell.
  const row = (name, cells) => { const kinds = [...new Set(cells.filter(Boolean).map(s => s.kind))], one = kinds.length === 1;
    return el("tr", {}, el("th", { scope: "row" }, name, one ? el("div", {}, kiTag(kinds[0])) : null),
      cells.map((s, i) => el("td", {}, el("div", { class: "course", "aria-hidden": "true" }, courses[i].title), s ? el("div", {}, one ? null : [kiTag(s.kind), " "], s.text, refs(s.facts), proofs(s.facts)) : blank()))); };
  // Which ground is the weakest is the model's reading, so the row is marked as that, also where the reason is that nobody has assessed it.
  const weakest = o => { const { point, why } = o.weakest_point; return why ? el("div", {}, el("strong", {}, POINT_NAME[point]), ": ", why.kind === "analyse" ? null : [kiTag(why.kind), " "], why.text, refs(why.facts), proofs(why.facts))
    : el("div", {}, "Ingen har vurdert " + POINTS.find(([key]) => key === point)[2] + "."); };
  const table = el("div", { class: "decide-wrap", tabindex: "0", role: "region", "aria-label": "Valgene side om side" }, el("table", { class: "decide" },
    el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Punkt"), courses.map((o, i) => el("th", { scope: "col" }, i ? el("div", {}, kiTag("forslag"), " ", el("span", { class: "soft" }, o.field)) : el("div", { class: "soft" }, "Ingen endring"), o.title)))),
    el("tbody", {}, row("Hva det går ut på", courses.map(o => o.what)), POINTS.map(([key, name]) => row(name, courses.map(o => o.points[key]))), row("Hva taler mot dette?", courses.map(o => o.against)),
      el("tr", {}, el("th", { scope: "row" }, "Det svakeste grunnlaget", el("div", {}, kiTag("analyse"))), courses.map(o => el("td", {}, el("div", { class: "course", "aria-hidden": "true" }, o.title), weakest(o)))))));
  const missing = nobodyAssessed(sheet), old = (Date.parse(today || new Date().toLocaleDateString("sv-SE")) - Date.parse(sheet.written_on)) / 864e5 > DECISION_OLD_DAYS;
  const sections = sheet.facts.flatMap(f => f.sections.map(s => ({ ...s, fact: f })));
  const room = LEGAL_ROOM.map(([role, name, under]) => ({ name, under, rows: sections.filter(s => (s.role || null) === role) })).filter(g => g.rows.length);
  const when = sheet.decide_by;
  return kiBlock("proposal", sheet, { id: "beslutning", about: "om " + sheet.question },
    old ? el("p", { class: "note" }, "Forslaget er mer enn tre måneder gammelt. Sjekk om noe har skjedd siden.") : null,
    el("p", { class: "lead ki-lead" }, sheet.headline.text, refs(sheet.headline.facts)), el("p", { class: "ki-under" }, kiTag(sheet.headline.kind)), proofs(sheet.headline.facts),
    el("dl", { class: "decide-who" }, el("div", {}, el("dt", {}, "Hvem avgjør"), el("dd", {}, sheet.who_decides ? [kiTag(sheet.who_decides.kind), " ", sheet.who_decides.text, refs(sheet.who_decides.facts), proofs(sheet.who_decides.facts, true)] : "Vi vet ikke hvem som avgjør.")),
      el("div", {}, el("dt", {}, "Når"), el("dd", {}, when ? [when.date ? el("strong", {}, "Innen " + day(when.date) + ". ") : null, kiTag(when.statement.kind), " ", when.statement.text, refs(when.statement.facts), proofs(when.statement.facts, true)] : "Ingen av kildene oppgir en frist."))),
    el("h2", {}, "Hvorfor nå"), el("ul", { class: "ki-points" }, sheet.why_now.map(s => say(s, "li"))),
    el("h2", {}, "Valgene side om side"),
    missing.length ? el("p", { class: "decide-missing" }, el("strong", {}, "Dette er ikke vurdert for et eneste valg: " + missing.join(", og ") + "."), " Finn ut av det før dere velger.") : null, table,
    room.length ? [el("h2", {}, "Hva loven krever, og hva dere kan velge"), el("p", { class: "soft" }, "KI har lest hva slags krav hver paragraf er. ", notReviewed(), " Siden sier ikke at et valg er lovlig eller ulovlig. Den viser hvilke paragrafer dere må lese."),
      el("div", { class: "legalroom" }, room.map(g => el("section", {}, el("h3", {}, g.name), el("p", { class: "soft" }, g.under), el("ul", { class: "list" }, g.rows.map(s => el("li", {}, link("section/" + enc(s.section_id), s.fact.title),
        el("div", {}, s.fact.statement), s.in_force_note ? el("div", { class: "soft" }, s.in_force_note) : null, s.quote ? el("blockquote", { class: "quote soft" }, "Fra loven: «" + (/^\p{Lu}/u.test(s.quote) ? "" : "… ") + s.quote + (/[.!?]$/.test(s.quote) ? "" : " …") + "»") : null))))))] : null,
    el("h2", {}, "Det vi ikke vet"), el("p", { class: "ki-under" }, kiTag("analyse"), " Dette mener KI mangler, og hva svaret kan endre."), el("ul", { class: "list" }, sheet.unknowns.map(u => el("li", {}, u.unknown, el("div", { class: "soft" }, "Kan endre: " + u.would_change)))),
    el("details", { class: "more" }, el("summary", {}, "Kildene (" + number(sheet.facts.length) + ")"), el("ol", { class: "ki-facts" }, sheet.facts.map(f => el("li", {}, f.statement, " ", here(f) ? el("a", { href: here(f) }, named(f)) : outside(f.url, named(f)), f.read_on ? " (lest " + day(f.read_on) + ")" : "", kiExact(f))))),
    el("p", { class: "soft" }, "«Gjengitt av KI» er det kilden sier, med KI-ens ord. Analyser og forslag er KI-ens egne. Tallene i hakeparentes er lenker til kilden. Et sitat viser hva kilden sier, ikke at KI har forstått den riktig. Dere vurderer og bestemmer."), reviewIt());
}
// The note, in the order KS advises for a case paper: background, courses, consequences, what is not known, sources, and the
// proposed decision, which stays empty for the person who writes it. Every line says whether it is a fact or KI's.
function decisionNote(sheet) {
  const at = Object.fromEntries(sheet.facts.map((f, i) => [f.id, i + 1])), courses = coursesOf(sheet);
  const say = s => s ? "[" + KI_STATEMENTS[s.kind] + "] " + s.text + s.facts.map(id => " [" + at[id] + "]").join("") : NOT_ASSESSED + ".";
  return ["## Bakgrunn", say(sheet.headline), ...sheet.why_now.map(say), "Hvem avgjør: " + (sheet.who_decides ? say(sheet.who_decides) : "Vi vet ikke."), "Når: " + (sheet.decide_by ? (sheet.decide_by.date ? "innen " + day(sheet.decide_by.date) + ". " : "") + say(sheet.decide_by.statement) : "Ingen av kildene oppgir en frist."),
    "## Alternativer", ...courses.map((o, i) => (i ? i + ". " : "") + o.title + ": " + say(o.what)),
    ...[...POINTS.map(([key, name]) => [name, o => o.points[key]]), ["Hva taler mot dette?", o => o.against]].flatMap(([name, of]) => ["## Konsekvenser: " + name, ...courses.map(o => o.title + ": " + say(of(o)))]),
    "## Det vi ikke vet", ...sheet.unknowns.map(u => "[" + KI_STATEMENTS.analyse + "] " + u.unknown + " Kan endre: " + u.would_change),
    "## Kilder", ...(sheet.facts.some(f => (f.passages || []).length) ? ["Et sitat viser hva kilden sier, ikke at KI har forstått den riktig."] : []), ...sheet.facts.map((f, i) => "[" + (i + 1) + "] " + f.statement + " " + f.publisher + ", " + f.title + (f.url ? ". " + f.url : "") + ((f.passages || []).length ? " Kilden sier: " + f.passages.map(p => "«" + p + "»").join(" ") : "")),
    "## Forslag til vedtak", "(Skrives av den som har saken.)"].join("\n");
}
// A sheet the gate took out (reasons are its codes): the reader is told why it is gone, and is not left with an old answer.
function takenOut(gone) {
  const has = begins => gone.reasons.some(x => begins.test(x));
  const why = [has(/^section/) ? "en paragraf det bygger på" : null, has(/^figure/) ? "et tall det bygger på" : null].filter(Boolean);
  return why.length ? why.join(" og ") + ", er endret eller mangler i dataene nå" : "det ikke lenger stemmer med dataene";
}
const leftOutOf = body => (body && body.page && body.page.left_out) || [];
async function decisionView(id) {
  const body = await api("/decision-sheets").catch(notThere), sheet = body ? body.data.find(s => s.id === id) : null;   // a request that was lost is told as that, by the page itself
  const gone = sheet ? null : leftOutOf(body).find(x => x.id === id);
  if (gone) { visit("Forslag tatt bort");
    show(trailBar(), el("h1", { class: "small" }, "Dette forslaget er tatt bort"), el("p", {}, "KI skrev et forslag her. Vi har tatt det bort fordi " + takenOut(gone) + ". Det må skrives på nytt før det kan brukes."),
      gone.question ? el("p", {}, "Spørsmålet var: " + gone.question, " ", el("span", { class: "soft" }, gone.mark)) : null, keptOf(id) ? keptBlock(id, null, gone.now) : null,
      gone.region_code ? el("p", {}, link("kommune/" + enc(gone.region_code), "Gå til kommunen")) : null);
    foot(body); return; }
  if (!sheet) {   // none has been written, or not this one: said as that, and nothing stands in its place
    show(trailBar(), el("h1", { class: "small" }, body && body.data.length ? "Vi fant ikke dette forslaget" : "Ingen forslag er skrevet ennå"),
      el("p", {}, body && body.data.length ? "Adressen kan være feil, eller forslaget kan være tatt bort." : "Her kommer valg satt opp mot hverandre for beslutninger en kommune må ta. Vi viser ingenting før et forslag er skrevet og har gått gjennom kontrollen vår."),
      keptOf(id) ? keptBlock(id, null, null) : null, el("p", {}, link("kommune", "Finn kommunen din")));
    foot(body); return; }
  const drawn = decisionSheet(sheet);
  if (!drawn) throw new Error("Beslutningen mangler merkingen den skal ha, og vises derfor ikke");
  visit(short(sheet.question, 30));
  show(trailBar(), el("p", {}, el("span", { class: "tag" }, KI_KINDS.proposal), notReviewed()), el("p", { class: "overline" }, "En beslutning å ta"), el("h1", { class: "small" }, sheet.question),
    sheet.region_code ? el("p", {}, link("kommune/" + enc(sheet.region_code), "Tilbake til kommunen"), sheet.service_area_id ? [" · ", link("service-area-kommune/" + enc(sheet.service_area_id) + "/" + enc(sheet.region_code), "Tallene bak, år for år")] : null) : null,
    sheet.region_code ? el("p", { class: "not-in-note" }, el("a", { class: "open", href: "#" + workbench.address(sheet.region_code, sheet.id) }, "Lag saken"), " ", el("span", { class: "soft" }, "Du får en tekst med de samme valgene, som du kan skrive videre på.")) : null,
    sheet.region_code ? el("p", { class: "not-in-note" }, link(meetingAddress(sheet), "Før møtet"), " ", el("span", { class: "soft" }, "For deg som skal stemme: spørsmål å ta med, og hva du kan gjøre.")) : null,
    el("div", { "data-short": decisionNote(sheet), "data-short-end": sheet.mark }, drawn), keptBlock(id, sheet, groundsOf(sheet)), caveats(body));
  foot(body);
}
// The matters of a kommune, each once (issue #584): those with a comparison first, then those of the summary that no comparison is about.
const sheetsOf = (body, code) => body && body.data ? body.data.filter(s => s.region_code === code && kiMarked(s)) : [];
const mattersOf = (decisions, sheets) => [...sheets.map(sheet => ({ sheet, title: sheet.question })), ...decisions.filter(d => !sheets.some(s => s.instead_of === d.title)).map(d => ({ decision: d, title: d.title }))];
// One matter with a comparison, as it stands in the list: what is going on, whose words it is, and the two ways on.
const sheetMatterIn = s => [el("div", { class: "ki-say" }, kiTag(s.headline.kind), " ", s.headline.text), el("p", { class: "soft" }, s.mark)];
// Where it leads stands outside the fold, so that a reader sees there is a comparison without opening anything (issue #667).
const sheetWays = s => [el("p", { class: "ki-ways not-in-note" }, el("a", { class: "open", href: "#decision/" + enc(s.id) }, "Sammenlign " + number(coursesOf(s).length) + " valg"), " ", link(workbench.address(s.region_code, s.id), "Lag saken"), " · ", link(meetingAddress(s), "Før møtet")), keptLine(s.id)];
// On a kommune's page: the decisions there are sheets for, each with what is going on and the way to the courses.
function decisionsFor(body, code, listed) {   // listed: the summary above has them in its list already
  if (body && body.failed) return [notFetched("forslagene til beslutninger", () => route())];
  const mine = listed ? [] : sheetsOf(body, code);
  const gone = leftOutOf(body).filter(x => x.region_code === code).map(x => el("p", { class: "soft" }, "Et forslag fra KI til en beslutning her er tatt bort, fordi " + takenOut(x) + ".", keptOf(x.id) ? [" ", link("decision/" + enc(x.id), "Se valget dere lagret")] : null));
  return [...mine.map(s => kiBlock("proposal", s, { about: "om " + s.question }, el("h2", {}, link("decision/" + enc(s.id), s.question)), el("p", {}, kiTag(s.headline.kind), " ", s.headline.text), kiGrounds(s, s.headline.facts),
    el("p", {}, number(coursesOf(s).length) + " valg side om side, også «Som i dag». ", link("decision/" + enc(s.id), "Se valgene")), keptLine(s.id))), ...gone];
}
