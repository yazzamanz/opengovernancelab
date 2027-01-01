/* ---- The search finds anything in the portal, from every surface. The owner on 1 January 2027: «jeg vil kunne søke om hva som helst». The table still follows what is
   typed, and a list opens beside the field with what the words fit elsewhere: a section named by its law and number, places, ministries, pages, services, laws, demands,
   forms, solutions, figures, bills, errors and the budget. Each kind stands under its own name, and a press leads to the thing itself. Enter searches the words of every
   section too. All is matched here in the browser, by the table's own rules (finder and ranker), and the words are not sent anywhere. ---- */
const SOKN = { few: 3, far: 2, cols: 3, text: 20, wait: 180 },
  /* A surface whose rows are searched: [the kind, the surface, how a row is told in few words, which rows, which of them come first, other words a row is found by] */
  SOKS = [
    ["Tjenester", "tjenester", (r) => [r.area, r.giver]],
    ["Lover og forskrifter", "lover", (r) => [r.kind ? "Forskrift" : "Lov", r.dep >= 0 ? depName(r.dep) : ""], null, (r) => (isAmend(r.i) ? 2 : 0) + r.kind],
    ["Krav fra staten", "krav", (r) => [r.law || r.by, r.area3], null, (r) => [0, 3, 4, 1, 2].indexOf(r.kind)], // those told in words before those that are only a law and a number
    ["Skjemaer", "skjemaer", (r) => [r.owner], null, null, (r) => r.owner],
    ["Løsninger", "losninger", (r) => [r.by]],
    ["Veiledere og rundskriv", "tvillingen", (r) => [r.dep >= 0 ? depName(r.dep) : ""], (r) => r.kind === 2],
    ["Forslag i Stortinget", "stortinget", (r) => [r.ref, r.komite]],
    ["Mulige feil i reglene", "feil", (r) => [r.wrong], null, null, (r) => r.wrong],
    ["Yrker i det offentlige", "administrasjon", () => []],
  ];
let sokAt = -1, // the line the arrow keys stand on
  sokTurn = 0,
  sokWait = 0,
  sokText = null, // the sections that hold the words: {q, n, rows}, or {q, wait} while they are fetched
  sokLand = null; // the figures of the whole country, fetched at the first search
const sokP = () => {
    let p = $("sok");
    if (p) return p;
    p = el(
      "div",
      { id: "sok", popover: "manual" },
      el("div", { id: "sokl", role: "listbox", "aria-label": "Treff i alt" }),
      el("p", { id: "sokf", class: "soft", "aria-hidden": "true" }),
    );
    // The field keeps the focus while a line is pressed
    p.addEventListener("pointerdown", (e) => e.pointerType !== "touch" && e.target.closest("[role=option]") && e.preventDefault());
    document.body.append(p, el("p", { id: "soks", role: "status" }));
    document.addEventListener("pointerdown", (e) => sokOpen() && !p.contains(e.target) && e.target !== $("q") && sokShut());
    addEventListener("hashchange", sokShut);
    addEventListener("resize", () => sokOpen() && sokPlace());
    addEventListener("scroll", (e) => sokOpen() && !p.contains(e.target) && sokPlace(), true);
    return p;
  },
  sokOpen = () => !!$("sok")?.matches(":popover-open"),
  sokShut = () => {
    sokTurn++;
    clearTimeout(sokWait);
    if (!sokOpen()) return;
    $("sok").hidePopover();
    $("soks").textContent = "";
    sokMark(-1);
    $("q")?.setAttribute("aria-expanded", "false");
  },
  sokLines = () => [...$("sokl").querySelectorAll("[role=option]")];
