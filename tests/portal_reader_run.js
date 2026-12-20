// Runs the portal's own reader (site/portal/reader.js) over an exported folder, outside a browser.
//   node tests/portal_reader_run.js <reader.js> <folder with data/> <requests.json>
// Prints one JSON line per request: what staticApi answered. Used by tests/test_portal_reader.py.
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const [readerFile, folder, requestsFile] = process.argv.slice(2);
const fetched = [];
function fetchFile(url) {
  fetched.push(String(url));
  if (/^[a-z]+:\/\//i.test(String(url)) || String(url).startsWith("/")) return Promise.resolve({ ok: false, status: 404, headers: { get: () => "" }, json: async () => ({}) });
  const file = path.join(folder, String(url));
  if (!fs.existsSync(file)) return Promise.resolve({ ok: false, status: 404, headers: { get: () => "" }, json: async () => ({}) });
  const text = fs.readFileSync(file, "utf8");
  return Promise.resolve({ ok: true, status: 200, headers: { get: () => "application/json" }, json: async () => JSON.parse(text) });
}
const context = vm.createContext({ fetch: fetchFile, URLSearchParams, console, module: { exports: {} } });
vm.runInContext(fs.readFileSync(readerFile, "utf8"), context, { filename: readerFile });
const { api } = context.module.exports;
(async () => {
  for (const [route, params] of JSON.parse(fs.readFileSync(requestsFile, "utf8"))) {
    let out;
    try { out = { ok: true, body: await api(route, params) }; } catch (error) { out = { ok: false, error: String(error.message) }; }
    process.stdout.write(JSON.stringify(out) + "\n");
  }
  process.stdout.write(JSON.stringify({ fetched_outside_the_folder: fetched.filter(u => /^[a-z]+:\/\//i.test(u) || u.startsWith("/")) }) + "\n");
})();
