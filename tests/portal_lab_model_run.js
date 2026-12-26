// Runs the laboratory's own reckoning (site/portal/src/lab_model.js) on a section of a law as it reads, and writes what it says as JSON.
const fs = require("fs"), M = new Function(fs.readFileSync(process.argv[2], "utf8") + "; return labModel;")();
// Opplæringslova § 4-5 (shortened) and opplæringsforskrifta § 2-2, from Lovdata's open pack, 24 Dec 2026.
const TEXT = "Kommunen skal ha tilbod om skolefritidsordning før og etter skoletid for elevar på 1. til 4. trinn.\nElevar på 1. til 3. trinn har rett til 12 timar gratis skolefritidsordning per veke.\nKommunen gir forskrift om skolefritidsordninga. Forskrifta skal ha reglar om\na. eigarforhold\nb. foreldrebetaling\nDepartementet kan gi forskrift om retten til skolefritidsordning.";
const OTHER = "Kommunen skal gi foreldra tilbod om å fordele dei tolv timane på alle dagane.", POWER = "Departementet kan gi forskrift om retten til skolefritidsordning.";
const { ledd, sure } = M.split(TEXT, 4), rows = () => ledd.map((words, i) => ({ from: i + 1, words })), at = path => ({ kind: "ref", points: [M.pointOf("lov/2023-06-09-30/§4-5" + path)] });
const second = at("/ledd/2"), third = at("/ledd/3"), point = at("/ledd/3/bokstav/b"), whole = at(""), basis = { kind: "basis", points: [], powers: [POWER] };
const tried = change => { const r = rows(), done = change(r) || r, c = M.changeOf(ledd, done), say = l => M.judge(l, c, sure); return { second: say(second), third: say(third), point: say(point), whole: say(whole), basis: say(basis), text: M.amendment("§ 4-5", c), signs: M.signs(ledd, c), echo: M.shared(OTHER, M.lostWords(ledd, c)), unsure: M.judge(second, c, false) }; };
const sources = M.numbered("Opplæringslova § 4-5", ledd, [{ key: "ref:a", label: "Opplæringsforskrifta § 2-2", text: OTHER }]);
const answer = body => M.readAnswer("Her er svaret:\n```json\n" + JSON.stringify({ lovlab: 1, paragraf: "s", modell: "En modell 1", ...body }) + "\n```", "s", sources);
const find = (kilde, sitat) => answer({ funn: [{ kilde, sitat, virkning: "Noe skjer.", vurdering: "må endres" }] });
console.log(JSON.stringify({
  split: { n: ledd.length, sure, wrong: M.split(TEXT, 5).sure }, untouched: tried(() => {}), more: tried(r => { r[1].words = r[1].words.replace("12", "15"); }), first_gone: tried(r => r.slice(1)), second_gone: tried(r => r.filter(x => x.from !== 2)),
  new_first: tried(r => [{ from: null, words: "Helt nytt ledd." }, ...r]), emptied: tried(r => { r[1].words = "  "; }), point_gone: tried(r => { r[2].words = r[2].words.replace("\nb. foreldrebetaling", ""); }), power_gone: tried(r => { r[3].words = "Kommunen gir reglane."; }), repealed: tried(() => []),
  align: M.align(ledd, [ledd[0], "Noko heilt anna om fjell og fjord.", ledd[1].replace("12", "15"), ledd[3]]).map(r => r.from), rebuilt: M.diff(TEXT, OTHER).filter(p => p[0] !== "gone").map(p => p[1]).join("") === OTHER,
  good: find("K2", "dei tolv  timane"), brackets: find("[K2]", "Dei tolv timane"), madeup: find("K2", "dei femten timane"), short: find("K2", "dei"), nowhere: find("K9", "dei tolv timane"),
  idea: answer({ forslag: [{ navn: "Kortere", ledd: ["Kommunen skal ha tilbod."], for: "a", mot: "b", kilder: ["K1"] }, { navn: "Uten kilde", ledd: ["x"], kilder: [] }] }), other_section: M.readAnswer(JSON.stringify({ paragraf: "annen", funn: [] }), "s", sources), chat: M.readAnswer("Hei, det ser fint ut!", "s", sources), broken: M.readAnswer('{"funn": [', "s", sources), nothing: answer({ funn: "x" }),
}));
