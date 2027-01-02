/* ---- Solutions: a kind of their own, in the twin, with the departments and on a page beside the services ---- */
/* The classes, from what is in use to what is only tried out. SIXK is the class of each source in six.json. */
let SOLF = null,
  EVF = null; // the life events of the build, with the proposals and prototypes AI has made for them
const SOLH = "Type løsning",
  SKC = [
    ["Skjemaer", "form"],
    ["Statens løsninger", "svc"],
    ["Datadeling i staten", "reg"],
    ["Nasjonale fellesløsninger", "law"],
    ["Fra KS", "in"],
    ["Systemer i kommunene", "guide"],
    ["Åpen kode", "mute"],
    ["Prototyper", "sol"],
  ],
  SK = SKC.map((k) => k[0]),
  SC = SKC.map((k) => k[1]),
  SIXK = [7, 4, 6, 0, 5],
  /* What we know of whether it is in use, in the words of the one who says it */
  solState = (r) =>
    r.src === 7
      ? "Prototype, ikke i drift"
      : /^under utvikling$/i.test(r.note || "")
        ? "Under utvikling"
        : r.src === 1 || r.src === 2
          ? "Ferdig eller aktiv"
          : r.src === 6
            ? "Åpen kode"
            : r.src === 5 && !r.places
              ? "Ikke oppgitt"
              : "I bruk",
  ALTR = "https://platform.altinn.no/resourceregistry/api/v1/resource/resourcelist";
/* The state's own solutions, as its agencies have entered them in Altinn's register, and the common ones Digdir lists. Read by a program: no name is ours. */
async function readSol() {
  [SOLF, EVF] = await Promise.all([getF("losninger.json").catch(() => null), getF("liv.json").catch(() => null)]);
}
function solRows() {
  const V = surf("tjenester").rows,
    P0 = "https://forvaltningstvilling.no/";
  const who = (o) => (o[4] === "demo" ? "Laget av KI. Ikke validert" : o[2]),
    row = (x) => ({ base2: [], dep: -1, kind: 5, hits: [], changed: null, size: 0, color: "sol", still: 1, places: null, ...x });
  const R = SIX.sol.map((o) =>
    row({
      name: o[0],
      src: SIXK[o[1]],
      by: who(o) || "Ikke oppgitt",
      base2: o[3],
      dep: o[3].length ? V[o[3][0]].dep : -1,
      ai: o[4] === "demo",
      size: o[3].length,
      sol: { ref: o[4], v: o[5], own: who(o), n: o[4] === "form" ? o[0] : null },
      fields: o[7],
      note: o[9],
      links: [null, o[6]],
      places: o[8] ? new Map(o[8].map((i) => [i, ["", 1]])) : null,
    }),
  );
  for (const [name, by, api, note, url, day, m] of SOLF?.state || [])
    R.push(
      row({ name, by, src: api ? 2 : 1, note, dep: minNo(m), day, links: [null, url || ALTR], sol: { ref: "stat", v: R.length, own: by } }),
    );
  for (const [name, group, note, url] of SOLF?.common || [])
    R.push(
      row({
        name,
        by: "Digitaliseringsdirektoratet",
        src: 3,
        note,
        group,
        dep: minNo(SOLF.ministry),
        links: [null, url],
        sol: { ref: "felles", v: R.length, own: "Digdir" },
      }),
    );
  const at = new Map(DATA.services.map((s, k) => [s[4], k]));
  for (const e of EVF?.e || []) {
    const [p] = e.p,
      I = e.s.map(([s]) => at.get(s)).filter((k) => k != null);
    R.push(
      row({
        name: p.w,
        by: "Laget av KI. Ikke validert",
        src: 7,
        ai: 1,
        note: p.t,
        event: e.w,
        base2: I,
        size: I.length,
        dep: I.length ? V[I[0]].dep : -1,
        links: [null, P0],
        sol: { ref: "liv", v: e.id, own: "KI" },
      }),
    );
  }
  R.forEach((r, k) => (r.id = "sol" + k));
  return R;
}
/* One body under two names in two registers (issue #1556). Oppgaveregisteret names the owner of its forms «Arbeids- og Velferdsetaten», with organisation number 889640782;
   Altinn's resource register names the same number «Arbeids- og velferdsetaten (NAV)», and the page calls that one Nav (tvilling_pack/solutions.py, CALLED). Enhetsregisteret has
   889640782 as ARBEIDS- OG VELFERDSETATEN. Only a name the registers tie to the same number is joined; NAVN says why, beside the column. */
