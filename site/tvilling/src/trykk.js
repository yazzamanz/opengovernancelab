/* ---- Every press opens details, and nothing sends the reader away. Links out are always marked with an arrow. ---- */
let BUDL = null;
/* the first year of the EU rules we have read: the oldest one that waits */
const euFrom = () => yearOf(DATA.eu.reduce((m, e) => (e[2] != null && e[2] < m ? e[2] : m), TODAY));
const getBud = async () => (BUDL ||= await getF("budsjett.json")),
  mkr = (n) => (n >= 1000 || n <= -1000 ? nf(n / 1000, 1) + " mrd. kr" : nf(n, n < 10 ? 1 : 0) + " mill. kr"),
  mch = (a, b) => (a ? " (" + sg((b / a - 1) * 100, 1) + " %)" : " (nytt)"),
  SSBM = (r) =>
    r.side === "in"
      ? [
          ["SSB, tabell 07107: større inntektsposter i statsregnskapet", "https://www.ssb.no/statbank/table/07107"],
          ["SSB, tabell 10486: statsregnskapet etter hovedpost", "https://www.ssb.no/statbank/table/10486"],
        ]
      : [
          ["SSB, tabell 14669: offentlige utgifter etter formål", "https://www.ssb.no/statbank/table/14669"],
          ["SSB, tabell 10487: statsbudsjettet etter hovedpost", "https://www.ssb.no/statbank/table/10487"],
        ];
const chapRow = (c) => [
  el("span", {}, "Kapittel " + c[0] + ": " + c[1] + ". "),
  el("b", {}, mkr(c[3])),
  el(
    "span",
    { class: "soft" },
    c[2] ? bY(" i {Y}, ") + mkr(c[2]) + bY(" i {Y-1}") + (c[3] ? " (" + sg((c[3] / c[2] - 1) * 100, 1) + " %)" : "") : bY(" i {Y}, nytt"),
  ),
  " ",
  c[4] >= 0 ? out(BUDL.u[c[4]], "Vedtaket") : out("https://statsregnskapet.dfo.no/", "DFØ"),
];
const moneySrc = (r) =>
  el(
    "ul",
    { class: "wl" },
    el(
      "li",
      {},
      out(BUDL?.u.length ? BUDL.u[(BUDL.g[r.id]?.[0] || []).find((c) => c[4] >= 0)?.[4] ?? 0] : "https://www.stortinget.no/", "Stortinget"),
      el("span", { class: "soft" }, bY(" Budsjettet for {Y}, kapittel for kapittel")),
    ),
    el(
      "li",
      {},
      out("https://statsregnskapet.dfo.no/", "DFØ, statsregnskapet"),
      el("span", { class: "soft" }, bY(" Vedtatt budsjett, " + DATA.money.years[0] + " til {Y-1}")),
    ),
    SSBM(r).map(([w, u]) =>
      el(
        "li",
        {},
        out(u, w),
        el("span", { class: "soft" }, " Til sammenligning. SSB deler inn på en annen måte, så summene blir ikke like."),
      ),
    ),
  );
/* The amounts on a law are the posts of the state budget that AI has tied to it, not what the law costs (issue #1309). The columns say so in their tip,
   and the law's panel names each tie: the posts, the amounts, and the tie's own words on why, under the sign with the model and the day the ties carry in the data. */
const PAYTIP = "Penger i statsbudsjettet som KI har koblet til loven. Det er ikke alt loven koster. Det kommunene betaler selv, er ikke med.",
  krWords = (m) => (m >= 1000 ? nf(m / 1000, 1) + " milliarder kroner" : nf(m, m < 10 ? 1 : 0) + " millioner kroner"),
  paySaid = ([side, ch, title, posts, before, now]) =>
    bY("Statsbudsjettet {Y}: ") +
    krWords(now) +
    (side ? " inn fra " : " til ") +
    (posts.length === 1
      ? "én post, " + (posts[0][1] || "post " + posts[0][0])
      : posts.length
        ? nf(posts.length) + " poster: " + posts.map((p) => p[1] || "post " + p[0]).join(", ")
        : "hele kapitlet") +
    " (kapittel " +
    +ch +
    (title ? " " + title : "") +
    (posts.length ? ", post " + posts.map((p) => p[0]).join(", ") : "") +
    "). " +
    (before ? bY("I {Y-1}: ") + krWords(before) + "." : bY("Ingenting i {Y-1}.")),
  payTied = (t) => (t[3].length === 1 ? "KI har koblet posten til loven." : t[3].length ? "KI har koblet postene til loven." : "KI har koblet kapitlet til loven.");
