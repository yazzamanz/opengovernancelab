/* ---- The prototype: one event, solved for the one it happens to. To the left what the person sees, a few plain questions. To the right what the bodies do behind it, and how much
   of the burden is gone. It is made from the same list for every event (FIX), sends nothing and asks for nothing about anyone. ---- */
/* On every screen of every prototype, in sight: nobody may take it for a case of somebody's, or for a service one can use */
const MADEUP = "Saken er tenkt, og tallene i den også. Lovene det lenkes til, er ekte.",
  notReal = () => el("p", { class: "notreal" }, "Et tenkt eksempel, ikke en ekte sak eller tjeneste. Ingenting blir sendt."),
  /* The name, and the way out. On a small window this row stays at the top while the page rolls, and then has the words in short (issue #1395) */
  protoTop = (name) =>
    el(
      "div",
      { class: "pst" },
      el("div", {}, el("small", {}, "Prototype"), el("h2", { tabindex: "-1" }, name)),
      el("b", { class: "nrs", "aria-hidden": "true" }, "Tenkt eksempel"),
      el("button", { type: "button", class: "shut", onclick: protoShut }, "Lukk"),
    );
const PRO = { i: null, step: 0, ans: [], back: null, room: false };
function protoOpen(i) {
  PRO.back = document.activeElement;
  Object.assign(PRO, { i, step: 0, ans: [] });
  fullStart(LIV[i].id);
  const was = $("app").matches(".full");
  roomy();
  PRO.room = !was && $("app").matches(".full");
  protoDraw();
  $("rpro").scrollTop = 0;
  $("rpro").querySelector("h2")?.focus();
}
function protoShut() {
  PRO.i = null;
  protoDraw();
  // The page comes back as it was: full screen that the prototype turned on goes off with it
  if (PRO.room && $("app").matches(".full")) $("full").click();
  PRO.room = false;
  PRO.back?.isConnected ? PRO.back.focus() : R0().focus();
}
/* The services an answer starts, and those that start by themselves */
const protoOn = () => {
  const e = LIV[PRO.i],
    Q = fixAt(PRO.i)[2],
    asked = new Set(Q.flatMap(([, O]) => O.flatMap((o) => o[1]))),
    yes = new Set(PRO.ans.flatMap((a, q) => (a == null ? [] : Q[q][1][a][1]))),
    /* What nobody is asked about starts when most need it, and of those that are instead of each other the first */
    once = new Set(),
    now = e.s.filter((s) => {
      const a = asks(s);
      if (asked.has(s)) return yes.has(s);
      if (a.how !== "a" && !MOST.has(s)) return false;
      if (a.alt && once.has(a.alt)) return false;
      once.add(a.alt);
      return true;
    });
  return {
    now,
    later: e.s.filter((s) => !asked.has(s) && !now.includes(s) && asks(s).how !== "k" && !(asks(s).alt && once.has(asks(s).alt))),
  };
};
function protoDraw() {
  const B = $("rpro");
  B.hidden = PRO.i == null;
  if (B.hidden) return B.replaceChildren();
  if (FP) return fullDraw(B);
  const i = PRO.i,
    e = LIV[i],
    [name, what, Q] = fixAt(i),
    b = burden(i),
    fresh = isNew(i),
    last = Q.length + 3,
    st = PRO.step,
    { now: on, later } = protoOn(),
    name2 = (s) => DATA.services[RG.slug.get(s)][0],
    go = (n) => () => ((PRO.step = n), protoDraw(), $("rpro").querySelector(".pph h3")?.focus()),
    q = st - 2,
    said = st < 2 ? 0 : Math.min(st - 2, Q.length),
    page = () => {
      if (st === 0)
        return [
          el("div", { class: "ppi" }, nsign("h" + i, 64)),
          el("h3", { tabindex: "-1" }, e.w),
          el("p", {}, what),
          el("button", { type: "button", class: "ppg", onclick: go(1) }, "Start"),
        ];
      if (st === 1)
        return [
          el("h3", { tabindex: "-1" }, fresh ? "Dette kan vi trenge fra deg" : "Dette vet vi alt"),
          el(
            "p",
            {},
            fresh
              ? "Du er ny her, så registrene våre vet lite om deg. Hva du må vise, kommer an på hvorfor du kommer. Du viser det én gang, og så deler organene det."
              : "Du slipper å skrive det. Se over, og si fra hvis noe er feil.",
          ),
          el(
            "ul",
            { class: "ppk" },
            b.know.map((c) =>
              el(
                "li",
                {},
                el("i", { "aria-hidden": "true" }, fresh ? "•" : "✓"),
                el("span", {}, el("b", {}, KNOWN[c][0]), fresh ? null : el("small", {}, KNOWN[c][1])),
              ),
            ),
          ),
          el("button", { type: "button", class: "ppg", onclick: go(2) }, fresh ? "Gå videre" : "Det stemmer"),
        ];
      if (q < Q.length)
        return [
          el("small", {}, "Spørsmål " + (q + 1) + " av " + Q.length),
          el("h3", { tabindex: "-1" }, Q[q][0]),
          el(
            "div",
            { class: "ppo" },
            Q[q][1].map(([w], k) =>
              el(
                "button",
                {
                  type: "button",
                  "aria-pressed": PRO.ans[q] === k,
                  onclick: () => ((PRO.ans[q] = k), (PRO.step = st + 1), protoDraw(), $("rpro").querySelector(".pph h3")?.focus()),
                },
                w,
              ),
            ),
          ),
        ];
      if (st < last)
        return [
          el("h3", { tabindex: "-1" }, "Dette skjer når du sier ja"),
          el(
            "ul",
            { class: "ppk" },
            on.map((s) =>
              el("li", {}, el("i", { "aria-hidden": "true" }, "→"), el("span", {}, el("b", {}, name2(s)), el("small", {}, hostOf(s)))),
            ),
          ),
          el("button", { type: "button", class: "ppg", onclick: go(last) }, "Ja, sett i gang"),
        ];
      return [
        el("h3", { tabindex: "-1" }, "Slik kunne det blitt"),
        el("p", {}, "Ingenting er sendt eller satt i gang."),
        on.length
          ? el("p", {}, "I en ekte løsning ville du nå fått " + times(on.length, "tjeneste", "tjenester") + ", og beskjed ett sted.")
          : null,
        el("button", { type: "button", class: "ppg", onclick: go(0) }, "Prøv en gang til"),
        ...realBox(i),
      ];
    },
    /* First on the first screen, and right under the heading of every other, where the page rolls to: whoever answers in earnest that they are not safe, has the numbers in sight before and after */
    withHelp = (L) => (st ? L : [helpNow(e.id), ...L]).flatMap((x) => (st && x?.localName === "h3" ? [x, helpNow(e.id)] : [x])),
    who = new Map();
  for (const s of on) who.has(hostOf(s)) ? who.get(hostOf(s)).push(s) : who.set(hostOf(s), [s]);
  const done = st >= last,
    gone = [
      ["Skjemaer", b.forms, 1],
      ["Koordineringer for deg", b.co, 0],
      ["Oppgis på nytt", b.again, 0],
      ["Sjekkes dobbelt", b.twice, 0],
    ],
    f = evFlow(i);
  B.replaceChildren(
    el("header", {}, protoTop(name), notReal()),
    el(
      "div",
      { class: "ppb" },
      el(
        "section",
        { class: "ppf", "aria-label": "Det du ser" },
        el(
          "div",
          { class: "ppt", "aria-hidden": "true" },
          Array.from({ length: last + 1 }, (_, k) => el("i", { class: k <= st ? "on" : "" })),
        ),
        el("div", { class: "pph", "aria-live": "polite" }, withHelp(page())),
        st ? el("button", { type: "button", class: "ppr", onclick: go(st - 1) }, "Tilbake") : null,
      ),
      el(
        "section",
        { class: "ppw", "aria-label": "Det som skjer bak" },
        el("h3", {}, "Det som skjer bak"),
        el(
          "div",
          { class: "ppn" },
          gone.map(([w, a, z]) => el("div", {}, el("b", {}, nf(a), el("i", {}, " → "), el("em", {}, nf(z))), el("small", {}, w))),
          el(
            "div",
            { class: "wide" },
            el("b", {}, hm(b.forms), el("i", {}, " → "), el("em", {}, hm(1))),
            el("small", {}, "Tid med skjemaer"),
          ),
        ),
        el("h4", {}, fresh ? "Vist én gang, brukt av alle" : st < 1 ? "Opplysningene som blir hentet" : "Hentet én gang, brukt av alle"),
        el(
          "div",
          { class: "ppd" },
          b.know.map((c) =>
            el("span", { class: st >= (fresh ? 2 : 1) ? "on" : "" }, el("b", {}, KNOWN[c][0]), fresh ? null : el("small", {}, KNOWN[c][1])),
          ),
        ),
        el("h4", {}, done ? "Organene som ville startet" : "Organene som står klare"),
        el(
          "ol",
          { class: "ppl" },
          [...who].map(([w, L], k) =>
            el(
              "li",
              { class: done ? "on" : said ? "half" : "", style: "--k:" + k },
              el("b", {}, w || "Vet ikke"),
              el(
                "span",
                {},
                L.map((s) => el("button", { type: "button", onclick: () => bigWin({ t: "svc", k: RG.slug.get(s) }) }, name2(s))),
              ),
            ),
          ),
        ),
        later.length ? el("p", {}, el("b", {}, "Venter til du trenger det: "), later.map((s) => asShown(name2(s))).join(", ") + ".") : null,
        f.err.length ? el("p", {}, el("b", {}, times(f.err.length, "mulig feil", "mulige feil") + " i reglene bør avklares først.")) : null,
        // Service by service: who decides the appeal of one is not who decides it for another
        on.length ? el("h4", {}, "Klagen går til") : null,
        on.length
          ? el(
              "ul",
              { class: "snx" },
              on.map((s) => el("li", {}, name2(s) + ": " + (appealOf(RG.slug.get(s)).join(", ") || "Vet ikke"))),
            )
          : null,
        chainB(i, "w"),
        kib(
          "KI har laget prototypen, forslaget og tellingen. Den sender ikke noe, og den bruker ingen personopplysninger. Loven må tillate at de deler.",
          LDAY,
          undefined,
          "Antallene er KIs telling av hva tjenestene ber om. Tiden er medianen for et skjema i Oppgaveregisteret, som gjelder bedrifter.",
        ),
      ),
    ),
  );
}
