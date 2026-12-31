// ---- the landing page of an area of work (issue #159): what is going on, what has to be decided, and what lies ready to work on ----
// #for/<role> is the address, and the start page shows the same when the reader has chosen the role. The kommuneleder has the kommune's own page.
// The text is a brief a model wrote before the build (/v1/role-briefs), drawn in the same box as a kommune's. The list under it is
// read from the build when the page opens, and has nothing of AI's in it. A part that did not come says so, and never that nothing is there.
const rolePage = (() => {
  const SHOWN = 5;
  // Where each role takes a decision further: the workbench where there is one, otherwise the list the work starts from.
  const ON = { folkevalgt: ["formotet", "Gjør deg klar til møtet"], departement: ["arbeidsbenk/departement", "Lag et oppdrag til en etat"],
    utreder: ["arbeidsbenk/paragraf", "Utred alternativene for en paragraf på arbeidsbenken"], horingsinstans: ["horinger", "Velg en høring og skriv svaret på arbeidsbenken"], storting: ["arbeidsbenk/stortinget", "Lag et bakgrunnsnotat om en paragraf"],
    naering: ["arbeidsbenk/naering", "Lag et kundevarsel om en endring"], jurist: ["arbeidsbenk/jurist", "Gå gjennom pliktene i en lov"], skjemaeier: ["arbeidsbenk/skjema", "Gå gjennom skjemaene på arbeidsbenken"],
    bedrift: ["arbeidsbenk/bedrift", "Lag en plan for rapporteringen"], innbygger: ["arbeidsbenk/innbygger", "Få et utkast til et spørsmål eller en klage"] };
  const law = r => docName(r.title, r.short_title), changed = r => "Den siste endringen av " + (r.kind === "law" ? "loven" : "forskriften") + (r.applies_from ? (r.day_from === "note" ? notBegun(r.applies_from) ? " trer i kraft for paragrafen " : " gjelder paragrafen fra " : notBegun(r.applies_from) ? " trer i kraft " : " gjelder fra ") + day(r.applies_from) : " nevner paragrafen, " + (dayUnknown(r) ? DAY_UNKNOWN : "uten dato"));
  const row = (to, words, under, ...more) => el("li", {}, to ? link(to, words) : words, under ? el("div", { class: "soft" }, under) : null, more);
  const sectionRow = (under, at = "section/") => r => row(at + enc(r.section_id), law(r) + " " + sectionLabel(r.number, r.section_title), changed(r) + under(r));
  const changedList = async (get, on, title, lead, under, all, words, at, kind) => { const body = await get("/changed-sections", { on, limit: SHOWN, ...(kind ? { kind } : {}) });
    return { title, lead, rows: body.data.map(sectionRow(under, at)), all: [all, words] }; };
  const several = (n, one, many) => number(n) + " " + (n === 1 ? one : many);
  // Each gives the heading, one line on what the list is, the rows, and the way to all of them.
  const READY = {
    folkevalgt: async get => { const [body, all] = await Promise.all([get("/decision-sheets"), get("/kommuner")]), names = new Map(all.data.map(k => [k.region_code, k.region_name])), home = mineKommune();
      const cases = body.data.filter(s => s.region_code && kiMarked(s)).sort((a, b) => (home ? (b.region_code === home.code) - (a.region_code === home.code) : 0));
      return { title: "Saker å gjøre seg klar til", lead: "Sakene er skrevet av KI. Ikke validert. Vi har saker for bare noen få kommuner ennå.", all: ["formotet", "Se alle sakene"], more: el("p", {}, link(caseAt(home ? home.code : ""), "Sjekk sakspapirene du har fått, også når kommunen din ikke er med her")), rows: cases.slice(0, SHOWN).map(s => row(meetingAddress(s), s.question, names.get(s.region_code) || "")) }; },
    departement: async get => { const all = (await get("/ministries")).data.filter(m => /departementet$|^Statsministerens kontor$/.test(m.ministry));   // Lovdata names Stortinget here too
      return { title: "Siden til hvert departement", lead: "Velg departementet ditt. Lovene og forskriftene er dem Lovdata oppgir at departementet har ansvar for. " + REGULATIONS_HOLD, all: ["departementer", "Se departementene side om side"],
        rows: all.sort((a, b) => a.ministry.localeCompare(b.ministry, "nb")).map(m => row("departementer/" + enc(m.ministry), m.ministry, several(m.laws, "lov", "lover") + " · " + several(m.regulations, "sentral forskrift", "sentrale forskrifter"))) }; },
    utreder: async get => { const begun = [];   // the list has the latest day first, so those still to come are passed over (issue #1037)
      for (let after = null, first = true; first || (after && begun.length < SHOWN); first = false) { const body = await get("/changed-sections", { limit: 200, after });
        begun.push(...body.data.filter(r => r.applies_from && !notBegun(r.applies_from))); after = body.page.next_after; }
      return { title: "Paragrafer som nylig er endret", lead: "Velg en og se hva som bygger på den, hvem den berører, og alternativene. Endringer som ikke har begynt å gjelde, står bare i listen over alle.", all: ["changed-sections", "Se alle endrede paragrafer"],
        rows: begun.slice(0, SHOWN).map(r => row("arbeidsbenk/paragraf/" + enc(r.section_id), law(r) + " " + sectionHeadWithTitle(r.number, r.section_title), changed(r))) }; },
    horingsinstans: async get => { const body = await get("/hearings"), d = body.data, now = Date.now(), sent = d.ministry_consultations, dated = (sent || []).some(c => c.deadline), saved = listSaved(sent);
      return { title: "Høringer du kan svare på", lead: dated ? "Åpne høringer i Stortinget og fra departementene, den nærmeste fristen øverst." : "Åpne høringer i Stortinget først, den nærmeste fristen øverst. Så de nyeste fra departementene. Der står fristen hos regjeringen.no, og den kan ha gått ut.", all: ["horinger", "Se alle høringene"], more: el("p", {}, "Er det ingen høring om saken? Innbyggere kan også sende et ", link("section/" + enc("section:2018-06-22-83:kapittel-3-kapittel-1-paragraf-1"), "innbyggerforslag"), " til kommunestyret."),
        without: sent ? null : "Vi fikk ikke hentet høringene fra departementene da siden ble bygget. Det kan finnes åpne høringer som ikke står her.",
        none: openWords([], sent), note: hasBothDays(body) ? bothDays(body, "listen hos regjeringen.no").join("") : saved ? "Høringene fra departementene er fra listen hos regjeringen.no" + savedWords(saved) : stortingWords(body),
        rows: [...openOnes(d, now).slice(0, SHOWN).map(h => row("arbeidsbenk/horing/" + enc(h.id), hearingTitle(h), (h.committee || h.ministry) + (asksFirst(h, now) ? " · be om å delta innen " : " · frist ") + dayAndHour(nextDeadline(h, now)) + ", " + daysLeft(nextDeadline(h, now), now))),
          ...(dated ? [] : undated(d).slice(0, SHOWN)).map(c => row("arbeidsbenk/horing/" + enc(c.id), c.title, "Lagt ut " + day(c.published)))] }; },
    storting: async get => { const body = await get("/law-decisions", { limit: SHOWN });
      return { title: "Siste lovvedtak", lead: "Forslaget, innstillingen, behandlingen og voteringene for hver sak.", all: ["law-decisions", "Se alle lovvedtakene"],
        rows: body.data.map(r => row("law-decision/" + enc(r.law_decision_id), r.case_title, r.act_short_title || null)), more: el("p", {}, link("landet", "Se kravene til kommunene og økonomien deres for hele landet")) }; },
    naering: get => changedList(get, "forms", "Endrede paragrafer som skjemaer bygger på", "Hvert skjema oppgir paragrafen som hjemmel. Vi vet ikke om endringen betyr noe for skjemaet. Bare lover står her: Forskriftene står i listen over endrede paragrafer.", r => " · " + several(r.forms, "skjema", "skjemaer"), "arbeidsbenk/naering", "Se alle, etter når endringen gjelder", "arbeidsbenk/naering/", "law"),   // the workbench has no notes of a regulation yet
    jurist: get => changedList(get, "duties", "Endrede paragrafer som kan legge en plikt på kommunen", "Et program har funnet ord som kan bety en plikt. Ingen har validert treffene.", () => "", "changed-sections/duties", "Se alle med mulige plikter"),
    // Counted as the workbench of the agency counts them (issue #1030)
    skjemaeier: async get => { const [forms, links] = await Promise.all([get("/forms", null, everyRow), get("/form-links", null, everyRow)]), by = new Map();
      for (const f of formRows(forms.data, links.data)) if (f.owner_organisation_number && toLookAt(f)) by.set(f.owner_organisation_number, { name: f.owner_name, forms: (by.get(f.owner_organisation_number) || { forms: 0 }).forms + 1 });
      const rows = [...by].sort((a, b) => a[1].name.localeCompare(b[1].name, "nb"));
      return { title: "Skjemaer der noen bør se på hjemmelen", lead: several(rows.length, "etat", "etater") + " har skjemaer med en hjemmel vi ikke fant, eller der navnet og koden viser til ulike lover. Det betyr ikke at hjemmelen er opphevet: Loven kan mangle hos oss.", all: ["arbeidsbenk/skjema", "Velg etaten din"],
        rows: [], more: el("details", {}, el("summary", {}, "Se etatene i alfabetisk rekkefølge"), el("ul", { class: "list" }, rows.map(([n, a]) => row("arbeidsbenk/skjema/etat-" + enc(n), a.name, several(a.forms, "skjema", "skjemaer"))))) }; },
    // The register's own estimate of how many are sent in decides which stand here, so a form without one is not on this list: no estimate is not 0. Whether a form concerns the reader's firm is for the reader to see on its page.
    bedrift: async get => { const body = await get("/forms", null, everyRow), most = body.data.filter(f => f.submissions_per_year > 0).sort((a, b) => b.submissions_per_year - a.submissions_per_year).slice(0, SHOWN);
      return { title: "Skjemaene det sendes inn flest av", lead: "Tallene er etatenes egne anslag i Oppgaveregisteret. At et skjema står her, betyr ikke at det gjelder din bedrift.", all: ["forms", "Se alle skjemaene, og søk i dem"],
        none: "Skjemaene her har ikke noe anslag for hvor mange som sendes inn.", rows: most.map(f => row("form/" + enc(f.id), f.title, f.owner_name + " · om lag " + several(f.submissions_per_year, "innsending", "innsendinger") + " i året" + (f.only_with_employees ? " · bare for dem som har ansatte" : ""))), more: el("p", {}, link("kommende-endringer/alle", "Se lovendringer som er vedtatt og ennå ikke gjelder")) }; },
    innbygger: async get => { const body = await get("/service-types", null, everyRow), home = mineKommune(), right = t => t.legal_basis.find(b => b.role === "right" && b.in_build), rows = body.data.filter(right).sort((a, b) => a.label.localeCompare(b.label, "nb"));
      const item = t => { const b = right(t); return row("service-type/" + enc(t.id), t.label, (t.recipients ? "For: " + lowerFirst(t.recipients) + " · " : "") + docName(b.document_title, b.document_short_title) + " " + sectionHead(b.section_number)); };
      return { title: "Tjenester der loven gir noen en rett", lead: "KI har lest lovene og koblet tjenestene til paragrafene. Ikke validert, og listen er ikke fullstendig. Om retten gjelder deg, avhenger av vilkårene i paragrafen.", all: ["service-types", "Se alle tjenestene"],
        rows: [], more: [rows.length ? el("details", {}, el("summary", {}, rows.length === 1 ? "Se tjenesten" : "Se de " + number(rows.length) + " tjenestene i alfabetisk rekkefølge"), el("ul", { class: "list" }, rows.map(item))) : null, home && home.name ? el("p", {}, link("kommune/" + enc(home.code), "Se tjenestene i " + home.name)) : null] }; },
  };
  async function ready(role, box) {
    let d = null; const from = [];   // where the list's own answers come from, said beside the list
    const get = async (path, params, ask = api) => { const body = await (params ? ask(path, params) : ask(path)); from.push(...(body.provenance || [])); return body; };
    try { d = await READY[role](get); } catch (error) { box.replaceChildren(error && error.failed ? notFetched("listen over det som ligger klart", () => ready(role, box)) : ""); return; }
    box.replaceChildren(el("section", { class: "block ready", "aria-labelledby": "klart-tittel" }, el("p", { class: "overline" }, "Klart til å arbeide med"), el("h2", { id: "klart-tittel" }, d.title), el("p", { class: "soft" }, d.lead), openableSources(from),
      d.rows.length ? el("ul", { class: "list" }, d.rows) : d.none ? el("p", {}, d.none) : null, d.note ? el("p", { class: "soft" }, d.note) : null, d.without ? el("p", { class: "note" }, d.without) : null, d.more, el("p", {}, link(...d.all))));
  }
  async function said(role, box) {
    let all = null;
    try { all = await api("/role-briefs"); } catch (error) { if (error && error.failed) { box.replaceChildren(notFetched("oppsummeringen", () => said(role, box))); return; } }
    const b = all && all.data.find(x => x.role === role);
    box.replaceChildren(b ? brief.draw(b, ROLES[role].name.toLowerCase(), null, () => el("p", { class: "go" }, link(...ON[role]))) : el("p", { class: "note" }, "Dette bygget har ingen oppsummering for dette området."));
    const first = box.querySelector(".ki-top > :last-child details");   // the first decision stands open, so that a reader sees at once that there are alternatives with something for and against each. The column before it holds the claims, with the ground under each
    if (first) first.open = true;
  }
  // The choice of a kommune and a topic is code of its own, which comes when this page is opened (topics.js, issue #1072).
  const chooser = box => fetchPart("council").then(() => topicPages.chooseHere(box), () => box.replaceChildren(notFetched("temaene", () => chooser(box))));
  // The two parts of the page, filled when the answers are there. The kommuneleder has none: the kommune's page does the same with the kommune's own figures.
  function parts(role) {
    if (!READY[role]) return null;
    const waits = () => el("div", {}, el("p", { class: "soft", role: "status" }, "Henter …")), top = waits(), under = waits();
    under.setAttribute("data-own-sources", "");   // the list names its own sources, so foot() puts no line of the build's sources under the heading, over a challenge that rests on others
    const choose = role === "folkevalgt" ? el("div", {}) : null;   // the member of a kommunestyre starts by choosing a kommune, a topic or both (topics.js)
    return { nodes: [choose, top, under].filter(Boolean), done: Promise.all([choose ? chooser(choose) : null, said(role, top), ready(role, under)]) };
  }
  return { parts };
})();
