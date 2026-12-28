// ---- the short note (issue #463): what a reader pastes into a case paper ---------------------------------------------
// First the answer, in at most SHORT_AIM characters, then what limits it and the source. The words are the page's own: nothing is written or
// summarised here. A list, a table or a law's text may be cut, and a cut is told. **The words around it never are:** what
// says who made a figure, what it covers or what is missing goes with it, or the whole part is left out (QA on PR 480).
// A view may say what a part is in short, with the attribute data-short on the part itself (or data-short-end for what
// always stands, last), one line per line, with its limits, and "## " before a heading; such lines are the view's own choice and are not cut. Otherwise the page is read from the top. What the view says
// belongs in the full copy (data-in-full) is left out. A box "Les dette først" gives its one line: with its part when it
// stands in one, and at the end when it is the whole page's.
const SHORT_AIM = 1500, SHORT_COLUMNS = 3;
const SHORT_OUT = ".overline, .crumbs, .sources, .source, h1, caption, figure, form, .count, [data-in-full], details:not([open]):not(.lawtext)";
const oneLine = node => plain(node).replace(/\s+/g, " ").replace(/ ([.,;:])/g, "$1").trim();
const onlyLinks = node => { const words = [...node.childNodes].map(n => n.nodeType === 1 && (n.matches("a, br, " + LEFT_OUT)) ? "" : n.textContent).join(""); return Boolean(node.querySelector("a")) && !/[\p{L}\p{N}]/u.test(words); };
// The page as groups: one for each heading, and first what stands before any. In a group a line is an item (it may be cut
// away) or words (they stay). `always` is what is said of the whole page: the box, and small print outside the sections.
function shortGroups(root) {
  const always = [], groups = [{ lines: [] }], add = line => groups[groups.length - 1].lines.push(line);
  const told = [...root.querySelectorAll("[data-short]")].filter(n => !n.closest(LEFT_OUT));
  const boxWords = box => [...box.querySelectorAll(":scope > p")].map(oneLine).filter(Boolean);
  const h1 = root.querySelector("h1"), holds = node => node === root || Boolean(h1 && node.contains(h1));   // the page itself, or a part round its heading
  for (const box of [...root.querySelectorAll(".note")].filter(n => holds(n.parentNode) && !n.closest(LEFT_OUT))) for (const text of boxWords(box)) if (!always.includes(text)) always.push(text);
  if (told.length) { for (const n of told) for (const text of n.getAttribute("data-short").split("\n")) text.startsWith("## ") ? groups.push({ head: text.slice(3), lines: [] }) : add({ kind: "li", text }); return { always, groups: groups.filter(g => g.lines.length), whole: true }; }
  const walk = node => {
    if (node.nodeType !== 1 || node.matches(LEFT_OUT) || node.matches(SHORT_OUT) || node.matches("[data-waiting]")) return;   // what has not come is said at the end, where it is never cut
    if (node.matches(".note")) { if (!holds(node.parentNode)) for (const text of boxWords(node)) add({ kind: "p", text }); return; }
    if (node.matches("table")) { const of = { name: oneLine(node.querySelector("thead tr:last-child th") || node.querySelector("th") || node).slice(0, 60), rows: Number((node.querySelector("tbody[data-rows]") || node).getAttribute("data-rows")) || 0 };
      for (const tr of node.querySelectorAll("tr")) { if (tr.closest("[hidden], [data-in-full]") || (tr.closest("thead") && tr.nextElementSibling)) continue;   // of two rows of heads, the last has the names
        const cells = [...tr.children].slice(0, SHORT_COLUMNS).map(oneLine); if (cells.some(Boolean)) add({ kind: "row", head: Boolean(tr.closest("thead")), item: true, of, cells, text: cells.join(" | ") }); }
      return; }
    if (node.matches("dl")) { for (const [name, said] of factRows(node)) if (said.length) add({ kind: "li", item: true, text: oneLine(name) + ": " + said.map(oneLine).join(" ") }); return; }
    if (kiHead(node)) {   // the mark is kept or cut together with the block's own text (issue #1026)
      groups.push({ ki: true, lines: [] }); for (const child of node.children) walk(child); groups.push({ lines: [] }); return;
    }
    if (node.matches("li.stat")) { const part = c => { const n = node.querySelector("." + c); return n ? oneLine(n) : ""; };
      add({ kind: "li", item: true, text: part("label") + ": " + part("figure") + (part("sub") ? " (" + part("sub") + ")" : "") }); return; }
    if (node.matches(BLOCK) || ![...node.children].some(c => c.matches(HOLDS_BLOCKS))) {
      const text = oneLine(node);
      if (!text || (node.matches("p, div") && onlyLinks(node))) return;
      if (node.matches("h2, h3, h4, summary")) {
        const here = groups[groups.length - 1];   // an AI block with only its mark so far takes the headings before its text
        const before = here.lines[here.lines.length - 1];   // and of two headings in a row only the last: what stood under the first is left out
        if (!here.ki || here.lines.filter(l => l.kind !== "head").length > 1) groups.push({ head: text, lines: [] }); else if (!here.head) here.head = text; else if (before && before.kind === "head") before.text = text; else add({ kind: "head", text });
        return;
      }
      add(node.matches("li") ? { kind: "li", item: true, text } : { kind: "p", item: Boolean(node.closest(".text, .lawquote")), law: Boolean(node.closest(".text, .lawquote")), text, loose: node.parentNode === root && node.matches(".soft") });
      return;
    }
    for (const child of node.children) walk(child);
  };
  // What stands before the heading is the page's marks and the way to it. A part that holds the heading is read from the heading on (issue #1098).
  const fromHeading = node => { for (const child of node.children) {
    if (child.matches(".kommunehode")) continue;
    if (h1 && child !== h1 && child.contains(h1)) fromHeading(child); else if (!(h1 && h1.compareDocumentPosition(child) & 2)) walk(child);
  } };
  fromHeading(root);
  // Small print that ends the page, outside its sections, is said of the whole page.
  const last = groups[groups.length - 1].lines, ending = [];
  while (groups.length > 1 && last.length && last[last.length - 1].loose) ending.unshift(last.pop().text);
  always.push(...ending);
  return { always, groups: groups.filter(g => g.lines.length) };
}
function shortSource() {
  const pill = document.getElementById("status"), from = view.querySelector(".sources"), plain = plainAddress(location.hash, documentHere());
  return (from ? oneLine(from).replace(/\.$/, "") + ". " : "") + "Hentet via Forvaltningstvilling Norge, et privat initiativ: " + hereIs() + " (" + new Date().toLocaleDateString("nb-NO") + (pill && !pill.hidden ? "; " + pill.textContent.replace(" · ", ", ") : "") +
    ")." + (plain ? " For en KI-assistent: " + plain + " ." : "") + " «Ikke validert» betyr at ingen fagperson har gått gjennom det. Notatet er ikke en juridisk vurdering.";
}
// The page's head, where it is a box of its own round the heading (the kommune page): its marks are the page's.
const headOf = h1 => { let node = h1; while (node.parentNode && node.parentNode !== view) node = node.parentNode; return node.matches("header, .kommunehode") ? node : h1; };
// The note's lines: the heading, the page's own marks, what fits, what is said of the whole page, and the source.
function shortLines() {
  const h1 = view.querySelector("h1"), marks = [...view.querySelectorAll(".tag")].filter(t => (h1.contains(t) || (h1.compareDocumentPosition(t) & 2) || headOf(h1).contains(t)) && !t.closest(LEFT_OUT)).map(t => "[" + t.textContent.trim() + "]");
  const { always, groups, whole } = shortGroups(view), size = lines => lines.reduce((n, l) => n + l.text.length + 4, 0);
  const head = [{ kind: "h1", text: headingText(h1) }, ...(marks.length ? [{ kind: "p", text: marks.join(" ") }] : [])];
  const ends = [...[...view.querySelectorAll("[data-short-end]")].map(n => n.getAttribute("data-short-end")), ...notCome(), ...(always.length ? ["Les dette først: " + always.join(" ")] : []), shortSource()].map(text => ({ kind: "p", text }));
  const kept = [];
  let left = whole ? Infinity : SHORT_AIM - size(head) - 60, cut = false;
  for (const [i, g] of groups.entries()) {
    const words = [...(g.head ? [{ kind: "head", text: g.head }] : []), ...g.lines.filter(l => !l.item)], items = g.lines.filter(l => l.item), first = items.find(l => !l.head);
    // A group comes with its words and one item at least, or not at all. The first comes in any case.
    if (i && size(words) + (first ? Math.min(first.text.length + 4, first.law ? 200 : Infinity) : 0) > left) { cut = true; break; }
    left -= size(words);
    if (g.head) kept.push(words[0]);
    let full = false, dropped = 0, got = 0, of = null, begun = false, shown = 0, counted = false;
    // What was cut is counted table by table: a table that is left out whole is named, so its rows are not taken for the last one's.
    // A long table says how many rows it has in all; a list that is fetched bit by bit does not know, and then no number is given.
    const goesOn = [...view.querySelectorAll("button")].some(b => b.textContent === "Vis flere" && !b.closest("[hidden]"));
    const drop = () => { const n = of && of.rows && !counted ? of.rows - shown : dropped;
      if (n > 0) kept.push({ kind: "p", text: of && !begun ? "Tabellen «" + of.name + "» (" + number(n) + (n === 1 ? " rad" : " rader") + ") står på siden." : !of && goesOn ? "Og flere." : "Og " + number(n) + " til." }); dropped = 0; counted = true; };
    for (const l of g.lines) {
      if (!l.item) { drop(); kept.push(l); continue; }
      if ((l.of || null) !== of) { drop(); of = l.of || null; begun = false; shown = 0; counted = false; }
      const need = l.text.length + 4;
      if (!full && (need <= left || (!got && !l.law))) { kept.push(l); left -= need; if (!l.head) { got++; shown++; begun = true; } continue; }
      if (!full && l.law && left > 100) {   // a long passage of a law: whole sentences and a sign for the cut
        const at = l.text.slice(0, left - 4).lastIndexOf(". ");
        if (at > 60) kept.push({ ...l, text: l.text.slice(0, at + 1) + " … (utdrag)" }); full = cut = true; continue;
      }
      full = cut = true; if (!l.law && !l.head && !items.some(x => x.law)) dropped++;
    }
    drop();
    if (full) { cut = cut || i < groups.length - 1; break; }
  }
  if (cut) kept.push({ kind: "p", text: "Resten står på siden." });
  return [...head, ...kept, ...ends];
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
