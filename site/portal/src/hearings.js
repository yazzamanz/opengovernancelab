// ---- what a reader can answer now (issues #121 and #162): Stortinget's committee hearings and the ministries' consultations ----
// Open or closed is worked out here, against the reader's own clock: the build is older than the page view, and Stortinget's own
// word for the state is not always kept up to date.
// A ministry's deadline is a day without an hour, and the consultation is open until that day is over in Norway.
const hearingEnd = h => h.input_deadline || h.start || h.deadline || null;
const endIsOver = (end, now) => end.length === 10 ? end < osloDay(now) : Date.parse(end) < now;
const hearingOpen = (h, now) => !h.cancelled && !!hearingEnd(h) && !endIsOver(hearingEnd(h), now);
// An oral hearing's deadline for asking to take part often comes before the one for written input. Open and closed go by the last one
// (hearingEnd); the order and "the first deadline" go by the nearest that is still ahead.
const timeOf = end => Date.parse(end.length === 10 ? end + "T23:59:59+01:00" : end);
const asksFirst = (h, now) => !!h.cases && !h.written && !!h.request_deadline && Date.parse(h.request_deadline) >= now && Date.parse(h.request_deadline) < timeOf(hearingEnd(h));
const nextDeadline = (h, now) => asksFirst(h, now) ? h.request_deadline : hearingEnd(h);
const forAsking = (h, now) => asksFirst(h, now) ? " for å be om å delta i en muntlig høring" : "";
const byDeadline = (rows, now) => [...rows].sort((x, y) => timeOf(nextDeadline(x, now)) - timeOf(nextDeadline(y, now)));
// Stortinget's hearings and the ministries' consultations that are open, in one list with the nearest deadline first.
const openOnes = (d, now) => byDeadline([...d.storting_hearings, ...(d.ministry_consultations || [])].filter(h => hearingOpen(h, now)), now);
const undated = d => (d.ministry_consultations || []).filter(c => !c.deadline);   // the feed gives no deadline
const hearingTitle = h => h.cases ? h.cases[0].title : h.title;
const osloDay = now => new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Oslo" }).format(new Date(now));
const daysBetween = (from, to) => Math.round((Date.parse(to.slice(0, 10)) - Date.parse(from)) / 864e5);
const daysLeft = (when, now) => { const n = daysBetween(osloDay(now), when); return n <= 0 ? "i dag" : n === 1 ? "i morgen" : "om " + number(n) + " dager"; };
const dayAndHour = when => { const m = /T(\d{2}):(\d{2})/.exec(when || ""); return day(when) + (m && m[1] + m[2] !== "0000" ? " kl. " + m[1] + "." + m[2] : ""); };
const hearingCount = n => number(n) + (n === 1 ? " høring" : " høringer");
// The KOSTRA functions of a service word, from SSB's own list (issue #1164); null in a build without the list, which says nothing either way.
const functionsOf = s => !s.kostra_functions ? null : !s.kostra_functions.length ? " (ingen KOSTRA-funksjon i SSBs liste)"
  : " (" + (s.kostra_functions.length === 1 ? "KOSTRA-funksjon " : "KOSTRA-funksjonene ") + s.kostra_functions.map(f => f.code + " «" + f.label + "»").join(", ") + " i SSBs liste)";
