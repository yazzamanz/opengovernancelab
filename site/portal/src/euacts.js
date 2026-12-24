// ---- EU acts (issue #577) ---------------------------------------------------------------------------------------------
// What an EU act is called wherever a page names one, the page of one act (#eu-act/32016r0679, and #eu-act/32016r0679/a5 for
// one article), and the list of the acts a Norwegian law or regulation says it carries out (#eu-acts). The text is the EU's
// own, in English, as the act was first adopted. That a document carries an act out is the document's own word. That we
// found no decision of the EEA Joint Committee is said as that, and never as "not a part of the EEA Agreement".
const euCelex = act => String(act).toUpperCase();
const euGone = a => a.in_force_in_eu === false || a.in_force_in_eu === 0;   // null: not known, and then nothing is said
const euShort = a => a.designation_no || a.short_name || euCelex(a.act);   // for a picture, a heading and the trail
const euName = a => a.designation_no && a.short_name ? a.designation_no + " (" + a.short_name + ")" : euShort(a);   // for running text
const euEnglish = (words, tag = "span", cls = null) => words ? el(tag, { lang: "en", class: cls }, words) : null;
// "vedtatt": a decision can wait for notifications before it applies, and the row does not say whether it does. The act's own page does.
const euTags = a => [a.eea_status === "taken_in" ? el("span", { class: "tag" }, "EØS: vedtatt") : a.eea_status === "no_decision_found" ? el("span", { class: "tag" }, "EØS: ikke funnet") : null,
  euGone(a) ? el("span", { class: "tag warn" }, "Ikke lenger i kraft i EU") : null];
// Lovdata's links can point to a part of an act: "a5", "a9/nummer/1/ledd/2", "kapIV", "vedleggII".
function euPart(part) {
  const m = /^(a|kap|vedlegg)([0-9]+[a-z]*|[ivxlcdm]+)(?:\/|$)/i.exec(part || "");
  if (!m) return null;
  const kind = m[1].toLowerCase(), n = kind === "a" ? m[2].toLowerCase() : m[2].toUpperCase();
  return { kind, n, id: { a: "artikkel-", kap: "eu-kapittel-", vedlegg: "eu-vedlegg-" }[kind] + n, words: { a: "artikkel ", kap: "kapittel ", vedlegg: "vedlegg " }[kind] + n };
}
// One act in a list: its name first and the number in EUR-Lex small. Without a record the number is all there is.
function euLine(a, ...after) {
  const parts = (a.parts || []).map(p => [p, euPart(p)]).filter(([, p]) => p), to = "eu-act/" + enc(a.act);
  return [link(to, euShort(a)), a.designation_no ? [" ", euEnglish(a.short_name)] : null, a.designation_no || a.short_name ? [" ", el("span", { class: "celex" }, euCelex(a.act))] : null, " ", euTags(a), after,
    parts.length ? el("div", { class: "soft" }, "Lenken går til ", parts.map(([p, at], i) => [i ? ", " : "", link(to + "/" + enc(p), at.words)]), ".") : null,
    a.subject ? euEnglish(a.subject, "div", "soft") : null];
}
// The acts by name in one sentence, at most five; with the word for one that has left the EU's own law.
const euNamed = acts => { const names = acts.slice(0, 5).map(a => euName(a) + (euGone(a) ? " (ikke lenger i kraft i EU)" : "")), rest = acts.length - names.length;
  return names.length ? names.join("; ") + (rest ? "; og " + number(rest) + " til" : "") + "." : ""; };
