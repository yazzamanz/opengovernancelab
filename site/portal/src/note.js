// ---- the short note (issue #463): what a reader pastes into a case paper ---------------------------------------------
// First the answer, at most SHORT_MAX characters with the source. The words are the page's own: nothing is written or
// summarised here. A view may say what a part is in short, with the attribute data-short on the part itself (or
// data-short-end for what always stands, last), one line per line; otherwise the page is read from the top, without its method,
// caveats, folds and link lines, and without what the view says belongs in the full copy (data-in-full). A mark such as "Ikke validert" stays in the line it stands in, and a cut is always told.
const SHORT_MAX = 1500, SHORT_COLUMNS = 3;
const SHORT_OUT = ".note, .overline, .crumbs, .sources, .source, h1, caption, figure, form, [data-in-full], details:not([open]):not(.lawtext)";
// Small print is left out of the short note, but never the words that say who wrote a text or what a figure covers.
const SMALL_PRINT_KEPT = /\bKI\b|ikke validert|gjelder hele/i;
const oneLine = node => plain(node).replace(/\s+/g, " ").replace(/ ([.,;:])/g, "$1").trim();
const onlyLinks = node => { const words = [...node.childNodes].map(n => n.nodeType === 1 && (n.matches("a, br, " + LEFT_OUT)) ? "" : n.textContent).join(""); return Boolean(node.querySelector("a")) && !/[\p{L}\p{N}]/u.test(words); };
function shortParts(root) {
  const told = [...root.querySelectorAll("[data-short]")].filter(n => !n.closest(LEFT_OUT));
  if (told.length) return told.flatMap(n => n.getAttribute("data-short").split("\n").map(text => ({ kind: "li", text })));
  const out = [];
  const walk = node => {
    if (node.nodeType !== 1 || node.matches(LEFT_OUT) || node.matches(SHORT_OUT)) return;
    if (node.matches("table")) { const table = {};
      for (const tr of node.querySelectorAll("tr")) { if (tr.closest("[hidden]")) continue;
        const cells = [...tr.children].slice(0, SHORT_COLUMNS).map(oneLine); if (cells.some(Boolean)) out.push({ kind: "row", head: Boolean(tr.closest("thead")), table, cells, text: cells.join(" | ") }); }
      return; }
    if (node.matches("li.stat")) { const part = c => { const n = node.querySelector("." + c); return n ? oneLine(n) : ""; };
      out.push({ kind: "li", text: part("label") + ": " + part("figure") + (part("sub") ? " (" + part("sub") + ")" : "") }); return; }
    // A layer or a count: a number, what it counts, and the rest. A nought is told by its name alone.
    const figure = node.matches("li") ? node.querySelector(":scope > .figure") : null, name = figure ? node.querySelector("strong") : null;
    if (name && figure.textContent.trim() === "0") { const tag = node.querySelector(".tag"); out.push({ kind: "li", text: "0 " + oneLine(name) + (tag ? " " + plain(tag).trim() : "") }); return; }
    if (node.matches(BLOCK) || ![...node.children].some(c => c.matches(HOLDS_BLOCKS))) {
      const text = oneLine(node);
      if (!text || (node.matches("p, div") && onlyLinks(node)) || (node.matches(".soft") && !SMALL_PRINT_KEPT.test(text))) return;
      out.push({ kind: node.matches("h2, h3, h4, summary") ? "head" : node.matches("li") ? "li" : "p", text });
      return;
    }
    for (const child of node.children) walk(child);
  };
  const h1 = root.querySelector("h1");   // what stands before the heading is the page's marks and the way to it
  for (const child of root.children) if (!(h1 && h1.compareDocumentPosition(child) & 2)) walk(child);
  return out;
}
function shortSource() {
  const pill = document.getElementById("status"), from = view.querySelector(".sources");
  return (from ? oneLine(from) + ". " : "") + "Hentet via Lovgraf Norge, et privat initiativ: " + hereIs() + " (" + new Date().toLocaleDateString("nb-NO") + (pill && !pill.hidden ? "; " + pill.textContent.replace(" · ", ", ") : "") +
    "). «Ikke validert» betyr at ingen fagperson har gått gjennom det. Notatet er ikke en juridisk vurdering.";
}
// The note's lines: the heading, the page's own marks, what fits, and the source.
function shortLines() {
  const h1 = view.querySelector("h1"), marks = [...view.querySelectorAll(".tag")].filter(t => (h1.contains(t) || (h1.compareDocumentPosition(t) & 2)) && !t.closest(LEFT_OUT)).map(t => "[" + t.textContent.trim() + "]");
  const head = [{ kind: "h1", text: headingText(h1) }, ...(marks.length ? [{ kind: "p", text: marks.join(" ") }] : [])], source = [...[...view.querySelectorAll("[data-short-end]")].map(n => ({ kind: "p", text: n.getAttribute("data-short-end") })), { kind: "p", text: shortSource() }];
  const all = shortParts(view), kept = [], REST = "Resten står på siden.";
  let left = SHORT_MAX - [...head, ...source].reduce((n, l) => n + l.text.length + 4, 0) - 60, at = 0;
  for (; at < all.length; at++) {
    const l = all[at], next = all[at + 1];
    const need = l.text.length + 4;
    if (l.kind === "head" ? !next || next.kind === "head" || need + next.text.length + 4 > left && next.kind !== "p" : false) { if (!next || next.kind === "head") continue; break; }
    if (need > left) {   // a long passage, most often of a law: whole sentences and a sign for the cut
      const cut = l.kind === "p" && left > 200 ? l.text.slice(0, left - 4).lastIndexOf(". ") : -1;
      if (cut > 80) kept.push({ ...l, text: l.text.slice(0, cut + 1) + " …" });
      break;
    }
    kept.push(l); left -= need;
  }
  while (kept.length && (kept[kept.length - 1].kind === "head" || kept[kept.length - 1].head)) kept.pop();
  const last = kept[kept.length - 1], rows = last && last.kind === "row" ? all.slice(at).filter(l => l.table === last.table).length : 0;
  if (at < all.length) kept.push({ kind: "p", text: (rows ? "Og " + number(rows) + (rows === 1 ? " rad" : " rader") + " til. " : "") + REST });
  return [...head, ...kept, ...source];
}
function shortText() {
  const lead = { h1: "# ", head: "## ", li: "- " };
  return shortLines().map((l, i, all) => { const before = all[i - 1]; return (i && !(l.kind === before.kind && (l.kind === "li" || l.kind === "row")) ? "\n" : "") + (lead[l.kind] || "") + l.text; }).join("\n");
}
function shortHtml() {
  const out = [];
  let list = null, kind = null;
  for (const l of shortLines()) {
    if (l.kind !== kind) { list = l.kind === "li" ? el("ul", {}) : l.kind === "row" ? el("table", {}) : null; if (list) out.push(list); kind = l.kind; }
    if (l.kind === "li") list.append(el("li", {}, l.text));
    else if (l.kind === "row") list.append(el("tr", {}, l.cells.map(c => el(l.head ? "th" : "td", {}, c))));
    else out.push(el({ h1: "h2", head: "h3" }[l.kind] || "p", {}, l.text));
  }
  const writer = new XMLSerializer();
  return out.map(n => writer.serializeToString(n)).join("");
}
