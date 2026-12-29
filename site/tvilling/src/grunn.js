/* The English page is this one with other texts, put in when it is built (ogl_publish/english.py). WORDS holds what can only be changed when it is shown: a text that is also a
   value in the data, or a name in the code. */
const EN = false,
  WORDS = {};
const LOC = EN ? "en-GB" : "nb-NO";
const asShown = (t) => {
  if (!EN || typeof t !== "string") return t;
  const k = t.trim(),
    one = (s) => (Object.hasOwn(WORDS, s) ? WORDS[s] : /\p{L}/u.test(s) ? null : s);
  if (!k) return t;
  let to = one(k);
  if (to == null) {
    const k0 = k.split(/( · |, |: | \(|\)|\s?…$| ↗$| (?=[\d−+–])|(?<=\d) )/);
    const P = k0.map((s, i) => (i % 2 ? s : one(s)));
    // Of a list, what is known is changed and the rest stands
    const n = P.filter((s) => s == null).length;
    to = !n ? P.join("") : k.length < 200 && n * 4 <= P.length + 1 ? P.map((s, i) => s ?? k0[i]).join("") : null;
  }
  return to == null || to === k ? t : t.replace(k, () => to);
};
const $ = (i) => document.getElementById(i),
  el = (t, a = {}, ...k) => {
    const e = document.createElement(t);
    for (const [n, v] of Object.entries(a))
      if (v != null && v !== false) typeof v === "function" ? e.addEventListener(n.slice(2), v) : e.setAttribute(n, v);
    e.append(...k.flat(3).filter((x) => x != null && x !== false));
    return e;
  },
  /* A number in words. One that is not nought is never written as "0": what is too small for the decimals asked for, gets one figure of its own (0,03). */
  nf = (n, d = 0) => {
    const w = n.toLocaleString(LOC, { maximumFractionDigits: d });
    return (Math.abs(n) > 1e-12 && !/[1-9]/.test(w) ? n.toLocaleString(LOC, { maximumSignificantDigits: 1 }) : w).replace(
      /\u00a0/g,
      " ",
    );
  },
  calm = matchMedia("(prefers-reduced-motion:reduce)").matches,
  clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const T0 = Date.UTC(2014, 0, 1),
  iso = (d) => new Date(T0 + d * 864e5).toISOString().slice(0, 10),
  num = (s) => Math.round((Date.parse(s) - T0) / 864e5),
  M = ["januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember"],
  say = (d) => {
    const x = new Date(T0 + d * 864e5);
    return x.getUTCDate() + (EN ? " " : ". ") + M[x.getUTCMonth()] + " " + x.getUTCFullYear();
  };
// "Today" is the day the laws in this build were read (om.json), and the reader's own day until that is known. Every "last year" and
// "from today" on the page is counted from it. NY is the first of January the page looks towards: the next one, and in January the one just past.
let TODAY, YA, Y5, Y10, Y20, NY, OLD; // OLD: what was last changed before it has stood for 30 years
const NYW = () => say(NY),
  endOf = (more) => num(+iso(TODAY).slice(0, 4) + more + "-12-31"),
  setToday = (day) => {
    const [y, m, d] = day.split("-").map(Number),
      back = (n) => num(new Date(Date.UTC(y - n, m - 1, d + 1)).toISOString().slice(0, 10));
    TODAY = num(day);
    [YA, Y5, Y10, Y20] = [1, 5, 10, 20].map(back);
    OLD = num(y - 29 + "-01-01");
    NY = num((m === 1 ? y : y + 1) + "-01-01");
  };
// Stortinget's session begins on the first weekday of October; the first of the month is near enough to draw from.
const sessionOf = () => num((+iso(TODAY).slice(5, 7) < 10 ? +iso(TODAY).slice(0, 4) - 1 : iso(TODAY).slice(0, 4)) + "-10-01");
setToday(new Date().toISOString().slice(0, 10));
const KIND = [
    ["Lov", "law"],
    ["Forskrift", "reg"],
    ["Veiledning", "guide"],
    ["Tjeneste", "svc"],
    ["Skjema", "form"],
    ["Løsning", "sol"],
    ["Penger", "out"],
  ],
  P = "https://forvaltningstvilling.no/#",
  FROM = ["Stortinget", "Et departement", "EU"],
  G = Math.PI * (3 - Math.sqrt(5)),
  out = (u, w) => el("a", { href: u, target: "_blank", rel: "noopener" }, w + " ↗");
let DATA, DEP;
let ABOUT = null; // om.json: what the build could not fetch, and the day the laws were read
const depN = () => DEP.filter((n) => !/ministeren|Stortinget/.test(n)).length;
const depName = (i) => (i < 0 ? "Uten departement" : DEP[i] + (/ministeren|Stortinget/.test(DEP[i]) ? "" : "departementet"));
const hrefs = (d) =>
  d[1] < 2
    ? [
        P + (d[1] ? "forskrift/" : "lov/") + d[4],
        "https://lovdata.no/dokument/" + (d[5] || (d[1] ? "SF" : "NL")) + (d[1] ? "/forskrift/" : "/lov/") + d[4].replace(/-0$/, ""),
      ]
    : [null, d[5] || null];