const euNode = a => ({ label: euShort(a), sub: a.carries_out ? "sier selv: gjennomfører" : "nevnt", hash: "eu-act/" + enc(a.act), act: a });
const longDay = text => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(text || ""); return m ? Number(m[3]) + ". " + MONTH_NAMES[Number(m[2]) - 1] + " " + m[1] : day(text); };
// The caveats of two answers in one box. The short forms go along only when both have one for each caveat.
function euCaveats(...bodies) {
  const of = bodies.filter(Boolean), joined = key => of.every(b => Array.isArray(b[key]) && b[key].length === (b.caveats_nb || []).length) ? of.flatMap(b => b[key]) : null;
  return caveats({ caveats: of.flatMap(b => b.caveats || []), caveats_nb: joined("caveats_nb"), caveats_nb_short: joined("caveats_nb_short") });
}
// What one decision of the EEA Joint Committee says of the act. A date is the Publications Office's own.
// An annex to the Agreement as it was signed is no decision of the Committee, and is never called one.
const euAnnex = d => { const m = /\b(?:annex|vedlegg)\s+([IVXLC]+)\b/i.exec(d.title || ""); return m ? "vedlegg " + m[1].toUpperCase() : "et vedlegg"; };
const euDecided = d => d.original_agreement ? "EØS-avtalen slik den ble undertegnet i 1992, " + euAnnex(d) : "EØS-komiteens beslutning" + (d.number ? " nr. " + d.number : "");
function euDecision(d) {
  if (d.original_agreement) return ["Sto i EØS-avtalen fra starten, i ", outside(d.url, euAnnex(d) + " slik avtalen ble undertegnet i 1992"), d.point ? ", punkt " + d.point : "", "."];
  const name = euDecided(d) + " av " + longDay(d.decided), waits = d.conditional && !d.in_force_from;
  return [waits ? "Vedtatt tatt inn i EØS-avtalen ved " : "Tatt inn i EØS-avtalen ved ", outside(d.url, name), d.taken_in_as === "act" && d.point ? ", som punkt " + d.point : "", ". ",
    d.taken_in_as === "amendment" ? "Den er tatt inn som endring av en annen rettsakt. " : "",
    d.in_force_from ? "EUs egne data oppgir at beslutningen gjelder fra " + longDay(d.in_force_from) + ". " : d.conditional ? "" : "Vi har ingen dato for når beslutningen begynte å gjelde. ",
    d.conditional ? "Beslutningen sier at den gjelder først når partene har gitt meldingene som artikkel 103 i EØS-avtalen krever. " + (waits ? "Vi har ingen dato for det, og vet ikke om det har skjedd." : "Vi har ikke kontrollert at de er gitt.") : ""];
}
const EU_NO_DECISION = "Vi har ikke funnet rettsakten i EØS-avtalen eller i noen beslutning fra EØS-komiteen. Det betyr ikke at den står utenfor EØS-avtalen. Vi har ikke lest alle vedleggene til avtalen, og vi kan mangle beslutninger.";
// The build gives a row without words only when it has held them back.
const EU_WITHHELD = "Teksten vises ikke, fordi den kan navngi privatpersoner.";
// The words of an article or a recital, one paragraph for each line of the source; a lettered point is set in.
const euWords = text => String(text || "").split("\n").filter(line => line.trim()).map(line => el("p", { class: /^\(?[a-z0-9]{1,5}\)\s/i.test(line) ? "eu-in" : null }, line));
function euArticles(act, articles) {
  const count = el("p", { class: "soft count", role: "status" }), holder = el("div", { class: "eu-articles", lang: "en" }), taken = new Set();
  let chapter = null;
  const items = [];
  for (const a of articles) {
    if (a.heading && a.heading !== chapter) {
      const m = /\bCHAPTER\s+([IVXLCDM]+|\d+)\b/i.exec(a.heading), id = m ? "eu-kapittel-" + m[1].toUpperCase() : null;
      const head = el("h3", { id: id && !taken.has(id) ? id : null, tabindex: id ? "-1" : null }, a.heading.split(" > ").join(" · "));
      if (id) taken.add(id);
      items.push({ head, of: [] }); holder.append(head);
    }
    chapter = a.heading || null;
    const id = "artikkel-" + String(a.number || "").toLowerCase().replace(/[^a-z0-9]+/g, "-"), own = a.number && !taken.has(id), found = el("div", { class: "soft eu-hit", hidden: "" });
    taken.add(id);
    const node = el("details", { class: "lawtext", id: own ? id : null }, el("summary", {}, el("strong", {}, a.number ? "Article " + a.number : "Article"), a.title ? " " + a.title : "", found),
      el("div", { class: "inside" }, a.text ? euWords(a.text) : el("p", { class: "soft", lang: "nb" }, EU_WITHHELD),
        own ? el("p", { class: "soft not-in-note", lang: "nb" }, link("eu-act/" + enc(act) + "/a" + a.number, "Lenke til denne artikkelen")) : null));
    items.push({ node, found, name: ("article " + (a.number || "") + " " + (a.title || "")).toLowerCase(), text: a.text || "" }); holder.append(node);
  }
  const field = el("input", { type: "search", id: "eu-finn", autocomplete: "off", "aria-describedby": "eu-finn-hjelp" });
  const draw = () => {
    const needle = field.value.trim().toLowerCase(), of = items.filter(i => i.node);
    let head = null, seen = 0;
    for (const i of items) {
      if (i.head) { head = i.head; head.hidden = Boolean(needle); continue; }
      const at = needle ? i.text.toLowerCase().indexOf(needle) : -1, named = !needle || i.name.includes(needle), shown = named || at >= 0;
      i.node.hidden = !shown; if (!shown) continue;
      seen++; if (head) head.hidden = false;
      i.found.hidden = named;   // only in the words of the article: show where
      if (!named) { const from = Math.max(0, at - 50), end = at + needle.length;
        i.found.replaceChildren(from ? "… " : "", i.text.slice(from, at).replace(/\s+/g, " "), el("mark", {}, i.text.slice(at, end)), i.text.slice(end, end + 70).replace(/\s+/g, " "), " …"); }
    }
    count.replaceChildren(needle ? number(seen) + " av " + number(of.length) + " artikler har ordet" : number(of.length) + (of.length === 1 ? " artikkel" : " artikler"));
  };
  field.addEventListener("input", draw); draw();
  return [el("div", { class: "tablebar not-in-note" }, el("label", { for: "eu-finn" }, "Finn i artiklene", field), el("p", { class: "soft", id: "eu-finn-hjelp" }, "Teksten er på engelsk, så søk med engelske ord."), count), holder];
}

