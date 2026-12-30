// Runs one of the portal's view functions outside a browser, with a small stand-in for the page's DOM.
//   node tests/portal_view_run.js <site/portal/src> <function name> <argument.json>
// Loads the parts the views share (listed below), calls the function with the argument
// (or, when the argument is {"__args": [...]}, with those arguments in order),
// and prints the node it returns as JSON: {tag, attrs, children}, with text as plain strings. Nothing is fetched.
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const [src, name, argumentFile] = process.argv.slice(2);

class Element {
  constructor(tag) { this.tag = tag; this.attrs = {}; this.children = []; this.nodeType = 1; this.className = ""; }
  setAttribute(key, value) { this.attrs[key] = String(value); }
  getAttribute(key) { return key in this.attrs ? this.attrs[key] : null; }
  querySelectorAll(tag) { return this.children.flatMap(c => c.nodeType === 1 ? [...(c.tag === tag ? [c] : []), ...c.querySelectorAll(tag)] : []); }   // by tag name only
  append(...nodes) { this.children.push(...nodes); }
  get childNodes() { return this.children; }
  replaceChildren(...nodes) { this.children = nodes; }
  addEventListener() {}
  set textContent(words) { this.children = [document.createTextNode(words)]; }
  set value(words) { this.given = words; }
  get value() { if (this.given !== undefined) return this.given; const chosen = this.children.find(o => "selected" in (o.attrs || {})) || this.children[0]; return this.attrs.value !== undefined ? this.attrs.value : chosen && chosen.attrs ? chosen.attrs.value : ""; }   // a select's chosen option
}
const document = {
  createElement: tag => new Element(tag), createElementNS: (ns, tag) => new Element(tag),
  createTextNode: text => ({ nodeType: 3, text: String(text) }),
  getElementById: () => new Element("div"), querySelector: () => null,
};
const plain = node => Array.isArray(node) ? { tag: "", attrs: {}, children: node.filter(Boolean).flat(Infinity).filter(Boolean).map(plain) } : typeof node === "string" ? node : node.nodeType === 3 ? node.text   // append() takes a string as a text node, as the DOM does
  : { tag: node.tag, attrs: { ...node.attrs, ...(node.className ? { class: node.className } : {}) }, children: node.children.map(plain) };

const context = vm.createContext({ document, console, location: { hash: "" } });
// The parts the views share, one to a line, so that two changes that each add a part seldom meet (issue #620).
const code = [
  "core.js",
  "front.js",
  "spelling.js",
  "words.js",
  "find.js",
  "ownpages.js",
  "history.js",
  "earlierlaw.js",
  "lists.js",
  "dutyservices.js",
  "outdated.js",
  "ki.js",
  "explorer.js",
  "faults.js",
  "faults_picture.js",
  "power.js",
  "appeals.js",
  "services.js",
  "services_picture.js",
  "localservices.js",
  "buildbasis.js",
  "checklists.js",
  "prototypes.js",
  "formpreview.js",
  "solutions.js",
  "kommune.js",
  "meetings.js",
  "storting.js",
  "hearings.js",
  "workbench_ways.js",
  "workbench_hearing.js",
  "brief.js",
  "coming.js",
  "lawchanges.js",
  "lawpicture.js",
  "pyramid_money.js",
  "budget_river.js",
  "twin_time.js",
  "law_stack.js",
  "explore.js",
  "consequence.js",
  "decision.js",
  "quality.js",
  "country.js",
  "kept.js",
  "meeting.js",
  "ministry_issues.js",
  "ministry_work.js",
  "ministry.js",
  "production.js",
  "kostra.js",
  "kostraparts.js",
  "topics.js",
].map(part => fs.readFileSync(path.join(src, part), "utf8")).join("\n;\n");
const argument = JSON.parse(fs.readFileSync(argumentFile, "utf8"));
context.__argument = argument;
const node = vm.runInContext(code + "\n;\n" + name + "(...(__argument && Array.isArray(__argument.__args) ? __argument.__args : [__argument]));", context, { filename: name });
process.stdout.write(JSON.stringify(node === null ? null : plain(node)) + "\n");   // null: the view shows nothing
