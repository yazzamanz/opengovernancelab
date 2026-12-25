/* The draft rules of "Redusert foreldrebetaling i SFO" as code, for a demo with invented cases.
 * Made by AI, not checked by a professional. R01 to R23 are the rules and V1 to V13 the choices in the portal's build basis.
 * No DOM here: the page and the tests run this same file. */
(function (root) {
  'use strict';

  const RATES = {
    incomeShare: 0.06,          // R05
    monthsPaid: 11,             // R05, V5: July is free
    lastGradeFreeHours: 3,      // R07
    lastGradeIncome: 4,         // R05
    lastGradeSpecialNeeds: 7,   // R08
    cohabitingMonths: 12,       // R02
    cohabitingWindowMonths: 18, // R02
    interimReplyMonths: 1,      // R18
    complaintDays: 21,          // R19
    nextYearSuggestedFrom: 6    // V5: June
  };

  const known = v => typeof v === 'number' && Number.isFinite(v);

  /* ---------- Exact numbers: [numerator, denominator]. Rounding down (V1) goes wrong with ordinary decimals. ---------- */
  const SIX_DECIMALS = 1000000;
  const exact = v => [BigInt(Math.round(v * SIX_DECIMALS)), BigInt(SIX_DECIMALS)];
  const times = (x, y) => [x[0] * y[0], x[1] * y[1]];
  const over = (x, y) => [x[0] * y[1], x[1] * y[0]];
  const plus = (x, y) => [x[0] * y[1] + y[0] * x[1], x[1] * y[1]];
  const isLess = (x, y) => x[0] * y[1] < y[0] * x[1];
  const least = values => values.reduce((a, b) => isLess(b, a) ? b : a);
  const wholeKroner = x => Number(x[0] / x[1]);
  const toNumber = x => Number(x[0]) / Number(x[1]);

  /* ---------- Dates, always as YYYY-MM-DD ---------- */
  const parts = day => day.split('-').map(Number);
  const isoDay = (year, month, day) => new Date(Date.UTC(year, month - 1, day)).toISOString().slice(0, 10);
  const DAY_MS = 24 * 60 * 60 * 1000;
  const daysBetween = (from, to) => (Date.parse(to) - Date.parse(from)) / DAY_MS;

  function addDays(day, count) {
    const [y, m, d] = parts(day);
    return isoDay(y, m, d + count);
  }

  /* The same day some months later, or the last day of that month when the day is not there. */
  function addMonths(day, count) {
    const [y, m, d] = parts(day);
    const lastDay = new Date(Date.UTC(y, m + count, 0)).getUTCDate();
    return isoDay(y, m + count, Math.min(d, lastDay));
  }

  /* Easter Sunday by the anonymous Gregorian method. */
  function easter(year) {
    const a = year % 19, b = Math.floor(year / 100), c = year % 100;
    const h = (19 * a + b - Math.floor(b / 4) - Math.floor((b - Math.floor((b + 8) / 25) + 1) / 3) + 15) % 30;
    const k = (32 + 2 * (b % 4) + 2 * Math.floor(c / 4) - h - c % 4) % 7;
    const n = h + k - 7 * Math.floor((a + 11 * h + 22 * k) / 451) + 114;
    return isoDay(year, Math.floor(n / 31), n % 31 + 1);
  }

  const FIXED_HOLIDAYS = ['01-01', '05-01', '05-17', '12-25', '12-26'];
  const DAYS_FROM_EASTER = [-3, -2, 1, 39, 50]; // Maundy Thursday, Good Friday, Easter Monday, Ascension Day, Whit Monday

  function isDayOff(day) {
    const weekday = new Date(day).getUTCDay();
    return weekday === 0 || weekday === 6 || FIXED_HOLIDAYS.includes(day.slice(5)) ||
      DAYS_FROM_EASTER.includes(daysBetween(easter(parts(day)[0]), day));
  }

  /* ---------- R02: whose income counts. null: we cannot tell ---------- */
  function counts(adult) {
    if (['applicant', 'spouse', 'registered_partner'].includes(adult.relation)) return true;
    if (adult.common_child) return true;
    if (!known(adult.months_of_last_18)) return null;
    return adult.months_of_last_18 >= RATES.cohabitingMonths;
  }

  /* V6: every day lived together in the 18 months before the application, each day once. An empty "to" means still together. */
  function cohabitingDays(periods, applied) {
    let day = addMonths(applied, -RATES.cohabitingWindowMonths), total = 0;
    const inOrder = periods.filter(p => p.from).sort((a, b) => a.from < b.from ? -1 : 1);
    for (const p of inOrder) {
      const from = p.from > day ? p.from : day;
      const until = p.to && p.to < applied ? addDays(p.to, 1) : applied;
      if (from < until) {
        total += daysBetween(from, until);
        day = until;
      }
    }
    return total;
  }
  const daysAsMonths = days => Math.floor(days * 12 / 365); // V6: 365 days are twelve months

  /* ---------- R04 and R11: the income of everyone who counts ---------- */
  function householdIncome(given) {
    let income = 0;
    for (const adult of given.members) {
      const included = counts(adult);
      if (included === false) continue;
      if (included === null || !known(adult.personal_income) || !known(adult.capital_income)) {
        return { income: null, handled_by: 'person' };
      }
      income += adult.personal_income + adult.capital_income;
    }
    return { income, handled_by: income > 0 ? 'system' : 'person' };
  }

  /* ---------- R12: the days a decision covers ---------- */
  function period(given) {
    let start = given.year_starts;
    for (;;) {
      const end = addDays(addMonths(start, 12), -1);
      const nextMonth = addMonths(given.applied.slice(0, 8) + '01', 1);
      const from = given.applied <= start ? start : nextMonth;
      if (from <= end) return { from, to: end };
      start = addMonths(start, 12); // no whole month left: the next school year
    }
  }

  function suggestSchoolYear(applied) { // V5
    const [year, month] = parts(applied);
    return isoDay(month >= RATES.nextYearSuggestedFrom ? year : year - 1, 8, 1);
  }

  /* ---------- R18 and R19 ---------- */
  function deadline(given) {
    if (given.what === 'interim_reply') return { by: addMonths(given.from, RATES.interimReplyMonths) };
    let by = addDays(given.from, RATES.complaintDays);
    while (isDayOff(by)) by = addDays(by, 1);
    return { by };
  }

  /* ---------- R01, R03, R14, R16: what happens around the case ---------- */
  function event(given) {
    if (given.what === 'new_year') {
      return { new_decision: given.application_still_holds, new_application: !given.application_still_holds };
    }
    if (given.what === 'price_with_food') {
      const usable = known(given.price) && known(given.food) && given.food <= given.price;
      return { price_used: usable ? toNumber(exact(given.price - given.food)) : null };
    }
    if (given.private_school) return { goes_to: 'nobody' };
    return { goes_to: given.same_home ? 'system' : 'person' };
  }

  /* ---------- R06 and V13: the eldest first; the last share also holds for more children ---------- */
  function siblingPlaces(children, shares) {
    const eldestFirst = children.map((_, i) => i).sort((a, b) => children[b].grade - children[a].grade || a - b);
    return children.map((_, i) => {
      const place = eldestFirst.indexOf(i);
      return { number: place + 1, share: shares && shares.length ? shares[Math.min(place, shares.length - 1)] : 1 };
    });
  }

  const hasPrices = (child, freeHours) => {
    const prices = child.prices || [];
    const complete = p => known(p.full) && (!freeHours || known(p.after_free_hours) && p.after_free_hours <= p.full);
    return prices.every(complete) && prices.reduce((sum, p) => sum + p.months, 0) === RATES.monthsPaid;
  };

  /* What one child costs in one price period, with the figures on the way. */
  function pricePeriod(price, freeHours, capMonth, share, ownPrices, alwaysPrices) {
    const full = exact(price.full);
    const base = capMonth ? least([full, capMonth]) : full;                                           // R05, V3
    const afterSiblings = times(base, exact(share));                                                  // R06
    const left = freeHours && price.full > 0 ? over(exact(price.after_free_hours), full) : exact(1);  // R07, V2
    const afterFreeHours = times(afterSiblings, left);
    const amount = wholeKroner(least([afterFreeHours, ...ownPrices.map(exact)]));                     // R20, V1
    const withoutIncome = least([times(times(full, exact(share)), left), ...alwaysPrices.map(exact)]);
    return {
      months: price.months, full: price.full, after_free_hours: price.after_free_hours,
      base: toNumber(base), afterSiblings: toNumber(afterSiblings), afterFreeHours: toNumber(afterFreeHours),
      amount, ordinary: wholeKroner(withoutIncome)
    };
  }

  /* ---------- R05 to R11 and R20: the price of every child, with the reasons why a person must decide ---------- */
  function explainFee(given) {
    const lastYear = known(given.income) && given.income > 0 ? given.income : null; // R11: zero is not an answer
    const lower = given.income_after_lasting_drop;
    const usesDrop = known(lower) && lower >= 0 && (lastYear === null || lower < lastYear); // R10
    const income = usesDrop ? lower : lastYear;
    const cap = income === null ? null : times(exact(income), exact(RATES.incomeShare));
    const places = siblingPlaces(given.children, given.sibling_shares);

    const children = given.children.map((child, i) => {
      const result = { grade: child.grade, place: places[i], reasons: [], periods: null };
      const freeHours = child.grade <= RATES.lastGradeFreeHours;
      const schemes = (given.local_schemes || []).filter(s => s.grades.includes(child.grade));
      const always = schemes.filter(s => !known(s.income_below)).map(s => s.price);
      const free = status => Object.assign(result, { status, periods: child.prices.map(p => ({ months: p.months, amount: 0, ordinary: 0 })) });

      if (child.grade > RATES.lastGradeIncome) { // R08
        if (child.special_needs && child.grade <= RATES.lastGradeSpecialNeeds) return free('free_special_needs');
        return Object.assign(result, { status: 'not_covered', reasons: ['R08'] });
      }
      const twelveHoursOrLess = freeHours && child.prices.length > 0 && child.prices.every(p => p.after_free_hours === 0);
      if (twelveHoursOrLess) return free('free_hours_only');   // R07
      if (always.includes(0)) return free('free_local_scheme'); // R20

      if (lastYear === null) result.reasons.push('R11');
      if (usesDrop) result.reasons.push('R10');
      if (!hasPrices(child, freeHours)) {
        result.reasons.push('R07');
        return Object.assign(result, { status: 'price_missing' });
      }
      if (cap === null) return Object.assign(result, { status: 'income_missing' });

      const year = child.prices.map(p => times(exact(p.full), exact(p.months))).reduce(plus);
      const capApplies = isLess(cap, year);
      const capMonth = capApplies ? over(cap, exact(RATES.monthsPaid)) : null;
      const fitting = schemes.filter(s => !known(s.income_below) || income < s.income_below);
      return Object.assign(result, {
        status: 'priced', yearPrice: toNumber(year), capApplies, schemes: fitting,
        periods: child.prices.map(p => pricePeriod(p, freeHours, capMonth, places[i].share, fitting.map(s => s.price), always))
      });
    });

    return { children, income, usesDrop, cap: cap && toNumber(cap), reasons: [...new Set(children.flatMap(c => c.reasons))].sort() };
  }

  function fee(given) {
    const found = explainFee(given);
    return {
      per_month: found.children.map(c => c.periods && c.periods.map(p => p.amount)),
      handled_by: found.reasons.length || !given.children.length ? 'person' : 'system' // R15
    };
  }

  /* V10: the income gives a lower price for a child, every place is free whatever the income, or neither.
   * "covers" tells which price periods the decision covers. */
  function outcome(children, covers) {
    const isLower = child => child.periods && child.periods.some((p, i) => covers(i) && p.amount < p.ordinary);
    if (children.some(isLower)) return 'granted';
    return children.every(c => c.status.startsWith('free_')) ? 'free' : 'denied';
  }

  /* V5: the kommune's dated prices as periods of paid months from the first day of the school year. */
  function pricePeriods(rows, yearStarts) {
    const periods = [];
    for (let month = 0; month < RATES.monthsPaid; month++) {
      const from = addMonths(yearStarts, month);
      const row = rows.filter(r => r.from <= from).pop();
      const last = periods[periods.length - 1];
      if (last && last.row === row) last.months++;
      else periods.push({ row, from, months: 1 });
    }
    return periods.map(p => ({ ...p.row, from: p.from, months: p.months, to: addDays(addMonths(p.from, p.months), -1) }));
  }

  const KINDS = { fee, income: householdIncome, household: given => ({ counts: counts(given) }), period, deadline, event };

  const Engine = {
    answer: (kind, given) => KINDS[kind](given),
    RATES, explainFee, outcome, pricePeriods, suggestSchoolYear, cohabitingDays, daysAsMonths, addDays, addMonths
  };
  root.Engine = Engine;
  if (typeof module !== 'undefined' && module.exports) module.exports = Engine;
})(globalThis);
