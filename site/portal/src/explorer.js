// ---- the explorer: a section at the centre of what it is connected to ----------------------------------------
// The reader's last pages (issue #299): what the history trail above the pages became. They are listed on the start page under "Sist sett", newest
// first, and no longer stand above every page: a page has one breadcrumb, and it says where the thing sits, not where the
// reader has been. The list is kept in this browser only (localStorage), and where the browser keeps nothing, for the visit.
const SEEN = "lovgraf.sist", SEEN_MOST = 8;
let trail = [];
function seen() {
  let raw = null, kept = null;
  try { raw = localStorage.getItem(SEEN); } catch (error) { return trail; }   // a browser that keeps nothing: the visit's own list
  try { kept = JSON.parse(raw || "[]"); } catch (error) { return []; }        // something else wrote there
  // Only what this page itself wrote is shown: an address inside the page, and a name that is words.
  return Array.isArray(kept) ? kept.filter(t => t && typeof t.hash === "string" && t.hash.charAt(0) === "#" && typeof t.label === "string" && t.label).slice(0, SEEN_MOST) : [];
}
function visit(label) {
  const hash = location.hash;
  if (!hash || !label) return;
  trail = [{ hash, label }, ...seen().filter(t => t.hash !== hash)].slice(0, SEEN_MOST);
  try { localStorage.setItem(SEEN, JSON.stringify(trail)); } catch (error) { /* kept for this visit only */ }
}
function forgetSeen() { trail = []; try { localStorage.removeItem(SEEN); } catch (error) { /* nothing was kept */ } }
// The history no longer stands on the pages. The views still ask for it where it stood, and get nothing.
function trailBar() { return null; }
// KOSTRA figures tied to a section (issue #233, persona task P-2: the byggesaksleder at plan- og bygningsloven § 25-1).
// The figures are SSB's and carry no mark. That they bear on the section is the project's draft, so "Ikke validert" stands on the tie line. A
// kommune without a figure has no figure: it is never shown as 0. A figure does not say whether a kommune meets the duty,
// and the block says so. The reader's own kommune, when one is chosen on the kommune page, is shown first.
function kostraIndicators(body, code) {
  if (!body || !body.data || !body.data.length) return null;
  const said = v => v === null || v === undefined ? null : number(v);
  return el("section", { class: "group", id: "liste-kostra", tabindex: "-1", "aria-label": "KOSTRA-tall knyttet til paragrafen" },
    el("h3", {}, "Tall fra SSB (KOSTRA)"),
    el("p", { class: "soft" }, "Tallene er SSBs egne, slik SSB har lagt dem ut. Det usikre er koblingen: om tallet hører til denne paragrafen. Et tall sier ikke om en kommune oppfyller plikten.", figuresRead(body.provenance || []) ? " " + figuresRead(body.provenance) : null),
    body.data.map(r => { const own = code ? (r.figures || []).find(f => f.region_code === code) : null;
      return el("div", { class: "indicator" },
        el("h4", {}, r.contents_label + " · " + r.year),   // SSB's own words for what is counted: source data, so no mark here
        el("p", { class: "soft" }, "SSB, KOSTRA-tabell " + r.table_number + (r.table_title ? ": " + r.table_title : "") + ", tall for " + r.year + ". Overskriften er SSBs egne ord for det som er talt. ",
          /^https:\/\/www\.ssb\.no\//.test(r.table_page || "") ? [outside(r.table_page, "Se tabellen hos SSB"), "."] : null),
        // The mark is on the tie and not on the figures (the owner, 22 Dec 2026): the figures are SSB's, the tie is the project's draft.
        el("p", { class: "soft tie" }, notReviewed(), " ", r.tie_basis === "label_names_the_section"
          ? "Koblingen mellom dette KOSTRA-tallet og paragrafen: SSBs egen tekst for tallet nevner paragrafen. Ingen person har kontrollert koblingen."
          : "Koblingen mellom dette KOSTRA-tallet og paragrafen er prosjektets egen lesning, ikke kontrollert av en person."),
        own ? el("p", {}, el("strong", {}, own.region_name + ": "), own.figure === null || own.figure === undefined ? "SSB har ikke noe tall for kommunen i " + r.year + (own.ssb_mark ? " (SSBs merke: «" + own.ssb_mark + "»)" : "") + ". Det er ikke det samme som null." : said(own.figure))
          : el("p", { class: "soft" }, code ? "Kommunen du har valgt, står ikke i tabellen." : ["Velg en kommune på ", link("kommune", "kommunesiden"), " for å se dens eget tall her."]),
        el("p", {}, number(r.kommuner_above_zero) + " kommuner har et tall over null, " + number(r.kommuner_zero) + " har null, og " + number(r.kommuner_without_figure) + " har ikke noe tall hos SSB. Å mangle tall er ikke det samme som null.")); }),
    caveats(body));
}
// The way out to the source (issue #405, persona task P-1). For the document: Lovdata's address for it, the ELI the build
// holds (from Lovdata's open data, or for a file without one, made from the document's id in Lovdata's own form). For a
// section: its address at Lovdata where the data has one (issue #411, field lovdata_url). That address is put together by
// the project's connector from Lovdata's pattern, and the words say so; many sections have none, and then only the whole
// document is linked. Nothing is made up here, and the page itself never asks lovdata.no for anything.
const LOVDATA_SECTION = /^https:\/\/lovdata\.no\/(?:lov|forskrift)\/\d{4}-\d\d-\d\d(?:-\d+)?\/[^\s"'<>?#\\]+$/u;
const lovdataAddresses = (d, s) => ({
  whole: d && /^https:\/\/lovdata\.no\/eli\/(lov|forskrift)\/[\d/]+$/.test(d.eli || "") ? d.eli : null,
  own: s && typeof s.lovdata_url === "string" && LOVDATA_SECTION.test(s.lovdata_url) ? s.lovdata_url : null });
function atLovdata(d, s, what = "paragrafen") {
  const { whole, own } = lovdataAddresses(d, s);
  if (!whole && !own) return null;
  return el("p", { class: "soft source" },
    own ? [outside(own, "Les " + what + " hos Lovdata"), whole ? " · " : ""] : null,
    whole ? outside(whole, "Les hele " + itOf(d)[0] + " hos Lovdata") : null,
    " (lovdata.no). Lovteksten og paragrafene her er lest fra Lovdatas åpne datasett.",
    own ? " Adressen til " + what + " er satt sammen av prosjektet etter Lovdatas mønster." : "");
}
// A picture in the source is never copied. Where one stands, the page says so and where to see it (issue #516).
function pictureNote(d, row) {
  if (!row.pictures) return null;
  const { whole, own } = lovdataAddresses(d, row), at = own || whole, one = row.pictures === 1;
  return el("p", {}, "Her har " + itOf(d)[0] + " " + (one ? "et bilde eller en figur" : number(row.pictures) + " bilder eller figurer") + " som ikke vises her. ",
    at ? outside(at, one ? "Se det hos Lovdata" : "Se dem hos Lovdata") : (one ? "Se det" : "Se dem") + " hos Lovdata.");
}
// Where a name is taken out of a text because it may be a private person's: says so, and where the whole text is (issue #546).
function nameLeftOut(d, t) {
  if (!t.names_left_out) return null;
  const { whole, own } = lovdataAddresses(d, t), at = own || whole;
  return el("p", {}, (t.names_left_out === 1 ? "Et navn er tatt ut av teksten her, fordi det kan tilhøre en privatperson." : "Navn er tatt ut av teksten her, fordi de kan tilhøre privatpersoner.") + " Der står det «[navn utelatt]». ",
    at ? outside(at, "Les hele teksten hos Lovdata") : "Hele teksten står hos Lovdata.");
}
// Where the marks of a consolidated EU act ("►M2 … ◄M2") are taken out of the text (issue #502): says so, with the way to the source.
function marksTakenOut(d, s, what = "paragrafen") {
  if (!s || !s.eu_markers_removed) return null;
  const { whole, own } = lovdataAddresses(d, s);
  const said = s.text ? "Teksten er satt sammen av flere EØS-rettsakter. Merkene for hvilken rettsakt som endret teksten, er tatt bort her. "
    : !s.only_eu_markers ? "Overskriften hadde et merke for en EØS-rettsakt. Merket er tatt bort her. "   // no text in the source, marked or not
    // Nothing but a mark in the source: no words are missing here that Lovdata's data has, and it is not called repealed.
    : (what === "paragrafen" ? "Denne paragrafen har ingen ord i Lovdatas datasett, bare merket for en EØS-rettsakt som har endret den."
      : "Det står ingen ord her i Lovdatas datasett, bare merket for en EØS-rettsakt som har endret teksten.") + " Merket er tatt bort her. ";
  return el("p", { class: "soft" }, said,
    own ? outside(own, "Se " + (s.text || s.only_eu_markers ? what : "overskriften") + " hos Lovdata") : whole ? outside(whole, "Se hele " + itOf(d)[0] + " hos Lovdata") : null);
}
// Above the text, since an annex can be very long. "►MX … ◄MX" and "►MZ … ◄MZ" stay in the text: it can be one to be followed only from a later date. ``later_acts`` has
// what the regulation's own list says of each mark (issue #544). A mark the list does not explain gets the general words, and no date is guessed.
// The list itself has no such note: there the mark stands before the entry for the act, not before text from it, and the list says the same (issue #628).
function laterTextNote(s) {
  const marks = [...new Set([...((s && s.text) || "").matchAll(/[►◄]\s*(M[XZ])(?![\p{L}\p{N}])/gu)].map(m => m[1]))].sort();
  if (!marks.length) return null;
  const said = (s.later_acts || []).filter(a => marks.includes(a.mark));
  return [...said.filter(a => a.list_id !== s.id).map(a => el("p", { class: "soft" }, "►" + a.mark + " viser tekst fra " + a.act[0].toLowerCase() + a.act.slice(1) + ". ",
      a.followed_from ? "Den skal følges i EØS fra " + day(a.followed_from) + ", etter listen over rettsakter i forskriften." : "Listen over rettsakter i forskriften sier ikke fra hvilken dato den skal følges i EØS.",
      " ", link("section/" + enc(a.list_id), "Se listen"))),
    said.length < marks.length ? el("p", { class: "soft" }, "►MX og ►MZ viser tekst fra en EØS-rettsakt som kan gjelde først fra en senere dato. Listen over rettsakter i forskriften viser hvilken rettsakt det er.") : null];
}
// A section's own text, and what is to be said of it. ``missing`` is said when the data has no text and no mark explains it.
const sectionText = (d, s, missing) => [laterTextNote(s), s && s.text ? el("div", { class: "text" }, s.text) : s && s.only_eu_markers ? null : el("p", { class: "soft" }, missing), marksTakenOut(d, s)];
const sectionName = number => sectionHead(number, "art. ");
// The name of a section on a page that holds its title: a part is named by its label, cut short, so no chapter its
// title does not carry is made up (QA on PR 237).
const sectionNameWithTitle = (number, title) => sectionPart(number) || sectionHead(number) === NO_PART_NAMED ? short(sectionLabel(number, title), 40) : sectionName(number);
const short = (text, n) => { const t = String(text || ""); return t.length > n ? t.slice(0, n - 1).trimEnd() + "…" : t; };
// A part's head where the title is at hand: a chapter or an appendix by its label, so that "kapI" titled "I" is "Kapittel I"
// (issue #1076). A section or an article keeps the head its number gives.
const sectionHeadWithTitle = (number, title) => sectionPart(number) ? short(sectionLabel(number, title), 40) : sectionHead(number);
// The words of the lab's centre box. A part's label holds its title, so no title follows it (QA on PR 1126).
const centreWords = (number, title, name, law) => sectionPart(number) && title ? [short(sectionLabel(number, title), 60), ""] : [name, short(title || law, 60)];
// A chapter in the trail over a section. A chapter of a law is often numbered by a bare figure, and keeps its title as it is.
const chapterWords = c => sectionPart(c.number) ? sectionLabel(c.number, c.title) : c.title || c.number;
const KINDS_OF_LINK = {
  hjemmel: { label: "Gitt med hjemmel her", line: "solid", cls: "g-hjemmel" },
  hjemmeltekst: { label: "Nevner dette som hjemmel i teksten", line: "dashed", cls: "g-hjemmel" },
  henviser: { label: "Viser hit", line: "dashed", cls: "g-henviser" },
  endrer: { label: "Har endret paragrafen", line: "dotted", cls: "g-endrer" },
  ut: { label: "Paragrafen viser til", line: "dashed", cls: "g-ut" },
  eu: { label: "EU-rettsakter i paragrafen", line: "solid", cls: "g-eu" },
  over: { label: "Står i", line: "solid", cls: "g-over" },
  paragraf: { label: "Paragrafer flest viser til", line: "solid", cls: "g-over" },
  gjennomforer: { label: "Sier selv at det gjennomfører", line: "solid", cls: "g-eu" },
  nevner: { label: "Nevner rettsakten", line: "dashed", cls: "g-henviser" },
  sistendret: { label: "Sist endret ved", line: "dotted", cls: "g-endrer" },
  skjema: { label: "Skjemaer som oppgir dette som hjemmel", line: "solid", cls: "g-skjema" },
  skjemahjemmel: { label: "Lovhjemler skjemaet oppgir", line: "solid", cls: "g-skjema" },
};
// Where the boxes of a picture stand: the centre, and for each box around it its place and where its line ends. `sizes`
// is the number of boxes of each kind of link, in the order they are drawn. Up to nine boxes stand on a ring. From ten
// the ring puts boxes on top of each other, so they stand in two columns, one on each side of the centre, and the picture
// grows downwards to hold them. A line ends at the side of its box that faces the centre, so it stays between the two
// columns and never runs behind another box, which would read as a chain. The columns are split between two kinds where
// that keeps them about even.
function graphPlaces(W, sizes) {
  const cx = W / 2, slots = sizes.reduce((n, size) => n + size, 0);
  if (slots <= 9) {
    const H = 470, cy = H / 2, rx = 285, ry = 175;
    return { H, cx, cy, at: Array.from({ length: slots }, (_, i) => { const angle = -Math.PI / 2 + (2 * Math.PI * i) / slots, x = cx + rx * Math.cos(angle), y = cy + ry * Math.sin(angle); return { x, y, end: [x, y] }; }) };
  }
  let before = 0;
  const ends = sizes.map(size => before += size);
  const even = ends.reduce((best, n) => Math.abs(n - slots / 2) < Math.abs(best - slots / 2) ? n : best, 0);
  const left = Math.abs(even - slots / 2) <= 3 ? even : Math.ceil(slots / 2);
  const step = 56, H = Math.max(left, slots - left) * step + 20, cy = H / 2;
  const column = (count, x, side) => Array.from({ length: count }, (_, row) => { const y = cy + (row - (count - 1) / 2) * step; return { x, y, end: [x + side * 84, y] }; });
  return { H, cx, cy, at: [...column(left, 92, 1), ...column(slots - left, W - 92, -1)] };
}
// A label cut to the width it has in the picture, measured in the page's own font: letters differ too much in width for
// a number of characters to say what fits.
let pen;   // made at the first picture: the tests run this file without a page
function fitted(text, width, font) {
  let t = String(text || "");
  pen ||= document.createElement("canvas").getContext("2d");
  pen.font = font + " " + getComputedStyle(document.body).fontFamily;
  if (pen.measureText(t).width <= width) return t;
  while (t && pen.measureText(t.trimEnd() + "…").width > width) t = t.slice(0, -1);
  return t.trimEnd() + "…";
}
// One picture of a node and what is nearest to it. Every node is a link; the same content stands as lists below it,
// so nothing is only in the picture. On a screen too narrow for its words to be read the picture is not shown
// (styles.css, issue #398), and neither is what stands on the page only to explain it: that carries the class "with-graph".
function focusGraph(centre, groups) {
  const NS = "http://www.w3.org/2000/svg";
  const svg = (tag, attrs, ...children) => { const n = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs || {})) if (v !== null && v !== undefined) n.setAttribute(k, v); n.append(...children.flat().filter(c => c !== null && c !== undefined)); return n; };
  const W = 760;
  const shown = groups.filter(g => g.nodes.length).map(g => ({ ...g, picked: g.nodes.slice(0, g.max || 4) }));
  const { H, cx, cy, at } = graphPlaces(W, shown.map(g => g.picked.length + (g.nodes.length > g.picked.length ? 1 : 0)));
  const root = svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "graph", role: "group", "aria-label": "Bilde av " + centre.label + " og det som er nærmest knyttet til den. Det samme står som lister på siden." });
  const lines = svg("g", {}), nodes = svg("g", {});
  let slot = 0;
  const place = () => at[slot++];
  const box = (x, y, w, h, cls, whole, under, hash, kind, onClick) => {
    const first = fitted(whole, w - 16, "600 13px"), second = under && fitted(under, w - 16, "400 11.5px");   // the sizes of .n1 and .n2 in styles.css
    // The name of a box holds the words it shows, as they are shown, so that a reader who speaks to the machine can say what
    // they see (WCAG 2.5.3). Where the box has cut them, the whole follows.
    const shownAs = first + (second ? " " + second : ""), all = whole + (under ? ", " + under : "");
    const title = kind + (first === whole && (second || "") === (under || "") ? shownAs : shownAs + " (" + all + ")");
    const inner = [svg("rect", { x: x - w / 2, y: y - h / 2, width: w, height: h, rx: 8, class: "node " + cls }),
      svg("text", { x, y: second ? y - 3 : y + 5, "text-anchor": "middle", class: "n1" }, first), " ", second ? svg("text", { x, y: y + 14, "text-anchor": "middle", class: "n2" }, second) : null];
    if (!hash && !onClick) return svg("g", {}, svg("title", {}, title), inner);
    const a = svg("a", { href: hash ? "#" + hash : "#", "aria-label": title }, svg("title", {}, title), inner);
    if (onClick) a.addEventListener("click", event => { event.preventDefault(); onClick(); });
    return a;
  };
  for (const g of shown) {
    const kind = KINDS_OF_LINK[g.key];
    for (const n of g.picked) {
      const { x, y, end } = place();
      lines.append(svg("line", { x1: cx, y1: cy, x2: end[0], y2: end[1], class: "edge " + kind.cls + " " + kind.line }));
      nodes.append(box(x, y, 168, 46, kind.cls, n.label, n.sub, n.hash, kind.label + ": "));
    }
    if (g.nodes.length > g.picked.length) {
      const { x, y, end } = place();
      lines.append(svg("line", { x1: cx, y1: cy, x2: end[0], y2: end[1], class: "edge " + kind.cls + " " + kind.line }));
      nodes.append(box(x, y, 168, 46, kind.cls + " more", "+ " + number(g.nodes.length - g.picked.length) + " til", "se listen under", null,
        kind.label + ": ", () => { const t = document.getElementById("liste-" + g.key) || document.getElementById("liste-alle"); if (t) { t.scrollIntoView(); t.focus({ preventScroll: true }); } }));
    }
  }
  nodes.append(box(cx, cy, 210, 58, "centre", centre.label, centre.sub, null, ""));
  root.append(lines, nodes);
  const legend = el("ul", { class: "legend", "aria-label": "Tegnforklaring" }, shown.map(g => el("li", {}, el("span", { class: "swatch " + KINDS_OF_LINK[g.key].cls + " " + KINDS_OF_LINK[g.key].line, "aria-hidden": "true" }), KINDS_OF_LINK[g.key].label + " (" + number(g.nodes.length) + ")")));
  return el("figure", { class: "graphbox" }, root, legend);
}

