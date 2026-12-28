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

// SSB keeps the years before a kommune got a new number under the old one (issue #777). Where only the number changed, the build has read them
// there, and `number_then` on the row says so. Where the kommune came of a split or a merger, the old number is another area, and nothing is shown.
const oldNumber = r => r && r.number_then ? el("div", { class: "soft" }, "nr. " + r.number_then) : null;
function numberNotes(whole, rows, years) {
  const changes = whole.earlier_numbers || [], other = changes.filter(c => c.how !== "new_number"), first = other.length ? other[0].changed_on.slice(0, 4) : "", list = words => words.length > 1 ? words.slice(0, -1).join(", ") + " og " + words.at(-1) : words[0];
  const under = [...new Set(rows.map(r => r.number_then).filter(Boolean))].map(n => [n, [...new Set(rows.filter(r => r.number_then === n).map(r => r.year))].sort()]);
  const was = list(other.map(c => c.old_name + " (nummer " + c.old_code + ")"));
  return { before: years.filter(y => y < first), missing: years.filter(y => y >= first),   // of the years without a figure: those of another kommune, and those SSB has none for
    words: [...under.map(([n, ys]) => "Tallene for " + list(ys) + " har SSB under kommunens gamle nummer, " + n + "."),
      ...(other.length && years.some(y => y < first) ? ["Kommunen fikk nytt nummer i " + first + ", da " + was + (other[0].how === "split" ? " ble delt" : " ble slått sammen") + ". SSBs tall fra før det gjelder " + (other[0].how === "split" ? "hele den gamle kommunen" : "de gamle kommunene hver for seg") + ". Derfor viser vi dem ikke her."] : [])] };
}

// The economy: the latest year SSB has for the kommune, beside the country's figure of the same year, and the years behind folded.
function economyOf(whole, name) {
  const rows = Object.keys(ECONOMY).map(key => ({ key, years: whole.key_figures.filter(r => r.figure === key).sort((x, y) => x.year.localeCompare(y.year)) })).filter(r => r.years.length);
  if (!rows.length) return null;
  const all = [...new Set(rows.flatMap(r => r.years.map(y => y.year)))].sort(), empty = all.filter(y => rows.every(r => !r.years.some(v => v.year === y && v.value !== null))), years = all.filter(y => !empty.includes(y)), notes = numberNotes(whole, rows.flatMap(r => r.years), empty);
  return el("section", { class: "o-sec", id: "k-okonomi", tabindex: "-1" }, el("h2", {}, "Hvor godt rustet er dere i dag?"),
    el("p", {}, "Regnskapet til og med siste år, i prosent av brutto driftsinntekter. Vi har ikke kommunens budsjetter for årene framover, så dette er startpunktet, ikke en prognose."),
    el("ul", { class: "o-eco" }, rows.map(r => { const last = r.years.filter(y => y.value !== null).pop();
      return el("li", {}, outlook.economyChart(r.key, ECONOMY[r.key][0], r.years, name),
        el("p", { class: "soft" }, el("strong", {}, ECONOMY[r.key][0] + (last ? " " + pct(last.value) : "")), last ? " (" + last.year + "). Landet: " + pct(last.country) + ". " : ". ", ECONOMY[r.key][1])); })),
    el("p", { class: "o-key" }, outlook.countryKey(), notes.missing.length ? el("span", {}, "– betyr at SSB mangler tall for " + name + " i " + notes.missing.join(", ")) : null),
    notes.words.length ? el("p", { class: "soft" }, notes.words.join(" ")) : null,
    el("details", {}, el("summary", { class: "not-in-note" }, "Se årene bak"),
      el("div", { class: "figures-wrap", tabindex: "0", role: "region", "aria-label": "Økonomien år for år" }, el("table", { class: "figures" },
        el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Prosent av brutto driftsinntekter"), years.map(y => el("th", { scope: "col" }, y, oldNumber(rows.flatMap(r => r.years).find(r => r.year === y && r.number_then)))))),
        el("tbody", {}, rows.flatMap(r => [["value", ECONOMY[r.key][0] + ", " + name], ["country", ECONOMY[r.key][0] + ", landet"]].map(([field, words]) =>
          el("tr", {}, el("th", { scope: "row" }, words), years.map(y => { const at = r.years.find(v => v.year === y); return el("td", {}, at ? pct(at[field]) : "–"); }))))))),
      notes.missing.length ? el("p", { class: "soft" }, "SSB har ikke tall for " + name + " i " + notes.missing.join(", ") + " i denne tabellen.") : null), ssbTables("12143"));
}

