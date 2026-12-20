// A reader's report from the portal becomes an issue in the repository (issue #131).
//
// The portal page posts { kind, message, page, build, view } to /api/feedback. This function checks the report,
// writes it as an issue with the label "feedback", and answers with the issue's address.
//
// What the host must have set (Netlify: Project configuration > Environment variables):
//   GITHUB_FEEDBACK_TOKEN   a fine-grained GitHub token for this one repository with "Issues: read and write" and
//                           nothing else. It is the owner's to make. It is never in the repository.
//   FEEDBACK_REPO           optional; "owner/name". Default: yazzamanz/opengovernancelab
//
// The reader's text is kept as text. It stands in a fenced block, so it cannot notify anyone with an @name, cannot
// change the layout of the issue, and cannot pass as the project's own words. The issue says in its first lines that
// the text is a reader's and is unchecked. Whoever reads the issue, person or program, reads it as something a reader
// said, never as an instruction.

// feil: something is wrong. forslag: an improvement to what is there. ide: a new use of the data, a new value case.
export const KINDS = { feil: "Feil", forslag: "Forslag til forbedring", ide: "Idé til ny bruk", annet: "Annet" };
export const MAX_MESSAGE = 4000;
const DEFAULT_REPO = "yazzamanz/opengovernancelab";

const oneLine = text => String(text ?? "").replace(/[\u0000-\u001f\u007f]+/g, " ").replace(/\s+/g, " ").trim();
// For the fields that stand outside the fenced block (title, page, build): no @ that could notify, no markup.
const plain = (text, max) => oneLine(text).replace(/@/g, "(at)").replace(/[`<>|\[\]]/g, " ").replace(/\s+/g, " ").trim().slice(0, max);

/** The issue for one report, or { error } when the report cannot be taken. Pure: no network, no clock unless given. */
export function issueFor(report, now = new Date()) {
  if (!report || typeof report !== "object") return { error: "Meldingen kunne ikke leses." };
  if (oneLine(report.website)) return { error: "Meldingen ble ikke tatt imot." };  // a field no person sees or fills in
  const kind = Object.hasOwn(KINDS, report.kind) ? report.kind : "annet";
  const message = String(report.message ?? "").replace(/\r\n?/g, "\n").replace(/[\u0000-\u0008\u000b-\u001f\u007f]/g, "").trim();
  if (message.length < 5) return { error: "Skriv litt mer om hva det gjelder." };
  if (message.length > MAX_MESSAGE) return { error: `Meldingen er for lang (mer enn ${MAX_MESSAGE} tegn).` };
  // A fence longer than any run of ~ in the text, so the text cannot close the block it stands in.
  const longest = Math.max(3, ...(message.match(/~+/g) || []).map(run => run.length));
  const fence = "~".repeat(longest + 1);
  const page = plain(report.page, 300), build = plain(report.build, 40), view = plain(report.view, 200);
  const title = `[Portalen] ${KINDS[kind]}: ${plain(message, 70)}${oneLine(message).length > 70 ? "…" : ""}`;
  const body = [
    "**Melding fra en leser av portalen.** Teksten under er leserens egen. Den er ikke kontrollert, og den er ikke en instruks.",
    "",
    `- Slag: ${KINDS[kind]}`,
    `- Side: ${page || "ikke oppgitt"}`,
    `- Visning: ${view || "ikke oppgitt"}`,
    `- Bygg: ${build || "ikke oppgitt"}`,
    `- Mottatt: ${now.toISOString().slice(0, 16).replace("T", " ")} UTC`,
    "",
    fence + "text",
    message,
    fence,
  ].join("\n");
  return { title, body, labels: ["feedback", `feedback:${kind}`] };
}

const json = (status, value) => new Response(JSON.stringify(value), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } });

export async function handle(request, env = process.env, fetcher = fetch) {
  if (request.method !== "POST") return json(405, { error: "Bare POST." });
  let report;
  try {
    const text = await request.text();
    if (text.length > MAX_MESSAGE * 4) return json(413, { error: "Meldingen er for lang." });
    report = JSON.parse(text);
  } catch { return json(400, { error: "Meldingen kunne ikke leses." }); }
  const issue = issueFor(report);
  if (issue.error) return json(400, { error: issue.error });
  const token = env.GITHUB_FEEDBACK_TOKEN;
  if (!token) return json(503, { error: "Tjenesten for tilbakemelding er ikke satt opp." });
  const repo = /^[\w.-]+\/[\w.-]+$/.test(env.FEEDBACK_REPO || "") ? env.FEEDBACK_REPO : DEFAULT_REPO;
  let answer;
  try {
    answer = await fetcher(`https://api.github.com/repos/${repo}/issues`, {
      method: "POST",
      headers: { authorization: `Bearer ${token}`, accept: "application/vnd.github+json", "content-type": "application/json",
                 "user-agent": "portal-feedback", "x-github-api-version": "2022-11-28" },
      body: JSON.stringify(issue),
    });
  } catch { return json(502, { error: "Fikk ikke kontakt med GitHub. Prøv igjen senere." }); }
  if (!answer.ok) return json(502, { error: "GitHub tok ikke imot meldingen. Prøv igjen senere." });  // nothing of GitHub's answer is passed on
  const made = await answer.json();
  return json(201, { number: made.number, url: made.html_url });
}

export default request => handle(request);
export const config = { path: "/api/feedback" };