// The acts a row names are laws, central regulations (issue #1272) or both: what to call them in a sentence, and the one to ask about.
const isRegulation = l => l.document_id.startsWith("forskrift:");
const actsWord = laws => laws.every(isRegulation) ? ["Forskrifter", laws.length === 1 ? "forskriften" : "en av dem"] : laws.some(isRegulation) ? ["Lover og forskrifter", "en av dem"] : ["Lover", laws.length === 1 ? "loven" : "en av dem"];
// Why a row is tied to no law or regulation (untied_because, issue #1272): our own reading of the title, which ties nothing.
const UNTIED = {
  name_fits_several: "navnet i tittelen passer på flere lover eller forskrifter, så vi har ikke valgt én",
  new_act: "høringen gjelder en ny lov eller forskrift",
  eu_act: "høringen gjelder en rettsakt fra EU eller EØS",
  act_not_found: "tittelen nevner en lov eller forskrift med et navn vi ikke finner i lovene og de sentrale forskriftene",
  body_of_law: "tittelen nevner et regelverk eller et rettsområde, ikke én lov eller forskrift",
  report: "høringen gjelder en utredning, rapport, strategi eller plan",
  no_act_named: "tittelen nevner ingen lov eller forskrift",
};
// How many of the ministries' consultations are tied to no law or regulation, and why. They are in the lists all the same.
function untiedCount(sent) {
  const untied = (sent || []).filter(c => c.untied_because);
  if (!untied.length) return null;
  const by = Object.keys(UNTIED).map(k => [k, untied.filter(c => c.untied_because === k).length]).filter(([, n]) => n).sort((a, b) => b[1] - a[1]);
  return el("p", { class: "soft" }, number(untied.length) + " av " + number(sent.length) + " høringer fra departementene er ikke koblet til en lov eller forskrift, men står likevel i listene. Grunnen, slik vi leser tittelen: ",
    by.map(([k, n], i) => [i ? "; " : "", number(n) + ": " + UNTIED[k]]), ". ", notReviewed());
}
// Why a row is marked, in the words the mark rests on. It is the project's own reading and says so beside every row.
function kommuneSigns(h) {
  const parts = [];
  if (h.kommune_words.length) parts.push(["teksten nevner ", h.kommune_words.map(w => "«" + w + "»").join(", ")]);
  for (const s of h.service_words) parts.push(["«" + s.word + "» kan høre til tjenesten ", link("service-type/" + enc(s.service_type_id), s.label), functionsOf(s)]);
  const laws = h.laws.map(l => [link("document/" + enc(l.document_id), l.as_written),
    l.duty_sections ? [" (", link("duties-doc/" + enc(l.document_id), number(l.duty_sections) + (l.duty_sections === 1 ? " mulig kommuneplikt" : " mulige kommuneplikter")), ")"] : null]);
  const list = laws.length ? [el("div", { class: "soft" }, actsWord(h.laws)[0] + " teksten nevner: ", laws.map((l, i) => [i ? ", " : "", l]), ".", h.may_concern_kommuner ? null : [" ", notReviewed()]),
    el("div", { class: "soft not-in-note" }, "Hvem påvirkes, og hva koster tjenestene, hvis " + actsWord(h.laws)[1] + " endres? ", h.laws.map((l, i) => [i ? ", " : "", link("konsekvens/" + enc(l.document_id), l.as_written)]))]
    : h.untied_because ? el("div", { class: "soft" }, "Ikke koblet til en lov eller forskrift: " + UNTIED[h.untied_because] + ".", h.may_concern_kommuner ? null : [" ", notReviewed()]) : null;
  if (!h.may_concern_kommuner) return list;
  const cited = h.cited_by || [];   // the summaries of kommuner that take this consultation up: AI made the link, and the row says so
  if (cited.length) parts.push(["KI har tatt den med i oppsummeringen av ", cited.slice(0, 3).map((c, i) => [i ? (i === Math.min(cited.length, 3) - 1 && cited.length <= 3 ? " og " : ", ") : "", link("kommune/" + enc(c.region_code), c.kommune || c.region_code)]),
    cited.length > 3 ? " og " + number(cited.length - 3) + (cited.length === 4 ? " kommune til" : " kommuner til") : null, " (" + [...new Set(cited.map(kiMade))].join("; ") + ")"]);
  return [el("div", { class: "soft" }, el("strong", {}, "Kan angå kommuner"), " ", notReviewed(), " ",
    parts.length ? [parts.map((p, i) => [i ? "; " : "", p]), ".", h.service_words.length ? " Tjenestelisten er skrevet av KI (" + aiWrote(h.service_words) + ")." : null] : "teksten nevner en lov med mange mulige kommuneplikter."), list];
}
// What the date in the first mark is. An oral hearing has two deadlines, and Stortinget's own page shows the one for asking to take part.
function hearingDate(h, open) {
  if (!hearingEnd(h)) return "ingen frist oppgitt";
  const what = h.written || !h.cases ? ["Frist ", "Fristen var "] : h.input_deadline ? ["Frist for skriftlig innspill ", "Fristen for skriftlig innspill var "] : ["Holdes ", "Holdt "];
  return what[open ? 0 : 1] + dayAndHour(hearingEnd(h));
}
// The deadline for asking to take part, as a mark of its own while it is ahead.
const requestTag = (h, now) => hearingOpen(h, now) && !h.written && h.request_deadline && Date.parse(h.request_deadline) >= now
  ? el("span", { class: "tag strong" }, "Be om å delta innen " + dayAndHour(h.request_deadline) + " (" + daysLeft(h.request_deadline, now) + ")") : null;
