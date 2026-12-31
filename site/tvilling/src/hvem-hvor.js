/* ---- Who and where: a kommune, a public body, the people a service is for, and a field. One choice, and it follows the reader from surface to surface. ---- */
let ORG = null,
  CTX = {},
  WIX = null;
const WK4 = ["place", "org", "aud", "tema"],
  ROW3 = { a: "har ansvaret", u: "utfører", k: "avgjør klager", t: "fører tilsyn", v: "veileder", s: "eier skjemaet" },
  rolesW = (s) => [...s].map((x) => ROW3[x]).join(", "),
  up1 = (s) => s.charAt(0).toUpperCase() + s.slice(1),
  komName = (k) => KS.rows.find((r) => r.id === "k" + k)?.name || "",
  komAt = (k) => DATA.kom.rows.findIndex((r) => r[0] === k),
  orgAt = (n) => (ORG ? ORG.o.findIndex((o) => o[0] === n) : -1),
  kgN = (g) =>
    ORG.kn[g]
      .replace(/^Kommuner med | per innbygger|\n[\s\S]*$/g, "")
      .replace(/^De kommunene med /, "")
      .trim();
/* The KOSTRA group a kommune is shown with. Oslo is alone in its own, so it is shown with the group of the largest of the others. */
const kgOf = (c) => {
  const M = (kgOf.m ||= new Map());
  if (!M.has(c)) {
    const alone = !Object.keys(ORG.kg).some((k) => k !== c && ORG.kg[k] === ORG.kg[c]),
      big = alone && DATA.kom.rows.filter((r) => r[0] !== c && ORG.kg[r[0]]).reduce((a, b) => (b[3] > a[3] ? b : a));
    M.set(c, alone ? ORG.kg[big[0]] : ORG.kg[c]);
  }
  return M.get(c);
};
ASP.splice(4, 0, "Hvem og hvor");
ASPI["Hvem og hvor"] = "accent";
GMAP["Hvem og hvor"] = ["Departement", "Ansvarlig departement", "Hvem står bak", "Eier", "Fylke eller by"];
/* The bodies, groups and fields tied to one row, found through the rule or the service it is about. */
function who(r) {
  if (!WIX) {
    const V = surf("tjenester").rows;
    WIX = {
      m: new WeakMap(),
      v: new Map(V.map((q, i) => [q, i])),
      slug: new Map(DATA.services.map((q, i) => [q[4], i])),
      V,
      by: new Map(),
      dep: null,
    };
    V.forEach((q, i) => q.base.forEach((d) => (WIX.by.has(d) ? WIX.by.get(d).push(i) : WIX.by.set(d, [i]))));
  }
  let w = WIX.m.get(r);
  if (w) return w;
  w = { o: new Map(), a: new Set(), f: new Set() };
  WIX.m.set(r, w);
  const put = (o, s) => w.o.set(o, [...new Set((w.o.get(o) || "") + s)].join("")),
    svc = (i) => {
      ORG.s[i].forEach(([o, s]) => put(o, s));
      ORG.a[i].forEach((k) => w.a.add(k));
      w.f.add(DATA.services[i][1]);
    },
    use = (i) => {
      ORG.a[i].forEach((k) => w.a.add(k));
      w.f.add(DATA.services[i][1]);
    },
    doc = (i) => {
      const d = DATA.docs[i];
      if (!d) return;
      if (d[1] === 3) return svc(WIX.slug.get(d[4].split(":")[1]));
      (ORG.d[i] || []).forEach(([o, s]) => put(o, s));
      (WIX.by.get(i) || []).forEach(use);
    };
  if (r.m) {
    WIX.dep ||= DATA.docs.reduce((M, d, i) => {
      const m = (M[d[2]] ||= new Map());
      (d[1] === 3 ? ORG.s[WIX.slug.get(d[4].split(":")[1])] : ORG.d[i] || []).forEach(([o, s]) => {
        const x = m.get(o) || ["", 0];
        x[0] = [...new Set(x[0] + s)].join("");
        x[1]++;
        m.set(o, x);
      });
      return M;
    }, {});
    (WIX.dep[r.m.d] || new Map()).forEach((x, o) => put(o, x[0]));
  } else if (WIX.v.has(r)) svc(WIX.v.get(r));
  else if (r.owner != null) {
    const o = ORG.al[String(r.owner).toLowerCase()];
    if (o != null) put(o, "s");
  } else {
    const L = r.i != null ? [r.i] : typeof r.doc === "number" ? [r.doc] : r.doc?.i != null ? [r.doc.i] : r.base2 || r.base || [];
    L.forEach(doc);
    if (!L.length && r.dep >= 0) {
      const o = orgAt(depName(r.dep));
      if (o >= 0) put(o, "a");
    }
  }
  return w;
}
/* What can be chosen on this surface */
function can() {
  if (A.can) return A.can;
  const c = { place: false, org: false, aud: false, tema: false };
  if (ORG && !A.sim && A.id !== "olje" && A.id !== "min") {
    c.place =
      A.id === "kommune" ||
      A.id === "tjenester" ||
      ["tvillingen", "lover", "lovendringer", "feil", "lovlab"].includes(A.id) ||
      A.rows.some((r) => r.places);
    if (A.id !== "kommune")
      for (const r of A.rows) {
        const w = who(r);
        if (w.o.size) c.org = true;
        if (A.id === "departement") break;
        if (w.a.size) c.aud = true;
        if (w.f.size) c.tema = true;
        if (c.org && c.aud && c.tema) break;
      }
  }
  return (A.can = c);
}
function whoOk(r, skip) {
  if (!ORG || A.sim) return true;
  const c = can();
  if (S.place && c.place && skip !== "place") {
    if (A.id === "kommune") {
      if (r.level !== "k" || (r.code !== S.place && ORG.kg[r.code] !== kgOf(S.place))) return false;
    } else if (A.id === "tjenester") {
      if (r.kind !== 0 && r.kind !== 2) return false;
    } else if (r.svc && A.alt) {
      if (r.svc.kind !== 0 && r.svc.kind !== 2) return false;
    } else if (!placeRow(r)) return false;
  }
  if (S.org && c.org && skip !== "org" && !who(r).o.has(orgAt(S.org))) return false;
  if (S.aud && c.aud && skip !== "aud" && !(S.aud === NONE.aud ? !who(r).a.size : who(r).a.has(ORG.an.indexOf(S.aud)))) return false;
  if (S.tema && c.tema && skip !== "tema" && !(S.tema === NONE.tema ? !who(r).f.size : who(r).f.has(S.tema))) return false;
  return true;
}
/* A rule gets a group and a field only through a service that builds on it, and most rules have none in the data. A choice of group or field
   leaves those rows out, so the line by the filters says how many, and can show them. Nothing is guessed (issue #1305). */