async function section(id) {
  const movedOn = pageWatch();
  if (id.startsWith("outside_text:")) return outsideText(id);   // a text outside the sections (issue #515) has the same kind of address
  const [body, incoming, outgoing, acts, history] = await Promise.all([api("/sections/" + enc(id)), all("/sections/" + enc(id) + "/referred-by"), all("/sections/" + enc(id) + "/refers-to"),
                                                              api("/sections/" + enc(id) + "/eu-acts"), api("/sections/" + enc(id) + "/changes")]);
  const onSection = await formsOn("/sections/" + enc(id) + "/forms");
  const duty = await formsOn("/sections/" + enc(id) + "/duties");   // null when the build has no duty candidates
  const further = await api("/sections/" + enc(id) + "/more-duties").catch(notThere);   // null when the build has no further candidates; an empty list for most sections
  const meets = await api("/sections/" + enc(id) + "/duty-service").catch(notThere);   // null when the build has no such reading; an empty list for most sections
  const services = await api("/sections/" + enc(id) + "/services").catch(notThere);   // null when the build has no service types; an empty list for many sections
  const indicators = await api("/sections/" + enc(id) + "/kostra-indicators").catch(notThere);   // null when the build has no such table; an empty list for nearly every section
  const areas = await api("/sections/" + enc(id) + "/service-areas").catch(notThere);   // null when the build has no service areas; an empty list for nearly every section
  const power = await api("/documents/" + enc(body.data.document.id) + "/who-can-change").catch(notThere);   // null when the build does not say it (issue #593)
  const kept = await api("/sections/" + enc(id) + "/versions").catch(notThere);   // null when the build keeps no earlier wordings
  const before = await api("/sections/" + enc(id) + "/earlier-law").catch(notThere);   // null when the build has no older versions; so for most laws
  const comments = await api("/sections/" + enc(id) + "/comments").catch(notThere);   // null when the build has no comments from rundskriv; an empty list for most sections
  const commented = comments && comments.data.length ? comments : null;
  const [korHere, reportingHere] = await Promise.all(["/kor-duties", "/reporting-duties"].map(path => api("/sections/" + enc(id) + path).catch(notThere)));   // null when the build has none
  const [rulings, remarks, asked, bills] = await Promise.all(["court-decisions", "preparatory-works", "circular-requirements", "bill-remarks"].map(of => api("/sections/" + enc(id) + "/" + of).catch(notThere)));   // null when the build has none; an empty list for most sections
  const regelide = await api("/sections/" + enc(id) + "/regelide-services").catch(() => null);   // null when the build has no Regel-IDE services
  const localRules = await api("/sections/" + enc(id) + "/local-regulations").catch(notThere);   // null when the build has none; an empty list for most sections
  const ofState = await api("/sections/" + enc(id) + "/state-services").catch(notThere);   // null when the build has none; an empty list for most sections
  const checked = await api("/sections/" + enc(id) + "/checklist-points").catch(notThere);   // null when the build has no checklists; an empty list for nearly every section
  const s = body.data, d = s.document;
  // Many forms state a whole law or regulation as their legal basis and no section: they are counted for the document, and said to be so.
  const onDocument = await formsOn("/documents/" + enc(d.id) + "/forms");
  if (movedOn()) return;
  const wholeForms = onDocument ? new Set(onDocument.data.filter(l => l.to_kind !== "section").map(l => l.form_id)).size : 0;
  const name = sectionNameWithTitle(s.number, s.title), law = docName(d.title, d.short_title);
  const title = sectionLabel(s.number, s.title, "Artikkel ");
  visit(name + " " + short(law, 26));
  const fromNode = r => ({ label: r.from_section_id ? sectionName(r.from_section_number) : docName(r.from_document_title, r.from_document_short_title),
                           sub: r.from_section_id ? docName(r.from_document_title, r.from_document_short_title) : (KIND[(r.from_document_id || "").split(":")[0]] || ""), hash: r.from_section_id ? "section/" + enc(r.from_section_id) : "document/" + enc(r.from_document_id), doc: r.from_document_id, row: r });
  const unique = nodes => { const seen = new Set(); return nodes.filter(n => !seen.has(n.hash) && seen.add(n.hash)); };
  const skjema = onSection ? unique(onSection.data.map(formNode)) : [];
  const hjemmel = unique(incoming.data.filter(issuedUnder).map(fromNode));
  const hjemmeltekst = unique(incoming.data.filter(basisInText).map(fromNode));
  const henviser = unique(incoming.data.filter(r => r.type === "HENVISER_TIL").map(fromNode));
  // What has changed the section: the acts Lovdata's note under it names, newest first. An act that is itself in the
  // data is a link; most amending acts are not, since the packs hold the laws in force and not the acts that changed them.
  // An act that marks the section as one it changes while the note leaves it out has no link of a note; its name is read from its id (issue #206).
  const actName = r => r.act_title ? docName(r.act_title, r.act_short_title) : actWords(r.act_href || "lov/" + String(r.act_id || "").slice(4));
  // An act the note names only as setting when a change applies is left out, unless it marks the section itself as one it changes.
  const endrer = unique(history.data.filter(r => r.role !== "commencement" || r.marked_by_act).map(r => ({ label: actName(r), sub: r.act_title && r.act_date ? day(r.act_date) : null,
    hash: r.act_title ? "document/" + enc(r.act_id) : "act:" + (r.act_href || r.act_id), real: Boolean(r.act_title), origin: r.origin, act: r.act_id, date: r.act_date,
    marked: r.source === "act_marking" }))).map(n => n.real ? n : { ...n, hash: null });
  const markedFrom = history.page && history.page.every_act_marked_from !== undefined ? history.page.every_act_marked_from : undefined;   // undefined: the build has no markings
  const historyLimits = markedFrom === undefined ? notComplete : checkedAgainstActs(markedFrom);
  const noteWords = (history.data.find(r => r.note) || {}).note;
  const withOrigin = history.data.some(r => r.origin !== undefined);   // the build knows where acts came from
  const ut = unique(outgoing.data.map(r => r.to_id
    ? { label: r.to_kind === "section" ? sectionName(r.to_section_number) : docName(r.to_document_title, r.to_document_short_title),
        sub: r.to_kind === "section" ? docName(r.to_document_title, r.to_document_short_title) : (KIND[r.to_kind] || ""), hash: r.to_kind === "section" ? "section/" + enc(r.to_id) : "document/" + enc(r.to_document_id), row: r }
    : { label: r.citation || r.href || "ukjent mål", sub: "ikke plassert", hash: null, row: r }).filter(n => n.hash));
  const notPlaced = outgoing.data.filter(r => !r.to_id);
  const eu = acts.data.map(a => ({ label: a.act.toUpperCase(), sub: a.carries_out ? "sier selv: gjennomfører" : "nevnt", hash: "eu-act/" + enc(a.act), act: a }));
  const groups = [
    { key: "over", nodes: [{ label: law, sub: KIND[d.kind] || d.kind, hash: "document/" + enc(d.id) }], max: 1 },
    { key: "hjemmel", nodes: hjemmel, max: 4 }, { key: "hjemmeltekst", nodes: hjemmeltekst, max: 2 }, { key: "henviser", nodes: henviser, max: 4 }, { key: "endrer", nodes: endrer, max: 2 },
    { key: "ut", nodes: ut, max: 3 }, { key: "eu", nodes: eu, max: 3 }, { key: "skjema", nodes: skjema, max: 3 },
  ];
  // --- what is touched if this provision is changed: counted outward from the section, one layer at a time ---
  const regs = [...new Set(hjemmel.map(n => n.doc))];
  const refDocs = [...new Set(henviser.map(n => n.doc))];
  const ownRefs = henviser.filter(n => n.doc === d.id).length;
  const layer3 = regs.length ? el("div", {}, el("p", { class: "soft" }, "Henter …")) : null;
  const tied = services ? services.data : [], registered = registeredOf(tied), figures = sectionFigures(services || { data: [] }, areas);
  const areaLines = areas ? areas.data.flatMap(a => a.cost_lines) : [], one = figures.spending.length === 1 ? figures.spending[0] : null;
  const duties = [duty, further].flatMap(found => found ? found.data : []);   // a section is in one of the two, never in both
  // Everything found around the section, in the order it stands on the page: how many, what, and the block that holds it. A new
  // kind of content is one entry here. What was looked for and not found is named in one line below, never as a row of zeros.
  const around = [
    { n: commented ? commented.data.length : 0, label: "kommentarer, rundskriv og veiledere om paragrafen", one: "kommentar, rundskriv eller veileder om paragrafen", none: comments && !(asked && asked.data.length) ? "rundskriv og veiledere" : null, target: "liste-veiledning" },
    { n: asked ? asked.data.length : 0, label: "krav til kommunen i rundskriv, funnet av KI", one: "krav til kommunen i et rundskriv, funnet av KI", target: "liste-rundskrivkrav", mark: notReviewed },   // nothing is said where there is none: only a few documents are read
    { n: rulings ? rulings.data.length : 0, label: "avgjørelser fra Høyesterett nevner paragrafen", one: "avgjørelse fra Høyesterett nevner paragrafen", none: rulings ? "avgjørelser fra Høyesterett siden november 2021" : null, target: "liste-dommer", mark: notReviewed },
    { n: bills ? bills.data.length : 0, label: "merknader fra regjeringen om paragrafen, i lovforslaget", one: "merknad fra regjeringen om paragrafen, i lovforslaget", none: bills ? "merknader i regjeringens lovforslag" : null, target: "liste-lovforslag", mark: notReviewed },
    { n: remarks ? remarks.data.length : 0, label: "avsnitt i innstillinger fra Stortinget nevner paragrafen", one: "avsnitt i en innstilling fra Stortinget nevner paragrafen", none: remarks ? "forarbeider fra Stortinget" : null, target: "liste-forarbeider", mark: notReviewed },
    { n: duties.length, label: "kandidater: ord i paragrafen kan legge en plikt på kommunen", one: "kandidat: ord i paragrafen kan legge en plikt på kommunen", target: duty && duty.data.length ? "liste-plikt" : "liste-plikt-flere", mark: notReviewed },
    { n: korHere ? korHere.data.length : 0, label: "rapporteringsplikter i KOR oppgir paragrafen som hjemmel", one: "rapporteringsplikt i KOR oppgir paragrafen som hjemmel", target: "liste-kor" },
    { n: reportingHere ? reportingHere.data.length : 0, label: "kandidater: paragrafen kan kreve at kommunen rapporterer eller dokumenterer", one: "kandidat: paragrafen kan kreve at kommunen rapporterer eller dokumenterer", target: "liste-rapportering", mark: notReviewed },
    { n: tied.length, label: "tjenester paragrafen kan gjelde", one: "tjeneste paragrafen kan gjelde: " + (tied.length ? tied[0].service.label : ""), none: services && services.page.through_chapters ? (regelide && regelide.data.length ? "andre tjenester" : "tjenester") : null, target: "liste-tjenestetype", mark: notReviewed },
    { n: registered.length, label: "digitale tjenester og skjemaer kommuner har registrert", one: "digital tjeneste eller skjema en kommune har registrert", none: tied.length ? "digitale tjenester og skjemaer registrert av kommuner" : null, target: "liste-digitale" },
    { n: regelide ? regelide.data.length : 0, label: "tjenester i Regel-IDEs katalog oppgir paragrafen som hjemmel", one: "tjeneste i Regel-IDEs katalog oppgir paragrafen som hjemmel", target: "liste-regelide", mark: notReviewed },
    { n: ofState ? ofState.data.length : 0, label: "flere statlige tjenester bygger på paragrafen, mener KI", one: "statlig tjeneste til bygger på paragrafen, mener KI", target: "liste-statlige" },
    { n: localRules ? localRules.page.total : 0, label: "lokale forskrifter er kunngjort med hjemmel i paragrafen siden 2001", one: "lokal forskrift er kunngjort med hjemmel i paragrafen siden 2001", target: "liste-lokale" },
    { n: checked ? checked.data.length : 0, label: "sjekkpunkter for byggesak viser til paragrafen", one: "sjekkpunkt for byggesak viser til paragrafen", target: "liste-sjekkpunkter", mark: notReviewed },
    { n: areaLines.length, label: "regnskapslinjer med kostnad for tjenesteområdet", one: "regnskapslinje med kostnad for tjenesteområdet", none: areas && !areas.data.length ? "tall fra kommunene for et tjenesteområde" : null, target: "liste-tjeneste" },
    { n: figures.spending.length, figure: one ? kroner(one.net) : null, label: "KOSTRA-funksjoner med kostnad for hele landet", one: one ? "brukte " + ACCOUNTS_OF[one.level] + " netto på hele funksjonen " + one.label + " i " + one.year + ", for hele landet og ikke for paragrafen" : "",
      none: services && services.page.through_chapters && !areaLines.length ? "kostnad" : null, target: "liste-kostnad" },
    { n: figures.counts.length, figure: figures.counts.length === 1 ? number(figures.counts[0].count) : null, label: "tall for hvor mange tjenestene når i hele landet, ikke for paragrafen",
      one: figures.counts.length === 1 ? figures.counts[0].words + " i hele landet i " + figures.counts[0].year + ", for hele tjenesten og ikke for paragrafen" : "", target: "liste-kostnad", mark: notReviewed },
    { n: figures.users.length, figure: figures.users.length === 1 ? number(figures.users[0].users) : null, label: "tall for brukere i hele landet, ikke for paragrafen", one: figures.users.length === 1 ? "brukere i hele landet i " + figures.users[0].users_year + " (" + figures.users[0].users_label + "), for hele tjenesteområdet og ikke for paragrafen" : "", target: "liste-kostnad" },
    { n: indicators && indicators.data ? indicators.data.length : 0, label: "KOSTRA-tall per kommune", one: "KOSTRA-tall per kommune", target: "liste-kostra", mark: notReviewed },
    { n: skjema.length, label: "rapporteringsskjemaer oppgir paragrafen som hjemmel", one: "rapporteringsskjema oppgir paragrafen som hjemmel", none: onSection && onDocument && !wholeForms ? "rapporteringsskjemaer" : null, target: "liste-skjema" },
    { n: wholeForms, label: "rapporteringsskjemaer oppgir hele " + WHOLE(d) + " som hjemmel, uten å nevne paragraf", one: "rapporteringsskjema oppgir hele " + WHOLE(d) + " som hjemmel, uten å nevne paragraf", hash: "forms/" + enc(d.id) },
    { n: hjemmel.length, label: "forskrifter er gitt med hjemmel i paragrafen", one: "forskrift er gitt med hjemmel i paragrafen", none: "forskrifter gitt med hjemmel her", target: "liste-hjemmel" },
    { n: hjemmeltekst.length, label: "bestemmelser nevner paragrafen som hjemmel i teksten sin", one: "bestemmelse nevner paragrafen som hjemmel i teksten sin", target: "liste-hjemmeltekst" },
    { n: henviser.length, label: (henviser.some(n => n.row.place) ? "steder" : "bestemmelser") + " i " + number(refDocs.length) + (refDocs.length === 1 ? " dokument" : " dokumenter") + " viser hit" + (ownRefs ? ", " + number(ownRefs) + " av dem i samme " + (d.kind === "law" ? "lov" : "forskrift") : ""),
      one: "bestemmelse viser hit", none: "henvisninger hit", target: "liste-henviser" },
    { n: ut.length, label: "bestemmelser og dokumenter paragrafen viser til", one: "bestemmelse eller dokument paragrafen viser til", target: "liste-ut" },
    { n: eu.length, label: "EU-rettsakter lenkes det til fra paragrafen", one: "EU-rettsakt lenkes det til fra paragrafen", none: "EU-rettsakter", target: "liste-eu" },
  ];
  const jumpTo = (target, words) => { const b = el("button", { type: "button", class: "jump" }, words); b.addEventListener("click", () => { const to = document.getElementById(target) || document.getElementById("liste-kommentar") || document.getElementById("liste-uttalelse"); if (to) { to.scrollIntoView(); to.focus({ preventScroll: true }); } }); return b; };
  const notFound = around.filter(a => !a.n && a.none).map(a => a.none);
  const listed = words => words.length < 2 ? words.join("") : words.slice(0, -1).join(", ") + " eller " + words[words.length - 1];
  const noUsers = tied.length && !areaLines.length && !figures.users.length && !figures.counts.length;
  const notRead = rulings && (remarks || bills) ? "" : rulings ? "Forarbeider" : remarks || bills ? "Rettsavgjørelser" : "Rettsavgjørelser og forarbeider";   // what this build has not read at all
  const impact = el("section", { class: "impact", "aria-labelledby": "impact-title" },
    el("h3", { id: "impact-title" }, "Hva henger sammen med ", el("span", { class: "impact-name" }, name)),
    el("p", { class: "soft" }, "Oversikten sier hva som er knyttet til bestemmelsen, ikke hva en endring vil bety."),
    around.some(a => a.n) ? el("ul", { class: "layers around" }, around.filter(a => a.n).map(a => { const words = a.n === 1 ? a.one : a.label;
      return el("li", { class: a.figure && a.figure.length > 4 ? "wide" : null }, el("span", { class: "figure" }, a.figure || number(a.n)), el("span", {}, a.hash ? link(a.hash, words) : jumpTo(a.target, words), a.mark ? [" ", a.mark()] : null)); })) : null,
    notFound.length ? el("p", { class: "soft" }, "Vi fant ikke " + listed(notFound) + " knyttet til paragrafen i dataene. Det kan likevel finnes.") : null,
    noUsers || notRead ? el("p", { class: "soft" }, noUsers ? "Vi har ikke tall for antall brukere ennå. " : "", notRead ? notRead + (noUsers ? " er heller ikke med ennå." : " er ikke med ennå.") : "") : null,
    layer3 ? [el("h4", {}, "Neste steg: det som viser til disse forskriftene"), layer3] : null,
    el("p", {}, link("lab/" + enc(s.id), "Prøv en endring i lovlaben"), " · ", link("arbeidsbenk/paragraf/" + enc(s.id), "Lag et utkast til konsekvenskapittel"), " · ", link("arbeidsbenk/stortinget/" + enc(s.id), "Lag et bakgrunnsnotat til Stortinget")));
  // A long list shows its first rows and folds the rest (the owner, 22 Dec 2026: what the reader needs comes first). Every
  // row is still on the page, one press away, and the heading over the list says how many there are.
  const LIST_SHOWN = 12;
  const folded = items => items.length <= LIST_SHOWN + 3 ? el("ul", { class: "list" }, items)
    : [el("ul", { class: "list" }, items.slice(0, LIST_SHOWN)), el("details", { class: "more" }, el("summary", {}, "Vis de " + number(items.length - LIST_SHOWN) + " andre"), el("ul", { class: "list" }, items.slice(LIST_SHOWN)))];
  const list = (key, nodes, empty) => el("section", { class: "group", id: "liste-" + key, tabindex: "-1", "aria-label": KINDS_OF_LINK[key].label },
    el("h3", {}, KINDS_OF_LINK[key].label + " (" + number(nodes.length) + ")"),
    nodes.length ? folded(nodes.map(n => el("li", {}, n.hash ? link(n.hash, n.label + (n.sub && n.sub.length > 12 ? " " + n.sub : "")) : n.label, n.sub && n.sub.length <= 12 ? el("span", { class: "tag", style: "margin-left:8px" }, n.sub) : null,
      n.row && n.row.evidence ? el("div", { class: "soft" }, "Lest fra: ", n.row.evidence, placeWords(n.row)) : null, n.row ? ownNumberNote(n.row) : null))) : el("p", { class: "soft" }, empty));
  show(trailBar(),
    el("p", { class: "crumbs" }, link("document/" + enc(d.id), d.title), s.chapters.slice().reverse().map(c => [" › ", chapterWords(c)])),
    atLovdata(d, s),
    el("h1", { class: "small" }, title), ministryLine(d),
    s.status !== "in_force" ? el("p", {}, el("span", { class: "tag strong" }, "Paragrafen er merket som opphevet i kilden")) : null,
    ["not_in_force", "in_force_in_part"].includes(d.in_force_state) ? inForceNote(d) : null, d.will_be_repealed_by ? repealNotes(d) : null,
    s.number_first ? el("p", { class: "soft" }, "Denne posten står for paragrafene " + s.number_first + " til " + s.number_last + ".") : null,
    // What the reader came for stands first (the owner, 22 Dec 2026): the section's own text, then what it means for a
    // kommune (duty, services, users and cost), then what hangs on it, then the lists, and the figure last.
    pictureNote(d, s),
    el("details", { class: "lawtext", open: s.text && s.text.length < 2500 ? "" : null }, el("summary", {}, "Paragrafens tekst"),
      sectionText(d, s, "Ingen tekst i dataene våre for denne paragrafen.")),
    earlierWordings(kept ? kept.data : null, { title: s.title, text: s.text || "", kind: d.kind }),
    earlierLaw(before ? before.data : null),
    // The owner's question (26 Dec 2026): if this provision is changed, which kommuner, how many people, what it costs and which services.
    consequence.block({ sections: [s.id], name: sectionHeadWithTitle(s.number, s.title) }, { id: "liste-konsekvens" }),
    // Then everything around it, how much and where on the page, so that nobody has to scroll to learn what is there.
    impact, whoCanChange(s, power),
    commented ? commentsBlock(commented) : null, commented ? null : notReadBlock(comments, "paragrafen"),
    asked && asked.data.length ? requirementsBlock(asked) : null,
    rulings && rulings.data.length ? rulingsBlock(rulings) : null, bills && bills.data.length ? billsBlock(bills) : null, remarks && remarks.data.length ? remarksBlock(remarks, bills) : null,
    duty && duty.data.length ? el("section", { class: "group", id: "liste-plikt", tabindex: "-1", "aria-label": "Kandidat: plikt for kommunen" },
      el("h3", {}, "Kandidat: kan legge en plikt på kommunen ", notReviewed()),
      el("p", { class: "soft" }, "Et program har funnet ord som «kommunen skal» i paragrafen. Ingen person har validert at den legger en plikt på kommunen. ", link("duties-doc/" + enc(s.document_id || d.id), "Se alle kandidatene i " + (d.kind === "law" ? "loven" : "forskriften"))),
      el("ul", { class: "list" }, duty.data.map(dutyItem)), caveats(duty)) : null,
    further && further.data.length ? el("section", { class: "group", id: "liste-plikt-flere", tabindex: "-1", "aria-label": "Kandidat: plikt for kommunen, funnet på en annen måte" },
      el("h3", {}, "Kandidat: kan legge en plikt på kommunen ", notReviewed()),
      el("p", { class: "soft" }, "Ordene er paragrafens egne. Ingen person har validert at de legger en plikt på kommunen. ", link("duties-doc/" + enc(s.document_id || d.id), "Se alle kandidatene i " + (d.kind === "law" ? "loven" : "forskriften"))),
      el("ul", { class: "list" }, further.data.map(moreDutyItem)), caveats(further)) : null,
    meets && meets.data.length ? dutyServiceBlock(meets) : null,
    korHere && korHere.data.length ? korList("Rapporteringsplikter som oppgir paragrafen som hjemmel", korHere) : null,
    reportingHere && reportingHere.data.length ? reportingOnSection(reportingHere) : null,
    tied.length ? sectionServicesBlock(services, d) : null,
    regelide && regelide.data.length ? el("section", { class: "group", id: "liste-regelide", tabindex: "-1", "aria-label": "Tjenester i Regel-IDEs katalog" },
      el("h3", {}, "Tjenester i Regel-IDEs katalog som oppgir paragrafen som hjemmel (" + number(regelide.data.length) + ")"),
      regelideMark(regelide), el("ul", { class: "list" }, regelide.data.map(t => regelideItem(t, s.id))),
      el("p", { class: "soft" }, link("regelide", "Se hele katalogen med hjemlene")), caveats(regelide)) : null,
    ofState && ofState.data.length ? stateServicesHere(ofState) : null,
    localRules && localRules.data.length ? localRegulationsBlock(localRules) : null,
    checked && checked.data.length ? sectionChecklist(checked, s.id) : null,
    areas && areas.data.length ? el("section", { class: "group", id: "liste-tjeneste", tabindex: "-1", "aria-label": "Tjenesteområde, brukere og kostnad" },
      el("h3", {}, "Tjenesteområde prosjektet har koblet paragrafen til ", notReviewed()),
      el("p", { class: "soft" }, "Prosjektet har koblet paragrafen til et tjenesteområde. Koblingen er ikke validert. Tallene under er for hele tjenesteområdet i kommunenes regnskap, ikke for denne paragrafen."),
      areas.data.map(serviceAreaBlock), caveats(areas)) : null,
    sectionCostBlock(figures),
    kostraIndicators(indicators, keep.get("kommune")),
    hjemmel.length ? list("hjemmel", hjemmel, "") : null,
    hjemmeltekst.length ? [list("hjemmeltekst", hjemmeltekst, ""), el("p", { class: "soft" }, "Ordene «hjemmel i» står ved paragrafen i teksten til disse bestemmelsene. Det kan være bestemmelsens egen hjemmel, eller en omtale av noe som er gitt med hjemmel i paragrafen. Programmet skiller ikke de to.")] : null,
    henviser.length ? list("henviser", henviser, "") : null,
    el("section", { class: "group", id: "liste-endrer", tabindex: "-1", "aria-label": "Paragrafens historikk" },
      el("h3", {}, "Paragrafens historikk" + (endrer.length ? " (" + number(endrer.length) + ")" : "")),
      endrer.length ? [el("p", { class: "soft" }, markedFrom === undefined ? "Lover og forskrifter som noten under paragrafen nevner, nyeste først. "
            : "Lover og forskrifter som noten under paragrafen nevner, og lover som selv sier at de endrer paragrafen, nyeste først. ",
          withOrigin ? "For lover kunngjort fra " + ORIGIN_FROM + " står forslaget, innstillingen og Stortingets lovvedtak under, slik Lovdata oppgir dem i Norsk Lovtidend. " : "",
          "Hva hver endring gikk ut på, står ikke i dataene. ", historyLimits),
        el("ul", { class: "list" }, endrer.map(n => el("li", {}, n.hash ? link(n.hash, n.label) : n.label, n.sub ? el("span", { class: "tag", style: "margin-left:8px" }, n.sub) : null,
          n.marked ? el("div", { class: "soft" }, el("span", { class: "tag" }, "Ikke i noten"), " Står ikke i noten; endringsloven sier selv at den endrer paragrafen.") : null,
          n.origin ? originLine(n.origin) : withOrigin && beforeOrigin(n.act) ? el("div", { class: "soft" }, "Kunngjort før " + ORIGIN_FROM + ": Stortingets vedtak er ikke i dataene.") : null))),
        noteWords ? el("details", {}, el("summary", {}, "Noten slik Lovdata skriver den"), el("p", { class: "soft" }, noteWords)) : null]
        : el("p", { class: "soft" }, d.kind === "law" ? ["Paragrafen har ingen note om endringer i dataene våre" + (markedFrom === undefined ? "" : ", og ingen lov sier selv at den endrer den") + ". Det betyr ikke at den aldri er endret. ", historyLimits] : ["Historikken til paragrafer i forskrifter er ikke med. Nevner noten den siste endringen av forskriften, står paragrafen i ", link("changed-doc/" + enc(d.id), "listen over endrede paragrafer"), "."])),
    ut.length ? list("ut", ut, "") : null,
    notPlaced.length ? el("p", { class: "soft" }, number(notPlaced.length) + " henvisninger fra paragrafen er ikke plassert på et dokument i dataene våre, for eksempel til avtaler og dokumenter utenfor de to datasettene.") : null,
    eu.length ? list("eu", eu, "") : null,
    skjema.length ? formsList("liste-skjema", "Skjemaer som oppgir paragrafen som hjemmel", onSection.data, onSection) : null,
    // The figure of the same links is folded and stands last: it shows nothing the lists do not, and the reader came for the text.
    el("details", { class: "lawtext not-in-note with-graph" }, el("summary", {}, "Se sammenhengene som figur"),
      el("div", { class: "text" }, el("p", { class: "soft" }, "Velg en boks for å sette den i midten. Det samme står som lister på siden."), focusGraph({ label: name, sub: law }, groups))),
    incoming.cut || outgoing.cut ? el("p", { class: "soft" }, "Listene er kuttet ved 1000 rader.") : null,
    caveats(incoming));
  foot(body, onSection, withOrigin ? history : null, korHere && korHere.data.length ? korHere : null, areas && areas.data.length ? areas : null, tied.length ? services : null, meets && meets.data.length ? meets : null, commented && someOf(commented, commented.data), rulings && rulings.data.length ? rulings : null, bills && bills.data.length ? bills : null, remarks && remarks.data.length ? remarks : null, checked && checked.data.length ? checked : null, circularsOf(asked));
  // Layer 2, fetched after the view is shown: how much refers in turn to each regulation issued under the section.
  if (layer3) {
    const BOUND = 40;
    // The page is already shown, so a failure is told here and not over the whole page. A sum without one of them would be too low.
    const layer2 = async () => {
    const briefs = await Promise.all(regs.slice(0, BOUND).map(doc => api("/documents/" + enc(doc), { brief: 1 }).then(b => b.data).catch(notThere))).catch(() => null);
    if (!briefs) { layer3.replaceChildren(notFetched("tallet", layer2)); return; }
    // What lands on each of those documents or on a section of it, from another document. A regulation's references to
    // itself are left out: they say nothing about how far a change reaches.
    const known = briefs.filter(Boolean).sort((x, y) => y.referred_by_others - x.referred_by_others);
    const total = known.reduce((n, b) => n + b.referred_by_others, 0);
    layer3.replaceChildren(...[
      el("p", {}, el("span", { class: "figure inline" }, number(total)), " henvisninger og hjemler fra andre dokumenter lander i sin tur på " + (regs.length > BOUND ? "de " + BOUND + " første av " : "") + (regs.length === 1 ? "forskriften eller på paragrafer i den." : "disse " + number(regs.length) + " dokumentene eller på paragrafer i dem.")),
      known.filter(b => b.referred_by_others).length ? el("ul", { class: "list" }, known.filter(b => b.referred_by_others).slice(0, 5).map(b => el("li", {}, link("document/" + enc(b.id), docName(b.title, b.short_title)), el("span", { class: "tag", style: "margin-left:8px" }, number(b.referred_by_others) + " fra andre dokumenter")))) : null,
      el("p", { class: "soft" }, "Tallet teller alt som viser til dokumentet eller en paragraf i det fra et annet dokument, ikke bare det som har med denne paragrafen å gjøre. Dokumentets henvisninger til seg selv er ikke med.")].filter(Boolean));
    };
    await layer2();
  }
}

