// ---- how people in the kommune are doing, from Helsedirektoratet's open statistics -------------------------------------------------
// The page says first where the kommune's figure is at least a fifth away from the country's, on the side that asks for a closer look, and
// then what the kommunestyre has to decide with it. The fifth, and the side to look at, are this project's choices and the page says so. No score, and no kommune is ranked.
const FIFTH = 0.2, SURVEY_YEARS = 3;   // a survey older than this beside the country's latest is shown in the table, and is not something to act on
const withValue = m => m.figures.filter(f => f.value !== null), lastYear = period => { const [n] = String(period).match(/\d+$/); return Number(n.length < 4 ? "20" + n : n); };   // "2023/24-2025/26" ends in 2026
const inCountry = (m, period) => { const at = m.country.find(c => c[0] === period); return at ? at[1] : null; };
const newestGap = m => { const last = m.figures[m.figures.length - 1]; return last.value === null && withValue(m).length ? last : null; };   // a newer period without a figure
// How far the latest figure is from the country's in the same period: above zero on the side that asks for a closer look.
function apart(m) {
  const now = withValue(m).pop(), land = now ? inCountry(m, now.period) : null;
  if (!land || lastYear(m.country[m.country.length - 1][0]) - lastYear(now.period) > SURVEY_YEARS) return null;
  return (now.value - land) / land * (m.attention === "lower" ? -1 : 1);
}
const amount = (m, n) => n.toLocaleString("nb-NO", { maximumFractionDigits: 1 }) + (m.unit === "prosent" ? " prosent" : " " + m.unit);
function healthOf(outlook, name) {
  const all = (outlook || []).filter(m => m.topic === "health");
  if (!all.length) return null;
  const known = all.filter(m => apart(m) !== null), look = known.filter(m => apart(m) >= FIFTH).sort((a, b) => apart(b) - apart(a)), others = known.filter(m => apart(m) <= -FIFTH);
  const [overview, strategy] = ["5", "6"].map(n => all.flatMap(m => m.ties).find(t => t.kind === "law" && t.section_number === n));
  const side = m => { const now = withValue(m).pop(); return now.value > inCountry(m, now.period) ? "høyere" : "lavere"; };
  const item = m => { const had = withValue(m), now = had[had.length - 1], [first] = had;
    return el("li", {}, el("h3", {}, m.label), el("p", {}, name + ": ", el("strong", {}, amount(m, now.value)), " (" + now.period + "), " + side(m) + " enn landet (" + amount(m, inCountry(m, now.period)) + ").",
      had.length > 2 ? " I " + first.period + " var tallet " + amount(m, first.value) + " hos dere." : null, " ", outside(m.page, "Åpne hos kilden"), " og velg kommunen der.")); };
  const row = m => { const now = withValue(m).pop();
    return el("tr", {}, el("th", { scope: "row" }, outside(m.page, m.label), el("div", { class: "soft" }, m.asked + "."), el("div", { class: "soft" }, m.note)),
      el("td", { "data-head": name }, now ? [amount(m, now.value), el("div", { class: "soft" }, now.period), newestGap(m) ? el("div", { class: "soft" }, newestGap(m).period + ": " + newestGap(m).mark) : null] : m.figures[m.figures.length - 1].mark), el("td", { "data-head": "Landet" }, now && inCountry(m, now.period) !== null ? amount(m, inCountry(m, now.period)) : "–")); };
  const lead = look.length ? [el("strong", {}, look.length === 1 ? "Ett tall bør dere se nærmere på." : number(look.length) + " tall bør dere se nærmere på."), " Der ligger " + name + " minst en femtedel fra landet. Hvilken side vi ser etter, er vår vurdering, ikke Helsedirektoratets."]
    : known.length ? [el("strong", {}, "Ingen av tallene vi har, ligger en femtedel eller mer fra landet på den siden vi ser etter."), " Hvilken side det er, er vår vurdering, ikke Helsedirektoratets. Det kan likevel være store forskjeller innad i kommunen."]
    : [el("strong", {}, "Det finnes for få tall om " + name + " her til å si noe."), " Bruk det kommunens egne tjenester vet."];
  return el("section", { class: "o-sec", id: "k-folkehelse", tabindex: "-1" }, el("h2", {}, "Hvordan har folk det?"), el("p", { class: "lead" }, lead),
    look.length ? el("ul", { class: "ready" }, look.map(item)) : null,
    others.length ? el("p", {}, el("strong", {}, "Disse tallene ligger minst en femtedel fra landet på den andre siden: "), others.map(m => m.label.toLowerCase() + " (" + side(m) + ")").join(", ") + ".") : null,
    overview && strategy ? [el("h3", { class: "small" }, "Hva dere må bestemme"),
      el("p", {}, "Kommunen skal ha en skriftlig oversikt over folkehelsen, og den skal ligge til grunn når kommunestyret vedtar planstrategien etter valget i 2027. Tallene her er en start. Årsakene og tiltakene må dere finne selv."),
      el("ul", {}, [overview, strategy].map(t => el("li", {}, sentenceOf(t)))), el("p", { class: "soft" }, "KI har koblet tallene til paragrafene. ", notReviewed())] : null,
    el("details", { class: "servicegroup" }, el("summary", {}, "Alle tallene (" + number(all.length) + ")"),
      el("div", { class: "datatable" }, el("table", { class: "rows plain" }, el("thead", {}, el("tr", {}, ["Hva som er målt", name, "Landet"].map(h => el("th", { scope: "col" }, h)))), el("tbody", {}, all.map(row))))),
    el("p", { class: "soft" }, "Tallene er fra Helsedirektoratets folkehelsestatistikk. Vi har valgt åtte tall kommunens tjenester kan gjøre noe med, og satt grensen på en femtedel. Vi ser etter tall som er høyere enn landet, men lavere for steder å møtes og for vaksine. Et tall sier ikke hvorfor det er slik, og ikke om tjenestene er gode eller dårlige. Små kommuner har få innbyggere bak hvert tall, og da kan det svinge mye."));
}
