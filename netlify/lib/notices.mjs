// Notices by e-mail to a person who sent in a report and asked for them (issue #609).
//
// A report becomes a public issue. The address never does: it is kept in a private store on the host, and only for as long
// as the case is open. What is here is the logic, with the store, the mail and GitHub given to it, so that it is tested
// without any of them. netlify/lib/kit.mjs has the real ones.
//
// The rules it holds:
// - Nothing but one confirmation is sent before the person has pressed a button on the page that mail links to. That mail holds
//   nothing the sender of the report wrote, so the form cannot be used to send words to a stranger.
// - At most MAILS_AN_ADDRESS confirmations a day to one address and MAILS_A_DAY in all.
// - The store is the only place the address is deleted from: a copy of each mail can stay in the mailbox it is sent from, and the
//   words to the person say so. "feedback-notice" and { on } are also read by the page #personvern (issue #640).
// - Every mail has a link that stops the notices and deletes the address. After the last notice of a case it is deleted anyway.
// - A question written by AI is sent only to a person who said yes to that, and says which model wrote it and when. A comment
//   that does not name the model is not sent.
// - An address that is too old is deleted also when the mailbox has been taken away (expire).
import { createHash, randomBytes } from "node:crypto";

export const MAILS_AN_ADDRESS = 3, MAILS_A_DAY = 100, MAX_QUESTIONS = 3, MAX_ANSWERS = 10;
export const UNCONFIRMED_DAYS = 7, LONGEST_DAYS = 365;
export const WORKING = "status:in-progress", MAY_ASK = "reporter:questions";
// A comment that starts with this is sent to the reporter: <!-- question-to-reporter model="Claude Opus 5.6" -->
const QUESTION_MARK = /^<!-- question-to-reporter model="([\p{L}\p{N}][\p{L}\p{N} ._()-]{1,59})" -->/u;
const TRUSTED = ["OWNER", "MEMBER", "COLLABORATOR"];   // anyone may comment on a public issue; only these may write to the reporter
const DAY = 86400000;