// How many reporting forms state the document, or a section of it, as legal basis (issue #302), with the way to the same forms.
function formsOnDocument(d, forms) {
  const n = forms && forms.page ? forms.page.forms : null;
  if (n === null || n === undefined) return null;
  const name = docName(d.title, d.short_title);
  return el("p", {}, el("span", { class: "tag" }, "Skjemaer"), " ", n ? [number(n) + (n === 1 ? " rapporteringsskjema oppgir" : " rapporteringsskjemaer oppgir") + " dokumentet eller en paragraf i det som lovhjemmel. ",
    link("forms/" + enc(d.id), "Se skjemaene som oppgir " + name), ". "] : "Ingen rapporteringsskjemaer i Oppgaveregisteret oppgir dokumentet som lovhjemmel i dataene. ");
}
// Text that stands outside the sections of a document (issue #515): an annex, an EU act, remarks. It is listed among the sections where it
// stands in the source, and has a page of its own.
const outsideName = t => (t.title || "Tekst uten overskrift") + (t.part > 1 ? " (fortsettelse)" : "");
// One page of a document's sections as list items, with the texts outside them where the source has them. What is put in is taken
// from `waiting`; `last` says that no more sections follow.
function inOrder(sections, waiting, last) {
  const items = [], before = ordinal => {
    while (waiting.length && waiting[0].after_sections < ordinal) {
      const t = waiting.shift();
      items.push(el("li", {}, link("section/" + enc(t.id), outsideName(t)), el("span", { class: "tag", style: "margin-left:8px" }, "utenfor paragrafene"),
        t.headings_above.length ? el("div", { class: "soft" }, "Under: " + t.headings_above.map(h => short(h, 80)).join(" › ")) : null));
    }
  };
  for (const s of sections) {
    before(s.ordinal);
    items.push(el("li", {}, link("section/" + enc(s.id), sectionLabel(s.number, s.title)), s.referred_by ? el("span", { class: "tag", style: "margin-left:8px" }, s.referred_by + " viser hit") : null));
  }
  if (last) before(Infinity);
  return items;
}
async function outsideText(id) {
  const movedOn = pageWatch();
  const body = await api("/outside-texts/" + enc(id)), t = body.data, d = t.document;
  if (movedOn()) return;
  visit(short(outsideName(t), 40) + " " + short(docName(d.title, d.short_title), 26));
  show(trailBar(),
    el("p", { class: "crumbs" }, link("document/" + enc(d.id), d.title), t.headings_above.map(h => [" › ", h])),
    atLovdata(d, t, "teksten"),
    el("h1", { class: "small" }, outsideName(t)),
    el("p", { class: "soft" }, "Denne teksten står utenfor paragrafene i " + itOf(d)[0] + "."),
    inForceNote(d), d.will_be_repealed_by ? repealNotes(d) : null,
    t.withheld ? null : pictureNote(d, t), nameLeftOut(d, t),
    t.withheld ? el("p", {}, "Teksten kan ha navn eller andre opplysninger om privatpersoner. Derfor viser vi den ikke her. Du kan lese den hos Lovdata.")
      : t.text ? [t.tables ? el("p", { class: "soft" }, "Tabeller er skrevet som tekst, med én linje per rad og en strek mellom kolonnene. Celler som går over flere rader, står bare i den første. Hos Lovdata ser du dem som tabeller.") : null,
        laterTextNote(t), el("div", { class: "text" }, t.text), marksTakenOut(d, t, "teksten")]
      : [t.only_eu_markers ? null : el("p", { class: "soft" }, "Det står ingen tekst rett under denne overskriften i dataene våre."), marksTakenOut(d, t, "teksten")]);
  foot(body);
}

