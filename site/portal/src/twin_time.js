// ---- the Twin through time (issue #946; the owner, 27 December 2026: "law changes flowing as well as the budget flowing [...] select what time frame to run") ----
// One line of time over the picture. The reader chooses a period, plays it, or drags in it both ways, and the whole picture follows the one day:
// each change leaves Stortinget, a ministry or the EU and lights the rule it changed (pyramid.js draws it with `paint`), the streams of the money are as
// wide as that year's budget (budget_river.js, `at`), and a service lights up when a law it rests on is changed. Before the reader starts it, the page is as it was.
// The changes and the budgets are the build's own (/v1/twin-time), and what is decided for later is the list of coming changes. Nothing is guessed:
// a change with no known day stands on the day it was adopted and says so, and the page says what is missing from the older years. Its ids begin with "xp-t".
const twinTime = (() => {
  const DAY = 864e5, START = Date.UTC(2014, 0, 1), FROM = { storting: ["Stortinget", "--error"], ministry: ["Departementene", "--v-barnehage"], eu: ["EU", "--accent"] }, SHOW = [["alt", "Alt"], ["lover", "Lover inn"], ["penger", "Penger"], ["tjenester", "Tjenester"]];
  const $ = id => document.getElementById("xp-" + id), toDay = iso => Math.round((Date.parse(iso) - START) / DAY), toIso = n => new Date(START + Math.floor(n) * DAY).toISOString().slice(0, 10), yearOf = n => +toIso(n).slice(0, 4), firstOf = y => toDay(y + "-01-01");
  const inWords = n => { const [y, m, d] = toIso(n).split("-").map(Number); return d + ". " + MONTH_NAMES[m - 1] + " " + y; }, still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const before = (list, x) => { let a = 0, b = list.length; while (a < b) { const m = a + b >> 1; if (list[m] < x) a = m + 1; else b = m; } return a; };   // how many of a sorted list are lower than x
  let events = [], days = [], undated = [], rests = new Map(), nodes = [], money = null, today = 0, end = 0, on = false, playing = false, show = "alt", A = 0, B = 1, t = 0, frame = 0, last = 0, wordsAt = 0, paidFor = "", colour = {}, told = null, turned = null, inYear = null, bins = null, whole = null, moved = null;

  // ---- the data -------------------------------------------------------------------------------------------------------------
  // The last day of a regulation that was made for a time only is no change and no start, so it is left out here, as it is for the years that have been.
  const ends = e => (e.parts || []).length > 0 && e.parts.every(p => p.change === "ends"), allOf = (e, change) => (e.parts || []).length > 0 && e.parts.every(p => p.change === change && ["header", "document"].includes(p.stands_under));
  // Each change as { t, n, from, act, how }: `how` is header, note, own_day (the rule is new), adopted, coming, coming_new or coming_repeal. Those of one day are spread over it, so that they do not land in one flash.
  function read(answer, coming, model) {
    nodes = model.nodes; const at = new Map(nodes.map(n => [n.id, n.i])), found = [];
    for (const [date, doc, act, from, how] of answer.changes) found.push({ day: toDay(date), n: at.get(answer.documents[doc]), from: answer.came_from[from], act: act === null ? null : answer.acts[act], how: answer.read_from[how] });
    today = toDay(answer.to); end = firstOf(yearOf(today) + 3) - 1;
    for (const e of coming || []) if (e.date && toDay(e.date) > today && toDay(e.date) <= end && !ends(e)) found.push({ day: toDay(e.date), n: at.get(e.document_id), from: e.kind === "law" ? "storting" : "ministry", act: e.act_id === e.document_id ? null : e.act_id || null, how: allOf(e, "starts") ? "coming_new" : allOf(e, "repeal") ? "coming_repeal" : "coming" });
    undated = (coming || []).filter(e => !e.date).map(e => toDay((/\d{4}-\d{2}-\d{2}/.exec(e.act_id || e.document_id) || [toIso(today)])[0]));   // the day each was adopted: the same rows as "Vedtatt uten dato" on Lovendringer
    events = found.filter(e => e.n !== undefined).map((e, i) => ({ ...e, t: e.day + i * 7919 % 100 / 125 })).sort((a, b) => a.t - b.t); days = events.map(e => e.t);
    rests = new Map(nodes.filter(n => n.t === "service").map(n => [n.i, model.up[n.i].filter(j => nodes[j].layer < 2)]).filter(([, laws]) => laws.length));
    money = answer.budgets; A = yearBack(today, 1); B = today + 1; t = B; bins = whole = null;
  }
  const yearBack = (n, years) => { const [y, m, d] = toIso(n).split("-"); return toDay(y - years + "-" + m + "-" + (m === "02" && d === "29" ? "28" : d)) + 1; };
  const periods = () => [["Siste 12 måneder", yearBack(today, 1), today + 1], ["Siste 5 år", yearBack(today, 5), today + 1], ["Fra 2014 til i dag", 0, today + 1], ...(days.length && days.at(-1) > today + 1 ? [["Vedtatt framover", today, Math.min(end, Math.ceil(days.at(-1)) + 20)]] : [])];
  // The budget on one day: that year's, and in the first days of a year the step from the one before. A year after the last budget has the last.
  function budgetOn(day) {
    if (!money) return null;
    const { years } = money, y = Math.min(yearOf(day), years.at(-1)), i = Math.max(0, years.indexOf(y)), part = still() || !i || yearOf(day) > y ? 1 : Math.min(1, Math.ceil(8 * Math.max(0, day - firstOf(y)) / Math.max(10, (B - A) * .02)) / 8);
    const pairs = list => new Map(list.map(g => { const was = i ? g.amounts[i - 1] : 0; return [g.id, [was, g.amounts[i], was && g.amounts[i] ? was + (g.amounts[i] - was) * part : g.amounts[i]]]; }));
    return { year: years[i], before: i ? years[i - 1] : null, part, source: (money.sources || [])[i], off: (money.left_over || [])[i] || 0, income: pairs(money.income), receivers: pairs(money.receivers), ministries: pairs(money.ministries), most: Math.max(...years.map((_, k) => money.receivers.reduce((n, g) => n + g.amounts[k], 0))) };
  }
  // The newest change of each rule from the start of the period up to the day.
  function changedUpTo(day) { const found = new Map(); for (let i = before(days, A), z = before(days, Math.min(day, B)); i < z; i++) found.set(events[i].n, events[i]); return found; }
  const waitingIn = (a, b) => b > today + 1 ? undated.length : undated.filter(d => d >= Math.floor(a) && d <= b).length;   // a period that looks ahead has them all
  const servicesIn = changed => { const found = new Map(); for (const [s, laws] of rests) for (const j of laws) { const e = changed.get(j); if (e && (!found.has(s) || found.get(s).t < e.t)) found.set(s, e); } return found; };
  function counted(a, b, n) { const out = Array.from({ length: n }, () => ({ storting: 0, ministry: 0, eu: 0 })); for (let i = before(days, a), z = before(days, b); i < z; i++) out[Math.min(n - 1, Math.floor((days[i] - a) / (b - a) * n))][events[i].from]++; return out; }

  // ---- what the pyramid draws over itself ------------------------------------------------------------------------------------
  const ring = (g, x, y, r) => { g.moveTo(x + r, y); g.arc(x, y, r, 0, Math.PI * 2); };
  function paint(g, p) {
    if (show === "penger") return;
    const flight = (B - A) * .045, changed = changedUpTo(t), laws = show !== "tjenester", hubs = { eu: [], storting: [] }, R = Math.max(24, Math.min(50, p.W * .075)), hub = { eu: [R + 10, R + 8], storting: [p.W - R - 10, R + 8] };
    const light = (found, strength) => { for (const near of [false, true]) for (const [j, e] of found) {
      const n = nodes[j], q = p.at[j]; if (p.front(n) !== near || !p.shown(j)) continue;
      const fresh = Math.max(0, 1 - (t - e.t) / flight), r = Math.max(1.7, p.radius(n)) * (1 + fresh * .9), dim = p.dim(n) ? .25 : 1;
      g.globalAlpha = (near ? .95 : .2) * strength * dim; g.fillStyle = p.colour[n.layer]; g.beginPath(); ring(g, q[0], q[1], r); g.fill();
      if (near && fresh > .5) { g.globalAlpha = dim; g.fillStyle = p.colour.ink; g.beginPath(); ring(g, q[0], q[1], 1.2 + fresh); g.fill(); } } };
    light(changed, laws ? 1 : .5); if (show !== "lover") light(servicesIn(changed), 1);
    const to = before(days, B), next = before(days, Math.max(A, t)), gone = before(days, Math.min(B, t + flight));
    for (let i = gone; i < to; i++) if (hubs[events[i].from]) hubs[events[i].from].push(events[i]);
    // A change leaves a little before its day and lands on it, so that the picture is the same whichever way time is dragged.
    if (!still()) for (let i = next, step = Math.max(1, Math.ceil((gone - next) / 700)); i < gone; i += step) {
      const e = events[i], n = nodes[e.n], b = p.at[e.n], a = e.from === "ministry" ? p.foot(n) : hub[e.from], u = 1 - (e.t - t) / flight, mx = (a[0] + b[0]) / 2, my = Math.min(a[1], b[1]) - Math.hypot(a[0] - b[0], a[1] - b[1]) * .14;
      const at = w => [(1 - w) ** 2 * a[0] + 2 * w * (1 - w) * mx + w * w * b[0], (1 - w) ** 2 * a[1] + 2 * w * (1 - w) * my + w * w * b[1]], head = at(u), tail = at(Math.max(0, u - .12));
      g.globalAlpha = (laws ? .95 : .4) * (p.dim(n) ? .3 : 1); g.strokeStyle = g.fillStyle = colour[e.from]; g.lineWidth = 1.6; g.beginPath(); g.moveTo(...tail); g.lineTo(...head); g.stroke(); g.beginPath(); ring(g, head[0], head[1], 2); g.fill();
    }
    if (p.themes) { g.globalAlpha = 1; return; }
    for (const from of ["eu", "storting"]) {
      const [x, y] = hub[from], many = hubs[from].length, step = Math.max(1, Math.ceil(many / 500)), drawn = Math.ceil(many / step), size = Math.max(1, Math.min(2.4, R * .6 / Math.sqrt(Math.max(drawn, 40))));
      g.globalAlpha = laws ? .9 : .45; g.fillStyle = colour[from]; g.beginPath(); for (let i = 0; i < drawn; i++) { const r = R * Math.sqrt((i + .5) / Math.max(drawn, 40)), a = i * 2.39996; ring(g, x + r * Math.cos(a), y + r * Math.sin(a), size); } g.fill();
      g.globalAlpha = 1; g.textAlign = from === "eu" ? "left" : "right"; const side = from === "eu" ? 4 : p.W - 4, say = (text, down, bold, c) => { g.font = (bold ? "600 13" : "12") + "px Inter, system-ui, sans-serif"; g.lineWidth = 4; g.lineJoin = "round"; g.strokeStyle = p.colour.ground; g.strokeText(text, side, y + R + down); g.fillStyle = c; g.fillText(text, side, y + R + down); };
      say(FROM[from][0], 15, true, colour[from]); say(number(many) + " igjen", 30, false, p.colour.soft); g.textAlign = "left";
    }
    g.globalAlpha = 1;
  }

  // ---- the two lines of time -------------------------------------------------------------------------------------------------
  function colours() { const probe = el("i"); $("time").append(probe); for (const [key, token] of [["ink", "--ink"], ["soft", "--soft"], ["line", "--line"], ["tint", "--tint"], ["accent", "--accent"], ["ground", "--bg2"], ...Object.entries(FROM).map(([k, v]) => [k, v[1]])]) { probe.style.color = `var(${token})`; colour[key] = getComputedStyle(probe).color; } probe.remove(); }
  function canvas(id) { const c = $(id), dots = Math.min(2, devicePixelRatio || 1), w = c.clientWidth, h = c.clientHeight, g = c.getContext("2d"); if (c.width !== Math.round(w * dots) || c.height !== Math.round(h * dots)) { c.width = Math.round(w * dots); c.height = Math.round(h * dots); } g.setTransform(dots, 0, 0, dots, 0, 0); g.clearRect(0, 0, w, h); return { g, w, h }; }
  const PAD = 10, word = (g, text, x, y, c, bold) => { g.font = (bold ? "600 " : "") + "12px Inter, system-ui, sans-serif"; g.fillStyle = c; g.fillText(text, x, y); };
  function drawLines() {
    { // the period, with a column for each week or month in it, and the day
      const { g, w, h } = canvas("tline"); if (!w) return;
      const n = Math.max(10, Math.floor((w - 2 * PAD) / 7)), key = [A, B, n].join(), at = x => PAD + (x - A) / (B - A) * (w - 2 * PAD), foot = h - 18; if (!bins || bins.key !== key) bins = { key, of: counted(A, B, n) };
      const most = Math.max(6, ...bins.of.map(b => b.storting + b.ministry + b.eu)), wide = (w - 2 * PAD) / n;
      bins.of.forEach((b, i) => { let y = foot; g.globalAlpha = !on || A + (i + .5) * (B - A) / n <= t ? 1 : .35; for (const from of ["ministry", "storting", "eu"]) if (b[from]) { const tall = Math.max(1, Math.sqrt(b[from] / most) * (foot - 8) * Math.sqrt(b[from] / (b.storting + b.ministry + b.eu))); g.fillStyle = colour[from]; g.fillRect(PAD + i * wide, y - tall, wide - 1.5, tall); y -= tall; } });
      g.globalAlpha = 1; g.strokeStyle = colour.line; g.beginPath(); g.moveTo(PAD, foot + .5); g.lineTo(w - PAD, foot + .5); g.stroke();
      const long = (B - A) / 365, step = long < 1.6 ? w < 500 ? 3 : 1 : long < 4 ? 3 : 12; let right = -99;
      for (let y = yearOf(A); y <= yearOf(B); y++) for (let m = 0; m < 12; m += step) { const x = toDay(y + "-" + String(m + 1).padStart(2, "0") + "-01"), q = at(x), text = m ? MONTH_NAMES[m].slice(0, 3) : String(y); if (x >= A && x < B && q > right + 8 && q < w - 34) { word(g, text, q, h - 4, m ? colour.soft : colour.ink, !m); right = q + g.measureText(text).width; } }
      if (today > A && today < B - 2) { g.setLineDash([3, 3]); g.strokeStyle = colour.soft; g.beginPath(); g.moveTo(at(today), 2); g.lineTo(at(today), foot); g.stroke(); g.setLineDash([]); }
      const q = at(t); g.strokeStyle = colour.ink; g.lineWidth = 2; g.beginPath(); g.moveTo(q, 2); g.lineTo(q, foot); g.stroke(); g.fillStyle = colour.accent; g.beginPath(); ring(g, q, foot, 8); g.fill(); g.strokeStyle = colour.ground; g.stroke(); g.lineWidth = 1;
    }
    { // all the years, with the period between two handles
      const { g, w, h } = canvas("tall"), n = Math.max(10, Math.floor((w - 2 * PAD) / 4)), at = x => PAD + x / end * (w - 2 * PAD), foot = h - 14; if (!w) return; if (!whole || whole.n !== n) whole = { n, of: counted(0, end, n).map(b => b.storting + b.ministry + b.eu) };
      const most = Math.max(...whole.of, 1); g.fillStyle = colour.tint; g.fillRect(at(A), 0, at(B) - at(A), foot); g.fillStyle = colour.soft; whole.of.forEach((b, i) => { const tall = Math.sqrt(b / most) * (foot - 4), x = (i + .5) / n * end; g.globalAlpha = x >= A && x <= B ? .95 : .4; g.fillRect(PAD + i * (w - 2 * PAD) / n, foot - tall, 3, tall); }); g.globalAlpha = 1;
      let right = -99; for (let y = 2014; y <= yearOf(end); y++) { const q = at(firstOf(y)); if (q > right + 6 && q < w - 28) { g.font = "11px Inter, system-ui, sans-serif"; g.fillStyle = colour.soft; g.fillText(String(y), q, h - 2); right = q + 26; } }
      for (const x of [A, B]) { g.fillStyle = colour.accent; g.beginPath(); g.roundRect(at(x) - 5, 1, 10, foot - 2, 4); g.fill(); g.strokeStyle = colour.ground; g.beginPath(); g.moveTo(at(x), 7); g.lineTo(at(x), foot - 8); g.stroke(); }
    }
  }

  // ---- in words --------------------------------------------------------------------------------------------------------------
  const actWords = act => { const m = /^(law|forskrift):(\d{4}-\d{2}-\d{2})-(\d+)$/.exec(act || ""); return m ? (m[1] === "law" ? "lov " : "forskrift ") + day(m[2]) + (m[3] === "0" ? "" : " nr. " + m[3]) : ""; };
  const did = e => e.how === "own_day" ? "Ny" : ({ coming: "Endres fra denne dagen", coming_new: "Ny fra denne dagen", coming_repeal: "Oppheves denne dagen" }[e.how] || "Endret") + (e.act ? " ved " + actWords(e.act) : "") + (e.how === "adopted" ? ". Vi kjenner bare dagen den ble vedtatt" : "");
  const at = () => Math.min(t, B - .01), bn = n => pyramidMoney.words.bn(n), total = b => [...b.receivers.values()].reduce((n, g) => n + g[1], 0);
  function said() {
    const b = budgetOn(at()), n = before(days, t) - before(days, A);
    return [el("b", {}, inWords(at())), " · " + number(n) + (n === 1 ? " kjent endring" : " kjente endringer") + " siden " + inWords(A), b ? " · statsbudsjettet for " + b.year + ": " + bn(total(b)) + " mrd. kr" : ""];
  }
  const goTo = n => el("button", { type: "button", class: "lnk", "data-go": n.id }, n.name), dot = from => [el("span", { class: "xdot", style: "--dot:var(" + FROM[from][1] + ");background:var(--dot)" }), " " + FROM[from][0]];
  const note = (...words) => el("p", { class: "xnote" }, words);
  // What the period leaves in the table of the page (the owner, 28 December 2026: the time line narrows the table, and has no list of its own): the rules changed
  // from its start up to the day, and the services that rest on one of them. Each with the newest change and how many there were; null while time is off.
  function rows() {
    if (!on) return null;
    const changed = changedUpTo(t), times = new Map(), out = new Map(); for (let i = before(days, A), z = before(days, Math.min(t, B)); i < z; i++) times.set(events[i].n, (times.get(events[i].n) || 0) + 1);
    if (show !== "tjenester") for (const [n, e] of changed) out.set(n, { e, times: times.get(n), day: toIso(e.day) });
    if (show !== "lover") for (const [n, e] of servicesIn(changed)) out.set(n, { e, law: nodes[e.n], day: toIso(e.day) });
    return out;
  }
  const inPlain = x => x.law ? x.law.name + " er endret" : did(x.e) + (x.times > 1 ? ". " + number(x.times) + " endringer i perioden" : "") + ". " + FROM[x.e.from][0];
  const cell = x => [day(x.day), el("small", {}, x.law ? [goTo(x.law), " er endret"] : [did(x.e) + (x.times > 1 ? ". " + number(x.times) + " endringer i perioden" : ""), " ", el("span", { class: "twho" }, dot(x.e.from))])];
  // The words over the table: what the period is and leaves, and under them what is missing from it.
  function period(found) {
    const services = [...found.values()].filter(x => x.law).length, rules = found.size - services, ahead = B > today + 1, span = " fra " + inWords(A) + " til " + inWords(at());
    return show === "tjenester" ? number(services) + (services === 1 ? " tjeneste" : " tjenester") + " bygger på en lov eller forskrift som " + (ahead ? "endres" : "er endret") + span + "."
      : (rules === 1 ? "1 lov eller forskrift " : number(rules) + " lover og forskrifter ") + (ahead ? "endres" : "er endret") + span + (show !== "lover" ? ", og " + number(services) + (services === 1 ? " tjeneste" : " tjenester") + " bygger på dem." : ".");
  }
  function missing() {
    const ahead = B > today + 1, waiting = waitingIn(A, ahead ? end : at());   // up to the day that is shown, as the rows are
    return [note("For forskrifter kjenner vi bare den siste endringen, og regler som er opphevet siden, er ikke med. Derfor ser eldre år roligere ut enn de var. At noe kom fra EU, vet vi bare for nye forskrifter.", show !== "lover" ? " At loven er endret, betyr ikke at tjenesten er det." : ""),
      waiting ? note(number(waiting) + (waiting === 1 ? " vedtatt endring" : " vedtatte endringer") + (ahead ? "" : " fra perioden") + " er ikke med, for det er ikke bestemt når de begynner å gjelde. ", link("lovendringer", "Se dem under Lovendringer"), ".") : null, note("Kilde: Lovdatas åpne filer, der den nyeste er per " + day(toIso(today)) + ".")].filter(Boolean);
  }
  // Under the picture, when the money is chosen: what the year's figures are not. The figures themselves stand in the picture.
  function moneyNotes() {
    const b = on && show === "penger" ? budgetOn(at()) : null;
    $("tnote").replaceChildren(...(on && show === "penger" ? b ? [note("Budsjettet er det Stortinget vedtok før året begynte. Beløpene er ikke justert for prisstigning, så noe av veksten er bare høyere priser. Hvem som får pengene, er sortert av KI. ", notReviewed()), b.year < 2019 ? note("Før 2019 skiller ikke budsjettet ut skatt fra selskaper, som da står under «Folk betaler direkte», og heller ikke bostøtten.") : null,
      b.off ? note("Tallene for " + b.year + " går ikke helt opp: " + pyramidMoney.words.kr(Math.abs(b.off)) + " skiller inntekter og utgifter i det vi har hentet.") : null, note("Tallene for " + b.year + " er fra " + (b.source === "stortinget" ? "Stortingets budsjettvedtak." : "DFØ, slik Stortinget vedtok budsjettet før året begynte.")), pyramidMoney.words.SOURCES()] : [note("Vi har ikke hentet budsjettene.")] : []).filter(Boolean));
  }
  function lists() { moneyNotes(); if (moved) moved(playing); }

  // ---- one day for the whole picture ------------------------------------------------------------------------------------------
  function follow(settled) {
    const b = on ? budgetOn(at()) : null, key = b ? b.year + "|" + b.part : "";
    if (key !== paidFor || settled && b) { paidFor = key; budgetRiver.at(b, settled); pyramidMoney.at(b); }
    if (turned && inYear !== (b && b.year)) { inYear = b && b.year; turned(); }
    $("stage").style.setProperty("--flow", ((t - A) / (B - A) * 900).toFixed(1)); if (on) $("stage").dataset.time = show; else delete $("stage").dataset.time; $("pyramid").classList.toggle("timed", on);
    pyramidView.through(on ? { paint, money: show === "penger" } : null, playing && !still() ? .0025 : 0); drawLines();
  }
  function marks() {
    $("tplay").replaceChildren(playing ? "Pause" : on && t > A && t < B - .5 ? "Fortsett" : "Spill av", playing || on ? "" : el("span", { class: "tlast" }, " siste år")); $("toff").hidden = !on; const open = $("time").classList.contains("open"); $("tmore").setAttribute("aria-expanded", String(open)); $("tmore").textContent = open ? on ? "Skjul periodene" : "Skjul tidslinjen" : on ? "Periode" : "Vis tidslinjen";
    for (const b of $("tshow").children) b.setAttribute("aria-pressed", String(on && b.dataset.show === show)); periods().forEach(([, a, b], i) => $("tperiods").children[i].setAttribute("aria-pressed", String(a === A && b === B)));
    for (const [id, value, low, high] of [["tday", at(), A, B], ["tfrom", A, 0, end - 30], ["tto", B, 30, end]]) { const r = $(id); r.min = low; r.max = high; r.value = value; r.setAttribute("aria-valuetext", inWords(value)); }
  }
  // Everything that is in words is written when time stands still, and a few times a second while it plays. A screen reader is told only when it stands still.
  function settle(write = true) { marks(); follow(true); $("tnow").replaceChildren(...(on ? said() : ["Spill av hva som har endret seg, eller dra i linjen under. Lovene, pengene og tjenestene følger med."])); $("tsaid").textContent = on ? said().map(p => typeof p === "string" ? p : p.textContent).join("") : ""; lists(); if (write && told) told(); }
  function tick(now) {
    frame = 0; if (!playing) return; const step = Math.min(60, now - (last || now)); last = now;
    t += (B - A) * step / 1000 / Math.min(40, Math.max(12, (B - A) / 365 * 3)); if (t >= B) { t = B; playing = false; settle(); return; }
    follow(false); if (now - wordsAt > 250) { wordsAt = now; $("tnow").replaceChildren(...said()); lists(); } frame = requestAnimationFrame(tick);
  }
  function play() { if (playing) { playing = false; settle(); return; } on = playing = true; last = wordsAt = 0; if (t >= B - .5) t = A; marks(); $("tsaid").textContent = ""; follow(false); $("time").scrollIntoView({ block: "start" }); frame = frame || requestAnimationFrame(tick); }
  function to(x, done) { on = true; playing = false; t = Math.max(A, Math.min(B, x)); if (done) settle(); else { follow(false); marks(); $("tnow").replaceChildren(...said()); } }
  function span(a, b, done) { A = Math.round(Math.max(0, Math.min(a, b - 30, end - 30))); B = Math.round(Math.min(end, Math.max(b, A + 30))); bins = null; to(t, done); }
  function off() { on = playing = false; [, A, B] = periods()[0]; t = B; bins = null; settle(); }

  // The period, the day and what is shown, as they stand in the address, and back again.
  const key = () => on ? [toIso(A), toIso(B), toIso(at()), show].join("_") : null;
  function open(words) {
    if (!events.length || (words || null) === key()) return;
    const [a, b, d, what] = String(words || "").split("_"), good = [a, b, d].every(x => /^\d{4}-\d{2}-\d{2}$/.test(x || "") && !isNaN(Date.parse(x)));
    if (!good) { if (on) { on = playing = false; [, A, B] = periods()[0]; t = B; bins = null; settle(false); } return; }
    A = Math.max(0, Math.min(end - 30, toDay(a))); B = Math.min(end, Math.max(A + 30, toDay(b))); t = Math.max(A, Math.min(B, toDay(d) + .99)); show = SHOW.some(s => s[0] === what) ? what : "alt"; on = true; playing = false; bins = null; settle(false);
  }

  // ---- the controls ----------------------------------------------------------------------------------------------------------
  function drag(id, start, move) { const c = $(id); let held = null; c.addEventListener("pointerdown", e => { c.setPointerCapture(e.pointerId); held = start(e) || {}; move(e, held); }); c.addEventListener("pointermove", e => { if (held) move(e, held); }); for (const over of ["pointerup", "pointercancel"]) c.addEventListener(over, () => { if (held) { held = null; settle(); } }); }
  function shell() {
    const range = (id, words) => el("input", { type: "range", id: "xp-" + id, step: 1, "aria-label": words, class: "tkeys" });
    $("time").replaceChildren(el("div", { class: "trow" }, el("button", { type: "button", class: "btn pri", id: "xp-tplay" }, "Spill av"), el("div", { class: "pchips", id: "xp-tshow", role: "group", "aria-label": "Hva som skal vises" }, SHOW.map(([k, words]) => el("button", { type: "button", class: "pchip", "data-show": k }, words))), el("p", { id: "xp-tnow" }), el("button", { type: "button", class: "btn", id: "xp-toff", hidden: "" }, "Tilbake til i dag"),
        el("button", { type: "button", class: "btn", id: "xp-tmore", "aria-expanded": "false" }, "Vis tidslinjen")),   // seen only where the picture is narrow: the rest is then folded (explore.css)
      el("p", { class: "unseen", role: "status", id: "xp-tsaid" }), el("div", { class: "tdraw" }, range("tday", "Dagen som vises"), el("canvas", { id: "xp-tline", "aria-hidden": "true" })),
      el("div", { class: "trow tpick" }, el("div", { class: "pchips", id: "xp-tperiods", role: "group", "aria-label": "Velg periode" }, periods().map(([words, a, b]) => el("button", { type: "button", class: "pchip", onclick: () => { A = a; B = b; t = A; bins = null; playing = false; play(); } }, words))),
        el("div", { class: "tdraw" }, range("tfrom", "Perioden begynner"), range("tto", "Perioden slutter"), el("canvas", { id: "xp-tall", "aria-hidden": "true" }))));
    $("tmore").addEventListener("click", () => { $("time").classList.toggle("open"); marks(); drawLines(); });
    $("tplay").addEventListener("click", play); $("toff").addEventListener("click", () => { off(); $("tplay").focus({ preventScroll: true }); });
    $("tshow").addEventListener("click", e => { const b = e.target.closest("[data-show]"); if (!b) return; show = b.dataset.show; if (playing) marks(); else { on = true; settle(); } });
    $("tday").addEventListener("input", e => to(+e.target.value, true)); $("tfrom").addEventListener("input", e => span(+e.target.value, B, true)); $("tto").addEventListener("input", e => span(A, +e.target.value, true));
    const where = (id, e, a, b) => { const r = $(id).getBoundingClientRect(); return a + (e.clientX - r.left - PAD) / (r.width - 2 * PAD) * (b - a); };
    drag("tline", () => {}, e => to(where("tline", e, A, B), false));
    drag("tall", e => { const x = where("tall", e, 0, end), near = end * 14 / $("tall").clientWidth; return Math.abs(x - A) < near && Math.abs(x - A) <= Math.abs(x - B) ? { a: true } : Math.abs(x - B) < near ? { b: true } : x > A && x < B ? { x, A, B, t } : Math.abs(x - A) < Math.abs(x - B) ? { a: true } : { b: true }; },
      (e, held) => { const x = where("tall", e, 0, end); if (held.a) span(x, B, false); else if (held.b) span(A, x, false); else { const by = Math.max(-held.A, Math.min(end - held.B, x - held.x)); A = held.A + by; B = held.B + by; t = held.t + by; span(A, B, false); } });
    const again = () => { colours(); drawLines(); }; matchMedia("(prefers-color-scheme: dark)").addEventListener("change", again); new MutationObserver(again).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] }); new ResizeObserver(drawLines).observe($("time")); colours();
  }
  // `tell`: called when the reader has moved, so that the address can say where. `year`: called when the picture shows another year's budget.
  // `rowsMoved`: called when the period leaves other rows in the table, with whether it plays.
  async function start(tell, year, rowsMoved) {
    const box = $("time"); told = tell; turned = year; moved = rowsMoved;
    try {
      const [answer, coming] = await Promise.all([api("/twin-time"), everyRow("/coming-changes").catch(error => { if (error && error.failed) throw error; return { data: [] }; })]);   // a build can be without the list of coming changes
      read(answer.data, coming.data, pyramidView.model()); if (!events.length) { box.hidden = true; return false; }
      shell(); settle(false); return true;
    } catch (error) { if (error && error.failed) box.replaceChildren(notFetched("tidslinjen", () => start(tell, year, rowsMoved))); else box.hidden = true; return false; }
  }
  return { start, open, key, read, budgetOn, changedUpTo, servicesIn, counted, periods, did, get year() { const b = on ? budgetOn(at()) : null; return b ? b.year : null; }, set(a, b, d, what) { A = a; B = b; t = d; if (what) { on = true; show = what; } }, toDay, get events() { return events; }, waitingIn, rows, cell, inPlain, period, missing };
})();
