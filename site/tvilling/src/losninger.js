/* ---- Solutions: a kind of their own, in the twin, with the departments and on a page beside the services ---- */
const SK = ["Egne prototyper", "KS", "GitHub", "Skjema i Altinn", "Andre systemer"],
  SC = ["sol", "law", "mute", "form", "reg"];
function solRows() {
  const V = surf("tjenester").rows;
  return SIX.sol.map((o, k) => ({
    id: "sol" + k,
    name: o[0],
    src: o[1],
    by: o[2] || "Ikke oppgitt",
    base2: o[3],
    dep: o[3].length ? V[o[3][0]].dep : -1,
    kind: 5,
    ai: o[4] === "demo",
    hits: [],
    changed: null,
    size: o[3].length,
    color: "sol",
    still: 1,
    sol: { ref: o[4], v: o[5], own: o[2], n: o[4] === "form" ? o[0] : null },
    fields: o[7],
    note: o[9],
    links: [null, o[6]],
    places: o[8] ? new Map(o[8].map((i) => [i, ["", 1]])) : null,
  }));
}
function solSurface(rows) {
  const V = surf("tjenester").rows;
  return {
    id: "losninger",
    name: "Løsninger",
    title: "Hvilke løsninger finnes allerede?",
    about: "Prototypene våre, KS sine løsninger, åpen kode på GitHub, skjemaer i Altinn og systemer kommunene har oppgitt.",
    src: "KS Digitals nettsider og oversikt fra august 2026, GitHub, Felles datakatalog, Altinn og prototypene våre. KI har koblet løsningene til tjenestene.",
    cats: 1,
    notime: 1,
    noDep: 1,
    from: YA,
    to: TODAY,
    min: YA,
    max: TODAY,
    rows: rows.map((x) => ({ ...x, kind: x.src, color: SC[x.src] })),
    kinds: SK.map((n, i) => [n, SC[i]]),
    kindLabel: "Hvor den finnes",
    area: (r) => (r.base2.length ? V[r.base2[0]].area : "Kan brukes i mange tjenester"),
    kpis: (rows) => [
      [nf(rows.length), "løsninger i utvalget", null, "sol"],
      [nf(new Set(rows.flatMap((r) => r.base2)).size), "tjenester har minst én", null, "svc"],
      [nf(rows.filter((r) => r.places).length), "vet vi hvilke kommuner som har oppgitt", null, "law"],
    ],
    cols: [
      { h: "Hvor den finnes", v: (r) => SK[r.kind] },
      { h: "Hvem står bak", v: (r) => r.by },
      {
        h: "Tjenester",
        v: (r) =>
          r.base2
            .map((i) => V[i].name)
            .slice(0, 3)
            .join(", ") || "–",
      },
      { h: "Kommuner", n: 1, v: (r) => (r.places ? r.places.size : null), f: (r) => (r.places ? nf(r.places.size) : "–") },
      { h: "Område", off: 1, v: (r) => r.area2 },
      SOURCE,
    ],
    sort: 3,
    geo: ["own", "old", "people", "adm"],
    views: [
      ["Kilde", "groups", "Hver prikk er en løsning."],
      ["Flater", "tree", "Trykk på en flate for å gå inn i den."],
      ["Tjenesteområde", "bars", "Hvor mange løsninger vi har funnet for hvert område."],
      ["Kart", "map", "Velg en kommune på kartet, så viser tabellen løsningene den har oppgitt."],
    ],
    group: (r) => (A.views[S.view][1] === "bars" ? r.area2 : SK[r.kind]),
    facts: (r) =>
      [
        ["Hvor den finnes", SK[r.kind]],
        ["Hvem står bak", r.by],
        ["Brukes til", r.note],
        ["Kommuner", r.places ? nf(r.places.size) + " har oppgitt den" : null],
        ["Felt i skjemaet", r.fields ? nf(r.fields) : null],
      ].filter((f) => f[1]),
    lists: (r) => [["Tjenester den er for", r.base2.map((i) => V[i])]],
    mark: [
      "KI har koblet løsningene",
      "KI har lest hva løsningen gjør og koblet den til tjenestene. Navn, eier og lenke er kildenes egne.",
      ...madeBy("six.json sol", "28. desember 2026", OPUS),
    ],
    actions: [
      {
        id: "mange",
        name: (L) => nf(L.length) + " systemer er oppgitt av over 100 kommuner",
        rows: (r) => r.places && r.places.size > 100,
        fact: (L) => L.map((r) => r.name + " (" + nf(r.places.size) + ")").join(", ") + ", ifølge KS.",
        read: "Det som er i bruk mange steder, kan kobles til én gang og virke for alle.",
        ask: "Spør leverandøren og KS om hvilke koblinger som finnes før dere lager noe eget.",
      },
      {
        id: "kode",
        name: (L) => nf(L.length) + " løsninger har åpen kode",
        rows: (r) => r.kind === 2,
        fact: (L) => "Koden til " + nf(L.length) + " av løsningene ligger på GitHub.",
        read: "Kommunen kan prøve dem uten å kjøpe noe, men trenger noen som kan drifte dem.",
        ask: "Se om en kommune som ligner, vil prøve sammen med dere.",
      },
      {
        id: "proto",
        name: (L) => nf(L.length) + " prototyper kan prøves nå",
        rows: (r) => r.kind === 0,
        fact: (L) => "KI har laget " + nf(L.length) + " prototyper av tjenester fra søknad til vedtak.",
        read: "De viser hvordan reglene kan bli til en enklere tjeneste. Sakene er oppdiktet.",
        ask: "Prøv en av dem, og skriv ned hva som mangler for deres kommune.",
      },
    ],
  };
}
function addSolutions() {
  const rows = solRows(),
    T = surf("tvillingen"),
    V = surf("tjenester").rows,
    L0 = T.lists,
    F0 = T.facts;
  T.river.forEach((x) =>
    Object.assign(x, { kind: 6, dep: -1, hits: [], still: 1, changed: null, size: 0, color: x.side, links: [null, null] }),
  );
  T.rows.push(...rows, ...T.river);
  T.kinds.push(KIND[5], KIND[6]);
  T.cols.push(
    {
      h: "Milliarder kroner",
      n: 1,
      off: 1,
      mo: 1,
      v: (r) => (r.a ? r.a[A.riverAt(S.t)] : null),
      f: (r) => (r.a ? nf(r.a[A.riverAt(S.t)], 1) : "–"),
    },
    {
      h: "Året før",
      n: 1,
      off: 1,
      mo: 1,
      v: (r) => (r.a ? (r.a[A.riverAt(S.t) - 1] ?? null) : null),
      f: (r) => (r.a && r.a[A.riverAt(S.t) - 1] != null ? nf(r.a[A.riverAt(S.t) - 1], 1) : "–"),
    },
  );
  T.lists = (r) => (r.sol ? [["Tjenester den er for", r.base2.map((i) => V[i])]] : L0(r));
  T.facts = (r) =>
    r.sol
      ? [
          ["Type", "Løsning"],
          ["Hvor den finnes", SK[r.src]],
          ["Hvem står bak", r.by],
          ["Kommuner", r.places ? nf(r.places.size) + " har oppgitt den" : null],
        ].filter((f) => f[1])
      : F0(r);
  const X = solSurface(rows);
  X.rows.forEach((r) => (r.area2 = X.area(r)));
  X.area = (r) => r.area2;
  U.push(X);
}
