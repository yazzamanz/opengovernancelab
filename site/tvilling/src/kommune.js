/* ---- One kommune, locked: the choice stays on every surface and at the next visit, and the surface «Kommune» becomes that kommune's own desk. ---- */
let KMD = null,
  KMX = {},
  deskKey = "";
const lockR = () => (store.lock ? KS.rows.find((r) => r.id === "k" + store.lock) || null : null),
  /* The kommune Min kommune is made for. From a shared link it is the link's, and the reader's own choice stays as it was (issue #1301). */
  minC = () => (minAt && !minAt.includes(",") ? minAt : store.lock || ""),
  minR = () => (minC() ? KS.rows.find((r) => r.id === "k" + minC()) || null : null),
  isDesk = () => (A.id === "min" || A.id === "krav") && A.views[S.view][1] === "desk",
  ctx0 = () => (store.lock ? { place: store.lock } : {}),
  kmOf = (c) => KMX[c.slice(0, 2)]?.[c] || null,
  TIC = [
    "aud",
    "book",
    "child",
    "cane",
    "hand",
    "child",
    "home",
    "aud",
    "tema",
    "coin",
    "send",
    "cloud",
    "tema",
    "star",
    "warn",
    "bulb",
    "coin",
    "org",
  ],
  PLW = [
    "blant de laveste på samme størrelse",
    "lavere enn de fleste på samme størrelse",
    "omtrent som de fleste på samme størrelse",
    "høyere enn de fleste på samme størrelse",
    "blant de høyeste på samme størrelse",
  ],
  SZ = (z) => KMD.z[z].replace(" og flere", "") + " innbyggere" + (/ og flere$/.test(KMD.z[z]) ? " eller flere" : ""),
  /* The years a figure has, and the first and the last of them in words */
  yrs = (id) => KMD.f[id].y,
  yrsW = (id) => yrs(id)[0] + " til " + yrs(id).at(-1),
  /* The mark that comes with each topic, "Forslag fra KI (model, 26.12.2026). Ikke validert.", in the page's own form */
  kibT = (what, mark) => {
    const m = /\(([^,()]+), (\d+)\.(\d+)\.(\d{4})\)/.exec(mark || "");
    return m ? kib(what, say(num([m[4], m[3].padStart(2, "0"), m[2].padStart(2, "0")].join("-"))), m[1]) : kib(what);
  };
async function getKm(c) {
  KMD ||= await getF("km.json");
  const low = KMD.o["fh-low-income-children"];
  if (low) low[0] = LOW3;
  const k = c.slice(0, 2);
  KMX[k] ||= await getF("km-" + k + ".json");
  return KMX[k][c];
}
function lockTo(code, stay) {
  if (code) {
    store.lock = code;
    if (stedL().length) delete store.flt.Kommune.sted; // one kommune to work with, and not beside others
  } else delete store.lock;
  delete store.wide;
  CTX = { ...CTX };
  if (code) CTX.place = code;
  else delete CTX.place;
  HOME = code ? "k" + code : "";
  const s = $("lock");
  if (s) {
    s.value = code || "";
    s.closest("label").classList.toggle("on", !!code);
  }
  if (!stay) {
    sel = null;
    deskKey = "";
    $("dlg").open && $("dlg").close();
    goMin(code);
  } else goMin(code, 1);
  navMark();
  keep();
  if (!stay)
    toast(
      code ? komName(code) + " er låst. Alt du åpner nå, handler om denne kommunen." : "Du ser alle kommuner igjen.",
      ...(code ? [el("button", { type: "button", onclick: () => lockTo("") }, "Lås opp")] : []),
    );
}
/* The rules a kommune has to follow: those its services rest on, those with possible duties for kommuner, its own regulations, and the guidance to them. */
let RELV = null;
const relv = (i) => {
  if (!RELV) {
    const D = DATA.docs;
    RELV = new Set();
    surf("tjenester").rows.forEach((r) => {
      if (r.kind === 0 || r.kind === 2) r.base.forEach((d) => RELV.add(d));
    });
    for (const k in KOM.duty) RELV.add(+k);
    const g = [];
    DATA.links.forEach(([a, b]) => {
      if (D[a][1] === 2 && RELV.has(b)) g.push(a);
      if (D[b][1] === 2 && RELV.has(a)) g.push(b);
    });
    g.forEach((x) => RELV.add(x));
    D.forEach((d, j) => {
      if (d[1] === 3) {
        const q = DATA.services.find((q) => q[4] === d[4].split(":")[1]);
        if (q && q[2] !== "stat" && q[2] !== "fylkeskommune") RELV.add(j);
      }
    });
  }
  return RELV.has(i);
};
/* A rule with a passed change that begins before the end of January */
const soonOf = (d) => (comeBy().get(d) || []).some((x) => x <= NY + 30),
  /* The rules of a list (the rows of Min kommune) that change before the end of January, in two: those behind the kommune's services, as the
     desk counts them under «Endres i januar», and the rest, which rest on no kommunal service (most hold a possible duty for kommuner). One count for both (issue #1320). */
  janSplit = (c, L = []) => {
    const svc = [...new Set(KMD.t.flatMap((_, k) => topic(k, c).com))].filter(soonOf),
      on = new Set(svc);
    return [svc, [...new Set(L)].filter((d) => soonOf(d) && !on.has(d))];
  };
/* The state's grant (rammetilskudd) to the kommune, in 1000 kr, and its change from the proposal in October, in words. The desk and the rows of Min kommune say the same (issue #1320). */
const grantKr = (g) => (g?.[0] != null ? nf(g[0] / 1000, g[0] < 1e5 ? 1 : 0) + " mill. kr" : null),
  grantChange = (g) => (g?.[1] == null ? "ikke oppgitt" : g[1] ? (g[1] > 0 ? "+" : "−") + krn(Math.abs(g[1]) * 1000) : "nei");
