// The rules behind the demo. One row per rule, with the words it rests on.
// kind: lov = the law says so. veileder = Helsedirektoratet says so. valg = our own choice, no source decides it.
// who: person = a member of staff must decide. system = the program may do it alone.
// choice: the part of a rule that is our own choice although the rule itself has a source.
// The rules were written by AI and no professional has checked them. The quotes are word for word from the source.
{
  const HOL = 'https://lovdata.no/lov/2011-06-24-30/§';
  const GUIDE = 'https://helsedirektoratet.no/veiledere/tvang-overfor-personer-med-rusmiddelproblemer';
  const RELATIVES = 'https://www.helsedirektoratet.no/veiledere/parorendeveileder/involvere-parorende-i-utredning-behandling-og-oppfolging-av-pasient-eller-bruker/involvering-av-parorende-ved-vedtak-om-tvang/involver-parorende-ved-tvangstiltak-overfor-rusmiddelavhengige';
  const BERGEN = 'https://www.bergen.kommune.no/innbyggerhjelpen/helse-og-omsorg/rusavhengighet/hjelp-ved-rusavhengighet/bekymringsmelding-ved-omfattende-og-alvorlig-rusbruk-hos-gravide-og-andre';
  const hol = (n, quote) => ({ name: 'Helse- og omsorgstjenesteloven § ' + n, url: HOL + n, quote });
  const guide = (page, quote) => ({ name: 'Veileder om tvangstiltak, side ' + page, url: GUIDE, quote });
  const relatives = quote => ({ name: 'Pårørendeveilederen', url: RELATIVES, quote });

  const list = [
    { id: 'R01', kind: 'lov', who: 'system', title: 'Hver melding skal undersøkes',
      text: 'Systemet tar imot meldingen og lager en sak med en gang. Ingen melding kan slettes eller legges bort uten at noen har sett på den.',
      sources: [hol('10-1', 'Kommunene skal ved melding fra pårørende om omfattende rusmiddelmisbruk foreta de nødvendige undersøkelser i saken')] },
    { id: 'R02', kind: 'valg', who: 'system', title: 'Fare for liv stopper skjemaet',
      text: 'Svarer den pårørende at det er fare for liv nå, stopper skjemaet og viser 113. Loven sier ikke dette. Bergen gjør det samme på siden sin.',
      sources: [{ name: 'Bergen kommunes side om melding', url: BERGEN, quote: 'Ved akutt fare for liv og helse ring 113.' }] },
    { id: 'R03', kind: 'lov', who: 'person', title: 'Hvem som er pårørende',
      text: 'Det er den personen selv oppgir. Kan ikke personen si det, går loven gjennom en liste fra ektefelle til verge. Systemet gjetter ut fra relasjonen, og en ansatt bekrefter.',
      sources: [hol('10-1', 'En persons pårørende etter første ledd er den som er definert som pårørende i pasient- og brukerrettighetsloven § 1-3 bokstav b.'),
        { name: 'Pasient- og brukerrettighetsloven § 1-3', url: 'https://lovdata.no/lov/1999-07-02-63/§1-3', quote: 'den pasienten eller brukeren oppgir som pårørende og nærmeste pårørende' }] },
    { id: 'R04', kind: 'veileder', who: 'person', title: 'En venn eller nabo blir også hørt',
      text: 'Melder noen som ikke er pårørende, gjelder ikke plikten i § 10-1. Kommunen bør likevel se på saken på eget initiativ.',
      sources: [guide('33–34', 'Kommunen bør også på eget initiativ iverksette en utredning hos personer med omfattende rusmiddelbruk')] },
    { id: 'R05', kind: 'veileder', who: 'system', title: 'Kommunen der personen er nå, har saken',
      text: 'Det er oppholdsstedet som teller, ikke hvor personen er folkeregistrert.',
      sources: [guide('34', 'Tvangssaker skal fremmes av den kommunen hvor vedkommende oppholder seg')] },
    { id: 'R06', kind: 'valg', who: 'system', title: 'Melderen får vite at personen kan se meldingen',
      text: 'Loven gir den saken gjelder, rett til å se dokumentene, med noen unntak. Loven sier ikke at skjemaet må fortelle det. Vi har valgt å si det før meldingen sendes, og lover ikke at navnet holdes skjult.',
      sources: [{ name: 'Forvaltningsloven § 18', url: 'https://lovdata.no/lov/1967-02-10/§18', quote: 'En part har rett til å gjøre seg kjent med sakens dokumenter' },
        { name: 'Forvaltningsloven § 19', url: 'https://lovdata.no/lov/1967-02-10/§19', quote: 'av hensyn til hans helse eller hans forhold til personer som står ham nær' }] },
    { id: 'R07', kind: 'veileder', who: 'person', title: 'Hvor mye det haster',
      text: 'En ansatt vurderer om saken haster, og om det kan være grunnlag for et midlertidig vedtak.',
      sources: [guide('33–34', 'Ved vurdering av meldingen må kommunen også vurdere hastegrad')] },
    { id: 'R08', kind: 'veileder', who: 'person', title: 'Gravide går først',
      text: 'Sier meldingen at personen er gravid, eller kan være det, skal den ikke ligge.',
      choice: 'Saken står øverst i listen, også når melderen ikke vet om personen er gravid.',
      sources: [guide('34', 'Kommunen må derfor ikke bruke unødig lang tid på utredning og utprøving av frivillige tiltak.')] },
    { id: 'R09', kind: 'lov', who: 'person', title: 'Barn i hjemmet',
      text: 'Bor det barn sammen med personen, må en ansatt vurdere om barnevernet skal få melding. Systemet minner om det, men melder ikke selv.',
      sources: [{ name: 'Barnevernsloven § 13-2', url: 'https://lovdata.no/lov/2021-06-18-97/§13-2', quote: 'skal uten hinder av taushetsplikt melde fra til barnevernstjenesten uten ugrunnet opphold' }] },
    { id: 'R10', kind: 'valg', who: 'system', title: 'Noen ser på meldingen innen tre virkedager',
      text: 'Loven har ingen frist i dager, bare at saken ikke skal ligge uten grunn. Tre virkedager er fristen Bergen har satt for seg selv. Hver kommune må velge sin.',
      sources: [{ name: 'Forvaltningsloven § 11 a', url: 'https://lovdata.no/lov/1967-02-10/§11a', quote: 'skal forberede og avgjøre saken uten ugrunnet opphold' },
        { name: 'Bergen kommunes side om melding', url: BERGEN, quote: 'innen 3 virkedager' }] },
    { id: 'R11', kind: 'lov', who: 'system', title: 'Tar det lang tid, får melderen beskjed',
      text: 'Loven krever et foreløpig svar når saken drar ut. For saker som gjelder enkeltvedtak, er grensen én måned. Om den gjelder her, er ikke klart.',
      choice: 'Vi bruker én måned.',
      sources: [{ name: 'Forvaltningsloven § 11 a', url: 'https://lovdata.no/lov/1967-02-10/§11a', quote: 'snarest mulig gi et foreløpig svar' }] },
    { id: 'R12', kind: 'veileder', who: 'person', title: 'Frivillig hjelp først',
      text: 'Frivillig hjelp må være prøvd, eller noen må ha vurdert at den ikke passer. Opphold med avtalt tvang (§ 10-4) skal også vurderes.',
      sources: [guide('34', 'Frivillige tiltak må være prøvd eller vurdert som ikke hensiktsmessig før det fremmes sak'),
        guide('34', 'Det bør også vurderes om avtalt tvang i henhold til § 10-4 kan være et egnet alternativ.')] },
    { id: 'R13', kind: 'lov', who: 'person', title: 'Alle vilkårene må være oppfylt',
      text: 'Systemet viser vilkårene ett for ett og sperrer for å sende saken til nemnda hvis ett mangler. Om et vilkår er oppfylt, avgjør en ansatt.',
      sources: [hol('10-2', 'Dersom noen utsetter sin fysiske eller psykiske helse for fare ved omfattende og vedvarende misbruk, og dersom hjelpetiltak ikke er tilstrekkelig'),
        hol('10-3', 'dersom misbruket er av en slik art at det er overveiende sannsynlig at barnet vil bli født med skade, og dersom hjelpetiltak ikke er tilstrekkelig')] },
    { id: 'R14', kind: 'lov', who: 'person', title: 'Et menneske avgjør om saken går til nemnda',
      text: 'Kommunen vurderer og foreslår. Barneverns- og helsenemnda vedtar. Systemet kommer aldri med et forslag til svar.',
      sources: [hol('10-1', 'vurdere om det skal fremmes sak etter §§ 10-2 eller 10-3'),
        hol('10-2', 'Vedtak etter første ledd skal treffes av barneverns- og helsenemnda.')] },
    { id: 'R15', kind: 'lov', who: 'system', title: 'Midlertidig vedtak faller bort etter to uker',
      text: 'Har kommunen tatt et midlertidig vedtak, teller systemet ned. Saken må være sendt til nemnda innen to uker.',
      sources: [hol('10-2', 'Dersom saken ikke er sendt til nemnda innen denne fristen, faller vedtaket bort.')] },
    { id: 'R16', kind: 'lov', who: 'system', title: 'Den pårørende skal ha svar',
      text: 'Saken kan ikke avsluttes før den pårørende har fått beskjed om at den er utredet.',
      sources: [hol('10-1', 'Når saken er utredet, skal den pårørende ha tilbakemelding om dette.')] },
    { id: 'R17', kind: 'veileder', who: 'system', title: 'Hva svaret kan si',
      text: 'Hva kommunen kom fram til, står bare i svaret hvis personen har sagt ja til det. Ellers sier svaret at saken er ferdig utredet, og ikke mer om personen.',
      choice: 'Kildene er ikke enige om dette. Vi følger den strengeste.',
      sources: [relatives('Informasjon om resultatet og vurderinger krever samtykke fra den det gjelder.'),
        hol('12-1', 'Enhver som utfører tjeneste eller arbeid etter denne loven, har taushetsplikt')] },
    { id: 'R18', kind: 'veileder', who: 'system', title: 'Den pårørende får tilbud om støtte',
      text: 'Svaret sier hvor den pårørende selv kan få hjelp, uansett hva kommunen kom fram til.',
      sources: [relatives('Pårørende må få støtte ved behov og gis informasjon om aktuelle hjelpetilbud')] },
    { id: 'R19', kind: 'veileder', who: 'system', title: 'Svaret sier at det ikke kan klages på',
      text: 'Den pårørende er ikke part i saken. Det bør stå i svaret, så ingen venter på en klagerett de ikke har.',
      sources: [guide('107', 'Avgjørelsen kan ikke påklages.'), guide('64', 'er ikke familie og andre pårørende part i saken')] }
  ];

  // Which rules every record of a step must account for. always = those that apply in every case.
  const steps = {
    1: { name: 'Meldingen kommer inn', rules: ['R01', 'R02', 'R05', 'R06', 'R10'], always: ['R01', 'R02', 'R05', 'R06', 'R10'] },
    2: { name: 'Første vurdering', rules: ['R03', 'R04', 'R07', 'R08', 'R09'], always: ['R03', 'R07'] },
    3: { name: 'Undersøkelser', rules: ['R12'], always: ['R12'] },
    4: { name: 'Avgjørelse', rules: ['R13', 'R14', 'R15'], always: ['R13', 'R14'] },
    5: { name: 'Svar til den pårørende', rules: ['R16', 'R17', 'R18', 'R19'], always: ['R17', 'R18', 'R19'] },
    6: { name: 'Saken avsluttes', rules: ['R16'], always: [] },
    7: { name: 'Foreløpig svar', rules: ['R11'], always: ['R11'] },
    8: { name: 'Midlertidig vedtak', rules: ['R13', 'R15'], always: ['R13', 'R15'] }
  };
  const Rules = { list, steps, byId: Object.fromEntries(list.map(r => [r.id, r])) };
  globalThis.Rules = Rules;
  if (typeof module === 'object') module.exports = Rules;
}