function sokMark(n) {
  const L = sokLines();
  sokAt = n;
  L.forEach((o, i) => o.setAttribute("aria-selected", String(i === n)));
  if (n < 0) return $("q")?.removeAttribute("aria-activedescendant");
  $("q")?.setAttribute("aria-activedescendant", L[n].id);
  L[n].scrollIntoView({ block: "nearest" });
}
/* Under the field, or over it where there is more room: on a PC the table stands low on the page */
function sokPlace() {
  const q = $("q"),
    p = $("sok");
  if (!q?.isConnected || !q.getClientRects().length) return sokShut();
  const r = q.getBoundingClientRect(),
    down = innerHeight - r.bottom - 14,
    up = r.top - 14,
    below = down >= Math.min(360, up) || innerWidth < 761,
    w = Math.min(innerWidth < 761 ? innerWidth - 16 : 560, innerWidth - 16);
  p.style.width = w + "px";
  p.style.left = clamp(r.left, 8, innerWidth - w - 8) + "px";
  p.style.maxHeight = Math.max(160, Math.min(620, below ? down : up)) + "px";
  p.style.top = below ? r.bottom + 6 + "px" : "auto";
  p.style.bottom = below ? "auto" : innerHeight - r.top + 6 + "px";
}
/* To a surface, and on when it is drawn. Some are fetched first. */
async function sokTo(id) {
  if (A.id === id) return true;
  location.hash = id;
  for (let n = 0; n < 100 && A.id !== id; n++) await new Promise((r) => setTimeout(r, 80));
  await new Promise((r) => setTimeout(r, 60));
  return A.id === id;
}
/* The rows of a table that hold the words, with no filter that hides them */
async function sokAll(id, q, kinds) {
  if (!(await sokTo(id))) return;
  clearAll();
  S.q = q;
  if (kinds) S.kinds = new Set(kinds);
  bar();
  apply();
  $("tab").scrollIntoView({ block: "nearest" });
}
/* One row of a surface: in its own window where it has one, else chosen in its table */
const sokRow = (id, r) => () => {
  const s = specOf(r);
  return s.t === "row" ? toSurf(id, r) : bigWin(s);
};
/* A section named by its law and its number: «barnehageloven § 8», «pbl 29-5», «§ 8 i barnehageloven» */
function sokCite(q) {
  const m =
      /^(?:§+|paragraf(?:en)?)\s*(\d+(?:\s*-\s*\d+)?(?:\s?[a-hj-zæøå](?!\p{L}))?)\s+(?:i\s+|av\s+)?(.{2,})$/iu.exec(q) ||
      ((x) => x && [x[0], x[2], x[1]])(/^(.*?[\p{L})])[\s,]*(?:§+|paragraf(?:en)?)?\s*(\d+(?:\s*-\s*\d+)?(?:\s?[a-zæøå])?)$/iu.exec(q)),
    name = m && m[2].replace(/[\s,]*(?:§+|paragraf(?:en)?)?\s*$/iu, "").trim();
  if (!name || name.length < 2) return null;
  const rank = ranker(name),
    has = finder(name),
    L = surf("lover").rows.filter((r) => has(r) && rank(r) < 2 && !isAmend(r.i));
  L.sort((a, b) => rank(a) - rank(b) || a.kind - b.kind || b.size - a.size);
  return L.length ? { no: m[1].toLowerCase().replace(/\s+/g, ""), docs: L.slice(0, 3) } : null;
}
async function sokSection(c) {
  const out2 = [];
  for (const r of c.docs) {
    const k = WK(0, DATA.docs[r.i]),
      L = await lawFile(k).catch(() => null),
      s = L?.s.find((x) => String(x[0] ?? "").toLowerCase().replace(/\s+/g, "") === c.no);
    if (s) out2.push({ w: r.name + " " + parN(s[0]), sub: [noOf(s)[0], s[5] ? "Opphevet" : ""], nb: 1, go: () => bigWin({ t: "law", k, at: s[3] }) });
  }
  return out2;
}
/* The pages themselves: every surface in the menu, the questions on them, the tools, and what stands about the project */
function sokPages() {
  const L = [];
  for (const [area, ids] of NAV)
    for (const id of ids) {
      if (!surf(id) && ![EASY, LAND, "borgerreisen", "forbedring", "prototyper"].includes(id)) continue;
      if (id.startsWith("alt-")) continue;
      L.push({ w: PART[id] || surf(id)?.name || id, more: surf(id)?.title || "", sub: [area], go: () => sokTo(id) });
      if (id !== "min")
        for (const q of QS[id] || [])
          L.push({
            w: q.t,
            more: q.n,
            sub: [PART[id] || area],
            go: async () => {
              if (A.id === id) return useQ(q);
              (store.qs ||= {})[id] = q.id;
              delete store.s[id];
              await sokTo(id);
            },
          });
    }
  for (const [k, [at, w]] of Object.entries(TOOL))
    L.push({ w, more: k, sub: ["Verktøy"], href: old(at + (store.lock && (k === "kommunesak" || k === "motet") ? "/" + store.lock : "")) });
  L.push(
    { w: "Om prosjektet", more: "kontakt kilder hvem står bak åpen kildekode", sub: ["Om siden"], go: () => omOpen() },
    { w: "Personvern", more: "informasjonskapsler cookies sletting lagring", sub: ["Om siden"], go: () => omOpen("personvern") },
    { w: "Meld fra om feil eller forslag", more: "tilbakemelding kontakt si fra", sub: ["Om siden"], go: () => feedback() },
  );
  return L;
}
/* ranker, and two steps more: the service an everyday word stands for (lege is Fastlegeordning, portal/words.js) comes early, and a name where the words only stand inside others («lege» in «delegering») comes after one where a word begins so */
function sokRank(q) {
  const rank = ranker(q),
    W2 = q.toLowerCase().split(/\s+/).filter(Boolean),
    said = W2.length === 1 ? (lineOf(W2[0])?.[1] || []) : [];
  return (r) => {
    const n = rank(r),
      name = (r.name || "").toLowerCase();
    if (n && r.giver && said.some((s) => name.startsWith(s))) return 0.5;
    if (n !== 1) return n;
    const words = name.split(/[^\p{L}\p{N}]+/u);
    return W2.every((w) => words.some((x) => x.startsWith(w))) ? 1 : 1.5;
  };
}
/* Names that are no rows of a table, by the same two rules: every word has to be there, and the nearest comes first */
function sokIn(L, q) {
  const has = finder(q),
    rank = sokRank(q);
  return L.map((x) => ({ ...x, r: { name: x.w, nb: x.more } }))
    .filter((x) => has(x.r))
    .map((x) => ({ ...x, near: rank(x.r) }))
    .sort((a, b) => a.near - b.near);
}
/* A search that names a kommune by how it begins finds it from the second letter here, for a line in a list is in nobody's way */
function sokPlaces(q) {
  const w = bare(q).trim(),
    K = DATA.kom.rows,
    L = placesIn(q).map((x) => x.code || "f:" + x.fylke),
    more = w.length < 2 ? [] : K.filter((r) => placeNames(r[1]).some((n) => n.startsWith(w))).sort((a, b) => b[3] - a[3]);
  for (const r of more) if (!L.includes(r[0])) L.push(r[0]);
  const places2 = L.map((c) =>
      c.startsWith("f:")
        ? { w: c.slice(2), sub: ["Kommunene i fylket"], near: 0, go: () => toFylke(c.slice(2)) }
        : ((r) => ({ w: r[1], sub: ["Kommune", r[2]], near: placeNames(r[1]).includes(w) || r[0] === w ? 0 : 1, go: () => lockTo(c) }))(K.find((r) => r[0] === c)),
    ),
    towns = sokIn(
      surf("kommune")
        .rows.filter((r) => r.level === "b")
        .map((r) => ({ w: r.name, sub: ["Bydel", r.fylke], go: () => toSurf("kommune", r) })),
      q,
    );
  return [...places2, ...towns];
}
/* Everything the words fit, as groups: {h: the kind, ai: who wrote it, rows, n: how many there are, all: the way to all of them} */
function sokFind(q) {
  const has = finder(q),
    rank = sokRank(q),
    G = [],
    put = (h, L, x = {}) => L.length && G.push({ h, n: L.length, near: Math.min(...L.map((r) => r.near ?? 2)), rows: L, ...x });
  put("Steder", sokPlaces(q));
  put("Departementer", sokIn(surf("departement").rows.map((r) => ({ w: r.name, sub: ["Budsjett, lover og tjenester"], go: () => sokTo(r.to) })), q));
  put("Sider og verktøy", sokIn(sokPages(), q));
  for (const [h, id, say2, only, first, more] of SOKS) {
    const u = surf(id);
    if (!u) continue;
    // A form is also met by the word its register uses (mva is merverdiavgift): a list by AI, which the page names (portal/words.js)
    const form = id === "skjemaer" ? formWords(q) : null,
      also = form && finder(form.text),
      met = (r) => has(r) || also?.(r) || (more && has({ name: r.name, nb: more(r) })),
      L = u.rows.filter((r) => (!only || only(r)) && met(r)).map((r) => ({ r, near: rank(r), first: first ? first(r) : 0 }));
    L.sort((a, b) => a.near - b.near || a.first - b.first || (b.r.size || 0) - (a.r.size || 0) || a.r.name.localeCompare(b.r.name, "nb"));
    put(
      h,
      L.map(({ r, near }) => ({
        w: r.name,
        near,
        nb: id === "lover",
        sub: say2(r),
        ai: id === "losninger" && r.ai && !/\b(KI|AI)\b/.test(r.by || "") ? "Laget av KI" : "",
        go: sokRow(id, r),
      })),
      {
        ai: ["tjenester", "krav", "feil"].includes(id) ? u.mark : null, // the rows themselves are AI's there; a solution made by AI says so in its own line
        // Only where the table's own search finds the same rows
        all: id === "stortinget" || L.some(({ r }) => !has(r)) ? null : () => sokAll(id, q, id === "tvillingen" ? [2] : null),
        where: PART[id] || u.name,
        note: form && L.some(({ r }) => !has(r)) ? formWordsSaid(form) : "",
      },
    );
  }
  put("Tall om kommunene", sokIn(KS.measures.map((m) => ({ w: m.name, more: m.short, sub: [m.src?.[0]], go: async () => (await sokTo("kommune")) && anaSet(m.id, "rad") })), q));
  if (sokLand)
    put("Tall om landet", sokIn(sokLand.map((f) => ({ w: f.name, sub: ["SSB, tabell " + f.table], go: async () => (await sokTo(LAND)) && lOpen(LDT.f.find((x) => x.id === f.id)) })), q));
  if (EVF && hasJourney())
    put(
      "Livshendelser",
      sokIn(
        // An event without Digdir behind it was chosen by AI, and says so in its own line (chosenBy in liv.js)
        EVF.e.map((e) => ({ w: e.w, more: [e.k, ...(e.b || [])].join(" "), sub: ["Borgerreisen"], ai: e.d ? "" : "Valgt av KI (" + OPUS + ", " + LDAY + "). Ikke validert", go: () => sokLife(e.id) })),
        q,
      ),
    );
  put(
    "Statsbudsjettet",
    sokIn(
      U.filter((u) => u.dept).flatMap((u) => u.rows.filter((r) => r.chap).map((r) => ({ w: r.name, more: r.no, sub: ["Kapittel " + r.no, u.name], go: () => toSurf(u.id, r) }))),
      q,
    ),
  );
  if (surf("simnorge")) put("SIM Norge", sokIn(surf("simnorge").rows.map((r) => ({ w: r.name, sub: [r.g], go: () => sokTo("simnorge") })), q));
  // A column this table can show
  const on = new Set(shownCols());
  put(
    "Kolonner i denne tabellen",
    sokIn([...new Map(A.cols.map((c, i) => [c.h, i])).entries()].filter(([, i]) => !on.has(i)).map(([h, i]) => ({ w: h, sub: ["Legg til i tabellen"], go: () => sokCol(i) })), q),
    { few: SOKN.cols },
  );
  // The kinds whose names the words fit come before those where they only stand somewhere in the row
  return G.map((g, i) => ({ ...g, i })).sort((a, b) => a.near - b.near || a.i - b.i);
}
/* A life event, in the picture of Borgerreisen. Its rooms are built when it is drawn the first time, as protoGo in losninger.js knows. */
async function sokLife(id) {
  if (!(await sokTo("borgerreisen"))) return;
  for (let n = 0; n < 60 && !$("rpro"); n++) await new Promise((r) => setTimeout(r, 100));
  const i = $("rpro") ? LIV.findIndex((e) => e.at === id) : -1;
  if (i >= 0) lifeGo("h" + i);
}
/* A question in whole words («hvem må rydde snø») fits no name. Then the words that only make it a question are left out, and last one word
   stands alone: the longest that a name begins with, or else the longest that finds something. The list says which words it shows. */
