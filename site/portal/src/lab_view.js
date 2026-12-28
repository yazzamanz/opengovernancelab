// ---- the laboratory on the page: the section in the middle, what it is linked to in tiers like the law pyramid, and the reader's own tries ----
// The way through it: see the links, write a change, watch which links light up, judge each one, let your own AI look too, set the tries side by side.
// All the reckoning is labModel's. What the reader writes is kept in this browser alone ("lovgraf.lab."), and nothing is sent anywhere: the package for
// an AI is copied by the reader, and its answer is pasted in by the reader or handed over by an AI the reader has let into the page.
const labBench = (() => {
  const M = labModel, KEPT_AS = "lab.", MOST_TRIES = 6, FIRST_DOCUMENTS = 8, SHOWN = 10, SMALL = 12, MOST_ASKED = 240;
  const STATE = { break: ["✕", "Må rettes"], read: ["●", "Må leses"], maybe: ["○", "Kan være berørt"], clear: ["✓", "Står likt"], none: ["", "Koblet hit"] };
  const JUDGED = [["", "Ikke vurdert"], ["change", "Må endres"], ["keep", "Kan stå"], ["unsure", "Usikker"]];
  const TIERS = [["up", "Det paragrafen bygger på og viser til"], ["law", "Lover som viser hit"], ["reg", "Forskrifter"], ["guide", "Rundskriv, veiledning og dommer"], ["service", "Tjenester og skjemaer"]];
  const about = link => link.kind === "basis" ? "Gitt med hjemmel i paragrafen" : link.kind === "basistext" ? "Har ordene «hjemmel i» ved paragrafen" : link.kind === "ref" ? "Viser hit" : link.kind === "form" ? "Skjema med paragrafen som lovhjemmel" : link.kind === "service" ? "Tjeneste KI har koblet til paragrafen" : link.kind === "guide" ? "Handler om paragrafen" : "Paragrafen viser dit";

  // ---- the links, one for each place, with the parts of the section each of them names ------------------------------------------
  function linksOf(d) {
    const by = new Map(), put = (key, made) => { if (!by.has(key)) by.set(key, { key, points: [], ...made }); return by.get(key); };
    const tierOf = id => String(id).startsWith("law:") ? "law" : "reg", title = r => docName(r.from_document_title, r.from_document_short_title);
    const heads = new Set(d.incoming.filter(issuedUnder).map(r => r.from_document_id));
    for (const r of d.incoming) {
      if (r.from_section_id === d.section.id) continue;
      const whole = !r.from_section_id, basis = issuedUnder(r) || (whole && heads.has(r.from_document_id) && r.type === "HENVISER_TIL");   // the same basis, read once from the header's data and once from its words
      const kind = basis ? "basis" : basisInText(r) ? "basistext" : "ref", at = r.from_section_id || r.from_document_id;
      const link = put(kind + ":" + at, { kind, tier: tierOf(r.from_document_id), label: whole ? short(title(r), 90) : docName(r.from_document_title, r.from_document_short_title) + " " + sectionName(r.from_section_number), sub: basis ? "forskriften" : "", hash: (whole ? "document/" : "section/") + enc(at), doc: r.from_document_id, section: r.from_section_id,
        target: whole ? null : { number: d.section.number, own: r.from_document_id === d.section.document.id, names: d.section.document.title + " " + (d.section.document.short_title || "") } });
      const point = M.pointOf(r.evidence);
      if (kind === "ref" || point) if (!link.points.some(p => JSON.stringify(p) === JSON.stringify(point))) link.points.push(point);
    }
    for (const r of d.forms || []) put("form:" + r.form_id, { kind: "form", tier: "service", label: r.form_title, sub: r.owner_name || "", hash: "form/" + enc(r.form_id) });
    for (const t of d.types || []) put("service:" + t.id, { kind: "service", tier: "service", label: t.label, sub: "", hash: "service-type/" + enc(t.id), draft: true });
    for (const c of d.comments || []) put("guide:" + (c.section_url || c.page_url), { kind: "guide", tier: "guide", label: c.heading || c.rundskriv_title, sub: [c.rundskriv_title && c.heading && c.heading !== c.rundskriv_title ? c.rundskriv_title : null, c.issuer].filter(Boolean).join(", "), url: c.section_url || c.page_url, text: c.comment || c.quote || null, draft: c.review_status === "unreviewed" });
    for (const c of d.circulars || []) { const l = put("guide:" + c.circular_id, { kind: "guide", tier: "guide", label: c.circular_title, sub: c.issuer || "", url: c.publisher_url || c.url || null, text: "", draft: true }); l.text += (l.text ? "\n" : "") + c.quote; }
    for (const c of d.rulings || []) put("guide:" + c.number, { kind: "guide", tier: "guide", label: c.number, sub: c.court, url: c.url || null, text: c.summary || null, draft: true });
    for (const r of d.outgoing || []) if (r.to_id && r.to_id !== d.section.id) put("up:" + r.to_id, { kind: "up", tier: "up", label: docName(r.to_document_title, r.to_document_short_title) + (r.to_kind === "section" ? " " + sectionName(r.to_section_number) : ""), sub: "", hash: r.to_kind === "section" ? "section/" + enc(r.to_id) : "document/" + enc(r.to_document_id), doc: r.to_document_id, section: r.to_kind === "section" ? r.to_id : null });
    for (const a of d.acts || []) put("up:" + a.act, { kind: "up", tier: "up", label: a.act.toUpperCase(), sub: a.carries_out ? "EU-rettsakt paragrafen gjennomfører" : "EU-rettsakt", hash: "eu-act/" + enc(a.act) });
    const order = { basis: 0, basistext: 1, ref: 2, form: 3, service: 4, guide: 5, up: 6 };
    return [...by.values()].sort((a, b) => order[a.kind] - order[b.kind]);   // steady within a kind: the build's own order
  }
  // The words of the places that point here. A regulation issued under the section has no text of its own: a short one is given with all its sections, and
  // of a long one only the sections that name this one are read, each as a link of its own.
  async function wordsOf(link) {
    if (link.text !== undefined || !link.doc) return;
    if (link.section) { link.text = (await api("/sections/" + enc(link.section))).data.text || null; return; }
    const listed = (await api("/documents/" + enc(link.doc) + "/sections", { limit: SMALL + 1 })).data;
    if (listed.length > SMALL) { link.text = null; return; }
    const read = await Promise.all(listed.map(s => api("/sections/" + enc(s.id)).then(b => sectionLabel(s.number, s.title) + "\n" + (b.data.text || ""))));
    link.text = read.join("\n\n") || null;
  }
  // Which sentences of this section a regulation is made under (ogl_publish.rulepower). They are the section's own, so every regulation under it has the same.
  async function powersOf(section, links) {
    for (const l of links.filter(l => l.kind === "basis").slice(0, 3)) {
      const said = await api("/documents/" + enc(l.doc) + "/who-can-change").catch(notThere), mine = said ? said.data.basis.filter(b => b.section_id === section.id).flatMap(b => b.powers.map(p => p.quote)) : [];
      if (mine.length) return [...new Set(mine)];
    }
    return [];
  }

  // ---- the tries, kept in the browser ----------------------------------------------------------------------------------------------
  const fresh = (base, name) => ({ name, goal: "", rows: base.map((words, i) => ({ from: i + 1, words })), judged: {}, ai: [] });
  function readKept(id, base) {
    try {
      const k = JSON.parse(keep.get(KEPT_AS + id) || "null");
      if (!k || k.v !== 1 || !Array.isArray(k.tries) || !k.tries.length || !k.tries.every(t => t && Array.isArray(t.rows) && t.rows.every(r => r && typeof r.words === "string") && t.judged && Array.isArray(t.ai))) return null;
      return { ...k, now: Math.min(Math.max(0, k.now | 0), k.tries.length - 1), old: JSON.stringify(k.base) !== JSON.stringify(base) };   // the law has changed since: the reader is told
    } catch (error) { return null; }
  }
  const keptSections = () => { try { return Object.keys(localStorage).filter(k => k.startsWith("lovgraf." + KEPT_AS)).map(k => { const v = JSON.parse(localStorage.getItem(k)); return { id: k.slice(("lovgraf." + KEPT_AS).length), title: v.title, tries: v.tries.length }; }); } catch (error) { return []; } };

  const press = (words, on, attrs) => el("button", { type: "button", ...(attrs || {}), onclick: on }, words);
  const area = (attrs, value) => { const box = el("textarea", attrs); box.value = value; const fit = () => { box.style.height = "auto"; if (box.scrollHeight) box.style.height = box.scrollHeight + 2 + "px"; }; box.addEventListener("input", fit); requestAnimationFrame(fit); return box; };
  // Who wrote the words of a try. A wording that an AI wrote keeps its mark wherever it stands or is copied to, also after the reader has changed it.
  const wordsIn = rows => rows.map(r => r.words.trim()).filter(Boolean).join("\n");
  const writtenBy = t => t.by ? "Forslag fra KI, " + t.by.model + ", " + day(t.by.on) : "";
  const changedSince = t => Boolean(t.by) && t.by.words !== wordsIn(t.rows);
  const plainMark = t => t.by ? writtenBy(t) + ", ikke validert." + (changedSince(t) ? " Et menneske har endret ordlyden etterpå." : "") : "";
  const originLine = t => el("p", {}, el("strong", {}, writtenBy(t)), " ", notReviewed(), changedSince(t) ? " Du har endret ordlyden etterpå." : "");
  const changedWords = (before, after) => M.diff(before, after).map(([kind, w]) => kind === "same" ? w : el(kind === "gone" ? "del" : "ins", {}, w));
  const byWeight = (a, b) => M.RANK[b.verdict.state] - M.RANK[a.verdict.state] || b.echo - a.echo;   // what is wrong first, then what repeats words that are gone
  const fill = (node, ...kids) => node.replaceChildren(...kids.flat(9).filter(k => k !== null && k !== undefined && k !== false && k !== ""));
  const mark = state => el("span", { class: "lab-mark lab-" + state, "aria-hidden": "true" }, STATE[state][0]);
  const upper = w => w.charAt(0).toUpperCase() + w.slice(1);
  const plural = (n, one, many) => number(n) + " " + (n === 1 ? one : many);

  function bench(d) {
    const money = d.money;
    // Who and what rests on the section, as text. A copy waits a little for it, and says so when it did not come: it is never left out in silence.
    let waited = !d.affected;
    const answered = () => waited ? null : Promise.race([d.affected.ready, new Promise(done => setTimeout(done, 3000))]).then(() => { waited = true; });
    const rests = () => !d.affected ? [] : d.affected.said().length ? d.affected.said() : ["Svaret på hvem og hva dette kan berøre, var ikke hentet da teksten ble kopiert."];
    const s = d.section, name = sectionName(s.number), law = docName(s.document.title, s.document.short_title), whole = law + " " + name;
    const [centreHead, centreRest] = centreWords(s.number, s.title, name, law);
    const { ledd: base, sure } = M.split(s.text, s.ledd), links = linksOf(d), down = links.filter(l => l.kind !== "up");
    const kept = readKept(s.id, base), st = kept || { v: 1, title: whole, base, now: 0, tries: [fresh(base, "Forsøk 1")] };
    let change, open = null, task = "find", loading = true, unread = false, missed = 0, filter = "all";
    const now = () => st.tries[st.now];
    const uncounted = sure || !base.length ? null : "Vi kan ikke telle leddene i denne paragrafen sikkert. Laben sier derfor ikke om en henvisning treffer feil ledd.";
    // The change as text to take along. Where the ledd are not counted for sure, their new numbers are not either, and the text says so first.
    const amended = () => { const text = M.amendment(name, change); return text && uncounted ? uncounted + "\n\n" + text : text; };
    const save = () => keep.set(KEPT_AS + s.id, JSON.stringify({ v: 1, title: whole, base: st.base, now: st.now, tries: st.tries }));
    const touch = () => { save(); reckon(); drawMap(); drawEffects(); drawSigns(); drawTries(); };

    function verdicts(tried) {
      const c = M.changeOf(base, tried.rows), lost = M.lostWords(base, c);
      return { c, list: down.map(l => { const v = M.judge(l, c, sure), shared = c.repealed || !l.text ? [] : M.shared(l.text, lost);
        return { ...l, echo: shared.length, verdict: shared.length ? { state: M.RANK[v.state] < M.RANK.read ? "read" : v.state, why: [...v.why, "Bruker også ord du har tatt bort: " + shared.map(w => "«" + w + "»").join(", ") + "."] } : v }; }) };
    }
    let judged = [];
    const reckon = () => { const r = verdicts(now()); change = r.c; judged = r.list; };
    const fromAi = key => now().ai.filter(f => f.key === key);

    // ---- the map: tiers that widen downwards, the way the law pyramid does --------------------------------------------------------
    const map = el("div", { class: "lab-map" }), panel = el("div", { class: "lab-panel", tabindex: "-1", "aria-live": "polite" });
    const chip = l => {
      const state = l.verdict ? l.verdict.state : "none", ai = fromAi(l.key).length, words = STATE[state][1];
      // No aria-label: the name is read from what is on the chip, so that it holds the words one sees (issue #1046). A long one is cut by the style.
      const more = (l.sub ? ", " + l.sub : "") + ". " + (state === "none" ? about(l) : words) + (ai ? ". " + plural(ai, "funn", "funn") + " fra din KI" : "");
      return press([mark(state), " ", el("span", { class: "lab-name" }, l.label), ai ? el("span", { class: "lab-ai", "aria-hidden": "true" }, " KI " + ai) : null, el("span", { class: "o-sr" }, more)], () => { open = open === l.key ? null : l.key; drawMap(); if (open) { panel.focus({ preventScroll: true }); panel.scrollIntoView({ block: "nearest" }); } },
        { class: "lab-chip lab-" + state, "data-key": l.key, "aria-expanded": String(open === l.key) });
    };
    const unfolded = new Set();
    function drawMap() {
      const heart = el("div", { class: "lab-tier lab-heart" }, el("div", { class: "lab-centre" }, el("strong", {}, centreHead), " ", centreRest ? el("span", {}, centreRest) : null, change.any ? el("span", { class: "lab-tried" }, change.repealed ? "opphevet i forsøket" : "endret i forsøket") : null));
      const rows = TIERS.map(([id, title]) => {
        const all = (id === "up" ? links.filter(l => l.kind === "up") : judged.filter(l => l.tier === id)).slice();
        if (!all.length) return null;
        if (change.any && id !== "up") all.sort(byWeight);
        const shown = unfolded.has(id) ? all : all.slice(0, SHOWN), rest = all.length - shown.length;
        return el("div", { class: "lab-tier lab-t-" + id }, el("p", { class: "lab-tiername" }, title + " (" + number(all.length) + ")"), el("div", { class: "lab-chips" }, shown.map(chip), rest ? press("Vis " + number(rest) + " til", () => { unfolded.add(id); drawMap(); }, { class: "lab-more" }) : null));
      });
      map.replaceChildren(...[rows[0], heart, ...rows.slice(1)].filter(Boolean));
      const l = open ? [...judged, ...links.filter(x => x.kind === "up")].find(x => x.key === open) : null;
      panel.hidden = !l; if (l) drawPanel(l);
    }
    // One place, close up: its own words, why it is linked, and one step further out: what rests on it in turn.
    async function drawPanel(l) {
      const text = el("div", { class: "text lab-words" }, "Henter teksten …"), further = el("div", {}), where = l.hash ? link(l.hash, "Åpne siden") : l.url ? outside(l.url, "Åpne kilden") : null;
      panel.replaceChildren(...[el("h3", {}, l.label), el("p", { class: "soft" }, about(l) + (l.points && l.points.some(Boolean) ? ", til " + l.points.filter(Boolean).map(p => M.leddName(p.ledd)).filter((w, i, a) => a.indexOf(w) === i).join(" og ") : "") + ". ", l.draft ? notReviewed() : null, " ", where),
        ...(l.verdict && l.verdict.state !== "none" ? [el("p", {}, mark(l.verdict.state), " ", el("strong", {}, STATE[l.verdict.state][1] + ". "), l.verdict.why.join(" "))] : []), text, further,
        el("p", {}, press("Lukk", () => { const key = open; open = null; drawMap(); const back = [...map.querySelectorAll("[data-key]")].find(b => b.dataset.key === key); if (back) back.focus(); }), " ", l.section ? link("lab/" + enc(l.section), "Sett denne i midten av laben") : null)].filter(Boolean));
      const mine = links.find(x => x.key === l.key);
      try { await wordsOf(mine); } catch (error) { text.textContent = "Vi fikk ikke hentet teksten akkurat nå."; return; }
      if (open !== l.key) return;
      if (mine.text) text.textContent = mine.text; else text.remove();
      if (!l.section) return;
      const next = await all("/sections/" + enc(l.section) + "/referred-by").catch(error => ({ failed: true }));
      if (open !== l.key) return;
      if (next.failed) { further.replaceChildren(el("p", { class: "soft" }, "Vi fikk ikke hentet hvem som viser til denne. Det betyr ikke at ingen gjør det.")); return; }
      const seen = new Set([s.id, l.section]), ring = next.data.filter(r => { const id = r.from_section_id || r.from_document_id; return !seen.has(id) && seen.add(id); });
      const nameOf = r => docName(r.from_document_title, r.from_document_short_title) + (r.from_section_id ? " " + sectionName(r.from_section_number) : "");
      further.replaceChildren(el("h4", {}, "Ett steg videre: " + (ring.length ? plural(ring.length, "sted viser", "steder viser") + " til denne" : "ingen andre steder i dataene viser til denne")),
        ring.length ? el("ul", { class: "lab-ring" }, ring.slice(0, 12).map(r => el("li", {}, r.from_section_id ? link("lab/" + enc(r.from_section_id), nameOf(r)) : link("document/" + enc(r.from_document_id), nameOf(r)))), ring.length > 12 ? el("li", {}, link("section/" + enc(l.section), "og " + number(ring.length - 12) + " til")) : null) : "");
    }

    // Further out: what points to what points here, step by step, with the way back. A link is a link and no proof that anything is touched, and the page says so.
    const reach = el("div", {}), follow = press("Følg trådene tre steg ut", async () => {
      follow.disabled = true; reach.replaceChildren(el("p", { role: "status" }, "Følger trådene …"));
      const seen = new Set([s.id]), steps = [], nameOf = r => docName(r.from_document_title, r.from_document_short_title) + (r.from_section_id ? " " + sectionName(r.from_section_number) : "");
      let edge = [{ id: s.id, way: [] }], asked = 0, stopped = false;
      try {
        for (let step = 1; step <= 3 && edge.length; step++) {
          const found = [];
          for (let i = 0; i < edge.length; i += 6) {
            if (asked >= MOST_ASKED) { stopped = true; break; }
            const part = edge.slice(i, i + 6); asked += part.length;
            const answers = await Promise.all(part.map(e => all("/sections/" + enc(e.id) + "/referred-by")));
            answers.forEach((b, k) => { for (const r of b.data) { const id = r.from_section_id || r.from_document_id; if (!seen.has(id)) { seen.add(id); found.push({ id, section: Boolean(r.from_section_id), name: nameOf(r), doc: docName(r.from_document_title, r.from_document_short_title), way: [...part[k].way, nameOf(r)] }); } } });
          }
          steps.push(found); edge = found.filter(f => f.section);
        }
      } catch (error) { reach.replaceChildren(el("p", { class: "error" }, "Vi fikk ikke hentet alt akkurat nå. Prøv igjen.")); follow.disabled = false; return; }
      const groups = found => [...found.reduce((by, f) => by.set(f.doc, [...(by.get(f.doc) || []), f]), new Map())].sort((a, b) => b[1].length - a[1].length);
      reach.replaceChildren(...steps.filter(f => f.length).map((found, i) => el("details", { class: "lab-step" }, el("summary", {}, el("strong", {}, "Steg " + (i + 1) + ": " + plural(found.length, "sted", "steder")) , " i " + plural(groups(found).length, "lov eller forskrift", "lover og forskrifter")),
        el("ul", {}, groups(found).slice(0, 25).map(([doc, list]) => el("li", {}, el("strong", {}, doc), ": ", list.slice(0, 5).map((f, k) => [k ? "; " : "", link(f.section ? "lab/" + enc(f.id) : "document/" + enc(f.id), f.name), i ? el("span", { class: "soft" }, " via " + f.way.slice(0, -1).reverse().join(", så ")) : ""]), list.length > 5 ? " og " + number(list.length - 5) + " til" : "")), groups(found).length > 25 ? el("li", {}, "og " + number(groups(found).length - 25) + " til") : null))),
        el("p", { class: "soft" }, (steps.some(f => f.length) ? "" : "Ingen andre steder i dataene viser hit. ") + (stopped ? "Laben stoppet etter " + number(asked) + " paragrafer, så det kan være flere. " : "") + "En tråd viser at noe henger sammen. Den sier ikke at det blir berørt."));
    });

    // ---- the words, ledd for ledd ---------------------------------------------------------------------------------------------------
    const editor = el("div", { class: "lab-edit" }), signsBox = el("div", { class: "lab-signs", role: "status" });
    function drawEditor(focus) {
      const t = now(), rows = t.rows, place = i => { let n = 0; for (let k = 0; k <= i; k++) if (rows[k].words.trim()) n++; return n; }, out = [];
      const gone = base.map((words, i) => ({ words, n: i + 1 })).filter(b => !rows.some(r => r.from === b.n));
      const missing = before => gone.filter(b => before(b.n)).map(b => el("div", { class: "lab-ledd lab-gone" }, el("p", {}, el("strong", {}, "Fjernet: " + M.leddName(b.n)), " ", press("Ta tilbake", () => { const at = rows.findIndex(r => r.from && r.from > b.n); rows.splice(at < 0 ? rows.length : at, 0, { from: b.n, words: b.words }); drawEditor(); touch(); })), el("del", {}, short(b.words, 160))));
      let last = 0;
      rows.forEach((r, i) => {
        if (r.from) { const from = last; out.push(...missing(n => n > from && n < r.from)); last = r.from; }
        const id = "lab-ledd-" + i, shown = el("div", { class: "lab-diff" }), label = el("label", { for: id }), box = area({ id, rows: "2", spellcheck: "false" }, r.words);
        const say = () => { const n = place(i), old = r.from ? base[r.from - 1] : null; label.textContent = (r.words.trim() ? upper(M.leddName(n)) : "Tomt ledd") + (!r.from ? " (nytt)" : r.from !== n && r.words.trim() ? " (i dag " + M.leddName(r.from) + ")" : ""); label.classList.toggle("lab-touched", !r.from || old !== r.words); shown.hidden = !r.from || old === r.words; if (!shown.hidden) shown.replaceChildren(...changedWords(old, r.words)); };
        box.addEventListener("input", () => { r.words = box.value; say(); touch(); });
        say();
        out.push(el("div", { class: "lab-ledd" }, el("div", { class: "lab-leddhead" }, label, press("Fjern", () => { rows.splice(i, 1); drawEditor(); touch(); }, { "aria-label": "Fjern " + label.textContent }), press("Nytt ledd under", () => { rows.splice(i + 1, 0, { from: null, words: "" }); drawEditor(i + 1); touch(); }, { "aria-label": "Nytt ledd under " + label.textContent })), box, shown));
      });
      out.push(...missing(n => n > last));
      const all = text => { rows.forEach(r => { r.words = text(r.words); }); drawEditor(); touch(); };
      editor.replaceChildren(el("p", { class: "lab-quick" }, press("Gjør «skal» til «kan»", () => all(w => w.replace(/(?<![\p{L}])skal(?![\p{L}])/gu, "kan").replace(/(?<![\p{L}])Skal(?![\p{L}])/gu, "Kan"))), press("Opphev hele paragrafen", () => { t.rows = []; delete t.by; drawEditor(); touch(); }), press("Tilbake til dagens tekst", () => { t.rows = fresh(base, "").rows; delete t.by; drawEditor(); touch(); })),
        ...(rows.length ? [] : [el("p", {}, el("strong", {}, "Hele paragrafen er opphevet i dette forsøket."))]), ...out, ...(rows.length ? [] : [el("p", {}, press("Skriv et nytt ledd", () => { rows.push({ from: null, words: "" }); drawEditor(0); touch(); }))]));
      if (focus !== undefined) { const box = document.getElementById("lab-ledd-" + focus); if (box) box.focus(); }
    }
    function drawSigns() {
      const list = M.signs(base, change);
      const count = state => judged.filter(l => l.verdict.state === state).length;
      signsBox.replaceChildren(...(change.any ? [el("p", {}, el("strong", {}, number(count("break")) + " må rettes, " + number(count("read")) + " må leses. "), press("Se hva", () => document.getElementById("lab-folger").scrollIntoView()))] : []), ...(list.length ? [el("p", {}, el("strong", {}, "Programmet teller: "), list.map((x, i) => [i ? "; " : "", x.numbers ? [x.gone.length ? "tall som er borte: " + x.gone.join(", ") : "", x.gone.length && x.added.length ? ", " : "", x.added.length ? "nye tall: " + x.added.join(", ") : ""] : ["«" + x.word + "» (" + x.about + ") sto " + number(x.was) + (x.was === 1 ? " gang" : " ganger") + ", nå " + number(x.now)]]), ".")] : []));
    }

    // ---- what is touched, and the reader's own judgement of each -----------------------------------------------------------------------
    const effects = el("div", {}), sum = el("p", { class: "lab-sum", role: "status" });
    const judgementOf = key => now().judged[key] || { v: "", note: "" };
    const isDue = l => ["break", "read"].includes(l.verdict.state) || fromAi(l.key).length > 0 || Boolean(judgementOf(l.key).v), dueNow = () => judged.filter(isDue), others = () => judged.filter(l => l.verdict.state === "maybe" && !isDue(l));
    function drawSum() {
      const count = state => judged.filter(l => l.verdict.state === state).length, due = dueNow(), done = due.filter(l => judgementOf(l.key).v).length, clear = count("clear");
      if (!change.any) { sum.replaceChildren("Endre teksten, så sier laben her hvilke av de " + plural(down.length, "koblingen", "koblingene") + " noen må se på."); return; }
      sum.replaceChildren(el("strong", {}, plural(count("break"), "kobling må rettes", "koblinger må rettes") + ", " + number(count("read")) + " må leses"), ", og " + number(count("maybe")) + " kan være berørt" + (clear ? ". " + number(clear) + " viser til ledd som står likt" : "") + ". Du har vurdert " + number(done) + " av " + number(due.length) + ". ",
        loading ? "Laben henter fortsatt tekstene …" : "", !loading && missed ? "Vi fikk ikke hentet " + plural(missed, "tekst", "tekster") + " akkurat nå. " : "", loading ? "" : unread ? press("Se etter ledd og ord i resten av tekstene", () => load(Infinity)) : "");
    }
    function drawEffects() {
      const due = dueNow(), free = fromAi(null);
      drawSum();
      if (!change.any && !now().ai.length) { effects.replaceChildren(); return; }
      const row = l => {
        const j = judgementOf(l.key), pick = el("select", { "aria-label": "Din vurdering av " + l.label }, JUDGED.map(([v, w]) => el("option", { value: v, selected: v === j.v ? "" : null }, w))), note = el("input", { type: "text", "aria-label": "Notat om " + l.label, placeholder: "Notat", value: j.note, maxlength: "500" });
        const set = () => { now().judged[l.key] = { v: pick.value, note: note.value }; save(); drawSum(); drawTries(); };
        pick.addEventListener("change", set); note.addEventListener("input", set);
        return el("li", { class: "lab-effect lab-" + l.verdict.state }, el("div", {}, mark(l.verdict.state), " ", el("strong", {}, STATE[l.verdict.state][1] + ": "), l.hash ? link(l.hash, l.label) : l.url ? outside(l.url, l.label) : l.label, l.sub ? el("span", { class: "soft" }, " " + l.sub) : null, " ", l.draft ? notReviewed() : null), el("div", {}, l.verdict.why.join(" ")),
          fromAi(l.key).map(aiFinding), el("div", { class: "lab-judge" }, pick, note), j.v ? el("p", { class: "lab-inprint" }, "Din vurdering: " + JUDGED.find(x => x[0] === j.v)[1] + (j.note ? ". " + j.note : "")) : null);
      };
      const order = due.slice().sort(byWeight), first = filter === "all" ? order.slice(0, 15) : order, rest = others();
      effects.replaceChildren(...[free.length ? el("div", {}, el("h3", {}, "Om selve paragrafen"), free.map(aiFinding)) : null, el("ul", { class: "lab-effects" }, first.map(row)), order.length > first.length ? press("Vis alle " + number(order.length), () => { filter = "long"; drawEffects(); }) : null,
        rest.length ? el("details", { "data-in-full": "" }, el("summary", {}, "Vis også " + plural(rest.length, "kobling", "koblinger") + " som kan være berørt"), el("ul", { class: "lab-effects" }, rest.map(row))) : null].filter(Boolean));
    }
    // A finding follows the AI's own wording into its new try, but it was written about another one, and says so wherever it stands.
    const aboutWords = f => f.about ? "Skrevet om «" + f.about + "», før denne ordlyden ble prøvd." : "";
    const aiFinding = f => kiFromReader("Fra din KI", f.model, f.on, "lab-finding", el("p", {}, f.effect, f.advice ? " KI-en mener: " + f.advice + "." : ""), f.about ? el("p", { class: "soft" }, aboutWords(f)) : null, el("p", { class: "soft" }, "Ordene den viser til i " + f.source + ": «" + f.quote + "»"),
      press("Fjern funnet", () => { now().ai = now().ai.filter(x => x !== f); touch(); }));

    // ---- the tries side by side -----------------------------------------------------------------------------------------------------------
    const tries = el("div", { class: "lab-tries", role: "group", "aria-label": "Forsøkene dine" }), compare = el("div", {}), wording = el("div", {});
    const swap = i => { st.now = i; open = null; unfolded.clear(); filter = "all"; save(); reckon(); goal.value = now().goal; drawEditor(); drawMap(); drawEffects(); drawSigns(); drawTries(); };
    const addTry = t => { if (st.tries.length >= MOST_TRIES) return false; st.tries.push(t); swap(st.tries.length - 1); return true; };
    const nextName = () => { let n = st.tries.length + 1; while (st.tries.some(t => t.name === "Forsøk " + n)) n++; return "Forsøk " + n; };
    const origin = el("div", { class: "lab-origin" });
    function drawTries() {
      origin.replaceChildren(...(now().by ? [originLine(now())] : []));
      wording.replaceChildren(...(change.any ? [el("h3", {}, now().name + ", skrevet som i en endringslov"), ...(now().by ? [originLine(now()), el("p", { class: "soft" }, "Et program har satt KI-ens ordlyd inn i formen til en endringslov.")] : [el("p", { class: "soft" }, "Satt sammen av et program ut fra det du har skrevet. ", notReviewed())]), el("div", { class: "text" }, M.amendment(name, change))] : []));
      const full = st.tries.length >= MOST_TRIES;
      tries.replaceChildren(...st.tries.map((t, i) => press(t.by ? [t.name, " ", el("span", { class: "lab-ai" }, "fra KI")] : t.name, () => swap(i), { "aria-pressed": String(i === st.now) })), press("+ Nytt forsøk", () => addTry(fresh(base, nextName())), { disabled: full ? "" : null }), press("Kopi av dette", () => addTry({ ...JSON.parse(JSON.stringify(now())), name: nextName() }), { disabled: full ? "" : null }),
        st.tries.length > 1 ? press("Slett " + now().name, () => { st.tries.splice(st.now, 1); swap(Math.max(0, st.now - 1)); }) : "");
      if (st.tries.length < 2) { compare.replaceChildren(); return; }
      const all = st.tries.map(t => ({ t, ...verdicts(t) })), n = (x, state) => number(x.list.filter(l => l.verdict.state === state).length), line = (head, cell) => el("tr", {}, el("th", { scope: "row" }, head), all.map(x => el("td", {}, cell(x))));
      compare.replaceChildren(el("h3", {}, "Forsøkene side om side"), el("div", { class: "lab-wide" }, el("table", { class: "rows plain" }, el("thead", {}, el("tr", {}, el("td"), all.map(x => el("th", { scope: "col" }, x.t.name, x.t.by ? [" ", el("span", { class: "tag" }, "Forslag fra KI"), el("span", { class: "lab-tried" }, x.t.by.model + ", " + day(x.t.by.on)), notReviewed()] : null)))),
        el("tbody", {}, line("Endringen", x => !x.c.any ? "ingen ennå" : x.c.repealed ? "opphevet" : [x.c.ledd.filter(l => l.state === "changed").length && x.c.ledd.filter(l => l.state === "changed").length + " ledd endret", x.c.added.length && x.c.added.length + " nye", x.c.ledd.filter(l => l.state === "gone").length && x.c.ledd.filter(l => l.state === "gone").length + " fjernet"].filter(Boolean).join(", ") || "ledd flyttet"),
          line("Må rettes", x => n(x, "break")), line("Må leses", x => n(x, "read")), line("Kan være berørt", x => n(x, "maybe")), line("Du har vurdert", x => number(Object.values(x.t.judged).filter(j => j.v).length)), line("Funn fra KI", x => number(x.t.ai.length))))), el("p", { class: "soft" }, "Tallene teller koblinger. De sier ikke hvilket forsøk som er best."));
    }

    // ---- the reader's own AI ---------------------------------------------------------------------------------------------------------------
    const goal = area({ id: "lab-maal", rows: "2", maxlength: "600", placeholder: "For eksempel: flere barn skal kunne gå på SFO uten at kommunen får mer papirarbeid" }, now().goal);
    goal.addEventListener("input", () => { now().goal = goal.value; save(); });
    const sourcesNow = () => M.numbered(whole, base, links.filter(l => l.kind !== "up"));
    const packed = () => { const sources = sourcesNow(); return M.pack({ section: s.id, name: whole, task, goal: now().goal.trim(), base, change, writtenBy: plainMark(now()), affected: rests(), money: money ? money.said() : [], amended: amended(), sources, links: judged, unread: down.length - (sources.length - 1), date: new Date().toLocaleDateString("nb-NO") }); };
    const told = el("div", { role: "status" }), answer = el("textarea", { id: "lab-svar", rows: "5", placeholder: "Lim inn svaret her" }), byHand = el("textarea", { rows: "8", readonly: "", hidden: "", "aria-label": "Pakken til KI-en" });
    function takeIn(text) {
      const got = M.readAnswer(text, s.id, sourcesNow());
      if (got.error) { fill(told, el("p", { class: "error" }, got.error)); return got; }
      const on = todayIs(), about = now().name, known = new Set(now().ai.map(f => f.quote + f.effect)), added = got.found.filter(f => !known.has(f.quote + f.effect)).map(f => ({ ...f, model: got.model, on }));
      now().ai.push(...added); touch();
      fill(told, el("p", {}, el("strong", {}, plural(added.length, "funn", "funn") + " er lagt inn ved koblingene de gjelder" + (got.ideas.length ? ", og " + plural(got.ideas.length, "forslag", "forslag") + " kan prøves" : "") + ". "), "Laben har sjekket at sitatene står i kildene. Den kan ikke sjekke om KI-en har forstått dem riktig. Det må du."),
        got.ideas.map(p => kiFromReader("Forslag fra KI: " + p.name, got.model, on, "", el("div", { class: "text" }, p.ledd.join("\n")), p.pro ? el("p", {}, el("strong", {}, "For: "), p.pro) : null, p.con ? el("p", {}, el("strong", {}, "Mot: "), p.con) : null, el("p", { class: "soft" }, "Bygger på: " + p.rests.join("; ") + "."),
          press("Prøv denne i laben", event => { const rows = M.align(base, p.ledd), ok = addTry({ ...fresh(base, short(p.name, 30)), goal: now().goal, rows, ai: got.found.map(f => ({ ...f, model: got.model, on, about })), by: { model: got.model, on, words: wordsIn(rows) } }); if (ok) { event.target.disabled = true; event.target.textContent = "Lagt inn som eget forsøk"; document.getElementById("lab-endre").scrollIntoView(); } else event.target.after(" Du har " + MOST_TRIES + " forsøk. Slett ett først."); }))),
        got.missing.length ? el("div", {}, el("p", {}, el("strong", {}, "Dette fant den ikke svar på:")), el("ul", {}, got.missing.map(m => el("li", {}, m)))) : "",
        got.held.length ? el("details", {}, el("summary", {}, plural(got.held.length, "punkt", "punkter") + " er holdt utenfor"), el("ul", {}, got.held.map(h => el("li", {}, "«" + short(h.what, 200) + "»: " + h.why + ".")))) : "");
      return got;
    }
    const ask = Object.entries(M.TASKS).map(([id, [words]]) => { const i = el("input", { type: "radio", name: "lab-oppgave", value: id, checked: id === task ? "" : null }); i.addEventListener("change", () => { task = id; }); return el("label", {}, i, " " + words); });
    const copyPack = press("1. Kopier pakken", async event => {
      const button = event.target; button.disabled = true; fill(told, el("p", {}, "Henter tekstene …")); await load(Infinity); button.disabled = false;
      await answered(); const text = packed(), ok = await toClipboard(text); byHand.hidden = ok; if (!ok) { byHand.value = text; byHand.select(); }
      fill(told, el("p", {}, ok ? "Kopiert, " + number(text.length) + " tegn med " + plural(sourcesNow().length, "kilde", "kilder") + ". Lim den inn i KI-en du bruker, og kom tilbake med svaret." : "Nettleseren ville ikke kopiere. Pakken står i boksen under: merk den og kopier selv."));
    }, { class: "primary" });
    const ki = el("section", { class: "group not-in-note", id: "lab-ki" }, el("h2", { class: "small" }, "5. La din egen KI se på det"),
      el("p", {}, "Du får en pakke med forsøket ditt, lovteksten og tekstene som er koblet til den. Lim den inn i Copilot, ChatGPT, Claude, Gemini eller en KI virksomheten din har godkjent. Lim svaret inn her, så legger laben hvert funn på riktig plass. Funn uten et ekte sitat slipper ikke inn."),
      el("p", {}, el("label", { for: "lab-maal" }, "Hva vil du oppnå? (valgfritt, men gir bedre svar)")), goal, el("fieldset", { class: "lab-tasks" }, el("legend", {}, "Hva skal KI-en gjøre?"), ask), el("p", {}, copyPack), byHand,
      el("p", {}, el("label", { for: "lab-svar" }, "2. Svaret fra KI-en")), answer, el("p", {}, press("Les svaret inn i laben", () => { if (!answer.value.trim()) { fill(told, el("p", {}, "Lim inn svaret først.")); return; } if (!takeIn(answer.value).error) answer.value = ""; })), told,
      el("p", { class: "soft" }, "Forvaltningstvilling Norge sender ingenting til noen KI. Du velger selv hvor du limer inn pakken. Bruker du en nettleser med innebygd KI som støtter WebMCP, kan den hente pakken og levere svaret selv når du ber den om det."));
    // An AI in the reader's own browser may take the same two steps, through the same gate (WebMCP, a draft standard: document.modelContext). Where the browser has none, nothing happens.
    function letIn() {
      const host = document.modelContext; if (!host || typeof host.registerTool !== "function") return;
      const stop = new AbortController(), said = text => ({ content: [{ type: "text", text }] }), here = () => ki.isConnected, refused = error => console.info("Lovlab: the browser did not take the tools", error);
      const tools = [{ name: "lovlab_hent_pakken", description: "Gives the reader's draft change to " + whole + ", the texts linked to it, the task and the answer format. In Norwegian. Read-only.", inputSchema: { type: "object", properties: { oppgave: { type: "string", enum: Object.keys(M.TASKS) } } }, annotations: { readOnlyHint: true, untrustedContentHint: true },
        execute: async args => { if (!here()) return said("Lovlab er ikke åpen lenger."); if (args && M.TASKS[args.oppgave]) { task = args.oppgave; ki.querySelector("input[value=" + task + "]").checked = true; } await load(Infinity); await answered(); return said(packed()); } },
      { name: "lovlab_lever_svar", description: "Hands in findings and suggested wordings in the format lovlab_hent_pakken gives. Every quote is checked against the sources. The reader decides what to keep.", inputSchema: { type: "object", properties: { svar: { type: "object" } }, required: ["svar"] },
        execute: async args => { if (!here()) return said("Lovlab er ikke åpen lenger."); await load(Infinity); const got = takeIn(args && args.svar); return said(got.error || got.found.length + " funn og " + got.ideas.length + " forslag er vist for leseren. Holdt utenfor: " + (got.held.map(h => h.what + " (" + h.why + ")").join("; ") || "ingen") + "."); } }];
      for (const t of tools) try { Promise.resolve(host.registerTool(t, { signal: stop.signal })).catch(refused); } catch (error) { /* the draft standard has moved on: copy and paste still work */ }
      window.addEventListener("hashchange", () => stop.abort(), { once: true });
    }

    // ---- fetching the words of the places that point here: a few documents at once, the rest when they are asked for ------------------------
    async function load(most) {
      const docs = new Set(), first = l => l.kind === "ref" && l.target && l.points.includes(null) ? 0 : 1;   // where the address gives no ledd, the words must say it
      const wanted = down.slice().sort((a, b) => first(a) - first(b)).filter(l => { if (!l.doc || l.text !== undefined) return false; if (docs.has(l.doc)) return true; if (docs.size >= most) return false; docs.add(l.doc); return true; }).slice(0, most === Infinity ? 60 : 30);
      loading = true; missed = 0;
      await Promise.all(wanted.map(l => wordsOf(l).catch(error => { missed++; })));
      loading = false; unread = down.some(l => l.doc && l.text === undefined);
      if (map.isConnected) { reckon(); drawMap(); drawEffects(); drawSigns(); drawTries(); }
    }
    const taken = el("p", { role: "status" });
    const paper = () => { const t = now(); return ["Forsøk i Lovlab: " + t.name + ", " + whole, t.by ? plainMark(t) : null, "", t.goal ? "Mål: " + t.goal + "\n" : null, t.by ? "Endringen, foreslått av KI og skrevet som i en endringslov (ikke validert):" : "Endringen, skrevet som i en endringslov (utkast, ikke validert):", "", amended() || "Ingen endring.", "", "Det som må vurderes:", ...(dueNow().length || others().length || fromAi(null).length ? [] : ["Ingen."]), ...dueNow().map(l => { const j = judgementOf(l.key); return "- " + STATE[l.verdict.state][1] + ": " + l.label + (l.sub ? ", " + l.sub : "") + (l.draft ? " [Ikke validert]" : "") + ". " + l.verdict.why.join(" ") + (j.v ? " Min vurdering: " + JUDGED.find(x => x[0] === j.v)[1] + (j.note ? ". " + j.note : "") + "." : "") + fromAi(l.key).map(f => "\n  Fra KI (" + f.model + ", " + day(f.on) + ", ikke validert): " + f.effect + " Sitat: «" + f.quote + "»" + (f.about ? " " + aboutWords(f) : "")).join(""); }), ...(others().length ? ["- " + plural(others().length, "kobling", "koblinger") + " kan være berørt og er ikke listet her."] : []), ...(change.any && (loading || unread || missed) ? ["- Laben har ikke lest alle tekstene som viser hit, så noe som må rettes, kan mangle her."] : []), ...fromAi(null).map(f => "- Fra KI (" + f.model + ", " + day(f.on) + ", ikke validert): " + f.effect + (f.about ? " " + aboutWords(f) : "")), ...(rests().length ? ["", "Hvis paragrafen endres:", ...rests().map(m => "- " + m)] : []), ...(money && money.said().length ? ["", "Statsbudsjettet og kommunenes regnskap, utgifter og inntekter:", ...money.said().map(m => "- " + m)] : []), "", sourceLine()].filter(l => l !== null).join("\n"); };

    reckon();
    const node = [
      st.old ? el("p", { class: "error" }, "Lovteksten er endret siden du lagret forsøkene dine. Laben viser dem mot dagens tekst, så se over dem. ", press("Start på nytt", () => { st.base = base; st.tries = [fresh(base, "Forsøk 1")]; st.old = false; swap(0); })) : null,
      el("div", { class: "lab-cols" },
        el("section", { class: "group", id: "lab-kart" }, el("h2", { class: "small" }, "1. Se hva den henger sammen med"), el("p", { class: "soft" }, "Paragrafen står i midten. Det den bygger på, er over, og det som bygger på den, er under. Trykk på noe for å lese det og gå et steg videre."), map, panel, el("p", { class: "not-in-note" }, follow), reach,
          el("ul", { class: "lab-legend soft", "aria-label": "Tegnforklaring" }, ["break", "read", "maybe", "clear"].map(k => el("li", {}, mark(k), " " + STATE[k][1]))),
          links.length ? null : el("p", {}, "Vi fant ingen koblinger til denne paragrafen i dataene.")),
        el("section", { class: "group not-in-note", id: "lab-endre" }, el("h2", { class: "small" }, "2. Prøv en endring"), el("p", { class: "soft" }, "Skriv rett i teksten. Kartet endrer seg mens du skriver. Det du skriver, blir bare lagret i nettleseren din."), tries, origin, base.length ? editor : el("p", {}, "Vi har ikke teksten til denne paragrafen, så den kan ikke endres her."), signsBox,
          uncounted ? el("p", { class: "soft" }, uncounted) : null)),
      el("section", { class: "group", id: "lab-folger" }, el("h2", { class: "small" }, "3. Vurder det som berøres"), sum, effects, el("p", { class: "soft" }, "«Må rettes» betyr at noe koblingen oppgir, ikke stemmer lenger: leddet, paragrafen eller setningen er borte eller flyttet. Hva endringen betyr i praksis, er det du som vurderer.")),
      d.affected || null, d.own || null,
      money ? money.node : null,
      ki,
      el("section", { class: "group", id: "lab-sammen" }, el("h2", { class: "small" }, "6. Sammenlign og ta med"), compare, wording, el("p", {}, press("Kopier forsøket som tekst", async () => { await answered(); const text = paper(), ok = await toClipboard(text); taken.textContent = ok ? "Kopiert: endringen, det som må vurderes, og vurderingene dine." : "Nettleseren ville ikke kopiere."; }, { class: "primary" })), taken),
    ];
    drawEditor(); drawMap(); drawEffects(); drawSigns(); drawTries();
    const start = () => { letIn(); powersOf(s, links).then(p => { if (p.length) for (const l of links) if (l.kind === "basis") l.powers = p; }).catch(error => { for (const l of links) if (l.kind === "basis") l.notFetched = true; }).then(() => load(FIRST_DOCUMENTS)); };
    return { node, start };
  }
  return { bench, keptSections, linksOf, powersOf, STATE, press, area, changedWords, fill, mark, upper, plural };   // the last ones are also the field page's (lab_field.js)
})();
