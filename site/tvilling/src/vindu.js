/* ---- The large window: everything about one thing, on tabs. Its files are fetched when it is opened, never before. ---- */
let WD = null;
const WF = {},
  WK = (k, d) => (d[1] ? "f" : "l") + d[4],
  getF = async (n) =>
    WF[n] ||
    (WF[n] = askFile(n).catch((e) => {
      delete WF[n];
      throw e;
    }));
let WMAP = null;
const docOf = (k) => {
    if (!WMAP) {
      WMAP = new Map();
      DATA.docs.forEach((d, i) => {
        if (d[1] < 2) WMAP.set(WK(0, d), i);
      });
    }
    return WMAP.get(k);
  },
  docRow = (i) => U.find((u) => u.id === "tvillingen").rows[i],
  surf = (id) => U.find((u) => u.id === id);
const lawFile = async (k) => {
  WD ||= await getF("win.json");
  const n = WD.shard[k];
  const L = n == null ? null : (await getF("t-" + n + ".json"))[k];
  if (EN && L) await (L.en ||= inEnglish(L, k, n)); // once: the second who asks waits for the first
  return L;
};
/* On the English page a law is shown in the words AI has given it, where there are any (e-*.json: {law: {s: {place: [title, text]}, c: {place: heading}}}). The law's own words are
   kept in `no`: they are the ones that apply, they stand one press away, and what a program reads in a law is read there. */