const SOKSMALL = new Set("hva hvem hvor hvordan hvorfor hvilke hvilken hvilket når er har kan må skal vil får gjør jeg du vi man de meg oss min mitt mine og eller i på om for til av fra med en et den det som ikke finnes what who where how why which when is are can must do does i my the a an and or in on of to for from with".split(" ")),
  sokCore = (q) => q.split(/\s+/).filter((w) => !SOKSMALL.has(w.toLowerCase().replace(/[?.,!]/g, ""))).map((w) => w.replace(/[?.,!]+$/, "")).join(" ");
function sokBest(q) {
  const core = sokCore(q);
  for (const x of new Set([q, core])) {
    const G = x ? sokFind(x) : [];
    if (G.length) return { x, G };
  }
  let far = null; // «rydde» stands only inside «utrydde»; «snø» begins a name
  for (const x of core.split(" ").filter((w) => w.length > 2).sort((a, b) => b.length - a.length)) {
    const G = sokFind(x);
    if (G.length && G[0].near <= 1) return { x, G };
    if (G.length) far ??= { x, G };
  }
  return far || { x: q, G: [] };
}
function sokCol(i) {
  const L = shownCols();
  S.cols.add(i);
  S.ord = [i, ...L];
  S.q = "";
  bar();
  narrow();
  keep();
  $("rows").scrollLeft = 0;
  $("tab").scrollIntoView({ block: "nearest" });
}
/* ---- The words of every section. The build has an index of them (data/search/, docs/contract/CONTRACT.md): a file for the first letters of a word says in which sections it
   stands. It is fetched when the reader asks for it, for it is large. A word of four letters or more is also met where a longer word begins so. ---- */
