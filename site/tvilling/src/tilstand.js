/* ---- The state of the frame. The choices at left hold for everything: figures, picture and table. ---- */
let U,
  A,
  S = { cols: new Set(), focus: new Set() },
  base = [],
  vis = [],
  pos = new Map(),
  sel = null,
  checked = new Set(),
  W = 0,
  H = 0,
  LW = 0,
  LH = 0,
  DPR = 1,
  C = {},
  labels = [],
  ribs = [],
  raf = 0,
  last = 0,
  playing = false,
  shown = 60,
  hot = null,
  anim = 1,
  timed = 0;
const pic = $("pic"),
  g = pic.getContext("2d"),
  ln = $("line"),
  lg = ln.getContext("2d");
const lit = (r) =>
    ahead()
      ? r.wait || r.hits.some((h) => h >= S.from && h <= S.to)
      : A.notime || r.still || A.yearly || r.wait || r.hits.some((h) => h >= S.from && h <= S.t),
  changedIn = (r) => lit(r) && !r.still, // a row without a date is drawn bright, but nothing says it has changed
  weight = (r) => (A.weight ? A.weight(r, S.t) : 1);
/* What the reader has set is kept in this browser: for each surface its choices, picture, columns and ticked rows, and which surface was open. A period with a name is kept by its name, so "the last 12 months" stays the last 12. */
const STORE = "lovgraf.tvilling-valg",
  STOREEN = "lovgraf.tvilling-valg-en", // the names of columns and pictures are in there, so each language has its own
  periods = () =>
    A.clk === "life"
      ? [
          ["30 år", A.min, num(+A.yearly[0] + 30 + "-12-31")],
          [A.yearly[0] + "–" + A.yearly.at(-1), A.min, A.max],
        ]
      : A.clk
        ? [
            ...(A.clk === "folk"
              ? [["20 år", num("2026-12-31"), num("2046-12-31")]]
              : A.clk
                ? [["2016–2026", num("2016-12-31"), num("2026-12-31")]]
                : []),
            [A.yearly[0] + "–" + A.yearly.at(-1), A.min, A.max],
            ...(A.clk === "folk"
              ? [["Fram til 2040", A.min, num("2040-12-31")]]
              : A.clk === "work"
                ? [
                    ["Målt, til 2025", A.min, num("2025-12-31")],
                    ["Fra 2026", num("2026-12-31"), A.max],
                  ]
                : []),
          ]
        : A.sim
          ? [
              ["20 år", A.min, num("2046-12-31")],
              ["2026–2060", A.min, A.max],
              ["Fram til 2040", A.min, num("2040-12-31")],
            ]
          : A.id === "stortinget"
            ? [
                ["Hele sesjonen", A.from, A.to],
                ["Fra i dag", TODAY, A.max],
              ]
            : A.measures
              ? A.yearly.length > 1
                ? [
                    [A.yearly[0] + "–" + A.yearly.at(-1), A.min, A.max],
                    ...(A.id === "olje" && A.m === "prod" ? [["Fra 2000", num("2000-12-31"), A.max]] : []),
                    ...(A.yearly.includes("2040") ? [["Fram til 2040", A.min, num("2040-12-31")]] : []),
                  ]
                : []
              : A.yearly
                ? [
                    ["2023–2025", A.min, A.max],
                    ["2024–2025", num("2024-12-31"), A.max],
                  ]
                : [
                    ["Siste 10 år", Y10, TODAY],
                    ["Siste 20 år", Y20, TODAY],
                    ["Siste 12 måneder", YA, TODAY],
                    ["Siste 5 år", Y5, TODAY],
                    ["Det som kommer", TODAY, endOf(1)],
                  ],
  shownCols = () =>
    !moneyOnly() && S.ord
      ? [...S.ord.filter((i) => S.cols.has(i)), ...A.cols.map((c, i) => i).filter((i) => S.cols.has(i) && !S.ord.includes(i))]
      : A.cols
          .map((c, i) => i)
          .filter((i) => (moneyOnly() ? A.cols[i].mo || i === 0 : S.cols.has(i) && !(S.ord && S.ord.includes(i))))
          .concat();
