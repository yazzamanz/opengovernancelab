/* ---- The four surfaces. Each gives only its words, its rows, its key figures and its pictures. The frame does the rest. ---- */
/* The surface's own period, also when a picture runs on a clock of years to come */
const ownP = () => (A?.clk === "life" && S.own ? S.own : S),
  inPeriod = (r) => r.hits.filter((h) => h >= ownP().from && h <= ownP().t).length,
  srcName = (u) =>
    /lovdata/.test(u)
      ? "Lovdata"
      : /ssb\.no/.test(u)
        ? "SSB"
        : /eur-lex/.test(u)
          ? "EUR-Lex"
          : /stortinget/.test(u)
            ? "Stortinget"
            : /forvaltningstvilling/.test(u)
              ? "Portalen"
              : "Kilden",
  SOURCE = {
    h: "Kilde",
    off: 1,
    v: (r) => {
      const u = r.links[1] || r.links[0];
      return u ? srcName(u) : "–";
    },
    l: (r) => r.links[1] || r.links[0],
  };
// The largest posts for running costs that a ministry's own chapter does not have (issue #1310): [chapter, chapter title, post, post title, millions now].
const driftPosts = (L) => {
  const w = L.map(
    ([, t, , pt, m], _, __, q = (pt || "").split(",")[0].trim()) => // the words after a comma are the budget's terms ("overslagsbevilgning", "kan overføres")
      t + (q && !/^driftsutgifter$/i.test(q) ? " (" + q + ")" : "") + " med " + (m >= 1000 ? nf(m / 1000, 1) + " milliarder" : nf(m) + " millioner"),
  );
  return w.length > 1 ? w.slice(0, -1).join(", ") + " og " + w.at(-1) : w[0];
};
const PLACE = (i) => {
    const n = DATA.geo.named[i],
      l = DATA.geo.local[i];
    if (!n && !l) return null;
    const m = new Map();
    (n || []).forEach((x) => m.set(x[0], [x[1], 0]));
    (l || []).forEach((x) => {
      const o = m.get(x[0]) || [null, 0];
      o[1] = x[1];
      m.set(x[0], o);
    });
    return m;
  },
  COSTS = () => DATA.geo.fn.map((f) => "f" + f[0]);
/* "Hvorfor se på denne" says only what is written for the one row; an action's advice for its whole list is not repeated there (issue #1307) */
const whyOf = (r) =>
    A.actions
      .filter((a) => (a.one || a.why) && actOf(a).includes(r))
      .map((a) => (a.one ? a.one(r) : [asShown(a.why(r)) + " ", a.ask]))
      .filter((w) => w?.length),
  /* The new EU acts that change an EU act this law or regulation refers to, each with its source and whether a decision of the EEA Joint Committee names it */
  euOne = (i) => {
    const L = DATA.eu.filter((e) => e[4].includes(i));
    if (!L.length) return null;
    return [
      (L.length === 1 ? "Én ny EU-regel endrer" : nf(L.length) + " nye EU-regler endrer") +
        " en EU-regel som denne viser til. Ingen norsk regel nevner " +
        (L.length === 1 ? "den" : "dem") +
        " ennå: ",
      ...L.slice(0, 5).flatMap((e, k) => [
        k ? "; " : "",
        out(e[3], e[0]),
        e[5] ? " (EØS-komiteen har tatt en beslutning)" : " (ingen beslutning i EØS-komiteen funnet)",
      ]),
      L.length > 5 ? " og " + nf(L.length - 5) + " til." : ".",
      " Spør departementet om denne regelen må endres.",
    ];
  },
  /* Regulations last changed before OLD. Those made before it with no change in the data are not among them, and are named beside them: no change
     in the data does not prove that none was made (issue #1307). Both go by unchanged30, where a regulation with no day of change counts from the day it was made. */
  oldY = () => +iso(OLD).slice(0, 4),
  isOld = (r) => r.kind === 1 && r.changed != null && unchanged30(r),
  oldNone = (r) => r.kind === 1 && r.changed == null && unchanged30(r),
  oldName = (n) => nf(n) + (n === 1 ? " forskrift" : " forskrifter") + " ble sist endret før " + oldY(),
  oldFact = (n, of) => {
    const m = actOf({ rows: oldNone }).length;
    return (
      (of == null ? oldName(n) : nf(n) + " av " + nf(of) + " forskrifter ble sist endret før " + oldY()) +
      "." +
      (m
        ? " " +
          nf(m) +
          (m === 1 ? " annen er laget" : " andre er laget") +
          " før " +
          oldY() +
          ", men dataene viser ingen endring av " +
          (m === 1 ? "den" : "dem") +
          ". Enten er " +
          (m === 1 ? "den aldri endret" : "de aldri endret") +
          ", eller så mangler endringen i dataene."
        : "")
    );
  },
  /* Of the laws and regulations with something on 1 January, those that only begin to apply that day: every part of theirs then is "starts" or
     "starts_in_part" (issue #1307). The others are changed, repealed in part, or are acts that change others. */
  nyStarts = (L) => {
    const k = new Map();
    for (const c of DATA.coming)
      if (c[0] === NY) k.set(c[1], (k.get(c[1]) ?? true) && c[3].every((x) => x === "starts" || x === "starts_in_part"));
    return L.filter((r) => k.get(r.i)).length;
  },
  nyName = (L, what) => nf(L.length) + " " + what + (nyStarts(L) ? " endres eller begynner å gjelde 1. januar" : " endres 1. januar"),
  nyFact = (L, what) => {
    const s = nyStarts(L);
    return nf(L.length - s) + " " + what + " blir endret " + NYW() + "." + (s ? " " + nf(s) + " begynner å gjelde den dagen." : "");
  };
/* The ministry of an EU rule is a program's guess, and that of a law is not: the column has the mark only where a row with a guess is shown */
const DEPG = {
  h: "Departement",
  pr: 1,
  prIf: (r) => r.guess,
  tip: "For EU-regler er departementet gjettet av et program, ut fra norske regler EU-regelen berører. Hører de til flere departementer, står det «Uten departement».",
};
/* The rules behind a service that change at the new year */
const changedNY = (r) =>
  r.base
    .filter((j) => docRow(j).hits.includes(NY))
    .map((j) => docRow(j).name)
    .join(", ");
/* A law or regulation that is adopted and not in force: its row in "coming", where the day may be missing */
const notYet = (i) =>
    DATA.coming.find((c) => c[1] === i && c[3].includes("starts") && (c[0] == null || c[0] > TODAY)) ||
    ((DATA.nif || []).includes(i) ? [null, i, "", ["starts"], null] : undefined),
  // A newer law with the same name that is not in force: [document, day]. The data does not say that it replaces this one, so the page says "samme navn".
  nextLaw = (i) => {
    const d = DATA.docs[i];
    if (d?.[1] !== 0) return null;
    const j = DATA.docs.findIndex((o, k) => o[1] === 0 && o[0] === d[0] && o[4] > d[4] && notYet(k));
    return j < 0 ? null : [j, notYet(j)[0]];
  };
/* A change whose day no note gives stands on the day its act was adopted, and the page says so (issue #1304). ADOPTED is the place of "adopted" in
   the build's read_from of data.json's "changes". */
