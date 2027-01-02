function navFill() {
  const n = navN(),
    p = $("navp"),
    kom = n === "Kommune",
    o = kom ? { ...flt(n), sted: pickL() } : flt(n),
    y = p.scrollTop,
    ys = [...p.querySelectorAll(".nfs>div")].map((d) => d.scrollTop),
    picks = kom ? pickC() : [],
    K = FG[n].filter((k) => (kom && k === "sted") || fltHas(k)),
    cnt = Object.values(o).reduce((m, v) => m + v.length, 0),
    rowsN = A.dept ? surf("departement").rows : A.rows,
    saved = (store.views || []).filter(
      (v) => NAV.find((q) => q[0] === n)[1].includes(v.i) || (v.i.startsWith("dep-") && n === "Forvaltningen"),
    );
  const list = (k) => {
      const m = new Map();
      for (const r of A.dept && k !== "dep" ? A.rows : rowsN) {
        if (!fltOk(r, k) || (A.ok && !A.ok(r))) continue;
        for (const v of fltV(r, k)) if (v) m.set(v, (m.get(v) || 0) + 1);
      }
      for (const v of o[k] || []) if (!m.has(v)) m.set(v, 0);
      const L = [...m].sort((a, b) => a[0].localeCompare(b[0], "nb")).filter(([v]) => !fq || bare(v).includes(fq));
      return L.length
        ? el(
            "fieldset",
            { class: "nfs" },
            el("legend", {}, FN[k]),
            el(
              "div",
              {},
              L.map(([v, c]) =>
                el(
                  "label",
                  {},
                  el("input", {
                    type: "checkbox",
                    checked: (o[k] || []).includes(v) ? "" : null,
                    "data-v": v,
                    onchange: (e) => {
                      setFlt(k, v, e.target.checked);
                      navFill();
                      [...p.querySelectorAll("input")].find((x) => x.dataset.v === v)?.focus({ preventScroll: true });
                    },
                  }),
                  el("span", {}, v),
                  (A.dept && k === "dep") || (A.id === "departement" && k === "dep") ? null : el("small", {}, nf(c)),
                ),
              ),
            ),
          )
        : null;
    },
    body3 = el("div", { class: K.length > 1 ? "nfg" : "" });
  body3.append(...K.map((k) => (k === "sted" ? stedTree(p) : list(k))).filter(Boolean));
  p.setAttribute("aria-label", "Filtrer " + n);
  p.replaceChildren(
    ...[
      el(
        "div",
        { class: "mh" },
        el("b", {}, "Filtrer " + n),
        cnt || filterW().length
          ? el(
              "button",
              {
                type: "button",
                class: "lnk2",
                onclick: () => {
                  clearAll();
                  if (A.dept) delete store.flt.Forvaltningen;
                  kom ? setPick([]) : fltDo();
                  navFill();
                },
              },
              "Fjern alle filtre",
            )
          : null,
      ),
      el(
        "p",
        { class: "soft" },
        n === "Forvaltningen"
          ? "Velg ett departement for å åpne siden, eller flere for å sammenligne."
          : kom
            ? "Åpne et fylke og velg én eller flere kommuner. Valget huskes i denne nettleseren."
            : "Gjelder alt under " + n + ". Huskes i denne nettleseren.",
      ),
      cnt
        ? el(
            "div",
            { class: "nch" },
            Object.entries(o).flatMap(([k, v]) =>
              v.map((x) =>
                el(
                  "button",
                  {
                    type: "button",
                    class: "chip2",
                    title: "Fjern",
                    onclick: () => {
                      const q = new Set(o[k]);
                      q.delete(x);
                      if (k === "sted") {
                        setPick([...q]);
                        return navFill();
                      }
                      const z = { ...flt(n), [k]: [...q] };
                      if (!q.size) delete z[k];
                      store.flt[n] = z;
                      if (!Object.keys(z).length) delete store.flt[n];
                      fltDo();
                      navFill();
                    },
                  },
                  k === "sted" ? pickW(x) : fW(k, x),
                  ico("x", 13),
                ),
              ),
            ),
          )
        : null,
      kom && A.id !== "min" && picks.length && picks.length <= MAXK
        ? el(
            "p",
            { class: "nk" },
            el(
              "button",
              {
                type: "button",
                class: "btn",
                onclick: () => pickQ.then(() => goItems("")),
              },
              picks.length === 1 ? "Åpne " + komName(picks[0]) : "Se alt for de " + nf(picks.length) + " kommunene",
            ),
          )
        : null,
      // Nothing to choose, nothing to search in
      K.length
        ? el("input", {
            type: "search",
            class: "f",
            id: "nfq",
            "aria-label": kom ? "Finn et fylke eller en kommune" : "Finn et område",
            placeholder: kom ? "Finn et fylke eller en kommune" : "Finn et område",
            value: fqW,
            oninput: (e) => {
              fqW = e.target.value; // as it is written, so that a space can be put between two words
              fq = bare(fqW.trim());
              const c = e.target.selectionStart;
              navFill();
              const i = $("nfq");
              i.focus();
              i.setSelectionRange(c, c);
            },
          })
        : null,
      body3.children.length
        ? body3
        : el("p", { class: "soft pad" }, K.length ? "Ingen områder passer." : "Denne siden har ingen områder å velge."),
      el(
        "div",
        { class: "nsv" },
        el("b", {}, "Lagrede visninger"),
        ...saved.map((v) =>
          el(
            "button",
            {
              type: "button",
              class: "lnk",
              onclick: () => {
                p.hidePopover();
                const { n: nm, w, ...q } = v;
                putView(q, nm, 1);
              },
            },
            v.n,
          ),
        ),
        saved.length ? null : el("span", { class: "soft" }, "Ingen ennå."),
        el(
          "button",
          {
            type: "button",
            class: "btn",
            onclick: () => {
              p.hidePopover();
              $("vwb").click();
              setTimeout(() => $("vname")?.focus(), 60);
            },
          },
          ico("mark", 16),
          "Lagre det du ser nå",
        ),
      ),
    ].filter(Boolean),
  );
  p.scrollTop = y;
  p.querySelectorAll(".nfs>div").forEach((d, i) => (d.scrollTop = ys[i] || 0));
}
const fltPills = () =>
  fltOn().map(([k, v]) =>
    el(
      "span",
      { class: "fp" },
      el(
        "button",
        {
          type: "button",
          onclick: () => {
            const b = $("top").querySelector("[aria-current]");
            navPop(b);
          },
        },
        el("b", {}, FN[k] + ": "),
        v.length > 2 ? fW(k, v[0]) + ", " + fW(k, v[1]) + " og " + (v.length - 2) + " til" : v.map((x) => fW(k, x)).join(", "),
      ),
      el(
        "button",
        {
          type: "button",
          "aria-label": "Fjern filteret på " + FN[k].toLowerCase(),
          onclick: () => {
            const n = navN(),
              o = { ...flt(n) };
            delete o[k];
            (store.flt ||= {})[n] = o;
            if (!Object.keys(o).length) delete store.flt[n];
            fltDo();
          },
        },
        ico("x", 14),
      ),
    ),
  );
