// The counter of page views (issue #839): which kinds of pages are opened, and which kommune they are about, and how many
// views come from a kommune's own network. Never who opened them.
//
// The portal page posts { page, kommune } to /api/teller. `page` is a name from the list PAGES and `kommune` a kommune's number.
// Nothing else is taken: a request with any other field, or a word that is not on the list, is not counted. What is kept is three
// kinds of record, each a list of counts:
//   uke/2026-W53      { "kommune": 41, "for/kommuneleder": 12 }   how often each kind of page was opened that week
//   maaned/2026-12    { "4601": 17 }                             how often a page about each kommune was opened that month
//   nettverk/2026-12  { "oslo.kommune.no": 23 }                  how many views came from a network that carries a kommune's name
// They are kept apart, so that nobody can read which page was opened about which kommune, or what a kommune's staff read.
// The third is never answered to anyone: only the owner sees it, in Netlify's own list of blobs. In a small kommune it can be one person.
//
// Read from a request and then forgotten: which program sent it (robots are left out) and the country Netlify says it came from
// (only Norway and Svalbard are counted: nearly all other traffic is machines). The IP address is used for one question to the
// internet's name service (DNS): what is this network called? A name that ends in kommune.no, herad.no or suohkan.no is counted, and
// any other answer is thrown away. The address and the full name are never kept or logged. No register of addresses is used: RIPE's
// terms do not allow it for this. Most kommuner will not be found this way, since many networks are named after their supplier.

// The kinds of pages, as the router in site/portal/src/share.js names them. tests/test_teller.py holds the two together.
export const PAGES = ["front", "accuracy", "arbeidsbenk", "assistant", "bidra", "build-basis", "catalogue", "changed-doc", "changed-sections", "changes",
  "decision", "departementer", "document", "duties", "duties-doc", "duty-services", "eu-act", "farekart", "folkevalgt", "form", "formotet", "forms",
  "forms-outside", "horinger", "kommende-endringer", "kommune", "kommune-lokalt", "konsekvens", "kor-duty", "kostra-functions", "krav", "lab", "landet", "law-decision", "law-decisions",
  "lesertall", "losninger", "lovendringer", "lover", "more-duties", "mulige-feil", "om-dataene", "om-prosjektet", "outdated-references", "personvern", "produksjon", "regelide", "reporting",
  "screening", "screening-doc", "screening-forskrift", "screening-law", "search", "section", "service-area", "service-area-kommune", "service-areas",
  "service-type", "service-types", "simnorge", "slik-er-det-bygget", "supervision", "tilgjengelighet", "utforsk",
  ...["kommuneleder", "folkevalgt", "departement", "utreder", "horingsinstans", "storting", "naering", "jurist", "skjemaeier", "bedrift", "innbygger"].map(role => "for/" + role),
  ...["horing", "skjema", "paragraf", "stortinget", "naering", "motet", "jurist", "departement", "bedrift", "innbygger"].map(bench => "arbeidsbenk/" + bench),
  // the surfaces at /tvilling/, as site/tvilling/src/telling.js names them
  ...["tvillingen", "landet", "borgerreisen", "lover", "lovendringer", "stortinget", "feil", "forenkling", "forbedring", "forbedring-sak", "prototyper", "lovlab", "tjenester", "skjemaer",
    "losninger", "forvaltningen", "departement", "administrasjon", "kommune", "krav", "min", "utvalg", "simnorge"].map(surface => "ny/" + surface)];
export const SMALLEST_CELL = 10;   // the contract's smallest count of readers (core/publish/ogl_publish/privacy.py)
export const WEEKS = 12, MONTHS = 12;   // how many finished periods are shown
const COUNTRIES = ["NO", "SJ"];
const MACHINES = /bot\b|bot[/_-]|crawl|spider|slurp|headless|lighthouse|playwright|puppeteer|selenium|phantom|preview|monitor|curl|wget|python|node|axios|claude|gpt|perplexity/i;