async function documentView(id) {
  const movedOn = pageWatch();
  const [body, sections, incoming, acts, forms] = await Promise.all([api("/documents/" + enc(id)), api("/documents/" + enc(id) + "/sections", { limit: 200 }),
    api("/documents/" + enc(id) + "/referred-by", { limit: 1 }), api("/documents/" + enc(id) + "/eu-acts", { limit: 200 }),
    api("/documents/" + enc(id) + "/forms", { limit: 1 }).catch(notThere)]);   // a build without forms says nothing about them
  for (let next = acts.page.next_after; next; ) {  // every act the document links, however many
    const more = await api("/documents/" + enc(id) + "/eu-acts", { limit: 200, after: next });
    acts.data.push(...more.data);
    next = more.page.next_after;
  }
  acts.page.next_after = null;
  const d = body.data;
  const lastChange = (await api("/documents/" + enc(id) + "/changes").catch(error => notThere(error) || { data: [] })).data;
  const origin = await api("/documents/" + enc(id) + "/origin").catch(notThere);   // null when the build does not know where acts came from
  const comments = await api("/documents/" + enc(id) + "/comments").catch(notThere);   // null when the build has no comments from rundskriv
  const asked = await api("/documents/" + enc(id) + "/circular-requirements").catch(notThere);   // null when the build has no requirements from circulars; an empty list for nearly every document
  const commented = comments && comments.data.length ? comments : null;
  const korHere = await api("/documents/" + enc(id) + "/kor-duties", { limit: 200 }).catch(notThere);   // null when the build does not have the register
  const meets = d.kind === "law" ? await dutyServicesOf(id) : null;
  if (movedOn()) return;
  visit(short(docName(d.title, d.short_title), 30));
  const sectionList = el("ul", { class: "list" });
  const texts = (await all("/documents/" + enc(id) + "/outside-texts", {}, 10000).catch(error => notThere(error) || { data: [] })).data, waiting = [...texts];
  const addSections = b => sectionList.append(...inOrder(b.data, waiting, !b.page || !b.page.next_after));
  addSections(sections);
  const sectionHolder = el("div", {}, sectionList);
  const loadSections = async (after, button) => { const b = await api("/documents/" + enc(id) + "/sections", { limit: 200, after }); addSections(b); button.remove(); const n = more(b, loadSections); if (n) sectionHolder.append(n); };
  const nextSections = more(sections, loadSections); if (nextSections) sectionHolder.append(nextSections);
  const carried = acts.data.filter(a => a.carries_out > 0), named = acts.data.filter(a => a.carries_out === 0);
  // The document at the centre of what is nearest to it: its most referred sections, the documents that are issued
  // under it or refer to it (each with how many of its provisions do), the EU acts it links, and its last change.
  const into = await all("/documents/" + enc(id) + "/referred-by");
  const byDocument = keep => {
    const found = new Map();
    for (const r of into.data) if (keep(r) && r.from_document_id !== d.id) {
      const at = found.get(r.from_document_id) || { label: docName(r.from_document_title, r.from_document_short_title), hash: "document/" + enc(r.from_document_id), n: 0 };
      at.n += 1; found.set(r.from_document_id, at);
    }
    return [...found.values()].sort((x, y) => y.n - x.n).map(n => ({ ...n, sub: number(n.n) + (n.n === 1 ? " bestemmelse" : " bestemmelser") }));
  };
  const allSections = await all("/documents/" + enc(id) + "/sections");
  const most = allSections.data.filter(x => x.referred_by > 0).sort((x, y) => y.referred_by - x.referred_by)
    .map(x => ({ label: sectionName(x.number), sub: number(x.referred_by) + " viser hit", hash: "section/" + enc(x.id) }));
  const euNodes = [...carried, ...named].map(a => ({ label: a.act.toUpperCase(), sub: a.carries_out ? "sier selv: gjennomfører" : "nevnt", hash: "eu-act/" + enc(a.act) }));
  const onDocument = await formsOn("/documents/" + enc(id) + "/forms");
  if (movedOn()) return;
  const seenForms = new Set();
  const skjema = onDocument ? onDocument.data.map(formNode).filter(n => !seenForms.has(n.hash) && seenForms.add(n.hash)) : [];
  const picture = focusGraph({ label: docName(d.title, d.short_title), sub: KIND[d.kind] || d.kind }, [
    { key: "paragraf", nodes: most, max: 4 }, { key: "hjemmel", nodes: byDocument(issuedUnder), max: 3 }, { key: "hjemmeltekst", nodes: byDocument(basisInText), max: 2 }, { key: "henviser", nodes: byDocument(r => r.type === "HENVISER_TIL"), max: 3 },
    { key: "eu", nodes: euNodes, max: 3 }, { key: "sistendret", nodes: lastChange.map(c => ({ label: actWords(c.act_href), sub: c.in_force ? "i kraft " + day(c.in_force) : null, hash: null })), max: 1 },
    { key: "skjema", nodes: skjema, max: 3 },
  ]);
  const hasPicture = most.length || into.data.length || euNodes.length || lastChange.length || skjema.length;
  const actItem = a => el("li", {}, link("eu-act/" + enc(a.act), a.act.toUpperCase()), " ", el("span", { class: "soft" }, a.mentions + (a.mentions === 1 ? " lenke" : " lenker")));
  const inBlock = referenceBlock("Hva viser til dokumentet eller en av paragrafene", "/documents/" + enc(id) + "/referred-by", true, incoming.page.total_by_type);
  const heard = el("div", {});   // open hearings that name the law (hearings.js)
  show(trailBar(),
    el("p", {}, el("span", { class: "tag strong" }, KIND[d.kind] || d.kind), d.lov_id ? el("span", { class: "tag" }, d.lov_id) : null, inForceTag(d.in_force_state, d.in_force_next, d.kind, d.in_force_decrees)),
    el("h1", { class: "small" }, d.title), d.short_title ? el("p", { class: "soft" }, d.short_title) : null, ministryLine(d),
    inForceNote(d), repealNotes(d),
    d.eli ? el("p", { class: "soft" }, "Kjennemerke (ELI): ", d.eli) : null, atLovdata(d),
    d.sections ? el("p", {}, link("screening-doc/" + enc(id) + "/regulations_under", "Se tellinger per paragraf: hva som henger på hver av dem")) : null,
    formsOnDocument(d, forms), dutyServiceLine(meets, id),
    lastChange.length ? el("p", {}, el("span", { class: "tag draft" }, "Sist endret"), " ", lastChange[0].in_force ? "Siste endring gjelder fra " + day(lastChange[0].in_force) + ", ved " : "Ved ",
      lastChange.map((c, i) => [i ? ", " : "", announced(c.act_href, changeWords(d.kind, c.act_href))]), ". ", lastChange[0].sections_naming_the_act ? [link("changed-doc/" + enc(id), "Se paragrafene der noten nevner endringen"), "."] : "",
      lastChange.filter(c => c.origin).map(c => originLine(c.origin))) : null,
    origin && origin.data.origin ? el("p", { id: "opphav" }, el("span", { class: "tag draft" }, "Stortingets vedtak"), " Loven kom fra: ", originLine(origin.data.origin)) : null,
    origin && !origin.data.origin && beforeOrigin(d.id) ? el("p", { class: "soft", id: "opphav" }, "Loven er kunngjort før " + ORIGIN_FROM + ". Stortingets vedtak bak den er ikke i dataene.") : null,
    heard,
    d.sections ? consequence.fold({ document: d.id, name: itOf(d)[0] }, { bare: true, words: "Hvis " + itOf(d)[0] + " endres: hvem påvirkes, og hva koster det?", id: "liste-konsekvens" }) : null,
    hasPicture ? [el("p", { class: "overline" }, "Utforsker"), el("h2", { class: "small" }, "Dokumentet og det det henger sammen med"),
      el("p", { class: "soft with-graph" }, "Velg en boks for å sette den i midten. Tallene under hver boks sier hvor mange bestemmelser som viser hit, eller hvor mange som viser til paragrafen."), picture,
      into.cut ? el("p", { class: "soft with-graph" }, "Bildet bygger på de første 1000 henvisningene til dokumentet.") : null] : null,
    el("h3", { id: "liste-paragraf", tabindex: "-1" }, !d.sections && texts.length ? "Teksten i dokumentet (" + texts.length + ")" : "Paragrafer (" + d.sections + ")" + (texts.length ? " og annen tekst (" + texts.length + ")" : "")),
    texts.length && d.sections ? el("p", { class: "soft" }, "Annen tekst er for eksempel vedlegg, EU-rettsakter og merknader. Alt står i samme rekkefølge som i " + itOf(d)[0] + ".") : null,
    d.sections || texts.length ? sectionHolder : el("p", { class: "soft" }, "Dokumentet har ingen paragrafer i dataene våre."),
    acts.data.length ? [el("h3", { id: "liste-eu", tabindex: "-1" }, "EU-rettsakter dokumentet lenker til (" + acts.data.length + (acts.page.next_after ? "+" : "") + ")"),
      carried.length ? [el("p", {}, el("span", { class: "tag strong" }, "Dokumentet sier selv at det gjennomfører"), " (EØS-henvisning øverst i dokumentet, eller «gjelder som forskrift/lov»)"), el("ul", {}, carried.map(actItem))] : null,
      named.length ? [el("p", {}, el("span", { class: "tag" }, "Nevnt"), " (også endringsrettsakter)"), el("ul", {}, named.map(actItem))] : null, caveats(acts)] : null,
    skjema.length ? formsList("liste-skjema", "Skjemaer som oppgir dokumentet eller en paragraf i det som hjemmel", onDocument.data, onDocument) : null,
    korHere && korHere.data.length ? korList("Rapporteringsplikter for kommuner som oppgir dokumentet eller en paragraf i det", korHere) : null,
    asked && asked.data.length ? askedSections(asked) : null,
    commented ? commentedSections(commented) : null, commented ? null : notReadBlock(comments, "en paragraf her"),
    ...inBlock, caveats(incoming));
  putHearingsAbout(heard, "law", d.id);
  foot(body, onDocument, origin, korHere && korHere.data.length ? korHere : null, commented && someOf(commented, commented.data), circularsOf(asked));
}

