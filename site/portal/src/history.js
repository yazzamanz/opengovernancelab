// ---- what a section said before it changed, and what has changed since the reader was here (issue #466) -------------
// The build keeps the wording a change replaces, from the first night the keeping began and not before (docs/contract).
// The days are the days our copy of Lovdata's file changed: not the day an amendment was passed or took effect. The page
// says so, and it never says that something is unchanged before that first day.
//
// The difference between two wordings, word by word: [["same" | "out" | "in", words], …], or null when the two are so long
// that comparing them would hold the page up. Then both stand whole.
const DIFF_MOST = 2e7;   // some 4,000 words against 4,000; each cell is two bytes, and the shorter run is never over 4,500
function wordDiff(before, after) {
  const cut = text => String(text || "").match(/\s+|[^\s]+/g) || [], a = cut(before), b = cut(after);
  let start = 0, enda = a.length, endb = b.length;
  while (start < enda && start < endb && a[start] === b[start]) start++;
  while (enda > start && endb > start && a[enda - 1] === b[endb - 1]) { enda--; endb--; }
  const x = a.slice(start, enda), y = b.slice(start, endb), wide = y.length + 1;
  if (x.length * y.length > DIFF_MOST) return null;
  const longest = new Uint16Array((x.length + 1) * wide);   // the longest run of words the two share, from each place on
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
  // A lone space between two changed words belongs to both, so that a phrase that was replaced reads as one. Nothing is
  // dropped: the old wording is "same" and "out" put together, the new one "same" and "in", to the letter (a test holds it).
  const merged = [], add = (kind, words) => { const last = merged[merged.length - 1]; if (!words) return; if (last && last[0] === kind) last[1] += words; else merged.push([kind, words]); };
  let outs = "", ins = "";
  const flush = () => { if (outs === ins) add("same", outs); else { add("out", outs); add("in", ins); } outs = ins = ""; };
  out.forEach(([kind, words], k) => {
    if (kind === "out") outs += words; else if (kind === "in") ins += words;
    else if (!words.trim() && !words.includes("\n") && k && out[k + 1]) { outs += words; ins += words; }
    else { flush(); add("same", words); }
  });
  flush();
  return merged;
}
// A part that was taken out or put in, said in a word for those who do not see the line. A line break is shown as ¶, for where
// one goes the parts of a section can be counted in another way.
function changedPart(kind, words) {
  if (kind === "same" || (!words.trim() && !words.includes("\n"))) return words;   // a space more or less is nothing to show
  const shown = words.replace(/\n/g, "¶\n");
  return el(kind === "out" ? "del" : "ins", {}, el("span", { class: "unseen" }, kind === "out" ? "tatt ut: " : "satt inn: "), words.trim() ? shown : kind === "out" ? "¶ " : shown);
}
function diffText(before, after) {
  const parts = wordDiff(before, after);
  if (!parts) return el("div", {}, el("h4", {}, "Før"), el("div", { class: "text" }, before), el("h4", {}, "Etter"), el("div", { class: "text" }, after));
  return [parts.some(([kind, words]) => kind !== "same" && words.includes("\n")) ? el("p", { class: "soft" }, "¶ er et linjeskift.") : null,
    el("div", { class: "text difftext" }, parts.map(([kind, words]) => changedPart(kind, words)))];
}
// The block on a section's page. `kept` is { since, versions }, newest first; null or none: nothing is shown and nothing is claimed.
function earlierWordings(kept, now) {
  const versions = kept ? kept.versions.filter(v => !v.section_gone) : [];
  if (!versions.length) return null;
  const after = i => i ? versions[i - 1] : now;
  return el("details", { class: "lawtext earlier" }, el("summary", {}, "Hva som er endret i teksten (" + number(versions.length) + ")"),
    el("div", { class: "earlier-in" }, el("p", { class: "difflegend" }, el("del", {}, "Gjennomstreket"), " er tatt ut. ", el("ins", {}, "Understreket"), " er satt inn."),
      versions.map((v, i) => el("section", {}, el("h3", {}, "Endret hos oss " + day(v.seen_replaced_on)),
        v.our_reader_changed ? el("p", {}, el("strong", {}, "Les med forbehold. "), "Programmet vårt begynte å lese lovteksten på en ny måte samme natt. Noe av forskjellen kan komme fra oss og ikke fra loven.") : null,
        v.title !== after(i).title ? el("p", {}, "Tittelen: ", (wordDiff(v.title || "", after(i).title || "") || []).map(([kind, words]) => changedPart(kind, words))) : null,
        diffText(v.text, after(i).text))),
      el("p", { class: "soft" }, "Datoen er dagen Lovdatas fil var ny hos oss. Det er ikke nødvendigvis dagen endringen ble vedtatt eller begynte å gjelde. Vi har tatt vare på teksten siden " + day(kept.since) + ". Hva som ble endret før det, vises ikke her." + (now.kind === "law" ? " Hvilke lover som har endret paragrafen, står under «Paragrafens historikk»." : ""))));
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
    if ((name === "section" || name === "lab" && id !== "scenario" && id !== "felt") && !sections.has(id)) sections.set(id, { label: p.label.replace(/^Lab: /, ""), why: null });
    if ((name === "document" || name === "duties-doc") && !documents.has(id)) documents.set(id, { label: p.label });
    if (name === "service-type") for (const t of types.filter(x => x.id === id)) for (const b of t.legal_basis) if (b.section_id && !sections.has(b.section_id))
      sections.set(b.section_id, { label: sectionHead(b.section_number) + " " + docName(b.document_title, b.document_short_title), why: t.label, by: t }); }
  return { sections, documents };
}
// The changes after `base` in what the reader has looked at. One section is one change, also when both it and its law were
// looked at, and the last thing that happened to it is what is told. A document that has left the data is one change, whole.
// { rows: what to show, count: how many changes }.
// A section's id has a date and a number, and a law and a regulation can share both. So a looked-at section carries the
// document it stands in (`doc`, from the section's own answer; null when it stands nowhere now), and what happened to the
// same id in another document is not told as its own.
const sameNumber = (section, doc) => section.split(":")[1] === doc.split(":").slice(1).join(":");
const mayBeIn = (own, doc) => own.doc === null || own.doc === doc;
function changedSince(days, base, looked) {
  const sections = new Map(), gone = new Map(), back = new Map(), returned = new Map(), rows = [];
  for (const d of days.filter(x => x.day > base)) {   // newest first
    for (const doc of d.new_documents) if (!gone.has(doc) && !back.has(doc)) back.set(doc, d.day);
    for (const doc of d.gone_documents) if (back.has(doc)) returned.set(doc, back.get(doc)); else if (!gone.has(doc)) gone.set(doc, d.day);
    for (const kind of ["changed", "new", "gone"]) for (const [doc, ids] of Object.entries(d[kind])) for (const id of ids) {
      const own = looked.sections.get(id), key = doc + " " + id;
      if (((own && mayBeIn(own, doc)) || looked.documents.has(doc)) && !sections.has(key)) sections.set(key, { id, kind, doc, day: d.day, own: own && mayBeIn(own, doc) ? own : null });
    }
  }
  let count = 0;
  // A section that stands nowhere now, that one document lost, while another with the same date and number left whole: nobody
  // can tell from the id which of the two the reader looked at. It is told once, in words that are true of both.
  const lost = [...sections.values()].filter(x => x.kind === "gone" && x.own && x.own.doc === null), told = new Set();
  const lostElsewhere = (id, doc) => lost.some(x => x.id === id && x.doc !== doc);
  // A whole document that left, or that left and came back: told for the document, and for a section looked at in it.
  const whole = (docs, field, inIt) => { for (const [doc, when] of docs) {
    const own = looked.documents.get(doc), inside = [...looked.sections].filter(([id, x]) => sameNumber(id, doc) && !told.has(id) && inIt(x, doc, id));
    if (!own && !inside.length) continue;
    for (const [id] of inside) told.add(id);
    count += 1; rows.push({ [field]: doc, day: when, label: own ? own.label : inside.map(([, x]) => x.label).join(", ") });
    for (const [key, x] of [...sections]) if (x.doc === doc) sections.delete(key);
  } };
  whole(gone, "left", (x, doc, id) => x.doc === null && !lostElsewhere(id, doc));
  whole(returned, "returned", (x, doc) => x.doc === doc);
  for (const [key, x] of [...sections]) if (x.own) { count += 1; rows.push({ section: x.id, kind: x.kind, doc: x.doc, day: x.day, label: x.own.label, why: x.own.why, by: x.own.by,
    unsure: x.own.doc === null && x.kind === "gone" && [...gone.keys()].some(doc => doc !== x.doc && sameNumber(x.id, doc)) }); sections.delete(key); }
  for (const [doc, own] of looked.documents) {
    const mine = [...sections.values()].filter(x => x.doc === doc); if (!mine.length) continue;
    const of = kind => mine.filter(x => x.kind === kind).length, others = rows.some(x => x.section && x.doc === doc);
    count += mine.length; rows.push({ document: doc, day: mine.map(x => x.day).sort().pop(), changed: of("changed"), added: of("new"), gone: of("gone"), others, label: own.label });
  }
  return { rows: rows.sort((x, y) => (x.day < y.day ? 1 : x.day > y.day ? -1 : 0)), count };
}
// Which of the looked-at sections the days say anything about; only these are asked for.
const spokenOf = (days, base, looked) => [...looked.sections.keys()].filter(id => days.some(d => d.day > base && (["changed", "new", "gone"].some(kind => Object.values(d[kind]).some(ids => ids.includes(id)))
  || [...d.gone_documents, ...d.new_documents].some(doc => sameNumber(id, doc)))));
