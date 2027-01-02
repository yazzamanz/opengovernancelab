// Runs the notices by e-mail outside Netlify, with a store, a mailbox and a GitHub that are only objects here. No network.
//   node tests/notices_run.mjs        prints one JSON object. Used by tests/test_notices.py.
import { handle as feedback } from "../netlify/functions/feedback.mjs";
import { handle as varsel } from "../netlify/functions/varsel.mjs";
import { noticesOn } from "../netlify/lib/kit.mjs";
import { WORKING, addressOf, expire, keyOf, look, round, stateOf } from "../netlify/lib/notices.mjs";

const REPO = "o/r", SITE = "https://portal.example", OUT = {};
const DEPLOYED = "a".repeat(40);
function world() {
  const kept = new Map(), mails = [], calls = [];
  let etag = 0;
  const w = { kept, mails, calls, broken: false, issue: { number: 7, state: "open", labels: [], comments: 0 }, timeline: [], comments: [], compare: "ahead", deployed: DEPLOYED, now: new Date("2026-12-24T12:00:00Z") };
  w.store = { get: async key => kept.has(key) ? structuredClone(kept.get(key)) : null, drop: async key => { kept.delete(key); }, keys: async prefix => [...kept.keys()].filter(k => k.startsWith(prefix)),
    put: async (key, value, tag) => { if (tag && kept.get(key)?.etag !== tag) return null; kept.set(key, { value: structuredClone(value), etag: "e" + ++etag }); return "e" + etag; } };
  w.send = async mail => { if (w.broken) throw new Error("mailbox down"); mails.push(mail); if (w.onSend) await w.onSend(); };
  w.github = async (path, init = {}) => {
    if (init.method) { calls.push({ method: init.method, path, body: init.body ? JSON.parse(init.body) : null }); if (w.refuses) throw new Error("no"); return {}; }
    if (path.includes("/timeline")) return w.timeline;
    if (path.includes("/comments")) return w.comments;
    if (path.includes("/pulls/")) return { merge_commit_sha: "b".repeat(40) };
    if (path.includes("/compare/")) return { status: w.compare };
    return w.issue;
  };
  Object.assign(w, { on: true, site: SITE, repo: REPO });
  w.token = () => w.store.keys("case/").then(keys => keys[0]?.slice(5));
  w.record = async () => (await w.store.get(keyOf(await w.token())))?.value;
  w.report = async (more, notices = async () => w) => {
    const sent = [], request = new Request(SITE + "/api/feedback", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ kind: "forslag", message: "Vis planene våre også.", ...more }) });
    const answer = await feedback(request, { GITHUB_FEEDBACK_TOKEN: "t" }, async (url, init) => { if (!init.method) return { ok: true, status: 200, json: async () => [] }; sent.push(init.body); return { ok: true, status: 201, json: async () => ({ number: 7, html_url: "https://github.com/o/r/issues/7" }) }; }, notices);
    return { status: answer.status, body: await answer.json(), sent };
  };
  w.page = async (fields, token) => {
    const n = token ?? await w.token(), request = fields ? new Request(`${SITE}/api/varsel?n=${n}`, { method: "POST", body: new URLSearchParams(fields).toString(), headers: { "content-type": "application/x-www-form-urlencoded" } }) : new Request(`${SITE}/api/varsel?n=${n}`);
    const answer = await varsel(request, w);
    return { status: answer.status, html: await answer.text(), policy: answer.headers.get("content-security-policy") };
  };
  w.look = async () => look(await w.token(), w);
  return w;
}
const YES = { email: "leser@example.no", questions: "ja" };
const merged = (body = "Closes #7", repo = REPO, at = "2026-12-24") => ({ event: "cross-referenced", source: { issue: { number: 12, body, pull_request: { merged_at: at }, repository: { full_name: repo } } } });
const confirmed = async more => { const w = world(); await w.report({ ...YES, ...more }); await w.page({ action: "confirm" }); w.mails.length = 0; w.calls.length = 0; return w; };

