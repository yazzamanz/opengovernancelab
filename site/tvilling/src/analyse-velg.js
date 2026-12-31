/* ---- Analyser, the menu «Visualisering»: the figures one can choose there. None of them leaves the analysis. The figures that suit the axes stand first. The others need other
   axes, so each one says which it will put on. They are looked for when the menu is opened, among the axes the surface has. ---- */
const /* Kommune's other pictures (the map, the dots) are its own surface under the same tab, so its menu is the same whichever of them stands there */
  anaMenuOn = () => isAna() || A.id === "kommune",
  ANATHF = { stolpef: "bars", delt: "parts", rute: "grid", kakef: "pie", soyler: "cols", linjef: "fan", prikkf: "swarm", punktf: "scatter", rangf: "bars", spredt: "hist" },
  figThumb = (k) => ANATH[k] || ANATHF[k] || "ana";
Object.assign(THUMB, {
  parts: '<path class="a" d="M6 6h22v7H6zM6 17h30v7H6zM6 28h14v7H6z"/><path class="b" d="M28 6h14v7H28zM36 17h8v7h-8zM20 28h18v7H20z"/><path class="c" d="M42 6h12v7H42zM44 17h10v7H44zM38 28h16v7H38z"/>',
  grid: '<path class="a" d="M8 4h13v9H8zM39 16h13v9H39z"/><path class="b" d="M23.500 4h13v9h-13zM8 16h13v9H8zM23.500 28h13v9h-13z"/><path class="c" d="M39 4h13v9H39zM23.500 16h13v9h-13zM8 28h13v9H8zM39 28h13v9H39z"/>',
});
/* The first axes that give each figure that does not suit the ones now, changed as little as possible. S and the reckoning are put back as they were. */
function fOthers(n) {
  const was = { y: S.y, x: S.x, by: S.by, sz: S.sz, fig: S.fig },
    kept = [fNow.vis, fNow.k, fNow.sel, fNow.n],
    left = new Set(Object.keys(ANAFFIG).filter((k) => !n.figs.includes(k) && (!/^(soyler|linjef)$/.test(k) || n.XL.some((c) => c.as)))), // without a year or a month no search for them
    out = [],
    xNow = n.xm?.id || n.cat?.id || "rad",
    uniq = (L, ok) => [...new Set(L)].filter((v) => ok.some((c) => c.id === v)),
    bys = ["", ...new Set([(n.by || n.pb)?.id, ...n.F.by.slice(0, 2).map((h) => n.XL.find((c) => c.h === h && !c.as)?.id)].filter(Boolean))];
  for (const y of uniq([n.ym.id, ...n.F.try.map((t) => t[1]), ...n.YL.map((c) => c.id)], n.YL))
    for (const x of uniq([xNow, ...n.F.try.map((t) => t[2]), ...n.XL.map((c) => c.id), "rad", ...n.YL.map((c) => c.id)], [...n.XL, ...n.YL, { id: "rad" }]))
      for (const by of bys) {
        if (!left.size) break;
        Object.assign(S, { y, x, by, sz: "", fig: "" });
        const m = fNow();
        // An axis that does not go with the other is changed by the reckoning, and then it is no answer
        if ((m.xm?.id || m.cat?.id || "rad") !== x || ((m.by || m.pb)?.id || "") !== by || m.has.length < 2 || (m.G && m.G.length < 2)) continue;
        for (const k of m.figs) if (left.delete(k)) out.push({ k, t: fTitle(m), go: { y, x, by, sz: "" } });
      }
  Object.assign(S, was);
  [fNow.vis, fNow.k, fNow.sel, fNow.n] = kept;
  return out;
}
/* The same on Kommune, among its own ways to divide and the axes of the ready-made questions */
function kOthers(n) {
  const left = new Set(Object.keys(ANAFIG).filter((k) => !n.figs.includes(k))),
    out = [],
    T = [...kTries(), ...QS.kommune.flatMap(kTries)],
    has = (y, x) => {
      const Y = measOf(y),
        X = measOf(x);
      return Y && y !== x && (X ? !X.mix && X.level === Y.level : !(Y.level === "b" && ANAGRP.includes(x) && x !== "fylke") && !(x === "robek" && !rbOn()) && !(x === "tid" && Y.years.length < 2));
    },
    words = ANAX.map((a) => a[0]).filter((x) => x !== "sted"),
    pairs2 = [...[...words, ...T.map((t) => t[2])].map((x) => [A.m, x]), ...T.map((t) => [t[1], t[2]]), ...KS.meas.filter((m) => m.mix).flatMap((m) => words.map((x) => [m.id, x]))];
  for (const [y, x] of pairs2) {
    if (!left.size) break;
    if (!has(y, x)) continue;
    const Y = measOf(y);
    for (const k of figsFor({ ...anaQ(y, x), one: !!n.own, n: Y.level === n.Y.level ? n.G.length : 357 }))
      if (left.delete(k)) out.push({ k, t: anaTitle({ Y, X: measOf(x), x: measOf(x) ? "tall" : x }), go: { y, x } });
  }
  return out;
}
/* The menu, filled when it opens */
function anaMenu() {
  const n = anaNow(),
    on = isAna(),
    names = n.fl ? ANAFFIG : ANAFIG,
    one = (k, t, f) =>
      el(
        "button",
        {
          type: "button",
          "aria-pressed": on && k === n.fig,
          title: names[k][1],
          onclick: () => {
            $("vp").hidePopover();
            f(); // it draws the figure, and ANA.key then says which one stands there; without it a press in the table is not shown (detail)
            $("vb").focus();
          },
        },
        thumb(figThumb(k)),
        el("span", {}, names[k][0], t ? el("small", {}, t) : null),
      ),
    // The figure is put on after the axes, for a change of axes lets the page choose
    put = (k) => {
      S.fig = k;
      ANA.key = "";
      mark();
    },
    here = (k) => () => {
      if (!isAna()) anaSet(A.m, n.x === "tall" ? n.X.id : n.x);
      put(k);
    },
    other = ({ k, go }) => () => {
      playing = false;
      if (n.fl) {
        Object.assign(S, go, { fig: k });
        ANA.key = "";
        rail();
        apply();
      } else {
        anaSet(go.y, go.x);
        put(k);
      }
    },
    O = n.fl ? fOthers(n) : kOthers(n),
    part = (h, L) => (L.length ? [el("b", {}, h), el("div", { class: "vg" }, L)] : []);
  $("vp").replaceChildren(
    ...part("Passer til aksene du har valgt", n.figs.map((k) => one(k, "", here(k)))),
    ...part("Andre figurer, med nye akser", O.map((o) => one(o.k, o.t, other(o)))),
    ...(n.fl ? [] : viewParts((v) => v[1] !== "ana")),
  );
}
$("vp").addEventListener("beforetoggle", (e) => {
  if (e.newState === "open" && anaMenuOn()) anaMenu();
});
