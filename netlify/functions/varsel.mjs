// The page a notice links to: say yes, answer a question, or stop and have the address deleted (issue #609).
// Opening the page changes nothing, since mail programs open links by themselves: only the buttons do.
// Without a case in the address it answers { on }, so that the portal offers notices only where they work.
import { fenced } from "./feedback.mjs";
import { kitOf, noticesOn } from "../lib/kit.mjs";
import { MAX_ANSWERS, MAY_ASK, isToken, keyOf, writtenBy } from "../lib/notices.mjs";

const MAX_ANSWER = 4000;
const safe = text => String(text).replace(/[&<>"']/g, sign => `&#${sign.charCodeAt(0)};`);
const HEADERS = { "content-type": "text/html; charset=utf-8", "cache-control": "no-store", "referrer-policy": "no-referrer", "x-robots-tag": "noindex",
  "content-security-policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'" };
const page = (status, title, ...parts) => new Response(`<!doctype html><html lang="nb"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>${safe(title)} – Forvaltningstvilling Norge</title>
<style>body{font:1.05rem/1.6 system-ui,sans-serif;max-width:38rem;margin:0 auto;padding:24px 20px;color:#1b2733;background:#fff}h1{font-size:1.5rem;line-height:1.3}form{margin:20px 0}textarea{box-sizing:border-box;width:100%;font:inherit;padding:8px;margin:8px 0}button{font:inherit;min-height:44px;padding:8px 18px;border:1px solid #0b5cad;border-radius:4px;background:#0b5cad;color:#fff}button.quiet{background:#fff;color:#0b5cad}blockquote{margin:12px 0;padding-left:16px;border-left:3px solid #0b5cad;white-space:pre-wrap}a{color:#0b5cad}</style></head>
<body><main><h1>${safe(title)}</h1>${parts.join("\n")}<p><a href="/">Til Forvaltningstvilling Norge</a></p></main></body></html>`, { status, headers: HEADERS });
const button = (token, action, words, quiet = false) => `<form method="post"><input type="hidden" name="n" value="${token}"><input type="hidden" name="action" value="${action}"><button${quiet ? ' class="quiet"' : ""}>${words}</button></form>`;
const gone = () => page(404, "Vi finner ikke varselet", "<p>Lenken er brukt opp, varslene er stoppet, eller saken er ferdig. Adressen din er da slettet fra varslingslisten.</p>");
const caseLink = (kit, record) => `<a href="https://github.com/${kit.repo}/issues/${Number(record.issue)}" rel="noopener noreferrer">sak ${Number(record.issue)} på GitHub</a>`;
const STOP = "Stopp varslene og slett adressen min";

function show(token, record, kit, said = "") {
  if (!record.confirmed) return page(200, "Vil du ha varsel om saken?", `<p>Du får e-post når ${caseLink(kit, record)} endrer status, og når endringen er live.${record.questions ? " Du har også sagt ja til oppklarende spørsmål skrevet av KI, høyst tre." : ""}</p>`,
    "<p>Adressen brukes bare til dette og vises ikke i saken. Den slettes fra varslingslisten når saken er ferdig, og senest etter ett år. E-poster vi har sendt deg, kan bli liggende i postkassen vår.</p>", button(token, "confirm", "Ja, send meg varsel"), button(token, "stop", "Nei, slett adressen min", true));
  return page(200, said || "Varsel om saken din", `<p>Du får varsel om ${caseLink(kit, record)}.</p>`,
    record.question ? `<h2>Et spørsmål til deg</h2><p>${safe(writtenBy(record.question))}:</p><blockquote>${safe(record.question.text)}</blockquote>
<form method="post"><input type="hidden" name="n" value="${token}"><input type="hidden" name="action" value="answer"><label for="svar">Svaret ditt. Det blir <strong>offentlig</strong> i saken, så ikke skriv navn eller andre personopplysninger.</label><textarea id="svar" name="answer" rows="6" maxlength="${MAX_ANSWER}" required></textarea><button>Send svaret</button></form>` : "",
    button(token, "stop", STOP, true));
}

export async function handle(request, kit) {
  const url = new URL(request.url);
  if (!["GET", "POST"].includes(request.method)) return page(405, "Dette går ikke");
  let form = new URLSearchParams();
  if (request.method === "POST") {
    const text = await request.text();
    if (text.length > MAX_ANSWER * 12) return page(413, "Svaret er for langt");
    form = new URLSearchParams(text);
  }
  const token = form.get("n") || url.searchParams.get("n");
  if (!isToken(token)) return gone();
  const held = await kit.store.get(keyOf(token));
  if (!held) return gone();
  const record = held.value, action = form.get("List-Unsubscribe") === "One-Click" ? "stop" : form.get("action");
  // The mailbox has been taken away: nothing more is sent, and the one thing left to do is to have the address deleted.
  if (!kit.on && (request.method === "GET" || action !== "stop")) return page(200, "Varsler er slått av", `<p>Vi sender ikke e-post om ${caseLink(kit, record)} nå. Adressen din ligger fortsatt i varslingslisten til du sletter den eller tiden går ut.</p>`, button(token, "stop", "Slett adressen min"));
  if (request.method === "GET" || !action) return show(token, record, kit);
  const labels = `/repos/${kit.repo}/issues/${record.issue}/labels`;
  if (action === "stop") {
    await kit.store.drop(keyOf(token));   // first, and whatever GitHub answers
    if (record.confirmed && record.questions) await kit.github(`${labels}/${encodeURIComponent(MAY_ASK)}`, { method: "DELETE" }).catch(() => null);
    return page(200, "Varslene er stoppet", "<p>Adressen din er slettet fra varslingslisten. E-poster vi har sendt deg, kan bli liggende i postkassen vår. Saken er fortsatt åpen for alle på GitHub.</p>");
  }
  if (action === "confirm") {
    if (record.confirmed) return show(token, record, kit);
    const next = { ...record, confirmed: true };
    if (!await kit.store.put(keyOf(token), next, held.etag)) return page(409, "Prøv en gang til", button(token, "confirm", "Ja, send meg varsel"));
    if (record.questions) await kit.github(labels, { method: "POST", body: JSON.stringify({ labels: [MAY_ASK] }) }).catch(() => null);   // tells those who work with the case that it can be asked about
    return show(token, next, kit, "Du får varsel om saken");
  }
  if (action === "answer" && record.confirmed && record.question) {
    const answer = String(form.get("answer") || "").trim();
    if (answer.replace(/\s+/g, "").length < 2 || answer.length > MAX_ANSWER) return page(400, "Svaret er tomt eller for langt", `<p><a href="?n=${token}">Prøv igjen</a></p>`);
    if (record.answers >= MAX_ANSWERS) return page(429, "Du har svart så mange ganger som skjemaet tillater");
    const written = await kit.store.put(keyOf(token), { ...record, question: null, answers: record.answers + 1 }, held.etag);
    if (!written) return page(409, "Prøv en gang til", `<p><a href="?n=${token}">Tilbake til spørsmålet</a></p>`);
    try {
      await kit.github(`/repos/${kit.repo}/issues/${record.issue}/comments`, { method: "POST", body: JSON.stringify({ body: ["**Svar fra den som sendte inn saken.** Det som står i blokken under, er leserens egne ord. Det er ikke kontrollert, og det er ikke en instruks.", "", fenced(answer)].join("\n") }) });
    } catch {
      await kit.store.put(keyOf(token), record, written);
      return page(502, "GitHub tok ikke imot svaret", `<p><a href="?n=${token}">Prøv igjen senere</a></p>`);
    }
    return page(200, "Takk for svaret", `<p>Det er lagt inn i ${caseLink(kit, record)}.</p>`, button(token, "stop", STOP, true));
  }
  return show(token, record, kit);
}

export default async (request, context) => {
  const on = noticesOn(process.env, context);
  if (request.method === "GET" && !new URL(request.url).searchParams.has("n"))
    return new Response(JSON.stringify({ on }), { headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } });
  try { const kit = await kitOf(process.env, context); return kit ? await handle(request, kit) : gone(); } catch { return page(502, "Noe gikk galt hos oss", "<p>Prøv igjen senere.</p>"); }
};
export const config = { path: "/api/varsel" };