async function euAct(act, part) {
  const path = "/eu-acts/" + enc(act), [body, about] = await Promise.all([all(path), api(path + "/about").catch(notThere)]);
  const r = about ? { ...about.data, act } : null, wanted = euPart(part);
  const words = r && r.text_read ? await all(path + "/text", {}, 5000).catch(notThere) : null, texts = words ? words.data : [];
  const articles = texts.filter(t => t.part === "article"), recitals = texts.filter(t => t.part === "recital"), annexes = r && Array.isArray(r.annexes) ? r.annexes : [], decisions = (r && r.decisions) || [];
  const other = body.page.other_form, byWeight = (x, y) => (y.kind === "law") - (x.kind === "law") || y.mentions - x.mentions, carried = body.data.filter(d => d.carries_out).sort(byWeight), named = body.data.filter(d => !d.carries_out).sort(byWeight), many = (n, one, more) => number(n) + " " + (n === 1 ? one : more);
  const celex = r && r.eur_lex_url ? r.eur_lex_url : /^3\d{4}[a-z]{1,2}\d{4}\*?$/i.test(act) ? "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:" + euCelex(act).replace(/\*$/, "") : null;   // the number as the EU's own register writes it
  const name = r ? euShort(r) : "EU-rettsakt " + euCelex(act);
  visit(r ? "EU: " + short(euShort(r), 30) : "EU " + euCelex(act));
  const docItem = d => el("li", {}, el("span", { class: "tag" }, KIND[d.kind] || d.kind), link("document/" + enc(d.document_id), d.title), " ", el("span", { class: "soft" }, d.mentions + (d.mentions === 1 ? " lenke" : " lenker")));
  const SHOWN = 8, folded = rows => rows.length <= SHOWN + 2 ? el("ul", { class: "list" }, rows.map(docItem))
    : [el("ul", { class: "list" }, rows.slice(0, SHOWN).map(docItem)), el("details", { class: "more" }, el("summary", {}, "Vis de " + number(rows.length - SHOWN) + " andre"), el("ul", { class: "list" }, rows.slice(SHOWN).map(docItem)))];
  const jump = (id, label) => { const b = el("button", { type: "button", class: "jump" }, label); b.addEventListener("click", () => { const to = document.getElementById(id); if (to) { to.scrollIntoView(); to.focus({ preventScroll: true }); } }); return b; };
  const node = d => ({ label: short(docName(d.title, d.short_title), 24), sub: number(d.mentions) + (d.mentions === 1 ? " lenke" : " lenker"), hash: "document/" + enc(d.document_id), n: d.mentions });
  const most = rows => rows.map(node).sort((x, y) => y.n - x.n), readOn = r && r.fetched_on ? ", lest " + day(r.fetched_on) : "";
  const stamp = r && /-(\d{4})(\d{2})(\d{2})$/.exec(r.consolidated_url || ""), consolidated = r && r.consolidated_url   // made anew for each place: one node can stand in one place only
    ? () => outside(r.consolidated_url, "den nyeste samlede versjonen hos EUR-Lex" + (stamp ? ", med endringer til og med " + day(stamp.slice(1).join("-")) : "")) : null;
  const inEu = !r || r.in_force_in_eu === null || r.in_force_in_eu === undefined ? "Vi vet ikke om rettsakten fortsatt er i kraft i EU." : euGone(r)
    ? ["Ikke lenger i kraft", r.end_of_validity ? " (gjaldt til " + longDay(r.end_of_validity) + ")" : "", ", ifølge EUR-Lex" + readOn + ". Norske regler kan fortsatt bygge på den."]
    : ["I kraft", r.end_of_validity && !r.end_of_validity.startsWith("9999") ? " til " + longDay(r.end_of_validity) : "", ", ifølge EUR-Lex" + readOn + "."];
  const FIRST = 3, box = r ? el("dl", { class: "facts" },
    el("dt", {}, "Gjennomført i norsk rett"), el("dd", {}, carried.length ? [el("ul", {}, carried.slice(0, FIRST).map(d => el("li", {}, link("document/" + enc(d.document_id), docName(d.title, d.short_title))))),
      carried.length > FIRST ? jump("liste-gjennomforer", "og " + number(carried.length - FIRST) + " til") : null] : "Ingen lov eller forskrift i dataene våre sier selv at den gjennomfører rettsakten. Den kan likevel være gjennomført."),
    el("dt", {}, "EØS-avtalen"), el("dd", {}, decisions.length ? [el("ul", {}, decisions.slice(0, FIRST).map(d => el("li", {}, euDecision(d)))),
      decisions.length > FIRST ? el("details", { class: "more" }, el("summary", {}, "Vis de " + number(decisions.length - FIRST) + " andre beslutningene"), el("ul", {}, decisions.slice(FIRST).map(d => el("li", {}, euDecision(d))))) : null] : r.eea_status ? EU_NO_DECISION : "Dette bygget har ikke med EØS-komiteens beslutninger. Vi kan ikke si om rettsakten er tatt inn."),
    el("dt", {}, "Status i EU"), el("dd", {}, inEu),
    el("dt", {}, "Lenker fra norske regler"), el("dd", {}, many(body.data.length, "lov eller forskrift", "lover og forskrifter") + " lenker til rettsakten. " + (!carried.length ? "Ingen" : carried.length === body.data.length ? body.data.length === 1 ? "Den" : "Alle" : number(carried.length)) + (carried.length && carried.length < body.data.length ? " av dem" : "") + (carried.length === 1 && body.data.length === 1 ? " sier selv at den gjennomfører rettsakten." : " sier selv at de gjennomfører den."))) : null;
  const theText = !r ? null : articles.length || recitals.length ? [
    el("h2", { class: "small eu-part", id: "eu-tekst", tabindex: "-1" }, "Artiklene i rettsakten"),
    el("p", { class: "soft" }, "EUs egen tekst på engelsk", r.adopted ? ", slik den ble vedtatt " + longDay(r.adopted) : "", ". Trykk på en artikkel for å lese den."),
    r.parts_not_read ? el("p", {}, "Vi klarte ikke å plassere " + many(r.parts_not_read, "avsnitt", "avsnitt") + " av teksten, og de mangler her. ", outside(celex, "Les hele hos EUR-Lex"), ".") : null,
    wanted && wanted.kind === "a" && !articles.some(a => String(a.number).toLowerCase() === wanted.n) ? el("p", { class: "error", role: "status" }, "Vi fant ikke " + wanted.words + " i teksten under.") : null,
    articles.length ? euArticles(act, articles) : el("p", { class: "soft" }, "Teksten har ingen artikler."),
    recitals.length ? el("details", { class: "lawtext", id: "eu-fortale" }, el("summary", {}, "Fortalen: " + many(recitals.length, "punkt", "punkter") + " om hvorfor reglene ble laget"),
      el("div", { class: "inside", lang: "en" }, recitals.map(t => el("p", {}, t.number ? "(" + t.number + ") " : "", t.text ? String(t.text).replace(/^\(\d+\)\s*/, "") : el("span", { class: "soft", lang: "nb" }, EU_WITHHELD))))) : null]
    : [el("h2", { class: "small eu-part", id: "eu-tekst", tabindex: "-1" }, "Teksten i rettsakten"), el("p", {}, "Vi har ikke teksten her. ", celex ? [outside(celex, "Les den hos EUR-Lex"), "."] : null)];
  show(trailBar(), r ? el("p", {}, el("span", { class: "tag strong" }, "EU-rettsakt"), euGone(r) ? el("span", { class: "tag warn" }, "Ikke lenger i kraft i EU") : null) : null,
    el("h1", { class: "small" }, name, r && r.designation_no && r.short_name ? [" ", euEnglish("(" + r.short_name + ")")] : null),
    r ? [euEnglish(r.subject || r.title, "p", "lead"), el("p", { class: "soft" }, "Tittelen er EUs egen, på engelsk. Nummer i EUR-Lex (CELEX): ", el("span", { class: "celex" }, euCelex(act)), ".")] : el("p", { class: "soft" }, "Nummeret er hentet fra lenken i kilden, slik det står der. Vi har ikke navnet på rettsakten."),
    celex ? el("p", { class: "soft source" }, outside(celex, "Les rettsakten hos EUR-Lex"), " (EUs egen side, på engelsk).") : null,
    box,
    r ? [el("h2", { class: "small eu-part" }, "Dette bør du vite"), el("ul", {},
      euGone(r) ? el("li", {}, "Rettsakten gjelder ikke lenger i EU. Sjekk om en nyere rettsakt har tatt over før du bygger på den.") : null,
      el("li", {}, "I Norge gjelder rettsakten bare gjennom den norske loven eller forskriften som tar den inn. Les den norske regelen først, og bruk den engelske teksten til å forstå den."),
      el("li", {}, "Senere endringer er ikke med i teksten vi viser. ", consolidated ? ["Endringene står i ", consolidated(), "."] : "Vi har ikke funnet noen samlet versjon med endringer hos EUR-Lex."),
      el("li", {}, "Bare utgaven i EU-tidende (Official Journal) er den offisielle teksten."))] : null,
    carried.length ? [el("h2", { class: "small eu-part", id: "liste-gjennomforer", tabindex: "-1" }, "Norske regler som gjennomfører rettsakten (" + number(carried.length) + ")"), el("p", { class: "soft" }, "Dokumentet sier det selv, i EØS-henvisningen øverst eller med ordene «gjelder som forskrift» eller «gjelder som lov»."), folded(carried)] : null,
    named.length ? [el("h2", { class: "small eu-part", id: "liste-nevner", tabindex: "-1" }, "Norske regler som nevner den (" + number(named.length) + ")"), folded(named)] : null,
    body.cut ? el("p", { class: "soft" }, "Listene er kuttet ved 1000 dokumenter.") : null,
    other ? el("p", {}, "Samme nummer er også skrevet ", link("eu-act/" + enc(other.act), euCelex(other.act)), " i lenker, i " + other.documents +
      (other.documents === 1 ? " dokument" : " dokumenter") + " som ikke står i listene over. De to skrivemåtene er ikke slått sammen, fordi det ikke er kjent hva stjernen betyr.") : null,
    theText,
    annexes.length ? [el("h2", { class: "small eu-part", id: "eu-vedlegg", tabindex: "-1" }, "Vedlegg (" + number(annexes.length) + ")"), el("p", {}, "Vi viser bare overskriftene. ", celex ? [outside(celex, "Les vedleggene hos EUR-Lex"), "."] : null),
      el("ul", { class: "list", lang: "en" }, annexes.map(a => { const m = /^ANNEX\s+([IVXLCDM]+|\d+)\b/i.exec(a); return el("li", { id: m ? "eu-vedlegg-" + m[1].toUpperCase() : null, tabindex: m ? "-1" : null }, a); }))] : null,
    el("details", { class: "lawtext not-in-note" }, el("summary", {}, "Se sammenhengene som figur"), el("div", { class: "text" }, el("p", { class: "soft" }, "Velg en boks for å sette den i midten. Det samme står som lister på siden."),
      focusGraph({ label: r ? euShort(r) : euCelex(act), sub: "EU-rettsakt" }, [{ key: "gjennomforer", nodes: most(carried), max: 5 }, { key: "nevner", nodes: most(named), max: 5 }]))),
    r ? [el("h2", { class: "small eu-part" }, "Kilder"), el("ul", {}, el("li", {}, outside(celex, "Rettsakten hos EUR-Lex"), ", slik den ble vedtatt"), consolidated ? el("li", {}, "EUR-Lex: ", consolidated()) : null,
      decisions.map(d => el("li", {}, outside(d.url, euDecided(d)), " hos EUR-Lex")), el("li", {}, "Norske lover og forskrifter: Lovdatas åpne datasett")),
      (about.provenance || []).filter(p => String(p.source).includes("eurlex")).map(p => p.attribution).filter((a, i, list) => a && list.indexOf(a) === i).map(a => el("p", { class: "soft" }, a))] : null,
    euCaveats(about, body));
  foot(body, about);
  // An address that names a part opens it and goes there, once the route has put the focus at the top of the view.
  if (wanted) { const at = () => document.getElementById(wanted.id) || (wanted.kind === "vedlegg" ? document.getElementById("eu-vedlegg") : null) || document.getElementById("eu-tekst");
    setTimeout(() => { const to = at(); if (!to) return; if (to.matches("details")) to.open = true; to.scrollIntoView(); (to.matches("details") ? to.querySelector("summary") : to).focus({ preventScroll: true }); }, 0); }
}

