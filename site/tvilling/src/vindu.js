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
  act2 = (h) => {
    const m = /^(lov|forskrift)\/(\d+)-(\d+)-(\d+)-(.+)$/.exec(h || "");
    return m
      ? (m[1] === "lov" ? "Lov " : "Forskrift ") + +m[4] + ". " + M[m[3] - 1] + " " + m[2] + (m[5] === "0" ? "" : " nr. " + m[5])
      : h || "";
  },
  ltUrl = (h) =>
    /^(lov|forskrift)\/(200[1-9]|20[1-9]\d)-/.test(h || "") && !["forskrift/2020-06-22-2122", "forskrift/2013-10-15-1214"].includes(h)
      ? "https://lovdata.no/dokument/LTI/" + h
      : null,
  dn = (s) => (/^\d{4}-\d\d-\d\d$/.test(s || "") ? say(num(s)) : s || "");
/* A deadline as the register writes it, month and day: "03-01" is 1 March, and a Norwegian reads it as 3 January (issue #1306) */
const dayMonth = (d) => {
    const m = /^(\d\d)-(\d\d)$/.exec(d);
    return m && M[m[1] - 1] ? +m[2] + (EN ? " " : ". ") + M[m[1] - 1] : d;
  },
  oftenW = (t) => (t === 1 ? "Én gang i året" : t > 1 ? nf(t) + " ganger i året" : "Omtrent én gang på " + Math.round(1 / t) + " år");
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
/* A reference to a section: open it, and the words are there. */
const LATE = new WeakMap();
function refBox(ref, note, start, q) {
  const [k, n, ti, tl, nm, url, gone] = ref,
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
          b.replaceChildren(
            ...[
              el("p", { class: "soft" }, "Teksten er ikke i dataene våre. Navnet er slik registeret skriver det."),
              // The words of the act that repeals it, found by a program. Without them nothing is said of a repeal (AGENTS.md, rule 5).
              gone
                ? el(
                    "div",
                    {},
                    el("p", {}, "Funnet av et program, ikke validert: " + gone[0] + " (" + act2(gone[1]) + ") sier:"),
                    el("blockquote", { lang: langOf(gone[2]) }, gone[2]),
                    el(
                      "p",
                      {},
                      gone[3] ? (num(gone[3]) > TODAY ? "Den begynner å gjelde " : "Den begynte å gjelde ") + dn(gone[3]) + ". " : "Vi vet ikke når opphevingen gjelder fra. ",
                      out(gone[4] || ltUrl(gone[1]) || "https://lovdata.no/" + gone[1], "Les ordene hos Lovdata"),
                    ),
                  )
                : null,
              url ? out(url, "Åpne adressen hos Lovdata") : null,
            ].filter(Boolean),
          );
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
