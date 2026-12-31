/* ---- Where every surface starts: today, with today's status. Only the front page plays the last ten years. ---- */
const nowT = () => (A.clk === "life" ? S.from : S.to <= TODAY ? S.to : clamp(TODAY, S.from, S.to)),
  /* A year the reader has set stays when another picture is chosen, if that picture shows it (issue #1328). A life is told from its start. */
  keptT = (was) => (A.clk !== "life" && was >= S.from && was <= S.to ? was : nowT()),
  ahead = () => !!A.only && !playing && S.from >= TODAY - 1 && S.t <= TODAY + 1;
/* ---- The two rows of choices in the left bar: which part, and which question ---- */
Object.assign(ICO, {
  insta:
    '<rect x="4" y="4" width="16" height="16" rx="4.500"/><circle cx="12" cy="12" r="3.600"/><path d="M16.500 7.500h.01" stroke-width="2.400"/>',
  say: '<path d="M4.500 5.500h15v10.500h-8L7 20v-4H4.500z"/><path d="M8.500 9.500h7M8.500 12.500h4.500"/>',
  info: '<circle cx="12" cy="12" r="8.500"/><path d="M12 11v5M12 8h.01"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.600 5.600 7 7M17 17l1.400 1.400M18.400 5.600 17 7M7 17l-1.400 1.400"/>',
  moon: '<path d="M20 14.500A8.500 8.500 0 0 1 9.500 4 8.500 8.500 0 1 0 20 14.500z"/>',
  chev: '<path d="m6 9.500 6 6 6-6"/>',
  lock: '<rect x="5" y="11" width="14" height="9.500" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
  place: '<path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.400-6.500 11-6.500 11z"/><circle cx="12" cy="10" r="2.300"/>',
  org: '<path d="M4 9.500 12 4l8 5.500zM6 10v7M10 10v7M14 10v7M18 10v7M4 20h16"/>',
  aud: '<circle cx="9" cy="8" r="3"/><path d="M3.500 19c0-3.300 2.400-5.500 5.500-5.500s5.500 2.200 5.500 5.500M15.500 5.300a3 3 0 0 1 0 5.400M17.500 14c1.900.8 3 2.600 3 5"/>',
  tema: '<path d="M4 12V5.500A1.500 1.500 0 0 1 5.500 4H12l8 8-8 8z"/><path d="M8.500 8.500h.01" stroke-width="2.600"/>',
  book: '<path d="M12 6.500C10 5 7.500 4.500 4 4.500v13.500c3.500 0 6 .5 8 2 2-1.500 4.500-2 8-2V4.500c-3.500 0-6 .5-8 2zM12 6.500V20"/>',
  clock: '<circle cx="12" cy="12" r="8"/><path d="M12 7.500V12l3 2"/>',
  warn: '<path d="M12 4 3 19.500h18zM12 10v4.500M12 17h.01"/>',
  flask: '<path d="M9.500 4h5M10.500 4v6L5 19a1 1 0 0 0 .9 1.500h12.200A1 1 0 0 0 19 19l-5.500-9V4M7.500 15h9"/>',
  hand: '<path d="M12 20s-7.500-4.500-7.500-10A4.200 4.200 0 0 1 12 7.500 4.200 4.200 0 0 1 19.500 10c0 5.500-7.500 10-7.500 10z"/>',
  doc: '<path d="M7 3.500h7l4 4v13H7zM14 3.500v4h4M10 12h5M10 15.500h5"/>',
  up: '<path d="M4 17l5.500-5.500 3.500 3.500L20 8M14.500 8H20v5.500"/>',
  phone: '<rect x="7" y="3.500" width="10" height="17" rx="2"/><path d="M10.500 17.500h3"/>',
  bulb: '<path d="M9.500 17c0-2.500-3-3.500-3-7a5.500 5.500 0 0 1 11 0c0 3.500-3 4.500-3 7zM10 20.500h4"/>',
  check: '<path d="m5 12.500 4.500 4.500L19 7.500"/>',
  coin: '<circle cx="12" cy="12" r="8"/><path d="M12 8v8M9.500 10h5M9.500 14h5"/>',
  broom: '<path d="M14.500 4 11 11M7 11h9l1.500 9h-12zM10 15v5M13.500 15v5"/>',
  cane: '<circle cx="10" cy="5.500" r="2"/><path d="M10 9v6l-2.500 5.500M10 15l2.500 5.500M10 10.500l4.500 2.500M17 12.500v8"/>',
  child: '<circle cx="12" cy="6" r="2.500"/><path d="M12 10v6M7 11.500l5 1 5-1M12 16l-3 4.500M12 16l3 4.500"/>',
  cloud:
    '<path d="M7 15.500a3.800 3.800 0 0 1 .3-7.500 5.200 5.200 0 0 1 9.900 1.300 3.200 3.200 0 0 1-.4 6.200zM9 18.500l-.8 2M13 18.500l-.8 2M17 18.500l-.8 2"/>',
  scale: '<path d="M12 4v16M8 20h8M5 7h14M5 7l-2.500 6h5zM19 7l-2.500 6h5z"/>',
  cal: '<rect x="4.500" y="5.500" width="15" height="14" rx="2"/><path d="M4.500 10h15M8.500 3.500v4M15.500 3.500v4"/>',
  star: '<circle cx="12" cy="12" r="8" stroke-dasharray=".1 4.090" stroke-width="3"/>',
  send: '<path d="M20 4 10.500 13.500M20 4l-6 16-3.500-6.500L4 10z"/>',
  home: '<path d="M4 11.500 12 5l8 6.500M6.500 10v9.500h11V10M10.500 19.500V14h3v5.500"/>',
});
const PARTI = {
    lover: ["Regler", "book"],
    lovendringer: ["Endringer", "clock"],
    stortinget: ["Stortinget", "org"],
    feil: ["Feil", "warn"],
    lovlab: ["Lovlab", "flask"],
    tjenester: ["Tjenester", "hand"],
    skjemaer: ["Skjemaer", "doc"],
    losninger: ["Løsninger", "bulb"],
    borgerreisen: ["Livshendelser", "child"],
    departement: ["Departementer", "org"],
    forbedring: ["Oversikt", "up"],
    prototyper: ["Prototyper", "phone"],
  },
  QI = {
    kommune: {
      befolkning: ["Folk", "aud"],
      okonomi: ["Økonomi", "coin"],
      tjenester: ["Tjenester", "home"],
      verdiskaping: ["Verdier", "up"],
      regler: ["Regler", "book"],
      klima: ["Klima", "cloud"],
    },
    tjenester: { levere: ["Kommunen", "home"], klage: ["Klage", "scale"], nytt: ["Nye regler", "cal"], kost: ["Kostnad", "coin"] },
    lover: { berort: ["Berørte", "aud"], plikt: ["Plikter", "check"], penger: ["Penger", "coin"] },
    lovendringer: { kommer: ["Kommer", "cal"], ti: ["Siste ti år", "clock"], eu: ["Fra EU", "star"] },
    skjemaer: { tid: ["Tidsbruk", "clock"], papir: ["På papir", "doc"] },
    departement: { penger: ["Penger", "coin"], forenkle: ["Forenkle", "broom"], krav: ["Krav", "check"] },
  };
