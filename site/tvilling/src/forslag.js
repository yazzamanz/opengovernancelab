/* Who tied the services to the laws and the pages, and when. What stands here is said until ``om.json`` has been read (om.js), and when it does not say. */
let MIXED = "Claude Opus 5.6, Claude Fable 5.2 og Regel-IDE",
  WHEN = "desember 2026";
/* The date and the models of one part of the data, as [when, model] for ``kib``. ``part`` is a file and a place in it, as ``ai`` in om.json names them. */
const madeBy = (part, when, model) => {
  const R = (ABOUT?.ai || []).filter((r) => r.file + " " + r.part === part && r.written_on),
    names = [...new Set(R.flatMap((r) => r.generated_by || []).map(modelName))].filter((n) => !/^program\b/.test(n)).sort();
  if (!names.length) return [when, model];
  const last = R.map((r) => r.written_on)
    .sort()
    .at(-1);
  return [say(num(last.slice(0, 10))), names.join(", ").replace(/, ([^,]+)$/, " og $1")];
};
/* "claude-opus-5-6", "Claude" with "Opus 5.6" and "Claude Opus" with "5.6" are one model */
const modelName = (g) => {
  const m = /^claude-([a-z]+)-(\d+)-(\d+)/.exec(g.model);
  return m ? "Claude " + m[1][0].toUpperCase() + m[1].slice(1) + " " + m[2] + "." + m[3] : (g.model + " " + (g.version || "")).trim();
};
/* ---- What to look at first: suggestions a model wrote. The page finds the rows and counts them; the reader ticks the ones to go on with, and they become the table's filter. ---- */
const kim = () => {
    const n = "http://www.w3.org/2000/svg",
      v = document.createElementNS(n, "svg"),
      u = document.createElementNS(n, "use");
    v.setAttribute("class", "kim");
    v.setAttribute("aria-hidden", "true");
    u.setAttribute("href", "#kim");
    v.append(u);
    return v;
  },
  // Who wrote it, in words where it stands (AGENTS.md, rule 4): the sign, and beside it the model, the date and that no one has checked it.
  OPUS = "Claude Opus 5.6",
  kiWords = (when = "28. desember 2026", model = OPUS) => "Laget av KI (" + model + ", " + when + "). Ikke validert",
  kib = (what, when, model, from) =>
    el("span", { class: "kig" }, kiSign(what, when, model, from), el("small", { class: "kiw" }, kiWords(when, model))),
  kiSign = (what, when = "28. desember 2026", model = OPUS, from = "Tall, datoer og lenker kommer fra kildene.") =>
    el(
      "button",
      {
        type: "button",
        class: "kib",
        "aria-label": "Laget av KI. Les hva det betyr",
        title: "Laget av KI",
        onclick: (e) => {
          const p = $("kip"),
            b = e.currentTarget.getBoundingClientRect();
          (document.querySelector("dialog[open]") || document.body).append(p);
          p.replaceChildren(
            el("b", {}, "Laget av KI"),
            el("p", {}, what || "KI har lest dataene på siden. En hypotese er noe som kan være verdt å undersøke, ikke et svar."),
            el("p", {}, "Ingen har kontrollert det ennå. Du bestemmer."),
            el("p", { class: "soft" }, model + ", " + when + ". " + from),
          );
          p.showPopover();
          const h = p.offsetHeight,
            w = p.offsetWidth;
          p.style.left = clamp(b.left, 8, Math.max(8, innerWidth - w - 8)) + "px";
          p.style.top = (b.bottom + h + 12 < innerHeight ? b.bottom + 6 : Math.max(8, b.top - h - 6)) + "px";
          p.onkeydown = (e) => e.key === "Tab" && p.hidePopover(); // the note is last in the page: the focus goes back to the sign, and on from there
          p.focus();
        },
      },
      kim(),
    ),
  actOf = (a) => {
    if (a.idea) return [];
    if (!A.alt && A.id !== "min") return (a.found ||= A.rows.filter(a.rows));
    const k = JSON.stringify([flt(navN()), CTX]);
    if (a.fkey !== k) {
      a.fkey = k;
      a.found = A.rows.filter((r) => a.rows(r) && fltOk(r) && whoOk(r));
    }
    return a.found;
  },
  acts = () => {
    const L = A.actions.filter((a) => a.idea || actOf(a).length),
      f = qOf()?.act;
    return f ? [...L].sort((a, b) => (f.includes(b.id) ? 1 : 0) - (f.includes(a.id) ? 1 : 0)) : L;
  },
  focus = () => acts().filter((a) => S.focus.has(a.id)),
  // An action is KI's own finding when it says so, or when every row of its surface is something KI believes it has found (``findings``).
  isKI = (a) => !!a.ki || !!A.findings;
