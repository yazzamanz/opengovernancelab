// ---- the workbench for a citizen (issue #851): from a service and where the matter stands to a question, a request or a complaint -------
// #arbeidsbenk/innbygger lists the services where the law gives someone a right, #arbeidsbenk/innbygger/<service> is one of them and
// #arbeidsbenk/innbygger/annet is any other decision. The page quotes the law, works out the last day to complain and marks that as a calculation.
// It never says that the reader has the right or that the kommune is wrong, and it asks for nothing about the reader's health or life.
const citizenLetter = (() => {
  const { LABEL } = workbench, { filled } = sectionReport;
  const STANDS = [["apply", "Jeg har ikke søkt ennå"], ["wait", "Jeg venter på svar"], ["no", "Jeg har fått nei, eller mindre enn jeg ba om"], ["unclear", "Jeg har fått et svar jeg ikke forstår"]];
  const WAYS = [["ask", "Spørre hva som gjelder"], ["when", "Spørre når svaret kommer"], ["reasons", "Be om begrunnelsen"], ["access", "Be om å få se dokumentene"], ["complain", "Klage"], ["help", "La noen hjelpe deg"]];
  // Which ways are shown first for each place the matter can stand. The others can still be opened; none is chosen beforehand.
  const FIRST = { apply: ["ask", "help"], wait: ["when", "access", "help"], no: ["reasons", "access", "complain", "help"], unclear: ["ask", "reasons", "access", "help"] };
  const KIND = { ask: "SPØRSMÅL OM EN TJENESTE (UTKAST)", when: "SPØRSMÅL OM NÅR SVARET KOMMER (UTKAST)", reasons: "SPØRSMÅL OM BEGRUNNELSE (UTKAST)", access: "SPØRSMÅL OM INNSYN (UTKAST)", complain: "KLAGE (UTKAST)" };
  const HEAD = { ask: "Spørsmål om ", when: "Når kommer svaret om ", reasons: "Begrunnelse for vedtaket om ", access: "Innsyn i saken om ", complain: "Klage på vedtaket om " };
  const SAME_FOR_ALL = "Det KI har skrevet om hva du kan gjøre, er det samme for alle tjenester.";
  const HEALTH = "law:1999-07-02-63";   // pasient- og brukerrettighetsloven has a time limit of its own for a complaint
  const RULES = {   // the law's own sentences, looked up in the build before they are shown
    ask: [["section:1967-02-10-0:kapittel-3-paragraf-1", "Uavhengig av om sak pågår, plikter forvaltningsorganet innen sitt sakområde å gi veiledning som nevnt i annet ledd til en person som spør om sine rettigheter og plikter i et konkret forhold som har aktuell interesse for ham.", "Forvaltningsloven § 11 sier: "]],
    when: [["section:1967-02-10-0:kapittel-3-paragraf-2", "Forvaltningsorganet skal forberede og avgjøre saken uten ugrunnet opphold.", "Forvaltningsloven § 11 a sier: "], ["section:1967-02-10-0:kapittel-3-paragraf-2", "I saker som gjelder enkeltvedtak, skal det gis foreløpig svar etter annet ledd dersom en henvendelse ikke kan besvares i løpet av en måned etter at den er mottatt.", "Den samme paragrafen sier: "]],
    reasons: [["section:1967-02-10-0:kapittel-5-paragraf-2", "Enkeltvedtak skal grunngis.", "Forvaltningsloven § 24 sier: "], ["section:1967-02-10-0:kapittel-5-paragraf-3", "I begrunnelsen skal dessuten nevnes de faktiske forhold som vedtaket bygger på.", "Forvaltningsloven § 25 sier: "]],
    access: [["section:1967-02-10-0:kapittel-4-paragraf-3", "En part har rett til å gjøre seg kjent med sakens dokumenter, for så vidt ikke annet følger av reglene i §§ 18 til 19", "Forvaltningsloven § 18 sier: "]],
    complain: [["section:1967-02-10-0:kapittel-6-paragraf-6", "Underinstansen skal foreta de undersøkelser klagen gir grunn til.", "Underinstansen er den som traff vedtaket. Forvaltningsloven § 33 sier: "]],
    help: [["section:1967-02-10-0:kapittel-3-paragraf-7", "En part har rett til å la seg bistå av advokat eller annen fullmektig på alle trinn av saksbehandlingen.", "Forvaltningsloven § 12 sier: "]],
    // For one who writes on another person's behalf (issue #997). The page quotes who the law calls a representative and never says who has beslutningskompetanse.
    proxy: [["section:1967-02-10-0:kapittel-3-paragraf-7", "Fullmektig som ikke er advokat, skal legge frem skriftlig fullmakt.", "Den samme paragrafen sier: "]],
    signed: [["section:1967-02-10-0:kapittel-6-paragraf-5", "være undertegnet av klageren eller hans fullmektig", "Forvaltningsloven § 32 sier at en klage skal "]],
    proxyHealth: [["section:1999-07-02-63:kapittel-8-paragraf-2", "Pasientens eller brukerens representant etter første ledd er den som har fullmakt til å klage på pasientens eller brukerens vegne, eller som har beslutningskompetanse på pasientens eller brukerens vegne etter kapittel 4", "For helse- og omsorgstjenester sier pasient- og brukerrettighetsloven § 7-2 tredje ledd: "],
      ["section:1999-07-02-63:kapittel-8-paragraf-2", "Fullmektig som ikke er advokat, skal legge frem skriftlig fullmakt.", "Den samme paragrafen sier: "]],
    told: [["section:1967-02-10-0:kapittel-5-paragraf-5", "I underretningen skal videre gis opplysning om klageadgang, klagefrist, klageinstans og den nærmere fremgangsmåte ved klage", "Brevet du fikk, skal si hvordan du kan klage. Forvaltningsloven § 27 sier: "]],
    weeks3: [["section:1967-02-10-0:kapittel-6-paragraf-2", "Fristen for å klage er 3 uker fra det tidspunkt underretning om vedtaket er kommet frem til vedkommende part.", "Forvaltningsloven § 29 sier: "]],
    weeks4: [["section:1999-07-02-63:kapittel-8-paragraf-6", "Fristen for klage etter § 7-2 er fire uker etter at vedkommende fikk eller burde ha fått tilstrekkelig kunnskap til å fremme en klage.", "Pasient- og brukerrettighetsloven § 7-5 sier: "]],
    weeks6: [["section:1997-02-28-19:kapittel-7-kapittel-1-paragraf-19", ["Fristen for klage og anke er seks uker", "Fristen for klage er seks uker"], "Folketrygdloven § 21-12 sier: "], ["section:2002-03-08-4:kapittel-5-paragraf-2", "Fristen for klage og anke er seks uker.", "Barnetrygdloven § 15 sier: "], ["section:2005-04-29-21:kapittel-4-paragraf-8", "Reglane i folketrygdlova § 21-12 gjeld tilsvarande så langt dei høver.", "For supplerende stønad viser loven til folketrygdloven. Lov om supplerande stønad § 22 sier: "]],   // § 21-12 has new words from 1 January 2027 (lov 20.6.2025 nr. 38)
    spoken: [["section:1997-02-28-19:kapittel-7-kapittel-1-paragraf-19", ["Klage eller anke settes fram skriftlig eller muntlig for den enheten som Arbeids- og velferdsdirektoratet bestemmer.", "Klage settes fram skriftlig eller muntlig for den enheten som Arbeids- og velferdsdirektoratet bestemmer."], "Du trenger ikke å klage skriftlig. Folketrygdloven § 21-12 sier: "]],
    moved: [["section:1967-02-10-0:kapittel-6-paragraf-3", "Fristen regnes overensstemmende med reglene i domstollovens §§ 148 og 149", "Forvaltningsloven § 30 sier: "], ["section:1915-08-13-5:kapittel-10-paragraf-5", "Ender en frist paa en lørdag, helgedag eller dag som etter lovgivningen er likestilt med helgedag forlenges fristen til den nærmest følgende virkedag.", "Domstolloven § 149 sier: "]],
    health: [["section:1999-07-02-63:kapittel-8-paragraf-8", "Forvaltningslovens regler om behandling av klager over enkeltvedtak gjelder så langt de passer", "For helse- og omsorgstjenester gjelder de samme reglene. Pasient- og brukerrettighetsloven § 7-7 sier: "]],
    nav: [["section:1997-02-28-19:kapittel-7-kapittel-1-paragraf-1", "Forvaltningsloven gjelder med de særlige bestemmelser som er gitt i dette kapitlet.", "For ytelser etter folketrygdloven gjelder de samme reglene. Folketrygdloven § 21-1 sier: "], ["section:2002-03-08-4:kapittel-5-paragraf-3", "Ved behandlingen av saker etter loven her gjelder reglene i forvaltningsloven", "Det samme gjelder barnetrygd. Barnetrygdloven § 16 sier: "], ["section:2005-04-29-21:kapittel-4-paragraf-1", "Reglane i forvaltningslova gjeld for handsaminga av saker om supplerande stønad", "Det samme gjelder supplerende stønad. Lov om supplerande stønad § 15 sier: "]],
    journal: [["section:1999-07-02-63:kapittel-6-paragraf-1", "Pasienten og brukeren har rett til innsyn i journalen sin med bilag og har etter særskilt forespørsel rett til kopi", "Pasient- og brukerrettighetsloven § 5-1 sier: "]],
    aside: [["section:1999-07-02-63:kapittel-2-paragraf-19", "Forvaltningsloven kapittel IV og V gjelder for vedtak som treffes etter § 2-6 a, men ikke for andre vedtak etter kapitlet her.", "De vanlige reglene om begrunnelse og innsyn i saken gjelder ikke for alle helse- og omsorgstjenester. Pasient- og brukerrettighetsloven § 2-7 sier: "]],
    kept: [["section:1999-07-02-63:kapittel-2-paragraf-19", "For vedtak om tjenester etter helse- og omsorgstjenesteloven §§ 3-2 første ledd nr. 6 bokstavene a til c, 3-6 og 3-8, som forventes å vare lenger enn to uker, gjelder likevel reglene i forvaltningsloven kapittel IV og V", "For blant annet hjemmetjenester, støttekontakt og sykehjem gjelder reglene når tjenesten er ventet å vare lenger enn to uker. Pasient- og brukerrettighetsloven § 2-7 sier: "]],
    late: [["section:1967-02-10-0:kapittel-6-paragraf-4", "Selv om klageren har oversittet klagefristen, kan klagen tas under behandling", "Det finnes unntak når fristen er ute. Forvaltningsloven § 31 sier: "]],
    postpone: [["section:1967-02-10-0:kapittel-8-paragraf-2", "Underinstansen, klageinstans eller annet overordnet organ kan beslutte at vedtak ikke skal iverksettes før klagefristen er ute eller klagen er avgjort.", "Forvaltningsloven § 42 sier: "]],
  };
  const DAY = /^\d{4}-\d\d-\d\d$/, onDay = (date, days) => { const [y, m, d] = date.split("-").map(Number); return new Date(Date.UTC(y, m - 1, d + days)).toISOString().slice(0, 10); };
  // A Saturday, a Sunday, a holiday in helligdagsloven § 2, or 1 or 17 May. The two eves, 24 and 31 December, are working days here. Easter by the anonymous Gregorian method.
  function dayOff(date) {
    const [y, m, d] = date.split("-").map(Number), a = y % 19, b = Math.floor(y / 100), c = y % 100, h = (19 * a + b - (b >> 2) - Math.floor((b - Math.floor((b + 8) / 25) + 1) / 3) + 15) % 30, k = (32 + 2 * (b % 4) + 2 * (c >> 2) - h - c % 4) % 7;
    const n = h + k - 7 * Math.floor((a + 11 * h + 22 * k) / 451) + 114, at = Date.UTC(y, m - 1, d), fromEaster = Math.round((at - Date.UTC(y, Math.floor(n / 31) - 1, n % 31 + 1)) / 864e5);
    return [0, 6].includes(new Date(at).getUTCDay()) || [-3, -2, 1, 39, 50].includes(fromEaster) || ["01-01", "05-01", "05-17", "12-25", "12-26"].includes(date.slice(5));
  }
  const WEEKDAYS = ["søndag", "mandag", "tirsdag", "onsdag", "torsdag", "fredag", "lørdag"], dayName = date => WEEKDAYS[new Date(date + "T00:00:00Z").getUTCDay()] + " " + day(date);
  // The time limits the law may give. Where a decision can rest on both, the reader is asked, and until then both are shown.
  // `why` is the rule that lets forvaltningsloven's way of counting hold there too. Kontantstøtte has three weeks: its act takes nothing from folketrygdloven § 21-12.
  const LIMIT = {
    health: { kind: "health", weeks: 4, rule: "weeks4", why: "health", title: "En helse- eller omsorgstjeneste, for eksempel sykehjem eller hjemmesykepleie", about: "en helse- eller omsorgstjeneste", has: "helse- og omsorgstjenester har fire uker" },
    nav: { kind: "nav", weeks: 6, rule: "weeks6", why: "nav", title: "En ytelse etter folketrygdloven, barnetrygdloven eller loven om supplerende stønad, for eksempel dagpenger, sykepenger, arbeidsavklaringspenger (AAP), uføretrygd eller barnetrygd", about: "en ytelse etter folketrygdloven, barnetrygdloven eller loven om supplerende stønad", has: "ytelser etter folketrygdloven, barnetrygdloven og loven om supplerende stønad har seks uker" },
    unsettled: { kind: "unsettled", weeks: 3, rule: "weeks3", why: "health" },   // pasient- og brukerrettighetsloven § 6-1: § 7-5 gives four weeks for a complaint "etter § 7-2", and § 7-2 does not name § 6-1
    other: { kind: "other", weeks: 3, rule: "weeks3", title: "Noe annet, for eksempel byggesak, økonomisk sosialhjelp eller kontantstøtte", about: "noe annet" },
  };
  const NATIONAL = ["law:1997-02-28-19", "law:2002-03-08-4", "law:2005-04-29-21"], kindOf = b => b.document_id === HEALTH ? b.section_number === "6-1" ? "unsettled" : "health" : NATIONAL.includes(b.document_id) ? "nav" : "other";
  const limitsFor = rights => Object.values(LIMIT).filter(l => rights.length ? rights.some(b => kindOf(b) === l.kind) : l.kind !== "unsettled");
  const limitsOf = (m, s) => { const own = m.limits.filter(l => l.kind === s.law); return m.limits.length > 1 && own.length ? own : m.limits; };
  // Pasient- og brukerrettighetsloven § 2-7 sets forvaltningsloven's chapters IV and V (access, reasons, the letter) aside for decisions under its chapter 2, and
  // keeps them for the services in KEPT. OUTSIDE are those the exception cannot cover. "some" is every other health service, where the page cannot know (care for the
  // dying can be given at home or in a nursing home): the rules are then shown with the exception beside them (issue #1034).
  const KEPT = ["brukerstyrt-personlig-assistanse", "helse-og-omsorgstjenester-i-hjemmet", "korttidsopphold-i-institusjon", "stoette-til-paaroerende", "stoettekontakt", "omsorgsbolig", "plass-i-sykehjem"].map(x => "service_type:" + x), OUTSIDE = ["fastlege", "fysioterapi-og-ergoterapi", "habilitering-og-rehabilitering", "individuell-plan-og-koordinator"].map(x => "service_type:" + x), CHAPTERS = ["reasons", "access", "told"];
  function general(m, s) {
    const kinds = limitsOf(m, s).map(l => l.kind);
    return !kinds.some(k => ["health", "unsettled"].includes(k)) ? "all" : m.service && KEPT.includes(m.service.id) ? "kept" : m.service && OUTSIDE.includes(m.service.id) && kinds.every(k => k === "health") ? "none" : "some";
  }
  const rulesOf = (m, s, key) => CHAPTERS.includes(key) && general(m, s) === "none" ? key === "access" ? m.rules.journal : [] : m.rules[key] || [];
  const exceptOf = (m, s) => ({ all: [], kept: m.rules.kept })[general(m, s)] || [...m.rules.aside, ...m.rules.kept];
  const UNSETTLED = "Det er uklart om klagefristen for denne tjenesten er tre eller fire uker. Vi regner med tre, for det er tryggest. Se fristen i brevet du fikk.", unsettled = m => m.limits.some(l => l.kind === "unsettled");
  // A time limit the page counts with, where the law's own words are not in the build any more: the act may be changed, and the reader is told (issue #1297).
  const CHANGED = "Vi fant ikke igjen alle lovens ord om klagefristen. Loven kan være endret. Se fristen i brevet du fikk.", changed = (m, s) => limitsOf(m, s).some(l => (m.rules[l.rule] || []).length < RULES[l.rule].length);
  const OTHER_DAY = "Står det en annen frist i brevet, spør den som sendte det, hvilken som gjelder.";
  // The last day to complain, worked out from the day the reader got the decision, and moved to the next working day where it ends on a day off.
  // `state` is what cannot be worked out, or whether the day has passed: "part" when one of two possible days has.
  function lastDay(m, s, today) {
    if (!DAY.test(s.got) || onDay(s.got, 0) !== s.got) return { state: "none", days: [] };
    if (s.got > today) return { state: "ahead", days: [] };
    const days = limitsOf(m, s).map(l => { const end = onDay(s.got, l.weeks * 7); let last = end; while (dayOff(last)) last = onDay(last, 1); return { ...l, end, last, past: last < today }; });
    return { state: days.every(d => d.past) ? "past" : days.some(d => d.past) ? "part" : "open", days };
  }
  const weeksOf = l => ({ 3: "tre", 4: "fire", 6: "seks" })[l.weeks], spoken = (m, s) => limitsOf(m, s).every(l => l.kind === "nav");   // a complaint to Nav need not be written
  // The law's words on the time limit, those on a day that is moved, and the calculation itself.
  function limitOf(m, s, today) {
    const { days } = lastDay(m, s, today), on = days.filter(d => d.last !== d.end), moved = on.length ? [...m.rules.moved, ...on.flatMap(d => m.rules[d.why] || [])] : [];
    const sums = days.filter(d => m.rules[d.rule][0]).map(d => ({ label: LABEL.sum, refs: [m.rules[d.rule], d.last !== d.end ? [m.rules.moved, m.rules[d.why] || []] : []].flat(3).flatMap(r => r.refs),
      text: (days.length > 1 ? "Gjelder vedtaket " + d.about + ", og du fikk det " : "Fikk du vedtaket ") + day(s.got) + ", er siste dag " + day(d.last) + ". Det er " + weeksOf(d) + " uker etter" + (d.last !== d.end ? ", flyttet fra " + dayName(d.end) + " fordi fristen ikke kan ende på en lørdag, søndag eller helligdag." : ".") }));
    return { rules: [...limitsOf(m, s).flatMap(l => m.rules[l.rule]), ...(unsettled(m) ? m.rules.weeks4 : [])], moved, sums, how: spoken(m, s) ? m.rules.spoken : [] };
  }
  // What is said when a day has passed. Three weeks alone never settle it where the matter may have another time limit.
  function pastOf(m, s, d) {
    const ask = " Spør den som traff vedtaket, om klagen likevel kan behandles.", other = m.service ? "" : " Noen lover har en annen frist. Se hva som står i brevet du fikk.";
    const weeks = days => "Fristen på " + andList(days.map(weeksOf)) + " uker er gått ut.", others = m.limits.filter(l => l.kind !== "other").map(l => l.has);
    if (d.state === "part") return [weeks(d.days.filter(x => x.past).sort((a, b) => a.weeks - b.weeks)), ...d.days.filter(x => !x.past).map(x => "Gjelder vedtaket " + x.about + ", er fristen " + weeksOf(x) + " uker, og siste dag er " + day(x.last) + ".")].join(" ");
    if (d.state !== "past") return "";
    if (d.days.length > 1) return "Alle fristene er gått ut, også den på " + weeksOf(d.days.reduce((a, b) => a.weeks > b.weeks ? a : b)) + " uker." + other + ask;
    if (unsettled(m)) return weeks(d.days) + " Er fristen fire uker, er siste dag senere." + ask;
    return others.length && d.days[0].kind === "other" ? weeks(d.days) + " Men " + andList(others) + "." + other + ask : "Fristen vi har regnet ut, er gått ut." + ask;
  }
  // One month after the reader asked or applied: from that day the law wants a preliminary answer in a case about a decision. Null while there is no day, or it is ahead.
  function monthOf(m, s, today) {
    const rule = m.rules.when[1]; if (!rule || !DAY.test(s.sent) || onDay(s.sent, 0) !== s.sent || s.sent > today) return null;
    const [y, mo, d] = s.sent.split("-").map(Number), days = new Date(Date.UTC(y, mo + 1, 0)).getUTCDate(), after = new Date(Date.UTC(y, mo, Math.min(d, days))).toISOString().slice(0, 10);
    return { label: LABEL.sum, text: "Kom søknaden eller spørsmålet fram " + day(s.sent) + ", er en måned gått " + day(after) + ".", refs: rule.refs };
  }
  const empty = () => ({ v: 1, what: "", stand: "", law: "", got: "", sent: "", want: "", because: "", asks: "", postpone: false, helper: false, forOther: false, own: { title: "" }, choice: "" });
  const alternativesOf = s => [...WAYS.filter(([id]) => id !== "help").map(([id, title]) => ({ id, title, on: true })), { id: "own", title: s.own.title.trim(), on: !!s.own.title.trim() }];
  const about = (m, s) => m.service ? "«" + m.service.label + "»" : filled(s.what) ? s.what.trim() : "[skriv hva saken gjelder]";
  const need = what => "Må fylles ut av deg: " + what + ".";
  const LACKS = { ask: [["asks", "hva du lurer på"]], when: [["sent", "når du søkte eller spurte"]], reasons: [["got", "når du fikk vedtaket"]], access: [], complain: [["got", "når du fikk vedtaket"], ["want", "hvilken endring du ber om"], ["because", "hvorfor du mener det"]], own: [["asks", "hva du vil skrive"]] };
  function missingOf(m, s) {
    const today = new Date().toLocaleDateString("sv-SE"), d = lastDay(m, s, today);
    return [s.stand ? null : "Du har ikke valgt hvor saken står.", s.choice ? null : "Du har ikke valgt hva du vil gjøre. Teksten er et spørsmål til du velger noe annet.", m.service || filled(s.what) ? null : need("hva saken gjelder"),
      ...LACKS[s.choice || "ask"].map(([key, what]) => filled(s[key]) ? null : need(what)), d.state === "ahead" ? "Dagen du fikk vedtaket, er fram i tid. Sjekk datoen." : null,
      s.choice === "complain" && d.days.length > 1 ? "Du har ikke valgt hva slags tjeneste vedtaket gjelder. Teksten har alle fristene." : null, s.choice === "complain" ? pastOf(m, s, d) : null].filter(Boolean);
  }
  function textOf(m, s, today) {
    const w = workbench.writer({ ...m, name: "Utkast" }), { blocks, head, p, say, mine, made, list } = w, way = s.choice === "own" ? "own" : s.choice || "ask", of = about(m, s), rules = key => { for (const r of rulesOf(m, s, key)) say(r, key); };
    const open = (key, more, what, at) => filled(s[key]) ? mine(more, s[key], at) : p(need(what), at), complain = way === "complain";
    // Written and signed by one who has fullmakt (issue #997): the letter says whom it is for, and the line of one who only has a helper is left out.
    const other = !!s.forOther, WHO = "[navn på den saken gjelder]", healthRule = other && complain && limitsOf(m, s).some(l => l.kind === "health") ? m.rules.proxyHealth || [] : [];
    blocks.push({ kind: "kind", text: KIND[way] || KIND.ask }, { kind: "title", text: way === "own" ? s.own.title.trim() : HEAD[way] + of + (way === "when" ? "?" : ""), at: "saken" });
    made(today);
    p("Til: " + (complain && spoken(m, s) ? "den enheten som står i brevet du fikk." : complain || way === "reasons" ? "den som traff vedtaket." : "kommunen eller fylkeskommunen som har ansvar for tjenesten."), "saken");
    head("SAKEN", "saken");
    p(other ? { ask: "Jeg ber på vegne av " + WHO + " om veiledning om " + of + ".", when: "Jeg skriver på vegne av " + WHO + ", som venter på svar i saken sin om " + of + ".", reasons: "Jeg ber på vegne av " + WHO + " om å få begrunnelsen for vedtaket om " + of + ".",
      access: "Jeg ber på vegne av " + WHO + " om å få se dokumentene i saken om " + of + ".", complain: "Jeg klager på vegne av " + WHO + " på vedtaket om " + of + ".", own: "Saken gjelder " + of + ". Jeg skriver på vegne av " + WHO + "." }[way]
      : { ask: "Jeg ber om veiledning om " + of + ".", when: "Jeg venter på svar i saken min om " + of + ".", reasons: "Jeg ber om å få begrunnelsen for vedtaket om " + of + ".", access: "Jeg ber om å få se dokumentene i saken min om " + of + ".", complain: "Jeg klager på vedtaket om " + of + ".", own: "Saken gjelder " + of + "." }[way], "saken");
    if (other) p("Jeg har fullmakt fra " + WHO + ". Fullmakten ligger ved.", "help");
    if (DAY.test(s.got) && ["reasons", "complain", "access", "own"].includes(way)) mine(other ? ", når vedtaket kom fram" : ", når jeg fikk vedtaket", day(s.got), "got"); else if (complain || way === "reasons") p(need("når du fikk vedtaket"), "got");
    if (way === "when") { if (DAY.test(s.sent)) mine(", når jeg søkte eller spurte", day(s.sent), "sent"); else p(need("når du søkte eller spurte"), "sent"); }
    if (m.right) say(m.right, "saken");
    if (complain) {
      head("DETTE BER JEG OM", "want"); open("want", ", endringen jeg ber om", "hvilken endring du ber om", "want");
      if (s.postpone) { p("Jeg ber om at vedtaket ikke settes i verk før klagen er avgjort.", "postpone"); rules("postpone"); }
      head("DERFOR KLAGER JEG", "because"); open("because", ", begrunnelse", "hvorfor du mener det", "because");
    } else {
      head("DETTE BER JEG OM", "asks");
      if (way === "when") p("Når kan jeg regne med svar? Hvis saken tar lang tid, ber jeg om å få vite hvorfor.", "asks");
      if (way === "reasons") p("Hvilke regler bygger vedtaket på, og hvilke opplysninger om saken er lagt til grunn?", "asks");
      if (way === "access") p("Jeg ber om en liste over dokumentene. Hvis noe er unntatt, ber jeg om å få vite hvilken regel det bygger på.", "asks");
      if (["ask", "own"].includes(way)) open("asks", ", spørsmål", way === "own" ? "hva du vil skrive" : "hva du lurer på", "asks"); else if (filled(s.asks)) mine(", spørsmål", s.asks, "asks");
    }
    if (s.helper && !other) p("Jeg har en som hjelper meg i saken. Skriftlig fullmakt ligger ved hvis hjelperen ikke er advokat.", "help");
    const law = way === "own" ? "" : way;
    if (rulesOf(m, s, law).length || complain || s.helper || other) { head("REGLENE JEG VISER TIL", law || "help"); if (law) rules(law); if (way === "when" && monthOf(m, s, today)) say(monthOf(m, s, today), "sent"); if (s.helper || other) rules("help");
      if (other) { rules("proxy"); if (complain && !spoken(m, s)) rules("signed"); for (const x of healthRule) say(x, "help"); } if (complain) { const limit = limitOf(m, s, today); for (const x of [...limit.rules, ...limit.moved, ...limit.sums]) say(x, "got"); } }
    head("FØR DU SENDER (TA BORT DENNE DELEN)");
    p("Skriv navn, adresse og saksnummer først når du sender. Send teksten i skjemaet eller postkassen den som har saken, oppgir.");
    if (other) p("Du skriver for en annen. Sett inn navnet på den saken gjelder, og skriv under med ditt eget navn. Legg ved skriftlig fullmakt hvis du ikke er advokat. Teksten bygger på at du har fullmakt. Den sier ikke hvem som kan klage for en annen uten fullmakt.");
    if (["reasons", "access"].includes(way)) for (const x of exceptOf(m, s)) say(x, way);
    if (complain && unsettled(m)) p(UNSETTLED);
    if (complain && changed(m, s)) p(CHANGED);
    if (complain) p(spoken(m, s) ? OTHER_DAY : "Står det en annen frist i brevet du fikk, følg den tidligste. Klagen skal være undertegnet."); if (complain && spoken(m, s)) for (const x of m.rules.spoken) say(x, "got");
    p("Teksten sier ikke at du har rett til tjenesten, eller at noen har gjort en feil. Det er det den som behandler saken, som må vurdere.");
    p("Opplysninger kan mangle eller være endret. Åpne kildene for å kontrollere dem.");
    return list();
  }
  return { STANDS, WAYS, FIRST, KIND, RULES, SAME_FOR_ALL, OTHER_DAY, UNSETTLED, CHANGED, changed, KEPT, general, rulesOf, exceptOf, unsettled, limitsFor, limitsOf, spoken, lastDay, limitOf, pastOf, monthOf, empty, alternativesOf, missingOf, textOf };
})();

