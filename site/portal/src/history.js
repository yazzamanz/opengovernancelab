// ---- what a section said before it changed, and what has changed since the reader was here (issue #466) -------------
// The build keeps the wording a change replaces, from the first night the keeping began and not before (docs/contract).
// The days are the days our copy of Lovdata's file changed: not the day an amendment was passed or took effect. The page
// says so, and it never says that something is unchanged before that first day.
//
// The difference between two wordings, word by word: [["same" | "out" | "in", words], …], or null when the two are so long
// that comparing them would hold the page up. Then both stand whole.
const DIFF_MOST = 4e6;
function wordDiff(before, after) {
  const cut = text => String(text || "").match(/\s+|[^\s]+/g) || [], a = cut(before), b = cut(after);
  let start = 0, enda = a.length, endb = b.length;
  while (start < enda && start < endb && a[start] === b[start]) start++;
  while (enda > start && endb > start && a[enda - 1] === b[endb - 1]) { enda--; endb--; }
  const x = a.slice(start, enda), y = b.slice(start, endb), wide = y.length + 1;
  if (x.length * y.length > DIFF_MOST) return null;
  const longest = new Uint32Array((x.length + 1) * wide);   // the longest run of words the two share, from each place on
  for (let i = x.length - 1; i >= 0; i--) for (let j = y.length - 1; j >= 0; j--)
    longest[i * wide + j] = x[i] === y[j] ? longest[(i + 1) * wide + j + 1] + 1 : Math.max(longest[(i + 1) * wide + j], longest[i * wide + j + 1]);
  const out = [], put = (kind, word) => { const last = out[out.length - 1]; if (last && last[0] === kind) last[1] += word; else out.push([kind, word]); };
  for (const w of a.slice(0, start)) put("same", w);
  let i = 0, j = 0;
  while (i < x.length || j < y.length) {
    if (i < x.length && j < y.length && x[i] === y[j]) { put("same", x[i]); i++; j++; }
    else if (j >= y.length || (i < x.length && longest[(i + 1) * wide + j] >= longest[i * wide + j + 1])) put("out", x[i++]);
    else put("in", y[j++]);
  }
  for (const w of a.slice(enda)) put("same", w);
  // A lone space between two changed words belongs to both, so that a phrase that was replaced reads as one.
  const joined = [];
  for (let k = 0; k < out.length; k++) {
    const [kind, words] = out[k];
    if (kind === "same" && !words.trim() && !words.includes("\n") && k && out[k + 1]) { joined.push(["out", words], ["in", words]); continue; }
    joined.push([kind, words]);
  }
  const merged = [];
  let outs = "", ins = "";
  const flush = () => { if (outs.trim()) merged.push(["out", outs]); else if (outs && !ins) merged.push(["same", outs]); if (ins.trim()) merged.push(["in", ins]); else if (ins && !outs.trim()) merged.push(["same", ins]); outs = ins = ""; };
  for (const [kind, words] of joined) { if (kind === "out") outs += words; else if (kind === "in") ins += words; else { flush(); merged.push([kind, words]); } }
  flush();
  return merged;
}
function diffText(before, after) {
  const parts = wordDiff(before, after);
  if (!parts) return el("div", {}, el("h4", {}, "Før"), el("div", { class: "text" }, before), el("h4", {}, "Etter"), el("div", { class: "text" }, after));
  return el("div", { class: "text difftext" }, parts.map(([kind, words]) => kind === "same" ? words : el(kind === "out" ? "del" : "ins", {}, words)));
}
// The block on a section's page. `kept` is { since, versions }, newest first; null or none: nothing is shown and nothing is claimed.
function earlierWordings(kept, now) {
  const versions = kept ? kept.versions.filter(v => !v.section_gone) : [];
  if (!versions.length) return null;
  const after = i => i ? versions[i - 1] : now;
  return el("details", { class: "lawtext earlier" }, el("summary", {}, "Hva som er endret i teksten (" + number(versions.length) + ")"),
    el("div", { class: "earlier-in" }, el("p", {}, el("del", {}, "Gjennomstreket"), " er tatt ut. ", el("ins", {}, "Understreket"), " er satt inn."),
      versions.map((v, i) => el("section", {}, el("h3", {}, "Endret " + day(v.seen_replaced_on)),
        v.our_reader_changed ? el("p", {}, el("strong", {}, "Les med forbehold. "), "Programmet vårt begynte å lese lovteksten på en ny måte samme natt. Noe av forskjellen kan komme fra oss og ikke fra loven.") : null,
        v.title !== after(i).title ? el("p", {}, "Tittelen: ", (wordDiff(v.title || "", after(i).title || "") || []).map(([kind, words]) => kind === "same" ? words : el(kind === "out" ? "del" : "ins", {}, words))) : null,
        diffText(v.text, after(i).text))),
      el("p", { class: "soft" }, "Datoen er dagen Lovdatas fil var ny hos oss. Det er ikke nødvendigvis dagen endringen ble vedtatt eller begynte å gjelde. Vi har tatt vare på teksten siden " + day(kept.since) + ". Hva som ble endret før det, vises ikke her.")));
}
// ---- "Siden sist": on the start page, what has changed in the pages the reader has looked at ----------------------------
// The browser remembers which day's law the reader saw last. Nothing leaves it. Within one visit the list stays as it was.
const LAST_LAW = "siste-lovdag";
function sinceWhen(lawDay) {
  let base = null;
  try { base = sessionStorage.getItem("lovgraf." + LAST_LAW); } catch (error) { /* asked again below */ }
  if (base === null) { base = keep.get(LAST_LAW) || ""; try { sessionStorage.setItem("lovgraf." + LAST_LAW, base); } catch (error) { /* kept for this page only */ } }
  keep.set(LAST_LAW, lawDay);
  return base;
}
// What the reader has looked at: sections and laws by their id, and a service by the sections it is read from.
function lookedAt(pages, types) {
  const sections = new Map(), documents = new Map(), plainly = text => { try { return decodeURIComponent(text); } catch (error) { return ""; } };
  for (const p of pages) { const [name, first] = p.hash.slice(1).split("/"), id = plainly(first || "");
    if ((name === "section" || name === "lab") && !sections.has(id)) sections.set(id, { label: p.label.replace(/^Lab: /, ""), why: null });
    if ((name === "document" || name === "duties-doc") && !documents.has(id)) documents.set(id, { label: p.label });
    if (name === "service-type") for (const t of types.filter(x => x.id === id)) for (const b of t.legal_basis) if (b.section_id && !sections.has(b.section_id))
      sections.set(b.section_id, { label: sectionHead(b.section_number) + " " + docName(b.document_title, b.document_short_title), why: t.label }); }
  return { sections, documents };
}
// The changes after `base` that touch them, newest first, each once with its last day.
function changedSince(days, base, looked) {
  const found = new Map(), note = (key, row) => { if (!found.has(key)) found.set(key, row); };
  for (const d of days.filter(x => x.day > base)) {
    for (const [doc, ids] of Object.entries(d.changed)) {
      for (const id of ids) if (looked.sections.has(id)) note(id, { day: d.day, section: id, ...looked.sections.get(id) });
      if (looked.documents.has(doc)) { note(doc, { day: d.day, document: doc, ids: new Set(), ...looked.documents.get(doc) }); for (const id of ids) found.get(doc).ids.add(id); }   // a section that changed twice is one
    }
    for (const [doc, ids] of Object.entries(d.gone)) for (const id of ids) if (looked.sections.has(id)) note(id, { day: d.day, gone: doc, ...looked.sections.get(id) });
  }
  return [...found.values()];
}
function sinceBlock(kept, base, looked) {
  if (!base || !(looked.sections.size || looked.documents.size)) return null;   // a first visit has nothing to compare with
  const from = base < kept.since ? kept.since : base, rows = changedSince(kept.days, from, looked);
  return el("section", { class: "block since", "aria-labelledby": "siden-tittel" }, el("h2", { id: "siden-tittel" }, "Siden " + day(from)),
    rows.length ? el("p", {}, (rows.length === 1 ? "Én endring" : number(rows.length) + " endringer") + " i lovteksten i det du sist har sett på:")
      : el("p", {}, "Vi har ikke sett noen endring i lovteksten i det du sist har sett på."),
    rows.length ? el("ul", { class: "list" }, rows.map(r => el("li", {},
      r.gone ? [r.label, el("div", {}, "Står ikke lenger under dette nummeret. Den kan ha fått et nytt. ", link("document/" + enc(r.gone), "Se i loven"))]
        : r.section ? [link("section/" + enc(r.section), r.label), el("div", {}, "Teksten er endret. ", link("section/" + enc(r.section), "Se hva som er nytt"))]
          : [link("document/" + enc(r.document), r.label), el("div", {}, r.ids.size === 1 ? "Én paragraf er endret." : number(r.ids.size) + " paragrafer er endret.")],
      r.why ? el("div", { class: "soft" }, "Tjenesten «" + r.why + "» bygger på den, slik vi leser loven. ", notReviewed()) : null,
      el("div", { class: "soft" }, "Endret hos oss " + day(r.day))))) : null,
    el("p", { class: "soft" }, "Gjelder de siste sidene du har åpnet. Datoen er dagen Lovdatas fil var ny hos oss, ikke nødvendigvis dagen endringen begynte å gjelde. Bare nettleseren din husker hva du har sett på."));
}
// Drawn into its place when the answers are there; a build without a history shows nothing.
async function sinceLast(place, body) {
  const pages = seen(), dates = (body && body.build.law_data_as_of) || {}, oldest = [dates.laws, dates.regulations].filter(Boolean).map(d => d.slice(0, 10)).sort()[0];
  if (!oldest) return;
  const base = sinceWhen(oldest);   // of the two packs' days the older: a change told twice is better than one that is missed
  if (!base || !pages.length) return;
  const kept = await api("/section-versions").catch(notThere);
  if (!kept) return;
  const types = pages.some(p => p.hash.startsWith("#service-type/")) ? await api("/service-types").catch(notThere) : null;
  const drawn = sinceBlock(kept.data, base, lookedAt(pages, types ? types.data : []));
  if (drawn) place.replaceChildren(drawn);
}
