// Presses the feedback function of a given checkout: node fn.mjs /path/to/feedback.mjs
const mod = await import(process.argv[2]);
const { issueFor, handle, KINDS, AREAS } = mod;
const GOOD = { kind: "forslag", message: "Dette er en melding med nok ord.", page: "#lab", view: "Lovlab", build: "b0123456789abcdef" };
const out = [];
const say = (name, ok, extra = "") => out.push((ok ? "ok   " : "FAIL ") + name + (extra ? "  " + extra : ""));
const before = body => body.slice(0, body.search(/^~{4,}text$/m));
const fenceOf = body => (/^(~{4,})text$/m.exec(body) || [])[1];
const closes = body => { const f = fenceOf(body); const lines = body.split("\n"); const open = lines.indexOf(f + "text"); const close = lines.indexOf(f, open + 1); return close === lines.length - 1 && !lines.slice(open + 1, close).some(l => /^~+\s*$/.test(l) && l.trim().length >= f.length); };

// area
for (const bad of ["- Slag: x\n@noen", "__proto__", "constructor", "toString", "hasOwnProperty", "LAB", " lab", "lab ", "#12", "<b>", ""]) {
  const r = issueFor({ ...GOOD, area: bad });
  say("area " + JSON.stringify(bad) + " leaves no line", !r.error && !/Område/.test(r.body) && !before(r.body).includes("@noen"));
}
if (AREAS) for (const key of Object.keys(AREAS)) { const r = issueFor({ ...GOOD, area: key }); say("area " + key, before(r.body).split("\n").includes("- Område: " + AREAS[key])); }
for (const v of [{ a: 1 }, ["lab"], 5, true]) { const r = issueFor({ ...GOOD, area: v }); say("area non-text " + JSON.stringify(v) + " refused", !!r.error); }

