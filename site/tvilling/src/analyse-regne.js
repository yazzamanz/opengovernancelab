/* ---- Analyser, the reckoning: which figure suits the two axes, and what is worked out from the numbers. Nothing here touches the page, so each part can be tested alone. ---- */
/* The ways to divide the kommuner that are not a figure of their own */
const ANAX = [
    ["tid", "Tid"],
    ["fylke", "Fylke"],
    ["str", "Størrelse på kommunen"],
    ["vekst", "Folketallet framover"],
    ["robek", "ROBEK"],
    ["del", "Landsdel"],
    ["rad", "Alle kommunene på rad"],
    ["sted", "Sted på kartet"],
  ],
  ANASIZE = [
    [3000, "Under 3 000"],
    [10000, "3 000–9 999"],
    [20000, "10 000–19 999"],
    [50000, "20 000–49 999"],
    [Infinity, "50 000 og flere"],
  ],
  /* Of the ways to divide, those that put the kommuner in groups */
  ANAGRP = ["fylke", "str", "vekst", "robek", "del"],
  /* What each figure is called, and why it is the one that suits */
  ANAFIG = {
    punkt: ["Punktdiagram", "To tall mot hverandre vises best som punkter, ett for hver kommune."],
    linje: ["Linje", "Utvikling over tid vises best som en linje. Den stiplede delen er framtiden."],
    stolper: ["Stolper", "Grupper mot hverandre vises best som stolper."],
    prikker: ["Prikker i grupper", "Hver prikk er en kommune, så du ser hvor ulike de er i samme gruppe."],
    fordeling: ["Fordeling", "Mange kommuner på én akse vises best som en fordeling."],
    rang: ["Rangert", "Få kommuner, eller tall med usikkerhet, vises best på rad."],
    kake: ["Kake", "Deler av en helhet vises best som en kake når det er få deler."],
    stabel: ["Delte stolper", "Deler av en helhet i flere grupper vises best som delte stolper."],
    areal: ["Areal", "Deler av en helhet over tid vises best som et areal."],
    trapp: ["Trapp fra snittet", "Trinnene viser hva som skiller kommunen fra landet, post for post."],
  },
  RANKMAX = 40;
/* The figures that suit two axes, the best one first. ``q`` says what the axes hold: x (a word from ANAX, or "tall" for a figure), mix (the vertical axis is parts of a whole),
   money (the parts are kroner), years (how many years it has), n (how many kommuner are shown), one (a kommune is chosen), unsure (the source gives a span) and date (the
   number is a year, which has no length to draw as a bar). */
function figsFor(q) {
  if (q.x === "sted") return ["kart"];
  if (q.mix) {
    if (q.x === "tid") return q.years > 1 ? ["areal", "kake"] : ["kake", ...(q.money && q.one ? ["trapp"] : [])];
    if (ANAGRP.includes(q.x)) return ["stabel"];
    if (q.x === "rad") return ["kake", ...(q.money && q.one ? ["trapp"] : [])];
    return ["punkt"];
  }
  if (q.x === "tid") return q.years > 1 ? (q.date ? ["linje"] : ["linje", "stolper"]) : q.date ? ["fordeling", "rang"] : ["rang", "fordeling"];
  if (ANAGRP.includes(q.x)) return q.date ? ["prikker"] : ["stolper", "prikker"];
  if (q.x === "rad") return q.date ? ["fordeling"] : q.unsure || q.n <= RANKMAX ? ["rang", "fordeling"] : ["fordeling", "rang"];
  return q.date ? ["punkt"] : ["punkt", "stolper"];
}
const sortN = (L) => [...L].sort((a, b) => a - b),
  /* The value that a share p of the numbers lie under. L is sorted. */
  qtl = (L, p) => {
    if (!L.length) return null;
    const i = (L.length - 1) * p,
      k = Math.floor(i);
    return L[k] + (L[Math.min(k + 1, L.length - 1)] - L[k]) * (i - k);
  },
  /* The middle one, and the span the middle half lies within */
  midOf = (V) => {
    const L = sortN(V.filter((v) => v != null));
    return { n: L.length, q1: qtl(L, 0.25), q2: qtl(L, 0.5), q3: qtl(L, 0.75), lo: L[0] ?? null, hi: L.at(-1) ?? null };
  };
