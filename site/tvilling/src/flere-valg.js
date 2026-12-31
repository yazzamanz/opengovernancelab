/* A line in the font that is set, cut with dots where it is too wide or where more should have come */
const cutTo = (s, w, more) => {
  if (!more && g.measureText(s).width <= w) return s;
  while (s.length > 1 && g.measureText(s + "…").width > w) s = s.slice(0, -1);
  return s.trimEnd() + "…";
};
/* The part of a tile that is changed in the period: s is how much of it, sw what is written in it. It is told by its place, its edge and its words, and not by being light or dark:
   that turns round with the theme (issue #1318). */
const changedPart = (L, all) => ({ s: L.length / all.length, sw: L.length ? nf(L.length) + " endret" : "" });
function drawTree() {
  const one = new Set(vis.filter((r) => moneyOnly() || !r.side).map((r) => r.kind)).size === 1,
    mo = moneyOnly(),
    all2 = mo ? vis : vis.filter((r) => !r.side),
    money = all2.length && all2.every((r) => A.tree && A.tree(r)),
    L0 = () => {
      const m = new Map();
      all2.forEach((r) => (m.get(r.kind) || m.set(r.kind, []).get(r.kind)).push(r));
      return [...m].map(([k, v]) => ({
        r: { id: "k" + k, name: A.kinds[k][0], tile: k, ghost: 1 },
        v: v.length,
        c: A.kinds[k][1],
        w: nf(v.length),
        ...changedPart(A.notime || A.yearly ? [] : v.filter((r) => !r.still && lit(r)), v),
      }));
    },
    cut = [...vis].sort((a, b) => (A.alt ? (b.tv || 0) - (a.tv || 0) : b.size - a.size)).slice(0, 70),
    L = (
      money
        ? vis
            .map((r) => ({ r, t: A.tree(r) }))
            .filter((o) => o.t[1] > 0)
            .map((o) => ({ ...o, v: o.t[1] }))
        : one && A.alt
          ? cut.map((r) => ({ r, v: Math.max(1, r.tv || 0), c: r.color, w: r.tw || "" }))
          : one
            ? cut.map((r) => ({
                r,
                v: Math.max(1, r.size),
                c: r.color,
                w: r.size
                  ? nf(r.size) +
                    (r.sol || r.base2 ? (r.size === 1 ? " tjeneste" : " tjenester") : r.level ? " innbyggere" : " bygger på den")
                  : "",
              }))
            : L0()
    ).sort((a, b) => b.v - a.v);
  $("say").replaceChildren(
    el(
      "b",
      {},
      money
        ? mo
          ? "Statens penger, " + A.yr(S.t)
          : A.dept
            ? bY("Budsjettet for {Y}")
            : A.id === "lover"
              ? bY("Pengene bak lovene i {Y}")
              : bY("Budsjettene for {Y}")
        : one
          ? A.kinds[vis[0].kind][0] + (vis.length > 70 ? ": de 70 største" : "")
          : "Hva utvalget består av",
    ),
    money
      ? mo
        ? "Venstre: inn. Høyre: ut. Fargen er endringen fra året før."
        : bY("Flaten er kroner i {Y}. Fargen er endringen fra {Y-1}.")
      : one
        ? A.alt
          ? ALTW()
          : vis[0].level
            ? "Flaten er innbyggere."
            : !A.notime && !A.yearly && vis.some((r) => !r.still)
              ? "Flaten er hvor mye som henger på den. De sterke er endret i perioden."
              : "Flaten er hvor mye som henger på den."
        : A.notime || A.yearly
          ? "Flaten er antall. Trykk på en for å gå inn i den."
          : "Flaten er antall. Delen under streken er endret så langt i perioden. Trykk for å gå inn.",
  );
  if (!L.length) {
    write(vis.length ? "Ingen kroner å vise i utvalget." : "Ingen rader passer med valgene.", W / 2, H / 2, { al: "center", soft: 1 });
    return;
  }
  const top = 64;
  for (const b of mo
    ? [
        ...squares(
          L.filter((o) => o.r.side === "in"),
          10,
          top,
          W / 2 - 16,
          H - top - 10,
        ),
        ...squares(
          L.filter((o) => o.r.side === "out"),
          W / 2 + 6,
          top,
          W / 2 - 16,
          H - top - 10,
        ),
      ]
    : squares(L, 10, top, W - 20, H - top - 10)) {
    const { r, t } = b.o,
      p = t ? growth(t[0], t[1]) : 0,
      k = r.id,
      x = toward(k + "x", b.x),
      y = toward(k + "y", b.y),
      w = toward(k + "w", b.w),
      h = toward(k + "h", b.h),
      c = !t ? C[b.o.c] || C.mute : !t[0] ? C.guide : Math.abs(p) < 2 ? C.mute : p > 0 ? C.accent : C.svc;
    g.fillStyle = c;
    g.globalAlpha =
      hot === r || hot?.id === r.id || sel === r
        ? 0.6
        : !t && !b.o.s && !r.still && r.tile == null && !A.notime && !A.yearly
          ? lit(r)
            ? 0.3
            : 0.1
          : t
            ? 0.2 + Math.min(0.3, Math.abs(p) / 60)
            : 0.32;
    {
      const al = g.globalAlpha,
        q = g.createLinearGradient(0, y, 0, y + h);
      q.addColorStop(0, c);
      q.addColorStop(1, c.replace("rgb(", "rgba(").replace(")", ", .55)"));
      g.fillStyle = q;
      g.beginPath();
      g.roundRect(x + 2, y + 2, Math.max(1, w - 4), Math.max(1, h - 4), Math.max(0, Math.min(8, w / 5, h / 5)));
      g.globalAlpha = Math.min(1, al * 1.25);
      g.fill();
      g.globalAlpha = Math.min(1, al + 0.3);
      g.strokeStyle = c;
      g.lineWidth = 1;
      g.stroke();
      g.globalAlpha = 1;
    }
    if (b.o.s) {
      const hh = (h - 4) * b.o.s;
      g.fillStyle = rgba(c, 0.5);
      g.beginPath();
      g.roundRect(x + 2, y + h - 2 - hh, w - 4, hh, Math.min(8, hh / 2));
      g.fill();
    }
    const edge = (from) => {
      if (!b.o.s) return;
      const ly = y + h - 2 - (h - 4) * b.o.s;
      g.strokeStyle = C.ink;
      g.lineWidth = 1.5;
      g.beginPath();
      g.moveTo(from, ly);
      g.lineTo(x + w - 2, ly);
      g.stroke();
    };
    if (sel === r) {
      g.strokeStyle = C.ink;
      g.lineWidth = 2;
      g.strokeRect(x + 1.5, y + 1.5, w - 3, h - 3);
    }
    hitsX.push([x, y, w, h, r]);
    if (w < 56 || h < 30) {
      edge(x + 2);
      continue;
    }
    g.save();
    g.beginPath();
    g.rect(x, y, w - 4, h);
    g.clip();
    const big = w > 170 && h > 90,
      z = big ? 14 : 12,
      all = lines2(w < 230 ? r.name.replace(/departementet$/, "") : r.name, w - 14, "600 " + z + "px system-ui,sans-serif"),
      N = all.slice(0, Math.max(1, Math.floor((h - 24) / (z + 3))));
    N.forEach((q, i) => {
      g.fillStyle = C.ink;
      g.font = "600 " + z + "px system-ui,sans-serif";
      g.textAlign = "left";
      g.fillText(cutTo(q, w - 14, i === N.length - 1 && all.length > N.length), x + 8, y + z + 6 + i * (z + 3));
    });
    const yy = y + z + 6 + N.length * (z + 3);
    if (yy < y + h - 3) {
      g.font = (big ? 13 : 12) + "px system-ui,sans-serif";
      g.fillStyle = C.ink;
      const said = t ? bn2(t[1]) + (w > 130 ? (t[0] ? "  " + sg(p, Math.abs(p) < 10 ? 1 : 0) + " %" : "  nytt") : "") : b.o.w || "";
      // Without room for what is counted, the number stands alone. A number is never cut
      const short = [said, t ? "" : said.replace(/ \p{L}.*$/u, "")].find((q) => g.measureText(q).width <= w - 14);
      if (short) g.fillText(short, x + 8, yy);
    }
    // The line begins after the words where it would go through them
    g.font = "600 " + z + "px system-ui,sans-serif";
    const at = y + h - 2 - (h - 4) * (b.o.s || 0),
      wide = Math.max(...N.map((q) => g.measureText(q).width), 0);
    edge(at < yy + 5 && at > y + 3 ? Math.min(x + 16 + wide, x + w - 26) : x + 2);
    // Under the line, where there is room for it and it does not stand in the words above
    if (b.o.s && h * b.o.s > 24 && y + h - 10 - 14 > yy) {
      g.font = (big ? 14 : 12) + "px system-ui,sans-serif";
      g.fillStyle = C.ink;
      g.fillText(b.o.sw, x + 8, y + h - 10);
    }
    g.restore();
  }
  const lx = W > 760 ? W - 366 - $("views").offsetWidth : -1;
  if (lx > 380 && money)
    [["Mer", C.accent], ["Mindre", C.svc], ["Under 2 %", C.mute], ...(L.some((o) => o.t && !o.t[0]) ? [["Nytt", C.guide]] : [])].forEach(
      ([w, c], i) => {
        g.fillStyle = c;
        g.globalAlpha = 0.5;
        g.fillRect(lx + i * 88, 22, 12, 12);
        g.globalAlpha = 1;
        write(w, lx + 17 + i * 88, 33, { z: 12, soft: 1, halo: C.stage });
      },
    );
}
function drawLines() {
  const { path, base } = simRun(),
    yi = clamp(+A.yr(S.t) - simModel.START, 0, simModel.YEARS),
    sm = W < 640,
    cols = sm ? 2 : 4,
    rw = 8 / cols,
    top = sm ? 64 : 70,
    cw = (W - 20) / cols,
    ch = (H - top - 6) / rw;
  MEA.forEach(([k, n, u, f, d], i) => {
    const x = 10 + (i % cols) * cw,
      y = top + Math.floor(i / cols) * ch,
      w = cw - 18,
      vals = [...path, ...base].map(f),
      lo0 = Math.min(...vals),
      hi = Math.max(...vals),
      lo = k === "gap" || k === "bal" ? Math.min(0, lo0) : Math.max(0, lo0 - (hi - lo0) * 0.4),
      X = (j) => x + (j / simModel.YEARS) * (w - 8) + 2,
      y1 = y + 56,
      y2 = y + ch - 26,
      Y = (v) => y2 - ((v - lo) / (hi - lo || 1)) * (y2 - y1),
      v = toward("l" + k, f(path[yi])),
      gap = k === "gap",
      say2 = (x) => (gap ? nf(Math.abs(x), d) + " % av fastlandsøkonomien " + gapWord(x) : nf(x, d)),
      big = nf(gap ? Math.abs(v) : v, d),
      unit = gap ? (sm ? "% " : "% av fastlandsøkonomien ") + gapWord(v) : u; // "mangler" or "er til overs" must be read whole
    g.fillStyle = C.panel;
    g.globalAlpha = 0.75;
    g.beginPath();
    g.roundRect(x - 4, y, cw - 8, ch - 6, 8);
    g.fill();
    g.globalAlpha = 1;
    write(n, x + 4, y + 18, { b: 1, z: sm ? 12 : 13, halo: C.panel, w: w - 6 });
    g.save();
    write(big, x + 4, y + 40, { b: 1, z: 18, halo: C.panel });
    const wv = g.measureText(big).width;
    if (w - wv > 60) write(unit, x + wv + 11, y + 40, { z: 12, soft: 1, halo: C.panel, w: w - wv - 14 });
    g.restore();
    if (lo < 0) {
      g.fillStyle = C.line;
      g.fillRect(x + 2, Y(0), w - 6, 1);
    }
    const ln2 = (L, to, c, dash) => {
      g.strokeStyle = c;
      g.lineWidth = dash ? 1.4 : 2.4;
      g.setLineDash(dash ? [4, 3] : []);
      g.beginPath();
      L.slice(0, to + 1).forEach((a, j) => (j ? g.lineTo(X(j), Y(f(a))) : g.moveTo(X(j), Y(f(a)))));
      g.stroke();
      g.setLineDash([]);
    };
    // The path the reader chose is the clear one all the way, and the course of today the quiet one
    g.globalAlpha = 0.6;
    ln2(base, simModel.YEARS, C.soft, 1);
    g.globalAlpha = 0.75;
    ln2(path, simModel.YEARS, C.accent);
    g.globalAlpha = 1;
    ln2(path, yi, C.accent);
    write(String(simModel.START), X(0), y2 + 14, { z: 12, soft: 1 });
    write(String(simModel.START + simModel.YEARS), X(simModel.YEARS), y2 + 14, { al: "right", z: 12, soft: 1 });
    g.fillStyle = C.accent;
    g.beginPath();
    g.arc(X(yi), Y(v), 4, 0, 7);
    g.fill();
    const b = f(base[yi]),
      dd = f(path[yi]) - b;
    hitsX.push([
      x,
      y,
      w,
      ch,
      {
        id: "x" + k,
        ghost: 1,
        name: n + " i " + (simModel.START + yi) + ": " + say2(f(path[yi])) + (Math.abs(dd) > 1e-9 ? ". Dagens kurs: " + say2(b) : ""),
      },
    ]);
  });
}
const BUDN = () => ({
  over: "Mer enn 3 % av fondet",
  unpaid: "Mangler dekning",
  new: "Nye tiltak",
  ...Object.fromEntries(SIX.sim.budget.groups.map((x) => [x.id, x.title])),
});
function drawMoney() {
  const { path } = simRun(),
    yi = clamp(+A.yr(S.t) - simModel.START, 0, simModel.YEARS),
    b = SM.budget(path[yi]),
    b0 = SM.budget(path[1]),
    N = BUDN(),
    sm = W < 640,
    top = 74,
    col = [
      ["Inn", simModel.INCOME, C.in],
      ["Ut", simModel.SPENDING, C.out],
    ],
    mx = Math.max(...path.filter((_, i) => i % 4 === 0 || i === yi).flatMap((a) => Object.values(SM.budget(a)).filter(Number.isFinite))),
    cw = (W - 20) / (sm ? 1 : 2),
    rows = 11,
    rh = (H - top - 30) / (sm ? rows * 2 + 2 : rows);
  col.forEach(([t, K, c], q) => {
    const x = 10 + (sm ? 0 : q * cw),
      y0 = top + (sm ? q * (rows + 1) * rh : 0),
      lw = sm ? 130 : 190,
      L = K.map((k) => [k, b[k] || 0]).filter((o) => o[1] > 0 || (b0[o[0]] || 0) > 0),
      sum = K.reduce((n, k) => n + (b[k] || 0), 0);
    write(t + ": " + nf(sum) + " milliarder", x + 4, y0 + 8, { b: 1, z: 14 });
    L.forEach(([k, v], i) => {
      const y = y0 + 18 + i * rh,
        h = Math.min(26, rh * 0.66),
        w = (toward("m" + q + k, v) / mx) * (cw - lw - 80);
      write(N[k] || k, x + lw - 8, y + h * 0.72, { al: "right", z: 13, w: lw - 14 });
      g.fillStyle = c;
      g.globalAlpha = 0.55;
      g.fillRect(x + lw, y, Math.max(1, w), h);
      g.globalAlpha = 1;
      const x0 = x + lw + ((b0[k] || 0) / mx) * (cw - lw - 80);
      g.fillStyle = C.ink;
      g.fillRect(x0 - 1, y - 2, 2, h + 4);
      write(nf(v), Math.max(x + lw + w, x0) + 8, y + h * 0.72, { b: 1, z: 13 });
      hitsX.push([
        x,
        y - 4,
        cw - 20,
        rh,
        {
          id: "y" + k,
          ghost: 1,
          name:
            (N[k] || k) + ": " + nf(v) + " mrd. kr i " + (simModel.START + yi) + ", mot " + nf(b0[k] || 0) + " i " + (simModel.START + 1),
        },
      ]);
    });
  });
}
function drawGoals() {
  const { goals, bg } = simRun(),
    sm = W < 640,
    lw = sm ? 132 : 210,
    top = 84,
    rh = Math.min(74, (H - top - 20) / 5),
    w = W - lw - 70,
    X = (v) => lw + (v / 100) * w,
    pl = (drawGoals.pl ||= SIX.sim.plans
      .filter((p) => p.about === "player")
      .map((p) => [p.title, SM.goals(SM.run(SM.planOf(p.code), SM.WORLD, 0))]));
  [0, 25, 50, 75, 100].forEach((v) => {
    g.fillStyle = C.line;
    g.fillRect(X(v), top - 6, 1, rh * 5);
    write(String(v), X(v), top - 12, { al: "center", z: 12, soft: 1 });
  });
  GOL.forEach(([k, n], i) => {
    const y = top + i * rh,
      v = toward("g" + k, goals[k]),
      h = Math.min(26, rh * 0.42);
    write(n, lw - 12, y + rh * 0.4 + 4, { al: "right", b: 1, z: 13, w: lw - 18 });
    g.fillStyle = C.accent;
    g.globalAlpha = 0.65;
    g.fillRect(lw, y + rh * 0.4 - h / 2, (v / 100) * w, h);
    g.globalAlpha = 1;
    g.fillStyle = C.ink;
    g.fillRect(X(bg[k]) - 1, y + rh * 0.4 - h / 2 - 5, 2.5, h + 10);
    for (const [t, q] of pl) {
      g.fillStyle = C.reg;
      g.beginPath();
      g.arc(X(q[k]), y + rh * 0.4 + h / 2 + 9, 4, 0, 7);
      g.fill();
    }
    write(nf(goals[k]), X(Math.max(v, bg[k])) + 10, y + rh * 0.4 + 5, { b: 1, z: 14 });
    hitsX.push([
      0,
      y,
      W,
      rh,
      {
        id: "z" + k,
        ghost: 1,
        name:
          n + ": " + nf(goals[k]) + ". Dagens kurs: " + nf(bg[k]) + ". KI-planene: " + pl.map((p) => p[0] + ": " + nf(p[1][k])).join("; "),
      },
    ]);
  });
  write(
    "Strek: dagens kurs.   Prikker: planer laget av KI." + (sm ? "" : " Pek på en rad for å se hvilke."),
    sm ? 12 : lw,
    top + rh * 5 + 12,
    { z: 12, soft: 1 },
  );
}
/* ---- Lovlab: the words of today beside a draft the reader can change ---- */
function drawLab() {
  const on = A.views[S.view][1] === "draft";
  $("lab").hidden = !on;
  if (!on) return;
  const r = sel && sel.q ? sel : vis[0], // the one that stands first in the table
    B2 = $("lab");
  if (!r) {
    B2.replaceChildren(el("p", { class: "soft" }, "Ingen regler i utvalget."));
    return;
  }
  if (B2.dataset.r === r.id && B2.contains(document.activeElement)) return;
  B2.dataset.r = r.id;
  const mine = store.lab?.[r.id],
    start = r.b || r.q,
    box = el("textarea", {
      id: "ut",
      "aria-label": "Ditt utkast",
      oninput: (e) => {
        store.lab ||= {};
        if (e.target.value === start) delete store.lab[r.id];
        else store.lab[r.id] = e.target.value;
        back.hidden = e.target.value === start;
        stat.textContent = "Lagret i denne nettleseren.";
        keep();
        clearTimeout(drawLab.t);
        drawLab.t = setTimeout(() => {
          figures();
        }, 400);
      },
    }),
    back = el(
      "button",
      {
        type: "button",
        class: "btn",
        hidden: mine == null ? "" : null,
        onclick: () => {
          delete store.lab[r.id];
          delete B2.dataset.r;
          keep();
          figures();
          drawLab();
        },
      },
      r.b ? "Tilbake til forslaget fra KI" : "Tilbake til dagens tekst",
    ),
    stat = el("span", { class: "soft", role: "status" });
  box.value = mine ?? start;
  const hit = r.doc
      ? U.find((u) => u.id === "tvillingen")
          .lists(r.doc)
          .find((l) => /Står under/.test(l[0]))?.[1] || []
      : [],
    by = KIND.map((k, i) => [k[0], hit.filter((x) => x.kind === i).length]).filter((x) => x[1]);
  B2.replaceChildren(
    el(
      "div",
      { class: "lh" },
      el("h2", {}, r.name),
      el("span", { class: "soft" }, ["Må endres", "Kan stå som den er", "Rettelse av en feil"][r.kind]),
    ),
    el("p", {}, r.eff),
    el(
      "div",
      { class: "two2" },
      el(
        "section",
        {},
        el("h3", {}, "Slik står det i dag"),
        el("blockquote", { lang: langOf(r.full && r.was ? r.full : r.q) }, r.full && r.was ? mk(r.full, r.was) : r.q),
      ),
      el(
        "section",
        { class: "aib in" },
        el(
          "div",
          { class: "aih" },
          kib(...A.mark.slice(1)),
          el("h3", {}, r.kind === 1 ? "KI mener den kan stå. Skriv om hvis du er uenig" : "Slik kan det stå"),
        ),
        box,
        el("div", { class: "acts" }, back, stat),
      ),
    ),
    el(
      "div",
      { class: "two2" },
      r.pro || r.con
        ? el(
            "section",
            { class: "aib in" },
            el("div", { class: "aih" }, kib(), el("h3", {}, "For og mot")),
            r.pro ? el("p", {}, el("b", {}, "For: "), r.pro) : null,
            r.con ? el("p", {}, el("b", {}, "Mot: "), r.con) : null,
            r.prot ? el("p", {}, el("b", {}, "Verner: "), r.prot) : null,
          )
        : r.prot
          ? el("section", { class: "aib in" }, el("div", { class: "aih" }, kib(), el("h3", {}, "Hva regelen verner")), el("p", {}, r.prot))
          : el("section", {}),
      el(
        "section",
        {},
        el("h3", {}, "Hva kan bli berørt"),
        by.length
          ? el(
              "ul",
              {},
              by.map(([n, c]) =>
                el(
                  "li",
                  {},
                  nf(c) +
                    " " +
                    asShown(
                      { Lov: "lover", Forskrift: "forskrifter", Veiledning: "veiledninger", Tjeneste: "tjenester", Skjema: "skjemaer" }[n],
                    ) +
                    " bygger på " +
                    asShown(r.doc.name),
                ),
              ),
            )
          : el("p", { class: "soft" }, "Vi har ikke koblet noe til denne regelen."),
        r.links[1] ? el("p", {}, out(r.links[1], "Hele regelen hos kilden")) : null,
      ),
    ),
  );
}
const mk = (t, w) => {
  const i = t.indexOf(w);
  return i < 0 ? t : [t.slice(0, i), el("mark", {}, w), t.slice(i + w.length)];
};
// At the top of the left side: which part of the surface, or which department.
function subRail() {
  const n = NAV.find((x) => x[1].includes(partOf(A.id))),
    B2 = $("sub"),
    has = hasJourney(),
    imp = has && IMPS.includes(partOf(A.id)),
    btn = (id, on, go, [w, sign], more) =>
      el(
        "button",
        { type: "button", "aria-pressed": on, "aria-label": PART[id], title: PART[id], onclick: go, ...more },
        sign ? ico(sign, 20) : null,
        el("span", {}, w),
      ),
    to = (id) => () => {
      location.hash = id;
    },
    L = (n?.[1] || []).filter((x) => (!IMPS.includes(x) || (!has && !!surf(x))) && (!x.startsWith("alt-") || x === A.id)),
    can2 = has && IMPHOMES.includes(n?.[0]),
    AN = anaIn(n?.[0]), // Kommune has its analysis among its surfaces, so there it is no tab of its own
    ana = anaMenuOn() && AN.length > 0, // the map and the dots of Kommune stand under the same tab
    tab = AN.length > 0 && !L.includes("kommune"),
    // Which surfaces stand over the tabs for what one does with them, when all of them have no room in one row
    two = tab && can2 && L.length > 1 && L.length < 4,
    wide = two ? { style: "grid-column:span " + 6 / L.length } : {},
    low = two ? { class: "do" } : {};
  B2.replaceChildren(
    ...(n && (L.length > 1 || can2 || tab)
      ? [
          el(
            "div",
            { class: two ? "seg two" : "seg", role: "group", "aria-label": n[0] },
            L.map((id) =>
              btn(
                id,
                id === "kommune" && ana ? true : !imp && !ana && (A.id === id || partOf(A.id) === id),
                id === A.id && ana && id !== "kommune" ? anaToggle : to(imp && impGo.from && partOf(impGo.from) === id ? impGo.from : id),
                PARTI[id],
                wide,
              ),
            ),
            tab ? btn("ana", ana, () => ana || anaTab(), ["Analyser", "chart"], { ...low, "aria-label": null, title: "Velg akser, og få en rapport" }) : null,
            can2 ? btn("forbedring", imp && !ana, () => (imp ? ana && anaToggle() : impGo()), ["Forbedre", "up"], low) : null,
          ),
        ]
      : []),
    ...(ana && AN.length > 1
      ? [
          el(
            "div",
            { class: "seg in an", role: "group", "aria-label": "Hva vil du analysere?" },
            AN.map((id) => btn(id, partOf(A.id) === id, () => anaGo(id), [{ kommune: "Kommuner", forbedring: "Forbedringer" }[id] || PARTI[id][0]], id === "kommune" ? { "aria-label": null } : {})),
          ),
        ]
      : []),
    ...(imp && !ana
      ? [
          el(
            "div",
            { class: "seg in", role: "group", "aria-label": "Forbedre" },
            IMPS.map((id) => btn(id, partOf(A.id) === id, to(id), PARTI[id])),
          ),
        ]
      : []),
  );
  B2.hidden = !B2.children.length;
}
function deptCard() {
  const m = A.dept.m;
  return [el("h2", {}, m.n), ...deptRoles(m), ...deptFacts(m)];
}
/* What Riksrevisjonen has pointed out, every report, and what the money goes to: in the rail of a ministry from the start, and in its card (issue #1312) */
function deptFacts(m) {
  return [
    m.a.length ? el("h3", {}, "Dette har Riksrevisjonen pekt på") : null,
    m.a.length
      ? el(
          "ul",
          {},
          m.a.map((a) => el("li", {}, out(a[1], a[0]))),
        )
      : null,
    el("h3", {}, "Hva pengene går til"),
    el(
      "ul",
      {},
      [...m.g]
        .sort((a, b) => b[2] - a[2])
        .filter((x) => x[2])
        .map((x) =>
          el(
            "li",
            {},
            el(
              "span",
              { class: "soft" },
              {
                operations: "Drift",
                investment: "Investering",
                transfers_within_state: "Overført i staten",
                transfers_to_kommuner: "Til kommuner",
                transfers_to_others: "Til folk, bedrifter og andre",
              }[x[0]] + ": ",
            ),
            bn2(x[2]) + " (" + grewBy(x[1], x[2]) + ")",
          ),
        ),
    ),
    ...(m.ap.loans_and_capital.now || m.ap.oil_fund.now
      ? [
          el(
            "p",
            { class: "soft" },
            "Lån og kapital" + (m.ap.oil_fund.now ? " og det som settes i oljefondet," : "") + " er ikke med i summene.",
          ),
        ]
      : []),
  ].filter(Boolean);
}

