/* ---- The table ---- */
/* ---- The table: every column can be sorted, filtered, moved and made wider from its own heading. What is filtered here also holds for the picture and the key figures. ---- */
const ICO = {
    link: '<path d="M10 14a4 4 0 0 0 6 .4l3-3a4 4 0 0 0-5.7-5.7L12 7M14 10a4 4 0 0 0-6-.4l-3 3a4 4 0 0 0 5.7 5.7L12 17"/>',
    mark: '<path d="M7 4h10v16l-5-4-5 4z"/>',
    copy: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M15 5H6a2 2 0 0 0-2 2v9"/>',
    sheet: '<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M4 10h16M4 15h16M10 4v16"/>',
    sort: '<path d="M8 6v12M8 18l-3-3M8 18l3-3M16 18V6M16 6l-3 3M16 6l3 3"/>',
    up: '<path d="M12 19V5M12 5l-5 5M12 5l5 5"/>',
    down: '<path d="M12 5v14M12 19l-5-5M12 19l5-5"/>',
    menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
    filter: '<path d="M4 6h16M7 12h10M10 18h4"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    x: '<path d="M6 6l12 12M18 6 6 18"/>',
    find: '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>',
    open: '<path d="M9 5H5v14h14v-4M13 4h7v7M20 4l-9 9"/>',
    out: '<path d="M7 17 17 7M9 7h8v8"/>',
    load: '<path d="M12 4v11M12 15l-4-4M12 15l4-4M5 20h14"/>',
    grip: '<path d="M9 6h.01M9 12h.01M9 18h.01M15 6h.01M15 12h.01M15 18h.01" stroke-width="2.6"/>',
    eye: '<path d="M3 12s3.5-6 9-6 9 6 9 6-3.5 6-9 6-9-6-9-6z"/><circle cx="12" cy="12" r="2.6"/>',
    left: '<path d="M19 12H5M5 12l5-5M5 12l5 5"/>',
    right: '<path d="M5 12h14M19 12l-5-5M19 12l-5 5"/>',
  },
  ico = (k, s = 18) => {
    const t = document.createElement("template");
    t.innerHTML =
      '<svg viewBox="0 0 24 24" width="' +
      s +
      '" height="' +
      s +
      '" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      ICO[k] +
      "</svg>";
    return t.content.firstChild;
  };
const KCOL = ["Type", "Hvem gir den", "Slags feil", "Hva slags", "Hvor den finnes", "Fra"],
  DATEW = /^\d+\. (januar|februar|mars|april|mai|juni|juli|august|september|oktober|november|desember) \d{4}$/;
/* What a column is: the kind, the department, a list of words, a number, a day or free text */
function roles0() {
  if (A.roled) return;
  A.roled = 1;
  const many = A.kinds.length > 1 && !A.noKind && !A.measures;
  for (const c of A.cols) {
    if (many && (KCOL.includes(c.h) || (A.sim && c.h === "Område")) && !A.cols.some((x) => x.role === "kind")) c.role = "kind";
    else if (c.h === "Departement" && !A.dept) c.role = "dep";
    else if (A.area && (c.h === "Område" || c.h === "Tjenesteområde")) c.role = "area";
  }
  if (many && !A.cols.some((c) => c.role === "kind"))
    A.cols.push({ h: A.kindLabel || "Slags", role: "kind", v: (r) => A.kinds[r.kind][0] });
}
function roles() {
  roles0();
  if (A.typed) return;
  A.typed = 1;
  for (const c of A.cols) {
    if (c.role || c.multi) {
      c.t = "cat";
      continue;
    }
    if (c.sv) continue;
    const L = [];
    for (const r of A.rows) {
      const v = c.v(r);
      if (v != null && v !== "–") {
        L.push([v, c.f ? c.f(r) : v]);
        if (L.length >= 400) break;
      }
    }
    c.t =
      L.length && L.every((x) => typeof x[0] === "number")
        ? L.some((x) => DATEW.test(x[1]))
          ? "day"
          : "num"
        : new Set(L.map((x) => x[0])).size <= Math.min(80, Math.max(12, L.length * 0.5))
          ? "cat"
          : "text";
  }
}
const colBy = (h) => A.cols.find((c) => c.h === h),
  fOf = (c) =>
    c.role === "kind"
      ? A.kinds.every((_, i) => S.kinds.has(i))
        ? null
        : { in: [...S.kinds].map((i) => A.kinds[i]?.[0]) }
      : c.role === "dep" && S.dep !== ""
        ? { in: [depName(+S.dep)] }
        : c.role === "area" && S.area
          ? { in: [S.area] }
          : S.cf?.[c.h] || null;
function setF(c, f) {
  S.cf ||= {};
  if (f && f.in && !f.in.length) f = null;
  if (f && !f.in && f.min == null && f.max == null && !f.has) f = null;
  delete S.cf[c.h];
  if (c.role === "kind") S.kinds = new Set(f ? f.in.map((n) => A.kinds.findIndex((k) => k[0] === n)) : A.kinds.map((_, i) => i));
  else if (c.role === "dep") {
    S.dep = f && f.in.length === 1 ? String(DEP.findIndex((_, i) => depName(i) === f.in[0])) : "";
    if (S.dep === "-1") S.dep = "";
    if (f && S.dep === "") S.cf[c.h] = f;
  } else if (c.role === "area") {
    S.area = f && f.in.length === 1 ? f.in[0] : "";
    if (f && !S.area) S.cf[c.h] = f;
  } else if (f) S.cf[c.h] = f;
  shown = 60;
  $("rows").scrollTop = 0;
  apply();
}
const wordsOf = (c, r) => (c.multi ? c.vs(r) : [wordOf(c, r)]),
  wordOf = (c, r) => (c.role === "kind" ? A.kinds[r.kind][0] : String(c.v(r) ?? "–")),
  passes = (c, f, r) => {
    if (f.in) return wordsOf(c, r).some((w) => f.in.includes(w));
    const v = c.v(r);
    if (f.has)
      return String(v ?? "")
        .toLowerCase()
        .includes(f.has.toLowerCase());
    return typeof v === "number" && (f.min == null || v >= f.min) && (f.max == null || v <= f.max);
  };
