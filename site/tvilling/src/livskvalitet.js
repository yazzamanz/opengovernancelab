/* ---- The quality of life. SSB asks grown-ups each year how content they are with the sides of their lives (qol.json). Here the sides stand against the parts of life and
   against what one stands in, and each square leads on: to the life events that may lie behind, the rules they meet, and the money those rules steer in the state's budget.
   The figures are SSB's. That an event has to do with a side of life is AI's reading, and says nothing of what causes what. ---- */
let QOL = null;
const isLkv = () => A?.views[S.view]?.[1] === "qol",
  /* A side of life: [what SSB asks about, how it is said of a group, the life events AI ties to it] */
  LKS = {
    liv: ["Livet alt i alt", "er lite fornøyd med livet", ["psyk", "gjeld", "narmest", "vold", "ledig", "alene"]],
    pen: [
      "Økonomien",
      "er lite fornøyd med økonomien",
      ["gjeld", "ledig", "mister", "brudd", "tohjem", "ufor", "pensjon", "studier", "bolig"],
    ],
    fys: ["Fysisk helse", "er lite fornøyd med den fysiske helsen", ["syk", "hjelpem", "skade", "ufor", "hjelp", "sykehjem"]],
    psy: ["Psykisk helse", "er lite fornøyd med den psykiske helsen", ["psyk", "vold", "narmest", "brudd", "vern", "dod"]],
    fri: ["Fritiden", "er lite fornøyd med fritiden", ["parorende", "syktbarn", "barn", "hjelpem", "lag", "bhg"]],
    ven: ["Vennene", "er lite fornøyd med forholdet til venner", ["lag", "ny", "ut", "hjelpem", "alene"]],
    ens: ["Ensomhet", "er mye plaget av ensomhet", ["alene", "psyk", "ny", "brudd", "hjelp", "ut"]],
    sted: ["Stedet man bor", "er lite fornøyd med stedet de bor", ["mister", "bolig", "ut", "bygge", "hjelpem"]],
    men: ["Mening", "opplever lite mening", ["jobb", "voksen", "ledig", "ufor", "lag", "pensjon"]],
    mes: ["Mestring", "opplever lite mestring", ["hjelpem", "psyk", "ufor", "hjelp", "klage", "voksen"]],
    opt: ["Tro på framtiden", "har lite tro på framtiden", ["gjeld", "ufor", "psyk", "ledig", "narmest"]],
  },
  /* Whom SSB asks: [as a heading, as a subject, from age, to age or the events of the group, the person who stands there] */
  LKG = {
    "a18-24": ["18–24 år", "de som er 18–24 år", 18, 24, 2],
    "a25-44": ["25–44 år", "de som er 25–44 år", 25, 44, 3],
    "a45-66": ["45–66 år", "de som er 45–66 år", 45, 66, 4],
    "a67-79": ["67–79 år", "de som er 67–79 år", 67, 79, 5],
    "a80+": ["80 år +", "de som er 80 år eller eldre", 80, 105, 6],
    job: ["I jobb", "dem som er i jobb", ["jobb", "firma", "skade", "parorende", "barn"]],
    stu: ["Student", "studentene", ["studier", "ut", "psyk"]],
    led: ["Uten jobb", "de arbeidsledige", ["ledig", "gjeld", "voksen", "mister"]],
    ufo: ["Ufør", "de uføre", ["ufor", "hjelpem", "gjeld", "syk"]],
    pen: ["Pensjonist", "pensjonistene", ["pensjon", "alene", "hjelp", "hjelpem"]],
    syk: ["Syk lenge", "dem med langvarige helseproblemer", ["syk", "ufor", "hjelpem", "psyk"]],
    psy: ["Psykiske plager", "dem med symptomer på psykiske plager", ["psyk", "vold", "narmest", "gjeld"]],
    ale: ["Enslig", "de enslige uten barn", ["alene", "brudd", "bolig"]],
    for: ["Enslig forsørger", "de enslige forsørgerne", ["brudd", "tohjem", "gjeld", "bhg"]],
    bar: ["Par med barn", "dem som bor med partner og barn", ["barn", "bhg", "syktbarn", "parorende"]],
    inn: ["Innvandrer", "innvandrerne", ["ny", "ledig", "voksen", "jobb"]],
  },
  /* The group SSB asks that is nearest to those in an event */
  LKE = {
    ledig: "led",
    ufor: "ufo",
    pensjon: "pen",
    studier: "stu",
    syk: "syk",
    psyk: "psy",
    ny: "inn",
    alene: "ale",
    tohjem: "for",
    brudd: "for",
    barn: "bar",
    bhg: "bar",
  },
  LKT = { a: 0, job: 1, stu: 1, led: 1, ufo: 1, pen: 1, syk: 2, psy: 2, inn: 3, ale: 4, for: 4, bar: 4 },
  lkUrl = (g, s) =>
    "https://www.ssb.no/statbank/table/" + QOL.tables[LKT[g[0] === "a" ? "a" : g]][s === "ens" ? 2 : /^(men|mes|opt)$/.test(s) ? 1 : 0],
  lkRow = (g, s) => QOL?.l[s]?.[g] || [],
  lkNow = (g, s) => lkRow(g, s).at(-1) ?? null,
  lkYear = () => QOL.years.at(-1),
  LKA =
    "https://www.ssb.no/sosiale-forhold-og-kriminalitet/levekar/statistikk/livskvalitet/artikler-om-livskvalitet/hvor-fornoyde-er-vi-med-livet-i-norge",
  HOWQ =
    "KI har koblet livshendelsene til sidene ved livet og til gruppene. Tallene er SSBs. At to ting henger sammen, betyr ikke at det ene er årsaken til det andre.";