/* ---- The kommune's own table: one row for each figure, service, rule, regulation of its own and look ahead. What is ticked is drawn, what is pressed opens at the side. ---- */
const MK = ["Tall", "Tjeneste", "Egen forskrift", "Lov og forskrift", "Utsikt", "Sted", "Nabolag"],
  MKC = ["form", "svc", "reg", "law", "guide", "skole", "hydro"],
  MKP = ["Tall", "Tjenester", "Egne regler", "Regler", "Utsikter", "Steder", "Nabolag"],
  MKT = [
    "Tall om kommunen fra SSB",
    "Kommunale tjenester",
    "Forskriftene kommunen har laget selv",
    "Lover og forskrifter kommunen må følge",
    "Tall om det som kommer, fra andre kilder, og lovforslag som kan angå kommuner",
    "Skoler og barnehager",
    "Bydeler og grunnkretser",
  ],
  MSET = {
    "": ["Slags", "Tema", "Hos kommunen", "År", "Midten", "Skiller seg ut", "Endres neste gang", "KI spør"],
    0: ["Tema", "Hos kommunen", "År", "Midten", "Landet", "Avvik fra midten", "Skiller seg ut", "Endring over tid", "KI spør"],
    1: ["Tema", "Hos kommunen", "Regler", "Viktigste lov", "Endres neste gang", "Klage til", "Tilsyn", "Hvem er den for"],
    2: ["Tema", "Kunngjort", "Bygger på"],
    3: ["Tema", "Hos kommunen", "Egne forskrifter", "Tjenester bak", "Mulige plikter", "Endres neste gang", "Sist endret", "Departement"],
    4: ["Tema", "Hos kommunen", "Landet", "Gjelder", "Utgiver"],
    5: ["Hva slags", "Antall", "Eier"],
    6: ["Hva slags", "Innbyggere", "80 år og eldre", "0–5 år", "6–15 år"],
  },
  MSORT = {
    "": ["Skiller seg ut", 1],
    0: ["Skiller seg ut", 1],
    1: ["Endres neste gang", 0],
    2: ["Kunngjort", 1],
    3: ["Egne forskrifter", 1],
    4: ["Tema", 0],
    5: ["Antall", 1],
    6: ["80 år og eldre", 1],
  };
const inShape = (id, x, y) => {
    const s = MAP?.s[id];
    if (!s || x < s.b[0] || x > s.b[2] || y < s.b[1] || y > s.b[3]) return false;
    g.save();
    g.setTransform(1, 0, 0, 1, 0, 0);
    const q = g.isPointInPath(s.p, x, y, "evenodd");
    g.restore();
    return q;
  },
  grpOf = (c) => KS.rows.filter((r) => r.level === "k" && (r.code === c || ORG.kg[r.code] === kgOf(c))).sort((a, b) => b.people - a.people);
