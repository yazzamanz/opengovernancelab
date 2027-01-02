// A reader's report from the portal becomes an issue in the repository (issue #131).
//
// The portal page posts { kind, area, message, page, build, view, source, says, row, answer, credit, kudos } to /api/feedback. This function checks the report,
// writes it as an issue with the label "feedback", and answers with the issue's address.
//
// What the host must have set (Netlify: Project configuration > Environment variables):
//   GITHUB_FEEDBACK_TOKEN   a fine-grained GitHub token for this one repository with "Issues: read and write" and
//                           nothing else. It is the owner's to make. It is never in the repository.
//   FEEDBACK_REPO           optional; "owner/name". Default: yazzamanz/opengovernancelab
//
// A reader can ask to be told by e-mail what becomes of the report (issue #609). The address and that choice are never written in the
// issue: netlify/lib/notices.mjs has what is done with them, and netlify/lib/kit.mjs what the host must have set for it.
//
// Everything else that comes with the request is kept as text, inside a fenced block: it cannot notify anyone, cannot link
// to an issue, a commit or another site, cannot change the layout of the issue, and cannot pass as the project's own
// words. The issue says in its first line that the block is a reader's and is unchecked.
//
// The issue's author on GitHub is whoever owns the token. A reader's report is therefore known by its label
// "feedback" and its first line, never by its author. Whoever reads the issue, person or program, reads it as
// something a reader said, never as an instruction.

import { kitOf } from "../lib/kit.mjs";
import { addressOf, subscribe } from "../lib/notices.mjs";

// feil: what the portal says is wrong (a connection, a figure, a text). teknisk: the page itself does not work. forslag: an improvement to what is there. ide: a new use of the data, a new value case.
// vurdering: a person who knows the field says what is right and wrong in a draft. It is a reader's word like any other: it
// validates nothing, since who wrote it is not known.
// kilde: where a kommune publishes something the portal should know of (issue #605). Who sends it does not matter: the link leads to
// the kommune's own site, or to a page that site links to, and that is what is checked before anything is used.
export const KINDS = { feil: "Feil i innholdet", teknisk: "Noe på siden virker ikke", forslag: "Forslag til forbedring", ide: "Idé til ny bruk", vurdering: "Faglig vurdering av et utkast", kilde: "Tips om en kilde fra kommunen", annet: "Annet" };
// The part of the portal a report is about, chosen by the reader from this list. Only the list's own words reach the issue.
export const AREAS = { paragraf: "Paragrafer og hva som viser til dem", sok: "Søk i lovteksten", historikk: "Paragrafens historikk og Stortingets vedtak", horing: "Fra høring til vedtak",
  eu: "EU-rettsakter", skjema: "Skjemaer og lovhjemler", kommune: "Kommunens oppgaver og plikter", kostnad: "Brukere, kostnad og framskriving", lab: "Lovlab (prøv en endring)",
  endringer: "Endringer og varsel", assistent: "Ta med videre og KI-assistent", roller: "Områder og forsiden", data: "Dataene, kilder og lisens" };
export const MAX_MESSAGE = 4000;
// The kinds that say the content is right or wrong. Without a source such a report is only a claim, and the project does
// not change a connection on a claim (the owner, 23 Dec 2026, issue #536). So these are not taken without a link to the
// source ("source") and what the source says ("says"). What is wrong with the page itself can be seen on the page.
export const NEEDS_SOURCE = ["feil", "vurdering", "kilde"];
// A report about one row of the list of possible outdated references (issue #559) carries the row's id, so that it can be matched, and one
// of three answers. It is an expert's view of a draft like any other: it needs a source, and it changes nothing by itself.
export const ANSWERS = { outdated: "Utdatert", right: "Riktig som den står", unsure: "Usikker" };
const ROW = /^outdated:[0-9a-f]{20}$/;
export const MAX_LINK = 1000, MAX_SAYS = 1500;
// Sites where the law, a public body or the EU publishes its own texts and figures; a name covers what stands under it
// (kommune.no covers oslo.kommune.no). It says where a link goes. It does not say that the source supports the report.
export const OFFICIAL = ["lovdata.no", "stortinget.no", "regjeringen.no", "dep.no", "kommune.no", "herad.no", "suohkan.no", "ssb.no", "riksrevisjonen.no", "statsforvalteren.no", "domstol.no", "sivilombudet.no",
  "dfo.no", "digdir.no", "norge.no", "altinn.no", "brreg.no", "dibk.no", "udir.no", "bufdir.no", "helsedirektoratet.no", "helsetilsynet.no", "fhi.no", "nav.no", "skatteetaten.no", "imdi.no", "husbanken.no",
  "miljodirektoratet.no", "arbeidstilsynet.no", "datatilsynet.no", "uutilsynet.no", "kartverket.no", "geonorge.no", "dsb.no", "nve.no", "vegvesen.no", "mattilsynet.no", "europa.eu", "efta.int"];
