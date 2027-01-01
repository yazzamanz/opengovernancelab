/* ---- The timeline ---- */
const TX = () => {
    const a = A.min,
      b = A.max;
    return [a, b, (d) => 12 + ((d - a) / (b - a || 1)) * (LW - 24), (x) => a + clamp((x - 12) / (LW - 24), 0, 1) * (b - a)];
  },
  short = (d) =>
    A.yearly
      ? iso(d).slice(0, 4)
      : new Date(T0 + d * 864e5).toLocaleDateString(LOC, { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }),
  snap = (d) =>
    A.yearly
      ? A.yearly
          .map((y) => num(y + "-12-31"))
          .filter((x) => x >= A.min && x <= A.max)
          .sort((a, c) => Math.abs(a - d) - Math.abs(c - d))[0]
      : Math.round(d);
function runner() {
  const q = $("run");
  q.min = S.from;
  q.max = S.to;
  q.step = 1;
  q.value = S.t;
  q.setAttribute("aria-valuetext", A.yearly ? iso(S.t).slice(0, 4) : say(S.t));
  $("r0").textContent = short(S.from);
  $("r1").textContent = short(S.to);
}
function hist() {
  runner();
  mini();
  const w = LW,
    h = LH;
  if (!w || $("tid").hidden) return;
  const [a0, b0, x] = TX(),
    top = 20,
    base = h - 19.5;
  lg.setTransform(DPR, 0, 0, DPR, 0, 0);
  lg.clearRect(0, 0, w, h);
  const n = A.yearly ? 0 : Math.min(260, Math.floor((w - 24) / 4)),
    B = Array.from({ length: n }, () => ({}));
  lg.font = "13px system-ui,sans-serif";
  lg.textAlign = "center";
  lg.fillStyle = C.accent;
  lg.globalAlpha = 0.13;
  lg.fillRect(x(S.from), top, x(S.to) - x(S.from), base - top);
  lg.globalAlpha = 1;
  if (n) {
    let mx = 1;
    const src = A.only ? found : vis;
    for (const r of src)
      for (const d of r.hits)
        if (d >= a0 && d <= b0) {
          const b = B[clamp(Math.floor(((d - a0) / (b0 - a0)) * n), 0, n - 1)];
          b[r.color] = (b[r.color] || 0) + 1;
        }
    B.forEach(
      (b) =>
        (mx = Math.max(
          mx,
          Object.values(b).reduce((a, c) => a + c, 0),
        )),
    );
    B.forEach((b, i) => {
      let y = base;
      const bx = 12 + (i * (w - 24)) / n,
        d = a0 + ((i + 0.5) / n) * (b0 - a0);
      const all = Object.values(b).reduce((n, v) => n + v, 0);
      for (const [c, v] of Object.entries(b)) {
        const q = (v / all) * Math.sqrt(all / mx) * (base - top - 4);
        lg.fillStyle = C[c];
        lg.globalAlpha = d >= S.from && d <= S.to ? 1 : 0.35;
        lg.fillRect(bx, y - q, Math.max(1, (w - 24) / n - 1), q);
        y -= q;
      }
    });
    lg.globalAlpha = 1;
  }
  lg.strokeStyle = C.line;
  lg.beginPath();
  lg.moveTo(12, base);
  lg.lineTo(w - 12, base);
  lg.stroke();
  lg.fillStyle = C.soft;
  if (A.yearly)
    A.yearly.forEach((y, i) => {
      const d = num(y + "-12-31");
      if (A.yearly.length < (w < 500 ? 8 : 14) || (y % (A.yearly.length > 30 ? 10 : 5) === 0 && (i === 0 || i > 2)) || i === 0)
        lg.fillText(y, clamp(x(d), 26, w - 26), h - 4);
      lg.globalAlpha = d >= S.from && d <= S.to ? 1 : 0.45;
      lg.beginPath();
      lg.arc(x(d), base, 5, 0, 7);
      lg.fill();
      lg.globalAlpha = 1;
    });
  else {
    let last = -99;
    for (let y = +iso(a0).slice(0, 4); y <= +iso(b0).slice(0, 4) + 1; y++) {
      const X = x(num(y + "-01-01"));
      if (X < 16 || X > w - 20 || X - last < 48) continue;
      last = X;
      lg.fillText(y, X, h - 4);
      lg.fillRect(X - 0.5, base, 1, 5);
    }
    if (b0 > TODAY) {
      lg.strokeStyle = C.soft;
      lg.setLineDash([3, 3]);
      lg.beginPath();
      lg.moveTo(x(TODAY), top);
      lg.lineTo(x(TODAY), base);
      lg.stroke();
      lg.setLineDash([]);
    }
  }
  const X = x(S.t);
  if (S.t > S.from && S.t < S.to) {
    lg.strokeStyle = C.ink;
    lg.lineWidth = 2;
    lg.beginPath();
    lg.moveTo(X, top);
    lg.lineTo(X, base);
    lg.stroke();
    lg.lineWidth = 1;
  }
  lg.fillStyle = C.ink;
  lg.font = "600 13px system-ui,sans-serif";
  const a = short(S.from),
    b = short(S.to),
    wa = lg.measureText(a).width,
    wb = lg.measureText(b).width;
  let xa = clamp(x(S.from) - wa / 2, 2, w - wa - 2),
    xb = clamp(x(S.to) - wb / 2, 2, w - wb - 2);
  if (xb - xa < wa + 14) {
    const m = (xa + wa + xb) / 2;
    xa = clamp(Math.min(xa, m - wa - 7), 2, w - wa - wb - 16);
    xb = Math.max(xb, xa + wa + 14);
    if (xb + wb > w - 2) {
      xb = w - wb - 2;
      xa = xb - wa - 14;
    }
  }
  lg.textAlign = "left";
  lg.fillText(a, xa, 13);
  lg.fillText(b, xb, 13);
  for (const [id, k, lo, hi] of [
    ["h0", "from", A.min, S.to],
    ["h1", "to", S.from, A.max],
  ]) {
    const e = $(id);
    e.style.left = x(S[k]) + "px";
    e.setAttribute("aria-valuemin", lo);
    e.setAttribute("aria-valuemax", hi);
    e.setAttribute("aria-valuenow", S[k]);
    e.setAttribute("aria-valuetext", A.yearly ? short(S[k]) : say(S[k]));
  }
}
// The start or the stop is moved. The picture shows the end of the time that is chosen.
function setTime(a, b) {
  const one = A.yearly ? 300 : 1;
  a = snap(a);
  b = snap(b);
  if (b - a < one) return;
  if (a === S.from && b === S.to) return;
  playing = false;
  S.tf = null;
  S.from = a;
  S.to = b;
  S.t = b;
  hist();
  mark();
  clearTimeout(setTime.t);
  setTime.t = setTimeout(() => {
    timePick(periods());
    apply();
  }, 60);
}
function timePick(per) {
  const at = document.activeElement?.id,
    L = per.map(([w, a, b]) =>
      el("button", { type: "button", class: "chip", "aria-pressed": S.from === a && S.to === b, onclick: () => span(a, b) }, w),
    );
  $("tp").replaceChildren(
    ...L,
    el("span", { class: "sp" }),
    ...(A.yearly
      ? []
      : [
          ["Fra", "from"],
          ["Til", "to"],
        ].map(([w, k]) =>
          el(
            "label",
            {},
            w,
            el("input", {
              class: "f",
              type: "date",
              id: "p" + k,
              min: iso(A.min),
              max: iso(A.max),
              value: iso(S[k]),
              onchange: (e) => {
                const v = num(e.target.value);
                if (v >= A.min && v <= A.max) k === "from" ? span(Math.min(v, S.to - 1), S.to) : span(S.from, Math.max(v, S.from + 1));
              },
            }),
          ),
        )),
  );
  if (at === "pfrom" || at === "pto") $(at)?.focus();
}
const ICON = {
    play: '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" ><path d="M7 4.5v15l12-7.5z" fill="currentColor"/></svg>',
    pause:
      '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" ><path d="M6.5 5h4v14h-4zM13.5 5h4v14h-4z" fill="currentColor"/></svg>',
    full: '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/></svg>',
    min: '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 4v5H4M20 9h-5V4M15 20v-5h5M4 15h5v5"/></svg>',
  },
  sign2 = (b, k, w) => {
    if (b.dataset.k !== k) {
      b.dataset.k = k;
      b.innerHTML = ICON[k];
    }
    b.setAttribute("aria-label", w);
    b.title = w;
  },
  SPEED = [
    [0.25, "¼×"],
    [0.5, "½×"],
    [1, "1×"],
    [2, "2×"],
    [4, "4×"],
  ];
