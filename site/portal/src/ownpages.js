// ---- the portal's own pages in the search (issue #1005) ------------------------------------------------------------------
// The word search reads the texts of the law. A reader who asks for a page we have, a ministry, a bill, a law decision or a
// consultation gets the way there first, on the page of hits (front.js) and, for the pages and the ministries, while they type
// (suggest.js). Both fetch this file when the reader first searches or types (core.js, fetchPart).
//
// `named` holds the page's own name in its forms. `linked` holds words that we have tied to it: like the lists in find.js they
// are a DRAFT written by an AI session, unreviewed, and the page says so where one is used.
const OWN_PAGE_WORDS = { generated_by: "Claude Opus 5.6 (AI)", written_on: "2026-12-28", review_status: "unreviewed", source: "the names of the pages; what is linked is the session's own reading" };
const OWN_PAGES = [
  { hash: "landet", title: "Kommunenes økonomi og kravene til dem, for hele landet", named: [], linked: ["kommuneøkonomi", "kommuneøkonomien"] },
  { hash: "lovendringer", title: "Lovendringer på vei", what: "Vedtatt, i Stortinget og på høring", named: ["lovendring", "lovendringa", "lovendringen", "lovendringar", "lovendringer", "lovendringene"], linked: ["lovforslag", "lovforslaget", "lovforslagene"] },
  { hash: "horinger", title: "Høringer du kan svare på", what: "Åpne høringer i Stortinget og fra departementene", named: ["høring", "høringa", "høringen", "høringer", "høringene", "høyring", "høyringar"], linked: ["høringssvar", "høringssvaret", "høringsuttalelse", "høringsuttalelser", "høringsfrist", "høringsfrister"] },
  { hash: "forms", title: "Skjemaer til næringslivet", what: "Rapporteringsskjemaer i Oppgaveregisteret og lovhjemlene de oppgir. Skjemaer for innbyggere er ikke med", named: ["skjema", "skjemaer", "skjemaet", "skjemaene", "rapporteringsskjema", "rapporteringsskjemaer"], linked: [] },
  { hash: "law-decisions", title: "Lovvedtak og saken bak dem i Stortinget", named: ["lovvedtak", "lovvedtaket", "lovvedtakene"], linked: [] },
  { hash: "departementer", title: "Departementene", what: "En side for hvert departement", named: ["departement", "departementet", "departementer", "departementene"], linked: [] },
];
const HEARING_WORDS = (({ named, linked }) => new Set([...named, ...linked]))(OWN_PAGES.find(p => p.hash === "horinger"));
const meaningWords = q => tellingWords(q).filter(w => !/^[\d-]+$/.test(w));   // a year says nothing of which page is meant
const hearingAsked = q => meaningWords(q).some(w => HEARING_WORDS.has(w));
// A page is meant when every word that says something names it: "skjema for byggesøknad" is not after our list of forms. A
// word for a consultation leads to the list also beside others, for they say which consultation.
function ownPagesFor(q) {
  const asked = meaningWords(q);
  return OWN_PAGES.filter(p => { const met = asked.filter(w => p.named.includes(w) || p.linked.includes(w)); return met.length > 0 && (p.hash === "horinger" || met.length === asked.length); });
}
const linkedWords = (pages, q) => meaningWords(q).filter(w => pages.some(p => p.linked.includes(w)));

// A ministry is found by its name, whole or begun, and by the first word of it: "Kulturdepartementet" is an old name of the
// one that is called Kultur- og likestillingsdepartementet. An old name with two words finds none: who took over is not guessed.
const MINISTRY_ENDING = "departementet";
function ministriesFor(rows, q) {
  const own = rows.filter(r => r.own_page), typed = q.toLowerCase().replace(/\s+/g, " ").trim(), name = r => r.ministry.toLowerCase();
  const firstWord = r => /^\p{L}+/u.exec(name(r))[0].replace(new RegExp(MINISTRY_ENDING + "$"), "");
  const begun = own.filter(r => typed.length > firstWord(r).length && name(r).startsWith(typed));
  if (begun.length) return begun;
  const said = [...typed.matchAll(/(?<![\p{L}-])(\p{L}+- og )?(\p{L}+?)(dep\p{L}*)(?!\p{L})/gu)].filter(m => (MINISTRY_ENDING + "s").startsWith(m[3]));   // also half written, and "…departementets"
  return own.filter(r => said.some(m => m[1] ? name(r) === m[1] + m[2] + MINISTRY_ENDING : firstWord(r) === m[2]));
}