/* The events that have to do with both the side and the group come first, then those of the side at the age */
function lkEvents(g, s) {
  const G = LKG[g],
    at = (id) => LIV.findIndex((e) => e.id === id),
    fits = (id) => {
      if (Array.isArray(G[2])) return G[2].includes(id);
      return phasesOf(LIV[at(id)]).some((p) => SEG[p][2] <= G[3] && SEG[p][3] >= G[2]);
    },
    L = LKS[s][2].filter(fits);
  return [...new Set([...L, ...(Array.isArray(G[2]) ? G[2].slice(0, 2) : [])])].map(at).filter((i) => i >= 0);
}
/* The rules behind them, those with money in the budget first */
function lkRules(I) {
  const n = new Map();
  for (const i of I) for (const d of evFlow(i).law) if (DATA.docs[d][1] < 2) n.set(d, (n.get(d) || 0) + 1);
  const kr = (d) => DATA.pay[d]?.[0][1] || 0;
  return [...n].map(([d, m]) => [d, m, kr(d)]).sort((a, b) => b[2] - a[2] || b[1] - a[1]);
}
/* From dark to light by how many there are: the figure stands in every square, so the colour is never alone */
const LKC = [
    [27, 52, 98],
    [104, 60, 140],
    [214, 84, 112],
    [255, 184, 92],
  ],
  lkCol = (v) => {
    const t = clamp((v - 5) / 70, 0, 1) * (LKC.length - 1),
      k = Math.min(LKC.length - 2, Math.floor(t));
    return "rgb(" + LKC[k].map((x, n) => Math.round(x + (LKC[k + 1][n] - x) * (t - k))).join() + ")";
  };