/** The day in Norway, as "2026-12-28". */
export const dayIn = now => new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Oslo" }).format(now);
/** The ISO week a day is in: weeks begin on Monday, and week 1 is the one with 4 January. */
export function weekOf(day) {
  const d = new Date(day + "T00:00:00Z");
  d.setUTCDate(d.getUTCDate() + 4 - (d.getUTCDay() || 7));   // the Thursday of the week says which year it belongs to
  const year = d.getUTCFullYear();
  return `${year}-W${String(Math.ceil(((d - Date.UTC(year, 0, 1)) / 864e5 + 1) / 7)).padStart(2, "0")}`;
}
export const periodsOf = now => { const day = dayIn(now); return { week: weekOf(day), month: day.slice(0, 7) }; };

/** What a request asks to have counted, or null. */
export function viewOf(body) {
  if (!body || typeof body !== "object" || Array.isArray(body) || Object.keys(body).some(key => key !== "page" && key !== "kommune")) return null;
  if (!PAGES.includes(body.page)) return null;
  if (body.kommune !== undefined && !(typeof body.kommune === "string" && /^\d{4}$/.test(body.kommune))) return null;
  return { page: body.page, kommune: body.kommune || null };
}

/** One more in a record. Two at the same time: the one that comes last reads again. After six tries the view is not counted. */
async function add(store, key, name) {
  for (let tries = 0; tries < 6; tries++) {
    const found = await store.get(key), counts = found ? found.value : {};
    if (await store.put(key, { ...counts, [name]: (counts[name] || 0) + 1 }, found ? found.etag : null)) return;
    await new Promise(done => setTimeout(done, 20 + Math.random() * 60 * (tries + 1)));
  }
}

/** The kommune's domain in the names a network has, or null: "gw1.oslo.kommune.no" is "oslo.kommune.no". */
export function kommuneOfNames(names) {
  for (const name of names) { const m = /(?:^|\.)([a-z0-9-]{2,40}\.(?:kommune|herad|suohkan)\.no)\.?$/i.exec(name); if (m) return m[1].toLowerCase(); }
  return null;
}
/** namesOf(ip) -> the names of the network. No answer, or none within a second and a half, is no kommune. */
async function networkOf(ip, namesOf) {
  let timer;
  try { return kommuneOfNames(await Promise.race([namesOf(ip), new Promise(done => { timer = setTimeout(done, 1500, []); })])); }
  catch { return null; }
  finally { clearTimeout(timer); }
}

const nothing = () => new Response(null, { status: 204, headers: { "cache-control": "no-store" } });
const json = (status, value, cache = "no-store") => new Response(JSON.stringify(value), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": cache } });

/** The finished periods of one kind, the newest first, with only the counts that may be shown. */
async function finished(store, prefix, running, most) {
  const keys = (await store.keys(prefix)).map(key => key.slice(prefix.length)).filter(name => name < running).sort().reverse().slice(0, most);
  return Promise.all(keys.map(async period => {
    const { value } = await store.get(prefix + period);
    return { period, views: Object.fromEntries(Object.entries(value).filter(([, count]) => count >= SMALLEST_CELL).sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1))) };
  }));
}

/**
 * store: { get(key) -> { value, etag } | null, put(key, value, etag | null) -> whether it was written, keys(prefix) -> [key] }.
 * A period is shown when it is over. A count that grows while someone looks would tell of each single visit.
 */
export async function handle(request, { country, ip, namesOf, store, now = new Date() }) {
  const { week, month } = periodsOf(now);
  if (request.method === "GET") {
    const [weeks, months] = await Promise.all([finished(store, "uke/", week, WEEKS), finished(store, "maaned/", month, MONTHS)]);
    return json(200, { smallest_views: SMALLEST_CELL, weeks, months }, "public, max-age=3600");
  }
  if (request.method !== "POST") return json(405, { error: "Bare GET og POST." });
  if (!/^application\/json\b/i.test(request.headers.get("content-type") || "") || request.headers.get("sec-fetch-site") !== "same-origin") return json(403, { error: "Bare fra portalen selv." });
  if (!COUNTRIES.includes(country) || MACHINES.test(request.headers.get("user-agent") || "bot")) return nothing();
  let view = null;
  try { const text = await request.text(); view = text.length <= 200 ? viewOf(JSON.parse(text)) : null; } catch { /* not counted */ }
  if (!view) return nothing();
  await add(store, "uke/" + week, view.page);
  if (view.kommune) await add(store, "maaned/" + month, view.kommune);
  const network = ip ? await networkOf(ip, namesOf) : null;
  if (network) await add(store, "nettverk/" + month, network);
  return nothing();
}