/* ---- The width of every column, the names too, is the reader's to drag. What is left over stays empty at the right. ---- */
const nameW = () => S.w?.Navn || (innerWidth < 761 ? 150 : Math.round(clamp($("rows").clientWidth * 0.23, 230, 380)));
/* ---- More on the map: places people use, and the smallest areas SSB counts people in. And every figure we have for the kommuner can colour it. ---- */
const KR = {
    kold: [2, "80 år og eldre", [2, 4, 6, 10], 4],
    ksmall: [2, "0–5 år", [3, 5, 7, 10], 1],
    kskole: [2, "6–15 år", [8, 11, 14, 18], 2],
    kpop: [0, "Innbyggere", [100, 300, 600, 1000], 0],
  },
  KRF = {},
  UDIR = ["Utdanningsdirektoratet, via Geonorge", "https://www.geonorge.no/"],
  DSBK = ["DSB, via Geonorge", "https://www.geonorge.no/"],
  SSBG = ["SSB, tabell 04362. Grensene: Kartverket", "https://www.ssb.no/statbank/table/04362"];
const krV = (q, k) => (!q[2] ? null : k === "kpop" ? q[2][0] : q[2][0] < 30 ? null : (q[2][KR[k][3]] / q[2][0]) * 100),
  krSay = (k) => () => {
    const c = mapCode();
    return (
      (k === "kpop"
        ? "Hvor mange som bor i hver grunnkrets."
        : "Andelen av dem som bor i hver grunnkrets, som er " + KR[k][1].toLowerCase() + ".") +
      " Grunnkretser er de minste områdene SSB teller folk i." +
      (k === "kpop" ? "" : " Kretser med under 30 innbyggere har ikke farge.") +
      (c ? "" : " Velg en kommune for å se dem.")
    );
  },
  mapCode = () => {
    const r = gs();
    return r
      ? r.code.slice(0, 4)
      : store.lock || (A.id === "min" && A.codes?.every((c) => c.slice(0, 2) === A.codes[0].slice(0, 2)) ? A.codes[0] : "");
  };
