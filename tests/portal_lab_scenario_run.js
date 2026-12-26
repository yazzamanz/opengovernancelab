// Runs the page's own rules for a scenario in Lovlab, without a page. Prints one JSON object.
const fs = require("fs"), path = require("path"), src = f => fs.readFileSync(path.join(__dirname, "..", "site", "portal", "src", f), "utf8");
const labScenario = new Function("number", src("lab_scenario.js") + "\nreturn labScenario;")(String);
const law = (id, direction, law_group) => ({ id: id + direction + law_group, section_id: id, direction, law_group });
const choices = [{ world: "n", choice: "pension", today: 0, least: 0, most: 4, laws: [law("s1", "up", "change"), law("s2", "up", "today")] },
  { world: "n", choice: "oil", today: 1, least: 0, most: 2, laws: [law("s3", "up", "today"), law("s4", "down", "change")] }, { world: "n", choice: "power", today: 2.4, course: [2.4, 2.4, 1.2], least: 0, most: 6, laws: [law("s5", "up", "today"), law("s6", "down", "change")] }, { world: "k", choice: "sfo4", today: 0, least: 0, most: 1, laws: [law("s1", "up", "change")] }];
const all = code => { const t = labScenario.touched(labScenario.read(code), choices); return { known: t.known.map(c => [c.choice, c.value, c.laws.map(l => l.section_id)]), unknown: t.unknown, summary: labScenario.summary(t.known) }; };
console.log(JSON.stringify({ none: ["", "x1:oil=1", "n2:oil=1", "section:1"].map(labScenario.read), read: labScenario.read("k1:0301:sfo4"), terms: all("n1:pension=0_1_1.5_1"), both: all("n1:oil=2_0"), today: all("n1:oil=1,pension=0"),
  bad: all("n1:pension=9,oil=x,sfo4,oil=0,oil=2"), held: all("n1:power=2.4"), course: all("n1:power=2.4_2.4_1.2"), kommune: all("k1:0301:sfo4"),
  words: [{ unit: "% i året", shown: null, today: 2, value: 4, values: [4] }, { unit: "% av rådet", shown: "percent", today: 1.05, value: 1.5, values: [1.5] }, { unit: "år", shown: "from_today", today: 0, value: 2, values: [0, 2] }, { unit: null, today: 0, value: 1, values: [1] }].map(labScenario.valueWords),
  may: labScenario.summary([{ laws: [law("s1", "up", "may_change")] }]) }));
