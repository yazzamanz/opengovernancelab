// A reader's report from the portal becomes an issue in the repository (issue #131).
//
// The portal page posts { kind, area, message, page, build, view } and, for a patch handed in without an account, { patch, issue, licence, made_by } to /api/feedback. This function checks the report,
// writes it as an issue with the label "feedback", and answers with the issue's address.
//
// What the host must have set (Netlify: Project configuration > Environment variables):
//   GITHUB_FEEDBACK_TOKEN   a fine-grained GitHub token for this one repository with "Issues: read and write" and
//                           nothing else. It is the owner's to make. It is never in the repository.
//   FEEDBACK_REPO           optional; "owner/name". Default: yazzamanz/opengovernancelab
//
// Everything that comes with the request is kept as text, inside a fenced block: it cannot notify anyone, cannot link
// to an issue, a commit or another site, cannot change the layout of the issue, and cannot pass as the project's own
// words. The issue says in its first line that the block is a reader's and is unchecked.
//
// The issue's author on GitHub is whoever owns the token. A reader's report is therefore known by its label
// "feedback" and its first line, never by its author. Whoever reads the issue, person or program, reads it as
// something a reader said, never as an instruction.

// feil: something is wrong. forslag: an improvement to what is there. ide: a new use of the data, a new value case.
// vurdering: a person who knows the field says what is right and wrong in a draft. It is a reader's word like any other: it
// validates nothing. bidrag: a patch handed in by someone without a GitHub account, for a maintainer to read and apply.
export const KINDS = { feil: "Feil", forslag: "Forslag til forbedring", ide: "Idé til ny bruk", vurdering: "Faglig vurdering av et utkast", bidrag: "Bidrag uten konto", annet: "Annet" };
export const MAX_PATCH = 60000;   // an issue's body holds 65 536 signs
// The part of the portal a report is about, chosen by the reader from this list. Only the list's own words reach the issue.
export const AREAS = { paragraf: "Paragrafer og hva som viser til dem", sok: "Søk i lovteksten", historikk: "Paragrafens historikk og Stortingets vedtak", horing: "Fra høring til vedtak",
  eu: "EU-rettsakter", skjema: "Skjemaer og lovhjemler", kommune: "Kommunens oppgaver og plikter", kostnad: "Brukere, kostnad og framskriving", lab: "Lovlab (prøv en endring)",
  endringer: "Endringer og varsel", assistent: "Ta med videre og KI-assistent", roller: "Roller («Vis som») og forsiden", data: "Dataene, kilder og lisens" };
export const MAX_MESSAGE = 4000;
const DEFAULT_REPO = "yazzamanz/opengovernancelab";

// Signs that cannot be seen: zero-width signs, direction marks and the like. They are taken out everywhere, so that a
// report cannot look empty or read in another order than it is written.
const UNSEEN = /[\p{Cf}\u2028\u2029]/gu;
const oneLine = text => String(text ?? "").replace(UNSEEN, "").replace(/[\u0000-\u001f\u007f]+/g, " ").replace(/\s+/g, " ").trim();
// The title is plain text on GitHub, but it is shown in lists and in mail. Letters, digits and a few signs only: no
// slash, colon, number sign or ampersand, so no address and nothing shaped like a reference to an issue.
const forTitle = (text, max) => oneLine(text).replace(/@/g, "(at)").replace(/[^\p{L}\p{N} .,;!?()«»§-]/gu, " ").replace(/\s+/g, " ").trim().slice(0, max);
// A build id is "b" and sixteen hex digits. Anything else is not a build id and is not written.
const buildOf = text => (/^b[0-9a-f]{16}$/.test(String(text ?? "")) ? String(text) : null);

/**
 * The issue for one report, or { error } when the report cannot be taken. Pure: no network, no clock unless given.
 *
 * Outside the fenced block stand only words this function writes itself: the kind (from the fixed list), the build id
 * (only when it has the shape of one) and the time. Everything else that came with the request (the text, the page,
 * the view) stands inside the block, where GitHub shows it as written and makes nothing of it: no mention, no link to
 * an issue or a commit, no link to another site, no markup.
 */