// The layer of the smallest areas that colours the map now, and whether the hazards stand there without any colour of a figure under them
const krOn = () => Object.keys(KR).find((k) => S.over.has(k) && mapCode()),
  krName = (k) => ov(k)[1],
  hazOnly = () => S.haz && A.id === "min";
OVER.unshift(
  [
    "Steder folk bruker",
    [
      [
        "skole",
        "Skoler",
        UDIR,
        (L) => nf(L.length) + " skoler i landet. Sirklene er antall elever i grunnskolen. Videregående skoler har ikke elevtall i kilden.",
        [],
      ],
      [
        "bhg",
        "Barnehager",
        UDIR,
        (L) =>
          nf(L.length) +
          " barnehager i landet. Sirklene er antall barn. Familiebarnehager og barnehager som én person eier, vises uten navn og omtrent der de er.",
        [],
      ],
      ["brann", "Brannstasjoner", DSBK, (L) => nf(L.length) + " stasjoner i landet.", []],
      [
        "tilf",
        "Offentlige tilfluktsrom",
        DSBK,
        (L) => nf(L.length) + " rom med plass til " + nf(L.reduce((n, o) => n + (o.v || 0), 0)) + " personer til sammen.",
        [],
      ],
    ],
  ],
  [
    "Folk i nabolaget",
    Object.keys(KR).map((k) => [k, k === "kpop" ? "Innbyggere i nabolaget" : KR[k][1] + " i nabolaget", SSBG, krSay(k), []]),
  ],
);
lagOrder.unshift(...Object.keys(KR));
lagOrder.push("tilf", "brann", "bhg", "skole");
const overOn = (k, on) => {
  if (on && !ov(k)) return; // this build has no such layer
  if (on) {
    if (KR[k]) for (const q in KR) S.over.delete(q);
    S.over.add(k);
  } else S.over.delete(k);
  if (on && k === "grid" && ov("kabel") && !S.over.has("kabel")) S.over.add("kabel");
  if (on && (k === "grid" || k === "kabel"))
    setTimeout(
      () => mapTo(W < 700 ? [-800000, 5350000, 1120000, 7960000] : [W < 1000 ? -1100000 : -560000, 5720000, 1120000, 7980000]),
      60,
    );
  if (osel?.k === k) {
    osel = null;
    detail();
  }
  Object.assign(S, sets(S.over));
  lagLoad();
  lagMenu();
  frameTo();
  mapBar();
  if (far()) mapSay();
  keep();
  wake();
};
const KRP = {};
function kretsOf(f) {
  return (KRP[f] ||= (async () => {
    KRF[f] = "wait";
    try {
      const d = await getF("krets-" + f + ".json");
      KRF[f] = Object.entries(d).flatMap(([c, L]) =>
        L.map((q) => ({
          c,
          q,
          name: q[0],
          p: area(q[3]),
          b: span2(q[3]),
          facts: q[2]
            ? [
                ["Innbyggere", nf(q[2][0])],
                ["0–5 år", kp(q[2], 1)],
                ["6–15 år", kp(q[2], 2)],
                ["67 år og eldre", kp(q[2], 3)],
                ["80 år og eldre", kp(q[2], 4)],
                ["Grunnkrets", q[1]],
              ]
            : [["Innbyggere", "Ingen tall"]],
        })),
      );
    } catch {
      delete KRF[f];
      delete KRP[f];
    }
    if (A) wake();
    return KRF[f];
  })());
}
const kp = (v, i) => (v[0] ? nf(v[i]) + " (" + nf((v[i] / v[0]) * 100, 1) + " %)" : "0");
/* the fields for the reader's own kommune, coloured in five steps with limits set by hand (KR), so that a colour means the same in every kommune */
function krPaint(c, rect, k) {
  const code = mapCode();
  if (!code || !MAP) return;
  const f = code.slice(0, 2),
    L = KRF[f];
  if (!L) {
    kretsOf(f);
    return;
  }
  if (L === "wait") return;
  LAG[k] = { L };
  const by = (krPaint.by ||= {}),
    B = (by[f] ||= L.reduce((m, o) => ((m[o.c] ||= []).push(o), m), {})),
    br = KR[k][2],
    x0 = (rect[0] - c.x) / c.k,
    x1 = (rect[0] + rect[2] - c.x) / c.k,
    y1 = (c.y - rect[1]) / c.k,
    y0 = (c.y - rect[1] - rect[3]) / c.k;
  g.save();
  g.setTransform(DPR * c.k, 0, 0, -DPR * c.k, DPR * c.x, DPR * c.y);
  for (const kc in B) {
    const m = MAP.s["k" + kc];
    if (!m || m.b[2] < x0 || m.b[0] > x1 || m.b[3] < y0 || m.b[1] > y1) continue;
    g.save();
    g.clip(m.p, "evenodd");
    for (const o of B[kc]) {
      if (o.b[2] < x0 || o.b[0] > x1 || o.b[3] < y0 || o.b[1] > y1) continue;
      const v = krV(o.q, k);
      g.fillStyle = C[v == null ? "m0" : "m" + (1 + br.filter((b) => v >= b).length)];
      g.globalAlpha = kc === code || A.codes?.includes(kc) ? 0.92 : 0.45;
      g.fill(o.p, "evenodd");
      g.globalAlpha = 0.55;
      g.strokeStyle = C.panel;
      g.lineWidth = (c.k > 0.012 ? 1 : 0.5) / c.k;
      g.stroke(o.p);
    }
    g.restore();
  }
  g.restore();
  g.setTransform(DPR, 0, 0, DPR, 0, 0);
}
const krLegend = (k) => {
  const b = KR[k][2],
    u = k === "kpop" ? "" : " %";
  return [
    [C.m5, b[3] + u + " eller mer"],
    [C.m4, b[2] + " til " + b[3] + u],
    [C.m3, b[1] + " til " + b[2] + u],
    [C.m2, b[0] + " til " + b[1] + u],
    [C.m1, "Under " + b[0] + u],
    [C.m0, "Få eller ingen"],
  ];
};
/* The files for the four kinds of places */
const PT = {
  skole: (q, d) =>
    d(
      {
        v: q[4] || 0,
        r: q[4] ? Math.sqrt(q[4]) * 0.27 : 3,
        kom: q[3],
        facts: [
          ["Slags", q[8] ? "Videregående skole" : "Grunnskole, " + q[6].replace(/^(\d+)–\1$/, "$1") + ". trinn"],
          ["Elever", q[4] != null ? nf(q[4]) : "Ikke oppgitt"],
          ["Ansatte", q[5] != null ? nf(q[5]) : "Ikke oppgitt"],
          ["Eier", q[7] || "Ikke oppgitt"],
        ],
      },
      q,
    ),
  bhg: (q, d) =>
    d(
      {
        v: q[4] || 0,
        r: q[4] ? Math.sqrt(q[4]) * 0.36 : 2.4,
        kom: q[3],
        facts: [
          ["Slags", q[6]],
          ["Barn", q[4] != null ? nf(q[4]) : "Vises ikke"],
          ["Ansatte", q[5] != null ? nf(q[5]) : "Vises ikke"],
          ["Eier", q[7] || "Ikke oppgitt"],
        ],
      },
      q,
    ),
  brann: (q, d) =>
    d(
      {
        v: 1,
        r: 5,
        facts: [
          ["Brannvesen", q[3] || "Ikke oppgitt"],
          ["Slags", q[4] === "H" ? "Hovedstasjon" : "Lokal stasjon"],
        ],
      },
      q,
    ),
  tilf: (q, d) =>
    d({ v: q[3] || 0, r: q[3] ? Math.sqrt(q[3]) * 0.2 : 3, facts: [["Plasser", q[3] != null ? nf(q[3]) : "Ikke oppgitt"]] }, q),
};
/* Every figure for the kommuner, and three more for the bydeler, can be the colour of the map */
function moreMeas(b2) {
  const M = KS.meas,
    m = DATA.kom.m,
    add2 = (id, o, vals) => {
      m[id] = vals;
      const all = Object.values(vals)
        .flatMap(Object.values)
        .filter((v) => v != null)
        .sort((a, b) => a - b);
      if (!all.length) return;
      M.push({
        id,
        note: "",
        part: null,
        ...o,
        years: [...new Set(Object.values(vals).flatMap(Object.keys))].sort(),
        breaks: [1, 2, 3, 4].map((i) => all[Math.floor((all.length * i) / 5)]),
      });
    };
  KOM.fig.forEach((f, k) =>
    add2(
      "fig-" + f[0],
      {
        name: f[2],
        unit: f[5] || (/tusen/i.test(f[1] + f[2]) ? "" : /kr/.test(f[1]) || /kroner/i.test(f[2]) ? "kr" : ""),
        dec: f[6],
        src: ["SSB, tabell " + f[8], "https://www.ssb.no/statbank/table/" + f[8]],
        note: f[10] || "",
        part: "fig",
        level: "k",
      },
      Object.fromEntries(
        DATA.kom.rows
          .map((r, i) => [r[0], KOM.v[k][i]])
          .filter((x) => x[1] != null)
          .map(([c, v]) => [c, { [f[7]]: v }]),
      ),
    ),
  );
  if (b2?.years)
    ["Inntekt før skatt, den i midten", "Gjeld, den i midten", "Formue før gjeld, den i midten"].forEach((n, j) =>
      add2(
        "b-kr" + j,
        {
          name: n,
          unit: "kr",
          dec: 0,
          src: ["SSB, tabell 05854", "https://www.ssb.no/statbank/table/05854"],
          level: "b",
          note: "Bosatte fra 17 år. Halvparten har mer, halvparten mindre.",
        },
        Object.fromEntries(
          Object.entries(b2.of)
            .map(([c, v]) => [c.replace(/\D/g, ""), Object.fromEntries(v[j].map((x, y) => [b2.years[y], x]).filter((z) => z[1] != null))])
            .filter(([, o]) => Object.keys(o).length),
        ),
      ),
    );
}
/* What lies on the map, one press away */
const MQ = [
  ["skole", "Skoler"],
  ["bhg", "Barnehager"],
  ["brann", "Brannstasjoner"],
  ["tilf", "Tilfluktsrom"],
  ["kold", "80+ i nabolaget"],
  ["ksmall", "0–5 år i nabolaget"],
  ["kpop", "Folk i nabolaget"],
  ["flood", "Flom"],
  ["slide", "Skred"],
  ["clay", "Kvikkleire"],
  ["surge", "Stormflo"],
];
function mapBar() {
  const b = $("mapq"),
    on = far() && (A.id === "min" || A.id === "kommune") && !$("app").classList.contains("full");
  b.hidden = !on;
  if (!on) return;
  const pick = A.id === "min" ? A.rows.filter((r) => checked.has(r.id) && r.fid) : [],
    key = [A.id, [...S.over].sort(), S.gm, pick.map((r) => r.id)].join("|");
  if (b.dataset.k === key) return;
  b.dataset.k = key;
  b.replaceChildren(
    el(
      "div",
      { class: "mq", role: "group", "aria-label": "Legg på kartet" },
      MQ.map(([k, w]) =>
        el(
          "button",
          {
            type: "button",
            "aria-pressed": S.over.has(k),
            style: "--c:var(--" + (KR[k] ? "accent" : k) + ")",
            onclick: () => overOn(k, !S.over.has(k)),
          },
          el("i"),
          w,
        ),
      ),
      el("button", { type: "button", class: "mqm", onclick: () => $("lagb").click() }, "Mer …"),
    ),
    ...(pick.length
      ? [
          el(
            "div",
            { class: "mq", role: "group", "aria-label": "Fargen på kartet" },
            el("span", { class: "soft" }, "Farge:"),
            pick
              .slice(0, 8)
              .map((r) =>
                el(
                  "button",
                  { type: "button", "aria-pressed": S.gm === "fig-" + r.fid, style: "--c:var(--m4)", onclick: () => mapFig(r.fid) },
                  el("i"),
                  r.name,
                ),
              ),
          ),
        ]
      : []),
  );
}
function mapFig(id) {
  for (const q in KR) S.over.delete(q);
  S.gm = "fig-" + id;
  $("mapq").dataset.k = "";
  Object.assign(S, sets(S.over));
  layout();
  rail();
  mark();
  mapBar();
  wake();
}
const mapTo = (b) => {
  if (!MAP || !cam) return;
  const w = Math.max(b[2] - b[0], b[3] - b[1], 1400),
    mx = (b[0] + b[2]) / 2,
    my = (b[1] + b[3]) / 2;
  goal = fitCam([mx - w / 2, my - w / 2, mx + w / 2, my + w / 2]);
  if (calm) cam = { ...goal };
  wake();
};
/* A row that has a place on the map: the map goes there, and the place is marked */
function rowOnMap(r) {
  if (!far() || !r) return;
  if (r.pt) {
    overOnly(r.pt[0]);
    osel = { k: r.pt[0], x: r.pt[1], y: r.pt[2], name: r.name, q: 6 };
    mapTo([r.pt[1] - 900, r.pt[2] - 900, r.pt[1] + 900, r.pt[2] + 900]);
  } else if (r.krets) {
    if (!Object.keys(KR).some((k) => S.over.has(k))) overOn("kold", true);
    const o = (KRF[(r.code || store.lock).slice(0, 2)] || []).find?.((o) => o.q[1] === r.krets);
    if (o) {
      osel = { ...o, k: Object.keys(KR).find((k) => S.over.has(k)) };
      mapTo(o.b);
    }
  } else if (r.byd) {
    osel = null;
    const b = MAP?.s["b" + r.byd]?.b;
    if (b) mapTo(b);
    if (KS.measure().level !== "b") {
      for (const q in KR) S.over.delete(q);
      S.gm = "b-old";
      rail();
      layout();
      mapBar();
    }
  } else if (r.fid) mapFig(r.fid);
}
const overOnly = (k) => {
  if (!S.over.has(k)) overOn(k, true);
};
/* ---- Several kommuner or whole counties in one table of rows. What all of them share, services and laws, is one row; what each has of its own is a row for each. ---- */
const MAXK = 100,
  FOLKV = /^(desk|rooms|weave|land|calc|cross)$/,
  places = () => {
    const L = stedK();
    if (store.lock && !L.includes(store.lock)) L.unshift(store.lock);
    return L;
  },
  many = () => A?.id === "min" && A.codes,
  nameOf = (C) =>
    C.length < 4
      ? C.map(komName)
          .join(", ")
          .replace(/, ([^,]*)$/, " og $1")
      : komName(C[0]) + ", " + komName(C[1]) + " og " + (C.length - 2) + " til";
