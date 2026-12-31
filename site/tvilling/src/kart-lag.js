// Everything that can be laid on the map, in one list: key, name, source, what it says, and the series that goes with it.
const OVER = [
  [
    "Olje, gass og strøm",
    [
      [
        "oil",
        "Olje og gass",
        ["Sokkeldirektoratet", "https://factpages.sodir.no/"],
        () => "Sirklene er det som er igjen i feltene.",
        ["oil"],
      ],
      [
        "hydro",
        "Vannkraftverk",
        NVE,
        (L) =>
          nf(L.length) + " kraftverk med " + nf(L.reduce((n, o) => n + o.v, 0) / 1000) + " GW til sammen. Størrelsen er hva de kan yte.",
        ["water"],
      ],
      [
        "wind",
        "Vindkraftverk",
        ["NVE", "https://www.nve.no/energi/energisystem/vindkraft/"],
        (L) => nf(L.filter((o) => !o.plan).length) + " kraftverk, og " + nf(L.filter((o) => o.plan).length) + " under bygging.",
        ["wind"],
      ],
      [
        "grid",
        "Strømnettet",
        ["NVE. Kraftutveksling: Statnett", "https://www.statnett.no/for-aktorer-i-kraftbransjen/tall-og-data-fra-kraftsystemet/"],
        () => "De største linjene og sjøkablene. Trykk på en linje for å se spenningen.",
        ["prod", "use", "hus", "ind", "pet"],
      ],
      [
        "zone",
        "Overskudd og underskudd av strøm",
        ["SSB, tabell 14091, 14092 og 14093. Områdene: NVE", "https://www.ssb.no/statbank/table/14093"],
        () =>
          "Hva hvert område laget og brukte " +
          (zTo() ? "i de tolv månedene til og med " + zTo() : "de siste tolv månedene SSB har tall for") +
          ". Blått lager mer enn det bruker. Oransje bruker mer. Strøm som går tapt i nettet, er ikke trukket fra" +
          (LAG.zone?.loss ? ". I hele landet var det " + nf(LAG.zone.loss, 1) + " TWh" : "") +
          ".",
        [],
      ],
    ],
  ],
  [
    "Fisk og hav",
    [
      ["farm", "Fiskeoppdrett", FD, (L) => nf(L.length) + " steder. Grensene viser produksjonsområdene med trafikklys.", ["farm"]],
      ["fish", "Fiskeplasser", FD, (L) => nf(L.length) + " plasser langs kysten, slik fiskerne har tegnet dem inn.", []],
      [
        "gear",
        "Der det fiskes",
        ["Fiskeridirektoratet og BarentsWatch", "https://portal.fiskeridir.no/portal/apps/sites/#/yggdrasil"],
        (L) => nf(LAG.gear.total) + " meldinger om garn, line og andre redskap som står i sjøen. Trål er ikke med.",
        [],
      ],
      ["spawn", "Gyteområder", FD, (L) => nf(L.length) + " områder der fisken gyter. Trykk på et område for å se art og måneder.", []],
    ],
  ],
  [
    "Mineraler",
    [
      [
        "dep",
        "Kjente forekomster",
        ["NGU, datasettet i Geonorge", "https://kartkatalog.geonorge.no/metadata/5a887d78-07ef-44c6-8941-cb8017c6328c"],
        (L) => nf(L.length) + " forekomster. Størrelsen er hvor viktig NGU mener de er. Trykk for å se hva det er.",
        [],
      ],
      [
        "min",
        "Funn av kritiske mineraler",
        ["NGU, datasettet i Geonorge", "https://kartkatalog.geonorge.no/metadata/5a887d78-07ef-44c6-8941-cb8017c6328c"],
        (L) =>
          nf(L.length) +
          " funn NGU har registrert. Hovedråstoffet er et av dem NGU har med i kartet sitt over kritiske mineraler. NGU har med kvarts og kvartsitt til silisium. Her er all kvarts og kvartsitt med, for kilden sier ikke hva som er til silisium. Et funn er ikke det samme som en gruve.",
        [],
      ],
      [
        "right",
        "Rett til å lete eller ta ut",
        ["Direktoratet for mineralforvaltning, via Geonorge", "https://dirmin.no/"],
        (L) => nf(L.length) + " områder. Hvem som har retten, er ikke med her.",
        [],
      ],
    ],
  ],
  [
    "Fare",
    [
      ["flood", "Flom", ["NVE", "https://www.nve.no"], null, []],
      ["slide", "Skred", ["NVE", "https://www.nve.no"], null, []],
      ["clay", "Kvikkleire", ["NVE", "https://www.nve.no"], null, []],
      ["surge", "Stormflo", ["Kartverket", "https://www.kartverket.no"], null, []],
    ],
  ],
];
const NOLAG = new Set(), // the layers that did not come
  LAG = {},
  ov = (k) => OVER.flatMap((g) => g[1]).find((l) => l[0] === k),
  sets = (o) => ({
    layers: new Set(["flood", "slide", "clay", "surge"].filter((k) => o.has(k))),
    haz: ["flood", "slide", "clay", "surge"].some((k) => o.has(k)),
    oil: o.has("oil"),
  });
