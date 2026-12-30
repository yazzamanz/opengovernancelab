/* ---- The journey: the choice as a graph one moves through, in the first person. One node at a time stands in front of the reader, and what it is tied to stands
   around it. The wheel is the resolution: from the whole choice, to a name, to the text. The keys are the way: left and right choose, up goes there, down goes back. A type
   that is switched off is jumped past: what lies behind it is shown, and the way there is named.
   This part is the graph and what a node says of itself. reise-rom.js draws the rooms and moves the reader. ---- */
/* [one, many, floor in the pyramid]. The floors are the hierarchy of the portal: the laws on top, the money at the bottom that carries it all. */
const RT = {
    law: ["Lov", "Lover", 0],
    par: ["Paragraf", "Paragrafer", 0],
    bill: ["Lovforslag", "Lovforslag", 0],
    reg: ["Forskrift", "Forskrifter", 1],
    guide: ["Veiledning", "Veiledninger", 2],
    err: ["Mulig feil", "Feil", 2],
    svc: ["Tjeneste", "Tjenester", 3],
    use: ["Velferdstjeneste", "Velferd", 3],
    form: ["Skjema", "Skjemaer", 3],
    sol: ["Løsning", "Løsninger", 3],
    fix: ["Forenklingsforslag", "Forslag", 2],
    pro: ["Prototype", "Prototyper", 3],
    evt: ["Livshendelse", "Hendelser", 4],
    per: ["Tenkt person", "Tenkte personer", 4],
    seg: ["Mennesker", "Mennesker", 4],
    kom: ["Kommune", "Kommuner", 4],
    org: ["Organ", "Organer", 4],
    dep: ["Departement", "Departementer", 4],
    mon: ["Budsjett", "Budsjett", 5],
  },
  RTK = Object.keys(RT),
  FLOOR = ["Lover", "Forskrifter", "Veiledning", "Tjenester", "Mennesker, kommuner og departementer", "Penger"],
  RLEV = ["Hele utvalget", "Navn og tall", "Kort fortalt", "Innhold", "Full tekst"],
  /* The signs, each in a box of 48. They are the ones the pictures use: the paragraph sign, the key to a service, the gold coin. */
  RSIGN = {
    law: '<text x="24" y="40" text-anchor="middle" font-size="46" font-weight="700" font-family="Arial,Helvetica,sans-serif">§</text>',
    guide:
      '<path d="M24 13C19 8 11 7 5 8v30c6-1 14 0 19 5 5-5 13-6 19-5V8c-6-1-14 0-19 5z"/><path class="k" d="M24 13v30M10 16c4 0 7 1 10 3M10 23c4 0 7 1 10 3M38 16c-4 0-7 1-10 3M38 23c-4 0-7 1-10 3"/>',
    svc: '<path fill-rule="evenodd" d="M16 5a12 12 0 1 0 5 23l4 4h5v5h5v6h9v-9L27 18A12 12 0 0 0 16 5zm-3 7a4 4 0 1 1 0 8 4 4 0 0 1 0-8z"/>',
    form: '<path d="M10 4h20l9 9v31H10z"/><path class="k" d="M16 18h16M16 25h16M16 32h10"/>',
    sol: '<path d="M24 4a14 14 0 0 0-8 25c2 2 3 4 3 6h10c0-2 1-4 3-6A14 14 0 0 0 24 4zM19 38h10v3H19zM21 43h6v2h-6z"/>',
    dep: '<path d="M24 4 4 15v4h40v-4zM8 22h6v15H8zM21 22h6v15h-6zM34 22h6v15h-6zM4 40h40v4H4z"/>',
    kom: '<path d="M24 5 4 22h6v21h11V31h6v12h11V22h6z"/>',
    mon: '<circle cx="24" cy="24" r="20"/><circle class="k" cx="24" cy="24" r="15.5"/><text class="t" x="24" y="30" text-anchor="middle" font-size="16" font-weight="700" font-family="Arial,Helvetica,sans-serif">kr</text>',
    err: '<path fill-rule="evenodd" d="M24 4 3 42h42zM21.500 17h5l-.8 13h-3.400zM24 33a2.800 2.800 0 1 1 0 5.600 2.800 2.800 0 0 1 0-5.600z"/>',
    bill: '<path d="M8 6h22l10 10v26H8z"/><path class="k" d="M15 20h16M15 27h18"/><path class="k" d="m15 35 4 4 8-8"/>',
  };
RSIGN.seg =
  '<circle cx="15" cy="14" r="7"/><circle cx="34" cy="17" r="6"/><path d="M3 42c0-12 5-18 12-18s12 6 12 18zM30 42c0-7-1-12-3-15 2-1 4-2 7-2 6 0 11 5 11 17z"/>';
RSIGN.use =
  '<path d="M24 22c-9-6-13-10-13-15a6 6 0 0 1 13-3 6 6 0 0 1 13 3c0 5-4 9-13 15zM3 28h8v16H3zM14 30c5-3 9-1 13 1h6c4 0 4 5 0 5h-8l1 2h9l7-6c3-2 6 1 4 4l-9 9H14z"/>';
RSIGN.evt = '<path d="M22 3h4v42h-4zM26 7h17l-6 7 6 7H26zM22 24H6l5 6-5 6h16z"/>';
RSIGN.per = '<circle cx="24" cy="14" r="10"/><path d="M6 45c0-13 8-19 18-19s18 6 18 19z"/>';
RSIGN.org = '<path d="M8 5h22v39H8zM32 17h9v27h-9z"/><path class="k" d="M14 13h4M21 13h4M14 21h4M21 21h4M14 29h4M21 29h4M16 44v-8h6v8"/>';
RSIGN.fix =
  '<path d="M27 2l3.4 8.6L39 14l-8.6 3.4L27 26l-3.4-8.6L15 14l8.6-3.4zM11 22l2 5 5 2-5 2-2 5-2-5-5-2 5-2zM36 27l2.4 6.6L45 36l-6.6 2.4L36 45l-2.4-6.6L27 36l6.6-2.4z"/>';