const NONE = { aud: "Uten brukergruppe i dataene", tema: "Uten tema i dataene" },
  NONEW = { aud: "en brukergruppe", tema: "et tema" },
  whoSet = (r, k) => (k === "aud" ? who(r).a : who(r).f);
let WLEFT = null;
/* `near` and `late` are the other steps the table takes, so that the count is of the rows the choice alone keeps out */
function whoLeft(near, late) {
  const c = ORG && !A.sim ? can() : {},
    k = ["aud", "tema"].find((k) => S[k] && S[k] !== NONE[k] && c[k]);
  if (!k) return null;
  const n = near(A.rows.filter((r) => !whoSet(r, k).size && through(r, { who: k }))).filter(late).length;
  return n ? { k, n } : null;
}
const whoLeftLine = () =>
  WLEFT
    ? [
        el(
          "span",
          { class: "wleft" },
          nf(WLEFT.n) +
            (WLEFT.n === 1 ? " rad er" : " rader er") +
            " holdt utenfor fordi ingen tjeneste i dataene knytter " +
            (WLEFT.n === 1 ? "den" : "dem") +
            " til " +
            NONEW[WLEFT.k] +
            ". ",
          el("button", { type: "button", class: "lnk2", onclick: () => setWho(WLEFT.k, NONE[WLEFT.k]) }, "Vis dem"),
        ),
      ]
    : [];
/* The columns that say what the choice means for each row */
const PCOL = "Hos valgt kommune",
  OCOL = "Rollen til valgt organ";