let REF = null,
  osel = null;
const LIGHT = { grønn: "guide", gul: "form", rød: "gas" };
async function getLag(k) {
  if (KR[k]) {
    const c = mapCode();
    if (c) kretsOf(c.slice(0, 2));
    return;
  }
  if (LAG[k] || k === "oil" || ["flood", "slide", "clay", "surge"].includes(k)) return;
  LAG[k] = { L: [], wait: 1 };
  NOLAG.delete(k);
  try {
    const get = (f) => askFile("lag-" + f + ".json"),
      raw = await get(k),
      dot = (o, q) => ({ k, x: q[1], y: q[2], name: q[0], ...o }),
      shape = (R, o) => ({ k, p: area(R), b: span2(R), ...o });
    let L = [],
      extra = null;
    if (k === "kabel") {
      L = kLoad(raw);
      LAG[k] = { ...LAG[k], L, wait: 0 };
      lagInfo();
      wake();
      return;
    }
    if (PT[k]) L = raw.map((q) => PT[k](q, dot));
    if (k === "hydro")
      L = raw.map((q) =>
        dot(
          {
            v: q[3],
            r: Math.sqrt(q[3]) * 0.62,
            facts: [
              ["Kommune", q[5]],
              ["Kan yte", nf(q[3], 1) + " MW"],
              ["I drift siden", q[4] ? String(q[4]) : "Ikke oppgitt"],
            ],
            link: "https://www.nve.no/energi/energisystem/vannkraft/vannkraftverk/?id=" + q[6],
          },
          q,
        ),
      );
    if (k === "wind")
      L = raw.map((q) =>
        dot(
          {
            v: q[3],
            plan: q[8],
            r: Math.sqrt(q[3]) * 0.62,
            facts: [
              ["Kommune", q[7]],
              ["Status", q[8] ? "Under bygging" : "I drift"],
              ["Kan yte", nf(q[3], 1) + " MW"],
              ["Vindmøller", q[5] ? nf(q[5]) : "Ikke oppgitt"],
              ["Venter å gi i et vanlig år", q[4] ? nf(q[4]) + " GWh" : "Ikke oppgitt"],
              ["I drift siden", q[6] ? String(q[6]) : "–"],
            ],
          },
          q,
        ),
      );
    if (k === "farm") {
      L = raw.map((q) =>
        dot(
          {
            v: q[4] === "tonn" ? q[3] : 0,
            r: q[4] === "tonn" ? Math.sqrt(q[3]) * 0.085 : 2,
            facts: [
              ["Kommune", q[8]],
              ["Arter", q[5] || "Ikke oppgitt"],
              ["Slags anlegg", q[6] || "Ikke oppgitt"],
              ["Hvor", q[7] ? "I sjøen" : "På land"],
              ["Lov til å ha", q[3] ? nf(q[3]) + " " + q[4] : "Ikke oppgitt"],
              ["Godkjent", q[10] ? String(q[10]) : "Ikke oppgitt"],
            ],
            link: "https://sikker.fiskeridir.no/akvakulturregisteret/web/sites/" + q[9],
          },
          q,
        ),
      );
      extra = (await get("area")).map((q) => ({ name: q[1], c: LIGHT[q[2]], p: area(q[3]) }));
    }
    if (k === "min") L = raw.map((q) => dot({ v: 0, r: 2.6, facts: [["Funn av", q[0]]] }, q));
    if (k === "fish") L = raw.map((q) => shape(q[2], { name: q[0] || "Fiskeplass", facts: [["Fisk", q[1] || "Ikke oppgitt"]] }));
    if (k === "spawn")
      L = raw.map((q) =>
        shape(q[2], {
          name: q[0] || "Gyteområde",
          sp: q[1],
          facts: q[1].length
            ? q[1].map(([a, f, t]) => [a, f < 0 || t < 0 ? "måned ikke oppgitt" : M[f] + " til " + M[t]])
            : [["Fisk", "Ikke oppgitt"]],
        }),
      );
    if (k === "right")
      L = raw.map((q) =>
        shape(q[3], {
          name: "Rett til " + (q[0] ? q[0].replace(/,/g, ", ").toLowerCase().replace("ree", "sjeldne jordarter") : "mineraler"),
          facts: [
            ["Mineraler", q[0] ? q[0].replace(/,/g, ", ") : "Ikke oppgitt"],
            ["Gitt i", q[2] || "Ikke oppgitt"],
          ],
        }),
      );
    if (k === "dep")
      L = raw.map((q) =>
        dot(
          {
            v: 0,
            imp: q[4],
            c: ["met", "imi", "nat"][q[3]],
            r: [3.2, 3.6, 4.8, 6.2, 8][q[4]],
            facts: [
              ["Slags", ["Metall", "Industrimineral", "Naturstein"][q[3]]],
              ["Hva", q[5]],
              ["Betydning, sier NGU", q[6]],
              ["Virksomhet, nå eller før", q[7] || "Ikke oppgitt"],
            ],
          },
          q,
        ),
      );
    if (k === "gear") {
      const h = raw.s / 2;
      L = raw.c.map((q) => {
        const [x, y] = q,
          p = new Path2D();
        p.rect(x - h, y - h, 2 * h, 2 * h);
        return {
          k,
          p,
          b: [x - h, y - h, x + h, y + h],
          sq: [x, y, h],
          n: q[2].reduce((n, g) => n + g[1], 0),
          mon: q[3],
          name: "Fiske i denne ruten",
          facts: q[2].map(([a, b]) => [a, nf(b) + " meldinger"]),
        };
      });
    }
    if (k === "zone")
      L = (raw.area || raw).map((q) =>
        shape(q[4], {
          name: q[0],
          net: q[1] - q[2],
          facts: [
            ["Laget", nf(q[1], 1) + " TWh"],
            ["Brukt", nf(q[2], 1) + " TWh"],
            [q[1] > q[2] ? "Laget mer enn brukt" : "Brukt mer enn laget", nf(Math.abs(q[1] - q[2]), 1) + " TWh"],
            raw.to ? ["Tolv måneder til og med", zTo(raw.to)] : null,
            ["Tap i nettet", "Ikke med. SSB har bare tall for hele landet" + (raw.loss ? ": " + nf(raw.loss, 1) + " TWh" : "")],
            ...q[3].map(([a, b]) => [
              a === "Tertiærnæringer"
                ? "Brukt i tjenester"
                : a === "Husholdninger"
                  ? "Brukt i hjemmene"
                  : a === "Kraftintensiv industri"
                    ? "Brukt i tung industri"
                    : "Brukt i gruver, olje og gass",
              b == null ? "SSB kan ikke oppgi det" : nf(b, 1) + " TWh",
            ]),
          ].filter(Boolean),
        }),
      );
    if (k === "grid")
      L = raw.map((q) => {
        const p = new Path2D();
        q[1].forEach((l) => ring(p, l));
        return { k, p, kv: q[0] || 0, sea: q[2], name: "", q2: q[1].map(kDelta) };
      });
    LAG[k] = {
      L,
      total: raw.total,
      ...(k === "zone" ? { to: raw.to, loss: raw.loss } : {}),
      extra,
      all: L[0]?.p && k !== "gear" && k !== "zone" ? L.reduce((a, o) => (a.addPath(o.p), a), new Path2D()) : null,
    };
  } catch {
    delete LAG[k]; // asked for again the next time it is chosen
    NOLAG.add(k);
  }
  lagInfo();
  wake();
}
async function getRef() {
  if (REF) return;
  REF = {};
  try {
    REF = await askFile("lag-ref.json");
  } catch {}
  lagInfo();
}
// A series drawn small: what has been is a full line, what is expected is dashed.
function curve(x) {
  const n = "http://www.w3.org/2000/svg",
    W = 270,
    H = 44,
    m = Math.max(...x.v.filter((v) => v != null)),
    X = (i) => 2 + (i / (x.v.length - 1)) * (W - 8),
    Y = (v) => H - 4 - (v / m) * (H - 10),
    e = (t, a) => {
      const q = document.createElementNS(n, t);
      for (const k in a) q.setAttribute(k, a[k]);
      return q;
    },
    cut = x.last - x.y,
    ln = (a, b) => {
      let d = "",
        on = 0;
      for (let i = a; i <= b; i++)
        if (x.v[i] != null) {
          d += (on ? "L" : "M") + X(i).toFixed(1) + " " + Y(x.v[i]).toFixed(1);
          on = 1;
        }
      return d;
    },
    v = e("svg", { width: W, height: H, viewBox: `0 0 ${W} ${H}`, "aria-hidden": "true" });
  v.append(e("path", { d: ln(0, cut), fill: "none", stroke: "var(--accent)", "stroke-width": 2 }));
  if (cut < x.v.length - 1)
    v.append(
      e("path", { d: ln(cut, x.v.length - 1), fill: "none", stroke: "var(--accent)", "stroke-width": 2, "stroke-dasharray": "4 3" }),
    );
  v.append(e("circle", { cx: X(cut), cy: Y(x.v[cut]), r: 3.4, fill: "var(--accent)" }));
  return v;
}
const tale = (x) =>
  x.name +
  ": " +
  nf(x.v[x.last - x.y], x.v[x.last - x.y] < 20 ? 1 : 0) +
  " " +
  x.unit +
  " i " +
  x.last +
  (x.last - x.y < x.v.length - 1 ? ", ventet " + nf(x.v.at(-1)) + " i " + (x.y + x.v.length - 1) : "") +
  ".";
