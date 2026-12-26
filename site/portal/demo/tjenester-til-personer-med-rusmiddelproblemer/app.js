// The page. It holds no rule of its own: engine.js answers what may happen, and flow.js does it or stops it.
// Nothing is sent or stored. What the visitor picks lives in `state` and is gone when the page is closed.
{
  const { Engine, Flow, Rules, Cases } = globalThis;
  const { calc } = Engine;
  const $ = selector => document.querySelector(selector);

  const fresh = () => ({ today: Flow.FIRST_DAY, current: 0, page: 1, kind: 'alle', fault: '', error: '', log: [], cases: Cases.map(Flow.open) });
  let state = fresh();
  const current = () => state.cases[state.current];

  // Words and small pieces of markup

  const MONTHS = ['januar', 'februar', 'mars', 'april', 'mai', 'juni', 'juli', 'august', 'september', 'oktober', 'november', 'desember'];
  const WEEKDAYS = ['søndag', 'mandag', 'tirsdag', 'onsdag', 'torsdag', 'fredag', 'lørdag'];
  const KINDS = { lov: 'Loven', veileder: 'Råd fra Helsedirektoratet', valg: 'Vårt valg' };
  const YES_NO = [['ja', 'Ja'], ['nei', 'Nei']];
  const YES_NO_UNKNOWN = [...YES_NO, ['vet ikke', 'Vet ikke']];
  const DEMO_MARK = 'Demo. Oppdiktet sak.';

  const day = d => `${Number(d.slice(8))}. ${MONTHS[d.slice(5, 7) - 1]} ${d.slice(0, 4)}`;
  const weekday = d => WEEKDAYS[new Date(d + 'T00:00:00Z').getUTCDay()];
  const capital = word => word[0].toUpperCase() + word.slice(1);
  const escape = words => words.replace(/&/g, '&amp;').replace(/</g, '&lt;');
  const button = (action, label, second) => `<button type="button" data-do="${action}"${second ? ' class="second"' : ''}>${label}</button>`;
  const go = (view, label, second) => `<a class="button${second ? ' second' : ''}" href="#${view}">${label}</a>`;
  const row = (...items) => `<div class="row">${items.join('')}</div>`;
  const note = (words, kind = '') => `<div class="note ${kind}">${words}</div>`;

  // name says where the answer is kept: report.x, f.x or conditions.x.
  const radio = (name, question, value, options, hint) => `<fieldset><legend>${question}</legend>
    ${hint ? `<p class="hint">${hint}</p>` : ''}<div class="options">${options.map(([option, label], i) => `
      <label><input type="radio" id="${name}-${i}" name="${name}" value="${option}"${option === value ? ' checked' : ''}> ${label}</label>`).join('')}
    </div></fieldset>`;
  const fixed = (label, words) => `<div class="fixed"><p><strong>${label}</strong></p><p>${words}</p><p class="hint">Fast tekst i demoen. Her kan ingen skrive.</p></div>`;

  const sourceLine = s => `<li>«${s.quote}» <a href="${s.url}" target="_blank" rel="noopener">${s.name}</a></li>`;
  const ruleBody = r => `<p>${r.text}</p>${r.choice ? `<p class="choice"><strong>Vårt valg:</strong> ${r.choice}</p>` : ''}
    <ul class="sources">${r.sources.map(sourceLine).join('')}</ul>`;
  const tag = kind => `<span class="tag ${kind}">${KINDS[kind]}</span>`;
  const rulesBeside = ids => `<aside class="card" aria-labelledby="rules-beside"><h2 id="rules-beside">Reglene bak dette steget</h2>
    <p class="hint">Utkast fra KI. Ikke validert.</p>${ids.map(id => {
      const r = Rules.byId[id];
      return `<details><summary>${tag(r.kind)} ${r.title}</summary>${ruleBody(r)}</details>`;
    }).join('')}</aside>`;

  const casePicker = () => `<div class="field"><label for="pick">Oppdiktet sak</label><select id="pick">${state.cases.map((c, i) =>
    `<option value="${i}"${i === state.current ? ' selected' : ''}>${c.short}</option>`).join('')}</select></div>`;
  const errorBox = () => (state.error ? `<div class="note stop" id="error" tabindex="-1"><p><strong>Saken går ikke videre.</strong></p>${state.error}</div>` : '');

  // The letters. The demo mark is part of the text, first and last, so that it follows a copy or a print.
  const letter = (title, body) => `<article class="letter"><p class="mark">${DEMO_MARK}</p><h2>${title}</h2>${body}
    <p class="mark">${DEMO_MARK} Dette er ikke et brev fra en kommune.</p></article>`;

  const receipt = c => letter('Vi har fått meldingen din', `<p>Til ${c.relative}. Mottatt ${day(c.received)}. Saksnummer ${c.id}.</p>
    <p>Dette skjer nå:</p><ol>
    <li>En ansatt ser på meldingen senest ${day(calc.first_look({ received: c.received }).due)}.</li>
    <li>Vi tar kontakt med ${c.person} og undersøker saken.</li>
    <li>Du får beskjed når vi er ferdige. Vi kan ikke love en dato. Har vi ikke svart innen ${day(calc.interim({ received: c.received, today: state.today }).due)}, forteller vi deg hvorfor.</li></ol>
    <p>Blir det fare for liv, ring 113. Ikke vent på oss.</p>`);

  const interimLetter = c => letter('Saken tar lengre tid', `<p>Til ${c.relative}. ${day(c.interim)}.</p>
    <p>Vi fikk meldingen din ${day(c.received)}. Vi er ikke ferdige, fordi vi venter på opplysninger. Vi vet ikke ennå når du får svar.</p>
    <p>Blir det fare for liv, ring 113. Ikke vent på oss.</p>`);

  const answerLetter = (c, consent) => {
    const may = calc.answer({ is_relative: c.is_relative, consent });
    const outcome = c.outcome === 'fremme'
      ? 'Kommunen har sendt saken til barneverns- og helsenemnda. Det er nemnda som avgjør den.'
      : 'Saken går ikke til nemnda. Kommunen følger opp med frivillig hjelp.';
    return letter('Svar på meldingen din', `<p>Til ${c.relative}. ${day(c.answered || state.today)}.</p>
      <p>Vi fikk meldingen din ${day(c.received)}. Takk for at du sa fra.</p>
      ${c.is_relative ? '<p>Vi har undersøkt saken og er ferdige. Pårørende skal få vite det, etter helse- og omsorgstjenesteloven § 10-1.</p>' : '<p>Vi har sett på meldingen.</p>'}
      ${may.outcome ? `<p>${c.person} har sagt ja til at vi forteller deg dette: ${outcome}</p>` : '<p>Vi har taushetsplikt og kan ikke si mer om saken. Det betyr ikke at vi lot være å gjøre noe.</p>'}
      ${may.no_appeal ? '<p>Du er ikke part i saken, og svaret kan ikke klages på.</p>' : ''}
      ${may.support ? '<p>Trenger du noen å snakke med? Ring Ivareta – Pårørendetelefonen, 800 40 567. Ved fare for liv, ring 113.</p>' : ''}
      <p>Hilsen saksbehandleren i Eksempel kommune</p>`);
  };

  // 1. The relative reports

  const reportSummary = r => `Melderen er ${r.relation}. Gravid: ${r.pregnant}. Barn i hjemmet: ${r.children}. Har prøvd å få hjelp før: ${r.tried}. Personen vet om meldingen: ${r.knows}.`;
  const FORM = {
    1: { rules: ['R02'], body: (c, r) => radio('report.danger_now', 'Er det fare for liv akkurat nå?', r.danger_now ? 'ja' : 'nei', YES_NO, 'For eksempel at personen ikke våkner, har tatt en overdose eller sier at han eller hun vil dø.')
      + (r.danger_now ? note('<p><strong>Ring <a href="tel:113">113</a> nå.</strong></p><p>Skjemaet stopper her. Er dette på ordentlig, må du ringe. Denne siden varsler ingen.</p>', 'stop') : '') },
    2: { rules: ['R03', 'R04'], body: (c, r) => fixed('Hvem er du?', c.relative)
      + radio('report.relation', 'Hva er du for personen?', r.relation, Flow.RELATIONS.map(x => [x, capital(x)]))
      + radio('report.named_by_person', 'Har personen selv sagt at du er pårørende?', r.named_by_person ? 'ja' : 'nei', [['ja', 'Ja'], ['nei', 'Nei, eller jeg vet ikke']])
      + (calc.relative(r).presumed ? '' : note('<p>Du kan melde fra selv om du ikke er pårørende. Kommunen bør se på saken, men plikten til å gi svar etter § 10-1 gjelder bare pårørende.</p>')) },
    3: { rules: ['R05', 'R08', 'R09'], body: (c, r) => fixed('Hvem er du bekymret for?', `${c.person}, ${c.age} år`)
      + radio('report.here', 'Er personen i Eksempel kommune nå?', r.here, YES_NO_UNKNOWN)
      + (r.here === 'nei' ? note('<p>Skjemaet stopper her. Saken hører til i kommunen der personen er nå.</p>', 'stop') : '')
      + radio('report.pregnant', 'Er personen gravid?', r.pregnant, YES_NO_UNKNOWN, 'Da haster det mer, og § 10-3 gjelder.')
      + radio('report.children', 'Bor det barn sammen med personen?', r.children, YES_NO_UNKNOWN) },
    4: { rules: ['R01', 'R12'], body: (c, r) => fixed('Hva er du bekymret for?', c.worry)
      + radio('report.tried', 'Har personen prøvd å få hjelp før?', r.tried, YES_NO_UNKNOWN) },
    5: { rules: ['R06', 'R17'], body: (c, r) => `<h2>Les dette før du sender</h2><ul>
        <li><strong>Personen får vite om meldingen.</strong> Kommunen tar kontakt og snakker om det du har skrevet.</li>
        <li><strong>Personen kan be om å få se den.</strong> Vi kan ikke love å holde navnet ditt skjult.</li>
        <li><strong>Du får beskjed når saken er undersøkt.</strong> Hva kommunen kom fram til, får du bare vite hvis personen sier ja til det.</li>
        <li><strong>Kommunen prøver frivillig hjelp først.</strong> Tvang er bare aktuelt når det ikke er nok.</li></ul>`
      + radio('report.knows', 'Vet personen at du melder fra?', r.knows, YES_NO)
      + note(`<p><strong>Dette har du svart</strong></p><p>${reportSummary(r)}</p>`) }
  };
  const LAST_PAGE = Object.keys(FORM).length;

  const reportView = () => {
    const c = current();
    if (c.received) {
      return `<h1 tabindex="-1">Kvitteringen til den pårørende</h1>${casePicker()}<div class="columns"><section>
        <p><strong>Ingenting er sendt.</strong> I en ekte løsning ville ${c.relative} fått dette:</p>${receipt(c)}
        ${row(go('kommunen', 'Se saken hos kommunen'))}</section>${rulesBeside(['R01', 'R10', 'R11'])}</div>`;
    }
    const { rules, body } = FORM[state.page];
    const stopped = (state.page === 1 && !calc.intake(c.report).goes_on) || (state.page === 3 && c.report.here === 'nei');
    const forward = state.page < LAST_PAGE ? button('next', 'Neste') : button('receive', 'Send inn (bare i demoen)');
    return `<h1 tabindex="-1">Meld fra til kommunen</h1>${casePicker()}<div class="columns"><section class="card">
      <p class="hint">Side ${state.page} av ${LAST_PAGE}. Svarene er fylt ut fra den oppdiktede saken. Du kan endre dem.</p>
      ${body(c, c.report)}${errorBox()}
      ${row(state.page > 1 ? button('back', 'Tilbake', true) : '', stopped ? '' : forward)}</section>${rulesBeside(rules)}</div>`;
  };

  // 2. The municipality looks into it

  const status = c => {
    if (c.closed) return 'Avsluttet';
    if (c.answered) return 'Svar er sendt';
    if (c.decided) return 'Avgjort, svar mangler';
    if (c.temporary) return 'Midlertidig vedtak';
    if (c.investigated) return 'Klar for avgjørelse';
    if (c.looked) return 'Undersøkes';
    return c.received ? 'Ny melding' : 'Ikke sendt ennå';
  };
  const isLate = c => Boolean(c.received && !c.answered && !c.interim && !c.closed && calc.interim({ received: c.received, today: state.today }).needed);
  const reminders = c => {
    if (!c.received || c.closed) return [];
    const list = [];
    if (!c.looked) {
      const { due } = calc.first_look({ received: c.received });
      list.push(state.today > due ? `Forsinket: skulle vært sett på innen ${day(due)}.` : `Ses på innen ${day(due)}.`);
    }
    if (c.temporary && !c.decided) {
      const { due, lapsed } = calc.temporary({ decided: c.temporary, today: state.today });
      list.push(lapsed ? `Det midlertidige vedtaket falt bort etter ${day(due)}.` : `Må sendes til nemnda innen ${day(due)}.`);
    }
    if (isLate(c)) list.push('Melderen skal ha et foreløpig svar.');
    return list;
  };
  const goesFirst = c => Boolean(c.received && !c.closed && calc.track(c.report).first_in_line);
  const queue = () => {
    const place = c => (c.closed ? 3 : !c.received ? 2 : goesFirst(c) ? 0 : 1);
    const sorted = state.cases.map((c, i) => ({ c, i })).sort((a, b) => place(a.c) - place(b.c) || a.i - b.i);
    return `<section class="card" aria-labelledby="queue"><h2 id="queue">Saker</h2><ul class="queue">${sorted.map(({ c, i }) => `
      <li><button type="button" class="second" id="case-${i}" data-case="${i}" aria-pressed="${i === state.current}"><strong>${c.person}. ${status(c)}.</strong>
      ${c.short}. ${goesFirst(c) ? '<strong>Gravid eller usikkert, går først.</strong> ' : ''}${reminders(c).join(' ')}</button></li>`).join('')}</ul></section>`;
  };

  const FIELDS = { look: ['is_relative', 'urgent', 'children'], investigate: ['voluntary', 'agreed'], decide: ['conditions', 'harm', 'outcome', 'reason'], answer: ['consent'] };
  const stageOf = c => (!c.looked ? 'look' : !c.investigated ? 'investigate' : !c.decided ? 'decide' : !c.answered ? 'answer' : 'close');
  const likeExample = () => button('fill', 'Svar som i eksemplet', true);

  const STAGES = {
    look: { title: 'Første vurdering', rules: Rules.steps[2].rules, body: (c, f) => note(`<p><strong>Meldingen:</strong> ${c.worry}</p><p>${reportSummary(c.report)}</p>`)
      + radio('f.is_relative', 'Er melderen pårørende?', f.is_relative, YES_NO, `Ut fra svarene ser det ${calc.relative(c.report).presumed ? '' : 'ikke '}slik ut. En ansatt må bekrefte.`)
      + radio('f.urgent', 'Haster saken?', f.urgent, YES_NO)
      + (c.report.children === 'nei' ? '' : radio('f.children', 'Skal barnevernet ha melding?', f.children, YES_NO, 'Vurder barnevernsloven § 13-2. Systemet melder ikke selv.'))
      + row(button('look', 'Lagre vurderingen'), likeExample()) },
    investigate: { title: 'Undersøkelser', rules: ['R01', 'R12'], body: (c, f) => `<p>Snakk med ${c.person}. Spør om samtykke før du henter opplysninger fra andre.</p>`
      + radio('f.voluntary', 'Hva med frivillig hjelp?', f.voluntary, Object.entries(Flow.VOLUNTARY))
      + radio('f.agreed', 'Passer et opphold med avtalt tvang (§ 10-4)?', f.agreed, YES_NO, 'Da sier personen selv ja på forhånd til å kunne bli holdt tilbake en tid.')
      + row(button('investigate', 'Undersøkelsene er ferdige'), likeExample()) },
    decide: { title: 'Avgjørelse', rules: ['R12', ...Rules.steps[4].rules], body: (c, f) => `<p>Vilkårene i <a href="https://lovdata.no/lov/2011-06-24-30/§${c.section}" target="_blank" rel="noopener">§ ${c.section}</a>. Alle må være oppfylt før saken kan gå til nemnda. Systemet foreslår ikke noe svar.</p>`
      + Engine.CONDITIONS[c.section].map(x => radio('conditions.' + x.id, x.text, (f.conditions || {})[x.id], YES_NO_UNKNOWN)).join('')
      + (c.temporary ? note(`<p>Midlertidig vedtak er tatt ${day(c.temporary)}. ${reminders(c).join(' ')}</p>`)
        : radio('f.harm', 'Kan det gjøre stor skade å vente på nemnda?', f.harm, YES_NO, 'Bare da kan kommunen ta et midlertidig vedtak selv.')
          + (f.harm === 'ja' ? note(`<p>Et midlertidig vedtak må også straks til nemndlederen for godkjenning (<a href="https://lovdata.no/lov/2021-06-18-97/§14-22" target="_blank" rel="noopener">barnevernsloven § 14-22</a>). Det steget er ikke med i demoen.</p>${row(button('temporary', 'Ta midlertidig vedtak', true))}`) : ''))
      + radio('f.outcome', 'Hva vil kommunen gjøre?', f.outcome, [['fremme', 'Sende saken til nemnda'], ['frivillig', 'Ikke sende. Gi frivillig hjelp']])
      + (f.outcome ? radio('f.reason', 'Hvorfor?', f.reason, Flow.reasonsFor(c, f).map(r => [r.id, r.text]), 'Faste begrunnelser. Bare de som passer med svarene over, vises.') : '')
      + row(button('decide', 'Lagre avgjørelsen'), likeExample()) },
    answer: { title: 'Svar til den som meldte', rules: Rules.steps[5].rules, body: (c, f) => (c.is_relative
      ? radio('f.consent', `Har ${c.person} sagt ja til at ${c.relative} får vite hva kommunen kom fram til?`, f.consent, YES_NO)
      : '<p>Melderen er ikke pårørende. Kommunen kan svare, men svaret sier ikke noe om hva den kom fram til.</p>')
      + (c.is_relative && !f.consent ? '' : answerLetter(c, f.consent === 'ja'))
      + row(button('answer', 'Send svaret (bare i demoen)'), c.is_relative ? likeExample() : '', button('close', 'Avslutt saken', true)) },
    close: { title: 'Avslutning', rules: ['R16'], body: c => (c.closed ? '<p><strong>Saken er avsluttet.</strong></p>' : '<p>Svaret er sendt. Saken kan avsluttes.</p>')
      + row(c.closed ? '' : button('close', 'Avslutt saken'), go('svar', `Se det ${c.relative} ser`, !c.closed)) }
  };

  const doneSoFar = c => [
    [c.received, `Melding fra ${c.relative}.`],
    [c.looked, `${c.is_relative ? 'Melderen er pårørende.' : 'Melderen er ikke pårørende. Kommunen ser på saken likevel.'} ${c.urgent ? 'Saken haster.' : 'Vanlig hastegrad.'}`],
    [c.investigated, `Undersøkt. ${Flow.VOLUNTARY[c.voluntary]}.`],
    [c.temporary, 'Midlertidig vedtak.'],
    [c.interim, 'Foreløpig svar er sendt.'],
    [c.decided, c.outcome === 'fremme' ? 'Saken er sendt til barneverns- og helsenemnda, som avgjør den.' : 'Saken går ikke til nemnda. Personen får frivillig hjelp.'],
    [c.answered, c.consent ? 'Svaret sier hva kommunen kom fram til.' : 'Svaret sier ikke hva kommunen kom fram til.'],
    [c.closed, 'Avsluttet.']
  ].filter(([date]) => date).sort((a, b) => a[0].localeCompare(b[0]));

  const municipalityView = () => {
    const c = current(), stage = STAGES[stageOf(c)];
    const clock = `<div class="clock"><p>Dato i demoen: <strong>${weekday(state.today)} ${day(state.today)}</strong></p>${row(button('day', 'Gå én dag fram', true), button('week', 'Gå én uke fram', true))}</div>`;
    const work = c.received
      ? `<ul class="done">${doneSoFar(c).map(([date, words]) => `<li><strong>${day(date)}.</strong> ${words}</li>`).join('')}</ul>
        ${isLate(c) ? note(`<p>Det er gått over en måned. ${c.relative} skal ha beskjed om hvorfor det tar tid.</p>${row(button('interim', 'Send foreløpig svar (bare i demoen)', true))}`, 'stop') : ''}
        <h3 id="stage" tabindex="-1">${stage.title}</h3>${errorBox()}${stage.body(c, c.f)}`
      : `<p id="stage" tabindex="-1">Meldingen er ikke sendt ennå. Gå gjennom skjemaet, eller send den slik det er fylt ut.</p>${errorBox()}${row(button('receive', 'Send inn eksemplet'), go('melding', 'Gå til skjemaet', true))}`;
    return `<h1 tabindex="-1">Kommunens saksliste</h1>${clock}<div class="columns"><section class="card"><h2>${c.person}, ${c.age} år</h2>
      <p class="hint">${c.id}. ${c.teaches}</p>${work}</section>
      <div>${queue()}${c.received ? rulesBeside(isLate(c) ? ['R11', ...stage.rules] : stage.rules) : ''}</div></div>`;
  };

  // 3. The relative gets an answer

  const answerView = () => {
    const c = current();
    const next = !c.received ? row(go('melding', 'Begynn med meldingen')) : !c.answered ? row(go('kommunen', 'Gå videre i saken hos kommunen')) : '';
    const waiting = !c.received ? 'Meldingen er ikke sendt ennå.'
      : c.closed ? 'Saken er avsluttet uten svar. Kommunen har ikke plikt til å svare en som ikke er pårørende.'
        : 'Svaret er ikke sendt ennå. Kommunen kan ikke love en dato.';
    const steps = [[c.received, 'Meldingen er mottatt'], [c.looked, 'En ansatt har sett på den'], [c.decided, 'Kommunen har undersøkt saken'], [c.answered, 'Svaret er sendt']];
    return `<h1 tabindex="-1">Saken slik ${c.relative} ser den</h1>${casePicker()}<div class="columns"><section class="card">
      <ol class="done">${steps.map(([date, words]) => `<li>${words}: <strong>${date ? day(date) : 'ikke ennå'}</strong></li>`).join('')}</ol>
      ${c.interim ? interimLetter(c) : ''}${c.answered ? answerLetter(c, c.consent) : `<p>${waiting}</p>`}${next}</section>
      ${rulesBeside(Rules.steps[5].rules)}</div>`;
  };

  // The rules and the log

  const rulesView = () => {
    const count = kind => Rules.list.filter(r => r.kind === kind).length;
    const shown = Rules.list.filter(r => state.kind === 'alle' || r.kind === state.kind);
    const filters = [['alle', 'Alle'], ...Object.entries(KINDS)];
    return `<h1 tabindex="-1">${Rules.list.length} regler, og hvor de kommer fra</h1>
      <p><strong>Ikke validert.</strong> Reglene er et utkast fra KI (Claude Opus 5.6). ${count('lov')} bygger på loven, ${count('veileder')} på råd fra Helsedirektoratet, og ${count('valg')} er vårt valg fordi ingen kilde bestemmer det. <a href="#om">Se spørsmålene en jurist må svare på</a>.</p>
      <div class="row" role="group" aria-label="Vis regler">${filters.map(([kind, label]) => `<button type="button" id="kind-${kind}" class="second" data-kind="${kind}" aria-pressed="${state.kind === kind}">${label}</button>`).join('')}</div>
      ${shown.map(r => `<article class="card"><h2>${r.title}</h2><p>${tag(r.kind)} ${r.id}. ${r.who === 'person' ? 'Et menneske avgjør.' : 'Systemet gjør det selv.'}</p>${ruleBody(r)}</article>`).join('')}`;
  };

  const logView = () => {
    const heading = `<h1 tabindex="-1">Loggen viser hvilke regler som ble brukt</h1>
      <p>Hver hendelse blir én post med regler, kilder og rollen til den som avgjorde. Kontrollen leser loggen, regner svarene ut på nytt og ser etter det som mangler.</p>`;
    if (!state.log.length) return `${heading}${note(`<p>Loggen er tom. Send en melding, eller spill gjennom de fire sakene.</p>${row(button('play', 'Spill gjennom alle fire sakene'))}`)}`;
    const spoiled = state.fault ? Flow.spoil(state.log, state.fault) : null;
    const log = spoiled || state.log, found = Engine.check(log, state.today);
    return `${heading}
      <div class="field"><label for="fault">Prøv å jukse</label><p class="hint" id="fault-hint">Feilen settes inn i en kopi. Sakene dine blir ikke endret.</p>
      <select id="fault" aria-describedby="fault-hint"><option value="">Ingen feil</option>${Object.entries(Flow.FAULTS).map(([code, fault]) =>
        `<option value="${code}"${code === state.fault ? ' selected' : ''}>${fault.text}</option>`).join('')}</select></div>
      ${state.fault && !spoiled ? note('<p>Loggen har ingen post der denne feilen kan settes inn. Spill gjennom sakene først.</p>') : ''}
      ${found.length
        ? note(`<p><strong>${found.length} feil i ${log.length} poster</strong></p><ul>${found.map(x => `<li>Post ${x.record + 1}: ${x.words}</li>`).join('')}</ul>`, 'stop')
        : note(`<p><strong>Ingen feil i ${log.length} poster</strong></p><p>Det beviser ikke at loven er fulgt. Ingen jurist har kontrollert reglene, og feil opplysninger i saken blir ikke funnet.</p>`)}
      <h2>Postene</h2>${log.map((r, i) => `<details class="record"><summary>${i + 1}. ${day(r.happened_on)}. ${r.id}. ${Rules.steps[r.steps[0]].name}</summary>
        <pre tabindex="0" role="region" aria-label="Post ${i + 1}">${escape(JSON.stringify(r, null, 1))}</pre></details>`).join('')}`;
  };

  // Drawing. start and om stand in index.html, so that they can be read without script.

  const VIEWS = { start: 'Start', melding: '1. Melding', kommunen: '2. Kommunen', svar: '3. Svaret', regler: 'Reglene', logg: 'Loggen', om: 'Om demoen' };
  const DRAWN = { melding: reportView, kommunen: municipalityView, svar: answerView, regler: rulesView, logg: logView };
  const viewName = () => (Object.hasOwn(VIEWS, location.hash.slice(1)) ? location.hash.slice(1) : 'start');
  const say = words => { $('#message').textContent = words; };

  const draw = () => {
    const name = viewName(), focused = document.activeElement.id;
    $('#menu').innerHTML = Object.entries(VIEWS).map(([id, label]) => `<a href="#${id}"${id === name ? ' aria-current="page"' : ''}>${label}</a>`).join('');
    $('#start').hidden = name !== 'start';
    $('#om').hidden = name !== 'om';
    $('#view').innerHTML = DRAWN[name] ? DRAWN[name]() : '';
    if (focused && document.getElementById(focused)) document.getElementById(focused).focus({ preventScroll: true });
  };
  const moveTo = selector => {
    const target = $(selector);
    target.focus({ preventScroll: true });
    target.scrollIntoView();
  };
  const toHeading = () => moveTo('main h1:not([hidden] *)');
  const show = name => {
    if (viewName() !== name) location.hash = name; // hashchange draws it
    else { draw(); toHeading(); }
  };

  // What the visitor can do

  // Says which conditions are missing when a decision is stopped, so that the visitor sees the rule at work.
  const missingIn = (c, step) => {
    const given = { section: c.section, voluntary: c.voluntary, conditions: c.f.conditions, serious_harm_if_waiting: c.f.harm };
    const words = { voluntary: 'Frivillig hjelp må være prøvd eller vurdert til ikke å passe' };
    Engine.CONDITIONS[c.section].forEach(x => { words[x.id] = x.text; });
    const { missing } = step === 'temporary' ? calc.temporary_decision(given) : calc.propose(given);
    return missing.length ? `<p>Dette er ikke oppfylt eller ikke besvart:</p><ul>${missing.map(id => `<li>${words[id]}</li>`).join('')}</ul>` : '';
  };
  const SAVED = { receive: 'Meldingen er sendt i demoen', look: 'Vurderingen er lagret', investigate: 'Undersøkelsene er lagret', temporary: 'Midlertidig vedtak er tatt', decide: 'Avgjørelsen er lagret', answer: 'Svaret er sendt i demoen', interim: 'Foreløpig svar er sendt i demoen', close: 'Saken er avsluttet' };
  const take = step => {
    const c = current();
    try {
      Flow.steps[step](c, state.log, state.today, c.f);
    } catch (stop) {
      const toBoard = step === 'temporary' || (step === 'decide' && c.f.outcome === 'fremme');
      state.error = `<p>${stop.message}.</p>${toBoard ? missingIn(c, step) : ''}`;
      draw();
      return moveTo('#error');
    }
    state.page = 1;
    draw();
    say(SAVED[step] + '.');
    return viewName() === 'kommunen' ? moveTo('#stage') : toHeading();
  };

  const dropReasonThatDoesNotFit = c => {
    if (!Flow.reasonsFor(c, c.f).some(r => r.id === c.f.reason)) delete c.f.reason;
  };
  const turnPage = by => { state.page += by; draw(); toHeading(); };
  const passDays = n => { state.today = Engine.addDays(state.today, n); draw(); say(`Datoen i demoen er ${day(state.today)}.`); };
  const ACTIONS = {
    next: () => turnPage(1),
    back: () => turnPage(-1),
    day: () => passDays(1),
    week: () => passDays(7),
    fill() {
      const c = current(), example = Flow.open(Cases[state.current]).staff;
      FIELDS[stageOf(c)].forEach(field => { c.f[field] = example[field]; });
      if (stageOf(c) === 'decide') dropReasonThatDoesNotFit(c);
      draw();
      say('Svarene fra eksemplet er fylt inn. Ingenting er lagret ennå.');
    },
    play() {
      state = fresh();
      state.log = Flow.play(state.cases);
      state.today = state.cases[0].closed;
      show('svar');
      say('Alle fire sakene er spilt gjennom.');
    },
    reset() { state = fresh(); show('start'); say('Demoen er satt tilbake.'); }
  };

  document.addEventListener('click', event => {
    const pressed = event.target.closest('button');
    if (!pressed) return;
    state.error = '';
    const { do: action, case: index, kind } = pressed.dataset;
    if (index) { state.current = Number(index); state.page = 1; draw(); moveTo('#stage'); }
    else if (kind) { state.kind = kind; draw(); }
    else if (ACTIONS[action]) ACTIONS[action]();
    else take(action);
  });

  document.addEventListener('change', event => {
    const { id, name, value } = event.target, c = current();
    state.error = '';
    if (id === 'pick') { state.current = Number(value); state.page = 1; }
    else if (id === 'fault') state.fault = value;
    else {
      const [place, field] = name.split('.');
      if (place === 'report') c.report[field] = ['danger_now', 'named_by_person'].includes(field) ? value === 'ja' : value;
      else if (place === 'conditions') c.f.conditions = { ...c.f.conditions, [field]: value };
      else c.f[field] = value;
      if (stageOf(c) === 'decide') dropReasonThatDoesNotFit(c);
      if (field === 'danger_now' && value === 'ja') say('Ring 113 nå. Skjemaet stopper her. Denne siden varsler ingen.');
      if (field === 'here' && value === 'nei') say('Skjemaet stopper her. Saken hører til i kommunen der personen er nå.');
    }
    draw();
  });

  window.addEventListener('hashchange', () => { state.error = ''; draw(); toHeading(); });
  draw();
}
