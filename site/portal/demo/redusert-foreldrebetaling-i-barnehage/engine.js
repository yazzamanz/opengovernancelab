/*
 * The rules of "Redusert foreldrebetaling og gratis kjernetid i barnehage" as code, for a demo with invented cases.
 * An AI draft, not checked by a professional. It has no DOM: the page (app.js) and the tests (tests.json) run this file.
 *
 * Rules are named as in the portal's build basis (R01 to R24), and choices made where the sources are silent V1 to V16.
 * The page explains each of them. Text that a reader sees is Norwegian.
 */
(function () {
  'use strict';

  // ---------- Rates, each with the days it covers ----------
  const RATES = {
    max_price: {
      standard: [
        { from: '2018-08-01', to: '2018-12-31', value: 2910 },
        { from: '2019-01-01', to: '2019-07-31', value: 2990 },
        { from: '2024-08-01', to: '2025-07-31', value: 2000 },
        { from: '2025-08-01', to: '2027-07-31', value: 1200 },
        { from: '2027-08-01', value: 1000 }
      ],
      least_central: [
        { from: '2024-08-01', to: '2025-07-31', value: 1500 },
        { from: '2025-08-01', to: '2027-07-31', value: 700 },
        { from: '2027-08-01', value: 500 }
      ],
      action_zone: [{ from: '2024-08-01', value: 0 }]
    },
    core_hours_income_limit: [
      { from: '2024-08-01', to: '2025-07-31', value: 642700 },
      { from: '2025-08-01', to: '2026-07-31', value: 669050 },
      { from: '2026-08-01', to: '2027-07-31', value: 692465 },
      { from: '2027-08-01', to: '2028-07-31', value: 718780 }
    ]
  };
  const MONTHS_PAID = 11;
  const INCOME_SHARE = 0.06;
  const CORE_HOURS = 20;
  const FULL_WEEK = 45;             // V9: also for places of 41 to 44 hours
  const FULL_TIME_FROM = 41;        // forskriften § 1
  const SIBLING_SHARES = [1, 0.7, 0];

  // The value on a day, or null when no rate covers the day. Never the nearest one.
  function rate(values, day) {
    const hit = values.find(v => v.from <= day && (!v.to || day <= v.to));
    return hit ? hit.value : null;
  }

  // ---------- Dates: plain calendar days as YYYY-MM-DD ----------
  const DAY = 86400000;
  const isDate = text => /^\d{4}-\d{2}-\d{2}$/.test(text || '') && !isNaN(Date.parse(text)) && iso(Date.parse(text)) === text;
  function iso(time) { return new Date(time).toISOString().slice(0, 10); }
  function addDays(day, n) { return iso(Date.parse(day) + n * DAY); }
  function firstOfMonth(day, add) {
    const [y, m] = day.split('-').map(Number);
    return iso(Date.UTC(y, m - 1 + add, 1));
  }
  // The same day of another month, or that month's last day when it is shorter.
  function addMonths(day, n) {
    const last = addDays(firstOfMonth(day, n + 1), -1), same = last.slice(0, 8) + day.slice(8);
    return same < last ? same : last;
  }

  // ---------- Money ----------
  const isNumber = x => typeof x === 'number' && isFinite(x);
  const round2 = x => Math.round((x + 1e-7) * 100) / 100;   // V1: to the nearest øre, and only at the end
  function kr(x) {
    const [whole, ore] = round2(x).toFixed(2).split('.');
    return whole.replace(/\B(?=(\d{3})+$)/g, '\u00a0') + (ore === '00' ? '' : ',' + ore) + '\u00a0kr';
  }

  // ---------- R02: whose income counts ----------
  function household(person) {
    if (person.relation !== 'cohabitant') return { counts: ['applicant', 'spouse', 'registered_partner'].includes(person.relation) };
    return { counts: person.common_child === true || person.months_of_last_18 >= 12 };
  }
  // V6: all days lived together in the last 18 months before the application. 365 days are twelve months.
  function monthsTogether(periods, applied) {
    let days = 0;
    for (let day = addMonths(applied, -18); day < applied; day = addDays(day, 1)) {
      if (periods.some(p => p.from && p.from <= day && (!p.to || day <= p.to))) days++;
    }
    return Math.floor(days * 12 / 365);
  }

  // ---------- R04 and R10: the household's income ----------
  function income(given) {
    const figures = given.members.filter(m => household(m).counts).flatMap(m => [m.personal_income, m.capital_income]);
    if (!figures.every(isNumber)) return { income: null, handled_by: 'person' };
    const sum = figures.reduce((a, b) => a + b, 0);
    return { income: sum, handled_by: sum > 0 ? 'system' : 'person' };
  }

  /*
   * R05 to R10 and R21: the price for each child of one group of siblings.
   * Gives the price (null when it cannot be worked out), the lines of the sum, and what a person must decide.
   * income_confirmed is true when a caseworker has confirmed the income, so that a zero is a zero.
   */
  function feeDetails(given) {
    const reasons = [], notes = [];
    const children = given.children.map(() => ({ price: null, ceiling: null, lines: [] }));
    const result = { reasons, notes, children, income: null, limit: rate(RATES.core_hours_income_limit, given.starts) };
    const ask = (rule, text, child) => reasons.push({ rule, text, child });

    const maxPrices = [];
    for (let i = 0; i < MONTHS_PAID; i++) maxPrices.push(rate(RATES.max_price[given.zone], firstOfMonth(given.starts, i)));
    if (maxPrices.includes(null)) {
      ask('R05', 'Demoen har ingen makspris for dette barnehageåret.');
      return result;
    }
    const maxYear = maxPrices.reduce((a, b) => a + b, 0);
    if (maxYear === 0) {   // R14: free whatever the income is, so nothing is left to judge
      children.forEach(c => {
        c.price = 0;
        c.lines.push({ rule: 'R14', text: 'Barnehagen er gratis i tiltakssonen, uansett inntekt', how: '', amount: 0 });
      });
      return result;
    }
    const unclear = given.children.findIndex(c => c.turns >= 6 && c.postponed_start !== true);
    if (unclear >= 0) {   // R07: a child that leaves for school changes the order of the others
      ask('R07', 'Barnet fyller seks år. Det må avklares om skolestarten er utsatt.', unclear);
      return result;
    }

    // R09 and R10: which income to use
    const known = isNumber(given.income) && (given.income > 0 || given.income_confirmed === true);
    const lower = given.income_after_lasting_drop;
    if (known) result.income = given.income;
    else ask('R10', given.income === 0 ? 'Svaret fra skatteregisteret er null kroner.' : 'Inntekten siste år mangler.');
    if (isNumber(lower)) {
      if (known && lower >= given.income) {
        notes.push({ rule: 'R09', text: 'Den nye inntekten er ikke lavere enn inntekten siste år. Inntekten siste år brukes.' });
      } else {
        result.income = lower;
        ask('R09', 'Søkeren oppgir varig nedgang i inntekten. Et menneske må vurdere om den er varig.');
      }
    }

    // R06: the eldest first. For twins, and where only the age is known, the order given (V11).
    const eldestFirst = given.children.map((c, i) => i).sort((a, b) => {
      const A = given.children[a], B = given.children[b];
      return B.turns - A.turns || (A.born || '').localeCompare(B.born || '') || a - b;
    });
    eldestFirst.forEach((index, place) =>
      priceChild(given.children[index], children[index], place, result, maxPrices, text => ask('R21', text, index)));
    return result;
  }

  // R05 to R08 and R21 for one child. "out" is the child's part of the result, "place" its number by age, from 0.
  function priceChild(child, out, place, result, maxPrices, askPartTime) {
    const line = (rule, text, how, amount) => out.lines.push({ rule, text, how, amount });
    const partTime = child.hours < FULL_TIME_FROM, used = result.income, limit = result.limit;
    const maxYear = maxPrices.reduce((a, b) => a + b, 0);
    // The kindergarten's own price for a part-time place counts only in the settlement (R16).
    const own = isNumber(child.price) && !partTime ? child.price : Infinity;
    const ownYear = maxPrices.reduce((sum, max) => sum + Math.min(own, max), 0);

    out.rank = place + 1;
    out.oldEnough = child.turns >= 2;
    if (used !== null) {
      out.sixPercent = used * INCOME_SHARE < ownYear;
      out.coreHours = out.oldEnough && limit !== null && used < limit;
    }
    if (SIBLING_SHARES[Math.min(place, 2)] === 0) {   // R06 and R08: free whatever the income and the hours are
      out.price = 0;
      line('R06', 'Barn nummer ' + out.rank + ' etter alder er gratis', '', 0);
      if (partTime) line('R08', 'Heltidsprisen er null, så deltidsplassen er også gratis', child.hours + ' timer i uka', 0);
      return;
    }
    if (used === null) return;   // R10
    if (out.oldEnough && limit === null) return;   // no limit for the year: no price rather than a guess

    const basePrice = Math.min(ownYear, used * INCOME_SHARE) / MONTHS_PAID, share = SIBLING_SHARES[place];
    line('R05', ownYear < maxYear ? 'Barnehagens pris, som er lavere enn maksprisen' : 'Makspris per måned', '', ownYear / MONTHS_PAID);
    line('R05', 'Seks prosent av inntekten, delt på elleve måneder',
      kr(used) + ' × 0,06 / 11. ' + (out.sixPercent ? 'Dette er lavere enn prisen og blir brukt.' : 'Dette er ikke lavere enn prisen og blir ikke brukt.'),
      used * INCOME_SHARE / MONTHS_PAID);
    const siblingPrice = basePrice * share;
    if (place === 0) line('R06', 'Eldste barn med plass får ingen søskenmoderasjon', '', siblingPrice);
    else line('R06', 'Barn nummer to etter alder betaler 70 prosent', kr(basePrice) + ' × 0,7', siblingPrice);

    const fullTime = out.coreHours ? siblingPrice * (FULL_WEEK - CORE_HOURS) / FULL_WEEK : siblingPrice;
    if (out.coreHours) {
      line('R07', '20 gratis timer trekkes fra', kr(siblingPrice) + ' × 25/45' + (partTime || child.hours >= FULL_WEEK ? '' : ' (valg V9)'), fullTime);
    } else {
      line('R07', 'Ingen gratis kjernetid', out.oldEnough
        ? 'Inntekten er ikke lavere enn grensen på ' + kr(limit) + '.'
        : 'Barnet fyller ikke to år i året barnehageåret starter.', fullTime);
    }
    if (!partTime) out.price = fullTime;
    else if (fullTime === 0) {
      out.price = 0;
      line('R08', 'Heltidsprisen er null, så deltidsplassen er også gratis', child.hours + ' timer i uka', 0);
    } else if (out.coreHours && child.hours <= CORE_HOURS) {
      out.price = 0;
      line('R08', 'Plassen er på 20 timer eller mindre og er gratis', child.hours + ' timer i uka', 0);
    } else {
      out.ceiling = fullTime;
      askPartTime('Deltidsplass på ' + child.hours + ' timer. Forskriften sier ikke hva den skal koste.');
    }
  }

  function fee(given) {
    const found = feeDetails(given);
    return {
      per_month: found.children.map(c => c.price === null ? null : round2(c.price)),
      handled_by: found.reasons.length || found.children.some(c => c.price === null) ? 'person' : 'system'
    };
  }

  // ---------- R11: the days a decision covers ----------
  function period(given) {
    const from = given.applied <= given.year_starts ? given.year_starts : given.applied.slice(5) === '08-01' ? given.applied : firstOfMonth(given.applied, 1);   // V3
    return { from, to: addDays(addMonths(yearStart(from), 12), -1) };
  }
  // The first day of the kindergarten year a day is in.
  const yearStart = day => day.slice(5, 7) >= '08' ? day.slice(0, 4) + '-08-01' : addMonths(day.slice(0, 4) + '-08-01', -12);
  // From 1 June only the free month of July is left of the year, so the next one is suggested (V5).
  const suggestedYear = applied => yearStart(addMonths(applied, 2));

  // ---------- R16: what the kommune pays the owner ----------
  const settlement = given => ({ kommune_covers: round2(Math.min(given.price, given.zone_max) - given.family_pays) });

  // ---------- R19 and R20: deadlines ----------
  function deadline(given) {
    if (given.what === 'interim_reply') return { by: addMonths(given.from, 1) };
    let day = addDays(given.from, 21);
    while (isDayOff(day)) day = addDays(day, 1);   // domstolloven § 149
    return { by: day };
  }
  function isDayOff(day) {
    const weekday = new Date(day).getUTCDay();
    if (weekday === 0 || weekday === 6) return true;
    if (['01-01', '05-01', '05-17', '12-25', '12-26'].includes(day.slice(5))) return true;
    const fromEaster = Math.round((Date.parse(day) - easter(+day.slice(0, 4))) / DAY);
    return [-3, -2, 1, 39, 50].includes(fromEaster);   // Maundy Thursday, Good Friday, Easter Monday, Ascension, Whit Monday
  }
  // Easter Sunday by the anonymous Gregorian method.
  function easter(year) {
    const div = (a, b) => Math.floor(a / b);
    const a = year % 19, b = div(year, 100), c = year % 100;
    const h = (19 * a + b - div(b, 4) - div(b - div(b + 8, 25) + 1, 3) + 15) % 30;
    const k = (32 + 2 * (b % 4) + 2 * div(c, 4) - h - c % 4) % 7;
    const m = h + k - 7 * div(a + 11 * h + 22 * k, 451) + 114;
    return Date.UTC(year, div(m, 31) - 1, m % 31 + 1);
  }

  // ---------- R01, R03, R13, R15: what happens around a case ----------
  function event(given) {
    if (given.what === 'application') {
      if (!given.child_registered_here) return { goes_to: 'other_kommune' };
      return { goes_to: given.same_home ? 'system' : 'person' };
    }
    if (given.what === 'new_year') return { new_decision: given.application_still_holds, new_application: !given.application_still_holds };
    return { new_decision: false };   // income_rises and max_price_changes
  }

  const KINDS = { fee, income, household, period, settlement, deadline, event };
  const answer = (kind, given) => KINDS[kind](given);

  // ---------- R06: who are siblings ----------
  const shareParent = (a, b) => a.parents.some(p => b.parents.includes(p));
  // Children tied together by a parent they share, directly or through another child. "mixed" when not all are siblings.
  function siblingGroups(children) {
    const left = children.slice(), groups = [];
    while (left.length) {
      const group = [left.shift()];
      for (let i = 0; i < group.length; i++) {
        for (const c of left.filter(x => shareParent(group[i], x))) group.push(...left.splice(left.indexOf(c), 1));
      }
      group.sort((a, b) => children.indexOf(a) - children.indexOf(b));
      groups.push({ children: group, mixed: group.some(a => group.some(b => !shareParent(a, b))) });
    }
    return groups;
  }

  /*
   * A whole case: the application, what the (invented) registers say, and what a caseworker has decided so far.
   * "decided" holds the caseworker's answers by key: the rule, and for one child the rule and the child ("R21:barn-1").
   * Whatever is not answered is in "open", and then no decision can be made.
   */
  function assess(app, registers, decided) {
    const open = [], choices = new Set(['V1', 'V5']);
    const ask = (rule, text, child) => {
      const key = child ? rule + ':' + child.id : rule;
      if (!decided[key] && !open.some(o => o.key === key)) open.push({ key, rule, text: (child ? child.name + ': ' : '') + text, child: child && child.id });
    };

    // R11 and R12
    let covers = period({ applied: app.applied, year_starts: app.year });
    const starts = yearStart(covers.from);
    if (app.applied === starts) choices.add('V3');
    if (app.notInformed && covers.from > starts) {
      ask('R12', 'Søkeren sier at søknaden kom sent fordi kommunen ikke informerte.');
      if (decided.R12 && decided.R12.yes) covers = { from: starts, to: covers.to };
    }
    if (covers.from > starts) choices.add('V2');
    if (app.applied.slice(0, 4) > starts.slice(0, 4)) choices.add('V7');

    // R02
    const adults = registers.adults.map(a => {
      const uncertain = a.relation === 'cohabitant' && !a.common_child;
      const person = uncertain ? { ...a, months_of_last_18: monthsTogether(app.together, app.applied) } : { ...a };
      if (uncertain) choices.add('V6');
      return { ...person, counts: household(person).counts };
    });

    // R07 and R17: which children have a place, and which place counts
    const children = registers.children.map(c => {
      const school = decided['R07:' + c.id], picked = decided['R17:' + c.id];
      if (c.places.length > 1) ask('R17', 'Barnet har to plasser. Bare én kan få reduksjon.', c);
      return {
        ...c, turns: starts.slice(0, 4) - c.born.slice(0, 4), applied: app.children.includes(c.id),
        postponed_start: school ? school.postponed : app.postponed[c.id] === true,
        atSchool: Boolean(school) && !school.postponed,
        place: c.places[picked ? picked.place : 0], placeOpen: c.places.length > 1 && !picked
      };
    });
    const staying = children.filter(c => !c.atSchool);
    const free = staying.every(c => c.place.zone === 'action_zone');   // R14: then the income does not matter

    // R03, R04 and R10: the income
    const sum = income({ members: adults }).income;
    const used = { year: starts.slice(0, 4) - 1, amount: sum, byPerson: false, draft: registers.taxDraft === true };
    const setIncome = amount => { used.amount = amount; used.byPerson = true; };
    const wrongParent = !free && children.some(c => c.shared_residence && !c.registered_with_applicant);
    if (wrongParent) {
      ask('R03', 'Barnet bor fast hos begge, men har adressen sin hos den andre forelderen. Det er den husholdningens inntekt som gjelder.');
      used.amount = null;
      choices.add('V13');
    }
    if (decided.R10) setIncome(decided.R10.income);
    if (app.severance && !free) ask('R04', 'Noen i husholdningen har fått etterlønn eller etterpensjon.');
    if (decided.R04 && used.amount !== null) setIncome(Math.max(0, used.amount - decided.R04.exclude));
    if (decided.R20) setIncome(decided.R20.income);
    let lower = app.lastingDrop ? app.newIncome : undefined;
    if (decided.R20 || (decided.R09 && !decided.R09.yes)) lower = undefined;

    // R06: groups of siblings, and only within the kommune where the kindergarten is
    const groups = [];
    for (const g of siblingGroups(staying)) {
      const together = decided.R06 && decided.R06.together;
      if (g.mixed) ask('R06', 'Barna er ikke søsken alle sammen. Et menneske må avgjøre hvem som regnes sammen.');
      const parts = g.mixed && together
        ? [g.children.filter(c => together.includes(c.id)), ...siblingGroups(g.children.filter(c => !together.includes(c.id))).map(x => x.children)]
        : [g.children];
      for (const part of parts) {
        for (const kommune of new Set(part.map(c => c.place.kommune))) groups.push(part.filter(c => c.place.kommune === kommune));
      }
    }

    const results = [], notes = [];
    let incomeUsed = null, limit = null;
    for (const group of groups) {
      const zone = group[0].place.zone;
      if (group.some(c => c.place.kommune !== registers.kommune)) choices.add('V8');
      if (group.some((c, i) => group.some((d, j) => j > i && c.born === d.born))) choices.add('V11');
      const found = feeDetails({
        starts, zone, income: used.amount, income_confirmed: used.byPerson, income_after_lasting_drop: lower,
        children: group.map(c => ({ turns: c.turns, born: c.born, hours: c.place.hours, price: c.place.price, postponed_start: c.postponed_start }))
      });
      incomeUsed = found.income;
      limit = found.limit;
      for (const n of found.notes) if (!notes.some(x => x.text === n.text)) notes.push(n);
      for (const r of found.reasons) {
        if (r.rule === 'R10' && (wrongParent || (decided.R09 && decided.R09.yes))) continue;   // the new income is used, or R03 says it
        if (r.rule === 'R21') continue;   // asked below, for the children applied for
        ask(r.rule, r.text, group[r.child]);
      }
      group.forEach((c, i) => {
        const r = found.children[i], set = decided['R21:' + c.id];
        const lines = r.lines.slice();
        let price = r.price;
        if (r.ceiling !== null) {   // R21 and V12
          choices.add('V12');
          if (set && set.price < r.ceiling) {
            price = set.price;
            lines.push({ rule: 'R21', text: 'Saksbehandleren har satt prisen for deltid', how: 'Lavere enn heltidsprisen på ' + kr(r.ceiling), amount: price });
          } else if (c.applied) {
            const reason = found.reasons.find(x => x.rule === 'R21' && x.child === i);
            open.push({ key: 'R21:' + c.id, rule: 'R21', text: c.name + ': ' + reason.text, child: c.id });
          }
        }
        if (lines.some(l => l.how.includes('V9'))) choices.add('V9');
        price = price === null || c.placeOpen ? null : round2(price);
        results.push({
          ...r, price, lines, id: c.id, name: c.name, applied: c.applied, place: c.place,
          kommuneCovers: price === null ? null
            : settlement({ price: c.place.price, zone_max: rate(RATES.max_price[zone], covers.from), family_pays: price }).kommune_covers
        });
      });
    }
    if (lower !== undefined && incomeUsed === lower) choices.add('V4');
    if (used.draft && !used.byPerson) choices.add('V16');

    return {
      open, notes, covers, starts, adults, results, limit, free, choices: [...choices].sort((a, b) => a.slice(1) - b.slice(1)),
      income: { ...used, amount: incomeUsed, isNew: lower !== undefined && incomeUsed === lower },
      atSchool: children.filter(c => c.atSchool).map(c => c.name)
    };
  }

  // V15: granted, partly refused or refused, by what the low income gives. A sibling discount alone is a refusal.
  function outcome(assessed) {
    const children = assessed.results.filter(r => r.applied);
    if (!children.length) return 'refused';
    if (assessed.free) return 'free';
    const gains = children.flatMap(r => r.oldEnough ? [r.sixPercent, r.coreHours] : [r.sixPercent]);
    if (gains.every(Boolean)) return 'granted';
    return gains.some(Boolean) ? 'partly' : 'refused';
  }

  const Engine = {
    answer, assess, outcome, deadline, period, event, suggestedYear, yearStart, monthsTogether, addDays, isDate, kr, RATES
  };
  globalThis.Engine = Engine;
  if (typeof module === 'object' && module.exports) module.exports = Engine;
})();