const SAMEBODY = { "Arbeids- og Velferdsetaten": "Nav" },
  NAVN =
    "«Nav» er også skjemaene Oppgaveregisteret oppgir for «Arbeids- og Velferdsetaten». Begge registrene, Oppgaveregisteret og Altinns ressursregister, oppgir organisasjonsnummer 889640782 for dem, og Enhetsregisteret har det nummeret som Arbeids- og velferdsetaten.";
/* A ministry by its name, as the register writes it */
const minNo = (name) => (name ? DATA.dep.findIndex((_, i) => depName(i) === name) : -1);
/* The forms of the register are a class of solutions too. In the twin the ones that rest on a rule are there already, by the number of the form. */
function formRows() {
  const T = surf("tvillingen"),
    no = (u) => /skjema\/([^/?]+)/.exec(u || "")?.[1],
    at = new Map(T.rows.filter((r) => r.kind === 4).map((r) => [DATA.docs[r.i][4].split(":").pop(), r]));
  return surf("skjemaer").rows.map((f, k) => {
    const t = at.get(no(f.links[1]));
    return {
      id: "lf" + k,
      in: !!t,
      name: f.name,
      by: SAMEBODY[f.owner] || f.owner,
      src: 0,
      note: f.why,
      hours: f.hours,
      base2: [],
      dep: t ? t.dep : -1,
      kind: 5,
      hits: [],
      changed: f.changed,
      size: 0,
      color: "form",
      still: 1,
      places: null,
      links: f.links,
      sol: { ref: "skjema" },
      spec: { t: "form", k },
    };
  });
}
function solSurface(rows) {
  const V = surf("tjenester").rows;
  return {
    id: "losninger",
    name: "Løsninger",
    title: "Hvilke løsninger finnes allerede?",
    about: "Skjemaer, statens egne løsninger, fellesløsninger, systemer i kommunene, åpen kode og prototypene våre.",
    src: "Oppgaveregisteret, Altinns ressursregister, Digdirs oversikt over fellesløsninger, KS Digitals nettsider og oversikt fra august 2026, GitHub, Felles datakatalog og prototypene våre. KI har koblet løsningene til tjenestene.",
    cats: 1,
    notime: 1,
    noDep: 1,
    from: YA,
    to: TODAY,
    min: YA,
    max: TODAY,
    rows: rows.map((x) => ({ ...x, kind: x.src, color: SC[x.src] })),
    kinds: SK.map((n, i) => [n, SC[i]]),
    kindLabel: "Type løsning",
    area: (r) => (r.base2.length ? V[r.base2[0]].area : "Kan brukes i mange tjenester"),
    kpis: (rows) => [
      [nf(rows.length), "løsninger i utvalget", null, "sol"],
      [nf(new Set(rows.flatMap((r) => r.base2)).size), "tjenester har minst én", null, "svc"],
      [nf(rows.filter((r) => /^(I bruk|Ferdig eller aktiv)$/.test(solState(r))).length), "er i bruk eller ført som ferdige", null, "law"],
      [nf(rows.filter((r) => r.kind === 7).length), "er prototyper, ikke i drift", null, "form"],
    ],
    cols: [
      { h: SOLH, role: "kind", v: (r) => SK[r.kind], wd: 210 },
      { h: "Status", v: solState },
      { h: "Hvem står bak", tip: NAVN, v: (r) => r.by },
      { h: "Hva den er til", t: "text", wd: 300, v: (r) => r.note || "–" },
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
    sort: 5,
    geo: ["own", "old", "people", "adm"],
    views: [
      ["Type", "groups", "Hver prikk er en løsning."],
      ["Flater", "tree", "Trykk på en flate for å gå inn i den."],
      ["Tjenesteområde", "bars", "Hvor mange løsninger vi har funnet for hvert område."],
      ["Kart", "map", "Velg en kommune på kartet, så viser tabellen løsningene den har oppgitt."],
    ],
    group: (r) => (A.views[S.view][1] === "bars" ? r.area2 : SK[r.kind]),
    facts: (r) =>
      [
        ["Type løsning", SK[r.kind]],
        ["Status", solState(r)],
        ["Hvem står bak", r.by],
        ["Livshendelse", r.event],
        ["Hva den er til", r.note],
        ["Timer i året", r.hours ? nf(r.hours) : null],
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
        rows: (r) => r.kind === 6,
        fact: (L) => "Koden til " + nf(L.length) + " av løsningene ligger på GitHub.",
        read: "Kommunen kan prøve dem uten å kjøpe noe, men trenger noen som kan drifte dem.",
        ask: "Se om en kommune som ligner, vil prøve sammen med dere.",
      },
      {
        id: "proto",
        name: (L) => nf(L.length) + " prototyper kan prøves nå",
        rows: (r) => r.kind === 7,
        fact: (L) => "KI har laget " + nf(L.length) + " prototyper av tjenester og livshendelser.",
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
    ...solTab(),
    {
      h: "Milliarder kroner",
      hw: () => "Milliarder kroner i " + DATA.money.years[A.riverAt(S.t)],
      n: 1,
      off: 1,
      mo: 1,
      v: (r) => (r.a ? r.a[A.riverAt(S.t)] : null),
      f: (r) => (r.a ? nf(r.a[A.riverAt(S.t)], 1) : "–"),
    },
    {
      h: "Året før",
      u: "mrd. kr",
      hw: () => (A.riverAt(S.t) ? "Milliarder kroner i " + DATA.money.years[A.riverAt(S.t) - 1] : "Året før"),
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
          ["Type løsning", SK[r.src]],
          ["Status", solState(r)],
          ["Hvem står bak", r.by],
          ["Livshendelse", r.event],
          ["Hva den er til", r.note],
          ["Kommuner", r.places ? nf(r.places.size) + " har oppgitt den" : null],
        ].filter((f) => f[1])
      : F0(r);
  const X = solSurface(rows);
  X.rows.forEach((r) => (r.area2 = X.area(r)));
  X.area = (r) => r.area2;
  U.push(X);
}
/* The columns that say what a solution is, for the surfaces that show other things as well */
const solTab = () => [
  { h: SOLH, off: 1, wd: 210, v: (r) => solClass(r) },
  { h: "Status", off: 1, v: (r) => (r.kind === 4 ? "I bruk" : r.sol ? solState(r) : null) },
  { h: "Hvem står bak", off: 1, v: (r) => r.by || null },
  { h: "Hva den er til", off: 1, t: "text", wd: 300, v: (r) => (r.sol ? r.note : null) },
  {
    h: "Kommuner",
    off: 1,
    n: 1,
    v: (r) => (r.sol && r.places ? r.places.size : null),
    f: (r) => (r.sol && r.places ? nf(r.places.size) : "–"),
  },
];
/* Forms and solutions are one theme. When it is chosen, its classes stand beside it, and each narrows the rows. */
const isSol = () => S.kinds.size > 0 && [...S.kinds].every((k) => k === 4 || k === 5),
  hasSol = () => A.kinds[4]?.[0] === "Skjema" && A.kinds[5]?.[0] === "Løsning" && !!colBy(SOLH),
  solCols = () => {
    const I = [SOLH, "Status", "Hvem står bak", "Hva den er til", "Departement", "Kommuner"]
      .map((h) => A.cols.findIndex((c) => c.h === h))
      .filter((i) => i >= 0);
    S.cols = new Set(I);
    S.ord = I;
    S.sort = I.at(-1);
    S.desc = true;
  };
/* They have a line of their own under the choices, so that all of them are seen */
function solLine() {
  const on = A.id === "losninger" || (hasSol() && isSol());
  let L = $("subk");
  if (!L && !on) return;
  if (!L) $("bar").after((L = el("div", { id: "subk" })));
  L.hidden = !on;
  const at = [...L.querySelectorAll("button")].indexOf(document.activeElement);
  L.replaceChildren(...(on ? [solChips()] : []));
  if (at >= 0) L.querySelectorAll("button")[at]?.focus({ preventScroll: true });
}
function solChips() {
  const c = colBy(SOLH),
    f = fOf(c)?.in,
    N = new Map();
  for (const r of A.rows) if (through(r, c)) N.set(solClass(r), (N.get(solClass(r)) || 0) + 1);
  return el(
    "span",
    { class: "subk", role: "group", "aria-label": SOLH },
    SKC.map(([w, col]) =>
      N.get(w) || f?.includes(w)
        ? el(
            "button",
            {
              type: "button",
              class: "chip",
              "aria-pressed": !!f?.includes(w),
              style: "--c:var(--" + col + ")",
              onclick: () => {
                const L = f?.includes(w) ? f.filter((x) => x !== w) : [...(f || []), w];
                setF(c, L.length ? { in: L } : null);
              },
            },
            w + " ",
            el("small", {}, nf(N.get(w) || 0)),
          )
        : null,
    ),
  );
}
/* The class of a row, on any surface that has both forms and solutions */
const solClass = (r) => (r.sol ? SK[r.src] : r.kind === 4 && (r.i != null || r.o) ? SK[0] : null);
/* When the forms are there: they are the first class. Those the twin lacks, for they rest on no rule we have, come into it here, so that both count the same. */
function addForms() {
  const X = surf("losninger"),
    T = surf("tvillingen"),
    F = formRows(),
    own = new Map(T.rows.filter((r) => r.kind === 4).map((r) => [DATA.docs[r.i][4].split(":").pop(), r]));
  F.forEach((f) => {
    const t = own.get(/skjema\/([^/?]+)/.exec(f.links[1] || "")?.[1]);
    if (t) t.by = f.by;
  });
  X.rows.push(...F.map((x) => ({ ...x, kind: 0, area2: "Skjemaer" })));
  const out = F.filter((f) => !f.in);
  T.rows.push(...out);
  // The count of forms on the front page is short of these, and its caveat says so (issue #1308)
  if (out.length && T.src && !T.src.includes(" ikke som skjemaer.")) T.src += " " + formsOutWords(out.length, F.length);
}
const formsOutWords = (n, all) =>
  nf(n) + " av " + nf(all) + " skjemaer bygger ikke på en lov eller forskrift i dataene våre. De står i tabellen som løsninger, ikke som skjemaer.";
/* The window for a solution the state has, one of Digdir's common ones, or a prototype of an event */
function solWin(o, Z) {
  const e = o.sol.ref === "liv" ? EVF.e.find((x) => x.id === o.sol.v) : null,
    felles = o.sol.ref === "felles",
    T = o.base2.map((i) => surf("tjenester").rows[i]);
  return {
    r: o,
    A: Z,
    type: SK[o.src],
    name: o.name,
    ai: e ? ["", "KI har laget forslaget og prototypen.", LDAY] : null,
    src: e ? null : [o.links[1], o.links[1] === ALTR ? "Åpne Altinns register" : "Åpne hos " + (felles ? "Digdir" : o.by)],
    facts: [
      ["Hvem står bak", o.by],
      ["Status", solState(o)],
      e ? ["Livshendelse", e.w] : null,
      o.group ? ["Gruppe", o.group] : null,
      o.day ? ["Sist oppdatert i registeret", dn(o.day)] : null,
    ].filter(Boolean),
    raw: { navn: o.name, type: SK[o.src], eier: o.by, status: solState(o), beskrivelse: o.note, lenke: e ? null : o.links[1] },
    tabs: [
      [
        "om",
        "Hva den gjør",
        0,
        [
          el("p", {}, o.note || "Registeret sier ikke hva den gjør."),
          e
            ? el(
                "div",
                { class: "acts" },
                el(
                  "button",
                  {
                    type: "button",
                    class: "pri",
                    onclick: () => {
                      $("dlg").close();
                      protoGo(o.sol.v);
                    },
                  },
                  "Prøv prototypen",
                ),
              )
            : el(
                "p",
                { class: "soft" },
                felles
                  ? "Slik beskriver Digdir den. "
                  : "Slik beskriver etaten den i Altinns ressursregister, som fører den som ferdig eller aktiv. Registeret viser hva man kan få tilgang til gjennom Altinn, så etatene har også løsninger som ikke står her. ",
                out(SOLF.src[felles ? 1 : 0][1], SOLF.src[felles ? 1 : 0][0]),
              ),
        ],
      ],
      ...(T.length
        ? [["tjeneste", "Tjenestene den er for", T.length, [kib("KI har koblet løsningene til tjenestene."), ulist(T, (r) => rowLink(r))]]]
        : []),
    ],
  };
}
/* A prototype of an event lives in the citizen's journey, so one goes there first */
async function protoGo(id) {
  if (A.id !== "borgerreisen")
    await new Promise((r) => {
      addEventListener("hashchange", () => setTimeout(r, 0), { once: true });
      location.hash = "borgerreisen";
    });
  // The rooms of the journey are built when it is drawn the first time
  for (let n = 0; n < 60 && !$("rpro"); n++) await new Promise((r) => setTimeout(r, 100));
  const i = LIV.findIndex((e) => e.at === id);
  if (!$("rpro") || i < 0) return;
  lifeGo("h" + i);
  setTimeout(() => protoOpen(i), 900);
}