function placeRow(r) {
  const L = r.i != null ? [r.i] : typeof r.doc === "number" ? [r.doc] : r.doc?.i != null ? [r.doc.i] : r.base || [];
  return L.some(relv) || !!r.places?.has(komAt(S.place));
}
const comeBy = () =>
  (comeBy.m ||= DATA.coming.reduce(
    (m, c) => (c[0] != null && c[0] > TODAY && (m.get(c[1]) || m.set(c[1], []).get(c[1])).push(c[0]), m),
    new Map(),
  ));
/* What the next change is, in words, and where Lovdata has it. A day alone was read as the day we last changed something here (the owner, 30 December 2026).
   L: the rules the day comes from. own: the row is that rule itself, so its name is not said again. act: only what this act changes. */
function nextOf(L, day, own, act) {
  const C = DATA.coming.filter((c) => c[0] === day && L.includes(c[1]) && (!act || c[2] === act));
  if (day == null || !C.length) return null;
  const i = C[0][1],
    mine = C.filter((c) => c[1] === i),
    more = new Set(C.map((c) => c[1])).size - 1,
    K = [...new Set(mine.flatMap((c) => c[3]))],
    only = (k) => K.every((x) => x === k),
    names = [...new Set(mine.flatMap((c) => (c[6] || []).map((p) => p[0])))],
    secs = [...names.filter((n) => n[0] === "§"), ...names.filter((n) => n[0] !== "§")], // the sections before a chapter's long heading
    which = secs.slice(0, 2).join(", ") + (secs.length > 2 ? " og " + nf(secs.length - 2) + " til" : ""),
    // The change is in force already, and counts for what happens from that day
    effect = mine.every((c) => c[7]?.length && c[7].every((t) => t === "effect")),
    does = effect ? "får virkning" : only("repeal") ? (which ? "oppheves" : "noe oppheves") : only("add") ? "kommer til" : "endres",
    what = mine.some((c) => c[3].includes("ends") && !c[6]?.length)
      ? "siste dag den gjelder"
      : only("ends")
        ? "siste dag for " + which // only these parts end, not the whole rule
        : K.includes("starts") || only("amending_act")
          ? "begynner å gjelde"
          : only("starts_in_part")
            ? "flere deler begynner å gjelde"
            : which
              ? which + " " + does
              : does,
    by = mine.find((c) => ltUrl(c[2]));
  return {
    name: own ? "" : lawN2(DATA.docs[i][0]),
    what: (own ? what[0].toUpperCase() + what.slice(1) : what) + (more ? ", og " + nf(more) + (more === 1 ? " regel til" : " regler til") : ""),
    url: by ? ltUrl(by[2]) : hrefs(DATA.docs[i])[1],
    from: by ? by[5] || act2(by[2]) : "",
  };
}
const nextSay = (r) => {
    const w = r.nextWhat?.();
    return say(r.next) + (w ? ": " + (w.name ? w.name + ", " : "") + w.what : "");
  },
  NEXTTIP =
    "Den første vedtatte endringen i regelen, eller i en av reglene tjenesten bygger på. Datoen står i Lovdatas egne opplysninger om regelen. Lenken under datoen går til Lovdata.";
/* One topic, put together from the figures, the services, the rules and what is coming */
function topic(k, c) {
  const T = KMD.t[k],
    V = surf("tjenester").rows,
    i = komAt(c),
    pg = new Set(KOM.page[i]),
    fm = new Set(KOM.form[i]),
    at = new Map(KOM.stid.map((s, j) => [s, j])),
    sv = V.map((r, j) => [r, at.get(DATA.services[j][4])])
      .filter(([r]) => r.kind !== 3 && r.kind !== 1 && T.area.includes(r.area))
      .map(([r, j]) => [r, j != null && pg.has(j) ? "Nettside" : j != null && fm.has(j) ? "Skjema" : "", j]),
    rules = [...new Set([...T.laws, ...sv.flatMap(([r]) => r.base)])],
    own = KOM.law[i].filter(([d]) => rules.includes(d)),
    com = rules.filter((d) => comeBy().has(d)).sort((a, b) => Math.min(...comeBy().get(a)) - Math.min(...comeBy().get(b)));
  return { T, sv, rules, own, com };
}
const fdef = (id) => KOM.fig.find((f) => f[0] === id),
  fval = (id, v) => {
    const f = fdef(id);
    return v == null
      ? "–"
      : nf(v, f[6]) + (f[5] ? " " + f[5] : /tusen/i.test(f[1] + f[2]) ? "" : f[1].includes("kr") || /kroner/i.test(f[2]) ? " kr" : "");
  },
  f5 = (M, id) => {
    const q = M.f[id];
    return q?.[4] ?? null;
  },
  secs = (L) =>
    L.length
      ? el(
          "span",
          { class: "soft" },
          " ",
          L.flatMap(([d, n], j) => [j ? ", " : "", wbtn(lawN2(DATA.docs[d][0]) + " " + parN(n), { t: "law", k: WK(0, DATA.docs[d]) })]),
        )
      : null,
  claim = (c) => [c[0], secs(c[1])];