let store = { at: "", norail: false, s: {} };
try {
  const x = JSON.parse(localStorage.getItem(EN ? STOREEN : STORE));
  if (x && x.s) store = x;
} catch {}
if (store.v !== 8) {
  store.s = {};
  store.qs = {};
  store.v = 8;
  delete store.tid;
  delete store.norail;
}
const fresh = () => ({
  from: A.from,
  to: A.to,
  t: A.to,
  kinds: new Set(A.kinds.map((_, i) => i)),
  dep: "",
  area: "",
  q: "",
  sort: A.sort,
  desc: true,
  view: 0,
  only: "",
  money: true,
  loop: false,
  speed: 1,
  gm: "",
  place: "",
  layers: new Set(["flood", "slide", "clay", "surge"]),
  mon: "",
  over: new Set(),
  haz: false,
  oil: false,
  glyph: A.glyph0 || "farge",
  city: "",
  // Analyser: what stands on the horizontal axis, the figure the reader chose (none: the one that suits), its own year, and the kommuner a link marks
  y: "",
  by: "",
  x: "rad",
  fig: "",
  xy: "",
  hl: [],
  focus: new Set(),
  cols: new Set(A.cols.map((c, i) => (c.off ? -1 : i)).filter((i) => i >= 0)),
});
// Where the figures are from and when they were read stands in words under them; the rest of it opens below.
// om.json has the day for each source. A source without one is named as such: the page never guesses a day.
const READ = [
    ["lovdata", "Lovdata", /Lovdata|Lovtidend/, () => ABOUT.law_read_to],
    ["ssb", "SSB", /SSB/],
    ["stortinget", "Stortinget", /Storting/],
    ["dfo", "DFØ", /DFØ/],
    ["regjeringen", "regjeringen.no", /regjeringen\.no/],
    ["skjemaer", "Oppgaveregisteret", /Oppgaveregisteret/],
    ["tjenester", "nettsidene", /nettsider/],
    ["utenfor", "kartene og de andre registrene", /Sokkeldirektoratet|KS Digital|NVE/, () => ABOUT.outside_read_on],
  ],
  readOn = (words) => {
    if (!ABOUT) return "";
    const R = READ.filter((r) => r[2].test(words)).map((r) => [r[1], ABOUT.read_on?.[r[0]] || r[3]?.() || null]),
      on = R.flatMap((r) => r[1] || []).sort(),
      not = R.filter((r) => !r[1]).map((r) => r[0]);
    return [
      on.length ? "Hentet " + (on[0] === on.at(-1) ? "" : say(num(on[0])) + " til ") + say(num(on.at(-1))) + "." : "",
      not.length || !R.length
        ? "Vi mangler dato for når opplysningene " + (not.length ? "fra " + not.join(" og ") + " " : "") + "ble hentet."
        : "",
    ]
      .filter(Boolean)
      .join(" ");
  };