// The day a layer was read: the hazard map has its own, the others came with the pack of outside sources.
const HAZ4 = ["flood", "slide", "clay", "surge"],
  dayRead = (d) => (d ? "Lest " + say(num(d)) + "." : "Vi mangler dato for når det ble lest."),
  // The day a source says its own file is from, when it says one
  lagEd = (d) => (d ? "Utgaven er fra " + say(num(d)) + ". " : ""),
  lagRead = (k) =>
    lagEd(ABOUT?.outside_editions?.["lag-" + k + ".json"]) +
    dayRead(HAZ4.includes(k) ? MAP?.read : ABOUT?.outside_files?.["lag-" + k + ".json"] || ABOUT?.outside_read_on);
/* The file each layer is drawn from. A layer whose file this build lacks is left out of the menu, and is back by itself when the file is. */
const lagFile = (k) =>
    HAZ4.includes(k) ? "../data/farekart/*.json" : k === "oil" ? "oil.json" : KR[k] ? "krets-*.json" : "lag-" + k + ".json",
  dropLags = () => {
    const lacks = new Set((ABOUT?.missing || []).map((m) => m.file)),
      stays = (k) => !lacks.has(lagFile(k));
    for (const g of OVER) g[1] = g[1].filter((l) => stays(l[0]));
    OVER.splice(0, OVER.length, ...OVER.filter((g) => g[1].length)); // no heading over nothing
    lagOrder.splice(0, lagOrder.length, ...lagOrder.filter(stays));
    MQ.splice(0, MQ.length, ...MQ.filter((q) => stays(q[0])));
  };