/** The address as it is kept, or null when it is not one. One line, no spaces, no quotes: it goes into a mail's header. */
export function addressOf(text) {
  const given = String(text ?? "").trim();
  return given.length <= 254 && /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@([A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,}$/.test(given) ? given : null;
}
export const isToken = text => /^[0-9a-f]{48}$/.test(String(text ?? ""));
export const keyOf = token => "case/" + token;
const linkTo = (site, token) => `${site}/api/varsel?n=${token}`;
const caseLine = (record, repo) => `Saken: https://github.com/${repo}/issues/${record.issue}`;

/** One mail in plain text. The way out stands in every one of them but the last, when the address is deleted anyway. */
export function letter(record, token, { site, repo }, subject, lines, last = false) {
  const stop = linkTo(site, token);
  return { to: record.email, subject: `Forvaltningstvilling Norge: ${subject}`, stop,
           text: [...lines, "", caseLine(record, repo), "", last ? "Dette er siste e-post om saken. Adressen din blir nå slettet fra varslingslisten. E-poster vi har sendt deg, kan bli liggende i postkassen vår."
                    : `Vil du ikke ha flere e-poster om saken? Stopp varslene her, så slettes adressen din fra varslingslisten: ${stop}`, "", "Forvaltningstvilling Norge er et privat initiativ og ikke en offentlig tjeneste."].join("\n") };
}

/** Keeps the address and sends the one mail that asks for a yes. Answers "confirm" when it is sent and "unavailable" when not. */
export async function subscribe({ email, questions, issue }, { store, send, site, repo, now = new Date() }) {
  const day = now.toISOString().slice(0, 10), who = createHash("sha256").update(email.toLowerCase()).digest("hex").slice(0, 16);
  const today = await store.keys(`day/${day}/`);
  if (today.length >= MAILS_A_DAY || today.filter(key => key.startsWith(`day/${day}/${who}/`)).length >= MAILS_AN_ADDRESS) return "unavailable";
  const token = randomBytes(24).toString("hex");
  const record = { email, issue, questions: Boolean(questions), confirmed: false, made: now.toISOString(), state: "received", asked: [], answers: 0 };
  await store.put(`day/${day}/${who}/${token.slice(0, 8)}`, {});
  await store.put(keyOf(token), record);
  try {
    await send(letter(record, token, { site, repo }, "bekreft at du vil ha varsel", [
      "Noen har bedt om varsel til denne adressen om en sak de har sendt inn på Forvaltningstvilling Norge.", "",
      `Er det deg? Bekreft her: ${linkTo(site, token)}`, "",
      `Er det ikke deg, trenger du ikke gjøre noe. Adressen slettes fra varslingslisten etter ${UNCONFIRMED_DAYS} dager, og du får ingen flere e-poster.`]));
  } catch (error) { await store.drop(keyOf(token)); throw error; }
  return "confirm";
}

const closes = (body, issue) => new RegExp(`\\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?\\s+#${issue}\\b`, "i").test(String(body ?? ""));

/**
 * Where a case stands, read from GitHub and from the site itself:
 *   received  open, nobody has taken it          working  open, with the label status:in-progress
 *   merged    a pull request that closes it is merged, and the site does not have it yet
 *   live      the commit the site was built from has that pull request in it
 *   closed    closed without such a pull request; the reason stands in the issue
 * `github(path)` answers with JSON. `deployed` is the commit the site was built from, or null when it does not say.
 */
export async function stateOf(issue, { github, repo, deployed }) {
  if (issue.state === "open") return issue.labels.some(label => (label.name ?? label) === WORKING) ? "working" : "received";
  const merged = [];
  for (let page = 1; page <= 5; page += 1) {
    const events = await github(`/repos/${repo}/issues/${issue.number}/timeline?per_page=100&page=${page}`);
    for (const event of events) {
      const from = event.event === "cross-referenced" ? event.source?.issue : null;
      // Only this repository's own merged pull requests count: anyone can mention an issue from somewhere else.
      if (from?.pull_request?.merged_at && from.repository?.full_name === repo && closes(from.body, issue.number)) merged.push(from.number);
    }
    if (events.length < 100) break;
  }
  if (!merged.length) return "closed";
  if (!deployed) return "merged";
  for (const number of new Set(merged)) {
    const { merge_commit_sha: commit } = await github(`/repos/${repo}/pulls/${number}`);
    const { status } = await github(`/repos/${repo}/compare/${commit}...${deployed}?per_page=1`);
    if (!["ahead", "identical"].includes(status)) return "merged";
  }
  return "live";
}

const SAID = {
  received: ["saken er åpen igjen", ["Saken du sendte inn, er åpnet igjen."]],
  working: ["vi arbeider med saken", ["Vi har begynt å arbeide med saken du sendte inn."]],
  merged: ["endringen er godkjent", ["Endringen som svarer på saken din, er godkjent. Den er ikke synlig på portalen ennå. Du får beskjed når den er live."]],
  live: ["endringen er live", ["Endringen som svarer på saken din, ligger nå på portalen. Takk for hjelpen!"]],
  closed: ["saken er lukket", ["Saken du sendte inn, er lukket. Begrunnelsen står i saken."]],
};
const LAST = ["live", "closed"];

/**
 * The question in a comment, with the model that wrote it and the day, or null when it is not one. The words are as they stand in a
 * mail: without the mark, other comments in the markup, and the line that says a program posted it.
 */
export function questionOf(comment) {
  const body = String(comment.body ?? ""), mark = QUESTION_MARK.exec(body);
  if (!mark) return null;
  const text = body.slice(mark[0].length).split(/\n---\s*\n/)[0].replace(/<!--[\s\S]*?-->/g, "").trim().slice(0, 1500), written = new Date(comment.created_at ?? NaN);
  if (!text || Number.isNaN(written.getTime())) return null;
  const [year, month, day] = written.toLocaleDateString("sv-SE", { timeZone: "Europe/Oslo" }).split("-").map(Number);
  return { text, model: mark[1].trim(), written: `${day}.${month}.${year}` };
}
/** The words that say who wrote a question, the same in the mail and on the page. */
export const writtenBy = question => `Skrevet av KI (${question.model}, ${question.written})`;

const tooOld = (record, now) => (now - new Date(record.made)) / DAY > (record.confirmed ? LONGEST_DAYS : UNCONFIRMED_DAYS);

/** Deletes what is too old and sends nothing. For a site whose mailbox has been taken away: the addresses must not stay for that. */
export async function expire({ store, now = new Date() }) {
  const today = now.toISOString().slice(0, 10);
  let expired = 0;
  for (const key of await store.keys("day/")) if (!key.startsWith(`day/${today}/`)) await store.drop(key);
  for (const key of await store.keys("case/")) {
    const held = await store.get(key);
    if (held && tooOld(held.value, now)) { await store.drop(key); expired += 1; }
  }
  return { expired };
}

/** One case looked at once: sends what is new, and keeps or deletes the record. */
export async function look(token, { store, send, github, site, repo, deployed, now = new Date() }) {
  const held = await store.get(keyOf(token));
  if (!held) return "gone";
  const record = held.value, to = { site, repo };
  if (tooOld(record, now)) { await store.drop(keyOf(token)); return "expired"; }
  if (!record.confirmed) return "waits";
  const issue = await github(`/repos/${repo}/issues/${record.issue}`);
  const next = { ...record, checked: now.toISOString() }, letters = [];
  const state = await stateOf(issue, { github, repo, deployed });
  if (state !== record.state) next.state = state;
  if (state !== record.state && (state !== "received" || record.state === "merged")) {   // a case somebody has only put down again is no news
    const [subject, lines] = SAID[state];
    letters.push(letter(record, token, to, subject, lines, LAST.includes(state)));
  }
  if (record.questions && issue.state === "open" && record.asked.length < MAX_QUESTIONS && issue.comments) {
    const pages = Math.ceil(issue.comments / 100), comments = await github(`/repos/${repo}/issues/${record.issue}/comments?per_page=100&page=${pages}`);
    const asked = comments.filter(c => TRUSTED.includes(c.author_association) && !record.asked.includes(c.id)).map(c => ({ id: c.id, ...questionOf(c) })).filter(q => q.text);
    for (const { id, ...question } of asked.slice(0, MAX_QUESTIONS - record.asked.length)) {
      letters.push(letter(record, token, to, "et spørsmål om saken din", ["Vi trenger å vite litt mer for å gå videre med saken.", "", `${writtenBy(question)}:`, "", question.text, "",
        `Svar her: ${linkTo(site, token)}`, "Svaret blir offentlig i saken. Ikke skriv navn eller andre personopplysninger."]));
      next.asked = [...next.asked, id];
      next.question = question;
    }
  }
  // Written before it is sent, and only when nobody has changed or deleted it meanwhile: a person who has just stopped the
  // notices gets no more, and is not put back in the store.
  const written = await store.put(keyOf(token), next, held.etag);
  if (!written) return "changed";
  try { for (const one of letters) await send(one); }
  catch (error) { await store.put(keyOf(token), record, written); throw error; }   // tried again next time
  if (LAST.includes(next.state)) await store.drop(keyOf(token));
  return letters.length ? "sent" : "same";
}

/** Every case once, those looked at longest ago first, until the time is up. One that fails does not stop the others. */
export async function round(kit) {
  const { store, now = new Date(), until = Infinity } = kit, said = {};
  const today = now.toISOString().slice(0, 10);
  for (const key of await store.keys("day/")) if (!key.startsWith(`day/${today}/`)) await store.drop(key);
  const cases = await Promise.all((await store.keys("case/")).map(async key => [key.slice(5), (await store.get(key))?.value.checked || ""]));
  cases.sort((a, b) => a[1].localeCompare(b[1]));
  for (const [token] of cases) {
    if (Date.now() > until) { said.later = (said.later || 0) + 1; continue; }
    let what;
    try { what = await look(token, { ...kit, now }); } catch { what = "failed"; }   // no address and no token in the log
    said[what] = (said[what] || 0) + 1;
  }
  return said;
}