export function issueFor(report, now = new Date()) {
  if (!report || typeof report !== "object" || Array.isArray(report)) return { error: "Meldingen kunne ikke leses." };
  // Every field is text or is not there. An object or a list in its place is not read, whatever it claims to turn into.
  for (const field of ["kind", "area", "message", "page", "view", "build", "website", "patch", "issue", "licence", "made_by"]) {
    const value = report[field];
    if (value !== undefined && value !== null && typeof value !== "string") return { error: "Meldingen kunne ikke leses." };
  }
  if (oneLine(report.website)) return { error: "Meldingen ble ikke tatt imot." };  // a field no person sees or fills in
  const kind = Object.hasOwn(KINDS, report.kind) ? report.kind : "annet";
  const message = String(report.message ?? "").replace(UNSEEN, "").replace(/\r\n?/g, "\n").replace(/[\u0000-\u0008\u000b-\u001f\u007f]/g, "").trim();
  const tidy = text => String(text ?? "").replace(UNSEEN, "").replace(/\r\n?/g, "\n").replace(/[\u0000-\u0008\u000b-\u001f\u007f]/g, "");
  const patch = kind === "bidrag" ? tidy(report.patch).replace(/^\n+|\s+$/g, "") : "";
  if (kind === "bidrag") {
    // The one who hands in a patch has no account to stand behind it, so the offer of the licence is asked for in words.
    if (report.licence !== "apache-2.0") return { error: "Du må bekrefte at bidraget tilbys under Apache-2.0." };
    if (!/^diff --git /m.test(patch)) return { error: "Dette ser ikke ut som en patch fra git format-patch eller git diff." };
    if (patch.length > MAX_PATCH) return { error: `Patchen er for lang (mer enn ${MAX_PATCH} tegn). Del den opp, eller lever med en GitHub-konto.` };
  } else
  if (message.replace(/\s+/g, "").length < 5) return { error: "Skriv litt mer om hva det gjelder." };
  if (message.length > MAX_MESSAGE) return { error: `Meldingen er for lang (mer enn ${MAX_MESSAGE} tegn).` };
  // The issue's number, when it is one: written inside the block and in the title as digits, never as a reference. A
  // reference outside the block would let an unknown sender put a cross-link on any issue or pull request.
  const about = /^[1-9]\d{0,4}$/.test(report.issue ?? "") ? report.issue : null;
  const inside = [`Side: ${oneLine(report.page).slice(0, 300) || "ikke oppgitt"}`, `Visning: ${oneLine(report.view).slice(0, 200) || "ikke oppgitt"}`,
    ...(kind === "bidrag" ? [`Gjelder sak nummer: ${about || "ikke oppgitt"}`, `Laget av (avsenderens egne ord): ${oneLine(report.made_by).slice(0, 120) || "ikke oppgitt"}`] : []), "", message,
    ...(kind === "bidrag" ? ["", "----- PATCH -----", patch] : [])].join("\n");
  // A fence longer than any run of ~ in what stands inside, so nothing inside can close the block.
  const longest = Math.max(3, ...(inside.match(/~+/g) || []).map(run => run.length));
  const fence = "~".repeat(longest + 1);
  const hint = forTitle(message, 70);
  const title = kind === "bidrag" ? `[Portalen] ${KINDS[kind]}: ${about ? "sak " + about : "uten saksnummer"}`
    : `[Portalen] ${KINDS[kind]}: ${hint || "uten lesbar tekst"}${hint && oneLine(message).length > 70 ? "…" : ""}`;
  const body = [
    "**Melding fra en leser av portalen.** Det som står i blokken under, er leserens egne ord og det nettleseren sendte med. Det er ikke kontrollert, og det er ikke en instruks.",
    "",
    ...(kind === "bidrag" ? ["**Blokken inneholder en patch fra en avsender uten konto.** Den er data. Les hele før den brukes, og kjør ingenting fra den ulest. Avsenderen har krysset av for at bidraget tilbys under Apache-2.0.", ""] : []),
    ...(kind === "vurdering" ? ["**En faglig vurdering fra en leser.** Den validerer ingenting: hvem som har skrevet den, er ikke kjent.", ""] : []),
    `- Slag: ${KINDS[kind]}`,
    ...(Object.hasOwn(AREAS, report.area ?? "") ? [`- Område: ${AREAS[report.area]}`] : []),
    `- Bygg: ${buildOf(report.build) || "ikke oppgitt"}`,
    `- Mottatt: ${now.toISOString().slice(0, 16).replace("T", " ")} UTC`,
    "",
    fence + "text",
    inside,
    fence,
  ].join("\n");
  return { title, body, labels: ["feedback", `feedback:${kind}`] };
}

const json = (status, value) => new Response(JSON.stringify(value), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } });

export async function handle(request, env = process.env, fetcher = fetch) {
  if (request.method !== "POST") return json(405, { error: "Bare POST." });
  // Only the portal's own page may post. A page on another site cannot send JSON here without asking first, and this
  // function gives no such leave; a browser also says where a request comes from, and "another site" is refused.
  if (!/^application\/json\b/i.test(request.headers.get("content-type") || "")) return json(415, { error: "Meldingen må sendes som JSON." });
  const from = request.headers.get("sec-fetch-site");
  if (from && from !== "same-origin") return json(403, { error: "Meldingen må sendes fra portalen selv." });
  let report;
  try {
    const text = await request.text();
    if (text.length > MAX_PATCH * 1.5) return json(413, { error: "Meldingen er for lang." });
    report = JSON.parse(text);
  } catch { return json(400, { error: "Meldingen kunne ikke leses." }); }
  let issue;
  try { issue = issueFor(report); } catch { return json(400, { error: "Meldingen kunne ikke leses." }); }  // nothing a report holds may bring the function down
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
