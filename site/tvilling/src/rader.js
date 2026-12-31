function addAlts() {
  const T = surf("tvillingen"),
    V = surf("tjenester"),
    F = surf("feil"),
    E = surf("lovendringer"),
    K = surf("skjemaer"),
    R = [],
    one = new Map(),
    nxt = (L) => {
      const d = L.flatMap((i) => comeBy().get(i) || []).filter((x) => x > TODAY);
      return d.length ? Math.min(...d) : null;
    };
  K.rows.forEach((r) => one.set(r.name, one.has(r.name) ? null : r));
  const put = (o, s, kind, x) => {
    const sp = specOf(o),
      r = {
        id: "x" + kind + "-" + o.id,
        kind,
        name: o.name,
        color: AK[kind][1],
        o,
        s,
        dep: o.dep,
        hits: o.hits,
        changed: o.changed,
        size: o.size || 0,
        links: o.links,
        places: o.places,
        ai: o.ai,
        guess: o.guess,
        ...x,
      };
    r.spec = sp.t === "row" ? { ...sp, Z: s } : sp;
    R.push(r);
    WIX.m.set(r, who(o));
    return r;
  };
  who(V.rows[0]);
  const bn3 = (n) => bn2(n),
    sum = (n, a, b) => nf(n) + " " + (n === 1 ? a : b);
  T.rows.forEach((o) => {
    if (o.sol) put(o, "tvillingen", 5, { src: o.src, by: o.by, note: o.note, sol: o.sol, say3: solClass(o) + (o.by ? ", " + o.by : "") });
    if (o.i == null || o.kind === 3) return;
    const f = o.kind === 4 ? one.get(o.name) : null;
    put(o, "tvillingen", o.kind, {
      i: o.i,
      born: o.born,
      f3: f,
      tv: o.kind === 4 ? f?.hours || 0 : o.size,
      tw: o.kind === 4 ? (f ? nf(f.hours) + " timer" : "") : o.size ? nf(o.size) + " bygger på den" : "",
      next: o.kind < 2 ? nxt([o.i]) : null,
      nextWhat() {
        return nextOf([o.i], this.next, 1);
      },
      say3:
        o.kind < 2
          ? o.size
            ? sum(o.size, "dokument bygger på den", "dokumenter bygger på den")
            : "Ingenting bygger på den"
          : f
            ? nf(f.hours) + " timer i året"
            : o.kind === 4
              ? "Timer ikke oppgitt"
              : (() => {
                  const g = [...who(o).o].find(([, q]) => q.includes("v")),
                    u = srcName(o.links?.[1] || o.links?.[0] || "");
                  return g ? "Fra " + ORG.o[g[0]][0] : u === "Kilden" ? "–" : "Hos " + u;
                })(),
    });
  });
  V.rows.forEach((o) =>
    put(o, "tjenester", 3, {
      next: nxt(o.base),
      nextWhat() {
        return nextOf(o.base, this.next);
      },
      svc: o,
      tv: o.base.length,
      tw: o.base.length ? sum(o.base.length, "regel", "regler") : "",
      say3: V.kinds[o.kind][0] + (o.base.length ? ", " + sum(o.base.length, "regel", "regler") + " bak" : ""),
    }),
  );
  for (const u of U)
    if (u.dept)
      u.rows.forEach(
        (o) => o.chap && put(o, u.id, 6, { say3: bn3(o.w) + (o.b ? ", " + sg(growth(o.b, o.w), 1) + bY(" % fra {Y-1}") : ", nytt") }),
      );
  F.rows.forEach((o) => {
    const d = typeof o.doc === "number" ? DATA.docs[o.doc] : o.doc?.i != null ? DATA.docs[o.doc.i] : null;
    put(o, "feil", 7, {
      ai: 1,
      say3: F.kinds[o.kind][0] + (d ? " i " + lawN2(d[0]) : ""),
      places: typeof o.doc === "number" ? T.rows[o.doc].places : o.doc?.places,
    });
  });
  E.rows.forEach((o) => {
    if (o.wait || o.changed > TODAY)
      put(o, "lovendringer", 8, {
        next: o.changed,
        nextWhat() {
          return nextOf([o.doc], this.next, 1, o.act);
        },
        say3: o.bill
          ? o.what + (o.due != null ? ". " + (EV[o.bill.next[0]] || "Neste steg") + " " + say(o.due) : "")
          : o.what + (o.changed != null ? " " + say(o.changed) : ""),
      });
  });
  /* one column for each name, whichever of the surfaces it comes from */
  const G = "Annet",
    M = new Map(),
    skip = new Set([
      "Type",
      "Slags",
      "Departement",
      "Ansvarlig departement",
      "Kilde",
      "Tema",
      PCOL,
      OCOL,
      "Regler sist endret",
      bY("Fra {Y-1}"),
      bY("Kroner i {Y}"),
      "Milliarder kroner",
      "Året før",
      bY("Endring fra {Y-1}"),
    ]),
    src = [
      ["tvillingen", T],
      ["tjenester", V],
      ["feil", F],
      ["lovendringer", E],
    ];
  for (const [k, s] of src)
    for (const c of s.cols)
      if (!skip.has(c.h) && c.role !== "kind" && !c.mo) {
        const m = M.get(c.h) || M.set(c.h, { c, by: {} }).get(c.h);
        if (!!m.c.n === !!c.n) m.by[k] ||= c;
      }
  const cols = [
      { h: "Slags", g: G, role: "kind", v: (r) => AK[r.kind][0] },
      { h: SOLH, g: G, off: 1, wd: 210, v: (r) => solClass(r) },
      { h: "Status", g: G, off: 1, v: (r) => (r.kind === 4 ? "I bruk" : r.kind === 5 ? solState(r) : null) },
      { h: "Hvem står bak", g: G, off: 1, v: (r) => (r.kind === 4 ? r.o.by : r.kind === 5 ? r.by : null) || null },
      { h: "Hva den er til", g: G, off: 1, t: "text", wd: 300, v: (r) => (r.kind === 5 ? r.note : null) || null },
      { h: "Kort fortalt", g: G, sv: 1, t: "text", wd: 260, star: 1, v: (r) => r.say3 || "–" },
      {
        h: "Tema",
        g: G,
        multi: 1,
        star: 1,
        ki: 1,
        wd: 200,
        tip: "Tjenesteområdene raden hører til, etter KIs kobling mellom tjenester og regler. Ikke kontrollert.",
        vs: (r) => {
          const f = [...who(r).f];
          return f.length ? f : ["–"];
        },
        v: (r) => [...who(r).f].join(", ") || "–",
      },
      { h: "Departement", g: "Hvem og hvor", star: 1, wd: 220, v: (r) => (r.dep >= 0 ? depName(r.dep) : "–"), ...DEPG },
      {
        h: "Endres neste gang",
        g: "Lover",
        n: 1,
        sv: 1,
        t: "day",
        star: 1,
        wd: 270,
        tip: NEXTTIP,
        nextWhat: (r) => r.nextWhat?.(),
        v: (r) => r.next ?? null,
        f: (r) => (r.next == null ? "–" : say(r.next)),
      },
      {
        h: bY("Kroner i {Y}"),
        g: "Økonomi",
        n: 1,
        sv: 1,
        t: "num",
        star: 1,
        wd: 140,
        u: "kr",
        v: (r) => (r.kind === 6 ? r.o.w : null),
        f: (r) => (r.kind === 6 ? bn2(r.o.w) : "–"),
      },
      {
        h: bY("Kroner i {Y-1}"),
        g: "Økonomi",
        n: 1,
        sv: 1,
        t: "num",
        wd: 140,
        u: "kr",
        v: (r) => (r.kind === 6 ? r.o.b || null : null),
        f: (r) => (r.kind === 6 && r.o.b ? bn2(r.o.b) : "–"),
      },
      {
        h: bY("Endring fra {Y-1}"),
        g: "Økonomi",
        n: 1,
        sv: 1,
        t: "num",
        star: 1,
        wd: 130,
        u: "%",
        v: (r) => (r.kind === 6 && r.o.b ? growth(r.o.b, r.o.w) : null),
        f: (r) => (r.kind === 6 ? (r.o.b ? sg(growth(r.o.b, r.o.w), 1) + " %" : "Nytt") : "–"),
      },
    ],
    fc = (h, f, t, wd) => ({
      h,
      g: "Tjenester",
      sv: 1,
      t,
      n: t === "num" ? 1 : undefined,
      wd,
      v: (r) => (r.f3 ? f(r.f3) : t === "num" ? null : "–"),
      f: (r) => {
        if (!r.f3) return "–";
        const x = f(r.f3);
        return typeof x === "number" ? nf(x) : x || "–";
      },
      tip: "Fra Oppgaveregisteret.",
    });
  cols.push(
    fc("Timer i året", (f) => f.hours, "num", 120),
    fc("Innsendinger i året", (f) => f.subs, "num", 140),
    fc("Sendes inn", (f) => K.kinds[f.kind][0], "cat", 150),
  );
  for (const [h, { c, by }] of M) {
    if (cols.some((q) => q.h === h)) continue;
    const q = (r) => by[r.s];
    cols.push({
      h,
      g: c.g || aspOf(c),
      n: c.n,
      wd: c.wd,
      tip: c.tip,
      star: c.star,
      ki: c.ki,
      pr: c.pr,
      v: (r) => (q(r) ? q(r).v(r.o) : c.n ? null : "–"),
      f: (r) => {
        const z = q(r);
        if (!z) return "–";
        const x = z.v(r.o);
        return x == null ? "–" : z.f ? z.f(r.o) : c.n ? nf(x) : x;
      },
      l: Object.values(by).some((z) => z.l) ? (r) => q(r)?.l?.(r.o) || null : undefined,
    });
  }
  const org0 = T.cols.find((c) => c.h === OCOL);
  if (org0) cols.push({ ...org0, off: 1, v: (r) => org0.v(r) });
  const pT = T.cols.find((c) => c.h === PCOL),
    pV = V.cols.find((c) => c.h === PCOL);
  cols.push({
    h: PCOL,
    g: "Hvem og hvor",
    sv: 1,
    t: "text",
    star: 1,
    ki: 1,
    wd: 170,
    tip: "Hva vi har funnet hos kommunen: nettside, skjema eller egne forskrifter. KI har koblet sidene til tjenestene.",
    v: (r) => (r.kind === 3 ? pV.v(r.o) : r.s === "tvillingen" && pT.f ? pT.f(r.o) : "–"),
  });
  cols.push({
    h: "Kilde",
    sv: 1,
    t: "text",
    v: (r) => {
      const u = r.links?.[1] || r.links?.[0];
      return u ? srcName(u) : "–";
    },
    l: (r) => r.links?.[1] || r.links?.[0] || null,
  });
  const def = new Set(ASET[""]);
  cols.forEach((c) => (c.off = def.has(c.h) ? 0 : 1));
  const L = surf("lover"),
    cnt = (rows, ...k) => rows.reduce((n, r) => n + (k.includes(r.kind) ? 1 : 0), 0);
  PARTI.departement = ["Departementer", "org"];
  PART.departement = "Alle departementene";
  for (const [nav, id] of Object.entries(ALTN)) {
    U.push({
      id,
      alt: nav,
      name: "Utvalg",
      title: "Alt som hører til det du har valgt",
      about: "Hver regel, tjeneste, budsjettpost og feil i filteret er én rad. Velg hva du vil se over tabellen.",
      src: "Lovdata, regjeringen.no, Stortinget, Oppgaveregisteret og tjenesteeierne. KI har foreslått tjenestene, temaene og feilene. Ikke kontrollert.",
      rows: R,
      kinds: AK.map((k) => [k[0], k[1]]),
      kindLabel: "Slags",
      from: L.from,
      to: L.to,
      min: L.min,
      max: L.max,
      geo: L.geo,
      cols: cols.map((c) => ({ ...c })),
      sort: cols.findIndex((c) => c.h === "Endres neste gang"),
      tree: (r) => (r.kind === 6 ? [r.o.b, r.o.w] : null),
      group: (r) =>
        S.kinds.size > 1
          ? AK[r.kind][2]
          : nav === "Tjenester"
            ? [...who(r).f][0] || "Uten tema"
            : r.dep >= 0
              ? depName(r.dep)
              : "Uten departement",
      views: [
        ["Flater", "tree", ""],
        ["Grupper", "groups", "Hver prikk er en rad i tabellen."],
        ["Fordeling", "bars", "Hvor mange rader det er av hvert slag."],
        ["Kart", "map", "Velg en kommune på kartet, så viser tabellen det som gjelder der."],
        ["Kalender", "calendar", "Når reglene ble endret."],
        ["Hvem gjør hva", "who", ""],
        [
          "Stabel",
          "stack",
          "Hver strek er en lov. Jo bredere, jo mer tekst. Hvert felt er en paragraf. Lyse er endret, grønne er nye. Gult viser til EU-regler.",
        ],
        ["Utvikling", "stream", ""],
      ],
      kpis: (rows) => {
        const kr = rows.reduce((n, r) => n + (r.kind === 6 ? r.o.w : 0), 0);
        return [
          [nf(cnt(rows, 0, 1)), "lover og forskrifter", null, "law"],
          [nf(cnt(rows, 3)), "tjenester", null, "svc"],
          [kr ? bn2(kr) : "0", bY("i budsjettet for {Y}"), null, "out"],
          [nf(cnt(rows, 7)), "feil KI har funnet", null, "in"],
          [nf(cnt(rows, 8)), "endringer på vei", null, "guide"],
        ];
      },
      facts: (r) => [
        ["Slags", AK[r.kind][0]],
        ["Departement", r.dep >= 0 ? depName(r.dep) : "–"],
        ["Kort fortalt", r.say3],
      ],
      lists: () => [],
      actions: [
        {
          id: "jan",
          name: (L2) => nf(L2.length) + (L2.length === 1 ? " regel" : " regler") + " endres før " + say(NY + 31),
          rows: (r) => r.kind < 2 && r.next != null && r.next <= NY + 30,
          fact: (L2) => nf(L2.length) + " lover og forskrifter i utvalget har vedtatte endringer før " + say(NY + 31) + ".",
          read: "Veiledere, skjemaer og nettsider må stemme fra første dag.",
          ask: "Sjekk tjenestene og skjemaene som bygger på dem.",
        },
        {
          id: "feil",
          name: (L2) => nf(L2.length) + " feil i reglene",
          rows: (r) => r.kind === 7,
          fact: (L2) => "KI har funnet " + nf(L2.length) + " steder der en regel ser ut til å ha en feil.",
          read: "Noen kan gi feil svar.",
          ask: "Åpne dem og sjekk mot teksten hos Lovdata.",
        },
        {
          id: "gamle",
          name: (L2) => oldName(L2.length),
          rows: isOld,
          fact: (L2) => oldFact(L2.length),
          read: "Alder er ingen grunn til å ta bort en regel. Mange av de viktigste har stått urørt lenge.",
          ask: "Se under Forenkle i Lovverk. Der er det andre tegn som teller.",
        },
      ],
    });
    PART[id] = "Alt i utvalget";
    PARTI[id] = ["Utvalg", "filter"];
    NAV.find((n) => n[0] === nav)[1].push(id);
  }
  /* On the front page and in one ministry the services get the columns that say who does what */
  const at = new Map(DATA.services.map((q, i) => [q[4], V.rows[i]])),
    sv = (r) => (r.kind === 3 && r.i != null ? at.get(DATA.docs[r.i][4].split(":")[1]) : null);
  for (const s of U)
    if (s.id === "tvillingen" || s.dept)
      for (const h of ["Område", "Hvem gir den", "Utfører", "Klage til", "Tilsyn", "Viktigste lov", "Hvem er den for"]) {
        const c = V.cols.find((q) => q.h === h);
        if (c && !s.cols.some((q) => q.h === h))
          s.cols.push({
            h,
            g: "Tjenester",
            off: 1,
            wd: c.wd || 170,
            sv: 1,
            t: "text",
            tip: c.tip,
            ki: c.ki,
            pr: c.pr,
            v: (r) => {
              const q = sv(r);
              return q ? String(c.v(q) ?? "–") : "–";
            },
          });
      }
}
/* What the reader has narrowed the open page to, in the words of the menu in the top bar */
const aspFilt = () => {
    const o = {};
    const f = (k, v) => {
      (o[k] ||= []).includes(v) || o[k].push(v);
    };
    for (const [k, L] of fltOn()) L.forEach((v) => f(k, v));
    if (S.dep !== "" && S.dep != null) f("dep", depName(+S.dep));
    if (S.area) f("tema", S.area);
    for (const [h, x] of Object.entries(S.cf || {}))
      if (x?.in) {
        if (h === "Departement") x.in.forEach((v) => f("dep", v));
        if (["Tema", "Område"].includes(h) && A.id !== "losninger") x.in.forEach((v) => f("tema", v));
      }
    return o;
  },
  rowsMode = () => !!ALTN[navN()] && !A.alt && !A.dept && !!surf(ALTN[navN()]) && (whoN() > 0 || Object.keys(aspFilt()).length > 0);
