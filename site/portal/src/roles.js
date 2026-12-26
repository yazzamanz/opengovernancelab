// ---- the landing page of a role (issue #159): what is going on, what has to be decided, and what lies ready to work on ----
// #for/<role> is the address, and the start page shows the same when the reader has chosen the role. The kommuneleder has the kommune's own page.
// The text is a brief a model wrote before the build (/v1/role-briefs), drawn in the same box as a kommune's. The list under it is
// read from the build when the page opens, and has nothing of AI's in it. A part that did not come says so, and never that nothing is there.
const rolePage = (() => {
  const SHOWN = 5;
  // Where each role takes a decision further: the workbench where there is one, otherwise the list the work starts from.
  const ON = { folkevalgt: ["formotet", "Gjør deg klar til møtet"], departement: ["arbeidsbenk/departement", "Lag et oppdrag til en etat"],
    utreder: ["arbeidsbenk/paragraf", "Utred alternativene for en paragraf på arbeidsbenken"], horingsinstans: ["horinger", "Velg en høring og skriv svaret på arbeidsbenken"], storting: ["arbeidsbenk/stortinget", "Lag et bakgrunnsnotat om en paragraf"],
    naering: ["arbeidsbenk/naering", "Lag et kundevarsel om en endring"], jurist: ["arbeidsbenk/jurist", "Gå gjennom pliktene i en lov"], skjemaeier: ["arbeidsbenk/skjema", "Gå gjennom skjemaene på arbeidsbenken"] };
  const law = r => docName(r.title, r.short_title), changed = r => "Loven sist endret" + (r.in_force ? " med virkning fra " + day(r.in_force) : "");
  const row = (to, words, under, ...more) => el("li", {}, to ? link(to, words) : words, under ? el("div", { class: "soft" }, under) : null, more);
  const sectionRow = (under, at = "section/") => r => row(at + enc(r.section_id), law(r) + " " + sectionHead(r.number) + (sectionOwnTitle(r.number, r.section_title) ? " " + sectionOwnTitle(r.number, r.section_title) : ""), changed(r) + under(r));
  const changedList = async (get, on, title, lead, under, all, words, at) => { const body = await get("/changed-sections", { on, limit: SHOWN });
    return { title, lead, rows: body.data.map(sectionRow(under, at)), all: [all, words] }; };
  const several = (n, one, many) => number(n) + " " + (n === 1 ? one : many);
  // Each gives the heading, one line on what the list is, the rows, and the way to all of them.
  const READY = {
    folkevalgt: async get => { const [body, all] = await Promise.all([get("/decision-sheets"), get("/kommuner")]), names = new Map(all.data.map(k => [k.region_code, k.region_name])), home = mineKommune();
      const cases = body.data.filter(s => s.region_code && kiMarked(s)).sort((a, b) => (home ? (b.region_code === home.code) - (a.region_code === home.code) : 0));
      return { title: "Saker å gjøre seg klar til", lead: "Sakene er skrevet av KI. Ikke validert. Vi har saker for bare noen få kommuner ennå.", all: ["formotet", "Se alle sakene"], more: el("p", {}, link(caseAt(home ? home.code : ""), "Sjekk sakspapirene du har fått, også når kommunen din ikke er med her")), rows: cases.slice(0, SHOWN).map(s => row(meetingAddress(s), s.question, names.get(s.region_code) || "")) }; },
    departement: async get => { const all = (await get("/ministries")).data.filter(m => /departementet$|^Statsministerens kontor$/.test(m.ministry));   // Lovdata names Stortinget here too
      return { title: "Siden til hvert departement", lead: "Velg departementet ditt. Lovene og forskriftene er dem Lovdata oppgir at departementet har ansvar for.", all: ["departementer", "Se departementene side om side"],
        rows: all.sort((a, b) => a.ministry.localeCompare(b.ministry, "nb")).map(m => row("departementer/" + enc(m.ministry), m.ministry, several(m.laws, "lov", "lover") + " · " + several(m.regulations, "sentral forskrift", "sentrale forskrifter"))) }; },
    utreder: async get => { const body = await get("/changed-sections", { limit: SHOWN });
      return { title: "Paragrafer som nylig er endret", lead: "Velg en og se hva som bygger på den, hvem den berører, og alternativene.", all: ["changed-sections", "Se alle endrede paragrafer"],
        rows: body.data.map(r => row("arbeidsbenk/paragraf/" + enc(r.section_id), law(r) + " " + sectionHead(r.number), changed(r))) }; },
    horingsinstans: async get => { const d = (await get("/hearings")).data, now = Date.now(), sent = d.ministry_consultations, dated = (sent || []).some(c => c.deadline), saved = listSaved(sent);
      return { title: "Høringer du kan svare på", lead: dated ? "Åpne høringer i Stortinget og fra departementene, den nærmeste fristen øverst." : "Åpne høringer i Stortinget først, den nærmeste fristen øverst. Så de nyeste fra departementene. Der står fristen hos regjeringen.no, og den kan ha gått ut.", all: ["horinger", "Se alle høringene"],
        without: sent ? null : "Vi fikk ikke hentet høringene fra departementene da siden ble bygget. Det kan finnes åpne høringer som ikke står her.",
        none: openWords([], sent), note: saved ? "Høringene fra departementene er fra listen hos regjeringen.no" + savedWords(saved) : null,
        rows: [...openOnes(d, now).slice(0, SHOWN).map(h => row("arbeidsbenk/horing/" + enc(h.id), hearingTitle(h), (h.committee || h.ministry) + " · frist " + dayAndHour(hearingEnd(h)) + ", " + daysLeft(hearingEnd(h), now))),
          ...(dated ? [] : undated(d).slice(0, SHOWN)).map(c => row("arbeidsbenk/horing/" + enc(c.id), c.title, "Lagt ut " + day(c.published)))] }; },
    storting: async get => { const body = await get("/law-decisions", { limit: SHOWN });
      return { title: "Siste lovvedtak", lead: "Forslaget, innstillingen, behandlingen og voteringene for hver sak.", all: ["law-decisions", "Se alle lovvedtakene"],
        rows: body.data.map(r => row("law-decision/" + enc(r.law_decision_id), r.case_title, r.act_short_title || null)), more: el("p", {}, link("landet", "Se kravene til kommunene og økonomien deres for hele landet")) }; },
    naering: get => changedList(get, "forms", "Endrede paragrafer som skjemaer bygger på", "Hvert skjema oppgir paragrafen som hjemmel. Vi vet ikke om endringen betyr noe for skjemaet.", r => " · " + several(r.forms, "skjema", "skjemaer"), "arbeidsbenk/naering", "Se alle, etter når endringen gjelder", "arbeidsbenk/naering/"),
    jurist: get => changedList(get, "duties", "Endrede paragrafer som kan legge en plikt på kommunen", "Et program har funnet ord som kan bety en plikt. Ingen har validert treffene.", () => "", "changed-sections/duties", "Se alle med mulige plikter"),
    skjemaeier: async get => { const [forms, links] = await Promise.all([get("/forms", null, everyRow), get("/forms-not-in-packs", null, everyRow)]), owner = new Map(forms.data.map(f => [f.id, f])), by = new Map();
      for (const l of links.data) { const f = owner.get(l.form_id); if (f && f.owner_organisation_number) by.set(f.owner_organisation_number, { name: f.owner_name, forms: (by.get(f.owner_organisation_number) || { forms: new Set() }).forms.add(f.id) }); }
      const rows = [...by].sort((a, b) => a[1].name.localeCompare(b[1].name, "nb"));
      return { title: "Skjemaer med en hjemmel vi ikke finner i dataene", lead: several(rows.length, "etat", "etater") + " har slike skjemaer. Det betyr ikke at hjemmelen er feil eller opphevet: Loven kan mangle hos oss.", all: ["arbeidsbenk/skjema", "Velg etaten din"],
        rows: [], more: el("details", {}, el("summary", {}, "Se etatene i alfabetisk rekkefølge"), el("ul", { class: "list" }, rows.map(([n, a]) => row("arbeidsbenk/skjema/etat-" + enc(n), a.name, several(a.forms.size, "skjema", "skjemaer"))))) }; },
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
    box.replaceChildren(b ? brief.draw(b, ROLES[role].name.toLowerCase(), null, () => el("p", { class: "go" }, link(...ON[role]))) : el("p", { class: "note" }, "Dette bygget har ingen oppsummering for denne rollen."));
    const first = box.querySelector(".ki-top > :last-child details");   // the first decision stands open, so that a reader sees at once that there are alternatives with something for and against each. The column before it holds the claims, with the ground under each
    if (first) first.open = true;
  }
  // The two parts of the page, filled when the answers are there. The kommuneleder has none: the kommune's page does the same with the kommune's own figures.
  function parts(role) {
    if (!READY[role]) return null;
    const waits = () => el("div", {}, el("p", { class: "soft", role: "status" }, "Henter …")), top = waits(), under = waits();
    under.setAttribute("data-own-sources", "");   // the list names its own sources, so foot() puts no line of the build's sources under the heading, over a challenge that rests on others
    const choose = role === "folkevalgt" ? el("div", {}) : null;   // the member of a kommunestyre starts by choosing a kommune, a topic or both (topics.js)
    return { nodes: [choose, top, under].filter(Boolean), done: Promise.all([choose ? topicPages.chooseHere(choose) : null, said(role, top), ready(role, under)]) };
  }
  return { parts };
})();