function stortingItem(h, now, more) {   // more: what a page adds of its own to the row
  const open = hearingOpen(h, now), first = h.cases[0];
  return el("li", {}, requestTag(h, now), el("span", { class: "tag" + (open ? " strong" : "") }, h.cancelled ? "avlyst" : hearingDate(h, open)),
    open ? el("span", { class: "tag" }, daysLeft(hearingEnd(h), now)) : null, " ", outside(h.url, first.title),
    h.cases.slice(1).map(c => el("div", {}, "og: ", c.title)),
    el("div", { class: "soft" }, h.committee, " · ", h.written ? "skriftlig innspill" : ["muntlig høring", h.start ? " " + day(h.start) : "", open && h.request_deadline && Date.parse(h.request_deadline) < now ? ", fristen for å be om å delta var " + dayAndHour(h.request_deadline) : ""],
      h.cases.filter(c => c.url && c.reference).map(c => [" · ", outside(c.url, c.reference)])),
    kommuneSigns(h), more, open ? answerIt(h) : null);
}
const answerIt = h => el("p", { class: "not-in-note" }, el("a", { href: "#arbeidsbenk/horing/" + enc(h.id), "aria-label": "Lag et svar: " + hearingTitle(h) }, "Lag et svar"));   // the workbench, workbench_hearing.js
function ministryItem(c, now, more) {
  const open = hearingOpen(c, now);
  return el("li", {}, el("span", { class: "tag" + (open ? " strong" : "") }, c.deadline ? hearingDate(c, open) : "Lagt ut " + day(c.published)), open ? el("span", { class: "tag" }, daysLeft(c.deadline, now)) : null, " ", outside(c.url, c.title),
    c.ministry ? el("div", { class: "soft" }, c.ministry, " · sendt ut " + day(c.published)) : null, c.summary ? el("div", {}, c.summary) : null, kommuneSigns(c), more, open || !c.deadline ? answerIt(c) : null);
}
const hearingItem = (h, now, more) => h.cases ? stortingItem(h, now, more) : ministryItem(h, now, more);
const UNDATED = "Kilden oppgir ikke fristen. Den står på høringens egen side hos regjeringen.no. Noen av fristene kan ha gått ut.";
// How many are open and where, in one sentence. `ending` is what the rows have in common, such as "som kan angå kommuner".
function openWords(open, sent, ending = "") {
  const storting = open.filter(h => h.cases).length, ministries = open.length - storting, after = " med åpen frist" + ending + ".";
  if (!open.length) return "Vi fant ingen høringer i Stortinget" + ((sent || []).some(c => c.deadline) ? " eller fra departementene" : "") + after;
  return storting && ministries ? "Stortinget har " + number(storting) + " og departementene " + number(ministries) + (ministries === 1 ? " høring" : " høringer") + after : (storting ? "Stortinget har " : "Departementene har ") + hearingCount(open.length) + after;
}
// What the reader must know of the ministries' list: that it is missing, or the day a person saved it.
function ministriesNote(sent) {
  if (!sent) return ministriesMissing();
  const saved = listSaved(sent);
  return saved ? el("p", { class: "soft" }, "Høringene fra departementene er fra ", outside("https://www.regjeringen.no/no/dokument/hoyringar/id1763/", "listen hos regjeringen.no"), savedWords(saved) + onlyTitles(sent)) : null;
}
const onlyTitles = sent => " Listen har bare titler, så merket «kan angå kommuner» bygger bare på tittelen" + (sent.some(c => (c.cited_by || []).length) ? ", eller på at KI har tatt høringen med i oppsummeringen av en kommune." : ".");
// The day Stortinget's lists were read, from the answer's own provenance: null in a build made without it, and then nothing is said. The ministries' list has its own day (ministriesNote).
const stortingListed = body => ((body.provenance || []).find(p => p.input === "storting_hearings" && p.retrieved_at) || {}).retrieved_at || null;
const stortingWords = body => stortingListed(body) ? "Høringene i Stortinget er lest " + day(stortingListed(body)) + ". Nye høringer og endrede frister etter den dagen er ikke med." : null;
const stortingNote = body => stortingWords(body) ? el("p", { class: "soft" }, stortingWords(body)) : null;
// Where one list has both: the two days in one text, each with its own source, so that neither is taken for the other's. `site` is the way to the ministries' list.
const bothDays = (body, site) => ["Høringene i Stortinget er lest " + day(stortingListed(body)) + ". Departementenes er fra ", site, ", lagret " + day(listSaved(body.data.ministry_consultations)) + ". Nye høringer og endrede frister etter de dagene er ikke med."];
const hasBothDays = body => Boolean(stortingListed(body) && listSaved(body.data.ministry_consultations));
const readNotes = body => hasBothDays(body) ? el("p", { class: "soft" }, bothDays(body, outside("https://www.regjeringen.no/no/dokument/hoyringar/id1763/", "listen hos regjeringen.no")), onlyTitles(body.data.ministry_consultations)) : [stortingNote(body), ministriesNote(body.data.ministry_consultations)];
const listSaved = sent => (sent || []).map(c => c.list_saved).filter(Boolean).sort().pop();
const savedWords = saved => ", lagret " + day(saved) + ". Nye høringer og endrede frister etter den dagen er ikke med.";
const ministriesMissing = () => el("p", {}, "Vi fikk ikke hentet høringene fra departementene da siden ble bygget. Det kan finnes åpne høringer som ikke står her. ", outside("https://www.regjeringen.no/no/dokument/hoyringar/id1763/", "Se dem hos regjeringen.no"), ".");
const undatedFold = (rows, now, more = () => null, unfolded = false) => rows.length ? el("details", unfolded ? { open: "" } : {}, el("summary", {}, "Fra departementene uten oppgitt frist, nyeste først (" + number(rows.length) + ")"),
  el("p", { class: "soft" }, UNDATED), el("ul", { class: "list" }, rows.map(c => ministryItem(c, now, more(c))))) : null;
