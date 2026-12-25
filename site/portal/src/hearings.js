// ---- what a reader can answer now (issues #121 and #162): Stortinget's committee hearings and the ministries' consultations ----
// Open or closed is worked out here, against the reader's own clock: the build is older than the page view, and Stortinget's own
// word for the state is not always kept up to date.
const hearingEnd = h => h.input_deadline || h.start;
const hearingOpen = (h, now) => !h.cancelled && !!hearingEnd(h) && Date.parse(hearingEnd(h)) >= now;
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
  const list = laws.length ? el("div", { class: "soft" }, "Lover teksten nevner: ", laws.map((l, i) => [i ? ", " : "", l]), ".", h.may_concern_kommuner ? null : [" ", notReviewed()]) : null;
  if (!h.may_concern_kommuner) return list;
  return [el("div", { class: "soft" }, el("strong", {}, "Kan angå kommuner"), " ", notReviewed(), " ",
    parts.length ? [parts.map((p, i) => [i ? "; " : "", p]), ".", h.service_words.length ? " Tjenestelisten er skrevet av KI (" + aiWrote(h.service_words) + ")." : null] : "teksten nevner en lov med mange mulige kommuneplikter."), list];
}
// What the date in the first mark is. An oral hearing has two deadlines, and Stortinget's own page shows the one for asking to take part.
function hearingDate(h, open) {
  if (!hearingEnd(h)) return "ingen frist oppgitt";
  const what = h.written ? ["Frist ", "Fristen var "] : h.input_deadline ? ["Frist for skriftlig innspill ", "Fristen for skriftlig innspill var "] : ["Holdes ", "Holdt "];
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
const answerIt = h => el("p", { class: "not-in-note" }, el("a", { href: "#arbeidsbenk/horing/" + enc(h.id), "aria-label": "Lag et svar: " + (h.title || h.cases[0].title) }, "Lag et svar"));   // the workbench, workbench_hearing.js
const ministryItem = (c, more) => el("li", {}, el("span", { class: "tag" }, "Lagt ut " + day(c.published)), " ", outside(c.url, c.title), c.summary ? el("div", {}, c.summary) : null, kommuneSigns(c), more, answerIt(c));
const ministriesMissing = () => el("p", {}, "Vi fikk ikke hentet høringene fra departementene da siden ble bygget. Det kan finnes åpne høringer som ikke står her. ", outside("https://www.regjeringen.no/no/dokument/hoyringar/id1763/", "Se dem hos regjeringen.no"), ".");
// On the kommune's page (lab.js): the open hearings that may concern kommuner. The hearings are the same for every kommune. What is the
// kommune's own is the account of the service area a hearing's words lead to, when SSB has one figure for it. `chosen` is null on the
// page of all kommuner together. Null when the build read no hearings.
function kommuneHearings(body, chosen, types, areas, own, now = Date.now()) {
  if (!body) return null;
  const title = el("h2", { class: "small" }, chosen ? "Høringer som kan angå alle kommuner" : "Høringer som kan angå kommuner");
  if (body.failed) return { count: null, section: el("section", { class: "group", id: "k-horinger", tabindex: "-1" }, title, notFetched("høringene", () => route())) };
  const SHOWN = 3, sent = body.data.ministry_consultations, open = body.data.storting_hearings.filter(h => h.may_concern_kommuner && hearingOpen(h, now));
  const ministries = (sent || []).filter(c => c.may_concern_kommuner);
  const spent = h => { if (!chosen) return null;
    const ids = new Set(h.service_words.map(s => (types.find(t => t.id === s.service_type_id) || {}).service_area_id));
    const rows = areas.filter(a => ids.has(a.id)).map(a => ({ a, cost: costOf(own[a.id] || []) })).filter(r => r.cost);
    return rows.length ? el("div", { class: "soft" }, el("strong", {}, chosen.name + " brukte: "), rows.map(({ a, cost }, i) => [i ? "; " : "", link("service-area-kommune/" + enc(a.id) + "/" + enc(chosen.code), a.label), ", netto " + kroner(cost.net) + " i " + cost.year]), " (SSB). Beløpet er SSBs. At høringen gjelder dette, er foreslått ut fra ordene i teksten og tjenestelisten fra KI (" + aiWrote(h.service_words) + "). ", notReviewed()) : null; };
  const list = rows => el("ul", { class: "list" }, rows.map(h => stortingItem(h, now, spent(h))));
  const first = open.length ? dayAndHour(hearingEnd(open[0])) + " (" + daysLeft(hearingEnd(open[0]), now) + ")" : "";
  // The list is the same for every kommune, so on a kommune's own page the short note leaves it out and keeps what is the kommune's.
  const section = el("section", { class: "group", id: "k-horinger", tabindex: "-1", ...(chosen ? { "data-in-full": "" } : {}) }, title,
    el("p", {}, open.length ? "Stortinget har " + hearingCount(open.length) + " med åpen frist som kan angå kommuner. Den første fristen er " + first + ". " : "Vi fant ingen høringer i Stortinget med åpen frist som kan angå kommuner. ",
      chosen ? "Listen er lik for alle kommuner. " + chosen.name + " kan selv velge å svare." : null),
    open.length ? list(open.slice(0, SHOWN)) : null,
    open.length > SHOWN ? el("details", {}, el("summary", {}, "Vis " + number(open.length - SHOWN) + " til"), list(open.slice(SHOWN))) : null,
    !sent ? ministriesMissing() : ministries.length ? el("details", {}, el("summary", {}, "Fra departementene, nyeste først (" + number(ministries.length) + ")"),
      el("p", { class: "soft" }, "Kilden oppgir ikke fristen. Den står på høringens egen side hos regjeringen.no. Noen av fristene kan ha gått ut."), el("ul", { class: "list" }, ministries.map(c => ministryItem(c, spent(c))))) : null,
    el("p", { class: "soft" }, "Et program har valgt høringene ut fra ordene i tittelen og omtalen. Det kan ta feil, og en høring som ikke står her, kan også angå kommuner. ", link("horinger", "Se alle høringene"), "."));
  return { count: open.length, section };
}
// On the front page and the page of the Storting's decisions: what can be answered now, the nearest deadlines first. For a role in a kommune only those that may concern kommuner.
async function hearingsNow(place, kommune) {
  const body = await api("/hearings").catch(notThere);
  if (body) place.replaceChildren(openHearings(body, kommune));
}
function openHearings(body, kommune, now = Date.now()) {
  const SHOWN = 3, open = body.data.storting_hearings.filter(h => hearingOpen(h, now) && (!kommune || h.may_concern_kommuner));
  return el("section", { class: "block", id: "horinger-na", "aria-labelledby": "horinger-na-tittel" }, el("h2", { id: "horinger-na-tittel" }, "Høringer du kan svare på nå"),
    el("p", {}, open.length ? "Stortinget har " + hearingCount(open.length) + " med åpen frist" + (kommune ? " som kan angå kommuner" : "") + "." + (open.length > SHOWN ? " Her er de " + number(SHOWN) + " med kortest frist." : "")
      : "Vi fant ingen høringer i Stortinget med åpen frist" + (kommune ? " som kan angå kommuner" : "") + ".", kommune ? [" Et program har valgt dem ut fra ordene i teksten. ", notReviewed()] : null),
    open.length ? el("ul", { class: "list" }, open.slice(0, SHOWN).map(h => el("li", {}, el("span", { class: "tag strong" }, hearingDate(h, true)), el("span", { class: "tag" }, daysLeft(hearingEnd(h), now)), " ",
      outside(h.url, h.cases[0].title), el("div", { class: "soft" }, h.committee, " · ", h.written ? "skriftlig innspill" : "muntlig høring")))) : null,
    body.data.ministry_consultations ? null : ministriesMissing(),
    el("p", { class: "go" }, link("horinger", "Se alle høringene"), " · ", link("horinger/kommune", "Se dem som kan angå kommuner")));
}
// On the page of a law and of a service: the open hearings whose title or short text leads there. Nothing is shown when none does.
function hearingsAbout(body, kind, id, now = Date.now()) {
  const law = kind === "law", about = h => law ? h.laws.some(l => l.document_id === id) : h.service_words.some(s => s.service_type_id === id);
  const open = body.data.storting_hearings.filter(h => hearingOpen(h, now) && about(h)), sent = (body.data.ministry_consultations || []).filter(about);
  if (!open.length && !sent.length) return null;
  return el("section", { class: "group", id: "horinger-her" }, el("h2", { class: "small" }, law ? "Høringer som nevner loven" : "Høringer som kan gjelde tjenesten"),
    el("p", { class: "soft" }, law ? "Et program har funnet lovens navn i tittelen eller omtalen. " : "Et program har funnet ord for tjenesten i tittelen eller omtalen. Det kan ta feil. ", notReviewed(), " ", link("horinger", "Se alle høringene"), "."),
    open.length ? el("ul", { class: "list" }, open.map(h => stortingItem(h, now))) : null,
    sent.length ? el("details", {}, el("summary", {}, "Fra departementene, nyeste først (" + number(sent.length) + ")"),
      el("p", { class: "soft" }, "Kilden oppgir ikke fristen. Den står på høringens egen side hos regjeringen.no. Noen av fristene kan ha gått ut."), el("ul", { class: "list" }, sent.map(c => ministryItem(c)))) : null);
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
  const allOpen = d.storting_hearings.filter(h => hearingOpen(h, now)), open = chosen(allOpen);
  const closed = chosen(d.storting_hearings.filter(h => !hearingOpen(h, now))).reverse(), CLOSED = 50, NEW = 20;
  const sent = d.ministry_consultations, ministries = sent && chosen(sent);
  const marked = rows => rows.filter(r => r.may_concern_kommuner).length;
  const total = allOpen.length + (sent || []).length, forKommuner = marked(allOpen) + marked(sent || []);
  const choice = (hash, words, n, on) => on ? el("strong", { "aria-current": "true" }, words + " (" + number(n) + ")") : link(hash, words + " (" + number(n) + ")");
  const within = allOpen.filter(h => daysBetween(osloDay(now), hearingEnd(h)) <= 14);
  visit("Høringer");
  show(trailBar(), el("p", { class: "overline" }, "Fra høring til vedtak"), el("h1", { class: "small" }, "Høringer du kan svare på"),
    el("p", { class: "lead" }, allOpen.length ? hearingCount(allOpen.length) + " i Stortinget har åpen frist. " + (within.length ? number(within.length) + " av dem går ut innen to uker, den første " + dayAndHour(hearingEnd(within[0])) + ". " : "")
      + number(marked(allOpen)) + " kan angå kommuner." : "Ingen høringer i Stortinget har åpen frist nå.",
      sent ? " Under står også de " + number(sent.length) + " nyeste høringene fra departementene; " + number(marked(sent)) + " av dem kan angå kommuner." : ""),
    el("p", {}, el("strong", {}, "Vis: "), choice("horinger", sent ? "åpne i Stortinget og nyeste fra departementene" : "åpne i Stortinget", total, !kommune), " · ", choice("horinger/kommune", "kan angå kommuner", forKommuner, kommune)),
    el("p", { class: "soft" }, "Titler, frister og omtaler er kildenes egne. «Kan angå kommuner» er prosjektets egen leting etter ord, ikke en vurdering. En høring uten merket kan også angå kommuner."),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Stortinget: åpen frist, den nærmeste først (" + number(open.length) + ")"),
      open.length ? el("ul", { class: "list" }, open.map(h => stortingItem(h, now))) : el("p", { class: "soft" }, "Ingen med åpen frist i dette utvalget.")),
    el("section", { class: "group" }, el("h2", { class: "small" }, ministries ? "Departementene: nyeste først (" + number(ministries.length) + ")" : "Departementene"),
      ministries ? [el("p", { class: "soft" }, "Kilden oppgir ikke fristen. Den står på høringens egen side hos regjeringen.no. Noen av fristene kan ha gått ut."),
        ministries.length ? el("ul", { class: "list" }, ministries.slice(0, NEW).map(c => ministryItem(c))) : el("p", { class: "soft" }, "Ingen i dette utvalget."),
        ministries.length > NEW ? el("details", {}, el("summary", {}, "Vis " + number(ministries.length - NEW) + " eldre"), el("ul", { class: "list" }, ministries.slice(NEW).map(c => ministryItem(c)))) : null]
        : ministriesMissing()),
    closed.length ? el("details", {}, el("summary", {}, "Stortinget: fristen er ute (" + number(closed.length) + ")"),
      closed.length > CLOSED ? el("p", { class: "soft" }, "De " + number(CLOSED) + " siste vises.") : null, el("ul", { class: "list" }, closed.slice(0, CLOSED).map(h => stortingItem(h, now)))) : null,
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
