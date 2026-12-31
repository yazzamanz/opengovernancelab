const ECON = "Økonomi og gjeld",
  // the figures that say how the kommune's economy stands, before all the others
  ECON1 = ["sparepenger", "driftsresultat", "gjeld"];
/* From the first year to the last. A share changes by percentage points; the rest by per cent, which has no meaning from nought or below. */
const sinceOf = (w, share) => {
  const a = w[0],
    b = w.at(-1);
  if (a == null || b == null) return null;
  return share ? b - a : a > 0 ? (b / a - 1) * 100 : null;
};
// Local regulations use the Norwegian suffix even on the English page.
function localRegulationTitle(title, name) {
  const place = ", " + firstKommuneName(name),
    at = title.lastIndexOf(place);
  return at >= 0 && title.startsWith(" kommune", at + place.length) ? title.slice(0, at) : title;
}
async function buildMin(c) {
  const M = await getKm(c);
  if (!KLINK)
    try {
      KLINK = await getF("kom-lenker.json");
    } catch {
      KLINK = {};
    }
  const own0 = await readLok(c),
    L = own0 || [];
  if (!own0) toast("Kommunens egne forskrifter kom ikke fram. De mangler i tabellen.");
  const i0 = komAt(c),
    nm = komName(c),
    T2 = KMD.t.map((_, k) => topic(k, c)),
    V = surf("tjenester"),
    TW = surf("tvillingen"),
    R = [],
    byA = new Map(),
    byD = new Map(),
    add2 = (m, k, v) => {
      const a = m.get(k) || m.set(k, []).get(k);
      if (!a.includes(v)) a.push(v);
    };
  KMD.t.forEach((T, k) => {
    T.area.forEach((a) => add2(byA, a, T.n));
    T2[k].rules.forEach((d) => add2(byD, d, T.n));
  });
  const row = (id, kind, name, o) =>
      R.push({
        id,
        kind,
        name,
        color: MKC[kind],
        hits: [],
        changed: null,
        size: 1,
        people: 62000,
        dep: -1,
        still: 1,
        links: [null, null],
        temas: ["Annet"],
        ...o,
      }),
    nxt = (L2) => {
      const d = L2.flatMap((x) => comeBy().get(x) || []);
      return d.length ? Math.min(...d) : null;
    };
  KMD.t.forEach((T, k) =>
    T.f.forEach((id) => {
      const f = fdef(id),
        q = M.f[id],
        v = f5(M, id),
        s = KMD.f[id].s[M.z],
        w = q?.[2] || [],
        a = q?.[0] >= 3 ? KMD.f[id].h : q?.[0] >= 0 && q[0] <= 1 ? KMD.f[id].l : null;
      row("a-t-" + id, 0, id === "enslige-eldre" ? "Eldre som bor alene, 75 år og over" : f[1], {
        temas: id.startsWith("brukt-") && T.n !== ECON ? [T.n, ECON] : [T.n], // what a service costs is about the economy too
        k,
        fid: id,
        val: v,
        yr: f[7] ?? null, // the year the figure is for, as the build has it from SSB (issue #1322)
        mid: s ? s[2] : null,
        land: KMD.f[id].c,
        dev: v != null && s && s[2] ? ((v - s[2]) / Math.abs(s[2])) * 100 : null,
        far: v != null && s && !q[3] ? Math.abs(v - s[2]) / (s[3] - s[1] || Math.abs(s[2]) || 1) : null,
        pl: q?.[0] ?? -1,
        since: sinceOf(w, f[5] === "%"),
        ask: a ? a[0][0] : null,
        here: fval(id, v),
        links: [null, KMD.f[id].u.replace("{code}", c)],
        spec: { t: "tall", id, c, k },
      });
    }),
  );
  /* The state's grant and its change: on the desk, and here as rows that can be found (issue #1320) */
  if (M.g?.[0] != null) {
    const gy = DATA.money.years.at(-1),
      gl2 = [null, M.g[3] || null];
    row("a-g-ramme", 0, "Rammetilskudd: penger fra staten i " + gy, {
      temas: [ECON],
      here: grantKr(M.g),
      links: gl2,
      spec: { t: "ramme", c },
    });
    row("a-g-endring", 0, "Rammetilskudd " + gy + ": endret fra regjeringens forslag i oktober", {
      temas: [ECON],
      here: grantChange(M.g),
      links: gl2,
      spec: { t: "ramme", c },
    });
  }
  const at = new Map(KOM.stid.map((s, j) => [s, j])),
    pg = new Set(KOM.page[i0]),
    fm = new Set(KOM.form[i0]),
    none = !svcOf(i0);
  V.rows.forEach((r, j) => {
    if (r.kind !== 0 && r.kind !== 2) return;
    const n = at.get(DATA.services[j][4]),
      u = n != null ? KLINK[c]?.[n] : null;
    row("a-s-" + DATA.services[j][4], 1, r.name, {
      ai: 1, // the tie between the page and the service, and the rules behind it
      temas: byA.get(r.area) || [r.area],
      svc: r,
      here: n != null && pg.has(n) ? "Har nettside" : n != null && fm.has(n) ? "Har skjema" : none ? "Ikke lest" : "Ikke funnet",
      next: nxt(r.base),
      nextWhat() {
        return nextOf(r.base, this.next);
      },
      chg: r.changed,
      links: [null, u || r.links[1]],
      spec: { t: "svc", k: j },
      dep: r.dep,
    });
  });
  L.forEach((l, j) => {
    const ds = l[3].map((b) => docOf(b[0])).filter((d) => d != null),
      tm = [...new Set(ds.flatMap((d) => byD.get(d) || []))];
    row("a-l-" + l[2], 2, localRegulationTitle(l[0], nm), {
      temas: tm.length ? tm : ["Annet"],
      day: num(l[1]),
      on: [...new Set(l[3].map((b) => b[2]))].join(", ") || "–",
      here: dn(l[1]),
      next: nxt(ds),
      nextWhat() {
        return nextOf(ds, this.next);
      },
      links: [null, "https://lovdata.no/dokument/" + l[2]],
      spec: { t: "lok", l, c },
    });
  });
  const own = new Map(KOM.law[i0]);
  DATA.docs.forEach((d, j) => {
    if (d[1] > 1 || (!relv(j) && !own.has(j))) return;
    const r = TW.rows[j],
      n = own.get(j) || 0;
    row("a-r-" + d[4] + d[1], 3, r.name, {
      temas: byD.get(j) || ["Annet"],
      doc2: r,
      di: j,
      own: n || null,
      here: n ? nf(n) + (n === 1 ? " egen forskrift" : " egne forskrifter") : "Gjelder alle",
      next: nxt([j]),
      nextWhat() {
        return nextOf([j], this.next, 1);
      },
      chg: r.changed,
      links: r.links,
      dep: r.dep,
      spec: specOf(r),
    });
  });
  M.o.forEach((o) => {
    const d = KMD.o[o[0]];
    row("a-u-" + o[0], 4, d[0], {
      temas: [KMD.t[d[2]].n],
      o,
      here: oval(o, d),
      val: typeof o[1] === "number" ? o[1] : null,
      land: typeof o[3] === "number" ? o[3] : null,
      per: o[2] || "–",
      by: d[5] || "–",
      links: [null, o[4] || d[4]],
      spec: { t: "uts", id: o[0], c, o },
    });
  });
  for (const b of surf("lovendringer").rows)
    if (b.bill?.kom) {
      const t = billN(b.name),
        tm = [
          ...new Set([
            ...b.base.flatMap((d) => byD.get(d) || []),
            ...KMD.t.filter((T) => t.toLowerCase().includes(T.n.toLowerCase())).map((T) => T.n),
          ]),
        ];
      row("a-f-" + b.id, 4, t, {
        temas: tm.length ? tm : ["Annet"],
        bill: b.bill,
        here: "Lovforslag, " + (BSTEP[b.bill.st] || b.bill.st).toLowerCase(),
        per: b.due != null ? (EV[b.bill.next[0]] || "Neste steg") + " " + say(b.due) : "Ingen dato satt",
        by: "Stortinget",
        links: b.links,
        spec: b.spec,
      });
    }
  const ff = c.slice(0, 2),
    gl = async (f) => {
      try {
        return await getF(f);
      } catch {
        return [];
      }
    },
    [SK, BH] = await Promise.all([gl("lag-skole.json"), gl("lag-bhg.json"), kretsOf(ff)]);
  for (const [k, Q, tm, w] of [
    ["skole", SK, "Skole og SFO", "elever"],
    ["bhg", BH, "Barnehage", "barn"],
  ])
    Q.forEach((q, j) => {
      if (q[3] !== c) return;
      row("a-p-" + k + q[1] + "-" + q[2] + (q[0] === q[6] ? j : ""), 5, q[0], {
        temas: [tm],
        pt: [k, q[1], q[2]],
        amt: q[4],
        own2: q[7] || "–",
        typ: k === "skole" ? (q[8] ? "Videregående skole" : "Grunnskole") : q[6],
        here: q[4] != null ? nf(q[4]) + " " + w : "–",
        links: [null, "https://www.geonorge.no/"],
        spec: { t: "sted", k, q },
      });
    });
  for (const b of DATA.kom.bydel)
    if (b[0].startsWith(c)) {
      const v = (k) => {
        const o = DATA.kom.m[k]?.[b[0]];
        return o ? o[Object.keys(o).sort().pop()] : null;
      };
      row("a-b-" + b[0], 6, b[1], {
        temas: ["Befolkning og levekår"],
        byd: b[0],
        typ: "Bydel",
        amt: b[3],
        sh: [v("b-small"), v("b-school"), v("b-old")],
        here: nf(b[3]) + " innbyggere",
        links: [null, "https://www.ssb.no/statbank/table/10826"],
        spec: { t: "byd", code: b[0] },
      });
    }
  if (Array.isArray(KRF[ff]))
    for (const o of KRF[ff])
      if (o.c === c) {
        const q = o.q,
          z = q[2],
          s = (i) => (z && z[0] >= 30 ? (z[i] / z[0]) * 100 : null);
        row("a-k-" + q[1], 6, q[0], {
          temas: ["Befolkning og levekår"],
          krets: q[1],
          typ: "Grunnkrets",
          amt: z ? z[0] : null,
          sh: [s(1), s(2), s(4)],
          here: z ? nf(z[0]) + " innbyggere" : "–",
          links: [null, SSBG[1]],
          spec: { t: "kret", o },
        });
      }
  for (const x of R) if ((x.kind === 3 || x.kind === 1) && x.next != null && x.next <= TODAY + 369) x.hits = [x.next];
  const G = "Kommunen",
    n2 = (h, v, f, o = {}) => ({
      h,
      g: G,
      n: 1,
      t: "num",
      sv: 1,
      v,
      f: (r) => {
        const x = v(r);
        return x == null ? "–" : f ? f(x, r) : nf(x);
      },
      ...o,
    }),
    dy = (h, v, o = {}) => ({ h, g: G, t: "day", sv: 1, wd: 140, v, f: (r) => (v(r) == null ? "–" : say(v(r))), ...o }),
    fv = (x, r) => (r.fid ? fval(r.fid, x) : nf(x, 1)),
    pc = (x) => sg(x) + " %",
    off = { off: 1 };
  const cols = [
      { h: "Slags", g: G, role: "kind", v: (r) => MK[r.kind] },
      {
        h: "Tema",
        g: G,
        ki: 1,
        multi: 1,
        wd: 190,
        tip: "KI og et program har koblet tallene, tjenestene og reglene til temaer. Ikke kontrollert.",
        vs: (r) => r.temas,
        v: (r) => r.temas.join(", "),
      },
      {
        h: "Hos kommunen",
        g: G,
        t: "text",
        sv: 1,
        wd: 170,
        tip: "Tallet kommunen har, eller hva vi har funnet hos den.",
        v: (r) => r.here,
      },
      {
        h: "År",
        g: G,
        t: "text",
        sv: 1,
        wd: 100,
        tip: "Året tallet gjelder for.",
        v: (r) => (r.yr == null ? null : String(r.yr)),
      },
      n2("Verdi", (r) => r.val ?? null, fv, { ...off, tip: "Tallet, så du kan sortere og filtrere på det." }),
      n2("Midten", (r) => r.mid ?? null, fv, { wd: 120, tip: "Den kommunen som ligger i midten av kommuner på samme størrelse." }),
      n2("Landet", (r) => r.land ?? null, fv, { ...off, wd: 120 }),
      n2("Avvik fra midten", (r) => r.dev ?? null, pc, { ...off, wd: 120 }),
      n2(
        "Skiller seg ut",
        (r) => r.far ?? null,
        (x, r) => (r.pl < 0 ? "–" : ["Blant de laveste", "Lavere", "Omtrent likt", "Høyere", "Blant de høyeste"][r.pl]),
        { wd: 160, tip: "Hvor langt tallet ligger fra midten av kommuner på samme størrelse. Et avvik er ikke en feil." },
      ),
      n2(
        "Endring over tid",
        (r) => r.since ?? null,
        (x, r) => (fdef(r.fid)[5] === "%" ? sg(x, 1) + " prosentpoeng" : pc(x)),
        {
          ...off,
          wd: 160,
          tip:
            "Fra det første til det siste året vi har tall for: " +
            yrsW(KMD.t[0].f[0]) +
            ". Tall som er en andel i prosent, endres i prosentpoeng. Streken betyr at endringen ikke kan regnes ut.",
        },
      ),
      dy("Endres neste gang", (r) => r.next ?? null, {
        tip: NEXTTIP,
        wd: 270,
        nextWhat: (r) => r.nextWhat?.(),
      }),
      dy("Sist endret", (r) => r.chg ?? null, off),
      dy("Kunngjort", (r) => r.day ?? null, off),
      { h: "Bygger på", g: G, off: 1, t: "text", sv: 1, wd: 260, v: (r) => r.on || "–" },
      n2("Egne forskrifter", (r) => r.own ?? null, 0, { ...off, wd: 120 }),
      n2("Tjenester bak", (r) => (r.di != null ? (WIX?.by.get(r.di) || []).length || null : null), 0, {
        ...off,
        ki: 1,
        wd: 120,
        tip: "Hvor mange tjenester som bygger på regelen. KI har koblet dem.",
      }),
      n2("Mulige plikter", (r) => (r.di != null ? KOM.duty[r.di] || null : null), 0, {
        ...off,
        pr: 1,
        ki: dutyKi(),
        kw: dutyBy,
        wd: 120,
        tip: "Mulige plikter for kommuner som " + dutyWho() + " har funnet. " + dutyLists() + " Ikke kontrollert.",
      }),
      {
        h: "KI spør",
        g: G,
        t: "text",
        ki: 1,
        sv: 1,
        wd: 300,
        tip: "Forslag fra KI til et spørsmål når tallet er høyt eller lavt. Ikke kontrollert.",
        v: (r) => r.ask || "–",
      },
      { h: "Gjelder", g: G, off: 1, t: "cat", sv: 1, v: (r) => r.per || "–" },
      { h: "Utgiver", g: G, off: 1, t: "cat", sv: 1, wd: 220, v: (r) => r.by || "–" },
    ],
    has = (h) => cols.some((q) => q.h === h);
  cols.push(
    { h: "Hva slags", g: G, off: 1, t: "cat", sv: 1, wd: 170, v: (r) => r.typ || "–" },
    n2("Antall", (r) => (r.kind === 5 ? (r.amt ?? null) : null), 0, {
      ...off,
      wd: 115,
      tip: "Elever på skolen eller barn i barnehagen.",
    }),
    { h: "Eier", g: G, off: 1, t: "cat", sv: 1, v: (r) => r.own2 || "–" },
    n2("Innbyggere", (r) => (r.kind === 6 ? (r.amt ?? null) : null), 0, { ...off, wd: 125 }),
    n2(
      "80 år og eldre",
      (r) => r.sh?.[2] ?? null,
      (x) => nf(x, 1) + " %",
      { ...off, wd: 130 },
    ),
    n2(
      "0–5 år",
      (r) => r.sh?.[0] ?? null,
      (x) => nf(x, 1) + " %",
      { ...off, wd: 110 },
    ),
    n2(
      "6–15 år",
      (r) => r.sh?.[1] ?? null,
      (x) => nf(x, 1) + " %",
      { ...off, wd: 110 },
    ),
  );
  const via = (s, key, skip) =>
    s.cols.forEach((q) => {
      if (has(q.h) || q.role || q === SOURCE || skip.includes(q.h) || q.mo) return;
      cols.push({
        ...q,
        off: 1,
        star: 0,
        mo: undefined,
        typed: undefined,
        t: undefined,
        sv: undefined,
        n: q.n,
        vs: q.vs ? (r) => (r[key] ? q.vs(r[key]) : ["–"]) : undefined,
        v: (r) => (r[key] ? q.v(r[key]) : q.n ? null : "–"),
        f: q.f ? (r) => (r[key] ? q.f(r[key]) : "–") : undefined,
        l: q.l ? (r) => (r[key] ? q.l(r[key]) : null) : undefined,
      });
    });
  via(V, "svc", [PCOL, OCOL, "Område", "Kilde", "Regler sist endret"]);
  via(TW, "doc2", [PCOL, OCOL, "Kilde", "Type"]);
  cols.push({ h: "Departement", g: "Hvem og hvor", off: 1, t: "cat", sv: 1, wd: 220, v: (r) => (r.dep >= 0 ? depName(r.dep) : "–") });
  cols.push({ h: "Kilde", off: 1, sv: 1, t: "text", v: (r) => (r.links[1] ? srcName(r.links[1]) : "–"), l: (r) => r.links[1] });
  const g = new Set(grpOf(c).map((r) => r.code)),
    seen = new Set();
  KS.rows
    .filter((r) => r.level === "k" && r.code !== c)
    .sort((a, b) => g.has(b.code) - g.has(a.code) || a.name.localeCompare(b.name, "nb"))
    .forEach((r) => {
      // Saved columns, filters and sort order use the heading as a key.
      const j = komAt(r.code),
        name = firstKommuneName(r.name),
        h = seen.has(name) || has(name) ? name + " (" + r.fylke + ")" : name;
      seen.add(name);
      cols.push(
        n2(h, (q) => (q.fid ? (KOM.v[KOM.fig.findIndex((f) => f[0] === q.fid)]?.[j] ?? null) : null), fv, {
          g: "Sammenlign med",
          off: 1,
          star: g.has(r.code) ? 1 : 0,
          wd: 125,
          kom: r.code,
        }),
      );
    });
  cols.forEach((q) => {
    q.star = q.star || (q.g === G ? 1 : 0);
  });
  const def = new Set(MSET[""]);
  cols.forEach((q) => (q.off = def.has(q.h) ? 0 : 1));
  return {
    notime: 1,
    from: TODAY,
    to: TODAY + 369,
    min: TODAY,
    max: TODAY + 369,
    id: "min",
    geo: [
      ...(DATA.kom.bydel.some((b) => b[0].startsWith(c)) ? ["b-old", "b-small", "b-school", "b-people", "b-kr0", "b-kr1", "b-kr2"] : []),
      "old",
      "people",
      ...KOM.fig.map((f) => "fig-" + f[0]),
    ],
    over: ["kold", "skole"],
    val: (r) => (r.kind === 0 && r.far != null ? clamp((r.val < r.mid ? -1 : 1) * r.far, -4, 4) : null),
    fmt: (v) => (v < -1.5 ? "Mye lavere" : v < -0.5 ? "Lavere" : v <= 0.5 ? "Som de andre" : v <= 1.5 ? "Høyere" : "Mye høyere"),
    mid: () => 0,
    yr: () => yrs(KMD.t[0].f[0]).at(-1),
    name: "Min kommune",
    title: nm,
    about: "",
    src: "SSB, Lovdata, Norsk Lovtidend, Helsedirektoratet, DSB og Norsk klimaservicesenter. KI og et program har koblet tjenester, temaer og regler. Ikke kontrollert.",
    rows: R,
    noOwn: !own0,
    kinds: MK.map((k, i) => [k, MKC[i]]),
    kindLabel: "Slags",
    noDep: 1,
    cols,
    sort: cols.findIndex((q) => q.h === "Skiller seg ut"),
    order: (r) => (ECON1.includes(r.fid) ? 1e6 - ECON1.indexOf(r.fid) : (r.far ?? null)),
    kpis: () => deskKpis(),
    views: [
      ["Kart", "map", ""],
      ["Arbeidsflate", "desk", ""],
      ["Avvik", "swarm", "Hver prikk er et tall. Til venstre er kommunen lavere enn andre på samme størrelse, til høyre høyere."],
      ["Temaer", "groups", "Hver prikk er en rad i tabellen, samlet etter tema."],
      ["Fordeling", "bars", "Hvor mange rader hvert tema har."],
      ["Flater", "tree", ""],
      ["Kalender", "calendar", "Hver § er en regel eller tjeneste som endres det neste året."],
      ["Hvem gjør hva", "who", ""],
      [
        "Stabel",
        "stack",
        "Hver strek er en lov. Jo bredere, jo mer tekst. Hvert felt er en paragraf. Lyse er endret, grønne er nye. Gult viser til EU-regler.",
      ],
      ["Tusen mennesker", "rooms", "", "folk"],
      ["Fra behov til lov", "weave", "", "folk"],
      ["Landskapet", "land", "", "folk"],
      ["Regnestykket", "calc", "", "folk"],
      ["Hver voksen", "cross", "", "folk"],
    ],
    group: (r) => r.temas[0],
    facts: (r) => [
      ["Tema", r.temas.join(", ")],
      ["Hos kommunen", r.here],
    ],
    lists: () => [],
    aspNote: {
      "Sammenlign med": "Kommunene som ligner mest på " + nm + " står først. Søk for å finne en annen. Tallene er SSBs siste år.",
    },
    actions: [
      {
        id: "ut",
        name: (L2) => nf(L2.length) + " tall er blant de høyeste eller laveste",
        rows: (r) => r.pl === 0 || r.pl === 4,
        fact: (L2) => nf(L2.length) + " tall ligger blant de høyeste eller laveste av kommuner på samme størrelse.",
        read: "Et avvik er ikke en feil. Det kan være et valg dere har tatt.",
        ask: "Spør om dere vet hvorfor, og om det er slik dere vil ha det.",
      },
      {
        id: "jan",
        name: (L2) => nf(L2.length) + " regler endres før " + say(NY + 31),
        rows: (r) => r.kind === 3 && r.next != null && r.next <= NY + 30,
        fact: (L2) => {
          const [a, b] = janSplit(
            c,
            L2.map((r) => r.di),
          );
          return (
            nf(a.length) +
            " lover og forskrifter bak kommunale tjenester har vedtatte endringer" +
            (b.length
              ? ". " +
                nf(b.length) +
                " til står ikke bak en kommunal tjeneste" +
                ((n) => (n ? ". " + (n === b.length ? "Alle" : nf(n)) + " av dem kan ha plikter for kommuner." : "."))(
                  b.filter((d) => KOM.duty[d]).length,
                )
              : ".")
          );
        },
        read: "Nettsider, skjemaer og vedtaksmaler kan bli utdaterte.",
        ask: "Fordel dem på dem som har ansvaret, og sjekk egne forskrifter først.",
      },
      {
        id: "mangler",
        name: (L2) => nf(L2.length) + " tjenester er ikke funnet på nett",
        rows: (r) => r.kind === 1 && r.here === "Ikke funnet",
        fact: (L2) => "Vi har ikke funnet nettside eller skjema for " + nf(L2.length) + " tjenester.",
        read: "De kan finnes likevel. Da er de kanskje vanskelige å finne for innbyggerne også.",
        ask: "Gå gjennom listen og sjekk dem dere tilbyr.",
      },
    ],
  };
}
/* The surface comes and goes with the lock, beside the one with all kommuner */
Object.assign(PARTI, { min: ["Min kommune", "home"], kommune: ["Analyser", "chart"] });
let minAt = "";
async function putMin(c) {
  const n = NAV.find((n) => n[0] === "Kommune")[1];
  if (!c) {
    n.splice(0, n.length, ...KOMN("kommune"));
    const i = U.findIndex((u) => u.id === "min");
    if (i >= 0) U.splice(i, 1);
    minAt = "";
    return;
  }
  if (minAt === c) return;
  const s = await buildMin(c),
    i = U.findIndex((u) => u.id === "min");
  if (i >= 0) U[i] = s;
  else U.push(s);
  minAt = c;
  n.splice(0, n.length, ...KOMN("min", "kommune"));
}
async function goMin(c, stay) {
  if (!c && A.id === "min") {
    await putMin("");
    delete store.last?.Kommune;
    location.hash = "kommune";
    return;
  }
  try {
    await putMin(c);
    minName();
  } catch (e) {
    console.error(e);
    return toast("Tallene for kommunen kom ikke fram. Prøv igjen.");
  }
  if (stay) return A.id === "kommune" && subRail();
  if (!c) return open(A.id);
  (store.last ||= {}).Kommune = "min";
  if (A.id === "min") {
    const k = [...checked];
    open("min");
    checked = new Set(k.filter((x) => A.rows.some((r) => r.id === x)));
    narrow();
  } else location.hash = "min";
}
const kindSet = (k) => {
  const L = k === "" ? MK.map((_, i) => i) : [].concat(k).sort((a, b) => a - b),
    all = L.length === MK.length;
  S.kinds = new Set(L);
  let H = all ? MSET[""] : L.length === 1 ? MSET[L[0]] : ["Slags", ...new Set(L.flatMap((i) => MSET[i]))];
  if (A.codes) H = H[0] === "Slags" ? ["Slags", "Kommune", ...H.slice(1)] : ["Kommune", ...H];
  const I = H.map((h) => A.cols.findIndex((c) => c.h === h)).filter((i) => i >= 0),
    keepC = A.cols.map((c, i) => i).filter((i) => S.cols.has(i) && A.cols[i].kom);
  S.cols = new Set([...I, ...keepC]);
  S.ord = [...I, ...keepC];
  const [h, d] = all
    ? MSORT[""]
    : L.length === 1
      ? MSORT[L[0]]
      : L.includes(0)
        ? MSORT[0]
        : L.some((i) => i < 4)
          ? ["Endres neste gang", 0]
          : ["Slags", 0];
  S.sort = A.cols.findIndex((c) => c.h === h);
  S.desc = !!d;
  shown = 60;
  $("rows").scrollTop = $("rows").scrollLeft = 0;
  apply();
  aspBar();
  keep();
};
/* Press one to see only that kind, press more to add them, press again to take one away */
function minChips(b) {
  b.className = "mk";
  const N = MK.map(() => 0);
  for (const r of A.rows) if (through(r, { role: "kind" })) N[r.kind]++;
  const all = S.kinds.size === MK.length,
    on = (i) => !all && S.kinds.has(i),
    tog = (i) => {
      if (all) return kindSet(i);
      const L = [...S.kinds];
      const Q = on(i) ? L.filter((x) => x !== i) : [...L, i];
      kindSet(!Q.length || Q.length === MK.length ? "" : Q);
    };
  b.replaceChildren(
    ...[
      A.codes
        ? el(
            "button",
            {
              type: "button",
              class: "chip",
              "aria-pressed": "false",
              style: "--c:var(--accent)",
              onclick: () => {
                location.hash = "kommune";
              },
            },
            "Kommuner ",
            el("small", {}, nf(A.codes.length)),
          )
        : null,
      el("button", { type: "button", class: "chip", "aria-pressed": all, style: "--c:var(--accent)", onclick: () => kindSet("") }, "Alt"),
      ...MKP.map((w, i) =>
        el(
          "button",
          {
            type: "button",
            class: "chip",
            "aria-pressed": on(i),
            style: "--c:var(--" + MKC[i] + ")",
            title: MKT[i],
            onclick: () => tog(i),
          },
          w + " ",
          el("small", {}, A.noOwn && i === 2 ? "–" : nf(N[i])),
        ),
      ),
    ].filter(Boolean),
  );
}
/* ---- The picture shows what is ticked. With nothing ticked it follows the filters, and with no filter it is the overview. ---- */
const minFilt = () => fltOn().length || !!S.q || S.focus.size || S.kinds.size < MK.length || Object.keys(S.cf || {}).length,
  MODE = [
    ["kort", "Kort"],
    ["tid", "Over tid"],
    ["andre", "Andre kommuner"],
  ];
