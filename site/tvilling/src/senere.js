/* ---- What comes when it is opened. The journey is a third of the code of this page and few open it at once, so it is a file of its own (ogl_publish.portal.split): page.html
   says which parts, and the build writes their names here. LATER is empty where the page is joined whole: the part is here already. The name of a file holds a mark of what is
   in it, so a page that has stood open since before an update asks for a file that is gone, and says so. ---- */
const LATER = {};
const LDAY = "29. desember 2026"; // when AI made the events and what belongs to them
const RSTYLE = [
  ["pyr", "Pyramiden"],
  ["rom", "Rommene"],
  ["sky", "Stjernene"],
  ["liv", "Livsreisen"],
];
let RP = null; // the people of the country to 2060, by age: {y, cuts, m, k, lo, hi}. Read with the journey (reise-folk.js), and the timeline asks for it before that
let JOURNEY = false, // the part is here, with what it reads
  jAsked = null;
/* Without the events, or SSB's numbers of a life, there is no journey: no button for it, and no picture of it on the other surfaces */
const hasJourney = () => !!EVF && !(ABOUT?.missing || []).some((m) => m.file === "life.json");
const isJourney = () => /^(reise|qol)$/.test(A?.views[S.view]?.[1] || "");
function fetchPart(name) {
  return Promise.all(
    (LATER[name] || []).map(
      (at) =>
        new Promise((done, lost) => {
          const e = at.endsWith(".css") ? el("link", { rel: "stylesheet", href: at }) : el("script", { src: at });
          e.addEventListener("load", done);
          e.addEventListener("error", () => {
            e.remove();
            lost(at);
          });
          document.head.append(e);
        }),
    ),
  );
}
/* The journey, with its data. Asked for once; after a fault it can be asked for again. */
function journey() {
  jAsked ||= fetchPart("reise")
    .then(() => readLife())
    .then(() => {
      if (!LIFE) throw new Error("life.json");
      if (!surf("borgerreisen")) U.push(lifeSurface());
      JOURNEY = true;
    })
    .catch((e) => {
      jAsked = null;
      toast("Bildet kom ikke fram. Last siden på nytt.");
      throw e;
    });
  return jAsked;
}
/* A picture of the journey is chosen, and it is not here yet: it says so, and is drawn when it comes. When it does not come, the first picture of the surface stands there. */
function journeyWait() {
  g.setTransform(DPR, 0, 0, DPR, 0, 0);
  g.clearRect(0, 0, W, H);
  write("Henter bildet …", W / 2, H / 2, { al: "center", b: 1 });
  if (!jAsked)
    journey().then(paint, () => {
      S.view = Math.max(
        0,
        A.views.findIndex((v) => !/^(reise|qol)$/.test(v[1])),
      );
      paint();
    });
}
/* The way to the surface of the life events: its numbers are reckoned from the services, which are read with it. Something has to stand there meanwhile. */
async function lifeGate() {
  if (!A) open("tvillingen");
  await journey()
    .then(() => graph())
    .catch(() => {});
}
/* ---- The way in: "Forbedre" stands in the switch of five of the surfaces, and leads to the one workbench, seen from where one stands. The workbench has four parts: all the
   improvements, the errors in the rules, the prototypes and Lovlab. They belong to the surface one came from, so that the switch at the top still shows where one is. ---- */
const IMPWAY = {
    borgerreisen: 0,
    lover: 1,
    lovendringer: 1,
    stortinget: 1,
    feil: 1,
    lovlab: 1,
    tjenester: 2,
    skjemaer: 2,
    losninger: 2,
    departement: 3,
    kommune: 4,
    min: 4,
  },
  IMPS = ["forbedring", "feil", "prototyper", "lovlab"],
  IMPHOMES = ["Borgerreisen", "Lovverk", "Tjenester", "Forvaltningen", "Kommune"];
function impHome(name) {
  const at = NAV.findIndex((n) => n[1].includes("forbedring")),
    to = NAV.findIndex((n) => n[0] === (name || store.imph));
  if (name) store.imph = name;
  if (at < 0 || to < 0 || at === to) return;
  NAV[at][1].splice(0, 99, ...NAV[at][1].filter((x) => !IMPS.includes(x)));
  NAV[to][1].push(...IMPS);
}
function impGo() {
  const way = A.dept ? null : IMPWAY[partOf(A.id)], // a ministry has a part in all of them
    dep = A.dept ? A.name : null;
  impHome(navN());
  impGo.from = A.id;
  addEventListener(
    "hashchange",
    () => {
      const set = (n) => {
        if (A.id !== "forbedring") return n < 300 && setTimeout(() => set(n + 1), 100);
        S.cf = {};
        S.kinds = way == null ? new Set(IMPK.map((_, i) => i)) : new Set([way]);
        if (dep) S.cf.Departementer = { in: [dep] };
        shown = 60;
        apply();
        aspBar();
      };
      set(0);
    },
    { once: true },
  );
  location.hash = "forbedring";
}
/* The workbench rests on the journey: the events, and the ties between the laws and the services. Both are fetched the first time somebody asks for them. */
let IMPROVE = false,
  iAsked = null;
function improve() {
  iAsked ||= journey()
    .then(() => fetchPart("forbedre"))
    .then(() => {
      if (!surf("forbedring")) U.push(impSurface(), protoSurface());
      IMPROVE = true;
    })
    .catch((e) => {
      iAsked = null;
      throw e;
    });
  return iAsked;
}
/* The way to one of its surfaces, or to one improvement. False when that is not there. */
async function impGate(id) {
  if (!A) open("tvillingen");
  try {
    await improve();
    await impReady();
    return !id.startsWith("sak-") || !!(await caseReady(id));
  } catch {
    return false;
  }
}
const isImp = (id) => /^(forbedring$|prototyper$|sak-)/.test(id);
