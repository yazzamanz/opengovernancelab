/* ---- «Krav fra staten» (issue #1356): what the state asks of every kommune. The sum of it, the money that came with it, and what is left to decide locally.
   The picture and the table under it are one: every bar puts the rows behind it in the table. The rows come from krav.json, made by the build. ---- */
let KRAV = null;
const KRK = [
    ["Endret krav", "in"],
    ["Mulig plikt i lov", "law"],
    ["Mulig plikt i forskrift", "reg"],
    ["Krav i rundskriv", "guide"],
    ["Rapportering", "form"],
    ["På vei", "sol"],
  ],
  KRE = { new_duty: "Nytt krav", stricter: "Strengere krav", eased: "Lettere krav", removed: "Fjernet krav", may: "Kan, må ikke", possible: "Mulig endring", not_read: "Ikke lest" },
  KRNEW = ["Nytt krav", "Strengere krav"],
  KRGONE = ["Lettere krav", "Fjernet krav"],
  KRM = {
    paid: "Penger følger med",
    fee: "Kan dekkes av gebyr",
    within_budget: "Skal tas av dagens budsjett",
    small_cost: "Staten sier det koster lite",
    extra_cost: "Koster mer, ikke sagt hvem som betaler",
    silent: "Staten sier ikke noe",
  },
  // What a kommune may have to pay for itself: the state says there is a cost, or that it must be found in today's budget, or nothing at all. Money can still come through the general grant.
  KRBARE = [KRM.extra_cost, KRM.within_budget, KRM.silent],
  KRH = { all: "Alle kommuner", some: "Kommuner som har slike saker", opt_in: "Kommuner som velger ordningen", one: "Én bestemt kommune" },
  KRW = {
    procedure: "Saksbehandling",
    service: "Tjenester til folk",
    plan_report: "Planer og rapporter",
    money: "Penger ut eller inn",
    control: "Tilsyn og kontroll",
    cooperation: "Samarbeid",
    digital: "Digitale løsninger",
    staff: "Ansatte",
    other: "Annet",
  },
  KRS = ["Rundskrivet sier det samme som loven", "Rundskrivet går lenger enn loven", "Står bare i rundskrivet", "To KI-lesninger er uenige"],
  KRROOM = [KRS[1], KRS[2]],
  // How far it has come on the day it is read here: a deadline that has passed is a consultation that is over, and a day that has come is a demand in force
  KRT = { adopted: "Vedtatt, gjelder ikke ennå", bill: "Forslag i Stortinget", consultation: "På høring", over: "Høringen er over", asked: "Stortinget har bedt om det", signalled: "Varslet av staten", now: "Gjelder nå" },
  KRAHEAD = Object.values(KRT).slice(0, -1),
  krStage = (t, dl, from) => KRT[t === "consultation" && !(dl >= TODAY) ? "over" : t === "adopted" && from != null && from <= TODAY ? "now" : t],
  KRR = ["Rapport uten oppgitt lov", "Rapport med oppgitt lov"],
  KRZ = { small: "Lite", medium: "Middels", large: "Mye" },
  // Who read it and when: the circulars were read by other models and on other days than the acts
  krMark = (p) => (p === "cs" && KRAV.cm ? [say(num(KRAV.cm[1])), KRAV.cm[0]] : madeBy("krav.json " + p, "30. desember 2026", OPUS)),
  KRMK = {
    n: ["KI har lest høringer, lovforslag og budsjettet, skrevet hva som er foreslått, og hvor langt det var kommet. Sitatet er kildens eget. Forslag kan bli endret eller falle bort."],
    c: ["KI har lest rundskrivet, skrevet hva det krever og holdt det opp mot loven. Sitatet er kildens eget."], p: ["KI har funnet at paragrafen kan være en plikt for kommunen. Ordene er lovens egne."],
  };
function kravRows() {
  const D = DATA.docs,
    dep = (i) => (i == null ? -1 : D[i][2]),
    law = (i) => (i == null ? null : lawN2(D[i][0])),
    row = (x) => ({ hits: [], changed: null, size: 1, still: 1, places: null, ...x, base: x.l == null ? [] : [x.l], dep: x.dep ?? dep(x.l), color: KRK[x.kind][1] }),
    // The section at Lovdata, as the law's own window links to it
    url = (i, s) => (i == null ? null : hrefs(D[i])[1] + (s && /^\d/.test(s) ? "/%C2%A7" + encodeURIComponent(s) : ""));
  return [
    ...KRAV.d.map((d, k) =>
      row({
        id: "krd" + k,
        kind: 0,
        name: d.n,
        l: d.l,
        ai: 1,
        law: d.ln,
        sec: d.s,
        ef: KRE[d.e],
        year: +d.a[0].slice(0, 4),
        act: d.a,
        force: d.f,
        area3: d.o,
        reach: KRH[d.h],
        work: KRW[d.k],
        load: KRZ[d.z],
        why: d.y,
        words: d.q,
        stands: d.w,
        money: KRM[d.m[0]],
        mq: d.m[1],
        ms: [d.m[2], d.m[3]],
        but: d.x,
        links: [null, d.a[2]],
      }),
    ),
    ...KRAV.p.map(([l, s, , w, ai, not], k) =>
      row({
        id: "krp" + k,
        kind: D[l][1] === 1 ? 2 : 1,
        name: law(l) + (s ? " § " + s : ""),
        l,
        ai,
        mk: ai && [, ...KRMK.p, ...krMark("p")],
        prog: !ai,
        law: law(l),
        sec: s,
        words: w,
        reach: not ? "Paragrafen nevner ikke kommunen" : "Kommunen er nevnt",
        links: [null, url(l, s)],
      }),
    ),
    ...KRAV.c.map(([c, l, s, w, q, st, at, diff, u], k) =>
      row({
        id: "krc" + k,
        kind: 3,
        name: w,
        l,
        ai: 1,
        mk: [, ...KRMK.c, ...krMark("cs")],
        law: law(l),
        sec: s,
        words: q,
        room: KRS[at],
        diff,
        strength: st,
        by: KRAV.cs[c][1],
        circ: KRAV.cs[c],
        links: [null, u || KRAV.cs[c][3]],
      }),
    ),
    /* The register gives 0 minutes electronically for a report that goes on paper alone; then its minutes by hand are the time (issue #1556). Neither is no time, not 0. */
    ...KRAV.r.map(([n, by, times, min, , bases, what, u, on, hand], k) =>
      row({
        id: "krr" + k,
        kind: 4,
        name: n,
        l: null,
        by: by === by.toUpperCase() ? up1(by.toLowerCase()) : by,
        room: KRR[bases ? 1 : 0],
        times,
        min: +min || +hand || null,
        hand: !+min && +hand > 0,
        words: what,
        on,
        links: [null, u],
      }),
    ),
    ...(KRAV.n || []).map((d, k) => {
      const dl = d.d && num(d.d),
        from = d.f && num(d.f);
      return row({
        id: "krn" + k,
        kind: 5,
        name: d.n,
        l: null,
        ai: 1,
        mk: [, ...KRMK.n, ...krMark("n")],
        law: d.ln && up1(d.ln),
        ef: KRE[d.e],
        area3: d.o,
        stage: krStage(d.t[0], dl, from),
        stw: d.t[1],
        dl: dl >= TODAY ? dl : null, // a deadline that has passed is told in the row's own window, and never stands first in the table
        gone: dl && dl < TODAY ? dl : null,
        force: d.t[0] === "adopted" ? (from ? ["dated", d.f] : ["not_decided"]) : null,
        reach: d.b ? "Kommuner og fylkeskommuner" : "Kommuner",
        today: d.y,
        words: d.q,
        doc: d.u[0],
        links: [null, d.u[1]],
      });
    }),
  ];
}
const krForce = (r) =>
    !r.force
      ? null
      : r.force[0] === "in_force"
        ? "Gjelder nå"
        : r.force[0] === "dated"
          ? say(num(r.force[1]))
          : "Dato er ikke bestemt",
  krOwn = (r) => (store.lock && r.l != null ? new Map(KOM.law[komAt(store.lock)] || []).get(r.l) || 0 : null);