async function sokSections(q) {
  const I = await getF("../data/search/index.json"),
    key = (w, n) => ((k) => (/^[a-z0-9æøå]+$/.test(k) ? k : "_"))(w.slice(0, n)),
    asked = [...new Set((sokCore(q) || q).toLowerCase().match(/[\p{L}\p{N}_]+/gu) || [])],
    words = asked.filter((w) => w.length > 1 && !I.too_common.includes(w));
  let hit = null;
  for (const w of words) {
    const two = key(w, 2),
      name = I.files[two] !== null ? I.files[two] : w.length > 2 && key(w, 3) !== "_" ? I.files[key(w, 3)] : I.files[two + "_"],
      F = name ? await getF("../data/search/" + name) : {},
      at = new Set();
    for (const [x, L] of Object.entries(F))
      if (x === w || (w.length > 3 && x.startsWith(w))) {
        let n = 0;
        for (const s of L) at.add((n += s));
      }
    hit = hit ? new Set([...hit].filter((n) => at.has(n))) : at;
  }
  const N = [...(hit || [])],
    per = I.sections_per_file,
    parts = [...new Set(N.map((n) => Math.floor(n / per)))],
    docs = await getF("../data/documents.json"),
    P2 = new Map(await Promise.all(parts.map(async (k) => [k, await getF("../data/search/s-" + k + ".json")])));
  const rows = N.map((n) => {
    const [id, d, no, title] = P2.get(Math.floor(n / per))[n % per],
      D = docs[d],
      t = (title || "").toLowerCase(),
      name = (D[4] || D[3] || "").toLowerCase();
    return { id, D, no, title, s: words.reduce((m, w) => m + (t.includes(w) ? 2 : 0) + (name.includes(w) ? 1 : 0), 0) + (D[1] === "law" ? 1 : 0) + (D[9] === "in_force" ? 1 : 0) };
  });
  // How many sections of each law or regulation hold the words: the law the words are about has the most, and stands before the others that are as near (issue #1614)
  const laws = new Map();
  for (const r of rows) {
    r.i = docOf((r.D[1] === "law" ? "l" : "f") + r.D[2]);
    laws.set(r.i ?? r.D, (laws.get(r.i ?? r.D) || 0) + 1);
  }
  rows.sort((a, b) => b.s - a.s || laws.get(b.i ?? b.D) - laws.get(a.i ?? a.D) || b.D[2].localeCompare(a.D[2]));
  return { q, laws, n: N.length, left: asked.filter((w) => !words.includes(w)), rows: rows.slice(0, SOKN.text) };
}
/* What is found goes in the list under the field, and into the table where that has the laws. Asked for from the table, the list stays closed. */
async function sokDeep(q, quiet) {
  if (sokText?.q === q && !sokText.lost) return;
  sokText = { q, wait: 1 };
  quiet ? narrow() : sokDraw(q);
  let got;
  try {
    got = await sokSections(q);
  } catch (e) {
    console.error(e);
    got = { q, lost: 1 };
  }
  if (sokText?.q !== q) return;
  sokText = got;
  if (S.q === q && hasLaws()) narrow();
  if (sokOpen() && $("q").value.trim() === q) {
    sokDraw(q);
    $("sokl").querySelector("[data-g=text]")?.scrollIntoView({ block: "start" });
  }
}
const sokTextRows = (t) =>
  t.rows.map((r) => {
    const k = (r.D[1] === "law" ? "l" : "f") + r.D[2],
      at = r.id.split(":").slice(2).join(":"),
      name = docOf(k) == null ? r.D[4] || r.D[3] : DATA.docs[docOf(k)][0];
    return {
      w: name.length > 60 ? (parN(r.no) || "Uten nummer") + " i " + name : name + " " + (parN(r.no) || ""), // the number is never cut off
      sub: [r.title === "§ " + r.no ? "" : r.title],
      nb: 1,
      ...(docOf(k) == null ? { href: old("section/" + encodeURIComponent(r.id)) } : { go: () => bigWin({ t: "law", k, at }) }),
    };
  });
