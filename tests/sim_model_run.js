// Runs SIM Norge's model in node, on the data file named first and the source named second, and prints what the tests ask about.
const fs = require("fs");
const [data, source] = process.argv.slice(2), given = JSON.parse(fs.readFileSync(data, "utf8"));
const simModel = new Function(fs.readFileSync(source, "utf8") + "\nreturn simModel;")();
const { START, YEARS, INCOME, SPENDING } = simModel;
// The same model, which remembers the figures it asked for.
const asked = new Set(), Kept = Proxy;
const watching = new Function("Proxy", fs.readFileSync(source, "utf8") + "\nreturn simModel;")(function (o, { get }) { return new Kept(o, { get(t, k) { asked.add(k); return get(t, k); } }); });
const sim = watching.make(given), LEVERS = sim.LEVERS, oil2025 = given.figures.find(f => f.key === "oil_2025").value;
const sum = a => a.reduce((x, y) => x + y, 0), at = (path, y) => path[y - START], over = more => sim.base().map(term => ({ ...term, ...more }));
const go = (more = {}, world = {}, seed = 0) => sim.run(over(more), world, seed), course = sim.run(sim.base(), {}, 0);
const work = ages => sum(ages.map((n, a) => n * sim.atWork(a))), need = ages => sum(ages.map((n, a) => n * sim.careNeed(a)));
const year = a => ({ pop: a.pop, gap: a.gap, bal: a.bal, oil: a.oil, share: a.share, fund: a.fund, cod: a.cod, cutEm: a.cutEm });
const every = Object.fromEntries(Object.keys(LEVERS).map(k => [k, LEVERS[k].max])), least = Object.fromEntries(Object.keys(LEVERS).map(k => [k, LEVERS[k].min]));
const paths = [];
for (let seed = 0; seed < 25; seed++) for (const more of [{}, every, least]) paths.push(go(more, seed % 2 ? { heat: 2, trade: 25, oilPrice: 30, ret: 0 } : {}, seed));
const numbers = o => Object.entries(o).flatMap(([k, v]) => k === "draw" && v === null && !o.fund ? [] : typeof v === "object" ? numbers(v) : [v]);
let missing = null;
try { simModel.make({ ...given, figures: given.figures.filter(f => f.key !== "fund") }); } catch (e) { missing = e.message; }
const budgets = [course[0], course[1], course[20]].map(a => { const b = sim.budget(a); return { b, in: sum(INCOME.map(k => b[k])), out: sum(SPENDING.map(k => b[k])) }; });
const goals = sim.goals(course);   // before `asked` is read, so that the goals' weights are among them
const fished = Object.fromEntries(["cod", "her"].map(k => [k, [.3, .5, .9, 1, 1.5, 2.5, 4].map(x => sim.allowed(x * given.fish[k].safe, given.fish[k]))]));
console.log(JSON.stringify({
  first: year(course[0]), y2027: { ...year(course[1]), deficit: course[1].deficit }, y2035: year(at(course, 2035)), y2050: year(at(course, 2050)), last: year(course[YEARS]),
  no_moves: go({ migration: 0 })[YEARS].pop, oil: Object.fromEntries([0, 1, 2].map(o => [o, at(go({ oil: o }), 2050).oil / oil2025])),
  work: Object.fromEntries(Object.entries(given.earlier).map(([y, ages]) => [y, work(ages)])), need: Object.fromEntries(Object.entries(given.earlier).map(([y, ages]) => [y, need(ages)])), need_2040: need(given.main_2040),
  asked: [...asked].filter(k => typeof k === "string"), missing, finite: paths.every(p => p.length === YEARS + 1 && p.every(a => numbers(a).every(Number.isFinite))), below_zero: paths.some(p => p.some(a => a.fund < 0 || a.pop <= 0 || a.cod < 0)),
  same_seed: JSON.stringify(go({}, {}, 7)) === JSON.stringify(go({}, {}, 7)), other_seed: JSON.stringify(go({}, {}, 7)) === JSON.stringify(go({}, {}, 8)), budgets,
  goals, fished, start: Object.keys(LEVERS).filter(k => !(sim.today[k] >= LEVERS[k].min && sim.today[k] <= LEVERS[k].max)),
  way: { tax: at(go({ tax: 4 }), 2040).gap - at(course, 2040).gap, climate: at(go({ climate: 5 }), 2040).cutEm - at(course, 2040).cutEm, fishing: at(go({ catch: 1.8 }), 2045).cod - at(course, 2045).cod, robots: at(go({ robot: 1 }), 2045).hands,
    ai_fails: at(go({ tech: 1, health: 1, office: 2 }, { ai: 0 }), 2060).gap - at(course, 2060).gap },
}));
