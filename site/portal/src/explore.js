// ---- "Tvillingen" to the reader, #utforsk in the address and Utforsk in the code: the full-screen explore view (issues #185 and #497) ----------------------------------------------------------
// The law graph as a pyramid that can be turned (pyramid.js), and the same items as a table to sort, narrow and take out.
// The owner on 24 Dec 2026: "Remove the graph. The pyramid rules". This part is the frame round the two: the strip with the
// latest changes and the window over one of them, the table, and the way in and out. The strip and the sections each draft
// service type rests on are read from /v1/explore (data/explore.json in a static folder); everything else is the pyramid's.
// Nothing is scored or ranked, and what AI wrote or nobody has checked says so wherever it shows or is handed on.
// Everything lives in one element, #xp, laid over the page while the address is #utforsk. Its ids begin with "xp-".
const exploreView = (() => {
  const ROLE = { right: "rett", duty: "plikt", responsibility: "ansvar", procedure: "saksbehandling", may: "kan", purpose: "formål" };
  const TYPE = { law: "Lov", forskrift: "Forskrift" };
  // The pyramid has the view's own address. #utforsk/pyramide was handed out before the graph was taken away, and any other address under #utforsk leads to the pyramid too.
  const PICTURES = [["utforsk", "Pyramide"], ["utforsk/budsjett", "Budsjett"], ["utforsk/tabell", "Tabell"]];
  let root = null, ready = null, pageTitle = "", opener = null, modalFor = null, want = null, tabled = false;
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
    const rows = pyramidView.items().map(r => ({ ...r, level: levelOf(r.id) })), pick = { type: "", ministry: "", level: "", crosses: false };
    const some = key => [...new Set(rows.flatMap(r => r[key] || []))].sort((a, b) => a.localeCompare(b, "nb"));
    const choice = (key, label, all, values) => el("label", {}, label, el("select", { "data-pick": key, id: "xp-t" + key }, el("option", { value: "" }, all), values.map(v => el("option", { value: v }, v))));
    const message = el("span", { class: "xnote", role: "status" });
    const COLS = [
      { head: "Navn", value: r => r.name, cell: r => [seeIn(r.id, r.name), r.marks()] },
      { head: "Type", value: r => r.type }, { head: "Departement", value: r => r.ministry.join(", ") }, { head: "Nivå", value: r => r.level },
      { head: "Bygger på eller viser til", number: true, value: r => r.up }, { head: "Står under", number: true, value: r => r.down },
      { head: "Sist endret (i kraft)", value: r => r.changed, cell: r => r.changed ? day(r.changed) : "–" },
      { head: "Kilde", value: r => r.source[1], cell: r => r.outside ? outside(r.source[0], r.source[1]) : el("a", { href: r.source[0] }, r.source[1]) },
    ];
    const address = r => r.outside ? r.source[0] : location.origin + location.pathname + r.source[0];
    const lines = () => [[...COLS.slice(0, 7).map(c => c.head), "Merknad", "Kilde", "Adresse"], ...made.rows().map(r => [r.name, r.type, r.ministry.join(", "), r.level, r.up, r.down, r.changed ? day(r.changed) : "", r.remarks, r.source[1] + (r.type in { Lov: 1, Forskrift: 1 } ? ", " + asOf : ""), address(r)])];
    async function copy() {
      const all = lines();
      try { await navigator.clipboard.writeText(all.map(l => l.map(v => v ?? "").join("\t")).join("\n")); message.textContent = number(all.length - 1) + " rader kopiert"; } catch (e) { message.textContent = "Kopiering ble ikke tillatt her."; }
    }
    function download() {  // made in the browser from the rows the reader has narrowed to; nothing is sent
      const q = v => { v = String(v ?? ""); return /[";\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; }, all = lines();
      const a = el("a", { href: URL.createObjectURL(new Blob(["\ufeff" + all.map(l => l.map(q).join(";")).join("\r\n")], { type: "text/csv;charset=utf-8" })), download: "forvaltningstvilling-utvalg.csv" });
      document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
      message.textContent = number(all.length - 1) + " rader lastet ned";
    }
    const made = dataTable("Alt i pyramiden. Velg en overskrift for å sortere, og et navn for å se det i pyramiden.", COLS, rows, {
      id: "xp-tabell", label: "Avgrens på ord", hint: "F.eks. barnehage", sort: 5, down: true,
      keep: r => (!pick.type || r.type === pick.type) && (!pick.ministry || r.ministry.includes(pick.ministry)) && (!pick.level || r.level === pick.level) && (!pick.crosses || r.crosses),
      extra: [choice("type", "Type", "Alle typer", [...new Set(rows.map(r => r.type))]), choice("ministry", "Departement", "Alle departementer", some("ministry")), choice("level", "Nivå for tjenester", "Alle nivåer", some("level")),
        el("label", { class: "check" }, el("input", { type: "checkbox", id: "xp-tcross", "data-pick": "crosses" }), "Bare forskrifter som krysser departement"),
        el("span", { class: "take" }, el("button", { type: "button", class: "btn", onclick: copy }, "Kopier radene"), el("button", { type: "button", class: "btn", onclick: download }, "Last ned som CSV"), message)] });
    made.addEventListener("change", e => { const t = e.target; if (!t.dataset.pick) return; pick[t.dataset.pick] = t.type === "checkbox" ? t.checked : t.value; message.textContent = ""; made.redraw(); });
    $("table").replaceChildren(made, pyramidView.sources());
  }

  // ---- the view's own elements ------------------------------------------------------------------------------------------
  function drawStrip() {
    const ticks = news.map((x, i) => el("button", { type: "button", "data-news": i }, el("span", { class: "k" }, TYPE[x.t]), x.name, el("small", {}, `i kraft ${day(x.in_force)} · endret ved ${actName(x)}`)));
    $("asof").textContent = strip === "read" ? "fra " + asOf : "";
    $("tick").replaceChildren(strip === "failed" ? el("p", {}, "Vi fikk ikke hentet endringene akkurat nå.") : el("div", {}, ticks, ticks.map(t => { const c = t.cloneNode(true); c.setAttribute("aria-hidden", "true"); c.tabIndex = -1; return c; })));
  }
  function shell() {
    const button = (id, words, cls) => el("button", { type: "button", class: cls, id: "xp-" + id }, words);
    root.replaceChildren(
      el("div", { id: "xp-app" },
        el("div", { class: "news", role: "region", "aria-label": "Siste endringer" }, el("b", {}, "Siste endringer ", el("small", { id: "xp-asof" })), el("div", { class: "tick", id: "xp-tick" }),
          button("hear", "Høringer", "hear"), button("tema", "", "hear"), el("a", { class: "close", href: "#" }, "Lukk Tvillingen")),
        el("section", { id: "xp-pyramid", "aria-labelledby": "xp-title" },
          el("div", { class: "phead" }, el("h1", { id: "xp-title", tabindex: "-1" }, "Lovpyramiden"), el("nav", { class: "pictures", "aria-label": "Velg visning" }, PICTURES.map(([at, words]) => el("a", { href: "#" + at }, words)))),
          el("div", { id: "xp-pbody" }), el("div", { id: "xp-river" }), el("div", { id: "xp-table" }))),
      el("div", { id: "xp-modal" }, el("div", { class: "dlg", role: "dialog", "aria-modal": "true", "aria-labelledby": "xp-mtitle" },
        el("div", { class: "dhead" }, el("h3", { id: "xp-mtitle" }), button("mshow", "Vis i pyramiden", "btn pri"), button("mclose", "Lukk", "btn")), el("div", { id: "xp-mbody" }))));
  }
  // To one item in the pyramid, from the table or the window over a change.
  function go(id) {
    closeModal(); want = id;
    if (root.classList.contains("table") || root.classList.contains("river")) location.hash = "utforsk"; else arrive();
  }
  function arrive() {
    if (want && pyramidView.show(want)) { want = null; return; }
    want = null; $("title").focus({ preventScroll: true });  // the keyboard and a screen reader start at its top
  }
  function bind() {
    root.addEventListener("click", e => {
      const t = e.target.closest("button"); if (!t) return;
      if (t.dataset.go) go(t.dataset.go);
      else if (t.dataset.news) openNews(news[+t.dataset.news]);
    });
    $("mshow").addEventListener("click", () => go(modalFor));
    $("mclose").addEventListener("click", closeModal);
    $("modal").addEventListener("click", e => { if (e.target === $("modal")) closeModal(); });
    root.addEventListener("keydown", e => { if (e.key === "Escape" && $("modal").classList.contains("open")) { e.stopPropagation(); closeModal(); } });
    // Day and night (issue #316): the header's button lies under this view, so the strip has one of its own. It presses the
    // header's, so there is one choice and one place that keeps it.
    {
      const own = $("tema"), main = document.getElementById("tema");
      const say = () => { const dark = theme.dark(); own.textContent = dark ? "☀ Dag" : "☾ Natt"; own.setAttribute("aria-pressed", String(dark)); own.setAttribute("aria-label", dark ? "Dag: bytt til dagvisning" : "Natt: bytt til nattvisning"); };
      own.addEventListener("click", () => { theme.choose(main); say(); });
      say();
    }
    // A change in the strip that has focus is brought wholly into the strip: the browser leaves one that shows a sliver at the edge.
    $("tick").addEventListener("focusin", e => e.target.scrollIntoView({ block: "nearest", inline: "nearest" }));
    $("hear").addEventListener("click", () => { location.hash = "horinger"; });
  }

  function open(picture) {
    const asTable = picture === "tabell", asRiver = picture === "budsjett", kind = asTable ? "table" : asRiver ? "river" : "";
    if (!root) {
      root = el("div", { id: "xp", role: "region", "aria-label": "Tvillingen" });
      document.body.append(root);
      shell(); bind();
      try { localStorage.removeItem("lovgraf-utforsk-1"); } catch (e) { /* what the graph kept in this browser has no use any more */ }
    }
    if (!ready) {
      // A build with no service types has no /explore: the strip is then empty, and the pyramid stands without it.
      const more = strip === "read" ? null : api("/explore").then(read).catch(error => { strip = error && error.failed ? "failed" : "none"; }).then(drawStrip);
      ready = pyramidView.open($("pbody"), more).then(ok => { if (!ok) ready = null; return ok; });
    }
    const opened = root.hidden || !pageTitle, changed = root.dataset.view !== kind;
    if (opened) pageTitle = document.title;
    document.title = (asTable ? "Lovpyramiden som tabell" : asRiver ? "Statsbudsjettet: inntekter og utgifter" : "Lovpyramiden") + " – Forvaltningstvilling Norge";
    root.dataset.view = kind; root.classList.toggle("table", asTable); root.classList.toggle("river", asRiver); $("title").textContent = asRiver ? "Statsbudsjettet" : "Lovpyramiden";
    root.querySelectorAll(".pictures a").forEach((a, i) => { if (i === (asRiver ? 1 : asTable ? 2 : 0)) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
    if (opened) {
      root.hidden = false;
      for (const node of document.body.children) if (node !== root) node.inert = true;  // the page under the view is out of reach until it closes
      document.documentElement.style.overflow = "hidden";
    }
    if (asTable && !tabled) $("table").replaceChildren(el("p", { class: "xnote", role: "status" }, "Henter …"));
    ready.then(ok => {
      if (root.hidden || root.dataset.view !== kind) return;  // the reader has gone on while it was fetched
      if (asTable && ok && !tabled) { table(); tabled = true; }
      else if (asTable && !ok) $("table").replaceChildren(el("p", { class: "error xfail", role: "alert" }, "Det gikk ikke å hente tabellen. ", el("a", { href: "#" }, "Tilbake til forsiden")));
      if (asRiver) { if (ok) budgetRiver.open($("river")); else $("river").replaceChildren(el("p", { class: "error xfail", role: "alert" }, "Det gikk ikke å hente budsjettet. ", el("a", { href: "#" }, "Tilbake til forsiden"))); }
      if (picture && !kind && ok) pyramidView.perspective(picture);
      if (opened || changed || want) arrive();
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