/* Student's t for a two-sided span of 80 and 95 per cent, by degrees of freedom, and for more than ten the normal value a little widened (Cornish-Fisher). */
const T80 = [3.078, 1.886, 1.638, 1.533, 1.476, 1.44, 1.415, 1.397, 1.383, 1.372],
  T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228],
  tOf = (T, df) => {
    const z = T === T80 ? 1.2816 : 1.96;
    return T[df - 1] ?? z * (1 + (z * z + 1) / (4 * df));
  };
/* The straight line that lies nearest the points [x, y] (least squares), with what is needed to say how sure it is. null where a line means nothing. */
function lineFit(P) {
  const n = P.length;
  if (n < 3) return null;
  const mx = P.reduce((s, p) => s + p[0], 0) / n,
    my = P.reduce((s, p) => s + p[1], 0) / n,
    sxx = P.reduce((s, p) => s + (p[0] - mx) ** 2, 0);
  if (!sxx) return null;
  const b = P.reduce((s, p) => s + (p[0] - mx) * (p[1] - my), 0) / sxx,
    a = my - b * mx,
    sd = Math.sqrt(P.reduce((s, p) => s + (p[1] - a - b * p[0]) ** 2, 0) / (n - 2));
  return {
    n,
    b,
    at: (x) => a + b * x,
    // how far the line itself may be off at x, and how far one new observation may be from it
    line: (x, T = T95) => tOf(T, n - 2) * sd * Math.sqrt(1 / n + (x - mx) ** 2 / sxx),
    next: (x, T = T80) => tOf(T, n - 2) * sd * Math.sqrt(1 + 1 / n + (x - mx) ** 2 / sxx),
  };
}
/* The years ahead, if the years behind go on as they have: a straight line, and the span eight of ten outcomes would fall within. At least four measured years. */
function ahead5(P, years = 5, floor = null) {
  const f = P.length >= 4 ? lineFit(P) : null;
  if (!f) return [];
  const last = P.at(-1)[0],
    up = (v) => (floor == null ? v : Math.max(floor, v));
  return Array.from({ length: years }, (_, i) => {
    const x = last + i + 1,
      d = f.next(x);
    return { x, v: up(f.at(x)), lo: up(f.at(x) - d), hi: up(f.at(x) + d) };
  });
}
/* How well two numbers follow each other, by their order (Spearman), so that a few very large kommuner do not decide it: from -1 to 1 */
function rankCorr(P) {
  const n = P.length;
  if (n < 3) return null;
  const rank = (k) => {
      const I = P.map((_, i) => i).sort((a, b) => P[a][k] - P[b][k]),
        R = [];
      for (let i = 0; i < n; ) {
        let j = i;
        while (j + 1 < n && P[I[j + 1]][k] === P[I[i]][k]) j++;
        for (let m = i; m <= j; m++) R[I[m]] = (i + j) / 2;
        i = j + 1;
      }
      return R;
    },
    A2 = rank(0),
    B2 = rank(1),
    m = (n - 1) / 2,
    s = (X, Y) => X.reduce((t, x, i) => t + (x - m) * (Y[i] - m), 0),
    d = Math.sqrt(s(A2, A2) * s(B2, B2));
  return d ? s(A2, B2) / d : null;
}
const corrW = (r) => {
  const a = Math.abs(r);
  return a < 0.15 ? "nesten ingen sammenheng" : a < 0.35 ? "en svak sammenheng" : a < 0.6 ? "en tydelig sammenheng" : "en sterk sammenheng";
};
/* Round numbers for an axis from a to b, about n of them */
function ticksOf(a, b, n = 5) {
  if (!(b > a)) return [a];
  const raw = (b - a) / n,
    p = 10 ** Math.floor(Math.log10(raw)),
    s = [1, 2, 2.5, 5, 10].map((k) => k * p).find((k) => k >= raw),
    L = [];
  for (let i = Math.ceil(a / s - 1e-9); i * s <= b + s * 1e-9; i++) L.push(+(i * s).toPrecision(12));
  return L;
}
/* The boxes of a distribution: round limits, and the numbers in each */
function binsOf(V, n = 18) {
  const a = Math.min(...V),
    b = Math.max(...V);
  if (!(b > a)) return [{ a, b: a + 1, n: V.length }];
  const T = ticksOf(a, b, n),
    s = +(T[1] - T[0]).toPrecision(12) || 1,
    k0 = Math.floor(a / s + 1e-9),
    B2 = Array.from({ length: Math.floor(b / s + 1e-9) - k0 + 1 }, (_, i) => ({ a: +((k0 + i) * s).toPrecision(12), b: +((k0 + i + 1) * s).toPrecision(12), n: 0 }));
  for (const v of V) B2[clamp(Math.floor(v / s + 1e-9) - k0, 0, B2.length - 1)].n++;
  return B2;
}
/* «mellom −10 og 30 cm», as the source writes its span */
const spanOf = (t) => {
  const m = /mellom ([−-]?[\d,]+) og ([−-]?[\d,]+)/.exec(t || ""),
    n = (s) => +s.replace("−", "-").replace(",", ".");
  return m ? [n(m[1]), n(m[2])] : null;
};
/* The year a figure has that lies nearest the one asked for; the earlier of two as near */
const nearY = (Y, y) => (Y.includes(y) ? y : [...Y].sort((a, b) => Math.abs(a - y) - Math.abs(b - y) || a - b)[0]);
/* Rows for a spreadsheet, the way Excel in Norway reads them: semicolon, decimal comma, and no text it could take for a formula */
const csvOf = (R) =>
  "\ufeff" +
  R.map((l) =>
    l
      .map((x) => {
        let s = typeof x === "number" ? String(+x.toPrecision(10)).replace(".", ",") : String(x ?? "");
        if (/^[=+\-@\t]/.test(s) && !/^-?[\d.,]+$/.test(s)) s = "'" + s;
        return /[;\x22\r\n]/.test(s) ? '"' + s.replaceAll('"', '""') + '"' : s;
      })
      .join(";"),
  ).join("\r\n");