/* Own figure among kommuner of the same size: the pale band holds four of five, the strong band the half in the middle, the line is the one in the middle */
function strip(M, id) {
  const s = KMD.f[id].s[M.z],
    v = f5(M, id),
    c = KMD.f[id].c;
  if (!s || v == null) return null;
  const P = [s[0], s[4], v, ...(c != null ? [c] : [])],
    lo = Math.min(...P),
    hi = Math.max(...P),
    pad = (hi - lo) * 0.06 || 1,
    X = (x) => ((x - lo + pad) / (hi - lo + 2 * pad)) * 100,
    ns = "http://www.w3.org/2000/svg",
    g = document.createElementNS(ns, "svg"),
    add2 = (t, a, cl2) => {
      const e = document.createElementNS(ns, t);
      for (const k in a) e.setAttribute(k, a[k]);
      e.setAttribute("class", cl2);
      g.append(e);
    };
  g.setAttribute("class", "strip");
  g.setAttribute("role", "img");
  g.setAttribute(
    "aria-label",
    fval(id, v) + ". Den i midten av kommuner på samme størrelse har " + fval(id, s[2]) + (c != null ? ". Landet: " + fval(id, c) : ""),
  );
  add2("rect", { x: X(s[0]) + "%", y: 7, width: Math.max(1, X(s[4]) - X(s[0])) + "%", height: 4, rx: 2 }, "s1");
  add2("rect", { x: X(s[1]) + "%", y: 6, width: Math.max(1, X(s[3]) - X(s[1])) + "%", height: 6, rx: 2 }, "s2");
  add2("rect", { x: X(s[2]) + "%", y: 3, width: 1.5, height: 12 }, "s3");
  add2("circle", { cx: X(v) + "%", cy: 9, r: 5 }, "s4");
  return g;
}
function spark(M, id) {
  const a = M.f[id]?.[2] || [],
    b = KMD.f[id].cy,
    ok = a.filter((v) => v != null);
  if (ok.length < 2) return null;
  const all = [...ok, ...b.filter((v) => v != null)],
    lo = Math.min(...all),
    hi = Math.max(...all),
    X = (j) => 4 + j * 28,
    Y = (v) => 24 - ((v - lo) / (hi - lo || 1)) * 20,
    ns = "http://www.w3.org/2000/svg",
    g = document.createElementNS(ns, "svg");
  g.setAttribute("viewBox", "0 0 " + (8 + (a.length - 1) * 28) + " 28");
  g.setAttribute("class", "spk");
  g.setAttribute("role", "img");
  g.setAttribute("aria-label", yrsW(id) + ": " + a.map((v) => fval(id, v)).join(", "));
  for (const [L, c] of [
    [b, "p2"],
    [a, "p1"],
  ]) {
    const p = document.createElementNS(ns, "polyline");
    p.setAttribute(
      "points",
      L.map((v, j) => (v == null ? null : X(j) + "," + Y(v)))
        .filter(Boolean)
        .join(" "),
    );
    p.setAttribute("class", c);
    g.append(p);
  }
  return g;
}
const oval = (o, d) => (o[1] == null ? "–" : typeof o[1] === "number" ? nf(o[1], 1) + (d[6] ? " " + d[6] : "") : String(o[1]));
/* What stands out: a program picks the figures furthest from the middle of the size group, at most one from each topic */
function standOut(M) {
  const L = [];
  KMD.t.forEach((T, k) => {
    let b = null;
    for (const id of T.f) {
      const q = M.f[id],
        s = KMD.f[id].s[M.z],
        v = f5(M, id);
      if (!q || q[3] || v == null || !s || !(q[0] === 0 || q[0] === 4)) continue;
      const d = Math.abs(v - s[2]) / (s[3] - s[1] || Math.abs(s[2]) || 1) + (KMD.f[id].h ? 1 : 0);
      if (!b || d > b.d) b = { d, id, k, v, s, hi: q[0] === 4 };
    }
    if (b) L.push(b);
  });
  return L.sort((a, b) => b.d - a.d);
}
function deskDraw() {
  if (isEasy()) return easyDraw();
  if (isLand()) return landDraw();
  $("stage").classList.remove("ez");
  $("app").classList.remove("ez");
  const B = $("desk"),
    on = isDesk();
  B.hidden = !on;
  $("app").classList.toggle("notime", !!A.notime || on);
  $("stage").classList.toggle("dsk", on);
  $("app").classList.toggle("onde", on);
  if (!on) return;
  if (A.id === "krav") return kravDraw(B);
  B.setAttribute("aria-label", "Kommunen din");
  const c = minC(),
    r = minR();
  if (!r) {
    deskKey = "";
    B.replaceChildren(
      el(
        "div",
        { class: "dkp" },
        el("h2", {}, "Hvilken kommune jobber du med?"),
        el("p", { class: "soft" }, "Velg den én gang. Da handler alle flatene om den, også neste gang du kommer hit."),
        lockSel("lock2"),
      ),
    );
    return;
  }
  const M = kmOf(c);
  if (!M || !KMD) {
    B.replaceChildren(el("p", { class: "soft", role: "status" }, "Henter " + r.name + " …"));
    getKm(c)
      .then(() => {
        deskKey = "";
        if (isDesk()) {
          deskDraw();
          figures();
        }
      })
      .catch(() => B.replaceChildren(el("p", {}, "Tallene for kommunen kom ikke fram. Last siden på nytt.")));
    return;
  }
  if (cards(B, M, c)) return;
  if (deskKey === c) return;
  deskKey = c;
  const i = komAt(c),
    so = standOut(M).slice(0, 6),
    T2 = KMD.t.map((_, k) => topic(k, c)),
    hv = KOM.law[i],
    svN = svcOf(i),
    own = new Map(hv),
    all = [...new Set(T2.flatMap((t) => t.com))].sort((a, b) => (own.get(b) || 0) - (own.get(a) || 0) || docRow(b).size - docRow(a).size),
    jan = janSplit(c)[0],
    nyt = all.filter((d) => jan.includes(d)),
    near = nyt.length ? nyt : all,
    op = (k, tab) => openWin({ t: "tema", k, c, tab }),
    g = M.g;
  B.replaceChildren(
    el(
      "header",
      { class: "dkh" },
      el("h2", {}, r.name),
      el(
        "p",
        { class: "soft" },
        [r.fylke, nf(r.people) + " innbyggere", "sammenlignes med kommuner med " + SZ(M.z)].filter(Boolean).join(" · "),
      ),
      el(
        "span",
        { class: "saym" },
        kib("KI har koblet sidene og reglene til tjenestene og temaene. Tallene er kildenes egne.", WHEN, MIXED),
        el("small", { class: "kiw how" }, "KI har koblet sidene og reglene til tjenestene."),
      ),
    ),
    el(
      "p",
      { class: "soft tipl" },
      "Kryss av i tabellen under for å velge hva bildet skal vise. Trykk på noe for å se detaljene til høyre.",
    ),
    ...[kravCard()].filter(Boolean),
    el(
      "div",
      { class: "dk3" },
      el(
        "section",
        { class: "dkc" },
        el("h3", {}, "Dette skiller seg ut"),
        el("p", { class: "soft" }, "Tallene som ligger lengst fra midten av kommuner på samme størrelse. Et avvik er ikke en feil."),
        so.length
          ? el(
              "ul",
              {},
              so.map((q) => {
                const a = KMD.f[q.id][q.hi ? "h" : "l"];
                return el(
                  "li",
                  {
                    class: "hit",
                    onclick: (e) => {
                      if (!e.target.closest("a,button")) op(q.k);
                    },
                  },
                  el(
                    "button",
                    { type: "button", class: "dkr", onclick: () => op(q.k) },
                    el("span", {}, fdef(q.id)[1]),
                    strip(M, q.id),
                    el("b", {}, fval(q.id, q.v)),
                  ),
                  el("p", { class: "soft" }, up1(PLW[M.f[q.id][0]]) + ". Midten er " + fval(q.id, q.s[2]) + "."),
                  a
                    ? el(
                        "div",
                        { class: "kq" },
                        kibT("Forslag fra KI til spørsmål. Ikke kontrollert.", KMD.t[q.k].mark),
                        el("span", {}, a[0][0]),
                      )
                    : null,
                );
              }),
            )
          : el("p", {}, "Ingen tall ligger blant de høyeste eller laveste."),
      ),
      el(
        "section",
        { class: "dkc" },
        el("h3", {}, nyt.length ? "Endres i januar (" + nf(nyt.length) + ")" : "Endres framover (" + nf(all.length) + ")"),
        el("p", { class: "soft" }, "Regler bak kommunale tjenester. De " + r.name + " har egne forskrifter etter, står først."),
        el(
          "ul",
          {},
          near
            .slice(0, 7)
            .map((d) =>
              el(
                "li",
                {},
                wbtn(lawN2(DATA.docs[d][0]), { t: "law", k: WK(0, DATA.docs[d]), tab: "kommer" }),
                el(
                  "span",
                  { class: "soft" },
                  " " +
                    say(Math.min(...comeBy().get(d))) +
                    (own.get(d) ? " · " + nf(own.get(d)) + (own.get(d) === 1 ? " egen forskrift" : " egne forskrifter") : ""),
                ),
              ),
            ),
        ),
        el(
          "button",
          { type: "button", class: "btn", onclick: () => openWin({ t: "kmreg", c, tab: "kommer" }) },
          "Se alle (" + nf(all.length) + ")",
        ),
      ),
      el(
        "section",
        { class: "dkc" },
        el("h3", {}, bY("Penger fra staten i {Y}")),
        g[0] != null ? el("p", { class: "big" }, grantKr(g)) : el("p", {}, "Ikke i dataene."),
        g[0] != null
          ? el(
              "ul",
              {},
              el("li", {}, "Delt på innbyggerne i " + KS.now + ": ", el("b", {}, nf((g[0] * 1000) / r.people) + " kr")),
              el(
                "li",
                {},
                "Endret fra regjeringens forslag i oktober: ",
                el("b", {}, grantChange(g)),
              ),
              M.rb == null || !rbOn()
                ? null // the register was not read: nothing is said
                : el(
                    "li",
                    {},
                    el("span", { title: ROBEKIS }, "ROBEK-listen per " + rbOn() + ": "),
                    el("b", {}, M.rb ? "sto på listen" : "sto ikke på listen"),
                    " ",
                    rbLink(),
                  ),
              M.b
                ? el(
                    "li",
                    {},
                    "Vedlikehold av egne bygg i " + M.b[0] + ": ",
                    el("b", {}, nf(M.b[2]) + " kr per m²"),
                    el("span", { class: "soft" }, " Landet uten Oslo: " + nf(M.b[3]) + " kr"),
                  )
                : null,
            )
          : null,
        g[3] ? out(g[3], "Rundskrivet fra departementet") : null,
        el("h3", {}, "Egne regler og tjenester"),
        el(
          "div",
          { class: "two3" },
          el(
            "button",
            { type: "button", class: "bigb", onclick: () => openWin({ t: "kmreg", c }) },
            el("b", {}, DATA.kom.m.local[c] ? nf(DATA.kom.m.local[c][Object.keys(DATA.kom.m.local[c]).sort().pop()]) : "–"),
            "lokale forskrifter",
          ),
          el(
            "button",
            { type: "button", class: "bigb", onclick: () => kindSet(1) },
            el("b", {}, svN ? nf(svN) : "–"),
            svN ? "tjenester funnet" : "Tjenestene er ikke lest",
          ),
        ),
      ),
    ),
    el("h3", { class: "dkt" }, "Alle temaene"),
    el(
      "p",
      { class: "soft lg" },
      el("i", { class: "l4" }),
      r.name,
      el("i", { class: "l3" }),
      "Den i midten",
      el("i", { class: "l2" }),
      "Halvparten ligger her",
      el("i", { class: "l1" }),
      "Fire av fem ligger her",
    ),
    el(
      "div",
      { class: "dkg" },
      KMD.t.map((T, k) => {
        const q = T2[k],
          F = [...T.f]
            .filter((id) => f5(M, id) != null && KMD.f[id].s[M.z])
            .sort(
              (a, b) =>
                Math.abs((M.f[b][0] < 0 ? 2 : M.f[b][0]) - 2) - Math.abs((M.f[a][0] < 0 ? 2 : M.f[a][0]) - 2) ||
                (KMD.f[b].h ? 1 : 0) - (KMD.f[a].h ? 1 : 0),
            )
            .slice(0, 3),
          fnd = q.sv.filter((s) => s[1]).length;
        return el(
          "button",
          { type: "button", class: "dkc tl", "data-k": k, onclick: () => op(k) },
          el("span", { class: "th" }, ico(TIC[k], 18), el("b", {}, T.n)),
          ...F.map((id) => el("span", { class: "fg" }, el("span", {}, fdef(id)[1]), el("b", {}, fval(id, f5(M, id))), strip(M, id))),
          el(
            "span",
            { class: "ft" },
            [
              T.f.length + " tall",
              q.sv.length && svN ? nf(fnd) + " av " + nf(q.sv.length) + " tjenester funnet" : null,
              q.com.length ? nf(q.com.length) + (q.com.length === 1 ? " regel endres" : " regler endres") : null,
            ]
              .filter(Boolean)
              .join(" · "),
          ),
        );
      }),
    ),
  );
}
const lockSel = (id) =>
  el(
    "select",
    { class: "f", id, "aria-label": "Lås til en kommune", onkeydown: askFirst, onchange: (e) => lockTo(e.target.value) },
    el("option", { value: "" }, id === "lock" ? "Alle kommuner" : "Velg kommune"),
    KS.rows
      .filter((r) => r.level === "k")
      .sort((a, b) => a.name.localeCompare(b.name, "nb"))
      .map((r) => el("option", { value: r.code, selected: store.lock === r.code ? "" : null }, r.name)),
  );
