// ---- the workbench for one who runs a business (issue #851): from the kind of business to a plan for its reporting --------------------
// #arbeidsbenk/bedrift. The reader says what kind of business it is, in the register's own words and never by name. The page shows the forms in
// Oppgaveregisteret that name that kind, and apart from them those where the register does not say whom they are for. A hit is never called a duty.
// What the reader chooses decides which text it is: a plan for the year, or a question to the agencies.
const firmPlan = (() => {
  const { LABEL } = workbench, { filled, joined, count } = sectionReport;
  const WAYS = [["same", "Fortsette som i dag"], ["self", "Gjøre det selv"], ["accountant", "La regnskapsføreren gjøre det"], ["system", "La systemet sende det"], ["ask", "Spørre etatene om det kan bli enklere"]];
  const LONG = 300, FEW = 4, ASKED = "SPØRSMÅL OM RAPPORTERING (UTKAST)", PLAN = "PLAN FOR RAPPORTERINGEN (UTKAST)";
  const SAME_FOR_ALL = "Det KI har skrevet om handlemåtene, er det samme for alle bedrifter.";
  // The main groups of Standard for næringsgruppering (SN2025) and the two figures each one holds, as SSB publishes them in Klass (classification 6).
  // The register gives a form a main group ("G") or a part of one ("47.1").
  const GROUPS = { A: [1, 3], B: [5, 9], C: [10, 33], D: [35, 35], E: [36, 39], F: [41, 43], G: [46, 47], H: [49, 53], I: [55, 56], J: [58, 60], K: [61, 63], L: [64, 66], M: [68, 68], N: [69, 75], O: [77, 82], P: [84, 84], Q: [85, 85], R: [86, 88], S: [90, 93], T: [94, 96], U: [97, 98], V: [99, 99] };
  const groupOf = code => { if (/^[A-Z]$/.test(code)) return code; const n = Number(String(code).slice(0, 2)); return (Object.entries(GROUPS).find(([, [from, to]]) => n >= from && n <= to) || [null])[0]; };
  const known = s => !!(s.kind && s.staff && s.industry);
  // How a form fits what the reader has said: "named" when the register names the company form or the industry and nothing it says speaks against it,
  // "unsaid" when it names neither, and null when it names only others. `parts` is the parts of the industry it names, where it does not name the whole.
  function fitOf(f, s) {
    if (f.organisation_forms.length && !f.organisation_forms.includes(s.kind)) return null;
    if (f.only_with_employees && s.staff === "no") return null;
    const own = f.industries.filter(i => groupOf(i.code) === s.industry);
    if (f.industries.length && !own.length) return null;
    return { state: f.organisation_forms.length || f.industries.length ? "named" : "unsaid", parts: own.some(i => i.code === s.industry) ? [] : own.map(i => i.title || i.code) };
  }
  const most = (a, b) => (b.submissions_per_year || 0) - (a.submissions_per_year || 0) || a.title.localeCompare(b.title, "nb");
  function fits(m, s) {   // `others` is the forms that are not shown, kept so that a search can say that one of them matched (issue #1018)
    const out = { named: [], unsaid: [], others: [] }; if (!known(s)) return out;
    for (const f of m.forms) { const fit = fitOf(f, s); if (fit) out[fit.state].push({ f, parts: fit.parts }); else out.others.push({ f, parts: [] }); }
    for (const key of ["named", "unsaid", "others"]) out[key].sort((a, b) => most(a.f, b.f));
    return out;
  }
  // A form meets the words by its title or its owner, also when the list of everyday words for forms (words.js) reads «mva» as «merverdiavgift» (issue #1008).
  const holds = (r, q) => (r.f.title + " " + r.f.owner_name).toLowerCase().includes(q);
  const meets = (r, words) => { const q = words.trim().toLowerCase(), also = formWords(q); return !q || holds(r, q) || Boolean(also && holds(r, also.text)); };
  // The reading the list gave, when a row among these is there only because of it; null otherwise, so that the page says it only when it is so.
  const byList = (rows, words) => { const q = words.trim().toLowerCase(), also = formWords(q); return also && rows.some(r => !holds(r, q) && holds(r, also.text)) ? also : null; };
  const hiddenHits = (all, words) => words.trim() ? all.others.filter(r => meets(r, words)) : [];
  // Why the others are not shown. A form for those with staff leaves nobody out when the reader has said that they have some.
  const othersWords = s => "bare andre foretaksformer eller næringer" + (s.staff === "no" ? ", eller bare dem som har ansatte" : "") + ".";
  const noteOf = f => f.occasions.map(o => (o.note || "").replace(/\s+/g, " ").trim()).filter(Boolean).join(" ");   // what the register writes in words of when a form is sent
  const pageOf = (m, f) => ({ publisher: m.register.publisher, title: "Oppgaveregisteret: " + f.title + (f.number ? " (" + f.number + ")" : ""), url: f.register_page || m.register.url, date: m.register.date });
  // SSB's surveys stand in the register with only «Virksomheter», and many go to a sample, so a reader cannot tell whether theirs is asked
  // (issue #1512). The register does not say which ones are samples, and neither does this line: it holds for a sample and a full count alike.
  // SSB's own page says it: «SSB sender vedtak om opplysningsplikt elektronisk til foretakets innboks i Altinn.» (read 1 January 2027).
  const SSB = "971526920", SSB_TELLS = { label: LABEL.retold, text: "SSB sier fra til dem som skal svare. Har dere ikke fått beskjed, spør SSB.",
    refs: [{ publisher: "Statistisk sentralbyrå", title: "Opplysningsplikt og tvangsmulkt fra SSB", url: "https://www.ssb.no/innrapportering-fellesinnhold/naeringsundersokelser/opplysningsplikt-og-tvangsmulkt-fra-ssb", date: "Lest av KI 1.1.2027" }] };
  // What the register says of one form, each as a fact with the form's own page as its source.
  function factsOf(m, f, parts) {
    const facts = clientNotice.formOf(f, m.register), of = [pageOf(m, f)], says = noteOf(f), laws = m.links.filter(l => l.form_id === f.id && l.to_id);
    const named = [...new Set(laws.map(l => (l.to_kind === "section" && l.section_number ? sectionHead(l.section_number) + " i " : "") + docName(l.to_document_title, l.to_document_short_title)))];
    return { comes: facts.comes, who: facts.who, often: facts.often, time: facts.time, told: f.owner_organisation_number === SSB ? SSB_TELLS : null,
      part: parts && parts.length ? { label: LABEL.fact, text: "Registeret nevner bare en del av næringen: " + joined(parts.length > FEW ? [...parts.slice(0, FEW), number(parts.length - FEW) + " til"] : parts) + ".", refs: of } : null,
      note: says && says.length <= LONG ? { label: LABEL.fact, text: "Registeret skriver om innsendingen: «" + says + "»", refs: of } : says ? { label: LABEL.fact, text: "Registeret har en lengre beskrivelse av når skjemaet skal sendes inn. Den står i kilden.", refs: of } : null,
      law: named.length ? { label: LABEL.fact, text: "Hjemmel registeret oppgir: " + joined(named.length > FEW ? [...named.slice(0, FEW), number(named.length - FEW) + " til"] : named) + ".", refs: of } : null };
  }
  // The year in short, for the table and the list: what the register gives, and never a guess where it gives nothing. Where it gives no day but writes
  // something of when, the reader is sent to those words, which stand under the form. No day is read out of them.
  function whenOf(f) {
    const o = f.occasions.find(x => x.times_per_year), days = o ? o.deadlines : [...new Set(f.occasions.flatMap(x => x.deadlines))], note = noteOf(f);
    return (o ? timesWords(o.times_per_year) : f.occasions.length ? "Når noe skjer, eller når dere søker" : "Registeret sier ikke når")
      + (days.length === 1 ? ", frist " + dayMonth(days[0]) : days.length > 1 && new Set(days.map(d => d.slice(3))).size === 1 && days.length === 12 ? ", frist den " + Number(days[0].slice(3)) + ". hver måned" : days.length > FEW ? ", " + number(days.length) + " frister, den første " + dayMonth(days[0]) : days.length ? ", frist " + joined(days.map(dayMonth))
        : !note ? "" : note.length <= LONG ? " (se det registeret skriver om innsendingen, under)" : " (se registerets beskrivelse i kilden, under)");
  }
  const pairs = rows => new Map(rows.map(r => r.split("\t")).filter(p => p.length === 2));   // "id, tab, words", since a draft holds only strings
  const chosenOf = (m, s) => s.forms.map(id => m.forms.find(f => f.id === id)).filter(Boolean).sort(most);
  // The time the chosen forms take in a year, for those where the register gives both how long one takes and how often. A sum of the agencies' estimates.
  function timeOf(m, s) {
    const rows = chosenOf(m, s), can = rows.filter(f => (f.minutes_electronic || f.minutes_paper) && f.occasions.filter(o => o.times_per_year).length === 1), minutes = can.reduce((n, f) => n + (f.minutes_electronic || f.minutes_paper) * f.occasions.find(o => o.times_per_year).times_per_year, 0);
    return can.length ? { label: LABEL.sum, text: "Etatenes anslag for " + (can.length === rows.length ? (rows.length === 1 ? "skjemaet dere har valgt" : "de " + number(rows.length) + " skjemaene dere har valgt") : number(can.length) + " av de " + number(rows.length) + " skjemaene dere har valgt") + ", blir til sammen om lag " + minutesWords(Math.round(minutes)) + " i året." + (can.length < rows.length ? " For resten oppgir ikke registeret både tid og antall ganger." : "") + " Det er ikke målt hos dere.", refs: can.map(f => pageOf(m, f)) } : null;
  }
  // Forms that look like two ways to send one report. A reading of the register's words for whom each is for («via portal», «via systemløsninger»), made
  // for this one pair: the register does not tie them together. So its words stand as the fact, the page asks, and both stay in the sum.
  const TWO_WAYS = [{ ids: ["service:brreg:XZ", "service:brreg:Y1"], text: "Dette ser ut til å være to måter å levere a-meldingen på. Velg den dere bruker." }];
  const twoWaysOf = (m, s) => TWO_WAYS.map(w => ({ text: w.text, rows: chosenOf(m, s).filter(f => w.ids.includes(f.id)), n: w.ids.length })).filter(w => w.rows.length === w.n).map(({ text, rows }) => { const told = rows.filter(f => f.audience_note);
    return { text: joined(rows.map(f => "«" + f.title + "»")) + ": " + text, says: told.length ? { label: LABEL.fact, text: "Registeret skriver hvem skjemaene gjelder. " + told.map(f => f.title + ": «" + f.audience_note.replace(/\s+/g, " ").trim() + "»").join(". ") + ".", refs: told.map(f => pageOf(m, f)) } : null }; });
  // The kinds of information that several chosen forms from more than one agency ask for, by the register's own headings.
  function sameOf(m, s) {
    const rows = chosenOf(m, s), kinds = [...new Set(rows.flatMap(f => f.asks_for))].filter(k => k !== "Andre opplysninger");
    return kinds.map(k => ({ k, rows: rows.filter(f => f.asks_for.includes(k)) })).filter(x => new Set(x.rows.map(f => f.owner_name)).size > 1).sort((a, b) => b.rows.length - a.rows.length)
      .map(x => ({ label: LABEL.found, text: number(x.rows.length) + " av skjemaene dere har valgt, fra " + number(new Set(x.rows.map(f => f.owner_name)).size) + " etater, ber om opplysninger av typen «" + x.k + "». Registeret sier ikke om det er de samme opplysningene.", refs: x.rows.map(f => pageOf(m, f)) }));
  }
  const empty = () => ({ v: 1, kind: "", staff: "", industry: "", forms: [], who: [], when: [], asks: "", own: { title: "" }, choice: "", why: "" });
  const alternativesOf = s => [...WAYS.map(([id, title]) => ({ id, title, on: true })), { id: "own", title: s.own.title.trim(), on: !!s.own.title.trim() }];
  function missingOf(m, s) {
    const rows = chosenOf(m, s), who = pairs(s.who), none = rows.filter(f => !filled(who.get(f.id) || ""));
    return [known(s) ? null : "Dere har ikke fylt ut hva slags bedrift det er.", rows.length ? null : "Dere har ikke valgt noen skjemaer.", s.choice ? null : "Dere har ikke valgt hvordan dere vil følge opp.",
      s.choice === "ask" ? filled(s.asks) ? null : "Må fylles ut av dere: hva dere vil spørre om." : none.length ? (none.length === 1 ? "Ett skjema" : number(none.length) + " skjemaer") + " mangler en som har ansvaret." : null, ...twoWaysOf(m, s).map(w => w.text)].filter(Boolean);
  }
  const kindWords = (m, s) => known(s) ? s.kind + (s.staff === "yes" ? " med ansatte" : " uten ansatte") + ", næringen «" + ((m.industries.find(i => i.code === s.industry) || {}).title || s.industry) + "»." : "ikke fylt ut.";
  function textOf(m, s, today) {
    const w = workbench.writer({ ...m, name: "Utkast" }), { blocks, head, sub, p, say, mine, made, list } = w, asks = s.choice === "ask", rows = chosenOf(m, s), who = pairs(s.who), when = pairs(s.when), way = alternativesOf(s).find(a => a.id === s.choice && a.on);
    blocks.push({ kind: "kind", text: asks ? ASKED : PLAN }, { kind: "title", text: asks ? "Kan rapporteringen bli enklere?" : "Plan for rapporteringen vår", at: "saken" });
    made(today);
    if (asks) p("Til: " + (rows.length ? joined([...new Set(rows.map(f => f.owner_name))]) : "etatene som har skjemaene") + ".", "skjemaer");
    head("HVA SLAGS BEDRIFT DET ER", "saken"); mine("", kindWords(m, s), "saken");
    if (!asks && rows.length) { head("OVERSIKT", "oversikt"); blocks.push({ kind: "table", about: "skjema, etat, tid og ansvar", at: "oversikt", head: ["Skjema", "Kommer fra", "Når", "Hvem har ansvaret"], rows: rows.map(f => [f.title, f.owner_name, (when.get(f.id) || "").trim() || whenOf(f), (who.get(f.id) || "").trim() || "ikke fylt ut"]) });
      p("Kildene og resten av det registeret sier, står under hvert skjema.", "oversikt"); }
    head(asks ? "SKJEMAENE DET GJELDER" : "SKJEMAENE", "skjemaer");
    if (!rows.length) p("Ingen skjemaer er valgt.", "skjemaer");
    for (const f of rows) { const at = "f-" + f.id, x = factsOf(m, f); sub(f.title, at);
      for (const st of asks ? [x.comes, x.told, x.often, x.time, x.law] : [x.comes, x.told, x.often, x.note, x.time, x.law]) if (st) say(st, at);
      if (!asks) { if (filled(when.get(f.id) || "")) mine(", når vi gjør det", when.get(f.id), at); mine(", hvem som har ansvaret", who.get(f.id) || "", at); } }
    const time = timeOf(m, s), same = sameOf(m, s);
    if (time) say(time, "tid");
    if (asks) {
      head("DETTE GÅR IGJEN", "igjen"); if (same.length) for (const x of same) say(x, "igjen"); else p("Vi fant ingen type opplysninger som går igjen i skjemaer fra flere etater.", "igjen");
      head("DETTE SPØR VI OM", "ask"); if (m.rule) say(m.rule, "ask");
      if (filled(s.asks)) mine(", spørsmål", s.asks, "ask"); else p("Må fylles ut av dere: hva dere vil spørre om.", "ask");
    } else {
      head("SLIK FØLGER VI DET OPP", "valg");
      if (way) mine("", way.id === "own" ? way.title : way.title + ".", "valg"); else p("Ikke fylt ut.", "valg");
      if (filled(s.why)) mine(", begrunnelse", s.why, "valg");
    }
    head("DETTE VISER TEKSTEN IKKE");
    p("Skjemaene er funnet av et program ut fra det Oppgaveregisteret oppgir. At et skjema står her, betyr ikke at det er en plikt for bedriften. At et skjema mangler, betyr ikke at dere slipper.");
    p("Tillatelser, kommunens krav og plikter uten skjema er ikke med. Opplysninger kan mangle eller være endret. Åpne kildene for å kontrollere dem.");
    return list();
  }
  return { WAYS, SAME_FOR_ALL, ASKED, PLAN, GROUPS, groupOf, known, fitOf, fits, meets, byList, hiddenHits, othersWords, twoWaysOf, factsOf, whenOf, chosenOf, timeOf, sameOf, pairs, empty, alternativesOf, missingOf, textOf };
})();