/* ---- The same for the other work surfaces (analyse-flater.js), where the rows are laws, forms or demands ---- */
const ANAFFIG = {
  stolpef: ["Stolper", "Grupper mot hverandre vises best som stolper, med den største øverst."],
  delt: ["Andeler", "Når alle stolpene er like lange, ser du hvordan hver gruppe er satt sammen."],
  rute: ["Rutenett", "To inndelinger mot hverandre, med tallet i hver rute."],
  kakef: ["Kake", "Deler av en helhet vises best som en kake når det er få deler."],
  soyler: ["Søyler", "År og måneder vises best som søyler, fra venstre mot høyre."],
  linjef: ["Linje", "En linje viser utviklingen tydeligst."],
  prikkf: ["Prikker i grupper", "Hver prikk er en rad i tabellen, så du ser hvor ulike de er i samme gruppe."],
  punktf: ["Punktdiagram", "To tall mot hverandre vises best som punkter."],
  rangf: ["Rangert", "De høyeste tallene, ett for ett."],
  spredt: ["Fordeling", "Hvor mange som har høye, vanlige og lave tall."],
};
/* The figures that suit, the best one first. ``q`` holds x (cat, tid, maned, tall or rad), how (n for how many, sum, or med for the middle one), by (the colours divide too),
   g (how many groups), neg (some numbers are below zero, so they are not parts of a whole) and n (how many rows have the numbers). */
function fFigs(q) {
  if (q.x === "tall") return ["punktf"];
  if (q.x === "rad") return q.n >= 12 ? ["rangf", "spredt"] : ["rangf"];
  if (q.x === "tid" || q.x === "maned") return q.by ? ["soyler", ...(q.neg ? [] : ["delt"])] : q.how === "med" ? ["linjef", "soyler"] : ["soyler", "linjef"];
  if (q.how === "med") return ["prikkf", "stolpef"];
  if (q.by) return ["stolpef", ...(q.neg ? [] : ["delt", "rute"])];
  return q.neg || q.g < 2 || q.g > 6 ? ["stolpef"] : q.g <= 4 ? ["kakef", "stolpef"] : ["stolpef", "kakef"];
}
/* A scale by tens is needed when a few numbers are so large that the rest would lie on top of each other. Numbers below zero have none. */
function steep(V) {
  const L = sortN(V.filter((v) => v > 0));
  return L.length > 7 && !V.some((v) => v < 0) && L.at(-1) > 60 * qtl(L, 0.5);
}
