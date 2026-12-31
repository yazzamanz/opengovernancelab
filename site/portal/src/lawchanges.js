// ---- "Lovendringer": every change on its way in one place, the nearest first (asked for by the owner, 26 Dec 2026) ----
// Lists the build already has, in the order of how close a change is: adopted with a day, adopted without one, in Stortinget, open for input, and new acts from the EU.
// The last is there only when the build has read it (/eu-changes, issue #577).
// Nothing is weighed or ranked. A step a bill is at, and whether a deadline is open, is read against the reader's own clock. The pages behind each
// step keep their addresses: #kommende-endringer (coming.js), #horinger (hearings.js) and #law-decisions (storting.js).
// What a change is tied to is said as it is known: a law by its name in a title, a service area by the laws it rests on. Both are unreviewed.
const lawChanges = (() => {
  const ADDRESS = "lovendringer", DATES = 3, EACH = 6, STEPS = ["trer-i-kraft", "uten-dato", "i-stortinget", "pa-horing", "fra-eu"];
  const inWords = date => { const [y, m, d] = date.split("-").map(Number); return d + ". " + MONTH_NAMES[m - 1] + " " + y; };
  const hrefOf = id => String(id).replace(/^law:/, "lov/").replace(/^forskrift:/, "forskrift/");
  const plural = (n, one, many) => number(n) + " " + (n === 1 ? one : many);
  const address = (scope, area) => ADDRESS + (scope !== "alle" || area ? "/" + scope : "") + (area ? "/" + enc(area) : "");
  // Stortinget's title of a members' bill opens with the names of all who put it forward. The matter is what the reader looks for; the names stand in the case itself.
  const matter = title => title.replace(/^(Representantforslag) fra stortingsrepresentant(?:en|ene)? .*? (om .*)$/s, "$1 $2").replace(/\s+/g, " ").trim();

  // Which service areas a row is tied to: the laws an area rests on, and for a title the words for a service too.
  function areasBy(areas, types) {
    const byLaw = new Map(), byType = new Map(types.map(t => [t.id, t.service_area_id]));
    for (const a of areas) for (const l of a.laws || []) byLaw.set(l.document_id, [...(byLaw.get(l.document_id) || []), a.id]);
    return { eu: r => new Set(r.documents.flatMap(d => byLaw.get(d) || [])), change: e => new Set(byLaw.get(e.document_id) || []),
      titled: r => new Set([...r.laws.flatMap(l => byLaw.get(l.document_id) || []), ...r.service_words.map(s => byType.get(s.service_type_id)).filter(Boolean)]) };
  }
  // Everything on its way, sorted into the steps, after what the reader has chosen. `day` is today in Norway.
  function sorted(given, scope, area, now) {
    const today = osloDay(now), kommune = scope !== "alle", tied = areasBy(given.areas, given.types);
    const changes = given.coming.filter(e => (!kommune || e.levels.includes("kommune")) && (!area || tied.change(e).has(area)) && (!e.date || e.date > today));
    const titled = rows => rows.filter(r => (!kommune || r.may_concern_kommuner) && (!area || tied.titled(r).has(area)));
    const bills = titled(given.bills).map(b => ({ ...b, next: b.events.filter(e => e.date > today).sort((x, y) => x.date.localeCompare(y.date))[0] || null, last: b.events.filter(e => e.date <= today).pop() || null }));
    const eu = (given.eu ? given.eu.acts : []).filter(r => (!kommune || r.may_concern_kommuner) && (!area || tied.eu(r).has(area)));
    return { today, now, tied, eu, euNames: given.eu ? given.eu.documents : {}, dated: changes.filter(e => e.date), undated: changes.filter(e => !e.date), passed: bills.filter(b => b.state === "not_announced"),
      bills: bills.filter(b => b.state === "in_storting").sort((x, y) => (x.next ? x.next.date : "9999").localeCompare(y.next ? y.next.date : "9999") || x.case_id.localeCompare(y.case_id)),
      open: titled(openOnes(given.hearings, now)), sentWithoutDeadline: titled(undated(given.hearings)) };
  }
  // The laws that more than one step names. No single source shows this: Lovdata has the adopted changes, Stortinget the bills, the ministries the consultations.
  function several(s) {
    const laws = new Map();
    const add = (id, name, step) => { const l = laws.get(id) || { id, name, adopted: 0, bills: 0, open: 0, eu: 0 }; l[step] += 1; if (step === "adopted") l.name = name; laws.set(id, l); };
    for (const e of [...s.dated, ...s.undated]) if (e.kind === "law") add(e.document_id, docName(e.title, e.short_title), "adopted");
    for (const [rows, step] of [[s.bills, "bills"], [s.open, "open"]]) for (const r of rows) for (const l of r.laws) add(l.document_id, l.as_written[0].toUpperCase() + l.as_written.slice(1), step);
    for (const r of s.eu) for (const d of r.documents) if (d.startsWith("law:")) add(d, s.euNames[d], "eu");
    const steps = l => (l.adopted > 0) + (l.bills > 0) + (l.open > 0) + (l.eu > 0);
    return [...laws.values()].filter(l => steps(l) > 1).sort((x, y) => steps(y) - steps(x) || (y.adopted + y.bills + y.open + y.eu) - (x.adopted + x.bills + x.open + x.eu) || x.name.localeCompare(y.name, "nb"));
  }

  const DOES = [["starts", () => "begynner å gjelde"], ["starts_in_part", () => "får flere deler som begynner å gjelde"], ["ends", n => n > 1 ? plural(n, "", "deler slutter å gjelde") : "slutter å gjelde"], ["change", n => plural(n, "del endres", "deler endres")],
    ["add", n => plural(n, "del er ny", "deler er nye")], ["repeal", n => plural(n, "del oppheves", "deler oppheves")], ["heading", n => plural(n, "overskrift endres", "overskrifter endres")], ["amending_act", () => "endrer andre lover eller forskrifter"]];
  function changeRow(e) {
    const count = kind => e.parts.filter(p => p.change === kind).length, whole = e.parts.length === 1 && ["header", "document"].includes(e.parts[0].stands_under), only = e.parts.every(p => p.timing === "effect");
    const does = whole && ["change", "add", "repeal"].includes(e.parts[0].change) ? { change: "hele dokumentet endres", add: "er ny", repeal: "oppheves" }[e.parts[0].change] : DOES.filter(([kind]) => count(kind)).map(([kind, words]) => words(count(kind))).join(", ");
    return el("li", {}, link("document/" + enc(e.document_id), docName(e.title, e.short_title)), el("div", { class: "soft" }, KIND[e.kind] || e.kind, ": ", does, only ? " (virkning fra datoen, kan være i kraft før)" : "", e.act_id && e.act_id !== e.document_id ? [", ved ", announced(hrefOf(e.act_id), changeWords(e.kind, hrefOf(e.act_id)))] : "", ". ",
      link("kommende-endringer/" + (e.levels.includes("kommune") ? "kommune" : "alle") + "/" + enc(e.document_id) + "/" + enc(e.date || ""), "Se hva som endres"), "."),
      e.levels.includes("kommune") ? el("div", { class: "soft" }, el("strong", {}, "Berører paragrafer som kan gi kommunen en plikt"), " ", notReviewed()) : null);
  }
  // What the reader's words are held against: the name of the law or regulation, and the headings of the sections that change (issue #1003).
  // Every word must be there, in any order and as part of a longer word, so that «bokføring» finds bokføringsloven.
  const said = e => [e.title, e.short_title, ...e.parts.map(p => p.section_title)].filter(Boolean).join("\n").toLowerCase();
  const wordsOf = coming.wordsOf;
  const narrowed = (rows, q) => { const words = wordsOf(q); return words.length ? rows.filter(e => words.every(w => said(e).includes(w))) : rows; };
  const first = rows => rows.map((e, i) => [e, i]).sort(([x, i], [y, j]) => y.levels.includes("kommune") - x.levels.includes("kommune") || (y.kind === "law") - (x.kind === "law") || i - j).map(([e]) => e);
  // A long list shows its first rows. The rest is drawn when the reader opens it: a day can have hundreds.
  function list(rows, draw, words, shown = EACH) {
    if (rows.length <= shown + 1) return el("ul", { class: "list" }, rows.map(draw));
    const rest = el("ul", { class: "list" }), box = el("details", {}, el("summary", {}, words(rows.length - shown)), rest);
    box.addEventListener("toggle", () => { if (box.open && !rest.childNodes.length) rest.append(...rows.slice(shown).map(draw)); });
    return [el("ul", { class: "list" }, rows.slice(0, shown).map(draw)), box];
  }
  function dates(rows, now) {
    const by = new Map(); for (const e of rows) by.set(e.date, [...(by.get(e.date) || []), e]);
    const days = [...by.keys()].sort(), biggest = days.reduce((x, d) => !x || by.get(d).length > by.get(x).length ? d : x, null);
    const head = days.slice(0, DATES).includes(biggest) ? days.slice(0, DATES) : [...days.slice(0, DATES - 1), biggest], later = days.filter(d => !head.includes(d));
    return { days, biggest, onBiggest: biggest ? by.get(biggest).length : 0, nodes: [head.filter(Boolean).map(d => el("section", {}, el("h3", {}, inWords(d), " ", el("span", { class: "tag" }, daysLeft(d, now)), el("span", { class: "tag" }, plural(by.get(d).length, "endring", "endringer"))),
      list(first(by.get(d)), changeRow, n => "Vis " + number(n) + " til med datoen " + inWords(d)))),
      later.length ? el("details", {}, el("summary", {}, plural(later.reduce((n, d) => n + by.get(d).length, 0), "endring", "endringer") + " på " + (later.length === 1 ? "én annen dato" : number(later.length) + " andre datoer")), later.map(d => [el("h4", {}, inWords(d) + " (" + number(by.get(d).length) + ")"), el("ul", { class: "list" }, first(by.get(d)).map(changeRow))])) : null] };
  }
  function billRow(b, open, now) {
    const hearing = open.find(h => h.cases && h.cases.some(c => c.case_id === b.case_id)), papers = b.documents.filter(d => d.url && ["regjering", "dok8", "innstilling"].includes(d.kind));
    return el("li", {}, b.last && b.last.step ? el("span", { class: "tag strong" }, b.last.step) : null, " ", outside(b.url, matter(b.title)),
      el("div", { class: "soft" }, b.next ? ["Neste dato hos Stortinget: ", el("strong", {}, day(b.next.date)), b.next.step ? " (" + b.next.step.toLowerCase() + ")" : "", ". "] : "Stortinget har ikke satt opp neste dato. ",
        papers.map((d, i) => [i ? " · " : "", outside(d.url, d.text)])),
      hearing ? el("div", {}, el("strong", {}, "Du kan si din mening: "), outside(hearing.url, hearing.written ? "skriftlig høring" : "muntlig høring"), ", " + hearingDate(hearing, true).toLowerCase() + " (" + daysLeft(hearingEnd(hearing), now) + "). ", requestTag(hearing, now), " ", el("a", { href: "#arbeidsbenk/horing/" + enc(hearing.id), "aria-label": "Lag et svar: " + matter(b.title) }, "Lag et svar")) : null,
      kommuneSigns(b));
  }

  // One act from the EU: its number, the EU's own English words for what it is about, and the Norwegian documents behind the acts it changes.
  function euRow(r, names, shown = 3) {
    const documents = r.documents.map(d => link("document/" + enc(d), names[d] || d)), joined = nodes => nodes.map((n, i) => [i ? ", " : "", n]), last = r.decisions[r.decisions.length - 1];
    return el("li", {}, outside(r.url, r.designation), r.subject ? [": ", el("span", { lang: "en" }, r.subject)] : null,
      el("div", { class: "soft" }, "Vedtatt i EU " + day(r.adopted) + (r.end_of_validity ? ", gjelder til " + day(r.end_of_validity) : "") + ". ", last ? ["Nevnt i ", outside(last.url, "EØS-komiteens beslutning" + (last.decided ? " av " + day(last.decided) : "")), "."] : "Vi har ikke funnet noen beslutning fra EØS-komiteen om den."),
      documents.length ? el("div", {}, "Endrer EU-regler bak: ", joined(documents.slice(0, shown)), documents.length > shown ? " og " + number(documents.length - shown) + " til" : "", ". ", notReviewed()) : null,
      r.may_concern_kommuner ? el("div", { class: "soft" }, el("strong", {}, "Berører regler som kan gi kommunen en plikt"), " ", notReviewed()) : null);
  }
  // The Commission's detailed rules are many and alike, so they stand under the Norwegian law or regulation they touch, the one with the most first.
  function byDocument(rows, names) {
    const held = new Map();
    for (const r of rows) for (const d of r.documents) held.set(d, [...(held.get(d) || []), r]);
    return [...held].map(([id, acts]) => ({ id, name: names[id] || id, acts })).sort((x, y) => y.acts.length - x.acts.length || x.name.localeCompare(y.name, "nb"));
  }
  function euGroup(g, names) {
    const rest = el("ul", { class: "list" }), box = el("details", {}, el("summary", {}, plural(g.acts.length, "ny EU-regel", "nye EU-regler") + ", den nyeste fra " + day(g.acts[0].adopted)), rest);
    box.addEventListener("toggle", () => { if (box.open && !rest.childNodes.length) rest.append(...g.acts.map(r => euRow({ ...r, documents: [], may_concern_kommuner: false }, names))); });
    return el("li", {}, link("document/" + enc(g.id), g.name), box);
  }
  function euPart(rows, names) {
    const laws = rows.filter(r => r.by_parliament_and_council).sort((x, y) => (y.documents.length > 0) - (x.documents.length > 0) || y.adopted.localeCompare(x.adopted)), detailed = rows.filter(r => !r.by_parliament_and_council), groups = byDocument(detailed, names);
    return [el("p", { class: "soft" }, "Vedtatt i EU de siste tre årene og merket av EU som relevant for EØS. Ingen norsk lov eller forskrift i dataene våre lenker til dem. Titlene er EUs egne, på engelsk. I Norge gjelder de først når en norsk lov eller forskrift tar dem inn."),
      laws.length ? [el("h3", {}, "Vedtatt av Europaparlamentet og Rådet (" + number(laws.length) + ")"), list(laws, r => euRow(r, names), n => "Vis " + number(n) + " til fra Europaparlamentet og Rådet")] : null,
      groups.length ? [el("h3", {}, "Detaljregler, etter den norske loven eller forskriften de berører (" + number(detailed.length) + ")"), el("p", { class: "soft" }, "EU-reglene her endrer regler som den norske loven eller forskriften sier at den gjennomfører. Det betyr ikke alltid at den norske teksten må endres. En EU-regel kan stå under flere. ", notReviewed()),
        list(groups, g => euGroup(g, names), n => "Vis " + number(n) + " lover og forskrifter til")] : null];
  }

  // One row for each service area something on its way is tied to, with what the area costs: in the chosen kommune, or in all of them.
  function areaTable(s, given, scope, area, chosen, own) {
    const n = (rows, by, id) => rows.filter(r => by(r).has(id)).length;
    const rows = given.areas.filter(a => !area || a.id === area).map(a => ({ a, adopted: n([...s.dated, ...s.undated], s.tied.change, a.id), bills: n(s.bills, s.tied.titled, a.id), open: n(s.open, s.tied.titled, a.id), eu: n(s.eu, s.tied.eu, a.id), cost: costOf(chosen ? own[a.id] || [] : a.cost_lines) })).filter(r => r.adopted + r.bills + r.open + r.eu);
    if (!rows.length) return null;
    const heads = ["Tjenesteområde", "Vedtatt", "I Stortinget", "På høring", ...(given.eu ? ["Fra EU"] : []), "Netto driftsutgifter"], cell = (i, v) => el("td", { class: "num", "data-head": heads[i] }, v);
    return el("section", { class: "group", id: "le-omrader", tabindex: "-1" }, el("h2", { class: "small" }, "Tjenester som kan merke det"),
      el("div", { class: "datatable" }, el("table", { class: "rows plain" }, el("caption", {}, "Endringer på vei i lovene hvert tjenesteområde bygger på, og hva området kostet " + (chosen ? chosen.name : "alle kommuner til sammen") + "." + (area ? "" : " Velg et område for å se bare det.")),
        el("thead", {}, el("tr", {}, heads.map((h, i) => el("th", { scope: "col", class: i ? "num" : null }, h)))),
        el("tbody", {}, rows.map(r => el("tr", {}, el("th", { scope: "row" }, link(address(scope, r.a.id), r.a.label)), cell(1, number(r.adopted)), cell(2, number(r.bills)), cell(3, number(r.open)), given.eu ? cell(4, number(r.eu)) : null, cell(heads.length - 1, r.cost ? kroner(r.cost.net) + " (" + r.cost.year + ")" : "–")))))),
      el("p", { class: "soft" }, "Antallet sier ikke hvor mye som endres. Beløpet er hva tjenesten kostet (SSB, KOSTRA), ikke hva endringen vil koste; det har ingen regnet ut her. At området bygger på loven, er vår egen kobling. ", notReviewed()));
  }
  const severalPart = (laws, chosen) => laws.length ? el("section", { class: "group le-more", id: "le-samme-lov", tabindex: "-1" }, el("h2", { class: "small" }, "Lover som endres i flere omganger"),
    el("p", {}, plural(laws.length, "lov", "lover") + (chosen ? " i dette utvalget" : "") + " har endringer i mer enn ett steg samtidig. Den som skal svare på en høring eller forberede seg, bør se dem samlet."),
    list(laws, l => el("li", {}, link("document/" + enc(l.id), l.name), el("div", { class: "soft" }, [l.adopted ? plural(l.adopted, "vedtatt endring", "vedtatte endringer") : null, l.bills ? plural(l.bills, "lovforslag i Stortinget", "lovforslag i Stortinget") : null, l.open ? plural(l.open, "åpen høring", "åpne høringer") : null, l.eu ? plural(l.eu, "ny EU-regel bak den", "nye EU-regler bak den") : null].filter(Boolean).join(" · "))),
      n => "Vis " + number(n) + " lover til"),
    el("p", { class: "soft" }, "Et program har telt og funnet lovens navn i titler og omtaler. Det kan ta feil, og en lov som er nevnt på en annen måte, mangler. ", notReviewed())) : null;

  function choices(scope, area, chosen, kommuner, areas) {
    const says = el("p", { class: "soft", role: "status" }), name = el("input", { type: "text", id: "le-kommune", list: "le-kommuner", autocomplete: "off", placeholder: "Skriv navnet", value: chosen ? chosen.name : null });
    const pick = el("select", { id: "le-omrade" }, el("option", { value: "" }, "Alle områder"), areas.map(a => el("option", { value: a.id, selected: a.id === area ? "" : null }, a.label)));
    const form = el("form", { class: "le-choices not-in-note" }, el("div", {}, el("label", { for: "le-kommune" }, "Din kommune"), name, el("datalist", { id: "le-kommuner" }, kommuner.slice().sort((x, y) => x.name.localeCompare(y.name, "nb")).map(k => el("option", { value: k.name })))),
      el("div", {}, el("label", { for: "le-omrade" }, "Tjenesteområde"), pick), el("button", { type: "submit" }, "Vis"), says);
    form.addEventListener("submit", event => { event.preventDefault(); const typed = name.value.trim(), k = typed ? kommuneNamed(kommuner, typed) : null;
      if (typed && !k) { says.textContent = "Fant ikke én kommune med det navnet. Velg et navn fra listen."; return; }
      const to = "#" + address(k ? k.code : scope === "alle" ? "alle" : "kommune", pick.value); if (location.hash === to) route(); else location.hash = to; });
    return form;
  }

  async function open(askedScope, askedArea) {
    const movedOn = pageWatch();
    const get = (path, params) => api(path, params).catch(error => error && error.failed ? { failed: true } : null), code = /^\d{4}$/.test(askedScope || "") ? askedScope : null;
    const whole = async () => { const b = await get("/coming-changes", { limit: 200 }); for (let next = b && b.page && b.page.next_after; next; ) { const m = await api("/coming-changes", { limit: 200, after: next }); b.data.push(...m.data); next = m.page.next_after; } return b; };
    const [comingBody, billsBody, hearingsBody, typesBody, areasBody, euBody] = await Promise.all([whole().catch(error => { if (error && error.failed) return { failed: true }; throw error; }), get("/pending-bills"), get("/hearings"), get("/service-types"), get("/service-areas"), get("/eu-changes")]);
    const held = b => b && !b.failed ? b.data : null, areas = held(areasBody) || [], withFigures = areas.filter(a => a.cost_lines.length), kommuner = await kommuneNames(withFigures).catch(error => { if (error && error.failed) return null; throw error; });
    const chosen = (kommuner || []).find(k => k.code === code) || null, scope = chosen ? chosen.code : code || askedScope === "kommune" ? "kommune" : "alle", area = areas.some(a => a.id === askedArea) ? askedArea : null, own = {};
    if (chosen) await Promise.all(withFigures.map(a => get("/service-areas/" + enc(a.id) + "/kommuner/" + enc(chosen.code)).then(b => { if (b && b.failed) own.lost = true; else if (b) own[a.id] = b.data.lines; })));
    if (movedOn()) return;
    const now = Date.now(), heard = held(hearingsBody) || { storting_hearings: [], ministry_consultations: null };
    const given = { coming: held(comingBody) || [], bills: (held(billsBody) || { bills: [] }).bills, hearings: heard, areas, types: held(typesBody) || [], eu: held(euBody) };
    const lostNames = !kommuner || Boolean(areasBody && areasBody.failed), lostCost = Boolean(own.lost);
    draw({ given, bodies: [comingBody, billsBody, hearingsBody, areasBody, euBody], scope, area, chosen, kommuner: kommuner || [], own, now, lostNames, lostCost, unknown: code && !chosen && !lostNames ? code : null });
  }

  function draw({ given, bodies, scope, area, chosen, kommuner, own, now, unknown, lostNames, lostCost, text }) {
    const [comingBody, billsBody, hearingsBody, , euBody] = bodies, s = sorted(given, scope, area, now), kommune = scope !== "alle", here = area ? given.areas.find(a => a.id === area).label : null;
    const lost = (body, what, none) => !body ? el("p", { class: "soft" }, none) : body.failed ? notFetched(what, () => route()) : null, there = b => b && !b.failed;
    const when = dates(s.dated, now), sent = given.hearings.ministry_consultations, soon = s.open.filter(h => daysBetween(s.today, nextDeadline(h, now)) <= 14);
    const to = (id, words, attrs = {}) => el("button", { type: "button", ...attrs, onclick: () => { const at = document.getElementById(id); at.scrollIntoView(); at.focus({ preventScroll: true }); } }, words);
    const step = (i, body, n, name, more) => el("li", {}, to(STEPS[i], [el("strong", {}, name), el("span", { class: "le-n" }, there(body) ? number(n) : "–"), el("span", {}, there(body) ? more : "ikke hentet")]));
    const nextBill = s.bills.find(b => b.next), section = (i, title, ...inside) => el("section", { class: "group le-step", id: STEPS[i], tabindex: "-1" }, el("h2", { class: "small" }, title), ...inside);
    // What the counts cover when the reader has chosen: said before the first of them, and again where Stortinget and the ministries are named with a count.
    const ending = (here ? " knyttet til området " + here : "") + (kommune ? (here ? "," : "") + " som kan angå kommuner" : ""), covers = here || kommune ? ["Tallene gjelder bare det som " + [here ? "er knyttet til området " + here : null, kommune ? "kan angå kommuner" : null].filter(Boolean).join(" og ") + ". ", notReviewed(), " "] : null;
    const none = (rows, words) => rows.length ? null : el("p", {}, words + (kommune || area ? " i dette utvalget." : "."));
    const ki = kommune && !area && there(comingBody) ? coming.overview(given.coming.filter(e => e.levels.includes("kommune")), comingBody.page.patterns || []).node : null;
    const scopes = [["alle", "alle endringer"], ["kommune", "kan angå kommuner"]].map(([key, words], i) => [i ? " · " : "", key === scope ? el("strong", { "aria-current": "true" }, words) : link(address(key, area), words)]);
    const table = areaTable(s, given, scope, area, chosen, own);
    // The two steps of what is adopted, for the words the reader has typed. With words, each heading says how many of all it shows.
    const of = (rows, all) => wordsOf(field.value).length ? number(rows.length) + " av " + number(all.length) : number(all.length);
    const steps01 = () => { const q = field.value, dated = narrowed(s.dated, q), undated = narrowed(s.undated, q), found = dates(dated, now), typed = wordsOf(q).length > 0;
      const nothing = (rows, all, words) => rows.length ? null : el("p", {}, typed && all.length ? words + " har disse ordene i navnet eller i overskriften på en paragraf som endres." : words + (kommune || area ? " i dette utvalget." : "."));
      return [section(0, "Trer i kraft (" + of(dated, s.dated) + ")", lost(comingBody, "endringene med dato", "Dette bygget har ingen liste over vedtatte endringer."), there(comingBody) ? [nothing(dated, s.dated, "Ingen endringer med dato"),
        dated.length ? el("p", { class: "soft" }, "Vedtatt, med en dato som ikke er kommet. " + (kommune ? "Lover står før forskrifter." : "De som kan gi kommunen en plikt, står først, så lover, så forskrifter.")) : null, found.nodes,
        el("p", { class: "go" }, link("kommende-endringer/" + (kommune ? "kommune" : "alle"), "Se alle, med de nye ordene i loven"))] : null),
      section(1, "Vedtatt uten dato (" + of(undated, s.undated) + ")", lost(comingBody, "endringene uten dato", "Dette bygget har ingen liste over vedtatte endringer."), there(comingBody) ? [nothing(undated, s.undated, "Ingen endringer uten dato"),
        undated.length ? el("p", { class: "soft" }, "Det er ikke bestemt når disse begynner å gjelde. Som regel er det Kongen, det vil si regjeringen, som bestemmer datoen.") : null, list(first(undated), changeRow, n => "Vis " + number(n) + " til uten dato")] : null,
        s.passed.length ? [el("h3", {}, "Vedtatt av Stortinget, ikke funnet i Norsk Lovtidend ennå"), el("ul", { class: "list" }, s.passed.map(b => billRow(b, [], now)))] : null)]; };
    const told = () => wordsOf(field.value).length ? "Viser " + number(narrowed(s.dated, field.value).length + narrowed(s.undated, field.value).length) + " av " + plural(s.dated.length + s.undated.length, "vedtatt endring", "vedtatte endringer")
      + ". Søket gjelder navnet på loven eller forskriften og overskriften på paragrafene som endres. Lovforslag, høringer og EU-regler lenger ned er ikke med i søket." : "";
    const field = el("input", { type: "search", id: "le-sok", autocomplete: "off", value: text || null }), says = el("p", { class: "soft", role: "status" }), adopted = el("div", { class: "le-adopted" });
    const search = el("div", { class: "le-search not-in-note" }, el("label", { for: "le-sok" }, "Søk i vedtatte endringer"), field, el("p", { class: "soft", id: "le-sok-hjelp" }, "Skriv navnet på en lov eller forskrift, eller et ord fra overskriften på en paragraf."), says);
    field.setAttribute("aria-describedby", "le-sok-hjelp");
    const fill = () => { adopted.replaceChildren(...steps01()); says.textContent = told(); };
    field.addEventListener("input", fill); fill();
    visit("Lovendringer");
    const picture = lawPicture.part(s, kommune);
    show(trailBar(), el("div", { class: "le-top" }, el("div", { class: "le-head" }, el("p", { class: "overline" }, "Lovendringer" + (chosen ? " for " + chosen.name : "") + (here ? " · " + here : "")), el("h1", { class: "small" }, kommune ? "Hvilke lovendringer må kommunen forberede seg på?" : "Hva endres i lovene, og når?"),
      unknown ? el("p", { role: "status" }, "Vi fant ingen kommune med nummer " + unknown + ". Under står det som kan angå alle kommuner.") : null,
      el("p", { class: "lead" }, covers, when.onBiggest === 1 ? "Neste vedtatte endring har datoen " + inWords(when.days[0]) + ". " : when.biggest ? "Flest endringer har datoen " + inWords(when.biggest) + ": " + number(when.onBiggest) + " i lover og forskrifter. " : null,
        there(billsBody) ? (s.bills.length ? number(s.bills.length) : "Ingen") + " lovforslag" + ending + (here && kommune ? "," : "") + " er til behandling i Stortinget. " : null,
        there(hearingsBody) ? (s.open.length ? plural(s.open.length, "høring er åpen", "høringer er åpne") : "Ingen høringer er åpne") + (soon.length ? ", og " + number(soon.length) + " av dem har frist innen to uker" : "") + ". " : null, there(euBody) ? s.eu.length ? "Vi fant " + plural(s.eu.length, "ny EU-regel", "nye EU-regler") + " som ingen norsk lov eller forskrift lenker til." : "Vi fant ingen nye EU-regler." : null),
      el("ol", { class: "le-steps", "aria-label": "Fra nærmest til lengst unna" }, step(0, comingBody, s.dated.length, "Trer i kraft", when.days.length ? "neste dato " + day(when.days[0]) : "ingen datoer"), step(1, comingBody, s.undated.length, "Vedtatt uten dato", "datoen er ikke bestemt"),
        step(2, billsBody, s.bills.length, "I Stortinget", nextBill ? "neste dato " + day(nextBill.next.date) : "til behandling"), step(3, hearingsBody, s.open.length, "På høring", s.open.length ? "første frist " + day(nextDeadline(s.open[0], now)) : "ingen åpne frister"), euBody ? step(4, euBody, s.eu.length, "På vei fra EU", "ikke funnet i norske regler") : null),
      el("p", { class: "le-say not-in-note" }, el("a", { class: "le-button", href: "#horinger" + (kommune ? "/kommune" : "") }, "Si din mening om et forslag"), " ", el("span", { class: "soft" }, "Alle kan svare på en høring.")),
      el("p", {}, el("strong", {}, "Vis: "), scopes, area ? [" · ", link(address(scope), "alle områder")] : null), choices(scope, area, chosen, kommuner, given.areas)), picture && picture.node),
      lostNames ? notFetched("kommunene og tjenesteområdene", () => route()) : null, lostCost ? notFetched("alle beløpene for " + chosen.name, () => route()) : null, ki, kommune ? table : null, severalPart(several(s), kommune || area),
      there(comingBody) && s.dated.length + s.undated.length ? search : null, adopted,
      section(2, "I Stortinget (" + number(s.bills.length) + ")", lost(billsBody, "lovforslagene i Stortinget", "Dette bygget har ingen liste over lovforslagene i Stortinget."), there(billsBody) ? [none(s.bills, "Ingen lovforslag til behandling"),
        s.bills.length ? el("p", { class: "soft" }, "Lovforslag Stortinget ikke er ferdig med, det med den nærmeste datoen først. Merket viser hvor langt forslaget er kommet, med Stortingets egne ord. Planlagte datoer kan flyttes, og et forslag kan falle.") : null,
        list(s.bills, b => billRow(b, s.open, now), n => "Vis " + number(n) + " lovforslag til", 8), stortingRead(billsBody), el("p", { class: "go" }, link("law-decisions", "Se hva Stortinget allerede har vedtatt"))] : null),
      section(3, "På høring (" + number(s.open.length) + ")", lost(hearingsBody, "høringene", "Dette bygget har ingen høringer."), there(hearingsBody) ? [el("p", {}, openWords(s.open, sent, ending), s.open.length ? " Den nærmeste fristen står først. Noen høringer gjelder en plan eller en strategi, ikke en lov." : null),
        list(s.open, h => hearingItem(h, now), n => "Vis " + number(n) + " høringer til"), undatedFold(s.sentWithoutDeadline, now), readNotes(hearingsBody), el("p", { class: "go" }, link("horinger" + (kommune ? "/kommune" : ""), "Se høringene hver for seg, også dem der fristen er ute"))] : null),
      euBody ? section(4, "På vei fra EU (" + number(s.eu.length) + ")", lost(euBody, "de nye EU-reglene", ""), there(euBody) ? s.eu.length ? euPart(s.eu, s.euNames) : none(s.eu, "Vi fant ingen nye EU-regler") : null) : null,
      kommune ? null : table, el("p", {}, el("strong", {}, "Allerede endret: "), link("changes", "sist endrede lover og forskrifter"), " · ", link("changed-sections", "endrede paragrafer")),
      caveats(joined([comingBody, billsBody, hearingsBody, euBody])));
    const ok = bodies.filter(there); foot(ok[0], ...ok.slice(1));
    if (picture && typeof IntersectionObserver !== "undefined") lawPicture.start(picture);
  }
  // The caveats of the lists as one, so that the box says each once.
  function joined(bodies) {
    const ok = bodies.filter(b => b && !b.failed), all = key => ok.flatMap(b => b[key] || []);
    return { caveats: all("caveats"), caveats_nb: all("caveats_nb"), caveats_nb_short: all("caveats_nb_short") };
  }
  return { open, draw, sorted, several, billRow, changeRow, euRow, byDocument, matter, narrowed, dates };
})();
