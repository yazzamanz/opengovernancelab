// ---- the laboratory for a whole field, on the page: several laws and regulations beside each other, and one try that changes them together -----
// The address names the laws: #lab/felt/<document id>+<document id>. The way through it: see where the laws are written nearly alike with different numbers,
// take the sections in, write one change over all of them, see what is left behind, and let your own AI answer for the whole field in one paste.
// All the reckoning is labModel's and labFieldModel's. What the reader writes is kept in this browser alone ("lovgraf.labfelt.").
const labField = (() => {
  const M = labModel, F = labFieldModel, KEPT_AS = "labfelt.", MOST_LAWS = 12, MOST_TRIES = 6, SHOWN = 8;
  // The first field to try. An AI model picked the six; the page says so where it offers them.
  const EXAMPLE = { title: "Reglene om alkohol", what: "alkoholloven, serveringsloven, særavgiftsloven og tre forskrifter", docs: ["law:1989-06-02-27", "law:1997-06-13-55", "forskrift:2005-06-08-538", "forskrift:2005-06-08-539", "law:2026-06-19-41", "forskrift:2026-11-30-2613"], by: "Claude Opus 5.6", on: "2026-12-26" };
  const picker = () => "KI (" + EXAMPLE.by + ", " + day(EXAMPLE.on) + ")";
  const hashOf = docs => "lab/felt/" + enc(docs.join("+"));

  // ---- what the reader has kept -----------------------------------------------------------------------------------------------------
  const good = k => k && k.v === 1 && Array.isArray(k.sections) && Array.isArray(k.ai) && Array.isArray(k.ideas) && Array.isArray(k.tries) && k.tries.length > 0 && k.tries.every(t => t && typeof t.name === "string" && t.parts && Object.values(t.parts).every(p => p && Array.isArray(p.base) && Array.isArray(p.rows) && p.rows.every(r => r && typeof r.words === "string")));
  const readKept = docs => { try { const k = JSON.parse(keep.get(KEPT_AS + docs.join("+")) || "null"); return good(k) ? { ...k, now: Math.min(Math.max(0, k.now | 0), k.tries.length - 1) } : null; } catch (error) { return null; } };
  const keptFields = () => { try { return Object.keys(localStorage).filter(k => k.startsWith("lovgraf." + KEPT_AS)).map(k => k.slice(("lovgraf." + KEPT_AS).length).split("+")).map(docs => ({ docs, kept: readKept(docs) })).filter(k => k.kept && k.kept.sections.length); } catch (error) { return []; } };
  const freshTry = name => ({ name, goal: "", parts: {} }), freshState = () => ({ v: 1, now: 0, sections: [], ai: [], ideas: [], tries: [freshTry("Forsøk 1")] });

  const example = () => el("p", {}, link(hashOf(EXAMPLE.docs), EXAMPLE.title), ": " + EXAMPLE.what + ". " + picker() + " har valgt dem ut. ", notReviewed());
  // The way in from Lovlab's first page.
  const wayIn = () => { const mine = keptFields();
    return el("section", { class: "group" }, el("h2", { class: "small" }, "Eller se på flere lover samtidig"), el("p", {}, "Finn regler som er skrevet nesten likt, med ulike tall, og prøv én samlet endring."), example(), el("p", {}, link("lab/felt", "Velg lovene selv")),
      mine.length ? [el("h3", {}, "Det du har begynt på"), el("ul", { class: "list" }, mine.map(k => el("li", {}, link(hashOf(k.docs), k.kept.title || k.docs.join(", ")), " (" + number(k.kept.tries.length) + " forsøk)")))] : null); };

  // Finds a law or regulation by its name. `take` gets the one the reader chooses.
  function lawSearch(taken, take) {
    const { press } = labBench, input = el("input", { type: "search", id: "felt-lov", autocomplete: "off", placeholder: "For eksempel tobakk" }), count = el("p", { role: "status", class: "soft" }), hits = el("ul", { class: "list" });
    let turn = 0, timer = null;
    const look = async () => {
      const mine = ++turn, q = input.value.trim(); hits.replaceChildren(); count.textContent = "";
      if (q.length < 3) return;
      let got; try { got = (await api("/search", { in: "document", q: q + "*", limit: 8 })).data; } catch (error) { if (mine === turn) count.textContent = "Vi fikk ikke søkt akkurat nå. Prøv igjen."; return; }
      if (mine !== turn) return;
      const rows = got.filter(r => !taken.includes(r.id)); count.textContent = rows.length ? number(rows.length) + " treff" : "Ingen nye treff. Prøv et annet ord fra navnet.";
      hits.replaceChildren(...rows.map(r => el("li", {}, press("Legg til", () => take(r.id), { "aria-label": "Legg til " + docName(r.title, r.short_title) }), " ", docName(r.title, r.short_title))));
    };
    input.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(look, 250); });
    return el("div", { class: "not-in-note" }, el("p", {}, el("label", { for: "felt-lov" }, "Legg til en lov eller forskrift"), " ", input), count, hits);
  }

  // Every section of the laws, with its text. A law that is not in the data is named, and the rest is shown.
  async function readLaws(docs) {
    const read = await Promise.all(docs.map(async id => {
      const [head, listed] = await Promise.all([api("/documents/" + enc(id)).catch(notThere), all("/documents/" + enc(id) + "/sections").catch(notThere)]);
      if (!head || !listed) return { id, missing: true };
      const bodies = await Promise.all(listed.data.map(s => api("/sections/" + enc(s.id)))), d = head.data, name = docName(d.title, d.short_title), named = F.lawName(id, name);
      return { id, name, body: head, formal: named.formal, noNumber: named.dated && !named.numbered,
        sections: bodies.map(b => b.data).filter(s => s.text).map(s => ({ id: s.id, document: { id }, text: s.text, ledd: s.ledd, own: s, title: s.title, name: name + " " + sectionName(s.number), short: sectionName(s.number) })) };
    }));
    return { laws: read.filter(r => !r.missing), missing: read.filter(r => r.missing).map(r => r.id) };
  }

  async function open(asked) {
    const movedOn = pageWatch();
    const docs = [...new Set(String(asked || "").split("+").filter(id => /^(law|forskrift):[\w-]+$/.test(id)))].slice(0, MOST_LAWS);
    visit("Lab: flere lover");
    const top = [trailBar(), el("p", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast")), el("p", { class: "crumbs" }, link("lab", "Lovlab"), docs.length ? [" › ", link("lab/felt", "Flere lover")] : "")];
    if (!docs.length) {
      show(top, el("h1", { class: "small" }, "Se på flere lover samtidig"), el("p", { class: "lead" }, "Lovlab viser hvor to lover er skrevet nesten likt, med ulike tall, og lar deg prøve én samlet endring."),
        el("section", { class: "group" }, el("h2", { class: "small" }, "Start med et eksempel"), example()), el("section", { class: "group" }, el("h2", { class: "small" }, "Eller velg selv"), lawSearch([], id => { location.hash = hashOf([id]); })));
      foot(null); return;
    }
    const { laws, missing } = await readLaws(docs);
    if (movedOn()) return;
    const page = bench(docs, laws);
    show(top, el("h1", { class: "small" }, "Lovlab: " + (laws.length === 1 ? laws[0].name : number(laws.length) + " lover og forskrifter samtidig")),
      missing.length ? el("p", { class: "error" }, "Vi fant ikke dette i dataene, så det er ikke med: " + missing.join(", ") + ".") : null, page.node,
      el("p", { class: "soft" }, "Ikke med: lokale forskrifter, forarbeider og statistikk om hvordan reglene virker."), laws.length ? caveats(laws[0].body) : null);
    foot(laws.length ? laws[0].body : null);
    page.start();
  }

  function bench(docs, laws) {
    const { press, area, changedWords, fill, mark, upper, plural, STATE, linksOf, powersOf, wordsOf, toRead, FIRST_DOCUMENTS } = labBench;
    const sections = laws.flatMap(l => l.sections), byId = new Map(sections.map(s => [s.id, s])), lawOf = new Map(laws.map(l => [l.id, l])), baseOf = new Map();
    const base = id => { if (!baseOf.has(id)) { const s = byId.get(id); baseOf.set(id, M.split(s.text, s.ledd)); } return baseOf.get(id); };
    const st = readKept(docs) || freshState(), links = new Map(), texts = new Map(), changedLaw = [];
    let found = null, way = "talk";
    st.sections = st.sections.filter(id => byId.has(id));
    // A law that has changed since the reader was here: the try is set beside the new text, and the reader is told.
    for (const t of st.tries) for (const [id, p] of Object.entries(t.parts)) {
      if (!byId.has(id)) { delete t.parts[id]; continue; }
      if (JSON.stringify(p.base) === JSON.stringify(base(id).ledd)) continue;
      if (p.rows.length) p.rows = M.align(base(id).ledd, p.rows.map(r => r.words)); p.base = base(id).ledd; changedLaw.push(byId.get(id).name);
    }
    const now = () => st.tries[st.now], titleOf = () => laws.length ? laws.slice(0, 2).map(l => short(l.name, 40)).join(", ") + (laws.length > 2 ? " og " + number(laws.length - 2) + " til" : "") : "";
    const save = () => keep.set(KEPT_AS + docs.join("+"), JSON.stringify({ ...st, title: titleOf() }));
    // The changed sections whose ledd are not counted for sure: the page and every copy say so, as the page for one section does.
    const uncounted = parts => [...parts.keys()].filter(id => !base(id).sure && base(id).ledd.length).map(id => "Vi kan ikke telle leddene i " + byId.get(id).name + " sikkert. Laben sier derfor ikke om en henvisning dit treffer feil ledd, og leddnumrene i endringen kan være feil.");
    // A changed law whose number is not in the data: the amending text names it without a number, and says so.
    const unnumbered = parts => [...new Set([...parts.keys()].map(id => lawOf.get(byId.get(id).document.id)).filter(l => l.noNumber))].map(l => F.noNumberNote(l.formal));
    const warnings = parts => [...unnumbered(parts), ...uncounted(parts)];
    // The change as an amending act writes it, with those warnings first in every copy. On the page they stand above the box.
    const amended = parts => { const text = F.amendment([...parts.values()]); return text ? [...warnings(parts), text].join("\n\n") : text; };
    const rowsOf = id => base(id).ledd.map((words, i) => ({ from: i + 1, words }));
    const partOf = id => now().parts[id] || (now().parts[id] = { base: base(id).ledd, rows: rowsOf(id) });
    const changes = t => new Map(st.sections.filter(id => t.parts[id]).map(id => [id, { id, name: byId.get(id).short, law: lawOf.get(byId.get(id).document.id).formal, change: M.changeOf(base(id).ledd, t.parts[id].rows) }]).filter(([, p]) => p.change.any));
    // Who wrote the words. A wording from an AI keeps its mark wherever it stands or is copied to, also after the reader has changed it.
    const wordsIn = t => JSON.stringify([...changes(t)].map(([id, p]) => [id, p.change.text]).sort((a, b) => a[0] < b[0] ? -1 : 1));
    for (const t of st.tries) if (t.by && t.by.words === null) t.by.words = wordsIn(t);   // brought in from another page: these are the words it came with
    const byHand = t => Boolean(t.by) && t.by.words !== wordsIn(t), writtenBy = t => t.by ? "Forslag fra KI, " + t.by.model + ", " + day(t.by.on) : "";
    const plainMark = t => t.by ? writtenBy(t) + ", ikke validert." + (byHand(t) ? " Et menneske har endret ordlyden etterpå." : "") : "";
    const sectionLink = id => link("section/" + enc(id), byId.get(id).name);
    const copy = async (text, told, said) => { const ok = await toClipboard(text); hand.hidden = ok; if (!ok) { hand.value = text; hand.select(); } fill(told, el("p", {}, ok ? said : "Nettleseren ville ikke kopiere. Teksten står i boksen under: merk den og kopier selv.")); if (!ok) told.after(hand); };
    const hand = el("textarea", { rows: "8", readonly: "", hidden: "", "aria-label": "Teksten som skulle kopieres" });

    // ---- 1. the laws ---------------------------------------------------------------------------------------------------------------------
    const move = to => { const known = readKept(to), used = known && known.tries.some(t => Object.keys(t.parts).length); if (to.length && !used) keep.set(KEPT_AS + to.join("+"), JSON.stringify(st)); location.hash = to.length ? hashOf(to) : "lab/felt"; };
    const lawsBox = el("section", { class: "group" }, el("h2", { class: "small" }, "1. Lovene du ser på"),
      el("ul", { class: "list" }, laws.map(l => el("li", {}, link("document/" + enc(l.id), l.name), " (" + plural(l.sections.length, "paragraf", "paragrafer") + ") ", press("Ta bort", () => move(docs.filter(d => d !== l.id)), { class: "field-small not-in-note", "aria-label": "Ta bort " + l.name })))),
      docs.join("+") === EXAMPLE.docs.join("+") ? el("p", { class: "soft" }, picker() + " har valgt ut disse seks. Det kan mangle noen. ", notReviewed()) : null, docs.length < MOST_LAWS ? lawSearch(docs, id => move([...docs, id])) : el("p", { class: "soft" }, "Du kan ha " + number(MOST_LAWS) + " lover og forskrifter om gangen."));

    // ---- 2. rules that should be seen together ------------------------------------------------------------------------------------------------
    const summary = el("p", { class: "lead", role: "status" }, "Sammenligner reglene …"), pairBox = el("div", {}), hits = el("div", {}), told = el("p", { role: "status" });
    function take(ids) {
      const wanted = ids.filter((id, i) => ids.indexOf(id) === i && !st.sections.includes(id)), room = F.MOST_SOURCES - st.sections.length, got = wanted.slice(0, Math.max(0, room));
      st.sections.push(...got); save(); drawPairs(); drawHits(); drawTry(); drawEffects(); got.forEach(fetchLinks);
      told.textContent = (got.length ? plural(got.length, "paragraf", "paragrafer") + " lagt til i steg 3. " : "") + (wanted.length > got.length ? "Du kan ha " + number(F.MOST_SOURCES) + " paragrafer om gangen, så " + number(wanted.length - got.length) + " er ikke med." : "");
    }
    const takeButton = (ids, words) => ids.every(id => st.sections.includes(id)) ? el("span", { class: "soft" }, "Er med i steg 3") : press(words, () => take(ids), { class: "field-small", "aria-label": words + ": " + ids.map(id => byId.get(id).name).join(" og ") });
    const side = x => el("div", {}, el("p", {}, sectionLink(x.section), ", " + M.leddName(x.ledd)), el("p", {}, "«" + short(x.text, 320) + "»"), el("p", {}, el("strong", {}, "Tall: " + x.numbers.join(", "))));
    const pairList = list => el("ul", { class: "lab-effects" }, list.map(p => el("li", { class: "lab-effect" }, el("div", { class: "field-pair" }, side(p.a), side(p.b)), el("div", { class: "not-in-note" }, takeButton([p.a.section, p.b.section], "Ta med begge")))));
    let allShown = false;
    function drawPairs() {
      if (!found) return;
      const across = found.filter(p => p.across && p.differ), inside = found.filter(p => !p.across && p.differ), first = allShown ? across : across.slice(0, SHOWN);
      fill(summary, across.length ? "Vi fant " + plural(across.length, "sted", "steder") + " der to av disse lovene eller forskriftene er skrevet nesten likt, med ulike tall." : laws.length > 1 ? "Vi fant ingen steder der to av disse er skrevet nesten likt, med ulike tall." : "Legg til en lov til, så ser vi etter regler som ligner.");
      fill(pairBox, across.length ? [el("h3", {}, "Skrevet nesten likt, med ulike tall"), pairList(first), across.length > first.length ? press("Vis alle " + number(across.length), () => { allShown = true; drawPairs(); }) : null] : null,
        inside.length ? el("details", {}, el("summary", {}, "Vis også " + plural(inside.length, "sted", "steder") + " der én og samme lov gjør det"), pairList(inside)) : null,
        across.length || inside.length ? el("p", { class: "soft" }, "Et program har sammenlignet ordene, setning for setning. Det sier ikke om forskjellen er ment. Det kan være gode grunner til den.") : null);
    }
    const word = el("input", { type: "search", id: "felt-ord", placeholder: "For eksempel vandel" });
    let sought = "";
    function drawHits() {
      if (!sought) { hits.replaceChildren(); return; }
      const list = F.find(sections, sought), ids = [...new Set(list.map(x => x.section))], lawsHit = new Set(ids.map(id => byId.get(id).document.id)).size, around = text => { const at = Math.max(0, text.toLowerCase().indexOf(sought.toLowerCase().split(/\s+/)[0]) - 90); return (at ? "…" : "") + short(text.slice(at), 240); };
      fill(hits, el("p", { role: "status" }, ids.length ? plural(ids.length, "paragraf", "paragrafer") + " i " + plural(lawsHit, "lov eller forskrift", "lover og forskrifter") + ". " : "Ingen paragrafer her har «" + sought + "».", ids.length > 1 ? takeButton(ids, "Ta med alle " + number(ids.length)) : null),
        ids.length ? el("ul", { class: "lab-effects" }, ids.slice(0, 30).map(id => el("li", { class: "lab-effect lab-maybe" }, el("div", {}, sectionLink(id), byId.get(id).title ? ". " + byId.get(id).title : "", " ", takeButton([id], "Ta med")), el("div", { class: "soft" }, "«" + around(list.find(x => x.section === id).text) + "»")))) : null, ids.length > 30 ? el("p", { class: "soft" }, "Vi viser de 30 første.") : null);
    }
    const form = el("form", { role: "search", class: "not-in-note" }, el("p", {}, el("label", { for: "felt-ord" }, "Finn et ord i alle lovene"), " ", word, " ", el("button", { type: "submit" }, "Finn")));
    form.addEventListener("submit", event => { event.preventDefault(); sought = word.value.trim(); drawHits(); });

    // ---- 3. one try over all of them -------------------------------------------------------------------------------------------------------------
    const tries = el("div", { class: "lab-tries", role: "group", "aria-label": "Forsøkene dine" }), origin = el("div", { class: "lab-origin" }), editors = el("div", {});
    const nextName = () => { let n = st.tries.length + 1; while (st.tries.some(t => t.name === "Forsøk " + n)) n++; return "Forsøk " + n; };
    const swap = i => { st.now = i; save(); goal.value = now().goal; drawTry(); drawEffects(); };
    const addTry = t => { if (st.tries.length >= MOST_TRIES) return false; st.tries.push(t); swap(st.tries.length - 1); return true; };
    const drawOrigin = () => { const t = now(); fill(origin, t.by ? el("p", {}, el("strong", {}, writtenBy(t)), " ", notReviewed(), byHand(t) ? " Du har endret ordlyden etterpå." : "", t.by.pro ? [el("br"), "For, ifølge KI: " + t.by.pro] : "", t.by.con ? [el("br"), "Mot, ifølge KI: " + t.by.con] : "") : null); };
    function drawTry() {
      const full = st.tries.length >= MOST_TRIES ? "" : null;
      fill(tries, st.tries.map((t, i) => press(t.by ? [t.name, " ", el("span", { class: "lab-ai" }, "fra KI")] : t.name, () => swap(i), { "aria-pressed": String(i === st.now) })), press("+ Nytt forsøk", () => addTry(freshTry(nextName())), { disabled: full }), press("Kopi av dette", () => addTry({ ...JSON.parse(JSON.stringify(now())), name: nextName() }), { disabled: full }),
        st.tries.length > 1 ? press("Slett " + now().name, () => { st.tries.splice(st.now, 1); swap(Math.max(0, st.now - 1)); }) : null);
      drawOrigin();
      fill(editors, st.sections.length ? st.sections.map(id => editorOf(id)) : el("p", {}, "Ta med paragrafer fra steg 2, så kan du endre dem her."));
    }
    const touch = () => { save(); drawOrigin(); drawEffects(); };
    // The words of one section, ledd for ledd. The box is folded when nothing is changed and there are many.
    function editorOf(id) {
      const s = byId.get(id), box = el("details", { class: "field-section" }), head = el("summary", {}), inside = el("div", {}), whole = "felt-" + st.sections.indexOf(id);
      const name = () => { const c = M.changeOf(base(id).ledd, partOf(id).rows); fill(head, el("strong", {}, s.name), s.title ? " " + short(s.title, 60) : "", c.any ? el("span", { class: "lab-tried" }, c.repealed ? "opphevet i forsøket" : "endret i forsøket") : null); return c; };
      function draw(focus) {
        const p = partOf(id), rows = p.rows, gone = p.base.map((words, i) => ({ words, n: i + 1 })).filter(b => !rows.some(r => r.from === b.n));
        fill(inside, el("p", { class: "lab-quick" }, press("Opphev paragrafen", () => { p.rows = []; draw(); touch(); }), press("Tilbake til dagens tekst", () => { p.rows = rowsOf(id); draw(); touch(); }), press("Ta bort fra forsøket", () => { st.sections = st.sections.filter(x => x !== id); for (const t of st.tries) delete t.parts[id]; save(); drawPairs(); drawHits(); drawTry(); drawEffects(); }, { "aria-label": "Ta bort " + s.name + " fra alle forsøkene" })),
          rows.length ? null : el("p", {}, el("strong", {}, "Hele paragrafen er opphevet i dette forsøket.")),
          rows.map((r, i) => {
            const old = r.from ? p.base[r.from - 1] : null, field = area({ id: whole + "-" + i, rows: "2", spellcheck: "false" }, r.words), shown = el("div", { class: "lab-diff" }), label = el("label", { for: whole + "-" + i });
            const say = () => { const n = rows.slice(0, i + 1).filter(x => x.words.trim()).length; label.textContent = (r.words.trim() ? upper(M.leddName(n)) : "Tomt ledd") + (!r.from ? " (nytt)" : r.from !== n && r.words.trim() ? " (i dag " + M.leddName(r.from) + ")" : ""); label.classList.toggle("lab-touched", old !== r.words); shown.hidden = !r.from || old === r.words; if (!shown.hidden) shown.replaceChildren(...changedWords(old, r.words)); };
            field.addEventListener("input", () => { r.words = field.value; say(); name(); touch(); }); say();
            return el("div", { class: "lab-ledd" }, el("div", { class: "lab-leddhead" }, label, press("Fjern", () => { rows.splice(i, 1); draw(); touch(); }, { "aria-label": "Fjern " + M.leddName(i + 1) + " i " + s.name }), press("Nytt ledd under", () => { rows.splice(i + 1, 0, { from: null, words: "" }); draw(i + 1); touch(); }, { "aria-label": "Nytt ledd under " + M.leddName(i + 1) + " i " + s.name })), field, shown);
          }),
          gone.length && rows.length ? gone.map(b => el("div", { class: "lab-ledd lab-gone" }, el("p", {}, el("strong", {}, "Fjernet: " + M.leddName(b.n)), " ", press("Ta tilbake", () => { const at = rows.findIndex(r => r.from && r.from > b.n); rows.splice(at < 0 ? rows.length : at, 0, { from: b.n, words: b.words }); draw(); touch(); })), el("del", {}, short(b.words, 160)))) : null);
        name(); if (focus !== undefined) { const f = document.getElementById(whole + "-" + focus); if (f) f.focus(); }
      }
      box.append(head, inside); const c = name(); if (c.any || st.sections.length <= 4) box.open = true;
      let drawn = false; const once = () => { if (box.open && !drawn) { drawn = true; draw(); } }; once(); box.addEventListener("toggle", once);
      return box;
    }

    // ---- 4. what is left behind ---------------------------------------------------------------------------------------------------------------------
    async function fetchLinks(id) {
      if (links.has(id)) return;
      links.set(id, null);
      const path = "/sections/" + enc(id), s = byId.get(id).own, extra = of => api(path + "/" + of).then(b => b.data).catch(notThere);
      try {
        const [incoming, forms, types, comments, circulars, rulings] = await Promise.all([all(path + "/referred-by"), formsOn(path + "/forms"), extra("service-types"), extra("comments"), extra("circular-requirements"), extra("court-decisions")]);
        const list = linksOf({ section: s, incoming: incoming.data, forms: forms && forms.data, types, comments, circulars, rulings });
        await powersOf(s, list).then(p => { if (p.length) for (const l of list) if (l.kind === "basis") l.powers = p; }).catch(error => { for (const l of list) if (l.kind === "basis") l.notFetched = true; });
        links.set(id, list);
      } catch (error) { links.set(id, "failed"); }
      drawEffects();
      if (Array.isArray(links.get(id))) await readWords(id, FIRST_DOCUMENTS);
    }
    // The words of the places that refer to a section, since most references name the ledd in words only. A few documents first, the rest when asked for.
    async function readWords(id, most) {
      const list = links.get(id), state = { loading: true, missed: 0 }; texts.set(id, state); drawEffects();
      await Promise.all(toRead(list, most).map(l => wordsOf(l).catch(error => { state.missed++; })));
      state.loading = false; drawEffects();
    }
    // The links of every changed section, each judged by the same rules as in the lab for one section. A place that is changed in the same try is said to be.
    function touched(parts) {
      const out = [];
      for (const [id, p] of parts) for (const l of Array.isArray(links.get(id)) ? links.get(id) : []) out.push({ ...l, from: id, also: Boolean(l.section && parts.has(l.section)), verdict: M.judge(l, p.change, base(id).sure) });
      return out.sort((a, b) => M.RANK[b.verdict.state] - M.RANK[a.verdict.state]);
    }
    const effects = el("div", {}), end = el("div", {}), taken = el("div", { role: "status" });
    const sayLeft = x => x.agrees ? "Nå har de samme tall: " + x.other.numbers.join(", ") + "." : !x.now ? "Du har fjernet regelen i " + byId.get(x.mine.section).name + ". Denne står fortsatt." : x.numbers.length && x.other.numbers.length ? "Tall her: " + x.other.numbers.join(", ") + ". Tall i forsøket ditt: " + x.numbers.join(", ") + "." : "Du har endret ordene i " + byId.get(x.mine.section).name + ". Denne står som før.";
    function reckon(t) { const parts = changes(t), all = touched(parts), left = found ? F.left(found, parts) : []; return { parts, all, left: left.filter(x => !x.agrees), agree: left.filter(x => x.agrees), count: state => all.filter(l => l.verdict.state === state).length }; }
    // What the laboratory has not got for the changed sections: links or texts on their way, links that did not come, and texts it has not read.
    function lacking(parts) {
      const ids = [...parts.keys()], listed = ids.filter(id => Array.isArray(links.get(id)));
      return { waiting: ids.some(id => !links.has(id) || links.get(id) === null || (texts.get(id) || {}).loading), failed: ids.filter(id => links.get(id) === "failed"),
        missed: listed.reduce((n, id) => n + ((texts.get(id) || {}).missed || 0), 0), unread: listed.filter(id => links.get(id).some(l => l.doc && l.text === undefined)) };
    }
    function drawEffects() {
      if (!effects.isConnected && effects.childNodes.length) return;   // the reader has gone to another page
      const r = reckon(now()), { waiting, failed, missed, unread } = lacking(r.parts);
      if (!r.parts.size) fill(effects, el("p", {}, "Endre teksten i steg 3, så ser du her hvilke andre regler som ligner, og hva som viser til det du har endret."));
      else {
        const similar = x => el("li", { class: "lab-effect" }, el("div", {}, sectionLink(x.other.section), ", " + M.leddName(x.other.ledd) + ". ", el("strong", {}, sayLeft(x)), " ", takeButton([x.other.section], "Ta med")), el("div", { class: "soft" }, "«" + short(x.other.text, 300) + "»"));
        const linked = l => el("li", { class: "lab-effect lab-" + l.verdict.state }, el("div", {}, mark(l.verdict.state), " ", el("strong", {}, STATE[l.verdict.state][1] + ": "), l.hash ? link(l.hash, l.label) : l.url ? outside(l.url, l.label) : l.label, l.sub ? el("span", { class: "soft" }, " " + l.sub) : null, " ", l.draft ? notReviewed() : null), el("div", {}, "Gjelder " + byId.get(l.from).name + ". " + l.verdict.why.join(" ") + (l.also ? " Du endrer også denne i forsøket." : "")));
        const due = r.all.filter(l => ["break", "read"].includes(l.verdict.state)), maybe = r.all.filter(l => l.verdict.state === "maybe"), some = (list, row) => [el("ul", { class: "lab-effects" }, list.slice(0, SHOWN).map(row)), list.length > SHOWN ? el("details", { "data-in-full": "" }, el("summary", {}, "Vis " + number(list.length - SHOWN) + " til"), el("ul", { class: "lab-effects" }, list.slice(SHOWN).map(row))) : null];
        fill(effects, el("p", { role: "status" }, el("strong", {}, plural(r.parts.size, "paragraf er endret", "paragrafer er endret") + ". " + plural(r.left.length, "lignende regel står", "lignende regler står") + " som før. " + plural(r.count("break"), "kobling må rettes", "koblinger må rettes") + ", " + number(r.count("read")) + " må leses."), waiting ? " Laben henter fortsatt koblinger og tekster …" : "", failed.length ? " Vi fikk ikke hentet koblingene til " + failed.map(id => byId.get(id).name).join(", ") + "." : "", !waiting && missed ? " Vi fikk ikke hentet " + plural(missed, "tekst", "tekster") + " akkurat nå." : "", !waiting && unread.length ? [" ", press("Se etter ledd i resten av tekstene", () => unread.forEach(id => readWords(id, Infinity)), { class: "field-small not-in-note" })] : null),
          uncounted(r.parts).map(words => el("p", { class: "note" }, words)),
          r.left.length ? [el("h3", {}, "Ligner på det du har endret, men står som før"), some(r.left, similar)] : null,
          r.agree.length ? [el("h3", {}, "Har nå samme tall som forsøket ditt"), some(r.agree, similar)] : null,
          due.length ? [el("h3", {}, "Viser til det du har endret"), some(due, linked)] : null,
          maybe.length ? el("details", { "data-in-full": "" }, el("summary", {}, "Vis også " + plural(maybe.length, "kobling", "koblinger") + " som kan være berørt"), el("ul", { class: "lab-effects" }, maybe.map(linked))) : null);
      }
      drawEnd(r); drawAi();
    }

    // ---- 5. the reader's own AI ----------------------------------------------------------------------------------------------------------------------
    const goal = area({ id: "felt-maal", rows: "2", maxlength: "600", placeholder: "For eksempel: de samme kravene til vandel i alle lovene" }, now().goal); goal.addEventListener("input", () => { now().goal = goal.value; save(); });
    const answer = el("textarea", { id: "felt-svar", rows: "5", placeholder: "Lim inn svaret her" }), said = el("div", { role: "status" }), fromAi = el("div", {}), size = el("p", { class: "soft" });
    // The numbers the AI was given are kept, so an answer that comes back after the reader has taken in more sections still lands in the right place.
    const sourcesFor = ids => F.numbered(ids.filter(id => byId.has(id)).map(id => ({ id, name: byId.get(id).name, text: base(id).ledd.join("\n") })));
    const drawAi = () => { fill(size, st.sections.length ? "Pakken har " + plural(st.sections.length, "paragraf", "paragrafer") + "." : "Ta med paragrafer i steg 2 først. KI-en får bare dem.");
      fill(fromAi, st.ideas.map(idea => kiFromReader("Forslag fra KI", idea.model, idea.on, "lab-finding", el("p", {}, el("strong", {}, idea.name)), el("p", {}, "Endrer " + idea.changes.map(c => c.name + (c.ledd.length ? "" : " (oppheves)")).join(", ") + "."), idea.pro ? el("p", {}, "For: " + idea.pro) : null, idea.con ? el("p", {}, "Mot: " + idea.con) : null,
          press("Prøv denne i laben", () => tryIdea(idea), { class: "primary", disabled: st.tries.length >= MOST_TRIES ? "" : null }), " ", press("Fjern", () => { st.ideas = st.ideas.filter(x => x !== idea); save(); drawAi(); }))),
        st.ai.map(f => kiFromReader("Fra din KI", f.model, f.on, "lab-finding", el("p", {}, f.effect), el("p", { class: "soft" }, "Ordene den viser til i ", byId.has(f.section) ? sectionLink(f.section) : f.source, ": «" + f.quote + "»"), press("Fjern", () => { st.ai = st.ai.filter(x => x !== f); save(); drawAi(); })))); };
    function tryIdea(idea) {
      const t = freshTry(idea.name), known = idea.changes.filter(c => byId.has(c.section));
      if (known.length < idea.changes.length) { fill(said, el("p", {}, "Forslaget endrer en lov du har tatt bort. Legg den til igjen først.")); return; }
      for (const c of known) { if (!st.sections.includes(c.section)) st.sections.push(c.section); t.parts[c.section] = { base: base(c.section).ledd, rows: c.ledd.length ? M.align(base(c.section).ledd, c.ledd) : [] }; }
      t.goal = now().goal; t.by = { model: idea.model, on: idea.on, pro: idea.pro, con: idea.con }; t.by.words = wordsIn(t);
      if (addTry(t)) { st.sections.forEach(fetchLinks); step3.scrollIntoView(); }
    }
    function takeIn() {
      if (!answer.value.trim()) { fill(said, el("p", {}, "Lim inn svaret først.")); return; }
      const got = F.readAnswer(answer.value, sourcesFor(st.sent || st.sections));
      if (got.error) { fill(said, el("p", { class: "error" }, got.error)); return; }
      const on = todayIs(), stamp = x => ({ ...x, model: got.model, on });
      st.ai.push(...got.found.filter(f => !st.ai.some(x => x.section === f.section && x.quote === f.quote && x.effect === f.effect)).map(stamp)); st.ideas.push(...got.ideas.map(stamp)); save(); answer.value = ""; drawAi();
      fill(said, el("p", {}, el("strong", {}, plural(got.ideas.length, "forslag", "forslag") + " og " + plural(got.found.length, "funn", "funn") + " er tatt inn. "), "At et sitat finnes, betyr ikke at KI-en har rett."),
        got.held.length ? [el("p", {}, "Dette er ikke tatt inn:"), el("ul", {}, got.held.map(h => el("li", {}, "«" + short(h.what, 160) + "»: " + h.why + ".")))] : null, got.missing.length ? [el("p", {}, "KI-en sier selv at dette mangler:"), el("ul", {}, got.missing.map(m => el("li", {}, m)))] : null);
    }
    const ways = Object.entries(F.WAYS).map(([id, [title]]) => { const pick = el("input", { type: "radio", name: "felt-way", value: id }); pick.checked = id === way; pick.addEventListener("change", () => { way = id; }); return el("label", {}, pick, " " + title); });
    const packed = el("div", { role: "status" });
    const copyPack = press("Kopier pakken til KI-en", async () => {
      if (!st.sections.length) { fill(packed, el("p", {}, "Ta med paragrafer i steg 2 først.")); return; }
      const sources = sourcesFor(st.sections), text = F.pack({ way, goal: now().goal.trim(), sources, amended: amended(changes(now())), writtenBy: plainMark(now()), date: new Date().toLocaleDateString("nb-NO") });
      st.sent = [...st.sections]; save(); await copy(text, packed, "Kopiert, " + number(text.length) + " tegn. Lim den inn i KI-en du bruker, og kom tilbake med svaret når dere er enige.");
    }, { class: "primary" });

    // ---- 6. the tries beside each other, and the copy to take along ------------------------------------------------------------------------------------
    function paper() {
      const t = now(), r = reckon(t), due = r.all.filter(l => ["break", "read"].includes(l.verdict.state)), maybe = r.count("maybe"), { waiting, failed, missed, unread } = lacking(r.parts);
      return ["Forsøk i Lovlab: " + t.name, "Lover og forskrifter: " + laws.map(l => l.name).join("; "), plainMark(t) || null, t.goal ? "Mål: " + t.goal : null, "", t.by ? "Endringen, foreslått av KI og skrevet som i en endringslov (ikke validert):" : "Endringen, skrevet som i en endringslov (utkast, ikke validert):", "", amended(r.parts) || "Ingen endring.",
        ...(t.by && t.by.pro ? ["", "For, ifølge KI (ikke validert): " + t.by.pro] : []), ...(t.by && t.by.con ? ["Mot, ifølge KI (ikke validert): " + t.by.con] : []),
        ...(r.left.length ? ["", "Ligner på det som er endret, men står som før:", ...r.left.map(x => "- " + byId.get(x.other.section).name + ", " + M.leddName(x.other.ledd) + ". " + sayLeft(x))] : []),
        "", "Koblinger som må rettes eller leses:", ...(due.length ? due.map(l => "- " + STATE[l.verdict.state][1] + ": " + l.label + (l.draft ? " [Ikke validert]" : "") + ". Gjelder " + byId.get(l.from).name + ". " + l.verdict.why.join(" ")) : maybe || failed.length || waiting ? [] : ["Ingen funnet."]),
        ...(maybe ? ["- " + plural(maybe, "kobling", "koblinger") + " kan være berørt og er ikke listet her."] : []),
        ...(failed.length ? ["- Vi fikk ikke hentet koblingene til " + failed.map(id => byId.get(id).name).join(", ") + "."] : []),
        ...(waiting || missed || unread.length ? ["- Laben har ikke lest alle tekstene som viser hit, så noe som må rettes, kan mangle her."] : []),
        ...(st.ai.length ? ["", "Det KI-en fant:", ...st.ai.map(f => "- Fra KI (" + f.model + ", " + day(f.on) + ", ikke validert): " + f.effect + " " + f.source + ": «" + f.quote + "»")] : []), "", sourceLine()].filter(l => l !== null).join("\n");
    }
    function drawEnd(r) {
      const all = st.tries.map(t => ({ t, r: t === now() ? r : reckon(t) })), line = (head, cell) => el("tr", {}, el("th", { scope: "row" }, head), all.map(x => el("td", {}, cell(x.r)))), text = F.amendment([...r.parts.values()]);
      fill(end, st.tries.length > 1 ? el("div", { class: "lab-wide" }, el("table", { class: "rows plain" }, el("thead", {}, el("tr", {}, el("td"), all.map(x => el("th", { scope: "col" }, x.t.name, x.t.by ? [" ", el("span", { class: "lab-tried" }, writtenBy(x.t)), notReviewed()] : null)))),
          el("tbody", {}, line("Paragrafer endret", x => number(x.parts.size)), line("Lignende regler som står som før", x => number(x.left.length)), line("Koblinger som må rettes", x => number(x.count("break"))), line("Koblinger som må leses", x => number(x.count("read")))))) : null,
        text ? [el("h3", {}, now().name + ", skrevet som i en endringslov"), warnings(r.parts).map(w => el("p", { class: "note" }, w)), el("p", {}, now().by ? [el("strong", {}, writtenBy(now())), " ", notReviewed(), byHand(now()) ? " Du har endret ordlyden etterpå." : ""] : ["Satt sammen av et program ut fra det du har skrevet. ", notReviewed()]), el("div", { class: "text" }, text)] : el("p", {}, "Du har ikke endret noe i dette forsøket ennå."));
    }

    const step3 = el("section", { class: "group", id: "felt-endre" }, el("h2", { class: "small" }, "3. Skriv én samlet endring"), el("p", { class: "soft" }, "Ett forsøk kan endre flere lover. Det du skriver, blir bare lagret i nettleseren din."), changedLaw.length ? el("p", { class: "note" }, "Loven er endret siden sist: " + [...new Set(changedLaw)].join(", ") + ". Se over forsøkene dine.") : null, tries, origin, editors);
    const node = [summary, lawsBox,
      el("section", { class: "group", id: "felt-finn" }, el("h2", { class: "small" }, "2. Finn regler som ligner"), told, pairBox, form, hits), step3,
      el("section", { class: "group", id: "felt-igjen" }, el("h2", { class: "small" }, "4. Se hva som står igjen"), effects),
      el("section", { class: "group not-in-note", id: "lab-ki" }, el("h2", { class: "small" }, "5. La din egen KI foreslå en løsning"), el("p", {}, "Kopier pakken og lim den inn i Copilot, ChatGPT, Claude, Gemini eller en KI virksomheten din har godkjent. Utvikle ideen der. Lim hele svaret inn her, så fordeler laben det på riktig paragraf. Funn uten et ekte sitat slipper ikke inn."),
        el("p", {}, el("label", { for: "felt-maal" }, "Hva vil du oppnå? (valgfritt, men gir bedre svar)")), goal, el("fieldset", { class: "lab-tasks" }, el("legend", {}, "Hvordan vil du jobbe?"), ways), size, el("p", {}, copyPack), packed,
        el("p", {}, el("label", { for: "felt-svar" }, "Svaret fra KI-en")), answer, el("p", {}, press("Les svaret inn i laben", takeIn)), said, fromAi),
      el("section", { class: "group", id: "felt-sammen" }, el("h2", { class: "small" }, "6. Sammenlign og ta med"), end, el("p", { class: "not-in-note" }, press("Kopier forsøket som tekst", () => copy(paper(), taken, "Kopiert: endringen, det som står igjen, og det KI-en fant."), { class: "primary" })), taken)];
    drawTry(); drawEffects();
    const start = () => { st.sections.forEach(fetchLinks); setTimeout(() => { found = F.pairs(sections); drawPairs(); drawEffects(); }, 30); };   // the laws are on the page before the comparing begins
    return { node, start };
  }
  // A proposal from another page, put in as a try over these laws. The mark, the date and what speaks for and against follow the words. Null when there is no room.
  function bring(docs, idea) {
    const st = readKept(docs) || freshState(), there = st.tries.findIndex(t => t.name === idea.name && t.by && t.by.on === idea.on), blank = st.tries.length === 1 && !Object.keys(st.tries[0].parts).length;
    if (there >= 0) st.now = there;
    else {
      if (st.tries.length >= MOST_TRIES && !blank) return null;
      const t = { ...freshTry(idea.name), goal: idea.goal, parts: Object.fromEntries(idea.parts.map(p => [p.id, { base: p.base, rows: p.rows }])), by: { model: idea.model, on: idea.on, pro: idea.pro, con: idea.con, words: null } };
      if (blank) st.tries = [t]; else st.tries.push(t);
      st.now = st.tries.length - 1; st.sections = [...new Set([...st.sections, ...idea.parts.map(p => p.id)])];
    }
    keep.set(KEPT_AS + docs.join("+"), JSON.stringify(st));
    return hashOf(docs);
  }
  return { open, wayIn, bring };
})();