async function goAlt(k) {
  const n = navN(),
    o = { ...flt(n) };
  for (const [q, L] of Object.entries(aspFilt())) o[q] = [...new Set([...(o[q] || []), ...L])];
  if (Object.keys(o).length) (store.flt ||= {})[n] = o;
  const id = ALTN[n];
  await new Promise((r) => {
    addEventListener("hashchange", () => setTimeout(r, 0), { once: true });
    location.hash = id;
  });
  S.cf = {};
  S.q = S.dep = S.area = S.only = "";
  const q = $("q");
  if (q) q.value = "";
  kindCols(k, ASET, ASRT);
  layout();
}
/* Which kinds of rows are shown, with the columns that belong to them */
function kindCols(k, SET, SRT) {
  const n = A.kinds.length,
    L = k === "" ? A.kinds.map((_, i) => i) : [].concat(k).sort((a, b) => a - b),
    all = L.length === n;
  S.kinds = new Set(L);
  if (SET) {
    const H = [
      ...(all
        ? SET[""]
        : isSol()
          ? SET[5]
          : L.length === 1
            ? SET[L[0]]
            : ["Slags", ...new Set(L.flatMap((i) => SET[i]).filter((h) => h !== "Slags"))]),
    ];
    if (S.org) H.unshift(OCOL);
    if (S.place) H.unshift(PCOL);
    const I = [...new Set(H)].map((h) => A.cols.findIndex((c) => c.h === h)).filter((i) => i >= 0);
    S.cols = new Set(I);
    S.ord = I;
    const [h, d] = SRT[all ? "" : L.length === 1 ? L[0] : ""];
    S.sort = A.cols.findIndex((c) => c.h === h);
    S.desc = !!d;
  } else {
    const F = fresh();
    S.cols = F.cols;
    S.ord = null;
    if (L.length === 1 && A.kinds[L[0]][0] === "Tjeneste") {
      const I = ["Område", "Hvem gir den", "Utfører", "Klage til", "Tilsyn", "Viktigste lov", "Hvem er den for"]
        .map((h) => A.cols.findIndex((c) => c.h === h))
        .filter((i) => i >= 0);
      S.cols = new Set(I);
      S.ord = I;
    }
    S.sort = F.sort;
    S.desc = F.desc;
    if (hasSol() && isSol()) solCols();
  }
  shown = 60;
  $("rows").scrollTop = $("rows").scrollLeft = 0;
  apply();
  if (playing) {
    table();
    count();
  }
  aspBar();
  layout();
  keep();
}
const PLUR = {
  Lov: "Lover",
  Forskrift: "Forskrifter",
  Veiledning: "Veiledere",
  Tjeneste: "Tjenester",
  Skjema: "Skjemaer",
  Løsning: "Løsninger",
  Penger: "Penger",
  Budsjettkapittel: "Penger",
};
function kindChips(b) {
  b.className = "mk";
  const N = A.kinds.map(() => 0),
    any = { role: "kind" },
    pair = hasSol(); // the forms are a class of solutions, and stand under them
  if (!isSol() && S.cf?.[SOLH]) delete S.cf[SOLH];
  for (const r of A.rows) if (through(r, any)) for (const k of r.kk || [r.kind]) if (N[k] != null) N[k]++;
  const all = A.kinds.every((_, i) => S.kinds.has(i)),
    on = (i) => !all && S.kinds.has(i),
    go = (k) => (A.alt ? kindCols(k, ASET, ASRT) : kindCols(k)),
    tog = (i) => {
      if (all) return go(pair && i === 5 ? [4, 5] : i);
      const L = [...S.kinds],
        mine = pair && i === 5 ? [4, 5] : [i],
        Q = on(i) ? L.filter((x) => !mine.includes(x)) : [...new Set([...L, ...mine])];
      go(!Q.length || Q.length === A.kinds.length ? "" : Q);
    };
  b.replaceChildren(
    el("button", { type: "button", class: "chip", "aria-pressed": all, style: "--c:var(--accent)", onclick: () => go("") }, "Alt"),
    ...A.kinds
      .map((k, i) =>
        pair && i === 4
          ? null
          : N[i] || on(i)
            ? el(
                "button",
                {
                  type: "button",
                  class: "chip",
                  "aria-pressed": on(i),
                  style: "--c:var(--" + k[1] + ")",
                  title:
                    { 7: "Feil KI har funnet i reglene", 8: "Vedtatte endringer, lovforslag og nye EU-regler" }[A.alt ? i : -1] || null,
                  onclick: () => tog(i),
                },
                (A.alt ? AK[i][2] : PLUR[k[0]] || k[0]) + " ",
                el("small", {}, nf(pair && i === 5 ? N[4] + N[5] : N[i])),
              )
            : null,
      )
      .filter(Boolean),
  );
}
const ALTW = () => {
  const k = vis[0]?.kind;
  return k === 3
    ? "Flaten er hvor mange regler som styrer tjenesten."
    : k === 4
      ? "Flaten er timer i året for dem som fyller ut."
      : k < 3
        ? "Flaten er hvor mye som bygger på den."
        : "Alle er like store her.";
};
function altChips(b) {
  b.className = "mk";
  b.replaceChildren(
    el("button", { type: "button", class: "chip", "aria-pressed": "true", style: "--c:var(--accent)" }, (PARTI[A.id] || [A.name])[0]),
    ...AK.map((k, i) =>
      PARTI[A.id]?.[0] === k[2] || i === 4
        ? null
        : el(
            "button",
            {
              type: "button",
              class: "chip",
              "aria-pressed": "false",
              style: "--c:var(--" + k[1] + ")",
              title: "Se hver rad som hører til filteret",
              onclick: () => goAlt(i === 5 ? [4, 5] : i),
            },
            k[2],
          ),
    ).filter(Boolean),
  );
}
/* ---- Bills before Stortinget, among the changes. Each is a line from the day it was put forward to its next deadline. ---- */
const BSTEP = {
    Lovforslag: "Lagt fram",
    Komitebehandling: "I komité",
    Stortinget: "Til debatt",
    "Innstilling avgitt": "Ferdig i komiteen, venter på salen",
  },
  // The dated events by Stortinget's codes, for every place that names them. One that is not here is called by its step.
  EV = {
    FREMSATT: "Lagt fram",
    FREMMET: "Lagt fram",
    REFS: "Referert i Stortinget",
    SENDT: "Sendt til komité",
    HOERFRIST: "Frist for å bli hørt",
    HOER: "Høring i komiteen",
    AVGFRIST: "Komiteen skal være ferdig",
    PLBEHS: "Behandles i salen",
    AVGITT: "Innstilling avgitt",
    BEH1LOV: "Behandling i salen",
    VOTLOV1: "Avstemning i salen",
  },
  billN = (n) => {
    if (EN && asShown(n) !== n) return asShown(n).replace(/ and consent to approval of .*$/, "");
    const k = n.replace(/\s+/g, " ").trim(),
      m = /^Representantforslag .*? og [^,]*? om (.*)$/.exec(k) || /^Representantforslag .*? om (.*)$/.exec(k),
      t = (m ? m[1] : k).replace(/ og samtykke til godkjenning av .*$/, "");
    return t.charAt(0).toUpperCase() + t.slice(1);
  };