function cards(B, M, c) {
  const pick = checked.size > 0;
  if (!pick && !minFilt()) return false;
  const pos2 = new Map(vis.map((r, i) => [r.id, i])),
    L = pick ? A.rows.filter((r) => checked.has(r.id)).sort((a, b) => (pos2.get(a.id) ?? 1e6) - (pos2.get(b.id) ?? 1e6)) : vis,
    mode = store.desk || "kort",
    use = mode === "kort" ? L : L.filter((r) => r.kind === 0 && r.val != null),
    show = use.slice(0, pick ? 60 : 12),
    kc = shownCols()
      .map((i) => A.cols[i])
      .filter((q) => q.kom),
    key = [c, mode, pick, L.length, show.map((r) => r.id).join(), kc.map((q) => q.kom).join()].join("|");
  if (deskKey === key) return true;
  const same = deskKey.split("|").slice(0, 3).join() === [c, mode, pick].join();
  const y = same ? B.scrollTop : 0;
  deskKey = key;
  B.replaceChildren(
    el(
      "header",
      { class: "dkh" },
      el("h2", {}, komName(c)),
      el(
        "p",
        { class: "soft" },
        pick
          ? "Bildet viser " +
              nf(show.length) +
              " du har krysset av i tabellen." +
              (use.length < L.length ? " " + nf(L.length - use.length) + " har ikke tall og er utelatt her." : "")
          : "Bildet viser de " + nf(show.length) + " øverste i tabellen. Kryss av for å velge selv.",
      ),
    ),
    el(
      "div",
      { class: "dkm" },
      el(
        "div",
        { class: "seg3", role: "group", "aria-label": "Hvordan det vises" },
        MODE.map(([k, w]) =>
          el(
            "button",
            {
              type: "button",
              "aria-pressed": mode === k,
              onclick: () => {
                store.desk = k;
                deskKey = "";
                deskDraw();
                keep();
              },
            },
            w,
          ),
        ),
      ),
      el(
        "button",
        {
          type: "button",
          class: "lnk2",
          onclick: () => {
            checked.clear();
            clearAll();
            kindSet("");
          },
        },
        "Tilbake til oversikten",
      ),
    ),
    show.length
      ? el(
          "div",
          { class: "dkg " + mode },
          show.map((r) => card(r, M, c, mode, kc, pick)),
        )
      : el("p", { class: "soft" }, "Ingen av radene har tall å vise her. Velg «Kort», eller kryss av for noen tall."),
  );
  B.scrollTop = y;
  return true;
}
function card(r, M, c, mode, kc, pick) {
  const big = el(
      "button",
      { type: "button", class: "cdh", onclick: () => choose(r) },
      el("span", { class: "soft" }, el("i", { class: "dt", style: "--c:var(--" + MKC[r.kind] + ")" }), MK[r.kind] + " · " + r.temas[0]),
      el("b", {}, r.name),
    ),
    x = pick
      ? el(
          "button",
          {
            type: "button",
            class: "cdx",
            "aria-label": "Ta " + r.name + " ut av bildet",
            onclick: () => {
              checked.delete(r.id);
              table();
              count();
              keep();
              deskDraw();
            },
          },
          ico("x", 14),
        )
      : null,
    out2 = [];
  if (r.kind === 0) {
    out2.push(el("p", { class: "big" }, r.here));
    if (mode === "kort") {
      const s = r.fid ? strip(M, r.fid) : null;
      if (s)
        out2.push(
          s,
          el(
            "p",
            { class: "soft" },
            (r.pl >= 0 ? up1(PLW[r.pl]) + ". " : "") + (r.mid != null ? "Midten er " + fval(r.fid, r.mid) + "." : ""),
          ),
        );
      if (r.ask)
        out2.push(
          el("div", { class: "kq" }, kibT("Forslag fra KI til spørsmål. Ikke kontrollert.", KMD.t[r.k].mark), el("span", {}, r.ask)),
        );
    } else if (mode === "tid") out2.push(r.fid ? lineBig(M, r.fid) : null);
    else out2.push(others(r, c, kc));
  } else if (r.kind === 1)
    out2.push(
      el("p", { class: "mid2" }, r.here),
      el(
        "p",
        { class: "soft" },
        "Bygger på " +
          nf(r.svc.base.length) +
          (r.svc.base.length === 1 ? " regel" : " regler") +
          (r.next != null ? ". Neste endring " + nextSay(r) : "") +
          ".",
      ),
      r.links[1] ? out(r.links[1], r.here.startsWith("Har") ? "Åpne hos kommunen" : "Kilden") : null,
    );
  else if (r.kind === 2)
    out2.push(
      el("p", { class: "mid2" }, "Kunngjort " + r.here),
      el("p", { class: "soft" }, "Bygger på " + r.on + (r.next != null ? ". Neste endring i regelen bak " + nextSay(r) : "") + "."),
      out(r.links[1], "Les hos Lovdata"),
    );
  else if (r.kind === 3)
    out2.push(
      el("p", { class: "mid2" }, r.here),
      el(
        "p",
        { class: "soft" },
        [
          r.next != null ? "Neste endring " + nextSay(r) : null,
          r.chg != null ? "Sist endret " + say(r.chg) : null,
          KOM.duty[r.di] ? nf(KOM.duty[r.di]) + (KOM.duty[r.di] === 1 ? " mulig plikt" : " mulige plikter") : null,
        ]
          .filter(Boolean)
          .join(". ") + ".",
      ),
    );
  else if (r.kind >= 5)
    out2.push(
      el("p", { class: "mid2" }, r.here),
      el(
        "p",
        { class: "soft" },
        [r.typ, r.own2, r.sh?.[2] != null ? "80 år og eldre: " + nf(r.sh[2], 1) + " %" : null].filter((x) => x && x !== "–").join(". "),
      ),
    );
  else
    out2.push(
      el("p", { class: "big" }, r.here),
      el(
        "p",
        { class: "soft" },
        [r.per !== "–" ? r.per : null, r.land != null ? "Landet: " + nf(r.land, 1) : null].filter(Boolean).join(". "),
      ),
    );
  return el(
    "section",
    {
      class: "dkc cd" + (sel === r ? " on" : ""),
      "data-r": r.id,
      onclick: (e) => {
        if (!e.target.closest("a,button")) choose(r);
      },
    },
    big,
    x,
    ...out2.filter(Boolean),
  );
}
function lineBig(M, id) {
  const a = M.f[id]?.[2] || [],
    b = KMD.f[id].cy,
    all = [...a, ...b].filter((v) => v != null);
  if (a.filter((v) => v != null).length < 2) return el("p", { class: "soft" }, "Bare ett år i dataene.");
  const lo = Math.min(...all),
    hi = Math.max(...all),
    X = (j) => 26 + (j * 248) / Math.max(1, a.length - 1),
    Y = (v) => 104 - ((v - lo) / (hi - lo || 1)) * 82,
    ns = "http://www.w3.org/2000/svg",
    g = document.createElementNS(ns, "svg"),
    ad = (t, o, c2, w) => {
      const e = document.createElementNS(ns, t);
      for (const k in o) e.setAttribute(k, o[k]);
      if (c2) e.setAttribute("class", c2);
      if (w != null) e.textContent = w;
      g.append(e);
    };
  g.setAttribute("viewBox", "0 0 300 134");
  g.setAttribute("class", "lnb");
  g.setAttribute("role", "img");
  g.setAttribute(
    "aria-label",
    yrsW(id) + ": " + a.map((v) => fval(id, v)).join(", ") + ". Landet: " + b.map((v) => fval(id, v)).join(", "),
  );
  for (const [L, c2] of [
    [b, "p2"],
    [a, "p1"],
  ])
    ad(
      "polyline",
      {
        points: L.map((v, j) => (v == null ? null : X(j) + "," + Y(v)))
          .filter(Boolean)
          .join(" "),
      },
      c2,
    );
  a.forEach((v, j) => {
    if (v == null) return;
    ad("circle", { cx: X(j), cy: Y(v), r: 3.5 }, "pd");
    if (j === 0 || j === a.length - 1 || a.slice(j + 1).every((z) => z == null))
      ad("text", { x: X(j), y: Y(v) - 9, "text-anchor": j === 0 ? "start" : "middle" }, "tv", fval(id, v));
  });
  yrs(id).forEach((y, j) => ad("text", { x: X(j), y: 128, "text-anchor": "middle" }, "ty", y));
  return el("div", {}, g, el("p", { class: "soft" }, "Stiplet er landet."));
}
function others(r, c, kc) {
  const k = KOM.fig.findIndex((f) => f[0] === r.fid),
    C2 = [...new Set([c, ...kc.map((q) => q.kom), ...grpOf(c).map((q) => q.code)])].slice(0, Math.max(12, kc.length + 1)),
    L = C2.map((z) => [z, KOM.v[k][komAt(z)]])
      .filter((z) => z[1] != null)
      .sort((a, b) => b[1] - a[1]),
    mx = Math.max(...L.map((z) => Math.abs(z[1])), 1e-9);
  return el(
    "ul",
    { class: "brs" },
    L.map(([z, v]) =>
      el(
        "li",
        { class: z === c ? "me" : "" },
        el("span", {}, komName(z)),
        el("i", { style: "width:" + Math.max(1, (Math.abs(v) / mx) * 100) + "%" + (v < 0 ? ";opacity:.45" : "") }),
        el("b", {}, fval(r.fid, v)),
      ),
    ),
  );
}
$("rows").addEventListener("change", (e) => {
  if (A?.id === "min" && e.target.matches("td.cb input,#call"))
    setTimeout(() => {
      deskDraw();
      mapBar();
      wake();
    }, 0);
});
/* ---- Details at the side: the same content as the big window, one part at a time, with the way back ---- */
let SD = [];
const sideOn = () => (A?.id === "min" || !!A?.alt) && innerWidth > 760 && !$("dlg").open,
  bigWin = (x) => {
    openWin.big = 1;
    return openWin(x);
  };
