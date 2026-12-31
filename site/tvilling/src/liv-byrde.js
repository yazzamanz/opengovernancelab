/* ---- The burden of a life event, and the way out of it: what one must send in, whom one must go between, what one must say again, and how often the bodies check the same.
   From there to a proposal, to the services it takes in, and to a prototype one can try. The counts are made from ASKS and the bodies of the services; the time of a form is
   the middle one in Oppgaveregisteret, since nobody has measured it for people. ---- */
const /* The middle time of a form in Oppgaveregisteret. It is for businesses, and nobody has measured it for people. */
  formMin = () => {
    const L = (SIX?.skjema || [])
      .map((r) => r[4])
      .filter((x) => x > 0)
      .sort((a, b) => a - b);
    return L[L.length >> 1] || null;
  },
  asks = (slug) => ASKS[slug] || { how: "t", alt: "", know: [] },
  /* What it takes, for the services that are named: those that are instead of each other count once, with all that either of them asks */
  loadOf = (slugs, bodyOf) => {
    const G = new Map();
    for (const s of slugs) {
      const a = asks(s);
      if (a.how !== "s") continue;
      const k = a.alt ? "#" + a.alt : s,
        g = G.get(k) || { know: new Set(), who: new Set() };
      a.know.forEach((c) => g.know.add(c));
      g.who.add(bodyOf(s));
      G.set(k, g);
    }
    let again = 0,
      twice = 0;
    for (const c of Object.keys(KNOWN)) {
      const L = [...G.values()].filter((g) => g.know.has(c));
      again += Math.max(0, L.length - 1);
      twice += Math.max(0, new Set(L.map((g) => [...g.who][0])).size - 1);
    }
    return { forms: G.size, again, twice, know: Object.keys(KNOWN).filter((c) => [...G.values()].some((g) => g.know.has(c))) };
  },
  hostOf = (slug) => WD.tj[RG.slug.get(slug)]?.ro.u[0] || "",
  BUR = new Map(),
  /* `most` counts only what most people in this event must send in */
  burden = (i, most) => {
    const key = i + (most ? "m" : "");
    if (BUR.has(key)) return BUR.get(key);
    const S2 = LIV[i].s.filter((s) => !most || LIV[i].us.includes(s)),
      L = loadOf(S2, hostOf),
      co = Math.max(0, (most ? new Set(S2.map(hostOf)).size : bodiesOf(evFlow(i)).length) - 1),
      b = { ...L, co, sum: L.forms + co + L.again + L.twice };
    BUR.set(key, b);
    return b;
  },
  /* The time so many forms take. Without the register there is no time to show, and none is guessed. */
  hm = (n, m = formMin()) => {
    if (!m) return "ukjent";
    const min = n * m,
      t = Math.floor(min / 60);
    return [t ? nf(t) + " t" : "", min % 60 || !t ? nf(min % 60) + " min" : ""].filter(Boolean).join(" ");
  },
  HOWB =
    "KI har lest hva hver tjeneste ber om, og talt. Det er på det meste, for ikke alle trenger alt. Ingen har målt det. Tiden per skjema er medianen i Oppgaveregisteret, som gjelder bedrifter.",
  HOWX = "KI har skrevet forslaget og valgt hva det tar med. Loven må tillate at de deler, og noen må avgjøre det.",
  fixAt = (i) => FIX[LIV[i].id],
  /* One who has just come to Norway is not in the registers yet: what the services ask for must be shown, and is not known */
  isNew = (i) => LIV[i].id === "ny";
