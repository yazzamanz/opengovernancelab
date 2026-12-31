/* Where the main button of a service goes, and what it says (issue #1324). A source is [title, address, kind]. Only a page about this one service
   is called the service's page. A list of many services, such as Regel-IDE's, is not: then the button opens the service in the portal, and the
   list stays under "Kommuner og kilder". A kind not named here gets no button of its own. */
const TJ_GO = {
    own_page: "Åpne tjenestens side",
    tilskudd_no: "Åpne tjenestens side",
    form: "Se skjemaet i Oppgaveregisteret",
    catalogue_service: "Se den i Felles datakatalog",
  },
  tjGo = (t) => {
    const s = t.src.find((x) => TJ_GO[x[2]] && x[1]);
    return s
      ? [s[1], TJ_GO[s[2]]]
      : t.src.length
        ? [P + "service-type/" + encodeURIComponent("service_type:" + t.id), "Åpne tjenesten i portalen"]
        : t.pg[0]
          ? [t.pg[0][2], "Se den hos " + t.pg[0][0]]
          : null;
  };
/* "Historien" heads each act with the day it was adopted (issue #1304). The sections it changed that still wait for it are those the list of what is
   coming has a row for from the same act, with a day after today or none; such an act is said to be adopted and not yet in force, never changed. The
   coming rows name the act "law/…", the history "lov/…". */
