/* ---- Details: the same for a dot and for a row ---- */
function choose(r) {
  if (isEasy()) return ezOpen(r);
  if (r.imp) return caseGo(r); // an improvement is a work surface of its own
  if ((A.id === "min" || A.alt) && innerWidth > 760) {
    if (sel === r && $("app").classList.contains("det")) {
      sel = null;
      osel = null;
      $("app").classList.add("nodet");
      $("app").classList.remove("det");
    } else {
      osel = null;
      sel = r;
      side(specOf(r));
      rowOnMap(r);
    }
    $("rows")
      .querySelectorAll("tbody tr")
      .forEach((t) => t.classList.toggle("on", !!sel && t.dataset.id === sel.id));
    $("desk")
      .querySelectorAll(".cd")
      .forEach((t) => t.classList.toggle("on", !!sel && t.dataset.r === sel.id));
    if (sel) seeRow(sel);
    return;
  }
  if (A.id === "min" || A.alt) return bigWin(r);
  osel = null;
  if (!A.measures && (r.level || sel?.level)) {
    const same = sel === r;
    if (r.level) {
      lockTo(same || r.level !== "k" ? "" : r.code, 1);
      carry();
      whoFill();
      base = A.rows.filter((x) => through(x));
    }
    if (A.rows.some((x) => x.places)) narrow(true);
  }
  if (r.level && A.measures && !A.ok(r)) {
    S.city = "";
    setMeasure(r.level === "b" ? "b-old" : "old");
  }
  sel = sel === r ? null : r;
  if (A.views[S.view][1] === "draft") {
    delete $("lab").dataset.r;
    drawLab();
  }
  $("app").classList.toggle("nodet", !sel);
  $("app").classList.toggle("det", !!sel);
  detail();
  if (isFolk()) {
    layout();
    figures();
  }
  $("rows")
    .querySelectorAll("tbody tr")
    .forEach((t) => t.classList.toggle("on", !!sel && t.dataset.id === sel.id));
  if (far()) {
    if (!A.measures) layout();
    frameTo();
  }
  act();
  if (sel) seeRow(sel);
  else if (PK) delete PK.mark;
  if (sel) seeDet();
  wake();
}
/* In one column the details stand over the table, and a press far down could open them above the window (issue #1326): then the page goes to them. */
function seeDet() {
  if (innerWidth > 760) return;
  const d = $("det"),
    y = d.getBoundingClientRect().top,
    bar = $("time").offsetHeight + (parseFloat(getComputedStyle($("time")).top) || 0); // the timeline stands still at the top, over what rolls
  if (y >= bar - 1 && y < innerHeight - 40) return;
  d.style.scrollMarginTop = bar + "px";
  d.scrollIntoView({ block: "start" });
  const h = d.querySelector("h2");
  if (!h) return;
  h.setAttribute("tabindex", "-1");
  h.focus({ preventScroll: true });
}
function body(r, whole) {
  return body2(r, whole, r.level === "o" ? OS : r.level ? KS : A, A);
}
function body2(r, whole, A, A1) {
  const money = r.a,
    H = [
      r.ai || r.a
        ? el(
            "div",
            { class: "aih" },
            kib(
              r.a
                ? "KI har sortert postene i statsbudsjettet etter hvem pengene " +
                    (r.side === "out" ? "går til" : "kommer fra") +
                    ". Beløpene er statens egne."
                : (r.mk || A.mark)?.[1] ||
                    "KI har foreslått tjenesten ut fra lover og offentlige nettsider. Lovene og datoene er kildenes egne.",
              (r.mk || A.mark)?.[2],
              (r.mk || A.mark)?.[3],
            ),
            el("h2", {}, r.name),
          )
        : el("h2", {}, r.name),
    ];
  if (!whole && HELPAT[r.e?.id]) H.push(helpNow(r.e.id));
  if (money) {
    const k = A.riverAt(S.t);
    H.push(
      el("p", {}, r.what),
      el(
        "p",
        {},
        el("strong", {}, nf(r.a[k], 1) + " milliarder kroner i " + DATA.money.years[k] + ". "),
        before(r, k) != null ? "Året før var det " + nf(before(r, k), 1) + "." : k ? r.cut[1] + ", så året før kan ikke sammenlignes." : "",
      ),
      el("h3", {}, "År for år"),
      el(
        "ul",
        {},
        r.a
          .map((v, i) => el("li", {}, DATA.money.years[i] + ": " + nf(v, 1) + " mrd. kr"))
          .reverse()
          .slice(0, whole ? 20 : 3),
      ),
      moneyMore(r),
      el("div", { class: "acts" }, el("button", { type: "button", class: "pri", onclick: () => openWin(r) }, "Se alle poster og år")),
    );
    return H;
  }
  H.push(
    el(
      "ul",
      {},
      A.facts(r).map(([a, b]) => el("li", {}, el("span", { class: "soft" }, asShown(a) + ": "), b)),
    ),
  );
  if (r.pay?.[2]?.length) H.push(payBox(r, whole));
  const why = whyOf(r);
  if (why.length)
    H.push(
      el(
        "div",
        { class: "aib in" },
        el("div", { class: "aih" }, kib(), el("h3", {}, "Hvorfor se på denne")),
        el(
          "ul",
          {},
          why.map((w) => el("li", {}, ...w)),
        ),
      ),
    );
  const IMP = IMPROVE ? impOf(r) : [];
  if (IMP.length)
    H.push(
      el(
        "div",
        { class: "aib in" },
        el("div", { class: "aih" }, kib(), el("h3", {}, "Forbedringer (" + nf(IMP.length) + ")")),
        el(
          "ul",
          {},
          IMP.slice(0, whole ? 40 : 3).map((x) =>
            el("li", {}, el("button", { type: "button", class: "lnk", onclick: () => caseGo(x) }, x.name)),
          ),
        ),
      ),
    );
  if (r.to)
    H.push(
      el(
        "div",
        { class: "acts" },
        el(
          "button",
          {
            type: "button",
            class: "pri",
            onclick: () => {
              location.hash = r.to;
            },
          },
          "Åpne departementet",
        ),
      ),
    );
  if (r.level === "k" && !whole)
    H.push(
      el(
        "div",
        { class: "acts" },
        el(
          "button",
          { type: "button", class: "pri", onclick: () => lockTo(store.lock === r.code ? "" : r.code) },
          ico("lock", 16),
          " ",
          store.lock === r.code ? "Lås opp" : "Jobb med " + r.name,
        ),
      ),
    );
  H.push(
    el(
      "div",
      { class: "acts" },
      whole || r.lever || r.to || r.chap
        ? null
        : el(
            "button",
            { type: "button", class: "pri", onclick: () => openWin(r) },
            {
              law: "Les teksten",
              form: "Se hele skjemaet",
              formid: "Se hele skjemaet",
              sol: "Se alt om løsningen",
              feil: "Se hele feilen",
              forb: "Se hele saken",
            }[specOf(r).t] || "Se alle detaljer",
          ),
      r.links[1]
        ? out(
            r.links[1],
            /lovdata/.test(r.links[1])
              ? "Åpne hos Lovdata"
              : /github/.test(r.links[1])
                ? "GitHub"
                : /ksdigital/.test(r.links[1])
                  ? "KS Digital"
                  : r.links[1] === ALTR
                    ? "Altinns register"
                    : "Kilden",
          )
        : null,
      r.links[0]?.includes("ssb") ? out(r.links[0], "SSB") : null,
    ),
  );
  const P1 = ownP(),
    h = r.hits.filter((d) => d >= P1.from && d <= P1.t),
    all = r.hits.filter((d) => d >= P1.from && d <= P1.to).length;
  if (!A.yearly && !A.only && !r.level && !A.notime && !r.chap && A.id !== "stortinget")
    if (!r.still)
      H.push(
        el("h3", {}, "Endringer fra " + say(P1.from) + " til " + say(P1.t) + " (" + h.length + ")"),
        h.length
          ? el(
              "ul",
              {},
              h
                .slice(whole ? -200 : -4)
                .reverse()
                .map((d) => el("li", {}, say(d))),
            )
          : el("p", { class: "soft" }, "Ingen mellom disse datoene."),
        P1.t < P1.to ? el("p", { class: "soft" }, "I hele perioden, fram til " + say(P1.to) + ": " + nf(all) + ".") : null,
      );
  if (r.places && !r.sol) {
    const P2 = [...r.places].map(([k, [no, n]]) => [DATA.kom.rows[k], no, n]),
      nm = P2.filter((x) => x[1] != null),
      lo = P2.filter((x) => x[2]).sort((a, b) => b[2] - a[2]),
      how = nm.length > 12 ? nf(nm.length) + " kommuner" : nm.map((x) => x[0][1] + " (§ " + x[1] + ")").join(", ");
    H.push(
      el("h3", {}, "På kartet"),
      nm.length ? el("p", {}, "Teksten nevner " + how + ".") : null,
      lo.length
        ? el(
            "p",
            {},
            nf(lo.reduce((n, x) => n + x[2], 0)) +
              " lokale forskrifter i " +
              nf(lo.length) +
              " kommuner bygger på den. Flest i " +
              lo
                .slice(0, 3)
                .map((x) => x[0][1] + " (" + x[2] + ")")
                .join(", ") +
              ".",
          )
        : null,
      far()
        ? null
        : el(
            "p",
            {},
            el(
              "button",
              {
                type: "button",
                class: "btn",
                onclick: () => {
                  $("dlg").open && $("dlg").close();
                  S.view = A1.views.findIndex((v) => v[1] === "map");
                  S.gm = "own";
                  rail();
                  layout();
                  mark();
                  wake();
                },
              },
              "Vis på kartet",
            ),
          ),
    );
  }
  for (const [w, L] of A.lists(r))
    if (L.length)
      H.push(
        el("h3", {}, w + " (" + nf(L.length) + ")"),
        el(
          "ul",
          {},
          L.slice(0, whole ? 100 : 5).map((x) =>
            el(
              "li",
              {},
              whole || !A1.rows.includes(x)
                ? wbtn(x.name, specOf(x))
                : el(
                    "button",
                    {
                      type: "button",
                      class: "lnk",
                      onclick: () => {
                        sel = null;
                        choose(x);
                      },
                    },
                    x.name,
                  ),
              A.only && x.changed != null && !sel.wait ? " " + say(x.changed) : "",
            ),
          ),
        ),
      );
  return H;
}
