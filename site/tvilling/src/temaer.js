/* ---- The themes of the table: services, laws, money and people can be chosen on every surface, as far as the data has them ---- */
const ASP = ["Tjenester", "Lover", "Økonomi", "Demografi", "Forenkling", "Annet"],
  ASPI = { Tjenester: "svc", Lover: "law", Økonomi: "in", Demografi: "guide", Forenkling: "sol", Annet: "mute" },
  GMAP = {
    Tjenester: [
      "Tjenester",
      "Skjemaer",
      "Utfører",
      "Klage til",
      "Tilsyn",
      "Område",
      "Hvem gir den",
      "Hva den gir",
      "Hvor den finnes",
      "Timer i året",
      "Innsendinger i året",
      "Minutter på nett",
      "Sendes inn",
      "Tjenesteområde",
    ],
    Lover: [
      "Forskrifter",
      "Lover",
      "Veiledere",
      "Regler",
      "Regler sist endret",
      "Regelendringer i perioden",
      "Endringer",
      "Venter",
      "Sist endret",
      "Ord",
      "Står under",
      "Bygger på",
      "Bygger på regelen",
      "Nummer",
      "Endret av",
      "Paragrafer",
      "Hvor mange",
      "Vedtatt i EU",
      "Hva skjer",
      "Endringen kom fra",
      "Dag",
      "Feil funnet av KI",
      "Slags feil",
      "Hva er galt",
      "Har ny tekst",
      "Ditt utkast",
    ],
    Økonomi: [
      "Kroner i {Y}",
      "Fra {Y-1}",
      "Endring fra {Y-1}",
      "Budsjett {Y}",
      "Egen drift, mill. kr",
      "Milliarder kroner",
      "Året før",
      "{ROBEK}",
      "Årsverk",
    ],
    Demografi: ["Innbyggere 2026", "80 år og eldre i 2040", "Hvem er den for", "Kommuner", "Kan angå kommuner"],
  };
let KOM = null,
  KLINK = null;
/* Which lists of possible duties KOM.duty holds (issue #1264). The build sends the totals in kom.json as dl: [first list, second list, of the second found by AI].
   No section is on both lists, so the build adds them; the second is null when the build did not have it.
   AI found most of the second list, so the count is AI's too (rule 4): dutyAI gives [when, models] from om.json, and null when AI found none. */
const dutyAI = () => (KOM?.dl?.[2] ? madeBy("kom.json duty", null, null) : null),
  dutyKi = () => (dutyAI() ? 1 : 0),
  dutyByAI = () => {
    const [when, model] = dutyAI() || [];
    return model ? "KI (" + model + ", " + when + ")" : "KI";
  },
  dutyBy = () => (dutyAI() ? "funnet av et program og av " + dutyByAI() + ". Ikke validert." : "funnet av et program. Ikke validert."),
  dutyWho = () => (dutyAI() ? "et program eller KI" : "et program"),
  dutyLists = () => {
    const [a, b, ki] = KOM?.dl || [],
      n = (x) => nf(x).replace(/ /g, "\u00a0"); // a number is not broken across two lines
    if (a == null) return "";
    return b == null
      ? "Tallet teller bare den første listen over mulige plikter, " + n(a) + " paragrafer. Den andre listen var ikke med da tallene ble laget."
      : "Tallet teller begge listene over mulige plikter: " +
          n(a) +
          " paragrafer fra den første og " +
          n(b) +
          " fra den andre. " +
          (ki ? n(ki) + " av dem på den andre listen er funnet av " + dutyByAI() + ". Ikke validert. " : "") +
          "Ingen paragraf står på begge listene. Et funn på den andre listen er tatt ut når ordene allerede står i et kapittel rundt eller inni som er på den første. " +
          "I noen forskrifter står både et kapittel og kapitler i det på samme liste, så noen ord kan være talt mer enn én gang.";
  };
