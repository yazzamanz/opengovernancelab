// ---- possible outdated references (issue #559): what a program found, for anyone to check with proof --------------------
// A row is never called a fault, and the number of rows is never given as a number of faults. A provision is called
// repealed only where the row has the words that say so. Whoever checks a row sends a report through the form under the page.
const REASON = { document_repealed: "Loven eller forskriften lenken går til, er opphevet", section_repealed: "Paragrafen lenken går til, er opphevet", chapter_repealed: "Kapitlet lenken går til, er opphevet",
  document_not_in_packs: "Loven eller forskriften lenken går til, finnes ikke i dataene våre", section_not_found: "Paragrafen lenken går til, ble ikke funnet", ledd_not_found: "Leddet lenken går til, ble ikke funnet" };
const NOT_FOUND = { document_not_in_packs: "Det betyr ikke at den er opphevet. Det kan være en lokal forskrift, en endringslov eller noe som ble opphevet før 2001.",
  section_not_found: "Loven finnes, men programmet fant ingen paragraf med dette nummeret.", ledd_not_found: "Paragrafen finnes, men programmet talte færre ledd i den." };
const CHECKED = { outdated: "utdatert", right: "riktig som den står", unsure: "usikker" };
// "lov/1983-03-04-3" as a law is cited: "lov 4. mars 1983 nr. 3". A law from before the numbers has none.
function citedAct(path) {
  const m = /^(lov|forskrift)\/(\d{4})-(\d\d)-(\d\d)(?:-(\d+))?/.exec(path || "");
  return m ? m[1] + " " + Number(m[4]) + ". " + MONTH_NAMES[Number(m[3]) - 1] + " " + m[2] + (m[5] && m[5] !== "0" ? " nr. " + m[5] : "") : "ukjent";
}
// What stands after the law in Lovdata's address: "§15-12/ledd/2" is "§ 15-12 ledd 2", "kap16" is "kapittel 16".
const citedPlace = path => path.split("/").slice(2).join(" ").replace(/^§\s*/, "§ ").replace(/^kap(?=[\dIVX])/, "kapittel ");
function citedPlaces(r) {
  const places = [...new Set(r.cited_paths.map(citedPlace).filter(Boolean))];
  return places.slice(0, 4).join(", ") + (places.length > 4 ? " og " + number(places.length - 4) + " til" : "");
}
const citedName = r => (r.cited_document_title ? docName(r.cited_document_title, r.cited_document_short_title) : citedAct(r.cited_paths[0]));
const citingName = r => sectionHead(r.section_number, "art. ") + " i " + docName(r.document_title, r.document_short_title);
// The words around the link, with the link's own words marked. Long text is cut on both sides, and a cut is shown.
function citingWords(r, reach = 140) {
  const at = r.words.indexOf(r.citation);
  if (at < 0) return ["«" + r.words + "»"];
  const end = at + r.citation.length, before = r.words.slice(Math.max(0, at - reach), at), after = r.words.slice(end, end + reach);
  const whole = [at > reach ? before.replace(/^\S*\s/, "") : before, end + reach < r.words.length ? after.replace(/\s\S*$/, "") : after];   // no half word at a cut
  return ["«", at > reach ? "… " : "", whole[0], el("mark", {}, r.citation), whole[1], end + reach < r.words.length ? " …" : "", "»"];
}
function reasonCell(r) {
  const e = r.evidence;
  return [el("div", {}, REASON[r.kind] || r.kind),
    !e ? el("div", { class: "soft" }, NOT_FOUND[r.kind] || "")
      : e.from === "lovtidend" ? el("div", { class: "soft" }, announced(e.act_id.replace(/^law:/, "lov/").replace(/^forskrift:/, "forskrift/"), e.act_title), " i Norsk Lovtidend: «" + e.words + "»")
      : el("div", { class: "soft" }, (e.from === "heading" ? "Overskriften hos Lovdata: «" : "Lovdatas note under bestemmelsen: «") + e.words + "»"),
    r.lovdata_footnotes.map(f => el("div", { class: "soft" }, "Lovdata har en fotnote i samme paragraf: «" + f.replace(/^\d+\s+/, "") + "»"))];
}
// What a row's checks came to. Those that disagree are all shown, and none is counted as the answer.
const answerOf = r => { const answers = [...new Set(r.checks.map(c => c.answer))]; return !answers.length ? null : answers.length === 1 ? answers[0] : "disagree"; };
function checksOf(r) {
  return [answerOf(r) === "disagree" ? el("div", {}, el("strong", {}, "Kontrollene er uenige")) : null,
    r.checks.map(c => el("div", {}, "Kontrollert " + day(c.checked_on) + ": " + (CHECKED[c.answer] || c.answer) + ". ", outside(c.source, "Kilden"), " sier: «" + c.source_says + "». ",
      outside(c.report, "Se meldingen")))];
}
function reportButton(r) {
  const button = el("button", { type: "button", "aria-label": "Si hva som er riktig om " + citingName(r) }, "Si hva som er riktig");
  button.addEventListener("click", () => reportReference(r));
  return button;
}
function outdatedTable(rows, extra, keep) {
  return dataTable("Paragrafer der Lovdatas lenke går til en bestemmelse programmet ikke finner i gjeldende regler. Dette er mulige feil, ikke påviste. Velg en overskrift for å sortere.", [
    { head: "Her står henvisningen", value: r => docName(r.document_title, r.document_short_title) + " " + sectionLabel(r.section_number, r.section_title),
      cell: r => link("section/" + enc(r.section_id), docName(r.document_title, r.document_short_title) + " " + sectionLabel(r.section_number, r.section_title)) },
    { head: "Lovdatas lenke går til", value: r => citedName(r) + " " + citedPlaces(r),
      cell: r => [r.cited_section_id ? link("section/" + enc(r.cited_section_id), citedName(r) + " " + citedPlaces(r)) : r.cited_document_title ? [link("document/" + enc(r.cited_document_id), citedName(r)), " " + citedPlaces(r)] : citedName(r) + " " + citedPlaces(r)] },
    { head: "Ordene i teksten", value: r => r.words, cell: r => citingWords(r) },
    { head: "Derfor står den på listen", value: r => REASON[r.kind] || r.kind, cell: reasonCell },
    { head: "Status", value: r => answerOf(r) ? "Kontrollert" : "Ikke validert", cell: r => [notReviewed(), checksOf(r), el("p", { class: "not-in-note" }, reportButton(r))] },
  ], rows, { id: "henvisning", label: "Avgrens på lov, forskrift eller ord", hint: "f.eks. barnevern", extra, keep, empty: "Ingen henvisninger passer med det du har valgt." });
}
// How far the check has come. A share of right rows is given only when every row of the random sample is read (issue #559).
function outdatedProgress(rows) {
  const sample = rows.filter(r => r.in_sample), read = sample.filter(answerOf), said = answer => sample.filter(r => answerOf(r) === answer).length;
  return el("section", { class: "group" }, el("h2", { class: "small" }, "Så langt er vi kommet"),
    el("p", {}, el("strong", {}, number(rows.filter(answerOf).length) + " av " + number(rows.length) + " er kontrollert mot en kilde. "), "Hvor mange av resten som er feil, vet vi ikke."),
    !sample.length ? null : read.length < sample.length
      ? el("p", {}, "Vi har trukket " + number(sample.length) + " tilfeldige henvisninger, og " + number(read.length) + " av dem er lest. Når alle er lest, kan vi si hvor ofte listen har rett. Kryss av for utvalget under hvis du vil hjelpe til med det.")
      : el("p", {}, "Alle de " + number(sample.length) + " tilfeldig trukne henvisningene er lest: " + number(said("outdated")) + " er utdaterte, " + number(said("right")) + " er riktige som de står, og for " + number(said("unsure") + said("disagree")) + " er det usikkert eller uenighet."));
}
async function outdatedView(one) {
  const body = await everyRow("/outdated-references"), rows = body.data, only = one ? rows.filter(r => r.id === one) : null;
  const kind = el("select", { id: "henvisning-slag" }, [["", "Lover og forskrifter"], ["law", "Bare lover"], ["forskrift", "Bare forskrifter"]].map(([value, words]) => el("option", { value }, words)));
  const reason = el("select", { id: "henvisning-grunn" }, el("option", { value: "" }, "Alle grunner"), Object.entries(REASON).filter(([key]) => rows.some(r => r.kind === key)).map(([value, words]) => el("option", { value }, words)));
  const kommune = el("input", { type: "checkbox", id: "henvisning-kommune" }), sample = el("input", { type: "checkbox", id: "henvisning-utvalg" });
  const table = only ? outdatedTable(only) : outdatedTable(rows, [el("label", { for: "henvisning-slag" }, "Hvor henvisningen står", kind), el("label", { for: "henvisning-grunn" }, "Derfor står den på listen", reason),
    el("label", { class: "check", for: "henvisning-kommune" }, kommune, " Bare paragrafer som nevner kommune eller fylkeskommune"), el("label", { class: "check", for: "henvisning-utvalg" }, sample, " Bare det tilfeldige utvalget (valgt etter en sjekksum, ikke etter innhold)")],
    r => (!kind.value || r.document_kind === kind.value) && (!reason.value || r.kind === reason.value) && (!kommune.checked || r.mentions_kommune) && (!sample.checked || r.in_sample));
  for (const field of [kind, reason, kommune, sample]) field.addEventListener("change", () => table.redraw());
  const laws = rows.filter(r => r.document_kind === "law").length;
  visit("Mulige utdaterte henvisninger");
  show(trailBar(), el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast"), notReviewed()),
    el("p", { class: "overline" }, "Feiljakt i lover og forskrifter"), el("h1", { class: "small" }, "Mulige utdaterte henvisninger"),
    el("p", { class: "lead" }, "Et program har funnet " + number(rows.length) + " henvisninger til bestemmelser det ikke finner i gjeldende regler: " + number(laws) + " i lover og " + number(rows.length - laws) + " i sentrale forskrifter. Noen er utdaterte, andre er riktige som de står. Du kan hjelpe med å finne ut av det."),
    el("section", { class: "group not-in-note" }, el("h2", { class: "small" }, "Slik kontrollerer du en henvisning"),
      el("ol", { class: "list" }, el("li", {}, "Velg en henvisning du vil se på, og åpne paragrafen den står i."),
        el("li", {}, "Finn en kilde som viser om den er utdatert eller riktig, for eksempel loven hos Lovdata."),
        el("li", {}, "Velg «Si hva som er riktig», og legg ved lenken og det kilden sier.")),
      el("p", {}, "Du trenger ingen konto. Meldingen blir offentlig, så ikke skriv navn. Den endrer ingenting av seg selv: vi åpner kilden og ser om den sier det samme før svaret vises her.")),
    only ? el("p", { class: "cite" }, only.length ? "Viser én henvisning. " : "Denne henvisningen er ikke på listen lenger. Teksten kan være rettet. ", link("outdated-references", "Vis hele listen"), ".") : outdatedProgress(rows),
    only && !only.length ? null : table, caveats(body));
  foot(body);
}
