/*
 * The page of the demo: invented families, the screens, and what the buttons do. The rules are in engine.js.
 * Everything is kept in memory and is gone when the page is closed. Nothing is stored or sent.
 *
 * The HTML below is put together from the fixed texts in this file and from numbers and dates that have been checked.
 * There is no field for free text, so no text from the visitor ever reaches the page.
 */
(function () {
  'use strict';
  const Engine = globalThis.Engine, kr = Engine.kr;
  const byId = id => document.getElementById(id);
  const unique = list => [...new Set(list)];

  const MONTHS = ['januar', 'februar', 'mars', 'april', 'mai', 'juni', 'juli', 'august', 'september', 'oktober', 'november', 'desember'];
  function longDate(day) {
    const [y, m, d] = day.split('-').map(Number);
    return `${d}. ${MONTHS[m - 1]} ${y}`;
  }
  const yearName = starts => starts.slice(0, 4) + '/' + (Number(starts.slice(0, 4)) + 1);

  // ---------- Invented kommuner, places and families ----------
  const HOME = 'Eksempel kommune', LEAST = 'Eksempel kommune 2', ZONE = 'Eksempel kommune 3';
  const place = given => ({ name: 'Eksempelbarnehagen', kommune: HOME, zone: 'standard', hours: 45, price: 1200, ...given });
  const child = (number, born, given) => ({
    id: 'barn-' + number, name: 'Barn ' + number, born, parents: ['A', 'B'], places: [place()],
    registered_here: true, registered_with_applicant: true, shared_residence: false, ...given
  });
  const adult = (letter, relation, personal_income, given) => ({ name: 'Forelder ' + letter, relation, personal_income, capital_income: 0, ...given });
  const alone = amount => [adult('A', 'applicant', amount)];
  const married = (a, b) => [adult('A', 'applicant', a), adult('B', 'spouse', b)];

  const FAMILIES = [
    { id: 'par', label: 'To voksne og ett barn', adults: married(200000, 150000), children: [child(1, '2023-04-11', { shared_residence: true })] },
    { id: 'tre', label: 'Tre søsken og lav inntekt', adults: alone(110000),
      children: [child(1, '2021-02-03'), child(2, '2023-09-20'), child(3, '2024-05-05', { places: [place({ hours: 30 })] })] },
    { id: 'tvillinger', label: 'Tvillinger', adults: alone(180000), children: [child(1, '2023-06-01'), child(2, '2023-06-01', { places: [place({ hours: 41 })] })] },
    { id: 'steg', label: 'Stesøsken: to søskenflokker', adults: married(150000, 140000),
      children: [child(1, '2021-02-03', { parents: ['A', 'C'] }), child(2, '2023-05-06', { parents: ['A', 'C'] }), child(3, '2022-09-01', { parents: ['B', 'D'] })] },
    { id: 'samboer', label: 'Ny samboer uten felles barn', together: [{ from: '2025-12-15', to: '' }],
      adults: [adult('A', 'applicant', 200000), { ...adult('B', 'cohabitant', 400000), name: 'Samboer B', common_child: false }], children: [child(1, '2023-10-10', { parents: ['A', 'C'] })] },
    { id: 'utkast', label: 'Skatteoppgjøret er ikke klart', taxDraft: true, adults: alone(210000), children: [child(1, '2025-03-01')] },
    { id: 'sosken', label: 'For høy inntekt, men to søsken', adults: married(450000, 350000), children: [child(1, '2022-06-06'), child(2, '2025-01-15')] },
    { id: 'avslag', label: 'For høy inntekt, ett barn', adults: alone(900000), children: [child(1, '2022-06-06')] },
    { id: 'sone', label: 'Bor i tiltakssonen, og inntekten mangler', kommune: ZONE, adults: alone(null),
      children: [child(1, '2023-02-02', { places: [place({ kommune: ZONE, zone: 'action_zone', price: 0 })] })] },
    { id: 'nabo', label: 'Barnehage i en annen kommune', adults: alone(150000),
      children: [child(1, '2022-02-02', { places: [place({ kommune: LEAST, zone: 'least_central', price: 700 })] })] },
    { id: 'feil-kommune', label: 'Barnet er registrert i en annen kommune', adults: alone(250000), children: [child(1, '2023-02-02', { registered_here: false })] },
    { id: 'nedgang', label: 'Inntekten har falt varig', person: true, newIncome: 180000, adults: alone(600000), children: [child(1, '2025-02-02')] },
    { id: 'deltid', label: 'Deltidsplass på 30 timer', person: true, adults: alone(350000), children: [child(1, '2023-02-02', { places: [place({ hours: 30 })] })] },
    { id: 'plasser', label: 'Barnet har to plasser', person: true, adults: alone(170000),
      children: [child(1, '2023-02-02', { places: [place({ name: 'Gamle Eksempelbarnehage (sagt opp)' }), place({ name: 'Nye Eksempelbarnehage', price: 1000 })] })] },
    { id: 'null', label: 'Null kroner i skatteregisteret', person: true, adults: alone(0), children: [child(1, '2023-02-02')] },
    { id: 'skjermet', label: 'En voksen er skjermet', person: true, shielded: true, adults: married(180000, null), children: [child(1, '2023-02-02')] },
    { id: 'delt', label: 'Den andre forelderen søker', person: true, adults: alone(250000),
      children: [child(1, '2023-02-02', { shared_residence: true, registered_with_applicant: false })] },
    { id: 'seks', label: 'Et barn fyller seks år', person: true, adults: alone(350000), children: [child(1, '2020-11-02'), child(2, '2023-02-02')] },
    { id: 'blandet', label: 'Mine, dine og våre barn', person: true, adults: married(100000, 100000),
      children: [child(1, '2021-02-03', { parents: ['A', 'C'] }), child(2, '2022-09-01', { parents: ['B', 'D'] }), child(3, '2024-03-03')] },
    { id: 'etterlonn', label: 'Etterlønn i inntektsåret', person: true, severance: true, adults: alone(260000), children: [child(1, '2023-02-02')] },
    { id: 'sen', label: 'Søkte sent, fikk ikke vite om ordningen', person: true, applied: '2026-09-20', adults: alone(350000), children: [child(1, '2023-02-02')] }
  ];
  const FIRST_DAY = '2025-06-01', LAST_DAY = '2028-05-31', YEARS = ['2025-08-01', '2026-08-01', '2027-08-01'];

  function newForm(family) {
    const applied = family.applied || '2026-06-15';
    return {
      family, applied, dateShown: applied, year: family.applied ? '2026-08-01' : Engine.suggestedYear(applied), children: family.children.map(c => c.id), postponed: {},
      together: (family.together || []).concat({ from: '', to: '' }), placeConfirmed: true, wholePeriod: true, severance: family.severance === true,
      notInformed: family.applied !== undefined, lastingDrop: family.newIncome !== undefined, newIncome: family.newIncome, documents: true
    };
  }

  // ---------- Cases ----------
  const STATUS = {
    received: { label: 'Mottatt', next: ['fetching'] },
    fetching: { label: 'Henter opplysninger', next: ['ready', 'with_caseworker'] },
    waiting_for_applicant: { label: 'Venter på søkeren', next: ['with_caseworker', 'withdrawn'], text: 'Vi trenger mer fra deg før vi kan avgjøre saken.' },
    with_caseworker: { label: 'Hos saksbehandler', next: ['ready', 'waiting_for_applicant'], text: 'En saksbehandler ser på saken. Du trenger ikke gjøre noe nå.' },
    ready: { label: 'Klar for vedtak', next: ['decided'], text: 'Saksbehandleren har svart på det som var uklart. Vedtaket gjøres klart.' },
    decided: { label: 'Vedtatt', next: ['complaint', 'closed'], text: 'Saken er avgjort. Du kan lese brevet, og klage hvis du er uenig.' },
    complaint: { label: 'Klage hos kommunen', next: ['ready', 'complaint_sent', 'closed'], text: 'Kommunen har fått klagen og ser på saken på nytt.' },
    complaint_sent: { label: 'Hos klageinstansen', next: ['ready', 'closed'], text: 'Kommunen endret ikke vedtaket. Klageinstansen avgjør klagen.' },
    withdrawn: { label: 'Trukket', next: [], text: 'Søknaden er trukket. Saken er avsluttet uten vedtak.' },
    closed: { label: 'Avsluttet', next: [], text: 'Saken er avsluttet.' }
  };
  const state = { view: 'soknad', form: newForm(FAMILIES[0]), cases: [], current: null, back: null };

  const current = () => state.cases.find(c => c.id === state.current);
  const isDecided = c => ['decided', 'complaint', 'complaint_sent', 'closed'].includes(c.status);
  const isHidden = c => c.family.shielded === true && !c.access;
  const needsPerson = c => ['with_caseworker', 'ready', 'complaint', 'complaint_sent'].includes(c.status);

  function move(c, status, text, day) {
    if (c.status && !STATUS[c.status].next.includes(status)) throw new Error(`No way from ${c.status} to ${status}`);
    c.status = status;
    c.day = day || c.day;
    c.log.push({ label: STATUS[status].label, day: c.day, text });
  }
  const assess = c => Engine.assess(c.app, { kommune: c.family.kommune || HOME, adults: c.family.adults, children: c.family.children, taxDraft: c.family.taxDraft }, c.answers);

  function addCase(app, how) {
    const c = { id: 'Sak ' + (state.cases.length + 1), family: app.family, app, answers: {}, log: [] };
    state.cases.push(c);
    state.current = c.id;
    move(c, 'received', how, app.applied);
    move(c, 'fetching', 'Husholdning, inntekt og plass er hentet fra oppdiktede registre.');
    c.assessed = assess(c);
    if (c.assessed.open.length) move(c, 'with_caseworker', 'Et menneske må avgjøre: ' + unique(c.assessed.open.map(o => ruleTitle(o.rule).toLowerCase())).join(', ') + '.');
    else {
      move(c, 'ready', 'Ingenting i saken krever skjønn.');
      decide(c, 'system', app.applied);
    }
    return c;
  }
  function decide(c, by, day) {
    c.decidedBy = by;
    c.decidedOn = c.letterReceived = day;
    move(c, 'decided', (by === 'system' ? 'Systemet' : 'En saksbehandler') + ' har fattet vedtaket. Søkeren får brevet, og barnehagen får prisen.', day);
  }

  // ---------- Rules and sources: the texts and links stand in the page itself (#regler) ----------
  const ruleTitle = id => byId('regel-' + id).querySelector('.title').textContent;
  const ruleLink = id => `<a href="#regel-${id}">${id[0] === 'V' ? 'Valg' : 'Regel'} ${id}<span class="visually-hidden">: ${ruleTitle(id)}</span></a>`;
  const sourceLinks = id => [...byId('regel-' + id).querySelectorAll('.sources a')].map(a => a.outerHTML).join(', ');
  function choices(ids) {
    return `<ul>${ids.map(id => `<li><span class="tag own">Vårt valg</span> ${ruleLink(id)} ${ruleTitle(id)}</li>`).join('')}</ul>`;
  }

  // ---------- Building blocks ----------
  const button = (label, data, look) => `<button type="button" class="${look || ''}" ${data}>${label}</button>`;
  const go = (view, label, look) => button(label, `data-go="${view}"`, look);
  const act = (name, label, look) => button(label, `data-act="${name}"`, look);
  const option = (type, name, value, label, checked) =>
    `<div class="option"><input type="${type}" id="${name}-${value}" name="${name}" value="${value}" ${checked ? 'checked' : ''}><label for="${name}-${value}">${label}</label></div>`;
  const group = (id, legend, options, hint) =>
    `<fieldset id="${id}" tabindex="-1"><legend>${legend}</legend>${hint ? `<p class="hint">${hint}</p>` : ''}${options}</fieldset>`;
  const yesNo = (name, legend, value, hint) => group(name, legend, option('radio', name, 'ja', 'Ja', value === true) + option('radio', name, 'nei', 'Nei', value === false), hint);
  const input = (id, type, label, value, hint, more) =>
    `<div class="field"><label class="label" for="${id}">${label}</label>${hint ? `<p class="hint" id="${id}-hint">${hint}</p>` : ''}
     <input type="${type}" id="${id}" value="${value === undefined ? '' : value}" ${hint ? `aria-describedby="${id}-hint"` : ''} ${more || ''}></div>`;
  const MONEY = 'min="0" step="0.01" inputmode="decimal"';
  const select = (id, label, options, chosen, hint) =>
    `<div class="field"><label class="label" for="${id}">${label}</label>${hint ? `<p class="hint" id="${id}-hint">${hint}</p>` : ''}
     <select id="${id}" ${hint ? `aria-describedby="${id}-hint"` : ''}>${options.map(([value, text]) => `<option value="${value}" ${value === chosen ? 'selected' : ''}>${text}</option>`).join('')}</select></div>`;
  const caseName = c => c.id + ': ' + (isHidden(c) ? 'skjermet sak' : c.family.label.toLowerCase());
  const casePicker = () => `<div class="no-print">${select('pick', 'Vis sak', state.cases.map(c => [c.id, caseName(c)]), state.current)}</div>`;
  const interimDate = c => longDate(Engine.deadline({ what: 'interim_reply', from: c.app.applied }).by);
  const appealDate = c => Engine.deadline({ what: 'complaint', from: c.letterReceived }).by;

  function sumLines(r) {
    if (!r.lines.length) return '<p class="soft">Prisen kan ikke regnes ut ennå.</p>';
    return `<ol class="sum">${r.lines.map(l => `<li><span>${l.text}<span class="hint">${l.how}</span></span><span class="amount">${kr(l.amount)}</span>
      <span class="sources">${ruleLink(l.rule)}. Kilder: ${sourceLinks(l.rule)}</span></li>`).join('')}</ol>`;
  }

  // ---------- The application ----------
  function applicationView() {
    const f = state.form, family = f.family, kids = family.children;
    const covers = Engine.period({ applied: f.applied, year_starts: f.year }), starts = Engine.yearStart(covers.from);
    const turns = c => starts.slice(0, 4) - c.born.slice(0, 4);
    const partner = family.adults[1], isNew = partner && partner.relation === 'cohabitant';
    const families = person => FAMILIES.filter(x => Boolean(x.person) === person).map(x => `<option value="${x.id}" ${x === family ? 'selected' : ''}>${x.label}</option>`).join('');
    let when = `Vedtaket vil gjelde fra ${longDate(covers.from)} til ${longDate(covers.to)}.`;
    if (starts !== f.year) when = `Det er ingen hel måned igjen av ${yearName(f.year)}. Søknaden gjelder derfor ${yearName(starts)}. ` + when;
    if (covers.from.slice(5, 7) === '07') when += ' Det er bare juli, som er gratis fra før. Velg neste barnehageår for å få lavere pris fra august.';

    return `<h1 tabindex="-1">Søk om lavere pris i barnehagen</h1>
    <p class="lead">Familier med lav inntekt kan få lavere pris og 20 gratis timer i uka. Velg en oppdiktet familie, send søknaden, og se hva reglene gir.</p>
    <p class="small">KI har laget demoen. Reglene er ikke validert, og ingenting lagres eller sendes. ${go('om', 'Les om demoen', 'second')}</p>
    <div class="note"><div class="field" style="margin:0"><label class="label" for="family">Oppdiktet familie</label>
      <select id="family"><optgroup label="Systemet kan avgjøre">${families(false)}</optgroup><optgroup label="Et menneske må avgjøre">${families(true)}</optgroup></select></div></div>
    <form id="application" novalidate>
    <h2>Husholdningen</h2>
    <dl class="facts"><dt>Søker</dt><dd>${family.adults[0].name}</dd>
      <dt>Ektefelle, partner eller samboer</dt><dd>${partner ? partner.name + (isNew ? ' (samboer, lagt til av søkeren)' : ' (ektefelle)') : 'Ingen'}</dd>
      <dt>Barnet bor fast hos begge foreldrene</dt><dd>${!kids.some(c => c.shared_residence) ? 'Nei' : kids.every(c => c.registered_with_applicant) ? 'Ja. Barnet har samme adresse som søkeren.' : 'Ja. Barnet har samme adresse som den andre forelderen.'}</dd></dl>
    <p class="hint">Hentet fra et oppdiktet folkeregister.</p>
    ${isNew ? `<fieldset id="together" tabindex="-1"><legend>Når har dere bodd sammen de siste 18 månedene?</legend>
      <p class="hint">Samboeren regnes med når dagene til sammen blir minst tolv måneder. La «til» stå tomt hvis dere fortsatt bor sammen. ${ruleLink('V6')}</p>
      ${f.together.map((p, i) => `<div class="dates">${input('from-' + i, 'date', `Periode ${i + 1}, fra`, p.from)}${input('to-' + i, 'date', `Periode ${i + 1}, til`, p.to)}</div>`).join('')}</fieldset>` : ''}
    <h2>Barna og barnehagen</h2>
    ${group('children', 'Hvilke barn gjelder søknaden?', kids.map(c => option('checkbox', 'child', c.id,
      `${c.name}, fyller ${turns(c)} år i ${starts.slice(0, 4)}${c.places.map(p => `<br><span class="soft small">${p.name}${p.kommune === (family.kommune || HOME) ? '' : ' i ' + p.kommune}, ${p.hours} timer i uka, ${kr(p.price)} i måneden</span>`).join('')}`,
      f.children.includes(c.id))).join(''), 'Barn du ikke søker for, teller likevel som søsken.')}
    ${option('checkbox', 'place', 'confirmed', 'Opplysningene om plassen er riktige', f.placeConfirmed)}
    ${kids.filter(c => turns(c) >= 6).map(c => yesNo('postponed-' + c.id, `Har ${c.name} utsatt skolestart?`, f.postponed[c.id], 'Svarer du nei eller lar det stå tomt, sjekker en saksbehandler det.')).join('')}
    <h2>Søknaden</h2>
    ${input('applied', 'date', 'Søknadsdato', f.dateShown, 'Endre datoen for å se hvordan perioden regnes.', `min="${FIRST_DAY}" max="${LAST_DAY}"`)}
    ${select('year', 'Hvilket barnehageår gjelder søknaden?', YEARS.map(y => [y, yearName(y)]), f.year, when)}
    ${covers.from > starts ? yesNo('notInformed', 'Søker du sent fordi du ikke fikk vite om ordningen?', f.notInformed) : ''}
    ${yesNo('wholePeriod', 'Skal søknaden gjelde så lenge barnet går i barnehage?', f.wholePeriod, 'Svarer du ja, trenger du ikke søke på nytt hvert år.')}
    ${yesNo('severance', 'Har noen i husholdningen fått etterlønn eller etterpensjon i inntektsåret?', f.severance)}
    ${yesNo('lastingDrop', 'Har inntekten falt varig i år?', f.lastingDrop)}
    ${f.lastingDrop ? `<div class="card">${input('newIncome', 'number', 'Ny inntekt for husholdningen, regnet over tolv måneder', f.newIncome, 'I kroner, før skatt. ' + ruleLink('V4'), MONEY)}
      ${option('checkbox', 'documents', 'attached', 'Legg ved oppdiktet dokumentasjon på nedgangen', f.documents)}</div>` : ''}
    <div class="row"><button type="submit">Send søknaden</button></div></form>`;
  }

  function readApplication() {
    const f = state.form;
    const value = id => byId(id) ? byId(id).value : '';
    const ticked = name => [...document.querySelectorAll(`input[name="${name}"]:checked`)].map(x => x.value);
    const yes = (name, before) => ticked(name).length ? ticked(name)[0] === 'ja' : before;
    const applied = value('applied'), okDate = Engine.isDate(applied) && applied >= FIRST_DAY && applied <= LAST_DAY;
    f.dateShown = applied;
    f.year = value('year');
    if (okDate && applied !== f.applied) {
      f.applied = applied;
      f.year = Engine.suggestedYear(applied);
    }
    f.children = ticked('child');
    f.placeConfirmed = ticked('place').length > 0;
    f.together = f.together.map((p, i) => ({ from: value('from-' + i), to: value('to-' + i) }));
    for (const c of f.family.children) f.postponed[c.id] = yes('postponed-' + c.id, f.postponed[c.id]);
    for (const name of ['notInformed', 'wholePeriod', 'severance', 'lastingDrop']) f[name] = yes(name, f[name]);
    if (byId('newIncome')) {
      f.newIncome = value('newIncome') === '' ? undefined : Number(value('newIncome'));
      f.documents = ticked('documents').length > 0;
    }
    return okDate;
  }
  function applicationErrors(okDate) {
    const f = state.form, errors = [];
    if (!f.children.length) errors.push(['children', 'Velg minst ett barn.']);
    if (!f.placeConfirmed) errors.push(['place-confirmed', 'Bekreft at opplysningene om plassen er riktige. Er de feil, må barnehagen rette dem.']);
    if (!okDate) errors.push(['applied', `Velg en søknadsdato fra ${longDate(FIRST_DAY)} til ${longDate(LAST_DAY)}.`]);
    if (f.family.together) {
      const periods = f.together.filter(p => p.from || p.to);
      if (!periods.length || periods.some(p => !p.from || (p.to && p.to < p.from))) errors.push(['together', 'Fyll ut når dere har bodd sammen. «Fra» må være før «til».']);
    }
    if (f.lastingDrop && !(f.newIncome >= 0)) errors.push(['newIncome', 'Skriv den nye inntekten som et tall på null eller mer.']);
    if (f.lastingDrop && !f.documents) errors.push(['documents-attached', 'Legg ved dokumentasjonen på nedgangen.']);
    return errors;
  }
  function sendApplication() {
    const errors = applicationErrors(readApplication());
    if (errors.length) return showErrors(byId('application'), errors);
    const f = state.form, kids = f.family.children;
    const goesTo = Engine.event({
      what: 'application', child_registered_here: kids.every(c => c.registered_here), same_home: kids.every(c => c.registered_with_applicant)
    }).goes_to;
    if (goesTo === 'other_kommune') return show('annen-kommune');
    const c = addCase(f, 'Søknaden er kommet inn.');
    state.form = newForm(f.family);
    show(isHidden(c) ? 'saksbehandler' : isDecided(c) ? 'vedtak' : 'sak', isDecided(c) ? 'Systemet har avgjort søknaden.' : 'Søknaden er sendt til en saksbehandler.');
  }
  const otherKommuneView = () => `<h1 tabindex="-1">Søknaden hører til en annen kommune</h1>
    <p>Barnet er folkeregistrert i en annen kommune. Det er den kommunen som behandler søknaden og dekker reduksjonen, også når barnehagen ligger her. ${ruleLink('R01')}</p>
    <p>Vi har ikke opprettet noen sak. Ta kontakt med kommunen der barnet er registrert.</p>
    <p class="small">Kilder: ${sourceLinks('R01')}</p>
    <div class="row">${go('soknad', 'Tilbake til søknaden')}</div>`;

  // ---------- The decision ----------
  function outcomeText(c) {
    return {
      free: ['Gratis.', 'Barnehagen er gratis i tiltakssonen, uansett inntekt.'],
      granted: ['Innvilget.', 'Familien får lavere pris på grunn av inntekten.'],
      partly: ['Delvis avslag.', 'Familien får noe av det den søkte om.'],
      refused: ['Avslag.', 'Familien får ikke lavere pris på grunn av inntekten.']
    }[Engine.outcome(c.assessed)];
  }
  // The conditions that are not met, each with the rule behind it.
  function notMet(a) {
    if (a.free) return [];
    return a.results.filter(r => r.applied).flatMap(r => {
      const found = [];
      if (r.sixPercent === false) found.push(['R05', `${r.name}: Prisen settes ikke ned til seks prosent, for prisen for året er ikke høyere enn seks prosent av inntekten på ${kr(a.income.amount)}.`]);
      if (!r.oldEnough) found.push(['R07', `${r.name}: Ingen gratis kjernetid ennå, for barnet fyller ikke to år i ${a.starts.slice(0, 4)}.`]);
      else if (r.coreHours === false) found.push(['R07', `${r.name}: Ingen gratis kjernetid, for inntekten på ${kr(a.income.amount)} er ikke lavere enn grensen på ${kr(a.limit)}.`]);
      return found;
    });
  }
  function incomeText(a) {
    if (a.free) return 'Ikke brukt. Prisen er null uansett inntekt.';
    if (a.income.amount === null) return `Mangler (${ruleLink('R10')})`;
    if (a.income.isNew) return `${kr(a.income.amount)}, ny inntekt etter varig nedgang (${ruleLink('R09')})`;
    const from = a.income.byPerson ? 'fastsatt av saksbehandler' : a.income.draft ? 'fra skattemeldingen, fordi skatteoppgjøret ikke er klart' : 'fra skatteoppgjøret';
    return `${kr(a.income.amount)} i ${a.income.year}, ${from} (${ruleLink('R04')})`;
  }
  const hiddenView = title => `<h1 tabindex="-1">${title}</h1>${casePicker()}<div class="card"><p>Saken gjelder en skjermet person. Bare en saksbehandler med egen tilgang kan åpne den.</p>${go('saksbehandler', 'Gå til saksbehandleren')}</div>`;

  // Stands in every decision and letter, so that it follows the text when it is copied or printed.
  const STAMP = '<p class="stamp">Demo. Oppdiktet sak.</p>';
  function decisionView(c) {
    if (isHidden(c)) return hiddenView('Vedtaket');
    const a = c.assessed, done = isDecided(c), siblings = a.results.filter(r => !r.applied).map(r => r.name), missing = notMet(a);
    const [headline, explanation] = outcomeText(c);
    return `<h1 tabindex="-1">${done ? 'Vedtaket' : 'Foreløpig regnestykke'}</h1>${casePicker()}
    ${STAMP}
    ${done ? `<p class="lead"><strong>${headline}</strong> ${explanation} ${a.free ? '' : `<span class="tag own">Vårt valg</span> ${ruleLink('V15')}`}</p>`
      : `<div class="note"><p><strong>Saken er ikke avgjort.</strong> ${STATUS[c.status].label}.</p>${go('saksbehandler', 'Gå til saksbehandleren', 'second')}</div>`}
    <dl class="facts"><dt>Gjelder</dt><dd>${longDate(a.covers.from)} til ${longDate(a.covers.to)}. Juli er gratis. (${ruleLink('R11')})</dd>
      <dt>Inntekt som er brukt</dt><dd>${incomeText(a)}</dd>
      <dt>Regnet med i husholdningen</dt><dd>${a.adults.map(x => x.name + (x.counts ? '' : ` (ikke med: har bodd sammen med søkeren i under tolv måneder)`)).join(', ')} (${ruleLink('R02')})</dd>
      ${done ? `<dt>Avgjort av</dt><dd>${c.decidedBy === 'system' ? 'Systemet' : 'Saksbehandler'}</dd>` : ''}</dl>
    ${a.notes.map(n => `<p class="note">${n.text} ${ruleLink(n.rule)}</p>`).join('')}
    ${a.results.filter(r => r.applied).map(r => `<section class="card"><h2>${r.name}</h2>
      <p class="price">${r.price === null ? 'Ikke satt ennå' : kr(r.price) + ' i måneden'}</p>
      <p class="soft">${r.place.name}, ${r.place.hours} timer i uka${r.rank ? `, barn nummer ${r.rank} etter alder` : ''}</p>
      ${sumLines(r)}
      ${r.price === null ? '' : `<p class="small">Kommunen dekker ${kr(r.kommuneCovers)} i måneden til barnehageeieren. ${ruleLink('R16')}</p>`}</section>`).join('')}
    ${siblings.length ? `<p>${siblings.join(' og ')} er regnet med som søsken, men søknaden gjelder ikke det barnet.</p>` : ''}
    ${a.atSchool.length ? `<p class="note">${a.atSchool.join(' og ')} begynner på skolen og regnes ikke med.</p>` : ''}
    ${done && missing.length ? `<h2>Dette får familien ikke</h2><ul>${missing.map(([rule, text]) => `<li>${text} ${ruleLink(rule)}</li>`).join('')}</ul>` : ''}
    <h2>Valg som er brukt i saken</h2><p>Kildene sier ikke hva som gjelder her. KI har foreslått en løsning.</p>${choices(a.choices)}
    <div class="row">${done ? go('brev', 'Les brevet') : ''}${go('sak', 'Se saken', 'second')}</div>`;
  }

  // ---------- The letter ----------
  const letter = (c, content) => `<article class="letter" aria-label="Brev til søkeren">${STAMP}
    <p>${c.family.adults[0].name}<br><span class="soft">${c.id}, ${longDate(c.day)}</span></p>${content}<p>Hilsen Eksempel kommune</p>${STAMP}</article>`;

  function letterView(c) {
    if (isHidden(c)) return hiddenView('Brevet');
    if (c.status === 'withdrawn') return `<h1 tabindex="-1">Brevet</h1>${casePicker()}<p>${STATUS.withdrawn.text}</p>`;
    if (c.decidedOn && !isDecided(c)) return `<h1 tabindex="-1">Brevet</h1>${casePicker()}<p>Klagen førte til et nytt regnestykke. Et nytt brev kommer når vedtaket er fattet.</p>${go('saksbehandler', 'Gå til saksbehandleren')}`;
    if (!isDecided(c)) {
      return `<h1 tabindex="-1">Foreløpig svar</h1>${casePicker()}
      ${letter(c, `<h2>Vi har fått søknaden din</h2><p>Vi fikk søknaden ${longDate(c.app.applied)}. En saksbehandler må se på den før vi kan svare:</p>
        <ul>${c.assessed.open.map(o => `<li>${o.text}</li>`).join('') || '<li>Vedtaket gjøres klart.</li>'}</ul><p>Du får svar så snart vi kan.</p>`)}
      <p class="small">Er ikke saken avgjort innen ${interimDate(c)}, må kommunen ha sendt et foreløpig svar. ${ruleLink('R19')}</p>`;
    }
    const a = c.assessed, result = Engine.outcome(a), children = a.results.filter(r => r.applied), missing = notMet(a);
    const answers = Object.values(c.answers), used = unique(['R02', 'R04', 'R11', ...children.flatMap(r => r.lines.map(l => l.rule)), ...Object.keys(c.answers).map(k => k.slice(0, 3))]);
    const headline = {
      free: 'Barnehagen er gratis', granted: 'Du får lavere pris i barnehagen', partly: 'Du får noe av det du søkte om',
      refused: 'Du får ikke lavere pris på grunn av inntekten'
    }[result];
    const twins = a.choices.includes('V11') ? '<p>To av barna er like gamle. Vi har brukt rekkefølgen i søknaden.</p>' : '';
    return `<h1 tabindex="-1">Brevet</h1>${casePicker()}
    ${letter(c, `<h2>${headline}</h2>
      ${{ partly: '<p>Dette er et delvis avslag.</p>', refused: '<p>Søknaden er avslått.</p>' }[result] || ''}
      ${children.length ? `<p><strong>Dette skal du betale:</strong></p><ul>${children.map(r => `<li>${r.name}: <strong>${kr(r.price)} i måneden</strong> for ${r.place.hours} timer i uka i ${r.place.name}</li>`).join('')}</ul>
        <p>Vedtaket gjelder fra ${longDate(a.covers.from)} til ${longDate(a.covers.to)}. Du betaler ikke i juli.</p>` : '<p>Barnet du søkte for, begynner på skolen og har ikke plass i barnehagen.</p>'}
      ${missing.length ? `<h3>Dette får du ikke</h3><ul>${missing.map(([rule, text]) => `<li>${text} (${sourceLinks(rule)})</li>`).join('')}</ul>` : ''}
      ${children.length ? `<h3>Slik har vi regnet</h3>
        <p>${a.free ? 'Vi har ikke brukt inntekten din.' : `Vi har brukt husholdningens samlede inntekt på ${kr(a.income.amount)}${a.income.isNew ? ', som er den nye inntekten regnet over tolv måneder' : ' i ' + a.income.year}.`}${a.income.draft && !a.income.byPerson && !a.income.isNew ? ' Tallet er fra skattemeldingen, fordi skatteoppgjøret ikke er klart.' : ''}</p>${twins}
        ${children.map(r => `<p><strong>${r.name}</strong>${r.rank ? `, barn nummer ${r.rank} etter alder` : ''}:</p><ul>${r.lines.map(l => `<li>${l.text}: ${kr(l.amount)}${l.how ? ` (${l.how.replace(/\.$/, '')})` : ''}</li>`).join('')}</ul>`).join('')}` : ''}
      ${answers.length ? `<h3>Dette har saksbehandleren vurdert</h3><ul>${answers.map(x => `<li>${x.summary}</li>`).join('')}</ul>` : ''}
      <h3>Reglene vi har brukt</h3><ul>${used.map(id => `<li>${ruleTitle(id)}: ${sourceLinks(id)}</li>`).join('')}</ul>
      <h3>Du kan klage</h3><p>Fristen er tre uker fra du fikk dette brevet. Send klagen til Eksempel kommune. Skriv hva du er uenig i, og hvorfor. Kommunen ser først på saken på nytt. Endrer den ikke vedtaket, går klagen til klageinstansen. <span class="tag own">Vårt valg: Hvem klageinstansen er, er ikke avklart</span></p>
      <p>Du kan be om at vedtaket ikke settes i verk før klagen er avgjort.</p>
      <h3>Du kan se saken din</h3><p>Du har rett til å se dokumentene i saken.</p>
      ${c.decidedBy === 'system' ? '<h3>Et system har avgjort saken</h3><p>Ingen saksbehandler har sett på den. Du kan be om å få snakke med en saksbehandler i Eksempel kommune.</p>' : ''}`)}
    <p class="small no-print">Om begrunnelsen og klagen: ${ruleLink('R18')}, ${ruleLink('R20')} og ${ruleLink('V14')}</p>
    <div class="row no-print">${c.status === 'decided' ? go('klage', 'Klag på vedtaket') : ''}${go('sak', 'Se saken', 'second')}</div>`;
  }

  // ---------- The case, as the applicant sees it ----------
  function caseView(c) {
    if (isHidden(c)) return hiddenView('Saken');
    const a = c.assessed, done = isDecided(c), open = c.status === 'decided', wrongParent = a.open.some(o => o.rule === 'R03');
    const later = [];
    if (open) later.push(act('income', 'Inntekten øker', 'second'), act('max-price', 'Maksprisen endres', 'second'));
    if (open && a.income.draft && !a.income.byPerson) later.push(act('tax-higher', 'Skatteoppgjøret viser høyere inntekt', 'second'), act('tax-lower', 'Skatteoppgjøret viser lavere inntekt', 'second'));
    if (open) later.push(act('close', 'Klagefristen går ut', 'second'));
    if (done && a.starts < YEARS[YEARS.length - 1]) later.push(act('next-year', 'Et nytt barnehageår begynner', 'second'));
    return `<h1 tabindex="-1">Saken</h1>${casePicker()}
    <p class="lead"><span class="tag">${STATUS[c.status].label}</span></p><p>${STATUS[c.status].text}</p>
    ${c.status === 'waiting_for_applicant' ? `<div class="card"><p><strong>Kommunen ber om:</strong> ${c.request}</p>
      <div class="row">${wrongParent ? '' : act('send-documents', 'Send oppdiktet dokumentasjon')}${act('withdraw', 'Trekk søknaden', 'second')}</div></div>` : ''}
    <div class="row">${done ? go('brev', 'Les brevet') : ''}${go('vedtak', 'Se regnestykket', 'second')}${open ? go('klage', 'Klag på vedtaket', 'second') : ''}</div>
    <h2>Dette har skjedd</h2>
    <ol class="steps">${c.log.map(l => `<li><strong>${l.label}</strong>${l.day ? ` <span class="soft">${longDate(l.day)}</span>` : ''}<br>${l.text}</li>`).join('')}</ol>
    ${c.status === 'withdrawn' ? '' : `<h2>Frist</h2><p>${done ? `Klagefristen er ${longDate(appealDate(c))}, hvis søkeren fikk brevet ${longDate(c.letterReceived)}. Fristen flyttes når den ender i en helg eller på en helligdag. ${ruleLink('R20')}`
      : `Søkeren skal ha et foreløpig svar innen ${interimDate(c)}, hvis saken ikke er avgjort da. ${ruleLink('R19')}`}</p>`}
    ${done && a.results.some(r => r.applied) ? `<h2>Dette får barnehagen vite</h2><p>Barnehagen får prisen, ikke inntekten. ${ruleLink('R16')}</p>
      <ul>${a.results.filter(r => r.applied).map(r => `<li>${r.place.name}, ${r.name}: Familien betaler ${kr(r.price)} i måneden. Kommunen dekker ${kr(r.kommuneCovers)}.</li>`).join('')}</ul>` : ''}
    ${later.length ? `<h2>Prøv det som kan skje senere</h2><div class="row">${later.join('')}</div>` : ''}`;
  }

  const happened = (c, text) => { c.log.push({ label: 'Senere', text }); };
  function nextYear(c) {
    const next = Engine.event({ what: 'new_year', application_still_holds: c.app.wholePeriod });
    if (next.new_application) return happened(c, 'Et nytt barnehageår begynner. Søknaden gjaldt bare ett år, så familien må søke på nytt (regel R13).');
    const starts = Engine.addDays(c.assessed.covers.to, 1);
    const app = { ...newForm(c.family), applied: starts.slice(0, 4) + '-06-15', year: starts, children: c.app.children, together: c.app.together, notInformed: false, lastingDrop: false, severance: false };
    addCase(app, 'Et nytt barnehageår begynner. Nye opplysninger er hentet uten ny søknad (regel R13).');
  }
  const STANDS = 'Vedtaket gjelder ut barnehageåret og blir ikke endret (regel R15).';
  const CASE_ACTIONS = {
    income: c => happened(c, 'Inntekten øker. ' + STANDS),
    'max-price': c => happened(c, 'Maksprisen endres. ' + STANDS),
    'tax-higher': c => happened(c, 'Skatteoppgjøret viser høyere inntekt enn skattemeldingen. Vedtaket står (valg V16).'),
    'tax-lower': c => happened(c, 'Skatteoppgjøret viser lavere inntekt enn skattemeldingen. En saksbehandler skal se på saken igjen (valg V16). Demoen viser ikke det steget.'),
    close: c => move(c, 'closed', 'Klagefristen er ute.', Engine.addDays(appealDate(c), 1)),
    'next-year': nextYear,
    'send-documents': c => move(c, 'with_caseworker', 'Søkeren har sendt dokumentasjon.', Engine.addDays(c.day, 5)),
    withdraw: c => move(c, 'withdrawn', 'Søkeren har trukket søknaden. Det er ikke fattet noe vedtak.', Engine.addDays(c.day, 5))
  };

  // ---------- The complaint ----------
  const COMPLAINTS = ['Inntekten i vedtaket er feil.', 'Barnet skulle hatt gratis kjernetid.', 'Vedtaket skulle ha gjeldt fra 1. august.'];
  function complaintView(c) {
    if (isHidden(c)) return hiddenView('Klag på vedtaket');
    if (c.status !== 'decided') return `<h1 tabindex="-1">Klag på vedtaket</h1>${casePicker()}<p>${isDecided(c) ? STATUS[c.status].text : 'Du kan klage når saken er avgjort.'}</p>${go('sak', 'Se saken')}`;
    return `<h1 tabindex="-1">Klag på vedtaket</h1>${casePicker()}<p>Fristen er tre uker fra søkeren fikk brevet. ${ruleLink('R20')}</p>
    <form id="complaint" novalidate>
      ${input('received', 'date', 'Når fikk du brevet?', c.letterReceived, '', `min="${c.decidedOn}"`)}
      ${input('sent', 'date', 'Dato for klagen', Engine.addDays(c.letterReceived, 7), '', `min="${c.decidedOn}"`)}
      ${group('reason', 'Hva er du uenig i?', COMPLAINTS.map((text, i) => option('radio', 'reason', i, text, i === 0)).join(''), 'Demoen har faste svar. Du kan ikke skrive egen tekst.')}
      ${option('checkbox', 'suspend', 'yes', 'Jeg ber om at vedtaket ikke settes i verk før klagen er avgjort', false)}
      <div class="row"><button type="submit">Send klagen</button></div></form>`;
  }
  function sendComplaint(form) {
    const c = current(), received = byId('received').value, sent = byId('sent').value;
    const errors = [];
    if (!Engine.isDate(received) || received < c.decidedOn) errors.push(['received', 'Velg når du fikk brevet. Datoen kan ikke være før vedtaket.']);
    if (!Engine.isDate(sent) || sent < received) errors.push(['sent', 'Velg dato for klagen. Den kan ikke være før du fikk brevet.']);
    if (errors.length) return showErrors(form, errors);
    c.letterReceived = received;
    c.complaint = { sent, text: COMPLAINTS[form.elements.reason.value], suspend: byId('suspend-yes').checked };
    move(c, 'complaint', 'Klagen er kommet inn: ' + c.complaint.text, sent);
    show('sak', 'Klagen er sendt.');
  }

  // ---------- The caseworker ----------
  /*
   * What a caseworker can answer, by rule. Every answer is one of a few fixed reasons, and some also need a number.
   * "save" turns the chosen reason and the number into the answer the engine reads. "summary" goes into the letter.
   */
  const incomeAnswer = (label, amount) => ({ label, save: n => ({ income: amount === undefined ? n : amount, summary: `${label} Inntekten er satt til ${kr(amount === undefined ? n : amount)}.` }), noNumber: amount !== undefined });
  const fixed = (label, answer) => ({ label, save: () => ({ ...answer, summary: label }) });
  const TASKS = {
    R04: () => ({
      question: 'Hvorfor?', number: 'Hvor mye av inntekten er etterlønn eller etterpensjon som ikke skal regnes med?', hint: 'I kroner. Skriv 0 hvis alt skal regnes med.',
      options: ['Dokumentasjonen viser hvor mye det gjelder.', 'Inntekten var over grensen da personen døde, så alt regnes med.'].map((label, i) => ({
        label, noNumber: i === 1, save: n => ({ exclude: i === 1 ? 0 : n, summary: label + (i === 1 ? '' : ` ${kr(n)} er holdt utenfor inntekten.`) })
      }))
    }),
    R06: (c) => {
      const kids = c.family.children, names = list => list.map(x => x.name).join(' og ');
      const sets = unique(kids.flatMap(k => k.parents)).map(p => kids.filter(k => k.parents.includes(p))).filter(set => set.length > 1 && set.length < kids.length);
      return {
        question: 'Hvem skal regnes sammen som søsken?',
        options: [fixed('Alle barna regnes sammen, fordi de bor fast sammen.', { together: kids.map(k => k.id) }),
          ...sets.map(set => fixed(`${names(set)} regnes sammen, fordi de har en felles forelder. Resten regnes for seg.`, { together: set.map(k => k.id) }))]
      };
    },
    R07: () => ({
      question: 'Har barnet utsatt skolestart?',
      options: [fixed('Ja. Skolen har bekreftet at barnet har utsatt skolestart.', { postponed: true }), fixed('Nei. Barnet begynner på skolen i august.', { postponed: false })]
    }),
    R09: c => ({
      intro: `Søkeren oppgir ${kr(c.app.newIncome)} som ny inntekt, og har lagt ved oppdiktet dokumentasjon.`,
      question: 'Er nedgangen i inntekten varig?',
      options: [
        fixed('Ja. Tre lønnsslipper viser at lønnen er satt ned.', { yes: true }),
        fixed('Ja. Et vedtak fra Nav viser at inntekten er lavere ut året.', { yes: true }),
        fixed('Nei. Dokumentasjonen gjelder bare en kort periode.', { yes: false })
      ]
    }),
    R10: c => ({
      intro: c.family.shielded ? 'Skatteregisteret gir ikke tall for den skjermede personen.' : 'Null kroner kan bety ingen inntekt, ny i landet eller underskudd.',
      question: 'Hva viser dokumentasjonen?', number: 'Samlet inntekt for husholdningen i ' + c.assessed.income.year, hint: 'I kroner.',
      options: [incomeAnswer('Skattemeldingen viser inntekten.'), incomeAnswer('Lønnsslipper og kontoutskrift viser inntekten.'), incomeAnswer('Dokumentasjonen viser at det ikke var noen inntekt.', 0)]
    }),
    R12: () => ({
      question: 'Skal vedtaket gjelde fra 1. august?',
      options: [fixed('Ja. Kommunen informerte ikke familien om ordningen.', { yes: true }), fixed('Nei. Familien fikk informasjon i tide.', { yes: false })]
    }),
    R17: (c, task) => ({
      question: 'Hvilken plass skal ha reduksjonen?',
      options: c.family.children.find(k => k.id === task.child).places.map((p, i) => fixed(`${p.name}, ${kr(p.price)}, har fått reduksjonen.`, { place: i }))
    }),
    R21: (c, task) => {
      const r = c.assessed.results.find(x => x.id === task.child);
      return {
        intro: `Heltidsprisen etter reglene er ${kr(r.ceiling)}. Prisen for deltid må være lavere. ${ruleLink('V12')}`,
        question: 'Hvorfor denne prisen?', number: 'Pris per måned for deltidsplassen', hint: 'I kroner.', below: r.ceiling,
        options: ['Prisen følger antall timer.', 'Prisen følger barnehagens egen pris for deltid.'].map(label => ({
          label, save: n => ({ price: n, summary: `Prisen for deltidsplassen er satt til ${kr(n)}. ${label}` })
        }))
      };
    }
  };
  // The two forms for a complaint: "next" is where the case goes, and "late" shows the option only when the deadline is passed.
  const COMPLAINT_TASKS = {
    complaint: [
      { label: 'Vedtaket er feil. Bruk en annen inntekt.', next: 'ready' },
      { label: 'Vedtaket er riktig. Send klagen til klageinstansen.', next: 'complaint_sent' },
      { label: 'Klagen kom for sent og blir ikke behandlet.', next: 'closed', late: true }
    ],
    complaint_sent: [
      { label: 'Klageinstansen endrer vedtaket. Bruk en annen inntekt.', next: 'ready' },
      { label: 'Klageinstansen er enig i vedtaket.', next: 'closed' }
    ]
  };
  const REQUESTS = {
    R03: 'Forelderen barnet er folkeregistrert hos, må søke selv. Du får ikke se tall fra den husholdningen.',
    R04: 'Dokumentasjon på etterlønn eller etterpensjon.',
    R09: 'Flere lønnsslipper eller vedtak fra Nav som viser nedgangen i inntekten.',
    R10: 'Siste skattemelding, og inntekt som ikke var fylt ut på forhånd.'
  };
  const requestFor = c => REQUESTS[(c.assessed.open.find(o => REQUESTS[o.rule]) || {}).rule] || 'Flere opplysninger om barnet og plassen.';

  // One form with fixed answers, and a number where the rule needs one. "name" keeps ids apart when there are several.
  function taskForm(name, title, rule, task, data) {
    return `<form class="card" data-task="${data}" id="${name}" novalidate><h3>${title}</h3><p class="small">${ruleLink(rule)}. Kilder: ${sourceLinks(rule)}</p>
      ${task.intro ? `<p>${task.intro}</p>` : ''}
      ${task.number ? input(name + '-number', 'number', task.number, undefined, task.hint, MONEY) : ''}
      ${group(name + '-answer', task.question, task.options.map((o, i) => option('radio', name + '-pick', i, o.label, false)).join(''))}
      <p class="errors" role="alert" hidden></p><button type="submit">Lagre svaret</button></form>`;
  }
  const complaintIsLate = c => c.complaint.sent > appealDate(c);
  const complaintOptions = c => COMPLAINT_TASKS[c.status].filter(o => !o.late || complaintIsLate(c));

  function workView(c) {
    const a = c.assessed;
    if (isHidden(c)) return `<div class="card"><h2 tabindex="-1" id="work">Skjermet sak</h2><p>Saken krever egen tilgang. ${ruleLink('R10')}</p>${act('access', 'Bruk egen tilgang (oppdiktet)')}</div>`;
    const parts = [`<h2 tabindex="-1" id="work" style="margin-top:0">${caseName(c)}</h2><p>Søkte ${longDate(c.app.applied)}. <span class="tag">${STATUS[c.status].label}</span></p>`];
    if (c.status === 'complaint' || c.status === 'complaint_sent') {
      const k = c.complaint;
      parts.push(`<div class="note"><p><strong>Klagen:</strong> ${k.text}</p><p>Den kom ${longDate(k.sent)}. Fristen var ${longDate(appealDate(c))}. ${complaintIsLate(c) ? '<strong>Klagen kom for sent.</strong> En saksbehandler vurderer om den likevel skal behandles.' : 'Klagen kom i tide.'}
        ${k.suspend ? 'Søkeren ber om at vedtaket ikke settes i verk ennå.' : ''}</p></div>`,
      taskForm('complaint-task', c.status === 'complaint' ? 'Vurder saken på nytt' : 'Svar fra klageinstansen (oppdiktet)', 'R20',
        { question: 'Hva blir resultatet?', number: 'Riktig inntekt', hint: 'I kroner. Fyll ut bare når vedtaket skal endres.', options: complaintOptions(c) }, 'complaint'));
    } else {
      for (const o of a.open) {
        if (o.rule === 'R03') parts.push(`<div class="card"><h3>${o.text}</h3><p class="small">${ruleLink('R03')}. Kilder: ${sourceLinks('R03')}</p><p>Saksbehandleren henter ikke inntekten til den andre husholdningen, men ber den andre forelderen søke. <span class="tag own">Vårt valg</span> ${ruleLink('V13')}</p></div>`);
        else parts.push(taskForm('task-' + o.key.replace(':', '-'), o.text, o.rule, TASKS[o.rule](c, o), o.key));
      }
      if (c.status === 'with_caseworker') parts.push(`<div class="card"><h3>Mangler det noe?</h3><p>${requestFor(c)}</p>${act('request', 'Be søkeren om dette', 'second')}</div>`);
      if (!a.open.length) {
        parts.push(`<form class="card" id="decide" novalidate><h3>Klar for vedtak</h3><p>${outcomeText(c).join(' ')}</p>
          <ul>${a.results.filter(r => r.applied).map(r => `<li>${r.name}: <strong>${kr(r.price)}</strong> i måneden</li>`).join('')}</ul><button type="submit">Fatt vedtak og send brevet</button></form>`);
      }
    }
    const answers = Object.values(c.answers);
    if (answers.length) parts.push(`<h3>Avgjort i saken</h3><ul>${answers.map(x => `<li>${x.summary}</li>`).join('')}</ul>`);
    parts.push(`<details><summary>Se regnestykket så langt</summary>${a.results.map(r => `<h3>${r.name}</h3>${sumLines(r)}`).join('') || '<p>Ingen barn med plass.</p>'}</details>`);
    return parts.join('');
  }
  function caseworkerView(c) {
    const queue = state.cases.filter(needsPerson);
    const why = x => isHidden(x) ? 'Krever egen tilgang' : x.status === 'with_caseworker' ? unique(x.assessed.open.map(o => ruleTitle(o.rule))).join(', ') : STATUS[x.status].label;
    return `<h1 tabindex="-1">Saker et menneske må avgjøre</h1><p>Systemet stopper når reglene krever skjønn, når tall mangler, og når noen klager. ${ruleLink('R14')}</p>
    <div class="columns"><section aria-label="Saker som venter"><ul class="queue">${queue.map(x => `<li><button type="button" data-work="${x.id}" aria-pressed="${x === c}"><strong>${caseName(x)}</strong>${why(x)}<br>
      <span class="soft small">${x.decidedOn ? 'Vedtaket er påklaget' : 'Foreløpig svar innen ' + interimDate(x)}</span></button></li>`).join('')}</ul></section>
      <section aria-label="Valgt sak">${needsPerson(c) ? workView(c) : `<p class="card">${queue.length ? 'Velg en sak i listen.' : 'Ingen saker venter.'}</p>`}</section></div>`;
  }

  function saveTask(form) {
    const c = current(), key = form.dataset.task, isComplaint = key === 'complaint';
    const task = isComplaint ? { options: complaintOptions(c) } : TASKS[key.slice(0, 3)](c, c.assessed.open.find(o => o.key === key));
    const numberField = byId(form.id + '-number'), picked = form.querySelector('input[type=radio]:checked');
    const fail = (text, field) => {
      const box = form.querySelector('.errors');
      box.textContent = text;
      box.hidden = false;
      field.focus();
    };
    if (!picked) return fail('Velg ett av svarene.', form.querySelector('input[type=radio]'));
    const chosen = task.options[picked.value];
    const needsNumber = numberField && (isComplaint ? chosen.next === 'ready' : !chosen.noNumber);
    const number = numberField && numberField.value !== '' ? Number(numberField.value) : NaN;
    if (needsNumber && !(number >= 0)) return fail('Skriv et tall på null eller mer.', numberField);
    if (needsNumber && task.below !== undefined && number >= task.below) return fail(`Prisen må være lavere enn ${kr(task.below)}.`, numberField);

    if (isComplaint) {
      if (chosen.next === 'ready') c.answers.R20 = { income: number, summary: `Inntekten er endret til ${kr(number)} etter klagen.` };
      if (chosen.next !== 'closed') c.assessed = assess(c);
      move(c, chosen.next, chosen.label);
      if (chosen.next === 'closed') return show('sak', 'Saken er avsluttet.');
    } else {
      c.answers[key] = chosen.save(number);
      c.assessed = assess(c);
      if (!c.assessed.open.length && c.status === 'with_caseworker') move(c, 'ready', 'Saksbehandleren har svart på det reglene ikke avgjør alene.');
    }
    drawWork(c.assessed.open.length ? 'Svaret er lagret. Det gjenstår flere spørsmål.' : 'Svaret er lagret.');
  }

  // ---------- Drawing and events ----------
  const VIEWS = {
    soknad: { menu: 'Søknad', draw: applicationView },
    vedtak: { menu: 'Vedtak', draw: decisionView },
    brev: { menu: 'Brev', draw: letterView },
    sak: { menu: 'Sak', draw: caseView },
    saksbehandler: { menu: 'Saksbehandler', draw: caseworkerView },
    regler: { menu: 'Regler' },
    om: { menu: 'Om demoen' },
    klage: { draw: complaintView },
    'annen-kommune': { draw: otherKommuneView }
  };
  function draw() {
    const waiting = state.cases.filter(needsPerson).length;
    byId('menu').innerHTML = Object.entries(VIEWS).filter(([, v]) => v.menu).map(([id, v]) =>
      `<button type="button" data-go="${id}" ${id === state.view ? 'aria-current="page"' : ''}>${v.menu}${id === 'saksbehandler' ? ` (${waiting}<span class="visually-hidden"> saker venter</span>)` : ''}</button>`).join('');
    for (const id of ['om', 'regler']) byId(id).hidden = id !== state.view;
    byId('back').hidden = !state.back;
    byId('view').innerHTML = VIEWS[state.view].draw ? VIEWS[state.view].draw(current()) : '';
    document.title = 'Demo: ' + document.querySelector('main section:not([hidden]) h1, #view h1').textContent;
  }
  function say(text) { byId('message').textContent = text || ''; }
  function show(view, message) {
    state.view = view;
    state.back = null;
    draw();
    window.scrollTo(0, 0);
    document.querySelector('#view h1, main > section:not([hidden]) h1').focus({ preventScroll: true });
    say(message);
  }
  // The list of errors goes above the form, and everything the visitor has filled in stays.
  function showErrors(form, errors) {
    if (byId('errors')) byId('errors').remove();
    form.insertAdjacentHTML('beforebegin', `<div class="errors" role="alert" tabindex="-1" id="errors"><strong>Dette må rettes:</strong><ul>${errors.map(([id, text]) => `<li><a href="#${id}">${text}</a></li>`).join('')}</ul></div>`);
    byId('errors').focus();
  }
  // Draws the application again around the field that was changed. The field itself is left alone, so that a date can be typed digit by digit.
  function redrawAround(field) {
    const fresh = document.createElement('div');
    fresh.innerHTML = applicationView();
    const kept = field.closest('.field'), match = fresh.querySelector('#' + field.id).closest('.field');
    const nodes = [...match.parentElement.childNodes], at = nodes.indexOf(match);
    for (const old of [...kept.parentElement.childNodes]) if (old !== kept) old.remove();
    kept.before(...nodes.slice(0, at));
    kept.after(...nodes.slice(at + 1));
    if (byId('errors')) byId('errors').remove();
  }
  function drawWork(message) {
    draw();
    const heading = byId('work');
    heading.focus({ preventScroll: true });
    heading.scrollIntoView();
    say(message);
  }
  function showRule(id) {
    if (state.view !== 'regler') {
      const back = { view: state.view, y: window.scrollY };
      show('regler');
      state.back = back;
      byId('back').hidden = false;
    }
    const rule = byId(id);
    rule.open = true;
    rule.querySelector('summary').focus({ preventScroll: true });
    rule.scrollIntoView();
  }

  document.addEventListener('change', event => {
    const field = event.target;
    if (field.id === 'family') state.form = newForm(FAMILIES.find(x => x.id === field.value));
    else if (field.id === 'pick') state.current = field.value;
    else if (field.id === 'applied') {
      if (readApplication()) redrawAround(field);
      return;
    } else if (field.closest('#application') && field.type !== 'number' && field.type !== 'date') readApplication();
    else return;
    draw();
    byId(field.id).focus({ preventScroll: true });
  });

  document.addEventListener('click', event => {
    const link = event.target.closest('a[href^="#"]'), pressed = event.target.closest('button'), c = current();
    if (link) {
      event.preventDefault();
      const id = link.hash.slice(1);
      if (id.startsWith('regel-')) showRule(id);
      else byId(id).focus();
    } else if (pressed && pressed.id === 'back') {
      const { view, y } = state.back;
      show(view);
      window.scrollTo(0, y);
    } else if (pressed && pressed.dataset.go) show(pressed.dataset.go);
    else if (pressed && pressed.dataset.work) {
      state.current = pressed.dataset.work;
      drawWork();
    } else if (pressed && pressed.dataset.act === 'access') {
      c.access = true;
      drawWork('Saken er åpnet.');
    } else if (pressed && pressed.dataset.act === 'request') {
      c.request = requestFor(c);
      move(c, 'waiting_for_applicant', 'Kommunen har bedt om: ' + c.request, Engine.addDays(c.day, 2));
      show('sak', 'Spørsmålet er sendt til søkeren.');
    } else if (pressed && pressed.dataset.act) {
      CASE_ACTIONS[pressed.dataset.act](c);
      show('sak', current().log[current().log.length - 1].text);
    }
  });

  document.addEventListener('submit', event => {
    event.preventDefault();
    const form = event.target;
    if (form.id === 'application') sendApplication();
    else if (form.id === 'complaint') sendComplaint(form);
    else if (form.id === 'decide') {
      const c = current();
      decide(c, 'person', Engine.addDays(c.day, 5));
      show('vedtak', 'Vedtaket er fattet.');
    } else saveTask(form);
  });

  // ---------- Start ----------
  function rateTable(label, values) {
    return `<h3>${label}</h3><ul>${values.map(v => `<li>${kr(v.value)} fra ${longDate(v.from)}${v.to ? ' til ' + longDate(v.to) : ''}</li>`).join('')}</ul>`;
  }
  byId('rates').innerHTML = rateTable('Makspris per måned i de fleste kommuner', Engine.RATES.max_price.standard)
    + rateTable('Makspris per måned i de minst sentrale kommunene', Engine.RATES.max_price.least_central)
    + rateTable('Pris i tiltakssonen (Finnmark og Nord-Troms)', Engine.RATES.max_price.action_zone)
    + rateTable('Gratis kjernetid når inntekten er lavere enn', Engine.RATES.core_hours_income_limit);

  // Some cases to look at from the start. The last one is shown first.
  for (const id of ['nedgang', 'deltid', 'plasser', 'skjermet', 'tre']) addCase(newForm(FAMILIES.find(x => x.id === id)), 'Søknaden er kommet inn.');
  draw();
})();
