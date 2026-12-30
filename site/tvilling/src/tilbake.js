/* ---- The browser's Back button closes what lies over the page before it leaves the page (issue #1300). A window, a prototype, and on a phone the details each make one
   step in the browser's history, at the same address. How many steps there are is kept in the step itself (`over`), and is made to agree with how many of them are open. ---- */
const overs = [], // what is open, the last one opened at the end
  overShut = (x) => (x.id === "app" ? $("dx").click() : x.id === "rpro" ? protoShut() : x.close()),
  overOpen = (x) => (x.id === "app" ? innerWidth < 761 && x.classList.contains("det") : x.id === "rpro" ? !x.hidden : x.open),
  overWatch = new MutationObserver((L) => {
    for (const { target: x } of L) {
      const i = overs.indexOf(x);
      if (overOpen(x) === i >= 0) continue;
      i < 0 ? overs.push(x) : overs.splice(i, 1);
    }
    overSync();
  });
let overWait = 0, // a step back of our own is on its way
  overAt = "";
const overNow = () => history.state?.over || 0;
function overSync() {
  if (overWait) return;
  overAt = location.hash;
  for (let n = overNow(); n < overs.length; ) history.pushState({ over: ++n }, "");
  // Closed with «Lukk» or Esc, or come to from a later page: the steps that are left over are taken back, so that Back does something each time.
  if (overNow() > overs.length) {
    overWait = 1;
    history.go(overs.length - overNow());
  }
}
function overBack() {
  if (overWait) {
    overWait = 0;
    return overSync();
  }
  const more = location.hash === overAt ? overs.slice(overNow()).reverse() : []; // a link to another surface is a step too, and shuts nothing here
  for (const x of more) overShut(x);
  if (!more.length && overNow()) overSync();
}
function overStart() {
  for (const x of document.querySelectorAll("dialog")) overWatch.observe(x, { attributeFilter: ["open"] });
  overWatch.observe($("app"), { attributeFilter: ["class"] });
  addEventListener("popstate", overBack);
  addEventListener("hashchange", () => (overWait = 0));
  overSync();
}
/* The name of the page in the browser's tab: the surface first, since a tab is narrow */
function titled() {
  const site = "Forvaltningstvilling Norge";
  if (A.id === "tvillingen") return site;
  const nav = asShown(navN()),
    own = asShown(A.dept || A.sak ? A.name : surfN(A.id));
  return (own.toLowerCase().includes(nav.toLowerCase()) ? own : own + ", " + nav) + " – " + site;
}