RSIGN.pro =
  '<path fill-rule="evenodd" d="M14 2h20a4 4 0 0 1 4 4v36a4 4 0 0 1-4 4H14a4 4 0 0 1-4-4V6a4 4 0 0 1 4-4zm0 6v28h20V8z"/><path d="M20 14l11 8-11 8z"/>';
RSIGN.reg = RSIGN.par = RSIGN.law;
const rsign = (t, s = 48) => {
    const e = el("span", { class: "rsg r-" + t, "aria-hidden": "true" });
    e.innerHTML = '<svg viewBox="0 0 48 48" width="' + s + '" height="' + s + '">' + RSIGN[t] + "</svg>";
    return e;
  },
  DT = ["law", "reg", "guide"],
  uniq = (L) => {
    const s = new Set();
    return L.filter((x) => !s.has(x.id) && s.add(x.id));
  };
/* ---- The graph. A node is a type and what it is in the data. "d12" a document, "p12.3" a paragraph of it, "s4" a service, "f2" a form, "m1" a ministry, "k1103" a
   kommune, "b1" the budget of a ministry, "o…" a post of the state's money, "e9" a possible error, "l3" a solution, "v0" a bill. ---- */
let RG = null;
const RDOC = new Map(); // the text of the laws that have been read, by document
/* Made once. Two who ask at the same time wait for the same one: the second must not go on before the people are read */
let GRAPH = null;
const graph = () =>
  (GRAPH ||= makeGraph().catch((e) => {
    GRAPH = null;
    throw e;
  }));
async function makeGraph() {
  WD ||= await getF("win.json");
  await getBud().catch(() => {});
  await readPeople().catch((e) => console.error(e));
  await readLife();
  const D = DATA.docs,
    put = (m, k, v) => (m.has(k) ? m.get(k).push(v) : m.set(k, [v])),
    G2 = {
      up: new Map(),
      down: new Map(),
      svc: new Map(),
      form: new Map(),
      err: new Map(),
      sol: new Map(),
      bill: new Map(),
      post: new Map(),
      slug: new Map(),
    };
  for (const [a, b] of DATA.links) {
    put(G2.up, a, b);
    put(G2.down, b, a);
  }
  DATA.services.forEach((s, k) => {
    G2.slug.set(s[4], k);
    for (const i of new Set([...s[3], ...WD.tj[k].law.map((x) => docOf(x[0]))])) if (i != null) put(G2.svc, i, k);
  });
  WD.forms.forEach((f, k) => {
    for (const i of new Set((f.law || []).map((x) => docOf(x[0])))) if (i != null) put(G2.form, i, k);
  });
  G2.err0 = surf("feil").rows;
  G2.err0.forEach((r, k) => r.doc && put(G2.err, r.doc.i, k));
  G2.sol0 = surf("losninger").rows;
  G2.sol0.forEach((r, k) => r.sol.ref !== "liv" && (r.base2 || []).forEach((i) => put(G2.sol, i, k))); // a prototype of an event is a node of its own
  G2.bill0 = surf("lovendringer").rows.filter((r) => r.bill);
  G2.bill0.forEach((r, k) => (r.base || []).forEach((i) => put(G2.bill, i, k)));
  G2.dep0 = surf("departement").rows;
  G2.kom0 = KS.rows.filter((r) => r.level === "k");
  G2.komAt = new Map(KOM.at ? [] : DATA.kom.rows.map((r, i) => [r.code ?? r[0], i]));
  G2.post0 = new Map(
    surf("tvillingen")
      .rows.filter((r) => r.side)
      .map((r) => [r.id, r]),
  );
  for (const id in BUDL?.g || {}) for (const [i, k] of BUDL.g[id][1] || []) put(G2.post, i, [id, k]);
  G2.svcKom = new Map();
  KOM.page.forEach((L, i) => {
    for (const j of new Set([...L, ...(KOM.form[i] || [])])) {
      const k = G2.slug.get(KOM.stid[j]);
      if (k != null) put(G2.svcKom, k, i);
    }
  });
  return (RG = G2);
}
const komRow = (i) => KS.rows.find((r) => r.id === "k" + komCode(i)),
  komCode = (i) => {
    const r = DATA.kom.rows[i];
    return Array.isArray(r) ? r[0] : r.code;
  };
/* The type of a node, and the row it is */
function nodeT(id) {
  const n = id.slice(1);
  switch (id[0]) {
    case "d":
      return DT[DATA.docs[+n][1]];
    case "o":
    case "b":
      return "mon";
    default:
      return {
        h: "evt",
        a: "fix",
        w: "pro",
        q: "per",
        n: "org",
        g: "seg",
        u: "use",
        p: "par",
        s: "svc",
        f: "form",
        m: "dep",
        k: "kom",
        e: "err",
        l: "sol",
        v: "bill",
      }[id[0]];
  }
}
const parOf = (id) => id.slice(1).split(".").map(Number),
  secN = (i, j) => RDOC.get(i)?.s[j];