function addBills() {
  const Z = surf("stortinget"),
    E = surf("lovendringer"),
    nz = (x) => x.replace(/\s+/g, " ").trim(),
    by = new Map(Z.rows.map((r, k) => [nz(r.name), [r, k]])),
    laws = laws0()
      .filter((i) => !isAmend(i))
      .map((i) => [i, lawN2(DATA.docs[i][0]).toLowerCase()])
      .filter((x) => x[1].length > 7 && (/(loven|lova)$/.test(x[1]) || /^lov om .{8}/.test(x[1])));
  // What Stortinget has voted on can no longer be influenced. The list of all bills keeps its order: win.json is read by place in it.
  E.rows = E.rows.filter((r) => !(r.wait && r.kind === 3 && by.get(nz(r.name))?.[0].done));
  for (const r of E.rows) {
    if (!r.wait || r.kind !== 3) continue;
    const h = by.get(nz(r.name));
    if (!h) continue;
    const [o, k] = h,
      t = " " + nz(r.name).toLowerCase() + " ";
    r.bill = o;
    r.spec = { t: "bill", k };
    const named = laws
      .filter(([, w]) => {
        const i = t.indexOf(w);
        return i > 0 && !/[a-zæøå-]/.test(t[i - 1]) && !/[a-zæøå]/.test(t[i + w.length] || " ");
      })
      .map((x) => x[0]);
    r.base = [...new Set([...r.base, ...named])]; // the build knows some laws by other names
    r.dep = r.base.length ? DATA.docs[r.base[0]][2] : -1;
    r.what = "Lovforslag: " + (BSTEP[o.st] || o.st).toLowerCase();
    r.links = o.links;
    r.ref = o.ref;
    r.komite = o.komite; // searched too (tilstand.js)
    r.due = o.next ? o.next[1] : null;
    r.hits = r.due != null ? [r.due] : [];
  }
  const G = "Lover",
    ev = (r) => r.bill?.next,
    wh = (e) => EV[e[0]] || e[2];
  E.cols.push(
    { h: "Steg i Stortinget", g: G, off: 1, sv: 1, t: "cat", wd: 150, v: (r) => (r.bill ? BSTEP[r.bill.st] || r.bill.st : "–") },
    {
      h: "Det neste som skjer",
      g: G,
      off: 1,
      sv: 1,
      t: "cat",
      wd: 190,
      v: (r) => (r.bill ? (ev(r) ? wh(ev(r)) : "Ingen dato satt") : "–"),
    },
    {
      h: "Neste dato",
      g: G,
      off: 1,
      n: 1,
      sv: 1,
      t: "day",
      wd: 130,
      v: (r) => r.due ?? null,
      f: (r) => (r.due == null ? "–" : say(r.due)),
    },
    {
      h: "Endrer",
      g: G,
      off: 1,
      sv: 1,
      t: "text",
      pr: 1,
      wd: 220,
      tip: "Lovene som er nevnt i tittelen på forslaget. Funnet av et program.",
      v: (r) => (r.bill ? r.base.map((i) => lawN2(DATA.docs[i][0])).join(", ") || "Ikke funnet av programmet" : "–"),
    },
    {
      h: "Kan angå kommuner",
      g: "Demografi",
      off: 1,
      sv: 1,
      t: "cat",
      pr: 1,
      wd: 140,
      tip: "Et program har funnet ord om kommuner i forslaget.",
      v: (r) => (r.bill ? (r.bill.kom ? "Ja" : "–") : "–"),
    },
    {
      h: "Fremmet av",
      g: G,
      off: 1,
      sv: 1,
      t: "cat",
      wd: 170,
      v: (r) => (r.bill ? (r.bill.kind ? "Stortingsrepresentanter" : "Regjeringen") : "–"),
    },
    { h: "Komité", g: G, off: 1, sv: 1, t: "cat", wd: 200, v: (r) => (r.bill ? Z.cols.find((c) => c.h === "Komité").v(r.bill) : "–") },
    { h: "Nummer i Stortinget", g: G, off: 1, sv: 1, t: "text", wd: 190, v: (r) => (r.bill ? r.bill.ref : "–") },
  );
  const kp = E.kpis,
    fc = E.facts,
    ls = E.lists;
  E.kpis = (rows, q) => (S.kinds.size === 1 && S.kinds.has(3) ? Z.kpis(rows.filter((r) => r.bill).map((r) => r.bill)) : kp(rows, q));
  E.facts = (r) => (r.bill ? Z.facts(r.bill) : fc(r));
  E.lists = (r) => (r.bill ? [["Lover den nevner", r.base.map((i) => surf("tvillingen").rows[i])]] : ls(r));
  E.src += " Stortingets åpne data.";
  for (const a of Z.actions) E.actions.push({ ...a, id: "b-" + a.id, rows: (r) => !!r.bill && a.rows(r.bill) });
  E.views.push(["Lovforslag", "bills", ""]);
  QS.lovendringer.splice(1, 0, {
    id: "forslag",
    n: "Lovforslag",
    t: "Hvilke lovforslag kan du fortsatt påvirke?",
    who: "Folkevalgte, kommuner og organisasjoner",
    a: "Forslagene som ligger i Stortinget nå, med neste frist. Etter høringen er det vanskeligere å bli hørt.",
    view: "Lovforslag",
    kinds: ["Forslag i Stortinget"],
    get span() {
      return [iso(TODAY), iso(TODAY + 184)];
    },
    sort: "Neste dato",
    asc: 1,
    cols: ["Steg i Stortinget", "Det neste som skjer", "Neste dato", "Endrer", "Kan angå kommuner", "Komité", "Fremmet av", "Departement"],
    act: ["b-horing", "b-snart", "b-kom"],
    too: hearingsToo,
  });
  QI.lovendringer.forslag = ["Forslag", "org"];
  const n = NAV.find((n) => n[0] === "Lovverk")[1];
  n.splice(n.indexOf("stortinget"), 1);
  if (store.last?.Lovverk === "stortinget") delete store.last.Lovverk;
}
/* The picture of them: one line each, today as a line down through all */
function drawBills() {
  let L = surf("lovendringer")
      .rows.filter((r) => r.bill && (!vis.some((v) => v.bill) || vis.includes(r)))
      .sort((a, b) => (a.due ?? 1e9) - (b.due ?? 1e9) || a.bill.ev[0][1] - b.bill.ev[0][1]),
    sm = W < 700,
    all = L.length;
  if (sm) L = L.filter((r) => r.due != null).slice(0, 12);
  const x0 = sm ? 14 : Math.min(470, W * 0.36),
    x1 = W - (sm ? 14 : 205),
    top = sm ? 128 : 96,
    rh = Math.min(sm ? 46 : 42, (H - top - 34) / Math.max(1, L.length)),
    d0 = Math.min(...L.flatMap((r) => r.bill.ev.map((e) => e[1])), TODAY - 60),
    d1 = Math.max(...L.flatMap((r) => r.bill.ev.map((e) => e[1])), TODAY + 60) + 6,
    X = (d) => x0 + ((d - d0) / (d1 - d0)) * (x1 - x0),
    end = top + rh * L.length;
  $("say").replaceChildren(
    el("b", {}, nf(all) + " lovforslag i Stortinget"),
    nf(L.filter((r) => r.due != null).length) +
      " har en dato foran seg. Den tykke delen er tiden som er igjen." +
      (sm && L.length < all ? " Resten står i tabellen." : ""),
  );
  for (let d = new Date(T0 + d0 * 864e5), y = d.getUTCFullYear(), m = d.getUTCMonth() + 1; ; m++) {
    const t = num(new Date(Date.UTC(y, m, 1)).toISOString().slice(0, 10));
    if (t > d1) break;
    const q = new Date(T0 + t * 864e5);
    g.fillStyle = C.line;
    g.globalAlpha = 0.6;
    g.fillRect(X(t), top - 4, 1, end - top + 8);
    g.globalAlpha = 1;
    write(M[q.getUTCMonth()].slice(0, 3) + (q.getUTCMonth() === 0 ? " " + q.getUTCFullYear() : ""), X(t) + 4, end + 20, {
      z: 12,
      soft: 1,
    });
  }
  L.forEach((r, i) => {
    const o = r.bill,
      y = top + rh * (i + 0.5) + (sm ? 6 : 0),
      c = o.kind ? C.svc : C.law,
      on = sel === r || hot === r,
      a = X(o.ev[0][1]),
      b = r.due != null ? X(o.ev.at(-1)[1]) : X(TODAY);
    if (on) {
      g.fillStyle = rgba(C.accent, 0.14);
      g.fillRect(6, y - rh / 2 - (sm ? 6 : 0), W - 12, rh);
    }
    g.lineCap = "round";
    g.strokeStyle = rgba(c, 0.45);
    g.lineWidth = 2;
    g.beginPath();
    g.moveTo(a, y);
    g.lineTo(Math.min(b, X(TODAY)), y);
    g.stroke();
    if (r.due != null) {
      g.strokeStyle = c;
      g.lineWidth = 5;
      g.beginPath();
      g.moveTo(X(TODAY), y);
      g.lineTo(b, y);
      g.stroke();
    }
    g.lineCap = "butt";
    parSign(a, y, 14, c);
    for (const e of o.ev) {
      if (e[1] < TODAY || e === o.ev[0]) continue;
      const x = X(e[1]);
      g.fillStyle = e[0].startsWith("HOER") ? C.guide : C.stage;
      g.strokeStyle = e[0].startsWith("HOER") ? C.guide : c;
      g.lineWidth = 2;
      g.beginPath();
      g.arc(x, y, 5, 0, 7);
      g.fill();
      g.stroke();
    }
    const w =
      r.due != null
        ? (o.ev.at(-1)[1] > r.due ? "Neste: " + (EV[o.next[0]] || "").toLowerCase() : EV[o.next[0]] || "") +
          " " +
          say(r.due)
            .replace(/ \d{4}$/, "")
            .replace(/ \(.*/, "")
        : "Ingen dato satt";
    if (sm)
      (write(billN(r.name), 14, y - 9, { z: 12, b: on, w: W - 96 }),
        write(say(r.due).replace(/ \d{4}$/, ""), W - 14, y - 9, { z: 12, al: "right", soft: 1 }));
    else write(billN(r.name), x0 - 16, y + 4.5, { al: "right", z: rh > 26 ? 13 : 12, b: on, w: x0 - 30 });
    const lx = (r.due != null ? b : X(TODAY)) + 12;
    if (!sm) {
      g.font = "400 12px system-ui,sans-serif";
      const tw = g.measureText(asShown(w)).width;
      write(w, Math.min(lx, W - tw - 6), y + 4.5, { z: 12, soft: r.due == null, halo: C.stage });
    }
    hitsX.push([6, y - rh / 2 - (sm ? 6 : 0), W - 12, rh, r]);
  });
  const tx = X(TODAY);
  g.fillStyle = C.ink;
  g.globalAlpha = 0.75;
  g.fillRect(tx, top - 6, 1.5, end - top + 10);
  g.globalAlpha = 1;
  write("I dag", tx, top - 11, { al: "center", z: 12, b: 1, halo: C.stage });
  if (!sm) {
    const key = [
        ["Fra regjeringen", C.law],
        ["Fra representanter", C.svc],
        ["Høring", C.guide],
      ],
      wide = (w) => ((g.font = "400 12px system-ui,sans-serif"), g.measureText(asShown(w)).width + 34);
    let x = W - ($("views").offsetWidth || 170) - 20 - key.reduce((n, [w]) => n + wide(w), 0);
    if (x > $("say").offsetLeft + $("say").offsetWidth + 16)
      for (const [w, c] of key) {
        g.fillStyle = c;
        g.beginPath();
        g.arc(x, 30, 5, 0, 7);
        g.fill();
        write(w, x + 10, 34.5, { z: 12, soft: 1 });
        x += wide(w);
      }
  }
}
/* ---- About the project, the data, how to contribute and who to write to, in one window. And the reader's report. ---- */
const REPO2 = "https://github.com/yazzamanz/opengovernancelab",
  LINKIN = "https://www.linkedin.com/in/danielsenconsulting",
  OMAIL = "DanielsenDigital@gmail.com",
  LIVE = "https://forvaltningstvilling.no";
const SRC2 = [
  [
    "Lovdata",
    "https://lovdata.no/",
    "Gjeldende lover og sentrale forskrifter, fra de åpne filene, og lokale forskrifter i Norsk Lovtidend",
  ],
  ["Stortinget", "https://data.stortinget.no/", "Lovforslag, vedtak og statsbudsjettet"],
  ["regjeringen.no", "https://www.regjeringen.no/", "Rundskriv og veiledning"],
  ["EUR-Lex", "https://eur-lex.europa.eu/", () => "EU-regler fra " + euFrom() + " til nå"],
  ["SSB", "https://www.ssb.no/statbank", "Folketall, framskrivinger, kommunenes økonomi og tjenester"],
  ["DFØ", "https://statsregnskapet.dfo.no/", "Statsbudsjettet i tidligere år, slik Stortinget vedtok det"],
  ["Brønnøysundregistrene", "https://data.brreg.no/", "Skjemaer og timer i året, fra Oppgaveregisteret"],
  ["Kartverket og Geonorge", "https://www.geonorge.no/", "Kart, grenser og grunnkretser"],
  ["NVE", "https://www.nve.no/", "Flom, skred, kvikkleire og kraft"],
  ["Energy-Charts", "https://www.energy-charts.info/", "Målt strøm til og fra utlandet, samlet av Fraunhofer ISE fra ENTSO-E"],
  ["Statnett", "https://www.statnett.no/", "Målt strøm til og fra utlandet når Energy-Charts ikke svarer"],
  ["DSB", "https://www.dsb.no/", "Brannstasjoner, tilfluktsrom og kommunenes svar om beredskap"],
  ["Utdanningsdirektoratet", "https://www.udir.no/", "Skoler og barnehager"],
  ["Helsedirektoratet", "https://statistikk.fhi.no/nokkel", "Folkehelse i kommunene, fra Folkehelsestatistikk"],
];
const OMT = [
  ["prosjekt", "Prosjektet"],
  ["data", "Dataene"],
  ["personvern", "Personvern"],
  ["verktoy", "Verktøy"],
  ["bidra", "Bidra"],
  ["kontakt", "Kontakt"],
];