/* The rows the choices let through; `skip` leaves one column's own filter out, so that its menu can show what else there is */
function through(r, skip) {
  return (
    (!A.ok || A.ok(r)) &&
    whoOk(r, skip?.who) &&
    fltOk(r) &&
    (!S.city || r.level !== "b" || r.fylke === S.city) &&
    (skip?.role === "kind" || (r.kk || [r.kind]).some((k) => S.kinds.has(k))) &&
    (skip?.role === "dep" || S.dep === "" || r.dep === +S.dep) &&
    (skip?.role === "area" || !A.area || !S.area || r.area === S.area) &&
    Object.entries(S.cf || {}).every(([h, f]) => {
      const c = colBy(h);
      return !c || c === skip || passes(c, f, r);
    })
  );
}
/* Under a ministry filter, the bills the data gives no ministry: the filter cannot show them, so the table says how many (issue #1313) */
function noDepBills() {
  const n = S.dep === "" ? 0 : A.rows.filter((r) => r.bill && r.dep < 0 && through(r, { role: "dep" })).length;
  return n ? nf(n) + " lovforslag har ikke noe departement i dataene, så de vises ikke når du velger departement. " : "";
}
const valW = (c, v) => (c.t === "day" ? say(v).replace(/^(\d+\. \S{3})\S*/, "$1") : nf(v, Math.abs(v) < 10 ? 1 : 0)),
  fWords = (c, f) =>
    f.in
      ? f.in.length > 2
        ? f.in.length + " valgt"
        : f.in.join(", ")
      : f.has
        ? "inneholder «" + f.has + "»"
        : f.min != null && f.max != null
          ? valW(c, f.min) + " til " + valW(c, f.max)
          : f.min > 0 && f.min < 1
            ? "har tall"
            : f.min != null
              ? "fra " + valW(c, f.min)
              : "til " + valW(c, f.max);
function clearAll() {
  PK = PKW = null;
  S.cf = {};
  S.kinds = new Set(A.kinds.map((_, i) => i));
  S.dep = S.area = S.q = S.only = "";
  CTX = ctx0();
  carry();
  if (store.flt) delete store.flt[navN()];
  if (A.dept) (store.flt ||= {}).Forvaltningen = { dep: [A.name] };
  navMark();
  S.focus = new Set();
  if (sel?.level) {
    sel = null;
    detail();
  }
  shown = 60;
  bar();
  apply();
  syncMany();
}
/* Services the search fits that stand under Tjenester and not in this table, such as the state's (issue #1302). The button opens Tjenester with the same
   search and no filters, so that the default choice of kommune there does not hide them. */
const elsewhereLine = () =>
  ELSEWHERE
    ? [
        el(
          "span",
          { class: "wleft" },
          nf(ELSEWHERE) +
            (ELSEWHERE === 1 ? " tjeneste passer også med søket." : " tjenester passer også med søket.") +
            " Se under Tjenester. ",
          el("button", { type: "button", class: "lnk2", onclick: () => toServices(S.q) }, ELSEWHERE === 1 ? "Vis den" : "Vis dem"),
        ),
      ]
    : [];