/* Why a part is not there, as the build has it (``why`` in om.json). When it does not say, no cause is given. */
const GONE = {
  not_read: "Vi fikk ikke dette fra kilden da dataene ble hentet.",
  names_somebody: "Vi tok dette ut, fordi det kunne vise navn på privatpersoner.",
  unread: "Vi fikk ikke lest filen som sier det.",
  "": "Dette er ikke med i denne utgaven.",
};
function sources() {
  const first = A.src.match(/^.*?\.(?= |$)/)?.[0] || A.src,
    miss = ABOUT ? ABOUT.missing || [] : [{ what: "Opplysninger om når dataene ble hentet", why: "unread" }],
    layers = miss.every((m) => /lag-(?!ref|folk)|krets-|farekart/.test(m.file || ""));
  $("kfrom").textContent = (/ (er|bygger|har) |:/.test(first) ? "" : "Kilder: ") + first + " " + readOn(A.src);
  $("gone").hidden = !miss.length;
  // One line. What is missing, from whom and why stands under it when it is more than one thing.
  const said = (m) => m.what + (m.source ? " (" + m.source + ")" : ""),
    one = miss.length === 1;
  $("gone").replaceChildren(
    one
      ? "Mangler akkurat nå: " + said(miss[0]) + ". " + (GONE[miss[0].why] ?? GONE[""])
      : el(
          "details",
          { open: $("gone").querySelector("details")?.open ? "" : null },
          el("summary", {}, "Mangler akkurat nå: " + miss.length + (layers ? " kartlag" : " kartlag og tall")),
          Object.keys(GONE)
            .map((why) => [why, miss.filter((m) => (GONE[m.why] != null ? m.why : "") === why)])
            .filter(([, L]) => L.length)
            .map(([why, L]) => [
              el(
                "ul",
                {},
                L.map((m) => el("li", {}, said(m))),
              ),
              el("p", {}, GONE[why]),
            ]),
        ),
  );
  $("src").textContent =
    A.src +
    (A.geo
      ? " Kart: © Kartverket (N1000), forenklet. Nabolandene: Natural Earth. Faresoner: NVE og Kartverket. Tall for kommunene: SSB og kilden som står ved hvert tall. Stedene er funnet av et program i lovtekstene, og noen kan mangle."
      : "");
}
function snapV() {
  const p = periods().find((p) => p[1] === S.from && p[2] === S.to),
    q = (A.clk && S.own) || S;
  return {
    from: q.from,
    to: q.to,
    t: q.t === q.to ? null : q.t,
    per: p ? p[0] : null,
    kinds: [...S.kinds].map((i) => A.kinds[i][0]),
    dep: S.dep === "" ? "" : DEP[S.dep],
    area: S.area,
    q: S.q,
    sort: S.sort === -2 ? "*" : S.sort < 0 ? "" : A.cols[S.sort].h,
    desc: S.desc,
    view: A.views[S.view][0],
    only: S.only,
    money: S.money,
    loop: S.loop,
    speed: S.speed,
    m: A.measures ? A.m : S.gm,
    place: S.place,
    org: S.org,
    aud: S.aud,
    tema: S.tema,
    flt: flt(navN()),
    over: [...S.over],
    mon: S.mon,
    glyph: S.glyph,
    city: S.city,
    ...(A.id === "kommune" ? { x: S.x, by: S.by, fig: S.fig, xy: S.xy, hl: S.hl, ...anaHold() } : fOf2() ? { y: S.y, x: S.x, by: S.by, sz: S.sz, fig: S.fig } : {}),
    focus: [...S.focus],
    cols: (moneyOnly() ? [...S.cols] : shownCols()).map((i) => A.cols[i].h),
    ord: !!S.ord,
    w: S.w,
    cf: S.cf,
    ticked: [...checked].slice(0, 5000),
  };
}
function keep() {
  if (keep.p) return;
  keep.p = 1;
  keep.t = setTimeout(() => {
    keep.p = 0;
    if (!A) return;
    const p = periods().find((p) => p[1] === S.from && p[2] === S.to);
    store.at = A.id;
    store.home = HOME;
    store.norail = $("app").classList.contains("norail");
    store.s[A.id] = snapV();
    try {
      if (EN) localStorage.setItem(STOREEN, JSON.stringify(store));
      else localStorage.setItem(STORE, JSON.stringify(store));
    } catch {}
  }, 250);
}
// Everything is kept by its name and looked up again, so a choice that no longer exists is left out and spoils nothing.
function recall(k) {
  roles0();
  if (A.measures) A.m = k && A.measures.some((x) => x.id === k.m) ? k.m : A.measures[0].id;
  const s = fresh();
  if (A.geo) s.gm = A.geo[0];
  if (A.over && !(k && Array.isArray(k.over))) {
    s.over = new Set(A.over.filter(ov));
    Object.assign(s, sets(s.over));
  }
  if (!k) return s;
  if (fOf2()) fRecall(s, k);
  if (A.geo || A.measures) {
    if (A.geo) s.gm = A.geo.includes(k.m) ? k.m : A.geo[0];
    s.place = A.geo && KS.rows.some((r) => r.code === k.place) ? k.place : "";
    s.over = new Set((Array.isArray(k.over) ? k.over : []).filter((x) => OVER.some((g) => g[1].some((l) => l[0] === x))));
    Object.assign(s, sets(s.over));
    s.mon = /^(\d|1[01])$/.test(k.mon) ? k.mon : "";
    s.glyph = GLYPHS.some((x) => x[0] === k.glyph) ? k.glyph : A.glyph0 || "farge";
    s.city = k.city || "";
    if (A.id === "kommune") anaRecall(s, k);
  }
  const p = k.per && periods().find((p) => p[0] === k.per);
  if (p) {
    s.from = p[1];
    s.to = p[2];
  } else if (k.from < k.to && k.from >= A.min && k.to <= A.max) {
    s.from = k.from;
    s.to = k.to;
  }
  s.t = k.t == null ? s.to : clamp(k.t, s.from, s.to);
  if (Array.isArray(k.kinds)) s.kinds = new Set(k.kinds.map((n) => A.kinds.findIndex((x) => x[0] === n)).filter((i) => i >= 0));
  const d = DEP.indexOf(k.dep);
  s.dep = d >= 0 ? String(d) : "";
  s.area = A.area && A.rows.some((r) => r.area === k.area) ? k.area : "";
  s.q = String(k.q || "");
  const so = k.sort === "" ? -1 : k.sort === "*" ? -2 : A.cols.findIndex((c) => c.h === k.sort);
  s.sort = so !== -1 || k.sort === "" ? so : s.sort;
  s.desc = !!k.desc;
  s.view = Math.max(
    0,
    A.views.findIndex((v) => v[0] === k.view),
  );
  s.only = ["lit", "checked"].includes(k.only) ? k.only : "";
  s.money = k.money !== false;
  s.loop = !!k.loop;
  s.speed = [0.5, 1, 2, 4].includes(k.speed) ? k.speed : 1;
  if (Array.isArray(k.focus)) s.focus = new Set(k.focus.filter((x) => A.actions.some((a) => a.id === x)));
  if (Array.isArray(k.cols)) {
    const c = k.cols.map((h) => A.cols.findIndex((x) => x.h === h)).filter((i) => i >= 0);
    if (c.length || !k.cols.length) {
      s.cols = new Set(c);
      if (k.ord) s.ord = c;
    }
  }
  s.w = k.w && typeof k.w === "object" ? k.w : {};
  s.cf = {};
  for (const [h, f] of Object.entries(k.cf || {})) if (A.cols.some((c) => c.h === h) && f) s.cf[h] = f;
  return s;
}
/* The page was loaded again, or come back to with the browser's own button */
const sameVisit = () => ["reload", "back_forward"].includes(performance.getEntriesByType("navigation")[0]?.type);
function open(id, clean) {
  if (id === "stortinget" && NAV.every((n) => !n[1].includes(id))) {
    (store.qs ||= {}).lovendringer = "forslag";
    delete store.s.lovendringer;
    id = "lovendringer";
    history.replaceState(null, "", "#lovendringer");
  }
  if (A?.clk) setClock(null);
  A = U.find((u) => u.id === id) || U.find((u) => u.id === "tvillingen");
  anaView();
  // One the menu knows but that was never made: it is Tvillingen that is shown, and the reader is told why
  if (sayLost.was && A.id !== id && NAV.some((n) => n[1].includes(id))) sayLost();
  impHome();
  const nav = NAV.find((n) => n[1].includes(partOf(A.id)));
  if (nav && nav[1].length > 1 && !IMPS.includes(partOf(A.id))) (store.last ||= {})[nav[0]] = A.id;
  {
    const o = { ...flt("Forvaltningen") },
      one = (o.dep || []).length === 1;
    if (A.dept && (!one || o.dep[0] !== A.name)) {
      o.dep = [A.name];
      (store.flt ||= {}).Forvaltningen = o;
      fltOk.on = null;
    } else if (A.id === "departement" && one) {
      delete o.dep;
      (store.flt ||= {}).Forvaltningen = o;
      if (!Object.keys(o).length) delete store.flt.Forvaltningen;
      fltOk.on = null;
    }
  }
  /* Each surface answers a question of its own. One who comes from another surface lands on the picture, the rows and the columns that answer it, and not on what was looked
     at last time. A saved or shared view, and one who only reloads the page, get what was there. What is ticked is kept.
     Tvillingen is the front page: a new visit starts there with its own first picture, and keeps only the columns and the pace (issue #1295). */
  const was = store.s[A.id],
    lands = !clean && open.seen && open.at !== A.id && !putView.hold && !open.keep;
  open.at = A.id;
  tellSurface(A.id);
  open.keep = 0;
  let k = clean || lands ? null : was;
  if (lands && A.id === "tvillingen") k = { desc: true, money: true, sort: "*" };
  if (k && A.id === "tvillingen" && !open.seen && !sameVisit())
    k = { desc: true, money: true, sort: "*", cols: k.cols, ord: k.ord, w: k.w, loop: k.loop, speed: k.speed };
  open.seen = 1;
  const q0 = !k && QS[A.id] && !window.__plain ? qOf() : null;
  if (q0?.m) A.m = q0.m;
  S = recall(q0 ? qSnap(q0) : k);
  if (q0) {
    const I = qCols(q0);
    if (I) {
      S.cols = new Set(I);
      S.ord = I;
    }
    if (q0.focus?.length) S.focus = new Set(q0.focus);
  }
  if (anaGo.to) {
    const i = anaGo.to === A.id ? A.views.findIndex((v) => v[1] === "ana") : -1;
    if (i >= 0) S.view = i;
    anaGo.to = "";
    vis = []; // the rows of the surface one came from have none of the columns of this one
  }
  carry();
  if (lands && was) Object.assign(S, { loop: !!was.loop, speed: was.speed || 1 });
  const ids = !clean && was?.ticked ? new Set(A.rows.map((r) => r.id)) : null;
  checked = new Set(ids ? was.ticked.filter((x) => ids.has(x)) : []);
  sel = null;
  playing = false;
  pos = new Map();
  shown = 60;
  coneId = null;
  $("app").classList.add("nodet");
  $("app").classList.remove("det");
  $("ttl").textContent = A.title;
  document.title = titled();
  $("abt").textContent = A.about;
  // ``go``: one link to a page of the portal, in its own line, since the questions of a surface write over the one above (issue #1421)
  $("ago").replaceChildren(...(A.go ? [out(A.go[1], A.go[0])] : []));
  $("ago").hidden = !A.go;
  $("abt").hidden = !A.about;
  $("lead").hidden = !A.lead;
  $("dfa").hidden = !A.dept?.m;
  $("dfa").replaceChildren(...(A.dept?.m ? deptFacts(A.dept.m) : []));
  if (A.lead)
    $("lead").replaceChildren(
      kib("KI har lest budsjettet, tallene og rapportene fra Riksrevisjonen og skrevet dette.", A.when),
      el("span", {}, A.lead),
      restsOn(A.leadOn),
      ...(A.dept?.m
        ? [
            el(
              "button",
              {
                type: "button",
                class: "lnk2",
                onclick: () => {
                  sel = null;
                  $("app").classList.remove("nodet");
                  $("app").classList.add("det");
                  detail();
                  if (innerWidth < 761) $("det").scrollIntoView({ block: "start" });
                },
              },
              "Riksrevisjonen, roller og hva pengene går til",
            ),
          ]
        : []),
    );
  $("app").classList.toggle("notime", !!A.notime);
  $("app").classList.toggle("yr", !!A.yearly);
  sources();
  toolRail();
  [...$("top").querySelectorAll("[data-u]")].forEach((b) =>
    NAV.find((n) => n[0] === b.dataset.u)[1].includes(partOf(A.id))
      ? b.setAttribute("aria-current", "page")
      : b.removeAttribute("aria-current"),
  );
  navMark();
  !navKeep && $("navp").matches(":popover-open") && $("navp").hidePopover();
  qRail();
  rail();
  bar();
  detail();
  apply();
  speed();
  $("loop").setAttribute("aria-pressed", S.loop);
  if (putView.hold) putView.hold = 0;
  else if (A.id !== "tvillingen" || (window.__hold && S.t < S.to)) {
    S.t = nowT();
    S.tf = null;
    ease2.clear();
    narrow();
  }
  if (isAna() && A.id !== "kommune") rail(); // the axes are chosen from the rows, which are first there now
  autoplay.go = 0;
  if (!open.shared) autoplay();
  open.shared = 0;
}
function rail() {
  subRail();
  lagMenu();
  lagLoad();
  act();
  const pick = (lab, id, opts, key) =>
    el(
      "div",
      {},
      el("label", { class: "lab", for: id }, lab),
      el(
        "select",
        {
          class: "f",
          id,
          onchange: (e) => {
            S[key] = e.target.value;
            apply();
          },
        },
        el("option", { value: "" }, "Alle"),
        opts.map(([v, w]) => el("option", { value: v, selected: String(S[key]) === String(v) ? "" : null }, w)),
      ),
    );
  const per = periods();
  const deps = [...new Set(A.rows.map((r) => r.dep))].filter((x) => x >= 0).sort((a, b) => DEP[a].localeCompare(DEP[b], "nb"));
  const opt = (id, label, node) => el("div", {}, el("label", { class: "lab", for: id }, label), node),
    onmap = A.measures || A.geo,
    GM = A.measures ? A.m : S.gm,
    ones = A.measures
      ? A.meas
      : (A.geo || []).map((id) => (id === "own" ? { id, name: ownName()[0], level: "k" } : KS.meas.find((x) => x.id === id))),
    mg = onmap
      ? [
          opt(
            "mea",
            A.measures ? "Hva vil du se" : "Fargen på kartet viser",
            el(
              "select",
              { class: "f", id: "mea", onchange: (e) => setMeasure(e.target.value) },
              [
                [(x) => x.level === "k" && !x.part, "Folk, økonomi og framtid"],
                [(x) => x.part === "Penger", "Penger"],
                [(x) => x.part === "Regler", "Regler"],
                [(x) => x.part === "Hva tjenestene koster", "Hva tjenestene koster"],
                [(x) => x.part === "fig", "Alle tall fra SSB"],
                [(x) => x.level === "o", "Felt på norsk sokkel"],
                [(x) => x.level === "b", "Bydeler i Oslo, Bergen, Stavanger og Trondheim"],
              ]
                .map(([f, w]) => [w, ones.filter(f)])
                .filter((x) => x[1].length)
                .map(([w, L]) =>
                  el(
                    "optgroup",
                    { label: w },
                    L.map((x) => el("option", { value: x.id, selected: x.id === GM ? "" : null }, x.name)),
                  ),
                ),
            ),
          ),
          A.measures && A.measure().level === "b"
            ? el(
                "div",
                { class: "chips", style: "margin-top:8px", role: "group", "aria-label": "By" },
                ["", "Oslo", "Bergen", "Stavanger", "Trondheim"].map((c) =>
                  el(
                    "button",
                    {
                      type: "button",
                      class: "chip",
                      "aria-pressed": S.city === c,
                      onclick: () => {
                        S.city = c;
                        rail();
                        apply();
                      },
                    },
                    c || "Alle fire",
                  ),
                ),
              )
            : null,
          opt(
            "spot",
            "Finn et sted på kartet",
            el("input", {
              class: "f",
              id: "spot",
              type: "search",
              list: "spots",
              placeholder: "F.eks. Lofoten eller Røros",
              autocomplete: "off",
              onchange: (e) => goTo(e.target.value),
            }),
          ),
        ]
      : [];
  timePick(per);
  const mapTools = [A.measures ? null : mg[0], mg.at(-1)].filter(Boolean),
    inPlace = !A.measures && A.rows.some((r) => r.places),
    nk = (i) => A.rows.reduce((n, r) => n + (r.kind === i), 0),
    all = A.kinds.every((_, i) => S.kinds.has(i)),
    put2 = () => {
      if (!S.kinds.size) A.kinds.forEach((_, i) => S.kinds.add(i));
      rail();
      apply();
    };
  $("mapt").replaceChildren(...mapTools);
  $("asp").replaceChildren(...[...(A.sim ? simRail() : []), ...(A.id === "kommune" ? [...anaRail(), mg[1]] : isAna() ? fRail() : A.measures ? mg.slice(0, -1) : [])].filter(Boolean));
  $("asp").hidden = !$("asp").children.length;
  $("cats").replaceChildren(...(A.cats ? SIX.cat.map((c) => el("p", {}, out(c[1], c[0]))) : []));
}
function span(a, b) {
  S.from = a;
  S.to = b;
  S.t = b;
  playing = false;
  rail();
  apply();
}
function setMeasure(id) {
  if (!A.measures) {
    S.gm = id;
    layout();
    rail();
    mark();
    return;
  }
  A.m = id;
  const x = A.measure();
  S.from = A.from;
  S.to = A.to;
  S.t = A.to;
  S.tf = null;
  playing = false;
  if (sel && sel.level !== x.level) {
    sel = null;
    $("app").classList.add("nodet");
    $("app").classList.remove("det");
  }
  sources();
  rail();
  apply();
  detail();
}
function apply() {
  if (A.river) S.money = S.kinds.has(6);
  const ck = setClock(clockOf());
  $("app").classList.toggle("yr", !!A.yearly);
  if (ck) {
    timePick(periods());
    if ($("asp")) hist();
  }
  act();
  base = A.rows.filter((r) => through(r));
  narrow();
}
/* What a search looks in: the name of a row, its field and whom it is for, a bill's committee, the services a solution or a life event belongs to, a service's
   own id (barnehageplass), and for a law or regulation its number as Lovdata writes it (2005-06-17-64, LOV-2005-06-17-64), its whole title and its short title with
   the abbreviation (pbl). The titles are in ../data/documents.json, the same list the portal has; it is asked for the first time a search is made among laws
   (issue #1302). Until it has come, and if it does not come, the search reads the names only. */
