// Runs the page's own rules for several laws at once in Lovlab, without a page. Prints one JSON object.
const fs = require("fs"), path = require("path"), src = f => fs.readFileSync(path.join(__dirname, "..", "site", "portal", "src", f), "utf8");
const [M, F] = new Function(src("lab_model.js") + src("lab_field_model.js") + "\nreturn [labModel, labFieldModel];")();
const section = (id, document, text) => ({ id, name: document + " " + id, document: { id: document }, text, ledd: text.split("\n").length });
// Alkoholloven § 1-7b and § 1-7c and serveringsloven § 6, one ledd of each, and two that are like nothing else.
const vandel = (who, years) => "Ved vurderingen av " + who + " vandel etter første ledd kan det ikke tas hensyn til forhold som er eldre enn " + years + " år.";
const sections = [section("a1", "A", "Kravene i § 1-7 nr. 3 gjelder.\n" + vandel("bevillingshavers og andre personers", "10")), section("a2", "A", vandel("styrers og stedfortreders", "10")), section("b1", "B", vandel("bevillingshavers og andre personers", "fem")),
  section("b2", "B", "Departementet kan gi forskrift om gebyr, regnskap, vakthold og åpningstid.")];
const found = F.pairs(sections), brief = p => [p.a.section, p.b.section, p.across, p.differ, p.a.numbers, p.b.numbers];
const change = (s, edit) => { const base = M.split(s.text, s.ledd).ledd, rows = edit(base.map((words, i) => ({ from: i + 1, words }))); return { id: s.id, name: "§ " + s.id, law: "lov " + s.document.id, change: M.changeOf(base, rows) }; };
const left = parts => F.left(found, new Map(parts.map(p => [p.id, p]))).map(x => ({ at: x.other.section, now: x.numbers, agrees: x.agrees }));
const five = change(sections[0], rows => rows.map(r => ({ ...r, words: r.words.replace("10 år", "fem år") }))), other = change(sections[0], rows => [{ from: 1, words: "Noe annet gjelder." }, rows[1]]), gone = change(sections[0], () => []), second = change(sections[1], rows => [{ from: 1, words: rows[0].words.replace("10 år", "sju år") }]);
const sources = F.numbered(sections), read = body => F.readAnswer(typeof body === "string" ? body : "Vi ble enige.\n```json\n" + JSON.stringify({ lovlab: 2, modell: "Modell 1", ...body }) + "\n```", sources);
const pack = F.pack({ way: "talk", goal: "Samme krav", sources, amended: F.amendment([five]), writtenBy: "Forslag fra KI, Modell 1", date: "26.12.2026" });
// The law's name in the amending text, from its id: forvaltningsloven has no number in Lovdata's packs, kommuneloven has one.
const NAMED = [["law:1967-02-10-0", "Forvaltningsloven"], ["law:1967-02-10", "Forvaltningsloven"], ["law:2018-06-22-83", "Kommuneloven"], ["forskrift:2006-12-15-1456", "Byggesaksforskriften"], ["law:2018-13-01-1", "Rar"], ["x:1", "Annet"]];
const asAmended = (id, name) => F.amendment([{ ...five, law: F.lawName(id, name).formal }]);
console.log(JSON.stringify({
  named: NAMED.map(([id, name]) => F.lawName(id, name)), amended_named: NAMED.map(([id, name]) => asAmended(id, name)), no_number_note: F.noNumberNote(F.lawName(...NAMED[0]).formal),
  numbers: ["etter § 1-7 b og §§ 3 til 5 første ledd", "(2) Innen to uker, 22 prosent og 4,7 liter", "lov 2. juni 1989 nr. 27 kapittel 4", "gruppe 3 er forbudt under 20 år"].map(F.numbersOf),
  pairs: found.map(brief), left_five: left([five]), left_other: left([other]), left_gone: left([gone]), left_both: left([five, second]),
  find: F.find(sections, "vandel").map(x => x.section), find_two: F.find(sections, "gebyr vakthold").map(x => x.section), find_none: F.find(sections, "  "),
  one: F.amendment([five]), two: F.amendment([five, change(sections[2], () => [])]), none: F.amendment([change(sections[1], rows => rows)]),
  pack: { goal: pack.includes("Målet mitt: Samme krav"), mark: pack.includes("Forslag fra KI, Modell 1"), all: sections.every(s => pack.includes(s.text)), names: pack.match(/^\[K\d\] .*$/gm) },
  good: read({ funn: [{ kilde: "[k3]", sitat: "eldre enn fem år", virkning: "Fem år her." }], forslag: [{ navn: "Samme krav", endringer: [{ kilde: "K1", ledd: ["Nytt første.", "Nytt andre."] }, { kilde: "K4", opphevet: true }], for: "Likt", mot: "Strengt" }], mangler: ["Antall saker"] }),
  bad: read({ funn: [{ kilde: "K1", sitat: "står ingen steder", virkning: "Oppdiktet" }, { kilde: "K9", sitat: "eldre enn fem år", virkning: "Ukjent kilde" }, { kilde: "K1", sitat: "år", virkning: "Kort" }, { kilde: "K1" }],
    forslag: [{ navn: "Halvt", endringer: [{ kilde: "K1", ledd: ["Nytt."] }, { kilde: "K9", ledd: ["Nytt."] }] }, { navn: "Uten tekst", endringer: [{ kilde: "K1" }] }, { navn: "To ganger", endringer: [{ kilde: "K1", ledd: ["a"] }, { kilde: "K1", ledd: ["b"] }] }, { navn: "Ingenting" }] }),
  wrong: [read("bare prat"), read("{ikke json}"), read({}), read({ lovlab: 1, paragraf: "x" })].map(r => r.error),
}));