// On the kommune's page (lab.js): the open hearings that may concern kommuner. The hearings are the same for every kommune. What is the
// kommune's own is the account of the service area a hearing's words lead to, when SSB has one figure for it. `chosen` is null on the
// page of all kommuner together. Null when the build read no hearings.
function kommuneHearings(body, chosen, types, areas, own, now = Date.now()) {
  if (!body) return null;
  const title = el("h2", { class: "small" }, chosen ? "Høringer som kan angå alle kommuner" : "Høringer som kan angå kommuner");
  if (body.failed) return { count: null, section: el("section", { class: "group", id: "k-horinger", tabindex: "-1" }, title, notFetched("høringene", () => route())) };
  const SHOWN = 3, sent = body.data.ministry_consultations, open = openOnes(body.data, now).filter(h => h.may_concern_kommuner);
  const ministries = undated(body.data).filter(c => c.may_concern_kommuner);
  const spent = h => { if (!chosen) return null;
    const ids = new Set(h.service_words.map(s => (types.find(t => t.id === s.service_type_id) || {}).service_area_id));
    const rows = areas.filter(a => ids.has(a.id)).map(a => ({ a, cost: costOf(own[a.id] || []) })).filter(r => r.cost);
    return rows.length ? el("div", { class: "soft" }, el("strong", {}, chosen.name + " brukte: "), rows.map(({ a, cost }, i) => [i ? "; " : "", link("service-area-kommune/" + enc(a.id) + "/" + enc(chosen.code), a.label), ", netto " + kroner(cost.net) + " i " + cost.year]), " (SSB). Beløpet er SSBs. At høringen gjelder dette, er foreslått ut fra ordene i teksten og tjenestelisten fra KI (" + aiWrote(h.service_words) + "). ", notReviewed()) : null; };
  const list = rows => el("ul", { class: "list" }, rows.map(h => hearingItem(h, now, spent(h))));
  const first = open.length ? dayAndHour(nextDeadline(open[0], now)) + " (" + daysLeft(nextDeadline(open[0], now), now) + ")" + forAsking(open[0], now) : "";
  // The list is the same for every kommune, so on a kommune's own page the short note leaves it out and keeps what is the kommune's.
  const section = el("section", { class: "group", id: "k-horinger", tabindex: "-1", ...(chosen ? { "data-in-full": "" } : {}) }, title,
    el("p", {}, openWords(open, sent, " som kan angå kommuner"), " ", open.length ? "Den første fristen er " + first + ". " : null,
      chosen ? "Listen er lik for alle kommuner. " + chosen.name + " kan selv velge å svare." : null),
    open.length ? list(open.slice(0, SHOWN)) : null,
    open.length > SHOWN ? el("details", {}, el("summary", {}, "Vis " + number(open.length - SHOWN) + " til"), list(open.slice(SHOWN))) : null,
    undatedFold(ministries, now, spent), readNotes(body),
    el("p", { class: "soft" }, "Et program har valgt høringene ut fra ordene i tittelen og omtalen" + ((sent || []).some(c => (c.cited_by || []).length) ? " og fra KI-oppsummeringene av kommuner" : "") + ". Det kan ta feil, og en høring som ikke står her, kan også angå kommuner. ", link("horinger", "Se alle høringene"), "."));
  return { count: open.length, section };
}
// On the front page and the page of the Storting's decisions: what can be answered now, the nearest deadlines first. For a role in a kommune only those that may concern kommuner.
async function hearingsNow(place, kommune) {
  const body = await api("/hearings").catch(notThere);
  if (body) place.replaceChildren(openHearings(body, kommune));
}
// One open hearing in few words: here and among the hits of a search (ownpages.js).
const openHearing = (h, now) => el("li", {}, requestTag(h, now), el("span", { class: "tag strong" }, hearingDate(h, true)), el("span", { class: "tag" }, daysLeft(hearingEnd(h), now)), " ",
  outside(h.url, hearingTitle(h)), el("div", { class: "soft" }, h.cases ? [h.committee, " · ", h.written ? "skriftlig innspill" : "muntlig høring"] : [h.ministry, " · sendt ut " + day(h.published)]));