function addWho() {
  if (!ORG) return;
  const G = "Hvem og hvor",
    names = (r, skip) =>
      [...who(r).o]
        .filter(([, s]) => !skip || s !== "a")
        .sort((a, b) => b[1].length - a[1].length)
        .map(([o, s]) => ORG.o[o][0] + " (" + rolesW(s) + ")");
  let law = null,
    pg = null;
  const L3 = (i) => (law ||= KOM.law.map((L) => new Map(L)))[i],
    P3 = (i) => (pg ||= KOM.page.map((p, k) => [new Set(p), new Set(KOM.form[k])]))[i],
    st = new Map(KOM.stid.map((s, k) => [s, k]));
  for (const s of U) {
    if (s.sim || s.id === "olje") continue;
    const was = A;
    A = s;
    const c = can();
    A = was;
    const add2 = (o) => s.cols.push({ g: G, off: 1, star: 1, sv: 1, ...o });
    if (c.org) {
      add2({
        h: OCOL,
        wd: 220,
        t: "cat",
        ki: 1,
        tip: "Hva det offentlige organet du har valgt, gjør med regelen eller tjenesten. Lest ut av lovene og tjenestene av KI og et program.",
        v: (r) => {
          const w = S.org && who(r).o.get(orgAt(S.org));
          return w ? up1(rolesW(w)) : "–";
        },
      });
      if (s.id !== "skjemaer")
        add2({
          h: "Offentlige organer",
          wd: 270,
          t: "text",
          ki: 1,
          tip: "Hvem som har ansvaret, utfører, avgjør klager, fører tilsyn, veileder eller eier skjemaet. Lest ut av lovene og tjenestene av KI og et program. Ikke kontrollert.",
          v: (r) => {
            const n = names(r);
            return n.length
              ? s.id === "departement"
                ? nf(n.length) + " organer"
                : n.slice(0, 6).join("; ") + (n.length > 6 ? " og " + (n.length - 6) + " til" : "")
              : "–";
          },
        });
    }
    if (c.aud)
      add2({
        h: "Brukergrupper",
        wd: 220,
        t: "text",
        pr: 1,
        tip: "Hvem tjenestene er for. Et program har sortert dem etter ordene i beskrivelsen.",
        v: (r) =>
          [...who(r).a]
            .sort((a, b) => a - b)
            .map((k) => ORG.an[k])
            .join(", ") || "–",
      });
    if (c.tema && !s.area)
      add2({
        h: "Tema",
        wd: 200,
        t: "text",
        ki: 1,
        tip: "Tjenesteområdene regelen styrer, etter KIs kobling mellom tjenester og lover.",
        v: (r) => [...who(r).f].join(", ") || "–",
      });
    const D1 = (r) => (r.i != null ? r.i : typeof r.doc === "number" ? r.doc : r.doc?.i);
    if (["tvillingen", "lover", "feil", "lovlab", "lovendringer"].includes(s.id) || s.dept)
      add2({
        h: "EU-regler den viser til",
        g: "Lover",
        star: 0,
        n: 1,
        wd: 140,
        t: "num",
        tip: "Antall EU-rettsakter loven eller forskriften nevner.",
        v: (r) => ORG.eu[D1(r)] || null,
        f: (r) => (ORG.eu[D1(r)] ? nf(ORG.eu[D1(r)]) : "–"),
      });
    if (s.id === "kommune")
      add2({
        h: "KOSTRA-gruppe",
        wd: 290,
        t: "cat",
        tip: "SSBs gruppering av kommuner som ligner i størrelse og økonomi." + (ORG.kv ? " Utgaven er " + ORG.kv + "." : ""),
        v: (r) => (r.level === "k" ? "Gruppe " + ORG.kg[r.code] + ": " + kgN(ORG.kg[r.code]) : "–"),
      });
    else if (s.id === "tjenester")
      add2({
        h: PCOL,
        wd: 150,
        t: "cat",
        ki: 1,
        tip: "Har kommunen et skjema eller en nettside for tjenesten? KI har koblet sidene til tjenestene. «Ikke funnet» betyr at vi ikke har funnet det, ikke at tjenesten mangler.",
        v: (r) => {
          if (!S.place) return "–";
          const k = st.get(DATA.services[who(r) && WIX.v.get(r)][4]),
            [p, f] = P3(komAt(S.place));
          return k == null ? "Ikke funnet" : p.has(k) ? "Nettside" : f.has(k) ? "Skjema" : "Ikke funnet";
        },
      });
    else if (c.place)
      add2({
        h: PCOL,
        n: 1,
        wd: 170,
        t: "num",
        tip: "Hvor mange egne forskrifter kommunen har etter loven eller forskriften. «Nevnt» betyr at teksten nevner kommunen.",
        v: (r) => {
          if (!S.place) return null;
          const i = komAt(S.place);
          return L3(i).get(D1(r)) || (r.places?.has(i) ? 0.5 : null);
        },
        f: (r) => {
          if (!S.place) return "–";
          const i = komAt(S.place),
            n = L3(i).get(D1(r));
          return n ? nf(n) + (n === 1 ? " forskrift" : " forskrifter") : r.places?.has(i) ? "Nevnt" : "–";
        },
      });
  }
}
/* The column that belongs to a choice comes first when the choice is made, and goes with it */
function whoCol(h, on) {
  const i = A.cols.findIndex((c) => c.h === h);
  if (i < 0) return;
  const L = shownCols().filter((x) => x !== i);
  if (on) {
    S.cols.add(i);
    S.ord = [i, ...L];
  } else if (S.cols.has(i)) {
    S.cols.delete(i);
    if (S.ord) S.ord = L;
    if (S.sort === i) S.sort = A.sort;
  }
}
function carry() {
  const c = ORG ? can() : {};
  for (const k of WK4) S[k] = c[k] && !(k === "place" && A.id === "kommune" && (store.wide || stedOn())) ? CTX[k] || "" : "";
  whoCol(PCOL, !!S.place && A.id !== "kommune");
  whoCol(OCOL, !!S.org);
  if (S.place && A.id === "tjenester") {
    S.sort = A.cols.findIndex((c) => c.h === PCOL);
    S.desc = true;
  }
}
function setWho(k, v) {
  if (k === "place" && !v && A.id === "kommune" && store.lock) {
    store.wide = 1;
    carry();
    whoFill();
    apply();
    keep();
    return;
  }
  if (k === "place") {
    S.hl = []; // the kommune the reader chooses stands out, not the one a link came with
    lockTo(v, 1);
    if (!v || A.id === "kommune") deskKey = "";
  }
  if (v) CTX[k] = v;
  else delete CTX[k];
  carry();
  if (sel?.level) {
    sel = null;
    detail();
  }
  shown = 60;
  $("rows").scrollTop = $("rows").scrollLeft = 0;
  whoFill();
  bar.who?.();
  apply();
  if (k === "place" && A.views[S.view][1] === "map") {
    layout();
    frameTo();
  }
  keep();
}
/* The four choices. The same box stands behind «Hvem og hvor» and at the top of the column picker. */
const whoN = () => WK4.filter((k) => S[k]).length,
  whoLab = () => {
    const L = WK4.filter((k) => S[k]).map((k) => (k === "place" ? komName(S.place) : S[k]));
    return L.length ? (L.length > 1 ? L[0] + " +" + (L.length - 1) : L[0]) : "Hvem og hvor";
  };
