// ---- the whole country for a member of Stortinget: the rules on kommuner, their economy, and what comes, added up from the rows below ----
// Riksrevisjonen (Dok. 3:15, 2025-2026, ch. 5.7 and 5.8) found that nobody holds an overview of what the state asks of kommuner, and that no
// mechanism weighs the whole. This page does not weigh it. It adds up what the data has (ogl_publish.country) and leads from each sum to the
// ministry, the law or the kommune behind it. It ranks no kommune and sets no limit for good or bad. The one limit of ours, from what overspending a kommune is listed, is named as ours on the page. An AI summary stands first, in its box.
const country = (() => {
const PLACES = ["livskvalitet", "regler", "rundskriv", "okonomi", "robek", "tjenestene", "framover", "nytt-krav", "kommunene"];
const GROUPS = [["Omsorgstjenester", ["cost:omsorg-aktivisering", "cost:omsorg-hjemme", "cost:omsorg-institusjon"], "80 år og eldre"], ["Barnehage", ["cost:barnehage"], "1–5 år"],
  ["Grunnskole og SFO", ["cost:grunnskole", "cost:skolefritidsordning"], "6–15 år, SFO 6–9 år"], ["Barnevern", ["cost:barnevern"], "0–17 år"], ["Helsestasjon og skolehelse", ["cost:helsestasjon-skolehelse"], "0–20 år"]];
const AGES = [["1-5", "1–5 år"], ["6-15", "6–15 år"], ["16-18", "16–18 år"], ["19-66", "19–66 år"], ["67-79", "67–79 år"], ["80+", "80 år og eldre"]];
const ALTERNATIVES = [["LLML", "Lav vekst"], ["MMMM", "Hovedalternativet"], ["HHMH", "Høy vekst"]];
const KEY_FIGURES = "https://www.ssb.no/statbank/table/12143", PEOPLE = "https://www.ssb.no/statbank/table/14746", ACCOUNTS = "https://www.ssb.no/statbank/table/12367";
const of = (n, all) => number(n) + " av " + number(all), sum = (rows, value) => rows.reduce((n, r) => n + (value(r) || 0), 0);
const change = (now, then) => now === null || then === null || now === undefined || then === undefined || !now ? null : Math.round((then - now) / now * 1000) / 10;
const upper = words => words.charAt(0).toUpperCase() + words.slice(1);
const heading = (id, words) => el("h2", { id: "l-" + id, tabindex: "-1" }, words);
const source = (...parts) => el("p", { class: "soft source" }, "Kilde: ", parts);
const legend = items => el("ul", { class: "legend l-legend" }, items.map(([look, words]) => el("li", {}, el("span", { class: "l-key " + look, "aria-hidden": "true" }), words)));
const folded = (words, ...inside) => el("details", {}, el("summary", {}, words), inside);

// Bars that are a list: the words and the number of each row stand beside its bar, so nothing is told by the bar alone. The scale starts at zero.
function bars(rows, most, name) {
  return el("ul", { class: "l-bars", "aria-label": name }, rows.map(r => el("li", {}, el("span", { class: "l-name" }, r.name),
    el("span", { class: "l-track", "aria-hidden": "true" }, r.parts.map(p => p.n > 0 ? el("span", { class: "l-bar " + p.look, style: "width:" + (p.n / most * 100).toFixed(2) + "%", title: p.words + ": " + number(p.n) }) : null)),
    el("span", { class: "l-said" }, r.said))));
}
// The same, with a line at zero: less to the left, more to the right.
function bothWays(rows, name) {
  const most = Math.max(...rows.map(r => Math.abs(r.n)), 1);
  return el("ul", { class: "l-bars l-both", "aria-label": name }, rows.map(r => el("li", {}, el("span", { class: "l-name" }, r.name),
    el("span", { class: "l-track", "aria-hidden": "true" }, el("span", { class: "l-half" }, r.n < 0 ? el("span", { class: "l-bar solid", style: "width:" + (-r.n / most * 100).toFixed(2) + "%" }) : null),
      el("span", { class: "l-half" }, r.n > 0 ? el("span", { class: "l-bar solid", style: "width:" + (r.n / most * 100).toFixed(2) + "%" }) : null)),
    el("span", { class: "l-said" }, r.said))));
}

function rulesPart(r) {
  const t = r.total, duties = t.duty_sections_law !== null;
  if (!duties) return el("section", {}, heading("regler", "Hva krever staten av kommunene?"), el("p", {}, "Oversikten over mulige plikter finnes ikke i dataene våre akkurat nå."));
  const both = m => m.duty_sections_law + m.duty_sections_regulation, most = Math.max(...r.ministries.map(both), 1);
  const years = (r.changes || []).slice(-10), latest = years.length ? Math.max(...years.map(y => y.sections)) : 0;
  return el("section", {}, heading("regler", "Hva krever staten av kommunene?"),
    el("p", {}, number(both(t)) + " paragrafer kan legge en plikt på kommunen eller fylkeskommunen. De står i " + number(r.laws_with_duties) + " av " + number(t.laws) + " lover og " + number(r.regulations_with_duties) + " av " + number(t.regulations) + " dokumenter i Lovdatas fil for sentrale forskrifter. ", notReviewed()),
    el("p", {}, "Et antall sier ikke hvor tungt et krav er, og ingen har regnet ut hva hvert krav koster."),
    el("h3", {}, "Paragrafer etter departement"), legend([["solid", "I lov"], ["pale", "I forskrift"]]),
    bars(r.ministries.map(m => ({ name: link("departementer/" + enc(m.ministry), m.ministry), said: number(both(m)), parts: [{ n: m.duty_sections_law, look: "solid", words: "I lov" }, { n: m.duty_sections_regulation, look: "pale", words: "I forskrift" }] })), most, "Paragrafer som kan legge en plikt på kommunen eller fylkeskommunen, etter departement"),
    el("p", { class: "soft" }, "En lov med to departementer er telt hos begge. Derfor blir summen av stolpene høyere enn tallet øverst. " + number(r.found_later) + " av paragrafene er funnet senere enn listen på siden om departementene, så tallene der er lavere."),
    folded("Se tallene i en tabell", dataTable("Paragrafer som kan legge en plikt på kommunen eller fylkeskommunen, paragrafer om rapportering, og krav i rundskrivene som er med her. Ikke validert.", [
      { head: "Departement", value: m => m.ministry, cell: m => link("departementer/" + enc(m.ministry), m.ministry) }, { head: "Plikter i lov", number: true, value: m => m.duty_sections_law }, { head: "Plikter i forskrift", number: true, value: m => m.duty_sections_regulation },
      t.reporting_sections === null ? null : { head: "Paragrafer om rapportering", number: true, value: m => m.reporting_sections }, t.circular_requirements === null ? null : { head: "Krav i rundskriv", number: true, value: m => m.circular_requirements }].filter(Boolean), r.ministries, { id: "land-departement", label: "Avgrens på navn" })),
    el("h3", {}, "Lovene med flest slike paragrafer ", notReviewed()),
    el("ul", {}, r.top_laws.slice(0, 5).map(l => el("li", {}, link("document/" + enc(l.document_id), docName(l.title, l.short_title)), ": " + number(l.duty_sections) + " paragrafer"))),
    el("p", {}, link("duties", "Se paragrafene, lov for lov"), t.reporting_sections === null ? null : [" · ", link("reporting", "Se hva kommunene må rapportere"), r.registered_reporting_duties === null ? null : " (" + number(r.registered_reporting_duties) + " plikter i registeret til staten)"]),
    years.length ? [el("h3", {}, "Hvor ofte endres pliktene i lov?"), el("p", {}, "Så mange av paragrafene i lov ble endret hvert år. " + years.at(-1).year + " er ikke ferdig talt opp."),
      bars(years.map(y => ({ name: y.year, said: number(y.sections) + " paragrafer, " + number(y.acts) + (y.acts === 1 ? " endringslov" : " endringslover"), parts: [{ n: y.sections, look: "solid", words: "Paragrafer endret i " + y.year }] })), latest, "Paragrafer i lov med en mulig plikt som ble endret, år for år"),
      el("p", { class: "soft" }, "Tallene bygger på notene under paragrafene som gjelder i dag. Paragrafer som er borte, er ikke med. Derfor mangler det mest i de eldste årene.")] : null,
    source("Lovdata, gjeldende lover og sentrale forskrifter. Et program og KI har funnet paragrafene."));
}

function circularsPart(r) {
  if (!r.circulars || !r.circulars.length) return null;
  const t = r.total, most = Math.max(...r.circulars.map(c => c.requirements)), beyond = c => c.sharper + c.circular, rest = c => c.elsewhere + c.models_differ, outdated = r.circulars.filter(c => c.law_changed);
  const older = c => c.edition_is === "older" ? "En nyere utgave gjelder nå. " : "";
  // The requirements of one circular stand on the page of each law they are about, so every one of those pages gets a link.
  const toLaws = c => c.laws.length === 1 ? [link("document/" + enc(c.laws[0].document_id), "Se kravene på siden til loven")]
    : ["Se kravene på sidene til ", ...c.laws.flatMap((l, i) => [i ? ", " : null, link("document/" + enc(l.document_id), docName(l.title, l.title)), " (" + number(l.requirements) + ")"]), "."];
  return el("section", {}, heading("rundskriv", "Ber rundskrivene om mer enn loven?"),
    el("p", {}, el("span", { class: "tag draft merke-ki" }, "Funnet av KI"), " " + number(t.circular_requirements) + " krav til kommunen i " + number(r.circulars.length) + " rundskriv og veiledere. " + number(t.circular_beyond_law) + " av dem går lenger enn lovens ord, eller KI fant dem ikke i loven. ", notReviewed()),
    outdated.length ? el("p", {}, el("span", { class: "tag draft merke-ki" }, "KI-analyse"), " I " + number(outdated.length) + " av rundskrivene er det krav der loven sier noe annet i dag, ifølge KI, til sammen " + number(outdated.reduce((n, c) => n + c.law_changed, 0)) + " krav. Departementene står bak rundskrivene og kan rette dem.") : null,
    el("p", {}, "Staten har mange flere rundskriv enn disse. Et krav som går lenger enn loven, kan være godt begrunnet. Tallet viser bare hvor kravet står."),
    legend([["solid", "Går lenger enn loven, eller ikke funnet i loven"], ["pale", "Står også i loven"], ["faint", "Viser til en annen lov, eller KI-modellene var uenige"]]),
    bars(r.circulars.map(c => ({ name: outside(c.publisher_url, c.circular_title + " (" + c.circular_number + ")"), said: [number(beyond(c)) + " av " + number(c.requirements) + ". ", el("span", { class: "soft" }, c.issuer + ", utgaven fra " + day(c.edition) + ". " + older(c) + (c.law_changed ? "For " + number(c.law_changed) + " krav sier loven noe annet i dag, ifølge KI. " : "")), ...toLaws(c)],
      parts: [{ n: beyond(c), look: "solid", words: "Går lenger enn loven, eller ikke funnet i loven" }, { n: c.law, look: "pale", words: "Står også i loven" }, { n: rest(c), look: "faint", words: "Viser til en annen lov, eller uenighet" }] })), most, "Krav i rundskriv, etter hvor de står"));
}

function economyPart(e) {
  const of12143 = e.key_figures.filter(k => k.figure === "net_operating_result"), last = of12143.at(-1), most = 100, share = (n, all) => Math.round(n / all * 100);
  const at = (figure, year) => e.key_figures.find(k => k.figure === figure && k.year === year), years = of12143.map(k => k.year);
  return el("section", {}, heading("okonomi", "Hvordan står det til med økonomien i kommunene?"),
    el("p", {}, "I " + last.year + " hadde " + of(last.below_zero, last.kommuner) + " kommuner netto driftsresultat under null. Da er utgiftene større enn inntektene når renter og avdrag er med. For hele landet var resultatet " + pct(last.country) + " av inntektene."),
    el("h3", {}, "Andel kommuner under null, år for år"),
    bars(of12143.map(k => ({ name: k.year, said: share(k.below_zero, k.kommuner) + " %, " + of(k.below_zero, k.kommuner), parts: [{ n: share(k.below_zero, k.kommuner), look: "solid", words: "Prosent av kommunene med tall" }] })), most, "Andel kommuner med netto driftsresultat under null"),
    new Set(of12143.map(k => k.kommuner)).size > 1 ? el("p", { class: "soft" }, "Antallet kommuner med tall er ikke det samme hvert år. Kommuner som ble til da en annen ble delt, har for eksempel ikke tall fra før det.") : null,
    el("h3", {}, "Små og store kommuner i " + last.year),
    bars(e.sizes.filter(s => s.with_result).map(s => ({ name: upper(s.label) + " innbyggere", said: share(s.below_zero, s.with_result) + " %, " + of(s.below_zero, s.with_result), parts: [{ n: share(s.below_zero, s.with_result), look: "solid", words: "Prosent av kommunene i gruppen" }] })), most, "Andel kommuner med netto driftsresultat under null, etter størrelse"),
    folded("Se nøkkeltallene i en tabell", el("div", { class: "figures-wrap", tabindex: "0", role: "region", "aria-label": "Nøkkeltall år for år" }, el("table", { class: "figures" }, el("caption", {}, "Prosent av brutto driftsinntekter"),
        el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Nøkkeltall"), years.map(y => el("th", { scope: "col" }, y)))),
        el("tbody", {}, Object.keys(ECONOMY).flatMap(key => [["country", "landet"], ["median", "kommunen i midten"]].map(([field, words]) => el("tr", {}, el("th", { scope: "row" }, ECONOMY[key][0] + ", " + words), years.map(y => el("td", {}, pct((at(key, y) || {})[field])))))))) ),
      el("div", { class: "figures-wrap", tabindex: "0", role: "region", "aria-label": "Nøkkeltall etter størrelse" }, el("table", { class: "figures" }, el("caption", {}, "Kommunen i midten i hver gruppe, " + last.year + ", prosent av brutto driftsinntekter"),
        el("thead", {}, el("tr", {}, ["Innbyggere", "Kommuner", "Netto driftsresultat", "Disposisjonsfond", "Netto lånegjeld"].map(h => el("th", { scope: "col" }, h)))),
        el("tbody", {}, e.sizes.map(s => el("tr", {}, el("th", { scope: "row" }, upper(s.label)), el("td", {}, number(s.kommuner)), ["net_operating_result", "free_reserve", "net_loan_debt"].map(f => el("td", {}, pct(s[f + "_median"]))))))))),
    source(outside(KEY_FIGURES, "SSB, tabell 12143"), ". Antall, andeler og midtverdier har vi regnet ut."));
}

// The first two digits of a kommune's number are its fylke.
const FYLKER = { "03": "Oslo", 11: "Rogaland", 15: "Møre og Romsdal", 18: "Nordland", 31: "Østfold", 32: "Akershus", 33: "Buskerud", 34: "Innlandet", 39: "Vestfold", 40: "Telemark", 42: "Agder", 46: "Vestland", 50: "Trøndelag", 55: "Troms", 56: "Finnmark" };
const middle = values => { const v = values.filter(n => n !== null && n !== undefined).sort((a, b) => a - b); return v.length ? Math.round((v[v.length >> 1] + v[(v.length - 1) >> 1]) * 5) / 10 : null; };
// ROBEK: who is in the register, what sets them apart in SSB's figures, and who has overspending without being there. In the order of the number.
function robekOfCountry(e, r) {
  if (!r) return null;
  const inside = e.kommuner.filter(k => r.kommuner.includes(k.region_code)), others = e.kommuner.filter(k => !r.kommuner.includes(k.region_code)), used = k => k.uncovered_overspending === null || k.uncovered_overspending === undefined ? null : Math.max(0, -k.uncovered_overspending);
  const close = others.filter(k => used(k) >= ROBEK_NEAR), over = r.limit_pct === null ? [] : close.filter(k => used(k) > r.limit_pct);
  const fewer = (rows, now, then) => { const both = rows.filter(k => k[now] && k[then] !== null); return both.length ? Math.round(both.filter(k => k[then] < k[now]).length / both.length * 100) + " %" : "–"; };
  const fylker = Object.entries(FYLKER).map(([code, name]) => ({ name, all: e.kommuner.filter(k => k.region_code.startsWith(code)).length, n: inside.filter(k => k.region_code.startsWith(code)).length })).filter(f => f.n);
  const table = (rows, words, id) => dataTable([words], [{ head: "Kommune", value: k => k.region_code + " " + k.region_name, cell: k => link("kommune/" + enc(k.region_code), k.region_name) }, { head: "Fylke", value: k => FYLKER[k.region_code.slice(0, 2)] || "–" },
    { head: "Merforbruk som ikke er dekket inn", number: true, value: used, cell: k => pct(used(k)) }, { head: "Netto renter", number: true, value: k => k.net_interest, cell: k => pct(k.net_interest) },
    { head: "Innbyggere 19–66 år, endring til 2040", number: true, value: k => change(k.working_now, k.working_2040), cell: k => pct(change(k.working_now, k.working_2040)) }], rows, { id, label: "Finn en kommune eller et fylke" });
  return el("section", {}, heading("robek", "Hvilke kommuner er i ROBEK?"),
    el("p", {}, el("strong", {}, number(r.listed_kommuner) + " av " + number(e.kommuner.length) + " kommuner"), " sto på listen " + day(r.as_of) + ". ROBEK er statens register over kommuner med økonomi i ubalanse. Staten kontrollerer budsjettet deres og må godkjenne nye lån (", lawAt(r.control_section_id, "28-3"), ")."),
    el("h3", {}, "Kommuner i ROBEK etter fylke"), bars(fylker.map(f => ({ name: f.name, said: of(f.n, f.all), parts: [{ n: f.n, look: "solid", words: "Kommuner i ROBEK" }] })), Math.max(...fylker.map(f => f.n), 1), "Antall kommuner i ROBEK etter fylke"),
    el("h3", {}, "Er de annerledes enn andre kommuner?"),
    el("div", { class: "figures-wrap", tabindex: "0", role: "region", "aria-label": "Kommuner i ROBEK og andre kommuner" }, el("table", { class: "figures" }, el("caption", {}, "Regnskap for " + e.year + ", og SSBs hovedalternativ for innbyggere fram til 2040"),
      el("thead", {}, el("tr", {}, [el("td"), ["I ROBEK", "Andre"].map(h => el("th", { scope: "col" }, h))])),
      el("tbody", {}, [["Netto renter, kommunen i midten", rows => pct(middle(rows.map(k => k.net_interest)))], ["Netto lånegjeld, kommunen i midten", rows => pct(middle(rows.map(k => k.net_loan_debt)))], ["Disposisjonsfond, kommunen i midten", rows => pct(middle(rows.map(k => k.free_reserve)))],
        ["Kommuner som får færre innbyggere", rows => fewer(rows, "residents", "whole_2040")], ["Kommuner som får færre på 19–66 år", rows => fewer(rows, "working_now", "working_2040")]].map(([words, f]) => el("tr", {}, el("th", { scope: "row" }, words), el("td", {}, f(inside)), el("td", {}, f(others))))))),
    el("p", { class: "soft" }, "Renter, gjeld og fond er i prosent av brutto driftsinntekter. Tallene viser en forskjell. De viser ikke hva som er årsaken."),
    close.length ? [el("h3", {}, "Kommuner utenfor ROBEK med merforbruk i SSBs tall"), el("p", {}, number(close.length) + " kommuner utenfor ROBEK hadde et merforbruk på minst " + ROBEK_NEAR + " prosent av inntektene som ikke var dekket inn ved utgangen av " + e.year + "." + (r.limit_pct === null ? "" : " Loven sier at en kommune skal inn når det er større enn " + number(r.limit_pct) + " prosent.") + (over.length ? " Over det ligger " + over.map(k => k.region_name).join(" og ") + " i SSBs tall." : "")),
      el("p", {}, "SSB teller med kommunens foretak. Loven teller bare kommunekassen. Tallet avgjør derfor ikke om en kommune skal i registeret. Grensen på " + ROBEK_NEAR + " prosent er vår."), table(close, "Kommuner utenfor ROBEK med merforbruk, " + e.year + ". Prosent av brutto driftsinntekter.", "land-robek-utenfor")] : null,
    folded("Se de " + number(inside.length) + " kommunene i ROBEK", table(inside, "Kommuner i ROBEK " + day(r.as_of) + ". Tall for " + e.year + " i prosent av brutto driftsinntekter.", "land-robek")),
    robekSource(r), source(outside(KEY_FIGURES, "SSB, tabell 12143"), " og ", outside(PEOPLE, "tabell 14746"), ". Antall, andeler og midtverdier har vi regnet ut."));
}

// What the services cost that a law or regulation says must be there: section -> service -> KOSTRA function -> each kommune -> the country (ogl_publish.country.services_of).
// Which model made the ties, and when, with "Ikke validert": it stands beside every bar and column that rests on them (AGENTS.md rule 4).
const tiedByAi = s => typesByAi(s.ties_by, "Koblet til krav");
function servicesPart(s) {
  if (!s) return null;
  const all = s.all.gross, must = s.required.gross, rest = s.functions.filter(f => !f.required), share = n => Math.round(n / all * 100) + " %", tied = s.functions.filter(f => f.required);
  const apart = f => link("kostra-functions/" + enc(f.code), f.label);   // the service taken apart (kostraparts.js)
  const amount = f => number(Math.round(f.gross / 1000)), same = Math.abs(s.ssb_all.gross - all) <= all / 1000;
  const lawsOf = f => f.laws.map((l, i) => [i ? "; " : null, link("document/" + enc(l.document_id), docName(l.title, l.short_title)), " ", l.sections.map((p, j) => [j ? ", " : null, link("section/" + enc(p.section_id), sectionHead(p.number))])]);
  return el("section", {}, heading("tjenestene", "Hva koster tjenestene kommunene må ha?"),
    el("p", {}, "I " + s.year + " brukte kommunene " + kroner(must) + " på tjenester som KI har koblet til et krav i lov eller forskrift. Det er " + share(must) + " av utgiftene til drift."), el("p", {}, tiedByAi(s)),
    bars([{ name: "Tjenester koblet til et krav", said: kroner(must) + ", " + share(must), parts: [{ n: must, look: "solid", words: "Tusen kroner" }] }, { name: "Ikke koblet til et krav", said: kroner(all - must) + ", " + share(all - must), parts: [{ n: all - must, look: "pale", words: "Tusen kroner" }] }], all, "Kommunenes utgifter til drift, etter om tjenesten er koblet til et krav"),
    el("p", {}, el("strong", {}, "Dette er ikke det reglene koster. "), "Loven krever at tjenesten finnes, men den fastsetter ikke hva den skal koste."),
    el("p", {}, "Brukerne og andre betaler en del, for eksempel gebyrer for vann og avløp. Når alle slike inntekter er trukket fra, er tallet " + kroner(s.required.net) + "."),
    el("h3", {}, "Tjenestene det brukes mest på"), el("p", {}, "Velg en tjeneste for å se hva den består av og hva pengene går til."), el("p", {}, tiedByAi(s)),
    bars(tied.slice(0, 8).map(f => ({ name: apart(f), said: kroner(f.gross), parts: [{ n: f.gross, look: "solid", words: "Tusen kroner" }] })), tied.length ? tied[0].gross : 1, "Utgifter til tjenester koblet til et krav, de største først"),
    folded("Se alle tjenestene og paragrafene bak (" + number(tied.length) + ")", dataTable(["Utgifter i " + s.year + " i millioner kroner. ", tiedByAi(s)], [{ head: "Tjeneste i regnskapet", value: f => f.label, cell: apart }, { head: "Utgifter", number: true, value: f => f.gross, cell: amount },
      { head: "Etter inntekter", number: true, value: f => f.net, cell: f => number(Math.round(f.net / 1000)) }, { head: "Paragrafer som krever tjenesten", value: f => f.laws.map(l => l.title).join(" "), cell: lawsOf }], tied, { id: "land-tjenester", label: "Finn en tjeneste eller lov" })),
    el("h3", {}, "Departementene bak kravene"), el("p", {}, tiedByAi(s)),
    bars(s.ministries.map(m => ({ name: link("departementer/" + enc(m.ministry), m.ministry), said: kroner(m.gross), parts: [{ n: m.gross, look: "solid", words: "Tusen kroner" }] })), Math.max(...s.ministries.map(m => m.gross), 1), "Utgifter til tjenester som departementets lover og forskrifter krever"),
    el("p", { class: "soft" }, "En tjeneste med krav fra to departementer er telt hos begge. Derfor blir summen av stolpene høyere enn tallet øverst."),
    folded("Se det som ikke er koblet til et krav (" + number(rest.length) + ")", el("p", {}, "Også noe av dette kan være krevd i lov. Vi har ikke koblet det ennå."), dataTable(["Utgifter i " + s.year + " i millioner kroner. ", tiedByAi(s)], [{ head: "Område i regnskapet", value: f => f.label, cell: apart }, { head: "Utgifter", number: true, value: f => f.gross, cell: amount }], rest, { id: "land-ukoblet", label: "Avgrens på navn" })),
    folded("Slik har vi regnet", el("ul", {}, ["KI har koblet " + number(s.sections) + " paragrafer til " + number(s.services) + " tjenester, og tjenestene til områder i regnskapet. " + number(s.sections_listed) + " av paragrafene står i listen over mulige plikter lenger opp. Resten av den listen er ikke med i regnestykket.",
      "Hvert område i regnskapet er telt én gang, også når mange paragrafer krever det samme. Hele området er med, også når loven bare krever en del av det.",
      "Tallene er lagt sammen fra regnskapene til " + number(s.kommuner_with_figures) + " kommuner. " + (same ? "Summen er den samme som SSBs eget tall for landet." : "SSBs eget tall for landet er " + kroner(s.ssb_all.gross) + "."),
      "Når en kommune kjøper en tjeneste av en annen, kan utgiften stå i begge regnskapene. Derfor kan tallet før inntekter være noe for høyt. Vi vet ikke hvor mye.",
      "Pensjon som bare flytter utgifter mellom år, er holdt utenfor. Det samme gjelder fylkeskommunene, renter og avdrag."].map(t => el("li", {}, t)))),
    source(outside(ACCOUNTS, "SSB, tabell 12367"), " (regnskap for " + s.year + ") og Lovdata. Vi har lagt sammen tallene."));
}

function aheadPart(e) {
  const residents = (g, series, year) => (e.residents.find(r => r.group_id === "group:age:" + g && r.series === series && r.year === year) || {}).residents ?? null;
  if (!e.years.length || residents("80+", "registered", e.now) === null) return null;
  let alternative = "MMMM", year = e.years.includes("2040") ? "2040" : e.years.at(-1);
  const picture = el("div", { role: "status" });
  const choice = (name, words, values, now, set) => el("fieldset", { class: "l-choice" }, el("legend", {}, words), values.map(([value, said]) => { const box = el("input", { type: "radio", name, value, checked: value === now ? "" : null });
    box.addEventListener("change", () => { set(value); draw(); }); return el("label", {}, box, " " + said); }));
  function draw() {
    const groups = GROUPS.map(([name, ids, who]) => { const rows = e.lines.filter(l => ids.includes(l.cost_id)), found = rows.map(l => l.ahead.find(a => a.alternative === alternative && a.year === year));
      return rows.length === ids.length && found.every(Boolean) ? { name, who, net: sum(rows, l => l.net), n: sum(found, a => a.net_change), kommuner: Math.min(...rows.map(l => l.kommuner)) } : null; }).filter(Boolean);
    const now19 = residents("19-66", "registered", e.now), then19 = residents("19-66", alternative, year), now80 = residents("80+", "registered", e.now), then80 = residents("80+", alternative, year);
    const ratio = (a, b) => (a / b).toLocaleString("nb-NO", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
    picture.replaceChildren(...[el("p", {}, "I " + year + " vil det være " + ratio(then19, then80) + " innbyggere i alderen 19–66 år for hver innbygger som er 80 år og eldre. I " + e.now + " er det " + ratio(now19, now80) + "."),
      el("h3", {}, "Innbyggere, endring fra " + e.now + " til " + year),
      bothWays(AGES.map(([g, words]) => { const a = residents(g, "registered", e.now), b = residents(g, alternative, year); return { name: words, n: b - a, said: signed(b - a, number) + " (" + pct(change(a, b)) + ")" }; }), "Endring i antall innbyggere etter alder"),
      groups.length ? [el("h3", {}, "Utgifter, hvis hver innbygger i aldersgruppen koster det samme som i dag"),
        bothWays(groups.map(g => ({ name: [g.name, el("span", { class: "soft" }, " " + g.who)], n: g.n, said: signed(g.n, kroner) + ". I dag " + kroner(g.net) })), "Endring i netto utgifter etter tjeneste"),
        el("p", { class: "soft" }, "Dette er et regnestykke, ikke en prognose. Priser, lønn, behov og måten kommunene arbeider på, er holdt likt som i dag. Omsorg følger bare antallet som er 80 år og eldre, selv om mange yngre også får omsorg. Et lavere tall betyr færre innbyggere i gruppen, ikke at noen har spart penger.")] : null].flat().filter(Boolean));
  }
  draw();
  return el("section", {}, heading("framover", "Hva skjer fram til " + e.years.at(-1) + "?"),
    el("div", { class: "l-choices" }, choice("land-aar", "År", e.years.map(y => [y, y]), year, v => { year = v; }), choice("land-alternativ", "SSBs framskriving", ALTERNATIVES, alternative, v => { alternative = v; })), picture,
    source(outside(PEOPLE, "SSB, tabell 14746"), " (innbyggere) og ", outside(ACCOUNTS, "tabell 12367"), " (regnskap for " + (e.lines[0] || {}).year + "). Vi har lagt sammen kommunene og regnet ut endringen."));
}

// A new requirement: the reader types what it costs, and sees what it comes to. The field starts empty; no amount is suggested.
function requirementPart(e) {
  const fixed = el("input", { type: "number", id: "l-fast", min: "0", step: "1000", inputmode: "numeric", autocomplete: "off" }), each = el("input", { type: "number", id: "l-hver", min: "0", step: "1", inputmode: "decimal", autocomplete: "off" });
  const out = el("div", { role: "status" }), kr = n => n.toLocaleString("nb-NO", { maximumFractionDigits: n < 10 ? 1 : 0 }) + " kr", people = sum(e.sizes, s => s.residents), many = sum(e.sizes, s => s.kommuner);
  function draw() {
    const a = Math.max(0, Number(fixed.value) || 0), b = Math.max(0, Number(each.value) || 0);
    if (!a && !b) { out.replaceChildren(el("p", { class: "soft" }, "Skriv inn et beløp for å se regnestykket.")); return; }
    const rows = e.sizes.filter(s => s.residents).map(s => ({ name: upper(s.label) + " innbyggere", n: (a * s.kommuner + b * s.residents) / s.residents }));
    out.replaceChildren(el("p", {}, "Til sammen: ", el("strong", {}, kroner((a * many + b * people) / 1000) + " i året"), " for " + number(many) + " kommuner."),
      el("h3", {}, "Kroner per innbygger i året"), bars(rows.map(r => ({ name: r.name, said: kr(r.n), parts: [{ n: r.n, look: "solid", words: "Kroner per innbygger" }] })), Math.max(...rows.map(r => r.n)), "Kroner per innbygger etter kommunens størrelse"),
      el("p", { class: "soft" }, "Tallet for hver gruppe er alle utgiftene delt på alle innbyggerne i gruppen. Beløpene er dine egne."));
  }
  fixed.addEventListener("input", draw); each.addEventListener("input", draw); draw();
  return el("section", {}, heading("nytt-krav", "Hva betyr ett nytt krav, lagt sammen?"),
    el("p", {}, "Et krav som koster likt i alle kommuner, blir mye dyrere per innbygger i de små. Skriv inn hva du tror kravet koster, så regner siden det ut for hele landet."),
    el("div", { class: "l-choices" }, el("label", { for: "l-fast" }, "Kroner i året per kommune", fixed), el("label", { for: "l-hver" }, "Kroner i året per innbygger", each)), out,
    source(outside(PEOPLE, "SSB, tabell 14746"), " (innbyggere i " + e.now + ")."));
}

function kommunerPart(e, s) {
  const spent = new Map((s ? s.kommuner : []).map(k => [k.region_code, k])), each = k => { const found = spent.get(k.region_code); return found && k.residents ? Math.round(found.gross * 1000 / k.residents) : null; };
  return el("section", {}, heading("kommunene", "Kommune for kommune"), el("p", {}, "Alle kommuner etter kommunenummer. Velg en kommune for å se hele bildet der."),
    folded("Vis alle kommunene (" + number(e.kommuner.length) + ")", dataTable(["Nøkkeltall i " + e.year + " (prosent av brutto driftsinntekter) og endring i innbyggere fra " + e.now + " til 2040 etter SSBs hovedalternativ." + (s ? " Kolonnen om tjenester koblet til et krav: " : ""), s ? tiedByAi(s) : null], [
      { head: "Kommune", value: k => k.region_code + " " + k.region_name, cell: k => link("kommune/" + enc(k.region_code), k.region_name) }, { head: "Innbyggere", number: true, value: k => k.residents },
      ...["net_operating_result", "free_reserve", "net_loan_debt"].map(f => ({ head: ECONOMY[f][0], number: true, value: k => k[f], cell: k => pct(k[f]) })),
      s ? { head: "Kroner per innbygger til tjenester koblet til et krav (ikke validert)", number: true, value: each, cell: k => each(k) === null ? "–" : number(each(k)) } : null,
      { head: "Endring 19–66 år", number: true, value: k => change(k.working_now, k.working_2040), cell: k => pct(change(k.working_now, k.working_2040)) }, { head: "Endring 80 år og eldre", number: true, value: k => change(k.oldest_now, k.oldest_2040), cell: k => pct(change(k.oldest_now, k.oldest_2040)) },
    ].filter(Boolean), e.kommuner, { id: "land-kommuner", label: "Finn en kommune", hint: "navn eller nummer", empty: "Ingen kommuner passer med det du har skrevet." })),
    source(outside(KEY_FIGURES, "SSB, tabell 12143"), s ? [", ", outside(ACCOUNTS, "tabell 12367")] : null, " og ", outside(PEOPLE, "tabell 14746"), "."));
}

const unknown = () => el("section", {}, el("h2", {}, "Dette vet vi ikke"), el("ul", {}, [
  "Hva hvert krav koster. Vi kan vise hva tjenestene koster, men ikke hvor mye av det som skyldes reglene.", "Om listen over plikter er riktig og fullstendig. Ingen jurist har gått gjennom den.",
  "Hva de fleste rundskrivene krever. Vi har bare gått gjennom noen av dem.", "Hvor god kvaliteten på tjenestene er. Tallene viser penger og folk, ikke resultatet for innbyggerne."].map(t => el("li", {}, t))));

async function open(place) {
  const movedOn = pageWatch();
  const body = await api("/country"), d = body.data, e = d.economy;
  const told = d.quality ? await fetchPart("figures").then(() => quality.countryPart(d.quality, heading), () => false) : null;   // how people have it: a part that comes when it is needed (issue #1072); false when it could not be fetched
  if (movedOn()) return;
  visit("Hele landet");
  const parts = [told ? ["livskvalitet", "Hvordan folk har det"] : null, ["regler", "Kravene"], d.rules.circulars && d.rules.circulars.length ? ["rundskriv", "Rundskriv"] : null, e ? ["okonomi", "Økonomien"] : null, e && d.robek ? ["robek", "ROBEK"] : null, d.services ? ["tjenestene", "Hva tjenestene koster"] : null, e && e.years.length ? ["framover", "Framover"] : null, e ? ["nytt-krav", "Prøv et nytt krav"] : null, e ? ["kommunene", "Alle kommuner"] : null].filter(Boolean);
  show(trailBar(), el("div", { class: "landet" }, el("p", { class: "overline" }, "For Stortinget"), el("h1", { class: "small" }, "Kravene til kommunene og økonomien deres, for hele landet"),
    el("p", { class: "lead" }, "Her er det som gjelder hver kommune, lagt sammen. Du kan gå fra hvert tall til departementet, loven eller kommunen bak."),
    d.brief ? brief.draw(d.brief, "hele landet", null, null, [], { build: "tall fra denne siden eller SSB", figures: "Andre tall enn SSBs og våre egne tellinger er fortalt med ord her og står hos kilden." })
      : d.brief_left_out ? el("p", { class: "caveat" }, "Oppsummeringen fra KI er ikke her nå. Den er tatt bort fordi noe den bygger på, har endret seg, og kommer tilbake når den er lest på nytt. Tallene under er oppdatert.") : null,
    el("nav", { class: "l-jump", "aria-label": "På denne siden" }, el("ul", {}, parts.map(([id, words]) => el("li", {}, link("landet/" + id, words))))), caveats(body),
    told === false ? el("p", { class: "note" }, "Vi fikk ikke hentet delen som viser hvordan folk har det. Last siden på nytt.") : told, rulesPart(d.rules), circularsPart(d.rules), e ? [economyPart(e), robekOfCountry(e, d.robek), servicesPart(d.services), aheadPart(e), requirementPart(e), kommunerPart(e, d.services)] : el("p", {}, "Tallene om økonomi og innbyggere finnes ikke i dataene våre akkurat nå."), unknown(),
    el("section", {}, el("h2", {}, "Gå videre"), el("ul", {}, el("li", {}, link("horinger", "Høringer med åpen frist")), el("li", {}, link("law-decisions", "Lovvedtak i Stortinget, nyeste først")), el("li", {}, link("service-areas", "Hva tjenestene koster, for landet og hver kommune")), el("li", {}, link("lab", "Se hva som henger på en paragraf før den endres")))), reviewIt()));
  foot(body);
  const target = PLACES.includes(place) && document.getElementById("l-" + place);
  if (target) setTimeout(() => { const box = place === "kommunene" && target.parentNode.querySelector("details"); if (box) box.open = true; target.scrollIntoView(); target.focus({ preventScroll: true }); }, 0);   // after the route has put the reader at the top
}
return { open, servicesPart, kommunerPart, bars };
})();
