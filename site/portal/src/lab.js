// ---- the lab (issue #18): what is linked to a section, layer by layer, and the reader's own assumption about the cost ----
// Nothing here works out what a change in the law would mean. The layers count links in the data, and the percent is the reader's.
const fromWhere = rows => new Set(rows.map(r => r.from_section_id || r.from_document_id)).size;
const documentsOf = rows => { const n = new Set(rows.map(r => r.from_document_id)).size; return number(n) + (n === 1 ? " dokument" : " dokumenter"); };
const lineName = l => l.label.toLowerCase().startsWith(l.area.label.toLowerCase()) ? l.label : l.area.label + ": " + l.label;
// Every section a service area with figures rests on (issue #225): the same list the area's page and the kommune page draw from.
function sectionsWithAccounts(areas) {
  const linked = areas.filter(a => a.cost_lines.length).flatMap(a => a.sections.map(s => ({ ...s, area: a.label + " · " + areaRoles(s) })));
  return linked.filter((l, i) => linked.findIndex(x => x.section_id === l.section_id) === i).map(l => ({ ...l, areas: [...new Set(linked.filter(x => x.section_id === l.section_id).map(x => x.area))] }));
}
async function labHome() {
  const movedOn = pageWatch();
  const areas = await api("/service-areas").catch(notThere);
  if (movedOn()) return;
  visit("Lovlab");
  const starts = sectionsWithAccounts(areas ? areas.data : []);
  const field = el("input", { type: "search", id: "lab-q", placeholder: "for eksempel rett til plass i barnehage" });
  const form = el("form", { role: "search", "aria-label": "Finn en paragraf til laben" }, el("label", { for: "lab-q" }, "Finn en paragraf i lovteksten"), el("p", {}, field, " ", el("button", { type: "submit" }, "Søk")));
  form.addEventListener("submit", event => { event.preventDefault(); if (field.value.trim()) location.hash = "search/section/" + enc(field.value.trim()); });
  const kept = labBench.keptSections(), cases = await labCase.wayIn();
  if (movedOn()) return;
  const steps = [["Se", "hva paragrafen henger sammen med, over og under i lovpyramiden"], ["Prøv", "en ny ordlyd, ledd for ledd, og se hvilke koblinger som slår ut"], ["Vurder", "hver kobling: må den endres, eller kan den stå?"], ["Se budsjettet", "med utgiftene og inntektene som ligger nærmest paragrafen, i år og neste år"], ["Spør din egen KI", "om det programmet ikke ser, og få svaret sjekket mot kildene"], ["Sammenlign", "forsøkene dine, og ta dem med videre"]];
  show(trailBar(), el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast")),
    el("p", { class: "overline" }, "Lovlab · prøv en endring"), el("h1", { class: "small" }, "Hva berøres hvis en paragraf endres?"),
    el("p", { class: "lead" }, "Lovlab er en prøvebenk for lover og forskrifter. Du skriver en endring, og laben viser med en gang hva i regelverket noen må se på."),
    el("ol", { class: "lab-steps" }, steps.map(([head, rest]) => el("li", {}, el("strong", {}, head), " " + rest))),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Finn en paragraf"), form, el("p", { class: "soft" }, "Åpne paragrafen i treffene, og velg «Prøv en endring i lovlaben».")),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Eller start med det du vil oppnå"), el("p", {}, link("lab/scenario", "Velg en endring for landet eller kommunene, og se hvilke lover og forskrifter KI mener berøres"), ". Listen er ikke komplett.")),
    cases,
    labField.wayIn(),
    kept.length ? el("section", { class: "group" }, el("h2", { class: "small" }, "Forsøkene dine"), el("ul", { class: "list" }, kept.map(k => el("li", {}, link("lab/" + enc(k.id), k.title || k.id), " (" + number(k.tries) + " forsøk)"))), el("p", { class: "soft" }, "De er bare lagret i denne nettleseren.")) : null,
    starts.length ? el("section", { class: "group" }, el("h2", { class: "small" }, "Eller start med en av disse"),
      el("p", { class: "soft" }, "Disse paragrafene er koblet til et tjenesteområde med brukertall og regnskap, så du kan regne på kostnaden også. Koblingene er ikke validert."),
      el("ul", { class: "list" }, starts.map(l => el("li", {}, link("lab/" + enc(l.section_id), docName(l.document_title, l.document_short_title) + " " + sectionName(l.section_number)), el("div", {}, l.areas.map(a => el("span", { class: "tag", style: "white-space:normal" }, a))))))) : null,
    el("p", { class: "soft" }, "Laben regner ikke ut hva en lovendring vil bety. Den viser hva noen må se på. Forslagene i den er skrevet av KI og er ikke validert, og det er mennesker som vurderer og bestemmer."));
  if (areas) foot(areas);
}
// The address on the screen is this section's, also when it was typed with a plain ":" where a link writes %3A.
function isHere(address) {
  const plainly = text => { try { return decodeURIComponent(text); } catch (error) { return text; } };
  const now = plainly(location.hash.slice(1)), own = plainly(address);
  return now === own || now.startsWith(own + "/");
}
// The reader's own assumption: a percent on the net expenditure of one line of cost, for all kommuner and for one of them.
// Nothing is filled in beforehand (issue #460): a number that already stands there pulls the answer towards it. What the
// reader chooses stands in the address, so that a link, a reload and a copied note keep it: #lab/<section>/<line>/<percent>/<kommune>, with "-" for no percent yet.
// What an address says and the data does not have is told, and no figure is shown for another line or kommune in its place.
function labAssumption(lines, address, asked) {
  const [askedLine, askedPercent, askedKommune] = asked || [], startLine = askedLine ? lines.findIndex(l => l.id === askedLine) : 0;
  const readable = askedPercent && askedPercent !== "-" && Number.isFinite(Number(askedPercent));
  const odd = { line: startLine < 0 ? "Vi fant ikke linjen i regnskapet som står i lenken (" + askedLine + "). Velg en linje." : null,
    percent: askedPercent && askedPercent !== "-" && !readable ? "Vi kunne ikke lese prosenten i lenken (" + askedPercent + "). Skriv et tall." : null, kommune: null };
  let wanted = askedKommune || "", chosenHere = false, lost = false;
  const out = el("div", { role: "status", "aria-live": "polite" });
  const percent = el("input", { type: "number", id: "lab-pct", min: "-100", max: "100", step: "any", value: readable ? askedPercent : "", inputmode: "decimal", style: "width:6.5rem" });
  const line = el("select", { id: "lab-line", "aria-label": "Linje i regnskapet" }, startLine < 0 ? el("option", { value: "", selected: "" }, "Velg en linje") : null, lines.map((l, i) => el("option", { value: String(i), selected: i === startLine ? "" : null }, l.label)));
  const kommune = el("select", { id: "lab-kommune" }, el("option", { value: "" }, "Hele landet"));
  let rows = [];
  const bar = (label, value, top) => el("div", { class: "labbar" }, el("span", {}, label), el("span", { class: "track" }, el("span", { class: "fill", style: "width:" + Math.max(0, Math.min(100, value / top * 100)).toFixed(1) + "%" })), el("span", { class: "amount" }, kroner(value)));
  const small = thousands => Math.abs(thousands) < 1000 ? number(Math.round(thousands * 1000)) + " kr" : kroner(thousands);   // under a million, kroner in full
  const draw = () => {
    const told = Object.values(odd).filter(Boolean);
    if (told.length) { out.replaceChildren(...told.map(words => el("p", { class: "error" }, words))); return; }   // the address keeps what it said until the reader has chosen
    const l = lines[Number(line.value)], p = Number(percent.value), bare = percent.value === "" && !wanted && line.value === "0";
    if (isHere(address)) history.replaceState(null, "", location.pathname + "#" + address + (bare ? "" : "/" + [l.id, percent.value || "-", wanted].filter(Boolean).map(enc).join("/")));
    if (percent.value === "" && !percent.validity.badInput) { out.replaceChildren(el("p", { class: "soft" }, "Skriv en prosent eller velg en av dem over, så regner laben den ut.")); return; }
    if (!Number.isFinite(p) || percent.value === "" || p < -100 || p > 100) { out.replaceChildren(el("p", { class: "error" }, "Skriv et tall mellom −100 og 100.")); return; }
    const k = rows.find(r => r.region_code === kommune.value);
    const block = (name, net, users) => { const then = net * (1 + p / 100), top = Math.max(net, then, 1);
      if (net <= 0) return el("div", { class: "labresult" }, el("h4", {}, name), el("p", {}, "Netto driftsutgifter er " + signed(net, kroner) + " i regnskapet for " + l.year + ": inntektene er minst like store som utgiftene. En prosent på et slikt tall sier lite, så laben regner ikke på det."));
      return el("div", { class: "labresult" }, el("h4", {}, name),
        el("p", {}, el("strong", {}, signed(then - net, small) + " i året"), " med " + signed(p, x => x.toLocaleString("nb-NO") + " %") + " på netto driftsutgifter."),
        bar("Regnskap " + l.year, net, top), bar("Med din forutsetning", then, top),
        users ? el("p", { class: "soft" }, number(users) + " brukere: fra " + number(Math.round(net * 1000 / users)) + " til " + number(Math.round(then * 1000 / users)) + " kr netto per bruker.") : null); };
    out.replaceChildren(wanted && lost ? el("p", { class: "error" }, "Vi fikk ikke hentet kommunene akkurat nå, så tallene for kommunen mangler. Last siden på nytt om litt.") : "",
      block("Kommunene samlet", l.net, l.users), k ? block(k.region_name, k.net, k.users) : "");
  };
  const load = async () => {
    const l = lines[Number(line.value)];   // with an unknown line, the first one gives the names of the kommuner and nothing more
    lost = false; rows = [];
    kommune.replaceChildren(el("option", { value: "" }, "Henter kommunene …"));
    try {
      for (let after = null, first = true; first || after; first = false) {
        const part = await api("/service-areas/" + enc(l.area.id) + "/kommuner", { line: l.id, limit: 200, after });
        rows.push(...part.data); after = part.page.next_after;
      }
    } catch (error) { rows = []; lost = Boolean(error && error.failed); }   // only a request that did not get through is told as that (QA on PR 451)
    kommune.replaceChildren(el("option", { value: "" }, lost ? "Hele landet (vi fikk ikke hentet kommunene)" : "Hele landet"), ...rows.slice().sort((x, y) => x.region_name.localeCompare(y.region_name, "nb")).map(r => el("option", { value: r.region_code }, r.region_name)));
    if (rows.some(r => r.region_code === wanted)) { kommune.value = wanted; odd.kommune = null; }   // the kommune stays chosen when the line of cost changes
    else if (wanted && !lost) {
      kommune.prepend(el("option", { value: "?" }, "Velg en kommune")); kommune.value = "?";
      odd.kommune = chosenHere ? "Kommunen du valgte, har ingen tall for denne linjen. Velg en kommune eller hele landet." : "Vi fant ikke kommunen i lenken (" + wanted + "). Velg en kommune eller hele landet.";
    }
    draw();
  };
  percent.addEventListener("input", () => { odd.percent = null; draw(); }); line.addEventListener("change", () => { if (line.value !== "") { odd.line = null; load(); } });
  kommune.addEventListener("change", () => { if (kommune.value === "?") return; wanted = kommune.value; chosenHere = true; odd.kommune = null; draw(); });
  const preset = n => { const b = el("button", { type: "button" }, signed(n, x => x + " %")); b.addEventListener("click", () => { percent.value = String(n); odd.percent = null; draw(); }); return b; };
  load();
  return el("section", { class: "impact", "aria-labelledby": "lab-own" }, el("p", { class: "overline" }, "Din egen forutsetning"), el("h3", { id: "lab-own" }, "Prøv et tall"),
    el("p", {}, "Sett inn hvor mange prosent du tror netto driftsutgifter i tjenesteområdet endrer seg. Laben ganger prosenten med regnskapet."),
    lines.length > 1 || startLine < 0 ? el("p", {}, el("label", { for: "lab-line" }, "Linje: "), line) : null,
    el("p", {}, el("label", { for: "lab-pct" }, "Endring i prosent: "), percent, " ", [-10, -5, 5, 10].map(preset)),
    el("p", {}, el("label", { for: "lab-kommune" }, "Kommune: "), kommune), out,
    el("p", { class: "limits" }, "Prosenten er din egen. Dataene sier ikke om en endring i paragrafen endrer kostnaden, eller med hvor mye. Tallene gjelder hele tjenesteområdet i kommunenes regnskap (SSB KOSTRA), ikke paragrafen, og et lavere tall er ikke en innsparing noen har funnet."));
}
async function labView(id, asked) {
  const movedOn = pageWatch();
  const path = "/sections/" + enc(id);
  const extra = of => api(path + "/" + of).then(b => b.data).catch(notThere);   // null when the build has none
  const [body, incoming, acts, history, forms, duty, types, areas, outgoing, comments, circulars, rulings] = await Promise.all([api(path), all(path + "/referred-by"), api(path + "/eu-acts"), api(path + "/changes"),
    formsOn(path + "/forms"), formsOn(path + "/duties"), api(path + "/service-types").catch(notThere), api(path + "/service-areas").catch(notThere), all(path + "/refers-to"), extra("comments"), extra("circular-requirements"), extra("court-decisions")]);
  if (movedOn()) return;
  const s = body.data, d = s.document, name = sectionNameWithTitle(s.number, s.title), law = docName(d.title, d.short_title);
  visit("Lab: " + name + " " + short(law, 20));
  const basis = incoming.data.filter(issuedUnder), inText = incoming.data.filter(basisInText), refs = incoming.data.filter(r => r.type === "HENVISER_TIL");
  // what the note names; an act that marks the section while the note leaves it out (issue #206) is not counted as named by the note
  const amended = history.data.filter(r => r.role !== "commencement" && r.source !== "act_marking"), carries = acts.data.filter(a => a.carries_out).length;
  const lines = areas ? areas.data.flatMap(a => a.cost_lines.map(l => ({ ...l, area: a }))) : [];
  const roles = types ? [...new Set(types.data.flatMap(t => t.legal_basis.filter(b => b.section_id === s.id).map(b => roleWord(b.role, b.source === "state"))))] : [];
  // One layer: the count, what it is, and what can be said of it when the section is changed or repealed. `draft` marks the project's own unreviewed content.
  const layers = [
    { n: new Set(basis.map(r => r.from_document_id)).size, title: "Gitt med hjemmel her", is: basis.length ? "Forskrifter som er gitt med hjemmel i denne paragrafen." : "Ingen forskrift i dataene sier at den er gitt med hjemmel i denne paragrafen." },
    inText.length ? { n: fromWhere(inText), title: "Nevner paragrafen som hjemmel i teksten", is: "Bestemmelser i " + documentsOf(inText) + " der ordene «hjemmel i» står ved paragrafen. Det kan være bestemmelsens egen hjemmel eller en omtale av paragrafen; programmet skiller ikke de to." } : null,
    { n: fromWhere(refs), title: "Viser hit", is: (refs.some(r => r.place) ? "Steder i " : "Bestemmelser i ") + documentsOf(refs) + " viser til paragrafen." },
    forms ? { n: new Set(forms.data.map(f => f.form_id)).size, title: "Skjemaer", is: forms.data.length ? formsWords(forms.data) + " oppgir paragrafen som lovhjemmel." : "Ingen rapporteringsskjemaer i Oppgaveregisteret oppgir paragrafen som lovhjemmel." } : null,
    types ? { n: types.data.length, title: "Tjenester lest ut av paragrafen", draft: true, is: types.data.length ? "Prosjektet har lest " + (types.data.length === 1 ? "én tjeneste" : number(types.data.length) + " tjenester") + " ut av paragrafen: " + types.data.map(t => t.label).join(", ") + ". I paragrafen har prosjektet lest: " + roles.join(" og ") + ". Lesningen er skrevet av KI (" + aiWrote(types.data) + ")." : "Prosjektet har ikke lest noen tjeneste ut av paragrafen. Listen er ikke fullstendig." } : null,
    duty ? { n: duty.data.length, title: "Kandidat til plikt for kommunen", draft: true, is: duty.data.length ? "Et program har funnet ord som «kommunen skal» i paragrafen." : "Programmet har ikke funnet ord som «kommunen skal» i paragrafen. Det finner ikke alt." } : null,
    areas ? { n: areas.data.length, title: "Tjenesteområde, brukere og kostnad", draft: true, is: areas.data.length && !lines.length ? "Prosjektet har koblet paragrafen til " + areas.data.map(a => a.label).join(" og ") + ", men har ingen regnskapstall for området" + (areas.data.every(a => a.level === "fylkeskommune") ? ": tjenesten ytes av fylkeskommunen, og bare kommunenes regnskap er lest." : ".") : areas.data.length ? lines.map(l => lineName(l) + ": " + (l.users ? number(l.users) + " brukere og " : "") + "netto " + kroner(l.net) + " i regnskapet for " + l.year).join(". ") + ". Tallene gjelder hele tjenesteområdet, ikke paragrafen." : "Prosjektet har ikke koblet paragrafen til et tjenesteområde med tall. Sju områder er koblet." } : null,
    { n: acts.data.length, title: "EU-rettsakter", is: acts.data.length ? "Det lenkes til " + (acts.data.length === 1 ? "én rettsakt" : number(acts.data.length) + " rettsakter") + " fra paragrafen" + (carries ? ", og paragrafen sier selv at den gjennomfører " + number(carries) + " av dem." : ". Paragrafen sier ikke selv at den gjennomfører noen av dem.") : "Det lenkes ikke til noen EU-rettsakt fra paragrafen. " + (documentCarriesOut(d, acts.page && acts.page.document_carries_out) || "") },
    { n: amended.length, title: "Endret før", is: d.kind === "law" ? (amended.length ? "Noten under paragrafen nevner " + (amended.length === 1 ? "én lov eller forskrift" : number(amended.length) + " lover og forskrifter") + " som har endret den." : "Noten under paragrafen nevner ingen endring.") : "Vi har bare lest den siste endringen i notene i forskrifter. Historikken er ikke med her." },
  ].filter(Boolean);
  const list = el("ol", { class: "layers" }, layers.map(l => el("li", {}, el("span", { class: "figure" }, number(l.n)), el("span", {}, el("strong", {}, l.title + ". "), l.draft ? [notReviewed(), " "] : null, l.is))));
  const money = labMoney.panel({ section: s, areas: areas ? areas.data : [], lines });
  // The answer every page about a provision shares (consequence.js). Where the lab has its own calculator, whose choices stand in the address, that one is kept and the answer comes without one.
  const affected = consequence.block({ sections: [s.id], name: sectionHeadWithTitle(s.number, s.title) }, { id: "lab-konsekvens", calculator: !lines.length });
  const bench = labBench.bench({ section: s, incoming: incoming.data, outgoing: outgoing.data, acts: acts.data, forms: forms && forms.data, types: types && types.data, comments, circulars, rulings, money, affected, own: lines.length ? labAssumption(lines, "lab/" + enc(id), asked) : null });
  show(trailBar(), el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast")),
    el("p", { class: "crumbs" }, link("lab", "Lovlab"), " › ", link("section/" + enc(s.id), law + " " + name)),
    el("h1", { class: "small" }, "Lovlab: hva berøres hvis " + name + " i " + law + " endres?"),
    s.status !== "in_force" ? el("p", {}, el("span", { class: "tag strong" }, "Paragrafen er merket som opphevet i kilden")) : null,
    el("p", { class: "lead" }, "Skriv en endring. Laben viser hva noen må se på, og du vurderer hva det betyr."),
    pictureNote(d, s), bench.node,
    el("details", { class: "lawtext", "data-in-full": "" }, el("summary", {}, "Paragrafens tekst i dag"), sectionText(d, s, "Vi har ikke teksten til denne paragrafen.")),
    el("details", { class: "lawtext" }, el("summary", {}, "Alt vi vet om koblingene, lag for lag"), list,
      el("p", {}, link("section/" + enc(s.id), "Se hver liste på paragrafens side"), " · ", link("document/" + enc(d.id), "Se hele " + law))),
    el("p", {}, link("arbeidsbenk/paragraf/" + enc(id), "Lag et utkast til konsekvenskapittel om paragrafen")),
    el("p", { class: "soft" }, "Ikke med: lokale forskrifter, avgjørelser fra Høyesterett før november 2021, dommer fra andre domstoler og forarbeider. Steder som bygger på paragrafen uten å vise til den, finner laben ikke."),
    caveats(incoming), areas && areas.data.length ? caveats(areas) : null);
  bench.start(); money.start();
  foot(body, forms, areas && areas.data.length ? areas : null);
}
// ---- for a kommune (issues #23 and #18): what it must deliver, why (the law) and how (procedure, and how it is produced today) ----
const WHY = ["right", "duty", "responsibility", "purpose"], HOW = ["procedure", "may"];
// The window for the changes on the kommune page (issue #222). Each row is a section whose note names its law's latest change; a row is
// counted when that change applies from `from` (yyyy-mm-dd) or later. A row with no day is never inside a window. No `from`: every row.
const changedFrom = (rows, from) => from ? rows.filter(r => /^\d{4}-\d{2}-\d{2}/.test(r.in_force || "") && r.in_force.slice(0, 10) >= from) : rows;
const WINDOWS = [["1", "fra 1. januar i fjor"], ["3", "de siste tre årene"], ["10", "de siste ti årene"], ["alle", "alle, uansett dato"]];
const windowStart = (back, now) => back === "alle" ? null : (now.getFullYear() - Number(back)) + "-01-01";
const basisLinks = bases => bases.flatMap((b, i) => [i ? ", " : "", b.in_build ? link("section/" + enc(b.section_id), docName(b.document_title, b.document_short_title) + " " + sectionName(b.section_number)) : b.ref, " (" + (ROLE[b.role] || b.role) + ")"]);
async function changedAll() {   // every section with a service type resting on it, all pages, so the window can be drawn over all of them
  const rows = [];
  let body = null;
  for (let after = null, first = true; first || after; first = false) { body = await api("/changed-sections", { on: "service-types", kind: "law", limit: 200, after }); rows.push(...body.data); after = body.page.next_after; }
  return { data: rows, page: body.page };
}
// Which services a reader's words find (issue #303): every word must stand in the service's own words (name, who it is for, its area) or in
// one and the same section it is read from, so "barnevernsloven 1-6" finds that section and not § 1-6 of another law. A word that starts
// with a digit is a section number, met whole or up to a hyphen: "1" finds § 1 and § 1-2, never § 16.
function serviceFinds(t, words) {
  const cut = text => String(text || "").toLowerCase().split(/[^a-zæøå0-9-]+/).filter(Boolean);
  const met = (word, pool) => pool.some(p => /^\d/.test(word) ? p === word || p.startsWith(word + "-") : p.includes(word));
  const asked = cut(words), own = cut([t.label, t.recipients, t.area_label].join(" "));
  return (t.legal_basis.length ? t.legal_basis : [{}]).some(b => { const all = [...own, ...cut([b.document_title, b.document_short_title, b.in_build === 0 || b.in_build === false ? b.ref : "", b.section_number].join(" "))];
    return asked.every(w => met(w, all)); });
}
// The kommune a reader has typed: the name as SSB writes it, or the one name that starts with what is typed. Nothing is guessed between two.
// A kommune can have several official names ("Guovdageaidnu - Kautokeino"), and any of them finds it.
function kommunerNamed(kommuner, typed) {
  const name = typed.trim().toLowerCase(), names = k => [k.name, ...k.name.split(" - ")].map(n => n.toLowerCase());
  const exact = kommuner.filter(k => names(k).includes(name));
  return !name ? [] : exact.length ? exact : kommuner.filter(k => names(k).some(n => n.startsWith(name)));
}
function kommuneNamed(kommuner, typed) {
  const found = kommunerNamed(kommuner, typed);
  return found.length === 1 ? found[0] : null;
}
// Every kommune the build has figures for, with code and name.
async function kommuneNames(withFigures) {
  const names = [];
  if (withFigures.length) for (let after = null, first = true; first || after; first = false) {
    const part = await api("/service-areas/" + enc(withFigures[0].id) + "/kommuner", { limit: 200, after });
    names.push(...part.data.map(r => ({ code: r.region_code, name: r.region_name }))); after = part.page.next_after;
  }
  return names;
}
// Without a code the page opens on the reader's own kommune, which is kept in their browser; "alle" is every kommune together. Only a
// choice the reader makes is kept: a kommune opened from someone's link does not take the place of their own.
async function kommuneView(asked) {
  const movedOn = pageWatch();
  const code = asked || keep.get("kommune") || "alle";
  const [
    whole,
    types,
    areas,
    duties,
    changed,
    sheets,
    side,
    hearings,
    comingBody,
  ] = await Promise.all([   // the page stands without them, and says so
    /^\d{4}$/.test(code) ? api("/kommuner/" + enc(code)).catch(notThere) : null,
    api("/service-types"),
    api("/service-areas").catch(notThere),
    api("/duties", { limit: 1 }).catch(notThere),
    changedAll().catch(notThere),
    api("/decision-sheets").catch(error => error && error.failed ? { failed: true } : null),
    /^\d{4}$/.test(code) ? api("/kommuner").catch(notThere) : null,
    api("/hearings").catch(error => error && error.failed ? { failed: true } : null),
    coming.forKommune().catch(notThere),
  ]);
  const withFigures = areas ? areas.data.filter(a => a.cost_lines.length) : [];
  const kommuner = await kommuneNames(withFigures);
  const chosen = kommuner.find(k => k.code === code) || null;
  const own = {};   // the chosen kommune's own lines of cost, per service area
  if (chosen) await Promise.all(withFigures.map(a => api("/service-areas/" + enc(a.id) + "/kommuner/" + enc(chosen.code)).then(b => { own[a.id] = b.data.lines; }).catch(notThere)));
  if (movedOn()) return;
  if (chosen && !asked) history.replaceState(null, "", "#kommune/" + enc(chosen.code));   // the address says which kommune is shown, also when it is copied
  visit(chosen ? short(chosen.name, 28) : "Kommunens oppgaver");
  const home = mineKommune();
  const mine = types.data.filter(t => t.level !== "fylkeskommune" && !ofState(t) && t.legal_basis.length).sort((x, y) => x.label.localeCompare(y.label, "nb"));
  const pick = el("input", { type: "text", id: "kommune-velg", list: "kommune-navn", autocomplete: "off", placeholder: "Skriv navnet" }), pickSays = el("p", { class: "soft", role: "status" });
  // The first choice is kept as the reader's own. After that a choice only shows a kommune: a look at a neighbour must not replace it.
  const go = (k, own) => { if (own || !home) { rememberKommune(k); keep.set("lagret", k.code); } if (k === chosen) { route(); return; } pickSays.textContent = ""; location.hash = "kommune/" + enc(k.code); };
  pick.addEventListener("change", () => { const k = kommuner.filter(x => x.name.toLowerCase() === pick.value.trim().toLowerCase()); if (k.length === 1 && k[0] !== chosen) go(k[0]); });
  const forget = chosen && home ? el("button", { type: "button" }, "Glem kommunen og det jeg følger") : null;
  if (forget) forget.addEventListener("click", () => { forgetKommune(); pickSays.textContent = "Glemt. Ingenting er lagret om kommunen din."; forget.remove(); });
  const picker = el("form", { class: "kommunevalg" }, el("label", { for: "kommune-velg" }, chosen ? "Bytt kommune" : "Velg kommune"), pick,
    el("datalist", { id: "kommune-navn" }, kommuner.slice().sort((x, y) => x.name.localeCompare(y.name, "nb")).map(k => el("option", { value: k.name, "data-code": k.code }))),
    el("button", { type: "submit" }, "Vis"), chosen ? link("kommune/alle", "Alle kommuner samlet") : null, forget, pickSays);
  const place = locator(kommuner, pick, k => { keep.set("fant", k.code); go(k, true); });
  picker.prepend(place.box);
  picker.addEventListener("submit", event => { event.preventDefault(); const k = kommuneNamed(kommuner, pick.value);
    const several = k ? [] : kommunerNamed(kommuner, pick.value);
    if (k) go(k); else if (several.length > 1 && several.length < 7) pickSays.replaceChildren("Flere kommuner passer. Velg: ", ...several.map(s => el("button", { type: "button", onclick: () => go(s) }, s.name)));
    else pickSays.textContent = pick.value.trim() ? "Fant ikke én kommune med det navnet. Velg et navn fra listen." : "Skriv navnet på kommunen først."; });
  if (!chosen && code !== "alle" && kommuner.length) {   // a mistyped or outdated number is said, and no figures stand under it (issue #461)
    show(trailBar(), el("h1", { class: "small" }, "Vi fant ingen kommune med nummer " + code), el("p", {}, "Numrene endres når kommuner slås sammen eller deles. Velg kommunen din her."), picker);
    foot(areas); return;
  }
  if (!home && !asked) placeAllowed().then(yes => { if (yes && picker.isConnected) borders().then(place.look).catch(() => {}); });
  // The areas with accounts, a row for each line of cost. The figures are SSB's; the order is the build's, and nothing is ranked.
  const accountRows = withFigures.flatMap(a => { return a.cost_lines.map(l => ({ a, l })); });
  const accountYears = [...new Set(accountRows.map(r => r.l.year))].sort().join(" og ");
  const cells = (heads, values) => values.map((v, i) => i ? el("td", { class: heads[i][1] ? "num" : null, "data-head": heads[i][0] }, v) : el("th", { scope: "row" }, v));
  const heads = [["Tjenesteområde"], ["Netto", true], ["Brukere", true], ["Se mer"]];
  const accounts = !withFigures.length ? null : el("section", { class: "group", id: "k-regnskap", tabindex: "-1" }, el("h2", { class: "small" }, "Hva kommunene brukte"),
    el("div", { class: "datatable" }, el("table", { class: "rows plain" },
      el("caption", {}, "Netto driftsutgifter i områdene med regnskap" + (accountYears ? ", regnskap " + accountYears : "") + " (SSB KOSTRA), alle kommuner med tall lagt sammen."),
      el("thead", {}, el("tr", {}, heads.map(h => el("th", { scope: "col", class: h[1] ? "num" : null }, h[0])))),
      el("tbody", {}, accountRows.map(({ a, l }) => { const more = link("service-area/" + enc(a.id), "Kommune for kommune");
        more.setAttribute("aria-label", more.textContent + ": " + a.label);
        const name = a.cost_lines.length < 2 ? a.label : [a.label, el("div", { class: "soft" }, l.label)];
        const users = l.users ? number(l.users) : "–";
        return el("tr", {}, cells(heads, [name, kroner(l.net), users, more])); })))),
    el("p", { class: "soft" }, "En strek betyr at SSB ikke oppgir tallet, eller at prosjektet ikke har et brukertall for linjen. Tallene gjelder hele tjenesteområdet, ikke en enkelt paragraf."));
  const item = t => { const read = t.legal_basis.filter(b => WHY.includes(b.role)), why = read.length ? read : t.legal_basis.filter(b => b.role === "named"), how = t.legal_basis.filter(b => HOW.includes(b.role));
    return el("li", {}, el("strong", {}, link("service-type/" + enc(t.id), t.label)), " ", typesByAi([t]), " ", link("service-type/" + enc(t.id), "Les lovteksten"),
      el("div", {}, el("strong", {}, "Hva: "), t.label + (t.recipients ? ", for " + t.recipients.charAt(0).toLowerCase() + t.recipients.slice(1) + "." : ". Hvem den gjelder, er ikke skrevet ned.")),
      el("div", {}, el("strong", {}, "Hvorfor: "), why.length ? basisLinks(why) : "vi har ikke funnet en paragraf som gir retten eller plikten."),
      how.length ? el("div", {}, el("strong", {}, "Hvordan: "), basisLinks(how)) : null); };
  const groups = [...(areas ? areas.data : []).map(a => ({ area: a, label: a.label, types: mine.filter(t => t.service_area_id === a.id) })),
    ...inFields(mine.filter(t => !t.service_area_id || !(areas && areas.data.some(a => a.id === t.service_area_id)))).map(([field, rows]) => ({ area: null, label: areas && areas.data.some(a => a.label === field) ? field + ", andre tjenester" : field, types: rows }))].filter(g => g.types.length)
    .map(g => { const rows = g.types.map(t => ({ t: { ...t, area_label: g.area ? g.area.label : "" }, node: item(t) })), figure = el("span", {});
      return { rows, figure, box: el("details", { class: "servicegroup" }, el("summary", {}, g.label + " (", figure, ")"),
        g.area && !g.area.cost_lines.length ? el("p", { class: "soft" }, "Prosjektet har ingen regnskapstall for dette området.") : null, el("ul", { class: "list" }, rows.map(r => r.node))) }; });
  // The field that finds a service, or the sections behind it: with words in it the groups with a hit open and the rest go away;
  // emptied, the groups fold again. A group's own open and closed state is the reader's until something is typed.
  const find = el("input", { type: "search", id: "tjeneste-finn", autocomplete: "off", placeholder: "f.eks. barnehage eller barnevernsloven § 1-6" }), findSays = el("p", { class: "soft", role: "status" }), findNone = el("p", {});
  const drawFound = () => { const words = find.value.trim(); let hits = 0;
    for (const g of groups) { let n = 0; for (const r of g.rows) { const hit = !words || serviceFinds(r.t, words); r.node.hidden = !hit; if (hit) n++; }
      hits += n; g.figure.textContent = number(n); g.box.hidden = !n; g.box.open = !!words; }
    findSays.textContent = words ? number(hits) + " av " + number(mine.length) + " tjenester" : number(mine.length) + " tjenester i " + number(groups.length) + (groups.length === 1 ? " gruppe" : " grupper") + ". Åpne en gruppe, eller søk.";
    findNone.hidden = !!hits; findNone.replaceChildren(...(hits ? [] : ["Ingen tjeneste i utkastet passer. Utkastet er ikke fullstendig, så regelen kan likevel finnes. ", link("search/section/" + enc(words), "Søk i lover og forskrifter i stedet")])); };
  find.addEventListener("input", drawFound);
  drawFound();
  const lines = chosen ? withFigures.flatMap(a => own[a.id] || []) : withFigures.flatMap(a => a.cost_lines);
  const year = lines.length ? lines[0].year : "";
  const tile = (label, figure, under) => el("li", { class: "stat" }, el("div", { class: "label" }, label), el("div", { class: "figure" }, figure), el("div", { class: "sub" }, under));
  const jump = (id, words) => { const b = el("button", { type: "button" }, words); b.addEventListener("click", () => { const to = document.getElementById(id); if (to) { to.scrollIntoView(); to.focus({ preventScroll: true }); } }); return b; };
  // The changes tile, tab and list are drawn over the window the reader picks; the default is from 1 January last year.
  let back = WINDOWS.some(w => w[0] === keep.get("endringer-vindu")) ? keep.get("endringer-vindu") : "1";
  const areaSections = a => new Set(a.sections.map(x => x.section_id)), inWindow = () => changedFrom(changed.data, windowStart(back, new Date()));
  const mineSections = new Set(withFigures.filter(a => followed().includes(a.id)).flatMap(a => [...areaSections(a)]));
  const onlyMine = chosen && mineSections.size ? el("input", { type: "checkbox", id: "endringer-folger" }) : null;
  const windowPick = el("select", { id: "endringer-vindu" }, WINDOWS.map(w => el("option", { value: w[0] }, w[1])));
  const touchedFigure = el("div", { class: "figure" }), touchedSub = el("div", { class: "sub" }), touchedTab = changed ? jump("k-endringer", "") : null, changedBody = el("div", {});
  const touched = changed ? changed.data.length : null;
  const changedItem = r => el("li", {}, link("section/" + enc(r.section_id), docName(r.title, r.short_title) + " " + sectionNameWithTitle(r.number, r.section_title)),
    el("span", { class: "tag", style: "margin-left:8px" }, r.in_force ? "siste endring i loven, fra " + day(r.in_force) : "siste endring i loven, uten dato i dataene"),
    notBegun(r.applies_from) ? el("span", { class: "tag", style: "margin-left:8px" }, "paragrafen: trer i kraft " + day(r.applies_from)) : null,
    el("div", { class: "soft" }, number(r.service_types) + (r.service_types === 1 ? " tjeneste" : " tjenester") + " bygger på paragrafen. ", el("span", { class: "not-in-note" }, link("lab/" + enc(r.section_id), "Se hva som er koblet til den"))),
    el("div", { class: "soft", "data-vedtak": r.section_id + " " + (r.act_id || "") }));
  // Stortinget's decision behind each change (issue #409): the section's own history names the act and where it came from.
  // It is asked for after the list is shown, for the rows in the window only, and a row whose history has no decision says nothing.
  const decisions = new Map();
  const decisionOf = r => { if (!decisions.has(r.section_id)) decisions.set(r.section_id, api("/sections/" + enc(r.section_id) + "/changes").then(b => b.data, () => []));
    return decisions.get(r.section_id).then(rows => (rows.find(h => h.act_id === r.act_id && h.origin) || {}).origin || null); };
  const showDecisions = rows => rows.slice(0, 30).forEach(async r => { const origin = await decisionOf(r);
    const place = [...changedBody.querySelectorAll("[data-vedtak]")].find(n => n.getAttribute("data-vedtak") === r.section_id + " " + (r.act_id || ""));
    if (origin && place && !place.childNodes.length) place.append("Endringen kom fra: ", originLine(origin)); });
  const drawChanged = () => {
    if (!changed) return;
    windowPick.value = back;
    const pool = onlyMine && onlyMine.checked ? changed.data.filter(r => mineSections.has(r.section_id)) : changed.data;
    const from = windowStart(back, new Date()), inside = changedFrom(pool, from), outside = pool.filter(r => !inside.includes(r));
    touchedFigure.textContent = number(inside.length);
    touchedSub.textContent = (from ? "lovens siste endring gjelder fra " + day(from) + " eller senere." : "alle datoer, også uten dato.") + " Bare den siste endringen i hver lov telles, ikke de før den.";
    const every = changedFrom(changed.data, from).length, names = withFigures.filter(a => followed().includes(a.id)).map(a => a.label).join(", ");
    touchedTab.textContent = "Endringer (" + number(every) + ")";   // always all of them: the choice of areas narrows the list, not the count
    changedBody.replaceChildren(...[   // a part that is not there is left out; replaceChildren would write a null as a word
      el("p", {}, "Bare den siste endringen i hver lov er med. En paragraf som ble endret av en tidligere endringslov, er ikke med, selv om endringen er ny. Hva endringen gikk ut på, står ikke i dataene."),
      ...(inside.length ? [el("ul", { class: "list" }, (chosen ? inside.slice(0, 4) : inside).map(changedItem)),
        chosen && inside.length > 4 ? el("details", {}, el("summary", { class: "not-in-note" }, "Vis " + number(inside.length - 4) + " til"), el("ul", { class: "list" }, inside.slice(4).map(changedItem))) : null]
        : [every ? el("p", {}, "Ingen av de " + number(every) + " endrede paragrafene er koblet til områdene du følger (" + names + "). ", el("button", { type: "button", onclick: () => { onlyMine.checked = false; drawChanged(); onlyMine.focus(); } }, "Vis alle " + number(every)))
        : el("p", { class: "soft" }, "Ingen paragraf en tjeneste bygger på, har en note som nevner lovens siste endring" + (from ? " når den endringen gjelder fra " + day(from) + " eller senere." : "."))]),
      outside.length ? el("details", {}, el("summary", {}, "Ikke med i tallet: eldre eller uten dato (" + number(outside.length) + ")"), el("ul", { class: "list" }, outside.map(changedItem))) : null].filter(part => part));
    showDecisions(inside);
  };
  const areaTable = el("div", {}), drawAreas = () => { if (chosen && withFigures.length) areaTable.replaceChildren(areasOf(chosen.name, chosen.code, withFigures, own, changed ? a => { const at = areaSections(a); return inWindow().filter(r => at.has(r.section_id)).length; } : null)); };
  windowPick.addEventListener("change", () => { back = windowPick.value; keep.set("endringer-vindu", back); drawChanged(); drawAreas(); });
  if (onlyMine) onlyMine.addEventListener("change", drawChanged);
  drawAreas();
  drawChanged();
  const services = el("section", { class: "group", id: "k-tjenester", tabindex: "-1" }, el("h2", { class: "small" }, "Tjenestene og paragrafene bak dem"),
      el("p", {}, number(mine.length) + " tjenester med paragrafer i lov eller forskrift. Listen er skrevet av KI" + (aiWrote(mine) ? " (" + aiWrote(mine) + ")" : "") + ". Ingen som kjenner fagfeltet, har validert den, og den er ikke fullstendig. Det som står i parentes ved hver paragraf, er KI-ens vurdering. ", link("service-types", "Se også tjenester uten paragraf")),
      el("p", { class: "finn" }, el("label", { for: "tjeneste-finn" }, "Finn en tjeneste eller en paragraf"), find), findSays, findNone,
      groups.map(g => g.box),
      el("details", { class: "servicegroup" }, el("summary", {}, "Slik er listen laget"),
        el("p", {}, "For hver tjeneste står hva den er, hvorfor kommunen yter den (paragrafene som gir retten eller plikten), og hvordan (paragrafene om saksbehandlingen). For områdene med regnskap står det over hva tjenesten kostet" + (chosen ? " og hvordan den er løst." : ".")),
        el("p", {}, el("strong", {}, "Hvordan er det tynneste: "), "prosjektet har lest ut en paragraf om saksbehandlingen eller om noe kommunen kan velge for " + number(mine.filter(t => t.legal_basis.some(b => HOW.includes(b.role))).length) + " av de " + number(mine.length) + " tjenestene. Det som ellers står om hvordan, er regnskapet: hva kommunen brukte, og om den produserer selv eller kjøper fra andre.")),
      reviewIt());
  const changes = changed ? el("section", { class: "group", id: "k-endringer", tabindex: "-1" }, el("h2", { class: "small" }, "Endringer i paragrafer som tjenestene bygger på"),
      el("p", { class: "soft" }, "Paragrafer der Lovdatas note nevner lovens siste endring, og som en tjeneste bygger på, slik prosjektet leser loven. Datoen er når den endringen gjelder fra."),
      el("p", {}, el("label", { for: "endringer-vindu" }, "Tell endringer som gjelder: "), windowPick), onlyMine ? el("p", {}, onlyMine, " ", el("label", { for: "endringer-folger" }, "Bare områdene jeg følger")) : null, changedBody,
      el("p", { class: "not-in-note" }, link("changed-sections/service-types", "Se listen over endrede paragrafer"), " · ", link("changes", "Følg endringene som feed"))) : null;
  const heard = kommuneHearings(hearings, chosen, types.data, withFigures, own), hearingsBody = hearings && !hearings.failed ? hearings : null;
  const heardTab = heard ? jump("k-horinger", "Høringer" + (heard.count === null ? "" : " (" + number(heard.count) + ")")) : null;
  if (chosen) {
    const foundHere = keep.get("fant") === chosen.code, saved = keep.get("lagret") === chosen.code; keep.set("fant", ""); keep.set("lagret", "");   // said once, right after the choice
    const other = home && home.code !== chosen.code, panel = el("details", { class: "bytt not-in-note" }, el("summary", {}, "Bytt kommune"), picker);
    const mineNow = el("button", { type: "button" }, other ? "Gjør " + chosen.name + " til min" : "Husk " + chosen.name + " som min kommune");
    mineNow.addEventListener("click", () => { rememberKommune(chosen); keep.set("lagret", chosen.code); route(); });
    const overview = duties ? el("section", { class: "group", id: "k-krav", tabindex: "-1" }, el("h2", { class: "small" }, "Krav, rapportering og tilsyn"),
      el("p", {}, "Det finnes ingen totaloversikt over kravene kommunene står overfor, viser ", el("a", { href: "https://www.riksrevisjonen.no/rapporter-mappe/no-2025-2026/myndighetenes-arbeid-med-a-sikre-effektiv-ressursbruk-i-offentlig-sektor/", rel: "noopener" }, "Riksrevisjonen"), " i Dokument 3:15 (2025–2026). Dette er et utkast til en slik oversikt. Den gjelder alle kommuner. ", notReviewed()),
      el("ul", { class: "list" }, el("li", {}, link("duties", "Mulige plikter, lov for lov"), el("div", { class: "soft" }, number(duties.page.candidates) + " paragrafer i " + number(duties.page.laws) + " lover")),
        el("li", {}, link("duties/forskrift", "Mulige plikter i forskrifter")), el("li", {}, link("supervision", "Paragrafer som kan gi staten tilsyn med kommunen, eller en sanksjon mot den"))),
      el("p", { class: "soft" }, "Alt samlet for ett tjenesteområde får du ved å velge et av lovtallene i tabellen over.")) : null;
    const ahead = aheadOf(whole ? whole.data : null, chosen.name, withFigures, own), economy = whole ? economyOf(whole.data, chosen.name) : null, robek = whole ? robekPart(whole.data, chosen.name) : null, houses = whole ? buildingsOf(whole.data, chosen.name) : null, state = whole ? statePart(whole.data, chosen.name) : null;
    const folded = el("details", { class: "servicegroup not-in-note", id: "k-alle-tjenester" }, el("summary", {}, "Alle tjenestene og paragrafene bak (" + number(mine.length) + ")"), services);
    const said = whole && whole.data.brief ? brief.draw(whole.data.brief, chosen.name, null, d => workbenchWays.way(chosen.code, d), sheetsOf(sheets, chosen.code)) : null;
    const onTheWay = coming.onKommune(comingBody), meetings = whole ? politicalMeetings(chosen.name, whole.data.meetings, whole.data.own_sources) : null;
    const alike = side ? sameFuture(side, chosen) : null, ready = whole ? preparednessOf(whole.data.outlook, chosen.name) : null, hazard = whole ? hazardOf(whole.data.outlook, chosen.name, chosen.code) : null, supply = whole ? supplyOf(whole.data.outlook, chosen.name) : null, climate = whole ? climateOf(whole.data.outlook, chosen.name, whole.provenance) : null, health = whole ? healthOf(whole.data.outlook, chosen.name) : null;
    const jumps = el("p", { class: "tabs row" },
      whole ? el("a", { class: "open", href: "#" + workbenchWays.address(chosen.code) }, "Lag en sak") : null,
      el("a", { class: "open", href: "#farekart/" + enc(chosen.code) }, "Farekart"),
      whole ? jump("k-varsel", "Vær oppmerksom på") : null,
      robek && robek.id ? jump("k-robek", whole.data.robek.listed ? "ROBEK" : "Merforbruk") : null,
      state ? jump("k-stat", "Pengene fra staten") : null,
      economy ? jump("k-okonomi", "Økonomi") : null,
      ready ? jump("k-beredskap", "Beredskap") : null,
      hazard ? jump("k-naturfare", "Naturfare") : null,
      supply ? jump("k-vann-og-nett", "Vann og nett") : null,
      climate ? jump("k-klima", "Klima") : null,
      health ? jump("k-folkehelse", "Folkehelse") : null,
      onTheWay ? jump("k-kommende", "På vei") : null,
      meetings ? jump("k-moter", "Møter") : null,
      jump("k-omrader", "Tjenesteområder"),
      whole ? link("kommune-lokalt/" + enc(chosen.code), "Skjemaer og forskrifter") : null,
      link("produksjon/" + enc(chosen.code), "Hva det koster å drive tjenestene"),
      houses ? jump("k-bygg", "Bygg") : null,
      alike ? jump("k-samme", "Samme framtid") : null,
      heardTab,
      touchedTab,
      overview ? jump("k-krav", "Krav") : null,
      jump("ta-med", "Ta med videre"));
    const picture = whole ? el("div", { class: "outlook" }) : null;   // drawn when it stands on the page, since the pictures take their size from it
    show(trailBar(), el("div", { class: "kommunehode" }, el("div", {}, el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast")), lens() === "kommuneleder" ? el("p", { class: "overline" }, "Kommunalledelse" + (home && !other ? " · din kommune" : "")) : null,
        el("h1", { class: "small" }, chosen.name)), panel),
      other ? el("p", { class: "note not-in-note" }, "Du ser på " + chosen.name + ". Din kommune er " + home.name + ". ", link("kommune/" + enc(home.code), "Gå til " + home.name), " ", mineNow) : !home ? el("p", { class: "not-in-note" }, mineNow) : null,
      foundHere || saved ? el("p", { role: "status", class: "not-in-note" }, foundHere ? "Du ser ut til å være i " + chosen.name + ". Feil kommune? Velg «Bytt kommune». " : null, saved ? chosen.name + " er lagret som din kommune i denne nettleseren." : null) : null,
      said || (whole ? noSummary(chosen.name, chosen.code) : null),   // a request that failed says nothing about the summary
      decisionsFor(sheets, chosen.code, !!said),
      picture || jumps,
      ready,
      hazard,
      supply,
      climate,
      health,
      onTheWay,
      meetings,
      areaTable,
      houses,
      alike,
      ahead ? el("details", { class: "servicegroup" }, el("summary", {}, "Alle tall for årene framover"), ahead) : null,
      heard && heard.section,
      changes,
      overview,
      folded,
      whole ? ownSources(chosen.name, whole.data.own_sources, chosen.code) : null,
      notKnown(chosen.name, !!said),
      caveats(types));
    if (picture) outlook.draw(picture, { whole: whole.data, lines: withFigures.flatMap(a => own[a.id] || []), name: chosen.name, code: chosen.code, robek, state, economy, jumps });
    foot(...[types, areas, duties, whole, side, hearingsBody].filter(Boolean));
    return;
  }
  const title = el("h1", { class: "small" }, "Hva må en kommune levere, hvordan og hvorfor?");
  const what = el("p", {}, "Et oppslag til budsjett, økonomiplan og saksframlegg. Det erstatter ikke kommunens egne systemer eller en juridisk vurdering.");
  show(trailBar(), el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast"), notReviewed()),
    lens() === "kommuneleder" ? el("section", { class: "workspace", "aria-label": "Arbeidsflate for Kommunalledelse" }, el("span", { class: "mark not-in-note", "aria-hidden": "true" }, roleIcon("kommuneleder")),
      el("div", {}, el("p", { class: "overline" }, "Kommunalledelse · arbeidsflate"), title, what)) : [title, what],
    kommuner.length ? picker : null,
    el("ul", { class: "stats", "aria-label": "Nøkkeltall" },
      tile("Tjenester knyttet til lovene", number(mine.length), "utkast, ikke validert"),
      lines.length ? tile("Netto i områdene med regnskap", kroner(lines.reduce((n, l) => n + l.net, 0)), "alle kommuner, regnskap " + year + ", " + number(lines.length) + " linjer") : null,
      touched === null ? null : el("li", { class: "stat" }, el("div", { class: "label" }, "Endrede paragrafer med en tjeneste"), touchedFigure, touchedSub),
      duties ? tile("Kandidater til plikt", number(duties.page.candidates), "paragrafer i " + number(duties.page.laws) + " lover, ikke validert") : null),
    el("p", { class: "tabs" }, heardTab, accounts ? jump("k-regnskap", "Regnskap") : null, jump("k-tjenester", "Tjenester (" + number(mine.length) + ")"), touchedTab, duties ? jump("k-plikter", "Plikter (" + number(duties.page.candidates) + ")") : null),
    heard && heard.section,
    accounts,
    el("p", {}, link("produksjon/alle", "Se hva det koster å drive tjenestene, uten det som betales ut")),
    services,
    changes,
    duties ? el("section", { class: "group", id: "k-plikter", tabindex: "-1" }, el("h2", { class: "small" }, "Plikter utenom tjenestene"),
      el("p", {}, "Et program har funnet ord som «kommunen skal» i " + number(duties.page.candidates) + " paragrafer i " + number(duties.page.laws) + " lover. Mange av dem er plikter som ikke er en tjeneste: planer, tilsyn, rapportering. ", notReviewed()),
      el("p", {}, link("duties", "Se kandidatene, lov for lov"))) : null,
    el("p", { class: "soft" }, "Ikke med: forskrifter, rundskriv og veiledere, som ofte sier mer om hvordan enn loven gjør. Fylkeskommunens tjenester står i ", link("service-types", "hele listen"), "."),
    caveats(types));
  foot(quotedOnly(types, []), areas, duties, hearingsBody);
}