const aspOf = (c) => c.g || (c.g = ASP.find((a) => GMAP[a]?.includes(c.h)) || "Annet");
function addAspects() {
  if (!KOM) return;
  fillYears(GMAP); // before any column is put in its group, which goes by the column's name
  const T = surf("tvillingen"),
    V = surf("tjenester"),
    docs = DATA.docs,
    has = (U2, h) => U2.cols.some((c) => c.h === h),
    num1 = (h, g, v, f, o = {}) => ({
      h,
      g,
      n: 1,
      off: 1,
      v,
      f: (r) => {
        const x = v(r);
        return x == null ? "–" : f ? f(x, r) : nf(x);
      },
      ...(f?.u ? { u: f.u } : {}),
      ...o,
    }),
    pc = Object.assign((x) => sg(x, 1) + " %", { u: "%" }); // a formatter carries its unit, for the spreadsheet (issue #1321)
  const users = new Map(),
    n0 = KOM.law.length;
  KOM.law.forEach((L) => L.forEach(([k]) => users.set(k, (users.get(k) || 0) + 1)));
  const use = (i) => KOM.use[i];
  const docCols = [
    num1(
      "Største brukergruppe",
      "Demografi",
      (r) => (r.i == null ? null : (use(r.i)?.[1] ?? null)),
      (x, r) => nf(x) + " " + use(r.i)[3],
      {
        uw: ["Brukergruppe", (r) => use(r.i)?.[3]],
        wd: 150,
        tip: "Den største gruppen som bruker en tjeneste loven regulerer, i 2026. SSBs brukertall, og bare for noen store tjenester. Samme person kan være talt flere ganger på sykehus. KI har koblet lovene til tjenestene.",
        star: 1,
        ki: 1,
      },
    ),
    num1(
      "Brukere til 2040",
      "Demografi",
      (r) => {
        const u = r.i != null && use(r.i);
        return u ? (u[2] / u[1] - 1) * 100 : null;
      },
      pc,
      {
        wd: 130,
        tip: "Endringen i den samme gruppen fram til 2040, hvis hver alder bruker tjenesten som i dag. SSBs framskriving.",
        star: 1,
        ki: 1,
      },
    ),
    num1("Mulige plikter for kommuner", "Lover", (r) => (r.i == null ? null : KOM.duty[r.i] || null), 0, {
      wd: 140,
      pr: 1,
      ki: dutyKi(),
      kw: dutyBy,
      star: 1,
      tip: "Paragrafer der " + dutyWho() + " har funnet at en kommune skal gjøre noe. " + dutyLists() + " Begge står under «Mulige plikter for kommuner» i detaljene. Ikke komplett, og ikke kontrollert av noen.",
    }),
    num1(
      "Kommuner som bruker den",
      "Demografi",
      (r) => (r.i == null ? null : users.get(r.i) || null),
      (x) => nf(x) + " av " + n0,
      { u: () => "av " + n0, wd: 150, tip: "Kommuner med minst én lokal forskrift som bygger på loven eller forskriften.", star: 1 },
    ),
    num1(
      "Departementets budsjett",
      "Økonomi",
      (r) => (r.i != null && r.dep >= 0 && DATA.grant[r.dep]) || null,
      (x) => nf(x, x < 10 ? 1 : 0) + " mrd.",
      { u: "mrd. kr", wd: 150, tip: bY("Budsjettet for {Y} til departementet som har ansvaret.") },
    ),
  ];
  for (const id of ["tvillingen", "lover"]) {
    const s = surf(id);
    docCols.forEach((c) => has(s, c.h) || s.cols.push({ ...c }));
  }
  for (const h of [bY("Kroner i {Y}"), bY("Fra {Y-1}")])
    for (const id of ["tvillingen", "lover"])
      surf(id)
        .cols.filter((c) => c.h === h)
        .forEach((c) => (c.star = 1));
  for (const id of ["tvillingen", "lover"])
    surf(id).cols.forEach((c) => {
      if (["Tjenester", "Skjemaer", "Forskrifter", "Veiledere", "Ord", "Endringer", "Venter"].includes(c.h)) c.star = 1;
    });
  const share = [
      bY("Kroner i {Y}"),
      bY("Fra {Y-1}"),
      "Forskrifter",
      "Veiledere",
      "Tjenester",
      "Skjemaer",
      "Ord",
      "Venter",
      "Største brukergruppe",
      "Brukere til 2040",
      "Kommuner som bruker den",
      "Mulige plikter for kommuner",
      "Departementets budsjett",
    ]
      .map((h) => T.cols.find((c) => c.h === h))
      .filter(Boolean),
    via = (s, R) =>
      share.forEach((c) => {
        if (!has(s, c.h))
          s.cols.push({
            ...c,
            role: undefined,
            t: undefined,
            mo: undefined,
            off: 1,
            v: (r) => {
              const d = R(r);
              return d ? c.v(d) : null;
            },
            ...(c.uw
              ? {
                  uw: [
                    c.uw[0],
                    (r) => {
                      const d = R(r);
                      return d ? c.uw[1](d) : null;
                    },
                  ],
                }
              : {}),
            f: (r) => {
              const d = R(r);
              return d ? (c.f ? c.f(d) : c.v(d) == null ? "–" : nf(c.v(d))) : "–";
            },
          });
      });
  for (const s of U) {
    if (["tvillingen", "lover", "kommune", "olje", "departement"].includes(s.id) || s.sim) continue;
    if (s.dept) via(s, (r) => (r.i != null ? r : null));
    else if (s.rows.some((r) => r.doc != null))
      via(s, (r) => (typeof r.doc === "number" ? T.rows[r.doc] : r.doc?.i != null ? r.doc : null));
  }
  /* services */
  const slug = new Map(DATA.services.map((q, i) => [V.rows[i], q[4]])),
    forms = new Map();
  KOM.form.forEach((F) => F.forEach((k) => forms.set(KOM.stid[k], (forms.get(KOM.stid[k]) || 0) + 1)));
  const cnt = (r, k) => r.base.filter((i) => docs[i][1] === k).length || null,
    big = (r) => r.base.filter((i) => docs[i][1] === 0).sort((a, b) => T.rows[b].size - T.rows[a].size)[0];
  V.cols.push(
    num1("Lover", "Lover", (r) => cnt(r, 0), 0, { star: 1 }),
    num1("Forskrifter", "Lover", (r) => cnt(r, 1), 0, { star: 1 }),
    {
      h: "Viktigste lov",
      g: "Lover",
      off: 1,
      star: 1,
      wd: 210,
      tip: "Den av lovene bak tjenesten som har flest regler under seg.",
      v: (r) => (big(r) == null ? "–" : docs[big(r)][0]),
    },
    num1(
      "Området koster",
      "Økonomi",
      (r) => KOM.cost[slug.get(r)]?.[1] ?? null,
      (x) => nf(x, x < 10 ? 1 : 0) + " mrd.",
      {
        u: "mrd. kr",
        star: 1,
        ki: 1,
        wd: 140,
        tip: "Kommunenes netto driftsutgifter i året til hele regnskapsområdet tjenesten hører til, ikke bare tjenesten. KI har koblet tjenesten til området.",
      },
    ),
    { h: "Regnskapsområde", g: "Økonomi", off: 1, star: 1, ki: 1, wd: 220, v: (r) => KOM.cost[slug.get(r)]?.[0] || "–" },
    num1(
      "Kommuner med skjema",
      "Demografi",
      (r) => forms.get(slug.get(r)) || null,
      (x) => nf(x) + " av " + KOM.form.filter((f) => f.length).length,
      {
        u: () => "av " + KOM.form.filter((f) => f.length).length,
        star: 1,
        wd: 150,
        tip:
          "Kommuner der vi har funnet et søknadsskjema for tjenesten. Vi har funnet skjemalisten til " +
          KOM.form.filter((f) => f.length).length +
          " kommuner.",
      },
    ),
  );
  V.cols.filter((c) => ["Hvem er den for", "Utfører", "Klage til", "Tilsyn", "Område"].includes(c.h)).forEach((c) => (c.star = 1));
  /* ministries */
  const Dp = surf("departement"),
    qw = () => (A === Dp ? qOf()?.w : null),
    w0 = Dp.weight,
    u0 = Dp.unit,
    b0 = Dp.views[1][2];
  Dp.weight = (r) => {
    const w = qw();
    return w ? Dp.cols.find((c) => c.h === w[0]).v(r) || 0 : w0(r);
  };
  Object.defineProperty(Dp, "unit", { configurable: true, enumerable: true, get: () => qw()?.[1] || u0 });
  Object.defineProperty(Dp.views[1], 2, { configurable: true, enumerable: true, get: () => qw()?.[2] || b0 });
  surf("lover").tree = (r) =>
    A.id === "lover" && qOf()?.id === "penger" && r.pay
      ? [(r.pay[0][1] ? r.pay[0][0] : r.pay[1][0]) * 1e9, (r.pay[0][1] || r.pay[1][1]) * 1e9]
      : null;
  const ofD = (r, k) => docs.reduce((n, d) => n + (d[2] === r.m.d && d[1] === k ? 1 : 0), 0),
    memo = (f) => {
      const m = new Map();
      return (r) => {
        if (!m.has(r)) m.set(r, f(r));
        return m.get(r);
      };
    },
    euD = memo((r) => DATA.eu.filter((e) => e[4].some((i) => docs[i][2] === r.m.d)).length || null),
    top = memo((r) => {
      let b = null;
      for (const i in KOM.use) if (docs[i][2] === r.m.d && (!b || KOM.use[i][1] > b[1])) b = KOM.use[i];
      return b;
    }),
    gr = (r, k) => r.m.g.find((x) => x[0] === k)?.[2] / 1e9 || null,
    mrd = Object.assign((x) => nf(x, x < 10 ? 1 : 0) + " mrd.", { u: "mrd. kr" });
  Dp.cols.find((c) => c.h === "Tjenester").off = 0;
  Dp.cols.push(
    num1(
      "Skjemaer",
      "Tjenester",
      memo((r) => ofD(r, 4) || null),
      0,
      { star: 1, off: 0 },
    ),
    num1(
      "Veiledere",
      "Lover",
      memo((r) => ofD(r, 2) || null),
      0,
      { star: 1, off: 0 },
    ),
    num1(
      "Ord i reglene",
      "Lover",
      memo((r) => docs.reduce((n, d, i) => n + (d[2] === r.m.d ? DATA.wc[i] || 0 : 0), 0)),
      0,
      { star: 1, wd: 120 },
    ),
    num1(
      "Mulige plikter for kommuner",
      "Lover",
      memo((r) => docs.reduce((n, d, i) => n + (d[2] === r.m.d ? KOM.duty[i] || 0 : 0), 0) || null),
      0,
      {
        star: 1,
        pr: 1,
        ki: dutyKi(),
        kw: dutyBy,
        wd: 140,
        tip:
          "Paragrafer i lover og forskrifter departementet eier, der " + dutyWho() + " har funnet at en kommune skal gjøre noe. " + dutyLists() + " Ikke komplett, og ikke kontrollert.",
      },
    ),
    num1("EU-regler som venter", "Lover", euD, 0, { star: 1, off: 0, wd: 140 }),
    num1("Til kommunene", "Økonomi", (r) => gr(r, "transfers_to_kommuner"), mrd, { star: 1, off: 0, wd: 130 }),
    num1("Til folk, bedrifter og andre", "Økonomi", (r) => gr(r, "transfers_to_others"), mrd, { star: 1, wd: 150 }),
    num1(
      "Største brukergruppe",
      "Demografi",
      (r) => top(r)?.[1] ?? null,
      (x, r) => nf(x) + " " + top(r)[3],
      { uw: ["Brukergruppe", (r) => top(r)?.[3]], star: 1, ki: 1, off: 0, wd: 170, tip: docCols[0].tip },
    ),
    num1("Brukere til 2040", "Demografi", (r) => (top(r) ? (top(r)[2] / top(r)[1] - 1) * 100 : null), pc, {
      star: 1,
      ki: 1,
      off: 0,
      wd: 130,
      tip: docCols[1].tip,
    }),
  );
  Dp.cols.forEach((c) => {
    if (["Tjenester", "Lover", "Forskrifter", bY("Budsjett {Y}"), bY("Endring fra {Y-1}"), "Årsverk"].includes(c.h)) c.star = 1;
  });
  /* kommuner */
  const Q = surf("kommune"),
    M = DATA.kom.m,
    at = new Map(DATA.kom.rows.map((r, i) => [r[0], i])),
    ix = (r) => (r.level === "k" ? at.get(r.code) : -1),
    kc = (h, g, v, f, o) => num1(h, g, (r) => (ix(r) < 0 ? null : (v(r, ix(r)) ?? null)), f, o),
    age = (r, y, k) => {
      const a = DATA.kom.age["k" + r.code]?.[y];
      return a ? (a[k] / add(a)) * 100 : null;
    },
    p1 = Object.assign((x) => nf(x, 1) + " %", { u: "%" }),
    old = Object.fromEntries(Q.cols.map((c) => [c.h, c])),
    N = [],
    put3 = (c) => {
      if (N.some((x) => x.h === c.h)) c.h += " (tjeneste)";
      N.push(c);
    };
  put3(old["Tallet på kartet"]);
  N[0].tip = "Det du har valgt under «Hva vil du se»";
  N[0].wd = 130;
  put3({ ...old["Innbyggere 2026"], star: 1, wd: 120 });
  put3(kc("80+ i 2026", "Demografi", (r) => M.old[r.code]["2026"], p1, { wd: 118 }));
  put3({
    ...old["80 år og eldre i 2040"],
    h: "80+ i 2040",
    g: "Demografi",
    tip: "Andelen som er 80 år eller eldre. SSBs framskriving, hovedalternativet.",
    off: 0,
    star: 1,
    wd: 118,
  });
  put3(
    kc("Folketall til 2040", "Demografi", (r) => M.people[r.code]?.["2040"], pc, {
      star: 1,
      off: 0,
      wd: 118,
      tip: "Endringen fra 2026. SSBs framskriving, hovedalternativet.",
    }),
  );
  [
    ["Under 18 år", 0],
    ["18–66 år", 1],
    ["67–79 år", 2],
  ].forEach(([w, k]) => [2026, 2040].forEach((y) => put3(kc(w + " i " + y, "Demografi", (r) => age(r, y, k), p1, { wd: 118 }))));
  const star = new Set([
      "sparepenger",
      "driftsresultat",
      "gjeld",
      "brukt-omsorg",
      "brukt-skole",
      "barnehagedekning",
      "sykehjem",
      "hjemmetjeneste",
      "leger",
      "grunnskolepoeng",
      "fodte",
      "nettoinnflytting",
      "enslige-eldre",
    ]),
    on = new Set(["sparepenger", "driftsresultat", "gjeld", "barnehagedekning", "sykehjem"]);
  KOM.fig.forEach(([id, s, l, t, g, u, dec, y, tab, ssb], k) =>
    put3(
      kc(
        s,
        g,
        (r, i) => KOM.v[k][i],
        (x) => nf(x, dec) + (u ? " " + u : ""),
        {
          u,
          off: on.has(id) ? 0 : 1,
          star: star.has(id),
          wd: 128,
          tip: l + ". " + y + ". " + (ssb ? "SSB, tabell " + tab : "Kilde: se detaljene") + ". Tema: " + t + ".",
        },
      ),
    ),
  );
  KS.meas
    .filter(
      (m) => m.level === "k" && !["old", "people", "free_reserve", "net_operating_result", "net_loan_debt", "care", "local"].includes(m.id),
    )
    .forEach((m) => {
      const f = /^f\d/.test(m.id),
        L = (r) => {
          const o = M[m.id]?.[r.code];
          if (!o) return null;
          return o[Object.keys(o).sort().pop()];
        };
      put3(
        kc(
          f
            ? m.name.replace(/, kroner per innbygger$/, ": regnskap, kr per innb.")
            : m.name.replace("kroner per innbygger", "kr per innb."),
          f || ["rt", "rtsum", "grant", "adm"].includes(m.id) ? "Økonomi" : m.id.startsWith("fh-") ? "Demografi" : "Annet",
          L,
          (x) => (m.unit === "år" ? String(x) : nf(x, m.dec) + (m.unit ? " " + m.unit : "")),
          { u: m.unit === "år" ? "" : m.unit, star: m.id === "rt", wd: 140, tip: m.name + ". " + m.years.at(-1) + ". " + (m.note || "") + " Kilde: " + m.src[0] },
        ),
      );
    });
  const lawN = KOM.law.map((L) => new Map(L));
  put3(
    kc(
      "Lokale forskrifter",
      "Lover",
      (r) => {
        const o = M.local[r.code];
        return o ? o[Object.keys(o).sort().pop()] : null;
      },
      0,
      { star: 1, off: 0, wd: 118, tip: "Kunngjort i Norsk Lovtidend. Noen kan være avløst av nyere." },
    ),
  );
  put3(
    kc("Lover bak dem", "Lover", (r, i) => KOM.law[i].filter(([k]) => docs[k][1] === 0).length || null, 0, {
      star: 1,
      off: 0,
      wd: 110,
      tip: "Hvor mange ulike lover de lokale forskriftene bygger på. Listen står i detaljene.",
    }),
  );
  [...users]
    .sort((a, b) => b[1] - a[1])
    .forEach(([k, n], q) =>
      put3(
        kc("Etter " + docs[k][0].charAt(0).toLowerCase() + docs[k][0].slice(1), "Lover", (r, i) => lawN[i].get(k) || null, 0, {
          star: q < 3,
          wd: 136,
          tip: "Lokale forskrifter i kommunen som bygger på " + docs[k][0] + ". " + nf(n) + " av " + n0 + " kommuner har minst én.",
        }),
      ),
    );
  const F2 = KOM.form.map((f) => new Set(f)),
    P2 = KOM.page.map((f) => new Set(f)),
    nF = F2.filter((f) => f.size).length,
    nP = P2.filter((f) => f.size).length,
    byS = KOM.st
      .map((s, k) => [k, s, F2.reduce((n, f) => n + f.has(k), 0) + P2.reduce((n, f) => n + f.has(k), 0)])
      .sort((a, b) => b[2] - a[2]);
  put3(
    kc("Tjenester med skjema", "Tjenester", (r, i) => F2[i].size || null, 0, {
      star: 1,
      off: 0,
      wd: 118,
      tip: "Tjenester der vi har funnet kommunens søknadsskjema. «–» betyr at vi ikke har funnet skjemalisten.",
    }),
  );
  put3(
    kc("Tjenester på nettsiden", "Tjenester", (r, i) => P2[i].size || null, 0, {
      ki: 1,
      wd: 118,
      tip: "Vi har lest nettsidene til " + nP + " kommuner. KI har koblet sidene til tjenestene. Ikke kontrollert.",
    }),
  );
  byS.forEach(([k, s, n]) =>
    put3({
      h: s,
      g: "Tjenester",
      off: 1,
      wd: 150,
      ki: 1,
      sv: 1,
      t: "cat",
      tip: "Har kommunen et skjema eller en nettside for tjenesten? Funnet hos " + nf(n) + " kommuner. «–» betyr ikke funnet.",
      v: (r) => {
        const i = ix(r);
        return i < 0 ? "–" : P2[i].has(k) ? "Nettside" : F2[i].has(k) ? "Skjema" : "–";
      },
      l: (r) => {
        const i = ix(r);
        if (i < 0 || (!F2[i].has(k) && !P2[i].has(k))) return null;
        if (!KLINK) {
          KLINK = {};
          getF("kom-lenker.json")
            .then((d) => {
              KLINK = d;
              if (A === Q) table();
            })
            .catch(() => {});
        }
        return KLINK[r.code]?.[k] || null;
      },
    }),
  );
  put3({ ...old["Fylke eller by"], off: 0, wd: 150 });
  put3({ ...old[bY("{ROBEK}")], wd: 190, tip: ROBEKIS + " " + rbFrom() });
  put3(old["Første året"]);
  put3(old["Kilde for tallet på kartet"]);
  Q.cols.splice(0, Q.cols.length, ...N);
  Q.sort = 0;
  Q.aspNote = {
    Tjenester:
      "Vi har lest nettsidene til " +
      nP +
      " kommuner og funnet skjemaene til " +
      nF +
      ". «–» betyr ikke funnet, ikke at tjenesten mangler. KI har koblet sidene til tjenestene.",
    Lover: "Lovene kommunens egne forskrifter bygger på. Lover som gjelder likt for alle kommuner, står under Lovverk.",
  };
  const L0 = Q.lists,
    sv = new Map([...slug].map(([r, q]) => [q, r]));
  Q.lists = (r) => {
    const i = ix(r);
    return i < 0
      ? L0(r)
      : [
          ["Lover bak de lokale forskriftene", KOM.law[i].filter(([k]) => docs[k][1] === 0).map(([k]) => T.rows[k])],
          [
            "Tjenester vi har funnet hos kommunen",
            [...new Set([...KOM.page[i], ...KOM.form[i]])].map((k) => sv.get(KOM.stid[k])).filter(Boolean),
          ],
          ...L0(r),
        ];
  };
}
/* One press shows or hides the most important columns of a theme */
const aspCols = (a) => {
    const I = A.cols
        .map((c, i) => i)
        .filter((i) => (aspOf(A.cols[i]) === a && !A.cols[i].mo) || (aspOf(A.cols[i]) === a && A.cols[i].star)),
      s = I.filter((i) => A.cols[i].star);
    return s.length ? s : I.slice(0, 4);
  },
  aspOn = (a) => {
    const I = aspCols(a);
    return I.length > 0 && I.every((i) => S.cols.has(i));
  };