function whoBox(pre) {
  const c = can(),
    n = (k, f) =>
      A.rows.reduce((m, r) => {
        if (whoOk(r, k) && (!A.ok || A.ok(r))) f(r, m);
        return m;
      }, new Map()),
    inc = (m, x) => m.set(x, (m.get(x) || 0) + 1),
    opt = (v, w, k) => el("option", { value: v, selected: S[k] === v ? "" : null }, w),
    pick = (k, lab, all, kids) =>
      el(
        "label",
        { class: "wq" },
        el("span", {}, ico(k, 16), lab),
        el(
          "select",
          {
            class: "f",
            id: pre + k,
            onchange: (e) => {
              setWho(k, e.target.value);
              setTimeout(() => $(pre + k)?.focus(), 0);
            },
          },
          el("option", { value: "" }, all),
          kids,
        ),
      ),
    out3 = [];
  if (c.place)
    out3.push(
      pick(
        "place",
        A.id === "kommune" ? "Kommuner som ligner på" : "Kommune",
        "Alle kommuner",
        KS.rows
          .filter((r) => r.level === "k")
          .sort((a, b) => a.name.localeCompare(b.name, "nb"))
          .map((r) => opt(r.code, r.name, "place")),
      ),
    );
  if (c.org) {
    const m = n("org", (r, m) => who(r).o.forEach((_, o) => inc(m, o))),
      W = [
        ["Direktorater, tilsyn og andre", 0],
        ["Departementer", 1],
        ["Kommuner og fylker", 2],
      ];
    out3.push(
      pick(
        "org",
        "Offentlig organ",
        "Alle organer",
        W.map(([w, g]) => {
          const L = ORG.o
            .map((o, i) => [i, o])
            .filter(([i, o]) => o[1] === g && (m.get(i) || S.org === o[0]))
            .sort((a, b) => a[1][0].localeCompare(b[1][0], "nb"));
          return L.length
            ? el(
                "optgroup",
                { label: w },
                L.map(([i, o]) => opt(o[0], o[0] + " (" + nf(m.get(i) || 0) + ")", "org")),
              )
            : null;
        }).filter(Boolean),
      ),
    );
  }
  if (c.aud) {
    const m = n("aud", (r, m) => (who(r).a.size ? who(r).a.forEach((a) => inc(m, a)) : inc(m, -1)));
    out3.push(
      pick(
        "aud",
        "Hvem det er for",
        "Alle grupper",
        [...ORG.an.map((a, i) => [a, m.get(i) || 0]), [NONE.aud, m.get(-1) || 0]]
          .filter((x) => x[1] || S.aud === x[0])
          .map(([a, k]) => opt(a, a + " (" + nf(k) + ")", "aud")),
      ),
    );
  }
  if (c.tema) {
    const m = n("tema", (r, m) => (who(r).f.size ? who(r).f.forEach((a) => inc(m, a)) : inc(m, NONE.tema))),
      no = m.get(NONE.tema);
    m.delete(NONE.tema);
    out3.push(
      pick(
        "tema",
        "Tema",
        "Alle temaer",
        [...[...m].sort((a, b) => a[0].localeCompare(b[0], "nb")), ...(no || S.tema === NONE.tema ? [[NONE.tema, no || 0]] : [])].map(([a, k]) =>
          opt(a, a + " (" + nf(k) + ")", "tema"),
        ),
      ),
    );
  }
  return out3.length
    ? el(
        "div",
        { class: "whob" },
        el("div", { class: "wqs" }, out3),
        el(
          "p",
          { class: "soft" },
          A.id === "kommune"
            ? S.place
              ? "Viser " +
                komName(S.place) +
                (kgOf(S.place) === ORG.kg[S.place]
                  ? " og de andre i KOSTRA-gruppe "
                  : ", som er alene i sin KOSTRA-gruppe, og de store kommunene i gruppe ") +
                kgOf(S.place) +
                ": " +
                kgN(kgOf(S.place)) +
                "."
              : "SSB grupperer kommuner som ligner i størrelse og økonomi."
            : "Valget følger med til de andre flatene." +
                (c.org || c.aud ? " KI og et program har lest ut roller og grupper. Ikke kontrollert." : "") +
                (c.aud || c.tema ? " En regel får gruppe og tema bare gjennom en tjeneste som bygger på den. De fleste har ingen." : ""),
        ),
      )
    : null;
}
function whoFill() {
  const p = $("whop");
  if (p.matches(":popover-open"))
    p.replaceChildren(
      el(
        "div",
        { class: "mh" },
        el("b", {}, "Hvem og hvor"),
        whoN()
          ? el(
              "button",
              {
                type: "button",
                class: "lnk2",
                onclick: () => {
                  CTX = ctx0();
                  setWho("tema", "");
                },
              },
              "Nullstill",
            )
          : null,
      ),
      whoBox("a"),
    );
  const q = $("whoc");
  if (q && $("colp").matches(":popover-open")) columns();
}
const whoPills = () =>
  WK4.filter((k) => S[k]).map((k) =>
    el(
      "span",
      { class: "fp" },
      el(
        "button",
        {
          type: "button",
          title: k === "org" ? "Se hva organet gjør" : null,
          onclick: () =>
            k === "org"
              ? openWin({ t: "org", k: S.org })
              : k === "place"
                ? openWin(KS.rows.find((r) => r.id === "k" + S.place))
                : $("whob").click(),
        },
        el("b", {}, { place: A.id === "kommune" ? "Ligner på" : "Kommune", org: "Organ", aud: "For", tema: "Tema" }[k] + ": "),
        k === "place" ? komName(S.place) : S[k],
      ),
      el("button", { type: "button", "aria-label": "Fjern valget", onclick: () => setWho(k, "") }, ico("x", 14)),
    ),
  );