function speed() {
  const n = SPEED.find((x) => x[0] === S.speed) || SPEED[2];
  $("spt").textContent = n[0] === 1 ? "" : n[1];
  $("spb").setAttribute("aria-label", "Fart: " + n[1]);
  $("spp").replaceChildren(
    ...SPEED.map(([v, w]) =>
      el(
        "button",
        {
          type: "button",
          "aria-pressed": v === n[0],
          onclick: () => {
            S.speed = v;
            keep();
            speed();
            $("spp").hidePopover();
            $("spb").focus();
          },
        },
        w,
      ),
    ),
  );
}
function openTime(on) {
  $("tid").hidden = !on;
  $("app").classList.toggle("tid", on);
  $("tb").setAttribute("aria-expanded", on);
  store.tid = on;
  if (A) {
    keep();
    hist();
  }
}
// A small drawing of each kind of picture, so that the reader sees what they choose.
const THUMB = {
    ana: '<path class="d" d="M6 4v31h50"/><path class="l" d="M10 30 54 9"/><circle class="b" cx="16" cy="24" r="3"/><circle class="b" cx="25" cy="27" r="4"/><circle class="a" cx="33" cy="16" r="5"/><circle class="b" cx="43" cy="18" r="3"/><circle class="c" cx="49" cy="8" r="3.500"/>',
    scatter:
      '<path class="d" d="M6 4v31h50"/><circle class="b" cx="15" cy="27" r="3"/><circle class="b" cx="23" cy="22" r="3"/><circle class="a" cx="32" cy="18" r="4"/><circle class="b" cx="40" cy="20" r="3"/><circle class="b" cx="49" cy="9" r="3"/>',
    fan: '<path class="c" d="M34 20 56 5V31z"/><path class="l" d="M4 30 14 26 24 27 34 20 56 15"/>',
    cols: '<path class="b" d="M8 20h9v16H8zM21 12h9v24h-9zM34 16h9v20h-9z"/><path class="a" d="M47 6h9v30h-9z"/>',
    hist: '<path class="b" d="M4 30h7v6H4zM12 22h7v14h-7zM20 10h7v26h-7zM36 18h7v18h-7zM44 28h7v8h-7z"/><path class="a" d="M28 6h7v30h-7z"/>',
    pie: '<path class="a" d="M30 4a16 16 0 0 1 15 21L30 20z"/><path class="b" d="M45 25A16 16 0 0 1 16 28L30 20z"/><path class="c" d="M16 28A16 16 0 0 1 30 4V20z"/>',
    steps: '<path class="b" d="M4 6h30v6H4zM4 28h38v6H4z"/><path class="a" d="M34 13h14v6H34z"/><path class="c" d="M42 21h6v6h-6z"/>',
    "reise-pyr":
      '<path class="b" d="M30 3 57 37H3z"/><path class="l" d="M30 3v12M3 37l20-12M57 37 37 25"/><rect class="a" x="21" y="14" width="18" height="13" rx="3"/><circle class="c" cx="12" cy="31" r="3"/><circle class="c" cx="48" cy="31" r="3"/>',
    "reise-rom":
      '<path class="b" d="M4 18h14v18H4zM42 18h14v18H42z"/><path class="a" d="M18 12h24v24H18z"/><path class="l" d="M18 12 30 5l12 7"/><path class="c" d="M22 24h4v12h-4zM28 24h4v12h-4zM34 24h4v12h-4z"/>',
    "reise-sky":
      '<path class="l" d="M10 30 24 12 38 24 52 8"/><circle class="a" cx="24" cy="12" r="4"/><circle class="b" cx="10" cy="30" r="3"/><circle class="c" cx="38" cy="24" r="3.5"/><circle class="b" cx="52" cy="8" r="2.5"/><circle class="b" cx="46" cy="33" r="2"/><circle class="c" cx="8" cy="9" r="2"/>',
    "reise-liv":
      '<path class="b" d="M3 13C14 12 18 8 30 8s18 6 27 11v2C48 26 42 32 30 32S14 28 3 27z"/><path class="a" d="M3 20c14 0 20-4 30-3s16 3 24 3c-9 3-15 6-27 6S14 27 3 27z"/><circle class="c" cx="16" cy="17" r="2"/><circle class="c" cx="30" cy="14" r="2"/><circle class="c" cx="43" cy="18" r="2"/>',
    qol: '<path class="b" d="M6 6h9v7H6zM17 6h9v7h-9zM28 15h9v7h-9zM39 24h9v7h-9zM6 24h9v7H6z"/><path class="a" d="M28 6h9v7h-9zM39 6h9v7h-9zM17 15h9v7h-9zM28 24h9v7h-9z"/><path class="c" d="M6 15h9v7H6zM39 15h9v7h-9zM17 24h9v7h-9z"/>',
    bills: '<path class="b" d="M8 8h18M8 18h12M8 28h22"/><path class="a" d="M26 6.500h16v3H26zM20 16.500h26v3H20zM30 26.500h10v3H30z"/>',
    who: '<path class="b" d="M8 5C16 5 14 8 22 8V16C14 16 16 15 8 15zM26 8C34 8 32 5 40 5V13C32 13 34 16 26 16zM44 5C48 5 48 9 53 9V15C48 15 48 13 44 13z"/><path class="c" d="M8 19C16 19 14 21 22 21V34C14 34 16 34 8 34zM26 21C34 21 32 18 40 18V34C32 34 34 34 26 34zM44 18C48 18 48 20 53 20V34C48 34 48 34 44 34z"/><path class="a" d="M4 5h4v10H4zM4 19h4v15H4zM22 8h4v8h-4zM22 21h4v13h-4zM40 5h4v8h-4zM40 18h4v16h-4zM53 9h4v6h-4zM53 20h4v14h-4z"/>',
    stream:
      '<path class="b" d="M2 16C14 16 16 8 28 10S46 4 58 8V20C46 18 40 22 28 21S14 24 2 23z"/><path class="a" d="M2 23C14 24 16 21 28 21S46 18 58 20V29C46 30 40 26 28 30S14 29 2 28z"/><path class="c" d="M2 28C14 29 16 31 28 30S46 30 58 29V34C46 37 40 33 28 36S14 34 2 33z"/>',
    weave:
      '<path class="b" d="M8 5C26 5 26 12 34 12V20C26 20 26 15 8 15z"/><path class="c" d="M8 18C26 18 26 24 34 24V34C26 34 26 34 8 34z"/><path class="a" d="M4 5h4v10H4zM4 18h4v16H4zM32 12h4v8h-4zM32 24h4v10h-4z"/><path d="M36 16C44 16 44 9 52 9M36 28C44 28 44 22 52 22M36 29C44 29 44 33 52 33" fill="none" stroke="var(--accent)"/><circle class="a" cx="53" cy="9" r="3"/><circle class="a" cx="53" cy="22" r="3"/><circle class="a" cx="53" cy="33" r="3"/>',
    calc: '<path class="a" d="M3 6h20v6H3zM3 17h14v6H3zM3 28h24v6H3z"/><path class="c" d="M31 6h8v6h-8zM31 17h11v6H31zM31 28h6v6h-6z"/><path class="b" d="M46 6h11v6H46zM46 17h7v6h-7zM46 28h9v6h-9z"/>',
    cross:
      '<path class="a" d="M8 28h30v6H8z"/><path class="b" d="M38 28h14v6H38zM8 20h18v6H8z"/><path class="c" d="M26 20h26v6H26zM8 12h8v6H8z"/><path class="b" d="M16 12h36v6H16z"/><path class="d" d="M4 6h52"/>',
    work: '<path class="c" d="M2 6 20 9 40 7 58 10V16L40 14 20 17 2 14z"/><path class="b" d="M2 14 20 17 40 14 58 16V25L40 24 20 26 2 24z"/><path class="a" d="M2 24 20 26 40 24 58 25V37H2z"/><path d="M40 3v34" stroke="var(--ink)" stroke-width="1.5"/>',
    ills: '<rect class="l" x="3" y="4" width="25" height="14" rx="3"/><rect class="l" x="32" y="4" width="25" height="14" rx="3"/><rect class="l" x="3" y="22" width="25" height="14" rx="3"/><rect class="l" x="32" y="22" width="25" height="14" rx="3"/><path class="a" d="M6 16 26 8v8zM35 16l10-1 9-6v7zM6 34l6-7 14 5v2zM35 34l19-2v2z"/>',
    tree: '<path class="a" d="M4 4h26v32H4z"/><path class="b" d="M32 4h24v18H32z"/><path class="c" d="M32 24h13v12H32zM47 24h9v12h-9z"/>',
    lines:
      '<path d="M4 30 18 22 32 24 56 7" fill="none" stroke="var(--accent)" stroke-width="3"/><path class="d" d="M4 30 20 27 36 29 56 24"/>',
    money:
      '<path class="a" d="M4 6h22v6H4zM4 15h16v6H4z"/><path class="b" d="M4 24h10v6H4z"/><path class="c" d="M33 6h23v6H33zM33 15h18v6H33zM33 24h12v6H33z"/>',
    goals:
      '<path class="b" d="M8 5h36v5H8zM8 13h24v5H8zM8 21h44v5H8zM8 29h18v5H8z"/><path class="a" d="M38 3h2v9h-2zM28 11h2v9h-2zM40 19h2v9h-2zM32 27h2v9h-2z"/>',
    draft:
      '<path class="c" d="M5 4h22v32H5z"/><path class="b" d="M33 4h22v32H33z"/><path class="l" d="M9 11h14M9 17h14M9 23h9M37 11h14M37 17h9"/>',
    pyramid: '<path class="a" d="M30 3 37 13H23z"/><path class="b" d="M22 15h16l6 9H16z"/><path class="c" d="M15 26h30l7 9H8z"/>',
    groups: [
      [12, 10],
      [17, 14],
      [11, 16],
      [30, 9],
      [35, 13],
      [29, 15],
      [34, 18],
      [48, 11],
      [50, 16],
      [14, 29],
      [20, 31],
      [32, 28],
      [37, 31],
      [31, 33],
      [48, 28],
      [52, 32],
      [46, 33],
    ]
      .map(([x, y], i) => '<circle class="' + "abc"[i % 3] + '" cx="' + x + '" cy="' + y + '" r="2.4"/>')
      .join(""),
    bars: '<path class="a" d="M6 5h46v6H6z"/><path class="b" d="M6 13h34v6H6z"/><path class="b" d="M6 21h22v6H6z"/><path class="c" d="M6 29h12v6H6z"/>',
    map: '<path class="b" d="M44 3l6 3-7 6-6 5-3 8-2 7-7 4-7-3 1-8 7-5 5-8 6-6z"/><circle class="a" cx="28" cy="27" r="3.4"/><circle class="a" cx="37" cy="13" r="2.4"/>',
    stack:
      '<path class="c" d="M6 35V27l12-2 12-3 12-3 12-4v20z"/><path class="b" d="M6 27v-6l12-2 12-4 12-3 12-4v7l-12 4-12 3-12 3z"/><path class="a" d="M6 21v-3l12-3 12-4 12-4 12-3v4l-12 4-12 3-12 4z"/>',
    calendar: Array.from(
      { length: 21 },
      (_, i) =>
        '<rect class="' +
        (i % 5 === 2 ? "a" : i % 3 ? "c" : "b") +
        '" x="' +
        (5 + (i % 7) * 7.3) +
        '" y="' +
        (5 + Math.floor(i / 7) * 10.5) +
        '" width="6" height="8.5" rx="1.2"/>',
    ).join(""),
    swarm:
      '<path class="l" d="M4 33h52M30 5v28"/>' +
      [
        [10, 28],
        [15, 27],
        [19, 29],
        [22, 24],
        [24, 29],
        [28, 20],
        [29, 26],
        [33, 15],
        [33, 22],
        [34, 28],
        [38, 24],
        [39, 29],
        [44, 27],
        [51, 28],
      ]
        .map(([x, y], i) => '<circle class="' + (x > 30 ? "a" : "b") + '" cx="' + x + '" cy="' + y + '" r="2.4"/>')
        .join(""),
    bubbles:
      '<circle class="a" cx="19" cy="20" r="12"/><circle class="b" cx="41" cy="14" r="8"/><circle class="c" cx="40" cy="30" r="5.5"/><circle class="b" cx="52" cy="26" r="3.6"/>',
    rooms:
      '<path class="c" d="M5 4h24v14H5zM5 22h38v14H5z"/>' +
      [
        [11, 12],
        [23, 12],
        [11, 30],
        [20, 30],
        [29, 30],
        [38, 30],
      ]
        .map(
          ([x, y]) =>
            '<circle class="a" cx="' +
            x +
            '" cy="' +
            (y - 4) +
            '" r="2"/><path class="a" d="M' +
            (x - 3) +
            " " +
            (y + 4) +
            'q0-5 3-5t3 5z"/>',
        )
        .join("") +
      '<path class="d" d="M5 4h12v14H5zM5 22h28v14H5z"/>',
    land: '<path class="b" d="M4 36V10h7v26z"/><path class="c" d="M13 36V15h8v4h5v17z"/><path class="b" d="M28 36V22h4v5h12v9z"/><path class="c" d="M46 36V25h4v11z"/><path class="a" d="M51 36V5h6v31z"/>',
  },
  thumbK = (v) => (v[4] ? "reise-" + v[4] : v[1]),
  thumb = (k) => {
    const t = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    t.setAttribute("viewBox", "0 0 60 40");
    t.setAttribute("class", "th");
    t.setAttribute("aria-hidden", "true");
    t.innerHTML =
      THUMB[k] ||
      (k === "desk" || k === "easy" || k === "nasjon"
        ? '<g fill="var(--accent)"><rect x="8" y="8" width="20" height="11" rx="2"/><rect x="32" y="8" width="20" height="11" rx="2" opacity=".55"/><rect x="8" y="22" width="20" height="11" rx="2" opacity=".55"/><rect x="32" y="22" width="20" height="11" rx="2" opacity=".3"/></g>'
        : THUMB.groups);
    return t;
  };
