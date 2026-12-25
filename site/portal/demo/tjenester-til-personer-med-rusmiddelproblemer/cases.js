// Four invented cases. Nobody here exists, and nobody has a name: only a role and a letter.
// report = what the relative answered. staff = the answers the example gives when the municipality handles the case.
{
  const Cases = [
    { id: 'EKSEMPEL-1', short: 'Mor melder om voksen sønn', teaches: 'Vilkårene er oppfylt, og saken går til nemnda.',
      relative: 'Pårørende A', person: 'Person A', age: 26,
      report: { danger_now: false, relation: 'forelder', named_by_person: false, here: 'ja', pregnant: 'nei', children: 'nei', tried: 'ja', knows: 'ja' },
      worry: 'Han har ruset seg nesten hver dag i over tre år. I høst ble han funnet bevisstløs to ganger. Han spiser lite og har mistet leiligheten. Han har vært til behandling to ganger og gått etter få dager.',
      staff: { is_relative: 'ja', urgent: 'ja', children: 'nei', voluntary: 'prøvd', agreed: 'nei',
        conditions: { lasting: 'ja', danger: 'ja', help: 'ja' }, harm: 'nei', outcome: 'fremme', reason: 'health', consent: 'ja' } },
    { id: 'EKSEMPEL-2', short: 'Søster melder om gravid', teaches: 'Det haster. Et midlertidig vedtak gir to uker på å sende saken.',
      relative: 'Pårørende B', person: 'Person B', age: 31,
      report: { danger_now: false, relation: 'søsken', named_by_person: true, here: 'ja', pregnant: 'ja', children: 'ja', tried: 'ja', knows: 'nei' },
      worry: 'Hun er gravid i femte måned og ruser seg flere ganger i uken. Hun møter ikke til jordmor lenger. Hun har en gutt på fire år som bor hos henne.',
      staff: { is_relative: 'ja', urgent: 'ja', children: 'ja', voluntary: 'prøvd', agreed: 'nei',
        conditions: { pregnant: 'ja', harm: 'ja', help: 'ja' }, harm: 'ja', outcome: 'fremme', reason: 'unborn', consent: 'nei' } },
    { id: 'EKSEMPEL-3', short: 'Datter melder om far', teaches: 'Frivillig hjelp er nok. Faren vil ikke at datteren får vite mer.',
      relative: 'Pårørende C', person: 'Person C', age: 63,
      report: { danger_now: false, relation: 'barn', named_by_person: false, here: 'ja', pregnant: 'nei', children: 'nei', tried: 'vet ikke', knows: 'nei' },
      worry: 'Han har drukket mye siden han ble alene i fjor. Han tar ikke telefonen, og naboen har sett ham falle i trappen. Jeg er redd for at han blir liggende.',
      staff: { is_relative: 'ja', urgent: 'nei', children: 'nei', voluntary: 'ja takk', agreed: 'nei',
        conditions: { lasting: 'nei', danger: 'ja', help: 'nei' }, harm: 'nei', outcome: 'frivillig', reason: 'accepted', consent: 'nei' } },
    { id: 'EKSEMPEL-4', short: 'Nabo melder', teaches: 'En nabo er vanligvis ikke pårørende. Kommunen ser på saken likevel.',
      relative: 'Nabo D', person: 'Person D', age: 45,
      report: { danger_now: false, relation: 'nabo', named_by_person: false, here: 'ja', pregnant: 'vet ikke', children: 'vet ikke', tried: 'vet ikke', knows: 'nei' },
      worry: 'Jeg ser henne ruset i oppgangen nesten hver kveld. Hun har blitt veldig tynn. Jeg vet ikke om hun har familie.',
      staff: { is_relative: 'nei', urgent: 'nei', children: 'nei', voluntary: 'ja takk', agreed: 'nei',
        conditions: { lasting: 'ja', danger: 'ja', help: 'nei' }, harm: 'nei', outcome: 'frivillig', reason: 'accepted' } }
  ];
  globalThis.Cases = Cases;
  if (typeof module === 'object') module.exports = Cases;
}