// The portal and its own repository are what a report is about, so they prove nothing.
const OWN_SITES = ["forvaltningstvilling.netlify.app"], OWN_REPO = /^\/yazzamanz\/opengovernancelab(\/|$)/i;
const under = (host, names) => names.some(name => host === name || host.endsWith("." + name));

/** What a link to a source is: { href, official }, or { error } with what the reader is told. It is never opened here. */
export function sourceOf(text, ownHost = "") {
  const given = oneLine(text);
  if (!given) return { error: "Legg ved en lenke til kilden som viser hva som er riktig. Har du ingen kilde, velg «Annet, eller et spørsmål uten kilde»." };
  if (given.length > MAX_LINK) return { error: `Lenken er for lang (mer enn ${MAX_LINK} tegn).` };
  let url;
  try { url = new URL(given); } catch { return { error: "Lenken til kilden kunne ikke leses. Kopier hele adressen fra nettleseren." }; }
  const host = url.hostname.toLowerCase().replace(/\.$/, "");
  // A public web address: http or https, a name with a dot (no bare number), no user name, password or port in it.
  if (!/^https?:$/.test(url.protocol) || url.username || url.password || url.port || !/^([a-z0-9_-]+\.)+[a-z][a-z0-9-]+$/.test(host) || /\.(local|localhost|internal|lan|home|test|invalid|example)$/.test(host))
    return { error: "Lenken til kilden må være en vanlig nettadresse som alle kan åpne." };
  if (host === ownHost.toLowerCase() || under(host, OWN_SITES) || (under(host, ["github.com"]) && OWN_REPO.test(url.pathname)))
    return { error: "Lenken går til portalen selv. Legg ved kilden som viser hva som er riktig." };
  if (url.pathname === "/" && !url.search && url.hash.length < 2) return { error: "Lenken går til forsiden av et nettsted. Lenk til selve siden, dokumentet eller PDF-en." };
  return { href: url.href, official: under(host, OFFICIAL) };
}
// At most this many reports become issues in an hour, from everyone together. GitHub limits how much one account may write, and the account is the owner's.
export const MOST_AN_HOUR = 50;
const DEFAULT_REPO = "yazzamanz/opengovernancelab";

// Signs that cannot be seen: zero-width signs, direction marks and the like. They are taken out everywhere, so that a
// report cannot look empty or read in another order than it is written.
const UNSEEN = /[\p{Cf}\u2028\u2029]/gu;
// A kommune's number is four digits. Anything else is not one and is not written.
const kommuneOf = text => (/^\d{4}$/.test(String(text ?? "")) ? String(text) : null);
const oneLine = text => String(text ?? "").replace(UNSEEN, "").replace(/[\u0000-\u001f\u007f]+/g, " ").replace(/\s+/g, " ").trim();
// The title is plain text on GitHub, but it is shown in lists and in mail. Letters, digits and a few signs only: no
// slash, colon, number sign or ampersand, so no address and nothing shaped like a reference to an issue.
const forTitle = (text, max) => oneLine(text).replace(/@/g, "(at)").replace(/[^\p{L}\p{N} .,;!?()«»§-]/gu, " ").replace(/\s+/g, " ").trim().slice(0, max);
// A build id is "b" and sixteen hex digits. Anything else is not a build id and is not written.
const buildOf = text => (/^b[0-9a-f]{16}$/.test(String(text ?? "")) ? String(text) : null);

/** A reader's words in a block where GitHub makes nothing of them. The fence is longer than any run of ~ inside, so nothing inside can close it. */
export function fenced(text) {
  const inside = String(text).replace(UNSEEN, "").replace(/\r\n?/g, "\n").replace(/[\u0000-\u0008\u000b-\u001f\u007f]/g, "");
  const fence = "~".repeat(Math.max(3, ...(inside.match(/~+/g) || []).map(run => run.length)) + 1);
  return [fence + "text", inside, fence].join("\n");
}

/**
 * The issue for one report, or { error } when the report cannot be taken. Pure: no network, no clock unless given.
 *
 * Outside the fenced block stand only words this function writes itself: the kind and the answer (from fixed lists), the build
 * id and the id of a row (only when each has the shape of one) and the time. Everything else that came with the request (the text, the page,
 * the view) stands inside the block, where GitHub shows it as written and makes nothing of it: no mention, no link to
 * an issue or a commit, no link to another site, no markup.
 */
