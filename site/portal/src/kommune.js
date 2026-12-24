// ---- the kommuneleder's own page (issue #160): one kommune whole, with what the state asks of it beside what it has ----
// Riksrevisjonen (Dok. 3:15, 2025-2026, ch. 12.6.2) found that nobody has an overview of what the state asks of a kommune.
// The page sets what is in the data side by side, per service area: cost, people, and the marks in the laws behind. It scores
// nothing and ranks nothing. What the reader chooses (the kommune, the areas followed) stays in this browser.
const ECONOMY = {
  net_operating_result: ["Netto driftsresultat", "Det som er igjen av inntektene når driften, renter og avdrag er betalt."],
  free_reserve: ["Disposisjonsfond", "Penger kommunen har satt av og kan bruke fritt."],
  net_loan_debt: ["Netto lånegjeld", "Langsiktige lån uten pensjonsforpliktelser, fratrukket utlån og lån som ikke er brukt ennå."],
};
const WHOLE_KOMMUNE = "group:age:all";
const pct = n => n === null || n === undefined ? "–" : signed(n, x => x.toLocaleString("nb-NO", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + " %").replace(/^\+/, "");
const followed = () => { try { const kept = JSON.parse(keep.get("folger") || "[]"); return Array.isArray(kept) ? kept : []; } catch (error) { return []; } };
const rememberKommune = k => { keep.set("kommune", k.code); keep.set("kommune-navn", k.name); };
const forgetKommune = () => { for (const key of ["kommune", "kommune-navn", "folger"]) keep.set(key, ""); };

// The economy: the latest year SSB has for the kommune, beside the country's figure of the same year, and the years behind folded.
function economyOf(whole, name) {
  const rows = Object.keys(ECONOMY).map(key => ({ key, years: whole.key_figures.filter(r => r.figure === key).sort((x, y) => x.year.localeCompare(y.year)) })).filter(r => r.years.length);
  if (!rows.length) return null;
  const all = [...new Set(rows.flatMap(r => r.years.map(y => y.year)))].sort(), empty = all.filter(y => rows.every(r => !r.years.some(v => v.year === y && v.value !== null))), years = all.filter(y => !empty.includes(y));
  return el("section", { class: "o-sec", id: "k-okonomi", tabindex: "-1" }, el("h2", {}, "Hvor godt rustet er dere i dag?"),
    el("p", {}, "Regnskapet til og med siste år, i prosent av brutto driftsinntekter (SSB, tabell 12143). Vi har ikke kommunens budsjetter for årene framover, så dette er startpunktet, ikke en prognose."),
    el("ul", { class: "o-eco" }, rows.map(r => { const last = r.years.filter(y => y.value !== null).pop();
      return el("li", {}, outlook.economyChart(r.key, ECONOMY[r.key][0], r.years, name),
        el("p", { class: "soft" }, el("strong", {}, ECONOMY[r.key][0] + (last ? " " + pct(last.value) : "")), last ? " (" + last.year + "). Landet: " + pct(last.country) + ". " : ". ", ECONOMY[r.key][1])); })),
    el("p", { class: "o-key" }, outlook.countryKey(), empty.length ? el("span", {}, "– betyr at SSB mangler tall for " + name + " i " + empty.join(", ")) : null),
    el("details", {}, el("summary", { class: "not-in-note" }, "Se årene bak"),
      el("div", { class: "figures-wrap", tabindex: "0", role: "region", "aria-label": "Økonomien år for år" }, el("table", { class: "figures" },
        el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Prosent av brutto driftsinntekter"), years.map(y => el("th", { scope: "col" }, y)))),
        el("tbody", {}, rows.flatMap(r => [["value", ECONOMY[r.key][0] + ", " + name], ["country", ECONOMY[r.key][0] + ", landet"]].map(([field, words]) =>
          el("tr", {}, el("th", { scope: "row" }, words), years.map(y => { const at = r.years.find(v => v.year === y); return el("td", {}, at ? pct(at[field]) : "–"); }))))))),
      empty.length ? el("p", { class: "soft" }, "SSB har ikke tall for " + name + " i " + empty.join(", ") + " i denne tabellen. Det er slik når en kommune har fått nytt nummer.") : null));
}

// What the laws behind an area hold, added over the laws. Null when the build has no such marks: that is not the same as none found.
const inLaws = (area, field) => (area.laws || []).some(l => l[field] !== null && l[field] !== undefined) ? area.laws.reduce((n, l) => n + (l[field] || 0), 0) : null;
const PARTS = { duties: "plikter", reporting: "rapportering", supervision: "tilsyn" };   // the place on the page of demands each count leads to
// One area's lines of cost as one figure, only when every line has an amount for the same year.
function costOf(lines) {
  if (!lines.length || lines.some(l => l.net === null || l.net === undefined) || new Set(lines.map(l => l.year)).size !== 1) return null;
  const shares = lines.map(l => l.net_share_of_kommune_net_pct);
  return { net: lines.reduce((n, l) => n + l.net, 0), year: lines[0].year, share: shares.some(s => s === null || s === undefined) ? null : Math.round(shares.reduce((n, s) => n + s, 0) * 10) / 10 };
}
// Millions with one decimal, two when the figure is so small that one would read as nothing.
const millions = thousands => { const m = thousands / 1000, places = m && Math.abs(m) < 0.1 ? 2 : 1; return m.toLocaleString("nb-NO", { minimumFractionDigits: places, maximumFractionDigits: places }); };
const mainAt = (l, year, field) => { const f = l.forecast.find(x => x.alternative === "MMMM" && x.year === year); return f && f[field] !== null && f[field] !== undefined ? f[field] : null; };
function groupsOf(lines) {   // each age group once, today and in SSB's main alternative
  const seenGroups = new Set();
  return lines.filter(l => l.group_id && l.residents !== null && l.residents !== undefined && !seenGroups.has(l.group_id) && seenGroups.add(l.group_id))
    .map(l => el("div", {}, groupWords(l.group_id) + ": " + number(l.residents) + " nå" + ["2030", "2040"].map(y => [y, mainAt(l, y, "residents")]).filter(p => p[1] !== null).map(p => ", " + number(p[1]) + " i " + p[0]).join("")));
}
// The one table: an area a row, in the build's order, the areas the reader follows first. Counts of law are never a way to sort.
function areasOf(name, code, areas, own, changedIn) {
  const mine = followed(), first = [...areas.filter(a => mine.includes(a.id)), ...areas.filter(a => !mine.includes(a.id))], said = el("p", { class: "soft", role: "status" });
  const withLaw = areas.some(a => ["duties", "reporting", "supervision"].some(f => inLaws(a, f) !== null));
  const years = [...new Set(areas.map(a => costOf(own[a.id] || [])).filter(Boolean).map(c => c.year))];
  const cell = (head, ...children) => el("td", { "data-head": head }, children);
  const lawCell = (a, field, head) => { const n = inLaws(a, field); const td = cell(head, n === null ? "–" : link("krav/" + enc(a.id) + "/" + PARTS[field] + "/" + enc(code), number(n)));
    td.className = "law num"; if (n !== null) td.querySelector("a").setAttribute("aria-label", head + " i lovene bak " + a.label + ": " + number(n)); return td; };
  const follow = a => { const b = el("button", { type: "button", class: "follow" }); const draw = () => { const on = followed().includes(a.id); b.setAttribute("aria-pressed", String(on)); b.textContent = on ? "Følger" : "Følg"; b.setAttribute("aria-label", (on ? "Følger " : "Følg ") + a.label); };
    b.addEventListener("click", () => { const now = followed(), on = !now.includes(a.id); keep.set("folger", JSON.stringify(on ? [...now, a.id] : now.filter(x => x !== a.id))); draw();
      said.textContent = on ? "Du følger " + a.label + ". Det står først neste gang du åpner siden. Valget er lagret i denne nettleseren, og du får ikke varsel." : "Du følger ikke lenger " + a.label + "."; });
    draw(); return b; };
  const row = a => { const lines = own[a.id] || [], cost = costOf(lines);
    return el("tr", {}, el("th", { scope: "row" }, link("service-area-kommune/" + enc(a.id) + "/" + enc(code), a.label), el("div", {}, follow(a))),
      cell("Netto utgift" + (cost ? " " + cost.year : ""), cost ? [kroner(cost.net), cost.share === null ? null : el("div", { class: "soft" }, number(cost.share) + " % av kommunens netto")] : lines.length ? "Ikke et samlet tall fra SSB" : "Ikke tall fra SSB"),
      cell("Aldersgruppen", groupsOf(lines).length ? groupsOf(lines) : "–"),
      withLaw ? [lawCell(a, "duties", "Mulige plikter"), lawCell(a, "reporting", "Rapportering"), lawCell(a, "supervision", "Tilsyn og sanksjon")] : null,
      changedIn ? (() => { const td = cell("Endret", number(changedIn(a))); td.className = "law num"; return td; })() : null); };
  const lawColumns = (withLaw ? 3 : 0) + (changedIn ? 1 : 0);
  return el("section", { class: "group", id: "k-omrader", tabindex: "-1" }, el("h2", { class: "small" }, "Tjenesteområdene"),
    el("p", {}, "Hva området koster, hvem det gjelder, og hva loven krever. ", el("strong", {}, "Lovtallene er like for alle kommuner"), " og sier ikke noe om hvordan " + name + " oppfyller dem. ", notReviewed()), said,
    el("div", { class: "datatable" }, el("table", { class: "rows plain areas" },
      el("caption", {}, "Regnskap " + (years.join(" og ") || "") + " og innbyggere fra SSB, framskrevet i hovedalternativet. Lovtallene er paragrafer et program har funnet i hele loven bak området. To områder kan hvile på samme lov, så tallene kan ikke legges sammen."),
      el("thead", {}, lawColumns ? el("tr", {}, el("td", { colspan: 3 }), el("th", { scope: "colgroup", colspan: lawColumns, class: "over" }, "I lovene bak")) : null,
        el("tr", {}, ["Tjenesteområde", "Netto utgift", "Aldersgruppen"].map(h => el("th", { scope: "col" }, h)), [...(withLaw ? ["Mulige plikter", "Rapportering", "Tilsyn og sanksjon"] : []), ...(changedIn ? ["Endret"] : [])].map(h => el("th", { scope: "col", class: "num" }, h)))),
      el("tbody", {}, first.map(row)))));
}

// The years ahead: SSB's people, and what today's amount per resident would come to. The second is the project's arithmetic and says so.
function aheadOf(whole, name, areas, own) {
  const groups = [...new Set((whole ? whole.population : []).map(r => r.group_id))].sort((x, y) => (y === WHOLE_KOMMUNE) - (x === WHOLE_KOMMUNE) || Number((/\d+/.exec(x) || [0])[0]) - Number((/\d+/.exec(y) || [0])[0]));
  const at = (g, series, year) => { const r = whole.population.find(x => x.group_id === g && x.series === series && (!year || x.year === year)); return r ? r.residents : null; };
  const now = groups.length ? whole.population.find(r => r.series === "registered") : null, years = groups.length ? [...new Set(whole.population.filter(r => r.series === "MMMM").map(r => r.year))].sort() : [];
  const people = groups.length && now ? el("div", { class: "figures-wrap", tabindex: "0", role: "region", "aria-label": "Innbyggere framover" }, el("table", { class: "figures" },
    el("caption", {}, "Innbyggere, SSBs hovedalternativ. Under tallet: lav til høy nasjonal vekst."),
    el("thead", {}, el("tr", {}, ["Alder", now.year, ...years].map(h => el("th", { scope: "col" }, h)))),
    el("tbody", {}, groups.map(g => el("tr", {}, el("th", { scope: "row" }, g === WHOLE_KOMMUNE ? "Alle" : groupWords(g)), el("td", {}, at(g, "registered") === null ? "–" : number(at(g, "registered"))),
      years.map(y => { const main = at(g, "MMMM", y), low = at(g, "LLML", y), high = at(g, "HHMH", y);
        return el("td", {}, main === null ? "–" : number(main), low === null || high === null ? null : el("div", { class: "soft" }, number(low) + "–", el("wbr", {}), number(high))); })))))) : null;
  const lines = areas.flatMap(a => (own[a.id] || []).filter(l => l.residents && mainAt(l, "2030", "net_change") !== null && mainAt(l, "2040", "net_change") !== null).map(l => ({ a, l })));
  const sum = f => lines.reduce((n, r) => n + f(r.l), 0), moneyRow = (words, f) => el("tr", {}, el("th", { scope: "row" }, words), el("td", {}, millions(f(null))), ["2030", "2040"].map(y => el("td", {}, signed(f(y), millions))));
  const money = lines.length ? el("div", {}, el("h3", { class: "small" }, "Med samme beløp per innbygger som i dag"),
    el("p", {}, "Hva utgiften ville endret seg med hvis kommunen brukte like mye per innbygger i aldersgruppen som i regnskapet. Dette er prosjektets regnestykke, ikke en budsjettprognose: priser, lønn, behov og kommunens egne valg er holdt uendret. Et lavere tall er færre innbyggere, ikke en innsparing noen har funnet."),
    el("div", { class: "figures-wrap", tabindex: "0", role: "region", "aria-label": "Utgifter med samme beløp per innbygger" }, el("table", { class: "figures" },
      el("caption", {}, "Millioner kroner i " + lines[0].l.year + "-priser. Endringen er mot regnskapet, i SSBs hovedalternativ."),
      el("thead", {}, el("tr", {}, ["Tjeneste", "Netto " + lines[0].l.year, "Endring 2030", "Endring 2040"].map(h => el("th", { scope: "col" }, h)))),
      el("tbody", {}, lines.map(({ a, l }) => moneyRow(l.label, y => y ? mainAt(l, y, "net_change") : l.net)),
        lines.length > 1 ? moneyRow("Disse tjenestene samlet", y => sum(l => y ? mainAt(l, y, "net_change") : l.net)) : null)))) : null;
  if (!people && !money) return null;
  return el("section", { class: "group", id: "k-framover", tabindex: "-1" }, el("h2", { class: "small" }, "Årene framover"),
    el("p", {}, "SSBs framskriving av innbyggere, ikke kommunens egen. Den er usikker, og mest for små kommuner. Tallene sier hvor mange innbyggerne kan bli. De sier ikke hva budsjettet blir."), people,
    people ? el("p", { class: "soft" }, "Barn under ett år er bare med i «Alle».") : null, money);
}
// Where the kommune itself publishes its meetings, as a link and no more: case papers can name private persons, so nothing is copied here (issue #605).
function ownSources(name, sources) {
  const meetings = (sources || []).find(s => s.kind === "meetings"), form = () => document.getElementById("feedback-form");
  const tip = el("a", { href: "#feedback", onclick: () => { const r = form().querySelector('input[value="kilde"]'); r.checked = true; r.dispatchEvent(new Event("change", { bubbles: true })); } }, "Tips oss om en kilde fra kommunen");
  return el("section", { class: "group", id: "k-kilder", tabindex: "-1" }, el("h2", { class: "small" }, "Fra kommunens egne nettsider"),
    meetings ? [el("p", {}, outside(meetings.url, "Politiske møter og sakspapirer i " + name)),
        el("p", { class: "soft" }, "Et program fant lenken på ", outside(meetings.found_on, "kommunens nettsted"), " " + day(meetings.read_on) + ". ", notReviewed(), " Vi viser bare lenken, fordi sakspapirer kan navngi privatpersoner." +
          (meetings.closed_to_programs ? " Systemet kommunen bruker, slipper ikke programmer inn. Derfor kan denne siden ikke si fra om nye saker." : ""))]
      : el("p", {}, "Vi har ikke funnet hvor " + name + " legger ut møteplan og sakspapirer. Det betyr ikke at de mangler."),
    el("p", { class: "not-in-note" }, "Arbeider du i kommunen, eller kjenner du den godt? ", tip, ": sakslister, budsjett, planer, lokale forskrifter eller en side som er flyttet."));
}
const notKnown = (name, said) => el("section", { class: "group", id: "k-vet-ikke" }, el("h2", { class: "small" }, "Dette vet siden ikke"),
  el("ul", {}, ["Om " + name + " oppfyller kravene i lovene.", "Hva statlige tilsyn har funnet i " + name + ".", said ? "Kommunens budsjett og økonomiplan som tall år for år. Det oppsummeringen fra KI sier om dem, er lest i kommunens egne dokumenter." : "Kommunens budsjett og økonomiplan. Oppsummeringen fra KI, som leser slike dokumenter, er foreløpig bare skrevet for noen få kommuner.", "Hvordan " + name + " ligger an mot sin KOSTRA-gruppe.", "Hva det koster å gjøre det loven krever som et minimum."].map(t => el("li", {}, t))),
  el("p", {}, "Siden kan ikke brukes som bevis på at kommunen følger loven."));

// ---- which kommune a place is in. The browser gives the place, and the boundaries are a file beside the page (Kartverket, read when the
// portal is built), so the place never leaves the reader's machine (issues #160 and #318). -------------------------------------------
// `borders` is { code: [ring, ...] }, each ring a flat list of longitude and latitude in ten-thousandths of a degree. The answer is the
// kommuner the place can be in: the one it lies in first, then those with a boundary closer than `margin` metres.
function kommunerAt(borders, lat, lon, margin) {
  const x = lon * 1e4, y = lat * 1e4, east = 11.132 * Math.cos(lat * Math.PI / 180), north = 11.132, inside = [], near = [];   // metres per ten-thousandth of a degree
  for (const [code, rings] of Object.entries(borders)) {
    let within = false, closest = Infinity;
    for (const r of rings) for (let i = 0, j = r.length - 2; i < r.length; j = i, i += 2) {
      const ax = r[j], ay = r[j + 1], bx = r[i], by = r[i + 1];
      if ((ay > y) !== (by > y) && x < (bx - ax) * (y - ay) / (by - ay) + ax) within = !within;
      const dx = (bx - ax) * east, dy = (by - ay) * north, px = (x - ax) * east, py = (y - ay) * north, t = Math.max(0, Math.min(1, dx || dy ? (px * dx + py * dy) / (dx * dx + dy * dy) : 0));
      closest = Math.min(closest, Math.hypot(px - t * dx, py - t * dy));
    }
    if (within) inside.push(code); else if (closest <= margin) near.push([closest, code]);
  }
  return [...inside, ...near.sort((a, b) => a[0] - b[0]).map(n => n[1])];
}
const BORDER_MARGIN = 300;   // metres: the boundaries are simplified, and a phone's place is not exact
let borderFile = null;
const borders = () => borderFile || (borderFile = fetch("data/kommunegrenser.json").then(r => { if (!r.ok || !(r.headers.get("content-type") || "").includes("json")) throw new Error("no boundaries"); return r.json(); }));
const LOCATE = { asking: "Venter på svar fra nettleseren …", outside: "Posisjonen er ikke i en norsk kommune. Skriv navnet på kommunen.", refused: "Nettleseren delte ikke posisjonen. Skriv navnet på kommunen.",
  missing: "Fant ikke posisjonen. Skriv navnet på kommunen.", vague: "Posisjonen er for unøyaktig til å velge kommune. Skriv navnet på kommunen." };
// The button that finds the kommune, and what it says. `known` is the kommuner the reader can choose; `choose` opens one of them.
function locator(known, field, choose) {
  const says = el("div", { role: "status" }), button = el("button", { type: "button", class: "primary" }, "Finn kommunen min");
  const fail = why => { says.replaceChildren(LOCATE[why]); button.disabled = false; field.focus(); };
  const look = () => { button.disabled = true; says.replaceChildren(LOCATE.asking);
    navigator.geolocation.getCurrentPosition(async at => {
      try {
        if (at.coords.accuracy > 20000) { fail("vague"); return; }
        const found = kommunerAt((await borders()).kommuner, at.coords.latitude, at.coords.longitude, Math.max(BORDER_MARGIN, at.coords.accuracy)).map(c => known.find(k => k.code === c)).filter(Boolean);
        button.disabled = false;
        if (!found.length) fail("outside"); else if (found.length === 1) choose(found[0]);
        else says.replaceChildren("Du er nær en kommunegrense. Velg: ", ...found.slice(0, 6).map(k => el("button", { type: "button", onclick: () => choose(k) }, k.name)));
      } catch (error) { fail("missing"); }
    }, error => fail(error.code === 1 ? "refused" : "missing"), { timeout: 10000, maximumAge: 600000 }); };
  button.addEventListener("click", look);
  const box = el("div", { class: "finnmin", hidden: "" }, button, el("p", { class: "soft" }, "Nettleseren din finner posisjonen, og siden sammenligner den med kommunegrensene. Siden sender den ikke videre og lagrer den ikke. Kommunegrenser: ", el("a", { href: "https://kartkatalog.geonorge.no/metadata/administrative-enheter-kommuner/041f1e6e-bdbc-4091-b48f-8a5990f3cc5b", rel: "noopener" }, "© Kartverket"), " (CC BY 4.0), forenklet."), says);
  // Shown only where it can work: the browser can give a place, and this build has the boundaries.
  if (navigator.geolocation && window.isSecureContext) fetch("data/kommunegrenser.json", { method: "HEAD" }).then(r => { if (r.ok && (r.headers.get("content-type") || "").includes("json")) box.hidden = false; }).catch(() => {});
  return { box, look };
}
// Where the reader has already allowed the place for this site, nobody has to press the button.
const placeAllowed = () => navigator.permissions && navigator.permissions.query ? navigator.permissions.query({ name: "geolocation" }).then(p => p.state === "granted").catch(() => false) : Promise.resolve(false);

// ---- what the laws behind one service area ask of a kommune: duties, reporting, and what the state can do. One page to prepare from. ----
async function demandsView(id, part, code) {
  const at = code || (mineKommune() || {}).code;
  const [body, whole, reporting, powers] = await Promise.all([api("/service-areas/" + enc(id)), at ? api("/kommuner/" + enc(at)).catch(notThere) : null, all("/reporting-duties").catch(notThere), all("/supervision-powers").catch(notThere)]);
  const a = body.data, laws = a.laws || [], short = l => docName(l.title, l.short_title);
  visit("Krav: " + a.label.slice(0, 24));
  const said = r => [...new Set((r.statements || []).map(s => s.sentence).filter(Boolean))].map(s => el("div", { class: "soft" }, "«" + s + "»"));
  const bySection = rows => [...rows.reduce((m, r) => m.set(r.section_id, [...(m.get(r.section_id) || []), r]), new Map()).values()];
  const list = (rows, tags) => rows.length ? el("ul", { class: "list" }, bySection(rows).map(same => el("li", {}, link("section/" + enc(same[0].section_id), sectionNameWithTitle(same[0].section_number, same[0].section_title)), " ",
    [...new Set(same.flatMap(tags))].map(t => el("span", { class: "tag" }, t)), [...new Map(same.flatMap(r => said(r)).map(n => [n.textContent, n])).values()]))) : el("p", { class: "soft" }, "Programmet fant ingen i denne loven. Det finner ikke alt.");
  const counted = n => n === null || n === undefined ? "" : " (" + number(n) + ")";
  const ASKS = { report: "rapportere", document: "dokumentere", register: "føre register" }, POWER = { supervision: "tilsyn", sanction: "pålegg eller sanksjon" };
  show(trailBar(), el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast"), notReviewed()),
    el("p", { class: "overline" }, "Krav i lovene bak tjenesteområdet"), el("h1", { class: "small" }, a.label + ": hva ber loven kommunen om?"),
    whole ? el("p", { class: "not-in-note" }, link("kommune/" + enc(at), "Tilbake til " + whole.data.region_name), " · ", link("service-area-kommune/" + enc(id) + "/" + enc(at), "Se kostnad og innbyggere for " + a.label + " i " + whole.data.region_name)) : null,
    el("p", { class: "lead" }, "Mulige plikter, rapportering, tilsyn og sanksjoner i " + laws.map(short).join(" og ") + ". Kravene er like for alle kommuner."),
    el("p", {}, "Et program har funnet paragrafene. Det tar feil, og det finner ikke alt. Listen gjelder hele loven, også deler som handler om andre tjenester, og forskrifter er ikke med. Bruk den til å forberede deg, og les paragrafen."),
    laws.map((l, i) => el("section", { class: "group" }, el("h2", { class: "small" }, short(l)),
      l.duties === null || l.duties === undefined ? null : el("p", { id: i ? null : "krav-plikter" }, link("duties-doc/" + enc(l.document_id), "Se de " + number(l.duties) + " paragrafene som kan legge en plikt på kommunen")),
      reporting ? [el("h3", { class: "small", id: i ? null : "krav-rapportering", tabindex: "-1" }, "Rapportering og dokumentasjon" + counted(l.reporting)), list(reporting.data.filter(r => r.document_id === l.document_id), r => r.asks_for.map(x => ASKS[x] || x))] : null,
      powers ? [el("h3", { class: "small", id: i ? null : "krav-tilsyn", tabindex: "-1" }, "Tilsyn, pålegg og sanksjon" + counted(l.supervision)), list(powers.data.filter(r => r.document_id === l.document_id), r => [POWER[r.power] || r.power])] : null)),
    reviewIt(), powers ? caveats(powers) : null, reporting ? caveats(reporting) : null);
  foot(body, reporting, powers);
  const place = part && part !== "plikter" ? document.getElementById("krav-" + part) : null;   // the count the reader pressed leads to its own list
  if (place) requestAnimationFrame(() => requestAnimationFrame(() => place.scrollIntoView()));
}