async function buildMany(C) {
  await getKm(C[0]);
  if (!KLINK)
    try {
      KLINK = await getF("kom-lenker.json");
    } catch {
      KLINK = {};
    }
  const P = await Promise.all(C.map(buildMin)),
    B = P[0],
    R = [],
    both = new Map(),
    // Saved Kommune filters match these values exactly.
    names = C.map((c) => firstKommuneName(komName(c)));
  P.forEach((p, k) =>
    p.rows.forEach((r) => {
      if (r.kind !== 1 && r.kind !== 3 && !r.bill) {
        R.push({ ...r, id: r.id + "@" + C[k], ks: [names[k]], code: C[k] });
        return;
      }
      const q = both.get(r.id),
        hit = r.kind === 1 ? /^Har/.test(r.here) : r.own > 0;
      if (q) {
        if (hit) q.at2.push(names[k]);
        q.own += r.own || 0;
      } else {
        const n = { ...r, ks: names, at2: hit ? [names[k]] : [], own: r.own || 0 };
        both.set(r.id, n);
        R.push(n);
      }
    }),
  );
  const read = C.filter((c) => svcOf(komAt(c))).length; // the kommuner whose pages we have read
  for (const r of both.values()) {
    if (r.bill) continue;
    const n = r.at2.length;
    r.here =
      r.kind === 1
        ? n
          ? "Funnet hos " + (n < 3 ? r.at2.join(" og ") : nf(n) + " av " + nf(C.length))
          : !read
            ? "Ikke lest"
            : read < C.length
              ? "Ikke funnet hos de " + nf(read) + " vi har lest"
              : "Ikke funnet"
        : r.own
          ? nf(r.own) + (r.own === 1 ? " egen forskrift" : " egne forskrifter")
          : "Gjelder alle";
    r.own = r.own || null;
    if (r.kind === 1) r.links = r.svc.links;
  }
  B.cols.splice(1, 0, {
    h: "Kommune",
    g: "Kommunen",
    multi: 1,
    star: 1,
    wd: 150,
    vs: (r) => r.ks,
    v: (r) => (r.ks.length === 1 ? r.ks[0] : "Alle"),
  });
  B.sort = B.cols.findIndex((q) => q.h === "Skiller seg ut");
  const M = DATA.kom.m,
    sum = (f) => C.reduce((n, c) => n + (f(c) || 0), 0),
    last = (o) => (o ? o[Object.keys(o).sort().pop()] : null),
    has = C.filter((c) => last(M.local[c]) != null).length,
    nk = (k) => R.reduce((n, r) => n + (r.kind === k ? 1 : 0), 0);
  return Object.assign(B, {
    codes: C,
    rows: R,
    noOwn: P.some((p) => p.noOwn),
    name: "I utvalget",
    title: nameOf(C),
    geo: B.geo.filter((k) => !k.startsWith("b-")),
    over: ["skole"],
    views: B.views.filter((v) => !FOLKV.test(v[1])),
    facts: (r) => [
      ["Kommune", r.ks.length === 1 ? r.ks[0] : "Alle"],
      ["Tema", r.temas.join(", ")],
      ["Hos kommunen", r.here],
    ],
    kpis: () => [
      [nf(C.length), C.length === 1 ? "kommune" : "kommuner", null, "law"],
      [nf(sum((c) => KS.rows.find((r) => r.id === "k" + c)?.people)), "innbyggere", null, "svc"],
      ...(has
        ? [[nf(sum((c) => last(M.local[c]))), "lokale forskrifter" + (has < C.length ? " i " + nf(has) + " av dem" : ""), null, "reg"]]
        : []),
      [nf(nk(1)), "tjenester kommuner gir", null, "in"],
      [nf(nk(5)), "skoler og barnehager", null, "guide"],
    ],
  });
}
async function putMany(C) {
  const k = C.join();
  if (minAt === k) return;
  const s = await buildMany(C),
    i = U.findIndex((u) => u.id === "min");
  if (i >= 0) U[i] = s;
  else U.push(s);
  minAt = k;
  NAV.find((n) => n[0] === "Kommune")[1].splice(0, 9, ...KOMN("min", "kommune"));
  minName();
}
function minName() {
  const m = surf("min")?.codes;
  PARTI.min = m ? ["Utvalg", "filter"] : ["Min kommune", "home"];
  PART.min = m ? "Alt i utvalget" : "Min kommune";
}
/* From the table of kommuner to the rows themselves. One kommune becomes the one the reader works with. */
let itemsN = 0;
async function goItems(k) {
  const C = places(),
    me = ++itemsN;
  if (!C.length) return;
  if (C.length > MAXK) return toast("Velg " + MAXK + " kommuner eller færre for å se alle radene.");
  $("aspb").classList.add("bsy");
  try {
    if (C.length === 1) {
      store.lock = C[0];
      {
        const o = { ...flt("Kommune") };
        delete o.sted;
        store.flt.Kommune = o;
        if (!Object.keys(o).length) delete store.flt.Kommune;
      }
      CTX = { ...CTX, place: C[0] };
      HOME = "k" + C[0];
      await putMin(C[0]);
      minName();
    } else {
      if (store.lock) {
        const o = flt("Kommune");
        o.sted = [...new Set([...(o.sted || []), ...(stedK().includes(store.lock) ? [] : ["k:" + store.lock])])];
        store.flt.Kommune = o;
        delete store.lock;
        CTX = { ...CTX };
        delete CTX.place;
        HOME = "";
      }
      await putMany(C);
    }
  } catch (e) {
    console.error(e);
    $("aspb").classList.remove("bsy");
    return toast("Radene kom ikke fram. Prøv igjen.");
  }
  $("aspb").classList.remove("bsy");
  if (me !== itemsN) return;
  (store.last ||= {}).Kommune = "min";
  if (location.hash !== "#min")
    await new Promise((r) => {
      addEventListener("hashchange", () => setTimeout(r, 0), { once: true });
      location.hash = "min";
    });
  else open("min");
  S.cf = {};
  S.q = "";
  S.only = "";
  const q = $("q");
  if (q) q.value = "";
  kindSet(k);
  layout();
}
function itemChips(b) {
  b.className = "mk";
  b.replaceChildren(
    el("button", { type: "button", class: "chip", "aria-pressed": "true", style: "--c:var(--accent)" }, "Kommuner"),
    ...MKP.map((w, i) =>
      el(
        "button",
        {
          type: "button",
          class: "chip",
          "aria-pressed": "false",
          style: "--c:var(--" + MKC[i] + ")",
          title: "Se hver rad for " + nameOf(places()),
          onclick: () => goItems(i),
        },
        w,
      ),
    ),
  );
}
/* When the choice of places changes while the rows are shown, the rows follow, and the menu stays open */
let navKeep = 0;
async function syncMany() {
  if (!many()) {
    if (A?.id === "kommune" && surf("min")?.codes && places().join() !== minAt) {
      await putMin("");
      minName();
      subRail();
    }
    return;
  }
  const C = places(),
    me = ++itemsN;
  if (C.join() === minAt) return;
  if (!C.length) {
    await putMin("");
    minName();
    delete store.last?.Kommune;
    location.hash = "kommune";
    return;
  }
  if (C.length > MAXK) return toast("Velg " + MAXK + " kommuner eller færre for å se alle radene.");
  try {
    await putMany(C);
  } catch (e) {
    console.error(e);
    return toast("Radene kom ikke fram. Prøv igjen.");
  }
  if (me !== itemsN || A.id !== "min") return;
  navKeep = 1;
  const k = [...checked];
  open("min");
  navKeep = 0;
  checked = new Set(k.filter((x) => A.rows.some((r) => r.id === x)));
  narrow();
}
const readyMin = async () => {
  if (store.lock || surf("min")) return;
  const C = places();
  if (C.length && C.length <= MAXK) await putMany(C);
};
/* ---- Everything the filter lets through, as rows: each law, regulation, service, form, sum of money and fault. The same table for Lovverk, Tjenester and Forvaltningen, each with its own filter. ---- */
const ALTN = { Lovverk: "alt-lov", Tjenester: "alt-tj", Forvaltningen: "alt-dep" },
  AK = [
    ["Lov", "law", "Lover"],
    ["Forskrift", "reg", "Forskrifter"],
    ["Veiledning", "guide", "Veiledere"],
    ["Tjeneste", "svc", "Tjenester"],
    ["Skjema", "form", "Skjemaer"],
    ["Løsning", "sol", "Løsninger"],
    ["Budsjettkapittel", "out", "Penger"],
    ["Feil i en regel", "slide", "Feil"],
    ["Endring på vei", "in", "På vei"],
  ],
  ASET = {
    "": ["Slags", "Kort fortalt", "Tema", "Departement", "Endres neste gang"],
    0: [
      "Departement",
      "Forskrifter",
      "Veiledere",
      "Tjenester",
      "Skjemaer",
      "Endres neste gang",
      "Sist endret",
      "Største brukergruppe",
      "EU-regler den viser til",
      "Ord",
    ],
    1: ["Departement", "Tjenester", "Skjemaer", "Endres neste gang", "Sist endret", "EU-regler den viser til", "Ord", "Nummer"],
    2: ["Kort fortalt", "Departement", "Tema", "Offentlige organer"],
    3: ["Område", "Hvem gir den", "Utfører", "Klage til", "Tilsyn", "Viktigste lov", "Endres neste gang", "Hvem er den for", "Hva den gir"],
    4: ["Timer i året", "Innsendinger i året", "Sendes inn", "Departement", "Offentlige organer"],
    5: ["Type løsning", "Status", "Hvem står bak", "Hva den er til", "Departement", "Timer i året"],
    6: ["Kroner i {Y}", "Kroner i {Y-1}", "Endring fra {Y-1}", "Departement"],
    7: ["Slags feil", "Hva er galt", "Bygger på regelen", "Departement", "Tema"],
    8: ["Hva skjer", "Dag", "Neste dato", "Endringen kom fra", "Endret av", "Paragrafer", "Hvor mange", "Departement", "Tema"],
  },
  ASRT = {
    "": ["Endres neste gang", 0],
    0: ["Forskrifter", 1],
    1: ["Endres neste gang", 0],
    2: ["Departement", 0],
    3: ["Endres neste gang", 0],
    4: ["Timer i året", 1],
    5: ["Type løsning", 0],
    6: ["Kroner i {Y}", 1],
    7: ["Departement", 0],
    8: ["Dag", 0],
  };