const ADOPTED = 3,
  ADOPTED_DAY = ", dagen endringen ble vedtatt. Ingen note sier når den begynte å gjelde.",
  adoptedOnly = (changes) => {
    const n = changes.filter((c) => c[4] === ADOPTED).length;
    const it = n === 1 ? "den" : "de";
    return n ? " " + nf(n) + (n === 1 ? " endring står" : " endringer står") + " på dagen " + it + " ble vedtatt, fordi ingen note sier når " + it + " begynte å gjelde." : "";
  };
/* What is coming, in words (issue #1384). The keys are the kinds of change in "Coming changes" in the contract; "change" alone is in the fallback. */
const COMES = {
  add: "Nytt legges til",
  repeal: "Oppheves",
  heading: "Ny overskrift",
  starts: "Begynner å gjelde",
  starts_in_part: "Flere deler begynner å gjelde",
  ends: "Slutter å gjelde",
  amending_act: "Endrer andre lover eller forskrifter",
};
/* A row is named by its law, so a repeal or an end says what goes: the bare words would read as the whole law. The data of a repeal never tells that
   the whole act goes, so that is not said. An end that names no part is the document's own last day, from its header. */
const which = (parts, [one, sections, part, more, none]) => {
  if (!parts?.length) return none;
  if (parts.every((p) => p[0].startsWith("§"))) return parts.length === 1 ? parts[0][0] + one : sections;
  return parts.length === 1 ? part : more;
};
const goes = (parts) => which(parts, [" oppheves", "Paragrafer oppheves", "En del oppheves", "Deler oppheves", "Noe oppheves"]);
const stops = (parts) =>
  which(parts, [" slutter å gjelde", "Paragrafer slutter å gjelde", "En del slutter å gjelde", "Deler slutter å gjelde", "Slutter å gjelde"]);
/* A row has every kind its parts have. With more than one, no single word is true of all of it, and a repeal of a part is still said. */
const comes = (kinds, parts) => {
  if (kinds.length === 1) {
    if (kinds[0] === "repeal") return goes(parts);
    return kinds[0] === "ends" ? stops(parts) : COMES[kinds[0]] || "Vedtatt endring";
  }
  return kinds.includes("repeal") ? "Vedtatt endring, noe oppheves" : "Vedtatt endring";
};
/* How many sections of a coming row change, are new, are repealed, begin or end to apply, from each part's own kinds (issue #1304). Rows of the same
   law and day by other acts then differ in the row itself. A section with a repeal is counted as repealed, one that is only added as new, one that
   only begins or ends as that, and every other as changed. Parts that are no section are counted apart. A row of the data before #1304 has no kinds. */
const COUNTED = [
  ["repeal", "oppheves", "oppheves"],
  ["add", "ny", "nye"],
  ["starts", "begynner å gjelde", "begynner å gjelde"],
  ["ends", "slutter å gjelde", "slutter å gjelde"],
  ["change", "endres", "endres"],
];
const howOne = (kinds) =>
  kinds.includes("repeal")
    ? "repeal"
    : kinds.every((k) => k === "add")
      ? "add"
      : kinds.every((k) => k === "starts" || k === "starts_in_part")
        ? "starts"
        : kinds.every((k) => k === "ends")
          ? "ends"
          : "change";