function nodeN(id) {
  const n = id.slice(1);
  switch (id[0]) {
    case "d":
      return lawN2(docRow(+n).name);
    case "p": {
      const [i, j] = parOf(id),
        s = secN(i, j),
        n2 = parN(s?.[0] ?? "") + (s?.[1] ? " " + s[1] : "");
      if (langIn(s)) ASIS.add(n2);
      return n2;
    }
    case "h":
      return LIV[+n].w;
    case "a":
      return fixAt(+n)[0];
    case "w":
      return "Prøv: " + fixAt(+n)[0];
    case "q":
      return PERS[+n][0] + ", " + PERS[+n][1] + " år";
    case "n":
      return ORG.o[+n][0];
    case "g":
      return SEG[+n][0] + " (" + SEG[+n][1] + ")";
    case "u":
      return FOLK.s[+n].n;
    case "s":
      return DATA.services[+n][0];
    case "f":
      return surf("skjemaer").rows[+n].name;
    case "m":
      return RG.dep0[+n].name;
    case "b":
      return bY("Budsjettet for {Y}: ") + RG.dep0[+n].name;
    case "o":
      return RG.post0.get(n).name;
    case "k":
      return KS.rows.find((r) => r.id === id).name;
    case "e": {
      // The paragraph first, for the law is what all of them have in common
      const m = /^(.*?),\s*(§.*)$/.exec(RG.err0[+n].name);
      return m ? m[2] + ", " + m[1] : RG.err0[+n].name;
    }
    case "l":
      return RG.sol0[+n].name;
    default:
      return RG.bill0[+n].name;
  }
}
/* The row of a surface as a node, and none for a row the graph does not hold */
function nodeId(r) {
  if (!r) return null;
  if (r.liv != null) return "h" + r.liv;
  if (r.sol?.ref === "liv") {
    // The solutions know an event by its name in the build, and the journey by its place in a life
    const i = LIV.findIndex((e) => e.at === r.sol.v);
    return i < 0 ? null : "w" + i;
  }
  if (r.side && r.a) return "o" + r.id;
  if (r.bill) return "v" + RG.bill0.indexOf(r);
  if (r.level === "k") return r.id;
  if (r.m && r.dep >= 0) return "m" + RG.dep0.indexOf(r);
  const q = specOf(r);
  if (q.t === "law") return docOf(q.k) == null ? null : "d" + docOf(q.k);
  if (q.t === "svcid") return RG.slug.has(q.k) ? "s" + RG.slug.get(q.k) : null;
  if (q.t === "svc") return "s" + q.k;
  if (q.t === "form") return "f" + q.k;
  if (q.t === "formid") {
    const k = WD.forms.findIndex((f) => f.id === q.k);
    return k < 0 ? null : "f" + k;
  }
  if (q.t === "feil") return RG.err0[q.k] ? "e" + q.k : null;
  if (q.t === "sol") return "l" + q.k;
  if (r.doc?.i != null) return "d" + r.doc.i;
  if (r.i != null && DATA.docs[r.i]?.[1] === 2) return "d" + r.i;
  return r.base?.length ? "d" + r.base[0] : null;
}
async function readLaw(i) {
  if (!RDOC.has(i)) RDOC.set(i, await lawFile(WK(0, DATA.docs[i])).catch(() => null));
  return RDOC.get(i);
}
const times = (n, one, many) => nf(n) + " " + asShown(n === 1 ? one : many);
/* The paragraphs a paragraph names in its own words: "§ 10" in the same law, and "opplæringslova § 4-7" in one that has that short name. Read by a program: a name that
   more than one law answers to is left out, and so is a "§" that says it stands in another act. */