/* When a suggestion narrows the rows, the line by the date says how many of all in the period it shows: "389 av 464 endringer fram til …", never the part as the whole
   (issue #1308). All is what the search and the buttons let through, without the suggestion. */
const wholeAhead = () => {
  if (!S.focus.size) return "";
  const has = finder(S.q),
    all = base.filter((r) => has(r) && (S.only !== "lit" || changedIn(r)) && (S.only !== "checked" || checked.has(r.id)) && (!A.only || lit(r))),
    m = all.reduce((n, r) => n + (changedIn(r) ? 1 : 0), 0) - (A.only ? all.filter((r) => r.wait).length : 0); // counted as the line counts the part
  return " av " + nf(m);
};
/* Bills and rules from the EU wait for something: their days are not days the clock has passed, so there is nothing to play */
const waiting = () => vis.length > 0 && vis.every((r) => r.wait);
/* One picture of the surface, in the menu «Visualisering» */
const viewBtn = (v, i) =>
  el(
    "button",
    {
      type: "button",
      "aria-pressed": i === S.view,
      onclick: () => {
        $("vp").hidePopover();
        const was = S.t;
        S.view = i;
        setClock(clockOf());
        if (/^(folk|qol)$/.test(osel?.k)) {
          osel = null;
          $("app").classList.toggle("nodet", !sel);
          $("app").classList.toggle("det", !!sel);
          detail();
        }
        if ((isFolk() || isFM()) && !A.sim && !A.yearly.includes("2050")) setMeasure("old");
        if (A.id !== "tvillingen" && !A.sim) {
          S.t = keptT(was);
          S.tf = null;
        }
        autoplay();
        rail();
        apply();
        wake();
        $("vb").focus();
      },
    },
    thumb(thumbK(v)),
    el("span", {}, v[0]),
  );