async function euAct(act) {
  const movedOn = pageWatch();
  const holder = el("ul", { class: "list" });
  const wrap = el("div", {}, holder);
  const load = async (after, button) => {
    const body = await api("/eu-acts/" + enc(act), { limit: 100, after });
    holder.append(...body.data.map(r => el("li", {}, el("span", { class: "tag" }, KIND[r.kind] || r.kind),
      r.carries_out ? el("span", { class: "tag strong" }, "sier selv at det gjennomfører") : el("span", { class: "tag" }, "nevner"),
      link("document/" + enc(r.document_id), r.title), " ", el("span", { class: "soft" }, r.mentions + (r.mentions === 1 ? " lenke" : " lenker")))));
    if (button) button.remove();
    const next = more(body, load); if (next) wrap.append(next);
    return body;
  };
  const body = await load(null, null);
  if (movedOn()) return;
  const other = body.page.other_form;
  const celex = /^3\d{4}[a-z]{1,2}\d{4}$/.test(act) ? "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:" + act.toUpperCase() : null;   // the number as the EU's own register writes it
  visit("EU " + act.toUpperCase());
  const linking = await all("/eu-acts/" + enc(act));
  if (movedOn()) return;
  const node = r => ({ label: short(docName(r.title, r.short_title), 24), sub: number(r.mentions) + (r.mentions === 1 ? " lenke" : " lenker"), hash: "document/" + enc(r.document_id), n: r.mentions });
  const picture = focusGraph({ label: act.toUpperCase(), sub: "EU-rettsakt" }, [
    { key: "gjennomforer", nodes: linking.data.filter(r => r.carries_out).map(node).sort((x, y) => y.n - x.n), max: 5 },
    { key: "nevner", nodes: linking.data.filter(r => !r.carries_out).map(node).sort((x, y) => y.n - x.n), max: 5 }]);
  show(trailBar(), el("h1", { class: "small" }, "EU-rettsakt " + act.toUpperCase()),
    el("p", { class: "soft" }, "Nummeret er hentet fra lenken i kilden, slik det står der. Lover og forskrifter som lenker til rettsakten:"),
    celex ? el("p", { class: "soft source" }, outside(celex, "Les rettsakten hos EUR-Lex"), " (EUs egen side, på engelsk).") : null,
    other ? el("p", {}, "Samme nummer er også skrevet ", link("eu-act/" + enc(other.act), other.act.toUpperCase()), " i lenker, i " + other.documents +
      (other.documents === 1 ? " dokument" : " dokumenter") + " som ikke står i denne listen. De to skrivemåtene er ikke slått sammen, fordi det ikke er kjent hva stjernen betyr.") : null,
    el("p", { class: "overline" }, "Utforsker"), el("h2", { class: "small" }, "Rettsakten og dokumentene som lenker til den"), picture,
    el("h3", { id: "liste-alle", tabindex: "-1" }, "Alle dokumenter som lenker til rettsakten"),
    wrap, caveats(body));
  foot(body);
}

