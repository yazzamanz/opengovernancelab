// ---- possible faults in the rules: what KI found in laws, regulations, circulars and registers, for the body responsible to put right ----
// Three things are kept apart in words on every finding: what the sources say (their own words, with a link), what KI reads out of it, and what
// KI proposes. A finding is never called a proven fault, and one is called corrected only when somebody has read the source's new words.
const FAULT_TYPES = { instruks: ["Instruks", "Et rundskriv eller en veileder ber om noe annet enn det loven sier i dag."], logikk: ["Logikk", "To regler kan ikke følges samtidig, eller regelen sier det motsatte av det den bygger på."],
  tall: ["Tall", "Et beløp, en grense, en dato eller en alder passer ikke med en annen regel eller med seg selv."], henvisning: ["Henvisning", "Teksten viser til en paragraf, et ledd eller en lov som er borte, flyttet eller handler om noe annet."],
  ordlyd: ["Ordlyd", "Et ord mangler, står to ganger eller er skrevet feil."], navn: ["Navn på organ", "Regelen gir en oppgave til et organ som har skiftet navn eller ikke finnes lenger."] };
const FAULT_WEIGHTS = { 1: "Kan gi feil svar", 2: "Sender leseren feil", 3: "Bør ryddes" };
const FAULT_WEIGHT_MEANS = { 1: "Den som følger teksten, kan gjøre noe galt eller gå glipp av en rett eller en plikt.", 2: "Leseren finner ikke fram, eller blir i tvil om hva som gjelder.", 3: "Meningen er klar, men teksten er feil skrevet eller utdatert." };
const FAULT_BASES = { source_says: "Kilden sier det selv", text_shows: "Teksten viser det", models_agree: "KI mener det" };
const FAULT_BASIS_MEANS = { source_says: "Lovdata har skrevet det i en fotnote, eller den ansvarlige har selv sagt fra om feilen.", text_shows: "Du kan se det selv ved å lese de to tekstene ved siden av hverandre.", models_agree: "Det er en vurdering. To KI-modeller er enige, men den ansvarlige kan se det annerledes." };
const FAULT_STATES = { open: "Står der fortsatt", text_changed: "Teksten er endret", fixed: "Rettet", not_a_fault: "Ikke en feil likevel" };
const FAULT_ORDER = { viktigst: "Det viktigste først", lov: "Etter lov og forskrift" };
const FAULTS_AT_A_TIME = 25, FAULTS_FIRST = 6;
const faultAt = r => "mulige-feil/" + enc(r.id.replace("rule-fault-", "")), faultBody = name => "mulige-feil/hos/" + enc(name);
const faultPlace = r => r.source_kind === "other" ? r.title : r.place + " i " + r.title;
const FAULT_HOMES = { "Nasjonale sjekklister for byggesak": "https://sjekkliste-bygg.ft.dibk.no/" };   // a source with an address for each point also has one for the whole
// Every source the findings rest on, each with the way to it: Lovdata, and each circular, register or checklist by its short name.
function faultSources(rows) {
  const read = new Map(rows.some(r => r.source_kind !== "other" || r.against.length) ? [["Lovdata", sourcePage("lovdata")[2]]] : []), name = r => r.title.split(/: | \(/)[0];
  for (const r of rows) if (r.source_kind === "other" && !read.has(name(r))) read.set(name(r), rows.length === 1 ? r.url : FAULT_HOMES[name(r)] || r.url.split("#")[0]);
  return el("p", { class: "soft sources" }, read.size === 1 ? "Kilde: " : "Kilder: ", [...read].map(([words, href], i) => [i ? " · " : "", outside(href, words)]));
}
// The menu calls the page "Feil i lovverket", so the page itself says first that nothing on it is confirmed. The words go along when the list is copied.
const FAULTS_ARE_POSSIBLE = "Dette er mulige feil, ikke bekreftede feil.";
const faultsPossible = () => el("p", {}, el("strong", {}, FAULTS_ARE_POSSIBLE));
const faultCount = n => number(n) + (n === 1 ? " mulig feil" : " mulige feil");
// The quote with the words to change marked. The first of them is marked; a quote is cut so short that there is seldom a second.
function faultQuote(r) {
  const at = r.fix ? r.quote.indexOf(r.fix.from) : -1;
  return at < 0 ? ["«" + r.quote + "»"] : ["«", r.quote.slice(0, at), el("mark", {}, r.fix.from), r.quote.slice(at + r.fix.from.length), "»"];
}
const faultLinks = x => [x.section_id ? link("section/" + enc(x.section_id), "Vis i portalen") : x.document_id ? link("document/" + enc(x.document_id), "Vis i portalen") : null, x.document_id ? [" · ", outside(x.url, "Åpne hos Lovdata")] : outside(x.url, "Åpne kilden")];
const faultWrote = r => "Skrevet av " + r.generated_by.model + " " + r.generated_by.version + (r.checked_by ? " og kontrollert av " + r.checked_by.model + " " + r.checked_by.version : "") + ", " + day(r.written_on) + ".";
// What leaves the page by a copy button says who wrote it, as the page does where the words stand: on every piece, since one may be pasted without the rest.
const faultAmend = r => r.amendment_nb + " (Forslag fra KI, " + r.generated_by.model + " " + r.generated_by.version + ", " + day(r.written_on) + ". Ikke validert.)";
const faultAmends = (rows, name) => ["Forslag fra KI til endringstekster, " + name + ". Ikke validert, og ikke kontrollert av jurist.", "", ...rows.map((r, i) => (i + 1) + ". " + faultAmend(r))].join("\n");
function copyButton(words, text, about) {
  const said = el("span", { class: "soft", role: "status" }), button = el("button", { type: "button", "aria-label": about ? words + ": " + about : null }, words);
  button.addEventListener("click", async () => { const all = text(); said.replaceChildren(await toClipboard(all) ? " Kopiert." : " Nettleseren ville ikke kopiere. Merk teksten og kopier selv."); });
  return [button, said];
}
// What is known of the text today, in a sentence with the day it was read.
function faultStatus(r) {
  if (r.state === "fixed") return ["Rettet. Kilden sa dette " + day(r.closed.on) + ": «" + r.closed.now + "» ", outside(r.closed.source, "Se kilden"), "."];
  if (r.state === "not_a_fault") return ["Vi tok feil, eller teksten var ment slik. " + r.closed.why_nb + " (" + day(r.closed.on) + ") ", outside(r.closed.source, "Se kilden"), "."];
  if (r.state === "text_changed") return "Ordene står ikke lenger i teksten vi har fra " + day(r.held_on) + ". Vi har ikke lest den nye teksten ennå, så vi vet ikke om feilen er rettet.";
  return (r.source_kind === "other" ? "Sto i kilden da den sist ble lest, " : "Står i Lovdatas tekst fra ") + day(r.held_on) + ".";
}
// One finding in full: facts from the sources, then KI's analysis, then KI's proposal, each with its own mark.
function faultCard(r) {
  const say = (kind, ...words) => el("div", { class: "fault-part fault-" + kind }, el("p", {}, kind === "kilde" ? el("strong", { class: "tag" }, "Fra kildene") : kiTag(kind)), words);
  return el("div", { class: "fault-card" },
    say("kilde", el("p", {}, el("strong", {}, r.source_kind === "other" ? r.title + ", " + r.place : r.place + " i " + r.title), " ", faultLinks(r)), el("blockquote", {}, faultQuote(r)),
      r.against.length ? [el("p", {}, "Det passer ikke med:"), r.against.map(a => el("div", {}, el("p", {}, el("strong", {}, a.place ? a.place + " i " + a.title : a.title), " ", faultLinks(a)),
        a.quote ? el("blockquote", {}, "«" + a.quote + "»") : null, a.quote && !a.stands ? el("p", { class: "soft" }, "Disse ordene er endret siden feilen ble funnet.") : null))] : null),
    say("analyse", el("p", {}, r.wrong_nb), r.against_note_nb ? el("p", {}, r.against_note_nb) : null, el("p", {}, r.why_nb)),
    say("forslag", el("p", {}, r.fix_nb), r.amendment_nb ? [el("p", { class: "soft" }, "Forslag til endringstekst:"), el("blockquote", { class: "fault-amend" }, r.amendment_nb), el("p", { class: "not-in-note" }, copyButton("Kopier endringsteksten", () => faultAmend(r), faultPlace(r)))]
      : el("p", { class: "soft" }, "Her må den ansvarlige ta et valg først, så vi har ikke skrevet noen endringstekst.")),
    r.coming_nb ? el("p", { class: "note" }, r.coming_nb) : null,
    el("dl", { class: "facts" }, el("dt", {}, "Hvem kan rette det"), el("dd", {}, r.responsible.map((name, i) => [i ? ", " : "", link(faultBody(name), name)])),
      el("dt", {}, "Hvor sikkert er det"), el("dd", {}, FAULT_BASES[r.basis] + ". " + FAULT_BASIS_MEANS[r.basis]), el("dt", {}, "Status"), el("dd", {}, faultStatus(r))),
    r.section_id && r.state === "open" ? consequence.way(r.section_id) : null,
    el("p", { class: "soft" }, faultWrote(r) + " Ikke validert. ", link(faultAt(r), "Lenke til denne feilen"), " · ", el("a", { href: "#feedback" }, "Si fra hvis vi tar feil")));
}
// A line that opens. The card is made the first time it is opened, so that a long list is quick to draw.
function faultLine(r, open) {
  const inside = el("div"), node = el("details", { class: "fault", open: open ? "" : null },
    el("summary", {}, el("span", {}, el("strong", {}, faultPlace(r)), r.source_kind === "other" ? el("span", { class: "soft" }, ", " + r.place) : null, " ", el("span", { class: "tag" }, FAULT_TYPES[r.type][0]), r.weight === 1 ? el("span", { class: "tag strong" }, FAULT_WEIGHTS[1]) : null,
      r.state === "open" ? null : el("span", { class: "tag " + (r.state === "fixed" ? "ok" : "warn") }, FAULT_STATES[r.state]), el("span", { class: "fault-what" }, "Analyse fra KI: " + r.wrong_nb))), inside);
  const fill = () => { if (!inside.childNodes.length) inside.append(faultCard(r)); };
  if (open) fill(); else node.addEventListener("toggle", fill);
  return node;
}
const faultsText = (rows, name) => ["Feil i lovverket" + (name ? ", " + name : ""), FAULTS_ARE_POSSIBLE + " Funnet av KI. Ikke validert, og ikke kontrollert av jurist. Kilde: Forvaltningstvilling Norge.", "",
  ...rows.map((r, i) => [(i + 1) + ". " + (r.source_kind === "other" ? r.title + ", " + r.place : r.title + " " + r.place), "Det står: «" + r.quote + "»", "Analyse fra KI: " + r.wrong_nb, "Forslag fra KI: " + (r.amendment_nb || r.fix_nb), faultWrote(r) + " Ikke validert.", "Kilde: " + r.url, ""].join("\n"))].join("\n");
// The same rows for a spreadsheet. A cell that begins as a formula would is kept as words.
function faultsCsv(rows) {
  const cell = v => { const text = String(v === null || v === undefined ? "" : v).replace(/\s+/g, " "); return '"' + (/^[=+\-@]/.test(text) ? "'" : "") + text.replace(/"/g, '""') + '"'; };
  const heads = ["Ansvarlig", "Lov, forskrift eller kilde", "Sted", "Type", "Hvor viktig", "Hvor sikkert", "Status", "Det står", "Hva som er galt", "Hvorfor det betyr noe", "Passer ikke med", "Forslag", "Forslag til endringstekst", "Lenke", "Skrevet av"];
  const lines = rows.map(r => [r.responsible.join(", "), r.title, r.place, FAULT_TYPES[r.type][0], FAULT_WEIGHTS[r.weight], FAULT_BASES[r.basis], FAULT_STATES[r.state], r.quote, r.wrong_nb, r.why_nb,
    [...r.against.map(a => (a.title + " " + (a.place || "")).trim() + (a.quote ? ": «" + a.quote + "»" : "") + " " + a.url), r.against_note_nb].filter(Boolean).join("; "), r.fix_nb, r.amendment_nb, r.url, faultWrote(r) + " Ikke validert."]);
  return "\ufeff" + [heads, ...lines].map(l => l.map(cell).join(";")).join("\r\n");
}
function faultsDownload(rows, name) {
  const button = el("button", { type: "button" }, "Last ned listen som regneark (CSV)");
  button.addEventListener("click", () => { const a = el("a", { href: URL.createObjectURL(new Blob([faultsCsv(rows())], { type: "text/csv;charset=utf-8" })), download: name + ".csv" }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); });
  return button;
}
// The list with its choices. `own` leaves out the choice of who can put it right, on the page of one body.
function faultList(rows, own) {
  let shown = FAULTS_AT_A_TIME;
  const tally = (key, value) => rows.filter(r => Array.isArray(r[key]) ? r[key].includes(value) : String(r[key]) === String(value)).length;
  const choice = (id, words, all, options, key) => { const field = el("select", { id }, el("option", { value: "" }, all), options.filter(([value]) => tally(key, value)).map(([value, name]) => el("option", { value }, name + " (" + number(tally(key, value)) + ")"))); return { field, key, node: el("label", { for: id }, words, field) }; };
  const bodies = [...new Set(rows.flatMap(r => r.responsible))].sort((a, b) => a.localeCompare(b, "nb"));
  const choices = [choice("feil-type", "Type", "Alle typer", Object.entries(FAULT_TYPES).map(([k, v]) => [k, v[0]]), "type"), own ? null : choice("feil-hvem", "Hvem kan rette", "Alle", bodies.map(b => [b, b]), "responsible"),
    choice("feil-kilde", "Hvor det står", "Alle kilder", [["law", "Lover"], ["forskrift", "Forskrifter"], ["other", "Rundskriv, registre og sjekklister"]], "source_kind"), choice("feil-vekt", "Hvor viktig", "Alt", Object.entries(FAULT_WEIGHTS), "weight"),
    choice("feil-grunnlag", "Hvor sikkert", "Alt", Object.entries(FAULT_BASES), "basis"), choice("feil-status", "Status", "Alle", Object.entries(FAULT_STATES), "state")].filter(Boolean);
  const order = el("select", { id: "feil-rekkefolge" }, Object.entries(FAULT_ORDER).map(([value, words]) => el("option", { value }, words))), kommune = el("input", { type: "checkbox", id: "feil-kommune" });
  const words = el("input", { type: "search", id: "feil-ord", autocomplete: "off", placeholder: "f.eks. barnevern" }), count = el("p", { class: "soft count", role: "status" }), list = el("div", { class: "faults" }), further = el("p", { class: "pager not-in-note" });
  const hay = new Map(rows.map(r => [r, [r.title, r.place, r.quote, r.wrong_nb, r.fix_nb, r.responsible.join(" ")].join(" ").toLowerCase()]));
  const kept = () => { const needle = words.value.trim().toLowerCase(), found = rows.filter(r => choices.every(c => !c.field.value || (Array.isArray(r[c.key]) ? r[c.key].includes(c.field.value) : String(r[c.key]) === c.field.value)) && (!kommune.checked || r.mentions_kommune) && (!needle || hay.get(r).includes(needle)));
    return order.value === "lov" ? [...found].sort((a, b) => a.title.localeCompare(b.title, "nb") || a.place.localeCompare(b.place, "nb", { numeric: true })) : found; };
  const draw = () => { const found = kept();
    list.replaceChildren(...found.slice(0, shown).map(r => faultLine(r)));
    if (!found.length) list.append(el("p", {}, "Ingen feil passer med det du har valgt."));
    count.replaceChildren("Viser " + number(Math.min(shown, found.length)) + " av " + number(found.length) + (found.length < rows.length ? " (av " + number(rows.length) + " i alt)" : ""));
    further.replaceChildren(...(found.length > shown ? [el("button", { type: "button", onclick: () => { shown += FAULTS_AT_A_TIME; draw(); } }, "Vis flere")] : [])); };
  for (const field of [...choices.map(c => c.field), order, kommune]) field.addEventListener("change", () => { shown = FAULTS_AT_A_TIME; draw(); });
  words.addEventListener("input", () => { shown = FAULTS_AT_A_TIME; draw(); });
  draw();
  const node = el("div", { class: "datatable" }, el("div", { class: "tablebar fault-bar" }, el("label", { for: "feil-ord" }, "Søk i listen", words), choices.map(c => c.node), el("label", { for: "feil-rekkefolge" }, "Rekkefølge", order),
    el("label", { class: "check", for: "feil-kommune" }, kommune, " Bare de som gjelder kommuner")), count, el("p", { class: "not-in-note fault-tools" }, faultsDownload(kept, "mulige-feil-i-regelverket"), copyButton("Kopier listen som tekst", () => faultsText(kept(), own))), list, further);
  node.pick = (key, value) => { for (const c of choices) c.field.value = c.key === key ? value : ""; words.value = ""; kommune.checked = false; shown = FAULTS_AT_A_TIME; draw(); node.scrollIntoView(); };
  return node;
}
// The heads that go with a table of what the marks mean: each line opens to its meaning and a way into the list.
function faultKinds(rows, pick) {
  const lines = (key, names, means) => names.filter(([value]) => rows.some(r => String(r[key]) === String(value))).map(([value, name]) => { const n = rows.filter(r => String(r[key]) === String(value)).length;
    return openingLine("feil-" + key + "-" + value, name, null, [number(n)], () => el("div", {}, el("p", {}, means(value)), el("p", { class: "not-in-note" }, el("button", { type: "button", onclick: () => pick(key, String(value)) }, n === 1 ? "Vis den i listen" : "Vis de " + number(n) + " i listen")))); });
  return el("div", { class: "fault-kinds" }, el("div", {}, el("h3", {}, "Type"), openingTable(["Type", "Antall"], lines("type", Object.entries(FAULT_TYPES).map(([k, v]) => [k, v[0]]), k => FAULT_TYPES[k][1]))),
    el("div", {}, el("h3", {}, "Hvor viktig, etter KI sin vurdering"), openingTable(["Hvor viktig", "Antall"], lines("weight", Object.entries(FAULT_WEIGHTS), k => FAULT_WEIGHT_MEANS[k])),
      el("h3", {}, "Hvor sikkert"), openingTable(["Hvor sikkert", "Antall"], lines("basis", Object.entries(FAULT_BASES), k => FAULT_BASIS_MEANS[k]))));
}
function faultBodies(rows) {
  const names = [...new Set(rows.flatMap(r => r.responsible))].map(name => { const own = rows.filter(r => r.responsible.includes(name)); return { name, all: own.length, first: own.filter(r => r.weight === 1).length }; }).sort((a, b) => a.name.localeCompare(b.name, "nb"));
  return el("div", { class: "figures-wrap" }, el("table", { class: "figures" }, el("caption", {}, "Alfabetisk. Den som har mange regler, har ofte også flere feil, så tallet er ingen karakter. En forskrift med to departementer er talt hos begge."), el("thead", {}, el("tr", {}, ["Hvem", "Mulige feil", "Kan gi feil svar"].map(h => el("th", { scope: "col" }, h)))),
    el("tbody", {}, names.map(b => el("tr", {}, el("th", { scope: "row" }, link(faultBody(b.name), b.name)), el("td", {}, number(b.all)), el("td", {}, number(b.first)))))));
}
const faultMarks = () => el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast"), notReviewed());
const faultsWhoAmends = () => el("p", { class: "soft" }, "En lov må endres av Stortinget, og departementet lager forslaget. En forskrift kan departementet eller etaten rette selv. Et rundskriv retter den som har gitt det ut.");
const FAULT_CHECKED = "Et program slår opp ordene i Lovdatas tekst hver gang siden bygges. Er de borte, står det «Teksten er endret» til noen har lest den nye teksten. Først da kan det stå «Rettet».";
async function faultsView(first, ...rest) {
  const body = await everyRow("/rule-faults"), rows = body.data, open = rows.filter(r => r.state === "open");
  if (first === "hos") return faultsOf(rest.join("/"), body, rows);
  if (first) return faultAlone(first, body, rows);
  const top = open.filter(r => r.weight === 1), said = open.filter(r => r.basis === "source_says").length, seen = open.filter(r => r.basis === "text_shows").length, closed = rows.filter(r => r.state === "fixed").length, changed = rows.filter(r => r.state === "text_changed").length;
  const list = faultList(rows), others = el("div", {}, top.slice(FAULTS_FIRST).map(r => faultLine(r)));
  visit("Feil i lovverket");
  show(trailBar(), faultMarks(), el("p", { class: "overline" }, "Feiljakt i lover, forskrifter og rundskriv"), el("h1", { class: "small" }, "Feil i lovverket"), faultsPossible(), faultSources(rows),
    el("p", { class: "lead" }, "KI har funnet " + number(open.length) + " steder der teksten i norske regler ser ut til å være feil eller ikke passer med en annen regel. " + number(top.length) + " av dem kan gi feil svar til den som følger teksten. Hver feil har lenke til stedet og et forslag til retting."),
    el("ul", { class: "stats", "aria-label": "Tall for listen" }, figureTile("Kilden sier det selv", number(said), "fotnote hos Lovdata, eller den ansvarlige har sagt fra"), figureTile("Teksten viser det", number(seen), "du ser det ved å lese de to tekstene"),
      figureTile("KI mener det", number(open.length - said - seen), "to KI-modeller er enige"), figureTile("Rettet", number(closed), changed ? number(changed) + " til er endret og må leses på nytt" : "siden listen ble laget")),
    el("p", {}, "Ingen jurist og ingen av de ansvarlige har kontrollert listen. Det er de som avgjør om noe er feil, og hvordan det skal rettes."),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Begynn med disse"), el("p", {}, "Dette er de " + number(top.length) + " som KI mener kan føre til feil svar, feil sted å klage eller en regel som ikke lenger gjelder. De kilden selv sier fra om, står først."),
      el("div", { class: "faults" }, top.slice(0, FAULTS_FIRST).map(r => faultLine(r))), top.length > FAULTS_FIRST ? el("details", { class: "more" }, el("summary", {}, "Vis de " + number(top.length - FAULTS_FIRST) + " andre"), others) : null),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Hvem kan rette dem"), el("p", {}, "Hver har sin egen liste, med endringstekst som kan kopieres eller lastes ned."), faultBodies(open), faultsWhoAmends()),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Typer feil"), faultKinds(rows, (key, value) => list.pick(key, value))),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Hele listen"), list),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Slik holdes listen ved like"), el("ul", { class: "list" }, el("li", {}, FAULT_CHECKED), el("li", {}, "Rundskriv, registre og sjekklister leses på nytt for seg. Dagen de sist ble lest, står på hver feil."),
      el("li", {}, "Har du funnet en feil, eller tar vi feil? ", el("a", { href: "#feedback" }, "Si fra i skjemaet under"), " med lenke til kilden."),
      el("li", {}, "Et program har også funnet henvisninger som ingen har lest ennå. ", link("outdated-references", "Hjelp til med å kontrollere dem"), "."))), caveats(body));
  foot(body);
}
function faultsOf(name, body, rows) {
  const own = rows.filter(r => r.responsible.includes(name)), open = own.filter(r => r.state === "open"), top = open.filter(r => r.weight === 1).length, ready = open.filter(r => r.amendment_nb);
  visit(short("Mulige feil: " + name, 30));
  show(trailBar(), faultMarks(), el("p", { class: "overline" }, "Feil i lovverket"), el("h1", { class: "small" }, name), faultsPossible(), own.length ? faultSources(own) : null,
    !own.length ? el("p", {}, "Vi har ikke funnet noen feil her. Det betyr ikke at det ikke er noen.")
      : [el("p", { class: "lead" }, "KI har funnet " + faultCount(open.length) + " i regler og veiledning som " + name + " kan se på. " + (top ? number(top) + " av dem kan gi feil svar til den som følger teksten. " : "") + (ready.length ? "For " + number(ready.length) + " er endringsteksten skrevet ferdig." : "")),
        el("p", {}, "Listen er et forslag. Ingen jurist har kontrollert den. Alt kan åpnes i kilden, og dere avgjør hva som er riktig."), faultsWhoAmends(),
        ready.length ? el("p", { class: "not-in-note" }, copyButton("Kopier alle endringstekstene (" + number(ready.length) + ")", () => faultAmends(ready, name))) : null, faultList(own, name)],
    el("p", {}, link("mulige-feil", "Se hele listen")), caveats(body));
  foot(body);
}
function faultAlone(id, body, rows) {
  const r = rows.find(x => x.id === "rule-fault-" + id);
  visit(r ? short(faultPlace(r), 30) : "Mulig feil");
  show(trailBar(), faultMarks(), el("p", { class: "overline" }, "Feil i lovverket"), el("h1", { class: "small" }, r ? faultPlace(r) : "Vi fant ikke denne feilen"), r ? el("p", {}, el("strong", {}, "Dette er en mulig feil, ikke en bekreftet feil.")) : null, r ? faultSources([r]) : null,
    r ? [el("p", { class: "lead" }, "Analyse fra KI: " + r.wrong_nb), el("p", {}, el("span", { class: "tag" }, FAULT_TYPES[r.type][0]), el("span", { class: "tag" + (r.weight === 1 ? " strong" : "") }, FAULT_WEIGHTS[r.weight]), el("span", { class: "tag" }, FAULT_STATES[r.state])), faultCard(r)] : el("p", {}, "Den er ikke på listen. Adressen kan være skrevet feil."),
    el("p", {}, link("mulige-feil", "Se hele listen")), caveats(body));
  foot(body);
}
