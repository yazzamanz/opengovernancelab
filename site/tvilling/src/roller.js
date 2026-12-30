/* ---- Who does what: a role belongs to the tie between a body and a service or a law, never to the body alone. Each has its source, and what is not known is said. ---- */
const RO = [
    ["Ansvarlig departement", "a", "Har ansvaret for reglene"],
    ["Utfører", "u", "Gir tjenesten eller gjør vedtaket"],
    ["Klage til", "k", "Avgjør klagen din"],
    ["Tilsyn", "t", "Passer på at reglene blir fulgt"],
  ],
  NO = "Vet ikke",
  roOf = (r, i) => (r.ro[i].length ? r.ro[i] : [NO]),
  bodyT = (n) =>
    n === NO
      ? ""
      : /departementet$/.test(n)
        ? "Departement"
        : /nemnd|klageorgan|valgstyret/i.test(n)
          ? "Klageorgan"
          : /^Kommunen/.test(n)
            ? "Kommune"
            : /^Fylkes/.test(n)
              ? "Fylke"
              : /tilsyn/i.test(n)
                ? "Tilsyn"
                : /direktorat/i.test(n)
                  ? "Direktorat"
                  : /Domstol/.test(n)
                    ? "Domstol"
                    : /^Kan ikke/.test(n)
                      ? ""
                      : n === "Et annet organ"
                        ? ""
                        : "Statlig virksomhet",
  ROI = {
    a: '<path d="M4 20h16M5 20V10M10 20V10M14 20V10M19 20V10M3 10l9-6 9 6z"/>',
    u: '<path d="M8 11V6a2 2 0 0 1 4 0v5M12 10V4.500a2 2 0 0 1 4 0V12M8 9a2 2 0 0 0-4 0v5c0 4 3 7 7 7h1c4 0 7-3 7-7V8a2 2 0 0 0-3 0"/>',
    k: '<path d="M12 4v16M7 20h10M5 8h14M5 8l-3 6h6zM19 8l-3 6h6z"/>',
    t: '<circle cx="10.500" cy="10.500" r="6"/><path d="m15 15 5.500 5.500M8 10.500l2 2 3-4"/>',
  };