// Where an act came from, as Lovdata's line in Norsk Lovtidend names it: the proposal, the committee's recommendation and
// the law decision. A law decision is a link to its page at stortinget.no. The open files of Lovtidend start in 2001.
const ORIGIN_FROM = 2001;
// From which year the list of amending acts is complete (issue #119): from none. Acts announced from MARKED_FROM on mark the
// sections they change, and set against those markings the notes leave some changes out (ogl_ontology.lawchain.notes_against_markings).
const MARKED_FROM = 2024;
const notComplete = "Listen er ikke fullstendig fra noe bestemt år. Lover kunngjort fra " + MARKED_FROM + " sier selv hvilke paragrafer de endrer, og holdt mot dem mangler noen av endringene i notene. Før " + MARKED_FROM + " gjør bare noen lover det, så for de årene kan listen ikke kontrolleres slik.";
// With the acts' own markings in the build (issue #206), the year is the build's: the first from which every act that lists the laws it
// changes also marks the paragraphs it changes. It is read from the answer, never written here.
const checkedAgainstActs = year => year
  ? "Fra " + year + " er listen kontrollert mot lovene selv: alle lover kunngjort fra " + year + " som oppgir hvilke lover de endrer, merker også hvilke paragrafer de endrer, og en lov som merker paragrafen uten å stå i noten, er lagt til. Listen er likevel ikke fullstendig: en paragraf som har fått nytt nummer siden, eller som ikke står i loven i dag, kan ikke kontrolleres slik. Før " + year + " merker bare noen lover endringene sine."
  : "En lov som selv sier at den endrer paragrafen uten å stå i noten, er lagt til. Ikke alle lover merker endringene sine, så listen er ikke kontrollert fra noe bestemt år.";
const beforeOrigin = act => /^law:\d{4}-/.test(act || "") && Number(act.slice(4, 8)) < ORIGIN_FROM;
function originLine(o) {
  return el("div", { class: "soft" }, o.named.flatMap((n, i) => [i ? " · " : "", outside(n.url, n.text)]),
    o.proposed_by ? " · fremmet av " + o.proposed_by : "",
    o.handling ? " · " + o.handling.replace(/\.$/, "") : "",
    o.has_case ? [" · ", link("law-decision/" + enc(o.law_decision_id), "Følg saken i Stortinget")] : "");
}