// Two ties of a law can name the very same money, each with its own reason (folketrygdloven: chapter 2670 for the law's chapter 19 and for
// its chapter 20). The sum counts it once, so it is said once, with each reason under it (issue #1309). The same side, chapter, posts and amounts
// are the same lines of the budget; the order is that of the first of them.
const paySame = (T) => {
  const by = new Map();
  for (const t of T) {
    const key = JSON.stringify(t.slice(0, 6));
    by.has(key) ? by.get(key).push(t) : by.set(key, [t]);
  }
  return [...by.values()];
};
function payBox(r, whole) {
  const T = r.pay[2],
    G = paySame(T),
    L = whole ? G : G.slice(0, 3),
    last = T.reduce((a, t) => ((t[8] || "") > (a[8] || "") ? t : a)); // the mark has the day of the newest tie
  return el(
    "div",
    { class: "aib in" },
    el("div", { class: "aih" }, kib(null, last[8] ? dn(last[8]) : undefined, last[7] || undefined), el("h3", {}, "Penger i statsbudsjettet")),
    el("p", {}, PAYTIP),
    el(
      "ul",
      {},
      L.map((g) =>
        g.length === 1
          ? el("li", {}, paySaid(g[0]), " ", payTied(g[0]), g[0][6] ? " " + g[0][6] : "")
          : el("li", {}, paySaid(g[0]), " ", payTied(g[0]).replace(/\.$/, ""), " av {n} grunner:".replace("{n}", nf(g.length)), el("ul", {}, g.map((t) => el("li", {}, t[6] || "Grunnen er ikke oppgitt.")))),
      ),
    ),
    G.length > L.length ? el("p", { class: "soft" }, "Og " + nf(G.length - L.length) + (G.length - L.length === 1 ? " kobling til." : " koblinger til.")) : null,
  );
}
/* What AI has written on why a stream of money moves (issue #1309), shown only where the page tells the budget year the note is about against the year before:
   under the chapters in the panel and in the window. A row joins groups, so the note names its own. */
const moneyNotes = (r, year) => (r.notes || []).filter((n) => n[5] === year),
  noteBox = ([title, text, links, model, on]) =>
    el(
      "div",
      { class: "aib in" },
      el("p", {}, el("b", {}, title + ": "), text),
      links.length ? el("p", {}, ...links.flatMap(([u, w], i) => [i ? " · " : "", out(u, w)])) : null,
      el("p", { class: "soft" }, "Skrevet av KI" + (model || on ? " (" + [model, dn(on)].filter(Boolean).join(", ") + ")" : "") + ". Ikke validert."),
    );