/* The table is searched by name. The words may stand in the text of a law with another name, and that is searched when the reader asks (issue #1614) */
const textLine = () => {
  if (!hasLaws() || S.q.length < 2) return [];
  const t = sokText?.q === S.q ? sokText : null,
    ask = (w) => el("button", { type: "button", class: "lnk2", onclick: () => sokDeep(S.q, true) }, w);
  return [
    el(
      "span",
      { class: "wleft s", role: "status" },
      !t
        ? ask("Søk i teksten til lovene")
        : t.wait
          ? "Søker i teksten …"
          : t.lost
            ? ["Vi fikk ikke søkt i teksten. ", ask("Prøv igjen")]
            : byText.size
              ? nf(byText.size) + (byText.size === 1 ? " regel funnet i teksten" : " regler funnet i teksten")
              : "Ingen flere regler i teksten",
    ),
  ];
};
/* The kommune or fylke the search names, with a button that opens it: the rows here are laws, demands or services, not kommuner */
const placeLine = () => {
  const P2 = S.q && !A.sim ? placesIn(S.q).filter((x) => A.id !== "kommune" || (x.code && !vis.some((r) => r.code === x.code))) : [],
    L = P2.slice(0, 3);
  return L.length
    ? [
        el(
          "span",
          { class: "wleft" },
          P2.length > 3 ? nf(P2.length) + " kommuner passer med søket. De største: " : L.length > 1 ? "Steder som passer med søket: " : L[0].fylke ? "Leter du etter fylket? " : "Leter du etter kommunen? ",
          L.flatMap((x, i) => [
            i ? ", " : "",
            el(
              "button",
              { type: "button", class: "lnk2", onclick: () => (x.fylke ? toFylke(x.fylke) : lockTo(x.code)) },
              x.fylke ? "Kommunene i " + x.fylke : "Åpne " + x.name,
            ),
          ]),
        ),
      ]
    : [];
};
async function toFylke(f) {
  setPick(["f:" + f]);
  await pickQ;
  if (A.id !== "kommune") location.hash = "kommune";
}
async function toServices(q) {
  await new Promise((r) => {
    addEventListener("hashchange", () => setTimeout(r, 0), { once: true });
    location.hash = "tjenester";
  });
  clearAll();
  S.q = q;
  bar();
  narrow();
}
/* ---- above the table: search, what is filtered, columns and the file ---- */
function bar() {
  roles();
  $("bar").replaceChildren(
    ...[
      A.sim
        ? null
        : el(
            "div",
            { class: "srch" },
            ico("find"),
            el("input", {
              id: "q",
              type: "search",
              "aria-label": "Søk i alt. Tabellen og bildet følger søket",
              placeholder: "Søk i alt",
              value: S.q,
              onfocus: () => setTimeout(searchUp, 0),
              oninput: (e) => {
                playOut();
                S.q = e.target.value.trim();
                shown = 60;
                clearTimeout(bar.t);
                bar.t = setTimeout(narrow, 150);
              },
            }),
          ),
      Object.values(can()).some(Boolean)
        ? el(
            "button",
            {
              type: "button",
              class: "btn tog",
              title: "Hvem og hvor: velg kommune, organ eller gruppe",
              id: "whob",
              "aria-haspopup": "dialog",
              popovertarget: "whop",
            },
            ico("aud", 16),
            el("span", { id: "whol" }, "Hvem og hvor"),
          )
        : null,
      A.sim || A.only || A.notime || !A.rows.some((r) => r.hits.length)
        ? null
        : el(
            "button",
            {
              type: "button",
              class: "btn tog",
              id: "lit",
              title: "Vis bare det som er endret i perioden",
              "aria-label": "Endret i perioden",
              onclick: () => {
                playOut();
                S.only = S.only === "lit" ? "" : "lit";
                narrow();
              },
            },
            ico("clock", 16),
            el("span", {}, "Endret i perioden"),
          ),
      el("div", { id: "aspb", role: "group", "aria-label": "Vis i tabellen" }),
      el("span", { class: "sp" }),
      el("span", { id: "cnt", role: "status" }),
      el(
        "button",
        {
          type: "button",
          class: "btn tog",
          id: "mine",
          hidden: "",
          onclick: () => {
            S.only = S.only === "checked" ? "" : "checked";
            narrow();
          },
        },
        ico("eye", 16),
        "Bare de valgte",
      ),
      el(
        "button",
        { type: "button", class: "btn ib", title: "Lagrede visninger", id: "vwb", popovertarget: "vwp" },
        ico("mark", 16),
        "Visninger",
      ),
      el("button", { type: "button", class: "btn ib", title: "Del det du ser", id: "shb", popovertarget: "shp" }, ico("link", 16), "Del"),
      el(
        "button",
        { type: "button", class: "btn ib", title: "Velg kolonner", id: "colb", popovertarget: "colp" },
        ico("plus", 16),
        "Kolonner",
      ),
      el(
        "button",
        { type: "button", class: "btn ib", id: "get", "aria-describedby": "gett", onclick: () => pack() },
        ico("load", 16),
        el("span", { id: "getw" }),
        el("span", { id: "getf" }),
      ),
      el("div", { id: "fl", role: "group", "aria-label": "Filtre som er på" }),
    ].filter(Boolean),
  );
  if ($("q")) sokOn($("q"));
  $("colb").onclick = () => (colAt = $("colb"));
  fitTip($("get"));
  aspBar();
}
function pills() {
  solLine();
  const P2 = [];
  for (const c of A.cols) {
    const f = fOf(c);
    if (f && !(c.role === "kind" && (A.id === "min" || A.alt || A.dept || A.id === "tvillingen" || A.id === "borgerreisen" || isImp(A.id))))
      if (c.h !== SOLH) P2.push([c.h, fWords(c, f), () => setF(c, null), c]);
  }
  if ($("whol")) {
    $("whol").textContent = whoLab();
    $("whob").setAttribute("aria-pressed", whoN() > 0);
  }
  $("fl").replaceChildren(
    ...fltPills(),
    ...whoPills(),
    ...whoLeftLine(),
    ...placeLine(),
    ...textLine(),
    ...elsewhereLine(),
    ...(pkNow()?.ids
      ? [
          el(
            "span",
            { class: "fp pk" },
            el("span", {}, el("b", {}, "Fra bildet: "), PK.w),
            el("button", { type: "button", "aria-label": "Vis alle radene igjen", onclick: pkOff }, ico("x", 14)),
          ),
        ]
      : []),
    ...P2.map(([h, w, f, c]) =>
      el(
        "span",
        { class: "fp" },
        el("button", { type: "button", onclick: (e) => menu(c, e.currentTarget) }, el("b", {}, h + ": "), w),
        el(
          "button",
          {
            type: "button",
            "aria-label": "Fjern filteret på " + asShown(h),
            onclick: () => (f(), document.activeElement === document.body && $("rows").focus({ preventScroll: true })),
          },
          ico("x", 14),
        ),
      ),
    ),
    ...(P2.length ||
    S.cf?.[SOLH] ||
    pkNow()?.ids ||
    ((A.id === "min" || A.alt || A.id === "borgerreisen" || isImp(A.id)) && S.kinds.size < A.kinds.length) ||
    S.only === "lit" ||
    whoN() ||
    fltOn().length ||
    S.q
      ? [el("button", { type: "button", class: "lnk2", onclick: clearAll }, "Nullstill")]
      : []),
  );
  $("lit")?.setAttribute("aria-pressed", S.only === "lit");
  $("mine").setAttribute("aria-pressed", S.only === "checked");
}
function count() {
  pills();
  $("mine").hidden = !checked.size && S.only !== "checked";
  const all = A.rows.reduce((n, r) => n + (!A.ok || A.ok(r) ? 1 : 0), 0);
  $("cnt").replaceChildren(
    ...(checked.size
      ? [
          el("b", {}, nf(checked.size) + " valgt"),
          el(
            "button",
            {
              type: "button",
              class: "lnk2",
              onclick: () => {
                checked.clear();
                if (S.only === "checked") S.only = "";
                narrow();
              },
            },
            "Fjern valg",
          ),
        ]
      : [
          el("b", {}, nf(tabRows().length)),
          A.alt
            ? tabRows().length === 1
              ? " rad"
              : " rader"
            : tabRows().length < all
              ? " av " + nf(all) + " rader"
              : tabRows().length === 1
                ? " rad"
                : " rader",
        ]),
  );
  $("getw").textContent = checked.size ? "Last ned " + nf(checked.size) : "Last ned";
  fitSoon();
}
/* ---- the table itself ---- */
const WD0 = { num: 128, day: 138, cat: 176, text: 270 },
  wOf = (c) =>
    S.w?.[c.h] ||
    (c.wd && c.wd + (c.ki ? 30 : 0)) ||
    Math.max(c.role === "dep" ? 236 : WD0[c.t] || 170, Math.min(236, c.h.length * 7.9 + 78));