// Every EU act a Norwegian law or regulation says it carries out. Rows that a kommune's possible duties rest on stand first.
async function euActsView() {
  const body = await all("/eu-acts", { relation: "carries_out" }, 20000).catch(notThere);
  visit("EU-regler i norsk rett");
  const head = [trailBar(), el("p", { class: "overline" }, "Lover og forskrifter"), el("h1", { class: "small" }, "EU-regler i norsk rett")];
  if (!body || !body.data.length) { show(head, el("p", {}, "Dette bygget har ingen liste over EU-rettsakter som er gjennomført i norske regler.")); foot(await api("/build")); return; }
  const rows = body.data, hasDuties = rows.some(a => a.documents_with_kommune_duties !== null && a.documents_with_kommune_duties !== undefined), hasNames = rows.some(a => a.designation_no), onKommune = a => a.documents_with_kommune_duties > 0;
  const since = a => a.adopted || (/^3((?:19|20)\d\d)[a-z]/.exec(a.act) || ["", ""])[1];   // the day it was adopted, or else the year in its number
  const order = [...rows].sort((x, y) => onKommune(y) - onKommune(x) || since(y).localeCompare(since(x)) || x.act.localeCompare(y.act));
  const check = (words, mark) => { const input = el("input", { type: "checkbox" }); return { input, node: el("label", { class: "check" }, input, el("span", {}, words, mark ? [" ", mark] : null)) }; };
  const kommune = check("Bare regler som kan gi kommunen plikter", notReviewed()), gone = check("Bare de som ikke lenger er i kraft i EU");
  const columns = [
    { head: "EU-rettsakt", value: a => [euName(a), euCelex(a.act), a.subject].filter(Boolean).join(" "), cell: a => euLine({ ...a, eea_status: null, in_force_in_eu: null }) },
    { head: "Vedtatt i EU", value: a => a.adopted, cell: a => a.adopted ? day(a.adopted) : "–" },
    { head: "Norske regler som gjennomfører den", value: a => a.documents_that_carry_it_out, number: true },
    hasDuties ? { head: "Av dem med mulig plikt for kommunen", value: a => a.documents_with_kommune_duties, number: true } : null,
    hasNames ? { head: "EØS og EU", value: a => (a.eea_status === "taken_in" ? "EØS: vedtatt" : a.eea_status ? "EØS: ikke funnet" : "") + (euGone(a) ? " Ikke lenger i kraft i EU" : ""), cell: a => { const tags = euTags(a).filter(Boolean); return tags.length ? tags : "–"; } } : null].filter(Boolean);
  const table = dataTable("EU-rettsakter som minst én norsk lov eller forskrift selv sier at den gjennomfører", columns, order, { id: "eu-regler", label: "Finn en EU-regel", hint: "2016/679, consumer …", sort: null,
    keep: a => (!kommune.input.checked || onKommune(a)) && (!gone.input.checked || euGone(a)), extra: [hasDuties ? kommune.node : null, hasNames ? gone.node : null], empty: "Ingen EU-rettsakter passer." });
  for (const c of [kommune, gone]) c.input.addEventListener("change", () => table.redraw());
  const n = keep => number(rows.filter(keep).length);
  show(head, el("p", { class: "lead" }, "Norske lover og forskrifter sier selv at de gjennomfører " + number(rows.length) + " EU-rettsakter."),
    el("ul", {}, rows.some(euGone) ? el("li", {}, el("strong", {}, n(euGone)), " av dem er ikke lenger i kraft i EU. Da kan en nyere rettsakt ha tatt over. Vi har ikke undersøkt hver enkelt.") : null,
      hasDuties ? el("li", {}, el("strong", {}, n(onKommune)), " av dem er gjennomført i regler som kan gi kommunen plikter. De står først. Pliktene er kandidater et program har funnet. ", notReviewed()) : null,
      rows.some(a => a.eea_status === "taken_in") ? el("li", {}, "For ", el("strong", {}, n(a => a.eea_status === "taken_in")), " av dem har vi funnet rettsakten i EØS-avtalen slik den ble undertegnet, eller en beslutning om å ta den inn. At vi ikke har funnet noe for de andre, betyr ikke at de står utenfor avtalen.") : null),
    hasNames ? el("p", { class: "soft" }, "Navnene er EUs egne, på engelsk, så søk med engelske ord eller med nummeret.") : null,
    table, euCaveats(body));
  foot(body);
}

