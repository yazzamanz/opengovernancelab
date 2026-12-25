// The rules as code, the log and the check of the log. No page, no storage, no network.
// The same file runs in the page and in the tests: Engine.answer(kind, given) answers every case in tests.json.
{
  const Rules = globalThis.Rules || require('./rules.js');

  // Dates are plain YYYY-MM-DD strings, counted in UTC so that no clock change moves a deadline.
  const text = d => d.toISOString().slice(0, 10);
  const isDate = d => {
    if (typeof d !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(d)) return false;
    const x = new Date(d + 'T00:00:00Z');
    return !Number.isNaN(x.getTime()) && text(x) === d;
  };
  const parse = d => {
    if (!isDate(d)) throw new Error('Ikke en gyldig dato: ' + d);
    return new Date(d + 'T00:00:00Z');
  };
  const addDays = (d, n) => {
    const x = parse(d);
    x.setUTCDate(x.getUTCDate() + n);
    return text(x);
  };
  // The same day next month, or the last day when next month is shorter.
  const addMonth = d => {
    const x = parse(d), y = x.getUTCFullYear(), m = x.getUTCMonth();
    const lastDay = new Date(Date.UTC(y, m + 2, 0)).getUTCDate();
    return text(new Date(Date.UTC(y, m + 1, Math.min(x.getUTCDate(), lastDay))));
  };
  // Easter Sunday in the Gregorian calendar (the method of Meeus, Jones and Butcher).
  const easter = y => {
    const a = y % 19, b = Math.floor(y / 100), c = y % 100, d = Math.floor(b / 4), e = b % 4;
    const g = Math.floor((8 * b + 13) / 25), h = (19 * a + b - d - g + 15) % 30;
    const i = Math.floor(c / 4), k = c % 4, l = (32 + 2 * e + 2 * i - h - k) % 7;
    const m = Math.floor((a + 11 * h + 19 * l) / 433);
    const month = Math.floor((h + l - 7 * m + 90) / 25);
    const day = (h + l - 7 * m + 33 * month + 19) % 32;
    return text(new Date(Date.UTC(y, month - 1, day)));
  };
  const FIXED_HOLIDAYS = ['01-01', '05-01', '05-17', '12-25', '12-26'];
  const DAYS_FROM_EASTER = [-3, -2, 1, 39, 50]; // Maundy Thursday, Good Friday, Easter Monday, Ascension, Whit Monday
  const isWorkday = d => {
    const x = parse(d), weekday = x.getUTCDay();
    if (weekday === 0 || weekday === 6 || FIXED_HOLIDAYS.includes(d.slice(5))) return false;
    const sunday = easter(x.getUTCFullYear());
    return !DAYS_FROM_EASTER.some(n => addDays(sunday, n) === d);
  };
  const addWorkdays = (d, n) => {
    while (n > 0) {
      d = addDays(d, 1);
      if (isWorkday(d)) n--;
    }
    return d;
  };

  // The relations the act lists. Others can still be relatives if the person says so.
  const LISTED = ['ektefelle', 'samboer', 'barn', 'forelder', 'søsken', 'besteforelder', 'annen familie', 'verge'];

  const CONDITIONS = {
    '10-2': [
      { id: 'lasting', text: 'Rusbruken er omfattende og har vart lenge' },
      { id: 'danger', text: 'Den setter fysisk eller psykisk helse i fare' },
      { id: 'help', text: 'Frivillig hjelp er ikke nok' }
    ],
    '10-3': [
      { id: 'pregnant', text: 'Personen er gravid og rusavhengig' },
      { id: 'harm', text: 'Det er overveiende sannsynlig at barnet blir født med skade' },
      { id: 'help', text: 'Frivillig hjelp er ikke nok' }
    ]
  };

  const allowedWhenNothingIs = missing => ({ allowed: missing.length === 0, missing });
  const calc = {
    // Can the form go on, or must it show 113?
    intake: g => ({ goes_on: g.danger_now === false }),
    // A first guess for the staff to confirm. Never a refusal.
    relative: g => ({ presumed: g.named_by_person === true || LISTED.includes(g.relation) }),
    // Which section the staff look at first.
    track: g => ({
      section: g.pregnant === 'ja' ? '10-3' : '10-2',
      first_in_line: g.pregnant === 'ja' || g.pregnant === 'vet ikke'
    }),
    first_look: g => ({ due: addWorkdays(g.received, 3) }),
    interim: g => {
      const due = addMonth(g.received);
      return { due, needed: g.today > due && !g.answered };
    },
    // The case can go to the board only when every condition is met and voluntary help is dealt with.
    propose: g => {
      if (!CONDITIONS[g.section]) throw new Error('Ukjent paragraf: ' + g.section);
      const missing = CONDITIONS[g.section].map(c => c.id).filter(id => (g.conditions || {})[id] !== 'ja');
      if (g.voluntary !== 'prøvd' && g.voluntary !== 'passer ikke') missing.push('voluntary');
      return allowedWhenNothingIs(missing);
    },
    // A temporary decision needs the ordinary conditions and that waiting would do serious harm.
    temporary_decision: g => {
      const missing = calc.propose(g).missing;
      if (g.serious_harm_if_waiting !== 'ja') missing.push('serious_harm_if_waiting');
      return allowedWhenNothingIs(missing);
    },
    temporary: g => {
      const due = addDays(g.decided, 14);
      return { due, lapsed: (g.sent || g.today) > due };
    },
    // What the answer to the relative may contain.
    answer: g => ({
      investigated: true,
      outcome: g.is_relative === true && g.consent === true,
      no_appeal: true,
      support: true
    }),
    close: g => {
      const missing = [];
      if (!g.decided) missing.push('decision');
      if (g.is_relative !== false && !g.answered) missing.push('answer');
      return allowedWhenNothingIs(missing);
    }
  };

  // SHA-256 (FIPS 180-4), written out because the browser's own can only be used with waiting.
  // The constants are the fractions of the square roots (START) and cube roots (ROUND) of the first primes.
  const START = [], ROUND = [];
  const fraction = x => ((x - Math.floor(x)) * 2 ** 32) | 0;
  for (let n = 2; ROUND.length < 64; n++) {
    let prime = true;
    for (let f = 2; f * f <= n; f++) if (n % f === 0) prime = false;
    if (!prime) continue;
    if (START.length < 8) START.push(fraction(Math.sqrt(n)));
    ROUND.push(fraction(Math.cbrt(n)));
  }
  const turn = (x, n) => (x >>> n) | (x << (32 - n));
  const sha256 = message => {
    const bytes = Array.from(new TextEncoder().encode(message)), bits = bytes.length * 8;
    bytes.push(0x80);
    while (bytes.length % 64 !== 56) bytes.push(0);
    for (let i = 7; i >= 0; i--) bytes.push(Math.floor(bits / 2 ** (8 * i)) & 255);
    const hash = START.slice(), w = [];
    for (let p = 0; p < bytes.length; p += 64) {
      for (let i = 0; i < 16; i++) {
        const at = p + 4 * i;
        w[i] = (bytes[at] << 24) | (bytes[at + 1] << 16) | (bytes[at + 2] << 8) | bytes[at + 3];
      }
      for (let i = 16; i < 64; i++) {
        const s0 = turn(w[i - 15], 7) ^ turn(w[i - 15], 18) ^ (w[i - 15] >>> 3);
        const s1 = turn(w[i - 2], 17) ^ turn(w[i - 2], 19) ^ (w[i - 2] >>> 10);
        w[i] = (w[i - 16] + s0 + w[i - 7] + s1) | 0;
      }
      let [a, b, c, d, e, f, g, h] = hash;
      for (let i = 0; i < 64; i++) {
        const t1 = (h + (turn(e, 6) ^ turn(e, 11) ^ turn(e, 25)) + ((e & f) ^ (~e & g)) + ROUND[i] + w[i]) | 0;
        const t2 = ((turn(a, 2) ^ turn(a, 13) ^ turn(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) | 0;
        [h, g, f, e, d, c, b, a] = [g, f, e, (d + t1) | 0, c, b, a, (t1 + t2) | 0];
      }
      [a, b, c, d, e, f, g, h].forEach((v, i) => { hash[i] = (hash[i] + v) | 0; });
    }
    return hash.map(v => (v >>> 0).toString(16).padStart(8, '0')).join('');
  };

  // The same content always gives the same text, whatever order the fields were written in.
  const canonical = v => {
    if (Array.isArray(v)) return '[' + v.map(canonical).join(',') + ']';
    if (!v || typeof v !== 'object') return JSON.stringify(v);
    const fields = Object.keys(v).filter(k => v[k] !== undefined).sort();
    return '{' + fields.map(k => JSON.stringify(k) + ':' + canonical(v[k])).join(',') + '}';
  };
  const fingerprint = record => {
    const { hash, ...rest } = record;
    return sha256(canonical(rest));
  };

  // One record per thing that happened. rules: {R01: {role, reason}} for the rules that applied; the rest of the
  // step's rules are written as not_relevant, so that nothing is left out in silence.
  const write = (log, { id, date, step, rules, calculations = [] }) => {
    const record = {
      record_format: '1', id,
      system: { name: 'Demo. Oppdiktet sak. Melding fra pårørende', version: '1.1' },
      service_type: 'service_type:tjenester-til-personer-med-rusmiddelproblemer',
      happened_on: date, steps: [step],
      rules: Rules.steps[step].rules.map(r => {
        const basis = Rules.byId[r].sources.map(s => s.name), given = rules[r];
        if (!given) return { rule: r, result: 'not_relevant', decided_by: 'system', basis, reason: 'Gjelder ikke denne saken' };
        return { rule: r, result: 'applied', decided_by: given.role ? 'person' : 'system', basis, ...given };
      }),
      calculations: calculations.map(([kind, given]) => ({ kind, given, result: calc[kind](given) })),
      previous: log.length ? log[log.length - 1].hash : null
    };
    record.hash = fingerprint(record);
    log.push(record);
  };

  // What must have happened to a case before each step. Step 6 asks for an answer too, unless calc.close says otherwise.
  const BEFORE = { 1: [], 2: [1], 3: [2], 4: [3], 5: [4], 6: [4], 7: [1], 8: [3] };

  // Reads the log from outside, works every answer out again and lists what does not hold.
  const check = (log, today) => {
    const found = [], cases = {};
    const say = (record, code, words) => found.push({ record, code, words });
    log.forEach((rec, i) => {
      const step = rec.steps[0], named = rec.rules.map(r => r.rule);
      if (fingerprint(rec) !== rec.hash) say(i, 'altered', 'Posten er endret etter at den ble skrevet.');
      if (rec.previous !== (i ? log[i - 1].hash : null)) say(i, 'out_of_order', 'Posten henger ikke sammen med den forrige.');

      Rules.steps[step].rules.filter(r => !named.includes(r)).forEach(r => say(i, 'rule_left_out', `Regel ${r} er ikke nevnt.`));
      rec.rules.forEach(r => {
        const rule = Rules.byId[r.rule];
        if (!rule) return say(i, 'unknown_rule', `Regel ${r.rule} finnes ikke.`);
        if (r.result !== 'applied') {
          if (Rules.steps[step].always.includes(r.rule)) say(i, 'rule_not_used', `Regel ${r.rule} gjelder alltid her, men er ikke brukt.`);
          return;
        }
        if (rule.who === 'person' && r.decided_by !== 'person') say(i, 'system_judged', `Systemet avgjorde noe et menneske skal avgjøre (${r.rule}).`);
        if (r.decided_by === 'person' && !r.role) say(i, 'no_role', `Rollen til den som avgjorde, mangler (${r.rule}).`);
        if (r.decided_by === 'person' && !r.reason) say(i, 'no_reason', `Begrunnelsen mangler (${r.rule}).`);
      });
      rec.calculations.forEach(c => {
        const again = calc[c.kind] && calc[c.kind](c.given);
        if (!again || canonical(again) !== canonical(c.result)) say(i, 'wrong_sum', 'Svaret blir et annet når vi regner det ut på nytt.');
        else if (again.allowed === false) say(i, 'went_ahead', 'Saken gikk videre selv om regelen sa stopp.');
      });

      const c = cases[rec.id] = cases[rec.id] || { on: {} };
      BEFORE[step].filter(s => !c.on[s]).forEach(s => say(i, 'step_missing', `Steget «${Rules.steps[s].name}» mangler før dette.`));
      if (step === 6) {
        const close = rec.calculations.find(x => x.kind === 'close');
        if (!c.on[5] && !(close && close.given.is_relative === false)) say(i, 'went_ahead', 'Saken er avsluttet uten at den pårørende har fått svar.');
      }
      c.on[step] = rec.happened_on;
      c.last = i;
      if (step === 8) c.temporaryRecord = i;
    });
    Object.values(cases).forEach(({ on, last, temporaryRecord }) => {
      const end = today || log[log.length - 1].happened_on;
      if (on[1] && (on[2] || end) > calc.first_look({ received: on[1] }).due) {
        say(last, 'late_first_look', 'Ingen så på meldingen innen tre virkedager. Det er vårt valg av frist, ikke lovens.');
      }
      const heardOn = [on[7], on[5], on[6], end].filter(Boolean).sort()[0];
      if (on[1] && calc.interim({ received: on[1], today: heardOn, answered: false }).needed) {
        say(last, 'late_interim', 'Det gikk over en måned uten at den pårørende fikk beskjed.');
      }
      if (on[8] && calc.temporary({ decided: on[8], sent: on[4] || null, today: end }).lapsed) {
        say(temporaryRecord, 'too_late', 'Det midlertidige vedtaket er falt bort. Saken var ikke avgjort og sendt til nemnda innen to uker.');
      }
    });
    return found;
  };

  // The one way in for the tests. The kinds that are not a single rule play whole cases, which flow.js does.
  const flow = () => globalThis.Flow || require('./flow.js');
  const answer = (kind, given) => {
    if (Object.hasOwn(calc, kind)) return calc[kind](given);
    if (kind === 'fingerprint') return { sha256: sha256(given.text) };
    if (kind === 'played_case') return flow().playedCase(given);
    if (kind === 'steps') return flow().trySteps(given);
    if (kind === 'rule_list') {
      const used = Object.values(Rules.steps).flatMap(s => s.rules);
      return {
        rules: Rules.list.length,
        in_no_step: Rules.list.filter(r => !used.includes(r.id)).map(r => r.id),
        without_source: Rules.list.filter(r => !r.sources.length || r.sources.some(s => !s.quote || !s.url)).map(r => r.id)
      };
    }
    throw new Error('Ukjent spørsmål: ' + kind);
  };

  const Engine = { answer, calc, check, write, fingerprint, isDate, addDays, LISTED, CONDITIONS };
  globalThis.Engine = Engine;
  if (typeof module === 'object') module.exports = Engine;
}