async function side(s, push) {
  const me = (side.n = (side.n || 0) + 1),
    D = $("db");
  if (push && SD.length) SD.push(s);
  else SD = [s];
  $("app").classList.remove("nodet");
  $("app").classList.add("det");
  if (!D.children.length || !push) D.replaceChildren(el("p", { class: "soft", role: "status" }, "Henter detaljene …"));
  let v;
  try {
    v = await WT2[s.t](s);
  } catch (e) {
    console.error(e);
    if (me === side.n) D.replaceChildren(el("p", {}, "Detaljene kom ikke fram. Prøv igjen."));
    return;
  }
  if (me !== side.n) return;
  const T3 = v.tabs.filter(Boolean),
    box = el("div", { class: "sdb" }),
    show = (id) => {
      const t = T3.find((q) => q[0] === id) || T3[0];
      s.tab = t[0];
      box.replaceChildren(...[t[3]].flat(3).filter(Boolean));
      nav.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.w === t[0]));
      D.scrollTop = 0;
    },
    nav = el(
      "div",
      { class: "sdn", role: "group", "aria-label": "Deler" },
      T3.map((t) =>
        el("button", { type: "button", "data-w": t[0], onclick: () => show(t[0]) }, t[1], t[2] ? el("small", {}, nf(t[2])) : null),
      ),
    );
  D.replaceChildren(
    ...[
      SD.length > 1
        ? el(
            "button",
            {
              type: "button",
              class: "lnk2",
              onclick: () => {
                SD.pop();
                const p = SD.pop();
                SD.length ? side(p, 1) : side(p);
              },
            },
            "← Tilbake",
          )
        : null,
      el("p", { class: "soft" }, v.type),
      el("div", { class: "aih" }, v.ai ? kib(v.ai[1], v.ai[2] || undefined, v.ai[3]) : null, el("h2", {}, v.name)),
      v.sub ? el("p", { class: "soft" }, v.sub) : null,
      el(
        "div",
        { class: "acts" },
        v.src ? out(v.src[0], v.src[1]) : null,
        ...(v.acts || []),
        el("button", { type: "button", class: "btn", onclick: () => bigWin(s) }, ico("open", 16), " Større"),
      ),
      T3.length > 1 ? nav : null,
      box,
      v.facts?.length && s.t !== "tall" && s.t !== "row" ? factList(v.facts) : null,
    ].filter(Boolean),
  );
  show(s.tab);
}
Object.assign(WT2, {
  async sted(x) {
    const q = x.q,
      o = PT[x.k](q, (a, b) => ({ name: b[0], ...a }));
    return {
      r: null,
      A,
      type: x.k === "skole" ? "Skole" : "Barnehage",
      name: q[0],
      src: [UDIR[1], UDIR[0]],
      facts: [],
      raw: { navn: q[0], fakta: Object.fromEntries(o.facts) },
      tabs: [["om", "Fakta", 0, [factList(o.facts)]]],
    };
  },
  async kret(x) {
    return {
      r: null,
      A,
      type: "Grunnkrets i " + komName(x.o.c),
      name: x.o.name,
      src: [SSBG[1], "SSB, tabell 04362"],
      facts: [],
      raw: { navn: x.o.name, fakta: Object.fromEntries(x.o.facts) },
      tabs: [
        [
          "om",
          "Fakta",
          0,
          [factList(x.o.facts), el("p", { class: "soft" }, "Grunnkretser er de minste områdene SSB teller folk i. " + lagRead("kpop"))],
        ],
      ],
    };
  },
  async byd(x) {
    const r = KS.rows.find((r) => r.id === "b" + x.code),
      F = KS.meas
        .filter((m) => m.level === "b")
        .map((m) => {
          const o = DATA.kom.m[m.id][x.code];
          if (!o) return null;
          const y = Object.keys(o).sort().pop();
          return [m.name, KS.fmt(o[y], m) + " (" + y + ")"];
        })
        .filter(Boolean),
      sk = A.rows.filter((z) => z.pt && inShape("b" + x.code, z.pt[1], z.pt[2]));
    return {
      r: null,
      A,
      type: "Bydel i " + r.fylke,
      name: r.name,
      src: ["https://www.ssb.no/statbank/table/10826", "SSB, tabell 10826"],
      facts: [],
      raw: { navn: r.name, fakta: Object.fromEntries(F) },
      tabs: [
        ["om", "Fakta", 0, [factList([["Innbyggere", nf(r.people)], ...F])]],
        [
          "sted",
          "Skoler og barnehager",
          sk.length,
          [
            ulist(
              sk.sort((a, b) => (b.amt || 0) - (a.amt || 0)),
              (z) => [
                el("button", { type: "button", class: "lnk", onclick: () => choose(z) }, z.name),
                el("span", { class: "soft" }, " " + z.here),
              ],
              60,
            ),
          ],
        ],
      ],
    };
  },
  async tall(x) {
    const M = await getKm(x.c),
      T = KMD.t[x.k],
      f = fdef(x.id),
      m = M.f[x.id],
      tm = await WT2.tema({ c: x.c, k: x.k }),
      pick = (n) => tm.tabs.find((t) => t && t[0] === n),
      r = surf("min")?.rows.find((r) => r.fid === x.id && (!r.code || r.code === x.c));
    return {
      r: null,
      A,
      type: T.n,
      name: f[1],
      sub: null,
      src: [KMD.f[x.id].u.replace("{code}", x.c), "SSB, tabell " + f[8]],
      facts: [
        ["Hos kommunen", fval(x.id, f5(M, x.id))],
        ["Midten", r ? fval(x.id, r.mid) : null],
        ["Landet", fval(x.id, KMD.f[x.id].c)],
      ],
      acts: [el("button", { type: "button", class: "btn", onclick: () => openWin({ t: "tema", k: x.k, c: x.c }) }, "Hele temaet")],
      raw: { kommune: komName(x.c), hva: f[2], aar: yrs(x.id), verdier: m?.[2], landet: KMD.f[x.id].cy },
      tabs: [
        ["tall", "Tallet", 0, [figBox(x.id, M, T, x.c, 1), lineBig(M, x.id)]],
        [
          "andre",
          "Andre kommuner",
          0,
          [
            el("p", { class: "soft" }, "Kommuner i samme KOSTRA-gruppe, og dem du har lagt til som kolonner."),
            r
              ? others(
                  r,
                  x.c,
                  A.id === "min"
                    ? shownCols()
                        .map((i) => A.cols[i])
                        .filter((q) => q.kom)
                    : [],
                )
              : null,
          ],
        ],
        pick("avgjor"),
        pick("vei"),
        pick("regler"),
      ],
    };
  },
  async ramme(x) {
    const M = await getKm(x.c),
      g = M.g || [],
      gy = DATA.money.years.at(-1),
      r = KS.rows.find((r) => r.code === x.c && r.level === "k");
    return {
      r: null,
      A,
      type: "Penger fra staten",
      name: "Rammetilskudd til " + komName(x.c) + " i " + gy,
      src: g[3] ? [g[3], "Rundskrivet fra departementet"] : null,
      facts: [],
      raw: { kommune: komName(x.c), aar: gy, rammetilskudd_1000_kr: g[0] ?? null, endret_fra_forslaget_1000_kr: g[1] ?? null },
      tabs: [
        [
          "om",
          "Tallet",
          0,
          [
            factList([
              ["Rammetilskudd", grantKr(g) || "Ikke i dataene"],
              ["Delt på innbyggerne", g[0] != null && r?.people ? nf((g[0] * 1000) / r.people) + " kr" : null],
              ["Endret fra regjeringens forslag i oktober", grantChange(g)],
            ]),
            el("p", { class: "soft" }, "Skatt er ikke med, og heller ikke det staten deler ut i løpet av året."),
          ],
        ],
      ],
    };
  },
  async lok(x) {
    const l = x.l;
    return {
      r: null,
      A,
      type: "Egen forskrift i " + komName(x.c),
      name: l[0],
      src: ["https://lovdata.no/dokument/" + l[2], "Les hos Lovdata"],
      facts: [["Kunngjort", dn(l[1])]],
      raw: { navn: l[0], dato: l[1], bygger_paa: l[3] },
      tabs: [
        [
          "bak",
          "Bygger på",
          l[3].length,
          [
            ulist(l[3], (b) =>
              docOf(b[0]) != null
                ? [
                    wbtn(b[2] + " " + parN(b[1]), { t: "law", k: b[0] }),
                    comeBy().has(docOf(b[0]))
                      ? el("span", { class: "soft" }, " Endres " + say(Math.min(...comeBy().get(docOf(b[0])))))
                      : null,
                  ]
                : b[2] + " " + parN(b[1]),
            ),
          ],
        ],
      ],
    };
  },
  async uts(x) {
    const d = KMD.o[x.id],
      o = x.o,
      u = o[4] || d[4];
    return {
      r: null,
      A,
      type: KMD.t[d[2]].n,
      name: d[0],
      src: u ? [u, d[5] || "Kilden"] : null,
      facts: [
        ["Hos kommunen", oval(o, d)],
        ["Gjelder", o[2] || null],
        ["Landet", o[3] != null && typeof o[1] === "number" ? nf(o[3], 1) + (d[6] ? " " + d[6] : "") : null],
      ],
      raw: { hva: d[0], verdi: o[1], periode: o[2], landet: o[3], kilde: u },
      acts: [el("button", { type: "button", class: "btn", onclick: () => openWin({ t: "tema", k: d[2], c: x.c }) }, "Hele temaet")],
      tabs: [
        [
          "om",
          "Om tallet",
          0,
          [
            d[3] ? el("p", {}, d[3]) : null,
            el(
              "p",
              { class: "soft" },
              {
                modelled: "Regnet ut med en modell.",
                self_reported: "Kommunen har svart selv.",
                registered: "Fra et register.",
                survey: "Fra en spørreundersøkelse.",
                warnings: "Varsler som er sendt ut. De sier ikke at noe skjedde.",
              }[d[1]] || "",
            ),
            d[7]
              ? el(
                  "p",
                  {},
                  kib("KI har koblet tallet til loven.", WHEN, MIXED),
                  " Kravet står i ",
                  wbtn(lawN2(DATA.docs[d[7][0]][0]) + " " + parN(d[7][1]), { t: "law", k: WK(0, DATA.docs[d[7][0]]) }),
                  ".",
                )
              : null,
          ],
        ],
      ],
    };
  },
});
QS.min = [
  {
    id: "alt",
    n: "Alt",
    t: "Hva må kommunen vite og avgjøre nå?",
    who: "Kommunalledelse og folkevalgte",
    a: "Tabellen har tallene, tjenestene, reglene og stedene vi har om kommunen, og pengene fra staten. Filtrer og sorter, kryss av det bildet skal vise, og trykk for detaljer til høyre.",
    view: "Kart",
    over: ["kold", "skole"],
    sort: "Skiller seg ut",
    cols: MSET[""],
  },
  {
    id: "eldre",
    n: "Eldre og helse",
    t: "Hvordan gir vi omsorg når det blir flere eldre?",
    who: "Kommunalledelse",
    a: "Tall, tjenester og regler for eldre, omsorg og helse.",
    view: "Kart",
    over: ["kold"],
    sort: "Skiller seg ut",
    cf: { Tema: { in: ["Eldre og omsorg", "Helse"] } },
    cols: MSET[""],
  },
  {
    id: "okonomi",
    n: "Økonomi",
    t: "Har vi råd til det vi må gjøre?",
    who: "Kommunalledelse",
    a: "Alle tall om økonomi, gjeld og ansatte, og hva hver tjeneste koster per innbygger. Sparepenger, resultat og gjeld står først.",
    view: "Arbeidsflate",
    kinds: ["Tall"],
    sort: "*",
    cf: { Tema: { in: [ECON, "Kommunen som arbeidsgiver", "Bygg og energi", "Næring og arbeid"] } },
    cols: MSET[0],
  },
  {
    id: "barn",
    n: "Barn og skole",
    t: "Får barna plass, hjelp og god nok skole?",
    who: "Kommunalpolitikk",
    a: "Skole, barnehage og barnevern samlet.",
    view: "Kart",
    over: ["kskole", "skole", "bhg"],
    sort: "Skiller seg ut",
    cf: { Tema: { in: ["Skole og SFO", "Barnehage", "Barnevern"] } },
    cols: MSET[""],
  },
  {
    id: "regler",
    n: "Egne regler",
    t: "Hvilke regler har vi laget selv, og bygger de på noe som endres?",
    who: "Juss og internkontroll",
    a: "Kommunens egne forskrifter. Sorter på «Endres neste gang» for å se dem der regelen bak endres.",
    view: "Arbeidsflate",
    kinds: ["Egen forskrift"],
    sort: "Endres neste gang",
    asc: 1,
    cols: ["Tema", "Kunngjort", "Endres neste gang", "Bygger på"],
  },
  {
    id: "beredskap",
    n: "Vær og beredskap",
    t: "Er vi klare for flom, skred og mer nedbør?",
    who: "Kommunalledelse",
    a: "Klima, vann, brann og beredskap, med svarene kommunen har gitt DSB.",
    view: "Kart",
    over: ["brann", "tilf", "flood", "slide", "clay"],
    sort: "Slags",
    cf: { Tema: { in: ["Beredskap og brann", "Klima og natur", "Vann, avløp og avfall"] } },
    cols: ["Slags", "Tema", "Hos kommunen", "Midten", "Landet", "Skiller seg ut", "Endres neste gang", "KI spør"],
  },
];
QI.min = {
  alt: ["Alt", "home"],
  eldre: ["Eldre", "cane"],
  okonomi: ["Økonomi", "coin"],
  barn: ["Barn", "child"],
  regler: ["Regler", "book"],
  beredskap: ["Vær", "cloud"],
};
PART.min = "Min kommune";
PART.kommune = "Analyser";
ASP.unshift("Kommunen", "Sammenlign med");
Object.assign(ASPI, { Kommunen: "accent", "Sammenlign med": "in" });
/* ---- The filter on a whole part of the site. A second press on the open part in the top bar shows what it can be narrowed to. It counts for every page in that part, is kept in this browser, and goes with a saved view. ---- */
const FG = {
    Tvillingen: ["dep", "tema"],
    Lovverk: ["dep", "tema"],
    Tjenester: ["tema", "aud", "dep"],
    Forvaltningen: ["dep", "tema"],
    Kommune: ["sted", "ktema"],
  },
  FN = { dep: "Departement", tema: "Tjenesteområde", aud: "Hvem det er for", sted: "Sted", ktema: "Tema" },
  navN = () => NAV.find((n) => n[1].includes(partOf(A.id)))?.[0] || "",
  flt = (n) => {
    const o = (store.flt ||= {})[n] || {};
    if (o.fylke) {
      o.sted = [...(o.sted || []), ...o.fylke.map((f) => "f:" + f)];
      delete o.fylke;
    }
    return o;
  },
  fltHas = (k, u = A) =>
    k === "ktema"
      ? u.id === "min"
      : k === "sted"
        ? u.id === "kommune" || (u.id === "min" && !!u.codes)
        : k === "dep"
          ? !!u.dept || (u.id !== "min" && u.rows.some((r) => r.dep >= 0))
          : u.id !== "min" && u.id !== "departement" && can()[k],
  fltV = (r, k) =>
    k === "dep"
      ? r.dep >= 0
        ? [depName(r.dep)]
        : []
      : k === "tema"
        ? [...who(r).f]
        : k === "aud"
          ? [...who(r).a].map((i) => ORG.an[i])
          : k === "sted"
            ? ["k:" + r.code.slice(0, 4), "f:" + fyOf(r.code.slice(0, 4))]
            : r.temas || [],
  fltOn = () => Object.entries(flt(navN())).filter(([k, v]) => v.length && fltHas(k) && !(k === "dep" && A.dept)),
  fltOk = (r, skip) => {
    if (!ORG || A.sim || (IMPS.includes(partOf(A.id)) && navN() !== "Lovverk")) return true; // the filters of a surface do not follow into the improvements
    for (const [k, v] of fltOk.on || (fltOk.on = fltOn())) {
      if (
        k === skip ||
        (k === "dep" && A.dept) ||
        (k === "sted" && A.id === "min") ||
        (k === "sted" && store.lock && r.code === store.lock)
      )
        continue;
      if (!fltV(r, k).some((x) => v.includes(x))) return false;
    }
    return true;
  };