/* What the panel shows for one stream of money: the largest chapters, the laws behind, and where the figures are from */
function moneyMore(r) {
  const box = el("div", {});
  const fill = () => {
    const g = BUDL.g[r.id];
    if (!g) return;
    box.replaceChildren(
      ...[
        el("h3", {}, "Hva pengene består av (" + nf(g[0].length) + (g[0].length === 1 ? " kapittel)" : " kapitler)")),
        ulist(g[0].slice(0, 6), chapRow),
        ...moneyNotes(r, DATA.money.years.at(-1)).map(noteBox), // the chapters above are told for the last year against the one before, whatever year the timeline stands on
        g[1].length ? el("h3", {}, "Lover bak pengene") : null,
        g[1].length
          ? ulist(g[1].slice(0, 5), ([i, n]) => [
              wbtn(DATA.docs[i][0], specOf(docRow(i))),
              el("span", { class: "soft" }, " " + mkr(n) + bY(" i {Y}")),
            ])
          : null,
        g[1].length ? el("p", { class: "soft" }, "KI har koblet lovene til postene. Ikke kontrollert.") : null,
        el("h3", {}, "Kilder"),
        moneySrc(r),
      ].filter(Boolean),
    );
  };
  if (BUDL) fill();
  else {
    box.append(el("p", { class: "soft", role: "status" }, "Henter postene …"));
    getBud()
      .then(fill)
      .catch(() =>
        box.replaceChildren(el("p", {}, "Postene kom ikke fram. "), out("https://statsregnskapet.dfo.no/", "Se tallene hos DFØ")),
      );
  }
  return box;
}
Object.assign(WT2, {
  async money(x) {
    await getBud();
    const r = x.r,
      T = surf("tvillingen"),
      g = BUDL.g[r.id] || [[], []],
      n = r.a.length - 1,
      y = DATA.money.years,
      n0 = Math.max(0, y.indexOf(r.cut?.[0])); // from the first year that holds the same thing
    return {
      r,
      A: T,
      type: r.side === "in" ? "Penger inn til staten" : "Penger ut fra staten",
      name: r.name,
      ai: [
        "",
        r.side === "out"
          ? "KI har sortert postene etter hvem pengene går til. Beløpene er statens egne."
          : "KI har sortert postene etter hvem pengene kommer fra. Beløpene er statens egne.",
        "",
      ],
      src: g[0].find((c) => c[4] >= 0) ? [BUDL.u[g[0].find((c) => c[4] >= 0)[4]], "Åpne vedtaket hos Stortinget"] : null,
      more: [
        ["https://statsregnskapet.dfo.no/", "Bevilgningene hos DFØ"],
        ...SSBM(r)
          .slice(0, 1)
          .map(([w, u]) => [u, "Sammenlign hos SSB"]),
      ],
      facts: [
        [String(y[n]), nf(r.a[n], 1) + " mrd. kr"],
        [String(y[n - 1]), nf(r.a[n - 1], 1) + " mrd. kr"],
        ["Endring", sg((r.a[n] / r.a[n - 1] - 1) * 100, 1) + " %"],
        ["Siden " + y[n0], sg((r.a[n] / r.a[n0] - 1) * 100, 0) + " %"],
        ["Kapitler", nf(g[0].length)],
      ],
      raw: {
        rad: { navn: r.name, hva: r.what, aar: y, milliarder_kroner: r.a },
        kapitler: g[0].map((c) => ({
          kapittel: c[0],
          tittel: c[1],
          [bY("mill_kr_{Y-1}")]: c[2],
          [bY("mill_kr_{Y}")]: c[3],
          departement: c[6],
          kilde: c[4] >= 0 ? BUDL.u[c[4]] : "https://statsregnskapet.dfo.no/",
          poster: c[5].map((p) => ({ post: p[0], tittel: p[1], [bY("mill_kr_{Y-1}")]: p[2], [bY("mill_kr_{Y}")]: p[3] })),
        })),
      },
      tabs: [
        [
          "poster",
          "Kapitler og poster",
          g[0].length,
          [
            el("p", {}, r.what),
            ...moneyNotes(r, y[n]).map(noteBox),
            el("p", { class: "soft" }, "De største først. Åpne et kapittel for å se postene. «Vedtaket» går til Stortingets egen side."),
            ...g[0].map((c) =>
              el(
                "details",
                { class: "bk" },
                el(
                  "summary",
                  {},
                  el("span", {}, c[0] + " " + c[1]),
                  el("b", {}, mkr(c[3])),
                  el("span", { class: "soft" }, c[2] ? (c[3] ? sg((c[3] / c[2] - 1) * 100, 1) + " %" : bY("ikke i {Y}")) : "nytt"),
                ),
                el(
                  "ul",
                  { class: "wl" },
                  c[5].map((p) =>
                    el(
                      "li",
                      {},
                      "Post " + p[0] + ": " + p[1] + ". ",
                      el("b", {}, mkr(p[3])),
                      el("span", { class: "soft" }, bY(" i {Y}, ") + mkr(p[2]) + bY(" i {Y-1}")),
                    ),
                  ),
                ),
                el(
                  "p",
                  { class: "soft" },
                  c[6] ? c[6] + ". " : "",
                  c[4] >= 0 ? out(BUDL.u[c[4]], "Vedtaket hos Stortinget") : out("https://statsregnskapet.dfo.no/", "Bevilgningen hos DFØ"),
                ),
              ),
            ),
          ],
        ],
        [
          "lover",
          "Lover bak pengene",
          g[1].length,
          [
            el(
              "div",
              { class: "aih" },
              kib("KI har koblet lovene til postene. Ikke kontrollert."),
              el("h3", {}, "Lover KI har koblet til postene"),
            ),
            ulist(g[1], ([i, k]) => [wbtn(DATA.docs[i][0], specOf(docRow(i))), el("span", { class: "soft" }, " " + mkr(k) + bY(" i {Y}"))]),
          ],
        ],
        [
          "aar",
          "År for år",
          y.length,
          [
            el("p", { class: "soft" }, "Vedtatt budsjett for alle årene, ikke det som faktisk ble brukt. Ikke justert for prisstigning."),
            el(
              "ul",
              { class: "wl" },
              r.a
                .map((v, i) =>
                  el(
                    "li",
                    {},
                    y[i] + ": ",
                    el("b", {}, nf(v, 1) + " mrd. kr"),
                    before(r, i) ? el("span", { class: "soft" }, " " + sg((v / before(r, i) - 1) * 100, 1) + " %") : null,
                    r.cut?.[0] === y[i] ? el("span", { class: "soft" }, " " + r.cut[1]) : null,
                  ),
                )
                .reverse(),
            ),
          ],
        ],
        ["kilder", "Kilder", 0, [moneySrc(r)]],
      ],
    };
  },
  async wait(x) {
    const E = surf("lovendringer"),
      isE = x.k === "EU",
      T = surf("tvillingen"),
      W3 = isE
        ? E.rows.filter((r) => r.wait && r.kind === 2).sort((a, b) => b.adopted - a.adopted)
        : E.rows.filter((r) => r.wait && r.kind === 3),
      C3 = isE ? [] : DATA.coming.filter((c) => DATA.docs[c[1]][1] === 0 && (c[0] == null || c[0] > TODAY)),
      dated = C3.filter((c) => c[0] != null).sort((a, b) => a[0] - b[0]),
      und = C3.filter((c) => c[0] == null),
      law = (c) => [
        wbtn(DATA.docs[c[1]][0], { t: "law", k: WK(0, DATA.docs[c[1]]), tab: "kommer" }),
        el("span", { class: "soft" }, c[0] != null ? " fra " + say(c[0]) : " ikke bestemt når"),
      ],
      Y = Object.entries(DATA.euin)
        .map(([y, n]) => [+y, n])
        .sort((a, b) => b[0] - a[0]),
      sumY = Y.reduce((n, y) => n + y[1], 0);
    return {
      r: null,
      A: E,
      type: isE ? "Regler fra EU" : "Lover fra Stortinget",
      name: isE ? "EU-regler norske regler nevner, og de ingen nevner ennå" : "Det Stortinget har vedtatt eller fått, og som ikke gjelder ennå",
      src: isE
        ? ["https://eur-lex.europa.eu/", "Åpne EUR-Lex"]
        : ["https://www.stortinget.no/no/Saker-og-publikasjoner/", "Åpne hos Stortinget"],
      facts: isE
        ? [
            ["Ikke nevnt i norsk regel", nf(W3.length)],
            ["Behandlet i EØS-komiteen", nf(DATA.euj) + " av dem"],
            ["Nevnt i norsk regel", nf(sumY) + " i alt"],
          ]
        : [
            ["Vedtatt, dagen er bestemt", nf(dated.length)],
            ["Vedtatt, dagen er ikke bestemt", nf(und.length)],
            ["Forslag", nf(W3.length)],
          ],
      go: [["Vis alle i Lovverk", "lovendringer"]],
      raw: {
        venter: isE
          ? W3.map((r) => ({
              navn: r.name,
              vedtatt: iso(r.adopted),
              kilde: r.links[1],
              norske_regler_koblet_av: "Et program. Ikke validert.",
              norske_regler: (r.base || []).map((i) => DATA.docs[i][0]),
            }))
          : C3.map((c) => ({ lov: DATA.docs[c[1]][0], gjelder_fra: c[0] != null ? iso(c[0]) : null, endringslov: c[2] })),
      },
      tabs: isE
        ? [
            [
              "venter",
              "Ikke nevnt",
              W3.length,
              [
                el(
                  "p",
                  { class: "soft" },
                  "Vedtatt i EU fra " +
                    euFrom() +
                    " til nå. Ingen norsk lov eller forskrift viser til dem ennå. Noen kan være uten betydning for Norge. Et program har funnet hvilke norske regler de berører. Ikke validert. Nyeste først.",
                ),
                ulist(
                  W3,
                  (r) => [
                    out(r.links[1], r.name),
                    el("span", { class: "soft" }, " Vedtatt " + say(r.adopted) + "."),
                    r.base?.length
                      ? el(
                          "span",
                          { class: "soft" },
                          " Berører ",
                          r.base.slice(0, 3).flatMap((i, z) => [z ? ", " : "", wbtn(DATA.docs[i][0], specOf(docRow(i)))]),
                        )
                      : null,
                  ],
                  40,
                ),
              ],
            ],
            [
              "bruk",
              "Nevnt",
              sumY,
              [
                el(
                  "p",
                  { class: "soft" },
                  "EU-regler en norsk lov eller forskrift viser til, etter året de er fra. Når du spiller av, flyr de inn fra ringen det året, til regelen som viser til dem. Dagen i året er ikke kjent. At en regel er nevnt, beviser ikke at den er gjennomført.",
                ),
                el(
                  "ul",
                  { class: "wl" },
                  Y.slice(0, 30).map(([y, n]) => el("li", {}, y + ": ", el("b", {}, nf(n)))),
                ),
              ],
            ],
          ]
        : [
            ["dato", "Begynner å gjelde", dated.length, [ulist(dated, law, 60)]],
            [
              "uten",
              "Vedtatt uten dato",
              und.length,
              [el("p", { class: "soft" }, "Vedtatt, men det er ikke bestemt når alt eller en del begynner å gjelde."), ulist(und, law, 60)],
            ],
            [
              "forslag",
              "Forslag",
              W3.length,
              [ulist(W3, (r) => [wbtn(r.name, specOf(surf("stortinget")?.rows.find((b) => b.name === r.name) || r))])],
            ],
          ],
    };
  },
  async dept(x) {
    const D3 = DATA.docs,
      T = surf("tvillingen"),
      d = x.k,
      R = surf("departement"),
      m = R.rows.find((r) => r.m.d === d),
      L = [0, 1, 2].map((k) => T.rows.filter((r) => r.i != null && r.dep === d && r.kind === k).sort((a, b) => b.size - a.size)),
      V = surf("tjenester").rows.filter((r) => r.dep === d),
      ch = m?.m.c || [];
    return {
      r: null,
      A: R,
      type: "Departement",
      name: depName(d),
      ai: ["", "KI har foreslått tjenestene ut fra lover og offentlige nettsider. Lovene og beløpene er kildenes egne.", WHEN, MIXED],
      src: ch[0]?.[4] ? [ch[0][4], "Åpne budsjettvedtaket hos Stortinget"] : null,
      facts: m
        ? R.facts(m)
        : [
            ["Lover og forskrifter", nf(L[0].length) + " og " + nf(L[1].length)],
            ["Tjenester", nf(V.length)],
          ],
      go: m?.to ? [["Åpne departementet", m.to]] : [],
      raw: {
        departement: depName(d),
        lover: L[0].map((r) => r.name),
        forskrifter: L[1].map((r) => r.name),
        tjenester: V.map((r) => r.name),
        budsjettkapitler: ch,
      },
      tabs: [
        [
          "lover",
          "Lover",
          L[0].length,
          [ulist(L[0], (r) => [wbtn(r.name, specOf(r)), el("span", { class: "soft" }, " " + nf(r.size) + " bygger på den")], 60)],
        ],
        ["forskrifter", "Forskrifter", L[1].length, [ulist(L[1], (r) => wbtn(r.name, specOf(r)), 60)]],
        ["veiledere", "Rundskriv og veiledere", L[2].length, [ulist(L[2], (r) => [r.links[1] ? out(r.links[1], r.name) : r.name], 60)]],
        [
          "tj",
          "Tjenester",
          V.length,
          [
            el(
              "div",
              { class: "aih" },
              kib("KI har foreslått tjenestene ut fra lover og offentlige nettsider.", WHEN, MIXED),
              el("h3", {}, "Tjenester reglene styrer"),
            ),
            ulist(V, (r) => wbtn(r.name, specOf(r)), 60),
          ],
        ],
        ch.length
          ? [
              "penger",
              "Penger",
              ch.length,
              [
                ulist(
                  ch,
                  (c) => [
                    "Kapittel " + c[0] + ": " + c[1] + ". ",
                    el("b", {}, bn2(c[3])),
                    el("span", { class: "soft" }, bY(" i {Y}, ") + bn2(c[2]) + bY(" i {Y-1} ")),
                    c[4] ? out(c[4], "Vedtaket") : null,
                  ],
                  60,
                ),
              ],
            ]
          : null,
      ].filter(Boolean),
    };
  },
});