// The buildings the kommune owns: what it spends on maintenance per square metre, year by year, beside the country without Oslo, with the area and
// SSB's own total beside it: the figure per square metre falls when the area grows, also when as much is spent (issue #778). What others
// say of the whole country stands apart and names who says it. Nothing is scored: a low figure can be a new building or a year without works.
const RIF_2025 = "https://rif.no/utgave/norges_tilstand.pdf#page=14";
function buildingsOf(whole, name) {
  const years = (whole.buildings || []).slice().sort((x, y) => x.year.localeCompare(y.year)), spent = years.filter(y => y.maintenance_per_m2 !== null).pop(), owned = years.filter(y => y.owned_m2).pop();
  if (!spent) return null;
  const kr = n => n === null || n === undefined ? "–" : number(n), jumps = outlook.areaJumps(years);
  const rows = [["maintenance_per_m2", "Kroner per m² her"], ["maintenance_per_m2_without_oslo", "Kroner per m² i landet uten Oslo"], ["owned_m2", "Areal i m² her"], ["maintenance_1000_kr", "Brukt i alt her, 1000 kroner"]].filter(([field]) => years.some(y => (y[field] ?? null) !== null));
  const notes = numberNotes(whole, years, years.filter(y => y.maintenance_per_m2 === null).map(y => y.year)), gap = years.some(y => !notes.before.includes(y.year) && rows.some(([field]) => (y[field] ?? null) === null));
  return el("section", { class: "group", id: "k-bygg", tabindex: "-1" }, el("h2", { class: "small" }, "Holder dere byggene i stand?"),
    el("p", {}, "I " + spent.year + " brukte " + name + " ", outside(spent.exact.maintenance_per_m2, number(spent.maintenance_per_m2) + " kroner"), " på vedlikehold for hver kvadratmeter bygg kommunen eier.",
      spent.maintenance_per_m2_without_oslo === null ? null : " I landet uten Oslo var det " + number(spent.maintenance_per_m2_without_oslo) + " kroner."),
    owned ? el("p", {}, "Kommunen eide ", outside(owned.exact.owned_m2, number(owned.owned_m2) + " kvadratmeter"), " i " + owned.year + ": kontorer, barnehager, skoler, institusjoner, idrettsbygg og kulturbygg. Ti kroner mer per kvadratmeter er " + (owned.owned_m2 < 100000 ? number(owned.owned_m2 * 10) : millions(owned.owned_m2 / 100) + " millioner") + " kroner i året. Det siste har vi regnet ut.") : null,
    jumps.length ? el("p", {}, "Arealet kommunen har rapportert til SSB, endret seg med mer enn 25 prosent på ett år: " + jumps.map(j => "fra " + number(j.before) + " kvadratmeter i " + j.from + " til " + number(j.after) + " i " + j.to).join(", og ") + ". Da kan kroner per kvadratmeter gå opp eller ned uten at kommunen bruker mer eller mindre. Se derfor også på hva som er brukt i alt. Vi vet ikke om et av arealene er feil. Sjekk hva dere har rapportert.") : null,
    el("div", { class: "figures-wrap", tabindex: "0", role: "region", "aria-label": "Vedlikehold og areal år for år" }, el("table", { class: "figures" },
      el("caption", {}, "Vedlikehold og areal, i det enkelte årets kroner (SSB, ", outside("https://www.ssb.no/statbank/table/12051", "tabell 12051"), ", ", outside("https://www.ssb.no/statbank/table/11906", "11906"), " og ", outside("https://www.ssb.no/statbank/table/12905", "12905"), ")"),
      el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "År"), rows.map(([, words]) => el("th", { scope: "col" }, words)))),
      el("tbody", {}, years.map(y => el("tr", {}, el("th", { scope: "row" }, y.year, oldNumber(y)), rows.map(([field]) => el("td", {}, kr(y[field])))))))),
    notes.words.length ? el("p", { class: "soft" }, notes.words.join(" ")) : null,
    el("h3", { class: "small" }, "Hva fagfolk sier om hele landet"),
    el("ul", {},
      el("li", {}, "Det trengs minst 250 til 300 kroner per kvadratmeter i året til vedlikehold og utskiftinger for at byggene ikke skal forfalle mer, anslår RIF, foreningen for rådgivende ingeniører, i 2025."),
      el("li", {}, "RIF gir kommunale og fylkeskommunale bygg tilstanden 3 på en skala fra 1 til 5. Å løfte dem til 4 anslår RIF til 168 milliarder kroner.")),
    el("p", {}, outside(RIF_2025, "Les RIFs rapport «Norges tilstand 2025», side 26 (PDF)"), ". RIFs medlemmer tar selv slike oppdrag. Anslaget og tallet fra SSB måler ikke helt det samme: Utskiftinger kan være ført som investering, og da er de ikke med hos SSB."),
    el("p", {}, el("strong", {}, "Spørsmål før neste budsjett: "), "Hvilke bygg trenger dere om ti år, når tallet på barn og eldre endrer seg, og er det satt av nok til å holde dem i stand?"),
    el("p", { class: "soft" }, "Tallet sier ikke hvordan det står til med byggene i " + name + ". Ett stort arbeid kan gi et høyt tall ett år, særlig i små kommuner. Kommunen rapporterer selv arealet og utgiften til SSB. Ser arealet galt ut, er tallet per kvadratmeter også galt." + (gap ? " En strek betyr at SSB mangler tall" + (notes.before.length ? ", når det gjelder årene fra " + whole.earlier_numbers.find(c => c.how !== "new_number").changed_on.slice(0, 4) : "") + "." : "")));
}