const FIRM_RULE = ["section:1997-06-06-35:paragraf-5", "Offentlige organer plikter der det er praktisk mulig å samordne oppgaveplikter når oppgavepliktene egner seg for samordning.", "Lov om Oppgaveregisteret § 5 sier: "];
async function firmBench() {
  const movedOn = pageWatch();
  const [body, links, written] = await Promise.all([everyRow("/forms"), everyRow("/form-links").catch(notThere), api("/area-texts").catch(notThere)]), dated = lawDated(body.build), P = firmPlan;
  const at = body.provenance.find(p => String(p.source).includes("oppgaveregisteret")), rule = await quotedRule(FIRM_RULE, dated), main = new Map(body.data.flatMap(f => f.industries).filter(i => /^[A-Z]$/.test(i.code)).map(i => [i.code, i.title]));
  if (movedOn()) return;
  const m = { name: "Bedriften vår", code: "", areas: [], figures: null, duties: null, lawSource: {}, dated, rule, forms: body.data, links: links ? links.data : [], texts: written ? written.data.firm.filter(kiMarked) : [],
    register: { publisher: "Brønnøysundregistrene", url: "https://data.brreg.no/oppgaveregisteret/oppslag/", date: at && at.as_of ? "Slik registeret sto " + day(at.as_of.slice(0, 10)) : "Vi vet ikke hvilken dag registeret ble lest" },
    kinds: [...new Set(body.data.flatMap(f => f.organisation_forms))].sort((a, b) => a.localeCompare(b, "nb")), industries: [...main].map(([code, title]) => ({ code, title })).sort((a, b) => a.title.localeCompare(b.title, "nb")) };
  const choice = sectionChoice(P.alternativesOf, "Hvordan vil dere følge opp?", ""), foundBox = el("div", {}), whoBox = el("div", {}), sameBox = el("div", {}), ask = el("div", { hidden: "" }), plan = el("div", {});
  let words = "";
  const showFor = ui => { ask.hidden = ui.s.choice !== "ask"; plan.hidden = ui.s.choice === "ask"; };
  const put = (rows, id, value) => [...rows.filter(r => !r.startsWith(id + "\t")), ...(value ? [id + "\t" + value.replace(/\t/g, " ")] : [])];
  function drawChosen(ui) {   // who does what, one row for each form in the text
    const rows = P.chosenOf(m, ui.s), same = P.sameOf(m, ui.s), time = P.timeOf(m, ui.s), two = P.twoWaysOf(m, ui.s);
    const line = f => { const cell = (label, key, hint) => { const id = "wb-" + key + "-" + workbench.slug(f.id), node = el("input", { type: "text", id, class: "wb-field", autocomplete: "off", placeholder: hint || null }); node.value = P.pairs(ui.s[key]).get(f.id) || "";
        node.addEventListener("input", () => { ui.s[key] = put(ui.s[key], f.id, node.value); ui.changed("f-" + f.id); }); return el("p", { class: "wb-p" }, el("label", { for: id }, label), node); };
      const note = P.factsOf(m, f).note; return el("div", { class: "wb-duty" }, el("h4", {}, f.title), el("div", {}, el("p", { class: "soft" }, P.whenOf(f) + "."), note ? el("ul", { class: "wb-facts" }, ui.statement(note)) : null, cell("Hvem har ansvaret?", "who"), cell("Når gjør dere det?", "when"))); };
    whoBox.replaceChildren(...(rows.length ? [ui.ownPart("ansvar og tid", rows.map(line)), el("p", { class: "soft" }, "Skriv en rolle, for eksempel «daglig leder», og ikke et navn. Lar dere tiden stå tom, bruker teksten det registeret oppgir.")] : [el("p", {}, "Velg skjemaer under «Analysen» først.")]));
    sameBox.replaceChildren(...[time ? el("ul", { class: "wb-facts" }, ui.statement(time)) : null, ...two.flatMap(x => [el("p", {}, el("strong", {}, x.text)), x.says ? el("ul", { class: "wb-facts" }, ui.statement(x.says)) : null]), same.length ? el("ul", { class: "wb-facts" }, same.map(x => ui.statement(x))) : el("p", {}, rows.length > 1 ? "Vi fant ingen type opplysninger som går igjen i skjemaer fra flere etater." : "Velg flere skjemaer for å se hva som går igjen.")].filter(Boolean));
  }
  const SHOWN = 8;
  function drawFound(ui) {
    if (!P.known(ui.s)) { foundBox.replaceChildren(el("p", {}, "Fyll ut de tre feltene under «Saken» først.")); return; }
    const all = P.fits(m, ui.s), hidden = P.hiddenHits(all, words), also = P.byList([...all.named, ...all.unsaid, ...all.others], words);
    const says = (f, x) => el("details", {}, el("summary", {}, "Se hva registeret sier"), el("ul", { class: "wb-facts" }, [x.who, x.told, x.often, x.note, x.time, x.law].filter(Boolean).map(s => ui.statement(s))), formPage(f));
    const row = ({ f, parts }) => { const node = el("input", { type: "checkbox" }), x = P.factsOf(m, f, parts); node.checked = ui.s.forms.includes(f.id);
      node.addEventListener("change", () => { ui.s.forms = node.checked ? [...ui.s.forms, f.id] : ui.s.forms.filter(i => i !== f.id); drawChosen(ui); ui.changed("f-" + f.id); });
      return el("div", { class: "wb-duty" }, el("label", { class: "wb-tick" }, node, el("span", {}, f.title)), el("div", { class: "soft" }, f.owner_name + " · " + lowerFirst(P.whenOf(f)) + (f.submissions_per_year ? " · " + sectionReport.count(f.submissions_per_year, "innsending", "innsendinger") + " i året" : "")),
        parts.length ? el("div", { class: "soft" }, x.part.text) : null, says(f, x)); };
    const other = ({ f }) => el("div", { class: "wb-duty" }, el("p", {}, link("form/" + enc(f.id), f.title)), el("div", { class: "soft" }, f.owner_name), says(f, P.factsOf(m, f)));
    const part = (title, lead, rows, none) => { const met = rows.filter(r => P.meets(r, words)), rest = met.slice(SHOWN); return el("section", {}, el("h3", {}, title + " (" + number(rows.length) + ")"), el("p", { class: "soft" }, lead), met.length ? met.slice(0, SHOWN).map(row) : el("p", {}, rows.length ? "Ingen treff i denne listen." : none),
      rest.length ? el("details", { class: "more" }, el("summary", {}, "Vis " + number(rest.length) + " til"), rest.map(row)) : null); };
    const input = foundBox.querySelector("#wb-skjemasok") || el("input", { type: "search", id: "wb-skjemasok", class: "wb-field", autocomplete: "off" }), typing = document.activeElement === input, lists = el("div", {},
      part("Nevner bedrifter som deres", "Registeret nevner foretaksformen eller næringen deres. De det sendes inn flest av, står øverst.", all.named, "Ingen skjemaer nevner denne typen bedrift."),
      part("Registeret sier ikke hvem de gjelder", "Her står også skjemaer mange bedrifter bruker, som meldingen om lønn og ansatte. Les hva registeret sier om hvert av dem.", all.unsaid, "Ingen."),
      hidden.length ? el("div", { id: "wb-skjulte" }, el("h3", {}, number(hidden.length) + " av skjemaene som ikke vises, passer med søket"), el("p", { class: "soft" }, "Registeret nevner " + P.othersWords(ui.s) + " Registeret kan ha utelatt en næring. Les hva det sier, og se om skjemaet likevel gjelder dere."), hidden.slice(0, SHOWN).map(other),
        hidden.length > SHOWN ? el("details", { class: "more" }, el("summary", {}, "Vis " + number(hidden.length - SHOWN) + " til"), hidden.slice(SHOWN).map(other)) : null) : null,
      el("p", { class: "soft" }, sectionReport.count(all.others.length, "skjema nevner ", "skjemaer nevner ") + P.othersWords(ui.s) + " ", link("forms", "Se alle skjemaene")));
    input.oninput = () => { words = input.value; drawFound(ui); };
    foundBox.replaceChildren(el("p", { class: "wb-p" }, el("label", { for: "wb-skjemasok" }, "Søk i skjemaene"), input), ...(also ? [el("p", { class: "soft", role: "status" }, formWordsSaid(also))] : []), lists); if (typing) input.focus();
  }
  const parts = ui => {
    const { field, ownPart } = ui, picker = (id, label, first, options, key) => { const node = el("select", { id }, el("option", { value: "" }, first), options.map(([value, text]) => el("option", { value }, text)));
      node.addEventListener("change", () => { ui.s[key] = node.value; drawFound(ui); drawChosen(ui); ui.changed("saken"); }); ui.controls.push(() => { node.value = ui.s[key]; }); return el("p", { class: "wb-p" }, el("label", { for: id }, label), node); };
    ask.append(el("h3", {}, "Til etatene"), ownPart("spørsmål", field("Hva vil dere spørre om?", () => ui.s.asks, v => { ui.s.asks = v; }, "ask", 3)), el("p", { class: "soft" }, "Teksten blir et brev til etatene som eier skjemaene dere har valgt."));
    plan.append(el("h3", {}, "Hvem gjør hva, og når?"), whoBox);
    const pickedBox = el("div", {}, choice.box(ui, [field("Hvorfor?", () => ui.s.why, v => { ui.s.why = v; }, "valg", 2)])); for (const does of ["change", "click"]) pickedBox.addEventListener(does, () => showFor(ui));
    return [
      [el("p", {}, "Fortell hva slags bedrift det er. Ordene er registerets egne. Ikke skriv navnet på bedriften."), ownPart("hva slags bedrift det er",
        picker("wb-foretak", "Foretaksform", "Velg foretaksform", m.kinds.map(k => [k, k]), "kind"), picker("wb-ansatte", "Har dere ansatte?", "Velg", [["yes", "Ja"], ["no", "Nei"]], "staff"), picker("wb-naering", "Næring", "Velg næring", m.industries.map(i => [i.code, i.title]), "industry"))],
      [el("p", {}, "Skjemaene er funnet av et program ut fra det Oppgaveregisteret oppgir. Et treff betyr ikke at skjemaet er en plikt for dere, og listen er ikke fullstendig. Kryss av for dem dere vil ha i planen."), foundBox, el("h3", {}, "Det dere har valgt, samlet"), sameBox],
      [el("p", { class: "note" }, m.texts.length ? P.SAME_FOR_ALL : "KI har ikke skrevet hva som taler for og mot. Det må dere vurdere selv."), el("p", {}, "Rekkefølgen er ikke en rangering."), P.WAYS.map(([key, title]) => el("article", { class: "wb-alt" }, el("h3", {}, title), key === "ask" && m.rule ? el("ul", { class: "wb-facts" }, ui.statement(m.rule)) : null, key === "same" ? el("p", {}, "Fristene løper som før. KI har ikke skrevet noe om dette valget. Hvem følger dem opp i dag, og hvem vet om dem?") : sectionSides(m, title, sectionReport.textFor(m, key)))),
        el("article", { class: "wb-alt" }, el("h3", {}, "Vårt eget alternativ"), ownPart("eget alternativ", field("Hva vil dere gjøre?", () => ui.s.own.title, v => { ui.s.own.title = v; }, "alt-own"))), pickedBox, ask, plan]];
  };
  return workbench.bench({ key: "bedrift.plan", m, areas: [], first: P.empty, parts, textOf: P.textOf, missingOf: P.missingOf, into: "kalenderen, styrepapirene eller en e-post", pick: "", nameOf: () => "Plan for rapporteringen",
    tidy: s => { s.forms = s.forms.filter(id => m.forms.some(f => f.id === id)); if (!m.kinds.includes(s.kind)) s.kind = ""; if (!main.has(s.industry)) s.industry = ""; if (s.choice && !P.alternativesOf(s).some(a => a.id === s.choice && a.on)) s.choice = ""; },
    redraw: (ui, where) => { if (where === "alt-own") choice.draw(ui); if (["alt-own", "valg"].includes(where)) showFor(ui); }, filled: ui => { choice.clear(); choice.draw(ui); drawFound(ui); drawChosen(ui); showFor(ui); }, visited: "Plan for rapporteringen", bodies: [body, links, written].filter(Boolean),
    heads: () => [el("p", {}, link("for/bedrift", "Bedriftsledelse"), " · ", link("forms", "Alle skjemaer")), el("p", { class: "overline" }, "Arbeidsbenk · Bedriftsledelse"), el("h1", { class: "small" }, "Hva kan dere ha å rapportere, når, og hvem gjør det?"),
      el("p", { class: "lead" }, "Finn skjemaene som nevner bedrifter som deres, og lag en plan dere kan lime inn i kalenderen eller sende til regnskapsføreren."), el("p", { class: "wb-when" }, el("strong", {}, "Når: "), "Fristen står ved hvert skjema der registeret oppgir den.")] });
}
