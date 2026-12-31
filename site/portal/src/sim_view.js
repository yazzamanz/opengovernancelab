// ---- SIM Norge (the owner, 26 December 2026): run Norway to 2060, choice by choice. -------------------------------------------------
// All the reckoning is simModel's and all the figures are the build's (data/simulator.json). The page keeps four things apart in words: what a source says,
// what the model works out, what is assumed, and what an AI proposes. The reader's ways are kept in this browser alone, and a path is also the address.
const simPage = (() => {
  const { START, END, YEARS, TERMS, INCOME, SPENDING } = simModel, FUTURES = 100, KEPT = "sim.ways", CHANGED = "sim.assumptions", PLACED = "sim.events", MOST_PATHS = 4, LAST = YEARS;
  const nf = (n, d = 0) => Number(n.toFixed(d)).toLocaleString("nb-NO", { minimumFractionDigits: d, maximumFractionDigits: d }).replace("-", "−").replace(/^−(?=0([.,]0+)?$)/, "");
  const signed = (n, d = 0) => { const words = nf(n, d); return Number(n.toFixed(d)) > 0 ? "+" + words : words; };
  const capital = words => words.charAt(0).toUpperCase() + words.slice(1), clone = x => JSON.parse(JSON.stringify(x));
  const kind = (words, cls) => el("span", { class: "tag sim-kind" + (cls ? " " + cls : "") }, words), sourced = () => kind("Fra kilden", "ok");
  // What a single number rests on, as the data says it.
  const RESTS_ON = { source: "satt etter kilden", reckoned: "regnet ut fra kilder", today: "som i dag", choice: "et valg i spillet", judgement: "ingen kilde – skjønn" };
  const fill = (node, ...kids) => node.replaceChildren(...kids.flat(9).filter(k => k !== null && k !== undefined && k !== false && k !== ""));

  // ---- what the reader can choose: key, name, the value in words, what it does in the model ---------------------------------------------------------
  const yearly = (unit, d = 1) => v => nf(v, d) + " " + unit + " i året", none = f => v => v < .05 ? "ingenting" : f(v);
  // Milliards of kroner a year. Under half a milliard it is said in millions, so that a small amount never reads as 0 (issue #1351); nothing chosen is «ingenting».
  const kroner = v => !Number.isFinite(v) ? "" : v <= 0 ? "ingenting" : (v < .5 ? nf(v * 1000, v < .01 ? 1 : 0) + " mill. kr" : nf(v, 1) + " mrd. kr") + " i året";
  const CHOICES = {
    own: ["Norsk, åpen KI på egne maskiner", kroner, "KI som er laget åpent, drives i Norge og deles av sykehus, skoler, Nav og kommuner. Den gjør verktøyene under bedre. Den tar tid å bygge, og i noen framtider gir den ingenting."],
    open: ["Åpen kildekode og felles systemer", none(yearly("% flyttet", 0)), "Det offentlige går fra kjøpte lisenser til systemer de deler. Det koster penger først. I noen framtider blir det dyrere enn i dag."],
    health: ["KI og automatisering på sykehusene", yearly("% av arbeidet"), "Så mye arbeid blir frigjort hvert år. Det skjer bare der arbeidet legges om."],
    tech: ["Digitale hjelpemidler i eldreomsorgen", yearly("% av arbeidet"), "Så mye arbeid blir frigjort hvert år. Kjente verktøy rekker et stykke. Resten krever verktøy som ikke finnes ennå."],
    robot: ["Roboter i omsorgen", none(v => nf(v, 1) + " på en skala til 1,5"), "Roboter som løfter, henter og flytter. De gir noen flere hender, men bare opp til et tak, og de tar ikke over omsorgen."],
    school: ["KI som støtte i skolen", none(v => nf(v, 1) + " på en skala til 2"), "Virker først ti år senere, når elevene er i jobb. I noen framtider lærer elevene mindre."],
    office: ["KI på offentlige kontorer og i Nav", none(yearly("% av kontorarbeidet", 2)), "Noe av pengene blir borte fra budsjettet. Resten blir til bedre tjenester."],
    auto: ["Roboter i industri, landbruk og bygg", kroner, "Støtte til bedrifter som automatiserer. Løfter verdien av hver arbeidstime litt, hvert år."],
    tax: ["Skatter", v => Math.abs(v) < .05 ? "som i dag" : signed(v, 1) + " % av økonomien", "Høyere eller lavere skatt enn i dag. Høyere skatt gjør at folk jobber litt mindre."],
    pension: ["Senere pensjon", v => v < .05 ? "som i dag" : "+" + nf(v, 1) + " år", "Folk over 60 står lenger i jobb."],
    oil: ["Olje og gass", v => v < .05 ? "ingen nye felt" : v < .95 ? "mindre leting" : v < 1.05 ? "som ventet" : v < 1.95 ? "mer leting" : "lete etter alt", "Leting og nye felt. Det tar mange år før et nytt felt gir olje."],
    catch: ["Fiske etter torsk og sild", v => nf(v * 100) + " % av rådet", "Målt mot det forskerne anbefaler. Kvotene for de første årene er alt satt."],
    climate: ["Kutt i utslipp", yearly("%"), "Gjelder utslipp utenom olje, gass og jordbruk. Kutt utover dagens fart koster penger hvert år etterpå, og hvert nytt kutt koster mer enn det forrige. De krever også mer kraft."],
    power: ["Ny kraft", yearly("TWh"), "Vind, vann og sol, og naturen det tar. På land koster den omtrent det den kan selges for. Bygges det mer enn landet har plass til, må resten bli havvind, og den må staten betale for."],
    farm: ["Mat fra norske gårder", v => signed(v, 2) + " % i året", "Betales med støtte, og jorda setter en grense."],
    protect: ["Mer sikring mot flom og skred", kroner, "Kommer i tillegg til det som gjøres i dag."],
    migration: ["Netto innvandring", v => nf(v * 100) + " % av SSBs hovedbane", "De som kommer, trenger bolig og tjenester, og færre av dem er i jobb de første årene."],
    industry: ["Ny industri som bruker mye kraft", yearly("TWh"), "Fabrikker og datasentre. Mer verdi, men mindre kraft til overs."],
    fish: ["Oppdrett av fisk", v => signed(v, 1) + " % i året", "Mer å selge, og mer press på fjordene."],
    tollFood: ["Ekstra toll på mat", v => nf(v) + " %", "Hjelper gårdene litt og gjør maten dyrere. De som kjøper fisken vår, kan svare med egen toll."],
    tollGoods: ["Ekstra toll på biler, klær og ferdige varer", v => nf(v) + " %", "Gir staten penger og gjør varene dyrere. Modellen regner med at andre land svarer med det samme."],
    tollInput: ["Ekstra toll på maskiner og materialer", v => nf(v) + " %", "Gir mest penger og skader norsk industri mest."],
    aid: ["Bistand og samarbeid med andre land", v => nf(v * 100) + " % av i dag", "Modellen vet hva bistanden koster. Hva den gjør for folk i andre land, er ikke med."],
  };
  const GROUPS = [["KI, programvare og roboter", ["own", "open", "health", "tech", "robot", "school", "office", "auto"]], ["Statens ressurser", ["tax", "pension", "oil", "catch"]], ["Miljøet", ["climate", "power"]], ["Det alle trenger", ["farm", "protect", "migration"]], ["Det vi lever av", ["industry", "fish"]], ["Handel og samarbeid", ["tollFood", "tollGoods", "tollInput", "aid"]]];
  const OUTSIDE = [["oilPrice", "Oljepris", 30, 120, 5, v => nf(v) + " dollar fatet"], ["ret", "Avkastning i oljefondet, etter prisstigning", 0, 6, .5, v => nf(v, 1) + " % i året"], ["growth", "Vekst i verdien av hver arbeidstime", 0, 2.5, .1, v => nf(v, 1) + " % i året"],
    ["ai", "Hvor mye KI leverer", 0, 1, .1, v => v < .05 ? "ingenting" : v < .3 ? "lite" : v < .75 ? "noe" : "mye"], ["trade", "Ekstra toll andre legger på våre varer", 0, 30, 1, v => nf(v) + " %"], ["heat", "Utslipp i verden", 0, 2, .25, v => v < .5 ? "lave" : v < 1.5 ? "middels" : "høye"], ["births", "Fødsler", .7, 1.3, .05, v => nf(v * 100) + " % av SSBs hovedbane"]];
  const WORLDS = [["Som ventet", null], ["KI leverer ingenting", "ai_none"], ["KI leverer mye", "ai_much"], ["Lav oljepris", "oil_low"], ["Handelskrig", "trade_war"], ["Varmere verden", "warmer"]];   // how far each moves the world is an assumption: simModel.WORLDS

  // ---- what if: what each event is shown by, and how big it can be ---------------------------------------------------------------------------------
  const SHOWN_BY = { robots: ["share", "freed", "gap", "room", "fundpp"], office: ["freed", "dig", "gap", "room"], energy: ["bal", "fundpp", "gap", "room"], medicine: ["share", "pop", "gap", "room"], school: ["gdpc", "room", "gap"], prices: ["room", "interest", "gdpc", "gap"] };
  const SIZE = v => v < 1 ? nf(v * 100) + " % av det KI antar" : v > 1 ? nf(v, 2) + " ganger det KI antar" : "som KI antar";

  // ---- what a path is measured by: title, unit, the value in words, whether zero belongs on the scale ------------------------------------------------
  const MEASURES = {
    share: ["Arbeid i helse og omsorg", "prosent av alt arbeid i Norge", a => a.share, 1], gap: ["Det som mangler i statsbudsjettet", "prosent av økonomien på fastlandet, når 3 prosent av fondet er brukt. Under null er penger til overs", a => a.gap, 1, true],
    fundpp: ["Oljefondet per innbygger", "millioner kroner", a => a.fundpp, 1], room: ["Verdier igjen etter skatt", "tusen kroner per innbygger, til folk og bedrifter", a => a.room, 0], gdpc: ["Verdi skapt per innbygger", "tusen kroner i året på fastlandet", a => a.gdpc, 0],
    cutEm: ["Utslippskutt siden 1990", "prosent", a => a.cutEm, 0], bal: ["Kraft til overs", "TWh i et vanlig år. Under null må landet kjøpe", a => a.bal, 0, true], dry: ["Kraft til overs i et tørt år", "TWh. Under null må landet kjøpe", a => a.dry, 0, true],
    food: ["Mat vi lager selv", "prosent av maten vi spiser, målt i energi", a => a.food, 0], freed: ["Arbeid som maskiner tar", "tusen årsverk i helse, omsorg og på kontorer", a => a.freed, 0], interest: ["Ekstra renter på lånene til folk", "milliarder kroner i året", a => a.interest, 0, true], dig: ["Regningen for IT i det offentlige", "milliarder kroner i året", a => a.dig, 0],
    cod: ["Torsk som kan gyte i Barentshavet", "tusen tonn", a => a.cod, 0, true], her: ["Sild som kan gyte i Norskehavet", "tusen tonn", a => a.her, 0, true], dmg: ["Skader fra vær", "milliarder kroner i året som forsikring dekker", a => a.dmg, 1],
    trade: ["Varer solgt minus varer kjøpt", "milliarder kroner i året", a => a.trade, 0, true], sellO: ["Varer solgt til andre land, uten olje og gass", "milliarder kroner i året", a => a.sellO, 0], oil: ["Olje og gass", "millioner Sm³ i året", a => a.oil, 0], per80: ["Folk mellom 20 og 66 for hver på 80 år og eldre", "personer", a => a.per80, 1], pop: ["Innbyggere", "millioner", a => a.pop / 1e6, 2],
  };
  const said = (key, a) => nf(MEASURES[key][2](a), MEASURES[key][3]);
  const GOALS = { needs: "Det alle trenger", resources: "Statens ressurser", environment: "Miljøet", value: "Skape verdier", trade: "Handel og samarbeid" };
  const VIEWS = [
    ["Ressursene våre", "Hva landet har av folk, penger, energi, mat, boliger, kunnskap og natur, hva vi bruker dem på, og hva som er igjen.", ["resources", "environment"], ["fundpp", "per80", "bal", "cod", "cutEm"], "boliger, kunnskap, jord og mineraler", "ressurser"],
    ["Helsen og tryggheten vår", "Hvordan folk har det, hvilke tjenester hver innbygger er garantert, om de faktisk får dem, og om det vi ikke kan være uten, som strøm og vann, tåler en krise.", ["needs"], ["share", "food", "dry", "room", "dmg"], "om folk får tjenestene loven lover, boliger, og svikt i vann, strøm og nett", "helse"],
    ["Evnen vår til å skape verdier", "Hva vi lever av i dag og i morgen, sammen med andre land, og hva som skal til for å holde løftene også for dem som kommer etter oss.", ["value", "trade"], ["gdpc", "sellO", "trade", "gap"], "nye bedrifter, salg av tjenester og det folk lærer", "verdier"]];

  function draw(body) {
    const data = body.data, given = Object.fromEntries(data.assumptions.flatMap(a => a.values.map(v => [v.key, v.value]))), figure = key => data.figures.find(f => f.key === key), byline = p => p.generated_by.model + " " + p.generated_by.version + ", " + day(p.written_on);
    // The model on the assumptions as they stand now. The reader can change every one, and then everything is worked out again.
    let assumed = {}, M, BASE, plans, players, course, now, ended;
    const made = changes => simModel.make({ ...data, assumptions: data.assumptions.map(a => ({ ...a, values: a.values.map(v => ({ ...v, value: changes[v.key] ?? v.value })) })) });
    const rule = () => nf(assumed.fund_return ?? given.fund_return, (assumed.fund_return ?? given.fund_return) % 1 ? 1 : 0);   // how much of the fund a year may take, percent
    function build(changes) {
      M = made(changes); assumed = changes; MEASURES.gap[1] = `prosent av økonomien på fastlandet, når ${rule()} prosent av fondet er brukt. Under null er penger til overs`; BASE = { id: "base", name: "Dagens kurs", plan: M.base() }; course = M.run(BASE.plan, M.WORLD, 0); now = course[0]; ended = course[LAST];
      plans = (data.plans || []).map(p => ({ ...p, plan: M.planOf(p.code) })).filter(p => p.plan && p.generated_by && p.review_status === "unreviewed");
      players = plans.filter(p => p.about === "player").map(p => ({ id: p.id, name: p.title, plan: p.plan, row: p }));
    }
    // Changes the model can work with: known names, numbers, and an answer that is a number in every year. Anything else is left out.
    function usable(changes) {
      const known = Object.fromEntries(Object.entries(changes || {}).filter(([k, v]) => Object.hasOwn(given, k) && Number.isFinite(v) && v !== given[k]));
      try { const m = made(known); return m.run(m.base(), m.WORLD, 1).concat(...Object.values(m.worlds).map(w => m.run(m.base(), w, 1))).every(a => Object.entries(a).every(([k, v]) => typeof v === "object" || Number.isFinite(v))) && Object.values(m.LEVERS).every(L => L.min < L.max && L.most > 0) ? known : null; } catch (error) { return null; }
    }
    build({});
    // Every result says that it rests on guesses nobody has validated, and leads to them.
    const worked = () => {
      const to = link("simnorge", "Bygger på KI-antakelser, ikke validert" + (Object.keys(assumed).length ? ", noen endret av deg" : ""));
      to.addEventListener("click", e => { e.preventDefault(); toAssumptions(); });
      return [kind("Regnet ut av modellen"), " ", to, "."];
    };
    const toAssumptions = id => { const all = document.getElementById("sim-antakelser"), one = id && document.getElementById("sim-a-" + id), held = one || all; all.open = true; held.open = true; held.scrollIntoView(); held.querySelector("summary").focus({ preventScroll: true }); };
    const st = { mine: [{ id: "mine-1", name: "Din vei", plan: M.base(), from: null }], now: 0, term: 0, year: START, seed: 0, world: { ...M.WORLD }, preset: null, metric: "share", rival: "", open: new Set([0]), event: null, settings: {} };
    const eventRows = Object.keys(SHOWN_BY).flatMap(k => (data.events || []).filter(e => e.event === k && e.generated_by && e.review_status === "unreviewed")), placed = () => eventRows.filter(e => st.world.events[e.event]).sort((a, b) => st.world.events[a.event].year - st.world.events[b.event].year);
    const mine = () => st.mine[st.now], untouched = p => p.id !== "base" && M.codeOf(p.plan) === "n1:", rival = () => players.find(p => p.id === st.rival);

    // every path in every future, worked out once for each plan and world
    const held = new Map();
    function result(plan, world = st.world) {
      const key = M.codeOf(plan) + JSON.stringify(world);
      if (!held.has(key)) { if (held.size > 40) held.clear(); held.set(key, { mid: M.run(plan, world, 0), many: null }); }
      return held.get(key);
    }
    function futures(plan) {
      const r = result(plan);
      if (!r.many) { r.many = Array.from({ length: FUTURES }, (_, i) => M.run(plan, st.world, i + 1)); const each = r.many.map(M.goals); r.goals = Object.fromEntries(Object.keys(GOALS).map(k => [k, each.reduce((sum, g) => sum + g[k], 0) / FUTURES])); }
      return r;
    }
    const shown = () => st.seed ? M.run(mine().plan, st.world, st.seed) : result(mine().plan).mid;

    // ---- the reader's ways: kept here, and in the address ---------------------------------------------------------------------------------------
    function save() {
      keep.set(KEPT, JSON.stringify(st.mine.map(p => ({ name: p.name, code: M.codeOf(p.plan), from: p.from }))));
      const other = Object.entries(assumed).map(([k, v]) => k + "=" + v).join(",");
      keep.set(CHANGED, other);
      const events = M.eventsCode(st.world.events);
      keep.set(PLACED, events);
      if (/^#simnorge(\/|$)/.test(location.hash)) history.replaceState(null, "", "#simnorge" + (untouched(mine()) && !other && !events ? "" : "/" + M.codeOf(mine().plan)) + (other ? "/a:" + other : "") + (events ? "/e:" + events : ""));
    }
    const changesOf = said => Object.fromEntries(String(said || "").split(",").filter(Boolean).map(x => x.split("=")).map(([k, v]) => [k, Number(v)]));
    // A link says all that its way rests on: without changed assumptions in it, the way is shown on those AI proposed.
    function restore(code, more) {
      const of = mark => ((more || []).find(x => x.startsWith(mark)) || "").slice(mark.length);
      const changes = usable(changesOf(code ? of("a:") : keep.get(CHANGED)));
      if (changes) build(changes);
      st.world = { ...M.WORLD, events: M.eventsOf(code ? of("e:") : keep.get(PLACED)) || {} }; st.mine[0].plan = M.base();
      try { const old = JSON.parse(keep.get(KEPT) || "[]").map((p, i) => ({ id: "mine-" + (i + 1), name: String(p.name).slice(0, 60), plan: M.planOf(p.code), from: TERMS.includes(p.from) ? p.from : null })).filter(p => p.plan).slice(0, MOST_PATHS); if (old.length) st.mine = old; } catch (error) { /* nothing kept that can be read */ }
      const asked = code ? M.planOf(code) : null;
      if (!asked) return Boolean(code);
      const same = st.mine.findIndex(p => M.codeOf(p.plan) === M.codeOf(asked));
      if (same >= 0) st.now = same; else if (st.mine.length === 1 && untouched(st.mine[0])) st.mine[0].plan = asked; else add("Vei fra lenken", asked, null);
      return false;
    }
    let count = 0;
    function add(name, plan, from) {
      if (st.mine.length >= MOST_PATHS) st.mine.splice(st.now === 0 ? 1 : 0, 1);
      st.mine.push({ id: "new-" + ++count, name, plan: clone(plan), from }); st.now = st.mine.length - 1;
    }

    const focusPlay = () => { part.play.scrollIntoView(); part.play.focus({ preventScroll: true }); };
    const toPlay = words => { const a = link("simnorge", words); a.addEventListener("click", e => { e.preventDefault(); focusPlay(); }); return a; };

    // ---- the parts of the page -------------------------------------------------------------------------------------------------------------------
    const part = {}, box = (name, attrs) => part[name] = el("div", attrs || {}), status = el("p", { class: "soft", role: "status" });
    const planStatus = el("p", { class: "soft", role: "status" });

    function summary() {
      const short = course.find((a, i) => i > 1 && a.gap > 0 && course.slice(i).every(b => b.gap > 0)), half = course.find(a => a.oil < now.oil / 2), target = course[2050 - START];
      return [el("p", {}, worked(), " Slik går det i modellen hvis ingen velger noe nytt:"),
        el("ul", { class: "ready" },
          el("li", {}, el("strong", {}, "Helse og omsorg trenger flere hender. "), `Det går med ${said("share", ended)} prosent av alt arbeid i ${END}, mot ${said("share", now)} prosent i ${START}. For hver person på 80 år og eldre er det ${said("per80", ended)} i alderen 20 til 66, mot ${said("per80", now)} i ${START}.`),
          ended.gap > 0 ? el("li", {}, el("strong", {}, "Statsbudsjettet går ikke opp. "), `I ${END} mangler det ${said("gap", ended)} prosent av økonomien på fastlandet, når ${rule()} prosent av oljefondet er brukt.` + (short ? ` Fra ${short.y} mangler det penger hvert år.` : "")) : null,
          half ? el("li", {}, el("strong", {}, "Oljen og gassen minker. "), `I ${half.y} henter vi opp mindre enn halvparten av det modellen starter med i ${START}.`) : null,
          el("li", {}, el("strong", {}, "Utslippene faller for sakte. "), `I 2050 er de ${said("cutEm", target)} prosent lavere enn i 1990. Klimaloven sier 90 til 95 prosent. `, link("document/" + enc("law:2017-06-16-60"), "Les klimaloven")))];
    }
    // Every way to answer a question, with what the model says it does to the same four things
    function questions() {
      const by = new Map();
      for (const p of plans) if (p.about === "way") by.set(p.question, [...by.get(p.question) || [], p]);
      if (!by.size) return null;
      const tools = ["tech", "health", "office", "robot"], uses = p => p.plan.some((t, i) => tools.some(k => t[k] !== BASE.plan[i][k]));
      const COLUMNS = [["share", "Arbeid i helse og omsorg", "prosentpoeng"], ["gap", "Mangler i budsjettet", "prosentpoeng"], ["room", "Igjen etter skatt", "tusen kr per innbygger"], ["cutEm", "Utslippskutt", "prosentpoeng"]];
      const change = (key, after, before) => signed(MEASURES[key][2](after) - MEASURES[key][2](before), MEASURES[key][3]);
      const words = p => p.text.split(/(?=Mot: )/).map(w => { const m = /^(For|Mot): (.*)$/s.exec(w.trim()); return el("p", {}, m ? [el("strong", {}, m[1] + ": "), m[2]] : w); });
      const failing = p => { const dead = { ...M.WORLD, ...M.worlds.ai_none }; return change("gap", result(p.plan, dead).mid[LAST], result(BASE.plan, dead).mid[LAST]); };
      const line = p => { const a = result(p.plan, M.WORLD).mid[LAST]; return el("tr", {}, el("th", { scope: "row" }, p.title, el("div", { class: "sim-words" }, words(p), uses(p) ? el("p", {}, el("strong", {}, "Hvis KI ikke leverer: "), "budsjettet endrer seg med " + failing(p) + " prosentpoeng.") : null,
          p.links.length ? el("p", { class: "soft" }, "Kilder: ", p.links.map((l, i) => [i ? " · " : "", outside(l.url, l.words)])) : null, el("button", { type: "button", onclick: () => tryWay(p) }, "Prøv dette", el("span", { class: "o-sr" }, ": " + p.title)), " ", rules(p.plan, "Se hvilke regler det berører", p.title))),
        COLUMNS.map(([k, head, unit]) => el("td", { class: "num", "data-head": head + ", " + unit }, change(k, a, ended)))); };
      return [el("h2", {}, "Dette må Norge velge"), el("p", {}, kind("Forslag fra KI", "draft merke-ki"), notReviewed(), el("span", { class: "soft" }, " Alternativene er skrevet av KI (" + byline(plans[0]) + "). Du bestemmer.")),
        el("p", {}, worked(), " Tallene viser hvor mye hvert valg endrer " + END + ", mot dagens kurs."),
        [...by].map(([question, ways]) => el("section", { class: "sim-question" }, el("h3", {}, question), el("div", { class: "datatable" }, el("table", { class: "rows plain" }, el("caption", { class: "o-sr" }, question), el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Alternativ"), COLUMNS.map(([, head, unit]) => el("th", { scope: "col", class: "num" }, head, el("div", { class: "soft" }, unit))))), el("tbody", {}, ways.map(line))))))];
    }
    // The same code opens the scenario in Lovlab: which sections an AI model reads the choices as touching. Lovlab says there that nobody has checked it.
    const rules = (plan, words, of) => el("a", { class: "sim-rules", href: "#lab/scenario/" + M.codeOf(plan) }, words, of ? el("span", { class: "o-sr" }, ": " + of) : null);
    function showPlan(message) {
      st.year = END; refresh(); status.textContent = ""; planStatus.textContent = message; focusPlay();
    }
    function tryWay(p) {
      const plan = clone(mine().plan);
      for (const k of simModel.CHOICES) if (p.plan.some((t, i) => t[k] !== BASE.plan[i][k])) plan.forEach((t, i) => { t[k] = p.plan[i][k]; });
      mine().plan = plan; showPlan("«" + p.title + "» er lagt til i «" + mine().name + "».");
    }

    // ---- what if something large happens: the reader puts it in a year, and sees the same path with it, without it, and with the country made ready for it ----
    const settingOf = e => st.settings[e.event] ||= { year: e.year, strength: 1, spread: e.spread, ...(st.world.events[e.event] || {}) };
    const lasts = e => e.event === "prices";
    function place(e, on) {
      const events = { ...st.world.events };
      if (on) events[e.event] = { ...settingOf(e) }; else delete events[e.event];
      st.world = { ...st.world, events }; refresh();
    }
    function whatIf() {
      if (!eventRows.length) return;
      const e = eventRows.find(x => x.event === st.event) || eventRows[0], set = settingOf(e), lever = simModel.EVENTS[e.event], result0 = el("div", { "aria-live": "polite" }), said1 = el("p", { role: "status" }), numbers = data.assumptions.find(a => a.id === e.assumption);
      const to = el("button", { type: "button", class: "primary" }), here = () => Boolean(st.world.events[e.event]);
      const name = () => { to.textContent = here() ? "Ta hendelsen bort fra spillet" : "Legg hendelsen inn i spillet"; };
      to.addEventListener("click", () => { place(e, !here()); name(); tabs(); said1.textContent = here() ? "Hendelsen kommer i " + set.year + " for alle veiene i spillet." : "Hendelsen er tatt bort."; });
      const tabs = () => row.querySelectorAll("button").forEach((b, i) => { b.setAttribute("aria-pressed", String(eventRows[i] === e)); b.lastChild.textContent = st.world.events[eventRows[i].event] ? " · " + st.world.events[eventRows[i].event].year : ""; });
      const row = el("div", { class: "sim-row", role: "group", "aria-label": "Velg en hendelse" }, eventRows.map((x, i) => el("button", { type: "button", onclick: () => { st.event = x.event; whatIf(); part.whatIf.querySelectorAll(".sim-row button")[i].focus(); } }, x.title, el("span"))));
      const set1 = (k, v) => { set[k] = v; if (here()) place(e, true); compare(); tabs(); return v; };
      function compare() {
        const w = { ...st.world, events: { ...st.world.events } }; delete w.events[e.event];
        const y = e.event === "school" ? END : Math.min(END, lasts(e) ? set.year : set.year + set.spread - 1), i = y - START, m = mine(), without = M.run(m.plan, w, 0)[i], with1 = { ...w, events: { ...w.events, [e.event]: set } }, after = M.run(m.plan, with1, 0)[i], plan = M.prepared(m.plan, e.event), changed = M.codeOf(plan) !== M.codeOf(m.plan), best = changed ? M.run(plan, with1, 0)[i] : null;
        const heads = ["Uten", "Med", best ? "Med, og landet er klart" : null].filter(Boolean), k0 = SHOWN_BY[e.event][0];
        fill(result0, el("h4", {}, MEASURES[k0][0] + " i " + y + ": " + said(k0, after) + " med hendelsen, " + said(k0, without) + " uten"), el("p", {}, worked(), " Tallene gjelder «" + m.name + "» i " + y + (lasts(e) ? ", det første året." : e.event === "school" ? ", når elevene har kommet i arbeid." : ", når hendelsen har " + (y < set.year + set.spread - 1 ? "kommet så langt den rekker." : "spredt seg helt."))),
          el("div", { class: "datatable" }, el("table", { class: "rows plain sim-if" }, el("caption", { class: "o-sr" }, e.title + ", " + y), el("thead", {}, el("tr", {}, el("td"), heads.map(h => el("th", { scope: "col", class: "num" }, h)))),
            el("tbody", {}, SHOWN_BY[e.event].map(k => el("tr", {}, el("th", { scope: "row" }, MEASURES[k][0], el("div", { class: "soft" }, MEASURES[k][1])), [without, after, best].filter(Boolean).map((a, n) => el("td", { class: "num", "data-head": heads[n] }, n === 1 ? el("strong", {}, said(k, a)) : said(k, a)))))))),
          best ? el("p", {}, "«Landet er klart» betyr at vi også velger mer av «" + CHOICES[lever][0] + "». Da får vi mer av gevinsten. Tapene kommer uansett. ", el("button", { type: "button", onclick: () => { m.plan = plan; refresh(); compare(); said1.textContent = "«" + CHOICES[lever][0] + "» er lagt til i «" + m.name + "»."; } }, "Legg det til i veien din"))
            : lever ? el("p", {}, "Veien din har alt nok av «" + CHOICES[lever][0] + "» til å få hele gevinsten.") : null);
      }
      const law = l => el("li", {}, el("strong", {}, l.section_id ? link("section/" + enc(l.section_id), l.title) : outside(l.url, l.title)), ": «" + l.quote + "» ", l.why, l.section_id ? [" ", link("lab/" + enc(l.section_id), "Prøv en endring i Lovlab")] : null);
      const listOf = keys => keys.map(k => "«" + CHOICES[k][0] + "»").join(", ").replace(/, («[^«]*)$/, " og $1");
      fill(part.whatIf, row, el("h3", {}, e.title), el("p", {}, kind("Forslag fra KI", "draft merke-ki"), notReviewed(), el("span", { class: "soft" }, " Tenkt hendelse, skrevet av KI (" + byline(e) + "). Ingen vet om eller når den kommer.")), el("p", { class: "lead" }, e.question),
        el("div", { class: "sim-two" }, el("div", { class: "sim-controls not-in-note" },
          slider("sim-e-year", ["Året den kommer", String, null], simModel.FIRST_EVENT, END - 1, set.year, 1, v => set1("year", v)),
          slider("sim-e-spread", [lasts(e) ? "Så lenge varer den" : "Så lang tid tar det før den er overalt", v => nf(v) + " år", null], simModel.SPREAD.min, simModel.SPREAD.max, set.spread, 1, v => set1("spread", v)),
          slider("sim-e-strength", ["Så stor blir den", SIZE, null], simModel.STRENGTH.min, simModel.STRENGTH.max, set.strength, simModel.STRENGTH.step, v => set1("strength", v)),
          e.event === "medicine" ? el("fieldset", { class: "sim-row" }, el("legend", {}, "Hvem kan lage medisinene?"), [["Alle, de er åpne", false], ["Bare den som har patent", true]].map(([words, v], i) => { const at = el("input", { type: "radio", name: "sim-e-patent", id: "sim-e-patent-" + i }); at.checked = Boolean(set.patented) === v; at.addEventListener("change", () => { if (v) set.patented = true; else delete set.patented; set1("strength", set.strength); }); return el("label", { for: at.id }, at, " " + words); })) : null,
          el("div", { class: "sim-row" }, to), said1), result0),
        el("div", { class: "sim-facts" },
          el("section", {}, el("h4", {}, "Dette sier kildene"), el("p", {}, sourced()), el("ul", {}, e.known.map(k => el("li", {}, k.text + " ", k.links.map((l, i) => [i ? " · " : "", outside(l.url, l.words)]))))),
          numbers ? el("section", {}, el("h4", {}, "Dette antar KI"), el("p", {}, kind("Antakelse foreslått av KI", "draft merke-ki"), notReviewed()), el("ul", {}, numbers.values.map(v => el("li", {}, el("strong", {}, (assumed[v.key] ?? v.value).toLocaleString("nb-NO", { maximumFractionDigits: 4 })), " " + v.what + " (" + (v.key in assumed ? "endret av deg" : RESTS_ON[v.rests_on]) + ")"))), el("p", {}, el("button", { type: "button", onclick: () => toAssumptions(numbers.id) }, "Se kildene og endre tallene"))) : null,
          el("section", {}, el("h4", {}, "Hvem kan vinne og tape?"), el("p", {}, kind("KIs vurdering", "draft merke-ki"), notReviewed()), el("p", {}, el("strong", {}, "Vinne: "), e.gains), el("p", {}, el("strong", {}, "Tape: "), e.loses)),
          el("section", {}, el("h4", {}, "Dette må mennesker avgjøre"), el("p", {}, kind("Forslag fra KI", "draft merke-ki"), notReviewed()), el("ul", {}, e.decide.map(x => el("li", {}, x))), e.also.length ? el("p", { class: "soft" }, "Se også på valgene " + listOf(e.also) + " i spillet.") : null),
          e.laws.length ? el("section", { class: "sim-laws" }, el("h4", {}, "Lover som må leses på nytt"), el("p", {}, "Ordene i anførselstegn er lovens. ", kind("Resten er KIs vurdering", "draft merke-ki"), notReviewed()), el("ul", {}, e.laws.map(law))) : null));
      name(); tabs(); compare();
      part.compare = compare;
    }

    function clock() {
      const slider = el("input", { type: "range", id: "sim-year", min: START, max: END, step: 1 }), year = el("output", { for: "sim-year", class: "sim-year" });
      const go = el("button", { type: "button", class: "primary" }, "Spill av årene");
      let timer = 0;
      const stop = () => { clearInterval(timer); timer = 0; go.textContent = "Spill av årene"; };
      go.addEventListener("click", () => { if (timer) { stop(); return; } if (st.year >= END) st.year = START; go.textContent = "Stopp";
        timer = setInterval(() => { if (!slider.isConnected) { stop(); return; } st.year++; when(); }, matchMedia("(prefers-reduced-motion: reduce)").matches ? 1500 : 500); });
      slider.addEventListener("input", () => { st.year = Number(slider.value); when(); });
      part.setYear = () => { if (timer && st.year >= END) stop(); slider.value = st.year; year.textContent = st.year; };
      return el("div", { class: "sim-clock" }, year, go, el("label", { for: "sim-year", class: "o-sr" }, "År"), slider,
        el("button", { type: "button", onclick: () => { st.seed = 1 + Math.floor(Math.random() * 9999); when(); } }, "Trekk en ny framtid"), el("button", { type: "button", onclick: () => { st.seed = 0; when(); } }, "Uten hell og uhell"));
    }
    function placeWords(a) {
      const cod = data.fish.cod; return {
        shelf: ["Sokkelen", nf(a.oil) + " mill. Sm³", "olje og gass i året"], ocean: ["Havet", nf(a.cod) + " tusen tonn", "torsk som kan gyte. " + (a.cod * 1e3 < cod.danger ? "Under faregrensen" : a.cod * 1e3 < cod.safe ? "Under trygt nivå" : "Over trygt nivå")],
        coast: ["Kysten", signed((a.fish - 1) * 100) + " %", "oppdrettsfisk siden 2026"], mountains: ["Fjellet", signed(a.supply) + " TWh", a.supply < 0 ? "mangler kraft i år" : "kraft til overs i år"],
        farms: ["Gårdene", nf(a.food) + " %", "av maten lager vi selv" + (a.harv < .88 ? ". Dårlig avling i år" : "")], harbour: ["Havna", signed(a.trade) + " mrd. kr", a.trade < 0 ? "mer varer kjøpt enn solgt" : "mer varer solgt enn kjøpt"],
        town: ["Byen", said("share", a) + " %", "av alt arbeid går til helse og omsorg"], fund: ["Oljefondet", nf(a.fund / 1e3, 1) + " bill. kr", said("fundpp", a) + " millioner per innbygger"] };
    }
    function scene(a) {
      const words = placeWords(a); return simScene.places.map(p => el("li", {}, simScene.draw(p, a), el("div", {}, el("span", {}, words[p][0]), el("strong", {}, words[p][1]), el("span", { class: "soft" }, words[p][2]))));
    }
    function events(path) {
      const out = [], was = y => path[y - 1 - START], dear = data.fish;
      for (const a of path) { if (a.y <= START + 1 || a.y > st.year) continue;
        if (a.supply < 0 && a.bal >= 0) out.push(a.y + ": tørt år, mangler " + nf(-a.supply) + " TWh");
        if (a.harv < .8) out.push(a.y + ": kornavlingen " + nf((1 - a.harv) * 100) + " % under det vanlige");
        if (a.fund < was(a.y).fund * .88) out.push(a.y + ": fondet faller " + nf((1 - a.fund / was(a.y).fund) * 100) + " %");
        if (a.cod * 1e3 < dear.cod.danger && was(a.y).cod * 1e3 >= dear.cod.danger) out.push(a.y + ": torsken under faregrensen");
        if (a.her * 1e3 < dear.her.danger && was(a.y).her * 1e3 >= dear.her.danger) out.push(a.y + ": silda under faregrensen"); }
      return out;
    }
    function when() {
      planStatus.textContent = "";
      const path = shown(), a = path[st.year - START], met = st.seed ? events(path) : [];
      part.setYear(); fill(part.scene, scene(a));
      fill(part.luck, st.seed ? "Framtid nummer " + st.seed + " for «" + mine().name + "». " + (met.length ? "Dette har skjedd: " + met.slice(-3).join(". ") + "." : "Ingen dårlige år så langt.") : "«" + mine().name + "» uten hell og uhell. Trekk en framtid for å se tørre år, dårlige avlinger og fall på børsen.");
      fill(part.placed, placed().length ? [placed().length > 1 ? "Tenkte hendelser på tidslinjen: " : "Tenkt hendelse på tidslinjen: ", placed().map((e, i) => [i ? ", " : "", el("strong", {}, String(st.world.events[e.event].year)), ": " + e.title]), ". ", el("button", { type: "button", onclick: () => { st.world = { ...st.world, events: {} }; refresh(); whatIf(); status.textContent = "Hendelsene er tatt bort."; } }, "Ta bort alle")] : null);
      chart(); budget(); if (part.people) part.people.show(path, st.year);
    }

    // ---- the choices ---------------------------------------------------------------------------------------------------------------------------
    const termName = i => i === 0 ? "2027–29" : TERMS[i] + "–" + String(i < TERMS.length - 1 ? TERMS[i] + 3 : END - 1).slice(2);
    const slider = (id, [name, words, note], min, max, value, step, on) => {
      const out = el("output", { for: id }, words(value)), input = el("input", { type: "range", id, min, max, step, value, "aria-valuetext": words(value), "aria-describedby": note ? id + "-n" : null });
      input.addEventListener("input", () => { const v = on(Number(input.value)); out.textContent = words(v); input.setAttribute("aria-valuetext", words(v)); });
      return el("div", { class: "sim-choice" }, el("label", { for: id }, name), out, input, note ? el("p", { class: "soft", id: id + "-n" }, note) : null);
    };
    function choose(key, value) {
      const p = mine(), [low, high] = M.reach(p.plan, st.term, key), L = M.LEVERS[key], v = Math.max(low, Math.min(high, +(Math.round(value / L.step) * L.step).toFixed(2)));
      for (let i = st.term; i < TERMS.length; i++) p.plan[i][key] = v;
      soon(); return v;
    }
    function controls() {
      const p = mine();
      fill(part.controls, el("p", {}, "Velg en stortingsperiode. Det du velger, gjelder derfra og ut. Hver skala viser så mye som kan endres på én periode."),
        el("div", { class: "sim-terms", role: "group", "aria-label": "Stortingsperiode" }, TERMS.map((y, i) => el("button", { type: "button", "aria-pressed": String(i === st.term), onclick: e => { st.term = i; st.year = y; const at = [...e.currentTarget.parentNode.children].indexOf(e.currentTarget); controls(); when(); part.controls.querySelectorAll(".sim-terms button")[at].focus(); } }, termName(i)))),
        GROUPS.map(([name, keys], g) => { const changed = keys.filter(k => p.plan.some((t, i) => t[k] !== BASE.plan[i][k])).length, d = el("details", { open: st.open.has(g) ? "" : null }, el("summary", {}, name, changed ? el("span", { class: "soft" }, " · " + changed + " endret") : null),
          keys.map(k => { const [low, high] = M.reach(p.plan, st.term, k); return slider("sim-" + k, CHOICES[k], low, high, p.plan[st.term][k], M.LEVERS[k].step, v => choose(k, v)); })); d.addEventListener("toggle", () => { if (d.open) st.open.add(g); else st.open.delete(g); }); return d; }),
        el("details", {}, el("summary", {}, "Verden utenfor Norge"), el("p", {}, "Dette bestemmer ingen i Norge. Den samme verden gjelder for alle veiene, så du ser hva som holder når den endrer seg."), el("p", { class: "sim-worlds-by" }, kind("Antakelse foreslått av KI", "draft merke-ki"), notReviewed(), el("span", { class: "soft" }, " Hvor langt hver knapp flytter skalaene, er foreslått av " + byline(worldsFrom) + ".")),
          el("ul", { class: "sim-worlds" }, WORLDS.map(([name, id]) => el("li", {}, el("button", { type: "button", onclick: () => { st.preset = id; st.world = { ...M.WORLD, ...M.worlds[id], events: st.world.events }; worldNow(); refresh(); status.textContent = "Verden: " + name + "."; } }, name), el("span", { class: "soft" }, " " + moves(id))))), el("p", {}, el("button", { type: "button", onclick: () => toAssumptions(worldsFrom.id) }, "Se kildene og endre tallene")), part.world = el("div")));
      worldNow();
    }
    const worldsFrom = data.assumptions.find(a => a.id === "simulator-verdener");
    // What a world changes, in the words of the scales, with what each number rests on.
    const moves = id => id ? Object.entries(simModel.WORLDS[id]).map(([k, key]) => { const [, name, , , , words] = OUTSIDE.find(o => o[0] === k), v = worldsFrom.values.find(x => x.key === key); return name + ": " + words(M.worlds[id][k]) + " (" + (key in assumed ? "endret av deg" : RESTS_ON[v.rests_on]) + ")"; }).join(". ") + "." : "Antakelsene øverst på siden, slik de står nå.";
    const worldNow = () => fill(part.world, OUTSIDE.map(([k, name, min, max, step, words]) => slider("sim-w-" + k, [name, words, null], min, max, st.world[k], step, v => { st.preset = null; st.world[k] = v; soon(); return v; })));
    function showWays() {
      fill(part.ways, el("div", { class: "sim-row", role: "group", "aria-label": "Veiene dine" }, st.mine.map((p, i) => el("button", { type: "button", "aria-pressed": String(i === st.now), onclick: () => { st.now = i; refresh(); } }, p.name))),
        el("div", { class: "sim-row" }, el("button", { type: "button", onclick: () => { const from = TERMS[st.term]; add("Vei fra " + from, mine().plan, from); refresh(); status.textContent = "Ny vei. Den er lik den forrige fram til " + from + ", og du kan endre den videre."; } }, "Lag en ny vei herfra"),
          el("button", { type: "button", onclick: () => { mine().plan = M.base(); refresh(); status.textContent = "«" + mine().name + "» følger dagens kurs igjen."; } }, "Start på nytt"),
          el("button", { type: "button", onclick: e => toClipboard(hereIs()).then(ok => { if (!e.target.isConnected) return; planStatus.textContent = ""; status.textContent = ok ? "Lenken er kopiert. Den som åpner den, kan spille videre på veien din." : "Kopier adressen øverst i nettleseren. Den har hele veien din."; }) }, "Kopier lenke til veien")),
        untouched(mine()) ? null : el("p", {}, rules(mine().plan, "Se hvilke lover og forskrifter veien din berører"), el("span", { class: "soft" }, " i Lovlab, slik KI leser dem. Ikke validert.")));
    }

    // ---- the chart: one measure, from today to 2060 ----------------------------------------------------------------------------------------------
    const drawing = svg("svg", { class: "sim-chart", role: "img" }), pick = el("select", { id: "sim-metric" }, Object.entries(MEASURES).map(([k, m]) => el("option", { value: k }, m[0]))), against = el("select", { id: "sim-rival" }, el("option", { value: "" }, "Ingen"), players.map(p => el("option", { value: p.id }, p.name)));
    pick.value = st.metric; pick.addEventListener("change", () => { st.metric = pick.value; chart(); }); against.addEventListener("change", () => { st.rival = against.value; chart(); });
    let width = 0;
    function chart() {
      const W = drawing.clientWidth || 600, H = 320, wide = W >= 560, left = 46, right = wide ? 130 : 14, top = 14, bottom = 28, [title, unit, of, d, zero] = MEASURES[st.metric], m = mine(), r = futures(m.plan), rest = st.mine.filter(p => p !== m), other = rival();
      const lines = [[BASE, "sim-l-base"], ...rest.map(p => [p, "sim-l-rest"]), ...(other ? [[other, "sim-l-rival"]] : []), ...(untouched(m) ? [] : [[m, "sim-l-mine"]])].map(([p, cls]) => ({ p, cls, v: result(p.plan).mid.map(of) }));
      if (placed().length) lines.unshift({ p: { name: "Uten tenkte hendelser" }, cls: "sim-l-without", v: result(m.plan, { ...st.world, events: {} }).mid.map(of) });
      const at = (i, q) => r.many.map(x => of(x[i])).sort((x, y) => x - y)[Math.floor(q * (FUTURES - 1))], band = Array.from({ length: YEARS + 1 }, (_, i) => [at(i, .1), at(i, .9)]);
      const drawn = st.seed ? M.run(m.plan, st.world, st.seed).map(of) : null, all = [...band.flat(), ...lines.flatMap(l => l.v), ...(drawn || []), ...(zero ? [0] : [])];
      let min = Math.min(...all), max = Math.max(...all); const pad = (max - min) * .06 || 1; min = min >= 0 ? Math.max(0, min - pad) : min - pad; max += pad;
      const X = i => left + i / YEARS * (W - left - right), Y = v => top + (max - v) / (max - min) * (H - top - bottom), way = v => v.map((x, i) => (i ? "L" : "M") + X(i).toFixed(1) + " " + Y(x).toFixed(1)).join("");
      const raw = (max - min) / 5, ten = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 5, 10].map(x => x * ten).find(x => x >= raw), ticks = []; for (let v = Math.ceil(min / step) * step; v <= max; v += step) ticks.push(v);
      const ends = lines.map(l => ({ y: Y(l.v[LAST]), name: l.p.name, cls: l.cls })).sort((a, b) => a.y - b.y); ends.forEach((e, i) => { if (i) e.y = Math.max(e.y, ends[i - 1].y + 32); }); const over = ends.length ? Math.max(0, ends[ends.length - 1].y - (H - bottom)) : 0;
      const wrap = name => { const out = [""]; for (const w of name.split(" ")) if ((out[out.length - 1] + " " + w).trim().length > 19 && out.length < 2) out.push(w); else out[out.length - 1] = (out[out.length - 1] + " " + w).trim(); return out.map(x => x.length > 20 ? x.slice(0, 19).trimEnd() + "…" : x); };
      drawing.setAttribute("viewBox", `0 0 ${W} ${H}`); drawing.setAttribute("height", H);
      drawing.setAttribute("aria-label", title + ", " + unit + ". " + lines.map(l => l.p.name + ": " + nf(l.v[0], d) + " i " + START + " og " + nf(l.v[LAST], d) + " i " + END).join(". ") + ".");
      drawing.replaceChildren(...[ticks.map(v => [svg("path", { d: `M${left} ${Y(v)}H${W - right}`, class: Math.abs(v) < 1e-9 && zero ? "sim-zero" : "sim-grid" }), svg("text", { x: left - 7, y: Y(v) + 4, "text-anchor": "end" }, nf(v, step < 1 ? 1 : 0))]),
        (wide ? [2026, 2030, 2040, 2050, 2060] : [2026, 2040, 2060]).map(y => svg("text", { x: X(y - START), y: H - 7, "text-anchor": y === END && !wide ? "end" : "middle" }, y)),
        svg("path", { d: way(band.map(b => b[1])) + [...band.keys()].reverse().map(i => "L" + X(i).toFixed(1) + " " + Y(band[i][0]).toFixed(1)).join("") + "Z", class: "sim-band" }), drawn ? svg("path", { d: way(drawn), class: "sim-l-drawn" }) : null,
        lines.map(l => svg("path", { d: way(l.v), class: l.cls })), wide ? ends.map(e => wrap(e.name).map((w, i) => svg("text", { x: W - right + 8, y: e.y - over + 4 + i * 14, class: e.cls + "-t" }, w))) : null,
        placed().map(e => { const x = X(st.world.events[e.event].year - START); return [svg("path", { d: `M${x} ${top}V${H - bottom}`, class: "sim-event" }), svg("path", { d: `M${x - 5} ${top - 8}h10l-5 8z`, class: "sim-event-top" })]; }),
        svg("path", { d: `M${X(st.year - START)} ${top}V${H - bottom}`, class: "sim-now" })].flat(9).filter(Boolean));
      fill(part.finding, title + ": " + nf(of(result(m.plan).mid[0]), d) + " i " + START + ", " + nf(of(result(m.plan).mid[LAST]), d) + " i " + END);
      fill(part.unit, capital(unit) + ". Kroner er i 2025-priser.");
      const years = [START, 2030, 2040, 2050, END];
      fill(part.values, el("div", { class: "datatable" }, el("table", { class: "rows plain" }, el("caption", {}, title + ", " + unit), el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Vei"), years.map(y => el("th", { scope: "col", class: "num" }, y)))),
        el("tbody", {}, lines.map(l => el("tr", {}, el("th", { scope: "row" }, el("span", { class: "sim-key " + l.cls + "-k", "aria-hidden": "true" }), l.p.name), years.map(y => el("td", { class: "num", "data-head": y }, nf(l.v[y - START], d)))))))));
    }
    drawing.addEventListener("click", e => { const b = drawing.getBoundingClientRect(), right = b.width >= 560 ? 130 : 14; st.year = START + Math.max(0, Math.min(YEARS, Math.round((e.clientX - b.left - 46) / (b.width - 46 - right) * YEARS))); when(); });

    // ---- the five goals, under the three perspectives the portal uses ----------------------------------------------------------------------------
    const bar = n => el("span", { class: "sim-bar", "aria-hidden": "true" }, (() => { const u = el("span"); u.style.width = Math.max(1, n) + "%"; return u; })());
    function goals() {
      const m = mine(), own = !untouched(m), a = result(m.plan).mid[LAST], b = result(BASE.plan).mid[LAST], g = futures(m.plan).goals, h = futures(BASE.plan).goals;
      fill(part.goals, VIEWS.map(([title, words, keys, measures, lacks, place]) => el("section", {}, el("h3", {}, title), el("p", {}, words),
        el("div", { class: "datatable" }, el("table", { class: "rows plain" }, el("caption", { class: "o-sr" }, title), el("thead", {}, el("tr", {}, ["", "Modellen, " + START, "Dagens kurs, " + END, own ? m.name + ", " + END : null].map((x, i) => x === null ? null : el(i ? "th" : "td", { scope: i ? "col" : null, class: i ? "num" : null }, x)))),
          el("tbody", {}, measures.map(k => el("tr", {}, el("th", { scope: "row" }, MEASURES[k][0], el("div", { class: "soft" }, MEASURES[k][1])), el("td", { class: "num", "data-head": "Modellen, " + START }, said(k, now)), el("td", { class: "num", "data-head": "Dagens kurs, " + END }, said(k, b)), own ? el("td", { class: "num", "data-head": m.name + ", " + END }, el("strong", {}, said(k, a))) : null))))),
        el("div", { class: "sim-goals" }, keys.map(k => el("p", {}, el("strong", {}, GOALS[k] + ": "), nf(own ? g[k] : h[k]) + " av 100 poeng" + (own ? ", mot " + nf(h[k]) + " på dagens kurs" : ""), bar(own ? g[k] : h[k])))),
        el("p", { class: "soft" }, "Ikke med i modellen ennå: " + lacks + ". ", link("utforsk/" + place, "Se de målte tallene og lovene i Tvillingen")))));
    }
    // Who decided how points are given stands by every table that has them.
    const pointsFrom = data.assumptions.find(a => a.id === "simulator-malene");
    const pointsBy = () => el("p", { class: "sim-points-by" }, "KI (" + byline(pointsFrom) + ") har bestemt hvordan poengene gis. De er et valg, og ikke et mål på hva som er riktig. ", notReviewed(), " ", el("button", { type: "button", onclick: () => toAssumptions(pointsFrom.id) }, "Se og endre hva som gir poeng"));
    function board() {
      const rows = [{ p: BASE }, ...st.mine.filter(p => !untouched(p)).map(p => ({ p, own: true })), ...players.map(p => ({ p, ai: p.row }))].map(r => { const g = futures(r.p.plan).goals; return { ...r, g, sum: Object.values(g).reduce((x, y) => x + y, 0) / 5 }; }).sort((x, y) => y.sum - x.sum);
      fill(part.board, el("div", { class: "datatable" }, el("table", { class: "rows plain" }, el("caption", {}, "Poeng fra 0 til 100, i snitt over " + FUTURES + " framtider. Hvert mål teller likt her."),
        el("thead", {}, el("tr", {}, ["Vei", "Alle fem", ...Object.values(GOALS)].map((h, i) => el("th", { scope: "col", class: i ? "num" : null }, h)))),
        el("tbody", {}, rows.map(r => el("tr", {}, el("th", { scope: "row" }, r.p.name, r.ai ? el("div", {}, kind("Forslag fra KI", "draft merke-ki"), notReviewed()) : null, r.ai ? el("details", {}, el("summary", {}, "Hva planen gjør"), el("p", {}, r.ai.text), el("p", { class: "soft" }, "Laget av " + byline(r.ai) + "."), el("button", { type: "button", onclick: () => { add("Etter " + r.p.name, r.p.plan, null); showPlan("Du har overtatt planen og kan endre den."); } }, "Overta denne planen")) : null),
          el("td", { class: "num", "data-head": "Alle fem" }, el("strong", {}, nf(r.sum))), Object.keys(GOALS).map(k => el("td", { class: "num", "data-head": GOALS[k] }, nf(r.g[k]), bar(r.g[k])))))))));
    }
    function budget() {
      const a = shown()[st.year - START], v = M.budget(a), own = id => data.budget.groups.find(g => g.id === id)?.title, title = id => id === "fund" && v.fund < 0 ? "Til overs, spares i oljefondet" : id === "fund" ? `Fra oljefondet, inntil ${rule()} prosent av fondet` : id === "over" ? `Ut over ${rule()} prosent (det som mangler)` : id === "unpaid" ? "Ikke dekket, fordi fondet er tomt" : id === "new" ? "Det valgene " + (placed().length ? "og hendelsene " : "") + "på denne veien koster" : own(id), held = id => { const g = data.budget.groups.find(x => x.id === id); return g ? [g.before, g.now] : [0, 0]; };
      const sum = ids => i => ids.reduce((x, id) => x + (i === 2 ? v[id] : held(id)[i]), 0), spent = [0, 1, 2].map(sum(SPENDING)), later = st.year > 2027 || !untouched(mine()) && st.year === 2027;
      const table = (words, heads, rows) => el("div", { class: "datatable" }, el("table", { class: "rows plain" }, el("caption", {}, words + ", milliarder kroner"), el("thead", {}, el("tr", {}, ["", ...heads].map((h, i) => el(i ? "th" : "td", { scope: i ? "col" : null, class: i ? "num" : null }, h)))),
        el("tbody", {}, rows.map(([name, n], i) => el("tr", {}, el("th", { scope: "row" }, i === rows.length - 1 ? el("strong", {}, name) : name), n.map((x, c) => el("td", { class: "num", "data-head": heads[c] }, x)))))));
      const adopted = (words, ids) => table(words, ["2026", "2027", "Endring", "Andel i 2027"], [...ids.filter(id => held(id)[1]).map(id => [own(id), held(id)]), ["I alt", [0, 1].map(sum(ids))]].map(([name, n]) => [name, [nf(n[0], 1), nf(n[1], 1), signed(n[1] - n[0], 1) + (n[0] ? " (" + signed((n[1] - n[0]) / n[0] * 100, 1) + " %)" : ""), nf(n[1] / spent[1] * 100, 1) + " %"]]));
      const reckoned = (words, ids) => table(words + " i " + st.year + " på «" + mine().name + "»", ["Kroner", "Andel"], [...ids.filter(id => Math.abs(v[id]) > .05).map(id => [title(id), v[id]]), ["I alt", sum(ids)(2)]].map(([name, n]) => [name, [nf(n), nf(n / spent[2] * 100, 1) + " %"]]));
      fill(part.budget, el("h3", {}, "Vedtatt for 2026 og 2027"), el("p", {}, sourced(), " Vedtatt av Stortinget. ", link("utforsk/budsjett", "Se pengene som en elv i Tvillingen")), adopted("Utgifter", SPENDING), adopted("Inntekter", INCOME), el("p", { class: "soft" }, "Oljeinntektene går inn i oljefondet og ikke rett til budsjettet: " + nf(held("oil")[1], 1) + " milliarder kroner i 2027."),
        held("tax_people")[1] < held("tax_people")[0] ? el("p", { class: "soft" }, "Skatten fra folk faller i statsbudsjettet fra 2026 til 2027. Skattesatsen på alminnelig inntekt er den samme, men kommuner og fylker får en større del av den (", outside("https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/Vedtak/Sak/?did=40037541&p=200450", "Stortingets skattevedtak for 2027"), "). I 2026 fikk staten også en inntekt som bare kom den ene gangen (", outside("https://www.regjeringen.no/no/dokumenter/prop.-1-ls-20262027/id3176120/", "Prop. 1 LS (2026–2027), punkt 3.7"), ").") : null,
        el("p", { class: "soft" }, "Kilder: ", outside("https://statsregnskapet.dfo.no/", "DFØ, bevilgninger"), " og ", outside("https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/", "Stortingets budsjettvedtak"), ". Vi har selv sortert postene i disse delene."),
        // Our own sorting, so the reader sees what is in each part (issue #1030)
        el("details", {}, el("summary", {}, "Se hva hver del av utgiftene inneholder"), el("p", { class: "soft" }, "Kapitlene i budsjettet for 2027, i milliarder kroner. Et kapittel kan stå i to deler: Det som går til kommuner og fylker, står for seg."),
          data.budget.groups.filter(g => SPENDING.includes(g.id) && g.chapters).map(g => el("details", { class: "sim-holds" }, el("summary", {}, g.title + ": " + nf(g.now, 1)), el("ul", { class: "list" }, g.chapters.map(c => el("li", {}, c.title + " ", el("span", { class: "sim-sum" }, el("span", { class: "soft" }, "(kapittel " + c.chapter + ")"), ": " + (Math.abs(c.now) < .05 ? "under 0,1" : nf(c.now, 1))))))))),
        el("h3", {}, "Senere år"), later ? [el("p", {}, worked(), " Kronene er i 2027-priser. Stiger prisene med " + nf(assumed.price_growth ?? given.price_growth, 1) + " prosent i året, som er målet til Norges Bank, blir 100 kroner her til " + nf(100 * M.nominal(st.year)) + " kroner i " + st.year + "."), reckoned("Utgifter", SPENDING), reckoned("Inntekter", INCOME), v.over + v.unpaid > .05 ? el("p", {}, `Budsjettet går opp i tabellen bare fordi ${v.unpaid > .05 ? "penger som ikke finnes, er tatt med" : "det brukes mer av fondet enn regelen sier"}. Det som mangler i ${st.year}, er ${nf(v.over + v.unpaid)} milliarder kroner, eller ${said("gap", a)} prosent av økonomien på fastlandet.`) : null, el("p", { class: "soft" }, "Inn i oljefondet dette året: " + nf(v.oil) + " milliarder kroner.")] : el("p", {}, "Velg et senere år i spillet for å se hva veien din gjør med budsjettet. ", toPlay("Gå til spillet")));
    }

    // ---- what it rests on ------------------------------------------------------------------------------------------------------------------------
    function checks() {
      const where = key => figure(key).links.map((l, i) => [i ? " · " : "", outside(l.url, l.words)]);
      const held = key => Object.values(figure(key).series).map(v => nf(v, 1)).join(", ");
      const fish = (key, words) => el("li", {}, el("strong", {}, words + ". "), "Når modellen bare kjenner årene før 2009, bommer den i et vanlig år med " + nf(data.fish[key].error.spawners * 100) + " prosent på bestanden fra 2009 til 2026. Fasit: ", outside(data.fish[key].url, data.fish[key].publisher));
      const one = (words, model, known, unit, source) => el("li", {}, el("strong", {}, words + ". "), "Modellen sier " + model + " " + unit + ". Publisert: " + known + " " + unit + " (", source, ").");
      return [el("p", {}, worked()), el("ul", { class: "ready" }, one("Innbyggere i " + END, nf(ended.pop), nf(data.projection.residents), "innbyggere", outside("https://www.ssb.no/statbank/table/14740", "SSB, tabell 14740")),
        figure("gap_2060") ? one(figure("gap_2060").title, nf(ended.gap, 1), held("gap_2060"), figure("gap_2060").unit, where("gap_2060")) : null, figure("power_2035") ? one(figure("power_2035").title, nf(course[9].bal, 1), held("power_2035"), figure("power_2035").unit, where("power_2035")) : null, fish("cod", "Torsk"), fish("her", "Sild"))];
    }
    const value = f => f.value !== null && f.value !== undefined ? f.value.toLocaleString("nb-NO", { maximumFractionDigits: 3 }) + " " + f.unit : Object.keys(f.series || {}).length + " tall, " + f.unit;
    const FIGURE_KIND = { read: "Fra kilden", reckoned: "Regnet ut av oss", known: "Fasit modellen måles mot" };
    // Every assumption, before the first result: marked, with what it rests on, and a field to change it in.
    function assumptions() {
      const said = el("p", { role: "status" }), fields = new Map(), back = el("button", { type: "button", onclick: () => { change({}); for (const [k, f] of fields) f.value = given[k]; said.textContent = "Alle antakelsene er slik KI foreslo dem."; } }, "Tilbake til det KI foreslo");
      const count = () => { const n = Object.keys(assumed).length; back.hidden = !n; fill(part.count, n ? "Du har endret " + n + (n === 1 ? " antakelse." : " antakelser.") + " Lenken til veien din tar dem med." : ""); };
      function change(changes) {
        const next = usable(changes);
        if (!next) return false;
        const ways = st.mine.map(p => M.codeOf(p.plan)), world = M.WORLD;
        build(next); held.clear(); st.mine.forEach((p, i) => { p.plan = M.planOf(ways[i]) || M.base(); }); st.world = Object.fromEntries(Object.entries(M.WORLD).map(([k, v]) => [k, st.world[k] === world[k] ? v : st.world[k]])); if (st.preset) Object.assign(st.world, M.worlds[st.preset]);
        count(); results(); refresh(); return true;
      }
      const field = v => {
        const input = el("input", { type: "number", step: "any", id: "sim-a-" + v.key, value: assumed[v.key] ?? v.value, "aria-describedby": "sim-r-" + v.key });
        fields.set(v.key, input);
        input.addEventListener("change", () => {
          const { [v.key]: old, ...rest } = assumed, n = input.value === "" ? NaN : Number(input.value);
          if (Number.isFinite(n) && change({ ...rest, [v.key]: n })) said.textContent = capital(v.what) + ": " + input.value + (n === v.value ? ", som KI foreslo." : ". KI foreslo " + v.value.toLocaleString("nb-NO", { maximumFractionDigits: 6 }) + ".") + " Alt er regnet ut på nytt.";
          else { input.value = old ?? v.value; said.textContent = "Modellen kan ikke regne med det tallet. Det gamle står."; }
        });
        return el("li", {}, el("label", { for: "sim-a-" + v.key }, capital(v.what)), input, el("span", { class: "soft", id: "sim-r-" + v.key }, RESTS_ON[v.rests_on]), v.how ? el("p", { class: "soft" }, v.how, range(v), v.links ? [" ", v.links.map((l, i) => [i ? " · " : "", outside(l.url, l.words)])] : null) : null);
      };
      const plain = n => n.toLocaleString("nb-NO", { maximumFractionDigits: 6 }).replace("-", "−");
      // What the sources say it could be instead, so that a reader who changes it knows how far they stretch it.
      const range = v => v.low !== undefined && v.high !== undefined ? ` Kildene går fra ${plain(v.low)} til ${plain(v.high)}.` : v.low !== undefined ? ` Det laveste i kildene er ${plain(v.low)}.` : v.high !== undefined ? ` Det høyeste i kildene er ${plain(v.high)}.` : "";
      const resting = kind => Object.values(data.assumptions).flatMap(a => a.values).filter(v => kind.includes(v.rests_on)).length;
      const all = el("details", { class: "servicegroup", id: "sim-antakelser" }, el("summary", {}, "Se og endre antakelsene (" + Object.keys(given).length + ")"),
        el("p", {}, `${resting(["source", "reckoned"])} av tallene er satt eller regnet ut etter en kilde, og ${resting(["today"])} er som i dag. ${resting(["choice"])} er valg i spillet, som hvor mye hver ting teller, og kan ikke ha noen kilde. For ${resting(["judgement"])} har vi lett uten å finne en kilde som passer, så de er skjønn. KI har foreslått alle, og ingen har validert dem. Den som bestemmer disse tallene, styrer mye av svaret. Endrer du et tall, blir alt på siden regnet ut på nytt.`), el("div", { class: "sim-row" }, part.count, back), said,
        data.assumptions.map(a => el("details", { class: "sim-assumed", id: "sim-a-" + a.id }, el("summary", {}, a.title), el("p", {}, kind("Antakelse foreslått av KI", "draft merke-ki"), notReviewed(), el("span", { class: "soft" }, " " + byline(a))), el("p", {}, a.text),
          a.links.length ? el("p", { class: "soft" }, "Kilder: ", a.links.map((l, i) => [i ? " · " : "", outside(l.url, l.words)])) : null, el("ul", { class: "sim-fields" }, a.values.map(field)))));
      count(); return all;
    }
    const results = () => { whatIf(); fill(part.summary, summary()); fill(part.questions, questions()); fill(part.checks, checks()); };
    const grounds = () => [
      el("h2", {}, "Hva modellen bygger på"), el("p", {}, link("simnorge/ressurser", "Naturressursene: før, nå og framover"), " viser olje, gass, strøm, fisk og mineraler for hvert år, og hva Sokkeldirektoratet, Finansdepartementet, NVE og Statnett venter."), el("h3", {}, "Treffer den det andre har regnet ut?"), part.checks,
      el("details", { class: "servicegroup" }, el("summary", {}, "Tallene med kilde (" + data.figures.length + ")"), el("div", { class: "datatable" }, el("table", { class: "rows plain" }, el("thead", {}, el("tr", {}, ["Tall", "Verdi", "År", "Hva slags tall", "Kilde"].map(h => el("th", { scope: "col" }, h)))),
        el("tbody", {}, data.figures.map(f => el("tr", {}, el("th", { scope: "row" }, f.title, f.how ? el("div", { class: "soft" }, f.how) : null, f.note ? el("div", { class: "soft" }, f.note) : null), el("td", { "data-head": "Verdi" }, value(f)), el("td", { "data-head": "År" }, f.year), el("td", { "data-head": "Hva slags tall" }, FIGURE_KIND[f.kind]), el("td", { "data-head": "Kilde" }, f.publisher + ": ", f.links.map((l, i) => [i ? " · " : "", outside(l.url, l.words)]), f.read_on ? " (lest " + day(f.read_on) + ")" : "")))))),
        el("h3", {}, "Regelen for hvor mye vi fisker"), Object.values(data.fish).map(f => el("p", {}, el("strong", {}, f.title + ": "), f.rule.text + " Regelen er fra " + f.rule.agreed + ". ", outside(f.rule.url, f.rule.publisher), " (lest " + day(f.rule.read_on) + ")")))];

    let waiting = 0;
    const later = () => { clearTimeout(waiting); waiting = setTimeout(() => { if (part.goals.isConnected) { goals(); board(); } }, 60); };
    function refresh() { controls(); showWays(); when(); later(); save(); }
    const soon = () => { clearTimeout(waiting); waiting = setTimeout(() => { if (!part.goals.isConnected) return; showWays(); when(); goals(); board(); save(); if (part.compare) part.compare(); }, 120); };
    return { restore, node(code, more) {
      const bad = restore(code, more);
      box("scene"); part.scene = el("ul", { class: "sim-scene not-in-note" }); box("luck", { class: "soft", "aria-live": "polite" }); box("controls", { class: "sim-controls not-in-note" }); box("ways", { class: "not-in-note" }); box("values"); box("goals", { class: "sim-views" }); box("board"); box("budget"); box("summary"); box("questions"); box("checks"); box("whatIf"); box("placed", { class: "sim-placed" }); part.count = el("span"); results();
      part.finding = el("h3", { "aria-live": "polite" }); part.unit = el("p", { class: "soft" });
      part.play = el("section", { id: "sim-spill", tabindex: "-1", "aria-label": "Spillet" }, el("h2", {}, "Styr Norge"), planStatus, clock(), part.placed, el("p", { class: "sim-scene-from" }, worked(), " Tallene under tegningene er modellens, også for " + START + "."), part.luck, part.scene, status,
        el("div", { class: "sim-two" }, part.controls, el("div", { class: "sim-see" }, part.ways, el("div", { class: "sim-picks" }, el("label", { for: "sim-metric" }, "Vis"), pick, players.length ? [el("label", { for: "sim-rival" }, "Sammenlign med"), against] : null), part.finding, part.unit, drawing,
          el("p", { class: "soft" }, worked(), " Strekene viser veiene uten hell og uhell. I det skraverte feltet ligger åtte av ti framtider for veien din. Trykk på et år for å gå dit."), el("details", {}, el("summary", {}, "Tallene bak"), part.values))));
      new ResizeObserver(() => { const w = drawing.clientWidth; if (w && w !== width) { width = w; chart(); } }).observe(drawing);
      const page = el("div", { class: "sim" }, el("div", { class: "sim-hero" }, el("p", { class: "overline" }, "SIM Norge"), el("h1", { class: "small" }, "Styr Norge til 2060"), (data.floor || []).length ? simLayers("landet") : null, simLead("Du velger, og modellen viser hva som kan følge av valgene. Resultatene bygger på antakelser fra KI som ingen har validert, og er ikke en prognose.", " ", toPlay("Gå rett til spillet")), bad ? el("p", { class: "error" }, "Lenken inneholdt ikke en vei vi kan lese. Du ser dagens kurs.") : null,
          simLand.part({ course: () => course, start: START, words: placeWords, toPlay, worked })),
        el("section", {}, assumptions()), el("section", {}, el("h2", {}, "Hva skjer hvis vi fortsetter som i dag?"), part.summary), el("section", {}, part.questions), eventRows.length ? el("section", { id: "sim-hva-om" }, el("h2", {}, "Hva om noe stort skjer?"), el("p", {}, "Velg en hendelse, og bestem når den kommer og hvor stor den blir. Da ser du hva den kan gjøre med landet, og hva vi må bestemme før den kommer."), part.whatIf) : null, part.play,
        part.folk = el("div"),
        el("section", {}, el("h2", {}, "Hvordan går det med målene?"), el("p", {}, worked(), " De tre perspektivene er de samme som i resten av portalen. "), pointsBy(), part.goals),
        el("section", {}, el("h2", {}, "Du mot KI-ene"), el("p", {}, worked(), " Alle veiene møter de samme framtidene. Ingen KI kjører mens du spiller: planene er laget på forhånd."), pointsBy(), part.board),
        el("section", {}, el("h2", {}, "Statsbudsjettet"), part.budget), el("section", {}, grounds()), caveats(body));
      return page;
    }, start() {
      width = drawing.clientWidth; refresh();
      // The services come after the game: they are a list of their own, and a build may lack it.
      api("/service-use").then(b => { if (!part.folk.isConnected) return; part.people = simPeople.part({ services: b.data.services, nf, worked, sourced }); part.folk.append(part.people.node); part.people.start(); part.people.show(shown(), st.year); })
        .catch(error => { if (error && error.failed && part.folk.isConnected) part.folk.append(notFetched("tjenestene og hvem som bruker dem", () => route())); });
    } };
  }

  return { async open(code, more) {
    const movedOn = pageWatch();
    const body = await api("/simulator");
    if (movedOn()) return;
    visit("SIM Norge");
    const page = draw(body), node = page.node(code, more);
    show(trailBar(), node); foot(body); page.start();
  } };
})();