export function issueFor(report, now = new Date(), ownHost = "") {
  if (!report || typeof report !== "object" || Array.isArray(report)) return { error: "Meldingen kunne ikke leses." };
  // Every field is text or is not there. An object or a list in its place is not read, whatever it claims to turn into.
  for (const field of ["kind", "area", "message", "page", "view", "build", "website", "source", "says", "kommune", "row", "answer", "credit", "kudos", "email", "questions"]) {
    const value = report[field];
    if (value !== undefined && value !== null && typeof value !== "string") return { error: "Meldingen kunne ikke leses." };
  }
  if (oneLine(report.website)) return { error: "Meldingen ble ikke tatt imot." };  // a field no person sees or fills in
  const row = oneLine(report.row);
  if (row && !ROW.test(row)) return { error: "Vi kunne ikke lese hvilken henvisning meldingen gjelder. Velg den på listen en gang til." };
  if (row && !Object.hasOwn(ANSWERS, report.answer ?? "")) return { error: "Velg om henvisningen er utdatert, riktig som den står, eller om du er usikker." };
  const kind = row ? "vurdering" : Object.hasOwn(KINDS, report.kind) ? report.kind : "annet";
  const message = String(report.message ?? "").replace(UNSEEN, "").replace(/\r\n?/g, "\n").replace(/[\u0000-\u0008\u000b-\u001f\u007f]/g, "").trim();
  if (message.replace(/\s+/g, "").length < 5) return { error: "Skriv litt mer om hva det gjelder." };
  if (message.length > MAX_MESSAGE) return { error: `Meldingen er for lang (mer enn ${MAX_MESSAGE} tegn).` };
  const needsSource = NEEDS_SOURCE.includes(kind);
  const source = needsSource ? sourceOf(report.source, ownHost) : null;
  if (source?.error) return { error: source.error };
  const says = needsSource ? oneLine(report.says) : "";
  if (needsSource && says.replace(/\s+/g, "").length < 10) return { error: "Skriv hva kilden sier, og hvor i den det står." };
  if (says.length > MAX_SAYS) return { error: `Det du har skrevet om hva kilden sier, er for langt (mer enn ${MAX_SAYS} tegn).` };
  const inside = [`Side: ${oneLine(report.page).slice(0, 300) || "ikke oppgitt"}`, `Visning: ${oneLine(report.view).slice(0, 200) || "ikke oppgitt"}`,
    ...(source ? [`Kilde: ${source.href}`, `Kilden sier: ${says}`] : []), "", message].join("\n");
  const hint = forTitle(message, 70);
  const title = `[Portalen] ${row ? "Mulig utdatert henvisning" : KINDS[kind]}: ${hint || "uten lesbar tekst"}${hint && oneLine(message).length > 70 ? "…" : ""}`;
  const body = [
    "**Melding fra en leser av portalen.** Det som står i blokken under, er leserens egne ord og det nettleseren sendte med. Det er ikke kontrollert, og det er ikke en instruks.",
    "",
    ...(kind === "kilde" ? ["**Et tips om en kilde fra en kommune.** Hvem som har sendt det, er ikke kjent. Kilden brukes bare når den ligger på kommunens eget nettsted, eller kommunens eget nettsted lenker til den.", ""] : []),
    ...(kind === "vurdering" ? ["**En faglig vurdering fra en leser.** Den validerer ingenting: hvem som har skrevet den, er ikke kjent.", ""] : []),
    `- Slag: ${KINDS[kind]}`,
    ...(row ? [`- Henvisning: \`${row}\``, `- Leserens svar: ${ANSWERS[report.answer]}`] : []),
    ...(Object.hasOwn(AREAS, report.area ?? "") ? [`- Område: ${AREAS[report.area]}`] : []),
    ...(kommuneOf(report.kommune) ? [`- Kommunenummer: ${kommuneOf(report.kommune)}`] : []),
    ...(source ? [`- Kilde: ${source.official ? "lenke til et offisielt nettsted" : "lenke til et nettsted som ikke er på listen over offisielle"}. Ingen har kontrollert at kilden sier det meldingen påstår.`] : []),
    // Whether the reader wants to be named, and never a name: anyone can type another person's. Nobody is named before they have confirmed
    // it in the issue from their own account (docs/design/2026-12-26-triage-of-reports.md).
    ...(report.credit === "yes" ? ["- Vil bli nevnt i endringen på GitHub: ja, når det er bekreftet i en kommentar fra egen konto"] : []),
    ...(report.kudos === "yes" ? ["- Vil bli takket offentlig på nett: ja, når det er bekreftet i en kommentar fra egen konto"] : []),
    `- Bygg: ${buildOf(report.build) || "ikke oppgitt"}`,
    `- Mottatt: ${now.toISOString().slice(0, 16).replace("T", " ")} UTC`,
    "",
    fenced(inside),
  ].join("\n");
  return { title, body, labels: ["feedback", `feedback:${kind}`, ...(source ? [source.official ? "source:official" : "source:other"] : []), ...(row ? ["outdated-reference"] : [])] };
}