function openHearings(body, kommune, now = Date.now()) {
  const SHOWN = 3, open = openOnes(body.data, now).filter(h => !kommune || h.may_concern_kommuner);
  return el("section", { class: "block", id: "horinger-na", "aria-labelledby": "horinger-na-tittel" }, el("h2", { id: "horinger-na-tittel" }, "Høringer du kan svare på nå"),
    el("p", {}, openWords(open, body.data.ministry_consultations, kommune ? " som kan angå kommuner" : ""), open.length > SHOWN ? " Her er de " + number(SHOWN) + " med kortest frist." : null, kommune ? [" Et program har valgt ut fra ordene i teksten. Det kan ta feil. ", notReviewed()] : null),
    open.length ? el("ul", { class: "list" }, open.slice(0, SHOWN).map(h => openHearing(h, now))) : null,
    readNotes(body),
    el("p", { class: "go" }, link("horinger", "Se alle høringene"), " · ", link("horinger/kommune", "Se dem som kan angå kommuner")));
}
// On the page of a law and of a service: the open hearings whose title or short text leads there. Nothing is shown when none does.
function hearingsAbout(body, kind, id, now = Date.now()) {
  const law = kind === "law", about = h => law ? h.laws.some(l => l.document_id === id) : h.service_words.some(s => s.service_type_id === id);
  const open = openOnes(body.data, now).filter(about), sent = undated(body.data).filter(about);
  if (!open.length && !sent.length) return null;
  const ministries = open.some(h => !h.cases) || sent.length > 0;
  return el("section", { class: "group", id: "horinger-her" }, el("h2", { class: "small" }, law ? "Høringer som nevner " + (id.startsWith("forskrift:") ? "forskriften" : "loven") : "Høringer som kan gjelde tjenesten"),
    el("p", { class: "soft" }, law ? "Et program har funnet " + (id.startsWith("forskrift:") ? "forskriftens" : "lovens") + " navn i tittelen eller omtalen. Det kan ta feil. " : "Et program har funnet ord for tjenesten i tittelen eller omtalen. Det kan ta feil. ", notReviewed(), " ", link("horinger", "Se alle høringene"), "."),
    open.length ? el("ul", { class: "list" }, open.map(h => hearingItem(h, now))) : null, undatedFold(sent, now),
    open.some(h => h.cases) ? ministries ? readNotes(body) : stortingNote(body) : ministries ? ministriesNote(body.data.ministry_consultations) : null);
}
// Set in after the page is drawn, so that the page does not wait for the list or fall with it.
async function putHearingsAbout(place, kind, id) {
  try {
    const body = await api("/hearings").catch(notThere), drawn = body && hearingsAbout(body, kind, id);
    place.replaceChildren(...(drawn ? [drawn] : []));
  } catch (error) { if (!error || !error.failed) throw error; place.replaceChildren(notFetched("høringene", () => putHearingsAbout(place, kind, id))); }
}
// A long list, `step` rows at a time, newest first as it comes. The rows are all loaded already; the button draws the next ones.
function inSteps(rows, step, draw) {
  let shown = Math.min(step, rows.length);
  const list = el("ul", { class: "list" }, rows.slice(0, shown).map(draw));
  if (shown === rows.length) return list;
  const says = el("p", { class: "soft", role: "status" }), button = el("button", { type: "button" });
  const write = () => { says.textContent = number(shown) + " av " + number(rows.length) + " vises, de siste først."; button.textContent = "Vis " + number(Math.min(step, rows.length - shown)) + " til"; button.hidden = shown === rows.length; };
  button.addEventListener("click", () => {
    const added = rows.slice(shown, shown + step).map(draw); shown += added.length;
    list.append(...added); write();
    if (button.hidden) { added[0].setAttribute("tabindex", "-1"); added[0].focus(); }   // the button is gone: the reader goes on from the first new row
  });
  write();
  return [says, list, el("p", {}, button)];
}
// ---- a text field on the page of hearings (issue #1008) ----
// A hearing is found by its title or its sender: the committee in Stortinget, or the ministry. Every word must be there, also as part of a longer word.
const hearingSaid = h => [...(h.cases ? h.cases.map(c => c.title) : [h.title]), h.committee, h.ministry].filter(Boolean).join("\n").toLowerCase();
const hearingsWith = (rows, text) => { const words = String(text || "").toLowerCase().split(/\s+/).filter(Boolean); return words.length ? rows.filter(h => words.every(w => hearingSaid(h).includes(w))) : []; };
// The hits as one list, whatever fold each stands in on the page: those with an open deadline first, then those without one, then those whose deadline is out.
function hearingsFound([open, noDate, over], text, now) {
  const found = [open, noDate, over].map(rows => hearingsWith(rows, text)), n = found.reduce((sum, rows) => sum + rows.length, 0);
  const part = (title, rows) => rows.length ? [el("h3", {}, title + " (" + number(rows.length) + ")"), el("ul", { class: "list" }, rows.map(h => hearingItem(h, now)))] : null;
  return el("section", { class: "group", id: "horing-treff" }, el("h2", { class: "small", role: "status" }, n ? hearingCount(n) + " har ordene i tittelen eller hos avsenderen" : "Ingen høringer har ordene i tittelen eller hos avsenderen"),
    n ? null : el("p", { class: "soft" }, "Søket gjelder tittelen og komiteen eller departementet som har sendt høringen ut. Det leser ikke høringsnotatene."),
    part("Åpen frist, den nærmeste først", found[0]), part("Fra departementene uten oppgitt frist", found[1]), part("Fristen er ute", found[2]));
}
async function hearingsView(only) {
  const movedOn = pageWatch();
  const body = await api("/hearings"), d = body.data, now = Date.now(), kommune = only === "kommune";
  if (movedOn()) return;
  const chosen = rows => kommune ? rows.filter(r => r.may_concern_kommuner) : rows;
  const sent = d.ministry_consultations, allOpen = openOnes(d, now), open = chosen(allOpen), noDate = undated(d), CLOSED = 50, NEW = 20;
  const storting = open.filter(h => h.cases), ministries = open.filter(h => !h.cases);
  const over = rows => byDeadline(chosen(rows.filter(h => hearingEnd(h) && !hearingOpen(h, now))), now).reverse();
  const marked = rows => rows.filter(r => r.may_concern_kommuner).length;
  const total = allOpen.length + noDate.length, forKommuner = marked(allOpen) + marked(noDate);
  const choice = (hash, words, n, on) => on ? el("strong", { "aria-current": "true" }, words + " (" + number(n) + ")") : link(hash, words + " (" + number(n) + ")");
  const within = allOpen.filter(h => daysBetween(osloDay(now), nextDeadline(h, now)) <= 14);
  const closed = (name, rows) => rows.length ? el("details", {}, el("summary", {}, name + ": fristen er ute (" + number(rows.length) + ")"),
    inSteps(rows, CLOSED, h => hearingItem(h, now))) : null;
  const part = (id, words) => el("button", { type: "button", onclick: () => { const to = document.getElementById(id); to.scrollIntoView(); to.focus({ preventScroll: true }); } }, words);
  const newest = chosen(noDate), dated = (sent || []).some(c => c.deadline);
  // With words in the field, the hits stand as one list in place of the folds, so that none is hidden in a fold the reader has not opened.
  const field = el("input", { type: "search", id: "horing-sok", autocomplete: "off" }), hits = el("div", {}), lost = over(d.storting_hearings).concat(over(sent || []));
  let whole;
  field.addEventListener("input", () => { const typed = field.value.trim(); whole.hidden = Boolean(typed); hits.replaceChildren(...(typed ? [hearingsFound([open, newest, lost], typed, now)] : [])); });
  visit("Høringer");
  show(trailBar(), el("p", { class: "overline" }, link("lovendringer", "Lovendringer"), " · på høring"), el("h1", { class: "small" }, "Høringer du kan svare på"),
    el("p", { class: "lead" }, openWords(allOpen, sent), allOpen.length ? " " + (within.length ? number(within.length) + " av dem har en frist innen to uker, den første " + dayAndHour(nextDeadline(within[0], now)) + forAsking(within[0], now) + ". " : "") + number(marked(allOpen)) + " kan angå kommuner." : null,
      noDate.length && !dated ? " Under står også de " + number(noDate.length) + " nyeste høringene fra departementene; " + number(marked(noDate)) + " av dem kan angå kommuner." : null),
    el("p", {}, el("strong", {}, "Vis: "), choice("horinger", !sent ? "åpne i Stortinget" : dated ? "alle åpne" : "åpne i Stortinget og nyeste fra departementene", total, !kommune), " · ", choice("horinger/kommune", "kan angå kommuner", forKommuner, kommune)),
    el("p", { class: "wb-p not-in-note" }, el("label", { for: "horing-sok" }, "Søk i høringene"), " ", field, " ", el("span", { class: "soft" }, "Tittel, komité eller departement." + (kommune ? " Søket gjelder dem som kan angå kommuner." : ""))), hits,
    whole = el("div", {}, dated ? el("p", { class: "tabs" }, part("fra-stortinget", "Fra Stortinget (" + number(storting.length) + ")"), part("fra-departementene", "Fra departementene (" + number(ministries.length) + ")")) : null,
    el("p", { class: "soft" }, "Titler, frister og omtaler er kildenes egne. «Kan angå kommuner» er vår egen leting etter ord, eller en kobling KI har gjort, ikke en vurdering. En høring uten merket kan også angå kommuner."),
    el("section", { class: "group", id: "fra-stortinget", tabindex: "-1" }, el("h2", { class: "small" }, "Stortinget: åpen frist, den nærmeste først (" + number(storting.length) + ")"), stortingNote(body),
      storting.length ? el("ul", { class: "list" }, storting.map(h => hearingItem(h, now))) : el("p", { class: "soft" }, "Ingen med åpen frist i dette utvalget.")),
    el("section", { class: "group", id: "fra-departementene", tabindex: "-1" }, el("h2", { class: "small" }, dated ? "Departementene: åpen frist, den nærmeste først (" + number(ministries.length) + ")" : sent ? "Departementene: nyeste først (" + number(newest.length) + ")" : "Departementene"),
      ministriesNote(sent), untiedCount(sent),
      dated ? [ministries.length ? el("ul", { class: "list" }, ministries.slice(0, NEW).map(c => hearingItem(c, now))) : el("p", { class: "soft" }, "Ingen med åpen frist i dette utvalget."),
        ministries.length > NEW ? el("details", {}, el("summary", {}, "Vis " + number(ministries.length - NEW) + " til, med senere frist"), el("ul", { class: "list" }, ministries.slice(NEW).map(c => hearingItem(c, now)))) : null, undatedFold(newest, now, undefined, !ministries.length)]
        : sent ? [el("p", { class: "soft" }, UNDATED), newest.length ? el("ul", { class: "list" }, newest.slice(0, NEW).map(c => hearingItem(c, now))) : el("p", { class: "soft" }, "Ingen i dette utvalget."),
          newest.length > NEW ? el("details", {}, el("summary", {}, "Vis " + number(newest.length - NEW) + " eldre"), el("ul", { class: "list" }, newest.slice(NEW).map(c => hearingItem(c, now)))) : null] : null),
    closed("Stortinget", over(d.storting_hearings)), closed("Departementene", over(sent || []))),
    el("p", { class: "soft" }, "Sesjonene som er lest fra Stortinget: " + d.sessions_read.map(sessionWords).join(" og ") + ". ", link("law-decisions", "Se hva som ble vedtatt"), "."),
    caveats(body));
  foot(body);
}
// On the page of a law decision: the committee's hearings on the case. Null is a build that read none; an empty list is a case without one.
function caseHearings(list, body) {
  if (!list) return null;
  return [el("h3", {}, "Høringer i komiteen (" + number(list.length) + ")"),
    list.length ? el("ul", { class: "list" }, list.map(h => el("li", {}, outside(h.url, (h.written ? "Skriftlig høring" : "Muntlig høring") + (h.committee ? " i " + h.committee[0].toLowerCase() + h.committee.slice(1) : "")),
      el("div", { class: "soft" }, h.cancelled ? "avlyst" : [!h.written && h.start ? "holdt " + day(h.start) + (h.input_deadline ? " · " : "") : "", h.input_deadline ? "frist for innspill " + dayAndHour(h.input_deadline) : ""]))))
      : el("p", { class: "soft" }, "Stortinget oppgir ingen høring på saken i sesjonene som er lest."), stortingNote(body)];
}
