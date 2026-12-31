"use strict";
const view = document.getElementById("view");
// Two regions with one name cannot be told apart in a screen reader's list of them: two AI boxes about the same, or the same answer under two
// laws in a list. The second and later get a number (issue #1046). Views fill in as their data comes, so this follows every change.
function numberRegions() {
  const seen = new Map();
  for (const region of view.querySelectorAll("section[aria-label], [role=region][aria-label]")) {
    const name = region.dataset.name || region.getAttribute("aria-label"), n = (seen.get(name) || 0) + 1, said = n > 1 ? name + ", nr. " + n : name;
    seen.set(name, n);
    if (n > 1) region.dataset.name = name;
    if (region.getAttribute("aria-label") !== said) region.setAttribute("aria-label", said);
  }
}
if (view && typeof MutationObserver === "function") new MutationObserver(numberRegions).observe(view, { childList: true, subtree: true });
// What a tool that runs no script reads instead of the page (ogl_publish.plainpages): taken away before the first view is drawn. A script waits
// for the page's style, so the style is here by now, or it did not come at the first try: then the intro is kept, hidden, for the page to show
// if the style never comes (ogl_publish.portal GUARD).
{ const front = document.getElementById("plain-front"); if (front && front.remove && getComputedStyle(document.body).visibility !== "hidden") front.remove(); }
const TYPE = { HENVISER_TIL: "viser til", HJEMLER: "har hjemmel i", HJEMMEL_IN_TEXT: "nevner som hjemmel i teksten", ENDRER: "endrer", OPPHEVER: "opphever" };
const TYPE_IN = { HENVISER_TIL: "henvisninger", HJEMLER: "hjemler (fra forskriftens hode)", HJEMMEL_IN_TEXT: "steder der ordene «hjemmel i» står i teksten", ENDRER: "endringer", OPPHEVER: "opphevelser" };
// A legal basis is of two types (issue #174). A regulation's header names the provisions it is issued under (HJEMLER):
// that is "gitt med hjemmel her". The words "hjemmel i" in running text (HJEMMEL_IN_TEXT) are mostly a mention of
// another provision, not the provision's own basis; those are shown under their own name and never counted as issued under.
const issuedUnder = r => r.type === "HJEMLER";
const basisInText = r => r.type === "HJEMMEL_IN_TEXT";
const KIND = { law: "Lov", forskrift: "Forskrift" };

// ---- the folded menu on a phone (issue #298) --------------------------------------------------------------
// On a narrow screen the menu and the tools lie behind the button "Meny". It opens and closes them, says which with
// aria-expanded, and they close again when the reader goes to another address or presses Escape. On a wide screen the
// button is not shown and nothing is folded.
{
  const button = document.getElementById("meny-knapp"), top = button && button.closest ? button.closest(".top") : null;
  if (top) {
    const set = open => { top.classList.toggle("open", open); button.setAttribute("aria-expanded", String(open)); };
    button.addEventListener("click", () => set(!top.classList.contains("open")));
    window.addEventListener("hashchange", () => set(false));
    // A role chosen in the menu "Område" on the start page changes the page and not the address, and the page would lie under the open menu.
    document.getElementById("vis-som").addEventListener("change", () => { if (top.classList.contains("open")) { set(false); button.focus(); } });
    // Escape closes the menu from the button or from inside what it opened. In the search field Escape is the field's own.
    document.addEventListener("keydown", event => { const at = document.activeElement;
      if (event.key === "Escape" && top.classList.contains("open") && !(at && at.closest && at.closest("#search"))) { set(false); button.focus(); } });
  }
}

// ---- day and night (issue #316) ---------------------------------------------------------------------------
// The page follows the system's setting until the reader chooses. The choice is data-theme on the root element, which the
// colour tokens in styles.css read, and it is kept in the reader's own browser where the browser allows it; a kept choice
// is set as the first thing the page's script does. Utforsk follows through color-scheme.
const theme = {
  dark: () => document.documentElement.dataset.theme ? document.documentElement.dataset.theme === "dark" : !!(window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches),
  // The button says what a press gives: "Natt" by day, "Dag" by night. aria-pressed says whether night is on.
  paint(button) {
    const dark = theme.dark(), [sign, word] = button.children;
    button.setAttribute("aria-pressed", String(dark));
    button.setAttribute("aria-label", dark ? "Dag: bytt til dagvisning" : "Natt: bytt til nattvisning");   // the word that is shown comes first (WCAG 2.5.3)
    sign.textContent = dark ? "☀" : "☾"; word.textContent = dark ? "Dag" : "Natt";
  },
  choose(button) {
    const next = theme.dark() ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("lovgraf.tema", next); } catch (error) { /* kept for this visit only */ }
    theme.paint(button);
  },
};
{
  try { const kept = localStorage.getItem("lovgraf.tema"); if (kept === "dark" || kept === "light") document.documentElement.dataset.theme = kept; } catch (error) { /* no kept choice */ }
  const button = document.getElementById("tema");
  if (button && button.children && button.children.length === 2) {
    theme.paint(button);
    button.addEventListener("click", () => theme.choose(button));
    if (window.matchMedia) window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => theme.paint(button));
  }
}

