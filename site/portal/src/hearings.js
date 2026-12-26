// ---- what a reader can answer now (issues #121 and #162): Stortinget's committee hearings and the ministries' consultations ----
// Open or closed is worked out here, against the reader's own clock: the build is older than the page view, and Stortinget's own
// word for the state is not always kept up to date.
// A ministry's deadline is a day without an hour, and the consultation is open until that day is over in Norway.
const hearingEnd = h => h.input_deadline || h.start || h.deadline || null;
const endIsOver = (end, now) => end.length === 10 ? end < osloDay(now) : Date.parse(end) < now;
const hearingOpen = (h, now) => !h.cancelled && !!hearingEnd(h) && !endIsOver(hearingEnd(h), now);
const endTime = h => { const end = hearingEnd(h); return Date.parse(end.length === 10 ? end + "T23:59:59+01:00" : end); };
const byDeadline = rows => [...rows].sort((x, y) => endTime(x) - endTime(y));
// Stortinget's hearings and the ministries' consultations that are open, in one list with the nearest deadline first.
const openOnes = (d, now) => byDeadline([...d.storting_hearings, ...(d.ministry_consultations || [])].filter(h => hearingOpen(h, now)));
const undated = d => (d.ministry_consultations || []).filter(c => !c.deadline);   // the feed gives no deadline
const hearingTitle = h => h.cases ? h.cases[0].title : h.title;
const osloDay = now => new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Oslo" }).format(new Date(now));
const daysBetween = (from, to) => Math.round((Date.parse(to.slice(0, 10)) - Date.parse(from)) / 864e5);
const daysLeft = (when, now) => { const n = daysBetween(osloDay(now), when); return n <= 0 ? "i dag" : n === 1 ? "i morgen" : "om " + number(n) + " dager"; };
const dayAndHour = when => { const m = /T(\d{2}):(\d{2})/.exec(when || ""); return day(when) + (m && m[1] + m[2] !== "0000" ? " kl. " + m[1] + "." + m[2] : ""); };
const hearingCount = n => number(n) + (n === 1 ? " høring" : " høringer");
// Why a row is marked, in the words the mark rests on. It is the project's own reading and says so beside every row.
function kommuneSigns(h) {
  const parts = [];
  if (h.kommune_words.length) parts.push(["teksten nevner ", h.kommune_words.map(w => "«" + w + "»").join(", ")]);
  for (const s of h.service_words) parts.push(["«" + s.word + "» kan høre til tjenesten ", link("service-type/" + enc(s.service_type_id), s.label)]);
  const laws = h.laws.map(l => [link("document/" + enc(l.document_id), l.as_written),
    l.duty_sections ? [" (", link("duties-doc/" + enc(l.document_id), number(l.duty_sections) + (l.duty_sections === 1 ? " mulig kommuneplikt" : " mulige kommuneplikter")), ")"] : null]);
  const list = laws.length ? [el("div", { class: "soft" }, "Lover teksten nevner: ", laws.map((l, i) => [i ? ", " : "", l]), ".", h.may_concern_kommuner ? null : [" ", notReviewed()]),
    el("div", { class: "soft not-in-note" }, "Hvem påvirkes, og hva koster tjenestene, hvis loven endres? ", h.laws.map((l, i) => [i ? ", " : "", link("konsekvens/" + enc(l.document_id), l.as_written)]))] : null;
  if (!h.may_concern_kommuner) return list;
  return [el("div", { class: "soft" }, el("strong", {}, "Kan angå kommuner"), " ", notReviewed(), " ",
    parts.length ? [parts.map((p, i) => [i ? "; " : "", p]), ".", h.service_words.length ? " Tjenestelisten er skrevet av KI (" + aiWrote(h.service_words) + ")." : null] : "teksten nevner en lov med mange mulige kommuneplikter."), list];
}
// What the date in the first mark is. An oral hearing has two deadlines, and Stortinget's own page shows the one for asking to take part.
function hearingDate(h, open) {
  if (!hearingEnd(h)) return "ingen frist oppgitt";
  const what = h.written || !h.cases ? ["Frist ", "Fristen var "] : h.input_deadline ? ["Frist for skriftlig innspill ", "Fristen for skriftlig innspill var "] : ["Holdes ", "Holdt "];
  return what[open ? 0 : 1] + dayAndHour(hearingEnd(h));
}
function stortingItem(h, now, more) {   // more: what a page adds of its own to the row
  const open = hearingOpen(h, now), first = h.cases[0];
  return el("li", {}, el("span", { class: "tag" + (open ? " strong" : "") }, h.cancelled ? "avlyst" : hearingDate(h, open)),
    open ? el("span", { class: "tag" }, daysLeft(hearingEnd(h), now)) : null, " ", outside(h.url, first.title),
    h.cases.slice(1).map(c => el("div", {}, "og: ", c.title)),
    el("div", { class: "soft" }, h.committee, " · ", h.written ? "skriftlig innspill" : ["muntlig høring", h.start ? " " + day(h.start) : "", open && h.request_deadline ? (Date.parse(h.request_deadline) >= now ? ", be om å delta innen " : ", fristen for å be om å delta var ") + dayAndHour(h.request_deadline) : ""],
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
  return saved ? el("p", { class: "soft" }, "Høringene fra departementene er fra ", outside("https://www.regjeringen.no/no/dokument/hoyringar/id1763/", "listen hos regjeringen.no"), savedWords(saved) + " Listen har bare titler, så merket «kan angå kommuner» bygger bare på tittelen.") : null;
}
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
  const first = open.length ? dayAndHour(hearingEnd(open[0])) + " (" + daysLeft(hearingEnd(open[0]), now) + ")" : "";
  // The list is the same for every kommune, so on a kommune's own page the short note leaves it out and keeps what is the kommune's.
  const section = el("section", { class: "group", id: "k-horinger", tabindex: "-1", ...(chosen ? { "data-in-full": "" } : {}) }, title,
    el("p", {}, openWords(open, sent, " som kan angå kommuner"), " ", open.length ? "Den første fristen er " + first + ". " : null,
      chosen ? "Listen er lik for alle kommuner. " + chosen.name + " kan selv velge å svare." : null),
    open.length ? list(open.slice(0, SHOWN)) : null,
    open.length > SHOWN ? el("details", {}, el("summary", {}, "Vis " + number(open.length - SHOWN) + " til"), list(open.slice(SHOWN))) : null,
    undatedFold(ministries, now, spent), ministriesNote(sent),
    el("p", { class: "soft" }, "Et program har valgt høringene ut fra ordene i tittelen og omtalen. Det kan ta feil, og en høring som ikke står her, kan også angå kommuner. ", link("horinger", "Se alle høringene"), "."));
  return { count: open.length, section };
}
// On the front page and the page of the Storting's decisions: what can be answered now, the nearest deadlines first. For a role in a kommune only those that may concern kommuner.
async function hearingsNow(place, kommune) {
  const body = await api("/hearings").catch(notThere);
  if (body) place.replaceChildren(openHearings(body, kommune));
}
function openHearings(body, kommune, now = Date.now()) {
  const SHOWN = 3, open = openOnes(body.data, now).filter(h => !kommune || h.may_concern_kommuner);
  return el("section", { class: "block", id: "horinger-na", "aria-labelledby": "horinger-na-tittel" }, el("h2", { id: "horinger-na-tittel" }, "Høringer du kan svare på nå"),
    el("p", {}, openWords(open, body.data.ministry_consultations, kommune ? " som kan angå kommuner" : ""), open.length > SHOWN ? " Her er de " + number(SHOWN) + " med kortest frist." : null, kommune ? [" Et program har valgt ut fra ordene i teksten. Det kan ta feil. ", notReviewed()] : null),
    open.length ? el("ul", { class: "list" }, open.slice(0, SHOWN).map(h => el("li", {}, el("span", { class: "tag strong" }, hearingDate(h, true)), el("span", { class: "tag" }, daysLeft(hearingEnd(h), now)), " ",
      outside(h.url, hearingTitle(h)), el("div", { class: "soft" }, h.cases ? [h.committee, " · ", h.written ? "skriftlig innspill" : "muntlig høring"] : [h.ministry, " · sendt ut " + day(h.published)])))) : null,
    ministriesNote(body.data.ministry_consultations),
    el("p", { class: "go" }, link("horinger", "Se alle høringene"), " · ", link("horinger/kommune", "Se dem som kan angå kommuner")));
}
// On the page of a law and of a service: the open hearings whose title or short text leads there. Nothing is shown when none does.
function hearingsAbout(body, kind, id, now = Date.now()) {
  const law = kind === "law", about = h => law ? h.laws.some(l => l.document_id === id) : h.service_words.some(s => s.service_type_id === id);
  const open = openOnes(body.data, now).filter(about), sent = undated(body.data).filter(about);
  if (!open.length && !sent.length) return null;
  return el("section", { class: "group", id: "horinger-her" }, el("h2", { class: "small" }, law ? "Høringer som nevner loven" : "Høringer som kan gjelde tjenesten"),
    el("p", { class: "soft" }, law ? "Et program har funnet lovens navn i tittelen eller omtalen. Det kan ta feil. " : "Et program har funnet ord for tjenesten i tittelen eller omtalen. Det kan ta feil. ", notReviewed(), " ", link("horinger", "Se alle høringene"), "."),
    open.length ? el("ul", { class: "list" }, open.map(h => hearingItem(h, now))) : null, undatedFold(sent, now),
    open.some(h => !h.cases) || sent.length ? ministriesNote(body.data.ministry_consultations) : null);
}
// Set in after the page is drawn, so that the page does not wait for the list or fall with it.
async function putHearingsAbout(place, kind, id) {
  try {
    const body = await api("/hearings").catch(notThere), drawn = body && hearingsAbout(body, kind, id);
    place.replaceChildren(...(drawn ? [drawn] : []));
  } catch (error) { if (!error || !error.failed) throw error; place.replaceChildren(notFetched("høringene", () => putHearingsAbout(place, kind, id))); }
}
async function hearingsView(only) {
  const body = await api("/hearings"), d = body.data, now = Date.now(), kommune = only === "kommune";
  const chosen = rows => kommune ? rows.filter(r => r.may_concern_kommuner) : rows;
  const sent = d.ministry_consultations, allOpen = openOnes(d, now), open = chosen(allOpen), noDate = undated(d), CLOSED = 50, NEW = 20;
  const storting = open.filter(h => h.cases), ministries = open.filter(h => !h.cases);
  const over = rows => byDeadline(chosen(rows.filter(h => hearingEnd(h) && !hearingOpen(h, now)))).reverse();
  const marked = rows => rows.filter(r => r.may_concern_kommuner).length;
  const total = allOpen.length + noDate.length, forKommuner = marked(allOpen) + marked(noDate);
  const choice = (hash, words, n, on) => on ? el("strong", { "aria-current": "true" }, words + " (" + number(n) + ")") : link(hash, words + " (" + number(n) + ")");
  const within = allOpen.filter(h => daysBetween(osloDay(now), hearingEnd(h)) <= 14);
  const closed = (name, rows) => rows.length ? el("details", {}, el("summary", {}, name + ": fristen er ute (" + number(rows.length) + ")"),
    rows.length > CLOSED ? el("p", { class: "soft" }, "De " + number(CLOSED) + " siste vises.") : null, el("ul", { class: "list" }, rows.slice(0, CLOSED).map(h => hearingItem(h, now)))) : null;
  const part = (id, words) => el("button", { type: "button", onclick: () => { const to = document.getElementById(id); to.scrollIntoView(); to.focus({ preventScroll: true }); } }, words);
  const newest = chosen(noDate), dated = (sent || []).some(c => c.deadline);
  visit("Høringer");
  show(trailBar(), el("p", { class: "overline" }, "Fra høring til vedtak"), el("h1", { class: "small" }, "Høringer du kan svare på"),
    el("p", { class: "lead" }, openWords(allOpen, sent), allOpen.length ? " " + (within.length ? number(within.length) + " av dem går ut innen to uker, den første " + dayAndHour(hearingEnd(within[0])) + ". " : "") + number(marked(allOpen)) + " kan angå kommuner." : null,
      noDate.length && !dated ? " Under står også de " + number(noDate.length) + " nyeste høringene fra departementene; " + number(marked(noDate)) + " av dem kan angå kommuner." : null),
    el("p", {}, el("strong", {}, "Vis: "), choice("horinger", !sent ? "åpne i Stortinget" : dated ? "alle åpne" : "åpne i Stortinget og nyeste fra departementene", total, !kommune), " · ", choice("horinger/kommune", "kan angå kommuner", forKommuner, kommune)),
    dated ? el("p", { class: "tabs" }, part("fra-stortinget", "Fra Stortinget (" + number(storting.length) + ")"), part("fra-departementene", "Fra departementene (" + number(ministries.length) + ")")) : null,
    el("p", { class: "soft" }, "Titler, frister og omtaler er kildenes egne. «Kan angå kommuner» er vår egen leting etter ord, ikke en vurdering. En høring uten merket kan også angå kommuner."),
    el("section", { class: "group", id: "fra-stortinget", tabindex: "-1" }, el("h2", { class: "small" }, "Stortinget: åpen frist, den nærmeste først (" + number(storting.length) + ")"),
      storting.length ? el("ul", { class: "list" }, storting.map(h => hearingItem(h, now))) : el("p", { class: "soft" }, "Ingen med åpen frist i dette utvalget.")),
    el("section", { class: "group", id: "fra-departementene", tabindex: "-1" }, el("h2", { class: "small" }, dated ? "Departementene: åpen frist, den nærmeste først (" + number(ministries.length) + ")" : sent ? "Departementene: nyeste først (" + number(newest.length) + ")" : "Departementene"),
      ministriesNote(sent),
      dated ? [ministries.length ? el("ul", { class: "list" }, ministries.slice(0, NEW).map(c => hearingItem(c, now))) : el("p", { class: "soft" }, "Ingen med åpen frist i dette utvalget."),
        ministries.length > NEW ? el("details", {}, el("summary", {}, "Vis " + number(ministries.length - NEW) + " til, med senere frist"), el("ul", { class: "list" }, ministries.slice(NEW).map(c => hearingItem(c, now)))) : null, undatedFold(newest, now, undefined, !ministries.length)]
        : sent ? [el("p", { class: "soft" }, UNDATED), newest.length ? el("ul", { class: "list" }, newest.slice(0, NEW).map(c => hearingItem(c, now))) : el("p", { class: "soft" }, "Ingen i dette utvalget."),
          newest.length > NEW ? el("details", {}, el("summary", {}, "Vis " + number(newest.length - NEW) + " eldre"), el("ul", { class: "list" }, newest.slice(NEW).map(c => hearingItem(c, now)))) : null] : null),
    closed("Stortinget", over(d.storting_hearings)), closed("Departementene", over(sent || [])),
    el("p", { class: "soft" }, "Sesjonene som er lest fra Stortinget: " + d.sessions_read.map(sessionWords).join(" og ") + ". ", link("law-decisions", "Se hva som ble vedtatt"), "."),
    caveats(body));
  foot(body);
}
// On the page of a law decision: the committee's hearings on the case. Null is a build that read none; an empty list is a case without one.
function caseHearings(list) {
  if (!list) return null;
  return [el("h3", {}, "Høringer i komiteen (" + number(list.length) + ")"),
    list.length ? el("ul", { class: "list" }, list.map(h => el("li", {}, outside(h.url, (h.written ? "Skriftlig høring" : "Muntlig høring") + (h.committee ? " i " + h.committee[0].toLowerCase() + h.committee.slice(1) : "")),
      el("div", { class: "soft" }, h.cancelled ? "avlyst" : [!h.written && h.start ? "holdt " + day(h.start) + (h.input_deadline ? " · " : "") : "", h.input_deadline ? "frist for innspill " + dayAndHour(h.input_deadline) : ""]))))
      : el("p", { class: "soft" }, "Stortinget oppgir ingen høring på saken i sesjonene som er lest.")];
}