function sortBy(i, d) {
  const held = document.activeElement?.matches("#rows .hs");
  S.sort = i;
  S.desc = d;
  shown = 60;
  $("rows").scrollTop = 0;
  narrow();
  if (held) $("rows").querySelector("th.on .hs")?.focus({ preventScroll: true }); // the button that was pressed is drawn anew
}
function headCell(c, i) {
  const on = S.sort === i,
    n = c && (c.t === "num" || c.t === "day"),
    f = c && fOf(c),
    name = c ? c.h : "Navn",
    th = el(
      "th",
      {
        scope: "col",
        class: (n ? "num" : "") + (c ? "" : " nm") + (on ? " on" : "") + (f ? " fd" : ""),
        "aria-sort": on ? (S.desc ? "descending" : "ascending") : null,
        "data-h": c?.h,
      },
      el(
        "div",
        { class: "hd" },
        el(
          "button",
          {
            type: "button",
            class: "hs",
            title: (c?.tip ? c.tip + " " : "") + "Trykk for å sortere.",
            onclick: () => sortBy(i, on ? !S.desc : !!n),
          },
          c?.ki ? kim() : null,
          el("span", {}, c?.hw ? c.hw() : unbroken(name)),
          on ? ico(S.desc ? "down" : "up", 15) : el("i", {}, ico("sort", 15)),
        ),
        c
          ? el(
              "button",
              {
                type: "button",
                class: "hm",
                "aria-label": "Filter og valg for " + asShown(name),
                "aria-haspopup": "dialog",
                onclick: (e) => menu(c, e.currentTarget),
              },
              ico("filter", 16),
            )
          : null,
      ),
      el("span", { class: "rz", "aria-hidden": "true", title: "Dra for å endre bredden. Dobbelttrykk for å stille tilbake." }),
    );
  {
    const z = th.querySelector(".rz");
    z.addEventListener("pointerdown", (e) => {
      e.preventDefault();
      e.stopPropagation();
      z.setPointerCapture(e.pointerId);
      const x = e.clientX,
        w = th.offsetWidth,
        key = c ? c.h : "Navn",
        m = (v) => {
          (S.w ||= {})[key] = clamp(w + v.clientX - x, c ? 72 : 130, 900);
          cols2();
        };
      $("rows").classList.add("rsz");
      z.addEventListener("pointermove", m);
      z.addEventListener(
        "pointerup",
        () => {
          z.removeEventListener("pointermove", m);
          $("rows").classList.remove("rsz");
          cols2();
          keep();
        },
        { once: true },
      );
    });
    z.addEventListener("dblclick", () => {
      delete S.w?.[c ? c.h : "Navn"];
      cols2();
      keep();
    });
    z.addEventListener("click", (e) => e.stopPropagation());
  }
  if (c) {
    const h = th.querySelector(".hd");
    h.draggable = true;
    h.addEventListener("dragstart", (e) => {
      e.dataTransfer.setData("text/plain", c.h);
      e.dataTransfer.effectAllowed = "move";
      th.classList.add("drg");
    });
    h.addEventListener("dragend", () => document.querySelectorAll("#rows th").forEach((t) => t.classList.remove("drg", "ovr")));
    th.addEventListener("dragover", (e) => {
      e.preventDefault();
      th.classList.add("ovr");
    });
    th.addEventListener("dragleave", () => th.classList.remove("ovr"));
    th.addEventListener("drop", (e) => {
      e.preventDefault();
      const from = A.cols.findIndex((x) => x.h === e.dataTransfer.getData("text/plain"));
      if (from >= 0 && from !== i) place2(from, shownCols().indexOf(i));
    });
  }
  return th;
}
function place2(i, to) {
  const L = shownCols().filter((x) => x !== i);
  L.splice(clamp(to, 0, L.length), 0, i);
  S.ord = L;
  table();
  keep();
}
/* A figure that is cut by the last column looks like another figure: "70 av 357" was read as "7". So the names take what is left beside the columns there is
   room for, and the next one begins behind the last. While a column is dragged, the names keep their width, or the edge would not follow the pointer. */