// Every link that leaves the portal opens in a window of its own (the owner's order, 25 Dec 2026, issue #710), so the reader keeps the
// place: the open folds, the point in the pyramid, the text in a workbench. styles.css draws the mark and says it to a screen reader;
// a link with a name of its own (aria-label) says it there, since that name is read in place of what is drawn.
const NEW_WINDOW = "åpnes i nytt vindu";
function outward(a) {
  const to = a.getAttribute("href");
  if (!/^https?:\/\//i.test(to || "") || to.split(/[/?#]/)[2] === location.host || a.getAttribute("target")) return;
  a.setAttribute("target", "_blank");
  a.setAttribute("rel", "noopener");
  const name = a.getAttribute("aria-label");
  if (name) a.setAttribute("aria-label", name + " (" + NEW_WINDOW + ")");
}
function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") node.className = value; else if (key === "onclick") node.addEventListener("click", value); else node.setAttribute(key, value);
  }
  if (tag === "a") outward(node);
  for (const child of children.flat(Infinity)) if (child !== null && child !== undefined && child !== false) node.append(child.nodeType ? child : document.createTextNode(String(child)));
  return node;
}
const enc = encodeURIComponent;
const link = (hash, text) => el("a", { href: "#" + hash }, text);
const docName = (title, short) => short ? short.split(" – ")[0] : title;
// A document with no articles has its sections made from its parts, and such a section's number is Lovdata's own name for
// the part: "kapII", "kap3", "vedlegg3" (issue #224). It is a chapter or an appendix, shown by its own label ("Kapittel II",
// "Vedlegg 3") and never with "§" before the internal name. ogl_publish.api.section_label keeps the same rule.
// A rule of a convention is named the same way: "regel1", "regel53a" (issue #241).
const PART_WORDS = { kapittel: "Kapittel", kap: "Kapittel", vedlegg: "Vedlegg", del: "Del", regel: "Regel" };
// The prefix also matches a slug made from a title ("Delegering", "Vedlegg-til-punkt-11"); such a title starts with the same
// word and is then shown alone, so no head is made from the slug.
const sectionPart = number => { const m = /^(kapittel|kap|vedlegg|del|regel)[-_]?(.*)$/i.exec(String(number || "")); return m ? [PART_WORDS[m[1].toLowerCase()], m[2]] : null; };
// Without its title, a part's name says its number only when it is a figure or a roman numeral of two letters or more
// ("kap3", "kapII") or figures joined by dots or hyphens ("kap5.1", "kap3.4.3.3", "kap2-1", issue #248). One letter may be a chapter letter ("kapA") or the first letter of the title ("kapR" for "Råd og
// utvalg"), and the name alone cannot tell which: the word alone is given. A slug made from a title ("Delegering",
// "Vedlegg-til-punkt-11") names no part at all (QA on PR 237).
const PART_NUMBER = /^(\d+[a-z]?(?:[.-]\d+[a-z]?)*|[IVXLCDM]{2,})$/, PART_LETTER = /^[A-Z]?$/, NO_PART_NAMED = "Del av dokumentet";
// "§" is written only before a section number: digits, a letter after them, sub-numbers and a run of sections ("7", "120a",
// "8A-1", "2-1-1", "14–91"). Lovdata names the other parts of a document itself (issue #241): an article inside a named part
// of a convention or an annex ends in "a" and its number ("oas-a1", "lk-p1-aIII", "ctt-a45bis") and is shown as that article;
// any other name is made from the part's title ("Kjøleutstyr", "Barn-og-barndom", "Rule-A") and the title alone is shown, or,
// without the title, "Del av dokumentet". ogl_publish.api.section_head keeps the same rule.
const SECTION_NUMBER = /^\d+[A-Za-z]*(?:[-–]\d+[A-Za-z]*)*$/, ARTICLE_TAIL = /^[a-zæøå0-9]+(?:-[a-zæøå0-9]+)*-a(\d+[a-z]*|[IVXLCDM]+)$/;
// A section's head alone: "§ 3", "art. 5" (or as the caller writes an article), or what a part's name alone can say of it.
function sectionHead(number, art) {
  const n = String(number || ""), part = sectionPart(n);
  if (part) return PART_NUMBER.test(part[1]) ? part[0] + " " + part[1] : PART_LETTER.test(part[1]) ? part[0] : NO_PART_NAMED;
  if (n.startsWith("art-")) return (art || "Art. ") + n.slice(4);
  if (SECTION_NUMBER.test(n)) return "§ " + n;
  const article = ARTICLE_TAIL.exec(n);
  return article ? (art || "Art. ") + article[1] : NO_PART_NAMED;
}
// A section's own title, or "" when the title says nothing the head does not (issue #262). Lovdata gives each section of
// Grunnloven the title "§ 100", and the law graph gives an untitled article "Art 5": the head again, which is shown once.
// A title that starts with "§" is not shown either ("§ 3-2. Vilkår" repeats the head). ogl_publish.api.section_own_title
// keeps the same rule.
// Only a section or an article has a head made from its number; a name made from a title ("Fond") is not compared.
const OWN_NUMBER = number => { const n = String(number || ""), a = ARTICLE_TAIL.exec(n); return n.startsWith("art-") ? n.slice(4) : a ? a[1] : SECTION_NUMBER.test(n) ? n : null; };
function sectionOwnTitle(number, title) {
  const t = String(title || "").trim(), own = OWN_NUMBER(number);
  if (!t || t.startsWith("§")) return "";
  const bare = t.replace(/^(?:artikkel|art\.?)\s*/i, "").replace(/[.:]$/, "").trim();
  return own !== null && bare.toLowerCase() === own.toLowerCase() ? "" : t;
}
// A section's head and title, as a reader names it.
function sectionLabel(number, title, art) {
  const n = String(number || ""), t = String(title || "").trim(), part = sectionPart(n), head = sectionHead(n, art);
  if (part) {
    const [word, own] = part;
    if (t === own && /^[A-Z]$/.test(own)) return word + " " + own;   // "kapI" titled "I": the title says the letter is the number (issue #1076)
    if (!t || t === own || t.toLowerCase() === head.toLowerCase()) return head;
    if (t.toLowerCase().startsWith(word.toLowerCase())) return t;   // "Vedlegg 3 Skjema …"
    // "I akuttfasen av en hendelse": Lovdata names the part "kapI" after the title's first word, the preposition (issue #1114)
    if (own === "I" && /^I\s+[a-zæøå]/.test(t)) return t;
    if (own && t.startsWith(own)) {
      const rest = t.slice(own.length);
      if (!/^[0-9A-Za-zÆØÅæøå]/.test(rest)) return word + " " + t;   // "3. Delegering …"
      if (/^[A-ZÆØÅ][a-zæøå]{2}/.test(rest)) return word + " " + own + " " + rest;   // "3Delegering …": a word glued to the numeral (issue #1116)
    }
    // The title does not carry the part's number, and the name may not be a number at all: Lovdata makes "kapR" from the
    // title "Råd og utvalg". The title alone is the publisher's own words; no chapter is made up (QA on PR 237).
    return t;
  }
  const said = /^(kapittel|vedlegg|del)\s+(\S+?)[.:]?(\s|$)/i.exec(t);
  if (said && said[2] === n) return t;   // a part whose number is a bare figure, titled "Kapittel 3. …": the title says what it is
  const ownTitle = sectionOwnTitle(n, t);
  if (head === NO_PART_NAMED) return ownTitle || head;
  return head + (ownTitle ? " " + ownTitle : "");
}
function marked(snippet) {  // "[word]" from the API becomes <mark>word</mark>; everything is set as text
  const out = [];
  for (const part of String(snippet || "").split(/(\[[^\]]*\])/)) out.push(part.startsWith("[") && part.endsWith("]") ? el("mark", {}, part.slice(1, -1)) : part);
  return out;
}
// "Les dette først" is short (the owner, 22 Dec 2026: "way too big; make the point with just a couple of sentences"). The box
// shows the first sentence of each of the first two caveats when those are short. Many caveats open with a sentence of
// sixty words, and cutting one in the middle could change what it says; then the box says in two short sentences that
// there are caveats and what they are about. Every caveat stands whole in the fold right under, and a note copied from
// the page has them all. Where the data has a short form written for each caveat (caveats_nb_short, issue #415: the same
// order and length as caveats_nb), the box shows those of the first two instead, and nothing is cut or guessed here.
// A short form that is missing for one of the two sends the box back to the first rule.
const CAVEATS_SHOWN = 2, CAVEAT_SHORT = 160;
function firstSentence(words) {
  // A full stop, question mark or exclamation mark that a new sentence follows: a space and a capital letter or an opening quote.
  // "f.eks. en", "nr. 3" and "§ 3. ledd" do not end a sentence that way.
  const end = /[.!?](?=\s+[A-ZÆØÅ«"(])/u.exec(words);
  return end ? words.slice(0, end.index + 1) : words;
}
function caveats(body) {
  const norwegian = body.caveats_nb && body.caveats_nb.length, lines = norwegian ? body.caveats_nb : body.caveats;
  if (!lines || !lines.length) return null;
  const lang = norwegian ? {} : { lang: "en" };
  const written = norwegian && Array.isArray(body.caveats_nb_short) && body.caveats_nb_short.length === lines.length
    ? body.caveats_nb_short.slice(0, CAVEATS_SHOWN).map(words => typeof words === "string" ? words.trim() : "") : [];
  const given = written.length > 0 && written.every(words => words);
  const firsts = given ? written : lines.slice(0, CAVEATS_SHOWN).map(firstSentence), short = given || firsts.every(words => words.length <= CAVEAT_SHORT);
  const all = short && firsts.length === lines.length && firsts.every((words, i) => words === lines[i]);   // nothing was cut: no fold
  const point = short ? el("p", lang, firsts.join(" "))
    : el("p", {}, lines.length === 1 ? "Det er et forbehold om hvordan dette er laget og hva som ikke er med. Les det før du bruker opplysningene."
      : "Det er " + number(lines.length) + " forbehold om hvordan dette er laget og hva som ikke er med. Les dem før du bruker opplysningene.");
  return el("div", { class: "note", role: "note" }, el("strong", {}, "Les dette først"), point,
    all ? null : el("details", {}, el("summary", {}, lines.length === 1 ? "Les hele forbeholdet" : "Les alle forbeholdene (" + number(lines.length) + ")"),
      el("ul", {}, lines.map(c => el("li", lang, c)))));
}
// The sources of everything on the view: the main answer's, and those of any other answer shown with it (forms).
// What is the case for a licence that is not marked as verified. The words follow the input's own text, source by source:
// the publisher states the licence itself, and only this project's own check is missing. Where the publisher states none for what
// is shown, no licence is named at all (statesNone).
const LICENCE_NOTES = {
  "as SSB states it; not marked verified in the contract": "slik SSB selv oppgir den; prosjektet har ikke kontrollert vilkårene",
  "as the dataset's page states it; not marked verified in the contract": "slik datasettets side oppgir den; prosjektet har ikke kontrollert vilkårene",
};
// Where a reader can open each source (the owner's order, 22 Dec 2026: every source is in the view and can be opened). The key
// is what the build names the input's source by; the most telling part comes first. An address here is a page for readers, and was
// opened when it was written in. tests/test_portal_source_links.py holds the list to the sources the build knows.
const SOURCE_PAGES = [
  ["lovdata", "Lovdata", "https://api.lovdata.no/"],
  ["brreg-oppgaveregisteret", "Oppgaveregisteret", "https://data.brreg.no/oppgaveregisteret/oppslag/"],
  ["altinn-apps", "Altinn, skjemadefinisjoner", "https://docs.altinn.studio/nb/altinn-studio/v8/reference/ux/"],
  ["brreg-kor", "Kommunalt rapporteringsregister", "https://data.brreg.no/kommunalt-rapporteringsregister/oppslag/rapporteringsplikter"],
  ["brreg-enhetsregisteret", "Enhetsregisteret", "https://virksomhet.brreg.no/nb/oppslag/enheter"],
  ["ssb-kostra", "SSB, KOSTRA", "https://www.ssb.no/offentlig-sektor/kostra"],
  ["kdd-kostra-veileder", "Veileder til kontoplanen i KOSTRA", "https://www.regjeringen.no/contentassets/42f1f4bc92904f65abf65a7a355d7d57/veileder-til-kontoplanen-i-kostra-for-2025.docx"],
  ["ssb", "SSB, Statistikkbanken", "https://www.ssb.no/statbank"],
  ["stortinget", "Stortinget", "https://data.stortinget.no/"],
  ["dfo", "DFØ, statsregnskapet", "https://statsregnskapet.dfo.no/"],
  ["regjeringen.no", "Regjeringen.no, høringer", "https://www.regjeringen.no/no/dokument/hoyringar/id1763/"],
  ["ministry-circulars", "Regjeringen.no, rundskriv", "https://www.regjeringen.no/no/dokument/lover_regler/rundskriv/id1762/"],
  ["fdk", "Felles datakatalog", "https://data.norge.no/nb/services"],
  ["helsedirektoratet", "Helsedirektoratet", "https://www.helsedirektoratet.no/rundskriv"],
  ["udir", "Utdanningsdirektoratet", "https://www.udir.no/regelverk-og-tilsyn/"],
  ["nav_no", "Nav", "https://www.nav.no/samarbeidspartner/tolkning-sosialtjenesteloven"],
  ["bufdir", "Bufdir", "https://www.bufdir.no/fagstotte/produkter/"],
  ["kudos", "Kudos (DFØ)", "https://kudos.dfo.no/"],
  ["eurlex", "EUR-Lex", "https://eur-lex.europa.eu/"],
  ["dibk", "DiBK, sjekklister for byggesak", "https://sjekkliste-bygg.ft.dibk.no/"],
  ["regel-ide-kommune", "Regel-IDE, kommunetjenester", "https://finnuro.github.io/regel-ide/kommunetjenester/"],
  ["regel-ide", "Regel-IDE, tjenestekatalog", "https://finnuro.github.io/regel-ide/katalog/tjenester/"],
  ["domstol", "Høyesterett", "https://www.domstol.no/no/hoyesterett/avgjorelser/"],
  ["klimaservicesenter", "Norsk klimaservicesenter", "https://klimaservicesenter.no/kss/klimaprofiler/kommunevise-klimaprofiler"],
  ["nve-ssb-naturfare", "NVE og SSB, naturfare", "https://www.varsom.no/flom-og-jordskred/varsling/"],
  ["changes-ahead", "Stortinget, DSB og Nkom, endringer på vei for kommunene", "https://www.stortinget.no/no/Saker-og-publikasjoner/Saker/"],
  ["grants-for-kommuner", "NVE og Miljødirektoratet, tilskudd kommuner kan søke om", "https://www.nve.no/naturfare/oekonomiske-stoetteordninger-til-kartlegging-og-sikring-mot-naturfare/"],
  ["nve-dsb-hendelser", "NVE og DSB, skred og oppdrag for brannvesenet", "https://brannstatistikk.no/search"],
  ["vann-og-nett", "Helsedirektoratet og Nkom, vann og nett", "https://nkom.no/statistikk/nedlasting-av-datasett"],
  ["dsb-kommuneundersokelsen", "DSB, Kommuneundersøkelsen", "https://www.dsb.no/ros-og-beredskap/kommuner/kommuneundersokelsen/"],
  ["norskpetroleum", "Norskpetroleum.no", "https://www.norskpetroleum.no/"],
  ["nve-kraftmarkedsanalyse", "NVE, langsiktig kraftmarkedsanalyse", "https://www.nve.no/energi/analyser-og-statistikk/langsiktig-kraftmarkedsanalyse/"],
  ["statnett", "Statnett, langsiktig markedsanalyse", "https://www.statnett.no/planer-for-stromnettet/langsiktig-markedsanalyse/"],
  ["fiskeridir", "Fiskeridirektoratet, statistikk", "https://www.fiskeridir.no/statistikk-tall-og-analyse"],
  ["dirmin", "Direktoratet for mineralforvaltning, Harde fakta", "https://www.dirmin.no/hardefakta"],
  ["folkehelsestatistikk", "Helsedirektoratet, folkehelsestatistikk", "https://statistikk.fhi.no/nokkel"],
  // Several documents from several publishers: a page that shows them names each with its own link (circularsOf in lists.js), and this is where all of them are listed.
  ["kommune_own_sites", "Kommunenes egne nettsteder", "https://github.com/yazzamanz/opengovernancelab/blob/main/core/publish/sources/kommune_sources.jsonl"],
  // SIM Norge's figures read by hand: several bodies, each linked at its figure, and this is where all of them are listed.
  ["public bodies' own pages", "Andre offentlige organer, med lenke ved hvert tall", "https://github.com/yazzamanz/opengovernancelab/blob/main/core/publish/sources/simulator_figures.json"],
  ["circulars_read", "Rundskriv og veiledere lest av KI", "https://github.com/yazzamanz/opengovernancelab/blob/main/docs/lab/2026-12-22-circular-requirements.md"],
];
const sourcePage = source => SOURCE_PAGES.find(([key]) => String(source || "").includes(key)) || null;
// What Statens vegvesen says of its own handbooks: its normals set requirements, its guides help the reader (issue #721). Opened 25 December 2026.
const NORMALS_PAGE = "https://www.vegvesen.no/fag/publikasjoner/handboker/om-handbokene/";
const pageOf = p => p.page || sourcePage(p.source);   // a view can name the page of a source itself, when one source has several
// "tabell 12367, 12364" in SSB's own line: each number opens its table in Statistikkbanken.
const withTables = text => /^Kilde: Statistisk sentralbyrå/.test(text) ? text.split(/\b(\d{5})\b/).map((part, i) => i % 2 ? outside("https://www.ssb.no/statbank/table/" + part, part) : part) : [text];
// The day SSB's figures were read (issue #547). A build can use figures from an earlier day when SSB does not answer, so it is always said.
// `ssbDays` is the day or days alone, in words ("30.12.2026"), and empty when the answer does not say: the workbench puts it beside each figure (issue #1012).
const ssbDays = provenance => [...new Set((provenance || []).filter(p => p.source === "ssb-kostra" && p.retrieved_at).map(p => p.retrieved_at.slice(0, 10)))].sort().map(day).join(" og ");
const figuresRead = provenance => ssbDays(provenance) ? "Tall hentet fra SSB " + ssbDays(provenance) + "." : null;
// The sources of the view, under its heading, each with the way to it. The footer has them again with their licences.
function openableSources(provenance) {
  const pages = [...new Map(provenance.map(pageOf).filter(Boolean).map(page => [page[1] + page[2], page])).values()];
  return pages.length ? el("p", { class: "soft sources" }, pages.length === 1 ? "Kilde: " : "Kilder: ", pages.map(([, name, href], i) => [i ? " · " : "", outside(href, name)]), figuresRead(provenance) ? ". " + figuresRead(provenance) : null) : null;
}
// The act as it was announced in Norsk Lovtidend, at Lovdata. Lovdata's own id for it is "LTI/" and the link's words
// ("LTI/forskrift/2026-12-11-2762"), and its page is /dokument/ and that id. Lovtidend is there from 2001. On 22 Dec 2026 all but
// two of the acts since 2001 that Lovdata names as a last change (2,939 rows) were in its open Lovtidend files; those two get no link.
const NOT_IN_LOVTIDEND_FILES = ["forskrift/2020-06-22-2122", "forskrift/2013-10-15-1214"];
function announcedAt(href) {
  const m = /^(?:lov|forskrift)\/(\d{4})-\d{2}-\d{2}-\d+$/.exec(href || "");
  return m && Number(m[1]) >= 2001 && !NOT_IN_LOVTIDEND_FILES.includes(href) ? "https://lovdata.no/dokument/LTI/" + href : null;
}
const announced = (href, words) => { const at = announcedAt(href); return at ? outside(at, words) : words; };
const OUR_READING = "Dette er vår lesning av loven, ikke en juridisk vurdering.";
// The ground on which a text is reused when its publisher states no licence for it (issue #456). It is not the publisher's word.
const REUSE_GROUNDS = {
  "åndsverkloven § 14 første ledd; offentleglova § 7; åndsverkloven § 29": "forslag og uttalelser fra offentlige organer om loven og hvordan den brukes, er uten opphavsrett (åndsverkloven § 14), og dokumentene er åpne (offentleglova § 7)",
  "offentleglova/vidarebruk": "dokumenter fra offentlige organer er åpne (offentleglova § 7)",
  "åndsverkloven § 14": "lover, forskrifter, vedtak og rettsavgjørelser er uten opphavsrett (åndsverkloven § 14)",
  "åndsverkloven § 29": "korte sitater fra det som er publisert, er lov når kilden er oppgitt (åndsverkloven § 29)",
};

// Lovdata's pack of regulations holds other kinds of document too (issue #570). plainpages.py has the same words.
const REGULATION_KINDS = { SF: ["forskrift", "forskrifter"], DEL: ["delegering eller ikraftsetting", "delegeringer og ikraftsettinger"],
  INS: ["instruks eller lignende", "instrukser og lignende"], STV: ["stortingsvedtak", "stortingsvedtak"] };
const REGULATIONS_HOLD = "Forskrifter telles her som alle dokumenter i Lovdatas fil for sentrale forskrifter. Den fila har også delegeringer, ikraftsettinger, instrukser og stortingsvedtak.";
// "781 lover, … og 116 stortingsvedtak": the laws and each kind of the rest, which add up to all the documents. Null when the build does not say.
function documentsByKind(documents, notes) {
  const held = ((notes || {}).law_graph || {}).regulations_by_dokid;
  if (!held) return null;
  const words = k => REGULATION_KINDS[k] || [k ? "merket " + k + " i Lovdatas dokumentnummer" : "uten dokumentnummer fra Lovdata"].flatMap(rest => ["dokument " + rest, "dokumenter " + rest]);
  const laws = documents - Object.values(held).reduce((sum, n) => sum + n, 0);
  const keys = [...Object.keys(REGULATION_KINDS), ...Object.keys(held).filter(k => !REGULATION_KINDS[k]).sort()];
  const said = [number(laws) + (laws === 1 ? " lov" : " lover"), ...keys.map(k => number(held[k] || 0) + " " + words(k)[held[k] === 1 ? 0 : 1])];
  return said.slice(0, -1).join(", ") + " og " + said[said.length - 1];
}
const licenceNote = licence => { if (!licence) return "prosjektet har ikke funnet noen lisens fra utgiveren"; const m = /\((.*)\)\s*$/.exec(licence || ""); return (m && LICENCE_NOTES[m[1]]) || "ikke kontrollert av prosjektet"; };
// The terms of one source. A licence is named only where the publisher states one; without it the line gives the ground for
// reuse and no warning, since what a public body has published itself needs no licence (the owner's rule, AGENTS.md rule 6).
// NOT_FOR_THESE is the build's own test (licence_stated in ogl_publish/build.py): a licence the publisher states for something
// else than what is shown here is none. tests/test_plain_pages.py holds the two together.
const NOT_FOR_THESE = /\(.*\b(?:not stated|not confirmed|not marked verified for these pages)\b.*\)/;
const statesNone = p => !!REUSE_GROUNDS[p.reuse_basis] && (!p.licence || NOT_FOR_THESE.test(p.licence));
function termsOf(p) {
  const ground = REUSE_GROUNDS[p.reuse_basis], bare = (p.licence || "ikke oppgitt").replace(/\s*\(.*\)$/, "");
  return [statesNone(p) ? null : "Lisens: " + (p.licence_verified ? bare + " (bekreftet)." : bare + " (" + licenceNote(p.licence) + ")."),
    ground ? "Vi kan bruke innholdet fordi " + ground + ". " + OUR_READING : null].filter(Boolean).join(" ");
}
// The view's own line of sources, as openableSources and the views that write their own draw it.
const SOURCE_LINE = ".sources:not(details)";
function foot(body, ...others) {
  const footer = document.getElementById("foot");
  footer.replaceChildren();
  if (!body) return;
  const pill = document.getElementById("status");
  const newest = [(body.build.law_data_as_of || {}).laws, (body.build.law_data_as_of || {}).regulations].filter(Boolean).sort().pop();
  const asOf = body.build.law_data_as_of || {};
  if (newest) { pill.hidden = false; pill.replaceChildren("Lover per " + day(asOf.laws) + " · forskrifter per " + day(asOf.regulations)); }
  const dates = body.build.law_data_as_of || {};
  const heading = view.querySelector("h1"), sources = openableSources([body, ...others.filter(Boolean)].flatMap(b => b.provenance));
  const place = view.querySelector("[data-sources-here]");   // where the text under the heading is this project's own, the line stands at what does come from there
  // A folded list of sources under one claim (details.sources, buildbasis.js) is not the view's line of sources: the reader sees
  // none of it until they open it, so the line still stands under the heading (issue #1177).
  if (heading && sources && !view.querySelector(SOURCE_LINE + ", [data-own-sources]")) { if (place) place.replaceChildren(sources); else heading.after(sources); }
  footer.append(
    el("p", {}, el("strong", {}, "Betaversjon. Forvaltningstvilling Norge er et privat initiativ og et åpent kildekodeprosjekt, ikke en tjeneste fra en offentlig myndighet.")),
    el("p", {}, "Lovdata endret sist lovene ", (dates.laws || "ukjent").slice(0, 10), " og forskriftene ", (dates.regulations || "ukjent").slice(0, 10),
       ". Lovdata endrer filene hver natt; denne siden følger ikke med før et nytt bygg er lagt ut. Bygg ", el("code", {}, body.build.id), "."),
    ...[...new Set([body, ...others.filter(Boolean)].flatMap(b => b.provenance).map(p => JSON.stringify([p.attribution, pageOf(p), termsOf(p)])))]
      .map(line => JSON.parse(line)).map(([attribution, page, terms]) => el("p", {}, withTables(attribution.replace(/\.?$/, ".")), " ", terms, page ? [" ", outside(page[2], "Åpne kilden: " + page[1]), "."] : null)));
}
function more(body, load) {
  if (!body.page || !body.page.next_after) return null;
  const button = el("button", { type: "button" }, "Vis flere");
  button.addEventListener("click", async () => { button.disabled = true; await load(body.page.next_after, button); });
  return button;
}
// ---- the shared table (issue #302) -------------------------------------------------------------------------
// One table for lists of rows a reader sorts and narrows: a caption, a header cell per column that sorts on a press, a text
// field that narrows on what the columns say, and 50 rows at a time. A column is { head, value, number, cell }: value(row)
// is what is sorted and searched, cell(row) what is shown when that is more than the value. Sorting is the reader's own
// choice of order; nothing here scores or ranks. On a narrow screen each row is set as a small block, with the column's
// head before each value (data-head), and the order is chosen in the head row as before. options: { id, label, hint, text, keep(row), extra, empty, sort, down, of }.
const TABLE_ROWS = 50;
function dataTable(caption, columns, rows, options) {
  const o = options || {}, id = o.id || "tabell";
  let sort = o.sort === undefined ? null : o.sort, down = !!o.down, page = 0, text = o.text || "", seen = [];
  const body = el("tbody"), count = el("p", { class: "soft count", role: "status" }), pager = el("p", { class: "pager" });
  const field = el("input", { type: "search", id: id + "-filter", value: text, placeholder: o.hint || null, autocomplete: "off" });
  const heads = columns.map((c, i) => el("th", { scope: "col", class: c.number ? "num" : null },
    el("button", { type: "button", onclick: () => { if (sort === i) down = !down; else { sort = i; down = !!c.number; } page = 0; draw(); } }, c.head)));
  const said = v => v === null || v === undefined || v === "" ? "–" : v;
  function draw() {
    const needle = text.trim().toLowerCase();
    seen = o.keep ? rows.filter(o.keep) : rows;
    // `also` (words.js, formWords) reads the text with a list of everyday words too. A row the list alone gives is shown, and the line under the field says so.
    const has = (r, words) => columns.some(c => String(c.value(r) === null || c.value(r) === undefined ? "" : c.value(r)).toLowerCase().includes(words)), also = needle && o.also ? o.also(needle) : null;
    const byList = also ? seen.filter(r => !has(r, needle) && has(r, also.text)).length : 0;
    if (needle) seen = seen.filter(r => has(r, needle) || (also && has(r, also.text)));
    if (sort !== null) {
      const c = columns[sort];
      seen = [...seen].sort((a, b) => { const x = c.value(a), y = c.value(b);   // a row without the value comes last, whichever way the column is ordered
        if (x === null || x === undefined || x === "") return 1; if (y === null || y === undefined || y === "") return -1;
        return (down ? -1 : 1) * (c.number ? x - y : String(x).localeCompare(String(y), "nb", { numeric: true })); });   // numbers inside words by their size: § 2 before § 10
    }
    heads.forEach((h, i) => h.setAttribute("aria-sort", sort === i ? (down ? "descending" : "ascending") : "none")); if (o.sorted) o.sorted(sort, down);
    const pages = Math.max(1, Math.ceil(seen.length / TABLE_ROWS)); if (page >= pages) page = 0;
    body.replaceChildren(...seen.slice(page * TABLE_ROWS, (page + 1) * TABLE_ROWS).map(r => el("tr", {}, columns.map((c, i) =>
      el(i ? "td" : "th", { scope: i ? null : "row", class: c.number ? "num" : null, "data-head": i ? c.head : null }, c.cell ? c.cell(r) : c.number ? said(c.value(r) === null || c.value(r) === undefined ? null : number(c.value(r))) : said(c.value(r)))))));
    body.setAttribute("data-rows", seen.length);   // all of them, also those on other pages of the table: the short note counts from it
    if (!seen.length) body.append(el("tr", {}, el("td", { colspan: columns.length }, o.empty || "Ingen rader passer.")));
    count.replaceChildren(number(seen.length) + " av " + number(o.of === undefined ? rows.length : o.of) + " rader", ...(byList ? [". " + o.alsoSaid(also)] : []));   // "of" is the whole list when the rows given are already a part of it
    pager.replaceChildren(...(pages > 1 ? [el("button", { type: "button", disabled: page === 0 ? "" : null, onclick: () => { page--; draw(); } }, "Forrige"),
      " Side " + (page + 1) + " av " + pages + " ", el("button", { type: "button", disabled: page >= pages - 1 ? "" : null, onclick: () => { page++; draw(); } }, "Neste")] : []));
  }
  field.addEventListener("input", () => { text = field.value; page = 0; draw(); });
  const node = el("div", { class: "datatable" }, el("div", { class: "tablebar" }, o.bare ? null : el("label", { for: id + "-filter" }, o.label || "Avgrens", field), o.extra || null, count),
    el("div", { class: "figures-wrap" }, el("table", { class: "rows" }, el("caption", {}, caption), el("thead", {}, el("tr", {}, heads)), body)), pager);
  node.redraw = () => { page = 0; draw(); };
  node.order = (i, turn) => { down = turn ? !down : !!columns[i].number; sort = i; page = 0; draw(); };   // the same as pressing a heading; `turn`: the other way round
  node.rows = () => seen;   // every row the reader has narrowed to, in the order shown, also those on other pages
  draw();
  return node;
}
// A view waits for its data, and the reader can move on meanwhile (issue #1045). The router turns the page before it opens a view.
// A view that waits takes `const movedOn = pageWatch()` first and asks `if (movedOn()) return;` after its last wait, before it draws,
// names the page (visit) or writes the address. So a late answer never draws over the page the reader has moved to.
let pagesTurned = 0;
function turnPage() { pagesTurned++; }
function pageWatch() { const mine = pagesTurned; return () => mine !== pagesTurned; }
function show(...nodes) { view.replaceChildren(...nodes.flat(4).filter(n => n !== null && n !== undefined && n !== false)); }
// A view that could not be made is a view too: it has a heading, so the tab and a screen reader say that it failed.
// A part of a view that a build may lack is asked for with .catch(notThere): null when it is not there. A request that did
// not get through is passed on, so the view fails as a whole and says so (issue #449); it is never shown as "not in the data".
function notThere(error) { if (error && error.failed) throw error; return null; }
// The same for one part of a view: plain words and a button that asks for that part again.
const notFetched = (what, again, label = "Prøv igjen") => el("div", { class: "notfetched" }, el("p", { class: "error", role: "alert" }, "Vi fikk ikke hentet " + what + " akkurat nå. Det betyr ikke at noe mangler."),
  el("p", {}, el("button", { type: "button", onclick: again }, label)));
function fail(error) {
  const again = error && error.failed ? el("p", {}, el("button", { type: "button", onclick: () => route() }, "Prøv igjen")) : error && error.reload ? el("p", {}, el("button", { type: "button", onclick: () => location.reload() }, "Last siden på nytt")) : null;
  show(el("h1", { class: "small" }, error && error.failed ? "Vi fikk ikke hentet siden" : "Det gikk ikke"),
    el("p", { class: "error", role: "alert" }, error && error.failed ? "Vi fikk ikke hentet dataene akkurat nå. Det kan være en feil hos oss eller i nettforbindelsen din. Det betyr ikke at opplysningene mangler. Prøv igjen om litt." : error.message), again);
  foot(null);
}

// Large parts that few readers open are files of their own and come when they are opened (issue #1072). page.html says which, and the
// build writes the files of each part here (ogl_publish.portal.split). LATER is empty where the page is joined whole: the part is here
// already. The name of a file holds a mark of what is in it, so a page that has stood open since before the portal was updated asks for a
// file that is gone, and says so.
const LATER = {};
const partsAsked = new Map();
function fetchPart(name) {
  const get = file => new Promise((done, lost) => {
    const node = file.endsWith(".css") ? el("link", { rel: "stylesheet", href: file }) : el("script", { src: file });
    node.addEventListener("load", done);
    node.addEventListener("error", () => { node.remove(); lost(file); });
    document.head.append(node);
  });
  const again = file => new Promise(done => setTimeout(done, 400)).then(() => get(file));   // a fault in passing is tried once more, as for the data
  if (!partsAsked.has(name)) partsAsked.set(name, Promise.all((LATER[name] || []).map(file => get(file).catch(again))).catch(() => {
    partsAsked.delete(name);
    throw Object.assign(new Error("Vi fikk ikke hentet denne delen av portalen. Portalen kan være oppdatert siden du åpnet den. Last siden på nytt."), { reload: true });
  }));
  return partsAsked.get(name);
}

// Whether a law or regulation was in force on the day of Lovdata's pack (issue #255). The build reads Lovdata's own field
// "I kraft fra" against that day (ogl_publish.inforce); the page says what the field says, with the day, and adds nothing.
// A law that is passed and not in force is never shown as current law without these words beside it.
const IT = { law: ["loven", "Loven"], forskrift: ["forskriften", "Forskriften"] };
const itOf = d => IT[d.kind] || ["dokumentet", "Dokumentet"];
// A section with no EU act of its own can stand in a document that says it carries some out (issue #1029). `n` is how many; null when there are none.
const documentCarriesOut = (d, n) => !n ? null : itOf(d)[1] + " sier selv at den gjennomfører " + number(n) + (n === 1 ? " EU-rettsakt. Vi vet ikke om den har noe med paragrafen å gjøre." : " EU-rettsakter. Vi vet ikke hvilke av dem paragrafen gjelder.");
const euListOf = d => link("document/" + enc(d.id) + "/eu", "Se EU-rettsaktene " + itOf(d)[0] + " lenker til");
const kindOfId = id => String(id || "").startsWith("law:") ? "law" : "forskrift";
// A decree in Norsk Lovtidend can have set the law in force while the field lags (issue #283): decree is {state, date, in_part}.
// "set" replaces the words "ikke i kraft"; "ahead" gives the date the field lacks. Neither says that the whole law is meant.
function inForceWords(state, next, kind, decree) {
  if (state === "not_in_force" && decree && decree.state === "set") return (decree.in_part ? "Delvis satt i kraft" : "Helt eller delvis satt i kraft") + " ved forskrift fra " + day(decree.date);
  const from = next || (decree && decree.state === "ahead" ? decree.date : null);
  if (state === "not_in_force") return (kind === "law" ? "Vedtatt, ikke i kraft" : "Ikke i kraft") + (from ? " før " + day(from) : "");
  return state === "in_force_in_part" ? "Bare delvis i kraft" : null;
}
function inForceTag(...about) { const words = inForceWords(...about); return words ? el("span", { class: "tag warn" }, words) : null; }
// The decrees themselves, as Lovtidend has them: title, id, the day announced and the field "I kraft fra" as written.
function decreeList(d) {
  const found = d.in_force_decrees;
  if (!found) return null;
  const one = found.decrees.length === 1;
  return el("div", { id: "ikraftsetting" },
    el("p", {}, "Norsk Lovtidend har " + (one ? "en forskrift" : number(found.decrees.length) + " forskrifter") + " om ikraftsetting av " + itOf(d)[0] + ":"),
    el("ul", {}, found.decrees.map(x => el("li", {}, x.title.replace(/\.$/, "") + " (" + x.legacy_id + ")", x.published ? ", kunngjort " + day(x.published.slice(0, 10)) : "",
      x.date_in_force_raw ? [", «I kraft fra: ", x.date_in_force_raw, "»."] : "."))),
    el("p", { class: "soft" }, (one ? "Teksten i forskriften sier hvilke deler av " : "Teksten i forskriftene sier hvilke deler av ") + itOf(d)[0] + " som er satt i kraft. Det er ikke lest inn i dataene."));
}
function inForceNote(d) {
  const [it, It] = itOf(d);
  const field = d.date_in_force_raw ? ["Lovdata oppgir «I kraft fra: ", d.date_in_force_raw, "»."] : ["Lovdata oppgir ingen dato for ikrafttredelse."];
  const asOf = d.in_force_as_of ? " per " + day(d.in_force_as_of) : "";
  const decree = d.in_force_decrees || {};
  if (d.in_force_state === "not_in_force" && decree.state === "set") {
    return el("div", { class: "note", role: "note", id: "ikraft" },
      el("strong", {}, (decree.in_part ? "Deler av " + it + " er satt i kraft" : It + ", eller deler av den, er satt i kraft") + " ved forskrift fra " + day(decree.date) + ". "),
      "Lovdatas felt har ikke fått med dette" + asOf + ". ", field, decreeList(d));
  }
  if (d.in_force_state === "not_in_force") {
    return el("div", { class: "note", role: "note", id: "ikraft" },
      el("strong", {}, (d.kind === "forskrift" ? "Forskriften er fastsatt, men var ikke i kraft" : "Loven er vedtatt, men var ikke i kraft") + asOf + ". "),
      d.in_force_next ? It + " trer i kraft " + day(d.in_force_next) + ". "
        : decree.state === "ahead" ? (decree.in_part ? "Deler av " + it + " trer" : It + ", eller deler av den, trer") + " i kraft " + day(decree.date) + " ved forskrift. " : "Dataene har ingen dato for når " + it + " trer i kraft. ", field,
      " Teksten var derfor ikke gjeldende rett da dataene ble hentet.", decreeList(d));
  }
  if (d.in_force_state === "in_force_in_part") {
    return el("div", { class: "note", role: "note", id: "ikraft" }, el("strong", {}, "Bare deler av " + it + " var i kraft" + asOf + ". "),
      "Neste del trer i kraft " + day(d.in_force_next) + ". ", field, " Dataene sier ikke hvilke paragrafer som er i kraft.", decreeList(d));
  }
  if (d.in_force_state === "in_force_open") {
    return el("p", { class: "soft", id: "ikraft" }, field, " Feltet sier også at noen skal bestemme når deler av " + it + " trer i kraft, og dataene sier ikke om alle deler er satt i kraft.");
  }
  return d.date_in_force_raw ? el("p", { class: "soft", id: "ikraft" }, field) : null;
}
// A law not in force that says in its own words that it repeals another: the new forvaltningslov and the one of 1967.
// Only the build's OPPHEVER references to a whole document are used; nothing is called repealed before it is.
function repealNotes(d) {
  const [it] = itOf(d);
  const named = x => link("document/" + enc(x.id), docName(x.title, x.short_title) + " (" + citeId(x.id) + ")");
  const out = [];
  // A new law a decree has set in force, though Lovdata's field does not say so yet (issue #283): not "ikke i kraft".
  const isSet = x => (x.in_force_decree || {}).state === "set";
  const set = (d.will_be_repealed_by || []).filter(isSet), by = (d.will_be_repealed_by || []).filter(x => !isSet(x));
  if (set.length) {
    out.push(el("div", { class: "note", role: "note", id: "ny-lov-satt-i-kraft" },
      el("strong", {}, "Nye regler som etter sin egen tekst opphever denne, er helt eller delvis satt i kraft: "),
      set.map((x, i) => [i ? ", " : "", named(x), " (ved forskrift fra " + day(x.in_force_decree.date) + ")"]), ". Denne " + it + " står fortsatt i Lovdatas data over gjeldende regler" + (d.in_force_as_of ? " per " + day(d.in_force_as_of) : "") + "."));
  }
  if (by.length) {
    out.push(el("div", { class: "note", role: "note", id: "ny-lov" },
      el("strong", {}, (by.length === 1 ? "En ny " + (kindOfId(by[0].id) === "law" ? "lov" : "forskrift") + " som etter sin egen tekst opphever denne, er vedtatt, men ikke i kraft: "
        : "Nye regler som etter sin egen tekst opphever denne, er vedtatt, men ikke i kraft: ")),
      by.map((x, i) => [i ? ", " : "", named(x), x.in_force_next ? " (trer i kraft " + day(x.in_force_next) + ")"
        : x.in_force_decree ? " (" + (x.in_force_decree.in_part ? "deler av den " : "hele eller deler av den ") + "trer i kraft " + day(x.in_force_decree.date) + " ved forskrift)" : " (dataene har ingen dato for når den trer i kraft)"]), ". ",
      d.in_force_state === "in_force" && !set.length ? "Til da er det denne " + it + " som er i kraft, ifølge Lovdatas data" + (d.in_force_as_of ? " per " + day(d.in_force_as_of) : "") + "." : ""));
  }
  if (d.will_repeal) {
    const what = d.will_repeal.map((x, i) => [i ? ", " : "", named(x)]), them = d.will_repeal.length === 1 ? "den" : "de";
    // With a decree some part is in force; whether that part is the one that repeals is not read, and the page says so.
    out.push(el("p", { id: "opphever" }, el("span", { class: "tag draft" }, "Opphever"), isSet({ in_force_decree: d.in_force_decrees })
      ? [" " + itOf(d)[1] + " sier i sin egen tekst at den opphever ", what, ". Dataene sier ikke om den bestemmelsen er satt i kraft, og " + them + " står fortsatt i Lovdatas data over gjeldende regler."]
      : [" Når " + it + " trer i kraft, opphever den etter sin egen tekst ", what, ". Til da står " + them + " i Lovdatas data over gjeldende regler."]));
  }
  return out.length ? el("div", {}, out) : null;
}
// Lovdata's link goes to another document, but the words beside it name none, and the document it stands in has a
// section with the same number (issue #313). A mark: the link is shown as Lovdata has it.
function ownNumberNote(row) {
  return row.own_section_number == null ? null : el("div", { class: "soft" }, el("span", { class: "tag warn" }, "Merket lenke"),
    "Henvisningen følger Lovdatas lenke. Ordene rett ved lenken nevner ingen annen lov eller forskrift, og ", docName(row.from_document_title, row.from_document_short_title),
    " har selv en " + sectionHead(row.own_section_number) + ". Lenken kan gå til feil dokument. Den er merket, ikke rettet.");
}
// Where Lovdata's link stands when it is outside the document's sections (issue #312). Remarks explain a regulation and do not bind.
const placeWords = row => row.place === "remarks" ? " · står i merknadene til dokumentet, som forklarer det og ikke er en del av reglene"
  : row.place ? " · står utenfor paragrafene, for eksempel i innledningen, en delegering eller et vedlegg" : "";
