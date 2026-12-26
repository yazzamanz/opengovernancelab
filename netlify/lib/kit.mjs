// What the notices need from the outside: the private store, the mailbox and GitHub (issue #609). The packages are loaded only here
// and only when notices are on, so the rest runs, and is tested, without them.
//
// What the host must have set, for the production context only:
//   NOTICE_SMTP_USER       the mailbox the notices are sent from
//   NOTICE_SMTP_PASSWORD   an app password for it. It is the owner's to make. It is never in the repository.
//   NOTICE_SMTP_HOST       optional; default smtp.gmail.com
// Without them, or outside production, notices are off, nothing is sent and the page does not offer them. A deploy preview shares the
// store with production, and it runs code nobody has approved yet: it must never have these.
export const DEFAULT_REPO = "yazzamanz/opengovernancelab";
export const repoOf = env => (/^[\w.-]+\/[\w.-]+$/.test(env.FEEDBACK_REPO || "") ? env.FEEDBACK_REPO : DEFAULT_REPO);
export const noticesOn = (env, context) => Boolean(context?.deploy?.context === "production" && env.NOTICE_SMTP_USER && env.NOTICE_SMTP_PASSWORD && env.GITHUB_FEEDBACK_TOKEN && env.URL);

export const githubOf = (env, fetcher = fetch) => async (path, init = {}) => {
  const answer = await fetcher("https://api.github.com" + path, { ...init, headers: { authorization: `Bearer ${env.GITHUB_FEEDBACK_TOKEN}`, accept: "application/vnd.github+json",
    "user-agent": "portal-feedback", "x-github-api-version": "2022-11-28", ...(init.body ? { "content-type": "application/json" } : {}) } });
  if (!answer.ok) throw new Error(`GitHub answered ${answer.status}`);
  return answer.status === 204 ? null : answer.json();
};

/**
 * The store and GitHub, on the published site only, and with a mailbox also `send`. When the mailbox has been taken away the rest is
 * still there, so that a person can stop the notices and an address that is too old is deleted. `on` says which it is.
 */
export async function kitOf(env, context) {
  if (context?.deploy?.context !== "production" || !env.URL) return null;
  const on = noticesOn(env, context), { getStore } = await import("@netlify/blobs");
  const blobs = getStore({ name: "notices", region: "eu-central-1", consistency: "strong" });   // Frankfurt; without the region it is the USA
  const post = on && (await import("nodemailer")).default.createTransport({ host: env.NOTICE_SMTP_HOST || "smtp.gmail.com", port: 465, secure: true,
    auth: { user: env.NOTICE_SMTP_USER, pass: env.NOTICE_SMTP_PASSWORD }, connectionTimeout: 8000, greetingTimeout: 8000, socketTimeout: 8000 });
  return {
    on, site: env.URL.replace(/\/$/, ""), repo: repoOf(env), github: githubOf(env),
    store: {
      get: async key => { const found = await blobs.getWithMetadata(key, { type: "json" }); return found ? { value: found.data, etag: found.etag } : null; },
      // With an etag it writes only over that version. Answers with the new etag, or null when somebody was there first:
      // the store says "not modified" when it was changed, and 404 when it was deleted.
      put: async (key, value, etag) => {
        try { const done = await blobs.setJSON(key, value, etag ? { onlyIfMatch: etag } : {}); return done.modified === false ? null : done.etag; }
        catch (error) { if (etag && error.status === 404) return null; throw error; }
      },
      drop: key => blobs.delete(key),
      keys: async prefix => (await blobs.list({ prefix })).blobs.map(blob => blob.key),
    },
    send: on ? ({ to, subject, text, stop }) => post.sendMail({ from: { name: "Forvaltningstvilling Norge", address: env.NOTICE_SMTP_USER }, to, subject, text,
      headers: { "List-Unsubscribe": `<${stop}>`, "List-Unsubscribe-Post": "List-Unsubscribe=One-Click", "Auto-Submitted": "auto-generated" } }) : null,
  };
}