const figBox = (id, M, T, code, plain) => {
  const f = fdef(id),
    m = M.f[id],
    v = f5(M, id),
    s = KMD.f[id].s[M.z],
    hi = m?.[0] >= 3,
    lo = m?.[0] >= 0 && m[0] <= 1,
    ask = hi ? KMD.f[id].h : lo ? KMD.f[id].l : null;
  return el(
    "section",
    { class: "fgr" },
    el("div", { class: "fgh" }, el("h4", {}, f[2]), el("b", {}, fval(id, v))),
    el(
      "div",
      { class: "fgs" },
      el(
        "div",
        {},
        strip(M, id),
        el(
          "p",
          { class: "soft" },
          v == null
            ? "Kommunen har ikke tall for dette."
            : [
                m[0] >= 0 ? up1(PLW[m[0]]) : null,
                s ? "midten er " + fval(id, s[2]) : null,
                KMD.f[id].c != null ? "landet " + fval(id, KMD.f[id].c) : null,
              ]
                .filter(Boolean)
                .join(", ") +
                ". Tall for " +
                f[7] +
                ". ",
          m?.[3] ? "Tallet kan være feil rapportert. " : "",
          id === "hjemmebesok" && v > 100 ? "Tallet er over 100 prosent hos SSB. Vi har ikke funnet forklaringen. " : "",
          out(KMD.f[id].u.replace("{code}", code), "SSB, tabell " + f[8]),
        ),
      ),
      plain ? null : el("div", {}, spark(M, id), spark(M, id) ? el("p", { class: "soft" }, yrsW(id) + ". Stiplet er landet.") : null),
    ),
    ask
      ? el(
          "div",
          { class: "kq" },
          kibT("Forslag fra KI. Ikke kontrollert.", T.mark),
          el(
            "div",
            {},
            ask.map((c) => el("p", {}, claim(c))),
          ),
        )
      : null,
  );
};
/* The deep study of one topic in one kommune */
Object.assign(WT2, {
  async tema(x) {
    const M = await getKm(x.c),
      T = KMD.t[x.k],
      q = topic(x.k, x.c),
      nm = komName(x.c),
      O = M.o.filter((o) => KMD.o[o[0]][2] === x.k),
      ahead = T.ah.filter((g) => g[5] >= new Date().toISOString().slice(0, 10)),
      grants = T.gr.filter((g) => !g[6] || g[6] >= new Date().toISOString().slice(0, 10)),
      fnd = q.sv.filter((s) => s[1]),
      not = q.sv.filter((s) => !s[1]);
    if (!KLINK)
      try {
        KLINK = await getF("kom-lenker.json");
      } catch {
        KLINK = {};
      }
    const R = new Set(q.rules),
      lok = (await readLok(x.c))?.filter((l) => l[3].some((b) => R.has(docOf(b[0])))),
      read = svcOf(komAt(x.c)) > 0;
    const fig = (id) => figBox(id, M, T, x.c);
    return {
      r: null,
      A,
      type: nm,
      name: T.n,
      sub: T.cov,
      ai: [
        "",
        "KI har koblet sidene og reglene til tjenestene, og skrevet spørsmålene, det dere avgjør og veivalgene. Tallene er kildenes egne.",
        WHEN,
        MIXED,
      ],
      facts: [
        ["Tall", nf(T.f.length)],
        ["Tjenester funnet", read ? nf(fnd.length) + " av " + nf(q.sv.length) : "Ikke lest"],
        ["Lokale forskrifter", lok ? nf(lok.length) : "Ikke lest"],
        ["Regler bak", nf(q.rules.length)],
        ["Regler som endres", nf(q.com.length)],
      ],
      go: [],
      raw: {
        kommune: nm,
        tema: T.n,
        tall: T.f.map((id) => ({
          hva: fdef(id)[2],
          aar: yrs(id),
          verdier: M.f[id]?.[2],
          enhet: fdef(id)[5],
          midt_i_storrelsesgruppen: KMD.f[id].s[M.z]?.[2],
          landet: KMD.f[id].c,
          kilde: KMD.f[id].u.replace("{code}", x.c),
        })),
        utsikter: O.map((o) => ({ hva: KMD.o[o[0]][0], verdi: o[1], periode: o[2] })),
        tjenester: q.sv.map((s) => ({ navn: s[0].name, funnet: s[1] || (read ? "ikke funnet" : "ikke lest") })),
        lokale_forskrifter: lok ? lok.map((l) => l[0]) : "ikke lest",
      },
      tabs: [
        [
          "tall",
          "Tallene",
          T.f.length,
          [
            el("p", { class: "soft" }, "Sammenlignet med kommuner med " + SZ(M.z) + ". Tallene er SSBs. Spørsmålene er forslag fra KI."),
            ...T.f.map(fig),
          ],
        ],
        [
          "avgjor",
          "Hva dere avgjør",
          T.dec.length,
          [
            el(
              "div",
              { class: "aih" },
              kibT("Skrevet av KI fra lovene. Ikke kontrollert.", T.mark),
              el("h3", {}, "Dette kan kommunestyret avgjøre"),
            ),
            el("p", { class: "soft" }, "Det gjelder alle kommuner."),
            el(
              "ul",
              { class: "wl" },
              T.dec.map((c) => el("li", {}, claim(c))),
            ),
          ],
        ],
        [
          "vei",
          "Veivalg",
          T.ways.length,
          [
            el("div", { class: "aih" }, kibT("Forslag fra KI. Ikke kontrollert.", T.mark), el("h3", {}, "Ulike veier å gå")),
            el("p", { class: "soft" }, "De gjelder alle kommuner og er ikke laget for " + nm + " alene."),
            ...T.ways.map((w) =>
              el(
                "section",
                { class: "way" },
                ...w[0].map((c) => el("h4", {}, claim(c))),
                el(
                  "div",
                  { class: "two2" },
                  el(
                    "div",
                    {},
                    el("b", {}, "For"),
                    el(
                      "ul",
                      { class: "wl" },
                      w[1].map((c) => el("li", {}, claim(c))),
                    ),
                  ),
                  el(
                    "div",
                    {},
                    el("b", {}, "Mot"),
                    el(
                      "ul",
                      { class: "wl" },
                      w[2].map((c) => el("li", {}, claim(c))),
                    ),
                  ),
                ),
              ),
            ),
          ],
        ],
        // The words are the publisher's own. A scheme whose day is over is left out by the reader's own day, since the page can be older than that.
        grants.length
          ? [
              "penger",
              "Penger å søke om",
              grants.length,
              [
                el("h3", {}, "Tilskudd kommunen kan søke om"),
                el(
                  "p",
                  { class: "soft" },
                  "Teksten er hentet ord for ord fra sidene til dem som gir pengene, " +
                    say(num(grants[0][7])) +
                    ". Vi har valgt ut ordningene, og det kan finnes flere. Les vilkårene på siden før dere søker.",
                ),
                ...grants.map((g) =>
                  el(
                    "section",
                    { class: "way" },
                    el("h4", {}, out(g[2], g[0])),
                    el("p", {}, g[3]),
                    el("p", {}, g[4].join(" ")),
                    el("p", {}, el("b", {}, g[5])),
                    el("p", { class: "soft" }, "Kilde: " + g[1]),
                  ),
                ),
              ],
            ]
          : null,
        q.sv.length && read
          ? [
              "tj",
              "Tjenester",
              q.sv.length,
              [
                el(
                  "div",
                  { class: "aih" },
                  kib("KI har koblet sidene til tjenestene.", WHEN, MIXED),
                  el("h3", {}, "Funnet hos " + nm + " (" + nf(fnd.length) + ")"),
                ),
                el("p", { class: "soft" }, "«Ikke funnet» betyr at vi ikke har funnet den, ikke at den mangler."),
                ulist(
                  fnd,
                  (s) => [
                    wbtn(s[0].name, specOf(s[0])),
                    " ",
                    KLINK[x.c]?.[s[2]] ? out(KLINK[x.c][s[2]], s[1]) : el("span", { class: "soft" }, s[1]),
                  ],
                  60,
                ),
                el("h3", {}, "Ikke funnet (" + nf(not.length) + ")"),
                ulist(not, (s) => wbtn(s[0].name, specOf(s[0])), 20),
              ],
            ]
          : null,
        [
          "regler",
          "Regler",
          q.rules.length,
          [
            el("h3", {}, "Kommunens egne forskrifter" + (lok ? " (" + nf(lok.length) + ")" : "")),
            lok
              ? ulist(lok, (l) => [out("https://lovdata.no/dokument/" + l[2], l[0]), el("span", { class: "soft" }, " " + dn(l[1]))], 15)
              : notRead(),
            el(
              "div",
              { class: "aih" },
              kib("KI har koblet reglene til tjenestene. De mulige pliktene er " + dutyBy(), WHEN, MIXED),
              el("h3", {}, "Lover og forskrifter bak (" + nf(q.rules.length) + ")"),
            ),
            ulist(
              [...q.rules].sort((a, b) => docRow(b).size - docRow(a).size),
              (d) => [
                wbtn(DATA.docs[d][0], specOf(docRow(d))),
                KOM.duty[d]
                  ? el(
                      "span",
                      { class: "soft" },
                      " " + nf(KOM.duty[d]) + (KOM.duty[d] === 1 ? " mulig plikt" : " mulige plikter") + " for kommuner",
                    )
                  : null,
              ],
              30,
            ),
          ],
        ],
        q.com.length || ahead.length
          ? [
              "kommer",
              "Det som kommer",
              q.com.length + ahead.length,
              [
                // Not decided yet. The sentences are the publisher's own, and an item nobody has read again in time is left out.
                ahead.length ? el("h3", {}, "Ikke vedtatt ennå") : null,
                ahead.length
                  ? el("p", { class: "soft" }, "Vi har valgt ut sakene. Teksten er ord for ord fra kildene. Det kan finnes flere.")
                  : null,
                ...ahead.map((g) =>
                  el(
                    "section",
                    { class: "way" },
                    el("h4", {}, out(g[2], g[0])),
                    el("p", {}, g[3].map((s) => "«" + s + "»").join(" ")),
                    el("p", { class: "soft" }, "Kilde: " + g[1] + ", " + say(num(g[4]))),
                  ),
                ),
                ahead.length && q.com.length ? el("h3", {}, "Vedtatte endringer") : null,
                ulist(
                  q.com,
                  (d) => [
                    wbtn(DATA.docs[d][0], { t: "law", k: WK(0, DATA.docs[d]), tab: "kommer" }),
                    el(
                      "span",
                      { class: "soft" },
                      " " +
                        [...new Set(comeBy().get(d))]
                          .sort((a, b) => a - b)
                          .slice(0, 3)
                          .map(say)
                          .join(", "),
                    ),
                  ],
                  60,
                ),
              ],
            ]
          : null,
        O.length
          ? [
              "ut",
              "Utsikter og beredskap",
              O.length,
              [
                O.some((o) => KMD.o[o[0]][7])
                  ? el(
                      "div",
                      { class: "aih" },
                      kib("KI har koblet tallene til lovene. Tallene er kildenes egne.", WHEN, MIXED),
                      el("h3", {}, "Tallene, og kravet i loven"),
                    )
                  : null,
                el(
                  "ul",
                  { class: "wl" },
                  O.map((o) => {
                    const d = KMD.o[o[0]];
                    return el(
                      "li",
                      {},
                      d[0] + ": ",
                      el("b", {}, oval(o, d)),
                      el(
                        "span",
                        { class: "soft" },
                        " " +
                          (o[2] || "") +
                          (o[3] != null && typeof o[1] === "number" ? ". Landet: " + nf(o[3], 1) + (d[6] ? " " + d[6] : "") : "") +
                          ". ",
                      ),
                      d[7]
                        ? [wbtn(lawN2(DATA.docs[d[7][0]][0]) + " " + parN(d[7][1]), { t: "law", k: WK(0, DATA.docs[d[7][0]]) }), " "]
                        : null,
                      o[4] || d[4] ? out(o[4] || d[4], d[5] || "Kilden") : null,
                      d[3] ? el("p", { class: "soft" }, d[3]) : null,
                    );
                  }),
                ),
              ],
            ]
          : null,
      ].filter(Boolean),
    };
  },
  async kmreg(x) {
    const nm = komName(x.c),
      i = komAt(x.c);
    await getKm(x.c);
    const L = await readLok(x.c),
      own = new Map(KOM.law[i]),
      T2 = KMD.t.map((_, k) => topic(k, x.c)),
      com = [...new Set(T2.flatMap((t) => t.com))].sort((a, b) => (own.get(b) || 0) - (own.get(a) || 0) || docRow(b).size - docRow(a).size),
      old = [...(L || [])].sort((a, b) => (a[1] < b[1] ? -1 : 1));
    return {
      r: null,
      A,
      type: nm,
      name: "Reglene i " + nm,
      ai: ["", "KI har koblet reglene til kommunale tjenester. Forskriftene og det de bygger på, er fra Norsk Lovtidend.", WHEN, MIXED],
      go: [],
      facts: [
        ["Lokale forskrifter", L ? nf(L.length) : "Ikke lest"],
        ["Lover og forskrifter bak dem", nf(own.size)],
        ["Regler som endres", nf(com.length)],
      ],
      raw: {
        kommune: nm,
        lokale_forskrifter: L ? L.map((l) => ({ navn: l[0], dato: l[1], kilde: "https://lovdata.no/dokument/" + l[2] })) : "ikke lest",
      },
      tabs: [
        [
          "lok",
          "Lokale forskrifter",
          L?.length || 0,
          [
            el("p", { class: "soft" }, "Kunngjort i Norsk Lovtidend, nyeste først. Noen kan være avløst av nyere."),
            L
              ? ulist(L, (l) => [out("https://lovdata.no/dokument/" + l[2], l[0]), el("span", { class: "soft" }, " " + dn(l[1]))], 60)
              : notRead(),
          ],
        ],
        [
          "bak",
          "Lovene bak",
          own.size,
          [
            ulist(
              [...own].sort((a, b) => b[1] - a[1]),
              ([d, n]) => [
                wbtn(DATA.docs[d][0], specOf(docRow(d))),
                el("span", { class: "soft" }, " " + nf(n) + (n === 1 ? " forskrift" : " forskrifter")),
              ],
              60,
            ),
          ],
        ],
        [
          "kommer",
          "Det som kommer",
          com.length,
          [
            el("div", { class: "aih" }, kib("KI har koblet reglene til tjenestene.", WHEN, MIXED), el("h3", {}, "Regler som endres")),
            el(
              "p",
              { class: "soft" },
              "Vedtatte endringer i reglene bak kommunale tjenester. De kommunen har egne forskrifter etter, står først.",
            ),
            ulist(
              com,
              (d) => [
                wbtn(DATA.docs[d][0], { t: "law", k: WK(0, DATA.docs[d]), tab: "kommer" }),
                el(
                  "span",
                  { class: "soft" },
                  " " + say(Math.min(...comeBy().get(d))) + (own.get(d) ? " · " + nf(own.get(d)) + " egne forskrifter" : ""),
                ),
              ],
              60,
            ),
          ],
        ],
        [
          "eldst",
          "Eldste egne",
          Math.min(20, old.length),
          [
            el("p", { class: "soft" }, "De eldste først. Spør om de fortsatt trengs."),
            ulist(old.slice(0, 20), (l) => [
              out("https://lovdata.no/dokument/" + l[2], l[0]),
              el("span", { class: "soft" }, " " + dn(l[1])),
            ]),
          ],
        ],
      ],
    };
  },
});
/* The services found at a kommune. None at all means that its pages were not read, and not that it has none. */
const svcOf = (i) => {
  // a service of the fylkeskommune or the state may have been found too, but it is not in the table of what kommuner do
  const own = (svcOf.own ||= new Set(
    surf("tjenester").rows.flatMap((r, j) => (r.kind === 0 || r.kind === 2 ? [KOM.stid.indexOf(DATA.services[j][4])] : [])),
  ));
  return new Set([...KOM.page[i], ...KOM.form[i]].filter((k) => own.has(k))).size;
};
/* The kommune's own regulations: null when the file did not come, and that is not the same as none. */
const readLok = async (c) => {
  try {
    return (await getF("lok-" + c.slice(0, 2) + ".json"))[c] || [];
  } catch {
    return null;
  }
};
const notRead = () => el("p", {}, "Forskriftene kom ikke fram. Lukk vinduet og åpne det igjen for å prøve på nytt.");
/* The figures in the left bar are the kommune's own when one is locked */
function deskKpis() {
  const r = minR(),
    c = r.code,
    m = DATA.kom.m,
    i = komAt(c),
    L = m.local[c],
    P = m.people[c]?.["2040"],
    sp = KOM.fig.findIndex((f) => f[0] === "sparepenger"),
    v = KOM.v[sp]?.[i];
  return [
    [nf(r.people), "innbyggere" + (P != null ? ", " + sg(P, 1) + " % til 2040" : ""), null, "law"],
    [
      nf(m.old[c]["2040"], 1) + " %",
      "er 80 år eller eldre i 2040, " + nf(m.old[c][Object.keys(m.old[c]).sort()[0]], 1) + " % i dag",
      Object.keys(m.old[c])
        .sort()
        .map((y) => m.old[c][y]),
      "svc",
    ],
    v != null ? [nf(v, 1) + " %", "i sparepenger, av inntektene i " + fdef("sparepenger")[7], null, "in"] : null,
    [L ? nf(L[Object.keys(L).sort().pop()]) : "–", "lokale forskrifter", null, "reg"],
    svcOf(i) ? [nf(svcOf(i)), "tjenester vi har funnet", null, "guide"] : null, // none at all: the pages were not read
  ].filter(Boolean); // a figure that is missing is left out, and is never a nought
}
const rowLink = (o) => {
  const s = specOf(o);
  return s.t === "row" && o.links?.[1] ? el("span", {}, wbtn(o.name, s), " ", out(o.links[1], "Kilden")) : wbtn(o.name, s);
};
const faultCard = (f) =>
  el(
    "section",
    { class: "card" },
    el(
      "div",
      { class: "aih" },
      kib("KI har funnet feilen. Ordene fra loven er hentet fra kilden.", ...madeBy("six.json feil", "27. desember 2026")),
      el("h4", {}, wbtn(f.name, { t: "feil", k: +f.id.replace(/\D/g, "") })),
    ),
    el("p", {}, f.wrong),
    el("p", { class: "soft" }, "Forslag: " + f.fix),
    out(f.links[1], /lovdata/.test(f.links[1]) ? "Åpne stedet hos Lovdata" : "Åpne kilden"),
  );