function lkSpark(R) {
  const Y = QOL.years,
    ns = "http://www.w3.org/2000/svg",
    s = document.createElementNS(ns, "svg"),
    P = R.map((v, i) => [10 + (i / (Y.length - 1)) * 280, v]).filter((p) => p[1] != null),
    hi = Math.max(...P.map((p) => p[1])),
    lo = Math.min(...P.map((p) => p[1])),
    y = (v) => 44 - ((v - lo) / (hi - lo || 1)) * 30,
    put = (t, o) => {
      const e = document.createElementNS(ns, t);
      for (const k in o) e.setAttribute(k, o[k]);
      s.append(e);
    };
  s.setAttribute("viewBox", "0 0 300 54");
  s.setAttribute("role", "img");
  s.setAttribute("aria-label", Y.map((q, i) => q + ": " + (R[i] == null ? "ikke tall" : nf(R[i]) + " %")).join(", "));
  put("polyline", { points: P.map(([x, v]) => x.toFixed(1) + "," + y(v).toFixed(1)).join(" ") });
  for (const [x, v] of [P[0], P.at(-1)]) put("circle", { cx: x, cy: y(v), r: 4 });
  return s;
}
/* SSB counts the answers for each question, and they differ by a few. The number we have is of the question about life as a whole. */
const LKN = "Svarte på spørsmålet om livet";
const lkSaid = (g, s) => nf(lkNow(g, s)) + " % av " + LKG[g][1] + " " + LKS[s][1];
/* For the card of an event or a person: how those who stand there have it, against everyone */
function lkSay(g) {
  if (!QOL || !g || lkNow(g, "liv") == null) return null;
  return el(
    "p",
    { class: "rl" },
    lkSaid(g, "liv") + ", mot " + nf(lkNow("a18+", "liv")) + " % av alle voksne. ",
    out(lkUrl(g, "liv"), "SSB, " + lkYear()),
  );
}
const lkOfAge = (a) => Object.keys(LKG).find((g) => g[0] === "a" && a >= LKG[g][2] && a <= LKG[g][3]);
/* What a square is about, reckoned once for the panel at the side and for the window */
function lkFacts(g, s) {
  const v = lkNow(g, s),
    R = lkRow(g, s),
    first = R.find((x) => x != null),
    I = lkEvents(g, s);
  return {
    v,
    R,
    I,
    L: lkRules(I),
    all: lkNow("a18+", s),
    since: [QOL.years[R.indexOf(first)], nf(first) + " %"],
  };
}
const lkOld = (g) =>
    g === "a80+"
      ? el(
          "p",
          {},
          "Få på 80 år og eldre svarer, og de som bor på sykehjem, blir ikke spurt. SSB sier at tallet ikke gjelder for alle eldre. ",
          out(LKA, "SSB forklarer"),
        )
      : null,
  lkCause = () => el("p", { class: "soft" }, "At to ting henger sammen, betyr ikke at det ene er årsaken til det andre."),
  lkKr = (kr) => (kr ? el("b", { class: "lkk" }, nf(kr, kr < 10 ? 1 : 0) + " mrd. kr") : null),
  lkLaw = (d) => ({ t: DATA.docs[d][1] < 2 ? "law" : "row", k: WK(0, DATA.docs[d]) }),
  lkBtn = (w, f) => el("button", { type: "button", class: "lnk2", onclick: f }, w),
  lkMoney = () => "Kronene er alt som deles ut etter loven i " + DATA.money.years.at(-1) + ", ikke bare til denne gruppen.";
