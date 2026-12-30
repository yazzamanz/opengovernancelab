/* ---- What the full prototypes share. One gives a statement, once. The one it happens to has one page, and those who decide have one list. All see the same case, each only
   the part they need. What fits is worked out from the words of the law, a person decides, and nothing is sent or kept. A prototype is a file of its own (liv-sykt.js,
   liv-dod.js, liv-hjelp.js) that says who the three are, what is asked, and which conditions the law sets. ---- */
const ruleOf = (id, slug, body, cond, gives) => ({
  id,
  slug,
  body,
  // true, false or null: a person must judge it
  cond: cond.map(([ok, w, l, p]) => ({ ok: ok ?? null, w, l, p })),
  gives,
  fit: cond.some((c) => c[0] === false) ? "nei" : cond.some((c) => c[0] == null) ? "vurder" : "ja",
});
const FULL = {}, // the prototypes, by the event they belong to
  FS = {}, // the case that is open
  FULL0 = { on: false, mom: 0, sent: false, dec: {}, log: [], open: null };
let FP = null;
function fullStart(id) {
  FP = FULL[id] || null;
  for (const k of Object.keys(FS)) delete FS[k];
  if (FP)
    Object.assign(
      FS,
      structuredClone({ ...FULL0, role: FP.roles[0][0], share: Object.fromEntries(Object.keys(FP.sees).map((k) => [k, false])), ...FP.s0 }),
    );
}
const fullSet = (o, t) => {
    Object.assign(FS, o);
    // What is decided holds only for the case it was decided on
    if (!("dec" in o) && !("role" in o) && !("open" in o)) FS.dec = {};
    if (t) FS.log.unshift(t);
    protoDraw();
  },
  /* What a body has got: when the one it happens to has said yes, and the statement is sent or not needed */
  fullHas = (k) => (FS.sent || FP.unasked.includes(k)) && FS.share[k],
  /* Where a service stands for the one it is for */
  fullStat = (r) => {
    if (r.fit === "nei") return "nei";
    if (!FS.sent && !fullHas(r.body)) return "lege";
    if (r.body in FS.share && !FS.share[r.body]) return "dele";
    return FS.dec[r.id] || (r.fit === "vurder" && FP.waits?.(r.id, FS)) || r.fit;
  },
  SWORD = {
    dele: "Venter på ditt ja til å dele",
    valg: "Venter på valget ditt",
    vurder: "Et menneske må vurdere det",
    ja: "Ser ut til å passe",
    innvilget: "Innvilget",
    avslag: "Avslag",
    nei: "Passer ikke nå",
  },
  fullWord = (st) => (st === "lege" ? FP.wait : FP.words?.[st] || SWORD[st]);
/* The paragraph opens in the window over the prototype, which stays as it was: the answers are still there when the window is shut (issue #1398) */
async function toLaw(l, p) {
  const i = docOf(l);
  if (i == null) return;
  const F = await readLaw(i),
    j = F ? secAt(i, p) : -1;
  return bigWin({ t: "law", k: l, at: j >= 0 ? F.s[j][3] : undefined });
}
const parB = (c) =>
    !c.l
      ? el("small", {}, "Ingen lov funnet")
      : el(
          "button",
          { type: "button", class: "lnk2", onclick: () => toLaw(c.l, c.p), title: "Les paragrafen" },
          "§ " + c.p.replace(/(\d)([a-z])$/, "$1 $2"),
        ),
  mark3 = (ok) =>
    el(
      "i",
      { class: ok ? "yes" : ok == null ? "may" : "no", "aria-label": ok ? "Ja" : ok == null ? "Må vurderes" : "Nei" },
      ok ? "✓" : ok == null ? "?" : "–",
    ),
  pick = (w, now, L, set) =>
    el(
      "div",
      { class: "spk", role: "group", "aria-label": w },
      el("b", {}, w),
      el(
        "span",
        {},
        L.map(([v, t]) =>
          el("button", { type: "button", "aria-pressed": Array.isArray(now) ? now.includes(v) : now === v, onclick: () => set(v, t) }, t),
        ),
      ),
    ),
  flip = (L, v) => (L.includes(v) ? L.filter((x) => x !== v) : [...L, v]);