const kommuneTab = (r) => {
  if (!r.places || r.sol) return null;
  const P2 = [...r.places].map(([k, [no, n]]) => [DATA.kom.rows[k], no, n]),
    nm = P2.filter((x) => x[1] != null),
    lo = P2.filter((x) => x[2]).sort((a, b) => b[2] - a[2]);
  return [
    "kommuner",
    "Kommuner",
    P2.length,
    [
      nm.length
        ? [
            el("h3", {}, "Teksten nevner " + nf(nm.length) + (nm.length === 1 ? " kommune" : " kommuner")),
            el("p", {}, nm.map((x) => x[0][1] + " (" + parN(x[1]) + ")").join(", ")),
          ]
        : null,
      lo.length
        ? [
            el("h3", {}, nf(lo.reduce((n, x) => n + x[2], 0)) + " lokale forskrifter bygger på den"),
            ulist(lo, (x) => x[0][1] + ": " + nf(x[2]), 30),
          ]
        : null,
    ],
  ];
};
/* The whole form, page by page, as its owner has published it. A picture: nothing can be filled in or sent. */
const drawn = async (i) => (await getF("skj-" + Math.floor(i / WD.per) + ".json"))[i % WD.per],
  LOOK = {
    3: "Kort svar",
    4: "Lengre svar",
    5: "Dato",
    6: "Klokkeslett",
    7: "Adresse",
    8: "Last opp fil",
    9: "Oppslag på person",
    10: "Oppslag på virksomhet",
    11: "Kart",
    12: "Et felt vi ikke kan tegne",
  };
