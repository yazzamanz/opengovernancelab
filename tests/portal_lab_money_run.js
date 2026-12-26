// Runs the page's own rules for the money tied to a section, without a page. Prints one JSON object.
const fs = require("fs"), path = require("path"), src = f => fs.readFileSync(path.join(__dirname, "..", "site", "portal", "src", f), "utf8");
const labMoney = new Function("el", src("lab_money.js") + "\nreturn labMoney;")(() => null);
const line = (chapter, post, before, now, more = {}) => ({ chapter, post, chapter_title: "C" + chapter, post_title: "P" + post, part: "ordinary", source_url: "https://www.stortinget.no/x", before, now, ...more });
const budget = { year_before: 2026, year: 2027, total: { before: 900, now: 1000 }, ministries: [{ ministry: "A-departementet", before: 300, now: 400 }, { ministry: "B-departementet", before: 1, now: 2 }],
  spending_lines: [line("0100", 1, 40, 50), line("0100", 2, 10, 0), line("0100", 90, 500, 500, { part: "loans_and_capital" }), line("0200", 1, 0, 10), line("0571", 60, 90, 100)] };
const tie = (id, more) => ({ id, document_id: "law:x", law_chapter: null, section_number: null, budget_chapter: "0100", chapter_title: "C0100", posts: null, why: "w", ...more });
const ties = [tie("whole"), tie("chapter", { law_chapter: "8", posts: [{ post: 2, title: "P2" }] }), tie("one", { section_number: "8-1", budget_chapter: "0200", posts: [{ post: 1, title: "Tilskudd, kan overføres" }] }), tie("other", { document_id: "law:y" })];
const find = number => labMoney.find({ document: "law:x", number, ministries: ["A-departementet"], levels: ["kommune", "kommune", "stat"], ties, budget }), few = f => f.own.map(o => [o.id, o.title, o.place, o.before, o.now]);
console.log(JSON.stringify({ one: few(find("8-1")), chapter: few(find("8-2")), other: few(find("80-1")), grants: find("1").grants.map(g => [g.place, g.now]), ministries: find("1").ministries.map(m => [m.title, m.now]),
  share: [labMoney.share(50, 1000), labMoney.share(5, 1000), labMoney.share(1, 1e9), labMoney.share(0, 10)], change: [labMoney.change({ before: 40, now: 50 }), labMoney.change({ before: 0, now: 10 })], tried: labMoney.tried(100, 10, 1000) }));
