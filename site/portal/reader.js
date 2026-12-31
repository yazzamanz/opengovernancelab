"use strict";
// What the portal page reads its data with. Two ways, the same answers:
//   serverApi  asks the read API under /v1 at the page's own address;
//   staticApi  reads one build written out as plain files under data/ (`ogl_publish export`), for a host that serves
//              files only. Each of its answers has the shape of the API route of the same name.
// The page calls api(path, params) and does not know which of the two answered. Nothing here touches the page itself,
// so the same file is run by the test that compares the two ways on one build (tests/test_portal_reader.py).
// The API is the one at the page's own address; a link cannot point the page at another server.
const API = "/v1";

// A request that did not get through is not the same as data that is not there (issue #449). A server fault (5xx), a
// network fault and an answer that cannot be read give an error marked `failed`; the page then says that it could not
// fetch, and never that something "is not in the data". A 404 and the reader's own "this build has no ..." are not marked.
const FAILED_WORDS = "Vi fikk ikke hentet dataene akkurat nå.";
function failed(what) { const error = new Error(FAILED_WORDS); error.failed = true; error.what = what; return error; }
const missing = words => error => { if (error && error.failed) throw error; throw new Error(words); };   // a file a build may lack: its words only when it is truly not there
// A fault in passing is tried once more before the reader is told. A 404 is an answer and is not tried again.
const FAULTS = [500, 502, 503, 504];
async function request(url, options) {
  const once = () => fetch(url, options).then(r => { if (FAULTS.includes(r.status)) throw failed(url + " " + r.status); return r; }, () => { throw failed(url); });
  return once().catch(() => new Promise(done => setTimeout(done, 400)).then(once));
}
async function serverApi(path, params) {
  const query = new URLSearchParams(Object.entries(params || {}).filter(([, v]) => v !== null && v !== undefined && v !== ""));
  const response = await request(API + path + (query.size ? "?" + query : ""));
  const body = await response.json().catch(() => { if (response.status === 404) return {}; throw failed(path); });   // a 404 is an answer, also as a page of HTML
  if (!response.ok) throw new Error(body.error ? body.error.message : response.statusText || "Fant ikke " + path);
  return body;
}

