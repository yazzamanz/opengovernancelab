/* The behaviour of the demo page: invented cases, the application, the applicant's case, the caseworker's queue.
 * The rules are in engine.js. Everything lives in memory: nothing is stored or sent. */
(function () {
  'use strict';

  const { RATES } = Engine;
  const byId = id => document.getElementById(id);
  const last = list => list[list.length - 1];

  /* ---------- Sources, rules and choices ---------- */
  const lovdata = (path, section, name) => ({ url: `https://lovdata.no/${path}/§${section}`, name: `${name} § ${section}` });
  const regulation = section => lovdata('forskrift/2024-06-03-900', section, 'opplæringsforskrifta');
  const educationAct = lovdata('lov/2023-06-09-30', '4-5', 'opplæringslova');
  const administrationAct = section => lovdata('lov/1967-02-10', section, 'forvaltningsloven');
  const circular = { url: 'https://www.udir.no/regelverk-og-tilsyn/skole-og-opplaring/rundskriv-om-skolefritidsordninga/finansiering-av-skolefritidsordninga/', name: 'Utdanningsdirektoratets rundskriv om SFO' };
  const noteFreeHours = { url: 'https://www.udir.no/regelverkstolkninger/opplaring/forskrift-om-grunnskoleopplaringa-og-den-vidaregaande-opplaringa-opplaringsforskrifta/forste-delen--grunnskoleopplaring/kapittel-2-leksehjelp-og-skolefritidsordning/-2-2-gratis-skolefritidsordning-for-elevar-pa-1.-til-3.-trinn/', name: 'Utdanningsdirektoratets merknad til § 2-2' };
  const taxGuide = { url: 'https://ksdigital.no/tjenestene/fiks-register/fiks-skatte-og-inntektsopplysninger/veileder-redusert-foreldrebetaling/', name: 'KS Digitals veileder for oppslag' };
  const privateSchools = { url: 'https://www.udir.no/om-udir/tilskudd-og-prosjektmidler/tilskudd-til-private-skoler/tilskudd-til-redusert-foreldrebetaling-i-sfo-ved-private-grunnskoler/', name: 'Utdanningsdirektoratet om private grunnskoler' };
  const bergen = { url: 'https://www.bergen.kommune.no/innbyggerhjelpen/barnehage-og-skole/barnehage/betale-for-barnehageplass/soke-om-redusert-foreldrebetaling-i-barnehage-og-sfo', name: 'eksempel fra Bergen' };
  const bergenPrices = { url: 'https://www.bergen.kommune.no/innbyggerhjelpen/barnehage-og-skole/grunnskole/skolefritidsordning/priser-og-betaling-for-sfo-skolefritidsordning', name: 'eksempel fra Bergen' };

  const RULES = {
    R01: { title: 'Hvem ordningen gjelder', sources: [regulation('2-4'), privateSchools] },
    R02: { title: 'Hvem inntekten regnes for', sources: [regulation('2-4')] },
    R03: { title: 'Delt bosted', sources: [regulation('2-4')] },
    R04: { title: 'Inntekten', sources: [regulation('2-4'), circular, taxGuide] },
    R05: { title: 'Seks prosent av inntekten', sources: [regulation('2-4'), circular] },
    R06: { title: 'Kommunens egen søskenrabatt', sources: [bergenPrices] },
    R07: { title: 'Tolv gratis timer etterpå', sources: [educationAct, noteFreeHours] },
    R08: { title: 'Særlige behov på 5. til 7. trinn', sources: [regulation('2-3'), circular] },
    R10: { title: 'Varig nedgang i inntekten', sources: [regulation('2-4')] },
    R11: { title: 'Når skattedata mangler', sources: [regulation('2-5'), taxGuide] },
    R12: { title: 'Når vedtaket gjelder fra', sources: [regulation('2-5'), circular] },
    R13: { title: 'Kommunen glemte å informere', sources: [circular] },
    R14: { title: 'Nytt vedtak hvert år uten ny søknad', sources: [regulation('2-5'), circular] },
    R15: { title: 'Automatisk vedtak', sources: [regulation('2-5')] },
    R16: { title: 'Mat kommer i tillegg', sources: [regulation('2-4'), circular] },
    R18: { title: 'Foreløpig svar', sources: [administrationAct('11a')] },
    R19: { title: 'Klage', sources: [administrationAct('28'), administrationAct('29'), lovdata('lov/1915-08-13-5', '149', 'domstolloven')] },
    R20: { title: 'Kommunen kan gi mer', sources: [regulation('2-4'), bergen] }
  };

  const CHOICES = {
    V1: { title: 'Avrunding', text: 'Vi regner uten avrunding og runder ned til hele kroner til slutt. Da går summen aldri over seks prosent.' },
    V2: { title: 'Hva tolv timer er verdt i kroner', text: 'Vi trekker fra samme andel som kommunen trekker fra full pris. Er full pris 3 500 og prisen etter gratistimene 850, betaler familien 850/3 500 av den reduserte prisen.' },
    V3: { title: 'Prisen endres midt i skoleåret', text: 'Vi legger sammen prisene for elleve måneder og sammenligner årssummen med seks prosent av inntekten. Familien betaler aldri mer enn kommunens pris den måneden.' },
    V4: { title: 'Vedtak midt i året', text: 'Vi regner månedsprisen med elleve måneder, også når vedtaket bare gjelder resten av skoleåret.' },
    V5: { title: 'Måneden uten betaling', text: 'Vi regner juli som gratis. Fra 1. juni foreslår vi derfor neste skoleår.' },
    V6: { title: 'Når samboertiden telles', text: 'Vi teller dagene paret har bodd sammen i de 18 månedene før søknadsdatoen. 365 dager eller mer er tolv måneder.' },
    V7: { title: 'Inntekten etter nyttår', text: 'Vi bruker samme inntektsår til skoleåret er over.' },
    V8: { title: 'Inntekt etter varig nedgang', text: 'Vi bruker det nye nivået, regnet over tolv måneder.' },
    V9: { title: 'Når feil forelder har søkt', text: 'Vi henter ikke inntekten til den andre husholdningen. Saksbehandleren ber forelderen barnet er folkeregistrert hos, om å søke selv.' },
    V10: { title: 'Når svaret er et avslag', text: 'Vi innvilger når inntekten gir lavere pris for minst ett barn. Er plassen gratis uansett inntekt, skriver vi «Plassen er gratis». Ellers er svaret avslag.' },
    V11: { title: 'Når skatteoppgjøret kommer etter vedtaket', text: 'Vi lar vedtaket stå hvis inntekten viser seg å være høyere. Er den lavere, må en saksbehandler se på saken.' },
    V13: { title: 'Rekkefølgen på søsken', text: 'Vi regner det eldste barnet først. Alle barna i SFO teller, også de som har gratis plass.' }
  };

  /* ---------- Text helpers. Only fixed text and numbers go into the markup; input values are escaped. ---------- */
  const escapeHtml = text => String(text).replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`);
  const number = (value, decimals = 0) => value.toLocaleString('nb-NO', { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
  const kroner = (value, decimals) => number(value, decimals) + ' kr';
  const longDate = day => new Date(day).toLocaleDateString('nb-NO', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
  const schoolYear = starts => `${starts.slice(0, 4)}/${Number(starts.slice(0, 4)) + 1}`;
  const capital = text => text[0].toUpperCase() + text.slice(1);
  const link = source => `<a href="${source.url}" target="_blank" rel="noopener">${source.name}</a>`;
  const ruleRef = id => `<strong>${id}</strong> ${RULES[id].title}. Kilde: ${RULES[id].sources.map(link).join(', ')}.`;
  const choice = id => `<details class="choice"><summary>Vårt valg ${id}: ${CHOICES[id].title}</summary><p>${CHOICES[id].text}</p><p>Kildene sier ikke hva som er riktig.</p></details>`;

  /* ---------- Invented cases ---------- */
  const AUTUMN = { from: '2026-08-01', full: 3500, after_free_hours: 850, food: 370 };
  const SPRING = { from: '2027-01-01', full: 3600, after_free_hours: 870, food: 380 };
  const SIBLING_SHARES = [1, 1, 0.75];

  const adult = (name, relation, income, more) => ({ name, relation, personal_income: income, capital_income: income === null ? null : 0, ...more });
  const parentA = income => adult('Forelder A', 'applicant', income);
  const parentB = income => adult('Forelder B', 'spouse', income);
  const child = (nr, grade, more) => ({ name: `Barn ${nr}`, grade, same_home: true, ...more });

  const SCENARIOS = [
    { id: 'two', label: 'To voksne, ett barn på 2. trinn, inntekt 350 000 kr', adults: [parentA(200000), parentB(150000)], children: [child(1, 2, { shared: true })] },
    { id: 'draft', label: 'Én voksen, barn på 4. trinn, skatteoppgjøret er ikke klart', adults: [parentA(210000)], children: [child(1, 4)], fromTaxReturn: true },
    { id: 'high', label: 'Høy inntekt, barn på 3. trinn', adults: [parentA(500000), parentB(400000)], children: [child(1, 3)] },
    { id: 'three', label: 'Tre barn og søskenrabatt', adults: [parentA(250000), parentB(150000)], children: [child(1, 1), child(2, 4), child(3, 2)], siblingShares: SIBLING_SHARES },
    { id: 'near', label: 'Inntekt like under grensen, og prisen øker 1. januar', adults: [parentA(350000), parentB(294000)], children: [child(1, 4)] },
    { id: 'special', label: 'Barn med plass på grunn av særlige behov på 6. trinn', adults: [parentA(500000), parentB(400000)], children: [child(1, 6, { special_needs: true })] },
    { id: 'scheme', label: 'Kommunen har en bedre ordning på 1. trinn', adults: [parentA(180000), parentB(120000)], children: [child(1, 1)], localSchemes: [{ grades: [1], income_below: 350000, price: 0 }] },
    { id: 'twelve', label: 'Plass på tolv timer på 1. trinn, og inntekten mangler', adults: [parentA(null)], children: [child(1, 1)], prices: [{ from: '2026-08-01', full: 2500, after_free_hours: 0, food: null }] },
    { id: 'food', label: 'Kommunens pris har mat i seg', adults: [parentA(300000)], children: [child(1, 4)], pricesWithFood: [{ from: '2026-08-01', full: 3870, food: 370 }] },
    { id: 'cohabitant', label: 'Ny samboer uten felles barn', adults: [parentA(200000), adult('Voksen C', 'cohabitant', 400000)], children: [child(1, 4)], answers: { periods: [{ from: '2025-12-10', to: '' }, { from: '', to: '' }] } },
    { id: 'drop', label: 'Inntekten har falt varig', person: true, adults: [parentA(400000), parentB(300000)], children: [child(1, 4)], answers: { drop: 'yes', newIncome: '300000', documents: true } },
    { id: 'late', label: 'Søker sent, fikk ikke vite om ordningen', person: true, adults: [parentA(400000)], children: [child(1, 4)], answers: { applied: '2026-09-20', notInformed: 'yes' } },
    { id: 'severance', label: 'Etterlønn i inntektsåret', person: true, adults: [parentA(380000)], children: [child(1, 4)], answers: { severance: 'yes' } },
    { id: 'zero', label: 'Null kroner i svaret fra Skatteetaten', person: true, adults: [parentA(0)], children: [child(1, 2)] },
    { id: 'shielded', label: 'Én person er skjermet i registeret', person: true, adults: [parentA(180000), parentB(null)], children: [child(1, 2)], shielded: true },
    { id: 'other-parent', label: 'Delt bosted, den andre forelderen søker', person: true, adults: [parentA(280000)], children: [child(1, 2, { shared: true, same_home: false })] },
    { id: 'grade-five', label: 'Barn på 5. trinn uten særlige behov', person: true, adults: [parentA(200000), parentB(200000)], children: [child(1, 5)] },
    { id: 'no-price', label: 'Kommunen mangler prisen etter gratistimene', person: true, adults: [parentA(200000), parentB(200000)], children: [child(1, 2)], prices: [{ from: '2026-08-01', full: 3500, after_free_hours: null, food: 370 }] },
    { id: 'private', label: 'SFO ved en privat grunnskole', nobody: true, adults: [parentA(300000)], children: [child(1, 2)], privateSchool: true }
  ];
  const SCENARIO_GROUPS = [
    ['Systemet kan avgjøre', s => !s.person && !s.nobody],
    ['En saksbehandler må avgjøre', s => s.person],
    ['Hører ikke til kommunens ordning', s => s.nobody]
  ];
  const FIRST_DAY = '2026-06-01', LAST_DAY = '2027-07-31'; // the application dates the invented prices cover

  function startAnswers(scenario) {
    const answers = {
      applied: '2026-06-15', whole: 'yes', drop: 'no', newIncome: '', documents: false, notInformed: 'no', severance: 'no', confirmed: false,
      periods: [{ from: '', to: '' }, { from: '', to: '' }], ...structuredClone(scenario.answers || {})
    };
    answers.year = Engine.suggestSchoolYear(answers.applied);
    return answers;
  }

  /* ---------- State, in memory only ---------- */
  let view = 'apply', scenario = SCENARIOS[0], answers = startAnswers(scenario), errors = {}, notTaken = false;
  let cases = [], current = null, picked = null;

  /* ---------- From an application to an answer from the engine ---------- */
  const isCohabitantAlone = person => person.relation === 'cohabitant' && !person.common_child;

  function scenarioPrices(s) {
    if (!s.pricesWithFood) return s.prices || [AUTUMN, SPRING];
    return s.pricesWithFood.map(p => ({ ...p, with_food: p.full, full: Engine.answer('event', { what: 'price_with_food', price: p.full, food: p.food }).price_used }));
  }

  /* "decided" holds what a person has decided: income, newIncome, useDrop, fromAugust, afterFreeHours, specialNeeds. */
  function evaluate(s, given, decided) {
    const found = { reasons: [] };
    found.period = Engine.answer('period', { applied: given.applied, year_starts: given.year });
    found.ordinaryStart = found.period.from;
    found.yearStarts = Engine.addDays(Engine.addMonths(found.period.to, -12), 1);
    found.incomeYear = Number(found.yearStarts.slice(0, 4)) - 1; // R04, V7
    if (decided.fromAugust) found.period.from = found.yearStarts;

    found.adults = s.adults.map(person => {
      if (!isCohabitantAlone(person)) return { ...person, counts: true };
      const days = Engine.cohabitingDays(given.periods, given.applied);
      const months = { months_of_last_18: Engine.daysAsMonths(days) };
      return { ...person, ...months, days, counts: Engine.answer('household', { ...person, ...months }).counts };
    });
    found.registerIncome = Engine.answer('income', { members: found.adults }).income;

    found.pricePeriods = Engine.pricePeriods(scenarioPrices(s), found.yearStarts)
      .map(p => decided.afterFreeHours === undefined ? p : { ...p, after_free_hours: decided.afterFreeHours });
    found.given = {
      income: decided.income === undefined ? found.registerIncome : decided.income,
      children: s.children.map(c => ({
        grade: c.grade, special_needs: decided.specialNeeds || c.special_needs,
        prices: found.pricePeriods.map(p => ({ months: p.months, full: p.full, after_free_hours: p.after_free_hours }))
      })),
      sibling_shares: s.siblingShares, local_schemes: s.localSchemes
    };
    if (given.drop === 'yes' && decided.useDrop !== false) {
      found.given.income_after_lasting_drop = decided.newIncome === undefined ? Number(given.newIncome) : decided.newIncome;
    }
    found.fee = Engine.explainFee(found.given);
    found.covers = i => found.pricePeriods[i].to >= found.period.from;
    found.outcome = Engine.outcome(found.fee.children, found.covers);

    const route = Engine.answer('event', { what: 'application', private_school: false, same_home: s.children.every(c => c.same_home) });
    if (route.goes_to === 'person') found.reasons.push('R03');
    if (given.severance === 'yes') found.reasons.push('R04');
    found.reasons.push(...found.fee.reasons);
    if (given.notInformed === 'yes' && found.ordinaryStart > found.yearStarts) found.reasons.push('R13');
    return found;
  }

  /* ---------- The way of a case ---------- */
  const STATUS = {
    received: { label: 'Mottatt', next: ['fetching', 'withdrawn'] },
    fetching: { label: 'Henter opplysninger', next: ['ready', 'with_caseworker', 'waiting_for_applicant', 'withdrawn'] },
    waiting_for_applicant: { label: 'Venter på søkeren', next: ['with_caseworker', 'withdrawn'] },
    with_caseworker: { label: 'Hos saksbehandler', next: ['ready', 'waiting_for_applicant', 'withdrawn'] },
    ready: { label: 'Klar for vedtak', next: ['decided', 'withdrawn'] },
    decided: { label: 'Vedtatt', next: ['complaint', 'closed'] },
    complaint: { label: 'Klage hos kommunen', next: ['ready', 'complaint_sent', 'closed'] },
    complaint_sent: { label: 'Hos klageinstansen', next: ['ready', 'closed'] },
    withdrawn: { label: 'Trukket', next: [] },
    closed: { label: 'Avsluttet', next: [] }
  };
  const isComplaint = item => ['complaint', 'complaint_sent'].includes(item.status);
  const isOpen = item => ['with_caseworker', 'waiting_for_applicant'].includes(item.status);

  function move(item, status, who, text) {
    if (item.status && !STATUS[item.status].next.includes(status)) throw new Error(`${item.status} -> ${status}`);
    item.status = status;
    item.log.push({ status, who, text });
  }

  function decide(item, by, day, because) {
    item.found = evaluate(item.scenario, item.answers, item.decided);
    move(item, 'decided', by === 'system' ? 'Systemet' : 'Saksbehandleren', 'Brevet ligger på Min sak.');
    item.letters.push({ found: item.found, by, day, because, complaintBy: Engine.answer('deadline', { what: 'complaint', from: day }).by });
  }

  function submitApplication(s, given) {
    const item = { name: `DEMO-${cases.length + 1}`, scenario: s, answers: structuredClone(given), decided: {}, log: [], letters: [] };
    item.replyBy = Engine.answer('deadline', { what: 'interim_reply', from: given.applied }).by;
    item.found = evaluate(s, item.answers, item.decided);
    move(item, 'received', 'Systemet', 'Søknaden er kommet fram.');
    move(item, 'fetching', 'Systemet', 'Husholdning, inntekt og SFO-plass er hentet (etterlignet).');
    if (item.found.reasons.length) {
      move(item, 'with_caseworker', 'Systemet', `Sendt til saksbehandler på grunn av ${item.found.reasons.join(', ')}.`);
    } else {
      move(item, 'ready', 'Systemet', 'Prisen er regnet ut, og brevet er laget.');
      decide(item, 'system', given.applied, []);
    }
    cases.push(item);
    return item;
  }

  /* ---------- Form pieces ---------- */
  const YES_NO = [['yes', 'Ja'], ['no', 'Nei']];
  const errorText = id => errors[id] ? `<p class="error" id="${id}-error">${errors[id]}</p>` : '';
  const describedBy = id => errors[id] ? `aria-invalid="true" aria-describedby="${id}-error"` : '';
  const field = (id, label, control, hint) =>
    `<div class="field"><label for="${id}">${label}${hint ? `<span class="hint">${hint}</span>` : ''}</label>${control}${errorText(id)}</div>`;
  const dateInput = (id, value, limits = '') => `<input type="date" id="${id}" value="${escapeHtml(value)}" ${limits} ${describedBy(id)}>`;
  const moneyInput = (id, value) => `<input type="number" id="${id}" min="0" max="9999999" step="1" value="${escapeHtml(value)}" ${describedBy(id)}>`;
  const select = (id, options, chosen) =>
    `<select id="${id}" ${describedBy(id)}>${options.map(([value, text]) => `<option value="${value}" ${value === chosen ? 'selected' : ''}>${text}</option>`).join('')}</select>`;
  const radios = (name, legend, options, chosen, hint) =>
    `<fieldset id="${name}" ${describedBy(name)}><legend>${legend}${hint ? `<span class="hint">${hint}</span>` : ''}</legend>${options.map(([value, text]) =>
      `<label class="option"><input type="radio" name="${name}" value="${value}" ${value === chosen ? 'checked' : ''}><span>${text}</span></label>`).join('')}${errorText(name)}</fieldset>`;
  const checkbox = (id, text, checked) =>
    `<label class="option"><input type="checkbox" id="${id}" ${checked ? 'checked' : ''} ${describedBy(id)}><span>${text}</span></label>${errorText(id)}`;
  const errorSummary = () => Object.keys(errors).length
    ? `<div class="note" role="alert"><p><strong>Rett dette før du går videre:</strong></p>${Object.entries(errors).map(([id, text]) => `<p><a href="#${id}" data-jump="${id}">${text}</a></p>`).join('')}</div>`
    : '';
  const chosenRadio = name => (document.querySelector(`input[name="${name}"]:checked`) || {}).value;

  /* A whole, positive number of kroner from a number field, or an error next to it. */
  function readKroner(id, text, lowest, highest = 9999999) {
    const value = byId(id).valueAsNumber;
    if (Number.isInteger(value) && value >= lowest && value <= highest) return value;
    errors[id] = text;
    return null;
  }

  /* ---------- Screen 1: the application ---------- */
  const RELATIONS = { applicant: ['Søker', 'ID-porten'], spouse: ['Ektefelle', 'Folkeregisteret'], cohabitant: ['Samboer uten felles barn', null] };
  const madeUp = register => `<span class="tag">${register ? `${register} (etterlignet)` : 'lagt til av søkeren'}</span>`;

  function childFacts(c) {
    return `<h4>${c.name}</h4><dl>
      <dt>Skole, trinn og plass</dt><dd>Eksempel skole, ${c.grade}. trinn ${madeUp('SFO-systemet')}</dd>
      ${c.grade > RATES.lastGradeIncome ? `<dt>Plass på grunn av særlige behov</dt><dd>${c.special_needs ? 'Ja' : 'Nei'}</dd>` : ''}
      <dt>Bor fast hos begge foreldrene</dt><dd>${c.shared ? 'Ja' : 'Nei'}. ${c.same_home ? 'Folkeregistrert hos søkeren' : 'Folkeregistrert hos den andre forelderen'} ${madeUp('Folkeregisteret')}</dd></dl>`;
  }

  function cohabitingFields() {
    const rows = answers.periods.map((p, i) => `<div class="row"><div>${field(`from${i}`, `Periode ${i + 1}: fra`, dateInput(`from${i}`, p.from))}</div>
      <div>${field(`to${i}`, `Periode ${i + 1}: til`, dateInput(`to${i}`, p.to), 'Tomt betyr at dere bor sammen nå.')}</div></div>`).join('');
    return `<fieldset class="nested"><legend>Når har dere bodd sammen de siste 18 månedene?<span class="hint">Samboer uten felles barn står ikke i Folkeregisteret, så dette må søkeren opplyse om.</span></legend>${rows}</fieldset>`;
  }

  function dropFields() {
    return `<div class="nested">${field('newIncome', 'Ny inntekt for husholdningen, regnet over tolv måneder (kroner)', moneyInput('newIncome', answers.newIncome))}${choice('V8')}
      ${checkbox('documents', 'Dokumentasjon er lagt ved (etterlignet, ingen fil lastes opp). Det kan være de tre siste lønnsslippene, vedtak fra Nav eller bekreftelse på studier.', answers.documents)}</div>`;
  }

  function applyView() {
    const suggested = Engine.suggestSchoolYear(answers.applied);
    const years = ['2026-08-01', '2027-08-01'].filter(y => y <= suggested || answers.applied >= '2027-01-01');
    const groups = SCENARIO_GROUPS.map(([label, belongs]) => `<optgroup label="${label}">${SCENARIOS.filter(belongs).map(s =>
      `<option value="${s.id}" ${s === scenario ? 'selected' : ''}>${s.label}</option>`).join('')}</optgroup>`).join('');
    return `<section class="card"><h2 tabindex="-1">Velg en oppdiktet sak</h2>
      ${field('scenario', 'Sak', `<select id="scenario">${groups}</select>`, 'Saken står i stedet for innlogging og svar fra registrene.')}</section>
    ${notTaken ? `<div class="note" role="alert"><p><strong>Kommunen tar ikke denne saken.</strong> SFO ved private grunnskoler er ikke med i kommunens ordning. Skolene har egne tilskudd fra staten. Spør skolen.</p><p class="small">${ruleRef('R01')}</p></div>` : ''}
    <form id="applyForm" class="card" novalidate><h2>Søk om lavere pris for SFO</h2>
      <p>Ingen skal betale mer enn seks prosent av husholdningens inntekt per barn. Opplysningene under er hentet for søkeren. <span class="small muted">${ruleRef('R05')}</span></p>${errorSummary()}
      <h3>De voksne</h3>
      <dl>${scenario.adults.map(p => `<dt>${RELATIONS[p.relation][0]}</dt><dd>${p.name} ${madeUp(RELATIONS[p.relation][1])}</dd>`).join('')}</dl>
      ${scenario.adults.some(isCohabitantAlone) ? cohabitingFields() : ''}
      <h3>Barna med plass i SFO</h3>${scenario.children.map(childFacts).join('')}
      ${scenario.privateSchool ? '<p>SFO drives av en privat grunnskole.</p>' : ''}
      <h3>Om søknaden</h3>
      ${field('applied', 'Dato søknaden sendes', dateInput('applied', answers.applied, `min="${FIRST_DAY}" max="${LAST_DAY}"`), 'Prøv ulike datoer fra 1. juni 2026 til 31. juli 2027, og se når vedtaket gjelder fra.')}
      ${field('year', 'Hvilket skoleår gjelder søknaden?', select('year', years.map(y => [y, schoolYear(y) + (y === suggested ? ' (foreslått)' : '')]), answers.year))}
      ${choice('V5')}
      ${answers.applied > answers.year ? radios('notInformed', 'Søker du sent fordi du ikke fikk vite om ordningen?', YES_NO, answers.notInformed) : ''}
      ${radios('whole', 'Skal søknaden gjelde så lenge barnet går i SFO?', YES_NO, answers.whole, 'Da henter kommunen nye tall hver sommer, og søkeren slipper å søke på nytt.')}
      ${radios('drop', 'Har inntekten falt varig i år?', YES_NO, answers.drop)}
      ${answers.drop === 'yes' ? dropFields() : ''}
      ${radios('severance', 'Har noen i husholdningen fått etterlønn eller etterpensjon i inntektsåret?', YES_NO, answers.severance)}
      ${checkbox('confirmed', 'Opplysningene stemmer.', answers.confirmed)}
      <div class="row"><button class="button">Send søknaden</button></div></form>`;
  }

  function readApplication() {
    for (const name of ['notInformed', 'whole', 'drop', 'severance']) answers[name] = chosenRadio(name) || answers[name];
    for (const id of ['applied', 'year', 'newIncome']) if (byId(id)) answers[id] = byId(id).value;
    for (const id of ['documents', 'confirmed']) if (byId(id)) answers[id] = byId(id).checked;
    if (byId('from0')) answers.periods = answers.periods.map((_, i) => ({ from: byId(`from${i}`).value, to: byId(`to${i}`).value }));
  }

  function checkApplication() {
    errors = {};
    if (!isAllowedDate(answers.applied)) errors.applied = 'Velg en dato fra 1. juni 2026 til 31. juli 2027.';
    else if (Engine.answer('period', { applied: answers.applied, year_starts: answers.year }).from.endsWith('-07-01')) {
      errors.year = 'Bare juli er igjen av dette skoleåret, og juli er uten betaling. Velg neste skoleår.';
    }
    if (scenario.adults.some(isCohabitantAlone)) {
      if (!answers.periods.some(p => p.from)) errors.from0 = 'Velg datoen dere begynte å bo sammen.';
      answers.periods.forEach((p, i) => {
        if (p.to && p.to < p.from) errors[`to${i}`] = 'Til-datoen må være etter fra-datoen.';
        if (p.to && !p.from) errors[`from${i}`] = 'Velg fra-datoen for perioden.';
      });
    }
    if (answers.drop === 'yes') {
      readKroner('newIncome', 'Skriv den nye inntekten i hele kroner.', 0);
      if (!answers.documents) errors.documents = 'Dokumentasjon må være med når inntekten har falt varig.';
    }
    if (!answers.confirmed) errors.confirmed = 'Kryss av for at opplysningene stemmer.';
  }
  const isAllowedDate = day => day >= FIRST_DAY && day <= LAST_DAY;

  /* ---------- The calculation, line by line, with the rule behind each line ---------- */
  const line = (text, amount, why, kind = '') => `<li class="${kind}"><span>${text}</span><span class="amount">${amount}</span><span class="why">${why}</span></li>`;
  const lines = content => `<ul class="lines">${content}</ul>`;

  /* The price periods the decision covers, cut to its first day. Neighbours with the same figures become one. */
  function coveredPeriods(found, childResult, sameFigures) {
    const rows = [];
    found.pricePeriods.forEach((p, i) => {
      if (!found.covers(i)) return;
      const row = { from: p.from < found.period.from ? found.period.from : p.from, to: p.to, food: p.food, ...(childResult.periods && childResult.periods[i]) };
      if (rows.length && sameFigures(last(rows), row)) last(rows).to = row.to;
      else rows.push(row);
    });
    return rows;
  }
  const sameCalculation = (a, b) => ['full', 'after_free_hours', 'base', 'amount', 'food'].every(key => a[key] === b[key]);
  const sameBill = (a, b) => a.amount === b.amount && a.food === b.food;

  function incomeLines(item, found) {
    const { fee } = found, outside = found.adults.find(a => !a.counts), cohabitant = found.adults.find(isCohabitantAlone);
    let content = line(`Voksne som regnes med: ${found.adults.filter(a => a.counts).length}${outside ? `. ${outside.name} regnes ikke med, for de har bodd sammen i ${outside.days} av de siste dagene, og 365 kreves` : ''}`,
      '', ruleRef('R02') + (cohabitant ? choice('V6') : ''));
    if (fee.usesDrop) content += line('Ny inntekt etter varig nedgang, over tolv måneder', kroner(fee.income), ruleRef('R10') + choice('V8'));
    else if (item.decided.income !== undefined) content += line('Inntekt fastsatt av saksbehandleren', kroner(fee.income), ruleRef('R11'));
    else {
      const from = item.scenario.fromTaxReturn ? 'fra skattemeldingen, for skatteoppgjøret er ikke klart' : 'fra Skatteetaten';
      content += line(`Husholdningens inntekt i ${found.incomeYear} (${from}, etterlignet)`, fee.income === null ? 'mangler' : kroner(fee.income),
        ruleRef('R04') + choice('V7') + (item.scenario.fromTaxReturn ? choice('V11') : ''));
    }
    if (fee.cap !== null) content += line(`Seks prosent: ${kroner(fee.income)} × ${number(RATES.incomeShare, 2)}`, `${kroner(fee.cap, 2)} i året`, ruleRef('R05'));
    return content;
  }

  const FIXED_ANSWERS = {
    free_special_needs: ['Gratis plass uansett inntekt', 'R08'],
    free_hours_only: ['Plassen er på tolv timer eller mindre, så den er gratis uansett inntekt', 'R07'],
    free_local_scheme: ['Kommunen gir gratis plass uansett inntekt', 'R20'],
    not_covered: ['Barn over 4. trinn uten særlige behov er ikke med', 'R08'],
    price_missing: ['Kommunens pris mangler, så prisen kan ikke regnes ut', 'R07'],
    income_missing: ['Inntekten mangler, så prisen kan ikke regnes ut', 'R11']
  };

  function childLines(item, found, result) {
    if (result.status !== 'priced') {
      const [text, rule] = FIXED_ANSWERS[result.status];
      return line(text, result.periods ? kroner(0) : 'ingen pris', ruleRef(rule), result.periods ? 'sum' : '');
    }
    const { fee, pricePeriods } = found, freeHours = result.grade <= RATES.lastGradeFreeHours;
    let content = pricePeriods.filter(p => p.with_food).map(p => line(`Kommunens pris uten mat: ${number(p.with_food)} − ${number(p.food)}`, kroner(p.full), ruleRef('R16'))).join('');
    content += line(`Full pris for hele skoleåret: ${pricePeriods.map(p => `${p.months} × ${number(p.full)}`).join(' + ')}`, kroner(result.yearPrice), ruleRef('R05') + choice('V5') + choice('V3'));
    content += result.capApplies
      ? line(`Mer enn seks prosent, så prisen settes ned: ${number(fee.cap, 2)} / ${RATES.monthsPaid}`, `${kroner(fee.cap / RATES.monthsPaid, 2)} i måneden`, ruleRef('R05'))
      : line('Ikke mer enn seks prosent, så full pris står', 'uendret', ruleRef('R05'));

    const rows = coveredPeriods(found, result, sameCalculation);
    rows.forEach((row, i) => {
      const step = (text, amount, why, kind) => line(rows.length > 1 ? `Fra ${longDate(row.from)}: ${text}` : capital(text), amount, i ? '' : why, kind);
      if (result.capApplies && row.base === row.full) content += step('kommunens pris er lavere denne måneden, så den gjelder', kroner(row.full), ruleRef('R05'));
      if (item.scenario.siblingShares) {
        content += step(`barn nummer ${result.place.number} i rekken betaler ${number(result.place.share * 100)} prosent`, kroner(row.afterSiblings, 2), ruleRef('R06') + choice('V13'));
      }
      if (freeHours) content += step(`de gratis timene trekkes fra: × ${number(row.after_free_hours)} / ${number(row.full)}`, kroner(row.afterFreeHours, 2), ruleRef('R07') + choice('V2'));
      result.schemes.forEach(s => { content += step(`kommunens egen ordning for inntekt under ${kroner(s.income_below)}`, kroner(s.price), ruleRef('R20')); });
      content += step('pris per måned, rundet ned til hele kroner', kroner(row.amount), choice('V1'), 'sum');
    });
    return content;
  }

  function foodLines(found, result) {
    if (result.status === 'not_covered') return '';
    return coveredPeriods(found, result, (a, b) => a.food === b.food).filter(row => row.food)
      .map((row, i) => line(`Mat kommer i tillegg fra ${longDate(row.from)}`, `${kroner(row.food)} i måneden`, i ? '' : ruleRef('R16'))).join('');
  }

  function calculation(item, found) {
    const children = found.fee.children.map((result, i) =>
      `<h4>${item.scenario.children[i].name}, ${result.grade}. trinn</h4>${lines(childLines(item, found, result) + foodLines(found, result))}`).join('');
    const late = found.period.from > found.yearStarts;
    const why = ruleRef(item.decided.fromAugust ? 'R13' : 'R12') + (late ? choice('V4') : '');
    return `<h4>Felles for alle barna</h4>${lines(incomeLines(item, found))}${children}
      <h4>Perioden</h4>${lines(line(`Søknad ${longDate(item.answers.applied)}. Vedtaket gjelder fra ${longDate(found.period.from)} til ${longDate(found.period.to)}`, '', why))}`;
  }

  /* ---------- The letter ---------- */
  const OUTCOMES = { granted: 'Søknaden er innvilget', denied: 'Søknaden er avslått', free: 'Plassen er gratis' };
  const DEMO_MARK = '<p class="demo-mark">Demo. Oppdiktet sak.</p>';

  function outcomeText(item, found) {
    const { children } = found.fee, inScheme = children.filter(c => c.status !== 'not_covered');
    if (found.outcome === 'granted') return 'Inntekten i husholdningen gir lavere pris for minst ett barn.';
    if (found.outcome === 'free') return 'Plassen er gratis uansett inntekt, så dere betaler ikke for den.';
    if (!inScheme.length) return 'Vilkåret om at barnet går på 1. til 4. trinn, er ikke oppfylt.';
    const stillGiven = [inScheme.some(c => c.grade <= RATES.lastGradeFreeHours) && 'de tolv gratis timene', item.scenario.siblingShares && 'søskenrabatten'].filter(Boolean);
    return `Betalingen for skoleåret er ikke mer enn seks prosent av inntekten for noen av barna. Det er et vilkår for å få lavere pris.${stillGiven.length ? ` ${capital(stillGiven.join(' og '))} gjelder likevel.` : ''}`;
  }

  function billRows(item, found) {
    return found.fee.children.map((result, i) => {
      const { name } = item.scenario.children[i];
      if (!result.periods) return `<tr><td>${name}</td><td class="number">ikke med</td><td class="number">–</td></tr>`;
      return coveredPeriods(found, result, sameBill).map(row => `<tr><td>${name}<br><span class="small muted">${longDate(row.from)} til ${longDate(row.to)}</span></td>
        <td class="number">${kroner(row.amount)}</td><td class="number">${row.food ? kroner(row.food) : '–'}</td></tr>`).join('');
    }).join('');
  }

  function priceSentence(item, found, result, i) {
    if (result.status !== 'priced') return '';
    const freeHours = result.grade <= RATES.lastGradeFreeHours;
    const prices = found.pricePeriods.map(p => `${kroner(p.full)}${freeHours ? ` (${kroner(p.after_free_hours)} når de gratis timene er trukket fra)` : ''} fra ${longDate(p.from)}`).join(' og ');
    const share = result.place.share < 1 ? ` Søskenrabatt: dere betaler ${number(result.place.share * 100)} prosent for barnet.` : '';
    const scheme = result.schemes.map(s => ` Kommunens egen ordning gir ${kroner(s.price)} i måneden når inntekten er under ${kroner(s.income_below)}. Den laveste prisen er brukt.`).join('');
    return `<p>${item.scenario.children[i].name}: Kommunens fulle pris per måned er ${prices}. Årsprisen er ${kroner(result.yearPrice)}. Det er ${result.capApplies ? 'mer enn seks prosent, så prisen er satt ned' : 'ikke mer enn seks prosent, så prisen er ikke satt ned'}.${freeHours ? ' De tolv gratis timene er trukket fra til slutt.' : ''}${share}${scheme}</p>`;
  }

  function incomeSentence(item, found) {
    const { fee, incomeYear } = found;
    if (fee.income === null || fee.children.every(c => c.status !== 'priced')) return '';
    const source = fee.usesDrop ? 'Husholdningens nye inntekt over tolv måneder er' :
      item.decided.income !== undefined ? 'Saksbehandleren har fastsatt husholdningens inntekt til' : `Husholdningens samlede inntekt i ${incomeYear} var`;
    const taxReturn = item.scenario.fromTaxReturn ? ' Tallet er fra skattemeldingen, for skatteoppgjøret er ikke klart.' : '';
    return `<p>${source} ${kroner(fee.income)}. Seks prosent er ${kroner(fee.cap, 2)} i året for hvert barn, eller ${kroner(fee.cap / RATES.monthsPaid, 2)} i måneden i ${RATES.monthsPaid} måneder.${taxReturn}</p>`;
  }

  function letterMarkup(item, letter) {
    const { found } = letter, { children } = found.fee;
    const sources = [regulation('2-4'), regulation('2-5'), circular];
    if (children.some(c => c.status === 'free_special_needs')) sources.push(regulation('2-3'));
    if (children.some(c => c.grade <= RATES.lastGradeFreeHours)) sources.push(educationAct);
    return `<article class="letter" aria-label="Brev">${DEMO_MARK}
      <p class="small muted">Eksempel kommune · Sak ${item.name} · ${longDate(letter.day)}<br>Til Forelder A</p>
      <h3>${OUTCOMES[found.outcome]}</h3><p>${outcomeText(item, found)}</p>
      <h4>Dette skal dere betale</h4>
      <table><thead><tr><th scope="col">Barn og periode</th><th scope="col" class="number">SFO per måned</th><th scope="col" class="number">Mat per måned</th></tr></thead><tbody>${billRows(item, found)}</tbody></table>
      <p>Vedtaket gjelder fra ${longDate(found.period.from)} til ${longDate(found.period.to)}. Juli er uten betaling.</p>
      <h4>Slik har vi regnet</h4>${incomeSentence(item, found)}${children.map((c, i) => priceSentence(item, found, c, i)).join('') || ''}
      ${children.every(c => c.status !== 'priced') ? `<p>${outcomeText(item, found)} Det trengs ikke noe regnestykke.</p>` : ''}
      ${letter.because.length ? `<h4>Dette har saksbehandleren lagt vekt på</h4><p>${letter.because.join(' ')}</p>` : ''}
      <h4>Reglene vi har brukt</h4><p>${sources.map(link).join(', ')}.</p>
      <h4>Dere kan klage</h4><p>Fristen er tre uker fra dere fikk brevet. Kom det fram ${longDate(letter.day)}, er siste dag ${longDate(letter.complaintBy)}. Send klagen til kommunen fra «Min sak», og velg hva dere mener er feil. En saksbehandler ser på saken på nytt. Endres ikke vedtaket, avgjør kommunens klageinstans klagen. Se ${link(administrationAct('28'))} og ${link(administrationAct('29'))}.</p>
      <p>Dere kan be om at vedtaket ikke settes i verk før klagen er avgjort. Dere har rett til å se dokumentene i saken. Se ${link(administrationAct('27'))}.</p>
      <p>${letter.by === 'system' ? 'Et datasystem har fattet vedtaket. Dere kan be kommunen om å få snakke med en saksbehandler.' : 'En saksbehandler har fattet vedtaket.'}</p>
      ${DEMO_MARK}</article>`;
  }

  /* ---------- Screen 2: the applicant's case ---------- */
  const COMPLAINT_REASONS = [['income', 'Inntekten er feil'], ['household', 'Feil personer er regnet med'], ['price', 'Kommunens pris er feil'], ['start', 'Vedtaket burde gjelde fra en tidligere dato']];
  const statusMark = item => `<span class="status">${STATUS[item.status].label}</span>`;

  function waitingMarkup(item) {
    const reasons = `<p>En saksbehandler må se på saken fordi:</p><ul>${item.found.reasons.map(id => `<li>${taskFor(item, id).problem} <span class="small muted">${ruleRef(id)}</span></li>`).join('')}</ul>`;
    const message = `<div class="note"><p><strong>Melding fra kommunen</strong></p><p>${item.message}</p></div>
      <form id="replyForm"><div class="row"><button class="button">Svar at opplysningene er sendt (etterlignet)</button></div></form>`;
    return `<p>Er saken ikke avgjort innen ${longDate(item.replyBy)}, får søkeren et foreløpig svar. <span class="small muted">${ruleRef('R18')}</span></p>
      ${item.status === 'waiting_for_applicant' ? message : reasons}
      <div class="row"><button class="button second" data-action="withdraw">Trekk søknaden</button></div>`;
  }

  function complaintForm(letter) {
    return `<section class="card"><h2>Klag på vedtaket</h2>
      <p>Siste dag er ${longDate(letter.complaintBy)} hvis brevet kom fram ${longDate(letter.day)}. Ender fristen på en lørdag, søndag eller helligdag, flyttes den til neste virkedag. <span class="small muted">${ruleRef('R19')}</span></p>
      <form id="complaintForm" novalidate>${errorSummary()}
        ${field('complaintDay', 'Dato klagen sendes', dateInput('complaintDay', Engine.addDays(letter.day, 7), `min="${letter.day}"`))}
        ${field('complaintReason', 'Hva mener du er feil?', select('complaintReason', COMPLAINT_REASONS))}
        ${checkbox('complaintWait', 'Jeg ber om at vedtaket ikke settes i verk før klagen er avgjort.', false)}
        <div class="row"><button class="button">Send klagen</button></div></form></section>`;
  }

  function nextYearMarkup(item, letter) {
    const older = item.scenario.children.map(c => ({ ...c, grade: c.grade + 1 }));
    const next = Engine.answer('event', { what: 'new_year', application_still_holds: item.answers.whole === 'yes' });
    if (older.every(c => c.grade > RATES.lastGradeIncome)) return '';
    if (next.new_application) return `<section class="card"><h2>Neste sommer</h2><p>Søknaden gjaldt bare ett skoleår, så dere må søke på nytt. <span class="small muted">${ruleRef('R14')}</span></p></section>`;
    const income = item.nextIncome === undefined ? letter.found.fee.income || 0 : item.nextIncome;
    const starts = Engine.addDays(letter.found.period.to, 1);
    const found = evaluate({ ...item.scenario, children: older }, { ...item.answers, applied: starts, year: starts, drop: 'no', notInformed: 'no', severance: 'no' }, { income, afterFreeHours: item.decided.afterFreeHours });
    const rows = found.fee.children.map((result, i) => {
      const why = result.grade === RATES.lastGradeIncome ? `På 4. trinn er det ingen gratis timer. ${ruleRef('R07')}` : '';
      return line(`${older[i].name}, ${result.grade}. trinn`, result.periods ? `${kroner(result.periods[0].amount)} i måneden` : 'til saksbehandler', why);
    }).join('');
    return `<section class="card"><h2>Neste sommer: ny pris uten ny søknad</h2>
      <p>Søknaden gjelder så lenge barnet går i SFO. Kommunen henter ny inntekt og fatter nytt vedtak før 1. august. <span class="small muted">${ruleRef('R14')}</span></p>
      <form id="nextYearForm" novalidate>${field('nextIncome', `Oppdiktet inntekt i ${found.incomeYear} (kroner)`, moneyInput('nextIncome', income), 'Kommunens siste pris er brukt også for neste år.')}
        <button class="button second">Regn ut</button></form>
      <h3>Prisen i ${schoolYear(starts)}</h3>${lines(rows)}</section>`;
  }

  function caseView() {
    if (!current) return '<section class="card"><h2 tabindex="-1">Min sak</h2><p>Du har ikke sendt noen søknad ennå.</p><button class="button" data-view="apply">Gå til søknaden</button></section>';
    const item = current, letter = last(item.letters);
    let content = `<section class="card">${field('pickCase', 'Velg sak', select('pickCase', cases.map(c => [c.name, `${c.name}: ${c.scenario.label}`]), item.name))}
      <h2 tabindex="-1">Sak ${item.name}</h2><p>Status: ${statusMark(item)}</p>${isOpen(item) ? waitingMarkup(item) : ''}
      <h3>Hva som har skjedd</h3><ol>${item.log.map(entry => `<li><strong>${STATUS[entry.status].label}</strong> (${entry.who}). ${entry.text}</li>`).join('')}</ol></section>`;
    if (!letter) return content;
    content += `<section class="card"><h2>${isComplaint(item) ? 'Vedtaket det er klaget på' : 'Vedtaket'}: ${OUTCOMES[letter.found.outcome].toLowerCase()}</h2>
      <p>${letter.by === 'system' ? 'Avgjort av systemet' : 'Avgjort av en saksbehandler'} ${longDate(letter.day)}. <span class="small muted">${ruleRef('R15')}</span></p>${choice('V10')}
      <h3>Regnestykket og reglene bak</h3>${calculation(item, letter.found)}</section>
      <section class="card"><h2>Brevet</h2>${letterMarkup(item, letter)}</section>`;
    if (item.status === 'decided') content += complaintForm(letter);
    if (['decided', 'closed'].includes(item.status)) content += nextYearMarkup(item, letter);
    return content;
  }

  /* ---------- Screen 3: the caseworker ----------
   * Each reason a case is here has a problem, a question with fixed answers, and sometimes an amount to fill in.
   * The text of the chosen answer is the reasoning in the letter. */
  const SEND_TAX_RETURN = 'Send siste skattemelding og opplysninger om inntekt som ikke er forhåndsutfylt.';
  const INCOME_FIELD = { id: 'taskIncome', key: 'income', label: 'Inntekt som skal brukes (kroner i året)', lowest: 1 };

  const TASKS = {
    R03: {
      problem: 'Barnet er folkeregistrert hos den andre forelderen.', question: 'Hvem skal søke?', choice: 'V9', ask: 'Forelderen barnet er folkeregistrert hos, må søke selv. Det er inntekten i den husholdningen som teller.',
      options: [{ says: 'Folkeregisteret er rettet: barnet er folkeregistrert hos søkeren.', decided: {} }]
    },
    R04: {
      problem: 'Søkeren oppgir etterlønn eller etterpensjon i inntektsåret.', question: 'Skal etterlønnen regnes med?', ask: 'Send dokumentasjon på etterlønnen og inntekten til den som døde.', amount: INCOME_FIELD,
      options: [
        { says: 'Etterlønnen er ikke regnet med, for inntekten var under 1,5 ganger folketrygdens grunnbeløp da personen døde.', decided: {} },
        { says: 'Etterlønnen er regnet med, for inntekten var ikke under 1,5 ganger folketrygdens grunnbeløp da personen døde.', decided: {} }
      ]
    },
    R07: {
      problem: 'Kommunens pris etter de gratis timene mangler.', question: 'Hvor er prisen hentet fra?', ask: null, amount: { id: 'taskPrice', key: 'afterFreeHours', label: 'Pris per måned etter de gratis timene (kroner, ikke mer enn full pris)', lowest: 0 },
      options: [{ says: 'Prisen etter de gratis timene er hentet fra kommunens vedtatte satser.', decided: {} }]
    },
    R08: {
      problem: 'Barnet går over 4. trinn, og plassen er ikke registrert med særlige behov.', question: 'Er barnet med i ordningen?', ask: null,
      options: [
        { says: 'Barnet går over 4. trinn og har ikke plass på grunn av særlige behov.', decided: {} },
        { says: 'SFO-systemet er rettet: plassen er gitt på grunn av særlige behov.', decided: { specialNeeds: true } }
      ]
    },
    R10: {
      problem: 'Søkeren oppgir at inntekten har falt varig. Det må vurderes.', question: 'Er nedgangen varig?', choice: 'V8', ask: 'Send de tre siste lønnsslippene, vedtak fra Nav eller bekreftelse på studier.', amount: { id: 'taskNewIncome', key: 'newIncome', label: 'Ny inntekt over tolv måneder (kroner)', lowest: 0 },
      options: [
        { says: 'Nedgangen er varig. De tre siste lønnsslippene viser samme lavere inntekt.', decided: {} },
        { says: 'Nedgangen er varig. Den er dokumentert med vedtak fra Nav.', decided: {} },
        { says: 'Nedgangen er ikke varig. Dokumentasjonen viser at den gjelder noen få måneder.', decided: { useDrop: false } }
      ]
    },
    R11: {
      problem: 'Inntekten mangler, eller den er null kroner i svaret fra Skatteetaten. Null kan bety flere ting.', question: 'Hva bygger inntekten på?', ask: SEND_TAX_RETURN, amount: INCOME_FIELD,
      options: [
        { says: 'Inntekten er hentet fra siste skattemelding, som søkeren har sendt inn.', decided: {} },
        { says: 'Inntekten er dokumentert med lønnsslipper og kontoutskrifter fra søkeren.', decided: {} }
      ]
    },
    R13: {
      problem: 'Søkeren sier at kommunen ikke informerte om ordningen.', question: 'Informerte kommunen godt nok?', ask: null,
      options: [
        { says: 'Kommunen informerte for dårlig om ordningen, så vedtaket gjelder fra 1. august.', decided: { fromAugust: true } },
        { says: 'Kommunen informerte om ordningen før skolestart, så vedtaket følger søknadsdatoen.', decided: {} }
      ]
    }
  };
  const SHIELDED_PROBLEM = 'Én person er skjermet i registeret, så inntekten er ikke fullstendig.';
  const taskFor = (item, id) => id === 'R11' && item.scenario.shielded ? { ...TASKS.R11, problem: SHIELDED_PROBLEM } : TASKS[id];

  const COMPLAINT_ANSWERS = {
    change: 'Vedtaket er endret etter klagen.',
    send: 'Vedtaket er ikke endret. Klagen er sendt til kommunens klageinstans.',
    late: 'Klagen kom for sent og blir ikke behandlet.',
    stand: 'Klagen førte ikke fram. Vedtaket blir stående.'
  };

  function taskMarkup(item, id) {
    const task = taskFor(item, id), name = `task-${id}`;
    const known = { R04: item.found.registerIncome, R10: item.answers.newIncome }[id];
    const amount = task.amount && field(task.amount.id, task.amount.label, moneyInput(task.amount.id, known || ''));
    return `<h3>${task.problem}</h3><p class="small muted">${ruleRef(id)}</p>${task.choice ? choice(task.choice) : ''}
      ${radios(name, task.question, task.options.map((option, i) => [String(i), option.says]))}${amount || ''}`;
  }

  function caseworkMarkup(item) {
    const questions = item.found.reasons.map(id => taskFor(item, id).ask).filter(Boolean);
    return `<form id="taskForm" novalidate>${errorSummary()}${item.found.reasons.map(id => taskMarkup(item, id)).join('')}
      <p class="small">Teksten du velger, kommer med i brevet som begrunnelse.</p>
      <div class="row"><button class="button">Avgjør saken</button></div></form>
      ${questions.length ? `<form id="askForm"><h3>Mangler det noe?</h3>${field('question', 'Be søkeren om', select('question', questions.map((text, i) => [String(i), text])))}<button class="button second">Send meldingen</button></form>` : ''}`;
  }

  function complaintMarkup(item) {
    const { complaint } = item, letter = last(item.letters), late = complaint.day > letter.complaintBy;
    const allowed = item.status === 'complaint_sent' ? ['change', 'stand'] : late ? ['late', 'change', 'send'] : ['change', 'send'];
    return `<h3>Klagen</h3><p>«${complaint.reason}.» Sendt ${longDate(complaint.day)}. Siste dag var ${longDate(letter.complaintBy)}. ${late ? '<strong>Klagen kom for sent.</strong> Vurder om den likevel skal behandles.' : 'Klagen kom i tide.'} ${complaint.wait ? 'Søkeren ber om at vedtaket ikke settes i verk ennå.' : ''} <span class="small muted">${ruleRef('R19')}</span></p>
      <form id="complaintAnswerForm" novalidate>${errorSummary()}
      ${radios('complaintAnswer', item.status === 'complaint_sent' ? 'Hva bestemmer klageinstansen?' : 'Hva bestemmer du?', allowed.map(key => [key, COMPLAINT_ANSWERS[key]]))}
      <fieldset class="nested"><legend>Hvis vedtaket endres</legend>
        ${field('changedIncome', 'Inntekt som skal brukes (kroner i året)', moneyInput('changedIncome', letter.found.fee.income || ''), 'La tallet stå hvis inntekten er riktig.')}
        ${checkbox('changedStart', `Vedtaket gjelder fra ${longDate(letter.found.yearStarts)}`, letter.found.period.from === letter.found.yearStarts)}</fieldset>
      <div class="row"><button class="button">Lagre avgjørelsen</button></div></form>`;
  }

  function workMarkup(item) {
    const { found, scenario: s } = item;
    const facts = `<dl><dt>Søknadsdato</dt><dd>${longDate(item.answers.applied)}</dd><dt>Skoleår</dt><dd>${schoolYear(found.yearStarts)}</dd>
      <dt>Barn</dt><dd>${s.children.map(c => `${c.name}, ${c.grade}. trinn${s.shielded ? '' : ', Eksempel skole'}`).join('<br>')}</dd>
      <dt>Inntekt i ${found.incomeYear}</dt><dd>${found.registerIncome === null ? 'Mangler' : kroner(found.registerIncome)} ${madeUp('Skatteetaten')}</dd>
      ${item.replied ? '<dt>Svar fra søkeren</dt><dd>Opplysningene er sendt (etterlignet).</dd>' : ''}</dl>`;
    const work = item.status === 'waiting_for_applicant' ? `<p>Venter på svar fra søkeren. Meldingen var: «${item.message}»</p>` : isComplaint(item) ? complaintMarkup(item) : caseworkMarkup(item);
    return `<section class="card"><h2 tabindex="-1" id="workHeading">Sak ${item.name}</h2>
      ${s.shielded ? '<p class="note">En person i saken er skjermet. Bare saksbehandlere med egen tilgang skal åpne den. Skolen vises ikke.</p>' : ''}
      ${facts}<h3>Regnestykket så langt</h3><details><summary>Vis regnestykket</summary>${calculation(item, found)}</details>${work}</section>`;
  }

  const inQueue = () => cases.filter(c => isOpen(c) || isComplaint(c));

  function queueView() {
    const waiting = inQueue();
    const items = waiting.map(c => `<button class="queue-item" data-case="${c.name}" aria-pressed="${c === picked}"><strong>${c.name}</strong> ${statusMark(c)}<br>${c.scenario.label}<br>
      <span class="small muted">${isComplaint(c) ? `Klage sendt ${longDate(c.complaint.day)}` : `Foreløpig svar innen ${longDate(c.replyBy)}`}</span></button>`).join('');
    return `<div class="queue"><section><h2 tabindex="-1">Saker som venter (${waiting.length})</h2>${items || '<p>Ingen saker venter.</p>'}
      <button class="button second" data-action="fill">Legg inn alle sakene en saksbehandler må avgjøre</button></section>
      <div>${picked ? workMarkup(picked) : '<section class="card"><p>Velg en sak i køen. Saker systemet kan avgjøre alene, kommer ikke hit.</p></section>'}</div></div>`;
  }

  function decideTasks(item) {
    errors = {};
    const decided = { ...item.decided }, because = [];
    for (const id of item.found.reasons) {
      const task = taskFor(item, id), option = task.options[chosenRadio(`task-${id}`)];
      if (!option) { errors[`task-${id}`] = `Velg et svar: ${task.question}`; continue; }
      because.push(option.says);
      Object.assign(decided, option.decided);
      if (task.amount && option.decided.useDrop !== false) {
        const highest = id === 'R07' ? Math.min(...item.found.pricePeriods.map(p => p.full)) : undefined;
        decided[task.amount.key] = readKroner(task.amount.id, `Skriv et tall i hele kroner: ${task.amount.label}`, task.amount.lowest, highest);
      }
    }
    if (Object.keys(errors).length) return render();
    item.decided = decided;
    move(item, 'ready', 'Saksbehandleren', `Avgjort etter ${item.found.reasons.join(', ')}.`);
    decide(item, 'person', Engine.addDays(item.answers.applied, 7), because);
    showCase(item, 'Saken er avgjort.');
  }

  function answerComplaint(item) {
    errors = {};
    const answer = chosenRadio('complaintAnswer'), before = last(item.letters).found;
    if (!answer) errors.complaintAnswer = 'Velg hva som skal skje med klagen.';
    const income = answer === 'change' && byId('changedIncome').value !== '' ? readKroner('changedIncome', 'Skriv inntekten i hele kroner.', 1) : before.fee.income;
    if (Object.keys(errors).length) return render();

    const who = item.status === 'complaint_sent' ? 'Kommunens klageinstans' : 'Saksbehandleren', text = COMPLAINT_ANSWERS[answer];
    if (answer === 'send') move(item, 'complaint_sent', who, text);
    else if (answer === 'change') {
      item.decided = { ...item.decided, fromAugust: byId('changedStart').checked };
      if (income !== before.fee.income) Object.assign(item.decided, { income, useDrop: false });
      move(item, 'ready', who, text);
      decide(item, 'person', Engine.addDays(item.complaint.day, 7), [text, `Søkeren skrev: «${item.complaint.reason}.»`]);
    } else move(item, 'closed', who, text);
    showCase(item, 'Avgjørelsen er lagret.');
  }

  /* ---------- Drawing and events ---------- */
  const VIEWS = { apply: ['Søknad', applyView], case: ['Min sak', caseView], queue: ['Saksbehandler', queueView], about: ['Om demoen', () => ''] };

  function announce(text) {
    byId('announce').textContent = '';
    setTimeout(() => { byId('announce').textContent = text; }, 50);
  }

  function render() {
    byId('nav').innerHTML = Object.entries(VIEWS).map(([id, [label]]) =>
      `<button type="button" data-view="${id}" ${id === view ? 'aria-current="page"' : ''}>${label}${id === 'queue' && inQueue().length ? ` (${inQueue().length})` : ''}</button>`).join('');
    byId('about').hidden = view !== 'about';
    byId('view').innerHTML = VIEWS[view][1]();
    const firstError = document.querySelector('[data-jump]');
    if (firstError) firstError.focus();
  }

  function show(nextView) {
    view = nextView;
    errors = {};
    notTaken = false;
    render();
    window.scrollTo(0, 0);
    document.querySelector(view === 'about' ? '#about h2' : '#view h2').focus({ preventScroll: true });
  }

  function showCase(item, message) {
    current = item;
    picked = null;
    show('case');
    announce(message);
  }

  /* Draw again after a change in a field, and put the focus back on that field. */
  function renderKeepingFocus(control) {
    render();
    const again = control.type === 'radio' ? document.querySelector(`input[name="${control.name}"][value="${control.value}"]`) : byId(control.id);
    again.focus();
  }

  const ACTIONS = {
    withdraw() {
      move(current, 'withdrawn', 'Søkeren', 'Saken er avsluttet uten vedtak.');
      showCase(current, 'Søknaden er trukket.');
    },
    fill() {
      const missing = SCENARIOS.filter(s => s.person && !cases.some(c => c.scenario === s));
      missing.forEach(s => submitApplication(s, startAnswers(s)));
      current = current || cases[0];
      show('queue');
      announce(`${missing.length} saker er lagt i køen.`);
    }
  };

  const SUBMITS = {
    applyForm() {
      readApplication();
      checkApplication();
      if (Object.keys(errors).length) return render();
      if (Engine.answer('event', { what: 'application', private_school: Boolean(scenario.privateSchool), same_home: true }).goes_to === 'nobody') {
        notTaken = true;
        render();
        return byId('scenario').focus();
      }
      const item = submitApplication(scenario, answers);
      answers.confirmed = false;
      showCase(item, 'Søknaden er sendt.');
    },
    replyForm() {
      current.replied = true;
      move(current, 'with_caseworker', 'Søkeren', 'Søkeren har svart.');
      showCase(current, 'Svaret er sendt.');
    },
    complaintForm() {
      errors = {};
      const day = byId('complaintDay').value, letter = last(current.letters);
      if (!day || day < letter.day) errors.complaintDay = 'Velg en dato etter at brevet kom.';
      if (Object.keys(errors).length) return render();
      const [, reason] = COMPLAINT_REASONS.find(([id]) => id === byId('complaintReason').value);
      current.complaint = { day, reason, wait: byId('complaintWait').checked };
      move(current, 'complaint', 'Søkeren', `Søkeren har klaget: «${reason}.»`);
      showCase(current, 'Klagen er sendt.');
    },
    nextYearForm() {
      errors = {};
      const income = readKroner('nextIncome', 'Skriv inntekten i hele kroner.', 0);
      if (income !== null) current.nextIncome = income;
      render();
      byId('nextIncome').focus();
      announce(income === null ? errors.nextIncome : 'Prisen for neste skoleår er regnet ut.');
    },
    taskForm: () => decideTasks(picked),
    complaintAnswerForm: () => answerComplaint(picked),
    askForm() {
      picked.message = byId('question').selectedOptions[0].textContent;
      move(picked, 'waiting_for_applicant', 'Saksbehandleren', 'Kommunen har bedt søkeren om mer.');
      showCase(picked, 'Meldingen er sendt.');
    }
  };

  document.addEventListener('click', event => {
    const target = event.target.closest('[data-view], [data-action], [data-case], [data-jump]');
    if (!target) return;
    const { view: nextView, action, case: name, jump } = target.dataset;
    if (jump) {
      event.preventDefault();
      const control = byId(jump);
      (control.matches('fieldset') ? control.querySelector('input') : control).focus();
    } else if (nextView) {
      if (view === 'apply') readApplication();
      show(nextView);
    } else if (action) ACTIONS[action]();
    else {
      errors = {};
      picked = cases.find(c => c.name === name);
      render();
      byId('workHeading').focus();
      byId('workHeading').scrollIntoView({ block: 'nearest' });
    }
  });

  document.addEventListener('change', event => {
    const control = event.target;
    if (control.id === 'scenario') {
      scenario = SCENARIOS.find(s => s.id === control.value);
      answers = startAnswers(scenario);
      errors = {};
      notTaken = false;
      renderKeepingFocus(control);
    } else if (control.id === 'pickCase') {
      current = cases.find(c => c.name === control.value);
      errors = {};
      renderKeepingFocus(control);
    } else if (view === 'apply') {
      readApplication();
      if (control.id === 'applied' && isAllowedDate(control.value)) answers.year = Engine.suggestSchoolYear(control.value);
      if (['applied', 'year'].includes(control.id) && isAllowedDate(answers.applied) || control.name === 'drop') {
        errors = {};
        renderKeepingFocus(control);
      }
    }
  });

  document.addEventListener('submit', event => {
    event.preventDefault();
    SUBMITS[event.target.id]();
  });

  /* Copied text carries the mark too, also when only a part of a letter is copied. */
  document.addEventListener('copy', event => {
    event.preventDefault();
    event.clipboardData.setData('text/plain', `Demo. Oppdiktet sak.\n${document.getSelection()}`);
  });

  byId('choices').innerHTML = Object.keys(CHOICES).map(choice).join('');
  render();
})();