// "Prop. 35 L", "prop 35 LS (2026–2027)", "Lovvedtak 30". Stortinget counts from 1 again in every session, so a number without
// a session can be several. "Prop. 1 S" is the budget and has no law.
const REFERENCE = /(?<![\p{L}\p{N}])(prop|lovvedtak(?:et)?)\.?\s*(?:nr\.?\s*)?(\d{1,3})(?!\d)(?!\s*S(?!\p{L}))(?:\s*LS?(?!\p{L}))?(?:\s*\(?\s*(\d{4})\s*[-–/]\s*(?:\d{4}|\d{2})(?!\d))?/giu;
const referencesIn = q => [...q.matchAll(REFERENCE)].map(m => ({ kind: m[1].toLowerCase() === "prop" ? "prop" : "lovvedtak", number: Number(m[2]), from: m[3] || null }));
const PROPOSAL = /Prop\. (\d+) (LS?) \((\d{4})[-–](\d{4})\)/g;
const proposalsIn = text => [...String(text || "").matchAll(PROPOSAL)].map(m => ({ kind: "prop", number: Number(m[1]), from: m[3], said: "Prop. " + m[1] + " " + m[2] + " (" + m[3] + "–" + m[4] + ")" }));
// The law decisions and the bills with one of these numbers, the newest session first. A bill that is decided stands with its decision.
function lawCasesFor(asked, decisions, bills) {
  const meant = names => names.find(n => asked.some(a => a.kind === n.kind && a.number === n.number && (!a.from || a.from === n.from))), found = new Map();
  for (const d of decisions) {
    const own = { kind: "lovvedtak", number: Number(d.law_decision_id.split("-")[2]), from: d.session.slice(0, 4), said: "Lovvedtak " + Number(d.law_decision_id.split("-")[2]) + " (" + sessionWords(d.session) + ")" };
    const hit = meant([own, ...proposalsIn(d.case_reference)]);
    if (hit) found.set(d.law_decision_id + d.case_id, { ...hit, hash: "law-decision/" + enc(d.law_decision_id), title: d.case_title, state: "Vedtatt av Stortinget" + (hit === own ? "" : ": " + own.said) });
  }
  const decided = new Set(decisions.map(d => d.case_id));
  for (const b of bills) {
    const hit = decided.has(b.case_id) ? null : meant(b.documents.flatMap(d => proposalsIn(d.text)));
    if (hit) found.set(b.case_id, { ...hit, hash: "lovendringer", title: b.title, url: b.url, state: b.state === "in_storting" ? "Stortinget er ikke ferdig med lovforslaget. Det står i listen over lovendringer på vei" : "Vedtatt av Stortinget, ikke funnet i Norsk Lovtidend ennå" });
  }
  return [...found.values()].sort((x, y) => y.from.localeCompare(x.from));
}

// The open consultations whose title holds the words that stand beside "høring".
function consultationsFor(d, q, now = Date.now()) {
  const asked = meaningWords(q).filter(w => !HEARING_WORDS.has(w)), titles = h => h.cases ? h.cases.map(c => c.title) : [h.title];
  return asked.length ? openOnes(d, now).filter(h => { const words = titles(h).flatMap(wordsIn); return asked.every(w => words.some(x => meets(ALSO_WRITTEN[w] || w, x))); }) : null;   // null: no other word was given
}

// What the search needs beside the words themselves. The long lists are asked for only when the words call for them; a build
// without one of them gives null, and nothing is said of it.
async function lookOwn(q) {
  const cases = referencesIn(q).length > 0, get = path => api(path).catch(notThere);
  const allDecisions = async () => { let body = await api("/law-decisions", { limit: 200 }).catch(notThere); if (!body) return null;
    const rows = [...body.data], sessions = body.page.sessions_read;
    while (body.page.next_after) { body = await api("/law-decisions", { limit: 200, after: body.page.next_after }); rows.push(...body.data); }
    return { rows, sessions }; };
  const [ministries, decisions, bills, hearings] = await Promise.all([get("/ministries"), cases ? allDecisions() : null, cases ? get("/pending-bills") : null, hearingAsked(q) ? get("/hearings") : null]);
  return { ministries: ministries ? ministries.data : [], decisions, bills: bills ? bills.data.bills : [], hearings };
}
// got: what lookOwn found; {} when it did not get through, and then only the pages that need no list are shown.
function ownBlock(got, q, now = Date.now()) {
  const pages = ownPagesFor(q), ministries = ministriesFor(got.ministries || [], q), asked = got.decisions ? referencesIn(q) : [], cases = asked.length ? lawCasesFor(asked, got.decisions.rows, got.bills) : [];
  const consultations = got.hearings ? consultationsFor(got.hearings.data, q, now) : null, linked = linkedWords(pages, q), soft = (...words) => el("div", { class: "soft" }, words);
  if (!pages.length && !ministries.length && !asked.length) return null;
  const rest = (consultations || []).slice(FEW);
  return el("div", { class: "beside" },
    el("section", { "aria-labelledby": "funn-sider" }, el("h2", { id: "funn-sider" }, "Rett til siden"),
      asked.length && !cases.length ? el("p", {}, "Vi fant ingen lovsak med dette nummeret i sesjonene vi har lest fra Stortinget (" + got.decisions.sessions.map(sessionWords).join(" og ") + "). Her er listene: ", link("law-decisions", "lovvedtakene"), " og ", link("lovendringer", "lovendringene på vei"), ".") : null,
      cases.length + ministries.length + pages.length ? el("ul", { class: "list" },
        cases.map(c => el("li", {}, el("span", { class: "tag" }, c.said), link(c.hash, c.title), soft(c.state, c.url ? [". ", outside(c.url, "Se saken hos Stortinget")] : null))),
        ministries.map(m => el("li", {}, link("departementer/" + enc(m.ministry), m.ministry), soft("Departementets side, med budsjettet og funn fra Riksrevisjonen"))),
        pages.map(p => el("li", {}, link(p.hash, p.title), p.what ? soft(p.what) : null))) : null,
      linked.length ? el("p", { class: "soft" }, "Vi har selv koblet " + linked.map(w => "«" + w + "»").join(" og ") + " til siden. Koblingen er et utkast fra KI: " + OWN_PAGE_WORDS.generated_by + ", " + day(OWN_PAGE_WORDS.written_on) + ". ", notReviewed()) : null),
    !consultations ? null : el("section", { "aria-labelledby": "funn-horinger" }, el("h2", { id: "funn-horinger" }, "Åpne høringer"),
      consultations.length ? [el("ul", { class: "list" }, consultations.slice(0, FEW).map(h => openHearing(h, now))),
        rest.length ? el("details", {}, el("summary", {}, "Vis " + number(rest.length) + " til"), el("ul", { class: "list" }, rest.map(h => openHearing(h, now)))) : null]
        : el("p", {}, "Ingen åpen høring har disse ordene i tittelen."), readNotes(got.hearings)));
}
// All of it for the page of hits. Where a list did not get through, the pages that need none stand beside a button that asks again.
async function ownHits(q) {
  const got = await lookOwn(q).catch(error => { if (error && error.failed) return null; throw error; });
  if (got) return ownBlock(got, q);
  const node = el("div", {}, ownBlock({}, q), notFetched("alle sidene som kan passe", async () => { const now = await ownHits(q); now ? node.replaceWith(now) : node.remove(); }));
  return node;
}

let ministriesHeld = null;   // the names of the ministries, once for the visit
const ministriesOnce = () => ministriesHeld || (ministriesHeld = api("/ministries").catch(notThere).then(body => body ? body.data : []).catch(error => { ministriesHeld = null; throw error; }));
// The lines of the list under the search bar; `option` makes one (suggest.js).
const ownSuggestions = (ministries, q, option) => [...ministriesFor(ministries, q).slice(0, fewer(SUGGEST.pages)).map(m => option("#departementer/" + enc(m.ministry), typedBold(m.ministry, q))),
  ...ownPagesFor(q).map(p => option("#" + p.hash, typedBold(p.title, q), linkedWords([p], q).length ? "koblet av KI, ikke validert" : null))];

// ---- the forms in the search (issue #1006) -------------------------------------------------------------------------------
// The register's forms are found by their name and their number. Every word that says something must be met; the one that is called just what
// was asked for stands first, then those whose name begins so, then the shortest names. Nothing else decides the order.
function formsFor(rows, q) {
  const flat = text => String(text || "").toLowerCase().replace(/\s+/g, " ").trim(), typed = flat(q), telling = new Set(tellingWords(q));
  const asked = [...new Set(wordsIn(q))].filter(w => telling.has(w) || /\d/.test(w)), inNumber = (r, w) => /\d/.test(w) && w.length >= 3 && flat(r.number).includes(w);
  const called = r => typed !== "" && (flat(r.title) === typed || flat(r.number) === typed), place = r => called(r) ? 0 : flat(r.title).startsWith(typed) ? 1 : 2;
  const met = r => { const words = wordsIn(r.title); return asked.length > 0 && asked.every(w => inNumber(r, w) || words.some(x => meets(w, x) || (ALSO_WRITTEN[w] && meets(ALSO_WRITTEN[w], x)))); };
  return rows.filter(r => called(r) || met(r)).sort((x, y) => place(x) - place(y) || wordsIn(x.title).length - wordsIn(y.title).length || x.title.localeCompare(y.title, "nb"));
}
function formBlock(rows, q) {
  const found = formsFor(rows, q);
  return !found.length ? null : el("div", { class: "beside" }, el("section", { "aria-labelledby": "funn-skjemaer" }, el("h2", { id: "funn-skjemaer" }, found.length > 1 ? "Skjemaer" : "Skjema"),
    el("p", { class: "soft" }, "Rapporteringsskjemaer i Oppgaveregisteret, funnet på navn og nummer. Skjemaer for innbyggere er ikke med."),
    el("ul", { class: "list" }, found.slice(0, FEW).map(r => el("li", {}, link("form/" + enc(r.id), r.title), r.number ? el("span", { class: "soft" }, " " + r.number) : null, r.owner_name ? el("div", { class: "soft" }, r.owner_name) : null))),
    found.length > FEW ? el("p", {}, number(FEW) + " av " + number(found.length) + " vises her. ", link("forms", "Søk i listen over alle skjemaene")) : null));
}