const sameAct = (a, b) => !!a && !!b && a.replace(/^law\//, "lov/") === b.replace(/^law\//, "lov/"),
  waitsFor = (L, a) => {
    const wait = new Map();
    for (const c of L.k) if (c[2] && sameAct(c[5], a[1]) && (c[0] == null || num(c[0]) > TODAY)) wait.set(c[2], c[0]);
    const at = a[3].filter((j) => wait.has(parN(L.s[j][0]))),
      days = [...new Set(at.map((j) => wait.get(parN(L.s[j][0]))))];
    return { at, rest: a[3].filter((j) => !at.includes(j)), days };
  },
  // When it applies, as far as the data says: the coming day of what waits, or the day the header gives
  whenIn = (w, from) =>
    w.at.length
      ? w.days.length > 1
        ? "Dagene er ulike, se «Det som kommer»."
        : w.days[0]
          ? "Gjelder fra " + dn(w.days[0]) + "."
          : "Dagen er ikke fastsatt."
      : from
        ? "Gjelder fra " + dn(from) + "."
        : "";
/* An adopted rule that by its own text repeals this one (issue #1303): a row of the text's rp. Gives its key, its heading and what is known of the day.
   The day is the one in the header of the new rule; where it has none, the decree on its entry into force, which may set only a part of it in force. */
const successor = (r) => {
  const law = r.id.startsWith("law:"),
    decree = r.in_force_next ? null : r.in_force_decree,
    day = r.in_force_next || decree?.date,
    ahead = !day || num(day) > TODAY,
    part = decree && (decree.in_part ? "Deler av den" : "Hele eller deler av den"),
    says = part ? part + (ahead ? " begynner å gjelde " : " begynte å gjelde ") : ahead ? "Den begynner å gjelde " : "Den begynte å gjelde ";
  return {
    key: (law ? "l" : "f") + r.id.slice(r.id.indexOf(":") + 1),
    name: r.short_title || r.title,
    head: law ? "En ny lov opphever denne" : "En ny forskrift opphever denne",
    own: law ? "Det står i teksten til den nye loven." : "Det står i teksten til den nye forskriften.",
    when: day ? says + dn(day) + (decree ? ", etter en egen forskrift." : ".") : "Dagen den begynner å gjelde, er ikke fastsatt.",
    ahead,
    // the same in one line, for the facts at the top. Where only a decree gives a day, it may be for a part, so the line leaves the day to the tab
    fact:
      (r.short_title || r.title) +
      " av " +
      r.id.slice(r.id.indexOf(":") + 1).slice(0, 4) +
      (decree?.date ? "" : !day ? ", dagen er ikke fastsatt" : (ahead ? ", som begynner å gjelde " : ", som begynte å gjelde ") + dn(day)),
  };
};
/* Each kind gives: the row it belongs to, its surface, the word for its kind, the first link, and its tabs [id, name, count, nodes] */
const WT2 = {
  async law(x) {
    const L = await lawFile(x.k),
      i = docOf(x.k),
      r = docRow(i),
      T = surf("tvillingen"),
      isLaw = x.k[0] === "l",
      ls = T.lists(r),
      V = surf("tjenester").rows.filter((s) => s.base.includes(i)),
      F = surf("feil").rows.filter((f) => f.doc === r),
      K = surf("skjemaer").rows.filter((_, k) => WD.forms[k].law.some((l) => l[0] === x.k)),
      box = el("div", { class: "law" }),
      q = el("input", { type: "search", class: "f", placeholder: "Søk i teksten", "aria-label": "Søk i teksten" }),
      n = el("span", { class: "soft", role: "status" }),
      chs = [...new Set(L.s.map((s) => s[4]).filter((c) => c != null))],
      jump =
        chs.length > 1
          ? el(
              "select",
              {
                class: "f",
                "aria-label": "Gå til kapittel",
                onchange: (e) => {
                  q.value = "";
                  draw();
                  box.querySelector('[data-c="' + e.target.value + '"]')?.scrollIntoView({ block: "start" });
                },
              },
              el("option", { value: "" }, "Gå til kapittel"),
              chs.map((c) => el("option", { value: c, lang: langIn(L.c[c]) }, [L.c[c][0], L.c[c][1]].filter(Boolean).join(". "))),
            )
          : null;
    const draw = () => {
      const w = q.value.trim(),
        lw = w.toLowerCase(),
        H = [];
      let c = -1,
        m = 0;
      for (const s of L.s) {
        if (w && !(parN(s[0]) + " " + (s[1] || "") + " " + s[2] + " " + noOf(s).join(" ")).toLowerCase().includes(lw)) continue;
        m++;
        if (s[4] !== c && s[4] != null) {
          c = s[4];
          H.push(el("h3", { "data-c": c, lang: langIn(L.c[c]) }, [L.c[c][0], L.c[c][1]].filter(Boolean).join(". ")));
        }
        H.push(parBox(L, s, w));
      }
      box.replaceChildren(...H.filter(Boolean));
      n.textContent = w
        ? nf(m) + " av " + nf(L.s.length) + " paragrafer"
        : nf(L.s.length) + (L.s.length === 1 ? " paragraf" : " paragrafer");
    };
    let to;
    q.oninput = () => {
      clearTimeout(to);
      to = setTimeout(draw, 160);
    };
    draw();
    const com = L.k.map((c) =>
      el(
        "article",
        { class: "ev" },
        el("h3", {}, (c[0] ? dn(c[0]) : "Dagen er ikke fastsatt") + ": ", c[2] ? el("span", { lang: langOf(c[2]) }, c[2]) : "Hele teksten"),
        el("p", {}, (COMES[c[1]] || "Endres") + ". ", el("span", { class: "soft", lang: langOf(c[3]) }, c[3] || "")),
        c[4].map(([sy, wo]) =>
          el(
            "div",
            { class: "new" },
            el("p", { class: "soft", lang: langOf(sy) }, sy),
            wo.map((p) => el("p", { lang: langOf(p) }, p)),
          ),
        ),
        c[5] && ltUrl(c[5]) ? out(ltUrl(c[5]), c[6] || act2(c[5])) : null,
      ),
    );
    const secs = (at, lead) =>
      at.length
        ? el(
            "p",
            {},
            lead + (at.length === 1 ? "" : nf(at.length) + " paragrafer: "),
            at
              .slice(0, 24)
              .flatMap((j, z) => [
                z ? ", " : "",
                el("button", { type: "button", class: "lnk", onclick: () => toPar(L.s[j][3]) }, parN(L.s[j][0]) || L.s[j][1]),
              ]),
            at.length > 24 ? " og " + nf(at.length - 24) + " til." : "",
          )
        : null;
    const hist = L.h.map((a) => {
      const w = waitsFor(L, a),
        when = whenIn(w, a[4]),
        o = L.o[a[1]],
        own = sameAct(x.act && x.act.replace(":", "/"), a[1]);
      return el(
        "article",
        { class: "ev" + (own ? " now" : "") },
        el("h3", {}, dn(a[0])),
        el(
          "p",
          {},
          a[2] ? el("span", { lang: langOf(a[2]) }, a[2]) : act2(a[1]),
          ltUrl(a[1]) ? [" ", out(ltUrl(a[1]), "Endringen hos Lovdata")] : null,
        ),
        secs(w.rest, "Endret "),
        secs(w.at, w.rest.length ? "Gjelder ikke ennå: " : "Vedtatt, gjelder ikke ennå: "),
        when ? el("p", { class: "soft" }, when) : null,
        o ? storting(o, L.p[a[1]]) : null,
      );
    });
    const by = (L.rp || []).map(successor),
      same = nextLaw(i),
      nl = same && !by.some((b) => docOf(b.key) === same[0]) ? same : null; // the one that says itself that it repeals this law is told of once
    const first = L.o[(isLaw ? "lov/" : "forskrift/") + x.k.slice(1)],
      orig = first
        ? el(
            "article",
            { class: "ev" },
            el("h3", {}, dn(x.k.slice(1, 11)) + ": Vedtatt"),
            el("p", { lang: langOf(first[0]) }, first[0]),
            storting(first, L.p["lov/" + x.k.slice(1)]),
          )
        : el("article", { class: "ev" }, el("h3", {}, dn(x.k.slice(1, 11)) + ": Vedtatt"), el("p", { lang: langOf(L.t) }, L.t));
    function storting(o, p) {
      return [
        el("p", { class: "soft" }, [o[3] ? "Foreslått av " + o[3] + "." : "", o[4] || ""].filter(Boolean).join(" ")),
        el(
          "p",
          { class: "wlinks" },
          o[1].map((z) =>
            el("span", {}, { proposal: "Forslaget: ", recommendation: "Komiteen: ", decision: "Vedtaket: " }[z[0]] || "", z[1]),
          ),
          o[2] ? out(o[2], "Vedtaket i Stortinget") : null,
          (p || []).filter((z) => z[1]).map((z) => out(z[1], z[0] || "Innstillingen")),
        ),
      ];
    }
    const toPar = (t) => {
      q.value = "";
      draw();
      tab("tekst");
      requestAnimationFrame(() => {
        const e = box.querySelector('[data-t="' + t + '"]');
        if (e) {
          // The search stays at the top, and on a phone it takes three lines: the heading of the section comes to rest under it
          e.style.scrollMarginTop = (e.closest("section[data-w]")?.querySelector(".tools")?.offsetHeight || 44) + 8 + "px";
          e.scrollIntoView({ block: "start" });
          e.classList.add("hit");
          setTimeout(() => e.classList.remove("hit"), 2600);
        }
      });
    };
    return {
      r,
      A: T,
      type: isLaw ? "Lov" : "Forskrift",
      name: L.n || L.t,
      sub: L.n && L.n !== L.t ? L.t : null,
      src: [ldUrl(L), "Åpne hos Lovdata"],
      more: ["konsekvens", "duties-doc"].map((at, z) => [
        old(at + "/" + encodeURIComponent((isLaw ? "law:" : "forskrift:") + x.k.slice(1))),
        z ? "Mulige plikter for kommuner" : "Hvis " + (isLaw ? "loven" : "forskriften") + " endres",
      ]),
      facts: [
        [
          "Gjelder fra",
          L.f
            ?.split(",")
            .map((s) => dn(s.trim()))
            .join(", ") || "Ikke oppgitt",
        ],
        ...by.map((b) => ["Oppheves av", b.fact]),
        ["Ansvarlig", L.m.join(", ") || "Ikke oppgitt"],
        ["Sist endret", r.changed == null ? "Ikke oppgitt" : say(r.changed)],
        ["Paragrafer", nf(L.s.length)],
        ["Står under den", nf(r.size) + " dokumenter"],
        ["Brukes i", nf(V.length) + " tjenester og " + nf(K.length) + " skjemaer"],
      ],
      go: [
        ["Se den i Tvillingen", "tvillingen", r],
        ["Se den i Lover og forskrifter", "lover", r],
        ["Endringer", "lovendringer", surf("lovendringer").rows.find((e) => e.doc === i)],
        F.length && ["Feil i regelen", "feil", F[0]],
        r.dep >= 0 && ["Departementet", "dep-" + slug(depName(r.dep))],
      ],
      at: x.at && (() => toPar(x.at)),
      raw: { lov: L },
      tabs: [
        ["tekst", "Teksten", L.s.length, [el("div", { class: "tools" }, q, jump, n), box]],
        [
          "historie",
          "Historien",
          L.h.length + 1,
          [
            el(
              "p",
              { class: "soft" },
              "Nyeste først. Datoen over hver endring er dagen den ble vedtatt. Når den begynner å gjelde, står under, der dataene sier det. Endringene er lest fra notene under hver paragraf hos Lovdata. Gamle ordlyder er ikke i de åpne filene.",
            ),
            ...hist,
            orig,
          ],
        ],
        [
          "kommer",
          "Det som kommer",
          L.k.length + by.length + (nl ? 1 : 0),
          com.length || nl || by.length
            ? [
                by.map((b) =>
                  el(
                    "article",
                    { class: "ev now" },
                    el("h3", {}, b.head),
                    el("p", {}, docOf(b.key) == null ? el("span", { lang: langOf(b.name) }, b.name) : rowLink(docRow(docOf(b.key)))),
                    el("p", {}, b.own + " " + b.when),
                    b.ahead && L.st === "in_force"
                      ? el("p", { class: "soft" }, isLaw ? "Til da gjelder loven du ser på nå." : "Til da gjelder forskriften du ser på nå.")
                      : null,
                  ),
                ),
                nl
                  ? el(
                      "article",
                      { class: "ev now" },
                      el("h3", {}, "En ny lov med samme navn er vedtatt"),
                      el(
                        "p",
                        {},
                        nl[1] == null ? "Dagen den begynner å gjelde, er ikke fastsatt." : "Den begynner å gjelde " + say(nl[1]) + ".",
                      ),
                      el("p", {}, rowLink(docRow(nl[0]))),
                    )
                  : null,
                com.length ? el("p", { class: "soft" }, "Endringer som er vedtatt, men ikke gjelder ennå.") : null,
                ...com,
              ]
            : [el("p", { class: "soft" }, "Vi har ikke funnet vedtatte endringer som ennå ikke gjelder.")],
        ],
        [
          "henger",
          "Henger sammen med",
          ls[0][1].length + ls[1][1].length + L.r.length,
          [
            el("h3", {}, "Bygger på (" + nf(ls[0][1].length) + ")"),
            ulist(ls[0][1], (o) => rowLink(o)),
            el("h3", {}, "Står under (" + nf(ls[1][1].length) + ")"),
            ulist(ls[1][1], (o) => rowLink(o)),
            el("h3", {}, "Andre regler som viser hit (" + nf(L.r.filter((z) => docOf(z[0]) != null).length) + ")"),
            ulist(
              L.r.filter((z) => docOf(z[0]) != null),
              (z) => [
                wbtn(DATA.docs[docOf(z[0])][0], { t: "law", k: z[0] }),
                z[2].length
                  ? el(
                      "span",
                      { class: "soft" },
                      " til " +
                        z[2]
                          .slice(0, 6)
                          .map((j) => parN(L.s[j][0]))
                          .join(", ") +
                        (z[2].length > 6 ? " og flere" : ""),
                    )
                  : null,
              ],
            ),
          ],
        ],
        [
          "tjenester",
          "Tjenester og skjemaer",
          V.length + K.length,
          [
            el(
              "div",
              { class: "aih" },
              kib("KI har koblet tjenestene til lovene. Skjemaene oppgir selv hvilke lover de bygger på."),
              el("h3", {}, "Tjenester (" + nf(V.length) + ")"),
            ),
            ulist(V, (o) => rowLink(o)),
            el("h3", {}, "Skjemaer (" + nf(K.length) + ")"),
            ulist(K, (o) => rowLink(o)),
          ],
        ],
        lawRoles(L, x.k, V),
        F.length ? ["feil", "Feil KI har funnet", F.length, F.map((f) => faultCard(f))] : null,
        kommuneTab(r),
      ],
    };
  },
  async svcid(x) {
    WD ||= await getF("win.json");
    return WT2.svc({ k: WD.tj.findIndex((t) => t.id === x.k) });
  },
  async formid(x) {
    WD ||= await getF("win.json");
    return WT2.form({ k: WD.forms.findIndex((t) => t.id === x.k) });
  },
  async svc(x) {
    WD ||= await getF("win.json");
    try {
      KLINK ||= await getF("kom-lenker.json");
    } catch {}
    const V = surf("tjenester"),
      r = V.rows[x.k],
      t = WD.tj[x.k],
      kid = KOM.stid.indexOf(t.id),
      // where a kommune has both a page and a form, the address may be to either, so the link says only whose it is
      withForm = kid < 0 ? [] : DATA.kom.rows.flatMap((q, i) => (KOM.form[i].includes(kid) ? [[komName(q[0]), KLINK?.[q[0]]?.[kid]]] : [])),
      ro = { duty: "Plikt", right: "Rett", may: "Kan gis", procedure: "Slik skal saken behandles", fee: "Gebyr", control: "Kontroll" },
      sols = [
        t.demo ? { n: "Prototype: " + WD.demo[t.demo].t, s: { t: "sol", ref: "demo", v: t.demo } } : null,
        ...t.reg.map((g) => ({
          n: g[0],
          by: pubN(g[1]),
          s: g[3] != null ? { t: "sol", ref: "form", v: g[3], own: g[1], cat: g[2], n: g[0] } : null,
          u: g[2],
        })),
        ...t.sys.map((i) => ({ n: WD.sys[i].title, by: WD.sys[i].owner, s: { t: "sol", ref: "sys", v: i } })),
        ...(t.ks || []).map((i) => ({ n: WD.ks[i].t, by: "KS Digital", s: { t: "sol", ref: "ks", v: i } })),
      ].filter(Boolean),
      K = surf("skjemaer").rows.filter((_, k) =>
        t.law.some((b) => b[1] && WD.forms[k].law.some((l) => l[0] === b[0] && String(l[1]) === String(b[1]))),
      );
    const ap = t.app.map((a) =>
      el(
        "dl",
        { class: "fx wide" },
        [
          ["Hvem avgjør klagen", a[0]],
          ["Frist", a[1]],
          ["Hvor du sender den", a[2]],
        ]
          .filter((z) => z[1]?.[0])
          .map(([w, z]) =>
            el(
              "div",
              {},
              el("dt", {}, w),
              el(
                "dd",
                {},
                z[0],
                z[1].map((p) => refBox(p.slice(0, 6), null, 0, p[6])),
              ),
            ),
          ),
      ),
    );
    return {
      r,
      A: V,
      type: "Tjeneste, " + r.area,
      name: r.name,
      ai: V.mark,
      src: tjGo(t),
      facts: [
        ["Gis av", t.st ? t.st[0] : V.kinds[r.kind][0]],
        ["Departement", t.st ? t.st[1] : depName(r.dep)],
        ["For", r.who],
        ["Gir", r.result || t.res],
        ["Paragrafer bak", nf(t.law.length)],
        ["Kommuner med skjema", t.kom == null ? null : nf(t.kom)],
      ],
      go: [
        ["Se den blant tjenestene", "tjenester", r],
        r.dep >= 0 && ["Departementet", "dep-" + slug(depName(r.dep))],
        r.giver !== "stat" && ["Kommunene", "kommune"],
      ],
      raw: { tjeneste: t },
      tabs: [
        [
          "om",
          "Om tjenesten",
          0,
          [
            // Only where build_basis.json has has_basis: a basis AI wrote, which the portal shows whole (issue #1421)
            t.bb
              ? el(
                  "div",
                  { class: "aib in" },
                  el(
                    "div",
                    { class: "aih" },
                    kib("KI har skrevet grunnlaget fra lover, forskrifter og veiledere.", ...madeBy("win.json tj.bb", "22. desember 2026", OPUS)),
                    el("h3", {}, "Grunnlag for å bygge løsningen"),
                  ),
                  el(
                    "p",
                    {},
                    "Regler, data, saksgang og testtilfeller, slik at et team eller en KI-agent kan lage en prototype. ",
                    out(P + "service-type/" + encodeURIComponent("service_type:" + t.id), "Se grunnlaget i portalen"),
                  ),
                )
              : null,
            ...(t.txt.length
              ? t.txt.map((p) =>
                  el(
                    "div",
                    { class: "says" },
                    el("p", { lang: langOf(p[0]) }, p[0]),
                    el(
                      "p",
                      { class: "soft" },
                      p[1].length
                        ? "Slik står det i " + p[1].map((s) => s[4] + " " + parN(s[1])).join(", ")
                        : p[2]
                          ? out(p[2], "Kilden")
                          : null,
                    ),
                  ),
                )
              : [el("p", {}, r.result || t.res || "Kildene beskriver ikke tjenesten nærmere.")]),
            el("h3", {}, "Hva loven sier"),
            ...t.law.map((b, i) => refBox(b.slice(0, 6), [ro[b[6]], b[7]].filter(Boolean).join(". "), i < 2)),
            t.law.length ? null : el("p", { class: "soft" }, "Vi har ikke funnet en regel tjenesten bygger på."),
          ],
        ],
        rolesTab(t, r),
        [
          "losning",
          "Løsninger",
          sols.length,
          [
            el(
              "p",
              { class: "soft" },
              sols.length
                ? "Trykk på en løsning for å se den her."
                : "Vi har ikke funnet noen ennå. Det betyr ikke at det ikke finnes noen.",
            ),
            sols.length
              ? ulist(sols, (o) => [o.s ? wbtn(o.n, o.s) : out(o.u, o.n), o.by ? el("span", { class: "soft" }, " " + o.by) : null])
              : null,
            el("h3", {}, "Let videre i katalogene"),
            ulist(SIX.cat, (c) => out(c[1], c[0])),
          ],
        ],
        [
          "skjema",
          "Skjemaer med samme regel",
          K.length,
          [
            el(
              "p",
              { class: "soft" },
              "Skjemaene bygger på minst én av de samme paragrafene. De kan gjelde noe annet enn denne tjenesten.",
            ),
            ulist(K, (o) => rowLink(o)),
          ],
        ],
        [
          "klage",
          "Klage",
          ap.length,
          [
            ap.length
              ? [
                  el(
                    "div",
                    { class: "aih" },
                    kib("KI har lest klagereglene. Ordene fra loven er lovens egne.", ...madeBy("win.json tj.app", "27. desember 2026")),
                    el("h3", {}, "Hvis du er uenig i vedtaket"),
                  ),
                  ...ap,
                ]
              : [el("p", { class: "soft" }, "Vi har ikke lest en egen klageregel for denne tjenesten.")],
            el("p", {}, toolLink("innbygger")),
          ],
        ],
        [
          "hvem",
          "Kommuner og kilder",
          t.pg.length + t.src.length + withForm.length,
          [
            t.pg.length ? el("h3", {}, "Slik beskriver kommunene den") : null,
            t.pg.length ? ulist(t.pg, (p) => [out(p[2], p[0]), el("span", { class: "soft" }, " " + p[1])]) : null,
            withForm.length ? el("h3", {}, "Kommuner der vi har funnet et skjema") : null,
            withForm.length ? ulist(withForm, ([n, u]) => (u ? out(u, n) : n)) : null,
            el("h3", {}, "Kilder"),
            ulist(t.src, (s) => out(s[1], s[0])),
          ],
        ],
      ],
    };
  },
  async form(x) {
    WD ||= await getF("win.json");
    const Z = surf("skjemaer"),
      r = Z.rows[x.k],
      f = WD.forms[x.k],
      dr = f.pv != null ? await drawn(f.pv) : null,
      bits = (h, L, w) =>
        L.length || w
          ? [
              el("h4", {}, h),
              ...L.map((a) => el("div", { class: "fld" }, el("b", {}, a), el("div", { class: "bx", "aria-hidden": "true" }, "…"))),
              w ? el("p", {}, w) : null,
            ]
          : [];
    return {
      r,
      A: Z,
      type: "Skjema" + (f.no ? " " + f.no : ""),
      name: r.name,
      ...formLinks(r, f, dr),
      facts: [
        ["Eier", r.owner],
        ["Timer i året", nf(r.hours)],
        ["Tid på nett", r.min == null ? null : nf(+r.min) + " minutter"],
        ["Tid på papir", f.mp == null ? null : nf(f.mp) + " minutter"],
        ["Innsendinger i året", r.subs == null ? null : nf(+r.subs)],
        ["På papir", r.paper == null ? null : nf(+r.paper) + " %"],
        ["Skal fylle det ut", f.units == null ? null : nf(f.units) + " virksomheter"],
        ["Språk", f.lang.join(", ")],
      ],
      go: [["Se det blant skjemaene", "skjemaer", r]],
      raw: { skjema: f, tegnet: dr },
      tabs: [
        [
          "skjema",
          "Hele skjemaet",
          dr ? dr.n : 0,
          dr
            ? formDraw(dr, r.owner)
            : [
                el(
                  "p",
                  { class: "note2" },
                  el("b", {}, "Vår tegning, ikke etatens skjema. "),
                  "Eieren har ikke lagt ut spørsmålene åpent. Dette er det Oppgaveregisteret sier at skjemaet spør om.",
                ),
                el(
                  "div",
                  { class: "paper" },
                  el("h3", {}, r.name),
                  ...bits("Skjemaet spør om", f.ask, f.askw),
                  ...bits("Skal legges ved", f.att, f.attw),
                  f.ask.length || f.askw || f.att.length || f.attw ? null : el("p", {}, "Registeret oppgir ikke hva skjemaet spør om."),
                ),
              ],
        ],
        [
          "bruk",
          "Hva det er til",
          0,
          [
            el("p", {}, r.why || "Ikke oppgitt."),
            f.who ? el("p", {}, f.who) : null,
            el("h3", {}, "Når det skal sendes"),
            ulist(f.occ, (o) => [
              el("b", {}, [o[0], o[1]].filter(Boolean).join(": ")),
              o[2] ? " " + o[2] : "",
              o[4] ? " " + timesAYear(o[4]) + "." : "",
              o[5].length ? " Frist: " + o[5].map(dayMonth).join(", ") : "",
            ]),
            f.org.length ? [el("h3", {}, "Hvem det gjelder"), el("p", {}, f.org.join(", "))] : null,
            f.ind.length ? el("p", {}, "Næringer: " + f.ind.join(", ")) : null,
          ],
        ],
        [
          "regler",
          "Reglene bak",
          f.law.length,
          [
            el("p", { class: "soft" }, "Skjemaet oppgir selv disse reglene i Oppgaveregisteret."),
            ...f.law.map((l, i) => (l[6] ? goneBox(l, i < 1) : refBox(l, null, i < 1))),
            f.law.length ? null : el("p", { class: "soft" }, "Vi fant ingen av reglene i dataene våre."),
          ],
        ],
        [
          "gjenbruk",
          "Henter fra andre",
          f.re.length,
          [el("p", { class: "soft" }, "Registre som skjemaet oppgir at det henter opplysninger fra."), ulist(f.re, (o) => o)],
        ],
      ],
    };
  },
  async feil(x) {
    WD ||= await getF("win.json");
    const Z = surf("feil"),
      r = Z.rows[x.k],
      e = WD.feil[x.k],
      k = r.doc ? WK(0, DATA.docs[r.doc.i]) : null,
      B = {
        text_shows: "Du kan se det i teksten selv",
        models_agree: "To KI-modeller har lest den hver for seg og er enige",
        source_says: "Kilden sier det selv",
      };
    let L = null,
      s = null;
    if (k)
      try {
        L = await lawFile(k);
        s = L.s.find((z) => z[3] === e[6]);
      } catch {}
    const url = r.links[1],
      hq = s && s[2].toLowerCase().includes(r.q.toLowerCase()) ? r.q : r.was || r.q;
    return {
      r,
      A: Z,
      type: "Feil: " + Z.kinds[r.kind][0],
      name: r.name,
      ai: Z.mark,
      src: [url, /lovdata/.test(url) ? "Åpne stedet hos Lovdata" : "Åpne kilden"],
      facts: [
        ["Ansvarlig", e[5].join(", ") || depName(r.dep)],
        ["Hvor alvorlig", ["", "Liten", "Merkbar", "Rydding"][r.w]],
        ["Hvordan vi vet det", B[e[10]]],
        ["Lest på nytt", e[4] ? "Ja, av en annen KI-modell" : "Nei"],
        ["Funnet", dn(e[8])],
        ["Sto fortsatt slik", dn(e[9])],
        ["Bygger på regelen", r.doc ? nf(r.doc.size) + " dokumenter" : null],
        ["Kan angå kommuner", e[12] ? "Ja" : null],
      ],
      go: [
        ["Se den blant feilene", "feil", r],
        r.b && ["Skriv om i Lovlab", "lovlab", surf("lovlab").rows.find((z) => z.id === "rf" + x.k)],
        r.doc && ["Regelen i Tvillingen", "tvillingen", r.doc],
      ],
      raw: {
        feil: {
          tittel: r.name,
          sitat: r.q,
          galt: r.wrong,
          betydning: r.why,
          forslag: r.fix,
          fra: r.was,
          til: r.b,
          kilde: url,
          detaljer: e,
        },
      },
      tabs: [
        [
          "feilen",
          "Feilen",
          0,
          [
            el(
              "div",
              { class: "cards" },
              el(
                "section",
                { class: "card" },
                el("h3", {}, "Slik står det nå"),
                s ? parBox(L, s, hq) : [el("blockquote", { lang: langOf(r.q) }, r.q), out(url, "Åpne stedet")],
              ),
              el(
                "section",
                { class: "card aib" },
                el("div", { class: "aih" }, kib(...Z.mark.slice(1)), el("h3", {}, "Hva er galt")),
                el("p", {}, r.wrong),
                el("h4", {}, "Hvorfor det betyr noe"),
                el("p", {}, r.why),
                el("h4", {}, "Forslag til retting"),
                el("p", {}, r.fix),
                r.b
                  ? el(
                      "div",
                      { class: "diff" },
                      el("p", {}, el("span", { class: "soft" }, "Nå: "), el("del", { lang: langOf(r.was || r.q) }, r.was || r.q)),
                      el("p", {}, el("span", { class: "soft" }, "Nytt: "), el("ins", { lang: langOf(r.b) }, r.b)),
                    )
                  : null,
              ),
            ),
            e[0].length ? el("h3", {}, "Det den ikke stemmer med (" + e[0].length + ")") : null,
            ...e[0].map((a) =>
              el(
                "section",
                { class: "card" },
                el("h4", {}, a[0] + " " + (a[1] || "")),
                el("blockquote", { lang: langOf(a[2]) }, a[2]),
                el(
                  "div",
                  { class: "acts" },
                  a[4] ? wbtn("Les den her", { t: "law", k: a[4], at: a[5] }) : null,
                  a[3] ? out(a[3], /lovdata/.test(a[3]) ? "Åpne hos Lovdata" : "Åpne kilden") : null,
                ),
              ),
            ),
            e[1] ? el("p", {}, e[1]) : null,
          ],
        ],
        [
          "tekst",
          "Tekst til endringen",
          e[2] ? 1 : 0,
          e[2]
            ? [
                el(
                  "div",
                  { class: "aih" },
                  kib(
                    "KI har skrevet teksten slik en endringslov eller endringsforskrift skriver det. En jurist må lese den først.",
                    ...Z.mark.slice(2),
                  ),
                  el("h3", {}, "Klar til å lime inn i et utkast"),
                ),
                el("blockquote", { lang: langOf(e[2]) }, e[2]),
                e[3] ? el("p", {}, e[3]) : null,
              ]
            : [el("p", { class: "soft" }, "KI har ikke skrevet en ferdig endringstekst for denne."), e[3] ? el("p", {}, e[3]) : null],
        ],
        [
          "andre",
          "Andre feil i samme tekst",
          Z.rows.filter((z) => z.law === r.law && z !== r).length,
          Z.rows
            .filter((z) => z.law === r.law && z !== r)
            .slice(0, 60)
            .map(faultCard),
        ],
      ],
    };
  },
  async bill(x) {
    WD ||= await getF("win.json");
    const Z = surf("stortinget"),
      r = Z.rows[x.k],
      b = WD.bills[x.k];
    return {
      r,
      A: Z,
      type: "Lovforslag",
      name: r.name,
      src: [r.links[1], "Åpne saken i Stortinget"],
      facts: Z.facts(r)
        .slice(0, 3)
        .concat([
          ["Hvor det er", r.st],
          ["Det neste", r.next ? Z.cols[2].v(r) + ", " + say(r.next[1]) : "Ikke fastsatt"],
        ]),
      go: [["Se det blant forslagene", "stortinget", r]],
      raw: { forslag: { navn: r.name, nummer: r.ref, komite: r.komite, steg: r.ev, dokumenter: b[0], lover: b[1] } },
      tabs: [
        [
          "gang",
          "Gangen i saken",
          r.ev.length,
          [...r.ev]
            .reverse()
            .map((e) =>
              el("article", { class: "ev" + (e[1] >= TODAY ? " now" : "") }, el("h3", {}, say(e[1])), el("p", {}, EV[e[0]] || e[2])),
            ),
        ],
        ["dok", "Dokumentene", b[0].length, [ulist(b[0], (d) => out(d[1].replace(/^http:/, "https:"), d[0]))]],
        [
          "lover",
          "Loven den vil endre",
          b[1].length,
          [
            ...b[1].map((l) =>
              refBox(
                [(l.document_id.startsWith("law:") ? "l" : "f") + l.document_id.split(":")[1], null, null, null, l.as_written],
                null,
                1,
              ),
            ),
            b[1].length ? null : el("p", { class: "soft" }, "Vi kjenner ikke igjen en lov i tittelen."),
          ],
        ],
        b[2].length
          ? [
              "kom",
              "Kommunene",
              b[2].length,
              [
                el("p", {}, "Et program fant disse ordene i forslaget: " + b[2].join(", ") + "."),
                el("p", { class: "soft" }, "Det betyr ikke at kommunen får en ny plikt."),
              ],
            ]
          : null,
      ],
    };
  },
  async sol(x) {
    WD ||= await getF("win.json");
    const Z = surf("losninger");
    if (x.ref === undefined) {
      const q = Z.rows[x.k].sol;
      x = { ...x, ...q };
      const o = Z.rows[x.k];
      if (/^(stat|felles|liv)$/.test(o.sol.ref)) return solWin(o, Z);
    }
    const r = (Z && Z.rows.find((o) => o.sol.ref === x.ref && o.sol.v === x.v)) || null,
      T = WD.tj
        .map((t, i) => i)
        .filter((i) => {
          const t = WD.tj[i];
          return x.ref === "demo"
            ? t.demo === x.v
            : x.ref === "sys"
              ? t.sys.includes(x.v)
              : x.ref === "ks"
                ? t.ks.includes(x.v)
                : t.reg.some((g) => g[3] === x.v);
        }),
      svcs = [
        "tjeneste",
        "Tjenestene den er for",
        T.length,
        [
          el("div", { class: "aih" }, kib("KI har koblet løsningene til tjenestene."), el("h3", {}, "Tjenester")),
          ulist(T, (i) => rowLink(surf("tjenester").rows[i])),
        ],
      ],
      go = [r && ["Se den blant løsningene", "losninger", r], T.length && ["Tjenesten", "tjenester", surf("tjenester").rows[T[0]]]];
    if (x.ref === "demo") {
      const d = WD.demo[x.v],
        h = await getF("demo-" + x.v + ".json"),
        u = "https://forvaltningstvilling.no/demo/" + x.v + "/";
      return {
        r,
        A: Z,
        type: "Prototype",
        name: d.t,
        ai: ["", "KI har laget prototypen og sakene i den. Sakene er oppdiktet.", dn(d.on)],
        src: [u, "Åpne i eget vindu"],
        facts: [
          ["For", d.s],
          ["Rette svar i testen", nf(d.n.passed) + " av " + nf(d.n.of)],
          ["Prøvd", dn(d.n.on)],
        ],
        go,
        raw: { prototype: d },
        tabs: [
          [
            "prov",
            "Prøv den her",
            0,
            [
              el("p", { class: "note2" }, el("b", {}, "En prototype med oppdiktede saker. "), "Ikke bruk den i en ekte sak."),
              el("iframe", { class: "demo", title: d.t, srcdoc: h.h, sandbox: "allow-scripts allow-popups allow-forms allow-modals" }),
            ],
          ],
          [
            "mangler",
            "Det den ikke kan",
            d.g.length + d.q.length,
            [el("h3", {}, "Dette manglet i reglene"), ulist(d.g, (o) => o), el("h3", {}, "Dette må noen avgjøre"), ulist(d.q, (o) => o)],
          ],
          svcs,
        ],
      };
    }
    const kom =
        r && r.places
          ? [
              "kommuner",
              "Kommuner",
              r.places.size,
              [
                el(
                  "p",
                  {},
                  "Oppgitt av " +
                    nf(r.places.size) +
                    " kommuner" +
                    (r.note ? ", for " + r.note : "") +
                    ". Kilden er KS Digitals oversikt fra august 2026. Der står hva kommunen har oppgitt for opplysninger fra Skatteetaten, ikke alle systemene den har.",
                ),
                out(SIX.cat[3][1], "Oversikten hos KS"),
                ulist(
                  [...r.places.keys()].map((i) => DATA.kom.rows[i]).sort((a, b) => a[1].localeCompare(b[1], "nb")),
                  (o) => o[1],
                  60,
                ),
              ],
            ]
          : null,
      inCat = [
        "kat",
        "Finn flere løsninger",
        0,
        [el("p", { class: "soft" }, "Her ligger katalogene vi har hentet fra."), ulist(SIX.cat, (c) => out(c[1], c[0]))],
      ];
    if (x.ref === "ks") {
      const s = WD.ks[x.v];
      return {
        r,
        A: Z,
        type: s.dev ? "Løsning fra KS, under utvikling" : "Løsning fra KS",
        name: s.t,
        src: [s.u, "Åpne hos KS Digital"],
        facts: [
          ["Eier", "KS Digital"],
          ["Status", s.dev ? "Under utvikling" : "KS Digital tilbyr den"],
          ["Lest", ABOUT?.outside_read_on ? dn(ABOUT.outside_read_on) : "Dato mangler"],
        ],
        go,
        raw: { ks: s },
        tabs: [
          [
            "om",
            "Hva den gjør",
            0,
            [
              el("p", {}, s.d),
              el("p", { class: "soft" }, "Slik beskriver KS Digital den på nettsiden sin."),
              out(s.u, "Les mer hos KS Digital"),
            ],
          ],
          svcs,
          inCat,
        ],
      };
    }
    if (x.ref === "sys") {
      const s = WD.sys[x.v],
        kd = {
          open_source: "Åpen kildekode",
          source_available: "Koden er offentlig, lisens ikke lest",
          shared_public: "Felles offentlig løsning",
          commercial: "Kommersiell løsning",
          planned: "Planlagt",
        };
      return {
        r,
        A: Z,
        type: "System",
        name: s.title,
        ai: ["", "KI har lest nettsiden til løsningen og skrevet beskrivelsen.", dn(s.checked_on)],
        src: [s.url, /github/.test(s.url) ? "Åpne på GitHub" : /\.xlsx/.test(s.url) ? "Åpne oversikten hos KS" : "Åpne løsningens side"],
        facts: [
          ["Eier", s.owner],
          ["Slags", kd[s.kind] || "Ikke oppgitt"],
          ["Lisens", s.licence],
          ["Land", s.country],
        ],
        go,
        raw: { system: s },
        tabs: [
          [
            "om",
            "Hva den gjør",
            0,
            [
              el("p", {}, s.does),
              s.note ? el("p", { class: "soft" }, s.note) : null,
              out(s.url, /github/.test(s.url) ? "Koden på GitHub" : "Kilden"),
            ],
          ],
          svcs,
          kom,
          inCat,
        ],
      };
    }
    const p = await drawn(x.v);
    return {
      r,
      A: Z,
      type: "Løsning, skjema på nett",
      name: x.n || p.t,
      src: [p.u, "Åpne det ekte skjemaet"],
      more: [x.cat && [x.cat, "Felles datakatalog"], [p.j, "Definisjonen"]],
      facts: [
        ["Eier", pubN(x.own) || (r && r.by)],
        ["Sider", nf(p.p.length)],
        ["Felt", nf(p.n)],
        ["Hentet", dn(p.on)],
      ],
      go,
      raw: { losning: p },
      tabs: [["skjema", "Hele skjemaet", p.n, formDraw(p, pubN(x.own))], svcs],
    };
  },
  async lab(x) {
    const r = x.r,
      Z = surf("lovlab"),
      k = r.doc ? WK(0, DATA.docs[r.doc.i]) : null,
      L = k ? await lawFile(k) : null,
      no = /§ ([\w-]+)/.exec(r.name)?.[1],
      s = L && L.s.find((z) => String(z[0]) === no);
    return {
      r,
      A: Z,
      type: "Lovlab",
      name: r.name,
      ai: Z.mark,
      src: L ? [ldUrl(L, no), "Åpne hos Lovdata"] : null,
      facts: [["Hva saken er", r.eff]],
      go: [["Skriv om i Lovlab", "lovlab", r], r.doc && ["Regelen i Tvillingen", "tvillingen", r.doc]],
      raw: { utkast: { navn: r.name, na: r.q, forslag: r.b, for: r.pro, mot: r.con } },
      tabs: [
        [
          "ut",
          "Nå og forslag",
          0,
          [
            el(
              "div",
              { class: "cards" },
              el(
                "section",
                { class: "card" },
                el("h3", {}, "Slik står det nå"),
                s ? parBox(L, s, r.q) : el("blockquote", { lang: langOf(r.q) }, r.q),
              ),
              el(
                "section",
                { class: "card aib" },
                el("div", { class: "aih" }, kib(...Z.mark.slice(1)), el("h3", {}, r.b ? "Forslag" : "Kan stå som den er")),
                r.b ? el("p", { lang: langOf(r.b) }, r.b) : null,
                r.pro ? el("p", {}, el("b", {}, "For: "), r.pro) : null,
                r.con ? el("p", {}, el("b", {}, "Mot: "), r.con) : null,
                r.prot ? el("p", {}, el("b", {}, "Verner: "), r.prot) : null,
              ),
            ),
          ],
        ],
      ],
    };
  },
  async qol(x) {
    return lkWin(x);
  },
  async row(x) {
    const r = x.r,
      Z = x.Z ? surf(x.Z) : r.level === "o" ? U.find((u) => u.id === "olje") || OS : r.level ? KS : A,
      whole = body2(r, 1, Z, A)
        .filter(Boolean)
        .filter((n) => n.tagName !== "H2" && !(n.classList?.contains("aih") && n.querySelector("h2")) && !n.classList?.contains("acts")),
      tabs = [["det", "Detaljer", 0, whole]];
    if (r.level === "k") {
      WD ||= await getF("win.json");
      const L = await readLok(r.code);
      const pg = WD.tj.flatMap((t, i) => t.pg.filter((p) => p[0] === r.name || r.name.startsWith(p[0] + " ")).map((p) => [i, ...p]));
      tabs.push(
        [
          "lokale",
          "Lokale forskrifter",
          L?.length || 0,
          [
            el("p", { class: "soft" }, "Nyeste først. Trykk for å lese dem hos Lovdata."),
            !L
              ? notRead()
              : ulist(
                  L,
                  (l) => [
                    out("https://lovdata.no/dokument/" + l[2], l[0]),
                    el("span", { class: "soft" }, " " + dn(l[1])),
                    l[3].length
                      ? el(
                          "span",
                          { class: "soft" },
                          ". Bygger på ",
                          l[3].flatMap((b, z) => [
                            z ? ", " : "",
                            docOf(b[0]) != null ? wbtn(b[2] + " " + parN(b[1]), { t: "law", k: b[0] }) : b[2],
                          ]),
                        )
                      : null,
                  ],
                  60,
                ),
          ],
        ],
        [
          "tj",
          "Tjenester på kommunens side",
          pg.length,
          [ulist(pg, (p) => [out(p[3], p[2]), el("span", { class: "soft" }, " "), wbtn("Reglene bak", { t: "svc", k: p[0] })], 80)],
        ],
      );
    }
    const u = r.links?.[1] || r.links?.[0];
    return {
      r,
      A: Z,
      type: Z.kinds?.[r.kind]?.[0] || (r.level === "k" ? "Kommune" : Z.name),
      name: r.name,
      ai: r.ai ? Z.mark || ["", "KI har foreslått dette.", ""] : null,
      src: u ? [u, "Åpne hos " + (srcName(u) === "Kilden" ? "kilden" : srcName(u))] : null,
      facts: (r.a ? [] : Z.facts(r)).slice(0, 8),
      go: [r.to && ["Åpne departementet", r.to], r.level === "k" && ["Vis i Kommune", "kommune"]],
      raw: {
        rad: Object.fromEntries(
          Object.entries(r).filter(([, v]) => typeof v !== "object" || (Array.isArray(v) && typeof v[0] !== "object")),
        ),
      },
      tabs,
    };
  },
};
