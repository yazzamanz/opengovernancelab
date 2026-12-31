/* School transport for one pupil in primary school (grades 1 to 10) who has one home and goes to the local school.
   Distance is measured. Whether the road is particularly dangerous, and what an injury means on the way to school, is judged by a person. */
(function () {
  const PROTO = typeof module === "object" ? require("../saksbehandling/engine.js") : window.PROTO;
  const FIRST_LIMIT = 2000, OTHER_LIMIT = 4000;   // metres, § 4-1 first paragraph
  const SPEED_SIGN = 50, TRAFFIC_SIGN = 1000;     // our own choice, rule CHECK

  // ---------- small helpers ----------
  const isNum = (x) => typeof x === "number" && isFinite(x);
  const num = (n) => Math.round(n).toString().replace(/\B(?=(\d{3})+$)/g, "\u00a0");
  const metres = (n) => (n % 1 ? num(Math.floor(n)) + "," + String(Math.min(99, Math.max(1, Math.round((n % 1) * 100)))).padStart(2, "0") : num(n)) + "\u00a0meter";   // never rounds a value across a limit
  const limitOf = (f) => (f.grade === 1 ? FIRST_LIMIT : OTHER_LIMIT);
  const limitText = (f) => (f.grade === 1 ? "På 1. trinn må den være lengre enn to kilometer." : "Fra 2. til 10. trinn må den være lengre enn fire kilometer.");
  const stepOf = (run, id) => run.steps.find((s) => s.id === id) || {};
  const yes = (c, id) => c.r[id] === "yes";   // c.r, not c.v, so that a person's overruling counts
  const list = (a) => (a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " og " + a[a.length - 1]);
  const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
  const dueDay = () => PROTO.day(PROTO.addDays(PROTO.TODAY, 14));   // rule TIME

  // What the pupil says, as the end of a sentence that starts with "Eleven" or "Barnet ditt".
  const VIEW = { utrygg: "synes veien er skummel eller vanskelig", skyss: "vil gjerne ha skyss", ga: "vil helst gå selv", ingen: "ble spurt, men ville ikke svare. Det er helt i orden" };

  // ---------- what is missing ----------
  const basicsMissing = (f) => {
    const out = [];
    if (!isNum(f.grade) || f.grade < 1 || f.grade > 10 || f.grade % 1) out.push("Hvilket trinn går barnet på? Vi trenger et trinn fra 1 til 10.");
    if (!isNum(f.age) || f.age < 5 || f.age > 17) out.push("Hvor gammelt er barnet?");
    if (!out.length && Math.abs(f.age - (f.grade + 5)) > 2) out.push("Er trinn og alder riktig? De to passer ikke sammen.");
    if (!isNum(f.metres) || f.metres <= 0) out.push("Hvilken adresse bor barnet på? Vi trenger den for å måle skoleveien.");
    return out;
  };
  const healthMissing = (f) => {
    if (!f.health || f.health === "ingen") return [];
    const out = [];
    if (!f.healthDoc) out.push("Send en uttalelse fra lege eller annet helsepersonell. Den skal si hva helsen betyr på skoleveien. Vi trenger ikke hele sykehistorien.");
    if (f.health === "midlertidig" && (!f.healthEnd || f.healthEnd < PROTO.TODAY)) out.push("Hvor lenge trenger barnet skyss? Vi trenger en dato fram i tid.");
    return out;
  };
  const roadMissing = (f) => (f.childTraffic === "som" || f.childTraffic === "mer" ? [] : ["Hvordan klarer barnet seg i trafikken? Du kan svare selv, eller be læreren gjøre det."]);
  const viewMissing = (f) => (VIEW[f.view] ? [] : ["Hva mener barnet selv? Spør hvordan det er å gå til skolen, og skriv svaret med barnets egne ord. Barnet kan la være å svare. Skriv det i så fall."]);
  // Signs that a person should look at the road, also when the parents have not mentioned it (rule CHECK).
  const roadSigns = (f) => !!f.road || !isNum(f.speed) || !isNum(f.traffic) || f.speed > SPEED_SIGN || f.traffic >= TRAFFIC_SIGN || !f.sidewalk || !f.light || f.childTraffic === "mer" || f.view === "utrygg";

  // ---------- the road and the child, as facts ----------
  const roadFacts = (f) => [
    isNum(f.speed) ? "den høyeste fartsgrensen er " + num(f.speed) + "\u00a0km/t" : "vi vet ikke fartsgrensen",
    isNum(f.traffic) ? "det går omtrent " + num(f.traffic) + " kjøretøy i døgnet" : "vi vet ikke hvor mye trafikk det er",
    f.sidewalk ? "det er fortau eller gangvei hele veien" : "en del av veien mangler fortau og gangvei",
    f.light ? "det er lys langs hele veien" : "en del av veien mangler lys",
  ];
  const childFacts = (f) => "Barnet er " + f.age + " år og går på " + f.grade + ". trinn. Barnet " + (f.childTraffic === "mer" ? "trenger mer hjelp i trafikken enn andre på samme alder." : "klarer seg i trafikken omtrent som andre på samme alder.");

  // ---------- the two questions only a person can answer ----------
  const roadQuestion = (f) => {
    const pro = [], con = [], unknown = [];
    const add = (to, text, ...rules) => to.push({ text, rules });
    if (f.road) add(pro, "Foreldrene mener at veien er særlig farlig eller vanskelig.", "ROAD");
    if (f.view === "utrygg") add(pro, "Eleven sier selv at veien er skummel eller vanskelig.", "HEARD", "BEST");
    if (f.view === "skyss") add(pro, "Eleven vil gjerne ha skyss.", "HEARD", "BEST");
    if (f.view === "ga") add(con, "Eleven sier selv at hen helst vil gå.", "HEARD", "BEST");
    if (!isNum(f.speed)) unknown.push("fartsgrensen");
    else add(f.speed > SPEED_SIGN ? pro : con, "Den høyeste fartsgrensen er " + num(f.speed) + "\u00a0km/t.", "ROADTEST", "CHECK");
    add(f.sidewalk ? con : pro, f.sidewalk ? "Det er fortau eller gangvei hele veien." : "En del av veien mangler fortau og gangvei.", "ROADTEST");
    add(f.light ? con : pro, f.light ? "Det er lys langs hele veien." : "En del av veien mangler lys. Det betyr mest i de mørke månedene.", "ROADTEST", "SEASON");
    if (!isNum(f.traffic)) unknown.push("hvor mye trafikk det er");
    else if (f.traffic >= TRAFFIC_SIGN) add(pro, "Det går omtrent " + num(f.traffic) + " kjøretøy i døgnet.", "ROADTEST", "CHECK");
    else add(con, "Det går omtrent " + num(f.traffic) + " kjøretøy i døgnet. Lite trafikk gjør ikke alltid en vei trygg. I en sak med smal vei og 80\u00a0km/t mente Sivilombudet at eleven hadde rett til skyss, selv med bare 400 kjøretøy i døgnet.", "ROADTEST", "OMBUD");
    if (f.childTraffic === "mer") add(pro, "Eleven trenger mer hjelp i trafikken enn andre på samme alder.", "ROADTEST");
    else add(con, "Eleven klarer seg i trafikken omtrent som andre på samme alder.", "ROADTEST");
    if (f.grade <= 4) add(pro, "Eleven er " + f.age + " år. Alder er en del av vurderingen.", "ROADTEST", "BEST", "CHECK");
    if (f.grade >= 8) add(con, "Eleven er " + f.age + " år. Alder er en del av vurderingen.", "ROADTEST", "CHECK");
    add(pro, "Veien trenger ikke være blant de aller farligste. Sivilombudet sier at kravet er forholdsvis høyt, men ikke svært høyt.", "OMBUD");
    add(con, "Litt fare er det alltid i trafikken. Faren må være en del større enn det elever vanligvis møter.", "OMBUD");
    return {
      text: "Er en del av skoleveien særlig farlig eller vanskelig for denne eleven? Se både på veien og på eleven. Familien bør få se og rette opplysningene om veien før du svarer nei (forvaltningsloven § 17 tredje ledd)." + (unknown.length ? " Vi vet ikke " + list(unknown) + ". Sjekk det først." : ""),
      for: pro, against: con,
      options: [
        { value: "ja", label: "Ja, hele året", result: "yes", text: "Saksbehandleren mener at veien er særlig farlig eller vanskelig for eleven hele året.", set: { winter: false, escort: false },
          reasons: ["Veien har flere farer på samme sted", "Barnet må gå i veibanen der bilene kjører fort", "Veien er for krevende for et barn på denne alderen", "Barnet har særlige behov i trafikken"] },
        { value: "vinter", label: "Ja, men bare om vinteren", result: "yes", text: "Saksbehandleren mener at veien er særlig farlig eller vanskelig for eleven om vinteren.", set: { winter: true, escort: false },
          reasons: ["Veien er mørk når barnet går om vinteren", "Snø og brøytekanter tar plassen der barnet skal gå", "Resten av året er veien trygg nok for barnet"] },
        { value: "folge", label: "Nei, kommunen ordner følge som tar bort faren", result: "no", text: "Saksbehandleren mener at veien ikke er særlig farlig når eleven har følge. Kommunen ordner følget.", set: { winter: false, escort: true },
          reasons: ["Faren gjelder ett sted, og der går en voksen sammen med barnet", "Barnet klarer veien godt sammen med en voksen", "Følget er på plass begge veier hver skoledag"] },
        { value: "nei", label: "Nei", result: "no", text: "Saksbehandleren mener at veien ikke er særlig farlig eller vanskelig for eleven.", set: { winter: false, escort: false },
          reasons: ["Farene på veien er ikke større enn det elever vanligvis møter", "Barnet kan gå trygt utenfor veibanen", "Det finnes en annen vei som er trygg og ikke lengre enn grensen", "Barnet klarer denne veien ut fra alder og modenhet"] },
      ],
    };
  };
  const healthQuestion = (f) => {
    const pro = [], con = [];
    const add = (to, text, ...rules) => to.push({ text, rules });
    add(f.metres >= 1000 ? pro : con, "Skoleveien er " + metres(f.metres) + " hver vei.", "MEASURE", "CHECK");
    if (f.view === "utrygg" || f.view === "skyss") add(pro, "Eleven " + VIEW[f.view] + ".", "HEARD", "BEST");
    if (f.view === "ga") add(con, "Eleven vil helst gå selv.", "HEARD", "BEST");
    add(pro, "Eleven trenger ikke være helt ute av stand til å gå. Det er nok at veien er tyngre enn vanlig på grunn av helsen.", "NEED");
    add(con, "En skade eller diagnose er ikke nok alene. Den må gjøre at eleven trenger skyss.", "NEED");
    if (f.health === "midlertidig") add(pro, "Behovet er midlertidig, og er meldt til og med " + PROTO.day(f.healthEnd) + ". Skade og sykdom som går over, teller også. Datoen sier hvor lenge skyssen skal vare, ikke om eleven har rett til den.", "PASSING");
    return {
      text: "Gjør skaden, sykdommen eller funksjonsevnen at eleven trenger skyss? Les uttalelsen fra helsepersonell først. Systemet vet ikke hva som står i den. Se på hva helsen betyr på skoleveien, ikke på navnet på diagnosen.",
      for: pro, against: con,
      options: [
        { value: "ja", label: "Ja, eleven trenger skyss", result: "yes", text: "Saksbehandleren mener at eleven trenger skyss på grunn av helsen.",
          reasons: ["Barnet kan ikke gå hele skoleveien nå", "Skoleveien tar for mye krefter fra skoledagen", "Skoleveien gir smerter eller fare for ny skade", "Barnet klarer ikke skoleveien alene på en trygg måte"] },
        { value: "nei", label: "Nei, helsen gir ikke behov for skyss", result: "no", text: "Saksbehandleren mener at helsen ikke gjør at eleven trenger skyss.",
          reasons: ["Uttalelsen viser at barnet kan gå skoleveien som vanlig", "Uttalelsen handler om noe annet enn skoleveien", "Behovet er over"] },
      ],
    };
  };

  // ---------- who decides, and for how long ----------
  const bodyOf = (c) => {
    if (yes(c, "distance") || yes(c, "health")) return "Fylkeskommunen";
    if (yes(c, "road")) return "Kommunen";
    if (c.r.road === "no") return c.r.health === "no" || !c.f.road ? "Fylkeskommunen og kommunen" : "Kommunen";
    return "Fylkeskommunen";
  };
  const temporary = (c) => c.f.health === "midlertidig";
  const lastingHealth = (c) => yes(c, "health") && !temporary(c);
  const loseInSecond = (c) => yes(c, "distance") && c.f.grade === 1 && c.f.metres <= OTHER_LIMIT && !lastingHealth(c);
  const periodOf = (c) => {
    if (lastingHealth(c)) return "så lenge barnet trenger det på grunn av helsen";
    if (loseInSecond(c)) return "ut dette skoleåret";
    if (yes(c, "distance")) return "ut 10. trinn, så lenge adressen og skolen er de samme";
    if (yes(c, "health")) return "til og med " + PROTO.day(c.f.healthEnd);
    if (yes(c, "road")) return c.v.winter ? "fra 1. november til 31. mars, så lenge skoleveien er som i dag" : "hele skoleåret, så lenge skoleveien er som i dag";
    return "ut dette skoleåret";
  };
  // Transport for a passing injury answers only part of it when the road may be dangerous too.
  const roadLater = (c) => !yes(c, "distance") && yes(c, "health") && temporary(c) && roadSigns(c.f);

  // ---------- parts of the letters ----------
  const complain = (c) => {
    const b = bodyOf(c), to = b === "Fylkeskommunen og kommunen" ? "kommunen når den gjelder veien, og til fylkeskommunen når den gjelder avstand eller helse" : b.toLowerCase();
    return { head: "Hvis du er uenig", rules: ["KLAGE", "KLAGEINSTANS"],
      text: "Du kan klage. Fristen er tre uker fra du fikk dette brevet. Send klagen til " + to + ". Skriv hva du vil ha endret, og gjerne hvorfor. Vi ser på saken en gang til. Får du ikke fullt medhold, avgjør statsforvalteren klagen. Si fra hvis du vil ha hjelp til å skrive den." };
  };
  const seeCase = (c) => ({ head: "Se papirene i saken", rules: ["TELL", "INNSYN"],
    text: "Du har rett til å se dokumentene i saken, også kartet med målingen. " + (c.f.age >= 15 ? "Barnet ditt er fylt 15 år og får sitt eget eksemplar av brevet. Barnet kan også se dokumentene." : "Det har barnet ditt også. Men barn under 15 år får ikke se det som er taushetsbelagt.") });
  const overruled = (run) => run.steps.filter((s) => s.overridden).map((s) => ({ head: "En saksbehandler endret ett av svarene", rules: s.rules,
    text: "Systemet svarte først " + (s.overridden.from === "yes" ? "ja" : "nei") + " på spørsmålet «" + s.title + "» En saksbehandler endret svaret til " + (s.result === "yes" ? "ja" : "nei") + ". Grunnen er: " + s.overridden.reason + "." }));
  // Only say that the child's best interest was weighed when a person has made a judgement in the case.
  const weighed = (c) => ["yes", "no"].includes(c.r.road) || ["yes", "no"].includes(c.r.health);
  const viewRules = (c) => (weighed(c) ? ["HEARD", "BEST"] : ["HEARD"]);
  const weighedText = (f) => (f.view === "ingen" ? "Hva som er best for barnet, hører med i vurderingen likevel." : "Det hører med i vurderingen, sammen med hva som er best for barnet.");
  const judged = (run, id) => { const a = stepOf(run, id).answer; return a && a.reason ? " Dette veide tyngst: " + a.reason + "." : ""; };
  const distanceText = (c, run) => {
    const f = c.f, base = "Skoleveien er målt til " + metres(f.metres) + ", fra døra hjemme til døra på skolen. " + limitText(f);
    if (stepOf(run, "distance").overridden) return base + " En saksbehandler har sett på målingen og mener at avstanden " + (yes(c, "distance") ? "gir" : "ikke gir") + " rett til skyss.";
    return base + (yes(c, "distance") ? " Det er den, og da har barnet rett til skyss." : " Det er den ikke. Derfor gir ikke avstanden rett til skyss.");
  };
  const roadText = (c, run) => "En saksbehandler har vurdert både veien og barnet. Om veien: " + list(roadFacts(c.f)) + ". " + childFacts(c.f) + " Saksbehandleren mener at " +
    (yes(c, "road") ? (c.v.winter ? "veien er særlig farlig eller vanskelig for barnet om vinteren, men ikke resten av året." : "veien er særlig farlig eller vanskelig for barnet.")
      : c.v.escort ? "veien ikke er særlig farlig når barnet går sammen med en voksen. Kommunen ordner følget." : "faren ikke er så mye større enn vanlig at den gir rett til skyss.") + judged(run, "road");
  const healthText = (c, run) => "En saksbehandler har lest uttalelsen fra helsepersonell og vurdert hva helsen betyr på skoleveien. Saksbehandleren mener at " + (yes(c, "health") ? "barnet trenger skyss." : "helsen ikke gjør at barnet trenger skyss.") + judged(run, "health");
  const HOW = { head: "Slik har vi behandlet saken", rules: ["GDPR", "REASON"], text: "Et datasystem har sammenlignet målingen med grensen i loven og sjekket reglene. Et menneske har sett på saken før brevet ble sendt. Alt som krever skjønn, er avgjort av et menneske." };

  const childYes = (c) => "Du får skyss til og fra skolen" + (c.v.winter && yes(c, "road") ? " om vinteren" : "") + ". " +
    (yes(c, "distance") ? "Det er fordi du har lang skolevei." : yes(c, "health") ? "Det er fordi du trenger det på grunn av helsen din." : yes(c, "road") ? (c.v.winter ? "Da er veien for farlig å gå. Resten av året kan du gå." : "Det er fordi en del av veien er for farlig.") : "En voksen som jobber med skoleskyss, har bestemt det.") +
    " Er det noe du lurer på, eller blir noe på turen skummelt? Si det til en voksen du stoler på.";
  const childNo = (c) => (c.v.escort ? "Du får ikke skyss, men en voksen skal gå sammen med deg på skoleveien. " : "Du får ikke skyss til skolen. ") +
    (yes(c, "distance") || yes(c, "health") || yes(c, "road") ? "En voksen som jobber med skoleskyss, har bestemt det. " : "Veien din er ikke lang nok til at du får skyss på trinnet ditt. ") +
    (c.r.health === "no" ? "En voksen har også lest om helsen din, og mener at du ikke trenger skyss på grunn av den. " : "") +
    (c.r.road === "no" && !c.v.escort ? "En voksen har også sett på om veien er for farlig, og mener at du kan gå den. " : "") +
    (c.f.view === "ingen" ? "Du ville ikke si noe da vi spurte, og det er lov. " : "Vi har lest det du sa. ") + "Er noe på veien skummelt? Si det til en voksen du stoler på. Da kan vi se på det igjen.";

  const grantedLetter = (c, run) => {
    const f = c.f, parts = [], add = (head, text, ...rules) => parts.push({ head, text, rules });
    const none = !yes(c, "distance") && !yes(c, "health") && !yes(c, "road");   // a person said yes although no single ground was met
    const main = yes(c, "distance") ? "DIST" : yes(c, "health") ? "HEALTH" : yes(c, "road") ? "ROAD" : "REASON", WHY = "Derfor får barnet skyss";
    parts.push({ text: "Barnet ditt får gratis skyss til og fra skolen. Det gjelder " + periodOf(c) + "." + (yes(c, "road") && c.v.winter ? " Resten av året får barnet ikke skyss." : "") + " Regelen står i opplæringslova § 4-1.", rules: [main, "TIME"] });
    if (none) add(WHY, (weighed(c) ? "Først så det ut til at ingen av grunnene i loven var oppfylt." : "Systemet fant ingen av grunnene i loven.") + " En saksbehandler har sett på saken og mener at barnet likevel har rett til skyss. Grunnen står lenger ned i brevet.", "DIST", "ROAD", "HEALTH", "REASON");
    if (yes(c, "distance")) add(WHY, distanceText(c, run), "DIST", "MEASURE", "REASON");
    if (c.r.health === "yes" || c.r.health === "no") add(yes(c, "health") && !yes(c, "distance") ? WHY : "Om helsen", healthText(c, run), "HEALTH", "NEED", "REASON");
    if (c.r.road === "yes" || c.r.road === "no") add(yes(c, "road") ? WHY : "Om veien", roadText(c, run), "ROAD", "ROADTEST", "OMBUD", "SEASON");
    if (c.v.healthOpen) add("Vil du at vi også vurderer helsen?", "Avstanden gir skyss uansett, så skyssen trenger ikke vente. " + (f.sfo ? "Skyss til og fra SFO er ikke avgjort ennå. " : "") + "Men helsen kan gi rett til skyss helt hjemmefra, og til og fra SFO. Da trenger vi dette: " + healthMissing(f).join(" ") + " Svar gjerne innen " + dueDay() + ". Trenger du mer tid, si fra.", "HEALTH", "MISSING", "TIME");
    if (c.r.sfo === "yes") add("Skyss til og fra SFO", "Skyssen gjelder også til og fra SFO, men ikke i skoleferiene." + (yes(c, "health") && temporary(c) ? " Skyssen til og fra SFO varer til og med " + PROTO.day(f.healthEnd) + "." : ""), "HEALTH");
    if (c.r.sfo === "no") add("Nei til skyss til og fra SFO", stepOf(run, "sfo").overridden ? "Skyssen gjelder ikke til og fra SFO. Det har en saksbehandler bestemt. Grunnen står lenger ned i brevet." : "Skyssen gjelder ikke til og fra SFO. Loven gir bare rett til det når barnet trenger skyss på grunn av skade, sykdom eller nedsatt funksjonsevne. De dagene barnet ikke er på SFO, gjelder skyssen som vanlig.", "HEALTH");
    if (roadLater(c)) add("Om veien etterpå", "Veien kan være farlig også når barnet er friskt igjen. Det skal kommunen vurdere før skyssen stopper " + PROTO.day(f.healthEnd) + ". Du får et eget svar om veien.", "ROAD", "BODY");
    add("Det barnet ditt har sagt", "Barnet ditt " + VIEW[f.view] + ". " + (f.view === "ga" ? "Barnet kan gå når dere vil. Retten til skyss er der likevel." : weighed(c) ? weighedText(f) : "Det er skrevet inn i saken."), ...viewRules(c));
    add("Hva skjer nå", "Du får et eget brev om når og hvor barnet blir hentet. " + (yes(c, "health") ? "Når helsen er grunnen, starter skyssen vanligvis hjemme." : "Barnet må kanskje gå et stykke til holdeplassen. Det stykket skal være trygt for barnet, og et menneske skal sjekke det.") + " Si fra hvis reisen blir for lang eller utrygg.", "STOP", "SAFE");
    if (loseInSecond(c)) add("Dette bør du vite om neste skoleår", "Når barnet begynner på 2. trinn, blir grensen fire kilometer. Da gir ikke avstanden rett til skyss lenger. Mener du at en del av veien er særlig farlig eller vanskelig, kan du søke kommunen allerede nå.", "DIST", "ROAD", "BODY");
    parts.push(...overruled(run));
    add("Til deg som går på skolen", childYes(c), "HEARD", main);
    parts.push(HOW, complain(c), seeCase(c));
    return { title: "Barnet ditt får skoleskyss", parts };
  };

  const refusedLetter = (c, run) => {
    const f = c.f, parts = [], add = (head, text, ...rules) => parts.push({ head, text, rules });
    parts.push({ rules: ["DIST", "ROAD", "HEALTH"], text: c.v.escort ? "Barnet ditt får ikke skyss, men får gå sammen med en voksen til og fra skolen. Regelen om skyss står i opplæringslova § 4-1. Her kan du lese hvorfor, og hva du kan gjøre hvis du er uenig." : "Barnet ditt får ikke gratis skoleskyss. Vi vet at det kan bety mye for hverdagen deres. Regelen står i opplæringslova § 4-1. Her kan du lese hvorfor, og hva du kan gjøre." });
    add("Avstanden", distanceText(c, run) + (f.grade === 2 && f.metres > FIRST_LIMIT ? " På 1. trinn er grensen to kilometer. Derfor kan et barn ha hatt skyss i fjor og ikke ha rett til det nå, selv om veien er den samme." : ""), "DIST", "MEASURE", "REASON");
    if (c.r.health === "no" || c.r.health === "yes") add("Helsen", healthText(c, run), "HEALTH", "NEED", "REASON");
    if (c.r.road === "no" || c.r.road === "yes") add("Veien", roadText(c, run), "ROAD", "ROADTEST", "OMBUD", "SEASON", "REASON");
    // The road is safe enough only while the escort is there, so the letter must say what happens when it is not.
    if (c.v.escort) add("Hva skjer nå", "Kommunen gir deg beskjed om hvem som går sammen med barnet, og når det starter. Svaret bygger på at følget er på plass begge veier hver skoledag. Er det ikke det, si fra til kommunen med en gang. Da må kommunen se på retten til skyss på nytt.", "ROAD", "SEASON");
    add("Det barnet ditt har sagt", "Barnet ditt " + VIEW[f.view] + ". " + (f.view === "skyss" || f.view === "utrygg" ? (weighed(c) ? weighedText(f) : "Det forstår vi godt.") + " Men loven gir bare rett til skyss når minst én av grunnene i loven er oppfylt." : weighed(c) ? weighedText(f) : "Det er skrevet inn i saken."), ...viewRules(c));
    parts.push(...overruled(run));
    if (f.sfo) add("Skyss til og fra SFO", "Barnet får heller ikke skyss til og fra SFO. Loven gir bare rett til det når barnet trenger skyss på grunn av skade, sykdom eller nedsatt funksjonsevne.", "HEALTH");
    if (c.r.road === "skip" && !yes(c, "distance") && !yes(c, "health")) add("Vet du noe om veien som vi ikke vet?", "Barnet kan ha rett til skyss når en del av veien er særlig farlig eller vanskelig, også når veien er kort. Ingen har meldt om det i denne saken. Dette vet vi: " + list(roadFacts(f)) + ". Stemmer det ikke, eller er noe annet farlig, skriv til kommunen. Da vurderer et menneske veien.", "ROAD", "ROADTEST", "BODY", "CHECK");
    add("Dette kan endre svaret", "Søk på nytt hvis dere flytter, hvis veien blir farligere, eller hvis barnet trenger skyss på grunn av skade eller sykdom. Du trenger ikke vente til neste skoleår.", "DIST", "ROAD", "HEALTH");
    add("Til deg som går på skolen", childNo(c), "HEARD", "DIST");
    parts.push(HOW, complain(c), seeCase(c));
    return { title: c.v.escort ? "Barnet ditt får følge på skoleveien, ikke skyss" : "Barnet ditt får ikke skoleskyss", parts };
  };

  // Asks for everything at once, so that the family does not get one letter for each thing.
  const missingLetter = (c) => {
    const f = c.f, sick = !!f.health && f.health !== "ingen", parts = [];
    const roadCounts = basicsMissing(f).length ? !!f.road : roadSigns(f) && !(f.metres > limitOf(f));   // the same test as the road step
    const need = [].concat(
      basicsMissing(f).map((text) => ({ text, rules: ["DIST", "MISSING"] })),
      healthMissing(f).map((text) => ({ text, rules: ["HEALTH", "NEED", "CHECK"] })),
      c.r.road === "missing" || roadCounts ? roadMissing(f).map((text) => ({ text, rules: ["ROADTEST"] })) : [],
      viewMissing(f).map((text) => ({ text, rules: ["HEARD", "BEST"] })));
    parts.push({ text: "Takk for søknaden om skoleskyss. Vi kan ikke svare ennå, fordi vi mangler noe. Søknaden er ikke avslått.", rules: ["MISSING"] });
    need.forEach((n, i) => parts.push({ head: need.length > 1 ? "Dette trenger vi, " + (i + 1) + " av " + need.length : "Dette trenger vi", text: n.text, rules: n.rules }));
    parts.push({ head: "Frist", text: "Svar innen " + dueDay() + ". Trenger du mer tid, si fra, så får du det. Hører vi ikke fra deg, tar vi kontakt før noen avgjør saken.", rules: ["MISSING", "TIME"] });
    if (sick) parts.push({ head: "Trenger barnet skyss med en gang?", text: "Si fra i dag. Da ser et menneske på om barnet kan få skyss mens vi venter på papirene.", rules: ["BEST", "TIME"] });
    parts.push({ head: "Trenger du hjelp?", text: "Spør oss. Vi kan forklare hva barnet kan ha rett til, og hjelpe deg med å svare.", rules: ["MISSING"] });
    return { title: "Vi trenger litt mer før vi kan svare", parts };
  };

  const SERVICE = PROTO.add({
    slug: "skoleskyss",
    /* what a letter to the citizen calls the thing a person must judge; a step not named here is never told */
    asks: {"health": "hva helsen betyr for barnet på skoleveien", "road": "skoleveien til barnet"}, moreNote: { text: "Trenger barnet skyss mens dere venter, si fra til skolen i dag.", rules: [] },
    title: "Skoleskyss", level: "Fylkeskommune og kommune", body: "fylkeskommunen eller kommunen",
    lead: "Foreldre søker om gratis skyss for en elev i grunnskolen. Systemet sjekker avstanden, og et menneske vurderer om veien er særlig farlig for akkurat dette barnet.",
    auto: { allowed: false, rules: ["GDPR", "HJEMMEL", "SFOAUTO", "NYFVL"],
      text: "Vi har ikke funnet en regel som lar systemet avgjøre skoleskyss alene. Departementet kan gi en slik forskrift. Det har åpnet for automatiske svar når betalingen for SFO skal settes ned, men ikke for skyss. Derfor ser et menneske på hvert brev her, også når svaret er ja. Bergen kommune bruker en annen vei: Der svarer en robot når familien samtykker. Skal klare ja gå ut uten samtykke, bør skyss få en egen regel i forskriften, med rett til å få et menneske til å se på saken." },
    rules: {
      DIST: { kind: "lov", title: "Lang skolevei", says: "Elever på 1. trinn har rett til skyss når de bor mer enn to kilometer fra skolen. Fra 2. til 10. trinn er grensen fire kilometer. Nøyaktig på grensen gir ikke rett.", quote: "Elevar på 1. trinn har rett til gratis skyss dersom dei bur meir enn to kilometer frå skolen. Elevar på 2. til 10. trinn har rett til gratis skyss dersom dei bur meir enn fire kilometer frå skolen.", ref: "opplæringslova § 4-1 første ledd", url: "https://lovdata.no/lov/2023-06-09-30/§4-1" },
      MEASURE: { kind: "praksis", title: "Slik måles veien", says: "Veien måles fra dør til dør, etter den korteste veien det går an å bruke. Har skolen flere dører eleven kan bruke, gjelder den som er lengst unna.", quote: "Skoleveien skal måles fra inngangsdøren der eleven bor til inngangsdøren på skolen etter korteste farbare vei. Dersom det er flere inngangsdører eleven kan bruke på skolen, skal det måles til døren lengst unna, uavhengig av om eleven faktisk bruker denne døren.", ref: "Udir, rundskriv om skyss, punkt 2.1", url: "https://www.udir.no/regelverk-og-tilsyn/skole-og-opplaring/rundskriv-skyss/eleven-rett/" },
      ROAD: { kind: "lov", title: "Særlig farlig eller vanskelig vei", says: "En elev i grunnskolen har rett til skyss når en del av veien er særlig farlig eller vanskelig. Det gjelder uansett hvor lang veien er.", quote: "Elevar har rett til gratis skyss dersom ein del av vegen er særleg farleg eller vanskeleg.", ref: "opplæringslova § 4-1 andre ledd", url: "https://lovdata.no/lov/2023-06-09-30/§4-1" },
      ROADTEST: { kind: "praksis", title: "Både veien og barnet skal vurderes", says: "Saksbehandleren ser på veien: fart, trafikk, fortau, bredde, sikt, lys og kryss. Så på barnet: alder, utvikling, syn og hørsel. Begge deler må være med.", quote: "må det gjøres både en objektiv og en subjektiv vurdering. […] Momenter som kan være aktuelle i den objektive vurderingen er blant annet fartsgrense, trafikktetthet, tilrettelegging for fotgjengere, bredde på veien, sikt, gangfelt, belysning og veikryss. […] Barnets alder, utvikling, syn og hørsel er eksempler på momenter som kan være sentrale i den subjektive vurderingen.", ref: "Udir, rundskriv om skyss, punkt 2.2", url: "https://www.udir.no/regelverk-og-tilsyn/skole-og-opplaring/rundskriv-skyss/eleven-rett/" },
      OMBUD: { kind: "praksis", title: "Hvor farlig må veien være?", says: "Faren må være en del større enn det elever vanligvis møter. Kravet er forholdsvis høyt, men ikke svært høyt. Uttalelsen gjelder den gamle opplæringslova, som også brukte ordene «særleg farleg».", quote: "det gjelder en forholdsvis høy terskel for å anse en skolevei som «særleg farleg» for en bestemt elev. Eleven må ut fra sine forutsetninger utsettes for en fare som er en del større enn det elever vanligvis utsettes for når de ferdes til og fra skolen.", ref: "Sivilombudet, sak 2021/3315", url: "https://www.sivilombudet.no/uttalelser/skoleskyss-ved-saerlig-farlig-skolevei/" },
      SEASON: { kind: "praksis", title: "Bare en del av året, eller et annet tiltak", says: "Veien kan være særlig farlig bare en del av året. Kommunen kan også ta bort faren på en annen måte, for eksempel med reisefølge.", quote: "Dette kan innebære at en elev får en særlig farlig eller vanskelig skolevei deler av året. […] Kommunen kan også velge å sette inn andre tiltak, for eksempel reisefølge, som gjør at veien ikke vil være særlig farlig eller vanskelig.", ref: "Udir, rundskriv om skyss, punkt 2.2.2", url: "https://www.udir.no/regelverk-og-tilsyn/skole-og-opplaring/rundskriv-skyss/eleven-rett/" },
      HEALTH: { kind: "lov", title: "Skade, sykdom eller nedsatt funksjonsevne", says: "Trenger eleven skyss på grunn av helsen, gjelder retten uansett avstand. Bare denne grunnen gir også skyss til og fra SFO, men ikke i skoleferiene.", quote: "Elevar som treng skyss på grunn av nedsett funksjonsevne, skade eller sjukdom, har rett til gratis skyss til og frå skolen og skolefritidsordninga. Retten til skyss til og frå skolefritidsordninga gjeld ikkje i skoleferiane.", ref: "opplæringslova § 4-1 fjerde ledd", url: "https://lovdata.no/lov/2023-06-09-30/§4-1" },
      PASSING: { kind: "praksis", title: "Skade og sykdom som går over, teller også", says: "Eleven kan ha rett til skyss for en periode. Hvor lenge behovet varer, sier hvor lenge skyssen skal vare.", quote: "Skade eller sykdom sikter i denne sammenhengen til forbigående fysiske eller psykiske tilstander.", ref: "Udir, rundskriv om skyss, punkt 2.4.2", url: "https://www.udir.no/regelverk-og-tilsyn/skole-og-opplaring/rundskriv-skyss/eleven-rett/" },
      NEED: { kind: "praksis", title: "Behovet teller, ikke diagnosen", says: "Spørsmålet er om skoleveien er tyngre enn vanlig på grunn av helsen. Eleven trenger ikke være helt ute av stand til å gå.", quote: "Eleven trenger ikke å være helt ute av stand til å gå til skolen. Vurderingen er om funksjonsnedsettelsen, skaden eller sykdommen representerer en byrde utover det vanlige på skoleveien.", ref: "Udir, rundskriv om skyss, punkt 2.4.3", url: "https://www.udir.no/regelverk-og-tilsyn/skole-og-opplaring/rundskriv-skyss/eleven-rett/" },
      BODY: { kind: "lov", title: "Hvem som avgjør", says: "Fylkeskommunen har ansvaret når grunnen er avstand eller helse. Kommunen har ansvaret når grunnen er at veien er særlig farlig eller vanskelig.", quote: "Fylkeskommunen skal oppfylle retten til skyss for elevar i grunnskolen […] Det er likevel kommunen som skal oppfylle retten til skyss for grunnskoleelevar som har særleg farleg eller vanskeleg skoleveg.", ref: "opplæringslova § 28-7 første ledd", url: "https://lovdata.no/lov/2023-06-09-30/§28-7" },
      HEARD: { kind: "lov", title: "Barnet skal få si sin mening", says: "Barnet skal få si hva det mener før noen avgjør saken. Meningen teller mer jo eldre og mer modent barnet er. Opplæringslova § 10-2 gir eleven samme rett.", quote: "Det skal påse at mindreårige parter har fått mulighet til å gi uttrykk for sitt syn, i den grad de er i stand til å danne seg egne synspunkter på det saken gjelder. De mindreåriges syn skal tillegges vekt i samsvar med deres alder og modenhet.", ref: "forvaltningsloven § 17 første ledd", url: "https://lovdata.no/lov/1967-02-10/§17" },
      BEST: { kind: "lov", title: "Det beste for eleven", says: "Hva som er best for eleven, skal være et viktig hensyn i alle avgjørelser om eleven.", quote: "skal kva som er best for eleven, vere eit grunnleggjande omsyn", ref: "opplæringslova § 10-1", url: "https://lovdata.no/lov/2023-06-09-30/§10-1" },
      SAFE: { kind: "lov", title: "Reisen må være forsvarlig", says: "Den daglige reisen må være forsvarlig for eleven. Alder, funksjonsevne og hvor lang og farlig veien er, teller mest. Er det tvil, bestemmer foreldrene. Er daglig reise ikke forsvarlig, har eleven rett til et sted å bo.", quote: "Elevar har berre rett til skyss etter § 4-1 dersom dagleg skyss er forsvarleg. […] skal det særleg leggjast vekt på alderen og funksjonsevna til eleven og kor lang og farleg skolevegen er. […] Er fylkeskommunen i tvil om dagleg skyss er forsvarleg, avgjer foreldra om eleven likevel skal skyssast. […] Elevar som ikkje har rett til skyss fordi dagleg skyss ikkje er forsvarleg, har rett til losji.", ref: "opplæringslova § 4-3", url: "https://lovdata.no/lov/2023-06-09-30/§4-3" },
      STOP: { kind: "praksis", title: "Veien til holdeplassen", says: "Eleven kan måtte gå et rimelig stykke til et sted der flere blir hentet. Den veien må også være trygg. Er helsen grunnen, starter skyssen vanligvis hjemme.", quote: "Den som er ansvarlig for skyssen må sørge for at veien til oppsamlingsplassen er forsvarlig. […] Elever som får skyss på grunn av nedsatt funksjonsevne, skade eller sykdom vil normalt ha krav på skyss fra selve hjemmet.", ref: "Udir, rundskriv om skyss, punkt 3.1", url: "https://www.udir.no/regelverk-og-tilsyn/skole-og-opplaring/rundskriv-skyss/startpunkt-bosted/" },
      MISSING: { kind: "lov", title: "Når noe mangler", says: "Mangler søknaden noe, skal familien få vite det. De bør få en frist og hjelp til å rette det.", quote: "skal organet om nødvendig gi beskjed om dette. Organet bør samtidig gi frist til å rette opp mangelen og eventuelt gi veiledning om hvordan dette kan gjøres.", ref: "forvaltningsloven § 11 fjerde ledd", url: "https://lovdata.no/lov/1967-02-10/§11" },
      REASON: { kind: "lov", title: "Grunnene skal stå i brevet", says: "Brevet skal vise til reglene og nevne de fakta svaret bygger på.", quote: "I begrunnelsen skal vises til de regler vedtaket bygger på […] I begrunnelsen skal dessuten nevnes de faktiske forhold som vedtaket bygger på.", ref: "forvaltningsloven § 25", url: "https://lovdata.no/lov/1967-02-10/§25" },
      TELL: { kind: "lov", title: "Hvem som får brevet", says: "Foreldrene får brevet. Er eleven over 15 år, skal eleven også ha det. Brevet skal si hvordan man klager, og at man kan se dokumentene.", quote: "Dersom en mindreårig over 15 år er part i saken og blir representert av verge, skal organet også underrette den mindreårige selv. […] I underretningen skal videre gis opplysning om klageadgang, klagefrist, klageinstans og den nærmere fremgangsmåte ved klage", ref: "forvaltningsloven § 27", url: "https://lovdata.no/lov/1967-02-10/§27" },
      INNSYN: { kind: "lov", title: "Rett til å se saken", says: "Den saken gjelder, kan se dokumentene. Det gjelder også barnet. Barn under 15 år får ikke se det som er taushetsbelagt.", quote: "En part har rett til å gjøre seg kjent med sakens dokumenter […] En mindreårig under 15 år skal ikke gjøres kjent med opplysninger som er underlagt lovbestemt taushetsplikt.", ref: "forvaltningsloven § 18", url: "https://lovdata.no/lov/1967-02-10/§18" },
      KLAGE: { kind: "lov", title: "Frist og adresse for klagen", says: "Fristen for å klage er tre uker fra brevet kom fram. Klagen sendes til den som har avgjort saken, og den skal si hva du vil ha endret.", quote: "Fristen for å klage er 3 uker fra det tidspunkt underretning om vedtaket er kommet frem til vedkommende part. […] fremsettes for det forvaltningsorgan som har truffet vedtaket […] nevne den endring som ønskes i det vedtak det klages over", ref: "forvaltningsloven §§ 29 og 32", url: "https://lovdata.no/lov/1967-02-10/§29" },
      KLAGEINSTANS: { kind: "praksis", title: "Hvem som avgjør klagen", says: "Loven sier at departementet avgjør klager på skoleskyss (opplæringslova § 29-1). Departementet har gitt oppgaven til statsforvalteren.", quote: "I de aller fleste tilfellene er det departementet, delegert til statsforvalteren, som er klageinstans for enkeltvedtak etter opplæringsloven eller privatskoleloven.", ref: "Udir, om klage", url: "https://www.udir.no/regelverk-og-tilsyn/skole-og-opplaring/forvaltningsloven/klage/" },
      CHECK: { kind: "valg", title: "Systemet sier fra når noe bør sjekkes", says: "Ser systemet tegn til en farlig vei, ber det et menneske vurdere veien, også når foreldrene ikke har nevnt den. Tegnene er fartsgrense over 50 km/t, 1 000 kjøretøy i døgnet eller mer, en strekning uten fortau eller lys, at fart eller trafikk er ukjent, at eleven trenger ekstra hjelp i trafikken, eller at eleven selv er utrygg. Passer ikke alder og trinn sammen, spør systemet. Tegnene avgjør aldri svaret. Vi har også valgt når alder og avstand vises som et punkt for eller mot: til og med 4. trinn og fra 8. trinn, og 1 000 meter når spørsmålet er helse. Det er også vårt valg å be om en uttalelse fra helsepersonell. Loven sier ikke hvordan behovet skal vises." },
      TIME: { kind: "valg", title: "Frister og hvor lenge svaret gjelder", says: "Familien får to uker til å sende det som mangler, og kan få mer tid. Et menneske kan gi skyss mens de venter. Vinteren regnes fra 1. november til 31. mars. Et ja etter avstand gjelder til trinn, adresse eller skole gir et nytt svar, uten ny søknad hvert år. Vi har ikke funnet disse grensene i loven." },
      GDPR: { kind: "lov", title: "Avgjørelser uten et menneske", says: "Alle har som hovedregel rett til å slippe viktige avgjørelser som bare en maskin har tatt. Unntak krever en regel i loven, en avtale eller et tydelig samtykke.", quote: "Den registrerte skal ha rett til ikke å være gjenstand for en avgjørelse som utelukkende er basert på automatisert behandling, herunder profilering, som har rettsvirkning for eller på tilsvarende måte i betydelig grad påvirker vedkommende.", ref: "personvernforordningen artikkel 22 nr. 1, som gjelder som norsk lov", url: "https://lovdata.no/lov/2018-06-15-38/gdpr/a22" },
      HJEMMEL: { kind: "lov", title: "Departementet kan gi regler om dette", says: "Departementet kan gi forskrift om automatiske avgjørelser etter opplæringslova.", quote: "Departementet kan gi forskrift om behandlinga av personopplysningar, mellom anna om […] bruk av automatiserte avgjerder", ref: "opplæringslova § 25-1 sjette ledd", url: "https://lovdata.no/lov/2023-06-09-30/§25-1" },
      SFOAUTO: { kind: "forskrift", title: "SFO har fått en slik regel, skyss har ikke", says: "Kommunen kan sette ned betalingen for SFO automatisk, når svaret ikke krever skjønn eller er utvilsomt. Vi har ikke funnet en slik regel for skyss i forskriften.", quote: "Kommunen kan gjere vedtak om å redusere foreldrebetalinga ved automatisert saksbehandling. Avgjerda kan ikkje bygge på skjønnsmessige vilkår, med mindre avgjerda er utvilsam.", ref: "opplæringsforskrifta § 2-5 fjerde ledd", url: "https://lovdata.no/forskrift/2024-06-03-900/§2-5" },
      NYFVL: { kind: "lov", title: "Ny forvaltningslov, vedtatt, men ikke i kraft", says: "Den nye loven lar det offentlige automatisere saksbehandling. Gjelder det en avgjørelse etter personvernforordningen artikkel 22, trengs det likevel en egen regel. Loven er ikke i kraft 28. desember 2026.", quote: "Et forvaltningsorgan kan automatisere saksbehandlingen, herunder treffe avgjørelser automatisert, såfremt kravene som ellers stilles til saksbehandlingen, oppfylles. […] Forvaltningsorganet kan ikke uten særlig hjemmel treffe automatiserte avgjørelser som er omfattet av personvernforordningen artikkel 22.", ref: "ny forvaltningslov § 11 (LOV-2025-06-20-81)", url: "https://lovdata.no/lov/2025-06-20-81/§11" },
    },
    fields: [
      { id: "grade", label: "Trinn", type: "tall", unit: "trinn", from: "Skolens elevregister", min: 1, max: 10 },
      { id: "age", label: "Alder", type: "tall", unit: "år", from: "Folkeregisteret", min: 5, max: 17 },
      { id: "metres", label: "Skolevei fra dør til dør", type: "tall", unit: "meter", from: "Måling i kart, til døra lengst unna", min: 0, max: 60000 },
      { id: "sfo", label: "Søker også om skyss til og fra SFO", type: "janei", from: "Søknaden" },
      { id: "road", label: "Foreldrene mener veien er særlig farlig eller vanskelig", type: "janei", from: "Søknaden" },
      { id: "speed", label: "Høyeste fartsgrense der eleven går", type: "tall", unit: "km/t", from: "Nasjonal vegdatabank, eller den som eier veien", min: 0, max: 110 },
      { id: "traffic", label: "Kjøretøy i døgnet", type: "tall", unit: "kjøretøy", from: "Nasjonal vegdatabank, eller den som eier veien", min: 0, max: 100000 },
      { id: "sidewalk", label: "Fortau eller gangvei hele veien", type: "janei", from: "Den som eier veien" },
      { id: "light", label: "Lys langs hele veien", type: "janei", from: "Den som eier veien" },
      { id: "childTraffic", label: "Hvordan eleven klarer seg i trafikken", type: "valg", from: "Foreldrene eller læreren", options: [["som", "Som andre på samme alder"], ["mer", "Trenger mer hjelp enn andre"], ["ukjent", "Ikke beskrevet"]] },
      { id: "health", label: "Skade, sykdom eller nedsatt funksjonsevne", type: "valg", from: "Søknaden", options: [["ingen", "Ikke nevnt i søknaden"], ["midlertidig", "Ja, for en periode"], ["varig", "Ja, varig"]] },
      { id: "healthDoc", label: "Uttalelse om hva helsen betyr på skoleveien", type: "janei", from: "Lege eller annet helsepersonell" },
      { id: "healthEnd", label: "Siste dag eleven trenger skyss på grunn av helsen", type: "dato", from: "Lege eller annet helsepersonell" },
      { id: "view", label: "Hva eleven selv sier", type: "valg", from: "Eleven, spurt av foreldrene eller læreren", options: [["utrygg", "Veien er skummel eller vanskelig"], ["skyss", "Vil gjerne ha skyss"], ["ga", "Vil helst gå selv"], ["ingen", "Ble spurt, men ville ikke svare"], ["ikke", "Er ikke spurt ennå"]] },
    ],
    steps: [
      { id: "basics", title: "Har vi trinn, alder og avstand?", rules: ["DIST", "MISSING", "CHECK"], fixed: true,
        run: (c) => { const m = basicsMissing(c.f); return m.length ? { result: "missing", text: "Noe mangler eller stemmer ikke. " + m.join(" ") } : { result: "info", text: "Eleven går på " + c.f.grade + ". trinn og er " + c.f.age + " år. Skoleveien er " + metres(c.f.metres) + "." }; } },
      { id: "heard", title: "Har eleven fått si sin mening?", rules: ["HEARD", "BEST"], fixed: true,
        run: (c) => (VIEW[c.f.view] ? { result: "info", text: "Ja. Eleven " + VIEW[c.f.view] + "." } : { result: "missing", text: "Eleven er ikke spurt ennå. Saken stopper her til eleven har fått si sin mening." }) },
      { id: "distance", title: "Er skoleveien lengre enn grensen?", rules: ["DIST", "MEASURE"], fixed: true, goOn: true,
        run: (c) => { const f = c.f, limit = limitOf(f), far = f.metres > limit, gap = limit - f.metres;
          return { result: far ? "yes" : "no", set: { limit, far },
            text: "Skoleveien er " + metres(f.metres) + ". Grensen for " + f.grade + ". trinn er " + metres(limit) + ". " + (far ? "Avstanden gir rett til skyss." : "Avstanden gir ikke rett til skyss. Vi ser etter andre grunner.") + (!far && gap <= 100 ? " Det er lite om å gjøre. Sjekk på kartet at målingen går til riktig dør." : ""),
            calc: [metres(f.metres) + (far ? " er mer enn " : " er ikke mer enn ") + metres(limit), "1. trinn: mer enn " + metres(FIRST_LIMIT) + ". 2. til 10. trinn: mer enn " + metres(OTHER_LIMIT) + "."] }; } },
      { id: "health", title: "Trenger eleven skyss på grunn av helsen?", rules: ["HEALTH", "NEED", "PASSING"], goOn: true,
        when: (c) => !!c.f.health && c.f.health !== "ingen", skipText: "Søknaden nevner ikke skade, sykdom eller nedsatt funksjonsevne.",
        run: (c) => { const m = healthMissing(c.f);
          if (m.length && yes(c, "distance")) return { result: "info", text: "Papirer om helsen mangler. Avstanden gir skyss uansett, så skyssen trenger ikke vente. Et menneske vurderer helsen når papirene kommer.", set: { healthOpen: true }, rules: ["HEALTH", "MISSING"] };
          if (m.length) return { result: "missing", text: "Noe mangler. " + m.join(" "), rules: ["HEALTH", "NEED", "MISSING", "CHECK"] };
          return { result: "ask", text: "Et menneske må vurdere hva helsen betyr på skoleveien.", question: healthQuestion(c.f) }; } },
      { id: "road", title: "Er veien særlig farlig eller vanskelig for denne eleven?", rules: ["ROAD", "ROADTEST", "OMBUD", "SEASON", "CHECK"], goOn: true,
        when: (c) => !yes(c, "distance") && !yes(c, "health") && roadSigns(c.f), skipText: "Ikke vurdert. Enten har eleven alt rett til skyss, eller så er veien ikke meldt som farlig og har ingen av tegnene systemet ser etter.",
        run: (c) => { const m = roadMissing(c.f);
          if (m.length) return { result: "missing", text: "Noe mangler. " + m[0], rules: ["ROADTEST", "MISSING"] };
          return { result: "ask", text: (c.f.road ? "Foreldrene mener at veien er farlig." : "Foreldrene har ikke meldt at veien er farlig, men systemet ser noe som bør vurderes.") + " Et menneske må se på både veien og eleven.", calc: roadFacts(c.f).map(cap), question: roadQuestion(c.f) }; } },
      { id: "body", title: "Hvem avgjør saken?", rules: ["BODY"], fixed: true,
        run: (c) => { const b = bodyOf(c); return { result: "info", set: { decider: b }, text: b === "Kommunen" ? "Kommunen, fordi det er veien som er spørsmålet." : b === "Fylkeskommunen" ? "Fylkeskommunen, fordi det gjelder avstand eller helse." : "Fylkeskommunen svarer for avstand og helse. Kommunen svarer for veien." }; } },
      // "info", not "yes": this only sums up the steps above, so a person overrules the step that is wrong, not the sum.
      { id: "ground", title: "Er det minst én grunn som gir rett til skyss?", rules: ["DIST", "ROAD", "HEALTH"], fixed: true,
        run: (c) => { const g = [["distance", "lang skolevei"], ["health", "helsen"], ["road", "særlig farlig eller vanskelig vei"]].filter((x) => yes(c, x[0])).map((x) => x[1]);
          return g.length ? { result: "info", text: "Ja: " + list(g) + "." } : { result: "no", text: "Nei, ikke etter det vi vet. Et menneske må lese saken før et avslag blir sendt." }; } },
      { id: "sfo", title: "Gjelder skyssen også til og fra SFO?", rules: ["HEALTH"], fixed: true, goOn: true, when: (c) => !!c.f.sfo, skipText: "Det er ikke søkt om skyss til og fra SFO.",
        run: (c) => (yes(c, "health") ? { result: "yes", text: "Ja. Eleven får skyss på grunn av helsen, og da er SFO med. Det gjelder ikke i skoleferiene." }
          : c.v.healthOpen ? { result: "info", text: "Det blir avgjort når papirene om helsen kommer." } : { result: "no", text: "Nei. Bare elever som får skyss på grunn av helsen, har rett til skyss til og fra SFO." }) },
      { id: "ride", title: "Er selve reisen trygg?", rules: ["SAFE", "STOP"],
        run: (c) => ({ result: "info", text: "Det kan ingen svare på før ruten er lagt. Da må et menneske se på reisetiden og veien til holdeplassen for en elev på " + c.f.age + " år." }) },
      { id: "period", title: "Hvor lenge gjelder svaret?", rules: ["TIME", "DIST"],
        run: (c) => ({ result: "info", set: { endsInSecond: loseInSecond(c) }, text: "Skyssen gjelder " + periodOf(c) + "." + (loseInSecond(c) ? " På 2. trinn er grensen fire kilometer. Familien får vite det nå, ikke i august." : "") }) },
      { id: "tell", title: "Hvem skal ha brevet?", rules: ["TELL"], fixed: true,
        run: (c) => ({ result: "info", set: { pupilToo: c.f.age >= 15 }, text: c.f.age >= 15 ? "Foreldrene og eleven, fordi eleven er fylt 15 år." : "Foreldrene. En egen del av brevet er skrevet til eleven." }) },
      { id: "auto", title: "Kan systemet sende brevet alene?", rules: ["GDPR", "HJEMMEL", "SFOAUTO", "NYFVL"], fixed: true,
        run: () => ({ result: "info", text: "Nei. Vi har ikke funnet en regel som åpner for det når det gjelder skoleskyss. Et menneske ser på saken før brevet går ut." }) },
    ],
    outcome: (c, run) => {
      const f = c.f;
      if (run.status === "missing") return { title: "Vi trenger mer før vi kan svare", lines: [{ label: "Frist for å svare", value: dueDay(), rules: ["MISSING", "TIME"] }] };
      const lines = [{ label: "Skolevei", value: metres(f.metres), rules: ["MEASURE"] }, { label: "Grense for trinnet", value: metres(limitOf(f)), rules: ["DIST"] }];
      if (run.status === "ask") return { title: "Et menneske må vurdere saken", lines };
      lines.push({ label: "Avgjøres av", value: bodyOf(c), rules: ["BODY"] });
      if (run.status === "refused") return { title: c.v.escort ? "Eleven får følge, ikke skyss" : "Eleven får ikke skoleskyss", lines };
      lines.push({ label: "Gjelder", value: periodOf(c), rules: ["TIME"] });
      if (f.sfo) lines.push({ label: "Til og fra SFO", value: c.r.sfo === "yes" ? "Ja" : c.r.sfo === "no" ? "Nei" : "Avgjøres senere", rules: ["HEALTH"] });
      return { title: "Eleven får gratis skoleskyss", lines, partial: c.r.sfo === "no" || !!c.v.healthOpen || (yes(c, "road") && !!c.v.winter) || roadLater(c) };
    },
    letter: (c, run) => (run.status === "granted" ? grantedLetter : run.status === "refused" ? refusedLetter : missingLetter)(c, run),
    cases: [
      { id: "a", title: "Lang vei på 1. trinn", story: "En seksåring har 2 640 meter til skolen. Det er over grensen for 1. trinn, og ingen må bruke skjønn.",
        facts: { grade: 1, age: 6, metres: 2640, sfo: false, road: false, speed: 40, traffic: 700, sidewalk: true, light: true, childTraffic: "som", health: "ingen", healthDoc: false, healthEnd: null, view: "skyss" } },
      { id: "b", title: "Er veien for farlig?", story: "En åtteåring har 2 900 meter til skolen, og det er for kort til å gi skyss. Men en del av veien mangler fortau og lys, og fartsgrensen er 70.",
        facts: { grade: 3, age: 8, metres: 2900, sfo: false, road: true, speed: 70, traffic: 1100, sidewalk: false, light: false, childTraffic: "som", health: "ingen", healthDoc: false, healthEnd: null, view: "utrygg" } },
      { id: "c", title: "Brukket bein, men papirene mangler", story: "En tiåring har brukket beinet og har 1 700 meter til skolen. Uttalelsen fra legen mangler, og ingen har spurt eleven.",
        facts: { grade: 5, age: 10, metres: 1700, sfo: false, road: false, speed: 40, traffic: 900, sidewalk: true, light: true, childTraffic: "som", health: "midlertidig", healthDoc: false, healthEnd: "2027-02-12", view: "ikke" } },
      { id: "d", title: "Hadde skyss i fjor, ikke i år", story: "En sjuåring har 3 100 meter til skolen. På 1. trinn ga det skyss, men på 2. trinn er grensen fire kilometer.",
        facts: { grade: 2, age: 7, metres: 3100, sfo: false, road: false, speed: 40, traffic: 600, sidewalk: true, light: true, childTraffic: "som", health: "ingen", healthDoc: false, healthEnd: null, view: "skyss" } },
    ],
    about: {
      figures: [
        { value: "131 489", label: "elever i grunnskolen fikk skoleskyss i 2025. Det er 21,1 prosent av elevene.", source: "Statistisk sentralbyrå, tabell 11970", url: "https://www.ssb.no/statbank/table/11970" },
        { value: "71 prosent", label: "av kostnadene til skoleskyss i Indre Østfold i mars 2024 kom fra kommunens egne vedtak. De gjaldt rundt 30 prosent av elevene med skyss.", source: "Norconsult for Indre Østfold kommune, januar 2025", url: "https://www.io.kommune.no/_f/p1/i7ec8aab7-a66b-4534-b2b9-69e49376250a/utredning-om-skoleskyss-indre-ostfold-kommune-januar-2025.pdf" },
      ],
      analysis: [
        { text: "Et barn med mellom to og fire kilometer til skolen mister retten etter avstand når det begynner på 2. trinn. Det kan systemet se lenge før. Da kan familien få vite det tidlig, og kommunen kan se på veiene samlet før sommeren.", rules: ["DIST", "ROAD"] },
        { text: "Barnets egne ord kan få noe til å skje. Her er det nok at barnet sier at veien er skummel. Da må et menneske se på den, også når foreldrene ikke har nevnt det.", rules: ["HEARD", "CHECK"] },
        { text: "Familien må i dag vite om kommunen eller fylkeskommunen har ansvaret. Én felles søknad kan sorteres etter grunnen, slik at familien slipper å velge.", rules: ["BODY"] },
        { text: "Når systemet måler, kan mennesker bruke tiden på å se på veien, snakke med barnet og finne en trygg løsning. Familien må kunne sjekke målingen, for noen få meter kan avgjøre både retten og hvem som har ansvaret.", rules: ["MEASURE", "BODY"] },
      ],
      alternatives: [
        { title: "Regler: ta skyss inn i forskriften", for: "Klare ja etter avstand kan gå ut med en gang. Forskriften åpner alt for automatiske svar om lavere betaling i SFO, så det finnes et mønster å følge.", against: "Departementet må lage regelen. Den må gi familien rett til å få et menneske til å se på saken, og personvernet til barna må vurderes nøye." },
        { title: "Tjenesten: la familien velge", for: "Familien kan samtykke til at systemet svarer, slik Bergen kommune gjør. Det krever ingen ny forskrift hvis samtykket holder.", against: "Samtykket må være fritt. Den som sier nei, må få like god hjelp. Det er foreldrene som samtykker, men avgjørelsen gjelder barnet." },
        { title: "Veien: gjør skoleveien trygg", for: "Vedtakene viser hvor barn ikke kan gå trygt. Fortau, lys eller lavere fart der kan hjelpe flere, og barna kan gå selv.", against: "Det tar tid og koster penger. Barna trenger skyss til veien er trygg." },
      ],
      unsure: [
        "Holder samtykke etter personvernforordningen artikkel 22 når foreldrene samtykker og avgjørelsen gjelder et barn?",
        "Gjelder artikkel 22 også et automatisk ja, når familien får alt den har søkt om?",
        "Kan familien få ett samlet avslag når fylkeskommunen har ansvaret for avstand og helse, og kommunen for veien?",
        "Er det nok at foreldrene spør barnet, eller må noen andre gjøre det når saken er vanskelig?",
        "Forvaltningsloven sier «over 15 år», og opplæringslova § 24-5 sier «fylt 15 år». Er det riktig å sende eleven eget brev fra dagen hen fyller 15?",
        "Kan familien få ja til skyss før noen har vurdert om reisen er forsvarlig etter § 4-3?",
      ],
      left_out: ["Elever med to hjem, elever på en annen skole enn nærskolen, og privatskoler.", "Videregående skole og voksne, som har andre grenser.", "Båt, reisefølge som egen rett, losji, og betaling når foreldrene kjører selv.", "Reisetid, ruter og drosjer.", "Hva som skjer når noen vil ta bort en skyss eleven alt har fått."],
      solutions: [
        { title: "Bergen kommune: robot for søknader", text: "Når familien samtykker, leser en robot adresse, trinn og skole. Er svaret ja, kommer vedtaket i løpet av noen timer. Alt som må vurderes, går til en saksbehandler.", url: "https://www.bergen.kommune.no/innbyggerhjelpen/barnehage-og-skole/grunnskole/skoleskyss/skoleskyss" },
        { title: "AtB i Trøndelag: CERT", text: "Skolene søker om skyss i systemet. En søknad om midlertidig skyss med legeattest, for eksempel ved beinbrudd, blir godkjent automatisk og sendt til den som kjører.", url: "https://www.atb.no/getfile.php/13124491-1774519996/Rutetabeller/25-26_bat/S%C3%B8knadsgrunner%20og%20hjelpemidler%20i%20CERT%20-%20til%20atb.no.pdf" },
      ],
    },
  });
  if (typeof module === "object") module.exports = { SERVICE, answer: (kind, given) => PROTO.answer(SERVICE, given) };
})();
