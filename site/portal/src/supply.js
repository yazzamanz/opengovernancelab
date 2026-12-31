// ---- how drinking water, mobile networks and broadband reach the people of a kommune (issue #636) -----
// Two traps the text says each time: coverage does not mean that the network works when the power is out, and too little data from a waterworks is
// not a fault in the water. A share is of those who get water from a waterworks with at least 50 users; people with their own well are not in it.
const supplyValue = m => givenOf(m).value === null ? givenOf(m).mark : number(givenOf(m).value) + " %";
function supplyOf(outlook, name) {
  const all = (outlook || []).filter(m => m.topic === "supply"), of = id => all.find(m => m.id === id), share = id => { const m = of(id); return m ? givenOf(m).value : null; };
  const steady = of("fhi-water-steady"), cut = of("fhi-water-interrupted"), clean = of("fhi-water-clean"), area = of("nkom-mobile-area"), fast = of("nkom-fast-homes");
  if (!steady || !cut || !clean || !area || !fast) return null;
  const rest = (...parts) => parts.includes(null) ? 0 : Math.round((100 - parts.reduce((n, v) => n + v, 0)) * 10) / 10;   // what is left of the whole; under 1 per cent is not named as something to look at
  const source = m => outside(m.page, m.id.startsWith("fhi") ? "Se tallet hos Helsedirektoratet" : "Last ned tallene fra Nkom"), sentences = m => m.ties.length ? el("p", {}, m.ties.map(t => [sentenceOf(t), " "])) : null;
  const item = (head, m, text, more) => el("li", {}, el("h3", {}, head), el("p", {}, text, " ", source(m)), more || null);
  const silent = rest(share(steady.id), share(cut.id)), unsure = rest(share(clean.id)), dark = rest(share(area.id)), slow = rest(share(fast.id)), year = givenOf(steady).period;
  const look = [
    share(cut.id) >= 1 ? item(number(share(cut.id)) + " % får vann fra et vannverk med lange avbrudd", cut, "Vannet var borte uten varsel i mer enn 30 minutter i " + year + ", i snitt per bruker. Det betyr ikke at alle mistet vannet. Spør vannverket hva som skjedde, og hva som er gjort.") : null,
    share(steady.id) === null ? item("Vi vet ikke hvor stabil vannforsyningen er", steady, supplyValue(steady) + ". Be vannverkene om tall på avbrudd.")
      : silent >= 1 ? item("For " + number(silent) + " % vet vi ikke hvor stabil vannforsyningen er", steady, "Vannverket deres har gitt for lite data. Be om tall på avbrudd.") : null,
    share(clean.id) === null ? item("Vi vet ikke om vannprøvene viser trygt vann", clean, supplyValue(clean) + ". Be vannverkene om svarene på prøvene.")
      : unsure >= 1 ? item("For " + number(unsure) + " % viser ikke prøvene at vannet er trygt", clean, "Enten hadde for mange prøver funn av tarmbakterien E. coli, eller så tok vannverket for få prøver eller ga for lite data. Tallet sier ikke hvilken av delene det er. Spør vannverket.") : null,
    dark >= 1 ? item(number(dark) + " % av arealet er uten mobildekning ute", area, "Finn ut om det gjelder steder der folk ferdes, og hvordan de får hjelp der.") : null,
    slow >= 1 ? item(number(slow) + " % av husstandene kan ikke få raskt internett", fast, "Raskt betyr her minst 100 Mbit/s. Mobil og satellitt er ikke regnet med.") : null].filter(Boolean);
  const row = m => el("tr", {}, el("th", { scope: "row" }, m.label, m.note ? el("div", { class: "soft" }, m.note) : null), el("td", { "data-head": name }, givenOf(m).value === null ? supplyValue(m) : el("strong", {}, supplyValue(m)), " (" + givenOf(m).period + ")"),
    el("td", { "data-head": "Hele landet" }, m.country.length ? number(m.country[m.country.length - 1][1]) + " %" : "–"), el("td", { "data-head": "Kilde" }, source(m)));
  return el("section", { class: "o-sec", id: "k-vann-og-nett", tabindex: "-1" }, el("h2", {}, "Når vannet og nettet fram til alle?"),
    el("p", { class: "lead" }, share(steady.id) === null ? el("strong", {}, "Det finnes ikke nok tall til å si hvor stabil vannforsyningen er i " + name + ".") : el("strong", {}, number(share(steady.id)) + " % av dem som får vann fra vannverk i " + name + ", hadde stabil vannforsyning i " + year + "."),
      steady.country.length ? " I hele landet var det " + number(steady.country[steady.country.length - 1][1]) + " %." : "", " Mobilnettet dekker " + number(share(area.id)) + " % av arealet ute."),
    el("p", { class: "soft" }, "KI har valgt ut hva dere bør se på, og koblet tallene til forskriften og til det Nkom skriver. ", notReviewed()),
    look.length ? [el("h3", {}, "Dette bør dere se nærmere på"), el("ul", { class: "ready" }, look)] : null,
    el("h3", {}, "Hvem har ansvaret for vannet?"), sentences(steady),
    el("h3", {}, "Virker mobilen når strømmen går?"), el("p", {}, "Tallene om dekning svarer ikke på det."), sentences(area), el("p", {}, outside(area.ties.length ? area.ties[0].url : area.page, area.ties.length ? "Se hos Nkom om kommunen er med i ordningen" : "Se dekningen hos Nkom")),
    el("p", { class: "soft" }, "Tallene om vann bygger på det vannverkene har meldt inn, og gjelder vannverk med minst 50 brukere. De som har egen brønn, er ikke med. Dekningen er regnet ut av Nkom etter opplysninger fra teleselskapene."),
    el("details", { class: "servicegroup" }, el("summary", {}, "Alle tallene om vann, mobil og internett (" + number(all.length) + ")"),
      el("div", { class: "datatable" }, el("table", { class: "rows plain" }, el("thead", {}, el("tr", {}, ["Hva tallet viser", name, "Hele landet", "Kilde"].map(h => el("th", { scope: "col" }, h)))), el("tbody", {}, all.map(row))))));
}
