/* ---- The loop the project is built around, in the window about the project: six steps from a proposal to what came of it, on top of the twin they all read from. It is
   the owner's own slide (docs/design/2026-12-21-democracy-2-0-the-development-loop.md), drawn as a part of the page. Each step leads to what there is of it here,
   and says what is missing. How far each has come is AI's judgement of 1 January 2027, and the figure says so: change it when a step gets further. ---- */
Object.assign(ICO, {
  gauge: '<path d="M5.500 18a8.500 8.500 0 1 1 13 0M12 13l3.500-4"/>',
  folk: '<circle cx="9" cy="8" r="3"/><path d="M3.500 19c0-3.500 2-5.500 5.500-5.500s5.500 2 5.500 5.500M15 5.300a3 3 0 0 1 0 5.400M17 14c2.300.6 3.500 2.300 3.500 5"/>',
  ting: '<path d="M4 9l8-5 8 5zM6 9v8M10 9v8M14 9v8M18 9v8M4 20h16"/>',
  gren: '<circle cx="7" cy="18" r="2.300"/><circle cx="17" cy="7" r="2.300"/><path d="M7 4v11.700M17 9.300c0 5-4 6-7.700 7.700"/>',
  runde: '<path d="M19.500 10A8 8 0 0 0 5.500 7.500L4 9M4 4.500V9h4.500M4.500 14a8 8 0 0 0 14 2.500L20 15M20 19.500V15h-4.500"/>',
});
/* How far a step has come: [the word, how much of the mark is filled] */
const LOOPS = { start: ["Så vidt begynt", 1], way: ["I gang", 2], people: ["Gjøres av folkevalgte", 0] };
function omLoop() {
  const here = (id, w) => el("a", { href: "#" + id, onclick: () => $("omd").close() }, w),
    step = (icon, name, what, far, now, lacks, ...ways) =>
      el(
        "li",
        {},
        el("div", { class: "olh" }, ico(icon, 22), el("h4", {}, name)),
        el("p", {}, what),
        el("p", { class: "olf", "data-far": LOOPS[far][1] }, LOOPS[far][0]),
        el("p", {}, el("b", {}, "I dag: "), now),
        el("p", {}, el("b", {}, "Mangler: "), lacks),
        el("p", { class: "olw" }, ways),
      ),
    part = (icon, name, what, way) => el("div", {}, ico(icon, 22), el("h4", {}, name), el("p", {}, what), el("p", {}, way));
  return el(
    "section",
    { class: "oml", "aria-labelledby": "omlh" },
    el("h3", { id: "omlh" }, "Utviklingssløyfa: slik kan lover, forskrifter og tjenester bli bedre"),
    el(
      "p",
      {},
      "Jan Eivind har brukt denne figuren i foredragene sine, og prosjektet er formet etter den. Her er den tegnet på nytt. Den viser også hvor langt vi er kommet.",
    ),
    el(
      "ol",
      {},
      step(
        "bulb",
        "Foreslå",
        "Innbyggere, kommuner og etater sier hva som bør bli bedre.",
        "start",
        "Alle kan sende inn en feil, et forslag eller en idé.",
        "«Habermas-maskinen», en KI som samler forslagene og viser hva folk er enige og uenige om.",
        here("forbedring", "Se forslag og lag ditt eget"),
      ),
      step(
        "gauge",
        "Simulere",
        "Forslag og regler prøves mot målene, så alle ser hva ulike valg kan føre til.",
        "way",
        "Du kan prøve en lovendring i Lovlab og styre landet i SIM Norge.",
        "Fagfolk har ikke kontrollert antakelsene i modellene.",
        here("lovlab", "Lovlab"),
        here("simnorge", "SIM Norge"),
      ),
      step(
        "folk",
        "Involvere",
        "Folk drøfter målene og alternativene før noe blir bestemt.",
        "start",
        "Du finner åpne høringer og får hjelp til å skrive et svar.",
        "Et sted der folk kan diskutere mål og alternativer med hverandre.",
        out(old("horinger"), "Høringer"),
        toolLink("horing"),
      ),
      step(
        "ting",
        "Beslutte",
        "Stortinget og kommunestyrene bestemmer. Det er alltid mennesker som gjør det.",
        "people",
        "Du kan følge sakene i Stortinget.",
        "En samlet oversikt over det kommunestyrene vedtar.",
        here("stortinget", "Forslag i Stortinget"),
      ),
      step(
        "gren",
        "Iverksette",
        "Endringen kommer inn i tvillingen, og tjenestene som berøres, blir tilpasset.",
        "way",
        "Du ser hva som endres i lovene, og når. Du kan også abonnere på endringene.",
        "Tjenestene får ikke varsel av seg selv når en lov de bygger på, blir endret.",
        here("lovendringer", "Lovendringer"),
        out(new URL("../feed/changes.xml", location.href).href, "Nyhetsstrøm (Atom)"),
      ),
      step(
        "runde",
        "Måle",
        "Virket det? Hva synes folk? Kan det bli bedre?",
        "start",
        "Du ser hvordan det går med landet, med tall fra SSB.",
        "Vi sjekker ikke om en endring virket, eller om simuleringene traff.",
        here("landet", "Landet"),
      ),
    ),
    el("p", { class: "olr" }, ico("runde", 18), "Neste runde starter med det vi har lært."),
    el(
      "div",
      { class: "olt" },
      el("h4", {}, "Forvaltningstvillingen ligger under alle stegene"),
      el(
        "p",
        {},
        "Alle stegene henter fra den samme åpne tvillingen. Den er kommet lengst, men KI har laget mange av koblingene, og de er ikke kontrollert av fagfolk.",
      ),
      el(
        "div",
        { class: "olg" },
        part("doc", "Lovgrafen", "Lover og forskrifter, og hvordan de viser til hverandre og til EU-regler.", here("lover", "Lover")),
        part("chart", "Konsekvens", "Tall fra SSB og KOSTRA om folk, penger og tjenester.", here("kommune", "Kommune")),
        part("org", "Tjenester", "Tjenestene, lovene de bygger på, og statsbudsjettet.", here("tjenester", "Tjenester")),
      ),
    ),
    el(
      "p",
      { class: "soft" },
      "Koden er åpen i dag. Før en pilot er planen at KI skal kjøre lokalt, og at personvernet skal vurderes. Hvor langt hvert steg er kommet, er KIs vurdering.",
    ),
  );
}
