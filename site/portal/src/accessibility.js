// ---- the accessibility statement (issue #257) ---------------------------------------------------------------
// Says what was measured, when and with what, what the measuring cannot see, and what nobody has tested. The figures are
// those of one run of scripts/accessibility_check.mjs and are changed only together with a new run. It is the project's own
// account and never a certification (AGENTS.md rule 5).
const ACCESSIBILITY_RUN = { day: "2026-12-25", routes: 67, widths: [1920, 2560, 375], axe: "4.14.1", build: "b3cf129dc0f345ea0", faults: 0,
  open: 3319, openInUtforsk: 268, openLow: 6, openLeft: 137, live: true };   // what axe could not decide, its share in Utforsk, how much of it was too weak before it was put right (issue #390), and what is still undecided
// openLow is what the first run found, in a graph in Utforsk that was later taken away.
// The pages that came after that run, each measured for itself with --only (issue #620). A change that adds a page adds one line here, in alphabetical
// order by route, and leaves the figures above alone; the page adds them up. A new run of the whole battery empties the list. A line looks like this:
//   { route: "landet", what: "siden om hele landet", day: "2026-12-25", build: "b81bee9b29c0af648", faults: 0, open: 61, left: 4 },
// `open` is what axe could not decide on the page, and `left` what is still undecided.
const MEASURED_APART = [
  { route: "arbeidsbenk-bakgrunn", what: "arbeidsbenken for Stortinget, med én paragraf", day: "2026-12-25", build: "b51d20b7fd41c2188", faults: 0, open: 259, left: 0 },
  { route: "arbeidsbenk-bedrift", what: "arbeidsbenken for bedriftsledelse, før noe er fylt ut", day: "2026-12-26", build: "b33b51b079318a228", faults: 0, open: 9, left: 4 },
  { route: "arbeidsbenk-brev", what: "arbeidsbenken for innbyggere, med én tjeneste", day: "2026-12-26", build: "b33b51b079318a228", faults: 0, open: 25, left: 2 },
  { route: "arbeidsbenk-departement", what: "siden der departementslederen velger departement", day: "2026-12-26", build: "b33b51b079318a228", faults: 0, open: 11, left: 0 },
  { route: "arbeidsbenk-departementssak", what: "arbeidsbenken for én sak fra listen til et departement", day: "2026-12-27", build: "b7e824641320ddd25", faults: 0, open: 253, left: 0 },
  { route: "arbeidsbenk-innbygger", what: "siden der en innbygger velger hva vedtaket gjelder", day: "2026-12-26", build: "b33b51b079318a228", faults: 0, open: 17, left: 2 },
  { route: "arbeidsbenk-jurist", what: "siden der kommunejuristen velger loven som skal gås gjennom", day: "2026-12-26", build: "b2d97b30604dc2321", faults: 0, open: 11, left: 4 },
  { route: "arbeidsbenk-kommunekrav", what: "arbeidsbenken for krav fra departementet til kommunene", day: "2026-12-26", build: "b33b51b079318a228", faults: 0, open: 47, left: 2 },
  { route: "arbeidsbenk-motet", what: "siden der en folkevalgt velger kommune", day: "2026-12-26", build: "b1457fe44fb8f9cb8", faults: 0, open: 7, left: 0 },
  { route: "arbeidsbenk-naering", what: "siden der næringsrådgiveren velger endringen det skal varsles om", day: "2026-12-25", build: "b011b64edff8b72c2", faults: 0, open: 11, left: 0 },
  { route: "arbeidsbenk-oppdrag", what: "arbeidsbenken for et oppdrag om en rapport fra Riksrevisjonen", day: "2026-12-26", build: "b33b51b079318a228", faults: 0, open: 139, left: 2 },
  { route: "arbeidsbenk-plikter", what: "arbeidsbenken for kommunejuristen, med pliktene i én lov", day: "2026-12-26", build: "b2d97b30604dc2321", faults: 0, open: 777, left: 4 },
  { route: "arbeidsbenk-saker", what: "siden der departementslederen velger hva det skal tas tak i", day: "2026-12-26", build: "b33b51b079318a228", faults: 0, open: 9, left: 2 },
  { route: "arbeidsbenk-sjekk", what: "arbeidsbenken der en folkevalgt sjekker en sak", day: "2026-12-26", build: "b1457fe44fb8f9cb8", faults: 0, open: 161, left: 4 },
  { route: "arbeidsbenk-stortinget", what: "siden der arbeidsbenken for Stortinget finner paragrafen", day: "2026-12-25", build: "b51d20b7fd41c2188", faults: 0, open: 11, left: 0 },
  { route: "arbeidsbenk-varsel", what: "arbeidsbenken for næringsrådgiveren, med ett varsel", day: "2026-12-25", build: "b011b64edff8b72c2", faults: 0, open: 59, left: 0 },
  { route: "duty-services", what: "listen over plikter og tjenester", day: "2026-12-24", build: "be7b7f6e49c628507", faults: 0, open: 7, left: 0 },
  { route: "farekart", what: "kartet over landet med skoler, sykehjem og viktig infrastruktur i faresoner", day: "2026-12-26", build: "bfed23f82355e581d", faults: 0, open: 81, left: 36 },
  { route: "farekart-kommune", what: "farekartet for én kommune", day: "2026-12-26", build: "bfed23f82355e581d", faults: 0, open: 291, left: 36 },
  { route: "folkevalgt", what: "siden der en folkevalgt velger kommune og tema", day: "2026-12-26", build: "b45b54bd3f8d47a62", faults: 0, open: 9, left: 4 },
  { route: "folkevalgt-kommune", what: "siden for folkevalgte om én kommune, tema for tema", day: "2026-12-26", build: "b45b54bd3f8d47a62", faults: 0, open: 15, left: 0 },
  { route: "folkevalgt-landet", what: "siden for folkevalgte om ett tema i hele landet", day: "2026-12-26", build: "b45b54bd3f8d47a62", faults: 0, open: 13, left: 2 },
  { route: "folkevalgt-tema", what: "siden for folkevalgte om ett tema i én kommune", day: "2026-12-26", build: "b45b54bd3f8d47a62", faults: 0, open: 13, left: 2 },
  { route: "for-bedrift", what: "siden for bedriftsledelse", day: "2026-12-26", build: "b33b51b079318a228", faults: 0, open: 11, left: 0 },
  { route: "for-innbygger", what: "siden for rettigheter og tjenester", day: "2026-12-26", build: "b33b51b079318a228", faults: 0, open: 11, left: 0 },
  { route: "kommende-endringer", what: "regelendringer kommunen bør forberede seg på", day: "2026-12-25", build: "b365eb468fc774ddb", faults: 0, open: 11, left: 0 },
  { route: "kommende-endringer-alle", what: "alle kommende regelendringer", day: "2026-12-25", build: "b365eb468fc774ddb", faults: 0, open: 11, left: 0 },
  { route: "kommune-lokalt", what: "siden med skjemaer og lokale forskrifter fra én kommune", day: "2026-12-26", build: "ba379d48fd1206e92", faults: 0, open: 7, left: 4 },
  { route: "konsekvens", what: "siden der leseren velger bestemmelsen som kan bli endret", day: "2026-12-26", build: "bfd071d5deb6ef0ac", faults: 0, open: 11, left: 4 },
  { route: "konsekvens-paragraf", what: "siden om hvem og hva som bygger på én paragraf", day: "2026-12-26", build: "bfd071d5deb6ef0ac", faults: 0, open: 11, left: 2 },
  { route: "kostra-function", what: "siden om hva én tjeneste i regnskapet består av", day: "2026-12-26", build: "b7409e6b37171c6f5", faults: 0, open: 17, left: 2 },
  { route: "lab-scenario", what: "siden der leseren velger en endring og ser hvilke regler KI mener berøres", day: "2026-12-26", build: "ba0cb7dfd03d32b3d", faults: 0, open: 5, left: 0 },
  { route: "lesertall", what: "siden om hva som leses mest", day: "2026-12-26", build: "b39f7a21ff02a8988", faults: 0, open: 11, left: 4 },
  { route: "losninger", what: "løsninger for hver tjeneste", day: "2026-12-27", build: "b6847bf6407278815", faults: 0, open: 17, left: 0 },
  { route: "lovendringer", what: "alle lovendringer på vei", day: "2026-12-26", build: "b89705c49e0945076", faults: 0, open: 11, left: 2 },
  { route: "lovendringer-kommune", what: "lovendringene på vei for én kommune", day: "2026-12-26", build: "b89705c49e0945076", faults: 0, open: 11, left: 2 },
  { route: "mulige-feil", what: "siden om mulige feil i regelverket", day: "2026-12-25", build: "bcfbcab7c0cfa587d", faults: 0, open: 11, left: 0 },
  { route: "mulige-feil-hos", what: "de mulige feilene hos én ansvarlig", day: "2026-12-25", build: "bcfbcab7c0cfa587d", faults: 0, open: 11, left: 0 },
  { route: "om-prosjektet", what: "siden om prosjektet", day: "2026-12-26", build: "b3ef7d17803850643", faults: 0, open: 9, left: 2 },
  { route: "produksjon", what: "siden om hva det koster kommunene å drive tjenestene", day: "2026-12-26", build: "b7a9ad5e084e51864", faults: 0, open: 9, left: 2 },
  { route: "produksjon-kommune", what: "det samme for én kommune", day: "2026-12-26", build: "b7a9ad5e084e51864", faults: 0, open: 9, left: 2 },
  { route: "service-type-stat", what: "siden til én statlig tjeneste", day: "2026-12-27", build: "b00fe3bc383e29b6f", faults: 0, open: 11, left: 0 },
  { route: "service-types-stat", what: "statens tjenester i tjenesteoversikten", day: "2026-12-27", build: "b00fe3bc383e29b6f", faults: 0, open: 11, left: 0 },
  { route: "simnorge", what: "spillet SIM Norge", day: "2026-12-27", build: "b8c6e63d6f2ef5fac", faults: 0, open: 65, left: 0 },
  { route: "simnorge-gulvet", what: "SIM Norge med gulvet først", day: "2026-12-27", build: "b8c6e63d6f2ef5fac", faults: 0, open: 11, left: 0 },
  { route: "simnorge-ressurser", what: "olje, gass og strøm for hvert år, med anslag", day: "2026-12-28", build: "b4628cad962f03566", faults: 0, open: 10159, left: 2 },
  { route: "slik-er-det-bygget", what: "siden om hvordan portalen er bygget", day: "2026-12-26", build: "b39f7a21ff02a8988", faults: 0, open: 11, left: 4 },
  { route: "utforsk-budsjett", what: "statsbudsjettet i Tvillingen", day: "2026-12-27", build: "b8bda842aed85e712", faults: 0, open: 96, left: 0 },
  { route: "utforsk-helse", what: "helsen og tryggheten vår i Tvillingen", day: "2026-12-27", build: "b8bda842aed85e712", faults: 0, open: 136, left: 0 },
  { route: "utforsk-ressurser", what: "ressursene våre i Tvillingen", day: "2026-12-27", build: "b8bda842aed85e712", faults: 0, open: 136, left: 0 },
  { route: "utforsk-verdier", what: "evnen vår til å skape verdier i Tvillingen", day: "2026-12-27", build: "b8bda842aed85e712", faults: 0, open: 114, left: 8 },
];
function measured(run, apart) {
  const more = key => apart.reduce((n, a) => n + a[key], 0);
  return { ...run, routes: run.routes + apart.length, faults: run.faults + more("faults"), open: run.open + more("open"),
    openInUtforsk: run.openInUtforsk + apart.filter(a => /^utforsk/.test(a.route)).reduce((n, a) => n + a.open, 0), openLeft: run.openLeft + more("left") };
}
async function accessibilityView() {
  const movedOn = pageWatch();
  const r = measured(ACCESSIBILITY_RUN, MEASURED_APART), body = await api("/build").catch(() => null);
  if (movedOn()) return;
  const items = (...lines) => el("ul", {}, lines.map(l => el("li", {}, l)));
  const part = (title, ...nodes) => el("section", { class: "group", style: "margin-top:28px" }, el("h2", { class: "small" }, title), nodes);
  show(el("p", { class: "overline" }, "Om nettstedet"), el("h1", { class: "small" }, "Tilgjengelighetserklæring"),
    el("p", { class: "lead" }, "Her står det hva vi har målt av tilgjengeligheten på Forvaltningstvilling Norge, hva målingen fant, og hva vi ikke har kontrollert."),
    el("div", { class: "note", role: "note" }, el("strong", {}, "Dette er prosjektets egen erklæring, ikke en sertifisering. "),
      "Verken Uutilsynet eller andre utenforstående har kontrollert nettstedet. Et program finner bare en del av feilene, så målingen viser ikke at alle kravene er oppfylt."),
    part("Dette er målt",
      el("p", {}, "Målingen ble gjort " + day(r.day) + " i nettleseren Chromium. Den åpnet " + number(r.routes) + " sider, minst én av hver type nettstedet har, i " + r.widths.slice(0, -1).join(", ") + " og " + r.widths[r.widths.length - 1] + " piksler bredde og i både dagvisning og nattvisning: " + number(r.routes * r.widths.length * 2) + " visninger i alt."),
      items("Tastatur: om alle synlige lenker, knapper og felt kan nås med tabulatortasten, om det vises hvor du er, og om du kommer deg videre.",
        "Tabeller: om alle tabeller har overskriftsceller som er kodet som det.",
        "Bilder og figurer: om de har en tekst, eller er skjult for skjermlesere.",
        "Siden: om språket er oppgitt som bokmål, om det er én hovedoverskrift, og om siden får plass i bredden.",
        "Regler: de verktøyet axe-core " + r.axe + " har for WCAG 2.1 på nivå A og AA, blant dem kontrast.",
        "Kontrast der axe-core ikke kan avgjøre den, for eksempel i figurer: vårt eget program måler teksten mot det den står på, i bildet nettleseren tegner.")),
    part("Dette fant målingen",
      el("p", {}, r.faults ? number(r.faults) + " feil gjensto da målingen ble gjort." : "Den første målingen fant feil, blant annet for svak kontrast på markerte ord i nattvisning, to sider som var bredere enn en mobilskjerm, og tabeller i Tvillingen uten riktig kodede overskrifter. De er rettet. Målingen etterpå fant ingen feil på de punktene den kontrollerer."),
      el("p", {}, "axe-core kunne ikke avgjøre kontrasten " + number(r.open) + " steder, " + number(r.openInUtforsk) + " av dem i Tvillingen. Resten er blant annet tekst i figurene og tekst som delvis er dekket av noe annet. Den samme teksten er talt på nytt for hver bredde og for dag og natt. Vårt eget program målte disse stedene i bildet nettleseren tegner."),
      el("p", {}, "Den første gangen var kontrasten for svak " + number(r.openLow) + " steder, alle i Tvillingen, i en graf som siden er byttet ut med lovpyramiden: navn som ble svakere jo lenger de sto fra det du hadde valgt, og knappen «Lagre», som feltet ved siden av skjøv ut av panelet. Det ble rettet. I målingen etterpå var ingen av stedene under kravet, og " + (r.openLeft ? number(r.openLeft) + " kunne heller ikke vårt program måle: et lite ord i figurene på en mobilskjerm, og felt i tilbakemeldingsskjemaet, også tomme felt som ikke har noen tekst å måle. Blant dem er også pilene og tegnene på fire knapper i lovpyramiden, der spørsmålet var om knappens navn passer med det du ser." : "programmet fikk målt alle.") + " Ingen person har gått gjennom stedene ett for ett.")),
    part("Dette er ikke kontrollert",
      items("Ingen har prøvd nettstedet med skjermleser, talestyring eller forstørring som del av denne målingen.",
        "Vi har ingen test med brukere med funksjonsnedsettelse å vise til.",
        "Målingen åpnet ett eksempel på hver type side. Andre lover, kommuner og skjemaer kan ha innhold som gir feil vi ikke har sett.",
        "Målingen ble gjort med nettleserens innstilling for mindre bevegelse. Båndet med siste endringer i Tvillingen sto da stille. Ellers går det av seg selv, og knappen «Stopp bevegelsen» ved båndet stopper det.",
        "Den lille pyramiden på forsiden snur seg uten at du har bedt om det. Knappen «Stopp bevegelsen» stopper den. Den står også stille når du peker på den eller har tastaturet på den, og når nettleseren er satt til mindre bevegelse. Bildet av landet øverst på SIM Norge har ingen stoppknapp. Det står stille når du peker på det eller har tastaturet på det, og når nettleseren er satt til mindre bevegelse.",
        "Det som vises først når du trykker på noe, for eksempel vinduer i Tvillingen og svar fra skjemaet, er ikke målt.",
        "Lovtekstene er gjengitt slik Lovdata har dem. Vi har ikke vurdert om språket i dem er lett å forstå.",
        "Nettsider vi lenker til, er ikke med.")),
    part("Fant du noe som stenger deg ute?",
      el("p", {}, el("a", { href: "#feedback" }, "Si fra i skjemaet her på siden"), ". Det krever ingen konto. Meldingen blir offentlig, så ikke skriv helseopplysninger eller andre personopplysninger."),
      el("p", { class: "soft" }, "Programmet som måler, ligger åpent ", el("a", { href: REPO + "/blob/main/scripts/accessibility_check.mjs", rel: "noopener" }, "i prosjektet på GitHub"), ". Målt på bygget ", el("code", {}, r.build), r.live ? ", som var ute da målingen ble gjort." : ", et fullt bygg som ble laget til målingen samme dag, og ikke det som var ute på nettstedet.", MEASURED_APART.length ? [" Disse sidene er målt for seg og regnet med i tallene: ", MEASURED_APART.map((a, i) => [i ? "; " : "", a.what + ", " + day(a.day) + ", på bygget ", el("code", {}, a.build)]), "."] : null, " Nettstedet kan ha fått nyere data siden; hvilket bygg du ser nå, står nederst på siden.")));
  foot(body);
}