/* The button leads to the form's own page only when there is one. A front page is called a front page, and a page that is gone is not linked. */
const formLinks = (r, f, dr) => {
  const reg = r.links[1],
    w = /^https?:/.test(r.web || "") ? r.web : null,
    own = ORG?.wo[f.no],
    k = w && ORG?.wl[w],
    host = w ? new URL(w).hostname.replace(/^www\./, "").toLowerCase() : "",
    real = dr && [dr.u, "Det ekte skjemaet"];
  if (own)
    return {
      src: [own, "Les om skjemaet" + (own.includes("skatteetaten.no/") ? " hos Skatteetaten" : "")],
      more: [[reg, "Oppgaveregisteret"], real],
    };
  if (w && !k) return { src: [w, "Åpne skjemaets side"], more: [[reg, "Oppgaveregisteret"], real] };
  return {
    src: real || [reg, "Åpne i Oppgaveregisteret"],
    more: [real && [reg, "Oppgaveregisteret"], k === "h" ? [w, "Forsiden til " + host] : null],
    sub:
      k === "h"
        ? "Registeret oppgir bare forsiden til etaten, ikke en side for skjemaet."
        : k === "d"
          ? "Siden registeret oppgir, svarte ikke da vi prøvde."
          : null,
  };
};
/* What a public body does, across the whole picture */
WT2.org = async (x) => {
  const o = orgAt(x.k),
    T = surf("tvillingen"),
    V = surf("tjenester"),
    R = T.rows
      .filter((r) => r.i != null && DATA.docs[r.i][1] !== 3 && ORG.d[r.i]?.some((q) => q[0] === o))
      .map((r) => [r, ORG.d[r.i].find((q) => q[0] === o)[1]]),
    Q = V.rows.map((r, i) => [r, ORG.s[i].find((q) => q[0] === o)?.[1]]).filter((q) => q[1]),
    by = (L, k) =>
      L.filter((q) => q[1].includes(k))
        .map((q) => q[0])
        .sort((a, b) => b.size - a.size),
    li = (r) => wbtn(r.name, specOf(r)),
    D4 = [
      ["ansvar", "Har ansvaret for", by(R, "a").filter((r) => r.kind < 2)],
      ["tilsyn", "Fører tilsyn etter", by(R, "t")],
      ["veil", "Veileder", by(R, "v")],
      ["skj", "Eier skjema", by(R, "s")],
    ],
    S4 = [
      ["utf", "Utfører", by(Q, "u")],
      ["klage", "Avgjør klager", by(Q, "k")],
      ["tils", "Fører tilsyn med tjenester", by(Q, "t")],
    ],
    all = [...D4, ...S4].filter((d) => d[2].length);
  return {
    r: null,
    A: T,
    type: "Offentlig organ",
    name: x.k,
    ai: ["", "KI og et program har lest rollene ut av lovene, rundskrivene, skjemaene og tjenestene. Ikke kontrollert.", ""],
    facts: all.map(([, w, L]) => [w, nf(L.length)]),
    raw: { organ: x.k, roller: Object.fromEntries(all.map(([, w, L]) => [w, L.map((r) => r.name)])) },
    tabs: all.map(([k, w, L]) => [
      k,
      w,
      L.length,
      [
        el(
          "p",
          { class: "soft" },
          {
            ansvar: "Lover og forskrifter der departementet står som ansvarlig hos Lovdata.",
            tilsyn: "Et program har funnet ordene om tilsyn i loven eller forskriften. Åpne regelen og les dem.",
            veil: "Rundskriv og veiledere organet har gitt ut.",
            skj: "Fra Oppgaveregisteret.",
            utf: "Tjenestene er foreslått av KI.",
            klage: "Hvem som avgjør en klage, lest ut av lovene av KI.",
            tils: "Fra lovene tjenesten bygger på.",
          }[k],
        ),
        ulist(L, li, 60),
      ],
    ]),
  };
};