// ROBEK, the state's register of kommuner whose budget and loans it controls (kommuneloven chapter 28): whether this kommune was in the edition
// the build has, what that asks of kommunestyret, and three figures that press the economy. A kommune is never said to be in or out without the day.
const oneDecimal = n => n.toLocaleString("nb-NO", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const figuresOf = (rows, figure) => rows.filter(r => r.figure === figure && r.value !== null).sort((a, b) => a.year.localeCompare(b.year));
const lawAt = (id, number) => id ? link("section/" + enc(id), "kommuneloven § " + number) : "kommuneloven § " + number;
const robekSource = r => el("p", { class: "soft source" }, "Kilde: ", outside(r.register_url, "Kommunal- og distriktsdepartementets liste"), ", utgaven fra " + day(r.as_of) + ". Vi leste den " + day(r.read_on) + " fra ", outside(r.read_from_url, "kopien hos " + r.read_from), ". Kommuner kan ha kommet til eller gått ut siden. Listen hos departementet er alltid den riktige.");
// When kommunestyret must have the plan: § 28-4 gives 31 December for the letters c, d and f, and 30 June for the others.
function planDeadline(grounds) {
  const late = (grounds || []).filter(g => "cdf".includes(g)).length;
  return !grounds || !grounds.length ? "Fristen er 30. juni eller 31. desember, etter hva som er grunnen til at kommunen står der." : late === grounds.length ? "Fristen er 31. desember." : late ? "Fristen er 30. juni for noen av grunnene og 31. desember for andre." : "Fristen er 30. juni.";
}
// For a kommune in the register. One outside it gets no words about that (the owner, 26 Dec 2026): null, or only its overspending when that is not
// covered. A build without the register is another case, and says so in one line: silence there would read as "not in it".
function robekPart(whole, name) {
  const r = whole.robek;
  if (!r) return el("p", { class: "soft" }, "Vi mangler listen over kommuner i ROBEK, statens register over kommuner med økonomi i ubalanse. Siden kan derfor ikke si om " + name + " står der.");
  const over = figuresOf(whole.key_figures, "uncovered_overspending"), last = over.at(-1), before = over.at(-2), interest = figuresOf(whole.key_figures, "net_interest").at(-1), used = last ? Math.max(0, -last.value) : null;
  if (!r.listed && !(used >= ROBEK_NEAR && r.limit_pct !== null)) return null;
  const people = (series, year) => (whole.population.find(p => p.group_id === "group:age:19-66" && p.series === series && (!year || p.year === year)) || {}), now = people("registered"), then = people("MMMM", "2040");
  const notice = r.notice, table = outside("https://www.ssb.no/statbank/table/12143", "SSB, tabell 12143");
  const pressure = [
    last && before && (used || before.value < 0) ? el("li", {}, el("strong", {}, "Merforbruk som ikke er dekket inn: "), oneDecimal(used) + " prosent av inntektene i " + last.year + ". Året før var det " + oneDecimal(Math.max(0, -before.value)) + ".") : null,
    interest ? el("li", {}, el("strong", {}, "Renter: "), oneDecimal(interest.value) + " prosent av inntektene i " + interest.year + ", når renteinntektene er trukket fra. Landet: " + (interest.country === null ? "–" : oneDecimal(interest.country)) + ".") : null,
    now.residents && then.residents !== undefined ? el("li", {}, el("strong", {}, "Innbyggere 19–66 år: "), number(now.residents) + " i " + now.year + ". SSB venter " + number(then.residents) + " i 2040.") : null].filter(Boolean);
  return el("section", { class: "o-sec", id: "k-robek", tabindex: "-1" }, el("h2", {}, r.listed ? name + " sto i ROBEK " + day(r.as_of) : "Merforbruk som ikke er dekket inn"),
    r.listed ? el("p", {}, "ROBEK er statens register over kommuner med økonomi i ubalanse. " + name + " var blant de " + number(r.listed_kommuner) + " kommunene på listen.") : null,
    r.listed && notice ? el("p", {}, notice.notice_publisher + " meldte fra " + day(notice.notice_dated) + ". Grunnen er ", lawAt(r.conditions_section_id, "28-1"), ", bokstav " + notice.grounds.join(" og ") + ". ", outside(notice.notice_url, "Les meldingen")) : null,
    r.listed ? [el("h3", {}, "Dette betyr det for kommunestyret"), el("ul", { class: "list" },
      el("li", {}, el("strong", {}, "Vedta en tiltaksplan "), "som bringer økonomien i balanse. " + planDeadline(notice && notice.grounds) + " (", lawAt(r.plan_section_id, "28-4"), ")"),
      el("li", {}, el("strong", {}, "Få lån godkjent. "), "Et vedtak om lån gjelder ikke før staten har godkjent det. Det samme gjelder leieavtaler som kan gi utgifter ut over de fire neste budsjettårene. (", lawAt(r.control_section_id, "28-3"), ")"),
      el("li", {}, el("strong", {}, "Regn med kontroll av budsjettet. "), "Staten kontrollerer om vedtaket om årsbudsjett er lovlig. (", lawAt(r.control_section_id, "28-3"), ")"),
      el("li", {}, el("strong", {}, "Veien ut: "), "Når grunnen er merforbruk i regnskapet, må hele merforbruket være dekket inn. (", lawAt(r.exit_section_id, "28-5"), ")"))]
      : el("p", {}, el("strong", {}, "Merforbruket var " + oneDecimal(used) + " prosent av inntektene i " + last.year + ". "), "En kommune skal inn i ROBEK, statens register over kommuner med økonomi i ubalanse, når det er større enn " + number(r.limit_pct) + " prosent. (", lawAt(r.conditions_section_id, "28-1"), ") Loven teller bare kommunekassen, og SSBs tall har med kommunens foretak. Tallet avgjør derfor ikke om kommunen skal i registeret. Loven har også andre grunner."),
    pressure.length ? [el("h3", {}, "Flere tall om økonomien"), el("ul", { class: "list" }, pressure),
      el("p", { class: "soft source" }, "Kilde: ", table, " og ", outside("https://www.ssb.no/statbank/table/14746", "tabell 14746"), " (hovedalternativet). SSBs tall for merforbruk har med kommunens foretak.")] : null,
    r.listed ? robekSource(r) : null);
}

// The state's general grant next year, after Stortinget has voted, and the ministry's own way from the proposal of October to it.
const GRANT_CHANGES = [["correction", "Rettelse av feil i regjeringens forslag"], ["per_resident", "Mer penger, likt per innbygger"], ["schools", "Høyere tilskudd per grunnskole"], ["tax_changes", "Mer tilskudd fordi skatten blir lavere"],
  ["sfo_fourth_grade", "Gratis SFO 12 timer på 4. trinn"], ["kindergarten", "Lavere foreldrebetaling i barnehagen"], ["sfo_private_schools", "Trekk for SFO ved private skoler"]];
const million = thousands => (Math.abs(thousands) < 1e5 ? oneDecimal(thousands / 1000) : number(Math.round(thousands / 1000))) + " millioner kroner";
function statePart(whole, name) {
  const g = whole.state_grants;
  if (!g) return null;
  const more = g.change >= 0, wrong = g.correction;
  const row = (words, value, head) => el("tr", {}, el("th", { scope: "row" }, head ? el("strong", {}, words) : words), el("td", {}, head ? el("strong", {}, value) : value));
  return el("section", { class: "o-sec", id: "k-stat", tabindex: "-1" }, el("h2", {}, "Pengene fra staten i " + g.year),
    el("p", {}, el("strong", {}, name + " får " + million(g.rammetilskudd) + " i rammetilskudd. "), "Det er " + million(Math.abs(g.change)) + " " + (more ? "mer" : "mindre") + " enn regjeringen foreslo i oktober. Stortinget vedtok budsjettet " + day(g.voted_on) + "."),
    el("p", {}, el("strong", {}, "Sjekk dette: "), "Er kommunens budsjett for " + g.year + " laget med tallet fra oktober (Grønt hefte)? Da er rammetilskuddet " + (more ? "for lavt" : "for høyt") + " i budsjettet."),
    wrong ? el("p", {}, "Departementet fant også en feil i forslaget. Rettelsen gir " + name + " " + number(Math.abs(wrong) * 1000) + " kroner " + (wrong > 0 ? "mer" : "mindre") + ".") : null,
    el("p", {}, "Av endringene er " + million(g.per_resident + g.schools) + " det departementet kaller styrking av frie inntekter. Resten er rettelsen og penger som følger av endringer i skatt, SFO og barnehage."),
    el("div", { class: "figures-wrap", tabindex: "0", role: "region", "aria-label": "Fra forslaget til vedtatt rammetilskudd" }, el("table", { class: "figures" },
      el("caption", {}, "Fra forslaget til vedtatt rammetilskudd for " + name + ", i 1 000 kroner"),
      el("tbody", {}, row("Forslaget i oktober", number(g.proposed)), GRANT_CHANGES.filter(([key]) => g[key]).map(([key, words]) => row(words, signed(g[key], number))), row("Rammetilskudd i " + g.year, number(g.rammetilskudd), true)))),
    el("details", {}, el("summary", {}, "Hva tallet er, og hvordan det går for alle kommunene"),
      el("p", {}, "Rammetilskudd er penger kommunen selv bestemmer over. Skatten kommer i tillegg. Penger staten deler ut i løpet av året, er ikke med."),
      wrong ? el("p", {}, "Om feilen skriver departementet: ", el("q", {}, g.correction_quote)) : null,
      el("p", {}, "For alle kommunene samlet vokser skatt og rammetilskudd med " + oneDecimal(g.growth_billion) + " milliarder kroner når prisveksten er trukket fra. Departementet regner med at " + oneDecimal(g.demography_billion) + " milliarder av det går med fordi befolkningen endrer seg. Da er " + oneDecimal(g.room_billion) + " milliarder igjen.")),
    el("p", { class: "soft source" }, "Kilde: ", outside(g.annex_url, "Vedlegg 1 til rundskriv " + g.circular), " fra Kommunal- og distriktsdepartementet, og ", outside(g.page_url, "selve rundskrivet"), ", " + day(g.dated) + "."));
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
      el("tbody", {}, first.map(row)))), ssbTables("12367", "07459", "14746"));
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
    people ? el("p", { class: "soft" }, "Barn under ett år er bare med i «Alle».") : null, money, money ? ssbTables("07459", "14746", "12367") : ssbTables("07459", "14746"));
}
// Where the kommune itself publishes its meetings, as a link and no more: case papers can name private persons, so nothing is copied here (issue #605).
function ownSources(name, sources, code) {
  const meetings = (sources || []).find(s => s.kind === "meetings"), form = () => document.getElementById("feedback-form");
  const tip = el("a", { href: "#feedback", onclick: () => { const r = form().querySelector('input[value="kilde"]'); r.checked = true; r.dispatchEvent(new Event("change", { bubbles: true })); } }, "Tips oss om en kilde fra kommunen");
  return el("section", { class: "group", id: "k-kilder", tabindex: "-1" }, el("h2", { class: "small" }, "Fra kommunen selv"),
    el("p", {}, link("kommune-lokalt/" + enc(code), "Tjenester, skjemaer og lokale forskrifter i " + name)),
    meetings ? [el("p", {}, outside(meetings.url, "Politiske møter og sakspapirer i " + name)),
        el("p", { class: "soft" }, "Et program fant lenken på ", outside(meetings.found_on, "kommunens nettsted"), " " + day(meetings.read_on) + ". ", notReviewed(), " Sakspapirene viser vi ikke, fordi de kan navngi privatpersoner.")]
      : el("p", {}, "Vi har ikke funnet hvor " + name + " legger ut møteplan og sakspapirer. Det betyr ikke at de mangler."),
    el("p", { class: "not-in-note" }, "Arbeider du i kommunen, eller kjenner du den godt? ", tip, ": sakslister, budsjett, planer, lokale forskrifter eller en side som er flyttet."));
}
// Most kommuner have no summary from AI (issue #635). The page says so first, in one line, and leads to what it does have.
const noSummary = (name, code) => el("p", { class: "soft not-in-note", id: "k-uten-ki" }, "Siden har ikke en oppsummering fra KI for " + name + " nå. Du kan ",
  link("landet", "se hvordan det står til i alle kommuner"), " eller ", link(workbenchWays.address(code), "lage en sak med tallene for kommunen"), ".");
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
  const movedOn = pageWatch();
  const at = code || (mineKommune() || {}).code;
  const [body, whole, reporting, powers] = await Promise.all([api("/service-areas/" + enc(id)), at ? api("/kommuner/" + enc(at)).catch(notThere) : null, all("/reporting-duties").catch(notThere), all("/supervision-powers").catch(notThere)]);
  if (movedOn()) return;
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

