/* The English page is this one with other texts, put in when it is built (ogl_publish/english.py). WORDS holds what can only be changed when it is shown: a text that is also a
   value in the data, or a name in the code. */
const EN = false,
  WORDS = {};
const DRAFT = {}, // the English drafts of whole texts of law that stand outside a law (e-data.json)
  ASIS = new Set(); // names made of a law's own words, for the pictures: they are never changed
const LOC = EN ? "en-GB" : "nb-NO";
const asShown = (t) => {
  if (!EN || typeof t !== "string" || (ASIS.has(t) && !Object.hasOwn(DRAFT, t.trim()))) return t;
  const k = t.trim(),
    one = (s) => (Object.hasOwn(WORDS, s) ? WORDS[s] : /\p{L}/u.test(s) ? null : s);
  if (!k) return t;
  let to = one(k);
  // a label with its colon, and a list with its full stop
  if (to == null && /[^.:][.:]$/.test(k)) {
    const u = one(k.slice(0, -1));
    if (u != null) to = u + k.at(-1);
  }
  if (to == null) {
    const k0 = k.split(/( · |, |: | \(|\)|\s?…$| ↗$| (?=[\d−+–])|(?<=\d) )/);
    const P = k0.map((s, i) => (i % 2 ? s : one(s)));
    // Of a list, what is known is changed and the rest stands
    const n = P.filter((s) => s == null).length;
    to = !n ? P.join("") : k.length < 200 && n * 4 <= P.length + 1 ? P.map((s, i) => s ?? k0[i]).join("") : null;
  }
  if (to == null || to === k) return t.replace(/(\d)\s%/gu, "$1%");
  return t.replace(k, () => to).replace(/(\d)\s%/gu, "$1%");
};
/* Most of the page is drawn anew at each choice, and the button that was pressed is then gone. The one that takes its place gets the focus, or one who uses the keys starts at the top again. */
{
  const fill = Element.prototype.replaceChildren;
  Element.prototype.replaceChildren = function (...k) {
    const a = document.activeElement,
      name = (e) => e.tagName + "|" + (e.id || e.getAttribute("aria-label") || e.textContent),
      n = a && a !== this && this.contains(a) ? name(a) : "",
      row = n && a.closest("tr")?.dataset.id;
    fill.apply(this, k);
    if (n && !a.isConnected)
      [...this.querySelectorAll(a.tagName)]
        .find((e) => name(e) === n && e.closest("tr")?.dataset.id === row)
        ?.focus({ preventScroll: true });
  };
}
/* A closed list takes the first arrow or letter as a choice, and here a choice changes the whole page. So the key opens it, and Enter chooses. */
const askFirst = (e) => {
  if (!/^(Arrow(Up|Down)|\p{L})$/u.test(e.key) || e.altKey || e.ctrlKey || e.metaKey || !e.target.showPicker) return;
  try {
    e.target.showPicker();
    e.preventDefault();
  } catch {}
};
/* The law's words are the law's. On the English page they are marked as Norwegian, and nothing in them is changed (sprak.js), unless the whole text has a draft:
   langOf for a text that stands alone, langIn for the section or the heading of a law that holds it (vindu.js, inEnglish). */
const langOf = (t) => (EN && !Object.hasOwn(DRAFT, (t || "").trim()) ? "nb" : null),
  langIn = (s) => (EN && !s?.no ? "nb" : null);
/* A file of data. One that is asked for may never be answered, on a train or by a lost packet, and the page waited for it for ever (issue #1361). So a file is given up when nothing
   has come for GIVEUP, neither of this one nor of another: a slow line that still brings something is let be. It is asked for once more, and then it is one that did not come. */
const GIVEUP = 8000,
  CAME = { at: 0 };
async function askFile(name, step) {
  for (let again = true; ; again = false) {
    const stop = new AbortController(),
      came = () => (CAME.at = performance.now());
    came();
    const watch = setInterval(() => performance.now() - CAME.at > GIVEUP && stop.abort(), GIVEUP / 16);
    let no = false;
    try {
      const r = await fetch(name, { signal: stop.signal });
      came();
      if (!r.ok) {
        no = true; // an answer, and it is no
        throw Object.assign(Error(name), { answered: true });
      }
      const rd = r.body.getReader(),
        p = [];
      for (let n = 0; ; ) {
        const { done, value } = await rd.read();
        if (done) break;
        came();
        p.push(value);
        n += value.length;
        step?.(n);
      }
      return JSON.parse(await new Blob(p).text());
    } catch (e) {
      if (no || !again) throw e;
      if ($("lt")) $("lt").textContent = "Noe svarer ikke. Prøver en gang til …";
    } finally {
      clearInterval(watch);
    }
  }
}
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
    return (Math.abs(n) > 1e-12 && !/[1-9]/.test(w) ? n.toLocaleString(LOC, { maximumSignificantDigits: 1 }) : w).replace(/\u00a0/g, " ");
  },
  /* The space inside a number does not break, so «9 491» never stands with 9 on one line and 491 on the next. A year before a number («2027 200») is left alone. */
  unbroken = (s) =>
    typeof s === "string" ? s.replace(/(?<!\d)(\d{1,3})((?: \d{3})+)(?!\d)/g, (_, a, b) => a + b.replace(/ /g, "\u00a0")) : s,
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
/* ---- Help for the reader themselves (issue #1389). Someone who opens the event about violence, about mental distress or about a child who needs protection may be in it now, and
   must meet the numbers to call wherever the event is shown, and never only a made-up service. Each number is as its own site gives it, read on 30 December 2026. ---- */
const HELPNO = {
    police: ["112", "Politiet, når det er fare", "https://www.politiet.no/kontakt-politiet/", "politiet.no"],
    ambulance: ["113", "Ambulanse, når det står om liv", "https://www.helsenorge.no/hjelpetilbud-i-kommunene/legevakt/", "helsenorge.no"],
    doctor: ["116 117", "Legevakten, hele døgnet", "https://www.helsenorge.no/hjelpetilbud-i-kommunene/legevakt/", "helsenorge.no"],
    abuse: ["116 006", "Vold- og overgrepslinjen", "https://www.volinjen.no/", "volinjen.no"],
    talk: ["116 123", "Hjelpetelefonen, hele døgnet", "https://mentalhelse.no/fa-hjelp/hjelpetelefonen/", "mentalhelse.no"],
    child: ["116 111", "Alarmtelefonen for barn og unge, hele døgnet", "https://www.116111.no/", "116111.no"],
  },
  /* By the page's own name for the event (EVD), the first to call first */
  HELPAT = {
    vold: ["police", "abuse", "ambulance", "doctor"],
    psyk: ["ambulance", "doctor", "talk"],
    vern: ["police", "child", "ambulance"],
  },
  helpNow = (id) =>
    HELPAT[id]
      ? el(
          "div",
          { class: "helpnow", role: "note", "aria-label": "Hjelp nå" },
          el("b", {}, "Gjelder det deg nå? Ring:"),
          el(
            "ul",
            {},
            HELPAT[id]
              .map((k) => HELPNO[k])
              .map(([no, who, url, site]) =>
                el("li", {}, el("a", { href: "tel:" + no.replace(" ", "") }, no), el("span", {}, who + ". ", out(url, site))),
              ),
          ),
        )
      : null,
  /* A search for one's own despair finds no row, and gives the numbers */
  helpFor = (q) => (/selvmord|selvskad|ta livet|vil dø|suicid|self-harm/i.test(q || "") ? helpNow("psyk") : null);