// Services that are themselves a step in a case, or whose complaints follow rules of their own. They are left out of the list, and the page says so.
const CITIZEN_ELSEWHERE = ["service_type:klage-paa-vedtak", "service_type:klage-paa-karakter", "service_type:partsinnsyn", "service_type:innsyn-i-egne-personopplysninger", "service_type:valg-av-og-fritak-for-meddommere", "service_type:forhaandskonferanse-i-byggesak", "service_type:vitnemaal-og-foering-av-fravaer", "service_type:trygt-og-godt-skolemiljoe", "service_type:barnehageplass", "service_type:tannhelsetjeneste"];
// Those of them where the law sets forvaltningsloven aside. The page shows their own rules, and writes no letter with rules that do not apply.
const CITIZEN_OWN_RULES = {
  "service_type:barnehageplass": { name: "barnehageplass", regulation: ["forskrift:2005-12-16-1477", "Forskrift om saksbehandlingsregler ved opptak i barnehage"], rules: [
    ["section:2005-06-17-64:kapittel-4-paragraf-7", "Forvaltningsloven kapittel IV til VI gjelder ikke for opptak i barnehage.", "Barnehageloven § 17 sier: "],
    ["section:2005-12-16-1477:paragraf-7", "Søkere som får avslag på søknad om barnehageplass og søkere som ved tildeling av barnehageplass verken får sitt første eller andre ønske om barnehageplass oppfylt, kan klage på avgjørelsen. Retten gjelder kun søkere som har søkt om barnehageplass innen søknadsfrist kommunen fastsetter", "Hvem som kan klage. Forskriften § 6 sier: "],
    ["section:2005-12-16-1477:paragraf-8", "Klagen må fremsettes skriftlig for kommunen og må nevne den avgjørelse det klages over og de grunner klagen støtter seg til.", "Hvor du sender klagen, også når barnehagen er privat. Forskriften § 7 sier: "],
    ["section:2005-12-16-1477:paragraf-9", "Kommunens klageorgan er klageinstans.", "Hvem som avgjør klagen. Forskriften § 8 sier: "],
    ["section:2005-12-16-1477:paragraf-10", "Klagefristen er 3 uker fra det tidspunkt underretning om avgjørelsen er kommet fram til vedkommende søker.", "Fristen. Forskriften § 9 sier: "],
    ["section:2005-12-16-1477:paragraf-10", "Krav om begrunnelse etter § 4 avbryter fristen. Ny frist løper fra det tidspunkt søkeren har mottatt begrunnelsen.", "Ber du om begrunnelse, stopper fristen. Den samme paragrafen sier: "],
    ["section:2005-12-16-1477:paragraf-5", "kan kreve en skriftlig begrunnelse for avgjørelsen.", "Begrunnelse, for dem som kan klage. Forskriften § 4 sier: "]] },
  "service_type:tannhelsetjeneste": { name: "den offentlige tannhelsetjenesten", regulation: null, rules: [
    ["section:1983-06-03-54:kapittel-2-paragraf-1", "Forvaltningslovens regler gjelder ikke for vedtak etter denne paragrafen.", "Tannhelsetjenesteloven § 2-1 sier: "],
    ["section:1983-06-03-54:kapittel-2-paragraf-4", "Den som ikke får den hjelp som er bestemt i denne lov og godkjent plan, kan klage til det organ fylkeskommunen bestemmer. Går avgjørelsen klageren imot eller avvises klagen, kan avgjørelsen klages til statsforvalteren.", "Hvor du klager. Tannhelsetjenesteloven § 2-3 sier: "],
    ["section:1983-06-03-54:kapittel-2-paragraf-4", "Fristen for å klage er i alle tilfelle tre uker fra vedkommende fikk høve til å klage.", "Fristen. Den samme paragrafen sier: "]] },
};
async function citizenOwnRules(t, body) {
  const movedOn = pageWatch();
  const own = CITIZEN_OWN_RULES[t.id], found = (await Promise.all(own.rules.map(r => quotedRule(r, lawDated(body.build))))).filter(Boolean);
  if (movedOn()) return;
  visit("Klage: " + short(t.label, 26));
  show(el("p", {}, link("arbeidsbenk/innbygger", "Velg en annen tjeneste")), el("p", { class: "overline" }, "Arbeidsbenk · Rettigheter og tjenester"), el("h1", { class: "small" }, "Slik klager du: " + t.label),
    el("p", { class: "lead" }, "Denne tjenesten har egne regler for klage. Derfor lager vi ikke et utkast til klage her."),
    found.length ? el("ul", { class: "wb-facts" }, found.map(f => el("li", {}, el("span", { class: "tag" }, f.label), " ", f.text, workbench.sourcesOf(f.refs)))) : el("p", {}, "Vi fant ikke reglene i dataene våre. Se brevet du fikk."),
    el("p", { class: "note" }, "Står det en annen frist i brevet, følg den tidligste."), own.regulation ? el("p", {}, link("document/" + enc(own.regulation[0]), "Les hele forskriften: " + own.regulation[1])) : null, el("p", {}, link("service-type/" + enc(t.id), "Mer om tjenesten")));
  foot(body);
}
const citizenRight = t => t.legal_basis.filter(b => b.role === "right" && b.in_build);
async function citizenHome(says) {
  const movedOn = pageWatch();
  const at = "arbeidsbenk/innbygger/", body = await everyRow("/service-types"), rows = body.data.filter(t => !ofState(t) && citizenRight(t).length && !CITIZEN_ELSEWHERE.includes(t.id)).sort((a, b) => a.label.localeCompare(b.label, "nb")), away = body.data.filter(t => CITIZEN_ELSEWHERE.includes(t.id)).sort((a, b) => a.label.localeCompare(b.label, "nb"));
  if (movedOn()) return;
  const input = el("input", { type: "search", id: "wb-tjeneste", class: "wb-field", autocomplete: "off" }), count = el("p", { role: "status", class: "soft" }), list = el("ul", { class: "list" });
  const item = t => { const b = citizenRight(t)[0]; return el("li", {}, link(at + enc(t.id), t.label), el("div", { class: "soft" }, (t.recipients ? "For: " + lowerFirst(t.recipients) + " · " : "") + docName(b.document_title, b.document_short_title) + " " + sectionHead(b.section_number))); };
  const awayTo = t => link(CITIZEN_OWN_RULES[t.id] ? at + enc(t.id) : "service-type/" + enc(t.id), t.label);
  // The same finder as the main search, so that "hjemmehjelp" finds its service, and after it the names that hold the letters typed so far.
  const found = q => { const all = [...rows, ...away], first = servicesFor(all, q); return [...first, ...all.filter(t => !first.includes(t) && (t.label + " " + (t.recipients || "")).toLowerCase().includes(q))]; };
  const draw = () => { const q = input.value.trim().toLowerCase(), met = q ? found(q) : rows; list.replaceChildren(...met.map(t => away.includes(t) ? el("li", {}, awayTo(t), el("div", { class: "soft" }, "Følger andre regler for klage")) : item(t))); count.textContent = met.length ? sectionReport.count(met.length, "tjeneste", "tjenester") + "." : "Ingen treff. Prøv et annet ord, eller velg «Et annet vedtak»."; };
  input.addEventListener("input", draw); draw();
  visit("Arbeidsbenk: innbyggere");
  show(el("p", {}, link("for/innbygger", "Rettigheter og tjenester")), el("p", { class: "overline" }, "Arbeidsbenk · Rettigheter og tjenester"), el("h1", { class: "small" }, "Hvilken tjeneste gjelder det?"), says ? el("p", { class: "note" }, says) : null,
    el("p", { class: "lead" }, "Velg tjenesten. Du får se hva loven sier, og et utkast til et spørsmål eller en klage som du kan sende selv."), draftList(workbench.drafts("innbygger"), at),
    el("p", {}, link(at + "annet", "Et annet vedtak, eller en tjeneste som ikke står her")),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Tjenester der loven gir noen en rett"), body.data.some(ofState) ? el("p", {}, "Her er kommunens og fylkeskommunens tjenester. Staten har egne frister og regler for klage på flere områder. ", link("service-types/stat", "Se statens tjenester"), ".") : null, el("p", { class: "soft" }, "KI har koblet tjenestene til paragrafene. Ikke validert, og listen er ikke fullstendig. Om retten gjelder deg, avhenger av vilkårene i paragrafen."), el("p", { class: "wb-p" }, el("label", { for: "wb-tjeneste" }, "Finn tjenesten"), input), count, list),
    away.length ? el("details", { class: "more" }, el("summary", {}, "Saker som følger andre regler"), el("p", { class: "soft" }, "Disse har egne regler for klage, eller er selv et steg i en sak. Les paragrafene på siden for hver av dem."), el("ul", { class: "list" }, away.map(t => el("li", {}, awayTo(t))))) : null);
  foot(body);
}