let RNAME = null;
const rname = () => {
  if (RNAME) return RNAME;
  RNAME = new Map();
  DATA.docs.forEach((d, i) => {
    if (d[1] > 1) return;
    const w = lawN2(d[0])
      .toLowerCase()
      .match(/^[\wæøåÆØÅ-]+(?:loven|lova|forskriften|forskrifta)$/)?.[0];
    if (w) RNAME.set(w, RNAME.has(w) ? null : i);
  });
  return RNAME;
};
function refsOf(i, j) {
  const L = RDOC.get(i),
    t = noOf(L?.s[j])[1] || "",
    R2 = [];
  let last = null,
    end = 0;
  for (const m of t.matchAll(/([\wæøåÆØÅ-]*)\s*§§?\s*(\d+[a-zA-Z]?(?:-\d+)?(?:\s[a-z](?=[.,;)])|\s[a-hj-z](?=\s))?)/g)) {
    const w = m[1]
        .toLowerCase()
        .replace(/lovas?$/, "lova")
        .replace(/lovens$/, "loven"),
      no = m[2].replace(/\s/g, ""),
      after = t.slice(m.index + m[0].length, m.index + m[0].length + 60);
    const between = t.slice(end, m.index + m[1].length), // the words since the last paragraph that was named
      said = t
        .slice(0, m.index + m[1].length)
        .split(/[.;]\s+(?=[A-ZÆØÅ])|§/)
        .at(-1);
    // Whose paragraph it is: a law named just before it, the same as the one before when the two are listed together, and else this law's own
    let k = i;
    if (/(lov|forskrift|vedtekt|direktiv|forordning|kode|traktat)/.test(w) && !/^(loven|lova|forskriften|forskrifta)$/.test(w))
      k = rname().get(w) ?? null;
    else if (end && between.length < 60 && !/[.;]\s+[A-ZÆØÅ]/.test(between) && /(^|\s)(og|eller|samt|til)\s*$|,\s*$/.test(between))
      k = last;
    else if (/\b(lov|forskrift|vedtak|konvensjon|avtale)\w*\s+(om|\d+|av|til)\b|lov(?:en|a) \d{4}\s*$/i.test(said)) k = null;
    else if (
      /^[^.;§]{0,40}\bi (?!denne|dette|loven her|lova her|forskriften her)(lov|forskrift|[a-zæøå-]+(loven|lova|forskriften))/.test(after)
    )
      k = null;
    if (k != null) R2.push([k, no]);
    last = k;
    end = m.index + m[0].length;
  }
  return R2;
}
const secAt = (i, no) => RDOC.get(i)?.s.findIndex((s) => String(s[0]).replace(/\s/g, "").toLowerCase() === no.toLowerCase()) ?? -1;
/* What a node is tied to: [{id, why, w}], heaviest first within each type. `ki`: the tie is one a model has made. */
async function ties(id, deep = true) {
  const G2 = await graph(),
    L = [],
    n = +id.slice(1),
    add = (id2, why, w = 0, ki = 0, at = null) => L.push({ id: id2, why, w, ki, at }),
    // `at` is where in the law one stands at the tie begins: the paragraphs, by their place in it
    doc = (i, why, w = 0, at = null) => {
      if (DATA.docs[i]?.[1] < 3) add("d" + i, why, w + (docRow(i).size || 0) / 1e4, 0, at);
    },
    par = async (i, no, why, w, ki) => {
      if (DATA.docs[i][1] > 1) return doc(i, why, w);
      const F = await readLaw(i),
        j = F ? secAt(i, no) : -1;
      j >= 0 ? add("p" + i + "." + j, why, w, ki) : doc(i, why, w);
    };
  if (id[0] === "d") {
    const F = deep && DATA.docs[n][1] < 2 ? await readLaw(n) : RDOC.get(n),
      d = DATA.docs[n];
    if (F) {
      const c = new Map();
      for (const [, , J] of F.r) for (const j of J) c.set(j, (c.get(j) || 0) + 1);
      F.s.forEach((s, j) =>
        add("p" + n + "." + j, c.get(j) ? times(c.get(j), "regel viser hit", "regler viser hit") : null, c.get(j) || 0),
      );
      for (const [k, , J] of F.r)
        if (docOf(k) != null)
          doc(
            docOf(k),
            J.length ? "viser til " + parN(F.s[J[0]][0]) + (J.length > 1 ? " og " + (J.length - 1) + " til" : "") : "viser hit",
            J.length,
            J,
          );
    }
    for (const i of G2.up.get(n) || []) doc(i, "bygger på denne", 100);
    for (const i of G2.down.get(n) || []) doc(i, d[1] === 0 ? "står under loven" : "viser hit");
    for (const k of G2.svc.get(n) || []) {
      const q = WD.tj[k].law.filter((x) => docOf(x[0]) === n);
      add(
        "s" + k,
        q.length ? "bygger på " + parN(q[0][1]) + (q.length > 1 ? " med flere" : "") : "bygger på den",
        q.length + (G2.svcKom.get(k)?.length || 0) / 1e3,
        1,
        F ? q.map((x) => F.s.findIndex((s) => s[0] === x[1])).filter((j) => j >= 0) : null,
      );
    }
    for (const k of G2.form.get(n) || []) add("f" + k, "oppgir denne som hjemmel", surf("skjemaer").rows[k].hours || 0);
    for (const k of G2.err.get(n) || []) add("e" + k, "mulig feil her", G2.err0[k].size, 1);
    for (const k of G2.sol.get(n) || []) add("l" + k, "gjelder denne", 0, 1);
    for (const k of G2.bill.get(n) || []) add("v" + k, "vil endre denne", 9);
    for (const [k, v] of G2.post.get(n) || []) if (G2.post0.has(k)) add("o" + k, mkr(v) + " er knyttet til loven", v, 1);
    if (d[2] >= 0) depTie(d[2], "har ansvaret");
    KOM.law.forEach((R2, i) => {
      const q = R2.find((x) => x[0] === n);
      if (q)
        add(
          "k" + komCode(i),
          times(q[1], "lokal forskrift bygger på den", "lokale forskrifter bygger på den"),
          q[1] + (isMine(i) ? 1e4 : 0),
        );
    });
  }
  function depTie(d, why) {
    const k = G2.dep0.findIndex((r) => r.dep === d);
    if (k >= 0) add("m" + k, why, 1);
  }
  if (id[0] === "p") {
    const [i, j] = parOf(id),
      F = await readLaw(i),
      s = F.s[j];
    doc(i, "her står paragrafen", 1e4);
    for (const [k, no] of refsOf(i, j))
      if (k !== i || secAt(i, no) !== j) await par(k, no, k === i ? "nevnt i teksten" : "nevnt i teksten, i " + lawN2(DATA.docs[k][0]), 50);
    if (j) add("p" + i + "." + (j - 1), "forrige paragraf", 2);
    if (j < F.s.length - 1) add("p" + i + "." + (j + 1), "neste paragraf", 3);
    for (const [k, , J] of F.r) if (J.includes(j) && docOf(k) != null) doc(docOf(k), "viser hit", 40 / J.length);
    for (const k of G2.svc.get(i) || [])
      if (WD.tj[k].law.some((x) => docOf(x[0]) === i && x[1] === s[0]))
        add("s" + k, "bygger på paragrafen", G2.svcKom.get(k)?.length || 1, 1);
    for (const k of G2.form.get(i) || [])
      if (WD.forms[k].law.some((x) => docOf(x[0]) === i && x[1] === s[0]))
        add("f" + k, "oppgir den som hjemmel", surf("skjemaer").rows[k].hours || 1);
    for (const k of G2.err.get(i) || []) if (G2.err0[k].name.endsWith(parN(s[0]))) add("e" + k, "mulig feil her", 5, 1);
    if (DATA.docs[i][2] >= 0) depTie(DATA.docs[i][2], "har ansvaret");
  }
  if (id[0] === "s") {
    const q = WD.tj[n],
      s = surf("tjenester").rows[n];
    if (deep) for (const x of q.law) if (docOf(x[0]) != null) await par(docOf(x[0]), x[1], "i " + (x[4] ? lawN2(x[4]) : "loven"), 60, 1);
    for (const i of new Set([...s.base, ...q.law.map((x) => docOf(x[0]))])) if (i != null) doc(i, "tjenesten bygger på den", 50);
    if (s.dep >= 0) depTie(s.dep, "har ansvaret for loven");
    for (const i of G2.svcKom.get(n) || []) {
      const r = komRow(i);
      if (r) add(r.id, "har den på nettsidene sine", r.people + (isMine(i) ? 1e9 : 0));
    }
    G2.sol0.forEach((r, k) => (r.sol.v === q.id || r.sol.n === q.id) && add("l" + k, "løser tjenesten", 1, 1));
    const f = new Map();
    for (const i of s.base) for (const k of G2.form.get(i) || []) f.set(k, (f.get(k) || 0) + 1);
    for (const [k, v] of f) add("f" + k, "bygger på samme lov", v);
  }
  if (id[0] === "f") {
    const f = WD.forms[n],
      seen = new Set();
    for (const x of f.law || []) {
      const i = docOf(x[0]);
      if (i == null) continue;
      if (deep && x[1]) await par(i, x[1], "hjemmel i " + lawN2(DATA.docs[i][0]), 60);
      if (!seen.has(i)) doc(i, "skjemaet bygger på den", 50);
      seen.add(i);
    }
    for (const i of seen) for (const k of (G2.svc.get(i) || []).slice(0, 12)) add("s" + k, "bygger på samme lov", 1, 1);
  }
  if (id[0] === "m") {
    const r = G2.dep0[n];
    add("b" + n, mkr(r.m.w / 1e6), 1e9);
    DATA.docs.forEach((d, i) => d[2] === r.dep && doc(i, "har ansvaret", 0));
    surf("tjenester").rows.forEach((s, k) => s.dep === r.dep && add("s" + k, "loven er deres", G2.svcKom.get(k)?.length || 0, 1));
    G2.err0.forEach((e, k) => e.dep === r.dep && add("e" + k, "i en regel de har", e.size, 1));
    G2.bill0.forEach((e, k) => e.dep === r.dep && add("v" + k, "til behandling", 1));
  }
  if (id[0] === "b") {
    add("m" + n, "bruker pengene", 1);
    G2.dep0.forEach((r, k) => k !== n && add("b" + k, mkr(r.m.w / 1e6), r.m.w));
  }
  if (id[0] === "o") {
    const k = id.slice(1);
    for (const [i, v] of BUDL?.g[k]?.[1] || []) doc(i, mkr(v) + " er knyttet til den", v);
    for (const [k2, r] of G2.post0)
      if (k2 !== k && r.side === G2.post0.get(k).side) add("o" + k2, "samme side av budsjettet", r.a.at(-1) || 0);
    if (k === "outkommuner") for (const r of G2.kom0) add(r.id, "får penger fra staten", r.people);
  }
  if (id[0] === "k") {
    const i = DATA.kom.rows.findIndex((_, z) => "k" + komCode(z) === id);
    for (const [k, L2] of G2.svcKom) if (L2.includes(i)) add("s" + k, "på nettsidene til kommunen", L2.length);
    for (const [d, c] of KOM.law[i] || []) doc(d, times(c, "lokal forskrift bygger på den", "lokale forskrifter bygger på den"), c);
    if (G2.post0.has("outkommuner")) add("ooutkommuner", "penger fra staten", 1);
    const me = KS.rows.find((r) => r.id === id);
    for (const r of G2.kom0) if (r !== me && r.fylke === me.fylke) add(r.id, "samme fylke", r.people);
  }
  if (id[0] === "e") {
    const r = G2.err0[n];
    if (r.doc) {
      const no = /§§?\s*([\d]+[a-z]?(?:-\d+)?(?:\s[a-z])?)\b/.exec(r.name)?.[1];
      if (no && deep) await par(r.doc.i, no.replace(/\s/g, ""), "her står det", 60);
      doc(r.doc.i, "regelen det gjelder", 50);
    }
    if (r.dep >= 0) depTie(r.dep, "har regelen");
  }
  if (id[0] === "l") {
    const r = G2.sol0[n];
    for (const i of r.base2 || []) doc(i, "løsningen gjelder den", 50);
    DATA.services.forEach((s, k) => (r.sol.v === s[4] || r.sol.n === s[0]) && add("s" + k, "tjenesten den løser", 9, 1));
    if (r.dep >= 0) depTie(r.dep, "har regelen");
  }
  if (id[0] === "v") {
    const r = G2.bill0[n];
    for (const i of r.base || []) doc(i, "forslaget vil endre den", 50);
    if (r.dep >= 0) depTie(r.dep, "har saken");
  }
  folkTies(id, add);
  livTies(id, add);
  fixTies(id, add);
  return uniq(L.sort((a, b) => b.w - a.w)).filter((x) => x.id !== id);
}
const isMine = (i) => (store.lock || S.place) && String(komCode(i)) === String(store.lock || S.place);
/* What can be reached when some types are switched off. A type that is off is walked through, at most three steps, and the first way to a node is the one it keeps. */
async function reach(id, on) {
  const first = await ties(id),
    out2 = first.filter((x) => on.has(nodeT(x.id))),
    have = new Set(out2.map((x) => nodeT(x.id))),
    seen = new Set([id, ...first.map((x) => x.id)]);
  if (on.size === RTK.length) return out2;
  let edge = first.filter((x) => !on.has(nodeT(x.id))).map((x) => ({ ...x, way: [x.id] }));
  for (let step = 0; step < 2 && [...on].some((t) => !have.has(t)) && edge.length; step++) {
    const next = [],
      found = new Set(),
      per = {};
    for (const x of edge) {
      const t = nodeT(x.id);
      if ((per[t] = (per[t] || 0) + 1) > 12) continue;
      for (const y of await ties(x.id, false)) {
        if (seen.has(y.id)) continue;
        seen.add(y.id);
        const z = { ...y, way: x.way };
        if (!on.has(nodeT(y.id))) next.push({ ...y, way: [...x.way, y.id] });
        else if (!have.has(nodeT(y.id))) {
          out2.push(z);
          found.add(nodeT(y.id));
        }
      }
    }
    for (const t of found) have.add(t);
    edge = next;
  }
  return out2;
}
/* ---- What a node says of itself, one step for each r_turn of the wheel ---- */
const some = (n) => (n ? nf(n) : null),
  fact = (F) =>
    el(
      "dl",
      { class: "rfx" },
      F.filter(([, v]) => v != null && v !== "").map(([a, v]) => el("div", {}, el("dd", {}, v), el("dt", {}, a))),
    ),
  bars2 = (L, f = (v) => mkr(v / 1e6)) => {
    const m = Math.max(...L.map((x) => Math.abs(x[1])), 1);
    return el(
      "ul",
      { class: "rbr" },
      L.map(([n, v, u]) =>
        el(
          "li",
          {},
          el("i", { style: "width:" + Math.max(1, (Math.abs(v) / m) * 100) + "%" }),
          el("span", {}, u ? out(u, n) : n),
          el("b", {}, f(v)),
        ),
      ),
    );
  },
  rgo = (id, ...k) => el("button", { type: "button", class: "lnk", onclick: () => ride(id) }, ...k),
  r_cols2 = (Y) => {
    const m = Math.max(...Y.map((y) => y[1]), 1);
    return el(
      "div",
      { class: "rcl", role: "img", "aria-label": Y.map(([y, v]) => y + ": " + nf(v)).join(", ") },
      Y.map(([y, v], i) =>
        el(
          "i",
          { style: "height:" + (v ? Math.max(4, (v / m) * 100) : 1) + "%", title: y + ": " + nf(v) },
          i === 0 || i === Y.length - 1 ? el("small", {}, y) : null,
        ),
      ),
    );
  },
  years10 = (hits) => {
    const y1 = yearOf(TODAY);
    return Array.from({ length: 10 }, (_, i) => [String(y1 - 9 + i), hits.filter((h) => h <= TODAY && yearOf(h) === y1 - 9 + i).length]);
  },
  /* The beginning of a text, whole paragraphs until there is enough to say what it is about */
  start3 = (t, s) => {
    const L = (t || "").split("\n");
    let n = 1;
    while (n < L.length && L.slice(0, n).join("").length < 160) n++;
    return prose(L.slice(0, n).join("\n"), s);
  },
  /* s: the section the text is from */
  prose = (t, s) => (t || "").split("\n").map((p) => el("p", { lang: langIn(s) }, p));
