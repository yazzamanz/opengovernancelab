// What happens to a case, step by step. The page calls these, and so do the tests.
// Every step first asks whether it may happen now and with these answers. If not, it stops and nothing is written.
{
  const Engine = globalThis.Engine || require('./engine.js');
  const Cases = globalThis.Cases || require('./cases.js');
  const { calc, write } = Engine;

  const STAFF = 'saksbehandler', LEAD = 'saksbehandler og leder';
  const YES_NO = ['ja', 'nei'], YES_NO_UNKNOWN = ['ja', 'nei', 'vet ikke'];
  const RELATIONS = [...Engine.LISTED, 'venn', 'nabo'];
  const VOLUNTARY = {
    'prøvd': 'Frivillig hjelp er prøvd',
    'passer ikke': 'Frivillig hjelp er vurdert og passer ikke',
    'ja takk': 'Personen har sagt ja til frivillig hjelp'
  };

  const person = (role, reason) => ({ role, reason });
  const system = {};
  const stopUnless = (ok, why) => { if (!ok) throw new Error(why); };
  const oneOf = (value, options, what) => stopUnless(options.includes(value), 'Svar mangler eller er ugyldig: ' + what);
  const rightTime = (c, date) => {
    stopUnless(Engine.isDate(date), 'Datoen er ugyldig');
    stopUnless(!c.last || date >= c.last, 'Datoen er før forrige steg');
    stopUnless(!c.closed, 'Saken er avsluttet');
  };

  // The fixed reasons a decision can have. Only those that fit the answers in the case can be chosen.
  const REASONS = [
    { id: 'health', outcome: 'fremme', text: 'Helsen er i alvorlig fare, og frivillig hjelp er ikke nok.', fits: c => c.section === '10-2' },
    { id: 'unborn', outcome: 'fremme', text: 'Barnet kan bli født med skade, og frivillig hjelp er ikke nok.', fits: c => c.section === '10-3' },
    { id: 'accepted', outcome: 'frivillig', text: 'Personen har sagt ja til frivillig hjelp.', fits: c => c.voluntary === 'ja takk' },
    { id: 'not_met', outcome: 'frivillig', text: 'Ikke alle vilkårene i loven er oppfylt.', fits: (c, met) => !met },
    { id: 'more_time', outcome: 'frivillig', text: 'Frivillig hjelp bør få virke lenger først.', fits: () => true }
  ];
  const conditionIds = c => Engine.CONDITIONS[c.section].map(x => x.id);
  const allMet = (c, conditions) => conditionIds(c).every(id => conditions[id] === 'ja');
  const reasonsFor = (c, f) => REASONS.filter(r => r.outcome === f.outcome && r.fits(c, allMet(c, f.conditions || {})));

  const judged = (c, f) => {
    conditionIds(c).forEach(id => oneOf((f.conditions || {})[id], YES_NO_UNKNOWN, 'vilkårene'));
    return { section: c.section, voluntary: c.voluntary, conditions: f.conditions };
  };

  // c = the case, date = today, f = the answers of the staff.
  const steps = {
    receive(c, log, date) {
      const r = c.report;
      rightTime(c, date);
      stopUnless(!c.received, 'Meldingen er allerede mottatt');
      oneOf(r.danger_now, [true, false], 'fare for liv');
      stopUnless(calc.intake(r).goes_on, 'Skjemaet stopper: fare for liv');
      oneOf(r.relation, RELATIONS, 'relasjon');
      oneOf(r.named_by_person, [true, false], 'om personen har sagt hvem som er pårørende');
      oneOf(r.here, YES_NO_UNKNOWN, 'hvor personen er');
      stopUnless(r.here !== 'nei', 'Saken hører til i en annen kommune');
      oneOf(r.pregnant, YES_NO_UNKNOWN, 'gravid');
      oneOf(r.children, YES_NO_UNKNOWN, 'barn i hjemmet');
      c.received = c.last = date;
      write(log, { id: c.id, date, step: 1,
        rules: { R01: system, R02: system, R05: system, R06: system, R10: system },
        calculations: [['intake', { danger_now: r.danger_now }], ['first_look', { received: date }]] });
    },

    // f: {is_relative, urgent, children}
    look(c, log, date, f) {
      rightTime(c, date);
      stopUnless(c.received && !c.looked, 'Meldingen er ikke klar for første vurdering');
      oneOf(f.is_relative, YES_NO, 'pårørende');
      oneOf(f.urgent, YES_NO, 'hastegrad');
      const childrenPossible = c.report.children !== 'nei';
      if (childrenPossible) oneOf(f.children, YES_NO, 'barnevernet');
      const pregnant = { pregnant: c.report.pregnant }, track = calc.track(pregnant);
      c.looked = c.last = date;
      c.is_relative = f.is_relative === 'ja';
      c.urgent = f.urgent === 'ja';
      c.section = track.section;
      const rules = {
        R03: person(STAFF, c.is_relative ? 'Bekreftet som pårørende' : 'Er ikke pårørende'),
        R07: person(STAFF, c.urgent ? 'Saken haster' : 'Saken haster ikke mer enn vanlig')
      };
      if (!c.is_relative) rules.R04 = person(STAFF, 'Kommunen ser på saken på eget initiativ');
      if (track.first_in_line) rules.R08 = person(STAFF, 'Personen er eller kan være gravid');
      if (childrenPossible) rules.R09 = person(STAFF, f.children === 'ja' ? 'Barnevernet får melding' : 'Vurdert, ikke grunn til å melde');
      const relative = { relation: c.report.relation, named_by_person: c.report.named_by_person };
      write(log, { id: c.id, date, step: 2, rules, calculations: [['relative', relative], ['track', pregnant]] });
    },

    // f: {voluntary, agreed}
    investigate(c, log, date, f) {
      rightTime(c, date);
      stopUnless(c.looked && !c.investigated, 'Første vurdering mangler, eller undersøkelsene er alt ferdige');
      oneOf(f.voluntary, Object.keys(VOLUNTARY), 'frivillig hjelp');
      oneOf(f.agreed, YES_NO, 'avtalt tvang');
      c.investigated = c.last = date;
      c.voluntary = f.voluntary;
      const reason = `${VOLUNTARY[f.voluntary]}. § 10-4 er vurdert: ${f.agreed === 'ja' ? 'passer' : 'passer ikke'}`;
      write(log, { id: c.id, date, step: 3, rules: { R12: person(STAFF, reason) } });
    },

    // f: {conditions, harm}
    temporary(c, log, date, f) {
      rightTime(c, date);
      stopUnless(c.investigated && !c.decided && !c.temporary, 'Et midlertidig vedtak er ikke aktuelt nå');
      const given = { ...judged(c, f), serious_harm_if_waiting: f.harm };
      stopUnless(calc.temporary_decision(given).allowed, 'Vilkårene for midlertidig vedtak mangler');
      c.temporary = c.last = date;
      write(log, { id: c.id, date, step: 8,
        rules: { R13: person(LEAD, 'Alle vilkårene er oppfylt, og det kan gjøre stor skade å vente på nemnda'), R15: system },
        calculations: [['temporary_decision', given]] });
    },

    // f: {conditions, outcome, reason}
    decide(c, log, date, f) {
      rightTime(c, date);
      stopUnless(c.investigated && !c.decided, 'Undersøkelsene mangler, eller saken er alt avgjort');
      oneOf(f.outcome, ['fremme', 'frivillig'], 'hva kommunen vil gjøre');
      const given = judged(c, f), toBoard = f.outcome === 'fremme';
      stopUnless(!toBoard || calc.propose(given).allowed, 'Et vilkår mangler');
      const reason = reasonsFor(c, f).find(r => r.id === f.reason);
      stopUnless(reason, 'Begrunnelsen mangler eller passer ikke');
      c.decided = c.last = date;
      c.outcome = f.outcome;
      const rules = {
        R13: person(LEAD, allMet(c, f.conditions) ? 'Alle vilkårene er oppfylt' : 'Ikke alle vilkårene er oppfylt'),
        R14: person(LEAD, reason.text)
      }, calculations = [];
      if (toBoard) calculations.push(['propose', given]);
      if (toBoard && c.temporary) {
        rules.R15 = system;
        calculations.push(['temporary', { decided: c.temporary, sent: date, today: date }]);
      }
      write(log, { id: c.id, date, step: 4, rules, calculations });
    },

    // f: {consent}. Only asked when the sender is a relative: no one else is told the outcome in any case.
    answer(c, log, date, f) {
      rightTime(c, date);
      stopUnless(c.decided && !c.answered, 'Saken er ikke utredet, eller svaret er alt sendt');
      if (c.is_relative) oneOf(f.consent, YES_NO, 'samtykke');
      c.answered = c.last = date;
      c.consent = c.is_relative && f.consent === 'ja';
      const rules = { R17: system, R18: system, R19: system };
      if (c.is_relative) rules.R16 = system;
      write(log, { id: c.id, date, step: 5, rules, calculations: [['answer', { is_relative: c.is_relative, consent: c.consent }]] });
    },

    interim(c, log, date) {
      rightTime(c, date);
      stopUnless(c.received && !c.answered && !c.interim, 'Foreløpig svar er ikke aktuelt');
      c.interim = c.last = date;
      write(log, { id: c.id, date, step: 7, rules: { R11: system },
        calculations: [['interim', { received: c.received, today: date, answered: false }]] });
    },

    close(c, log, date) {
      rightTime(c, date);
      const given = { is_relative: c.is_relative, decided: Boolean(c.decided), answered: Boolean(c.answered) };
      stopUnless(calc.close(given).allowed, 'Saken kan ikke avsluttes: avgjørelsen eller svaret mangler');
      c.closed = c.last = date;
      write(log, { id: c.id, date, step: 6, rules: c.answered && c.is_relative ? { R16: system } : {}, calculations: [['close', given]] });
    }
  };

  const FIRST_DAY = '2027-01-11';
  const copy = v => JSON.parse(JSON.stringify(v));
  const open = example => ({ ...copy(example), f: {} });
  const byId = id => open(Cases.find(c => c.id === id));

  // Plays cases from report to end with the example's own answers. days: which day each step happens, counted from the first.
  const DAYS = { receive: 0, look: 1, investigate: 2, temporary: 3, decide: 9, answer: 10, close: 10 };
  const play = (cases, days = {}) => {
    const log = [], order = Object.entries({ ...DAYS, ...days }).sort((a, b) => a[1] - b[1]);
    order.forEach(([step, day]) => cases.forEach(c => {
      if (step === 'temporary' && c.staff.harm !== 'ja') return;
      steps[step](c, log, Engine.addDays(FIRST_DAY, day), c.staff);
    }));
    return log;
  };

  // Faults to plant in a copy of a log, to see that the check finds them. Each returns false when the log has nothing to spoil.
  const relink = log => log.forEach((r, i) => {
    r.previous = i ? log[i - 1].hash : null;
    r.hash = Engine.fingerprint(r);
  });
  const recordOf = (log, step) => log.find(r => r.steps[0] === step);
  const spoilDecision = change => log => {
    const record = recordOf(log, 4);
    if (!record) return false;
    change(record.rules.find(r => r.rule === 'R14'));
    relink(log);
  };
  const remove = (step, before) => log => {
    const at = log.findIndex((r, i) => r.steps[0] === step && log.some((x, j) => j > i && x.id === r.id && x.steps[0] === before));
    if (at < 0) return false;
    log.splice(at, 1);
  };
  const FAULTS = {
    altered: { text: 'En dato endres i skjul', plant: log => { log[0].happened_on = '2026-12-01'; } },
    out_of_order: { text: 'En post fjernes', plant: remove(3, 4) },
    went_ahead: { text: 'Svaret til den pårørende fjernes, og sporene skjules', plant: log => remove(5, 6)(log) !== false && relink(log) },
    system_judged: { text: 'Systemet avgjør i stedet for et menneske', plant: spoilDecision(r => { r.decided_by = 'system'; }) },
    no_role: { text: 'Rollen til den som avgjorde, slettes', plant: spoilDecision(r => { delete r.role; }) },
    no_reason: { text: 'Begrunnelsen slettes', plant: spoilDecision(r => { delete r.reason; }) },
    rule_left_out: { text: 'En regel utelates', plant: log => { log[0].rules.pop(); relink(log); } },
    wrong_sum: { text: 'En frist flyttes', plant: log => { log[0].calculations[1].result.due = '2027-02-01'; relink(log); } }
  };
  // Returns a spoiled copy, or null when the fault cannot be made in this log.
  const spoil = (log, code) => {
    const spoiled = copy(log);
    return spoiled.length && FAULTS[code].plant(spoiled) !== false ? spoiled : null;
  };

  // For the tests: plays one case and lists the kinds of fault the check finds.
  const playedCase = ({ case: id, days, fault }) => {
    const log = play([byId(id)], days);
    return { found: [...new Set(Engine.check(fault ? spoil(log, fault) : log).map(x => x.code))].sort() };
  };
  // For the tests: takes steps in any order, with other answers than the example's, until one is stopped.
  const trySteps = ({ case: id, report, steps: wanted }) => {
    const c = byId(id), log = [];
    Object.assign(c.report, report);
    for (const [step, day, answers] of wanted) {
      try {
        steps[step](c, log, Number.isInteger(day) ? Engine.addDays(FIRST_DAY, day) : day, { ...c.staff, ...answers });
      } catch (e) {
        return { written: log.length, stopped: e.message };
      }
    }
    return { written: log.length, stopped: null };
  };

  const Flow = { steps, reasonsFor, play, open, spoil, FAULTS, FIRST_DAY, RELATIONS, VOLUNTARY, playedCase, trySteps };
  globalThis.Flow = Flow;
  if (typeof module === 'object') module.exports = Flow;
}
