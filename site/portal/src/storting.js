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
async function lawDecisionsView() {
  const list = el("ol", { class: "list" }), wrap = el("div", {}, list);
  const load = async (after, button) => {
    const body = await api("/law-decisions", { limit: 100, after });
    list.append(...body.data.map(r => el("li", {}, link("law-decision/" + enc(r.law_decision_id), r.act_title || r.case_title),
      el("span", { class: "tag", style: "margin-left:8px" }, decisionWords(r.law_decision_id)),
      el("div", { class: "soft" }, r.act_id ? "Kunngjort som " + actWords(r.act_id.replace(/^law:/, "lov/")) : "Ingen lov i Norsk Lovtidend oppgir dette vedtaket ennå",
        r.last_event ? " · siste hendelse i saken " + day(r.last_event) : "", " · ", number(r.votes) + (r.votes === 1 ? " votering" : " voteringer")))));
    if (button) button.remove();
    const next = more(body, load); if (next) wrap.append(next);
    return body;
  };
  const body = await load(null, null);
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
async function lawDecisionView(id) {
  const body = await api("/law-decisions/" + enc(id));
  const d = body.data, words = decisionWords(d.law_decision_id);
  visit(words);
  const act = a => el("li", {}, a.in_build ? link("document/" + enc(a.act_id), a.title || actWords(a.act_id.replace(/^law:/, "lov/"))) : (a.title || actWords(a.act_id.replace(/^law:/, "lov/"))),
    el("span", { class: "tag", style: "margin-left:8px" }, actWords(a.act_id.replace(/^law:/, "lov/"))),
    el("div", { class: "soft" }, a.named.flatMap((n, i) => [i ? " · " : "", outside(n.url, n.text)]), a.proposed_by ? " · fremmet av " + a.proposed_by : "",
      a.in_build ? "" : " · loven er ikke blant gjeldende lover i dataene (en endringslov står ikke der)"));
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
    caseHearings(c.hearings),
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
      r.referred_by_others ? number(r.referred_by_others) + " henvisninger og hjemler fra andre dokumenter lander på dokumentet eller paragrafer i det." : "Ingen andre dokumenter viser til det i datagrunnlaget.",
      r.forms ? [" ", el("strong", {}, number(r.forms) + (r.forms === 1 ? " skjema" : " skjemaer") + " i Oppgaveregisteret oppgir dokumentet eller en paragraf i det som lovhjemmel.")] : null));
}
async function changesView() {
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
  const feedWords = { "feed/changes.xml": "alle endrede lover og forskrifter", "feed/changes-with-forms.xml": "bare dem som skjemaer hviler på" };
  visit("Sist endret");
  show(trailBar(), el("p", { class: "overline" }, "Første steg mot varsling"), el("h1", { class: "small" }, "Sist endrede lover og forskrifter"),
    el("p", { class: "lead" }, "Dokumentene er ordnet etter dagen siste endring gjelder fra, nyeste først, med det som henger på hvert av dem. Listen bygger på det Lovdatas filer selv sier om endringer."),
    el("p", { class: "soft" }, "For lover står det hvor mange paragrafer som nevner endringen i sin note. For forskrifter står det ikke: notene under forskrifter er ikke lest. ",
      link("changed-sections", "Se paragrafene samlet, med skjemaene som hviler på dem"), ". ", link("kommende-endringer/alle", "Se det som er vedtatt, men ennå ikke gjelder"), "."),
    feeds.length ? el("p", {}, el("strong", {}, "Følg med: "), "listen finnes som feed (Atom) du kan abonnere på i et feed-program: ",
      feeds.map((f, i) => [i ? " · " : "", el("a", { href: f, type: "application/atom+xml" }, feedWords[f] || f)]),
      ". Feeden oppdateres når et nytt bygg legges ut, og sier ikke hva en endring gikk ut på.") : null,
    wrap, caveats(body));
  foot(body);
}
// What rests on a changed section, in words. The service types and the duty candidates are the project's own drafts and are marked.
function restsOn(r) {
  const parts = [];
  if (r.forms) parts.push(el("strong", {}, number(r.forms) + (r.forms === 1 ? " skjema oppgir" : " skjemaer oppgir") + " paragrafen som lovhjemmel"));
  if (r.service_types) parts.push([number(r.service_types) + (r.service_types === 1 ? " tjenestetype er" : " tjenestetyper er") + " lest ut av den ", el("span", { class: "tag warn merke-ikke-validert" }, "Ikke validert")]);
  if (r.duty_candidates) parts.push(["mulig kommuneplikt ", el("span", { class: "tag warn merke-ikke-validert" }, "Ikke validert")]);
  return parts.length ? parts.map((x, i) => [i ? " · " : "", x]) : null;
}
const sectionWords = r => /^art\.?\s/i.test(r.section_title || "") ? sectionName(r.number) : sectionLabel(r.number, r.section_title, "art. ");
const CHANGED_ON = { forms: "med skjema", "service-types": "med tjenestetype (utkast)", duties: "mulig kommuneplikt (utkast)" };
async function changedSectionsView(on) {
  if (on && !CHANGED_ON[on]) on = null;
  const list = el("ul", { class: "list" }), wrap = el("div", {}, list);
  const load = async (after, button) => {
    const body = await api("/changed-sections", { limit: 100, after, ...(on ? { on } : {}) });
    list.append(...body.data.map(r => el("li", {}, r.in_force ? el("span", { class: "tag" }, day(r.in_force)) : null, link("section/" + enc(r.section_id), sectionWords(r)),
      " i ", link("document/" + enc(r.document_id), docName(r.title, r.short_title)),
      el("div", { class: "soft" }, "Noten nevner " + changeWords("law", r.act_href) + roleWords(r.roles) + ". ", restsOn(r)), consequence.way(r.section_id))));
    if (button) button.remove();
    const next = more(body, load); if (next) wrap.append(next);
    return body;
  };
  const body = await load(null, null), t = body.page;
  const counts = { forms: t.with_forms, "service-types": t.with_service_types, duties: t.with_duty_candidates };
  const choice = (key, words, n) => (key || null) === (on || null) ? el("strong", {}, words + " (" + number(n) + ")") : link("changed-sections" + (key ? "/" + key : ""), words + " (" + number(n) + ")");
  visit("Endrede paragrafer");
  show(trailBar(), el("p", { class: "overline" }, "Varsel når en lov endres"), el("h1", { class: "small" }, "Paragrafer der noten nevner lovens siste endring"),
    el("p", { class: "lead" }, "Lovens hode sier hvilken lov som endret den sist, og noten under en paragraf sier hvilke lover som har endret paragrafen. Her står paragrafene der de to nevner samme lov: "
      + number(t.sections) + " paragrafer i " + number(t.laws) + " lover, nyeste endring først."),
    el("p", {}, "Eier du et skjema eller en tjeneste som hviler på en av dem, er det endringen du bør lese. Tallene sier bare at noe er knyttet til paragrafen, ikke at endringen betyr noe for det."),
    el("p", {}, el("strong", {}, "Vis: "), choice(null, "alle", t.sections),
      Object.keys(CHANGED_ON).filter(k => counts[k] !== null && counts[k] !== undefined).map(k => [" · ", choice(k, CHANGED_ON[k], counts[k])])),
    el("p", { class: "soft" }, "Filene fra én dag er lest; to dager er ikke sammenlignet. En paragraf som endringsloven opphevet helt, kan være borte og står da ikke her. Forskrifter er ikke med. ",
      link("changes", "Se alle sist endrede lover og forskrifter, og feedene"), "."),
    counts.forms ? el("p", {}, link("arbeidsbenk/naering", "Lag et kundevarsel om en endring et skjema bygger på")) : null,
    caveats(body), wrap);
  foot(body);
}
async function changedDocumentView(id) {
  const [doc, body] = await Promise.all([api("/documents/" + enc(id)), api("/documents/" + enc(id) + "/changed-sections")]);
  const d = doc.data, first = body.data[0];
  visit(short(docName(d.title, d.short_title), 24) + " · endrede paragrafer");
  show(trailBar(), el("p", { class: "overline" }, "Paragrafer der noten nevner lovens siste endring"), el("h1", { class: "small" }, link("document/" + enc(id), docName(d.title, d.short_title))),
    atLovdata(d),
    first ? el("p", { class: "lead" }, "Lovdatas noter nevner ", [...new Set(body.data.map(r => r.act_href))].map((href, i) => [i ? ", " : "", announced(href, changeWords("law", href))]), " under " + number(body.data.length)
        + (body.data.length === 1 ? " paragraf" : " paragrafer") + (first.in_force ? ". Endringen gjelder fra " + day(first.in_force) + "." : "."))
      : el("p", { class: "lead" }, "Ingen note under en paragraf nevner lovens siste endring. Det sier ikke at ingenting ble endret: en paragraf som er opphevet helt, kan være borte fra filene, og notene under forskrifter er ikke lest."),
    el("ul", { class: "list" }, body.data.map(r => el("li", {}, link("section/" + enc(r.section_id), sectionWords(r)), roleWords(r.roles) ? el("span", { class: "soft" }, " (nevnt" + roleWords(r.roles) + ")") : null, restsOn(r) ? el("div", { class: "soft" }, restsOn(r)) : null, consequence.way(r.section_id)))),
    body.data.length ? consequence.ofChange(body.data.map(r => r.section_id)) : null,
    caveats(body));
  foot(body);
}
