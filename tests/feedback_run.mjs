// Runs the feedback function outside Netlify.  node tests/feedback_run.mjs <cases.json>
// Each case: { report | raw, method?, token?, github?, host? }. Prints one JSON line per case with what the function answered
// and what it sent to GitHub. Used by tests/test_feedback_function.py.
import { readFileSync } from "node:fs";
import { handle, issueFor } from "../netlify/functions/feedback.mjs";

for (const one of JSON.parse(readFileSync(process.argv[2], "utf8"))) {
  const sent = [];
  const github = async (url, init) => {
    if (!init.method) {   // the function looks at the newest reports before it writes one
      if (one.github === "down") throw new Error("down");
      const at = new Date(Date.now() - (one.minutesAgo ?? 5) * 60000).toISOString();
      return { ok: one.github !== "refuses", status: one.github === "refuses" ? 403 : 200, json: async () => Array.from({ length: one.newest ?? 0 }, () => ({ created_at: at })) };
    }
    sent.push({ url, authorization: init.headers.authorization, body: JSON.parse(init.body) });
    if (one.github === "down") throw new Error("down");
    if (one.github === "refuses") return { ok: false, status: 403, json: async () => ({ message: "secret detail from GitHub" }) };
    return { ok: true, status: 201, json: async () => ({ number: 7, html_url: "https://github.com/o/r/issues/7" }) };
  };
  const request = new Request(`https://${one.host || "portal.example"}/api/feedback`, { method: one.method || "POST",
    headers: { "content-type": one.contentType ?? "application/json", ...(one.fetchSite ? { "sec-fetch-site": one.fetchSite } : {}) },
    body: (one.method || "POST") === "POST" ? (one.raw ?? JSON.stringify(one.report)) : undefined });
  const env = { GITHUB_FEEDBACK_TOKEN: one.token === undefined ? "t0ken" : one.token, FEEDBACK_REPO: one.repo };
  const answer = await handle(request, env, github);
  console.log(JSON.stringify({ status: answer.status, body: await answer.json(), sent,
                               issue: one.report ? (() => { try { return issueFor(one.report, new Date("2026-12-20T12:00:00Z")); } catch (error) { return { threw: String(error) }; } })() : null }));
}