// "Samme framtid" (issue #592): the kommuner that are alike in size and face the same change in residents. What "alike" means is
// three limits that stand on the page and that the reader can move. In the order of the number; nothing is scored or sorted by a figure.
const SAME_LIMITS = { size: [1.5, [1.25, 1.5, 2, 3]], old: [10, [5, 10, 20, 30]], work: [5, [3, 5, 10, 15]] };
const sameMeasured = k => ["all", "19-66", "80+"].every(g => k.residents[g][0] && k.residents[g][1] !== null);
const sameChangeOf = (k, g) => (k.residents[g][1] / k.residents[g][0] - 1) * 100;   // per cent, from today to the last year
function sameTests(me, limits) {   // a hair's breadth for the arithmetic: a kommune exactly on the limit is inside
  const near = (g, most) => k => Math.abs(sameChangeOf(k, g) - sameChangeOf(me, g)) <= most + 1e-9;
  return { size: k => { const times = k.residents.all[0] / me.residents.all[0]; return Math.max(times, 1 / times) <= limits.size + 1e-9; }, old: near("80+", limits.old), work: near("19-66", limits.work) };
}
function sameKommuner(rows, me, limits, without) {   // without: a limit that is not asked for
  const tests = Object.entries(sameTests(me, limits)).filter(([name]) => name !== without).map(([, test]) => test);
  return rows.filter(k => k.region_code !== me.region_code && sameMeasured(k) && tests.every(test => test(k)));
}
function sameFuture(side, chosen) {
  const rows = side.data, { from, to, lines, exact } = side.page, me = rows.find(k => k.region_code === chosen.code), name = chosen.name;
  const box = (...inner) => el("section", { class: "group", id: "k-samme", tabindex: "-1" }, el("h2", { class: "small" }, "Samme framtid"), inner);
  if (!me || !sameMeasured(me)) return box(el("p", {}, "SSB har ikke alle innbyggertallene for " + name + ", så siden kan ikke finne kommuner som ligner."));
  const at = (address, code, words) => address ? outside(address.replace("{code}", code), words) : words;
  const pick = (id, label, name, words) => ({ label, node: el("select", { id }, SAME_LIMITS[name][1].map(v => el("option", { value: v, ...(v === SAME_LIMITS[name][0] ? { selected: "" } : {}) }, words(v)))) });
  const picks = { size: pick("samme-storrelse", "Størrelsen", "size", v => "inntil " + v.toLocaleString("nb-NO") + " ganger større eller mindre"),
    old: pick("samme-eldre", "Endringen i innbyggere på 80 år og eldre", "old", v => "inntil " + v + " prosentpoeng forskjell"), work: pick("samme-arbeid", "Endringen i innbyggere 19–66 år", "work", v => "inntil " + v + " prosentpoeng forskjell") };
  const service = lines.length ? el("select", { id: "samme-tjeneste" }, lines.map(l => el("option", { value: l.id, ...(l.id === "cost:omsorg-hjemme" ? { selected: "" } : {}) }, l.label))) : null;
  const says = el("p", { role: "status" }), choose = service ? el("p", {}, el("label", { for: "samme-tjeneste" }, "Vis utgiften til: "), service) : null, found = el("div", {});
  const people = (k, g) => [at((exact[g] || [])[0], k.region_code, number(k.residents[g][0])), " → ", at((exact[g] || [])[1], k.region_code, number(k.residents[g][1])), el("div", { class: "soft" }, percent(k.residents[g][0], k.residents[g][1]) || "0 %")];
  const draw = () => {
    const limits = Object.fromEntries(Object.entries(picks).map(([key, p]) => [key, Number(p.node.value)])), alike = sameKommuner(rows, me, limits);
    says.textContent = alike.length ? number(alike.length) + (alike.length === 1 ? " kommune" : " kommuner") + " er omtrent like stor" + (alike.length === 1 ? "" : "e") + " som " + name + " og får omtrent samme endring fram til " + to + ", i SSBs framskriving."
      : "Ingen kommune ligner " + name + " innenfor alle de tre grensene.";
    if (choose) choose.hidden = !alike.length;   // no table, so no service to choose
    if (!alike.length) {
      const names = { size: "størrelsen", old: "endringen i innbyggere på 80 år og eldre", work: "endringen i innbyggere 19–66 år" };
      found.replaceChildren(el("p", {}, "Så mange ligner hvis du ser bort fra én av grensene:"), el("ul", { class: "list" }, Object.keys(names).map(key => el("li", {}, "Uten grensen for " + names[key] + ": " + number(sameKommuner(rows, me, limits, key).length)))));
      return;
    }
    const line = service ? lines.find(l => l.id === service.value) : null, heads = ["Kommune", "Innbyggere " + from, "80 år og eldre, " + from + " → " + to, "19–66 år, " + from + " → " + to, ...(line ? ["Netto utgift " + line.year, line.group_id ? "Per innbygger " + groupWords(line.group_id) : "Per innbygger"] : [])];
    const row = k => { const spent = line ? k.spending[line.id] || [null, null] : null;
      const cells = [at((exact.all || [])[0], k.region_code, number(k.residents.all[0])), people(k, "80+"), people(k, "19-66"),
        ...(line ? [spent[0] === null ? "–" : at(line.exact.net, k.region_code, kroner(spent[0])), spent[1] === null ? "–" : [number(Math.round(spent[1])) + " kr"]] : [])];
      return el("tr", {}, el("th", { scope: "row" }, k === me ? el("strong", {}, k.region_name) : link("kommune/" + enc(k.region_code), k.region_name)), cells.map((c, i) => el("td", { class: "num", "data-head": heads[i + 1] }, c))); };
    found.replaceChildren(el("div", { class: "datatable" }, el("table", { class: "rows plain" },
      el("caption", {}, name + " først, så de andre etter kommunenummer." + (line ? " Utgiften gjelder " + line.label[0].toLowerCase() + line.label.slice(1) + "." : "") + " Trykk på et tall med strek under for å se det hos SSB."),
      el("thead", {}, el("tr", {}, heads.map((h, i) => el("th", { scope: "col", class: i ? "num" : null }, h)))), el("tbody", {}, [me, ...alike].map(row)))),
      ...(line && line.planning_group ? [planningNote(line.group_id)] : []));   // said beside every figure for such a group (issue #221)
  };
  for (const p of [...Object.values(picks), service ? { node: service } : null].filter(Boolean)) p.node.addEventListener("change", draw);
  draw();
  return box(says, choose, found,
    el("p", {}, "Dette er ingen rangering. Ulik utgift er verken sløsing eller bedre tjenester: Behov, avstander, lønn og måten regnskapet føres på, spiller også inn. Spør heller hva de andre gjør."),
    el("details", { class: "servicegroup" }, el("summary", {}, "Hva betyr «samme»? Endre grensene"),
      el("p", {}, "To kommuner er like her når de er innenfor alle de tre grensene under. Grensene er prosjektets valg, ikke SSBs. Andre grenser gir andre kommuner."),
      Object.values(picks).map(p => el("p", {}, el("label", { for: p.node.id }, p.label + ": "), p.node)),
      el("ul", { class: "list" }, el("li", {}, "Innbyggerne i " + from + " er registrert hos SSB. Tallene for " + to + " er SSBs hovedalternativ. De er usikre, og mest for små kommuner."),
        el("li", {}, "Inntekt, avstander og hvor sentral kommunen er, er ikke med."),
        el("li", {}, "Netto utgift er fra regnskapet hos SSB og gjelder alle som får tjenesten. Beløpet per innbygger har prosjektet regnet ut: utgiften delt på innbyggerne i aldersgruppen."))));
}
