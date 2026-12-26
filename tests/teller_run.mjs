// Runs the counter of page views outside Netlify.  node tests/teller_run.mjs <cases.json>
// Each case: { requests: [{ body | raw, method?, country?, ip?, agent?, fetchSite?, now?, names? }], busy? }. All requests of a case share one
// store. Prints one JSON line per case: the answers, what the store holds afterwards, and the addresses that were looked up.
import { readFileSync } from "node:fs";
import { handle, PAGES, weekOf, dayIn } from "../netlify/lib/teller.mjs";

for (const one of JSON.parse(readFileSync(process.argv[2], "utf8"))) {
  if (one.pages) { console.log(JSON.stringify(PAGES)); continue; }
  if (one.days) { console.log(JSON.stringify(one.days.map(d => weekOf(d)))); continue; }
  if (one.at) { console.log(JSON.stringify(one.at.map(d => dayIn(new Date(d))))); continue; }
  const kept = new Map(Object.entries(one.kept || {}).map(([key, value]) => [key, { value, etag: "0" }])), asked = [];
  let turn = 0;
  const store = {
    get: async key => { await null; return kept.has(key) ? structuredClone(kept.get(key)) : null; },
    put: async (key, value, etag) => { await null; if ((kept.has(key) ? kept.get(key).etag : null) !== etag) return false; kept.set(key, { value, etag: String(++turn) }); return true; },
    keys: async prefix => [...kept.keys()].filter(key => key.startsWith(prefix)),
  };
  const ask = async r => {
    const method = r.method || "POST";
    const request = new Request("https://portal.example/api/teller", { method, headers: { "content-type": "application/json", "user-agent": r.agent ?? "Mozilla/5.0 (Windows NT 10.0) Firefox/140.0", ...(r.fetchSite === null ? {} : { "sec-fetch-site": r.fetchSite || "same-origin" }) },
      body: method === "POST" ? r.raw ?? JSON.stringify(r.body) : undefined });
    const namesOf = async ip => { asked.push(ip); if (!r.names) throw new Error("ENOTFOUND"); return r.names; };
    const answer = await handle(request, { country: r.country === undefined ? "NO" : r.country, ip: r.ip, namesOf, store, now: new Date(r.now || "2026-12-28T12:00:00Z") });
    const text = await answer.text();
    return { status: answer.status, body: text ? JSON.parse(text) : null };
  };
  const answers = one.together ? await Promise.all(one.requests.map(ask)) : [];
  if (!one.together) for (const r of one.requests) answers.push(await ask(r));
  console.log(JSON.stringify({ answers, kept: Object.fromEntries([...kept].map(([key, { value }]) => [key, value])), asked }));
}