// nothing from the request outside the block
const marks = { message: "MSGMARK @alice #77 https://ex.invalid", page: "PAGEMARK @bob #78", view: "VIEWMARK @carol #79", made_by: "MADEMARK @dave #80", patch: "diff --git a/x b/x\nPATCHMARK @erin #81\n~~~~~~~~\n# heading\n- Slag: Feil", issue: "127", licence: "apache-2.0" };
for (const kind of Object.keys(KINDS)) {
  const r = issueFor({ ...GOOD, ...marks, kind, area: "lab" });
  if (r.error) { say("kind " + kind + " taken", false, r.error); continue; }
  const b = before(r.body);
  say("kind " + kind + ": no request text before the block", !/MARK|@alice|@bob|@carol|@dave|@erin|ex\.invalid/.test(b));
  say("kind " + kind + ": no # before the block", !b.includes("#"), JSON.stringify(b.match(/.*#.*/g)));
  say("kind " + kind + ": no @ before the block", !b.includes("@"));
  say("kind " + kind + ": block closes last and nothing inside closes it", closes(r.body), "fence " + fenceOf(r.body).length);
  say("kind " + kind + ": title has no @ # / :// ", !/[@#]|:\/\//.test(r.title.replace("[Portalen]", "")), r.title);
  say("kind " + kind + ": labels", JSON.stringify(r.labels) === JSON.stringify(["feedback", "feedback:" + kind]), JSON.stringify(r.labels));
  say("kind " + kind + ": body under 65536", r.body.length < 65536, String(r.body.length));
}
// bidrag specifics (only where the kind exists)
if (KINDS.bidrag) {
  const P = "diff --git a/a b/a\n+x\n";
  const base = { kind: "bidrag", patch: P, licence: "apache-2.0", page: "#bidra", view: "Bidra" };
  say("bidrag taken with no message", !issueFor(base).error, issueFor(base).error || "");
  say("bidrag without licence refused", !!issueFor({ ...base, licence: "" }).error);
  say("bidrag licence 'Apache-2.0' (other case) refused", !!issueFor({ ...base, licence: "Apache-2.0" }).error);
  say("bidrag without diff refused", !!issueFor({ ...base, patch: "rm -rf /" }).error);
  say("bidrag 'diff --git' mid-line refused", !!issueFor({ ...base, patch: "x diff --git a b" }).error);
  const big = P + "+" + "y".repeat(60000);
  say("bidrag over 60000 refused", !!issueFor({ ...base, patch: big }).error);
  const edge = issueFor({ ...base, patch: P + "+" + "y".repeat(60000 - P.length - 1), message: "m".repeat(4000), page: "p".repeat(400), view: "v".repeat(300), made_by: "w".repeat(200) });
  say("bidrag at every limit fits an issue (65536)", !edge.error && edge.body.length <= 65536, edge.error || String(edge.body.length));
  for (const n of ["0", "012", "123456", "12a", " 12", "12 ", "#12", "-1", "1e3", "１２"]) { const r = issueFor({ ...base, issue: n }); say("issue " + JSON.stringify(n) + " not written", !r.error && !/Gjelder sak/.test(r.body) && /uten saksnummer/.test(r.title), r.title); }
  const r127 = issueFor({ ...base, issue: "127" }); say("issue 127 inside the block only, no #", !before(r127.body).includes("127") && !r127.body.includes("#127") && /sak 127/.test(r127.title), r127.title);
  const tild = issueFor({ ...base, patch: P + "~~~~~~~~~~~~~~~~~~~~\n~~~text\n" + "~".repeat(500) + "\n" });
  say("patch with long runs of ~ cannot close the block", closes(tild.body), "fence " + fenceOf(tild.body).length);
  const bt = issueFor({ ...base, patch: P + "```\n</pre>\n<!-- -->\n<details>\n" });
  say("patch with backticks and html stays inside", closes(bt.body));
  const hidden = issueFor({ ...base, patch: P + "a‮b​c\u0000d\u001be" });
  say("unseen signs and control signs are taken out of the patch", !/[‮​\u0000\u001b]/.test(hidden.body));
  const tabs = issueFor({ ...base, patch: "diff --git a/a b/a\n+\tx  \n+y" });
  say("tabs and inner trailing spaces of the patch are kept", tabs.body.includes("+\tx  \n+y"));
  say("message kind with a patch field: patch not written", !issueFor({ ...GOOD, patch: P + "PATCHMARK" }).body.includes("PATCHMARK"));
}
// the handler
const req = (body, headers = {}, method = "POST") => new Request("https://x.invalid/api/feedback", { method, headers: { "content-type": "application/json", ...headers }, body: method === "POST" ? body : undefined });
const sent = [];
const fetcher = async (url, init) => { sent.push({ url, init }); return new Response(JSON.stringify({ number: 5, html_url: "https://github.com/o/r/issues/5" }), { status: 201 }); };
const call = async (r, env = { GITHUB_FEEDBACK_TOKEN: "t" }) => { const a = await handle(r, env, fetcher); return [a.status, await a.json()]; };
say("GET refused 405", (await call(req("", {}, "GET")))[0] === 405);
say("not JSON refused 415", (await call(req("x", { "content-type": "text/plain" })))[0] === 415);
say("cross-site refused 403", (await call(req(JSON.stringify(GOOD), { "sec-fetch-site": "cross-site" })))[0] === 403);
say("same-site (not same-origin) refused 403", (await call(req(JSON.stringify(GOOD), { "sec-fetch-site": "same-site" })))[0] === 403);
say("bad JSON 400", (await call(req("{")))[0] === 400);
say("no token 503 and nothing sent", (await call(req(JSON.stringify(GOOD)), {}))[0] === 503 && sent.length === 0);
const huge = await call(req(JSON.stringify({ ...GOOD, message: "x".repeat(200000) })));
say("200 000 signs refused 413", huge[0] === 413, String(huge[0]));
const okc = await call(req(JSON.stringify({ ...GOOD, area: "lab" })));
say("good report 201, one request to GitHub's issues only", okc[0] === 201 && sent.length === 1 && /^https:\/\/api\.github\.com\/repos\/[\w.-]+\/[\w.-]+\/issues$/.test(sent[0].url), sent.map(s => s.url).join(","));
say("answer carries number and url only", JSON.stringify(Object.keys(okc[1])) === '["number","url"]');
const failing = async () => new Response("secret detail", { status: 422 });
const f = await handle(req(JSON.stringify(GOOD)), { GITHUB_FEEDBACK_TOKEN: "t" }, failing); const fj = await f.json();
say("GitHub's refusal passes nothing on", f.status === 502 && !JSON.stringify(fj).includes("secret"));
console.log(out.join("\n"));
console.log("\n" + out.filter(l => l.startsWith("FAIL")).length + " failed of " + out.length);
