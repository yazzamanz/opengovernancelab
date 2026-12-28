const $ = (i) => document.getElementById(i),
  el = (t, a = {}, ...k) => {
    const e = document.createElement(t);
    for (const [n, v] of Object.entries(a))
      if (v != null && v !== false) typeof v === "function" ? e.addEventListener(n.slice(2), v) : e.setAttribute(n, v);
    e.append(...k.flat(3).filter((x) => x != null && x !== false));
    return e;
  },
  nf = (n, d = 0) => n.toLocaleString("nb-NO", { maximumFractionDigits: d }).replace(/\u00a0/g, " "),
  calm = matchMedia("(prefers-reduced-motion:reduce)").matches,
  clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const T0 = Date.UTC(2014, 0, 1),
  iso = (d) => new Date(T0 + d * 864e5).toISOString().slice(0, 10),
  num = (s) => Math.round((Date.parse(s) - T0) / 864e5),
  M = ["januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember"],
  say = (d) => {
    const x = new Date(T0 + d * 864e5);
    return x.getUTCDate() + ". " + M[x.getUTCMonth()] + " " + x.getUTCFullYear();
  },
  TODAY = num("2026-12-28"),
  YA = num("2025-12-29"),
  Y20 = num("2006-12-29"),
  Y10 = num("2016-12-29");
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
const depName = (i) =>
  i < 0
    ? "Uten departement"
    : DEP[i] +
      (/ministeren|Stortinget/.test(DEP[i]) ? "" : DEP[i].endsWith("s") || /ings$/.test(DEP[i]) ? "departementet" : "departementet");
const hrefs = (d) =>
  d[1] < 2
    ? [
        P + (d[1] ? "forskrift/" : "lov/") + d[4],
        "https://lovdata.no/dokument/" + (d[5] || (d[1] ? "SF" : "NL")) + (d[1] ? "/forskrift/" : "/lov/") + d[4].replace(/-0$/, ""),
      ]
    : [null, d[5] || null];