const F0 = (w, go) => {
  $("foc").hidden = false;
  $("foc").replaceChildren(el("span", {}, w), el("button", { type: "button", class: "btn", onclick: go }, "Vis alt igjen"));
};
const arrived = () => !playing && (S.t >= S.to || (A.id !== "tvillingen" && S.t === nowT())) && (!A.notime || !!A.clk);
/* What a sentence by KI rests on: each fact in words, with its figure and its source, one press away. L: [[statement, publisher, title, address]] */
function restsOn(L) {
  return L?.length
    ? el(
        "details",
        { class: "rests" },
        el("summary", {}, "Bygger på " + nf(L.length) + (L.length === 1 ? " opplysning" : " opplysninger")),
        el(
          "ul",
          {},
          L.map(([said, who, title, at]) =>
            el("li", {}, el("span", { lang: langOf(said) }, said), " ", out(at, title.startsWith(who) ? title : who + ": " + title)),
          ),
        ),
      )
    : null;
}
function next() {
  const on = arrived();
  if ($("app").classList.contains("arr") === on) return;
  $("app").classList.toggle("arr", on);
  act();
}
function act() {
  const me = A.id === "kommune" ? lockR() : null,
    L = acts().filter((a) => !me || actOf(a).includes(me)),
    on = $("app").classList.contains("arr");
  $("act").hidden = !!A.sak || !A.actions.length;
  $("hva").hidden = !on || !L.length;
  $("hvan").textContent = innerWidth < 761 ? "Hva nå?" : "Hva nå? " + L.length + " forslag fra KI";
  $("act").replaceChildren(
    el("div", { class: "aih" }, kib(null, L[0]?.when), el("h2", {}, on ? "Hva nå? KI foreslår" : "KI-hypoteser")),
    ...(on ? [el("p", { class: "soft" }, "Dette tror KI er verdt å undersøke. Du bestemmer.")] : []),
    ...(me
      ? [
          el(
            "p",
            { class: "soft" },
            L.length
              ? me.name + " er blant disse kommunene:"
              : me.name + " er ikke blant kommunene KI har pekt på her. Se spørsmålene i hvert tema.",
          ),
        ]
      : []),
    el(
      "ol",
      {},
      L.map((a, i) =>
        el(
          "li",
          { class: S.focus.has(a.id) ? "on" : null },
          el("button", { type: "button", onclick: () => suggest(a) }, a.name(actOf(a))),
          on && i === 0 && (a.ask || a.read) ? el("p", { class: "nx" }, a.ask || a.read) : null,
        ),
      ),
    ),
    el(
      "button",
      { type: "button", class: "pri", onclick: () => suggest() },
      S.focus.size ? "Endre utvalget" : acts().some((a) => !a.idea) ? "Velg hva du vil følge opp" : "Se forslagene",
    ),
  );
  if (A.id === "feil" && S.dep !== "") $("act").append(el("p", { class: "soft" }, "Tallene her gjelder alle departementene."));
  const N = $("ain");
  N.hidden = !A.mark;
  if (A.mark) N.replaceChildren(kib(...A.mark.slice(1)), el("span", {}, A.mark[0]));
  const PL = S.place && A.rows.some((r) => r.places) && KS.rows.find((r) => r.code === S.place);
  if (PL)
    F0(
      A.id === "losninger"
        ? "Du ser løsningene " + PL.name + " har oppgitt til KS."
        : "Du ser reglene " + PL.name + " må følge: de som kommunale tjenester bygger på, og de kommunen har egne forskrifter etter.",
      () => {
        lockTo("", 1);
        carry();
        if (sel?.level) ((sel = null), $("app").classList.add("nodet"), $("app").classList.remove("det"));
        detail();
        apply();
        act();
      },
    );
  const F = focus();
  if (PL) return;
  $("foc").hidden = !F.length;
  $("foc").replaceChildren(
    ...(F.length
      ? [
          el("span", {}, "Tabellen og bildet viser: ", el("b", {}, F.map((a) => a.name(actOf(a))).join(" + "))),
          el("button", { type: "button", class: "btn", onclick: () => follow([]) }, "Vis alt igjen"),
        ]
      : []),
  );
}
function suggest(one) {
  const go = el("button", { type: "button", class: "pri" }),
    picks = acts().map((a) => {
      const c = el("input", { type: "checkbox", id: "s-" + a.id, onchange: () => say2() });
      c.checked = S.focus.has(a.id) || (a === one && !a.idea);
      c.hidden = !!a.idea;
      return [a, c];
    }),
    chosen = () => picks.filter((p) => p[1].checked).map((p) => p[0]),
    say2 = () => {
      const n = new Set(chosen().flatMap(actOf)).size;
      go.textContent = n ? "Vis " + nf(n) + (n === 1 ? " rad" : " rader") + " i tabellen" : "Vis alt";
    };
  go.onclick = () => {
    $("dlg").close();
    follow(chosen());
  };
  say2();
  const tick = acts().some((a) => !a.idea);
  $("dlg").replaceChildren(
    el(
      "div",
      { class: "sgh" },
      el("div", { class: "aih" }, kib(null, picks[0]?.[0].when), el("h2", {}, "KI-hypoteser")),
      el("button", { type: "button", class: "btn", onclick: () => $("dlg").close() }, "Lukk"),
    ),
    el(
      "p",
      { class: "soft" },
      "Dette tror KI kan være verdt å undersøke. " + (tick ? "Kryss av for det du vil følge opp." : "Prøv forslagene i modellen."),
    ),
    ...picks.map(([a, c]) => {
      const L = actOf(a),
        // What KI says it has found is KI's, never a fact (AGENTS.md, rule 4; issue #1314): it stands in the KI block, with model and date, and not under "Fakta".
        mine = isKI(a),
        by = a.ki?.length ? a.ki : mine && A.mark ? A.mark.slice(2) : [a.when || undefined];
      return el(
        "div",
        { class: "sug", id: "sug-" + a.id },
        a.idea ? el("span", {}) : c,
        el(
          "div",
          {},
          a.idea ? el("h3", { style: "margin-top:0" }, a.name(L)) : el("label", { for: "s-" + a.id }, a.name(L)),
          a.fact(L) && !mine
            ? el(
                "dl",
                {},
                el("dt", {}, a.model ? "Modellens framskriving" : "Fakta"),
                el(
                  "dd",
                  {},
                  a.fact(L),
                  " ",
                  a.src ? (typeof a.src === "function" ? a.src() : out(a.src[1], a.src[0])) : a.model ? null : el("span", { class: "soft" }, "Talt i dataene på siden."),
                ),
              )
            : null,
          el(
            "div",
            { class: "aib in" },
            el(
              "div",
              { class: "aih" },
              kib(
                a.alts
                  ? "KI har lest kildene og skrevet spørsmålet og alternativene."
                  : mine
                    ? "KI har lest reglene og pekt på det som kan være feil. Ordene fra regelen er hentet fra kilden."
                    : null,
                ...by,
              ),
              el("h3", {}, mine ? "Hva KI har funnet" : "Hvorfor det betyr noe"),
            ),
            mine
              ? [el("p", {}, a.fact(L), " ", el("span", { class: "soft" }, "Ikke validert.")), el("h3", {}, "Hvorfor det betyr noe")]
              : null,
            el("p", {}, a.read),
            restsOn(a.on),
            a.alts
              ? [
                  el("h3", {}, "Alternativer"),
                  el(
                    "ul",
                    { class: "alts" },
                    a.alts.map(([t, f, g, c]) =>
                      el(
                        "li",
                        {},
                        el("b", {}, t),
                        el("span", { class: "soft" }, " (" + f.toLowerCase() + ")"),
                        el("div", {}, "For: " + g),
                        el("div", {}, "Mot: " + c),
                      ),
                    ),
                  ),
                ]
              : null,
            a.ask ? [el("h3", {}, "Hva du kan gjøre"), el("p", {}, a.ask)] : null,
            a.go
              ? el(
                  "div",
                  { class: "acts" },
                  el(
                    "button",
                    {
                      type: "button",
                      class: "btn",
                      onclick: () => {
                        $("dlg").close();
                        a.go[1]();
                      },
                    },
                    a.go[0],
                  ),
                )
              : null,
          ),
        ),
      );
    }),
    el("div", { class: "acts" }, go, el("button", { type: "button", class: "btn", onclick: () => $("dlg").close() }, "Lukk")),
  );
  (($("dlg").className = "sg"), $("dlg").showModal());
  if (one) $("sug-" + one.id).scrollIntoView({ block: "nearest" });
}
// The choices at left that would hide the rows are let go, and the period is made wide enough to hold them.
function follow(list) {
  S.focus = new Set(list.map((a) => a.id));
  const own = qOf()?.kinds;
  // Without a suggestion the question's own kinds hold again
  if (!list.length && own) S.kinds = new Set(own.map((n) => A.kinds.findIndex((k) => k[0] === n)).filter((i) => i >= 0));
  if (list.length) {
    S.kinds = new Set(A.kinds.map((_, i) => i));
    S.cf = {};
    S.dep = S.area = S.q = S.only = "";
    CTX = ctx0();
    playOut();
    carry();
    const sp = list.map((a) => a.span).filter(Boolean);
    if (list[0].m) {
      A.m = list[0].m;
      S.from = A.from;
      S.to = S.t = A.to;
      S.city = "";
      sources();
    }
    if (sp.length) {
      S.from = Math.min(...sp.map((s) => s[0]));
      S.to = S.t = Math.max(...sp.map((s) => s[1]));
    }
    playing = false;
    S.tf = null;
  }
  rail();
  bar();
  shown = 60;
  apply();
  // On a phone the table stands below the screen
  if (list.length && innerWidth < 761) $("foc").scrollIntoView({ block: "start", behavior: calm ? "auto" : "smooth" });
}