function kravSurface() {
  const none = (v) => v ?? "–";
  return {
    id: "krav",
    name: "Krav fra staten",
    title: "Hva krever staten av kommunene?",
    about: "Krav i lov, forskrift og rundskriv, rapportering til staten, og det som er endret siden 2024.",
    src: "Lovdata har lovene og forskriftene. Regjeringen har lovforslagene og rundskrivene. Oppgaveregisteret har rapporteringene, og Kommunal- og distriktsdepartementet har tabellen over rammetilskuddet. KI har lest lovene, rundskrivene og høringene.",
    notime: 1,
    from: YA,
    to: TODAY,
    min: YA,
    max: TODAY,
    rows: kravRows(),
    kinds: KRK,
    kindLabel: "Type",
    kpis: (rows) => {
      const n = (f) => nf(rows.filter(f).length);
      if (rows.length && rows.every((r) => r.kind === 5))
        return [
          [n((r) => KRNEW.includes(r.ef)), "nye eller strengere krav på vei", null, "in"],
          [n((r) => KRGONE.includes(r.ef)), "lettere eller fjernet", null, "guide"],
          [n((r) => r.stage === KRT.consultation), "kan dere svare på nå", null, "sol"],
          [n((r) => r.ef === KRE.possible), "mulige endringer", null, "mute"],
        ];
      return [
        [n((r) => !r.kind && KRNEW.includes(r.ef)), "nye eller strengere krav", null, "in"],
        [n((r) => !r.kind && KRGONE.includes(r.ef)), "lettere eller fjernet", null, "guide"],
        [n((r) => r.kind === 1 || r.kind === 2), "mulige plikter i dag", null, "law"],
        [n((r) => KRROOM.includes(r.room)), "krav bare i rundskriv eller strengere der", null, "reg"],
      ];
    },
    cols: [
      { h: "Type", role: "kind", v: (r) => KRK[r.kind][0], wd: 170 },
      { h: "Inn eller ut", ki: 2, t: "cat", wd: 140, g: "Lover", v: (r) => none(r.ef) },
      ...(KRAV.n
        ? [
            { h: "Hvor langt det har kommet", ki: 2, t: "cat", wd: 220, g: "Lover", v: (r) => none(r.stage) },
            { h: "Frist for svar", n: 1, wd: 140, g: "Lover", tip: "Siste dag dere kan svare på høringen.", v: (r) => r.dl ?? null, f: (r) => (r.dl == null ? "–" : say(r.dl)) },
            { h: "Slik er det i dag", ki: 2, t: "text", off: 1, wd: 300, g: "Lover", v: (r) => none(r.today) },
            { h: "Dokument", t: "cat", off: 1, wd: 280, g: "Lover", v: (r) => none(r.doc) },
          ]
        : []),
      { h: "Penger", ki: 2, t: "cat", wd: 220, g: "Økonomi", tip: "Det staten sier i lovforslaget. Ofte gjelder det hele loven, ikke bare dette kravet.", v: (r) => none(r.money) },
      { h: "Staten skriver om pengene", t: "text", wd: 340, g: "Økonomi", v: (r) => none(r.mq) },
      { h: "Hvor fast er kravet?", ki: 1, kw: () => kiWords(...krMark("cs")) + ".", t: "cat", wd: 270, g: "Lover", v: (r) => none(r.room) },
      { h: "Hva som er annerledes", ki: 1, kw: () => kiWords(...krMark("cs")) + ".", t: "text", wd: 340, g: "Lover", v: (r) => none(r.diff) },
      { h: "Vedtatt", t: "cat", wd: 116, g: "Lover", v: (r) => none(r.year && String(r.year)) },
      { h: "Gjelder fra", t: "cat", wd: 150, g: "Lover", v: (r) => none(krForce(r)) },
      { h: "Område", ki: 2, t: "cat", wd: 190, g: "Tjenester", v: (r) => none(r.area3) },
      { h: "Lov", t: "text", wd: 200, g: "Lover", v: (r) => none(r.law) },
      { h: "Paragraf", t: "text", wd: 124, g: "Lover", v: (r) => (r.sec ? "§ " + r.sec : "–") },
      { h: "Hvem det gjelder", ki: 2, t: "cat", wd: 210, g: "Demografi", v: (r) => none(r.reach) },
      { h: "Arbeid", ki: 2, t: "cat", off: 1, wd: 110, g: "Forenkling", tip: "Et anslag over hvor mye arbeid kravet gir kommunen. Ikke målt.", v: (r) => none(r.load) },
      { h: "Hva slags arbeid", ki: 2, t: "cat", off: 1, wd: 170, g: "Forenkling", v: (r) => none(r.work) },
      { h: "Kildens egne ord", t: "text", off: 1, wd: 360, g: "Lover", v: (r) => none(r.words) },
      { h: "Ganger i året", n: 1, off: 1, wd: 120, g: "Forenkling", v: (r) => r.times ?? null, f: (r) => (r.times == null ? "–" : nf(r.times)) },
      {
        h: "Minutter per rapport",
        n: 1,
        off: 1,
        wd: 150,
        g: "Forenkling",
        tip: "Registerets anslag for én innsending, sendt elektronisk. Der registeret ikke har tid for å sende elektronisk, er det anslaget for å gjøre det for hånd.",
        v: (r) => r.min ?? null,
        f: (r) => (r.min == null ? "–" : nf(r.min)),
      },
      { h: "Hvem ber om det", t: "cat", off: 1, wd: 230, g: "Annet", v: (r) => none(r.by) },
      {
        h: "Egne forskrifter etter loven",
        n: 1,
        off: 1,
        wd: 170,
        g: "Lover",
        tip: "Hvor mange lokale forskrifter kommunen du jobber med, har etter samme lov.",
        v: krOwn,
        f: (r) => (krOwn(r) == null ? "–" : nf(krOwn(r))),
      },
      SOURCE,
    ],
    sort: 6,
    views: [
      ["Oversikt", "desk", ""],
      ["Område", "bars", "Hvor mange krav det er på hvert område, i utvalget."],
      ["Type", "groups", "Hver prikk er ett krav."],
    ],
    group: (r) => (A.views[S.view][1] === "bars" ? r.area3 || KRK[r.kind][0] : KRK[r.kind][0]),
    facts: (r) =>
      [
        ["Type", KRK[r.kind][0]],
        ["Inn eller ut", r.ef],
        ["Hvor langt det har kommet", r.stage && r.stage + ". " + r.stw + "."],
        ["Frist for svar", r.dl == null ? null : say(r.dl)],
        ["Fristen gikk ut", r.gone && say(r.gone)],
        ["Slik er det i dag", r.today],
        ["Hva det betyr", r.why],
        ["Lov", r.law && r.law + (r.sec ? " § " + r.sec : "")],
        ["Kildens egne ord", r.words && "«" + r.words + "»"],
        ["Gjelder fra", krForce(r)],
        ["Hvem det gjelder", r.reach],
        ["Arbeid for kommunen", r.load && r.load + ". " + r.work],
        ["Penger", r.money],
        ["Staten skriver", r.mq && el("span", {}, "«" + r.mq + "» ", r.ms[1] ? out(r.ms[1], r.ms[0]) : r.ms[0])],
        ["Innvending", r.but],
        ["Hvor fast er kravet?", r.room],
        ["Hva som er annerledes", r.diff],
        ["Rundskriv", r.circ && out(r.circ[3], r.circ[0])],
        ["Dokument", r.doc && out(r.links[1], r.doc)],
        ["Hvem ber om det", r.by],
        ["Ganger i året", r.times == null ? null : nf(r.times)],
        ["Minutter per rapport", r.min == null ? null : nf(r.min) + (r.hand ? " for hånd" : "") + ", etter registerets anslag"],
        ["Funnet av", r.prog ? "et program. Ikke validert" : null],
        ["Vedtatt i", r.act && out(r.act[2], r.act[1])],
      ].filter((f) => f[1]),
    lists: (r) => [["Loven", r.base.map((i) => surf("tvillingen").rows[i])]],
    mark: ["KI har skrevet kravene med egne ord", "KI har lest lovene, lovforslagene og rundskrivene og skrevet hva som kreves. Sitatene og lenkene er kildenes egne.", ...krMark("d")],
    actions: [
      {
        id: "bare",
        name: (L) => nf(L.length) + " nye krav kan kommunene måtte betale selv",
        rows: (r) => KRNEW.includes(r.ef) && KRBARE.includes(r.money),
        fact: (L) => "I lovforslagene til " + nf(L.length) + " av kravene står det at de koster mer eller skal tas av dagens budsjett, eller det står ikke noe om penger.",
        read: "Kostnaden kan havne i kommunens eget budsjett uten at noen har bestemt det lokalt.",
        ask: "Spør økonomiavdelingen hva kravene koster hos dere, og ta det opp med KS.",
      },
      {
        id: "vent",
        name: (L) => nf(L.length) + " krav er vedtatt, men har ikke fått dato",
        rows: (r) => !r.kind && KRNEW.includes(r.ef) && r.force[0] === "not_decided",
        fact: (L) => "Lovene bak " + nf(L.length) + " krav er vedtatt, men staten har ikke bestemt når de skal gjelde.",
        read: "Dere har tid til å forberede dere, men vet ikke hvor lenge.",
        ask: "Velg hvem som følger med på datoen, og finn ut hvilke rutiner som må endres.",
      },
      {
        id: "bareher",
        name: (L) => nf(L.length) + " krav står bare i et rundskriv",
        rows: (r) => r.room === KRS[2],
        fact: (L) => "KI fant ikke " + nf(L.length) + " av kravene i loven rundskrivet handler om.",
        read: "De kan følge av en annen lov, eller være råd fra staten som dere kan velge å løse på en annen måte.",
        ask: "Spør departementet eller Statsforvalteren hvilken lov kravet bygger på.",
      },
    ],
  };
}
QS.krav = [
  {
    id: "sum",
    n: "Nye krav",
    t: "Hva er lagt på kommunene, og hva er tatt bort?",
    who: "Kommunalledelse og folkevalgte",
    a: "Tabellen viser alle krav Stortinget har endret siden 2024, de nyeste først. Trykk på en stolpe i bildet for å se kravene bak den.",
    view: "Oversikt",
    kinds: ["Endret krav"],
    sort: "Vedtatt",
    get cols() {
      return ["Inn eller ut", "Vedtatt", "Gjelder fra", "Penger", "Område", "Lov", "Paragraf", "Hvem det gjelder", ...krOwnCol(), "Kilde"];
    },
  },
  {
    id: "penger",
    n: "Pengene",
    t: "Hvilke nye krav kan dere måtte betale selv?",
    who: "Kommunalledelse og økonomi",
    a: "Tabellen viser nye krav der staten sier at de koster mer, at de skal dekkes av dagens budsjett, eller ikke sier noe. Bruk den når budsjettet lages.",
    view: "Oversikt",
    kinds: ["Endret krav"],
    cf: { "Inn eller ut": { in: KRNEW }, Penger: { in: KRBARE } },
    sort: "Penger",
    asc: 1,
    get cols() {
      return ["Penger", "Staten skriver om pengene", "Område", "Gjelder fra", "Lov", "Paragraf", "Hvem det gjelder", "Arbeid", "Kilde"];
    },
  },
  {
    id: "rom",
    n: "Handlingsrommet",
    t: "Hva kan dere bestemme selv?",
    who: "Juss og internkontroll",
    a: "Tabellen viser krav i rundskriv som går lenger enn loven, eller som bare står i rundskrivet. Spør om loven krever det før dere bruker tid på det.",
    view: "Oversikt",
    kinds: ["Krav i rundskriv"],
    cf: { "Hvor fast er kravet?": { in: KRROOM } },
    sort: "Hvor fast er kravet?",
    get cols() {
      return ["Hvor fast er kravet?", "Hva som er annerledes", "Lov", "Paragraf", "Hvem ber om det", "Kilde"];
    },
  },
  {
    id: "rapport",
    n: "Rapporteringen",
    t: "Hva må kommunene rapportere til staten?",
    who: "Kommunalledelse",
    a: "Rapporteringene i statens eget register. De som tar lengst tid å fylle ut, står øverst. Se om opplysningene allerede finnes et annet sted.",
    view: "Oversikt",
    kinds: ["Rapportering"],
    sort: "Minutter per rapport",
    get cols() {
      return ["Minutter per rapport", "Ganger i året", "Hvem ber om det", "Hvor fast er kravet?", "Kildens egne ord", "Kilde"];
    },
  },
  {
    id: "alt",
    n: "Alt",
    t: "Hva krever staten av kommunene i dag?",
    who: "Juss og internkontroll",
    a: "Alle kravene i én tabell. Samme krav kan stå i loven, i et rundskriv og i en rapport, så tallene kan ikke legges sammen.",
    view: "Oversikt",
    sort: "Type",
    asc: 1,
    get cols() {
      return ["Type", "Lov", "Paragraf", "Kildens egne ord", "Hvor fast er kravet?", "Hvem det gjelder", ...krOwnCol(), "Kilde"];
    },
  },
];
const krOwnCol = () => (store.lock ? ["Egne forskrifter etter loven"] : []);
/* The question about what is coming, in a build that has it: right after the money */
const KRQN = {
  id: "kommer",
  n: "På vei",
  t: "Hva er foreslått, og hva kan dere svare på?",
  who: "Kommunalledelse og folkevalgte",
  a: "Tabellen viser forslag, og krav som er vedtatt men ikke gjelder ennå. De med kortest frist for svar står øverst. Trykk på en rad for å se kildens egne ord.",
  view: "Oversikt",
  kinds: ["På vei"],
  cf: { "Hvor langt det har kommet": { in: KRAHEAD } },
  sort: "Frist for svar",
  asc: 1,
  get cols() {
    return ["Inn eller ut", "Hvor langt det har kommet", "Frist for svar", "Gjelder fra", "Område", "Lov", "Hvem det gjelder", "Kilde"];
  },
};
QI.krav = {
  sum: ["Nye krav", "clock"],
  penger: ["Pengene", "coin"],
  rom: ["Rundskriv", "scale"],
  rapport: ["Rapporter", "send"],
  kommer: ["På vei", "cal"],
  alt: ["Alt", "doc"],
};
PART.krav = "Krav fra staten";
PARTI.krav = ["Statens krav", "org"];
/* It stands first under Kommune, with one kommune chosen or not */
const KOMN = (...ids) => [...(KRAV ? ["krav"] : []), ...ids];
async function addKrav() {
  try {
    KRAV = await getF("krav.json");
  } catch {
    return; // a build without the list has no such surface
  }
  if (KRAV.n) QS.krav.splice(1, 0, KRQN);
  U.push(kravSurface());
  const n = NAV.find((n) => n[0] === "Kommune")[1];
  n.splice(0, n.length, ...KOMN("kommune"));
}
/* Sets the question and then the filters of what was pressed, so that the table has just those rows */
function kravPick(q, f = {}) {
  if (A.id !== "krav") {
    (store.qs ||= {}).krav = q;
    delete store.s.krav;
    location.hash = "krav";
    return;
  }
  const y = $("desk").scrollTop;
  useQ(QS.krav.find((x) => x.id === q));
  S.cf = {};
  for (const [h, L] of Object.entries(f)) setF(colBy(h), { in: L });
  if (!Object.keys(f).length) apply();
  $("desk").scrollTop = y;
  // On a phone the table is far below the picture, so the reader is taken to it
  if (innerWidth < 761) $("tab").scrollIntoView({ behavior: calm ? "auto" : "smooth" });
}
const kravLit = (q, f) => {
  if (A.id !== "krav" || qOf()?.id !== q) return false;
  const now = Object.entries(S.cf || {}).filter(([, v]) => v?.in),
    want = Object.entries(f);
  return now.length === want.length && want.every(([h, L]) => S.cf[h]?.in && [...S.cf[h].in].sort().join("|") === [...L].sort().join("|"));
};
/* One line of the picture: a name, a bar and a number, and a press that fills the table */
function krBar(name, n, max, col, q, f, sub) {
  return el(
    "button",
    { type: "button", class: "krb", "aria-pressed": kravLit(q, f), title: "Vis i tabellen", onclick: () => kravPick(q, f) },
    el("span", { class: "krn" }, name, sub ? el("small", {}, sub) : null),
    el("span", { class: "krt", "aria-hidden": "true" }, el("i", { style: "width:" + (100 * n) / max + "%;background:var(--" + col + ")" })),
    el("b", {}, nf(n)),
  );
}
/* Out to the left and in to the right of one line, on the same scale */
function krTwo(name, out2, in2, max, f, q = "sum") {
  const part = (n, side, col, L, w) =>
    el(
      "button",
      {
        type: "button",
        class: "krs " + side,
        disabled: !n,
        "aria-pressed": kravLit(q, { "Inn eller ut": L, ...f }),
        "aria-label": name + ": " + nf(n) + " " + w,
        title: name + ": " + nf(n) + " " + w,
        onclick: () => kravPick(q, { "Inn eller ut": L, ...f }),
      },
      el("b", {}, n ? nf(n) : "0"),
      n ? el("i", { style: "width:" + (78 * n) / max + "%;background:var(--" + col + ")" }) : null,
    );
  return el(
    "div",
    { class: "kr2" },
    el("span", { class: "krn" }, name),
    part(out2, "l", "guide", KRGONE, "lettere eller fjernet"),
    part(in2, "r", "in", KRNEW, "nye eller strengere"),
  );
}
const krKey = (...L) =>
  el(
    "p",
    { class: "soft krk" },
    L.map(([col, w]) => el("span", {}, el("i", { class: "dt", style: "--c:var(--" + col + ")" }), " " + w)),
  );
