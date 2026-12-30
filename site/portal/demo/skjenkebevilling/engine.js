"use strict";
/* Reglene for skjenkebevilling som kode. Et KI-utkast som ingen fagperson har kontrollert.
 *
 * R01 til R41 er reglene og V1 til V15 er valgene i byggegrunnlaget «skjenkebevilling».
 * Filen kjenner ikke siden den brukes på. Den samme filen kjøres av siden og av testene:
 *
 *   Engine.answer(kind, given)  gir samme form som `expect` i tests.json
 *
 * Datoer er tekst (ÅÅÅÅ-MM-DD) og klokkeslett er tekst (TT:MM).
 */
globalThis.Engine = (() => {

  /* ---------- Satser med dato (alkoholforskriften § 6-2, endret fra 1. januar 2027) ---------- */

  // I øre, så regnestykket ikke får flyttallsfeil.
  const RATES = [
    { from: "2026-01-01", to: "2026-12-31", ore: { group_1: 63, group_2: 162, group_3: 535, minimum: 660000, ambulatory: 47000 } },
    { from: "2027-01-01", to: "2027-12-31", ore: { group_1: 65, group_2: 167, group_3: 552, minimum: 680000, ambulatory: 48000 } },
  ];

  const ratesFor = day => RATES.find(period => period.from <= day && day <= period.to) || null;

  /** Satsen i øre på en dag. En dag uten sats er en feil: gamle satser brukes aldri videre. */
  function rate(name, day) {
    const period = ratesFor(day);
    if (!period) throw new RangeError("Ingen sats for " + day);
    return period.ore[name];
  }

  /* ---------- Datoer ---------- */

  const toDate = text => new Date(text + "T00:00:00Z");
  const toText = date => date.toISOString().slice(0, 10);
  const lastOfMonth = (year, month) => new Date(Date.UTC(year, month + 1, 0));

  function addDays(day, count) {
    const date = toDate(day);
    date.setUTCDate(date.getUTCDate() + count);
    return toText(date);
  }

  /** Samme dato noen måneder senere, eller månedens siste dag når datoen ikke finnes (V15). */
  function addMonths(day, count) {
    const date = toDate(day);
    const last = lastOfMonth(date.getUTCFullYear(), date.getUTCMonth() + count);
    last.setUTCDate(Math.min(date.getUTCDate(), last.getUTCDate()));
    return toText(last);
  }

  function endOfMonth(day) {
    const date = toDate(day);
    return toText(lastOfMonth(date.getUTCFullYear(), date.getUTCMonth()));
  }

  const earliest = (a, b) => (a < b ? a : b);

  /** 1. påskedag etter den gregorianske kalenderen. */
  function easterSunday(year) {
    const a = year % 19, b = Math.floor(year / 100), c = year % 100;
    const h = (19 * a + b - Math.floor(b / 4) - Math.floor((b - Math.floor((b + 8) / 25) + 1) / 3) + 15) % 30;
    const k = (32 + 2 * (b % 4) + 2 * Math.floor(c / 4) - h - (c % 4)) % 7;
    const m = h + k - 7 * Math.floor((a + 11 * h + 22 * k) / 451) + 114;
    return toText(new Date(Date.UTC(year, Math.floor(m / 31) - 1, (m % 31) + 1)));
  }

  const FIXED_HOLIDAYS = ["01-01", "05-01", "05-17", "12-25", "12-26"];
  // Skjærtorsdag, langfredag, 1. og 2. påskedag, Kristi himmelfartsdag, 1. og 2. pinsedag.
  const DAYS_FROM_EASTER = [-3, -2, 0, 1, 39, 49, 50];

  function isDayOff(day) {
    const weekday = toDate(day).getUTCDay();
    if (weekday === 0 || weekday === 6 || FIXED_HOLIDAYS.includes(day.slice(5))) return true;
    const easter = easterSunday(Number(day.slice(0, 4)));
    return DAYS_FROM_EASTER.some(count => addDays(easter, count) === day);
  }

  /* ---------- Før vedtaket ---------- */

  // R33: én anledning og ambulerende bevilling har enklere regler.
  const isOneTime = licence => licence === "single_event" || licence === "ambulatory";

  /** R10, R04, R08, R33 (V3): hva mangler før fristen på fire måneder begynner å løpe? */
  function application(given) {
    let needed;
    if (isOneTime(given.licence)) {
      needed = ["business", "premises", "groups", "manager", "event"];
    } else {
      needed = ["business", "premises", "groups", "area_drawing", "right_to_premises", "owners",
        "manager", "knowledge_test_manager"];
      if (!given.deputy_exemption) needed.push("deputy", "knowledge_test_deputy");
      if (given.outdoor) needed.push("outdoor_permission");
      if (given.needs_serving_licence) needed.push("general_manager", "establisher_test");
    }
    const missing = needed.filter(field => !given.has.includes(field));
    return { complete: missing.length === 0, missing };
  }

  /** R05: hvem må ha uttalt seg før vedtaket? */
  function statements(given) {
    let needed = ["social_services", "police"];
    if (given.military_training_area) needed.push("military");
    if (given.licence === "ambulatory") needed = [];
    const missing = needed.filter(body => !given.received.includes(body));
    return { missing, may_be_decided: missing.length === 0 };
  }

  /** R08, R09 (V2): kravene til styrer og stedfortreder. */
  function person(given) {
    const missing = [];
    if (!(given.age >= 20)) missing.push("age");
    if (!given.works_there) missing.push("works_there");
    if (given.role === "manager" && !given.directs_the_serving) missing.push("directs_the_serving");
    if (!isOneTime(given.licence) && !given.passed_test) missing.push("passed_test");
    // null betyr at politiet ikke har svart. Da kan heller ikke systemet avgjøre alene.
    return { missing, handled_by: given.remarks === false ? "system" : "person" };
  }

  /* ---------- Hvor lenge bevillingen varer ---------- */

  /** R14: høyst fire år, og senest 30. september i 2028, 2032 og så videre. */
  function period(given) {
    let year = Number(given.from.slice(0, 4));
    while (year % 4 !== 0 || year + "-09-30" < given.from) year += 1;
    return { latest_end: earliest(year + "-09-30", addDays(addMonths(given.from, 48), -1)) };
  }

  /** R15 (V4): hvor lenge gjelder den gamle bevillingen mens fornyelsen behandles? */
  function renewal(given) {
    const end = given.period_ends;
    const appliedInTime = given.applied && given.applied <= end;
    if (!appliedInTime || (given.decided && given.decided <= end)) return { valid_to: end };
    // Tre måneder fra 1. oktober gir 30. desember, slik Helsedirektoratet skriver.
    const latest = addDays(addMonths(addDays(end, 1), 3), -2);
    return { valid_to: given.decided ? earliest(endOfMonth(given.decided), latest) : latest };
  }

  /** R21: hvor lenge kan stedet skjenke etter ny eier, dødsfall eller konkurs? null betyr stopp med en gang. */
  function transfer(given) {
    if (given.event === "bankruptcy" || !given.told_kommune) return { may_serve_to: null };
    if (given.event === "death") return { may_serve_to: addMonths(given.on, 3) };
    if (!given.applied || given.applied > addDays(given.on, 30)) return { may_serve_to: null };
    return { may_serve_to: addMonths(given.on, given.extra_month_given ? 4 : 3) };
  }

  /* ---------- Skjenketider (R16, R17) ---------- */

  const LAW_HOURS = { 1: ["08:00", "01:00"], 2: ["08:00", "01:00"], 3: ["13:00", "24:00"] };
  const DAY = 24 * 60;
  const DAY_STARTS = 6 * 60;           // skjenkedøgnet går fra klokka 06 ...
  const DAY_ENDS = DAY + 3 * 60;       // ... til klokka 03 neste dag
  const EARLIEST_START = { 1: DAY_STARTS, 2: DAY_STARTS, 3: 13 * 60 };

  /** Minutter regnet i skjenkedøgnet: klokka 01 kommer etter klokka 23. */
  function minutes(clock) {
    const [hour, minute] = clock.split(":").map(Number);
    const total = hour * 60 + minute;
    return total < DAY_STARTS ? total + DAY : total;
  }

  function clockText(total) {
    const two = number => String(number).padStart(2, "0");
    return two(Math.floor(total / 60) % 24) + ":" + two(total % 60);
  }

  /** Tidene for en gruppe som [fra, til] i minutter: kommunens egne, ellers lovens. */
  const hoursOf = (local, group) => ((local && local[group]) || LAW_HOURS[group]).map(minutes);

  function hours(given) {
    const [start, end] = hoursOf(given.local, given.group);
    let lawful = EARLIEST_START[given.group] <= start && start < end && end <= DAY_ENDS;
    if (given.group === "3") lawful = lawful && end <= Math.min(...["1", "2"].map(group => hoursOf(given.local, group)[1]));
    return { within_the_law: lawful, drink_up_by: lawful ? clockText(end + 30) : null };
  }

  /** V5: lov fra og med åpningstiden, og ikke lov fra klokkeslettet tiden er ute. */
  function serving(given) {
    if (given.overnight_guest && given.group !== "3") return { allowed: true };
    if (!hours(given).within_the_law) return { allowed: false };
    const [start, end] = hoursOf(given.local, given.group);
    const now = minutes(given.time);
    return { allowed: start <= now && now < end };
  }

  /* ---------- Gebyr (R18 til R20) ---------- */

  const isKnown = litres => Boolean(litres) && Object.values(litres).every(count => count !== null);

  /** Liter ganger sats, minst minstegebyret (V11), rundet ned til hele kroner (V6). */
  function yearlyFee(litres, day) {
    const ore = ["1", "2", "3"].reduce((sum, group) => sum + (litres[group] || 0) * rate("group_" + group, day), 0);
    // Avrundingen til milliondels øre fjerner bare flyttallsfeil fra liter med desimaler.
    return Math.floor(Math.max(Number(ore.toFixed(6)), rate("minimum", day)) / 100);
  }

  function fee(given) {
    const handled = given.asks_for_lower ? "person" : "system";
    if (given.licence === "ambulatory") {
      if (given.local_fee == null) return { fee: null, handled_by: "person" };
      return { fee: Math.floor(Math.min(given.local_fee, rate("ambulatory", given.day) / 100)), handled_by: handled };   // V14
    }
    if (!isKnown(given.litres)) return { fee: null, handled_by: "person" };   // V7
    return { fee: yearlyFee(given.litres, given.day), handled_by: handled };
  }

  /** R20: under null betyr at stedet skal ha penger igjen. null betyr at tall mangler. */
  function settlement(given) {
    if (!given.kommune_settles) return { to_pay: 0 };
    if (!isKnown(given.sold) || !isKnown(given.expected)) return { to_pay: null };
    return { to_pay: yearlyFee(given.sold, given.day) - yearlyFee(given.expected, given.day) };
  }

  /* ---------- Kontroll og prikker ---------- */

  /** R25: hvert sted én gang i året, og til sammen tre ganger så mange kontroller som steder. */
  function controls(given) {
    const done = given.controls_per_place;
    const unseen = done.filter(count => count === 0).length;
    const total = done.reduce((sum, count) => sum + count, 0);
    return { places_without_control: unseen, controls_left: Math.max(unseen, 3 * done.length - total) };
  }

  /** R27: prikker for hvert brudd (alkoholforskriften § 10-3). */
  const POINTS = {
    served_under_18: 8, did_not_assist: 8, unsound_operation: 8, hindered_control: 8,
    served_intoxicated: 4, outside_hours: 4, spirits_to_18_or_19: 4, server_too_young: 4,
    intoxicated_person_inside: 2, internal_control: 2, sales_report_late: 2, fee_late: 2,
    manager_missing: 2, repeated_drug_sales: 2, repeated_discrimination: 2,
    no_alcohol_free_choice: 1, serving_size: 1, brought_own_alcohol: 1, taken_outside: 1,
    licence_condition: 1, advertising: 1, other: 1,
  };

  /** R27: like brudd teller én gang, og brudd som alt er med i «uforsvarlig drift», teller ikke for seg. */
  function pointsOfControl(control) {
    const kinds = new Set(control.breaches);
    if (kinds.has("unsound_operation")) {
      for (const breach of control.part_of_unsound_operation || []) kinds.delete(breach);
    }
    return [...kinds].reduce((sum, breach) => sum + POINTS[breach], 0);
  }

  /** R28 (V9): dager uten bevilling. Etter 24 prikker begynner tabellen på nytt. */
  function withdrawalDays(total) {
    if (total < 12) return 0;
    const rest = total % 12;
    return 7 * Math.floor(total / 12) + (rest === 0 ? 0 : Math.floor(rest / 2) + 1);
  }

  const byDate = controls => [...controls].sort((a, b) => (a.on < b.on ? -1 : a.on > b.on ? 1 : 0));

  /** R28: kontrollene som er med i summen, regnet to år bakover fra det siste bruddet. */
  function countedControls(given) {
    const withBreach = byDate(given.controls).filter(control => control.breaches.length > 0);
    if (withBreach.length === 0) return [];
    // V8: et brudd på samme dato to år før det siste er ikke med.
    const twoYearsBefore = addMonths(withBreach[withBreach.length - 1].on, -24);
    return withBreach.filter(control => control.on > twoYearsBefore
      && (!given.transferred_on || control.on >= given.transferred_on)
      && (!given.last_breach_in_earlier_withdrawal || control.on > given.last_breach_in_earlier_withdrawal));
  }

  /** R27, R28, R33: prikker per kontroll, summen de siste to årene og dagene den gir. */
  function points(given) {
    if (isOneTime(given.licence)) return { points: given.controls.map(() => 0), in_two_years: 0, withdrawn_days: 0 };
    const total = countedControls(given).reduce((sum, control) => sum + pointsOfControl(control), 0);
    return { points: byDate(given.controls).map(pointsOfControl), in_two_years: total, withdrawn_days: withdrawalDays(total) };
  }

  /* ---------- Frister ---------- */

  const DEADLINES = {
    decide_serving_alcohol: from => addMonths(from, 4),       // R22
    decide_serving_food: from => addDays(from, 60),           // R23
    hold_knowledge_test: from => addMonths(from, 2),          // R09
    send_control_report: from => addDays(from, 7),            // R26
    answer_control_report: from => addDays(from, 14),         // R26
    apply_after_change_of_owner: from => addDays(from, 30),   // R21
    carry_out_withdrawal: from => addDays(from, 28),          // R30
    complain: from => addDays(from, 21),                      // R32
  };

  function deadline(given) {
    let by = DEADLINES[given.what](given.from);
    // V10: bare klagefristen flyttes til neste virkedag.
    while (given.what === "complain" && isDayOff(by)) by = addDays(by, 1);
    return { by };
  }

  /* ---------- Hendelser rundt bevillingen ---------- */

  const newDecision = () => ({ new_decision: true });
  const toPerson = () => ({ goes_to: "person" });

  const EVENTS = {
    asks_for_the_licence: given => ({ allowed: given.runs_it_at_own_risk }),                            // R01
    asks_for_groups: given => ({ allowed: ["1", "1,2", "1,2,3"].includes(given.groups.join(",")) }),    // R02
    larger_premises: newDecision,                                                                       // R03
    new_outdoor_area: newDecision,                                                                      // R03
    new_type_of_business: newDecision,                                                                  // R03
    second_company_same_premises: given => ({ allowed: !given.hours_overlap }),                         // R03
    new_manager: () => ({ needs_approval: true, new_licence: false }),                                  // R37
    licence_decided: given => ({ in_the_register: !isOneTime(given.licence) }),                         // R24
    goes_on_without_application: given => ({                                                            // R38
      allowed: given.council_reviewed_policy && (given.written_criteria || given.only_some_places === false) && given.decided_before_end,
    }),
    asks_to_make_or_import: given => {                                                                  // R39
      const impossible = given.licence !== "ordinary" || given.groups.join(",") === "2";
      return { goes_to: impossible ? "nobody" : "person" };
    },
    unused_for_a_year: toPerson,                                                                        // R31
    owner_breaks_conduct_rules: toPerson,                                                               // R31
    many_applicants_few_places: toPerson,                                                               // R12
    clocks_change: given => {                                                                           // R40
      const losesTheHour = given.clocks_go === "forward" && given.serving_ends >= "02:00" && given.serving_ends <= "03:00";
      return { stop_at: losesTheHour ? "02:00" : given.serving_ends };
    },
    wants_to_give_points: given => ({ allowed: given.warned && given.place_could_answer }),             // R30
  };

  const event = given => EVENTS[given.what](given);

  /* ---------- Inngangen ---------- */

  const KINDS = {
    application, statements, person, period, renewal, transfer, hours, serving, fee, settlement,
    controls, points, deadline, event,
  };

  const answer = (kind, given) => KINDS[kind](given);

  return { answer, ratesFor, addDays, countedControls, pointsOfControl, POINTS };
})();

if (typeof module !== "undefined") module.exports = globalThis.Engine;