let bySlug = null;
const TITLES = { of: null, asked: 0 },
  titles = () => {
    if (TITLES.asked) return;
    TITLES.asked = 1;
    askFile("../data/documents.json")
      .then((L) => {
        TITLES.of = new Map(L.map((d) => [d[0], [d[3], d[4]].filter(Boolean).join("\n")]));
        if (S.q) narrow();
      })
      .catch(() => {});
  },
  servicesOf = (r) => {
    if (r.liv == null) return (r.base2 || []).map((i) => DATA.services[i][0]);
    bySlug ||= new Map(DATA.services.map((s) => [s[4], s[0]]));
    return r.e.s.map((s) => bySlug.get(s));
  },
  lawWords = (r) => {
    const d = DATA.docs[r.i ?? r.doc ?? r.l];
    if (!d || d[1] > 1) return [];
    if (!TITLES.of) titles();
    return [d[4], (d[1] ? "for-" : "lov-") + d[4], TITLES.of?.get((d[1] ? "forskrift:" : "law:") + d[4])];
  },
  wordsIn = (r) => {
    const L = [r.name, r.nb, r.area, r.who, r.komite, r.e?.k, r.slug, ...demandWords(r), ...placeWords(r), ...servicesOf(r), ...lawWords(r)].filter(Boolean);
    return (EN ? [...L, ...L.map(asShown)] : L).join("\n").toLowerCase();
  },
  // A demand from the state is also found by its law, its field, who asks for it and the source's own words
  demandWords = (r) => (r.kind != null && r.l !== undefined ? [r.law, r.area3, r.by, r.words] : []),
  // A kommune is also found by its number, its fylke and its name with the word kommune after it (bergen kommune, 4601, vestland)
  placeWords = (r) => (r.level === "k" ? [r.name + " kommune", r.code, r.fylke, bare(r.name) + " kommune"] : []),
  /* A word is met by its letters; by a word of the row with an ending the portal's search knows (ENDING in portal/words.js), where an ending that is a word of its
     own must stand in the row too (sykehjemsplass is sykehjem and plass, so "Plass i sykehjem"); or as a nynorsk law's name in bokmål (barnehagelova). Those
     are the program's own rules. The portal's lists (portal/words.js) are a draft by AI: a nynorsk word in bokmål (sjukeheim, skule), met by a whole word of
     the row as the portal meets it, and everyday words for a service named something else (hjemmehjelp, byggesak). A row one of them found counts as a list
     hit (2), and the page says so with the AI mark (viaList), as the portal's readAs does. */
  lawForm = (w) => w.replace(/lova$/, "loven").replace(/forskrifta$/, "forskriften"),
  /* "-hjelp" is split here too (overgrepshjelp is overgrep and hjelp), and only here: ENDING is the portal's as well, and its search has no rule that the
     part must stand in the row, so there "sosialhjelp" would meet every word that begins "sosial" (issue #1302) */
  HELP = /^s?hjelp(?:en|a)?$/,
  joined = (b, x, t) => {
    const tail = /^s?(lov|plass|hjelp)/.exec(b.slice(x.length));
    return (isWord(b, x) || (x.length >= 6 && b.startsWith(x) && HELP.test(b.slice(x.length)))) && (!tail || t.includes(tail[1]));
  },
  meetsIn = (w, t, name) => {
    const b = lawForm(w);
    if (t.includes(w) || t.includes(b)) return 1;
    // Most rows hold neither, so a row is taken apart only where a word could be met by its beginning (isWord and joined ask for six letters of it)
    const a = ALSO_WRITTEN[w],
      words = [b, a].some((x) => x?.length >= 6 && t.includes(x.slice(0, 6))) || a ? t.split(/[^\p{L}\p{N}]+/u) : [];
    if (b.length >= 7 && words.some((x) => joined(b, x, t))) return 1;
    if (a && words.some((x) => x === a || joined(a, x, t))) return 2;
    const line = lineOf(w) || SAME_STATE_SERVICE.find(([said]) => said.includes(w));
    return line && line[1].some((s) => name.startsWith(s) || name.includes(" " + s)) ? 2 : 0;
  },
  viaList = new Set(), // the words the list of everyday words found a row for in the last search
  // Every word has to be there, in any order
  finder = (q, said) => {
    const W2 = q.toLowerCase().split(/\s+/).filter(Boolean);
    return (r) => {
      if (!W2.length) return true;
      const t = wordsIn(r),
        name = (r.name || "").toLowerCase(),
        m = W2.map((w) => meetsIn(w, t, name));
      if (!m.every(Boolean)) return false;
      W2.forEach((w, k) => m[k] === 2 && said?.add(w));
      return true;
    };
  };