function toggleAsp(a) {
  const I = aspCols(a),
    L = shownCols();
  if (aspOn(a)) {
    I.forEach((i) => S.cols.delete(i));
    S.ord = L.filter((i) => !I.includes(i));
    if (I.includes(S.sort)) S.sort = A.sort;
  } else {
    const add2 = I.filter((i) => !S.cols.has(i));
    add2.forEach((i) => S.cols.add(i));
    S.ord = [...add2, ...L];
  }
  narrow();
  keep();
  aspBar();
  if ($("colp").matches(":popover-open")) columns();
  $("rows").scrollLeft = 0;
}
const aspFade = () => {
  const b = $("aspb");
  b?.classList.toggle("ov", b.scrollLeft + b.clientWidth < b.scrollWidth - 4);
};
addEventListener("resize", () => requestAnimationFrame(aspFade));
document.addEventListener(
  "scroll",
  (e) => {
    if (e.target.id === "aspb") aspFade();
  },
  true,
);
function aspBar() {
  const b = $("aspb");
  if (!b) return;
  requestAnimationFrame(() => {
    aspFade();
    requestAnimationFrame(aspFade);
  });
  if (A.id === "min") return minChips(b);
  if (A.id === "kommune") {
    if (places().length) return itemChips(b);
  }
  if (A.alt || A.dept || A.id === "tvillingen" || A.id === "borgerreisen" || isImp(A.id)) return kindChips(b);
  if (rowsMode()) return altChips(b);
  b.className = "";
  const has = ASP.slice(2, -1).filter((a) => aspCols(a).length); // one theme alone is no choice
  b.replaceChildren(
    ...(has.length > 1 ? has : []).map((a) =>
      el(
        "button",
        {
          type: "button",
          class: "chip",
          "aria-pressed": aspOn(a),
          style: "--c:var(--" + ASPI[a] + ")",
          title: (aspOn(a) ? "Skjul" : "Vis") + " det viktigste om " + asShown(a).toLowerCase(),
          onclick: () => toggleAsp(a),
        },
        a,
      ),
    ),
  );
}
/* ---- which columns to show, by theme, and in what order ---- */
function columns() {
  roles();
  const L = shownCols(),
    C2 = A.cols,
    qI = qCols(qOf()),
    std = qI
      ? JSON.stringify(qI) === JSON.stringify(L)
      : JSON.stringify([...fresh().cols].sort()) === JSON.stringify([...S.cols].sort()) && !S.ord,
    rest = C2.map((_, i) => i).filter((i) => (!L.includes(i) && !C2[i].mo) || (!L.includes(i) && C2[i].star)),
    box = el("div", { class: "opts" }),
    T3 = { num: "tall", day: "dato", cat: "liste", text: "tekst" },
    st = (columns.st ||= {});
  if (st.A !== A.id) Object.assign(st, { A: A.id, tab: "", q: "", all: new Set() });
  const row = (i) => {
    const c = C2[i],
      on = S.cols.has(i),
      k = L.indexOf(i);
    return el(
      "div",
      { class: "co" + (on ? " on" : ""), draggable: on ? "true" : null, "data-i": i },
      el("span", { class: "gp", "aria-hidden": "true" }, on ? ico("grip", 16) : null),
      el(
        "label",
        { title: c.tip || null },
        el("input", {
          type: "checkbox",
          role: "switch",
          checked: on ? "" : null,
          onchange: (e) => {
            const y = $("colp").scrollTop;
            if (e.target.checked) {
              S.cols.add(i);
              S.ord = [...L, i];
            } else {
              S.cols.delete(i);
              if (S.ord) S.ord = S.ord.filter((x) => x !== i);
              if (S.sort === i) S.sort = -1;
            }
            narrow();
            keep();
            aspBar();
            columns();
            $("colp").scrollTop = y;
            $("colp")
              .querySelector('[data-i="' + i + '"] input')
              ?.focus({ preventScroll: true });
          },
        }),
        el("span", {}, c.h),
        el("small", {}, T3[c.t] || ""),
      ),
      on
        ? el(
            "span",
            { class: "mv" },
            el(
              "button",
              {
                type: "button",
                "aria-label": "Flytt " + c.h + " mot venstre",
                disabled: k === 0 ? "" : null,
                onclick: () => {
                  place2(i, k - 1);
                  columns();
                },
              },
              ico("up", 15),
            ),
            el(
              "button",
              {
                type: "button",
                "aria-label": "Flytt " + c.h + " mot høyre",
                disabled: k === L.length - 1 ? "" : null,
                onclick: () => {
                  place2(i, k + 1);
                  columns();
                },
              },
              ico("down", 15),
            ),
          )
        : null,
    );
  };
  const draw3 = () => {
    const q = st.q.toLowerCase(),
      hit = (i) => (C2[i].h + " " + (C2[i].tip || "")).toLowerCase().includes(q),
      out2 = [];
    if (!st.tab) {
      const s = L.filter((i) => !q || hit(i));
      if (s.length) out2.push(el("h3", {}, "Vises nå (" + s.length + ")"), ...s.map(row));
    }
    for (const a of ASP) {
      if (st.tab && st.tab !== a) continue;
      const I = (st.tab ? C2.map((_, i) => i).filter((i) => !C2[i].mo || C2[i].star) : rest)
        .filter((i) => aspOf(C2[i]) === a && (!q || hit(i)))
        .sort((x, y) =>
          st.tab
            ? S.cols.has(y) - S.cols.has(x) || (y in {} ? 0 : (C2[y].star ? 1 : 0) - (C2[x].star ? 1 : 0))
            : (C2[y].star ? 1 : 0) - (C2[x].star ? 1 : 0),
        );
      if (!I.length) continue;
      const lim = q || st.all.has(a) ? 300 : st.tab ? 40 : 6;
      out2.push(el("h3", { style: "--c:var(--" + ASPI[a] + ")" }, a + " (" + nf(I.length) + ")"));
      if (A.aspNote?.[a] && (st.tab || q)) out2.push(el("p", { class: "soft" }, A.aspNote[a]));
      out2.push(...I.slice(0, lim).map(row));
      if (I.length > lim)
        out2.push(
          el(
            "button",
            {
              type: "button",
              class: "lnk2 mo2",
              onclick: () => {
                st.all.add(a);
                draw3();
              },
            },
            "Vis alle " + nf(I.length),
          ),
        );
    }
    box.replaceChildren(...(out2.length ? out2 : [el("p", { class: "soft" }, "Ingen kolonne passer. Prøv et annet ord.")]));
  };
  const tabs = el(
    "div",
    { class: "chips", role: "group", "aria-label": "Tema" },
    ["", ...ASP]
      .filter((a) => !a || C2.some((c) => aspOf(c) === a))
      .map((a) =>
        el(
          "button",
          {
            type: "button",
            class: "chip",
            "aria-pressed": st.tab === a,
            onclick: () => {
              st.tab = a;
              columns();
              $("colp").scrollTop = 0;
            },
          },
          a || "Alle",
        ),
      ),
  );
  $("colp").replaceChildren(
    ...[
      el(
        "div",
        { class: "mh" },
        el("b", {}, "Velg hva tabellen viser"),
        std
          ? null
          : el(
              "button",
              {
                type: "button",
                class: "lnk2",
                onclick: () => {
                  S.cols = new Set(qI || fresh().cols);
                  S.ord = qI || null;
                  S.w = {};
                  narrow();
                  aspBar();
                  columns();
                  keep();
                },
              },
              "Tilbake til standard",
            ),
      ),
      can().org || can().place ? el("div", { id: "whoc" }, whoBox("c")) : null,
      tabs,
      el("input", {
        type: "search",
        class: "f",
        value: st.q,
        "aria-label": "Finn en kolonne",
        placeholder: A.id === "kommune" ? "F.eks. barnehage, alkoholloven eller gjeld" : "Finn en kolonne",
        oninput: (e) => {
          st.q = e.target.value.trim();
          draw3();
        },
      }),
      box,
    ].filter(Boolean),
  );
  draw3();
  let from = null;
  box.ondragstart = (e) => {
    from = +e.target.closest(".co")?.dataset.i;
  };
  box.ondragover = (e) => {
    e.preventDefault();
    const t = e.target.closest(".co.on");
    box.querySelectorAll(".ovr").forEach((x) => x.classList.remove("ovr"));
    t?.classList.add("ovr");
  };
  box.ondrop = (e) => {
    e.preventDefault();
    const t = e.target.closest(".co.on");
    if (from != null && t) {
      place2(from, shownCols().indexOf(+t.dataset.i));
      columns();
    }
  };
}
$("whop").addEventListener("toggle", (e) => {
  if (e.newState === "open") {
    whoFill();
    near2($("whop"), $("whob"));
  }
});
$("colp").addEventListener("beforetoggle", (e) => {
  if (e.newState === "open") columns();
});
$("colp").addEventListener("toggle", (e) => {
  if (e.newState === "open") near2($("colp"), colAt?.isConnected ? colAt : $("colb"));
});
