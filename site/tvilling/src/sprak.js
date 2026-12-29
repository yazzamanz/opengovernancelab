/* ---- The page in English (issue #1285). A globe leads to the same surface in English, and a Norwegian flag back. The English page says all the time that AI has translated it. ---- */
const GLOBE =
    '<circle cx="12" cy="12" r="8.5"/><path d="M3.500 12h17M12 3.500c2.400 2.300 3.600 5.100 3.600 8.500s-1.200 6.200-3.600 8.500c-2.400-2.300-3.600-5.100-3.600-8.500s1.200-6.200 3.600-8.500z"/>',
  FLAG =
    '<path fill="#ba0c2f" d="M0 0h22v16H0z"/><path fill="#fff" d="M6 0h4v16H6zM0 6h22v4H0z"/><path fill="#00205b" d="M7 0h2v16H7zM0 7h22v2H0z"/>';
function langLink() {
  const e = el(
    "a",
    {
      class: "lang",
      lang: EN ? "nb" : "en",
      hreflang: EN ? "nb" : "en",
      href: EN ? "./" : "en.html",
      title: EN ? "Les siden på norsk" : "Read in English. Unofficial translation by AI, and there may be errors",
      onclick: (ev) => (ev.currentTarget.href = (EN ? "./" : "en.html") + (/^#[\w-]*$/.test(location.hash) ? location.hash : "")),
    },
    el("i", { "aria-hidden": "true" }),
    el("span", {}, EN ? "Norsk" : "English"),
  );
  e.firstChild.innerHTML = EN
    ? '<svg viewBox="0 0 22 16" width="22" height="16">' + FLAG + "</svg>"
    : '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round">' +
      GLOBE +
      "</svg>";
  return e;
}
if (EN) {
  // The one place that says it: always in sight, so it is not said again at each law
  document.body.prepend(
    el(
      "p",
      { id: "unoff", role: "note" },
      el("b", {}, "Unofficial translation by AI"),
      " (Claude Opus 5.6, December 2026). Not validated, and some texts are still in Norwegian. The Norwegian text applies.",
    ),
  );
  // An open window begins under the line, however many lines of text it takes on this screen
  new ResizeObserver(() => document.documentElement.style.setProperty("--un", $("unoff").offsetHeight + "px")).observe($("unoff"));
  // What comes from the data is changed when it is put on the page. A text that is not in the list stands as it is.
  const AT = ["title", "aria-label", "placeholder", "label"],
    put = (n) => {
      if (n.nodeType === 3) {
        const t = asShown(n.data);
        if (t !== n.data) n.data = t;
        return;
      }
      if (n.nodeType !== 1 || /^(SCRIPT|STYLE)$/.test(n.tagName) || (n.lang && n.lang !== "en")) return;
      for (const a of AT) {
        const v = n.getAttribute(a),
          t = v && asShown(v);
        if (t && t !== v) n.setAttribute(a, t);
      }
      n.childNodes.forEach(put);
    };
  put(document.body);
  // The longer texts beside the laws stand in a file of their own. The page does not wait for them.
  setTimeout(() =>
    getF("e-data.json").then(
      (more) => {
        Object.assign(WORDS, more);
        put(document.body);
        if (A) paint();
      },
      () => {},
    ),
  );
  new MutationObserver((L) => {
    for (const m of L) m.type === "childList" ? m.addedNodes.forEach(put) : put(m.target);
  }).observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: AT });
  const cv = CanvasRenderingContext2D.prototype;
  for (const f of ["fillText", "strokeText", "measureText"]) {
    const old2 = cv[f];
    cv[f] = function (t, ...more) {
      return old2.call(this, asShown(t), ...more);
    };
  }
}