function lawText(i, F) {
  return F.s.map((s, j) =>
    el(
      "section",
      {},
      s[4] !== F.s[j - 1]?.[4] && F.c[s[4]] ? el("h3", { lang: langIn(F.c[s[4]]) }, F.c[s[4]][1]) : null,
      el("h4", { lang: langIn(s) }, rgo("p" + i + "." + j, parN(s[0]) + (s[1] ? " " + s[1] : ""))),
      prose(s[2], s),
    ),
  );
}
/* The contents of a law as tiles: one for each paragraph, larger the more there is written, and lit when a rule points at it */
function tiles(i, F) {
  const c = new Map();
  for (const [, , J] of F.r) for (const j of J) c.set(j, (c.get(j) || 0) + 1);
  const top = Math.max(1, ...c.values()),
    by = new Map();
  F.s.forEach((s, j) => (by.has(s[4]) ? by.get(s[4]).push(j) : by.set(s[4], [j])));
  return el(
    "div",
    { class: "rti" + (F.s.length > 90 ? " many" : "") },
    [...by].map(([k, J]) =>
      el(
        "div",
        { class: "rch" },
        by.size > 1 ? el("b", { lang: langIn(F.c[k]) }, F.c[k]?.[1] || "") : null,
        el(
          "div",
          {},
          J.map((j) =>
            el(
              "button",
              {
                type: "button",
                "data-go": "p" + i + "." + j,
                lang: langIn(F.s[j]),
                title: parN(F.s[j][0]) + " " + (F.s[j][1] || ""),
                style: "--h:" + Math.round(Math.sqrt((c.get(j) || 0) / top) * 100) + "%",
                onclick: () => ride("p" + i + "." + j),
              },
              parN(F.s[j][0]),
              F.s[j][1] ? el("span", {}, F.s[j][1]) : null,
            ),
          ),
        ),
      ),
    ),
  );
}
/* The first day a change applies from. Some are adopted before the day is set. */
const firstDay = (K) => {
  const d = K.map((k) => k[0])
    .filter(Boolean)
    .sort()[0];
  return d ? "Den første fra " + say(num(d)) + "." : "Dagen er ikke fastsatt.";
};
async function tell(id, lev) {
  const t = nodeT(id),
    n = +id.slice(1),
    G2 = await graph();
  if (id[0] === "g" || id[0] === "u") return tellFolk(id, lev);
  if (id[0] === "h" || id[0] === "q") return tellLiv(id, lev);
  if (id[0] === "a" || id[0] === "w") return tellFix(id, lev);
  if (id[0] === "n") return tellOrg(id, lev);
  if (id[0] === "d") {
    const r = docRow(n),
      d = DATA.docs[n],
      F = d[1] < 2 ? await readLaw(n) : null,
      dn = (G2.down.get(n) || []).length,
      f = fact([
        ["paragrafer", F ? nf(F.s.length) : null],
        ["dokumenter under", d[1] === 0 && dn ? nf(dn) : null],
        ["regler viser hit", F?.r.length ? nf(F.r.length) : null],
        ["tjenester", G2.svc.get(n) ? nf(G2.svc.get(n).length) : null],
        ["skjemaer", G2.form.get(n) ? nf(G2.form.get(n).length) : null],
      ]),
      aim = F?.s.find((s) => /formål/i.test(noOf(s)[0] || "")) || F?.s[0];
    if (lev === 1) return [f];
    if (lev === 2)
      return [
        f,
        lawChain(n, dn, F),
        usesOf(n).length ? kib(HOWF) : G2.post.has(n) ? kib("KI har koblet loven til posten på budsjettet.") : null,
        aim
          ? el("blockquote", {}, start3(aim[2], aim), el("small", { lang: langIn(aim) }, parN(aim[0]) + (aim[1] ? " " + aim[1] : "")))
          : null,
        el("p", { class: "rl" }, depName(d[2]), r.changed != null ? ". Sist endret " + say(r.changed) + "." : "."),
        r.hits.length ? el("div", {}, el("small", {}, "Endringer per år"), r_cols2(years10(r.hits))) : null,
        F?.k.length
          ? el(
              "p",
              { class: "rl" },
              el("b", {}, times(F.k.length, "endring er vedtatt", "endringer er vedtatt")),
              " og gjelder senere. ",
              firstDay(F.k),
            )
          : null,
      ];
    if (!F)
      return [
        f,
        el("p", {}, d[1] === 2 ? "Teksten står hos den som har skrevet den." : "Teksten er ikke i dataene."),
        el(
          "p",
          {},
          r.links.filter(Boolean).map((u) => [out(u, "Les den der"), " "]),
        ),
      ];
    if (lev === 3) return [tiles(n, F)];
    return lawText(n, F);
  }
  if (t === "par") {
    const [i, j] = parOf(id),
      F = await readLaw(i),
      s = F.s[j],
      to = F.r.filter((x) => x[2].includes(j)).length,
      T2 = await ties(id),
      f = fact([
        ["regler viser hit", some(to)],
        ["paragrafer den nevner", some(T2.filter((x) => /^nevnt/.test(x.why || "")).length)],
        ["tjenester", some(T2.filter((x) => x.id[0] === "s").length)],
        [
          "endret",
          (F.h || []).filter((h) => h[3]?.includes?.(j)).length
            ? times(F.h.filter((h) => h[3]?.includes?.(j)).length, "gang", "ganger")
            : null,
        ],
      ]),
      L2 = el(
        "p",
        { class: "rl" },
        rgo("d" + i, lawN2(DATA.docs[i][0])),
        s[4] != null && F.c[s[4]] ? el("span", { lang: langIn(F.c[s[4]]) }, ", " + F.c[s[4]][1]) : "",
      );
    if (lev === 1) return [L2, f];
    if (lev === 2) return [L2, f, el("blockquote", {}, start3(s[2], s))];
    if (lev === 3) return [L2, el("div", { class: "rtx" }, prose(s[2], s))];
    return [
      L2,
      el("div", { class: "rtx" }, prose(s[2], s)),
      s.no ? el("div", { lang: "nb" }, el("h4", { lang: "en" }, "The Norwegian text, the one that applies"), prose(s.no[1])) : null,
      s[6]?.length
        ? el(
            "div",
            {},
            el("h4", {}, "Noter"),
            el(
              "ul",
              {},
              s[6].map((x) => el("li", { lang: langOf(x) }, x)),
            ),
          )
        : null,
      el("p", {}, out(ldUrl2(i, s), "Paragrafen hos Lovdata")),
    ];
  }
  if (t === "svc") {
    const s = surf("tjenester").rows[n],
      q = WD.tj[n],
      i = s.base.find((x) => KOM.use[x]),
      u = i != null ? KOM.use[i] : null,
      c = KOM.cost[q.id],
      kom = G2.svcKom.get(n) || [],
      f = fact([
        ["gir den", s.giver ? s.giver[0].toUpperCase() + s.giver.slice(1) : null],
        ["lover og forskrifter", s.base.length ? nf(s.base.length) : null],
        ["kommuner har den på nett", kom.length ? nf(kom.length) : null],
        [u ? u[3] + " (" + u[0].toLowerCase() + ")" : "", u ? nf(u[1]) : null],
      ]),
      ki = kib("KI har koblet tjenesten til lovene og skrevet den korte teksten.", WHEN, MIXED);
    if (lev === 1) return [s.result ? el("p", { class: "big" }, s.result) : null, f, ki];
    if (lev === 2)
      return [
        s.result ? el("p", { class: "big" }, s.result) : null,
        s.who ? el("p", { class: "rl" }, el("b", {}, "For: "), s.who) : null,
        f,
        svcChain(n, q, c),
        c ? el("p", { class: "rl" }, "Kommunene bruker " + nf(c[1], 2) + " mrd. kr i året på: " + c[0] + ".") : null,
        ki,
      ];
    const laws = el(
        "div",
        {},
        q.txt.map(([w, P2]) =>
          el(
            "blockquote",
            {},
            el("p", { lang: langOf(w) }, w),
            P2?.[0] ? el("small", {}, rgo("d" + docOf(P2[0][0]), lawN2(P2[0][4] || "") + " " + parN(P2[0][1]))) : null,
          ),
        ),
        q.law.length ? el("h4", {}, "Bygger på") : null,
        el(
          "ul",
          {},
          q.law.map((x) =>
            el(
              "li",
              {},
              docOf(x[0]) != null ? rgo("d" + docOf(x[0]), lawN2(x[4] || DATA.docs[docOf(x[0])][0]) + " " + parN(x[1])) : x[4],
              x[2] ? " " + x[2] : "",
            ),
          ),
        ),
      ),
      kl = q.app?.[0]?.filter(Boolean) || [];
    if (lev === 3) return [s.result ? el("p", { class: "big" }, s.result) : null, laws, ki];
    return [
      laws,
      kl.length ? el("h4", {}, "Klage") : null,
      el(
        "ul",
        {},
        kl.map((x) => el("li", {}, x[0])),
      ),
      q.pg?.length ? el("h4", {}, "Hos kommunene") : null,
      el(
        "ul",
        {},
        (q.pg || []).map(([a, b, h]) => el("li", {}, out(h, a + ": " + b))),
      ),
      ki,
    ];
  }
  if (t === "dep") {
    const r = G2.dep0[n],
      m = r.m,
      fy = Object.entries(m.f || {}),
      f = fact([
        [bY("budsjett {Y}"), mkr(m.w / 1e6)],
        ["årsverk" + (fy.length ? " (" + fy.at(-1)[0] + ")" : ""), r.fte ? nf(r.fte) : null],
        ["lover", nf(r.laws)],
        ["forskrifter", nf(r.regs)],
        ["tjenester", nf(r.svcs)],
      ]);
    if (lev === 1) return [f];
    if (lev === 2)
      return [
        f,
        m.h ? el("div", { class: "aib" }, kib("KI har skrevet setningen ut fra kildene."), el("p", { class: "big" }, m.h)) : null,
        fy.length > 1 ? el("div", {}, el("small", {}, "Årsverk"), r_cols2(fy)) : null,
      ];
    return [
      el("h4", {}, bY("Budsjettet for {Y}, kapittel for kapittel")),
      bars2((lev === 3 ? m.c.slice(0, 10) : m.c).map((c) => [c[1], c[3], lev === 3 ? null : c[4]])),
    ];
  }
  if (id[0] === "b") {
    const m = G2.dep0[n].m,
      f = fact([
        [bY("{Y}"), mkr(m.w / 1e6)],
        [bY("{Y-1}"), mkr(m.b / 1e6)],
        ["endring", m.b ? sg((m.w / m.b - 1) * 100, 1) + " %" : null],
      ]);
    if (lev === 1) return [f];
    return [f, bars2(m.c.slice(0, lev === 2 ? 5 : lev === 3 ? 12 : 99).map((c) => [c[1], c[3], lev === 4 ? c[4] : null]))];
  }
  if (id[0] === "o") {
    const r = G2.post0.get(id.slice(1)),
      Y = DATA.money.years,
      v = r.a.filter((x) => x != null),
      f = fact([
        [String(Y[v.length - 1] ?? Y.at(-1)), nf(v.at(-1), 1) + " mrd. kr"],
        [String(Y[0]), nf(v[0], 1) + " mrd. kr"],
      ]);
    if (lev === 1) return [f];
    if (lev === 2) return [r.what ? el("p", { class: "rl" }, r.what) : null, f, r_cols2(v.map((x, i) => [String(Y[i]), x]))];
    return [
      f,
      bars2(
        (BUDL?.g[r.id]?.[0] || []).slice(0, lev === 3 ? 12 : 99).map((c) => [c[1], c[3], lev === 4 && c[4] >= 0 ? BUDL.u[c[4]] : null]),
        (x) => mkr(x),
      ),
    ];
  }
  if (t === "kom") {
    const r = KS.rows.find((x) => x.id === id),
      i = DATA.kom.rows.findIndex((_, z) => "k" + komCode(z) === id),
      sv = [...G2.svcKom].filter(([, L]) => L.includes(i)).map(([k]) => k),
      f = fact([
        ["innbyggere", nf(r.people)],
        ["fylke", r.fylke],
        ["tjenester på nettsidene", sv.length ? nf(sv.length) : null],
        ["lover de bygger på", KOM.law[i]?.length ? nf(KOM.law[i].length) : null],
      ]),
      figs = (L) =>
        fact(
          L.filter((k) => KOM.v[k]?.[i] != null)
            .slice(0, 99)
            .map((k) => [KOM.fig[k][1], nf(KOM.v[k][i], 1)]),
        );
    const c = id.slice(1),
      ppl = hasFolk() && FOLK.k[c],
      y = ppl ? yNow() : 0;
    if (lev === 1) return [f, ppl ? fourYears((q) => folkN(q, c), "Innbyggere i hvert av årene", c) : null];
    if (lev === 2)
      return [
        f,
        ppl ? fourYears((q) => folkN(q, c), "Innbyggere i hvert av årene", c) : null,
        ppl ? el("small", {}, "Hvem de er" + (RV.yr ? " i " + y + ". Den hvite streken er i dag" : "")) : null,
        ppl ? segBars(c) : null,
        ppl
          ? fact([
              ["tjenestene de bruker, koster" + (RV.yr ? " i " + y : ""), money(costN(-1, y, c))],
              ["i dag", RV.yr ? money(costN(-1, RP.y, c)) : null],
              ["for hver mellom 20 og 66 år", krn(costN(-1, y, c) / (segN(3, y, c) + segN(4, y, c)))],
            ])
          : null,
        ppl ? kib(HOWF) : null,
      ];
    if (lev === 3) return [ppl ? longLine((q) => folkN(q, c), c) : null, figs(KOM.fig.map((_, k) => k))];
    return [
      el("h4", {}, "Tjenester vi har funnet på nettsidene"),
      sv.length
        ? el(
            "ul",
            {},
            sv.map((k) => el("li", {}, rgo("s" + k, DATA.services[k][0]))),
          )
        : el("p", {}, "Vi har ikke lest nettsidene til kommunen ennå."),
    ];
  }
  if (t === "form") {
    const r = surf("skjemaer").rows[n],
      f = fact([
        ["minutter å fylle ut", r.min ? nf(r.min) : null],
        ["innsendinger i året", r.subs ? nf(r.subs) : null],
        ["timer i året", r.hours ? nf(r.hours) : null],
      ]);
    return [
      el("p", { class: "rl" }, r.owner),
      f,
      lev > 1 && r.why ? el("p", {}, lev === 2 ? r.why.slice(0, 260) + (r.why.length > 260 ? " …" : "") : r.why) : null,
      lev > 2 ? el("p", {}, r.med) : null,
      lev > 2
        ? el(
            "p",
            {},
            r.links.filter(Boolean).map((u) => [out(u, "Skjemaet i Oppgaveregisteret"), " "]),
          )
        : null,
    ];
  }
  if (t === "err") {
    const r = G2.err0[n],
      ki = kib(...surf("feil").mark.slice(1));
    return [
      ki,
      r.wrong ? el("p", { class: "big" }, r.wrong) : null,
      lev > 1 && r.q ? el("blockquote", { lang: langOf(r.q) }, r.q) : null,
      lev > 1 && r.why ? el("p", {}, el("b", {}, "Hvorfor det betyr noe: "), r.why) : null,
      lev > 2 && r.fix ? el("p", {}, el("b", {}, "Forslag: "), r.fix) : null,
    ];
  }
  if (t === "sol") {
    const r = G2.sol0[n];
    return [
      r.ai ? kib("KI har laget løsningen som et eksempel.") : null,
      fact([["laget av", r.by || r.sol.own]]),
      lev > 1 && r.note ? el("p", {}, r.note) : null,
      lev > 1
        ? el(
            "p",
            {},
            r.links.filter(Boolean).map((u) => [out(u, "Se løsningen"), " "]),
          )
        : null,
    ];
  }
  const r = G2.bill0[n].bill;
  return [
    el("p", { class: "rl" }, r.ref),
    fact([["nå", r.st]]),
    lev > 1 ? el("p", {}, out(r.links.filter(Boolean)[0], "Saken hos Stortinget")) : null,
  ];
}
const ldUrl2 = (i, s) =>
  "https://lovdata.no/" +
  (DATA.docs[i][1] ? "forskrift/" : "lov/") +
  DATA.docs[i][4].replace(/-0$/, "") +
  "/§" +
  String(s[0]).replace(/\s/g, "");