OUT.addresses = Object.fromEntries(["leser@example.no", "a.b+c@d.no", "kari", "a@b", "a@b.no\r\nBcc: x@y.no", "a b@c.no", "<a@b.no>", "a@b.no,c@d.no", "x".repeat(65) + "@b.no"].map(a => [a, addressOf(a)]));
{ const w = world(); OUT.signup = { ...await w.report(YES), mails: w.mails, record: await w.record() }; OUT.opened = await w.page(); OUT.openedKept = await w.record(); OUT.unconfirmed = await w.look();
  w.issue.labels = [{ name: WORKING }]; OUT.unconfirmedMails = (await w.look(), w.mails.length); OUT.confirm = { ...await w.page({ action: "confirm" }), calls: w.calls, record: await w.record() }; }
{ const w = world(); OUT.wrong = { ...await w.report({ email: "ikke en adresse" }), mails: w.mails.length }; OUT.off = await w.report(YES, async () => null); w.on = false; OUT.offMailbox = { ...await w.report(YES), kept: w.kept.size }; w.on = true; w.broken = true; OUT.down = { ...await w.report(YES), kept: await w.store.keys("case/") }; OUT.plain = await world().report({}); }
{ const w = world(); const got = []; for (let i = 0; i < 4; i += 1) got.push((await w.report(YES)).body.notice); OUT.flood = got; }
{ const w = await confirmed(), steps = []; const step = async () => steps.push([await w.look(), ...w.mails.splice(0).map(m => m.subject)]);
  await step(); w.issue.labels = [{ name: WORKING }]; await step(); await step(); w.issue.state = "closed"; w.timeline = [merged()]; w.compare = "behind"; await step(); w.compare = "ahead"; w.onSend = () => { OUT.liveText = w.mails.at(-1).text; }; await step();
  OUT.steps = steps; OUT.left = await w.store.keys("case/"); }
{ const w = world(), closed = { number: 7, state: "closed", labels: [] }, of = async (timeline, compare = "ahead", deployed = DEPLOYED) => { w.timeline = timeline; w.compare = compare; return stateOf(closed, { ...w, deployed }); };
  OUT.states = { reason: await of([]), stranger: await of([merged("Closes #7", "evil/r")]), mention: await of([merged("See #7")]), other: await of([merged("Closes #77")]), unmerged: await of([merged("Closes #7", REPO, null)]), unknown: await of([merged()], "ahead", null), diverged: await of([merged()], "diverged"), live: await of([merged("Fixes #7")]) }; }
{ const MARK = '<!-- question-to-reporter model="Prøvemodell 1.0" -->', ask = (id, who, body) => ({ id, author_association: who, body, created_at: "2026-12-24T23:30:00Z" }), w = await confirmed(); w.issue.comments = 4;
  w.comments = [ask(1, "NONE", MARK + "\nFra en fremmed?"), ask(2, "OWNER", "Bare en kommentar"), ask(4, "OWNER", "<!-- question-to-reporter -->\nUten modell?"), ask(5, "OWNER", '<!-- question-to-reporter model="" -->\nTom modell?'), ask(3, "OWNER", MARK + "\nHvilken plan mener du? <b>\n\n---\n_Generated by [Claude Code](https://claude.ai/code)_")];
  OUT.asked = [await w.look(), w.mails.splice(0), await w.look(), w.mails.length]; OUT.questionPage = await w.page(); OUT.empty = (await w.page({ action: "answer", answer: " " })).status;
  OUT.answer = { ...await w.page({ action: "answer", answer: "Planen for 2027. @noen #1\n~~~~\n**ut**" }), calls: w.calls.splice(0) }; OUT.twice = { ...await w.page({ action: "answer", answer: "en gang til" }), calls: w.calls.length };
  const no = await confirmed({ questions: "" }); no.issue.comments = 4; no.comments = w.comments; OUT.notAsked = [await no.look(), no.mails.length]; }
{ const w = await confirmed(), token = await w.token(); w.refuses = true; OUT.stop = { ...await w.page({ action: "stop" }), kept: await w.store.keys("case/") }; OUT.after = (await w.page(null, token)).status; OUT.guess = (await w.page(null, "f".repeat(48))).status; OUT.odd = (await w.page(null, "../day")).status;
  const one = await confirmed(); OUT.oneClick = [(await one.page({ "List-Unsubscribe": "One-Click" })).status, await one.store.keys("case/")]; }
{ const w = await confirmed(); w.issue.labels = [{ name: WORKING }]; w.broken = true; const failed = await round(w); w.broken = false; OUT.again = [failed, await round(w), w.mails.length];
  const s = await confirmed(); s.issue.labels = [{ name: WORKING }]; const github = s.github; s.github = async (...a) => { const got = await github(...a); s.kept.clear(); return got; }; OUT.race = [await s.look(), s.mails.length, s.kept.size]; }
{ const w = world(); await w.report(YES); w.now = new Date("2027-01-02T12:00:00Z"); OUT.old = [await round(w), w.kept.size]; const y = await confirmed(); y.now = new Date("2028-01-02T12:00:00Z"); OUT.year = [await round(y), y.kept.size];
  const m = await confirmed(); m.on = false; m.send = null; const token = await m.token(); OUT.noMailbox = { young: await expire(m), page: await m.page(), confirm: await m.page({ action: "answer", answer: "et svar" }), calls: m.calls.length, stop: await m.page({ action: "stop" }), kept: await m.store.keys("case/") };
  const o = await confirmed(); o.now = new Date("2028-01-02T12:00:00Z"); OUT.noMailboxOld = [await expire(o), o.kept.size]; }
{ const env = { NOTICE_SMTP_USER: "u", NOTICE_SMTP_PASSWORD: "p", GITHUB_FEEDBACK_TOKEN: "t", URL: SITE }, at = context => ({ deploy: { context } });
  OUT.on = { production: noticesOn(env, at("production")), preview: noticesOn(env, at("deploy-preview")), nothing: noticesOn({}, at("production")), noContext: noticesOn(env, undefined) }; }
console.log(JSON.stringify(OUT));