function fieldDraw(f) {
  const [k, l, h, b, o, ff] = f,
    tg = [
      b & 1 ? el("span", { class: "tg" }, "Må fylles ut") : null,
      b & 2 ? el("span", { class: "tg" }, "Vises bare ved visse svar") : null,
    ];
  if (k === 0) return el("h4", {}, l, tg[1]);
  if (k === 1 || k === 2)
    return el(
      "div",
      { class: k === 2 ? "note2" : "txt" },
      linesOf(l).map((t) => el("p", {}, t)),
      linesOf(h).map((t) => el("p", {}, t)),
      tg[1],
    );
  const top = [l || b ? el("p", {}, el("b", {}, l || "Felt uten navn"), tg) : null, h ? el("p", { class: "soft" }, h) : null];
  if (ff)
    return el("div", { class: "grp" }, top, k === 17 ? el("p", { class: "soft" }, "Kan fylles ut flere ganger") : null, ff.map(fieldDraw));
  if (k >= 13 && k <= 15) {
    const li = (L) =>
      el(
        "ul",
        { class: k === 14 ? "many" : "one" },
        L.map((x) => el("li", {}, x)),
      );
    return el(
      "div",
      { class: "fld" },
      top,
      !o
        ? el("p", { class: "soft" }, "Skjemaet henter valgene selv.")
        : !o.length
          ? el("p", { class: "soft" }, "Skjemaet oppgir ingen valg.")
          : [
              li(o.slice(0, 12)),
              o.length > 12 ? el("details", {}, el("summary", {}, "Vis " + nf(o.length - 12) + " valg til"), li(o.slice(12))) : null,
            ],
    );
  }
  return el("div", { class: "fld" }, top, el("div", { class: "bx" + (k === 4 ? " tall" : "") }, LOOK[k] || LOOK[12]));
}
function formDraw(p, own) {
  const P3 = p.p.map((g, i) =>
    el(
      "section",
      { class: "paper", "data-p": i },
      el("p", { class: "soft" }, "Side " + (i + 1) + " av " + p.p.length),
      el("h3", {}, g[0] || "Side uten navn", g[1] ? el("span", { class: "tg" }, "Vises bare ved visse svar") : null),
      g[2].slice(g[2][0]?.[0] === 0 && g[2][0][1] === g[0] ? 1 : 0).map(fieldDraw),
    ),
  );
  return [
    el(
      "p",
      { class: "note2" },
      el("b", {}, "Forhåndsvisning. "),
      "Du kan ikke fylle ut eller sende noe her. Tegnet fra det " + (own || "eieren") + " har lagt ut åpent i Altinn " + dn(p.on) + ".",
    ),
    p.p.length > 1
      ? el(
          "div",
          { class: "tools" },
          el(
            "select",
            { class: "f", "aria-label": "Gå til side", onchange: (e) => P3[+e.target.value].scrollIntoView({ block: "start" }) },
            p.p.map((g, i) => el("option", { value: i }, i + 1 + ". " + (g[0] || "Side uten navn"))),
          ),
        )
      : null,
    ...P3,
  ];
}