/* Before and after, side by side. After is what the proposal aims at, not what is measured. */
function beforeAfter(i) {
  const b = burden(i),
    rows = [
      ["Skjemaer", b.forms, 1],
      ["Koordineringer", b.co, 0],
      ["Oppgis på nytt", b.again, 0],
      ["Sjekkes dobbelt", b.twice, 0],
    ],
    m = Math.max(...rows.map((r) => r[1]), 1);
  return el(
    "div",
    { class: "rba" },
    el("div", { class: "hd" }, el("span", {}), el("small", {}, "I dag"), el("small", {}, "Målet")),
    rows.map(([w, a, z]) =>
      el(
        "div",
        {},
        el("span", {}, w),
        el("b", {}, el("i", { style: "width:" + (a / m) * 100 + "%" }), el("em", {}, nf(a))),
        el("b", { class: "aft" }, el("i", { style: "width:" + (z / m) * 100 + "%" }), el("em", {}, nf(z))),
      ),
    ),
  );
}
/* From the event to the way out: four stones in a row, each a press away */
const chainB = (i, at) =>
  el(
    "div",
    { class: "rch", role: "group", "aria-label": "Fra livshendelse til løsning" },
    [
      ["h", "Hendelsen", LIV[i].k || LIV[i].w],
      ["a", "Forslaget", fixAt(i)[0]],
      ["w", "Prototypen", "Prøv løsningen"],
    ].map(([k, w, t]) =>
      el(
        "button",
        {
          type: "button",
          class: "c-" + k,
          "aria-current": k === at ? "true" : null,
          // In a prototype the stone one stands on does nothing, so that no answer is lost, and the two others lead out of it (issue #1398)
          onclick: () => {
            if (k === "w") return PRO.i === i ? null : protoOpen(i);
            if (PRO.i != null) protoShut();
            ride(k + i);
          },
        },
        el("small", {}, w),
        el("b", {}, t),
      ),
    ),
  );
/* The real services, for the one it happens to (issue #1397). `realOf` is the address a body itself has for a service, and null when there is none: a list made by others, a form
   or a register is not the service's own page. NOTREAL are pages on a body's site that do not open the service for the reader: the state administrator's for one county, one court's own
   pages, what opens only after a login, Lånekassen's for schools, a list of forms, and an office's address. */
const NOTREAL = [
  /statsforvalteren\.no\/nb\/[a-z-]+\//,
  /domstol\.no\/no\/domstoler\//,
  /\/\/tjenester\.helsenorge\.no\//,
  /lanekassen\.no\/[\w-]+\/laresteder\//,
  /info\.altinn\.no\/skjemaoversikt\//,
  /skatteetaten\.no\/kontakt\//,
];
const realOf = (slug) => {
  const p = WD.tj[RG.slug.get(slug)]?.src.find((x) => x[2] === "own_page" && !NOTREAL.some((q) => q.test(x[1])));
  return p ? p[1] : null;
};
/* `all` in a prototype, which has no list of services to lead on to */
function realNow(i, all) {
  const e = LIV[i],
    name = (s) => DATA.services[RG.slug.get(s)][0],
    // What most people in this event use stands first
    L = [...e.s].sort((a, b) => e.us.includes(b) - e.us.includes(a)),
    top = (n) => (all ? 99 : n),
    own = L.filter(realOf),
    kom = L.filter((s) => !s.startsWith("stat-") && !realOf(s));
  return own.length || kom.length
    ? el(
        "div",
        { class: "realnow" },
        own.length
          ? el(
              "ul",
              {},
              own.slice(0, top(5)).map((s) => el("li", {}, out(realOf(s), name(s)), " ", el("small", {}, hostOf(s)))),
            )
          : null,
        own.length > top(5) ? el("p", {}, "Og " + nf(own.length - 5) + " til under «Tjenester man møter».") : null,
        kom.length ? el("p", {}, "Hos kommunen din:") : null,
        kom.length
          ? el(
              "ul",
              {},
              kom.slice(0, top(4)).map((s) => el("li", {}, name(s))),
              kom.length > top(4) ? el("li", {}, "Og " + nf(kom.length - 4) + " til under «Tjenester man møter».") : null,
            )
          : null,
      )
    : null;
}
const REALH = "Er dette deg nå? Gå til de ekte tjenestene",
  realBox = (i) => {
    const L = realNow(i, 1);
    return L ? [el("h4", {}, REALH), L] : [];
  };
const burdenFacts = (i) => {
  const b = burden(i);
  return fact([
    ["skjemaer", nf(b.forms)],
    ["koordineringer mellom organer", nf(b.co)],
    ["ganger man oppgir det samme på nytt", nf(b.again)],
    ["ganger forvaltningen sjekker det samme", nf(b.twice)],
    ["med skjemaer", hm(b.forms)],
  ]);
};
/* The way into the prototype. It stands on the event, the proposal and the prototype, however much of the card is shown */
const protoBtn = (i) =>
  el("div", { class: "racts" }, el("button", { type: "button", class: "rgo2", onclick: () => protoOpen(i) }, "Prøv prototypen"));
