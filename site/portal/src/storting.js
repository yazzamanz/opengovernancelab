// ---- from proposal to vote (issue #121): a law decision with its case in Stortinget, for the sessions that were read ----
const sessionWords = s => String(s || "").replace("-", "–");
const DOCUMENT_KIND = { regjering: "Forslag fra regjeringen", dok8: "Forslag fra representanter", innstilling: "Komiteens innstilling", lovvedtak: "Lovvedtak", lovanmerkning: "Lovanmerkning" };
const decisionWords = id => { const m = /^(vedtak|beso)-(\d{4})(\d{2})-(\d{3})$/.exec(id || ""); return m ? (m[1] === "vedtak" ? "Lovvedtak " : "Besl. O. nr. ") + Number(m[4]) + " (" + m[2] + "–" + (Number(m[2]) + 1) + ")" : String(id); };
const sessionsRead = list => "Sesjonene som er lest fra Stortinget: " + list.map(sessionWords).join(" og ") + ". Lovvedtak fra andre sesjoner har ingen sak her.";
// The day Stortinget was read (issue #432). It is never called current: Stortinget can have written more since.
function stortingRead(body) {
  const read = (body.provenance || []).find(p => p.input === "storting_law_cases" && p.retrieved_at);
  return read ? el("p", { class: "soft" }, "Lest fra Stortinget " + day(read.retrieved_at) + ". Det som er kommet til hos Stortinget etter det, er ikke med.") : null;
}
// Stortinget dates some events ahead of time, and a day that has not come is not the last thing that happened (issue #1328).
// The coming one is told by the name Stortinget gives its step: the codes are not documented, and no meaning is added to them.
function caseDays(events, today) {
  const byDay = [...events].sort((a, b) => a.date.localeCompare(b.date));
  const past = byDay.filter(e => e.date <= today).pop(), coming = byDay.find(e => e.date > today);
  return (past ? " · siste hendelse i saken " + day(past.date) : "") + (coming ? " · neste dato i saken " + day(coming.date) + (coming.step ? " (" + coming.step + ")" : "") : "");
}
async function lawDecisionsView() {
  const movedOn = pageWatch();
  const list = el("ol", { class: "list" }), wrap = el("div", {}, list);
  const load = async (after, button) => {
    const body = await api("/law-decisions", { limit: 100, after });
    list.append(...body.data.map(r => el("li", {}, link("law-decision/" + enc(r.law_decision_id), r.act_title || r.case_title),
      el("span", { class: "tag", style: "margin-left:8px" }, decisionWords(r.law_decision_id)),
      el("div", { class: "soft" }, r.act_id ? "Kunngjort som " + actWords(r.act_id.replace(/^law:/, "lov/")) : "Ingen lov i Norsk Lovtidend oppgir dette vedtaket ennå",
        caseDays(r.events, osloDay(Date.now())), " · ", number(r.votes) + (r.votes === 1 ? " votering" : " voteringer")))));
    if (button) button.remove();
    const next = more(body, load); if (next) wrap.append(next);
    return body;
  };
  const body = await load(null, null);
  if (movedOn()) return;
  visit("Fra forslag til vedtak");
  const answer = el("div", {});   // the hearings that can be answered now (hearings.js), when they are there
  show(trailBar(), el("p", { class: "overline" }, "Fra forslag til vedtak"), el("h1", { class: "small" }, "Lovvedtak og saken bak dem i Stortinget"),
    el("p", { class: "lead" }, number(body.page.law_decisions) + " lovvedtak, nyeste først. For hvert vedtak: forslaget, komiteens innstilling, behandlingen i Stortinget og voteringene, slik Stortinget selv oppgir dem."),
    el("p", { class: "soft" }, sessionsRead(body.page.sessions_read), " Departementets høring før forslaget er ikke koblet på ennå."),
    stortingRead(body), answer,
    caveats(body), wrap);
  foot(body);
  hearingsNow(answer, false).catch(error => { if (!error || !error.failed) throw error; });   // the menu still leads there
}
// What one act changes, under the act on the page of its law decision (issue #1002): the sections Lovdata's notes say it will change, with the day, and the
// sections whose note names it as the last act that changed them. `coming` is the entries of /coming-changes for the act, `changed` the rows of /changed-sections.
// Both are read from Lovdata's notes, so a section the act changes without a note under it is not here, and the page says so.
function actChanges(coming, changed) {
  const DOES = { change: "endres", add: "er ny", repeal: "oppheves", heading: "får ny overskrift", starts: "begynner å gjelde", starts_in_part: "får flere deler som begynner å gjelde", ends: "slutter å gjelde" };
  const and = list => list.flatMap((x, i) => [i ? (i === list.length - 1 ? " og " : ", ") : "", x]), name = p => p.number ? sectionName(p.number) : p.part || "hele dokumentet";
  const ahead = coming.map(e => ({ e, parts: e.parts.filter(p => DOES[p.change]) })).filter(x => x.parts.length).sort((x, y) => (x.e.date || "9999").localeCompare(y.e.date || "9999"));
  const when = (e, parts) => !e.date ? (parts.some(p => p.timing === "not_decided") ? ". Datoen er ikke bestemt" : ". Lovdata oppgir ikke når") : (parts.every(p => p.timing === "effect") ? " med virkning fra " : " fra ") + day(e.date);
  // A section that stands in the first list is not said twice: its note names the act already, though the change does not apply yet.
  const said = new Set(ahead.flatMap(x => x.parts.map(p => p.section_id)));
  const byDocument = new Map(); for (const r of changed) if (!said.has(r.section_id)) byDocument.set(r.document_id, [...(byDocument.get(r.document_id) || []), r]);
  if (!ahead.length && !byDocument.size) return null;
  const SHOWN = 12;
  return el("div", { class: "act-changes" },
    ahead.length ? [el("p", {}, el("strong", {}, "Endringer som ikke gjelder ennå")), el("ul", {}, ahead.map(({ e, parts }) => el("li", {}, link("document/" + enc(e.document_id), docName(e.title, e.short_title)), ": ",
      Object.keys(DOES).filter(c => parts.some(p => p.change === c)).flatMap((c, i) => [i ? ", " : "", and(parts.filter(p => p.change === c).map(p => p.section_id ? link("section/" + enc(p.section_id), name(p)) : name(p))), " " + DOES[c]]),
      when(e, parts), ". ", link("kommende-endringer/alle/" + enc(e.document_id) + "/" + enc(e.date || ""), "Se hva som endres"), ".")))] : null,
    byDocument.size ? [el("p", {}, el("strong", {}, "Paragrafer der Lovdatas note nevner loven som siste endring")), el("ul", {}, [...byDocument.values()].map(rows => el("li", {}, link("document/" + enc(rows[0].document_id), docName(rows[0].title, rows[0].short_title)), ": ",
      and(rows.slice(0, SHOWN).map(r => link("section/" + enc(r.section_id), sectionName(r.number)))), rows.length > SHOWN ? " og " + number(rows.length - SHOWN) + " til" : "", ".")))] : null,
    el("p", { class: "soft" }, "Lest fra Lovdatas noter under paragrafene. En paragraf uten note om loven er ikke med."));
}
async function lawDecisionView(id) {
  const movedOn = pageWatch();
  const body = await api("/law-decisions/" + enc(id));
  if (movedOn()) return;
  // Both lists come in pages and have no question by act, so they are read whole. A list that is not in the build leaves the acts as they were.
  const whole = async (path, params) => { const rows = []; for (let after = null, first = true; first || after; first = false) { const b = await api(path, { ...params, limit: 200, after }); rows.push(...b.data); after = b.page.next_after; } return rows; };
  const ids = body.data.acts.map(a => a.act_id);
  const [comingRows, changedRows] = ids.length ? await Promise.all([whole("/coming-changes", {}).catch(notThere), whole("/changed-sections", { kind: "law" }).catch(notThere)]) : [null, null];
  if (movedOn()) return;
  const d = body.data, words = decisionWords(d.law_decision_id);
  visit(words);
  const act = a => el("li", {}, a.in_build ? link("document/" + enc(a.act_id), a.title || actWords(a.act_id.replace(/^law:/, "lov/"))) : (a.title || actWords(a.act_id.replace(/^law:/, "lov/"))),
    el("span", { class: "tag", style: "margin-left:8px" }, actWords(a.act_id.replace(/^law:/, "lov/"))),
    el("div", { class: "soft" }, a.named.flatMap((n, i) => [i ? " · " : "", outside(n.url, n.text)]), a.proposed_by ? " · fremmet av " + a.proposed_by : "",
      a.in_build ? "" : " · loven er ikke blant gjeldende lover i dataene (en endringslov står ikke der)"),
    actChanges((comingRows || []).filter(e => e.act_id === a.act_id), (changedRows || []).filter(r => r.act_id === a.act_id)));
  const vote = v => el("li", {}, v.topic || "Votering uten oppgitt tema",
    el("span", { class: "tag" + (v.adopted ? " ok" : ""), style: "margin-left:8px" }, v.adopted === null ? "utfall ikke oppgitt" : v.adopted ? "vedtatt" : "ikke vedtatt"),
    el("div", { class: "soft" }, v.votes_for === null || v.votes_against === null ? "Stortinget oppgir ingen tall for denne voteringen."
      : "For " + number(v.votes_for) + " · mot " + number(v.votes_against) + (v.absent === null ? "" : " · ikke til stede " + number(v.absent)), v.time ? " · " + day(v.time) : ""));
  const oneCase = c => el("section", { class: "group" },
    el("h2", { class: "small" }, c.title),
    // Stortinget's own name for the procedure reads like a code ("KLovforslag fra Regjeringen", issue #224). It is kept as
    // Stortinget gives it, unchanged, in the tooltip of the case type, and is not set in the line as if it were text.
    el("p", { class: "soft" }, [c.case_type ? el("span", { title: c.procedure ? "Saksgangen slik Stortinget navngir den: " + c.procedure : null }, c.case_type) : null,
      c.finished === true ? "ferdig behandlet" : c.finished === false ? "ikke ferdig behandlet" : null].filter(Boolean).flatMap((x, i) => i ? [" · ", x] : [x]), " · ",
      outside(c.url, "saken hos Stortinget")),
    c.summary ? el("details", {}, el("summary", {}, "Stortingets korte omtale av vedtaket"), el("p", { class: "soft", style: "white-space:pre-line" }, c.summary)) : null,
    el("h3", {}, "Dokumentene i saken (" + number(c.documents.length) + ")"),
    el("ul", { class: "list" }, c.documents.map(p => el("li", {}, outside(p.url, p.text), el("span", { class: "tag", style: "margin-left:8px" }, DOCUMENT_KIND[p.kind] || p.kind)))),
    caseHearings(c.hearings, body),
    el("h3", {}, "Behandlingen, dato for dato (" + number(c.events.length) + ")"),
    el("p", { class: "soft" }, "Trinnene heter det Stortinget kaller dem."),
    // Stortinget's code for each event (REFS, BEH1LOV, …) is not explained by Stortinget and is not shown as text (issue #224);
    // it stays in the data and in the tooltip of the line.
    el("ol", { class: "list" }, c.events.map(e => el("li", { title: e.code ? "Stortingets kode for hendelsen: " + e.code : null }, day(e.date) + " · " + (e.step || "uten trinn")))),
    el("h3", {}, "Voteringer (" + number(c.vote_list.length) + ")"),
    c.vote_list.length ? [el("p", { class: "soft" }, "Tallene er Stortingets. Hvem som stemte hva, er ikke med. En alternativ votering står som to rader, én for hvert alternativ, slik Stortinget oppgir den."), el("ol", { class: "list" }, c.vote_list.map(vote))]
      : el("p", { class: "soft" }, "Stortinget oppgir ingen voteringer for saken."));
  show(trailBar(), el("p", {}, el("span", { class: "tag strong" }, "Lovvedtak"), el("span", { class: "tag" }, "sesjon " + sessionWords(d.session))),
    el("p", { class: "overline" }, "Fra forslag til vedtak"), el("h1", { class: "small" }, words),
    el("p", {}, outside(d.law_decision_url, "Åpne lovvedtaket hos Stortinget"), " · ", link("law-decisions", "Alle lovvedtak i sesjonene som er lest"), " · ", link("arbeidsbenk/stortinget", "Lag et bakgrunnsnotat om en paragraf")),
    el("section", { class: "group" }, el("h2", { class: "small" }, d.acts.length > 1 ? "Lovene vedtaket ble til (" + number(d.acts.length) + ")" : "Loven vedtaket ble til"),
      d.acts.length ? [el("p", { class: "soft" }, "Slik Lovdata oppgir det i lovens hode i Norsk Lovtidend."), el("ul", { class: "list" }, d.acts.map(act))]
        : el("p", { class: "soft" }, "Ingen lov i Norsk Lovtidend oppgir dette vedtaket i dataene. Det sier ikke at vedtaket ikke ble til en lov: den kan være kunngjort etter at filene ble hentet.")),
    d.cases.length > 1 ? el("p", { class: "soft" }, "Stortinget nevner vedtaket i " + number(d.cases.length) + " saker. Alle står under.") : null,
    d.cases.map(oneCase),
    el("p", { class: "soft" }, "Departementets høring før forslaget er ikke koblet på ennå. ", sessionsRead(d.sessions_read)),
    stortingRead(body),
    caveats(body));
  foot(body);
}
// "lov/2020-06-19-91" as it is cited: "lov 19.6.2020 nr. 91". A link with only a date is stored with the number 0, which is no number and is not written.
function actWords(href) {
  const m = /^(lov|forskrift)\/(\d{4})-(\d{2})-(\d{2})(?:-(\d+))?/.exec(href || "");
  return m ? m[1] + " " + Number(m[4]) + "." + Number(m[3]) + "." + m[2] + (Number(m[5]) ? " nr. " + Number(m[5]) : "") : String(href || "");
}
// A law is changed by a law. When Lovdata's link for a law's change goes to something filed as a regulation (a constitutional
// amendment announced by resolution, a treaty change), it is not called a regulation: it is a decision Lovdata files as one.
const changeWords = (kind, href) => kind === "law" && /^forskrift\//.test(href || "") ? "vedtak ført hos Lovdata som " + actWords(href) : actWords(href);
const ROLE_WORDS = { commencement: "som ikrafttredelse, ikke som endring av paragrafen", changed_the_amending_act: "som endring av endringsloven", reference: "som henvisning", not_read: "på en måte programmet ikke har tolket" };
const roleWords = roles => roles.includes("amending_act") ? "" : " " + roles.map(r => ROLE_WORDS[r] || r).join(", ");
function changeItem(r) {
  return el("li", {}, el("span", { class: "tag" }, day(r.in_force)), el("span", { class: "tag" }, KIND[r.kind] || r.kind), link("document/" + enc(r.document_id), docName(r.title, r.short_title)),
    el("div", { class: "soft" }, "Endret ved ", announced(r.act_href, changeWords(r.kind, r.act_href)), ". ",
      r.sections_naming_the_act ? [link("changed-doc/" + enc(r.document_id), number(r.sections_naming_the_act) + (r.sections_naming_the_act === 1 ? " paragraf nevner" : " paragrafer nevner") + " endringen i sin note"), ". "] : "",
      r.referred_by_others ? number(r.referred_by_others) + " henvisninger og hjemler fra andre dokumenter lander på dokumentet eller paragrafer i det." : "Ingen andre dokumenter viser til det i dataene våre.",
      r.forms ? [" ", el("strong", {}, number(r.forms) + (r.forms === 1 ? " skjema" : " skjemaer") + " i Oppgaveregisteret oppgir dokumentet eller en paragraf i det som lovhjemmel.")] : null));
}
async function changesView() {
  const movedOn = pageWatch();
  const list = el("ul", { class: "list" }), wrap = el("div", {}, list);
  const load = async (after, button) => {
    const body = await api("/changes", { limit: 50, after });
    list.append(...body.data.map(changeItem));
    if (button) button.remove();
    const next = more(body, load); if (next) wrap.append(next);
    return body;
  };
  const body = await load(null, null);
  // Feeds are written with the plain files when the build knows the site's address; a server answering the API has none.
  let feeds = [];
  try { feeds = (await api("/build")).data.feeds || []; } catch (error) { feeds = []; }
  if (movedOn()) return;
  const feedWords = { "feed/changes.xml": "alle endrede lover og forskrifter", "feed/changes-with-forms.xml": "bare dem som skjemaer hviler på" };
  visit("Sist endret");
  show(trailBar(), el("p", { class: "overline" }, "Første steg mot varsling"), el("h1", { class: "small" }, "Sist endrede lover og forskrifter"),
    el("p", { class: "lead" }, "Dokumentene er ordnet etter dagen siste endring gjelder fra, nyeste først, med det som henger på hvert av dem. Listen bygger på det Lovdatas filer selv sier om endringer."),
    el("p", { class: "soft" }, "For hver av dem står det hvor mange paragrafer som nevner endringen i sin note. En note under et vedlegg, eller under et kapittel med paragrafer i seg, er ikke talt. ",
      link("changed-sections", "Se paragrafene samlet, med skjemaene som hviler på dem"), ". ", link("kommende-endringer/alle", "Se det som er vedtatt, men ennå ikke gjelder"), "."),
    feeds.length ? el("p", {}, el("strong", {}, "Følg med: "), "listen finnes som feed (Atom) du kan abonnere på i et feed-program: ",
      feeds.map((f, i) => [i ? " · " : "", el("a", { href: f, type: "application/atom+xml" }, feedWords[f] || f)]),
      ". Feeden oppdateres når et nytt bygg legges ut, og sier ikke hva en endring gikk ut på. Endringer som er vedtatt, men ennå ikke gjelder, er ikke med i feeden.") : null,
    wrap, caveats(body));
  foot(body);
}
// What rests on a changed section, in words. The service types and the duty candidates are the project's own drafts and are marked.
// The forms are named: the first three, and the rest where the reader opens them.
const FORMS_SHOWN = 3;
function restsOn(r) {
  const parts = [], forms = r.resting_forms || [], item = f => el("li", {}, link("form/" + enc(f.form_id), f.title), " (" + f.owner_name + ")");
  if (r.forms) parts.push(el("strong", {}, number(r.forms) + (r.forms === 1 ? " skjema oppgir" : " skjemaer oppgir") + " paragrafen som lovhjemmel"));
  if (r.service_types) parts.push([number(r.service_types) + (r.service_types === 1 ? " tjenestetype er" : " tjenestetyper er") + " lest ut av den ", el("span", { class: "tag warn merke-ikke-validert" }, "Ikke validert")]);
  if (r.duty_candidates) parts.push(["mulig kommuneplikt ", el("span", { class: "tag warn merke-ikke-validert" }, "Ikke validert")]);
  if (!parts.length) return null;
  return [parts.map((x, i) => [i ? " · " : "", x]), forms.length ? el("ul", {}, forms.slice(0, FORMS_SHOWN).map(item)) : null,
    forms.length > FORMS_SHOWN ? el("details", {}, el("summary", {}, "Vis " + number(forms.length - FORMS_SHOWN) + (forms.length === FORMS_SHOWN + 1 ? " skjema til" : " skjemaer til")), el("ul", {}, forms.slice(FORMS_SHOWN).map(item))) : null];
}
// A row with other days and no day of its own: a part of the change applies already, and nothing gives the day it began (issue #1040).
const dayUnknown = r => !r.applies_from && r.other_days.length > 0;
const DAY_UNKNOWN = "en del i kraft, dag ikke kjent";
// Whether a day is still to come, by the reader's own date: on the day itself the change applies (issue #1037).
const notBegun = d => !!d && d > new Date().toLocaleDateString("sv-SE");
const dayTag = r => r.applies_from ? (notBegun(r.applies_from) ? "Trer i kraft " : "") + day(r.applies_from) : dayUnknown(r) ? "En del i kraft, dag ikke kjent" : null;
// What the note says of effect, which is not the day of entry into force (issue #1091): a plain day, else the note's own words.
function effectWords(r) {
  const days = r.effect_from || [];
  return (days.length && !(r.day_from === "note" && days.join() === r.applies_from) ? "Noten sier at endringen har virkning fra " + days.map(day).join(" og ") + ". " : "")
    + (r.effect_words || []).map(words => "Noten sier om virkningen: «" + words + "». ").join("");
}
// Where the day of a changed section is read, when it is not the note under the section, and the other days when parts of the change have their own.
// For a change without a day (issue #1089): the act's own sentence that it takes effect "straks", with the day it was announced. No day is worked out from it.
// Where the build has no announcement of the act, the page says that. A row from a build without these fields says nothing of it.
const EFFECT_TOO = "Merk: Den samme setningen sier også hva endringen har virkning for, eller fra når. ";   // what the sentence shows, and no reading of it; not where the words from the note already tell of the effect
const actSays = r => r.at_once ? "Endringen ble kunngjort " + day(r.announced) + " med ordene «" + r.at_once + "» " + (r.at_once_names_effect && !effectWords(r) ? EFFECT_TOO : "") : r.announced === null ? "Kunngjøringen er ikke i dataene våre, så datoen mangler. " : "";
const announcementLink = r => r.at_once && announcedAt(r.act_href) ? [" ", announced(r.act_href, "Les kunngjøringen i Norsk Lovtidend"), "."] : null;
function dayWords(r) {
  const head = r.kind === "law" ? "hodet i loven" : "hodet i forskriften", begun = r.other_days.filter(d => !notBegun(d)).map(day), ahead = r.other_days.filter(notBegun).map(day);
  const have = who => (begun.length ? who + " har " + (begun.length === 1 ? "en annen dato: " : "andre datoer: ") + begun.join(", ") + ". " : "")
    + (ahead.length ? who + " trer i kraft " + ahead.join(", ") + ". " : "");
  const effect = effectWords(r), atOnce = effect && !r.at_once ? "" : actSays(r);   // beside a day of effect, a missing announcement is not told
  if (dayUnknown(r)) return "En del av endringen er i kraft, men " + (effect ? "vi vet ikke fra hvilken dag. " : "noten oppgir ingen dato for den. ") + effect + atOnce + have("Andre deler av endringen");
  const from = r.day_from === "header" ? (!effect ? "Noten oppgir ingen dato, så datoen er fra " + head + ". " : (r.effect_from || []).includes(r.applies_from) ? "" : "Datoen " + day(r.applies_from) + " er fra " + head + ". ")
    : r.day_from ? "" : (!effect ? "Noten oppgir ingen dato for når endringen gjelder fra. " : r.at_once ? "" : "Vi vet ikke når endringen trer i kraft. ") + atOnce;
  return effect + from + have("Deler av endringen");
}
const sectionWords = r => /^art\.?\s/i.test(r.section_title || "") ? sectionName(r.number) : sectionLabel(r.number, r.section_title, "art. ");
const CHANGED_ON = { forms: "med skjema", "service-types": "med tjenestetype (utkast)", duties: "mulig kommuneplikt (utkast)" };
const CHANGED_KIND = { lov: ["law", "lover"], forskrift: ["forskrift", "forskrifter"] };
async function changedSectionsView(on, kind) {
  const movedOn = pageWatch();
  if (!CHANGED_ON[on]) on = null;
  if (!CHANGED_KIND[kind]) kind = null;
  const list = el("ul", { class: "list" }), wrap = el("div", {}, list);
  const load = async (after, button) => {
    const body = await api("/changed-sections", { limit: 100, after, ...(on ? { on } : {}), ...(kind ? { kind: CHANGED_KIND[kind][0] } : {}) });
    list.append(...body.data.map(r => el("li", {}, dayTag(r) ? el("span", { class: "tag" }, dayTag(r)) : null, el("span", { class: "tag" }, KIND[r.kind] || r.kind), link("section/" + enc(r.section_id), sectionWords(r)),
      " i ", link("document/" + enc(r.document_id), docName(r.title, r.short_title)),
      el("div", { class: "soft" }, "Noten nevner " + changeWords(r.kind, r.act_href) + roleWords(r.roles) + ". " + dayWords(r), announcementLink(r)), restsOn(r) ? el("div", { class: "soft" }, restsOn(r)) : null, consequence.way(r.section_id))));
    if (button) button.remove();
    const next = more(body, load); if (next) wrap.append(next);
    return body;
  };
  const body = await load(null, null), t = body.page, laws = t.laws, regs = t.regulations, column = { forms: "with_forms", "service-types": "with_service_types", duties: "with_duty_candidates" };
  if (movedOn()) return;
  const of = k => k ? (k === "lov" ? laws : regs) : t, n = (o, k) => o ? of(k)[column[o]] : of(k).sections, there = k => n(k, null) !== null && n(k, null) !== undefined;
  const at = (o, k) => "changed-sections" + (o || k ? "/" + (o || "alle") : "") + (k ? "/" + k : "");
  const choice = (o, k, words) => o === on && k === kind ? el("strong", { "aria-current": "true" }, words + " (" + number(n(o, k) || 0) + ")") : link(at(o, k), words + " (" + number(n(o, k) || 0) + ")");
  const plural = (count, one, many) => number(count) + " " + (count === 1 ? one : many);
  visit("Endrede paragrafer");
  show(trailBar(), el("p", { class: "overline" }, "Varsel når en regel endres"), el("h1", { class: "small" }, "Paragrafer der noten nevner den siste endringen"),
    el("p", { class: "lead" }, "Hodet i en lov eller forskrift sier hva som endret den sist, og noten under en paragraf sier hva som har endret paragrafen. Her står paragrafene der de to nevner samme endring, seneste dato først: "
      + plural(laws.sections, "paragraf", "paragrafer") + " i " + plural(laws.documents, "lov", "lover") + " og " + plural(regs.sections, "paragraf", "paragrafer") + " i " + plural(regs.documents, "sentral forskrift", "sentrale forskrifter") + ". En endring som ikke har begynt å gjelde, er merket «Trer i kraft»."),
    there("forms") ? el("p", {}, "Skjemaer oppgir " + number(laws.with_forms || 0) + " av paragrafene" + " i lover og " + number(regs.with_forms || 0) + " av paragrafene i forskrifter som lovhjemmel. Det gjelder " + plural(laws.forms, "skjema", "skjemaer") + " for lover og " + plural(regs.forms, "skjema", "skjemaer") + " for forskrifter.") : null,
    el("p", {}, "Eier du et skjema eller en tjeneste som hviler på en av dem, er det endringen du bør lese. Tallene sier bare at noe er knyttet til paragrafen, ikke at endringen betyr noe for det."),
    el("p", {}, el("strong", {}, "Vis: "), choice(null, kind, "alle"), Object.keys(CHANGED_ON).filter(there).map(o => [" · ", choice(o, kind, CHANGED_ON[o])])),
    el("p", {}, el("strong", {}, "Fra: "), choice(on, null, "lover og forskrifter"), Object.keys(CHANGED_KIND).map(k => [" · ", choice(on, k, CHANGED_KIND[k][1])])),
    el("details", {}, el("summary", {}, "Dette ser ikke listen"), el("ul", {},
      el("li", {}, "I " + plural(laws.documents_with_no_section_listed, "lov", "lover") + " og " + plural(regs.documents_with_no_section_listed, "sentral forskrift", "sentrale forskrifter") + " nevner ingen note under en paragraf den siste endringen. For " + number(laws.of_them_with_a_note_on_a_larger_part) + " av lovene" + " og " + number(regs.of_them_with_a_note_on_a_larger_part)
        + " av forskriftene står den i en note under et kapittel, et vedlegg eller hele dokumentet. Den noten sier ikke hvilke paragrafer det gjelder."),
      el("li", {}, "Har et kapittel ingen nummererte paragrafer, er kapitlet selv paragrafen her, og noten under det teller."),
      el("li", {}, "En paragraf som ble opphevet helt, kan være borte fra filene og står da ikke her. At en paragraf eller en forskrift mangler, betyr ikke at den er opphevet."),
      el("li", {}, "Bare den siste endringen i hver lov og forskrift er med. Lokale forskrifter er ikke med."),
      there("forms") ? el("li", {}, "Et skjema som bare oppgir hele loven eller forskriften, og ingen paragraf, er ikke koblet til noen paragraf her.") : null,
      el("li", {}, "Filene fra én dag er lest. To dager er ikke sammenlignet."))),
    el("p", { class: "soft" }, link("changes", "Se alle sist endrede lover og forskrifter, og feedene"), "."),
    laws.with_forms ? el("p", {}, link("arbeidsbenk/naering", "Lag et kundevarsel om en lovendring et skjema bygger på")) : null,
    caveats(body), wrap);
  foot(body);
}
async function changedDocumentView(id) {
  const movedOn = pageWatch();
  const [doc, body] = await Promise.all([api("/documents/" + enc(id)), api("/documents/" + enc(id) + "/changed-sections")]);
  if (movedOn()) return;
  const d = doc.data, first = body.data[0], it = d.kind === "law" ? "loven" : "forskriften", days = [...new Set(body.data.map(r => r.applies_from))].sort();
  visit(short(docName(d.title, d.short_title), 24) + " · endrede paragrafer");
  show(trailBar(), el("p", { class: "overline" }, "Paragrafer der noten nevner den siste endringen av " + it), el("h1", { class: "small" }, link("document/" + enc(id), docName(d.title, d.short_title))),
    atLovdata(d),
    first ? el("p", { class: "lead" }, "Lovdatas noter nevner ", [...new Set(body.data.map(r => r.act_href))].map((href, i) => [i ? ", " : "", announced(href, changeWords(d.kind, href))]), " under " + number(body.data.length)
        + (body.data.length === 1 ? " paragraf" : " paragrafer") + (days.length === 1 && days[0] ? ". Endringen " + (notBegun(days[0]) ? "trer i kraft " : "gjelder fra ") + day(days[0]) + "." : days.length > 1 ? ". Datoen er ikke den samme for alle, og står ved hver paragraf." : ".")
        + (body.data.some(effectWords) ? " Noten sier også noe om når endringen har virkning. Det står ved paragrafene." : ""))
      : el("p", { class: "lead" }, "Ingen note under en paragraf nevner den siste endringen av " + it + ". Det sier ikke at ingenting ble endret. En paragraf som er opphevet helt, kan være borte fra filene, og en note under et kapittel eller et vedlegg sier ikke hvilke paragrafer den gjelder."),
    el("ul", { class: "list" }, body.data.map(r => el("li", {}, dayUnknown(r) || notBegun(r.applies_from) || (days.length > 1 && r.applies_from) ? el("span", { class: "tag" }, dayTag(r)) : null, link("section/" + enc(r.section_id), sectionWords(r)), roleWords(r.roles) ? el("span", { class: "soft" }, " (nevnt" + roleWords(r.roles) + ")") : null, dayWords(r) ? el("div", { class: "soft" }, dayWords(r), announcementLink(r)) : null, restsOn(r) ? el("div", { class: "soft" }, restsOn(r)) : null, consequence.way(r.section_id)))),
    body.data.length ? consequence.ofChange(body.data.map(r => r.section_id)) : null,
    caveats(body));
  foot(body);
}
