// ---- the workbench for a body that is asked for its view (issue #162): from one consultation to a draft answer ---------------------
// The list with the deadlines is #horinger (hearings.js). The view is the reader's own and is never written or proposed here, and no
// text says what the receiver will do. Without a view the text says that it is missing. "No" ends in a short note for the reader's file.
const ANSWERS = [["alone", "Ja, vi svarer alene"], ["with", "Ja, sammen med andre"], ["no", "Nei, vi svarer ikke"]];
const VIEWS = [["for", "Vi støtter forslaget."], ["changes", "Vi støtter forslaget med endringer."], ["against", "Vi støtter ikke forslaget."], ["open", "Vi tar ikke stilling, men har merknader."]];
const hearingAnswer = (() => {
  const NOT_DATED = "Hentet da nettsiden ble bygget. Vi vet ikke hvilken dag den ble hentet";
  const FACT = "Fakta", OWN = "Vår tekst";
  // The consultation in the same few fields, whether it is a committee's or a ministry's. `now` is the reader's own clock.
  function matterOf(h, now) {
    const storting = !!h.cases, title = storting ? h.cases[0].title : h.title, ref = { publisher: storting ? "Stortinget" : "regjeringen.no", title: storting ? "Høring i " + lowerFirst(h.committee || "komiteen") + ": " + title : title, url: h.url, date: (storting ? "" : "Lagt ut " + day(h.published) + ". ") + (h.list_saved ? "Fra listen hos regjeringen.no, lagret " + day(h.list_saved) : NOT_DATED) };
    const facts = storting ? [h.cases.map((c, i) => (i ? "Høringen gjelder også: " : (h.committee || "En komité i Stortinget") + (h.written ? " ber om skriftlige innspill til: " : " holder muntlig høring om: ")) + "«" + c.title + "»" + (c.reference ? ", " + c.reference : "") + "."),
      !h.written && h.start ? ["Høringen holdes " + day(h.start) + "." + (h.request_deadline ? (Date.parse(h.request_deadline) >= now ? " Fristen for å be om å delta er " : " Fristen for å be om å delta var ") + dayAndHour(h.request_deadline) + "." : "")] : []].flat()
      : [h.summary ? "Om høringen, med avsenderens egne ord: «" + h.summary + "»" : h.ministry ? h.ministry + " har sendt ut høringen «" + h.title + "»." : "Høringen «" + h.title + "» er lagt ut på regjeringen.no."];
    const end = hearingEnd(h), late = !!end && endIsOver(end, now), answers = h.written || !storting;
    // The day an oral hearing is held is not a deadline, and is never called one.
    const whenIs = !end || answers ? "Frist" : h.input_deadline ? "Frist for skriftlig innspill" : late ? "Høringen ble holdt" : "Høringen holdes";
    return { whenIs, title, facts: facts.map(text => ({ label: FACT, text, refs: [ref] })), end: end ? { label: FACT, text: (h.input_deadline || !storting ? (answers ? "Fristen for innspill" : "Fristen for skriftlig innspill") : "Dagen for høringen") + (late ? " var " : " er ") + dayAndHour(end) + ".", refs: [ref] } : null, late, cancelled: !!h.cancelled, url: h.url, laws: (h.laws || []).filter(l => l.duty_sections), storting };
  }
  const empty = () => ({ v: 1, area: "", kommune: "", duties: [], from: "", when: "", answer: "", partners: "", why: "", view: "", gives: "", costs: "", changes: "" });
  const missingOf = (m, s) => [s.answer ? null : "Dere har ikke valgt om dere vil svare.", m.end || s.when.trim() ? null : "Fristen er ikke fylt ut.", s.from.trim() ? null : "Avsender er ikke fylt ut.", s.answer === "no" ? null : !s.view ? "Dere har ikke valgt hva dere mener." : null].filter(Boolean);
  function textOf(m, s, today) {
    const from = s.from.trim(), w = workbench.writer({ ...m, name: from || "Avsender er ikke fylt ut" }), { blocks, head, p, say, mine, made, duties, list } = w, no = s.answer === "no", own = text => blocks.push({ kind: "p", label: OWN, text, at: "syn" });
    blocks.push({ kind: "kind", text: no ? "NOTAT TIL SAKEN (UTKAST)" : "HØRINGSSVAR (UTKAST)" }, { kind: "title", text: m.title, at: "saken" });
    made(today);
    head("OM HØRINGEN", "saken");
    for (const f of m.facts) say(f, "saken");
    if (m.end) say(m.end, "saken"); else if (s.when.trim()) mine(", frist", s.when, "saken"); else p("Kilden oppgir ikke fristen, og den er ikke fylt ut.", "saken");
    if (no) { head("VURDERING", "svar"); own("Vi svarer ikke på denne høringen."); mine(", begrunnelse", s.why, "svar"); return list(); }
    if (s.answer === "with") mine(", svarer sammen med", s.partners, "svar");
    head("VÅRT SYN", "syn");
    const view = VIEWS.find(v => v[0] === s.view);
    if (view) own(view[1]); else p("Synet er ikke fylt ut. Den som svarer, må skrive det.", "syn");
    mine(", for forslaget", s.gives, "syn"); mine(", mot forslaget", s.costs, "syn");
    head("ENDRINGER VI BER OM", "endringer"); mine("", s.changes, "endringer");
    head("FAKTA VI BYGGER PÅ", "kostnad");
    if (m.lost) p(workbench.LOST, "kostnad");
    else if (!m.figures) p((!m.kommune && !s.area ? "Kommune og tjenesteområde" : m.kommune ? "Tjenesteområde" : "Kommune") + " er ikke valgt, så kostnad og innbyggere er ikke med.", "kostnad");
    else { p("Tallene gjelder " + m.kommune + ".", "kostnad"); if (m.figures.cost) say(m.figures.cost, "kostnad"); else p(m.figures.none, "kostnad"); for (const g of m.figures.people) say(g, "kostnad"); if (m.figures.change) say(m.figures.change, "kostnad"); }
    p("Hva forslaget vil koste, har vi ikke tall for.", "kostnad");
    head("PLIKTER I LOVENE I DAG", "plikter");
    duties(s, workbench.lawNames(m), s.area || m.laws.length ? "Vi har ikke lest etter mulige plikter i lovene." : "Tjenesteområde er ikke valgt, så mulige plikter i loven er ikke med.");
    head("USIKKERHET");
    if (m.figures) p("Framskrivingen av innbyggere er usikker, mest for små kommuner.");
    p("Selve høringsnotatet er ikke lest av Forvaltningstvilling Norge. Kontroller mot det før svaret sendes.");
    p("Opplysninger kan mangle eller være endret. Kontroller kildene før svaret sendes.");
    return list();
  }
  return { matterOf, empty, missingOf, textOf };
})();
const lowerFirst = text => text.charAt(0).toLowerCase() + text.slice(1);