/* How near a row is to what was searched for, so that the best comes first (issue #1302): 0 when the whole search is the row's name (also without what stands
   in brackets, or that alone: "pbl", "SAK 10", "sosialhjelp"), its number (2005-06-17-64, with LOV- or FOR- too), its abbreviation, its whole title or its own
   id; 1 when the name holds the search or a word of the name begins with it; 2 for the rest, found in other words of the row. The order the reader chose is kept
   inside each step. A kommune has 1 only when its name begins with the search. */
const exactOf = (r) => {
    const n = (r.name || "").toLowerCase(),
      d = r.i != null || r.doc != null ? DATA.docs[r.i ?? r.doc] : null,
      L = [n, n.replace(/\s*\([^)]*\)\s*/g, " ").trim(), ...[...n.matchAll(/\(([^)]+)\)/g)].map((m) => m[1]), r.slug];
    if (d && d[1] <= 1) {
      L.push(d[4], (d[1] ? "for-" : "lov-") + d[4]);
      for (const t of (TITLES.of?.get((d[1] ? "forskrift:" : "law:") + d[4]) || "").toLowerCase().split("\n"))
        L.push(t, ...t.split(" – "), ...[...t.matchAll(/\(([^)]+)\)/g)].map((m) => m[1]));
    }
    return new Set(L.filter(Boolean).map((x) => x.trim()));
  },
  ranker = (q) => {
    const w = q.toLowerCase().trim().split(/\s+/).join(" "),
      b = lawForm(w),
      W = b.split(" ");
    if (!w) return () => 0;
    return (r) => {
      const n = (r.name || "").toLowerCase();
      if (r.level === "k") {
        // «berg» is Bergen before Flesberg
        const at = bare(w).replace(/ kommune$/, ""),
          N = placeNames(r.name);
        if (N.includes(at) || r.code === at) return 0;
        return N.some((x) => x.startsWith(at)) ? 1 : 2;
      }
      const E = exactOf(r);
      if (E.has(w) || E.has(b)) return 0;
      if (n.includes(w) || n.includes(b)) return 1;
      const words = n.split(/[^\p{L}\p{N}]+/u);
      return W.every((x) => words.some((y) => y.startsWith(x))) ? 1 : 2;
    };
  };