function addRoles() {
  Object.assign(ICO, Object.fromEntries(Object.entries(ROI).map(([k, v]) => ["ro" + k, v])));
  const T = surf("tjenester");
  T.rows.forEach((r, k) => (r.ro = SIX.ro[k]));
  const sh = T.cols[T.sort].h,
    at = T.cols.findIndex((c) => c.h === "Hvem gir den") + 1;
  T.cols.find((c) => c.h === "Hvem er den for").off = 1;
  T.cols.splice(
    at,
    0,
    ...RO.map(([h], i) => ({
      h: h,
      ki: 1,
      multi: 1,
      off: i === 0 ? 1 : undefined,
      vs: (r) => roOf(r, i),
      v: (r) => roOf(r, i).join(", "),
    })),
  );
  T.sort = T.cols.findIndex((c) => c.h === sh);
  T.views.splice(1, 0, ["Hvem gjør hva", "who", ""]);
  for (const u of U) if (u.dept) u.views.push(["Hvem gjør hva", "who", ""]);
  const self = (r) => r.ro[2].some((n) => /^(Kommunens egen|Kommunen selv|Klagenemnd i kommunen)/.test(n));
  T.actions.push(
    {
      id: "egenklage",
      name: (L) => nf(L.length) + " tjenester har klagen hos kommunen eller fylket selv",
      rows: self,
      fact: (L) =>
        "I " + nf(L.length) + " tjenester er det kommunen, eller en klagenemnd kommunen eller fylket har valgt, som avgjør klagen.",
      read: "Det er lovlig og kan gå raskt. Men den som klager, kan lure på om noen utenfra har sett på saken.",
      ask: "Se hvor ofte klager fører fram, og om nemnda har folk som ikke var med på vedtaket.",
    },
    {
      id: "videre",
      name: (L) => "I " + nf(L.length) + " tjenester er klagen flyttet fra departementet",
      rows: (r) => r.ro[4],
      fact: (L) => "Loven sier departementet i " + nf(L.length) + " tjenester. Departementet har gitt oppgaven videre til andre.",
      read: "Den som bare leser loven, sender klagen feil.",
      ask: "Sjekk at vedtaksbrev og nettsider sier hvem som avgjør nå, ikke bare det som står i loven.",
    },
  );
}
/* The picture: every service as a thread through the four roles */
function drawWho() {
  const all = A.dept
      ? surf("tjenester").rows.filter((r) => r.ro[0].includes(A.name))
      : A.id === "min" || A.alt
        ? vis.filter((r) => r.svc).map((r) => r.svc)
        : vis,
    sm = W < 640,
    cols = sm ? [1, 2, 3] : [0, 1, 2, 3],
    top = sm ? 98 : 104,
    foot = H - 12,
    n = all.length;
  $("say").replaceChildren(
    el("b", {}, "Hvem gjør hva i " + nf(n) + (n === 1 ? " tjeneste" : " tjenester")),
    "Hver tråd er tjenester. Fargen er hvem som gir dem. Trykk på et navn for å se bare dem.",
    sayMark(
      "KI har lest klagereglene og koblet tjenestene til lovene. Et program har funnet tilsynet i lovteksten. Det gjelder loven, og ikke alltid akkurat denne tjenesten.",
      "KI har lest rollene ut av lovene, og et program har funnet tilsynet.",
    ),
  );
  if (!n) {
    write("Ingen tjenester i utvalget.", W / 2, H / 2, { al: "center", soft: 1 });
    return;
  }
  const first = (r, i) => roOf(r, i)[0],
    lab = (i) => {
      const m = new Map();
      all.forEach((r) => {
        const k = first(r, i);
        m.set(k, (m.get(k) || 0) + 1);
      });
      const S2 = [...m].sort((a, b) => (a[0] === NO) - (b[0] === NO) || b[1] - a[1]),
        most = Math.max(4, Math.min(12, Math.floor((foot - top) / 34))),
        keep2 = S2.length > most ? [...S2.filter((x) => x[0] !== NO).slice(0, most - (m.has(NO) ? 2 : 1))] : S2.filter((x) => x[0] !== NO),
        K = new Set(keep2.map((x) => x[0])),
        rest = S2.filter((x) => x[0] !== NO && !K.has(x[0]));
      if (rest.length) keep2.push(["Andre", add(rest, (x) => x[1]), rest.map((x) => x[0])]);
      if (m.has(NO)) keep2.push([NO, m.get(NO)]);
      return keep2;
    },
    N = cols.map(lab),
    nm = (r, c) => {
      const k = first(r, cols[c]);
      return N[c].some((x) => x[0] === k) ? k : "Andre";
    };
  const run = !hot && (playing || S.t < S.to) && !A.notime ? new Set(all.filter(lit)) : null,
    H2 = hot?.who ? new Set(all.filter((r) => nm(r, hot.who[0]) === hot.who[1])) : run,
    gap = Math.min(14, ((foot - top) * 0.35) / Math.max(...N.map((x) => x.length))),
    bw = sm ? 8 : 11,
    X = (c) => (sm ? 6 + (c * (W - 20)) / 3.05 : W * [0.015, 0.27, 0.52, 0.765][c]),
    at = N.map((L) => {
      const u = (foot - top - gap * (L.length - 1)) / n;
      let y = top;
      return new Map(
        L.map(([k, v, o]) => {
          const q = { y, h: v * u, u, v, o, l: 0, r: 0 };
          y += v * u + gap;
          return [k, q];
        }),
      );
    });
  cols.forEach((i, c) => write(RO[i][0], X(c), top - 22, { b: 1, z: sm ? 13 : 14, halo: C.stage }));
  if (!sm) cols.forEach((i, c) => write(RO[i][2], X(c), top - 7, { z: 12, soft: 1, halo: C.stage, w: W * 0.22 }));
  const lw = (c) => {
    if (sm) return X(c) + bw;
    g.font = "600 13px system-ui,sans-serif";
    return (
      X(c) + bw + 8 + Math.min(W * 0.155, Math.max(...N[c].map((x) => g.measureText(x[0].replace("departementet", "dep.")).width))) + 46
    );
  };
  for (let c = 0; c < cols.length - 1; c++) {
    const P = new Map();
    all.forEach((r) => {
      const a = nm(r, c),
        b = nm(r, c + 1),
        k = a + "\u0001" + b + "\u0001" + r.color;
      const o = P.get(k) || { a, b, col: r.color, n: 0, on: 0 };
      o.n++;
      if (!H2 || H2.has(r)) o.on++;
      P.set(k, o);
    });
    const ia = N[c].map((x) => x[0]),
      ib = N[c + 1].map((x) => x[0]),
      x1 = lw(c),
      x2 = X(c + 1),
      m = (x1 + x2) / 2;
    [...P.values()]
      .sort((p, q) => ia.indexOf(p.a) - ia.indexOf(q.a) || ib.indexOf(p.b) - ib.indexOf(q.b) || p.col.localeCompare(q.col))
      .forEach((o) => {
        const a = at[c].get(o.a),
          b = at[c + 1].get(o.b),
          ya = a.y + a.r,
          yb = b.y + b.l,
          ha = o.n * a.u,
          hb = o.n * b.u;
        a.r += ha;
        b.l += hb;
        const band = (f, al) => {
          if (!f) return;
          const h1 = Math.max(0.7, ha * f),
            h2 = Math.max(0.7, hb * f);
          g.fillStyle = rgba(C[o.col], al);
          g.beginPath();
          g.moveTo(x1, ya);
          g.bezierCurveTo(m, ya, m, yb, x2, yb);
          g.lineTo(x2, yb + h2);
          g.bezierCurveTo(m, yb + h2, m, ya + h1, x1, ya + h1);
          g.fill();
        };
        if (o.b === NO || o.a === NO) {
          band(1, H2 ? 0.05 : 0.1);
          if (H2) band(o.on / o.n, 0.3);
        } else {
          band(1, H2 ? 0.09 : 0.38);
          if (H2) band(o.on / o.n, 0.7);
        }
      });
  }
  cols.forEach((i, c) => {
    const L = N[c],
      any = new Map();
    all.forEach((r) => roOf(r, i).forEach((k) => any.set(k, (any.get(k) || 0) + 1)));
    let last = 0;
    L.forEach(([k, v, o]) => {
      const q = at[c].get(k),
        un = k === NO,
        y = q.y + q.h / 2 + 4.5,
        cnt = o ? v : any.get(k) || v;
      tile2(X(c), q.y, bw, Math.max(2, q.h), un ? C.mute : C.accent, un ? 0.45 : 0.95, 3);
      const ty = Math.max(y, last + (sm ? 14 : 16));
      last = ty;
      const s2 = k.replace("departementet", sm ? "" : "dep.");
      write(s2, X(c) + bw + 7, ty, { b: !un, soft: un, z: sm ? 12 : 13, halo: C.stage, w: sm ? W / 3 - 56 : W * 0.155 });
      g.font = (un ? "400 " : "600 ") + (sm ? 12 : 13) + "px system-ui,sans-serif";
      write(nf(cnt), X(c) + bw + 13 + Math.min(g.measureText(s2).width, sm ? W / 3 - 56 : W * 0.155), ty, {
        z: 12,
        soft: 1,
        halo: C.stage,
      });
      hitsX.push([
        X(c) - 3,
        Math.min(q.y, ty - 13),
        lw(c) - X(c) + (sm ? W / 3 - 30 : 0),
        Math.max(18, q.h),
        {
          id: "wh" + c + k,
          ghost: 1,
          who: [c, k],
          pickw: o ? null : [RO[i][0], k],
          name: k + ": " + nf(cnt) + (cnt === 1 ? " tjeneste" : " tjenester") + (bodyT(k) ? ". " + bodyT(k) : ""),
        },
      ]);
    });
  });
}
function pickWho([h, k]) {
  const go = () => {
    const c = colBy(h);
    S.cols.add(A.cols.indexOf(c));
    setF(c, { in: [k] });
  };
  if (A.dept) {
    const d = A.name;
    addEventListener(
      "hashchange",
      () =>
        setTimeout(() => {
          clearAll();
          const a = colBy(RO[0][0]);
          if (h !== RO[0][0]) setF(a, { in: [d] });
          go();
        }, 60),
      { once: true },
    );
    location.hash = "tjenester";
  } else go();
}
/* The cards in the window: one role under the other, with what each rests on */
const roCard = (k, h, s, names, ...kids) =>
  el(
    "section",
    { class: "roc" + (names.length ? "" : " unk") },
    el("span", { class: "roi" }, ico("ro" + k, 22)),
    el(
      "div",
      {},
      el("p", { class: "soft" }, h + ". " + s),
      el(
        "h3",
        {},
        names.length
          ? names.map((n, i) => [
              i ? el("span", { class: "soft" }, " og ") : null,
              n,
              bodyT(n) ? el("span", { class: "tg" }, bodyT(n)) : null,
            ])
          : "Vet ikke",
      ),
      ...kids,
    ),
  );