// One question with a few answers, none given beforehand, and a way to take the answer back.
function openQuestion(name, words, choices, get, set) {
  const none = el("button", { type: "button", hidden: "" }, "Fjern valget"), says = el("p", { role: "status", class: "soft" });
  const radios = choices.map(([value, label]) => { const r = el("input", { type: "radio", name, value }); r.addEventListener("change", () => { set(value); none.hidden = false; says.textContent = ""; }); return [r, label]; });
  none.addEventListener("click", () => { for (const [r] of radios) r.checked = false; none.hidden = true; set(""); says.textContent = "Valget er fjernet."; radios[0][0].focus(); });
  return { node: el("fieldset", { class: "wb-choice" }, el("legend", {}, words), el("div", { class: "wb-options" }, radios.map(([r, label]) => el("label", { class: "wb-tick" }, r, el("span", {}, label)))), none, says),
    fill: () => { for (const [r] of radios) r.checked = r.value === get(); none.hidden = !get(); says.textContent = ""; } };
}

async function hearingBench(id) {
  if (!id) { location.replace("#horinger"); return; }
  const [body, all] = await Promise.all([api("/hearings"), api("/service-areas")]), now = Date.now();
  const h = [...body.data.storting_hearings, ...(body.data.ministry_consultations || [])].find(x => x.id === id);
  // The ministries' list may be missing from a build whole. That says nothing of this consultation, and the reader's draft is still in the browser.
  if (!h && !body.data.ministry_consultations && !id.startsWith("storting:")) {
    visit("Høringssvar");
    show(el("h1", { class: "small" }, "Vi fikk ikke hentet høringen"), el("p", {}, "Vi fikk ikke hentet høringene fra departementene da siden ble bygget. Det betyr ikke at høringen er avsluttet. ", outside("https://www.regjeringen.no/no/dokument/hoyringar/id1763/", "Se dem hos regjeringen.no"), "."),
      el("p", {}, "Har du skrevet et utkast her, ligger det fortsatt i nettleseren din. Du kan åpne det her hvis høringen kommer tilbake på siden."));
    foot(body); return;
  }
  if (!h) { visit("Høringssvar"); show(el("h1", { class: "small" }, "Fant ikke høringen"), el("p", {}, "Høringen er ikke lenger blant dem siden har lest, eller adressen er feil. ", link("horinger", "Se høringene"))); foot(body); return; }
  const areas = all.data.filter(a => a.cost_lines.length), kommuner = await kommuneNames(areas), m = { ...hearingAnswer.matterOf(h, now), code: "", kommune: "", areas, figures: null, duties: null, lawSource: {} }, mine = mineKommune();
  const near = areas.filter(a => (a.laws || []).some(l => m.laws.some(x => x.document_id === l.document_id)));   // filled in only where the consultation names a law of one single area
  const first = () => ({ ...hearingAnswer.empty(), kommune: mine && kommuner.some(k => k.code === mine.code) ? mine.code : "", area: near.length === 1 ? near[0].id : "" });
  const place = s => { const k = kommuner.find(x => x.code === s.kommune); m.code = k ? k.code : ""; m.kommune = k ? k.name : ""; };
  let questions = [];
  const parts = ui => {
    const { field, ownPart, areaPick, costBox, dutyBox, statement } = ui, get = k => () => ui.s[k], set = k => v => { ui.s[k] = v; };
    const own = (label, k, at, rows) => field(label, get(k), set(k), at, rows);
    const kommunePick = el("select", { id: "wb-kommune" }, el("option", { value: "" }, "Ingen kommune"), kommuner.map(k => el("option", { value: k.code }, k.name)));
    kommunePick.addEventListener("change", () => { ui.s.kommune = kommunePick.value; place(ui.s); ui.loadArea().then(() => ui.changed("kostnad")); });
    ui.controls.push(() => { kommunePick.value = ui.s.kommune; });
    const partners = el("div", {}, own("Sammen med hvem?", "partners", "svar")), shown = () => { partners.hidden = ui.s.answer !== "with"; viewPart.hidden = ui.s.answer === "no"; };
    const answer = openQuestion("wb-answer", "Vil dere svare?", ANSWERS, get("answer"), v => { ui.s.answer = v; shown(); ui.changed("svar"); }), view = openQuestion("wb-view", "Hva mener dere?", VIEWS, get("view"), v => { ui.s.view = v; ui.changed("syn"); });
    const viewPart = el("div", {}, view.node, ownPart("hva dere mener", own("Hva taler for forslaget?", "gives", "syn", 3), own("Hva taler mot forslaget?", "costs", "syn", 3), own("Hvilke endringer ber dere om?", "changes", "endringer", 3)));
    questions = [answer.fill, view.fill, shown];
    return [
      [el("ul", { class: "wb-facts" }, m.facts.map(f => statement(f)), m.end ? statement(m.end) : el("li", {}, "Kilden oppgir ikke fristen. ", outside(m.url, "Se den på høringens egen side"), ".")),
        ownPart("hvem som svarer", own("Hvem svarer?", "from", "saken"), m.end ? null : own("Når er fristen?", "when", "saken")),
        el("p", { class: "wb-p" }, el("label", { for: "wb-kommune" }, "Hvilken kommunes tall vil dere bruke?"), kommunePick), el("p", { class: "wb-p" }, el("label", { for: "wb-area" }, "Hvilket tjenesteområde gjelder saken?"), areaPick)],
      [el("h3", {}, "Kostnad og innbyggere"), costBox, dutyBox, m.laws.length ? el("p", { class: "soft" }, "Lover høringens tittel eller omtale nevner, er med i listen over mulige plikter.") : null],
      [el("p", { class: "note" }, "KI har ikke skrevet forslag for denne høringen. Vi har ikke lest høringsnotatet, så hva som taler for og mot, må dere skrive."), answer.node, ownPart("hvorfor dere svarer eller ikke", own("Hvorfor?", "why", "svar", 2)), partners, viewPart]];
  };
  return workbench.bench({ key: "horing." + id, m, areas, first, parts, textOf: hearingAnswer.textOf, missingOf: hearingAnswer.missingOf, into: "saksbehandlingssystemet eller svarskjemaet", pick: "Velg kommune og tjenesteområde under «Saken» for å se kostnad og innbyggere.",
    nameOf: () => m.title, tidy: s => { if (!kommuner.some(k => k.code === s.kommune)) s.kommune = ""; if (!areas.some(a => a.id === s.area)) s.area = ""; if (!ANSWERS.some(a => a[0] === s.answer)) s.answer = ""; if (!VIEWS.some(v => v[0] === s.view)) s.view = ""; place(s); },
    filled: ui => { place(ui.s); for (const fill of questions) fill(); }, visited: "Svar: " + short(m.title, 24), bodies: [body, all],
    heads: () => [el("p", {}, link("horinger", "Alle høringer")), el("p", { class: "overline" }, "Arbeidsbenk · høringssvar"), el("h1", { class: "small" }, "Hva skal vi svare?"), el("p", { class: "lead" }, m.title),
      el("p", { class: "wb-when" }, el("strong", {}, m.whenIs + ": "), m.end ? dayAndHour(hearingEnd(h)) + (m.late ? "" : ", " + daysLeft(hearingEnd(h), now)) : "ikke oppgitt av kilden"), m.cancelled ? el("p", { class: "note" }, "Høringen er avlyst.") : m.late ? el("p", { class: "note" }, "Fristen er ute.") : null] });
}