/* ---- The list ---- */
/* What was typed stands in bold, so that the eye finds why the line is there */
function sokBold(name, q) {
  const W2 = q.split(/\s+/).filter((w) => /[\p{L}\p{N}]/u.test(w)).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  if (!W2.length) return [name];
  return name.split(new RegExp("(" + W2.sort((a, b) => b.length - a.length).join("|") + ")", "iu")).map((t, i) => (i % 2 ? el("b", {}, t) : t));
}
function sokDraw(q) {
  const p = sokP(),
    few = SOKN.few,
    was = sokAt >= 0 ? sokLines()[sokAt]?.dataset.k : null,
    line = (x, g) => {
      const at = { role: "option", "aria-selected": "false", "data-k": g + "|" + x.w + "|" + (x.sub || []).join(), class: x.all ? "all" : "", ...(x.href ? { href: x.href, target: "_blank", rel: "noopener", tabindex: "-1" } : {}) },
        in2 = [el("span", { class: "sw", lang: x.nb && EN ? "nb" : null }, x.all ? x.w : sokBold(x.w, words)),
        x.sub?.some(Boolean) ? el("small", {}, x.sub.filter(Boolean).join(" · ")) : null,
        x.ai ? el("small", { class: "ai" }, x.ai) : null], // never cut short
        o = x.href ? el("a", at, in2) : el("div", at, in2);
      o.addEventListener("click", () => sokGo(x, q));
      return o;
    },
    group = (h, L, x = {}) => {
      const id = "sokh" + group.n++;
      return el(
        "div",
        { role: "group", "aria-labelledby": id, "data-g": x.g || null },
        el("div", { class: "sh", role: "presentation", id }, el("b", {}, h), x.ai ? el("small", {}, kiWords(x.ai[2], x.ai[3])) : null),
        x.note ? el("p", { class: "soft" }, x.note) : null,
        L,
      );
    },
    out2 = [];
  let words = q; // what the lines are found by
  group.n = 0;
  const c = sokDraw.cite;
  if (c?.q === q && c.rows.length) out2.push(group("Gå rett til", c.rows.map((x) => line(x, "cite"))));
  let n = 0;
  const found2 = sokDraw.q === q && sokDraw.found ? sokDraw.found : (sokDraw.found = sokBest(q));
  words = found2.x;
  // A section is named, and it stands above. Then hits on half of the name, and laws that only have its number in their date, are not what was asked for.
  const cited = c?.q === q && c.rows.length > 0,
    G2 = cited && words !== q ? [] : found2.G;
  if (words !== q && !cited) out2.push(el("p", { class: "soft" }, "Ingen navn har alle ordene. Her er treffene på «" + words + "»."));
  for (const g of G2) {
    if (cited && g.near > 1 && g.h === "Lover og forskrifter") continue;
    const L = g.rows.slice(0, g.near > 1 ? SOKN.far : g.few || few).map((x) => line(x, g.h));
    n += g.n;
    if (g.all && g.n > L.length) L.push(line({ all: 1, w: "Vis alle " + nf(g.n) + " under " + asShown(g.where), go: g.all }, g.h));
    else if (g.n > L.length) {
      const rest = g.rows.slice(L.length, 60);
      L.push(line({ all: 1, stay: 1, w: "Vis " + nf(rest.length) + " til", go: () => ((g.few = 60), (g.near = 0), sokDraw(q)) }, g.h));
    }
    out2.push(group(g.h, L, g));
  }
  sokDraw.q = q;
  const t = sokText?.q === q ? sokText : null;
  if (t?.rows?.length)
    out2.push(
      group(
        "Paragrafer med ordene i teksten",
        [...sokTextRows(t).map((x) => line(x, "text")), t.n > t.rows.length && !EN ? line({ all: 1, w: "Vis flere av de " + nf(t.n) + " paragrafene", href: old("search/alt/" + encodeURIComponent(q)) }, "text") : null].filter(Boolean),
        { g: "text" },
      ),
    );
  else if (t)
    out2.push(
      el("p", { class: "soft", "data-g": "text" }, t.wait ? "Søker i teksten til lovene og forskriftene …" : t.lost ? "Vi fikk ikke søkt i teksten. Prøv igjen." : "Ingen paragrafer har alle ordene i teksten."),
    );
  if (!t || t.lost) out2.push(el("div", { role: "group", "aria-label": "Søk" }, line({ all: 1, stay: 1, w: "Søk i teksten til alle lover og forskrifter", go: () => sokDeep(q) }, "deep")));
  if (!n && !(c?.q === q && c.rows.length) && !t?.rows?.length) out2.unshift(el("p", { class: "soft" }, "Ingen navn passer med «" + q + "»."));
  const made = el("div", {}, out2);
  made.querySelectorAll("[role=option]").forEach((o, i) => (o.id = "soko" + i));
  // A list that is the same is left as it stands, so that a line is not taken away under a finger
  if (sokDraw.text !== made.textContent || sokDraw.for !== q) {
    sokDraw.text = made.textContent;
    sokDraw.for = q;
    $("sokl").replaceChildren(...made.childNodes);
  } else sokLines().forEach((o) => o.setAttribute("aria-selected", "false"));
  const L = sokLines();
  $("sokf").textContent = innerWidth < 761 ? (t && !t.lost ? "" : "Trykk Enter for å søke også i teksten til lovene.") : "Piltastene velger. Enter søker også i teksten til lovene. Esc lukker.";
  if (!sokOpen()) p.showPopover();
  sokPlace();
  $("q").setAttribute("aria-expanded", "true");
  sokMark(was == null ? -1 : L.findIndex((o) => o.dataset.k === was));
  $("soks").textContent = nf(n + (t?.n || 0)) + " treff. Bruk piltastene.";
}
function sokGo(x, q) {
  if (x.stay) return void x.go();
  sokShut();
  if (innerWidth < 761) $("q")?.blur(); // the keyboard goes away, so that the page is seen
  if (x.href) return;
  // A table the words left empty is filled again, so that the reader does not come back to nothing
  if (!x.all && S.q === q && !vis.length) {
    S.q = "";
    bar();
    narrow();
  }
  Promise.resolve(x.go()).catch((e) => {
    console.error(e);
    toast("Siden kom ikke fram. Prøv igjen.");
  });
}
async function sokLook(q) {
  const me = ++sokTurn,
    now = () => me === sokTurn && document.activeElement === $("q");
  if (q.length < 2) return sokShut();
  if (!sokLand && surf("tvillingen") && !sokLook.land) {
    sokLook.land = 1;
    getF("landet.json").then(
      (d) => {
        sokLand = d.f;
        sokDraw.q = null;
        if (sokOpen()) sokDraw($("q").value.trim());
      },
      () => {},
    );
  }
  if (!now()) return;
  // Whole titles and abbreviations (pbl) come in a file of their own, asked for by the first search: then the list is made once more
  const late = !TITLES.of;
  sokDraw.q = null;
  sokDraw(q);
  for (let n = 0; late && !TITLES.of && n < 40 && me === sokTurn; n++) await new Promise((r) => setTimeout(r, 150));
  if (late && TITLES.of && now() && sokOpen()) {
    sokDraw.q = null;
    sokDraw(q);
  }
  const c = now() && sokCite(q);
  if (!c) return;
  const rows = await sokSection(c);
  sokDraw.cite = { q, rows };
  if (now() && rows.length) sokDraw(q);
}
/* The field above the table. It is made anew with the row it stands in, so this is put on each time. */
function sokOn(f) {
  sokP();
  for (const [k, v] of Object.entries({ role: "combobox", "aria-expanded": "false", "aria-controls": "sokl", "aria-autocomplete": "list", "aria-haspopup": "listbox", autocomplete: "off" })) f.setAttribute(k, v);
  f.addEventListener("input", () => {
    clearTimeout(sokWait);
    sokTurn++;
    sokMark(-1);
    const q = f.value.trim();
    if (q.length < 2) return sokShut();
    sokWait = setTimeout(() => sokLook(q), SOKN.wait);
  });
  f.addEventListener("click", () => !sokOpen() && f.value.trim().length > 1 && sokLook(f.value.trim()));
  f.addEventListener("blur", () => setTimeout(() => sokOpen() && !$("sok").contains(document.activeElement) && document.activeElement !== $("q") && innerWidth > 760 && sokShut(), 0));
  f.addEventListener("keydown", (e) => {
    if (e.isComposing) return;
    const q = f.value.trim(),
      last = sokOpen() ? sokLines().length - 1 : -1;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      if (q.length < 2) return;
      e.preventDefault();
      if (!sokOpen()) return void sokLook(q);
      sokMark(e.key === "ArrowDown" ? (sokAt >= last ? -1 : sokAt + 1) : sokAt < 0 ? last : sokAt - 1); // past the ends one is back in the field
    } else if (e.key === "Enter" && q.length > 1) {
      e.preventDefault();
      if (sokOpen() && sokAt >= 0) return sokLines()[sokAt].click();
      clearTimeout(sokWait);
      if (!sokOpen()) sokLook(q);
      sokDeep(q);
    } else if (e.key === "Escape" && sokOpen()) {
      e.preventDefault(); // the first press closes the list, the next empties the field
      sokShut();
    }
  });
}
/* Ctrl+K, or Cmd+K on a Mac, goes to the search, as on the portal's other pages */
addEventListener("keydown", (e) => {
  if (!(e.ctrlKey || e.metaKey) || e.shiftKey || e.altKey || e.key.toLowerCase() !== "k" || !A || document.querySelector("dialog[open]")) return;
  e.preventDefault();
  toSearch().then(() => $("q")?.select());
});