/* The panel at the side, as for every other thing one can choose */
function lkSide({ g, s }) {
  const F = lkFacts(g, s),
    fact = (a, b) => el("li", {}, el("span", { class: "soft" }, a + ": "), b);
  return [
    el("div", { class: "aih" }, kib(HOWQ, LDAY), el("h2", {}, LKS[s][0] + ": " + low(LKG[g][0]))),
    el("p", {}, el("strong", {}, lkSaid(g, s) + ".")),
    lkSpark(F.R),
    el("ul", {}, fact("Alle voksne", nf(F.all) + " %"), fact(...F.since), fact(LKN, nf(QOL.n[g]))),
    lkOld(g),
    el(
      "div",
      { class: "acts" },
      el("button", { type: "button", class: "pri", onclick: () => openWin({ t: "qol", g, s }) }, "Se alle detaljer"),
    ),
    el("h3", {}, "Livshendelser som kan ligge bak (" + F.I.length + ")"),
    el(
      "ul",
      {},
      F.I.slice(0, 5).map((i) =>
        el(
          "li",
          {},
          lkBtn(LIV[i].w, () => choose(A.rows[i])),
        ),
      ),
    ),
    el("h3", {}, "Regler og penger i statsbudsjettet (" + F.L.length + ")"),
    el(
      "ul",
      { class: "lkl" },
      F.L.slice(0, 5).map(([d, , kr]) =>
        el(
          "li",
          {},
          lkBtn(lawN2(DATA.docs[d][0]), () => openWin(lkLaw(d))),
          lkKr(kr),
        ),
      ),
    ),
    el("p", { class: "soft" }, lkMoney()),
    lkCause(),
    el("div", { class: "acts" }, out(lkUrl(g, s), "SSB, " + lkYear())),
  ];
}
/* The window with everything */
function lkWin({ g, s }) {
  const F = lkFacts(g, s),
    all = lkRow("a18+", s),
    others = Object.keys(LKG)
      .map((k) => [k, lkNow(k, s)])
      .filter((x) => x[1] != null),
    close = (f) => () => {
      $("dlg").close();
      f();
    };
  return {
    type: "Livskvalitet",
    name: LKS[s][0] + ": " + low(LKG[g][0]),
    sub: lkSaid(g, s) + ".",
    ai: [0, HOWQ, LDAY],
    src: [lkUrl(g, s), "SSB, " + lkYear()],
    facts: [["Alle voksne", nf(F.all) + " %"], F.since, [LKN, nf(QOL.n[g])]],
    tabs: [
      [
        "tall",
        "Tallene",
        0,
        [
          lkOld(g),
          el("h3", {}, "År for år, i prosent"),
          el(
            "table",
            { class: "lky" },
            el(
              "thead",
              {},
              el(
                "tr",
                {},
                ["År", LKG[g][0], "Alle voksne"].map((w) => el("th", { scope: "col" }, w)),
              ),
            ),
            el(
              "tbody",
              {},
              QOL.years.map((y, k) =>
                el(
                  "tr",
                  {},
                  el("th", { scope: "row" }, y),
                  [F.R[k], all[k]].map((x) => el("td", {}, x == null ? "–" : nf(x))),
                ),
              ),
            ),
          ),
          el(
            "p",
            { class: "soft" },
            "SSB spør et utvalg av voksne over 18 år hvert år, og ikke alle svarer. En liten endring kan være tilfeldig.",
          ),
        ],
      ],
      [
        "andre",
        "Andre grupper",
        others.length,
        [
          el(
            "ul",
            { class: "lkl" },
            others.map(([k, v]) =>
              el(
                "li",
                { class: k === g ? "me" : "" },
                k === g ? el("b", {}, LKG[k][0]) : wbtn(LKG[k][0], { t: "qol", g: k, s }),
                el("b", {}, nf(v) + " %"),
              ),
            ),
          ),
        ],
      ],
      [
        "liv",
        "Livshendelser",
        F.I.length,
        [
          lkCause(),
          ...F.I.map((i) =>
            el(
              "section",
              { class: "card" },
              el("h3", {}, LIV[i].w),
              helpNow(LIV[i].id),
              el("p", {}, el("span", { class: "soft" }, "Det jeg trenger: "), LIV[i].b.join(". ") + "."),
              el("p", {}, el("span", { class: "soft" }, "Forslaget: "), fixAt(i)[0] + ". " + fixAt(i)[1]),
              el(
                "div",
                { class: "acts" },
                el("button", { type: "button", class: "btn", onclick: close(() => lifeGo("h" + i)) }, "Se i Livsreisen"),
                el(
                  "button",
                  { type: "button", class: "btn", onclick: close(() => (lifeGo("h" + i), setTimeout(() => protoOpen(i), 900))) },
                  "Prøv prototypen",
                ),
              ),
            ),
          ),
        ],
      ],
      [
        "regler",
        "Regler og penger",
        F.L.length,
        [
          el("p", { class: "soft" }, lkMoney()),
          el(
            "ul",
            { class: "lkl" },
            F.L.map(([d, , kr]) => el("li", {}, wbtn(lawN2(DATA.docs[d][0]), lkLaw(d)), lkKr(kr))),
          ),
        ],
      ],
    ],
  };
}
/* A square is chosen as everything else is: it opens in the panel at the side, and a second press closes it */
const lkAt = () => (osel?.k === "qol" ? osel.name : "");
function lkPick(g, s) {
  sel = null;
  pickLag({ k: "qol", name: g + "|" + s, g, s });
  // The table under shows the life events that may lie behind the square
  if (lkAt())
    pkSet(
      LKS[s][0] + ", " + low(LKG[g][0]),
      lkEvents(g, s).map((i) => A.rows.find((r) => r.liv === i)),
    );
  else pkOff();
}
function lkTable() {
  const cols = Object.keys(LKG),
    cell = (g, s) => {
      const v = lkNow(g, s),
        on = lkAt() === g + "|" + s;
      return el(
        "td",
        {},
        v == null
          ? el("span", { title: "SSB har ikke tall her" }, "–")
          : el(
              "button",
              {
                type: "button",
                "aria-pressed": on,
                "aria-label": lkSaid(g, s),
                style: "background:" + lkCol(v) + ";color:" + (v > 55 ? "#071226" : "#fff"),
                "data-c": g + "|" + s,
                onclick: () => lkPick(g, s),
              },
              nf(v),
            ),
      );
    };
  return el(
    "table",
    {},
    el(
      "caption",
      {},
      "Prosent som svarer 0 til 5 på en skala til 10, i " +
        lkYear() +
        ". For ensomhet: de som er ganske eller veldig mye plaget. Mestring måles på sin egen skala.",
    ),
    el(
      "thead",
      {},
      el(
        "tr",
        {},
        el("td", {}),
        el("th", { colspan: 5, scope: "colgroup" }, "Livsfase"),
        el("th", { colspan: cols.length - 5, scope: "colgroup" }, "Livssituasjon"),
      ),
      el(
        "tr",
        {},
        el("td", {}),
        cols.map((g) =>
          el(
            "th",
            { scope: "col" },
            LKG[g][4] != null && PERS[LKG[g][4]][1] >= LKG[g][2]
              ? el(
                  "button",
                  {
                    type: "button",
                    class: "lkf",
                    title: "Et tenkt menneske: " + PERS[LKG[g][4]].slice(0, 2).join(", ") + " år",
                    onclick: () => lifeGo("q" + LKG[g][4]),
                  },
                  el("i", { style: "--c:" + SEG[LKG[g][4]][4] }, PERS[LKG[g][4]][0][0]),
                )
              : null,
            el("span", {}, LKG[g][0]),
          ),
        ),
      ),
    ),
    el(
      "tbody",
      {},
      Object.keys(LKS).map((s) =>
        el(
          "tr",
          {},
          el("th", { scope: "row" }, LKS[s][0]),
          cols.map((g) => cell(g, s)),
        ),
      ),
    ),
  );
}
function lkFill() {
  $("lkv").replaceChildren(
    el(
      "div",
      { class: "lkt" },
      el(
        "div",
        { class: "lkh" },
        el("h3", {}, "Hvem har det vanskelig, og med hva?"),
        el(
          "button",
          { type: "button", class: "lkb", onclick: () => ($("full").click(), lkFill()) },
          $("app").matches(".full") ? "Avslutt fullskjerm" : "Fullskjerm",
        ),
      ),
      lkTable(),
      el(
        "p",
        { class: "sm" },
        "SSB spør voksne over 18 år hvert år. Barn og unge er ikke med, og ikke alle som blir spurt, svarer. Trykk på en rute for å se hva den henger sammen med. At to ting henger sammen, betyr ikke at det ene er årsaken til det andre.",
      ),
    ),
  );
}
/* It lies over the picture, as the journey does, and is made when it is first asked for */
function lkvDraw() {
  const on = isLkv() && !!QOL;
  let box = $("lkv");
  $("stage").classList.toggle("lk", on);
  if (!on && osel?.k === "qol") {
    osel = null;
    $("app").classList.toggle("nodet", !sel);
    $("app").classList.toggle("det", !!sel);
    detail();
  }
  if (!box && !on) return;
  if (!box) {
    box = el("section", { id: "lkv", "aria-label": "Livskvalitet" });
    $("stage").append(box);
  }
  if (on && box.childElementCount && box.dataset.at !== lkAt()) {
    box.dataset.at = lkAt();
    box.querySelectorAll("[data-c]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.c === lkAt()));
  }
  // The frame has a button of its own for the full screen, so the words here follow it
  const fs = on && box.querySelector(".lkb");
  if (fs) fs.textContent = $("app").matches(".full") ? "Avslutt fullskjerm" : "Fullskjerm";
  if (box.hidden === !on && box.childElementCount) return;
  box.hidden = !on;
  if (!on) return;
  graph().then(() => {
    if (!isLkv()) return;
    lkFill();
    // It opens with a square chosen, so that the panel shows what a press gives
    if (!sel && !osel && innerWidth > 1100) lkPick("led", "pen");
  });
}