async function citizenBench(id) {
  const movedOn = pageWatch();
  if (!id) return citizenHome();
  const [body, written] = await Promise.all([everyRow("/service-types"), api("/area-texts").catch(notThere)]), service = id === "annet" ? null : body.data.find(t => t.id === id && !ofState(t) && citizenRight(t).length && !CITIZEN_ELSEWHERE.includes(id));
  if (movedOn()) return;
  const own = CITIZEN_OWN_RULES[id] && body.data.find(t => t.id === id); if (own) return citizenOwnRules(own, body);
  if (id !== "annet" && !service) return citizenHome("Vi fant ikke tjenesten i adressen, eller den følger andre regler. Velg en annen, eller «Et annet vedtak».");
  const L = citizenLetter, dated = lawDated(body.build), rights = service ? citizenRight(service) : [], keys = Object.keys(L.RULES), sections = await Promise.all(rights.map(b => api("/sections/" + enc(b.section_id)).catch(notThere)));
  const quoted = await Promise.all(keys.map(k => Promise.all(L.RULES[k].map(r => quotedRule(r, dated)))));
  if (movedOn()) return;
  const refs = sections.filter(Boolean).map(x => x.data).map(x => ({ publisher: "Lovdata", title: docName(x.document.title, x.document.short_title) + " " + sectionHead(x.number), url: x.lovdata_url || "https://api.lovdata.no/", date: dated(x.document.id) }));
  const m = { name: service ? service.label : "Et annet vedtak", alone: true, service, code: "", areas: [], figures: null, duties: null, lawSource: {}, dated, limits: L.limitsFor(rights), rules: Object.fromEntries(keys.map((k, i) => [k, quoted[i].filter(Boolean)])), texts: written ? written.data.citizen.filter(kiMarked) : [],
    right: refs.length ? { label: workbench.LABEL.analysis, more: ", ikke validert", text: "Tjenesten bygger på " + sectionReport.joined(refs.map(r => r.title)) + ". Om vilkårene er oppfylt, må vurderes i saken.", refs } : null };
  const today = new Date().toLocaleDateString("sv-SE"), choice = sectionChoice(L.alternativesOf, "Hva vil du skrive?", ""), wayBox = el("div", {}), dayBox = el("div", {}), ruleBox = el("div", {}), waitBox = el("div", {}), only = {}, nodes = {}, sides = {};
  const facts = (ui, rows) => el("ul", { class: "wb-facts" }, rows.filter(Boolean).map(f => ui.statement(f)));
  function drawDay(ui) {   // the time limit, as soon as there is a decision
    const d = L.lastDay(m, ui.s, today), limit = L.limitOf(m, ui.s, today), past = L.pastOf(m, ui.s, d), got = ["no", "unclear"].includes(ui.s.stand);
    nodes.got.hidden = !got; nodes.law.hidden = !got || m.limits.length < 2; nodes.sent.hidden = ui.s.stand !== "wait";
    waitBox.replaceChildren(facts(ui, limit.rules));
    const month = ui.s.stand === "wait" ? L.monthOf(m, ui.s, today) : null;
    dayBox.replaceChildren(...(!got ? month ? [facts(ui, [m.rules.when[1], month])] : [] : [el("h3", {}, "Fristen for å klage"), facts(ui, [...limit.rules, ...limit.moved, ...limit.sums, ...limit.how, ...L.rulesOf(m, ui.s, "told"), ...(d.state === "past" && d.days.some(x => x.kind !== "health") ? m.rules.late : [])]),
      L.unsettled(m) ? el("p", {}, L.UNSETTLED) : null, L.changed(m, ui.s) ? el("p", {}, L.CHANGED) : null, el("p", { class: "note" }, d.state === "none" ? "Fyll inn når du fikk vedtaket, så regner vi ut siste dag." : d.state === "ahead" ? "Dagen du skrev, er fram i tid. Sjekk datoen." : past ? past : L.spoken(m, ui.s) ? L.OTHER_DAY : "Står det en annen frist i brevet, følg den tidligste.")].filter(Boolean)));
  }
  function drawWays(ui) {
    const first = L.FIRST[ui.s.stand] || [], rest = L.WAYS.filter(([k]) => !first.includes(k)); ruleBox.replaceChildren(...(first.length ? [facts(ui, [...first.flatMap(k => L.rulesOf(m, ui.s, k)), ...(first.some(k => ["reasons", "access"].includes(k)) ? L.exceptOf(m, ui.s) : [])])] : [el("p", {}, "Velg hvor saken står under «Saken» først.")]));
    const away = L.general(m, ui.s) === "none"; for (const key of ["reasons", "access"]) { sides[key][0].hidden = away; sides[key][1].hidden = !away; }   // what KI wrote rests on the chapters that do not hold here
    const way = ([key]) => nodes[key];
    wayBox.replaceChildren(...(first.length ? [...L.WAYS.filter(([k]) => first.includes(k)).map(way), el("details", { class: "more" }, el("summary", {}, "Andre ting du kan gjøre"), rest.map(way))] : L.WAYS.map(way))); }
  const showFor = ui => { const at = ui.s.choice || "ask"; only.asks.hidden = at === "complain"; only.complain.hidden = at !== "complain"; };
  const parts = ui => {
    const { field, tick, ownPart } = ui, date = (key, label) => { const node = el("input", { type: "date", id: "wb-" + key, class: "wb-field", max: today }); node.addEventListener("input", () => { ui.s[key] = node.value; drawDay(ui); ui.changed(key); }); ui.controls.push(() => { node.value = ui.s[key]; }); return el("p", { class: "wb-p" }, el("label", { for: "wb-" + key }, label), node); };
    nodes.got = date("got", "Når fikk du vedtaket?"); nodes.sent = date("sent", "Når søkte eller spurte du?");
    const pickOne = (key, legend, options, at) => el("fieldset", { class: "wb-choice" }, el("legend", {}, legend), el("div", { class: "wb-options" }, options.map(([value, title]) => { const r = el("input", { type: "radio", name: "wb-" + key, value }); r.addEventListener("change", () => { ui.s[key] = value; drawDay(ui); drawWays(ui); ui.changed(at); }); ui.controls.push(() => { r.checked = ui.s[key] === value; }); return el("label", { class: "wb-tick" }, r, el("span", {}, title)); })));
    const stand = pickOne("stand", "Hvor står saken?", L.STANDS, "saken"); nodes.law = pickOne("law", "Hva gjelder vedtaket? Fristen er ikke den samme.", m.limits.map(l => [l.kind, l.title]), "got");
    only.asks = el("div", {}, ownPart("spørsmål", field("Hva vil du spørre om eller si?", () => ui.s.asks, v => { ui.s.asks = v; }, "asks", 3)));
    only.complain = el("div", {}, ownPart("klagen", field("Hvilken endring ber du om?", () => ui.s.want, v => { ui.s.want = v; }, "want", 2), field("Hvorfor mener du det?", () => ui.s.because, v => { ui.s.because = v; }, "because", 4)),
      el("p", { class: "soft" }, "Private opplysninger, for eksempel om helse, kan du heller skrive inn når du sender klagen."), tick("Be om at vedtaket ikke settes i verk før klagen er avgjort", () => ui.s.postpone, on => { ui.s.postpone = on; }, "postpone"));
    const pickedBox = el("div", {}, choice.box(ui, null)); for (const does of ["change", "click"]) pickedBox.addEventListener(does, () => showFor(ui));
    for (const [key, title] of L.WAYS) sides[key] = [el("div", {}, sectionSides(m, title, sectionReport.textFor(m, key))), el("p", { hidden: true }, "Reglene om begrunnelse og innsyn i forvaltningsloven gjelder ikke for alle helsetjenester. Du kan spørre likevel. KI har ikke skrevet hva som taler for og mot her.")];
    for (const [key, title] of L.WAYS) nodes[key] = el("article", { class: "wb-alt" }, el("h3", {}, title), sides[key], key === "help" ? [tick("Jeg har en som hjelper meg. Ta det med i teksten", () => ui.s.helper, on => { ui.s.helper = on; }, "help"), tick("Jeg skriver for en annen og har fullmakt. Skriv teksten slik", () => ui.s.forOther, on => { ui.s.forOther = on; }, "help")] : null);
    return [
      [service ? null : ownPart("hva saken gjelder", field("Hva gjelder saken?", () => ui.s.what, v => { ui.s.what = v; }, "saken")), service ? null : el("p", { class: "soft" }, "Noen tjenester har egne regler for klage: ", Object.entries(CITIZEN_OWN_RULES).map(([own, { name }], i) => [i ? " og " : null, link("arbeidsbenk/innbygger/" + enc(own), name)]), "."), stand, nodes.law, nodes.got, nodes.sent, el("p", { class: "soft" }, "Vi spør ikke om navn, helse eller hvorfor du søker."), dayBox],
      [service ? [el("h3", {}, "Paragrafen tjenesten bygger på"), sections.filter(Boolean).map((x, i) => [i ? null : facts(ui, [m.right]), el("details", {}, el("summary", {}, "Les " + sectionHead(x.data.number) + " i " + docName(x.data.document.title, x.data.document.short_title)), el("p", { style: "white-space:pre-line" }, x.data.text))]), el("p", {}, link("service-type/" + enc(service.id), "Mer om tjenesten"))] : null, el("h3", {}, "Hva loven sier om saken din nå"), ruleBox],
      [el("p", { class: "note" }, m.texts.length ? L.SAME_FOR_ALL : "KI har ikke skrevet hva som taler for og mot. Det må du vurdere selv."), el("p", {}, "Det ene hindrer ikke det andre. Rekkefølgen er ikke en rangering."), wayBox,
        el("article", { class: "wb-alt" }, el("h3", {}, "Vente og ikke gjøre noe nå"), el("p", {}, "Har du fått et vedtak, løper klagefristen likevel. KI har ikke skrevet noe om dette valget."), waitBox),
        el("article", { class: "wb-alt" }, el("h3", {}, "Noe annet"), ownPart("noe annet", field("Hva skal teksten handle om?", () => ui.s.own.title, v => { ui.s.own.title = v; }, "alt-own"))), pickedBox, only.asks, only.complain]];
  };
  return workbench.bench({ key: "innbygger." + id, m, areas: [], first: L.empty, parts, textOf: L.textOf, missingOf: L.missingOf, into: "skjemaet eller postkassen den som har saken, oppgir", pick: "", nameOf: s => service ? service.label : s.what.trim() || "Et annet vedtak",
    tidy: s => { if (!L.STANDS.some(([k]) => k === s.stand)) s.stand = ""; if (!m.limits.some(l => l.kind === s.law)) s.law = ""; if (s.choice && !L.alternativesOf(s).some(a => a.id === s.choice && a.on)) s.choice = ""; },
    redraw: (ui, where) => { if (where === "alt-own") choice.draw(ui); if (["alt-own", "valg"].includes(where)) showFor(ui); }, filled: ui => { choice.clear(); choice.draw(ui); drawDay(ui); drawWays(ui); showFor(ui); }, visited: "Brev: " + short(m.name, 26), bodies: [body, written].filter(Boolean),
    heads: () => [el("p", {}, link("arbeidsbenk/innbygger", "Velg en annen tjeneste")), el("p", { class: "overline" }, "Arbeidsbenk · Rettigheter og tjenester"), el("h1", { class: "small" }, "Hva gjør du videre?"), el("p", { class: "lead" }, m.name), el("p", { class: "wb-when" }, el("strong", {}, "Når: "), "Har du fått et vedtak, løper en frist for å klage. Fyll inn dagen under, så regner vi den ut.")] });
}