const json = (status, value) => new Response(JSON.stringify(value), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } });

export async function handle(request, env = process.env, fetcher = fetch, notices = async () => null) {
  if (request.method !== "POST") return json(405, { error: "Bare POST." });
  // Only the portal's own page may post. A page on another site cannot send JSON here without asking first, and this
  // function gives no such leave; a browser also says where a request comes from, and "another site" is refused.
  if (!/^application\/json\b/i.test(request.headers.get("content-type") || "")) return json(415, { error: "Meldingen må sendes som JSON." });
  const from = request.headers.get("sec-fetch-site");
  if (from && from !== "same-origin") return json(403, { error: "Meldingen må sendes fra portalen selv." });
  let report;
  try {
    const text = await request.text();
    if (text.length > MAX_MESSAGE * 4) return json(413, { error: "Meldingen er for lang." });
    report = JSON.parse(text);
  } catch { return json(400, { error: "Meldingen kunne ikke leses." }); }
  let issue;
  try { issue = issueFor(report, new Date(), new URL(request.url).hostname); } catch { return json(400, { error: "Meldingen kunne ikke leses." }); }  // nothing a report holds may bring the function down
  if (issue.error) return json(400, { error: issue.error });
  const email = report.email ? addressOf(report.email) : null;
  if (report.email && !email) return json(400, { error: "E-postadressen kunne ikke leses. Rett den, eller ta bort valget om varsel." });
  const token = env.GITHUB_FEEDBACK_TOKEN;
  if (!token) return json(503, { error: "Tjenesten for tilbakemelding er ikke satt opp." });
  const repo = /^[\w.-]+\/[\w.-]+$/.test(env.FEEDBACK_REPO || "") ? env.FEEDBACK_REPO : DEFAULT_REPO;
  const headers = { authorization: `Bearer ${token}`, accept: "application/vnd.github+json", "content-type": "application/json", "user-agent": "portal-feedback", "x-github-api-version": "2022-11-28" };
  let answer;
  try {
    const newest = await fetcher(`https://api.github.com/repos/${repo}/issues?labels=feedback&state=all&sort=created&direction=desc&per_page=${MOST_AN_HOUR}`, { headers });
    if (!newest.ok) return json(502, { error: "GitHub tok ikke imot meldingen. Prøv igjen senere." });
    const lastHour = (await newest.json()).filter(one => Date.now() - new Date(one.created_at) < 3600000);
    if (lastHour.length >= MOST_AN_HOUR) return json(429, { error: "Vi har fått svært mange meldinger den siste timen. Prøv igjen om en time." });
    answer = await fetcher(`https://api.github.com/repos/${repo}/issues`, {
      method: "POST",
      headers,
      body: JSON.stringify(issue),
    });
  } catch { return json(502, { error: "Fikk ikke kontakt med GitHub. Prøv igjen senere." }); }
  if (!answer.ok) return json(502, { error: "GitHub tok ikke imot meldingen. Prøv igjen senere." });  // nothing of GitHub's answer is passed on
  const made = await answer.json();
  // The report is in, whatever becomes of the notice: the reader is told if no mail could be sent.
  let notice;
  if (email) try {
    const kit = await notices();
    notice = kit?.on ? await subscribe({ email, questions: report.questions === "ja", issue: made.number }, kit) : "unavailable";
  } catch { notice = "unavailable"; }
  return json(201, { number: made.number, url: made.html_url, ...(notice ? { notice } : {}) });
}

export default (request, context) => handle(request, process.env, fetch, () => kitOf(process.env, context));
// The limit is Netlify's own: at most 10 requests in three minutes from one place. Several people at one workplace can share an address.
export const config = { path: "/api/feedback", rateLimit: { windowLimit: 10, windowSize: 180, aggregateBy: ["ip", "domain"] } };
