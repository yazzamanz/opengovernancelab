// ---- views ----------------------------------------------------------------------------------------------
// ---- the front page: what the portal can be used for today, and what is on its way -----------------------
const number = n => Number(n).toLocaleString("nb-NO");
const MONTH_NAMES = ["januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember"];
// "2026-11" is a source that gives the month and no day: "november 2026".
// ---- links that lead out (issue #424) ------------------------------------------------------------------------
// Every link to another site is made here. One that answered 404 or 410 when the project last asked is not offered as a link:
// the words stand as text, with the answer, the day, and the address as the source gives it. One that gave no clear answer is
// still a link, with a note of what was seen: a reader may well get through. Nothing more is said: a dead link does not say
// that a page or a form is withdrawn. A build without the check, or an address it has not seen, gives a plain link.
const linksNoted = new Map();
async function readLinkStatus() {
  try { for (const row of (await everyRow("/link-status", { verdict: "noted" })).data) linksNoted.set(row.url, row); } catch (error) { /* no check in this build */ }
}
const isWebAddress = address => /^https?:\/\/[^\s/]+\S*$/i.test(address || "");
// A source may leave out https:// ("www.altinn.no"); a browser would then read the address as a page of this site.
const whole = address => /^([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}([/?#]\S*)?$/i.test(address || "") ? "https://" + address : address;
// What is to be said of an address: the words, and whether it is still a link. Null when there is nothing to say.
function linkNote(address) {
  if (!isWebAddress(whole(address))) return { link: false, words: "Kilden oppgir ikke en hel nettadresse, så dette er ikke en lenke." };
  const row = linksNoted.get(address);
  // One failed connection may be the checker's own network and says nothing of the page, so the reader is told nothing (issue #1030)
  if (!row || (row.verdict === "error" && !row.http_status)) return null;
  const on = " da vi sjekket den " + day(row.checked_on) + ".", status = row.http_status;
  if (row.verdict === "dead") return { link: false, words: "Lenken svarte " + status + on };
  if (row.verdict === "moved_home") return { link: true, words: "Lenken førte til forsiden av et nettsted" + on };
  if (row.verdict === "unclear") return { link: true, words: status >= 400 ? "Lenken svarte " + status + on : "Det var uklart om lenken førte til riktig side" + on };
  return { link: true, words: status >= 500 ? "Nettstedet svarte med feil " + status + on.replace("den", "lenken") : "Vi kom ikke fram til siden" + on.replace("den", "lenken") };
}
// The link alone, or the words where the address was dead. Who calls this says the note in its own place: the workbench's copied text does.
const linkUnlessDead = (address, words, note = linkNote(address)) => note && !note.link ? words : el("a", { href: whole(address), rel: "noopener" }, words);
function outside(address, words) {
  if (!address) return words;
  const note = linkNote(address);
  const shown = linkUnlessDead(address, words, note);
  return note ? el("span", {}, shown, ". ", el("span", { class: "soft linknote" }, note.words, note.link ? null : [" Adressen er ", el("code", {}, address)])) : shown;
}
const day = text => { const m = /^(\d{4})-(\d{2})(?:-(\d{2})|$)/.exec(text || ""); return !m ? "ukjent dato" : m[3] ? Number(m[3]) + "." + Number(m[2]) + "." + m[1] : MONTH_NAMES[Number(m[2]) - 1] + " " + m[1]; };
const REPO = "https://github.com/yazzamanz/opengovernancelab";
const ISSUES = REPO + "/issues/";
const NOW = [
  { thing: "stortinget", title: "Hva krever staten av kommunene, og har de økonomi til det?", roles: ["storting", "utreder"], draft: true,
    text: "Se kravene i lover, forskrifter og noen rundskriv sammen med økonomien i alle kommunene, og hva som skjer fram til 2050. Øverst står en kort oppsummering fra KI med valg Stortinget står foran.",
    go: ["landet", "Se bildet for hele landet"],
    limits: "Pliktene er funnet av et program og KI og er ikke validert. Et antall sier ikke hvor tungt et krav er. Hva kravene koster, har ingen regnet ut." },
  { thing: "lover", title: "Hva viser til en paragraf?", roles: ["utreder", "jurist"],
    text: "Velg en paragraf og se hvilke forskrifter som har hjemmel i den, og hvilke andre bestemmelser som viser til den.",
    go: ["section/" + encodeURIComponent("section:1967-02-10-0:kapittel-6-paragraf-1"), "Se eksempel: forvaltningsloven § 28"],
    limits: "Dekker gjeldende lover og sentrale forskrifter. Rundskriv, rettsavgjørelser og forarbeider er bare delvis med, og står på siden til hver paragraf." },
  { thing: "lover", title: "Hvilke EU-rettsakter nevner regelverket?", roles: ["utreder"],
    text: "Se hvilke lover og forskrifter som lenker til en EU-rettsakt, og hvilke av dem som selv sier at de gjennomfører den. De fleste lenkene bare nevner rettsakten.",
    go: ["eu-act/32016r0679", "Se eksempel: personvernforordningen"],
    limits: "Opplysningen er dokumentets egen og er ikke kontrollert mot EØS-avtalen. Hvilken artikkel en paragraf gjennomfører, er ikke kartlagt." },
  { thing: "lover", title: "Søk i lovteksten",
    text: "Søk etter ord i alle paragrafer eller i titler, og gå rett til paragrafen.",
    go: ["search/section/" + encodeURIComponent("rett til plass i barnehage"), "Se eksempel: rett til plass i barnehage"],
    limits: "Søket finner ord, ikke mening, og skriver ingen svar. Et treff er alltid tekst fra kilden." },
  { thing: "lover", title: "Hva har endret en paragraf?", roles: ["storting", "utreder"],
    text: "Se hvilke lover som har endret en paragraf, nyeste først, slik Lovdata oppgir det i noten under paragrafen. For lover fra 2001 står proposisjonen, innstillingen og Stortingets lovvedtak ved siden av.",
    go: ["section/" + encodeURIComponent("section:2005-06-17-64:kapittel-4-paragraf-6"), "Se eksempel: barnehageloven § 16"],
    limits: "Gjelder lover, ikke forskrifter. Hva hver endring gikk ut på, er ikke med. Stortingets vedtak er med for lover kunngjort fra 2001, slik Lovdata oppgir det; saken og voteringene er med for de to nyeste sesjonene." },
  { thing: "tjenester", title: "Hvilke tjenester yter kommunen, og hvor står det i loven?", roles: ["kommuneleder", "jurist", "innbygger"], draft: true,
    text: "Et utkast: tjenester kommuner og fylkeskommuner yter, hver med paragrafene den bygger på. I tillegg tjenestene offentlige organer selv har registrert i Felles datakatalog.",
    go: ["service-types", "Se tjenestene og paragrafene"],
    limits: "Listen er skrevet av KI og er ikke validert av noen som kjenner fagfeltet. Modell og dato står ved listen. Den er ikke fullstendig. I Felles datakatalog oppgir nesten ingen tjenester en lovhjemmel." },
  { thing: "tjenester", title: "Hvor mange bruker tjenesten, og hva koster den?", roles: ["kommuneleder", "utreder", "departement"], draft: true,
    text: "For sju tjenesteområder, som barnehage, grunnskole og barnevern: en paragraf prosjektet har koblet tjenesten til, hvor mange brukere SSB teller, og hva kommunene brukte i regnskapet, for landet og kommune for kommune.",
    go: ["service-areas", "Se tjenesteområdene"],
    limits: "Koblingen fra paragraf til tjenesteområde er prosjektets egen og er ikke validert. Tallene gjelder hele tjenesteområdet, ikke paragrafen. Statens utgifter er ikke med." },
  { thing: "lovendringer", title: "Hva endres i lovene, og når?", roles: ["kommuneleder", "horingsinstans", "storting", "utreder", "departement", "jurist", "naering", "bedrift"], draft: true,
    text: "Se alt som er på vei, det nærmeste først: endringer med en dato, endringer uten dato, lovforslag i Stortinget og høringer du kan svare på. Velg kommune og tjenesteområde.",
    go: ["lovendringer", "Se lovendringene"],
    limits: "Hva en endring vil koste, er ikke regnet ut. Merket for kommuner og koblingen til tjenester er ikke validert. Lokale forskrifter og rundskriv er ikke med." },
  { thing: "lovendringer", title: "Hvilke høringer kan jeg svare på nå?", roles: ["horingsinstans", "kommuneleder", "storting", "innbygger", "bedrift"], draft: true,
    text: "Høringene i Stortingets komiteer og fra departementene, med den nærmeste fristen først. Høringer som kan angå kommuner, er merket med ordene merket bygger på.",
    go: ["horinger", "Se høringene"],
    limits: "Departementenes høringer hentes ikke hver dag, så de nyeste kan mangle. Merket for kommuner bygger på leting etter ord og på KI-oppsummeringer, og er ikke validert. Høringer fra direktorater er ikke med." },
  { thing: "stortinget", title: "Hva skjedde med loven i Stortinget?", roles: ["storting", "horingsinstans"],
    text: "Se et lovvedtak sammen med forslaget, komiteens innstilling, behandlingen dato for dato og voteringene med tall, slik Stortinget oppgir dem.",
    go: ["law-decisions", "Se lovvedtakene, nyeste først"],
    limits: "Bare de to nyeste sesjonene er lest. Hvem som stemte hva, er ikke med, og departementets høring før forslaget er ikke koblet på ennå." },
  { thing: "verktoy", title: "Hvis vi endrer denne bestemmelsen, hvem påvirkes, og hva koster det?", roles: ["storting", "utreder", "departement", "kommuneleder", "folkevalgt", "jurist", "horingsinstans"], draft: true,
    text: "Velg en paragraf. Se hvilke kommuner som kan bli påvirket, hvor mange innbyggere det gjelder, hva tjenestene koster i dag, og hvilke tjenester som må sjekkes. Sett inn din egen prosent og se beløpet for landet og for én kommune.",
    go: ["konsekvens", "Velg en paragraf"],
    limits: "Viser hva som bygger på paragrafen i dag, ikke hva en endring vil føre til. KI har koblet tjenestene til paragrafene, og det er ikke validert. Tallene gjelder hele tjenester. For mange paragrafer mangler koblingen, og da sier siden det." },
  { thing: "verktoy", title: "Hva berøres hvis en paragraf endres eller oppheves?", roles: ["utreder", "kommuneleder", "horingsinstans", "departement"], draft: true,
    text: "Skriv en endring rett i lovteksten og se med en gang hvilke forskrifter, henvisninger, veiledere og tjenester den treffer. Vurder hver av dem, la din egen KI se på det, og sammenlign flere forsøk. Der det finnes regnskap, kan du regne på kostnaden også.",
    go: ["lab", "Åpne lovlaben"],
    limits: "Laben viser hva noen må se på, og avgjør ikke hva endringen vil bety. Prosenten er din egen. Regnskapstall finnes for sju tjenesteområder, og gjelder området, ikke paragrafen." },
  { thing: "kommune", title: "Hva bør jeg spørre om før kommunestyret stemmer?", roles: ["folkevalgt"], draft: true,
    text: "Én sak om gangen: hva som skal avgjøres, det som ikke er vurdert, hva som er åpent for dere, og hva du kan gjøre før, i og etter møtet. To sider å skrive ut, med kilder.",
    go: ["formotet", "Gjør deg klar til møtet"],
    limits: "Sakene er skrevet av KI og ikke validert. Vi har dem bare for noen få kommuner ennå. Kommunen kan ha egne regler for møtet." },
  { thing: "kommune", title: "Hva må kommunen levere, hvordan og hvorfor?", roles: ["kommuneleder", "jurist", "innbygger"], draft: true,
    text: "Tjenestene vi har funnet i lovene, hver med hva den er, paragrafene som gir retten eller plikten, og paragrafene om saksbehandlingen. Velg din kommune og se hva den brukte, og hvordan tjenesten er løst.",
    go: ["kommune", "Se kommunens oppgaver"],
    limits: "Listen er skrevet av KI og er ikke validert av noen som kjenner fagfeltet. Modell og dato står ved listen. Den er ikke fullstendig. Forskrifter, rundskriv og veiledere er ikke lest." },
  { thing: "kommune", title: "Hva koster det å drive tjenestene?", roles: ["kommuneleder", "storting", "utreder"], draft: true,
    text: "Se hva kommunen bruker på å behandle saker, uten det den betaler ut, og hva det blir per sak, elev eller bruker. Sammenlign med kommuner på samme størrelse, og prøv hva det betyr om arbeidet tar mindre tid.",
    go: ["produksjon", "Se driften, tjeneste for tjeneste"],
    limits: "Tallene er SSBs, men hva som hører til hver tjeneste, er vårt oppsett og ikke validert. De sier ikke om tjenesten er god. For seks av tjenestene passer ikke antallet hos SSB, og da viser vi bare driften." },
  { thing: "verktoy", title: "Kopier en side som notat, eller til KI-assistenten din",
    text: "Hver side kan kopieres med overskrifter, tabeller, forbehold og kilde, til Word eller saken du arbeider med. Eller som et utdrag med regler og oppgave til Copilot, Gemini, ChatGPT eller en annen assistent.",
    go: ["assistant", "Se hvordan"],
    limits: "Forvaltningstvilling Norge sender ingenting til noen assistent og skriver ingen svar. Det assistenten svarer, må du selv holde opp mot kilden." },
  { thing: "lovendringer", title: "Hva er endret sist?", roles: ["horingsinstans", "naering", "kommuneleder", "departement", "bedrift"],
    text: "Se hvilke lover og forskrifter som sist ble endret, og hvor mye som viser til hver av dem.",
    go: ["changes", "Se listen over sist endrede dokumenter"],
    limits: "Bygger på filene fra Lovdata og følger ikke med før et nytt bygg er lagt ut. Listen kan følges som feed." },
  { thing: "lovendringer", title: "Hvilke regler endres framover for kommunen?", roles: ["kommuneleder", "horingsinstans"],
    text: "Se endringer som er vedtatt og ennå ikke gjelder, etter dato, og hvilke som berører paragrafer som kan gi kommunen en plikt. For flere av dem har KI skrevet hva kommunen bør avklare.",
    go: ["kommende-endringer", "Se regelendringene"],
    limits: "Bygger på Lovdatas noter. En endring som er vedtatt uten at Lovdata har skrevet note om den, er ikke med. KI-tekstene er ikke validert." },
  { thing: "lover", title: "Hvilke paragrafer nevner den siste endringen, og hva hviler på dem?", roles: ["naering", "skjemaeier", "utreder"],
    text: "Se paragrafene i lover og sentrale forskrifter der Lovdatas note nevner den siste endringen, og hvilke skjemaer som oppgir akkurat den paragrafen som lovhjemmel.",
    go: ["changed-sections", "Se paragrafene"],
    limits: "Leser Lovdatas noter i filene fra én dag; to dager er ikke sammenlignet. Bare siste endring i hver lov og sentrale forskrift. En paragraf som er opphevet helt, kan mangle. Hva endringen gikk ut på, står ikke der." },
  { thing: "skjemaer", title: "Hvilke skjemaer hviler på en lov?", roles: ["naering", "skjemaeier", "bedrift"],
    text: "Se hvilke rapporteringsskjemaer fra statlige etater som oppgir en paragraf eller en lov som hjemmel, og hvilke som oppgir en hjemmel som ikke finnes i dataene våre.",
    go: ["forms", "Se skjemaene og lovhjemlene de oppgir"],
    limits: "Gjelder skjemaer til næringslivet i Oppgaveregisteret." },
  { thing: "kommune", title: "Hvilke paragrafer kan legge en plikt på kommunen?", roles: ["jurist", "kommuneleder"], draft: true,
    text: "Et utkast: paragrafer i lover og sentrale forskrifter der et program har funnet «kommunen skal», «kommunestyret skal» og lignende, dokument for dokument, med setningen det reagerte på.",
    go: ["duties", "Se utkastet, lov for lov"],
    limits: "Ingen paragraf er validert av en person. I en prøve der KI leste, var omtrent 9 av 10 merkede paragrafer riktige. Målingen står på siden. Den første listen mangler mange: I forskrifter har den under halvparten av paragrafene med en plikt. Flere, også funnet av KI, står på en egen liste." },
  { thing: "stortinget", title: "Hva bør hvert departement gjøre bedre?", roles: ["departement", "storting", "utreder", "kommuneleder"], draft: true,
    text: "Én side for hvert departement: statsbudsjettet, hvem tjenestene er for, hvor mange det kan bli i 2035, hva Riksrevisjonen har funnet, og ideer til hvordan KI og digitalisering kan hjelpe. Der står også lovene, og hvilke av dem som kan gi kommunen plikter.",
    go: ["departementer", "Velg et departement"],
    limits: "Oppsummeringen og ideene er skrevet av KI og ikke validert. Tallene framover er regnestykker, ikke prognoser. Siden sier ikke hva departementet har gjort etter kritikken." },
  { thing: "lover", title: "Hva henger det mest på?", roles: ["utreder", "storting", "departement"], draft: true,
    text: "Se hvilke lover og paragrafer som har flest forskrifter under seg, flest dokumenter som viser til dem, flest endringslover nevnt i notene og flest skjemaer. En liste til faglig vurdering.",
    go: ["screening", "Se tellingene per lov"],
    limits: "Bare tellinger av lenker i dataene. Ingen poengsum og ingen forslag: om noe kan forenkles, må en som kjenner fagfeltet vurdere. Plikter og kostnader er ikke med." },
];
// "Dette arbeider vi med" (issue #645): the words are in the issues with the label "portal", and how far each has come is read from
// GitHub when the portal is built (scripts/on_the_way.py). Nothing about progress is written here, since it goes out of date.
const ON_THE_WAY = { waiting: ["tag draft", "Venter på kontroll"], partly: ["tag draft", "Delvis lagt ut"], planned: ["tag", "Ikke bygget ennå"] };
const issueLink = (number, words) => el("a", { href: ISSUES + number, rel: "noopener" }, words);
async function onTheWayFile() {   // null when it could not be fetched
  try { const r = await fetch("data/on_the_way.json"); if (r.ok && (r.headers.get("content-type") || "").includes("json")) return await r.json(); } catch (error) { /* the page that asked says so */ }
  return null;
}
async function onTheWay(place) {
  const all = el("a", { href: REPO + "/issues", rel: "noopener" }, "alle sakene på GitHub");
  const list = await onTheWayFile();
  if (!list || !list.cards.length) return place.replaceChildren(el("p", {}, "Listen kunne ikke hentes nå. Se ", all, "."));
  const live = list.cards.filter(c => c.state === "live");
  place.replaceChildren(
    el("p", { class: "soft" }, "Hentet fra sakene våre på GitHub " + day(list.read_on) + ". «Venter på kontroll» betyr at det er bygget og blir prøvd før det legges ut. Se også ", all, "."),
    el("ul", { class: "cards" }, list.cards.filter(c => c.state !== "live").map(c => el("li", { class: "card later" },
      el("span", { class: ON_THE_WAY[c.state][0] }, ON_THE_WAY[c.state][1]), el("h3", {}, c.title), el("p", {}, c.text),
      el("p", { class: "limits" }, issueLink(c.issue, "Følg arbeidet i sak " + c.issue + " på GitHub"))))),
    live.length ? el("h3", {}, "Ferdig de siste 30 dagene") : "",
    live.length ? el("ul", {}, live.map(c => el("li", {}, c.title + ", " + day(c.closed_on) + ". ", issueLink(c.issue, "Sak " + c.issue)))) : "");
}
// ---- the lens (issue #159): the reader's role puts its tasks first. Nothing is hidden from any role, and the way in is the task.
// The choice is kept in the reader's own browser, where the browser allows it; the site has no accounts.
const kept = {};   // what a browser that keeps nothing holds until the page is closed
const keep = { get(key) { try { return localStorage.getItem("lovgraf." + key); } catch (error) { return kept[key] || null; } },
               set(key, value) { kept[key] = value; try { value ? localStorage.setItem("lovgraf." + key, value) : localStorage.removeItem("lovgraf." + key); } catch (error) { /* kept for this visit only */ } } };
// The kommune the reader has chosen as their own, or null (kommune.js has the rest).
const mineKommune = () => keep.get("kommune") ? { code: keep.get("kommune"), name: keep.get("kommune-navn") || "" } : null;
// The areas of work the portal has a page for. They were named after a person in a post ("Kommuneleder"); the owner on 26 Dec 2026 asked for the
// function instead, and for citizens and business management. The keys are in addresses (#for/<key>), in drafts and in readers' browsers, so they stay as they were.
const AREA_GROUPS = [["kommune", "Kommune"], ["stat", "Stat"], ["naering", "Næringsliv"], ["innbygger", "Innbyggere"]];
const ROLES = {
  kommuneleder: { group: "kommune", name: "Kommunalledelse", issue: "Budsjettet skal legges uten ett sted som viser hva loven krever, hva det koster, og hva som er på vei.", choice: "Hva dere gjør når behovene endrer seg raskere enn budsjettet", title: "Hva må kommunen levere, og hva koster det?", start: () => ["kommune" + (keep.get("kommune") ? "/" + enc(keep.get("kommune")) : ""), "Finn kommunen din"],
    text: "For den som legger budsjett og økonomiplan eller leder et tjenesteområde: økonomien, befolkningen og lovkravene for din egen kommune på én side. Lovkravene er et utkast, ikke validert." },
  folkevalgt: { group: "kommune", name: "Kommunalpolitikk", issue: "Administrasjonen styrer budsjettarbeidet i de fleste kommuner, men kommunestyret skal selv vedta budsjettet.", choice: "Hva du skal spørre om, foreslå og stemme for", title: "Hva skal avgjøres, og hva bør jeg spørre om?", start: () => ["formotet", "Gjør deg klar til møtet"],
    text: "For deg som sitter i kommunestyret: saken kort, spørsmål å ta med, hva som er åpent, og hva loven lar deg gjøre før, i og etter møtet." },
  jurist: { group: "kommune", name: "Juss og internkontroll", issue: "Kommunen skal sikre at lover følges, men staten har ikke en samlet oversikt over kravene.", choice: "Hvilke plikter dere kontrollerer først, og hvem som følger dem opp", title: "Hvilke plikter må kontrolleres først, og hvem følger dem opp?", start: () => ["arbeidsbenk/jurist", "Gå gjennom pliktene i en lov"],
    text: "For jurister og dem som har internkontrollen: paragrafene der et program har funnet «kommunen skal», og tjenestene prosjektet har lest ut av lovene. Alt er utkast, merket «Ikke validert»." },
  storting: { group: "stat", name: "Stortingspolitikk", issue: "Et forslag skal skrives på kort tid, uten utredningen som følger regjeringens forslag.", choice: "Hva dere skal spørre om, foreslå eller støtte", title: "Hva bør dere spørre om, foreslå eller støtte?", start: () => ["arbeidsbenk/stortinget", "Lag et bakgrunnsnotat"],
    text: "For rådgivere og representanter: hva som har endret en paragraf, proposisjonen, innstillingen og vedtaket, saken og voteringene med tall for de to nyeste sesjonene, og hvor mye som henger på en lov." },
  departement: { group: "stat", name: "Statlig styring", issue: "Etatene skal gi mer for pengene, men departementet mangler oversikt over hva pengene gir.", choice: "Hva etatene skal prioritere og vise, og hvilke regler og krav som kan bli enklere", title: "Hva skal etatene prioritere, og hva kan bli enklere?", start: () => ["arbeidsbenk/departement", "Lag et oppdrag til en etat"],
    text: "For den som leder et departement eller en avdeling i det: lovene departementet har ansvar for, hva de krever av kommunene, og hva Stortinget og Riksrevisjonen venter av styringen." },
  utreder: { group: "stat", name: "Regelutvikling", issue: "Regelen skal skrives på kort tid, og alternativene rekker ofte ikke å bli utredet.", choice: "Hvilke alternativer som skal utredes, og hvem de berører", title: "Hvilke alternativer skal utredes, og hvem berører de?", start: () => ["arbeidsbenk/paragraf", "Utred en regelendring"],
    text: "For den som skriver forskrift eller lov og må beskrive konsekvensene: hva som er gitt med hjemmel i en paragraf, hva som viser til den, skjemaer og tjenester som hviler på den, og brukere og kostnad i kommunene." },
  skjemaeier: { group: "stat", name: "Skjemaforvaltning", issue: "Flere etater kan spørre om det samme, og hjemmelen kan være utdatert.", choice: "Om skjemaet skal rettes, forenkles, slås sammen eller avvikles", title: "Skal skjemaet rettes, forenkles, slås sammen eller avvikles?", start: () => ["arbeidsbenk/skjema", "Finn skjemaene til etaten din"],
    text: "For den som eier et rapporteringsskjema eller forvalter Oppgaveregisteret: hjemlene skjemaene oppgir, og de som peker på noe som ikke finnes i dataene våre." },
  bedrift: { group: "naering", name: "Bedriftsledelse", issue: "I en undersøkelse fra 2024 oppga små bedrifter at de bruker mange timer på rapportering, og mange at de melder det samme til flere etater.", choice: "Hvilke plikter som gjelder dere, hvem som følger dem opp, og hva systemet kan gjøre", title: "Hva må bedriften gjøre, når, og hva kan gjøres enklere?", start: () => ["arbeidsbenk/bedrift", "Lag en plan for rapporteringen"],
    text: "For deg som driver eller leder en bedrift: skjemaene staten krever, hva etatene selv sier om tiden de tar, og endringene som kommer." },
  naering: { group: "naering", name: "Næringsrådgivning", issue: "En ny plikt må oppdages i tide for mange kunder samtidig.", choice: "Hvem som skal varsles, om hva, og når", title: "Hvem må varsles, om hva, og når?", start: () => ["arbeidsbenk/naering", "Lag et kundevarsel om en endring"],
    text: "For regnskapsførere, bransjeorganisasjoner og andre som følger pliktene til næringslivet: rapporteringsskjemaene per lovhjemmel, og endringene i lovene de hviler på." },
  innbygger: { group: "innbygger", name: "Rettigheter og tjenester", issue: "Loven gir deg rett til veiledning og begrunnelse. Likevel klager få på kommunens helse- og omsorgstjenester, og noen kan mangle informasjon om at de kan.", choice: "Om du skal søke, be om en forklaring, klage eller få hjelp til det", title: "Hva har du rett til, og hva gjør du når svaret er feil?", start: () => ["arbeidsbenk/innbygger", "Få hjelp til et spørsmål eller en klage"],
    text: "For deg som trenger en tjeneste, eller hjelper noen som gjør det: hva loven gir rett til, hva kommunen skal svare på, og hvordan du klager." },
  horingsinstans: { group: "innbygger", name: "Demokrati og medbestemmelse", issue: "Fristene kan være korte, og bare et mindretall av innbyggerne tror at innspill blir tatt hensyn til.", choice: "Hva du vil påvirke, og om du skal svare på en høring, samle underskrifter eller be om innsyn", title: "Hva er åpent nå, og hvordan kan du påvirke det?", start: () => ["horinger", "Se høringene du kan svare på"],
    text: "For innbyggere, organisasjoner og kommuner som vil påvirke en beslutning: høringene som er åpne, hva som henger på paragrafene et forslag gjelder, og veien fra forslag til vedtak i Stortinget." },
};
const ISSUES_BY = "Utfordringene er skrevet av KI (Claude Opus 5.6, 24. og 26.12.2026) ut fra offentlige rapporter. Ikke validert.";   // stands wherever `issue` and `choice` do
const areasIn = group => Object.entries(ROLES).filter(([, r]) => r.group === group);
const lens = () => (ROLES[keep.get("rolle")] ? keep.get("rolle") : "");
// A new area is a new front page under the same address, and the keyboard stays on what was pressed: the new heading is said (issue #978).
// Emptied first and filled a moment later, so that the same words are read out again.
function sayArea() {
  const said = document.getElementById("area-said"), h = view.querySelector("h1");
  if (!said || !h) return;
  said.textContent = ""; setTimeout(() => { said.textContent = headingText(h); }, 100);
}
// The roles on the start page. On a phone the choice of role lay behind "Meny", and a reader who did not open the menu never saw that there
// are roles (the owner, 22 Dec 2026). The owner still did not see the personas and their challenges (24 Dec), so before a role is chosen
// each stands with what makes the work hard and what has to be decided. Once one is chosen the others lie one press away, so that
// the page opens with what it says to that role. The buttons and the menu "Område" (rolemenu.js) are one choice, and the keyboard stays on what was pressed.
function roleChoice(now) {
  const choose = key => { keep.set("rolle", key); showRole(key);
    if (location.hash && location.hash !== "#forside") history.pushState(null, "", location.pathname + "#forside");   // from #for/<role> to the start page, which shows the role chosen now
    route(); sayArea(); const b = document.getElementById("rolle-" + (key || "alle")), at = b && b.closest("details:not([open])") ? document.getElementById("rolle-bytt") : b; if (at) at.focus({ preventScroll: true }); };
  const button = (key, name) => el("button", { type: "button", id: "rolle-" + (key || "alle"), "aria-pressed": String(key === now), onclick: () => choose(key) }, name);
  if (now) { const all = el("div", { class: "areas" }, el("div", { role: "group", "aria-label": "Alle områder" }, button("", "Alle")), AREA_GROUPS.map(([g, name]) => el("div", { role: "group", "aria-label": name }, el("span", { class: "soft", "aria-hidden": "true" }, name), areasIn(g).map(([key, r]) => button(key, r.name)))));
    return now === "kommuneleder" ? el("section", { class: "roles", "aria-labelledby": "roller-tittel" }, el("h2", { class: "small", id: "roller-tittel" }, "Velg område"), all)
      : el("details", { class: "roles bytt not-in-note" }, el("summary", { id: "rolle-bytt" }, "Bytt område"), all); }
  return el("section", { class: "roles", "aria-labelledby": "roller-tittel" }, el("h2", { class: "small", id: "roller-tittel" }, "Velg område"),
    el("p", { class: "soft" }, "Velg et område og se hva som er på vei, hva du må ta stilling til, og hvilke alternativer som finnes. Ingenting blir skjult. ", ISSUES_BY),
    el("div", { role: "group", "aria-labelledby": "roller-tittel" }, button("", "Alle")),
    AREA_GROUPS.map(([g, name]) => [el("h3", { id: "omrade-" + g }, name), el("ul", { class: "rolecards", "aria-labelledby": "omrade-" + g }, areasIn(g).map(([key, r]) => el("li", {}, button(key, [roleIcon(key), r.name]), el("p", {}, r.issue), el("p", {}, el("strong", {}, "Du må velge: "), r.choice[0].toLowerCase() + r.choice.slice(1) + "."))))]),
    el("p", { class: "soft" }, "Kildene til utfordringene står på siden til hvert område. Vi har ikke intervjuet noen som arbeider med dem."));
}
// A task as the start page shows it (issue #299): what the reader wants to do, whether it can be used or is a first draft,
// the way in, and what it does not cover. The limits stand with the task, so nothing is promised that the page behind does not hold.
// In a list straight under an h2 a task's title is an h3, and under a group's h3 it is an h4: no level is skipped (issue #1061).
const taskItem = c => taskRow("h3", c), groupTask = c => taskRow("h4", c);
const taskRow = (heading, c) => el("li", { class: "task" }, el(heading, {}, c.title, " ", c.draft ? el("span", { class: "tag draft merke-utkast" }, "Første utkast") : el("span", { class: "tag ok merke-ok" }, "Kan brukes")),
  el("p", { class: "go" }, link(c.go[0], c.go[1])), el("p", { class: "limits" }, c.limits));
// The five things the data holds, as the menu names them, and the tools. Each group's heading leads to that thing's own start.
const THINGS = [["lover", "Lover", "lover"], ["tjenester", "Tjenester", "service-types"], ["kommune", "Kommune", "kommune"], ["stortinget", "Stortinget", "law-decisions"],
  ["lovendringer", "Lovendringer", "lovendringer"], ["skjemaer", "Skjemaer", "forms"], ["verktoy", "Verktøy", null]];
const FIRST_THING = { kommuneleder: "kommune", folkevalgt: "kommune", departement: "stortinget", utreder: "lover", horingsinstans: "lovendringer", storting: "stortinget", naering: "skjemaer", jurist: "kommune", skjemaeier: "skjemaer", bedrift: "skjemaer", innbygger: "tjenester" };
const REPORT = { thing: "verktoy", title: "Si fra om feil, og kom med ideer", draft: true, go: ["feedback", "Gå til skjemaet"],
  limits: "Det du skriver, blir en offentlig sak på GitHub. Ikke skriv personopplysninger. Det krever ingen konto. Er noe i innholdet feil, trenger vi en lenke til kilden som viser det." };
function taskGroups(tasks, first) {
  const order = [...THINGS].sort((x, y) => (y[0] === first) - (x[0] === first));   // the role's thing first; the rest keep their order
  return el("div", { class: "groups" }, order.map(([key, name, start]) => { const mine = tasks.filter(c => c.thing === key);
    return mine.length ? el("section", { class: "group" + (key === first ? " first" : ""), "aria-labelledby": "gruppe-" + key },
      el("h3", { id: "gruppe-" + key }, start ? link(start, name) : name), el("ul", {}, mine.map(groupTask))) : null; }));
}
// The search as the start page's main act: the same bar as in the header, with the same suggestions (suggest.js).
function startSearch(id, examples) {
  const field = el("input", { type: "search", id, autocomplete: "off", autocapitalize: "none", spellcheck: "false", enterkeyhint: "search", placeholder: "Søk lov, tjeneste, kommune" });
  const form = el("form", { class: "startsearch finder", role: "search", "aria-label": "Søk fra denne siden" },
    el("label", { for: id }, "Finn en lov, en paragraf, en tjeneste eller en kommune"),
    el("div", { class: "bar" }, field, el("button", { type: "button", class: "clear", "aria-label": "Tøm søkefeltet" }), el("button", { type: "submit", class: "go", "aria-label": "Søk" }, el("span", { class: "glass", "aria-hidden": "true" }))));
  suggestFor(form, field, id);
  return [form,
    el("p", { class: "soft examples" }, "Prøv: ", examples.map(([hash, words], i) => [i ? " · " : "", link(hash, words)]))];
}
const EXAMPLES = [["search/alt/" + encodeURIComponent("matloven § 7"), "matloven § 7"], ["search/alt/" + encodeURIComponent("rett til plass i barnehage"), "rett til plass i barnehage"],
  ["search/alt/" + encodeURIComponent("barnehageloven"), "barnehageloven"]];
// "Sist sett": the pages the reader has looked at, newest first, from their own browser. Shown only when there are any, and the
// reader can empty the list. It is the reader's history and nothing else: no count, and nothing from the data.
function seenList() {
  const pages = seen();
  if (!pages.length) return null;
  const box = el("section", { class: "block seen", "aria-labelledby": "sist-tittel" }, el("h2", { id: "sist-tittel" }, "Sist sett"),
    el("ol", {}, pages.map(t => el("li", {}, el("a", { href: t.hash }, t.label)))),
    el("p", { class: "soft" }, "Sider du har sett på, nyeste først. Listen ligger bare i nettleseren din og sendes ingen steder. ",
      el("button", { type: "button", onclick: () => {
        // The box stays and says what happened, and the keyboard stays in it: a box that vanished would drop the focus to the top of the page.
        const done = el("p", { class: "soft", role: "status", tabindex: "-1" }, "Listen er tømt.");
        forgetSeen(); box.replaceChildren(box.firstChild, done); done.focus(); } }, "Tøm listen")));
  return box;
}
async function home(asked) {   // asked: the role in the address #for/<role>, shown without being kept
  const movedOn = pageWatch();
  const role = asked || lens(), as = ROLES[role], mine = as ? NOW.filter(c => (c.roles || []).includes(role)) : [], rest = [...NOW.filter(c => !mine.includes(c)), REPORT];
  const own = as ? rolePage.parts(role) : null, small = as ? null : frontPyramid.part();   // the law pyramid, small, beside the opening words
  const answer = el("div", {});   // the hearings that can be answered now, when they are there
  const since = el("div", {});   // what has changed since the reader was here, when the answers are there
  show(
    as ? el("section", { class: "workspace", "aria-label": "Arbeidsflate for " + as.name }, el("span", { class: "mark not-in-note", "aria-hidden": "true" }, roleIcon(role)),
      el("div", {}, el("p", { class: "overline" }, as.name + " · arbeidsflate"), el("h1", { class: "small" }, as.title), el("p", {}, own ? as.issue : as.text), own ? el("p", { class: "soft" }, ISSUES_BY) : null,
        role === "kommuneleder" && mineKommune() && mineKommune().name ? el("p", {}, el("a", { class: "open", href: "#kommune/" + enc(mineKommune().code) }, "Åpne " + mineKommune().name)) : el("p", {}, el("a", { class: role === "kommuneleder" ? "open" : null, href: "#" + as.start()[0] }, as.start()[1])),
        own ? roleChoice(role) : el("p", { class: "soft" }, "Området setter oppgavene dine først. Alt annet står under, og ingenting er skjult. Valget ligger i din egen nettleser."))) : null,
    own ? own.nodes : null,
    as ? null : el("div", { class: "hero beside" },
      el("p", { class: "overline" }, "Åpen kunnskapsgraf over norsk regelverk"),
      el("h1", {}, "Se hva som er på vei, og hva du må ta stilling til."),
      el("p", { class: "lead" }, "Forvaltningstvilling Norge kobler lover og sentrale forskrifter med tjenester, tall og høringer. KI peker på det viktige og foreslår alternativer. Du ser kildene og bestemmer selv."),
      mineKommune() && mineKommune().name ? el("p", {}, el("a", { class: "open", href: "#kommune/" + enc(mineKommune().code) }, "Åpne " + mineKommune().name)) : null,
      small),   // on a tablet and a phone too: the owner looked for it at the top there (26 December 2026)
    own ? null : roleChoice(role),
    startSearch("start-q", EXAMPLES),
    since, seenList(),   // straight after the search, where a reader who comes back sees it without scrolling
    answer,
    as ? el("section", { class: "block", id: "bruk", "aria-labelledby": "mine-tittel" }, el("p", { class: "overline" }, as.name), el("h2", { id: "mine-tittel" }, "Oppgavene dine først"),
      el("ul", { class: "tasks" }, mine.map(taskItem))) : null,
    el("section", { class: "block", id: as ? "annet" : "bruk", "aria-labelledby": "bruk-tittel" },
      el("h2", { id: "bruk-tittel" }, as ? "Alt annet du kan gjøre" : "Dette kan du gjøre nå"),
      as ? null : el("p", { class: "soft" }, "Oppgavene står under det de gjelder. Velger du et område over, står oppgavene for det først."),
      taskGroups(rest, FIRST_THING[role])),
    el("p", { class: "soft" }, "Tallene, kildene og det vi arbeider med, står under ", link("om-dataene", "Om dataene"), ". Hvem som har laget portalen, og hvorfor, står under ", link("om-prosjektet", "Om prosjektet"), "."), own ? null : el("div", { "data-sources-here": "" }));
  if (role !== "horingsinstans") hearingsNow(answer, FIRST_THING[role] === "kommune").catch(error => { if (!error || !error.failed) throw error; });   // that role's own list holds them; the menu still leads there
  let body = null;
  try { body = await api("/build"); } catch (error) { body = null; }
  if (movedOn()) return;
  foot(body);
  if (own) await own.done;
  sinceLast(since, body).catch(error => { if (!error || !error.failed) throw error; });   // a list that did not come is no list; nothing is claimed
  return body;
}

// ---- laws (issue #299): the start for the first thing in the menu. The search, then every way in that exists today. ----
async function lawsView() {
  const movedOn = pageWatch();
  const counts = el("p", { class: "lead" });
  show(el("p", { class: "overline" }, "Lover og forskrifter"), el("h1", { class: "small" }, "Lover"), counts,
    startSearch("lover-q", EXAMPLES),
    el("section", { class: "block", "aria-labelledby": "lover-veier" }, el("h2", { id: "lover-veier" }, "Veier inn"),
      el("ul", { class: "tasks" }, NOW.filter(c => c.thing === "lover").map(taskItem))));
  let body = null;
  try { body = await api("/build"); } catch (error) { body = null; }
  if (movedOn()) return;
  if (body) { const rows = Object.fromEntries(body.data.tables.map(t => [t.table, t.rows]));
    if (rows.rule_fault !== undefined) view.querySelector(".tasks").append(taskItem({ title: "Feil i lovverket", draft: true, go: ["mulige-feil", "Se feilene og hvem som kan rette dem"],
      limits: "Dette er mulige feil, ikke bekreftede feil. KI har funnet steder der lover, forskrifter og rundskriv ser ut til å ikke passe sammen, vise til noe som er borte, eller være skrevet feil. Ingen jurist har kontrollert dem." }));
    if (rows.outdated_reference !== undefined) view.querySelector(".tasks").append(taskItem({ title: "Hjelp til med å finne utdaterte henvisninger", draft: true, go: ["outdated-references", "Se listen og si hva som er riktig"],
      limits: "Et program har funnet henvisninger som kan vise til opphevede regler. Det er mulige feil, ikke påviste. Du trenger ingen konto, men en lenke til kilden." }));
    const kinds = documentsByKind(rows.document, body.data.notes);
    counts.replaceChildren(number(rows.document) + " dokumenter med " + number(rows.section) + " paragrafer, lest fra Lovdatas åpne datasett" + (kinds ? ": " + kinds : "") + ". Tallet er alle dokumentene i dataene våre, også de som er vedtatt og ikke trådt i kraft; det står på dokumentet. Et dokument som ikke er her, er ikke dermed opphevet."); }
  foot(body);
}

// ---- about the data (issue #297): the counts, the sources and what is on its way, on an address of their own ----
// The whole link check is in parts (issue #1056), and each is a link. When the file that names them cannot be read, the link says that it opens that list.
function wholeCheck(index) {
  const parts = (index && index.parts) || [];
  if (!parts.length) return [el("a", { href: "data/link_status.json" }, "Se listen over filene med hele kontrollen (rådata)")];
  return ["Se hele kontrollen (rådata): ", ...parts.flatMap((p, i) => [i ? ", " : "", el("a", { href: p.file }, "del " + (i + 1) + " av " + parts.length)])];
}
async function aboutView() {
  const movedOn = pageWatch();
  const stats = el("ul", { class: "stats", "aria-label": "Nøkkeltall fra dataene våre" });
  const about = el("ul", {}), way = el("div", { "aria-live": "polite" }, el("p", { class: "soft" }, "Henter listen …"));
  show(el("p", { class: "overline" }, "Om dataene"), el("h1", { class: "small" }, "Hvor opplysningene kommer fra"),
    stats, el("div", { class: "about" }, about),
    el("section", { class: "block", "aria-labelledby": "merker-tittel" }, el("h2", { id: "merker-tittel" }, "Slik leser du merkene"),
      el("p", { class: "soft" }, "Det som ikke har noe merke, er lest fra kilden eller talt opp fra den: lovtekst, regnskap, registre og antall lenker. Det et program eller KI har laget ut over det, har et merke med ord og farge, og de fleste steder et tegn. Kilden står nederst på hver side."),
      el("ul", { class: "legend" },
        el("li", {}, el("span", { class: "tag ok merke-ok" }, "Kan brukes"), "Bygger på kilden og på tellinger av den. Kan brukes som oppslag."),
        el("li", {}, el("span", { class: "tag draft merke-utkast" }, "Første utkast"), "En første versjon. Innholdet kan mangle noe og kan endres."),
        el("li", {}, el("span", { class: "tag warn merke-ikke-validert" }, "Ikke validert"), "Laget av et program eller KI. Ingen som kjenner fagfeltet, har gått gjennom det."))),
    el("section", { class: "block", id: "pa-vei", "aria-labelledby": "senere-tittel" },
      el("p", { class: "overline" }, "På vei"),
      el("h2", { id: "senere-tittel" }, "Dette arbeider vi med"),
      way));
  onTheWay(way);
  let body = null;
  try { body = await api("/build"); } catch (error) { stats.replaceChildren(el("li", { class: "stat" }, el("div", { class: "label" }, "Nøkkeltall"), el("div", { class: "sub error" }, "Kunne ikke hentes: " + error.message))); }
  const dates = body ? body.build.law_data_as_of || {} : {};
  about.append(
    el("li", {}, "Kilden er Lovdatas åpne datasett for gjeldende lover og sentrale forskrifter, under Norsk lisens for offentlige data (NLOD 2.0)."),
    el("li", {}, body ? "Lovdata endret sist lovene " + day(dates.laws) + " og forskriftene " + day(dates.regulations) + ". Portalen følger ikke med før et nytt bygg er lagt ut." : "Datoen for lovdataene kunne ikke hentes."),
    el("li", {}, "Skjemaene er fra Oppgaveregisteret hos Brønnøysundregistrene."),
    el("li", {}, "Det norske offentlige organer selv har skrevet og publisert, er åpent innhold, og vi viser det med kilde og lenke også når utgiveren ikke oppgir noen lisens. Se ", link("section/" + enc("section:2018-06-15-40:kapittel-1-paragraf-14"), "åndsverkloven § 14"), " og ", link("section/" + enc("section:2006-05-19-16:kapittel-2-paragraf-5"), "offentleglova § 7"), ". " + OUR_READING + " Bilder, andres rapporter og personopplysninger gjengir vi ikke."),
    el("li", {}, "Bare lover og sentrale forskrifter som gjelder nå, er med. Et dokument som ikke er her, er ikke dermed opphevet."),
    body && (body.data.tables || []).some(t => t.table === "accuracy_figure") ? el("li", {}, link("accuracy", "Hvor godt treffer lovgrafen?"), " Tall fra et lite utvalg, med feilene som ble funnet.") : "",
    el("li", {}, "Dette er data lest av et program. Det er ikke juridisk rådgivning, og det er ikke en uttalelse om hva som er gjeldende rett."),
    el("li", {}, el("strong", {}, "Dette er en betaversjon. "), "Innholdet kan ha feil og mangler, og sidene endres uten varsel. Ferdig versjon er planlagt til andre halvår 2027. Portalen het Lovgraf Norge til desember 2026."),
    el("li", {}, "Forvaltningstvilling Norge er utviklet av en privatperson, Jan Eivind Raa Danielsen (", el("a", { href: "https://www.linkedin.com/in/danielsenconsulting", rel: "noopener" }, "LinkedIn"), "), som et personlig initiativ under navnet Open Governance Lab. Det er ikke en tjeneste fra en offentlig myndighet, og ingen myndighet står bak innholdet."),
    el("li", {}, "Alt er åpen kildekode: ", el("a", { href: "https://github.com/yazzamanz/opengovernancelab", rel: "noopener" }, "prosjektet på GitHub"), "."));
  if (body) {
    const rows = Object.fromEntries(body.data.tables.map(t => [t.table, t.rows]));
    const notPlaced = ((body.data.notes || {}).law_graph || {}).references_not_placed;
    const placed = typeof notPlaced === "number" ? rows.reference - notPlaced : null;
    const stat = (label, figure, sub) => el("li", { class: "stat" }, el("div", { class: "label" }, label), el("div", { class: "figure" }, number(figure)), el("div", { class: "sub" }, sub));
    stats.replaceChildren(...[
      stat("Dokumenter", rows.document, ["fra Lovdatas åpne filer", documentsByKind(rows.document, body.data.notes)].filter(Boolean).join(": ")),
      stat("Paragrafer", rows.section, "i lover og forskrifter"),
      stat("Henvisninger", rows.reference, placed === null ? "som dokumentene selv oppgir" : number(placed) + " av dem peker på et dokument eller en paragraf i dataene våre"),
      stat("Lenker til EU-rettsakter", rows.eu_act_mention, "i lover og forskrifter"),
      rows.form ? stat("Skjemaer", rows.form, number(rows.form_link) + " oppgitte lovhjemler") : null].filter(Boolean));
  }
  const links = body && (body.data.notes || {}).link_status;
  const linkCheck = links ? await file("link_status.json").catch(() => null) : null;
  if (movedOn()) return;
  if (links) about.append(el("li", {}, "Lenkene ut av portalen ble sist kontrollert " + (links.oldest_checked_on === links.checked_on ? "" : "mellom " + day(links.oldest_checked_on) + " og ") + day(links.checked_on) + ". " + number(links.not_offered_as_links) + " av " + number(links.addresses - links.verdicts.skipped) +
    " adresser svarte 404 eller 410 (ikke funnet), og vises som tekst med dato. " + number(links.links_with_a_note) + " ga ikke noe klart svar, og er fortsatt lenker, med et notat om hva vi så. Lenkene til Lovdata er ikke prøvd av et program. ", ...wholeCheck(linkCheck), "."));
  // The page shows a figure from the register, so its footer names the register and its licence too.
  let register = null;
  if (body && body.data.tables.some(t => t.table === "form")) { try { register = await api("/forms", { limit: 1 }); } catch (error) { register = null; } }
  if (movedOn()) return;
  foot(body, register);
}

// A citation such as "matloven § 7" (issue #223): the section it names, put above the word hits. The route /cite reads
// the name against the titles, short titles and ids in the build; nothing is guessed. No match gives no block, unless the
// name reads as a law's: then the page says that the law is not in the build (notInBuild).
const citeId = id => (id.startsWith("law:") ? "LOV-" : "FOR-") + id.slice(id.indexOf(":") + 1).replace(/-0$/, "");
// The query names a chapter: "kapittel 20", "kap. 3" (issue #323). /cite decides whether it is a citation.
// A section may stand with no § after the name: "pbl. 18-1" (issue #339), or with "paragraf" for the sign (issue #1096).
const CITES = /§|(?<![\p{L}\p{N}_])(?:paragraf(?:en)?|par\.)\s*\d|[\p{L}\p{N}]\.?\s+\d{1,3}-\d|(?<![\p{L}\p{N}_])kap(?:it(?:tel(?:et)?|let|lene|ler|la))?(?![\p{L}\p{N}_])\.?\s*[\dIVXLC]/iu;
// A chapter's title without its own number, which the link says: "Kapittel 28 A. Rett til innsyn" is "Rett til innsyn", and "2det kapitel. Om fuldmagt." is "Om fuldmagt.".
const chapterTitle = c => String(c.title || "").replace(new RegExp("^(?:kap\\p{L}*\\.?\\s*)?" + c.number.replace(/(.)(\p{L})$/u, "$1\\s*$2") + "(?:[a-zæøå]{0,4}\\.?\\s*kapit(?!al)\\p{L}*|(?![\\p{L}\\p{N}]))[\\s.:–-]*", "iu"), "");
// A citation to a law the build does not have (issue #405, persona task P-3: "barnevernloven § 4-5", the act of 1992).
// The build holds Lovdata's collection of current law, so the page cannot know why a name is not there. It says that
// plainly, and never calls the law repealed or names a successor: nothing in the data says either. Only a name that reads
// as a law's or a regulation's gets these words; "barnehage § 3" is a word search and nothing more.
// A name and nothing in front of it: one word ("barnevernloven", "opplæringslova", "byggesaksforskriften"), two joined by
// a hyphen and "og" ("plan- og bygningsloven"; not "kommunen og barnevernsloven", which is two things), "lov om …" / "forskrift om …", or an id. /cite reads whatever stands before § as the
// name, so "i barnevernsloven § 4-5" and "kommunen skal etter barnevernsloven § 4-5" are words in a sentence: they get
// nothing, and so do "loven § 3", "forskriften § 3" and "etter denne lov § 5". A wrong answer here would say of a law
// that is in the data and in force that it may be repealed.
const LAW_NAMED = /^(?:\p{L}+-\s+og\s+)?[\p{L}-]*\p{L}{3}(?:lov(?:en|a)?|forskrift(?:en|a)?)$|^(?:lov|forskrift)\s+(?:om|av|for|til)\s+\S/iu;
const LAW_ID = /^(?:lov|for)-\d{4}-\d\d-\d\d(?:-\d+)?$/i;
function notInBuild(cite) {
  const name = cite && cite.name ? cite.name.trim() : "";
  if (!name || !(LAW_NAMED.test(name) || LAW_ID.test(name)) || !((cite.numbers || []).length || (cite.chapter_numbers || []).length)) return null;
  const samling = " Her er bare lover og sentrale forskrifter fra Lovdatas samling av gjeldende regelverk, med navnene Lovdata gir dem.";
  const hits = el("p", { class: "soft" }, "Treffene under er fra ordsøket: steder i lovene og forskriftene der ordene står.");
  if (LAW_ID.test(name)) return el("div", { class: "cite" },
    el("p", {}, el("strong", {}, "«" + name.toUpperCase() + "» er ikke i dataene våre."), samling),
    el("p", {}, "Ingen lov eller forskrift med denne id-en er i samlingen. Den kan være skrevet feil, være en lokal forskrift, eller være opphevet eller avløst. Dataene sier ikke hvilket, så siden kan ikke si hvor bestemmelsen står nå."), hits);
  const it = /forskrift(?:en|a)?$|^forskrift\s/i.test(name) ? "Forskriften" : "Loven";
  const stem = name.replace(/(loven|lova|lov|forskriften|forskrifta|forskrift)$/i, "").replace(/^(lov|forskrift)\s+(om|av|for|til)\s+/i, "").trim();
  return el("div", { class: "cite" },
    el("p", {}, el("strong", {}, "«" + name + "» er ikke i dataene våre."), samling),
    el("p", {}, it + " kan hete noe annet enn det du skrev, eller den kan være opphevet eller avløst av en ny. Dataene sier ikke hvilket, så siden kan ikke si hvor bestemmelsen står nå. ",
      stem.length >= 3 ? [link("search/document/" + encodeURIComponent(stem + "*"), "Søk etter lignende navn blant lovene og forskriftene"), "."] : null),
    hits);
}
function citationBlock(cite) {
  if (!cite || !cite.documents || !cite.documents.length) return notInBuild(cite);
  const numbers = cite.numbers && cite.numbers.length ? cite.numbers : cite.number ? [cite.number] : [];  // a list or range names more than one (issue #253)
  const asked = cite.chapter_numbers || [], chapters = cite.chapters || [];
  // What the document does not have is said, number by number for chapters; a long range is cut short.
  const held = new Set(chapters.map(c => c.number.toLowerCase())), lacking = asked.filter(n => !held.has(n.toLowerCase()));
  const lacks = [!cite.sections.length && numbers.length ? "ingen " + (numbers.length > 1 ? "§§ " + numbers.join(", ") : sectionHead(numbers[0])) : null,
    lacking.length ? "ikke noe kapittel " + lacking.slice(0, 5).join(", ") + (lacking.length > 5 ? " og " + number(lacking.length - 5) + " til" : "") : null].filter(Boolean).join(" og ");
  // Words the reading stopped at, such as a second law, are shown and never dropped without a word (issue #319).
  const unread = cite.unread && cite.unread.length ? el("p", {}, "Ikke lest som del av henvisningen: «" + cite.unread.join("», «") + "».") : null;
  if (!cite.sections.length && !chapters.length) {
    return el("div", { class: "cite" }, el("p", {}, "Fant ", cite.documents.map((d, i) => [i ? ", " : "", link("document/" + enc(d.id), docName(d.title, d.short_title)), inForceTag(d.in_force_state, d.in_force_next, d.kind, d.in_force_decree) ? [" ", inForceTag(d.in_force_state, d.in_force_next, d.kind, d.in_force_decree)] : null]),
      ", men dataene våre har ", lacks, " der. Treffene under er fra ordsøket."), unread);
  }
  const waits = d => d.in_force_state === "not_in_force" && (d.in_force_decree || {}).state !== "set";  // a decree may have set it in force (issue #283)
  // The same rule for a hit, which carries its document's state; "står først" is said only when the hits are in both kinds (issue #349).
  const hitWaits = row => waits({ in_force_state: row.document_in_force_state, in_force_decree: row.document_in_force_decree });
  const hits = cite.sections.concat(chapters), bothKinds = hits.some(hitWaits) && !hits.every(hitWaits);
  // The note on a number that stands twice is for that, not for the sections of a list: "§§ 11-10 og 11-11" names two.
  const several = new Set(cite.sections.map(s => s.number)).size < cite.sections.length;
  const severalChapters = held.size < chapters.length;
  // Two documents can share a name (the forvaltningsloven of 1967 and of 2025); the id as Lovdata writes it tells them apart.
  const which = row => [cite.documents.length > 1 ? [" ", el("span", { class: "soft id" }, "(" + citeId(row.document_id) + ")")] : null];
  const inForce = row => { const tag = inForceTag(row.document_in_force_state, row.document_in_force_next, kindOfId(row.document_id), row.document_in_force_decree); return tag ? [" ", tag] : null; };
  const readAs = [numbers.length ? (numbers.length > 1 ? "flere paragrafer" : "en paragraf") : null, asked.length ? (asked.length > 1 ? "flere kapitler" : "et kapittel") : null].filter(Boolean).join(" og ");
  return el("div", { class: "cite" },
    el("ul", { class: "list" }, cite.sections.map(s => el("li", {},
      link("section/" + enc(s.id), "Gå til " + docName(s.document_title, s.document_short_title) + " " + sectionHead(s.number)), which(s),
      sectionOwnTitle(s.number, s.title) ? el("span", { class: "soft" }, " " + sectionOwnTitle(s.number, s.title)) : null,
      s.status && s.status !== "in_force" ? el("span", { class: "tag" }, "opphevet paragraf") : null, inForce(s))),
    // A chapter has no page of its own: the link opens its first section, and the line says so.
    chapters.map(c => el("li", {},
      link(c.first_section_id ? "section/" + enc(c.first_section_id) : "document/" + enc(c.document_id), "Gå til " + docName(c.document_title, c.document_short_title) + " kapittel " + c.number), which(c),
      chapterTitle(c) ? el("span", { class: "soft" }, " " + chapterTitle(c)) : null, inForce(c),
      el("div", { class: "soft" }, c.first_section_id ? "Lenken åpner " + (c.sections > 1 ? "den første av " + number(c.sections) + " paragrafer" : "den ene paragrafen") + " i kapitlet, " + sectionHead(c.first_section_number) + "."
        : "Kapitlet har ingen paragrafer i dataene våre. Lenken åpner dokumentet.")))),
    lacks ? el("p", {}, "Dataene våre har " + lacks + " der.") : null,
    // Two laws of one name where one is not in force (the forvaltningslov of 1967 and of 2025): say which is in force (issue #255).
    cite.documents.some(waits) && !cite.documents.every(waits)
      ? el("p", {}, "Av dokumentene med dette navnet er ", cite.documents.filter(waits).map((d, i) => [i ? ", " : "", citeId(d.id)]),
          " vedtatt, men ikke i kraft ifølge Lovdatas data.", bothKinds ? " Treffet i det som er i kraft, står først." : null) : null,
    unread,
    several ? el("p", { class: "soft" }, "Nummeret står mer enn én gang, i en del eller et vedlegg som begynner på nytt eller i flere dokumenter med samme navn. Alle vises.") : null,
    severalChapters ? el("p", { class: "soft" }, "Kapittelnummeret står mer enn én gang, i en del eller et vedlegg med egne kapitler eller i flere dokumenter med samme navn. Alle vises.") : null,
    el("p", { class: "soft" }, "Lest som en henvisning til " + readAs + ". Treffene under er fra ordsøket."));
}

const hitCount = rows => rows.length + (rows.length === 50 ? " første treff" : " treff");
// The hits in the texts outside the sections (issue #619): each says in which law or regulation it stands, and under which headings.
function outsideHits(body) {
  if (!body.data.length) return null;
  const item = t => el("li", {}, link("section/" + enc(t.id), outsideName(t)), inForceTag(t.document_in_force_state, null, kindOfId(t.document_id), t.document_in_force_decree),
    t.snippet ? el("div", { class: "soft" }, marked(t.snippet)) : null,
    el("div", { class: "crumbs" }, "Står i ", link("document/" + enc(t.document_id), docName(t.document_title, t.document_short_title)), t.headings_above.map(h => [" › ", short(h, 80)])));
  const rest = body.data.slice(FEW);
  return el("section", { id: "funn-utenfor", tabindex: "-1", "aria-label": "Treff utenfor paragrafene" }, el("h2", {}, hitCount(body.data) + " utenfor paragrafene"),
    el("p", { class: "soft" }, "Vedlegg, EU-rettsakter, merknader og annet som står i loven eller forskriften, men ikke i en paragraf. Tekst som kan gjelde privatpersoner, er ikke med."),
    el("ul", { class: "list" }, body.data.slice(0, FEW).map(item)), rest.length ? el("details", {}, el("summary", {}, "Vis " + number(rest.length) + " til"), el("ul", { class: "list" }, rest.map(item))) : null);
}
// The laws and regulations with the words in their names, above the hits in the text when everything is searched.
function nameHits(found, q) {
  if (!found.data.length) return null;
  return el("section", { "aria-labelledby": "funn-navn" }, el("h2", { id: "funn-navn" }, "Lover og forskrifter"),
    el("ul", { class: "list" }, found.data.map(r => el("li", {}, el("span", { class: "tag" }, KIND[r.kind] || r.kind), link("document/" + enc(r.id), r.title), " ", inForceTag(r.in_force_state, null, r.kind, r.in_force_decree)))),
    found.more ? el("p", {}, link("search/document/" + enc(halfWritten(q)), "Se alle med disse ordene i navnet")) : null);
}
// Where the hits come from is chosen here, on the page with the hits, and not in the bar before the search.
const SEARCHED = [["alt", "Alt"], ["document", "Navn på lover og forskrifter"], ["section", "Lovteksten"]];
const searchKinds = (where, q) => el("nav", { class: "searchkinds", "aria-label": "Hva søket viser" }, el("ul", {}, SEARCHED.map(([key, name]) =>
  el("li", {}, el("a", { href: "#search/" + key + "/" + enc(q), "aria-current": key === where ? "true" : null }, name)))));
// The search finds words as they are written, so «høringsfrist» misses «høringsfristen». Where few sections hold the words as typed, the
// sections with words that begin so are asked for too, and stand in a list of their own. Short words are left as typed: too much begins with them.
const FEW_SECTIONS = 10;
const otherEndings = q => q.replace(/\p{L}{5,}(?![\p{L}\p{N}_*-])/gu, "$&*");
const sectionHit = row => el("li", {}, link("section/" + enc(row.id), sectionLabel(row.number, row.title)),
  row.status && row.status !== "in_force" ? el("span", { class: "tag" }, "opphevet paragraf") : null, inForceTag(row.document_in_force_state, null, kindOfId(row.document_id), row.document_in_force_decree),
  el("div", { class: "soft" }, marked(row.snippet)), el("div", { class: "crumbs" }, link("document/" + enc(row.document_id), docName(row.document_title, row.document_short_title))));
function endingHits(rows) {
  if (!rows.length) return null;
  return el("section", { "aria-labelledby": "funn-endinger" }, el("h2", { id: "funn-endinger" }, hitCount(rows) + " med andre endinger"),
    el("p", { class: "soft" }, "Paragrafer der et ord begynner slik du skrev det, for eksempel i bestemt form eller flertall."), el("ul", { class: "list" }, rows.map(sectionHit)));
}
async function search(asked, q) {   // asked: "alt" (everything), "section" (the text) or "document" (the names)
  const movedOn = pageWatch();
  const all = asked !== "section" && asked !== "document", where = asked === "document" ? "document" : "section", shown = all ? "alt" : where;
  document.getElementById("q").value = q;
  // A citation is looked up beside the word search; an answer without one leaves the word hits alone. A lookup that did not
  // get through says so in its own place, with a button that asks again (issue #449), and the word hits still stand.
  const lookUp = () => api("/cite", { q }).catch(error => error && error.failed ? { failed: true } : null);
  const block = answer => { if (!answer || !answer.failed) return citationBlock((answer || {}).data);
    const node = notFetched("paragrafen du søkte etter", async () => { const now = block(await lookUp()); now ? node.replaceWith(now) : node.remove(); }); return node; };
  const citing = CITES.test(q) ? lookUp() : null;
  // A retry can change whether to offer a spelling.
  const retry = again => () => { if (!movedOn()) return body.data.length || citing ? again() : route(); };
  // Kommuner and services stand above the word hits (issue #462). A citation has said which section it wants, and gets none.
  const lookThere = () => besideOnce().catch(error => error && error.failed ? { failed: true } : null);
  const beside = found => { if (!found || !found.failed) return found ? besideBlock(found, q) : null;
    const node = notFetched("tjenestene og kommunene", retry(async () => { const now = beside(await lookThere()); now ? node.replaceWith(now) : node.remove(); })); return node; };
  const looking = citing ? null : lookThere();
  // The portal's own pages, the ministries, the bills and law decisions a reference names, and the consultations stand first (issue #1005).
  // Their code comes with the first search. A file that is gone says so in its own place, and the word hits still stand.
  const lookingPages = citing ? null : fetchPart("search").then(() => ownHits(q)).catch(error => error && error.reload ? notFetched("sidene våre som kan passe", () => location.reload(), "Last siden på nytt") : null);
  // The forms by name and number (issue #1006). The list is asked for only here, on the page with the hits, and a build without forms gives none.
  const lookForms = () => fetchPart("search").then(() => everyRow("/forms")).then(body => formBlock(body.data, q)).catch(error => error && error.failed ? { failed: true } : null);   // code that is gone is told of once, above
  const formsOf = block => { if (!block || !block.failed) return block;
    const node = notFetched("skjemaene som kan passe", retry(async () => { const now = formsOf(await lookForms()); now ? node.replaceWith(now) : node.remove(); })); return node; };
  const lookingForms = all && !citing ? lookForms() : null;
  // The texts outside the sections are searched beside the sections and stand in a list of their own (issue #619). null: a build that cannot search them.
  const lookOutside = () => api("/search", { q, in: "outside_text", limit: 50 }).catch(error => error && error.failed ? { failed: true } : null);
  const asideOf = found => { if (!found || !found.failed) return found ? outsideHits(found) : null;
    const node = notFetched("treffene utenfor paragrafene", retry(async () => { const now = asideOf(await lookOutside()); now ? node.replaceWith(now) : node.remove(); })); return node; };
  const lookingOutside = where === "section" ? lookOutside() : null;
  // The names, when everything is searched. A citation has said which law it wants, and gets no list of names.
  const lookNames = () => lawNames(q, FEW).catch(error => error && error.failed ? { failed: true } : null);
  const namesOf = found => { if (!found || !found.failed) return found ? nameHits(found, q) : null;
    const node = notFetched("lovene og forskriftene med disse ordene i navnet", retry(async () => { const now = namesOf(await lookNames()); now ? node.replaceWith(now) : node.remove(); })); return node; };
  const lookingNames = all && !citing ? lookNames() : null;
  const body = await api("/search", { q, in: where, limit: 50 });
  const wide = otherEndings(q), lookEndings = () => api("/search", { q: wide, in: "section", limit: 50 }).then(more => more.data.filter(row => !body.data.some(b => b.id === row.id))).catch(error => error && error.failed ? { failed: true } : []);
  const endingsOf = rows => { if (!rows.failed) return endingHits(rows);
    const node = notFetched("treffene med andre endinger", retry(async () => { const now = endingsOf(await lookEndings()); now ? node.replaceWith(now) : node.remove(); })); return node; };
  const lookingEndings = where === "section" && !citing && wide !== q && body.data.length < FEW_SECTIONS ? lookEndings() : [];
  const cited = citing ? block(await citing) : null;
  const own = await lookingPages, found = looking ? await looking : null, near = beside(found), named = await lookingNames, names = namesOf(named), forms = formsOf(await lookingForms), apart = await lookingOutside, aside = asideOf(apart), endings = endingsOf(await lookingEndings), many = apart && apart.data ? apart.data.length : 0;
  if (movedOn()) return;
  const items = body.data.map(row => where === "section"
    ? sectionHit(row)
    : el("li", {}, el("span", { class: "tag" }, KIND[row.kind] || row.kind), link("document/" + enc(row.id), row.title), " ", inForceTag(row.in_force_state, null, row.kind, row.in_force_decree)));
  const count = body.data.length ? hitCount(body.data) : where === "section" && (many || endings) ? "Ingen treff" : "0 treff", split = own || near || names || forms || many || endings;
  show(searchKinds(shown, q), cited, el("h1", { class: "small" }, split ? "Søk på «" + q + "»" : count + " på «" + q + "»"), own, named && named.named ? [names, near] : [near, names], forms,   // the law that is called what was asked for stands first
    split ? el("h2", {}, count + (where === "section" ? " i paragrafene" : " blant navnene på lover og forskrifter")) : null,
    many && body.data.length ? el("p", {}, el("button", { type: "button", class: "jump", onclick: () => { aside.scrollIntoView(); aside.focus({ preventScroll: true }); } }, "Se også " + hitCount(apart.data) + " i vedlegg og annen tekst utenfor paragrafene")) : null,
    !own && !near && found && body.data.length && found.types.length ? nothingBeside() : null,
    own || near || names || forms ? openableSources(body.provenance) : null,   // Lovdata is the source of the word hits, not of the services above them
    body.data.length ? el("ul", { class: "list" }, items) : many || endings ? null : noHits(shown, q, (found && found.areas) || [], own || near || names || forms, where === "section" && !(apart && apart.data)), endings, aside, caveats(body));
  foot(body, apart && apart.data ? apart : null);
}

function referenceItem(row, incoming) {
  const from = el("span", {}, link("document/" + enc(row.from_document_id), docName(row.from_document_title, row.from_document_short_title)),
    row.from_section_id ? [" ", link("section/" + enc(row.from_section_id), sectionHead(row.from_section_number))] : null);
  let to;
  if (row.to_id) to = el("span", {}, link("document/" + enc(row.to_document_id), docName(row.to_document_title, row.to_document_short_title)),
    row.to_kind === "section" ? [" ", link("section/" + enc(row.to_id), sectionHead(row.to_section_number))] : null);
  else to = el("span", {}, row.citation || row.href || "ukjent mål", " ", el("span", { class: "tag" }, "ikke plassert på et dokument i dataene våre"));
  return el("li", {}, el("span", { class: "tag" }, TYPE[row.type] || row.type), incoming ? from : to,
    el("div", { class: "soft" }, "Lest fra: ", row.evidence || "ikke oppgitt", placeWords(row)), ownNumberNote(row));
}

async function references(container, path, incoming, type) {
  const list = el("ul", { class: "list" });
  const load = async (after, button) => {
    const body = await api(path, { type, after, limit: 50 });
    list.append(...body.data.map(row => referenceItem(row, incoming)));
    if (button) button.remove();
    const next = more(body, load);
    if (next) container.append(next);
    return body;
  };
  container.replaceChildren(list);
  return load(null, null);
}

function referenceBlock(title, path, incoming, totals) {
  const total = Object.values(totals).reduce((a, b) => a + b, 0);
  const holder = el("div");
  const chips = el("div", { class: "counts" });
  const show = type => references(holder, path, incoming, type).catch(fail);
  chips.append(el("button", { type: "button", onclick: () => show(null) }, "Alle " + total),
    ...Object.entries(totals).map(([type, n]) => el("button", { type: "button", onclick: () => show(type) }, n + " " + (TYPE_IN[type] || type))));
  return [el("h3", { id: "liste-alle", tabindex: "-1" }, title + " (" + total + ")"), total ? chips : el("p", { class: "soft" }, "Ingen i dataene våre."), holder];
}