/* Whole counties and single kommuner in one list: «f:Rogaland» is all of Rogaland, «k:4601» is Bergen alone */
const FY = {},
  fyOf = (c) => {
    if (!FY.m) {
      FY.m = new Map();
      FY.k = new Map();
      KS.rows
        .filter((r) => r.level === "k")
        .sort((a, b) => a.name.localeCompare(b.name, "nb"))
        .forEach((r) => {
          FY.m.set(r.code, r.fylke);
          (FY.k.get(r.fylke) || FY.k.set(r.fylke, []).get(r.fylke)).push(r);
        });
    }
    return FY.m.get(c);
  },
  stedL = () => flt("Kommune").sted || [],
  stedOn = () => (A.id === "kommune" || (A.id === "min" && !!A.codes)) && stedL().length > 0,
  fW = (k, v) => (k !== "sted" ? v : v[0] === "f" ? v.slice(2) : komName(v.slice(2))),
  stedK = () => {
    fyOf("");
    return [...new Set(stedL().flatMap((v) => (v[0] === "f" ? (FY.k.get(v.slice(2)) || []).map((r) => r.code) : [v.slice(2)])))];
  };
/* ---- Which kommuner the reader works with, chosen in one list: first the county, then one kommune or more. One alone is kept in store.lock and follows to every surface.
   Several are kept in the filter («sted»), and no kommune is locked then. A link that shows other kommuner than the reader's own shows those as ticked. ---- */
