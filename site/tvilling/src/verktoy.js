/* ---- The way to the tools on the portal's other pages (#1264): the workbenches where a reader writes a note, an answer or a plan, and the pages for a whole law and
   the whole country. Each surface shows the ones that belong to it, and the rest stand under "Alle verktøy". The addresses are the portal's own, and stay in the same build. ---- */
const old = (at) => new URL("../#" + at, location.href).href,
  TOOL = {
    kommunesak: ["arbeidsbenk", "Lag en sak for kommunen"],
    motet: ["arbeidsbenk/motet", "Sjekk en sak før møtet"],
    jurist: ["arbeidsbenk/jurist", "Gå gjennom pliktene i en lov"],
    departement: ["arbeidsbenk/departement", "Lag et oppdrag til en etat"],
    paragraf: ["arbeidsbenk/paragraf", "Utred en regelendring"],
    stortinget: ["arbeidsbenk/stortinget", "Lag et bakgrunnsnotat"],
    skjema: ["arbeidsbenk/skjema", "Finn skjemaene til etaten din"],
    bedrift: ["arbeidsbenk/bedrift", "Lag en plan for rapporteringen"],
    naering: ["arbeidsbenk/naering", "Lag et kundevarsel om en endring"],
    innbygger: ["arbeidsbenk/innbygger", "Få hjelp til et spørsmål eller en klage"],
    horing: ["arbeidsbenk/horing", "Svar på en høring"],
    konsekvens: ["konsekvens", "Se hvem som berøres hvis en paragraf endres"],
    landet: ["landet", "Kravene til kommunene i hele landet"],
  },
  TOOLS = {
    tvillingen: ["innbygger", "konsekvens", "landet", "stortinget"],
    landet: ["landet", "stortinget", "horing"],
    borgerreisen: ["innbygger", "horing", "paragraf"],
    forbedring: ["innbygger", "horing", "paragraf"],
    prototyper: ["innbygger", "horing", "paragraf"],
    lover: ["konsekvens", "jurist", "paragraf"],
    lovendringer: ["horing", "naering", "stortinget"],
    stortinget: ["stortinget", "horing"],
    feil: ["paragraf", "konsekvens"],
    forenkling: ["paragraf", "konsekvens", "departement"],
    lovlab: ["paragraf", "konsekvens"],
    tjenester: ["innbygger", "jurist"],
    skjemaer: ["skjema", "bedrift", "naering"],
    losninger: ["kommunesak", "skjema"],
    departement: ["departement", "paragraf", "horing"],
    kommune: ["kommunesak", "motet", "jurist", "landet"],
    min: ["kommunesak", "motet", "jurist", "landet"],
    simnorge: ["landet", "kommunesak"],
  };
/* The portal's pages for each area of work, by the names they have there */
const AREA = {
  kommuneleder: "Kommunalledelse",
  folkevalgt: "Kommunalpolitikk",
  jurist: "Juss og internkontroll",
  storting: "Stortingspolitikk",
  departement: "Statlig styring",
  utreder: "Regelutvikling",
  skjemaeier: "Skjemaforvaltning",
  bedrift: "Bedriftsledelse",
  naering: "Næringsrådgivning",
  innbygger: "Rettigheter og tjenester",
  horingsinstans: "Demokrati og medbestemmelse",
};
/* The kommune the reader has locked goes with them, where the tool is about one */
function toolLink(k) {
  const [at, w] = TOOL[k];
  return out(old(at + (store.lock && (k === "kommunesak" || k === "motet") ? "/" + store.lock : "")), w);
}
/* How many hearings are open: the portal's own list, and the portal's own rule for what is open (hearings.js), so the two pages say the same (issue #1327).
   A ministry's deadline is a day, and it is open until that day is over in Norway. */
function openHearings(d, now = Date.now()) {
  const day = new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Oslo" }).format(new Date(now)),
    open = (h) => {
      const end = h.input_deadline || h.start || h.deadline;
      return !h.cancelled && !!end && !(end.length === 10 ? end < day : Date.parse(end) < now);
    },
    sent = d.ministry_consultations;
  return [d.storting_hearings.filter(open).length, sent?.some((h) => h.deadline) ? sent.filter(open).length : null];
}
/* The bills are half of what can be answered: the ministries' hearings are open too. The figures come when the list has come; the way there stands at once. */
function hearingsToo() {
  const n = el("span", {});
  getF("../data/hearings.json").then(
    (d) => {
      const [s, m] = openHearings(d);
      n.replaceChildren(
        "Høringer med åpen frist: " + nf(s) + " i Stortinget" + (m == null ? "" : " og " + nf(m) + " fra departementene") + ". ",
      );
    },
    () => {},
  );
  return el("span", { class: "lists" }, n, out(old("horinger"), "Se høringene du kan svare på"));
}
function toolRail() {
  $("toolu").replaceChildren(
    ...(TOOLS[partOf(A.id)] || []).map((k) => el("li", {}, toolLink(k))),
    el("li", {}, el("button", { type: "button", class: "lnk", onclick: () => omOpen("verktoy") }, "Alle verktøy")),
  );
}
const toolAll = () =>
  el(
    "ul",
    {},
    Object.keys(TOOL).map((k) => el("li", {}, toolLink(k))),
  );
const areaAll = () =>
  el(
    "ul",
    {},
    Object.entries(AREA).map(([k, w]) => el("li", {}, out(old("for/" + k), w))),
  );