function rolesTab(t, r) {
  const q = t.ro,
    law = (k) => t.law.find((l) => l[0] === k) || [k],
    unread = el("p", { class: "soft" }, "Vi har ikke funnet det i reglene vi har lest. Det betyr ikke at ingen har rollen."),
    K = [];
  const klage = q.k.length
    ? q.k.map(([n, dl, tx, ps]) =>
        el(
          "div",
          {},
          dl
            ? el(
                "div",
                { class: "two2 dl" },
                el("p", {}, el("span", { class: "soft" }, "Loven sier"), el("b", {}, "Departementet")),
                el("p", {}, el("span", { class: "soft" }, "Gjør det nå"), el("b", {}, n.join(", "))),
              )
            : null,
          el("p", {}, tx),
          ps.map((p) => refBox(p.slice(0, 6), null, 0, p[6])),
        ),
      )
    : [q.no ? el("p", {}, "Vedtaket kan ikke klages på.") : unread];
  K.push(
    roCard(
      "a",
      RO[0][0],
      RO[0][2],
      q.a.map((x) => x[0]),
      q.a.length
        ? q.a.map(([m, ks]) =>
            el(
              "p",
              { class: "soft" },
              q.a.length > 1 ? m + ": " : "Etter ",
              ks.map((k, i) => [i ? ", " : "", wbtn((law(k)[4] || k).split(" – ")[0], { t: "law", k })]),
            ),
          )
        : unread,
    ),
    roCard(
      "u",
      RO[1][0],
      RO[1][2],
      q.u,
      q.o ? el("p", { class: "soft" }, "Ligger under " + q.o + ". ", q.os ? out(q.os, "Enhetsregisteret") : null) : null,
      t.src[0]
        ? el("p", { class: "soft" }, "Vi leste det her: ", out(t.src[0][1], t.src[0][0]))
        : el("p", { class: "soft" }, "KI har lest i loven at oppgaven ligger her."),
    ),
    roCard("k", RO[2][0], RO[2][2], q.kn, ...klage),
    roCard(
      "t",
      RO[3][0],
      RO[3][2],
      q.tn,
      q.t.length
        ? [
            q.tn.length
              ? null
              : el("p", { class: "soft" }, "Lovene sier noe om tilsyn, men ikke hvem som fører tilsyn med den som gir denne tjenesten."),
            q.t.slice(0, 6).map(([n, k, no, tl, nm, s]) => refBox([k, no, n.join(" og "), tl, nm, null], null, 0, s)),
            q.tn.some((n) => /departementet$/.test(n))
              ? el("p", {}, "Loven sier departementet. Oppgaven kan være gitt videre til andre, for eksempel statsforvalteren.")
              : null,
            el("p", { class: "soft" }, "Tilsynet gjelder loven. Det kan gjelde en annen del av den enn denne tjenesten."),
          ]
        : unread,
    ),
  );
  return [
    "roller",
    "Hvem gjør hva",
    0,
    [
      el(
        "div",
        { class: "aih" },
        kib("KI har lest klagereglene og koblet tjenesten til lovene. Et program har funnet setningene om tilsyn i lovteksten."),
        el("h3", {}, "Fire roller, og hva de bygger på"),
      ),
      el("div", { class: "rocs" }, K),
      el("p", { class: "soft" }, "Hvem som betaler, og hvem som gir veiledning, har vi ikke lest ennå."),
    ],
  ];
}
function lawRoles(L, k, V) {
  const s = WD.sup[k] || [],
    u = new Map();
  V.forEach((r) => r.ro[1].forEach((n) => u.set(n, (u.get(n) || 0) + 1)));
  const kl = new Map();
  V.forEach((r) => r.ro[2].forEach((n) => kl.set(n, (kl.get(n) || 0) + 1)));
  const names = [...new Set(s.flatMap((x) => x[0]))].map((n) => (n === "Departementet" ? L.m[0] || n : n)),
    cnt = (m) =>
      [...m]
        .sort((a, b) => b[1] - a[1])
        .map(([n, c]) => n + " (" + nf(c) + ")")
        .join(", ");
  return [
    "roller",
    "Hvem gjør hva",
    0,
    [
      el(
        "div",
        { class: "aih" },
        kib("KI har koblet tjenestene til loven og lest klagereglene. Et program har funnet setningene om tilsyn i lovteksten."),
        el("h3", {}, "Fire roller, og hva de bygger på"),
      ),
      el(
        "div",
        { class: "rocs" },
        roCard(
          "a",
          RO[0][0],
          k[0] === "l" ? "Stortinget har vedtatt loven. Departementet har ansvaret for den" : RO[0][2],
          L.m,
          el("p", { class: "soft" }, "Slik står det hos Lovdata."),
        ),
        roCard(
          "u",
          RO[1][0],
          "De som gir tjenestene som bygger på loven",
          [...u]
            .sort((a, b) => b[1] - a[1])
            .slice(0, 3)
            .map((x) => x[0]),
          u.size
            ? el("p", { class: "soft" }, "Antall tjenester: " + cnt(u) + ".")
            : el("p", { class: "soft" }, "Vi har ikke knyttet noen tjeneste til denne."),
        ),
        roCard(
          "k",
          RO[2][0],
          "Der klagene på tjenestene går",
          [...kl]
            .sort((a, b) => b[1] - a[1])
            .slice(0, 3)
            .map((x) => x[0]),
          kl.size ? el("p", { class: "soft" }, "Antall tjenester: " + cnt(kl) + ".") : null,
        ),
        roCard(
          "t",
          RO[3][0],
          RO[3][2],
          names,
          s.map(([n, no, tl, q]) => refBox([k, no, n.join(" og "), tl, (L.n || L.t).split(" – ")[0], null], null, 0, q)),
          s.length ? null : el("p", { class: "soft" }, "Vi fant ingen setning i teksten som sier hvem som fører tilsyn."),
        ),
      ),
    ],
  ];
}
function deptRoles(m) {
  const n = m.n,
    V = surf("tjenester").rows,
    docs = surf("lover").rows.filter((r) => depName(r.dep) === n).length,
    f = (i) => V.filter((r) => r.ro[i].includes(n)).length,
    own = V.filter((r) => r.ro[0].includes(n)),
    top2 = (i) => {
      const c = new Map();
      own.forEach((r) => r.ro[i].forEach((k) => c.set(k, (c.get(k) || 0) + 1)));
      return [...c].sort((a, b) => b[1] - a[1]).slice(0, 4);
    },
    ln = (w, i, k, c) =>
      el(
        "li",
        {},
        w ? el("span", { class: "soft" }, w + ": ") : null,
        el("button", { type: "button", class: "lnk", onclick: () => pickWho([RO[i][0], k]) }, k + " (" + nf(c) + ")"),
      );
  return [
    el(
      "div",
      { class: "aih" },
      kib("KI har koblet tjenestene til lovene og lest klagereglene. Et program har funnet tilsynet i lovteksten."),
      el("h3", {}, "Rollene departementet har"),
    ),
    el(
      "ul",
      {},
      el(
        "li",
        {},
        el("span", { class: "soft" }, "Ansvarlig for: "),
        nf(docs) + " lover og forskrifter, og reglene bak " + nf(own.length) + " tjenester",
      ),
      el("li", {}, el("span", { class: "soft" }, "Gir selv: "), nf(f(1)) + " av de " + nf(V.length) + " tjenestene"),
      f(3) ? ln("Fører tilsyn etter loven bak", 3, n, f(3)) : null,
    ),
    top2(1).length ? el("h3", {}, "De som utfører") : null,
    el(
      "ul",
      {},
      top2(1).map(([k, c]) => ln("", 1, k, c)),
    ),
    top2(2).length ? el("h3", {}, "Dit klagene går") : null,
    el(
      "ul",
      {},
      top2(2).map(([k, c]) => ln("", 2, k, c)),
    ),
  ];
}
/* ---- The landing picture: the state's money on both sides, and in the middle the cone of laws, regulations, guidance, services, forms and solutions, cut in one slice for each
   ministry. Above it wait the rules from the EU and Stortinget. As time runs, rules come into being, changes fly in, and the money moves. ---- */
