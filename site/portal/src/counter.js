// ---- sending a page view to the counter (issue #839) -----------------------------------------------------------------------
// Used by both pages: the portal (teller.js) and the one at /tvilling/ (telling.js there). Each says which page was opened; the rules for when
// nothing is sent are here, once. netlify/lib/teller.mjs says what is kept, and how a view from a kommune's own network is known.
// Nothing is sent before the reader has moved the mouse, scrolled, touched the screen or pressed a key: a robot seldom does.
// Nor from any other address than the live site, from a browser a program drives, from one that asks not to be tracked, or
// from one where the reader has said no (`saidNo`), under "Personvern" on either page.
const LIVE_SITE = "forvaltningstvilling.no";
function viewCounter(saidNo) {
  const told = new Set();   // each page once while the site is open, so that going back and forth is not many views
  let waiting = [], used = false;
  const silent = () => location.hostname !== LIVE_SITE || navigator.webdriver || navigator.doNotTrack === "1" || navigator.globalPrivacyControl || saidNo();
  const send = view => { if (!silent()) fetch("/api/teller", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(view), keepalive: true, credentials: "omit" }).catch(() => { /* a view that is not counted is no loss */ }); };
  const SIGNS = ["pointermove", "pointerdown", "wheel", "touchstart", "keydown"];
  const begin = event => { if (!event.isTrusted) return; used = true; for (const sign of SIGNS) window.removeEventListener(sign, begin, true); waiting.forEach(send); waiting = []; };
  for (const sign of SIGNS) window.addEventListener(sign, begin, { capture: true, passive: true });
  return view => {
    const key = JSON.stringify(view);
    if (told.has(key)) return;
    told.add(key);
    if (used) send(view); else waiting.push(view);
  };
}
