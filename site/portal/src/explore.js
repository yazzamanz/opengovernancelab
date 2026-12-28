// ---- "Tvillingen" to the reader, #utforsk in the address and Utforsk in the code: the full-screen explore view (issues #185 and #497) ----------------------------------------------------------
// One page with everything on it: the state's income, the law graph as a pyramid that can be turned (pyramid.js), the state's
// spending (budget_river.js), and every item of the pyramid as a table to sort, narrow and take out. The owner on 24 Dec 2026:
// "Remove the graph. The pyramid rules", and on 27 Dec 2026: "Get it all in one page [...] So you can search and filter and get
// highlights." This part is the frame round them and holds the one selection they share: what is chosen in one part is lit in
// the others (twin_links.js knows what hangs together), one button takes it away, and the address holds it, so it can be sent on.
// It also has the strip with the latest changes and the window over one of them, and the way in and out. The strip and the sections each draft
// service type rests on are read from /v1/explore (data/explore.json in a static folder); everything else is the pyramid's.
// Nothing is scored or ranked, and what AI wrote or nobody has checked says so wherever it shows or is handed on.
// Everything lives in one element, #xp, laid over the page while the address is #utforsk. Its ids begin with "xp-".
const exploreView = (() => {
  const ROLE = { right: "rett", duty: "plikt", responsibility: "ansvar", procedure: "saksbehandling", may: "kan", purpose: "formål", named: "hjemmel ifølge Regel-IDE" };
  const TYPE = { law: "Lov", forskrift: "Forskrift" };
  // The view has one address. The three parts had one each before they stood on one page, and those lead to the part itself.
  // What is chosen and searched for stands behind #utforsk/valg, one part each: #utforsk/valg/utgift=pension/ord=barnehage.
  const PARTS = [["utforsk", "Pyramide", "stage"], ["utforsk/budsjett", "Inntekter og utgifter", "rstage"], ["utforsk/tabell", "Søk og tabell", "table"]];
  // The Twin has two views: the laws with the budget, and what the public sector's pay goes to (overhead.js, issue #1088). The second stands alone, and nothing of the first is fetched for it.
  const OVERHEAD = "administrasjon", VIEWS = [["utforsk", "Lover og budsjett"], ["utforsk/" + OVERHEAD, "Administrasjon"]];
  const inOverhead = () => root.classList.contains("overhead");
  const KINDS = ["punkt", "departement", "inntekt", "utgift", "tema", "begge"], FILTERS = ["ord", "type", "niva", "bygger", "krysser", "under", "endret", "kilde"];
  // The filters after the search, one for each column of the table. `test`: whether a row stays.
  const TESTS = { type: (r, v) => r.type === v, niva: (r, v) => r.level === v, bygger: (r, v) => v === "0" ? !r.up : r.up >= +v, krysser: r => r.crosses, under: (r, v) => v === "0" ? !r.down : r.down >= +v, endret: (r, v) => String(r.changed || "").startsWith(v), kilde: (r, v) => r.source[1] === v };
  const FIELDS = { ttype: "type", tlevel: "niva", tup: "bygger", tdown: "under", tchanged: "endret", tsource: "kilde" }, links = el("div", { id: "xp-links" });
  let sel = null, narrow = {}, meant = {}, lights = null, found = null, left = null, made = null, all = [], typing = 0;
  let period = null, whole = false, order = null;   // the rows the time line leaves, whether the reader has asked for all the same, and how the table is ordered
  const TIMECOL = 1, UNDER = 6;   // where two of the table's columns stand: what was changed in the period, and how much stands under it
  let timeline = Promise.resolve();   // the time line is read last, and nothing waits for it
  let root = null, ready = null, pageTitle = "", opener = null, modalFor = null;
  let N = {}, edges = [], news = [], strip = "waiting", asOf = "Lovdatas filer";
  const $ = id => document.getElementById("xp-" + id);
  // An act's id names its kind, its date and its number: forskrift:2026-12-15-2813.
  const actOf = id => { const m = /^(law|forskrift):(\d{4}-\d{2}-\d{2})-(\d+)$/.exec(id || ""); return m ? { act: id, kind: m[1], date: m[2], no: m[3] } : { act: id }; };
  const actName = a => (a.date ? TYPE[a.kind].toLowerCase() + " " + day(a.date) + " nr. " + a.no : a.act || "");
  const hrefOf = a => String(a.act || "").replace(/^law:/, "lov/").replace(/^forskrift:/, "forskrift/");
  const seeIn = (id, words) => el("button", { type: "button", class: "lnk", "data-go": id }, words);

  function read(answer) {
    const dates = answer.build.law_data_as_of || {};
    if (dates.laws) asOf = "Lovdatas filer per " + day(dates.laws);
    N = Object.fromEntries(answer.data.nodes.map(n => [n.id, n]));
    edges = answer.data.edges.filter(e => N[e.s] && N[e.o]);
    news = answer.data.news.filter(x => N[x.doc]).map(x => ({ ...x, ...actOf(x.act), name: N[x.doc].name, t: N[x.doc].t }));
    strip = "read";
  }
  // The sections a draft service type rests on, each with its role; null when they were not read.
  const basisOf = id => strip === "read" ? edges.filter(e => e.k === "GRUNNLAG" && e.s === id).map(e => ({ id: e.o, name: ((N[N[e.o].doc] || {}).name || "") + " " + N[e.o].name, role: ROLE[e.role] || e.role || "" })) : null;
  const levelOf = id => (N[id] || {}).level || null;

  // ---- the window over one change ----------------------------------------------------------------------------------------
  function modal(heading, content, id, inPyramid = false) {
    if (!$("modal").classList.contains("open")) opener = document.activeElement;
    $("mshow").hidden = inPyramid; $("app").inert = true;   // what lies under the window is out of reach until it closes
    $("mtitle").textContent = heading; $("mbody").replaceChildren(...[content].flat(4).filter(Boolean));
    $("mbody").scrollTop = 0; modalFor = id; $("modal").classList.add("open"); $(inPyramid ? "mclose" : "mshow").focus();
  }
  function closeModal() { if (!$("modal").classList.contains("open")) return; $("modal").classList.remove("open"); $("app").inert = false; if (opener && opener.isConnected) opener.focus(); }
  function openNews(x) {
    const n = N[x.doc], basis = edges.filter(e => e.k === "HJEMLER" && e.s === n.id).map(e => N[e.o]), waits = inForceWords(n.in_force_state, n.in_force_next, n.t, n.in_force_decree);
    const atHome = atLovdata({ kind: n.t, eli: n.eli });
    modal(x.name, [el("p", { class: "kind" }, TYPE[n.t] + " · " + (n.full || ""), waits ? [" ", el("span", { class: "badge" }, waits)] : null),
      el("div", { class: "xsrc" }, atHome ? atHome.children[0] : null, el("a", { href: "#document/" + enc(n.id) }, "Åpne dokumentet i portalen")),
      el("div", { class: "figs" }, [[day(x.in_force), "endringen gjelder fra"], [x.date ? day(x.date) : "–", "dato for " + (x.kind === "law" ? "endringsloven" : "endringsforskriften")], [x.sections ?? 0, "paragrafer nevner endringen"]]
        .map(([v, words]) => el("div", {}, el("b", {}, v), el("span", {}, words)))),
      el("p", {}, "Endret ved ", announced(hrefOf(x), actName(x)), announcedAt(hrefOf(x)) ? " (slik den ble kunngjort i Norsk Lovtidend)." : "."),
      basis.length ? [el("h2", {}, "Gitt med hjemmel i"), el("ul", {}, basis.map(b => el("li", {}, b.t === "section" ? el("a", { href: "#section/" + enc(b.id) }, ((N[b.doc] || {}).name || "") + " " + b.name) : seeIn(b.id, b.name))))] : null,
      el("p", { class: "xnote" }, "Datoene er fra dokumentets hode i " + asOf + ", ikke fra når filene ble lest.")], x.doc);
  }

  // ---- the table: everything in the pyramid, one row each ----------------------------------------------------------------
  function table() {
    all = pyramidView.items().map((r, i) => ({ ...r, i, level: levelOf(r.id) }));
    const some = key => [...new Set(all.flatMap(r => r[key] || []))].sort((a, b) => a.localeCompare(b, "nb"));
    for (const [id, values] of [["ttype", [...new Set(all.map(r => r.type))]], ["tministry", some("ministry")], ["tlevel", some("level")], ["tchanged", [...new Set(all.map(r => (r.changed || "").slice(0, 4)).filter(Boolean))].sort().reverse()], ["tsource", [...new Set(all.map(r => r.source[1]))].sort((a, b) => a.localeCompare(b, "nb"))]]) $(id).append(...values.map(v => el("option", { value: v }, v)));
    const message = el("span", { class: "xnote", role: "status" });
    const COLS = [
      { head: "Navn", value: r => r.name, cell: r => [seeIn(r.id, r.name), r.marks()] },
      { head: "Endret i perioden", value: r => { const x = period && period.get(r.i); return x ? x.day : null; }, cell: r => { const x = period && period.get(r.i); return x ? twinTime.cell(x) : "–"; } },   // seen only while time is on
      { head: "Type", value: r => r.type }, { head: "Departement", value: r => r.ministry.join(", ") }, { head: "Nivå", value: r => r.level },
      { head: "Bygger på eller viser til", number: true, value: r => r.up }, { head: "Står under", number: true, value: r => r.down },
      { head: "Sist endret (i kraft)", value: r => r.changed, cell: r => r.changed ? day(r.changed) : "–" },
      { head: "Kilde", value: r => r.source[1], cell: r => r.outside ? outside(r.source[0], r.source[1]) : el("a", { href: r.source[0] }, r.source[1]) },
    ];
    const address = r => r.outside ? r.source[0] : location.origin + location.pathname + r.source[0];
    const lines = () => [[...COLS.filter((c, i) => i !== TIMECOL).slice(0, 7).map(c => c.head), "Merknad", "Kilde", "Adresse", ...(period ? ["Endret i perioden", "Hva skjedde i perioden"] : [])], ...made.rows().map(r => [r.name, r.type, r.ministry.join(", "), r.level, r.up, r.down, r.changed ? day(r.changed) : "", r.remarks, r.source[1] + (r.type in { Lov: 1, Forskrift: 1 } ? ", " + asOf : ""), address(r), ...(period ? (x => x ? [day(x.day), twinTime.inPlain(x)] : ["", ""])(period.get(r.i)) : [])])];
    async function copy() {
      const out = lines();
      try { await navigator.clipboard.writeText(out.map(l => l.map(v => v ?? "").join("\t")).join("\n")); message.textContent = number(out.length - 1) + " rader kopiert"; } catch (e) { message.textContent = "Kopiering ble ikke tillatt her."; }
    }
    function download() {  // made in the browser from the rows the reader has narrowed to; nothing is sent
      const q = v => { v = String(v ?? ""); return /[";\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; }, out = lines();
      const a = el("a", { href: URL.createObjectURL(new Blob(["\ufeff" + out.map(l => l.map(q).join(";")).join("\r\n")], { type: "text/csv;charset=utf-8" })), download: "forvaltningstvilling-utvalg.csv" });
      document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
      message.textContent = number(out.length - 1) + " rader lastet ned";
    }
    made = dataTable("Velg en overskrift for å sortere, og et navn for å se hva det henger sammen med.", COLS, all, {
      id: "xp-tabell", bare: true, sort: UNDER, down: true, get empty() { return period && !whole ? "Ingen rader passer i denne perioden." : "Ingen rader passer."; }, sorted: (i, down) => { order = { i, down }; $("tsort").value = i; $("tdir").textContent = down ? "Snu ↓" : "Snu ↑"; }, keep: r => (!meant.keep || meant.keep.has(r.i)) && (!left || left.has(r.i)) && (!period || whole || period.has(r.i)),
      extra: el("span", { class: "take" }, el("button", { type: "button", class: "btn", onclick: copy }, "Kopier radene"), el("button", { type: "button", class: "btn", onclick: download }, "Last ned som CSV"), message) });
    $("tsort").append(...COLS.map((c, i) => el("option", { value: i, hidden: i === TIMECOL ? "" : null }, c.head))); $("tsort").value = UNDER;
    $("tsort").addEventListener("change", e => made.order(+e.target.value)); $("tdir").addEventListener("click", () => made.order(+$("tsort").value, true));
    $("trows").replaceChildren(made, el("div", { id: "xp-tmissing" }), pyramidView.sources());
  }
  // The time line has moved: the table keeps what is changed in the period, and says so, with the way to all the rows.
  const orderBy = (i, down) => { made.order(i); if (order.down !== down) made.order(i, true); };
  function inTime(playing) {
    const had = !!period; period = twinTime.rows(); if (!period) whole = false;
    $("table").classList.toggle("intime", !!period); $("tsort").options[TIMECOL].hidden = !period; made.querySelector(".count").setAttribute("aria-live", playing ? "off" : "polite");
    if (period && !had) orderBy(TIMECOL, true); else if (!period && had && order.i === TIMECOL) orderBy(UNDER, true); else made.redraw();
    drawPeriod();
  }
  function drawPeriod() {
    $("tperiod").hidden = !period; $("tmissing").replaceChildren(...(period ? twinTime.missing() : [])); drawName(); if (!period) return;
    $("tspan").replaceChildren(el("b", {}, whole ? "Tabellen viser alle rader. " : "Tidslinjen avgrenser tabellen. "), twinTime.period(period)); $("twhole").textContent = whole ? "Vis bare perioden" : "Vis alle rader";
  }
  function drawName() {
    const only = period && !whole;
    $("tname").textContent = "Tabellen: " + (sel ? nameOf(sel) + " og det som henger sammen med det" : narrowed() ? "det du har søkt etter og avgrenset til" : only ? "det som er endret i perioden" : "alt i pyramiden") + (only && (sel || narrowed()) ? ", endret i perioden" : "");
  }

  // ---- the one selection ------------------------------------------------------------------------------------------------
  const same = (a, b) => a === b || !!a && !!b && a.kind === b.kind && a.id === b.id, inMoney = s => !!s && ["inntekt", "utgift", "begge"].includes(s.kind);
  const narrowed = () => FILTERS.some(key => narrow[key]);
  // From the address: what is chosen, and what the lists are narrowed to.
  function readAddress(picture) {
    const parts = location.hash.replace(/^#/, "").split("/").slice(1), out = { sel: null, narrow: {}, time: null };
    if (picture === "valg") for (const part of parts.slice(1)) { const at = part.indexOf("="), key = part.slice(0, at); let value = part.slice(at + 1); try { value = decodeURIComponent(value); } catch (e) { continue; } if (KINDS.includes(key) && value) out.sel = { kind: key, id: value }; else if (FILTERS.includes(key) && value) out.narrow[key] = value; else if (key === "tid") out.time = value; }
    else if (picture && !PARTS.some(([at]) => at === "utforsk/" + picture)) out.sel = { kind: "syn", id: picture };   // a perspective has its own address; any other leads to the whole
    return out;
  }
  // A choice is a step the browser can go back from. Words that are being typed are not.
  function writeAddress(step) {
    if (inOverhead()) return;   // the time line may still be running behind the other view
    const parts = [sel && sel.kind !== "syn" ? sel.kind + "=" + enc(sel.id) : null, ...FILTERS.map(key => narrow[key] ? key + "=" + enc(narrow[key]) : null), twinTime.key() ? "tid=" + twinTime.key() : null].filter(Boolean);
    const at = "#utforsk" + (parts.length ? "/valg/" + parts.join("/") : sel ? "/" + sel.id : "");
    if (at !== location.hash) try { history[step ? "pushState" : "replaceState"](history.state, "", at); } catch (e) { /* a page in a frame may not write its address; the choice stands without it */ }
  }
  // `from`: the part the choice was made in, which has already shown it.
  function choose(next, from, step = true) {
    if (next && !inMoney(next) && from !== "pyramid" && !pyramidView.select(next)) next = null;
    if (next && inMoney(next) && !budgetRiver.select(next)) next = null;
    if (!next || inMoney(next)) { if (from !== "pyramid" || next) pyramidView.select(null); }
    if (!inMoney(next)) budgetRiver.select(null);
    sel = next; meant = twinLinks.of(sel); lights = inMoney(sel) && sel.kind !== "begge" ? { nodes: meant.nodes, near: meant.near, sides: new Map([...meant.sides].map(([m, n]) => [m, (sel.kind === "inntekt" ? "inn: " : "ut: ") + amount(n)])) } : null;
    refresh(); if (step !== null) writeAddress(step);
  }
  const amount = n => pyramidMoney.words.kr(n);
  // What the search and the filters leave, as places in the pyramid; null when there are none.
  function narrowTo() {
    found = narrow.ord ? twinLinks.search(narrow.ord) : null;
    const on = Object.keys(TESTS).filter(key => narrow[key]);
    left = !found && !on.length ? null : new Set(all.filter(r => (!found || found.nodes.has(r.i)) && on.every(key => TESTS[key](r, narrow[key]))).map(r => r.i));
  }
  // The ties between laws and money were made for the budgets of 2026 and 2027, so they are not shown in an older year, and the page says so.
  const beforeTies = () => twinTime.year !== null && twinTime.year < 2026;
  function relight() {
    const old = beforeTies(), alone = old && inMoney(sel) && sel.kind !== "begge" ? new Map([[(sel.kind === "inntekt" ? "from:" : "to:") + sel.id, { now: Infinity }]]) : null;
    budgetRiver.light(sel ? old ? alone : meant.money : found ? found.money : null);
    pyramidView.light(old ? null : lights, left, ends());
    $("tyear").textContent = !sel || twinTime.year === null || twinTime.year === 2027 ? "" : old ? "Koblingene mellom lover og penger har vi bare for budsjettene i 2026 og 2027, så de lyser ikke i " + twinTime.year + "." : "Beløpene under «Kommer inn» og «Går ut» er fra budsjettet for 2027.";
  }
  // The ties from laws to money, as lines that leave the pyramid where the band stands.
  function ends() {
    if (!sel || !twinLinks.there || beforeTies()) return [];
    const at = (node, key, weak) => { const m = budgetRiver.meets(key); return m ? [{ node, ...m, weak }] : []; };
    if (sel.kind === "punkt") { const i = all.findIndex(r => r.id === sel.id); return [...meant.money].flatMap(([key, o]) => at(i, key, o.weak)); }
    return sel.kind === "inntekt" || sel.kind === "utgift" ? [...meant.nodes].flatMap(i => at(i, (sel.kind === "inntekt" ? "from:" : "to:") + sel.id, false)) : [];
  }
  const nameOf = s => s.kind === "punkt" ? (all.find(r => r.id === s.id) || {}).name : s.kind === "departement" ? s.id : s.kind === "tema" ? pyramidPerspectives.themeName(pyramidPerspectives.themeAt(s.id)) : s.kind === "syn" ? pyramidPerspectives.list[pyramidPerspectives.at(s.id)].name : budgetRiver.nameOf(s);
  function refresh() {
    narrowTo();
    relight();
    made.redraw(); drawChosen(); drawCard();
    $("tministry").value = sel && sel.kind === "departement" ? sel.id : ""; for (const id in FIELDS) $(id).value = narrow[FIELDS[id]] || ""; if (narrow.krysser) $("tup").value = "krysser"; for (const s of $("filters").querySelectorAll("select:not(#xp-tsort)")) s.classList.toggle("set", !!s.value); if ($("pq").value.trim() !== (narrow.ord || "")) $("pq").value = narrow.ord || "";
    drawName();
  }
  // The strip at the top: what is chosen, what is lit, and the way back to everything.
  function drawChosen() {
    const on = sel || narrowed(), q = narrow.ord, money = !sel && found ? [...found.money.keys()] : [], inn = money.filter(k => k.startsWith("from")).length, ut = money.length - inn;
    $("chosen").classList.toggle("on", !!on); $("reset").hidden = !on; $("why").hidden = !sel;
    $("said").replaceChildren(...(!on ? ["Trykk på en inntekt, et punkt i pyramiden, en utgift eller en rad i tabellen. Da lyser det som henger sammen med det. Søk og filtre står over tabellen."]
      : [sel ? el("b", {}, nameOf(sel) + ".") : null, sel ? " " + twinLinks.said(sel, meant) : null, narrowed() ? el("span", {}, sel ? " Avgrenset" : el("b", {}, q ? "«" + q + "»" : "Avgrenset"), sel && q ? " med «" + q + "»" : "", ": " + twinLinks.layersOf(sel && meant.keep ? new Set([...left || meant.keep].filter(i => meant.keep.has(i))) : left || new Set()),
        inn || ut ? ". Ordet står også i " + [inn ? number(inn) + (inn === 1 ? " inntekt" : " inntekter") : "", ut ? number(ut) + (ut === 1 ? " utgift" : " utgifter") : ""].filter(Boolean).join(" og ") + " i budsjettet" : "", ". ", q && q.length > 1 ? el("a", { href: "#search/section/" + enc(q) }, "Søk i selve lovteksten") : null) : null]).filter(Boolean));
  }
  // The card under the picture: why the lit parts are lit, and all that is known of what is chosen. Without a choice it stands last, folded, as an explanation of the page.
  function drawCard() {
    const card = $("card"), of = sel ? inMoney(sel) ? "r" : "p" : null;
    // Beside the picture where there is room for it, right under it on a phone.
    card.classList.toggle("on", !!sel); $("body").classList.toggle("side", !!sel); if (!sel) $("table").after(card); else if (phone()) $("stage").after(card); else $("view").after(card);
    links.replaceChildren(...(sel ? twinLinks.card(sel, meant, { kr: amount }) : []).filter(Boolean));
    for (const key of ["p", "r"]) { const box = $(key + "about"); box.hidden = !!of && of !== key; if (box.dataset.of !== String(of)) { box.open = of === key; box.dataset.of = String(of); } }
    const panel = of && $(of + "panel"), first = panel && (panel.querySelector(".plead") || panel.querySelector("[tabindex='-1']"));   // the name first, then what it hangs together with, then the rest
    if (first) first.after(links); else $("card").prepend(links);
    $("card").scrollTop = 0; room();
  }
  const phone = () => matchMedia("(max-width: 699px)").matches;
  // How much of the screen the bar at the top takes, so that the details beside the picture stand right under it.
  const room = () => root.style.setProperty("--top", $("top").offsetHeight + "px");
  const toStage = () => $("stage").scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });

  // ---- the view's own elements ------------------------------------------------------------------------------------------
  function drawStrip() {
    const ticks = news.map((x, i) => el("button", { type: "button", "data-news": i }, el("span", { class: "k" }, TYPE[x.t]), x.name, el("small", {}, `i kraft ${day(x.in_force)} · endret ved ${actName(x)}`)));
    $("asof").textContent = strip === "read" ? "fra " + asOf : "";
    const copies = ticks.map(t => { const c = t.cloneNode(true); c.setAttribute("aria-hidden", "true"); c.tabIndex = -1; return c; });
    ticks.forEach((t, i) => { t.tabIndex = i ? -1 : 0; });   // one stop for the keyboard; the arrows go from change to change (issue #978)
    $("tick").replaceChildren(strip === "failed" ? el("p", {}, "Vi fikk ikke hentet endringene akkurat nå.") : el("div", { role: "toolbar", "aria-label": "Endringene. Bla med piltastene." }, ticks, copies));
  }
  function shell() {
    const choice = (id, label, all, more = []) => el("label", {}, label, el("select", { id: "xp-" + id }, el("option", { value: "" }, all), more.map(([value, words]) => el("option", { value }, words))));
    const button = (id, words, cls, away) => el("button", { type: "button", class: cls, id: "xp-" + id, hidden: away ? "" : null }, words);
    root.replaceChildren(
      el("div", { id: "xp-app" },
        el("div", { class: "news", role: "region", "aria-label": "Siste endringer" }, el("b", {}, "Siste endringer ", el("small", { id: "xp-asof" })), el("div", { class: "tick", id: "xp-tick" }),
          button("hear", "Lovendringer", "hear"), button("tema", "", "hear"), el("a", { class: "close", href: "#" }, "Lukk Tvillingen")),
        el("div", { id: "xp-pyramid" },
          el("div", { id: "xp-top" },
            el("h1", { id: "xp-title", tabindex: "-1" }, "Tvillingen"),
            el("nav", { class: "xviews", "aria-label": "Visninger i Tvillingen" }, VIEWS.map(([at, words]) => el("a", { href: "#" + at }, words))),
            el("div", { id: "xp-chosen" }, el("p", { id: "xp-said", role: "status" }), button("why", "Se hvorfor", "btn", true), button("reset", "Vis alt", "btn pri", true))),
          el("div", { id: "xp-overhead" }), el("div", { id: "xp-body" }, el("div", { id: "xp-view" }, el("nav", { class: "pictures", "aria-label": "Gå til en del av siden" }, PARTS.map(([at, words]) => el("a", { href: "#" + at, onclick: e => { e.preventDefault(); $(PARTS.find(p => p[0] === at)[2]).scrollIntoView({ block: "start" }); } }, words))),
          el("section", { id: "xp-time", "aria-label": "Tidslinje" }, el("p", { class: "xnote", role: "status" }, "Henter tidslinjen …")), el("div", { id: "xp-parts" }, el("button", { type: "button", class: "btn", id: "xp-mparts", "aria-expanded": "false", "aria-controls": "xp-parts" }, "Vis og skjul deler"), el("div", { id: "xp-rtop" }), el("div", { id: "xp-prow" })), el("div", { id: "xp-stage" }, el("div", { id: "xp-pbody" }), el("div", { id: "xp-rstage" })),
          el("div", { id: "xp-tnote" }), el("div", { id: "xp-table" }, el("h2", { class: "thead", id: "xp-tname" }, "Tabellen"),
            el("div", { class: "tbar", role: "search" }, el("label", { class: "tfind", for: "xp-pq" }, "Søk i lover, tjenester og budsjett", el("input", { id: "xp-pq", type: "search", autocomplete: "off", placeholder: "F.eks. barnehage" })),
              el("button", { type: "button", class: "btn", id: "xp-more", "aria-expanded": "false", "aria-controls": "xp-filters" }, "Filtre og sortering"),
              el("div", { id: "xp-filters" }, choice("ttype", "Type", "Alle typer"), choice("tministry", "Departement", "Alle departementer"), choice("tlevel", "Nivå", "Alle nivåer"),
                choice("tup", "Bygger på", "Alle", [["0", "Ingen"], ["1", "1 eller flere"], ["5", "5 eller flere"], ["krysser", "Bare andre departementers lover"]]), choice("tdown", "Står under", "Alle", [["0", "Ingen"], ["1", "1 eller flere"], ["10", "10 eller flere"], ["50", "50 eller flere"]]),
                choice("tchanged", "Sist endret", "Alle år"), choice("tsource", "Kilde", "Alle kilder"),
                el("div", { class: "tsort" }, el("label", {}, "Sorter tabellen", el("select", { id: "xp-tsort" })), button("tdir", "Snu ↓", "btn")))),
            el("div", { id: "xp-tperiod", hidden: "" }, el("p", { id: "xp-tspan" }), button("twhole", "Vis alle rader", "btn")),
            el("div", { id: "xp-trows" }, el("p", { class: "xnote", role: "status" }, "Henter …"))),
          el("section", { id: "xp-card", "aria-label": "Detaljer" }, el("div", { class: "cbar" }, el("b", {}, "Detaljer"), button("cclose", "Lukk", "btn")), el("p", { class: "xnote", id: "xp-tyear" }), links, el("div", { class: "tabout" },
            el("details", { id: "xp-pabout" }, el("summary", {}, "Om pyramiden og departementene"), el("div", { id: "xp-ppanel" })), el("details", { id: "xp-rabout" }, el("summary", {}, "Om budsjettet, med tabeller"), el("div", { id: "xp-rpanel" })))))))),
      el("div", { id: "xp-modal" }, el("div", { class: "dlg", role: "dialog", "aria-modal": "true", "aria-labelledby": "xp-mtitle" },
        el("div", { class: "dhead" }, el("h3", { id: "xp-mtitle" }), button("mshow", "Vis i pyramiden", "btn pri"), button("mclose", "Lukk", "btn")), el("div", { id: "xp-mbody" }))));
  }
  // To one item, from the table, the card or the window over a change.
  function go(id) { closeModal(); choose({ kind: "punkt", id }); if (sel) { pyramidView.heading(); toStage(); } }
  function bind() {
    root.addEventListener("click", e => {
      const t = e.target.closest("button"); if (!t) return;
      if (t.dataset.go) go(t.dataset.go);
      else if (t.dataset.tm) { choose({ kind: "departement", id: t.dataset.tm }); pyramidView.heading(); }
      else if (t.dataset.rmore) budgetRiver.whole(twinLinks.card(sel, meant, { kr: amount }));
      else if ((t.dataset.rr || t.dataset.rwho) && t.closest("#xp-links,#xp-mbody")) { budgetRiver.press(e); const h = $("rname"); if (h) h.focus({ preventScroll: true }); }
      else if (t.dataset.news) openNews(news[+t.dataset.news]);
    });
    // A name in the window leads on: the window closes, and the page shows it.
    $("mbody").addEventListener("click", e => { if (e.target.closest("[data-pn],[data-ps],[data-pt],[data-pv],[data-rr],[data-rwho],[data-tm]")) closeModal(); }, true);
    $("cclose").addEventListener("click", () => { choose(null); $("title").focus({ preventScroll: true }); });
    $("mshow").addEventListener("click", () => go(modalFor));
    $("mclose").addEventListener("click", closeModal);
    $("modal").addEventListener("click", e => { if (e.target === $("modal")) closeModal(); });
    root.addEventListener("keydown", e => { if (e.key === "Escape" && $("modal").classList.contains("open")) { e.stopPropagation(); closeModal(); } });
    for (const id in FIELDS) $(id).addEventListener("change", e => { const v = e.target.value; if (id === "tup") narrow.krysser = v === "krysser" ? "ja" : ""; narrow[FIELDS[id]] = v === "krysser" ? "" : v; refresh(); writeAddress(true); });
    $("tministry").addEventListener("change", e => choose(e.target.value ? { kind: "departement", id: e.target.value } : null));
    $("pq").addEventListener("input", () => { clearTimeout(typing); typing = setTimeout(() => { narrow.ord = $("pq").value.trim(); if (narrow.ord.length < 2) narrow.ord = ""; if (made) { refresh(); writeAddress(false); } }, 120); });
    $("reset").addEventListener("click", () => { narrow = {}; $("pq").value = ""; choose(null); $("title").focus({ preventScroll: true }); });
    $("why").addEventListener("click", () => { $("card").scrollIntoView({ block: "start" }); });
    for (const [button, part] of [["more", "filters"], ["mparts", "parts"]]) $(button).addEventListener("click", () => $(button).setAttribute("aria-expanded", String($(part).classList.toggle("on"))));
    $("twhole").addEventListener("click", () => { whole = !whole; made.redraw(); drawPeriod(); });
    // Day and night (issue #316): the header's button lies under this view, so the strip has one of its own. It presses the
    // header's, so there is one choice and one place that keeps it.
    {
      const own = $("tema"), main = document.getElementById("tema");
      const say = () => { const dark = theme.dark(); own.textContent = dark ? "☀ Dag" : "☾ Natt"; own.setAttribute("aria-pressed", String(dark)); own.setAttribute("aria-label", dark ? "Dag: bytt til dagvisning" : "Natt: bytt til nattvisning"); };
      own.addEventListener("click", () => { theme.choose(main); say(); });
      say();
    }
    // A change in the strip that has focus is brought wholly into the strip: the browser leaves one that shows a sliver at the edge.
    // One that is wider than the strip, as on a phone, is shown from its start, where its name is.
    $("tick").addEventListener("focusin", e => e.target.scrollIntoView({ block: "nearest", inline: e.target.offsetWidth > $("tick").clientWidth ? "start" : "nearest" }));
    $("tick").addEventListener("focusout", e => { if (!$("tick").contains(e.relatedTarget)) $("tick").scrollLeft = 0; });   // the running strip starts over where it can be seen
    $("tick").addEventListener("keydown", e => {
      const items = [...$("tick").querySelectorAll("button:not([aria-hidden])")], at = items.indexOf(e.target);
      const go = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: items.length - 1 }[e.key];
      if (at < 0 || go === undefined || e.altKey || e.ctrlKey || e.metaKey) return;
      e.preventDefault(); const next = items[(go + items.length) % items.length];
      items[at].tabIndex = -1; next.tabIndex = 0; next.focus();
    });
    $("hear").addEventListener("click", () => { location.hash = "lovendringer"; });
  }

  // Three columns where there is room for the pyramid between the two sides of the budget; else one under the other.
  const measure = () => { const stage = $("stage"), small = matchMedia("(max-width: 1140px)").matches ? "1" : "0";   // the same width as in explore.css
    if (stage.dataset.small !== small) stage.dataset.small = small; root.classList.toggle("small", small === "1"); room(); };
  async function start() {
    let lost = false;
    // A build with no service types has no /explore: the strip is then empty, and the pyramid stands without it.
    const more = strip === "read" ? null : api("/explore").then(read).catch(error => { strip = error && error.failed ? "failed" : "none"; }).then(drawStrip);
    const money = Promise.all([api("/state-budget"), api("/budget-ties")].map(p => p.then(answer => answer.data).catch(error => { if (error && error.failed) lost = true; return null; })));   // without them the picture stands; what was lost on the way is never told as a tie that is not there
    measure();
    if (!await pyramidView.open($("pbody"), more)) { $("trows").replaceChildren(el("p", { class: "error xfail", role: "alert" }, "Det gikk ikke å hente tabellen. ", el("a", { href: "#" }, "Tilbake til forsiden"))); return false; }
    budgetRiver.open($("stage"), (next, button) => { if (next === undefined) { relight(); return; } choose(next); if (button.dataset.rwho) $("rname").focus({ preventScroll: true }); });
    pyramidView.onChoice(next => choose(next, "pyramid"));
    table();
    const [budget, pairs] = await money; twinLinks.read(pyramidView.model(), budgetRiver.rows, budget, pairs, lost); timeline = twinTime.start(() => writeAddress(false), relight, inTime);
    let was = ""; new ResizeObserver(room).observe($("top")); let onPhone = phone(); addEventListener("resize", () => { if (phone() !== onPhone) { onPhone = phone(); drawCard(); } });
    new ResizeObserver(() => { const now = $("stage").clientWidth + "x" + $("stage").clientHeight; if (now === was || !$("stage").clientWidth) return; was = now; measure(); budgetRiver.paint(); relight(); }).observe($("stage"));
    return true;
  }
  function open(picture) {
    if (!root) {
      root = el("div", { id: "xp", role: "region", "aria-label": "Tvillingen" });
      document.body.append(root);
      shell(); bind();
      try { localStorage.removeItem("lovgraf-utforsk-1"); } catch (e) { /* what the graph kept in this browser has no use any more */ }
    }
    const opened = root.hidden || !pageTitle, address = location.hash;
    if (opened) {
      pageTitle = document.title; root.hidden = false;
      for (const node of document.body.children) if (node !== root) node.inert = true;  // the page under the view is out of reach until it closes
      document.documentElement.style.overflow = "hidden";
    }
    const other = picture === OVERHEAD, turned = other !== inOverhead(); root.classList.toggle("overhead", other);
    root.querySelectorAll(".xviews a").forEach((a, i) => { if ((i === 1) === other) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
    document.title = (other ? "Tvillingen: administrasjon i det offentlige" : "Tvillingen: lovene, pengene og tjenestene") + " – Forvaltningstvilling Norge";
    if (other) { if (opened) $("title").focus({ preventScroll: true }); if (opened || turned) root.scrollTop = 0; return overheadView.open($("overhead")); }
    ready = ready || start().then(ok => { if (!ok) ready = null; return ok; });
    ready.then(ok => {
      if (root.hidden || location.hash !== address) return;  // the reader has gone on while it was fetched
      if (ok) {
        const at = readAddress(picture); narrow = at.narrow;
        if (same(at.sel, sel)) refresh(); else choose(at.sel, null, null);
        timeline.then(() => { if (location.hash === address) twinTime.open(at.time); });
      }
      const part = PARTS.find(([to]) => to === "utforsk/" + picture);
      if (opened) $("title").focus({ preventScroll: true });  // the keyboard and a screen reader start at its top
      if (part) $(root.classList.contains("small") ? part[2] : part[2] === "table" ? "table" : "stage").scrollIntoView({ block: "start" }); else if (opened || turned) root.scrollTop = 0;
    });
    return ready;
  }
  function close() {
    if (!root || root.hidden) return;
    root.hidden = true; closeModal();
    for (const node of document.body.children) node.inert = false;
    document.documentElement.style.overflow = "";
    if (pageTitle) document.title = pageTitle;
  }
  return { open, close, basisOf, seeIn, window: modal };
})();