/* One service, as the one it is for sees it: what it gives, where it stands, and why when one asks */
function fullCard(r) {
  const st = fullStat(r),
    k = RG.slug.get(r.slug),
    app = WD.tj[k]?.app[0],
    open = FS.open === r.id;
  return el(
    "li",
    { class: "sca s-" + st },
    el(
      "button",
      { type: "button", "aria-expanded": open, onclick: () => fullSet({ open: open ? null : r.id }) },
      el("span", {}, el("b", {}, DATA.services[k][0]), el("small", {}, r.gives)),
      el("em", {}, fullWord(st)),
    ),
    open
      ? el(
          "div",
          {},
          el(
            "ul",
            {},
            r.cond.map((c) => el("li", {}, mark3(c.ok), el("span", {}, c.w), parB(c))),
          ),
          realOf(r.slug) ? el("p", {}, "Den ekte tjenesten: ", out(realOf(r.slug), DATA.services[k][0])) : null,
          st === "avslag" || st === "innvilget"
            ? el(
                "p",
                {},
                el("b", {}, "Uenig? "),
                app?.[0]
                  ? "Klagen avgjøres av: " + app[0][0] + (app[1] ? " Fristen er " + app[1][0] : "")
                  : "Vi har ikke funnet hvem som avgjør klagen.",
              )
            : null,
        )
      : null,
  );
}
/* The page of the one it happens to */
function fullMe(R) {
  const on = R.filter((r) => r.fit !== "nei"),
    off = R.filter((r) => r.fit === "nei"),
    un = Object.keys(FS.share).filter((k) => !FS.share[k]);
  return [
    el("h3", { tabindex: "-1" }, FP.me),
    el("p", {}, FP.intro(FS, un.length)),
    FP.advice ? el("p", { class: "tip" }, FP.advice) : null, // in sight, and not only behind AI's mark
    FS.sent && un.length
      ? el(
          "button",
          {
            type: "button",
            class: "ppg",
            onclick: () =>
              fullSet(
                { share: Object.fromEntries(Object.keys(FS.share).map((k) => [k, true])) },
                FP.who + " sa ja til å dele. Hver får bare sin del.",
              ),
          },
          "Ja, del det de trenger",
        )
      : null,
    ...(FP.first ? FP.first(FS) : []),
    el("h4", {}, FP.can),
    el("ul", { class: "scl" }, on.map(fullCard)),
    off.length
      ? el(
          "details",
          // All is drawn anew at each press, and the list stays as the reader left it
          { open: FS.off ? "" : null, ontoggle: (e) => (FS.off = e.target.open) },
          el("summary", {}, times(off.length, "ordning", "ordninger") + " passer ikke nå"),
          el("ul", { class: "scl" }, off.map(fullCard)),
        )
      : null,
    el("h4", {}, FP.asks),
    ...FP.ask(FS),
    el("h4", {}, "Hvem ser hva"),
    el(
      "ul",
      { class: "ssh" },
      Object.keys(FP.sees).map((k) =>
        el(
          "li",
          {},
          el(
            "button",
            {
              type: "button",
              role: "switch",
              "aria-checked": FS.share[k],
              onclick: () =>
                fullSet(
                  { share: { ...FS.share, [k]: !FS.share[k] } },
                  FS.share[k] ? FP.who + " stanset delingen med " + k + "." : FP.who + " delte med " + k + ".",
                ),
            },
            el("i", {}),
            el("b", {}, k),
          ),
          el("small", {}, FP.sees[k].join(", ")),
        ),
      ),
      el("li", {}, el("small", {}, FP.secret)),
    ),
    ...realBox(PRO.i),
  ];
}
/* The one statement: `ticks` are what it can say, and each answers a condition */
const fullTick = (k, w, p) =>
  el(
    "label",
    { class: "sbx" },
    el("input", {
      type: "checkbox",
      checked: !!FS[k],
      onchange: (e) => fullSet({ [k]: e.target.checked, sent: false }, FP.giver + " endret erklæringen."),
    }),
    el("span", {}, w, el("small", {}, p)),
  );