/* The front page's table holds what the kommuner provide, from /v1/pyramid, which leaves the state's services out (docs/contract/CONTRACT.md). A search there
   counts the services of Tjenester it would find that this table does not have, so that the page can say where they are: «dagpenger» (issue #1302). */
let ELSEWHERE = 0;
const elsewhere = (has) => {
  if (A.id !== "tvillingen" || !S.q) return 0;
  const here = new Set(DATA.docs.filter((d) => d[1] === 3).map((d) => d[4]));
  return (U.find((u) => u.id === "tjenester")?.rows || []).filter((r) => !here.has("service_type:" + r.slug) && has(r)).length;
};
/* A kommune or a fylke named in the search. Only «Analyser» under Kommune has the kommuner as rows, so on every other surface the page offers the place itself
   above the table. A name is met whole («Bergen», «bergen kommune», «barnehage i Bergen», «4601»), or by how it begins from the fourth letter; without the
   Norwegian letters too («tromso»). A short name that is a word as well (Time, Vik, Nes) counts in a longer search only after «i». */
const bare = (w) => w.toLowerCase().replace(/ø/g, "o").replace(/æ/g, "ae").replace(/aa/g, "a").normalize("NFD").replace(/\p{M}/gu, ""),
  placeNames = (name) => [name, ...name.replace(/\s*\([^)]*\)/, "").split(" - ")].map(bare),
  placesIn = (q) => {
    const w = bare(q).replace(/[\s,.]+/g, " ").trim(),
      core = w.replace(/ ?\b(fylkes)?kommunen?$/, "");
    if (!core) return [];
    const K = DATA.kom.rows,
      whole = (n) => n === core || (" " + core + " ").includes((n.length > 4 ? " " : " i ") + n + " "),
      F = [...new Set(K.map((r) => r[2]))].filter((f) => f !== "Oslo" && whole(bare(f))).map((f) => ({ fylke: f })),
      E = K.filter((r) => r[0] === core || placeNames(r[1]).some(whole)),
      near = E.length || F.length || core.length < 4 ? [] : K.filter((r) => placeNames(r[1]).some((n) => n.startsWith(core)));
    return [...E, ...near.sort((a, b) => b[3] - a[3])].map((r) => ({ code: r[0], name: r[1] })).concat(F);
  };
