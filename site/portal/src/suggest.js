// ---- one search bar, with suggestions while the reader types -----------------------------------------------------------
// The bar in the header and the one on the start pages work alike (the owner, 26 Dec 2026: one compact bar, as the large
// search engines have it). The reader does not choose where to search. While they type, a list opens under the bar with the
// places they may be after: the paragraph a citation names, kommuner, laws and regulations by name, and services. Enter
// searches everything. An empty bar shows the pages the reader last looked at, from their own browser.
//
// What is typed is matched here in the browser. The names of the laws, the services and the kommuner are fetched the first
// time a letter is typed, not when the page opens. The words are not sent anywhere: the files asked for are the same whatever
// is typed, except that a whole citation ("matloven § 7") fetches the file of that law.
const SUGGEST = { laws: 5, kommuner: 3, services: 3, seen: 5, wait: 120 };
const fewer = n => window.innerWidth <= 640 ? Math.min(n, n === SUGGEST.laws ? 3 : 2) : n;   // a phone: the way to the whole search stays above the keyboard
// The words as a search for names: the last word may be half written.
const halfWritten = q => /[\p{L}\p{N}]{2}$/u.test(q) ? q + "*" : q;
// The laws and regulations whose names hold the words. Those whose short name begins with what is typed come first, those
// passed and not in force after the ones in force, and acts that only amend others last. The rest keep the search's order.
async function lawNames(q, limit) {
  if (!/[\p{L}\p{N}]/u.test(q)) return { data: [], more: false, named: false };
  const body = await api("/search", { q: halfWritten(q), in: "document", limit: 50 }), typed = q.toLowerCase().replace(/\*$/, "");
  const waits = r => r.in_force_state === "not_in_force" && !(r.in_force_decree && r.in_force_decree.state === "set");
  const place = r => { const name = docName(r.title, r.short_title).toLowerCase(); return (/^(?:lov om endring|endring|ikrafttr|delegering)/.test(name) ? 4 : 0) + (name.startsWith(typed) || (r.short_title || "").toLowerCase().split(" – ").includes(typed) ? 0 : 2) + (waits(r) ? 1 : 0); };
  const rows = body.data.map((r, i) => [place(r), i, r]).sort((x, y) => x[0] - y[0] || x[1] - y[1]).map(x => x[2]);
  return { data: rows.slice(0, limit), more: rows.length > limit, named: rows.length > 0 && place(rows[0]) < 2 };   // named: a law in the list is called what was typed
}
// The part of a name that was typed stands in bold, so that the eye finds why the name is there.
function typedBold(name, q) {
  const words = wordsIn(q).sort((x, y) => y.length - x.length).map(w => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  if (!words.length) return [name];
  return name.split(new RegExp("((?<![\\p{L}\\p{N}])(?:" + words.join("|") + "))", "iu")).filter(Boolean).map((part, i, all) => words.some(w => new RegExp("^" + w + "$", "iu").test(part)) ? el("b", {}, part) : part);
}
let beside = null;   // the services and kommuner, once for the visit
const besideOnce = () => beside || (beside = lookBeside().catch(error => { beside = null; throw error; }));
function suggestFor(form, field, id) {
  const list = el("div", { role: "listbox", id: id + "-forslag", "aria-label": "Forslag" }), foot = el("p", { class: "soft", "aria-hidden": "true" }), says = el("p", { class: "hidden-says", role: "status" });
  const panel = el("div", { class: "suggest", hidden: "" }, list, foot);
  form.append(panel, says);
  for (const [key, value] of Object.entries({ role: "combobox", "aria-expanded": "false", "aria-controls": id + "-forslag", "aria-autocomplete": "list", "aria-haspopup": "listbox" })) field.setAttribute(key, value);
  let turn = 0, timer = null, at = -1, options = [], told = "";
  const mark = n => { at = n; options.forEach((o, i) => o.setAttribute("aria-selected", String(i === n)));
    if (n < 0) field.removeAttribute("aria-activedescendant"); else { field.setAttribute("aria-activedescendant", options[n].id); options[n].scrollIntoView({ block: "nearest" }); } };
  const close = () => { turn += 1; clearTimeout(timer); panel.hidden = true; told = ""; says.textContent = ""; field.setAttribute("aria-expanded", "false"); mark(-1); };
  // One line of the list: where it leads, its name, and in few words what it is.
  const option = (hash, name, what) => el("a", { role: "option", href: hash, tabindex: "-1", "aria-selected": "false" }, el("span", { class: "name" }, name), what ? el("span", { class: "soft" }, " " + what) : null);
  function draw(groups, words) {
    const kept = at >= 0 && options[at] ? options[at].getAttribute("href") : null;   // a list that grows does not move what the arrow keys stand on
    list.replaceChildren(...groups.filter(g => g.options.length).map((g, i) => g.name
      ? el("div", { role: "group", "aria-labelledby": id + "-gruppe-" + i }, el("div", { class: "head", role: "presentation", id: id + "-gruppe-" + i }, g.name), g.options) : el("div", { role: "group", "aria-label": "Søk" }, g.options)));
    options = [...list.querySelectorAll("[role=option]")]; options.forEach((o, i) => { o.id = id + "-valg-" + i; });
    foot.textContent = words; foot.hidden = !words;
    const open = options.length > 0; panel.hidden = !open; field.setAttribute("aria-expanded", String(open));
    mark(kept ? options.findIndex(o => o.getAttribute("href") === kept) : -1);
  }
  const tell = n => { const words = n ? n + (n === 1 ? " forslag" : " forslag, bruk piltastene") : ""; if (words !== told) { told = words; says.textContent = words; } };
  async function look() {
    const q = field.value.trim(), mine = ++turn, still = () => mine === turn && document.activeElement === field;
    if (!q) { const pages = seen().slice(0, SUGGEST.seen);
      if (still()) { draw([{ name: "Sist sett", options: pages.map(t => option(t.hash, t.label)) }], "Listen ligger bare i nettleseren din."); tell(options.length); }
      return; }
    let lost = false;
    const lose = error => { if (error && error.failed) lost = true; return null; };   // the foot of the list says that suggestions are missing; Enter still searches
    const got = { cite: null, laws: null, near: null };
    const show = () => { if (!still()) return;
      const cited = got.cite ? got.cite.data.sections.slice(0, 3) : [], laws = got.laws ? got.laws.data : [], kommuner = got.near && !CITES.test(q) ? kommunerFor(got.near.kommuner, q).slice(0, fewer(SUGGEST.kommuner)) : [];
      const services = got.near && !CITES.test(q) && q.length > 2 ? servicesFor(got.near.types, q).slice(0, fewer(SUGGEST.services)) : [];
      draw([{ name: "Gå rett til", options: cited.map(s => option("#section/" + enc(s.id), docName(s.document_title, s.document_short_title) + " " + sectionHead(s.number),
          [sectionOwnTitle(s.number, s.title), inForceWords(s.document_in_force_state, s.document_in_force_next, kindOfId(s.document_id), s.document_in_force_decree)].filter(Boolean).join(" · "))) },
        { name: kommuner.length > 1 ? "Kommuner" : "Kommune", options: kommuner.map(k => option("#kommune/" + enc(k.code), typedBold(k.name, q))) },
        { name: "Lover og forskrifter", options: laws.map(r => option("#document/" + enc(r.id), typedBold(docName(r.title, r.short_title), q), [KIND[r.kind] || r.kind, inForceWords(r.in_force_state, null, r.kind, r.in_force_decree)].filter(Boolean).join(" · "))) },
        { name: "Tjenester (listen er skrevet av KI, ikke validert)", options: services.map(t => option("#service-type/" + enc(t.id), typedBold(t.label, q))) },
        { options: [option("#search/alt/" + enc(q), "Søk i alt etter «" + q + "»")] }], lost ? "Vi fikk ikke hentet alle forslagene. Enter søker likevel." : window.innerWidth <= 640 ? "" : "Enter søker i alt. Piltastene velger et forslag."); };
    show();   // the way to the whole search is there at once
    const part = (name, asked) => asked.catch(lose).then(found => { got[name] = found; show(); });
    await Promise.all([CITES.test(q) ? part("cite", api("/cite", { q })) : part("laws", lawNames(q, fewer(SUGGEST.laws))), CITES.test(q) ? null : part("near", besideOnce())]);
    if (still()) tell(options.length);
  }
  field.addEventListener("input", () => { clearTimeout(timer); turn += 1; mark(-1); timer = setTimeout(look, field.value.trim() ? SUGGEST.wait : 0); });
  field.addEventListener("focus", look);
  field.addEventListener("click", () => { if (panel.hidden) look(); });
  field.addEventListener("keydown", event => {
    if (event.isComposing) return;
    const last = options.length - 1;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") { event.preventDefault();
      if (panel.hidden) { look(); return; }
      mark(event.key === "ArrowDown" ? (at >= last ? -1 : at + 1) : (at < 0 ? last : at - 1)); }   // past the ends the reader is back in the field
    else if (event.key === "Enter" && !panel.hidden && at >= 0) { event.preventDefault(); const to = options[at].getAttribute("href"); close(); location.hash = to; }
    else if (event.key === "Escape" && !panel.hidden) { event.preventDefault(); close(); }   // the first press closes the list, the next empties the field
  });
  panel.addEventListener("pointerdown", event => { if (event.pointerType !== "touch") event.preventDefault(); });   // the field keeps the focus until a line is chosen
  panel.addEventListener("click", event => { if (event.target.closest("a") && !event.ctrlKey && !event.metaKey && !event.shiftKey) close(); });
  form.addEventListener("focusout", event => { if (event.relatedTarget && !form.contains(event.relatedTarget)) close(); });
  document.addEventListener("pointerdown", event => { if (!panel.hidden && !form.contains(event.target)) close(); });
  form.querySelector(".clear").addEventListener("click", () => { field.value = ""; field.focus(); look(); });
  form.addEventListener("submit", event => { event.preventDefault(); const q = field.value.trim(); close(); if (!q) { field.focus(); return; }
    field.blur();   // a phone's keyboard goes away, so that the hits are seen
    const to = "#search/alt/" + enc(q); if (location.hash === to) route(); else location.hash = to; });
  window.addEventListener("hashchange", close);
}
{
  const field = document.getElementById("q");
  suggestFor(document.getElementById("search"), field, "q");
  // Ctrl+K, or Cmd+K on a Mac, goes to the search from anywhere on the page. A letter alone is not used: it would be in the way of those who speak to their machine (WCAG 2.1.4).
  document.addEventListener("keydown", event => { if ((event.ctrlKey || event.metaKey) && !event.shiftKey && !event.altKey && event.key.toLowerCase() === "k" && !field.closest("[inert]")) { event.preventDefault(); field.focus(); field.select(); } });
}
