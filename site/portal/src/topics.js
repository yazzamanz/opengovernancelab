// ---- a kommune, a topic, or both, for a member of a kommunestyre (issue #753): #folkevalgt/<kommune's number|landet>/<topic> ----
// The figures are SSB's (/v1/topics, /v1/kommuner/{code}/topics, /v1/topics/{id}/kommuner). A program says where a kommune stands among those of its size,
// in words that judge nothing: high can be good or bad, and a small kommune's figures move much from year to year. The questions, what kommunestyret decides
// and the ways to go are a language model's, in the KI block. Nothing is ranked, and a figure is never called good or bad.
const topicPages = (() => {
  const COUNTRY = "landet", OUT = ["lowest", "highest"], LEAN = ["low", "high"], SIDE = { lowest: "low", low: "low", high: "high", highest: "high" };
  const PLACE = { lowest: "lavere enn i ni av ti", low: "lavere enn i tre av fire", middle: "omtrent som i de andre", high: "høyere enn i tre av fire", highest: "høyere enn i ni av ti" };
  const WAY = { anew: "Gjør arbeidet på en ny måte", together: "Samarbeid med andre kommuner", offer: "Endre tilbudet", money: "Bruk mer eller mindre penger" };
  const DOUBT = "Tallet kan ikke stemme, og er ikke sammenlignet med noe.";
  const BY_US = "Regnet ut av et program fra SSBs tall";
  const at = (code, topic) => "folkevalgt/" + (code || COUNTRY) + (topic ? "/" + enc(topic) : "");
  const lower = words => words.charAt(0).toLowerCase() + words.slice(1);
  const plain = (value, f) => Number(value).toLocaleString("nb-NO", { minimumFractionDigits: f.decimals, maximumFractionDigits: f.decimals });
  const say = (value, f) => value === null || value === undefined ? "–" : plain(value, f) + " " + f.unit;
  const sizeWords = words => (/^under/.test(words) ? words : words.replace(" og flere", " eller flere")) + " innbyggere";
  const groupOf = (f, size) => f.sizes.find(s => s.size === size) || {};
  const several = (n, one, many) => number(n) + " " + (n === 1 ? one : many);
  const listed = rows => rows.length < 2 ? rows.join("") : rows.slice(0, -1).join(", ") + " og " + rows[rows.length - 1];
  // SSB's page for exactly this figure, five years of it: for one kommune, or for all of them together.
  // The years before a kommune got a new number are under the old one (numbers_then), and the address then asks for both.
  const cell = (f, code, own) => code || f.country_code ? outside(f.exact.replace("{code}", code ? [...new Set(Object.values(own ? own.numbers_then : {})), code].join(",") : f.country_code), "Se tallene hos SSB") : outside("https://www.ssb.no/statbank/table/" + f.table_number, "Se tabellen hos SSB");
  const madeBy = f => f.divided_by === "residents" ? " Vi har delt på antall innbyggere." : f.divided_by === "whole" ? " Vi har regnet ut andelen." : "";

  // ---- what the table of spending leaves out (issue #1011) ----
  // The KOSTRA functions that no topic has, under the name a reader would give them. The sentence under the table is made from this list, and a test holds
  // every function outside the topics (topics.csv) to be on it. The last line is functions SSB's table has no amount on, so the page does not name them.
  const LEFT_OUT = [
    ["administrasjon", ["120"]],
    ["politisk styring, kontroll og revisjon", ["100", "110"]],
    ["voksenopplæring", ["213"]],
    ["kirke, tros- og livssynssamfunn og gravplasser", ["390", "392", "393"]],
    ["pensjonsposter som flyttes mellom år", ["170", "171", "172", "173"]],
    ["kraft og kommunal næringsvirksomhet", ["320", "321", "322"]],
    ["fellesutgifter, interkommunale samarbeid og tjenester utenfor kommunens vanlige ansvar", ["180", "190", "285", "290"]],
    ["øyeblikkelig hjelp med døgntilbud", ["256"]],
    ["arbeidsrettede tiltak", ["273"]],
    ["boligbygging og bomiljøtiltak", ["315"]],
    ["kulturminner", ["365"]],
    [null, ["254", "255", "304", "305"]],
  ];
  // `functions` is SSB's list for the whole country (/kostra-functions), or null when the build does not have it: then the whole list is named, without an amount.
  // Returns the names, how many functions with an amount stand outside both the topics and the list (said as "andre poster"), and SSB's sum for administration.
  function leftOut(topics, functions) {
    const inTopic = new Set(topics.flatMap(t => t.functions || [])), outside = functions ? functions.filter(f => !inTopic.has(f.code)) : null, has = code => !outside || outside.some(f => f.code === code);
    const named = LEFT_OUT.filter(([name, codes]) => name && codes.some(c => !inTopic.has(c) && has(c))).map(([name]) => name), listed = new Set(LEFT_OUT.flatMap(([, codes]) => codes));
    const admin = outside ? outside.find(f => f.code === "120" && f.net_operating_expenditure !== null && f.net_operating_expenditure !== undefined) : null;
    return { named, others: outside ? outside.filter(f => !listed.has(f.code) && f.net_operating_expenditure).length : 0, admin: admin ? { net: admin.net_operating_expenditure, year: admin.year } : null };
  }
  // The kommune's own net amount on administration, from /kommune-spending?functions=120 (issue #1507): null when the build does not have it,
  // and `net` null when SSB has no figure for the kommune. That is never told as 0.
  const ownAdmin = (spending, code, name) => { const row = spending ? spending.data.find(r => r.region_code === code) : null; return row ? { name: name || row.region_name, net: row.net, year: spending.page.year } : null; };   // `name` is the one the page uses for the kommune
  // An amount SSB gives in 1000 kroner, in words.
  const thousands = n => { const one = { minimumFractionDigits: 1, maximumFractionDigits: 1 }, size = Math.abs(n);
    return size >= 1e6 ? (n / 1e6).toLocaleString("nb-NO", one) + " milliarder kroner" : size >= 1e3 ? (n / 1e3).toLocaleString("nb-NO", one) + " millioner kroner" : number(n * 1000) + " kroner"; };
  // The sentences under the table. `own` is the kommune's own amount on administration (ownAdmin). Without it the amount is SSB's for all kommuner together, and the page says that it is.
  function leftOutNote(topics, body, own) {
    const out = leftOut(topics, body ? body.data.functions : null), year = out.admin ? out.admin.year || (body.data.totals || {}).year : null;
    const table = outside("https://www.ssb.no/statbank/table/12367", "SSB, tabell 12367"), more = link("kostra-functions/120", "Se hva administrasjon består av");
    const whole = out.admin ? "Alle kommunene til sammen brukte " + thousands(out.admin.net) + " netto på administrasjon" + (year ? " i " + year : "") + " (SSB, KOSTRA-funksjon 120). " : "";
    return el("p", { class: "soft", id: "ikke-i-tabellen" }, "Tabellen har ikke med alt kommunen bruker penger på. Vann, avløp og avfall er ikke med, fordi innbyggerne betaler for det med gebyrer. Disse er heller ikke med: "
      + out.named.join("; ") + (out.others ? "; og " + several(out.others, "annen post", "andre poster") + " i regnskapet" : "") + ". ",
      own && own.net !== null ? [own.name + " brukte " + thousands(own.net) + " netto på administrasjon i " + own.year + " (KOSTRA-funksjon 120, ", table, "). ", more]
        : own ? ["SSB har ikke noe tall for administrasjon i " + own.name + " for " + own.year + " (KOSTRA-funksjon 120, ", table, "). Tallet mangler. Det betyr ikke at kommunen brukte 0 kroner. ", whole, more]
        : out.admin ? ["Vi har ikke tallet for administrasjon i hver kommune. " + whole, more]
        : "Vi har ikke beløpene for disse.");
  }

  // The choice. Nothing is kept: the address holds it, and the reader's own kommune is filled in where they have chosen one before.
  function chooser(whole, kommuner, chosen) {
    const known = kommuner.map(k => ({ code: k.region_code, name: k.region_name })), now = known.find(k => k.code === (chosen || {}).code), says = el("p", { class: "soft", role: "status" });
    const field = el("input", { type: "text", id: "fv-kommune", list: "fv-kommuner", autocomplete: "off", placeholder: "Skriv navnet, eller la stå tom" });
    if (now) field.value = now.name;
    const topic = el("select", { id: "fv-tema" }, el("option", { value: "" }, "Alle temaer"), whole.topics.map(t => el("option", { value: t.id }, t.label)));
    topic.value = (chosen || {}).topic || "";
    const go = code => { const to = at(code, topic.value); if (location.hash.slice(1) === to) route(); else location.hash = to; };
    const place = locator(known, field, k => { field.value = k.name; says.textContent = k.name + " er valgt."; topic.focus(); });
    const form = el("form", { class: "fv-choose" }, place.box,
      el("div", {}, el("label", { for: "fv-kommune" }, "Kommune"), field, el("datalist", { id: "fv-kommuner" }, [...known].sort((a, b) => a.name.localeCompare(b.name, "nb")).map(k => el("option", { value: k.name })))),
      el("div", {}, el("label", { for: "fv-tema" }, "Tema"), topic), el("button", { type: "submit", class: "primary" }, "Vis"), says);
    form.addEventListener("submit", event => { event.preventDefault();
      if (!field.value.trim()) { if (topic.value) go(""); else { says.textContent = "Velg en kommune, et tema eller begge."; field.focus(); } return; }
      const found = kommunerNamed(known, field.value);
      if (found.length === 1) go(found[0].code);
      else if (found.length > 1 && found.length < 7) says.replaceChildren("Flere kommuner passer. Velg: ", ...found.map(k => el("button", { type: "button", onclick: () => go(k.code) }, k.name)));
      else { says.textContent = "Fant ikke én kommune med det navnet. Velg et navn fra listen."; field.focus(); } });
    return form;
  }
  const load = () => Promise.all([api("/topics").catch(notThere), api("/kommuner").catch(notThere)]);
  // On the page of the role: the choice first, with the reader's own kommune filled in.
  async function chooseHere(box) {
    let got;
    try { got = await load(); } catch (error) { if (!error || !error.failed) throw error; box.replaceChildren(notFetched("temaene", () => chooseHere(box))); return; }
    if (!got[0] || !got[1]) return;
    box.replaceChildren(el("section", { class: "block", id: "velg", "aria-labelledby": "velg-tittel" }, el("h2", { id: "velg-tittel" }, "Velg kommune, tema eller begge"),
      el("p", {}, "Få tallene for kommunen din, spørsmål du kan stille, og hva dere kan bestemme. Velg bare et tema for å se hele landet."), chooser(got[0].data, got[1].data, { code: (mineKommune() || {}).code })));
  }

  const jump = (id, words) => el("button", { type: "button", onclick: () => { const to = document.getElementById(id); to.scrollIntoView(); to.focus({ preventScroll: true }); } }, words);   // the block takes the focus: kiBlock gives it tabindex
  // One line for where a figure stands: the middle half of the kommuner of the size, the middle one, and this kommune. The words beside it say the same.
  function band(f, group, value) {
    const from = Math.min(group.tenth, value), to = Math.max(group.nine_tenths, value), width = to - from || 1, x = v => 4 + (v - from) / width * 192;
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), draw = (tag, attrs) => { const n = document.createElementNS(svg.namespaceURI, tag); for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v); svg.append(n); };
    for (const [k, v] of Object.entries({ viewBox: "0 0 200 20", class: "fv-band", "aria-hidden": "true" })) svg.setAttribute(k, v);
    draw("line", { x1: 4, x2: 196, y1: 10, y2: 10, class: "fv-line" });
    draw("rect", { x: x(group.quarter), y: 5, width: Math.max(2, x(group.three_quarters) - x(group.quarter)), height: 10, rx: 2, class: "fv-half" });
    draw("line", { x1: x(group.median), x2: x(group.median), y1: 3, y2: 17, class: "fv-mid" });
    draw("circle", { cx: x(value), cy: 10, r: 4, class: "fv-here" });
    return svg;
  }
  const yearsOf = (own, f) => Object.entries(own.years).map(([y, v]) => y + ": " + plain(v, f) + (own.numbers_then[y] ? " (nr. " + own.numbers_then[y] + ")" : "")).join(" · ");
  const thenNumber = (own, y) => own.numbers_then[y] ? " (da kommunen hadde nummer " + own.numbers_then[y] + ")" : "";
  const before = (own, f) => { const year = String(Number(f.year) - 1); if (own.years[year] === undefined) return "";
    return " I " + year + " var tallet " + plain(own.years[year], f) + thenNumber(own, year) + (own.place_before === own.place ? ", og det sto på samme sted blant de andre." : own.place_before ? ", som var " + PLACE[own.place_before] + "." : "."); };
  function outCard(f, own, size, code, heading) {
    const group = groupOf(f, size);
    return el("li", { class: "fv-out" }, el(heading, {}, f.label), el("p", { class: "fv-value" }, el("strong", {}, say(own.value, f)), " (" + f.year + ")"), band(f, group, own.value),
      el("p", {}, "Tallet er " + PLACE[own.place] + " kommuner på samme størrelse. I den midterste er det " + plain(group.median, f) + "." + before(own, f) + madeBy(f) + " ", cell(f, code, own), "."));
  }
  const standing = (t, mine, places) => t.figures.filter(f => mine[f.id] && places.includes(mine[f.id].place));
  // The questions a language model wrote for the figures that stand out here: one frame for each model and day.
  function questions(rows, mine) {
    const asks = rows.map(f => ({ f, ask: f.ask[SIDE[mine[f.id].place]] })).filter(r => r.ask && kiMarked(r.ask)), makers = [...new Set(asks.map(r => r.ask.mark))];
    return makers.map(mark => { const own = asks.filter(r => r.ask.mark === mark);
      return kiBlock("proposal", own[0].ask, { id: makers[0] === mark ? "sporsmal" : null, about: "til spørsmål" }, el("h2", {}, "Spørsmål du kan stille"), el("p", { class: "soft" }, "KI har skrevet spørsmålene til alle kommuner der tallet er slik, og har ikke lest kommunens egne saker. Paragrafen i parentes er loven punktet gjelder, ikke et bevis for årsaken."),
        el("ol", { class: "fv-ask" }, own.map(({ f, ask }) => el("li", {}, el("strong", {}, ask.claims[0].text), el("div", {}, "Tallet: " + lower(f.label) + ", " + say(mine[f.id].value, f) + "."),
          el("div", {}, "Kan ligge bak: ", ask.claims[1].text, " ", lawRefs(ask.claims)))))); });
  }
  const lawRefs = claims => { const all = [...new Map(claims.flatMap(c => c.sections).map(s => [s.section_id, s])).values()];
    return el("span", { class: "soft" }, "(", all.map((s, i) => [i ? "; " : "", link("section/" + enc(s.section_id), docName(s.document_title, s.document_short_title) + " " + sectionHead(s.section_number))]), ")"); };
  const claimList = claims => el("ul", { class: "ki-points" }, claims.map(c => el("li", {}, c.text, " ", lawRefs([c]))));
  const decides = t => t.decides && kiMarked(t.decides) ? kiBlock("proposal", t.decides, { id: "bestemmer", about: "om hva kommunestyret bestemmer" }, el("h2", {}, "Dette kan kommunestyret bestemme eller be om"), claimList(t.decides.claims)) : null;
  function ways(t) {
    const rows = t.ways.filter(kiMarked), makers = [...new Set(rows.map(w => w.mark))];
    return makers.map(mark => { const own = rows.filter(w => w.mark === mark);
      return kiBlock("proposal", own[0], { id: makers[0] === mark ? "veier" : null, about: "til veier videre" }, el("h2", {}, "Veier videre"), el("p", { class: "soft" }, "Rekkefølgen er ikke en rangering. Paragrafen i parentes er loven punktet gjelder, ikke et bevis for virkningen. Be om tall fra egen kommune før dere velger."),
        own.map(w => el("article", { class: "fv-way" }, el("h3", {}, WAY[w.id]), w.what.map(c => el("p", {}, c.text, " ", lawRefs([c]))), el("h4", {}, "For"), claimList(w.for), el("h4", {}, "Mot"), claimList(w.against)))); });
  }
  // Money to apply for, in the words of those who give it. A scheme whose day is over is left out by the reader's own day: the page can be older than that.
  function grantsOf(t, today = new Date().toISOString().slice(0, 10)) {
    const open = (t.grants || []).filter(g => !g.ends_on || g.ends_on >= today);
    return open.length ? el("section", { class: "group", id: "tilskudd" }, el("h2", { class: "small" }, "Tilskudd kommunen kan søke om"),
      el("p", { class: "soft" }, "Teksten er hentet ord for ord fra sidene til dem som gir pengene, " + day(open[0].read_on) + ". Vi har valgt ut ordningene, og det kan finnes flere. Les vilkårene på siden før dere søker."),
      el("ul", { class: "list" }, open.map(g => el("li", {}, el("h3", {}, outside(g.url, g.title)), el("p", {}, g.says + " " + g.money.join(" ")), el("p", {}, el("strong", {}, g.deadline)), el("p", { class: "soft" }, "Kilde: " + g.publisher))))) : null;
  }
  // What is on its way and not decided, in the words of those who say it. An item nobody has read again in time is left out by the reader's own day.
  function aheadOf(t, today = new Date().toISOString().slice(0, 10)) {
    const rows = (t.ahead || []).filter(g => g.read_again >= today);
    return rows.length ? el("section", { class: "group", id: "pa-vei" }, el("h2", { class: "small" }, "På vei, men ikke vedtatt"),
      el("p", { class: "soft" }, "Vi har valgt ut sakene. Teksten er ord for ord fra kildene. Det kan finnes flere."),
      el("ul", { class: "list" }, rows.map(g => el("li", {}, el("h3", {}, outside(g.url, g.title)), el("p", {}, g.says.map(s => "«" + s + "»").join(" ")), el("p", { class: "soft" }, "Kilde: " + g.publisher + ", " + day(g.said_on)))))) : null;
  }
  // What others have done, from the ideas the workbench of the kommuneleder has too. Only the names here: the whole idea stands on that page's own block.
  function ideasOf(t, body, most) {
    const rows = body && t.service_area_id ? body.data.filter(i => kiMarked(i) && i.areas.includes(t.service_area_id) && i.examples.length).slice(0, most || undefined) : [];
    if (!rows.length) return null;
    const makers = [...new Set(rows.map(i => i.written_on + i.generated_by.version))];
    return makers.map(m => { const own = rows.filter(i => i.written_on + i.generated_by.version === m);
      return kiBlock("proposal", { ...own[0], mark: null }, { about: "til andre måter å gjøre det på" }, el("h2", {}, "Dette har andre gjort"), el("ul", { class: "ki-points" }, own.map(i => el("li", {}, el("strong", {}, i.title), el("div", {}, "For: " + i.gives), el("div", {}, "Mot: " + i.costs),
        el("div", {}, "Eksempel: ", i.examples.map((e, n) => [n ? " " : "", e.who + ": " + e.did.replace(/\.$/, "") + " (", outside(e.source.url, e.source.publisher), ")."])))))); });
  }
  const table = (caption, heads, rows) => el("div", { class: "datatable" }, el("table", { class: "rows plain" }, el("caption", {}, caption), el("thead", {}, el("tr", {}, heads.map((h, i) => el("th", { scope: "col", class: i && h[1] ? "num" : null }, h[0])))),
    el("tbody", {}, rows.map(r => el("tr", {}, r.map((v, i) => i ? el("td", { class: heads[i][1] ? "num" : null, "data-head": heads[i][0] }, v) : el("th", { scope: "row" }, v)))))));
  function lawsOf(t, hearings, now = Date.now()) {
    // A law of the topic, a word for a service in its area (issue #1022), or a word for a service with one of the topic's KOSTRA functions in SSB's list (issue #1164); hearingItem says which.
    const codes = t.functions || [], byFunction = h => h.service_words.some(s => (s.kostra_functions || []).some(f => codes.includes(f.code)));
    const area = t.service_area_id || codes.length, tied = h => h.laws.some(l => t.laws.some(x => x.id === l.document_id)) || (t.service_area_id && h.service_words.some(s => s.service_area_id === t.service_area_id)) || byFunction(h);
    const about = hearings ? openOnes(hearings.data, now).filter(tied) : [];
    return el("section", { class: "group", id: "loven" }, el("h2", { class: "small" }, "Lovene på området"), t.laws.length ? el("ul", { class: "list" }, t.laws.map(l => el("li", {}, link("document/" + enc(l.id), docName(l.title, l.short_title)), " · ", link("duties-doc/" + enc(l.id), "mulige plikter for kommunen")))) : el("p", {}, "Vi har ikke koblet noen lov til dette temaet."),
      el("p", { class: "soft" }, "Vi har valgt lovene. Det kan finnes flere."), el("h3", {}, area ? "Åpne høringer på området" : "Åpne høringer om lovene"),
      !hearings ? el("p", {}, "Høringene er ikke med akkurat nå.") : about.length ? [el("p", { class: "soft" }, "Et program har funnet navnet på en lov" + (area ? " eller et ord for en tjeneste" : "") + " i tittelen eller omtalen. " + (codes.length ? "En tjeneste hører til temaet når den har en av temaets KOSTRA-funksjoner (" + codes.join(", ") + ") i SSBs liste. " : "") + "Det kan ta feil. ", notReviewed()), el("ul", { class: "list" }, about.map(h => hearingItem(h, now)))]
        : el("p", {}, "Vi fant ingen åpen høring som nevner lovene" + (area ? " eller en tjeneste på området" : "") + " i tittelen eller omtalen. Det kan likevel finnes en."), hearings ? readNotes(hearings) : null,
      el("p", {}, link("horinger", "Se alle høringene")));
  }
  const top = (over, title, whole, kommuner, chosen, ...links) => [trailBar(), el("p", { class: "overline" }, "Kommunalpolitikk" + (over ? " · " + over : "")), el("h1", { class: "small" }, title),
    el("details", { class: "more not-in-note" }, el("summary", {}, "Bytt kommune eller tema"), chooser(whole, kommuner, chosen)), el("p", { class: "not-in-note" }, links.filter(Boolean).map((l, i) => [i ? " · " : "", l]))];
  const comparedWith = (whole, k, count) => "Vi har sammenlignet " + k.region_name + " med alle kommuner som har " + sizeWords(whole.sizes[k.size]) + (count ? " (" + number(count) + " kommuner)" : "") + ".";

  // Both: one topic in one kommune.
  async function both(whole, kommuner, t, code) {
    const movedOn = pageWatch();
    const [own, hearings, others, bodies] = [await api("/kommuner/" + enc(code) + "/topics"), await api("/hearings").catch(notThere), await api("/service-ideas").catch(notThere), []], k = own.data, mine = k.figures, name = k.region_name;
    const ready = t.id === kommuneStatus.READY_TOPIC, page = ready ? await api("/kommuner/" + enc(code)).catch(notThere) : null, danger = ready ? await kommuneStatus.dangers(code, name, page) : [];
    if (movedOn()) return;
    if (page) bodies.push(page);
    const out = standing(t, mine, OUT), lean = standing(t, mine, LEAN), asked = out.length ? out : lean, have = t.figures.filter(f => mine[f.id] && mine[f.id].value !== null), odd = have.filter(f => mine[f.id].doubtful);
    const one = f => el("li", {}, f.label + ": ", el("strong", {}, say(mine[f.id].value, f))), names = side => out.filter(f => mine[f.id].place === side).map(one);
    const side = (words, rows) => rows.length ? el("li", {}, el("strong", {}, words), el("ul", {}, rows)) : null;
    const count = Math.max(...t.figures.map(f => groupOf(f, k.size).kommuner || 0)), missing = t.figures.filter(f => !have.includes(f));
    // Which of the years shown are under an old number, or why the years before today's number are not here: the same words as on the kommune's own page.
    const numbers = numberNotes(k, have.flatMap(f => Object.entries(mine[f.id].numbers_then).map(([year, number_then]) => ({ year, number_then }))),
      [...new Set(have.flatMap(f => Object.keys(f.country_years || {}).filter(y => y <= f.year && mine[f.id].years[y] === undefined)))]).words;
    const asks = questions(asked, mine).filter(Boolean), may = decides(t), go = ways(t).filter(Boolean), money = grantsOf(t), coming = aheadOf(t), ahead = [ready ? ["farer", "Farer og kriser"] : null, asks.length ? ["sporsmal", "Spørsmål du kan stille"] : null, may ? ["bestemmer", "Dette kan dere bestemme"] : null, go.length ? ["veier", "Veier videre"] : null, money ? ["tilskudd", "Tilskudd dere kan søke om"] : null, coming ? ["pa-vei", "På vei, men ikke vedtatt"] : null].filter(Boolean);
    visit(t.label + " i " + name);
    if (hearings) bodies.push(hearings);
    show(top(name, t.label + " i " + name, whole, kommuner, { code, topic: t.id }, link(at(code), "Alle temaer i " + name), link(at("", t.id), t.label + " i hele landet"), link(caseAt(code), "Sjekk en sak før møtet"), link("kommune/" + enc(code), "Kommunens side")),
      el("section", { class: "group fv-short", id: "kort" }, el("h2", { class: "small" }, "Kort sagt"),
        !have.length ? el("p", {}, "SSB har ingen tall om dette for " + name + ".") : out.length ? el("ul", { class: "ki-points" }, side("Høyere enn i ni av ti kommuner på samme størrelse", names("highest")), side("Lavere enn i ni av ti kommuner på samme størrelse", names("lowest")))
          : el("p", {}, "Ingen av de " + number(have.length) + " tallene skiller seg klart ut fra kommuner på samme størrelse." + (lean.length ? " Nærmest er " + listed(lean.map(f => lower(f.label))) + "." : "")),
        ahead.length ? el("p", { class: "fv-jump not-in-note" }, el("span", {}, "Lenger ned:"), ahead.map(([id, words]) => jump(id, words))) : null,
        el("p", { class: "soft" }, comparedWith(whole, k, count), " Høyt eller lavt er verken bra eller dårlig i seg selv. ", k.size === 0 ? "I en liten kommune kan noen få personer flytte et tall mye fra år til år. " : "", BY_US, ".")),
      danger,
      out.length ? el("section", { class: "group", id: "skiller" }, el("h2", { class: "small" }, "Dette skiller seg ut"), el("p", { class: "soft" }, "Det mørke feltet er den midterste halvparten av kommunene på samme størrelse. Streken er den midterste kommunen, og prikken er " + name + "."), el("ul", { class: "cards" }, out.map(f => outCard(f, mine[f.id], k.size, code, "h3")))) : null,
      asks, may, go, money, coming, ideasOf(t, others),
      have.length ? el("section", { class: "group", id: "tallene" }, el("h2", { class: "small" }, "Alle tallene"), table("Siste år SSB har tall for. Midten er den midterste kommunen på samme størrelse.", [["Tall"], [name, true], ["Midten", true], ["Landet", true], ["Sammenlignet"]],
        have.map(f => { const own1 = mine[f.id]; return [[f.label, el("div", { class: "soft" }, f.unit + ", " + f.year + "." + madeBy(f) + " ", cell(f, code, own1))], plain(own1.value, f), groupOf(f, k.size).median === null || groupOf(f, k.size).median === undefined ? "–" : plain(groupOf(f, k.size).median, f), f.country === null ? "–" : plain(f.country, f),
          [own1.doubtful ? DOUBT : own1.place ? PLACE[own1.place].replace(/^./, c => c.toUpperCase()) : "For få kommuner å sammenligne med", Object.keys(own1.years).length > 1 ? el("details", {}, el("summary", {}, "Se årene"), yearsOf(own1, f)) : null]]; })),
        numbers.length ? el("p", { class: "soft" }, numbers.join(" ")) : null,
        missing.length ? el("p", { class: "soft" }, "SSB har ikke tall for " + name + " om: " + listed(missing.map(f => lower(f.label))) + ". Det betyr ikke at tallet er null.") : null, odd.length ? el("p", { class: "note" }, several(odd.length, "tall kan", "tall kan") + " ikke stemme, for eksempel fordi det er over 100 prosent. Spør administrasjonen hva kommunen har meldt inn.") : null) : null,
      lawsOf(t, hearings), t.service_area_id ? el("p", {}, link("krav/" + enc(t.service_area_id) + "/alt/" + enc(code), "Se hva loven krever på området, og hva staten kan gjøre")) : null, caveats(whole.body));
    foot(whole.body, own, ...bodies);
  }

  // A kommune alone: its status, what to look into and what it can do (status.js), then every topic with what stands out in each.
  async function kommuneAlone(whole, kommuner, code) {
    const movedOn = pageWatch();
    const [own, page, sheets, others] = [await api("/kommuner/" + enc(code) + "/topics"), await api("/kommuner/" + enc(code)).catch(notThere), await api("/decision-sheets").catch(notThere), await api("/service-ideas").catch(notThere)], k = own.data, mine = k.figures, name = k.region_name;
    const functions = await api("/kostra-functions").catch(notThere);   // SSB's functions for the whole country: what the table of spending leaves out is read against it
    const admin = await api("/kommune-spending", { functions: "120" }).catch(notThere);   // each kommune's own amount on administration, which no topic has (issue #1507)
    if (movedOn()) return;
    const rows = whole.topics.map(t => ({ t, out: standing(t, mine, OUT) })), cases = sheets ? sheets.data.filter(s => s.region_code === code && kiMarked(s)) : [];
    const spent = whole.topics.map(t => ({ t, f: t.figures.find(f => f.id === "brukt-" + t.id) })).filter(r => r.f && mine[r.f.id] && mine[r.f.id].value !== null), about = page && page.data;
    const look = kommuneStatus.watch(whole, k, about, code, comparedWith(whole, k)), can = kommuneStatus.chances(whole, look.picked, others, code).filter(Boolean);
    visit(name + " for folkevalgte");
    show(top(name, "Slik står det til i " + name, whole, kommuner, { code }, link("kommune/" + enc(code), "Kommunens side"), link(caseAt(code), "Sjekk en sak før møtet")),
      el("p", { class: "fv-jump not-in-note" }, [["status-na", "Status nå"], ["se-pa", "Dette bør du se på"], can.length ? ["muligheter", "Muligheter"] : null, ["temaer", "Alle temaene"]].filter(Boolean).map(([id, words]) => jump(id, words))),
      kommuneStatus.status(kommuneStatus.rowsOf(whole, k, about, code)), page ? null : el("p", { class: "note" }, "Vi har ikke tallene fra kommunens side akkurat nå, så noe av statusen mangler."),
      about && about.brief ? el("p", {}, link("kommune/" + enc(code), "Les KI-oppsummeringen av hva som er på vei i kommunen"), ".") : null, look.node, look.asks, can,
      cases.length ? el("section", { class: "group" }, el("h2", { class: "small" }, "Saker å gjøre seg klar til"), el("ul", { class: "list" }, cases.map(s => el("li", {}, link(meetingAddress(s), s.question)))), el("p", { class: "soft" }, "Sakene er forslag fra KI. ", notReviewed())) : null,
      el("section", { class: "group", id: "temaer", tabindex: "-1" }, el("h2", { class: "small" }, "Tema for tema"), el("ul", { class: "cards" }, rows.map(({ t, out }) => el("li", { class: "fv-out" }, el("h3", {}, link(at(code, t.id), t.label)), el("p", { class: "soft" }, t.covers),
        out.length ? el("ul", {}, out.slice(0, 3).map(f => el("li", {}, (mine[f.id].place === "highest" ? "Høyt: " : "Lavt: ") + lower(f.label) + ", " + say(mine[f.id].value, f)))) : el("p", {}, "Ingen tall skiller seg klart ut."), out.length > 3 ? el("p", { class: "soft" }, "Og " + number(out.length - 3) + " til.") : null)))),
      spent.length ? el("section", { class: "group", id: "pengene" }, el("h2", { class: "small" }, "Slik brukte kommunen pengene i " + spent[0].f.year), table("Kroner per innbygger, netto driftsutgifter. Vi har delt SSBs tall på antall innbyggere.", [["Tema"], [name, true], ["Midten", true], ["Landet", true], ["Sammenlignet"]],
        spent.map(({ t, f }) => [[link(at(code, t.id), t.label), " ", el("span", { class: "soft" }, cell(f, code))], plain(mine[f.id].value, f), groupOf(f, k.size).median === null ? "–" : plain(groupOf(f, k.size).median, f), plain(f.country, f), mine[f.id].place ? PLACE[mine[f.id].place].replace(/^./, c => c.toUpperCase()) : "–"])),
        leftOutNote(whole.topics, functions, ownAdmin(admin, code, name))) : null, caveats(whole.body));
    foot(whole.body, own, ...[page, sheets, others, spent.length ? functions : null, spent.length ? admin : null].filter(Boolean));
  }

  // A topic alone: the whole country, by size of kommune, and every kommune in alphabetical order.
  async function topicAlone(whole, kommuner, t) {
    const movedOn = pageWatch();
    const [all, hearings, others] = [await api("/topics/" + enc(t.id) + "/kommuner"), await api("/hearings").catch(notThere), await api("/service-ideas").catch(notThere)];
    if (movedOn()) return;
    const pairs = t.figures.map(f => { const year = String(Number(f.year) - 1), was = (f.country_years || {})[year]; return { f, was, year }; }).filter(r => r.f.country !== null && r.was !== undefined);
    const moved = pairs.map(r => ({ ...r, by: (r.f.country - r.was) / Math.abs(r.was || 1) })).filter(r => Math.abs(r.by) >= .05);
    const wide = t.figures.map(f => ({ f, s: f.sizes[0] || {}, b: f.sizes[f.sizes.length - 1] || {} })).filter(r => r.s.median > 0 && r.b.median > 0 && (r.s.median / r.b.median >= 1.5 || r.b.median / r.s.median >= 1.5));
    const change = r => r.f.label + (r.by > 0 ? " har gått opp" : " har gått ned") + " fra " + plain(r.was, r.f) + " til " + say(r.f.country, r.f) + ".";
    const pick = el("select", { id: "fv-tall" }, t.figures.map(f => el("option", { value: f.id }, f.label + " (" + f.unit + ")"))), place = el("div", {});
    const list = () => { const f = t.figures.find(x => x.id === pick.value), size = k => sizeWords(whole.sizes[k.size]), v = k => k.values[f.id] || [null, null, false];
      place.replaceChildren(dataTable(f.label + ", " + f.unit + ", " + f.year + ". Kommunene står i alfabetisk rekkefølge til du velger noe annet.", [
        { head: "Kommune", value: k => k.region_name, cell: k => link(at(k.region_code, t.id), k.region_name) }, { head: "Tall", number: true, value: k => v(k)[0], cell: k => v(k)[0] === null ? "–" : [plain(v(k)[0], f), v(k)[2] ? el("div", { class: "soft" }, "Kan ikke stemme") : null] },
        { head: "Blant kommuner på samme størrelse", value: k => v(k)[1] ? PLACE[v(k)[1]] : "–" }, { head: "Størrelse", value: size }],
        [...all.data.kommuner].sort((a, b) => a.region_name.localeCompare(b.region_name, "nb")), { id: "fv-alle", label: "Finn kommunen" })); };
    pick.addEventListener("change", list); list();
    visit(t.label + " i hele landet");
    show(top("Hele landet", t.label + " i hele landet", whole, kommuner, { topic: t.id }, link("folkevalgt", "Alle temaer"), mineKommune() && mineKommune().name ? link(at(mineKommune().code, t.id), t.label + " i " + mineKommune().name) : null),
      el("section", { class: "group fv-short", id: "kort" }, el("h2", { class: "small" }, "Kort sagt"), el("ul", { class: "ki-points" },
        moved.length ? el("li", {}, el("strong", {}, "Endret mest siden året før"), el("ul", {}, [...moved].sort((a, b) => Math.abs(b.by) - Math.abs(a.by)).slice(0, 4).map(r => el("li", {}, change(r))))) : pairs.length ? el("li", {}, "Ingen av tallene for landet har endret seg med mer enn fem prosent siden året før.") : null,
        wide.length ? el("li", {}, el("strong", {}, "Stor forskjell mellom de minste og de største kommunene"), el("ul", {}, wide.slice(0, 3).map(r => el("li", {}, r.f.label + ": " + plain(r.s.median, r.f) + " i den midterste av de minste og " + say(r.b.median, r.f) + " i den midterste av de største.")))) : null), el("p", { class: "soft" }, "Prisene kan ha steget i samme tid; vi har ikke regnet det ut av kronebeløpene. ", BY_US, ".")),
      el("section", { class: "group", id: "spredning" }, el("h2", { class: "small" }, "Landet og kommuner på hver størrelse"), table("Landet er SSBs tall for alle kommunene samlet. De andre kolonnene er den midterste kommunen på hver størrelse.", [["Tall"], ["Landet", true], ...whole.sizes.map(s => [s.replace(/^under/, "Under"), true])],
        t.figures.map(f => [[f.label, el("div", { class: "soft" }, f.unit + ", " + f.year + "." + madeBy(f) + " ", cell(f))], f.country === null ? "–" : plain(f.country, f), ...whole.sizes.map((_, i) => { const m = groupOf(f, i).median; return m === null || m === undefined ? "–" : plain(m, f); })]))),
      t.id === kommuneStatus.READY_TOPIC ? [el("p", {}, link("farekart", "Se farekartet for hele landet")), kommuneStatus.crises()] : null, decides(t), ways(t), grantsOf(t), aheadOf(t), ideasOf(t, others),
      el("section", { class: "group", id: "kommunene" }, el("h2", { class: "small" }, "Se hver kommune"), el("p", {}, el("label", { for: "fv-tall" }, "Velg tall "), pick), place), lawsOf(t, hearings), caveats(whole.body));
    foot(whole.body, all, ...[hearings].filter(Boolean));
  }

  async function open(code, topic) {
    const movedOn = pageWatch();
    const [body, all] = await load();
    if (movedOn()) return;
    if (!body || !all) { show(el("h1", { class: "small" }, "Tallene for temaene er ikke med akkurat nå"), el("p", {}, link("kommune", "Se kommunens side i stedet"))); foot(...[body, all].filter(Boolean)); return; }
    const whole = { ...body.data, body }, kommuner = all.data, t = topic ? whole.topics.find(x => x.id === topic) : null, k = code && code !== COUNTRY ? kommuner.find(x => x.region_code === code) : null;
    if ((topic && !t) || (code && code !== COUNTRY && !k)) {   // a mistyped or outdated address is said, and no figures stand under it
      show(el("h1", { class: "small" }, topic && !t ? "Vi fant ikke temaet" : "Vi fant ingen kommune med nummer " + code), el("p", {}, "Velg kommune, tema eller begge her."), chooser(whole, kommuner, { topic: t ? t.id : "", code: k ? code : "" })); foot(body); return;
    }
    if (t && k) return both(whole, kommuner, t, code);
    if (t) return topicAlone(whole, kommuner, t);
    if (k) return kommuneAlone(whole, kommuner, code);
    visit("Velg kommune og tema");
    show(trailBar(), el("p", { class: "overline" }, "Kommunalpolitikk"), el("h1", { class: "small" }, "Velg kommune, tema eller begge"), el("p", { class: "lead" }, "Få tallene for kommunen din, spørsmål du kan stille, og hva dere kan bestemme."), chooser(whole, kommuner, { code: (mineKommune() || {}).code }),
      el("section", { class: "group" }, el("h2", { class: "small" }, "Temaene i hele landet"), el("ul", { class: "cards" }, whole.topics.map(x => el("li", { class: "fv-out" }, el("h3", {}, link(at("", x.id), x.label)), el("p", { class: "soft" }, x.covers), el("p", {}, several(x.figures.length, "tall", "tall") + " per kommune"))))), caveats(body));
    foot(body);
  }
  return { open, chooseHere, parts: { lawsOf, say, plain, lower, listed, several, cell, groupOf, standing, lawRefs, claimList, questions, ideasOf, PLACE, WAY, OUT, at, thenNumber, LEFT_OUT, leftOut, leftOutNote, ownAdmin } };
})();