function kravCount() {
  const R = surf("krav").rows,
    D = R.filter((r) => r.kind === 0),
    up = D.filter((r) => KRNEW.includes(r.ef)),
    down = D.filter((r) => KRGONE.includes(r.ef));
  return { R, D, up, down, of: (L, k) => L.reduce((m, r) => m.set(k(r), (m.get(k(r)) || 0) + 1), new Map()) };
}
/* What is on its way (issue #1270): how much for each service, how far it has come, what can be answered now, and what the kommune can choose between. A new service is new rows and no code. */
let krArea = null,
  krWas = null; // the question the picture was last drawn for
const kravNow = (R) => {
  const n = R.filter((r) => r.kind === 5 && r.stage === KRT.consultation).length;
  return n
    ? [" ", el("button", { type: "button", class: "lnk2 krj", onclick: () => $("krkh").scrollIntoView({ behavior: calm ? "auto" : "smooth" }) }, nf(n) + " forslag er på høring nå. Se dem og fristene.")]
    : null;
};
function krComing(R) {
  const L = R.filter((r) => r.kind === 5 && r.stage !== KRT.now);
  if (!L.length) return null;
  const n = (f) => L.filter(f).length,
    H = "Hvor langt det har kommet",
    up = (r) => KRNEW.includes(r.ef),
    down = (r) => KRGONE.includes(r.ef),
    ars = [...new Set(L.map((r) => r.area3))].map((k) => [k, n((r) => r.area3 === k && down(r)), n((r) => r.area3 === k && up(r))]).filter((a) => a[1] + a[2]).sort((a, b) => b[2] - a[2] || b[1] - a[1] || a[0].localeCompare(b[0], "nb")),
    max = Math.max(...ars.flatMap((a) => a.slice(1))),
    st = KRAHEAD.map((k) => [k, n((r) => r.stage === k)]).filter((x) => x[1]),
    open = L.filter((r) => r.stage === KRT.consultation),
    papers = [...open.reduce((m, r) => m.set(r.dl + r.doc + r.area3, [...(m.get(r.dl + r.doc + r.area3) || []), r]), new Map()).values()].sort((a, b) => a[0].dl - b[0].dl),
    ways = KRAV.v || [],
    names = [...new Set(ways.map((w) => w[0]))];
  if (!names.includes(krArea)) krArea = names.includes("Skole og SFO") ? "Skole og SFO" : names[0];
  const paper = (P) =>
    el(
      "li",
      {},
      el(
        "button",
        { type: "button", class: "lnk2", onclick: () => (P.length > 1 ? kravPick("kommer", { Dokument: [P[0].doc], Område: [P[0].area3] }) : openWin(P[0])) },
        el("small", {}, P[0].ef + ": "),
        P[0].name,
        P.length > 1 ? el("small", {}, " og " + nf(P.length - 1) + " til i samme høring") : null,
      ),
      el("b", {}, say(P[0].dl)),
    );
  return el(
    "section",
    { class: "krk2", "aria-labelledby": "krkh" },
    el(
      "header",
      { class: "dkh" },
      el("h2", { id: "krkh" }, "På vei: " + nf(n(up)) + " nye eller strengere krav, " + nf(n(down)) + " lettere eller fjernet"),
      el(
        "p",
        {},
        "Dere kan svare på " + nf(papers.length) + " høringer nå. ",
        papers.length ? "Den første fristen er " + say(papers[0][0].dl) + ". " : null,
        nf(n((r) => r.ef === KRE.possible)) + " forslag er mulige endringer der det ikke er avgjort hva dere må gjøre, og " + nf(n((r) => r.ef === KRE.not_read)) + " er ikke lest. Bare områdene i bildet er gått gjennom.",
      ),
      kib(KRMK.n[0], ...krMark("n")),
    ),
    el(
      "div",
      { class: "dk3 kr3" },
      el(
        "section",
        { class: "dkc" },
        el("h3", {}, "Hvor forslagene kommer"),
        el("p", { class: "soft" }, "Forslag, og krav som er vedtatt men ikke gjelder ennå. Mulige endringer er ikke talt her."),
        krKey(["guide", "lettere eller fjernet"], ["in", "nye eller strengere"]),
        el("div", { class: "krl" }, ars.map(([k, d, u]) => krTwo(k, d, u, max, { Område: [k], [H]: KRAHEAD }, "kommer"))),
      ),
      el(
        "section",
        { class: "dkc" },
        el("h3", {}, "Hvor langt de har kommet"),
        el("p", { class: "soft" }, "Alle " + nf(L.length) + ", også mulige endringer og dem som ikke er lest."),
        el("div", { class: "krl" }, st.map(([k, v]) => krBar(k, v, Math.max(...st.map((x) => x[1])), k === KRT.adopted ? "in" : k === KRT.consultation ? "sol" : "mute", "kommer", { [H]: [k] }))),
      ),
      el(
        "section",
        { class: "dkc" },
        el("h3", {}, "Frister for å svare"),
        el("p", { class: "soft" }, "Her kan dere påvirke kravet før det blir vedtatt."),
        el("ul", { class: "krr" }, papers.slice(0, 6).map(paper)),
        papers.length ? el("button", { type: "button", class: "btn", "aria-pressed": kravLit("kommer", { [H]: [KRT.consultation] }), onclick: () => kravPick("kommer", { [H]: [KRT.consultation] }) }, "Se alt som er på høring") : null,
      ),
    ),
    names.length
      ? el(
          "section",
          { class: "aib in krp" },
          el("div", { class: "aih" }, kib("KI foreslår hva dere kan svare eller gjøre. Dere bestemmer.", ...krMark("v")), el("h3", {}, "Forslag fra KI: hva dere kan svare")),
          el(
            "div",
            { class: "chips", role: "group", "aria-label": "Velg område" },
            names.map((k) =>
              el(
                "button",
                {
                  type: "button",
                  class: "chip",
                  "aria-pressed": k === krArea,
                  onclick: () => {
                    krArea = k;
                    kravDraw($("desk"));
                    [...$("desk").querySelectorAll(".krk2 .chip")].find((b) => b.textContent === k)?.focus();
                  },
                },
                k,
              ),
            ),
          ),
          el(
            "div",
            { class: "krws" },
            ways
              .filter((w) => w[0] === krArea)
              .map(([, h, pro, con, on]) => {
                const T = on.map((i) => R.find((r) => r.id === "krn" + i));
                return el(
                  "div",
                  { class: "krw" },
                  el("h4", {}, h),
                  el("p", {}, el("b", {}, "For: "), pro),
                  el("p", {}, el("b", {}, "Mot: "), con),
                  el("p", { class: "soft" }, "Gjelder:"),
                  el(
                    "ul",
                    { class: "krr" },
                    T.map((r) => el("li", {}, el("button", { type: "button", class: "lnk2", onclick: () => openWin(r) }, r.name), el("small", {}, r.ef + ". " + r.stage))),
                  ),
                );
              }),
          ),
        )
      : null,
  );
}
function kravDraw(B) {
  const { R, D, up, down, of } = kravCount(),
    lk = lockR(),
    y = deskKey.startsWith("krav") ? B.scrollTop : 0,
    open2 = B.querySelector("#krg")?.open;
  deskKey = "krav";
  B.setAttribute("aria-label", "Krav fra staten");
  const yrs = [...new Set(D.map((r) => String(r.year)))].sort(),
    yu = of(up, (r) => String(r.year)),
    yd = of(down, (r) => String(r.year)),
    ymax = Math.max(...yrs.map((k) => Math.max(yu.get(k) || 0, yd.get(k) || 0))),
    au = of(up, (r) => r.area3),
    ad = of(down, (r) => r.area3),
    ars = [...new Set(D.map((r) => r.area3))].sort((a, b) => (au.get(b) || 0) - (au.get(a) || 0)),
    amax = Math.max(...ars.map((k) => Math.max(au.get(k) || 0, ad.get(k) || 0))),
    mu = of(up, (r) => r.money),
    mmax = Math.max(...mu.values()),
    bare = KRBARE.reduce((s, k) => s + (mu.get(k) || 0), 0),
    circ = R.filter((r) => r.kind === 3),
    cu = of(circ, (r) => r.room),
    beyond = KRROOM.reduce((s, k) => s + (cu.get(k) || 0), 0),
    rep = R.filter((r) => r.kind === 4).sort((a, b) => (b.min || 0) - (a.min || 0)),
    kn = of(R, (r) => r.kind),
    wait = up.filter((r) => r.force[0] === "not_decided").length,
    soon = up.filter((r) => r.force[0] === "dated").length,
    top = [...of(up, (r) => r.law)].sort((a, b) => b[1] - a[1])[0],
    g = KRAV.g,
    G = g ? [...g.r].sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])) : [],
    gmax = Math.max(...G.map((x) => Math.abs(x[1]))),
    mark = (p, what) => kib(what, ...krMark(p)),
    ownN = lk ? new Set(D.filter((r) => krOwn(r)).map((r) => r.l)).size : 0,
    // What KI tied the row to, in words where it stands (issue #1269): the section, the act or the law, or why none. The amount beside it is the ministry's own.
    tied = (t) =>
      !t
        ? null
        : el(
            "small",
            { class: "krtie soft", lang: "nb" },
            t[0] === "none"
              ? "KI: ikke koblet. " + t[6]
              : [
                  "KI kobler til: ",
                  t[1] == null
                    ? t[2] + (t[3] ? " § " + t[3] : "")
                    : out(hrefs(DATA.docs[t[1]])[1] + (t[0] === "section" && /^\d/.test(t[3]) ? "/%C2%A7" + encodeURIComponent(t[3]) : ""), t[2] + (t[0] === "section" ? " § " + t[3] : "")),
                  t[0] === "act" ? [", ", out("https://lovdata.no/dokument/LTI/lov/" + t[5], "endringsloven")] : null,
                  ". " + t[6],
                ],
          ),
    grant = ([w, v, t]) =>
      el(
        "div",
        { class: "kr2 krg" },
        el("span", { class: "krn" }, el("span", { lang: "nn" }, w), tied(t)),
        el("span", { class: "krs l" }, v < 0 ? [el("b", {}, "−" + nf(-v / 1000, 1)), el("i", { style: "width:" + (72 * -v) / gmax + "%;background:var(--in)" })] : null),
        el("span", { class: "krs r" }, v > 0 ? [el("b", {}, "+" + nf(v / 1000, 1)), el("i", { style: "width:" + (72 * v) / gmax + "%;background:var(--guide)" })] : null),
      ),
    way = (h, what, pro, con, go) =>
      el(
        "div",
        { class: "krw" },
        el("h4", {}, h),
        el("p", {}, what),
        el("p", {}, el("b", {}, "For: "), pro),
        el("p", {}, el("b", {}, "Mot: "), con),
        el("button", { type: "button", class: "btn", onclick: go[1] }, go[0]),
      );
  B.replaceChildren(
    el(
      "header",
      { class: "dkh" },
      el("h2", {}, nf(up.length) + " nye eller strengere krav siden " + yrs[0] + ", " + nf(down.length) + " lettet eller fjernet"),
      el(
        "p",
        {},
        "Staten sier at det følger penger med " + nf(mu.get(KRM.paid) || 0) + " av de " + nf(up.length) + " nye eller strengere kravene. ",
        nf(wait) + " av dem har ingen dato ennå, og " + nf(soon) + " begynner å gjelde på en kjent dato. ",
        (/ \(ny\)$/.test(top[0]) ? "Den nye " + top[0].slice(0, -5).toLowerCase() : top[0]) + " står alene for " + nf(top[1]) + " av kravene. ",
        lk
          ? "Kravene er de samme for alle kommuner, men noen gjelder bare dem som har slike saker. " + lk.name + " har egne forskrifter etter " + nf(ownN) + " av lovene som er endret."
          : pickC().length > 1
            ? "Kravene er de samme for alle kommunene du har valgt, men noen gjelder bare dem som har slike saker. Velg én kommune for å se dens egne forskrifter."
            : "Tallene gjelder kommunene samlet. Noen krav gjelder bare kommuner som har slike saker.",
        kravNow(R),
      ),
      mark("d", "KI har lest lovene og lovforslagene og talt kravene. Ingen har kontrollert det."),
    ),
    ...(lk ? [kravKom(lk, up, ownN)] : []),
    el(
      "div",
      { class: "dk3 kr3" },
      el(
        "section",
        { class: "dkc" },
        el("h3", {}, "Summen"),
        el("p", { class: "soft" }, "Krav i lover Stortinget har vedtatt. Forskrifter er ikke talt. Tre år er for lite til å si om det går opp eller ned."),
        krKey(["guide", "lettere eller fjernet"], ["in", "nye eller strengere"]),
        el("div", { class: "krl" }, yrs.map((k) => krTwo(k, yd.get(k) || 0, yu.get(k) || 0, ymax, { Vedtatt: [k] }))),
        el("h3", {}, "Hvor kravene kommer"),
        el("div", { class: "krl" }, ars.slice(0, 7).map((k) => krTwo(k, ad.get(k) || 0, au.get(k) || 0, amax, { Område: [k] }))),
      ),
      el(
        "section",
        { class: "dkc" },
        el("h3", {}, "Pengene"),
        el("p", { class: "soft" }, "Det staten sier om de " + nf(up.length) + " nye eller strengere kravene. Ofte gjelder det hele loven, ikke ett krav."),
        el(
          "div",
          { class: "krl" },
          ["paid", "fee", "small_cost", "within_budget", "extra_cost", "silent"].map((k) =>
            krBar(KRM[k], mu.get(KRM[k]) || 0, mmax, k === "paid" ? "guide" : KRBARE.includes(KRM[k]) ? "in" : "mute", "penger", {
              "Inn eller ut": KRNEW,
              Penger: [KRM[k]],
            }),
          ),
        ),
        g
          ? [
              el("h3", {}, "Rammetilskuddet i " + g.y + ", millioner kroner"),
              el(
                "p",
                { class: "soft" },
                "Regjeringens forslag: hva kommunene samlet får mer eller mindre for. Stortinget kan ha endret beløpene da budsjettet ble vedtatt. Et beløp er ikke det et krav koster. ",
                out(g.u, g.t + ", side " + g.s),
              ),
              g.r.some((x) => x[2]) ? kib("KI har lest ordene i hver rad og koblet den til paragrafen, loven eller lovendringen ordene nevner. Der ordene ikke nevner en plikt eller en lov, står raden uten kobling, med hvorfor. Beløpene er departementets egne.", ...madeBy("krav.json g.r", "31. desember 2026", "Claude Opus 5.5")) : null,
              krKey(["in", "mindre"], ["guide", "mer"]),
              el("div", { class: "krl" }, G.slice(0, 6).map(grant)),
              el(
                "details",
                { id: "krg", open: open2 },
                el("summary", {}, "Vis alle " + nf(G.length) + " endringene"),
                el("div", { class: "krl" }, G.slice(6).map(grant)),
                el("p", { class: "soft" }, "Tabellene for 2025 og 2026 er ikke med, fordi vi ikke har fått hentet dem."),
              ),
            ]
          : null,
      ),
      el(
        "section",
        { class: "dkc" },
        el("h3", {}, "Handlingsrommet"),
        el("p", { class: "soft" }, "Rundskriv og veiledere er statens råd om loven. Dette er " + unbroken(nf(circ.length)) + " krav i " + nf(KRAV.cs.length) + " av dem, holdt opp mot loven."),
        el("div", { class: "krl" }, KRS.map((w, i) => krBar(w, cu.get(w) || 0, Math.max(...cu.values()), i === 0 ? "law" : i === 3 ? "mute" : "guide", "rom", { "Hvor fast er kravet?": [w] }))),
        mark("cs", "KI har lest rundskrivene og holdt kravene opp mot loven. Et krav kan følge av en annen lov enn den KI så på."),
        el("h3", {}, "Rapportene som tar lengst tid"),
        el("p", { class: "soft" }, "Minutter for én innsending, etter statens register. Noen gjelder bare enkelte kommuner."),
        el(
          "ul",
          { class: "krr" },
          rep.filter((r) => !/fylke/i.test(r.name)).slice(0, 5).map((r) => el("li", {}, el("button", { type: "button", class: "lnk2", onclick: () => openWin(r) }, r.name), el("b", {}, nf(r.min)))),
        ),
        el("button", { type: "button", class: "btn", "aria-pressed": kravLit("rapport", {}), onclick: () => kravPick("rapport") }, "Se alle " + nf(rep.length) + " rapporteringene"),
        el("h3", {}, "Alt som gjelder i dag"),
        el(
          "div",
          { class: "krl" },
          [1, 2].map((k) => krBar(KRK[k][0], kn.get(k) || 0, Math.max(kn.get(1) || 0, kn.get(2) || 0), KRK[k][1], "alt", { Type: [KRK[k][0]] })),
        ),
        el("p", { class: "soft" }, "Paragrafer der et program eller KI har funnet en mulig plikt for kommunen. Ikke validert."),
      ),
    ),
    ...[krComing(R)].filter(Boolean),
    el(
      "section",
      { class: "aib in krp" },
      el("div", { class: "aih" }, mark("d", "KI foreslår tre ting dere kan gjøre. Dere bestemmer."), el("h3", {}, "Forslag fra KI: tre ting dere kan ta stilling til")),
      el(
        "div",
        { class: "krws" },
        way(
          "Se på de " + nf(bare) + " kravene dere kan måtte betale selv, før budsjettet lages",
          "Gå gjennom kravene der staten sier at de koster mer, skal dekkes av dagens budsjett, eller ikke sier noe.",
          "Dere ser kostnaden før den kommer, og kan ta den opp med KS før neste statsbudsjett.",
          "Beløpet per krav er sjelden kjent. Dere må anslå det selv.",
          ["Se de " + nf(bare) + " kravene", () => kravPick("penger", { "Inn eller ut": KRNEW, Penger: KRBARE })],
        ),
        way(
          "Bruk rommet loven gir",
          "Se på de " + nf(beyond) + " kravene som går lenger enn loven eller bare står i et rundskriv. Begynn med ett område.",
          "Dere kan velge en enklere måte der loven tillater det.",
          "Statsforvalteren kan legge rundskrivet til grunn i tilsyn. Få en jurist til å se på det først.",
          ["Se kravene i rundskriv", () => kravPick("rom", { "Hvor fast er kravet?": KRROOM })],
        ),
        way(
          "Meld fra om rapporter som kan slås sammen",
          "Se om staten allerede har opplysningene fra før, og meld det til etaten som ber om rapporten.",
          "Mindre dobbeltarbeid for alle kommuner, ikke bare for dere.",
          "Noen rapporter brukes til å regne ut tilskudd. Da kan de ikke bare tas bort.",
          ["Se rapporteringene", () => kravPick("rapport")],
        ),
      ),
    ),
  );
  // The question about what is coming opens on its own part of the picture. A press in the picture keeps its place (kravPick)
  const q = qOf()?.id,
    to = q === "kommer" && krWas !== q && $("krkh");
  krWas = q;
  B.scrollTop = to ? B.scrollTop + to.getBoundingClientRect().top - B.getBoundingClientRect().top - 12 : y;
}
/* With one kommune locked: what of the sum, the money and the room to act is its own (issue #1356). The demands are the same for all kommuner.
   The money is the kommune's own in the ministry's annex to circular H-3, and the room in its economy is SSB's KOSTRA figures, each with its link.
   Nothing here is reckoned but counted: a figure the data does not hold is said to be missing, and a change down keeps its minus and the ministry's own words. */
