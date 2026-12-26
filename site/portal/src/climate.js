// ---- the climate a kommune is to plan for, as Norsk klimaservicesenter computes it (issue #636) -----
// The figures are computed with models for one scenario with high emissions. They are neither measured nor a forecast for a year, and the
// text says so beside them. The sentences are those the build ties to the subject; which ones is an AI's reading, not reviewed.
const CLIMATE_FIRST = ["climate-rain-allowance", "climate-flood-allowance", "climate-storm-surge-200"];   // what a plan or a pipe is dimensioned for
const climateValue = (m, f) => f.value === null ? f.text || f.mark : number(f.value) + (m.unit ? " " + m.unit : "");
const climatePeriod = f => f.period.replace(/^(\d{4})-(\d{4})$/, "$1–$2");
function climateOf(outlook, name, provenance) {
  const all = (outlook || []).filter(m => m.topic === "climate"), last = id => { const m = all.find(x => x.id === id); return m ? givenOf(m) : null; };
  const warmer = last("climate-temperature"), wetter = last("climate-precipitation"), sea = last("climate-sea-level");
  if (!warmer || !wetter) return null;
  const read = (provenance || []).find(p => p.source === "klimaservicesenter" && p.retrieved_at);
  const first = CLIMATE_FIRST.map(id => all.find(m => m.id === id)).filter(Boolean), ties = all.flatMap(m => m.ties), page = m => outside(givenOf(m).url || m.page, "Se klimaprofilen");
  const row = m => el("tr", {}, el("th", { scope: "row" }, m.label, m.note ? el("div", { class: "soft" }, m.note) : null),
    el("td", { "data-head": "Tallet" }, m.figures.map(f => el("div", {}, el("strong", {}, climateValue(m, f)), " ", el("span", { class: "soft" }, climatePeriod(f))))), el("td", { "data-head": "Kilde" }, page(m)));
  return el("section", { class: "o-sec", id: "k-klima", tabindex: "-1" }, el("h2", {}, "Hvilket klima skal dere planlegge for?"),
    el("p", { class: "lead" }, el("strong", {}, "Mot slutten av århundret kan det bli " + number(warmer.value) + " grader varmere i " + name + ", og falle " + number(wetter.value) + " prosent mer nedbør i året."),
      sea ? " Havet kan stige " + number(sea.value) + " centimeter fram mot 2100, men det er svært usikkert hvor mye." : null, " Tallene er beregnet for høye utslipp i verden."),
    ties.length ? [el("p", {}, "Dette skal kommunen gjøre med det. KI har valgt ut setningene. ", notReviewed()), el("ul", { class: "ready" }, ties.map(t => el("li", {}, el("p", {}, sentenceOf(t)))))] : null,
    el("h3", {}, "Tallene dere trenger når dere planlegger"),
    el("ul", { class: "ready" }, first.map(m => el("li", {}, el("h3", {}, m.label), el("p", {}, el("strong", {}, climateValue(m, givenOf(m))), ". ", m.note, " ", page(m))))),
    el("p", { class: "soft" }, "Tallene er fra ", outside(all[all.length - 1].page, "Norsk klimaservicesenter"), read ? ", hentet " + day(read.retrieved_at) : null, ". De er regnet ut med klimamodeller. De er ikke målt, og de sier ikke hvordan været blir et bestemt år. I en enkelt sak kan dere trenge mer kunnskap om stedet."),
    el("details", { class: "servicegroup" }, el("summary", {}, "Alle klimatallene (" + number(all.length) + ")"),
      el("div", { class: "datatable" }, el("table", { class: "rows plain" }, el("thead", {}, el("tr", {}, ["Hva tallet viser", "Tallet", "Kilde"].map(h => el("th", { scope: "col" }, h)))), el("tbody", {}, all.map(row))))));
}