let nameNow = 0;
const nameFit = (C3) => {
  const w = nameW(),
    R = $("rows");
  if (S.w?.Navn || innerWidth < 761) return w;
  if (nameNow && R.matches(".rsz")) return nameNow;
  let left = R.clientWidth - 46 - 92 - w,
    k = 0;
  while (k < C3.length && C3[k] <= left) left -= C3[k++];
  return k && k < C3.length ? w + left : w;
};
function cols2() {
  const t = $("rows").querySelector("table");
  if (!t) return;
  const C3 = shownCols().map((i) => wOf(A.cols[i])),
    nw = (nameNow = nameFit(C3));
  t.querySelectorAll("col").forEach((e, k) => {
    if (k === 1) e.style.width = nw + "px";
    else if (k > 1 && k < C3.length + 2) e.style.width = C3[k - 2] + "px";
  });
  t.style.minWidth = C3.reduce((a, b) => a + b, 0) + 46 + nw + 92 + "px";
  half();
}
/* The last column stands still at the right, over the others. A number that is partly under it would read as another number, 25 for 25,9, so it is not shown before the whole of it is seen */
function half() {
  const R = $("rows"),
    more = innerWidth > 760 && R.scrollLeft + R.clientWidth < R.scrollWidth - 2,
    H = [...R.querySelectorAll("thead tr > *")],
    end = H.at(-1)?.getBoundingClientRect().left,
    at = more
      ? H.findIndex((h) => h.classList.contains("num") && h.getBoundingClientRect().left < end && h.getBoundingClientRect().right > end)
      : -1;
  R.classList.toggle("sx", R.scrollLeft > 4);
  R.classList.toggle("more", more);
  R.querySelectorAll(".cut").forEach((c) => c.classList.remove("cut"));
  if (at >= 0) R.querySelectorAll("tr").forEach((t) => t.children[at]?.classList.add("cut"));
}
new ResizeObserver(cols2).observe($("rows"));
function cell(c, r, top) {
  const v = c.f ? c.f(r) : c.v(r),
    u = c.l && c.l(r);
  if (c.role === "kind") {
    const k = A.kinds[r.kind];
    return el(
      "td",
      {},
      el(
        "span",
        { class: "kd" + ["", "pg2", " coin"][signOf(r)].replace("pg2", " pg2"), style: "--c:var(--" + k[1] + ")" },
        c.v(r) ?? k[0],
      ),
    );
  }
  if (c.multi && v === "Vet ikke") return el("td", { class: "none" }, v);
  if (v == null || v === "–" || v === "") return el("td", { class: c.t === "num" || c.t === "day" ? "num none" : "none" }, "–");
  if (u) return el("td", {}, out(u, v));
  if (c.go) return el("td", {}, el("button", { type: "button", class: "lnk", onclick: () => c.go(r) }, v));
  if (c.t === "day") {
    const w = c.nextWhat?.(r);
    return el(
      "td",
      { class: "num" },
      DATEW.test(v) ? v.replace(/^(\d+\. \S{3})\S*/, "$1") : v,
      w
        ? el(
            "a",
            { class: "why", href: w.url, target: "_blank", rel: "noopener", title: (w.name ? w.name + ": " : "") + w.what + ". " + (w.from ? "Vedtatt ved: " + w.from + ". " : "") + "Kilde: Lovdata" },
            w.name ? [el("span", {}, w.name), ": "] : null,
            el("span", {}, w.what),
            " ↗",
          )
        : null,
    );
  }
  if (c.t === "num") {
    const n = c.v(r);
    return el(
      "td",
      { class: "num" },
      typeof v === "number" ? nf(v) : v,
      top > 0 && typeof n === "number" && n > 0
        ? el("i", { class: "br", style: "--p:" + Math.max(1.5, (n / top) * 100).toFixed(1) + "%" })
        : null,
    );
  }
  return el("td", {}, el("span", { class: "cl", title: String(v).length > 46 ? v : null }, typeof v === "number" ? nf(v) : v));
}
/* The reader has begun to ask, so the play is over: the day goes to its end, else the answer would count changes up to a day picked by chance */
function playOut() {
  if (!playing) return;
  playing = false;
  held = true;
  S.tf = null;
  if (!A.clk) S.t = S.to;
  mark();
}
function table() {
  if (playing && busy() && $("rows").querySelector("tbody tr") && table.id === A.id) {
    table.due = 1;
    return;
  }
  table.id = A.id;
  roles();
  // A choice in the picture that came with a shared or saved view is made when its table is there (issue #1323)
  if (PKW) {
    if (PKW.a !== A.id) PKW = null;
    else if (pkPut(PKW.p)) return;
  }
  if (PK && !pkNow()) {
    PK = null;
    pills();
  }
  const R = $("rows"),
    T = tabRows(),
    y = R.scrollTop,
    x = R.scrollLeft,
    I = shownCols(),
    sc = A.cols[S.sort],
    top = sc?.t === "num" ? Math.max(0, ...T.slice(0, 4000).map((r) => sc.v(r) || 0)) : 0,
    all = T.length && T.every((r) => checked.has(r.id)),
    some = !all && T.some((r) => checked.has(r.id)),
    kc = !I.some((i) => A.cols[i].role === "kind") && A.kinds.length > 1 && !A.measures;
  const tr = (r) => {
      const s2 = r.links?.[1] || r.links?.[0];
      return el(
        "tr",
        {
          class: (rowOn(r) ? "on" : "") + (checked.has(r.id) ? " ck" : ""),
          "data-id": r.id,
          onclick: (e) => {
            if (!e.target.closest("button,a,input,label")) choose(r);
          },
          ondblclick: (e) => {
            if (!e.target.closest("a,input")) bigWin(r);
          },
        },
        el(
          "td",
          { class: "cb" },
          el(
            "label",
            {},
            el("input", {
              type: "checkbox",
              "aria-label": "Velg " + r.name,
              onchange: (e) => {
                e.target.checked ? checked.add(r.id) : checked.delete(r.id);
                e.target.closest("tr").classList.toggle("ck", e.target.checked);
                head2();
                count();
                keep();
                wake();
              },
            }),
          ),
        ),
        el(
          "td",
          { class: "nm" },
          el(
            "div",
            {},
            kc ? el("i", { class: "dt", style: "--c:var(--" + (A.kinds[r.kind]?.[1] || "mute") + ")" }) : null,
            el(
              "button",
              { type: "button", class: "lnk", onclick: (e) => (choose(r), !e.detail && sel === r && $("dx").focus()) },
              r.ai && !A.mark ? kim() : "",
              r.name,
            ),
            byText.has(r) ? el("small", { class: "intext" }, nf(textHits(r)) + " treff i teksten") : null,
          ),
          r.nb && !EN ? el("small", { class: "nbt" }, kim(), r.nb, el("span", {}, r.nbm)) : null,
        ),
        I.map((i) => cell(A.cols[i], r, i === S.sort ? top : 0)),
        el("td", { class: "fil" }),
        el(
          "td",
          { class: "ac" },
          el(
            "div",
            {},
            el(
              "button",
              { type: "button", "aria-label": "Åpne " + r.name, title: "Se alt om denne", onclick: () => bigWin(r) },
              ico("open", 17),
            ),
            s2
              ? el(
                  "a",
                  {
                    href: s2,
                    target: "_blank",
                    rel: "noopener",
                    "aria-label": "Kilden til " + r.name,
                    title: srcName(s2) === "Kilden" ? "Åpne kilden" : "Åpne hos " + srcName(s2),
                  },
                  ico("out", 17),
                )
              : null,
          ),
        ),
      );
    },
    body3 = el("tbody", {}, T.slice(0, shown).map(tr));
  R.replaceChildren(
    el(
      "table",
      {},
      el(
        "colgroup",
        {},
        el("col", { style: "width:46px" }),
        el("col"),
        I.map(() => el("col")),
        el("col"),
        el("col", { style: "width:92px" }),
      ),
      el(
        "thead",
        {},
        el(
          "tr",
          {},
          el(
            "th",
            { class: "cb" },
            el(
              "label",
              {},
              el("input", {
                type: "checkbox",
                id: "call",
                "aria-label": "Velg alle " + nf(T.length) + " i utvalget",
                onchange: (e) => {
                  T.forEach((r) => (e.target.checked ? checked.add(r.id) : checked.delete(r.id)));
                  table();
                  keep();
                  wake();
                },
              }),
            ),
          ),
          headCell(null, -1),
          I.map((i) => headCell(A.cols[i], i)),
          el("td", { class: "fil" }),
          el(
            "th",
            { class: "ac" },
            el(
              "button",
              {
                type: "button",
                id: "addc",
                "aria-label": "Legg til eller fjern kolonner",
                title: "Legg til eller fjern kolonner",
                popovertarget: "colp",
                onclick: () => (colAt = $("addc")),
              },
              ico("plus", 18),
            ),
          ),
        ),
      ),
      body3,
    ),
    ...(T.length
      ? []
      : [
          el(
            "div",
            { class: "empty" },
            helpFor(S.q),
            el("b", {}, "Ingen rader passer med filtrene"),
            ...(S.q
              ? [A.rows.filter(meets()).length].filter(Boolean).map((n) =>
                  el(
                    "button",
                    {
                      type: "button",
                      class: "btn",
                      onclick: () => {
                        const q = S.q;
                        clearAll();
                        S.q = q;
                        bar();
                        narrow();
                      },
                    },
                    nf(n) + " treff uten filtrene. " + (n === 1 ? "Vis det" : "Vis dem"),
                  ),
                )
              : []),
            S.q.length > 1 ? el("button", { type: "button", class: "btn", onclick: () => ($("q").focus({ preventScroll: true }), sokLook(S.q)) }, "Se treff i alt") : null,
            el("button", { type: "button", class: "btn", onclick: clearAll }, "Nullstill"),
            // The portal's own search reads the words of every section, which this table does not (issue #1302)
            S.q && !EN
              ? el(
                  "p",
                  {},
                  out(P + "search/alt/" + encodeURIComponent(S.q), "Søk etter «" + S.q + "» i hele portalen"),
                  " – i teksten til lovene og forskriftene, i tjenestene og i kommunene.",
                )
              : null,
          ),
        ]),
  );
  body3.querySelectorAll("tr").forEach((t) => (t.querySelector("input").checked = checked.has(t.dataset.id)));
  // The sign in a heading or a row has no room for words, so the words stand under the table, with the names of the columns.
  // ki: 1 is AI's, ki: 2 AI's own words on a surface that is AI's. A column with words of its own (kw) says itself who found it and when:
  // the count of duties, where a program and AI both found rows (issue #1264).
  const kis = I.map((i) => A.cols[i]).filter((c) => c.ki === 1 && !c.kw),
    own = I.map((i) => A.cols[i]).filter((c) => c.ki === 2), // AI's own words on a surface that is AI's: with the model and the day of the surface
    kws = I.map((i) => A.cols[i]).filter((c) => c.ki === 1 && c.kw),
    prs = I.map((i) => A.cols[i]).filter((c) => prOn(c, T) && !(c.ki && c.kw)),
    air = !A.mark && T.some((r) => r.ai);
  $("nodep").textContent = noDepBills();
  $("nodep").hidden = !$("nodep").textContent;
  const said = S.q ? [...viaList] : []; // words the list of everyday words linked to a row (issue #1302)
  $("kin").hidden = !(kis.length || prs.length || air || own.length || kws.length || said.length);
  $("kin").replaceChildren(
    ...(kis.length || air
      ? [
          "Merket ",
          kim(),
          ": " +
            [...kis.map((c) => asShown(c.h)), ...(air ? ["rader"] : [])].join(", ") +
            ". Laget eller koblet av KI (" +
            MIXED +
            ", " +
            WHEN +
            "). Ikke validert. ",
        ]
      : []),
    ...(own.length ? [kim(), " " + own.map((c) => asShown(c.h)).join(", ") + ": " + kiWords(A.mark[2], A.mark[3]) + ". "] : []),
    ...kws.flatMap((c) => ["Merket ", kim(), ": " + c.h + ", " + c.kw() + " "]),
    prs.length ? prs.map((c) => c.h).join(", ") + ": funnet av et program. Ikke validert." : "",
    prs
      .filter((c) => c.prIf)
      .map((c) => " " + c.tip)
      .join(""),
    ...(said.length
      ? [
          " ",
          kim(),
          " Søket koblet " +
            said.map((w) => "«" + w + "»").join(" og ") +
            " til rader som heter noe annet, med en liste over hverdagsord laget av KI i " +
            new Date(WORD_LISTS.written_on).toLocaleDateString("nb-NO", { month: "long", year: "numeric" }) +
            ". Ikke validert.",
        ]
      : []),
  );
  head2(all, some);
  cols2();
  R.scrollTop = y;
  R.scrollLeft = x;
  R.onscroll = () => {
    if (shown < T.length && R.scrollTop + R.clientHeight > R.scrollHeight - 500) {
      const L = T.slice(shown, shown + 80);
      shown += 80;
      const N = L.map(tr);
      N.forEach((t, k) => (t.querySelector("input").checked = checked.has(L[k].id)));
      body3.append(...N);
    }
    half();
  };
  half();
  count();
}
function head2() {
  const T = tabRows();
  const all = T.length > 0 && T.every((r) => checked.has(r.id));
  $("call").checked = all;
  $("call").indeterminate = !all && T.some((r) => checked.has(r.id));
}
/* ---- one column's menu: sort, filter, move, hide ---- */
let colAt = null;
const near2 = (p, b) => {
  const q = b.getBoundingClientRect(),
    h = p.offsetHeight,
    w = p.offsetWidth;
  p.style.left = clamp(q.right - w + 20, 8, Math.max(8, innerWidth - w - 8)) + "px";
  p.style.top =
    (innerHeight - q.bottom - 14 > h ? q.bottom + 6 : q.top - h - 6 > 8 ? q.top - h - 6 : Math.max(8, innerHeight - h - 8)) + "px";
};
function menu(c, at) {
  const p = $("cmenu"),
    i = A.cols.indexOf(c),
    n = c.t === "num" || c.t === "day",
    f = fOf(c),
    pool = A.rows.filter((r) => through(r, c)),
    L = shownCols(),
    k = L.indexOf(i),
    act3 = (w, ic, fn, off) =>
      el(
        "button",
        {
          type: "button",
          class: "mi",
          disabled: off ? "" : null,
          onclick: () => {
            p.hidePopover();
            fn();
          },
        },
        ico(ic, 17),
        w,
      );
  let F;
  if (c.t === "cat") {
    const m = new Map(c.role === "kind" ? A.kinds.map((x) => [x[0], 0]) : []);
    pool.forEach((r) => wordsOf(c, r).forEach((w) => m.set(w, (m.get(w) || 0) + 1)));
    let O = [...m].filter((o) => o[1]);
    if (c.role !== "kind")
      O.sort(
        (a, b) =>
          (a[0] === "–" || a[0] === "Vet ikke") - (b[0] === "–" || b[0] === "Vet ikke") || b[1] - a[1] || a[0].localeCompare(b[0], "nb"),
      );
    const on = new Set(f?.in || []),
      mx = Math.max(...O.map((o) => o[1]), 1),
      list = el("div", { class: "opts" }),
      draw3 = (q) => {
        const V = O.filter((o) => o[0].toLowerCase().includes(q));
        list.replaceChildren(
          ...V.map(([w, z]) =>
            el(
              "label",
              {},
              el("input", {
                type: "checkbox",
                checked: on.has(w) ? "" : null,
                onchange: (e) => {
                  e.target.checked ? on.add(w) : on.delete(w);
                  setF(c, on.size === O.length || !on.size ? null : { in: [...on] });
                  all3.hidden = !on.size;
                },
              }),
              c.role === "kind" ? el("i", { class: "dt", style: "--c:var(--" + A.kinds.find((x) => x[0] === w)[1] + ")" }) : null,
              el("span", {}, w === "–" ? "Ikke oppgitt" : w),
              el("small", {}, nf(z)),
              el("u", { style: "--p:" + (z / mx) * 100 + "%" }),
            ),
          ),
          ...(V.length ? [] : [el("p", { class: "soft" }, "Ingen treff.")]),
        );
      },
      all3 = el(
        "button",
        {
          type: "button",
          class: "lnk2",
          hidden: on.size ? null : "",
          onclick: () => {
            on.clear();
            setF(c, null);
            draw3("");
            all3.hidden = true;
          },
        },
        "Vis alle",
      );
    F = [
      el("div", { class: "mh" }, el("b", {}, "Vis bare"), all3),
      O.length > 8
        ? el("input", {
            type: "search",
            class: "f",
            "aria-label": "Finn i listen",
            placeholder: "Finn i listen",
            oninput: (e) => draw3(e.target.value.trim().toLowerCase()),
          })
        : null,
      list,
    ];
    draw3("");
  } else if (n) {
    const V = pool
        .map((r) => c.v(r))
        .filter((v) => typeof v === "number" && isFinite(v))
        .sort((a, b) => a - b),
      lo = V[0] ?? 0,
      hi = V.at(-1) ?? 1,
      day = c.t === "day",
      lg = !day && lo >= 0 && hi > 50 * (V[V.length >> 1] || 1),
      sc = (v) => (lg ? Math.log1p(v) : v),
      bins = Array(28).fill(0),
      at3 = (v) => clamp(Math.floor(((sc(v) - sc(lo)) / (sc(hi) - sc(lo) || 1)) * 28), 0, 27);
    V.forEach((v) => bins[at3(v)]++);
    const mx = Math.max(...bins, 1),
      svg = document.createElement("div");
    svg.className = "hg";
    const cur = { min: f?.min ?? null, max: f?.max ?? null },
      paint = () => {
        svg.replaceChildren(
          ...bins.map((b, j) =>
            el("i", {
              class: (cur.min == null || j >= at3(cur.min)) && (cur.max == null || j <= at3(cur.max)) ? "" : "off",
              style: "height:" + (b ? Math.max(4, Math.sqrt(b / mx) * 100) : 1) + "%",
            }),
          ),
        );
      };
    let to;
    const inp = (w, key) =>
      el(
        "label",
        {},
        w,
        el("input", {
          class: "f",
          type: day ? "date" : "number",
          step: day ? null : "any",
          value: cur[key] == null ? "" : day ? iso(cur[key]) : +cur[key].toFixed(3),
          placeholder: day ? null : String(+(key === "min" ? lo : hi).toFixed(1)),
          oninput: (e) => {
            const v = e.target.value;
            cur[key] = v === "" ? null : day ? num(v) : +v;
            paint();
            clearTimeout(to);
            to = setTimeout(() => setF(c, { ...cur }), 250);
          },
        }),
      );
    paint();
    const quick = day
      ? [
          ["Siste år", YA, TODAY],
          ["Siste 5 år", Y5, TODAY],
          ["Før 2000", null, num("1999-12-31")],
          ["Kommer", TODAY + 1, null],
        ]
      : V.length > 20
        ? [
            ["Øverste 10 %", V[Math.floor(V.length * 0.9)], null],
            ["Over midten", V[V.length >> 1], null],
            ["Under midten", null, V[V.length >> 1]],
          ]
        : [];
    F = [
      el(
        "div",
        { class: "mh" },
        el("b", {}, day ? "Fra og til" : "Mellom"),
        el(
          "button",
          {
            type: "button",
            class: "lnk2",
            onclick: () => {
              setF(c, null);
              menu(c, at);
            },
          },
          "Vis alle",
        ),
      ),
      svg,
      el("div", { class: "two" }, inp("Fra", "min"), inp("Til", "max")),
      quick.length
        ? el(
            "div",
            { class: "chips" },
            quick.map(([w, a, b]) =>
              el(
                "button",
                {
                  type: "button",
                  class: "chip",
                  onclick: () => {
                    setF(c, { min: a, max: b });
                    menu(c, at);
                  },
                },
                w,
              ),
            ),
          )
        : null,
    ];
  } else {
    let to;
    F = [
      el("div", { class: "mh" }, el("b", {}, "Inneholder")),
      el("input", {
        type: "search",
        class: "f",
        "aria-label": "Ord i " + c.h,
        placeholder: "Skriv et ord",
        value: f?.has || "",
        oninput: (e) => {
          clearTimeout(to);
          to = setTimeout(() => setF(c, { has: e.target.value.trim() }), 200);
        },
      }),
    ];
  }
  p.replaceChildren(
    ...[
      el("h3", {}, c.h),
      el(
        "div",
        { class: "ms" },
        el(
          "button",
          {
            type: "button",
            class: "mi",
            "aria-pressed": S.sort === i && !S.desc,
            onclick: () => {
              p.hidePopover();
              sortBy(i, false);
            },
          },
          ico("up", 17),
          n ? (c.t === "day" ? "Eldste først" : "Minste først") : "A til Å",
        ),
        el(
          "button",
          {
            type: "button",
            class: "mi",
            "aria-pressed": S.sort === i && S.desc,
            onclick: () => {
              p.hidePopover();
              sortBy(i, true);
            },
          },
          ico("down", 17),
          n ? (c.t === "day" ? "Nyeste først" : "Største først") : "Å til A",
        ),
      ),
      ...F,
      el(
        "div",
        { class: "ms ft" },
        act3("Flytt", "left", () => place2(i, k - 1), k <= 0),
        act3("Flytt", "right", () => place2(i, k + 1), k < 0 || k === L.length - 1),
        act3("Skjul", "x", () => {
          S.cols.delete(i);
          if (S.sort === i) S.sort = -1;
          narrow();
        }),
      ),
    ].filter(Boolean),
  );
  p.querySelectorAll(".ft .mi")[0].setAttribute("aria-label", "Flytt til venstre");
  p.querySelectorAll(".ft .mi")[1].setAttribute("aria-label", "Flytt til høyre");
  const again = $("rows").querySelector('th[data-h="' + CSS.escape(c.h) + '"] .hm');
  if (!at.isConnected) at = again || $("bar");
  if (!p.matches(":popover-open")) {
    p.showPopover();
    p.querySelector("button")?.focus();
  }
  near2(p, at);
}
/* ---- which columns to show, and in what order ---- */