const pickC = () => (A.id === "min" && minAt && minAt !== places().join() ? minAt.split(",") : places()),
  pickL = () => {
    const C = new Set(pickC()),
      L = [];
    fyOf("");
    for (const [f, K] of FY.k)
      if (K.every((r) => C.has(r.code))) {
        L.push("f:" + f);
        K.forEach((r) => C.delete(r.code));
      }
    return [...L, ...[...C].map((c) => "k:" + c)];
  },
  pickW = (v) =>
    v[0] === "f" && FY.k.get(v.slice(2))?.length > 1 ? "Hele " + v.slice(2) : v[0] === "f" ? v.slice(2) : komName(v.slice(2));
function setSted(f, code, on) {
  const L = new Set(pickL()),
    K = FY.k.get(f) || [];
  if (!code) {
    K.forEach((r) => L.delete("k:" + r.code));
    on ? L.add("f:" + f) : L.delete("f:" + f);
  } else {
    if (L.delete("f:" + f)) K.forEach((r) => L.add("k:" + r.code));
    on ? L.add("k:" + code) : L.delete("k:" + code);
  }
  setPick([...L]);
}
let pickN = 0,
  pickQ = Promise.resolve();
function setPick(L) {
  const o = { ...flt("Kommune"), sted: L };
  delete store.lock;
  (store.flt ||= {}).Kommune = o;
  const C = stedK(),
    one = C.length === 1 ? C[0] : "";
  if (one) store.lock = one;
  if (one || !L.length) delete o.sted;
  if (!Object.keys(o).length) delete store.flt.Kommune;
  delete store.wide;
  CTX = { ...CTX };
  if (one) CTX.place = one;
  else delete CTX.place;
  HOME = one ? "k" + one : "";
  deskKey = "";
  navMark();
  const me = ++pickN;
  // One at a time, so that a slow answer never puts an earlier choice back
  pickQ = pickQ
    .then(() => (me === pickN ? pickDo(C) : null))
    .catch((e) => {
      console.error(e);
      toast("Radene kom ikke fram. Prøv igjen.");
    });
}
/* The page follows the choice, and the menu stays open while the reader ticks */
async function pickDo(C) {
  const at = A.id,
    rows = at === "min" && C.length > 1 && C.length <= MAXK;
  if (C.length === 1) await putMin(C[0]);
  else if (rows) await putMany(C);
  else await putMin("");
  minName();
  if (A.id !== at) return;
  navKeep = 1;
  if (at === "min" && C.length !== 1 && !rows) {
    delete store.last?.Kommune;
    if (C.length) toast("Velg " + MAXK + " kommuner eller færre for å se alle radene.");
    await new Promise((r) => {
      addEventListener("hashchange", () => setTimeout(r, 0), { once: true });
      location.hash = "kommune";
    });
  } else if (at === "kommune") {
    fltDo();
    subRail();
    whoFill();
  } else {
    const k = [...checked];
    open(at);
    checked = new Set(k.filter((x) => A.rows.some((r) => r.id === x)));
    narrow();
  }
  navKeep = 0;
  keep();
  const p = $("navp"),
    f = document.activeElement;
  if (!p.matches(":popover-open")) return;
  const q =
    p.contains(f) &&
    (f.dataset.v ? '[data-v="' + f.dataset.v + '"]' : f.dataset.f ? '[data-f="' + f.dataset.f + '"]' : f.id === "nfq" ? "#nfq" : "");
  navFill();
  if (q) p.querySelector(q)?.focus({ preventScroll: true });
}
const treeO = new Set();
function stedTree(p) {
  fyOf("");
  const L = new Set(pickL()),
    refocus = (q) => {
      navFill();
      p.querySelector(q)?.focus({ preventScroll: true });
    };
  const T = [...FY.k]
    .sort((a, b) => a[0].localeCompare(b[0], "nb"))
    .map(([f, K]) => {
      const fh = !fq || bare(f).includes(fq),
        hit = fh ? K : K.filter((r) => bare(r.name).includes(fq));
      if (!hit.length) return null;
      const all = L.has("f:" + f),
        n = all ? K.length : K.filter((r) => L.has("k:" + r.code)).length,
        open = treeO.has(f) || (!!fq && !fh),
        cb = el("input", {
          type: "checkbox",
          "data-v": "f:" + f,
          checked: all ? "" : null,
          "aria-label": "Hele " + f,
          onchange: (e) => {
            setSted(f, "", e.target.checked);
            refocus('[data-v="f:' + f + '"]');
          },
        });
      cb.indeterminate = !all && n > 0;
      return el(
        "div",
        { class: "fyl" + (n ? " on" : "") },
        el(
          "div",
          { class: "fyh" },
          cb,
          el(
            "button",
            {
              type: "button",
              "aria-expanded": open,
              "data-f": f,
              onclick: () => {
                treeO.has(f) ? treeO.delete(f) : treeO.add(f);
                refocus('[data-f="' + f + '"]');
              },
            },
            el("span", {}, f),
            el("small", {}, n ? (all ? "alle " + K.length : n + " av " + K.length) : nf(K.length)),
            ico("chev", 16),
          ),
        ),
        open
          ? el(
              "div",
              { class: "fyk" },
              hit.map((r) =>
                el(
                  "label",
                  {},
                  el("input", {
                    type: "checkbox",
                    "data-v": "k:" + r.code,
                    checked: all || L.has("k:" + r.code) ? "" : null,
                    onchange: (e) => {
                      setSted(f, r.code, e.target.checked);
                      refocus('[data-v="k:' + r.code + '"]');
                    },
                  }),
                  el("span", {}, r.name),
                ),
              ),
            )
          : null,
      );
    })
    .filter(Boolean);
  return T.length ? el("fieldset", { class: "nfs sted" }, el("legend", {}, "Fylker og kommuner"), el("div", {}, T)) : null;
}
function setFlt(k, v, on) {
  const n = navN(),
    o = { ...flt(n) },
    L = new Set(o[k] || []);
  on ? L.add(v) : L.delete(v);
  o[k] = [...L];
  if (!o[k].length) delete o[k];
  (store.flt ||= {})[n] = o;
  if (!Object.keys(o).length) delete store.flt[n];
  fltDo();
}
function fltDo() {
  fltOk.on = null;
  shown = 60;
  $("rows").scrollTop = 0;
  if (sel?.level) {
    sel = null;
    detail();
  }
  carry();
  navMark();
  apply();
  if (stedOn() || A.id === "kommune") frameTo();
  keep();
  aspBar();
  if (A.alt || A.id === "min") act();
  syncMany();
  depGo();
}
const depOne = () => {
  const L = flt("Forvaltningen").dep || [];
  return L.length === 1 ? U.find((u) => u.dept && u.name === L[0]) : null;
};
function depGo() {
  if (!A.dept && A.id !== "departement") return;
  const u = depOne(),
    to = u ? u.id : "departement";
  if (A.id === to) return;
  navKeep = 1;
  const done = () =>
    setTimeout(() => {
      navKeep = 0;
      if ($("navp").matches(":popover-open")) navFill();
    }, 0);
  addEventListener("hashchange", done, { once: true });
  location.hash = to;
}
function navMark() {
  fltOk.on = null;
  $("top")
    .querySelectorAll("[data-u]")
    .forEach((b) => {
      const w = b.dataset.u,
        n = w === "Kommune" ? stedK().length + (flt(w).ktema || []).length : Object.values(flt(w)).reduce((m, v) => m + v.length, 0),
        on = b.hasAttribute("aria-current"),
        has = !!FG[w],
        lk = w === "Kommune" && store.lock,
        d1 = w === "Forvaltningen" ? depOne() : null;
      b.replaceChildren(
        ...[
          el("span", { class: "nw" }, w),
          lk ? el("span", { class: "nf" }, ico("lock", 13), komName(lk)) : null,
          d1
            ? el("span", { class: "nf" }, d1.name.replace(/departementet$/, "").replace(/(?<!inan|enrik)s$/, ""))
            : n
              ? el("span", { class: "nf" }, ico("filter", 13), nf(n))
              : null,
          on && has ? el("span", { class: "nv" }, ico("chev", 14)) : null,
        ].filter(Boolean),
      );
      b.classList.toggle("fon", !!n || !!lk);
      b.setAttribute(
        "aria-label",
        w + (d1 ? ", " + d1.name : "") + (lk ? ", låst til " + komName(lk) : "") + (n ? ", aktivt filter: " + n + " valgt" : ""),
      );
      if (on && has) {
        b.setAttribute("aria-haspopup", "dialog");
        b.title = "Trykk en gang til for å filtrere " + asShown(w);
      } else {
        b.removeAttribute("aria-haspopup");
        b.removeAttribute("title");
      }
    });
  navFit();
}
/* To a surface: to the part of it the reader had last */
function navGo(w) {
  const ids = NAV.find((n) => n[0] === w)[1],
    last = (store.last || {})[w];
  location.hash = w === "Forvaltningen" && depOne() ? depOne().id : ids.includes(last) ? last : ids[0];
}
/* Where the row of surfaces is wider than its place (a phone, a tablet), «Meny» and the surface the reader is on stand for it (issue #1327). It is measured, for the names are longer in English and with a kommune or a filter in them. */
function navFit() {
  const t = $("top"),
    m = $("mny");
  if (!m) return;
  t.classList.remove("few", "snug");
  // First the words of the tools and the filters of the other surfaces give way, so that a kommune or a ministry chosen on a laptop does not take the menu away
  t.classList.toggle("snug", t.scrollWidth > t.clientWidth + 1);
  t.classList.toggle("few", t.scrollWidth > t.clientWidth + 1);
  if (!t.classList.contains("few") && $("navm").matches(":popover-open")) $("navm").hidePopover();
}
function menuFill() {
  const p = $("navm");
  p.replaceChildren(
    ...NAV.map(([w]) => {
      const on = $("top").querySelector(`[data-u="${w}"]`).hasAttribute("aria-current"),
        b = el(
          "button",
          {
            type: "button",
            onclick: () => {
              p.hidePopover();
              $("mny").focus();
              if (!on) navGo(w);
            },
          },
          w,
        );
      if (on) b.setAttribute("aria-current", "page");
      return b;
    }),
    el(
      "button",
      {
        type: "button",
        class: "day",
        onclick: () => {
          p.hidePopover();
          $("mny").focus();
          $("dn").click();
        },
      },
      $("dn").title,
    ),
  );
}
/* The search stands above the table, on a phone three screens down. This leads there, from a surface without a table search to Tvillingen's. */
async function toSearch() {
  if (!$("q")) {
    await new Promise((r) => {
      addEventListener("hashchange", () => setTimeout(r, 0), { once: true });
      location.hash = "tvillingen";
    });
    playOut();
  }
  $("q")?.focus({ preventScroll: true });
  searchUp();
}
/* On a phone the search is put at the top when it is used, under the line of time that stays there, so that the answers have room above the keyboard */
function searchUp() {
  if (innerWidth > 760 || !$("q")) return;
  const time = $("time"),
    stays = time?.getClientRects().length && getComputedStyle(time).position === "sticky" ? time.offsetHeight : 0;
  scrollBy({ top: $("q").getBoundingClientRect().top - stays - 12, behavior: "instant" });
}
function menuPlace() {
  const p = $("navm"),
    r = $("mny").getBoundingClientRect();
  p.style.left = clamp(r.left, 8, Math.max(8, innerWidth - p.offsetWidth - 8)) + "px";
  p.style.top = r.bottom + 8 + "px";
  (p.querySelector("[aria-current]") || p.firstChild).focus();
}
let fq = "",
  fqW = "";
function navPop(b) {
  const p = $("navp");
  if (p.matches(":popover-open")) return p.hidePopover();
  fq = fqW = "";
  // A county where some are chosen stands open
  if (navN() === "Kommune") for (const v of pickL()) if (v[0] === "k") treeO.add(fyOf(v.slice(2)));
  p.replaceChildren();
  navFill();
  p.showPopover();
  const r = b.getBoundingClientRect();
  p.style.left = clamp(r.left, 8, Math.max(8, innerWidth - p.offsetWidth - 8)) + "px";
  p.style.top = r.bottom + 8 + "px";
}