function lagInfo() {
  for (const [, L] of OVER)
    for (const [k, , src0, say, refs] of L) {
      const src = (k === "kabel" && LAG.kabel?.by) || src0; // the cables have two sources, and the file says which one it is from
      const b = $("inf-" + k);
      if (!b) continue;
      b.hidden = !S.over.has(k);
      if (b.hidden) continue;
      const D = k === "oil" || KR[k] ? { L: [] } : LAG[k]; // these two have files of their own, and say what they show without them
      b.replaceChildren(
        ...[
          say
            ? D && !D.wait
              ? say(D.L) + " "
              : NOLAG.has(k)
                ? "Dette laget kom ikke fram. Slå det av og på for å prøve igjen. "
                : "Henter … "
            : null,
          ...refs
            .filter((q) => REF?.[q])
            .flatMap((q) => [
              el("div", { style: "margin-top:6px" }, tale(REF[q])),
              curve(REF[q]),
              refs.at(-1) === q ? el("div", {}, "Tallene: ", out(REF[q].src[1], REF[q].src[0])) : null,
            ]),
          ["oil", "wind", "farm"].includes(k) ? BUD() : null,
          el("div", {}, "Kartet: ", out(src[1], src[0]), ". ", lagRead(k)),
        ].filter(Boolean),
      );
    }
  const n = S.over.size;
  $("lagb").textContent = "Kartet" + (n ? " (" + n + ")" : "");
}
function lagMenu() {
  $("lags").replaceChildren(
    ...OVER.flatMap(([g, L]) => [
      el("h3", {}, g),
      g === "Fisk og hav"
        ? el(
            "label",
            { class: "mon", for: "mon" },
            "Måned for fiske og gyting",
            el(
              "select",
              {
                class: "f",
                id: "mon",
                onchange: (e) => {
                  S.mon = e.target.value;
                  if (osel?.mon) detail();
                  keep();
                  wake();
                },
              },
              el("option", { value: "" }, "Hele året"),
              M.map((w, i) => el("option", { value: i, selected: S.mon === String(i) ? "" : null }, w)),
            ),
          )
        : null,
      ...L.flatMap(([k, w]) => [
        el(
          "label",
          { style: "--c:var(--" + k + ")" },
          el("input", {
            type: "checkbox",
            checked: S.over.has(k) ? "" : null,
            onchange: (e) => {
              overOn(k, e.target.checked);
            },
          }),
          w,
          el("i"),
        ),
        el("div", { class: "inf", id: "inf-" + k, hidden: "" }),
      ]),
    ]).filter(Boolean),
  );
  lagInfo();
}
function lagLoad() {
  if (!S.over.size) return;
  getRef();
  if (S.oil) getOil();
  S.over.forEach(getLag);
}
const MON = () => (S.mon === "" ? null : +S.mon),
  inMon = (f, t, m) => (f < 0 || t < 0 ? false : f <= t ? m >= f && m <= t : m >= f || m <= t),
  lagOrder = ["zone", "gear", "right", "fish", "spawn", "grid", "min", "dep", "farm", "wind", "hydro"];