const noOf = (s) => s?.no || [s?.[1] || "", s?.[2] || ""];
async function inEnglish(L, k, n) {
  const T = (await getF("e-" + n + ".json").catch(() => null))?.[k];
  if (!T) return;
  for (const [j, [t, x]] of Object.entries(T.s || {}))
    if (L.s[j]) {
      L.s[j].no = [L.s[j][1], L.s[j][2]];
      L.s[j][1] = t || L.s[j][1];
      L.s[j][2] = x || L.s[j][2];
    }
  for (const [j, w] of Object.entries(T.c || {}))
    if (L.c[j]) {
      L.c[j].no = [L.c[j][1], ""];
      L.c[j][1] = w;
    }
}
const ldUrl = (L, n) => "https://lovdata.no/dokument/" + L.d + (n && /^\d/.test(n) ? "/%C2%A7" + encodeURIComponent(String(n)) : ""),
  parN = (n) =>
    n == null
      ? ""
      : /^\d/.test(n)
        ? "§ " + String(n).replace(/(\d)([a-z])$/, "$1 $2")
        : /^kap/.test(n)
          ? "Punkt " + n.replace(/^kap/, "")
          : String(n),
  // An act as Lovdata writes it, lov/2026-06-19-48. The build writes law:2026-06-19-48.
  actKey = (h) => (h || "").replace(":", "/").replace(/^law\//, "lov/"),
  act2 = (h) => {
    const m = /^(lov|forskrift)\/(\d+)-(\d+)-(\d+)-(.+)$/.exec(actKey(h));
    return m
      ? (m[1] === "lov" ? "Lov " : "Forskrift ") + +m[4] + ". " + M[m[3] - 1] + " " + m[2] + (m[5] === "0" ? "" : " nr. " + m[5])
      : h || "";
  },
  ltUrl = (h) =>
    /^(lov|forskrift)\/(200[1-9]|20[1-9]\d)-/.test(actKey(h)) && !["forskrift/2020-06-22-2122", "forskrift/2013-10-15-1214"].includes(h)
      ? "https://lovdata.no/dokument/LTI/" + actKey(h)
      : null,
  dn = (s) => (/^\d{4}-\d\d-\d\d$/.test(s || "") ? say(num(s)) : s || ""),
  // A deadline as Oppgaveregisteret writes it is month and day: "03-01" is 1. mars (issue #1306). Anything else stands as it is written.
  dayMonth = (s) => {
    const m = /^(\d\d)-(\d\d)$/.exec(s || "");
    return m && M[m[1] - 1] ? +m[2] + (EN ? " " : ". ") + M[m[1] - 1] : s;
  },
  // Less than once a year is said in years, as the old page does (timesWords in site/portal/src/lists.js): 0.2 is «omtrent hvert 5. år».
  timesAYear = (t) => (t === 1 ? "én gang i året" : t > 1 ? nf(t) + " ganger i året" : "omtrent hvert " + Math.round(1 / t) + ". år"), // 1 / t is over 1 here, so the rounding never makes nought of it
  // How often, as the sentence after the register's own text for the occasion. After a text that ends a sentence it begins with
  // a capital letter; after the heading alone, which ends in a colon or a word, it is as before (issue #1537).
  howOften = (own, t) => {
    const often = timesAYear(t);
    return " " + (/[.!?]$/.test((own || "").trim()) ? often.charAt(0).toUpperCase() + often.slice(1) : often) + ".";
  },
  // What an act says in its own words of a stated basis it repeals, as the old page says it (repealSaid in site/portal/src/lists.js).
  // rp is [act, act id, section number, words, in force on, address]; the day is the act's own, and is told only when the build knows it.
  goneSaid = ([name, act, sec, words, on]) => {
    const law = actKey(act).startsWith("lov/"),
      a = (name || "").replace(/(\p{L}{5})\.$/u, "$1") + " (" + act2(act).replace(/^./, (c) => c.toLowerCase()) + ")";
    return (
      (sec ? parN(sec) + " i " + a : a + " i Norsk Lovtidend") +
      " sier: «" +
      words +
      "»" +
      (/[.!?]$/.test(words) ? " " : ". ") +
      (on ? (law ? "Loven " : "Forskriften ") + (num(on) > TODAY ? "trer" : "trådte") + " i kraft " + dn(on) + "." : "Vi vet ikke når opphevingen gjelder fra.")
    );
  },
  goneUrl = ([, act, sec, , , url]) => (sec && url) || ltUrl(actKey(act)) || "https://lovdata.no/" + actKey(act);
const linesOf = (t) => (t || "").split("\n").filter(Boolean),
  marked = (t, q) => {
    const s = (q || "").trim(),
      i = s ? t.toLowerCase().indexOf(s.toLowerCase()) : -1;
    return i < 0 ? [t] : [t.slice(0, i), el("mark", {}, t.slice(i, i + s.length)), ...marked(t.slice(i + s.length), q)];
  };
/* One section of a law: its words, its own link, and how it came to be. */
function parBox(L, s, q, h = "h4") {
  return el(
    "section",
    { class: "par" + (s[5] ? " gone" : ""), "data-t": s[3] },
    el(
      h,
      {},
      parN(s[0]) || s[1] ? el("span", { lang: langIn(s) }, [parN(s[0]), s[1]].filter(Boolean).join(" ")) : "Uten nummer",
      s[5] ? el("span", { class: "tg" }, "Opphevet") : null,
      out(ldUrl(L, s[0]), "Lovdata"),
    ),
    ...linesOf(s[2]).map((t) => el("p", { lang: langIn(s) }, marked(t, q))),
    s.no
      ? el(
          "details",
          { class: "nors", lang: "nb", open: !!q && noOf(s)[1].includes(q.trim()) },
          el("summary", { lang: "en" }, "The Norwegian text, the one that applies"),
          s.no[0] ? el("b", {}, s.no[0]) : null,
          ...linesOf(s.no[1]).map((t) => el("p", {}, marked(t, q))),
        )
      : null,
    s[7] ? el("p", { class: "soft" }, "Her er det et bilde eller en formel. Se den hos Lovdata.") : null,
    s[6].length
      ? el(
          "details",
          {},
          el("summary", {}, "Slik er den endret"),
          s[6].map((n) => el("p", { class: "soft", lang: langOf(n) }, n)),
        )
      : null,
  );
}
/* A legal basis a form states whose document is not in our data (issue #1306): the name as the register writes it, the address the register's
   code gives at Lovdata, and what an act says of a repeal. A program found the repeal, and nobody has reviewed it; the words say so where they stand. */
function goneBox(ref, start) {
  const [, n, , , nm, , [url, rp]] = ref;
  return el(
    "details",
    { class: "ref", open: start ? "" : null },
    el("summary", {}, el("b", {}, [nm, parN(n)].filter(Boolean).join(" ")), el("span", { class: "soft" }, " ikke i dataene våre")),
    el(
      "div",
      {},
      el("p", { class: "soft" }, "Teksten er ikke i dataene våre. Navnet er det Oppgaveregisteret skriver."),
      rp ? el("p", {}, el("b", {}, "Funnet av et program. Ikke validert. "), goneSaid(rp), " ", out(goneUrl(rp), "Les hos Lovdata")) : null,
      url ? el("p", {}, out(url, "Åpne adressen hos Lovdata")) : null,
    ),
  );
}
/* A reference to a section: open it, and the words are there. */
const LATE = new WeakMap();
function refBox(ref, note, start, q) {
  const [k, n, ti, tl, nm, url] = ref,
    b = el("div", {}, el("p", { class: "soft" }, "Henter teksten …")),
    d = el(
      "details",
      { class: "ref" },
      el(
        "summary",
        {},
        el("b", {}, [nm, parN(n)].filter(Boolean).join(" ")),
        ti && !/^§/.test(ti) ? el("span", { lang: langOf(ti) }, " " + ti) : "",
        note ? el("span", { class: "soft" }, " " + note) : null,
      ),
      b,
    );
  if (!k) {
    b.replaceChildren(
      ...(q ? [el("blockquote", { lang: langOf(q) }, q)] : []),
      url ? out(url, "Åpne kilden") : el("p", { class: "soft" }, "Vi har ikke teksten."),
    );
    return d;
  }
  let got = null;
  const load = () =>
    (got ||= (async () => {
      try {
        const L = await lawFile(k),
          s = L && (L.s.find((x) => x[3] === tl && tl) || L.s.find((x) => String(x[0]) === String(n)));
        if (!L) {
          b.replaceChildren(el("p", { class: "soft" }, "Teksten er ikke i dataene våre."));
          return;
        }
        b.replaceChildren(
          ...(s ? [parBox(L, s, q)] : n ? [el("p", { class: "soft" }, "Vi fant ikke paragrafen. Åpne hele teksten.")] : []),
          el(
            "div",
            { class: "acts" },
            el("button", { type: "button", class: "btn", onclick: () => openWin({ t: "law", k, at: s?.[3] }) }, "Les hele teksten her"),
            out(ldUrl(L, s ? s[0] : n), "Åpne hos Lovdata"),
          ),
        );
      } catch {
        got = null;
        b.replaceChildren(el("p", { class: "soft" }, "Teksten kom ikke fram. Lukk og åpne raden for å prøve igjen."));
      }
    })());
  d.addEventListener("toggle", () => d.open && load());
  LATE.set(d, load);
  if (start) {
    d.open = true;
    load();
  }
  return d;
}
const wbtn = (w, spec) => el("button", { type: "button", class: "lnk", onclick: () => openWin(spec) }, w),
  ulist = (L, f, max = 40) => {
    if (!L.length) return el("p", { class: "soft" }, "Ingen i dataene våre.");
    const u = el(
      "ul",
      { class: "wl" },
      L.slice(0, max).map((x) => el("li", {}, f(x))),
    );
    if (L.length <= max) return u;
    const d = el(
      "details",
      {},
      el("summary", {}, "Vis " + nf(L.length - max) + " til"),
      el(
        "ul",
        { class: "wl" },
        L.slice(max).map((x) => el("li", {}, f(x))),
      ),
    );
    return [u, d];
  },
  factList = (F) =>
    el(
      "dl",
      { class: "fx" },
      F.filter(([, b]) => b != null && b !== "").map(([a, b]) => el("div", {}, el("dt", {}, a), el("dd", {}, b))),
    );
/* What a row is, in the window's own terms */
const FI = {},
  pubN = (o) => (o && o === o.toUpperCase() ? o[0] + o.slice(1).toLowerCase() : o);
function specOf(r) {
  if (r.spec) return r.spec;
  if (r.t && !r.name) return r;
  if (r.side && r.a) return { t: "money", r };
  if (r.i != null && r.id[0] === "d") {
    const d = DATA.docs[r.i];
    return d[1] < 2
      ? { t: "law", k: WK(0, d) }
      : d[1] === 3
        ? { t: "svcid", k: d[4].split(":")[1] }
        : d[1] === 4
          ? { t: "formid", k: d[4].split(":").pop() }
          : { t: "row", r };
  }
  if (r.doc != null && typeof r.doc === "number") {
    const d = DATA.docs[r.doc];
    return { t: "law", k: WK(0, d), tab: r.hits[0] > TODAY ? "kommer" : "historie", act: r.act };
  }
  if (r.giver !== undefined) return { t: "svc", k: +r.id.slice(1) };
  if (r.owner !== undefined && r.id[0] === "s") return { t: "form", k: +r.id.slice(1) };
  if (/^r?f\d+$/.test(r.id)) return { t: "feil", k: +r.id.replace(/\D/g, "") };
  if (r.ev) return { t: "bill", k: +r.id.slice(1) };
  if (r.sol) return { t: "sol", k: +r.id.slice(3) };
  if (/^l\d+$/.test(r.id) && r.prot !== undefined) return { t: "lab", r };
  return { t: "row", r };
}