const howMany = (n, one, many) => n ? (n === 1 ? one : number(n) + " " + many) : null;
function sinceRow(r) {
  if (r.left) return [r.label, el("div", {}, "Loven eller forskriften er ikke lenger i Lovdatas samling hos oss. Vi vet ikke hvorfor.")];
  if (r.returned) return [r.label, el("div", {}, "Var borte fra samlingen hos oss en tid og er tilbake. Vi vet ikke om teksten er endret.")];
  if (r.document) return [link("document/" + enc(r.document), r.label), el("div", {}, [howMany(r.changed, "Én paragraf er endret", "paragrafer er endret"), howMany(r.added, "Én paragraf er ny", "paragrafer er nye"),
    howMany(r.gone, "Ett paragrafnummer er borte, og paragrafen kan ha fått et nytt", "paragrafnumre er borte, og paragrafene kan ha fått nye")].filter(Boolean).join(". ") + "." + (r.others ? " I tillegg til paragrafene du ser i listen her." : ""))];
  if (r.unsure) return [r.label, el("div", {}, "Står ikke lenger i samlingen hos oss under dette nummeret. Vi vet ikke om det er paragrafen som er borte, eller hele loven eller forskriften.")];
  if (r.kind === "gone") return [r.label, el("div", {}, "Står ikke lenger under dette nummeret. Den kan ha fått et nytt. ", link("document/" + enc(r.doc), "Se i loven"))];
  return [link("section/" + enc(r.section), r.label), el("div", {}, r.kind === "new" ? "Er ny eller tilbake under dette nummeret." : "Teksten er endret. ", r.kind === "new" ? null : link("section/" + enc(r.section), "Se hva som er nytt"))];
}
function sinceBlock(kept, base, looked) {
  if (!base || !(looked.sections.size || looked.documents.size)) return null;   // a first visit has nothing to compare with
  const from = base < kept.since ? kept.since : base, { rows, count } = changedSince(kept.days, from, looked);
  return el("section", { class: "block since", "aria-labelledby": "siden-tittel" }, el("h2", { id: "siden-tittel" }, "Siden " + day(from)),
    rows.length ? el("p", {}, (count === 1 ? "Én endring" : number(count) + " endringer") + " i det du sist har sett på:")
      : el("p", {}, "Vi har ikke sett noen endring i lovteksten i det du sist har sett på."),
    rows.length ? el("ul", { class: "list" }, rows.map(r => el("li", {}, sinceRow(r),
      r.why ? el("div", { class: "soft" }, "Tjenesten «" + r.why + "» bygger på den, slik KI har lest loven. ", typesByAi([r.by])) : null,
      el("div", { class: "soft" }, "Endret hos oss " + day(r.day))))) : null,
    el("p", { class: "soft" }, "Gjelder de siste sidene du har åpnet. Datoen er dagen Lovdatas fil var ny hos oss, ikke nødvendigvis dagen endringen begynte å gjelde. "
      + (rows.length ? "En forskjell kan også komme av at programmet vårt leser teksten på en ny måte. Det står i så fall på paragrafens side. " : "") + "Bare nettleseren din husker hva du har sett på."));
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
  const looked = lookedAt(pages, types ? types.data : []);
  await Promise.all(spokenOf(kept.data.days, base, looked).map(async id => { const now = await api("/sections/" + enc(id)).catch(notThere); looked.sections.get(id).doc = now ? now.data.document.id : null; }));
  const drawn = sinceBlock(kept.data, base, looked);
  if (drawn) place.replaceChildren(drawn);
}
