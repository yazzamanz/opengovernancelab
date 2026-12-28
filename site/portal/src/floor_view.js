// ---- SIM Norge, the floor first (the owner, 27 December 2026): secure what nobody should lack, and build the economy on top. ----------------------
// All the reckoning is floorModel's, and every word and number about a need or a project is a row of the build's (data/simulator.json, `floor`).
// The two layers stand apart everywhere, and are never added up to one score. The reader's plan is kept in this browser alone, and is also the address.
const floorPage = (() => {
  const { YEARS, TERMS } = floorModel, KEPT = "sim.floor";
  const nf = (n, d = 0) => Number(n.toFixed(d)).toLocaleString("nb-NO", { minimumFractionDigits: 0, maximumFractionDigits: d }).replace("-", "−").replace(/^−(?=0([.,]0+)?$)/, "");
  const folk = k => k >= 1000 ? nf(k / 1000, 1) + " millioner" : nf(Math.round(k) * 1000);
  const low = s => /^(KI|IT)\b/.test(s) ? s : s.charAt(0).toLowerCase() + s.slice(1), capital = s => s.charAt(0).toUpperCase() + s.slice(1);
  const listed = words => words.join(", ").replace(/, ([^,]*)$/, " og $1");
  const fill = (node, ...kids) => node.replaceChildren(...kids.flat(9).filter(k => k !== null && k !== undefined && k !== false && k !== ""));
  const kind = (words, cls) => el("span", { class: "tag sim-kind" + (cls ? " " + cls : "") }, words), sources = links => links.map((l, i) => [i ? " · " : "", outside(l.url, l.words)]);
  const RESTS_ON = { source: "satt etter kilden", reckoned: "regnet ut fra kilder", today: "som i dag", choice: "et valg i spillet", judgement: "ingen kilde – skjønn" };
  const TOGETHER = [["De som trenger det mest", ["pod1", "food30"]], ["De som bor dårligst", ["pod2", "food90"]], ["Alle som vil", ["pod3", "food_all"]]];   // homes and food in three steps
  const APART = ["pod_rules", "plots", "village"], MARKET = "market", SERVICE = "service";
  // What the first small communities could be measured against. The game's own number stands beside what is found.
  const TO_MEASURE = ["pod_old.eases", "village.eases", "village.learns", "pod_run", "v_run", "v_lead"];

  // ---- the picture: planks with holes, posts that hold or have snapped, and the city on top -------------------------------------------------------------
  function planks(o) {
    const L = o.lack || 0, holes = [[], [2], [1, 3], [1, 2, 4], [0, 1, 3, 4]][!o.known || o.reached ? 0 : L > 400 ? 4 : L > 200 ? 3 : L > 80 ? 2 : 1], out = [];
    for (let i = 0; i < 5; i++) {
      const x = i * 20 + 1;
      if (!o.known) out.push(svg("rect", { x, y: 1, width: 18, height: 24, class: "fl-unknown" }));
      else if (holes.includes(i)) out.push(svg("path", { d: `M${x} 0h18v5l-5 4-4-3-5 4-4-3z`, class: "fl-dark" }));
      else out.push(svg("rect", { x, y: 0, width: 18, height: 25, class: "fl-wood" }), svg("rect", { x, y: 19, width: 18, height: 6, class: "fl-dark" }));
    }
    if (o.supply !== null) for (const [i, x] of [16, 78].entries()) out.push(o.enough || !i ? svg("rect", { x, y: 25, width: 7, height: 45, class: "fl-dark" }) : svg("path", { d: `M${x} 25h7v14l-7 6zM${x + 7} 70h-7v-14l9-7z`, class: "fl-broken" }));
    return svg("svg", { viewBox: "0 0 100 72", preserveAspectRatio: "none", "aria-hidden": "true" }, out);
  }
  function city(each, built) {
    const grown = each / 100, out = [];
    for (let i = 0; i < Math.round(9 + (grown - 1) * 26) + built * 2; i++) {
      const w = 26 + (i * 37 % 19), h = Math.min(138, (34 + (i * 53 % 61)) * grown), x = 400 + (i % 2 ? -1 : 1) * Math.ceil(i / 2) * 35 - w / 2;
      if (x < 0 || x > 770) continue;
      out.push(svg("rect", { x, y: 150 - h, width: w, height: h, class: i % 3 ? "fl-house" : "fl-house2" }));
      for (let y = 156 - h; y < 140; y += 13) out.push(svg("path", { d: `M${x + 6} ${y}h5v6h-5zM${x + w - 11} ${y}h5v6h-5z`, class: "fl-window" }));
    }
    return svg("svg", { viewBox: "0 0 800 150", preserveAspectRatio: "xMidYMax meet", "aria-hidden": "true" }, out);
  }

  function draw(body, lovlab) {   // lovlab: the case in Lovlab on factory-made homes, when the build has it
    const data = body.data, rows = data.floor.filter(kiMarked), M = floorModel.make(rows, floorModel.startOf(data)), { NEEDS, PROJECTS, given } = M;
    const values = Object.fromEntries(rows.flatMap(r => r.values).map(v => [v.key, v])), project = id => PROJECTS.find(p => p.id === id), need = id => NEEDS.find(n => n.id === id);
    const plans = M.of("plan"), laws = M.of("law"), groups = M.of("assumption"), measured = NEEDS.filter(n => n.row.known.length);
    let plan = {}, term = 0, changed = {}, luck = true, open = null, S, a;
    const part = Object.fromEntries(["scene", "detail", "sum", "turn", "homes", "floor", "top", "course", "fields"].map(k => [k, el("div")])), told = el("p", { class: "soft", role: "status" }), by = (words, of) => [kind(words, "draft merke-ki"), kiBeside(...of)], ai = (words, ...of) => el("p", {}, by(words || "Forslag fra KI", of.length ? of : rows));   // who wrote it, when and "Ikke validert" beside every text of AI's
    part.fields.className = "fl-assumed";
    const toAssumptions = id => { const all = document.getElementById("fl-antakelser"), one = id && document.getElementById("fl-g-" + id) || all; all.open = one.open = true; one.scrollIntoView(); one.querySelector("summary").focus({ preventScroll: true }); };
    const worked = () => { const to = link("simnorge/gulvet", "Bygger på KI-antakelser, ikke validert" + (Object.keys(changed).length ? ", noen endret av deg" : "")); to.addEventListener("click", e => { e.preventDefault(); toAssumptions(); }); return [kind("Regnet ut av modellen"), " ", to, "."]; };
    const v = k => a[k] || 0, of = (p, k) => v(p.id + "." + k);
    const button = (key, words, act, more) => el("button", { type: "button", "data-key": key, onclick: act, ...more }, words);

    // ---- kept here and in the address --------------------------------------------------------------------------------------------------------------
    const said = () => { const other = Object.entries(changed).map(([k, n]) => k + "=" + n).join(","); return [Object.keys(plan).length || other || !luck ? M.codeOf(plan) : "", other && "a:" + other, luck ? "" : "r:0"].filter(Boolean).join("/"); };
    function save() { keep.set(KEPT, said()); if (/^#simnorge\/gulvet(\/|$)/.test(location.hash)) history.replaceState(null, "", "#simnorge/gulvet" + (said() ? "/" + said() : "")); }
    function restore(parts) {
      const asked = parts.length > 0, all = asked ? parts : (keep.get(KEPT) || "").split("/").filter(Boolean), found = mark => (all.find(x => x.startsWith(mark)) || "").slice(mark.length);
      const p = all.length ? M.planOf(all[0]) : {}, c = M.usable(Object.fromEntries(found("a:").split(",").filter(Boolean).map(x => x.split("=")).map(([k, n]) => [k, Number(n)])));
      if (p) { plan = p; changed = c || {}; luck = found("r:") !== "0"; if (Object.keys(plan).length) term = TERMS; }
      return asked && !p;
    }

    // ---- what the reader sees first: what is missing today, what happens with no new choice, and what must be decided ----------------------------------------
    function summary() {
      const still = M.play({}), begin = still[0], end = still[TERMS], most = NEEDS.filter(n => begin.needs[n.id].lack !== null && !n.staff).sort((x, y) => begin.needs[y.id].lack - begin.needs[x.id].lack), staff = NEEDS.filter(n => n.staff && end.needs[n.id].short > .5), uncounted = NEEDS.filter(n => values["l_" + n.id] === undefined);
      return [el("p", {}, "Slik er det i dag, og slik går det i spillet hvis ingen gjør noe nytt:"), el("ul", { class: "ready" },
        el("li", {}, el("strong", {}, "Mange mangler noe alt i dag. "), kind("Fra kilden", "ok"), most.slice(0, 3).map(n => { const x = values["l_" + n.id]; return [` ${folk(x.value)} ${low(x.what)}`, x.rests_on === "source" ? "" : ` (regnet om til antall folk: ${low(x.how).replace(/\.$/, "")})`, ". ", sources(x.links), "."]; }), " Noen kan være talt flere ganger."),
        el("li", {}, el("strong", {}, "Tjenestene får for få folk. "), worked(), ` I ${end.year} mangler ` + listed(staff.map(n => low(n.title) + " " + nf(Math.round(end.needs[n.id].short) * 1000))) + " årsverk."),
        el("li", {}, el("strong", {}, "Noe vet vi ikke. "), "Vi har ikke funnet tall på hvor mange som mangler " + listed(uncounted.map(n => low(n.title))) + ". Spillet kaller dem derfor aldri sikret.")),
        el("p", {}, el("strong", {}, "Dette må vi velge: "), "Hvilke hull tetter vi først? Skal noen få hjem og mat garantert, og hvem begynner vi med? Hvor mye av pengene og folkene skal gå til å bygge økonomien oppå, som betaler for gulvet senere?")];
    }

    // ---- the two layers in one picture -----------------------------------------------------------------------------------------------------------------------
    const says = (o, n) => !o.known ? "Ingen tall ennå" : o.ok ? (o.half ? "Nok folk på jobb" : "Sikret") : capital([o.reached ? "" : folk(o.lack) + " " + (n.lacks || "mangler det"), o.enough ? "" : "leverer for lite"].filter(Boolean).join(", "));
    const builtOn = () => PROJECTS.filter(p => p.layer === "top" && plan[p.id] < term);
    function scene() {
      const st = S[term], tiles = (group, title, words) => el("section", {}, el("h3", {}, title + " ", el("span", {}, words)), el("ul", { class: "fl-tiles fl-" + group }, NEEDS.filter(n => n.group === group).map(n => el("li", {}, button("need-" + n.id, [planks(st.needs[n.id]), el("b", {}, n.title), el("span", {}, says(st.needs[n.id], n))], () => { open = open === n.id ? null : n.id; refresh(); }, { "aria-expanded": String(open === n.id) })))));
      fill(part.scene, el("div", { class: "fl-years", role: "group", "aria-label": "Gå til et år" }, YEARS.map((y, i) => button("year-" + i, String(y), () => { term = i; refresh(); }, { "aria-pressed": String(i === term) }))),
        el("div", { class: "fl-city" }, el("div", {}, el("h3", {}, "Økonomien oppå"), el("p", {}, term ? `I ${st.year} skaper den ${st.each >= 100 ? nf(st.each - 100) + " prosent mer" : nf(100 - st.each) + " prosent mindre"} per innbygger enn ved starten.` : "Den betaler for gulvet og låner det folk. Den teller aldri som et tettet hull.")), city(st.each, builtOn().length)),
        el("div", { class: "fl-floor" }, tiles(SERVICE, "Tjenestene dekker det.", "Hold det oppe"), tiles(MARKET, "Hver husholdning kjøper det.", "Bygg det")),
        el("p", {}, worked()), el("p", { class: "soft" }, "Hull betyr at folk mangler dette. Knekt stolpe betyr at landet ikke klarer å levere nok. Trykk på et behov for å se mer."));
    }
    function detail() {
      if (!open) return fill(part.detail);
      const n = need(open), st = S[term], o = st.needs[n.id], from = a["l_" + n.id], help = PROJECTS.filter(p => p.fills === n.id || p.does(n.id).length);
      fill(part.detail, el("section", { class: "fl-box" }, el("h3", {}, n.title + ": " + low(n.promise)), ai("Skrevet av KI", n.row), el("p", {}, worked()),
        !o.known ? el("p", {}, "Vi fant ikke noe tall på hvor mange som mangler dette. Spillet gjetter ikke, og derfor blir det aldri regnet som sikret.") : null,
        from !== undefined ? el("p", {}, `${folk(from)} ${low(values["l_" + n.id].what)} når spillet starter. I ${st.year} er det ${folk(o.lack)}.`) : n.staff ? el("p", {}, "Vi vet ikke hvor mange som mangler dette i dag. " + (o.lack > .5 ? `Fordi det er for få folk på jobb, går ${folk(o.lack)} uten i spillet i ${st.year}.` : "Spillet teller bare dem som går uten når det blir for få folk på jobb.")) : null,
        n.staff ? el("p", {}, `Tjenesten har ${nf(o.supply)} prosent av folkene den trenger${o.short > .5 ? `, og mangler ${nf(Math.round(o.short) * 1000)}` : ""}. Den må ha ${nf(o.target)}.`) : null, n.supply ? el("p", {}, `${nf(o.supply)} prosent ${n.supply}. Målet i spillet er ${nf(o.target)}.`) : null,
        el("p", {}, help.length ? "Dette hjelper: " + help.map(p => low(p.row.title)).join("; ") + "." : "Spillet har ingen prosjekter for dette ennå."), el("p", { class: "soft" }, "Målte tall og lovens ord står under «Dette vet vi i dag».")));
    }
    function sums() {
      const st = S[term], state = n => st.needs[n.id], names = l => listed(l.map(n => low(n.title))), ok = NEEDS.filter(n => state(n).ok && !state(n).half), half = NEEDS.filter(n => state(n).ok && state(n).half), holes = NEEDS.filter(n => state(n).known && !state(n).ok), unknown = NEEDS.filter(n => !state(n).known), top = builtOn();
      fill(part.sum, el("section", { class: "fl-box", "aria-live": "polite" }, el("p", {}, worked(), " De to lagene legges aldri sammen til én poengsum."), el("h3", {}, "Gulvet i " + st.year), el("p", {}, (ok.length ? "Sikret er " + names(ok) + ". " : "Ingen behov er sikret. ") + (holes.length ? "Hull i " + names(holes) + ". " : "Ingen kjente hull. ") + (half.length ? "Nok folk i " + names(half) + ", men vi vet ikke om alle får det de trenger. " : "") + "Uten tall: " + names(unknown) + "."),
        el("h3", {}, "Økonomien oppå i " + st.year), el("p", {}, (top.length ? "Du har bygd oppå: " + listed(top.map(p => low(p.row.title))) + "." : "Du har ikke bygd noe oppå ennå.") + (st.left < -.5 ? ` Staten mangler ${nf(-st.left)} milliarder kroner i året.` : "") + (top.length && holes.length ? ` Samtidig er det hull i ${holes.length} behov.` : ""))));
    }

    // ---- choosing ---------------------------------------------------------------------------------------------------------------------------------------------
    const blocked = ids => { const why = M.stops(plan, ids, term, a, luck); return !why ? "" : why.after ? "Krever at «" + project(why.after).row.title + "» er i gang fra før" : why.lacks === "people" ? "Ikke nok folk i denne perioden" : "Ikke nok penger i denne perioden"; };
    const start = id => { plan = plan[id] === undefined ? { ...plan, [id]: term } : M.without(plan, id); refresh(); };
    function starter(p) {
      const from = plan[p.id], why = from === undefined && term < TERMS ? blocked([p.id]) : "";
      return button("p-" + p.id, [from < term ? "I gang siden " + YEARS[from] : from === term ? "Angre" : from > term ? `Planlagt i ${YEARS[from]}. Fjern` : why || (p.sort === "Lov" ? "Endre loven" : "Sett i gang"), el("span", { class: "o-sr" }, ": " + p.row.title)], () => start(p.id), { "aria-pressed": String(from === term), disabled: from < term || why || term === TERMS ? "" : null });
    }
    const against = p => el("p", { class: "soft" }, "Imot: " + p.row.against, p.row.links.length ? [" Bakgrunn: ", sources(p.row.links)] : null, p.row.laws.map(l => [" ", place(l), "."]));
    const place = l => l.section_id ? link("section/" + enc(l.section_id), l.title) : outside(l.url, l.title);
    function card(p, level = "h4") {
      const costs = [of(p, "units") ? `${nf(of(p, "units") * 1000)} boenheter, ${nf(of(p, "units") * (S[term].unit + of(p, "extra")))} mrd. kr til sammen` : "", of(p, "once") ? nf(of(p, "once"), 1) + " mrd. kr å sette i gang" : "", of(p, "year") ? nf(of(p, "year"), 1) + " mrd. kr i året" : "", of(p, "people") ? nf(of(p, "people") * 1000) + " folk" + (p.homes ? " mens de settes opp" : "") : "", p.fills ? "folk og penger følger behovet" : "virker fullt etter " + nf((of(p, "wait") + (of(p, "ramp") || 1)) * 4) + " år"].filter(Boolean);
      const does = p.does().map(([what, on, key]) => what === "lack" ? `${need(on).title}: ${folk(v(key))} færre ${need(on).lacks || "mangler det"}` : what === "supply" ? need(on).supply && `${need(on).title}: ${nf(v(key))} prosentpoeng mer ${need(on).supply}` : what === "less" ? `${need(on).title}: ${nf(v(key) * 1000)} færre nye folk trengs hver periode` : `${nf(v(key))} prosent billigere drift av «${project(on).row.title}»`);
      if (of(p, "eases")) does.push(`Omsorg: ${nf(of(p, "eases") * of(p, "units"))} færre årsverk når alle står klare`);
      if (of(p, "save")) does.push(`Huset blir ${nf(of(p, "save"))} prosent billigere`);
      if (of(p, "grow")) does.push(`Verdiene vokser ${nf(of(p, "grow"), 2)} prosentpoeng mer i året`);
      return el("li", { class: plan[p.id] <= term ? "on" : null }, el(level, {}, p.row.title), p.sort || p.research ? el("p", { class: "soft" }, [p.sort, p.research ? "kan slå feil" : ""].filter(Boolean).join(" · ")) : null, el("p", {}, p.row.text), does.filter(Boolean).map(x => el("p", {}, x)), el("p", { class: "soft" }, capital(costs.join(" · "))), against(p), starter(p));
    }
    const lever = (id, more) => { const p = project(id); return el("li", { class: plan[id] <= term ? "on" : null }, el("h4", {}, p.row.title), el("p", {}, p.row.text), el("p", {}, more), against(p), starter(p)); };
    // One assumption that matters right here, to change where it is used. The same field stands among the assumptions.
    function near(key, before, after, step) {
      const input = el("input", { type: "number", step: String(step), id: "fl-n-" + key, "data-key": "n-" + key, value: String(a[key]) });
      input.addEventListener("change", () => { change(key, input.value); input.value = a[key]; });
      return el("label", { for: input.id, title: capital(values[key].what) }, before, input, " " + after + (key in changed ? " (endret av deg)" : ""));
    }
    function homes() {
      const st = S[term], end = S[TERMS], most = Math.max(...S.map(x => x.unit));
      const step = ([who, ids], i) => {
        const [home, food] = ids.map(project), rest = ids.filter(x => plan[x] === undefined), done = !rest.length, undo = done && ids.every(x => plan[x] === term), early = i && TOGETHER[i - 1][1].some(x => !(plan[x] < term)), why = done ? "" : term === TERMS ? "Spillet er ferdig" : early ? "Etter trinnet før" : blocked(rest);
        return el("li", { class: done ? "on" : null }, el("h4", {}, who), el("p", {}, `${nf(of(home, "units") * 1000)} boenheter. ${folk(of(home, "lack_home"))} færre uten et godt hjem.`), el("p", {}, `${folk(of(food, "lack_food"))} færre uten nok mat.`),
          button("t-" + i, [undo ? "Angre" : done ? "Valgt" : why || "Garanter dette", el("span", { class: "o-sr" }, ": " + who)], () => { plan = undo ? ids.reduce((left, x) => M.without(left, x), plan) : { ...plan, ...Object.fromEntries(rest.map(x => [x, term])) }; refresh(); }, { disabled: why || done && !undo ? "" : null }));
      };
      const bar = (n, cls) => { const b = el("i", { class: cls }); b.style.width = n / most * 96 + "%"; return b; }, wasOpen = [...part.homes.querySelectorAll("details[open]")].map(d => d.id), details = (id, words, ...kids) => { const d = el("details", { id }, el("summary", { "data-key": id }, words), kids); d.open = wasOpen.includes(id); return d; };
      // Each button takes the lowest, the middle or the highest the assumption says it can be.
      const trend = (words, end) => button("trend-" + end, words, () => { for (const k of ["pod_trend", "trend_years", "food_trend"]) { const { [k]: gone, ...rest } = changed, x = values[k][end]; changed = x === given[k] ? rest : { ...rest, [k]: x }; } refresh(true); });
      fill(part.homes, el("h3", {}, "Bolig og mat sammen"), ai(), el("p", {}, "En smart boenhet og gratis basismat, garantert. Begynn med noen få, og utvid når det virker."), el("ol", { class: "fl-cards fl-three" }, TOGETHER.map(step)),
        el("h3", {}, "To ting avgjør hvor fort det går"), el("ul", { class: "fl-cards fl-pair" }, lever("pod_rules", `Prisen på huset faller da med hele trenden, og ikke bare ${nf(v("pod_slow"))} prosent av den. Søknad og fundament blir ${nf(v("pod_rules.easier"))} prosent billigere.`), lever("plots", `Uten dette får bare ${nf(v("pod_plots"))} prosent av boenhetene i trinn to og tre plass.`)),
        lovlab ? [ai("Forslag fra KI", lovlab), el("p", {}, link("lab/sak/" + enc(lovlab.case), "Se hele saken i Lovlab: " + lovlab.title))] : null,
        laws.length ? details("fl-lover", "Se paragrafene som må endres (" + laws.length + ")", laws.map(r => el("section", { class: "fl-law" }, el("h4", {}, place(r.laws[0])), el("p", {}, kind("Lovens egne ord", "ok")), el("blockquote", {}, r.laws[0].quote), ai("Forslag fra KI", r), el("p", {}, r.text), el("p", {}, "Ny ordlyd kan være:"), el("blockquote", { class: "fl-new" }, r.proposed), el("p", {}, el("strong", {}, "For: "), r.gains), el("p", {}, el("strong", {}, "Imot: "), r.against), r.laws[0].section_id ? el("p", {}, link("lab/" + enc(r.laws[0].section_id), "Prøv en endring i Lovlab")) : null))) : null,
        el("h3", {}, "Småsamfunn der folk bor, lærer og lager ting"), el("ul", { class: "fl-cards fl-one" }, lever("village", "Gjelder boenheter som bestilles samtidig med dette, eller senere.")),
        el("div", { class: "fl-near" }, near("v_share", "", "prosent av nye boenheter kommer i småsamfunn", 10), near("v_homes", "", "boliger i hvert", 5), near("village.eases", "", "færre årsverk i omsorgen per 1000 boenheter", 1), near("village.learns", "", "færre årsverk i skolen per 1000 boenheter", 1)),
        plan.village === undefined ? null : el("p", {}, end.villages ? [worked(), ` Med planen din står det ${nf(end.villages * 1000)} småsamfunn i ${end.year}, med ${nf(end.inVillages * 1000)} boenheter. De deler verksteder i bygg som finnes. Det koster rundt ${nf(end.shared * 1000, 1)} millioner kroner i året.`] : "Ingen boenheter er bestilt etter dette valget ennå."),
        el("p", { class: "soft" }, "De to siste starter på null, for vi fant ingen som har målt en slik virkning. Åtte av ti ", outside(project("village").row.links[0].url, "studier av bofellesskap"), " fant en sammenheng med bedre helse eller livskvalitet, men forskerne sier at kvaliteten på studiene er lav. To regler gjelder alltid i spillet: Ingen må bo i et småsamfunn for å få hjem, mat og hjelp. Naboer kan hjelpe, men kommunen har fortsatt plikten."),
        details("fl-maal", "Slik kan spillet lære av virkeligheten. Planlagt, ingenting er målt ennå", el("p", {}, "Når de første småsamfunnene står, kan målinger derfra vise om spillet tok feil. Tallet i midten er det KI antar i dag. Det skal stå uendret ved siden av det som blir målt."), ai("Skrevet av KI"),
          el("div", { class: "datatable" }, el("table", { class: "rows plain" }, el("thead", {}, el("tr", {}, ["Hva", "KI antar", "Målt"].map(h => el("th", { scope: "col" }, h)))), el("tbody", {}, TO_MEASURE.map(k => { const one = values[k], at = k.includes(".") ? project(k.split(".")[0]).row.title : null; return el("tr", {}, el("th", { scope: "row" }, one.what, at ? el("div", { class: "soft" }, at) : null), el("td", { "data-head": "KI antar" }, nf(one.value, 2) + " " + one.unit), el("td", { "data-head": "Målt" }, "Ikke ennå")); })))),
          el("p", { class: "soft" }, by("Forslag fra KI", rows), " Bare samlede tall for minst 20 småsamfunn og rundt 1000 personer tas inn, høyst fire ganger i året. Tall for ett småsamfunn kan røpe hvem som bor der. Et menneske må godkjenne før et tall i spillet blir endret.")),
        el("h3", {}, "Prisen følger en trend"), el("p", {}, "Strategien bør bygge på hva dette koster om 5 til 10 år, og ikke på prisen i dag. Endre trenden og se hva som skjer."),
        el("div", { class: "sim-row" }, trend("Prisen stiger", "low"), trend("Midt på treet", "value"), trend("Prisen faller fort", "high")),
        el("div", { class: "fl-near" }, near("pod_trend", "Huset blir ", "prosent billigere i året", 1), near("food_trend", "Å lage og dele ut maten blir ", "prosent billigere i året", 1), near("trend_years", "Det varer i ", "år", 1)), el("p", {}, worked(), " Priser i dagens kroner."),
        el("table", { class: "rows plain fl-price" }, el("caption", { class: "o-sr" }, "Pris på boenhet og mat"), el("thead", {}, el("tr", {}, ["År", "Boenhet", "Huset, og så fundament og tilkobling", "Mat per døgn"].map(h => el("th", { scope: "col" }, h)))), el("tbody", {}, S.map(x => el("tr", {}, el("th", { scope: "row" }, x === st ? el("strong", {}, x.year) : x.year), el("td", {}, nf(x.unit, 2) + " mill."), el("td", {}, bar(x.house, "fl-b1"), bar(x.ground, "fl-b2"), el("span", { class: "o-sr" }, `${nf(x.house, 2)} og ${nf(x.ground, 2)} millioner kroner`)), el("td", {}, nf(x.food, 1) + " kr"))))),
        el("p", { class: "soft" }, "Prisen gjelder et norsk modulhus på 35 kvadratmeter uten tomt, for vi fant ikke noe tall på tomten. Huset blir bare billigere når noen bestiller mange like, så prisen står stille til det første trinnet er i gang. Familier med barn trenger mer plass. KI-hjelperen i huset får ingen virkning på helse eller skole i spillet, for det har vi ingen kilde til."));
    }
    function turn() {
      const st = S[term], end = term === TERMS;
      fill(part.turn, el("h2", {}, end ? st.year + ": spillet er ferdig" : `Perioden ${st.year} til ${YEARS[term + 1]}: Hva setter du i gang?`), el("p", {}, end ? "Trykk på et år øverst for å gå tilbake og velge noe annet." : "Du har begrenset med penger og folk. Begge lagene bruker av de samme pengene."), end ? null : el("p", {}, worked()),
        end ? null : el("dl", { class: "fl-pots" }, [[nf(st.free) + " mrd. kr", st.left < st.stepLeft ? "igjen i året. Staten har ikke mer å bruke" : "i året igjen å øke med i denne perioden"], [nf(Math.round(st.peopleLeft) * 1000), "nye folk igjen til gulvet i denne perioden"], [nf(Math.round(st.topPeople) * 1000), "arbeider i resten av økonomien"]].map(([n, words]) => el("div", {}, el("dt", {}, words), el("dd", {}, n)))));
    }
    function course() {
      const head = () => el("thead", {}, el("tr", {}, el("td"), YEARS.map(y => el("th", { scope: "col" }, y)))), line = (title, cell) => el("tr", {}, el("th", { scope: "row" }, title), S.map((x, i) => i > term ? el("td", {}) : cell(x)));
      const table = (words, lines) => el("div", { class: "fl-scroll", tabindex: "0", role: "region", "aria-label": words }, el("table", { class: "rows plain fl-course" }, el("caption", { class: "o-sr" }, words), head(), el("tbody", {}, lines)));
      fill(part.course, el("h2", {}, "Slik gikk det"), el("p", {}, worked(), " Hvert behov står for seg."), el("h3", {}, "Gulvet: Er behovet sikret?"), table("Gulvet, behov for behov", NEEDS.map(n => line(n.title, x => { const o = x.needs[n.id]; return el("td", { class: !o.known ? "" : !o.ok ? "fl-no" : o.half ? "" : "fl-yes" }, !o.known ? "Vet ikke" : !o.ok ? "Nei" : o.half ? "Nok folk" : "Ja"); }))),
        el("h3", {}, "Økonomien oppå"), table("Økonomien oppå", [line("Verdier per innbygger, 100 ved starten", x => el("td", {}, nf(x.each))), line("Penger staten har igjen, mrd. kr i året", x => el("td", {}, nf(x.left))), line("Folk utenfor gulvet, tusen", x => el("td", {}, nf(x.topPeople)))]));
    }
    function choices() {
      const free = term < TERMS;
      fill(part.floor, el("h3", {}, "Tett gulvet, ett prosjekt om gangen"), ai(), el("ul", { class: "fl-cards" }, PROJECTS.filter(p => p.layer === "floor" && !APART.includes(p.id)).map(x => card(x))));
      fill(part.top, el("h2", {}, "Bygg oppå"), ai(), el("p", {}, "Dette gjør landet rikere eller livet bedre, men det tetter ingen hull. Voksende bedrifter gir likevel penger som gulvet kan bruke senere."), el("ul", { class: "fl-cards" }, PROJECTS.filter(p => p.layer === "top").map(x => card(x, "h3"))));
      for (const k of ["homes", "floor", "top"]) part[k].hidden = !free;
      fill(next, free ? `Gå fire år fram, til ${YEARS[term + 1]}` : "Spill en gang til fra " + YEARS[0]);
    }
    const next = button("next", "", () => { if (term === TERMS) term = 0; else term++; refresh(); part.scene.scrollIntoView(); });
    next.className = "primary";

    // ---- the assumptions, every one to see and change ---------------------------------------------------------------------------------------------------------
    function change(key, words) {
      const n = words === "" ? NaN : Number(words), { [key]: old, ...rest } = changed, ok = Number.isFinite(n) && M.usable({ ...rest, [key]: n });
      if (ok) { changed = ok; refresh(true); told.textContent = capital(values[key].what) + ": " + n.toLocaleString("nb-NO", { maximumFractionDigits: 4 }) + (key in changed ? ". KI foreslo " + given[key].toLocaleString("nb-NO", { maximumFractionDigits: 4 }) + "." : ", som KI foreslo.") + " Alt er regnet ut på nytt."; } else told.textContent = "Modellen kan ikke regne med det tallet. Det gamle står.";
      return Boolean(ok);
    }
    const inputs = new Map();
    function fields() {
      const all = Object.keys(values).length, resting = (...k) => Object.values(values).filter(x => k.includes(x.rests_on)).length;
      const field = x => {
        const id = "fl-a-" + x.key, input = el("input", { type: "number", step: "any", id, value: String(a[x.key]), "aria-describedby": id + "-r" });
        input.addEventListener("change", () => { change(x.key, input.value); input.value = a[x.key]; }); inputs.set(x.key, input);
        return el("li", {}, el("label", { for: id }, capital(x.what) + ", " + x.unit), input, el("span", { class: "soft", id: id + "-r" }, RESTS_ON[x.rests_on]), x.how || x.links ? el("p", { class: "soft" }, x.how || "", x.links ? [" ", sources(x.links)] : null) : null);
      };
      fill(part.fields, el("details", { class: "servicegroup", id: "fl-antakelser" }, el("summary", {}, `Se og endre antakelsene (${all})`),
        el("p", {}, `${resting("source", "reckoned")} av tallene er satt eller regnet ut etter en kilde, og ${resting("choice")} er valg i spillet. ${resting("judgement")} er skjønn: KI har foreslått dem uten en kilde for tallet. De fleste av dem sier hva et prosjekt koster og hva det virker. Ingen har validert noen av dem. Endrer du et tall, blir alt på siden regnet ut på nytt.`), told,
        el("div", { class: "sim-row" }, button("reset", "Sett alle tilbake", () => { changed = {}; refresh(true); told.textContent = "Alle tallene er som KI foreslo."; })),
        [...groups, ...PROJECTS.filter(p => p.row.values.length).map(p => p.row)].map(r => el("details", { class: "sim-assumed", id: "fl-g-" + r.key }, el("summary", {}, r.title), ai("Antakelse foreslått av KI", r), el("p", {}, r.text), el("ul", { class: "sim-fields" }, r.values.map(field))))));
    }

    // The short copy takes these lines and no others: what KI has read, with who read it and when in the same line as the text (issue #976).
    const inShort = () => ["## Dette vet vi i dag", `Vi har målte tall for ${measured.length} av ${NEEDS.length} behov. De står på siden, med kilder.`,
      ...NEEDS.map(n => `${n.title}: KI leser loven slik (${kiMade(n.row)}. Ikke validert): ${n.guarantee.replace(/\.?$/, ".")} Ansvar: ${n.responsible.replace(/\.?$/, ".")}`)].join("\n");
    // ---- what is measured, and what the law says ------------------------------------------------------------------------------------------------------------------
    const facts = () => [el("h2", {}, "Dette vet vi i dag"), el("p", {}, kind("Fra kilden", "ok"), ` Målte tall og lovens egne ord i anførselstegn. Vi har målte tall for ${measured.length} av ${NEEDS.length} behov. Hva loven betyr og hvem som har ansvaret, er lest ut av loven av KI.`, kiBeside(...NEEDS.map(n => n.row))),
      el("div", { class: "datatable" }, el("table", { class: "rows plain" }, el("thead", {}, el("tr", {}, ["Behov", "Målt", "Det loven sier", "Ansvar"].map(h => el("th", { scope: "col" }, h)))), el("tbody", {}, NEEDS.map(n => el("tr", {}, el("th", { scope: "row" }, n.title),
        el("td", { "data-head": "Målt" }, n.row.known.length ? n.row.known.map(k => el("div", {}, k.text + " ", sources(k.links))) : "Vi fant ikke noe tall."), el("td", { "data-head": "Det loven sier" }, el("div", {}, by("KI leser loven slik", [n.row]), " " + n.guarantee), n.row.laws.map(l => el("div", {}, "«" + l.quote + "» (", place(l), ")"))), el("td", { "data-head": "Ansvar" }, capital(n.responsible), el("div", {}, by("Lest av KI", [n.row]))))))))];

    function refresh(numbers) {
      a = { ...given, ...changed }; S = M.play(plan, a, luck);
      const key = document.activeElement && document.activeElement.dataset && document.activeElement.dataset.key;
      scene(); detail(); sums(); turn(); homes(); choices(); course(); save();
      if (numbers) for (const [k, input] of inputs) input.value = a[k];
      if (key) { const back = [...document.querySelectorAll("[data-key]")].find(x => x.dataset.key === key); if (back) back.focus({ preventScroll: true }); }
    }
    return { node(parts) {
      const bad = restore(parts); a = { ...given, ...changed }; fields();
      part.top.className = "fl-top"; part.homes.className = "fl-homes"; part.scene.className = "fl-scene";
      const lucky = el("fieldset", {}, el("legend", {}, "Forskning kan slå feil. Hva skal skje i ditt spill?"), [["Forskningen lykkes", true], ["Forskningen gir ingenting", false]].map(([words, yes], i) => { const at = el("input", { type: "radio", name: "fl-luck", id: "fl-luck-" + i }); at.checked = luck === yes; at.addEventListener("change", () => { luck = yes; refresh(); }); return el("label", { for: at.id }, at, " " + words); }));
      const ready = el("div", { class: "sim-row" }, plans.map(r => button("plan-" + r.key, r.title, () => { plan = M.planOf(r.shape.code) || {}; term = TERMS; fill(about, ...ai("", r).childNodes, " " + r.text + " Imot: " + r.against); refresh(); part.sum.scrollIntoView({ block: "center" }); })), button("plan-none", "Start på nytt", () => { plan = {}; term = 0; fill(about); refresh(); })), about = el("p", { role: "status" });
      const lead = `Du styrer Norge fram til ${YEARS[TERMS]}. Jobben din er å tette hullene i gulvet, slik at ingen mangler det grunnleggende. Økonomien bygges oppå, og teller for seg. Dette er et spill, og ikke en prognose.`;
      const page = el("div", { class: "sim fl" }, el("p", { class: "overline" }, "SIM Norge"), el("h1", { class: "small" }, "Gulvet først"), simLayers("gulvet"),
        el("p", { class: "lead", "data-short": lead + "\n" + inShort(), "data-short-end": "Spillet, planen din og antakelsene står på siden." }, lead), bad ? el("p", { class: "error" }, "Lenken inneholdt ikke en plan vi kan lese. Du starter på nytt.") : null,
        el("section", {}, part.fields), el("section", {}, el("h2", {}, "Hva står på spill?"), summary()), el("section", { id: "fl-spill" }, el("h2", {}, "Spill"), lucky, el("p", {}, "Prøv et eksempel fra KI, eller velg selv lenger ned."), ready, about, part.scene, part.detail, part.sum),
        el("section", {}, part.turn, part.homes, part.floor), part.top, el("div", { class: "fl-next" }, next), el("section", {}, part.course), el("section", {}, facts()), caveats(body));
      return page;
    }, start() { refresh(); } };
  }

  return { async open(parts) {
    const movedOn = pageWatch();
    const [body, cases] = await Promise.all([api("/simulator"), api("/lab-cases").catch(() => null)]);      // the page stands without the link to the case, whatever became of the request
    if (movedOn()) return;
    visit("SIM Norge: gulvet først");
    if (!(body.data.floor || []).length) return simPage.open();
    const page = draw(body, cases && cases.data.find(c => c.case === "ferdige-boenheter")), node = page.node(parts.filter(Boolean));
    show(trailBar(), node); page.start();
  } };
})();
// The two ways into SIM Norge, the floor first.
function simLayers(here) {
  return el("nav", { class: "fl-ways not-in-note", "aria-label": "Delene av SIM Norge" }, [["gulvet", "simnorge/gulvet", "Gulvet først", "Sikre det alle trenger"], ["landet", "simnorge", "Hele landet", "Budsjett, olje, klima og handel til 2060"]].map(([id, to, title, words]) => { const a = link(to, ""); a.append(el("strong", {}, title), el("span", {}, words)); if (id === here) a.setAttribute("aria-current", "page"); return a; }));
}