/* All of them, in their parts. ``ok`` says which ones to have with */
const viewParts = (ok) =>
  [
    ["Reisen", (v) => v[1] === "reise"],
    [
      "Det du har valgt",
      (v) => !["reise", "rooms", "land", "weave", "calc", "cross", "work", "ills", "lines", "money", "goals"].includes(v[1]),
    ],
    ["Folk, tjenester og arbeid", (v) => ["rooms", "land", "weave", "calc", "cross", "work"].includes(v[1])],
    ["Veien videre", (v) => ["ills", "lines", "money", "goals"].includes(v[1])],
  ].flatMap(([h, f]) => {
    const L = A.views.map((v, i) => [v, i]).filter(([v]) => f(v) && ok(v));
    return L.length
      ? [
          el("b", {}, h),
          el(
            "div",
            { class: "vg" },
            L.map(([v, i]) => viewBtn(v, i)),
          ),
        ]
      : [];
  });
function mark() {
  keep();
  anaDraw();
  if (waiting()) playing = false;
  $("play").parentElement.hidden = waiting();
  next();
  sign2($("play"), playing ? "pause" : "play", playing ? "Pause" : S.t < S.to && S.t > S.from ? "Fortsett" : "Spill av");
  const n = vis.reduce((n, r) => n + (changedIn(r) ? 1 : 0), 0),
    dated = vis.filter((r) => r.wait && r.due != null).length;
  $("now").setAttribute("aria-live", playing ? "off" : "polite"); // not three times a second in the ear of the one who listens
  $("now").replaceChildren(
    el("b", {}, A.measures ? A.yr(S.t) : A.yearly ? iso(S.t).slice(0, 4) : say(S.t)),
    A.clk === "work"
      ? +iso(S.t).slice(0, 4) > SIX.hours.to
        ? "Regnet fram"
        : "Målt av SSB"
      : A.clk === "money"
        ? "Vedtatt budsjett"
        : (isFolk() || isFM() || A.clk === "life") && !A.sim
          ? "SSBs framskriving, hovedalternativet"
          : A.measures
            ? A.measure().name
            : A.yearly
              ? A.sim
                ? "Framskriving, ikke en prognose"
                : nf(vis.length) + " yrker"
              : vis.length && vis.every((r) => r.still)
                ? ""
                : waiting()
                  ? dated
                    ? nf(dated) + " lovforslag har en dato foran seg"
                    : ""
                  : nf(n - (A.only ? vis.filter((r) => r.wait).length : 0)) +
                    (ahead()
                      ? wholeAhead() + " endringer fram til " + short(S.to)
                      : (A.only
                          ? " endringer"
                          : A.id === "tvillingen" // guides, services and money are in the table, but no one has followed their changes (issue #1613)
                            ? " av " + nf(vis.filter((r) => r.i != null && DATA.docs[r.i][1] < 2).length) + " endret"
                            : " av " + nf(vis.length) + " berørt") + " siden " + short(S.from)),
  );
  $("glyph").hidden = A.views[S.view][1] !== "map";
  if ($("glyph").dataset.k !== S.glyph) {
    $("glyph").dataset.k = S.glyph;
    $("glyph").replaceChildren(
      ...GLYPHS.map(([k, w]) =>
        el(
          "button",
          {
            type: "button",
            "aria-pressed": S.glyph === k,
            onclick: () => {
              S.glyph = k;
              mark();
              wake();
              [...$("glyph").children].find((b) => b.textContent === w).focus();
            },
          },
          w,
        ),
      ),
    );
  }
  $("stage").classList.toggle("map", A.views[S.view][1] === "map");
  $("stage").classList.toggle("folk", isFolk() || /^(draft|desk|easy|ana)$/.test(A.views[S.view][1]));
  requestAnimationFrame(() => {
    // Of the width of the picture, whatever it is then: when the page opens on this picture, it has not got its size yet
    $("say").style.maxWidth = isFolk() ? "max(160px, 100% - " + (($("views").offsetWidth || 170) + 36) + "px)" : "";
  });
  $("zoom").hidden = $("lagb").hidden = A.views[S.view][1] !== "map";
  if (A.views[S.view][1] !== "map") $("note").hidden = true;
  const vn = A.views[S.view];
  const ak = isAna() ? anaNow().fig : "", // in Analyser the button shows the figure, not the picture of the surface
    tk = ak ? figThumb(ak) : thumbK(vn);
  if ($("vb").dataset.k !== tk) {
    $("vb").dataset.k = tk;
    $("vb").replaceChildren(thumb(tk), "Visualisering");
  }
  $("vb").setAttribute("aria-label", "Visualisering: " + (ak ? (ANAFFIG[ak] || ANAFIG[ak])[0] : vn[0]));
  const vk = A.id + S.view;
  if (anaMenuOn()) $("vp").dataset.k = ""; // filled when it opens (analyse-velg.js)
  else if ($("vp").dataset.k !== vk) {
    $("vp").dataset.k = vk;
    $("vp").replaceChildren(...viewParts((v) => !(v[1] === "ana" && anaIn(navN()).length))); // the tab at left leads to Analyser
  }
}
