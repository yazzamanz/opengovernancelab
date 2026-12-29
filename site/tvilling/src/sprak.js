/* ---- The page in English (issue #1285). A flag leads to the same surface in the other language, and the English page says all the time that AI has translated it. ---- */
const FLAG = {
  no: '<path fill="#ba0c2f" d="M0 0h22v16H0z"/><path fill="#fff" d="M6 0h4v16H6zM0 6h22v4H0z"/><path fill="#00205b" d="M7 0h2v16H7zM0 7h22v2H0z"/>',
  en: '<path fill="#012169" d="M0 0h22v16H0z"/><path stroke="#fff" stroke-width="3.2" d="m0 0 22 16M22 0 0 16"/><path stroke="#c8102e" stroke-width="1.2" d="m0 0 22 16M22 0 0 16"/><path fill="#fff" d="M8.400 0h5.200v16H8.400zM0 5.400h22v5.200H0z"/><path fill="#c8102e" d="M9.500 0h3v16h-3zM0 6.500h22v3H0z"/>',
};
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
  e.firstChild.innerHTML = '<svg viewBox="0 0 22 16" width="22" height="16">' + FLAG[EN ? "no" : "en"] + "</svg>";
  return e;
}
if (EN) {
  document.body.prepend(
    el("p", { id: "unoff", role: "note" }, el("b", {}, "Unofficial translation by AI."), " There may be errors, and some texts are still in Norwegian. The Norwegian text applies."),
  );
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