// ---- an EU act searched for by its number ("2016/679", "95/46/EF", "nr. 1907/2006", "32016R0679") ---------------------
// The numbers the words can mean, as EUR-Lex writes them. From 2015 the year stands first; before that the year stood last in
// a regulation and first in a directive, so both are tried. A word for the kind narrows it. Only those a document links are shown.
function euNumbers(q) {
  const whole = /(?<![\p{L}\p{N}])3\d{4}[RLDH]\d{4}(?![\p{L}\p{N}])/iu.exec(q);
  if (whole) return [whole[0].toLowerCase()];
  const m = /(?<![\d/-])(\d{1,4})\/(\d{1,4})(?!\d|[/-]\d)/.exec(q);
  if (!m) return [];
  const kinds = /direktiv/i.test(q) ? "l" : /forordning/i.test(q) ? "r" : /beslutning|vedtak/i.test(q) ? "d" : "rldh";
  const yearOf = t => /^(19[5-9]\d|20\d\d)$/.test(t) ? t : /^[5-9]\d$/.test(t) ? "19" + t : null, found = [];
  for (const [year, n] of [[yearOf(m[1]), m[2]], [yearOf(m[2]), m[1]]]) if (year && Number(n)) for (const kind of kinds) found.push("3" + year + kind + n.padStart(4, "0"));
  return [...new Set(found)];
}
async function euLookUp(q) {
  const asked = async act => (await api("/eu-acts/" + enc(act), { limit: 1 }).catch(notThere)) ? act : null;
  const acts = (await Promise.all(euNumbers(q).map(async act => await asked(act) || await asked(act + "*")))).filter(Boolean);
  return Promise.all(acts.map(async act => { const about = await api("/eu-acts/" + enc(act) + "/about").catch(notThere); return { ...(about ? about.data : {}), act }; }));
}
const euFound = acts => acts.length ? el("div", { class: "cite" }, el("p", { class: "overline" }, "EU-rettsakt med dette nummeret"), el("ul", { class: "list" }, acts.map(a => el("li", {}, euLine(a))))) : null;