/* ROBEK is one dated edition of the register, so nothing is said of it without the day of that edition. */
const ROBEKIS = "Statens register over kommuner der staten kontrollerer budsjettet og godkjenner lån.";
const ROBEKBY = "Kommunal- og distriktsdepartementets liste";
const rbOn = () => (DATA.kom.robek_on ? say(num(DATA.kom.robek_on)) : ""),
  /* The list is read from a copy, and the copy is named: [who has it, where, the register's own address] */
  rbFrom = () => (DATA.kom.robek_from ? ROBEKBY + ", lest fra kopien hos " + DATA.kom.robek_from[0] + "." : ""),
  rbLink = () =>
    DATA.kom.robek_from
      ? el(
          "span",
          {},
          out(DATA.kom.robek_from[2], ROBEKBY),
          ", lest fra ",
          out(DATA.kom.robek_from[1], "kopien hos " + DATA.kom.robek_from[0]),
        )
      : null;
// The budget year is the last one in the data. Text and column names say {Y} for it and {Y-1} for the year before; bY() puts the years in.
// Lists that are written before the data is there get theirs from fillYears(), once.
/* {EU}: from when EU's rules are read (trykk.js) */
const bY = (text) =>
  text
    .replaceAll("{Y}", DATA.money.years.at(-1))
    .replaceAll("{Y-1}", DATA.money.years.at(-1) - 1)
    .replaceAll("{EU}", () => euFrom())
    .replaceAll("{ROBEK}", () => (rbOn() ? "ROBEK per " + rbOn() : "ROBEK"));
function fillYears(list) {
  for (const [k, d] of Object.entries(Object.getOwnPropertyDescriptors(list))) {
    if (!("value" in d) || (Array.isArray(list) && k === "length")) continue;
    const key = Array.isArray(list) ? k : bY(k),
      v = typeof d.value === "string" ? bY(d.value) : d.value;
    if (v && typeof v === "object") fillYears(v);
    if (key !== k) delete list[k];
    if (key !== k || v !== d.value) list[key] = v;
  }
}
