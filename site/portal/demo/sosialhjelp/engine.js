/* Økonomisk sosialhjelp. The law demands an individual judgement (sosialtjenesteloven §§ 18 and 19), so this service never finishes alone:
   it finds emergencies first, gathers, works out a starting point and prepares the letter. People decide. */
(function () {
  const PROTO = typeof module === "object" ? require("../saksbehandling/engine.js") : window.PROTO;
  const kr = PROTO.kr;
  const n = (x) => (typeof x === "number" && isFinite(x) && x > 0 ? x : 0);   // empty or odd numbers count as 0 in sums
  const empty = (x) => typeof x !== "number" || !isFinite(x);

  /* ---- State guiding rates for 2026 (nav.no). Per month. The cases are from December 2026; rule R12 states the rates for 2027. ---- */
  const RATE = { single: 8300, couple: 13800, shared: 6950, k05: 4050, k610: 4150, k1117: 5400 };
  /* ---- Our own choices, all named in rule V1 ---- */
  const SMALL_SAVINGS = 1000, MORE = 1500, PER_CHILD = 1000, DAYS_TO_ANSWER = 14;

  const adults = (f) => RATE[f.household] || RATE.single;
  const kids = (f) => n(f.kids05) + n(f.kids610) + n(f.kids1117);
  const rates = (f) => adults(f) + n(f.kids05) * RATE.k05 + n(f.kids610) * RATE.k610 + n(f.kids1117) * RATE.k1117;
  const forDays = (f, days) => Math.round(rates(f) * days / 30);
  const WORDS = ["", "ett", "to", "tre", "fire", "fem", "seks", "sju", "åtte", "ni", "ti"];
  const kidsText = (f) => (WORDS[kids(f)] || kids(f)) + " barn";
  const HOUSE = { single: "én voksen som bor alene eller alene med barn", couple: "to voksne som er gifte eller samboere", shared: "én voksen i bofellesskap" };
  const NEED = {
    food: "Søkeren sier at det ikke er mat i huset, og ikke penger til mat.",
    bed: "Søkeren sier at det ikke finnes noe sted å sove i natt.",
    power: "Søkeren sier at strømmen snart blir stengt.",
    other: "Søkeren sier selv at det haster."
  };

  /* Everything the office still needs, so that the applicant is asked once and not many times. */
  const missing = (f) => {
    const list = [];
    if (empty(f.age)) list.push("hvor gammel du er");
    if (empty(f.rent)) list.push("hva du betaler for bolig og strøm i måneden" + (f.docs === "not_asked" ? ", og noe som viser det, for eksempel husleiekontrakt og siste strømregning" : ""));
    else if (n(f.rent) > 0 && f.docs === "not_asked") list.push("noe som viser hva du betaler for bolig og strøm, for eksempel husleiekontrakt og siste strømregning");
    if (empty(f.extra)) list.push(kids(f) ? "hva barna trenger nå, for eksempel klær, skoleting og fritid, og om du har andre utgifter som tannlege eller briller" : "om du har andre nødvendige utgifter, for eksempel tannlege, briller eller medisiner");
    if (empty(f.income)) list.push("hva du har fått i lønn, trygd eller annen inntekt denne måneden");
    if (empty(f.savings)) list.push("hvor mye du har på konto i dag, uten barnetrygden for denne måneden");
    return list;
  };

  /* The sum the person at the office starts from. It may be below zero; then income covers the starting point. */
  const sum = (c) => rates(c.f) + n(c.v.rentOk) + n(c.v.extraOk) - n(c.f.income) - n(c.v.savingsUsed) + n(c.v.childAdd);
  const offer = (c) => Math.max(0, sum(c));
  /* What covers the needs. A letter must not speak of an income the applicant does not have. */
  const cover = (c, money) => (!n(c.v.savingsUsed) ? "Inntekten" : n(c.f.income) ? "Inntekten og " + money : money.charAt(0).toUpperCase() + money.slice(1));

  const reasonOf = (run, id) => { const s = run.steps.find((x) => x.id === id); return s && ((s.answer && s.answer.reason) || (s.overridden && s.overridden.reason)) || ""; };
  const because = (run, id) => { const r = reasonOf(run, id); return r ? " Vi la vekt på dette: " + r.replace(/\.$/, "") + "." : ""; };

  /* ---- Letter pieces used by more than one letter ---- */
  const helpToday = (c, run) => {
    const parts = [];
    if (c.v.emergencyText) parts.push({ head: "Hjelpen du får i dag", text: "Du har bedt om hjelp som haster. " + c.v.emergencyText + " Du får denne hjelpen uansett hva svaret på resten av søknaden blir." + (run.status === "granted" ? " Den kommer i tillegg til beløpet for måneden." : "") + " Det har ingen betydning hvorfor du kom i denne situasjonen." + because(run, "urgent"), rules: ["R1", "R2"].concat(c.f.need === "bed" ? ["R4"] : [], run.status === "granted" ? ["V1"] : []) });
    /* A no to urgent help is also a decision. The applicant must get the reason and know how to complain. */
    if (c.v.notUrgent) parts.push({ head: "Du ba om hjelp som haster", text: "Vi har snakket med deg og kommet til at du ikke trenger slik hjelp i dag." + because(run, "urgent") + " Endrer det seg, tar du kontakt med en gang. Da ser vi på det på nytt samme dag.", rules: ["R2", "R3", "R19"] });
    return parts;
  };
  const complain = () => [
    { head: "Hvis du er uenig", text: "Du kan klage. Fristen er tre uker fra du fikk dette brevet. Send klagen til Nav-kontoret, eller kom innom. Vi hjelper deg gjerne med å skrive den. Skriv hva du er uenig i, og hva du mener vedtaket skal være, og skriv under. Endrer vi ikke vedtaket slik du ber om, går klagen til statsforvalteren.", rules: ["R20", "R21"] },
    { head: "Se saken din", text: "Du har rett til å se papirene i saken. Du kan også be om loggen som viser hva systemet har regnet ut, og hva et menneske har avgjort.", rules: ["R22", "V1"] }
  ];
  const who = (run) => ({ head: "Hvem har avgjort saken", text: "En saksbehandler har vurdert situasjonen din og avgjort saken. Et datasystem har samlet opplysningene" + (run.steps.some((s) => s.id === "start" && s.result === "info") ? " og regnet ut et beløp å begynne med. " : ". ") + "Opplysningene kommer fra deg og fra offentlige registre. Er noe feil, sier du fra. Systemet har ikke avgjort noe.", rules: ["A1", "R13", "R25"] });
  const advice = "Du har fortsatt rett til råd og veiledning. Vi ser gjerne på økonomien sammen med deg, og på om du kan få bostøtte eller annen hjelp. Blir situasjonen din verre, kan du søke igjen med en gang. Mangler du mat eller et sted å sove, skal du få hjelp raskt.";

  /* ---- Short forms: a rule from each of the two main acts, a point for or against, an option, a test ---- */
  const DIR = "https://inte.statsforvalteren.no/contentassets/8d9db57c2e8b45809ab10784f0198ba0/uttalelser-og-presiseringer-til-rundskriv-35-om-sosialtjenesteloven---versjon-006.pdf";
  const TOLK = "https://www.nav.no/samarbeidspartner/tolkning-sosialtjenesteloven";
  const act = (name, id) => (title, says, quote, sec) => ({ kind: "lov", title, says, quote, ref: name + " § " + sec, url: "https://lovdata.no/lov/" + id + "/§" + sec.split(" ").slice(0, 2).join("").replace(/[^0-9a]/g, "") });
  const st = act("sosialtjenesteloven", "2009-12-18-131"), fv = act("forvaltningsloven", "1967-02-10");
  const p = (text, ...rules) => ({ text, rules });
  const opt = (value, label, result, text, set, reasons) => ({ value, label, result, text, set, reasons });

  const SERVICE = PROTO.add({
    slug: "sosialhjelp",
    /* what a letter to the citizen calls the thing a person must judge; a step not named here is never told */
    asks: {"children": "hva barna trenger", "assess": "hva du trenger", "special": "om det er en grunn til å hjelpe likevel", "urgent": "hva du trenger i dag", "who": "oppholdet ditt i Norge", "savings": "pengene du har på konto", "home": "hva du betaler for bolig og strøm", "extra": "andre utgifter du har", "activity": "hva du kan delta på"}, moreNote: { text: "", rules: [] },
    noMore: true,   /* people may be without food: a person calls, and the case is not parked */
 title: "Økonomisk sosialhjelp", level: "Kommune", body: "Nav-kontoret i kommunen",
    lead: "Søkeren ber om penger til å leve for. Her finner systemet det som haster, samler opplysningene og regner ut et sted å begynne, og et menneske avgjør.",
    auto: {
      allowed: false,
      text: "Loven åpner ikke for at systemet avgjør alene. En helautomatisk avgjørelse som betyr mye for en person, må ha støtte i loven. Staten i Nav har fått en slik regel i Nav-loven § 4 a, men den gjelder ikke kommunens sosialhjelp. Da sosialtjenesteloven fikk regler om personopplysninger i 2020, valgte departementet å ikke foreslå det, fordi sakene krever mye skjønn. Den nye forvaltningsloven § 11 er vedtatt, men gjelder ikke ennå. Også den krever en særlig hjemmel for slike avgjørelser, men sier at regjeringen kan gi den i forskrift på bestemte områder. Skulle systemet avgjøre alene i dag, måtte sosialtjenesteloven endres. Vi foreslår ikke det. Kravet om en vurdering av hver enkelt ville uansett stå i veien.",
      rules: ["A1", "A2", "A3", "A4", "R13"]
    },
    rules: {
      R1: st("Rett til penger til å leve for", "Den som ikke klarer å forsørge seg med arbeid eller andre rettigheter, har krav på hjelp.", "De som ikke kan sørge for sitt livsopphold gjennom arbeid eller ved å gjøre gjeldende økonomiske rettigheter, har krav på økonomisk stønad.", "18"),
      R2: { kind: "praksis", title: "Hva nød er", says: "Den som mangler det helt nødvendige, skal få hjelp for en kort tid. Hvorfor det ble slik, teller ikke.", quote: "Med nødssituasjon menes tilfeller der tjenestemottaker ikke har det helt nødvendigste og står kortvarig uten mulighet til å skaffe seg det. Hvorfor situasjonen har oppstått, er uten betydning.", ref: "Rundskriv til sosialtjenesteloven punkt 4.18.1.6, gjengitt av Sivilombudet i sak 2022/2554", url: "https://www.sivilombudet.no/uttalelser/okonomisk-stonad-i-en-nodssituasjon/" },
      R3: { kind: "praksis", title: "Nød skal ses på raskt", says: "En søknad om hjelp i nød skal behandles raskt, ofte samme dag. I prototypen er det alltid samme dag.", quote: "Når det gjelder hjelp i en nødssituasjon må slike søknader behandles raskt, ofte samme dag som den er mottatt.", ref: "Arbeids- og velferdsdirektoratet, presiseringer til rundskriv 35", url: DIR },
      R4: st("Et sted å sove", "Kommunen må finne et midlertidig sted å bo for den som ikke klarer det selv.", "Kommunen er forpliktet til å finne midlertidig botilbud for dem som ikke klarer det selv.", "27"),
      R5: st("Kommunen der søkeren er", "Kommunen skal hjelpe alle som oppholder seg der.", "yte tjenester etter loven til alle som oppholder seg i kommunen.", "3"),
      R6: { kind: "forskrift", title: "Lovlig opphold, men bor ikke her", says: "Den som er lovlig i landet uten å bo her, kan få penger til å leve for og hjelp til et sted å bo, til hjelp kan komme fra hjemlandet. Noen har full rett likevel: når en avtale med hjemlandet sier det, når søknaden om opphold ikke er avgjort og søkeren har rett til å vente her, og ved noen saker om menneskehandel.", quote: "Hvis en person som nevnt i første ledd ikke kan sørge for sitt livsopphold, har vedkommende rett til økonomisk stønad og hjelp til å finne midlertidig botilbud i henhold til loven. Hjelp gis inntil vedkommende kan forventes å få bistand fra kilder i hjemlandet. […] Første og andre ledd gjelder ikke dersom annet følger av avtale Norge har inngått med vedkommendes hjemland, eller av multilaterale avtaler eller konvensjoner. […] personer som har rett til å bli i landet mens søknad om oppholdstillatelse eller klage på vedtak i sak om opphold er til behandling", ref: "forskrift om sosiale tjenester for personer uten fast bopel i Norge § 1", url: "https://lovdata.no/forskrift/2011-12-16-1251/§1" },
      R7: { kind: "forskrift", title: "Uten lovlig opphold", says: "Den som ikke har lovlig opphold, har rett til råd. Den som er i nød og ikke kan få et sted å bo hos staten, har også rett til hjelp for en kort tid, til det i praksis er mulig å reise.", quote: "Hvis en person som nevnt i første ledd ikke kan sørge for sitt livsopphold, og heller ikke kan få statlig innkvartering, har vedkommende i en nødssituasjon rett til økonomisk stønad og hjelp til å finne midlertidig botilbud i henhold til loven i en kort periode. Hjelp gis inntil vedkommende i praksis kunne forlatt landet.", ref: "forskrift om sosiale tjenester for personer uten fast bopel i Norge § 4", url: "https://lovdata.no/forskrift/2011-12-16-1251/§4" },
      R8: fv("Saken skal være godt opplyst", "Kontoret må finne ut det som trengs før det avgjør saken.", "Forvaltningsorganet skal påse at saken er så godt opplyst som mulig før vedtak treffes.", "17"),
      R9: { kind: "praksis", title: "Et papir som mangler, stopper ikke saken", says: "Loven krever ikke papirer for at søknaden skal behandles. Kontoret må se på hva som passer for denne søkeren.", quote: "Sosialtjenesteloven oppstiller ikke et krav om at det må fremlegges dokumentasjon for å behandle / ta stilling til en søknad om økonomisk sosialhjelp.", ref: "Arbeids- og velferdsdirektoratet, tolkning 15.02.2023", url: TOLK },
      R10: st("Barnetrygden holdes utenfor", "Barnetrygd og det barn tjener i fritid og ferie, skal ikke telle med.", "Ved vurdering av søknad om stønad til familier skal det ikke tas hensyn til barnetrygd og barns inntekt av arbeid i fritid og skoleferier.", "18 tredje ledd"),
      R11: { kind: "praksis", title: "Penger på konto må vurderes", says: "Et menneske må vurdere hvor mye av pengene på konto som skal telle.", quote: "Nav-kontoret må som alltid foreta en konkret og skjønnsmessig vurdering av hvilke deler av søkerens eventuelle formue som skal tas med i hvert enkelt tilfelle.", ref: "Arbeids- og velferdsdirektoratet, tolkning om barnetrygd og sosialstønad", url: TOLK },
      R12: { kind: "praksis", title: "Statens veiledende satser for 2026 og 2027", says: "Satsene er et sted å begynne, og ikke et tak. Kommunen kan ha egne satser. Bolig, strøm, transport og barnas fritid kommer i tillegg. Sakene her er fra desember 2026 og bruker satsene for 2026. Fra 1. januar 2027 er satsene i måneden 8 500 kroner for enslige, 14 150 for ektepar og samboere, 7 150 i bofellesskap, og for barn 4 150 (0–5 år), 4 250 (6–10 år) og 5 500 (11–17 år). De står i rundskriv A-1/2026 fra Arbeids- og inkluderingsdepartementet. Den som er under 18 år, trenger ja fra foresatte.", quote: "Satsene gjelder fra og med 1. januar 2026. […] Enslige 8 300 kroner Ektepar/samboere 13 800 kroner Person i bofellesskap 6 950 kroner Barn 0-5 år 4 050 kroner Barn 6-10 år 4 150 kroner Barn 11-17 år 5 400 kroner Satsene brukes som et utgangspunkt for å beregne hvor mye du kan få utbetalt, men det skal også vurderes ut ifra situasjonen din. […] Utgifter til å bo, som husleie og strøm, samt utgifter til transport og organiserte fritidsaktiviteter for barn, kommer i tillegg. […] Er du under 18 år, må du ha samtykke fra dine foresatte for å søke om økonomisk sosialhjelp.", ref: "Nav, Økonomisk sosialhjelp, oppdatert 17.12.2026", url: "https://www.nav.no/okonomisk-sosialhjelp", also: { ref: "Arbeids- og inkluderingsdepartementet, rundskriv A-1/2026, satsene for 2027", url: "https://www.regjeringen.no/no/dokumenter/rundskriv-a-12026-statlege-rettleiande-retningslinjer-for-okonomisk-stonad-for-2027/id3197990/" } },
      R13: { kind: "praksis", title: "Satsen alene kan ikke avgjøre", says: "Kontoret kan ikke si nei bare fordi inntekten er over satsen, og ikke sette beløpet ut fra satsen alene.", quote: "En søknad ikke kan avslås på bakgrunn av at tjenestemottaker har inntekter over statens eller kommunens satser, og det er heller ikke adgang til å fastsette stønadsbeløp i henhold til satser alene, uten at det er foretatt individuelle vurderinger.", ref: "Arbeids- og velferdsdirektoratet, brev 18.06.2019", url: DIR },
      R14: { kind: "praksis", title: "Ingen automatiske kutt for store familier", says: "Tilsynet fant datasystemer som kuttet beløpet til familier med mange barn av seg selv. Et slikt kutt er i strid med loven. Her får hvert barn full sats.", quote: "En praksis hvor det automatisk legges stordriftsfordeler til grunn, vil være lovstridig. […] På enkelte kontor var det sperrer i saksbehandlingssystemet som automatisk reduserte livsoppholdsbeløpet til store barnefamilier.", ref: "Helsetilsynet, rapport 6/2024, side 17", url: "https://www.helsetilsynet.no/globalassets/opplastinger/publikasjoner/rapporter2024/helsetilsynetsrapport6_2024_nav_barnas_behov_okonomisk_stonad.pdf" },
      R15: { kind: "lov", title: "Hva som er best for barnet", says: "Barn har rett til å bli hørt, og hva som er best for dem, skal veie tungt.", quote: "Ved handlinger og avgjørelser som berører barn, skal barnets beste være et grunnleggende hensyn.", ref: "Grunnloven § 104", url: "https://lovdata.no/lov/1814-05-17/§104" },
      R16: st("Hjelp i særlige tilfeller", "Også den som ikke har krav på hjelp etter hovedregelen, kan få hjelp til å komme gjennom en vanskelig tid. Kommunen kan gi slik hjelp, men har ikke plikt til det.", "Kommunen kan i særlige tilfeller, selv om vilkårene i § 18 ikke er tilstede, yte økonomisk hjelp til personer som trenger det for å kunne overvinne eller tilpasse seg en vanskelig livssituasjon.", "19"),
      R17: st("Søkeren skal bli hørt", "Hjelpen skal lages sammen med søkeren, og det søkeren mener, skal veie tungt.", "Tjenestetilbudet skal så langt som mulig utformes i samarbeid med tjenestemottaker. Det skal legges stor vekt på hva vedkommende mener.", "42"),
      R18: st("Aktivitet for dem under 30 år", "Den som er under 30 år, skal som regel ha et krav om aktivitet. Kravet skal ikke settes når tungtveiende grunner taler mot det, og det må ikke være for tungt.", "Det skal stilles vilkår om aktivitet for tildeling av økonomisk stønad til personer under 30 år. […] Det skal ikke stilles vilkår om aktivitet når tungtveiende grunner taler mot det. […] Vilkårene må ha nær sammenheng med vedtaket. De må ikke være uforholdsmessig byrdefulle for stønadsmottakeren […] Ved brudd på vilkår kan det fattes vedtak om at stønaden reduseres, forutsatt at det i vedtaket om stønad er informert om muligheten for slik reduksjon.", "20 a"),
      R19: fv("Brevet skal si hvorfor", "Brevet skal vise reglene og opplysningene, og bør si hva som har veid tyngst.", "I begrunnelsen skal vises til de regler vedtaket bygger på […] I begrunnelsen skal dessuten nevnes de faktiske forhold som vedtaket bygger på. […] De hovedhensyn som har vært avgjørende ved utøving av forvaltningsmessig skjønn, bør nevnes.", "25"),
      R20: fv("Tre uker på å klage", "Fristen er tre uker fra brevet kom fram.", "Fristen for å klage er 3 uker fra det tidspunkt underretning om vedtaket er kommet frem til vedkommende part.", "29"),
      R21: st("Statsforvalteren behandler klagen", "Klagen går til statsforvalteren hvis Nav-kontoret ikke endrer vedtaket.", "Enkeltvedtak som kommunen har truffet etter denne loven, kan påklages til statsforvalteren.", "47"),
      R22: fv("Rett til å se saken", "Søkeren kan se papirene i saken, også etter vedtaket. Det finnes noen få unntak.", "En part har rett til å gjøre seg kjent med sakens dokumenter, for så vidt ikke annet følger av reglene i §§ 18 til 19. […] Retten til innsyn gjelder også etter at det er truffet vedtak i saken.", "18"),
      R23: st("Råd og veiledning", "Kommunen skal gi råd og veiledning, også når det ikke blir penger.", "Kommunen skal gi opplysning, råd og veiledning som kan bidra til å løse eller forebygge sosiale problemer.", "17"),
      R24: { kind: "praksis", title: "§ 19 vurderes ved avslag", says: "Får søkeren nei etter hovedregelen, må kontoret også vurdere hjelp etter § 19.", quote: "Ved avslag etter sotjl. § 18 må Nav-kontoret må på vanlig måte vurdere å yte økonomisk stønad dersom det er nødvendig for å overvinne eller tilpasse seg en vanskelig situasjon, jf. sotjl. § 19.", ref: "Arbeids- og velferdsdirektoratet, tolkning om slankemedisiner på hvit resept", url: TOLK },
      R25: st("Søkeren skal vite hva som hentes", "Opplysninger skal så langt som mulig hentes sammen med søkeren, eller slik at søkeren vet om det.", "Opplysninger skal så langt som mulig innhentes i samarbeid med tjenestemottaker eller slik at vedkommende har kjennskap til innhentingen.", "43"),
      A1: { kind: "praksis", title: "Systemet avgjør ikke sosialhjelp", says: "Departementet valgte å ikke åpne for helautomatiske avgjørelser etter sosialtjenesteloven.", quote: "Departementet foreslo ikke å tillate at det treffes avgjørelser etter sosialtjenesteloven utelukkende basert på automatisert behandling av personopplysninger. I høringsnotatet ble det vist til at området fremstår som lite egnet for automatisert saksbehandling som følge av høy grad av skjønn og komplekse forhold.", ref: "Prop. 135 L (2019–2020) punkt 7.2", url: "https://www.regjeringen.no/no/dokumenter/prop.-135-l-20192020/id2714572/" },
      A2: { kind: "lov", title: "Rett til at et menneske er med", says: "En avgjørelse som betyr mye for deg, kan ikke tas av en maskin alene uten at loven åpner for det. Forordningen har også unntak for avtale og samtykke. Vi har ikke bygget på dem her.", quote: "Den registrerte skal ha rett til ikke å være gjenstand for en avgjørelse som utelukkende er basert på automatisert behandling, herunder profilering, som har rettsvirkning for eller på tilsvarende måte i betydelig grad påvirker vedkommende. […] er tillatt i henhold til unionsretten eller medlemsstatenes nasjonale rett", ref: "personvernforordningen artikkel 22, jf. personopplysningsloven § 1", url: "https://lovdata.no/lov/2018-06-15-38/gdpr/a22" },
      A3: { kind: "lov", title: "Staten i Nav har en egen regel", says: "Den statlige delen av Nav kan la systemet avgjøre saker etter lovene den har ansvar for, men ikke der reglene krever skjønn, med mindre svaret er utvilsomt. Regelen gjelder ikke kommunens sosialhjelp.", quote: "Arbeids- og velferdsetaten kan treffe avgjørelser som utelukkende er basert på automatisert behandling av personopplysninger […] Avgjørelsen kan ikke bygge på skjønnsmessige vilkår i lov eller forskrift, med mindre avgjørelsen er utvilsom.", ref: "Nav-loven § 4 a", url: "https://lovdata.no/lov/2006-06-16-20/§4a" },
      A4: { kind: "lov", title: "Ny forvaltningslov, ikke i kraft", says: "Den nye loven er vedtatt, men gjelder ikke ennå. Den krever særlig hjemmel når systemet avgjør noe som betyr mye for en person. Regjeringen kan gi en slik hjemmel i forskrift.", quote: "Forvaltningsorganet kan ikke uten særlig hjemmel treffe automatiserte avgjørelser som er omfattet av personvernforordningen artikkel 22. […] Kongen kan også gi forskrift om automatiserte avgjørelser, herunder om adgang til å treffe avgjørelser omfattet av tredje ledd på bestemte saksområder.", ref: "ny forvaltningslov § 11 (ikke i kraft)", url: "https://lovdata.no/lov/2025-06-20-81/§11" },
      V1: { kind: "valg", title: "Tall og frister vi har valgt", says: "Loven gir ikke disse tallene. Nødhjelpen regnes som full veiledende sats for tre eller sju dager, og kommer i tillegg til beløpet for måneden. Penger på konto under 1 000 kr teller ikke. Saksbehandleren velger mellom faste tillegg: 1 500 kr, eller 1 000 kr for hvert barn. I en ekte løsning skriver saksbehandleren beløpet selv. Fristen for å sende noe er 14 dager. Søkeren kan be om loggen." }
    },
    fields: [
      { id: "need", label: "Har søkeren det nødvendigste i dag?", type: "valg", from: "Søkeren selv, i søknaden, på telefon eller på kontoret", options: [["ok", "Ja, har mat og et sted å bo"], ["food", "Nei, har ikke mat eller penger til mat"], ["bed", "Nei, har ikke et sted å sove i natt"], ["power", "Nei, strømmen blir snart stengt"], ["other", "Søkeren sier at det haster"]] },
      { id: "stay", label: "Opphold i Norge", type: "valg", from: "Folkeregisteret og utlendingsmyndighetene", options: [["home", "Bor her, og er norsk eller har lovlig opphold"], ["visit", "Har lovlig opphold, men bor ikke her"], ["none", "Har ikke lovlig opphold"], ["unknown", "Vi vet ikke"]] },
      { id: "age", label: "Alder", type: "tall", unit: "år", from: "Folkeregisteret", min: 0, max: 110 },
      { id: "household", label: "Hvem bor sammen?", type: "valg", from: "Søkeren selv og Folkeregisteret", options: [["single", "Én voksen, alene eller med barn"], ["couple", "Ektepar eller samboere som søker sammen"], ["shared", "Bor i bofellesskap"]] },
      { id: "kids05", label: "Barn 0 til 5 år", type: "tall", unit: "barn", from: "Folkeregisteret og søkeren selv", min: 0, max: 10 },
      { id: "kids610", label: "Barn 6 til 10 år", type: "tall", unit: "barn", from: "Folkeregisteret og søkeren selv", min: 0, max: 10 },
      { id: "kids1117", label: "Barn 11 til 17 år", type: "tall", unit: "barn", from: "Folkeregisteret og søkeren selv", min: 0, max: 10 },
      { id: "income", label: "Inntekt denne måneden etter skatt, uten barnetrygd og det barn tjener i fritid og ferie", type: "tall", unit: "kr", from: "Skatteetaten og Nav, og søkeren selv", min: 0, max: 200000 },
      { id: "childBenefit", label: "Barnetrygd denne måneden (telles ikke)", type: "tall", unit: "kr", from: "Nav", min: 0, max: 50000 },
      { id: "savings", label: "Penger på konto i dag, uten denne månedens barnetrygd", type: "tall", unit: "kr", from: "Søkeren selv", min: 0, max: 5000000 },
      { id: "rent", label: "Bolig og strøm i måneden", type: "tall", unit: "kr", from: "Husleiekontrakt og strømregning fra søkeren", min: 0, max: 60000 },
      { id: "docs", label: "Er utgiftene til bolig og strøm vist?", type: "valg", from: "Nav-kontoret", options: [["shown", "Ja, med kontrakt eller regning"], ["not_asked", "Nei, og ingen har spurt ennå"], ["unable", "Nei, søkeren er spurt og får det ikke til"]] },
      { id: "extra", label: "Andre nødvendige utgifter, for eksempel tannlege, briller eller barnas fritid", type: "tall", unit: "kr", from: "Søkeren selv. La feltet stå tomt når ingen har spurt", min: 0, max: 100000 },
      { id: "hinder", label: "Noe som gjør aktivitet vanskelig?", type: "valg", from: "Søkeren selv", options: [["no", "Ikke noe søkeren har fortalt om"], ["health", "Helsen gjør det vanskelig"], ["care", "Har omsorg for små barn"], ["active", "Er alt i jobb, skole eller tiltak"]] }
    ],
    steps: [
      { id: "urgent", title: "Trenger søkeren hjelp i dag?", rules: ["R2", "R3"],
        run: (c) => {
          const f = c.f;
          if (!NEED[f.need]) return { result: "info", text: "Søkeren sier at det finnes mat og et sted å bo. Saken følger vanlig vei. Sier søkeren senere at det haster, ser et menneske på saken samme dag." };
          const pro = [p(NEED[f.need], "R2")], con = [];
          if (kids(f)) pro.push(p("Det er " + kidsText(f) + " i familien. Barna er også uten det de trenger.", "R15"));
          if (n(f.savings) < SMALL_SAVINGS) pro.push(p(empty(f.savings) ? "Vi vet ikke hvor mye som står på konto. Det er ingen grunn til å vente." : "Det står " + kr(n(f.savings)) + " på konto.", "R2"));
          else con.push(p("Det står " + kr(n(f.savings)) + " på konto. Spør om søkeren kan bruke pengene i dag.", "R11"));
          if (n(f.childBenefit)) pro.push(p("Familien får " + kr(f.childBenefit) + " i barnetrygd. Den skal ikke telle, heller ikke i nød.", "R10", "R11"));
          if (n(f.income)) con.push(p("Søkeren har " + kr(f.income) + " i inntekt denne måneden. Spør om pengene er kommet, og om det er noe igjen.", "R2"));
          if (!con.length) con.push(p("Ingen opplysninger i saken taler mot at det haster.", "R2"));
          const d3 = forDays(f, 3), d7 = forDays(f, 7), food3 = "Du får " + kr(d3) + " i dag, så du klarer deg i tre dager.";
          const help = {
            bed: [{ value: "bed", label: "Finn et sted å sove i dag, og gi " + kr(d3) + " til de neste tre dagene", result: "info", text: "Søkeren får et sted å sove i natt og " + kr(d3) + " til mat og andre nødvendige ting.", set: { emergency: d3, emergencyText: "Vi finner et sted du kan sove i natt. " + food3 } }],
            power: [{ value: "power", label: "Sørg for at strømmen ikke blir stengt", result: "info", text: "Nav-kontoret betaler det som trengs for at strømmen ikke blir stengt.", set: { emergency: 0, emergencyText: "Vi betaler det som trengs for at strømmen din ikke blir stengt." } }]
          }[f.need] || [{ value: "help3", label: "Gi " + kr(d3) + " i dag, til tre dager", result: "info", text: "Søkeren får " + kr(d3) + " i dag.", set: { emergency: d3, emergencyText: food3 } },
            { value: "help7", label: "Gi " + kr(d7) + " i dag, til sju dager", result: "info", text: "Søkeren får " + kr(d7) + " i dag.", set: { emergency: d7, emergencyText: "Du får " + kr(d7) + " i dag, så du klarer deg i sju dager." } }];
          help.forEach((o) => { o.reasons = kids(f) ? ["Du og barna mangler det dere trenger i dag", "Barna trenger mat og trygghet nå", "Du har ikke penger før neste utbetaling"] : ["Du mangler det du trenger i dag", "Du har ikke penger før neste utbetaling", "Du har ingen annen trygg løsning i dag"]; });
          return {
            result: "ask", rules: f.need === "bed" ? ["R2", "R3", "R4", "R12", "V1"] : ["R2", "R3", "R12", "V1"],
            text: "Dette haster. Et menneske må snakke med søkeren i dag, før noen ber om papirer eller stiller flere spørsmål.",
            calc: ["Full veiledende sats for husstanden: " + kr(rates(f)) + " i måneden", "Tre dager: " + kr(rates(f)) + " × 3 / 30 = " + kr(d3)].concat(help.some((o) => o.value === "help7") ? ["Sju dager: " + kr(rates(f)) + " × 7 / 30 = " + kr(d7)] : [], "Etter 30. desember er neste dag for utbetaling 4. januar, sier Nav. Pass på at hjelpen varer til da"),
            question: { text: "Hva trenger søkeren i dag?", for: pro, against: con,
              options: help.concat([opt("none", "Jeg har snakket med søkeren. Det haster ikke i dag", "info", "En saksbehandler har snakket med søkeren og kommet til at det nødvendigste er på plass i dag.", { notUrgent: true }, ["Du fortalte at du har mat og det du trenger i dag", "Pengene dine er kommet på konto", "Vi fant en annen løsning sammen med deg i dag"])]) }
          };
        } },
      { id: "who", noReasons: ["Du har ikke lovlig opphold i Norge og kan få mat og et sted å bo hos staten", "Du bor ikke fast i Norge og kan få hjelp hjemmefra nå"], title: "Hvilken rett har søkeren til hjelp?", rules: ["R5"],
        run: (c) => {
          const f = c.f;
          if (empty(f.age)) return { result: "missing", text: "Alderen mangler." };
          if (f.age < 18) return { result: "missing", rules: ["R12", "R15"], text: "Søkeren er under 18 år. Et menneske tar kontakt i dag, hører hva den unge trenger, og snakker med foreldre eller andre foresatte når det er trygt." };
          if (f.stay === "home") return { result: "yes", text: "Søkeren bor her og har full rett til å få saken vurdert." };
          const none = f.stay === "none", visit = f.stay === "visit";
          const pro = [], con = [];
          if (none) { pro.push(p("Også den som er her uten lovlig opphold, har rett til hjelp for en kort tid i nød.", "R7")); con.push(p("Uten nød har søkeren bare rett til råd og veiledning. Det samme gjelder den som kan få et sted å bo hos staten.", "R7")); if (c.v.notUrgent) con.push(p("En saksbehandler har alt kommet til at søkeren ikke trenger hjelp som haster i dag.", "R7")); }
          else if (visit) { pro.push(p("Søkeren er lovlig i landet og kan få hjelp til å leve for, til hjelp kan komme fra hjemlandet.", "R6")); con.push(p("Har søkeren penger eller hjelp å få hjemmefra nå, er det ikke behov.", "R6")); }
          else { pro.push(p("Søkeren er i kommunen nå. Kommunen skal hjelpe dem som er her.", "R5")); con.push(p("Vi vet ikke om søkeren har lovlig opphold. Det kan bety at retten er mindre.", "R6", "R7")); }
          if (c.v.emergencyText) pro.push(p("En saksbehandler har alt kommet til at søkeren er i nød.", "R2"));
          if (kids(f)) pro.push(p("Saken gjelder også " + kidsText(f) + ".", "R15"));
          return { result: "ask", rules: none ? ["R7"] : visit ? ["R6"] : ["R5", "R6", "R7"], text: none ? "Søkeren har ikke lovlig opphold. Et menneske må vurdere retten til hjelp." : visit ? "Søkeren er lovlig i landet, men bor ikke her. Et menneske må vurdere retten til hjelp." : "Vi vet ikke om søkeren har lovlig opphold. Et menneske må finne ut av det sammen med søkeren.",
            question: { text: "Hvilken rett har søkeren?", for: pro, against: con, options: [
              opt("full", "Full rett, som andre som bor her", "yes", "En saksbehandler har kommet til at søkeren har full rett.", {}, none ? ["Du har lovlig opphold likevel", "Søknaden din om opphold er ikke avgjort ennå, og du har rett til å vente her"] : ["Oppholdet ditt er avklart", "En avtale med hjemlandet ditt gir deg full rett", "Søknaden din om opphold er ikke avgjort ennå, og du har rett til å vente her"]),
              /* Without lawful stay the right to money exists only in an emergency (section 4), so a person who has just said "no emergency" cannot choose it. */
              none && c.v.notUrgent ? null : opt("short", none ? "Rett til hjelp for en kort tid, fordi søkeren er i nød" : "Rett til hjelp for en kort tid", "yes", "En saksbehandler har kommet til at søkeren har rett til hjelp for en kort tid.", { limited: true },
                none ? ["Du er i nød og kan ikke få et sted å bo hos staten", "Du er i nød og kan ikke reise ennå"] : ["Du kan ikke få hjelp hjemmefra ennå", visit ? "Du har ikke penger til å leve for mens du er her" : "Vi vet ikke ennå hvilket opphold du har, og du trenger hjelp nå"]),
              opt("advice", "Bare rett til råd og veiledning", "no", "En saksbehandler har kommet til at søkeren har rett til råd og veiledning, men ikke penger.", { adviceOnly: true }, none ? [c.v.emergencyText ? "Du trenger ikke mer enn hjelpen du får i dag" : "Du er ikke i nød nå", "Staten gir deg mat og et sted å bo", "Du kan reise hjem nå"] : ["Du kan få hjelp hjemmefra nå", "Du har egne penger til oppholdet", "En annen kommune skal hjelpe deg, og har sagt ja"])
            ].filter(Boolean) } };
        } },
      { id: "home", title: "Hva koster bolig og strøm?", rules: ["R12", "R8"],
        run: (c) => {
          const f = c.f, rent = n(f.rent);
          if (empty(f.rent)) return { result: "missing", text: "Vi vet ikke hva søkeren betaler for bolig og strøm." };
          if (!rent) return { result: "info", text: "Søkeren har ikke meldt utgifter til bolig eller strøm.", set: { rentOk: 0 } };
          if (f.docs === "not_asked") return { result: "missing", rules: ["R8", "R9"], text: "Søkeren sier at bolig og strøm koster " + kr(rent) + " i måneden. Ingen har bedt om noe som viser det. Vi spør én gang, sier hvorfor, og avslår ikke fordi et papir mangler." };
          if (f.docs !== "unable") return { result: "info", text: "Bolig og strøm koster " + kr(rent) + " i måneden. Det er vist med kontrakt eller regning, og kommer i tillegg til satsen.", set: { rentOk: rent } };
          const pro = [p("Søkeren har svart og sagt hva det koster: " + kr(rent) + " i måneden.", "R17"), p("Loven krever ikke papirer for at saken kan avgjøres.", "R9")];
          if (kids(f)) pro.push(p("Boligen er også hjemmet til " + kidsText(f) + ".", "R15"));
          return { result: "ask", rules: ["R8", "R9"], text: "Søkeren får ikke tak i papirene. Da må et menneske vurdere hva som er sannsynlig.",
            question: { text: "Er det sannsynlig at bolig og strøm koster " + kr(rent) + " i måneden?", for: pro, against: [p("Det finnes ikke kontrakt eller regning i saken.", "R8")], options: [
              opt("likely", "Ja, regn med " + kr(rent), "info", "En saksbehandler mener at utgiften er sannsynlig.", { rentOk: rent }, ["Det du har fortalt, er tydelig og troverdig", "Beløpet er vanlig for en slik bolig", "Utleieren har bekreftet det, og du sa ja til at vi spurte"]),
              opt("unlikely", "Nei, utgiften er ikke sannsynlig nok", "info", "En saksbehandler mener at utgiften ikke er sannsynlig nok.", { rentOk: 0, rentCut: rent }, ["Opplysningene i saken passer ikke sammen", "Du betaler ikke for boligen nå", "Andre har alt betalt utgiften"])
            ] } };
        } },
      { id: "extra", title: "Er det andre utgifter som må dekkes?", rules: ["R12", "R8"],
        run: (c) => {
          const f = c.f, x = n(f.extra), k = kids(f);
          if (empty(f.extra)) return { result: "missing", rules: k ? ["R8", "R15"] : ["R8"], text: k ? "Ingen har spurt hva barna trenger ut over satsen, eller om andre utgifter. Foreldre vet ikke alltid hva de kan søke om. Derfor må vi spørre." : "Ingen har spurt om andre nødvendige utgifter. Søkere vet ikke alltid hva de kan søke om. Derfor må vi spørre." };
          if (!x) return { result: "info", text: "Søkeren er spurt, og har ingen andre utgifter nå.", set: { extraOk: 0 } };
          const left = rates(f) + n(c.v.rentOk) - n(f.income);
          const pro = [p("Søkeren sier at utgiften på " + kr(x) + " er nødvendig nå.", "R17"), p("Satsen dekker de vanlige utgiftene. Andre nødvendige utgifter kan komme i tillegg.", "R12", "R13")];
          if (k) pro.push(p("Det er " + kidsText(f) + " i familien. Gjelder utgiften barna, skal hensynet til dem veie tungt.", "R15"));
          const con = [];
          if (left < 0) con.push(p("Inntekten er " + kr(-left) + " høyere enn sats, bolig og strøm. Kanskje kan søkeren betale noe selv.", "R1"));
          if (n(f.savings) >= SMALL_SAVINGS) con.push(p("Det står " + kr(f.savings) + " på konto.", "R11"));
          con.push(p("Undersøk om noen andre skal betale, for eksempel Helfo, eller om utgiften kan deles opp eller vente.", "R1"));
          return { result: "ask", text: "Søkeren har meldt " + kr(x) + " i andre utgifter. Et menneske må vurdere om de er nødvendige.",
            question: { text: "Skal de andre utgiftene på " + kr(x) + " være med?", for: pro, against: con, options: [
              opt("all", "Ja, ta med alt", "info", "En saksbehandler har tatt med hele utgiften på " + kr(x) + ".", { extraOk: x }, ["Utgiften er nødvendig nå", "Det er viktig for barna", "Helsen din blir verre av å vente"]),
              opt("none", "Nei, ta ikke med utgiften", "info", "En saksbehandler har ikke tatt med utgiften på " + kr(x) + ".", { extraOk: 0, extraCut: x }, ["En annen ordning dekker utgiften", "Utgiften kan vente uten at det skader deg", "Du kan betale utgiften over tid med egen inntekt"])
            ] } };
        } },
      { id: "income", title: "Hva har søkeren å leve for?", rules: ["R1", "R10", "R25"], fixed: true,
        run: (c) => {
          const f = c.f;
          if (empty(f.income)) return { result: "missing", text: "Vi vet ikke hva søkeren har i inntekt denne måneden." };
          const out = n(f.childBenefit);
          return { result: "info", text: "Inntekten som telles, er " + kr(n(f.income)) + "." + (out ? " Barnetrygden på " + kr(out) + " er holdt utenfor." : ""), calc: out ? ["Barnetrygd som ikke telles: " + kr(out)] : [], set: { counted: n(f.income) } };
        } },
      { id: "savings", title: "Skal penger på konto telle?", rules: ["R11", "V1"], skipText: "Det står mindre enn 1 000 kr på konto. Det teller ikke.",
        when: (c) => empty(c.f.savings) || n(c.f.savings) >= SMALL_SAVINGS,   // unknown is not the same as nothing
        run: (c) => {
          if (empty(c.f.savings)) return { result: "missing", rules: ["R8"], text: "Vi vet ikke hva søkeren har på konto." };
          const f = c.f, s = n(f.savings), left = s - SMALL_SAVINGS, use = Math.min(left, Math.max(0, sum(c)));
          const pro = [p("Søkeren har " + kr(s) + " på konto og skal som regel bruke egne penger først.", "R1", "R11")];
          const con = [p("Pengene kan være satt av til en regning som kommer snart. Spør søkeren.", "R17", "R11")];
          if (kids(f)) con.push(p("Familien har " + kidsText(f) + ". Uten noe på konto tåler de ikke en uventet utgift.", "R15"));
          if (n(f.childBenefit)) con.push(p("Denne månedens barnetrygd skal ikke telle. Pass på at den ikke er med i beløpet. Barnetrygd som er spart fra før, vurderes som andre sparepenger.", "R10", "R11"));
          return { result: "ask", text: "Det står " + kr(s) + " på konto. Et menneske må vurdere om noe av det skal telle.",
            question: { text: "Skal noe av pengene på konto telle?", for: pro, against: con, options: [
              opt("keep", "Nei, søkeren beholder pengene", "info", "En saksbehandler har latt søkeren beholde pengene på konto.", { savingsUsed: 0 }, ["Pengene er satt av til nødvendige utgifter", "Du trenger litt å gå på", "Behovet for hjelp kan vare en stund"]),
              opt("use", use ? "Ja, " + kr(use) + " telles, og resten er søkerens" : "Ja, men det endrer ikke beløpet", "info", "En saksbehandler har regnet med " + kr(use) + " av pengene på konto.", { savingsUsed: use, savingsNoEffect: !use }, ["Du kan bruke pengene nå", "Pengene er ikke satt av til noe", "Behovet for hjelp er kort"])
            ] } };
        } },
      { id: "start", title: "Et beløp å begynne med", rules: ["R12", "R14"],
        run: (c) => {
          const f = c.f, start = sum(c), lines = ["Veiledende sats for " + (HOUSE[f.household] || HOUSE.single) + ": " + kr(adults(f))];
          [["kids05", "k05", "0 til 5 år"], ["kids610", "k610", "6 til 10 år"], ["kids1117", "k1117", "11 til 17 år"]].forEach(([id, r, t]) => { if (n(f[id])) lines.push("Barn " + t + ": " + f[id] + " × " + kr(RATE[r]) + " = " + kr(f[id] * RATE[r])); });
          lines.push("+ bolig og strøm: " + kr(n(c.v.rentOk)));
          if (n(c.v.extraOk)) lines.push("+ andre utgifter: " + kr(c.v.extraOk));
          lines.push("− inntekt: " + kr(n(f.income)));
          if (n(c.v.savingsUsed)) lines.push("− penger på konto: " + kr(c.v.savingsUsed));
          lines.push(start >= 0 ? "= " + kr(start) : "= inntekten er " + kr(-start) + " høyere enn utgiftene i regnestykket");
          return { result: "info", text: start > 0 ? "Regnestykket gir " + kr(start) + " for én måned. Det er et sted å begynne, og ikke et svar eller et tak." : cover(c, "pengene på konto") + " dekker utgiftene i regnestykket. Det er ikke nok til å si nei. Et menneske må se på hele situasjonen.", calc: lines, set: { start: Math.max(0, start), over: Math.max(0, -start) } };
        } },
      { id: "children", title: "Har barna det de trenger?", rules: ["R15", "R14"], skipText: "Det er ikke meldt om barn i saken.",
        when: (c) => kids(c.f) > 0,
        run: (c) => {
          const f = c.f, k = kids(f), add = k * PER_CHILD, start = n(c.v.start);
          const pro = [p((k === 1 ? "Barnet" : "Hvert barn") + " er regnet med full sats. Systemet kutter ikke for familier med mange barn.", "R12", "R14")];
          if (n(c.v.extraOk)) pro.push(p("Andre utgifter på " + kr(c.v.extraOk) + " er tatt med.", "R12"));
          const con = [p("Satsen dekker ikke organisert fritid. Spør hva hvert barn trenger av klær, skoleting og fritid, og hva barna selv mener.", "R12", "R15")];
          if (n(c.v.extraCut)) con.push(p("Utgifter på " + kr(c.v.extraCut) + " er ikke tatt med. Kan det ramme barna?", "R15"));
          if (c.v.emergencyText) con.push(p("Familien har nettopp vært uten det nødvendigste.", "R2", "R15"));
          return { result: "ask", rules: ["R15", "R14", "V1"], text: "Det er " + kidsText(f) + " i familien. Et menneske må se på situasjonen til hvert barn. Systemet mener ikke noe om barna.",
            question: { text: "Dekker regnestykket det barna trenger?", for: pro, against: con, options: [
              opt("ok", "Ja, barna har det de trenger med dette", "info", "En saksbehandler har sett på hva barna trenger, og mener at det er dekket.", { childAdd: 0 }, ["Vi har snakket om hvert barn, og det de trenger, er med", "Barna kan være med på skole og fritid som andre barn", "Du har fortalt at barna har det de trenger"]),
              opt("more", "Nei, legg til " + kr(add) + " til barna", "info", "En saksbehandler har lagt til " + kr(add) + " til barna.", { childAdd: add, start: Math.max(0, sum(c) + add), over: Math.max(0, -(sum(c) + add)) }, ["Barna trenger klær eller utstyr", "Barna skal kunne være med på fritidsaktiviteter", "Et av barna har behov som koster mer"])
            ] } };
        } },
      { id: "assess", title: "Hva trenger akkurat denne søkeren?", rules: ["R1", "R13", "R17", "A1", "A2", "A3", "A4"],
        goOn: true,   // a "no" under section 18 must always go on to section 19
        run: (c) => {
          const f = c.f, give = offer(c), left = sum(c), pro = [], con = [];
          if (left > 0) pro.push(p("Regnestykket viser at det mangler " + kr(give) + " denne måneden.", "R1", "R12"));
          else pro.push(p("En inntekt over satsen er ikke grunn nok til å si nei.", "R13"));
          if (n(f.savings) < SMALL_SAVINGS) pro.push(p("Søkeren har nesten ikke penger på konto.", "R1"));
          if (kids(f)) pro.push(p("Svaret betyr mye for " + kidsText(f) + ".", "R15"));
          if (n(c.v.extraCut)) pro.push(p("Søkeren har også meldt " + kr(c.v.extraCut) + " som ikke er tatt med.", "R13"));
          if (left <= 0) con.push(p(left < 0 ? "Inntekten er " + kr(-left) + " høyere enn utgiftene i regnestykket." : n(c.v.savingsUsed) ? cover(c, "pengene på konto") + " dekker utgiftene i regnestykket." : "Inntekten er like høy som utgiftene i regnestykket.", "R1"));
          if (n(f.income) && left > 0) con.push(p("Søkeren har " + kr(f.income) + " i inntekt. Den er trukket fra.", "R1"));
          if (n(f.savings) >= SMALL_SAVINGS) con.push(p("Det står " + kr(f.savings) + " på konto. " + (n(c.v.savingsUsed) ? kr(c.v.savingsUsed) + " er trukket fra." : "Pengene er ikke trukket fra."), "R11"));
          con.push(p("Undersøk om søkeren kan få dagpenger, bostøtte eller annen støtte i tillegg eller i stedet.", "R1"));
          const more = opt("more", left > 0 ? "Gi " + kr(give + MORE) + ", som er " + kr(MORE) + " mer" : "Gi " + kr(MORE) + " selv om regnestykket ikke viser at noe mangler", "yes", "En saksbehandler har gitt " + kr(give + MORE) + ". Søkeren trenger mer enn regnestykket viser.", { amount: give + MORE, added: MORE }, ["Du har utgifter som regnestykket ikke fanger opp", "Helsen din gjør at du trenger mer", "Du har hatt lite å leve for lenge", "Barna trenger mer enn regnestykket viser"].slice(0, kids(f) ? 4 : 3));
          const no = opt("no", "Søkeren kan klare seg uten hjelp etter hovedregelen", "no", "En saksbehandler har kommet til at søkeren kan klare seg uten sosialhjelp etter hovedregelen denne måneden. Da skal § 19 vurderes.", {}, left > 0 ? ["En annen ordning dekker behovet nå", "Du har penger som ikke er med i regnestykket", "Andre har alt betalt utgiftene dine denne måneden"] : [n(c.v.savingsUsed) ? cover(c, "pengene du har på konto,") + " dekker det du trenger denne måneden" : "Inntekten din dekker det du trenger denne måneden", "Du har egne penger du kan bruke nå", "En annen ordning dekker behovet nå"]);
          const yes = opt("give", "Gi " + kr(give), "yes", "En saksbehandler har vurdert situasjonen og gitt " + kr(give) + ".", { amount: give }, ["Regnestykket har med de utgiftene du har fortalt om", "Vi har gått gjennom utgiftene sammen med deg", "Du har ingen annen måte å dekke utgiftene på nå"]);
          return { result: "ask", text: left > 0 ? "Alt er klart for et menneske. Regnestykket gir " + kr(give) + ", men det er behovet som avgjør." : "Alt er klart for et menneske. Systemet kan ikke si nei, heller ikke når inntekten dekker regnestykket.",
            question: { text: "Hva trenger søkeren denne måneden?", for: pro, against: con, options: left > 0 ? [yes, more, no] : [more, no] } };
        } },
      { id: "special", title: "Er det en grunn til å hjelpe likevel?", rules: ["R16", "R24"], skipText: "Søkeren får hjelp etter hovedregelen. Da trengs ikke denne vurderingen.",
        when: (c) => c.r.assess === "no",
        run: (c) => {
          const f = c.f, sum19 = n(c.v.extraCut) || MORE;
          const pro = [p(n(c.v.extraCut) ? "Søkeren har en utgift på " + kr(c.v.extraCut) + " som ikke er tatt med. Kan hjelp nå hindre at det blir verre?" : "Søkeren har bedt om hjelp. Finn ut om noe i livet er så vanskelig at hjelp nå gjør en forskjell.", "R16")];
          if (n(f.savings) < SMALL_SAVINGS) pro.push(p("Søkeren har nesten ikke penger på konto og kan ha vanskelig for å betale alt på en gang.", "R16"));
          if (kids(f)) pro.push(p("Et nei rammer også " + kidsText(f) + ".", "R15"));
          return { result: "ask", rules: ["R16", "R24", "V1"], text: "Et menneske må alltid vurdere dette før søkeren får nei.",
            question: { text: "Skal søkeren få hjelp etter § 19?", for: pro, against: [p("Hovedregelen gir ikke rett til hjelp denne måneden. Paragraf 19 er for særlige tilfeller.", "R16")], options: [
              opt("yes", "Ja, gi " + kr(sum19), "yes", "En saksbehandler har gitt " + kr(sum19) + " i et særlig tilfelle.", { amount: sum19, special: true }, ["Hjelp nå hindrer at det blir verre", "Du er i en vanskelig tid og trenger hjelp til å komme videre", "Helsen din gjør at dette ikke kan vente"]),
              opt("no", "Nei, situasjonen er ikke et særlig tilfelle", "no", "En saksbehandler har vurdert § 19 og kommet til at søkeren ikke får hjelp etter den.", {}, (n(c.v.extraCut) ? ["Du kan betale utgiften over tid"] : []).concat(["En annen ordning kan hjelpe deg", "Vi fant ikke noe i situasjonen din som gjør at hjelp må gis nå"]))
            ] } };
        } },
      { id: "activity", title: "Skal søkeren ha et krav om aktivitet?", rules: ["R18", "R17"], skipText: "Regelen om aktivitet gjelder dem under 30 år som får penger. Systemet foreslår ikke krav til andre.",
        when: (c) => n(c.v.amount) > 0 && c.f.age < 30,
        run: (c) => {
          const f = c.f, pro = [p("Søkeren er " + f.age + " år. Under 30 år er hovedregelen at det settes et krav om aktivitet.", "R18")], con = [];
          if (f.hinder === "health") con.push(p("Søkeren sier at helsen gjør aktivitet vanskelig.", "R18", "R17"));
          else if (f.hinder === "care") con.push(p("Søkeren har omsorg for små barn. Et krav må passe med det.", "R18", "R15"));
          else if (f.hinder === "active") con.push(p("Søkeren er alt i jobb, skole eller tiltak. Et nytt krav kan bli for mye.", "R18"));
          else con.push(p("Søkeren har ikke fortalt om noe som taler mot et krav. Spør før du bestemmer deg.", "R17", "R18"));
          return { result: "ask", text: "Loven sier at et krav skal settes, om ikke tungtveiende grunner taler mot det. Et menneske må finne ut hva som passer.",
            question: { text: "Hvilken aktivitet passer for søkeren?", for: pro, against: con, options: [
              opt("talk", "Møte til samtaler og lage en plan", "info", "Kravet er å møte til samtaler på Nav-kontoret og lage en plan.", { condition: "Du møter til samtaler på Nav-kontoret, og vi lager en plan sammen. Vi avtaler tid med deg." }, ["Vi må først finne ut hva som passer for deg", "Du har ønsket hjelp til å komme videre", "Kravet er lett å få til sammen med det du ellers gjør"]),
              opt("work", "Være med på kurs eller arbeidstrening", "info", "Kravet er å være med på kurs eller arbeidstrening som avtales med søkeren.", { condition: "Du er med på et kurs eller arbeidstrening. Vi finner det sammen med deg, og kravet begynner først når plassen er klar." }, ["Dette kan hjelpe deg til jobb", "Du har selv ønsket dette", "Du har mulighet til å være med nå"]),
              opt("none", "Ikke sett et krav, for tungtveiende grunner taler mot det", "info", "Det settes ikke noe krav. Tungtveiende grunner taler mot det.", { noCondition: true }, ["Helsen din gjør at et krav ikke passer nå"].concat(kids(f) || f.hinder === "care" ? ["Omsorgen for barna gjør at et krav ikke passer nå"] : [], ["Du er alt i jobb, skole eller tiltak"]))
            ] } };
        } }
    ],

    outcome: (c, run) => {
      const v = c.v, f = c.f, lines = [], add = (label, value, rules) => lines.push({ label, value, rules });
      if (v.emergencyText) add("Hjelp i dag", v.emergency ? kr(v.emergency) + (f.need === "bed" ? " og et sted å sove" : f.need === "power" ? " og strøm" : "") : "Strømmen blir ikke stengt", ["R2", "R3"]);
      if (run.status === "missing") return { title: v.emergencyText ? "Du får hjelp i dag, og vi trenger å vite litt mer" : "Vi trenger å vite litt mer", lines, partial: false };
      if (run.status === "ask") {
        const at = run.steps.find((s) => s.result === "ask");
        if (at.id === "urgent") return { title: "Et menneske må se på dette i dag", lines: [{ label: "Frist", value: "I dag, " + PROTO.day(PROTO.TODAY), rules: ["R3", "V1"] }], partial: false };
        if (run.steps.some((s) => s.id === "start" && s.result === "info")) add("Beløp å begynne med", kr(offer(c)), ["R12"]);
        return { title: at.id === "assess" ? "Klart for et menneske" : "Et menneske må vurdere dette", lines, partial: false };
      }
      if (run.status === "refused") { add("Vurdert etter", c.r.who === "no" ? "retten til hjelp" : "§ 18 og § 19", c.r.who === "no" ? ["R5"] : ["R1", "R16"]); return { title: v.emergencyText ? "Du får hjelp i dag, men ikke mer denne måneden" : "Du får ikke økonomisk sosialhjelp denne måneden", lines, partial: false }; }
      add(v.special ? "Du får" : "Du får for én måned", kr(v.amount), v.special ? ["R16"] : ["R1", "R13"]);
      if (!v.special) add("Regnestykket ga", kr(offer(c)), ["R12"]);
      if (n(v.extraCut) && !v.special) add("Ikke dekket", kr(v.extraCut), ["R1"]);
      if (n(v.rentCut)) add("Bolig og strøm som ikke er med", kr(v.rentCut), ["R8"]);
      if (v.condition) add("Krav om aktivitet", "Ja", ["R18"]);
      return { title: v.special ? "Du får hjelp i et særlig tilfelle" : "Du får økonomisk sosialhjelp", lines, partial: !!(v.special || v.limited || n(v.extraCut) || n(v.rentCut)) };
    },

    letter: (c, run) => {
      const f = c.f, v = c.v, k = kids(f);
      if (run.status === "missing") {
        const parts = helpToday(c, run);
        if (!empty(f.age) && f.age < 18) {
          parts.push(p("Vi har fått søknaden din. Du er under 18 år. Derfor vil et menneske på Nav-kontoret snakke med deg i dag. Fortell oss hva du trenger, og om det er noe som gjør det vanskelig å snakke med foreldrene dine.", "R15", "R17"));
          parts.push({ head: "Ja fra foresatte", text: "Når du er under 18 år, trenger vi som regel et ja fra foreldrene dine eller andre som har ansvar for deg. Er det ikke trygt å spørre dem, sier du det til oss. Svar innen " + PROTO.day(PROTO.addDays(PROTO.TODAY, DAYS_TO_ANSWER)) + ", eller kom innom.", rules: ["R12", "V1"] });
        } else {
          parts.push(p("Vi har fått søknaden din om penger til å leve for. For å gi deg riktig hjelp trenger vi å vite litt mer.", "R8"));
          parts.push({ head: "Dette trenger vi", text: missing(f).map((t, i, all) => (all.length > 1 ? (i + 1) + ". " : "") + t.charAt(0).toUpperCase() + t.slice(1) + ".").join(" ") + " Du trenger ikke sende noe annet nå.", rules: ["R8"].concat(k ? ["R15"] : []) });
          parts.push({ head: "Fristen", text: "Send det til oss innen " + PROTO.day(PROTO.addDays(PROTO.TODAY, DAYS_TO_ANSWER)) + ", eller fortell det på telefon eller på kontoret. Får du ikke tak i det, sier du fra. Da finner vi en løsning sammen. Du får ikke nei bare fordi et papir mangler.", rules: ["R9", "V1"] });
        }
        if (v.emergencyText || v.notUrgent) parts.push({ head: v.notUrgent ? "Hvis du er uenig i svaret om hjelp i dag" : "Hvis du er uenig i hjelpen du får i dag", text: "Du kan klage til Nav-kontoret innen tre uker fra du fikk dette brevet. Endrer vi ikke vedtaket, går klagen til statsforvalteren. " + (v.notUrgent ? "Haster det likevel, si fra med en gang." : "Er hjelpen for liten, si fra med en gang.") + " Du trenger ikke vente på svar på en klage. Du har også rett til å se papirene i saken.", rules: ["R20", "R21", "R22"] });
        parts.push({ head: "Haster det?", text: v.emergencyText ? "Tar pengene slutt før du har fått svar på resten av søknaden, tar du kontakt med en gang. Du skal ha mat og et sted å sove mens du venter." : "Mangler du mat, strøm eller et sted å sove, tar du kontakt i dag. Da hjelper vi deg først og spør om resten etterpå.", rules: ["R2", "R3"] });
        return { title: v.emergencyText ? "Hjelp i dag, og noen spørsmål om resten av søknaden" : "Vi trenger å vite litt mer", parts };
      }

      /* What the decision rests on, in plain figures. Used in both granted and refused letters. */
      const facts = () => {
        const t = ["Vi begynte med statens veiledende satser for 2026. For " + (f.household === "couple" ? "to voksne" : "deg") + (k ? " og " + kidsText(f) : "") + " er det " + kr(rates(f)) + " i måneden."];
        if (n(v.rentOk)) t.push("Så la vi til " + kr(v.rentOk) + " til bolig og strøm." + because(run, "home"));
        if (n(v.extraOk)) t.push("Vi la også til " + kr(v.extraOk) + " til de andre utgiftene du har meldt." + (n(v.extraCut) ? "" : because(run, "extra")));
        if (n(v.childAdd)) t.push("Vi la til " + kr(v.childAdd) + " til det " + (k === 1 ? "barnet" : "barna") + " trenger.");
        t.push(n(f.income) ? "Vi trakk fra inntekten din på " + kr(f.income) + "." : "Du har ikke inntekt å trekke fra denne måneden.");
        if (n(v.savingsUsed)) t.push("Vi trakk også fra " + kr(v.savingsUsed) + " av pengene du har på konto." + because(run, "savings"));
        else if (v.savingsNoEffect) t.push("Vi så også på pengene du har på konto. De endret ikke regnestykket.");
        else if (reasonOf(run, "savings")) t.push("Pengene du har på konto, er ikke trukket fra." + because(run, "savings"));
        if (n(f.childBenefit)) t.push("Barnetrygden er ikke regnet med.");
        t.push(sum(c) > 0 ? "Det gir " + kr(sum(c)) + "." : sum(c) < 0 ? "Da er inntekten " + kr(-sum(c)) + " høyere enn utgiftene i regnestykket." : n(v.savingsUsed) ? "Da dekker " + (n(f.income) ? "inntekten og " : "") + "pengene på konto utgiftene i regnestykket." : "Da er inntekten like høy som utgiftene i regnestykket.");
        return { head: "Slik har vi regnet", text: t.join(" "), rules: ["R12", "R19"].concat(n(f.childBenefit) ? ["R10"] : [], reasonOf(run, "savings") ? ["R11"] : []) };
      };
      const notCovered = () => {
        const t = [];
        if (n(v.rentCut)) t.push("Vi har ikke regnet med " + kr(v.rentCut) + " til bolig og strøm." + because(run, "home") + " Får du tak i kontrakt eller regning senere, sender du den til oss. Da ser vi på saken igjen.");
        if (n(v.extraCut) && !v.special) t.push("Du ba også om hjelp til andre utgifter. Vi dekker ikke " + kr(v.extraCut) + " av dem." + because(run, "extra"));
        return t.length ? [{ head: "Det vi ikke dekker", text: t.join(" "), rules: ["R1", "R8", "R19"] }] : [];
      };
      const childPart = () => (k && c.r.children === "info" ? [{ head: k === 1 ? "Barnet ditt" : "Barna dine", text: "Hva som er best for " + (k === 1 ? "barnet" : "barna") + ", skal veie tungt når vi avgjør saken. " + (n(v.childAdd) ? "Vi kom til at " + (k === 1 ? "barnet" : "barna") + " trenger mer enn regnestykket viste." : "Vi kom til at det " + (k === 1 ? "barnet" : "barna") + " trenger, er dekket nå.") + because(run, "children") + " Mener du at noe mangler, vil vi gjerne høre det.", rules: ["R15"] }] : []);

      if (run.status === "refused") {
        const parts = [];
        if (c.r.who === "no") {
          parts.push(p("Vi har vurdert søknaden din om penger til å leve for. Du får ikke " + (v.emergencyText ? "mer enn hjelpen vi gir deg i dag." : "økonomisk sosialhjelp nå."), "R5"));
          parts.push(...helpToday(c, run));
          parts.push({ head: "Hvorfor", text: ({ none: "Du har ikke lovlig opphold i Norge. Da har du rett til råd og veiledning, og til hjelp for en kort tid hvis du er i nød og ikke kan få et sted å bo hos staten.", visit: "Du er lovlig i Norge, men bor ikke her. Da kan du få hjelp til å leve for bare så lenge du ikke kan få hjelp hjemmefra." }[f.stay] || (f.stay === "home" ? "Registeret sier at du bor her og har lovlig opphold. " : "") + "Vi har sett på hvilken rett du har til hjelp her. En saksbehandler kom til at du har rett til råd og veiledning, men ikke til penger.") + because(run, "who"), rules: f.stay === "none" ? ["R7", "R19"] : f.stay === "visit" ? ["R6", "R19"] : ["R5", "R6", "R7", "R19"] });
        } else {
          parts.push(p("Vi har vurdert søknaden din nøye. Du får ikke " + (v.emergencyText ? "mer enn hjelpen vi gir deg i dag." : "økonomisk sosialhjelp denne måneden.") + " Vi forstår at dette kan være et tungt svar å få.", "R1"));
          parts.push(...helpToday(c, run), facts());
          parts.push({ head: "Hvorfor du ikke får penger nå", text: "Loven gir rett til hjelp når du ikke kan dekke det du trenger med egne penger eller andre ordninger. " + (sum(c) > 0 ? "Regnestykket viser et behov, men det avgjør ikke alene. " : sum(c) < 0 ? "Vi har ikke sagt nei bare fordi inntekten er over en sats. " : "") + "En saksbehandler har sett på situasjonen din og kommet til at du kan klare deg uten sosialhjelp denne måneden." + because(run, "assess"), rules: ["R1", "R13", "R19"] });
          parts.push({ head: "Om særlige tilfeller", text: "Vi kan også hjelpe i særlige tilfeller, når noen trenger det for å komme gjennom en vanskelig tid. Det har vi vurdert. Vi kom til at det ikke gjelder nå." + because(run, "special"), rules: ["R16", "R24", "R19"] });
          parts.push(...notCovered(), ...childPart());
        }
        parts.push({ head: "Dette kan vi hjelpe med", text: advice, rules: ["R23", "R3"] }, who(run), ...complain());
        return { title: v.emergencyText ? "Hjelp i dag, og svar på resten av søknaden" : "Svar på søknaden din om økonomisk sosialhjelp", parts };
      }

      const parts = [{ text: "Du får " + kr(v.amount) + " i økonomisk sosialhjelp" + (v.special ? "" : " for én måned") + ". Pengene er en støtte og ikke et lån." + (v.limited ? " Du får hjelpen for en kort tid." : ""), rules: v.special ? ["R16"] : ["R1"] }];
      parts.push(...helpToday(c, run));
      if (reasonOf(run, "who") && !v.limited) parts.push({ head: "Retten din til hjelp", text: "En saksbehandler har kommet til at du har full rett til å få saken vurdert." + because(run, "who"), rules: ["R5", "R6"] });
      parts.push(facts());
      if (v.special) {
        parts.push({ head: "Hvorfor du får hjelp likevel", text: "Etter hovedregelen i loven kan du klare deg uten sosialhjelp denne måneden." + because(run, "assess") + (n(v.extraCut) ? " Utgiften på " + kr(v.extraCut) + " er ikke med i regnestykket." + because(run, "extra") : "") + " Men kommunen kan hjelpe i særlige tilfeller. Det gjør vi nå. Du får " + kr(v.amount) + (n(v.extraCut) ? " til denne utgiften." : ".") + because(run, "special"), rules: ["R16", "R1", "R19"] });
      } else {
        parts.push({ head: "Hvorfor du får dette beløpet", text: "Satsen avgjør ikke alene. En saksbehandler har sett på hva du trenger" + (n(v.added) ? ". Du får " + kr(v.added) + " mer enn regnestykket viser." : ", og kom til at beløpet er riktig for deg denne måneden.") + because(run, "assess"), rules: ["R13", "R17", "R19"] });
      }
      parts.push(...notCovered(), ...childPart());
      if (v.limited) parts.push({ head: "For en kort tid", text: "Hjelpen er for en kort tid, ut fra hva slags opphold du har i Norge." + because(run, "who") + " Ta kontakt med oss før pengene tar slutt, så ser vi på situasjonen sammen.", rules: f.stay === "none" ? ["R7"] : f.stay === "visit" ? ["R6"] : ["R6", "R7"] });
      if (v.condition) parts.push({ head: "Dette ber vi deg om", text: "Den som er under 30 år, skal som regel ha et krav om aktivitet. Dette er kravet til deg: " + v.condition + because(run, "activity") + " Får du det ikke til, sier du fra, så finner vi noe annet som passer. Gjør du ikke dette uten god grunn, kan vi sette ned beløpet. Da får du vite om det først, og du får fortelle hvordan du ser på det.", rules: ["R18", "R17"] });
      if (v.noCondition) parts.push({ head: "Krav om aktivitet", text: "Den som er under 30 år, skal som regel ha et krav om aktivitet. Vi setter ikke noe slikt krav til deg nå." + because(run, "activity"), rules: ["R18"] });
      parts.push({ head: "Hva skjer nå", text: "Pengene betales til kontoen din. Får du ny inntekt, flytter eller får andre utgifter, sier du fra til oss. Trenger du hjelp neste måned også, søker du igjen. Vi hjelper deg med det.", rules: ["R1"] });
      parts.push(who(run), ...complain());
      return { title: "Vedtak om økonomisk sosialhjelp", parts };
    },

    cases: [
      { id: "a", title: "Klar sak", story: "Søkeren er 34 år, bor alene og har en liten deltidsjobb. Alt er vist, og systemet gjør saken helt klar, så et menneske bare har én vurdering igjen.",
        facts: { need: "ok", stay: "home", age: 34, household: "single", kids05: 0, kids610: 0, kids1117: 0, income: 4200, childBenefit: 0, savings: 640, rent: 9500, docs: "shown", extra: 0, hinder: "no" } },
      { id: "b", title: "Haster i dag", story: "En forelder alene med to barn har ikke penger til mat. Papirene mangler også, men saken går rett til et menneske før noen spør om dem.",
        facts: { need: "food", stay: "home", age: 29, household: "single", kids05: 1, kids610: 1, kids1117: 0, income: 0, childBenefit: 4000, savings: 38, rent: 11000, docs: "not_asked", extra: null, hinder: "care" } },
      { id: "c", title: "Et papir mangler", story: "Et par med et barn på 12 år har søkt, men ingen har bedt dem vise hva boligen koster. Systemet spør én gang og sier hvorfor, og ingen får nei fordi et papir mangler.",
        facts: { need: "ok", stay: "home", age: 41, household: "couple", kids05: 0, kids610: 0, kids1117: 1, income: 17000, childBenefit: 2000, savings: 900, rent: 14000, docs: "not_asked", extra: 600, hinder: "no" } },
      { id: "d", title: "Inntekten er over satsen", story: "Søkeren har mer i inntekt enn regnestykket krever, men har fått en tannlegeregning på 6 500 kr. Systemet kan ikke si nei. Prøv å svare nei hele veien, og se hva et menneske må vurdere og hva brevet sier.",
        facts: { need: "ok", stay: "home", age: 52, household: "single", kids05: 0, kids610: 0, kids1117: 0, income: 23400, childBenefit: 0, savings: 800, rent: 11200, docs: "shown", extra: 6500, hinder: "no" } }
    ],

    about: {
      figures: [
        { value: "164 300", label: "personer fikk sosialhjelp i minst én måned i 2025", source: "Nav, Arbeid og velferd, Utviklingen i sosialhjelp 2025", url: "https://arbeidogvelferd.nav.no/article/2026/10/Utviklingen-i-sosialhjelp-veksten-har-stanset-opp" },
        { value: "12,3 milliarder kr", label: "ble betalt ut i sosialhjelp i 2025", source: "Nav, Arbeid og velferd, Utviklingen i sosialhjelp 2025", url: "https://arbeidogvelferd.nav.no/article/2026/10/Utviklingen-i-sosialhjelp-veksten-har-stanset-opp" },
        { value: "58 av 68", label: "Nav-kontor brøt loven da tilsynet så på barns behov i saker om sosialhjelp", source: "Helsetilsynet, rapport 6/2024", url: "https://www.helsetilsynet.no/globalassets/opplastinger/publikasjoner/rapporter2024/helsetilsynetsrapport6_2024_nav_barnas_behov_okonomisk_stonad.pdf" },
        { value: "348 kommuner", label: "hadde digital søknad om økonomisk sosialhjelp i januar 2024", source: "Nav, Digisos", url: "https://www.nav.no/samarbeidspartner/digisos" }
      ],
      analysis: [
        p("Den som mangler mat, kan bli funnet i søknaden med en gang, og møte et menneske samme dag. Det er den viktigste gevinsten her, og den krever ikke at systemet avgjør noe.", "R2", "R3"),
        p("Søkeren kan bli spurt én gang om det som mangler, og få vite hvorfor. Systemet kan også huske å spørre om barna, selv når foreldrene ikke har søkt om noe til dem.", "R8", "R9", "R15"),
        p("Et datasystem kan også gjøre skade. Tilsynet fant sperrer som kuttet beløpet til store familier av seg selv. Derfor må reglene i systemet være åpne, og hver regel må kunne prøves.", "R14"),
        p("Et ferdig beløp på skjermen er lett å godta uten å tenke seg om. Da blir satsen et svar likevel. Kommunen bør følge med på hvor ofte saksbehandlerne gir noe annet enn regnestykket.", "R13")
      ],
      alternatives: [
        { title: "Bare nød og veiledning først", for: "Systemet finner det som haster, og gjør ikke noe annet. Det er lite å bygge, og hjelpen når fram raskt.", against: "Saksbehandlerne må fortsatt samle og regne alt selv." },
        { title: "En fast ytelse for den som bare mangler penger", for: "Stortinget kunne lage en egen ytelse med faste regler for lange og enkle behov. Da kan systemet avgjøre alene, og færre må be om hjelp hver måned.", against: "Det krever en ny lov og kan koste mer. Faste regler ser ikke det som er spesielt for den enkelte." },
        { title: "Egne familiekontakter på Nav-kontoret", for: "Én person kjenner familien og ser hele livet, også skole, helse og bolig. Noen av tilsynets funn tyder på at familier med slike kontakter fikk tettere oppfølging (rapport 6/2024).", against: "Det krever flere folk, og små kommuner har få å ta av." }
      ],
      unsure: [
        "Er det riktig at sosialtjenesteloven § 43 a ikke åpner for noen helautomatisk avgjørelse, heller ikke et rent ja?",
        "Blir vurderingen reell når systemet viser et ferdig beløp før mennesket har tenkt selv?",
        "Skal nødhjelp trekkes fra den vanlige stønaden for samme måned? Her gjør vi ikke det.",
        "Hvor går grensen mellom denne månedens barnetrygd, som ikke skal telle, og spart barnetrygd på samme konto, som kan telle?",
        "Hvor lenge kan den som ikke har lovlig opphold, få hjelp i nød, og passer et beløp for en hel måned da?",
        "Hvilke satser skal brukes når vedtaket er fra desember 2026 og pengene er til januar 2027?"
      ],
      left_out: [
        "Utregning med satsene for 2027 (de står i regel R12), og kommunenes egne satser.",
        "Lån, garanti for depositum, varer i stedet for penger, og hjelp mens søkeren venter på trygd.",
        "Kvalifiseringsprogram, som noen har rett til etter § 29, og krav om norskopplæring.",
        "Barn på samvær, ektefeller som ikke forsørger hverandre, og krav til dem over 30 år.",
        "Egne regler for asylsøkere og for flyktninger som flytter til en annen kommune.",
        "Hemmelig adresse, tolk, bekymring for et barn og vakt utenom kontortid. Det må mennesker ta seg av."
      ],
      solutions: [
        { title: "Digisos", text: "Søkeren kan søke på nett, sende papirer og følge saken. Søknaden kan hente inntekt fra Skatteetaten og bostøtte fra Husbanken når søkeren sier ja. Den avgjør ikke saken.", url: "https://www.nav.no/samarbeidspartner/digisos" }
      ]
    }
  });
  if (typeof module === "object") module.exports = { SERVICE, answer: (kind, given) => PROTO.answer(SERVICE, given) };
})();