const KRKNO = {},
  KRKWAIT = {};
const krKr = (v) => (v > 0 ? "+" : v < 0 ? "−" : "") + krn(Math.abs(v) * 1000),
  krKomM = (lk) => {
    const c = lk.code,
      M = kmOf(c);
    if ((M && KMD) || KRKNO[c]) return M && KMD ? M : null;
    if (!KRKWAIT[c])
      KRKWAIT[c] = getKm(c)
        .catch(() => (KRKNO[c] = 1))
        .then(() => {
          delete KRKWAIT[c];
          if (A.id === "krav" && isDesk() && store.lock === c) deskDraw();
        });
    return undefined; // on its way
  };
function kravKom(lk, up, ownN) {
  const M = krKomM(lk),
    nm = lk.name,
    gy = DATA.money.years.at(-1),
    all = up.filter((r) => r.reach === KRH.all).length,
    allF = { "Inn eller ut": KRNEW, "Hvem det gjelder": [KRH.all] },
    box = (...k) => el("section", { class: "dk3 kr3 krkom", "aria-label": "Det betyr for " + nm }, ...k);
  if (M === undefined) return box(el("p", { class: "soft", role: "status" }, "Henter tallene for " + nm + " …"));
  const g = M?.g,
    every = g?.[4] ? KMD.gk.map((w, i) => [w, g[4][i]]) : [],
    parts = every.filter(([, v]) => v),
    fig = (id) => {
      const f = fdef(id),
        v = f && f5(M, id),
        s = f && KMD.f[id].s[M.z],
        m = M.f[id];
      if (!f) return null;
      return el(
        "li",
        { class: "krf" },
        el("span", {}, f[2] + ": ", el("b", {}, v == null ? "ikke i dataene" : fval(id, v))),
        v == null ? null : strip(M, id),
        el(
          "span",
          { class: "soft" },
          v == null
            ? "SSB har ikke tallet for " + nm + ". "
            : [m?.[0] >= 0 ? up1(PLW[m[0]]) : null, s ? "midten er " + fval(id, s[2]) : null, KMD.f[id].c != null ? "landet " + fval(id, KMD.f[id].c) : null]
                .filter(Boolean)
                .join(", ") +
                ". Tall for " +
                f[7] +
                ". ",
          out(KMD.f[id].u.replace("{code}", lk.code), "SSB, tabell " + f[8]),
        ),
      );
    };
  return box(
    el(
      "section",
      { class: "dkc" },
      el("h3", {}, "Kravene i " + nm),
      el("p", {}, "Kravene er de samme i hele landet. " + nf(all) + " av de " + nf(up.length) + " nye eller strengere gjelder alle kommuner. De andre gjelder bare noen."),
      el("p", {}, nm + " har egne forskrifter etter " + nf(ownN) + " av lovene som er endret. Tabellen viser hvor mange i kolonnen «Egne forskrifter etter loven»."),
      kib("KI har lest lovene og talt kravene. Ingen har kontrollert det.", ...krMark("d")),
      el("button", { type: "button", class: "btn", "aria-pressed": kravLit("sum", allF), onclick: () => kravPick("sum", allF) }, "Se de " + nf(all) + " som gjelder alle"),
    ),
    el(
      "section",
      { class: "dkc" },
      el("h3", {}, "Penger til " + nm + " i " + gy),
      g?.[0] == null
        ? el("p", {}, M ? "Rammetilskuddet til " + nm + " er ikke i dataene." : "Tallene for " + nm + " kom ikke fram. Last siden på nytt.")
        : [
            el("p", { class: "big" }, grantKr(g)),
            el("p", {}, "Rammetilskudd etter at Stortinget har vedtatt budsjettet. Endret fra regjeringens forslag i oktober: ", el("b", {}, grantChange(g)), "."),
            parts.length
              ? [
                  el("p", { class: "soft" }, "Det departementet har lagt til eller trukket fra for " + nm + ":"),
                  el("ul", { class: "krm" }, parts.map(([w, v]) => el("li", {}, el("span", {}, w), el("b", {}, krKr(v))))),
                  parts.length < every.length
                    ? el("p", { class: "soft" }, "Ingen endring for " + nm + ": " + every.filter(([, v]) => !v).map(([w]) => w).join("; ") + ".")
                    : null,
                ]
              : null,
          ],
      g?.[0] == null
        ? null
        : el(
            "p",
            { class: "soft" },
            "Beløpene er departementets egne. De sier hva kommunen får mer eller mindre for, ikke hva et krav koster. Hva hvert av de nye kravene i lovene koster " + nm + ", er ikke i dataene. ",
            g[5] ? out(g[5], "Vedlegg 1 til rundskrivet") : null,
            g[5] && g[3] ? " " : null,
            g[3] ? out(g[3], "Rundskrivet fra departementet") : null,
          ),
    ),
    el(
      "section",
      { class: "dkc" },
      el("h3", {}, "Rommet i økonomien"),
      el("p", { class: "soft" }, "Tre tall fra KOSTRA om økonomien i " + nm + ", holdt opp mot kommuner på samme størrelse. Om det er rom for nye krav, sier de ikke alene."),
      M ? el("ul", { class: "krfs" }, ECON1.map(fig)) : el("p", {}, "Tallene for " + nm + " kom ikke fram. Last siden på nytt."),
      M?.rb == null || !rbOn()
        ? null // the register was not read: nothing is said
        : el("p", {}, el("span", { title: ROBEKIS }, "ROBEK-listen per " + rbOn() + ": "), el("b", {}, M.rb ? nm + " sto på listen" : nm + " sto ikke på listen"), " ", rbLink()),
    ),
  );
}
/* The same sum in short, on the desk of one kommune */
function kravCard() {
  if (!KRAV) return null;
  const { D, up, down } = kravCount(),
    from = Math.min(...D.map((r) => r.year)),
    bare = up.filter((r) => KRBARE.includes(r.money)).length;
  return el(
    "section",
    { class: "dkc krc" },
    el("h3", {}, "Krav fra staten"),
    el(
      "p",
      {},
      nf(up.length) + " nye eller strengere krav og " + nf(down.length) + " lettere eller fjernet siden " + from + ". " + nf(bare) + " av de nye kan kommunene måtte betale selv. Kravene er de samme i hele landet.",
    ),
    kib("KI har lest lovene og talt kravene. Ingen har kontrollert det.", ...krMark("d")),
    el("button", { type: "button", class: "btn", onclick: () => kravPick("sum") }, "Se kravene"),
  );
}
