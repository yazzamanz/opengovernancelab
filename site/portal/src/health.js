// ---- how people in the kommune are doing, from Helsedirektoratet's open statistics -------------------------------------------------
// The page says first where the kommune's figure is at least a fifth away from the country's, on the side that asks for a closer look, and
// then what the kommunestyre has to decide with it. The fifth is this project's limit and the page says so. No score, and no kommune is ranked.
const FIFTH = 0.2, SURVEY_YEARS = 3;   // a survey older than this beside the country's latest is shown in the table, and is not something to act on
const withValue = m => m.figures.filter(f => f.value !== null), lastYear = period => Number(String(period).slice(-4));
const inCountry = (m, period) => { const at = m.country.find(c => c[0] === period); return at ? at[1] : null; };
// How far the latest figure is from the country's in the same period: above zero on the side that asks for a closer look.
function apart(m) {
  const now = withValue(m).pop(), land = now ? inCountry(m, now.period) : null;
  if (!land || lastYear(m.country[m.country.length - 1][0]) - lastYear(now.period) > SURVEY_YEARS) return null;
  return (now.value - land) / land * (m.attention === "lower" ? -1 : 1);
}
// One question to bring to those who know the field. It is a question, not a finding. AI wrote them, and the page says so before the first (AGENTS.md rule 4).
const ASKED_BY = { generated_by: { model: "Claude Opus", version: "5.6" }, drafted: "2026-12-25" };
const ASK_HEALTH = {
  "fh-low-income-children": "Når alle barn i kommunen de tilbudene dere har for familier med lite penger, også fritid og ferie?",
  "fh-bullying": "Hva gjør skolene med lavest tall annerledes, og kan de andre skolene ta det i bruk?",
  "fh-loneliness": "Hvor møtes ungdom som ikke driver med idrett, og hvem oppdager dem som blir gående alene?",
  "fh-meeting-places": "Kan skoler, bibliotek eller andre bygg dere allerede eier, åpnes for ungdom om kvelden?",
  "fh-mental-health-young": "Får unge hjelp tidlig hos helsesykepleier, eller må de vente til de trenger lege?",
  "fh-neet": "Vet dere hvem de unge er, og har Nav, skolen og helsetjenesten én felles plan for hver av dem?",
  "fh-flu-vaccine": "Blir alle eldre invitert, og kan hjemmetjenesten ta med vaksinen til dem som ikke kommer seg ut?",
  "fh-living-alone-75": "Hvem ser til dem som bor alene, og hvor mange kan bo hjemme lenger med trygghetsteknologi eller en bolig nær andre?",
};
const amount = (m, n) => n.toLocaleString("nb-NO", { maximumFractionDigits: 1 }) + (m.unit === "prosent" ? " prosent" : " " + m.unit);
function healthOf(outlook, name) {
  const all = (outlook || []).filter(m => m.topic === "health");
  if (!all.length) return null;
  const known = all.filter(m => apart(m) !== null), look = known.filter(m => apart(m) >= FIFTH).sort((a, b) => apart(b) - apart(a)), lighter = known.filter(m => apart(m) <= -FIFTH);
  const [overview, strategy] = ["5", "6"].map(n => all.flatMap(m => m.ties).find(t => t.kind === "law" && t.section_number === n));
  const item = m => { const had = withValue(m), now = had[had.length - 1], [first] = had;
    return el("li", {}, el("h3", {}, m.label), el("p", {}, name + ": ", el("strong", {}, amount(m, now.value)), " (" + now.period + "). Landet: " + amount(m, inCountry(m, now.period)) + ".",
      had.length > 2 ? " I " + first.period + " var tallet " + amount(m, first.value) + " hos dere." : null, " ", outside(m.page, "Åpne hos kilden"), " og velg kommunen der."),
      el("p", {}, kiTag("forslag"), " Spør: ", ASK_HEALTH[m.id])); };
  const row = m => { const now = withValue(m).pop();
    return el("tr", {}, el("th", { scope: "row" }, outside(m.page, m.label), el("div", { class: "soft" }, m.asked + "."), el("div", { class: "soft" }, m.note)),
      el("td", { "data-head": name }, now ? [amount(m, now.value), el("div", { class: "soft" }, now.period)] : m.figures[m.figures.length - 1].mark), el("td", { "data-head": "Landet" }, now && inCountry(m, now.period) !== null ? amount(m, inCountry(m, now.period)) : "–")); };
  const lead = look.length ? [el("strong", {}, look.length === 1 ? "Ett tall bør dere se nærmere på." : number(look.length) + " tall bør dere se nærmere på."), " Der ligger " + name + " minst en femtedel fra landet, på den siden som bør følges opp."]
    : known.length ? [el("strong", {}, "Ingen av tallene vi har, ligger en femtedel eller mer på den tunge siden av landet."), " Det kan likevel være store forskjeller innad i kommunen."]
    : [el("strong", {}, "Det finnes for få tall om " + name + " her til å si noe."), " Bruk det kommunens egne tjenester vet."];
  return el("section", { class: "o-sec", id: "k-folkehelse", tabindex: "-1" }, el("h2", {}, "Hvordan har folk det?"), el("p", { class: "lead" }, lead),
    look.length ? [el("p", { class: "soft" }, "Spørsmålene under er forslag fra KI (" + aiWrote([ASKED_BY]) + "). ", notReviewed()), el("ul", { class: "ready" }, look.map(item))] : null,
    lighter.length ? el("p", {}, el("strong", {}, "Her ligger dere minst en femtedel på den andre siden: "), lighter.map(m => m.label.toLowerCase()).join(", ") + ". Det kan være godt nytt. For hjelp og tjenester kan et lavt tall også bety at noen ikke får det de trenger.") : null,
    overview && strategy ? [el("h3", { class: "small" }, "Hva dere må bestemme"),
      el("p", {}, "Kommunen skal ha en skriftlig oversikt over folkehelsen, og den skal ligge til grunn når kommunestyret vedtar planstrategien etter valget i 2027. Tallene her er en start. Årsakene og tiltakene må dere finne selv."),
      el("ul", {}, [overview, strategy].map(t => el("li", {}, sentenceOf(t)))), el("p", { class: "soft" }, "KI har koblet tallene til paragrafene. ", notReviewed())] : null,
    el("details", { class: "servicegroup" }, el("summary", {}, "Alle tallene (" + number(all.length) + ")"),
      el("div", { class: "datatable" }, el("table", { class: "rows plain" }, el("thead", {}, el("tr", {}, ["Hva som er målt", name, "Landet"].map(h => el("th", { scope: "col" }, h)))), el("tbody", {}, all.map(row))))),
    el("p", { class: "soft" }, "Tallene er fra Helsedirektoratets folkehelsestatistikk. Vi har valgt åtte tall kommunens tjenester kan gjøre noe med, og satt grensen på en femtedel. Et tall sier ikke hvorfor det er slik, og ikke om tjenestene er gode eller dårlige. Små kommuner har få innbyggere bak hvert tall, og da kan det svinge mye."));
}
