// The counter of page views at /api/teller (issue #839). What it counts, and what it never keeps, is in ../lib/teller.mjs.
import { reverse } from "node:dns/promises";
import { getStore } from "@netlify/blobs";
import { handle } from "../lib/teller.mjs";

function store() {
  const blobs = getStore({ name: "teller", region: "eu-central-1", consistency: "strong" });   // Frankfurt; without the region it is the USA
  return {
    get: async key => { const found = await blobs.getWithMetadata(key, { type: "json" }); return found ? { value: found.data, etag: found.etag } : null; },
    put: async (key, value, etag) => (await blobs.setJSON(key, value, etag ? { onlyIfMatch: etag } : { onlyIfNew: true })).modified,
    keys: async prefix => (await blobs.list({ prefix })).blobs.map(blob => blob.key),
  };
}
export default (request, context) => handle(request, { country: context.geo?.country?.code, ip: context.ip, namesOf: reverse, store: store() });
// The limit is Netlify's own: at most 60 requests a minute from one place, so that nobody can fill the counter with a script.
export const config = { path: "/api/teller", rateLimit: { windowLimit: 60, windowSize: 60, aggregateBy: ["ip", "domain"] } };
