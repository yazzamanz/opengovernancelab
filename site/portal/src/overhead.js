// ---- "Administrasjon" in the Twin, #utforsk/administrasjon (issue #1088): what the public sector spends, and how much of the pay is administration ----
// One dot is a billion kroner, or a million hours. A dot keeps its place in the line from step to step, so that the same money moves: out of the whole, out of
// the pay, and into what the work is. The figures are SSB's. AI sorted the occupations, and the mark for it stands above the picture and beside the list of them.
// The sum is never called a saving, and never set against the budget the rest of the Twin shows, which is for another year.
const overheadView = (() => {
  const STEPS = ["Alle pengene", "Lønn og resten", "Arbeidet"], WHO = [["all", "Alt offentlig"], ["state", "Staten"], ["local", "Kommuner og fylker"]];
  // What the money goes to that is not pay: the words, the colour, and a note.
  const KINDS = {
    cash: ["Kontanter til folk", "out", "Pensjon, trygd og stønader."], sent_on: ["Sendt videre", "out", ""], subsidies: ["Støtte til næringslivet", "out", ""],
    bought: ["Kjøp av varer og tjenester", "buy", "Også konsulenter, lokaler og IT-systemer. Noe av det er administrasjon, men SSB skiller det ikke ut."], invested: ["Investeringer", "buy", "Bygg, vei, bane og utstyr."],
    bought_in_kind: ["Tjenester kjøpt til folk", "buy", "Det offentlige betaler andre for dem, som legetjenester og medisiner."], interest: ["Renter og leie av grunn", "buy", ""] };
  const NOTES = { folk: "Behandling, omsorg, undervisning, politi og dom. Arbeid som trenger folk og et personlig ansvar i lang tid.", fag: "Ingeniører, laboratorier og andre fagfolk.", drift: "Renhold, kjøkken, vaktmester og transport.",
    sak: "Rommer også fagfolk i tilsyn og departementer.", ledelse: "Ledere på alle nivåer.", stotte: "Mye likt arbeid i alle virksomheter.", ukjent: "SSB kjenner ikke yrket." };
  const RINGS = { admin: "Administrasjon", people: "Resten av lønnen", out: "Sendes videre", buy: "Kjøp, bygg og renter" };
  const COLOUR = { folk: "people", fag: "craft", drift: "craft", ukjent: "buy" };
  const share = (part, whole) => Math.round(part / whole * 100), count = n => number(Math.round(n));

  // The figures of one part of the public sector, or of all of it, with the groups of work added up.
  function model(data, who) {
    const parts = who === "all" ? ["state", "local"] : [who], money = data.million_kroner[who], sum = (list, of) => list.reduce((n, x) => n + of(x), 0);
    const groups = data.groups.map(g => ({ ...g, kroner: sum(parts, p => data.work[p][g.id].million_kroner) / 1000, hours: sum(parts, p => data.work[p][g.id].million_hours), people: sum(parts, p => data.work[p][g.id].full_time) }));
    const admin = groups.filter(g => g.administration), all = key => sum(groups, g => g[key]), of = key => sum(admin, g => g[key]);
    return { who, money: Object.fromEntries(Object.entries(money).map(([k, v]) => [k, v / 1000])), groups, admin: { kroner: of("kroner"), hours: of("hours"), people: of("people") }, all: { kroner: all("kroner"), hours: all("hours"), people: all("people") } };
  }
  const noteOf = (m, kind) => kind !== "sent_on" ? KINDS[kind][2] : m.money.to_local && m.who === "state" ? count(m.money.to_local) + " milliarder av dette går til kommuner og fylker. Mye av det blir lønn der, og er derfor ikke bare penger ut." : "Til organisasjoner, andre land og andre mottakere.";

  // What the picture says at a step, in words: a heading, a line, and a line under it. The same words stand there for one who does not see the dots.
  function says(m, step, hours) {
    if (step === 0) return [count(m.money.total) + " milliarder kroner", "Hver prikk er én milliard.", "Oransje er administrasjon. Blått er resten av lønnen. Grønt er penger som sendes videre. Grått er kjøp, bygg og renter."];
    if (step === 1) return [share(m.money.wages, m.money.total) + " prosent er lønn", count(m.money.wages) + " milliarder er lønn, og " + count(m.admin.kroner) + " av dem er administrasjon.", count(m.money.cash) + " milliarder går rett til folk som pensjon, trygd og stønader."];
    const key = hours ? "hours" : "kroner", unit = hours ? " millioner timer" : " milliarder", folk = m.groups.find(g => g.id === "folk");
    return [count(m.admin[key]) + unit + " er administrasjon", "Det er " + share(m.admin[key], m.all[key]) + " prosent av " + (hours ? "timene" : "lønnen") + ". " + count(folk[key]) + unit + " går til arbeid med mennesker.", "Dette er området vi kan lete i, ikke en mulig innsparing."];
  }
  // The bunches of dots at a step: how many, what they are, and where they stand in a wide and in a narrow picture.
  function bunches(m, step, hours, small) {
    const kinds = Object.keys(KINDS).filter(k => m.money[k] !== undefined), whole = n => Math.max(0, Math.round(n)), admin = whole(m.admin.kroner), wages = whole(m.money.wages);
    if (step === 0) return [{ id: "admin", name: "Administrasjon", colour: "admin", value: m.admin.kroner, dots: admin, note: "Ledelse, saksbehandling og kontor." }, { id: "wages", name: "Resten av lønnen", colour: "people", value: m.money.wages - m.admin.kroner, dots: wages - admin, note: "Mest arbeid med mennesker." },
      ...kinds.map(k => ({ id: k, name: KINDS[k][0], colour: KINDS[k][1], value: m.money[k], dots: whole(m.money[k]), note: noteOf(m, k) }))];
    if (step === 1) {
      const at = small ? { wages: [0.5, 0.11], cash: [0.27, 0.37], sent_on: [0.25, 0.64], subsidies: [0.2, 0.87], bought: [0.76, 0.36], invested: [0.76, 0.6], bought_in_kind: [0.55, 0.86], interest: [0.84, 0.83] }
        : { wages: [0.53, 0.43], cash: [0.14, 0.34], sent_on: [0.335, 0.66], subsidies: [0.335, 0.17], bought: [0.75, 0.25], invested: [0.91, 0.38], bought_in_kind: [0.75, 0.7], interest: [0.9, 0.78] };
      return [{ id: "wages", name: "Lønn til ansatte", colour: "people", value: m.money.wages, dots: wages, core: admin, note: "Den oransje kjernen er administrasjon: " + count(m.admin.kroner) + " milliarder." }, ...kinds.map(k => ({ id: k, name: KINDS[k][0], colour: KINDS[k][1], value: m.money[k], dots: whole(m.money[k]), note: noteOf(m, k) }))].map(b => ({ ...b, at: at[b.id] }));
    }
    const at = small ? { folk: [0.5, 0.2], fag: [0.2, 0.45], drift: [0.8, 0.45], sak: [0.5, 0.63], ledelse: [0.2, 0.82], stotte: [0.8, 0.82] } : { folk: [0.27, 0.4], fag: [0.49, 0.22], drift: [0.49, 0.62], sak: [0.7, 0.42], ledelse: [0.87, 0.24], stotte: [0.87, 0.65] };
    const key = hours ? "hours" : "kroner";   // the administration first: its dots are the first ones of the pay, and of the whole
    return [...m.groups.filter(g => g.administration), ...m.groups.filter(g => !g.administration)].filter(g => at[g.id]).map(g => ({ id: g.id, name: g.title, colour: g.administration ? "admin" : COLOUR[g.id], value: g[key], dots: whole(g[key]), note: NOTES[g.id], at: at[g.id] }));
  }
  const spoken = (m, b, step, hours) => count(b.value) + (step === 2 && hours ? " millioner timer" : " milliarder kroner") + ", " + (step === 2 ? share(b.value, m.all[hours ? "hours" : "kroner"]) + " prosent av " + (hours ? "timene" : "lønnen") : share(b.value, m.money.total) + " prosent av alt") + ".";

  const badge = data => el("span", { class: "tag warn" }, "✦ " + data.mark);
  // The occupations that make up the most of the administration, and every occupation with its group behind a press.
  function occupations(data) {
    const admin = new Set(data.groups.filter(g => g.administration).map(g => g.id)), title = Object.fromEntries(data.groups.map(g => [g.id, g.title])), by = [...data.occupations].sort((a, b) => b.million_kroner - a.million_kroner), first = by.filter(o => admin.has(o.group_id)), total = first.reduce((n, o) => n + o.million_kroner, 0);
    const row = o => el("tr", {}, el("th", { scope: "row" }, o.title), el("td", {}, title[o.group_id]), el("td", { class: "num" }, count(o.full_time)), el("td", { class: "num" }, number(Math.round(o.million_kroner / 100) / 10)));
    const rows = (list, label) => el("div", { class: "scroll", tabindex: "0", role: "region", "aria-label": label }, el("table", { class: "oh-table" }, el("thead", {}, el("tr", {}, ["Yrke", "Gruppe", "Årsverk", "Milliarder kroner"].map((h, i) => el("th", { scope: "col", class: i > 1 ? "num" : null }, h)))), el("tbody", {}, list.map(row))));
    return el("section", { "aria-label": "Yrkene" }, el("h2", {}, "Hvem gjør det administrative arbeidet?"), el("p", {}, badge(data)),
      el("p", {}, "Yrket «" + first[0].title + "» er alene " + share(first[0].million_kroner, total) + " prosent av administrasjonen. Navnet sier lite om hva hver enkelt gjør."), rows(first.slice(0, 6), "De seks største yrkene i administrasjonen"),
      el("details", {}, el("summary", {}, "Se alle de " + by.length + " yrkene og hvilken gruppe de står i"), rows(by, "Alle yrkene")));
  }
  function services(data) {
    if (!data.services.length) return null;
    return el("section", { "aria-label": "Tjenestene" }, el("h2", {}, "Administrasjon i seks tjenester".replace("seks", { 1: "én", 2: "to", 3: "tre", 4: "fire", 5: "fem", 6: "seks" }[data.services.length])),
      el("p", {}, "Tjenestene teller på ulike måter, så andelene kan ikke sammenlignes. Der saksbehandling er selve tjenesten, betyr en høy andel ikke at arbeidet er unødvendig."),
      el("ul", { class: "oh-services" }, data.services.map(s => el("li", {}, el("b", {}, s.title), el("span", { class: "oh-share" }, share(s.administration, s.full_time) + " %"), el("span", { class: "oh-track", "aria-hidden": "true" }, el("i", { style: "width:" + s.administration / s.full_time * 100 + "%" })),
        el("small", {}, count(s.administration) + " av " + count(s.full_time) + " årsverk i " + s.year + ". " + (s.note ? s.note + " " : ""), outside(s.url, "SSB tabell " + s.table), el("details", {}, el("summary", {}, "Hva er talt med?"), s.counted.join(" · ")))))));
  }
  const limits = (data, m) => el("section", { "aria-label": "Forbehold" }, el("h2", {}, "Det bildet ikke sier"), el("ul", {}, [
    count(m.admin.kroner) + " milliarder er ikke en mulig innsparing. Det er størrelsen på området vi kan lete i.", "Ledelse er regnet med. Uten ledelse er summen " + count(m.admin.kroner - m.groups.find(g => g.id === "ledelse").kroner) + " milliarder.",
    "Papirarbeidet sykepleiere, lærere og andre gjør selv, er ikke med.", "Konsulenter, lokaler og IT-systemer er ikke lønn, og er ikke med.", "Tallene gjelder " + data.year + ". Resten av Tvillingen viser statsbudsjettet for et annet år, og tallene kan ikke trekkes fra hverandre."].map(t => el("li", {}, t))),
    el("p", { class: "xnote" }, "Kilder: ", data.tables.map((t, i) => [i ? ", " : "", outside(t.url, "SSB tabell " + t.table), " (" + t.of + ")"]), "."));

  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  // The picture and its buttons. `now` holds what the reader has chosen.
  function draw(node, data) {
    const now = { step: 0, who: "all", hours: false }, canvas = el("canvas", { tabindex: "0", role: "application", "aria-label": "Prikker for pengene det offentlige brukte i " + data.year + ". Bruk piltastene for å gå fra gruppe til gruppe. De samme tallene står i teksten ved siden av." });
    const play = el("button", { type: "button", class: "oh-play" }, "Spill av"), tip = el("div", { class: "oh-say", "aria-live": "polite" }), limit = el("div", {}), lead = el("p", { class: "oh-lead" });
    const set = (label, list, press) => { const buttons = list.map((words, i) => el("button", { type: "button", onclick: () => { stop(); press(i); } }, words)); return { buttons, node: el("div", { class: "oh-set", role: "group", "aria-label": label }, buttons) }; };
    const steps = set("Velg trinn", STEPS, i => go(i)), who = set("Hvem", WHO.map(w => w[1]), i => { now.who = WHO[i][0]; change(); }), unit = set("Kroner eller timer", ["Kroner", "Timer"], i => { now.hours = i === 1; change(); });
    node.replaceChildren(el("h2", { class: "oh-title" }, "Hvor mye av pengene er administrasjon?"), el("p", { class: "oh-marks" }, badge(data)), lead, el("div", { class: "oh-bar" }, play, steps.node, who.node, unit.node), el("div", { class: "oh-stage" }, canvas, tip), el("div", { class: "oh-text" }, occupations(data), services(data) || "", limit));
    const g = canvas.getContext("2d"), TOKENS = { ink: "--ink", soft: "--soft", ground: "--bg2", people: "--law", craft: "--reg", admin: "--svc", out: "--gives", buy: "--ghost" }, TURN = Math.PI * (3 - Math.sqrt(5));
    let m = model(data, now.who), W = 0, H = 0, colour = {}, dots = [], groups = [], picked = null, frame = 0, before = 0, next = 0;
    const small = () => W < 760, middle = () => small() ? W * 0.45 + 14 : H / 2;   // on a phone the whole stands at the top, with the names under it
    const colours = () => { const probe = el("i"); canvas.after(probe); for (const [k, token] of Object.entries(TOKENS)) { probe.style.color = "var(" + token + ")"; colour[k] = getComputedStyle(probe).color; } probe.remove(); };
    // Where every dot is going. A bunch is a disc filled from the middle, and the whole is one disc with the bunches as rings.
    function layout(jump) {
      groups = bunches(m, now.step, now.hours, small()); const total = groups.reduce((n, b) => n + b.dots, 0), all = Math.min(H * 0.44, W * 0.45), gap = now.step === 0 ? all / Math.sqrt(total) : (now.step === 2 ? (small() ? 3.8 : 5.3) * (now.hours ? 0.78 : 1) : (small() ? 2.3 : Math.min(4.3, W / 306))), to = [];
      let i = 0;
      for (const b of groups) {
        const from = i; b.x = now.step ? b.at[0] * W : W / 2; b.y = now.step ? b.at[1] * H : middle();
        for (let k = 0; k < b.dots; k++, i++) { const n = now.step ? k : i, r = gap * Math.sqrt(n + 0.5), a = n * TURN; to.push([b.x + r * Math.cos(a), b.y + r * Math.sin(a), b, k < (b.core || 0) ? "admin" : b.colour]); }
        b.inner = now.step ? 0 : gap * Math.sqrt(from); b.outer = gap * Math.sqrt(now.step ? b.dots : i);
      }
      while (dots.length < to.length) dots.push({ x: W / 2, y: middle(), a: 0, r: 1, c: "ground" });
      dots.forEach((d, k) => { const t = to[k], at = jump ? 1 : 0; Object.assign(d, { fromX: d.x, fromY: d.y, fromA: d.a, fromR: d.r, was: d.c, x1: t ? t[0] : d.x, y1: t ? t[1] : d.y, a1: t ? 1 : 0, r1: Math.max(1.2, gap * 0.68), b: t ? t[2] : null, c: t ? t[3] : d.c, wait: (k % 97) / 97 * 0.28 + k / dots.length * 0.25, t: at }); });
      wake();
    }
    const write = (words, x, y, size, fill, bold, side) => { g.font = (bold ? "600 " : "400 ") + size + "px Inter, system-ui, sans-serif"; g.textAlign = side || "center"; g.lineWidth = 4; g.lineJoin = "round"; g.strokeStyle = colour.ground; g.strokeText(words, x, y); g.fillStyle = fill; g.fillText(words, x, y); };
    const lines = (words, size, width) => { g.font = "600 " + size + "px Inter, system-ui, sans-serif"; const out = [""]; for (const w of words.split(" ")) { const last = out[out.length - 1], longer = last ? last + " " + w : w; if (last && g.measureText(longer).width > width) out.push(w); else out[out.length - 1] = longer; } return out; };
    function paint(time) {
      frame = 0; const dt = Math.min(60, time - (before || time)) / 1000; before = time; let moving = false; const by = new Map();
      if (!canvas.isConnected) return;
      for (const d of dots) {
        if (d.t < 1) { d.t = Math.min(1, d.t + dt / 1.25); const u = Math.max(0, Math.min(1, (d.t - d.wait) / 0.47)), e = u * u * (3 - 2 * u); d.x = d.fromX + (d.x1 - d.fromX) * e; d.y = d.fromY + (d.y1 - d.fromY) * e; d.a = d.fromA + (d.a1 - d.fromA) * e; d.r = d.fromR + (d.r1 - d.fromR) * e; d.shown = e > 0.4 ? d.c : d.was; moving = true; }
        if (d.t >= 1) { d.x = d.x1; d.y = d.y1; d.a = d.a1; d.r = d.r1; d.shown = d.c; }
        if (d.a < 0.02) continue; const key = d.shown + "|" + (picked && d.b !== picked ? 0.25 : 1); if (!by.has(key)) by.set(key, []); by.get(key).push(d);
      }
      g.clearRect(0, 0, W, H);
      for (const [key, list] of by) { const [c, a] = key.split("|"); g.fillStyle = colour[c]; g.globalAlpha = Number(a); g.beginPath(); for (const d of list) { g.moveTo(d.x + d.r, d.y); g.arc(d.x, d.y, d.r, 0, 7); } g.fill(); } g.globalAlpha = 1;
      const size = small() ? 13 : 15, key = now.hours ? "hours" : "kroner", unit = now.step === 2 && now.hours ? " mill. timer" : " mrd. kr";
      if (now.step) for (const b of groups) { const words = lines(b.name, size, small() ? 116 : W < 1000 ? 128 : 190), y = b.y + b.outer + size + 5; words.forEach((w, i) => write(w, b.x, y + i * size * 1.2, size, colour.ink, true)); write(count(b.value) + unit, b.x, y + words.length * size * 1.2, small() ? 13 : 14, colour.soft); }
      const rings = now.step ? [] : ["admin", "people", "out", "buy"].map(c => groups.filter(b => b.colour === c)).filter(of => of.length), moneyOf = of => count(of.reduce((n, b) => n + b.value, 0)) + " mrd. kr";
      if (small()) rings.forEach((of, i) => { const y = middle() + groups[groups.length - 1].outer + 46 + i * 38; g.fillStyle = colour[of[0].colour]; g.beginPath(); g.arc(30, y - 5, 7, 0, 7); g.fill(); write(RINGS[of[0].colour], 48, y, 15, colour.ink, true, "left"); write(moneyOf(of), W - 20, y, 15, colour.soft, false, "right"); });
      else if (rings.length && W > 900) {   // the four colours by name, each with a line to its ring
        const all = groups[groups.length - 1].outer, x = W / 2 + all + 46;
        rings.forEach((of, i) => { const r = (of[0].inner + of[of.length - 1].outer) / 2, y = middle() + all * (0.05 - i * 0.25), from = W / 2 + Math.sqrt(Math.max(0, r * r - (y - middle()) ** 2));
          for (const [ink, width] of [[colour.ground, 4], [colour.ink, 1.3]]) { g.strokeStyle = ink; g.lineWidth = width; g.beginPath(); g.moveTo(from, y); g.lineTo(x - 8, y); g.stroke(); } g.fillStyle = colour.ink; g.beginPath(); g.arc(from, y, 3.5, 0, 7); g.fill();
          write(RINGS[of[0].colour], x, y - 2, 15, colour.ink, true, "left"); write(moneyOf(of), x, y + 16, 14, colour.soft, false, "left"); });
      }
      if (now.step === 2 && !small()) { write("Administrasjon", W * 0.785, 26, 17, colour.ink, true); write(count(m.admin[key]) + unit + ", " + share(m.admin[key], m.all[key]) + " % av " + (now.hours ? "timene" : "lønnen"), W * 0.785, 47, 14, colour.soft); g.strokeStyle = colour.admin; g.setLineDash([3, 4]); g.lineWidth = 1.3; g.beginPath(); g.moveTo(W * 0.605, 20); g.lineTo(W * 0.605, H - 24); g.stroke(); g.setLineDash([]); }
      if (picked) { g.strokeStyle = colour.ink; g.lineWidth = 1.5; for (const r of now.step ? [picked.outer + 6] : [picked.inner, picked.outer]) if (r) { g.beginPath(); g.arc(picked.x, picked.y, r, 0, 7); g.stroke(); } }
      if (next && time > next) { if (now.step < 2) { go(now.step + 1); next = performance.now() + 4500; } else next = 0; mark(); }
      if (moving || next) wake();
    }
    const wake = () => { if (!frame) frame = requestAnimationFrame(paint); };
    function say() { const words = picked ? [picked.name, spoken(m, picked, now.step, now.hours), picked.note] : says(m, now.step, now.hours); tip.replaceChildren(el("h3", {}, words[0]), ...words.slice(1).filter(Boolean).map(w => el("p", {}, w))); }
    function mark() {
      steps.buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(i === now.step))); who.buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(WHO[i][0] === now.who)));
      unit.buttons.forEach((b, i) => b.setAttribute("aria-pressed", String((i === 1) === now.hours))); unit.node.hidden = now.step !== 2; play.textContent = next ? "Pause" : "Spill av";
    }
    const part = who => { const of = model(data, who); return share(of.admin.kroner, of.all.kroner); };
    function change(jump) {
      m = model(data, now.who); picked = null; if (now.step < 2) now.hours = false;
      lead.replaceChildren(el("strong", {}, "Administrasjon er " + count(m.admin.kroner) + " av " + count(m.all.kroner) + " milliarder i lønn, eller " + share(m.admin.kroner, m.all.kroner) + " prosent. "), now.who === "all" ? "I staten er andelen " + part("state") + " prosent, i kommuner og fylker " + part("local") + ". " : now.who === "state" ? "Sykehusene er regnet med i staten. " : "", "Resten av lønnen går mest til arbeid med mennesker. Tallene er for " + data.year + ".");
      limit.replaceChildren(limits(data, m)); layout(jump || still()); say(); mark();
    }
    function go(step) { now.step = step; change(); }
    function stop() { next = 0; }
    play.addEventListener("click", () => { if (next) { stop(); mark(); return; } go(0); next = performance.now() + 3200; mark(); wake(); });
    const under = e => { const box = canvas.getBoundingClientRect(), x = e.clientX - box.left, y = e.clientY - box.top; return groups.find(b => { const r = Math.hypot(x - b.x, y - b.y); return now.step ? r < Math.max(24, b.outer + 6) : r >= b.inner && r < b.outer; }) || null; };
    canvas.addEventListener("pointermove", e => { canvas.style.cursor = under(e) ? "pointer" : ""; });
    canvas.addEventListener("click", e => { stop(); const b = under(e); picked = b === picked ? null : b; say(); mark(); wake(); });
    canvas.addEventListener("keydown", e => {
      const by = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key]; if (e.key === "Escape" && picked) { e.stopPropagation(); picked = null; } else if (by) { e.preventDefault(); stop(); const i = groups.indexOf(picked); picked = groups[i < 0 ? 0 : (i + by + groups.length) % groups.length]; } else return;
      say(); mark(); wake();
    });
    let first = true;
    new ResizeObserver(() => {
      if (!canvas.clientWidth || canvas.clientWidth === W && canvas.clientHeight === H) return;
      const sharp = Math.min(2, devicePixelRatio || 1); W = canvas.clientWidth; H = canvas.clientHeight; canvas.width = Math.round(W * sharp); canvas.height = Math.round(H * sharp); g.setTransform(sharp, 0, 0, sharp, 0, 0); const at = picked && picked.id; layout(true); picked = groups.find(b => b.id === at) || null;
      if (first) { first = false; if (still()) go(2); else { next = performance.now() + 2600; mark(); wake(); } }
    }).observe(canvas);
    const again = () => { colours(); wake(); }; matchMedia("(prefers-color-scheme: dark)").addEventListener("change", again); new MutationObserver(again).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    colours(); change(true);
  }
  let there = false, asking = false;
  // Fetches the figures the first time the reader opens the view. What was not fetched is said, with a way to try again.
  async function open(node) {
    if (there || asking) return; asking = true;
    node.replaceChildren(el("p", { class: "xnote", role: "status" }, "Henter tallene …"));
    try { const { data } = await api("/overhead"); draw(node, data); there = true; }
    catch (error) { node.replaceChildren(error && error.failed ? notFetched("tallene for administrasjon", () => open(node)) : el("p", { class: "xnote" }, "Tallene for administrasjon er ikke med i denne utgaven.")); }
    asking = false;
  }
  return { open, model, says, bunches, spoken };
})();