/* The proposal (a) and the prototype (w) as cards in the rooms */
function tellFix(id, lev) {
  const i = +id.slice(1),
    e = LIV[i],
    f = fixAt(i),
    b = burden(i),
    ev = evFlow(i);
  if (id[0] === "w")
    return [
      helpNow(e.id),
      el("p", { class: "big" }, f[1]),
      protoBtn(i),
      chainB(i, "w"),
      lev > 1 ? el("small", {}, isNew(i) ? "Det du kan bli bedt om å vise, én gang" : "Det den henter, så ingen må si det på nytt") : null,
      lev > 1
        ? el(
            "ul",
            {},
            b.know.map((c) => el("li", {}, el("b", {}, KNOWN[c][0]), isNew(i) ? null : " fra " + KNOWN[c][1])),
          )
        : null,
      kib("KI har laget prototypen. Den sender ikke noe, og den bruker ingen personopplysninger.", LDAY),
    ];
  return [
    helpNow(e.id),
    el("p", { class: "big" }, f[1]),
    protoBtn(i),
    beforeAfter(i),
    chainB(i, "a"),
    lev > 1 && ev.err.length
      ? el(
          "p",
          {},
          el("b", {}, "Mulige feil i reglene å avklare først: "),
          ev.err.slice(0, lev > 2 ? 12 : 4).flatMap((x, j) => [j ? ", " : "", rgo("e" + x, nodeN("e" + x))]),
          ev.err.length > (lev > 2 ? 12 : 4) ? " og " + (ev.err.length - (lev > 2 ? 12 : 4)) + " til." : ".",
        )
      : null,
    lev > 2
      ? el(
          "div",
          {},
          el("h4", {}, "Tjenestene det tar med"),
          el(
            "ul",
            {},
            ev.K.map((k) => el("li", {}, rgo("s" + k, DATA.services[k][0]), el("small", {}, " " + (WD.tj[k].ro.u[0] || "")))),
          ),
        )
      : null,
    kib(HOWX, LDAY),
  ];
}
function fixTies(id, add) {
  if (!hasLife()) return;
  const n = +id.slice(1),
    e = LIV[n];
  if (id[0] === "h") {
    add("a" + n, "gjør dette enklere", 2e4, 1);
    add("w" + n, "viser hvordan det kan bli", 2e4, 1);
  }
  if (id[0] === "a" || id[0] === "w") {
    add("h" + n, "hendelsen det gjelder", 2e4, 1);
    add(id[0] === "a" ? "w" + n : "a" + n, id[0] === "a" ? "viser forslaget i bruk" : "forslaget bak", 2e4, 1);
    const f = evFlow(n);
    for (const k of f.K) {
      const a = asks(DATA.services[k][4]);
      add(
        "s" + k,
        a.how === "s" ? "søknaden faller bort" : a.how === "a" ? "kommer av seg selv" : "blir tilbudt",
        a.how === "s" ? 90 : 10,
        1,
      );
      RG.sol0.forEach(
        (r, s) => (r.sol.v === DATA.services[k][4] || r.sol.n === DATA.services[k][4]) && add("l" + s, "en løsning som finnes", 50, 1),
      );
    }
    for (const [o, K] of orgsOf(f)) add("n" + o, "deler opplysninger om " + times(K.size, "tjeneste", "tjenester"), K.size, 1);
    if (id[0] === "a") for (const x of f.err.slice(0, 40)) add("e" + x, "bør avklares først", RG.err0[x].size, 1);
  }
  if (id[0] === "s") LIV.forEach((q, i) => q.s.includes(DATA.services[n][4]) && add("a" + i, "tar med tjenesten", 500, 1));
  if (id[0] === "e") LIV.forEach((q, i) => evFlow(i).err.includes(n) && add("a" + i, "bygger på regelen", 500, 1));
}