const howMany = (parts) => {
  if (!parts?.length || parts.some((p) => !Array.isArray(p[2]))) return "";
  const secs = parts.filter((p) => p[0].startsWith("§")),
    n = {};
  for (const p of secs) n[howOne(p[2])] = (n[howOne(p[2])] || 0) + 1;
  const said = COUNTED.filter(([k]) => n[k]).map(([k, one, more]) => nf(n[k]) + " " + (n[k] === 1 ? one : more)),
    other = parts.length - secs.length;
  return [
    said.length === 1
      ? nf(secs.length) + (secs.length === 1 ? " paragraf " + COUNTED.find(([k]) => n[k])[1] : " paragrafer " + COUNTED.find(([k]) => n[k])[2])
      : said.length
        ? nf(secs.length) + " paragrafer: " + said.join(", ")
        : "",
    other ? nf(other) + (other === 1 ? " annen del" : " andre deler") : "",
  ]
    .filter(Boolean)
    .join("; ");
};
function surfaces() {
  const D = DATA.docs,
    hits = D.map(() => []);
  DATA.changes.forEach((c) => hits[c[1]].push(c[0]));
  DATA.coming.forEach((c) => c[0] != null && c[0] > TODAY - 2 && hits[c[1]].push(c[0]));
  hits.forEach((h) => h.sort((a, b) => a - b));
  const up = D.map(() => []),
    down = D.map(() => []);
  DATA.links.forEach(([a, b]) => {
    up[a].push(b);
    down[b].push(a);
  });
  const same = new Map();
  D.forEach((d) => d[1] === 0 && same.set(d[0], (same.get(d[0]) || 0) + 1));
  // Two laws with one name are told apart by the year
  // A law or regulation that is passed and has not begun to apply says so in its row (issue #1308)
  const nif = new Set(DATA.nif || []),
    nameOf = (d, i) =>
      d[1] === 0 && same.get(d[0]) > 1
        ? d[0] + " (" + d[4].slice(0, 4) + (notYet(i) ? ", vedtatt, ikke i kraft" : "") + ")"
        : nif.has(i)
          ? d[0] + " (vedtatt, ikke i kraft)"
          : d[0];
  const docRows = D.map((d, i) => ({
    id: "d" + i,
    i,
    name: nameOf(d, i),
    kind: d[1],
    ai: d[1] === 3,
    dep: d[2],
    changed: d[3],
    size: down[i].length,
    hits: hits[i],
    color: KIND[d[1]][1],
    links: hrefs(d),
    places: PLACE(i),
  }));
  for (const [i, p] of Object.entries(DATA.pay)) docRows[i].pay = p;
  const soon = D.map(() => 0);
  DATA.coming.forEach((c) => {
    if (c[0] == null || c[0] > TODAY) soon[c[1]]++;
  });
  DATA.eu.forEach((e) => e[4].forEach((i) => soon[i]++));
  DATA.bills.forEach((b) => b[2].forEach((i) => soon[i]++));
  const under = (r, ...k) => (r.i == null ? null : down[r.i].reduce((n, j) => n + (k.includes(D[j][1]) ? 1 : 0), 0)),
    // A count of what we have linked to a law (issue #1322). Nought is a count, and the files write it as 0; the table shows "–" for it.
    // Only a row that is no law or regulation (r.i == null) has nothing counted, and is left empty.
    count0 = (v) => ({ v, zero: 1, f: (r) => (v(r) ? nf(v(r)) : "–") }),
    kr = (r) => (r.a ? r.a.at(-1) : r.pay ? r.pay[0][1] || r.pay[1][1] : null),
    kr0 = (r) => (r.a ? r.a.at(-2) : r.pay ? (r.pay[0][1] ? r.pay[0][0] : r.pay[1][0]) : null);
  const inP = (r, s) => r.hits.some((h) => h >= s.from && h <= s.t),
    depCol = { h: "Departement", v: (r) => depName(r.dep) },
    isRule = (r) => r.i != null && D[r.i][1] < 2, // a law or a regulation: the only rows whose changes we have
    inCount = (rows, s) => rows.reduce((n, r) => n + (inP(r, s) ? 1 : 0), 0);
  const yi = (y) => clamp(y - B.years[0], 0, B.years.length - 1),
    year = (t) => new Date(T0 + t * 864e5).getUTCFullYear(),
    B = DATA.money,
    total = (o, k) => Object.values(o).reduce((n, a) => n + a[k], 0);
  // The year that runs is not over, so a curve that held it would end in a fall that has not happened (issue #1613): the last point is the last whole year
  const perYear = (rows) => {
    const a = Array(year(TODAY) - B.years[0]).fill(0);
    rows.forEach((r) =>
      r.hits.forEach((h) => {
        const y = year(h) - B.years[0];
        if (y >= 0 && y < a.length) a[y]++;
      }),
    );
    return a;
  };
  const change = (a, b) => (b >= a ? "+" : "−") + nf(Math.abs(b / a - 1) * 100, 0) + " %";
  // What a coming change is to, in Lovdata's words: the column has the first three, the details all of them with the section's title
  const secsShort = (r) =>
      !r.secs ? "–" : !r.secs.length ? "Ikke oppgitt" : r.secs.slice(0, 3).map((p) => p[0]).join(", ") + (r.secs.length > 3 ? " og " + nf(r.secs.length - 3) + " til" : ""),
    secsLong = (r) =>
      !r.secs.length ? "Ingen paragraf er nevnt" : r.secs.map((p) => (p[1] ? p[0] + " " + p[1] : p[0])).join("; ");
  const evRows = [
    ...DATA.changes.map((c) => [c[0], c[1], c[2], c[3], "Endret", "", null, c[4] === ADOPTED]),
    ...DATA.coming
      .filter((c) => c[0] != null && c[0] > TODAY - 2)
      .map((c) => [
        c[0],
        c[1],
        c[2],
        null,
        comes(c[3], c[6]),
        c[5],
        c[6],
      ]),
  ].map((c, k) => {
    const d = D[c[1]];
    return {
      id: "e" + k,
      name: docRows[c[1]].name,
      kind: d[1],
      dep: d[2],
      changed: c[0],
      hits: [c[0]],
      color: KIND[d[1]][1],
      origin: c[3],
      what: c[4],
      act: c[2],
      actTitle: c[5] || "",
      secs: c[6] || null, // the parts the act changes, in Lovdata's words (issue #1365); null for a change that is in force
      byAdoption: !!c[7], // no note gives the day it began to apply, so it stands on the day it was adopted (issue #1304)
      links: hrefs(d),
      doc: c[1],
      size: 0,
      places: PLACE(c[1]),
    };
  });
  evRows.push(
    ...DATA.eu.map((e, k) => ({
      id: "w" + k,
      name: e[0] + ": " + e[1],
      nb: e[6]?.[0], // a Norwegian working title AI translated, with its mark (issue #1366); the official title stays the name
      nbm: e[6]?.[1],
      kind: 2,
      dep: new Set(e[4].map((i) => D[i][2])).size === 1 ? D[e[4][0]][2] : -1,
      guess: 1, // the ministry
      changed: null,
      adopted: e[2],
      hits: [],
      color: "guide",
      origin: 2,
      what: "Ny EU-regel, ingen norsk regel nevner den. " + (e[5] ? "EØS-komiteen har tatt en beslutning om den" : "Ingen beslutning i EØS-komiteen funnet"),
      links: [null, e[3]],
      wait: 1,
      size: 0,
      base: e[4],
    })),
    ...DATA.bills.map((b, k) => ({
      id: "b" + k,
      name: b[0],
      kind: 3,
      dep: b[2].length ? D[b[2][0]][2] : -1,
      changed: null,
      hits: [],
      color: "svc",
      origin: 0,
      what: "Lovforslag i Stortinget",
      links: [null, b[1]],
      wait: 1,
      size: 0,
      base: b[2],
    })),
  );
  const LEV = ["kommune", "fylkeskommune", "kommune og fylkeskommune", "stat"],
    LN = { kommune: "Kommune", fylkeskommune: "Fylkeskommune", "kommune og fylkeskommune": "Kommune og fylke", stat: "Stat" },
    LC = { kommune: "svc", fylkeskommune: "guide", "kommune og fylkeskommune": "form", stat: "law" };
  const svRows = DATA.services.map((s, k) => ({
    id: "s" + k,
    name: s[0],
    area: s[1],
    kind: LEV.indexOf(s[2]),
    giver: s[2],
    dep: s[3].length ? D[s[3][0]][2] : -1,
    base: s[3],
    result: s[5],
    who: s[6],
    slug: s[4], // the service's own id, often the everyday word: barnehageplass (issue #1302)
    hits: [...new Set(s[3].flatMap((i) => hits[i]))].sort((a, b) => a - b),
    color: LC[s[2]],
    size: s[3].length,
    links: [P + "service-type/" + encodeURIComponent("service_type:" + s[4])],
    ai: 1,
  }));
  svRows.forEach((r) => (r.changed = r.hits.filter((h) => h <= TODAY).pop() ?? null));
  const GR = Object.keys(DATA.groups),
    GC = { folk: "law", fag: "reg", drift: "guide", ukjent: "mute", sak: "svc", ledelse: "in", stotte: "form" },
    ys = ["2023", "2024", "2025"],
    yd = (y) => num(y + "-12-31"),
    yOf = (t) => String(clamp(year(t) - (iso(t).endsWith("12-31") ? 0 : 1), 2023, 2025));
  const ocRows = DATA.occ.map((o) => ({
    id: "o" + o[0],
    name: o[1],
    kind: GR.indexOf(o[2]),
    group: o[2],
    years: o[3],
    dep: -1,
    hits: ys.map(yd),
    color: GC[o[2]],
    ai: 1,
    links: ["https://www.ssb.no/statbank/table/11418"],
    get size() {
      return (o[3]["2025"] || [0])[0];
    },
  }));
  const oc = (r, t, k = 0) => (r.years[yOf(t)] || [0, 0, 0])[k];
  const isAdm = (r) => DATA.groups[r.group][1];
  const RIV = {
      in: [
        ["Folk betaler direkte", "tax_people", "social_security"],
        ["Moms og avgifter", "vat", "fees"],
        ["Arbeidsgivere", "employers"],
        ["Selskaper", "tax_companies"],
        ["Staten selv", "returns", "other"],
        ["Oljefondet", "fund"],
      ],
      out: [
        ["Pensjonister", "pension"],
        ["Syke og uføre", "sick"],
        ["Barnefamilier", "families"],
        ["Arbeidssøkere og studenter", "jobless", "students"],
        ["Strøm- og bostøtte", "power", "housing"],
        ["Kommuner og fylker", "kommuner"],
        ["Sykehus", "hospitals"],
        ["Leger, tannleger, medisin", "care"],
        ["Universiteter og skoler", "schools"],
        ["Politi, Nav og resten av staten", "state"],
        ["Forsvaret", "defence"],
        ["Vei, bane og reiser", "roads"],
        ["Ukraina og andre land", "abroad"],
        ["Bedrifter og bønder", "business", "farming"],
        ["Kultur, renter og andre", "associations", "lenders", "others"],
      ],
    },
    river = ["in", "out"].flatMap((q) =>
      RIV[q].map(([n, ...ids]) => {
        const F = ids.map((i) => B[q].find((x) => x[0] === i)),
          V = ids.map((i) => B[q === "in" ? "ain" : "aout"][i]);
        return {
          id: q + ids[0],
          side: q,
          name: n,
          notes: F.filter((f) => f[3]).map((f) => [f[1], ...f[3]]),
          what:
            F.map((f) => f.length && (F.length > 1 ? f[1] + ": " : "") + f[2]).join(" ") +
            (ids[0] === "tax_people" || ids[0] === "tax_companies"
              ? " Fram til 2018 er det meste av skatten fra selskaper regnet med hos folk, for budsjettet skiller dem ikke."
              : ""),
          a: V[0].map((_, k) => V.reduce((m, v) => m + v[k], 0)),
          // The first year the budget has the tax from companies apart: the year before it holds something else, so the two are never compared
          cut: { tax_people: [2019, "Selskaper skilt ut"], tax_companies: [2019, "Skilt ut i 2019"] }[ids[0]],
        };
      }),
    );
  // Said only while it is so: these two rest on the days in the data, and a later build has other days.
  const perDay = DATA.coming.reduce((m, c) => (c[0] > TODAY && m.set(c[0], (m.get(c[0]) || 0) + 1), m), new Map()),
    topDay = (perDay.get(NY) || 0) > 0 && Math.max(...perDay.values()) === perDay.get(NY);
  const NYN = evRows.filter((r) => !r.wait && r.changed === NY).length,
    lastYear = (r) => r.hits.filter((h) => h >= YA && h <= TODAY).length,
    often = {};
  evRows.forEach((r) => {
    if (!r.wait && r.changed >= YA && r.changed <= TODAY) often[r.doc] = (often[r.doc] || new Set()).add(r.changed);
  });
  const grew = (r) => (r.years["2023"] && r.years["2025"] && r.years["2023"][0] >= 1 ? r.years["2025"][0] / r.years["2023"][0] - 1 : 0),
    bn = (L) => L.reduce((n, r) => n + (r.years["2025"] || [0])[0], 0),
    // v is in milliards. Under half a milliard it is said in millions, so that a small amount is never read as nothing.
    mrdWords = (v) => (v < 0.5 ? nf(v * 1000, v < 0.01 ? 1 : 0) + " millioner" : nf(v, v < 10 ? 1 : 0) + " milliarder"),
    support = ocRows.filter((r) => r.group === "stotte"),
    top1 = (L) => [...L].sort((a, b) => b.size - a.size)[0],
    admAll = bn(ocRows.filter(isAdm)),
    admGrew = admAll / ocRows.filter(isAdm).reduce((n, r) => n + (r.years["2023"] || [0])[0], 0) - 1,
    allGrew = bn(ocRows) / ocRows.reduce((n, r) => n + (r.years["2023"] || [0])[0], 0) - 1;
  return [
    {
      id: "tvillingen",
      name: "Tvillingen",
      title: "Hvordan henger lover, penger og tjenester sammen?",
      about:
        "Lovene står øverst. Forskrifter, veiledning, tjenester og skjemaer bygger på dem. Til venstre kommer statens penger inn, til høyre går de ut.",
      src: "Lovdata, regjeringen.no, Stortinget, DFØ og tjenesteeierne. Pengene er vedtatt budsjett for alle årene, ikke det staten faktisk brukte. KI har sortert hvem pengene går til og foreslått tjenestene.",
      rows: docRows,
      kinds: KIND.slice(0, 5),
      from: Y10,
      to: TODAY,
      min: Y20,
      max: TODAY + 369,
      river,
      riverAt: (t) => yi(year(t)),
      kpis: (rows, s) => {
        const k = yi(year(s.t)),
          R = rows.filter(isRule), // never out of guides, services and money, whose changes no one has followed (issue #1613)
          py = perYear(R);
        return [
          [
            nf(inCount(R, s)),
            "av " + nf(R.length) + " lover og forskrifter " + (s.from >= TODAY - 1 ? "endres fram til " + say(s.t) : "er endret siden " + say(s.from)),
            py.slice(Math.max(0, yi(year(s.from + 3)))),
            "law",
            Math.max(0, k - Math.max(0, yi(year(s.from + 3)))),
          ],
          [
            nf(total(B.aout, k)) + " mrd. kr",
            "går ut av statsbudsjettet i " + B.years[k],
            B.years.map((_, q) => total(B.aout, q)),
            "out",
            k,
          ],
          [nf(B.ain.fund[k]) + " mrd. kr", "hentes fra oljefondet i " + B.years[k], B.ain.fund, "in", k],
          ...(() => {
            const e = euAt(s.from, s.t),
              whole = e.Y.filter((y) => y < year(TODAY)),
              at = Math.max(0, e.y1 - e.y0);
            return [
              [
                nf(e.n),
                "EU-regler fra " + yearsW(e.y0, e.y1) + " er nevnt i en norsk regel",
                whole.map((y) => DATA.euin[y] || 0),
                "guide",
                at,
              ],
              [
                yearOf(s.t) < euFrom() ? "–" : nf(e.w),
                yearOf(s.t) < euFrom()
                  ? bY("Nye EU-regler er bare sjekket fra {EU}")
                  : "EU-regler fra " + yearsW(e.w0, e.y1) + " er ikke nevnt i noen norsk regel ennå",
                whole.map((y) => DATA.eu.filter((q) => q[2] != null && yearOf(q[2]) === y).length),
                "dep",
                at,
              ],
            ];
          })(),
        ];
      },
      cols: [
        { h: "Type", wd: 118, v: (r) => KIND[r.kind][0] },
        {
          h: bY("Kroner i {Y}"),
          n: 1,
          wd: 156,
          mo: 1,
          ki: 1,
          tip: PAYTIP,
          u: "mrd. kr",
          uw: ["Inn eller ut", (r) => (r.a ? (r.side === "in" ? "inn" : "ut") : r.pay[0][1] ? "ut" : "inn")],
          v: (r) => kr(r) || null,
          f: (r) =>
            kr(r) ? nf(kr(r), kr(r) < 10 ? 1 : 0) + " mrd. " + (r.a ? (r.side === "in" ? "inn" : "ut") : r.pay[0][1] ? "ut" : "inn") : "–",
        },
        {
          h: bY("Fra {Y-1}"),
          n: 1,
          wd: 112,
          mo: 1,
          tip: PAYTIP,
          u: "%",
          v: (r) => (kr(r) && kr0(r) ? (kr(r) / kr0(r) - 1) * 100 : null),
          f: (r) => (kr(r) && kr0(r) ? (kr(r) >= kr0(r) ? "+" : "−") + nf(Math.abs(kr(r) / kr0(r) - 1) * 100, 1) + " %" : "–"),
        },
        { h: "Endringer", n: 1, wd: 120, v: (r) => (isRule(r) ? inPeriod(r) : null) }, // "–" for a guide or a form: we do not follow their changes, and 0 would say there are none
        { h: "Venter", n: 1, wd: 102, ...count0((r) => (r.i == null ? null : soon[r.i])) },
        { h: "Sist endret", n: 1, wd: 134, v: (r) => r.changed, f: (r) => (r.changed == null ? "–" : say(r.changed)) },
        { h: "Forskrifter", n: 1, wd: 122, ...count0((r) => under(r, 1)) },
        { h: "Veiledere", n: 1, wd: 118, ...count0((r) => under(r, 2)) },
        {
          h: "Tjenester",
          ki: 1,
          n: 1,
          wd: 118,
          ...count0((r) => {
            if (r.i == null) return null;
            if (!depCol.n) {
              depCol.n = D.map(() => 0);
              surf("tjenester").rows.forEach((s) => new Set(s.base).forEach((i) => depCol.n[i]++));
            }
            return depCol.n[r.i];
          }),
        },
        { h: "Skjemaer", n: 1, wd: 114, ...count0((r) => under(r, 4)) },
        { h: "Ord", n: 1, wd: 98, v: (r) => (r.i != null && DATA.wc[r.i]) || null },
        { h: "Departement", v: (r) => (r.a ? "–" : depName(r.dep)) },
        { h: "Står under", n: 1, off: 1, v: (r) => r.size },
        { h: "Bygger på", n: 1, off: 1, v: (r) => (r.i == null ? null : up[r.i].length) },
        { h: "Nummer", off: 1, v: (r) => (r.i != null && r.kind < 2 ? D[r.i][4] : "–") },
        SOURCE,
      ],
      sort: -2,
      geo: ["own", "rt", "rtsum", "adm", "old", "people", "local", "net_operating_result", "free_reserve"],
      views: [
        ["Pyramide", "pyramid", "Hver prikk er en rad i tabellen. De som er endret i perioden, lyser."],
        ["Flater", "tree", "Trykk på en flate for å gå inn i den."],
        ["Departement", "groups", "Prikkene er samlet etter departement."],
        ["Fordeling", "bars", "Hvor mange hvert departement har. Den sterke delen er endret i perioden."],
        ["Kart", "map", "Velg en kommune på kartet, så viser tabellen det som gjelder der."],
      ],
      group: (r) => depName(r.dep),
      facts: (r) => [
        ["Type", KIND[r.kind][0]],
        ...(r.i != null && nif.has(r.i) ? [["Gjelder", "Vedtatt, ikke i kraft"]] : []),
        ...(nextLaw(r.i) ? [["Ny lov med samme navn", "Vedtatt, men ikke i kraft"]] : []),
        ["Departement", depName(r.dep)],
        ["Står under", nf(r.size) + " dokumenter"],
        ["Sist endret", r.changed == null ? "Ikke oppgitt" : say(r.changed)],
      ],
      lists: (r) => [
        ["Ny lov med samme navn, ikke i kraft", [nextLaw(r.i)].filter(Boolean).map(([j]) => docRows[j])],
        ["Bygger på", up[r.i].map((j) => docRows[j])],
        ["Står under", down[r.i].map((j) => docRows[j])],
      ],
      actions: [
        {
          id: "euv",
          name: () => nf(DATA.eu.length) + " nye EU-regler er ikke nevnt i norske regler",
          rows: (r) => r.i != null && (euBase.s ||= new Set(DATA.eu.flatMap((e) => e[4]))).has(r.i),
          fact: (L) =>
            nf(DATA.eu.length) +
            bY(" EU-regler fra {EU} til nå er ikke nevnt i noen norsk regel. De berører ") +
            nf(L.length) +
            " norske lover og forskrifter. " +
            nf(DATA.euj) +
            " av dem er tatt opp i en beslutning i EØS-komiteen. For de andre fant vi ingen beslutning i EØS-komiteen. Da vet vi ikke om de skal gjelde i Norge.",
          read: "Når EU endrer en regel Norge har tatt inn, blir den norske regelen gammel til den også endres. Noen av reglene kan være uten betydning for Norge.",
          ask: "Start med de " + nf(DATA.euj) + " som EØS-komiteen har tatt en beslutning om. Spør departementet om den norske regelen må endres.",
          one: (r) => euOne(r.i),
        },
        {
          id: "bredt",
          name: (L) => nf(L.length) + " endrede lover treffer bredt",
          rows: (r) => r.kind === 0 && r.size >= 100 && lastYear(r) > 0,
          span: [YA, TODAY],
          fact: (L) =>
            nf(L.length) + " lover er endret de siste tolv månedene og har minst 100 forskrifter, veiledere eller skjemaer under seg.",
          read: "Når loven øverst endres, kan det som står under, bli feil uten at noen merker det.",
          why: (r) => "Loven er endret de siste tolv månedene, og " + nf(r.size) + " dokumenter hører til den.",
          ask: "Velg en lov, og gå gjennom veiledere og skjemaer som bygger på den.",
        },
        {
          id: "gamle",
          name: (L) => oldName(L.length),
          rows: isOld,
          fact: (L) => oldFact(L.length),
          read: "Alder er ingen grunn til å ta bort en regel. Mange av de viktigste har stått urørt lenge.",
          ask: "Se under Forenkle i Lovverk. Der er det andre tegn som teller.",
        },
        {
          id: "nyttar",
          name: (L) => nyName(L, "lover og forskrifter"),
          rows: (r) => r.hits.includes(NY),
          span: [YA, NY + 30],
          fact: (L) => nyFact(L, "lover og forskrifter"),
          read: topDay ? "Ingen annen dag framover i dataene har så mange." : "Mange regler skifter samtidig ved årsskiftet.",
          ask: "Filtrer på departementet ditt, og merk det som angår dere.",
        },
        {
          id: "drift",
          idea: 1,
          name: () => {
            const o = DATA.depadm[S.dep === "" ? "" : depName(+S.dep)];
            return o
              ? "Departementet bruker " + nf(o[1]) + " millioner på seg selv"
              : "Staten bruker " +
                  nf(Object.values(DATA.depadm).reduce((n, x) => n + x[1], 0) / 1000, 1) +
                  " milliarder på å drive departementene";
          },
          fact: () => {
            const n = S.dep === "" ? "" : depName(+S.dep),
              o = DATA.depadm[n];
            return o
              ? n +
                  " har " +
                  nf(o[1]) +
                  bY(" millioner kroner til egen drift i {Y}, mot ") +
                  nf(o[0]) +
                  bY(" i {Y-1}.") +
                  (n.startsWith("Utenriks") ? " Ambassadene er med." : "") +
                  " I resten av departementets budsjett er det satt av " +
                  nf((o[3] - o[1]) / 1000, 1) +
                  " milliarder til drift. Ikke alt går til etater." +
                  (o[6]?.length ? (o[6].length > 1 ? " De største postene er " : " Den største posten er ") + driftPosts(o[6]) + "." : "")
              : "Det er driften av de " +
                  depN() +
                  bY(" departementene i {Y}. ") +
                  (() => {
                    const [n, x] = Object.entries(DATA.depadm).sort((a, b) => b[1][1] - a[1][1])[0],
                      all = Object.values(DATA.depadm).reduce((m, y) => m + y[1], 0);
                    return (
                      n + " står for " + nf((x[1] / all) * 100) + " prosent" + (n.startsWith("Utenriks") ? ", med ambassadene. " : ". ")
                    );
                  })() +
                  "Under departementene er det satt av " +
                  nf(Object.values(DATA.depadm).reduce((n, x) => n + x[3] - x[1], 0) / 1000) +
                  " milliarder til drift i statsbudsjettet. Ikke alt går til etater." +
                  (() => {
                    // Issue #1310: the three largest posts in the sum, read from the build, so that the reader sees what else is in it.
                    const top = Object.values(DATA.depadm)
                      .flatMap((x) => x[6] || [])
                      .sort((a, b) => b[4] - a[4])
                      .slice(0, 3);
                    return top.length ? " De største postene er " + driftPosts(top) + "." : "";
                  })() +
                  " Velg et departement for å se tallene der.";
          },
          // Issue #1310: each ministry's own decision in Stortinget, never one address for all of them.
          src: () => {
            const n = S.dep === "" ? "" : depName(+S.dep),
              o = DATA.depadm[n];
            if (o) return o[5] ? out(o[5], "Vedtaket for " + n) : el("span", { class: "soft" }, "Vedtaket for " + n + " mangler i dataene.");
            const L = Object.entries(DATA.depadm).filter(([, x]) => x[5]),
              m = Object.keys(DATA.depadm).length - L.length;
            return el(
              "details",
              {},
              el(
                "summary",
                {},
                "Summen er lagt sammen fra " +
                  nf(new Set(L.map(([, x]) => x[5])).size) +
                  " vedtak i Stortinget" +
                  (m ? ". For " + (m === 1 ? "ett departement" : nf(m) + " departementer") + " mangler vedtaket i dataene." : ", ett for hvert departement."),
              ),
              el(
                "ul",
                {},
                L.map(([d, x]) => el("li", {}, out(x[5], d))),
              ),
            );
          },
          read: "Drift er mest lønn, lokaler og IT, men posten kan også ha annet. Noe av det er likt arbeid i alle virksomheter. Summen er et sted å lete, ikke en mulig innsparing.",
          ask: "Sammenlign to eller tre like etater, og se hvem som løser det samme med mindre arbeid.",
        },
      ],
    },
    {
      id: "lovendringer",
      name: "Lovendringer",
      title: "Hva endres i lovene, og når?",
      about:
        nf(DATA.coming.filter((c) => c[0] === NY).length) +
        " vedtatte endringer begynner å gjelde " +
        NYW() +
        ". Velg en periode for å se hva som er endret, og hva som kommer.",
      src:
        "Lovdatas åpne filer, Norsk Lovtidend. " +
        DATA.coming.filter((c) => c[0] == null).length +
        " vedtatte endringer uten dag er ikke med." +
        adoptedOnly(DATA.changes),
      rows: evRows,
      kinds: [...KIND.slice(0, 2), ["Nye EU-regler", "guide"], ["Forslag i Stortinget", "svc"]],
      from: Y10,
      to: TODAY,
      min: Y20,
      max: TODAY + 369,
      only: 1,
      kpis: (rows, s) => {
        const k = yi(year(s.t)),
          ok = (q) => DATA.stack.filter((l) => l[2][q] != null).length,
          sec = (q) => DATA.stack.reduce((n, l) => n + l[3][q], 0),
          A = DATA.stack[0][2].map((_, q) => q), // the laws at the end of each year, the first of them the year before the money begins
          y0 = B.years[0] - 1,
          py = perYear(rows);
        const q = Math.min(A.length - 1, k + 1);
        return [
          [nf(rows.filter((r) => inP(r, s)).length), "endringer siden " + say(s.from), py, "reg", Math.min(py.length - 1, k)],
          [nf(ok(q)), "lover gjaldt ved slutten av " + (y0 + q) + ", " + change(ok(0), ok(q)) + " siden " + y0 + ". Lover som bare endrer andre lover, midlertidige lover og lover som ikke gjelder ennå, er ikke med", A.map(ok), "law", q],
          ["minst " + nf(sec(q)), "paragrafer, i lover vi har teksten til", A.map(sec), "guide", q],
        ];
      },
      cols: [
        // The widths are those of the words in them, so that on a screen of 1440 the question on 1 January shows what is changed, by what and whose it is without rolling sideways (#1453)
        { h: "Hva skjer", wd: 148, v: (r) => r.what },
        { h: "Type", v: (r) => (r.wait ? (r.kind === 2 ? "EU-regel" : "Lovforslag") : KIND[r.kind][0]) },
        { ...depCol, ...DEPG, wd: 194 },
        { h: "Endringen kom fra", v: (r) => (r.origin == null ? "–" : FROM[r.origin]) },
        { h: "Dag", n: 1, v: (r) => r.changed, f: (r) => (r.changed == null ? "Venter" : say(r.changed)) },
        { h: "Endret av", off: 1, wd: 196, v: (r) => (r.act ? r.act.replace("law:", "lov ").replace("forskrift:", "forskrift ") : "–") },
        { h: "Paragrafer", wd: 170, v: (r) => secsShort(r) },
        { h: "Hvor mange", wd: 184, v: (r) => (r.secs ? howMany(r.secs) || "–" : "–") },
        { h: "Vedtatt i EU", n: 1, off: 1, v: (r) => r.adopted ?? null, f: (r) => (r.adopted == null ? "–" : say(r.adopted)) },
        SOURCE,
      ],
      sort: 4,
      geo: ["own", "local", "old", "rt"],
      views: [
        ["Kalender", "calendar", "Hver § er en endring, på måneden den begynte eller begynner å gjelde."],
        [
          "Stabel",
          "stack",
          "Hver strek er en lov. Jo bredere, jo mer tekst. Hvert felt er en paragraf. Lyse er endret, grønne er nye. Gult viser til EU-regler.",
        ],
        ["Departement", "groups", "Endringene i perioden, etter departement."],
        ["Fordeling", "bars", "Hvilke departementer endrer mest i perioden?"],
        ["Kart", "map", "Velg en kommune på kartet, så viser tabellen det som gjelder der."],
      ],
      group: (r) => depName(r.dep),
      facts: (r) => [
        ["Hva skjer", r.what],
        ...(r.nb && !EN ? [[r.nbm, r.nb]] : []),
        ["Dag", r.wait ? (r.adopted ? "Vedtatt i EU " + say(r.adopted) : "Ikke vedtatt") : say(r.changed) + (r.byAdoption ? ADOPTED_DAY : "")],
        ["Departement", depName(r.dep) + (r.guess && r.dep >= 0 ? " (gjettet av et program)" : "")],
        ["Kom fra", r.origin == null ? "Ikke lest" : FROM[r.origin]],
        ["Endret av", r.wait ? "Venter" : r.act ? r.act.replace("law:", "lov ").replace("forskrift:", "forskrift ") : "Ikke oppgitt"],
        ...(r.secs ? [["Tittel på endringen", r.actTitle || (r.act ? "Ikke i dataene våre: endringen er ikke i Lovdatas åpne filer vi leser" : "Ikke oppgitt")], ["Paragrafer", secsLong(r)], ...(howMany(r.secs) ? [["Hvor mange", howMany(r.secs)]] : [])] : []),
      ],
      lists: (r) =>
        r.wait
          ? [["Norske regler den kan berøre", r.base.map((j) => docRows[j])]]
          : [["Andre endringer i samme dokument", evRows.filter((x) => x.doc === r.doc && x !== r).reverse()]],
      actions: [
        {
          id: "nyttar",
          name: (L) => nf(L.length) + " endringer begynner å gjelde 1. januar",
          rows: (r) => r.changed === NY,
          span: [YA, NY + 59],
          fact: (L) =>
            nf(L.length) +
            " vedtatte endringer i " +
            nf(new Set(L.map((r) => r.doc)).size) +
            " lover og forskrifter gjelder fra " +
            NYW() +
            "." +
            (NY > TODAY ? " Det er om " + nf(NY - TODAY) + (NY - TODAY === 1 ? " dag." : " dager.") : ""),
          read: (topDay ? "Ingen annen dag framover har flere. " : "") + "De som ikke er forberedt, får dårlig tid.",
          ask: "Velg departement eller søk på fagfeltet ditt, og sjekk hva dere må endre før nyttår.",
        },
        {
          id: "eu",
          name: (L) => nf(L.length) + " EU-regler ble vedtatt for over et halvt år siden og er ikke nevnt i norske regler",
          rows: (r) => r.wait && r.kind === 2 && r.adopted < TODAY - 180,
          fact: (L) =>
            nf(L.length) +
            " av " +
            nf(DATA.eu.length) +
            " nye EU-regler ble vedtatt for mer enn et halvt år siden. Ingen norsk lov eller forskrift i dataene nevner dem.",
          read: "Noen gjelder ikke Norge, eller er på vei. For resten kan norske virksomheter møte krav som ikke står i norsk regelverk ennå.",
          ask: "Se listen for ditt fagfelt, og spør departementet om status.",
        },
        {
          id: "ofte",
          name: (L) => nf(new Set(L.map((r) => r.doc)).size) + " regelverk ble endret fem ganger eller mer",
          rows: (r) => !r.wait && r.changed >= YA && r.changed <= TODAY && (often[r.doc]?.size || 0) >= 5,
          span: [YA, TODAY],
          fact: (L) =>
            nf(new Set(L.map((r) => r.doc)).size) + " lover og forskrifter fikk endringer på minst fem ulike dager det siste året.",
          read: "Det er tungt å følge for dem som skal bruke reglene. Noen av dem, som priser og grenseverdier, må endres ofte.",
          ask: "Se om endringene kunne vært samlet på færre datoer.",
        },
      ],
    },
    {
      id: "tjenester",
      name: "Tjenester",
      title: "Hvilke tjenester gir det offentlige, og hvilke regler bygger de på?",
      about: "Tidslinjen viser når reglene bak en tjeneste ble endret. En tjeneste lyser når minst én av reglene er endret i perioden.",
      src: "Tjenestene er foreslått av KI fra lover, offentlige nettsider og Regel-IDE.",
      go: ["Hvilke tjenester kan bygges fra det vi har?", P + "build-basis"], // issue #1421
      rows: svRows,
      kinds: LEV.map((l) => [LN[l], LC[l]]),
      kindLabel: "Hvem gir tjenesten",
      area: (r) => r.area,
      from: Y10,
      to: TODAY,
      min: Y20,
      max: TODAY + 369,
      kpis: (rows, s) => [
        [nf(rows.length), "tjenester i utvalget", null, "svc"],
        [
          nf(inCount(rows, s)),
          "har fått endrede regler i perioden",
          perYear(rows).map((_, y) => rows.filter((r) => r.hits.some((h) => year(h) === B.years[0] + y)).length),
          "law",
          yi(year(s.t)),
        ],
        [nf(new Set(rows.map((r) => r.area)).size), "områder", null, "guide"],
      ],
      cols: [
        { h: "Område", v: (r) => r.area },
        { h: "Hvem gir den", v: (r) => LN[r.giver] },
        { h: "Hvem er den for", v: (r) => r.who || "–" },
        { h: "Regler", n: 1, v: (r) => r.size },
        { h: "Regler sist endret", n: 1, v: (r) => r.changed, f: (r) => (r.changed == null ? "–" : say(r.changed)) },
        { h: "Hva den gir", off: 1, v: (r) => r.result || "–" },
        { h: "Departement", v: (r) => depName(r.dep) },
        { h: "Regelendringer i perioden", n: 1, off: 1, v: (r) => inPeriod(r) },
        SOURCE,
        { h: "Endres 1. januar", off: 1, wd: 240, v: (r) => changedNY(r) || "–" },
      ],
      sort: 3,
      geo: [...COSTS(), "adm", "old", "people", "rt"],
      views: [
        ["Område", "groups", "Hver prikk er en tjeneste. Den lyser når reglene er endret i perioden."],
        ["Fordeling", "bars", "Hvor mange tjenester hvert område har. Den sterke delen har fått endrede regler."],
        ["Kalender", "calendar", "Når ble reglene bak tjenestene endret?"],
        ["Kart", "map", ""],
      ],
      group: (r) => r.area,
      facts: (r) => [
        ["Område", r.area],
        ["Gis av", LN[r.giver]],
        ["For", r.who || "Ikke oppgitt"],
        ["Gir", r.result || "Ikke oppgitt"],
      ],
      lists: (r) => [["Reglene den bygger på", r.base.map((j) => docRows[j])]],
      mark: [
        "KI har foreslått tjenestene",
        "KI har funnet tjenestene i lover, på offentlige nettsider og i Regel-IDE. Lovene og datoene er kildenes egne.",
        WHEN,
        MIXED,
      ],
      actions: [
        {
          id: "nyttar",
          name: (L) => nf(L.length) + " tjenester får endrede regler 1. januar",
          rows: (r) => r.hits.includes(NY),
          span: [YA, NY + 30],
          fact: (L) => nf(L.length) + " tjenester bygger på minst én lov eller forskrift som endres " + NYW() + ".",
          read: "Endringen kan gjelde en annen del av regelen enn den tjenesten bruker. Men her er sjansen størst for at nettsider, skjemaer og vedtaksmaler er utdaterte etter nyttår.",
          why: (r) => "Endres " + say(NY) + ": " + changedNY(r) + ".",
          ask: "Velg tjenestene dere har ansvar for, og sjekk tekst og skjemaer før endringen gjelder.",
        },
        {
          id: "uro",
          name: (L) => nf(L.length) + " tjenester har fått endrede regler mange ganger i år",
          rows: (r) => lastYear(r) >= 5,
          span: [YA, TODAY],
          fact: (L) => "Reglene bak " + nf(L.length) + " tjenester er endret på minst fem ulike dager de siste tolv månedene.",
          read: "Hyppige endringer gjør det vanskelig å holde veiledning og systemer oppdatert.",
          ask: "Se om endringene kan samles på faste datoer, eller om én ansvarlig bør følge dem.",
        },
        {
          id: "utenregel",
          name: (L) => nf(L.length) + " tjenester mangler regel i dataene",
          rows: (r) => !r.size,
          fact: (L) => "Vi har ikke knyttet " + nf(L.length) + " tjenester til en lov eller forskrift.",
          read: "Noen er frivillige tilbud uten egen hjemmel. For andre kan koblingen mangle hos oss.",
          ask: "Be en fagperson avgjøre om tjenesten er lovpålagt eller frivillig. Det avgjør om den kan endres.",
        },
        // Left out when the build has no amount for it.
        bn(support) > 0 && {
          id: "stotte",
          idea: 1,
          name: () => "Kontor, økonomi, personal og IT koster " + mrdWords(bn(support)),
          fact: () =>
            "Det er lønnen til " +
            nf(support.reduce((n, r) => n + (r.years["2025"] || [0, 0])[1], 0)) +
            " årsverk i stat, fylker og kommuner i 2025. All administrasjon koster " +
            mrdWords(admAll) +
            ". KI har valgt hvilke yrker som hører til.",
          src: ["SSB, tabell 11418", "https://www.ssb.no/statbank/table/11418"],
          read: "Bak nesten hver tjeneste ligger det samme arbeidet: søknad, vedtak, arkiv, regnskap. SSB sier ikke hvor mye som hører til hver tjeneste.",
          ask: "Velg tre tjenester som ligner, og kartlegg hvor mye tid som går til saksbehandling i dag.",
        },
      ].filter(Boolean),
    },
    {
      id: "administrasjon",
      name: "Administrasjon",
      title: "Hvor mye av lønnskostnaden er administrasjon?",
      about:
        "Prikkene er yrker i det offentlige, så store som lønnskostnaden deres. Kronene per yrke er vårt regnestykke av SSBs tall. Summen er området vi kan lete i, ikke en mulig innsparing.",
      src: "SSB tabell 11418 og 09174, 2023–2025. Kronene per yrke er vårt regnestykke: lønnskostnaden i staten og i kommunene er delt på yrkene etter årsverk og gjennomsnittslønn. SSB holder tilbake små yrker, så årsverkene er litt for få. SSB merker de siste årene i 09174 som foreløpige. KI har sortert yrkene i grupper.",
      rows: ocRows,
      kinds: GR.map((g) => [DATA.groups[g][0], GC[g]]),
      kindLabel: "Hva slags arbeid",
      noDep: 1,
      yearly: ys,
      from: yd("2023"),
      to: yd("2025"),
      min: yd("2023"),
      max: yd("2025"),
      kpis: (rows, s) => {
        const f = (t, test, k = 0) => rows.filter(test).reduce((n, r) => n + oc(r, t, k), 0),
          all = () => true,
          q = ys.indexOf(yOf(s.t));
        return [
          [
            nf(f(s.t, isAdm)) + " mrd. kr",
            "administrasjon i " + yOf(s.t) + (q ? ", " + change(f(yd("2023"), isAdm), f(s.t, isAdm)) + " siden 2023" : ""),
            ys.map((y) => f(yd(y), isAdm)),
            "svc",
            q,
          ],
          [
            nf((f(s.t, isAdm) / (f(s.t, all) || 1)) * 100) + " %",
            "av lønnskostnaden i utvalget",
            ys.map((y) => f(yd(y), isAdm) / (f(yd(y), all) || 1)),
            "in",
            q,
          ],
          [nf(f(s.t, isAdm, 1)), "årsverk i administrasjon", ys.map((y) => f(yd(y), isAdm, 1)), "form", q],
        ];
      },
      cols: [
        { h: "Gruppe", v: (r) => DATA.groups[r.group][0] },
        { h: "Årsverk", n: 1, v: (r) => oc(r, S.t, 1) },
        { h: "Milliarder kroner", n: 1, v: (r) => oc(r, S.t), f: (r) => nf(oc(r, S.t), 1) },
        {
          h: "Endring siden 2023",
          n: 1,
          u: "%",
          us: 100,
          v: (r) => (r.years["2023"] && r.years["2023"][0] ? oc(r, S.t) / r.years["2023"][0] - 1 : -9),
          f: (r) => (r.years["2023"] && r.years["2023"][0] ? change(r.years["2023"][0], oc(r, S.t)) : "–"),
        },
        { h: "I staten, milliarder", n: 1, off: 1, v: (r) => oc(r, S.t, 2), f: (r) => nf(oc(r, S.t, 2), 1) },
        {
          h: "I kommuner og fylker, milliarder",
          n: 1,
          off: 1,
          v: (r) => oc(r, S.t) - oc(r, S.t, 2),
          f: (r) => nf(oc(r, S.t) - oc(r, S.t, 2), 1),
        },
        {
          h: "Kroner per årsverk",
          n: 1,
          off: 1,
          v: (r) => (oc(r, S.t, 1) ? (oc(r, S.t) * 1e9) / oc(r, S.t, 1) : 0),
          f: (r) => (oc(r, S.t, 1) ? nf(Math.round((oc(r, S.t) * 1e6) / oc(r, S.t, 1)) * 1000) : "–"),
        },
        SOURCE,
      ],
      sort: 2,
      geo: ["adm", "rt", "people"],
      views: [
        ["Arbeidet", "bubbles", "Yrkene samlet etter hva slags arbeid det er. Størrelsen er lønnskostnaden."],
        ["Fordeling", "bars", "Lønnskostnad i milliarder kroner for hver gruppe."],
        ["Kart", "map", ""],
      ],
      group: (r) => DATA.groups[r.group][0],
      weight: oc,
      unit: " mrd. kr",
      facts: (r) => [
        ["Gruppe", DATA.groups[r.group][0]],
        ...ys.filter((y) => r.years[y]).map((y) => [y, nf(r.years[y][0], 1) + " mrd. kr, " + nf(r.years[y][1]) + " årsverk"]),
      ],
      lists: (r) => [["Andre yrker i gruppen", ocRows.filter((x) => x.group === r.group && x !== r).sort((a, b) => b.size - a.size)]],
      mark: [
        "KI har sortert yrkene",
        "KI har plassert hvert yrke i en gruppe. Årsverkene er SSBs egne tall. Kronene per yrke er vårt regnestykke av SSBs tall.",
        ...madeBy("data.json occupations", "29. desember 2026", "Claude Sonnet 5.6"),
      ],
      actions: [
        {
          id: "storst",
          name: () => "Ett yrke er " + nf((top1(ocRows.filter(isAdm)).size / admAll) * 100) + " % av administrasjonen",
          rows: (r) => r === top1(ocRows.filter(isAdm)),
          fact: (L) => "«" + L[0].name + "» kostet " + nf(L[0].size) + " av " + nf(admAll) + " milliarder kroner i administrasjon i 2025.",
          read: "Navnet rommer alt fra vedtak til utredning og tilsyn. Uten å vite hva de gjør, vet vi ikke hvor digitalisering hjelper.",
          ask: "Kartlegg hva arbeidstiden går til i noen få virksomheter før noen setter mål for hele gruppen.",
        },
        {
          id: "vekst",
          name: (L) => nf(L.length) + " administrative yrker vokser raskt",
          rows: (r) => isAdm(r) && grew(r) > 0.2,
          fact: (L) =>
            "Lønnskostnaden i " +
            nf(L.length) +
            " administrative yrker har økt mer enn 20 prosent siden 2023. All administrasjon økte " +
            nf(admGrew * 100) +
            " prosent, og lønnskostnaden i alt " +
            nf(allGrew * 100) +
            " prosent.",
          read: "Veksten kan være ønsket, som flere IT-folk, eller et tegn på nye krav til rapportering. Tallene er ikke justert for lønnsvekst.",
          ask: "Spør hvilke oppgaver veksten skal løse, og om de erstatter noe annet.",
        },
        {
          id: "kontor",
          name: (L) => "Kontor, økonomi, personal og IT koster " + mrdWords(bn(L)),
          rows: (r) => r.group === "stotte",
          fact: (L) =>
            nf(L.length) + " yrker med til sammen " + nf(L.reduce((n, r) => n + (r.years["2025"] || [0, 0])[1], 0)) + " årsverk i 2025. KI har valgt hvilke yrker som hører til.",
          read: "Dette er mye likt arbeid i alle virksomheter. Derfor er det et naturlig sted å lete etter felles løsninger. Summen er ikke en mulig innsparing.",
          ask: "Sammenlign to eller tre like virksomheter, og se hvem som løser det samme med mindre arbeid.",
        },
      ],
    },
  ];
}
