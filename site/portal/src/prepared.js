// ---- what a kommune should see coming, from other publishers than SSB (issue #636): today its preparedness, as it answered DSB -----
// Each measure carries its figure and the sentences of law, or of the publisher's advice, that bear on it. A sentence is shown beside an
// answer only when the build ties it to that answer. Nothing here says that a kommune breaks the law, and no kommune is ranked.
const givenOf = m => m.figures[m.figures.length - 1];
const speaksTo = m => givenOf(m).text === null ? null : m.ties.find(t => t.answers.includes(givenOf(m).text)) || null;
const sentenceOf = t => t.kind === "law"
  ? [link("section/" + enc(t.section_id), sectionHead(t.section_number) + " i " + docName(t.document_title, t.document_short_title)), " sier: «" + t.quote + "»"]
  : [outside(t.url, t.url.includes("nve.no/") ? "NVE" : t.url.includes("nkom.no/") ? "Nkom" : "DSB"), " skriver: «" + t.quote + "»"];
// How many kommuner gave the same answer, of those that answered. A count, not a place in a row.
function sameAnswer(m) {
  const given = givenOf(m).text, all = Object.values(m.answers).reduce((n, v) => n + v, 0);
  return given === null ? null : number(m.answers[given]) + " av " + number(all) + " kommuner svarte det samme.";
}
function preparednessOf(outlook, name) {
  const asked = (outlook || []).filter(m => m.topic === "preparedness");
  if (!asked.length) return null;
  const answered = asked.filter(m => givenOf(m).text !== null), look = asked.filter(speaksTo).sort((a, b) => (speaksTo(a).kind === "advice") - (speaksTo(b).kind === "advice"));   // what the law asks for first
  const byLaw = look.filter(m => speaksTo(m).kind === "law").length, byAdvice = look.length - byLaw, [first] = asked, year = givenOf(first).period, survey = outside(first.page, "Kommuneundersøkelsen " + year + " fra DSB");
  const counted = look.length === 1 ? (byLaw ? "Det gjelder noe loven ber om" : "Det gjelder et råd fra DSB") : !byLaw || !byAdvice ? (look.length === 2 ? "Begge" : "Alle") + (byLaw ? " gjelder noe loven ber om" : " gjelder råd fra DSB")
    : (byLaw === 1 ? "Ett svar" : number(byLaw) + " svar") + " gjelder noe loven ber om, og " + (byAdvice === 1 ? "ett" : number(byAdvice)) + " gjelder råd fra DSB";
  const lead = !answered.length ? [el("strong", {}, name + " svarte ikke på DSBs undersøkelse om beredskap i " + year + "."), " Derfor kan ikke siden si hvor dere står. Bruk spørsmålene under som en sjekkliste."]
    : look.length ? [el("strong", {}, look.length === 1 ? "Ett svar bør dere se nærmere på." : number(look.length) + " svar bør dere se nærmere på."), " " + counted[0].toUpperCase() + counted.slice(1) + ". Finn ut om noe er endret siden tidlig i " + year + ", og hvem som følger det opp."]
    : [el("strong", {}, "Ingen av svarene fra " + name + " peker på noe loven eller DSB ber om, og som mangler."), " Det sier ikke hvor godt dere ville klart en krise."];
  const unsure = answered.filter(m => /ikke sikker/i.test(givenOf(m).text)).length, open = asked.length - answered.length;   // said, so that a gap is never read as "in order"
  const gaps = answered.length && (unsure || open) ? " " + [unsure ? "På " + number(unsure) + " spørsmål var kommunen ikke sikker" : null, open ? (unsure ? "og " : "") + number(open) + " spørsmål er ikke besvart" : null].filter(Boolean).join(", ") + "." : null;
  const item = m => el("li", {}, el("h3", {}, m.label), el("p", {}, "Kommunen svarte: ", el("strong", {}, givenOf(m).text), ". ", el("span", { class: "soft" }, sameAnswer(m))), el("p", {}, sentenceOf(speaksTo(m))));
  const row = m => el("tr", {}, el("th", { scope: "row" }, m.label, el("div", { class: "soft" }, "Spørsmålet: «" + m.asked + "»"), m.note ? el("div", { class: "soft" }, m.note) : null),
    el("td", { "data-head": "Svaret" }, givenOf(m).text !== null ? el("strong", {}, givenOf(m).text) : givenOf(m).mark), el("td", { "data-head": "I landet" }, sameAnswer(m) || "–"));
  return el("section", { class: "o-sec", id: "k-beredskap", tabindex: "-1" }, el("h2", {}, "Er dere klare når noe skjer?"), el("p", { class: "lead" }, lead, gaps),
    look.length ? [el("p", { class: "soft" }, "KI har koblet svarene til paragrafene og rådene. ", notReviewed()), el("ul", { class: "ready" }, look.map(item))] : null,
    el("p", { class: "soft" }, "Svarene er fra ", survey, ". De er kommunens egne, ikke funn fra tilsyn. Et svar her er ikke bevis på at loven er brutt."),
    el("details", { class: "servicegroup" }, el("summary", {}, "Alle spørsmålene og svarene (" + number(asked.length) + ")"),
      el("div", { class: "datatable" }, el("table", { class: "rows plain" }, el("thead", {}, el("tr", {}, ["Hva DSB spurte om", "Svaret", "I landet"].map(h => el("th", { scope: "col" }, h)))), el("tbody", {}, asked.map(row))))));
}