// Where the name of a price area stands. East and west grow away from each other, or their figures meet on a map of the whole country.
const ZAT = {
  "Sørøst-Norge": [235000, 6745000, "left"],
  "Sørvest-Norge": [60000, 6560000, "center"],
  "Midt-Norge": [250000, 7010000, "center"],
  "Nord-Norge": [560000, 7560000, "center"],
  "Vest-Norge": [120000, 6830000, "right"],
};
// The last of the twelve months the areas are counted for, in words
const zTo = (m = LAG.zone?.to) => (m ? M[+m.slice(5) - 1] + " " + m.slice(0, 4) : "");
function lagPaint(c, rect, key, s, taken) {
  const names = [],
    X = (x) => c.x + c.k * x,
    Y = (y) => c.y - c.k * y,
    on = lagOrder.filter((k) => S.over.has(k) && LAG[k] && !LAG[k].wait);
  for (const k in KR) if (S.over.has(k)) krPaint(c, rect, k);
  kabMoves = false;
  for (const k of on) {
    const D = LAG[k];
    if (KR[k]) continue;
    if (k === "kabel") {
      if (D.links) drawKabel(c, rect, performance.now(), taken);
      continue;
    }
    if (k === "gear") {
      const m = MON(),
        v = (o) => (m == null ? o.n : o.mon[m]),
        mx = Math.max(...D.L.map(v), 1);
      g.setTransform(DPR * c.k, 0, 0, -DPR * c.k, DPR * c.x, DPR * c.y);
      g.fillStyle = C.gear;
      for (const o of D.L) {
        const n = v(o);
        if (!n) continue;
        g.globalAlpha = 0.08 + 0.77 * Math.sqrt(n / mx);
        g.fill(o.p);
      }
      g.globalAlpha = 1;
      g.setTransform(DPR, 0, 0, DPR, 0, 0);
      continue;
    }
    if (k === "zone") {
      g.setTransform(DPR * c.k, 0, 0, -DPR * c.k, DPR * c.x, DPR * c.y);
      for (const o of D.L) {
        g.fillStyle = o.net > 0 ? C.accent : C.svc;
        g.globalAlpha = 0.2 + Math.min(0.35, Math.abs(o.net) / 45);
        g.fill(o.p, "evenodd");
        g.globalAlpha = 1;
        g.strokeStyle = C.ink;
        g.lineWidth = 1.6 / c.k;
        g.stroke(o.p);
      }
      g.setTransform(DPR, 0, 0, DPR, 0, 0);
      for (const o of D.L) {
        const a = ZAT[o.name],
          x = X(a[0]),
          y = Y(a[1]);
        if (x < rect[0] || x > rect[0] + rect[2]) continue;
        const w = (o.net > 0 ? "+" : "−") + nf(Math.abs(o.net), 1) + " TWh",
          al = a[2];
        taken.push([x + (al === "left" ? 50 : al === "right" ? -50 : 0), y, w.length * 4.5, 22]);
        names.push(() => {
          write(o.name, x, y - 6, { al, z: 13, b: 1 });
          write(w, x, y + 12, { al, z: 14, b: 1 });
        });
      }
      continue;
    }
    if (k === "spawn" && MON() != null) {
      const m = MON();
      g.setTransform(DPR * c.k, 0, 0, -DPR * c.k, DPR * c.x, DPR * c.y);
      g.fillStyle = g.strokeStyle = C.spawn;
      g.lineWidth = (s > 3 ? 1.2 : 0.6) / c.k;
      g.beginPath();
      for (const o of D.L)
        if (o.sp.some((a) => inMon(a[1], a[2], m))) {
          g.globalAlpha = 0.55;
          g.fill(o.p, "evenodd");
          g.globalAlpha = 0.9;
          g.stroke(o.p);
        }
      g.globalAlpha = 1;
      g.setTransform(DPR, 0, 0, DPR, 0, 0);
      continue;
    }
    if (D.all || D.extra)
      layer("lag-" + k + key, c, rect, (q, s, px) => {
        q.strokeStyle = q.fillStyle = C[k];
        if (k === "grid")
          for (const o of D.L) {
            q.setLineDash(o.sea ? [px(6), px(3)] : []);
            q.globalAlpha = o.kv >= 300 ? 0.95 : 0.6;
            q.lineWidth = px(o.kv >= 300 ? (s > 2 ? 2.6 : 1.7) : s > 2 ? 1.5 : 0.8);
            q.stroke(o.p);
          }
        else if (D.all) {
          q.globalAlpha = k === "right" ? 0.4 : 0.5;
          q.fill(D.all, "evenodd");
          q.globalAlpha = 0.9;
          q.lineWidth = px(s > 3 ? 1.2 : 0.5);
          q.stroke(D.all);
        }
        for (const o of D.extra || []) {
          q.strokeStyle = q.fillStyle = C[o.c];
          q.globalAlpha = 0.13;
          q.fill(o.p, "evenodd");
          q.globalAlpha = 0.9;
          q.lineWidth = px(1.4);
          q.stroke(o.p);
        }
        q.globalAlpha = 1;
      });
    g.setTransform(DPR, 0, 0, DPR, 0, 0);
    if (D.L[0]?.x == null) continue;
    const f = PT[k] ? clamp(0.28 + s * 0.11, 0.4, 2.4) : clamp(0.55 + s * 0.32, 0.6, 2.6);
    g.beginPath();
    const big = [];
    const kinds = k === "dep" ? ["nat", "imi", "met"] : [k];
    for (const kc of kinds) {
      g.beginPath();
      for (const o of D.L) {
        if (o.c && o.c !== kc) continue;
        const x = X(o.x),
          y = Y(o.y);
        if (x < rect[0] - 9 || x > rect[0] + rect[2] + 9 || y < rect[1] - 9 || y > rect[1] + rect[3] + 9) continue;
        o.q = clamp(o.r * f, 1.5, 22);
        g.moveTo(x + o.q, y);
        g.arc(x, y, o.q, 0, 7);
        if (s > 2.6 || (k === "dep" && s > 1.3 && o.imp > 2)) big.push(o);
      }
      g.fillStyle = C[kc];
      g.globalAlpha = k === "min" || k === "dep" ? 0.8 : 0.62;
      g.fill();
      g.globalAlpha = 1;
      if (s > 1.2 || k === "dep") {
        g.strokeStyle = C.panel;
        g.lineWidth = 0.8;
        g.stroke();
      }
    }
    for (const o of big.sort((a, b) => b.v - a.v).slice(0, 70)) {
      const x = X(o.x),
        y = Y(o.y) + o.q + 13;
      if (free(taken, x, y - 4, o.name.length * 3.5 + 4, 8)) write(o.name, x, y, { al: "center", z: 12 });
    }
  }
  if (A.id === "min" && checked.size)
    for (const z of A.rows)
      if (z.pt && checked.has(z.id)) {
        g.setTransform(DPR, 0, 0, DPR, 0, 0);
        g.strokeStyle = C.accent;
        g.lineWidth = 2.6;
        g.beginPath();
        g.arc(X(z.pt[1]), Y(z.pt[2]), 9, 0, 7);
        g.stroke();
      }
  g.setTransform(DPR, 0, 0, DPR, 0, 0);
  names.forEach((f) => f()); // over the lines and dots of the other layers, or the figures cannot be read
  if (osel && osel.x != null && S.over.has(osel.k)) {
    g.setTransform(DPR, 0, 0, DPR, 0, 0);
    g.strokeStyle = C.ink;
    g.lineWidth = 2.4;
    g.beginPath();
    g.arc(X(osel.x), Y(osel.y), (osel.q || 4) + 4, 0, 7);
    g.stroke();
  } else if (osel?.p && S.over.has(osel.k)) {
    g.setTransform(DPR * c.k, 0, 0, -DPR * c.k, DPR * c.x, DPR * c.y);
    g.strokeStyle = C.ink;
    g.lineWidth = 2.4 / c.k;
    g.stroke(osel.p);
    g.setTransform(DPR, 0, 0, DPR, 0, 0);
  }
}
function lagHit(c, x, y) {
  const mx = (x - c.x) / c.k,
    my = (c.y - y) / c.k;
  for (const k of [...lagOrder].reverse()) {
    if (k === "zone" && A.measures && c.k * 1000 > 1.6) continue;
    if (!S.over.has(k) || !LAG[k] || LAG[k].wait || k === "grid") continue;
    let m = null,
      d = 1e9;
    for (const o of LAG[k].L)
      if (o.x != null) {
        const q = Math.hypot(o.x - mx, o.y - my) * c.k - (o.q || 2);
        if (q < d) {
          d = q;
          m = o;
        }
      } else if (
        (c.k * 1000 > 1.6 || KR[k] || k === "gear" || k === "zone") &&
        mx >= o.b[0] &&
        mx <= o.b[2] &&
        my >= o.b[1] &&
        my <= o.b[3]
      ) {
        g.setTransform(1, 0, 0, 1, 0, 0);
        if (g.isPointInPath(o.p, mx, my, "evenodd")) return o;
      }
    if (m && d < 4) return m;
  }
  return gridAt(c, x, y);
}
function oilOf(r) {
  return {
    k: "oil",
    name: r.name,
    p: MAP.s[r.id].p,
    facts: OS.facts(r),
    link: r.links[1],
    series: {
      name: "Produksjon",
      unit: "mill. Sm³",
      y: OS.whole.from,
      last: OS.whole.to,
      v: years2(OS.whole.from, OS.whole.to).map((y) => r.prod[y]?.[4] ?? 0),
    },
  };
}
function months(v) {
  const n = "http://www.w3.org/2000/svg",
    mx = Math.max(...v, 1),
    e = (t, a, w) => {
      const q = document.createElementNS(n, t);
      for (const k in a) q.setAttribute(k, a[k]);
      if (w) q.textContent = w;
      return q;
    },
    g = e("svg", {
      width: 276,
      height: 86,
      viewBox: "0 0 276 86",
      role: "img",
      "aria-label": v.map((x, i) => M[i] + ": " + nf(x)).join(", "),
    });
  v.forEach((x, i) => {
    const h = (x / mx) * 60;
    g.append(
      e("rect", { x: i * 23 + 2, y: 64 - h, width: 18, height: Math.max(h, 1), fill: MON() === i ? "var(--svc)" : "var(--accent)" }),
      e("text", { x: i * 23 + 11, y: 80, "text-anchor": "middle", "font-size": 12, fill: "var(--soft)" }, M[i].slice(0, 1).toUpperCase()),
    );
  });
  return g;
}
function lagBody(o) {
  if (o.kab) return kBody(o.kab);
  if (o.k === "qol") return lkSide(o).filter(Boolean);
  if (o.k === "folk")
    return [
      el("h2", {}, o.name),
      el("p", { class: "soft" }, o.sub),
      el(
        "ul",
        {},
        o.facts.map(([a, b]) => el("li", {}, el("span", { class: "soft" }, a + ": "), b)),
      ),
      el(
        "p",
        { class: "soft" },
        "Vi regner med at hver alder bruker tjenestene slik hele landet gjør i dag, og at én koster det samme som i dag. Det er en antakelse, ikke en måling.",
      ),
      el(
        "div",
        { class: "acts" },
        [...new Map(o.src.map((x) => [x[1], x])).values()].map((x) => out(x[1], x[0])),
      ),
    ];
  const src = ov(o.k)[2];
  return [
    el("h2", {}, o.name),
    el("p", { class: "soft" }, ov(o.k)[1]),
    el(
      "ul",
      {},
      o.facts.map(([a, b]) => el("li", {}, el("span", { class: "soft" }, a + ": "), b)),
    ),
    ...(o.mon ? [el("h3", {}, "Når på året"), months(o.mon)] : []),
    ...(o.series && Math.max(...o.series.v) > 0 ? [el("h3", {}, "Produksjon år for år"), curve(o.series)] : []),
    el("p", { class: "soft" }, lagRead(o.k)),
    el("div", { class: "acts" }, out(o.link || src[1], src[0])),
  ];
}
function pickLag(o) {
  if (A.id === "min") {
    const z = A.rows.find(
      (z) => (z.pt && o.x != null && z.pt[0] === o.k && z.pt[1] === o.x && z.pt[2] === o.y) || (z.krets && o.q?.[1] === z.krets),
    );
    if (z) {
      sel = null;
      choose(z);
      return;
    }
    sel = null;
  }
  const r = o.oil ? oilOf(o.oil) : o;
  osel = osel && osel.name === r.name && osel.x === r.x ? null : r;
  $("app").classList.toggle("nodet", !osel && !sel);
  $("app").classList.toggle("det", !!osel || !!sel);
  detail();
  wake();
}
const LAYERS = [
  ["flood", "Flom"],
  ["slide", "Skred"],
  ["clay", "Kvikkleire"],
  ["surge", "Stormflo"],
];
