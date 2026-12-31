// ---- where nature can do harm in a kommune: NVE's warnings and SSB's buildings on exposed ground (issue #636) -----
// Two traps the text says each time: a warning is not an event, and "not mapped" is not safe. The figures are counts for this kommune alone and
// are not set against other kommuner. The sentences of law and NVE's own are those the build ties to a figure; which ones is an AI's reading.
const hazardValue = m => givenOf(m).value === null ? givenOf(m).mark : number(givenOf(m).value) + " " + (givenOf(m).value === 1 ? { dager: "dag", bygninger: "bygning", tillatelser: "tillatelse" }[m.unit] || m.unit : m.unit);
// What somebody registered as having happened: slides at NVE, and what the fire service turned out to at DSB. A 0 is "nobody registered it", and the text says so.
function happenedOf(measures, name, source, sentences) {
  const of = id => measures.find(m => m.id === id), slides = of("nve-skredhendelser"), nature = of("dsb-bris-naturhendelser"), fires = of("dsb-bris-utmarksbranner");
  if (!slides || !nature || !fires) return null;
  const years = m => givenOf(m).period.replace(/^(\d{4}).*\/(\d{4}).*$/, "$1–$2"), known = m => givenOf(m).value !== null, times = n => number(n) + (n === 1 ? " gang" : " ganger");
  const line = (m, ...text) => el("li", {}, known(m) ? text : [m.label + ": " + givenOf(m).mark.replace(/\.$/, "") + "."], " ", source(m));
  return [el("h3", {}, "Hva har skjedd før?"), el("ul", {},
    line(slides, el("strong", {}, number(givenOf(slides).value) + " skred"), " er registrert i " + name + " i årene " + years(slides) + ". Ifølge NVE har Statens vegvesen registrert de fleste, så skred ved vei kommer lettere med."),
    line(nature, "Brannvesenet rykket ut ", el("strong", {}, times(givenOf(nature).value)), " til storm, flom, skred og annet i naturen i årene " + years(nature) + "."),
    line(fires, "Brannvesenet rykket ut ", el("strong", {}, times(givenOf(fires).value)), " til brann i skog, utmark, gress eller innmark i de samme årene.")),
  el("p", {}, "Null betyr at ingen har registrert noe, ikke at ingenting har skjedd. Hold dette opp mot risikoanalysen deres: Er det som har skjedd, med der?"), sentences(slides)];
}
function hazardOf(outlook, name, code) {
  const hazards = (outlook || []).filter(m => m.topic === "hazard"), happened = hazards.filter(m => m.basis === "registered"), all = [...hazards.filter(m => m.basis !== "registered"), ...happened], of = id => all.find(m => m.id === id), count = id => { const m = of(id); return m ? givenOf(m).value : null; };
  const flood = of("nve-flood-warning-days"), slide = of("nve-landslide-warning-days"), zone = of("ssb-flood-zone-buildings"), permits = of("ssb-permits-in-hazard-zone"), clay = of("ssb-quick-clay-high-buildings"), surge = of("ssb-storm-surge-2100-buildings");
  if (!flood || !slide || !zone || !permits) return null;
  const years = givenOf(flood).period.replace(/^(\d{4}).*\/(\d{4}).*$/, "$1–$2"), wide = count("ssb-flood-area-buildings"), high = [["flom", count("nve-flood-warning-days-high")], ["skred", count("nve-landslide-warning-days-high")]].filter(([, n]) => n);
  const source = (m, words) => outside(givenOf(m).url || m.page, words || (m.basis === "warnings" ? "Varslene som gjelder nå, hos NVE" : "Se tallet hos " + (m.id.startsWith("nve") ? "NVE" : m.id.startsWith("dsb") ? "DSB" : "SSB"))), unmapped = givenOf(zone).value === null, sentences = m => m.ties.length ? el("p", {}, m.ties.map(t => [sentenceOf(t), " "])) : null;
  const item = (head, m, ...text) => el("li", {}, el("h3", {}, head), el("p", {}, text, " ", source(m)), sentences(m.id === "ssb-flood-area-buildings" ? zone : m));
  const look = [
    unmapped && wide ? item("Flomfaren er kanskje ikke kartlagt i detalj", of("ssb-flood-area-buildings"), "SSB har ", source(zone, "ingen bygninger eller veier i kartlagte flomsoner"), " i kommunen. Det betyr ikke at det er trygt. Et grovt kart viser at flom kan være en fare for ", el("strong", {}, hazardValue(of("ssb-flood-area-buildings"))), ".")
      : count(zone.id) ? item(hazardValue(zone) + " i kartlagt flomsone", zone, "En flom som i snitt kommer hvert 200. år, kan nå dem, med klimaet som er ventet i 2100. Finn ut hvilke som ikke er sikret.") : null,
    count(permits.id) ? item(hazardValue(permits) + " til å bygge i faresone de siste fire årene", permits, "Tallet sier ikke om bygningene er sikret, eller om sonen var kjent da. Gå gjennom sakene.") : null,
    clay && count(clay.id) ? item(hazardValue(clay) + " i kvikkleiresone med høy faregrad", clay, "Her kan det gå et større skred. Finn ut om sonene er undersøkt nærmere, og om noe må sikres.") : null,
    surge && count(surge.id) ? item(hazardValue(surge) + " som stormflo kan nå i 2100", surge, "Det gjelder en stormflo som i snitt kommer hvert 200. år, med havnivået som er ventet da. Garasjer og naust er med. Bølger er ikke med.") : null].filter(Boolean);
  const row = m => el("tr", {}, el("th", { scope: "row" }, m.label, m.note ? el("div", { class: "soft" }, m.note) : null), el("td", { "data-head": name }, givenOf(m).value === null ? hazardValue(m) : el("strong", {}, hazardValue(m))),
    el("td", { "data-head": "Hele landet" }, m.country.length ? number(m.country[m.country.length - 1][1]) : "–"), el("td", { "data-head": "Kilde" }, source(m)));
  return el("section", { class: "o-sec", id: "k-naturfare", tabindex: "-1" }, el("h2", {}, "Hvor kan naturen gjøre skade?"),
    el("p", { class: "lead" }, el("strong", {}, "NVE varslet om flom " + hazardValue(flood) + " og om jordskred, flomskred og sørpeskred " + hazardValue(slide) + " i " + name + " i årene " + years + "."),
      high.length ? " På de to høyeste nivåene, oransje og rødt, var det " + high.map(([what, n]) => number(n) + (n === 1 ? " dag" : " dager") + " med varsel om " + what).join(" og ") + "." : " Ingen av varslene var på de to høyeste nivåene, oransje og rødt.",
      " Et varsel gjelder ofte et større område, og det sier ikke at noe skjedde."),
    el("p", { class: "soft" }, "KI har valgt ut hva dere bør se på, og koblet tallene til paragrafene og til rådene fra NVE. ", notReviewed()), sentences(flood),
    look.length ? [el("h3", {}, "Dette bør dere se nærmere på"), el("ul", { class: "ready" }, look)] : null,
    happenedOf(happened, name, source, sentences),
    el("p", {}, el("a", { href: "#farekart/" + enc(code) }, "Se skoler og sykehjem i faresoner på kartet")),
    el("p", { class: "soft" }, "Vi har talt dagene i ", outside("https://api.nve.no/doc/flomvarsling/", "NVEs åpne liste over varsler"), ". Tallene på bygninger er fra SSB, som har lagt kartene fra NVE og Kartverket over registeret for bygninger. Garasjer og uthus er med."),
    el("details", { class: "servicegroup" }, el("summary", {}, "Alle tallene om naturfare (" + number(all.length) + ")"),
      el("div", { class: "datatable" }, el("table", { class: "rows plain" }, el("thead", {}, el("tr", {}, ["Hva tallet viser", name, "Hele landet", "Kilde"].map(h => el("th", { scope: "col" }, h)))), el("tbody", {}, all.map(row))))));
}