const bornOf = (r) => {
    if (r.born !== undefined) return r.born;
    let b = null;
    if (r.i != null && DATA.docs[r.i]?.[1] < 2) {
      const m = /^\d{4}-\d\d-\d\d/.exec(DATA.docs[r.i][4]);
      b = m ? num(m[0]) : null;
      if (!Number.isFinite(b)) b = null;
    }
    return (r.born = b);
  },
  // Made or last changed more than 30 years ago. Where Lovdata gives no day for a change, the day it was made counts, and the words say so.
  unchanged30 = (r) => (r.changed ?? bornOf(r) ?? OLD) < OLD,
  NODAY = ". Der ingen endring er oppgitt, teller dagen den ble laget.",
  // Not the laws and regulations that are adopted and wait to begin: those with a day for it after t, and those Lovdata's own field calls not in force (DATA.nif), unless
  // a day for it comes before t. A law that is not in force today did not apply on any day before today either (issue #1308).
  begun = (t) => {
    const starts = DATA.coming.filter((c) => c[3].includes("starts")),
      wait = new Set(starts.filter((c) => c[0] == null || c[0] > t).map((c) => c[1])),
      on = new Set(starts.filter((c) => c[0] != null && c[0] > TODAY && c[0] <= t).map((c) => c[1]));
    (DATA.nif || []).forEach((i) => on.has(i) || wait.add(i));
    return (r) => !wait.has(r.i);
  },
  // Laws whose names say they only change, repeal or start other laws, by the build's own rule (DATA.chg). The page says it is read from the name.
  amends = (r) => r.kind === 0 && (amends.s ||= new Set(DATA.chg || [])).has(r.i),
  longW = () => !A.yearly && S.to - S.from > 1500,
  fresh2 = (r) => (longW() ? r.hits.some((h) => h > S.t - 240 && h <= S.t) : timedLit(r)),
  depShort = (i) =>
    i < 0
      ? "Uten departement"
      : depName(i)
          .replace(/departementet$/, "")
          .replace(/s$/, "")
          .replace(/^(Finan|Utenrik)$/, "$1s")
          .replace(/^Statsministerens kontor.*/, "Statsministeren");
/* The pyramid as on the portal: flat sides, one for each ministry, as wide as its share of the state budget. Laws on top, then regulations, guidance, and services with forms and solutions. */
const SIDES = [
    "Helse",
    "Barne",
    "Kunnskap",
    "Kultur",
    "Arbeids",
    "Kommunal",
    "Digital",
    "Statsminister",
    "Stortinget",
    "Utenriks",
    "Forsvar",
    "Justis",
    "Finans",
    "Nærings",
    "Landbruk",
    "Klima",
    "Energi",
    "Samferdsel",
  ],
  LEAST = 6 / 360,
  LAYN = ["lover", "forskrifter", "veiledere", "tjenester, skjemaer og løsninger"];
