// ---- the state budget as a river (the owner, 26 December 2026) ------------------------------------------------------------
// The view "Budsjett" in Utforsk: where the state's money comes from on the left, through the treasury, and who gets it on the
// right. A band is as wide as its amount. Pressing a group shows what it pays in and what it gets. The figures are the build's own
// (statebudget.py), and each krone is counted once, with the first who gets it, so the two sides are equal. That sorting is made by
// AI and is not checked, and the page says so. The picture is for the eye: every name in it is a button, and the panel has the same
// as tables. It lives inside #xp (explore.js), at #utforsk/budsjett; its ids begin with "xp-r".
const budgetRiver = (() => {
  // The rows of the picture: one or more of the build's groups each. `who` ties what a group pays in to what it gets.
  const FROM = [
    { id: "people", title: "Folk betaler direkte", of: ["tax_people", "social_security"], who: "people" },
    { id: "buying", title: "Moms og avgifter", of: ["vat", "fees"] },
    { id: "employers", title: "Arbeidsgivere", of: ["employers"], who: "business" },
    { id: "companies", title: "Selskaper", of: ["tax_companies"], who: "business" },
    { id: "own", title: "Staten selv", of: ["returns", "other"] },
    { id: "fund", title: "Oljefondet", of: ["fund"] }];
  const TO = [
    { id: "pension", title: "Pensjonister", of: ["pension"], who: "people" }, { id: "sick", title: "Syke og uføre", of: ["sick"], who: "people" }, { id: "families", title: "Barnefamilier", of: ["families"], who: "people" },
    { id: "learning", title: "Arbeidssøkere og studenter", of: ["jobless", "students"], who: "people" }, { id: "home", title: "Strøm- og bostøtte", of: ["power", "housing"], who: "people" },
    { id: "kommuner", title: "Kommuner og fylker", of: ["kommuner"] }, { id: "hospitals", title: "Sykehus", of: ["hospitals"] }, { id: "care", title: "Leger, tannleger, medisin", of: ["care"] },
    { id: "schools", title: "Universiteter og skoler", of: ["schools"] }, { id: "state", title: "Politi, Nav og resten av staten", of: ["state"] }, { id: "defence", title: "Forsvaret", of: ["defence"] },
    { id: "roads", title: "Vei, bane og reiser", of: ["roads"] }, { id: "abroad", title: "Ukraina og andre land", of: ["abroad"] }, { id: "business", title: "Bedrifter og bønder", of: ["business", "farming"], who: "business" },
    { id: "rest", title: "Kultur, renter og andre", of: ["associations", "lenders", "others"] }];
  // Both ways for one group. `with`: what others pay too. `through`: what goes to services the group uses, and not to the group.
  const WHO = {
    people: { title: "Folk", pays: "Folk betaler inn direkte", gets: "Folk får rett fra staten", with: ["vat", "fees"], withWords: "Betales av både folk, bedrifter og andre", through: ["kommuner", "hospitals", "care", "schools"], throughWords: "Går til tjenester folk bruker",
      note: "Summene gjelder alle i landet samlet, ikke én person. Budsjettet sier ikke hvor mye av momsen og avgiftene folk betaler, og ikke hvem som bruker tjenestene." },
    business: { title: "Bedrifter og arbeidsgivere", pays: "Arbeidsgivere og selskaper betaler inn", gets: "Bedrifter og bønder får", with: ["vat", "fees"], withWords: "Betales av både folk, bedrifter og andre", through: [],
      note: "Arbeidsgivere er også kommuner, sykehus og organisasjoner. Budsjettet sier ikke hvor mye hver av dem betaler. Staten kjøper også varer og tjenester fra bedrifter. De kjøpene er ikke skilt ut i budsjettet." } };
  const $ = id => document.getElementById("xp-" + id), NS = "http" + "://www.w3.org/2000/svg", GATE = 52;
  const draw = (tag, more) => { const e = document.createElementNS(NS, tag); for (const key in more) e.setAttribute(key, more[key]); return e; };
  let box = null, paid = null, rows = { from: [], to: [] }, chosen = null, who = null, on = { from: true, to: true }, asked = null;
  const { bn, change, key, kr, off, part, table, NOT_MORE, SOURCES } = pyramidMoney.words;
  const sum = (some, year) => some.reduce((all, r) => all + r[year], 0), all = year => sum(rows.to, year);

  // ---- the figures, and where each row stands --------------------------------------------------------------------------------
  function read(budget) {
    paid = budget && (budget.receivers || []).length ? budget : null; chosen = who = asked = null;
    const made = (list, groups, side) => {
      const left = new Set(groups.map(g => g.id)), out = list.map(r => { const own = r.of.map(id => groups.find(g => g.id === id)).filter(Boolean); own.forEach(g => left.delete(g.id)); return { ...r, side, own }; });
      for (const id of left) { const g = groups.find(o => o.id === id); out.push({ id, title: g.title, of: [id], side, own: [g] }); }   // a group this page does not know yet stands by itself, so that nothing is left out
      return out.map(r => ({ ...r, before: sum(r.own, "before"), now: sum(r.own, "now") })).filter(r => r.now || r.before);
    };
    rows = paid ? { from: made(FROM, paid.income.filter(g => g.counted), "from"), to: made(TO, paid.receivers, "to") } : { from: [], to: [] };
  }
  // The places in a wide picture. `k`: height for each krone, as large as the names leave room for. A row has room for its band or its name, the one that is larger.
  function wide(W, H) {
    const total = Math.max(all("now"), sum(rows.from, "now")), wideAt = Math.min(W, 1240), x0 = (W - wideAt) / 2, left = Math.max(168, Math.min(230, wideAt * 0.22)), right = Math.max(236, Math.min(330, wideAt * 0.31)), head = 34;
    const need = (list, k, least) => list.reduce((n, r) => n + Math.max(r.now * k, least), 0) + 5 * (list.length - 1), room = H - head - 8;
    let k = (room - 128) / total; while (k > 0 && (need(rows.to, k, 38) > room || need(rows.from, k, 56) > room)) k *= 0.98;
    const deep = total * k, gate = [x0 + left + (wideAt - left - right) / 2 - GATE / 2, head + 128 + (room - 128 - deep) / 2];
    const stand = (list, least) => { const gap = (room - need(list, k, least)) / Math.max(1, list.length - 1) + 5; let y = head, at = gate[1]; return list.map(r => { const h = r.now * k, slot = Math.max(h, least), p = { r, h, y: y + (slot - h) / 2, mid: y + slot / 2, slot, at }; y += slot + gap; at += h; return p; }); };
    return { k, deep, gate, left: x0 + left, right: x0 + wideAt - right, x0, x1: x0 + wideAt, from: stand(rows.from, 56), to: stand(rows.to, 38), H };
  }
  // On a phone the money runs down a trunk at the left, and each row is a branch with its name beside it.
  function narrow(W) {
    const total = Math.max(all("now"), sum(rows.from, "now")), x0 = 12, k = Math.min(140, W * 0.34) / total, step = 62, head = 30, arm = x0 + total * k + 30;
    const gate = on.from ? head + rows.from.length * step + 14 : head; let x = x0;
    const from = rows.from.map((r, i) => { const h = r.now * k, p = { r, h, x, mid: head + i * step + step / 2 }; x += h; return p; });
    x = x0 + total * k; const start = gate + 44 + 30;
    const to = rows.to.map((r, i) => { const h = r.now * k; x -= h; return { r, h, x, mid: start + i * step + step / 2 }; });
    return { k, x0, across: total * k, gate, arm, from, to, H: on.to ? start + rows.to.length * step + 8 : gate + 52 };
  }

  // ---- the picture ----------------------------------------------------------------------------------------------------------
  const colour = side => side === "from" ? "var(--inn)" : "var(--ut)";
  const lit = r => chosen ? chosen === r : who ? r.who === who : true;
  const amounts = r => `${bn(r.before)} → ${bn(r.now)}`;
  // The band ends in a bar: filled for the amount in both years, striped for what is more than the year before, an empty dashed box for what is less.
  function bar(x, y, across, r, k) {
    const c = colour(r.side), out = [], same = Math.min(r.now, r.before) * k, more = (r.now - r.before) * k;
    out.push(draw("rect", { x, y, width: across, height: Math.max(same, 0.5), fill: c }));
    if (more > 0.4) out.push(draw("rect", { x, y: y + same, width: across, height: more, fill: `url(#xp-r${r.side})`, stroke: c, "stroke-width": 0.75 }));
    if (more < -0.4) out.push(draw("rect", { x: x + 0.5, y: y + same, width: across - 1, height: -more, fill: "none", stroke: c, "stroke-dasharray": "3 2" }));
    return out;
  }
  function stripes(side) {
    const p = draw("pattern", { id: "xp-r" + side, width: 6, height: 6, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" });
    p.append(draw("rect", { width: 6, height: 6, fill: "var(--bg2)" }), draw("rect", { width: 3, height: 6, fill: colour(side) })); return p;
  }
  function label(p, style) {
    const r = p.r;
    return el("button", { type: "button", class: `rname ${r.side}${lit(r) ? "" : " dim"}`, "data-rr": r.side + ":" + r.id, "aria-pressed": String(chosen === r), style }, el("b", {}, r.title), el("span", {}, `${amounts(r)} (${change(r.now, r.before)})`), el("small", {}, part(r.now, all("now")) + " av alt"));
  }
  // The pyramid that rules over the money, over the treasury: the four layers, as in the view beside this one.
  function pyramid(x, top, high, half) {
    const cut = [0, 0.28, 0.62, 0.78, 1];
    return ["--law", "--reg", "--ok", "--svc"].map((token, i) => { const a = cut[i] + (i ? 0.02 : 0), b = cut[i + 1] - 0.02, w = half * a, v = half * b, y = top + high * a, z = top + high * b;
      return draw("path", { d: `M${x - w} ${y}A${w} ${w * 0.16} 0 0 0 ${x + w} ${y}L${x + v} ${z}A${v} ${v * 0.16} 0 0 1 ${x - v} ${z}Z`, fill: `var(${token})`, opacity: 0.7 }); });
  }
  function paint() {
    const stage = $("rstage"); if (!stage || !paid) return;
    const W = stage.clientWidth; if (!W) return;
    const small = W < 640, H = small ? 0 : Math.max(690, $("rbody").clientHeight - $("rtop").offsetHeight), at = small ? narrow(W) : wide(W, H), high = small ? at.H : H;
    const svg = draw("svg", { width: W, height: high, viewBox: `0 0 ${W} ${high}`, "aria-hidden": "true", focusable: "false" }), names = [], defs = draw("defs", {}); defs.append(stripes("from"), stripes("to")); svg.append(defs);
    const band = (p, d) => svg.append(draw("path", { d, fill: colour(p.r.side), opacity: lit(p.r) ? 0.42 : 0.1, "data-rr": p.r.side + ":" + p.r.id })), said = `${bn(all("now"))} mrd. kr`;
    if (small) {
      const end = at.arm, trunk = [at.gate, at.gate + 44];
      if (on.from) for (const p of at.from) { const y = p.mid - p.h / 2, z = p.mid + p.h / 2; band(p, `M${p.x} ${trunk[0]}V${y + Math.min(p.h, 10)}Q${p.x} ${y} ${p.x + Math.min(p.h, 10)} ${y}H${end}V${z}H${p.x + p.h}V${trunk[0]}Z`); }
      if (on.to) for (const p of at.to) { const y = p.mid - p.h / 2, z = p.mid + p.h / 2; band(p, `M${p.x + p.h} ${trunk[1]}V${y}H${end}V${z}H${p.x + Math.min(p.h, 10)}Q${p.x} ${z} ${p.x} ${z - Math.min(p.h, 10)}V${trunk[1]}Z`); }
      for (const p of [...(on.from ? at.from : []), ...(on.to ? at.to : [])]) { svg.append(...bar(end, p.mid - p.h / 2, 8, p.r, at.k)); names.push(label(p, `left:${end + 14}px;right:0;top:${p.mid - 31}px;height:62px`)); }
      svg.append(draw("rect", { x: at.x0 - 6, y: trunk[0], width: at.across + 12, height: 44, rx: 4, fill: "var(--ink)" }));
      names.push(el("p", { class: "rgate", style: `left:${at.x0 - 6}px;width:${at.across + 12}px;top:${trunk[0]}px;height:44px` }, "Statskassen"), el("p", { class: "rsum", style: `left:${end + 14}px;top:${trunk[0]}px;height:44px` }, said),
        on.from ? el("p", { class: "rhead", style: `left:${end + 14}px;top:4px` }, "Kommer inn") : null, on.to ? el("p", { class: "rhead", style: `left:${end + 14}px;top:${trunk[1] + 6}px` }, "Går ut") : null);
    } else {
      const [gx, gy] = at.gate, curve = (x, a, b, z, c, d) => { const m = (x + z) / 2; return `M${x} ${a}C${m} ${a} ${m} ${c} ${z} ${c}L${z} ${d}C${m} ${d} ${m} ${b} ${x} ${b}Z`; };
      if (on.from) for (const p of at.from) { band(p, curve(at.left, p.y, p.y + p.h, gx, p.at, p.at + p.h)); svg.append(...bar(at.left - 12, p.y, 12, p.r, at.k)); names.push(label(p, `left:${at.x0}px;width:${at.left - at.x0 - 18}px;top:${p.mid - p.slot / 2}px;height:${p.slot}px`)); }
      if (on.to) for (const p of at.to) { band(p, curve(gx + GATE, p.at, p.at + p.h, at.right, p.y, p.y + p.h)); svg.append(...bar(at.right, p.y, 12, p.r, at.k)); names.push(label(p, `left:${at.right + 18}px;width:${at.x1 - at.right - 18}px;top:${p.mid - p.slot / 2}px;height:${p.slot}px`)); }
      svg.append(...pyramid(gx + GATE / 2, gy - 122, 108, 62), draw("rect", { x: gx, y: gy, width: GATE, height: at.deep, rx: 4, fill: "var(--ink)" }));
      names.push(el("p", { class: "rgate up", style: `left:${gx}px;width:${GATE}px;top:${gy}px;height:${at.deep}px` }, "Statskassen: " + said),
        on.from ? el("p", { class: "rhead", style: `left:${at.x0}px;width:${at.left - at.x0 - 18}px;top:4px;text-align:right` }, "Kommer inn") : null, on.to ? el("p", { class: "rhead", style: `left:${at.right + 18}px;top:4px` }, "Går ut") : null);
    }
    const held = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.rr : null;   // the name that has the keyboard is drawn anew, and gets it back
    stage.style.height = high + "px"; stage.replaceChildren(svg, ...names.filter(Boolean));
    if (held) { const again = [...stage.querySelectorAll("button")].find(b => b.dataset.rr === held); if (again) again.focus({ preventScroll: true }); }
    for (const b of box.querySelectorAll(".pchip")) b.setAttribute("aria-pressed", String(on[b.dataset.rside]));
  }

  // ---- in words --------------------------------------------------------------------------------------------------------------
  const wrote = by => ` (${by.generated_by.model} ${by.generated_by.version}, ${by.written_on.split("-").reverse().join(".")}). Ikke validert.`;
  const sorting = () => el("p", { class: "xnote" }, "Hver krone er talt én gang, hos den som får den først. Kommunene og sykehusene bruker for eksempel pengene videre på skole, omsorg og behandling. KI har sortert utgiftene etter hvem som får dem", wrote(paid.receivers_by));
  const noted = g => g.note ? el("p", { class: "xnote" }, el("b", {}, g.title + ": "), g.note.text, " ", g.note.links.map((l, k) => [k ? " · " : "", outside(l.url, l.words)]), " Skrevet av KI" + wrote(g.note)) : null;
  const press = (r, words) => el("button", { type: "button", class: "lnk", "data-rr": r.side + ":" + r.id }, words || r.title);
  const show = (...parts) => $("rpanel").replaceChildren(...parts.flat(Infinity).filter(p => p !== null && p !== undefined && p !== false));
  const title = words => el("h2", { id: "xp-rname", tabindex: "-1" }, words);
  const back = () => el("p", {}, el("button", { type: "button", class: "btn", "data-rback": "1" }, "← Hele budsjettet"));
  const moved = (now, before) => `${kr(Math.abs(now - before))} ${now < before ? "mindre" : "mer"}`;
  const step = r => r.now - r.before, largest = (list, sign) => list.reduce((a, b) => sign * step(b) > sign * step(a) ? b : a);
  function overview() {
    chosen = who = null;
    const now = all("now"), before = all("before"), up = largest(rows.to, 1), down = largest(rows.from, -1), fund = paid.income.find(g => g.id === "fund"), oil = paid.income.find(g => g.id === "petroleum"), field = (paid.balance || []).find(b => b.year === paid.year);
    show(title(`Budsjettet: ${paid.year_before} og ${paid.year}`),
      el("p", {}, `Staten skal bruke ${kr(now)} i ${paid.year}. Det er ${moved(now, before)} enn i ${paid.year_before}.`),
      on.to && step(up) > 0 ? el("p", {}, "Den største økningen går til ", press(up), `: ${moved(up.now, up.before)}.`) : null,
      on.from && fund ? el("p", {}, `Oljefondet dekker ${part(fund.now, now)} av utgiftene, ${moved(fund.now, fund.before)} enn i ${paid.year_before}.`) : null,
      on.from && step(down) < 0 ? el("p", {}, "Den største nedgangen i inntektene: ", press(down), ` (${moved(down.now, down.before)}).`, down.own.some(g => g.note) ? " Trykk på navnet for å lese hva nedgangen betyr, og hva den ikke betyr." : "") : null,
      el("p", {}, "Trykk på et navn for å se hva pengene består av. Eller se begge veier for én gruppe:"), el("div", { class: "rwho" }, Object.keys(WHO).map(id => el("button", { type: "button", class: "btn", "data-rwho": id }, WHO[id].title))), SOURCES(),
      on.from ? [el("h3", {}, "Inntekter"), el("p", { class: "xnote" }, `Milliarder kroner. Andel er delen av alt som kommer inn i ${paid.year}.`), table("Fra", rows.from.map(r => [press(r), r.before, r.now, part(r.now, sum(rows.from, "now"))]), [["Alle inntekter", sum(rows.from, "before"), sum(rows.from, "now"), "100\u00a0%"]])] : null,
      on.to ? [el("h3", {}, "Utgifter"), el("p", { class: "xnote" }, `Milliarder kroner. Andel er delen av alle utgiftene her i ${paid.year}.`), table("Til", rows.to.map(r => [press(r), r.before, r.now, part(r.now, now)]), [["Alle utgifter", before, now, "100\u00a0%"]]), sorting()] : null,
      el("h3", {}, "Hva er ikke med?"), el("p", { class: "xnote" }, `Lån, og det staten setter inn i oljefondet.${oil ? ` Inntektene fra olje og gass, ${kr(oil.now)} i ${paid.year}, går inn i oljefondet.` : ""}${field && field.petroleum_spending ? ` Av dem går ${kr(field.petroleum_spending)} først til statens egne oljefelt. Den utgiften er med i summen i pyramiden, men ikke her.` : ""}`),
      off().map(b => el("p", { class: "xnote" }, `Tallene for ${b.year} går ikke opp: inntekter og utgifter skulle vært like store. Noe mangler i det vi har hentet.`)),
      el("p", { class: "xnote" }, "Budsjettet sier ikke hvilken inntekt som betaler hvilken utgift. " + NOT_MORE));
  }
  // The posts one row is made of, asked for the first time a reader opens one. Each year's amount has the link to where it was read.
  function parts(r) {
    const inside = el("div", {}, el("p", { class: "xnote", role: "status" }, "Henter …"));
    const fill = () => { asked = asked || api("/state-budget"); asked.then(answer => {
      const from = r.side === "from", own = answer.data[from ? "income_lines" : "spending_lines"].filter(l => r.of.includes(from ? l.income_group : l.receiver)), whole = own.length > 14, held = new Map();
      for (const l of own) { const at = whole ? l.chapter : l.chapter + "." + l.post, o = held.get(at) || { words: whole || own.filter(k => k.chapter === l.chapter).length === 1 ? l.chapter_title : l.chapter_title + ": " + l.post_title.split(",")[0], url: null, was: null, before: 0, now: 0 }; o.url = o.url || (l.now ? l.source_url : null); o.was = o.was || l.source_url_before; o.before += l.before; o.now += l.now; held.set(at, o); }
      const list = [...held.values()].filter(o => o.now || o.before).sort((x, y) => y.now - x.now || y.before - x.before), link = (url, words) => url ? outside(url, words) : words, item = o => el("li", {}, o.words, el("small", {}, link(o.was, `${paid.year_before}: ${kr(o.before)}`), " · ", link(o.url, `${paid.year}: ${kr(o.now)}`))), ul = el("ul", { class: "psources" }, list.slice(0, 10).map(item)), more = el("button", { type: "button", class: "btn" }, "Vis alle " + list.length);
      more.addEventListener("click", () => { ul.append(...list.slice(10).map(item)); more.remove(); (ul.children[10].querySelector("a") || ul).focus(); });
      inside.replaceChildren(ul, ...(list.length > 10 ? [more] : []));
    }).catch(() => { asked = null; inside.replaceChildren(notFetched("postene i budsjettet", fill)); }); };
    fill(); return inside;
  }
  // One row of the picture.
  function row(r) {
    chosen = r; who = null;
    const from = r.side === "from", paysToo = { kommuner: "Kommunene", hospitals: "Sykehusene" }[r.id];
    show(back(), title(r.title), el("p", { class: "kind" }, from ? "Inntekt i statsbudsjettet" : "Utgift i statsbudsjettet"), r.own.map(g => el("p", {}, r.own.length > 1 ? el("b", {}, g.title + ": ") : null, g.what)),
      el("p", {}, `${kr(r.now)} i ${paid.year}, mot ${kr(r.before)} i ${paid.year_before}. Endringen er ${change(r.now, r.before)}. Det er ${part(r.now, all("now"))} av ${from ? "alt som kommer inn" : "utgiftene"}.`), r.own.map(noted),
      paysToo ? el("p", {}, `${paysToo} betaler også arbeidsgiveravgift til staten. Budsjettet sier ikke hvor mye.`) : null,
      r.who ? el("p", {}, el("button", { type: "button", class: "btn", "data-rwho": r.who }, `Se begge veier: ${WHO[r.who].title.toLowerCase()}`)) : null,
      el("h3", {}, "Hva det består av"), parts(r), el("p", { class: "xnote" }, "Lenken på hvert beløp går til Stortingets vedtak, eller til DFØs statsregnskap, der hele datasettet kan lastes ned. Tallene er det Stortinget vedtok, ikke det som faktisk ble betalt."), from ? null : sorting(), SOURCES());
  }
  // One group both ways: what it pays in and what it gets, on one scale. The two are not subtracted: the budget does not say who bears a tax or uses a service.
  function both(id) {
    chosen = null; who = id;
    const w = WHO[id], pays = rows.from.filter(r => r.who === id), gets = rows.to.filter(r => r.who === id), pick = (list, ids) => ids.map(i => list.find(g => g.id === i)).filter(Boolean), shared = pick(paid.income, w.with), through = pick(paid.receivers, w.through);
    const own = pays.flatMap(r => r.own), got = gets.flatMap(r => r.own), most = Math.max(...[...own, ...shared, ...got, ...through].flatMap(g => [g.now, g.before]));
    const bars = (list, side, open) => el("ul", { class: "rbars " + side + (open ? " open" : "") }, list.map(g => el("li", {}, el("span", {}, g.title), el("span", { class: "num" }, amounts(g)), el("i", { "aria-hidden": "true" }, el("i", { style: `width:${g.now / most * 100}%` }), el("u", { style: `left:${g.before / most * 100}%` })))));
    const half = (words, side, list, more, moreWords) => [el("h3", {}, words), el("p", { class: "rtotal" }, el("b", {}, kr(sum(list, "now"))), ` i ${paid.year}, mot ${kr(sum(list, "before"))} i ${paid.year_before}`), bars(list, side), more.length ? [el("p", { class: "xnote" }, moreWords + ":"), bars(more, side, true)] : null];
    show(back(), title(w.title + ": inn og ut"), half(w.pays, "from", own, shared, w.withWords), half(w.gets, "to", got, through, w.throughWords),
      el("p", { class: "xnote" }, `Milliarder kroner. Søylen er ${paid.year}, og streken er ${paid.year_before}. Alle søylene har samme målestokk. Stiplede søyler er ikke med i summen.`), el("p", {}, w.note), own.map(noted), sorting(), SOURCES());
  }

  // ---- the view's own elements, and what the reader does --------------------------------------------------------------------
  const focus = () => { const h = $("rname"); if (h) { h.focus({ preventScroll: true }); if (h.getBoundingClientRect().top < 0 || h.getBoundingClientRect().top > innerHeight - 80) h.scrollIntoView({ block: "start" }); } };
  function onPress(e) {
    const t = e.target.closest("[data-rr],[data-rwho],[data-rback],[data-rside]"); if (!t) return;
    if (t.dataset.rr) { const [side, id] = t.dataset.rr.split(":"), r = rows[side].find(o => o.id === id); if (r === chosen) overview(); else row(r); }
    else if (t.dataset.rwho) both(t.dataset.rwho);
    else if (t.dataset.rback) overview();
    else { on[t.dataset.rside] = !on[t.dataset.rside]; if (!chosen && !who) overview(); paint(); return; }
    paint(); focus();
  }
  // Shown in `into`, the element explore.js keeps for it, once the pyramid's answer with the budget is read.
  function open(into) {
    if (box) { paint(); return; }
    read(pyramidMoney.budget);
    if (!paid) { into.replaceChildren(el("p", { class: "xfail" }, "Vi fikk ikke hentet statsbudsjettet. ", el("a", { href: "#utforsk" }, "Se pyramiden"))); return; }
    box = into; const chip = (side, words) => el("button", { type: "button", class: "pchip", "data-rside": side }, el("span", { class: "xdot", style: `--dot:${colour(side)}` }), words);
    into.replaceChildren(el("div", { id: "xp-rbody" }, el("div", { id: "xp-rtop" }, el("div", { class: "pchips", role: "group", "aria-label": "Vis eller skjul deler av bildet" }, chip("from", "Inntekter"), chip("to", "Utgifter")),
      el("ul", { class: "rkey", "aria-label": "Hva tegnene betyr" }, el("li", {}, `Mrd. kr, ${paid.year_before} → ${paid.year}`), key("rmore", "Mer enn i " + paid.year_before), key("rless", "Mindre"), el("li", {}, "Hvem som får pengene: sortert av KI, ikke validert"))), el("div", { id: "xp-rstage" })),
      el("aside", { class: "xcard", id: "xp-rside-panel", "aria-label": "Budsjettet i ord og tall" }, el("div", { id: "xp-rpanel" })));
    into.addEventListener("click", onPress); into.addEventListener("keydown", e => { if (e.key === "Escape" && (chosen || who)) { overview(); paint(); focus(); } });
    overview(); paint(); let was = 0; new ResizeObserver(() => { const now = $("rbody").clientWidth * 10000 + $("rbody").clientHeight; if (now !== was) { was = now; paint(); } }).observe($("rbody"));
  }
  return { open, read, wide, narrow, get rows() { return rows; }, get on() { return on; } };
})();