function fullDoc() {
  return [
    el("h3", { tabindex: "-1" }, FP.doc[0]),
    el("p", {}, FP.doc[1]),
    ...FP.ticks(FS),
    FS.sent
      ? el("p", { class: "okl" }, "✓ " + FP.doc[2])
      : el("button", { type: "button", class: "ppg", onclick: () => fullSet({ sent: true }, FP.giver + " " + FP.doc[3]) }, "Send én gang"),
  ];
}
function fullCase(R) {
  const L = R.filter((r) => r.fit !== "nei"),
    ready = L.filter((r) => ["ja", "vurder", "innvilget", "avslag"].includes(fullStat(r)));
  return [
    el("h3", { tabindex: "-1" }, "Det som må avgjøres"),
    el(
      "p",
      {},
      ready.length
        ? "Vilkårene som kan sjekkes, er sjekket. Du vurderer resten og avgjør. Svaret kommer fram med én gang."
        : "Ingenting er klart ennå. " + (FS.sent ? FP.who + " må si ja til å dele." : FP.giver + " har ikke sendt erklæringen."),
    ),
    ...[...new Set(R.map((r) => r.body))].flatMap((b) => {
      const Q = ready.filter((r) => r.body === b);
      return Q.length
        ? [
            el("h4", {}, b),
            el(
              "ul",
              { class: "scl" },
              Q.map((r) =>
                el(
                  "li",
                  { class: "sca s-" + fullStat(r) },
                  el("div", { class: "hd" }, el("b", {}, DATA.services[RG.slug.get(r.slug)][0]), el("small", {}, r.gives)),
                  el(
                    "ul",
                    {},
                    r.cond.map((c) => el("li", {}, mark3(c.ok), el("span", {}, c.w), parB(c))),
                  ),
                  el(
                    "div",
                    { class: "sde" },
                    ["innvilget", "avslag"].map((v) =>
                      el(
                        "button",
                        {
                          type: "button",
                          "aria-pressed": FS.dec[r.id] === v,
                          onclick: () =>
                            fullSet(
                              { dec: { ...FS.dec, [r.id]: FS.dec[r.id] === v ? undefined : v } },
                              b +
                                (FS.dec[r.id] === v
                                  ? " trakk tilbake vedtaket: "
                                  : v === "innvilget"
                                    ? " innvilget: "
                                    : " ga avslag på: ") +
                                DATA.services[RG.slug.get(r.slug)][0] +
                                ".",
                            ),
                        },
                        v === "innvilget" ? "Innvilg" : "Avslå",
                      ),
                    ),
                  ),
                ),
              ),
            ),
          ]
        : [];
    }),
    ...(FP.tip ? FP.tip(R, FS) : []),
  ];
}
/* How many of the services ask about the same thing */
const fullAsk = (i, c) => new Set(LIV[i].s.filter((s) => asks(s).know.includes(c)).map((s) => asks(s).alt || s)).size;
/* Behind it all: what is gone, who has got what, and what has happened */
function fullBack(R) {
  const i = PRO.i,
    b = burden(i),
    f = evFlow(i);
  return el(
    "section",
    { class: "ppw", "aria-label": "Det som skjer bak" },
    el("h3", {}, "Det som skjer bak"),
    el(
      "div",
      { class: "ppn" },
      FP.gone(b, i).map(([w, a, z]) => el("div", {}, el("b", {}, a, el("i", {}, " → "), el("em", {}, z)), el("small", {}, w))),
    ),
    el("h4", {}, FP.parts),
    el(
      "ol",
      { class: "ppl" },
      Object.keys(FP.sees).map((k, n) =>
        el(
          "li",
          { class: fullHas(k) ? "on" : FS.sent ? "half" : "", style: "--k:" + n },
          el("b", {}, k),
          el("span", {}, fullHas(k) ? FP.sees[k].map((w) => el("em", {}, w)) : el("small", {}, FS.sent ? FP.yes : FP.wait)),
        ),
      ),
    ),
    el("h4", {}, "Det som har skjedd"),
    FS.log.length
      ? el(
          "ol",
          { class: "slo" },
          FS.log.slice(0, 7).map((t) => el("li", {}, t)),
        )
      : el("p", {}, "Ingenting ennå. Begynn hos: " + low(FP.giver) + "."),
    el("h4", {}, "Det som må på plass i virkeligheten"),
    el(
      "ul",
      { class: "snx" },
      FP.needs().map((x) => el("li", {}, x)),
      f.err.length ? el("li", {}, times(f.err.length, "mulig feil", "mulige feil") + " i reglene bør avklares.") : null,
    ),
    chainB(i, "w"),
    kib(FP.how, LDAY, undefined, MADEUP),
  );
}
function fullDraw(B) {
  const R = FP.rules(FS),
    view = [() => fullMe(R), fullDoc, () => fullCase(R)][FP.roles.findIndex((x) => x[0] === FS.role)],
    top0 = [".ppf", ".ppw"].map((q) => B.querySelector(q)?.scrollTop || 0),
    same = B.dataset.role === FS.role,
    at = document.activeElement,
    spot = B.contains(at) ? [...B.querySelectorAll("button,input,summary")].indexOf(at) : -1;
  B.dataset.role = FS.role;
  B.replaceChildren(
    el(
      "header",
      {},
      protoTop(fixAt(PRO.i)[0]),
      notReal(),
      el(
        "span",
        { class: "seg2", role: "group", "aria-label": "Hvem du er" },
        FP.roles.map(([k, w]) => el("button", { type: "button", "aria-pressed": FS.role === k, onclick: () => fullSet({ role: k }) }, w)),
      ),
      el(
        "span",
        { class: "seg2", role: "group", "aria-label": "Hvor i forløpet" },
        FP.moments.map(([w, o], k) =>
          el(
            "button",
            {
              type: "button",
              "aria-pressed": FS.mom === k,
              onclick: () => fullSet({ mom: k, ...o, sent: FP.keeps(k, FS) }, w + ": " + FP.told(o)),
            },
            w,
          ),
        ),
      ),
    ),
    el(
      "div",
      { class: "ppb syk" },
      el("section", { class: "ppf", "aria-label": "Det du ser" }, el("div", { class: "pph" }, view())),
      fullBack(R),
    ),
  );
  if (same) [".ppf", ".ppw"].forEach((q, k) => (B.querySelector(q).scrollTop = top0[k]));
  if (spot >= 0) [...B.querySelectorAll("button,input,summary")][spot]?.focus({ preventScroll: true });
}
