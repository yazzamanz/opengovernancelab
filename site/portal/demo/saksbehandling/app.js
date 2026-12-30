/* The page around the engine, for the overview (demo/saksbehandling/) and for each of the services, whose page names itself in data-service.
   It draws; engine.js and the services decide. State is kept per case in memory only: nothing is stored or sent. */
{
  const { services, run, print, TODAY, day } = PROTO, $ = (s) => document.querySelector(s);
  const ALL = [["dagpenger", "Dagpenger"], ["statsborgerskap", "Statsborgerskap"], ["skoleskyss", "Skoleskyss"], ["byggesak", "Byggesak"], ["sosialhjelp", "Sosialhjelp"]];
  const S = services.find((s) => s.slug === document.body.dataset.service) || null;   /* null on the overview */
  const esc = (t) => String(t).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const KINDS = { lov: "Lov", forskrift: "Forskrift", praksis: "Veiledning fra myndigheten", valg: "Vårt valg i prototypen, ikke loven" };
  const MARKS = {
    sys: ["Kravet er oppfylt", '<circle cx="15" cy="15" r="14" fill="var(--sys)"/><path d="M8.5 15.5l4.5 4.5 8.5-9.5" fill="none" stroke="var(--on)" stroke-width="3"/>'],
    info: ["Systemet har funnet eller regnet ut", '<circle cx="15" cy="15" r="14" fill="var(--sys)"/><path d="M8.5 11h13M8.5 15.5h13M8.5 20h8" stroke="var(--on)" stroke-width="2.6"/>'],
    human: ["Et menneske vurderer", '<rect x="1" y="1" width="28" height="28" rx="5" fill="var(--hum)"/><circle cx="15" cy="10.5" r="4.5" fill="var(--on)"/><path d="M6 25c0-6 4-8.5 9-8.5s9 2.5 9 8.5z" fill="var(--on)"/>'],
    no: ["Kravet er ikke oppfylt", '<path d="M15 0l15 15-15 15L0 15z" fill="var(--no)"/><path d="M10.5 10.5l9 9m0-9l-9 9" stroke="var(--on)" stroke-width="3"/>'],
    missing: ["Noe mangler", '<circle cx="15" cy="15" r="13" fill="var(--warnbg)" stroke="var(--warn)" stroke-width="2.5"/><path d="M15 7.5v9.5m0 3v3" stroke="var(--warn)" stroke-width="3"/>'],
    skip: ["Ikke aktuelt her", '<circle cx="15" cy="15" r="12.5" fill="var(--bg)" stroke="var(--soft)" stroke-width="1.5"/><path d="M9.5 15h11" stroke="var(--soft)" stroke-width="2.5"/>'],
    waiting: ["Venter", '<circle cx="15" cy="15" r="12" fill="var(--bg)" stroke="var(--soft)" stroke-width="1.5" stroke-dasharray="3 4"/>'] };
  const markOf = (s) => (s.by === "human" ? "human" : { yes: "sys" }[s.result] || s.result);
  const mark = (k, hide) => `<span class="mk"><svg viewBox="0 0 30 30" ${hide ? 'aria-hidden="true"' : `role="img" aria-label="${MARKS[k][0]}"`}>${MARKS[k][1]}</svg></span>`;
  const key = () => `<ul class="key">${Object.keys(MARKS).map((k) => `<li>${mark(k, 1)}${MARKS[k][0]}</li>`).join("")}</ul>`;
  const strip = (r) => `<span class="strip">${r.steps.map((s) => mark(markOf(s), 1)).join("<i></i>")}</span>`;
  const out = (url, text) => `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(text)}</a>`;
  const links = (S, ids) => `<span class="rl">${[...new Set(ids)].map((id) => { const r = S.rules[id]; return r.url ? out(r.url, r.ref) : `<span class="soft">Vårt valg: ${esc(r.title)}</span>`; }).join("")}</span>`;
  /* Anyone can prove an error: the portal's own form opens in a window of its own, about this place in this demo, and asks for the source. */
  const report = (slug, place, what) => `<a class="rep" href="../../#feedback/demo/${slug}${place ? "/" + esc(place) : ""}" target="_blank" rel="noopener">Si fra om en feil<span class="sr"> ${esc(what)}</span></a>`;
  const kiHead = (what) => `<div class="kh"><strong>${what}</strong> · Claude Opus 5.6, 27. desember 2026 · Ikke validert</div>`;
  const now = () => new Date().toLocaleTimeString("nb-NO", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  const states = {}; let tab = "sak", overOpen = null, error = null;
  const chosen = {};
  const stateOf = (s, id) => (states[s.slug + "/" + id] ||= { facts: { ...s.cases.find((c) => c.id === id).facts }, answers: {}, overrides: {}, events: [{ at: now(), who: "System", what: "Saken er åpnet" }], sent: null, review: false, asked: false });
  const cur = () => S.cases.find((c) => c.id === (chosen[S.slug] ||= S.cases[0].id));
  const st = () => stateOf(S, cur().id);
  const say = (t) => { $("#live").textContent = ""; setTimeout(() => ($("#live").textContent = t), 30); };
  const event = (who, what, rules) => st().events.push({ at: now(), who, what, rules });
  const show = (f, v) => (v === null || v === "" || v === undefined ? "ikke oppgitt" : f.type === "valg" ? (f.options.find((o) => o[0] === v) || ["", v])[1] : f.type === "janei" ? (v ? "Ja" : "Nei") : f.type === "dato" ? day(v) : Number(v).toLocaleString("nb-NO") + (f.unit ? " " + f.unit : ""));

  function start() {
    const open = services.filter((s) => s.auto.allowed).length;
    return `<div class="hero"><div class="wrap"><h1>Hva kan systemet gjøre, og hva må et menneske avgjøre?</h1>
      <p>Fem prototyper av offentlig saksbehandling. Åpne en sak, endre opplysningene, ta avgjørelsen selv og les brevet innbyggeren får. Hvert steg viser regelen det bygger på.</p>
      <p><strong>Slik vi leser reglene, åpner de for at systemet avgjør alene i ${open} av ${services.length} tjenester i dag.</strong> I alle fem kan det gjøre forarbeidet.</p></div></div>
      <div class="wrap">${key()}<div class="services">${services.map((s) => `<section class="srv"><div><h2><a href="../${s.slug}/">${esc(s.title)}</a></h2><p class="soft small">${esc(s.level)}. Avgjøres av ${esc(s.body)}.</p><p>${esc(s.lead)}</p><p class="small"><strong>${s.auto.allowed ? "Loven åpner for at systemet avgjør klare saker alene." : "Vi har ikke funnet en regel som lar systemet avgjøre alene."}</strong><br>${links(s, s.auto.rules)}</p></div>
      <div>${s.cases.map((c) => { const r = run(s, c.facts); return `<a class="lane" href="../${s.slug}/#${c.id}"><b>${esc(c.title)}</b>${strip(r)}</a>`; }).join("")}</div></section>`).join("")}</div>${summary()}</div>`;
  }
  /* What the five say together. Written by AI before the build; each point links to the rule it rests on. */
  function summary() {
    const of = (slug) => services.find((s) => s.slug === slug), L = (...slugs) => slugs.map((slug) => links(of(slug), of(slug).auto.rules)).join(" ");
    const all = services.flatMap((s) => s.cases.map((c) => run(s, c.facts).status)), n = (status) => all.filter((x) => x === status).length;
    return `<section class="ki" aria-label="Analyse og forslag fra KI, ikke validert">${kiHead("Analyse og forslag fra KI")}<div class="kb"><h3>Analyse: tre ting som går igjen</h3><ul>
      <li>Av de ${all.length} oppdiktede sakene over stopper ${n("missing")} fordi noe mangler, og ${n("ask")} fordi et menneske må vurdere noe. ${n("refused")} får nei på et fast krav. Sakene er laget for å vise dette, så tallene sier ikke noe om ekte saker.</li>
      <li>Der avgjørelser kan tas automatisk i dag, har staten fått en egen regel om det. Vi har ikke funnet en slik regel for de tre tjenestene til kommuner og fylkeskommuner her.<br>Staten: ${L("dagpenger", "statsborgerskap")}<br>Kommuner og fylkeskommuner: ${L("skoleskyss", "byggesak", "sosialhjelp")}</li>
      <li>I dagpenger og statsborgerskap kan et klart ja komme uten et menneske. ${L("dagpenger", "statsborgerskap")}<br>Et nei bør alltid leses av et menneske først. Det er vårt valg, ikke et krav vi har funnet i loven.</li></ul>
      <h3>Forslag: tre veier, og hva som må bestemmes</h3><div class="cols">
      <div><strong>Gi skoleskyss en egen regel</strong><p>Departementet kan åpne for automatisk ja når avstanden er lang nok, slik det alt er gjort for betaling i SFO.</p><p><b>For:</b> Familien får svar med en gang. <b>Mot:</b> Målefeil i kartet blir vanskeligere å oppdage.</p>${L("skoleskyss")}</div>
      <div><strong>Gi enkle byggesaker en egen regel</strong><p>Bygg som følger planen, og som naboene ikke har merknader til, kan få automatisk ja.</p><p><b>For:</b> Folk slipper å vente på en sak ingen er uenig i. <b>Mot:</b> Kommunen skal også vurdere hvordan bygget ser ut.</p>${L("byggesak")}</div>
      <div><strong>La systemet forberede, ikke avgjøre</strong><p>For sosialhjelp er gevinsten at det som haster, når et menneske samme dag.</p><p><b>For:</b> Krever ingen lovendring. <b>Mot:</b> Saksbehandleren kan komme til å stole for mye på tallet systemet foreslår.</p>${L("sosialhjelp")}</div></div></div></section>`;
  }

  function resultBox(r) {
    const s = st(), o = r.outcome, human = r.steps.find((x) => x.result === "ask");
    let act;
    if (s.sent) act = `<p><strong>Ferdig kl. ${s.sent.at}.</strong> ${esc(s.sent.by)}</p><div class="btns"><button class="btn" data-do="tab" data-v="brev">Les brevet</button><button class="btn" data-do="reset">Start saken på nytt</button></div>`;
    else if (human) act = `<div class="btns"><button class="btn hum" data-do="goto" data-v="${human.id}">Gå til vurderingen</button></div>`;
    else if (r.status === "missing") act = `<div class="btns">${r.touched ? `<button class="btn hum" data-do="send" data-v="part">Godkjenn brevet som saksbehandler</button>` : `<button class="btn pri" data-do="send" data-v="ask">Be søkeren om det som mangler</button>`}<button class="btn" data-do="tab" data-v="brev">Les brevet</button></div>`;
    else act = `<div class="btns">${r.alone && !s.review ? `<button class="btn pri" data-do="send" data-v="auto">La systemet avgjøre</button><button class="btn" data-do="pull">Ta saken til et menneske</button>` : `<button class="btn hum" data-do="send" data-v="human">Godkjenn som saksbehandler</button>`}<button class="btn" data-do="tab" data-v="brev">Les brevet først</button></div>`;
    const why = s.sent || human || r.status === "missing" ? "" : r.alone && !s.review ? "Alle krav er oppfylt etter faste regler. Systemet kan avgjøre saken alene." : s.review ? "Saken er tatt ut til et menneske." : r.status === "refused" ? "Et avslag går aldri ut uten at et menneske har lest saken." : r.touched ? "Et menneske har gjort en vurdering, og må godkjenne brevet." : o.partial ? "Søkeren får bare en del av det hen ba om. Derfor må et menneske se på saken." : "Alle krav er oppfylt, men et menneske må godkjenne. Vi har ikke funnet en regel som lar systemet avgjøre alene.";
    return `<section class="result" data-s="${r.status}" aria-label="Resultat"><div><h2>${esc(o.title)}</h2>${why ? `<p>${why}</p>` : ""}${o.lines && o.lines.length ? `<dl class="lines">${o.lines.map((l) => `<div><dt>${esc(l.label)}</dt><dd>${esc(l.value)}</dd></div>`).join("")}</dl>` : ""}</div><div>${act}</div></section>`;
  }
  function field(f) {
    const s = st(), v = s.facts[f.id], was = cur().facts[f.id], id = "f-" + f.id, dis = s.sent ? "disabled" : "";
    const input = f.type === "valg" ? `<select id="${id}" data-f="${f.id}" ${dis}>${f.options.map((o) => `<option value="${esc(o[0])}" ${o[0] === v ? "selected" : ""}>${esc(o[1])}</option>`).join("")}</select>`
      : f.type === "janei" ? `<select id="${id}" data-f="${f.id}" ${dis}><option value="1" ${v ? "selected" : ""}>Ja</option><option value="" ${v ? "" : "selected"}>Nei</option></select>`
      : `<span class="unit">${f.type === "dato" ? `<input type="date" id="${id}" data-f="${f.id}" ${dis} value="${v ?? ""}">` : `<input type="number" inputmode="decimal" step="any" min="${f.min ?? 0}" max="${f.max ?? ""}" id="${id}" data-f="${f.id}" ${dis} value="${v ?? ""}">`}${f.unit ? `<span>${esc(f.unit)}</span>` : ""}</span>`;
    return `<div class="f ${v !== was ? "ch" : ""}"><label for="${id}">${esc(f.label)}</label>${input}<small>Fra: ${esc(f.from)}${v !== was ? ". <b>Endret av saksbehandler.</b>" : ""}</small></div>`;
  }
  const points = (list) => `<ul>${list.map((p) => `<li>${esc(p.text)} ${links(S, p.rules)}</li>`).join("")}</ul>`;
  function question(s) {
    const q = s.question;
    return `<form class="q" data-q="${s.id}"><h4>${esc(q.text)}</h4><div class="ki" role="group" aria-label="Analyse fra KI, ikke validert">${kiHead("Dette kan du se etter, samlet av KI")}<div class="kb cols"><div><h3>Taler for</h3>${points(q.for)}</div><div><h3>Taler mot</h3>${points(q.against)}</div></div></div>
      <fieldset><legend>Hva er din vurdering?</legend>${q.options.map((o) => `<label class="opt"><input type="radio" name="opt" id="o-${s.id}-${o.value}" value="${esc(o.value)}"> ${esc(o.label)}</label>`).join("")}</fieldset><div class="why"></div>${error === s.id ? `<p class="err" role="alert">Velg både svar og grunn.</p>` : ""}<div class="btns"><button class="btn hum">Lagre vurderingen</button></div></form>`;
  }
  function stepBox(s) {
    const def = S.steps.find((x) => x.id === s.id), sent = st().sent, k = markOf(s);
    if (s.result === "waiting" || s.result === "skip") return `<section class="step" id="s-${s.id}" data-r="${s.result}" tabindex="-1">${mark(k)}<div><h3>${esc(s.title)}</h3>${s.result === "skip" ? `<p class="small soft">${esc(s.text)}</p>` : ""}</div></section>`;
    const who = s.overridden ? ["h", "Overstyrt av saksbehandler"] : s.answer ? ["h", "Vurdert av saksbehandler"] : s.result === "ask" ? ["h", "Et menneske må vurdere"] : s.result === "missing" ? ["", "Noe mangler"] : s.result === "no" ? ["n", "Systemet: kravet er ikke oppfylt"] : ["s", s.result === "yes" ? "Systemet: kravet er oppfylt" : "Systemet: funnet eller regnet ut"];
    const reasons = def.fixed ? PROTO.FIXED_REASONS : (s.result === "yes" && def.noReasons) || PROTO.DEFAULT_REASONS, can = !s.answer && !s.overridden && (s.result === "yes" || s.result === "no");
    let more = "", over = "";
    if (!sent && s.result === "ask") more = question(s);
    else if (!sent && (s.answer || s.overridden)) more = `<button class="btn" data-do="undo" data-v="${s.id}">Angre og vurder på nytt</button>`;
    else if (!sent && can) more = overOpen === s.id ? `<form class="over" data-o="${s.id}"><p><strong>Sett kravet til ${s.result === "yes" ? "ikke oppfylt" : "oppfylt"}</strong></p>${def.fixed ? "<p>Her gir ikke loven rom for skjønn. Er en opplysning feil, retter du den i listen over opplysninger, så regner systemet på nytt. Overstyr bare når systemet har brukt regelen feil.</p>" : ""}<label for="over-r">Hvorfor?</label><select id="over-r"><option value="">Velg en grunn</option>${reasons.map((x) => `<option>${x}</option>`).join("")}</select>${error === s.id ? `<p class="err" role="alert">Velg en grunn. Den blir stående i loggen.</p>` : ""}<div class="btns"><button class="btn hum">Overstyr systemet</button><button type="button" class="btn" data-do="over" data-v="">Avbryt</button></div></form>` : "";
    if (!sent && can && overOpen !== s.id) over = `<button class="lnk" data-do="over" data-v="${s.id}" id="ov-${s.id}">Overstyr</button>`;
    return `<section class="step" id="s-${s.id}" data-r="${s.result}" tabindex="-1">${mark(k)}<div><h3>${esc(s.title)}</h3><span class="who ${who[0]}">${who[1]}</span><p>${esc(s.text)}</p>${s.answer ? `<p><b>Grunn:</b> ${esc(s.answer.reason)}.</p>` : ""}${s.overridden ? `<p><b>Grunn:</b> ${esc(s.overridden.reason)}. Systemet sa: ${esc(s.overridden.text)}</p>` : ""}${s.calc.length ? `<ul class="calc">${s.calc.map((c) => `<li>${esc(c)}</li>`).join("")}</ul>` : ""}<div>${links(S, s.rules)}</div><div class="tools"><details><summary>Les reglene</summary>${s.rules.map((id) => { const x = S.rules[id]; return `<p><b>${esc(x.title)}.</b> ${esc(x.says)}${x.quote ? `<br><span class="soft">«${esc(x.quote)}»</span>` : ""}</p>`; }).join("")}</details>${over}${report(S.slug, "s-" + s.id, "i steget " + s.title)}</div>${more}</div></section>`;
  }
  function letter(r) {
    const what = !r.letter && S.asks[r.steps.find((s) => s.result === "ask").id];
    if (!r.letter) return `<div class="letter"><p class="lab">Slik ser søkeren saken nå</p><h2>En saksbehandler ser på saken</h2>${what ? `<p>Et menneske må vurdere ${esc(what)}.</p><p class="soft">Du får vite hva svaret ble, og hvorfor.</p>` : `<p class="soft">Du får svar når saken er ferdig.</p>`}</div>`;
    const hum = r.steps.filter((s) => s.by === "human"), s = st();
    return `<article class="letter"><p class="lab">Oppdiktet sak. ${s.sent ? "Slik er brevet søkeren får." : "Utkast. Brevet er ikke godkjent."}</p><h2>${esc(r.letter.title)}</h2>${r.letter.parts.map((p) => `${p.head ? `<h3>${esc(p.head)}</h3>` : ""}<p>${esc(p.text)}<br>${links(S, p.rules)}</p>`).join("")}
      <div class="how"><h3>Hvem gjorde hva i saken</h3><p>Systemet gjorde ${r.steps.filter((x) => x.by === "system" && ["yes", "no", "info", "missing"].includes(x.result)).length} steg. ${hum.length ? "Et menneske gjorde dette: " + hum.map((x) => esc(x.title.replace(/\?$/, ""))).join("; ") + "." : "Ingen steg ble vurdert av et menneske."} ${s.sent ? esc(s.sent.by) : ""}</p>
      ${s.sent && s.sent.auto && !s.asked ? `<p>Du kan be om at et menneske ser på saken på nytt.</p><button class="btn hum" data-do="review">Be om et menneske</button>` : ""}${s.asked && s.sent ? `<p><strong>Du har bedt om at et menneske ser på saken.</strong></p><button class="btn" data-do="reopen">Åpne saken hos saksbehandleren</button>` : ""}</div></article>`;
  }
  function logRows(r) {
    return r.steps.filter((s) => s.result !== "waiting").map((s) => ({ steg: s.title, resultat: { yes: "Oppfylt", no: "Ikke oppfylt", info: "Funnet", missing: "Mangler", ask: "Venter på menneske", skip: "Ikke aktuelt" }[s.result], avgjort_av: s.by === "human" ? "Menneske" : "System", grunn: (s.answer || s.overridden || {}).reason || "", systemet_sa: s.overridden ? s.overridden.text : "", tekst: s.text, regnestykke: s.calc, regler: s.rules.map((id) => ({ regel: S.rules[id].ref || "Vårt valg: " + S.rules[id].title, lenke: S.rules[id].url || "", fingeravtrykk: print(S.rules[id].quote || S.rules[id].says) })) }));
  }
  function logView(r) {
    return `<h2>Loggen</h2><p>Hvert steg er skrevet ned med regelen det bygger på og hvem som avgjorde. Fingeravtrykket er en kort kode for lovteksten som ble brukt. Endres loven, endres koden, og da kan sakene finnes igjen.</p><div class="btns" style="margin-bottom:16px"><button class="btn" data-do="copy">Kopier loggen</button></div>
      <table class="stack"><thead><tr><th>Steg</th><th>Resultat</th><th>Avgjort av</th><th>Regel og fingeravtrykk</th></tr></thead><tbody>${logRows(r).map((x) => `<tr><td data-l="Steg"><b>${esc(x.steg)}</b></td><td data-l="Resultat">${x.resultat}</td><td data-l="Avgjort av">${x.avgjort_av}${x.grunn ? "<br>" + esc(x.grunn) : ""}</td><td data-l="Regel">${x.regler.map((g) => `${g.lenke ? out(g.lenke, g.regel) : esc(g.regel)} <span class="soft">${g.fingeravtrykk.slice(0, 8)}</span>`).join("<br>")}</td></tr>`).join("")}</tbody></table>
      <h3 style="margin:28px 0 8px">Hendelser</h3><table class="stack"><thead><tr><th>Tid</th><th>Hvem</th><th>Hva</th></tr></thead><tbody>${st().events.map((e) => `<tr><td data-l="Tid">${e.at}</td><td data-l="Hvem">${e.who}</td><td data-l="Hva">${esc(e.what)}</td></tr>`).join("")}</tbody></table>`;
  }
  const rulesView = () => `<h2>Reglene</h2><p>${Object.keys(S.rules).length} regler. Sitatene er ordrette. Forklaringen er skrevet av KI og ikke validert. Mener du at en regel er lest feil, eller at en regel mangler? Si fra, og vis hvor det står.</p>${Object.entries(S.rules).map(([id, r]) => `<section class="rule" id="r-${id}" tabindex="-1"><div><h3>${esc(r.title)}</h3><p class="kind">${KINDS[r.kind]}</p><p>${esc(r.says)}</p><p class="small">${report(S.slug, "r-" + id, "i regelen " + r.title)}</p></div><div>${r.quote ? `<blockquote>«${esc(r.quote)}»</blockquote><p>${out(r.url, r.ref)}</p>${r.also ? `<p>${out(r.also.url, r.also.ref)}</p>` : ""}` : ""}</div></section>`).join("")}`;
  function aboutView() {
    const a = S.about, li = (l) => `<ul>${l.map((t) => `<li>${esc(t)}</li>`).join("")}</ul>`;
    return `<p class="small soft">Alt på denne siden er skrevet av KI og ikke validert. Tallene har lenke til kilden.</p><h2>Kan systemet avgjøre alene?</h2><p style="margin-top:10px">${esc(S.auto.text)}</p><p>${links(S, S.auto.rules)}</p>
      ${a.figures && a.figures.length ? `<h2 style="margin-top:28px">Tjenesten i dag</h2><div class="figs">${a.figures.map((f) => `<div><b>${esc(f.value)}</b>${esc(f.label)}<br><span class="small">${out(f.url, f.source)}</span></div>`).join("")}</div>` : ""}
      <section class="ki" aria-label="Analyse og forslag fra KI, ikke validert">${kiHead("Analyse og forslag fra KI")}<div class="kb"><h3>Analyse: hva kan bli bedre</h3><ul>${a.analysis.map((x) => `<li>${esc(x.text)} ${x.rules && x.rules.length ? links(S, x.rules) : ""}</li>`).join("")}</ul><h3>Forslag: veier å velge mellom</h3><div class="cols">${a.alternatives.map((x) => `<div><strong>${esc(x.title)}</strong><p><b>For:</b> ${esc(x.for)}</p><p><b>Mot:</b> ${esc(x.against)}</p>${x.url ? `<p>${out(x.url, x.source)}</p>` : ""}</div>`).join("")}</div></div></section>
      <div class="cols"><div><h3>Dette er vi usikre på</h3><p>Vet du svaret? Si fra, og vis hvor det står. Alle kan gjøre det.</p>${li(a.unsure)}<p>${report(S.slug, "", "i prototypen")}</p></div><div><h3>Dette er ikke med</h3>${li(a.left_out)}</div></div>
      ${a.solutions && a.solutions.length ? `<h3 style="margin-top:20px">Noen gjør alt noe av dette</h3><ul>${a.solutions.map((x) => `<li>${out(x.url, x.title)}. ${esc(x.text)}</li>`).join("")}</ul>` : ""}`;
  }
  const TABS = [["sak", "Saken"], ["brev", "Brevet"], ["logg", "Loggen"], ["regler", "Reglene"], ["om", "Om tjenesten"]];
  function service() {
    const c = cur(), s = st(), r = run(S, s.facts, s);
    const body = tab === "sak" ? `<div class="two"><section><h2>Opplysninger</h2><p class="small soft" style="margin-top:6px">Endre en opplysning og se hva som skjer.</p>${S.fields.map(field).join("")}</section><section class="steps"><h2>Slik går saken</h2>${r.steps.map(stepBox).join("")}</section></div>` : tab === "brev" ? letter(r) : tab === "logg" ? logView(r) : tab === "regler" ? rulesView() : aboutView();
    return `<div class="wrap top"><h1>${esc(S.title)}</h1><p>${esc(S.lead)}</p><div class="pick" role="group" aria-label="Velg en oppdiktet sak">${S.cases.map((x) => `<button id="c-${x.id}" data-do="case" data-v="${x.id}" aria-pressed="${x.id === c.id}">${esc(x.title)}</button>`).join("")}</div><p class="story">${esc(c.story)}</p></div>
      <div class="track"><div class="wrap"><div class="scroll" tabindex="0" role="region" aria-label="Stegene i saken"><ol class="rail">${r.steps.map((x) => `<li data-r="${x.result}"><a href="#s-${x.id}" data-do="goto" data-v="${x.id}">${mark(markOf(x))}<br>${esc(x.title)}</a></li>`).join("")}</ol></div>${key()}${resultBox(r)}</div></div>
      <div class="wrap"><div class="tabs scroll" role="tablist">${TABS.map((t) => `<button role="tab" id="t-${t[0]}" aria-controls="panel" aria-selected="${t[0] === tab}" tabindex="${t[0] === tab ? 0 : -1}" data-do="tab" data-v="${t[0]}">${t[1]}</button>`).join("")}</div><div class="panel" id="panel" role="tabpanel" aria-labelledby="t-${tab}">${body}</div></div>`;
  }
  function draw() {
    const focus = document.activeElement && document.activeElement.id, rail = $(".track .scroll"), x = rail ? rail.scrollLeft : 0;
    $("#nav").innerHTML = ALL.map(([slug, name]) => `<a href="../${slug}/" ${S && S.slug === slug ? 'aria-current="page"' : ""}>${name}</a>`).join("");
    $("#main").innerHTML = S ? service() : start();
    const rail2 = $(".track .scroll"); if (rail2) rail2.scrollLeft = x;
    if (focus) { const e = document.getElementById(focus); if (e) e.focus({ preventScroll: true }); }
  }
  /* What stands after # is one of the cases (#a), a step (#s-road) or a rule (#r-ROAD), so that a report can point at the place it is about. */
  function route() {
    const h = decodeURIComponent(location.hash.slice(1)), at = h.slice(2);
    overOpen = error = null;
    if (S && h.startsWith("r-") && S.rules[at]) { tab = "regler"; draw(); const e = document.getElementById(h); e.scrollIntoView(); e.focus({ preventScroll: true }); return; }
    if (S && h.startsWith("s-") && S.steps.some((x) => x.id === at)) { tab = "sak"; draw(); return goto(at); }
    if (S && S.cases.some((c) => c.id === h)) chosen[S.slug] = h;
    if (h === "main") return $("#main").focus();
    tab = "sak"; draw(); if (h) { scrollTo(0, 0); $("#main").focus({ preventScroll: true }); }
  }
  const goto = (id) => { if (tab !== "sak") { tab = "sak"; draw(); } const e = document.getElementById("s-" + id); if (e) { e.scrollIntoView({ block: "start" }); e.focus({ preventScroll: true }); } };
  const result = () => { const s = st(); return run(S, s.facts, s); };
  const after = () => { const r = result(), q = r.steps.find((x) => x.result === "ask"); say(r.outcome.title); return q; };
  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-do]"); if (!b) return; const v = b.dataset.v, s = S && st();
    if (b.dataset.do === "goto") { e.preventDefault(); return goto(v); }
    if (b.dataset.do === "case") { chosen[S.slug] = v; overOpen = error = null; draw(); say(result().outcome.title); }
    if (b.dataset.do === "tab") { tab = v; draw(); const t = $("#t-" + v); t.focus({ preventScroll: true }); t.scrollIntoView({ block: "nearest", inline: "nearest" }); }
    if (b.dataset.do === "over") { const was = overOpen; overOpen = v || null; error = null; draw(); const t = v ? $("#over-r") : document.getElementById("ov-" + was); if (t) t.focus(); }
    if (b.dataset.do === "undo") { delete s.answers[v]; delete s.overrides[v]; event("Saksbehandler", "Angret vurderingen: " + S.steps.find((x) => x.id === v).title); draw(); goto(v); after(); }
    if (b.dataset.do === "pull") { s.review = true; event("Saksbehandler", "Tok saken ut til et menneske"); draw(); say("Saken er tatt ut til et menneske"); }
    if (b.dataset.do === "send") { const auto = v === "auto"; s.sent = { at: now(), auto, by: v === "part" ? "En saksbehandler har lest og godkjent brevet. Resten avgjøres når vi har det som mangler." : v === "ask" ? "Systemet har bedt om det som mangler. Ingenting er avgjort." : auto ? "Systemet avgjorde saken alene." : "En saksbehandler har lest og godkjent brevet." }; event(auto || v === "ask" ? "System" : "Saksbehandler", v === "ask" ? "Ba søkeren om det som mangler" : (auto ? "Avgjorde saken: " : v === "part" ? "Godkjente brevet og ba om mer: " : "Godkjente: ") + result().outcome.title); if (v === "human") s.review = true; s.asked = false; tab = "brev"; draw(); $("#t-brev").focus({ preventScroll: true }); $(".tabs").scrollIntoView({ block: "start" }); say("Brevet er klart"); }
    if (b.dataset.do === "review") { s.asked = true; event("Søkeren", "Ba om at et menneske ser på saken"); draw(); say("Du har bedt om et menneske"); }
    if (b.dataset.do === "reopen") { s.sent = null; s.review = true; s.asked = false; event("Saksbehandler", "Åpnet saken på nytt etter ønske fra søkeren"); tab = "sak"; draw(); $(".result").scrollIntoView({ block: "center" }); }
    if (b.dataset.do === "reset") { delete states[S.slug + "/" + cur().id]; tab = "sak"; overOpen = error = null; draw(); say("Saken er startet på nytt"); }
    if (b.dataset.do === "copy") { const text = JSON.stringify({ prototype: true, oppdiktet_sak: cur().title, tjeneste: S.title, dag: TODAY, opplysninger: Object.fromEntries(S.fields.map((f) => [f.label, { verdi: show(f, s.facts[f.id]), fra: f.from }])), steg: logRows(result()), hendelser: s.events, generated_by: "Claude Opus 5.6", review_status: "unreviewed" }, null, 1); (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(() => { b.textContent = "Kopiert"; say("Loggen er kopiert"); }, () => { b.textContent = "Nettleseren tillot ikke kopiering"; }); }
  });
  document.addEventListener("change", (e) => {
    const t = e.target;
    if (t.name === "opt") { const q = t.closest("form"), step = result().steps.find((x) => x.id === q.dataset.q), o = step.question.options.find((x) => x.value === t.value); q.querySelector(".why").innerHTML = `<label for="why-r"><b>Grunn</b> (skrives i loggen, og som regel i brevet)</label><select id="why-r"><option value="">Velg en grunn</option>${o.reasons.map((x) => `<option>${esc(x)}</option>`).join("")}</select>`; return; }
    if (!t.dataset.f) return;
    const s = st(), f = S.fields.find((x) => x.id === t.dataset.f), old = s.facts[f.id];
    let v = f.type === "tall" ? (t.value === "" ? null : Number(t.value)) : f.type === "janei" ? !!t.value : f.type === "dato" ? t.value || null : t.value;
    if (f.type === "tall" && v !== null) v = Math.min(f.max ?? Infinity, Math.max(f.min ?? 0, v));
    if (v === old) return draw(); s.facts[f.id] = v; event("Saksbehandler", `Endret «${f.label}» fra ${show(f, old)} til ${show(f, v)}`);
    if (Object.keys(s.answers).length || Object.keys(s.overrides).length) { s.answers = {}; s.overrides = {}; event("System", "Vurderingene er nullstilt fordi en opplysning er endret"); }
    draw(); after();
  });
  document.addEventListener("submit", (e) => {
    e.preventDefault(); const f = e.target, s = st(); let id;
    if ((id = f.dataset.q)) { const o = f.querySelector("[name=opt]:checked"), why = f.querySelector("#why-r"); if (!o || !why || !why.value) { let p = f.querySelector(".err"); if (!p) { p = document.createElement("p"); p.className = "err"; p.setAttribute("role", "alert"); f.querySelector(".btns").before(p); } p.textContent = "Velg både svar og grunn."; return; } s.answers[id] = { value: o.value, reason: why.value }; event("Saksbehandler", "Vurderte: " + S.steps.find((x) => x.id === id).title + " " + o.closest("label").textContent.trim() + ". Grunn: " + why.value); error = null; }
    else if ((id = f.dataset.o)) { const why = f.querySelector("#over-r").value; if (!why) { error = id; draw(); $("#over-r").focus(); return; } s.overrides[id] = { reason: why }; event("Saksbehandler", "Overstyrte: " + S.steps.find((x) => x.id === id).title + " Grunn: " + why); overOpen = error = null; }
    draw(); const q = after(); if (q) goto(q.id); else $(".result").scrollIntoView({ block: "center" });
  });
  document.addEventListener("keydown", (e) => { if (e.target.getAttribute && e.target.getAttribute("role") === "tab" && /^Arrow(Left|Right)$/.test(e.key)) { const i = TABS.findIndex((t) => t[0] === tab); $("#t-" + TABS[(i + (e.key === "ArrowRight" ? 1 : TABS.length - 1)) % TABS.length][0]).click(); } });
  addEventListener("hashchange", route); route();
}