// ---- the same answers read from plain files (a static host: Cloudflare Pages, Netlify) -------------------
// The folder "data/" is one build written out by `ogl_publish export`. Each function below gives the page what
// the API route of the same name gives, so the views do not know which of the two they read.
const files = new Map();
function file(name) {
  // A file that could not be fetched is not kept: the next ask tries again. Only a 404 says that the file is not there.
  if (!files.has(name)) files.set(name, request("data/" + name).then(r => { if (r.status === 404) throw new Error("Fant ikke " + name); if (!r.ok) throw failed(name + " " + r.status); return r.json().catch(() => { throw failed(name); }); }).catch(error => { if (error.failed) files.delete(name); throw error; }));
  return files.get(name);
}
async function versionDays() {
  if (!(await file("build.json")).has_section_history) throw new Error("Dette bygget har ikke tatt vare på tidligere ordlyd");
  return file("section_versions.json");
}
const fileName = id => id.replace(/:/g, "-");
let catalogue = null;
async function documents() {
  if (!catalogue) {
    const rows = await file("documents.json");
    catalogue = { rows, byId: new Map(rows.map((r, i) => [r[0], i])) };
  }
  return catalogue;
}
async function envelope(data, kind, page, extraCaveats) {
  const build = await file("build.json");
  return { data, build: build.build, provenance: build.provenance[kind] || build.provenance.law_graph,
           statements: build.statements[kind] || { link_class: null, review_status: null },
           caveats: [...(extraCaveats || []).map(c => c[0]), ...(build.caveats[kind] || [])],
           caveats_nb: [...(extraCaveats || []).map(c => c[1]), ...(build.caveats_nb[kind] || [])],
           caveats_nb_short: [...(extraCaveats || []).map(c => c[2]), ...(build.caveats_nb_short[kind] || [])], ...(page ? { page } : {}) };
}
// An answer that holds a decree from Lovtidend on entry into force names that source and its caveat too (issue #283).
const documentHasDecrees = d => !!(d.in_force_decrees || (d.will_be_repealed_by || []).some(r => r.in_force_decree));
// The caveat stands first, or last where the API puts it after the caveats on the rows themselves (issue #425).
async function withDecrees(body, any, last) {
  if (!any) return body;
  const build = await file("build.json"), more = build.provenance.in_force_decrees || [];
  const added = name => { const said = build[name].in_force_decrees || []; return last ? [...body[name], ...said] : [...said, ...body[name]]; };
  return { ...body, provenance: [...body.provenance, ...more].sort((x, y) => (x.input < y.input ? -1 : 1)),
           caveats: added("caveats"), caveats_nb: added("caveats_nb"), caveats_nb_short: added("caveats_nb_short") };
}
function paged(rows, params) {
  const limit = Number(params.limit || 50), start = Number(params.after || 0);
  return [rows.slice(start, start + limit), { limit, next_after: start + limit < rows.length ? String(start + limit) : null }];
}
// Every file names the build it was written from. A file kept from an older build by a cache would mix two builds in
// one view, so it is refused and the reader is asked to load the page again.
async function sameBuild(value, name) {
  const build = await file("build.json");
  if (value && value.build && value.build !== build.build.id) throw new Error("Filen " + name + " er fra et annet bygg enn resten av siden. Last siden på nytt.");
  return value;
}
// What every outside link answered is in parts, which link_status.json names (issue #1056). Rows that do not add up are from two builds.
async function linkStatusRows() {
  const index = await file("link_status.json");
  const rows = (await Promise.all((index.parts || []).map(p => file(p.file.replace(/^data\//, ""))))).flat();
  if (rows.length !== index.links) throw new Error("Filene med svarene fra lenkene er fra to ulike bygg. Last siden på nytt.");
  return rows;
}
async function documentFileByName(id) { const name = "doc/" + fileName(id) + ".json"; return sameBuild(await file(name), name); }
async function documentFile(id) {
  const docs = await documents();
  if (!docs.byId.has(id)) throw new Error("Ingen lov eller forskrift har id " + id + " i dette bygget");
  return documentFileByName(id);
}
// What rests on these sections together, each service, regulation, form and place counted once: the same rule as ogl_publish.consequence.answer_of.
// `documents` are those the sections stand in. For a whole document what names it as a whole is counted with the rest, the services of the regulations
// issued under it as a whole too (issue #1168); for sections it is told apart.
function restTogether(held, sections, places, known, documents = [], whole = false) {
  const HOW = ["under", "whole", "basis", "refers"], duties = { kommune: 0, fylkeskommune: 0 }, direct = new Map(), further = new Map(), regulations = new Set(), forms = new Set(), order = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
  for (const id of sections) {
    const h = held[id] || {};
    for (const level of h.levels || []) duties[level] += 1;
    for (const [service, by, model, version, written_on] of h.services || []) direct.set(service, [...(direct.get(service) || []), { section_id: id, by, generated_by: { model, version }, written_on, review_status: "unreviewed" }]);
    for (const r of h.regulations || []) regulations.add(r);
    for (const f of h.forms || []) forms.add(f);
  }
  const named = kind => documents.flatMap(d => (held[d] || {})[kind] || []);
  if (whole) { for (const r of named("regulations")) regulations.add(r); for (const f of named("forms")) forms.add(f); }
  const apart = (kind, counted) => [...new Set(named(kind).filter(x => !counted.has(x)))].sort();
  for (const id of whole ? [...sections, ...documents] : sections) for (const [service, how, links, through_document_id, through_section_id, model, version, written_on] of (held[id] || {}).further || []) {
    if (direct.has(service)) continue;
    const nearest = { how, through_document_id, through_section_id, generated_by: { model, version }, written_on, review_status: "unreviewed" }, row = further.get(service) || { links: 0, ...nearest };
    row.links += links;
    if (HOW.indexOf(how) < HOW.indexOf(row.how)) Object.assign(row, nearest);
    further.set(service, row);
  }
  for (const id of sections) places.delete(id);
  return { sections: sections.length, duties, services: [...direct].sort((x, y) => y[1].length - x[1].length || order(x[0], y[0])).map(([s, on]) => ({ ...known[s], sections: on })),
    further: [...further].sort((x, y) => HOW.indexOf(x[1].how) - HOW.indexOf(y[1].how) || y[1].links - x[1].links || order(x[0], y[0])).map(([s, row]) => ({ ...known[s], ...row })),
    regulations: [...regulations].sort(), forms: [...forms].sort(), places: places.size,
    naming_the_whole: { documents: whole ? [] : [...documents].sort(), regulations: apart("regulations", regulations), forms: apart("forms", forms) } };
}
async function documentOfSection(id) {  // a section id names the date and number, not whether it is a law or a regulation
  const lov = id.split(":")[1], docs = await documents();
  for (const candidate of ["law:" + lov, "forskrift:" + lov]) {
    if (!docs.byId.has(candidate)) continue;
    const doc = await documentFileByName(candidate);
    const found = doc.sections.find(s => s.id === id);
    if (found) return [doc, found];
  }
  throw new Error("Ingen paragraf har id " + id + " i dette bygget");
}
async function referenceRows(doc, rows, incoming) {
  const docs = await documents();
  const title = id => { const r = docs.rows[docs.byId.get(id)]; return r ? [r[3], r[4]] : [id, null]; };
  const numberOf = new Map(doc.sections.map(s => [s.id, s.number]));
  const own = doc.document;
  return rows.map(r => {
    if (incoming) {
      const [type, fromDoc, fromSection, fromNumber, toId, evidence, ownNumber, place] = r;
      const [t, st] = title(fromDoc);
      return { type, evidence, own_section_number: ownNumber ?? null, place: place ?? null, from_document_id: fromDoc, from_document_title: t, from_document_short_title: st, from_section_id: fromSection,
               from_section_number: fromNumber, to_id: toId, to_kind: numberOf.has(toId) ? "section" : own.kind, to_document_id: own.id,
               to_document_title: own.title, to_document_short_title: own.short_title, to_section_number: numberOf.get(toId) ?? null };
    }
    const [type, fromSection, toId, toKind, toDoc, toNumber, citation, href, evidence, ownNumber, place] = r;
    const [t, st] = toDoc ? title(toDoc) : [null, null];
    return { type, evidence, own_section_number: ownNumber ?? null, place: place ?? null, citation, href, from_document_id: own.id, from_document_title: own.title, from_document_short_title: own.short_title,
             from_section_id: fromSection, from_section_number: numberOf.get(fromSection) ?? null, to_id: toId, to_kind: toKind, to_document_id: toDoc,
             to_document_title: t, to_document_short_title: st, to_section_number: toNumber };
  });
}
async function staticReferences(doc, rows, incoming, params) {
  const totals = {};
  for (const r of rows) totals[r[0]] = (totals[r[0]] || 0) + 1;
  const wanted = params.type ? rows.filter(r => r[0] === params.type) : rows;
  const [slice, page] = paged(wanted, params);
  page.total_by_type = Object.fromEntries(Object.entries(totals).sort());
  return envelope(await referenceRows(doc, slice, incoming), "references", page);
}
const wordsOf = text => (String(text || "").toLowerCase().match(/[\p{L}\p{N}_]+/gu) || []);
const keyOf = (word, n) => { const k = word.slice(0, n); return /^[a-z0-9æøå]+$/.test(k) ? k : "_"; };
const opened = packed => { let n = 0; return packed.map(step => (n += step)); };
// The sections a word stands in. With beginning=true, the sections of every word that begins so: all of them, from
// every file that can hold such a word.
async function sectionsOf(word, beginning) {
  const index = await file("search/index.json");
  if (!beginning) {
    if (index.too_common.includes(word)) return { tooCommon: true, sections: new Set() };
    let name = index.files[keyOf(word, 2)];
    if (name === null) name = word.length >= 3 && keyOf(word, 3) !== "_" ? index.files[keyOf(word, 3)] : index.files[keyOf(word, 2) + "_"];
    const part = name ? await file("search/" + name) : {};
    return { tooCommon: false, sections: new Set(part[word] ? opened(part[word]) : []) };
  }
  // Every file whose words can begin with this: the file of the first two letters, or, where that one is split by the
  // third letter, each of its parts. Words that are not plain letters and digits are in the file "_".
  const two = keyOf(word, 2);
  const names = new Set();
  if (two === "_") names.add(index.files["_"]);
  else if (index.files[two] !== null) names.add(index.files[two]);
  else for (const [key, name] of Object.entries(index.files)) if (name && key.startsWith(two) && key !== two && (word.length < 3 || key === keyOf(word, 3) || key === two + "_")) names.add(name);
  const sections = new Set();
  let words = 0;
  for (const name of names) {
    if (!name) continue;
    const part = await file("search/" + name);
    for (const [w, packed] of Object.entries(part)) if (w.startsWith(word)) { words += 1; for (const n of opened(packed)) sections.add(n); }
  }
  // A too common word that begins so is not in the files; its sections are missing from the answer, and the reader is told.
  const left = index.too_common.filter(w => w.startsWith(word));
  return { tooCommon: false, sections, words, leftOut: left };
}
// The texts outside the sections a word stands in (issue #619): one file per first letter, and no word is left out.
async function textsOf(word, beginning) {
  const name = (await file("search/outside.json")).files[keyOf(word, 1)], part = name ? await file("search/" + name) : {};
  const found = beginning ? Object.entries(part).filter(([w]) => w.startsWith(word)).map(([, packed]) => packed) : Object.hasOwn(part, word) ? [part[word]] : [];
  return { tooCommon: false, sections: new Set(found.flatMap(opened)) };
}
const TITLE_FIRST_AMONG = 3000;
const askedWords = q => { const asked = (q.match(/[\p{L}\p{N}_]+(?:-[\p{L}\p{N}_]+)*\*?/gu) || []).slice(0, 12); if (!asked.length) throw new Error("Skriv minst ett ord"); return asked; };
// The numbers every word asked for stands in, in rising order. `standsIn` says where one word stands; `notes` gets what the reader must know.
async function numbersWith(asked, standsIn, notes) {
  let hits = null;
  for (const raw of asked) {
    const beginning = raw.endsWith("*");
    const parts = wordsOf(raw);  // "helse-og" in the text is two words in the index
    for (const [i, word] of parts.entries()) {
      const last = i === parts.length - 1;
      if (beginning && last && word.length < 2) throw new Error("Skriv minst to bokstaver foran stjernen");
      const found = await standsIn(word, beginning && last);
      if (found.tooCommon) { notes.push(["The word '" + word + "' stands in too many sections to be searched for and was left out.", "Ordet «" + word + "» står i for mange paragrafer til å søkes etter, og er holdt utenfor.", "Ordet «" + word + "» står i for mange paragrafer og er holdt utenfor."]); continue; }
      if (found.leftOut && found.leftOut.length) notes.push(["Words that begin with '" + word + "' and stand in too many sections are not counted: " + found.leftOut.join(", ") + ".", "Ord som begynner med «" + word + "» og står i for mange paragrafer, er ikke regnet med: " + found.leftOut.join(", ") + ".", "Noen ord som begynner med «" + word + "», er ikke regnet med."]);
      hits = hits === null ? found.sections : new Set([...hits].filter(n => found.sections.has(n)));
    }
  }
  return [...(hits || [])].sort((x, y) => x - y);
}
const plainWords = asked => asked.map(w => w.replace(/\*$/, "").toLowerCase());
// Those with the words in the title first; otherwise the order they came in.
function titlesFirst(rows, asked) {
  const inTitle = r => { const t = wordsOf(r.title); return plainWords(asked).filter(w => t.some(x => x === w || (asked.includes(w + "*") && x.startsWith(w)))).length; };
  return rows.sort((x, y) => inTitle(y) - inTitle(x));
}
// Words from the source around the first hit, with the words asked for in square brackets. `skip` are words that were not searched for.
function snippetOf(source, asked, skip = []) {
  const esc = w => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), text = (source || "").replace(/\s+/g, " "), lower = text.toLowerCase();
  let at = -1;
  for (const end of ["(?![\\p{L}\\p{N}_])", ""]) for (const w of plainWords(asked)) if (at < 0 && !skip.includes(w)) at = lower.search(new RegExp("(?<![\\p{L}\\p{N}_])" + esc(w) + end, "u"));   // the word itself before one that only begins so
  if (at < 0) return text.slice(0, 160);
  let from = Math.max(0, at - 70);
  if (from > 0) { const space = text.indexOf(" ", from); if (space >= 0 && space < at) from = space + 1; }  // start at a word, not inside one
  let to = Math.min(text.length, at + 110);
  if (to < text.length) { const space = text.lastIndexOf(" ", to); if (space > at) to = space; }
  let out = (from ? "… " : "") + text.slice(from, to) + (to < text.length ? " …" : "");
  for (const raw of asked) {  // a whole word as asked for; with * also the words that begin so
    const w = esc(raw.replace(/\*$/, "").toLowerCase());
    out = out.replace(new RegExp("(?<![\\p{L}\\p{N}_\\[])(" + w + (raw.endsWith("*") ? "[\\p{L}\\p{N}_]*" : "") + ")(?![\\p{L}\\p{N}_])", "giu"), "[$1]");
  }
  return out;
}
const signNote = q => q.includes("§") ? [["The sign § is not searched for, and a number is found wherever it stands in the text.", "Tegnet § søkes det ikke etter, og et tall finnes hvor som helst i teksten.",
  "Tegnet § søkes det ikke etter; slå opp paragrafen på dokument og nummer."]] : [];
async function searchSections(q, limit) {
  const asked = askedWords(q), notes = signNote(q), numbers = await numbersWith(asked, sectionsOf, notes);
  const index = await file("search/index.json"), docs = await documents();
  const candidates = numbers.slice(0, TITLE_FIRST_AMONG);
  const rows = await Promise.all(candidates.map(async n => {
    const part = await file("search/s-" + Math.floor(n / index.sections_per_file) + ".json");
    const [id, docIndex, number, title] = part[n % index.sections_per_file];
    const d = docs.rows[docIndex];
    return { id, document_id: d[0], document_title: d[3], document_short_title: d[4], document_in_force_state: d[9] ?? null, document_in_force_decree: d[11] ?? null, number, title, status: null, snippet: null };
  }));
  const shown = titlesFirst(rows, asked).slice(0, limit);
  await Promise.all(shown.slice(0, 20).map(async row => {  // words from the source around the first hit, for the first twenty
    const doc = await file("doc/" + fileName(row.document_id) + ".json");
    const section = doc.sections.find(s => s.id === row.id);
    row.status = section ? section.status : null;
    row.snippet = snippetOf(section && section.text, asked, index.too_common);
  }));
  if (numbers.length > shown.length) notes.push([numbers.length + " sections hold all the words; the first " + shown.length + " are shown.", numbers.length + " paragrafer har alle ordene; de første " + shown.length + " vises.", numbers.length + " paragrafer har alle ordene; bare de første " + shown.length + " vises."]);
  if (numbers.length > TITLE_FIRST_AMONG) notes.push(["Sections with the words in the title are put first among the first " + TITLE_FIRST_AMONG + " hits only.", "Paragrafer med ordene i tittelen er satt først bare blant de første " + TITLE_FIRST_AMONG + " treffene.",
    "Ord i tittelen løfter en paragraf fram bare blant de første " + TITLE_FIRST_AMONG + " treffene."]);
  const body = await envelope(shown, "search", null, notes);
  body.total = numbers.length;
  return body;
}
// The texts outside the sections, each with the document it stands in and the headings above it (issue #619).
async function searchOutside(q, limit) {
  const asked = askedWords(q), notes = signNote(q), numbers = await numbersWith(asked, textsOf, notes), index = await file("search/outside.json"), docs = await documents();
  const rows = await Promise.all(numbers.map(async n => {
    const [id, docIndex, title, part, headings_above] = (await file("search/t-" + Math.floor(n / index.texts_per_file) + ".json"))[n % index.texts_per_file], d = docs.rows[docIndex];
    return { id, document_id: d[0], document_title: d[3], document_short_title: d[4], document_in_force_state: d[9] ?? null, document_in_force_decree: d[11] ?? null, title, headings_above, part, snippet: null };
  }));
  const shown = titlesFirst(rows, asked).slice(0, limit);
  await Promise.all(shown.slice(0, 10).map(async row => {  // the words of a long annex are a large file, so only the first ten are fetched
    const name = "outside_text/" + fileName(row.document_id) + ".json"; row.snippet = snippetOf((await sameBuild(await file(name), name)).texts[row.id], asked); }));
  if (numbers.length > shown.length) notes.push([numbers.length + " texts outside the sections hold all the words; the first " + shown.length + " are shown.", numbers.length + " tekster utenfor paragrafene har alle ordene; de første " + shown.length + " vises.", numbers.length + " tekster utenfor paragrafene har ordene; de første " + shown.length + " vises."]);
  const body = await envelope(shown, "search_outside", null, notes);
  body.total = numbers.length;
  return withDecrees(body, shown.some(r => r.document_in_force_decree));
}
// Titles: a word is found as a whole word of the title or short title, or by its beginning with * at the end. That is
// what the API does. The order differs: here documents with the words in the short title come first, then laws before
// regulations, then the shortest titles, since the files have no measure of weight.
async function searchTitles(q, limit) {
  const asked = (q.match(/[\p{L}\p{N}_]+(?:-[\p{L}\p{N}_]+)*\*?/gu) || []).slice(0, 12);
  if (!asked.length) throw new Error("Skriv minst ett ord");
  const docs = await documents();
  const wanted = asked.flatMap(raw => { const parts = wordsOf(raw); return parts.map((w, i) => [w, raw.endsWith("*") && i === parts.length - 1]); });
  const found = [];
  for (const r of docs.rows) {
    const words = wordsOf((r[3] || "") + " " + (r[4] || ""));
    if (!wanted.every(([w, beginning]) => words.some(x => beginning ? x.startsWith(w) : x === w))) continue;
    const short = wordsOf(r[4] || "");
    const inShort = wanted.every(([w, beginning]) => short.some(x => beginning ? x.startsWith(w) : x === w));
    found.push([(inShort ? 0 : 1) * 1e6 + (r[1] === "law" ? 0 : 1) * 1e5 + words.length, r]);  // short title first, then laws, then the shortest title
  }
  found.sort((x, y) => x[0] - y[0] || (x[1][0] < y[1][0] ? -1 : 1));
  const rows = found.slice(0, limit).map(([, r]) => ({ id: r[0], kind: r[1], lov_id: r[2], title: r[3], short_title: r[4], in_force_state: r[9] ?? null, in_force_decree: r[11] ?? null }));
  const notes = found.length > rows.length ? [[found.length + " titles hold all the words; the first " + rows.length + " are shown.", found.length + " titler har alle ordene; de første " + rows.length + " vises.", found.length + " titler har alle ordene; bare de første " + rows.length + " vises."]] : [];
  const build = await file("build.json");  // titles are not read from the word index, so its caveat on too common words is not theirs
  const body = await envelope(rows, build.caveats.search_titles ? "search_titles" : "search", null, notes);
  body.total = found.length;
  return withDecrees(body, rows.some(r => r.in_force_decree));
}
// A citation such as "matloven § 7", "pbl. §§ 11-9 til 11-11" or "kommuneloven kapittel 20" read as the sections and chapters
// it names (issues #223, #253, #323). The same rule as the API's cite and resolve_legal_ref (ogl_ontology/ids/citation.py:
// read_citations, read_places for sections and chapters, chapter_number, unread_words, citation_names, match_names). Words that are not read are given in unread (issue #319).
const CITE_NUMBER = String.raw`\d+(?:-\d+)*(?:[a-zæøå](?![\p{L}\p{N}_])|\s(?![iå]\s+\p{L})[a-zæøå](?![\p{L}\p{N}_]|\.\d))?`;
const CITE_MARKED = new RegExp(String.raw`(§§?)\s*(${CITE_NUMBER})`, "iuy"), CITE_BARE = new RegExp(CITE_NUMBER, "iuy");
const CITE_CHAPTER_MARK = String.raw`(?<![\p{L}\p{N}_])(?:kapit(?:tel(?:et)?|let|lene|ler|la)|kap)(?![\p{L}\p{N}_])\.?\s*`;
const CITE_CHAPTER_AT = new RegExp(CITE_CHAPTER_MARK, "iuy"), CITE_CHAPTERS = new RegExp(CITE_CHAPTER_MARK, "iug");
const CITE_CHAPTER = /(?:\d+(?:-\d+)*|[IVXLC]+)(?:[A-Za-zÆØÅæøå]|\s[A-HJ-Za-hj-zÆØæø](?!\.[\p{L}\p{N}_]))?(?![\p{L}\p{N}_])(?!\.\d)/uy;  // "12 A", "II A"; a Roman number in capitals
const CITE_JOINT = new RegExp(String.raw`\s*(,\s*(?:og|samt|eller)(?![\p{L}\p{N}_])|,|(?:og|samt|eller|til)(?![\p{L}\p{N}_])|[–—]|-(?=\s))\s*`, "iuy");
const CITE_ORDINAL_WORD = "første|fyrste|andre|annet|annen|anna|tredje|fjerde|femte|sjette|sjuende|syvende|åttende|niende|tiende";
const CITE_ORDINAL = String.raw`(?:${CITE_ORDINAL_WORD}|\d+\.)`, CITE_LEDD_NEXT = String.raw`(?:${CITE_ORDINAL_WORD})\s+ledd`;
const CITATION = new RegExp(String.raw`^\s*([^§]+?)[\s,]*(§§?)\s*(${CITE_NUMBER})(?:(?:[\s,.;]|(?=${CITE_LEDD_NEXT}))[\s\S]*)?$`, "iu");
// Two slips after a single §: a dot for the hyphen ("§ 28.10"), and no space before the ledd ("§ 21-4femte ledd").
const CITE_SLIP = new RegExp(String.raw`§\s*(?:(\d+\.\d+(?:[a-zæøå](?![\p{L}\p{N}_]))?)(?![\p{L}\p{N}_-])(?!\.\d|\.?\s*ledd)|(\d+(?:-\d+)*)(?=${CITE_LEDD_NEXT}))`, "iuy");
// A section with no § before it, right after a name ("pbl. 18-1 tredje ledd"): a hyphen in it, and what may follow a section after it (BARE in Python).
const CITE_NO_SIGN = String.raw`(?<=\s)(\d{1,3}(?:-\d+)+(?:[a-zæøå]|\s(?![iå]\s)[a-zæøå](?![\p{L}\p{N}_]))?)(?![\p{L}\p{N}_-])`
  + String.raw`(?=\s*(?:$|[,;:)]|\.(?!\d)|(?:${CITE_ORDINAL}(?:(?:\s*,\s*|\s+og\s+|\s+til\s+)${CITE_ORDINAL})*\s+(?:ledd|punktum)|siste\s+ledd|bokstav|litra|nr|jfr?|og|samt|eller|til)(?![\p{L}\p{N}_])))`;
const CITE_BARE_AT = new RegExp(CITE_NO_SIGN, "iuy"), CITE_BARE_FIRST = new RegExp(CITE_NO_SIGN, "iu");
const CITE_LEDD = new RegExp(String.raw`\s*(?:,\s*|og\s+)?${CITE_ORDINAL}(?:(?:\s*,\s*|\s+og\s+|\s+til\s+)${CITE_ORDINAL})*\s+ledd(?:et)?(?![\p{L}\p{N}_])`, "iuy");
const CITE_LETTER = new RegExp(String.raw`\s*,?\s*(?:(?:bokstav|litra)\s+[a-zæøå](?![\p{L}\p{N}_])\)?|(?<=[\s,])[a-zæøå]\))`, "iuy");
function citeSectionEnd(text, start, end) {  // section_end in Python: "§ 5-4 a)" is point a in § 5-4, but the bracket of "(jf. § 18 c)" closes an earlier one (issue #350)
  const letter = /\s+[a-zæøå]$/iu.exec(text.slice(start, end));
  if (!letter || text[end] !== ")") return end;
  let open = 0;
  for (const sign of text.slice(0, start).match(/[()]/g) || []) open = sign === "(" ? open + 1 : Math.max(0, open - 1);
  return open ? end : start + letter.index;
}
const citeName = text => String(text || "").toLowerCase().replace(/\s+/g, " ").trim().replace(/\.+$/, "").trim();
const citeCompact = n => n.replace(/\s+/g, "").toLowerCase();
function citeRange(first, last) {  // every plain number from one end to the other in one chapter, or null
  const a = /^((?:\d+-)*)(\d+)$/.exec(first), b = /^((?:\d+-)*)(\d+)$/.exec(last);
  if (!a || !b || a[1] !== b[1] || +a[2] >= +b[2] || +b[2] - +a[2] > 200) return null;
  const out = [];
  for (let n = +a[2]; n <= +b[2]; n++) out.push(a[1] + n);
  return out;
}
const citeAt = (pattern, text, at) => { pattern.lastIndex = at; return pattern.exec(text); };
const CITE_LEADING = /^(?:og|samt|eller|med|etter|jfr?)(?![\p{L}\p{N}_])\.?\s*/u;
function citeUnread(text) {  // [what is left when signs and joining words at the ends are cut], or []
  const trim = t => t.replace(/^[ \t\r\n,.;:]+|[ \t\r\n,.;:]+$/g, "");
  let left = trim(text), before;
  do {
    before = left;
    left = trim(left.replace(CITE_LEADING, "").replace(/(\S)\s+(?:og|samt|eller|med|etter|jfr?|i)$/u, "$1"));
  } while (left !== before);
  return /[\p{L}\p{N}_§]/u.test(left) ? [left] : [];
}
const citeChapterKey = n => { const m = /^(\d+)([a-zæøå]?)$/.exec(citeCompact(n)); return m ? [+m[1], m[2]] : null; };  // null for a Roman number
const citeBefore = (a, b) => a[0] - b[0] || (a[1] < b[1] ? -1 : a[1] > b[1] ? 1 : 0);
// The number a citation may give a heading by, or null when the document does not call it a chapter. The heading says so itself
// ("Kapittel V. Om vedtaket", "4. kapitlet."), or it has a figure and a title with no number of its own, since the parser cuts
// "Kapittel 20." from the title. "II. Tilleggspensjon", "II" and "3. Betinget dømte." are no chapters (chapter_number in Python).
function citeChapterNumber(number, title) {
  const found = /^(?:kap)?(\d+(?:-\d+)*|[IVXLC]+)([A-Za-zÆØÅæøå]?)$/.exec(String(number || "").replace(/\s+/g, ""));
  if (!found || found[1] + found[2] === "0") return null;
  const own = found[1] + found[2], t = String(title || "").trim(), written = found[2] ? found[1] + "\\s*" + found[2] : own;  // "28A" is "Kapittel 28 A" in the title
  if (new RegExp(String.raw`^(?:(?:kap|chap)[\p{L}\p{N}_]*\.?\s*${written}|${written}[a-zæøå]{0,4}\.?\s*kap(?:it(?!al)|(?![\p{L}\p{N}_])))`, "iu").test(t)) return own;
  return /^\d/.test(own) && !new RegExp(String.raw`^(?:\d|\p{L}+\.?\s+${written}(?![\p{L}\p{N}_]))`, "u").test(t) ? own : null;
}
function citePlaces(text, at) {  // the sections and chapters from the mark at `at`, or null; a ledd or a letter is read and not given
  let numbers = [], chapters = [], kind = "", listed = false, lastStart = at;
  const range = [], chapterRange = [], uncounted = [];
  for (;;) {
    const joint = kind ? citeAt(CITE_JOINT, text, at) : null;
    if (kind && !joint) break;
    let start = joint ? at + joint[0].length : at;
    const signed = text[start] === "§", heading = signed ? null : citeAt(CITE_CHAPTER_AT, text, start);
    const bare = !kind && !signed && !heading ? citeAt(CITE_BARE_AT, text, start) : null;
    if (!signed && !heading && !listed && !bare) break;
    const now = signed || bare ? "section" : heading ? "chapter" : kind;
    if (heading) start += heading[0].length;
    const slip = signed ? citeAt(CITE_SLIP, text, start) : null;
    const read = bare || slip || citeAt(signed ? CITE_MARKED : now === "chapter" ? CITE_CHAPTER : CITE_BARE, text, start);
    const to = joint && ["til", "–", "—", "-"].includes(joint[1].toLowerCase());
    if (!read || (to && now !== kind)) break;
    if (signed || heading) listed = now === "chapter" || read[1] === "§§" || (listed && kind === "section");
    const end = now === "chapter" || slip ? start + read[0].length : citeSectionEnd(text, start, start + read[0].length);
    if (now === "chapter") {
      const number = read[0].replace(/\s+/g, "");
      if (to) {
        const last = chapters[chapters.length - 1], counted = citeRange(last, number), a = citeChapterKey(last), b = citeChapterKey(number);
        if (a && b && citeBefore(a, b) < 0) chapterRange.push([last, number]);  // read among the document's chapters, so 12A is there too
        else if (!counted) uncounted.push(text.slice(lastStart, end).trim());
        chapters = chapters.concat((counted || [last, number]).slice(1));
      } else chapters.push(number);
    } else {
      const number = citeCompact(slip ? (slip[1] || slip[2]).replace(".", "-") : text.slice(start + (signed ? read[0].length - read[2].length : 0), end)), last = numbers[numbers.length - 1];
      if (to) {
        range.push([last, number]);
        numbers = numbers.concat((citeRange(last, number) || [last, number]).slice(1));
      } else numbers.push(number);
    }
    kind = now; lastStart = start; at = end;
    if (now === "section") {
      for (let more; (more = citeAt(CITE_LEDD, text, at)); ) at += more[0].length;
      const letter = citeAt(CITE_LETTER, text, at);
      if (letter) at += letter[0].length;
    }
  }
  return kind ? { numbers: [...new Set(numbers)], range, chapters: [...new Set(chapters)], chapterRange, unread: [...uncounted, ...citeUnread(text.slice(at))] } : null;
}
// How a query may be read: by its §, with everything before it as the name, or by the first chapter it names. A title may
// itself hold "kapittel 3", so the longest name comes first, and the first name a document has is used.
// "paragraf", "paragrafen" and "par." right before a number are § in readings of their own, and a name that ends in one of them
// is then left out (issue #1096; read_citations in Python).
const CITE_SIGN_IN_WORDS = /(?<![\p{L}\p{N}_])(?:paragraf(?:en)?(?![\p{L}_])|par\.)\s*(?=\d)/giu;
const CITE_ENDS_IN_SIGN_WORD = /(?<![\p{L}\p{N}_])(?:paragraf(?:en)?|par)$/u;
function citeReadings(q) {
  const signed = q.includes("§") ? q : q.replace(CITE_SIGN_IN_WORDS, "§ ");
  return signed === q ? citeReadingsAsTyped(q) : [...citeReadingsAsTyped(q).filter(r => !CITE_ENDS_IN_SIGN_WORD.test(r.name)), ...citeReadingsAsTyped(signed)];
}
function citeReadingsAsTyped(q) {
  const readings = [], add = (name, at) => { const read = citeName(name) ? citePlaces(q, at) : null; if (read) readings.push({ name: citeName(name), ...read }); return read; };
  const found = CITATION.exec(q), sign = q.indexOf("§");
  if (found) add(found[1], sign);  // a name holds no §, so the first § is the citation's
  for (const mark of (sign < 0 ? q : q.slice(0, sign)).matchAll(CITE_CHAPTERS)) if (add(q.slice(0, mark.index).replace(/[ \t\r\n,]+$/, ""), mark.index)) break;
  const bare = CITE_BARE_FIRST.exec(sign < 0 ? q : q.slice(0, sign));  // a section right after the name needs no §
  if (bare) add(q.slice(0, bare.index), bare.index);
  // A joining word before the name is cut ("jf. SAK10 § 6-2") in a reading of its own, after the others.
  return readings.concat(readings.map(r => ({ ...r, name: citeName(r.name.replace(CITE_LEADING, "")) })).filter((r, i) => r.name && r.name !== readings[i].name));
}
const unbracket = text => String(text || "").replace(/\s*\([^()]*\)\s*$/, "");
const CITE_AND_MORE = /[\s,]+m\.?\s?(?:m|v|fl)\.?\s*$/i;  // "m.m.", "mv." and the like at the end of a title
const CITE_CHANGES_ANOTHER = /(?<![\p{L}\p{N}_])(?:om endring|(?:om )?(?:delegering|ikraft|opphev|overgangs))|^endr/iu;  // the title of an act about another one, which many share, also acts that are not in the build
function citeNames(kind, lovId, title, shortTitle) {  // [the document's own names, names read from longer text, the title without "m.m."]
  const own = new Set(), read = new Set([citeName(title), citeName(unbracket(title)), citeName(unbracket(String(title || "").replace(/\s*\[[^\]]*\]\s*$/, "")))]);
  if (shortTitle) for (const part of [shortTitle, ...shortTitle.split(/\s[–-]\s/)]) { own.add(citeName(part)); own.add(citeName(unbracket(part))); }
  if (shortTitle) {
    own.add(citeName(shortTitle.replace(/\s[–-]\s/g, "-")));  // "Naturmangfoldloven-nml"
    const code = /\(([A-ZÆØÅ]{2,})\s?(\d+)\)\s*$/.exec(shortTitle);  // "(SAK 10)", "(TEK17)", but not from an act about another one
    if (code && !/^(?:endr|ikrafttr|delegering|opphev)/i.test(shortTitle)) for (const space of ["", " "]) own.add(citeName(code[1] + space + code[2]));
  }
  if (lovId) {
    const prefix = kind === "law" ? "lov-" : "for-";
    own.add(prefix + lovId.toLowerCase());
    if (lovId.endsWith("-0")) own.add(prefix + lovId.slice(0, -2).toLowerCase());  // a statute Lovdata writes without a number
  }
  // A second short name in square brackets may follow the name in brackets: "(arbeids- og velferdsforvaltningsloven) [Nav-loven]".
  for (const text of [title, shortTitle]) { const bracket = /\(([^()]+)\)\s*$/.exec(String(text || "").replace(/\s*\[[^\]]*\]\s*$/, "")); if (bracket) read.add(citeName(bracket[1])); }
  own.delete(""); read.delete("");
  // A reader leaves "m.m." out (issue #1004). A rank of its own, asked last, so that a name that is one document's whole title never gives another too.
  const whole = unbracket(String(title || "").replace(/\s*\[[^\]]*\]\s*$/, "")), bare = whole.replace(CITE_AND_MORE, "");
  return [own, read, new Set(bare !== whole && !CITE_CHANGES_ANOTHER.test(whole) && citeName(bare) ? [citeName(bare)] : [])];
}
function citeSpellings(name) {  // the other written standard ("vegloven", "veglova"), and the hyphen left out ("plan og bygningsloven")
  const names = [name];
  for (const [ending, other] of [["loven", "lova"], ["lova", "loven"], ["forskriften", "forskrifta"], ["forskrifta", "forskriften"]])
    if (name.endsWith(ending) && name !== ending) { names.push(name.slice(0, -ending.length) + other); break; }
  return [...names.slice(1), ...names.filter(n => /[\p{L}\p{N}_] og /u.test(n)).map(n => n.replace(/(?<=[\p{L}\p{N}_]) og /u, "- og "))];
}
function citeInRange(rows, first, last) {  // the sections from one end to the other in the document's order; none unless both are there
  const numbers = rows.map(s => citeCompact(String(s.number || "")));
  const start = numbers.indexOf(first), end = start < 0 ? -1 : numbers.indexOf(last, start);
  return end < 0 ? [] : rows.slice(start, end + 1);
}
// The chapters with one of the numbers or in a range, in the document's order, with how many sections stand in each or under a
// heading in it, and the first of them. The API's _chapters_cited is the same.
function citeChapters(doc, rows, read) {
  const parent = new Map(doc.chapters.map(c => [c[0], c[1]])), inside = new Map();
  rows.forEach((s, place) => {
    const seen = new Set();
    for (let above = s.chapter_id; parent.has(above) && !seen.has(above); above = parent.get(above)) {
      seen.add(above);
      if (!inside.has(above)) inside.set(above, { place, first: s, sections: 0 });
      inside.get(above).sections += 1;
    }
  });
  const wanted = new Set(read.chapters.map(n => n.toLowerCase())), ends = read.chapterRange.map(r => r.map(citeChapterKey)), found = [];
  for (const [id, , written, title] of doc.chapters) {
    const number = citeChapterNumber(written, title), key = number === null ? null : citeChapterKey(number);
    if (number === null || !(wanted.has(number.toLowerCase()) || (key && ends.some(([a, b]) => citeBefore(a, key) <= 0 && citeBefore(key, b) <= 0)))) continue;
    const held = inside.get(id) || { place: rows.length, first: { id: null, number: null }, sections: 0 };
    found.push([held.place, { id, document_id: doc.document.id, number, title, sections: held.sections, first_section_id: held.first.id, first_section_number: held.first.number }]);
  }
  return found.sort((x, y) => x[0] - y[0] || (x[1].id < y[1].id ? -1 : 1)).map(f => f[1]);
}
async function staticCite(q) {
  const readings = citeReadings(q);
  if (!readings.length) return envelope({ name: null, number: null, numbers: [], range: [], chapter_numbers: [], chapter_range: [], unread: [], documents: [], sections: [], chapters: [] }, "cite");
  const docs = await documents();
  const names = docs.rows.map(r => citeNames(r[1], r[2], r[3], r[4]));
  let matched = [], read = readings[0];
  const forms = name => {  // "matlovens § 7" is read as "matloven" when no name has the s
    const written = name.endsWith("s") ? [name, name.slice(0, -1)] : [name];
    return [...written, ...written.flatMap(citeSpellings)];
  };
  const asTyped = name => [...forms(name).flatMap(a => [[a, 0], [a, 1]]), ...forms(name).map(a => [a, 2])];
  // Last, when no reading has a document: the name without its "mm", against titles that end so (match_without_ending in Python).
  const withoutEnding = name => { const short = name.replace(CITE_AND_MORE, ""); return short === name ? [] : forms(short).map(a => [a, 2]); };
  for (const [reading, tried] of [asTyped, withoutEnding].flatMap(way => readings.map(r => [r, way(r.name)]))) {
    for (const [asked, rank] of tried)
      if (!matched.length) matched = docs.rows.filter((r, i) => names[i][rank].has(asked));
    if (matched.length) { read = reading; break; }
  }
  // Laws first, and of two with one name the one in force first (issues #255 and #283): the same order as the API's.
  const last = r => r[9] === "not_in_force" && (r[11] || {}).state !== "set";
  matched.sort((x, y) => ((x[1] !== "law") - (y[1] !== "law")) || (last(x) - last(y)) || (x[0] < y[0] ? -1 : x[0] > y[0] ? 1 : 0));
  const sections = [], chapters = [];
  let shared = false, sharedChapter = false;
  for (const r of matched) {
    const doc = await documentFileByName(r[0]);
    const rows = doc.sections.slice().sort((x, y) => (x.ordinal - y.ordinal) || (x.id < y.id ? -1 : x.id > y.id ? 1 : 0));
    const about = { document_title: r[3], document_short_title: r[4], document_in_force_state: r[9] ?? null, document_in_force_next: r[10] ?? null, document_in_force_decree: r[11] ?? null };
    const own = rows.filter(s => read.numbers.includes(citeCompact(String(s.number || ""))));
    if (own.length > new Set(own.map(s => s.number)).size) shared = true;
    const ids = new Set(own.map(s => s.id));
    for (const [first, last] of read.range) for (const s of citeInRange(rows, first, last)) ids.add(s.id);
    sections.push(...rows.filter(s => ids.has(s.id)).map(s => ({ id: s.id, document_id: r[0], number: s.number, title: s.title, status: s.status, ...about })));
    const cited = read.chapters.length ? citeChapters(doc, rows, read) : [];
    if (cited.length > new Set(cited.map(c => c.number.toLowerCase())).size) sharedChapter = true;
    chapters.push(...cited.map(c => ({ ...c, ...about })));
  }
  const data = { name: read.name, number: read.numbers[0] ?? null, numbers: read.numbers, range: read.range, chapter_numbers: read.chapters, chapter_range: read.chapterRange, unread: read.unread,
    documents: matched.map(r => ({ id: r[0], kind: r[1], title: r[3], short_title: r[4], in_force_state: r[9] ?? null, in_force_next: r[10] ?? null, in_force_decree: r[11] ?? null })), sections, chapters };
  return withDecrees(await envelope(data, "cite", null, [
    ...(shared ? [["A section number is not unique within a document: a part or annex may start again at § 1.",
      "Et paragrafnummer er ikke entydig i et dokument: en del eller et vedlegg kan begynne på § 1 igjen.",
      "Et paragrafnummer er ikke entydig: en del eller et vedlegg kan begynne på § 1 igjen."]] : []),
    ...(sharedChapter ? [["A chapter number is not unique within a document: a part or annex may have a chapter 1 of its own.",
      "Et kapittelnummer er ikke entydig i et dokument: en del eller et vedlegg kan ha sitt eget kapittel 1.",
      "Et kapittelnummer er ikke entydig: en del eller et vedlegg kan ha eget kapittel 1."]] : [])]), data.documents.some(d => d.in_force_decree));
}
// A directorate's comments to sections (issue #243): in the document's file, by section, only when the build has them.
function commentsOf(doc) {
  if (!doc.section_comments) throw new Error("Dette bygget har ingen kommentarer fra rundskriv");
  return doc.section_comments;
}
// Høyesterett's decisions and the committees' recommendations (issues #153 and #151): in a file of their own beside the document's.
async function legalSourcesOf(doc, section, name, none) {
  if (!((await file("build.json")).legal_sources || []).includes(name)) throw new Error(none);
  const kind = name === "circular_requirements" ? name : "section_" + name;
  if (!(doc.legal_sources || []).includes(name)) return envelope([], kind);
  const path = (name === "bill_remarks" ? "bill_remarks/" : "legal_sources/") + fileName(doc.document.id) + ".json", whole = await sameBuild(await file(path), path), kept = whole[name];
  if (!section) return envelope(whole[name + "_by_section"], kind);   // a law's own page: how many each of its sections has
  if (name === "court_decisions") return envelope(kept[section.id] || [], kind);
  if (name === "circular_requirements") return envelope((kept.sections[section.id] || []).map(r => ({ ...r, ...kept.circulars[r.circular_id] })), kind);
  if (name === "bill_remarks") return envelope((kept.sections[section.id] || []).map(([id, bill, remark, law_named, number_in_the_bill, section_changed_since]) =>
    ({ id, section_id: section.id, document_id: doc.document.id, ...kept.bills[bill], ...kept.remarks[remark], law_named, number_in_the_bill, section_changed_since })), kind);
  // A paragraph that names ten sections is in the file once, and so is what is said of its act; put them back on every row.
  return envelope((kept.sections[section.id] || []).map(([id, act, passage]) => ({ id, section_id: section.id, document_id: doc.document.id, ...kept.acts[act], ...kept.passages[passage] })), "section_" + name);
}
// What the reader says of a path it has no answer for. scripts/check_export.py looks for these words, so a block that
// answers more than one path must say it too, and not give the answer for a shorter one.
const noRoute = path => new Error("Denne siden kan ikke svare på " + path);
// The list of every law and regulation is fetched only by the answers that look in it (issue #1072): it is one of the largest files, and the front page needs none of it.
async function staticApi(path, params) {
  params = params || {};
  const parts = path.split("/").filter(Boolean).map(decodeURIComponent);
  if (parts[0] === "build") {  // what the front page counts: the rows of each table, and the dates of the law data
    const build = await file("build.json");
    return envelope({ build_id: build.build.id, tables: build.tables, notes: build.notes, feeds: build.feeds || [] }, "section");
  }
  // Reporting forms and the legal basis each states. Two files hold all of it: the forms, and every stated basis.
  const formLinks = () => file("form_links.json").catch(missing("Dette bygget har ingen skjemaer"));
  // The hours a year of the forms in a list of stated bases, each form once; null when none of them has hours.
  const hoursOf = links => { const known = [...new Map(links.map(l => [l.form_id, l.hours_per_year])).values()].filter(h => h !== null && h !== undefined);
    return known.length ? Math.round(known.reduce((a, b) => a + b, 0) * 10) / 10 : null; };
  if (parts[0] === "forms" && !parts[1]) { const [rows, page] = paged(await file("forms.json").catch(missing("Dette bygget har ingen skjemaer")), params); return envelope(rows, "forms_list", page); }
  if (parts[0] === "link-status") {  // what the outside links answered when they were last asked; the page itself asks for those it says something of
    if (!(await file("build.json")).has_link_status) throw new Error("Dette bygget har ingen kontroll av lenkene");
    const rows = params.verdict === "noted" ? await file("links_noted.json") : (await linkStatusRows()).filter(r => !params.verdict || r.verdict === params.verdict);
    const [shown, page] = paged(rows, params);
    return envelope(shown, "link_status", page);
  }
  if (parts[0] === "form-links") { const [rows, page] = paged(await formLinks(), params); return envelope(rows, "form_links", page); }
  if (parts[0] === "forms-not-in-packs") { const [rows, page] = paged((await formLinks()).filter(l => l.target_status === "not_in_current_pack"), params); return envelope(rows, "forms_outside", page); }
  if (parts[0] === "forms" && parts[1]) {
    if (parts[2]) throw noRoute(path);
    const form = (await file("forms.json")).find(f => f.id === parts[1]);
    if (!form) throw new Error("Ingen skjema har id " + parts[1] + " i dette bygget");
    return envelope({ ...form, legal_basis: (await formLinks()).filter(l => l.form_id === form.id) }, "form");
  }
  // Counts for screening. The order is the count asked for, largest first, then the id: the same as the API's.
  const BY = ["regulations_under", "referring_documents", "references_from_others", "acts_in_notes", "forms", "duty_candidates"];
  // Duty candidates: one file holds every row, in the order of each law.
  const duties = () => file("duties.json").catch(missing("Dette bygget har ingen pliktkandidater"));
  // Laws and central regulations were measured apart (issue #122): each has its own words about itself in build.json.
  const dutyMark = kind => kind === "forskrift" ? "_in_regulations" : "";
  // Sections the first list lacks, found by further word rules or by a language model: one file, in the order of each document.
  const moreDuties = () => file("more_duties.json").catch(missing("Dette bygget har ingen flere pliktkandidater"));
  if (parts[0] === "more-duties") {
    const docs = await documents();
    const kind = params.kind || "law";
    if (!["law", "forskrift"].includes(kind)) throw new Error("kind må være law eller forskrift");
    const rows = (await moreDuties()).filter(r => r.document_id.startsWith(kind + ":")), byDocument = new Map();
    for (const r of rows) {
      const doc = docs.rows[docs.byId.get(r.document_id)] || [];
      const d = byDocument.get(r.document_id) || { document_id: r.document_id, title: r.document_title, short_title: r.document_short_title, sections: doc[5], in_force_state: doc[9] ?? null,
        in_force_next: doc[10] ?? null, found: 0, found_by_words: 0, found_by_a_model: 0 };
      d.found += 1; if (r.method) d.found_by_words += 1; if (r.generated_by) d.found_by_a_model += 1;
      byDocument.set(r.document_id, d);
    }
    const [shown, page] = paged([...byDocument.values()].sort((x, y) => y.found - x.found || (x.document_id < y.document_id ? -1 : 1)), params);
    return envelope(shown, "more_duties", { ...page, found: rows.length, [kind === "law" ? "laws" : "regulations"]: byDocument.size, found_by_words: rows.filter(r => r.method).length,
      found_by_a_model: rows.filter(r => r.generated_by).length, borderline: rows.filter(r => r.borderline).length });
  }
  // What each duty asks for and which services meet it (issue #641): one file, in the order of the laws.
  const dutyServices = () => file("duty_services.json").catch(missing("Dette bygget har ikke koblet plikter til tjenester"));
  if (parts[0] === "duty-services") {
    const { sort, found, document: of } = params, sorts = ["service", "how", "own", "not_a_duty"];
    if (sort && !sorts.includes(sort)) throw new Error("sort må være service, how, own eller not_a_duty");
    if (found && !["yes", "no"].includes(found)) throw new Error("found må være yes eller no");
    const rows = (await dutyServices()).filter(r => !of || r.document_id === of);
    const [shown, page] = paged(rows.filter(r => (!sort || r.sort === sort) && (!found || (found === "yes") === r.services.length > 0)), params);
    return envelope(shown, "duty_services", { ...page, duties: rows.length, laws: new Set(rows.map(r => r.document_id)).size, ...Object.fromEntries(sorts.map(s => [s, rows.filter(r => r.sort === s).length])),
      service_not_found: rows.filter(r => r.sort === "service" && !r.services.length).length, of_them_named_by_another_source: rows.filter(r => r.sort === "service" && !r.services.length && r.named_as_basis_of.length).length });
  }
  // The reporting duties in Kommunalt rapporteringsregister, each with the legal bases it states: one file, by name.
  const korDuties = async (on = () => true) => {
    const all = await file("kor_duties.json").catch(missing("Dette bygget har ingen plikter fra Kommunalt rapporteringsregister"));
    const rows = all.filter(on), [shown, page] = paged(rows, params);
    return envelope(shown, "kor_duties", { ...page, rows: rows.length });
  };
  if (parts[0] === "kor-duties") return korDuties();
  // Sections that ask a kommune to report, document or keep a register: one file holds every row, in the API's order.
  const reporting = () => file("reporting_duties.json").catch(missing("Dette bygget har ingen rapporteringsplikter"));
  if (parts[0] === "reporting-duties") {
    for (const [name, known] of [["asks_for", ["report", "document", "register"]], ["recipient", ["state", "own_council"]], ["kind", ["law", "forskrift"]]])
      if (params[name] && !known.includes(params[name])) throw new Error(name + " må være " + known.join(" eller "));
    const rows = (await reporting()).filter(r => (!params.asks_for || r.asks_for.includes(params.asks_for)) && (!params.recipient || r.recipients.includes(params.recipient))
      && (!params.kind || r.document_kind === params.kind));
    const [shown, page] = paged(rows, params);
    return withDecrees(await envelope(shown, "reporting_duties", { ...page, rows: rows.length, documents: new Set(rows.map(r => r.document_id)).size }), shown.some(r => r.in_force_decree), true);
  }
  // Possible faults in the rules, open ones first: one file holds every row, in the API's order.
  if (parts[0] === "rule-faults") {
    if (params.state && !["open", "text_changed", "fixed", "not_a_fault"].includes(params.state)) throw new Error("state må være open, text_changed, fixed eller not_a_fault");
    const rows = (await file("rule_faults.json").catch(missing("Dette bygget har ingen liste over mulige feil i regelverket"))).filter(r => (!params.responsible || r.responsible.includes(params.responsible)) && (!params.state || r.state === params.state));
    const [shown, page] = paged(rows, params);
    return envelope(shown, "rule_faults", { ...page, rows: rows.length });
  }
  // Possible outdated references, each with the checks made of it: one file holds every row, in the API's order.
  if (parts[0] === "outdated-references") {
    if (params.kind && !["law", "forskrift"].includes(params.kind)) throw new Error("kind må være law eller forskrift");
    const rows = (await file("outdated_references.json").catch(missing("Dette bygget har ingen liste over mulige utdaterte henvisninger"))).filter(r => !params.kind || r.document_kind === params.kind);
    const [shown, page] = paged(rows, params);
    return envelope(shown, "outdated_references", { ...page, rows: rows.length, checked: rows.filter(r => r.checks.length).length, with_faults: rows.filter(r => r.faults.length).length });
  }
  // Supervision and sanctions a kommune can meet: one file holds every row, in the API's order.
  const powers = () => file("supervision_powers.json").catch(missing("Dette bygget har ingen tilsynshjemler"));
  if (parts[0] === "supervision-powers") {
    for (const [name, known] of [["over", ["kommune", "law"]], ["power", ["supervision", "sanction"]]])
      if (params[name] && !known.includes(params[name])) throw new Error(name + " må være " + known.join(" eller "));
    const rows = (await powers()).filter(r => (!params.over || r.over === params.over) && (!params.power || r.power === params.power));
    const [shown, page] = paged(rows, params);
    return withDecrees(await envelope(shown, "supervision_powers", { ...page, rows: rows.length, laws: new Set(rows.map(r => r.document_id)).size }), shown.some(r => r.in_force_decree), true);
  }
  if (parts[0] === "duty-candidates") {   // the rows behind the counts of kinds and levels below
    const kind = params.kind || "law";
    if (!["law", "forskrift"].includes(kind)) throw new Error("kind må være law eller forskrift");
    const rows = (await duties()).filter(r => r.document_id.startsWith(kind + ":") && (!params.kind_of_duty || (r.kinds || []).includes(params.kind_of_duty)) && (!params.chain_level || (r.chain_levels || []).includes(params.chain_level)));
    const [shown, page] = paged(rows, params);
    return envelope(shown, "document_duties" + dutyMark(kind), { ...page, candidates: rows.length });
  }
  if (parts[0] === "duties") {
    const docs = await documents();
    const kind = params.kind || "law";
    if (!["law", "forskrift"].includes(kind)) throw new Error("kind må være law eller forskrift");
    const rows = (await duties()).filter(r => r.document_id.startsWith(kind + ":")), laws = new Map();
    for (const r of rows) {
      const law = laws.get(r.document_id) || { document_id: r.document_id, title: r.document_title, short_title: r.document_short_title,
        sections: (docs.rows[docs.byId.get(r.document_id)] || [])[5], in_force_state: (docs.rows[docs.byId.get(r.document_id)] || [])[9] ?? null,
        in_force_next: (docs.rows[docs.byId.get(r.document_id)] || [])[10] ?? null, in_force_decree: (docs.rows[docs.byId.get(r.document_id)] || [])[11] ?? null,
        ministries: (docs.rows[docs.byId.get(r.document_id)] || [])[12] ?? null, candidates: 0, naming_a_kommune: 0, naming_a_fylkeskommune: 0 };
      law.candidates += 1; if (r.levels !== "fylkeskommune") law.naming_a_kommune += 1; if (r.levels !== "kommune") law.naming_a_fylkeskommune += 1;
      laws.set(r.document_id, law);
    }
    // Candidates per kind of duty and per level in the result chain (issue #271); one with sentences of two kinds is counted under both.
    const per = (field, name, known) => [...known, "unknown"].map(value => ({ [name]: value, candidates: rows.filter(r => (r[field] || []).includes(value)).length }));
    const tested = (await file("build.json")).duty_kinds_tested || {};
    const steers = { kinds: per("kinds", "kind", ["task", "right", "norm", "competence", "process", "documentation", "organisation", "plan", "supervision", "appeal"]).map(r => ({ ...r, ...tested[r.kind] })),
      chain_levels: per("chain_levels", "chain_level", ["input", "activity", "service"]) };
    const [page, cursor] = paged([...laws.values()].sort((x, y) => y.candidates - x.candidates || (x.document_id < y.document_id ? -1 : 1)), params);
    return withDecrees(await envelope(page, "duties" + dutyMark(kind), { ...cursor, ...steers, candidates: rows.length, [kind === "law" ? "laws" : "regulations"]: laws.size,
      candidates_outside_kommuneloven: rows.filter(r => !r.under_kommuneloven).length, outside_counts: ((await file("build.json")).duty_outside_counts || {})[kind] || [] }), page.some(r => r.in_force_decree));   // a build from before the field has none
  }
  if (parts[0] === "country") return envelope(await file("country.json").catch(missing("Dette bygget har ikke samletallene for landet")), "country");
  if (parts[0] === "ministries") {  // the ministries Lovdata's headers name, with counts; a ministry's own documents are found in documents.json
    const all = await file("ministries.json").catch(missing("Dette bygget har ikke departementene"));
    if (parts.length === 1) return envelope(all.rows, "ministries", all.page);
    const row = all.rows.find(r => r.ministry === parts[1]);
    if (!row) throw new Error("Ingen lov eller forskrift i dette bygget har departementet " + parts[1]);
    const on = all.duty_candidates, second = all.more_duties, docs = await documents();   // the second list is kept apart, and null in a build from before it
    const theirs = docs.rows.filter(r => (r[12] || []).includes(row.ministry)).map(r => ({ id: r[0], kind: r[1], title: r[3], short_title: r[4], in_force_state: r[9] ?? null,
      in_force_next: r[10] ?? null, in_force_decree: r[11] ?? null, ministries: r[12], duty_candidates: on ? on[r[0]] || 0 : null,
      more_duties: second ? second[r[0]] || { found: 0, found_by_words: 0, found_by_a_model: 0 } : null }));
    theirs.sort((x, y) => (x.kind !== "law") - (y.kind !== "law") || (y.duty_candidates || 0) - (x.duty_candidates || 0) || (x.id < y.id ? -1 : 1));
    const own = ((all.files || []).find(f => f.ministry === row.ministry) || {}).file;   // budget, staff, services, audits and the AI summary; a build from before them has none
    const page = own ? await file(own) : { budget: null, staff: null, lines: null, audits: null, brief: null, issues: null, work: null, services: null, quality: null };
    return withDecrees(await envelope({ ...row, ...page, documents: theirs }, "ministries"), theirs.some(d => d.in_force_decree));
  }
  const byOf = () => { const by = params.by || "regulations_under"; if (!BY.includes(by)) throw new Error("by må være en av " + BY.join(", ")); return by; };
  if (parts[0] === "screening") {
    const by = byOf();
    const all = (await file("screening.json").catch(missing("Dette bygget har ingen tellinger")))
      .filter(r => r[by] > 0 && (!params.kind || r.kind === params.kind))
      .sort((x, y) => y[by] - x[by] || (x.document_id < y.document_id ? -1 : 1));
    const [rows, page] = paged(all, params);
    return envelope(rows, "screening", { ...page, by });
  }
  if (parts[0] === "explore") {  // the slice the Explore view draws; written only when the build has service types
    const graph = await sameBuild(await file("explore.json").catch(missing("Dette bygget har ingen tjenestetyper")), "explore.json");
    const { build, ...data } = graph;
    return withDecrees(await envelope(data, "explore"), data.nodes.some(n => n.in_force_decree));
  }
  if (parts[0] === "pyramid-picture") {  // the part of it that the small pyramid on the front page draws
    const { build, ...data } = await sameBuild(await file("pyramid_picture.json"), "pyramid_picture.json");
    return envelope(data, "pyramid");
  }
  if (parts[0] === "pyramid") {  // every law and regulation with what stands under it, by layer and ministry
    const { build, ...data } = await sameBuild(await file("pyramid.json"), "pyramid.json");
    return withDecrees(await envelope(data, "pyramid"), data.nodes.some(n => n.in_force_decree));
  }
  if (parts[0] === "state-budget") {  // spending and income of the state by chapter and post, this year and the next
    return envelope(await file("state_budget.json").catch(missing("Dette bygget har ikke statsbudsjettet")), "state_budget");
  }
  if (parts[0] === "reference-series") {  // oil and gas, electricity, fish and minerals, year by year, with the publishers' own forecasts
    return envelope(await file("reference_series.json").catch(missing("Dette bygget har ikke tallene for naturressursene")), "reference_series");
  }
  if (parts[0] === "service-use") {  // who uses each service, by age, what one costs, and the hours worked in the country
    return envelope(await file("service_use.json").catch(missing("Dette bygget har ikke brukerne av tjenestene etter alder")), "service_use");
  }
  if (parts[0] === "simulator") {  // what SIM Norge starts from: figures with their sources, and every assumption
    return envelope(await file("simulator.json").catch(missing("Dette bygget har ikke tallene til SIM Norge")), "simulator");
  }
  if (parts[0] === "simulator-map") {  // the challenges and the happenings in SIM Norge on the map
    return envelope(await file("simulator_map.json").catch(missing("Dette bygget har ikke SIM Norge på kartet")), "simulator_map");
  }
  if (parts[0] === "service-types") {  // one draft list of the services of kommuner, each with its legal basis and its sources
    const all = await file("service_types.json");
    if (!parts[1]) return envelope(all, "service_types", { sources: (await file("build.json")).service_sources });
    const found = all.find(t => t.id === parts[1]);
    if (!found) throw new Error("Ingen tjenestetype har id " + parts[1] + " i dette bygget");
    if (parts[2] === "appeal") {  // where to complain about a decision on the service
      if (!(await file("build.json")).has_service_appeals) throw new Error("Dette bygget har ikke klagereglene");
      return envelope((await file("service_appeals.json"))[parts[1]], "service_appeal");
    }
    if (parts[2] === "build-basis") return envelope(await file("build_basis/" + parts[1].replace(/^service_type:/, "") + ".json").catch(missing("Dette bygget har ikke byggegrunnlag for tjenester")), "service_build_basis");
    if (parts[2] === "kommune-pages") {  // the pages on the kommuner's own websites a language model found it on
      if (!(await file("build.json")).service_sources.kommuner_read) throw new Error("Dette bygget har ikke sider fra kommunenes nettsteder");
      return envelope(found.kommune_sites && found.kommune_sites.pages ? await file("service_pages/" + parts[1].replace(/^service_type:/, "") + ".json") : [], "kommune_pages");
    }
    if (parts[2]) throw noRoute(path);
    return envelope(found, "service_type");
  }
  if (parts[0] === "consequences") {  // what rests on some sections, or on a whole law or regulation, if it is changed (ogl_publish.consequence)
    if (Boolean(params.sections) === Boolean(params.document)) throw new Error("Oppgi enten paragrafer eller et dokument");
    const known = (await file("section_services.json").catch(missing("Dette bygget har ingen tjenester ved paragrafene"))).services, held = {}, sections = [], places = new Set(), inDocuments = new Set(), whole = Boolean(params.document);
    const take = (doc, ids) => { const mine = new Set(ids), own = doc.document.id; inDocuments.add(own); Object.assign(held, doc.affected || {}); sections.push(...ids);
      for (const r of doc.referred_by) if (r[0] === "HENVISER_TIL" && (whole ? r[1] !== own : mine.has(r[4]))) places.add(r[2] || r[1]); };
    if (params.document) { const doc = await documentFileByName(params.document); take(doc, doc.sections.map(s => s.id)); }
    else for (const id of new Set(params.sections.split(",").filter(Boolean))) take((await documentOfSection(id))[0], [id]);
    const answer = restTogether(held, sections, places, known, [...inDocuments], whole), docs = await documents();
    for (const row of answer.further) { const r = docs.rows[docs.byId.get(row.through_document_id)]; [row.through_title, row.through_short_title] = r ? [r[3], r[4]] : [null, null]; }   // the page names it (issue #1168)
    return envelope(answer, "consequences");
  }
  if (parts[0] === "kommune-spending") {  // each kommune's net expenditure on some KOSTRA functions together
    const all = await file("kommune_spending.json").catch(missing("Dette bygget har ikke hver kommunes utgifter")), functions = [...new Set(String(params.functions || "").split(",").filter(Boolean))];
    const held = { ...all.functions, ...(all.beside || {}) };   // `beside` has the functions no service names, such as administration (issue #1507)
    const unknown = functions.filter(f => !held[f]);
    if (!functions.length || unknown.length) throw new Error("Vi har ikke tall for funksjonen " + unknown.join(", "));
    const rows = all.kommuner.map(([region_code, region_name, residents], i) => { const figures = functions.map(f => held[f][i]), has = figures.filter(f => f !== null);
      return { region_code, region_name, residents, net: has.length ? has.reduce((a, b) => a + b, 0) : null, without: figures.length - has.length }; });
    return envelope(rows, "kommune_spending", { functions, year: all.year, residents_year: all.residents_year, unit: all.unit });
  }
  if (parts[0] === "build-basis")  // what the build has and misses for building each service, and the systems and catalogues known
    return envelope(await file("build_basis.json").catch(missing("Dette bygget har ikke byggegrunnlag for tjenester")), "build_basis");
  if (parts[0] === "catalogue-services") {  // what public bodies have registered in Felles datakatalog
    const all = await file("catalogue_services.json");
    const [rows, page] = paged(params.authority ? all.filter(r => r.authority_name === params.authority) : all, params);
    return envelope(rows, "catalogue_services", { ...page, services: all.length, stating_a_legal_basis: all.filter(r => r.legal_bases_stated > 0).length,
                                                 bodies: new Set(all.map(r => r.authority_name).filter(Boolean)).size, registered_by_kommuner: all.filter(r => r.project_reading).length,
                                                 of_them_with_a_service_type: all.filter(r => r.project_reading === "service_type").length });
  }
  if (parts[0] === "regelide-services") return envelope(await file("regelide_services.json"), "regelide_services");  // Regel-IDE's catalogue, a machine proposal
  if (parts[0] === "role-briefs") return envelope(await file("role_briefs.json").catch(missing("Dette bygget har ingen oppsummeringer for rollene")), "role_briefs");  // what is going on for each role, by a language model
  if (parts[0] === "meeting-steps") return envelope(await file("meeting_steps.json").catch(missing("Dette bygget har ingen tekst om hva du kan gjøre rundt et møte")), "meeting_steps");  // before, in and after the meeting, by a language model
  if (parts[0] === "service-ideas") return envelope(await file("service_ideas.json").catch(missing("Dette bygget har ingen ideer til tjenester")), "service_ideas");  // ways to give a service to more people, by a language model
  if (parts[0] === "building-checklists") return envelope(await file("building_checklists.json").catch(missing("Dette bygget har ingen sjekklister")), "building_checklists");  // DiBK's checklists for building permits
  if (parts[0] === "state-services") return envelope(await file("state_services.json").catch(missing("Dette bygget har ikke flere statlige tjenester")), "state_services");  // the state's services beside those in service-types
  if (parts[0] === "form-previews") {  // forms as their owners define them in Altinn: the list, or one with its pages
    const none = missing("Dette bygget har ingen forhåndsvisninger av skjemaer");
    return envelope(await (parts[1] ? file("form_preview/" + fileName(parts[1]) + ".json") : file("form_previews.json")).catch(none), "form_previews");
  }
  if (parts[0] === "state-demands") return envelope(await file("state_demands.json").catch(missing("Dette bygget har ingen liste over endrede krav")), "state_demands");
  if (parts[0] === "life-events") return envelope(await file("life_events.json").catch(missing("Dette bygget har ingen livshendelser")), "life_events");
  if (parts[0] === "service-prototypes") return envelope(await file("service_prototypes.json").catch(missing("Dette bygget har ingen demoer")), "service_prototypes");  // demos of services, built by a language model
  if (parts[0] === "change-alternatives") return envelope(await file("change_alternatives.json").catch(missing("Dette bygget har ingen tekst om alternativer")), "change_alternatives");  // for and against each kind of alternative to a change in the law, by a language model
  if (parts[0] === "background-texts") return envelope(await file("background_texts.json").catch(missing("Dette bygget har ingen tekst til et bakgrunnsnotat")), "background_texts");  // for and against each thing Stortinget can do, and questions to the minister, by a language model
  if (parts[0] === "hazard-texts") return envelope(await file("hazard_texts.json").catch(missing("Dette bygget har ingen tekst til farekartet")), "hazard_texts");  // for and against each thing a kommune can do about a building in a hazard zone, by a language model
  if (parts[0] === "notice-texts") return envelope(await file("notice_texts.json").catch(missing("Dette bygget har ingen tekst til et kundevarsel")), "notice_texts");  // for and against each way to warn clients of a change, and questions to the agency, by a language model
  if (parts[0] === "area-texts") return envelope(await file("area_texts.json").catch(missing("Dette bygget har ingen tekst til arbeidsbenkene for bedrifter og innbyggere")), "area_texts");  // for and against each way a business and a citizen can go, by a language model
  if (parts[0] === "ministry-texts") return envelope(await file("ministry_texts.json").catch(missing("Dette bygget har ingen tekst til arbeidsbenken for et departement")), "ministry_texts");  // for and against each way to follow up a finding, and to ask less of kommuner, by a language model
  if (parts[0] === "decision-sheets") {  // decisions a language model has set out, unreviewed: as today and other courses on the same points
    const { sheets, left_out } = await file("decision_sheets.json").catch(missing("Dette bygget har ingen beslutningsark"));
    return envelope(sheets, "decision_sheets", { left_out });
  }
  if (parts[0] === "kostra-functions" && parts[1]) {  // what the spending on one of them is made of, and what it contains
    return envelope(await file("kostra_functions/" + encodeURIComponent(parts[1]) + ".json").catch(missing("Vi har ingen oppdeling av KOSTRA-funksjonen " + parts[1])), "kostra_function");
  }
  if (parts[0] === "kostra-functions") {  // SSB's spending per KOSTRA function, with the service types that name each; SSB's groups apart
    return envelope(await file("kostra_functions.json").catch(missing("Dette bygget har ingen KOSTRA-funksjoner")), "kostra_functions");
  }
  // The topics a member of a kommunestyre can choose: all of them, one kommune by kommune, or one kommune topic by topic.
  if (parts[0] === "simplification") return envelope(await file("simplification.json").catch(missing("Dette bygget har ikke lett etter regler som kan bli enklere")), "simplification");
  if (parts[0] === "lab-cases") return envelope(await file("lab_cases.json").catch(missing("Dette bygget har ingen saker i Lovlab")), "lab_cases");
  if (parts[0] === "scenario-laws") return envelope(await file("scenario_laws.json").catch(missing("Dette bygget har ingen valg fra simulatoren")), "scenario_laws");
  if (parts[0] === "budget-ties") return envelope(await file("budget_ties.json").catch(missing("Dette bygget har ingen koblinger mellom lov og statsbudsjett")), "budget_ties");
  if (parts[0] === "topics" && !parts[1]) return envelope(await file("topics.json").catch(missing("Dette bygget har ikke tall for temaene")), "topics");
  if (parts[0] === "topics" && parts[2] === "kommuner") return envelope(await file("topics/" + encodeURIComponent(parts[1]) + ".json").catch(missing("Dette bygget har ikke temaet " + parts[1])), "topic_kommuner");
  if (parts[0] === "kommuner" && /^\d{4}$/.test(parts[1] || "") && parts[2] === "topics") return envelope(await file("kommune_topics/" + parts[1] + ".json").catch(missing("Dette bygget har ikke tall for temaene i kommune " + parts[1])), "kommune_topics");
  if (parts[0] === "kommuner" && /^\d{4}$/.test(parts[1] || "") && ["service-forms", "local-regulations", "service-pages"].includes(parts[2])) {  // one file for the three; a kommune with none of them has none
    const forms = parts[2] === "service-forms", pages = parts[2] === "service-pages";
    if (pages) { if (!((await file("build.json")).service_sources || {}).kommuner_read) throw new Error("Dette bygget har ikke sider fra kommunenes nettsteder"); }
    else if (!(await file("build.json"))[forms ? "has_regelide_kommune" : "has_local_regulations"]) throw new Error(forms ? "Dette bygget har ikke skjemaer fra kommunene" : "Dette bygget har ikke lokale forskrifter");
    const own = await file("kommune_local/" + parts[1] + ".json").catch(error => { if (error.failed) throw error; return { service_forms: [], local_regulations: [], service_pages: [] }; });
    if (pages) return envelope(own.service_pages, "kommune_pages");
    return envelope(forms ? own.service_forms : own.local_regulations, forms ? "kommune_service_forms" : "local_regulations");
  }
  if (parts[0] === "kommuner" && !parts[1]) {  // every kommune beside the others: residents today and in 2040, and what each line of cost came to
    const { kommuner, ...page } = await file("kommuner.json").catch(missing("Dette bygget har ikke kommunene side om side"));
    return envelope(kommuner, "kommuner", page);
  }
  if (parts[0] === "kommuner" && /^\d{4}$/.test(parts[1] || "") && !parts[2]) {  // one kommune as a whole: key figures of its economy, and its residents
    return envelope(await file("kommune/" + parts[1] + ".json").catch(missing("Dette bygget har ingen tall for kommunen " + parts[1] + " som helhet")), "kommune");
  }
  if (parts[0] === "service-production") {  // what each service costs to run, apart from payouts, against how much it delivers: the country, or one kommune
    if (parts[1] && !/^\d{4}$/.test(parts[1])) throw new Error("En kommune har et nummer med fire sifre");
    if (parts[1]) {   // one file holds the kommuner of a fylke, by number
      const none = missing("Vi har ingen tall for hva tjenestene koster å drive i kommunen " + parts[1]);
      return envelope((await file("service_production/" + parts[1].slice(0, 2) + ".json").catch(none))[parts[1]] || none(), "service_production_kommune");
    }
    return envelope(await file("service_production.json").catch(missing("Vi har ingen tall for hva tjenestene koster å drive")), "service_production");
  }
  if (parts[0] === "accuracy") {  // how often the graph is right, counted on a drawn sample
    return envelope(await file("accuracy.json").catch(() => { throw new Error("Dette bygget har ingen telling av hvor godt lovgrafen treffer"); }), "accuracy");
  }
  if (parts[0] === "service-areas") {  // service areas the project has linked to sections, with users and cost
    const all = await file("service_areas.json");
    if (!parts[1]) return envelope(all.areas, "service_areas");
    const area = all.areas.find(a => a.id === parts[1]);
    if (parts[2] === "kommuner" && parts[3]) {  // one kommune: its lines of cost, each with the projection of its age group
      const forecasts = await file("service_area_forecasts.json"), lines = [];
      let name = null;
      for (const line of area ? area.cost_lines : []) {
        const row = (all.kommuner[line.id] || []).find(r => r.region_code === parts[3]);
        if (!row) continue;
        name = row.region_name;
        const { region_code, region_name, ...figures } = row;
        lines.push({ ...figures, label: line.label, year: line.year, unit: line.unit, group_id: line.group_id, residents_year: line.residents_year, users_label: line.users_label, users_year: line.users_year,
                     forecast: ((forecasts[line.id] || {})[parts[3]] || []).map(f => ({ alternative: f[0], year: f[1], residents: f[2], net_at_unchanged_cost_per_resident: f[3], net_change: f[4] })) });
      }
      if (!lines.length) throw new Error("Ingen kommune " + parts[3] + " har tall for tjenesteområdet " + parts[1] + " i dette bygget");
      return envelope({ service_area_id: parts[1], region_code: parts[3], region_name: name, lines }, "service_area_kommune");
    }
    if (parts[2] === "kommuner") {
      const lines = area ? area.cost_lines.map(l => l.id) : [];
      if (!lines.length) throw new Error("Ingen tjenesteområde med tall har id " + parts[1] + " i dette bygget");
      const line = params.line || lines[0];
      if (!lines.includes(line)) throw new Error("line må være en av " + lines.join(", "));
      const [rows, page] = paged(all.kommuner[line] || [], params);
      return envelope(rows, "service_area_kommuner", { ...page, line, lines });
    }
    if (!area) throw new Error("Ingen tjenesteområde har id " + parts[1] + " i dette bygget");
    if (parts[2]) throw noRoute(path);
    return envelope(area, "service_area");
  }
  if (parts[0] === "law-decisions") {  // law decisions from proposal to vote, for the sessions read from Stortinget
    const all = await file("law_decisions.json");
    if (parts[1]) {
      if (parts[2]) throw noRoute(path);
      const found = all.decisions.find(d => d.law_decision_id === parts[1]);
      if (!found) throw new Error("Ingen sak i sesjonene som er lest (" + all.sessions_read.join(", ") + "), nevner lovvedtaket " + parts[1]);
      return envelope({ ...found, sessions_read: all.sessions_read }, "law_decision");
    }
    // one row per decision and case, as the API gives them: the decision, the case, and the act Lovtidend names for the decision
    const rows = all.decisions.flatMap(d => d.cases.flatMap(c => (d.acts.length ? d.acts : [null]).map(act => {  // a decision that became two laws: a row per act
      return { law_decision_id: d.law_decision_id, session: d.session, law_decision_url: d.law_decision_url, named_in: c.named_in, case_id: c.id, case_title: c.title, case_reference: c.reference,
               last_event: c.last_event, events: c.events, votes: c.votes, finished: c.finished, act_id: act ? act.act_id : null, act_title: act ? act.title : null,
               act_short_title: act ? act.short_title : null, act_in_build: act ? act.in_build : null };
    })));
    const [shown, page] = paged(rows, params);
    return envelope(shown, "law_decisions", { ...page, sessions_read: all.sessions_read, law_decisions: all.decisions.length });
  }
  if (parts[0] === "hearings") return envelope(await file("hearings.json").catch(missing("Dette bygget har ingen høringer")), "hearings");
  if (parts[0] === "law-stack") return envelope(await file("law_stack.json").catch(missing("Dette bygget har ingen stabel av lover")), "law_stack");
  if (parts[0] === "past-year-changes") return envelope(await file("past_year_changes.json").catch(missing("Dette bygget har ingen liste over det siste årets endringer")), "past_year_changes");
  if (parts[0] === "twin-time") return envelope(await file("twin_time.json").catch(missing("Dette bygget har ingen tidslinje for lovene og budsjettet")), "twin_time");
  if (parts[0] === "eu-changes") return envelope(await file("eu_changes.json").catch(missing("Dette bygget har ingen liste over nye EU-regler")), "eu_changes");
  if (parts[0] === "pending-bills") return envelope(await file("pending_bills.json").catch(missing("Dette bygget har ingen liste over lovforslag i Stortinget")), "pending_bills");
  if (parts[0] === "coming-changes") {  // laws and regulations that are about to change, soonest first (issue #568)
    const all = await file("coming_changes.json").catch(missing("Dette bygget har ingen liste over kommende endringer"));
    if (params.on && !["kommune", "fylkeskommune"].includes(params.on)) throw new Error("on må være kommune eller fylkeskommune");
    const [rows, page] = paged(params.on ? all.rows.filter(r => r.levels.includes(params.on)) : all.rows, params);
    return envelope(rows, "coming_changes", { ...page, ...all.totals, patterns: all.patterns });
  }
  if (parts[0] === "changed-sections") {  // sections whose note names the act that changed the law or regulation last, with what rests on each
    const all = await file("changed_sections.json"), column = { forms: "forms", "service-types": "service_types", duties: "duty_candidates" }[params.on];
    if (params.on && !column) throw new Error("on må være forms, service-types eller duties");
    if (params.kind && !["law", "forskrift"].includes(params.kind)) throw new Error("kind må være law eller forskrift");
    const [rows, page] = paged(all.rows.filter(r => (!column || r[column] > 0) && (!params.kind || r.kind === params.kind)), params);
    return envelope(rows, "changed_sections", { ...page, ...all.totals });
  }
  if (parts[0] === "changes") {  // documents by when their last change took effect, newest first
    const [rows, page] = paged(await file("changes.json"), params);
    return envelope(rows, "changes", page);
  }
  if (parts[0] === "cite") return staticCite(params.q || "");
  if (parts[0] === "search") {
    const search = { section: searchSections, outside_text: searchOutside }[params.in || "section"] || searchTitles;
    return search(params.q || "", Number(params.limit || 50));
  }
  if (parts[0] === "section-versions") return envelope(await versionDays(), "law_graph");   // what changed, day by day, without the texts
  if (parts[0] === "sections") {
    const [doc, section] = await documentOfSection(parts[1]);
    if (parts[2] === "forms") { const [rows, page] = paged((await formLinks()).filter(l => l.to_id === section.id), params); return envelope(rows, "forms", page); }
    if (parts[2] === "duties") return envelope((await duties()).filter(r => r.section_id === section.id), "document_duties" + dutyMark(doc.document.kind));
    if (parts[2] === "duty-service") return envelope((await dutyServices()).filter(r => r.section_id === section.id), "duty_services");
    if (parts[2] === "more-duties") return envelope((await moreDuties()).filter(r => r.section_id === section.id), "document_more_duties");
    if (parts[2] === "kor-duties") return korDuties(r => r.legal_basis.some(b => b.to_id === section.id));
    if (["reporting-duties", "supervision-powers"].includes(parts[2])) {   // a row has what a decree says of its law (issue #425)
      const rows = (await (parts[2] === "reporting-duties" ? reporting() : powers())).filter(r => r.section_id === section.id);
      return withDecrees(await envelope(rows, parts[2].replace("-", "_")), rows.some(r => r.in_force_decree), true);
    }
    if (parts[2] === "service-types") return envelope((await file("service_types.json")).filter(t => t.legal_basis.some(b => b.section_id === section.id)), "service_type");
    if (parts[2] === "services") {
      const all = await file("section_services.json").catch(missing("Dette bygget har ingen tjenester ved paragrafene"));
      return envelope((all.sections[section.id] || []).map(n => ({ ...all.ties[n], service: all.services[all.ties[n].service_type_id] })), "section_services", { through_chapters: all.through_chapters });
    }
    if (parts[2] === "local-regulations") {  // one file for the documents of a year
      if (!(await file("build.json")).has_local_regulations) throw new Error("Dette bygget har ikke lokale forskrifter");
      const year = await file("section_local/" + section.id.split(":")[1].slice(0, 4) + ".json").catch(error => { if (error.failed) throw error; return {}; }), own = year[section.id] || { total: 0, newest: [] };
      return envelope(own.newest, "local_regulations", { total: own.total, shown: own.newest.length });
    }
    if (parts[2] === "state-services") {  // one file for the documents of a year; most sections have none
      if (!(await file("build.json")).service_sources?.more_of_the_state) throw new Error("Dette bygget har ikke flere statlige tjenester");
      const year = await file("section_state/" + section.id.split(":")[1].slice(0, 4) + ".json").catch(error => { if (error.failed) throw error; return {}; });
      return envelope(year[section.id] || [], "state_services");
    }
    if (parts[2] === "regelide-services") return envelope((await file("regelide_services.json")).filter(t => t.legal_basis.some(b => b.section_id === section.id)), "regelide_section");
    if (parts[2] === "change-alternatives") return envelope((await file("section_alternatives.json").catch(missing("Dette bygget har ingen alternativer skrevet for en paragraf")))[section.id] || [], "section_alternatives");  // by a language model, for a few much cited sections
    if (parts[2] === "service-areas") return envelope((await file("service_areas.json")).areas.filter(a => a.sections.some(s => s.section_id === section.id)), "service_area");
    if (parts[2] === "checklist-points") {  // the file is asked for only at a section of a document the checklists name
      const on = (await file("build.json")).checklist_documents;
      if (!on) throw new Error("Dette bygget har ingen sjekklister");
      return envelope(on.includes(doc.document.id) ? (await file("building_checklists.json")).points.filter(p => p.readings.some(r => r.section_id === section.id)) : [], "section_checklist_points");
    }
    if (parts[2] === "kostra-indicators") {
      const all = await file("section_kostra_indicators.json").catch(missing("Dette bygget har ingen KOSTRA-tall for paragrafer"));
      return envelope(all.filter(r => r.section_id === section.id), "section_kostra_indicators");
    }
    if (parts[2] === "changes") {
      const kept = (doc.section_changes || {})[section.id] || { notes: [], rows: [] };  // each note is in the file once; put its words back on every row
      // a row of an act that marks the section while the note leaves it out has no note (issue #206)
      const build = await file("build.json");
      return envelope(kept.rows.map(r => ({ ...r, note: r.note === null ? null : kept.notes[r.note], ...(doc.origins ? { origin: doc.origins[r.act_id] || null } : {}) })),
                      "section_changes", build.has_markings ? { every_act_marked_from: build.every_act_marked_from } : undefined);
    }
    if (parts[2] === "versions") {   // the section's earlier wordings (issue #466): the document's file is there only when the list names it
      const all = await versionDays(), id = doc.document.id;
      const has = all.days.some(d => (d.changed[id] || []).includes(section.id));
      return envelope({ since: all.since, versions: has ? (await file("section_versions/" + fileName(id) + ".json")).sections[section.id] || [] : [] }, "law_graph");
    }
    if (parts[2] === "earlier-law") {   // what it said before the keeping began, for the few laws that have it (issue #578); null when it has none
      const id = doc.document.id, build = await file("build.json");
      if (!build.earlier_law || !build.earlier_law.documents.includes(id)) return envelope(null, "law_graph");
      const { sections, ...about } = await file("earlier_law/" + fileName(id) + ".json");
      return envelope(sections[section.id] ? { ...about, ...sections[section.id] } : null, "law_graph");
    }
    if (parts[2] === "comments") return envelope(commentsOf(doc)[section.id] || [], "section_comments");
    if (parts[2] === "circular-requirements") return legalSourcesOf(doc, section, "circular_requirements", "Dette bygget har ingen krav fra rundskriv");
    if (parts[2] === "court-decisions") return legalSourcesOf(doc, section, "court_decisions", "Dette bygget har ingen rettsavgjørelser");
    if (parts[2] === "bill-remarks") return legalSourcesOf(doc, section, "bill_remarks", "Dette bygget har ingen lovforslag");
    if (parts[2] === "preparatory-works") return legalSourcesOf(doc, section, "preparatory_works", "Dette bygget har ingen forarbeider");
    if (parts[2] === "eu-acts") return envelope(((doc.section_eu_acts || {})[section.id] || []).map(a => ({ act: a[0], mentions: a[1], carries_out: a[2], names: a[3] })), "eu_acts",
      { document_carries_out: doc.eu_acts.filter(a => a[2] > 0).length });   // what the whole document says it carries out (issue #1029)
    if (parts[2] === "referred-by") return staticReferences(doc, doc.referred_by.filter(r => r[4] === section.id), true, params);
    if (parts[2] === "refers-to") return staticReferences(doc, doc.refers_to.filter(r => r[1] === section.id), false, params);
    const byId = new Map(doc.chapters.map(c => [c[0], c]));
    if (parts[2]) throw noRoute(path);
    const chain = [];
    for (let c = byId.get(section.chapter_id); c && chain.length < 12; c = byId.get(c[1])) chain.push({ id: c[0], document_id: doc.document.id, parent_chapter_id: c[1], number: c[2], title: c[3] });
    return withDecrees(await envelope({ ...section, document_id: doc.document.id, document: doc.document, chapters: chain }, "section"), documentHasDecrees(doc.document));
  }
  if (parts[0] === "outside-texts") {  // a text outside the sections (issue #515): its id holds the document's, and its words are in a file of their own
    if (parts[2]) throw noRoute(path);
    const doc = await documentFile(parts[1].split(":").slice(1, 3).join(":")), row = (doc.outside_texts || []).find(t => t.id === parts[1]);
    if (!row) throw new Error("Ingen tekst har id " + parts[1] + " i dette bygget");
    const name = "outside_text/" + fileName(doc.document.id) + ".json", words = await sameBuild(await file(name), name);
    return withDecrees(await envelope({ ...row, text: words.texts[row.id] ?? null, document: doc.document }, "outside_text"), documentHasDecrees(doc.document));
  }
  if (parts[0] === "documents" && parts[1]) {
    const docs = await documents();
    if (!parts[2] && params.brief) {  // title and counts alone, from the list of documents, without fetching the document's own file
      const row = docs.rows[docs.byId.get(parts[1])];
      if (!row) throw new Error("Ingen lov eller forskrift har id " + parts[1] + " i dette bygget");
      return envelope({ id: row[0], kind: row[1], lov_id: row[2], title: row[3], short_title: row[4], sections: row[5], referred_by: row[6], referred_by_all: row[7], referred_by_others: row[8],
                        in_force_state: row[9] ?? null, in_force_next: row[10] ?? null, in_force_decree: row[11] ?? null, ministries: row[12] ?? null }, "section");
    }
    const doc = await documentFile(parts[1]);
    if (!parts[2]) return withDecrees(await envelope(doc.document, "section"), documentHasDecrees(doc.document));
    if (parts[2] === "more-duties") { const [rows, page] = paged((await moreDuties()).filter(r => r.document_id === doc.document.id), params); return envelope(rows, "document_more_duties", page); }
    if (parts[2] === "kor-duties") return korDuties(r => r.legal_basis.some(b => b.to_document_id === doc.document.id));
    if (parts[2] === "forms") {
      const on = (await formLinks()).filter(l => l.to_document_id === doc.document.id);
      const [rows, page] = paged(on, params);
      return envelope(rows, "forms", { ...page, links: on.length, forms: new Set(on.map(l => l.form_id)).size, hours_per_year: hoursOf(on) });
    }
    if (parts[2] === "circular-requirements") return legalSourcesOf(doc, null, "circular_requirements", "Dette bygget har ingen krav fra rundskriv");
    if (parts[2] === "comments") {  // where the comments are, in the order of the document; their words are on each section
      const byId = commentsOf(doc), rows = [];
      for (const s of doc.sections) for (const c of byId[s.id] || []) {
        rows.push({ id: c.id, input: c.input, issuer: c.issuer, rundskriv: c.rundskriv, rundskriv_title: c.rundskriv_title, document_url: c.document_url, link_basis: c.link_basis, section_id: c.section_id, section_number: s.number, section_title: s.title, heading: c.heading,
                    comment_characters: c.comment_characters, last_changed: c.last_changed, page_url: c.page_url, section_url: c.section_url });
      }
      return envelope(rows, "section_comments", { comments: rows.length, sections: new Set(rows.map(r => r.section_id)).size });
    }
    if (parts[2] === "coming-changes") {
      const [all, words] = await Promise.all([file("coming_changes.json"), file("coming_words.json")].map(f => f.catch(missing("Dette bygget har ingen liste over kommende endringer"))));
      return envelope(all.rows.filter(r => r.document_id === doc.document.id).map(r => ({ ...r, parts: r.parts.map(p => ({ ...p, wording: words[p.id] || [] })) })), "document_coming_changes");
    }
    if (parts[2] === "changed-sections") return envelope((await file("changed_sections.json")).rows.filter(r => r.document_id === doc.document.id), "document_changed_sections");
    if (parts[2] === "changes") return envelope((doc.last_change || []).map(r => doc.origins ? { ...r, origin: doc.origins[r.act_id] || null } : r), "document_changes");
    if (parts[2] === "later-law") {  // a later law with the same name that is made and not in force; docs.rows has the names, and the law's own file its address
      const nameOf = r => r[4] ? r[4].split(" – ")[0] : r[3] || "", own = docs.rows[docs.byId.get(doc.document.id)], name = nameOf(own);
      const later = own[1] !== "law" || /^endringslov/i.test(name) ? [] : docs.rows.filter(r => r[1] === "law" && r[0] > own[0] && r[9] === "not_in_force" && nameOf(r) === name);
      if (later.length !== 1) return envelope(null, "document_later_law");
      const { id, title, short_title, in_force_state, eli } = (await documentFile(later[0][0])).document;
      return envelope({ id, title, short_title, in_force_state, eli }, "document_later_law");
    }
    if (parts[2] === "who-can-change") {  // the body that can change it, with the sentences of its basis that say so
      if (!doc.who_can_change) throw new Error("Dette bygget sier ikke hvem som kan endre en lov eller forskrift");
      return envelope({ ...doc.who_can_change, basis: doc.who_can_change.basis || (await file("build.json")).who_can_change_a_law }, "document_who_can_change");   // what holds for every law stands once
    }
    if (parts[2] === "origin") {  // where the document itself came from; null for one announced before the year the build names
      if (!doc.origins) throw new Error("Dette bygget har ingen opplysninger om hvor lovene kom fra");
      return envelope({ document_id: doc.document.id, kind: doc.document.kind, origin: doc.origins[doc.document.id] || null, known_from: (await file("build.json")).origin_known_from }, "document_origin");
    }
    if (parts[2] === "duties") { const [rows, page] = paged((await duties()).filter(r => r.document_id === doc.document.id), params); return envelope(rows, "document_duties" + dutyMark(doc.document.kind), page); }
    if (parts[2] === "screening") {
      const by = byOf();
      if (!doc.section_indicators) throw new Error("Dette bygget har ingen tellinger");
      const order = new Map(doc.sections.map((s, i) => [s.id, i]));
      const all = [...doc.section_indicators].sort((x, y) => y[by] - x[by] || order.get(x.section_id) - order.get(y.section_id));
      const [rows, page] = paged(all, params);
      return envelope(rows, "document_screening", { ...page, by });
    }
    if (parts[2] === "outside-texts") { const [rows, page] = paged(doc.outside_texts || [], params); return envelope(rows, "outside_texts", page); }
    if (parts[2] === "sections") { const [rows, page] = paged(doc.sections.map(s => ({ ...s, text: undefined, document_id: doc.document.id })), params); return envelope(rows, "section", page); }
    if (parts[2] === "referred-by") return staticReferences(doc, doc.referred_by, true, params);
    if (parts[2] === "eu-acts") {
      const [rows, page] = paged(doc.eu_acts.map(a => ({ act: a[0], document_id: doc.document.id, mentions: a[1], carries_out: a[2], names: a[3] })), params);
      return envelope(rows, "eu_acts", page);
    }
  }
  if (parts[0] === "eu-acts" && parts[1]) {
    const docs = await documents();
    if (parts[2]) throw noRoute(path);
    const acts = await file("eu_acts.json"), act = parts[1];
    if (!acts[act]) throw new Error("Ingen lov eller forskrift i dette bygget lenker til EU-rettsakten " + act);
    const all = acts[act].map(([d, mentions, carried]) => { const r = docs.rows[d]; return { act, document_id: r[0], kind: r[1], title: r[3], short_title: r[4], mentions, carries_out: carried }; });
    const [rows, page] = paged(all, params);
    const other = act.endsWith("*") ? act.slice(0, -1) : act + "*";
    const extra = [];
    if (acts[other]) {
      page.other_form = { act: other, documents: acts[other].length };
      extra.push(["The same number is also written '" + other + "' in links, in " + acts[other].length + " document(s) that are not in this answer. The two forms are not merged, since it is not known what the star says.",
                  "Samme nummer er også skrevet «" + other + "» i lenker, i " + acts[other].length + " dokument(er) som ikke står i dette svaret. De to skrivemåtene er ikke slått sammen, fordi det ikke er kjent hva stjernen betyr.",
                  "Lenker som skriver nummeret «" + other + "», er ikke med i dette svaret."]);
    }
    return envelope(rows, "eu_acts", page, extra);
  }
  throw noRoute(path);
}
// Which of the two the page reads is decided once: a folder "data/" beside the page means plain files.
// A request that failed decides nothing, and is asked again at the next need: else one fault would leave the page asking a
// static host for an API it does not have until it is loaded anew.
let mode = null;
function plainFiles() {
  if (!mode) mode = request("data/build.json", { method: "HEAD" }).then(r => r.ok && (r.headers.get("content-type") || "").includes("json"), error => { mode = null; throw error; });
  return mode;
}
async function api(path, params) { return (await plainFiles()) ? staticApi(path, params) : serverApi(path, params); }

// Every row of a paged list, up to a bound, for views that group what they show. Says whether the bound cut it.
async function all(path, params, bound = 1000) {
  const rows = [];
  let first = null, after = null;
  do {
    const body = await api(path, { ...(params || {}), limit: 200, ...(after ? { after } : {}) });
    first = first || body;
    rows.push(...body.data);
    after = body.page ? body.page.next_after : null;
  } while (after && rows.length < bound);
  return { ...first, data: rows, cut: Boolean(after) };
}
if (typeof module !== "undefined") module.exports = { api, staticApi, serverApi, all };