/* A search of the names misses the law on the subject: «sykepenger» is not in the name of Folketrygdloven (issue #1614). When the reader has searched the text of the laws
   too (sokDeep), the laws and regulations whose sections hold the words are in the table as well, marked, after those found by their own words. */
const hasLaws = () => A?.id === "tvillingen" || A?.id === "lover",
  textLaws = () => (S.q && hasLaws() && sokText?.q === S.q && sokText.laws) || null,
  textHits = (r) => (r.i != null && DATA.docs[r.i][1] < 2 && textLaws()?.get(r.i)) || 0,
  /* What the search lets through */
  meets = (said) => {
    const own = finder(S.q, said);
    return (r) => own(r) || textHits(r) > 0;
  };
let byText = new Set(); // the rows that are there only for the text of their sections
let found = []; // the rows after the search and what is pressed at left, before the period
function narrow(jump) {
  const F = S.focus.size ? new Set(focus().flatMap(actOf)) : null,
    has = meets();
  const near = (L, h = has) => L.filter((r) => (!F || F.has(r)) && h(r)),
    late = (r) => (S.only !== "lit" || changedIn(r)) && (S.only !== "checked" || checked.has(r.id)) && (!A.only || lit(r));
  viaList.clear(); // the AI word list is named for the rows shown, not for those a choice leaves out (whoLeft)
  found = near(base, meets(viaList));
  const own = textLaws() && finder(S.q);
  byText = new Set(own ? found.filter((r) => !own(r)) : []);
  vis = found.filter(late);
  WLEFT = whoLeft(near, late);
  ELSEWHERE = elsewhere(finder(S.q));
  sorted();
  figures();
  layout(jump);
  table();
  hist();
  mark();
  wake(); // a picture that lay over the one before is taken away when the next is drawn
}
/* The play has stopped: the headline, the table, the line at the date and the details are all counted to the same day (issue #1299) */
function settle() {
  narrow();
  if (sel && !osel) detail();
}
function sorted() {
  const c =
    moneyOnly() && !A.cols[S.sort]?.mo
      ? A.cols.find((x) => x.mo)
      : S.sort === -2
        ? { v: A.order || ((r) => (r.pay ? 1e6 + (r.pay[0][1] || r.pay[1][1]) : r.a ? 5e5 + r.a.at(-1) : r.size)) }
        : S.sort < 0
          ? { v: (r) => r.name }
          : A.cols[S.sort];
  const k = new Map(vis.map((r) => [r, c.v(r)]));
  const me = A.id === "kommune" && S.place ? S.place : null,
    rank = S.q ? ranker(S.q) : null,
    near = rank ? new Map(vis.map((r) => [r, byText.has(r) ? 3 : rank(r)])) : null;
  vis.sort((a, b) => {
    if (near && near.get(a) !== near.get(b)) return near.get(a) - near.get(b);
    if (near?.get(a) === 3 && textHits(a) !== textHits(b)) return textHits(b) - textHits(a);
    if (me && (a.code === me) !== (b.code === me)) return a.code === me ? -1 : 1;
    const x = k.get(a),
      y = k.get(b);
    if ((x == null || x === "–") !== (y == null || y === "–")) return x == null || x === "–" ? 1 : -1;
    const d = typeof x === "number" || typeof y === "number" ? (x ?? -1e9) - (y ?? -1e9) : String(x).localeCompare(String(y), "nb");
    return (S.desc ? -d : d) || (A.id === "tvillingen" ? b.size - a.size : 0) || a.name.localeCompare(b.name, "nb");
  });
}
/* The figures count the rows that are chosen. Where only the period is shown, they count the changes in it themselves, and their line goes over all the years. */
function figures() {
  figures.t = S.t;
  $("kpis").replaceChildren(
    ...(isFolk() || isFM()
      ? folkKpis()
      : A.id === "min" && !A.codes
        ? deskKpis()
        : A.kpis(A.only ? found : vis, A.clk === "life" ? { ...S, ...S.own, t: Math.min(S.own.to, TODAY) } : S)
    )
      .filter((x) => x[0] !== "0")
      .map(([v, w, a, c, at]) => {
        const row = el("div", { class: "kpi" }, el("div", {}, el("strong", {}, unbroken(v)), el("span", {}, unbroken(w))));
        if (a && a.length > 1) {
          const mx = Math.max(...a),
            mn = Math.min(...a) * 0.92,
            x = (i) => 3 + (i / (a.length - 1)) * 98,
            y = (n) => 36 - ((n - mn) / (mx - mn || 1)) * 32,
            k = Math.min(at ?? a.length - 1, a.length - 1), // the year that runs has no point of its own
            ns = "http://www.w3.org/2000/svg",
            s = document.createElementNS(ns, "svg");
          s.setAttribute("viewBox", "0 0 104 40");
          s.setAttribute("aria-hidden", "true");
          for (const [tag, at2] of [
            [
              "polyline",
              { points: a.map((n, i) => x(i) + "," + y(n)).join(" "), fill: "none", stroke: "var(--" + c + ")", "stroke-width": 1.8 },
            ],
            ["circle", { cx: x(k), cy: y(a[k]), r: 3.6, fill: "var(--" + c + ")" }],
          ]) {
            const e = document.createElementNS(ns, tag);
            for (const [n, q] of Object.entries(at2)) e.setAttribute(n, q);
            s.append(e);
          }
          row.append(s);
        }
        return row;
      }),
  );
  // A low window shows three, and says that there are more (issue #1614). The button is hidden where all are shown (stil-flater.css).
  const more = $("kpis").childElementCount - 3;
  $("kpis").classList.toggle("all", !!figures.all);
  if (more > 0)
    $("kpis").append(
      el(
        "button",
        { type: "button", class: "lnk2 kmore", "aria-expanded": String(!!figures.all), onclick: () => ((figures.all = !figures.all), figures()) },
        figures.all ? "Vis færre tall" : "Vis " + more + " tall til",
      ),
    );
}
/* The two languages keep their choices apart, for the names of columns are in them. The kommune is a number, and goes along. */
function sameKommune() {
  try {
    const x = JSON.parse(EN ? localStorage.getItem(STORE) : localStorage.getItem(STOREEN)) || { at: "", norail: false, s: {}, v: 8 };
    for (const k of ["lock", "home"]) store[k] ? (x[k] = store[k]) : delete x[k];
    if (store.last?.Kommune) (x.last ||= {}).Kommune = store.last.Kommune;
    if (EN) localStorage.setItem(STORE, JSON.stringify(x));
    else localStorage.setItem(STOREEN, JSON.stringify(x));
  } catch {}
}
